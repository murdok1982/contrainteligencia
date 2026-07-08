import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional

from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from src.core.models import ClaimVerificado, Document, FactCheckResult
from src.rag.vector_store import VectorStore

MAX_CLAIMS = 10
MARCADORES_CLAIM = [
    "es", "fue", "son", "está", "están",
    "afirmó", "dijo", "declaró", "aseguró",
    "según", "de acuerdo con",
    "является", "был", "были", "находится",
    "утверждал", "сказал", "заявил", "по словам",
    "是", "的", "了", "在", "有",
    "说", "表示", "声称", "指出",
    "كان", "قال", "أكد", "ذكر",
    "هو", "هي", "ليس",
]


class FactChecker:
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
        logger.info("FactChecker inicializado")

    def verify(self, text: str) -> dict[str, Any]:
        logger.debug("Verificando claims en el texto")
        claims = self._extraer_claims(text)
        resultados = []

        for claim in claims:
            verificacion = self._verificar_claim(claim)
            resultados.append(verificacion)

        indice_confianza = (
            sum(v.confianza for v in resultados) / len(resultados)
            if resultados else 0.0
        )

        result = FactCheckResult(
            texto_original=text,
            claims_verificados=resultados,
            indice_confianza_global=round(indice_confianza, 4),
        )
        return result.model_dump()

    def _extraer_claims(self, text: str) -> list[str]:
        oraciones = text.replace("!", ".").replace("?", ".").split(".")
        claims = []
        for oracion in oraciones:
            oracion = oracion.strip()
            if len(oracion) > 30 and any(c in oracion.lower() for c in MARCADORES_CLAIM):
                claims.append(oracion)
        return claims[:MAX_CLAIMS]

    def _verificar_claim(self, claim: str) -> ClaimVerificado:
        resultados_busqueda = self.vector_store.search(claim, top_k=3, threshold=0.6)

        fuentes = [r.documento.metadata.get("fuente", "desconocida")
                   for r in resultados_busqueda]
        contradicciones = []
        confianza = 0.0
        es_verdadero = None

        if resultados_busqueda:
            mejor_resultado = resultados_busqueda[0]
            confianza = mejor_resultado.score
            es_verdadero = confianza >= 0.75

            if confianza < 0.5:
                for r in resultados_busqueda:
                    if r.documento.content:
                        contradicciones.append(
                            f"Fuente {r.documento.metadata.get('fuente', 'desconocida')}: "
                            f"{r.documento.content[:200]}..."
                        )
        else:
            confianza = 0.0
            es_verdadero = None

        return ClaimVerificado(
            claim=claim,
            verosimilitud=round(confianza, 4),
            es_verdadero=es_verdadero,
            fuentes_confirmadas=fuentes,
            contradicciones=contradicciones[:3],
            confianza=round(confianza, 4),
        )

    def load_verified_sources(self, directory: str):
        ruta = Path(directory)
        if not ruta.exists():
            logger.warning(f"Directorio {directory} no encontrado")
            return

        documentos = []
        for archivo in ruta.glob("*.txt"):
            with open(archivo, encoding="utf-8") as f:
                contenido = f.read()
            doc_id = f"verified_{archivo.stem}_{hashlib.md5(contenido.encode()).hexdigest()[:8]}"
            documentos.append(Document(
                id=doc_id,
                content=contenido,
                metadata={"fuente": archivo.stem, "tipo": "verified"},
            ))
            logger.debug(f"Cargado fuente verificada: {archivo.name}")

        for archivo in ruta.glob("*.json"):
            with open(archivo, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                for item in data:
                    contenido = item.get("texto", item.get("content", json.dumps(item)))
                    doc_id = f"verified_{archivo.stem}_{hashlib.md5(contenido.encode()).hexdigest()[:8]}"
                    documentos.append(Document(
                        id=doc_id,
                        content=contenido[:5000],
                        metadata={"fuente": archivo.stem, "tipo": "verified"},
                    ))
            elif isinstance(data, dict):
                contenido = json.dumps(data, ensure_ascii=False)
                doc_id = f"verified_{archivo.stem}_{hashlib.md5(contenido.encode()).hexdigest()[:8]}"
                documentos.append(Document(
                    id=doc_id,
                    content=contenido[:5000],
                    metadata={"fuente": archivo.stem, "tipo": "verified"},
                ))

        if documentos:
            self.vector_store.add_documents(documentos)
            logger.info(f"Cargados {len(documentos)} documentos verificados desde {directory}")



