"""Orchestrates the full backup flow."""

from __future__ import annotations

import datetime
import logging
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any

import azcli
import compress as _compress
from config import BackupConfig
from inventory import Inventory
from paths import BackupPaths
from runlog import saved_log
from scopes import (
    artifacts, boards, dashboards, git, org, permissions, pipelines,
    projects, pull_requests, testplans, wikis,
)

logger = logging.getLogger(__name__)

# Shutdown flag - set by signal handler on SIGINT / SIGTERM.
_shutdown = threading.Event()


def _handle_shutdown(signum: int, frame: Any) -> None:
    logger.warning("Received signal %d - shutting down gracefully after current scope …", signum)
    _shutdown.set()


class _FailFast(Exception):
    """Raised by _safe_call to stop the run when --fail-fast is set."""


def run_backup(cfg: BackupConfig) -> int:
    """Execute the full backup and return an exit code (0 = success)."""
    _shutdown.clear()
    # Register graceful shutdown handlers
    signal.signal(signal.SIGINT, _handle_shutdown)
    if sys.platform != "win32":
        signal.signal(signal.SIGTERM, _handle_shutdown)

    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bp = BackupPaths(Path(cfg.output_dir), cfg.org_url, timestamp)
    if cfg.dry_run:
        return _run(cfg, bp, timestamp)
    with saved_log(bp.log_file(), cfg.pat):
        try:
            code = _run(cfg, bp, timestamp)
        except BaseException:
            logger.exception("The backup stopped because of an unexpected problem")
            raise
        logger.info("Finished with exit code %d", code)
        return code


