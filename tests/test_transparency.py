"""The docs must match the source, and each claim must hold."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import azcli
import config
import inventory
import redact
import writers
from paths import safe_name

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
MODERN = sys.version_info >= (3, 10)  # the scan needs sys.stdlib_module_names
if MODERN:
    import source_scan
    import transparency


@unittest.skipUnless(MODERN, "the scan needs Python 3.10")
class TestScan(unittest.TestCase):
    def test_docs_match_the_source(self):
        self.assertEqual(transparency.check(), [])

    def test_every_request_is_documented(self):
        self.assertEqual(set(source_scan.requests()), set(transparency.api_rows()))

    def test_backup_only_reads(self):
        posts = {k for k in source_scan.requests() if k.split()[0] not in ("GET", "DOWNLOAD", "az", "git", "HTTPS")}
        self.assertEqual(posts, {"POST wit/wiql", "POST wit/workItemsBatch"})
        commands = {k for k in source_scan.requests() if k.startswith("az ")}
        self.assertEqual({c.split()[-1] for c in commands}, {"list", "show", "download"})

    def test_network_code_is_in_one_file(self):
        self.assertEqual(source_scan.MAY_CONNECT, {"src/azcli.py"})
        source_scan.imports()  # raises if any other file imports network code

    def test_only_optional_package_is_yaml(self):
        self.assertEqual(set(source_scan.imports()), {"yaml"})

    def _scan(self, code, what):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "new.py").write_text(code)
            with patch.object(source_scan, "ROOT", Path(tmp)), patch.object(source_scan, "SRC", src):
                return what()

    def test_hidden_code_is_refused(self):
        for code, what in (
            ("ex.fetch('git', name)", "requests"),
            ("ex.fetch(*args)", "requests"),
            ("ex.fetch('git', 'refs', **more)", "requests"),
            ("azcli.az(command)", "requests"),
            ("azcli._run_az(['az'])", "requests"),
            ("import urllib.request", "imports"),
            ("from urllib import request", "imports"),
            ("import socket", "imports"),
            ("__import__('x')", "imports"),
            ("import subprocess\nsubprocess.run(['curl'])", "programs"),
            ("import os\nos.system('x')", "programs"),
        ):
            with self.subTest(code), self.assertRaises(source_scan.ScanError):
                self._scan(code, getattr(source_scan, what))

    def test_new_request_is_found(self):
        self.assertEqual(list(self._scan("ex.fetch('new', 'thing', http_method='DELETE')", source_scan.requests)),
                         ["DELETE new/thing"])


class TestClaims(unittest.TestCase):
    def test_git_token_is_not_an_argument(self):
        with patch("azcli.subprocess.run") as run, patch("azcli._fetch_lfs"), tempfile.TemporaryDirectory() as tmp:
            run.return_value.returncode = 0
            azcli.git_clone("https://dev.azure.com/o/p/_git/r", Path(tmp) / "r", pat="sekret")
        encoded = azcli.git_env("https://dev.azure.com/o", "sekret")["GIT_CONFIG_VALUE_0"].split()[-1]
        command = " ".join(run.call_args.args[0])
        self.assertNotIn("sekret", command)
        self.assertNotIn(encoded, command)
        self.assertIn(encoded, run.call_args.kwargs["env"]["GIT_CONFIG_VALUE_0"])

    def test_saved_errors_have_no_token(self):
        inv = inventory.Inventory()
        inv.add_error("git", "r", "failed with sekret", pat="sekret")
        self.assertNotIn("sekret", str(inv.errors))

    def test_personal_data_is_kept(self):
        user = {"displayName": "A Person", "mailAddress": "a@example.com"}
        self.assertEqual(redact.redact(user), user)

    @unittest.skipIf(sys.platform == "win32", "Unix permissions")
    def test_json_folders_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a" / "b.json"
            writers.write_json(path, {})
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_names_cannot_leave_the_folder(self):
        for name in ("..", "../../etc/passwd", "/etc/passwd", "a/../../b", "..\\..\\x", "."):
            safe = safe_name(name)
            self.assertNotIn("/", safe)
            self.assertNotIn("\\", safe)
            self.assertNotIn(safe, ("", ".", ".."))

    def test_output_folder_with_dots_is_refused(self):
        self.assertTrue(config.BackupConfig(org_url="https://x", output_dir="../out").validate())

    def test_listed_files_have_a_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.json"
            writers.write_json(path, {"a": 1})
            inv = inventory.Inventory()
            inv.add("x", "a", str(path))
            self.assertEqual(inv.entries[0]["sha256"], writers.file_hash(path))


if __name__ == "__main__":
    unittest.main()
