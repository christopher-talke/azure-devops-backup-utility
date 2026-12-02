"""Send alerts by email, Teams and webhook when a backup fails, is late or recovers."""

from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import logging
import os
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from urllib.parse import urlparse

from . import health

logger = logging.getLogger(__name__)
STATE_BLOB = "alert-state.json"


class AlertError(Exception):
    """Safe to show: never contains a URL or password."""


def channels() -> list[str]:
    env = os.environ
    found = []
    if env.get("ALERT_EMAIL_TO") and env.get("ALERT_SMTP_HOST") and env.get("ALERT_EMAIL_FROM"):
        found.append("email")
    if env.get("ALERT_TEAMS_URL"):
        found.append("teams")
    if env.get("ALERT_WEBHOOK_URL"):
        found.append("webhook")
    return found


def misconfigured() -> list[str]:
    """Settings that are half filled in. Silence here would look like 'all is well'."""
    names = ("ALERT_EMAIL_TO", "ALERT_EMAIL_FROM", "ALERT_SMTP_HOST")
    missing = [n for n in names if not os.environ.get(n)]
    return [f"Email needs {', '.join(missing)}"] if 0 < len(missing) < len(names) else []


# -- messages ---------------------------------------------------------------

def build(event: str, row: dict) -> dict:
    """One channel-neutral message. *event* is failed, warning, recovered or test."""
    latest = row.get("latest") or {}
    title = {"failed": "Backup failed", "warning": "Backup needs attention",
             "recovered": "Backup is healthy again", "test": "Test alert"}[event]
    if event == "failed" and row.get("overdue"):
        title = "Backup overdue"
    link = os.environ.get("DASHBOARD_URL", "").rstrip("/")
    if link and latest:
        link += f"/#/run/{latest['host']}/{latest['org']}/{latest['timestamp']}"
    return {"event": event, "title": title, "organisation": row.get("org", ""),
            "status": row.get("status", ""), "reasons": row.get("reasons", [])[:10],
            "latest_backup": latest.get("timestamp", ""), "link": link}


def _facts(msg: dict) -> list[tuple[str, str]]:
    facts = [("Organisation", msg["organisation"]), ("Latest backup", msg["latest_backup"])]
    return [(k, v) for k, v in facts if v]


def teams_payload(msg: dict) -> dict:
    """Adaptive Card for a Teams "Workflows" webhook. Old connectors shut down in May 2026."""
    colour = {"failed": "Attention", "warning": "Warning"}.get(msg["event"], "Good")
    plain = {"type": "TextBlock", "wrap": True}
    body = [{**plain, "text": msg["title"], "weight": "Bolder", "size": "Medium", "color": colour}]
    # RichTextBlock shows text exactly as written; TextBlock would treat names as Markdown.
    for reason in msg["reasons"]:
        body.append({"type": "RichTextBlock", "inlines": [{"type": "TextRun", "text": "• " + reason[:300]}]})
    for name, value in _facts(msg):
        body.append({"type": "RichTextBlock", "inlines": [
            {"type": "TextRun", "text": name + ": ", "weight": "Bolder"}, {"type": "TextRun", "text": value}]})
    card = {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard",
            "version": "1.4", "body": body}
    if msg["link"].startswith("https://"):
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open dashboard", "url": msg["link"]}]
    return {"type": "message", "attachments": [
        {"contentType": "application/vnd.microsoft.card.adaptive", "contentUrl": None, "content": card}]}


def email_message(msg: dict) -> EmailMessage:
    def line(text: str) -> str:
        return " ".join(text.split())  # no header injection
    mail = EmailMessage()
    mail["Subject"] = line(f"[ADO backup] {msg['title']}: {msg['organisation']}".rstrip(": "))
    mail["From"] = line(os.environ["ALERT_EMAIL_FROM"])
    mail["To"] = ", ".join(a.strip() for a in os.environ["ALERT_EMAIL_TO"].replace(";", ",").split(",") if a.strip())
    text = [msg["title"], ""] + [f"- {r}" for r in msg["reasons"]] + [""]
    text += [f"{k}: {v}" for k, v in _facts(msg)]
    if msg["link"]:
        text += ["", "Open the dashboard: " + msg["link"]]
    mail.set_content("\n".join(text) + "\n")
    return mail


# -- sending ----------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        return None


def _post(url: str, payload: dict, headers: dict[str, str] | None = None) -> None:
    if urlparse(url).scheme != "https":
        raise AlertError("The address must start with https://")
    body = json.dumps(payload).encode()
    extra = {"Content-Type": "application/json", "User-Agent": "ado-backup-dashboard", **(headers or {})}
    secret = os.environ.get("ALERT_WEBHOOK_SECRET") if headers is not None else None
    if secret:
        stamp = str(int(datetime.datetime.now(datetime.timezone.utc).timestamp()))
        mac = hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        extra.update({"X-Backup-Timestamp": stamp, "X-Backup-Signature": f"sha256={mac}"})
    request = urllib.request.Request(url, data=body, headers=extra, method="POST")
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=20) as response:
            response.read(1024)
    except urllib.error.HTTPError as exc:
        raise AlertError(f"The other end replied with error {exc.code}") from None
    except (OSError, ValueError):
        raise AlertError("Could not connect") from None


