"""Write CycloneDX SBOMs. The same source always gives the same file.

    python tools/sbom.py build DIST        write the SBOMs into DIST
    python tools/sbom.py embed WHEEL SBOM  put an SBOM inside the wheel (PEP 770)
    python tools/sbom.py verify WHEEL      check every file in the wheel against RECORD, and the SBOM
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_scan as scan  # noqa: E402

ROOT = scan.ROOT
REPO = "https://github.com/christopher-talke/azure-devops-backup-utility"


def version() -> str:
    return re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M).group(1)  # type: ignore[union-attr]


def python_lock(path: Path) -> list[dict]:
    """Packages in a uv lock file, with their hashes."""
    out: dict[tuple[str, str], dict] = {}
    for block in re.split(r"\n(?=[a-z0-9])", path.read_text()):
        match = re.match(r"([A-Za-z0-9._-]+)==([^\s;\\]+)", block)
        if match:
            name, ver = match.groups()
            out[(name, ver)] = {"name": name, "version": ver, "purl": f"pkg:pypi/{name}@{ver}",
                                "link": f"https://pypi.org/project/{name}/{ver}/",
                                "sha256": re.findall(r"sha256:([0-9a-f]{64})", block)}
    return [out[k] for k in sorted(out)]


def npm_lock() -> list[dict]:
    """Packages in the website lock file, with their licence and hash."""
    out: dict[tuple[str, str], dict] = {}
    for path, info in json.loads((ROOT / "website/package-lock.json").read_text())["packages"].items():
        if not path or info.get("link"):
            continue
        name, ver = info.get("name") or path.rsplit("node_modules/", 1)[-1], info["version"]
        out[(name, ver)] = {"name": name, "version": ver, "purl": f"pkg:npm/{name.replace('@', '%40')}@{ver}",
                            "link": f"https://www.npmjs.com/package/{name}/v/{ver}",
                            "sha512": info.get("integrity", ""), "license": info.get("license", "")}
    return [out[k] for k in sorted(out)]


def check() -> list[str]:
    problems = []
    if f'"version": "{version()}"' not in (ROOT / "src/inventory.py").read_text():
        problems.append("src/inventory.py: version does not match pyproject.toml")
    for wanted, lock in (("dashboard/requirements.txt", "dashboard/requirements.lock"),
                         ("tools/build-requirements.txt", "tools/build-requirements.lock")):
        locked = {d["name"]: d for d in python_lock(ROOT / lock)}
        for line in (ROOT / wanted).read_text().splitlines():
            match = re.match(r"([A-Za-z0-9._-]+)", line)
            if not match or line.startswith("#"):
                continue
            if match[1] not in locked:
                problems.append(f"{lock}: {match[1]} is missing")
        problems += [f"{lock}: {d['name']} has no hash" for d in locked.values() if not d["sha256"]]
    if re.search(r"^dependencies\s*=", (ROOT / "pyproject.toml").read_text(), re.M):
        problems.append("pyproject.toml: the tool now has dependencies; add them to tools/sbom.py and the docs")
    return problems


def _component(dep: dict) -> dict:
    out: dict = {"type": "library", "bom-ref": dep["purl"], "name": dep["name"], "version": dep["version"], "purl": dep["purl"]}
    # A package has one hash per download file, so all are listed as references.
    if dep.get("sha256"):
        out["externalReferences"] = [{"type": "distribution", "url": dep["link"],
                                      "hashes": [{"alg": "SHA-256", "content": h} for h in sorted(dep["sha256"])]}]
    if dep.get("sha512", "").startswith("sha512-"):
        out["hashes"] = [{"alg": "SHA-512", "content": base64.b64decode(dep["sha512"][7:]).hex()}]
    if dep.get("license"):
        out["licenses"] = [{"expression": dep["license"]}]
    return out


def _bom(name: str, components: list[dict], kind: str, dependencies: list[str], note: str) -> dict:
    root_ref = f"pkg:github/christopher-talke/azure-devops-backup-utility@{version()}#{name}"
    epoch = os.environ.get("SOURCE_DATE_EPOCH") or subprocess.run(
        ["git", "-C", str(ROOT), "log", "-1", "--format=%ct"], capture_output=True, text=True, check=True).stdout.strip()
    bom = {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json", "bomFormat": "CycloneDX", "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "timestamp": datetime.fromtimestamp(int(epoch), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "component": {"type": kind, "bom-ref": root_ref, "name": name, "version": version(),
                          "licenses": [{"license": {"id": "MIT"}}],
                          "externalReferences": [{"type": "vcs", "url": REPO}]},
            "properties": [{"name": "note", "value": note}]},
        "components": components,
        "dependencies": [{"ref": root_ref, "dependsOn": sorted(dependencies)}],
    }
    digest = hashlib.sha256(json.dumps(bom, sort_keys=True).encode()).hexdigest()
    bom["serialNumber"] = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, REPO + digest)}"
    return bom


def tool_bom() -> dict:
    components, depends = [], []
    for e in json.loads((ROOT / "transparency/external.json").read_text())["external"]:
        ref = "external:" + e["name"].lower().replace(" ", "-")
        components.append({"type": "library" if "import" in e else "application", "bom-ref": ref, "name": e["name"],
                           "scope": "required" if e["needed"] == "Always" else "optional",
                           "description": f"{e['why']}. Not included in the package. Needed: {e['needed']}. Version: {e['version']}.",
                           "externalReferences": [{"type": "website", "url": e["link"]}]})
        depends.append(ref)
    for path in scan.files():
        components.append({"type": "file", "bom-ref": "file:" + scan.rel(path), "name": scan.rel(path),
                           "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(path.read_bytes()).hexdigest()}]})
    return _bom("ado-backup", components, "application", depends,
                "No third-party packages are included. Versions of the outside programs depend on your computer.")


def write_all(dist: Path) -> None:
    dist.mkdir(parents=True, exist_ok=True)
    boms = {"ado-backup": tool_bom()}
    for name, deps, note in (
            ("ado-backup-dashboard", python_lock(ROOT / "dashboard/requirements.lock"),
             "Resolved when the lock file was made. Your Azure deployment may install newer versions."),
            ("ado-backup-website", npm_lock(), "Used only to build the docs website. Not part of the tool."),
            ("ado-backup-build", python_lock(ROOT / "tools/build-requirements.lock"),
             "Used only to build the release. Not part of the tool.")):
        boms[name] = _bom(name, [_component(d) for d in deps], "application", [d["purl"] for d in deps], note)
    for name, bom in boms.items():
        path = dist / f"{name}-{version()}.cdx.json"
        path.write_text(json.dumps(bom, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"{path}: {len(bom['components'])} components")


def embed(wheel: Path, bom: Path) -> None:
    """Add the SBOM as .dist-info/sboms/ and list it in RECORD."""
    with zipfile.ZipFile(wheel) as old:
        items = [(i, old.read(i)) for i in old.infolist()]
    record = next(i for i, _ in items if i.filename.endswith(".dist-info/RECORD"))
    folder = record.filename.rsplit("/", 1)[0]
    name, data = f"{folder}/sboms/{bom.name}", bom.read_bytes()
    if any(i.filename == name for i, _ in items):
        raise SystemExit("The wheel already has this SBOM")
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    out = io.StringIO()
    # RECORD lists a hash for every file except itself.
    csv.writer(out, lineterminator="\n").writerow([name, f"sha256={digest}", len(data)])
    added = zipfile.ZipInfo(name, record.date_time)
    added.create_system = record.create_system
    added.compress_type, added.external_attr = zipfile.ZIP_DEFLATED, record.external_attr
    part = wheel.with_suffix(".part")
    with zipfile.ZipFile(part, "w") as new:
        for info, content in items:
            if info is record:
                new.writestr(added, data)
                content = out.getvalue().encode() + content
            new.writestr(info, content)
    part.replace(wheel)


def verify(wheel: Path) -> list[str]:
    """Problems in the finished wheel. An empty list means it is sound."""
    problems: list[str] = []
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
        if zf.testzip():
            problems.append(f"damaged file: {zf.testzip()}")
        if len(names) != len(set(names)):
            problems.append("a file is in the wheel twice")
        records = [n for n in names if n.endswith(".dist-info/RECORD")]
        if len(records) != 1:
            return problems + ["the wheel needs exactly one RECORD"]
        rows = list(csv.reader(io.StringIO(zf.read(records[0]).decode())))
        listed = {row[0]: row for row in rows}
        if len(listed) != len(rows):
            problems.append("RECORD lists a file twice")
        problems += [f"not in RECORD: {n}" for n in sorted(set(names) - set(listed))]
        problems += [f"in RECORD but missing: {n}" for n in sorted(set(listed) - set(names))]
        for name in sorted(set(names) & set(listed) - {records[0]}):
            data = zf.read(name)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            if listed[name][1:] != [f"sha256={digest}", str(len(data))]:
                problems.append(f"wrong hash or size in RECORD: {name}")
        folder = records[0].rsplit("/", 1)[0] + "/sboms/"
        boms = [n for n in names if n.startswith(folder)]
        if len(boms) != 1:
            return problems + [f"expected one SBOM, found {len(boms)}"]
        try:
            bom = json.loads(zf.read(boms[0]))
            files = {c["name"]: c["hashes"][0]["content"] for c in bom["components"] if c["type"] == "file"}
            if bom["bomFormat"] != "CycloneDX" or bom["metadata"]["component"]["version"] != folder.split("-")[1].removesuffix(".dist"):
                problems.append("the SBOM format or version is wrong")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            return problems + [f"the SBOM cannot be read: {exc!r}"]
        # The SBOM must describe exactly the code in this wheel.
        code = {"src/" + n: hashlib.sha256(zf.read(n)).hexdigest() for n in names if n.endswith(".py")}
        problems += [f"the SBOM does not match: {n}" for n in sorted(set(code) | set(files)) if code.get(n) != files.get(n)]
    return problems


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        write_all(Path(sys.argv[2]))
    elif len(sys.argv) == 4 and sys.argv[1] == "embed":
        embed(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        found = verify(Path(sys.argv[2]))
        for problem in found:
            print(f"ERROR {problem}")
        if found:
            raise SystemExit(1)
        print("The wheel, its RECORD and its SBOM match")
    else:
        raise SystemExit(__doc__)
