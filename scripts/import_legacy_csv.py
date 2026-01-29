from __future__ import annotations

import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ecoloop_orchestra.core.types import BitacoraRow, EventType, Tag, Task, TaskStatus, TaskType, Priority
from ecoloop_orchestra.data.sqlite_repo import SQLiteRepo


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _dt_to_iso_z(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_date_any(s: str) -> datetime:
    """
    Parser tolerante:
    - ISO-8601
    - YYYY-MM-DD
    - DD/MM/YYYY
    - DD-MM-YYYY
    """
    s = (s or "").strip()
    if not s:
        return _now_dt()

    # Normalizar Z
    if s.endswith("Z"):
        s = s.replace("Z", "+00:00")

    # ISO directo
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass

    # Formatos comunes
    fmts = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
    ]
    for f in fmts:
        try:
            dt = datetime.strptime(s, f)
            dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            continue

    return _now_dt()


def _split_impacto_detectado(s: str) -> List[str]:
    s = (s or "").strip()
    if not s:
        return []
    # separadores comunes: coma, punto y coma, barra
    parts: List[str] = []
    for chunk in s.replace(";", ",").replace("|", ",").split(","):
        c = chunk.strip()
        if c:
            parts.append(c)
    return parts


def _norm_event_type(s: str) -> str:
    s = (s or "").strip().upper()
    s = s.replace(" ", "_")
    s = s.replace("-", "_")
    if s == "NO-CONFORMIDAD":
        s = "NO_CONFORMIDAD"
    return s or "HALLAZGO"


def _norm_tag(s: str) -> str:
    s = (s or "").strip().upper()
    # tolerancias
    if s == "DISENO":
        s = "DISEÑO"
    if s == "TECNOLOGÍA":
        s = "TECNOLOGIA"
    return s or "ESTRATEGIA"


def _norm_status(s: str) -> str:
    s = (s or "").strip().upper()
    if s in {"DONE", "COMPLETO", "COMPLETADO", "CERRADO", "CERRADA"}:
        return "COMPLETADA"
    if s in {"PENDIENTE", "OPEN", "ABIERTO", "ABIERTA"}:
        return "PENDIENTE"
    return "PENDIENTE"


def _norm_priority(s: str) -> str:
    s = (s or "").strip().upper()
    if s in {"HIGH", "ALTA"}:
        return "ALTA"
    if s in {"LOW", "BAJA"}:
        return "BAJA"
    if s in {"MEDIA", "MEDIUM"}:
        return "MEDIA"
    return "MEDIA"


def _norm_task_type(s: str) -> str:
    s = (s or "").strip().upper()
    if s in {"EJECUCION", "EJECUCIÓN"}:
        return "EJECUCION"
    if s in {"INVESTIGACION", "INVESTIGACIÓN"}:
        return "INVESTIGACION"
    if s in {"CORRECCION_QA", "CORRECCIÓN_QA", "QA"}:
        return "CORRECCION_QA"
    return "INVESTIGACION"


def import_bitacora(repo: SQLiteRepo, project_id: str, csv_path: Path) -> int:
    if not csv_path.exists():
        print(f"[WARN] No existe bitácora CSV: {csv_path}")
        return 0

    imported = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        base = int(time.time())
        for i, row in enumerate(reader, start=1):
            # columnas esperadas legado:
            # FECHA, TIPO, TAG, DESCRIPCION, RESPONSABLE, IMPACTO_DETECTADO
            fecha = _parse_date_any(row.get("FECHA", "") or row.get("fecha", ""))
            tipo = _norm_event_type(row.get("TIPO", "") or row.get("tipo", ""))
            tag = _norm_tag(row.get("TAG", "") or row.get("tag", ""))
            desc = (row.get("DESCRIPCION", "") or row.get("descripcion", "") or "").strip()
            resp = (row.get("RESPONSABLE", "") or row.get("responsable", "") or "").strip() or "UNKNOWN"
            impacto_det = _split_impacto_detectado(row.get("IMPACTO_DETECTADO", "") or row.get("impacto_detectado", ""))

            if len(desc) < 3:
                # saltar filas vacías
                continue

            bit = BitacoraRow(
                row_id=f"b-{base}-{i:04d}",
                project_id=project_id,
                fecha=fecha,
                tipo=EventType(tipo),
                tag=Tag(tag),
                descripcion=desc,
                responsable=resp,
                impacto_detectado=impacto_det,
                metadata={
                    "import_source": "legacy_csv",
                    "import_file": str(csv_path),
                    "import_row": i,
                    "raw": {k: v for k, v in row.items() if k and v},
                },
            )
            repo.create_bitacora_row(bit)
            imported += 1

    print(f"[OK] Bitácora importada: {imported} filas")
    return imported


