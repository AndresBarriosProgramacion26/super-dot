"""Exercise authorized repository reads in Chromium with a simulated GitHub."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from smoke_ui import create_server, expect, sync_playwright
import server


def check(browser, width):
    now = [100]
    requests = []
    owner = {"id": 10, "login": "Cuenta-Ficticia", "type": "User"}

    def github(url, form=None, token=None):
        requests.append(url)
        if url == server.GITHUB_DEVICE_URL:
            return dict(device_code="synthetic_device_code", user_code="TEST-1234", expires_in=60, interval=1)
        if url == server.GITHUB_TOKEN_URL:
            return dict(access_token="synthetic_access_token", token_type="bearer")
        if url == server.GITHUB_IDENTITY_URL:
            return owner
        if url == server.GITHUB_INSTALLATIONS_URL + "?per_page=25&page=1":
            return dict(total_count=2, installations=[
                dict(id=i, account=owner, repository_selection=scope, suspended_at=None)
                for i, scope in ((1, "all"), (2, "selected"))
            ])
        assert url == server.GITHUB_INSTALLATIONS_URL + "/1/repositories?per_page=25&page=1"
        return dict(total_count=30, repositories=[
            dict(full_name="Cuenta-Ficticia/privado", owner=owner, visibility="private")
        ])

    with TemporaryDirectory() as tmp, patch.object(server, "github_account_request", github):
        state = Path(tmp) / "state.json"
        with create_server(0, state, {"SUPERDOT_GITHUB_APP_CLIENT_ID": "SyntheticApp123"},
                           account_clock=lambda: now[0]) as app:
            worker = Thread(target=app.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            worker.start()
            url = f"http://127.0.0.1:{app.server_port}/"
            page = browser.new_page(viewport={"width": width, "height": 844})
            remote = []

            def local_only(route):
                if route.request.url.startswith(url):
                    route.continue_()
                else:
                    remote.append(route.request.url)
                    route.abort()

            page.route("**/*", local_only)
            try:
                page.goto(url)
                load = page.get_by_role("button", name="Consultar instalaciones personales")
                expect(load).to_be_disabled()
                assert not requests
                page.get_by_role("button", name="Iniciar autorización").press("Enter")
                expect(page.locator("#github-account-code")).to_have_text("TEST-1234")
                now[0] += 1
                poll = page.get_by_role("button", name="Comprobar autorización")
                expect(poll).to_be_enabled()
                poll.press("Enter")
                expect(load).to_be_enabled()
                page.reload()
                expect(load).to_be_enabled()
                assert len(requests) == 3
                load.press("Enter")
                button = page.get_by_role("button", name="Consultar repositorios de la instalación 1", exact=True)
                expect(button).to_be_focused()
                expect(page.locator("#github-installations")).to_contain_text("seleccionados")
                button.press("Enter")
                expect(page.locator("#github-owned")).to_have_text("Cuenta-Ficticia/privado · privado")
                expect(page.locator("#github-owned-heading")).to_be_focused()
                expect(page.locator("#github-access-status")).to_contain_text("fuera de la primera página")
                page.get_by_role("button", name="Desconectar de Super Dot").press("Enter")
                expect(load).to_be_disabled()
                expect(page.locator("#github-owned")).to_be_empty()
                assert len(requests) == 6 and not remote and not state.exists()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            finally:
                page.close()
                app.shutdown()
                worker.join(timeout=2)


if __name__ == "__main__":
    executable = os.environ.get("CHROMIUM_PATH")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**({"executable_path": executable} if executable else {}))
        for viewport in (390, 1280):
            check(browser, viewport)
            print(f"PASS GitHub authorized read: keyboard, passive reload, pagination and disconnect at {viewport}px")
        browser.close()
