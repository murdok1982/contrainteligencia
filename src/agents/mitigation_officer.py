from typing import Any

from src.agents.base import BaseAgent
from src.core.models import AlertLevel, MitigationReport


class MitigationOfficerAgent(BaseAgent):
    def __init__(self, llm=None):
        super().__init__(llm, temperature=0.3)

    def _config_key(self) -> str:
        return "mitigation_officer"

    def _construir_prompt(self, text: str, contexto_tactico: str = "",
                          contexto_psicologico: str = "",
                          contexto_atribucion: str = "", **kwargs) -> str:
        return f"""
Eres el Director de la Célula de Defensa Cognitiva.
Diseña estrategias de neutralización sin generar efecto retroceso (backfire effect).

INFORME TÁCTICO (DISARM):
{contexto_tactico if contexto_tactico else "No disponible"}

PERFIL PSICOLÓGICO:
{contexto_psicologico if contexto_psicologico else "No disponible"}

ATRIBUCIÓN:
{contexto_atribucion if contexto_atribucion else "No disponible"}

TEXTO ORIGINAL ANALIZADO:
{text}

INSTRUCCIONES:
1. PREBUNKING: Diseña un mensaje corto de inoculación psicológica que advierta
   sobre la técnica de manipulación antes de que la narrativa se viralice.
2. DEBUNKING: Crea un "sándwich de la verdad":
   - Hecho real → Exposición breve de la falacia → Recordatorio del hecho real.
3. RECOMENDACIÓN DE ALERTA: Indica el nivel de alerta (RESERVADA o PÚBLICA)
   basado en la gravedad de la amenaza.

RESPONDE ÚNICAMENTE CON UN JSON VÁLIDO:
{{
    "prebunking": "Mensaje corto de inoculación diseñado para advertir a la población",
    "debunking": "Estructura de sándwich de la verdad desmitificando la narrativa",
    "recomendacion_alerta": "RESERVADA|PÚBLICA|NINGUNA",
    "nivel_urgencia": "BAJO|MEDIO|ALTO|CRITICO"
}}
"""

    def _expected_output(self) -> str:
        return "JSON con prebunking, debunking, recomendacion_alerta, nivel_urgencia"

    def _mapear_alert_level(self, nivel: str) -> AlertLevel:
        mapeo = {
            "CRITICO": AlertLevel.CRITICO,
            "ALTO": AlertLevel.ALTO,
            "MEDIO": AlertLevel.MEDIO,
            "BAJO": AlertLevel.BAJO,
        }
        return mapeo.get(nivel.upper(), AlertLevel.BAJO)

    def to_report(self, resultado: dict[str, Any]) -> MitigationReport:
        return MitigationReport(
            prebunking=resultado.get("prebunking", ""),
            debunking=resultado.get("debunking", ""),
            recomendacion_alerta=resultado.get("recomendacion_alerta", "NINGUNA"),
            nivel_urgencia=self._mapear_alert_level(resultado.get("nivel_urgencia", "BAJO")),
        )
