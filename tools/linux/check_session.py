"""Use only synthetic data in the offline Debian integration test."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import time

import bfo
from verify import visit


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<title>Test page</title>Online")

    def log_message(self, *args):
        pass


def check_session():
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server, tempfile.TemporaryDirectory() as profile:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/saved"
        default = Path(profile) / "Default"
        default.mkdir()
        (default / "Preferences").write_text(json.dumps({"session": {"restore_on_startup": 1}}))
        bookmark = {"type": "url", "name": "Saved test page", "url": url, "id": "8"}
        roots = {name: {"type": "folder", "name": name, "id": str(i),
                        "children": [bookmark] if i == 1 else []}
                 for i, name in enumerate(("bookmark_bar", "other", "synced"), 1)}
        (default / "Bookmarks").write_text(json.dumps({"version": 1, "roots": roots}))

        def inspect(call):
            def evaluate(expr):
                result = call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
                return result["result"].get("value")

            for _ in range(60):
                if evaluate("location.href") == url and evaluate("document.readyState") == "complete":
                    break
                time.sleep(0.05)
            assert evaluate("location.href") == url, "Saved tab did not reopen"
            if first:
                evaluate("localStorage.setItem('draft', 'example'); document.cookie='demo=kept; Max-Age=3600'")
            assert evaluate("localStorage.getItem('draft')") == "example", "Site data changed"
            assert evaluate("document.cookie") == "demo=kept", "Cookie changed"
            assert evaluate("fetch('/ping').then(response => response.ok)") is True, "App request failed"

        first = True
        visit(profile, inspect, url)
        first = False
        for mode in ("stock", "quick", "recommended", "origin", "boost", "performance", "privacy", "stock"):
            current, _ = bfo.read_state()
            if current != bfo.preset(mode):
                bfo.commit(current, bfo.preset(mode))
            visit(profile, inspect)
            saved = json.loads((default / "Bookmarks").read_text())["roots"]["bookmark_bar"]["children"]
            assert any(row.get("url") == url for row in saved), "Missing bookmark"
            print(f"{mode}: restored tab, bookmark, persistent cookie, draft and app request OK")
        server.shutdown()
