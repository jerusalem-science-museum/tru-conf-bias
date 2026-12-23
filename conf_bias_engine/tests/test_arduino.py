import json
import logging
import unittest
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import Mock, call, patch

import serial

from conf_bias_engine.utils.config import LoggingConfig

# The exhibit opens its log file at import time. Keep test output off disk.
with patch(
    "conf_bias_engine.utils.config.get_logging_config",
    return_value=LoggingConfig(level="INFO", output="STDOUT", logfile="", overwrite=False),
):
    from conf_bias_engine.arduino import ArduinoCommunicator


class ArduinoReadLoopTests(unittest.TestCase):
    def setUp(self):
        self.port = Mock(spec=serial.Serial)
        self.arduino = ArduinoCommunicator(self.port)

    def test_reset_accepts_the_configured_ending_and_bare_newline(self):
        for ending, incoming in [("\r\n", b"RESET\r\n"), ("\r\n", b"RESET\n"), ("!\n", b"RESET!\n")]:
            with self.subTest(ending=ending, incoming=incoming):
                arduino = ArduinoCommunicator(self.port)
                arduino._serial_protocol["line_ending"] = ending
                reset = Mock()
                arduino.set_reset_callback(reset)
                self.port.readline.side_effect = [incoming, serial.SerialException("simulated disconnect")]
                with self.assertLogs("experiment", level="ERROR"):
                    arduino.read_loop()
                reset.assert_called_once_with()

    def test_reads_during_callback_and_drains_valid_events_on_disconnect(self):
        handler_started = Event()
        port_closed = Event()
        handled = []
        reader = None

        def incoming_chunks():
            nonlocal reader
            reader = current_thread()
            yield b"BUTTON_PRESSED 0\n"
            if handler_started.wait(timeout=5):
                yield b"BUTTON_PRE"
                yield b""  # Serial timeout in the middle of a line.
                yield b"SSED 2\r\n"
                yield b"\n"
                yield b"BUTTON_PRESSED 5\r\n"
                yield b"BUTTON_PRE\xffSSED 1\r\n"
                yield b"BUTTON_PRESSED 4\n"
                yield b"BUTTON_PRESSED 3"
            raise serial.SerialException("simulated disconnect")

        def choose_rule(index):
            self.assertIs(current_thread(), main_thread())
            handled.append(index)
            if index == 0:
                handler_started.set()
                self.assertTrue(port_closed.wait(timeout=5), "reader stalled during handling")

        self.port.readline.side_effect = incoming_chunks()
        self.port.close.side_effect = port_closed.set
        self.arduino.set_choose_rule_callback(choose_rule)
        with self.assertLogs("experiment", level="WARNING") as logs:
            self.arduino.read_loop()

        self.assertEqual(handled, [0, 2, 4])
        self.assertEqual([record.levelno for record in logs.records], [logging.WARNING, logging.WARNING, logging.ERROR])
        self.assertIsNot(reader, main_thread())
        self.assertFalse(reader.is_alive())
        self.port.close.assert_called_once_with()

    def check_shutdown_after(self, error):
        reader = None
        forced_disconnect = Event()

        def incoming_chunks():
            nonlocal reader
            reader = current_thread()
            yield b"RESET\n"
            # Model an idle port, with a deadline so a shutdown regression fails promptly.
            deadline = monotonic() + 5
            while monotonic() < deadline:
                sleep(self.port.timeout)
                yield b""
            forced_disconnect.set()
            raise serial.SerialException("reader kept polling after the handler exited")

        self.port.readline.side_effect = incoming_chunks()
        self.arduino.set_reset_callback(Mock(side_effect=error))
        with self.assertRaises(type(error)) as raised:
            self.arduino.read_loop()

        self.assertIs(raised.exception, error)
        self.assertFalse(forced_disconnect.is_set())
        self.port.close.assert_called_once_with()
        self.assertFalse(reader.is_alive())

    def test_handler_error_stops_reader_before_propagating(self):
        self.check_shutdown_after(RuntimeError("handler failed"))

    def test_keyboard_interrupt_stops_reader_before_propagating(self):
        self.check_shutdown_after(KeyboardInterrupt())


