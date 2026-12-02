"""Dashboard: login, health rules, alerts and API. Skipped where azure-functions is not installed."""

import datetime
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HAVE = importlib.util.find_spec("azure") and importlib.util.find_spec("azure.functions")


@unittest.skipUnless(HAVE, "azure-functions not installed")
class TestLogin(unittest.TestCase):
    def call(self, env, headers):
        sys.path.insert(0, str(Path(__file__).parent.parent / "dashboard"))
        import azure.functions as func
        import api.function_app as f
        req = func.HttpRequest("GET", "/", headers=headers, params={}, route_params={}, body=b"")
        with patch.dict(os.environ, env, clear=True):
            return f.require_login(lambda r: func.HttpResponse("ok"))(req).status_code

    def test_login(self):
        user = {"X-MS-CLIENT-PRINCIPAL-ID": "u"}
        self.assertEqual(self.call({}, {}), 401)
        self.assertEqual(self.call({}, user), 401)  # forged header, login is off
        self.assertEqual(self.call({"WEBSITE_AUTH_ENABLED": "True"}, {}), 401)
        self.assertEqual(self.call({"WEBSITE_AUTH_ENABLED": "True"}, user), 200)
        self.assertEqual(self.call({"AZURE_FUNCTIONS_ENVIRONMENT": "Development"}, {}), 200)
        self.assertEqual(self.call({"AZURE_FUNCTIONS_ENVIRONMENT": "Development", "WEBSITE_INSTANCE_ID": "x"}, {}), 401)

    def test_every_route_is_protected(self):
        src = (Path(__file__).parent.parent / "dashboard/api/function_app.py").read_text()
        self.assertEqual(src.count("@app.route("), src.count("\n@require_login\n"))


NOW = datetime.datetime(2026, 11, 30, 3, tzinfo=datetime.timezone.utc)
MANIFEST = {"total_entities": 1000, "total_errors": 0, "complete": True, "projects": ["A", "B"]}
CHECKED = {"summary": {"passed": 9, "failed": 0, "errors": 0, "skipped": 0}}


def a_run(day=30, **kw):
    manifest = {**MANIFEST, **kw.pop("m", {})}
    return {"host": "dev.azure.com", "org": "o", "timestamp": f"202611{day:02d}T020000Z", "manifest": manifest,
            "verification": CHECKED, "data_files": 1, "data_bytes": 9, **kw}


class Dash(unittest.TestCase):
    def setUp(self):
        p = str(Path(__file__).parent.parent / "dashboard")
        if p not in sys.path:
            sys.path.insert(0, p)


@unittest.skipUnless(HAVE, "azure-functions not installed")
class TestHealth(Dash):
    def status(self, run, older=()):
        from api import health
        return health.assess(run, list(older))["status"]

    def test_status(self):
        for want, run in [
            ("healthy", a_run()),
            ("failed", a_run(manifest=None)),
            ("failed", a_run(m={"complete": False})),
            ("failed", a_run(data_files=0)),
            ("failed", a_run(data_bytes=0)),
            ("failed", a_run(m={"total_entities": 0})),
            ("warning", a_run(m={"total_errors": 3})),
            ("failed", a_run(m={"total_errors": 900})),
            ("failed", a_run(verification={"summary": {"passed": 1, "failed": 1}})),
            ("warning", a_run(verification={"summary": {"passed": 1, "errors": 1}})),
            ("warning", a_run(m={"limits_applied": {"max_items": 5}})),
            ("healthy", a_run(verification=None)),
        ]:
            self.assertEqual(self.status(run), want, run)

    def test_drop_and_missing_project(self):
        self.assertEqual(self.status(a_run(m={"total_entities": 700}), [a_run(29)]), "warning")
        self.assertEqual(self.status(a_run(m={"projects": ["A"]}), [a_run(29)]), "warning")
        # A smaller run with different settings is not a drop.
        small = a_run(m={"total_entities": 50, "limits_applied": {"components": ["git"]}})
        self.assertEqual(self.status(small, [a_run(29)]), "healthy")

    def test_overdue_and_uploading(self):
        from api import health
        runs = health.assess_all([a_run(20, manifest=None), a_run(10)])
        row = health.overview(runs, 192, NOW)[0]
        self.assertTrue(row["overdue"])
        self.assertEqual(row["last_good"]["timestamp"][:8], "20261110")
        new = NOW - datetime.timedelta(minutes=5)
        self.assertTrue(health.uploading(a_run(manifest=None, modified=new), NOW))
        self.assertFalse(health.uploading(a_run(modified=new), NOW))

    def test_errors_are_grouped(self):
        from api import health
        groups = health.group_errors([{"category": "git", "name": str(i), "error": f"HTTP 403 for item {i}"} for i in range(450, 459)]
                                     + [{"category": "git", "name": "x", "error": "HTTP 404 for item 1"}])
        self.assertEqual([g["count"] for g in groups], [9, 1])
        self.assertIn("read access", groups[0]["hint"])


