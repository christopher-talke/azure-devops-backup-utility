"""Real git and real HTTP: no mocked subprocess."""

import http.server
import os
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

import azcli
import restore
from compress import compress_directory


def git(*args, cwd):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd,
                   check=True, capture_output=True)


class TestGit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.work, self.mirror, self.target = (self.root / n for n in ("work", "mirror", "target"))
        self.work.mkdir()
        git("init", "-q", "-b", "main", cwd=self.work)
        (self.work / "a").write_text("1")
        git("add", ".", cwd=self.work)
        git("commit", "-qm", "1", cwd=self.work)
        git("tag", "-am", "v1", "v1", cwd=self.work)
        git("update-ref", "refs/pull/1/merge", "HEAD", cwd=self.work)
        git("init", "-q", "--bare", str(self.target), cwd=self.root)

    def test_backup_then_restore(self):
        azcli.git_clone(str(self.work), self.mirror)
        self.assertEqual(restore.restore(self.mirror, str(self.target)), 2)
        self.assertFalse(list((self.target / "refs" / "heads").iterdir()))  # preview changes nothing
        archive = compress_directory(self.mirror, self.root / "mirror.tar.gz")
        restore.restore(archive, str(self.target), apply=True)
        self.assertTrue((self.target / "refs" / "heads" / "main").exists())
        with self.assertRaises(azcli.AzCliError):  # never touches a repository with content
            restore.restore(archive, str(self.target), apply=True)

    def test_missing_lfs_is_an_error(self):
        (self.work / ".gitattributes").write_text("*.bin filter=lfs\n")
        git("add", ".", cwd=self.work)
        git("commit", "-qm", "2", cwd=self.work)
        with patch("azcli.shutil.which", return_value=None), self.assertRaisesRegex(azcli.AzCliError, "LFS"):
            azcli.git_clone(str(self.work), self.mirror)


class TestDownload(unittest.TestCase):
    def test_pat_is_not_sent_to_another_host(self):
        req = urllib.request.Request("https://pkgs.dev.azure.com/a", headers={"Authorization": "Basic x"})
        make = azcli._NoAuthRedirect().redirect_request
        self.assertIsNone(make(req, None, 302, "", {}, "https://store.example/a").get_header("Authorization"))
        self.assertTrue(make(req, None, 302, "", {}, "https://pkgs.dev.azure.com/b").get_header("Authorization"))
        with self.assertRaises(azcli.AzCliError):
            make(req, None, 302, "", {}, "http://pkgs.dev.azure.com/b")

    def test_sign_in_page_is_not_saved_as_a_package(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                page = self.path == "/login"
                self.send_response(200)
                self.send_header("Content-Type", "text/html" if page else "application/octet-stream")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *_):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "p.tgz"
            with self.assertRaises(azcli.AzCliError):
                azcli.http_download(base + "/login", dest, pat="p")
            self.assertEqual(os.listdir(tmp), [])
            azcli.http_download(base + "/file", dest, pat="p")
            self.assertEqual(dest.read_bytes(), b"ok")


if __name__ == "__main__":
    unittest.main()
