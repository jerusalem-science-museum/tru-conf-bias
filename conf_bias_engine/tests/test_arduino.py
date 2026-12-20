import unittest
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import Mock, patch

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

    def test_reads_during_handling_and_drains_complete_lines_on_disconnect(self):
        handler_started = Event()
        port_closed = Event()
        handled = []
        reader = None

        def incoming_chunks():
            nonlocal reader
            reader = current_thread()
            yield b"first\n"
            if handler_started.wait(timeout=5):
                yield b"sec"
                yield b""  # Serial timeout in the middle of a line.
                yield b"ond\r\n"
                yield b"\n"
                yield b"third\n"
                yield b"unfinished"
            raise serial.SerialException("simulated disconnect")

        def handle_line(line):
            self.assertIs(current_thread(), main_thread())
            handled.append(line)
            if line == "first":
                handler_started.set()
                self.assertTrue(port_closed.wait(timeout=5), "reader stalled during handling")

        self.port.readline.side_effect = incoming_chunks()
        self.port.close.side_effect = port_closed.set
        with self.assertLogs("experiment", level="ERROR"), patch.object(self.arduino, "_handle_line", handle_line):
            self.arduino.read_loop()

        self.assertEqual(handled, ["first", "second", "third"])
        self.assertIsNot(reader, main_thread())
        self.assertFalse(reader.is_alive())
        self.port.close.assert_called_once_with()

    def check_shutdown_after(self, error):
        reader = None
        forced_disconnect = Event()

        def incoming_chunks():
            nonlocal reader
            reader = current_thread()
            yield b"trigger\n"
            # Model an idle port, with a deadline so a shutdown regression fails promptly.
            deadline = monotonic() + 5
            while monotonic() < deadline:
                sleep(self.port.timeout)
                yield b""
            forced_disconnect.set()
            raise serial.SerialException("reader kept polling after the handler exited")

        self.port.readline.side_effect = incoming_chunks()
        with patch.object(self.arduino, "_handle_line", side_effect=error):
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
