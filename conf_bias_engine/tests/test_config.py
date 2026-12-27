import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from conf_bias_engine.utils import config


class ContentDirectoryTests(unittest.TestCase):
    def test_default_config_is_at_project_root(self):
        self.assertEqual(config.CONFIG_FILE_PATH, Path(__file__).resolve().parents[2] / "config.yaml")

    def test_relative_content_dir_is_based_on_config_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            path.write_text('content_dir: "museum/content"\n', encoding="utf-8")
            with patch.object(config, "CONFIG_FILE_PATH", path):
                self.assertEqual(config.get_content_dir(), path.parent.resolve() / "museum/content")

    def test_absolute_content_dir_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            directory = path.parent.parent / "exhibit content"
            path.write_text(f"content_dir: '{directory}'\n", encoding="utf-8")
            with patch.object(config, "CONFIG_FILE_PATH", path):
                self.assertEqual(config.get_content_dir(), directory)

    def test_explicit_config_paths_still_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "alternate.yaml"
            path.write_text("content_dir: alternate\n", encoding="utf-8")
            self.assertEqual(config.get_config(path), {"content_dir": "alternate"})
            self.assertEqual(config.get_config(str(path)), {"content_dir": "alternate"})
