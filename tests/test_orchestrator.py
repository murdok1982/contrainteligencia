import json

import pytest

from src.core.models import (
    AlertLevel,
    AnalysisResult,
    AttributionReport,
    MitigationReport,
    PsychologicalReport,
    TacticalReport,
    TecnicaDisarm,
)


def test_tactical_report_defaults():
    report = TacticalReport()
    assert report.ataque_detectado is False
    assert report.tecnicas_disarm == []
    assert report.evidencia_textual == []
    assert report.nivel_sofisticacion == "BAJO"
    assert report.alert_level == AlertLevel.BAJO


def test_tactical_report_with_tecnicas():
    report = TacticalReport(
        ataque_detectado=True,
        tecnicas_disarm=[
            TecnicaDisarm(id="T1503", nombre="Amplificación de grietas",
                          confianza=0.9, evidencia="texto manipulado"),
        ],
        evidencia_textual=["texto manipulado"],
        nivel_sofisticacion="ALTO",
        alert_level=AlertLevel.ALTO,
    )
    assert report.ataque_detectado is True
    assert len(report.tecnicas_disarm) == 1
    assert report.tecnicas_disarm[0].id == "T1503"
    assert report.alert_level == AlertLevel.ALTO


def test_psychological_report():
    report = PsychologicalReport(
        sesgos_cognitivos=["Sesgo de confirmación", "Efecto de arrastre"],
        disparadores_emocionales=[{"emocion": "Miedo", "intensidad": 0.8}],
        target_demografico="votantes indecisos",
        vulnerabilidades_explotadas=["polarización política"],
    )
    assert len(report.sesgos_cognitivos) == 2
    assert "Miedo" in [e["emocion"] for e in report.disparadores_emocionales]


def test_attribution_report():
    report = AttributionReport(
        probabilidad_origen={"Rusia": 85.0, "China": 10.0, "Irán": 5.0},
        actor_sospechoso="Rusia",
        firma_narrativa="Anti-OTAN",
        indice_confianza=0.85,
    )
    assert report.actor_sospechoso == "Rusia"
    assert report.probabilidad_origen["Rusia"] == 85.0
    assert report.indice_confianza == 0.85


def test_mitigation_report():
    report = MitigationReport(
        prebunking="Advertencia: están intentando dividirnos",
        debunking="Los datos reales muestran lo contrario",
        recomendacion_alerta="PÚBLICA",
        nivel_urgencia=AlertLevel.ALTO,
    )
    assert "dividirnos" in report.prebunking
    assert report.recomendacion_alerta == "PÚBLICA"
    assert report.nivel_urgencia == AlertLevel.ALTO


def test_analysis_result_complete():
    resultado = AnalysisResult(
        texto_original="Texto de prueba para análisis",
        tactical=TacticalReport(ataque_detectado=True),
        psychological=PsychologicalReport(
            sesgos_cognitivos=["Sesgo de negatividad"],
        ),
        attribution=AttributionReport(
            actor_sospechoso="Rusia",
            probabilidad_origen={"Rusia": 90.0},
        ),
        mitigation=MitigationReport(
            prebunking="Inoculación psicológica",
            nivel_urgencia=AlertLevel.CRITICO,
        ),
        risk_index=85.5,
    )
    assert resultado.tactical.ataque_detectado is True
    assert "Rusia" in resultado.attribution.probabilidad_origen
    assert resultado.risk_index == 85.5
    assert resultado.mitigation.nivel_urgencia == AlertLevel.CRITICO


def test_alert_level_values():
    assert AlertLevel.BAJO.value == "BAJO"
    assert AlertLevel.MEDIO.value == "MEDIO"
    assert AlertLevel.ALTO.value == "ALTO"
    assert AlertLevel.CRITICO.value == "CRITICO"


class TestThreatScorer:
    def test_risk_level_mapping(self):
        from src.output.risk_index import clasificar_nivel
        assert clasificar_nivel(0).value == "BAJO"
        assert clasificar_nivel(30).value == "MEDIO"
        assert clasificar_nivel(60).value == "ALTO"
        assert clasificar_nivel(85).value == "CRITICO"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
