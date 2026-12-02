"""Decide whether backups can be trusted. No network code, so it is easy to test."""

from __future__ import annotations

import datetime
import re
from statistics import median

HEALTHY, WARNING, FAILED = "healthy", "warning", "failed"
DROP = 0.2          # warn when a backup is this much smaller than usual
MANY_ERRORS = 0.1   # fail when this share of everything attempted went wrong


def when(stamp: str) -> datetime.datetime:
    return datetime.datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.timezone.utc)


def _number(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _scope(run: dict) -> str:
    """Only runs with the same settings can be compared fairly."""
    limits = (run.get("manifest") or {}).get("limits_applied") or {}
    return repr((sorted(limits.get("components") or []), limits.get("max_items"), bool(limits.get("since"))))


def uploading(run: dict, now: datetime.datetime) -> bool:
    """Files are still arriving. Judging it now would raise a false alarm."""
    unfinished = not run.get("manifest") or not run.get("data_files")
    return bool(unfinished and run.get("modified") and now - run["modified"] < datetime.timedelta(hours=2))


def assess(run: dict, older: list[dict]) -> dict:
    """Return the status of one run and the reasons. *older* is newest first."""
    failed: list[str] = []
    warning: list[str] = []
    notes: list[str] = []
    manifest = run.get("manifest")
    if not manifest:
        why = "The summary file is damaged" if run.get("manifest_bad") else "The backup never finished: there is no summary file"
        return {"status": FAILED, "reasons": [why], "notes": []}
    items, errors = _number(manifest.get("total_entities")), _number(manifest.get("total_errors"))
    if manifest.get("complete") is False:
        failed.append("The backup was stopped before it finished")
    if not run.get("data_files"):
        failed.append("The backup files were not uploaded")
    elif not run.get("data_bytes"):
        failed.append("The backup files are empty")
    if not items:
        failed.append("Nothing was saved")
    if errors:
        text = f"{errors:,} item{'s' if errors != 1 else ''} could not be saved"
        (failed if errors >= MANY_ERRORS * (items + errors) else warning).append(text)
    if run.get("verification_bad"):
        warning.append("The check report is damaged")
    elif run.get("verification"):
        summary = run["verification"].get("summary") or {}
        if _number(summary.get("failed")):
            failed.append(f"{summary['failed']:,} checks did not match Azure DevOps")
        if _number(summary.get("errors")):
            warning.append(f"{summary['errors']:,} checks could not be run")
        if not _number(summary.get("passed")):
            warning.append("No checks passed")
    else:
        notes.append("Not checked against Azure DevOps. Add --verify to the backup")
    limits = manifest.get("limits_applied") or {}
    if limits.get("max_items"):
        warning.append(f"Limited to {limits['max_items']} of each item, so data is left out")
    if limits.get("since"):
        notes.append(f"Only changes since {limits['since']} for some items")

    same = [r for r in older if r.get("manifest") and r["manifest"].get("complete") is not False
            and _scope(r) == _scope(run)][:5]
    if same:
        usual = median(_number(r["manifest"].get("total_entities")) for r in same)
        if usual >= 20 and items < usual * (1 - DROP):
            warning.append(f"{round((1 - items / usual) * 100)}% smaller than usual ({items:,} items, usually about {int(usual):,})")
        gone = set(same[0]["manifest"].get("projects") or []) - set(manifest.get("projects") or [])
        if gone and "projects" in manifest:
            warning.append("Missing since the last backup: " + ", ".join(sorted(gone)))
    status = FAILED if failed else WARNING if warning else HEALTHY
    return {"status": status, "reasons": failed + warning, "notes": notes}


def assess_all(runs: list[dict]) -> list[dict]:
    """Add a "health" entry to copies of the runs (newest first)."""
    by_org: dict[tuple, list[dict]] = {}
    for run in runs:
        by_org.setdefault((run["host"], run["org"]), []).append(run)
    done = {}
    for group in by_org.values():
        for i, run in enumerate(group):
            done[id(run)] = {**run, "health": assess(run, group[i + 1:])}
    return [done[id(run)] for run in runs]


def overview(runs: list[dict], max_age_hours: float, now: datetime.datetime) -> list[dict]:
    """The state of each organisation. *runs* must already be assessed."""
    out: dict[tuple, dict] = {}
    for run in runs:
        key = (run["host"], run["org"])
        row = out.setdefault(key, {"host": run["host"], "org": run["org"], "latest": run, "last_good": None})
        # "Good" means usable: finished and not failed. Small problems still count.
        if row["last_good"] is None and run["health"]["status"] != FAILED:
            row["last_good"] = run
    for row in out.values():
        good = row["last_good"]
        row["age_hours"] = (now - when(good["timestamp"])).total_seconds() / 3600 if good else None
        row["overdue"] = good is None or row["age_hours"] > max_age_hours
        reasons = list(row["latest"]["health"]["reasons"])
        if good is None:
            reasons.insert(0, "There is no usable backup")
        elif row["overdue"]:
            reasons.insert(0, f"Overdue: the last usable backup was {describe_age(row['age_hours'])} ago")
        row["reasons"] = reasons
        row["status"] = FAILED if row["overdue"] else row["latest"]["health"]["status"]
    return sorted(out.values(), key=lambda r: ((HEALTHY, WARNING, FAILED)[::-1].index(r["status"]), r["org"]))


def describe_age(hours: float) -> str:
    n, unit = (int(hours), "hour") if hours < 48 else (int(hours // 24), "day")
    return f"{n} {unit}{'' if n == 1 else 's'}"


_HINTS = (
    (r"git-lfs is not installed", "Install Git LFS where the backup runs"),
    (r"is disabled", "Turn the repository back on, or leave it out on purpose"),
    (r"project not found", "Check the spelling in --projects, and that the account can see it"),
    (r"sign-in page|TF400813|\b40[13]\b|unauthor|forbidden|denied|not authorized|requires user authentication|Authentication failed",
     "Give the backup account read access, or renew its token"),
    (r"\b429\b|TooManyRequests|Throttled", "Azure DevOps was too busy. Run the backup at a quieter time"),
    (r"timed? ?out", "It took too long. Raise ADO_BACKUP_TIMEOUT"),
    (r"refusing to truncate", "The list is too long to read in full. Report this"),
    (r"no space left", "The disk is full"),
    (r"could not resolve|connection (?:reset|refused|aborted)|network", "Check the network, then run it again"),
    (r"\b404\b|not found|does not exist", "It may have been deleted, or the account cannot see it"),
)


_HTTP_CODES = {"400", "401", "403", "404", "409", "429", "500", "502", "503", "504"}


def hint(message: str) -> str:
    return next((text for pattern, text in _HINTS if re.search(pattern, message, re.I)), "")


def group_errors(errors: list[dict]) -> list[dict]:
    """Join errors that differ only by IDs, numbers or names in quotes."""
    groups: dict[tuple, dict] = {}
    for error in errors:
        message = str(error.get("error", ""))
        shape = re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "#", message, flags=re.I)
        shape = re.sub(r"https?://\S+|'[^']*'|\"[^\"]*\"", "#", shape)
        # Keep HTTP status codes, so "access denied" and "not found" stay apart.
        shape = re.sub(r"\d+", lambda m: m[0] if m[0] in _HTTP_CODES else "#", shape)
        key = (error.get("category", ""), shape[:300])
        group = groups.setdefault(key, {"category": key[0], "example": message, "hint": hint(message), "count": 0, "names": []})
        group["count"] += 1
        if len(group["names"]) < 5:
            group["names"].append(error.get("name", ""))
    return sorted(groups.values(), key=lambda g: -g["count"])


def compare(new: list[dict], old: list[dict], new_errors: list[dict], old_errors: list[dict], limit: int = 200) -> dict:
    """What changed between two inventories."""
    def names(rows):
        return {f"{r.get('category', '')}: {r.get('name', '')}" for r in rows}
    result = {}
    for key, values in (("added", names(new) - names(old)), ("removed", names(old) - names(new)),
                        ("new_errors", names(new_errors) - names(old_errors)),
                        ("fixed_errors", names(old_errors) - names(new_errors))):
        result[key] = {"total": len(values), "names": sorted(values)[:limit]}
    return result
