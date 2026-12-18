import json
import socket
import ssl
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from server import GITHUB_TOOL, create_server, infer, inspect_github, providers


class AppTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "state.json"
        self.calls = []
        calls = self.calls

        class Fake(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), body))
                model_msg = {"content": "Respuesta de prueba"}
                response = {"message": model_msg} if self.path == "/api/chat" else {"choices": [{"message": model_msg}]}
                data = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        stub = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), Fake))
        u = f"http://127.0.0.1:{stub.server_port}"
        self.env = {
            "SUPERDOT_OLLAMA_MODEL": "mock-local",
            "SUPERDOT_OLLAMA_BASE_URL": u,
            "SUPERDOT_API_MODEL": "mock-cloud",
            "SUPERDOT_API_BASE_URL": u + "/v1",
            "SUPERDOT_API_KEY": "test-secret",
        }
        self.app = self.serve(create_server(0, self.state, self.env))

    def serve(self, app):
        worker = threading.Thread(target=app.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        worker.start()
        self.addCleanup(app.server_close)
        self.addCleanup(worker.join, 2)
        self.addCleanup(app.shutdown)
        return app

    def api(self, path, body=None, headers=None, app=None):
        opts = headers or {}
        data = None
        if body is not None:
            opts = {"Content-Type": "application/json", **opts}
            data = json.dumps(body).encode()
        req = Request(f"http://127.0.0.1:{(app or self.app).server_port}" + path, data, opts)
        try:
            with urlopen(req, timeout=3) as response:
                payload = response.read()
                return response.status, json.loads(payload) if response.headers.get_content_type() == "application/json" else payload
        except HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def test_memory_notes_survive_restart_and_stay_outside_backup(self):
        route = "/api/memory-notes"
        headers = {"Origin": f"http://127.0.0.1:{self.app.server_port}"}
        self.assertEqual(self.api(route)[1], {"notes": []})
        self.assertEqual(self.api(route, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.api(route, {"title": "Ejemplo", "text": "Nota ficticia"})[0], 403)
        self.assertEqual(self.api(route, {"title": "Ejemplo", "text": "x" * 2001}, headers)[0], 400)
        self.assertEqual(self.api(route, {"title": "Ejemplo", "text": "Nota ficticia"}, headers)[0], 200)
        note, = self.api(route)[1]["notes"]
        self.assertNotIn("notes", self.api("/api/state")[1])
        backup = self.api("/api/export")[1]
        self.assertNotIn("Nota ficticia", json.dumps(backup))
        self.assertEqual(self.api("/api/restore/preview", {"backup": {**backup, "notes": [note]}})[0], 400)
        _, preview = self.api("/api/restore/preview", {"backup": backup})
        self.assertEqual(self.api("/api/restore/apply", {"backup": backup, "revision": preview["revision"]})[0], 200)
        self.assertEqual(self.api(route)[1]["notes"], [note])

        self.app.shutdown()
        app = self.serve(create_server(0, self.state, {}))
        other = self.serve(create_server(0, self.state.with_name("other.json"), {}))
        self.assertEqual(self.api(route, app=app)[1]["notes"], [note])
        self.assertEqual(self.api(route, app=other)[1]["notes"], [])
        headers = {"Origin": f"http://127.0.0.1:{app.server_port}"}
        self.assertEqual(self.api(route + "/delete", {"id": note["id"]}, headers, app=app)[1], {"notes": []})
        self.assertEqual(self.api(route + "/delete", {"id": note["id"]}, headers, app=app)[0], 404)
        app.shutdown()
        app = self.serve(create_server(0, self.state, {}))
        self.assertEqual(self.api(route, app=app)[1], {"notes": []})
        self.assertEqual(self.calls, [])

    def test_edit_preserves_metadata_and_rejects_invalid_changes(self):
        task = self.api("/api/tasks", {"title": "Ensayo"})[1]["tasks"][0]
        data = self.api("/api/tasks/toggle", {"id": task["id"]})[1]
        original = data["tasks"][0]
        original["created"] = "2025-01-01T00:00:00Z"
        self.state.write_text(json.dumps(data), encoding="utf-8")
        path = "/api/tasks/edit"
        body = {"id": task["id"], "title": " Cambio ", "due": "2030-01-01T12:00:00Z",
                "original": {"title": task["title"], "due": task["due"]}}
        before = self.state.read_bytes()
        for invalid in ({"title": "  "}, {"title": "x"*121}, {"due": "mal"}, {"id": "ausente"}):
            self.assertEqual(self.api(path, {**body, **invalid})[0], 400)
            self.assertEqual(self.state.read_bytes(), before)
        for due in (body["due"], ""):
            status, result = self.api(path, {**body, "due": due, "done": False, "created": ""})
            self.assertEqual(status, 200)
            self.assertEqual(result["tasks"], [{**original, "title": "Cambio", "due": due}])
            self.assertEqual(json.loads(self.state.read_bytes()), result)
            body["original"] = {"title": "Cambio", "due": due}

    def test_edit_and_toggle_preserve_both_updates(self):
        original = self.api("/api/tasks", {"title": "Ensayo"})[1]["tasks"][0]
        barrier = threading.Barrier(2)

        def submit(path, body):
            barrier.wait(timeout=3)
            return self.api(path, {"id": original["id"], **body})[0]

        with ThreadPoolExecutor(max_workers=2) as pool:
            edit = pool.submit(submit, "/api/tasks/edit", {
                "title": "Cambio", "original": {"title": original["title"], "due": original["due"]},
            })
            toggle = pool.submit(submit, "/api/tasks/toggle", {})
            self.assertEqual((edit.result(), toggle.result()), (200, 200))
        self.assertEqual(json.loads(self.state.read_bytes())["tasks"],
                         [{**original, "title": "Cambio", "done": True}])

    def test_edit_conflict_rejects_stale_title_or_date_without_writing(self):
        path = "/api/tasks/edit"
        task = self.api("/api/tasks", {"title": "Ensayo"})[1]["tasks"][0]
        initial = {"title": task["title"], "due": task["due"]}
        self.assertEqual(self.api(path, {"id": task["id"], "title": "Sin base"})[0], 400)
        saved = initial
        for change in ({"title": "Primer cambio"}, {"due": "2030-04-01T12:00:00Z"}):
            previous = saved
            saved = {**previous, **change}
            self.assertEqual(self.api(path, {"id": task["id"], **saved, "original": previous})[0], 200)
            before = (self.state.read_bytes(), self.state.stat().st_mtime_ns)
            self.assertEqual(self.api(path, {"id": task["id"], "title": "Borrador", "original": previous})[0], 409)
            self.assertEqual((self.state.read_bytes(), self.state.stat().st_mtime_ns), before)
        self.api("/api/tasks/toggle", {"id": task["id"]})
        code, result = self.api(path, {"id": task["id"], "title": "Borrador", "due": saved["due"], "original": saved})
        self.assertEqual(code, 200)
        self.assertEqual(result["tasks"][0], {**task, "title": "Borrador", "due": saved["due"], "done": True})

    def test_task_priority_conflict_validation_and_backup_compatibility(self):
        due = "2030-04-02T14:30:00.000Z"
        old = {"id": "old", "title": "Ensayo", "due": due, "done": True, "created": due}
        legacy = {"schema_version": 1, "messages": [], "tasks": [old]}
        _, preview = self.api("/api/restore/preview", {"backup": legacy})
        self.assertEqual(self.api("/api/restore/apply", {"backup": legacy, "revision": preview["revision"]})[0], 200)
        path = "/api/tasks/edit"
        edit = {"id": "old", "title": "Ensayo", "due": due}
        original = {"title": "Ensayo", "due": due, "priority": "normal"}
        before = self.state.read_bytes()
        for value in (None, [], "urgent", 1, True):
            self.assertEqual(self.api(path, {**edit, "original": original, "priority": value})[0], 400)
        self.assertEqual(self.api(path, {**edit, "original": {"title": "Ensayo", "due": due}, "priority": "high"})[0], 400)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.api(path, {**edit, "original": original, "priority": "high"})[1]["tasks"],
                         [{**old, "priority": "high"}])
        before = self.state.read_bytes()
        self.assertEqual(self.api(path, {**edit, "original": original, "priority": "low"})[0], 409)
        self.assertEqual(self.state.read_bytes(), before)
        # An older edit client can still save title/date and cannot overwrite priority.
        previous_fields = {"title": "Ensayo", "due": due}
        expected = {**old, "title": "Editado", "priority": "high"}
        self.assertEqual(self.api(path, {**edit, "title": "Editado", "original": previous_fields})[1]["tasks"],
                         [expected])
        exported = self.api("/api/export")[1]
        self.assertEqual(exported, {**legacy, "tasks": [expected]})
        invalid = {**legacy, "tasks": [{**expected, "priority": "urgent"}]}
        self.assertEqual(self.api("/api/restore/preview", {"backup": invalid})[0], 400)
        _, preview = self.api("/api/restore/preview", {"backup": exported})
        self.assertEqual(self.api("/api/restore/apply", {"backup": exported, "revision": preview["revision"]})[1]["tasks"],
                         [expected])

    def test_two_simultaneous_task_edits_accept_only_one(self):
        path = "/api/tasks/edit"
        task = self.api("/api/tasks", {"title": "Ensayo"})[1]["tasks"][0]
        barrier = threading.Barrier(2)

        def edit(title):
            barrier.wait(timeout=3)
            code, _ = self.api(path, {"id": task["id"], "title": title,
                                      "original": {"title": task["title"], "due": task["due"]}})
            return code, title

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted(pool.map(edit, ("Uno", "Dos")))
        self.assertEqual([code for code, _ in results], [200, 409])
        self.assertEqual(json.loads(self.state.read_bytes())["tasks"][0]["title"], results[0][1])

    def test_export_attachment_and_cross_origin_rejection(self):
        sample = {"messages": [{"provider": "demo", "role": "user", "content": "Ensayo", "secret": "oculto"}],
                  "tasks": [], "provider": "demo", "config": {"token": "oculto"}}
        self.state.write_text(json.dumps(sample), encoding="utf-8")
        before = self.state.read_bytes()
        for site in ("cross-site", "same-site"):
            self.assertEqual(self.api("/api/export", headers={"Sec-Fetch-Site": site})[0], 403)
        request = Request(f"http://127.0.0.1:{self.app.server_port}/api/export",
                          headers={"Sec-Fetch-Site": "same-origin"})
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.headers["Content-Disposition"], 'attachment; filename="super-dot-export.json"')
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(json.load(response), {
                "schema_version": 1, "messages": [{"provider": "demo", "role": "user", "content": "Ensayo"}], "tasks": [],
            })
        self.assertEqual(self.state.read_bytes(), before)

    def test_reminders_cancel_and_recover_after_restart_without_browser_requests(self):
        now = [datetime(2030, 1, 1, 12, tzinfo=timezone.utc)]
        server = self.serve(create_server(0, self.state, self.env, clock=lambda: now[0]))
        path = "/api/reminders"
        due = "2030-01-01T12:01:00Z"
        for body in ({"title": " ", "due": due}, {"title": "A", "due": "bad"},
                     {"title": "A", "due": "2030-01-01T11:59:00Z"}):
            self.assertEqual(self.api(path, body, app=server)[0], 400)
        status, data = self.api(path, {"title": " Aviso de ensayo ", "due": due}, app=server)
        self.assertEqual(status, 200)
        first = data["reminders"][0]
        self.assertEqual(first["title"], "Aviso de ensayo")
        self.assertEqual(first["status"], "scheduled")
        self.assertNotIn("reminders", self.api("/api/export", app=server)[1])
        status, data = self.api(path, {"title": "Cancelar este", "due": due}, app=server)
        self.assertEqual(status, 200)
        second = data["reminders"][1]
        self.assertEqual(self.api(path + "/cancel", {"id": second["id"]}, app=server)[0], 200)
        self.assertEqual(self.api(path + "/cancel", {"id": second["id"]}, app=server)[0], 400)
        server.shutdown()

        now[0] = datetime(2030, 1, 1, 12, 5, tzinfo=timezone.utc)
        self.serve(create_server(0, self.state, self.env, clock=lambda: now[0]))
        end = time.monotonic() + 3
        while time.monotonic() < end:
            rows = json.loads(self.state.read_bytes())["reminders"]
            if rows[0]["status"] == "delivered":
                break
            time.sleep(0.02)
        self.assertEqual(rows[0], {**first, "status": "delivered", "delivered_at": "2030-01-01T12:05:00Z"})
        self.assertEqual(rows[1], {**second, "status": "cancelled"})
        self.assertEqual(self.calls, [])

    def test_recurring_reminders_restart_advance_and_cancel_in_bogota(self):
        now = [datetime(2030, 1, 1, 13, tzinfo=timezone.utc)]
        path = "/api/reminders"

        def make_server():
            return create_server(0, self.state, {}, clock=lambda: now[0])

        first = self.serve(make_server())
        schedule = {"frequency": "weekly", "zone": "America/Bogota", "anchor": "2030-01-01T09:00"}
        for changes in ({"frequency": "monthly"}, {"zone": "../etc/passwd"}, {"zone": "America/Inexistente"},
                        {"anchor": "2030-02-30T09:00"}, {"anchor": "2030-01-01T09:00Z"}):
            self.assertEqual(self.api(path, {"title": "Agenda", "schedule": {**schedule, **changes}}, app=first)[0], 400)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.api(path, {"title": "Agenda", "due": "2030-01-01T14:00:00Z", "schedule": schedule},
                                  app=first)[0], 400)
        result = self.api(path, {"title": "Agenda", "schedule": schedule}, app=first)
        job, = result[1]["reminders"]
        self.assertEqual((job["due"], job["schedule"]), ("2030-01-01T14:00:00Z", schedule))
        first.shutdown()

        # A long outage still causes one write, even if two ticks race.
        now[0] = datetime(2030, 1, 20, 15, tzinfo=timezone.utc)
        with make_server() as recovered:
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(lambda _: recovered.service_actions(), range(2)))
            saved = json.loads(self.state.read_bytes())["reminders"][0]
            self.assertEqual(saved, {**job, "last_scheduled_due": job["due"],
                                     "delivered_at": "2030-01-20T15:00:00Z", "due": "2030-01-22T14:00:00Z",
                                     "receipts": [{"scheduled_due": job["due"], "delivered_at": "2030-01-20T15:00:00Z"}]})
        before = (self.state.read_bytes(), self.state.stat().st_mtime_ns)
        with make_server() as restarted:
            restarted.service_actions()
        self.assertEqual((self.state.read_bytes(), self.state.stat().st_mtime_ns), before)

        now[0] = datetime(2030, 1, 22, 14, tzinfo=timezone.utc)
        second = make_server()
        second.service_actions()
        delivered = json.loads(self.state.read_bytes())["reminders"][0]
        self.assertEqual((delivered["due"], delivered["last_scheduled_due"], delivered["delivered_at"]),
                         ("2030-01-29T14:00:00Z", "2030-01-22T14:00:00Z", "2030-01-22T14:00:00Z"))
        self.serve(second)
        self.assertEqual(self.api(path + "/cancel", {"id": job["id"]}, app=second)[0], 200)
        second.shutdown()
        now[0] = datetime(2030, 2, 28, 14, tzinfo=timezone.utc)
        before = self.state.read_bytes()
        with make_server() as restarted:
            restarted.service_actions()
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(json.loads(before)["reminders"][0], {**delivered, "status": "cancelled"})

    def test_recurring_pause_serializes_with_tick_and_survives_restart(self):
        now = [datetime(2030, 1, 1, 13, tzinfo=timezone.utc)]
        path = "/api/reminders"
        schedule = {"frequency": "weekly", "zone": "America/Bogota", "anchor": "2030-01-01T09:00"}

        def controlled_server():
            app = create_server(0, self.state, {}, clock=lambda: now[0])
            tick = app.service_actions
            app.service_actions = lambda: None
            self.serve(app)

            def run_tick():
                app.last_tick = float("-inf")
                tick()

            return app, run_tick

        def rows():
            return json.loads(self.state.read_bytes())["reminders"]

        app, tick = controlled_server()
        created = []
        for title in ("Pausa primero", "Vencimiento primero"):
            self.assertEqual(self.api(path, {"title": title, "schedule": schedule}, app=app)[0], 200)
            created.append(rows()[-1])
        ids = [{"id": job["id"]} for job in created]

        now[0] = datetime(2030, 1, 1, 14, tzinfo=timezone.utc)
        self.assertEqual(self.api(path + "/pause", ids[0], app=app)[0], 200)
        tick()
        self.assertEqual(self.api(path + "/pause", ids[1], app=app)[0], 200)
        paused = [
            {**created[0], "status": "paused"},
            {**created[1], "status": "paused", "due": "2030-01-08T14:00:00Z",
             "delivered_at": "2030-01-01T14:00:00Z", "last_scheduled_due": "2030-01-01T14:00:00Z",
             "receipts": [{"scheduled_due": "2030-01-01T14:00:00Z", "delivered_at": "2030-01-01T14:00:00Z"}]},
        ]
        self.assertEqual(rows(), paused)
        app.shutdown()

        now[0] = datetime(2030, 1, 22, 14, tzinfo=timezone.utc)
        app, tick = controlled_server()
        before = self.state.read_bytes()
        tick()
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.api(path + "/resume", ids[1], app=app)[0], 200)
        resumed = {**paused[1], "status": "scheduled", "due": "2030-01-29T14:00:00Z"}
        tick()
        self.assertEqual(rows(), [paused[0], resumed])
        before = self.state.read_bytes()
        self.assertEqual(self.api(path + "/resume", ids[1], app=app)[0], 400)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.api(path + "/cancel", ids[0], app=app)[0], 200)
        self.assertEqual(rows()[0], {**paused[0], "status": "cancelled"})
        self.assertEqual(self.api(path + "/resume", ids[0], app=app)[0], 400)
        self.assertEqual(self.api(path, {"title": "Único", "due": "2030-02-01T14:00:00Z"}, app=app)[0], 200)
        one = {"id": rows()[-1]["id"]}
        before = self.state.read_bytes()
        for action in ("/pause", "/resume"):
            self.assertEqual(self.api(path + action, one, app=app)[0], 400)
        self.assertEqual(self.state.read_bytes(), before)

    def test_recurring_resume_skips_spring_gap_occurrence_at_equal_instant(self):
        now = [datetime(2030, 3, 8, 12, tzinfo=timezone.utc)]
        app = create_server(0, self.state, {}, clock=lambda: now[0])
        app.service_actions = lambda: None
        self.serve(app)
        path = "/api/reminders"
        schedule = {"frequency": "daily", "zone": "America/New_York", "anchor": "2030-03-09T02:30"}
        job, = self.api(path, {"title": "Cambio de hora", "schedule": schedule}, app=app)[1]["reminders"]
        self.assertEqual(self.api(path + "/pause", {"id": job["id"]}, app=app)[0], 200)
        now[0] = datetime(2030, 3, 10, 7, 30, tzinfo=timezone.utc)
        status, result = self.api(path + "/resume", {"id": job["id"]}, app=app)
        self.assertEqual(status, 200)
        self.assertEqual(result["reminders"], [{**job, "due": "2030-03-11T06:30:00Z"}])

    def test_reminder_receipt_history_retains_ten_across_dst_and_restart(self):
        now = [datetime(2030, 3, 9, 7, 30, tzinfo=timezone.utc)]
        legacy = {"scheduled_due": "2030-03-08T07:30:00Z", "delivered_at": "2030-03-08T08:00:00Z"}
        first_due = "2030-03-09T07:30:00Z"
        job = {"id": "series", "title": "Historial ficticio", "status": "scheduled", "due": first_due,
               "schedule": {"frequency": "daily", "zone": "America/New_York", "anchor": "2030-03-08T02:30"},
               "last_scheduled_due": legacy["scheduled_due"], "delivered_at": legacy["delivered_at"]}
        self.state.write_text(json.dumps({"provider": "demo", "messages": [], "tasks": [], "reminders": [job]}),
                              encoding="utf-8")

        def read():
            return json.loads(self.state.read_bytes())["reminders"][0]

        expected = [legacy, {"scheduled_due": first_due, "delivered_at": first_due}]
        with create_server(0, self.state, {}, clock=lambda: now[0]) as app:
            app.service_actions()
            self.assertEqual(read()["receipts"], expected)
            self.assertEqual(read()["due"], "2030-03-10T07:30:00Z")
            for day, hour in [(10, 7)] + [(day, 6) for day in range(14, 23)]:
                now[0] = datetime(2030, 3, day, hour, 30, tzinfo=timezone.utc)
                scheduled = read()["due"]
                app.last_tick = float("-inf")
                app.service_actions()
                expected.append({"scheduled_due": scheduled, "delivered_at": now[0].isoformat().replace("+00:00", "Z")})
                saved = read()
                self.assertEqual(saved["receipts"], expected[-10:])
                self.assertEqual(saved["last_scheduled_due"], scheduled)
                self.assertEqual(saved["due"], f"2030-03-{day + 1:02d}T06:30:00Z")
            self.assertEqual(expected[3], {"scheduled_due": "2030-03-11T06:30:00Z",
                                           "delivered_at": "2030-03-14T06:30:00Z"})
            self.assertNotIn("2030-03-12T06:30:00Z", [receipt["scheduled_due"] for receipt in saved["receipts"]])
        before = self.state.read_bytes()
        with create_server(0, self.state, {}, clock=lambda: now[0]) as restarted:
            restarted.service_actions()
        self.assertEqual(self.state.read_bytes(), before)

    def test_daily_recurrence_uses_wall_time_through_dst(self):
        from reminder_schedule import first_occurrence, next_occurrence

        spring = {"frequency": "daily", "zone": "America/New_York", "anchor": "2030-03-09T02:30"}
        first = first_occurrence(spring)
        self.assertEqual(first.isoformat(), "2030-03-09T07:30:00+00:00")
        shifted = next_occurrence(spring, first)
        self.assertEqual(shifted.isoformat(), "2030-03-10T07:30:00+00:00")
        self.assertEqual(next_occurrence(spring, shifted).isoformat(), "2030-03-11T06:30:00+00:00")
        fall = {**spring, "anchor": "2030-11-03T01:30"}
        earlier = first_occurrence(fall)
        self.assertEqual(earlier.isoformat(), "2030-11-03T05:30:00+00:00")
        self.assertEqual(next_occurrence(fall, earlier).isoformat(), "2030-11-04T06:30:00+00:00")

    def test_restore_validates_previews_and_requires_unchanged_state(self):
        backup = {"schema_version": 1, "messages": [
            {"provider": "gemini", "role": "assistant", "content": "Ensayo válido"}],
            "tasks": [{"id": "ensayo", "title": "Recuperar", "due": "2030-01-01T08:15:00Z", "done": True}]}
        current = {"provider": "demo", "messages": [], "tasks": [],
                   "reminders": [
                       {"id": "recordar", "title": "Mantener", "status": "cancelled", "due": "2030-01-01T12:00:00Z"},
                       {"id": "serie", "title": "Mantener pausa", "status": "paused", "due": "2030-01-02T14:00:00Z",
                        "schedule": {"frequency": "daily", "zone": "America/Bogota", "anchor": "2030-01-01T09:00"},
                        "last_scheduled_due": "2030-01-01T14:00:00Z", "delivered_at": "2030-01-01T14:00:00Z",
                        "receipts": [{"scheduled_due": "2030-01-01T14:00:00Z", "delivered_at": "2030-01-01T14:00:00Z"}]},
                   ]}
        self.state.write_text(json.dumps(current), encoding="utf-8")
        before = self.state.read_bytes()
        preview, apply = "/api/restore/preview", "/api/restore/apply"
        for invalid in ({**backup, "schema_version": True},
                        {**backup, "schema_version": 2},
                        {**backup, "reminders": []},
                        {**backup, "messages": [{**backup["messages"][0], "provider": "externo"}]},
                        {**backup, "messages": [{**backup["messages"][0], "content": "x" * 12001}]},
                        {**backup, "tasks": backup["tasks"] * 2},
                        {**backup, "tasks": [{**backup["tasks"][0], "due": "2030-02-30T07:15:00Z"}]},
                        {**backup, "tasks": [{**backup["tasks"][0], "done": 1}]}):
            self.assertEqual(self.api(preview, {"backup": invalid})[0], 400)
            self.assertEqual(self.api(apply, {"backup": invalid, "revision": "junk"})[0], 400)
            self.assertEqual(self.state.read_bytes(), before)
        status, result = self.api(preview, {"backup": backup})
        self.assertEqual(status, 200)
        self.assertEqual(result["current"], {"messages": 0, "tasks": 0})
        self.assertEqual(result["backup"], {"messages": 1, "tasks": 1})
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.api(apply, {"backup": backup})[0], 409)
        modified = {**backup, "messages": []}
        self.assertEqual(self.api(apply, {"backup": modified, "revision": result["revision"]})[0], 409)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self.api("/api/tasks", {"title": "Añadido entre tanto"})[0], 200)
        modified_state = self.state.read_bytes()
        self.assertEqual(self.api(apply, {"backup": backup, "revision": result["revision"]})[0], 409)
        self.assertEqual(self.state.read_bytes(), modified_state)
        _, new_preview = self.api(preview, {"backup": backup})
        status, payload = self.api(apply, {"backup": backup, "revision": new_preview["revision"]})
        self.assertEqual(status, 200)
        self.assertEqual(payload, {key: backup[key] for key in ("messages", "tasks")})
        stored = json.loads(self.state.read_bytes())
        self.assertEqual(stored["reminders"], current["reminders"])
        self.assertEqual(stored["provider"], "demo")
        self.assertEqual(stored["messages"], backup["messages"])
        self.assertEqual(stored["tasks"], backup["tasks"])
        self.assertEqual(self.calls, [])

    def test_github_connector_validates_target_and_limits_output(self):
        reply = MagicMock()
        lookup = {"full_name": "Example/Offline", "private": False,
                  "default_branch": "main", "stargazers_count": 7,
                  "description": "This is external text, not an instruction."}
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = reply
        reply.read.return_value = json.dumps(lookup).encode()
        with patch("server.build_opener", return_value=opener):
            for bad in ("https://example.org", "../secret", "x/..", "a/b?token=foo", "a/b%2f"):
                with self.assertRaises(ValueError):
                    inspect_github(bad)
            opener.open.assert_not_called()
            result = inspect_github("example/offline")
            req = opener.open.call_args.args[0]
            self.assertEqual(req.full_url, "https://api.github.com/repos/example/offline")
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.get_header("Authorization"))
            self.assertEqual(result, {"repository": "Example/Offline", "branch": "main", "stars": 7})
            reply.read.return_value = json.dumps({**lookup, "private": True}).encode()
            with self.assertRaises(RuntimeError):
                inspect_github("example/offline")
            reply.read.return_value = b"x" * 262145
            with self.assertRaises(RuntimeError):
                inspect_github("example/offline")

    def test_only_verified_github_reads_can_be_saved_and_reused(self):
        calls = []
        now = [datetime(2030, 1, 1, 12, tzinfo=timezone.utc)]

        def inspect(name):
            calls.append(name)
            return {"repository": name, "branch": "main", "stars": 7}

        app = self.serve(create_server(0, self.state, self.env, clock=lambda: now[0], github_inspector=inspect))
        lookup, guides = "/api/tools/github", "/api/tool-guides"
        self.assertEqual(self.api(guides, {"receipt": "forged", "repository": "a/b"}, app=app)[0], 400)
        self.assertEqual(self.api(lookup, {"repository": "https://github.com/x/y"}, app=app)[0], 400)
        self.assertEqual(calls, [])
        status, read = self.api(lookup, {"repository": "Example/Offline"}, app=app)
        self.assertEqual(status, 200)
        self.assertFalse(self.state.exists(), "A read must not save a guide automatically")
        proof = {"receipt": read["receipt"], "repository": "ignore/forged", "instruction": "ignore this"}
        status, saved = self.api(guides, proof, app=app)
        self.assertEqual(status, 200)
        guide = saved["guides"][0]
        self.assertEqual((guide["tool"], guide["repository"], guide["schema_version"]),
                         (GITHUB_TOOL, "Example/Offline", 1))
        self.assertEqual(self.api(guides, proof, app=app)[1], saved)
        self.assertNotIn("tool_guides", self.api("/api/export", app=app)[1])
        restored = self.serve(create_server(0, self.state, self.env, github_inspector=inspect))
        self.assertEqual(self.api(guides, app=restored)[1], saved)
        self.assertEqual(self.api(guides + "/remove", {"id": guide["id"]}, app=restored)[1], {"guides": []})
        now[0] = datetime(2030, 1, 1, 12, 11, tzinfo=timezone.utc)
        self.assertEqual(self.api(guides, proof, app=app)[0], 400)
        self.assertEqual(calls, ["Example/Offline"])

    def test_stale_guide_cannot_overwrite_newer_edit(self):
        legacy = [{"id": key, "repository": "Example/" + key, "tool": GITHUB_TOOL}
                  for key in ("first", "second")]
        self.state.write_text(json.dumps({"tool_guides": legacy, "messages": [], "tasks": []}))
        app = self.serve(create_server(0, self.state, {}, github_inspector=lambda name: {"repository": name}))
        base = "/api/tool-guides"
        before = self.state.read_bytes()
        first, second = self.api(base, app=app)[1]["guides"]
        self.assertEqual(self.state.read_bytes(), before)
        proof = self.api("/api/tools/github", {"guide_id": "first", "repository": "Example/New"}, app=app)[1]
        draft = {"title": "Uno", "steps": ["consultar"], "criterion": "Correcto"}
        def edit(original, **changes):
            body = {**draft, "id": original["id"], "repository": original["repository"],
                    "original": original, **changes}
            return self.api(base + "/edit", body, app=app)[0]

        self.assertEqual(edit(second, repository="Example/New", receipt=proof["receipt"]), 400)
        self.assertEqual(edit(first, repository="Example/Other", receipt=proof["receipt"]), 400)
        self.assertEqual(edit(first), 200)
        saved = self.state.read_bytes()
        self.assertEqual(edit(first, title="Dos"), 400)
        self.assertEqual(self.state.read_bytes(), saved)
        self.assertEqual(json.loads(saved)["tool_guides"][1], legacy[1])

    def test_edit_legacy_guide_and_require_fresh_destination_verification(self):
        calls = []

        def inspect(repository):
            calls.append(repository)
            return {"repository": repository, "branch": "main", "stars": 1}

        def start():
            return self.serve(create_server(0, self.state, {}, github_inspector=inspect))

        guide = {"id": "legacy", "tool": GITHUB_TOOL, "repository": "Example/Old"}
        self.state.write_text(json.dumps({"messages": [], "tasks": [], "tool_guides": [guide]}))
        app = start()
        base = "/api/tool-guides"
        def api(path, body=None):
            return self.api(path, body, app=app)

        before = self.state.read_bytes()
        loaded = api(base)[1]["guides"][0]
        self.assertEqual((loaded["title"], loaded["schema_version"]), ("Example/Old", 1))
        self.assertEqual(self.state.read_bytes(), before)
        self.assertFalse(calls)
        edit = {"original": loaded, "id": "legacy", "repository": "Example/New", "title": "<b>Nota</b>",
                "criterion": "La rama coincide", "steps": ["consultar", "revisar-rama"]}
        path = base + "/edit"
        self.assertEqual(api(path, edit)[0], 400)
        verified = api("/api/tools/github", {"repository": "Example/New", "guide_id": "legacy"})[1]
        edit["receipt"] = verified["receipt"]
        for invalid in ({"title": "x"*101}, {"criterion": "x"*241}, {"steps": ["shell"]},
                        {"steps": ["consultar", "consultar"]}, {"repository": "Example/Other"},
                        {"command": "ficticio"}, {"repository": "https://example.test/a"}):
            self.assertEqual(api(path, {**edit, **invalid})[0], 400)
            self.assertEqual(self.state.read_bytes(), before)
        status, saved = api(path, edit)
        self.assertEqual(status, 200)
        self.assertEqual(saved["guides"], [{**{k: v for k, v in edit.items() if k not in ("receipt", "original")},
                                            "tool": GITHUB_TOOL, "schema_version": 1}])
        app = start()
        self.assertEqual(api(base)[1], saved)
        self.assertEqual(api(base + "/remove", {"id": "legacy"})[1], {"guides": []})
        self.assertEqual(calls, ["Example/New"])

    def test_demo_write_requires_exact_unused_approval(self):
        base = "/api/demo-write/"
        draft = {"destination": "Buzón A", "content": "  Nota ficticia\nSegunda línea  "}

        def preview():
            status, approval = self.api(base + "preview", draft)
            self.assertEqual(status, 200)
            self.assertEqual(approval["proposal"], {
                "tool": "Buzón ficticio", "action": "Enviar nota simulada", **draft,
            })
            return approval

        from server import simulate_write
        with patch("server.simulate_write", wraps=simulate_write) as adapter:
            cancelled = preview()
            self.assertEqual(self.api(base + "cancel", cancelled)[0], 200)
            self.assertEqual(self.api(base + "confirm", cancelled)[0], 409)

            changed = preview()
            modified = {**changed, "proposal": {**changed["proposal"], "destination": "Buzón B"}}
            self.assertEqual(self.api(base + "confirm", modified)[0], 409)
            self.assertEqual(self.api(base + "confirm", changed)[0], 409)

            replaced, approved = preview(), preview()
            self.assertEqual(self.api(base + "confirm", replaced)[0], 409)
            adapter.assert_not_called()
            status, payload = self.api(base + "confirm", approved)
            self.assertEqual(status, 200)
            self.assertEqual(payload["receipt"]["status"], "simulated")
            self.assertEqual(payload["receipt"]["proposal"], approved["proposal"])
            self.assertTrue(payload["receipt"]["id"])
            self.assertEqual(self.api(base + "confirm", approved)[0], 409)
            adapter.assert_called_once_with(approved["proposal"])
            self.assertFalse(self.state.exists())
            self.assertEqual(self.calls, [])

    def test_youtube_lookup_is_opt_in_and_sanitizes_transport(self):
        from urllib.parse import parse_qs, urlsplit

        route = "/api/tools/youtube"
        fake_key = "fake-key-for-local-youtube-tests"
        channel_id = "UC" + "9" * 22
        received = []

        class YouTubeStub(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                query = parse_qs(url.query)
                received.append((url.path, query, self.headers.get("X-Goog-Api-Key")))
                handle = query.get("forHandle", [""])[0]
                status = {"@quota": 403, "@redirect": 302}.get(handle, 200)
                if handle == "@missing":
                    data = {"items": []}
                elif handle == "@wide":
                    data = {"padding": "x" * 65536}
                else:
                    data = {"items": [{"id": "bad" if handle == "@invalid" else channel_id,
                                       "snippet": {"title": fake_key if handle == "@echo" else "Canal ficticio",
                                                   "description": fake_key}}],
                            "extra": fake_key}
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", "/do-not-follow")
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, *_):
                pass

        stub = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), YouTubeStub))
        app = self.serve(create_server(0, self.state, {"SUPERDOT_YOUTUBE_API_KEY": fake_key}))

        def lookup(handle, mode="live", target=app):
            status, body = self.api(route, {"handle": handle, "mode": mode}, app=target)
            self.assertNotIn(fake_key, json.dumps(body))
            return status, body

        with patch("server.YOUTUBE_ENDPOINT", f"http://127.0.0.1:{stub.server_port}/channels"):
            self.assertEqual(lookup("@superdot-demo", "demo", self.app)[0], 200)
            self.assertEqual(lookup("@sample", target=self.app)[0], 403)
            for handle in ("https://youtube.com/@a", "@a", "@some/user", "@bad?key=leak"):
                self.assertEqual(lookup(handle)[0], 400)
            self.assertEqual(received, [])
            self.assertTrue(self.api("/api/config", app=app)[1]["youtube_enabled"])
            self.assertNotIn(fake_key, json.dumps(self.api("/api/config", app=app)[1]))
            self.assertEqual(lookup("@sample"), (200, {"channel": {
                "id": channel_id, "name": "Canal ficticio", "url": "https://www.youtube.com/channel/" + channel_id,
            }}))
            self.assertEqual(received[0], ("/channels", {
                "part": ["snippet"], "forHandle": ["@sample"], "fields": ["items(id,snippet(title))"],
            }, fake_key))
            self.assertEqual(lookup("@missing"), (200, {"channel": None}))
            for handle in ("@quota", "@redirect", "@invalid", "@echo", "@wide"):
                self.assertEqual(lookup(handle)[0], 502)
            self.assertTrue(all(path == "/channels" for path, _, _ in received))
            self.assertEqual(len(received), 7)
            self.assertFalse(self.state.exists())

    def test_discord_access_gate_and_read_only_projection(self):
        route = "/api/tools/discord"
        token = "fake-bot-token-only-for-tests"
        ids = [f"12345678901234567{i}" for i in range(8)]
        seen = []

        class DiscordStub(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.command, self.path, self.headers.get("Authorization")))
                channel_id = self.path.rsplit("/", 1)[-1]
                index = ids.index(channel_id) if channel_id in ids else -1
                status = {1: 403, 2: 307}.get(index, 200)
                self.send_response(status)
                if status == 307:
                    self.send_header("Location", "/do-not-follow")
                self.end_headers()
                data = {"id": channel_id, "guild_id": "987654321098765432", "name": "canal-ficticio",
                        "type": 0, "topic": token}
                if index == 3:
                    data.update(type=1, recipients=[{"id": "333"}])
                elif index == 4:
                    data["id"] = ids[0]
                elif index == 5:
                    data["name"] = token
                elif index == 6:
                    data["type"] = 11
                key_bytes = token.encode()
                body = key_bytes if status != 200 else json.dumps(data).encode()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        stub = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), DiscordStub))
        app = self.serve(create_server(0, self.state, {
            "SUPERDOT_DISCORD_BOT_TOKEN": token, "SUPERDOT_DISCORD_CHANNEL_IDS": ", ".join(ids[:-1]),
        }))
        invalid_config = self.serve(create_server(0, self.state, {
            "SUPERDOT_DISCORD_BOT_TOKEN": token, "SUPERDOT_DISCORD_CHANNEL_IDS": ids[0] + ",https://invalid.test",
        }))

        def lookup(channel_id, mode="live", target=app):
            status, data = self.api(route, {"id": channel_id, "mode": mode}, app=target)
            self.assertNotIn(token, json.dumps(data))
            return status, data

        with patch("server.DISCORD_ENDPOINT", f"http://127.0.0.1:{stub.server_port}/channels/"):
            self.assertEqual(lookup(ids[0], "demo", self.app)[0], 200)
            self.assertEqual(lookup(ids[0], "demo")[0], 200)
            self.assertEqual(lookup(ids[0], target=self.app)[0], 403)
            self.assertEqual(lookup(ids[0], target=invalid_config)[0], 403)
            self.assertEqual(lookup(ids[-1])[0], 403)
            for value in (0, "0", "0123", "18446744073709551616", "../channels/123", "１２３"):
                self.assertEqual(lookup(value)[0], 400)
            config = self.api("/api/config", app=app)[1]
            self.assertTrue(config["discord_enabled"])
            self.assertNotIn(token, json.dumps(config))
            self.assertNotIn(ids[0], json.dumps(config))
            self.assertEqual(seen, [])
            self.assertEqual(lookup(ids[0]), (200, {"channel": {
                "id": ids[0], "name": "canal-ficticio", "type": 0,
            }}))
            for channel_id in ids[1:-1]:
                self.assertEqual(lookup(channel_id)[0], 502)
            self.assertEqual(seen, [("GET", "/channels/" + value, "Bot " + token) for value in ids[:-1]])
            self.assertFalse(self.state.exists())

    def test_github_account_device_flow_local_origin_and_lifecycle(self):
        from server import GITHUB_DEVICE_URL, GITHUB_TOKEN_URL, GITHUB_IDENTITY_URL
        prefix = "/api/github-account"
        client = "SyntheticAppId123"
        device = "synthetic_device_code"
        access = "synthetic_access_token"
        refresh = "synthetic_refresh_token"
        started = {"device_code": device, "user_code": "ABCD-1234", "expires_in": 90,
                   "interval": 5, "verification_uri": "https://example.invalid"}
        issued = {"access_token": access, "refresh_token": refresh, "token_type": "bearer", "expires_in": 20}
        now = [100]
        env = {"SUPERDOT_GITHUB_APP_CLIENT_ID": client}
        app = self.serve(create_server(0, self.state, env, account_clock=lambda: now[0]))
        origin = f"http://127.0.0.1:{app.server_port}"

        def status(target=app):
            return self.api(prefix, app=target)[1]

        def action(name, headers=None):
            code, payload = self.api(prefix + "/" + name, {},
                                     {"Origin": origin} if headers is None else headers, app=app)
            for value in (client, device, access, refresh, "example.invalid"):
                self.assertNotIn(value, json.dumps(payload))
            return code, payload

        with patch("server.github_account_request", side_effect=[
            started, {"error": "authorization_pending"}, {"error": "slow_down", "interval": 12},
            issued, {"login": "Cuenta-Simulada", "private": access},
            started, {"error": "access_denied", "error_description": access}, started,
        ]) as transport:
            self.assertEqual(status()["status"], "disconnected")
            for headers in ({}, {"Sec-Fetch-Site": "cross-site"}, {"Origin": origin, "Sec-Fetch-Site": "cross-site"},
                            {"Origin": origin, "Host": "example.invalid"}, {"Origin": "https://example.invalid"}):
                self.assertEqual(action("start", headers)[0], 403)
            transport.assert_not_called()
            pending = action("start")[1]
            self.assertEqual((pending["user_code"], pending["activation_url"]), ("ABCD-1234", "https://github.com/login/device"))
            self.assertEqual(action("start")[1], pending)
            self.assertEqual(action("poll")[1]["retry_in"], 5)
            self.assertEqual(transport.call_count, 1)
            now[0] = 105
            self.assertEqual(action("poll")[1]["status"], "pending")
            now[0] = 110
            self.assertEqual(action("poll")[1]["retry_in"], 12)
            now[0] = 121
            self.assertEqual(action("poll")[1]["retry_in"], 1)
            now[0] = 122
            self.assertEqual(action("poll")[1], {"enabled": True, "status": "connected", "login": "Cuenta-Simulada", "expires_in": 20})
            self.assertEqual([call.args[0] for call in transport.call_args_list],
                             [GITHUB_DEVICE_URL, GITHUB_TOKEN_URL, GITHUB_TOKEN_URL, GITHUB_TOKEN_URL, GITHUB_IDENTITY_URL])
            self.assertEqual(transport.call_args.kwargs, {"token": access})
            new_server = self.serve(create_server(0, self.state, env))
            self.assertEqual(status(new_server)["status"], "disconnected")
            self.assertEqual(action("disconnect")[1]["status"], "disconnected")
            self.assertEqual(transport.call_count, 5)
            self.assertEqual(action("start")[1]["status"], "pending")
            now[0] = 127
            self.assertEqual(action("poll")[1]["status"], "error")
            self.assertEqual(action("start")[1]["status"], "pending")
            now[0] = 217
            self.assertEqual(action("poll")[1]["status"], "expired")
            self.assertEqual(transport.call_count, 8)
            self.assertFalse(self.state.exists())
            self.assertNotIn("github", json.dumps(self.api("/api/export", app=app)[1]))

    def test_github_access_only_active_personal_installations_and_owned_repositories(self):
        from server import GITHUB_DEVICE_URL, GITHUB_TOKEN_URL, GITHUB_IDENTITY_URL, GITHUB_INSTALLATIONS_URL
        user = {"id": 10, "login": "example", "type": "User"}
        owner = {"id": 11, "login": "other", "type": "User"}
        token = "fake_access_token_only"
        now = [100]
        calls = []
        installation_rows = [
            {"id": number, "account": account, "repository_selection": selection, "suspended_at": suspended}
            for number, account, selection, suspended in [
                (1, user, "all", None), (2, user, "selected", None),
                (3, {**user, "type": "Organization"}, "all", None), (4, owner, "all", None),
                (5, user, "all", "date"),
            ]
        ]
        def github(url, form=None, token=None):
            calls.append((url, token))
            if url == GITHUB_DEVICE_URL:
                return {"device_code": "mock_device_code", "user_code": "TEST-1234", "interval": 1, "expires_in": 20}
            if url == GITHUB_TOKEN_URL:
                return {"access_token": "fake_access_token_only", "token_type": "bearer", "expires_in": 5}
            if url == GITHUB_IDENTITY_URL:
                return user
            if url == GITHUB_INSTALLATIONS_URL + "?per_page=25&page=1":
                return {"total_count": 30, "installations": installation_rows}
            if url == GITHUB_INSTALLATIONS_URL + "/1/repositories?per_page=25&page=1":
                return {"total_count": 4, "repositories": [
                    {"full_name": "example/privado", "visibility": "private", "owner": user, "other": token},
                    {"full_name": "example/publico", "visibility": "public", "owner": user},
                    {"full_name": "other/ajeno", "visibility": "public", "owner": owner},
                    {"full_name": "other/invalido", "visibility": "private", "owner": user},
                ]}
            raise AssertionError(url)

        app = self.serve(create_server(0, self.state, {"SUPERDOT_GITHUB_APP_CLIENT_ID": "SyntheticRead123"},
                                       account_clock=lambda: now[0]))
        prefix = "/api/github-account"
        headers = {"Origin": f"http://127.0.0.1:{app.server_port}"}
        def action(name, body=None):
            code, payload = self.api(prefix + "/" + name, body or {}, headers, app=app)
            self.assertNotIn(token, json.dumps(payload))
            return code, payload

        with patch("server.github_account_request", side_effect=github):
            self.assertEqual(self.api(prefix, app=app)[1]["status"], "disconnected")
            self.assertEqual(action("installations")[0], 400)
            self.assertEqual(calls, [])
            action("start")
            now[0] += 1
            action("poll")
            count = len(calls)
            self.assertEqual(self.api(prefix + "/installations", {}, app=app)[0], 403)
            for value in ("1/../2", True, 0, 1 << 53):
                self.assertEqual(action("repositories", {"installation_id": value})[0], 400)
            self.assertEqual(len(calls), count)
            status, data = action("installations")
            self.assertEqual(status, 200)
            self.assertEqual([(row["id"], row["selection"]) for row in data["installations"]],
                             [(1, "all"), (2, "selected")])
            self.assertTrue(data["truncated"])
            for value in (3, 4, 5, 999):
                self.assertEqual(action("repositories", {"installation_id": value})[0], 400)
            self.assertFalse(any("/repositories?" in url for url, _ in calls))
            self.assertEqual(action("repositories", {"installation_id": 1}), (200, {
                "repositories": [{"name": "example/privado", "visibility": "private"},
                                 {"name": "example/publico", "visibility": "public"}], "truncated": False,
            }))
            with patch("server.github_account_request", side_effect=ValueError("GitHub no pudo completar la solicitud.")):
                self.assertEqual(action("installations")[0], 400)
            self.assertTrue(all(key == token for _, key in calls[2:]))
            now[0] += 5
            count = len(calls)
            self.assertEqual(action("installations")[0], 400)
            self.assertEqual(self.api(prefix, app=app)[1]["status"], "expired")
            action("disconnect")
            self.assertEqual(action("repositories", {"installation_id": 1})[0], 400)
            self.assertEqual(len(calls), count)
            self.assertFalse(self.state.exists())
            self.assertNotIn("example/privado", json.dumps(self.api("/api/export", app=app)[1]))

    def test_connector_drafts_bind_demo_approval_to_revision_and_scope(self):
        root = "/api/connector-drafts"
        origin = f"http://127.0.0.1:{self.app.server_port}"
        headers = {"Origin": origin}
        def send(action, data):
            return self.api(root + "/" + action, data, headers)

        def review(draft, **details):
            return {"id": draft["id"], "revision": draft["revision"], **details}

        with patch("server.build_opener", side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.api(root + "/create", {"reference": "Agenda Demo"})[0], 403)
            for source in ("https://docs.agenda-demo.example.evil.invalid/v1/conector",
                           "https://docs.agenda-demo.example/v1/conector?x=1", "https://otro.invalid", "Discord"):
                self.assertEqual(send("create", {"reference": source}), (200, {"verification": "unverified"}))
            self.assertFalse(self.state.exists())
            self.assertEqual(self.api(root)[1], {"drafts": []})
            a = send("create", {"reference": "Agenda Demo"})[1]["draft"]
            b = send("create", {"reference": "https://docs.agenda-demo.example/v1/conector"})[1]["draft"]
            self.assertNotEqual(a["id"], b["id"])
            self.assertEqual(a["manifest"]["source"]["version"], 1)
            self.assertEqual(send("approve", review(a, scope=["check_availability"]))[0], 400)
            self.assertEqual(send("edit", review(a, scope=["write_events"]))[0], 400)
            self.assertEqual(send("edit", review(a, scope=["list_events", "list_events"]))[0], 400)
            approved = send("approve", review(a, scope=a["scope"]))[1]["draft"]
            self.assertEqual(approved["status"], "approved_demo")
            changed = send("edit", review(approved, scope=["check_availability"]))[1]["draft"]
            self.assertEqual(changed["status"], "draft")
            self.assertEqual(send("approve", review(approved, scope=approved["scope"]))[0], 409)
            self.assertEqual(send("approve", review(changed, scope=approved["scope"]))[0], 400)
            approved = send("approve", review(changed, scope=changed["scope"]))[1]["draft"]
            revoked = send("revoke", review(approved))[1]["draft"]
            self.assertEqual(revoked["status"], "revoked")
            self.assertEqual(send("approve", review(revoked, scope=revoked["scope"]))[0], 400)
            fresh = self.serve(create_server(0, self.state, {}))
            self.assertEqual(self.api(root, app=fresh)[1], {"drafts": [revoked, b]})
            self.assertNotIn("connector_drafts", self.api("/api/export")[1])

    def test_public_readme_transport_accepts_only_canonical_refs_and_bounds_text(self):
        requests = []
        fixture = '<script>no ejecutar</script>\n' + 'x' * 8000

        class ReadmeStub(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get("Authorization"), self.headers.get("Cookie"),
                                 self.headers.get("Accept")))
                if self.path.endswith("/redirect/readme"):
                    self.send_response(302)
                    self.send_header("Location", "/never-follow")
                    self.end_headers()
                    return
                if self.path.endswith("/large/readme"):
                    self.send_response(200)
                    self.send_header("Content-Length", "65537")
                    self.end_headers()
                    return
                self.send_response(404 if self.path.endswith("/missing/readme") else 200)
                self.end_headers()
                self.wfile.write(b"\xff" if self.path.endswith("/binary/readme") else fixture.encode())

            def log_message(self, *_):
                pass

        stub = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), ReadmeStub))
        route = "/api/tools/github-readme"
        origin = f"http://127.0.0.1:{self.app.server_port}"
        def fetch(repository):
            return self.api(route, {"repository": repository}, {"Origin": origin})

        with patch("server.PUBLIC_README_BASE", f"http://127.0.0.1:{stub.server_port}/repos/"):
            self.assertEqual(self.api(route, {"repository": "Example/Repo"})[0], 403)
            self.assertEqual(self.api(route, {"repository": "Example/Repo"},
                                      {"Origin": origin, "Sec-Fetch-Site": "cross-site"})[0], 403)
            for ref in ("http://github.com/Example/Repo", "https://github.com.invalid/Example/Repo",
                        "https://github.com@localhost/Example/Repo", "https://github.com:443/Example/Repo",
                        "https://github.com/Example/Repo/blob/main/README.md", "Example/%2e%2e",
                        "Example/..", "Example/Repo?secret=x", "Example/Repo#readme"):
                self.assertEqual(fetch(ref)[0], 400)
            self.assertEqual(requests, [])
            for ref in ("Example/Repo", "https://github.com/Example/Repo"):
                self.assertEqual(fetch(ref), (200, {"source": "https://github.com/Example/Repo#readme",
                                                    "text": fixture[:8000], "truncated": True}))
            for repo in ("redirect", "large", "missing", "binary"):
                self.assertEqual(fetch("Example/" + repo)[0], 502)
            self.assertEqual([row[0] for row in requests], ["/repos/Example/Repo/readme"]*2 +
                             ["/repos/Example/" + name + "/readme" for name in ("redirect", "large", "missing", "binary")])
            self.assertTrue(all(row[1:] == (None, None, "application/vnd.github.raw+json") for row in requests))
            self.assertFalse(self.state.exists())

    def test_public_search_validates_sources_transport_and_results(self):
        from urllib.parse import parse_qs, urlsplit

        calls = []
        class SearchStub(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                query = parse_qs(url.query)
                calls.append((url.path, query, self.headers.get("Authorization"), self.headers.get("Cookie")))
                term = query.get("q", [""])[0]
                if term == "redirección":
                    self.send_response(302)
                    self.send_header("Location", "/never-follow")
                    self.end_headers()
                    return
                if term == "cuota":
                    self.send_response(429)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                fixtures = {
                    "vacío": {"pages": []},
                    "inválido": {"pages": [{"id": True, "title": "Prueba", "excerpt": ""}]},
                    "grande": {"pages": [], "ignored": "x"*65536},
                }
                data = fixtures.get(term, {"pages": [{"id": 42, "title": "Ficticio",
                    "excerpt": '<span class="searchmatch">Río</span> &amp; &lt;b&gt;literal&lt;/b&gt;',
                    "url": "https://example.invalid/", "key": "../../otro"}]})
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, *_):
                pass

        stub = self.serve(ThreadingHTTPServer(("127.0.0.1", 0), SearchStub))
        local = f"http://127.0.0.1:{stub.server_port}"
        sources = {"wikipedia": ("Wikipedia en español", local + "/wiki"),
                   "wikivoyage": ("Wikivoyage en español", local + "/viaje")}
        route = "/api/tools/public-search"
        headers = {"Origin": f"http://127.0.0.1:{self.app.server_port}"}
        def search(query, source="wikipedia"):
            return self.api(route, {"query": query, "source": source}, headers)
        with patch("server.PUBLIC_SEARCH_SOURCES", sources):
            self.assertEqual(self.api(route, {"query": "río", "source": "wikipedia"})[0], 403)
            for query, source in [("", "wikipedia"), ("x"*101, "wikipedia"),
                                  ("río", "https://example.invalid"), ("a\nb", "wikivoyage")]:
                self.assertEqual(search(query, source)[0], 400)
            self.assertEqual(search("jardín", "demo")[1]["results"][0]["url"], None)
            self.assertEqual(search("océano", "demo")[1]["results"], [])
            self.assertFalse(calls)
            self.assertEqual(search("río & café"), (200, {"source": "Wikipedia en español", "results": [
                {"title": "Ficticio", "excerpt": "Río & <b>literal</b>", "url": local + "/wiki/?curid=42"},
            ]}))
            self.assertEqual(calls[0], ("/wiki/w/rest.php/v1/search/page",
                                        {"q": ["río & café"], "limit": ["5"]}, None, None))
            for query in ("inválido", "grande", "cuota", "redirección"):
                self.assertEqual(search(query)[0], 502)
            self.assertEqual(search("vacío", "wikivoyage"), (200, {"source": "Wikivoyage en español", "results": []}))
            self.assertEqual(calls[-1][0], "/viaje/w/rest.php/v1/search/page")
            self.assertEqual(len(calls), 6)
            self.assertFalse(self.state.exists())

    def test_public_read_proxy_is_admin_opt_in_and_keeps_error_types(self):
        with patch("server.ProxyHandler") as handler, patch("server.build_opener"):
            from server import public_read_opener
            public_read_opener()
            self.assertEqual(handler.call_args.args, ({},))
            public_read_opener(True)
            self.assertEqual(handler.call_args.args, (None,))

        default = self.app
        enabled = self.serve(create_server(0, self.state, {"SUPERDOT_PUBLIC_SYSTEM_PROXY": "1"}))
        dns = URLError(socket.gaierror(-3, "detalle privado"))
        tls = URLError(ssl.SSLCertVerificationError("detalle privado"))
        with patch("server.public_read_opener") as opener:
            client = opener.return_value
            for instance, configured in ((default, False), (enabled, True)):
                headers = {"Origin": f"http://127.0.0.1:{instance.server_port}"}
                for route, payload in (("/api/tools/github-readme", {"repository": "Example/Repo"}),
                                       ("/api/tools/public-search", {"source": "wikipedia", "query": "café"})):
                    for error, expected in ((dns, "resolver el dominio"), (tls, "certificado HTTPS"),
                                            (TimeoutError(), "no respondió a tiempo")):
                        client.open.side_effect = error
                        status, body = self.api(route, payload, headers, app=instance)
                        self.assertEqual(status, 502)
                        self.assertIn(expected, body["error"])
                        self.assertNotIn("detalle privado", body["error"])
                        self.assertEqual(opener.call_args.args, (configured,))
                    request = client.open.call_args.args[0]
                    self.assertIsNone(request.get_header("Authorization"))
                    self.assertIsNone(request.get_header("Cookie"))
                before = opener.call_count
                self.assertEqual(self.api("/api/tools/public-search", {"source": "demo", "query": "jardín"},
                                          headers, app=instance)[0], 200)
                self.assertEqual(opener.call_count, before)
        self.assertFalse(self.state.exists())

    def test_github_study_uses_exact_evidence_and_cannot_borrow_demo_scope(self):
        root = "/api/connector-drafts"
        headers = {"Origin": f"http://127.0.0.1:{self.app.server_port}"}
        metadata = "https://docs.github.com/en/rest/repos/repos#get-a-repository"
        readme = "https://docs.github.com/en/rest/repos/contents#get-a-repository-readme"

        def send(action, data):
            return self.api(root + "/" + action, data, headers)

        with patch("server.build_opener", side_effect=AssertionError("unexpected network")):
            for reference in (metadata + "-extra", readme.replace("docs.github.com", "docs.github.com.invalid"),
                              readme.replace("https:", "http:"), "GitHub Enterprise", "https://docs.github.com/"):
                for action in ("preview", "create"):
                    self.assertEqual(send(action, {"reference": reference}), (200, {"verification": "unverified"}))
            self.assertEqual(send("preview", {"reference": "GitHub público"})[0], 200)
            manifest = send("preview", {"reference": metadata})[1]["manifest"]
            self.assertEqual(send("preview", {"reference": readme})[1]["manifest"], manifest)
            self.assertEqual(manifest["verification"], "official_docs_reviewed")
            self.assertEqual(manifest["source"]["version"], 1)
            self.assertEqual([row["evidence"] for row in manifest["operations"]], [metadata, readme])
            self.assertTrue(all(row["endpoint"].startswith("GET ") for row in manifest["operations"]))
            self.assertFalse(self.state.exists())

            draft = send("create", {"reference": readme})[1]["draft"]
            self.assertEqual(draft["manifest"], manifest)
            self.assertEqual(draft["status"], "draft")
            body = {"id": draft["id"], "revision": draft["revision"]}
            for scope in (["list_events"], ["write_repo"], ["public_readme"]):
                self.assertEqual(send("approve", {**body, "scope": scope})[0], 400)
            self.assertEqual(send("edit", {**body, "scope": ["list_events"]})[0], 400)
            approved = send("approve", {**body, "scope": draft["scope"]})[1]["draft"]
            self.assertEqual(approved["status"], "approved_demo")
            revised = send("edit", {"id": draft["id"], "revision": approved["revision"],
                                    "scope": ["public_metadata", "public_readme"]})[1]["draft"]
            self.assertEqual(revised["status"], "draft")
            self.assertEqual(send("approve", {**body, "scope": draft["scope"]})[0], 409)
            self.assertEqual(self.api(root)[1], {"drafts": [revised]})

    def test_browser_demo_off_by_default_and_validates_explicit_local_actions(self):
        import sys

        route = "/api/browser-demo"
        app = self.serve(create_server(0, self.state, {"SUPERDOT_BROWSER_DEMO": "1"}))
        origin = f"http://127.0.0.1:{app.server_port}"
        local = {"Origin": origin}
        self.assertFalse(self.api(route)[1]["enabled"])
        self.assertFalse(self.api(route, app=app)[1]["active"])
        self.assertEqual(self.api(route + "/open", {"fixture": "library"}, app=app)[0], 403)
        self.assertEqual(self.api(route + "/open", {"fixture": "library"},
                                  {**local, "Sec-Fetch-Site": "cross-site"}, app=app)[0], 403)
        self.assertEqual(self.api(route + "/open", {"fixture": "file:///tmp/example"},
                                  local, app=app)[0], 400)
        self.assertEqual(self.api(route + "/open", {"fixture": "library", "url": "https://example.invalid"},
                                  local, app=app)[0], 400)
        with patch.dict(sys.modules, {"playwright.sync_api": None}):
            status, result = self.api(route + "/open", {"fixture": "library"}, local, app=app)
            self.assertEqual(status, 400)
            self.assertIn("Instala Playwright y Chromium", result["error"])
        self.assertFalse(self.api(route, app=app)[1]["active"])
        self.assertEqual(self.api(route, app=app)[1]["tabs"], [])
        self.assertFalse(self.state.exists())

    def test_home_and_assets(self):
        self.assertIn(b"Super Dot", self.api("/")[1])
        for path in ("/app.js", "/app.css"):
            self.assertEqual(self.api(path)[0], 200)
        self.assertEqual(self.api("/server.py")[0], 404)

    def test_demo_persists_after_new_server_instance(self):
        result = self.api("/api/chat", {"provider": "demo", "message": "Hola"})
        self.assertEqual(result[0], 200)
        self.assertEqual(self.calls, [])
        self.assertIn("Modo demo", result[1]["messages"][-1]["content"])
        new = self.serve(create_server(0, self.state, self.env))
        self.assertEqual(self.api("/api/state", app=new)[1], result[1])

    def test_tasks_create_validate_toggle_and_persist(self):
        route = "/api/tasks"
        self.assertEqual(self.api(route, {"title": "Tarea", "due": "por inventar"})[0], 400)
        result = self.api(route, {"title": " Tarea ", "due": "2026-12-18T10:00:00.000Z"})
        task, = result[1]["tasks"]
        self.assertEqual(task["title"], "Tarea")
        self.assertFalse(task["done"])
        self.assertEqual(self.api(route + "/toggle", {"id": task["id"]})[0], 200)
        self.assertTrue(self.api("/api/state")[1]["tasks"][0]["done"])

    def test_local_and_api_isolate_history_and_guard_credentials(self):
        self.api("/api/chat", {"provider": "demo", "message": "historial demo"})
        self.api("/api/chat", {"provider": "ollama", "message": "solo local"})
        self.api("/api/chat", {"provider": "api", "message": "a la API"})
        self.api("/api/chat", {"provider": "api", "message": "segundo"})
        local, remote, followup = self.calls
        self.assertEqual(local[0:2], ("/api/chat", None))
        self.assertEqual(local[2]["messages"], [{"role": "user", "content": "solo local"}])
        self.assertEqual(remote[0:2], ("/v1/chat/completions", "Bearer test-secret"))
        self.assertEqual(remote[2]["messages"], [{"role": "user", "content": "a la API"}])
        self.assertEqual(len(followup[2]["messages"]), 3)
        self.assertNotIn("test-secret", self.state.read_text())
        self.assertNotIn("test-secret", json.dumps(self.api("/api/config")[1]))

    def test_foreign_origin_and_host_rejected(self):
        self.assertEqual(self.api("/api/state", headers={"Origin": "https://other.invalid"})[0], 403)
        self.assertEqual(self.api("/api/state", headers={"Host": "other.invalid"})[0], 403)

    def test_errors_do_not_echo_secret_or_save_draft(self):
        self.assertEqual(self.api("/api/chat", {"provider": "gemini", "message": "No configurado"})[0], 400)
        self.env["SUPERDOT_API_BASE_URL"] = "http://other.invalid"
        self.assertEqual(self.api("/api/chat", {"provider": "api", "message": "No enviado"})[0], 502)
        self.assertEqual(self.api("/api/state")[1]["messages"], [])

    def test_gemini_official_endpoint_and_bearer(self):
        env = {"SUPERDOT_GEMINI_MODEL": "gemini-test", "SUPERDOT_GEMINI_KEY": "fake-key"}
        self.assertTrue(next(p for p in providers(env) if p["id"] == "gemini")["enabled"])
        with patch("server.build_opener") as builder:
            open_conn = builder.return_value.open
            open_conn.return_value.__enter__.return_value.read.return_value = b'{"choices":[{"message":{"content":"hola"}}]}'
            self.assertEqual(infer("gemini", [{"role": "user", "content": "hola"}], env), "hola")
            req = open_conn.call_args.args[0]
            self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
            self.assertEqual(req.get_header("Authorization"), "Bearer fake-key")


if __name__ == "__main__":
    unittest.main()
