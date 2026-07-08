from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class NormalizedMessage(BaseModel):
    source: str
    text: str
    timestamp: datetime
    author: Optional[str] = None
    url: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    language: Optional[str] = None
    content_hash: Optional[str] = None


class IngestSourceConfig(BaseModel):
    enabled: bool = True
    rate_limit: int = 10
    timeout: int = 30
    extra: dict[str, Any] = Field(default_factory=dict)


class IngestReport(BaseModel):
    source: str
    total_collected: int
    total_valid: int
    total_duplicates: int
    errors: list[str] = Field(default_factory=list)
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None


class TecnicaDetectada(BaseModel):
    codigo: str
    nombre: str
    tactica: str
    confianza: float
    evidencia: list[str] = Field(default_factory=list)


class PropagandaResult(BaseModel):
    texto_original: str
    tecnicas_detectadas: list[TecnicaDetectada] = Field(default_factory=list)
    confianza_general: float = 0.0
    es_propaganda: bool = False


class EmocionDetectada(BaseModel):
    emocion: str
    puntaje: float
    intensidad: float


class SentimientoOracion(BaseModel):
    oracion: str
    polaridad: float
    subjetividad: float


class SentimentResult(BaseModel):
    texto_original: str
    polaridad_global: float = 0.0
    subjetividad_global: float = 0.0
    emociones_detectadas: list[EmocionDetectada] = Field(default_factory=list)
    analisis_por_oracion: list[SentimientoOracion] = Field(default_factory=list)
    intensidad_emocional: float = 0.0


class GrupoIdentificado(BaseModel):
    nombre: str
    tipo: str
    frecuencia: int
    contexto: list[str] = Field(default_factory=list)


class PolarizationResult(BaseModel):
    texto_original: str
    indice_polarizacion: float = 0.0
    lenguaje_nosotros_vs_ellos: bool = False
    deshumanizacion: bool = False
    grupos_objetivo: list[GrupoIdentificado] = Field(default_factory=list)
    grupos_atacados: list[GrupoIdentificado] = Field(default_factory=list)


class ClaimVerificado(BaseModel):
    claim: str
    verosimilitud: float = 0.0
    es_verdadero: Optional[bool] = None
    fuentes_confirmadas: list[str] = Field(default_factory=list)
    contradicciones: list[str] = Field(default_factory=list)
    confianza: float = 0.0


class FactCheckResult(BaseModel):
    texto_original: str
    claims_verificados: list[ClaimVerificado] = Field(default_factory=list)
    indice_confianza_global: float = 0.0


class AccountProfile(BaseModel):
    user_id: str
    username: str
    seguidores: int = 0
    siguiendo: int = 0
    total_posts: int = 0
    frecuencia_posts_avg: float = 0.0
    horarios_actividad: list[int] = Field(default_factory=list)
    contenido_repetitivo_ratio: float = 0.0
    fecha_creacion: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class BotAnalysisResult(BaseModel):
    account_id: str
    es_bot: bool = False
    bot_score: float = 0.0
    senales_detectadas: list[str] = Field(default_factory=list)
    confianza: float = 0.0


class NetworkMetricsResult(BaseModel):
    velocidad_propagacion: float = 0.0
    alcance_estimado: int = 0
    picos_viralidad: list[dict[str, Any]] = Field(default_factory=list)
    indice_coordinacion_inautentica: float = 0.0
    correlacion_temporal: dict[str, float] = Field(default_factory=dict)


class Document(BaseModel):
    id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[list[float]] = None


class SearchResult(BaseModel):
    documento: Document
    score: float = 0.0
    rango: int = 0


class AlertLevel(str, Enum):
    BAJO = "BAJO"
    MEDIO = "MEDIO"
    ALTO = "ALTO"
    CRITICO = "CRITICO"


class TecnicaDisarm(BaseModel):
    id: str
    nombre: str
    confianza: float = 0.0
    evidencia: str = ""


class TacticalReport(BaseModel):
    ataque_detectado: bool = False
    tecnicas_disarm: list[TecnicaDisarm | dict[str, Any]] = Field(default_factory=list)
    evidencia_textual: list[str] = Field(default_factory=list)
    nivel_sofisticacion: str = "BAJO"
    alert_level: AlertLevel = AlertLevel.BAJO


class PsychologicalReport(BaseModel):
    sesgos_cognitivos: list[str] = Field(default_factory=list)
    disparadores_emocionales: list[dict[str, Any]] = Field(default_factory=list)
    target_demografico: str = ""
    vulnerabilidades_explotadas: list[str] = Field(default_factory=list)


class AttributionReport(BaseModel):
    probabilidad_origen: dict[str, float] = Field(default_factory=dict)
    actor_sospechoso: str = ""
    firma_narrativa: str = ""
    indice_confianza: float = 0.0


class MitigationReport(BaseModel):
    prebunking: str = ""
    debunking: str = ""
    recomendacion_alerta: str = ""
    nivel_urgencia: AlertLevel = AlertLevel.BAJO


class AnalysisResult(BaseModel):
    texto_original: str
    tactical: TacticalReport = Field(default_factory=TacticalReport)
    psychological: PsychologicalReport = Field(default_factory=PsychologicalReport)
    attribution: AttributionReport = Field(default_factory=AttributionReport)
    mitigation: MitigationReport = Field(default_factory=MitigationReport)
    risk_index: Optional[float] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
