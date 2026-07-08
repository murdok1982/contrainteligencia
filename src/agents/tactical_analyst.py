import json
from pathlib import Path
from typing import Any

from loguru import logger

from src.agents.base import BaseAgent
from src.core.models import AlertLevel, TacticalReport
from src.utils.config import get_config_path


class TacticalAnalystAgent(BaseAgent):
    TECNICAS_OBJETIVO = {"T1503", "T1544", "T1521", "T1422", "T1456", "T1475", "T1480", "T1498", "T1410", "T1444"}

    def __init__(self, llm=None):
        self.disarm_data = self._cargar_disarm()
        super().__init__(llm, temperature=0.05)

    def _cargar_disarm(self) -> dict[str, Any]:
        ruta = get_config_path("disarm_framework.json")
        logger.debug(f"Cargando DISARM desde {ruta}")
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    def _config_key(self) -> str:
        return "tactical_analyst"

    def _construir_prompt(self, text: str, **kwargs) -> str:
        tecnicas = {
            tid: info
            for tid, info in self.disarm_data.get("tecnicas", {}).items()
            if tid in self.TECNICAS_OBJETIVO
        }

        tecnicas_str = json.dumps(tecnicas, ensure_ascii=False, indent=2)
        return f"""
Analiza el siguiente texto en busca de técnicas de manipulación del marco DISARM.

TÉCNICAS A DETECTAR:
{tecnicas_str}

TEXTO A ANALIZAR:
{text}

INSTRUCCIONES:
1. Determina si el texto constituye un ataque de desinformación.
2. Identifica cuáles de las técnicas DISARM listadas están presentes.
3. Extrae fragmentos textuales que evidencien cada técnica.
4. Clasifica el nivel de sofisticación (BAJO, MEDIO, ALTO, CRITICO).

RESPONDE ÚNICAMENTE CON UN JSON VÁLIDO CON ESTA ESTRUCTURA:
{{
    "ataque_detectado": true/false,
    "tecnicas_disarm": [
        {{
            "id": "T1503",
            "nombre": "Nombre de la técnica",
            "confianza": 0.0-1.0,
            "evidencia": "Fragmento de texto que evidencia la técnica"
        }}
    ],
    "evidencia_textual": ["lista de fragmentos evidenciados"],
    "nivel_sofisticacion": "BAJO|MEDIO|ALTO|CRITICO"
}}
"""

    def _expected_output(self) -> str:
        return "JSON con ataque_detectado, tecnicas_disarm, evidencia_textual, nivel_sofisticacion"

    def _parsear_resultado(self, contenido: str) -> dict[str, Any]:
        resultado = super()._parsear_resultado(contenido)
        nivel = resultado.get("nivel_sofisticacion", "BAJO")
        resultado["alert_level"] = self._mapear_alert_level(nivel).value
        return resultado

    def _mapear_alert_level(self, nivel: str) -> AlertLevel:
        mapeo = {
            "CRITICO": AlertLevel.CRITICO,
            "ALTO": AlertLevel.ALTO,
            "MEDIO": AlertLevel.MEDIO,
            "BAJO": AlertLevel.BAJO,
        }
        return mapeo.get(nivel.upper(), AlertLevel.BAJO)

    def to_report(self, resultado: dict[str, Any]) -> TacticalReport:
        return TacticalReport(
            ataque_detectado=resultado.get("ataque_detectado", False),
            tecnicas_disarm=resultado.get("tecnicas_disarm", []),
            evidencia_textual=resultado.get("evidencia_textual", []),
            nivel_sofisticacion=resultado.get("nivel_sofisticacion", "BAJO"),
            alert_level=self._mapear_alert_level(resultado.get("nivel_sofisticacion", "BAJO")),
        )
