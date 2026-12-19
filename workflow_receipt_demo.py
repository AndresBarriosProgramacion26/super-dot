"""Prototipo offline: contexto aprobado y comprobantes de ingeniería."""
from collections import Counter
from dataclasses import dataclass
import json
import re

SKILLS = {"fix": "regresion", "feature": "comportamiento"}
SLUG = re.compile(r"[a-z][a-z0-9-]{0,39}")
REV = re.compile(r"[0-9a-f]{40}")
MAX_INPUTS = 64
MAX_NOTES = 3
MAX_SUMMARY_BYTES = 320


@dataclass(frozen=True)
class Note:
    space: str
    topic: str
    source: str
    revision: str
    summary: str


@dataclass(frozen=True)
class Proof:
    stage: str
    outcome: str
    actor: str
    head: str
    check: str
    space: str
    topic: str


def valid(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def check_scope(space, topic, kind):
    if (not valid(SLUG, space) or not valid(SLUG, topic)
            or not isinstance(kind, str) or kind not in SKILLS):
        raise ValueError("Espacio, tema o tipo no reconocido.")


def prepare(space, topic, kind, approved, notes):
    """La autorización exacta de fuentes viene del anfitrión del espacio."""
    check_scope(space, topic, kind)
    if len(approved) > MAX_INPUTS or len(notes) > MAX_INPUTS:
        raise ValueError("Demasiadas entradas.")
    counts = Counter(n.source for n in notes if n.space == space and n.topic == topic)
    chosen = []
    for n in notes:
        if (n.space != space or n.topic != topic or not valid(SLUG, n.source)
                or counts[n.source] != 1 or not valid(REV, n.revision)
                or approved.get(n.source) != n.revision
                or not isinstance(n.summary, str) or not n.summary.strip()
                or len(n.summary.encode("utf-8", errors="replace")) > MAX_SUMMARY_BYTES):
            continue
        chosen.append({"source": n.source, "revision": n.revision, "summary": n.summary})
    chosen = sorted(chosen, key=lambda n: n["source"])[:MAX_NOTES]
    return {
        "coordinator": {"space": space, "topic": topic, "kind": kind, "note_count": len(chosen)},
        "worker": {"skill": SKILLS[kind], "notes": chosen},
    }


def readiness(space, topic, kind, base, head, proofs):
    """Valida la forma, el orden y la revisión; no certifica ejecución real."""
    check_scope(space, topic, kind)
    expected = ("red", "green", "review", "smoke") if kind == "fix" else ("green", "review", "smoke")
    result = {"status": "waiting", "publishes": False}
    if (not valid(REV, base) or not valid(REV, head) or base == head
            or len(proofs) != len(expected)
            or tuple(p.stage for p in proofs) != expected):
        return result
    by_stage = {p.stage: p for p in proofs}
    for p in proofs:
        is_red = p.stage == "red"
        if (p.space != space or p.topic != topic or not valid(SLUG, p.actor)
                or not valid(SLUG, p.check) or p.head != (base if is_red else head)
                or p.outcome != ("fail" if is_red else "pass")):
            return result
    green, review = by_stage["green"], by_stage["review"]
    if review.actor == green.actor or (kind == "fix" and by_stage["red"].check != green.check):
        return result
    return {"status": "ready_for_human_review", "publishes": False}


def main():
    base, head = "a" * 40, "b" * 40
    ctx = prepare("demo", "agenda", "fix", {"manual": base},
                  [Note("demo", "agenda", "manual", base, "Probar sin información real.")])
    phases = [("red", "fail", "dev", base), ("green", "pass", "dev", head),
              ("review", "pass", "reviewer", head), ("smoke", "pass", "qa", head)]
    proofs = [Proof(stage, outcome, actor, rev, "agenda-test", "demo", "agenda")
              for stage, outcome, actor, rev in phases]
    print(json.dumps({"context": ctx, "readiness": readiness("demo", "agenda", "fix", base, head, proofs)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
