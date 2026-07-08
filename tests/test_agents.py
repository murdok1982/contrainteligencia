import pytest
from datetime import datetime, timezone

from src.core.models import (
    AlertLevel,
    AnalysisResult,
    AttributionReport,
    MitigationReport,
    PsychologicalReport,
    TacticalReport,
    TecnicaDisarm,
)


class TestTacticalReportModels:
    def test_alert_level_order(self):
        assert AlertLevel.BAJO.value == "BAJO"
        assert AlertLevel.MEDIO.value == "MEDIO"
        assert AlertLevel.ALTO.value == "ALTO"
        assert AlertLevel.CRITICO.value == "CRITICO"

    def test_to_report_structure(self):
        resultado = {
            "ataque_detectado": True,
            "tecnicas_disarm": [
                {"id": "T1503", "nombre": "Test", "confianza": 0.9, "evidencia": "evidencia"}
            ],
            "evidencia_textual": ["evidencia"],
            "nivel_sofisticacion": "ALTO",
        }
        report = TacticalReport(
            ataque_detectado=resultado["ataque_detectado"],
            tecnicas_disarm=resultado["tecnicas_disarm"],
            evidencia_textual=resultado["evidencia_textual"],
            nivel_sofisticacion=resultado["nivel_sofisticacion"],
            alert_level=AlertLevel.ALTO,
        )
        assert report.ataque_detectado is True
        assert report.nivel_sofisticacion == "ALTO"
        assert report.alert_level == AlertLevel.ALTO
        assert len(report.tecnicas_disarm) == 1


class TestAgentReportDefaults:
    def test_psychological_report_defaults(self):
        report = PsychologicalReport()
        assert report.sesgos_cognitivos == []
        assert report.disparadores_emocionales == []
        assert report.target_demografico == ""

    def test_attribution_report_defaults(self):
        report = AttributionReport()
        assert report.probabilidad_origen == {}
        assert report.actor_sospechoso == ""
        assert report.indice_confianza == 0.0

    def test_mitigation_report_defaults(self):
        report = MitigationReport()
        assert report.prebunking == ""
        assert report.debunking == ""
        assert report.recomendacion_alerta == ""
        assert report.nivel_urgencia == AlertLevel.BAJO


class TestAnalysisResult:
    def test_full_pipeline_result(self):
        result = AnalysisResult(
            texto_original="texto de prueba",
            tactical=TacticalReport(ataque_detectado=True, nivel_sofisticacion="ALTO"),
            psychological=PsychologicalReport(
                sesgos_cognitivos=["Sesgo de confirmación"],
                target_demografico="jóvenes",
            ),
            attribution=AttributionReport(
                actor_sospechoso="Rusia",
                probabilidad_origen={"Rusia": 75.0},
            ),
            mitigation=MitigationReport(
                prebunking="Alerta preventiva",
                nivel_urgencia=AlertLevel.ALTO,
            ),
            risk_index=72.5,
            timestamp=datetime.now(timezone.utc),
        )
        assert result.tactical.ataque_detectado is True
        assert "jóvenes" in result.psychological.target_demografico
        assert result.attribution.actor_sospechoso == "Rusia"
        assert result.risk_index == 72.5


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
