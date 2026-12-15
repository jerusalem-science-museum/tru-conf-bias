import logging
import sys
from enum import Enum, auto
import time
import functools

from conf_bias_engine.utils.config import get_logging_config


class OutputTarget(Enum):
    FILE = auto()
    STDOUT = auto()
    BOTH = auto()


def _parse_level(level_name: str) -> int:
    # Map string (DEBUG, INFO, etc.) to logging level
    return getattr(logging, level_name.upper(), logging.INFO)


def setup_logger(name: str = "experiment") -> logging.Logger:
    log_cfg = get_logging_config()

    level = _parse_level(log_cfg.level)
    output_str = log_cfg.output.upper()
    logfile = log_cfg.logfile
    overwrite = log_cfg.overwrite

    if output_str == "FILE":
        output = OutputTarget.FILE
    elif output_str == "STDOUT":
        output = OutputTarget.STDOUT
    else:
        output = OutputTarget.BOTH

    logger = logging.getLogger(name)
    logger.setLevel(level)

    if logger.handlers:
        return logger

    fmt = "%(asctime)s - %(levelname)s - %(funcName)s() - %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(fmt=fmt, datefmt=datefmt)

    file_mode = "w" if overwrite else "a"

    if output in (OutputTarget.FILE, OutputTarget.BOTH):
        file_handler = logging.FileHandler(logfile, mode=file_mode, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    if output in (OutputTarget.STDOUT, OutputTarget.BOTH):
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    return logger


def timed(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        t0 = time.perf_counter()
        result = func(*args, **kwargs)
        LOGGER.debug(f"[TIMER] {func.__name__}: {time.perf_counter() - t0:.3f}s")
        return result

    return wrapper


# Default logger you can import directly
LOGGER = setup_logger()
