import serial

from conf_bias_engine.utils.logging import LOGGER

class ArduinoCommunicator:
    def __init__(self, ser: serial.Serial):
        self._ser = ser
        self._logger = LOGGER