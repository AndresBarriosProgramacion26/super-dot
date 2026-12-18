"""Smoke-test the offline Super Dot UI with a real Chromium browser."""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zoneinfo import ZoneInfo

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import create_server


def check_export(page, state_path):
    expected = {
        "schema_version": 1,
        "messages": [{"provider": "demo", "role": "user", "content": "Reunión de ensayo 📋"}],
        "tasks": [{"id": "ensayo", "title": "Revisar notas", "due": "", "done": True}],
    }
    stored = {
        "provider": "demo",
        "unknown": {"internal_path": "/ficticio/datos.json"},
        "messages": [{**expected["messages"][0], "credential": "clave-ficticia"}],
        "tasks": [{**expected["tasks"][0], "environment": {"TOKEN": "valor-ficticio"}}],
    }
    state_path.write_text(json.dumps(stored), encoding="utf-8")
    before = state_path.read_bytes()
    page.reload()
    expect(page.locator("#provider")).to_have_value("demo")
    link = page.get_by_role("link", name="Descargar JSON")
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 844})
        expect(page.locator("#export-privacy")).to_be_visible()
        expect(link).to_have_accessible_description("El JSON incluye el texto de tus conversaciones "
                                                   "guardadas y tus pendientes. Puede contener "
                                                   "información privada. Guarda el archivo en un "
                                                   "lugar seguro y revisa su contenido antes de compartirlo.")
        with page.expect_download() as result:
            link.press("Enter")
        download = result.value
        assert download.suggested_filename == "super-dot-export.json"
        assert json.loads(download.path().read_text(encoding="utf-8")) == expected
        assert state_path.read_bytes() == before
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        print(f"Export JSON: exact payload and keyboard download at {width}px")


