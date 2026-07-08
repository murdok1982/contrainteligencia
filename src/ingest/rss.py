from datetime import datetime, timezone
from typing import Any, Optional

import feedparser
from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor
from src.utils.config import settings, get_config_path


class RSSIngestor(BaseIngestor):
    """Ingesta desde fuentes RSS/Atom."""

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="rss", config=config)
        self.feed_urls: list[str] = []
        self._seen_urls: set[str] = set()
        self._load_feeds()

    def _load_feeds(self):
        yaml_path = get_config_path("settings.yaml")
        try:
            import yaml
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            feeds = data.get("ingest", {}).get("rss", {}).get("feeds", [])
            if isinstance(feeds, list):
                self.feed_urls = feeds
        except Exception as e:
            logger.warning("No se pudieron cargar feeds desde settings.yaml: {e}", e=e)
            self.feed_urls = self.config.get("feeds", [])

        logger.info("RSSIngestor cargado con {n} feeds", n=len(self.feed_urls))

    async def collect(self) -> list[NormalizedMessage]:
        mensajes: list[NormalizedMessage] = []
        for url in self.feed_urls:
            try:
                parsed = await self._fetch_feed(url)
                for entry in parsed.entries:
                    msg = self._entry_to_message(entry, url)
                    if msg and self._is_unique(msg):
                        mensajes.append(msg)
            except Exception as e:
                logger.error("Error en feed {url}: {e}", url=url, e=e)
        logger.info("RSS recolectó {n} mensajes nuevos", n=len(mensajes))
        return mensajes

    async def _fetch_feed(self, url: str):
        import asyncio
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, feedparser.parse, url)

    def _entry_to_message(self, entry: Any, feed_url: str) -> Optional[NormalizedMessage]:
        try:
            text = (entry.get("summary") or entry.get("description") or entry.get("title") or "")
            link = entry.get("link") or ""
            author = entry.get("author") or entry.get("creator")
            published = entry.get("published") or entry.get("updated")
            ts = self._parse_timestamp(published) if published else datetime.now(timezone.utc)

            msg = NormalizedMessage(
                source=f"rss:{feed_url}",
                text=str(text),
                timestamp=ts,
                author=str(author) if author else None,
                url=link,
                metadata={
                    "feed_url": feed_url,
                    "title": entry.get("title"),
                    "tags": [t.get("term", "") for t in entry.get("tags", []) if hasattr(t, "get")],
                },
            )
            msg.content_hash = self._hash_content(text, link)
            return msg if self.validate(msg) else None
        except Exception as e:
            logger.debug("Error normalizando entrada RSS: {e}", e=e)
            return None

    def _is_unique(self, msg: NormalizedMessage) -> bool:
        if msg.url and msg.url in self._seen_urls:
            return False
        if msg.url:
            self._seen_urls.add(msg.url)
        return True
