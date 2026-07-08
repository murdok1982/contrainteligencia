from enum import Enum
from typing import Any, overload

from loguru import logger
from pydantic import BaseModel, Field

from src.core.models import AnalysisResult


class RiskLevel(str, Enum):
    BAJO = "BAJO"
    MEDIO = "MEDIO"
    ALTO = "ALTO"
    CRITICO = "CRITICO"


class FactorDetail(BaseModel):
    nombre: str
    peso: float
    valor: float
    contribucion: float


class RiskIndex(BaseModel):
    indice_global: float
    nivel: RiskLevel
    factores: list[FactorDetail] = Field(default_factory=list)
    desglose: dict[str, float] = Field(default_factory=dict)


PESOS = {
    "severidad_disarm": 0.30,
    "numero_tecnicas": 0.15,
    "polarizacion": 0.15,
    "atribucion": 0.20,
    "coordinacion": 0.20,
}
UMBRALES = [
    (0, RiskLevel.BAJO),
    (25, RiskLevel.MEDIO),
    (51, RiskLevel.ALTO),
    (76, RiskLevel.CRITICO),
]


def clasificar_nivel(indice: float) -> RiskLevel:
    for umbral, nivel in reversed(UMBRALES):
        if indice >= umbral:
            return nivel
    return RiskLevel.BAJO


class RiskIndexCalculator:

    @overload
    def calculate(self, analysis_result: dict) -> RiskIndex: ...
    @overload
    def calculate(self, analysis_result: AnalysisResult) -> RiskIndex: ...

    def calculate(self, analysis_result: dict | AnalysisResult) -> RiskIndex:
        if isinstance(analysis_result, AnalysisResult):
            raw = {
                "tecnicas_detectadas": [t.model_dump() if hasattr(t, 'model_dump') else t for t in analysis_result.tactical.tecnicas_disarm],
                "severidad_disarm": 0.8 if analysis_result.tactical.nivel_sofisticacion in ("ALTO", "CRITICO") else 0.5,
                "polarizacion": len(analysis_result.psychological.disparadores_emocionales) / 5.0 if analysis_result.psychological.disparadores_emocionales else 0.0,
                "confianza_atribucion": analysis_result.attribution.indice_confianza,
                "nivel_coordinacion": max(analysis_result.attribution.probabilidad_origen.values()) / 100.0 if analysis_result.attribution.probabilidad_origen else 0.0,
            }
        else:
            raw = self._extraer_factores(analysis_result)
        factores = []
        contribucion_total = 0.0
        desglose = {}

        for nombre, peso in PESOS.items():
            valor = min(1.0, max(0.0, raw.get(nombre, 0.0)))
            contribucion = valor * peso * 100
            contribucion_total += contribucion
            factores.append(FactorDetail(
                nombre=nombre,
                peso=peso,
                valor=valor,
                contribucion=round(contribucion, 2),
            ))
            desglose[nombre] = round(contribucion, 2)

        indice_global = min(100, max(0, round(contribucion_total, 2)))
        nivel = clasificar_nivel(indice_global)

        logger.info(f"RiskIndex calculado | índice={indice_global} | nivel={nivel.value}")
        return RiskIndex(
            indice_global=indice_global,
            nivel=nivel,
            factores=factores,
            desglose=desglose,
        )

    def _extraer_factores(self, result: dict) -> dict[str, float]:
        tecnicas = result.get("tecnicas_detectadas", [])
        num_tecnicas_score = min(1.0, len(tecnicas) / 10) if isinstance(tecnicas, list) else 0.0
        severidad_promedio = (
            sum(t.get("severidad", 0.5) for t in tecnicas if isinstance(t, dict)) / len(tecnicas)
            if tecnicas else 0.0
        )
        return {
            "severidad_disarm": result.get("severidad_disarm", severidad_promedio),
            "numero_tecnicas": num_tecnicas_score,
            "polarizacion": result.get("polarizacion", 0.0),
            "atribucion": result.get("confianza_atribucion", 0.0),
            "coordinacion": result.get("nivel_coordinacion", 0.0),
        }