def _run(cfg: BackupConfig, bp: BackupPaths, timestamp: str) -> int:
    inv = Inventory()
    inv.set_limits(
        {
            "max_items": cfg.max_items,
            "since": cfg.since,
            "components": sorted(cfg.active_components),
        }
    )

    logger.info("Backup started at %s", timestamp)
    logger.info("Organisation: %s", cfg.org_url)
    logger.info("Output root : %s", bp.base)
    logger.info("Components  : %s", ", ".join(sorted(cfg.active_components)))

    if cfg.dry_run:
        logger.info("DRY-RUN mode – no data will be written")

    if sys.platform == "win32" and len(str(bp.base.resolve())) > 200:
        logger.warning(
            "Output path is %d characters - long paths on Windows may exceed MAX_PATH (260). "
            "Consider a shorter --output-dir or enable long paths in Windows registry.",
            len(str(bp.base.resolve())),
        )

    # az reads the PAT from this variable only; the PAT may have come from
    # SYSTEM_ACCESSTOKEN or a config file.
    if cfg.pat:
        os.environ["AZURE_DEVOPS_EXT_PAT"] = cfg.pat

    # Ensure Azure DevOps extension
    if cfg.dry_run:
        # A dry run changes nothing, but it should still fail when a real run would.
        if shutil.which("az") is None:
            logger.error("Cannot proceed without Azure CLI: Azure CLI (az) is not installed or not on PATH")
            return 1
    else:
        try:
            azcli.ensure_devops_extension()
        except Exception as exc:
            logger.error("Cannot proceed without Azure CLI: %s", exc)
            return 1

        azcli.configure_defaults(cfg.org_url)

    active = cfg.active_components

    # Organisation-level backup
    if "org" in active:
        try:
            org.backup_org(bp, inv, cfg.org_url, pat=cfg.pat, dry_run=cfg.dry_run, timeout=cfg.timeout)
        except Exception as exc:
            logger.error("Organisation backup failed: %s", exc)
            inv.add_error("org", "org", str(exc), pat=cfg.pat)
            if cfg.fail_fast:
                _write_indexes(cfg, bp, inv, complete=False)
                return 1

    # Organisation-wide permissions and feeds. Project loops do not repeat these.
    try:
        if "permissions" in active:
            _safe_call(permissions.backup_permissions, bp, inv, cfg.org_url,
                       dry_run=cfg.dry_run, timeout=cfg.timeout, fail_fast=cfg.fail_fast,
                       inv=inv, category="permissions", name="organisation", pat=cfg.pat)
        if "artifacts" in active:
            _safe_call(artifacts.backup_artifacts, bp, inv, cfg.org_url, "",
                       dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since,
                       timeout=cfg.timeout, package_files=cfg.package_files, fail_fast=cfg.fail_fast,
                       inv=inv, category="artifacts", name="organisation", pat=cfg.pat)
    except _FailFast:
        _write_indexes(cfg, bp, inv, complete=False)
        return 1

    # Enumerate projects
    project_list: list[dict[str, Any]] = []
    if any(c in active for c in ("projects", "git", "boards", "pipelines",
                                    "pull_requests", "artifacts", "dashboards", "wikis",
                                    "testplans")):
        try:
            if cfg.dry_run:
                logger.info("[DRY-RUN] Would list projects")
                project_list = [{"name": p} for p in cfg.projects] if cfg.projects else []
            else:
                project_list = projects.list_projects(cfg.org_url, timeout=cfg.timeout)
                if cfg.projects:
                    allowed = {p.lower() for p in cfg.projects}
                    project_list = [p for p in project_list if p.get("name", "").lower() in allowed]
                    found = {p.get("name", "").lower() for p in project_list}
                    for missing in sorted(allowed - found):
                        logger.error("Requested project not found: %s", missing)
                        inv.add_error("projects", missing, "Requested project not found", pat=cfg.pat)
                elif not project_list:
                    inv.add_error("projects", "list", "No projects visible to this account", pat=cfg.pat)
                logger.info("Found %d project(s) to back up", len(project_list))
        except Exception as exc:
            logger.error("Failed to list projects: %s", exc)
            inv.add_error("projects", "list", str(exc), pat=cfg.pat)
            if cfg.fail_fast:
                _write_indexes(cfg, bp, inv, complete=False)
                return 1

    inv.projects = [p.get("name", "unknown") for p in project_list]

    # Process each project
    try:
        for proj in project_list:
            if _shutdown.is_set():
                logger.warning("Shutdown requested - writing partial indexes and exiting")
                _write_indexes(cfg, bp, inv, complete=False)
                return 130

            pname = proj.get("name", "unknown")
            logger.info("Processing project '%s' …", pname)

            if not cfg.dry_run:
                try:
                    azcli.configure_defaults(cfg.org_url, pname)
                except Exception as exc:
                    logger.warning("configure_defaults failed for '%s': %s", pname, exc)

            if "projects" in active:
                _safe_call(
                    projects.backup_project_metadata,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="projects", name=pname, pat=cfg.pat,
                )

            if "git" in active:
                _safe_call(
                    git.backup_git,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="git", name=pname, pat=cfg.pat,
                )

            if "boards" in active:
                _safe_call(
                    boards.backup_boards,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="boards", name=pname, pat=cfg.pat,
                )

            if "pipelines" in active:
                _safe_call(
                    pipelines.backup_pipelines,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="pipelines", name=pname, pat=cfg.pat,
                )

            if "pull_requests" in active:
                _safe_call(
                    pull_requests.backup_pull_requests,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="pull_requests", name=pname, pat=cfg.pat,
                )

            if "artifacts" in active:
                _safe_call(
                    artifacts.backup_artifacts,
                    bp, inv, cfg.org_url, pname,
                    package_files=cfg.package_files,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="artifacts", name=pname, pat=cfg.pat,
                )

            if "dashboards" in active:
                _safe_call(
                    dashboards.backup_dashboards,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="dashboards", name=pname, pat=cfg.pat,
                )

            if "wikis" in active:
                _safe_call(
                    wikis.backup_wikis,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="wikis", name=pname, pat=cfg.pat,
                )

            if "testplans" in active:
                _safe_call(
                    testplans.backup_testplans,
                    bp, inv, cfg.org_url, pname,
                    dry_run=cfg.dry_run, max_items=cfg.max_items, since=cfg.since, timeout=cfg.timeout,
                    fail_fast=cfg.fail_fast,
                    inv=inv, category="testplans", name=pname, pat=cfg.pat,
                )
    except _FailFast:
        _write_indexes(cfg, bp, inv, complete=False)
        return 1

    _write_indexes(cfg, bp, inv, complete=not _shutdown.is_set())

    # Verification (optional)
    verify_exit = 0
    if cfg.verify and not cfg.dry_run:
        try:
            from verify import verify_backup
            report = verify_backup(bp.base, cfg.org_url, pat=cfg.pat, samples=cfg.verify_samples)
            s = report.summary
            if s["errors"] > 0:
                verify_exit = 2
            logger.info(
                "Verification: %d passed, %d failed, %d skipped, %d errors",
                s["passed"], s["failed"], s["skipped"], s["errors"],
            )
            if s["failed"] > 0:
                logger.warning(
                    "Verification failures detected – see %s",
                    bp.base / "_indexes" / "verification_report.json",
                )
                verify_exit = 2
        except Exception as exc:
            logger.error("Verification step failed: %s", exc)
            verify_exit = 2

    # Compression
    compress_ok = True
    if cfg.compress and not cfg.dry_run:
        compress_ok = _run_compression(cfg.compress, bp)

    # Summary
    logger.info("=" * 60)
    logger.info("Backup complete: %d entities, %d errors", len(inv.entries), len(inv.errors))
    if inv.errors:
        logger.warning("Errors occurred – see %s", bp.errors_file())
    if cfg.dry_run:
        logger.info("Dry run: nothing written (a real run writes to %s)", bp.base)
    else:
        logger.info("Output: %s", bp.base)

    if _shutdown.is_set():
        return 130
    backup_exit = 1 if inv.errors or not compress_ok else 0
    return max(backup_exit, verify_exit)


