import sys
from loguru import logger
from src.utils.config import settings


def setup_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:8s}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    )
    logger.add(
        "logs/contrainteligencia.log",
        level="DEBUG",
        rotation="1 day",
        retention="30 days",
        compression="zip",
    )
