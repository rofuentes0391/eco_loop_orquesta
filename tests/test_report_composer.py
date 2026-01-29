from __future__ import annotations

import sys
from pathlib import Path

# Make src/ importable for pytest runs
ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ecoloop_orchestra.core.orchestrator import Orchestrator
from ecoloop_orchestra.core.types import ReportRequest
from ecoloop_orchestra.data.repo_memory import InMemoryRepo
from ecoloop_orchestra.report.composer import compose_report
from ecoloop_orchestra.tools.tool_registry import default_tool_registry


def _make_orchestrator() -> Orchestrator:
    try:
        return Orchestrator(allow_web=False)
    except TypeError:
        return Orchestrator()


def _make_request() -> ReportRequest:
    base = {
        "project_id": "pytest-proj",
        "title": "Informe de prueba (composer)",
        "objective": "Validar que compose_report genera full_markdown consistente.",
        "scope": "Solo prueba unitaria de composición, sin exportar a PDF/DOCX.",
        "desired_formats": ["md"],
        "requested_tags": ["ESTRATEGIA"],
        "constraints": [],
        "inputs": [],
        "language": "es",
        "orchestrator_config": {"max_agents": 2, "force_qa_gate": True},
        "metadata": {"source": "pytest", "user_action": "generar reporte", "parsed_intent": {}},
    }
    try:
        fields = set(ReportRequest.model_fields.keys())
        filtered = {k: v for k, v in base.items() if k in fields}
        return ReportRequest(**filtered)
    except Exception:
        return ReportRequest(**base)


def test_compose_report_returns_full_markdown() -> None:
    repo = InMemoryRepo()
    tools = default_tool_registry()
    orch = _make_orchestrator()
    req = _make_request()

    pkg = orch.run(req, repo=repo, tools=tools)
    out = compose_report(pkg)

    assert isinstance(out, dict)
    assert "full_markdown" in out
    assert isinstance(out["full_markdown"], str)
    assert pkg.title in out["full_markdown"]

    # Debe existir algún bloque de evidencias/confianza (según nuestro template)
    md = out["full_markdown"].lower()
    assert ("evidencias" in md) or ("confianza" in md), "Se esperaba bloque de Evidencias/Confianza en el markdown"


def test_compose_report_includes_section_headings() -> None:
    repo = InMemoryRepo()
    tools = default_tool_registry()
    orch = _make_orchestrator()
    req = _make_request()

    pkg = orch.run(req, repo=repo, tools=tools)
    out = compose_report(pkg)
    md = out["full_markdown"]

    # Cada sección debería aparecer como heading en markdown
    for s in pkg.sections:
        if s.title:
            assert s.title in md
