import json
from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger

from src.agents.tactical_analyst import TacticalAnalystAgent
from src.agents.psychological_profiler import PsychologicalProfilerAgent
from src.agents.attribution_analyst import AttributionAnalystAgent
from src.agents.mitigation_officer import MitigationOfficerAgent
from src.analysis.sentiment import SentimentAnalyzer
from src.analysis.threat_scoring import ThreatScorer
from src.context.bot_detector import BotDetector
from src.context.network_graph import NetworkGraphAnalyzer
from src.core.models import (
    AlertLevel,
    AnalysisResult,
    AttributionReport,
    MitigationReport,
    NormalizedMessage,
    PsychologicalReport,
    TacticalReport,
)
from src.output.alerts import AlertManager, AlertChannel, console_handler
from src.output.counter_narrative import CounterNarrativeEngine
from src.output.reports import ReportGenerator
from src.output.risk_index import RiskIndexCalculator
from src.rag.fact_checker import FactChecker
from src.rag.vector_store import VectorStore


class CounterIntelligenceOrchestrator:
    MAX_HISTORY = 1000

    def __init__(self):
        logger.info("Inicializando Orquestador de Contrainteligencia")

        try:
            self.tactical_agent = TacticalAnalystAgent()
            self.psychological_agent = PsychologicalProfilerAgent()
            self.attribution_agent = AttributionAnalystAgent()
            self.mitigation_agent = MitigationOfficerAgent()

            self.sentiment_analyzer = SentimentAnalyzer()
            self.threat_scorer = ThreatScorer()
            self.report_generator = ReportGenerator()
            self.counter_narrative = CounterNarrativeEngine()
            self.graph_analyzer = NetworkGraphAnalyzer()
            self.bot_detector = BotDetector()

            self.vector_store = VectorStore()
            self.fact_checker = FactChecker(self.vector_store)

            self.alert_manager = AlertManager()
            self.alert_manager.register_handler(AlertChannel.CONSOLA, console_handler)

            self._analysis_history: list[AnalysisResult] = []
        except Exception as e:
            logger.error(f"Error inicializando orquestador: {e}")
            raise

        logger.info("Orquestador inicializado correctamente")

    def analyze_text(self, text: str, source: str = "manual") -> AnalysisResult:
        logger.info(f"Iniciando pipeline completo de análisis para texto ({len(text)} chars)")
        timestamp = datetime.now(timezone.utc)

        logger.info("FASE 1/5 — Análisis Táctico DISARM")
        tactical_raw = self.tactical_agent.analyze(text)
        tactical_report = self.tactical_agent.to_report(tactical_raw)

        logger.info("FASE 2/5 — Perfilado Psicológico")
        psycho_raw = self.psychological_agent.analyze(
            text,
            contexto_tactico=json.dumps(tactical_raw, ensure_ascii=False),
        )
        psycho_report = self.psychological_agent.to_report(psycho_raw)

        logger.info("FASE 3/5 — Atribución de Actor")
        attrib_raw = self.attribution_agent.analyze(
            text,
            contexto_tactico=json.dumps(tactical_raw, ensure_ascii=False),
            contexto_psicologico=json.dumps(psycho_raw, ensure_ascii=False),
        )
        attrib_report = self.attribution_agent.to_report(attrib_raw)

        logger.info("FASE 4/5 — Mitigación y Contranarrativa")
        mitig_raw = self.mitigation_agent.analyze(
            text,
            contexto_tactico=json.dumps(tactical_raw, ensure_ascii=False),
            contexto_psicologico=json.dumps(psycho_raw, ensure_ascii=False),
            contexto_atribucion=json.dumps(attrib_raw, ensure_ascii=False),
        )
        mitig_report = self.mitigation_agent.to_report(mitig_raw)

        logger.info("FASE 5/5 — Scoring y Alertas")
        resultado = AnalysisResult(
            texto_original=text,
            tactical=tactical_report,
            psychological=psycho_report,
            attribution=attrib_report,
            mitigation=mitig_report,
            timestamp=timestamp,
        )

        threat_score = self.threat_scorer.score(resultado)
        resultado.risk_index = threat_score.get("risk_index", {}).get("indice_global")

        alert = self.alert_manager.from_threat_score(threat_score)
        if alert:
            self.alert_manager.emit(alert)

        self._analysis_history.append(resultado)
        if len(self._analysis_history) > self.MAX_HISTORY:
            self._analysis_history = self._analysis_history[-self.MAX_HISTORY:]
        logger.success(f"Pipeline completado — nivel_riesgo={threat_score.get('risk_index', {}).get('nivel', 'N/A')}")
        return resultado

    def analyze_text_sequential(self, text: str) -> AnalysisResult:
        logger.info("Iniciando pipeline secuencial con CrewAI")
        from crewai import Crew, Process

        tactical_task = self.tactical_agent.create_task(text)
        psycho_task = self.psychological_agent.create_task(text, context=[tactical_task])
        attrib_task = self.attribution_agent.create_task(text, context=[tactical_task, psycho_task])
        mitig_task = self.mitigation_agent.create_task(
            text, context=[tactical_task, psycho_task, attrib_task]
        )

        celula = Crew(
            agents=[
                self.tactical_agent.agent,
                self.psychological_agent.agent,
                self.attribution_agent.agent,
                self.mitigation_agent.agent,
            ],
            tasks=[tactical_task, psycho_task, attrib_task, mitig_task],
            process=Process.sequential,
            verbose=True,
        )

        resultado_raw = celula.kickoff()
        logger.success("Pipeline CrewAI completado")

        outputs = resultado_raw.tasks_output if hasattr(resultado_raw, "tasks_output") else []
        tactical_dict = self._extract_json(outputs[0].raw if len(outputs) > 0 else "")
        psycho_dict = self._extract_json(outputs[1].raw if len(outputs) > 1 else "")
        attrib_dict = self._extract_json(outputs[2].raw if len(outputs) > 2 else "")
        mitig_dict = self._extract_json(outputs[3].raw if len(outputs) > 3 else "")

        return AnalysisResult(
            texto_original=text,
            tactical=self.tactical_agent.to_report(tactical_dict),
            psychological=self.psychological_agent.to_report(psycho_dict),
            attribution=self.attribution_agent.to_report(attrib_dict),
            mitigation=self.mitigation_agent.to_report(mitig_dict),
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def _extract_json(raw: str) -> dict[str, Any]:
        if not raw:
            return {}
        raw = raw.strip()
        if raw.startswith("```"):
            lineas = raw.splitlines()
            raw = "\n".join(lineas[1:-1])
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            logger.warning("No se pudo parsear JSON de respuesta CrewAI")
            return {}

    def analyze_messages(self, messages: list[NormalizedMessage]) -> list[AnalysisResult]:
        resultados = []
        for msg in messages:
            try:
                resultado = self.analyze_text(msg.text, msg.source)
                resultados.append(resultado)
            except Exception as e:
                logger.error(f"Error analizando mensaje de {msg.source}: {e}")
        return resultados

    def get_report_summary(self, resultado: AnalysisResult) -> dict[str, Any]:
        threat_score = self.threat_scorer.score(resultado)
        return self.report_generator.generate_summary(resultado, threat_score)

    def get_markdown_report(self, resultado: AnalysisResult) -> str:
        threat_score = self.threat_scorer.score(resultado)
        return self.report_generator.generate_markdown_report(resultado, threat_score)

    def get_history(self, limit: int = 10) -> list[AnalysisResult]:
        return self._analysis_history[-limit:]

    def get_stats(self) -> dict[str, Any]:
        total = len(self._analysis_history)
        if total == 0:
            return {"total_analisis": 0}

        ataques = sum(1 for r in self._analysis_history if r.tactical.ataque_detectado)
        criticos = sum(
            1 for r in self._analysis_history
            if r.mitigation.nivel_urgencia == AlertLevel.CRITICO
        )

        return {
            "total_analisis": total,
            "ataques_detectados": ataques,
            "alertas_criticas": criticos,
            "tasa_ataque": round(ataques / total * 100, 1) if total else 0,
        }
