import os
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor
from src.utils.config import settings


class TelegramIngestor(BaseIngestor):
    """Ingesta desde canales públicos de Telegram."""

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="telegram", config=config)
        self.api_id: Optional[int] = None
        self.api_hash: Optional[str] = None
        self.channels: list[str] = self.config.get("channels", [])
        self._client = None
        self._load_credentials()

    def _load_credentials(self):
        raw_id = os.getenv("TELEGRAM_API_ID") or self.config.get("api_id")
        self.api_id = int(raw_id) if raw_id else None
        self.api_hash = os.getenv("TELEGRAM_API_HASH") or self.config.get("api_hash")
        if not self.api_id or not self.api_hash:
            logger.warning("TELEGRAM_API_ID / TELEGRAM_API_HASH no configurados")

    async def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            from telethon import TelegramClient
            session = self.config.get("session_name", "contraintel_session")
            self._client = TelegramClient(session, self.api_id, self.api_hash)
            await self._client.connect()
            if not await self._client.is_user_authorized():
                logger.warning("Telegram client no autorizado")
            return self._client
        except Exception as e:
            logger.error("Error creando cliente Telegram: {e}", e=e)
            raise

    async def collect(self) -> list[NormalizedMessage]:
        if not self.api_id or not self.api_hash:
            logger.warning("Telegram ingest saltado — credenciales faltantes")
            return []

        mensajes: list[NormalizedMessage] = []
        try:
            client = await self._get_client()
            for channel in self.channels:
                try:
                    async for msg in client.iter_messages(channel, limit=50):
                        nm = self._message_to_normalized(msg, channel)
                        if nm and self.validate(nm):
                            mensajes.append(nm)
                except Exception as e:
                    logger.error("Error en canal {ch}: {e}", ch=channel, e=e)
            logger.info("Telegram recolectó {n} mensajes", n=len(mensajes))
        except Exception as e:
            logger.error("Error en Telegram collect: {e}", e=e)
        return mensajes

    def _message_to_normalized(self, msg: Any, channel: str) -> Optional[NormalizedMessage]:
        try:
            text = msg.text or msg.message or ""
            if not text.strip():
                return None

            return NormalizedMessage(
                source=f"telegram:{channel}",
                text=text,
                timestamp=msg.date.replace(tzinfo=timezone.utc) if msg.date else datetime.now(timezone.utc),
                author=msg.sender_id and str(msg.sender_id) or None,
                url=f"https://t.me/{channel}/{msg.id}" if hasattr(msg, "id") else None,
                metadata={
                    "channel": channel,
                    "message_id": msg.id,
                    "has_media": bool(msg.media),
                    "views": getattr(msg, "views", None),
                    "forwards": getattr(msg, "forwards", None),
                },
            )
        except Exception as e:
            logger.debug("Error normalizando mensaje Telegram: {e}", e=e)
            return None

    async def start_realtime_monitoring(self, callback: Callable[[NormalizedMessage], None]):
        """Monitorea canales en tiempo real usando polling."""
        if not self.api_id or not self.api_hash:
            return
        client = await self._get_client()
        logger.info("Iniciando monitoreo realtime Telegram...")
        async for msg in client.iter_messages(self.channels[0] if self.channels else None, limit=1):
            nm = self._message_to_normalized(msg, self.channels[0])
            if nm and self.validate(nm):
                await callback(nm)

    async def close(self):
        if self._client and self._client.is_connected():
            await self._client.disconnect()
        await super().close()
