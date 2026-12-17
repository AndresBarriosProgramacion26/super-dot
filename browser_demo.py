"""Optional, isolated Chromium tabs for fixed offline fixtures."""
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from html import escape

FIXTURES = {
    "library": ("Biblioteca Demo", "Catálogo ficticio de libros para una prueba local."),
    "garden": ("Jardín Demo", "Mapa ficticio de un jardín para una prueba local."),
}
FIXTURE_ORIGIN = "https://super-dot-demo.invalid/"
MAX_TABS = 3
STARTUP_TIMEOUT = 20000
NAVIGATION_TIMEOUT = 5000
CSP = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


def serve_fixture(route):
    """Fulfill only top-level fixture documents, with no network fallback."""
    request = route.request
    fixture = FIXTURES.get(request.url.removeprefix(FIXTURE_ORIGIN)) if request.url.startswith(FIXTURE_ORIGIN) else None
    if (fixture is None or request.method != "GET" or not request.is_navigation_request()
            or request.resource_type != "document" or request.frame.parent_frame is not None):
        route.abort("blockedbyclient")
        return
    title, body = fixture
    route.fulfill(status=200, headers={"Content-Type": "text/html; charset=utf-8",
                                      "Content-Security-Policy": CSP, "Cache-Control": "no-store"},
                  body=f'<!doctype html><html lang="es"><meta charset="utf-8">'
                       f'<title>{escape(title)}</title><h1>{escape(title)}</h1><p>{escape(body)}</p>')


class BrowserDemoError(ValueError):
    pass


class BrowserDemo:
    def __init__(self, enabled, executable=None):
        self.enabled = enabled
        self.executable = executable
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="demo-chromium")
        self._gate = threading.Lock()
        self._closed = False
        self._playwright = self._browser = self._context = None
        self._tabs = {}

    def request(self, action, value=None):
        # A single Playwright thread owns every page and context. Avoid request queues.
        if not self._gate.acquire(blocking=False):
            raise BrowserDemoError("El navegador Demo está ocupado. Intenta de nuevo.")
        try:
            if self._closed:
                raise BrowserDemoError("El servidor está cerrando el navegador Demo.")
            if action == "list":
                return self._snapshot()
            if not self.enabled:
                raise BrowserDemoError("El navegador Demo está desactivado en el servidor.")
            return self._executor.submit(self._apply, action, value).result()
        finally:
            self._gate.release()

    def shutdown(self):
        with self._gate:
            if not self._closed:
                self._closed = True
                try:
                    if self._playwright is not None:
                        self._executor.submit(self._close_session).result()
                finally:
                    self._executor.shutdown(wait=True)

    def _snapshot(self):
        return {"enabled": self.enabled, "active": self._context is not None, "limit": MAX_TABS,
                "fixtures": [{"id": key, "title": title} for key, (title, _) in FIXTURES.items()],
                "tabs": [{"id": key, "title": title} for key, (_, title) in self._tabs.items()]}

    def _apply(self, action, value):
        if action == "open":
            if not isinstance(value, str) or value not in FIXTURES:
                raise BrowserDemoError("Elige una página Demo del catálogo.")
            if len(self._tabs) >= MAX_TABS:
                raise BrowserDemoError("Ya hay tres pestañas Demo. Cierra una para continuar.")
            self._open(value)
        elif action == "close-tab":
            if not isinstance(value, str) or value not in self._tabs:
                raise BrowserDemoError("Esa pestaña Demo ya no está abierta.")
            page, _ = self._tabs.pop(value)
            if not self._tabs:
                self._close_session()
            else:
                try:
                    page.close()
                except Exception:
                    self._close_session()
                    raise BrowserDemoError("La sesión Demo se cerró al perder la pestaña.") from None
        elif action == "close-session":
            self._close_session()
        else:
            raise BrowserDemoError("Acción de navegador Demo desconocida.")
        return self._snapshot()

    def _open(self, fixture):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise BrowserDemoError("Instala Playwright y Chromium para abrir pestañas Demo.") from None

        if self._context is None:
            try:
                self._playwright = sync_playwright().start()
                # Do not pass application configuration or credentials to Chromium.
                browser_env = {name: os.environ[name] for name in
                               ("PATH", "LANG", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LD_LIBRARY_PATH")
                               if name in os.environ}
                self._browser = self._playwright.chromium.launch(
                    executable_path=self.executable, headless=True, chromium_sandbox=True,
                    timeout=STARTUP_TIMEOUT, env=browser_env,
                    args=["--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"],
                )
                self._context = self._browser.new_context(
                    offline=True, java_script_enabled=False, service_workers="block", accept_downloads=False,
                )
                self._context.set_default_timeout(NAVIGATION_TIMEOUT)
                self._context.route("**/*", serve_fixture)
            except Exception:
                self._close_session()
                raise BrowserDemoError("No se pudo iniciar Chromium con sandbox. Revisa la instalación de Playwright y Chromium.") from None
        try:
            page = self._context.new_page()
            page.goto(FIXTURE_ORIGIN + fixture, wait_until="load", timeout=NAVIGATION_TIMEOUT)
            title = page.title()
            if title != FIXTURES[fixture][0]:
                raise BrowserDemoError("La página Demo devolvió un título inesperado.")
            self._tabs[uuid.uuid4().hex] = (page, title)
        except Exception:
            self._close_session()
            raise BrowserDemoError("No se pudo abrir la página Demo. La sesión se cerró.") from None

    def _close_session(self):
        # Close every layer even when a Chromium process has already exited.
        for resource, method in ((self._context, "close"), (self._browser, "close"),
                                 (self._playwright, "stop")):
            if resource is not None:
                try:
                    getattr(resource, method)()
                except Exception:
                    pass
        self._tabs.clear()
        self._context = self._browser = self._playwright = None
