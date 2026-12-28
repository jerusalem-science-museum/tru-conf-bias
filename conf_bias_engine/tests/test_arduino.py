import logging
import unittest
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import Mock, call

import serial

from conf_bias_engine.arduino import ArduinoCommunicator


class ArduinoReaderTests(unittest.TestCase):
    def setUp(self):
        self.port = Mock(spec=serial.Serial, timeout=0.05)
        self.arduino = ArduinoCommunicator(self.port)

    def process_until_stopped(self):
        try:
            self.arduino.start_reader()
            while self.arduino.process_next_event(timeout_seconds=0.01):
                pass
        finally:
            self.arduino.stop_reader()

    def test_preserves_serial_port_read_timeout(self):
        self.assertEqual(self.port.timeout, 0.05)

    def test_idle_poll_and_timeout_keep_loop_running(self):
        self.assertTrue(self.arduino.process_next_event())
        self.assertTrue(self.arduino.process_next_event(timeout_seconds=0.001))

    def test_each_call_dispatches_at_most_one_event_before_end_marker(self):
        button = Mock()
        self.arduino.set_on_button_pressed_callback(button)
        self.port.readline.side_effect = [
            b"BUTTON_PRESSED 1\n", b"BUTTON_PRESSED 0\n", serial.SerialException("done")
        ]
        closed = Event()
        self.port.close.side_effect = closed.set
        with self.assertLogs("experiment", level="ERROR"):
            self.arduino.start_reader()
            try:
                self.assertTrue(closed.wait(timeout=5))
                self.assertTrue(self.arduino.process_next_event())
                button.assert_called_once_with(1)
                self.assertTrue(self.arduino.process_next_event())
                self.assertEqual(button.call_args_list, [call(1), call(0)])
                self.assertFalse(self.arduino.process_next_event())
            finally:
                self.arduino.stop_reader()
        self.port.close.assert_called_once_with()

    def test_reset_accepts_crlf_and_bare_newline(self):
        reset = Mock()
        self.arduino.set_reset_callback(reset)
        self.port.readline.side_effect = [b"RESET\r\n", b"RESET\n", serial.SerialException("simulated disconnect")]
        with self.assertLogs("experiment", level="ERROR"):
            self.process_until_stopped()
        self.assertEqual(reset.call_count, 2)

    def test_release_callbacks_follow_serial_order_even_with_missing_tile_events(self):
        callbacks = Mock()
        self.arduino.set_on_tile_released_callback(callbacks.tile_released)
        self.arduino.set_on_all_slots_clear_callback(callbacks.all_clear)
        self.port.readline.side_effect = [
            b"ALL_SLOTS_CLEAR\r\n",  # No tiles held.
            b"TILE_RELEASED 2 00123456\r\n",
            b"ALL_SLOTS_",
            b"CLEAR\n",
            serial.SerialException("simulated disconnect"),
        ]
        with self.assertLogs("experiment", level="INFO"):
            self.process_until_stopped()
        self.assertEqual(callbacks.mock_calls, [
            call.all_clear(),
            call.tile_released(2, "00123456"),
            call.all_clear(),
        ])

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
                yield b"BUTTON_PRE\xffSSED 1\r\n"
                yield b"BUTTON_PRESSED 4\n"
                yield b"BUTTON_PRESSED 3"
            raise serial.SerialException("simulated disconnect")

        def on_button_pressed(index):
            self.assertIs(current_thread(), main_thread())
            handled.append(index)
            if index == 0:
                handler_started.set()
                self.assertTrue(port_closed.wait(timeout=5), "reader stalled during handling")

        self.port.readline.side_effect = incoming_chunks()
        self.port.close.side_effect = port_closed.set
        self.arduino.set_on_button_pressed_callback(on_button_pressed)
        with self.assertLogs("experiment", level="WARNING") as logs:
            self.process_until_stopped()

        self.assertEqual(handled, [0, 2, 4])
        self.assertEqual([record.levelno for record in logs.records], [logging.WARNING, logging.ERROR])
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
            self.process_until_stopped()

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

    def test_invalid_release_events_do_not_trigger_callbacks(self):
        callbacks = Mock()
        self.arduino.set_on_tile_released_callback(callbacks.tile_released)
        self.arduino.set_on_all_slots_clear_callback(callbacks.all_clear)
        with self.assertLogs("experiment", level="WARNING"):
            self.arduino._handle_event("TILE_RELEASED 1")
            self.arduino._handle_event("ALL_SLOTS_CLEAR 1")
        self.assertEqual(callbacks.mock_calls, [])

    def test_events_call_registered_callbacks_and_log_tile_release(self):
        callbacks = Mock()
        self.arduino.set_reset_callback(callbacks.reset)
        self.arduino.set_on_button_pressed_callback(callbacks.on_button_pressed)
        self.arduino.set_on_tile_detected_callback(callbacks.on_tile_detected)
        with self.assertLogs("experiment", level="DEBUG") as logs:
            self.arduino._handle_event("RESET")
            self.arduino._handle_event("BUTTON_PRESSED 2")
            self.arduino._handle_event("TILE_DETECTED 1 04A10B7F")
            self.arduino._handle_event("TILE_RELEASED 1 04A10B7F")

        self.assertEqual(
            callbacks.mock_calls,
            [call.reset(), call.on_button_pressed(2), call.on_tile_detected(1, "04A10B7F")],
        )
        self.assertEqual([record.levelno for record in logs.records], [logging.DEBUG] * 3 + [logging.INFO])
        self.assertIn("04A10B7F", logs.records[-1].getMessage())
        self.assertIn("slot 1", logs.records[-1].getMessage())

    def test_error_events_log_type_and_details(self):
        cases = [
            ("TAG_LOST", "1 04A10B7F"),
            ("RELEASE_BLOCKED", "1 04A10B7F"),
            ("UNKNOWN_COMMAND", '"EJECT 1"'),
            ("INVALID_ARGUMENT", '"RELEASE_TILE 5"'),
            ("COMMAND_TOO_LONG", '"XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"'),
        ]
        for error_type, details in cases:
            with self.subTest(error_type=error_type):
                with self.assertLogs("experiment", level="WARNING") as logs:
                    self.arduino._handle_event(f"ERROR {error_type} {details}")
                self.assertEqual([record.levelno for record in logs.records], [logging.WARNING])
                message = logs.records[0].getMessage()
                self.assertIn(error_type, message)
                self.assertIn(details, message)


