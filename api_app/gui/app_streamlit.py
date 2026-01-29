from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import streamlit as st

# --- Ensure src/ is importable for local runs (para tontos) ---
ROOT_DIR = Path(__file__).resolve().parents[2]  # project root
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ecoloop_orchestra.core.types import (  # noqa: E402
    AgentId,
    Priority,
    Tag,
    TaskStatus,
    TaskType,
)


def _now_ms() -> int:
    return int(time.time() * 1000)


def _mk_artifact_id() -> str:
    return f"a-{_now_ms()}"


def _safe_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".", " ") else "_" for ch in (name or "")).strip()
    safe = " ".join(safe.split())
    return safe[:140] if safe else "upload"


def _pretty_json(x: Any) -> str:
    try:
        return json.dumps(x, ensure_ascii=False, indent=2, default=str)
    except Exception:
        return str(x)


@dataclass
class ApiResponse:
    ok: bool
    status: int
    data: Any
    error: Optional[str] = None


class ApiClient:
    def __init__(self, base_url: str, timeout_s: int = 20) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.timeout_s = timeout_s

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return self.base_url + path

    def get(self, path: str, params: Optional[dict] = None) -> ApiResponse:
        try:
            r = requests.get(self._url(path), params=params, timeout=self.timeout_s)
            return self._wrap(r)
        except Exception as e:
            return ApiResponse(ok=False, status=0, data=None, error=str(e))

    def post(self, path: str, payload: dict) -> ApiResponse:
        try:
            r = requests.post(self._url(path), json=payload, timeout=self.timeout_s)
            return self._wrap(r)
        except Exception as e:
            return ApiResponse(ok=False, status=0, data=None, error=str(e))

    def patch(self, path: str, payload: dict) -> ApiResponse:
        try:
            r = requests.patch(self._url(path), json=payload, timeout=self.timeout_s)
            return self._wrap(r)
        except Exception as e:
            return ApiResponse(ok=False, status=0, data=None, error=str(e))

    def _wrap(self, r: requests.Response) -> ApiResponse:
        data: Any
        try:
            data = r.json()
        except Exception:
            data = r.text

        if 200 <= r.status_code < 300:
            return ApiResponse(ok=True, status=r.status_code, data=data, error=None)

        detail = None
        if isinstance(data, dict):
            detail = data.get("detail") or data.get("error")
        return ApiResponse(ok=False, status=r.status_code, data=data, error=str(detail or data))


# -------------------------
# Session State init
# -------------------------

if "api_base" not in st.session_state:
    st.session_state.api_base = "http://127.0.0.1:8000"

if "debug" not in st.session_state:
    st.session_state.debug = False

if "project_id" not in st.session_state:
    st.session_state.project_id = ""

if "uploads" not in st.session_state:
    st.session_state.uploads: Dict[str, List[Dict[str, Any]]] = {}

if "last_report_id" not in st.session_state:
    st.session_state.last_report_id = None

if "report_cache" not in st.session_state:
    st.session_state.report_cache: Dict[str, Dict[str, Any]] = {}


# -------------------------
# Sidebar
# -------------------------

st.set_page_config(page_title="orquesta eco_loop", layout="wide")

st.sidebar.title("orquesta eco_loop")

st.session_state.api_base = st.sidebar.text_input("URL base de la API", value=st.session_state.api_base)
st.session_state.debug = st.sidebar.checkbox("Modo de depuración", value=st.session_state.debug)

client = ApiClient(st.session_state.api_base)

health = client.get("/health")
if health.ok and isinstance(health.data, dict) and health.data.get("status") == "ok":
    st.sidebar.success("API: OK")
else:
    st.sidebar.error("API: NO DISPONIBLE")
    st.sidebar.markdown("**Cómo levantar la API (terminal 1):**")
    st.sidebar.code("python -m uvicorn api_app.api.main:app --reload")
    st.sidebar.markdown("Luego vuelve aquí y recarga la página.")
    st.stop()

st.sidebar.divider()

st.sidebar.subheader("Proyecto")

projs = client.get("/projects")
projects: List[dict] = projs.data if (projs.ok and isinstance(projs.data, list)) else []
project_ids = [p.get("project_id") for p in projects if isinstance(p, dict) and p.get("project_id")]
project_ids = [pid for pid in project_ids if isinstance(pid, str)]

selected = st.sidebar.selectbox("Selecciona proyecto existente", options=[""] + project_ids, index=0)
if selected:
    st.session_state.project_id = selected