@unittest.skipUnless(HAVE, "azure-functions not installed")
class TestAlerts(Dash):
    ENV = {"ALERT_EMAIL_TO": "a@example.com; b@example.com", "ALERT_EMAIL_FROM": "c@example.com", "ALERT_SMTP_HOST": "h",
           "ALERT_TEAMS_URL": "https://t.example/secret", "ALERT_WEBHOOK_URL": "https://w.example/secret"}

    def row(self, status, reasons=(), overdue=False):
        return {"host": "h", "org": "o", "status": status, "reasons": list(reasons), "overdue": overdue, "latest": a_run()}

    def test_when_alerts_are_sent(self):
        from api import alerts
        state, sent = {}, []

        def tick(hours, row):
            sent.clear()
            alerts.run([row], lambda: json.loads(json.dumps(state)), lambda s: state.update(s), NOW + datetime.timedelta(hours=hours))
            return list(sent)
        with patch.dict(os.environ, self.ENV, clear=True), \
                patch.object(alerts, "_send", lambda c, m: sent.append((c, m["event"]))):
            self.assertEqual(tick(0, self.row("healthy")), [])
            self.assertEqual(tick(1, self.row("failed", ["x"])), [(c, "failed") for c in ("email", "teams", "webhook")])
            self.assertEqual(tick(2, self.row("failed", ["x"])), [])          # no repeats
            self.assertEqual(len(tick(26, self.row("failed", ["x"]))), 3)     # daily reminder
            self.assertEqual(len(tick(27, self.row("failed", ["x", "y"]))), 3)  # new problem
            self.assertEqual(tick(28, self.row("healthy"))[0][1], "recovered")
            self.assertEqual(tick(29, self.row("healthy")), [])
            self.assertEqual(len(tick(30, self.row("failed", ["Overdue: 9 days"], True))), 3)
            self.assertEqual(tick(31, self.row("failed", ["Overdue: 10 days"], True)), [])

    def test_one_broken_channel_is_retried_alone(self):
        from api import alerts
        state, sent, broken = {}, [], {"teams"}

        def send(channel, msg):
            if channel in broken:
                raise alerts.AlertError("no")
            sent.append(channel)
        with patch.dict(os.environ, self.ENV, clear=True), patch.object(alerts, "_send", send), self.assertLogs(level="ERROR"):
            for _ in range(2):
                alerts.run([self.row("failed", ["x"])], lambda: dict(state), state.update, NOW)
            broken.clear()
            alerts.run([self.row("failed", ["x"])], lambda: dict(state), state.update, NOW)
        self.assertEqual(sent, ["email", "webhook", "teams"])

    def test_messages(self):
        from api import alerts
        with patch.dict(os.environ, {**self.ENV, "DASHBOARD_URL": "https://d.example"}, clear=True):
            msg = alerts.build("failed", self.row("failed", ["a *b* [c](d)"]))
            card = alerts.teams_payload(msg)["attachments"][0]
            self.assertEqual(card["contentType"], "application/vnd.microsoft.card.adaptive")
            self.assertEqual(card["content"]["actions"][0]["url"], "https://d.example/#/run/dev.azure.com/o/20261130T020000Z")
            mail = alerts.email_message({**msg, "organisation": "x\r\nBcc: e@example.com"})
            self.assertEqual(mail["To"], "a@example.com, b@example.com")
            self.assertIsNone(mail["Bcc"])

    def test_half_set_up_email_is_reported(self):
        from api import alerts
        with patch.dict(os.environ, {"ALERT_EMAIL_TO": "a@example.com"}, clear=True):
            self.assertEqual(alerts.channels(), [])
            self.assertTrue(alerts.misconfigured())

    def test_webhook_over_http(self):
        """A real request to a local server: body, signature, redirects and errors."""
        import hashlib
        import hmac
        import http.server
        import threading
        from api import alerts
        got = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                got.append((dict(self.headers), self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response({"/bad": 500, "/move": 302}.get(self.path, 202))
                self.send_header("Location", "/elsewhere")
                self.end_headers()

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with patch.dict(os.environ, {"ALERT_WEBHOOK_SECRET": "k"}, clear=True):
                with self.assertRaises(alerts.AlertError):
                    alerts._post(base + "/ok", {})  # http is refused
                with patch.object(alerts, "urlparse", lambda u: type("U", (), {"scheme": "https"})):
                    alerts._post(base + "/ok", {"event": "test"}, headers={})
                    for path in ("/bad", "/move"):
                        with self.assertRaises(alerts.AlertError) as caught:
                            alerts._post(base + path, {}, headers={})
                        self.assertNotIn("127.0.0.1", str(caught.exception))
                    alerts._post(base + "/ok", {})  # Teams never gets a signature
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(len(got), 4)
        head, body = got[0]
        want = hmac.new(b"k", head["X-Backup-Timestamp"].encode() + b"." + body, hashlib.sha256).hexdigest()
        self.assertEqual(head["X-Backup-Signature"], "sha256=" + want)
        self.assertNotIn("X-Backup-Signature", got[3][0])

    def test_email_is_always_encrypted(self):
        from api import alerts
        with patch.dict(os.environ, {**self.ENV, "ALERT_SMTP_USER": "u", "ALERT_SMTP_PASSWORD": "p"}, clear=True), \
                patch("api.alerts.smtplib.SMTP") as smtp:
            server = smtp.return_value.__enter__.return_value = smtp.return_value
            server.send_message.return_value = {}
            alerts._send_email(alerts.build("test", {"reasons": []}))
            self.assertEqual([c[0] for c in server.method_calls][:3], ["starttls", "login", "send_message"])
            server.starttls.side_effect = OSError("no TLS at h")
            with self.assertRaises(alerts.AlertError):
                alerts._send_email(alerts.build("test", {"reasons": []}))
            self.assertEqual(server.login.call_count, 1)


@unittest.skipUnless(HAVE, "azure-functions not installed")
class TestApi(Dash):
    def get(self, handler, stamp="", method="GET", headers=None, **params):
        import azure.functions as func
        import api.function_app as f
        route = {"host": "dev.azure.com", "org": "o", "stamp": stamp}
        req = func.HttpRequest(method, "/", headers=headers or {}, params=params, route_params=route, body=b"")
        with patch.dict(os.environ, {"AZURE_FUNCTIONS_ENVIRONMENT": "Development"}, clear=True):
            res = getattr(f, handler).build().get_user_function()(req)
        return res.status_code, json.loads(res.get_body())

    def store(self, files):
        from azure.core.exceptions import ResourceNotFoundError
        old = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)

        class Blob:
            def __init__(self, data): self.data = data
            def readall(self): return self.data

        class Container:
            def list_blobs(self):
                return [type("B", (), {"name": n, "size": len(d), "etag": str(hash(d)), "last_modified": old}) for n, d in files.items()]

            def get_blob_client(self, name):
                me = self
                return type("C", (), {
                    "get_blob_properties": lambda s: type("P", (), {"size": len(me.download_blob(name).readall())}),
                    "download_blob": lambda s, offset=0, length=None:
                        Blob(me.download_blob(name).readall()[offset:][:length])})()

            def download_blob(self, name):
                if isinstance(files.get(name), Exception):
                    raise files[name]
                if name not in files:
                    raise ResourceNotFoundError("gone")
                return Blob(files[name])
        import api
        api._list_cache.update(data=None, at=0.0)
        api._blob_cache.clear()
        p = patch.object(api, "get_container_client", Container)
        p.start()
        self.addCleanup(p.stop)

    def files(self, day, count=3, errors=0):
        base = f"dev.azure.com/o/202611{day:02d}T020000Z"
        names = [{"category": "git", "name": f"A/{i}", "timestamp": ""} for i in range(count)]
        return {f"{base}/_indexes/manifest.json": json.dumps({**MANIFEST, "total_entities": count, "total_errors": errors}).encode(),
                f"{base}/_indexes/inventory.json": json.dumps(names).encode(),
                f"{base}/_indexes/errors.jsonl": b'{"category":"git","name":"A/z","error":"403"}\n' * errors,
                f"{base}.tar.gz": b"data"}

    def test_reading(self):
        self.store({**self.files(29, 300), **self.files(30, 250, 2), "junk.txt": b"", "a/../b/c": b""})
        code, data = self.get("list_backups")
        self.assertEqual((code, data["total"]), (200, 2))
        self.assertEqual(data["rows"][0]["data_files"], 1)  # {timestamp}.tar.gz beside _indexes
        stamp = data["rows"][0]["timestamp"]
        self.assertEqual(self.get("get_inventory", stamp, offset="200")[1]["total"], 250)
        self.assertEqual(len(self.get("get_inventory", stamp, offset="200")[1]["rows"]), 50)
        self.assertEqual(self.get("get_inventory", stamp, q="a/249")[1]["total"], 1)
        self.assertEqual(self.get("get_inventory", stamp, limit="-5", offset="x")[0], 200)
        self.assertEqual(self.get("get_errors", stamp)[1]["groups"][0]["count"], 2)
        self.assertEqual(self.get("get_changes", stamp)[1]["removed"]["total"], 50)
        self.assertEqual(self.get("get_verification", stamp)[1]["exists"], False)
        self.assertEqual(self.get("get_backup", "../../x")[0], 404)
        self.assertEqual(self.get("get_overview")[1]["organisations"][0]["org"], "o")

    def test_storage_trouble_is_never_shown_as_no_errors(self):
        files = self.files(30)
        self.store(files)
        self.get("list_backups")
        files["dev.azure.com/o/20261130T020000Z/_indexes/errors.jsonl"] = RuntimeError("secret detail")
        with self.assertLogs(level="ERROR"):
            code, data = self.get("get_errors", "20261130T020000Z")
        self.assertEqual(code, 502)
        self.assertNotIn("secret", json.dumps(data))

    def test_log(self):
        base = "dev.azure.com/o/20261130T020000Z/_indexes/log.jsonl"
        files = self.files(30)
        self.store(files)
        stamp = "20261130T020000Z"
        self.assertEqual(self.get("get_log", stamp)[1]["exists"], False)
        lines = [{"timestamp": "t", "level": lv, "source": "azcli", "message": f"m{i}"}
                 for i, lv in enumerate(["DEBUG", "INFO", "WARNING", "ERROR"] * 100)]
        files[base] = "\n".join(json.dumps(x) for x in lines).encode() + b'\n{"cut sho'
        data = self.get("get_log", stamp)[1]
        self.assertEqual((data["total"], len(data["rows"]), data["cut"]), (401, 200, False))
        self.assertEqual(self.get("get_log", stamp, level="WARNING")[1]["total"], 201)
        self.assertEqual(self.get("get_log", stamp, q="M399")[1]["total"], 1)
        self.assertEqual(self.get("get_log", stamp, offset="400")[1]["rows"][0]["message"], '{"cut sho')
        import api
        with patch.object(api, "_LOG_LIMIT", 300):
            data = self.get("get_log", stamp)[1]
        self.assertTrue(data["cut"])
        self.assertEqual(data["rows"][0]["source"], "azcli")  # starts on a whole line
        import azure.functions as func
        import api.function_app as f
        req = func.HttpRequest("GET", "/", params={"download": "1"}, body=b"",
                               route_params={"host": "dev.azure.com", "org": "o", "stamp": stamp})
        with patch.dict(os.environ, {"AZURE_FUNCTIONS_ENVIRONMENT": "Development"}, clear=True):
            res = f.get_log.build().get_user_function()(req)
        self.assertEqual(res.get_body(), files[base])
        self.assertIn("attachment", res.headers["Content-Disposition"])
        files[base] = RuntimeError("secret detail")
        with self.assertLogs(level="ERROR"):
            self.assertEqual(self.get("get_log", stamp)[0], 502)

    def test_log_stays_inside_its_backup(self):
        import azure.functions as func
        import api.function_app as f
        files = {**self.files(29), **self.files(30), "secret/log.jsonl": b"private", "other.com/x/_indexes/log.jsonl": b"private"}
        for day in (29, 30):
            files[f"dev.azure.com/o/202611{day}T020000Z/_indexes/log.jsonl"] = b'{"level":"INFO","message":"day %d"}\n' % day
        self.store(files)

        def ask(host, org, stamp, **params):
            req = func.HttpRequest("GET", "/", params=params, body=b"", route_params={"host": host, "org": org, "stamp": stamp})
            with patch.dict(os.environ, {"AZURE_FUNCTIONS_ENVIRONMENT": "Development"}, clear=True):
                return f.get_log.build().get_user_function()(req)
        good = "20261130T020000Z"
        for params in ({}, {"download": "1"}):
            for day in (29, 30):  # each backup gives its own log only
                body = ask("dev.azure.com", "o", f"202611{day}T020000Z", **params).get_body()
                self.assertIn(b"day %d" % day, body)
                self.assertEqual(body.count(b"day "), 1)
            for bad in (("..", "o", good), (".", "o", good), ("", "o", good), ("dev.azure.com", "o/..", good),
                        ("dev.azure.com", "..%2fo", good), ("dev.azure.com", "o\\x", good), ("dev.azure.com", "o\n", good),
                        ("dev.azure.com", "o", good + "\n"), ("dev.azure.com", "o", "../" + good), ("dev.azure.com", "o", "\uff12" + good[1:]),
                        ("dev.azure.com", "missing", good), ("secret", "log.jsonl", ""), ("other.com", "x", good)):
                with self.subTest(bad):
                    res = ask(*bad, **params)
                    self.assertEqual(res.status_code, 404)
                    self.assertNotIn(b"private", res.get_body())
                    self.assertNotIn("Content-Disposition", res.headers)
        self.assertEqual(f.ascii_name('a"\r\nX: \u00e9'), "a___X___")

    def test_damaged_summary_does_not_hide_other_runs(self):
        files = {**self.files(29), **self.files(30)}
        files["dev.azure.com/o/20261130T020000Z/_indexes/manifest.json"] = b"{"
        self.store(files)
        rows = self.get("list_backups")[1]["rows"]
        self.assertEqual([r["health"]["status"] for r in rows], ["failed", "healthy"])

    def test_test_alert_needs_our_header(self):
        self.assertEqual(self.get("test_alert", method="POST")[0], 403)
        self.assertEqual(self.get("test_alert", method="POST", headers={"X-Requested-With": "ado-backup-dashboard"})[0], 400)

    def test_timer_alerts_when_storage_is_unreadable(self):
        import api.function_app as f
        seen = []
        with patch.object(f, "list_runs", side_effect=RuntimeError), self.assertLogs(level="ERROR"), \
                patch.object(f.alerts, "run", lambda rows, *a: seen.extend(rows)):
            f.check_backups.build().get_user_function()(None)
        self.assertEqual([r["status"] for r in seen], ["failed"])


if __name__ == "__main__":
    unittest.main()
