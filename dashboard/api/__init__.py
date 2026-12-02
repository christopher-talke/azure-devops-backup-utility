"""Read backup results from Blob Storage.

Layout: {host}/{org}/{timestamp}/_indexes/*.json beside the backup files.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import ContainerClient

_CACHE_SECONDS = 300
_MIN_REFRESH_SECONDS = 15
_SEGMENT = re.compile(r"[\w.-]+")
_STAMP = re.compile(r"[0-9]{8}T[0-9]{6}Z")

_lock = threading.Lock()
_client = None
_list_cache: dict = {"data": None, "at": 0.0}
_blob_cache: dict = {}  # name -> (etag, parsed JSON); skips re-reading unchanged summaries


def get_container_client() -> ContainerClient:
    global _client
    if _client is None:
        conn = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
        url = os.environ.get("AZURE_STORAGE_ACCOUNT_URL")
        name = os.environ.get("AZURE_STORAGE_CONTAINER", "ado-backups")
        if conn:
            _client = ContainerClient.from_connection_string(conn, container_name=name)
        elif url:
            from azure.identity import DefaultAzureCredential
            _client = ContainerClient(url, container_name=name, credential=DefaultAzureCredential())
        else:
            raise RuntimeError("Set AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_ACCOUNT_URL")
    return _client


def valid_id(host: str, org: str, stamp: str) -> bool:
    # fullmatch, because "$" also accepts a line break at the end.
    return all(_SEGMENT.fullmatch(p) and p != "." and ".." not in p for p in (host, org)) and bool(_STAMP.fullmatch(stamp))


def read_text(path: str) -> str | None:
    """Return None only if the file does not exist. Any other failure is raised."""
    try:
        return get_container_client().download_blob(path).readall().decode("utf-8")
    except ResourceNotFoundError as exc:
        if getattr(exc, "error_code", None) == "ContainerNotFound":
            raise
        return None


def read_json(path: str):
    text = read_text(path)
    return None if text is None else json.loads(text)


_LOG_LIMIT = 50_000_000  # bytes; a longer log shows its newest part


def read_log(prefix: str) -> tuple[str | None, bool]:
    """Return (text, cut). Text is None if this backup has no log."""
    blob = get_container_client().get_blob_client(f"{prefix}/_indexes/log.jsonl")
    try:
        size = blob.get_blob_properties().size
        if size <= _LOG_LIMIT:
            return blob.download_blob().readall().decode("utf-8", "replace"), False
        data = blob.download_blob(offset=size - _LOG_LIMIT, length=_LOG_LIMIT).readall()
        return data.split(b"\n", 1)[-1].decode("utf-8", "replace"), True
    except ResourceNotFoundError as exc:
        if getattr(exc, "error_code", None) == "ContainerNotFound":
            raise
        return None, False


def read_errors(prefix: str) -> list[dict]:
    text = read_text(f"{prefix}/_indexes/errors.jsonl") or ""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _cached_json(path: str, etag: str):
    """Return (data, failed). An unreadable summary must not hide the other backups."""
    hit = _blob_cache.get(path)
    if hit and hit[0] == etag:
        return hit[1], False
    try:
        data = read_json(path)
    except ValueError:
        return None, True
    if not isinstance(data, dict):
        return None, True
    if path.endswith("verification_report.json"):
        data = {"summary": data.get("summary") or {}, "verified_at": data.get("verified_at")}
    _blob_cache[path] = (etag, data)
    return data, False


def list_runs(*, refresh: bool = False) -> list[dict]:
    """Every backup run, newest first."""
    with _lock:
        age = time.time() - _list_cache["at"]
        if _list_cache["data"] is not None and age < (_MIN_REFRESH_SECONDS if refresh else _CACHE_SECONDS):
            return _list_cache["data"]
        runs: dict[tuple, dict] = {}
        for blob in get_container_client().list_blobs():
            parts = blob.name.split("/")
            archive = len(parts) == 3 and parts[2].endswith(".tar.gz")  # {timestamp}.tar.gz
            if archive:
                parts = [*parts[:2], parts[2][:-len(".tar.gz")], parts[2]]
            if len(parts) < 4 or not valid_id(*parts[:3]):
                continue
            run = runs.setdefault(tuple(parts[:3]), {
                "host": parts[0], "org": parts[1], "timestamp": parts[2],
                "data_files": 0, "data_bytes": 0, "modified": blob.last_modified, "etags": {}})
            if blob.last_modified and blob.last_modified > run["modified"]:
                run["modified"] = blob.last_modified
            if parts[3] == "_indexes":
                run["etags"][blob.name] = str(blob.etag)
            else:
                run["data_files"] += 1
                run["data_bytes"] += blob.size or 0

        def load(run: dict) -> None:
            base = f"{run['host']}/{run['org']}/{run['timestamp']}/_indexes/"
            etags = run.pop("etags")
            for key, name in (("manifest", "manifest.json"), ("verification", "verification_report.json")):
                path = base + name
                run[key], run[key + "_bad"] = _cached_json(path, etags[path]) if path in etags else (None, False)

        with ThreadPoolExecutor(max_workers=16) as pool:
            list(pool.map(load, runs.values()))
        data = sorted(runs.values(), key=lambda r: r["timestamp"], reverse=True)
        _list_cache.update(data=data, at=time.time())
        return data
