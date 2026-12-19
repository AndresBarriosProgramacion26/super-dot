"""Cola local de creación de pendientes con datos ficticios."""
import argparse
from contextlib import closing
import json
import re
import sqlite3
import unicodedata


class EventConflict(ValueError):
    """El identificador ya corresponde a otro título."""


def open_queue(path):
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = FULL")
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS queue_events (
                    sequence INTEGER PRIMARY KEY,
                    id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'done'))
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS queue_tasks (
                    event_id TEXT PRIMARY KEY NOT NULL REFERENCES queue_events(id),
                    title TEXT NOT NULL
                )
            """)
        return db
    except BaseException:
        db.close()
        raise


def submit(db, event_id, title):
    """Devuelve el estado confirmado en disco para un evento aceptado."""
    if not isinstance(event_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", event_id):
        raise ValueError("ID inválido (1 a 64 caracteres ASCII de letras, números, _ o -).")
    if (not isinstance(title, str) or not 1 <= len(title) <= 120 or not title.strip()
            or any(unicodedata.category(c) in {"Cc", "Cs"} for c in title)):
        raise ValueError("Título inválido (1 a 120 caracteres y sin controles).")

    with db:
        db.execute("BEGIN IMMEDIATE")
        stored = db.execute("SELECT title, status FROM queue_events WHERE id = ?", (event_id,)).fetchone()
        if stored is not None:
            if stored[0] != title:
                raise EventConflict("El ID ya corresponde a otro evento.")
            return stored[1]
        db.execute("INSERT INTO queue_events (id, title) VALUES (?, ?)", (event_id, title))
    return "pending"


def process_one(db):
    """Crea la tarea y termina su evento en la misma transacción."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        event = db.execute("""
            SELECT id, title FROM queue_events WHERE status = 'pending' ORDER BY sequence LIMIT 1
        """).fetchone()
        if event is None:
            return None
        db.execute("INSERT INTO queue_tasks (event_id, title) VALUES (?, ?)", event)
        db.execute("UPDATE queue_events SET status = 'done' WHERE id = ?", (event[0],))
    return event[0]


def list_tasks(db):
    return [{"id": event_id, "title": title} for event_id, title in db.execute(
        "SELECT event_id, title FROM queue_tasks ORDER BY rowid"
    )]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="Ruta a una base dedicada para la demo")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("submit", help="Guardar un evento")
    add.add_argument("id")
    add.add_argument("title")
    commands.add_parser("process", help="Procesar como máximo un evento pendiente")
    commands.add_parser("list", help="Listar las tareas creadas")
    args = parser.parse_args()
    try:
        with closing(open_queue(args.db)) as db:
            if args.command == "submit":
                result = {"status": submit(db, args.id, args.title)}
            elif args.command == "process":
                result = {"processed": process_one(db)}
            else:
                result = list_tasks(db)
    except EventConflict as error:
        parser.exit(3, str(error) + "\n")
    except ValueError as error:
        parser.error(str(error))
    except sqlite3.Error:
        parser.exit(1, "No se pudo acceder a la cola local.\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
