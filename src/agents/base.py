import json
import re
from abc import ABC, abstractmethod
from typing import Any

import yaml
from crewai import Agent, Task
from langchain_ollama import OllamaLLM
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from src.utils.config import settings, get_config_path


class BaseAgent(ABC):
    def __init__(self, llm: OllamaLLM | None = None, temperature: float = 0.1):
        self.llm = llm or self._crear_llm(temperature)
        self.config = self._cargar_config()
        self.agent = self._crear_agente()
        logger.info(f"{self.__class__.__name__} inicializado")

    def _crear_llm(self, temperature: float) -> OllamaLLM:
        return OllamaLLM(
            base_url=settings.ollama_base_url,
            model=settings.llm_model,
            temperature=temperature,
            num_predict=4096,
        )

    def _cargar_config(self) -> dict[str, Any]:
        ruta = get_config_path("agents.yaml")
        with open(ruta, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config[self._config_key()]

    @abstractmethod
    def _config_key(self) -> str:
        ...

    def _crear_agente(self) -> Agent:
        return Agent(
            role=self.config["role"],
            goal=self.config["goal"],
            backstory=self.config["backstory"],
            llm=self.llm,
            verbose=self.config.get("verbose", True),
            allow_delegation=self.config.get("allow_delegation", False),
        )

    @abstractmethod
    def _construir_prompt(self, text: str, **contexto) -> str:
        ...

    @abstractmethod
    def to_report(self, resultado: dict[str, Any]):
        ...

    def create_task(self, text: str, context: list[Task] | None = None) -> Task:
        descripcion = self._construir_prompt(text)
        return Task(
            description=descripcion,
            agent=self.agent,
            expected_output=self._expected_output(),
            context=context or [],
        )

    @abstractmethod
    def _expected_output(self) -> str:
        ...

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ValueError, ConnectionError)),
        before_sleep=lambda rs: logger.warning(f"Reintentando {self.__class__.__name__} (intento {rs.attempt_number})"),
    )
    def analyze(self, text: str, **contexto) -> dict[str, Any]:
        logger.info(f"Iniciando {self.__class__.__name__}")
        text = self._sanitizar_input(text)
        prompt = self._construir_prompt(text, **contexto)
        respuesta = self.llm.invoke(prompt)
        contenido = respuesta if isinstance(respuesta, str) else respuesta.content
        return self._parsear_resultado(contenido)

    @staticmethod
    def _sanitizar_input(text: str) -> str:
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        text = text.replace('\\"', '"').replace("\\'", "'")
        text = text.replace('\\n', '\n').replace('\\t', '\t')
        text = text.replace('\\\\', '\\')
        return text[:10000]

    def _parsear_resultado(self, contenido: str) -> dict[str, Any]:
        contenido = contenido.strip()
        if contenido.startswith("```"):
            lineas = contenido.splitlines()
            contenido = "\n".join(lineas[1:-1])
        return json.loads(contenido)