with st.sidebar.expander("Crear proyecto (opcional)", expanded=False):
    new_pid = st.text_input("id_del_proyecto (ej: eco-loop)", value="")
    new_name = st.text_input("Nombre (opcional)", value="")
    if st.button("Crear proyecto", type="primary"):
        if not new_pid.strip():
            st.error("Falta id_del_proyecto")
        else:
            resp = client.post("/projects", {"project_id": new_pid.strip(), "name": (new_name.strip() or None)})
            if resp.ok:
                st.success("Proyecto creado. Recarga/elige en el selector.")
                st.session_state.project_id = new_pid.strip()
                st.rerun()
            else:
                st.error(f"No pude crear proyecto: {resp.error}")

project_id = (st.session_state.project_id or "").strip()
if not project_id:
    st.warning("Elige o crea un proyecto para comenzar.")
    st.stop()

st.sidebar.divider()

# Upload section (material previo para agentes)
st.sidebar.subheader("Material para agentes (uploads)")

uploaded_files = st.sidebar.file_uploader(
    "Sube PDF/DOCX/TXT (se guardan en data/uploads/<project_id>/...)",
    type=["pdf", "docx", "txt"],
    accept_multiple_files=True,
)

if uploaded_files:
    dest_dir = ROOT_DIR / "data" / "uploads" / project_id
    dest_dir.mkdir(parents=True, exist_ok=True)

    current = st.session_state.uploads.get(project_id, [])
    added = 0

    for f in uploaded_files:
        safe_name = _safe_filename(f.name)
        stamped = f"{_now_ms()}_{safe_name}"
        out_path = dest_dir / stamped
        out_path.write_bytes(f.getbuffer())

        art = {
            "artifact_id": _mk_artifact_id(),
            "artifact_type": "file",
            "description": f"Archivo provisto por usuario: {safe_name}",
            "mime_type": f.type or None,
            "filename": safe_name,
            "path": str(out_path),
            "produced_by": "user_upload",
            "citations": [],
            "metadata": {"project_id": project_id, "upload_path": str(out_path)},
        }
        current.append(art)
        added += 1

    st.session_state.uploads[project_id] = current
    st.sidebar.success(f"Subidos: {added} archivo(s).")

current_uploads = st.session_state.uploads.get(project_id, [])
if current_uploads:
    st.sidebar.caption("Adjuntos al próximo reporte:")
    for i, art in enumerate(list(current_uploads)):
        name = art.get("filename") or art.get("path") or art.get("description")
        cols = st.sidebar.columns([0.8, 0.2])
        cols[0].write(f"- {name}")
        if cols[1].button("X", key=f"rm_up_{project_id}_{i}"):
            try:
                p = Path(str(art.get("path") or ""))
                if p.exists() and p.is_file():
                    p.unlink()
            except Exception:
                pass
            current_uploads.pop(i)
            st.session_state.uploads[project_id] = current_uploads
            st.rerun()
else:
    st.sidebar.caption("Sin archivos adjuntos.")

st.sidebar.divider()
st.sidebar.caption("Consejo: 2 terminales en VS Code:")
st.sidebar.caption("- API: python -m uvicorn api_app.api.main:app --reload")
st.sidebar.caption("- GUI: streamlit run api_app/gui/app_streamlit.py")


# -------------------------
# Main UI
# -------------------------

st.title("orquesta eco_loop")
tabs = st.tabs(["Dashboard", "Bitácora", "Tareas", "Orquesta", "Reportes"])

