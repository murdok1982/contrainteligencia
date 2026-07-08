import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor
from src.utils.config import settings


class NewsAPIIngestor(BaseIngestor):
    """Ingesta desde NewsAPI y extracción de texto completo."""

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="newsapi", config=config)
        self.api_key: Optional[str] = None
        self.keywords: list[str] = self.config.get("keywords", [])
        self.sources: list[str] = self.config.get("sources", [])
        self._load_credentials()

    def _load_credentials(self):
        self.api_key = os.getenv("NEWSAPI_KEY") or self.config.get("api_key")
        if not self.api_key:
            logger.warning("NEWSAPI_KEY no configurada")

    async def collect(self) -> list[NormalizedMessage]:
        if not self.api_key:
            logger.warning("NewsAPI ingest saltado — api_key faltante")
            return []

        mensajes: list[NormalizedMessage] = []
        try:
            articles = await self._fetch_articles()
            for article in articles:
                full_text = await self._extract_full_text(article.get("url", ""))
                nm = self._article_to_message(article, full_text)
                if nm and self.validate(nm):
                    mensajes.append(nm)
            logger.info("NewsAPI recolectó {n} artículos", n=len(mensajes))
        except Exception as e:
            logger.error("Error en NewsAPI collect: {e}", e=e)
        return mensajes

    async def _fetch_articles(self) -> list[dict]:
        import aiohttp

        if not self.keywords:
            self.keywords = ["inteligencia", "seguridad", "defensa", "ciber"]
        query = " AND ".join(self.keywords)
        desde = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")

        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "from": desde,
            "language": "es",
            "sortBy": "relevancy",
            "pageSize": 50,
            "apiKey": self.api_key,
        }
        if self.sources:
            params["sources"] = ",".join(self.sources)

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=20) as resp:
                if resp.status != 200:
                    logger.error("NewsAPI error {s}: {t}", s=resp.status, t=await resp.text())
                    return []
                data = await resp.json()
                return data.get("articles", [])

    async def _extract_full_text(self, article_url: str) -> Optional[str]:
        if not article_url:
            return None
        try:
            import asyncio
            from newspaper import Article as NewspaperArticle

            def _extract():
                article = NewspaperArticle(article_url)
                article.download()
                article.parse()
                return article.text

            loop = asyncio.get_running_loop()
            text = await loop.run_in_executor(None, _extract)
            return text[:5000] if text else None
        except Exception as e:
            logger.debug("No se pudo extraer texto completo de {url}: {e}", url=article_url, e=e)
            return None

    def _article_to_message(self, article: dict, full_text: Optional[str] = None) -> Optional[NormalizedMessage]:
        try:
            text = full_text or article.get("description") or article.get("content") or ""
            ts_str = article.get("publishedAt")
            ts = self._parse_timestamp(ts_str) if ts_str else datetime.now(timezone.utc)

            return NormalizedMessage(
                source=f"newsapi:{article.get('source', {}).get('name', 'unknown')}",
                text=text,
                timestamp=ts,
                author=article.get("author"),
                url=article.get("url"),
                metadata={
                    "title": article.get("title"),
                    "source_name": article.get("source", {}).get("name"),
                    "description": article.get("description"),
                    "image_url": article.get("urlToImage"),
                },
            )
        except Exception as e:
            logger.debug("Error normalizando artículo NewsAPI: {e}", e=e)
            return None
