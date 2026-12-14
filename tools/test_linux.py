"""Run from the repo root with python3 -m unittest discover -s tools -p 'test_linux*.py'."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import bfo


class LinuxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name) / "brave" / "policies"
        managed = base / "managed"
        paths = patch.multiple(bfo, BASE=base, MANAGED=managed, OWNER=os.geteuid(),
                               FILE=managed / bfo.FILE.name, STATE=base / bfo.STATE.name)
        paths.start()
        self.addCleanup(paths.stop)

    def cli(self, *args):
        output = io.StringIO()
        installs = bfo.Installations(("Stable",), ())
        with contextlib.redirect_stdout(output), patch.object(bfo, "detect_brave", return_value=installs), \
                patch.object(os, "geteuid", return_value=0):
            bfo.run(args)
        return output.getvalue()

    def test_find_channels_with_aliases_and_sandboxed_packages(self):
        root = bfo.BASE.parent.parent
        bin_dir, snap_dir, opt = root / "bin", root / "snap/bin", root / "opt"
        exports = root / "flatpak/exports/bin"
        for folder in (bin_dir, snap_dir, opt / "brave-nightly", exports):
            folder.mkdir(parents=True)

        def find():
            return bfo.find_brave([snap_dir, bin_dir], opt, [root / "flatpak"])

        (bin_dir / "brave").touch(mode=0o644)
        (bin_dir / "brave-bin").symlink_to("missing")
        self.assertEqual(find(), ((), ()))
        (bin_dir / "snap").touch(mode=0o755)
        (snap_dir / "brave").symlink_to(bin_dir / "snap")
        (exports / "com.brave.Browser").touch(mode=0o755)
        self.assertEqual(find(), ((), ("Flatpak", "Snap")))
        (bin_dir / "brave").chmod(0o755)
        (bin_dir / "brave-browser-stable").symlink_to("brave")
        (bin_dir / "brave-browser-beta").touch(mode=0o755)
        (opt / "brave-nightly/brave").touch(mode=0o755)
        found = find()
        self.assertEqual(found, (("Stable", "Beta", "Nightly"), ("Flatpak", "Snap")))
        self.assertIn("policy support is unverified", found.report())
        self.assertIn("Brave Stable detected", self.cli("status"))

    def test_preset_membership_and_types(self):
        self.assertEqual(len(bfo.POLICIES), 42)
        self.assertEqual([len(bfo.preset(k)) for k in bfo.PRESETS], [0, 3, 14, 9, 19, 21, 19])
        self.assertLess(bfo.preset("quick"), bfo.preset("recommended"))
        self.assertLess(bfo.preset("recommended") | bfo.preset("origin"), bfo.preset("boost"))
        self.assertLess(bfo.preset("boost"), bfo.preset("performance"))
        all_rows = json.loads(bfo.payload(bfo.POLICIES))
        self.assertIs(all_rows["BraveAIChatEnabled"], False)
        self.assertIs(all_rows["BraveWalletDisabled"], True)
        self.assertIs(type(all_rows["NetworkPredictionOptions"]), int)
        self.assertIs(type(all_rows["BatterySaverModeAvailability"]), int)

    def test_user_access_and_connections_are_protected(self):
        forbidden = {
            "ComponentUpdatesEnabled", "NTPCustomBackgroundEnabled", "HomepageLocation",
            "RestoreOnStartup", "NewTabPageLocation", "DefaultBraveRemember1PStorageSetting",
            "SyncDisabled", "BrowserSignin", "PasswordManagerEnabled", "ImportBookmarks",
            "HighEfficiencyModeEnabled", "BackgroundTabFreezingEnabled", "BackgroundModeEnabled",
            "BlockExternalExtensions", "WebRtcIPHandling", "DnsOverHttpsMode", "QuicAllowed",
            "BuiltInDnsClientEnabled", "DefaultBraveHttpsUpgradeSetting", "EnableMediaRouter",
        }
        self.assertFalse(forbidden & bfo.POLICIES.keys())
        self.assertFalse(any(row.group in ("Site permissions", "Passwords and autofill", "Sign-in, sync and import")
                             for row in bfo.POLICIES.values()))
        for mode in bfo.PRESETS:
            self.assertFalse(bfo.access_warning(set(), bfo.preset(mode)))
            self.assertFalse(bfo.preset(mode) & {"BraveWalletDisabled", "BraveRewardsDisabled", "BraveVPNDisabled",
                                                 "TorDisabled", "EmailAliasesEnabled", "BravePlaylistEnabled"})
        self.assertIn("access may change", self.cli("preview", "--add", "BraveWalletDisabled"))

    def test_preview_status_list_and_decline_write_nothing(self):
        self.assertIn("0 BFO", self.cli("status"))
        self.assertIn("BraveAIChatEnabled", self.cli("list", "Leo"))
        self.assertNotIn("BraveNewsDisabled", self.cli("preview", "quick", "--remove", "bravenewsDisabled"))
        with patch.object(sys, "stdin", io.StringIO("y\n")), self.assertRaises(bfo.Problem):
            self.cli("apply", "quick")
        with patch.object(sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value=""):
            self.assertIn("Cancelled", self.cli("apply", "quick"))
        self.assertFalse(bfo.BASE.parent.exists())

    def test_invalid_input_never_writes(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.cli("apply", "--add", "NotAPolicy", "-y")
        with self.assertRaises(bfo.Problem):
            self.cli("apply", "--add", "TorDisabled", "--remove", "TorDisabled", "-y")
        with self.assertRaises(bfo.Problem):
            self.cli("undo", "-y")
        self.assertFalse(bfo.BASE.parent.exists())

    def test_incremental_apply_verify_undo_and_stock(self):
        self.cli("apply", "quick", "--remove", "BraveNewsDisabled", "-y")
        self.assertEqual(bfo.FILE.stat().st_mode & 0o777, 0o644)
        initial = bfo.FILE.read_bytes()
        self.cli("apply", "--add", "TorDisabled", "-y")
        self.assertEqual(len(json.loads(bfo.FILE.read_bytes())), 3)
        with self.assertRaises(bfo.Problem):
            self.cli("verify", "quick")
        self.cli("verify", "quick", "--remove", "BraveNewsDisabled", "--add", "TorDisabled")
        self.cli("apply", "--add", "TorDisabled", "-y")  # a no-op preserves undo
        self.cli("undo", "-y")
        self.assertEqual(bfo.FILE.read_bytes(), initial)
        self.cli("restore", "-y")
        self.assertFalse(bfo.FILE.exists())
        self.cli("verify", "stock")
        self.cli("undo", "-y")
        self.assertEqual(bfo.FILE.read_bytes(), initial)

    def test_external_settings_survive_every_operation(self):
        bfo.directories(create=True)
        company = bfo.MANAGED / "company.json"
        raw = b'{"BraveNewsDisabled":false,"Unrelated":1}'
        company.write_bytes(raw)
        with self.assertRaisesRegex(bfo.Problem, "company.json"):
            self.cli("apply", "quick", "-y")
        self.assertFalse(bfo.STATE.exists())
        self.cli("apply", "quick", "--remove", "BraveNewsDisabled", "-y")
        self.cli("restore", "-y")
        self.assertEqual(company.read_bytes(), raw)
        company.write_bytes(b"{")
        with self.assertRaises(bfo.Problem):
            self.cli("apply", "quick", "-y")

    def test_unowned_file_or_modified_content_blocks_changes(self):
        bfo.directories(create=True)
        initial = bfo.payload(bfo.preset("quick"))
        bfo.FILE.write_bytes(initial)
        with self.assertRaises(bfo.Problem):
            self.cli("apply", "origin", "-y")
        self.assertEqual(bfo.FILE.read_bytes(), initial)
        bfo.FILE.unlink()
        self.cli("apply", "quick", "-y")
        bfo.FILE.write_bytes(b"{}")
        with self.assertRaises(bfo.Problem):
            self.cli("restore", "-y")
        self.assertEqual(bfo.FILE.read_bytes(), b"{}")

    def test_symlinks_and_writable_directories_are_rejected(self):
        bfo.directories(create=True)
        bfo.FILE.symlink_to(bfo.BASE / "missing")
        with self.assertRaises(bfo.Problem):
            self.cli("apply", "quick", "-y")
        bfo.FILE.unlink()
        bfo.MANAGED.chmod(0o777)
        with self.assertRaises(bfo.Problem):
            self.cli("apply", "quick", "-y")

    def test_write_failure_rolls_back_backup_and_stale_preview_is_refused(self):
        self.cli("apply", "quick", "-y")
        before = bfo.read_state()
        original = os.replace

        def fail(src, dest):
            if dest == bfo.FILE:
                raise OSError("read-only")
            original(src, dest)

        with patch.object(os, "replace", fail), self.assertRaises(OSError):
            self.cli("apply", "origin", "-y")
        with self.assertRaises(bfo.Problem):
            bfo.save(set(), bfo.preset("origin"))
        self.assertEqual(before, bfo.read_state())
        self.assertEqual(set(bfo.BASE.iterdir()), {bfo.MANAGED, bfo.STATE})

    def test_picker_search_toggle_review_cancel(self):
        import curses
        from unittest.mock import Mock
        screen = Mock()
        screen.getmaxyx.return_value = (24, 80)
        with patch.object(curses, "curs_set"), patch.object(curses, "has_colors", return_value=False):
            screen.getch.side_effect = map(ord, "1/bravenewsdisabled\n \na")
            result = bfo.picker(screen, set(), None, {})
            self.assertEqual(result, bfo.preset("quick") - {"BraveNewsDisabled"})
            screen.getch.side_effect = map(ord, "2s\n\nq")
            self.assertIsNone(bfo.picker(screen, set(), None, {}))
        self.assertFalse(bfo.BASE.exists())


spec = importlib.util.spec_from_file_location("launcher", Path("install/bfo-linux.py"))
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.data = b"print('offline test')"
        self.asset = {"name": "bfo.py", "digest": "sha256:" + hashlib.sha256(self.data).hexdigest()}
        self.release = {"tag_name": "v2.1", "assets": [self.asset]}

    def test_latest_and_pinned(self):
        for version in (None, "v2.1"):
            with patch.object(launcher, "fetch", side_effect=[json.dumps(self.release), self.data]) as fetch:
                self.assertEqual(launcher.download(version), self.data)
                self.assertTrue(fetch.call_args_list[0][0][0].endswith("tags/v2.1" if version else "latest"))
                self.assertTrue(fetch.call_args_list[1][0][0].endswith("/download/v2.1/bfo.py"))

    def test_missing_digest_bad_tag_and_tampering(self):
        for version in (None, "v1.0", "bad/tag"):
            with patch.object(launcher, "fetch", side_effect=[json.dumps(self.release), b"changed"]), \
                    self.assertRaises(ValueError):
                launcher.download(version)
        self.asset.pop("digest")
        for assets in ([], [self.asset]):
            self.release["assets"] = assets
            with patch.object(launcher, "fetch", return_value=json.dumps(self.release)), self.assertRaises(ValueError):
                launcher.download(None)

    def test_preview_only_for_default_windows_only_release(self):
        release = json.dumps({"tag_name": "v2.0.3", "assets": [{"name": "Brave-Free-Origin.zip"}]})
        app = Path("bfo.py").read_bytes()
        with patch.object(launcher, "fetch", side_effect=[release, app]) as fetch:
            self.assertEqual(launcher.download(None), app)
            self.assertTrue(fetch.call_args_list[1][0][0].endswith("/" + launcher.PREVIEW_COMMIT + "/bfo.py"))
        with patch.object(launcher, "fetch", side_effect=[release, b"tampered"]), self.assertRaises(ValueError):
            launcher.download(None)
        with patch.object(launcher, "fetch", return_value=release), self.assertRaises(ValueError):
            launcher.download("v2.0.3")

    def test_download_only_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp), \
                patch.object(launcher, "download", return_value=self.data), \
                patch.dict(os.environ, {"BFO_NO_LAUNCH": "1"}), patch.object(launcher.subprocess, "call") as call:
            self.assertEqual(launcher.main(), 0)
            call.assert_not_called()
            self.assertEqual(next(Path(tmp).glob("*/bfo.py")).read_bytes(), self.data)
            os.environ["BFO_NO_LAUNCH"] = "0"
            call.return_value = 7
            with patch("builtins.open", return_value=io.BytesIO()), patch.object(sys, "argv", ["-", "list"]):
                self.assertEqual(launcher.main(), 7)
            cmd = call.call_args[0][0]
            self.assertEqual(cmd[1], "-I")
            self.assertEqual(cmd[-1], "list")
            self.assertFalse(Path(cmd[2]).exists())
