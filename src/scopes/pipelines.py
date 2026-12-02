"""Pipelines backup: definitions, runs, logs, library and classic releases."""

from __future__ import annotations

import logging

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths

logger = logging.getLogger(__name__)

# name, area, resource: each is a documented project-level list.
_LISTS = (
    ("environments", "distributedtask", "environments"),
    ("secure_files", "distributedtask", "securefiles"),
    ("task_groups", "distributedtask", "taskgroups"),
    ("variable_groups", "distributedtask", "variablegroups"),
    ("queues", "distributedtask", "queues"),
    ("service_connections", "serviceendpoint", "endpoints"),
)


def backup_pipelines(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                     pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                     timeout: int = 120) -> None:
    """Back up everything under Pipelines for a project."""
    if dry_run:
        logger.info("[DRY-RUN] Would export pipelines for %s", project_name)
        return
    ex = Exporter(inventory, "pipelines", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.pipelines_dir(project_name)

    definitions = ex.export("pipelines", out / "pipelines.json", "build", "definitions",
                            query_parameters={"includeAllProperties": "true"})
    for item in definitions or []:
        ex.export(f"definitions/{item['id']}", out / "definitions" / f"{item['id']}.json",
                  "build", "definitions", route_parameters={"definitionId": str(item["id"])}, paginate=False)
    releases = ex.export("release_definitions", out / "release_definitions.json", "release", "definitions")
    for item in releases or []:
        ex.export(f"release_definitions/{item['id']}", out / "release_definitions" / f"{item['id']}.json",
                  "release", "definitions", route_parameters={"definitionId": str(item["id"])}, paginate=False)
    for name, area, resource in _LISTS:
        ex.export(name, out / f"{name}.json", area, resource)

    query = {"queryOrder": "queueTimeDescending"}
    if since:
        query["minTime"] = since
    if max_items:
        query["$top"] = str(max_items)
    runs = ex.export("runs_index", out / "runs_index.json", "build", "builds",
                     query_parameters=query, paginate=not max_items)
    for run in runs or []:
        _export_logs(ex, paths, project_name, run["id"])


def _export_logs(ex: Exporter, paths: BackupPaths, project_name: str, build_id: int) -> None:
    try:
        logs = ex.fetch("build", "logs", route_parameters={"buildId": str(build_id)}, paginate=False)
    except Exception as exc:
        ex.error(f"runs/{build_id}/logs", exc)
        return
    for log in logs if isinstance(logs, list) else []:
        dest = paths.pipelines_logs_dir(project_name, build_id) / f"{log['id']}.txt"
        name = f"runs/{build_id}/logs/{log['id']}"
        try:
            azcli.download_binary(
                f"{ex.org_url}/{azcli.quote(project_name)}/_apis/build/builds/{build_id}/logs/{log['id']}",
                dest, timeout=ex.timeout)
            ex.inventory.add("pipelines", ex.label(name), str(dest))
        except Exception as exc:
            ex.error(name, exc)
