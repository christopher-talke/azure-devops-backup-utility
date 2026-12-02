"""Organisation-level backup."""

from __future__ import annotations

import logging

from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_org(paths: BackupPaths, inventory: Inventory, org_url: str, *, pat: str = "",
               dry_run: bool = False, timeout: int = 120) -> None:
    """Export identities, pools, processes, hooks and notification settings."""
    logger.info("Backing up organisation-level data …")
    if dry_run:
        logger.info("[DRY-RUN] Would export organisation data")
        return
    ex = Exporter(inventory, "org", org_url, pat=pat, timeout=timeout)
    out = paths.org_file

    ex.export("users", out("users.json"), "graph", "users")
    groups = ex.export("groups", out("groups.json"), "graph", "groups")
    ex.export("service_principals", out("service_principals.json"), "graph", "serviceprincipals")

    # Memberships are per subject: "down" lists the members of each group.
    memberships = []
    for group in groups or []:
        try:
            memberships.extend(ex.fetch(
                "graph", "memberships", route_parameters={"subjectDescriptor": group["descriptor"]},
                query_parameters={"direction": "down"}) or [])
        except Exception as exc:
            ex.error(f"memberships/{group.get('displayName', 'unknown')}", exc)
    if groups is not None:
        ex.save("memberships", out("memberships.json"), memberships)

    ex.export("agent_pools", out("agent_pools.json"), "distributedtask", "pools")
    ex.export("service_hooks", out("service_hooks.json"), "hooks", "subscriptions")
    ex.export("notification_subscriptions", out("notification_subscriptions.json"),
              "notification", "subscriptions")

    processes = ex.export("processes", out("processes.json"), "processes", "processes")
    for process in processes or []:
        pid, name = process["typeId"], safe_name(process["name"])
        folder = out("processes") / name
        types = ex.export(f"processes/{name}/work_item_types", folder / "work_item_types.json",
                          "processes", "workItemTypes", route_parameters={"processId": pid},
                          query_parameters={"$expand": "states,behaviors,layout"})
        ex.export(f"processes/{name}/fields", folder / "fields.json",
                  "processes", "fields", route_parameters={"processId": pid})
        ex.export(f"processes/{name}/behaviors", folder / "behaviors.json",
                  "processes", "behaviors", route_parameters={"processId": pid})
        for wit in types or []:
            ref = wit["referenceName"]
            ex.export(f"processes/{name}/rules/{ref}", folder / "rules" / f"{safe_name(ref)}.json",
                      "processes", "rules", route_parameters={"processId": pid, "witRefName": ref})