# Dashboard
with tabs[0]:
    st.subheader("Dashboard")
    proj = client.get(f"/projects/{project_id}")
    if not proj.ok:
        st.error(f"No pude cargar el proyecto: {proj.error}")
        st.stop()

    counts = (proj.data.get("counts") or {}) if isinstance(proj.data, dict) else {}
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Tareas", str(counts.get("tasks", 0)))
    col2.metric("Bitácora", str(counts.get("bitacora", 0)))
    col3.metric("Caja Negra", str(counts.get("blackbox_events", 0)))
    col4.metric("Reportes (memoria)", str(counts.get("reports_in_memory", 0)))

    st.markdown("### Semáforo QA (último reporte generado en esta sesión)")
    last_rid = st.session_state.last_report_id
    if last_rid and last_rid in st.session_state.report_cache:
        last_report = st.session_state.report_cache[last_rid]
        qa = (last_report.get("metadata") or {}).get("qa") if isinstance(last_report, dict) else None
        rec = (qa or {}).get("recommendation") if isinstance(qa, dict) else None
        if rec == "APROBAR":
            st.success("QA: APROBAR")
        elif rec == "APROBAR_CON_CONDICIONES":
            st.warning("QA: APROBAR_CON_CONDICIONES")
        elif rec == "RECHAZAR":
            st.error("QA: RECHAZAR")
        else:
            st.info("Aún no hay QA en el último reporte (o no se ejecutó).")
    else:
        st.info("Genera un reporte en la pestaña **Orquesta** para ver el semáforo QA.")

    st.markdown("### Últimos eventos (Bitácora)")
    bit = client.get(f"/projects/{project_id}/bitacora")
    if bit.ok and isinstance(bit.data, list):
        rows = bit.data[:10]
        st.dataframe(rows, width="stretch", hide_index=True) if rows else st.caption("No hay eventos en bitácora.")
    else:
        st.caption("No pude cargar bitácora (o está vacía).")

    st.markdown("### Últimas tareas")
    ts = client.get(f"/projects/{project_id}/tasks")
    if ts.ok and isinstance(ts.data, list):
        rows = ts.data[:10]
        st.dataframe(rows, width="stretch", hide_index=True) if rows else st.caption("No hay tareas.")
    else:
        st.caption("No pude cargar tareas (o está vacío).")

    if st.session_state.debug:
        st.markdown("### Debug (project GET)")
        st.code(_pretty_json(proj.data))

# Bitácora
with tabs[1]:
    st.subheader("Bitácora")
    c1, c2, c3 = st.columns(3)
    f_tipo = c1.text_input("Filtro tipo (opcional)", value="")
    f_tag = c2.text_input("Filtro tag (opcional)", value="")
    f_resp = c3.text_input("Filtro responsable (opcional)", value="")

    params = {}
    if f_tipo.strip():
        params["tipo"] = f_tipo.strip()
    if f_tag.strip():
        params["tag"] = f_tag.strip()
    if f_resp.strip():
        params["responsable"] = f_resp.strip()

    bit = client.get(f"/projects/{project_id}/bitacora", params=params or None)
    if bit.ok and isinstance(bit.data, list):
        st.dataframe(bit.data, width="stretch", hide_index=True)
    else:
        st.info("Sin registros o no pude cargar.")

    st.markdown("---")
    st.markdown("### Crear nuevo evento")
    with st.form("bitacora_create"):
        tipo = st.selectbox("tipo", options=["DECISION", "CAMBIO", "HITO", "AUDITORIA", "HALLAZGO", "NO_CONFORMIDAD"])
        tag = st.text_input("tag", value="ESTRATEGIA")
        desc = st.text_area("descripcion", value="", height=80)
        resp = st.text_input("responsable", value="usuario")
        impacto = st.text_input("impacto_detectado (coma separada)", value="")
        submitted = st.form_submit_button("Crear")
        if submitted:
            payload = {
                "tipo": tipo,
                "tag": tag.strip() or "ESTRATEGIA",
                "descripcion": desc.strip(),
                "responsable": resp.strip() or "usuario",
                "impacto_detectado": impacto.strip() or None,
                "metadata": {},
            }
            r = client.post(f"/projects/{project_id}/bitacora", payload)
            if r.ok:
                st.success("Evento creado.")
                st.rerun()
            else:
                st.error(f"Error: {r.error}")
                if st.session_state.debug:
                    st.code(_pretty_json(r.data))

