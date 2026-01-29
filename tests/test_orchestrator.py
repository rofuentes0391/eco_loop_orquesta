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
from ecoloop_orchestra.tools.tool_registry import default_tool_registry


def _make_orchestrator() -> Orchestrator:
    # Backward/forward compatible init
    try:
        return Orchestrator(allow_web=False)
    except TypeError:
        return Orchestrator()


def _make_request(**overrides) -> ReportRequest:
    base = {
        "project_id": "pytest-proj",
        "title": "Informe de prueba",
        "objective": "Validar que Orchestrator.run produce un ReportPackage sin LLM real.",
        "scope": "Prueba unitaria (sin acceso web, sin DB real).",
        "desired_formats": ["md"],
        "requested_tags": ["ESTRATEGIA", "INVESTIGACION"],
        "constraints": ["No inventar datos sin evidencia."],
        "inputs": [],
        "language": "es",
        "orchestrator_config": {"max_agents": 3, "force_qa_gate": True},
        "metadata": {"source": "pytest", "user_action": "generar reporte", "parsed_intent": {}},
    }
    base.update(overrides)

    # Si el modelo tiene fields explícitos y extra=forbid, filtramos.
    try:
        fields = set(ReportRequest.model_fields.keys())  # pydantic v2
        filtered = {k: v for k, v in base.items() if k in fields}
        return ReportRequest(**filtered)
    except Exception:
        return ReportRequest(**base)


def test_orchestrator_run_minimal_produces_sections() -> None:
    repo = InMemoryRepo()
    tools = default_tool_registry()
    orch = _make_orchestrator()

    req = _make_request()
    pkg = orch.run(req, repo=repo, tools=tools)

    assert pkg.project_id == "pytest-proj"
    assert isinstance(pkg.report_id, str) and len(pkg.report_id) > 3
    assert pkg.sections is not None and len(pkg.sections) >= 5

    titles = [(s.title or "").lower() for s in pkg.sections]
    assert any("resumen" in t for t in titles), f"Se esperaba una sección con 'resumen', got={titles}"
    assert any("riesg" in t for t in titles), f"Se esperaba una sección con 'riesgos', got={titles}"
    assert any("próxim" in t or "proxim" in t for t in titles), f"Se esperaba 'próximos pasos', got={titles}"


def test_orchestrator_can_log_blackbox_event_when_requested() -> None:
    repo = InMemoryRepo()
    tools = default_tool_registry()
    orch = _make_orchestrator()

    req = _make_request(
        metadata={
            "source": "pytest",
            "user_action": "generar reporte con caja negra",
            "parsed_intent": {"intent": "GENERAR_REPORTE"},
            "log_blackbox": True,
            "blackbox_event": {
                "tipo_evento": "AUDITORIA",
                "tag": "ESTRATEGIA",
                "descripcion": "Prueba: generación de reporte con log de caja negra",
                "responsable": "QA",
                "impacto": "MEDIO",
                "impacto_detectado": ["OPERACIONES"],
            },
        }
    )

    _ = orch.run(req, repo=repo, tools=tools)

    events = repo.list_blackbox_events({"project_id": "pytest-proj"})
    assert isinstance(events, list)
    assert len(events) >= 1, "Se esperaba al menos 1 evento en Caja Negra cuando log_blackbox=True"