def _safe_call(func: Any, *args: Any, fail_fast: bool = False, inv: Inventory | None = None,
               category: str = "", name: str = "", pat: str = "", **kwargs: Any) -> None:
    """Call *func* and catch exceptions unless fail_fast is set."""
    started = time.monotonic()
    logger.info("Started %s for '%s'", category, name)
    try:
        func(*args, pat=pat, **kwargs)
        logger.info("Finished %s for '%s' in %.1fs", category, name, time.monotonic() - started)
    except Exception as exc:
        logger.error("%s backup failed for '%s': %s", category, name, exc)
        logger.debug("Details", exc_info=True)
        if inv:
            inv.add_error(category, name, str(exc), pat=pat)
        if fail_fast:
            raise _FailFast(str(exc)) from exc


def _write_indexes(cfg: BackupConfig, bp: BackupPaths, inv: Inventory, *, complete: bool) -> None:
    """Write manifest, inventory, and errors files. A dry run writes nothing."""
    if cfg.dry_run:
        return
    try:
        inv.write(bp.inventory_file(), bp.manifest_file(), bp.errors_file(), complete=complete)
    except Exception as exc:
        logger.error("Failed to write indexes: %s", exc)


def _run_compression(mode: str, bp: BackupPaths) -> bool:
    """Apply compression based on the selected mode."""
    try:
        if mode == "repos":
            n = _compress.compress_repos(bp.projects_dir)
            logger.info("Compressed %d repo(s)", n)
        elif mode == "project":
            n = _compress.compress_projects(bp.projects_dir)
            logger.info("Compressed %d project(s)", n)
        elif mode == "all":
            archive = _compress.compress_all(bp.base)
            logger.info("Compressed entire backup → %s", archive)
    except Exception as exc:
        logger.error("Compression failed: %s", exc)
        return False
    return True
