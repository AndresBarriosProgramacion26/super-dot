"""Vista previa local de referencias de código desde un graph.json de Graphify."""

import argparse
from collections import Counter
import json
import re

from context_demo import GUIDES, MAX_BYTES, NOTES, TASKS, prepare_context, render


MAX_GRAPH_BYTES = 8 * 1024 * 1024
MAX_NODES = 25000
MAX_LINKS = 60000
MAX_FILES = 256
MAX_REFS = 8
MAX_REF_BYTES = 768
MAX_FOCUS = 4
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}")
COMMIT = re.compile(r"[0-9a-f]{40}")
LOCATION = re.compile(r"L([1-9][0-9]{0,6})")
SYMBOL_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:/()-]{0,159}")
CODE_SUFFIXES = frozenset({
    "py", "js", "ts", "jsx", "tsx", "mjs", "cjs", "go", "rs", "java", "cs",
    "c", "cpp", "h", "hpp", "rb", "php", "swift", "kt",
})


def code_path(value):
    return (isinstance(value, str) and 0 < len(value) <= 160
            and value.rpartition(".")[2] in CODE_SUFFIXES
            and all(PART.fullmatch(part) and not part.endswith(".")
                    for part in value.split("/")))


def _no_duplicate_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Claves duplicadas.")
    return result


def _invalid_constant(_):
    raise ValueError("Constante JSON no válida.")


def project_graph(raw, *, revision, allowed_files, focus_files):
    """Los permisos, el foco y la revisión vienen del anfitrión, no del grafo."""
    if (not isinstance(revision, str) or not COMMIT.fullmatch(revision)
            or not 0 < len(allowed_files) <= MAX_FILES
            or not 0 < len(focus_files) <= MAX_FOCUS
            or not all(code_path(path) for path in (*allowed_files, *focus_files))
            or not set(focus_files) <= set(allowed_files)):
        return "invalid_scope", []
    if not isinstance(raw, bytes) or len(raw) > MAX_GRAPH_BYTES:
        return "invalid_graph", []
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys,
                          parse_constant=_invalid_constant)
    except (UnicodeError, ValueError, RecursionError):
        return "invalid_graph", []
    if not isinstance(data, dict) or not isinstance(data.get("graph"), dict):
        return "invalid_graph", []
    schema = data["graph"].get("schema_version")
    if type(schema) is not int or schema != 1:
        return "unsupported_graph", []
    if data.get("built_at_commit") != revision:
        return "revision_mismatch", []
    nodes, links = data.get("nodes"), data.get("links")
    if (not isinstance(nodes, list) or not isinstance(links, list)
            or len(nodes) > MAX_NODES or len(links) > MAX_LINKS):
        return "invalid_graph", []

    approved = set(allowed_files)
    focus = set(focus_files)
    index = {}
    counts = Counter()
    for node in nodes:
        if not isinstance(node, dict):
            continue
        key = node.get("id")
        if not isinstance(key, str) or not SYMBOL_ID.fullmatch(key):
            continue
        counts[key] += 1
        path = node.get("source_file")
        line = node.get("source_location")
        match = LOCATION.fullmatch(line) if isinstance(line, str) else None
        if isinstance(path, str) and path in approved and match:
            index[key] = (path, int(match[1]))
    index = {key: ref for key, ref in index.items() if counts[key] == 1}
    seeds = {key for key, (path, _) in index.items() if path in focus}
    if not seeds:
        return "no_refs", []

    # Solo relaciones explícitas de un paso. No se cruza un archivo no autorizado.
    positions = set()
    for link in links:
        if not isinstance(link, dict) or link.get("confidence") != "EXTRACTED":
            continue
        source, target = link.get("source"), link.get("target")
        if (not isinstance(source, str) or not isinstance(target, str)
                or source not in index or target not in index):
            continue
        if source in seeds:
            positions.add((1, *index[source]))
            positions.add((0 if target not in seeds else 1, *index[target]))
        elif target in seeds:
            positions.add((1, *index[target]))
            positions.add((0, *index[source]))
    if not positions:
        positions = {(1, *index[key]) for key in seeds}
    # Conserva una referencia del foco aunque los vecinos llenen el presupuesto.
    anchor = min((ref for ref in positions if ref[0] == 1), default=None)
    ordered = ([anchor] if anchor else []) + sorted(positions - {anchor})
    refs = []
    for _, file, line in ordered:
        hint = {"file": file, "line": line}
        if hint in refs:
            continue
        if (len(refs) >= MAX_REFS or len(render([*refs, hint])) > MAX_REF_BYTES):
            break
        refs.append(hint)
    return ("ready", refs) if refs else ("no_refs", [])


def worker_context(task, guides, notes, graph_bytes=None, **scope):
    """El coordinador y otros roles conservan su paquete normal, sin grafo."""
    package = prepare_context(task, guides, notes)
    if task.role != "revision" or graph_bytes is None:
        return package
    status, refs = project_graph(graph_bytes, **scope)
    package["code_refs_status"] = status
    package["code_refs"] = refs
    while refs and len(render(package)) > MAX_BYTES:
        refs.pop()
    if status == "ready" and not refs:
        package["code_refs_status"] = "no_budget"
    if len(render(package)) > MAX_BYTES:
        package.pop("code_refs")
        package.pop("code_refs_status")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("microtarea", choices=tuple(TASKS))
    parser.add_argument("--graph", help="Archivo local aprobado de antemano por el anfitrión.")
    parser.add_argument("--revision", help="Commit exacto verificado por el anfitrión.")
    parser.add_argument("--allow-file", action="append", default=[])
    parser.add_argument("--focus-file", action="append", default=[])
    args = parser.parse_args()
    task = TASKS[args.microtarea]
    raw = None
    if args.graph and task.role == "revision":
        if not args.revision or not args.allow_file or not args.focus_file:
            parser.error("Con un grafo se requieren revisión, archivos permitidos y foco.")
        try:
            with open(args.graph, "rb") as file:
                raw = file.read(MAX_GRAPH_BYTES + 1)
        except OSError:
            parser.exit(2, "No se pudo leer el grafo autorizado.\n")
    package = worker_context(task, GUIDES, NOTES, raw, revision=args.revision,
                             allowed_files=args.allow_file, focus_files=args.focus_file)
    print(render(package), end="")


if __name__ == "__main__":
    main()
