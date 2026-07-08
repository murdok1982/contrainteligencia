import asyncio
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from loguru import logger

from src.core.models import NormalizedMessage, IngestReport
from src.ingest.base import BaseIngestor
from src.ingest.filters import (
    DeduplicationFilter,
    FilterPipeline,
    LanguageFilter,
    RelevanceFilter,
    SpamFilter,
)
from src.ingest.rss import RSSIngestor
from src.ingest.telegram import TelegramIngestor
from src.ingest.twitter import TwitterIngestor
from src.ingest.news_api import NewsAPIIngestor
from src.ingest.facebook import FacebookIngestor
from src.ingest.tiktok import TikTokIngestor
from src.utils.config import settings, get_config_path


class IngestManager:
    """Administra todos los ingestors y orquesta la recolección."""

    def __init__(self, config: Optional[dict[str, Any]] = None):
        self.config = config or {}
        self._ingestors: dict[str, BaseIngestor] = {}
        self._realtime_tasks: list[asyncio.Task] = []
        self._register_ingestors()

    def _register_ingestors(self):
        yaml_path = get_config_path("settings.yaml")
        enabled = {}

        try:
            import yaml
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            ingest_config = data.get("ingest", {})
            for src, cfg in ingest_config.items():
                enabled[src] = cfg.get("enabled", False)
        except Exception:
            pass

        registros = [
            ("rss", RSSIngestor, True),
            ("telegram", TelegramIngestor),
            ("twitter", TwitterIngestor),
            ("newsapi", NewsAPIIngestor),
            ("facebook", FacebookIngestor),
            ("tiktok", TikTokIngestor),
        ]

        for entry in registros:
            name = entry[0]
            cls = entry[1]
            force = entry[2] if len(entry) > 2 else False
            if force or enabled.get(name, False):
                try:
                    self._ingestors[name] = cls(config=self.config.get(name, {}))
                    logger.info("Ingestor {name} registrado", name=name)
                except Exception as e:
                    logger.error("Error registrando ingestor {name}: {e}", name=name, e=e)

    def get_ingestor(self, source_type: str) -> Optional[BaseIngestor]:
        return self._ingestors.get(source_type)

    @property
    def active_sources(self) -> list[str]:
        return list(self._ingestors.keys())

    async def collect_all(self) -> list[NormalizedMessage]:
        """Recolecta de todas las fuentes registradas en paralelo."""
        logger.info("Recolectando de {n} fuentes...", n=len(self._ingestors))
        tasks = {}
        for name, ingestor in self._ingestors.items():
            tasks[name] = asyncio.create_task(self._safe_collect(name, ingestor))

        resultados: list[NormalizedMessage] = []
        for name, task in tasks.items():
            try:
                mensajes = await task
                resultados.extend(mensajes)
            except Exception as e:
                logger.error("Fallo en recolección {name}: {e}", name=name, e=e)

        resultados = self._apply_filters(resultados)
        logger.info("Recolección completa: {n} mensajes totales", n=len(resultados))
        return resultados

    async def collect_from(self, source_type: str) -> list[NormalizedMessage]:
        """Recolecta de una fuente específica."""
        ingestor = self._ingestors.get(source_type)
        if not ingestor:
            logger.warning("Fuente {src} no encontrada", src=source_type)
            return []
        mensajes = await self._safe_collect(source_type, ingestor)
        mensajes = self._apply_filters(mensajes)
        logger.info("Recolección de {src}: {n} mensajes", src=source_type, n=len(mensajes))
        return mensajes

    async def _safe_collect(self, name: str, ingestor: BaseIngestor) -> list[NormalizedMessage]:
        try:
            return await ingestor.collect()
        except Exception as e:
            logger.error("Error en {name}: {e}", name=name, e=e)
            return []

    def _apply_filters(self, mensajes: list[NormalizedMessage]) -> list[NormalizedMessage]:
        pipeline = FilterPipeline([
            DeduplicationFilter(),
            LanguageFilter(),
            RelevanceFilter(),
            SpamFilter(),
        ])
        return pipeline.apply(mensajes)

    async def start_realtime_monitoring(
        self, callback: Callable[[NormalizedMessage], None]
    ):
        """Inicia monitoreo en tiempo real de fuentes que lo soporten."""
        logger.info("Iniciando monitoreo en tiempo real...")

        for ingestor in self._ingestors.values():
            if hasattr(ingestor, "start_realtime_monitoring"):
                task = asyncio.create_task(self._safe_collect_realtime(ingestor, callback))
                self._realtime_tasks.append(task)

        if self._realtime_tasks:
            await asyncio.gather(*self._realtime_tasks, return_exceptions=True)

    async def _safe_collect_realtime(self, ingestor: BaseIngestor, callback: Callable):
        try:
            await ingestor.start_realtime_monitoring(callback)
        except Exception as e:
            logger.error("Error en realtime {name}: {e}", name=ingestor.source_name, e=e)

    async def collect_with_report(self) -> IngestReport:
        """Recolecta y devuelve un reporte detallado."""
        reporte = IngestReport(
            source="all",
            total_collected=0,
            total_valid=0,
            total_duplicates=0,
            started_at=datetime.now(timezone.utc),
        )
        try:
            mensajes = await self.collect_all()
            reporte.total_collected = len(mensajes)
            reporte.total_valid = sum(1 for m in mensajes if m.content_hash)
            reporte.finished_at = datetime.now(timezone.utc)
            reporte.duration_seconds = (
                reporte.finished_at - reporte.started_at
            ).total_seconds()
        except Exception as e:
            reporte.errors.append(str(e))
        return reporte

    async def stop_realtime_monitoring(self):
        """Detiene todas las tareas de monitoreo en tiempo real."""
        for task in self._realtime_tasks:
            task.cancel()
        self._realtime_tasks.clear()
        logger.info("Monitoreo en tiempo real detenido")

    async def close_all(self):
        """Cierra todos los ingestors."""
        await self.stop_realtime_monitoring()
        for ingestor in self._ingestors.values():
            await ingestor.close()
