import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from plan_demo import DEMO, MAX_BYTES, PlanError, preview_plan, read_plan


class PlanTests(unittest.TestCase):
    def test_stable_independent_stages_and_no_mutation(self):
        plan = copy.deepcopy(DEMO)
        alternate = {"tasks": list(reversed(plan["tasks"]))}
        expected = {"mode": "preview", "stages": [
            ["preparar"], ["comprobar", "documentar"], ["revisar"],
        ]}
        self.assertEqual(preview_plan(plan), expected)
        self.assertEqual(preview_plan(alternate), expected)
        self.assertEqual(plan, DEMO)

    def test_disconnected_cycle_invalidates_the_entire_plan(self):
        for tasks in (
            [{"id": "a", "needs": ["a"]}],
            DEMO["tasks"] + [{"id": "a", "needs": ["b"]}, {"id": "b", "needs": ["a"]}],
        ):
            with self.subTest(tasks=tasks), self.assertRaisesRegex(PlanError, "ciclo_de_dependencias"):
                preview_plan({"tasks": tasks})

    def test_missing_and_duplicate_references(self):
        cases = [
            ([{"id": "a", "needs": ["b"]}], "dependencia_desconocida"),
            ([{"id": "a", "needs": []}, {"id": "a", "needs": []}], "tarea_duplicada"),
            ([{"id": "a", "needs": ["b", "b"]}], "dependencia_duplicada"),
        ]
        for tasks, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(PlanError, code):
                preview_plan({"tasks": tasks})

    def test_limits_and_input_errors(self):
        for raw, code in (
            (b" " * (MAX_BYTES + 1), "plan_demasiado_grande"),
            (b'{"tasks":[],"tasks":[]}', "campo_duplicado"),
            (b"\xff", "json_invalido"),
            (b"[" * 2000, "json_invalido"),
            (b"1" * 10000, "formato_invalido"),
            (b'{"tasks":NaN}', "formato_invalido"),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(PlanError, code):
                read_plan(raw)
        with self.assertRaisesRegex(PlanError, "cantidad_de_tareas_invalida"):
            preview_plan({"tasks": [{"id": f"t{i}", "needs": []} for i in range(33)]})
        with self.assertRaisesRegex(PlanError, "dependencias_invalidas"):
            preview_plan({"tasks": [{"id": "a", "needs": [f"t{i}" for i in range(9)]}]})

    def test_cli_previews_and_never_echoes_rejected_fields(self):
        cli = [sys.executable, str(Path(__file__).with_name("plan_demo.py"))]
        valid = subprocess.run(cli + ["--demo"], capture_output=True, check=True, timeout=10)
        self.assertEqual(json.loads(valid.stdout), preview_plan(DEMO))
        sent = subprocess.run(cli, input=json.dumps(DEMO).encode(), capture_output=True, check=True, timeout=10)
        self.assertEqual(json.loads(sent.stdout), preview_plan(DEMO))
        rejected = subprocess.run(cli, input=b'{"tasks":[{"id":"a","needs":[],"extra":"NO-MOSTRAR"}]}',
                                  capture_output=True, timeout=10)
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(rejected.stdout, b"")
        self.assertEqual(json.loads(rejected.stderr), {"error": "formato_invalido"})
        broken = {"tasks": DEMO["tasks"] + [{"id": "bucle", "needs": ["bucle"]}]}
        cyclic = subprocess.run(cli, input=json.dumps(broken).encode(), capture_output=True, timeout=10)
        self.assertEqual((cyclic.returncode, cyclic.stdout), (2, b""))
        self.assertEqual(json.loads(cyclic.stderr), {"error": "ciclo_de_dependencias"})
