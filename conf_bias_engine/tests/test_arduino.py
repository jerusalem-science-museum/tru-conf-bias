import logging
import unittest
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import Mock, call

import serial

from conf_bias_engine.arduino import ArduinoCommunicationError, ArduinoCommunicator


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

    def start_with_chunks(self, *chunks):
        pending = iter(chunks)

        def read():
            chunk = next(pending, None)
            if chunk is None:
                sleep(self.port.timeout)
                return b""
            return chunk

        self.port.readline.side_effect = read
        self.arduino.start_reader()
        self.addCleanup(self.arduino.stop_reader)

    def test_each_call_dispatches_at_most_one_event(self):
        button = Mock()
        self.arduino.set_on_button_pressed_callback(button)
        self.start_with_chunks(b"BUTTON_PRESSED 1\n", b"BUTTON_PRESSED 0\n")
        self.assertTrue(self.arduino.process_next_event(timeout_seconds=1))
        button.assert_called_once_with(1)
        self.assertTrue(self.arduino.process_next_event(timeout_seconds=1))
        self.assertEqual(button.call_args_list, [call(1), call(0)])

    def test_clean_shutdown_returns_false_without_an_event(self):
        self.port.readline.return_value = b""
        self.arduino.start_reader()
        self.arduino.stop_reader()
        self.assertFalse(self.arduino.process_next_event())
        self.assertTrue(self.arduino._events_queue.empty())
        self.port.close.assert_called_once_with()

    def test_read_failure_with_empty_queue_preserves_cause_and_prevents_writes(self):
        failure = serial.SerialException("read failed")
        self.port.readline.side_effect = failure
        closed = Event()
        self.port.close.side_effect = closed.set
        self.arduino.start_reader()
        self.addCleanup(self.arduino.stop_reader)
        self.assertTrue(closed.wait(timeout=5))
        self.assertTrue(self.arduino._events_queue.empty())
        with self.assertRaisesRegex(ArduinoCommunicationError, "read failed") as write:
            self.arduino.release_all_tiles()
        self.port.write.assert_not_called()
        self.assertIs(write.exception.__cause__, failure)
        with self.assertRaisesRegex(ArduinoCommunicationError, "read failed") as read:
            self.arduino.process_next_event(timeout_seconds=0.001)
        self.assertIs(read.exception.__cause__, failure)

    def test_reset_accepts_crlf_and_bare_newline(self):
        reset = Mock()
        self.arduino.set_reset_callback(reset)
        self.start_with_chunks(b"RESET\r\n", b"RESET\n")
        for _ in range(2):
            self.assertTrue(self.arduino.process_next_event(timeout_seconds=1))
        self.assertEqual(reset.call_count, 2)

    def test_release_callbacks_follow_serial_order_even_with_missing_tile_events(self):
        callbacks = Mock()
        self.arduino.set_on_tile_released_callback(callbacks.tile_released)
        self.arduino.set_on_all_slots_clear_callback(callbacks.all_clear)
        self.start_with_chunks(
            b"ALL_SLOTS_CLEAR\r\n",  # No tiles held.
            b"TILE_RELEASED 2 00123456\r\n",
            b"ALL_SLOTS_",
            b"",
            b"CLEAR\n",
        )
        with self.assertLogs("experiment", level="INFO"):
            for _ in range(3):
                self.assertTrue(self.arduino.process_next_event(timeout_seconds=1))
        self.assertEqual(callbacks.mock_calls, [
            call.all_clear(),
            call.tile_released(2, "00123456"),
            call.all_clear(),
        ])

    def test_disconnect_during_callback_takes_priority_over_queued_events(self):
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
                yield b"BUTTON_PRESSED 3\n"
                yield b"BUTTON_PRESSED 1"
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
            with self.assertRaisesRegex(ArduinoCommunicationError, "simulated disconnect"):
                self.process_until_stopped()

        self.assertEqual(handled, [0])
        self.assertEqual([record.levelno for record in logs.records], [logging.WARNING])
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

    def test_hold_timeout_logs_cause_and_notifies_controller(self):
        on_timeout = Mock()
        self.arduino.set_on_hold_timeout_callback(on_timeout)
        with self.assertLogs("experiment", "ERROR") as logs:
            self.arduino._handle_event("ERROR HOLD_TIMEOUT 2 04A10B7F")
        self.assertIn("HOLD_TIMEOUT 2 04A10B7F", logs.output[0])
        on_timeout.assert_called_once_with()

    def test_rejected_commands_raise_with_type_and_details(self):
        cases = [
            ("UNKNOWN_COMMAND", '"EJECT 1"'),
            ("INVALID_ARGUMENT", '"RELEASE_TILE 5"'),
            ("COMMAND_TOO_LONG", '"XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"'),
        ]
        for error_type, details in cases:
            with self.subTest(error_type=error_type):
                with self.assertRaises(ArduinoCommunicationError) as raised:
                    self.arduino._handle_event(f"ERROR {error_type} {details}")
                self.assertIn(error_type, str(raised.exception))
                self.assertIn(details, str(raised.exception))

    def test_slot_warnings_log_type_and_details_without_reset(self):
        on_timeout = Mock()
        self.arduino.set_on_hold_timeout_callback(on_timeout)
        details = "1 04A10B7F"
        for error_type in ("TAG_LOST", "RELEASE_BLOCKED"):
            with self.subTest(error_type=error_type):
                with self.assertLogs("experiment", level="WARNING") as logs:
                    self.arduino._handle_event(f"ERROR {error_type} {details}")
                self.assertEqual([record.levelno for record in logs.records], [logging.WARNING])
                message = logs.records[0].getMessage()
                self.assertIn(error_type, message)
                self.assertIn(details, message)
        on_timeout.assert_not_called()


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
        port.write.side_effect = len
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
        port.write.side_effect = len
        arduino = ArduinoCommunicator(port)

        with self.assertLogs("experiment", level="INFO"):
            arduino.release_tile(1)

        port.write.assert_called_once_with(b"RELEASE_TILE 1\r\n")

    def test_release_all_tiles_omits_separator(self):
        port = Mock(spec=serial.Serial)
        port.write.side_effect = len
        arduino = ArduinoCommunicator(port)

        with self.assertLogs("experiment", level="INFO"):
            arduino.release_all_tiles()

        port.write.assert_called_once_with(b"RELEASE_ALL\r\n")

    def test_incomplete_write_includes_the_line_ending_in_the_expected_count(self):
        port = Mock(spec=serial.Serial)
        port.write.return_value = len(b"RELEASE_ALL\r")
        with self.assertRaisesRegex(ArduinoCommunicationError, "RELEASE_ALL.*12 of 13 bytes"):
            ArduinoCommunicator(port).release_all_tiles()
        port.write.assert_called_once_with(b"RELEASE_ALL\r\n")

    def test_failed_writes_preserve_the_command_and_underlying_error(self):
        for failure in (serial.SerialTimeoutException("timeout"), OSError("disconnected")):
            with self.subTest(failure=failure):
                port = Mock(spec=serial.Serial)
                port.write.side_effect = failure
                with self.assertRaisesRegex(ArduinoCommunicationError, "RELEASE_TILE 1") as raised:
                    ArduinoCommunicator(port).release_tile(1)
                self.assertIs(raised.exception.__cause__, failure)
