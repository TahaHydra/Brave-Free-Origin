"""Integration test for the disposable Docker test image, under Xvfb."""
from pathlib import Path
import subprocess
import time
import tkinter as tk
from tkinter import messagebox
from unittest.mock import patch

import bfo
from verify import check_brave
from check_session import check_session


def main():
    if not Path("/.dockerenv").exists() or bfo.FILE.exists() or bfo.STATE.exists():
        raise RuntimeError("Run only inside a fresh Linux test container")
    check_brave()
    root = tk.Tk()
    app = bfo.Desktop(root, set(), None, {}, bfo.commit)
    errors = []
    root.report_callback_exception = lambda kind, exc, trace: errors.append(str(exc))
    root.update()
    assert app.logo.width() == 96
    assert app.mark.height() == 48
    assert app.installs == bfo.Installations(("Stable",), ())
    assert "Brave Stable" in app.note["text"]
    assert len(app.rows.pack_slaves()) == len(bfo.POLICIES)

    def review(action):
        app.review_button.invoke()
        root.update()
        dialog = root.grab_current()
        button = next(w for w in dialog.winfo_children() if isinstance(w, tk.Button) and w["text"] == action)
        button.invoke()
        deadline = time.monotonic() + 10
        while root.grab_current() and time.monotonic() < deadline:
            root.update()
            time.sleep(0.02)
        root.update()
        assert not errors, errors
        assert not root.grab_current()

    with patch.object(messagebox, "showerror", side_effect=lambda title, error, **kw: errors.append(error)):
        app.buttons["quick"].invoke()
        app.query.set("BraveNewsDisabled")
        root.update()
        assert len(app.rows.pack_slaves()) == 1
        checkbox = next(w for w in app.rows.pack_slaves()[0].winfo_children() if isinstance(w, tk.Checkbutton))
        checkbox.invoke()
        assert app.desired == bfo.preset("quick") - {"BraveNewsDisabled"}
        app.clear()
        app.only.set(True)
        assert len(app.rows.pack_slaves()) == 2
        review("Cancel")
        assert not bfo.FILE.exists() and not bfo.STATE.exists()
        review("Apply to Brave")
        assert bfo.read_state()[0] == app.desired
        check_brave()
        app.buttons["origin"].invoke()
        review("Apply to Brave")
        assert bfo.read_state()[0] == bfo.preset("origin")
        check_brave()
        app.undo.invoke()
        review("Apply to Brave")
        assert bfo.read_state()[0] == bfo.preset("quick") - {"BraveNewsDisabled"}
        app.buttons["stock"].invoke()
        review("Apply to Brave")
        assert not bfo.FILE.exists()
        check_brave()
    root.destroy()
    for mode in ("recommended", "boost", "performance", "privacy"):
        subprocess.run(["python3", "-I", "bfo.py", "apply", mode, "--yes"], stdout=subprocess.DEVNULL, check=True)
        assert bfo.read_state()[0] == bfo.preset(mode)
        check_brave()
    bfo.commit(bfo.read_state()[0], set(bfo.POLICIES))
    check_brave()
    bfo.commit(set(bfo.POLICIES), set())
    check_brave()
    check_session()


if __name__ == "__main__":
    main()
