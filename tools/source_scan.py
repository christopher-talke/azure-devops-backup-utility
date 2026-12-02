"""Read src/ without running it and list every request, command and import.

Anything this cannot work out is an error, so nothing is left out silently.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
# These pass on values given by their callers, so the callers are listed instead.
PASS_THROUGH = {"src/export.py", "src/azcli.py"}
# The only files that may start programs or open network connections.
MAY_RUN = {"src/azcli.py", "src/verify.py", "src/restore.py"}
MAY_CONNECT = {"src/azcli.py"}
NETWORK_MODULES = {"urllib.request", "http", "http.client", "socket", "ssl", "smtplib", "ftplib",
                   "asyncio", "socketserver", "xmlrpc", "telnetlib", "webbrowser"}
RUN_NAMES = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}


class ScanError(Exception):
    pass


@dataclass(frozen=True)
class Site:
    file: str
    line: int


def files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def parse(path: Path) -> ast.Module:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            child.parent = node  # type: ignore[attr-defined]
    return tree


def parents(node: ast.AST):
    while hasattr(node, "parent"):
        node = node.parent
        yield node


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{dotted(node.value)}.{node.attr}"
    return node.id if isinstance(node, ast.Name) else "?"


def _assigned(node: ast.AST, name: str) -> ast.expr | None:
    """The value given to *name* in the nearest enclosing function, then the module."""
    for scope in parents(node):
        if not isinstance(scope, (ast.FunctionDef, ast.Module)):
            continue
        for item in ast.walk(scope):
            if not isinstance(item, ast.Assign):
                continue
            for target in item.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return item.value
                if isinstance(target, ast.Tuple) and isinstance(item.value, ast.Tuple):
                    for t, v in zip(target.elts, item.value.elts):
                        if isinstance(t, ast.Name) and t.id == name:
                            return v
    return None


def strings(node: ast.expr, where: str) -> list[str]:
    """Every fixed text this expression can be."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.Name):
        for loop in parents(node):
            if not isinstance(loop, ast.For) or not isinstance(loop.target, (ast.Tuple, ast.Name)):
                continue
            names = loop.target.elts if isinstance(loop.target, ast.Tuple) else [loop.target]
            ids = [getattr(n, "id", "") for n in names]
            if node.id not in ids:
                continue
            values = loop.iter
            if isinstance(values, ast.Name):
                values = _assigned(loop, values.id) or values
            try:
                rows = ast.literal_eval(values)
            except ValueError:
                break
            at = ids.index(node.id)
            return [row[at] if isinstance(loop.target, ast.Tuple) else row for row in rows]
    raise ScanError(f"{where}: cannot work out the value of {ast.unparse(node)!r}. Use fixed text.")


def route_keys(node: ast.expr | None, where: str) -> frozenset[str]:
    if node is None:
        return frozenset()
    if isinstance(node, ast.Name):
        value = _assigned(node, node.id)
        if value is not None:
            return route_keys(value, where)
        # "name, route = safe_name(...), {...}" is handled by _assigned.
    if isinstance(node, ast.Dict):
        out: set[str] = set()
        for key, value in zip(node.keys, node.values):
            out |= route_keys(value, where) if key is None else {k for k in strings(key, where)}
        return frozenset(out)
    raise ScanError(f"{where}: cannot work out route parameters {ast.unparse(node)!r}")


def request_key(method: str, area: str, resource: str, route: frozenset[str]) -> str:
    suffix = "{" + ",".join(sorted(route)) + "}" if route else ""
    return f"{method} {area}/{resource}{suffix}"


def requests() -> dict[str, list[Site]]:
    """Map each Azure DevOps request to the places that make it."""
    found: dict[str, set[Site]] = {}

    def add(key: str, path: Path, line: int) -> None:
        found.setdefault(key, set()).add(Site(rel(path), line))

    for path in files():
        for node in ast.walk(parse(path)):
            where = f"{rel(path)}:{getattr(node, 'lineno', 0)}"
            # Downloads in azcli.py choose their area and resource in one assignment.
            if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Tuple)
                    and [getattr(t, "id", "") for t in node.targets[0].elts][:2] == ["area", "resource"]):
                area, resource = (strings(v, where)[0] for v in node.value.elts[:2])  # type: ignore[attr-defined]
                add(f"DOWNLOAD {area}/{resource}", path, node.lineno)
            if not isinstance(node, ast.Call):
                continue
            name = dotted(node.func)
            last = name.rsplit(".", 1)[-1]
            if rel(path) in PASS_THROUGH:
                continue
            kw = {k.arg: k.value for k in node.keywords}
            if None in kw and isinstance(node.func, ast.Attribute) and last in ("export", "fetch", "invoke", "az"):
                raise ScanError(f"{where}: ** arguments hide the request")
            if last in ("export", "fetch", "invoke") and isinstance(node.func, ast.Attribute):
                args = node.args[2:4] if last == "export" else node.args[:2]
                if len(args) != 2:
                    raise ScanError(f"{where}: pass area and resource by position")
                areas, resources = strings(args[0], where), strings(args[1], where)
                # Values from one loop over pairs stay together.
                pairs = (list(zip(areas, resources)) if len(areas) == len(resources)
                         else [(a, r) for a in areas for r in resources])
                methods = strings(kw["http_method"], where) if "http_method" in kw else ["GET"]
                route = route_keys(kw.get("route_parameters"), where)
                for area, resource in pairs:
                    for method in methods:
                        add(request_key(method, area, resource, route), path, node.lineno)
            elif name == "azcli.az":
                words = []
                for arg in node.args:
                    if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)) or arg.value.startswith("-"):
                        break
                    words.append(arg.value)
                if len(words) < 2:
                    raise ScanError(f"{where}: az command is not fixed text")
                add("az " + " ".join(words), path, node.lineno)
            elif name == "azcli.git_clone":
                add("git clone --mirror", path, node.lineno)
            elif name == "azcli.http_download":
                add("HTTPS package download", path, node.lineno)
            elif name.startswith("azcli._") and last not in ("_scrub_pat", "_uses_lfs"):
                raise ScanError(f"{where}: {name} bypasses the listed request functions")
    return {k: sorted(v, key=lambda s: (s.file, s.line)) for k, v in sorted(found.items())}


