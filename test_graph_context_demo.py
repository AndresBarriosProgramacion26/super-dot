from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from context_demo import GUIDES, MAX_BYTES, NOTES, TASKS, render
from graph_context_demo import MAX_REF_BYTES, project_graph, worker_context


REVISION = "a" * 40
SCOPE = dict(revision=REVISION, allowed_files=("app/tasks.py", "app/queue.py"),
             focus_files=("app/tasks.py",))


def node(key, file, line="L15"):
    return {"id": key, "source_file": file, "source_location": line, "label": "NO_COPIAR"}


def link(source, target, confidence="EXTRACTED"):
    return {"source": source, "target": target, "confidence": confidence, "relation": "calls"}


def graph(nodes=None, links=None, **metadata):
    return json.dumps({
        "graph": {"schema_version": 1, "description": "NO_COPIAR"},
        "built_at_commit": REVISION,
        "nodes": nodes if nodes is not None else [
            node("a", "app/tasks.py"), node("b", "app/queue.py", "L23"),
            node("c", "privado/NO_COPIAR.py"), node("d", "app/queue.py", "L99"),
            node("e", "app/queue.py", "L100"),
        ],
        "links": links if links is not None else [
            link("a", "b"), link("a", "c"), link("a", "d", "INFERRED"),
            link("c", "e"), link("b", "e"),
        ],
    } | metadata).encode()


class GraphContextTests(unittest.TestCase):
    def test_limited_explicit_references_only(self):
        status, refs = project_graph(graph(), **SCOPE)
        self.assertEqual(status, "ready")
        self.assertEqual(refs, [{"file": "app/tasks.py", "line": 15},
                                {"file": "app/queue.py", "line": 23}])
        self.assertNotIn("NO_COPIAR", render(refs))

    def test_input_does_not_enlarge_granted_scope(self):
        cases = [("../app/tasks.py",), ("/tmp/task.py",), ("app\\tasks.py",), (".env.py",),
                 ("app/queue.py",), ("https://example.com/app.py",)]
        for paths in cases:
            with self.subTest(paths=paths):
                self.assertEqual(project_graph(graph(), **(SCOPE | {"allowed_files": paths})),
                                 ("invalid_scope", []))
        self.assertEqual(project_graph(graph(), **(SCOPE | {"focus_files": ("privado/a.py",)})),
                         ("invalid_scope", []))

    def test_old_malformed_or_ambiguous_graph_is_not_used(self):
        self.assertEqual(project_graph(graph(built_at_commit="b" * 40), **SCOPE),
                         ("revision_mismatch", []))
        self.assertEqual(project_graph(graph(graph={"schema_version": True}), **SCOPE),
                         ("unsupported_graph", []))
        self.assertEqual(project_graph(graph(graph={}), **SCOPE), ("unsupported_graph", []))
        for raw in (b"[", b'{"graph":{},"graph":{}}', b'{"a": NaN}', b"\xff", b"x" * (8 * 1024 * 1024 + 1)):
            self.assertEqual(project_graph(raw, **SCOPE), ("invalid_graph", []))
        bad = graph([node("a", "app/tasks.py"), node("a", "privado/a.py"),
                     node("other", "app/queue.py"), node("bad-line", "app/tasks.py", "L-5")],
                    [link("a", "other")])
        self.assertEqual(project_graph(bad, **SCOPE), ("no_refs", []))

    def test_limit_determinism_and_anchor(self):
        nodes = [node("a", "app/tasks.py")] + [node(f"b{i}", "app/queue.py", f"L{i}") for i in range(1, 40)]
        links = [link("a", f"b{i}") for i in range(1, 40)]
        first = project_graph(graph(nodes, links), **SCOPE)
        self.assertEqual(first, project_graph(graph(nodes[::-1], links[::-1]), **SCOPE))
        self.assertEqual(first[1][0], {"file": "app/tasks.py", "line": 15})
        self.assertEqual(len(first[1]), 8)
        self.assertLessEqual(len(render(first[1])), MAX_REF_BYTES)

    def test_worker_preserves_notes_and_role_boundary(self):
        reviewer = worker_context(TASKS["revisar"], GUIDES, NOTES, graph(), **SCOPE)
        self.assertEqual(reviewer["guide_ids"], ["verificar"])
        self.assertEqual(reviewer["code_refs_status"], "ready")
        self.assertTrue(reviewer["notes"])
        self.assertLessEqual(len(render(reviewer)), MAX_BYTES)
        coordinator = replace(TASKS["revisar"], role="coordinacion")
        package = worker_context(coordinator, GUIDES, NOTES, b"no se analiza")
        self.assertNotIn("code_refs", package)

    def test_real_cli_reads_graph_only_for_review(self):
        entry = Path(__file__).with_name("graph_context_demo.py")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "graph.json"
            file.write_bytes(graph())
            args = ["--graph", str(file), "--revision", REVISION,
                    "--allow-file", "app/tasks.py", "--allow-file", "app/queue.py",
                    "--focus-file", "app/tasks.py"]
            result = subprocess.check_output([sys.executable, "-B", str(entry), "revisar", *args])
            self.assertEqual(json.loads(result)["code_refs_status"], "ready")
            self.assertNotIn(b"NO_COPIAR", result)
            file.unlink()
            result = subprocess.check_output([sys.executable, "-B", str(entry), "redactar", *args])
            self.assertNotIn("code_refs", json.loads(result))
