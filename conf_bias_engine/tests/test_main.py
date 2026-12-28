import logging
import tempfile
import unittest
from pathlib import Path
from queue import Empty, Queue
from threading import Event
from unittest.mock import Mock, call, patch

import serial

from conf_bias_engine import main
from conf_bias_engine.utils import config
from conf_bias_engine.utils import logging as log_utils


class LoggingTests(unittest.TestCase):
    def test_setup_configures_shared_logger_only_once(self):
        logger = logging.Logger("experiment")
        settings = config.LoggingConfig("DEBUG", "STDOUT", "", False)
        with (
            patch.object(log_utils, "LOGGER", logger),
            patch.object(log_utils, "get_logging_config", return_value=settings) as read_config,
        ):
            log_utils.setup_logger()
            log_utils.setup_logger()
        read_config.assert_called_once_with()
        self.assertEqual(logger.level, logging.DEBUG)
        self.assertEqual(len(logger.handlers), 1)
        self.assertIsInstance(logger.handlers[0], logging.StreamHandler)


class MainTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.settings = root / "config.yaml"
        self.settings.write_text(
            "arduino:\n"
            "  portwin: test\n"
            "  portlinux: test\n"
            "  serial_read_timeout_seconds: 0.4\n"
            "  serial_write_timeout_seconds: 1.5\n"
            "  event_queue_timeout_seconds: 0.005\n"
            "experiment:\n"
            "  content_dir: .\n"
            "  inactivity_timeout_seconds: 30\n"
            "  end_of_experiment_timeout_seconds: 0.02\n"
            "  release_timeout_seconds: 5\n",
            encoding="utf-8",
        )
        self.items = root / "items.yaml"
        self.items.write_text("owl: {image: owl.png, rfid_uids: ['00123456']}\n", encoding="utf-8")
        (root / "rules.yaml").write_text(
            "animals: {text: {en: Animals, he: בעלי חיים, ar: حيوانات}, members: [owl]}\n"
            "plants: {text: {en: Plants, he: צמחים, ar: نباتات}, members: []}\n",
            encoding="utf-8",
        )
        (root / "experiments").mkdir()
        (root / "experiments" / "animals.yaml").write_text(
            "name: demo\nexamples: [owl]\noptions: [plants, animals]\ncorrect_rule: animals\n",
            encoding="utf-8",
        )
        self.enterContext(patch.object(config, "CONFIG_FILE_PATH", self.settings))
        self.setup_logger = self.enterContext(patch.object(main, "setup_logger"))
        self.port = Mock(spec=serial.Serial)
        self.port.write.side_effect = len
        self.open_serial = self.enterContext(patch.object(serial, "Serial", return_value=self.port))

    def test_invalid_duration_exits_before_serial_open(self):
        text = self.settings.read_text(encoding="utf-8")
        self.settings.write_text(text.replace("0.02", "-1"), encoding="utf-8")
        with self.assertLogs("experiment", "ERROR") as logs:
            self.assertNotEqual(main.main(), 0)
        self.assertIn("end_of_experiment_timeout_seconds", logs.records[0].getMessage())
        self.open_serial.assert_not_called()

    def test_content_error_is_logged_once_and_exits_before_serial_open(self):
        self.items.write_text("{}", encoding="utf-8")
        with self.assertLogs("experiment", "ERROR") as logs:
            self.assertNotEqual(main.main(), 0)
        self.assertEqual(len(logs.records), 1)
        self.assertIn("unknown item", logs.records[0].getMessage())
        self.open_serial.assert_not_called()

    def test_open_failure_logs_once_and_exits(self):
        self.open_serial.side_effect = serial.SerialException("port unavailable")
        with self.assertLogs("experiment", "ERROR") as logs:
            self.assertEqual(main.main(), 1)
        self.assertEqual(len(logs.records), 1)
        self.assertIn("port unavailable", logs.output[0])
        self.assertIn("test", logs.output[0])

    def test_startup_write_timeout_logs_once_and_closes_port(self):
        self.port.readline.return_value = b""
        self.port.write.side_effect = serial.SerialTimeoutException("write timed out")
        with self.assertLogs("experiment", "ERROR") as logs:
            self.assertEqual(main.main(), 1)
        self.assertEqual(len(logs.records), 1)
        self.assertIn("write timed out", logs.output[0])
        self.assertIn("RELEASE_ALL", logs.output[0])
        self.port.close.assert_called_once_with()

    def test_rejected_command_logs_once_and_closes_port(self):
        responses = iter([b'ERROR UNKNOWN_COMMAND "RELEASE_ALL"\r\n'])
        self.port.readline.side_effect = lambda: next(responses, b"")
        with self.assertLogs("experiment", "WARNING") as logs:
            self.assertEqual(main.main(), 1)
        self.assertEqual(len(logs.records), 1)
        self.assertIn('UNKNOWN_COMMAND "RELEASE_ALL"', logs.output[0])
        self.port.close.assert_called_once_with()

    def test_emergency_release_resumes_on_all_clear_without_a_second_command(self):
        application = main.Main()
        self.addCleanup(application.arduino.stop_reader)
        application.controller.start()
        receive = application.arduino._handle_event
        with self.assertLogs("experiment", "INFO") as logs:
            receive("ALL_SLOTS_CLEAR")
            receive("TILE_DETECTED 0 00123456")
            receive("ERROR HOLD_TIMEOUT 0 00123456")
            receive("ERROR RELEASE_BLOCKED 0 00123456")
            receive("TILE_DETECTED 1 00123456")
            receive("TILE_DETECTED 2 00123456")
            receive("ALL_SLOTS_CLEAR")
        screens = [record.funcName for record in logs.records if record.funcName.startswith("show_")]
        self.assertEqual(screens, ["show_instructions", "show_instructions"])
        self.port.write.assert_called_once_with(b"RELEASE_ALL\r\n")

    def test_real_loop_keeps_lost_test_resets_while_idle_and_reports_disconnect(self):
        incoming = Queue()
        second_session = Event()
        show = main.LoggingDisplay.show_instructions

        def show_instructions(display, definition):
            show(display, definition)
            if self.port.write.call_count == 2:
                second_session.set()

        replies = iter([
            [
                b"ALL_SLOTS_CLEAR\n",
                b"TILE_DETECTED 2 00123456\n",
                b"ERROR TAG_LOST 2 00123456\n",
                b"TILE_DETECTED 0 00123456\n",
                b"TILE_DETECTED 1 00123456\n",
                b"BUTTON_PRESSED 1\n",
            ],
            [b"TILE_RELEASED 0 00123456\n", b"ALL_SLOTS_CLEAR\n", None],
        ])

        def write(command):
            self.assertEqual(command, b"RELEASE_ALL\r\n")
            for response in next(replies):
                incoming.put(response)
            return len(command)

        def read():
            try:
                line = incoming.get(timeout=3)
            except Empty:
                raise serial.SerialException("No release request received")
            if line is None:
                # A disconnect takes priority over queued events. Let the reset finish first.
                second_session.wait(timeout=3)
                raise serial.SerialException("simulated disconnect")
            return line

        self.port.write.side_effect = write
        self.port.readline.side_effect = read
        self.enterContext(patch.object(main.LoggingDisplay, "show_instructions", show_instructions))
        with self.assertLogs("experiment", "INFO") as logs:
            self.assertEqual(main.main(), 1)
        errors = [record.getMessage() for record in logs.records if record.levelno >= logging.ERROR]
        self.assertEqual(len(errors), 1)
        self.assertIn("simulated disconnect", errors[0])
        self.setup_logger.assert_called_once_with()
        self.open_serial.assert_called_once_with("test", 115200, timeout=0.4, write_timeout=1.5)
        self.assertEqual(self.port.write.call_count, 2)
        self.port.close.assert_called_once_with()
        screens = [
            record.getMessage() for record in logs.records
            if record.funcName in ("show_instructions", "show_choices", "show_result")
        ]
        self.assertEqual(screens, [
            "Instructions for demo. Examples: owl",
            "Choices for demo in button order: plants, animals",
            "Result for demo: correct. Selected animals, correct rule animals",
            "Instructions for demo. Examples: owl",
        ])

    def test_timers_run_between_events_even_with_a_busy_queue(self):
        application = main.Main()
        calls = Mock()
        application.arduino = calls.arduino
        application.controller = calls.controller
        calls.arduino.process_next_event.side_effect = [True, True, False]
        with patch.object(main, "Main", return_value=application):
            self.assertEqual(main.main(), 0)
        self.assertEqual(calls.mock_calls, [
            call.arduino.start_reader(),
            call.controller.start(),
            call.arduino.process_next_event(timeout_seconds=0.005),
            call.controller.update(),
            call.arduino.process_next_event(timeout_seconds=0.005),
            call.controller.update(),
            call.arduino.process_next_event(timeout_seconds=0.005),
            call.arduino.stop_reader(),
        ])

    def test_reader_start_failure_closes_port(self):
        application = main.Main()
        with patch("conf_bias_engine.arduino.Thread.start", side_effect=RuntimeError("cannot start")):
            with self.assertRaisesRegex(RuntimeError, "cannot start"):
                application.run()
        self.port.close.assert_called_once_with()
        self.port.write.assert_not_called()

    def test_controller_start_failure_stops_running_reader(self):
        application = main.Main()
        self.port.readline.return_value = b""
        with patch.object(application.controller, "start", side_effect=RuntimeError("startup failed")):
            with self.assertRaisesRegex(RuntimeError, "startup failed"):
                application.run()
        self.port.close.assert_called_once_with()
