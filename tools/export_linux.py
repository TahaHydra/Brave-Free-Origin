"""Refresh the standalone Linux catalog from the Windows source of truth."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "bfo.py"
# Positive lists keep new Windows rows out until tested. Never inherit switches
# for sessions, credentials, permissions, protocol handling or profile imports.
QUICK = {"BraveAIChatEnabled", "BraveNewsDisabled", "PromotionsEnabled"}
ANALYTICS = {"BraveP3AEnabled", "BraveStatsPingEnabled", "BraveWebDiscoveryEnabled"}
RECOMMENDED = QUICK | ANALYTICS | {
    "MetricsReportingEnabled", "UserFeedbackAllowed", "UrlKeyedAnonymizedDataCollectionEnabled",
    "WebRtcEventLogCollectionAllowed", "DefaultBrowserSettingEnabled", "SafeBrowsingSurveysEnabled",
    "ExtensionReviewPromptsEnabled", "BraveLocalAIEnabled",
}
ORIGIN = ANALYTICS | {
    "BraveAIChatEnabled", "BraveNewsDisabled", "BraveTalkDisabled",
    "BraveWaybackMachineEnabled", "BraveSpeedreaderEnabled", "BraveLocalAIEnabled",
}
BACKGROUND = {"NetworkPredictionOptions", "GenAILocalFoundationalModelSettings"}
BOOST = RECOMMENDED | ORIGIN | BACKGROUND
PERFORMANCE = BOOST | {"BatterySaverModeAvailability", "BrowserLabsEnabled"}
PRIVACY = RECOMMENDED | BACKGROUND | {
    "SearchSuggestEnabled", "SpellCheckServiceEnabled", "SearchContentSharingSettings",
}
MODES = dict(Q=QUICK, R=RECOMMENDED, O=ORIGIN, B=BOOST, X=PERFORMANCE, P=PRIVACY)
MANUAL = {
    "BraveRewardsDisabled", "BraveWalletDisabled", "BraveVPNDisabled", "TorDisabled",
    "BravePlaylistEnabled", "EmailAliasesEnabled", "PsstEnabled", "BraveGlobalPrivacyControlEnabled",
    "HelpMeWriteSettings", "CreateThemesSettings", "DevToolsGenAiSettings", "AIModeSettings",
    "ThirdPartyAiChatSettings", "TabCompareSettings", "TryOnYouSettings",
    "DesktopSharingHubEnabled", "QRCodeGeneratorEnabled", "ShowHomeButton",
}
# Windows uses DWORD for both booleans and numbers. Linux JSON must distinguish
# them even when a policy's numeric value is 0 or 1. Fail on new numeric rows.
NUMBERS = {
    "HelpMeWriteSettings", "CreateThemesSettings",
    "DevToolsGenAiSettings", "AIModeSettings", "ThirdPartyAiChatSettings",
    "SearchContentSharingSettings", "GenAILocalFoundationalModelSettings",
    "TabCompareSettings", "TryOnYouSettings", "NetworkPredictionOptions", "BatterySaverModeAvailability",
}


def catalog(source):
    strings = json.loads((ROOT / "locales/en-US.json").read_text(encoding="utf-8"))["strings"]
    table = source.split("$script:PolicyTable = @(", 1)[1].split("\n)", 1)[0]
    lines = []
    for row in table.splitlines():
        if not row.strip() or row.strip().startswith("#"):
            continue
        page, key, kind, value, _, risk, _, _ = row.strip().strip("'").split("|")
        modes = "".join(mode for mode, keys in MODES.items() if key in keys) or "-"
        if modes == "-" and key not in MANUAL:
            continue
        if key in NUMBERS:
            value = int(value)
        elif kind == "DWORD" and value in ("0", "1"):
            value = value == "1"
        elif kind != "STRING":
            raise ValueError(f"Check the Linux type of {key}")
        title = strings[f"policy.{key}.title"]
        details = strings[f"policy.{key}.description"]
        details = details.replace("Windows Settings", "your desktop settings")
        if key in {"BraveRewardsDisabled", "BraveWalletDisabled", "BraveVPNDisabled",
                   "TorDisabled", "BravePlaylistEnabled", "EmailAliasesEnabled"}:
            risk = "high"
            details = "Leave unchecked if you rely on this feature. " + details
        args = (value, modes, risk, strings[f"page.{page}.title"], title, details)
        lines.append(f"    {key!r}: Policy{args!r},")
    return "\n".join(lines)


if __name__ == "__main__":
    windows = (ROOT / "Brave-Free-Origin.ps1").read_text(encoding="ascii")
    logo = windows.split("$script:LogoPngBase64 = -join @(\n", 1)[1].split("\n)", 1)[0]
    source = APP.read_text(encoding="utf-8")
    start = source.index("LOGO = (\n") + len("LOGO = (\n")
    end = source.index("\n}", source.index("POLICIES = {\n", start))
    generated = logo + "\n)\n\nPOLICIES = {\n" + catalog(windows)
    with APP.open("w", encoding="utf-8", newline="\n") as out:
        out.write(source[:start] + generated + source[end:])