# Tareas
with tabs[2]:
    st.subheader("Tareas")

    c1, c2, c3, c4 = st.columns(4)
    f_estado = c1.selectbox("estado (opcional)", options=["", *[e.value for e in TaskStatus]])
    f_prioridad = c2.selectbox("prioridad (opcional)", options=["", *[p.value for p in Priority]])
    f_tipo_tarea = c3.selectbox("tipo_tarea (opcional)", options=["", *[t.value for t in TaskType]])
    f_tag = c4.text_input("tag (opcional)", value="")

    params = {}
    if f_estado:
        params["estado"] = f_estado
    if f_prioridad:
        params["prioridad"] = f_prioridad
    if f_tipo_tarea:
        params["tipo_tarea"] = f_tipo_tarea
    if f_tag.strip():
        params["tag"] = f_tag.strip()

    ts = client.get(f"/projects/{project_id}/tasks", params=params or None)
    tasks = ts.data if (ts.ok and isinstance(ts.data, list)) else []
    st.dataframe(tasks, width="stretch", hide_index=True) if tasks else st.info("No hay tareas o no pude cargar.")

    st.markdown("---")
    st.markdown("### Crear tarea")
    with st.form("task_create"):
        de_entidad = st.text_input("de_entidad", value="Eco Loop")
        a_entidad = st.text_input("a_entidad", value="Equipo")
        entregable = st.text_input("entregable", value="")
        tipo_tarea = st.selectbox("tipo_tarea", options=[t.value for t in TaskType], index=0)
        prioridad = st.selectbox("prioridad", options=[p.value for p in Priority], index=1 if len(Priority) > 1 else 0)
        tags = st.text_input("tags (coma separada)", value="")
        notes = st.text_area("notes (opcional)", value="", height=70)
        submitted = st.form_submit_button("Crear")
        if submitted:
            payload = {
                "de_entidad": de_entidad.strip(),
                "a_entidad": a_entidad.strip(),
                "entregable": entregable.strip(),
                "tipo_tarea": tipo_tarea,
                "prioridad": prioridad,
                "estado": "PENDIENTE",
                "tags": [t.strip() for t in tags.split(",") if t.strip()],
                "notes": notes.strip() or None,
                "metadata": {},
            }
            r = client.post(f"/projects/{project_id}/tasks", payload)
            if r.ok:
                st.success("Tarea creada.")
                st.rerun()
            else:
                st.error(f"Error: {r.error}")
                if st.session_state.debug:
                    st.code(_pretty_json(r.data))

    st.markdown("### Cerrar tarea (cambiar estado)")
    if tasks:
        ids = [t.get("task_id") for t in tasks if isinstance(t, dict) and t.get("task_id")]
        ids = [i for i in ids if isinstance(i, str)]
        if ids:
            t_id = st.selectbox("task_id", options=ids)
            status_opts = [e.value for e in TaskStatus]
            default_idx = status_opts.index("CERRADA") if "CERRADA" in status_opts else 0
            new_status = st.selectbox("nuevo estado", options=status_opts, index=default_idx)
            if st.button("Actualizar estado"):
                r = client.patch(f"/projects/{project_id}/tasks/{t_id}", {"status": new_status})
                if r.ok:
                    st.success("Actualizado.")
                    st.rerun()
                else:
                    st.error(f"Error: {r.error}")

# Orquesta (wizard)
with tabs[3]:
    st.subheader("Orquesta")
    st.caption("Mini wizard 1‑2‑3‑4 para claridad.")

    st.markdown("## Paso 1) Verifica proyecto + API")
    st.success(f"Proyecto activo: **{project_id}**")
    st.write("API Base:", st.session_state.api_base)

    st.markdown("## Paso 2) Adjunta material (opcional)")
    ups = st.session_state.uploads.get(project_id, [])
    if ups:
        st.dataframe(
            [{"filename": u.get("filename"), "path": u.get("path"), "description": u.get("description")} for u in ups],
            width="stretch",
            hide_index=True,
        )
        st.info("El backend usará `document_ingest` para extraer texto y generar citas `user_provided`.")
    else:
        st.info("No has adjuntado archivos. Súbelos en el sidebar.")

    st.markdown("## Paso 3) Define el pedido del informe")
    colA, colB = st.columns(2)
    with colA:
        title = st.text_input("Título del informe", value=f"Informe Eco Loop — {project_id}")
        objective = st.text_area(
            "Objetivo",
            value="Construir un informe integral del proyecto, con plan, riesgos y próximos pasos.",
            height=90,
        )
        scope = st.text_area(
            "Alcance",
            value="Operación, finanzas, HSEC/ambiental, calidad, y roadmap.",
            height=90,
        )
    with colB:
        formats = st.multiselect("Formatos deseados", options=["md", "docx", "pdf"], default=["md"])
        tags = st.multiselect("Tags solicitados (opc.)", options=[t.value for t in Tag], default=["ESTRATEGIA"])
        max_agents = st.slider("Máx agentes por corrida", min_value=2, max_value=6, value=4)
        agent_opts = [
            "CFO", "CMO", "CORFO", "QA",
            "ARQ", "PROC", "MECH", "ELEC", "ROBOT", "HVAC", "SOLAR",
            "ENV", "APR", "LEG", "HR",
        ]
        preferred_agents = st.multiselect("Arquetipos preferidos (opc.)", options=agent_opts, default=[])
        force_qa = st.checkbox("Forzar QA Gate", value=False)

    constraints_txt = st.text_area(
        "Restricciones / notas (una por línea, opcional)",
        value="",
        height=80,
        placeholder="Ej:\n- No inventar datos.\n- Citar cuando corresponda.\n- Si falta info, declarar supuestos.",
    )

    st.markdown("## Paso 4) Ejecutar orquesta y generar reporte")
    if st.button("Generar reporte (orchestrate)", type="primary"):
        payload = {
            "project_id": project_id,
            "title": title.strip(),
            "objective": objective.strip(),
            "scope": scope.strip(),
            "desired_formats": formats or ["md"],
            "requested_tags": tags,
            "constraints": [c.strip("- ").strip() for c in constraints_txt.splitlines() if c.strip()],
            "inputs": ups,
            "language": "es",
            "orchestrator_config": {
                "max_agents": int(max_agents),
                "preferred_agents": preferred_agents,
                "force_qa_gate": bool(force_qa),
            },
            "metadata": {"user_action": "ORCHESTRATE_RUN", "parsed_intent": {}},
        }
        r = client.post(f"/projects/{project_id}/orchestrate", payload)
        if r.ok and isinstance(r.data, dict):
            report_id = r.data.get("report_id")
            st.session_state.last_report_id = report_id
            st.session_state.report_cache[report_id] = r.data
            st.success(f"Reporte generado: {report_id}")
        else:
            st.error(f"Error orquestando: {r.error}")
            if st.session_state.debug:
                st.code(_pretty_json(r.data))

    rid = st.session_state.last_report_id
    if rid and rid in st.session_state.report_cache:
        rep = st.session_state.report_cache[rid]
        st.markdown("---")
        st.markdown(f"### Último reporte: `{rid}`")
        st.json(rep, expanded=False)
        st.info("Para exportar y ver markdown, usa la pestaña **Reportes**.")

