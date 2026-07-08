from datetime import datetime, timezone
from typing import Any

import networkx as nx
from loguru import logger

from src.core.models import NetworkMetricsResult, NormalizedMessage


class NetworkGraphAnalyzer:
    def __init__(self):
        self.graph: nx.DiGraph = nx.DiGraph()
        self._reset_metrics()
        logger.info("NetworkGraphAnalyzer inicializado")

    def _reset_metrics(self):
        self._window_messages: list[NormalizedMessage] = []
        self._source_timestamps: dict[str, list[datetime]] = {}
        self._content_clusters: dict[str, list[str]] = {}

    def add_message(self, message: NormalizedMessage):
        self._window_messages.append(message)
        author = message.author or "anonimo"
        source = message.source

        if source not in self._source_timestamps:
            self._source_timestamps[source] = []
        self._source_timestamps[source].append(message.timestamp)

        text_hash = message.content_hash or message.text[:50]
        if text_hash not in self._content_clusters:
            self._content_clusters[text_hash] = []
        self._content_clusters[text_hash].append(author)

        self.graph.add_node(author, source=source, last_seen=message.timestamp)
        for otro_autor in self._content_clusters[text_hash][:-1]:
            if otro_autor != author:
                if self.graph.has_edge(author, otro_autor):
                    self.graph[author][otro_autor]["weight"] += 1
                else:
                    self.graph.add_edge(author, otro_autor, weight=1)

    def analyze(self, messages: list[NormalizedMessage]) -> dict[str, Any]:
        logger.info(f"Analizando grafo de redes con {len(messages)} mensajes")
        self._reset_metrics()

        for msg in messages:
            self.add_message(msg)

        metrics = self._calcular_metricas(messages)
        result = NetworkMetricsResult(**metrics)
        logger.info(f"Análisis de red completado — coordinación={result.indice_coordinacion_inautentica:.2f}")
        return result.model_dump()

    def _calcular_metricas(self, messages: list[NormalizedMessage]) -> dict[str, Any]:
        ahora = datetime.now(timezone.utc)
        ventana_minutos = 15

        recientes = [
            m for m in messages
            if (ahora - m.timestamp).total_seconds() / 60 < ventana_minutos
        ]

        alcance = len(self.graph.nodes)
        velocidad = 0.0
        if self._source_timestamps:
            tiempos = []
            for ts_list in self._source_timestamps.values():
                if len(ts_list) >= 2:
                    diffs = [(ts_list[i] - ts_list[i - 1]).total_seconds()
                             for i in range(1, len(ts_list))]
                    tiempos.extend(diffs)
            if tiempos:
                velocidad = len(tiempos) / (sum(tiempos) / 60) if sum(tiempos) > 0 else 0

        picos = self._detectar_picos_viralidad(recientes)
        indice_coordinacion = self._calcular_coordinacion()

        return {
            "velocidad_propagacion": round(velocidad, 4),
            "alcance_estimado": alcance,
            "picos_viralidad": picos,
            "indice_coordinacion_inautentica": round(indice_coordinacion, 4),
            "correlacion_temporal": {},
        }

    def _detectar_picos_viralidad(self, messages: list[NormalizedMessage]) -> list[dict[str, Any]]:
        if not messages:
            return []

        ventanas: dict[str, int] = {}
        for m in messages:
            clave = m.timestamp.strftime("%Y-%m-%d %H:%M")
            ventanas[clave] = ventanas.get(clave, 0) + 1

        if not ventanas:
            return []

        media = sum(ventanas.values()) / len(ventanas)
        desviacion = (sum((v - media) ** 2 for v in ventanas.values()) / len(ventanas)) ** 0.5
        umbral = media + 2 * desviacion

        picos = []
        for ventana, conteo in sorted(ventanas.items()):
            if conteo > umbral:
                picos.append({
                    "timestamp": ventana,
                    "conteo": conteo,
                    "intensidad": round((conteo - media) / max(1, desviacion), 2),
                })
        return picos

    def _calcular_coordinacion(self) -> float:
        if not self._source_timestamps:
            return 0.0

        total = len(self._source_timestamps)
        if total < 2:
            return 0.0

        sincronizados = 0
        pares = list(self._source_timestamps.items())
        for i in range(len(pares)):
            for j in range(i + 1, len(pares)):
                ts_i = pares[i][1]
                ts_j = pares[j][1]
                if self._tienen_correlacion_temporal(ts_i, ts_j):
                    sincronizados += 1

        total_pares = total * (total - 1) / 2
        return sincronizados / total_pares if total_pares > 0 else 0.0

    def _tienen_correlacion_temporal(self, ts_a: list[datetime],
                                     ts_b: list[datetime]) -> bool:
        for ta in ts_a:
            for tb in ts_b:
                if abs((ta - tb).total_seconds()) < 60:
                    return True
        return False

    def get_graph_stats(self) -> dict[str, Any]:
        return {
            "nodos": self.graph.number_of_nodes(),
            "aristas": self.graph.number_of_edges(),
            "densidad": round(nx.density(self.graph), 4) if self.graph.number_of_nodes() > 0 else 0.0,
        }

    def detect_communities(self) -> list[list[str]]:
        try:
            import community as community_louvain
            if self.graph.number_of_nodes() < 3:
                return []
            graph_undirected = self.graph.to_undirected()
            particion = community_louvain.best_partition(graph_undirected)
            comunidades: dict[int, list[str]] = {}
            for nodo, com_id in particion.items():
                if com_id not in comunidades:
                    comunidades[com_id] = []
                comunidades[com_id].append(nodo)
            return list(comunidades.values())
        except ImportError:
            logger.warning("python-louvain no instalado, omitiendo detección de comunidades")
            return []
        except Exception as e:
            logger.error(f"Error en detección de comunidades: {e}")
            return []
