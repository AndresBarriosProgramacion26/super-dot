"""Super Dot: asistente personal local sin dependencias externas."""
import hashlib
import json
import math
import mimetypes
import os
import re
import socket
import ssl
import tempfile
import threading
import time
import uuid
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


from browser_demo import BrowserDemo
from reminder_schedule import first_occurrence, next_occurrence

BROWSER_DEMO_ROOT = "/api/browser-demo"
BROWSER_DEMO_ROUTES = {BROWSER_DEMO_ROOT + "/" + step for step in ("open", "close-tab", "close-session")}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def providers(env):
    return [
        dict(id="demo", label="Demo sin API", enabled=True, model="Reglas locales"),
        dict(id="ollama", label="Ollama", enabled=bool(env.get("SUPERDOT_OLLAMA_MODEL")), model=env.get("SUPERDOT_OLLAMA_MODEL", "")),
        dict(id="gemini", label="Gemini", enabled=all(env.get(k) for k in ("SUPERDOT_GEMINI_MODEL", "SUPERDOT_GEMINI_KEY")), model=env.get("SUPERDOT_GEMINI_MODEL", "")),
        dict(id="api", label="API compatible con OpenAI", enabled=all(env.get(k) for k in ("SUPERDOT_API_MODEL", "SUPERDOT_API_BASE_URL", "SUPERDOT_API_KEY")), model=env.get("SUPERDOT_API_MODEL", "")),
    ]


def infer(provider, history, env):
    if provider == "demo":
        return "Modo demo: tu mensaje quedó guardado. No se usó un modelo de IA. Para usar uno, configura Ollama o una API compatible."
    chosen = next((p for p in providers(env) if p["id"] == provider and p["enabled"]), None)
    if not chosen:
        raise ValueError("El proveedor no está configurado.")
    ollama = provider == "ollama"
    if ollama:
        base = env.get("SUPERDOT_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    elif provider == "gemini":
        base = "https://generativelanguage.googleapis.com/v1beta/openai"
    else:
        base = env["SUPERDOT_API_BASE_URL"]
    target = urlsplit(base)
    loopback = target.hostname in ("localhost", "127.0.0.1", "::1")
    if (target.scheme not in ("http", "https") or not target.hostname or target.username is not None or target.password is not None or target.query or target.fragment or (target.scheme == "http" and not loopback) or (ollama and not loopback)):
        raise RuntimeError("URL de proveedor inválida.")
    path = "/api/chat" if ollama else "/chat/completions"
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if not ollama:
        headers["Authorization"] = "Bearer " + env["SUPERDOT_GEMINI_KEY" if provider == "gemini" else "SUPERDOT_API_KEY"]
    messages = [{key: row[key] for key in ("role", "content")} for row in history[-20:]]
    req = Request(base.rstrip("/") + path, json.dumps({"model": chosen["model"], "messages": messages, "stream": False}).encode(), headers=headers)
    try:
        with build_opener(NoRedirect(), ProxyHandler({})).open(req, timeout=25) as response:
            raw = response.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError()
        body = json.loads(raw)
        result = body["message"]["content"] if ollama else body["choices"][0]["message"]["content"]
        if not isinstance(result, str) or not result.strip():
            raise ValueError()
        return result[:12000]
    except Exception as exc:
        raise RuntimeError("El proveedor no respondió con contenido válido. Revisa la configuración y vuelve a intentar.") from exc


TASK_PRIORITIES = ("high", "normal", "low")


def export_snapshot(data):
    def select_fields(row, fields):
        return {key: row[key] for key, kind in fields.items() if type(row.get(key)) is kind}

    return {
        "schema_version": 1,
        "messages": [
            select_fields(row, {"provider": str, "role": str, "content": str})
            for row in data["messages"]
        ],
        "tasks": [
            {**select_fields(row, {"id": str, "title": str, "due": str, "done": bool, "created": str}),
             **({"priority": row["priority"]} if row.get("priority") in TASK_PRIORITIES else {})}
            for row in data["tasks"]
        ],
    }


def utc_instant(value):
    if not isinstance(value, str) or len(value) > 35 or "T" not in value or not value.endswith("Z"):
        raise ValueError("Usa una fecha y hora válida.")
    return datetime.fromisoformat(value[:-1] + "+00:00")


REMINDER_RECEIPT_LIMIT = 10


def reminder_receipts(job):
    if "receipts" in job:
        return job["receipts"]
    # Old state only retained the last observed pair; the current due is unrelated.
    scheduled, delivered = job.get("last_scheduled_due"), job.get("delivered_at")
    try:
        utc_instant(scheduled)
        utc_instant(delivered)
    except ValueError:
        return []
    return [{"scheduled_due": scheduled, "delivered_at": delivered}]


RESTORE_REQUEST_LIMIT = 16 * 1024 * 1024 + 1024
MEMORY_NOTES_ROUTE = "/api/memory-notes"
MEMORY_NOTE_MUTATIONS = {MEMORY_NOTES_ROUTE, MEMORY_NOTES_ROUTE + "/delete"}
MEMORY_NOTE_LIMIT = 100

RESTORE_ROUTES = {"/api/restore/preview", "/api/restore/apply"}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def validate_backup(backup):
    def text(value, limit, *, empty=False):
        return isinstance(value, str) and len(value) <= limit and (empty or bool(value.strip()))

    if not isinstance(backup, dict) or set(backup) != {"schema_version", "messages", "tasks"}:
        raise ValueError("El archivo no tiene el formato de una copia de Super Dot.")
    if type(backup["schema_version"]) is not int or backup["schema_version"] != 1:
        raise ValueError("Esta versión de copia no es compatible.")
    messages, tasks = backup["messages"], backup["tasks"]
    if not isinstance(messages, list) or len(messages) > 200 or not isinstance(tasks, list) or len(tasks) > 500:
        raise ValueError("La copia supera los límites de mensajes o pendientes.")
    known_providers = {provider["id"] for provider in providers({})}
    ids = set()
    for message in messages:
        if (not isinstance(message, dict) or set(message) != {"provider", "role", "content"} or
                not isinstance(message["provider"], str) or message["provider"] not in known_providers or
                message["role"] not in ("user", "assistant") or
                not text(message["content"], 2000 if message["role"] == "user" else 12000)):
            raise ValueError("Hay un mensaje inválido en la copia.")
    for task in tasks:
        if (not isinstance(task, dict) or not {"id", "title", "due", "done"} <= set(task) or
                set(task) - {"id", "title", "due", "done", "created", "priority"} or
                not text(task["id"], 120) or any(ord(c) < 32 for c in task["id"]) or task["id"] in ids or
                not text(task["title"], 120) or type(task["done"]) is not bool):
            raise ValueError("Hay un pendiente inválido o repetido en la copia.")
        if task.get("priority", "normal") not in TASK_PRIORITIES:
            raise ValueError("Hay una prioridad inválida en los pendientes de la copia.")
        ids.add(task["id"])
        try:
            if task["due"] != "":
                utc_instant(task["due"])
            if "created" in task and task["created"] != "":
                utc_instant(task["created"])
        except ValueError:
            raise ValueError("Hay una fecha inválida en los pendientes de la copia.") from None
    try:
        canonical_json(backup)
    except UnicodeError:
        raise ValueError("La copia contiene texto que no se puede leer como UTF-8.") from None
    return backup


YOUTUBE_ROUTE = "/api/tools/youtube"
YOUTUBE_ENDPOINT = "https://youtube.googleapis.com/youtube/v3/channels"
YOUTUBE_HANDLE = re.compile(r"@[^\W_](?:[\w.·-]{1,28})[^\W_]")
YOUTUBE_CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}")
YOUTUBE_RESPONSE_LIMIT = 65536
YOUTUBE_DEMO_CHANNEL = {"id": "UC" + "0" * 22, "snippet": {"title": "Canal ficticio de Super Dot"}}


