"""Thin wrapper around az CLI and az devops invoke calls."""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote as _quote, unquote, urlparse
import urllib.request

from backoff import retry

logger = logging.getLogger(__name__)

# The extension parses this as a float, so "7.2-preview.1" would crash it.
API_VERSION = "7.2-preview"


def quote(text: str) -> str:
    """Escape one URL path segment."""
    return _quote(text, safe="")


class AzCliError(Exception):
    """Raised when an az CLI command fails."""

    def __init__(self, message: str, returncode: int = 1, stderr: str = "") -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


class AzCliThrottled(AzCliError):
    """Raised when the server returns HTTP 429 or a 5xx error."""


def _mask_pat(cmd: list[str]) -> list[str]:
    """Return a copy of *cmd* with PAT values masked for logging."""
    masked: list[str] = []
    skip_next = False
    for part in cmd:
        if skip_next:
            masked.append("***")
            skip_next = False
            continue
        if part in ("--pat",):
            masked.append(part)
            skip_next = True
        else:
            masked.append(part)
    return masked


def ensure_devops_extension() -> None:
    """Install the azure-devops extension if it is not already present."""
    try:
        result = subprocess.run(
            ["az", "extension", "show", "-n", "azure-devops"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            logger.debug("azure-devops extension already installed")
            return
    except FileNotFoundError:
        raise AzCliError("Azure CLI (az) is not installed or not on PATH")

    logger.info("Installing azure-devops extension …")
    subprocess.run(
        ["az", "extension", "add", "-n", "azure-devops", "-y"],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )


def configure_defaults(org_url: str, project: str | None = None) -> None:
    """Set az devops defaults for organisation and optionally project.

    NOTE: This writes to ~/.azure/config and persists after the process exits.
    On ephemeral CI/CD runners this is harmless. On shared or long-lived machines,
    run ``az devops configure --defaults organization= project=`` afterwards to clear.
    """
    subprocess.run(
        ["az", "devops", "configure", "--defaults", f"organization={org_url}"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    if project:
        subprocess.run(
            ["az", "devops", "configure", "--defaults", f"project={project}"],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )


def _run_az(
    cmd: list[str],
    *,
    timeout: int = 120,
    parse_json: bool = True,
) -> Any:
    """Execute an az CLI command and return parsed JSON or raw stdout."""
    log_cmd = _mask_pat(cmd)
    logger.debug("Running: %s", " ".join(log_cmd))

    env = os.environ.copy()

    started = time.monotonic()
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    logger.debug("az finished in %.1fs, exit code %s", time.monotonic() - started, result.returncode)

    if result.returncode != 0:
        stderr = result.stderr.strip()
        # Detect throttling
        if "429" in stderr or "TooManyRequests" in stderr:
            raise AzCliThrottled(f"Throttled: {stderr}", result.returncode, stderr)
        if re.search(r"\b5\d{2}\b", stderr):
            raise AzCliThrottled(f"Server error: {stderr}", result.returncode, stderr)
        raise AzCliError(
            f"az command failed (rc={result.returncode}): {stderr}",
            result.returncode,
            stderr,
        )

    stdout = result.stdout.strip()
    if not stdout:
        return None if parse_json else ""

    if parse_json:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            logger.warning("Could not parse JSON from az output, returning raw string")
            return stdout
    return stdout


def az(
    *parts: str,
    timeout: int = 120,
    parse_json: bool = True,
    org_url: str = "",
    project: str = "",
    max_retries: int = 3,
) -> Any:
    """Run an arbitrary ``az`` command with retry support.

    Parameters
    ----------
    parts:
        Command parts, e.g. ``"devops", "project", "list"``.
    org_url:
        If provided, ``--organization`` is appended.
    project:
        If provided, ``--project`` is appended.
    """
    cmd = ["az", *parts, "--output", "json"]
    if org_url:
        cmd.extend(["--organization", org_url])
    if project:
        cmd.extend(["--project", project])

    return retry(
        _run_az,
        cmd,
        timeout=timeout,
        parse_json=parse_json,
        max_retries=max_retries,
        retryable=(AzCliThrottled, subprocess.TimeoutExpired),
    )


def invoke(
    area: str,
    resource: str,
    *,
    route_parameters: dict[str, str] | None = None,
    query_parameters: dict[str, str] | None = None,
    http_method: str = "GET",
    api_version: str = API_VERSION,
    org_url: str = "",
    project: str = "",
    timeout: int = 120,
    max_retries: int = 3,
    paginate: bool = True,
    max_pages: int = 1000,
    list_key: str = "value",
    page_size: int = 0,
    body: Any = None,
) -> Any:
    """Call ``az devops invoke`` for REST operations without native subcommands.

    ``az devops invoke`` has no ``--project`` option, so *project* is sent as a
    route parameter.

    When *page_size* is set, pages are fetched with ``$top``/``$skip`` (for
    endpoints that have no continuation token). Otherwise, when *paginate* is
    True and the response contains a continuation token, additional pages are fetched automatically up to
    *max_pages*.  Items from each page are merged into a single list under
    *list_key* (default ``"value"``).  Hitting *max_pages* raises instead of
    returning a silently truncated list.
    """
    route = dict(route_parameters or {})
    if project:
        route.setdefault("project", project)
    in_file = ""
    if body is not None:
        fd, in_file = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
    try:
        return _invoke(
            area, resource, route, query_parameters, http_method, api_version,
            org_url, timeout, max_retries, paginate, max_pages, list_key,
            page_size, in_file,
        )
    finally:
        if in_file:
            os.unlink(in_file)


def _invoke(
    area: str,
    resource: str,
    route: dict[str, str],
    query_parameters: dict[str, str] | None,
    http_method: str,
    api_version: str,
    org_url: str,
    timeout: int,
    max_retries: int,
    paginate: bool,
    max_pages: int,
    list_key: str,
    page_size: int,
    in_file: str,
) -> Any:
    def _single_invoke(
        qp: dict[str, str] | None,
    ) -> Any:
        cmd = [
            "az",
            "devops",
            "invoke",
            "--area",
            area,
            "--resource",
            resource,
            "--http-method",
            http_method,
            "--output",
            "json",
        ]
        if api_version:
            cmd.extend(["--api-version", api_version])
        if in_file:
            cmd.extend(["--in-file", in_file])
        if route:
            pairs = [f"{k}={v}" for k, v in route.items()]
            cmd.extend(["--route-parameters", *pairs])
        if qp:
            pairs = [f"{k}={v}" for k, v in qp.items()]
            cmd.extend(["--query-parameters", *pairs])
        if org_url:
            cmd.extend(["--organization", org_url])

        return retry(
            _run_az,
            cmd,
            timeout=timeout,
            parse_json=True,
            max_retries=max_retries,
            retryable=(AzCliThrottled, subprocess.TimeoutExpired),
        )

    if page_size:
        collected: list[Any] = []
        for _page in range(max_pages):
            qp = dict(query_parameters or {})
            qp.update({"$top": str(page_size), "$skip": str(len(collected))})
            result = _single_invoke(qp)
            batch = result.get(list_key) if isinstance(result, dict) else None
            if not isinstance(batch, list):
                raise AzCliError(f"Expected a list from {area}/{resource}")
            collected.extend(batch)
            if len(batch) < page_size:
                result[list_key] = collected
                result.pop("continuation_token", None)
                return result
        raise AzCliError(f"{area}/{resource}: more than {max_pages} pages; refusing to truncate")

    # First page
    result = _single_invoke(query_parameters)

    if not isinstance(result, dict):
        raise AzCliError(f"{area}/{resource}: response was not a JSON object")
    if not paginate:
        result.pop("continuation_token", None)
        return result

    # Collect paginated results
    all_items: list[Any] = []
    items = result.get(list_key, result)
    if isinstance(items, list):
        all_items.extend(items)
    else:
        result.pop("continuation_token", None)
        return result  # Not a paginated list response

    # The az extension copies the X-MS-ContinuationToken header into the body
    # as "continuation_token"; a few APIs return "continuationToken" themselves.
    def _token(r: dict[str, Any]) -> Any:
        return r.get("continuation_token") or r.get("continuationToken")

    token = _token(result)
    page = 1
    while token:
        if page >= max_pages:
            raise AzCliError(f"{area}/{resource}: more than {max_pages} pages; refusing to truncate")
        page += 1
        qp = dict(query_parameters) if query_parameters else {}
        qp["continuationToken"] = token
        page_result = _single_invoke(qp)
        if not isinstance(page_result, dict):
            raise AzCliError(f"{area}/{resource}: page {page} was not valid JSON")
        page_items = page_result.get(list_key, [])
        if isinstance(page_items, list):
            all_items.extend(page_items)
        token = _token(page_result)
        logger.debug("Pagination: page %d fetched %d items", page, len(page_items) if isinstance(page_items, list) else 0)

    # Return in the same envelope shape, minus the token
    result[list_key] = all_items
    result.pop("continuationToken", None)
    result.pop("continuation_token", None)
    return result


def download_binary(
    url: str,
    dest: Path,
    *,
    org_url: str = "",
    timeout: int = 120,
    max_retries: int = 3,
) -> None:
    """Download an Azure DevOps file to *dest* with ``az devops invoke``.

    ``az rest`` is not used: it ignores the PAT and has no token for Azure
    DevOps hosts.  Attachment and build-log URLs are supported.
    """
    parsed = urlparse(url)
    attach = re.search(r"/_apis/wit/attachments/([^/]+)$", parsed.path, re.I)
    log = re.search(r"/([^/]+)/_apis/build/builds/(\d+)/logs/(\d+)$", parsed.path, re.I)
    if attach:
        area, resource, media = "wit", "attachments", "application/octet-stream"
        route = [f"id={attach.group(1)}"]
    elif log:
        area, resource, media = "build", "logs", "text/plain"
        route = [f"project={unquote(log.group(1))}", f"buildId={log.group(2)}", f"logId={log.group(3)}"]
    else:
        raise AzCliError(f"Unsupported download URL: {parsed.path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not org_url:
        org_url = f"https://{parsed.hostname}"
        if parsed.hostname == "dev.azure.com":
            org_url += "/" + parsed.path.strip("/").split("/")[0]
    cmd = ["az", "devops", "invoke", "--area", area, "--resource", resource,
           "--route-parameters", *route, "--accept-media-type", media,
           "--out-file", str(dest), "--api-version", API_VERSION, "--organization", org_url, "--output", "json"]

    def _download() -> None:
        dest.unlink(missing_ok=True)  # the extension refuses to overwrite
        try:
            _run_az(cmd, timeout=timeout, parse_json=False)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        if not dest.exists():
            raise AzCliError(f"Download produced no file: {parsed.path}")

    retry(
        _download,
        max_retries=max_retries,
        retryable=(AzCliThrottled, subprocess.TimeoutExpired),
    )
    logger.debug("Downloaded binary → %s", dest)


def git_env(repo_url: str, pat: str) -> dict[str, str]:
    """Environment for git that keeps the PAT out of arguments and files."""
    # Pass PAT via git config env vars - keeps creds out of argv and ps output
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"  # fail instead of hanging on a login prompt
    if pat and "://" in repo_url:
        token_b64 = base64.b64encode(f"x-token:{pat}".encode()).decode()
        # Strip path from URL to build the config scope key
        scheme, rest = repo_url.split("://", 1)
        host_part = rest.split("/")[0]
        scope_url = f"{scheme}://{host_part}/"
        env["GIT_CONFIG_COUNT"] = "1"
        env["GIT_CONFIG_KEY_0"] = f"http.{scope_url}.extraheader"
        env["GIT_CONFIG_VALUE_0"] = f"Authorization: Basic {token_b64}"
    return env


def git_clone(
    repo_url: str,
    dest: Path,
    *,
    pat: str = "",
    timeout: int = 600,
    max_retries: int = 3,
) -> None:
    """Clone a Git repository to *dest* using the Git CLI.

    The PAT is passed via ``GIT_CONFIG_*`` environment variables so that it
    never appears in the process argument list (visible in ``/proc/<pid>/cmdline``
    or ``ps`` output).  Transient failures are retried with exponential backoff.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)

    env = git_env(repo_url, pat)

    def _do_git() -> None:
        # Check inside retry closure so a failed clone that left a partial
        # bare repo is detected correctly on the next attempt.
        if (dest / "HEAD").exists():
            logger.info("Updating existing mirror %s", dest)
            cmd = ["git", "-C", str(dest), "remote", "update", "--prune"]
        else:
            logger.info("Cloning %s -> %s", repo_url, dest)
            cmd = ["git", "clone", "--mirror", repo_url, str(dest)]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        if result.returncode != 0:
            safe_stderr = _scrub_pat(result.stderr, pat)
            raise AzCliError(
                f"git operation failed (rc={result.returncode}): {safe_stderr.strip()}",
                result.returncode,
                safe_stderr.strip(),
            )

    retry(
        _do_git,
        max_retries=max_retries,
        retryable=(AzCliError, subprocess.TimeoutExpired),
    )
    _fetch_lfs(dest, env, pat, timeout)


def _uses_lfs(repo: Path) -> bool:
    """Return True if any branch or tag has a .gitattributes file with an LFS filter."""
    refs = subprocess.run(["git", "-C", str(repo), "for-each-ref", "--format=%(objectname)"],
                          capture_output=True, text=True, timeout=120, check=True).stdout.split()
    for start in range(0, len(refs), 200):
        found = subprocess.run(
            ["git", "-C", str(repo), "grep", "-q", "filter=lfs", *refs[start:start + 200],
             "--", ".gitattributes", "**/.gitattributes"], capture_output=True, timeout=600)
        if found.returncode == 0:
            return True
        if found.returncode != 1:
            raise AzCliError("Could not check the repository for LFS files")
    return False


def _fetch_lfs(repo: Path, env: dict[str, str], pat: str, timeout: int) -> None:
    """Download every LFS object. A repository without its LFS files is not a full backup."""
    if not _uses_lfs(repo):
        return
    if shutil.which("git-lfs") is None:
        raise AzCliError("Repository uses Git LFS but git-lfs is not installed; large files are missing")
    result = subprocess.run(["git", "-C", str(repo), "lfs", "fetch", "--all", "origin"],
                            capture_output=True, text=True, timeout=max(timeout, 3600), env=env)
    if result.returncode != 0:
        raise AzCliError(f"git lfs fetch failed: {_scrub_pat(result.stderr, pat).strip()}")


class _NoAuthRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the PAT to another host (package files redirect to storage)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            old, target = urlparse(req.full_url), urlparse(newurl)
            if target.scheme != "https":
                raise AzCliError("Refusing a redirect that is not HTTPS")
            if target.hostname != old.hostname:
                new.remove_header("Authorization")
        return new


def http_download(url: str, dest: Path, *, pat: str, timeout: int = 600, max_retries: int = 3) -> None:
    """Download a package file. ``az`` has no working command for these endpoints."""
    if not pat:
        raise AzCliError("Package file downloads need a PAT")
    token = base64.b64encode(f":{pat}".encode()).decode()
    request = urllib.request.Request(url, headers={"Authorization": f"Basic {token}"})

    def _get() -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            opener = urllib.request.build_opener(_NoAuthRedirect)
            with opener.open(request, timeout=timeout) as response, open(part, "wb") as fh:
                # A rejected PAT gives a sign-in page with status 200 or 203.
                if response.status != 200 or "text/html" in response.headers.get("Content-Type", ""):
                    raise AzCliError("Download was redirected to a sign-in page; check the PAT")
                shutil.copyfileobj(response, fh)
                size = response.headers.get("Content-Length")
                if size and fh.tell() != int(size):
                    raise AzCliError("Download was cut short")
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)

    retry(_get, max_retries=max_retries, retryable=(OSError,))


def _scrub_pat(text: str, pat: str) -> str:
    """Remove any occurrence of the PAT from *text*."""
    if not pat:
        return text
    return text.replace(pat, "***")
