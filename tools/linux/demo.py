"""Reopen the Linux app against the same disposable installation until quit."""
import subprocess

from verify import check_brave

while True:
    subprocess.run(["python3", "-I", "bfo.py"])
    print("\n  Linux test only  |  Debian + Brave  |  Windows remains unchanged")
    answer = input("  Enter  reopen picker     V  verify in Brave     Q  discard demo and close\n  > ")
    if answer.lower() == "q":
        break
    if answer.lower() == "v":
        subprocess.run(["python3", "-I", "bfo.py", "status"])
        check_brave()
        input("  Enter to return to the picker ")
