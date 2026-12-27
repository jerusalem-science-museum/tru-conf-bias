import yaml
import platform
from pathlib import Path
from dataclasses import dataclass


CONFIG_FILE_PATH = Path(__file__).resolve().parents[2] / "config.yaml"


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


def get_config(config_yaml_path: str | Path | None = None) -> dict:
    path = CONFIG_FILE_PATH if config_yaml_path is None else Path(config_yaml_path)
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def get_content_dir() -> Path:
    """Resolve relative content paths from the directory containing config.yaml."""
    directory = Path(get_config()["content_dir"])
    if directory.is_absolute():
        return directory
    return (CONFIG_FILE_PATH.parent / directory).resolve()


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
    )
