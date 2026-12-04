"""Example on-device checks against the stock Settings app.

They need one unlocked phone with USB debugging authorized. Without one they
skip, so CI and laptops without a phone still pass.
"""
import os
import tempfile
import time
import unittest

from android_harness import adb, helpers
from android_harness.ocr import is_vision_available

SETTINGS = "com.android.settings"


def _device_ready() -> bool:
    return any(d.get("state") == "device" for d in adb.list_devices())


@unittest.skipUnless(_device_ready(), "no authorized Android device attached")
class SettingsAppTests(unittest.TestCase):
    def setUp(self):
        helpers.force_stop(SETTINGS)
        helpers.open_app(SETTINGS)
        helpers.wait_stable()

    def tearDown(self):
        helpers.force_stop(SETTINGS)
        helpers.home()

    def test_open_app_by_package_name(self):
        self.assertEqual(helpers.current_app().get("package"), SETTINGS)

    def test_tap_by_text_opens_about_phone(self):
        # "About phone" sits at the bottom of Settings on most builds.
        found = helpers.scroll_until(
            lambda _: helpers.find_text("About", use_ocr=False), direction="down"
        )
        self.assertTrue(found, "About entry not found in Settings")
        helpers.tap_text("About")
        helpers.wait_stable()
        self.assertEqual(helpers.current_app().get("package"), SETTINGS)

    @unittest.skipUnless(is_vision_available(), "Apple Vision OCR not available")
    def test_ocr_finds_settings_text_on_screen(self):
        words = " ".join(item["text"] for item in helpers.ocr()).lower()
        self.assertTrue(any(w in words for w in ("settings", "search", "network")), words[:200])

    def test_screenshot_writes_png(self):
        path = os.path.join(tempfile.mkdtemp(), f"settings-{int(time.time())}.png")
        out = helpers.screenshot(path)
        with open(out, "rb") as fh:
            self.assertEqual(fh.read(8), b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
