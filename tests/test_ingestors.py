import pytest
from datetime import datetime, timezone

from src.core.models import NormalizedMessage
from src.ingest.filters import (
    DeduplicationFilter,
    FilterPipeline,
    LanguageFilter,
    RelevanceFilter,
    SpamFilter,
)


class TestFiltersDetailed:
    def test_deduplication_by_content_hash(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto", timestamp=ts, content_hash="abc"),
            NormalizedMessage(source="b", text="texto", timestamp=ts, content_hash="abc"),
            NormalizedMessage(source="c", text="otro", timestamp=ts, content_hash="def"),
        ]
        f = DeduplicationFilter()
        result = f.apply(msgs)
        assert len(result) == 2

    def test_language_filter_allows_spanish(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto español", timestamp=ts, language="es"),
            NormalizedMessage(source="b", text="english text", timestamp=ts, language="en"),
            NormalizedMessage(source="c", text="日本語", timestamp=ts, language="zh"),
        ]
        f = LanguageFilter()
        result = f.apply(msgs)
        assert len(result) == 3

    def test_language_filter_rejects_unknown(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto", timestamp=ts, language="es"),
            NormalizedMessage(source="b", text="unknown", timestamp=ts, language="xx"),
        ]
        f = LanguageFilter()
        result = f.apply(msgs)
        assert len(result) == 1
        assert result[0].language == "es"

    def test_language_filter_passes_none(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto sin idioma", timestamp=ts),
        ]
        f = LanguageFilter()
        result = f.apply(msgs)
        assert len(result) == 1

    def test_relevance_filter_keywords(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="noticia sobre desinformación y propaganda", timestamp=ts),
            NormalizedMessage(source="b", text="receta de cocina paso a paso", timestamp=ts),
            NormalizedMessage(source="c", text="amenaza de ciberataque cognitivo", timestamp=ts),
        ]
        f = RelevanceFilter()
        result = f.apply(msgs)
        assert len(result) == 2

    def test_spam_filter_patterns(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="noticia legítima de seguridad", timestamp=ts),
            NormalizedMessage(source="b", text="gana dinero rápido haciendo clic aquí", timestamp=ts),
            NormalizedMessage(source="c", text="oferta limitada 100% gratis", timestamp=ts),
        ]
        f = SpamFilter()
        result = f.apply(msgs)
        assert len(result) == 1
        assert "noticia legítima" in result[0].text

    def test_full_pipeline(self):
        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="análisis de desinformación", timestamp=ts, content_hash="h1", language="es"),
            NormalizedMessage(source="b", text="gana dinero rápido", timestamp=ts, content_hash="h2", language="es"),
            NormalizedMessage(source="c", text="análisis de desinformación", timestamp=ts, content_hash="h1", language="es"),
            NormalizedMessage(source="d", text="otro análisis de propaganda", timestamp=ts, content_hash="h3", language="en"),
            NormalizedMessage(source="e", text="unknown text", timestamp=ts, content_hash="h4", language="xx"),
        ]
        pipeline = FilterPipeline([
            DeduplicationFilter(),
            LanguageFilter(),
            RelevanceFilter(),
            SpamFilter(),
        ])
        result = pipeline.apply(msgs)
        assert len(result) >= 1


class TestFacebookIngestor:
    def test_facebook_imports(self):
        from src.ingest.facebook import FacebookIngestor
        ingestor = FacebookIngestor(config={})
        assert ingestor.source_name == "facebook"
        assert ingestor.keywords == []

    def test_facebook_credentials_missing(self):
        from src.ingest.facebook import FacebookIngestor
        ingestor = FacebookIngestor(config={})
        assert ingestor.access_token is None

    @pytest.mark.asyncio
    async def test_facebook_collect_empty(self):
        from src.ingest.facebook import FacebookIngestor
        ingestor = FacebookIngestor(config={})
        result = await ingestor.collect()
        assert result == []

    def test_post_to_message(self):
        from src.ingest.facebook import FacebookIngestor
        ingestor = FacebookIngestor(config={"page_ids": ["123"]})
        post = {
            "message": "Texto de prueba Facebook",
            "created_time": "2024-01-15T10:00:00+00:00",
            "from": {"name": "Test User"},
            "id": "123_456",
            "permalink_url": "https://facebook.com/123_456",
        }
        msg = ingestor._post_to_message(post, "test_page")
        assert msg is not None
        assert "prueba" in msg.text
        assert msg.author == "Test User"

    def test_content_library_to_message(self):
        from src.ingest.facebook import FacebookIngestor
        ingestor = FacebookIngestor()
        item = {
            "message": "Post desde Content Library",
            "created_time": "2024-01-15T10:00:00+00:00",
            "platform": "facebook",
            "id": "lib_123",
            "account_id": "acc_456",
            "content_type": "post",
        }
        msg = ingestor._content_library_to_message(item)
        assert msg is not None
        assert "Content Library" in msg.text
        assert msg.source == "meta_content_library:facebook"


class TestTikTokIngestor:
    def test_tiktok_imports(self):
        from src.ingest.tiktok import TikTokIngestor
        ingestor = TikTokIngestor(config={})
        assert ingestor.source_name == "tiktok"

    def test_tiktok_credentials_missing(self):
        from src.ingest.tiktok import TikTokIngestor
        ingestor = TikTokIngestor(config={})
        assert ingestor.client_key is None

    @pytest.mark.asyncio
    async def test_tiktok_collect_empty(self):
        from src.ingest.tiktok import TikTokIngestor
        ingestor = TikTokIngestor(config={})
        result = await ingestor.collect()
        assert result == []

    def test_video_to_message(self):
        from src.ingest.tiktok import TikTokIngestor
        ingestor = TikTokIngestor()
        video = {
            "id": "video_123",
            "title": "Título del video TikTok",
            "video_description": "Descripción del video de prueba",
            "create_time": 1705312800,
            "author": {"username": "testuser"},
            "stats": {"like_count": 100, "comment_count": 5, "share_count": 10, "view_count": 5000},
            "hashtags": [{"name": "desinformacion"}, {"name": "prueba"}],
        }
        msg = ingestor._video_to_message(video)
        assert msg is not None
        assert "Título" in msg.text or "Descripción" in msg.text
        assert msg.metadata["like_count"] == 100
        assert "desinformacion" in msg.metadata["hashtags"]


class TestIngestManager:
    @pytest.mark.asyncio
    async def test_manager_initialization(self):
        from src.ingest.manager import IngestManager
        manager = IngestManager(config={})
        assert "rss" in manager.active_sources

    @pytest.mark.asyncio
    async def test_collect_all_empty_config(self):
        from src.ingest.manager import IngestManager
        manager = IngestManager(config={})
        result = await manager.collect_all()
        assert isinstance(result, list)
