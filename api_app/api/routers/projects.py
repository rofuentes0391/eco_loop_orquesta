from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ecoloop_orchestra.data.repo_interface import RepoInterface


router = APIRouter()


def get_repo(request: Request) -> RepoInterface:
    return request.app.state.repo


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ProjectCreateIn(BaseModel):
    project_id: str = Field(min_length=2, max_length=64)
    name: Optional[str] = None


def _discover_projects(repo: RepoInterface, app_projects: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Descubre proyectos desde:
    - store en memoria (POST /projects)
    - datos existentes en repo (tasks/bitacora/blackbox)

    Nota: no existe tabla projects por contrato mínimo.
    """
    discovered: Set[str] = set(app_projects.keys())

    # Derivar desde repo (MVP): iterar listas (ok para volumen bajo)
    try:
        for t in repo.list_tasks(None):
            discovered.add(t.project_id)
    except Exception:
        pass

    try:
        for b in repo.list_bitacora(None):
            discovered.add(b.project_id)
    except Exception:
        pass
    try:
        for e in repo.list_blackbox_events(None):
            discovered.add(e.project_id)
    except Exception:
        pass

    out: List[Dict[str, Any]] = []
    for pid in sorted(discovered):
        meta = dict(app_projects.get(pid, {}))
        out.append(
            {
                "project_id": pid,
                "created_at": meta.get("created_at") or None,
                "name": meta.get("name") or None,
            }
        )
    return out

@router.get("")
def list_projects(request: Request, repo: RepoInterface = Depends(get_repo)) -> List[Dict[str, Any]]:
    """
    INTERFACE_CONTRACT.md:
    - GET /projects
    """
    return _discover_projects(repo, request.app.state.projects)


@router.post("")
def create_project(payload: ProjectCreateIn, request: Request) -> Dict[str, Any]:
    """
    INTERFACE_CONTRACT.md:
    - POST /projects

    Nota:
    - No existe tabla projects (contrato mínimo). Guardamos metadata en memoria.
    - El proyecto "existe" operacionalmente si luego hay tareas/bitácora/reportes.
    """
    pid = payload.project_id.strip()
    request.app.state.projects[pid] = {
        "project_id": pid,
        "created_at": _now_iso(),
        "name": payload.name,
    }
    # Inicializar almacenamiento de reportes por proyecto
    if pid not in request.app.state.reports:
        request.app.state.reports[pid] = {}
    return request.app.state.projects[pid]


@router.get("/{project_id}")
def get_project(project_id: str, request: Request, repo: RepoInterface = Depends(get_repo)) -> Dict[str, Any]:
    """
    INTERFACE_CONTRACT.md:
    - GET /projects/{project_id}
    """
    pid = project_id.strip()
    meta = request.app.state.projects.get(pid)

    # Existencia: si fue creado o si hay registros en repo
    exists = meta is not None
    task_count = 0
    bit_count = 0
    bbx_count = 0

    try:
        task_count = len(repo.list_tasks({"project_id": pid}))
        exists = exists or task_count > 0
    except Exception:
        pass

    try:
        bit_count = len(repo.list_bitacora({"project_id": pid}))
        exists = exists or bit_count > 0
    except Exception:
        pass

    try:
        bbx_count = len(repo.list_blackbox_events({"project_id": pid}))
        exists = exists or bbx_count > 0
    except Exception:
        pass

    if not exists:
        raise HTTPException(status_code=404, detail=f"Project not found: {pid}")

    return {
        "project_id": pid,
        "created_at": (meta.get("created_at") if meta else None),
        "name": (meta.get("name") if meta else None),
        "counts": {
            "tasks": task_count,
            "bitacora": bit_count,
            "blackbox_events": bbx_count,
            "reports_in_memory": len(request.app.state.reports.get(pid, {})),
        },
        "todo": [
            "TODO: Persistir projects en SQLite (sin tabla extra por contrato mínimo).",
        ],
    }
