from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, Set


def _add_paths() -> Path:
    """
    Asegura que:
    - raíz del proyecto esté en sys.path (para importar api_app)
    - src/ esté en sys.path (para importar ecoloop_orchestra)
    """
    root = Path(__file__).resolve().parents[1]
    src = root / "src"

    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    return root


def _load_json_schema(root: Path, filename: str) -> Dict:
    return json.loads((root / "schemas" / filename).read_text(encoding="utf-8"))


def _required_set(obj: Dict) -> Set[str]:
    req = obj.get("required", [])
    if not isinstance(req, list):
        return set()
    return set(req)


def test_openapi_required_matches_json_schemas() -> None:
    """
    Garantiza que lo que FastAPI/OpenAPI marca como required
    coincide con nuestros JSON Schemas en schemas/*.schema.json.

    Esto evita drift entre:
    - Pydantic (fuente de verdad de OpenAPI)
    - JSON Schemas (contrato externo interno)
    """
    root = _add_paths()

    # Import de la app (sin levantar server)
    try:
        from api_app.api.main import create_app  # type: ignore
    except Exception as e:
        raise AssertionError(f"No pude importar api_app.api.main:create_app. Error: {e}") from e

    app = create_app()
    openapi = app.openapi()

    components = (openapi.get("components") or {}).get("schemas") or {}
    if not isinstance(components, dict):
        raise AssertionError("OpenAPI inválido: components.schemas no es dict")

    # Map: JSON schema file -> OpenAPI component schema name
    mapping = {
        "agent_message.schema.json": "AgentMessage",
        "artifact.schema.json": "Artifact",
        "blackbox_event.schema.json": "BlackboxEvent",
        "citation.schema.json": "Citation",
        "report_request.schema.json": "ReportRequest",
        "task.schema.json": "Task",
    }

    compared = 0
    missing = []

    for json_file, openapi_name in mapping.items():
        if openapi_name not in components:
            # Puede pasar si el modelo no está expuesto por endpoints.
            missing.append(openapi_name)
            continue

        compared += 1
        js = _load_json_schema(root, json_file)
        oa = components[openapi_name]

        js_req = _required_set(js)
        oa_req = _required_set(oa)

        assert js_req == oa_req, (
            f"Mismatch required fields for {openapi_name} "
            f"(json={sorted(js_req)} vs openapi={sorted(oa_req)})"
        )

        js_props = set((js.get("properties") or {}).keys())
        oa_props = set((oa.get("properties") or {}).keys())

        assert js_props == oa_props, (
            f"Mismatch properties for {openapi_name} "
            f"(json-only={sorted(js_props - oa_props)} / openapi-only={sorted(oa_props - js_props)})"
        )

    assert compared >= 1, (
        "No se comparó ningún modelo contra OpenAPI. "
        "Asegura que tu API expone estos modelos o ajusta mapping. "
        f"Missing in OpenAPI components: {missing}"
    )
