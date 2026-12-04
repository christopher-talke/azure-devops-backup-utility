"""CLI entry point for ado-backup."""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from config import ALL_COMPONENTS, build_config

_COMPONENT_LIST = ",".join(sorted(ALL_COMPONENTS))


def _build_parser():
    """Build the argument parser."""
    import argparse

    parser = argparse.ArgumentParser(prog="ado-backup", description="ADO Backup Utility – back up organisations, projects, repos, boards, pipelines and more.")
    parser.add_argument("--org-url", help="Azure DevOps organisation URL (default: $AZURE_DEVOPS_ORG_URL)")
    parser.add_argument("--projects", help="Comma-separated project names or 'all' (default: all)")
    parser.add_argument("--include", help=f"Comma-separated components to include: {_COMPONENT_LIST}")
    parser.add_argument("--exclude", help=f"Comma-separated components to exclude: {_COMPONENT_LIST}")
    parser.add_argument("--since", help="ISO timestamp for incremental-like filtering")
    parser.add_argument("--max-items", type=int, help="Per-entity item limit (0 = unlimited)")
    parser.add_argument("--compress", choices=["repos", "project", "all"], help="Compress output: repos (each clone), project (per-project), all (entire backup)")
    parser.add_argument("--output-dir", help="Root output directory (default: ado-backup)")
    parser.add_argument("--config", help="Path to YAML configuration file")
    parser.add_argument("--fail-fast", action="store_true", help="Abort on first error")
    parser.add_argument("--package-files", action="store_true", help="Also download package files from Artifacts feeds (can be very large)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without writing data")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    parser.add_argument("--verify", action="store_true", help="After backup, verify a random sample of items against the live instance")
    parser.add_argument("--verify-samples", type=int, metavar="N", help="Items to sample per category during verification (default: 3)")
    return parser


def _log_formatter() -> logging.Formatter:
    """Log times end in "Z", so they are written in UTC, not local time."""
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%dT%H:%M:%SZ")
    formatter.converter = time.gmtime
    return formatter


def _setup_logging(level: int) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_log_formatter())
    logging.basicConfig(level=level, handlers=[handler])


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    _setup_logging(logging.DEBUG if args.verbose else logging.INFO)

    yaml_path = Path(args.config) if args.config else None
    cfg = build_config(args, yaml_path)

    errors = cfg.validate()
    if errors:
        for e in errors:
            logging.error(e)
        return 2

    from orchestrator import run_backup

    return run_backup(cfg)


if __name__ == "__main__":
    sys.exit(main())
