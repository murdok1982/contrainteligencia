from typing import Any

from loguru import logger

from src.core.models import (
    EmocionDetectada,
    GrupoIdentificado,
    PolarizationResult,
    SentimentResult,
    SentimientoOracion,
)

LEXICON_POSITIVO = [
    "bien", "bueno", "excelente", "maravilloso", "feliz", "alegre",
    "positivo", "optimista", "esperanza", "confianza", "paz",
    "good", "great", "excellent", "wonderful", "happy", "positive",
]
LEXICON_NEGATIVO = [
    "mal", "malo", "terrible", "horrible", "triste", "deprimente",
    "negativo", "pesimista", "miedo", "amenaza", "peligro", "odio",
    "bad", "terrible", "awful", "sad", "negative", "fear", "hate",
]
LEXICON_EMOCIONES = {
    "ira": ["rabia", "furioso", "indignado", "odio", "violento", "ira"],
    "miedo": ["miedo", "temor", "amenaza", "peligro", "aterrorizado", "pánico"],
    "tristeza": ["triste", "deprimente", "lamentable", "desesperanza", "pesimista"],
    "alegria": ["feliz", "alegre", "maravilloso", "excelente", "bien", "optimista"],
    "asco": ["asqueroso", "repugnante", "nauseabundo", "despreciable", "detestable"],
    "confianza": ["confianza", "seguro", "creer", "fiable", "garantizado", "certeza"],
}
MARCADORES_NOSOTROS = [
    "nosotros", "nuestro", "la patria", "el pueblo", "los ciudadanos",
    "la nación", "nuestra gente", "los patriotas",
]
MARCADORES_ELLOS = [
    "ellos", "ellos quieren", "el enemigo", "los otros", "los de fuera",
    "los corruptos", "la élite", "el sistema", "el establishment",
    "los traidores", "los radicales",
]
MARCADORES_DESHUMANIZACION = [
    "ratas", "cucarachas", "parásitos", "escoria", "plaga",
    "alimañas", "bestias", "animales",
]
UMBRAL_SUBJETIVIDAD = 0.5
UMBRAL_POLARIDAD = 0.3


