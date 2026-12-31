"""Settings compatibility and atomic-write failure checks with isolated files."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
spec = importlib.util.spec_from_file_location("sorting_machine_settings_test", SOURCE)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sorting_machine_settings.json"
        settings_patch = patch.object(app, "SETTINGS_PATH", self.path)
        settings_patch.start()
        self.addCleanup(settings_patch.stop)

    def test_missing_malformed_and_unknown_settings_use_defaults(self):
        self.assertEqual(app.load_settings(), {})
        self.path.write_text("{broken", encoding="utf-8")
        self.assertEqual(app.load_settings(), {})
        self.path.write_text('[]', encoding="utf-8")
        self.assertEqual(app.load_settings(), {})
        self.path.write_text('{"theme":"unknown","motion":"spin","motion_speed":"fast"}',
                             encoding="utf-8")
        saved = app.load_settings()
        self.assertEqual(app.theme_choice_from(saved), app.DEFAULT_THEME)
        with patch.object(app, "windows_prefers_reduced_motion", return_value=False):
            self.assertEqual(app.motion_choice_from(saved), ("slide", "normal"))

    def test_saved_choice_survives_reload(self):
        choice = {"theme": "light", "motion": "fade", "motion_speed": "quick", "reduced": "reduced"}
        self.assertTrue(app.save_settings(choice))
        self.assertEqual(app.load_settings(), choice)
        self.assertEqual(app.theme_choice_from(app.load_settings()), "light")
        self.assertEqual(app.motion_choice_from(app.load_settings()), ("fade", "quick"))
        self.assertEqual(app.reduced_choice_from(app.load_settings()), "reduced")

    def test_reduced_motion_precedence_and_legacy_value(self):
        self.assertEqual(app.reduced_choice_from({}), "system")
        self.assertEqual(app.reduced_choice_from({"reduced": "invalid"}), "system")
        self.assertEqual(app.motion_choice_from({"motion": "off"}), ("slide", "normal"))
        with patch.object(app, "windows_prefers_reduced_motion", return_value=False):
            app.Motion.configure("slide", "normal", "system")
            self.assertTrue(app.Motion.active())
            app.Motion.configure("slide", "normal", "reduced")
            self.assertFalse(app.Motion.active())
        with patch.object(app, "windows_prefers_reduced_motion", return_value=True):
            app.Motion.configure("slide", "normal", "full")
            self.assertFalse(app.Motion.active())
        app.Motion.configure("slide", "normal", "system")

    def test_failed_replace_preserves_last_good_file(self):
        original = {"theme": "dark"}
        self.assertTrue(app.save_settings(original))
        with patch.object(app.os, "replace", side_effect=PermissionError("denied")):
            self.assertFalse(app.save_settings({"theme": "light"}))
        self.assertEqual(app.load_settings(), original)
        self.assertFalse(self.path.with_name(self.path.name + ".tmp").exists())

    def test_unserializable_setting_does_not_damage_file(self):
        self.assertTrue(app.save_settings({"theme": "dark"}))
        self.assertFalse(app.save_settings({"theme": object()}))
        self.assertEqual(app.load_settings(), {"theme": "dark"})


class ReducedMotionWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = app.QApplication.instance() or app.QApplication([])
        app.activate_theme("dark")

    def test_reduced_progress_updates_without_animation(self):
        with patch.object(app, "windows_prefers_reduced_motion", return_value=False):
            app.Motion.configure("slide", "normal", "reduced")
            track = app.ProgressTrack()
            track.set_target(45)
            self.assertEqual(track.shown_percent(), 45)
            self.assertNotEqual(track._animation.state(), app.QAbstractAnimation.State.Running)
            track.set_indeterminate(True)
            self.assertFalse(track._spinner.isActive())
            track.set_indeterminate(False)
            track.deleteLater()
        app.Motion.configure("slide", "normal", "system")

    def test_reduced_stack_switches_pages_immediately(self):
        with patch.object(app, "windows_prefers_reduced_motion", return_value=False):
            app.Motion.configure("slide", "normal", "reduced")
            stack = app.AnimatedStack()
            stack.addWidget(app.QWidget())
            stack.addWidget(app.QWidget())
            stack.show()
            stack.set_current(1)
            self.assertEqual(stack.currentIndex(), 1)
            self.assertFalse(stack.is_animating())
            stack.close()
        app.Motion.configure("slide", "normal", "system")

    def test_confirmation_defaults_to_cancel(self):
        dialog = app.NoticeDialog(None, "question", "Confirm", "Move files?",
                                  confirm_text="Move", cancel_text="Cancel")
        buttons = {button.text(): button for button in dialog.findChildren(app.QPushButton)}
        self.assertTrue(buttons["Cancel"].isDefault())
        self.assertFalse(buttons["Move"].isDefault())
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
