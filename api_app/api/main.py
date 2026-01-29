from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI

# --- Ensure src/ is importable for "para tontos" local runs ---
ROOT_DIR = Path(__file__).resolve().parents[2]  # project root
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ecoloop_orchestra.core.orchestrator import Orchestrator
from ecoloop_orchestra.data.repo_memory import InMemoryRepo
from ecoloop_orchestra.tools.tool_registry import default_tool_registry

# Routers
from api_app.api.routers.health import router as health_router
from api_app.api.routers.projects import router as projects_router
from api_app.api.routers.tasks import router as tasks_router
from api_app.api.routers.bitacora import router as bitacora_router
from api_app.api.routers.orchestrate import router as orchestrate_router
from api_app.api.routers.reports import router as reports_router


def _ensure_sqlite_schema(db_path: str) -> None:
    """
    Asegura que existan tablas mínimas aplicando schema.sql si hace falta.
    """
    schema_path = ROOT_DIR / "src" / "ecoloop_orchestra" / "data" / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"No existe schema.sql en {schema_path}")

    schema_sql = schema_path.read_text(encoding="utf-8")

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.executescript(schema_sql)
    finally:
        conn.close()


def _build_repo() -> Any:
    """
    Usa SQLiteRepo si está disponible y se puede inicializar.
    Si falla, cae a InMemoryRepo.
    """
    db_path = os.getenv("ECOLOOP_DB_PATH", str(ROOT_DIR / "data" / "ecoloop.db"))

    try:
        from ecoloop_orchestra.data.sqlite_repo import SQLiteRepo  # type: ignore

        _ensure_sqlite_schema(db_path)
        return SQLiteRepo(db_path)
    except Exception:
        # Fallback seguro
        return InMemoryRepo()


def create_app() -> FastAPI:
    app = FastAPI(title="eco_loop_orquesta API", version="0.1.0")

    # Estado global (MVP)
    app.state.repo = _build_repo()
    app.state.tools = default_tool_registry()
    app.state.orchestrator = Orchestrator(allow_web=False)

    # Proyectos y reportes (MVP, no persistidos aún)
    # TODO: Persistir projects/reports en SQLite (se evitó crear tabla extra por contrato mínimo)
    app.state.projects: Dict[str, Dict[str, Any]] = {}
    app.state.reports: Dict[str, Dict[str, Any]] = {}  # project_id -> {report_id -> ReportPackage}

    # Routers según INTERFACE_CONTRACT.md
    app.include_router(health_router)
    app.include_router(projects_router, prefix="/projects", tags=["projects"])
    app.include_router(tasks_router, prefix="/projects", tags=["tasks"])
    app.include_router(bitacora_router, prefix="/projects", tags=["bitacora"])
    app.include_router(orchestrate_router, prefix="/projects", tags=["orchestrate"])
    app.include_router(reports_router, prefix="/projects", tags=["reports"])

    return app


app = create_app()