def read_youtube_channel(handle, key):
    query = urlencode({"part": "snippet", "forHandle": handle, "fields": "items(id,snippet(title))"})
    request = Request(YOUTUBE_ENDPOINT + "?" + query,
                      headers={"Accept": "application/json", "X-Goog-Api-Key": key})
    try:
        with build_opener(NoRedirect(), ProxyHandler({})).open(request, timeout=5) as response:
            raw = response.read(YOUTUBE_RESPONSE_LIMIT + 1)
        if len(raw) > YOUTUBE_RESPONSE_LIMIT:
            raise ValueError()
        return json.loads(raw)
    except HTTPError as exc:
        with exc:
            if exc.code in {403, 429}:
                raise RuntimeError("YouTube limitó o rechazó la consulta.") from None
            raise RuntimeError("YouTube no pudo responder a la consulta.") from None
    except (OSError, ValueError, RecursionError, HTTPException):
        raise RuntimeError("No fue posible leer la respuesta de YouTube.") from None


def youtube_result(payload, key):
    items = payload.get("items") if isinstance(payload, dict) else None
    if isinstance(items, list) and not items:
        return None
    if isinstance(items, list) and len(items) == 1 and isinstance(items[0], dict):
        channel = items[0]
        channel_id, snippet = channel.get("id"), channel.get("snippet")
        name = snippet.get("title") if isinstance(snippet, dict) else None
        if (isinstance(channel_id, str) and YOUTUBE_CHANNEL_ID.fullmatch(channel_id)
                and isinstance(name, str) and name.strip() and len(name) <= 100 and name.isprintable()
                and (not key or (key not in name and key not in channel_id))):
            return {"name": name, "id": channel_id, "url": "https://www.youtube.com/channel/" + channel_id}
    raise RuntimeError("YouTube devolvió un canal con datos no válidos.")


DISCORD_ROUTE = "/api/tools/discord"
DISCORD_ENDPOINT = "https://discord.com/api/v10/channels/"
DISCORD_GUILD_CHANNEL_TYPES = {0, 2, 4, 5, 13, 15, 16}
DISCORD_RESPONSE_LIMIT = 65536
DISCORD_DEMO_ID = "123456789012345678"


def valid_discord_id(value):
    return (isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,19}", value)
            and int(value) <= (1 << 64) - 1)


def read_discord_channel(channel_id, token):
    request = Request(DISCORD_ENDPOINT + channel_id, headers={
        "Authorization": "Bot " + token, "Accept": "application/json", "User-Agent": "DiscordBot (https://github.com/AndresBarriosProgramacion26/super-dot, 1.0)",
    }, method="GET")
    try:
        with build_opener(NoRedirect(), ProxyHandler({})).open(request, timeout=5) as response:
            raw = response.read(DISCORD_RESPONSE_LIMIT + 1)
        if len(raw) > DISCORD_RESPONSE_LIMIT:
            raise ValueError()
        data = json.loads(raw)
    except HTTPError as exc:
        with exc:
            if exc.code in {401, 403, 404, 429}:
                raise RuntimeError("Discord rechazó o limitó la consulta del canal.") from None
            raise RuntimeError("Discord no pudo responder a la consulta.") from None
    except (OSError, HTTPException, ValueError, RecursionError):
        raise RuntimeError("No fue posible leer la respuesta de Discord.") from None

    if isinstance(data, dict) and data.get("id") == channel_id and valid_discord_id(data.get("guild_id")):
        name, kind = data.get("name"), data.get("type")
        if (isinstance(name, str) and name.strip() and len(name) <= 100 and name.isprintable()
                and token not in name and type(kind) is int and kind in DISCORD_GUILD_CHANNEL_TYPES):
            return {"name": name, "id": channel_id, "type": kind}
    raise RuntimeError("Discord devolvió datos inesperados para un canal de servidor.")


CONNECTOR_DRAFT_ROOT = "/api/connector-drafts"
CONNECTOR_DRAFT_ROUTES = {CONNECTOR_DRAFT_ROOT + "/" + action
                          for action in ("preview", "create", "edit", "approve", "revoke")}
CONNECTOR_DEMO = {
    "provider": "Agenda Demo",
    "verification": "fixture_local",
    "source": {"title": "Especificación ficticia de Agenda Demo", "version": 1,
               "url": "https://docs.agenda-demo.example/v1/conector"},
    "domains": ["api.agenda-demo.example"],
    "operations": [
        {"id": "list_events", "label": "Listar eventos ficticios", "permission": "events:read"},
        {"id": "check_availability", "label": "Consultar disponibilidad ficticia", "permission": "availability:read"},
    ],
}


GITHUB_PUBLIC_STUDY = {
    "provider": "GitHub público",
    "verification": "official_docs_reviewed",
    "source": {"title": "Ficha de GitHub Docs", "version": 1, "reviewed_on": "2026-12-17"},
    "domains": ["api.github.com"],
    "operations": [
        {"id": "public_metadata", "label": "Leer metadatos de un repositorio público",
         "permission": "Lectura pública sin credenciales", "endpoint": "GET /repos/{owner}/{repo}",
         "evidence": "https://docs.github.com/en/rest/repos/repos#get-a-repository"},
        {"id": "public_readme", "label": "Leer el README de un repositorio público",
         "permission": "Lectura pública sin credenciales", "endpoint": "GET /repos/{owner}/{repo}/readme",
         "evidence": "https://docs.github.com/en/rest/repos/contents#get-a-repository-readme"},
    ],
}
CONNECTOR_STUDY_INDEX = (CONNECTOR_DEMO, GITHUB_PUBLIC_STUDY)


def find_connector_study(reference):
    reference = reference.strip()
    for manifest in CONNECTOR_STUDY_INDEX:
        urls = [operation.get("evidence") for operation in manifest["operations"]]
        urls.append(manifest["source"].get("url"))
        if reference.casefold() == manifest["provider"].casefold() or reference in urls:
            return manifest
    return None


def connector_scope(value, manifest):
    valid = [operation["id"] for operation in manifest["operations"]]
    if (not isinstance(value, list) or len(value) > len(valid)
            or any(not isinstance(item, str) or item not in valid for item in value)
            or len(set(value)) != len(value)):
        raise ValueError("Selecciona solo actividades rutinarias del catálogo local.")
    return [item for item in valid if item in value]


GITHUB_DEVICE_ROUTES = {"/api/github-account/" + action for action in ("start", "poll", "disconnect")}
GITHUB_READ_ROUTES = {"/api/github-account/installations", "/api/github-account/repositories"}
GITHUB_INSTALLATIONS_URL = "https://api.github.com/user/installations"
GITHUB_PAGE_SIZE = 25


def valid_github_id(value):
    return type(value) is int and 0 < value <= (1 << 53) - 1


def github_first_page(data, key):
    rows, total = data.get(key), data.get("total_count")
    if (not isinstance(rows, list) or len(rows) > GITHUB_PAGE_SIZE
            or type(total) is not int or total < len(rows)
            or not all(isinstance(row, dict) for row in rows)):
        raise ValueError("GitHub devolvió un listado inesperado.")
    return rows, total > len(rows)
GITHUB_DEVICE_URL = "https://github.com/login/device/code"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_IDENTITY_URL = "https://api.github.com/user"
GITHUB_ACTIVATION_URL = "https://github.com/login/device"


