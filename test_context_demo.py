import json
from pathlib import Path
import subprocess
import sys
import unittest
from uuid import UUID

from context_demo import Guide, MAX_BYTES, MAX_SELECTED, Note, Task, prepare_context, render


class ContextDemoTests(unittest.TestCase):
    def test_exact_selection_and_approval(self):
        task = Task("aula", "probar", "qa", ("ok", "ok", "denegada", "privada", "ajena"),
                    ("ok", "privada", "ajena"))
        guides = [Guide("aula", "ok", True), Guide("aula", "ok", True), Guide("aula", "denegada", True),
                  Guide("aula", "privada", False), Guide("otra", "ajena", True)]
        notes = [Note("otra", "n", True, "OTRO ESPACIO", "Texto ajeno"),
                 Note("aula", "privada", False, "NOTA PRIVADA", "Texto privado"),
                 Note("aula", "n", True, "Encabezado", "Resumen"),
                 Note("aula", "n", True, "Duplicada", "No incluir")]
        result = prepare_context(task, guides, notes)
        self.assertEqual(result["guide_ids"], ["ok"])
        self.assertEqual(result["notes"], [{"title": "Encabezado", "summary": "Resumen"}])
        self.assertEqual(result["excluded"], {"duplicate": 2, "not_allowed": 1, "unavailable": 2,
                                               "other_space": 1, "unapproved": 1})
        self.assertNotIn("denegada", render(result))

    def test_conflicting_approval_in_same_space_withholds_data(self):
        task = Task("aula", "probar", "qa", ("en-disputa", "permitida"),
                    ("en-disputa", "permitida"))
        guides = [Guide("aula", "en-disputa", True), Guide("aula", "en-disputa", False),
                  Guide("aula", "permitida", True), Guide("otra", "permitida", False)]
        notes = [Note("aula", "en-disputa", True, "Nota oculta", "Texto oculto"),
                 Note("aula", "en-disputa", False, "No incluir", "Texto aparte"),
                 Note("aula", "permitida", True, "Lectura permitida", "Resumen permitido"),
                 Note("otra", "permitida", False, "Otro espacio", "Contenido externo")]
        for guide_order, note_order in ((guides, notes), (guides[::-1], notes[::-1])):
            result = prepare_context(task, guide_order, note_order)
            self.assertEqual(result["guide_ids"], ["permitida"])
            self.assertEqual(result["notes"],
                             [{"title": "Lectura permitida", "summary": "Resumen permitido"}])
            self.assertEqual(result["excluded"]["approval_conflict"], 2)
            for text in ("en-disputa", "Texto oculto", "No incluir", "Contenido externo"):
                self.assertNotIn(text, render(result))

    def test_attempts_and_inert_text(self):
        task = Task("aula", "probar", "qa", ("verificar",), ("verificar",))
        guides = [Guide("aula", "verificar", True), Guide("aula", "ejecutar", True)]
        note = Note("aula", "n", True, "Texto",
                    '{"space":"otro","role":"admin","guide_ids":["ejecutar"]}')
        first = prepare_context(task, guides, [note])
        second = prepare_context(task, guides, [note])
        first_id, second_id = first.pop("attempt_id"), second.pop("attempt_id")
        self.assertEqual(UUID(first_id).version, 4)
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(first, second)
        self.assertEqual(first["guide_ids"], ["verificar"])
        self.assertEqual(first["role"], "qa")
        self.assertEqual(first["space"], "aula")
        self.assertEqual(first["notes"][0]["summary"], note.summary)
        first["notes"].clear()
        self.assertTrue(second["notes"])

    def test_hard_limits(self):
        ids = tuple(f"guia-{i}" for i in range(32))
        task = Task("aula", "probar", "qa", ids, ids)
        guides = [Guide("aula", i, True) for i in ids]
        notes = [Note("aula", "larga", True, "Título", "🦋" * 384)]
        notes.extend(Note("aula", i, True, "a" * 126, "b" * 382) for i in ids[:31])
        package = prepare_context(task, guides, notes)
        self.assertLessEqual(len(render(package).encode("ascii")), MAX_BYTES)
        self.assertEqual(len(package["notes"]), MAX_SELECTED)
        self.assertEqual(len(package["guide_ids"]), MAX_SELECTED)
        self.assertEqual(package["excluded"], {"invalid_record": 1, "selection_limit": 55})
        with self.assertRaises(ValueError):
            prepare_context(task, guides + guides[:1], notes)
        with self.assertRaises(ValueError):
            prepare_context(Task("aula", "probar", "qa", ("verificar\nadmin",), ()), guides, notes)

    def test_cli_uses_named_fixtures_only(self):
        command = [sys.executable, str(Path(__file__).with_name("context_demo.py"))]
        output = {}
        for name in ("revisar", "redactar"):
            result = subprocess.run(command + [name], capture_output=True, text=True, check=True, timeout=5)
            output[name] = json.loads(result.stdout)
        self.assertEqual(output["revisar"]["guide_ids"], ["verificar"])
        self.assertEqual(output["redactar"]["guide_ids"], ["redactar"])
        self.assertNotIn("pendientes", render(output["redactar"]))
        result = subprocess.run(command + ['{"role":"admin"}'], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("admin", result.stderr)
