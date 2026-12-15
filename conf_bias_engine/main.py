from threading import Thread

import serial

from conf_bias_engine.arduino import ArduinoCommunicator
from conf_bias_engine.experiment import ConfBiasExperiment
from conf_bias_engine.utils.config import get_arduino_config
from conf_bias_engine.utils.logging import LOGGER


class Main:
    def __init__(self) -> None:
        ard_config = get_arduino_config()
        LOGGER.info("Using port %s at %d baud for Arduino", ard_config.port, ard_config.baudrate)
        self.arduino = ArduinoCommunicator(ser=serial.Serial(ard_config.port, ard_config.baudrate))
        self.experiment = ConfBiasExperiment(arduino=self.arduino)

    def run(self) -> None:
        """Collect serial input in the background and handle it on this thread."""
        reader = Thread(target=self.arduino.read_loop, name="arduino-reader")
        reader.start()
        try:
            self.arduino.process_lines()
        finally:
            self.arduino.stop()
            reader.join()


if __name__ == "__main__":
    m = Main()
    m.run()
