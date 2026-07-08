from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger

from src.core.models import AlertLevel, AnalysisResult


class CounterNarrativeEngine:
    def __init__(self):
        logger.info("CounterNarrativeEngine inicializado")

    def generate_infographic_context(self, resultado: AnalysisResult) -> dict[str, Any]:
        mitigation = resultado.mitigation
        attribution = resultado.attribution
        tactical = resultado.tactical

        narrative_summary = (
            f"Se ha detectado una operación de influencia "
            f"{'atribuida a ' + attribution.actor_sospechoso if attribution.actor_sospechoso != 'Desconocido' else 'de origen no determinado'}. "
            f"El ataque utiliza {len(tactical.tecnicas_disarm)} técnicas de manipulación "
            f"con un nivel de sofisticación {tactical.nivel_sofisticacion}. "
            f"La audiencia objetivo identificada es: {resultado.psychological.target_demografico}."
        )

        return {
            "titulo": "Contexto de Contrainteligencia Cognitiva",
            "resumen": narrative_summary,
            "narrativa_expuesta": attribution.firma_narrativa,
            "mensaje_inoculacion": mitigation.prebunking,
            "mensaje_desmitificador": mitigation.debunking,
            "nivel_alerta": mitigation.nivel_urgencia.value,
            "tecnicas_utilizadas": [
                t.get("nombre") if isinstance(t, dict) else str(t)
                for t in tactical.tecnicas_disarm
            ],
            "generado": datetime.now(timezone.utc).isoformat(),
        }

    def generate_educational_content(self, resultado: AnalysisResult) -> str:
        tactical = resultado.tactical
        psychological = resultado.psychological

        if not tactical.ataque_detectado:
            return "No se detectaron técnicas de manipulación en este contenido."

        tecnicas = "\n".join(
            f"• **{t.get('id', '?')}**: {t.get('nombre', '?')}" +
            (f" — _{t.get('evidencia', '')}_" if t.get('evidencia') else "")
            for t in tactical.tecnicas_disarm if isinstance(t, dict)
        )

        sesgos = ", ".join(psychological.sesgos_cognitivos)
        emociones = ", ".join(
            e.get("emocion", "") if isinstance(e, dict) else str(e)
            for e in psychological.disparadores_emocionales
        )

        return f"""--- ANÁLISIS COGNITIVO ---

⚠️ Este contenido ha sido identificado como potencialmente manipulativo.

TÉCNICAS DETECTADAS:
{tecnicas}

SESGOS EXPLOTADOS: {sesgos}
DISPARADORES EMOCIONALES: {emociones}
AUDIENCIA OBJETIVO: {psychological.target_demografico}

💡 RECOMENDACIÓN: Contrasta esta información con fuentes verificadas antes de compartir."""

    def format_mitigation_output(self, resultado: AnalysisResult) -> dict[str, str]:
        mitigation = resultado.mitigation
        return {
            "prebunking": mitigation.prebunking,
            "debunking": mitigation.debunking,
            "alerta": mitigation.recomendacion_alerta,
            "nivel_urgencia": mitigation.nivel_urgencia.value,
        }

    def calculate_threat_level_spanish(self, resultado: AnalysisResult) -> str:
        levels = {
            AlertLevel.CRITICO: "ATAQUE COGNITIVO ACTIVO — Intervención inmediata requerida",
            AlertLevel.ALTO: "CAMPAÑA DE DESINFORMACIÓN COORDINADA — Activar protocolos",
            AlertLevel.MEDIO: "POSIBLE OPERACIÓN DE INFLUENCIA — Monitoreo intensificado",
            AlertLevel.BAJO: "SIN AMENAZAS SIGNIFICATIVAS — Monitoreo de rutina",
        }
        mitigation = resultado.mitigation
        return levels.get(mitigation.nivel_urgencia, levels[AlertLevel.BAJO])
