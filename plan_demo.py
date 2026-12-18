"""Valida un plan local de ejemplo sin ejecutar tareas."""
import argparse
from graphlib import CycleError, TopologicalSorter
import json
import re
import sys

MAX_BYTES = 16384
MAX_TASKS = 32
MAX_DEPS = 8
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
DEMO = {"tasks": [
    {"id": "comprobar", "needs": ["preparar"]},
    {"id": "documentar", "needs": ["preparar"]},
    {"id": "preparar", "needs": []},
    {"id": "revisar", "needs": ["comprobar", "documentar"]},
]}


class PlanError(ValueError):
    """El plan no puede convertirse en una vista previa."""


def _valid_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise PlanError("campo_duplicado")
        obj[key] = value
    return obj


def _reject_number(_token):
    # The format has no numbers; avoid large integer conversion at the parser.
    raise PlanError("formato_invalido")


def read_plan(raw):
    if len(raw) > MAX_BYTES:
        raise PlanError("plan_demasiado_grande")
    try:
        return json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_int=_reject_number, parse_float=_reject_number, parse_constant=_reject_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise PlanError("json_invalido") from None


def preview_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {"tasks"}:
        raise PlanError("formato_invalido")
    tasks = plan["tasks"]
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= MAX_TASKS:
        raise PlanError("cantidad_de_tareas_invalida")
    graph = {}
    for entry in tasks:
        if not isinstance(entry, dict) or set(entry) != {"id", "needs"}:
            raise PlanError("formato_invalido")
        task = entry["id"]
        if not _valid_id(task):
            raise PlanError("id_invalido")
        if task in graph:
            raise PlanError("tarea_duplicada")
        deps = entry["needs"]
        if (not isinstance(deps, list) or len(deps) > MAX_DEPS
                or any(not _valid_id(ref) for ref in deps)):
            raise PlanError("dependencias_invalidas")
        if len(set(deps)) != len(deps):
            raise PlanError("dependencia_duplicada")
        graph[task] = tuple(deps)
    if any(ref not in graph for deps in graph.values() for ref in deps):
        raise PlanError("dependencia_desconocida")
    sorter = TopologicalSorter(graph)
    try:
        sorter.prepare()
    except CycleError:
        raise PlanError("ciclo_de_dependencias") from None
    stages = []
    while sorter.is_active():
        stage = sorted(sorter.get_ready())
        stages.append(stage)
        sorter.done(*stage)
    return {"mode": "preview", "stages": stages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Usar un plan de fábrica")
    args = parser.parse_args()
    try:
        plan = DEMO if args.demo else read_plan(sys.stdin.buffer.read(MAX_BYTES + 1))
        result = preview_plan(plan)
    except PlanError as err:
        print(json.dumps({"error": str(err)}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
