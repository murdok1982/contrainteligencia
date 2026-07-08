import os
import hmac
import hashlib
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Optional

from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor


class FacebookIngestor(BaseIngestor):
    """Ingesta desde Meta Content Library y API de Facebook/Instagram.

    Meta Content Library and API:
    Diseñada para investigadores académicos, de seguridad y políticas públicas.
    Permite acceder a datos públicos de páginas, grupos y cuentas de Instagram en tiempo real.
    La organización debe solicitar acceso formal en https://www.facebook.com/help/contact/715584967698835
    """

    BASE_URL = "https://graph.facebook.com/v21.0"

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="facebook", config=config)
        self.access_token: Optional[str] = None
        self.app_secret: Optional[str] = None
        self.page_ids: list[str] = self.config.get("page_ids", [])
        self.group_ids: list[str] = self.config.get("group_ids", [])
        self.keywords: list[str] = self.config.get("keywords", [])
        self.use_content_library: bool = self.config.get("use_content_library", False)
        self.content_library_token: Optional[str] = None
        self._load_credentials()

    def _load_credentials(self):
        self.access_token = os.getenv("META_ACCESS_TOKEN") or self.config.get("access_token")
        self.app_secret = os.getenv("META_APP_SECRET") or self.config.get("app_secret")
        self.content_library_token = (
            os.getenv("META_CONTENT_LIBRARY_TOKEN")
            or self.config.get("content_library_token")
        )
        if not self.access_token:
            logger.warning("META_ACCESS_TOKEN no configurado")
        if self.use_content_library and not self.content_library_token:
            logger.warning(
                "META_CONTENT_LIBRARY_TOKEN no configurado — "
                "solicita acceso en https://www.facebook.com/help/contact/715584967698835"
            )

    def _generate_appsecret_proof(self) -> Optional[str]:
        if not self.app_secret or not self.access_token:
            return None
        return hmac.new(
            self.app_secret.encode("utf-8"),
            self.access_token.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_params(self, extra: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        params: dict[str, Any] = {
            "access_token": self.access_token,
        }
        proof = self._generate_appsecret_proof()
        if proof:
            params["appsecret_proof"] = proof
        if extra:
            params.update(extra)
        return params

    async def collect(self) -> list[NormalizedMessage]:
        if not self.access_token:
            logger.warning("Facebook ingest saltado — access_token faltante")
            return []

        mensajes: list[NormalizedMessage] = []

        if self.use_content_library and self.content_library_token:
            resultados_cl = await self._collect_content_library()
            mensajes.extend(resultados_cl)

        if self.page_ids:
            resultados_pages = await self._collect_pages()
            mensajes.extend(resultados_pages)

        if self.group_ids:
            resultados_groups = await self._collect_groups()
            mensajes.extend(resultados_groups)

        logger.info("Facebook recolectó {n} mensajes", n=len(mensajes))
        return mensajes

    async def _collect_content_library(self) -> list[NormalizedMessage]:
        """Recolecta usando Meta Content Library API (investigación académica)."""
        import aiohttp

        mensajes: list[NormalizedMessage] = []
        desde = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()

        query_parts = self.keywords or ["desinformación", "propaganda"]
        query = " OR ".join(query_parts)

        url = f"{self.BASE_URL}/content_library"
        params = {
            "query": query,
            "since": desde,
            "content_types": '["post", "photo", "video"]',
            "limit": 50,
            "access_token": self.content_library_token,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=30) as resp:
                    if resp.status != 200:
                        logger.error(
                            "Meta Content Library error {s}: {t}",
                            s=resp.status,
                            t=await resp.text(),
                        )
                        return []

                    data = await resp.json()
                    for item in data.get("data", []):
                        nm = self._content_library_to_message(item)
                        if nm and self.validate(nm):
                            mensajes.append(nm)

                    paginacion = data.get("paging", {}).get("next")
                    while paginacion and len(mensajes) < 200:
                        async with session.get(paginacion, timeout=30) as resp2:
                            if resp2.status != 200:
                                break
                            data2 = await resp2.json()
                            for item in data2.get("data", []):
                                nm = self._content_library_to_message(item)
                                if nm and self.validate(nm):
                                    mensajes.append(nm)
                            paginacion = data2.get("paging", {}).get("next")

        except Exception as e:
            logger.error("Error en Meta Content Library collect: {e}", e=e)

        return mensajes

    async def _collect_pages(self) -> list[NormalizedMessage]:
        """Recolecta posts públicos de páginas de Facebook."""
        import aiohttp

        mensajes: list[NormalizedMessage] = []

        try:
            async with aiohttp.ClientSession() as session:
                for page_id in self.page_ids:
                    url = f"{self.BASE_URL}/{page_id}/posts"
                    params = self._build_params({
                        "fields": "message,created_time,permalink_url,from,shares,likes.summary(true),comments.summary(true)",
                        "limit": 25,
                    })
                    async with session.get(url, params=params, timeout=30) as resp:
                        if resp.status != 200:
                            logger.error(
                                "Error page {p}: {s} - {t}",
                                p=page_id,
                                s=resp.status,
                                t=await resp.text(),
                            )
                            continue
                        data = await resp.json()
                        for post in data.get("data", []):
                            nm = self._post_to_message(post, page_id)
                            if nm and self.validate(nm):
                                mensajes.append(nm)
        except Exception as e:
            logger.error("Error recolectando páginas Facebook: {e}", e=e)

        return mensajes

    async def _collect_groups(self) -> list[NormalizedMessage]:
        """Recolecta posts públicos de grupos de Facebook."""
        import aiohttp

        mensajes: list[NormalizedMessage] = []

        try:
            async with aiohttp.ClientSession() as session:
                for group_id in self.group_ids:
                    url = f"{self.BASE_URL}/{group_id}/feed"
                    params = self._build_params({
                        "fields": "message,created_time,permalink_url,from",
                        "limit": 25,
                    })
                    async with session.get(url, params=params, timeout=30) as resp:
                        if resp.status != 200:
                            logger.error(
                                "Error group {g}: {s} - {t}",
                                g=group_id,
                                s=resp.status,
                                t=await resp.text(),
                            )
                            continue
                        data = await resp.json()
                        for post in data.get("data", []):
                            nm = self._post_to_message(post, group_id)
                            if nm and self.validate(nm):
                                mensajes.append(nm)
        except Exception as e:
            logger.error("Error recolectando grupos Facebook: {e}", e=e)

        return mensajes

    def _content_library_to_message(self, item: dict) -> Optional[NormalizedMessage]:
        try:
            text = item.get("message") or item.get("description") or item.get("caption") or ""
            ts = self._parse_timestamp(item.get("created_time") or item.get("created_at"))
            autor = item.get("from", {}).get("name") if isinstance(item.get("from"), dict) else None
            plataforma = item.get("platform", "facebook")

            return NormalizedMessage(
                source=f"meta_content_library:{plataforma}",
                text=str(text),
                timestamp=ts,
                author=autor or item.get("author_name"),
                url=item.get("permalink_url") or item.get("url"),
                metadata={
                    "id": item.get("id"),
                    "platform": plataforma,
                    "content_type": item.get("content_type", "post"),
                    "engagement": item.get("engagement", {}),
                    "language": item.get("language"),
                    "region": item.get("region"),
                    "account_id": item.get("account_id"),
                    "account_followers": item.get("account_followers"),
                },
            )
        except Exception as e:
            logger.debug("Error normalizando Content Library item: {e}", e=e)
            return None

    def _post_to_message(self, post: dict, source_id: str) -> Optional[NormalizedMessage]:
        try:
            text = post.get("message") or ""
            if not text.strip():
                return None

            ts_str = post.get("created_time")
            ts = self._parse_timestamp(ts_str) if ts_str else datetime.now(timezone.utc)

            autor = post.get("from", {}).get("name") if isinstance(post.get("from"), dict) else None

            likes = (
                post.get("likes", {}).get("summary", {}).get("total_count", 0)
                if isinstance(post.get("likes"), dict)
                else 0
            )
            comments = (
                post.get("comments", {}).get("summary", {}).get("total_count", 0)
                if isinstance(post.get("comments"), dict)
                else 0
            )
            shares = post.get("shares", {}).get("count", 0) if isinstance(post.get("shares"), dict) else 0

            return NormalizedMessage(
                source=f"facebook:{source_id}",
                text=text,
                timestamp=ts,
                author=autor,
                url=post.get("permalink_url") or post.get("permalink_url") or f"https://facebook.com/{post.get('id', '')}",
                metadata={
                    "post_id": post.get("id"),
                    "likes": likes,
                    "comments": comments,
                    "shares": shares,
                    "source_type": "page" if source_id in self.page_ids else "group",
                    "source_id": source_id,
                },
            )
        except Exception as e:
            logger.debug("Error normalizando post Facebook: {e}", e=e)
            return None
