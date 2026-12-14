"""Use the app's Tk interface on Windows with a disposable Linux backend."""
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bfo


def docker(*args):
    proc = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=50,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode:
        raise bfo.Problem(proc.stderr.strip() or proc.stdout.strip() or "Docker failed")
    return proc.stdout.strip()


def preview(root):
    container = docker("run", "-d", "--rm", "--init", "--cpus=1", "--memory=1g",
                       "--network", "none", "--hostname", "localhost",
                       "bfo-linux-preview:local", "sleep", "infinity")
    try:
        docker("cp", str(ROOT / "bfo.py"), container + ":/work/bfo.py")

        def apply(old, new):
            args = ["sudo", "-n", "/usr/bin/python3", "-I", "/work/bfo.py", "apply", "stock",
                    "--yes", "--expected", bfo.selection_id(old), bfo.selection_id(new)]
            for key in sorted(new):
                args.extend(["--add", key])
            docker("exec", container, *args)

        def verify():
            return (docker("exec", container, "python3", "verify.py") + "\n\n" +
                    docker("exec", container, "python3", "-I", "bfo.py", "status"))

        bfo.Desktop(root, set(), None, {}, apply, verify)
        root.deiconify()
        root.mainloop()
    finally:
        docker("stop", "-t", "1", container)


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    try:
        preview(root)
    except Exception as exc:
        messagebox.showerror("Linux preview failed", str(exc))
        raise
