"""Project enumeration and metadata backup."""

from __future__ import annotations

import logging
from typing import Any

import azcli
from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def list_projects(org_url: str, *, timeout: int = 120) -> list[dict[str, Any]]:
    """Return every usable project in the organisation."""
    found: list[dict[str, Any]] = []
    token = ""
    while True:
        extra = ["--continuation-token", str(token)] if token else []
        data = azcli.az("devops", "project", "list", "--state-filter", "wellFormed", *extra,
                        org_url=org_url, timeout=timeout)
        if isinstance(data, list):
            return found + data
        if not isinstance(data, dict):
            raise azcli.AzCliError("Project list was not valid JSON")
        found.extend(data.get("value", []))
        token = data.get("continuationToken")
        if not token:
            return found


def list_teams(org_url: str, project: str, *, timeout: int = 120) -> list[dict[str, Any]]:
    """Return every team in a project."""
    # ``invoke core teams`` resolves to the organisation-wide route, so use the
    # native command, which is limited to one project.
    teams: list[dict[str, Any]] = []
    while True:
        batch = azcli.az("devops", "team", "list", "--top", "100", "--skip", str(len(teams)),
                         org_url=org_url, project=project, timeout=timeout)
        if not isinstance(batch, list):
            raise azcli.AzCliError("Team list was not valid JSON")
        teams.extend(batch)
        if len(batch) < 100:
            return teams


def backup_project_metadata(paths: BackupPaths, inventory: Inventory, org_url: str, project_name: str,
                            *, pat: str = "", dry_run: bool = False, timeout: int = 120) -> None:
    """Export project properties, teams, members, areas and iterations."""
    if dry_run:
        logger.info("[DRY-RUN] Would export metadata for %s", project_name)
        return
    ex = Exporter(inventory, "projects", org_url, project_name, pat=pat, timeout=timeout)
    meta = paths.metadata_dir(project_name)
    project_id = ""
    try:
        project = azcli.az("devops", "project", "show", "--project", project_name,
                           org_url=org_url, timeout=timeout)
        project_id = project.get("id", "")
        ex.save("project", meta / "project.json", project)
    except Exception as exc:
        ex.error("project", exc)
    for group in ("areas", "iterations"):
        ex.export(group, meta / f"{group}.json", "wit", "classificationNodes",
                  route_parameters={"structureGroup": group}, query_parameters={"$depth": "20"})
    try:
        teams = list_teams(org_url, project_name, timeout=timeout)
        ex.save("teams", meta / "teams.json", teams)
    except Exception as exc:
        ex.error("teams", exc)
        return
    for team in teams:
        ex.export(f"team_members/{team['name']}", meta / "team_members" / f"{safe_name(team['name'])}.json",
                  "core", "members", project=False, page_size=100,
                  route_parameters={"projectId": team.get("projectId") or project_id or project_name,
                                    "teamId": team["id"]})
