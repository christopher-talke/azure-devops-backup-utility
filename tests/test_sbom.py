"""Putting the SBOM in the package must leave a correct package."""

import base64
import csv
import hashlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
MODERN = sys.version_info >= (3, 10)
if MODERN:
    import sbom
    import source_scan

INFO = ("date_time", "compress_type", "external_attr", "internal_attr", "create_system", "create_version",
        "extract_version", "flag_bits", "extra", "comment")


@unittest.skipUnless(MODERN, "the scan needs Python 3.10")
class TestEmbed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.folder = f"ado_backup-{sbom.version()}.dist-info"
        self.wheel = self.tmp / "a.whl"
        files = {p.relative_to(source_scan.SRC).as_posix(): p.read_bytes() for p in source_scan.files()}
        files[f"{self.folder}/METADATA"] = b"Name: ado-backup\n"
        out = io.StringIO()
        for name, data in files.items():
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            csv.writer(out, lineterminator="\n").writerow([name, f"sha256={digest}", len(data)])
        files[f"{self.folder}/RECORD"] = out.getvalue().encode() + f"{self.folder}/RECORD,,\n".encode()
        with zipfile.ZipFile(self.wheel, "w") as zf:
            for i, (name, data) in enumerate(files.items()):
                info = zipfile.ZipInfo(name, (2020, 1, 2, 3, 4, 2 * (i % 30)))
                info.external_attr = (0o100755 if i % 2 else 0o100644) << 16
                info.compress_type = zipfile.ZIP_DEFLATED if i % 3 else zipfile.ZIP_STORED
                info.comment = b"note" if i == 1 else b""
                zf.writestr(info, data)
        with patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1700000000"}), patch("sys.stdout", io.StringIO()):
            sbom.write_all(self.tmp)
        self.bom = self.tmp / f"ado-backup-{sbom.version()}.cdx.json"

    def change(self, name, data):
        with zipfile.ZipFile(self.wheel) as zf:
            items = [(i, zf.read(i)) for i in zf.infolist()]
        with zipfile.ZipFile(self.wheel, "w") as zf:
            for info, old in items:
                zf.writestr(info, data if info.filename == name else old)

    def test_package_is_correct_and_the_rest_is_unchanged(self):
        with zipfile.ZipFile(self.wheel) as zf:
            before = {i.filename: ([getattr(i, f) for f in INFO], zf.read(i)) for i in zf.infolist()}
        sbom.embed(self.wheel, self.bom)
        self.assertEqual(sbom.verify(self.wheel), [])
        with zipfile.ZipFile(self.wheel) as zf:
            after = {i.filename: ([getattr(i, f) for f in INFO], zf.read(i)) for i in zf.infolist()}
        record, added = f"{self.folder}/RECORD", f"{self.folder}/sboms/{self.bom.name}"
        self.assertEqual(set(after) - set(before), {added})
        self.assertEqual(after[added][1], self.bom.read_bytes())
        for name in before:
            self.assertEqual(after[name][0], before[name][0], name)
            if name != record:
                self.assertEqual(after[name][1], before[name][1], name)
        digest = base64.urlsafe_b64encode(hashlib.sha256(self.bom.read_bytes()).digest()).rstrip(b"=").decode()
        rows = list(csv.reader(io.StringIO(after[record][1].decode())))
        self.assertIn([added, f"sha256={digest}", str(len(self.bom.read_bytes()))], rows)

    def test_second_sbom_is_refused(self):
        sbom.embed(self.wheel, self.bom)
        with self.assertRaises(SystemExit):
            sbom.embed(self.wheel, self.bom)

    def test_verify_finds_problems(self):
        self.assertEqual(sbom.verify(self.wheel), ["expected one SBOM, found 0"])
        sbom.embed(self.wheel, self.bom)
        good = self.wheel.read_bytes()
        record, inside = f"{self.folder}/RECORD", f"{self.folder}/sboms/{self.bom.name}"
        for name, data, expected in (
                ("cli.py", b"changed", "wrong hash or size in RECORD: cli.py"),
                (inside, b"{}", f"wrong hash or size in RECORD: {inside}"),
                (record, f"{record},,\n".encode(), "not in RECORD: cli.py")):
            with self.subTest(name):
                self.wheel.write_bytes(good)
                self.change(name, data)
                self.assertIn(expected, sbom.verify(self.wheel))

    def test_sbom_for_other_code_is_found(self):
        self.bom.write_text(self.bom.read_text().replace(hashlib.sha256((source_scan.SRC / "cli.py").read_bytes()).hexdigest(), "0" * 64))
        sbom.embed(self.wheel, self.bom)
        self.assertEqual(sbom.verify(self.wheel), ["the SBOM does not match: src/cli.py"])


if __name__ == "__main__":
    unittest.main()
