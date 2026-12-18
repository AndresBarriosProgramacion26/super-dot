"""Opt-in check of fixed public sources; not part of the offline test suite."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import create_server


def main():
    # Browser-equivalent same-origin POSTs; the server uses read-only public GETs.
    local_client = build_opener(ProxyHandler({}))
    with TemporaryDirectory() as tmp, create_server(0, Path(tmp) / "state.json") as app:
        worker = Thread(target=app.serve_forever, daemon=True)
        worker.start()
        origin = f"http://127.0.0.1:{app.server_port}"

        def call(route, body):
            request = Request(origin + route, json.dumps(body).encode(), {
                "Content-Type": "application/json", "Origin": origin,
            })
            with local_client.open(request, timeout=12) as response:
                return json.load(response)

        try:
            readme = call("/api/tools/github-readme", {"repository": "AndresBarriosProgramacion26/pulso-qa"})
            assert readme["text"].startswith("# Pulso QA") and "JUnit" in readme["text"]
            assert readme["source"] == "https://github.com/AndresBarriosProgramacion26/pulso-qa#readme"
            print("README público: Pulso QA y enlace verificados.")
            for source, domain in (("wikipedia", "es.wikipedia.org"), ("wikivoyage", "es.wikivoyage.org")):
                pages = call("/api/tools/public-search", {"source": source, "query": "Cartagena de Indias"})["results"]
                assert 1 <= len(pages) <= 5
                assert all(row["url"].startswith(f"https://{domain}/?curid=") for row in pages)
                assert any("Cartagena" in row["title"] for row in pages)
                print(f"{source}: {len(pages)} resultados públicos y enlaces verificados.")
            assert not (Path(tmp) / "state.json").exists()
        finally:
            app.shutdown()
            worker.join(timeout=2)


if __name__ == "__main__":
    main()
