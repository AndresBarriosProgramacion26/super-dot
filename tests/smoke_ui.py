"""Smoke-test the offline Super Dot UI with a real Chromium browser."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import create_server


def main():
    with TemporaryDirectory() as tmp, create_server(0, Path(tmp) / "state.json", {}) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                executable = os.environ.get("CHROMIUM_PATH")
                browser = playwright.chromium.launch(
                    **({"executable_path": executable} if executable else {})
                )
                page = browser.new_page(viewport={"width": 390, "height": 844})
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
                task.press("Space")
                expect(task).to_be_checked()
                expect(page.locator("#count")).to_have_text("0 abiertas")
                page.reload()
                expect(task).to_be_checked()
                expect(page.locator("#messages .user")).to_have_text(probe)
                for width in (390, 1280):
                    page.set_viewport_size({"width": width, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                assert not errors and not remote, (errors, remote)
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)


if __name__ == "__main__":
    main()
    print("Chromium: demo, tasks, persistence and 390/1280px passed")
