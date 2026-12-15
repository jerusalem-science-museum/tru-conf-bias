import platform
import yaml
from dataclasses import dataclass
from pathlib import Path

from conf_bias_engine.utils.logging import LOGGER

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


def get_config(config_yaml_path: str = CONFIG_FILE_PATH) -> dict:
    with Path(config_yaml_path).open("r", encoding="utf-8") as _f:
        _config = yaml.safe_load(_f)
    return _config


def get_logging_config() -> LoggingConfig:
    return LoggingConfig(**get_config()["logging"])


def get_arduino_config() -> ArduinoConfig:
    """Pick the right port for the current OS."""
    ard_config = get_config()["arduino"]
    port = ard_config.get("portwin" if platform.system() == "Windows" else "portlinux")
    baudrate = ard_config.get("baudrate")

    LOGGER.info("Using port %s in baudrate %d for arduino serial connection", port, baudrate)

    return ArduinoConfig(port=port, baudrate=baudrate)
