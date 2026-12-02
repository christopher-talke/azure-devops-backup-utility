"""The folder list in the docs must match the files a real run writes."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import test_runlog

TREE = json.loads((Path(__file__).resolve().parent.parent / "website/structure.json").read_text(encoding="utf-8"))


def patterns(node, above="", rare=False):
    """Each documented file as a regular expression, and whether a plain run may lack it."""
    rare = rare or node.get("rare", False)
    name = re.sub(r"\\\{\w+\\\}", "[^/]+", re.escape(node["name"])).replace("…", ".+")
    if "children" not in node:
        yield above + name, rare
    for child in node.get("children", []):
        yield from patterns(child, above + name, rare)


class TestStructure(unittest.TestCase):
    def test_docs_match_a_real_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_runlog.TestSavedLog().backup(tmp)
            base = next(Path(tmp).glob("*/*"))
            files = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
        listed = list(patterns(TREE))
        for name in sorted(files):
            self.assertTrue(any(re.fullmatch(p, name) for p, _ in listed), f"not in website/structure.json: {name}")
        for pattern, rare in listed:
            if not rare:
                self.assertTrue(any(re.fullmatch(pattern, f) for f in files), f"no longer written: {pattern}")


if __name__ == "__main__":
    unittest.main()
