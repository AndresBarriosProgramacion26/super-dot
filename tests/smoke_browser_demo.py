"""Optional integration suite. Both the UI and managed tabs use real Chromium."""
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from smoke_ui import create_server, expect, sync_playwright
from playwright.sync_api import Error
import browser_demo


def verify_request_blocking(executable):
    observed = []
    unexpected = []

    class Trap(BaseHTTPRequestHandler):
        def do_GET(self):
            unexpected.append(self.path)
            self.send_error(404)

        def log_message(self, *_):
            pass

    original = browser_demo.serve_fixture

    def observe(route):
        observed.append(route.request.url)
        original(route)

    with ThreadingHTTPServer(("127.0.0.1", 0), Trap) as trap, patch.object(browser_demo, "serve_fixture", observe):
        thread = Thread(target=trap.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        demo = browser_demo.BrowserDemo(True, executable)
        blocked = f"http://127.0.0.1:{trap.server_port}"
        try:
            state = demo.request("open", "library")
            assert state["tabs"][0]["title"] == "Biblioteca Demo"

            def probe():
                context = demo._context
                assert len(context.pages) == 1
                page = context.new_page()
                page.set_content(f'<img src="{blocked}/subresource">')
                try:
                    page.goto(blocked + "/navigation")
                    raise AssertionError("navigation unexpectedly succeeded")
                except Error as error:
                    assert "ERR_BLOCKED_BY_CLIENT" in str(error)
                page.close()

            demo._executor.submit(probe).result()
            assert blocked + "/subresource" in observed and blocked + "/navigation" in observed
            assert not unexpected
            assert demo.request("close-session")["tabs"] == []
            reopened = demo.request("open", "library")
            assert reopened["tabs"][0]["id"] != state["tabs"][0]["id"]
            assert demo._executor.submit(lambda: len(demo._context.pages)).result() == 1
            print("Chromium isolation: blocked navigation and image before HTTP, fresh context after close")
        finally:
            demo.shutdown()
            trap.shutdown()
            thread.join(timeout=2)


def check_ui(browser, executable, width):
    with TemporaryDirectory() as tmp:
        env = {"SUPERDOT_BROWSER_DEMO": "1"}
        if executable:
            env["SUPERDOT_DEMO_CHROMIUM"] = executable
        path = Path(tmp) / "state.json"
        with create_server(0, path, env) as app:
            thread = Thread(target=app.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{app.server_port}/"
            page = browser.new_page(viewport={"width": width, "height": 844})
            remote = []
            def guard(route):
                if route.request.url.startswith(url):
                    route.continue_()
                else:
                    remote.append(route.request.url)
                    route.abort()
            page.route("**/*", guard)
            try:
                page.goto(url)
                status = page.locator("#browser-demo-status")
                open_tab = page.get_by_role("button", name="Abrir pestaña Demo")
                tabs = page.locator("#browser-demo-tabs li")
                close_session = page.get_by_role("button", name="Cerrar sesión de Chromium")
                expect(status).to_have_text("Sin sesión de Chromium.")
                expect(open_tab).to_be_enabled()
                open_tab.press("Enter")
                expect(tabs.nth(0)).to_contain_text("Biblioteca Demo")
                fixture = page.get_by_label("Página Demo")
                fixture.focus()
                fixture.press("End")
                expect(fixture).to_have_value("garden")
                open_tab.press("Enter")
                expect(tabs.nth(1)).to_contain_text("Jardín Demo")
                open_tab.press("Enter")
                expect(tabs).to_have_count(3)
                expect(open_tab).to_be_disabled()
                page.get_by_role("button", name="Cerrar pestaña Biblioteca Demo", exact=False).press("Enter")
                expect(tabs).to_have_count(2)
                close_session.press("Enter")
                expect(tabs).to_have_count(0)
                expect(status).to_have_text("Sin sesión de Chromium.")
                page.reload()
                expect(status).to_have_text("Sin sesión de Chromium.")
                expect(tabs).to_have_count(0)
                assert not remote and not path.exists()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                print(f"Browser Demo UI: keyboard, real titles, three-tab limit and session close at {width}px")
            finally:
                page.close()
                app.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    configured = os.environ.get("CHROMIUM_PATH")
    executable = str(Path(configured).resolve()) if configured else None
    verify_request_blocking(executable)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, chromium_sandbox=True)
        for width in (390, 1280):
            check_ui(browser, executable, width)
        browser.close()
