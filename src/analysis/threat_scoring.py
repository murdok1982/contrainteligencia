from typing import Any

from loguru import logger

from src.core.models import AlertLevel, AnalysisResult
from src.output.risk_index import RiskIndex, RiskIndexCalculator

MAX_EMOCIONES_TARGET = 5
SEVERIDAD_MAP = {
    "BAJO": 0.2,
    "MEDIO": 0.5,
    "ALTO": 0.8,
    "CRITICO": 1.0,
}
ALERTA_UMBRALES = {
    AlertLevel.CRITICO: {
        "tipo": "ALERTA_ROJA",
        "mensaje": "Ataque cognitivo activo de alta sofisticación. Requiere intervención inmediata.",
        "accion": "notificar_alta_direccion",
    },
    AlertLevel.ALTO: {
        "tipo": "ALERTA_NARANJA",
        "mensaje": "Campaña de desinformación coordinada detectada.",
        "accion": "activar_protocolo_contramedidas",
    },
    AlertLevel.MEDIO: {
        "tipo": "ALERTA_AMARILLA",
        "mensaje": "Posible operación de influencia. Monitoreo intensificado requerido.",
        "accion": "escalar_monitoreo",
    },
    AlertLevel.BAJO: {
        "tipo": "INFORMATIVO",
        "mensaje": "Sin amenazas significativas detectadas.",
        "accion": "continuar_monitoreo",
    },
}


class ThreatScorer:
    def __init__(self):
        self.risk_calculator = RiskIndexCalculator()
        logger.info("ThreatScorer inicializado")

    def score(self, resultado: AnalysisResult) -> dict[str, Any]:
        logger.info("Calculando puntuación de amenaza")
        factores = self._extraer_factores(resultado)
        risk_index = self.risk_calculator.calculate(factores)

        alerta = self._determinar_alerta(risk_index)
        resumen = {
            "risk_index": risk_index.model_dump(),
            "alerta": alerta,
            "ataque_cognitivo_activo": risk_index.nivel in (
                AlertLevel.ALTO, AlertLevel.CRITICO
            ),
            "recomendacion_accion": self._recomendar_accion(risk_index.nivel),
        }
        logger.info(f"Threat score calculado — nivel={risk_index.nivel.value}")
        return resumen

    def _extraer_factores(self, resultado: AnalysisResult) -> dict[str, Any]:
        tactical = resultado.tactical
        psychological = resultado.psychological
        attribution = resultado.attribution

        tecnicas_detectadas = []
        for t in tactical.tecnicas_disarm:
            if isinstance(t, dict):
                tecnicas_detectadas.append(t)
            else:
                tecnicas_detectadas.append({
                    "codigo": getattr(t, "id", "desconocido"),
                    "nombre": getattr(t, "nombre", "desconocido"),
                    "severidad": 0.8 if tactical.nivel_sofisticacion in ("ALTO", "CRITICO") else 0.5,
                })

        numero_emociones = len(psychological.disparadores_emocionales)
        polarizacion = min(1.0, numero_emociones / MAX_EMOCIONES_TARGET) if numero_emociones else 0.0

        mejor_atribucion = max(attribution.probabilidad_origen.values()) if attribution.probabilidad_origen else 0.0

        severidad_disarm = SEVERIDAD_MAP.get(tactical.nivel_sofisticacion, 0.2)

        return {
            "tecnicas_detectadas": tecnicas_detectadas,
            "severidad_disarm": severidad_disarm,
            "polarizacion": polarizacion,
            "confianza_atribucion": attribution.indice_confianza,
            "nivel_coordinacion": mejor_atribucion / 100.0 if mejor_atribucion else 0.0,
        }

    def _determinar_alerta(self, risk_index: RiskIndex) -> dict[str, Any]:
        return ALERTA_UMBRALES.get(risk_index.nivel, ALERTA_UMBRALES[AlertLevel.BAJO])

    def _recomendar_accion(self, nivel: AlertLevel) -> str:
        acciones = {
            AlertLevel.CRITICO: "Activar célula de crisis. Emitir alerta pública. "
                                  "Desplegar contranarrativa inmediata. Notificar a autoridades.",
            AlertLevel.ALTO: "Activar protocolo de contramedidas. Emitir alerta reservada a "
                              "unidades de inteligencia. Preparar prebunking selectivo.",
            AlertLevel.MEDIO: "Aumentar frecuencia de monitoreo. Documentar vectores de ataque. "
                               "Preparar dossier informativo.",
            AlertLevel.BAJO: "Continuar monitoreo de rutina. Sin acción requerida.",
        }
        return acciones.get(nivel, acciones[AlertLevel.BAJO])
