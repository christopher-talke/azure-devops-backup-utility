"""Git repository backup: mirror clones, LFS files, refs and policies."""

from __future__ import annotations

import logging

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_git(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
               pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
               timeout: int = 120) -> None:
    """*since* is unused: mirror clones always hold the full history.

    Repository permissions are exported by the permissions scope.
    """
    if dry_run:
        logger.info("[DRY-RUN] Would clone repositories for %s", project_name)
        return
    ex = Exporter(inventory, "git", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.git_dir(project_name)
    try:
        repos = azcli.az("repos", "list", org_url=org_url, project=project_name, timeout=timeout)
        if not isinstance(repos, list):
            raise azcli.AzCliError("Repository list was not valid JSON")
        ex.save("repos", out / "repos.json", repos)
    except Exception as exc:
        ex.error("repos", exc)
        return
    ex.export("policies", out / "policies.json", "policy", "configurations")

    for repo in repos[:max_items or None]:
        name, safe = repo["name"], safe_name(repo["name"])
        if repo.get("isDisabled"):
            ex.error(name, "Repository is disabled, so it cannot be cloned")
            continue
        for label, prefix in (("branches", "heads/"), ("tags", "tags/")):
            ex.export(f"{name}/{label}", out / f"{safe}_{label}.json", "git", "refs",
                      route_parameters={"repositoryId": repo["id"]}, query_parameters={"filter": prefix})
        try:
            dest = paths.repo_dir(project_name, name)
            azcli.git_clone(repo["remoteUrl"], dest, pat=pat, timeout=max(timeout, 600))
            inventory.add("git", ex.label(name), str(dest))
        except Exception as exc:
            ex.error(name, exc)
