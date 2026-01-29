from __future__ import annotations

from typing import List, Protocol

from ecoloop_orchestra.core.types import Citation


class WebSearchTool(Protocol):
    """
    Interfaz pluggable para búsqueda web (o en otras fuentes externas).

    IMPORTANTE:
    - No se usa obligatoriamente.
    - EvidenceManager puede inyectarla opcionalmente.
    """

    def search(self, query: str) -> List[Citation]:
        """
        Retorna una lista de Citation relevantes para el query.
        """
        ...


class DummyWebSearchTool:
    """
    Implementación dummy para desarrollo:
    - No busca nada
    - Devuelve lista vacía
    """

    def search(self, query: str) -> List[Citation]:
        return []


# TODO (futuro):
# - Implementar proveedor real (SerpAPI/Bing/custom) respetando DATA_SOURCES_POLICY.md
# - Enriquecer Citation: publisher, reliability, excerpt/summary
