"""GTK interaction checks. Run with a display (e.g. xvfb-run when headless)."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend" / "common"))
import vibetype_settings as settings

try:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    DISPLAY_AVAILABLE = Gtk.init_check()[0]
except (ImportError, ValueError):
    DISPLAY_AVAILABLE = False


@unittest.skipUnless(DISPLAY_AVAILABLE, "GTK3 and a display are required")
class SettingsUiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.window = settings.create_settings_window(Gtk, GLib, "/nonexistent/vibetype.sock")
        self.addCleanup(self.window.destroy)
        self.widgets = list(self.walk(self.window))
        self.master = next(w for w in self.widgets if isinstance(w, Gtk.CheckButton)
                           and w.get_label() == "启用文本增强")
        self.filler = next(w for w in self.widgets if isinstance(w, Gtk.CheckButton)
                           and w.get_label() == settings.LABELS["filler_removal"])

    def walk(self, widget):
        yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from self.walk(child)

    def click(self, label):
        next(w for w in self.widgets if isinstance(w, Gtk.Button)
             and w.get_label() == label).clicked()

    def test_default_is_off_and_children_follow_master(self):
        self.assertFalse(self.master.get_active())
        self.assertFalse(self.filler.is_sensitive())
        self.master.set_active(True)
        self.assertTrue(self.filler.is_sensitive())
        self.master.set_active(False)
        self.assertFalse(self.filler.is_sensitive())
        self.assertFalse(settings.config_path().exists())

    def test_save_and_restore_defaults_preserve_custom_dictionary(self):
        path = settings.config_path()
        path.parent.mkdir(parents=True)
        aliases = [{"canonical": "Example", "aliases": ["例子"]}]
        path.write_text(json.dumps({"aliases": aliases, "future": 1}))
        self.master.set_active(True)
        self.filler.set_active(False)
        self.click("保存")
        doc = settings.load_config()
        self.assertTrue(doc["enabled"])
        self.assertFalse(doc["filler_removal"]["enabled"])
        self.assertEqual(doc["aliases"], aliases)
        self.click("恢复默认开关")
        self.assertFalse(self.master.get_active())
        self.assertTrue(self.filler.get_active())
        self.click("保存")
        doc = settings.load_config()
        self.assertFalse(doc["enabled"])
        self.assertEqual(doc["aliases"], aliases)
        self.assertEqual(doc["future"], 1)

    def test_invalid_dictionary_is_not_saved(self):
        path = settings.config_path()
        # The first editable text view belongs to the advanced dictionary.
        aliases = next(w for w in self.widgets if isinstance(w, Gtk.TextView)).get_buffer()
        aliases.set_text("not JSON")
        self.click("保存")
        self.assertFalse(path.exists())
        labels = [w.get_text() for w in self.widgets if isinstance(w, Gtk.Label)]
        self.assertTrue(any("保存失败" in text for text in labels))

    def test_close_does_not_save(self):
        self.master.set_active(True)
        self.click("关闭")
        self.assertFalse(settings.config_path().exists())


if __name__ == "__main__":
    unittest.main()
