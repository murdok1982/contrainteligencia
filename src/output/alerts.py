import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Optional

from loguru import logger

from src.core.models import AlertLevel, AnalysisResult


class AlertChannel(str, Enum):
    CONSOLA = "consola"
    ARCHIVO = "archivo"
    WEBHOOK = "webhook"
    API = "api"


class Alert:
    def __init__(self, nivel: AlertLevel, titulo: str, mensaje: str,
                 fuente: str = "sistema",
                 recomendacion: str = "",
                 datos: Optional[dict[str, Any]] = None):
        self.nivel = nivel
        self.titulo = titulo
        self.mensaje = mensaje
        self.fuente = fuente
        self.recomendacion = recomendacion
        self.datos = datos or {}
        self.timestamp = datetime.now(timezone.utc)
        self.id = f"alert-{int(self.timestamp.timestamp())}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nivel": self.nivel.value,
            "titulo": self.titulo,
            "mensaje": self.mensaje,
            "fuente": self.fuente,
            "recomendacion": self.recomendacion,
            "datos": self.datos,
            "timestamp": self.timestamp.isoformat(),
        }


class AlertManager:
    MAX_ALERT_HISTORY = 500

    def __init__(self):
        self._handlers: dict[AlertChannel, list[Callable[[Alert], None]]] = {
            channel: [] for channel in AlertChannel
        }
        self._alert_history: list[Alert] = []
        logger.info("AlertManager inicializado")

    def register_handler(self, channel: AlertChannel,
                         handler: Callable[[Alert], None]):
        self._handlers[channel].append(handler)
        logger.debug(f"Handler registrado para canal {channel}")

    def emit(self, alert: Alert):
        self._alert_history.append(alert)
        if len(self._alert_history) > self.MAX_ALERT_HISTORY:
            self._alert_history = self._alert_history[-self.MAX_ALERT_HISTORY:]

        if alert.nivel in (AlertLevel.ALTO, AlertLevel.CRITICO):
            for handler in self._handlers[AlertChannel.CONSOLA]:
                try:
                    handler(alert)
                except Exception as e:
                    logger.error(f"Error en handler consola: {e}")

            for handler in self._handlers.get(AlertChannel.WEBHOOK, []):
                try:
                    handler(alert)
                except Exception as e:
                    logger.error(f"Error en handler webhook: {e}")

        for handler in self._handlers.get(AlertChannel.ARCHIVO, []):
            try:
                handler(alert)
            except Exception as e:
                logger.error(f"Error en handler archivo: {e}")

    def from_threat_score(self, threat_score: dict[str, Any]) -> Optional[Alert]:
        alerta_info = threat_score.get("alerta", {})
        risk_index = threat_score.get("risk_index", {})

        if not alerta_info:
            return None

        nivel_map = {
            "ALERTA_ROJA": AlertLevel.CRITICO,
            "ALERTA_NARANJA": AlertLevel.ALTO,
            "ALERTA_AMARILLA": AlertLevel.MEDIO,
            "INFORMATIVO": AlertLevel.BAJO,
        }
        tipo = alerta_info.get("tipo", "INFORMATIVO")
        nivel = nivel_map.get(tipo, AlertLevel.BAJO)

        return Alert(
            nivel=nivel,
            titulo=f"Alerta de Contrainteligencia: {risk_index.get('nivel', 'INFO')}",
            mensaje=alerta_info.get("mensaje", ""),
            fuente="sistema",
            recomendacion=alerta_info.get("accion", ""),
            datos=risk_index,
        )

    def get_history(self, nivel: Optional[AlertLevel] = None,
                    limit: int = 50) -> list[Alert]:
        alerts = self._alert_history
        if nivel:
            alerts = [a for a in alerts if a.nivel == nivel]
        return alerts[-limit:]

    def clear_history(self):
        self._alert_history.clear()
        logger.info("Historial de alertas limpiado")


def console_handler(alert: Alert):
    iconos = {
        AlertLevel.CRITICO: "🚨",
        AlertLevel.ALTO: "⚠️",
        AlertLevel.MEDIO: "⚡",
        AlertLevel.BAJO: "ℹ️",
    }
    icono = iconos.get(alert.nivel, "📋")
    print(f"\n{icono} [{alert.nivel.value}] {alert.titulo}")
    print(f"   {alert.mensaje}")
    if alert.recomendacion:
        print(f"   → {alert.recomendacion}")
    print()