def imports() -> dict[str, list[Site]]:
    """Every imported module that is neither part of Python nor in src/."""
    local = {p.stem for p in files()} | {p.name for p in SRC.iterdir() if p.is_dir()}
    found: dict[str, list[Site]] = {}
    for path in files():
        for node in ast.walk(parse(path)):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module or ""] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Call) and dotted(node.func) in ("__import__", "importlib.import_module", "exec", "eval"):
                raise ScanError(f"{rel(path)}:{node.lineno}: {dotted(node.func)} hides what is loaded")
            for name in names:
                if name in NETWORK_MODULES and rel(path) not in MAY_CONNECT:
                    raise ScanError(f"{rel(path)}:{node.lineno}: {name} is only allowed in {sorted(MAY_CONNECT)}")
                top = name.split(".")[0]
                if top not in local and top not in sys.stdlib_module_names:
                    sites = found.setdefault(top, [])
                    site = Site(rel(path), node.lineno)
                    if site not in sites:
                        sites.append(site)
    return found


def programs() -> dict[str, list[Site]]:
    """Every program started, by its command."""
    found: dict[str, list[Site]] = {}
    for path in files():
        for node in ast.walk(parse(path)):
            if not isinstance(node, ast.Call):
                continue
            name, where = dotted(node.func), f"{rel(path)}:{node.lineno}"
            if name in ("os.system", "os.popen") or name.startswith(("os.exec", "os.spawn", "os.posix_spawn")):
                raise ScanError(f"{where}: {name} is not allowed")
            if not name.startswith("subprocess.") or name.split(".")[1] not in RUN_NAMES:
                continue
            if rel(path) not in MAY_RUN:
                raise ScanError(f"{where}: only {sorted(MAY_RUN)} may start programs")
            if any(k.arg == "shell" for k in node.keywords):
                raise ScanError(f"{where}: shell= is not allowed")
            if isinstance(node.args[0], ast.Name) and node.args[0].id == "cmd":
                # cmd is built in the same file and always starts with "az" or "git".
                for item in ast.walk(parse(path)):
                    if (isinstance(item, ast.Assign) and isinstance(item.value, ast.List)
                            and any(getattr(t, "id", "") == "cmd" for t in item.targets)):
                        _add_program(found, item.value, path)
                continue
            if not isinstance(node.args[0], ast.List):
                raise ScanError(f"{where}: command is not a plain list")
            _add_program(found, node.args[0], path)
    return {k: sorted(set(v), key=lambda s: (s.file, s.line)) for k, v in sorted(found.items())}


def _add_program(found: dict[str, list[Site]], node: ast.List, path: Path) -> None:
    words: list[str] = []
    for item in node.elts:
        if isinstance(item, ast.Constant):
            words.append(str(item.value))
        else:
            words.append("...")
            if isinstance(item, ast.Starred):
                break
    if not words or words[0] not in ("az", "git"):
        raise ScanError(f"{rel(path)}:{node.lineno}: unknown program {words[:1]}")
    found.setdefault(" ".join(words), []).append(Site(rel(path), node.lineno))


def symbols() -> dict[str, Site]:
    """module.function, module.Class.method and module.CONSTANT to their place.

    Dashboard names start with "dashboard.". Example files go by their path.
    """
    found: dict[str, Site] = {}
    for path in files() + sorted((ROOT / "dashboard").rglob("*.py")):
        module = rel(path).removeprefix("src/")[:-3].replace("/", ".")

        def visit(body: list[ast.stmt], prefix: str) -> None:
            for node in body:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    found[f"{prefix}.{node.name}"] = Site(rel(path), node.lineno)
                    if isinstance(node, ast.ClassDef):
                        visit(node.body, f"{prefix}.{node.name}")
                elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                    for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                        if isinstance(target, ast.Name):
                            found[f"{prefix}.{target.id}"] = Site(rel(path), node.lineno)
        visit(parse(path).body, module)
    for path in sorted((ROOT / "examples").iterdir()):
        found[rel(path)] = Site(rel(path), 1)
    return found


def tests() -> dict[str, Site]:
    """tests/file.py Class.method to its place."""
    found: dict[str, Site] = {}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        for cls in parse(path).body:
            if isinstance(cls, ast.ClassDef):
                for node in cls.body:
                    if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                        found[f"{path.stem}.{cls.name}.{node.name}"] = Site(rel(path), node.lineno)
    return found


def constant(symbol: str) -> list[str]:
    """The values in a constant such as redact.SENSITIVE_KEYS, read from the source."""
    module, name = symbol.rsplit(".", 1)
    for node in parse(SRC / (module.replace(".", "/") + ".py")).body:
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(target, ast.Name) and target.id == name and isinstance(node.value, ast.Call):
            return sorted(ast.literal_eval(node.value.args[0]))
    raise ScanError(f"No constant {symbol}")


if __name__ == "__main__":
    for title, data in (("requests", requests()), ("programs", programs()), ("imports", imports())):
        print(f"== {title} ({len(data)})")
        for key, sites in data.items():
            print(f"{key:75} " + " ".join(f"{s.file}:{s.line}" for s in sites))
