"""Check the transparency data against the source, and write the website pages.

    python tools/transparency.py check     stop if a claim, request or dependency is out of date
    python tools/transparency.py build     check, then write website/parts/generated/
    python tools/transparency.py docs      check that every Microsoft page exists and shows the same request
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbom  # noqa: E402
import source_scan as scan  # noqa: E402

ROOT = scan.ROOT
REPO = "https://github.com/christopher-talke/azure-devops-backup-utility"
OUT = ROOT / "website" / "parts" / "generated"
# Each bullet on these pages is a promise, so each needs a link to the code or a claim.
CLAIM_PAGES = {"README.md": "## Features", "website/guide/index.md": "## Features",
               "website/reference/security.md": "", "website/reference/verification.md": "",
               "website/guide/restore.md": ""}


def load(name: str):
    return json.loads((ROOT / "transparency" / name).read_text(encoding="utf-8"))


def structure() -> dict:
    return json.loads((ROOT / "website/structure.json").read_text(encoding="utf-8"))


def structure_code(node: dict) -> list[str]:
    return ([node["code"]] if "code" in node else []) + [c for n in node.get("children", []) for c in structure_code(n)]


def api_rows() -> dict[str, dict]:
    return {key: row for rows in load("api.json").values() for key, row in rows.items()}


def source_links() -> set[str]:
    found: set[str] = set()
    for page in (ROOT / "website").rglob("*.md"):
        if "node_modules" not in page.parts and OUT not in page.parents:
            found |= set(re.findall(r"\(src:([^)]+)\)", page.read_text(encoding="utf-8")))
    return found


def check() -> list[str]:
    problems: list[str] = []
    made, listed = scan.requests(), api_rows()
    for key in sorted(set(made) - set(listed)):
        problems.append(f"{made[key][0].file}:{made[key][0].line}: request '{key}' is missing from transparency/api.json")
    for key in sorted(set(listed) - set(made)):
        problems.append(f"transparency/api.json: '{key}' is no longer in the source")
    for key, row in listed.items():
        if not row["docs"] and not row.get("note"):
            problems.append(f"transparency/api.json: '{key}' needs a docs link, or a note that says why not")

    symbols, tests, claims = scan.symbols(), scan.tests(), load("claims.json")
    ids = {c["id"] for c in claims}
    if len(ids) != len(claims):
        problems.append("transparency/claims.json: an id is used twice")
    for claim in claims:
        if not claim["code"]:
            problems.append(f"claim '{claim['id']}' has no code")
        problems += [f"claim '{claim['id']}': no such code {s}" for s in claim["code"] if s not in symbols]
        problems += [f"claim '{claim['id']}': no such test {t}" for t in claim["tests"] if t not in tests]
    problems += [f"website: no such code src:{s}" for s in sorted(source_links()) if s not in symbols]

    problems += [f"website/structure.json: no such code {s}" for s in structure_code(structure()) if s not in symbols]

    for name, heading in CLAIM_PAGES.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        part = text.split(heading, 1)[1].split("\n## ", 1)[0] if heading else text
        for line in re.findall(r"^- .+$", part, re.M):
            if "(src:" not in line and "claims#" not in line:
                problems.append(f"{name}: no link to the code: {line[:70]}")
    for page in [ROOT / "README.md", *(p for p in (ROOT / "website").rglob("*.md") if "node_modules" not in p.parts)]:
        for used in re.findall(r"reference/claims#([\w-]+)", page.read_text(encoding="utf-8")):
            if used not in ids:
                problems.append(f"{scan.rel(page)}: no such claim '{used}'")
    cards = (ROOT / "website/index.md").read_text(encoding="utf-8").split("features:", 1)[1].split("\n---", 1)[0]
    if cards.count("- title:") != cards.count("link: /reference/claims#"):
        problems.append("website/index.md: every feature card needs a link to a claim")

    external = load("external.json")["external"]
    allowed = {e["import"] for e in external if "import" in e}
    for name, sites in scan.imports().items():
        if name not in allowed:
            problems.append(f"{sites[0].file}:{sites[0].line}: package '{name}' is missing from transparency/external.json")
    starts = {e.get("starts") for e in external}
    for command in scan.programs():
        if command.split()[0] not in starts:
            problems.append(f"program '{command}' is missing from transparency/external.json")
    problems += sbom.check()
    return problems


# --- pages -----------------------------------------------------------------

def commit() -> str:
    return os.environ.get("GITHUB_SHA") or subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def build() -> None:
    sha = commit()
    OUT.mkdir(parents=True, exist_ok=True)

    def url(site: scan.Site) -> str:
        return f"{REPO}/blob/{sha}/{site.file}#L{site.line}"

    def link(site: scan.Site) -> str:
        return f"[{site.file.rsplit('/', 1)[-1]}:{site.line}]({url(site)})"

    def links(sites) -> str:
        return "<br>".join(link(s) for s in sites)

    def cell(text: str) -> str:
        return text.replace("|", "\\|").replace("{{", "{ {")

    def write(name: str, lines: list[str]) -> None:
        (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    symbols, tests, made = scan.symbols(), scan.tests(), scan.requests()
    (OUT / "links.json").write_text(json.dumps({k: url(v) for k, v in sorted(symbols.items())}, indent=1) + "\n")
    stamp = f"Made from commit [`{sha[:7]}`]({REPO}/commit/{sha})."
    write("stamp.md", [stamp])

    lines: list[str] = []
    for section, rows in load("api.json").items():
        lines += [f"## {section}", "", "| Data | Request | Source code | Microsoft docs |", "|---|---|---|---|"]
        for key, row in rows.items():
            docs = f"[docs]({row['docs']})" if row["docs"] else "None"
            if row.get("note"):
                docs += "<br>" + row["note"]
            lines.append(f"| {cell(row['data'])} | `{cell(key).replace('{', ' {', 1).replace(',', ', ')}` | {links(made[key])} | {docs} |")
        lines.append("")
    write("api.md", lines)

    lines, group = [], ""
    for claim in load("claims.json"):
        if claim["group"] != group:
            group = claim["group"]
            lines += [f"## {group} {{#about-{group.lower().replace(chr(32), chr(45))}}}", ""]
        lines += [f"### {claim['claim']} {{#{claim['id']}}}", "",
                  "- **Code:** " + ", ".join(f"[{s}]({url(symbols[s])})" for s in claim["code"]),
                  "- **Test:** " + (", ".join(f"[{t.split('.')[-1]}]({url(tests[t])})" for t in claim["tests"])
                                    or "No automated test yet")]
        if claim["limit"]:
            lines.append(f"- **Limit:** {claim['limit']}")
        lines.append("")
    write("claims.md", lines)

    write("secret-names.md", [", ".join(f"`{k}`" for k in scan.constant("redact.SENSITIVE_KEYS"))])
    write("secret-paths.md", [f"- `{k}`" for k in scan.constant("redact.SENSITIVE_PATHS")])

    def tree(node: dict, depth: int) -> list[str]:
        out = [f"{'  ' * depth}{node['name']}".ljust(44) + f"  {node['note']}"]
        for child in node.get("children", []):
            out += tree(child, depth + 1)
        return out
    write("tree.md", ["```", "ado-backup/{host}/{org}/", *tree(structure(), 1), "```"])

    used = scan.imports()
    lines = ["| Needs | When | Version | Why |", "|---|---|---|---|"]
    for e in load("external.json")["external"]:
        where = f"<br>{links(used[e['import']])}" if e.get("import") in used else ""
        lines.append(f"| [{e['name']}]({e['link']}) | {e['needed']} | {e['version']} | {e['why']}{where} |")
    write("external.md", lines)
    write("programs.md", ["| Command | Source code |", "|---|---|"]
          + [f"| `{cell(k)}` | {links(v)} |" for k, v in scan.programs().items()])
    for name, data in (("dashboard", sbom.python_lock(ROOT / "dashboard/requirements.lock")),
                       ("build", sbom.python_lock(ROOT / "tools/build-requirements.lock")),
                       ("website", sbom.npm_lock())):
        write(f"deps-{name}.md", [f"{len(data)} packages.", "", "| Package | Version |", "|---|---|"]
              + [f"| [{d['name']}]({d['link']}) | {d['version']} |" for d in data])
    print(f"Wrote {len(list(OUT.iterdir()))} files for {sha[:7]}")


# --- Microsoft docs --------------------------------------------------------

def _shape(path: str) -> str:
    """Compare paths without names in braces, case or optional team parts."""
    path = path.split("?")[0].split("_apis/", 1)[-1]
    return re.sub(r"/\{[^}]*\}", "/{}", path).lower().rstrip("/")


def check_docs() -> list[str]:
    routes = json.loads((ROOT / "tests/fixtures/routes.json").read_text())

    def one(item) -> str:
        key, row = item
        if not row["docs"]:
            return ""
        try:
            request = urllib.request.Request(row["docs"], headers={"User-Agent": "docs-link-check"})
            with urllib.request.urlopen(request, timeout=60) as response:
                text = html.unescape(response.read().decode("utf-8", "replace"))
        except OSError as exc:
            return f"{key}: {row['docs']}: {exc}"
        match = re.match(r"(GET|POST|DOWNLOAD) (\w+)/(\w+)(?:\{(.*)\})?$", key)
        if not match or row.get("note"):
            return ""
        method, area, resource, _ = match.groups()
        shown = {_shape(p) for p in re.findall(("GET" if method == "DOWNLOAD" else method) + r" https?://[^\s<]+", text)}
        known = {_shape(t.replace("{area}", a).replace("{resource}", r))
                 for _, a, r, t, _ in routes if (a.lower(), r.lower()) == (area.lower(), resource.lower())}
        # The last part of a route may be an optional ID.
        known |= {k.removesuffix("/{}") for k in known} | {re.sub(r"(/\{\})+$", "", k) for k in known}
        return "" if shown & known else f"{key}: the page shows {sorted(shown)[:2]}, not {sorted(known)[:3]}"

    with ThreadPoolExecutor(6) as pool:
        return [p for p in pool.map(one, api_rows().items()) if p]


def main() -> int:
    action = sys.argv[1] if len(sys.argv) > 1 else "check"
    if action not in ("check", "build", "docs"):
        print(__doc__)
        return 2
    try:
        problems = check_docs() if action == "docs" else check()
    except scan.ScanError as exc:
        problems = [str(exc)]
    for problem in problems:
        print(f"ERROR {problem}")
    if problems:
        return 1
    if action == "build":
        build()
    print("Transparency check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
