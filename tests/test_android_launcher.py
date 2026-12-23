"""Static native Android launcher and bridge security checks.

The framework request and actual launcher confirmation must be tested on-device;
these assertions catch regressions in app wiring without requiring an emulator.
"""
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "android/app/src/main"
JAVA = (MAIN / "java/com/indyatlas/east/MainActivity.java").read_text()
ANDROID = "{http://schemas.android.com/apk/res/android}"

class TestNativeLauncher(unittest.TestCase):
    def test_launcher_uses_native_main_activity_and_icons(self):
        app = ET.parse(MAIN / "AndroidManifest.xml").getroot().find("application")
        activity = app.find("activity")
        self.assertEqual(app.get(ANDROID + "icon"), "@mipmap/ic_launcher")
        self.assertEqual(app.get(ANDROID + "roundIcon"), "@mipmap/ic_launcher_round")
        self.assertEqual(activity.get(ANDROID + "name"), ".MainActivity")
        self.assertEqual(activity.get(ANDROID + "enabled"), "true")
        self.assertEqual(activity.get(ANDROID + "exported"), "true")
        f = activity.find("intent-filter")
        self.assertEqual(f.find("action").get(ANDROID + "name"), "android.intent.action.MAIN")
        self.assertEqual(f.find("category").get(ANDROID + "name"), "android.intent.category.LAUNCHER")
        for qual in ("v26", "v33"):
            for icon in ("ic_launcher", "ic_launcher_round"):
                self.assertTrue((MAIN / f"res/mipmap-anydpi-{qual}/{icon}.xml").is_file())

    def test_pin_request_checks_support_and_uses_explicit_native_intent(self):
        self.assertIn('@JavascriptInterface public void requestHomeScreenShortcut()', JAVA)
        self.assertIn("runOnUiThread(MainActivity.this::requestHomeScreenShortcut)", JAVA)
        self.assertIn('HOME_SHORTCUT_ID = "indy-atlas-home"', JAVA)
        self.assertIn("manager.isRequestPinShortcutSupported()", JAVA)
        self.assertIn("new Intent(this, MainActivity.class)", JAVA)
        self.assertIn(".setAction(Intent.ACTION_MAIN)", JAVA)
        self.assertIn(".setIcon(Icon.createWithResource(this, R.mipmap.ic_launcher))", JAVA)
        self.assertIn("manager.requestPinShortcut(shortcut, null)", JAVA)
        self.assertIn("Follow the home screen confirmation, if prompted.", JAVA)
        self.assertIn("does not support in-app pinning", JAVA)
        self.assertNotIn('"Shortcut successfully pinned', JAVA)

    def test_native_bridge_does_not_allow_external_frames(self):
        self.assertIn("frame-src 'none'; child-src 'none'; object-src 'none'", JAVA)
        self.assertIn("if (!req.isForMainFrame()) return true;", JAVA)
        self.assertIn('return "https".equals(uri.getScheme()) && HOST.equals(uri.getHost())', JAVA)
        self.assertIn('startActivity(new Intent(Intent.ACTION_VIEW, uri))', JAVA)
        self.assertIn("return blockedAsset();", JAVA)

if __name__ == "__main__":
    unittest.main()
