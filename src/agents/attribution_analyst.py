import json
from typing import Any

from loguru import logger

from src.agents.base import BaseAgent
from src.core.models import AttributionReport
from src.utils.config import get_data_path


class AttributionAnalystAgent(BaseAgent):
    ACTORES_ESTATALES = {
        "Rusia": {
            "alias": ["Storm-1516", "IRA", "Internet Research Agency"],
            "firmas": ["anti-OTAN", "anti-UE", "división social", "whataboutism"],
        },
        "China": {
            "alias": ["Spamouflage", "Dragonbridge"],
            "firmas": ["pro-régimen", "anti-democracia", "estabilidad autoritaria"],
        },
        "Irán": {
            "alias": ["APT42", "Charming Kitten"],
            "firmas": ["anti-Israel", "conflicto religioso", "Medio Oriente"],
        },
    }

    def __init__(self, llm=None):
        self.threat_intel = self._cargar_threat_intel()
        super().__init__(llm, temperature=0.05)

    def _config_key(self) -> str:
        return "attribution_analyst"

    def _cargar_threat_intel(self) -> list[dict[str, Any]]:
        registros = []
        ruta_intel = get_data_path("threat_intel")
        if ruta_intel.exists():
            for archivo in ruta_intel.glob("*.json"):
                try:
                    with open(archivo, encoding="utf-8") as f:
                        data = json.load(f)
                        if isinstance(data, list):
                            registros.extend(data)
                        else:
                            registros.append(data)
                except Exception as e:
                    logger.warning(f"Error cargando {archivo}: {e}")
        return registros

    def _construir_prompt(self, text: str, contexto_tactico: str = "",
                          contexto_psicologico: str = "", **kwargs) -> str:
        actores_str = json.dumps(self.ACTORES_ESTATALES, ensure_ascii=False, indent=2)
        intel_reciente = json.dumps(self.threat_intel[-5:], ensure_ascii=False, indent=2) if self.threat_intel else "No hay datos históricos cargados."

        return f"""
Eres un Analista de Atribución de Inteligencia de Amenazas (Threat Intelligence).
Correlaciona el texto con campañas de desinformación de actores estatales conocidos.

CONTEXTO TÁCTICO (análisis DISARM):
{contexto_tactico if contexto_tactico else "No disponible"}

CONTEXTO PSICOLÓGICO:
{contexto_psicologico if contexto_psicologico else "No disponible"}

ACTORES ESTATALES CONOCIDOS:
{actores_str}

DATOS DE THREAT INTEL RECIENTES:
{intel_reciente}

TEXTO A ANALIZAR:
{text}

INSTRUCCIONES:
1. Evalúa la probabilidad de origen para cada actor estatal (0-100%).
2. Identifica la firma narrativa predominante.
3. Determina el actor más probable.
4. Proporciona un índice de confianza general (0.0-1.0).

RESPONDE ÚNICAMENTE CON UN JSON VÁLIDO:
{{
    "probabilidad_origen": {{
        "Rusia": 0.0-100.0,
        "China": 0.0-100.0,
        "Irán": 0.0-100.0
    }},
    "actor_sospechoso": "Rusia|China|Irán|Desconocido",
    "firma_narrativa": "Breve descripción de la firma narrativa detectada",
    "indice_confianza": 0.0-1.0
}}
"""

    def _expected_output(self) -> str:
        return "JSON con probabilidad_origen, actor_sospechoso, firma_narrativa, indice_confianza"

    def to_report(self, resultado: dict[str, Any]) -> AttributionReport:
        return AttributionReport(
            probabilidad_origen=resultado.get("probabilidad_origen", {}),
            actor_sospechoso=resultado.get("actor_sospechoso", "Desconocido"),
            firma_narrativa=resultado.get("firma_narrativa", ""),
            indice_confianza=resultado.get("indice_confianza", 0.0),
        )
