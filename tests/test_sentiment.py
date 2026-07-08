import pytest


class TestSentimentAnalyzer:
    @pytest.fixture
    def analyzer(self):
        from src.analysis.sentiment import SentimentAnalyzer
        return SentimentAnalyzer()

    def test_positive_sentiment_spanish(self, analyzer):
        result = analyzer.analyze("Esto es maravilloso, excelente noticia")
        assert result["polaridad_global"] > 0

    def test_negative_sentiment_spanish(self, analyzer):
        result = analyzer.analyze("Esto es terrible y lamentable lo que está pasando")
        assert result["polaridad_global"] < 0

    def test_neutral_sentiment(self, analyzer):
        result = analyzer.analyze("El informe indica que las temperaturas aumentarán mañana")
        assert abs(result["polaridad_global"]) < 0.5

    def test_polarization_detected(self, analyzer):
        result = analyzer.analyze_polarization(
            "Nosotros defendemos la patria, ellos quieren destruirla"
        )
        assert result["lenguaje_nosotros_vs_ellos"] is True
        assert result["indice_polarizacion"] > 0

    def test_no_polarization(self, analyzer):
        result = analyzer.analyze_polarization(
            "El pronóstico indica lluvias para mañana"
        )
        assert result["indice_polarizacion"] == 0.0

    def test_dehumanization(self, analyzer):
        result = analyzer.analyze_polarization(
            "Estas ratas y parásitos nos están destruyendo"
        )
        assert result["deshumanizacion"] is True

    def test_emotion_detection_ira(self, analyzer):
        result = analyzer.analyze("Siento una rabia y odio furioso")
        emociones = result["emociones_detectadas"]
        nombres = [e["emocion"] for e in emociones]
        assert "ira" in nombres

    def test_emotion_detection_miedo(self, analyzer):
        result = analyzer.analyze("Tengo miedo del peligro y la amenaza")
        emociones = result["emociones_detectadas"]
        nombres = [e["emocion"] for e in emociones]
        assert "miedo" in nombres

    def test_emotion_detection_alegria(self, analyzer):
        result = analyzer.analyze("Estoy feliz y alegre, es maravilloso")
        emociones = result["emociones_detectadas"]
        nombres = [e["emocion"] for e in emociones]
        assert "alegria" in nombres

    def test_sentiment_oracion_analysis(self, analyzer):
        result = analyzer.analyze("Buen día. Esto es terrible.")
        assert len(result["analisis_por_oracion"]) >= 2
        oraciones = [s["oracion"] for s in result["analisis_por_oracion"]]
        assert any("Buen" in o for o in oraciones)
        assert any("terrible" in o for o in oraciones)
