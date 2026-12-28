import yaml
import platform
from pathlib import Path
from sys import float_info
from dataclasses import dataclass



CONFIG_FILE_PATH = Path(__file__).resolve().parents[2] / "config.yaml"


def _validate_timeout(name: str, value: float) -> None:
    # Reject YAML booleans and numbers outside the clock's finite range.
    if type(value) not in (int, float) or not 0 < value <= float_info.max:
        raise ValueError(f"{name} must be a finite positive number of seconds")


@dataclass
class ExperimentConfig:
    content_dir: Path
    inactivity_timeout_seconds: float
    end_of_experiment_timeout_seconds: float
    release_timeout_seconds: float

    def __post_init__(self) -> None:
        _validate_timeout("experiment.inactivity_timeout_seconds", self.inactivity_timeout_seconds)
        _validate_timeout("experiment.end_of_experiment_timeout_seconds", self.end_of_experiment_timeout_seconds)
        _validate_timeout("experiment.release_timeout_seconds", self.release_timeout_seconds)


@dataclass
class LoggingConfig:
    level: str
    output: str
    logfile: str
    overwrite: bool


@dataclass
class ArduinoConfig:
    port: str
    baudrate: int
    encoding: str
    line_ending: str
    field_separator: str
    serial_read_timeout_seconds: float
    serial_write_timeout_seconds: float
    event_queue_timeout_seconds: float

    def __post_init__(self) -> None:
        _validate_timeout("arduino.serial_read_timeout_seconds", self.serial_read_timeout_seconds)
        _validate_timeout("arduino.serial_write_timeout_seconds", self.serial_write_timeout_seconds)
        _validate_timeout("arduino.event_queue_timeout_seconds", self.event_queue_timeout_seconds)


def get_config(config_yaml_path: str | Path | None = None) -> dict:
    path = CONFIG_FILE_PATH if config_yaml_path is None else Path(config_yaml_path)
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def get_experiment_config() -> ExperimentConfig:
    """Load experiment settings and resolve relative content paths beside config.yaml."""
    settings = get_config().get("experiment")
    if not isinstance(settings, dict):
        raise ValueError("Expected an experiment section in config.yaml")

    content_dir = settings.get("content_dir")
    if not isinstance(content_dir, str):
        raise ValueError("Expected a path string for experiment.content_dir in config.yaml")
    directory = Path(content_dir)
    if not directory.is_absolute():
        directory = (CONFIG_FILE_PATH.parent / directory).resolve()
    settings["content_dir"] = directory

    try:
        return ExperimentConfig(**settings)
    except TypeError as error:
        raise ValueError(f"Invalid experiment settings in config.yaml: {error}") from error


def get_logging_config() -> LoggingConfig:
    return LoggingConfig(**get_config()["logging"])


def get_arduino_config() -> ArduinoConfig:
    """Load the Arduino serial settings and select the port for the current OS."""
    ard_config = get_config()["arduino"]
    port = ard_config.get("portwin" if platform.system() == "Windows" else "portlinux")
    return ArduinoConfig(
        port=port,
        baudrate=ard_config.get("baudrate", 115200),
        encoding=ard_config.get("encoding", "ASCII"),
        line_ending=ard_config.get("line_ending", "\r\n"),
        field_separator=ard_config.get("field_separator", " "),
        serial_read_timeout_seconds=ard_config["serial_read_timeout_seconds"],
        serial_write_timeout_seconds=ard_config["serial_write_timeout_seconds"],
        event_queue_timeout_seconds=ard_config["event_queue_timeout_seconds"],
    )
