import os
from pathlib import Path
from typing import Any, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings
from loguru import logger
from sentence_transformers import SentenceTransformer

from src.core.models import Document, SearchResult

THRESHOLD_DEFAULT = 0.75
TOP_K_DEFAULT = 5


class VectorStore:
    def __init__(self, persist_dir: str = "data/embeddings",
                 model_name: str = "intfloat/multilingual-e5-large"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.embedding_model = SentenceTransformer(model_name)
        logger.info(f"Modelo de embeddings cargado: {model_name}")

        self.client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name="verified_sources",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(f"VectorStore inicializado en {self.persist_dir}")

    def add_document(self, doc: Document):
        embedding = doc.embedding or self._generate_embedding(doc.content)
        self.collection.add(
            ids=[doc.id],
            embeddings=[embedding],
            documents=[doc.content],
            metadatas=[doc.metadata],
        )

    def add_documents(self, docs: list[Document]):
        if not docs:
            return
        ids = []
        embeddings = []
        documents = []
        metadatas = []

        for doc in docs:
            ids.append(doc.id)
            embedding = doc.embedding or self._generate_embedding(doc.content)
            embeddings.append(embedding)
            documents.append(doc.content)
            metadatas.append(doc.metadata)

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        logger.info(f"Agregados {len(docs)} documentos a la colección")

    def search(self, query: str, top_k: int = TOP_K_DEFAULT,
               threshold: float = THRESHOLD_DEFAULT) -> list[SearchResult]:
        query_embedding = self._generate_embedding(query)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
        )

        resultados = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                score = results["distances"][0][i] if results["distances"] else 0.0
                score = 1.0 - min(1.0, max(0.0, score))

                if score >= threshold:
                    doc = Document(
                        id=doc_id,
                        content=results["documents"][0][i] if results["documents"] else "",
                        metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                    )
                    resultados.append(SearchResult(
                        documento=doc,
                        score=round(score, 4),
                        rango=i + 1,
                    ))

        resultados.sort(key=lambda x: x.score, reverse=True)
        return resultados

    def _generate_embedding(self, text: str) -> list[float]:
        embedding = self.embedding_model.encode(text, normalize_embeddings=True)
        return embedding.tolist()

    def count(self) -> int:
        return self.collection.count()

    def delete_collection(self):
        self.client.delete_collection("verified_sources")
        self.collection = self.client.create_collection(
            name="verified_sources",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Colección eliminada y recreada")
