from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ecoloop_orchestra.core.types import Priority, Tag, Task, TaskStatus, TaskType
from ecoloop_orchestra.data.repo_interface import RepoInterface


router = APIRouter()


def get_repo(request: Request) -> RepoInterface:
    return request.app.state.repo


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _mk_task_id() -> str:
    return f"t-{int(time.time())}"


class TaskCreateIn(BaseModel):
    """
    Acepta payload similar a Task, pero permite omitir task_id/created_at/project_id para facilitar uso.
    (Sigue el contrato: el modelo persistido es Task).
    """
    task_id: Optional[str] = None
    created_at: Optional[datetime] = None

    de_entidad: str = Field(min_length=1)
    a_entidad: str = Field(min_length=1)
    entregable: str = Field(min_length=3)

    tipo_tarea: TaskType
    prioridad: Priority
    estado: Optional[TaskStatus] = TaskStatus.PENDIENTE

    tags: List[Tag] = Field(default_factory=list)
    linked_event_id: Optional[str] = None
    notes: Optional[str] = None
    due_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TaskUpdateStatusIn(BaseModel):
    status: TaskStatus


@router.get("/{project_id}/tasks")
def list_tasks(
    project_id: str,
    estado: Optional[str] = None,
    prioridad: Optional[str] = None,
    tipo_tarea: Optional[str] = None,
    tag: Optional[str] = None,
    de_entidad: Optional[str] = None,
    a_entidad: Optional[str] = None,
    repo: RepoInterface = Depends(get_repo),
) -> List[Task]:
    """
    INTERFACE_CONTRACT.md:
    - GET /projects/{project_id}/tasks
    """
    filters: Dict[str, str] = {"project_id": project_id}
    if estado:
        filters["estado"] = estado
    if prioridad:
        filters["prioridad"] = prioridad
    if tipo_tarea:
        filters["tipo_tarea"] = tipo_tarea
    if tag:
        filters["tag"] = tag
    if de_entidad:
        filters["de_entidad"] = de_entidad
    if a_entidad:
        filters["a_entidad"] = a_entidad

    return repo.list_tasks(filters)


@router.post("/{project_id}/tasks")
def create_task(project_id: str, payload: TaskCreateIn, repo: RepoInterface = Depends(get_repo)) -> Task:
    """
    INTERFACE_CONTRACT.md:
    - POST /projects/{project_id}/tasks  (body Task)

    Nota:
    - Permitimos omitir task_id/created_at por facilidad.
    """
    task = Task(
        task_id=payload.task_id or _mk_task_id(),
        project_id=project_id,
        created_at=payload.created_at or _now_dt(),
        updated_at=None,
        de_entidad=payload.de_entidad,
        a_entidad=payload.a_entidad,
        entregable=payload.entregable,
        tipo_tarea=payload.tipo_tarea,
        prioridad=payload.prioridad,
        estado=payload.estado or TaskStatus.PENDIENTE,
        tags=payload.tags,
        linked_event_id=payload.linked_event_id,
        notes=payload.notes,
        due_at=payload.due_at,
        metadata=payload.metadata,
    )
    return repo.create_task(task)


@router.patch("/{project_id}/tasks/{task_id}")
def update_task_status(
    project_id: str,
    task_id: str,
    payload: TaskUpdateStatusIn,
    repo: RepoInterface = Depends(get_repo),
) -> Task:
    """
    INTERFACE_CONTRACT.md:
    - PATCH /projects/{project_id}/tasks/{task_id}

    Contrato mínimo implementado:
    - update status

    TODO:
    - permitir update prioridad / notes (SQLiteRepo y InMemoryRepo requerirán métodos adicionales)
    """
    # El repo no valida project_id en update; el control se hará en SQLite más adelante si se requiere.
    try:
        updated = repo.update_task_status(task_id, payload.status)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    return updated
