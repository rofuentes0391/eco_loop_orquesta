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


def _make_request(**overrides) -> ReportRequest:
    base = {
        "project_id": "pytest-proj",
        "title": "Informe de prueba",
        "objective": "Validar selección de agentes.",
        "scope": "Prueba unitaria (sin acceso web, sin DB real).",
        "desired_formats": ["md"],
        "requested_tags": ["ESTRATEGIA"],
        "constraints": [],
        "inputs": [],
        "language": "es",
        "orchestrator_config": {"max_agents": 3, "force_qa_gate": False},
        "metadata": {"source": "pytest", "user_action": "seleccionar agentes", "parsed_intent": {}},
    }
    base.update(overrides)

    # Si el modelo tiene fields explícitos y extra=forbid, filtramos.
    try:
        fields = set(ReportRequest.model_fields.keys())  # pydantic v2
        filtered = {k: v for k, v in base.items() if k in fields}
        return ReportRequest(**filtered)
    except Exception:
        return ReportRequest(**base)


def test_select_agents_accepts_intent_kwarg() -> None:
    orch = Orchestrator()
    req = _make_request()
    intent = orch._analyze_intent(req)

    agents = orch._select_agents(request=req, intent=intent)

    assert isinstance(agents, list)
    assert len(agents) >= 1


def test_select_agents_accepts_legacy_positional_signature() -> None:
    orch = Orchestrator()
    req = _make_request()
    intent = orch._analyze_intent(req)

    agents = orch._select_agents(intent.domains, intent.tags, req)

    assert isinstance(agents, list)
