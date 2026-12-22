"""Shared settings persistence tests; no GTK/display needed."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend" / "common"))
import vibetype_settings as settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "vibetype" / "text-processing.json"

    def write(self, doc):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(doc), encoding="utf-8")

    def test_missing_file_defaults_to_opt_out_without_creating_file(self):
        doc = settings.load_config(self.path)
        self.assertEqual(doc, {})
        values = settings.switch_values(doc)
        self.assertFalse(values["enabled"])
        self.assertTrue(values["filler_removal"])
        self.assertFalse(self.path.exists())

    def test_save_preserves_custom_and_unknown_configuration(self):
        aliases = [{"canonical": "Example", "aliases": ["例子"]}]
        self.write({"aliases": aliases, "future": {"a": 1},
                    "filler_removal": {"chinese_fillers": ["呃"], "future": 2}})
        values = settings.switch_values({})
        values["enabled"] = True
        settings.save_settings(self.path, values)
        doc = settings.load_config(self.path)
        self.assertTrue(doc["enabled"])
        self.assertEqual(doc["aliases"], aliases)
        self.assertEqual(doc["future"], {"a": 1})
        self.assertEqual(doc["filler_removal"]["chinese_fillers"], ["呃"])
        self.assertEqual(doc["filler_removal"]["future"], 2)

    def test_save_merges_latest_file_instead_of_stale_snapshot(self):
        values = settings.switch_values({})
        self.write({"future": "changed while window was open"})
        settings.save_settings(self.path, values)
        self.assertEqual(settings.load_config(self.path)["future"],
                         "changed while window was open")

    def test_custom_aliases_and_explicit_empty_dictionary(self):
        values = settings.switch_values({})
        text = '[{"canonical":"Vibetype","aliases":["维布泰普"]}]'
        settings.save_settings(self.path, values, text)
        self.assertEqual(settings.load_config(self.path)["aliases"], json.loads(text))
        settings.save_settings(self.path, values, "[]")
        self.assertEqual(settings.load_config(self.path)["aliases"], [])
        settings.save_settings(self.path, values, "")
        self.assertNotIn("aliases", settings.load_config(self.path))

    def test_invalid_aliases_do_not_overwrite_config(self):
        self.write({"enabled": False, "future": 1})
        original = self.path.read_bytes()
        for value in ('{}', '[{}]', '[{"canonical":"X","aliases":[""]}]', 'bad'):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    settings.save_settings(self.path, settings.switch_values({}), value)
                self.assertEqual(self.path.read_bytes(), original)

    def test_invalid_existing_config_is_never_silently_overwritten(self):
        self.path.parent.mkdir(parents=True)
        for value in ('{bad', '[]', '{"filler_removal":false}', '{"enabled":"false"}'):
            with self.subTest(value=value):
                self.path.write_text(value, encoding="utf-8")
                with self.assertRaises(ValueError):
                    settings.save_settings(self.path, settings.switch_values({}))
                self.assertEqual(self.path.read_text(), value)

    def test_failed_atomic_replace_keeps_original_and_cleans_temp_file(self):
        self.write({"enabled": False})
        original = self.path.read_bytes()
        with patch.object(settings.os, "replace", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                settings.save_settings(self.path, settings.switch_values({}))
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_path_respects_xdg_config_home(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name}):
            self.assertEqual(settings.config_path(), self.path)

    def test_preview_document_does_not_mutate_original(self):
        doc = {"future": {"value": 1}, "filler_removal": {"english_fillers": []}}
        values = settings.switch_values(doc)
        values["enabled"] = True
        result = settings.updated_config(doc, values)
        self.assertTrue(result["enabled"])
        self.assertNotIn("enabled", doc)
        self.assertNotIn("enabled", doc["filler_removal"])


if __name__ == "__main__":
    unittest.main()
