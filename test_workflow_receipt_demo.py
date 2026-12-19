import json
import subprocess
import sys
import unittest

from workflow_receipt_demo import Note, Proof, prepare, readiness

A, B = "a" * 40, "b" * 40

class WorkflowReceiptTests(unittest.TestCase):
    def test_only_fresh_approved_same_space_memory_and_exact_skill(self):
        library = [
            Note("demo", "agenda", "manual", A, "Ensayar con una cita ficticia"),
            Note("demo", "agenda", "vieja", B, "OBSOLETA"),
            Note("otro", "agenda", "manual", A, "OTRO ESPACIO"),
            Note("demo", "agenda", "borrador", A, "SIN APROBACION"),
            Note("demo", "caja", "manual", A, "OTRO TEMA"),
        ]
        p = prepare("demo", "agenda", "fix", {"manual": A, "vieja": A}, library)
        self.assertEqual(p["worker"]["skill"], "regresion")
        self.assertEqual([n["summary"] for n in p["worker"]["notes"]], ["Ensayar con una cita ficticia"])
        self.assertNotIn("ficticia", json.dumps(p["coordinator"]))
        self.assertNotIn("manual", json.dumps(p["coordinator"]))
        self.assertEqual(p["coordinator"]["note_count"], 1)

    def test_contradictory_duplicate_is_not_selected(self):
        notes = [Note("demo", "agenda", "manual", A, x) for x in ("primera", "segunda")]
        p = prepare("demo", "agenda", "feature", {"manual": A}, notes)
        self.assertEqual(p["worker"]["notes"], [])
        self.assertEqual(p["coordinator"]["note_count"], 0)

    def test_limits_and_explicit_kind(self):
        with self.assertRaises(ValueError):
            prepare("demo", "agenda", "otro", {}, [])
        with self.assertRaises(ValueError):
            prepare("demo", "agenda", "fix", {}, [None] * 65)
        p = prepare("demo","agenda","feature",{"manual":A},
                    [Note("demo","agenda","manual",A,"💡"*500)])
        self.assertEqual(p["worker"]["notes"], [])

    def proof(self, stage, outcome, by="dev", head=B, check="agenda-test"):
        return Proof(stage, outcome, by, head, check, "demo", "agenda")

    def valid_fix(self):
        return [self.proof("red", "fail", head=A), self.proof("green", "pass"),
                self.proof("review", "pass", "reviewer"), self.proof("smoke", "pass")]

    def test_complete_same_check_and_independent_review(self):
        self.assertEqual(readiness("demo","agenda","fix",A,B,self.valid_fix())["status"], "ready_for_human_review")

    def test_wrong_revision_or_self_review_never_ready(self):
        for bad in (self.proof("review","pass"), self.proof("review","pass","reviewer",A)):
            steps = self.valid_fix()
            steps[2] = bad
            self.assertEqual(readiness("demo","agenda","fix",A,B,steps)["status"],"waiting")
        self.assertEqual(readiness("demo","caja","fix",A,B,self.valid_fix())["status"],"waiting")

    def test_reordered_duplicate_wrong_check_and_failed_smoke_block(self):
        p=self.valid_fix()
        cases=[p[::-1], p+[p[0]], [p[0],self.proof("green","pass",check="otra"),*p[2:]],
               [*p[:3],self.proof("smoke","fail")]]
        for proofs in cases:
            self.assertNotEqual(readiness("demo","agenda","fix",A,B,proofs)["status"],"ready_for_human_review")

    def test_feature_uses_own_checks(self):
        self.assertEqual(readiness("demo","agenda","feature",A,B,self.valid_fix()[1:])["status"],"ready_for_human_review")
        self.assertEqual(readiness("demo","agenda","feature",A,B,self.valid_fix())["status"],"waiting")

    def test_cli_returns_two_views_and_cannot_publish(self):
        p=subprocess.run([sys.executable,"workflow_receipt_demo.py"],check=True,text=True,capture_output=True,timeout=5)
        data=json.loads(p.stdout)
        self.assertEqual(data["readiness"]["status"],"ready_for_human_review")
        self.assertNotIn("summary",json.dumps(data["context"]["coordinator"]))
        self.assertFalse(data["readiness"]["publishes"])
