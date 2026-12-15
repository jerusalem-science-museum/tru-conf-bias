from collections.abc import Callable

import serial

from conf_bias_engine.utils.logging import LOGGER


class ArduinoCommunicator:

    def __init__(self, ser: serial.Serial):
        self._ser = ser
        self._logger = LOGGER
        self._reset_callback: Callable[[], None] | None = None
        self._choose_rule_callback: Callable[[int], None] | None = None
        self._check_tile_callback: Callable[[int, str], None] | None = None

    def set_reset_callback(self, callback: Callable[[], None]):
        """This callback is called when the reset button is pressed."""
        self._reset_callback = callback

    def set_choose_rule_callback(self, callback: Callable[[int], None]):
        """
        This callback is called when a rule button is pressed.
        Takes the button's index as an argument and uses it to check if the selected rule is the correct rule of the experiment.
        """
        self._choose_rule_callback = callback

    def set_check_tile_callback(self, callback: Callable[[int, str], None]):
        """
        This callback is called when a tile is placed in a slot.
        Takes the slot index and tile RFID as arguments, and uses them to check if the tile fits the rule of the experiment
        and to indicate that on the correct slot.
        """
        self._check_tile_callback = callback

   