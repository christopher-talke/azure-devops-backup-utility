"""Azure Artifacts backup: feeds, package versions and, optionally, package files."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_artifacts(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                     pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                     timeout: int = 120, package_files: bool = False) -> None:
    """Back up feeds owned by one project, or org-wide feeds when *project_name* is empty."""
    if dry_run:
        logger.info("[DRY-RUN] Would export artifacts for %s", project_name or "organisation")
        return
    ex = Exporter(inventory, "artifacts", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.artifacts_dir(project_name) if project_name else paths.org_file("artifacts")
    try:
        feeds = ex.fetch("packaging", "feeds")
        # The organisation list also contains project feeds; those are exported with their project.
        if not project_name:
            feeds = [f for f in feeds if not f.get("project")]
        ex.save("feeds", out / "feeds.json", feeds)
    except Exception as exc:
        ex.error("feeds", exc)
        return
    for feed in feeds:
        name, route = safe_name(feed["name"]), {"feedId": feed["id"]}
        for kind in ("permissions", "retentionpolicies", "views"):
            ex.export(f"feeds/{name}/{kind}", out / f"feed_{name}_{kind}.json", "packaging", kind,
                      route_parameters=route)
        packages = ex.export(f"feeds/{name}/packages", out / f"feed_{name}_packages.json",
                             "packaging", "packages", route_parameters=route, page_size=500,
                             query_parameters={"includeAllVersions": "true"})
        if package_files:
            for package in (packages or [])[:max_items or None]:
                for version in package.get("versions", []):
                    _download(ex, out / "files" / name, feed, package, version)


def _download(ex: Exporter, folder: Path, feed: dict[str, Any], package: dict[str, Any],
              version: dict[str, Any]) -> None:
    kind = package["protocolType"].lower()
    pkg, ver = package["name"], version["version"]
    label = f"feeds/{feed['name']}/files/{kind}/{pkg}/{ver}"
    dest = folder / kind / safe_name(pkg) / safe_name(ver)
    q = azcli.quote
    try:
        if kind == "upack":
            scope = ["--scope", "project"] if ex.project else ["--scope", "organization"]
            dest.mkdir(parents=True, exist_ok=True)
            azcli.az("artifacts", "universal", "download", "--feed", feed["id"], "--name", pkg,
                     "--version", ver, "--path", str(dest), *scope,
                     org_url=ex.org_url, project=ex.project, timeout=max(ex.timeout, 600))
            ex.inventory.add("artifacts", ex.label(label), str(dest))
            return
        org = ex.org_url.rstrip("/").split("/")[-1]
        base = f"https://pkgs.dev.azure.com/{org}/" + (f"{q(ex.project)}/" if ex.project else "")
        base += f"_apis/packaging/feeds/{feed['id']}/{kind}"
        if kind in ("nuget", "npm"):
            path = f"@{q(pkg[1:].split('/')[0])}/{q(pkg.split('/')[1])}" if pkg.startswith("@") else q(pkg)
            urls = [(f"{base}/packages/{path}/versions/{q(ver)}/content",
                     f"{safe_name(pkg)}.{safe_name(ver)}.{'nupkg' if kind == 'nuget' else 'tgz'}")]
        elif kind in ("pypi", "maven"):
            detail = ex.fetch("packaging", "versions", paginate=False, route_parameters={
                "feedId": feed["id"], "packageId": package["id"], "packageVersionId": version["id"]})
            files = [f["name"] for f in detail.get("files", [])]
            if not files:
                raise azcli.AzCliError("no files listed for this version")
            if kind == "pypi":
                prefix = f"{base}/packages/{q(pkg)}/versions/{q(ver)}"
            else:
                group, artifact = pkg.split(":", 1)
                prefix = f"{base}/{q(group)}/{q(artifact)}/{q(ver)}"
            urls = [(f"{prefix}/{q(f)}/content", safe_name(f)) for f in files]
        else:
            raise azcli.AzCliError(f"{kind} package files are not supported")
        for url, filename in urls:
            azcli.http_download(url + "?api-version=7.2-preview.1", dest / filename, pat=ex.pat,
                                timeout=max(ex.timeout, 600))
            ex.inventory.add("artifacts", ex.label(f"{label}/{filename}"), str(dest / filename))
    except Exception as exc:
        ex.error(label, exc)