def import_dependencias(repo: SQLiteRepo, project_id: str, csv_path: Path) -> int:
    if not csv_path.exists():
        print(f"[WARN] No existe dependencias CSV: {csv_path}")
        return 0

    imported = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        base = int(time.time())
        for i, row in enumerate(reader, start=1):
            # columnas esperadas legado:
            # ID, FECHA_CREACION, DE_ENTIDAD, A_ENTIDAD, ENTREGABLE, TIPO_TAREA, PRIORIDAD, ESTADO
            task_id = (row.get("ID", "") or row.get("id", "") or "").strip() or f"t-{base}-{i:04d}"
            created_at = _parse_date_any(row.get("FECHA_CREACION", "") or row.get("created_at", "") or row.get("fecha_creacion", ""))
            de_entidad = (row.get("DE_ENTIDAD", "") or row.get("de_entidad", "") or "").strip() or "UNKNOWN"
            a_entidad = (row.get("A_ENTIDAD", "") or row.get("a_entidad", "") or "").strip() or "UNKNOWN"
            entregable = (row.get("ENTREGABLE", "") or row.get("entregable", "") or "").strip()

            if len(entregable) < 3:
                continue

            tipo_tarea = _norm_task_type(row.get("TIPO_TAREA", "") or row.get("tipo_tarea", ""))
            prioridad = _norm_priority(row.get("PRIORIDAD", "") or row.get("prioridad", ""))
            estado = _norm_status(row.get("ESTADO", "") or row.get("estado", ""))

            # tags opcionales si existen
            tags_raw = (row.get("TAGS", "") or row.get("tags", "") or row.get("TAG", "") or "").strip()
            tags_list: List[Tag] = []
            if tags_raw:
                for part in tags_raw.replace(";", ",").split(","):
                    p = _norm_tag(part)
                    try:
                        tags_list.append(Tag(p))
                    except Exception:
                        continue

            task = Task(
                task_id=task_id,
                project_id=project_id,
                created_at=created_at,
                updated_at=None,
                de_entidad=de_entidad,
                a_entidad=a_entidad,
                entregable=entregable,
                tipo_tarea=TaskType(tipo_tarea),
                prioridad=Priority(prioridad),
                estado=TaskStatus(estado),
                tags=tags_list,
                notes=None,
                linked_event_id=None,
                due_at=None,
                metadata={
                    "import_source": "legacy_csv",
                    "import_file": str(csv_path),
                    "import_row": i,
                    "raw": {k: v for k, v in row.items() if k and v},
                },
            )
            repo.create_task(task)
            imported += 1

    print(f"[OK] Dependencias importadas: {imported} filas")
    return imported


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa CSV legado a SQLite (eco_loop_orquesta).")
    parser.add_argument("--db", default="data/ecoloop.db", help="Ruta DB SQLite (default: data/ecoloop.db)")
    parser.add_argument("--project-id", default="eco-loop", help="project_id a asignar (default: eco-loop)")

    parser.add_argument("--bitacora", default="eco_loop_bitacora.csv", help="Ruta a eco_loop_bitacora.csv")
    parser.add_argument("--dependencias", default="eco_loop_dependencias.csv", help="Ruta a eco_loop_dependencias.csv")

    args = parser.parse_args()

    repo = SQLiteRepo(args.db)
    try:
        import_bitacora(repo, args.project_id, Path(args.bitacora))
        import_dependencias(repo, args.project_id, Path(args.dependencias))
        print("[INFO] Estado repo:", repo.info())
    finally:
        repo.close()


if __name__ == "__main__":
    main()