class SentimentAnalyzer:
    def __init__(self):
        self._nlp = None
        logger.info("SentimentAnalyzer inicializado")

    def _get_nlp(self):
        if self._nlp is not None:
            return self._nlp
        try:
            import spacy
            try:
                self._nlp = spacy.load("es_core_news_sm")
                logger.info("Modelo spaCy español cargado")
            except OSError:
                logger.warning("es_core_news_sm no disponible — usando split básico")
                self._nlp = None
        except ImportError:
            logger.warning("spacy no instalado — usando split básico")
            self._nlp = None
        return self._nlp

    def _segmentar_oraciones(self, text: str) -> list[str]:
        nlp = self._get_nlp()
        if nlp:
            doc = nlp(text)
            return [str(s).strip() for s in doc.sents if str(s).strip()]
        return [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]

    def analyze(self, text: str) -> dict[str, Any]:
        logger.debug("Analizando sentimiento del texto")
        oraciones = self._segmentar_oraciones(text)

        analisis_oraciones = []
        polaridades = []
        subjetividades = []

        for oracion in oraciones:
            polaridad, subjetividad = self._analizar_oracion(oracion)
            polaridades.append(polaridad)
            subjetividades.append(subjetividad)
            analisis_oraciones.append(SentimientoOracion(
                oracion=oracion,
                polaridad=round(polaridad, 4),
                subjetividad=round(subjetividad, 4),
            ))

        polaridad_global = sum(polaridades) / len(polaridades) if polaridades else 0.0
        subjetividad_global = sum(subjetividades) / len(subjetividades) if subjetividades else 0.0

        emociones = self._detectar_emociones(text, polaridad_global, subjetividad_global)
        intensidad = sum(e.intensidad for e in emociones) / len(emociones) if emociones else 0.0

        result = SentimentResult(
            texto_original=text,
            polaridad_global=round(polaridad_global, 4),
            subjetividad_global=round(subjetividad_global, 4),
            emociones_detectadas=emociones,
            analisis_por_oracion=analisis_oraciones,
            intensidad_emocional=round(intensidad, 4),
        )
        return result.model_dump()

    def _analizar_oracion(self, oracion: str) -> tuple[float, float]:
        try:
            from textblob import TextBlob
            blob = TextBlob(oracion)
            if blob.sentiment.polarity != 0.0 or blob.sentiment.subjectivity != 0.0:
                return (blob.sentiment.polarity, blob.sentiment.subjectivity)
        except ImportError:
            pass

        tokens = oracion.lower().split()
        if not tokens:
            return (0.0, 0.0)

        positivos = sum(1 for t in tokens if t.strip(".,!?¿¡") in LEXICON_POSITIVO)
        negativos = sum(1 for t in tokens if t.strip(".,!?¿¡") in LEXICON_NEGATIVO)
        total_marcados = positivos + negativos

        if total_marcados == 0:
            return (0.0, 0.0)

        polaridad = (positivos - negativos) / total_marcados
        polaridad = max(-1.0, min(1.0, polaridad))
        subjetividad = min(1.0, total_marcados / len(tokens) * 2)

        return (polaridad, subjetividad)

    def _detectar_emociones(self, text: str, polaridad: float,
                            subjetividad: float) -> list[EmocionDetectada]:
        texto_lower = text.lower()
        resultados = []

        for emocion, palabras in LEXICON_EMOCIONES.items():
            intensidad = sum(1 for p in palabras if p in texto_lower) / len(palabras)
            if intensidad > 0:
                resultados.append(EmocionDetectada(
                    emocion=emocion,
                    puntaje=round(intensidad, 4),
                    intensidad=round(intensidad * (0.5 + abs(polaridad) * 0.5), 4),
                ))

        if not resultados and subjetividad > UMBRAL_SUBJETIVIDAD:
            if polaridad < -UMBRAL_POLARIDAD:
                resultados.append(EmocionDetectada(emocion="negatividad", puntaje=0.3, intensidad=0.3))
            elif polaridad > UMBRAL_POLARIDAD:
                resultados.append(EmocionDetectada(emocion="positividad", puntaje=0.3, intensidad=0.3))

        return resultados

    def analyze_polarization(self, text: str) -> dict[str, Any]:
        logger.debug("Analizando polarización del texto")
        texto_lower = text.lower()

        cuenta_nosotros = sum(texto_lower.count(m) for m in MARCADORES_NOSOTROS)
        cuenta_ellos = sum(texto_lower.count(m) for m in MARCADORES_ELLOS)
        cuenta_deshumanizacion = sum(texto_lower.count(m) for m in MARCADORES_DESHUMANIZACION)

        total_marcadores = cuenta_nosotros + cuenta_ellos + cuenta_deshumanizacion
        indice = min(1.0, total_marcadores / max(1, len(text.split())) * 10)

        grupos_objetivo = []
        if cuenta_nosotros > 0:
            grupos_objetivo.append(GrupoIdentificado(
                nombre="ingrupo",
                tipo="identidad_grupal",
                frecuencia=cuenta_nosotros,
                contexto=["nosotros", "nuestro"],
            ))
        if cuenta_ellos > 0:
            grupos_objetivo.append(GrupoIdentificado(
                nombre="exogrupo",
                tipo="oposicion",
                frecuencia=cuenta_ellos,
                contexto=["ellos", "el enemigo"],
            ))

        grupos_atacados = [g for g in grupos_objetivo if g.nombre == "exogrupo"]

        result = PolarizationResult(
            texto_original=text,
            indice_polarizacion=round(indice, 4),
            lenguaje_nosotros_vs_ellos=cuenta_nosotros > 0 and cuenta_ellos > 0,
            deshumanizacion=cuenta_deshumanizacion > 0,
            grupos_objetivo=grupos_objetivo,
            grupos_atacados=grupos_atacados,
        )
        return result.model_dump()