def github_account_request(url, form=None, token=None):
    headers = {"Accept": "application/json", "User-Agent": "SuperDot-local"}
    if token is not None:
        headers.update(Authorization="Bearer " + token, Accept="application/vnd.github+json")
    body = urlencode(form).encode("ascii") if form is not None else None
    try:
        with build_opener(NoRedirect(), ProxyHandler({})).open(Request(url, body, headers), timeout=5) as reply:
            raw = reply.read(65537)
        if len(raw) > 65536:
            raise ValueError()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except HTTPError as error:
        error.close()
    except (OSError, ValueError, HTTPException, RecursionError):
        pass
    raise ValueError("GitHub no pudo completar la solicitud.")


def github_secret(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,512}", value)


class GitHubAccount:
    """One volatile local session, shared by this server's loopback tabs."""
    def __init__(self, client_id, now):
        self.client_id = client_id if re.fullmatch(r"[A-Za-z0-9]{10,80}", client_id) else ""
        self.now = now
        self.lock = threading.Lock()
        self.next_start = 0
        self.session = {"status": "disconnected"}

    def _snapshot(self):
        session = self.session
        if "expires" in session and self.now() >= session["expires"]:
            self.session = session = {"status": "expired"}
        result = {"enabled": bool(self.client_id), "status": session["status"]}
        if "expires" in session:
            result["expires_in"] = max(1, math.ceil(session["expires"] - self.now()))
        if session["status"] == "pending":
            result.update(user_code=session["user_code"], activation_url=GITHUB_ACTIVATION_URL,
                          retry_in=max(0, math.ceil(session["poll_at"] - self.now())))
        for key in ("login", "message"):
            if key in session:
                result[key] = session[key]
        return result

    def status(self):
        with self.lock:
            return self._snapshot()

    def action(self, action):
        with self.lock:
            status = self._snapshot()["status"]
            try:
                if action == "disconnect":
                    self.session = {"status": "disconnected"}
                elif action == "start" and self.client_id and status not in {"pending", "connected"}:
                    if self.now() < self.next_start:
                        return {**self._snapshot(), "message": "Espera unos segundos antes de iniciar otra conexión."}
                    self.next_start = self.now() + 5
                    self._start()
                elif action == "poll" and status == "pending" and self.now() >= self.session["poll_at"]:
                    self._poll()
            except ValueError:
                self.session = {"status": "error", "message": "No se pudo completar la autorización en GitHub."}
            return self._snapshot()

    def _start(self):
        data = github_account_request(GITHUB_DEVICE_URL, {"client_id": self.client_id})
        device_code, user_code = data.get("device_code"), data.get("user_code")
        interval, lifetime = data.get("interval"), data.get("expires_in")
        if (not github_secret(device_code) or not isinstance(user_code, str)
                or not re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", user_code)
                or user_code == device_code or type(interval) is not int or not 1 <= interval <= 900
                or type(lifetime) is not int or not 1 <= lifetime <= 1800):
            raise ValueError()
        now = self.now()
        self.session = {"status": "pending", "device_code": device_code, "user_code": user_code,
                        "interval": interval, "poll_at": now + interval, "expires": now + lifetime}

    def _poll(self):
        session = self.session
        data = github_account_request(GITHUB_TOKEN_URL, {
            "client_id": self.client_id, "device_code": session["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        })
        if self.now() >= session["expires"] or data.get("error") == "expired_token":
            self.session = {"status": "expired"}
            return
        error = data.get("error")
        if error in ("authorization_pending", "slow_down"):
            if error == "slow_down":
                interval = data.get("interval")
                session["interval"] = max(session["interval"] + 5, interval if type(interval) is int else 0)
            session["poll_at"] = self.now() + min(session["interval"], 1801)
            return
        token, lifetime = data.get("access_token"), data.get("expires_in", 28800)
        if (error is not None or not github_secret(token) or data.get("token_type") != "bearer"
                or type(lifetime) is not int or lifetime <= 0):
            raise ValueError()
        expires = self.now() + min(lifetime, 28800)
        identity = github_account_request(GITHUB_IDENTITY_URL, token=token)
        login = identity.get("login")
        if (not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", login)
                or token in login or session["device_code"] in login
                or (github_secret(data.get("refresh_token")) and data["refresh_token"] in login)):
            raise ValueError()
        self.session = {"status": "connected", "login": login, "token": token, "expires": expires,
                        "user_id": identity.get("id")}

    def read_access(self, installation_id=None):
        with self.lock:
            self._require_connected()
            session = self.session
            if not valid_github_id(session["user_id"]):
                raise ValueError("GitHub no devolvió un ID de cuenta verificable. Vuelve a conectar.")
            suffix = f"?per_page={GITHUB_PAGE_SIZE}&page=1"
            data = github_account_request(GITHUB_INSTALLATIONS_URL + suffix, token=session["token"])
            self._require_connected()
            rows, truncated = github_first_page(data, "installations")
            installations = []
            for row in rows:
                account = row.get("account")
                if not isinstance(account, dict) or account.get("type") != "User":
                    continue
                if not self._owns(account):
                    continue
                selection = row.get("repository_selection")
                if (not valid_github_id(row.get("id")) or "suspended_at" not in row
                        or row["suspended_at"] is not None or selection not in ("all", "selected")):
                    continue
                installations.append({"id": row["id"], "account": session["login"], "type": "User",
                                      "selection": selection, "status": "active"})
            if installation_id is None:
                return {"installations": installations, "truncated": truncated}
            if not any(row["id"] == installation_id for row in installations):
                raise ValueError("La instalación no es personal, activa y accesible en la primera página.")
            data = github_account_request(
                f"{GITHUB_INSTALLATIONS_URL}/{installation_id}/repositories{suffix}", token=session["token"]
            )
            self._require_connected()
            rows, truncated = github_first_page(data, "repositories")
            repositories = []
            for row in rows:
                if not self._owns(row.get("owner")):
                    continue
                name = validate_repository(row.get("full_name"))
                visibility = row.get("visibility")
                if (name.split("/")[0].lower() != session["login"].lower()
                        or visibility not in ("public", "private", "internal") or session["token"] in name):
                    continue
                repositories.append({"name": name, "visibility": visibility})
            return {"repositories": repositories, "truncated": truncated}

    def _require_connected(self):
        if self._snapshot()["status"] != "connected":
            raise ValueError("Conecta una cuenta vigente de GitHub antes de consultar.")

    def _owns(self, account):
        return (isinstance(account, dict) and valid_github_id(account.get("id"))
                and account["id"] == self.session["user_id"] and isinstance(account.get("login"), str)
                and account["login"].lower() == self.session["login"].lower())


GITHUB_TOOL = "github.repo.inspect.v1"
REPOSITORY_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/[A-Za-z0-9_.-]{1,100}")


GUIDE_STEPS = ("consultar", "revisar-rama", "revisar-estrellas")
GUIDE_ROUTES = {"/api/tools/github", "/api/tool-guides", "/api/tool-guides/edit", "/api/tool-guides/remove"}


def versioned_guide(guide):
    return {
        "schema_version": 1, "title": guide["repository"][:100], "steps": list(GUIDE_STEPS),
        "criterion": "El repositorio público coincide con el esperado.", **guide,
    }


def guide_procedure(request):
    title, steps, criterion = (request.get(key) for key in ("title", "steps", "criterion"))
    for value, limit in ((title, 100), (criterion, 240)):
        if (not isinstance(value, str) or not value.strip() or len(value) > limit
                or not value.isprintable()):
            raise ValueError("Indica un título de hasta 100 caracteres y un criterio de hasta 240.")
    if (not isinstance(steps, list) or not steps or len(steps) > len(GUIDE_STEPS)
            or steps != [step for step in GUIDE_STEPS if step in steps] or steps[0] != "consultar"):
        raise ValueError("Selecciona pasos del catálogo en el orden indicado, empezando por Consultar.")
    return {"title": title.strip(), "steps": steps, "criterion": criterion.strip()}


def validate_repository(value):
    if not isinstance(value, str) or not REPOSITORY_NAME.fullmatch(value) or value.split("/")[1] in {".", ".."}:
        raise ValueError("Usa el formato propietario/repositorio de GitHub, sin enlaces ni claves.")
    return value


PUBLIC_SEARCH_ROUTE = "/api/tools/public-search"
PUBLIC_SEARCH_SOURCES = {
    "wikipedia": ("Wikipedia en español", "https://es.wikipedia.org"),
    "wikivoyage": ("Wikivoyage en español", "https://es.wikivoyage.org"),
}
SEARCH_MAX_RESULTS = 5
SEARCH_MAX_BYTES = 65536
SEARCH_DEMO = (
    {"title": "Jardín de las nubes (ficticio)", "excerpt": "Mirador imaginario con un sendero entre helechos."},
    {"title": "Biblioteca del río (ficticia)", "excerpt": "Archivo imaginario de mapas y relatos de viaje."},
)


class SearchExcerpt(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def public_read_opener(use_system_proxy=False):
    # Admin opt-in for these fixed read-only endpoints, never for accounts or Demo.
    return build_opener(NoRedirect(), ProxyHandler(None if use_system_proxy else {}))


def public_connection_error(error, source):
    reason = getattr(error, "reason", error)
    if isinstance(reason, socket.gaierror):
        return f"No se pudo resolver el dominio de {source}. Revisa el DNS o el proxy de confianza del servidor."
    if isinstance(reason, TimeoutError):
        return f"{source} no respondió a tiempo. Intenta de nuevo más tarde."
    if isinstance(reason, ssl.SSLCertVerificationError):
        return f"No se pudo verificar el certificado HTTPS de {source}."
    return f"No se pudo conectar con {source}. Revisa la conexión del servidor."


def mediawiki_search(host, query, *, use_system_proxy=False):
    url = host + "/w/rest.php/v1/search/page?" + urlencode({"q": query, "limit": SEARCH_MAX_RESULTS})
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "SuperDot/1.0 (https://github.com/AndresBarriosProgramacion26/super-dot)",
    })
    try:
        with public_read_opener(use_system_proxy).open(request, timeout=5) as response:
            raw = response.read(SEARCH_MAX_BYTES + 1)
        if len(raw) > SEARCH_MAX_BYTES:
            raise ValueError()
        data = json.loads(raw)
        pages = data.get("pages") if isinstance(data, dict) else None
        if not isinstance(pages, list) or len(pages) > SEARCH_MAX_RESULTS:
            raise ValueError()
        results = []
        for page in pages:
            if not isinstance(page, dict):
                raise ValueError()
            page_id, title, excerpt = (page.get(key) for key in ("id", "title", "excerpt"))
            if (type(page_id) is not int or not 0 < page_id <= 2**53 - 1
                    or not isinstance(title, str) or not title.strip() or len(title) > 300
                    or not title.isprintable() or not isinstance(excerpt, str) or len(excerpt) > 8000):
                raise ValueError()
            parser = SearchExcerpt()
            parser.feed(excerpt)
            parser.close()
            plain = " ".join("".join(parser.parts).split())
            short = plain if len(plain) <= 480 else plain[:479] + "…"
            results.append({"title": title, "excerpt": short or "La fuente no devolvió un extracto.",
                            "url": f"{host}/?curid={page_id}"})
        return results
    except HTTPError as exc:
        with exc:
            if exc.code in (403, 429):
                raise RuntimeError("La fuente rechazó o limitó la búsqueda. Intenta más tarde.") from None
            raise RuntimeError("La fuente no pudo responder a la búsqueda.") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(public_connection_error(exc, "la fuente pública")) from None
    except (HTTPException, ValueError, RecursionError):
        raise RuntimeError("No se pudo leer una respuesta válida de la fuente.") from None


def public_search(request, *, use_system_proxy=False):
    query, source = request.get("query"), request.get("source")
    if (set(request) != {"query", "source"} or not isinstance(query, str)
            or not 2 <= len(query.strip()) <= 100 or len(query) > 100 or not query.isprintable()):
        raise ValueError("Escribe una consulta de 2 a 100 caracteres.")
    query = query.strip()
    if source == "demo":
        words = query.casefold().split()
        results = [{**row, "url": None} for row in SEARCH_DEMO
                   if all(word in (row["title"] + " " + row["excerpt"]).casefold() for word in words)]
        return {"source": "Demo local", "results": results}
    if not isinstance(source, str) or source not in PUBLIC_SEARCH_SOURCES:
        raise ValueError("Elige una fuente del catálogo.")
    label, host = PUBLIC_SEARCH_SOURCES[source]
    return {"source": label, "results": mediawiki_search(host, query, use_system_proxy=use_system_proxy)}


PUBLIC_README_ROUTE = "/api/tools/github-readme"
PUBLIC_README_BASE = "https://api.github.com/repos/"
README_MAX_BYTES = 65536
README_PREVIEW_CHARS = 8000


def read_public_readme(reference, *, use_system_proxy=False):
    if not isinstance(reference, str) or len(reference) > 160:
        raise ValueError("Indica propietario/repositorio o su URL HTTPS de GitHub.")
    repository = validate_repository(reference.strip().removeprefix("https://github.com/"))
    request = Request(PUBLIC_README_BASE + repository + "/readme", headers={
        "Accept": "application/vnd.github.raw+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "SuperDot-local",
    }, method="GET")
    try:
        with public_read_opener(use_system_proxy).open(request, timeout=5) as response:
            if response.status != 200 or response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError()
            declared = response.headers.get("Content-Length")
            if declared is not None and int(declared) > README_MAX_BYTES:
                raise RuntimeError("El README supera el límite de 64 KiB.")
            raw = response.read(README_MAX_BYTES + 1)
        if len(raw) > README_MAX_BYTES:
            raise RuntimeError("El README supera el límite de 64 KiB.")
        content = raw.decode("utf-8")
        if "\x00" in content:
            raise ValueError()
    except HTTPError as exc:
        with exc:
            if exc.code == 404:
                raise RuntimeError("GitHub no encontró un README público para ese repositorio.") from None
            if exc.code in (403, 429):
                raise RuntimeError("GitHub rechazó o limitó la consulta pública.") from None
            raise RuntimeError("GitHub no pudo entregar el README público.") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(public_connection_error(exc, "GitHub")) from None
    except (HTTPException, ValueError):
        raise RuntimeError("No se pudo leer el README público como texto UTF-8.") from None
    return {"source": "https://github.com/" + repository + "#readme",
            "text": content[:README_PREVIEW_CHARS], "truncated": len(content) > README_PREVIEW_CHARS}


def inspect_github(repository):
    repository = validate_repository(repository)
    request = Request("https://api.github.com/repos/" + repository, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "SuperDot-local",
    }, method="GET")
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            raw = response.read(262145)
        if len(raw) > 262144:
            raise ValueError()
        data = json.loads(raw)
        name = validate_repository(data.get("full_name"))
        if data.get("private") is not False or name.lower() != repository.lower():
            raise ValueError()
        branch = data.get("default_branch")
        stars = data.get("stargazers_count")
        if not isinstance(branch, str) or not branch or len(branch) > 250 or type(stars) is not int or stars < 0:
            raise ValueError()
        canonical_json([name, branch])
        return {"repository": name, "branch": branch, "stars": stars}
    except HTTPError as exc:
        try:
            if exc.code == 404:
                raise RuntimeError("GitHub no encontró ese repositorio público.") from None
            if exc.code in {403, 429}:
                raise RuntimeError("GitHub limitó o rechazó la consulta pública. Intenta más tarde.") from None
            raise RuntimeError("GitHub no pudo responder a la consulta.") from None
        finally:
            exc.close()
    except (OSError, ValueError, AttributeError, RecursionError):
        raise RuntimeError("No fue posible comprobar el repositorio en GitHub.") from None


DEMO_WRITE_ROUTES = {"/api/demo-write/" + step for step in ("preview", "cancel", "confirm")}


def simulate_write(proposal):
    return {"id": uuid.uuid4().hex, "status": "simulated", "proposal": proposal}


def create_server(port=8765, state_path=None, env=None, public=None, *, clock=None, github_inspector=None, account_clock=None):
    github_inspector = github_inspector or inspect_github
    clock = clock or (lambda: datetime.now(timezone.utc))
    env = os.environ if env is None else env
    public_system_proxy = env.get("SUPERDOT_PUBLIC_SYSTEM_PROXY") == "1"
    discord_token = env.get("SUPERDOT_DISCORD_BOT_TOKEN", "").strip()
    discord_ids = {part.strip() for part in env.get("SUPERDOT_DISCORD_CHANNEL_IDS", "").split(",")}
    discord_enabled = bool(re.fullmatch(r"[A-Za-z0-9_.-]{20,256}", discord_token)
                           and all(valid_discord_id(value) and discord_token not in value for value in discord_ids))
    youtube_key = env.get("SUPERDOT_YOUTUBE_API_KEY", "").strip()
    youtube_enabled = bool(re.fullmatch(r"[A-Za-z0-9_-]{20,128}", youtube_key))
    github_account = GitHubAccount(env.get("SUPERDOT_GITHUB_APP_CLIENT_ID", "").strip(),
                                   account_clock or time.monotonic)
    state_path = Path(state_path or env.get("SUPERDOT_STATE_PATH", Path(__file__).with_name("superdot-data") / "state.json"))
    notes_path = state_path.with_name(state_path.name + ".notes.json")
    public = Path(public or Path(__file__).parent)
    lock = threading.Lock()
    chat_lock = threading.Lock()
    pending_write = None  # One short-lived preview per local server.
    tool_receipts = {}  # Short-lived proofs of successful reads; never persisted.

    def load():
        try:
            return json.loads(state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"provider": "demo", "messages": [], "tasks": []}

    def save(data, destination=state_path):
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=destination.parent, mode="w", encoding="utf-8", delete=False) as f:
                temp = Path(f.name)
                json.dump(data, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, destination)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def load_notes():
        try:
            with notes_path.open("rb") as source:
                raw = source.read(1024 * 1024 + 1)
        except FileNotFoundError:
            return []
        if len(raw) > 1024 * 1024:
            raise ValueError("El archivo de notas supera el límite.")
        notes = json.loads(raw.decode("utf-8"))
        if not isinstance(notes, list) or len(notes) > MEMORY_NOTE_LIMIT:
            raise ValueError("Archivo de notas inválido.")
        ids = set()
        for note in notes:
            if (not isinstance(note, dict) or set(note) != {"id", "title", "text"}
                    or not isinstance(note["id"], str) or not re.fullmatch(r"[0-9a-f]{32}", note["id"])
                    or note["id"] in ids):
                raise ValueError("Archivo de notas inválido.")
            validate_note_text(note["title"], 120)
            validate_note_text(note["text"], 2000)
            ids.add(note["id"])
        return notes

    def validate_note_text(value, limit):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Usa entre 1 y {limit} caracteres.")
        value.encode("utf-8")
        return value.strip()

    browser_demo = BrowserDemo(env.get("SUPERDOT_BROWSER_DEMO") == "1",
                               env.get("SUPERDOT_DEMO_CHROMIUM") or None)
    next_due = None  # None requests a refresh; no pending jobs use datetime.max.
    no_due = datetime.max.replace(tzinfo=timezone.utc)

    class LocalServer(ThreadingHTTPServer):
        def server_close(self):
            try:
                super().server_close()
            finally:
                browser_demo.shutdown()

        last_tick = float("-inf")

        def service_actions(self):
            # This runs while the local server is on, even without any browser open.
            nonlocal next_due
            monotonic = time.monotonic()
            if monotonic - self.last_tick < 1:
                return
            self.last_tick = monotonic
            with lock:
                now = clock()
                if next_due is not None and now < next_due:
                    return
                try:
                    data = load()
                    future = []
                    changed = False
                    for job in data.get("reminders", []):
                        if job["status"] != "scheduled":
                            continue
                        due = utc_instant(job["due"])
                        if due <= now:
                            delivered_at = now.isoformat().replace("+00:00", "Z")
                            if "schedule" in job:
                                receipt = {"scheduled_due": job["due"], "delivered_at": delivered_at}
                                job["receipts"] = (reminder_receipts(job) + [receipt])[-REMINDER_RECEIPT_LIMIT:]
                                job["last_scheduled_due"] = job["due"]
                                due = next_occurrence(job["schedule"], now)
                                job["due"] = due.isoformat().replace("+00:00", "Z")
                                future.append(due)
                            else:
                                job["status"] = "delivered"
                            job["delivered_at"] = delivered_at
                            changed = True
                        else:
                            future.append(due)
                    if changed:
                        save(data)
                    next_due = min(future, default=no_due)
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    # Do not overwrite unreadable state, and let a later tick retry.
                    next_due = None

    reminder_routes = {"/api/reminders", "/api/reminders/cancel",
                       "/api/reminders/pause", "/api/reminders/resume"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, body, kind, status=200, *, attachment=None):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            if attachment:
                self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(body)

        def output(self, data, status=200):
            self.send(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

        def authorize(self):
            names = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in names or (origin is not None and origin not in {f"http://{n}" for n in names}):
                self.output({"error": "Origen o servidor no permitido."}, 403)
                return False
            return True

        def do_GET(self):
            if not self.authorize():
                return
            path = urlsplit(self.path).path
            if path == BROWSER_DEMO_ROOT:
                if (self.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
                        or self.headers.get("Origin") not in {None, "http://" + self.headers["Host"]}):
                    return self.output({"error": "Abre el navegador Demo desde Super Dot local."}, 403)
                try:
                    return self.output(browser_demo.request("list"))
                except ValueError as exc:
                    return self.output({"error": str(exc)}, 409)
            if path == CONNECTOR_DRAFT_ROOT:
                if (self.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
                        or self.headers.get("Origin") not in {None, "http://" + self.headers["Host"]}):
                    return self.output({"error": "Abre el catálogo desde Super Dot local."}, 403)
                try:
                    with lock:
                        drafts = load().get("connector_drafts", [])
                    return self.output({"drafts": drafts})
                except (OSError, ValueError):
                    return self.output({"error": "No fue posible leer los borradores locales."}, 500)
            if path == "/api/github-account":
                if (self.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
                        or self.headers.get("Origin") not in {None, "http://" + self.headers["Host"]}):
                    return self.output({"error": "Abre Super Dot desde el servidor local."}, 403)
                return self.output(github_account.status())
            if path == "/api/reminders":
                try:
                    with lock:
                        reminders = load().get("reminders", [])
                    return self.output({"reminders": reminders})
                except (OSError, ValueError, AttributeError):
                    return self.output({"error": "No fue posible leer los recordatorios."}, 500)
            if path == "/api/tool-guides":
                try:
                    with lock:
                        guides = load().get("tool_guides", [])
                    return self.output({"guides": [versioned_guide(guide) for guide in guides]})
                except (OSError, ValueError, AttributeError):
                    return self.output({"error": "No fue posible leer las guías locales."}, 500)
            if path == "/api/config":
                return self.output({"providers": providers(env), "youtube_enabled": youtube_enabled, "discord_enabled": discord_enabled})
            if path == "/api/export" and self.headers.get("Sec-Fetch-Site") not in {None, "same-origin", "none"}:
                return self.output({"error": "Abre Super Dot para descargar la copia local."}, 403)
            if path == MEMORY_NOTES_ROUTE:
                if (self.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
                        or self.headers.get("Origin") not in {None, "http://" + self.headers["Host"]}):
                    return self.output({"error": "Abre las notas desde Super Dot local."}, 403)
                try:
                    with lock:
                        notes = load_notes()
                except (OSError, ValueError, RecursionError):
                    return self.output({"error": "No se pudieron leer las notas locales."}, 500)
                return self.output({"notes": notes})
            if path in {"/api/state", "/api/export"}:
                try:
                    with lock:
                        data = load()
                    if path == "/api/export":
                        body = json.dumps(export_snapshot(data), ensure_ascii=False, indent=2).encode("utf-8")
                        return self.send(body, "application/json; charset=utf-8",
                                         attachment="super-dot-export.json")
                    return self.output(data)
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    return self.output({"error": "No fue posible leer tus datos locales."}, 500)
            files = {"/": "index.html", "/app.js": "app.js", "/app.css": "app.css"}
            if path in files and (public / files[path]).is_file():
                asset = public / files[path]
                kind = "text/javascript" if asset.suffix == ".js" else mimetypes.guess_type(asset)[0]
                return self.send(asset.read_bytes(), kind + "; charset=utf-8")
            return self.output({"error": "No encontrado."}, 404)

        def do_POST(self):
            nonlocal next_due
            if not self.authorize():
                return
            route = urlsplit(self.path).path
            if route in (GITHUB_DEVICE_ROUTES | GITHUB_READ_ROUTES | CONNECTOR_DRAFT_ROUTES | BROWSER_DEMO_ROUTES | MEMORY_NOTE_MUTATIONS | {PUBLIC_README_ROUTE, PUBLIC_SEARCH_ROUTE}) and (
                self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("Sec-Fetch-Site") not in {None, "same-origin"}
            ):
                return self.output({"error": "La acción requiere el origen local de Super Dot."}, 403)
            if route not in {"/api/chat", "/api/tasks", "/api/tasks/toggle", "/api/tasks/edit", *reminder_routes, *MEMORY_NOTE_MUTATIONS, *GUIDE_ROUTES, *RESTORE_ROUTES, *DEMO_WRITE_ROUTES, YOUTUBE_ROUTE, DISCORD_ROUTE, *GITHUB_DEVICE_ROUTES, *GITHUB_READ_ROUTES, *CONNECTOR_DRAFT_ROUTES, PUBLIC_README_ROUTE, PUBLIC_SEARCH_ROUTE, *BROWSER_DEMO_ROUTES}:
                return self.output({"error": "No encontrado."}, 404)
            try:
                if self.headers.get_content_type() != "application/json":
                    raise ValueError()
                size = int(self.headers.get("Content-Length", "0"))
                limit = RESTORE_REQUEST_LIMIT if route in RESTORE_ROUTES else 65536
                if not 0 < size <= limit:
                    raise ValueError()
                self.connection.settimeout(10)
                inp = json.loads(self.rfile.read(size))
                if not isinstance(inp, dict):
                    raise ValueError()
            except (ValueError, UnicodeError, TimeoutError, RecursionError):
                return self.output({"error": "Solicitud JSON inválida o demasiado grande."}, 400)
            try:
                if route in BROWSER_DEMO_ROUTES:
                    action = route.rsplit("/", 1)[-1]
                    key = {"open": "fixture", "close-tab": "id"}.get(action)
                    if set(inp) != ({key} if key else set()):
                        raise ValueError("Solicitud de navegador Demo inválida.")
                    return self.output(browser_demo.request(action, inp.get(key)))
                if route == PUBLIC_SEARCH_ROUTE:
                    return self.output(public_search(inp, use_system_proxy=public_system_proxy))
                if route == PUBLIC_README_ROUTE:
                    if set(inp) != {"repository"}:
                        raise ValueError("Indica solo el repositorio público.")
                    return self.output(read_public_readme(inp["repository"], use_system_proxy=public_system_proxy))
                if route in CONNECTOR_DRAFT_ROUTES:
                    return self.connector_draft_action(route.rsplit("/", 1)[-1], inp)
                if route in GITHUB_READ_ROUTES:
                    if route.endswith("/repositories"):
                        if set(inp) != {"installation_id"} or not valid_github_id(inp["installation_id"]):
                            raise ValueError("ID de instalación inválido.")
                        return self.output(github_account.read_access(inp["installation_id"]))
                    if inp:
                        raise ValueError("La consulta no acepta datos adicionales.")
                    return self.output(github_account.read_access())
                if route in GITHUB_DEVICE_ROUTES:
                    if inp:
                        raise ValueError("La acción no acepta datos adicionales.")
                    return self.output(github_account.action(route.rsplit("/", 1)[-1]))
                if route == DISCORD_ROUTE:
                    channel_id, mode = inp.get("id"), inp.get("mode")
                    if set(inp) != {"id", "mode"} or not valid_discord_id(channel_id) or mode not in ("demo", "live"):
                        raise ValueError("Indica un ID numérico de canal válido.")
                    if mode == "demo":
                        channel = ({"name": "canal-ficticio", "id": DISCORD_DEMO_ID, "type": 0}
                                   if channel_id == DISCORD_DEMO_ID else None)
                    else:
                        if not discord_enabled:
                            return self.output({"error": "Configura un bot y una lista de canales en el servidor."}, 403)
                        if channel_id not in discord_ids:
                            return self.output({"error": "Ese canal no está en la lista local permitida."}, 403)
                        channel = read_discord_channel(channel_id, discord_token)
                    return self.output({"channel": channel})
                if route == YOUTUBE_ROUTE:
                    handle, mode = inp.get("handle"), inp.get("mode")
                    if (set(inp) != {"handle", "mode"} or not isinstance(handle, str)
                            or not YOUTUBE_HANDLE.fullmatch(handle) or mode not in ("demo", "live")):
                        raise ValueError("Usa un @usuario de 3 a 30 caracteres sin espacios ni enlaces.")
                    if mode == "live":
                        if not youtube_enabled:
                            return self.output({"error": "La consulta real necesita una clave configurada en el servidor."}, 403)
                        payload = read_youtube_channel(handle, youtube_key)
                    else:
                        payload = {"items": [YOUTUBE_DEMO_CHANNEL] if handle.lower() == "@superdot-demo" else []}
                    return self.output({"channel": youtube_result(payload, youtube_key)})
                if route in DEMO_WRITE_ROUTES:
                    return self.demo_write(route, inp)
                if route in GUIDE_ROUTES:
                    return self.tool_action(route, inp)
                if route in MEMORY_NOTE_MUTATIONS:
                    return self.memory_notes(route, inp)
                if route in RESTORE_ROUTES:
                    return self.restore(route, inp)
                if route == "/api/chat":
                    provider, msg = inp.get("provider"), inp.get("message")
                    if not isinstance(msg, str) or not msg.strip() or len(msg) > 2000:
                        raise ValueError("Escribe un mensaje de 1 a 2.000 caracteres.")
                    item = {"provider": provider, "role": "user", "content": msg.strip()}
                    with chat_lock:
                        with lock:
                            history = [row for row in load()["messages"] if row.get("provider") == provider]
                        answer = infer(provider, history[-18:] + [item], env)
                        with lock:
                            data = load()
                            reply = {"provider": provider, "role": "assistant", "content": answer}
                            data.update(provider=provider, messages=(data["messages"] + [item, reply])[-200:])
                            save(data)
                    return self.output(data)
                with lock:
                    data = load()
                    if route in reminder_routes:
                        jobs = data.get("reminders", [])
                        if route == "/api/reminders":
                            title, due = inp.get("title"), inp.get("due")
                            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
                                raise ValueError("Escribe un recordatorio de 1 a 120 caracteres.")
                            if set(inp) == {"title", "schedule"}:
                                schedule = inp["schedule"]
                                instant = first_occurrence(schedule)
                            elif set(inp) == {"title", "due"}:
                                schedule = None
                                instant = utc_instant(due)
                            else:
                                raise ValueError("Indica una fecha única o una programación recurrente.")
                            if instant <= clock():
                                raise ValueError("Elige una fecha y hora futuras.")
                            active = [job for job in jobs if job["status"] in {"scheduled", "paused"}]
                            if len(active) >= 100:
                                raise ValueError("Ya hay 100 recordatorios programados o pausados.")
                            # Trim older receipts without dropping paused series.
                            finished = [job for job in jobs if job["status"] not in {"scheduled", "paused"}][-100:]
                            jobs = finished + active + [{
                                "id": uuid.uuid4().hex, "title": title.strip(),
                                "due": instant.isoformat().replace("+00:00", "Z"), "status": "scheduled",
                                **({"schedule": schedule} if schedule is not None else {}),
                            }]
                        else:
                            if set(inp) != {"id"} or not isinstance(inp["id"], str):
                                raise ValueError("Indica solo el ID del recordatorio.")
                            job = next((j for j in jobs if j["id"] == inp["id"]), None)
                            action = route.rsplit("/", 1)[-1]
                            if action == "cancel":
                                if job is None or job["status"] not in {"scheduled", "paused"}:
                                    raise ValueError("Ese recordatorio ya no se puede cancelar.")
                                job["status"] = "cancelled"
                            elif job is None or "schedule" not in job:
                                raise ValueError("Solo puedes pausar o reanudar una serie recurrente.")
                            elif action == "pause":
                                if job["status"] != "scheduled":
                                    raise ValueError("La serie no está programada.")
                                # The scheduler uses this lock too. A receipt already saved wins;
                                # otherwise pausing first suppresses the pending occurrence.
                                job["status"] = "paused"
                            else:
                                if job["status"] != "paused":
                                    raise ValueError("La serie no está pausada.")
                                now = clock()
                                if utc_instant(job["due"]) <= now:
                                    due = next_occurrence(job["schedule"], now)
                                    job["due"] = due.isoformat().replace("+00:00", "Z")
                                # Keep an already future due, even if the clock moved back.
                                job["status"] = "scheduled"
                        data["reminders"] = jobs
                        save(data)
                        next_due = None
                        return self.output({"reminders": jobs})
                    if route in {"/api/tasks", "/api/tasks/edit"}:
                        title, due = inp.get("title"), inp.get("due", "")
                        if not isinstance(title, str) or not title.strip() or len(title) > 120:
                            raise ValueError("Escribe un título de 1 a 120 caracteres.")
                        if not isinstance(due, str) or len(due) > 35:
                            raise ValueError("Fecha no válida.")
                        if due:
                            try:
                                if not due.endswith("Z") or "T" not in due:
                                    raise ValueError()
                                datetime.fromisoformat(due.removesuffix("Z") + "+00:00")
                            except ValueError:
                                raise ValueError("Usa una fecha válida.") from None
                    if route == "/api/tasks":
                        if len(data["tasks"]) >= 500:
                            raise ValueError("Ya hay 500 pendientes.")
                        data["tasks"].append({"id": uuid.uuid4().hex, "title": title.strip(), "due": due, "done": False})
                    else:
                        task = next((t for t in data["tasks"] if t["id"] == inp.get("id")), None)
                        if task is None:
                            raise ValueError("No se encontró el pendiente.")
                        if route == "/api/tasks/edit":
                            priority = inp.get("priority", task.get("priority", "normal"))
                            if priority not in TASK_PRIORITIES:
                                raise ValueError("Elige una prioridad alta, normal o baja.")
                            original = inp.get("original")
                            if (not isinstance(original, dict)
                                    or set(original) not in ({"title", "due"}, {"title", "due", "priority"})
                                    or not all(isinstance(value, str) for value in original.values())
                                    or original.get("priority", "normal") not in TASK_PRIORITIES
                                    or ("priority" in inp and "priority" not in original)):
                                raise ValueError("Falta una versión original válida del pendiente.")
                            current = {"title": task["title"], "due": task.get("due", "")}
                            if "priority" in original:
                                current["priority"] = task.get("priority", "normal")
                            if original != current:
                                return self.output({"error": "El pendiente cambió en otra pestaña. Consulta la versión guardada."}, 409)
                            task.update(title=title.strip(), due=due)
                            if priority != "normal" or "priority" in task:
                                task["priority"] = priority
                        else:
                            task["done"] = not task["done"]
                    save(data)
                return self.output(data)
            except RuntimeError as exc:
                return self.output({"error": str(exc)}, 502)
            except ValueError as exc:
                return self.output({"error": str(exc)}, 400)
            except (OSError, KeyError, TypeError):
                return self.output({"error": "No fue posible guardar o leer tus datos locales."}, 500)

        def demo_write(self, route, inp):
            nonlocal pending_write
            if route == "/api/demo-write/preview":
                destination, content = inp.get("destination"), inp.get("content")
                if (not isinstance(destination, str) or not destination.strip() or len(destination) > 120
                        or not isinstance(content, str) or not content.strip() or len(content) > 2000):
                    raise ValueError("Indica un destino de hasta 120 caracteres y un texto de hasta 2.000.")
                proposal = {"tool": "Buzón ficticio", "action": "Enviar nota simulada",
                            "destination": destination, "content": content}
                token = uuid.uuid4().hex
                with lock:
                    pending_write = (token, proposal, time.monotonic() + 300)
                return self.output({"token": token, "proposal": proposal})

            with lock:
                approval = pending_write
                matches = approval is not None and approval[0] == inp.get("token")
                if matches:
                    pending_write = None
            if route == "/api/demo-write/cancel":
                return self.output({"status": "cancelled"})
            if not matches or time.monotonic() >= approval[2] or inp.get("proposal") != approval[1]:
                return self.output({"error": "La vista previa cambió, caducó o ya se usó. Genera otra."}, 409)
            return self.output({"receipt": simulate_write(approval[1])})

        def tool_action(self, route, request):
            if route == "/api/tools/github":
                repository = validate_repository(request.get("repository"))
                guide_id = request.get("guide_id")
                if guide_id is not None:
                    with lock:
                        if not any(guide["id"] == guide_id for guide in load().get("tool_guides", [])):
                            raise ValueError("Esa guía ya no está guardada.")
                result = github_inspector(repository)
                receipt = uuid.uuid4().hex
                with lock:
                    now = clock()
                    for key, (_, expires, _) in list(tool_receipts.items()):
                        if expires <= now:
                            del tool_receipts[key]
                    if len(tool_receipts) >= 64:
                        del tool_receipts[next(iter(tool_receipts))]
                    tool_receipts[receipt] = (result["repository"], now + timedelta(minutes=10), guide_id)
                return self.output({"tool": GITHUB_TOOL, "result": result, "receipt": receipt})
            with lock:
                data = load()
                guides = data.get("tool_guides", [])
                if route == "/api/tool-guides/remove":
                    key = request.get("id")
                    remaining = [guide for guide in guides if guide["id"] != key]
                    if len(remaining) == len(guides):
                        raise ValueError("Esa guía ya no está guardada.")
                    guides = remaining
                elif route == "/api/tool-guides/edit":
                    guides = self.edit_guide(guides, request)
                else:
                    receipt = request.get("receipt")
                    proof = tool_receipts.get(receipt) if isinstance(receipt, str) else None
                    if proof is None or proof[1] <= clock() or proof[2] is not None:
                        raise ValueError("Vuelve a consultar GitHub antes de guardar una guía.")
                    repository = proof[0]
                    existing = next((guide for guide in guides if guide["repository"].lower() == repository.lower()), None)
                    if existing:
                        return self.output({"guides": [versioned_guide(guide) for guide in guides]})
                    if len(guides) >= 20:
                        raise ValueError("Ya hay 20 guías. Quita una antes de guardar otra.")
                    guides = guides + [versioned_guide({"id": uuid.uuid4().hex, "tool": GITHUB_TOOL, "repository": repository})]
                data["tool_guides"] = guides
                save(data)
                if route in {"/api/tool-guides/edit", "/api/tool-guides/remove"}:
                    for token, (_, _, guide_id) in list(tool_receipts.items()):
                        if guide_id == request.get("id"):
                            del tool_receipts[token]
            return self.output({"guides": [versioned_guide(guide) for guide in guides]})

        def edit_guide(self, guides, request):
            if set(request) - {"id", "repository", "title", "steps", "criterion", "receipt", "original"}:
                raise ValueError("La guía contiene campos no permitidos.")
            current = next((guide for guide in guides if guide["id"] == request.get("id")), None)
            if current is None:
                raise ValueError("Esa guía ya no está guardada.")
            if request.get("original") != versioned_guide(current):
                raise ValueError("La guía cambió en otra pestaña. Copia tu borrador y recarga para revisar los cambios.")
            repository = validate_repository(request.get("repository"))
            procedure = guide_procedure(request)
            if repository.lower() != current["repository"].lower():
                receipt = request.get("receipt")
                proof = tool_receipts.get(receipt) if isinstance(receipt, str) else None
                if (proof is None or proof[1] <= clock() or proof[2] != current["id"]
                        or proof[0].lower() != repository.lower()):
                    raise ValueError("Verifica el nuevo repositorio antes de guardar.")
                if any(guide["id"] != current["id"] and guide["repository"].lower() == repository.lower()
                       for guide in guides):
                    raise ValueError("Ya hay una guía para ese repositorio.")
                repository = proof[0]
            else:
                repository = current["repository"]
            updated = {"id": current["id"], "tool": GITHUB_TOOL, "repository": repository,
                       "schema_version": 1, **procedure}
            return [updated if guide is current else guide for guide in guides]

        def connector_draft_action(self, action, request):
            if action in {"preview", "create"}:
                reference = request.get("reference")
                if set(request) != {"reference"} or not isinstance(reference, str) or not 0 < len(reference) <= 240:
                    raise ValueError("Indica un nombre o una URL del catálogo local.")
                manifest = find_connector_study(reference)
                if manifest is None:
                    return self.output({"verification": "unverified"})
                if action == "preview":
                    return self.output({"manifest": manifest})

            with lock:
                data = load()
                drafts = data.setdefault("connector_drafts", [])
                if action == "create":
                    if len(drafts) >= 20:
                        raise ValueError("Se alcanzó el máximo de 20 borradores locales.")
                    draft = {"id": uuid.uuid4().hex, "schema_version": 1, "revision": 1,
                             "status": "draft", "scope": [manifest["operations"][0]["id"]], "manifest": manifest}
                    drafts.append(draft)
                else:
                    keys = {"id", "revision"} | ({"scope"} if action in {"edit", "approve"} else set())
                    if set(request) != keys or type(request["revision"]) is not int:
                        raise ValueError("Solicitud de revisión inválida.")
                    draft = next((row for row in drafts if row["id"] == request["id"]), None)
                    if draft is None or request["revision"] != draft["revision"]:
                        return self.output({"error": "El borrador cambió. Vuelve a consultarlo antes de decidir."}, 409)
                    if action == "edit":
                        draft.update(scope=connector_scope(request["scope"], draft["manifest"]), status="draft")
                    elif action == "approve":
                        scope = connector_scope(request["scope"], draft["manifest"])
                        if (draft["status"] != "draft" or not scope or scope != draft["scope"]
                                or draft["manifest"] not in CONNECTOR_STUDY_INDEX):
                            raise ValueError("Guarda el alcance exacto y revísalo antes de confirmar.")
                        draft["status"] = "approved_demo"
                    else:
                        if draft["status"] != "approved_demo":
                            raise ValueError("Solo se puede revocar un alcance simulado aprobado.")
                        draft["status"] = "revoked"
                    draft["revision"] += 1
                save(data)
            return self.output({"draft": draft})

        def memory_notes(self, route, request):
            with lock:
                try:
                    notes = load_notes()
                except (OSError, ValueError, RecursionError):
                    return self.output({"error": "No se pudieron leer las notas locales."}, 500)
                if route == MEMORY_NOTES_ROUTE:
                    if set(request) != {"title", "text"}:
                        raise ValueError("Indica el título y el texto de la nota.")
                    if len(notes) >= MEMORY_NOTE_LIMIT:
                        raise ValueError("Ya hay 100 notas. Elimina una antes de guardar otra.")
                    title = validate_note_text(request["title"], 120)
                    body = validate_note_text(request["text"], 2000)
                    notes.insert(0, {"id": uuid.uuid4().hex, "title": title, "text": body})
                else:
                    if set(request) != {"id"} or not isinstance(request["id"], str):
                        raise ValueError("Indica qué nota quieres eliminar.")
                    remaining = [note for note in notes if note["id"] != request["id"]]
                    if len(remaining) == len(notes):
                        return self.output({"error": "La nota ya no está disponible."}, 404)
                    notes = remaining
                save(notes, notes_path)
            return self.output({"notes": notes})

        def restore(self, route, request):
            backup = validate_backup(request.get("backup"))
            apply = route == "/api/restore/apply"
            # An in-flight provider call must finish before we can replace its history.
            with (chat_lock if apply else nullcontext()), lock:
                data = load()
                current = export_snapshot(data)
                revision = hashlib.sha256(canonical_json([current, backup])).hexdigest()
                if apply and request.get("revision") != revision:
                    payload, status = {"error": "La copia o los datos actuales cambiaron. Revisa la copia de nuevo."}, 409
                elif apply:
                    data.update(messages=backup["messages"], tasks=backup["tasks"])
                    save(data)
                    payload, status = {key: data[key] for key in ("messages", "tasks")}, 200
                else:
                    def counts(snapshot):
                        return {key: len(snapshot[key]) for key in ("messages", "tasks")}
                    payload, status = {"current": counts(current), "backup": counts(backup), "revision": revision}, 200
            return self.output(payload, status)

    return LocalServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    with create_server(port=int(os.getenv("SUPERDOT_PORT", "8765"))) as server:
        print(f"Super Dot listo: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
