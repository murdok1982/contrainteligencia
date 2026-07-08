from datetime import datetime, timezone

import pytest
from src.core.models import NormalizedMessage


class TestNormalizedMessage:
    def test_minimal_message(self):
        msg = NormalizedMessage(
            source="test",
            text="contenido de prueba",
            timestamp=datetime.now(timezone.utc),
        )
        assert msg.source == "test"
        assert msg.text == "contenido de prueba"
        assert msg.content_hash is None

    def test_full_message(self):
        ts = datetime.now(timezone.utc)
        msg = NormalizedMessage(
            source="rss:test",
            text="noticia de seguridad",
            timestamp=ts,
            author="autor",
            url="https://test.com",
            language="es",
            content_hash="abc123",
        )
        assert msg.author == "autor"
        assert msg.language == "es"
        assert msg.content_hash == "abc123"

    def test_message_with_metadata(self):
        msg = NormalizedMessage(
            source="telegram:canal",
            text="mensaje de prueba",
            timestamp=datetime.now(timezone.utc),
            metadata={"views": 100, "forwards": 5},
        )
        assert msg.metadata["views"] == 100
        assert msg.metadata["forwards"] == 5


class TestFilters:
    def test_deduplication(self):
        from src.ingest.filters import DeduplicationFilter

        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="mismo", timestamp=ts, content_hash="h1"),
            NormalizedMessage(source="b", text="mismo", timestamp=ts, content_hash="h1"),
            NormalizedMessage(source="c", text="otro", timestamp=ts, content_hash="h2"),
        ]
        f = DeduplicationFilter()
        result = f.apply(msgs)
        assert len(result) == 2

    def test_relevance_filter(self):
        from src.ingest.filters import RelevanceFilter

        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto sobre desinformación", timestamp=ts),
            NormalizedMessage(source="b", text="receta de cocina", timestamp=ts),
        ]
        f = RelevanceFilter()
        result = f.apply(msgs)
        assert len(result) == 1
        assert "desinformación" in result[0].text

    def test_spam_filter(self):
        from src.ingest.filters import SpamFilter

        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="noticia normal", timestamp=ts),
            NormalizedMessage(source="b", text="gana dinero rápido", timestamp=ts),
        ]
        f = SpamFilter()
        result = f.apply(msgs)
        assert len(result) == 1
        assert "gana dinero" not in result[0].text

    def test_filter_pipeline(self):
        from src.ingest.filters import FilterPipeline, DeduplicationFilter, SpamFilter

        ts = datetime.now(timezone.utc)
        msgs = [
            NormalizedMessage(source="a", text="texto normal", timestamp=ts, content_hash="h1"),
            NormalizedMessage(source="b", text="oferta limitada", timestamp=ts, content_hash="h2"),
            NormalizedMessage(source="c", text="texto normal", timestamp=ts, content_hash="h1"),
        ]
        pipeline = FilterPipeline([DeduplicationFilter(), SpamFilter()])
        result = pipeline.apply(msgs)
        assert len(result) == 1
        assert "normal" in result[0].text


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
