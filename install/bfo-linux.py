"""Verify and launch the Linux release. Run as a normal user with python3 -I."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen

REPO = "TahaHydra/Brave-Free-Origin"
ASSET = "bfo.py"
# The last Windows-only release predates the standalone Linux asset.
PREVIEW_COMMIT = "bd9139715e21c3a61957766b4d75a68aa031d8e8"
PREVIEW_SHA256 = "600966a105a27db3c0c10413398f2f79de778fd00e9323f78db49e0668763540"
TAG = r"v\d+\.\d+(?:\.\d+)?"


def fetch(url):
    request = Request(url, headers={"User-Agent": "Brave-Free-Origin-Linux"})
    with urlopen(request, timeout=30) as response:
        if not response.url.startswith("https://"):
            raise ValueError("Expected HTTPS")
        return response.read(2 * 1024 * 1024)


def download(version):
    if version and not re.fullmatch(TAG, version):
        raise ValueError("Expected BFO_VERSION like v2.1 or v2.1.1")
    endpoint = "tags/" + version if version else "latest"
    release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/{endpoint}"))
    tag = release["tag_name"]
    if not re.fullmatch(TAG, tag) or (version and version != tag):
        raise ValueError("Unexpected release tag")
    asset = next((a for a in release["assets"] if a["name"] == ASSET), None)
    if asset:
        digest = asset.get("digest") or ""
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("GitHub did not provide a SHA-256 digest")
        url = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    elif not version and tag == "v2.0.3":
        tag = "Linux preview " + PREVIEW_COMMIT[:7]
        digest = "sha256:" + PREVIEW_SHA256
        url = f"https://raw.githubusercontent.com/{REPO}/{PREVIEW_COMMIT}/{ASSET}"
    else:
        raise ValueError(f"{tag} has no Linux build. Check the release page.")
    data = fetch(url)
    if not data or digest != "sha256:" + hashlib.sha256(data).hexdigest():
        raise ValueError("Linux download failed SHA-256 verification")
    print(f"Brave Free Origin {tag}   SHA-256 verified.", flush=True)
    return data


def main():
    if not sys.platform.startswith("linux") or sys.version_info < (3, 8):
        raise ValueError("Use Linux with Python 3.8 or newer")
    data = download(os.getenv("BFO_VERSION"))
    if os.getenv("BFO_NO_LAUNCH") == "1":
        path = Path(tempfile.mkdtemp(prefix="bfo-")) / ASSET
        path.write_bytes(data)
        print(f"Saved for inspection at {path}")
        return 0
    with tempfile.TemporaryDirectory(prefix="bfo-") as directory:
        path = Path(directory) / ASSET
        path.write_bytes(data)
        # A piped launcher has consumed stdin. Reconnect the picker to the terminal.
        with open("/dev/tty", "rb") as terminal:
            return subprocess.call([sys.executable, "-I", str(path), *sys.argv[1:]], stdin=terminal)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"BFO download stopped: {exc}")
    except KeyboardInterrupt:
        sys.exit("Cancelled.")