# Reportes
with tabs[4]:
    st.subheader("Reportes")
    lst = client.get(f"/projects/{project_id}/reports")
    reports = lst.data if (lst.ok and isinstance(lst.data, list)) else []

    if reports:
        st.markdown("### Reportes disponibles (en memoria del backend)")
        st.dataframe(reports, width="stretch", hide_index=True)
        report_ids = [r.get("report_id") for r in reports if isinstance(r, dict) and r.get("report_id")]
        report_ids = [x for x in report_ids if isinstance(x, str)]
    else:
        st.info("No hay reportes en memoria. Genera uno en la pestaña Orquesta.")
        report_ids = []

    st.markdown("---")
    st.markdown("### Exportar")
    if report_ids:
        sel = st.selectbox("Selecciona report_id", options=report_ids, index=0)
        out_dir = st.text_input("output_dir (en backend)", value="out")

        c1, c2, c3 = st.columns(3)
        if c1.button("Exportar DOCX"):
            r = client.post(f"/projects/{project_id}/reports/export", {"report_id": sel, "format": "docx", "output_dir": out_dir})
            if r.ok:
                st.success("DOCX exportado.")
                st.json(r.data)
            else:
                st.error(f"Error exportando DOCX: {r.error}")
                if st.session_state.debug:
                    st.code(_pretty_json(r.data))

        if c2.button("Exportar PDF"):
            r = client.post(f"/projects/{project_id}/reports/export", {"report_id": sel, "format": "pdf", "output_dir": out_dir})
            if r.ok:
                st.success("PDF exportado.")
                st.json(r.data)
            else:
                st.error(f"Error exportando PDF: {r.error}")
                if st.session_state.debug:
                    st.code(_pretty_json(r.data))

        if c3.button("Exportar MD"):
            r = client.post(f"/projects/{project_id}/reports/export", {"report_id": sel, "format": "md", "output_dir": out_dir})
            if r.ok:
                st.success("MD exportado.")
                st.json(r.data)
            else:
                st.error(f"Error exportando MD: {r.error}")
                if st.session_state.debug:
                    st.code(_pretty_json(r.data))

        st.markdown("---")
        st.markdown("### Ver markdown (si está en cache de esta sesión)")
        rep = st.session_state.report_cache.get(sel)
        if rep:
            sections = rep.get("sections") if isinstance(rep, dict) else None
            if isinstance(sections, list):
                for s in sections:
                    if isinstance(s, dict):
                        st.markdown(f"#### {s.get('title')}")
                        st.markdown(s.get("markdown") or "")
            else:
                st.caption("Reporte cacheado pero sin secciones parseables.")
        else:
            st.caption("No tengo este reporte en cache. Genera uno en esta sesión para verlo aquí.")
    else:
        st.caption("Sin reportes para exportar.")

if st.session_state.debug:
    st.sidebar.divider()
    st.sidebar.markdown("### Debug: Session State")
    st.sidebar.code(_pretty_json({k: str(v)[:2000] for k, v in st.session_state.items()}))
