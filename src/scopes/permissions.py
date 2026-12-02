"""Permissions backup: every ACL in every security namespace."""

from __future__ import annotations

import logging

from export import Exporter
from inventory import Inventory
from paths import BackupPaths, safe_name

logger = logging.getLogger(__name__)


def backup_permissions(paths: BackupPaths, inventory: Inventory, org_url: str, *, pat: str = "",
                       dry_run: bool = False, timeout: int = 120) -> None:
    """Export ACLs once for the organisation.

    The API needs a namespace ID and returns every ACL in that namespace, so
    this covers all projects, repositories, pipelines and other objects.
    """
    if dry_run:
        logger.info("[DRY-RUN] Would export permissions")
        return
    ex = Exporter(inventory, "permissions", org_url, pat=pat, timeout=timeout)
    folder = paths.org_file("permissions")
    namespaces = ex.export("security_namespaces", folder / "security_namespaces.json",
                           "security", "securitynamespaces")
    for ns in namespaces or []:
        name = safe_name(f"{ns['name']}_{ns['namespaceId']}")
        ex.export(f"acls/{name}", folder / "acls" / f"{name}.json", "security", "accesscontrollists",
                  route_parameters={"securityNamespaceId": ns["namespaceId"]},
                  # An ACL "token" names the protected object. It is not a secret.
                  keep=frozenset({"token"}))
