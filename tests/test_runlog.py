"""The saved log: complete, without secrets, and never a reason for a backup to fail."""

import base64
import io
import json
import logging
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
import orchestrator
import runlog
import test_contract


class TestScrub(unittest.TestCase):
    def test_secrets_are_removed(self):
        pat = "sekret-token-value"
        coded = base64.b64encode(f"x-token:{pat}".encode()).decode()
        for text in (f"a {pat} b", f"a {coded} b", "Authorization: Basic abcdefghijkl", "bearer eyJhbGciOi.x.y",
                     "https://s.blob/x?sv=1&sig=abc%2Fdef&x=1", "https://me:hunter2pass@dev.azure.com/o"):
            clean = runlog.scrub(text, pat)
            self.assertIn("***", clean)
            for secret in (pat, coded, "abcdefghijkl", "eyJhbGciOi", "abc%2Fdef", "hunter2pass"):
                self.assertNotIn(secret, clean)

    def test_ordinary_text_is_kept(self):
        text = "Cloning https://org@dev.azure.com/org/p/_git/r -> /tmp/r"
        self.assertEqual(runlog.scrub(text, "x-y-z"), text)


class TestSavedLog(unittest.TestCase):
    def backup(self, tmp, compress=""):
        def clone(_url, dest, **_):
            dest.mkdir(parents=True)
            (dest / "HEAD").write_text("x")
        with patch("azcli._run_az", test_contract.FakeAzure()), patch("azcli.ensure_devops_extension"), \
                patch("azcli.configure_defaults"), patch("azcli.git_clone", side_effect=clone), \
                patch("orchestrator.signal.signal"), patch.dict(os.environ):
            return orchestrator.run_backup(config.BackupConfig(
                org_url="https://dev.azure.com/o", pat="sekret-pat", output_dir=tmp, compress=compress))

    def test_full_detail_is_saved_for_every_compress_mode(self):
        for mode in ("", "repos", "project", "all"):
            with self.subTest(mode), tempfile.TemporaryDirectory() as tmp:
                self.backup(tmp, mode)
                path = next(Path(tmp).rglob("_indexes/log.jsonl"))
                rows = [json.loads(line) for line in path.read_text().splitlines()]
                text = " ".join(r["message"] for r in rows)
                self.assertIn("DEBUG", {r["level"] for r in rows})
                self.assertIn("Backup started", rows[0]["message"])
                self.assertIn("Finished with exit code 0", rows[-1]["message"])
                for wanted in ("Started git", "Finished git", "Saved boards", "Backup complete"):
                    self.assertIn(wanted, text)
                if mode == "all":
                    self.assertIn("Compressed entire backup", text)
                    with tarfile.open(next(Path(tmp).rglob("*.tar.gz"))) as tar:
                        self.assertTrue(any(n.endswith("_indexes/log.jsonl") for n in tar.getnames()))

    def test_screen_is_unchanged_and_logging_is_put_back(self):
        root, screen = logging.getLogger(), io.StringIO()
        handler, before = logging.StreamHandler(screen), root.level
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                with runlog.saved_log(Path(tmp) / "a" / "log.jsonl", "sekret"):
                    logging.debug("hidden sekret")
                    logging.info("shown")
                saved = (Path(tmp) / "a" / "log.jsonl").read_text()
            self.assertEqual(screen.getvalue(), "shown\n")
            self.assertIn("hidden ***", saved)
            self.assertEqual((root.level, handler.level), (logging.INFO, logging.NOTSET))
        finally:
            root.removeHandler(handler)
            root.setLevel(before)

    def test_a_log_that_cannot_be_saved_does_not_stop_the_backup(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stderr", io.StringIO()) as err:
            blocker = Path(tmp) / "file"
            blocker.write_text("")
            with runlog.saved_log(blocker / "log.jsonl", ""):
                logging.info("hello")
        self.assertIn("could not be saved", err.getvalue())

    def test_a_crash_is_in_the_log(self):
        with tempfile.TemporaryDirectory() as tmp, patch("orchestrator._run", side_effect=RuntimeError("boom sekret-pat")), \
                patch("orchestrator.signal.signal"), self.assertRaises(RuntimeError):
            try:
                orchestrator.run_backup(config.BackupConfig(org_url="https://dev.azure.com/o", pat="sekret-pat", output_dir=tmp))
            finally:
                text = next(Path(tmp).rglob("log.jsonl")).read_text()
                self.assertIn("boom ***", text)
                self.assertNotIn("sekret-pat", text)

    def test_dry_run_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, patch("orchestrator.signal.signal"), \
                patch("orchestrator.shutil.which", return_value="/usr/bin/az"):
            code = orchestrator.run_backup(config.BackupConfig(org_url="https://dev.azure.com/o", output_dir=tmp, dry_run=True))
            self.assertEqual(code, 0)
            self.assertEqual([p for p in Path(tmp).rglob("*") if p.is_file()], [])

    def test_dry_run_fails_without_az(self):
        with tempfile.TemporaryDirectory() as tmp, patch("orchestrator.signal.signal"), \
                patch("orchestrator.shutil.which", return_value=None):
            code = orchestrator.run_backup(config.BackupConfig(org_url="https://dev.azure.com/o", output_dir=tmp, dry_run=True))
            self.assertEqual(code, 1)


class TestLogTimes(unittest.TestCase):
    def test_log_times_are_utc(self):
        import logging
        import cli
        record = logging.LogRecord("x", logging.INFO, __file__, 1, "m", None, None)
        record.created = 0.0  # 1970-01-01T00:00:00Z in every time zone
        self.assertTrue(cli._log_formatter().format(record).startswith("1970-01-01T00:00:00Z"))
