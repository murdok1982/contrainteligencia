from datetime import datetime, timezone
from typing import Any

from loguru import logger

from src.core.models import AccountProfile, BotAnalysisResult, NormalizedMessage

SCORE_ALTA_FRECUENCIA = 0.2
SCORE_FRECUENCIA_PROMEDIO = 0.15
SCORE_CONTENIDO_REPETITIVO = 0.2
SCORE_RATIO_ANORMAL = 0.15
SCORE_CUENTA_RECIENTE = 0.2


class BotDetector:
    SENALES_BOT = [
        "alta_frecuencia_posts",
        "horarios_regulares",
        "contenido_repetitivo",
        "cuenta_reciente",
        "baja_ratio_seguidores_siguiendo",
        "sin_biografia",
        "sin_imagen_perfil",
        "nombre_generico",
    ]

    def __init__(self, threshold: float = 0.7):
        self.threshold = threshold
        self._profiles: dict[str, AccountProfile] = {}
        logger.info(f"BotDetector inicializado (threshold={threshold})")

    def analyze_accounts(self, messages: list[NormalizedMessage]) -> list[dict[str, Any]]:
        logger.debug(f"Analizando {len(messages)} mensajes para detección de bots")
        for msg in messages:
            if msg.author:
                self._actualizar_perfil(msg)

        resultados = []
        for account_id, profile in self._profiles.items():
            resultado = self._evaluar_cuenta(account_id, profile)
            resultados.append(resultado.model_dump())

        bots = sum(1 for r in resultados if r["es_bot"])
        logger.info(f"Detección de bots completada: {bots} bots de {len(resultados)} cuentas")
        return resultados

    def _actualizar_perfil(self, msg: NormalizedMessage):
        author = msg.author or "anonimo"
        if author not in self._profiles:
            self._profiles[author] = AccountProfile(
                user_id=author,
                username=author,
                metadata={"fuentes": []},
            )

        profile = self._profiles[author]
        profile.total_posts += 1
        profile.metadata.setdefault("fuentes", [])
        if msg.source not in profile.metadata["fuentes"]:  # type: ignore
            profile.metadata["fuentes"].append(msg.source)  # type: ignore

    def _evaluar_cuenta(self, account_id: str, profile: AccountProfile) -> BotAnalysisResult:
        senales = []
        score = 0.0

        if profile.total_posts > 100:
            senales.append("alta_frecuencia_posts")
            score += SCORE_ALTA_FRECUENCIA

        if profile.frecuencia_posts_avg > 10:
            senales.append("alta_frecuencia_promedio")
            score += SCORE_FRECUENCIA_PROMEDIO

        if profile.contenido_repetitivo_ratio > 0.5:
            senales.append("contenido_repetitivo")
            score += SCORE_CONTENIDO_REPETITIVO

        if profile.seguidores > 0 and profile.siguiendo > 0:
            ratio = profile.seguidores / max(1, profile.siguiendo)
            if ratio < 0.1 or ratio > 100:
                senales.append("ratio_seguidores_anormal")
                score += SCORE_RATIO_ANORMAL

        if profile.fecha_creacion:
            antiguedad_dias = (datetime.now(timezone.utc) - profile.fecha_creacion).days
            if antiguedad_dias < 30:
                senales.append("cuenta_reciente")
                score += SCORE_CUENTA_RECIENTE

        score = min(1.0, score)
        return BotAnalysisResult(
            account_id=account_id,
            es_bot=score >= self.threshold,
            bot_score=round(score, 4),
            senales_detectadas=senales,
            confianza=round(score, 4),
        )
