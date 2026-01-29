from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


ToolCallable = Callable[[Dict[str, Any]], Any]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    fn: ToolCallable
    description: str = ""
    input_hint: str = ""
    output_hint: str = ""


class ToolRegistry:
    """
    Registry simple: tool_name -> callable(params) -> result

    Reglas:
    - params y result se manejan como dict/objetos simples (MVP)
    - validación fuerte se agregará después (cuando conectemos LLM + schemas)
    """

    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if not spec.name or not isinstance(spec.name, str):
            raise ValueError("ToolSpec.name debe ser string no vacío")
        self._tools[spec.name] = spec

    def has(self, name: str) -> bool:
        return name in self._tools

    def list_tools(self) -> List[str]:
        return sorted(self._tools.keys())

    def call(self, name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        if name not in self._tools:
            raise KeyError(f"Tool no registrada: {name}. Disponibles: {self.list_tools()}")
        return self._tools[name].fn(params or {})

    def __contains__(self, name: str) -> bool:
        return self.has(name)


def default_tool_registry() -> ToolRegistry:
    """
    Registry por defecto para desarrollo local.
    - document_ingest: extrae texto de PDF/DOCX/TXT y genera Citation user_provided
    """
    reg = ToolRegistry()

    from ecoloop_orchestra.tools.document_ingest import document_ingest

    reg.register(
        ToolSpec(
            name="document_ingest",
            fn=document_ingest,
            description="Extrae texto de PDF/DOCX/TXT. Genera Artifact .txt + Citation user_provided.",
            input_hint="{ path: str, project_id?: str, output_dir?: str }",
            output_hint="{ artifact: Artifact, citation: Citation, text_excerpt: str, text_len: int }",
        )
    )

    # Hooks para herramientas futuras (si existen)
    try:
        from ecoloop_orchestra.tools.financial_excel import build_financial_model  # type: ignore

        reg.register(ToolSpec(name="financial_excel", fn=build_financial_model))
    except Exception:
        pass

    try:
        from ecoloop_orchestra.tools.layout_autolisp import build_layout_lsp  # type: ignore

        reg.register(ToolSpec(name="layout_autolisp", fn=build_layout_lsp))
    except Exception:
        pass

    return reg