class ArduinoEventTests(unittest.TestCase):
    def setUp(self):
        self.arduino = ArduinoCommunicator(Mock(spec=serial.Serial))

    def test_protocol_examples_call_registered_callbacks(self):
        callbacks = Mock()
        self.arduino.set_reset_callback(callbacks.reset)
        self.arduino.set_choose_rule_callback(callbacks.choose_rule)
        self.arduino.set_check_tile_callback(callbacks.check_tile)
        for line in ("RESET", "BUTTON_PRESSED 2", "TILE_DETECTED 1 04A10B7F", "TILE_RELEASED 1 04A10B7F"):
            self.arduino._parse_line(line)
        self.arduino._events.put(None)
        with self.assertLogs("experiment", level="DEBUG") as logs:
            self.arduino._process_events()

        self.assertEqual(callbacks.mock_calls, [call.reset(), call.choose_rule(2), call.check_tile(1, "04A10B7F")])
        self.assertEqual([record.levelno for record in logs.records], [logging.DEBUG] * 3 + [logging.INFO])
        self.assertIn("04A10B7F", logs.records[-1].getMessage())
        self.assertIn("slot 1", logs.records[-1].getMessage())

    def test_protocol_error_examples_log_warnings(self):
        cases = [
            ("SLOT_ERROR TAG_LOST 1 04A10B7F", ("TAG_LOST", "slot 1", "04A10B7F")),
            ("SLOT_ERROR RELEASE_BLOCKED 1 04A10B7F", ("RELEASE_BLOCKED", "slot 1", "04A10B7F")),
            ('COMMAND_ERROR UNKNOWN_COMMAND "EJECT 1"', ("UNKNOWN_COMMAND", "EJECT 1")),
            ('COMMAND_ERROR INVALID_ARGUMENT "RELEASE 5"', ("INVALID_ARGUMENT", "RELEASE 5")),
            ('COMMAND_ERROR COMMAND_TOO_LONG "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"', ("COMMAND_TOO_LONG", "X" * 32)),
        ]
        for line, details in cases:
            with self.subTest(line=line):
                self.arduino._parse_line(line)
                event = self.arduino._events.get_nowait()
                with self.assertLogs("experiment", level="WARNING") as logs:
                    self.arduino._handle_event(event)
                self.assertEqual([record.levelno for record in logs.records], [logging.WARNING])
                for detail in details:
                    self.assertIn(detail, logs.records[0].getMessage())

    def test_command_error_decodes_the_entire_quoted_field(self):
        command = 'EJECT  "a\\b"\x01  '
        self.arduino._parse_line("COMMAND_ERROR UNKNOWN_COMMAND " + json.dumps(command))
        event = self.arduino._events.get_nowait()
        self.assertEqual(event.name, "COMMAND_ERROR")
        self.assertEqual(event.fields, {"error_type": "UNKNOWN_COMMAND", "command_line": command})

    def test_valid_slot_boundaries_and_uid_lengths(self):
        for slot, uid in [(0, "00010F10A0FEFF"), (2, "00010203040506070809")]:
            with self.subTest(slot=slot):
                self.arduino._parse_line(f"TILE_DETECTED {slot} {uid}")
                event = self.arduino._events.get_nowait()
                self.assertEqual(event.fields, {"slot_index": slot, "uid": uid})

    def test_field_order_and_separator_come_from_the_protocol(self):
        protocol = self.arduino._serial_protocol
        protocol["separator"] = "|"
        protocol["events"]["TILE_DETECTED"] = ["uid", "slot_index"]
        self.arduino._parse_line("TILE_DETECTED|04A10B7F|1")
        event = self.arduino._events.get_nowait()
        self.assertEqual(event.name, "TILE_DETECTED")
        self.assertEqual(event.fields, {"slot_index": 1, "uid": "04A10B7F"})

    def test_malformed_lines_warn_without_queuing_an_event(self):
        lines = [
            "RELEASE 1", "RESET extra", "RESET ", "BUTTON_PRESSED", "BUTTON_PRESSED -1",
            "BUTTON_PRESSED 1 2", "TILE_DETECTED 3 04A10B7F", "TILE_DETECTED 1 04a10b7f",
            "TILE_DETECTED 1 04123", "SLOT_ERROR", "SLOT_ERROR TAG_LOST 1",
            "SLOT_ERROR UNRECOGNIZED 1 04A10B7F", 'COMMAND_ERROR UNRECOGNIZED "EJECT 1"',
            "COMMAND_ERROR INVALID_ARGUMENT 12", 'COMMAND_ERROR UNKNOWN_COMMAND "incomplete',
            'COMMAND_ERROR UNKNOWN_COMMAND "first" "second"',
        ]
        for line in lines:
            with self.subTest(line=line), self.assertLogs("experiment", level="WARNING"):
                self.arduino._parse_line(line)
                self.assertTrue(self.arduino._events.empty())
