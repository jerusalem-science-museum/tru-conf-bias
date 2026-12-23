import serial

from conf_bias_engine.arduino import ArduinoCommunicator
from conf_bias_engine.experiment import ConfBiasExperiment
from conf_bias_engine.utils.config import get_arduino_config
from conf_bias_engine.utils.logging import LOGGER


class Main:
    def __init__(self) -> None:
        ard_config = get_arduino_config()
        LOGGER.info("Using port %s at %d baud for Arduino", ard_config.port, ard_config.baudrate)
        self.arduino = ArduinoCommunicator(
            ser=serial.Serial(ard_config.port, ard_config.baudrate),
            encoding=ard_config.encoding,
            line_ending=ard_config.line_ending,
            field_separator=ard_config.field_separator,
        )
        self.experiment = ConfBiasExperiment(arduino=self.arduino)

    def run(self) -> None:
        self.arduino.read_loop()


if __name__ == "__main__":
    m = Main()
    m.run()