def _send_email(msg: dict) -> None:
    env = os.environ
    try:
        port = int(env.get("ALERT_SMTP_PORT", "587"))
        context = ssl.create_default_context()
        smtp = (smtplib.SMTP_SSL(env["ALERT_SMTP_HOST"], port, timeout=20, context=context) if port == 465
                else smtplib.SMTP(env["ALERT_SMTP_HOST"], port, timeout=20))
        with smtp:
            if port != 465:
                smtp.starttls(context=context)  # raises if the server cannot encrypt
            if env.get("ALERT_SMTP_USER"):
                smtp.login(env["ALERT_SMTP_USER"], env.get("ALERT_SMTP_PASSWORD", ""))
            if smtp.send_message(email_message(msg)):
                raise AlertError("Some email addresses were refused")
    except smtplib.SMTPAuthenticationError:
        raise AlertError("The email server refused the user name or password") from None
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        raise AlertError(f"The email could not be sent ({type(exc).__name__})") from None


def _send(channel: str, msg: dict) -> None:
    if channel == "email":
        _send_email(msg)
    elif channel == "teams":
        _post(os.environ["ALERT_TEAMS_URL"], teams_payload(msg))
    else:
        _post(os.environ["ALERT_WEBHOOK_URL"], {"version": 1, **msg}, headers={})


def deliver(msg: dict, only: list[str] | None = None) -> dict[str, str]:
    """Send to each channel. One broken channel never stops the others. "" means sent."""
    result = {}
    for channel in channels() if only is None else only:
        try:
            _send(channel, msg)
            result[channel] = ""
        except AlertError as exc:
            result[channel] = str(exc)
        except Exception as exc:  # noqa: BLE001 - must not stop the other channels
            result[channel] = f"Unexpected problem ({type(exc).__name__})"
        if result[channel]:
            logger.error("Alert by %s failed: %s", channel, result[channel])
    return result


# -- deciding what to send --------------------------------------------------

def decide(rows: list[dict], state: dict, now: datetime.datetime) -> list[dict]:
    """Alerts due now: on change, a daily reminder while failing, and unsent retries."""
    due = []
    for row in rows:
        key = f"{row['host']}/{row['org']}"
        last = state.get(key) or {}
        status, old = row["status"], last.get("status", health.HEALTHY)
        # A new problem counts as a change; a backup merely getting older does not.
        detail = [r for r in row["reasons"] if not r.startswith("Overdue")] + (["overdue"] if row["overdue"] else [])
        mark = hashlib.sha256(json.dumps([status, detail]).encode()).hexdigest()[:16]
        if status == health.HEALTHY and old == health.HEALTHY:
            only = [c for c in last.get("unsent", []) if c in channels()]
            if only:
                due.append({"key": key, "event": "recovered", "row": row, "mark": mark, "only": only})
            continue
        changed = mark != last.get("mark")
        sent = last.get("sent_at")
        remind = status == health.FAILED and sent and now - datetime.datetime.fromisoformat(sent) >= datetime.timedelta(hours=24)
        event = "recovered" if status == health.HEALTHY else status
        if changed or remind:
            due.append({"key": key, "event": event, "row": row, "mark": mark, "only": None})
        else:
            only = [c for c in last.get("unsent", []) if c in channels()]
            if only:
                due.append({"key": key, "event": event, "row": row, "mark": mark, "only": only})
    return due


def run(rows: list[dict], load, save, now: datetime.datetime) -> None:
    """Send everything due. State is saved after each alert, so a crash cannot repeat them all."""
    if not channels():
        logger.warning("No alert channel is set up")
        return
    state = load()
    for alert in decide(rows, state, now):
        outcome = deliver(build(alert["event"], alert["row"]), alert["only"])
        state[alert["key"]] = {"status": alert["row"]["status"], "mark": alert["mark"], "sent_at": now.isoformat(),
                               "unsent": sorted(c for c, problem in outcome.items() if problem)}
        save(state)


def _state_container():
    """Alert memory lives in the Function App's own storage, so backups can stay read-only."""
    from azure.storage.blob import ContainerClient
    name = "ado-backup-dashboard"
    conn = os.environ.get("AzureWebJobsStorage")
    if conn:
        return ContainerClient.from_connection_string(conn, container_name=name)
    from azure.identity import DefaultAzureCredential
    url = os.environ.get("AzureWebJobsStorage__blobServiceUri")
    if not url:
        url = f"https://{os.environ['AzureWebJobsStorage__accountName']}.blob.core.windows.net"
    return ContainerClient(url, container_name=name, credential=DefaultAzureCredential())


def load_state() -> dict:
    from azure.core.exceptions import ResourceNotFoundError
    try:
        return json.loads(_state_container().download_blob(STATE_BLOB).readall())
    except (ResourceNotFoundError, ValueError):
        return {}


def save_state(state: dict) -> None:
    from azure.core.exceptions import ResourceExistsError
    container = _state_container()
    try:
        container.create_container()
    except ResourceExistsError:
        pass
    container.upload_blob(STATE_BLOB, json.dumps(state), overwrite=True)
