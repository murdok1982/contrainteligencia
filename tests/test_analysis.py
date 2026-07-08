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


class TestSentimentAnalyzer:
    @pytest.fixture
    def analyzer(self):
        from src.analysis.sentiment import SentimentAnalyzer
        return SentimentAnalyzer()

    def test_positive_sentiment(self, analyzer):
        result = analyzer.analyze("Esto es excelente y maravilloso")
        assert result["polaridad_global"] > 0

    def test_negative_sentiment(self, analyzer):
        result = analyzer.analyze("Esto es terrible y lamentable")
        assert result["polaridad_global"] < 0

    def test_neutral_sentiment(self, analyzer):
        result = analyzer.analyze("El clima está nublado hoy")
        assert abs(result["polaridad_global"]) < 0.5

    def test_polarization_detected(self, analyzer):
        result = analyzer.analyze_polarization(
            "Nosotros defendemos la patria, ellos quieren destruirla"
        )
        assert result["lenguaje_nosotros_vs_ellos"] is True
        assert result["indice_polarizacion"] > 0

    def test_no_polarization(self, analyzer):
        result = analyzer.analyze_polarization(
            "El informe indica que las temperaturas aumentarán mañana"
        )
        assert result["indice_polarizacion"] == 0.0

    def test_dehumanization(self, analyzer):
        result = analyzer.analyze_polarization(
            "Estas ratas y parásitos nos están destruyendo"
        )
        assert result["deshumanizacion"] is True

    def test_emotion_detection(self, analyzer):
        result = analyzer.analyze("Tengo miedo del peligro que se avecina")
        emociones = result["emociones_detectadas"]
        nombres = [e["emocion"] for e in emociones]
        assert "miedo" in nombres


class TestRiskIndexCalculator:
    @pytest.fixture
    def calculator(self):
        from src.output.risk_index import RiskIndexCalculator
        return RiskIndexCalculator()

    def test_low_risk(self, calculator):
        result = calculator.calculate({
            "severidad_disarm": 0.1,
            "numero_tecnicas": 0.0,
            "polarizacion": 0.0,
            "confianza_atribucion": 0.0,
            "nivel_coordinacion": 0.0,
        })
        assert result.nivel.value == "BAJO"
        assert 0 <= result.indice_global <= 10

    def test_high_risk(self, calculator):
        result = calculator.calculate({
            "severidad_disarm": 1.0,
            "numero_tecnicas": 1.0,
            "polarizacion": 1.0,
            "confianza_atribucion": 1.0,
            "nivel_coordinacion": 1.0,
        })
        assert result.indice_global > 50

    def test_risk_factor_contributions(self, calculator):
        result = calculator.calculate({
            "severidad_disarm": 1.0,
            "numero_tecnicas": 0.0,
            "polarizacion": 0.0,
            "confianza_atribucion": 0.0,
            "nivel_coordinacion": 0.0,
        })
        assert len(result.factores) == 5
        severidad = [f for f in result.factores if f.nombre == "severidad_disarm"][0]
        assert severidad.contribucion == 30.0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
