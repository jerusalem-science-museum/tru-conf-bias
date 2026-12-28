import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from conf_bias_engine.utils import config


class ExperimentConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.yaml"
        self.enterContext(patch.object(config, "CONFIG_FILE_PATH", self.path))

    def test_loads_durations_and_resolves_content_directory_relative_to_config(self):
        self.path.write_text(
            "experiment:\n"
            "  content_dir: museum/content\n"
            "  inactivity_timeout_seconds: 30\n"
            "  end_of_experiment_timeout_seconds: 2.5\n"
            "  release_timeout_seconds: 5\n",
            encoding="utf-8",
        )
        directory = self.path.parent.resolve() / "museum/content"
        self.assertEqual(config.get_experiment_config(), config.ExperimentConfig(directory, 30, 2.5, 5))

    def test_absolute_content_dir_is_preserved(self):
        directory = self.path.parent.parent / "exhibit content"
        self.path.write_text(
            "experiment:\n"
            f"  content_dir: '{directory}'\n"
            "  inactivity_timeout_seconds: 30\n"
            "  end_of_experiment_timeout_seconds: 10\n"
            "  release_timeout_seconds: 5\n",
            encoding="utf-8",
        )
        self.assertEqual(config.get_experiment_config().content_dir, directory)

    def test_content_dir_is_required_in_the_experiment_section(self):
        self.path.write_text(
            "content_dir: content\n"
            "experiment: {inactivity_timeout_seconds: 30, end_of_experiment_timeout_seconds: 10}\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "experiment.content_dir"):
            config.get_experiment_config()

    def test_all_timeouts_are_required(self):
        for text, missing in (
            ("{}", "experiment"),
            ("experiment: {content_dir: content}", "inactivity_timeout_seconds"),
            ("experiment: {content_dir: content, inactivity_timeout_seconds: 30}", "end_of_experiment_timeout_seconds"),
            (
                "experiment: {content_dir: content, inactivity_timeout_seconds: 30, end_of_experiment_timeout_seconds: 10}",
                "release_timeout_seconds",
            ),
        ):
            with self.subTest(text=text):
                self.path.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, missing):
                    config.get_experiment_config()

    def test_rejects_invalid_durations_and_names_the_setting(self):
        settings = {
            "inactivity_timeout_seconds": "30",
            "end_of_experiment_timeout_seconds": "10",
            "release_timeout_seconds": "5",
        }
        for key in settings:
            for invalid in ("0", "-1", ".inf", ".nan", "true", "'30'", "null", "9" * 400):
                with self.subTest(key=key, value=invalid):
                    values = {**settings, key: invalid}
                    lines = [f"  {name}: {value}" for name, value in values.items()]
                    self.path.write_text("experiment:\n  content_dir: content\n" + "\n".join(lines), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, key):
                        config.get_experiment_config()


class ArduinoConfigTests(unittest.TestCase):
    def setUp(self):
        self.settings = {
            "serial_read_timeout_seconds": 0.4,
            "serial_write_timeout_seconds": 1.5,
            "event_queue_timeout_seconds": 0.005,
        }

    def test_loads_distinct_read_write_and_queue_timeouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            path.write_text(
                "arduino:\n"
                "  serial_read_timeout_seconds: 0.4\n"
                "  serial_write_timeout_seconds: 1.5\n"
                "  event_queue_timeout_seconds: 0.005\n",
                encoding="utf-8",
            )
            with patch.object(config, "CONFIG_FILE_PATH", path):
                settings = config.get_arduino_config()
        self.assertEqual(settings.serial_read_timeout_seconds, 0.4)
        self.assertEqual(settings.serial_write_timeout_seconds, 1.5)
        self.assertEqual(settings.event_queue_timeout_seconds, 0.005)

    def test_all_timeouts_are_required(self):
        for key in self.settings:
            with self.subTest(key=key):
                incomplete = self.settings.copy()
                del incomplete[key]
                with patch.object(config, "get_config", return_value={"arduino": incomplete}):
                    with self.assertRaisesRegex(KeyError, key):
                        config.get_arduino_config()

    def test_rejects_invalid_timeouts_and_names_the_setting(self):
        for key in self.settings:
            for invalid in (0, -1, float("inf"), float("nan"), True, "0.1", None):
                with self.subTest(key=key, value=invalid):
                    settings = {**self.settings, key: invalid}
                    with patch.object(config, "get_config", return_value={"arduino": settings}):
                        with self.assertRaisesRegex(ValueError, key):
                            config.get_arduino_config()


class ConfigPathTests(unittest.TestCase):
    def test_default_config_is_at_project_root(self):
        self.assertEqual(config.CONFIG_FILE_PATH, Path(__file__).resolve().parents[2] / "config.yaml")

    def test_explicit_config_paths_still_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "alternate.yaml"
            path.write_text("experiment:\n  content_dir: alternate\n", encoding="utf-8")
            expected = {"experiment": {"content_dir": "alternate"}}
            self.assertEqual(config.get_config(path), expected)
            self.assertEqual(config.get_config(str(path)), expected)
