import platform
import yaml
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILE_PATH = "config.yaml"  # TODO: is it ok to not have full path here? should this even be here as constant?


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


def get_config(config_yaml_path: str = CONFIG_FILE_PATH) -> dict:
    with Path(config_yaml_path).open("r", encoding="utf-8") as _f:
        _config = yaml.safe_load(_f)
    return _config


def get_logging_config() -> LoggingConfig:
    return LoggingConfig(**get_config()["logging"])


def get_arduino_config() -> ArduinoConfig:
    """Load the Arduino serial settings and select the port for the current OS."""
    ard_config = get_config()["arduino"]
    port = ard_config.get("portwin" if platform.system() == "Windows" else "portlinux")
    return ArduinoConfig(
        port=port,
        baudrate=ard_config.get("baudrate"),
        encoding=ard_config.get("encoding", "ASCII"),
        line_ending=ard_config.get("line_ending", "\r\n"),
        field_separator=ard_config.get("field_separator", " "),
    )
