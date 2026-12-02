"""Dashboard backup, including every team's dashboards and widgets."""

from __future__ import annotations

import logging

from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_dashboards(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                      pat: str = "", dry_run: bool = False, timeout: int = 120) -> None:
    """The project list covers all teams; each full dashboard includes its widgets."""
    if dry_run:
        logger.info("[DRY-RUN] Would export dashboards for %s", project_name)
        return
    ex = Exporter(inventory, "dashboards", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.dashboards_dir(project_name)
    boards = ex.export("dashboards", out / "dashboards.json", "dashboard", "dashboards")
    for item in boards or []:
        route = {"dashboardId": item["id"]}
        if item.get("dashboardScope") == "project_Team" and item.get("groupId"):
            route["team"] = item["groupId"]
        ex.export(f"dashboards/{item['name']}", out / f"{safe_name(item['name'])}_{item['id']}.json",
                  "dashboard", "dashboards", route_parameters=route, paginate=False)
