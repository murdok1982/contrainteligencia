import json
from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger

from src.core.models import AlertLevel, AnalysisResult

VERSION = "1.0.0"


class _MarkdownBuilder:
    def __init__(self):
        self._lines = []

    def encabezado(self, nivel: int, texto: str):
        self._lines.append(f"{'#' * nivel} {texto}")
        return self

    def linea(self, texto: str = ""):
        self._lines.append(texto)
        return self

    def item(self, texto: str):
        self._lines.append(f"- {texto}")
        return self

    def cita(self, texto: str):
        self._lines.append(f"> {texto}")
        return self

    def subitem(self, texto: str):
        self._lines.append(f"  - {texto}")
        return self

    def separador(self):
        self._lines.append("---")
        return self

    def construir(self) -> str:
        return "\n".join(self._lines)


class ReportGenerator:
    def __init__(self):
        logger.info("ReportGenerator inicializado")

    def generate_summary(self, resultado: AnalysisResult, threat_score: dict[str, Any]) -> dict[str, Any]:
        logger.info("Generando resumen ejecutivo")
        tactical = resultado.tactical
        psychological = resultado.psychological
        attribution = resultado.attribution
        mitigation = resultado.mitigation

        resumen = {
            "metadata": {
                "generado": datetime.now(timezone.utc).isoformat(),
                "version": VERSION,
                "tipo": "informe_contrainteligencia",
            },
            "resumen_ejecutivo": {
                "ataque_detectado": tactical.ataque_detectado,
                "nivel_riesgo": threat_score.get("risk_index", {}).get("nivel", "BAJO"),
                "indice_riesgo": threat_score.get("risk_index", {}).get("indice_global", 0),
                "alerta": threat_score.get("alerta", {}),
            },
            "analisis_tactico": {
                "tecnicas_detectadas": len(tactical.tecnicas_disarm),
                "tecnicas": tactical.tecnicas_disarm,
                "nivel_sofisticacion": tactical.nivel_sofisticacion,
                "evidencias": tactical.evidencia_textual,
            },
            "perfil_psicologico": {
                "sesgos_explotados": psychological.sesgos_cognitivos,
                "disparadores_emocionales": psychological.disparadores_emocionales,
                "target_demografico": psychological.target_demografico,
            },
            "atribucion": {
                "actor_sospechoso": attribution.actor_sospechoso,
                "probabilidades": attribution.probabilidad_origen,
                "confianza": attribution.indice_confianza,
                "firma_narrativa": attribution.firma_narrativa,
            },
            "mitigacion": {
                "prebunking": mitigation.prebunking,
                "debunking": mitigation.debunking,
                "recomendacion_alerta": mitigation.recomendacion_alerta,
                "urgencia": mitigation.nivel_urgencia.value,
            },
            "recomendacion_accion": threat_score.get("recomendacion_accion", ""),
        }
        return resumen

    def generate_technical_report(self, resultado: AnalysisResult,
                                  threat_score: dict[str, Any]) -> str:
        resumen = self.generate_summary(resultado, threat_score)
        return json.dumps(resumen, ensure_ascii=False, indent=2)

    def generate_markdown_report(self, resultado: AnalysisResult,
                                  threat_score: dict[str, Any]) -> str:
        resumen = self.generate_summary(resultado, threat_score)
        md = _MarkdownBuilder()

        md.encabezado(1, "INFORME DE CONTRAINTELIGENCIA COGNITIVA").linea()

        meta = resumen.get("metadata", {})
        md.linea(f"**Generado:** {meta.get('generado', '')}")
        md.linea(f"**Versión:** {meta.get('version', '')}")
        md.linea()

        ejecutivo = resumen.get("resumen_ejecutivo", {})
        md.encabezado(2, "RESUMEN EJECUTIVO")
        md.item(f"**Ataque detectado:** {'SÍ' if ejecutivo.get('ataque_detectado') else 'NO'}")
        md.item(f"**Nivel de riesgo:** {ejecutivo.get('nivel_riesgo', 'N/A')}")
        md.item(f"**Índice de riesgo:** {ejecutivo.get('indice_riesgo', 0)}/100")
        md.item(f"**Alerta:** {ejecutivo.get('alerta', {}).get('mensaje', 'N/A')}")
        md.linea()

        tactico = resumen.get("analisis_tactico", {})
        md.encabezado(2, "ANÁLISIS TÁCTICO (DISARM)")
        md.item(f"**Técnicas detectadas:** {tactico.get('tecnicas_detectadas', 0)}")
        md.item(f"**Sofisticación:** {tactico.get('nivel_sofisticacion', 'N/A')}")
        for t in tactico.get("tecnicas", []):
            if isinstance(t, dict):
                md.subitem(f"{t.get('id', '?')}: {t.get('nombre', '?')} "
                           f"(confianza: {t.get('confianza', 0)})")

        psico = resumen.get("perfil_psicologico", {})
        md.encabezado(2, "PERFIL PSICOLÓGICO")
        md.item(f"**Target:** {psico.get('target_demografico', 'N/A')}")
        md.item(f"**Sesgos:** {', '.join(psico.get('sesgos_explotados', []))}")

        atrib = resumen.get("atribucion", {})
        md.encabezado(2, "ATRIBUCIÓN")
        md.item(f"**Actor sospechoso:** {atrib.get('actor_sospechoso', 'Desconocido')}")
        md.item(f"**Confianza:** {atrib.get('confianza', 0)}")
        for actor, prob in atrib.get("probabilidades", {}).items():
            md.subitem(f"{actor}: {prob}%")

        mitig = resumen.get("mitigacion", {})
        md.encabezado(2, "MITIGACIÓN")
        md.encabezado(3, "Prebunking")
        md.cita(mitig.get('prebunking', 'N/A'))
        md.linea()
        md.encabezado(3, "Debunking")
        md.cita(mitig.get('debunking', 'N/A'))
        md.linea()
        md.item(f"**Alerta:** {mitig.get('recomendacion_alerta', 'N/A')}")
        md.item(f"**Urgencia:** {mitig.get('urgencia', 'N/A')}")

        md.separador()
        md.linea(f"**Acción recomendada:** {resumen.get('recomendacion_accion', 'N/A')}")

        return md.construir()

    def generate_alert_text(self, threat_score: dict[str, Any]) -> str:
        alerta = threat_score.get("alerta", {})
        risk = threat_score.get("risk_index", {})

        lines = [
            f"=== {alerta.get('tipo', 'INFORMATIVO')} ===",
            f"Índice de Riesgo: {risk.get('indice_global', 0)}/100",
            f"Nivel: {risk.get('nivel', 'BAJO')}",
            f"Mensaje: {alerta.get('mensaje', 'Sin amenazas')}",
            f"Acción: {alerta.get('accion', 'monitorear')}",
        ]
        return "\n".join(lines)
