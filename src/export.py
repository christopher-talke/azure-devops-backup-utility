"""Shared fetch, redact, write and record step used by every scope."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import azcli
import redact
import writers
from inventory import Inventory

logger = logging.getLogger(__name__)


class Exporter:
    """Runs requests for one component. Every failure becomes a recorded error."""

    def __init__(self, inventory: Inventory, category: str, org_url: str, project: str = "",
                 *, pat: str = "", timeout: int = 120) -> None:
        self.inventory = inventory
        self.category = category
        self.org_url = org_url
        self.project = project
        self.pat = pat
        self.timeout = timeout

    def label(self, name: str) -> str:
        return f"{self.project}/{name}" if self.project else name

    def error(self, name: str, exc: Any) -> None:
        logger.warning("%s failed for '%s': %s", self.category, self.label(name), exc)
        self.inventory.add_error(self.category, self.label(name), str(exc), pat=self.pat)

    def save(self, name: str, path: Path, data: Any, *, keep: frozenset[str] = frozenset()) -> None:
        writers.write_json(path, redact.redact(data, keep=keep))
        self.inventory.add(self.category, self.label(name), str(path),
                           len(data) if isinstance(data, list) else 1)

    def fetch(self, area: str, resource: str, *, project: bool = True, list_key: str = "value",
              **kwargs: Any) -> Any:
        """Return the list (or single object) from one documented endpoint."""
        data = azcli.invoke(area, resource, org_url=self.org_url,
                            project=self.project if project else "",
                            timeout=self.timeout, list_key=list_key, **kwargs)
        return data[list_key] if isinstance(data, dict) and list_key in data else data

    def export(self, name: str, path: Path, area: str, resource: str, *,
               keep: frozenset[str] = frozenset(), **kwargs: Any) -> Any:
        """Fetch and save. Returns the data, or None if it failed (already recorded)."""
        try:
            data = self.fetch(area, resource, **kwargs)
            self.save(name, path, data, keep=keep)
            return data
        except Exception as exc:
            self.error(name, exc)
            return None
