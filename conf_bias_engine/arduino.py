import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from typing import cast

import serial

from conf_bias_engine.utils.logging import LOGGER


@dataclass
class _SerialEvent:
    name: str
    fields: dict[str, int | str]


class ArduinoCommunicator:
    """Manage serial communication with the Arduino."""

    def __init__(self, ser: serial.Serial) -> None:
        self._ser = ser
        self._ser.timeout = 0.25  # Let an idle reader notice a stop request.
        self._logger = LOGGER
        self._stop_requested = Event()

        protocol_path = Path(__file__).resolve().parents[1] / "serial_protocol.json"
        with protocol_path.open(encoding="utf-8") as protocol_file:
            self._serial_protocol = json.load(protocol_file)

        self._events: Queue[_SerialEvent | None] = Queue()
        self._reset_callback: Callable[[], None] | None = None
        self._choose_rule_callback: Callable[[int], None] | None = None
        self._check_tile_callback: Callable[[int, str], None] | None = None

    def set_reset_callback(self, callback: Callable[[], None]) -> None:
        """This callback is called when the reset button is pressed."""
        self._reset_callback = callback

    def set_choose_rule_callback(self, callback: Callable[[int], None]) -> None:
        """
        This callback is called when a rule button is pressed.
        Takes the button's index as an argument and uses it to check if the selected rule is the correct rule of the experiment.
        """
        self._choose_rule_callback = callback

    def set_check_tile_callback(self, callback: Callable[[int, str], None]) -> None:
        """
        This callback is called when a tile is placed in a slot.
        Takes the slot index and tile RFID as arguments, and uses them to check if the tile fits the rule of the experiment
        and to indicate that on the correct slot.
        """
        self._check_tile_callback = callback

    def read_loop(self) -> None:
        """Read serial data in the background and handle events on the calling thread."""
        reader = Thread(target=self._read_serial_lines, name="arduino-reader")
        reader.start()
        try:
            self._process_events()
        finally:
            self._stop_requested.set()
            reader.join()

    def _read_serial_lines(self) -> None:
        """Read on the worker thread until stopped or disconnected, then close the port."""
        pending = bytearray()
        encoding = self._serial_protocol["encoding"]
        line_ending = self._serial_protocol["line_ending"].encode(encoding)
        try:
            while not self._stop_requested.is_set():
                chunk = self._ser.readline()
                pending.extend(chunk)
                if pending.endswith(line_ending):
                    raw_line = pending.removesuffix(line_ending)
                elif pending.endswith(b"\n"):
                    raw_line = pending.removesuffix(b"\n")
                else:
                    # A timeout can return part of a line. Keep it for the next read.
                    continue
                pending.clear()
                try:
                    line = raw_line.decode(encoding)
                except UnicodeDecodeError:
                    self._logger.warning("Invalid %s from Arduino: %r", encoding, raw_line)
                    continue
                if line:
                    self._parse_line(line)
        except OSError:
            self._logger.exception("Could not read from the Arduino")
        finally:
            self._events.put(None)  # Wake the consumer after the last queued event.
            self._ser.close()

    def _parse_line(self, line: str) -> None:
        """Validate one complete line on the reader thread and enqueue its event."""
        field_separator = self._serial_protocol["separator"]
        name, separator, payload = line.partition(field_separator)
        try:
            field_names = self._serial_protocol["events"][name]
            # A quoted command can contain spaces. Leave the last field in one piece.
            values = payload.split(field_separator, len(field_names) - 1) if separator else []
            if len(values) != len(field_names):
                raise ValueError(f"expected {len(field_names)} fields")

            fields = {}
            for field_name, value in zip(field_names, values):
                fields[field_name] = self._parse_field(field_name, value)
        except (KeyError, ValueError) as exc:
            self._logger.warning("Invalid Arduino event %r: %s", line, exc)
            return
        self._events.put(_SerialEvent(name, fields))

    def _parse_field(self, name: str, value: str) -> int | str:
        field = self._serial_protocol["fields"][name]
        match field["type"]:
            case "integer":
                if not value.isascii() or not value.isdecimal():
                    raise ValueError(f"expected decimal digits for {name}")
                number = int(value)
                if not field["min"] <= number <= field["max"]:
                    raise ValueError(f"{name} out of range")
                return number
            case "uppercase_hex":
                hex_lengths = [2 * byte_length for byte_length in field["byte_lengths"]]
                if len(value) not in hex_lengths or not re.fullmatch(r"[0-9A-F]+", value):
                    raise ValueError(f"invalid hexadecimal {name}")
                return value
            case "string":
                if value not in field["values"]:
                    raise ValueError(f"unknown {name} {value!r}")
                return value
            case "json_string":
                if not (value.startswith('"') and value.endswith('"')):
                    raise ValueError(f"expected a quoted string for {name}")
                return json.loads(value)
            case _:
                raise ValueError(f"unsupported type for {name}")

    def _process_events(self) -> None:
        """Handle queued events on the calling thread in arrival order."""
        while True:
            try:
                # A timed wait lets Ctrl+C interrupt an idle consumer on Windows.
                event = self._events.get(timeout=0.5)
            except Empty:
                continue
            if event is None:
                return
            self._handle_event(event)

    def _handle_event(self, event: _SerialEvent) -> None:
        match event.name:
            case "RESET":
                self._handle_reset()
            case "BUTTON_PRESSED":
                button_index = cast(int, event.fields["button_index"])
                self._handle_button_pressed(button_index)
            case "TILE_DETECTED":
                slot_index = cast(int, event.fields["slot_index"])
                uid = cast(str, event.fields["uid"])
                self._handle_tile_detected(slot_index, uid)
            case "TILE_RELEASED":
                slot_index = cast(int, event.fields["slot_index"])
                uid = cast(str, event.fields["uid"])
                self._handle_tile_released(slot_index, uid)
            case "SLOT_ERROR":
                error_type = cast(str, event.fields["error_type"])
                slot_index = cast(int, event.fields["slot_index"])
                uid = cast(str, event.fields["uid"])
                self._handle_error(error_type, slot_index=slot_index, uid=uid)
            case "COMMAND_ERROR":
                error_type = cast(str, event.fields["error_type"])
                command_line = cast(str, event.fields["command_line"])
                self._handle_error(error_type, command_line=command_line)

    def _handle_reset(self) -> None:
        self._logger.debug("Arduino reset button pressed")
        if self._reset_callback is not None:
            self._reset_callback()

    def _handle_button_pressed(self, button_index: int) -> None:
        self._logger.debug("Arduino selection button %d pressed", button_index)
        if self._choose_rule_callback is not None:
            self._choose_rule_callback(button_index)

    def _handle_tile_detected(self, slot_index: int, uid: str) -> None:
        self._logger.debug("Arduino detected tile %s in slot %d", uid, slot_index)
        if self._check_tile_callback is not None:
            self._check_tile_callback(slot_index, uid)

    def _handle_tile_released(self, slot_index: int, uid: str) -> None:
        self._logger.info("Arduino released tile %s from slot %d", uid, slot_index)

    def _handle_error(self, error_type: str, **fields: int | str) -> None:
        if "command_line" in fields:
            self._logger.warning("Arduino %s: %r", error_type, fields["command_line"])
        else:
            self._logger.warning("Arduino %s in slot %d (UID %s)", error_type, fields["slot_index"], fields["uid"])

    def _send_command(self, command_name: str, **fields: int | str) -> None:
        pass