class ArduinoCommandTests(unittest.TestCase):
    def test_indicator_stubs_do_not_write_to_serial(self):
        port = Mock(spec=serial.Serial)
        arduino = ArduinoCommunicator(port)
        arduino.set_slot_indicator(0, True)
        arduino.set_slot_indicator(1, False)
        arduino.clear_slot_indicators()
        port.write.assert_not_called()

    def test_send_command_formats_logs_and_writes_command(self):
        port = Mock(spec=serial.Serial)
        arduino = ArduinoCommunicator(
            port, encoding="utf-8", line_ending="\n", field_separator="|"
        )

        with self.assertLogs("experiment", level="INFO") as logs:
            arduino._send_command("TEST", slot_index=2, label="café")

        port.write.assert_called_once_with("TEST|2|café\n".encode("utf-8"))
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(logs.records[0].levelno, logging.INFO)
        self.assertIn("TEST|2|café", logs.records[0].getMessage())

    def test_release_tile_sends_slot_index(self):
        port = Mock(spec=serial.Serial)
        arduino = ArduinoCommunicator(port)

        with self.assertLogs("experiment", level="INFO"):
            arduino.release_tile(1)

        port.write.assert_called_once_with(b"RELEASE_TILE 1\r\n")

    def test_release_all_tiles_omits_separator(self):
        port = Mock(spec=serial.Serial)
        arduino = ArduinoCommunicator(port)

        with self.assertLogs("experiment", level="INFO"):
            arduino.release_all_tiles()

        port.write.assert_called_once_with(b"RELEASE_ALL\r\n")
