"""Test plans backup: plans, suites, cases, points, configurations and variables."""

from __future__ import annotations

import logging

from export import Exporter
from inventory import Inventory
from paths import BackupPaths

logger = logging.getLogger(__name__)


def backup_testplans(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                     pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                     timeout: int = 120) -> None:
    """*since* is unused: the Test Plans API has no date filter."""
    if dry_run:
        logger.info("[DRY-RUN] Would export test plans for %s", project_name)
        return
    ex = Exporter(inventory, "testplans", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.testplans_dir(project_name)
    ex.export("configurations", out / "configurations.json", "testplan", "configurations")
    ex.export("variables", out / "variables.json", "testplan", "variables")
    plans = ex.export("plans", out / "plans.json", "testplan", "plans",
                      query_parameters={"includePlanDetails": "true"})
    for plan in (plans or [])[:max_items or None]:
        pid = str(plan["id"])
        folder = out / pid
        suites = ex.export(f"plans/{pid}/suites", folder / "suites.json", "testplan", "suites",
                           route_parameters={"planId": pid}, query_parameters={"expand": "children"})
        for suite in suites or []:
            route = {"planId": pid, "suiteId": str(suite["id"])}
            for name, resource in (("cases", "suitetestcase"), ("points", "testpoint")):
                ex.export(f"plans/{pid}/suites/{suite['id']}/{name}", folder / f"suite_{suite['id']}_{name}.json",
                          "testplan", resource, route_parameters=route)
