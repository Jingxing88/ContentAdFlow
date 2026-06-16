import sys
from pathlib import Path
from loguru import logger as _base_logger

_LOG_DIR = Path(__file__).parent.parent / "logs"
_LOG_DIR.mkdir(exist_ok=True)

_configured = False


def _configure():
    global _configured
    if _configured:
        return
    _base_logger.remove()
    _base_logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{extra[name]}</cyan> | {message}",
        level="INFO",
    )
    _base_logger.add(
        _LOG_DIR / "pipeline_{time:YYYY-MM-DD}.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[name]} | {message}",
        rotation="1 day",
        retention="7 days",
        level="DEBUG",
    )
    _configured = True


def get_logger(name: str):
    _configure()
    return _base_logger.bind(name=name)
