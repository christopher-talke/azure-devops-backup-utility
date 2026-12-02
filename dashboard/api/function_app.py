"""HTTP endpoints, the hourly alert timer and the web page. Only backup summaries are served."""

from __future__ import annotations

import datetime
import functools
import io
import json
import logging
import os
import re
from pathlib import Path

import azure.functions as func

from . import alerts, health, list_runs, read_errors, read_json, read_log, valid_id

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
_BACKUP = "api/backups/{host}/{org}/{stamp}"
_HEADERS = {
    "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
}


def _json(data, status: int = 200) -> func.HttpResponse:
    return func.HttpResponse(json.dumps(data), status_code=status, mimetype="application/json")


def require_login(handler):
    """Refuse requests unless Azure's Easy Auth is on and has signed the user in.

    Azure sets WEBSITE_AUTH_ENABLED itself. Only then can the principal header be
    trusted, because Easy Auth strips copies sent by the caller.
    """

    @functools.wraps(handler)
    def wrapper(req: func.HttpRequest) -> func.HttpResponse:
        local = os.environ.get("AZURE_FUNCTIONS_ENVIRONMENT") == "Development" and not os.environ.get("WEBSITE_INSTANCE_ID")
        enabled = os.environ.get("WEBSITE_AUTH_ENABLED", "").lower() == "true"
        if not local and not (enabled and req.headers.get("X-MS-CLIENT-PRINCIPAL-ID")):
            response = _json({"error": "Sign-in required. Turn on App Service authentication."}, 401)
        else:
            try:
                response = handler(req)
            except Exception:  # noqa: BLE001 - details go to the log, not the browser
                logging.exception("Request failed")
                response = _json({"error": "Could not read backup storage"}, 502)
        response.headers.update(_HEADERS)
        return response

    return wrapper


def _number(req: func.HttpRequest, name: str, default: int, most: int) -> int:
    try:
        return min(max(0, int(req.params.get(name, default))), most)
    except ValueError:
        return default


def max_age_hours() -> float:
    try:
        return float(os.environ.get("BACKUP_MAX_AGE_HOURS", "192"))  # weekly, plus a day
    except ValueError:
        return 192.0


def _runs(req: func.HttpRequest | None = None) -> list[dict]:
    return _assessed(refresh=bool(req and req.params.get("refresh")))


def _assessed(*, refresh: bool) -> list[dict]:
    now = datetime.datetime.now(datetime.timezone.utc)
    return health.assess_all([r for r in list_runs(refresh=refresh) if not health.uploading(r, now)])


def _brief(run: dict | None) -> dict | None:
    if run is None:
        return None
    manifest = run.get("manifest") or {}
    return {"host": run["host"], "org": run["org"], "timestamp": run["timestamp"], "health": run["health"],
            "items": manifest.get("total_entities", 0), "errors": manifest.get("total_errors", 0),
            "duration_seconds": manifest.get("duration_seconds"), "data_files": run["data_files"],
            "data_bytes": run["data_bytes"]}


def _page(req: func.HttpRequest, rows: list[dict], fields: tuple[str, ...]) -> dict:
    """Filter by text, category and project, then return one page."""
    text = req.params.get("q", "").lower()
    for key in ("category", "project", "status"):
        wanted = req.params.get(key)
        if wanted and key == "project":
            rows = [r for r in rows if str(r.get("project") or r.get("name", "")).split("/")[0] == wanted]
        elif wanted:
            rows = [r for r in rows if r.get(key) == wanted]
    if text:
        rows = [r for r in rows if any(text in str(r.get(f, "")).lower() for f in fields)]
    start = _number(req, "offset", 0, 10**9)
    return {"total": len(rows), "rows": rows[start:start + _number(req, "limit", 100, 500)]}


def _find(req: func.HttpRequest):
    """Return (run, earlier runs of the same organisation), or (None, [])."""
    p = req.route_params
    key = (p.get("host", ""), p.get("org", ""), p.get("stamp", ""))
    if not valid_id(*key):
        return None, []
    runs = [r for r in _runs(req) if (r["host"], r["org"]) == key[:2]]
    for i, run in enumerate(runs):
        if run["timestamp"] == key[2]:
            return run, runs[i + 1:]
    return None, []


