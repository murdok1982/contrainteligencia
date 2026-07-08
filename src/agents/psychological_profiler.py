from typing import Any

from src.agents.base import BaseAgent
from src.core.models import PsychologicalReport


class PsychologicalProfilerAgent(BaseAgent):
    SESGOS_OBJETIVO = [
        "Sesgo de confirmación", "Efecto de arrastre",
        "Sesgo de negatividad", "Sesgo de autoridad",
        "Heurístico de disponibilidad", "Sesgo de grupo",
        "Falsa polarización", "Sesgo de retrospectiva",
    ]
    EMOCIONES_OBJETIVO = [
        "Miedo", "Ira", "Resentimiento", "Culpa",
        "Orgullo nacionalista", "Esperanza", "Desesperanza",
        "Indignación", "Superioridad moral",
    ]

    def __init__(self, llm=None):
        super().__init__(llm, temperature=0.1)

    def _config_key(self) -> str:
        return "psychological_profiler"

    def _construir_prompt(self, text: str, contexto_tactico: str = "", **kwargs) -> str:
        sesgos_str = "\n".join(f"  - {s}" for s in self.SESGOS_OBJETIVO)
        emociones_str = "\n".join(f"  - {e}" for e in self.EMOCIONES_OBJETIVO)

        return f"""
Analiza el siguiente texto desde una perspectiva de guerra cognitiva y psicología operativa (PSYOP).

{'CONTEXTO TÁCTICO (análisis previo):' + contexto_tactico if contexto_tactico else ''}

TEXTO A ANALIZAR:
{text}

SESGOS COGNITIVOS A DETECTAR:
{sesgos_str}

DISPARADORES EMOCIONALES A IDENTIFICAR:
{emociones_str}

INSTRUCCIONES:
1. Identifica qué sesgos cognitivos explota el texto.
2. Determina los disparadores emocionales que busca activar.
3. Especifica el target demográfico al que va dirigido (militares, jóvenes, votantes, funcionarios, etc.).
4. Identifica vulnerabilidades psicológicas explotadas.

RESPONDE ÚNICAMENTE CON UN JSON VÁLIDO:
{{
    "sesgos_cognitivos": ["nombre del sesgo", ...],
    "disparadores_emocionales": [
        {{"emocion": "Miedo", "intensidad": 0.0-1.0, "evidencia": "..."}}
    ],
    "target_demografico": "descripción del grupo objetivo",
    "vulnerabilidades_explotadas": ["vulnerabilidad", ...]
}}
"""

    def _expected_output(self) -> str:
        return "JSON con sesgos cognitivos, disparadores emocionales, target demográfico y vulnerabilidades"

    def to_report(self, resultado: dict[str, Any]) -> PsychologicalReport:
        return PsychologicalReport(
            sesgos_cognitivos=resultado.get("sesgos_cognitivos", []),
            disparadores_emocionales=resultado.get("disparadores_emocionales", []),
            target_demografico=resultado.get("target_demografico", ""),
            vulnerabilidades_explotadas=resultado.get("vulnerabilidades_explotadas", []),
        )
