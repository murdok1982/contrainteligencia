from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from src.core.auth import (
    TokenPayload,
    authenticate_user,
    create_access_token,
    create_refresh_token,
    get_current_user,
    optional_user,
    verify_token,
)
from src.orchestrator import CounterIntelligenceOrchestrator
from src.utils.config import settings
from src.utils.logging import setup_logging


class AnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=10, max_length=50000)
    source: str = "api"


class BatchAnalyzeRequest(BaseModel):
    texts: list[str] = Field(..., min_items=1, max_items=100)


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    model: str
    total_analyses: int


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


limiter = Limiter(key_func=get_remote_address)
orchestrator: Optional[CounterIntelligenceOrchestrator] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator
    setup_logging()
    logger.info(f"Iniciando {settings.app_name} v{settings.app_version}")
    orchestrator = CounterIntelligenceOrchestrator()
    yield
    logger.info("Apagando servidor")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip() != "*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def seguridad_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'"
    return response


def _verificar_orquestador():
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orquestador no inicializado")
    return orchestrator


def _auth_dep():
    if settings.auth_enabled:
        return Depends(get_current_user)
    return None


def _opt_auth_dep():
    if settings.auth_enabled:
        return Depends(optional_user)
    return None


@app.get("/health", response_model=HealthResponse)
@limiter.limit("60/minute")
async def health(request: Request):
    _verificar_orquestador()
    stats = orchestrator.get_stats()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        model=settings.llm_model,
        total_analyses=stats.get("total_analisis", 0),
    )


@app.post("/auth/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest):
    if not body.username or not body.password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Usuario y contraseña requeridos",
        )
    user = authenticate_user(body.username, body.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas",
        )
    return TokenResponse(
        access_token=create_access_token(user, role="admin"),
        refresh_token=create_refresh_token(user),
    )


@app.post("/analyze")
@limiter.limit("30/minute")
async def analyze(
    request: Request,
    body: AnalyzeRequest,
    user: Optional[TokenPayload] = _opt_auth_dep(),
):
    _verificar_orquestador()
    logger.info(f"Solicitud de análisis recibida ({len(body.text)} chars)")
    resultado = orchestrator.analyze_text(body.text, body.source)
    resumen = orchestrator.get_report_summary(resultado)
    return {
        "status": "completo",
        "id": resultado.timestamp.isoformat(),
        "resumen": resumen,
    }


@app.post("/analyze/batch")
@limiter.limit("10/minute")
async def analyze_batch(
    request: Request,
    body: BatchAnalyzeRequest,
    user: Optional[TokenPayload] = _auth_dep(),
):
    _verificar_orquestador()
    logger.info(f"Solicitud de análisis batch: {len(body.texts)} textos")
    resultados = []
    for text in body.texts:
        try:
            resultado = orchestrator.analyze_text(text)
            resumen = orchestrator.get_report_summary(resultado)
            resultados.append({
                "status": "completo",
                "id": resultado.timestamp.isoformat(),
                "resumen": resumen,
            })
        except Exception as e:
            logger.error(f"Error en análisis batch: {e}")
            resultados.append({
                "status": "error",
                "error": str(e),
            })
    return resultados


@app.get("/report/{analysis_id}")
@limiter.limit("30/minute")
async def get_report(
    request: Request,
    analysis_id: str,
    user: Optional[TokenPayload] = _opt_auth_dep(),
):
    _verificar_orquestador()
    for result in orchestrator.get_history(100):
        if result.timestamp.isoformat() == analysis_id:
            return orchestrator.get_report_summary(result)
    raise HTTPException(status_code=404, detail="Análisis no encontrado")


@app.get("/report/markdown/{analysis_id}")
@limiter.limit("30/minute")
async def get_markdown_report(
    request: Request,
    analysis_id: str,
    user: Optional[TokenPayload] = _opt_auth_dep(),
):
    _verificar_orquestador()
    for result in orchestrator.get_history(100):
        if result.timestamp.isoformat() == analysis_id:
            md = orchestrator.get_markdown_report(result)
            return {"markdown": md}
    raise HTTPException(status_code=404, detail="Análisis no encontrado")


@app.get("/stats")
@limiter.limit("30/minute")
async def stats(
    request: Request,
    user: Optional[TokenPayload] = _auth_dep(),
):
    _verificar_orquestador()
    return orchestrator.get_stats()


@app.get("/history")
@limiter.limit("30/minute")
async def history(
    request: Request,
    limit: int = 10,
    user: Optional[TokenPayload] = _opt_auth_dep(),
):
    _verificar_orquestador()
    resultados = orchestrator.get_history(limit)
    historial = []
    for r in resultados:
        historial.append({
            "timestamp": r.timestamp.isoformat(),
            "ataque_detectado": r.tactical.ataque_detectado,
            "nivel_sofisticacion": r.tactical.nivel_sofisticacion,
            "actor_sospechoso": r.attribution.actor_sospechoso,
            "nivel_urgencia": r.mitigation.nivel_urgencia.value,
            "target_demografico": r.psychological.target_demografico,
        })
    return historial


@app.post("/analyze/fast")
@limiter.limit("60/minute")
async def analyze_fast(
    request: Request,
    body: AnalyzeRequest,
    user: Optional[TokenPayload] = _opt_auth_dep(),
):
    _verificar_orquestador()
    resultado = orchestrator.analyze_text(body.text, body.source)
    return {
        "ataque_detectado": resultado.tactical.ataque_detectado,
        "nivel_sofisticacion": resultado.tactical.nivel_sofisticacion,
        "nivel_urgencia": resultado.mitigation.nivel_urgencia.value,
        "actor_sospechoso": resultado.attribution.actor_sospechoso,
        "prebunking": resultado.mitigation.prebunking,
        "debunking": resultado.mitigation.debunking,
    }


@app.post("/auth/refresh", response_model=TokenResponse)
@limiter.limit("10/minute")
async def refresh(request: Request, body: RefreshRequest):
    payload = verify_token(body.refresh_token)
    if payload.role != "refresh":
        raise HTTPException(status_code=401, detail="Token de refresh inválido")
    return TokenResponse(
        access_token=create_access_token(payload.sub, role="admin"),
        refresh_token=create_refresh_token(payload.sub),
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment == "development",
    )
