from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from ecoloop_orchestra.core.orchestrator import Orchestrator
from ecoloop_orchestra.core.types import ReportPackage, ReportRequest
from ecoloop_orchestra.data.repo_interface import RepoInterface
from ecoloop_orchestra.tools.tool_registry import ToolRegistry


router = APIRouter()


def get_repo(request: Request) -> RepoInterface:
    return request.app.state.repo


def get_tools(request: Request) -> ToolRegistry:
    return request.app.state.tools


def get_orchestrator(request: Request) -> Orchestrator:
    return request.app.state.orchestrator


@router.post("/{project_id}/orchestrate", response_model=ReportPackage)
def orchestrate(
    project_id: str,
    request_body: ReportRequest,
    request: Request,
    repo: RepoInterface = Depends(get_repo),
    tools: ToolRegistry = Depends(get_tools),
    orch: Orchestrator = Depends(get_orchestrator),
) -> ReportPackage:
    """
    INTERFACE_CONTRACT.md:
    - POST /projects/{project_id}/orchestrate (body ReportRequest)
    - Response: ReportPackage

    Reglas:
    - El project_id del path manda (se fuerza en request_body).
    - Guarda el ReportPackage en memoria (MVP) para poder exportar luego.
    """
    # Forzar consistencia path/body
    rr = request_body.model_copy(update={"project_id": project_id})

    # TODO: En futuras versiones, parsed_intent debería venir de un NLU real o del LLM.
    # Aquí permitimos que el cliente lo provea en rr.metadata si quiere activar Caja Negra.
    report = orch.run(rr, repo=repo, tools=tools)

    # Guardar en memoria para exportación
    if project_id not in request.app.state.reports:
        request.app.state.reports[project_id] = {}
    request.app.state.reports[project_id][report.report_id] = report

    # Registrar proyecto en memoria si no existe
    if project_id not in request.app.state.projects:
        request.app.state.projects[project_id] = {"project_id": project_id, "created_at": None, "name": None}

    return report