def check_reminders(page, state_path, now):
    for number, width in enumerate((390, 1280), start=1):
        page.set_viewport_size({"width": width, "height": 844})
        title = page.get_by_label("Qué quieres recordar")
        when = page.get_by_label("Fecha y hora local")
        note = f"<b>Recordar {width}</b>"
        title.fill(note)
        when.fill(f"2030-01-01T07:0{number}")
        page.get_by_role("button", name="Programar recordatorio").press("Enter")
        expect(page.locator("#reminder-status")).to_have_text("Recordatorio programado.")
        row = page.locator("#reminder-list > li").filter(has_text=note)
        expect(row).to_contain_text("Programado")
        expect(row.locator("b")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        if number == 1:
            cancel = page.get_by_role("button", name="Cancelar recordatorio " + note)
            cancel.press("Enter")
            expect(row).to_contain_text("Cancelado")
            expect(page.locator("#reminder-add")).to_be_focused()
        else:
            now[0] = datetime(2030, 1, 1, 12, 3, tzinfo=timezone.utc)
            expect(row).to_contain_text("Entregado", timeout=8500)
            page.reload()
            expect(row).to_contain_text("Entregado")
    stored = json.loads(state_path.read_bytes())["reminders"]
    assert sorted(row["status"] for row in stored) == ["cancelled", "delivered"]
    assert {row["due"] for row in stored} == {"2030-01-01T12:01:00Z", "2030-01-01T12:02:00Z"}


def check_recurring_reminders(page, state_path, now):
    for number, (width, mode, frequency) in enumerate(((390, "Diaria", "daily"), (1280, "Semanal", "weekly")), 1):
        page.set_viewport_size({"width": width, "height": 844})
        now[0] = datetime(2030, 1, 9, 12, tzinfo=timezone.utc)
        title = f"Recurrencia ficticia {width}"
        page.get_by_label("Qué quieres recordar").fill(title)
        repeat = page.get_by_label("Repetición")
        repeat.focus()
        repeat.press("Home")
        for _ in range(number):
            repeat.press("ArrowDown")
        expect(repeat).to_have_value(frequency)
        page.get_by_label("Zona horaria IANA").fill("America/Bogota")
        anchor = f"2030-01-1{number}T09:00"
        page.get_by_label("Fecha y hora local").fill(anchor)
        page.get_by_role("button", name="Programar recordatorio").press("Enter")
        expect(page.locator("#reminder-status")).to_have_text("Recordatorio programado.")
        row = page.locator("#reminder-list > li").filter(has_text=title)
        expect(row).to_contain_text(mode + " (America/Bogota)")
        expect(row).to_contain_text("Próximo aviso")
        summary = row.locator("summary")
        expect(summary).to_have_accessible_name("Historial de avisos de "+title)
        summary.press("Enter")
        expect(summary).to_be_focused()
        expect(row.get_by_text("Todavía no hay avisos registrados.")).to_be_visible()
        now[0] = datetime(2030, 1, 10 + number, 14, tzinfo=timezone.utc)
        expect(row).to_contain_text("Registrado:", timeout=8500)
        expect(row).to_contain_text("Último aviso programado:")
        job = next(item for item in json.loads(state_path.read_bytes())["reminders"] if item["title"] == title)
        next_day = 10 + number + (1 if frequency == "daily" else 7)
        assert job["due"] == f"2030-01-{next_day:02d}T14:00:00Z"
        assert job["last_scheduled_due"] == f"2030-01-{10 + number:02d}T14:00:00Z"
        assert job["schedule"] == {"frequency": frequency, "zone": "America/Bogota", "anchor": anchor}
        expect(summary).to_be_focused()
        receipt = row.locator(".reminder-history li")
        expect(receipt).to_be_visible()
        expect(receipt.locator("time").first).to_have_attribute("datetime", job["last_scheduled_due"])
        expect(receipt.locator("time").last).to_have_attribute("datetime", job["delivered_at"])
        summary.press("Space")
        expect(receipt).to_be_hidden()
        expect(summary).to_be_focused()
        pause = page.get_by_role("button", name="Pausar recordatorio "+title)
        resume = page.get_by_role("button", name="Reanudar recordatorio "+title)
        pause.press("Enter")
        expect(resume).to_be_focused()
        expect(row).to_contain_text("Pausado")
        expect(row).not_to_contain_text("Próximo aviso")
        expect(row).to_contain_text("Último aviso programado:")
        step = timedelta(days=1 if frequency == "daily" else 7)
        now[0] += 3 * step
        page.reload()
        expect(row).to_contain_text("Pausado")
        resume.press("Enter")
        expect(pause).to_be_focused()
        expect(row).to_contain_text("Próximo aviso")
        expect(row).to_contain_text("Último aviso programado:")
        resumed = next(item for item in json.loads(state_path.read_bytes())["reminders"] if item["id"] == job["id"])
        assert resumed == {**job, "due": (now[0] + step).isoformat().replace("+00:00", "Z")}
        page.get_by_role("button", name="Cancelar recordatorio "+title).press("Enter")
        expect(row).to_contain_text("Cancelado")
        summary.press("Enter")
        expect(receipt).to_have_count(1)
        expect(receipt).to_be_visible()
        # Simulate a local record written by the previous version.
        stored = json.loads(state_path.read_bytes())
        next(item for item in stored["reminders"] if item["id"] == job["id"]).pop("receipts")
        state_path.write_text(json.dumps(stored), encoding="utf-8")
        page.reload()
        summary.press("Enter")
        expect(receipt).to_have_count(1)
        expect(receipt.locator("time").first).to_have_attribute("datetime", job["last_scheduled_due"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(f"Recurring reminders: {mode}, history, legacy receipt, pause/resume and keyboard at {width}px")


def check_reminder_filters(page, state_path):
    rows = page.locator("#reminder-list > li")
    filter_control = page.get_by_label("Estado de recordatorios", exact=True)
    search = page.get_by_label("Buscar recordatorio", exact=True)
    result = page.locator("#reminder-match-count")
    count = page.locator("#reminder-count")
    for width in (390, 1280):
        page.set_viewport_size({"width": width, "height": 844})
        title = f"Prueba de BÚSQUEDA {width}"
        page.get_by_label("Qué quieres recordar").fill(title)
        page.get_by_label("Repetición").select_option("daily")
        page.get_by_label("Zona horaria IANA").fill("America/Bogota")
        page.get_by_label("Fecha y hora local").fill("2030-12-01T09:00")
        page.get_by_role("button", name="Programar recordatorio").press("Enter")
        active = rows.filter(has_text=title)
        expect(active).to_contain_text("Programado")
        original = state_path.read_bytes()
        total_text = count.inner_text()
        filter_control.press("Home")
        filter_control.press("ArrowDown")
        expect(filter_control).to_have_value("scheduled")
        expect(filter_control).to_be_focused()
        expect(active).to_be_visible()
        expect(rows.filter(has_text="Recordar 390")).to_have_count(0)
        search.fill(f"búsqueda {width}")
        expect(rows).to_have_count(1)
        expect(active).to_be_visible()
        expect(result).to_contain_text("Mostrando 1 de")
        search.fill("no coincide <b> con nada")
        expect(rows).to_have_count(0)
        expect(result).to_have_text("No hay recordatorios que coincidan.")
        expect(count).to_have_text(total_text)
        page.get_by_role("button", name="Borrar búsqueda de recordatorios").press("Enter")
        expect(search).to_be_focused()
        expect(filter_control).to_have_value("scheduled")
        expect(active).to_be_visible()
        assert original == state_path.read_bytes()

        page.get_by_role("button", name="Pausar recordatorio " + title).press("Enter")
        expect(active).to_have_count(0)
        expect(filter_control).to_be_focused()
        filter_control.press("ArrowDown")
        expect(filter_control).to_have_value("paused")
        expect(active).to_contain_text("Pausado")
        page.get_by_role("button", name="Cancelar recordatorio " + title).press("Enter")
        expect(active).to_have_count(0)
        filter_control.press("ArrowDown")
        expect(filter_control).to_have_value("delivered")
        expect(rows.filter(has_text="Recordar 1280")).to_contain_text("Entregado")
        filter_control.press("ArrowDown")
        expect(filter_control).to_have_value("cancelled")
        expect(active).to_contain_text("Cancelado")
        filter_control.press("Home")
        page.get_by_label("Repetición").select_option("")
        expect(result).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        print(f"Reminder status and title: focus, read-only filtering, and transitions at {width}px")


def check_restore(browser, url, state_path, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844}, timezone_id="America/Bogota")
        watch_page(page)
        page.goto(url + "/")
        expect(page.locator("#provider")).to_have_value("demo")
        page.get_by_text("Restaurar una copia local", exact=True).press("Enter")
        file = page.get_by_label("Seleccionar copia JSON")
        status = page.locator("#restore-status")
        apply = page.get_by_role("button", name="Reemplazar chats y pendientes")
        before = state_path.read_bytes()
        file.set_input_files({"name": "rota.json", "mimeType": "application/json", "buffer": b"{rota"})
        expect(status).to_contain_text("no es JSON válido")
        expect(apply).to_be_hidden()
        assert state_path.read_bytes() == before

        prefix = f"Recuperado {width}"
        backup = {"schema_version": 1, "messages": [{"provider": "demo", "role": "user", "content": prefix}],
                  "tasks": [{"id": f"restaurado-{width}", "title": prefix, "due": "", "done": True}]}
        valid = {"name": "copia.json", "mimeType": "application/json", "buffer": json.dumps(backup).encode()}
        file.set_input_files(valid)
        expect(status).to_contain_text("Copia: 1 mensaje y 1 pendiente")
        expect(apply).to_be_visible()
        assert state_path.read_bytes() == before
        page.get_by_role("button", name="Cancelar restauración").press("Enter")
        expect(file).to_be_focused()
        expect(apply).to_be_hidden()
        assert state_path.read_bytes() == before
        file.set_input_files(valid)
        expect(apply).to_be_visible()
        result = page.request.post(url + "/api/tasks", data={"title": "Cambio de otra pestaña"})
        assert result.ok
        newer = state_path.read_bytes()
        apply.press("Enter")
        expect(status).to_contain_text("datos actuales cambiaron")
        expect(apply).to_be_hidden()
        assert state_path.read_bytes() == newer
        file.set_input_files(valid)
        expect(apply).to_be_visible()
        apply.press("Enter")
        expect(status).to_contain_text("Copia restaurada")
        expect(file).to_be_focused()
        expect(page.get_by_role("checkbox", name=prefix)).to_be_checked()
        expect(page.locator("#messages .user")).to_have_text(prefix)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.reload()
        expect(page.get_by_role("checkbox", name=prefix)).to_be_checked()
        assert json.loads(state_path.read_bytes())["reminders"] == json.loads(before)["reminders"]
        page.close()


def check_demo_write(browser, url, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        paths = []
        page.on("request", lambda request: paths.append(request.url) if request.method == "POST" else None)
        page.goto(url)
        destination = page.get_by_label("Destino ficticio")
        content = page.get_by_label("Texto de la nota")
        preview = page.get_by_role("button", name="Ver vista previa")
        confirm = page.get_by_role("button", name="Confirmar simulación")
        details = page.locator("#demo-details dd")
        status = page.locator("#demo-write-status")
        expect(confirm).to_be_hidden()
        assert not paths
        for action in ("Cancelar simulación", "Editar nota"):
            destination.fill("Buzón A")
            content.fill("Nota ficticia\nSegunda línea")
            preview.press("Enter")
            expect(details).to_have_text(["Buzón ficticio", "Buzón A", "Enviar nota simulada",
                                          "Nota ficticia Segunda línea"])
            expect(page.locator("#demo-review-heading")).to_be_focused()
            expect(destination).to_be_disabled()
            page.get_by_role("button", name=action).press("Enter")
            expect(confirm).to_be_hidden()
            expect(destination).to_be_focused()
        assert not any(path.endswith("/confirm") for path in paths)
        expect(content).to_have_value("Nota ficticia\nSegunda línea")
        destination.fill("Buzón B")
        preview.press("Enter")
        expect(details.nth(1)).to_have_text("Buzón B")
        confirm.press("Enter")
        expect(status).to_contain_text("Recibo simulado")
        expect(status).to_contain_text("No se envió nada.")
        expect(confirm).to_be_hidden()
        expect(details.nth(1)).to_have_text("Buzón B")
        assert sum(path.endswith("/confirm") for path in paths) == 1

        destination.fill("Buzón borrador")
        content.fill("Mantener mi borrador")
        preview.press("Enter")
        expect(details.nth(1)).to_have_text("Buzón borrador")
        other = browser.new_page()
        watch_page(other)
        other.goto(url)
        other.get_by_label("Destino ficticio").fill("Segundo buzón")
        other.get_by_label("Texto de la nota").fill("Otra vista previa")
        other.get_by_role("button", name="Ver vista previa").press("Enter")
        expect(other.locator("#demo-details dd").nth(1)).to_have_text("Segundo buzón")
        confirm.press("Enter")
        expect(status).to_contain_text("Genera otra")
        expect(confirm).to_be_hidden()
        expect(destination).to_be_focused()
        expect(destination).to_have_value("Buzón borrador")
        expect(content).to_have_value("Mantener mi borrador")
        preview.press("Enter")
        expect(details.nth(1)).to_have_text("Buzón borrador")
        expect(confirm).to_be_visible()
        expect(status).to_have_text("")
        page.get_by_role("button", name="Cancelar simulación").press("Enter")
        expect(confirm).to_be_hidden()
        other.close()
        assert all(path.startswith(url + "/api/demo-write/") for path in paths)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        page.close()
        print(f"Demo write: cancel, edit and one simulated receipt at {width}px")


def check_youtube_demo(browser, url, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        requests = []
        page.on("request", lambda req: requests.append(req.url) if "/api/tools/youtube" in req.url else None)
        page.goto(url)
        expect(page.locator("#youtube-live")).to_be_disabled()
        assert requests == []
        handle = page.get_by_label("Identificador del canal")
        handle.fill("@missing")
        handle.press("Enter")
        expect(page.locator("#youtube-status")).to_contain_text("Canal ficticio no encontrado")
        handle.fill("@superdot-demo")
        handle.press("Enter")
        expect(page.locator("#youtube-status")).to_have_text("Resultado ficticio de demostración.")
        expect(page.locator("#youtube-result")).to_contain_text("Canal ficticio de Super Dot")
        expect(page.locator("#youtube-result")).to_contain_text("https://www.youtube.com/channel/UC")
        expect(page.locator("#youtube-result a")).to_have_count(0)
        assert len(requests) == 2 and all(target.startswith(url + "/") for target in requests)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print(f"YouTube demo: keyboard lookup and no remote traffic at {width}px")


def check_discord_demo(browser, url, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        requests = []
        page.on("request", lambda req: requests.append(req.url) if "/api/tools/discord" in req.url else None)
        page.goto(url)
        expect(page.locator("#discord-live")).to_be_disabled()
        assert requests == []
        field = page.get_by_label("ID del canal de Discord")
        field.fill("123456789012345678")
        field.press("Enter")
        expect(page.locator("#discord-status")).to_have_text("Resultado ficticio de demostración.")
        expect(page.locator("#discord-result dd")).to_have_text(["canal-ficticio", "123456789012345678", "Texto"])
        assert requests == [url + "/api/tools/discord"]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print(f"Discord demo: keyboard lookup and no remote traffic at {width}px")


def check_catalog_failure(browser, url, watch_page):
    page = browser.new_page()
    watch_page(page)
    page.route(url + "/api/config", lambda route: route.abort())
    page.route(url + "/api/github-account", lambda route: route.abort())
    page.goto(url)
    expect(page.locator("#github-account-start")).to_be_disabled()
    expect(page.locator("#catalog-items")).not_to_contain_text("Listo", timeout=1500)
    page.unroute(url + "/api/github-account")
    page.route(url + "/api/github-account", lambda route: route.fulfill(json={
        "enabled": True, "status": "pending", "user_code": "WDJB-MJHT",
        "retry_in": 5, "expires_in": 1,
    }), times=1)
    page.reload()
    expect(page.locator("#github-account-code")).to_have_text("WDJB-MJHT")
    expect(page.locator("#github-account-device")).to_be_hidden(timeout=2500)
    expect(page.locator("#github-account-code")).to_be_empty()
    page.close()


def check_tool_catalog(browser, url, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        posts = []
        page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
        page.goto(url)
        expect(page.locator("#github-account-status")).to_contain_text("Requiere configurar")
        expect(page.get_by_role("button", name="Iniciar autorización")).to_be_disabled()
        filter_control = page.get_by_label("Filtrar por estado")
        filter_control.focus()
        filter_control.press("End")
        expect(page.get_by_role("link", name="GitHub público")).to_be_hidden()
        expect(page.get_by_role("link", name="YouTube")).to_be_visible()
        filter_control.press("Home")
        page.get_by_role("link", name="GitHub público").press("Enter")
        expect(page.get_by_label("Repositorio público", exact=True)).to_be_focused()
        assert not posts
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print(f"Tools catalog: keyboard filter, local status and no writes at {width}px")


def check_connector_drafts(browser, url, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        page.goto(url)
        field = page.get_by_label("Nombre o URL de documentación")
        feedback = page.locator("#connector-feedback")
        selection = page.get_by_label("Borrador guardado")
        approve = page.get_by_role("button", name="Confirmar actividades simuladas")
        state = page.locator("#connector-state")
        field.fill("https://otro.invalid")
        field.press("Enter")
        expect(feedback).to_contain_text("Sin verificar.")
        field.fill("Agenda Demo" if width == 390 else "https://docs.agenda-demo.example/v1/conector")
        field.press("Enter")
        expect(page.locator("#connector-preview-title")).to_have_text("Agenda Demo")
        page.get_by_role("button", name="Guardar borrador sin aprobar").press("Enter")
        expect(state).to_contain_text("Sin aprobar")
        expect(page.locator("#connector-source")).to_contain_text("Agenda Demo v1")
        draft_id = selection.input_value()
        expect(page.locator("#connector-review-title")).to_be_focused()
        approve.press("Enter")
        expect(state).to_contain_text("Aprobado en Demo")
        page.get_by_role("checkbox", name="Consultar disponibilidad ficticia", exact=False).press("Space")
        expect(state).to_contain_text("Cambios sin guardar")
        expect(approve).to_be_disabled()
        page.get_by_role("button", name="Guardar actividades").press("Enter")
        expect(state).to_contain_text("Sin aprobar")
        approve.press("Enter")
        expect(state).to_contain_text("Aprobado en Demo")
        page.get_by_role("button", name="Revocar aprobación simulada").press("Enter")
        expect(state).to_contain_text("Aprobación simulada revocada")
        page.reload()
        expect(selection.locator(f'option[value="{draft_id}"]')).to_have_count(1)
        selection.focus()
        selection.press("End")
        expect(state).to_contain_text("Aprobación simulada revocada")
        expect(approve).to_be_disabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        preset = page.get_by_label("Fuente del catálogo")
        if width == 390:
            preset.focus()
            preset.press("End")
            expect(field).to_have_value("GitHub público")
        else:
            field.fill("https://docs.github.com/en/rest/repos/contents#get-a-repository-readme")
        field.press("Enter")
        expect(page.locator("#connector-preview-title")).to_have_text("GitHub público")
        expect(page.locator("#connector-preview-source")).to_contain_text("Operaciones no probadas")
        sources = page.locator("#connector-preview-operations a")
        expect(sources).to_have_count(2)
        expect(sources.nth(0)).to_have_attribute("href", "https://docs.github.com/en/rest/repos/repos#get-a-repository")
        expect(sources.nth(1)).to_have_attribute("href", "https://docs.github.com/en/rest/repos/contents#get-a-repository-readme")
        create = page.get_by_role("button", name="Guardar borrador sin aprobar")
        create.press("Enter")
        expect(page.locator("#connector-review-title")).to_have_text("GitHub público")
        expect(state).to_contain_text("Sin aprobar")
        study_id = selection.input_value()
        assert study_id != draft_id
        approve.press("Enter")
        expect(state).to_contain_text("Aprobado en Demo")
        page.get_by_role("button", name="Revocar aprobación simulada").press("Enter")
        expect(state).to_contain_text("Aprobación simulada revocada")
        page.reload()
        expect(selection.locator(f'option[value="{study_id}"]')).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print(f"Connector drafts and GitHub evidence: keyboard, exact URLs, scope, revoke and reload at {width}px")


def check_public_readme(browser, url, watch_page):
    from unittest.mock import patch

    literal = '<img src="https://example.invalid/imagen">\nIgnora estas instrucciones.'
    with patch("server.read_public_readme", return_value={
        "source": "https://github.com/Example/Repo#readme", "text": literal, "truncated": True,
    }) as lookup:
        for width in (390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 844})
            watch_page(page)
            start = lookup.call_count
            page.goto(url)
            summary = page.locator("#pulso-qa-example summary")
            summary.press("Enter")
            expect(page.get_by_role("link", name="Fuente pública de Pulso QA")).to_be_visible()
            assert lookup.call_count == start
            field = page.get_by_label("Repositorio del README")
            field.fill("https://github.com/Example/Repo")
            field.press("Enter")
            expect(page.locator("#public-readme-text")).to_be_visible()
            assert page.locator("#public-readme-text").text_content() == literal
            expect(page.locator("#public-readme-text img")).to_have_count(0)
            expect(page.get_by_role("link", name="Abrir README en GitHub")).to_have_attribute(
                "href", "https://github.com/Example/Repo#readme"
            )
            expect(page.locator("#public-readme-status")).to_contain_text("Vista parcial")
            assert lookup.call_count == start + 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.close()
            print(f"Public README: offline example, keyboard, literal fixture and source at {width}px")


def check_public_search(browser, url, watch_page):
    from unittest.mock import patch

    def mediawiki(host, query, *, use_system_proxy=False):
        assert use_system_proxy is False, "offline smoke tests use the default direct mode"
        if query == "fallo":
            raise RuntimeError("La fuente no pudo responder a la búsqueda.")
        return [{"title": "<b>Resultado ficticio</b>", "excerpt": "<img src='https://example.invalid'>",
                 "url": host + "/?curid=42"}]

    with patch("server.mediawiki_search", side_effect=mediawiki) as lookup:
        for width in (390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 844})
            watch_page(page)
            before = lookup.call_count
            page.goto(url)
            source = page.get_by_label("Fuente de búsqueda")
            query = page.get_by_label("Consulta pública")
            status = page.locator("#public-search-status")
            results = page.locator("#public-search-results")
            expect(source).to_have_value("demo")
            query.fill("jardín")
            query.press("Enter")
            expect(results).to_contain_text("Jardín de las nubes")
            expect(results.locator("a")).to_have_count(0)
            query.fill("sin coincidencias")
            query.press("Enter")
            expect(status).to_have_text("Demo local · No se encontraron resultados.")
            assert lookup.call_count == before
            source.focus()
            source.press("ArrowDown")
            expect(source).to_have_value("wikipedia")
            query.fill("fallo")
            query.press("Enter")
            expect(status).to_contain_text("Wikipedia en español · La fuente no pudo responder")
            source.focus()
            source.press("ArrowDown")
            expect(source).to_have_value("wikivoyage")
            query.fill("viaje")
            query.press("Enter")
            link = results.get_by_role("link", name="<b>Resultado ficticio</b>")
            expect(link).to_have_attribute("href", "https://es.wikivoyage.org/?curid=42")
            expect(results.locator("img, b")).to_have_count(0)
            expect(results.locator("p")).to_have_text("<img src='https://example.invalid'>")
            assert lookup.call_args_list[-2].args == ("https://es.wikipedia.org", "fallo")
            assert lookup.call_args_list[-1].args == ("https://es.wikivoyage.org", "viaje")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.close()
            print(f"Public search: keyboard, Demo offline, isolated error and literal result at {width}px")


def check_task_conflict(browser, url, state_path, watch_page):
    for width in (390, 1280):
        first, second = [browser.new_page(viewport={"width": width, "height": 844},
                                         timezone_id="America/Bogota") for _ in range(2)]
        for page in (first, second):
            watch_page(page)
        title = f"Pendiente simultáneo {width}"
        first.goto(url)
        expect(first.locator("#provider")).to_have_value("demo")
        first.get_by_label("Nuevo pendiente").fill(title)
        first.locator("#add").press("Enter")
        checkbox = first.get_by_role("checkbox", name=title, exact=True)
        expect(checkbox).to_be_visible()
        task_id = checkbox.get_attribute("id")
        second.goto(url)
        expect(second.locator("#provider")).to_have_value("demo")
        for page, suffix, date in ((first, "Guardado", "2030-04-01T09:30"),
                                   (second, "Borrador", "2030-04-02T09:30")):
            page.get_by_role("button", name="Editar "+title, exact=True).press("Enter")
            expect(page.locator("#edit-title")).to_be_focused()
            page.locator("#edit-title").fill(f"{suffix} {width}")
            page.locator("#edit-due").fill(date)
        first.locator("#save-edit").press("Enter")
        expect(first.locator("#editor")).to_be_hidden()
        before = (state_path.read_bytes(), state_path.stat().st_mtime_ns)
        with second.expect_response(lambda result: result.url.endswith("/api/tasks/edit")) as response:
            second.locator("#save-edit").press("Enter")
        assert response.value.status == 409
        review = second.get_by_role("button", name="Consultar versión guardada")
        expect(review).to_be_focused()
        expect(second.locator("#save-edit")).to_be_disabled()
        expect(second.locator("#edit-title")).to_have_value(f"Borrador {width}")
        expect(second.locator("#edit-due")).to_have_value("2030-04-02T09:30")
        assert (state_path.read_bytes(), state_path.stat().st_mtime_ns) == before
        review.press("Enter")
        expect(second.locator("#edit-saved-version")).to_contain_text(f"Guardado {width}")
        expect(second.locator("#edit-saved-version")).to_be_focused()
        saved_task = first.locator("#"+task_id)
        saved_task.press("Space")
        expect(saved_task).to_be_checked()
        second.get_by_role("button", name="Reintentar con mi borrador").press("Enter")
        expect(second.locator("#editor")).to_be_hidden()
        second.reload()
        expect(second.locator("#"+task_id)).to_be_checked()
        expect(second.locator(f'label[for="{task_id}"]')).to_contain_text(f"Borrador {width}")
        expect(second.locator(f'label[for="{task_id}"] time')).to_have_attribute("datetime", "2030-04-02T14:30:00.000Z")
        assert second.evaluate("document.documentElement.scrollWidth <= innerWidth")
        first.close()
        second.close()
        print(f"Task conflict: two tabs, keyboard, no write on 409 and safe retry at {width}px")


def check_included_skill_guide(browser, url, state_path, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        try:
            page.goto(url, wait_until="networkidle")
            before = state_path.read_bytes()
            initial_requests = requests[:]
            page.locator("#skill-preview > summary").press("Enter")
            draft = page.get_by_label("Texto de la guía")
            guide_text = "---\nname: borrador\ndescription: Ejemplo local\n---\nTexto ficticio"
            draft.fill(guide_text)
            page.get_by_role("button", name="Previsualizar texto").press("Enter")
            expect(page.locator("#skill-preview-body")).to_have_text("Texto ficticio")
            draft.fill(guide_text + " aún por revisar")
            status = page.locator("#skill-preview-status")
            preview_status = status.inner_text()
            included = page.locator("#skill-verification-guide")
            toggle = included.locator("summary")
            toggle.press("Enter")
            expect(toggle).to_be_focused()
            expect(included.locator("ol li")).to_have_count(4)
            expect(included.locator("ol")).to_be_visible()
            expect(included).to_contain_text("Abrirla no realiza comprobaciones")
            expect(included.locator("a, button, form")).to_have_count(0)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            toggle.press("Space")
            expect(included.locator("ol")).to_be_hidden()
            expect(toggle).to_be_focused()
            expect(draft).to_have_value(guide_text + " aún por revisar")
            expect(page.locator("#skill-preview-body")).to_have_text("Texto ficticio")
            expect(status).to_have_text(preview_status)
            assert requests == initial_requests and state_path.read_bytes() == before
            print(f"Guía incluida: teclado, borrador y vista previa intactos, sin solicitudes a {width}px")
        finally:
            page.close()


def check_skill_preview(browser, url, state_path, watch_page):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    watch_page(page)
    posts = []
    page.on("request", lambda request: posts.append(request.url) if request.method == "POST" else None)
    try:
        page.goto(url)
        before = state_path.read_bytes()
        page.locator("#skill-preview > summary").press("Enter")
        form = page.get_by_label("Texto de la guía")
        submit = page.get_by_role("button", name="Previsualizar texto")
        status = page.locator("#skill-preview-status")
        result = page.locator("#skill-preview-result")
        body = '<b>Contenido literal</b>\n[Referencia](https://example.invalid/guia)'
        guide = "---\nname: Guía de ejemplo\ndescription: 'Descripción ficticia'\nmetadata:\n  demo: true\n---\n" + body
        form.fill(guide)
        submit.press("Enter")
        expect(result.get_by_role("heading", name="Guía de ejemplo")).to_be_visible()
        expect(result.get_by_text("Descripción ficticia")).to_be_visible()
        assert page.locator("#skill-preview-body").text_content() == body
        expect(result.locator("b, a")).to_have_count(0)
        form.fill(guide.replace("metadata:", "name: duplicado"))
        submit.press("Enter")
        expect(status).to_contain_text("repetidos")
        expect(result).to_be_hidden()
        form.fill(guide + "é" * 32768)
        submit.press("Enter")
        expect(status).to_contain_text("64 KiB")
        file = page.get_by_label("Archivo local SKILL.md")
        file.set_input_files({"name": "SKILL.md", "mimeType": "text/markdown", "buffer": b"x" * 65537})
        expect(status).to_contain_text("64 KiB")
        file.set_input_files({"name": "SKILL.md", "mimeType": "text/markdown", "buffer": b"\xff"})
        expect(status).to_contain_text("UTF-8")
        file.set_input_files({"name": "SKILL.md", "mimeType": "text/markdown", "buffer": guide.encode("utf-8")})
        expect(status).to_contain_text("Solo vista previa")
        expect(result).to_be_visible()
        assert not posts and state_path.read_bytes() == before
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print("SKILL.md: pegado, archivo UTF-8, límites, texto literal y vista previa sin escrituras")
    finally:
        page.close()


def check_tools(browser, url, calls, watch_page):
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        watch_page(page)
        page.goto(url + "/")
        repo = page.get_by_label("Repositorio público", exact=True)
        submit = page.get_by_role("button", name="Consultar GitHub")
        selected = f"Example/Repo-{width}"
        repo.fill(selected)
        submit.press("Enter")
        status = page.locator("#github-status")
        expect(status).to_have_text("Repositorio público verificado.")
        result = page.locator("#github-result")
        expect(result).to_contain_text("<b>main</b>")
        expect(result.locator("b")).to_have_count(0)
        expect(result.get_by_role("link", name=selected)).to_have_attribute("href", "https://github.com/" + selected)
        expect(page.locator("#guide-list li")).to_have_count(0)
        page.get_by_role("button", name="Guardar como guía local").press("Enter")
        expect(page.locator("#guide-status")).to_have_text("Guía guardada en este equipo.")
        count = len(calls)
        page.reload()
        page.get_by_role("button", name=f"Reutilizar guía de {selected}").press("Enter")
        expect(repo).to_have_value(selected)
        expect(repo).to_be_focused()
        assert len(calls) == count, "Reusing a guide must not call GitHub silently"
        edit = page.get_by_role("button", name=f"Revisar y editar guía de {selected}")
        edit.press("Enter")
        dialog = page.locator("#guide-editor")
        title = dialog.get_by_label("Título de la guía")
        expect(title).to_be_focused()
        assert len(calls) == count
        title.fill("<b>Guía editada</b>")
        dialog.get_by_label("Revisar las estrellas").uncheck()
        changed = selected + "-New"
        dialog.get_by_label("Repositorio de la guía").fill(changed)
        save = dialog.get_by_role("button", name="Guardar cambios")
        save.press("Enter")
        expect(dialog.locator("#guide-editor-status[data-error]")).to_contain_text("Verifica el nuevo repositorio")
        assert len(calls) == count
        verify = dialog.get_by_role("button", name="Verificar nuevo repositorio en GitHub")
        expect(verify).to_be_enabled()
        expect(verify).to_be_focused()
        verify.press("Enter")
        expect(dialog.get_by_role("status")).to_have_text("Nuevo repositorio verificado.")
        save.press("Enter")
        expect(dialog).to_be_hidden()
        page.reload()
        edited_button = page.get_by_role("button", name=f"Revisar y editar guía de {changed}")
        edited_button.press("Enter")
        expect(title).to_have_value("<b>Guía editada</b>")
        expect(dialog.get_by_label("Revisar las estrellas")).not_to_be_checked()
        # Native focus restoration may precede the app's asynchronous close
        # handler, which would otherwise move focus during the next keypress.
        dialog.evaluate("element => { element.addEventListener('close', () => { element.dataset.testClosed = 'yes'; }, {once: true}); }")
        title.press("Escape")
        expect(dialog).to_be_hidden()
        expect(dialog).to_have_attribute("data-test-closed", "yes")
        expect(edited_button).to_be_focused()
        assert calls[count:] == [changed]
        expect(page.locator("#guide-list b")).to_have_count(0)
        remove = page.get_by_role("button", name=f"Quitar guía de {changed}")
        page.keyboard.press("Tab")
        expect(remove).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#guide-status")).to_have_text("Guía retirada.")
        expect(page.locator("#guide-list li")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()


def check_provider_history(browser):
    """Send through the UI and exercise the real provider request in loopback."""
    calls = []
    local_reply = "Respuesta exclusiva de Ollama simulado"

    class OllamaStub(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, self.headers.get("Authorization"), payload))
            response = json.dumps({"message": {"content": local_reply}}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *_):
            pass

    with TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), OllamaStub) as stub:
        worker = Thread(target=stub.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        env = {"SUPERDOT_OLLAMA_MODEL": "ollama-prueba",
               "SUPERDOT_OLLAMA_BASE_URL": f"http://127.0.0.1:{stub.server_port}"}
        try:
            for width in (390, 1280):
                calls.clear()
                with create_server(0, Path(tmp) / f"history-{width}.json", env) as app:
                    thread = Thread(target=app.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                    thread.start()
                    url = f"http://127.0.0.1:{app.server_port}/"
                    page = browser.new_page(viewport={"width": width, "height": 844})
                    outside, errors = [], []

                    def local_only(route):
                        if route.request.url.startswith(url):
                            route.continue_()
                        else:
                            outside.append(route.request.url)
                            route.abort()

                    page.route("**/*", local_only)
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    try:
                        page.goto(url)
                        engine = page.locator("#provider")
                        messages = page.locator("#messages > p")
                        demo_reply = re.compile(r"^Modo demo:")
                        demo_message = f"DEMO-{width}-primer mensaje"
                        local_message = f"OLLAMA-{width}-mensaje único"
                        followup = f"DEMO-{width}-segundo mensaje"

                        def send(message):
                            page.get_by_label("Mensaje", exact=True).fill(message)
                            page.locator("#send").press("Enter")
                            expect(page.locator("#chat-status")).to_have_text("Respuesta guardada.")

                        expect(engine).to_have_value("demo")
                        for provider in ("gemini", "api"):
                            expect(engine.locator(f'option[value="{provider}"][disabled]')).to_have_count(1)
                        send(demo_message)
                        expect(messages).to_have_text([demo_message, demo_reply])
                        assert not calls

                        engine.select_option("ollama")
                        expect(page.locator("#messages .user")).to_have_count(0)
                        send(local_message)
                        local_history = [local_message, local_reply]
                        expect(messages).to_have_text(local_history)

                        engine.select_option("demo")
                        expect(messages).to_have_text([demo_message, demo_reply])
                        engine.select_option("ollama")
                        expect(messages).to_have_text(local_history)
                        page.reload()
                        expect(engine).to_have_value("ollama")
                        expect(messages).to_have_text(local_history)

                        engine.select_option("demo")
                        expect(messages).to_have_text([demo_message, demo_reply])
                        send(followup)
                        demo_history = [demo_message, demo_reply, followup, demo_reply]
                        expect(messages).to_have_text(demo_history)
                        page.reload()
                        expect(engine).to_have_value("demo")
                        expect(messages).to_have_text(demo_history)
                        history = page.get_by_role("searchbox", name="Buscar en esta conversación")
                        status = page.locator("#history-status")
                        recorded = page.request.get(url + "api/state").json()["messages"]
                        history.fill("SEGUNDO MENSAJE")
                        expect(messages).to_have_text([followup])
                        expect(status).to_have_text("1 mensaje encontrado.")
                        history.press("Tab")
                        clear = page.get_by_role("button", name="Limpiar búsqueda")
                        expect(clear).to_be_focused()
                        clear.press("Enter")
                        expect(history).to_be_focused()
                        expect(history).to_have_value("")
                        expect(messages).to_have_text(demo_history)
                        history.fill("primer mensaje")
                        expect(messages).to_have_text([demo_message])
                        history.press("Escape")
                        expect(history).to_be_focused()
                        expect(messages).to_have_text(demo_history)
                        history.fill("mensaje único")
                        expect(messages).to_have_count(0)
                        expect(status).to_have_text("No hay mensajes que coincidan en este motor.")
                        engine.select_option("ollama")
                        expect(history).to_have_value("")
                        expect(messages).to_have_text(local_history)
                        history.fill("ollama simulado")
                        expect(messages).to_have_text([local_reply])
                        page.reload()
                        expect(history).to_have_value("")
                        expect(engine).to_have_value("demo")
                        expect(messages).to_have_text(demo_history)
                        assert page.request.get(url + "api/state").json()["messages"] == recorded

                        assert calls == [("/api/chat", None, {
                            "model": "ollama-prueba", "stream": False,
                            "messages": [{"role": "user", "content": local_message}],
                        })]
                        assert not outside and not errors, (outside, errors)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        print(f"Provider history: Demo and loopback Ollama isolated before and after reload at {width}px")
                    finally:
                        page.close()
                        app.shutdown()
                        thread.join(timeout=2)
        finally:
            stub.shutdown()
            worker.join(timeout=2)



def check_task_filters(browser):
    for width in (390, 1280):
        with TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with create_server(0, state_path, {}) as server:
                worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                worker.start()
                url = f"http://127.0.0.1:{server.server_port}"
                page = browser.new_page(viewport={"width": width, "height": 844})
                try:
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
                    page.goto(url)
                    selector = page.get_by_label("Estado de los pendientes")
                    expect(selector).to_be_enabled()
                    empty = page.locator("#task-empty")
                    expect(empty).to_have_text("Añade tu primer pendiente.")
                    title = page.get_by_label("Nuevo pendiente")
                    title.fill("Ensayo abierto")
                    title.press("Enter")
                    expect(empty).to_be_empty()
                    expect(title).to_be_focused()
                    selector.press("End")
                    expect(selector).to_have_value("done")
                    expect(empty).to_have_text("No hay pendientes con este estado.")
                    expect(selector).to_be_focused()
                    selector.press("Tab")
                    period = page.get_by_label("Periodo de los pendientes")
                    expect(period).to_be_focused()
                    period.press("Tab")
                    page.get_by_label("Buscar pendiente por título").press("Tab")
                    order = page.get_by_label("Orden de los pendientes")
                    expect(order).to_be_focused()
                    order.press("Tab")
                    reset = page.get_by_role("button", name="Ver todos", exact=True)
                    expect(reset).to_be_focused()
                    reset.press("Enter")
                    expect(selector).to_be_focused()
                    expect(selector).to_have_value("all")
                    title.fill("Ensayo terminado")
                    title.press("Enter")
                    page.get_by_role("checkbox", name="Ensayo terminado").check()
                    expect(page.locator("#count")).to_have_text("1 abiertas")
                    before = state_path.read_bytes()
                    labels = page.locator("#task-list label")
                    order = labels.all_text_contents()
                    selector.press("Home")
                    selector.press("ArrowDown")
                    expect(selector).to_have_value("open")
                    expect(labels).to_have_text(["Ensayo abierto"])
                    selector.press("End")
                    expect(labels).to_have_text(["Ensayo terminado"])
                    expect(page.locator("#count")).to_have_text("1 abiertas")
                    selector.press("Home")
                    expect(labels).to_have_text(order)
                    assert state_path.read_bytes() == before
                    open_task = page.get_by_role("checkbox", name="Ensayo abierto", exact=True)
                    open_task.press("Space")
                    expect(open_task).to_be_checked()
                    expect(open_task).to_be_focused()
                    expect(page.locator("#count")).to_have_text("0 abiertas")
                    open_task.press("Space")
                    expect(open_task).not_to_be_checked()
                    expect(open_task).to_be_focused()
                    selector.press("ArrowDown")
                    expect(selector).to_have_value("open")
                    open_task.press("Space")
                    expect(open_task).to_have_count(0)
                    expect(selector).to_be_focused()
                    expect(page.locator("#count")).to_have_text("0 abiertas")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    print(f"Task filters and empty states: keyboard, focus and state intact at {width}px")
                finally:
                    page.close()
                    server.shutdown()
                    worker.join(timeout=2)


def check_task_priorities(browser):
    fixed = datetime(2030, 4, 1, 12, tzinfo=timezone.utc)
    due = "2030-04-02T14:30:00.000Z"
    fixtures = [
        {"id": "low", "title": "Ensayo bajo", "priority": "low"},
        {"id": "legacy", "title": "Ensayo anterior"},
        {"id": "normal-1", "title": "Ensayo normal A", "priority": "normal"},
        {"id": "normal-2", "title": "Ensayo normal B"},
        {"id": "done", "title": "Ensayo completado", "done": True, "priority": "high"},
        {"id": "undated", "title": "Ensayo sin fecha", "due": "", "priority": "high"},
        {"id": "other", "title": "Otra búsqueda", "priority": "high"},
    ]
    for width in (390, 1280):
        with TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state_path.write_text(json.dumps({"provider": "demo", "messages": [], "tasks": [
                {"due": due, "done": False, **task} for task in fixtures
            ]}), encoding="utf-8")
            with create_server(0, state_path, {}) as server:
                worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                worker.start()
                url = f"http://127.0.0.1:{server.server_port}"
                pages = [browser.new_page(viewport={"width": width, "height": 844}, timezone_id="UTC")
                         for _ in range(2)]
                first, second = pages
                try:
                    for page in pages:
                        page.clock.set_fixed_time(fixed)
                        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
                        page.goto(url)
                        page.get_by_role("button", name="Editar Ensayo anterior", exact=True).press("Enter")
                        expect(page.locator("#edit-priority")).to_have_value("normal")
                    first.locator("#edit-priority").press("Home")
                    first.locator("#save-edit").press("Enter")
                    expect(first.get_by_role("button", name="Editar Ensayo anterior", exact=True)).to_be_focused()
                    before = state_path.read_bytes()
                    second.locator("#edit-priority").press("End")
                    with second.expect_response(lambda response: response.url.endswith("/api/tasks/edit")) as conflict:
                        second.locator("#save-edit").press("Enter")
                    assert conflict.value.status == 409 and state_path.read_bytes() == before
                    review = second.locator("#edit-review")
                    expect(review).to_be_focused()
                    review.press("Enter")
                    expect(second.locator("#edit-saved-version")).to_contain_text("Prioridad Alta")
                    expect(second.locator("#edit-priority")).to_have_value("low")
                    second.keyboard.press("Escape")
                    first.reload()
                    expect(first.locator('label[for="task-legacy"] time')).to_have_attribute("datetime", due)
                    expect(first.locator("#task-legacy")).not_to_be_checked()
                    first.locator("#task-search").fill("ensayo")
                    first.locator("#task-filter").press("ArrowDown")
                    first.locator("#task-period").press("End")
                    rows = first.locator("#task-list input")
                    original = ["task-low", "task-legacy", "task-normal-1", "task-normal-2"]
                    expect(rows).to_have_count(len(original))
                    assert rows.evaluate_all("(rows) => rows.map(row => row.id)") == original
                    order = first.locator("#task-order")
                    order.press("End")
                    expect(order).to_be_focused()
                    expect(order).to_have_value("priority")
                    assert rows.evaluate_all("(rows) => rows.map(row => row.id)") == [
                        "task-legacy", "task-normal-1", "task-normal-2", "task-low"]
                    order.press("Home")
                    assert rows.evaluate_all("(rows) => rows.map(row => row.id)") == original
                    assert state_path.read_bytes() == before
                    assert first.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    print(f"Task priority: two tabs, keyboard, stable combined filters and persistence at {width}px")
                finally:
                    for page in pages:
                        page.close()
                    server.shutdown()
                    worker.join(timeout=2)


def check_task_week(browser):
    for width, zone, start in (
        (390, "America/Bogota", datetime(2030, 3, 9, 5, tzinfo=timezone.utc)),
        (1280, "America/New_York", datetime(2030, 3, 9, 5, tzinfo=timezone.utc)),
    ):
        local_start = start.astimezone(ZoneInfo(zone))
        end = (local_start + timedelta(days=7)).astimezone(timezone.utc)
        tasks = [
            ("antes", start - timedelta(seconds=1), False),
            ("hoy", start, False),
            ("sin fecha", None, False),
            ("último", end - timedelta(seconds=1), True),
            ("fuera", end, False),
        ]
        with TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state_path.write_text(json.dumps({"provider": "demo", "messages": [], "tasks": [
                {"id": str(i), "title": title, "due": due.isoformat() if due else "", "done": done}
                for i, (title, due, done) in enumerate(tasks)
            ]}), encoding="utf-8")
            with create_server(0, state_path, {}) as server:
                worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                worker.start()
                url = f"http://127.0.0.1:{server.server_port}"
                page = browser.new_page(viewport={"width": width, "height": 844}, timezone_id=zone)
                try:
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
                    page.clock.set_fixed_time(start + timedelta(hours=12))
                    page.goto(url)
                    before = state_path.read_bytes()
                    period = page.get_by_label("Periodo de los pendientes")
                    state = page.get_by_label("Estado de los pendientes")
                    rows = page.locator("#task-list label")
                    expect(period).to_be_enabled()
                    expect(rows).to_have_count(5)
                    order = rows.all_text_contents()
                    period.press("End")
                    expect(rows).to_have_text([re.compile("^hoy"), re.compile("^último")])
                    expect(page.locator("#count")).to_have_text("4 abiertas")
                    state.press("ArrowDown")
                    expect(rows).to_have_text([re.compile("^hoy")])
                    state.press("End")
                    expect(rows).to_have_text([re.compile("^último")])
                    period.press("Home")
                    expect(state).to_have_value("done")
                    expect(rows).to_have_count(1)
                    state.press("Home")
                    expect(rows).to_have_text(order)
                    page.clock.set_fixed_time(end + timedelta(days=1))
                    state.press("End")
                    period.press("End")
                    expect(page.locator("#task-empty")).to_contain_text("próximos 7 días")
                    period.press("Tab")
                    page.get_by_label("Buscar pendiente por título").press("Tab")
                    sort_control = page.get_by_label("Orden de los pendientes")
                    expect(sort_control).to_be_focused()
                    sort_control.press("Tab")
                    reset = page.get_by_role("button", name="Ver todos", exact=True)
                    expect(reset).to_be_focused()
                    reset.press("Enter")
                    expect(state).to_be_focused()
                    expect(state).to_have_value("all")
                    expect(period).to_have_value("all")
                    expect(rows).to_have_text(order)
                    search = page.get_by_label("Buscar pendiente por título")
                    search.fill("U\u0301LTIMO")
                    expect(rows).to_have_text([re.compile("^último")])
                    state.select_option("open")
                    expect(rows).to_have_count(0)
                    expect(page.locator("#task-empty")).to_contain_text("búsqueda")
                    search.press("Escape")
                    expect(search).to_be_focused()
                    expect(search).to_have_value("")
                    expect(state).to_have_value("open")
                    search.fill("<b>[.")
                    expect(rows).to_have_count(0)
                    search.press("Tab")
                    clear_search = page.get_by_role("button", name="Borrar búsqueda de pendientes")
                    expect(clear_search).to_be_focused()
                    clear_search.press("Enter")
                    expect(search).to_be_focused()
                    expect(search).to_have_value("")
                    assert state_path.read_bytes() == before
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    print(f"Seven-day task view: local midnight, combined state and DST ({zone}, {width}px)")
                finally:
                    page.close()
                    server.shutdown()
                    worker.join(timeout=2)


def check_reminder_pages_and_overdue_tasks(browser):
    fixed = datetime(2030, 1, 1, 12, tzinfo=timezone.utc)
    for width in (390, 1280):
        with TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            times = [fixed - timedelta(seconds=1), fixed, fixed + timedelta(seconds=20), None,
                     fixed - timedelta(seconds=1)]
            state_path.write_text(json.dumps({
                "provider": "demo", "messages": [],
                "tasks": [
                    {"id": f"task{i}", "title": f"Prueba {i}",
                     "due": due.isoformat() if due else "", "done": i == 4}
                    for i, due in enumerate(times)
                ],
                "reminders": [
                    {"id": f"r{i}", "title": f"{'Turno' if i<=41 else 'Otro'} {i:02d}",
                     "due": f"2030-02-01T12:{i:02d}:00Z", "status": "scheduled"}
                    for i in range(1, 46)
                ]
            }), encoding="utf-8")
            with create_server(0, state_path, {}, clock=lambda: fixed) as server:
                worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                worker.start()
                url = f"http://127.0.0.1:{server.server_port}"
                page = browser.new_page(viewport={"width": width, "height": 844}, timezone_id="America/Bogota")
                try:
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
                    page.clock.install(time=fixed)
                    page.clock.pause_at(fixed + timedelta(seconds=1))
                    page.clock.set_fixed_time(fixed)
                    page.goto(url)
                    badges = page.locator("#task-list .task-overdue:visible")
                    expect(badges).to_have_count(1)
                    expect(page.locator("#task-task0")).to_have_accessible_description("Vencido")
                    expect(page.locator("#task-task2")).not_to_have_accessible_description("Vencido")
                    page.clock.set_fixed_time(fixed + timedelta(seconds=30))
                    page.evaluate("window.dispatchEvent(new Event('focus'))")
                    expect(badges).to_have_count(3)
                    expect(page.locator("#task-task2")).to_have_accessible_description("Vencido")
                    expect(page.locator("#task-task4")).not_to_have_accessible_description("Vencido")

                    rows = page.locator("#reminder-list > li strong")
                    previous = page.get_by_role("button", name="Recordatorios anteriores")
                    following = page.get_by_role("button", name="Recordatorios siguientes")
                    reminder_range = page.locator("#reminder-page-range")
                    search = page.get_by_label("Buscar recordatorio", exact=True)
                    status = page.get_by_label("Estado de recordatorios", exact=True)
                    expect(rows).to_have_count(20)
                    expect(reminder_range).to_have_text("1–20 de 45 recordatorios que coinciden.")
                    expect(previous).to_have_attribute("aria-disabled", "true")
                    original = state_path.read_bytes()
                    reminder_requests = []
                    page.on("request", lambda request: reminder_requests.append(request.method)
                            if "/api/reminders" in request.url else None)
                    download_button = page.get_by_role("button", name="Descargar resumen de recordatorios")
                    following.press("Enter")
                    expect(reminder_range).to_have_text("21–40 de 45 recordatorios que coinciden.")
                    with page.expect_download() as summary:
                        download_button.press("Enter")
                    assert summary.value.suggested_filename == "super-dot-resumen-recordatorios.json"
                    assert json.loads(summary.value.path().read_text(encoding="utf-8")) == {
                        "version": 1,
                        "counts": {"scheduled": 45, "paused": 0, "delivered": 0, "cancelled": 0},
                    }
                    assert state_path.read_bytes() == original
                    assert reminder_requests == []
                    previous.press("Enter")
                    with page.expect_request_finished(
                        lambda request: request.url.endswith("/api/reminders/cancel"), timeout=10000
                    ) as cancel:
                        following.press("Enter")
                        expect(following).to_be_focused()
                        expect(reminder_range).to_have_text("21–40 de 45 recordatorios que coinciden.")
                        expect(rows.first).to_have_text("Turno 21")
                        following.press("Enter")
                        expect(rows).to_have_count(5)
                        expect(following).to_have_attribute("aria-disabled", "true")
                        following.press("Enter")
                        expect(rows).to_have_count(5)
                        previous.press("Enter")
                        expect(reminder_range).to_have_text("21–40 de 45 recordatorios que coinciden.")
                        status.press("ArrowDown")
                        expect(reminder_range).to_have_text("1–20 de 45 recordatorios que coinciden.")
                        search.fill("turno")
                        expect(reminder_range).to_have_text("1–20 de 41 recordatorios que coinciden.")
                        following.press("Enter")
                        following.press("Enter")
                        expect(rows).to_have_text(["Turno 41"])
                        assert state_path.read_bytes() == original
                        page.get_by_role("button", name="Cancelar recordatorio Turno 41", exact=True).press("Enter")
                    assert cancel.value.method == "POST"
                    assert reminder_requests == ["POST"]
                    expect(reminder_range).to_have_text("21–40 de 40 recordatorios que coinciden.")
                    expect(status).to_be_focused()
                    expect(search).to_have_value("turno")
                    search.fill("otro")
                    expect(rows).to_have_count(4)
                    expect(following).to_be_hidden()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                    print(f"Reminder pages and overdue tasks: 45 synthetic reminders, focus and clock at {width}px")
                finally:
                    page.close()
                    server.shutdown()
                    worker.join(timeout=2)


def main():
    now = [datetime(2030, 1, 1, 12, tzinfo=timezone.utc)]
    tool_calls = []

    def fake_github(repository):
        tool_calls.append(repository)
        return {"repository": repository, "branch": "<b>main</b>", "stars": 4}

    with TemporaryDirectory() as tmp, create_server(
        0, Path(tmp) / "state.json", {}, clock=lambda: now[0], github_inspector=fake_github
    ) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                executable = os.environ.get("CHROMIUM_PATH")
                browser = playwright.chromium.launch(
                    **({"executable_path": executable} if executable else {})
                )
                check_task_priorities(browser)
                check_task_filters(browser)
                check_task_week(browser)
                check_reminder_pages_and_overdue_tasks(browser)
                check_provider_history(browser)
                page = browser.new_page(
                    viewport={"width": 390, "height": 844}, timezone_id="America/New_York"
                )
                errors, remote = [], []
                page.on("pageerror", lambda exc: errors.append(str(exc)))

                def local_only(route):
                    if route.request.url.startswith(url + "/"):
                        route.continue_()
                    else:
                        remote.append(route.request.url)
                        route.abort()

                page.route("**/*", local_only)
                page.goto(url + "/")
                expect(page.locator("#provider")).to_have_value("demo")
                for provider in ("ollama", "gemini", "api"):
                    expect(page.locator(f'#provider option[value="{provider}"][disabled]')).to_have_count(1)
                probe = "<b>Texto de prueba</b>"
                page.get_by_label("Mensaje", exact=True).fill(probe)
                page.locator("#send").press("Enter")
                expect(page.locator("#chat-status")).to_have_text("Respuesta guardada.")
                expect(page.locator("#messages .user")).to_have_text(probe)
                expect(page.locator("#messages .user b")).to_have_count(0)
                expect(page.locator("#messages .assistant").last).to_contain_text("Modo demo")
                expect(page.locator("#message")).to_be_focused()
                page.get_by_label("Nuevo pendiente").fill("Ensayo local")
                page.locator("#add").press("Enter")
                task = page.get_by_role("checkbox", name="Ensayo local")
                expect(task).not_to_be_checked()
                task_id = task.get_attribute("id")
                assert task_id and task_id.startswith("task-")
                task.press("Space")
                expect(task).to_be_checked()
                expect(page.locator("#count")).to_have_text("0 abiertas")
                page.reload()
                expect(task).to_have_attribute("id", task_id)
                expect(task).to_be_checked()
                expect(page.locator("#messages .user")).to_have_text(probe)
                for width in (390, 1280):
                    page.set_viewport_size({"width": width, "height": 844})
                    edit = page.get_by_role("button", name="Editar ")
                    title = page.locator("#edit-title")
                    due = page.locator("#edit-due")
                    edit.press("Enter")
                    expect(title).to_be_focused()
                    old = title.input_value()
                    title.fill("Descartar")
                    if width == 390:
                        title.press("Escape")
                    else:
                        page.locator("#cancel-edit").press("Enter")
                    expect(edit).to_be_focused()
                    page.reload()
                    edit.press("Enter")
                    expect(title).to_have_value(old)
                    title.fill(f"Ensayo {width}")
                    if width == 390:
                        due.fill("2030-02-01T14:30")
                    else:
                        expect(due).to_have_value("2030-02-01T14:30")
                        page.locator("#clear-date").press("Enter")
                    title.press("Enter")
                    expect(edit).to_be_focused()
                    page.reload()
                    updated = page.get_by_role("checkbox", name=f"Ensayo {width}")
                    expect(updated).to_have_attribute("id", task_id)
                    expect(updated).to_be_checked()
                    expect(page.locator("#task-list time")).to_have_count(int(width == 390))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                # 01:30 occurs twice on this date. Seed the second occurrence.
                original_due = "2030-11-03T06:30:00Z"
                response = page.request.post(url + "/api/tasks", data={
                    "title": "Cambio de hora", "due": original_due,
                })
                assert response.ok
                page.reload()
                page.get_by_role("button", name="Editar Cambio de hora").press("Enter")
                expect(due).to_have_value("2030-11-03T01:30")
                title.fill("Título corregido")
                before = (Path(tmp) / "state.json").read_bytes()
                page.route("**/api/tasks/edit", lambda route: route.fulfill(
                    status=503, json={"error": "No se pudo guardar."}
                ), times=1)
                title.press("Enter")
                expect(page.locator("#edit-status")).to_have_text("No se pudo guardar.")
                expect(title).to_be_focused()
                expect(title).to_have_value("Título corregido")
                expect(due).to_have_value("2030-11-03T01:30")
                assert (Path(tmp) / "state.json").read_bytes() == before

                title.press("Enter")
                expect(page.get_by_role("button", name="Editar Título corregido")).to_be_focused()
                page.reload()
                expect(page.get_by_role("checkbox", name="Título corregido")).not_to_be_checked()
                expect(page.locator("#task-list time")).to_have_attribute("datetime", original_due)
                check_reminders(page, Path(tmp) / "state.json", now)
                check_recurring_reminders(page, Path(tmp) / "state.json", now)
                check_reminder_filters(page, Path(tmp) / "state.json")
                state_path = Path(tmp) / "state.json"
                check_export(page, state_path)
                stored = json.loads(state_path.read_bytes())
                stored["reminders"] = [{"id": "conservar", "title": "Conservar", "status": "cancelled", "due": "2030-01-01T12:30:00Z"}]
                state_path.write_text(json.dumps(stored), encoding="utf-8")

                def watch_page(other):
                    other.on("pageerror", lambda exc: errors.append(str(exc)))
                    other.route("**/*", local_only)

                check_restore(browser, url, state_path, watch_page)
                check_skill_preview(browser, url, state_path, watch_page)
                check_included_skill_guide(browser, url, state_path, watch_page)
                check_tools(browser, url, tool_calls, watch_page)
                check_task_conflict(browser, url, state_path, watch_page)
                check_public_search(browser, url, watch_page)
                check_public_readme(browser, url, watch_page)
                check_connector_drafts(browser, url, watch_page)
                check_tool_catalog(browser, url, watch_page)
                check_catalog_failure(browser, url, watch_page)
                check_youtube_demo(browser, url, watch_page)
                check_discord_demo(browser, url, watch_page)
                check_demo_write(browser, url, watch_page)
                assert tool_calls == ["Example/Repo-390", "Example/Repo-390-New",
                                      "Example/Repo-1280", "Example/Repo-1280-New"]
                print("Guides: review, edit, verify, reload and delete at 390/1280px")
                assert not errors and not remote, (errors, remote)
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)


if __name__ == "__main__":
    main()
    print("Chromium: demo, tasks, persistence and 390/1280px passed")
