from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ecoloop_orchestra.core.types import BitacoraRow, EventType, Tag
from ecoloop_orchestra.data.repo_interface import RepoInterface


router = APIRouter()


def get_repo(request: Request) -> RepoInterface:
    return request.app.state.repo


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _mk_row_id() -> str:
    return f"b-{int(time.time())}"


def _normalize_impacto_detectado(v: Union[None, str, List[str]]) -> List[str]:
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    # string
    s = str(v).strip()
    if not s:
        return []
    parts = s.replace(";", ",").replace("|", ",").split(",")
    return [p.strip() for p in parts if p.strip()]


class BitacoraCreateIn(BaseModel):
    """
    Bitácora estilo CSV legado (y BitacoraRow interno).
    """
    row_id: Optional[str] = None
    fecha: Optional[datetime] = None

    tipo: EventType
    tag: Tag
    descripcion: str = Field(min_length=3)
    responsable: str = Field(min_length=1)

    impacto_detectado: Optional[Union[str, List[str]]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


@router.get("/{project_id}/bitacora")
def list_bitacora(
    project_id: str,
    tipo: Optional[str] = None,
    tag: Optional[str] = None,
    responsable: Optional[str] = None,
    repo: RepoInterface = Depends(get_repo),
) -> List[BitacoraRow]:
    """
    INTERFACE_CONTRACT.md:
    - GET /projects/{project_id}/bitacora
    """
    filters: Dict[str, str] = {"project_id": project_id}
    if tipo:
        filters["tipo"] = tipo
    if tag:
        filters["tag"] = tag
    if responsable:
        filters["responsable"] = responsable
    return repo.list_bitacora(filters)


@router.post("/{project_id}/bitacora")
def create_bitacora_row(project_id: str, payload: BitacoraCreateIn, repo: RepoInterface = Depends(get_repo)) -> BitacoraRow:
    """
    INTERFACE_CONTRACT.md:
    - POST /projects/{project_id}/bitacora

    Nota:
    - Se guarda como BitacoraRow (interno), compatible con CSV legado.
    """
    row = BitacoraRow(
        row_id=payload.row_id or _mk_row_id(),
        project_id=project_id,
        fecha=payload.fecha or _now_dt(),
        tipo=payload.tipo,
        tag=payload.tag,
        descripcion=payload.descripcion,
        responsable=payload.responsable,
        impacto_detectado=_normalize_impacto_detectado(payload.impacto_detectado),
        metadata=payload.metadata,
    )
    return repo.create_bitacora_row(row)
