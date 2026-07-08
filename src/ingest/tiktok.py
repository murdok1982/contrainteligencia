import os
import time
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Any, Optional

from loguru import logger

from src.core.models import NormalizedMessage
from src.ingest.base import BaseIngestor


class TikTokIngestor(BaseIngestor):
    """Ingesta desde TikTok API (Research y Business).

    Nota: TikTok Research API requiere aprobación oficial.
    Solicitud: https://www.tiktok.com/research
    """

    BASE_URL = "https://open.tiktokapis.com/v2"

    def __init__(self, config: Optional[dict[str, Any]] = None):
        super().__init__(source_name="tiktok", config=config)
        self.client_key: Optional[str] = None
        self.client_secret: Optional[str] = None
        self.access_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.keywords: list[str] = self.config.get("keywords", [])
        self.hashtags: list[str] = self.config.get("hashtags", [])
        self.accounts: list[str] = self.config.get("accounts", [])
        self._token_expires_at: float = 0.0
        self._load_credentials()

    def _load_credentials(self):
        self.client_key = os.getenv("TIKTOK_CLIENT_KEY") or self.config.get("client_key")
        self.client_secret = os.getenv("TIKTOK_CLIENT_SECRET") or self.config.get("client_secret")
        self.access_token = os.getenv("TIKTOK_ACCESS_TOKEN") or self.config.get("access_token")
        self.refresh_token = os.getenv("TIKTOK_REFRESH_TOKEN") or self.config.get("refresh_token")

        if not self.client_key or not self.client_secret:
            logger.warning("TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET no configurados")

    async def _ensure_token(self) -> bool:
        if self.access_token and time.time() < self._token_expires_at:
            return True

        if self.refresh_token:
            return await self._refresh_access_token()

        return await self._generate_access_token()

    async def _generate_access_token(self) -> bool:
        import aiohttp

        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.BASE_URL}/oauth/token/"
                data = {
                    "client_key": self.client_key,
                    "client_secret": self.client_secret,
                    "grant_type": "client_credentials",
                }
                async with session.post(url, data=data, timeout=15) as resp:
                    if resp.status != 200:
                        logger.error("Error generando token TikTok: {s}", s=resp.status)
                        return False
                    result = await resp.json()
                    self.access_token = result.get("access_token")
                    expires_in = result.get("expires_in", 7200)
                    self._token_expires_at = time.time() + expires_in - 60
                    return bool(self.access_token)
        except Exception as e:
            logger.error("Error en autenticación TikTok: {e}", e=e)
            return False

    async def _refresh_access_token(self) -> bool:
        import aiohttp

        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.BASE_URL}/oauth/refresh/"
                data = {
                    "client_key": self.client_key,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                }
                async with session.post(url, data=data, timeout=15) as resp:
                    if resp.status != 200:
                        logger.warning("No se pudo refrescar token — generando nuevo")
                        return await self._generate_access_token()
                    result = await resp.json()
                    self.access_token = result.get("access_token")
                    self.refresh_token = result.get("refresh_token", self.refresh_token)
                    expires_in = result.get("expires_in", 7200)
                    self._token_expires_at = time.time() + expires_in - 60
                    return True
        except Exception as e:
            logger.error("Error refrescando token TikTok: {e}", e=e)
            return False

    async def collect(self) -> list[NormalizedMessage]:
        if not self.client_key or not self.client_secret:
            logger.warning("TikTok ingest saltado — credenciales faltantes")
            return []

        if not await self._ensure_token():
            logger.warning("TikTok ingest saltado — no se pudo autenticar")
            return []

        mensajes: list[NormalizedMessage] = []
        mensajes.extend(await self._search_videos())
        mensajes.extend(await self._collect_hashtags())
        mensajes.extend(await self._collect_accounts())

        logger.info("TikTok recolectó {n} videos", n=len(mensajes))
        return mensajes

    async def _search_videos(self) -> list[NormalizedMessage]:
        import aiohttp

        if not self.keywords:
            return []

        mensajes: list[NormalizedMessage] = []
        query = " OR ".join(self.keywords)

        url = f"{self.BASE_URL}/video/search/"
        headers = {"Authorization": f"Bearer {self.access_token}"}
        params = {
            "query": query,
            "max_count": 50,
            "fields": "id,title,video_description,create_time,author,stats,hashtags,music",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, params=params, timeout=20) as resp:
                    if resp.status != 200:
                        logger.error("Error search TikTok: {s} - {t}", s=resp.status, t=await resp.text())
                        return []
                    data = await resp.json()
                    for video in data.get("data", {}).get("videos", []):
                        nm = self._video_to_message(video)
                        if nm and self.validate(nm):
                            mensajes.append(nm)

                    cursor = data.get("data", {}).get("cursor")
                    while cursor and len(mensajes) < 200:
                        params["cursor"] = cursor
                        async with session.get(url, headers=headers, params=params, timeout=20) as resp2:
                            if resp2.status != 200:
                                break
                            data2 = await resp2.json()
                            for video in data2.get("data", {}).get("videos", []):
                                nm = self._video_to_message(video)
                                if nm and self.validate(nm):
                                    mensajes.append(nm)
                            cursor = data2.get("data", {}).get("cursor")
        except Exception as e:
            logger.error("Error en búsqueda TikTok: {e}", e=e)

        return mensajes

    async def _collect_hashtags(self) -> list[NormalizedMessage]:
        import aiohttp

        if not self.hashtags:
            return []

        mensajes: list[NormalizedMessage] = []

        try:
            async with aiohttp.ClientSession() as session:
                for hashtag in self.hashtags:
                    tag = hashtag.replace("#", "").strip()
                    url = f"{self.BASE_URL}/hashtag/{tag}/videos/"
                    headers = {"Authorization": f"Bearer {self.access_token}"}
                    params = {
                        "max_count": 30,
                        "fields": "id,title,video_description,create_time,author,stats",
                    }
                    async with session.get(url, headers=headers, params=params, timeout=20) as resp:
                        if resp.status != 200:
                            logger.debug("Error hashtag {h} TikTok: {s}", h=tag, s=resp.status)
                            continue
                        data = await resp.json()
                        for video in data.get("data", {}).get("videos", []):
                            nm = self._video_to_message(video)
                            if nm and self.validate(nm):
                                mensajes.append(nm)
        except Exception as e:
            logger.error("Error recolectando hashtags TikTok: {e}", e=e)

        return mensajes

    async def _collect_accounts(self) -> list[NormalizedMessage]:
        import aiohttp

        if not self.accounts:
            return []

        mensajes: list[NormalizedMessage] = []

        try:
            async with aiohttp.ClientSession() as session:
                for account in self.accounts:
                    username = account.replace("@", "").strip()
                    url = f"{self.BASE_URL}/user/{username}/videos/"
                    headers = {"Authorization": f"Bearer {self.access_token}"}
                    params = {
                        "max_count": 30,
                        "fields": "id,title,video_description,create_time,stats,hashtags",
                    }
                    async with session.get(url, headers=headers, params=params, timeout=20) as resp:
                        if resp.status != 200:
                            logger.debug("Error cuenta {a} TikTok: {s}", a=username, s=resp.status)
                            continue
                        data = await resp.json()
                        for video in data.get("data", {}).get("videos", []):
                            nm = self._video_to_message(video, username)
                            if nm and self.validate(nm):
                                mensajes.append(nm)
        except Exception as e:
            logger.error("Error recolectando cuentas TikTok: {e}", e=e)

        return mensajes

    def _video_to_message(self, video: dict, account_name: Optional[str] = None) -> Optional[NormalizedMessage]:
        try:
            text = video.get("title") or video.get("video_description") or ""
            ts = video.get("create_time")
            if isinstance(ts, (int, float)):
                ts = datetime.fromtimestamp(ts, tz=timezone.utc)
            else:
                ts = self._parse_timestamp(ts) if ts else datetime.now(timezone.utc)

            autor = account_name or video.get("author", {}).get("username") if isinstance(video.get("author"), dict) else None
            stats = video.get("stats", {}) or {}
            hashtags_raw = video.get("hashtags", []) or []

            return NormalizedMessage(
                source="tiktok",
                text=str(text),
                timestamp=ts,
                author=str(autor) if autor else None,
                url=f"https://www.tiktok.com/@{autor or 'unknown'}/video/{video.get('id', '')}" if video.get("id") else None,
                metadata={
                    "video_id": video.get("id"),
                    "like_count": stats.get("like_count", 0),
                    "comment_count": stats.get("comment_count", 0),
                    "share_count": stats.get("share_count", 0),
                    "view_count": stats.get("view_count", 0),
                    "hashtags": [h.get("name", "") if isinstance(h, dict) else str(h) for h in hashtags_raw],
                    "music_id": video.get("music", {}).get("id") if isinstance(video.get("music"), dict) else None,
                },
            )
        except Exception as e:
            logger.debug("Error normalizando video TikTok: {e}", e=e)
            return None
