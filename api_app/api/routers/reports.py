from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request

from ecoloop_orchestra.core.types import Artifact, ArtifactType, ReportPackage
from ecoloop_orchestra.report.exporters.docx_exporter import export_docx
from ecoloop_orchestra.report.exporters.pdf_exporter import export_pdf

router = APIRouter()


def _now_ms() -> int:
    import time

    return int(time.time() * 1000)


def _mk_artifact_id() -> str:
    return f"a-{_now_ms()}"


def _ensure_dir(path: str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


@router.get("/{project_id}/reports", response_model=list[dict])
def list_reports(project_id: str, request: Request) -> list[dict]:
    """
    Retorna reportes disponibles en memoria del backend para el proyecto.
    (MVP: se guardan en request.app.state.reports)

    Response:
      [{ report_id, title, created_at, sections }]
    """
    store: Dict[str, Dict[str, Any]] = request.app.state.reports or {}
    proj = store.get(project_id, {})
    out: list[dict] = []
    for rid, rep in proj.items():
        if isinstance(rep, ReportPackage):
            out.append(
                {
                    "report_id": rep.report_id,
                    "title": rep.title,
                    "created_at": rep.created_at,
                    "sections": [s.section_id for s in rep.sections],
                }
            )
        else:
            out.append({"report_id": rid, "title": rep.get("title"), "created_at": rep.get("created_at"), "sections": []})
    out.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    return out


@router.post("/{project_id}/reports/export", response_model=dict)
def export_report(project_id: str, payload: Dict[str, Any], request: Request) -> Dict[str, Any]:
    """
    INTERFACE_CONTRACT.md:
    - POST /projects/{project_id}/reports/export
      body: { report_id, format: docx|pdf|md, output_dir? }
    """
    report_id = payload.get("report_id")
    fmt = (payload.get("format") or "").lower()
    output_dir = payload.get("output_dir") or "out"

    if not report_id:
        raise HTTPException(status_code=422, detail="Falta report_id")
    if fmt not in ("docx", "pdf", "md"):
        raise HTTPException(status_code=422, detail="format debe ser docx|pdf|md")

    store: Dict[str, Dict[str, Any]] = request.app.state.reports or {}
    proj = store.get(project_id, {})
    if report_id not in proj:
        raise HTTPException(status_code=404, detail="Reporte no encontrado en memoria (genera uno en /orchestrate primero).")

    rep = proj[report_id]
    if isinstance(rep, dict):
        raise HTTPException(status_code=500, detail="Reporte guardado como dict. Re-genera reporte para exportar.")

    report: ReportPackage = rep

    try:
        if fmt == "docx":
            path = export_docx(report, output_dir=output_dir)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif fmt == "pdf":
            path = export_pdf(report, output_dir=output_dir)
            mime = "application/pdf"
        else:
            from ecoloop_orchestra.report.composer import compose_report

            _ensure_dir(output_dir)
            composed = compose_report(report)
            md = composed["full_markdown"]
            filename = f"Informe_{project_id}_{report_id}.md".replace("/", "_")
            out_path = Path(output_dir) / filename
            out_path.write_text(md, encoding="utf-8")
            path = str(out_path)
            mime = "text/markdown"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falla exportando {fmt.upper()}: {e}")

    art = Artifact(
        artifact_id=_mk_artifact_id(),
        artifact_type=ArtifactType.file,
        description=f"Export {fmt.upper()} del informe",
        mime_type=mime,
        filename=Path(path).name,
        path=path,
        produced_by=f"export_{fmt}",
        metadata={"project_id": project_id, "report_id": report_id, "format": fmt},
    )
    return {"artifact": art}
