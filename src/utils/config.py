import os
import sys
from pathlib import Path
from typing import Any
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    app_name: str = "Contrainteligencia Cognitiva"
    app_version: str = "1.0.0"
    environment: str = "development"

    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    llm_model: str = os.getenv("LLM_MODEL", "llama3:70b")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.1"))

    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "data/embeddings")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-large")

    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8000")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    jwt_secret: str = os.getenv("JWT_SECRET", "")
    security_key: str = os.getenv("SECURITY_KEY", "")
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))
    auth_enabled: bool = os.getenv("AUTH_ENABLED", "true").lower() == "true"

    model_config = SettingsConfigDict(env_file=".env", extra="allow")


settings = Settings()


def _validar_config():
    errores = []

    if settings.environment == "production":
        if not settings.jwt_secret or settings.jwt_secret in ("", "__REEMPLAZA_ESTO_CON_UN_SECRETO_SEGURO_DE_64_BYTES__", "cambiar-en-produccion-secret-muy-largo"):
            errores.append("JWT_SECRET no configurado. Genera uno con: python -c \"import secrets; print(secrets.token_hex(64))\"")

        if not settings.auth_enabled:
            errores.append("AUTH_ENABLED debe ser true en producción")

        if "*" in settings.cors_origins:
            errores.append("CORS_ORIGINS no puede ser '*' en producción. Especifica orígenes concretos")

    if errores:
        for e in errores:
            import logging
            logging.error(f"CONFIG: {e}")
        if settings.environment == "production":
            sys.exit(1)


_validar_config()


def get_config_path(*parts: str) -> Path:
    return ROOT_DIR.joinpath("config", *parts)


def get_data_path(*parts: str) -> Path:
    return ROOT_DIR.joinpath("data", *parts)
