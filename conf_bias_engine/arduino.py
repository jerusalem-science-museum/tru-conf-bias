from collections.abc import Callable
from queue import Empty, Queue
from threading import Event, Thread

import serial

from conf_bias_engine.utils.logging import LOGGER


class ArduinoCommunicator:
    """Own the serial port and deliver complete Arduino lines to the main thread."""

    def __init__(self, ser: serial.Serial) -> None:
        self._ser = ser
        self._ser.timeout = 0.25  # Let an idle reader notice a stop request.
        self._logger = LOGGER
        self._stop_requested = Event()
        self._lines: Queue[str | None] = Queue()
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
        """Read serial data in the background and handle lines on the calling thread."""
        reader = Thread(target=self._read_serial_lines, name="arduino-reader")
        reader.start()
        try:
            self._process_lines()
        finally:
            self._stop_requested.set()
            reader.join()

    def _read_serial_lines(self) -> None:
        """Read on the worker thread until stopped or disconnected, then close the port."""
        pending = bytearray()
        try:
            while not self._stop_requested.is_set():
                chunk = self._ser.readline()
                pending.extend(chunk)
                # A timeout can return part of a line. Wait for its newline.
                if not chunk.endswith(b"\n"):
                    continue

                line = pending.decode("utf-8", errors="ignore").strip()
                pending.clear()
                if line:
                    self._lines.put(line)
        except OSError:
            self._logger.exception("Could not read from the Arduino")
        finally:
            self._lines.put(None)  # Wake the consumer after the last queued line.
            self._ser.close()

    def _process_lines(self) -> None:
        """Run on the main thread and handle queued lines in arrival order."""
        while True:
            try:
                # A timed wait lets Ctrl+C interrupt an idle consumer on Windows.
                line = self._lines.get(timeout=0.5)
            except Empty:
                continue
            if line is None:
                return
            self._handle_line(line)

    def _handle_line(self, line: str) -> None:
        """Once the message format is defined, dispatch to the matching callback here."""
        self._logger.debug("Received from Arduino: %s", line)
