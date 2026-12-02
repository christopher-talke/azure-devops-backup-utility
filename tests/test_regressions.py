"""Faults that mocked tests missed. Each one would silently break a real backup."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import azcli
import cli
import config
import orchestrator
from export import Exporter
from inventory import Inventory
from paths import BackupPaths
from scopes import boards, projects


class TestInvoke(unittest.TestCase):
    @patch("azcli._run_az")
    def test_project_is_a_route_parameter(self, run):
        run.return_value = {"value": []}
        azcli.invoke("git", "refs", project="My Project", route_parameters={"id": "1"})
        cmd = run.call_args[0][0]
        self.assertNotIn("--project", cmd)
        self.assertIn("project=My Project", cmd)

    @patch("azcli._run_az")
    def test_follows_extension_token(self, run):
        run.side_effect = [{"value": [1], "continuation_token": "t"},
                           {"value": [2], "continuation_token": None}]
        self.assertEqual(azcli.invoke("a", "b"), {"value": [1, 2]})
        self.assertIn("continuationToken=t", run.call_args[0][0])

    @patch("azcli._run_az", return_value={"value": [1], "continuation_token": "t"})
    def test_refuses_to_truncate(self, _run):
        with self.assertRaises(azcli.AzCliError):
            azcli.invoke("a", "b", max_pages=2)

    @patch("azcli._run_az")
    def test_top_skip_paging(self, run):
        run.side_effect = [{"value": [1, 2]}, {"value": [3]}]
        self.assertEqual(azcli.invoke("a", "b", page_size=2)["value"], [1, 2, 3])
        self.assertIn("$skip=2", run.call_args[0][0])

    @patch("azcli._run_az", return_value={"workItems": []})
    def test_body_file_is_removed(self, run):
        azcli.invoke("wit", "wiql", http_method="POST", body={"query": "x"})
        cmd = run.call_args[0][0]
        self.assertFalse(os.path.exists(cmd[cmd.index("--in-file") + 1]))

    @patch("azcli._run_az")
    def test_download_uses_devops_invoke(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "f"
            run.side_effect = lambda *a, **k: dest.write_text("x")
            azcli.download_binary("https://dev.azure.com/o/p/_apis/build/builds/5/logs/7", dest)
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[:3], ["az", "devops", "invoke"])
        self.assertIn("buildId=5", cmd)
        self.assertIn("https://dev.azure.com/o", cmd)


class TestListing(unittest.TestCase):
    @patch("azcli.az")
    def test_all_project_pages(self, az):
        az.side_effect = [{"value": [{"name": "a"}], "continuationToken": "1"}, {"value": [{"name": "b"}]}]
        self.assertEqual(len(projects.list_projects("u")), 2)

    @patch("azcli.invoke")
    def test_work_items_page_and_stay_in_project(self, invoke):
        full = [{"id": i} for i in range(1, 10001)]
        invoke.side_effect = [{"workItems": full}, {"workItems": [{"id": 10005}]}] + [{"value": []}] * 60
        with tempfile.TemporaryDirectory() as tmp, \
                patch("export.writers.write_json") as write:
            boards._work_items(Exporter(Inventory(), "boards", "u", "It's"),
                               BackupPaths(Path(tmp), "https://dev.azure.com/o", "t"), 0, "")
        self.assertEqual(write.call_args_list[0][0][1]["count"], 10001)
        query = invoke.call_args_list[1][1]["body"]["query"]
        self.assertIn("[System.TeamProject] = 'It''s'", query)
        self.assertIn("> 10000 ", query)


class TestConfig(unittest.TestCase):
    def test_example_yaml_is_valid(self):
        path = Path(__file__).parent.parent / "examples" / "config.yaml"
        for parser in (config._yaml, None):
            with patch("config._yaml", parser):
                cfg = config.build_config(cli._build_parser().parse_args([]), path)
            self.assertEqual(cfg.validate(), [])
            self.assertEqual(cfg.max_items, 0)  # the example must not cut a backup short
            self.assertEqual(cfg.projects, [])
            self.assertEqual(cfg.compress, "repos")

    def test_env_output_dir_is_used(self):
        with patch.dict(os.environ, {"ADO_BACKUP_OUTPUT_DIR": "/tmp/x"}):
            self.assertEqual(config.build_config(cli._build_parser().parse_args([])).output_dir, "/tmp/x")


class TestExitCodes(unittest.TestCase):
    def run_it(self, tmp, **kw):
        cfg = config.BackupConfig(org_url="https://dev.azure.com/o", output_dir=tmp, include={"git"}, **kw)
        with patch("azcli.ensure_devops_extension"), patch("azcli.configure_defaults"), \
                patch("scopes.projects.list_projects", return_value=[{"name": "real"}]), \
                patch("orchestrator.signal.signal"), patch.dict(os.environ):
            code = orchestrator.run_backup(cfg)
            self.pat = os.environ.get("AZURE_DEVOPS_EXT_PAT")
        return code

    def test_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp, patch("scopes.git.backup_git") as git:
            self.assertEqual(self.run_it(tmp, pat="p"), 0)
            self.assertEqual(self.pat, "p")
            self.assertEqual(self.run_it(tmp, projects=["typo"]), 1)
            with patch("orchestrator._compress.compress_all", side_effect=OSError("full")):
                self.assertEqual(self.run_it(tmp, compress="all"), 1)
            git.side_effect = RuntimeError("no")
            self.assertEqual(self.run_it(tmp, fail_fast=True), 1)
            self.assertTrue(list(Path(tmp).rglob("errors.jsonl")))


class TestSummary(unittest.TestCase):
    def test_summary_counts_each_project(self):
        import json
        import tempfile
        from pathlib import Path
        from inventory import Inventory
        inv = Inventory()
        inv.projects = ["A", "Empty"]
        inv.add("git", "A/repo", Path("x"))
        inv.add_error("git", "A/repo2", "no")
        inv.add("org", "A", Path("x"))  # organisation data, even if named like a project
        with tempfile.TemporaryDirectory() as d:
            out = [Path(d) / n for n in ("i", "m", "e")]
            inv.write(*out, complete=False)
            data = json.loads(out[1].read_text())
        self.assertFalse(data["complete"])
        self.assertEqual(data["projects"], ["A", "Empty"])
        self.assertEqual([(r["project"], r["category"], r["items"], r["errors"]) for r in data["summary"]],
                         [("", "org", 1, 0), ("A", "git", 1, 1)])


if __name__ == "__main__":
    unittest.main()
