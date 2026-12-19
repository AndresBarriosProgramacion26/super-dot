"""Construye un paquete previo de contexto con fixtures offline de Super Dot."""
import argparse
from dataclasses import dataclass
import json
import re
from uuid import uuid4


MAX_RECORDS = 32
MAX_SELECTED = 4
MAX_BYTES = 4096


@dataclass(frozen=True)
class Task:
    space: str
    task: str
    role: str
    requested: tuple[str, ...]
    allowed: tuple[str, ...]


@dataclass(frozen=True)
class Guide:
    space: str
    id: str
    approved: bool


@dataclass(frozen=True)
class Note:
    space: str
    id: str
    approved: bool
    title: str
    summary: str


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", value)


def fits_text(value, size):
    return (isinstance(value, str) and 0 < len(value) <= size
            and bool(value.strip()) and len(json.dumps(value, ensure_ascii=True)) <= size)


def render(package):
    return json.dumps(package, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"


def _approval_conflicts(records, space):
    approved, withheld = set(), set()
    for record in records:
        if record.space == space and valid_id(record.id):
            (approved if record.approved is True else withheld).add(record.id)
    return approved & withheld


def prepare_context(task, guides, notes):
    """Los tres argumentos deben proceder de configuración local de confianza."""
    if (not all(valid_id(i) for i in (task.space, task.task, task.role))
            or any(len(ids) > MAX_RECORDS or not all(valid_id(i) for i in ids)
                   for ids in (task.requested, task.allowed))
            or len(guides) > MAX_RECORDS or len(notes) > MAX_RECORDS):
        raise ValueError("Configuración fuera de los límites de la demo.")

    reasons = dict(other_space=0, unapproved=0, not_allowed=0, unavailable=0,
                   duplicate=0, invalid_record=0, selection_limit=0, approval_conflict=0)
    guide_conflicts = _approval_conflicts(guides, task.space)
    note_conflicts = _approval_conflicts(notes, task.space)
    approved_guides = {guide.id for guide in guides
                       if guide.space == task.space and guide.approved is True}
    seen = set()
    chosen_guides = []
    for guide_id in task.requested:
        if guide_id in seen:
            reasons["duplicate"] += 1
        elif guide_id not in task.allowed:
            reasons["not_allowed"] += 1
        elif guide_id in guide_conflicts:
            reasons["approval_conflict"] += 1
        elif guide_id not in approved_guides:
            reasons["unavailable"] += 1
        elif len(chosen_guides) >= MAX_SELECTED:
            reasons["selection_limit"] += 1
        else:
            chosen_guides.append(guide_id)
        seen.add(guide_id)

    chosen_notes = []
    seen.clear()
    conflicts_counted = set()
    for note in notes:
        if note.space != task.space:
            reasons["other_space"] += 1
        elif valid_id(note.id) and note.id in note_conflicts:
            if note.id not in conflicts_counted:
                reasons["approval_conflict"] += 1
                conflicts_counted.add(note.id)
        elif note.approved is not True:
            reasons["unapproved"] += 1
        elif not valid_id(note.id) or not fits_text(note.title, 128) or not fits_text(note.summary, 384):
            reasons["invalid_record"] += 1
        elif note.id in seen:
            reasons["duplicate"] += 1
        else:
            seen.add(note.id)
            if len(chosen_notes) >= MAX_SELECTED:
                reasons["selection_limit"] += 1
            else:
                chosen_notes.append({"title": note.title, "summary": note.summary})

    package = {
        "attempt_id": str(uuid4()),
        "space": task.space,
        "task": task.task,
        "role": task.role,
        "guide_ids": chosen_guides,
        "notes": chosen_notes,
        "excluded": {reason: count for reason, count in reasons.items() if count},
    }
    if len(render(package).encode("ascii")) > MAX_BYTES:
        raise ValueError("Paquete fuera del límite de bytes.")
    return package


TASKS = {
    "revisar": Task("taller", "revisar", "revision", ("verificar", "fusionar"), ("verificar",)),
    "redactar": Task("aula", "redactar", "redaccion", ("redactar",), ("redactar",)),
}
GUIDES = (Guide("taller", "verificar", True), Guide("taller", "fusionar", True),
          Guide("aula", "redactar", True))
NOTES = (Note("taller", "datos", True, "Datos de prueba", "Usar pendientes ficticios."),
         Note("aula", "audiencia", True, "Lectores", "Escribir para el grupo de práctica."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("microtarea", help="Fixture de fábrica: revisar o redactar")
    args = parser.parse_args()
    task = TASKS.get(args.microtarea)
    if task is None:
        parser.error("Microtarea de demostración desconocida.")
    print(render(prepare_context(task, GUIDES, NOTES)), end="")


if __name__ == "__main__":
    main()
