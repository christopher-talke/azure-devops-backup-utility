"""Boards backup: work items, queries, tags and every team's boards."""

from __future__ import annotations

import logging
from typing import Any

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name
from scopes.projects import list_teams

logger = logging.getLogger(__name__)


def backup_boards(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str, *,
                  pat: str = "", dry_run: bool = False, max_items: int = 0, since: str = "",
                  timeout: int = 120) -> None:
    if dry_run:
        logger.info("[DRY-RUN] Would export boards for %s", project_name)
        return
    ex = Exporter(inventory, "boards", org_url, project_name, pat=pat, timeout=timeout)
    out = paths.boards_dir(project_name)
    _queries(ex, out)
    ex.export("tags", out / "tags.json", "wit", "tags")
    ex.export("fields", out / "fields.json", "wit", "fields")
    ex.export("plans", out / "delivery_plans.json", "work", "plans")
    ex.export("process_configuration", out / "process_configuration.json", "work",
              "processconfiguration", paginate=False)
    _work_items(ex, paths, max_items, since)
    _deleted(ex, out)
    try:
        teams = list_teams(org_url, project_name, timeout=timeout)
    except Exception as exc:
        ex.error("teams", exc)
        return
    for team in teams:
        _team(ex, out / "teams" / safe_name(team["name"]), team)


def _queries(ex: Exporter, out: Any) -> None:
    """The API returns at most two levels per call, so walk deeper folders."""
    params = {"$depth": "2", "$expand": "all"}

    def fill(node: dict[str, Any]) -> None:
        if node.get("hasChildren") and not node.get("children"):
            node.update(ex.fetch("wit", "queries", route_parameters={"query": node["id"]},
                                 query_parameters=params, paginate=False))
        for child in node.get("children") or []:
            fill(child)

    try:
        roots = ex.fetch("wit", "queries", query_parameters=params)
        for root in roots:
            fill(root)
        ex.save("queries", out / "queries.json", roots)
    except Exception as exc:
        ex.error("queries", exc)


def _work_items(ex: Exporter, paths: BackupPaths, max_items: int, since: str) -> None:
    # ``az boards query`` stops at 1000 items, so call the WIQL API and page by
    # ID (the API itself rejects results above 20000).
    where = "[System.TeamProject] = '" + ex.project.replace("'", "''") + "'"
    if since:
        where += f" AND [System.ChangedDate] >= '{since}'"
    page = 10000
    ids: list[int] = []
    try:
        while True:
            last = ids[-1] if ids else 0
            # timePrecision is only allowed when the date includes a time.
            query = {"$top": str(page)}
            if "T" in since:
                query["timePrecision"] = "true"
            result = ex.fetch("wit", "wiql", http_method="POST", paginate=False, query_parameters=query, body={
                "query": f"SELECT [System.Id] FROM WorkItems WHERE {where} "
                         f"AND [System.Id] > {last} ORDER BY [System.Id]"})
            batch = [w["id"] for w in result["workItems"]]
            ids.extend(batch)
            if len(batch) < page or (max_items and len(ids) >= max_items):
                break
    except Exception as exc:
        ex.error("work_items", exc)
        return
    ids = ids[:max_items or None]
    folder = paths.work_items_dir(ex.project)
    ex.save("work_items", folder / "index.json", {"count": len(ids), "ids": ids})

    # A single-item GET resolves to the wrong route in ``az devops invoke``;
    # the documented batch endpoint (200 at a time) works and is faster.
    for start in range(0, len(ids), 200):
        chunk = ids[start:start + 200]
        try:
            items = ex.fetch("wit", "workItemsBatch", http_method="POST", paginate=False,
                             body={"ids": chunk, "$expand": "all", "errorPolicy": "omit"})
        except Exception as exc:
            for wid in chunk:
                ex.error(f"work_items/{wid}", exc)
            continue
        found = {i["id"]: i for i in items if i}
        for wid in chunk:
            if wid not in found:
                ex.error(f"work_items/{wid}", "Not returned by the API")
                continue
            _work_item(ex, paths, found[wid])


def _work_item(ex: Exporter, paths: BackupPaths, item: dict[str, Any]) -> None:
    wid, folder = item["id"], paths.work_items_dir(ex.project)
    ex.save(f"work_items/{wid}", folder / f"{wid}.json", item)
    ex.export(f"work_items/{wid}/revisions", folder / f"{wid}_revisions.json", "wit", "revisions",
              route_parameters={"id": str(wid)}, page_size=200)
    ex.export(f"work_items/{wid}/comments", folder / f"{wid}_comments.json", "wit", "comments",
              route_parameters={"workItemId": str(wid)}, list_key="comments",
              query_parameters={"includeDeleted": "true"})
    for rel in item.get("relations") or []:
        if rel.get("rel") != "AttachedFile":
            continue
        # Two attachments may share a name; the attachment ID keeps them apart.
        filename = (safe_name(rel["url"].rstrip("/").split("/")[-1]) + "_"
                    + safe_name(rel.get("attributes", {}).get("name", "attachment")))
        dest = paths.work_item_attachments_dir(ex.project, wid) / filename
        name = f"work_items/{wid}/attachments/{filename}"
        try:
            azcli.download_binary(rel["url"], dest, org_url=ex.org_url, timeout=ex.timeout)
            ex.inventory.add("boards", ex.label(name), str(dest))
        except Exception as exc:
            ex.error(name, exc)


def _deleted(ex: Exporter, out: Any) -> None:
    """Save items in the recycle bin."""
    try:
        refs = ex.fetch("wit", "recyclebin")
        items: list[Any] = []
        for start in range(0, len(refs), 200):
            chunk = ",".join(str(r["id"]) for r in refs[start:start + 200])
            items.extend(ex.fetch("wit", "recyclebin", query_parameters={"ids": chunk}))
        ex.save("deleted_work_items", out / "deleted_work_items.json", items)
    except Exception as exc:
        ex.error("deleted_work_items", exc)


def _team(ex: Exporter, folder: Any, team: dict[str, Any]) -> None:
    name, route = team["name"], {"team": team["id"]}
    for label, resource in (("settings", "teamsettings"), ("field_values", "teamfieldvalues")):
        ex.export(f"{name}/{label}", folder / f"{label}.json", "work", resource,
                  route_parameters=route, paginate=False)
    boards = ex.export(f"{name}/boards", folder / "boards.json", "work", "boards", route_parameters=route)
    for board in boards or []:
        # The full board includes its columns, rows and fields.
        ex.export(f"{name}/boards/{board['name']}", folder / f"board_{safe_name(board['name'])}.json",
                  "work", "boards", route_parameters={**route, "id": board["id"]}, paginate=False)
    iterations = ex.export(f"{name}/iterations", folder / "iterations.json", "work", "iterations",
                           route_parameters=route)
    for item in iterations or []:
        ex.export(f"{name}/capacities/{item['name']}", folder / f"capacity_{item['id']}.json",
                  "work", "capacities", route_parameters={**route, "iterationId": item["id"]}, paginate=False)
