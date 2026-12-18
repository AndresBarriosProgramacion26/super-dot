from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


class TaskQueueTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "demo.sqlite3"
        self.command = [sys.executable, str(ROOT / "task_queue_demo.py"), "--db", str(self.path)]

    def cli(self, *args, code=0):
        result = subprocess.run([*self.command, *args], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            return result.stderr
        return json.loads(result.stdout)

    def crash(self, code):
        result = subprocess.run([sys.executable, "-c",
                                 "from task_queue_demo import *\nimport os, sys\ndb = open_queue(sys.argv[1])\n"
                                 + code, str(self.path)], cwd=ROOT, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 91, result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_before_persist_and_after_persist_before_ack(self):
        self.crash("""
db.set_trace_callback(lambda sql: os._exit(91) if sql == 'COMMIT' else None)
submit(db, 'demo', 'Comprar papel')
""")
        self.assertEqual(self.cli("process"), {"processed": None})
        self.crash("""
submit(db, 'demo', 'Comprar papel')
os._exit(91)
""")
        self.assertEqual(self.cli("submit", "demo", "Comprar papel"), {"status": "pending"})
        self.assertEqual(self.cli("process"), {"processed": "demo"})
        self.assertEqual(self.cli("submit", "demo", "Comprar papel"), {"status": "done"})
        self.assertEqual(self.cli("process"), {"processed": None})
        self.assertEqual(self.cli("list"), [{"id": "demo", "title": "Comprar papel"}])

    def test_crash_after_create_before_commit_rolls_back(self):
        self.cli("submit", "demo", "Comprar papel")
        self.crash("""
db.set_trace_callback(lambda sql: os._exit(91) if sql.startswith('UPDATE queue_events') else None)
process_one(db)
""")
        self.assertEqual(self.cli("list"), [])
        self.assertEqual(self.cli("submit", "demo", "Comprar papel"), {"status": "pending"})
        self.assertEqual(self.cli("process"), {"processed": "demo"})
        self.assertEqual(len(self.cli("list")), 1)

    def test_concurrent_submit_and_process(self):
        def parallel(*args):
            children = [subprocess.Popen([*self.command, *args], stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, text=True) for _ in range(4)]
            results = []
            try:
                for child in children:
                    stdout, stderr = child.communicate(timeout=20)
                    self.assertEqual(child.returncode, 0, stderr)
                    results.append(json.loads(stdout))
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                        child.communicate()
            return results

        self.assertEqual(parallel("submit", "race", "Preparar agenda"), [{"status": "pending"}] * 4)
        self.assertEqual(parallel("process").count({"processed": "race"}), 1)
        self.assertEqual(self.cli("list"), [{"id": "race", "title": "Preparar agenda"}])

    def test_limits_and_conflict_leave_state_clean(self):
        for event_id, title in [("x" * 65, "a"), ("a/b", "a"), ("x", ""), ("x", "   "),
                                ("x", "a" * 121), ("x", "a\nb")]:
            self.cli("submit", event_id, title, code=2)
        self.assertEqual(self.cli("process"), {"processed": None})
        self.assertEqual(self.cli("list"), [])
        event_id, title = "a" * 64, "é" * 120
        self.assertEqual(self.cli("submit", event_id, title), {"status": "pending"})
        for _ in range(2):
            error = self.cli("submit", event_id, "Otro título", code=3)
            self.assertNotIn(title, error)
            self.assertNotIn("Otro título", error)
            self.cli("process")
        self.assertEqual(self.cli("list"), [{"id": event_id, "title": title}])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM queue_events").fetchone(), (1,))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
