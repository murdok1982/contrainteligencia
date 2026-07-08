import hashlib
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from src.core.models import NormalizedMessage


class BaseIngestor(ABC):
    def __init__(self, source_name: str, config: Optional[dict[str, Any]] = None):
        self.source_name = source_name
        self.config = config or {}
        self._session = None

    @abstractmethod
    async def collect(self) -> list[NormalizedMessage]:
        """Recolecta mensajes desde la fuente configurada."""
        ...

    def normalize(self, raw_data: dict[str, Any]) -> NormalizedMessage:
        """Normaliza un diccionario crudo a un NormalizedMessage."""
        text = raw_data.get("text") or raw_data.get("content") or ""
        author = raw_data.get("author") or raw_data.get("creator") or raw_data.get("username")
        url = raw_data.get("url") or raw_data.get("link")
        raw_ts = raw_data.get("timestamp") or raw_data.get("published") or raw_data.get("date")
        timestamp = self._parse_timestamp(raw_ts)

        message = NormalizedMessage(
            source=self.source_name,
            text=str(text),
            timestamp=timestamp,
            author=str(author) if author else None,
            url=str(url) if url else None,
            metadata=raw_data.get("metadata", {}),
        )
        message.content_hash = self._hash_content(text, url)
        return message

    def validate(self, message: NormalizedMessage) -> bool:
        """Valida que un mensaje tenga contenido mínimo aceptable."""
        if not message.text or len(message.text.strip()) < 10:
            return False
        if not message.content_hash:
            message.content_hash = self._hash_content(message.text, message.url)
        return True

    @staticmethod
    def _hash_content(text: Any, url: Any = None) -> str:
        raw = f"{text}|{url}"
        return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()

    @staticmethod
    def _parse_timestamp(value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            try:
                from dateutil.parser import parse as parse_dt
                return parse_dt(value)
            except Exception:
                pass
        return datetime.now(timezone.utc)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        before_sleep=lambda retry_state: logger.warning(
            "Reintento {n} para {src}", n=retry_state.attempt_number, src=retry_state.args[0].source_name if retry_state.args else "?"
        ),
    )
    async def _fetch_with_retry(self, coro):
        """Envuelve una corutina con reintentos automáticos."""
        return await coro

    async def close(self):
        """Cierra recursos del ingestor."""
        if self._session and not self._session.closed:
            await self._session.close()
            logger.debug("Sesión cerrada para {src}", src=self.source_name)
