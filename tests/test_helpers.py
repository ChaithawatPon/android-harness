import unittest
from unittest.mock import patch

from android_harness import helpers
from android_harness.ocr import parse_ui_hierarchy


class TextInputTests(unittest.TestCase):
    def test_type_text_quotes_shell_metacharacters(self):
        with patch.object(helpers, "ensure_device"), patch.object(helpers.adb, "run_shell") as run_shell:
            helpers.type_text("hello; reboot")

        run_shell.assert_called_once_with("input text 'hello;%sreboot'")

    def test_type_text_quotes_single_quotes_for_remote_shell(self):
        with patch.object(helpers, "ensure_device"), patch.object(helpers.adb, "run_shell") as run_shell:
            helpers.type_text("A'B")

        run_shell.assert_called_once_with("input text 'A'\"'\"'B'")


class UiHierarchyTests(unittest.TestCase):
    def test_parse_ui_hierarchy_returns_labeled_tap_target(self):
        xml = '<hierarchy><node text="Open" content-desc="" resource-id="id/open" class="Button" package="example" clickable="true" bounds="[10,20][110,60]" /></hierarchy>'
        nodes = parse_ui_hierarchy(xml)

        self.assertEqual(nodes[0]["label"], "Open")
        self.assertEqual(nodes[0]["bounds"], [10, 20, 110, 60])
        self.assertEqual((nodes[0]["x"], nodes[0]["y"]), (60, 40))


if __name__ == "__main__":
    unittest.main()
