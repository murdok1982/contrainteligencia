from abc import ABC, abstractmethod
from typing import Any

from loguru import logger

from src.core.models import NormalizedMessage


class Filter(ABC):
    @abstractmethod
    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        ...


class DeduplicationFilter(Filter):
    def __init__(self):
        self._seen: set[str] = set()

    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        resultado = []
        for m in messages:
            key = m.content_hash or m.url or m.text[:100]
            if key not in self._seen:
                self._seen.add(key)
                resultado.append(m)
        return resultado


class LanguageFilter(Filter):
    LENGUAJES_PERMITIDOS = {"es", "en", "pt", "fr", "de", "it", "ru", "zh", "ar"}

    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        resultado = []
        for m in messages:
            if m.language and m.language not in self.LENGUAJES_PERMITIDOS:
                continue
            resultado.append(m)
        return resultado


class RelevanceFilter(Filter):
    PALABRAS_CLAVE = [
        "inteligencia", "seguridad", "defensa", "ciber", "amenaza",
        "desinformación", "propaganda", "fake", "manipulación",
        "gobierno", "elecciones", "ataque", "guerra", "cognitivo",
    ]

    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        resultado = []
        for m in messages:
            texto = m.text.lower()
            if any(p in texto for p in self.PALABRAS_CLAVE):
                resultado.append(m)
                continue
            if m.metadata and any(
                isinstance(v, str) and any(p in v.lower() for p in self.PALABRAS_CLAVE)
                for v in m.metadata.values()
            ):
                resultado.append(m)
                continue
        return resultado


class SpamFilter(Filter):
    PATRONES_SPAM = [
        "gana dinero", "haz clic aquí", "oferta limitada",
        "100% gratis", "ganaste", "premio", "sorteo",
    ]

    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        resultado = []
        for m in messages:
            texto = m.text.lower()
            if any(s in texto for s in self.PATRONES_SPAM):
                continue
            resultado.append(m)
        return resultado


class FilterPipeline:
    def __init__(self, filters: list[Filter] | None = None):
        self.filters = filters or [
            DeduplicationFilter(),
            LanguageFilter(),
            RelevanceFilter(),
            SpamFilter(),
        ]

    def apply(self, messages: list[NormalizedMessage]) -> list[NormalizedMessage]:
        resultado = messages
        for f in self.filters:
            antes = len(resultado)
            resultado = f.apply(resultado)
            despues = len(resultado)
            if antes != despues:
                logger.debug(f"Filter {f.__class__.__name__}: {antes} -> {despues}")
        return resultado