def _prefix(run: dict) -> str:
    return f"{run['host']}/{run['org']}/{run['timestamp']}"


def ascii_name(text: str) -> str:
    """Only characters that are safe in a response header."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", text)


def _missing() -> func.HttpResponse:
    return _json({"error": "Backup not found"}, 404)


@app.route(route="api/overview", methods=["GET"])
@require_login
def get_overview(req: func.HttpRequest) -> func.HttpResponse:
    now = datetime.datetime.now(datetime.timezone.utc)
    rows = health.overview(_runs(req), max_age_hours(), now)
    return _json({"generated_at": now.isoformat(), "max_age_hours": max_age_hours(),
                  "alerts": alerts.channels(), "alert_problems": alerts.misconfigured(),
                  "organisations": [{**r, "latest": _brief(r["latest"]), "last_good": _brief(r["last_good"])} for r in rows]})


@app.route(route="api/backups", methods=["GET"])
@require_login
def list_backups(req: func.HttpRequest) -> func.HttpResponse:
    runs = _runs(req)
    if req.params.get("org"):
        runs = [r for r in runs if f"{r['host']}/{r['org']}" == req.params["org"]]
    if req.params.get("status"):
        runs = [r for r in runs if r["health"]["status"] == req.params["status"]]
    start = _number(req, "offset", 0, 10**9)
    return _json({"total": len(runs), "rows": [_brief(r) for r in runs[start:start + _number(req, "limit", 50, 200)]]})


@app.route(route=_BACKUP, methods=["GET"])
@require_login
def get_backup(req: func.HttpRequest) -> func.HttpResponse:
    run, older = _find(req)
    if run is None:
        return _missing()
    return _json({**_brief(run), "manifest": run["manifest"], "verification": run["verification"],
                  "previous": _brief(older[0]) if older else None})


@app.route(route=_BACKUP + "/errors", methods=["GET"])
@require_login
def get_errors(req: func.HttpRequest) -> func.HttpResponse:
    run, _ = _find(req)
    if run is None:
        return _missing()
    errors = read_errors(_prefix(run))
    page = _page(req, errors, ("name", "error", "category"))
    return _json({**page, "categories": sorted({e.get("category", "") for e in errors}),
                  "groups": health.group_errors(errors)[:100]})


@app.route(route=_BACKUP + "/inventory", methods=["GET"])
@require_login
def get_inventory(req: func.HttpRequest) -> func.HttpResponse:
    run, _ = _find(req)
    if run is None:
        return _missing()
    rows = read_json(f"{_prefix(run)}/_indexes/inventory.json")
    if rows is None:
        return _json({"error": "The list of saved items is missing"}, 404)
    return _json({**_page(req, rows, ("name", "category")), "categories": sorted({r.get("category", "") for r in rows})})


@app.route(route=_BACKUP + "/verification", methods=["GET"])
@require_login
def get_verification(req: func.HttpRequest) -> func.HttpResponse:
    run, _ = _find(req)
    if run is None:
        return _missing()
    report = read_json(f"{_prefix(run)}/_indexes/verification_report.json")
    if report is None:
        return _json({"exists": False, "total": 0, "rows": []})
    order = {"fail": 0, "error": 1, "skip": 2}
    rows = sorted(report.get("results") or [], key=lambda r: order.get(r.get("status"), 3))
    return _json({"exists": True, "summary": report.get("summary"), "verified_at": report.get("verified_at"),
                  **_page(req, rows, ("item", "project", "category", "note"))})


_LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}


@app.route(route=_BACKUP + "/log", methods=["GET"])
@require_login
def get_log(req: func.HttpRequest) -> func.HttpResponse:
    run, _ = _find(req)
    if run is None:
        return _missing()
    text, cut = read_log(_prefix(run))
    if req.params.get("download") and text is not None:
        name = f"backup-log-{ascii_name(run['org'])}-{run['timestamp']}{'-newest-part' if cut else ''}.jsonl"
        return func.HttpResponse(text, mimetype="application/x-ndjson",
                                 headers={"Content-Disposition": f'attachment; filename="{name}"'})
    least, words = _LEVELS.get(req.params.get("level", ""), 0), req.params.get("q", "").lower()
    start, limit = _number(req, "offset", 0, 10**9), _number(req, "limit", 200, 500)
    total, rows = 0, []
    for line in io.StringIO(text or ""):
        try:
            row = json.loads(line)
            number = _LEVELS.get(row["level"], 50)
        except (ValueError, KeyError, TypeError):  # a line cut short by a crash is still shown
            row, number = {"timestamp": "", "level": "ERROR", "source": "", "message": line.strip()}, 40
        if number < least or (words and words not in f"{row.get('source')} {row.get('message')}".lower()):
            continue
        if start <= total < start + limit:
            rows.append(row)
        total += 1
    return _json({"exists": text is not None, "cut": cut, "total": total, "rows": rows})


@app.route(route=_BACKUP + "/changes", methods=["GET"])
@require_login
def get_changes(req: func.HttpRequest) -> func.HttpResponse:
    run, older = _find(req)
    if run is None:
        return _missing()
    if not older:
        return _json({"previous": None})
    sides = []
    for side in (run, older[0]):
        rows = read_json(f"{_prefix(side)}/_indexes/inventory.json")
        if rows is None:
            return _json({"error": "One of the two backups has no list of saved items"}, 404)
        sides.append((rows, read_errors(_prefix(side))))
    (new, new_errors), (old, old_errors) = sides
    return _json({"previous": _brief(older[0]), **health.compare(new, old, new_errors, old_errors)})


@app.route(route="api/alerts/test", methods=["POST"])
@require_login
def test_alert(req: func.HttpRequest) -> func.HttpResponse:
    # Another website cannot add this header without permission, so it cannot trigger alerts.
    if req.headers.get("X-Requested-With") != "ado-backup-dashboard":
        return _json({"error": "Request refused"}, 403)
    if not alerts.channels():
        return _json({"error": "No alert channel is set up"}, 400)
    row = {"reasons": ["This is a test. Nothing is wrong."], "status": "healthy"}
    return _json({"results": alerts.deliver(alerts.build("test", row))})


@app.timer_trigger(schedule="0 15 * * * *", arg_name="timer", run_on_startup=False, use_monitor=True)
def check_backups(timer: func.TimerRequest) -> None:
    """Hourly. If storage cannot be read, say so: silence would look like success."""
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        rows = health.overview(_assessed(refresh=True), max_age_hours(), now)
        reasons = [] if rows else ["No backups were found in storage"]
    except Exception:  # noqa: BLE001
        logging.exception("Could not read backup storage")
        rows, reasons = [], ["The dashboard could not read backup storage"]
    monitor = {"host": "dashboard", "org": "monitor", "overdue": False, "reasons": reasons,
               "status": health.FAILED if reasons else health.HEALTHY}
    for problem in alerts.misconfigured():
        logging.error("Alerts: %s", problem)
    alerts.run([monitor, *rows], alerts.load_state, alerts.save_state, now)


_STATIC = {"index.html": "text/html", "style.css": "text/css", "app.js": "application/javascript"}


def _static(name: str) -> func.HttpResponse:
    return func.HttpResponse((_FRONTEND / name).read_text(encoding="utf-8"), mimetype=_STATIC[name])


@app.route(route="/", methods=["GET"])
@require_login
def index(req: func.HttpRequest) -> func.HttpResponse:
    return _static("index.html")


@app.route(route="style.css", methods=["GET"])
@require_login
def style_css(req: func.HttpRequest) -> func.HttpResponse:
    return _static("style.css")


@app.route(route="app.js", methods=["GET"])
@require_login
def app_js(req: func.HttpRequest) -> func.HttpResponse:
    return _static("app.js")
