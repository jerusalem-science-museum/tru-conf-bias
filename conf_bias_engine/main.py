import serial

from conf_bias_engine.arduino import ArduinoCommunicationError, ArduinoCommunicator
from conf_bias_engine.content_loader import ContentLoadError, load_content
from conf_bias_engine.experiment_controller import ExperimentController
from conf_bias_engine.logging_display import LoggingDisplay
from conf_bias_engine.utils.config import get_arduino_config, get_experiment_config
from conf_bias_engine.utils.logging import LOGGER, setup_logger


class Main:
    def __init__(self) -> None:
        self._ard_config = get_arduino_config()
        experiment_config = get_experiment_config()
        content = load_content(experiment_config.content_dir)

        LOGGER.info("Using port %s at %d baud for Arduino", self._ard_config.port, self._ard_config.baudrate)
        try:
            port = serial.Serial(
                self._ard_config.port,
                self._ard_config.baudrate,
                timeout=self._ard_config.serial_read_timeout_seconds,
                write_timeout=self._ard_config.serial_write_timeout_seconds,
            )
        except OSError as error:
            raise ArduinoCommunicationError(f"Could not open Arduino port {self._ard_config.port}: {error}") from error
        self.arduino = ArduinoCommunicator(
            ser=port,
            encoding=self._ard_config.encoding,
            line_ending=self._ard_config.line_ending,
            field_separator=self._ard_config.field_separator,
        )
        self.controller = ExperimentController(
            arduino=self.arduino,
            display=LoggingDisplay(),
            content=content,
            config=experiment_config,
        )

    def run(self) -> None:
        try:
            self.arduino.start_reader()
            self.controller.start()
            while self.arduino.process_next_event(timeout_seconds=self._ard_config.event_queue_timeout_seconds):
                self.controller.update()
        finally:
            self.arduino.stop_reader()


def main() -> int:
    setup_logger()
    try:
        try:
            application = Main()
        except ContentLoadError:
            # load_content already logged the offending file and reason.
            return 1
        except (KeyError, ValueError) as error:
            LOGGER.error("Invalid configuration: %s", error)
            return 1
        application.run()
    except ArduinoCommunicationError as error:
        LOGGER.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
