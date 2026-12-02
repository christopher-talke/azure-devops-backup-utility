"""Pull request backup: details, threads, work items, labels and iterations."""

from __future__ import annotations

import logging

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)

_DETAILS = (("threads", "pullRequestThreads"), ("work_items", "pullRequestWorkItems"),
            ("labels", "pullRequestLabels"), ("iterations", "pullRequestIterations"))


def backup_pull_requests(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                         pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                         timeout: int = 120) -> None:
    if dry_run:
        logger.info("[DRY-RUN] Would export pull requests for %s", project_name)
        return
    ex = Exporter(inventory, "pull_requests", org_url, project_name, pat=pat, timeout=timeout)
    try:
        repos = azcli.az("repos", "list", org_url=org_url, project=project_name, timeout=timeout)
    except Exception as exc:
        ex.error("repos", exc)
        return
    for repo in repos or []:
        folder = paths.pull_requests_dir(project_name) / safe_name(repo["name"])
        try:
            # "git pullRequests" resolves to the project route, so the repository
            # must be a search filter. A route parameter would be ignored.
            prs = ex.fetch("git", "pullRequests", page_size=100, query_parameters={
                "searchCriteria.status": "all", "searchCriteria.repositoryId": repo["id"]})
            if since:
                prs = [p for p in prs if p.get("status") == "active"
                       or max(p.get("creationDate", ""), p.get("closedDate", "")) >= since]
            prs = prs[:max_items or None]
            ex.save(f"{repo['name']}/pull_requests", folder / "pull_requests.json", prs)
        except Exception as exc:
            ex.error(f"{repo['name']}/pull_requests", exc)
            continue
        for pr in prs:
            pid = str(pr["pullRequestId"])
            for name, resource in _DETAILS:
                ex.export(f"{repo['name']}/{pid}/{name}", folder / pid / f"{name}.json", "git", resource,
                          route_parameters={"repositoryId": repo["id"], "pullRequestId": pid}, paginate=False)
