import serial
from queue import Empty, Queue
from collections.abc import Callable
from threading import Event, Thread

from conf_bias_engine.utils.logging import LOGGER


class ArduinoCommunicationError(Exception):
    """A serial failure or rejected command that prevents continued operation."""


class ArduinoCommunicator:
    """Manage serial communication with the Arduino."""

    def __init__(
        self,
        ser: serial.Serial,
        encoding: str = "ASCII",
        line_ending: str = "\r\n",
        field_separator: str = " ",
    ) -> None:
        self._ser = ser
        self._logger = LOGGER
        self._stop_requested = Event()
        self._reader_stopped = Event()
        self._read_error: OSError | None = None
        self._serial_encoding = encoding
        self._serial_line_ending = line_ending
        self._serial_field_separator = field_separator

        self._events_queue: Queue[str] = Queue()
        self._reader = Thread(target=self._read_serial_lines, name="arduino-reader")
        self._reset_callback: Callable[[], None] | None = None
        self._on_button_pressed_callback: Callable[[int], None] | None = None
        self._on_tile_detected_callback: Callable[[int, str], None] | None = None
        self._on_tile_released_callback: Callable[[int, str], None] | None = None
        self._on_all_slots_clear_callback: Callable[[], None] | None = None
        self._on_hold_timeout_callback: Callable[[], None] | None = None

    def set_reset_callback(self, callback: Callable[[], None]) -> None:
        """This callback is called when the reset button is pressed."""
        self._reset_callback = callback

    def set_on_button_pressed_callback(self, callback: Callable[[int], None]) -> None:
        """
        This callback is called when a rule button is pressed.
        Takes the button's index as an argument and uses it to check if the selected rule is the correct rule of the experiment.
        """
        self._on_button_pressed_callback = callback

    def set_on_tile_detected_callback(self, callback: Callable[[int, str], None]) -> None:
        """
        This callback is called when a tile is placed in a slot.
        Takes the slot index and tile RFID as arguments, and uses them to check if the tile fits the rule of the experiment
        and to indicate that on the correct slot.
        """
        self._on_tile_detected_callback = callback

    def set_on_tile_released_callback(self, callback: Callable[[int, str], None]) -> None:
        """Report the slot and UID of each released tile."""
        self._on_tile_released_callback = callback

    def set_on_all_slots_clear_callback(self, callback: Callable[[], None]) -> None:
        """Report completion of a full release, even when no tiles were held."""
        self._on_all_slots_clear_callback = callback

    def set_on_hold_timeout_callback(self, callback: Callable[[], None]) -> None:
        """Report that the Arduino has started an emergency release."""
        self._on_hold_timeout_callback = callback

    def start_reader(self) -> None:
        """Start reading serial lines in the background."""
        self._reader.start()

    def process_next_event(self, timeout_seconds: float = 0.0) -> bool:
        """Dispatch at most one event. Return False on a clean stop and raise on a read failure."""
        try:
            event = self._events_queue.get(timeout=timeout_seconds)
        except Empty:
            event = None
        if self._reader_stopped.is_set():
            self._raise_if_read_failed()
            return False
        if event is not None:
            self._handle_event(event)
        return True

    def stop_reader(self) -> None:
        """Ask the reader to close the port and wait for it to finish."""
        self._stop_requested.set()
        if self._reader.ident is None:
            # If the thread failed to start, it cannot close the port itself.
            self._ser.close()
        else:
            self._reader.join()

    def set_slot_indicator(self, slot_index: int, fits: bool) -> None:
        """TODO Stage 6. Indicate whether the tile fits the rule."""

    def clear_slot_indicators(self) -> None:
        """TODO Stage 6. Turn off all slot indicators."""

    def release_tile(self, slot_index: int) -> None:
        """Turn off the magnet in the given slot to release the tile."""
        self._send_command("RELEASE_TILE", slot_index=slot_index)

    def release_all_tiles(self) -> None:
        """Request a full release. The Arduino reports completion with ALL_SLOTS_CLEAR."""
        self._send_command("RELEASE_ALL")

    def _read_serial_lines(self) -> None:
        """Read on the worker thread until stopped or disconnected, then close the port."""
        pending = bytearray()
        try:
            while not self._stop_requested.is_set():
                chunk = self._ser.readline()
                pending.extend(chunk)
                if pending.endswith(self._serial_line_ending.encode(self._serial_encoding)):
                    raw_line = pending.removesuffix(self._serial_line_ending.encode(self._serial_encoding))
                elif pending.endswith(b"\n"):  # a probably unnecesary fallback
                    raw_line = pending.removesuffix(b"\n")
                else:
                    # A timeout can return part of a line. Keep it for the next read.
                    continue
                pending.clear()
                try:
                    line = raw_line.decode(self._serial_encoding)
                except UnicodeDecodeError:
                    self._logger.warning("Invalid %r from Arduino: %r", self._serial_encoding, raw_line)
                    continue
                if line:
                    self._events_queue.put(line)
        except OSError as error:
            self._read_error = error
        finally:
            self._reader_stopped.set()
            self._ser.close()

    def _raise_if_read_failed(self) -> None:
        if self._read_error is not None:
            raise ArduinoCommunicationError(f"Could not read from the Arduino: {self._read_error}") from self._read_error

    def _handle_event(self, event: str) -> None:
        # TODO: should we add a break or return at every case's end?
        parts = event.split(self._serial_field_separator)
        match parts[0]:
            case "RESET":
                self._handle_reset()
            case "BUTTON_PRESSED":
                if len(parts) != 2 or not parts[1].isdigit():
                    self._logger.warning("Invalid BUTTON_PRESSED event from Arduino: %r", event)
                self._handle_button_pressed(int(parts[1]))
            case "TILE_DETECTED":
                if len(parts) != 3 or not parts[1].isdigit():  # TODO: validate UID format?
                    self._logger.warning("Invalid TILE_DETECTED event from Arduino: %r", event)
                self._handle_tile_detected(int(parts[1]), parts[2])
            case "TILE_RELEASED":
                if len(parts) != 3 or not parts[1].isdigit():  # TODO: validate UID format?
                    self._logger.warning("Invalid TILE_RELEASED event from Arduino: %r", event)
                    return
                self._handle_tile_released(int(parts[1]), parts[2])
            case "ALL_SLOTS_CLEAR":
                if len(parts) != 1:
                    self._logger.warning("Invalid ALL_SLOTS_CLEAR event from Arduino: %r", event)
                    return
                self._handle_all_slots_clear()
            case "ERROR":
                # TODO: validate error types from some list of known errors?
                if len(parts) < 3:
                    self._logger.warning("Invalid ERROR event from Arduino: %r", event)
                    return
                error_type = parts[1]
                error_info = " ".join(parts[2:])
                self._handle_error(error_type, error_info=error_info)

    def _handle_reset(self) -> None:
        self._logger.debug("Arduino reset button pressed")
        if self._reset_callback is not None:
            self._reset_callback()

    def _handle_button_pressed(self, button_index: int) -> None:
        self._logger.debug("Arduino selection button %d pressed", button_index)
        if self._on_button_pressed_callback is not None:
            self._on_button_pressed_callback(button_index)

    def _handle_tile_detected(self, slot_index: int, uid: str) -> None:
        self._logger.debug("Arduino detected tile %s in slot %d", uid, slot_index)
        if self._on_tile_detected_callback is not None:
            self._on_tile_detected_callback(slot_index, uid)

    def _handle_tile_released(self, slot_index: int, uid: str) -> None:
        self._logger.info("Arduino released tile %s from slot %d", uid, slot_index)
        if self._on_tile_released_callback is not None:
            self._on_tile_released_callback(slot_index, uid)

    def _handle_all_slots_clear(self) -> None:
        self._logger.info("Arduino confirmed all slots are clear")
        if self._on_all_slots_clear_callback is not None:
            self._on_all_slots_clear_callback()

    def _handle_error(self, error_type: str, error_info: str) -> None:
        if error_type in ("UNKNOWN_COMMAND", "INVALID_ARGUMENT", "COMMAND_TOO_LONG"):
            raise ArduinoCommunicationError(f"Arduino rejected command: {error_type} {error_info}")
        if error_type == "HOLD_TIMEOUT":
            self._logger.error("Arduino started emergency release: HOLD_TIMEOUT %s", error_info)
            if self._on_hold_timeout_callback is not None:
                self._on_hold_timeout_callback()
            return
        self._logger.warning("Received error event from Arduino: ERROR %s: %s", error_type, error_info)

    def _send_command(self, command_name: str, **fields: int | str) -> None:
        # Writing to a closing port could mask the original read failure.
        self._raise_if_read_failed()
        command_message = command_name
        for value in fields.values():
            command_message += f"{self._serial_field_separator}{value}"

        self._logger.info("Sending command to Arduino: %s", command_message)
        data = (command_message + self._serial_line_ending).encode(self._serial_encoding)
        try:
            written = self._ser.write(data)
        except OSError as error:
            raise ArduinoCommunicationError(f"Could not send {command_message} to the Arduino: {error}") from error
        if written != len(data):
            raise ArduinoCommunicationError(
                f"Incomplete write to the Arduino for {command_message}: sent {written} of {len(data)} bytes"
            )
