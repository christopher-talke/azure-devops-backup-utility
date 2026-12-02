"""Wiki backup: a full Git mirror of each wiki, plus its page tree."""

from __future__ import annotations

import logging

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_wikis(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                 pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                 timeout: int = 120) -> None:
    """The Git mirror holds page text, history and images.

    Code wikis live in an ordinary repository, which the git scope clones.
    """
    if dry_run:
        logger.info("[DRY-RUN] Would export wikis for %s", project_name)
        return
    ex = Exporter(inventory, "wikis", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.wikis_dir(project_name)
    wikis = ex.export("wikis", out / "wikis.json", "wiki", "wikis")
    for wiki in wikis or []:
        name = safe_name(wiki["name"])
        ex.export(f"wikis/{name}/pages", out / f"wiki_{name}_pages.json", "wiki", "pages",
                  route_parameters={"wikiIdentifier": wiki["id"]}, paginate=False,
                  query_parameters={"path": "/", "recursionLevel": "full", "includeContent": "true"})
        if wiki.get("type") == "codeWiki":
            continue
        try:
            dest = out / f"{name}.git"
            azcli.git_clone(f"{org_url}/{azcli.quote(project_name)}/_git/{wiki['repositoryId']}",
                            dest, pat=pat, timeout=max(timeout, 600))
            inventory.add("wikis", ex.label(f"wikis/{name}/repository"), str(dest))
        except Exception as exc:
            ex.error(f"wikis/{name}/repository", exc)
