"""Read brave://policy in a fresh headless browser in the offline test image."""
import json
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

import websocket

POLICY = Path("/etc/brave/policies/managed/brave-free-origin.json")
ROWS = r"""
(() => {
    const rows = [];
    function walk(root) {
        for (const element of root.querySelectorAll("*")) {
            if (element.tagName === "POLICY-ROW") {
                rows.push(element.shadowRoot.querySelector(".row").innerText.split("\n"));
            } else if (element.shadowRoot) {
                walk(element.shadowRoot);
            }
        }
    }
    walk(document);
    return rows.length ? rows.filter(row => row.includes("Platform")) : null;
})()
"""


def inspect_page(directory, inspect):
    port_file = Path(directory) / "DevToolsActivePort"
    deadline = time.monotonic() + 15
    page = None
    while page is None:
        if time.monotonic() > deadline:
            raise RuntimeError("Brave did not open a tab")
        time.sleep(0.1)
        if not port_file.exists():
            continue
        # DevTools can publish its port before the first page exists.
        lines = port_file.read_text().splitlines()
        if not lines:
            continue
        with urllib.request.urlopen(f"http://127.0.0.1:{lines[0]}/json", timeout=5) as response:
            page = next((tab for tab in json.load(response) if tab["type"] == "page"), None)
    socket = websocket.create_connection(page["webSocketDebuggerUrl"], suppress_origin=True, timeout=5)

    def call(method, **params):
        socket.send(json.dumps(dict(id=1, method=method, params=params)))
        while True:
            reply = json.loads(socket.recv())
            if reply.get("id") == 1:
                return reply["result"]

    try:
        return inspect(call)
    finally:
        # Ask Brave to finish writing the test profile before removing it.
        # Terminating the launcher alone can leave child processes writing.
        try:
            socket.send(json.dumps(dict(id=2, method="Browser.close")))
        finally:
            socket.close()


def browser_rows(call):
    call("Page.navigate", url="brave://policy/")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = call("Runtime.evaluate", expression=ROWS, returnByValue=True)
        rows = result["result"].get("value")
        if rows is not None:
            return rows
        time.sleep(0.1)
    raise RuntimeError("No policy table found. Check the browser version and page markup.")


def visit(profile, inspect, *urls):
    if not Path("/.dockerenv").exists() or set(Path("/sys/class/net").iterdir()) != {Path("/sys/class/net/lo")}:
        raise RuntimeError("Only run this test in the disposable Docker image with --network none")
    port_file = Path(profile) / "DevToolsActivePort"
    port_file.unlink(missing_ok=True)
    # Docker isolates the test browser. Only internal and loopback pages are opened.
    browser = subprocess.Popen([
        "brave-browser", "--headless", "--no-sandbox", "--disable-gpu", "--no-first-run",
        "--disable-background-networking", "--user-data-dir=" + profile, "--remote-debugging-port=0",
        "--lang=en-US", *urls,
    ], stderr=subprocess.DEVNULL)
    try:
        result = inspect_page(profile, inspect)
        browser.wait(timeout=10)
        return result
    finally:
        if browser.poll() is None:
            browser.terminate()
            browser.wait(timeout=10)


def check_brave():
    policies = json.loads(POLICY.read_bytes()) if POLICY.exists() else {}
    expected = {key: value if isinstance(value, str) else json.dumps(value) for key, value in policies.items()}
    subprocess.run(["brave-browser", "--version"], check=True)
    with tempfile.TemporaryDirectory() as profile:
        rows = visit(profile, browser_rows, "about:blank")
    accepted = {r[0]: r[1] for r in rows if r[2:] == ["Platform", "Machine", "Mandatory", "OK"]}
    if len(accepted) != len(rows) or accepted != expected:
        for row in rows:
            if row[0] not in accepted or accepted[row[0]] != expected.get(row[0]):
                print(row)
        raise RuntimeError(f"Check these policies in Brave: {sorted(expected.keys() - accepted.keys())}")
    print(f"  brave://policy verified {len(rows)} settings (Platform / Machine / Mandatory / OK).")


if __name__ == "__main__":
    check_brave()
