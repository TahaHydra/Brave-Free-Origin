# Brave Free Origin for Linux

[xhydra.fr](https://xhydra.fr) · [Project on GitHub](https://github.com/TahaHydra/Brave-Free-Origin)

Keep regular Brave and turn off only the features you choose. For example, you can disable Leo and News while keeping Wallet and Sync. If you prefer the official Origin experience, [Brave offers it free on Linux](https://brave.com/origin/linux/).

## Start the preview

Use a [native Brave package](https://brave.com/linux/) and **Python 3.8 or newer**. Run the [one-command launcher](#one-command-launcher) as your usual user in a Linux terminal with curl.

```sh
curl -fsSL https://xhydra.fr/bfo-linux | python3 -I -
```

If you already have [bfo.py](../bfo.py), open a terminal in its folder and run it directly.

```sh
python3 -I bfo.py
```

The app is one file with no pip dependencies. It runs offline. On a desktop it uses Python Tk. On Debian or Ubuntu, install `python3-tk` if you want the window. Without Tk or a graphical display, it uses a keyboard menu. To choose explicitly, run `python3 -I bfo.py gui` or `python3 -I bfo.py tui`. The menu needs Python curses and a terminal at least 60 columns by 18 rows. Both interfaces are in English.

![Recommended preset in the Linux desktop app](../images/linux.png)

1. Pick a preset or start with your current BFO settings. Tick a row to enforce its description. Untick to release BFO's control of it.
2. Search or choose a category. **Selected only** shows everything you picked. Filters preserve selections.
3. Click **Review changes**. The report lists each policy to add or release. **Cancel** returns to the list without writing. **Reset** discards your pending edits.
4. Click **Apply to Brave**. This changes browser policy for **all users**. Check your terminal for the sudo prompt. Without sudo, an administrator can run the reviewed command as root.
5. Fully quit and reopen Brave. Check the entries on `brave://policy` for **Platform / Machine / OK**. Brave may show “Managed by your organization” while a policy is active.

In the terminal menu, use **1–6** for presets, arrows to move, **Space** to toggle, **/** to search, **S** for selected rows and **Enter** to preview. **A** applies only from the preview. **Esc** goes back and **Q** quits.

## Choose a preset

| Key | CLI name | Rows | What changes |
| --- | --- | ---: | --- |
| 1 | `quick` | 3 | Turn off Leo, News and promotional tabs. |
| 2 | `recommended` | 14 | Quick plus fewer usage reports, prompts and local AI features. |
| 3 | `origin` | 9 | A subset of Origin that disables Leo, News, the Talk widget, Wayback prompts, Speedreader, local AI and three analytics settings. |
| 4 | `boost` | 19 | Combine Recommended and Origin. Limit speculative preloading and local model downloads. |
| 5 | `performance` | 21 | Boost plus Battery Saver on low charge and the Labs button hidden. |
| 6 | `privacy` | 19 | Recommended with fewer suggestions, less cloud sharing, and the same preloading and model limits as Boost. |
| 0 | `stock` | 0 | Remove BFO's managed file after review. |

The Linux app excludes controls for startup, new tabs, session restore, bookmarks, site data, sign-in, Sync, passwords, site permissions, extensions, DNS and proxies. It leaves updates, hosts, scriptlets and profile files alone. If you already have Brave set to start fresh, it will still start fresh. Save unsent work before restarting.

**Manual settings can limit access.** No Linux preset disables Wallet, Rewards, VPN, Tor, Playlist or email aliases. You must select those rows yourself. Anyone using the machine may lose access to that feature while the policy is active. If you rely on any of them, leave those rows unchecked. Some integrations may also depend on features like Leo or Talk. Review the selection first.

## CLI examples

```sh
# Inspect and preview without admin rights
python3 -I bfo.py list
python3 -I bfo.py list wallet
python3 -I bfo.py status
python3 -I bfo.py preview quick --remove BraveNewsDisabled

# Apply Quick but keep News
python3 -I bfo.py apply quick --remove BraveNewsDisabled
python3 -I bfo.py verify quick --remove BraveNewsDisabled

# Edit the current selection without replacing it
python3 -I bfo.py apply --add BraveAIChatEnabled --add BraveNewsDisabled
python3 -I bfo.py apply --remove BraveNewsDisabled

# Go back one change or release all BFO policies
python3 -I bfo.py undo
python3 -I bfo.py restore
```

Supplying a preset replaces the BFO selection. Omit it to edit the current selection. Each `--add` enforces the value shown by `list`, so adding `BraveAIChatEnabled` writes `false`. Repeat `--add` or `--remove` to combine rows. For unattended use, `--yes` skips the confirmation after you have reviewed the changes. It does not grant administrator rights. A failed verification returns a nonzero exit code.

## Undo and conflicts

**Undo last apply** loads the previous BFO selection. **Restore stock** loads an empty selection. Both require review and Apply. The keyboard equivalents are **U** and **0**. A no-op keeps the previous backup.

- BFO writes [Brave's Linux managed policies](https://support.brave.app/hc/en-us/articles/360039248271-Group-Policy) to `/etc/brave/policies/managed/brave-free-origin.json`.
- `/etc/brave/policies/brave-free-origin.state` records the current and previous selections outside the directory Brave scans. This record remains after Restore so you can undo it.
- If another managed file sets a selected key, untick that row or exclude it with `--remove`. BFO leaves the external file alone. It refuses to overwrite an unrecognized or manually changed BFO file. If you see that warning, compare both files with your administrator before retrying.
- `verify` checks the file and conflicting keys on disk. Check `brave://policy` in your installed browser to confirm what it accepted.

## Which Brave installations are affected?

The window shows detected channels beside **All users**. Run `python3 -I bfo.py status` to see the same check in the terminal. It looks for common Stable, Beta and Nightly launchers in your PATH, standard binary directories and `/opt/brave.com`. It also flags common Snap and Flatpak installs during review. It does not open Brave or scan profiles. Custom launchers, portable builds and nonstandard package locations may be missed.

Detection is a hint. **Every Brave installation that reads the system policy directory can be affected, even if it wasn't detected.** There is no per-channel or per-profile switch. Restart and check `brave://policy` in each browser you use.

## Compatibility

Checked on Debian 12 with the official Brave 159.1.101.63 amd64 package. All 42 policies showed **OK** in Brave. In a separate test profile configured to reopen previous tabs, a saved tab, bookmark, persistent cookie and local draft survived each Linux preset and Restore. A local web app could still make requests. These checks do not cover every site, extension or login provider.

Other native packages that read the same directory should work. Browser versions can differ. Snap, Flatpak, ARM hardware and distributions with read-only policy directories have not been verified. A VM, container or WSL instance only configures Brave inside that environment.

## One-command launcher

The [launcher](https://github.com/TahaHydra/Brave-Free-Origin/blob/main/install/bfo-linux.py) runs before the app is verified. Read it first if you prefer. While the latest release is Windows-only v2.0.3, the default command downloads the [pinned Linux preview](https://github.com/TahaHydra/Brave-Free-Origin/blob/bd9139715e21c3a61957766b4d75a68aa031d8e8/bfo.py) and checks the SHA-256 stored in the launcher. When the latest release includes `bfo.py`, it checks GitHub's release asset digest instead. A mismatch stops the launch.

The app runs from a temporary directory that is cleaned up on exit. For a verified copy to keep and inspect, replace `python3 -I -` after the pipe with `BFO_NO_LAUNCH=1 python3 -I -`. To request a particular release, use `BFO_VERSION` on that command with a tag that includes Linux. An explicit tag never selects the preview.

The same launcher is also served straight from GitHub: `curl -fsSL https://raw.githubusercontent.com/TahaHydra/Brave-Free-Origin/main/install/bfo-linux.py | python3 -I -`.
