from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ecoloop_orchestra.core.types import Artifact, ArtifactType

TOOL_NAME = "layout_autolisp"


# -------------------------
# Helpers
# -------------------------
def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _mk_artifact_id() -> str:
    # Must match regex a-\d{4,}
    return f"a-{int(time.time())}"


def _ensure_dir(p: str) -> Path:
    path = Path(p)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _sanitize_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", " ") else "_" for ch in (name or "").strip())
    safe = safe.replace("  ", " ")
    return (safe[:120] if safe else "layout").strip().replace(" ", "_")


def _safe_float(x: Any, default: float) -> float:
    try:
        if x is None:
            return default
        return float(x)
    except Exception:
        return default


def _safe_int(x: Any, default: int) -> int:
    try:
        if x is None:
            return default
        return int(x)
    except Exception:
        return default


def _lsp_point(x: float, y: float, z: float = 0.0) -> str:
    # AutoLISP point list
    return f"(list {x:.3f} {y:.3f} {z:.3f})"


def _emit_header(project_id: str) -> str:
    return f""";; ------------------------------------------------------------
;; ECO LOOP ORQUESTA - Layout Base AutoLISP
;; Project: {project_id}
;; Generated: {_now_dt().isoformat().replace("+00:00", "Z")}
;; Tool: {TOOL_NAME}
;;
;; Cómo usar (AutoCAD):
;; 1) APPLOAD -> carga este .lsp
;; 2) En la línea de comandos: ECOLOOP_LAYOUT
;; ------------------------------------------------------------
"""


# -------------------------
# Main generator
# -------------------------
def build_layout_lsp(params: Dict[str, Any]) -> Artifact:
    """
    Genera un script AutoLISP (.lsp) para un layout base (MVP):
      - Crea capas (layers)
      - Dibuja borde de planta y grilla
      - Define bloques placeholder (equipos)
      - Inserta bloques en posiciones
      - Agrega cotas básicas (dimensiones) del rectángulo base

    Params esperados (opcionales, defaults aplican):
      - output_dir: str (default "out")
      - filename: str (opcional)
      - project_id: str (default "eco-loop")
      - units: str (solo etiqueta) (default "m")
      - origin_x, origin_y: float (default 0,0)
      - width: float (default 60.0)
      - height: float (default 30.0)
      - grid: float (default 5.0)
      - blocks: list[dict] opcional, ej:
          [{"name":"SHREDDER","x":10,"y":10,"w":4,"h":2,"layer":"EL-EQPM","rot":0,"scale":1}, ...]
        Si no viene, se usan defaults.

    Retorna Artifact con la ruta del .lsp generado.
    """
    params = dict(params or {})

    output_dir = str(params.get("output_dir") or "out")
    _ensure_dir(output_dir)

    project_id = str(params.get("project_id") or "eco-loop").strip()
    units = str(params.get("units") or "m").strip()

    ox = _safe_float(params.get("origin_x"), 0.0)
    oy = _safe_float(params.get("origin_y"), 0.0)

    width = _safe_float(params.get("width"), 60.0)
    height = _safe_float(params.get("height"), 30.0)
    grid = _safe_float(params.get("grid"), 5.0)

    width = max(1.0, width)
    height = max(1.0, height)
    grid = max(0.5, grid)

    filename = params.get("filename")
    if not filename:
        base = _sanitize_filename(f"layout_{project_id}")
        filename = f"{base}_{int(time.time())}.lsp"
    if not str(filename).lower().endswith(".lsp"):
        filename = f"{filename}.lsp"

    out_path = (Path(output_dir) / filename).resolve()

    # Default block plan (simple placeholders)
    default_blocks: List[Dict[str, Any]] = [
        {"name": "SHREDDER", "x": ox + 10.0, "y": oy + 10.0, "w": 4.0, "h": 2.5, "layer": "EL-EQPM", "rot": 0.0, "scale": 1.0},
        {"name": "CONVEYOR", "x": ox + 18.0, "y": oy + 10.0, "w": 8.0, "h": 1.5, "layer": "EL-EQPM", "rot": 0.0, "scale": 1.0},
        {"name": "MAG_SEPARATOR", "x": ox + 30.0, "y": oy + 10.0, "w": 4.0, "h": 2.5, "layer": "EL-EQPM", "rot": 0.0, "scale": 1.0},
        {"name": "STORAGE", "x": ox + 45.0, "y": oy + 8.0, "w": 10.0, "h": 8.0, "layer": "EL-EQPM", "rot": 0.0, "scale": 1.0},
        {"name": "OFFICE", "x": ox + 8.0, "y": oy + 22.0, "w": 8.0, "h": 5.0, "layer": "EL-AREA", "rot": 0.0, "scale": 1.0},
    ]

    blocks: List[Dict[str, Any]] = params.get("blocks") if isinstance(params.get("blocks"), list) else default_blocks

    # Layers (name -> (color, linetype))
    layers = params.get("layers")
    if not isinstance(layers, dict):
        layers = {
            "EL-AXIS": {"color": 8, "linetype": "CENTER"},
            "EL-WALL": {"color": 7, "linetype": "CONTINUOUS"},
            "EL-AREA": {"color": 140, "linetype": "CONTINUOUS"},
            "EL-EQPM": {"color": 1, "linetype": "CONTINUOUS"},
            "EL-DIMS": {"color": 3, "linetype": "CONTINUOUS"},
            "EL-TEXT": {"color": 2, "linetype": "CONTINUOUS"},
        }

    # -------------------------
    # Build LISP script content
    # -------------------------
    p0 = _lsp_point(ox, oy)
    p1 = _lsp_point(ox + width, oy + height)

    # Dimensions location offsets (a bit outside the rectangle)
    dim_off = max(2.0, min(width, height) * 0.05)
    dim_loc_h = _lsp_point(ox + width / 2.0, oy - dim_off)
    dim_loc_v = _lsp_point(ox - dim_off, oy + height / 2.0)

    # Note positions
    note_pt = _lsp_point(ox + 1.0, oy + height + 1.5)

    # Emit layers definition
    layer_lines: List[str] = []
    for lname, spec in layers.items():
        color = _safe_int(spec.get("color"), 7)
        ltype = str(spec.get("linetype") or "CONTINUOUS")
        layer_lines.append(f'  (_el_makelayer "{lname}" {color} "{ltype}")')

    # Emit block definitions + inserts
    # We will define each block using entmake (block record + rectangle + text + endblk)
    block_def_lines: List[str] = []
    block_ins_lines: List[str] = []
    for b in blocks:
        name = str(b.get("name") or "BLOCK").strip().upper().replace(" ", "_")
        bx = _safe_float(b.get("x"), ox + width / 2.0)
        by = _safe_float(b.get("y"), oy + height / 2.0)
        bw = max(0.5, _safe_float(b.get("w"), 3.0))
        bh = max(0.5, _safe_float(b.get("h"), 2.0))
        rot = _safe_float(b.get("rot"), 0.0)
        scale = max(0.1, _safe_float(b.get("scale"), 1.0))
        layer = str(b.get("layer") or "EL-EQPM")

        block_def_lines.append(f'  (_el_define_block "{name}" {bw:.3f} {bh:.3f})')
        block_ins_lines.append(
            f'  (_el_insert_block "{name}" {_lsp_point(bx, by)} {scale:.3f} {rot:.3f} "{layer}")'
        )

    lsp = []
    lsp.append(_emit_header(project_id))

    lsp.append(f'(defun _el_print (msg) (princ (strcat "\\n[ECOLOOP] " msg)))\n')

    # Layer creation helper
    lsp.append(
        """
(defun _el_load_linetype (lt /)
  ;; Try to load linetype from acad.lin (ignore errors)
  (if (and lt (/= lt "") (not (tblsearch "LTYPE" lt)))
    (progn
      (command "_.-LINETYPE" "L" lt "acad.lin" "")
    )
  )
)
"""
    )

    lsp.append(
        """
(defun _el_makelayer (name color ltype /)
  ;; Creates layer if not exists, sets color and linetype (best effort).
  (if (not (tblsearch "LAYER" name))
    (command "_.-LAYER" "M" name "")
  )
  (command "_.-LAYER" "C" (itoa color) name "")
  (_el_load_linetype ltype)
  (if (and ltype (/= ltype ""))
    (command "_.-LAYER" "LT" ltype name "")
  )
)
"""
    )

    # Block definition helper via entmake
    lsp.append(
        r"""
(defun _el_define_block (bname bw bh /)
  ;; Defines a placeholder block: a rectangle + centered text
  ;; Safe re-define: if block exists, do nothing.
  (if (tblsearch "BLOCK" bname)
    (progn (_el_print (strcat "Block exists: " bname)))
    (progn
      (_el_print (strcat "Defining block: " bname))

      ;; Begin BLOCK
      (entmake (list
        (cons 0 "BLOCK")
        (cons 2 bname)
        (cons 70 0)
        (cons 10 (list 0.0 0.0 0.0))
      ))

      ;; Rectangle as LWPOLYLINE on EL-EQPM
      (entmake (list
        (cons 0 "LWPOLYLINE")
        (cons 8 "EL-EQPM")
        (cons 90 4)
        (cons 70 1)
        (cons 10 (list 0.0 0.0))
        (cons 10 (list bw 0.0))
        (cons 10 (list bw bh))
        (cons 10 (list 0.0 bh))
      ))

      ;; Center text on EL-TEXT
      (entmake (list
        (cons 0 "TEXT")
        (cons 8 "EL-TEXT")
        (cons 10 (list (/ bw 2.0) (/ bh 2.0) 0.0))
        (cons 11 (list (/ bw 2.0) (/ bh 2.0) 0.0))
        (cons 40 (max 0.25 (/ (min bw bh) 4.0)))
        (cons 1 bname)
        (cons 50 0.0)
        (cons 72 1) ;; center
        (cons 73 2) ;; middle
      ))

      ;; End block
      (entmake (list (cons 0 "ENDBLK")))
    )
  )
)
"""
    )

    # Insert block helper (with layer selection)
    lsp.append(
        """
(defun _el_insert_block (bname pt sc rot layer /)
  ;; Inserts a block at pt, with scale sc, rotation rot, then moves it to the given layer
  (if (not (tblsearch "BLOCK" bname))
    (_el_print (strcat "Block missing, cannot insert: " bname))
    (progn
      (setvar "CLAYER" layer)
      (command "_.-INSERT" bname pt sc sc rot)
    )
  )
)
"""
    )

    # Draw base rectangle and grid
    lsp.append(
        f"""
(defun _el_draw_boundary_and_grid (p0 p1 grid / x y x0 y0 x1 y1)
  (setq x0 (car p0))
  (setq y0 (cadr p0))
  (setq x1 (car p1))
  (setq y1 (cadr p1))

  (_el_print "Drawing boundary rectangle...")
  (setvar "CLAYER" "EL-WALL")
  (command "_.RECTANG" (list x0 y0) (list x1 y1))

  (_el_print "Drawing grid...")
  (setvar "CLAYER" "EL-AXIS")

  (setq x x0)
  (while (<= x x1)
    (command "_.LINE" (list x y0) (list x y1) "")
    (setq x (+ x grid))
  )

  (setq y y0)
  (while (<= y y1)
    (command "_.LINE" (list x0 y) (list x1 y) "")
    (setq y (+ y grid))
  )
)
"""
    )

    # Dimensions
    lsp.append(
        f"""
(defun _el_add_basic_dims (p0 p1 dimLocH dimLocV /)
  (_el_print "Adding basic dimensions...")
  (setvar "CLAYER" "EL-DIMS")

  ;; Horizontal dimension (bottom)
  (command "_.DIMLINEAR" p0 (list (car p1) (cadr p0)) dimLocH)

  ;; Vertical dimension (left)
  (command "_.DIMLINEAR" p0 (list (car p0) (cadr p1)) dimLocV)
)
"""
    )

    # Notes / title block placeholder
    lsp.append(
        f"""
(defun _el_add_notes (pt projectId units /)
  (_el_print "Adding notes...")
  (setvar "CLAYER" "EL-TEXT")
  (command "_.TEXT" pt 1.0 0.0 (strcat "ECO LOOP - Layout base (" units ") - " projectId))
)
"""
    )

    # Main command
    lsp.append(
        f"""
(defun c:ECOLOOP_LAYOUT ( / p0 p1 grid dimLocH dimLocV)
  (setq p0 {p0})
  (setq p1 {p1})
  (setq grid {grid:.3f})

  (setq dimLocH {dim_loc_h})
  (setq dimLocV {dim_loc_v})

  (_el_print "Starting layout generation...")

  ;; Create layers
{chr(10).join(layer_lines)}

  ;; Draw boundary + grid
  (_el_draw_boundary_and_grid p0 p1 grid)

  ;; Define blocks
{chr(10).join(block_def_lines)}

  ;; Insert blocks
{chr(10).join(block_ins_lines)}

  ;; Dimensions
  (_el_add_basic_dims p0 p1 dimLocH dimLocV)

  ;; Notes/title
  (_el_add_notes {note_pt} "{project_id}" "{units}")

  (_el_print "Done.")
  (princ)
)
"""
    )

    lsp.append("\n(princ)\n")

    # Write file
    out_path.write_text("".join(lsp), encoding="utf-8")

    return Artifact(
        artifact_id=_mk_artifact_id(),
        artifact_type=ArtifactType.file,
        created_at=_now_dt(),
        description="Script AutoLISP (.lsp) para layout base (capas, bloques placeholder, cotas)",
        mime_type="text/plain",
        filename=out_path.name,
        path=str(out_path),
        produced_by="layout_autolisp.build_layout_lsp",
        citations=[],
        metadata={
            "tool_name": TOOL_NAME,
            "project_id": project_id,
            "units": units,
            "origin": {"x": ox, "y": oy},
            "width": width,
            "height": height,
            "grid": grid,
            "block_count": len(blocks),
            "note": "Bloques son placeholders (rectángulo + texto). Ajusta posiciones/medidas según diseño real.",
        },
    )


# Optional adapter for ToolRegistry usage (callable that returns JSON-serializable dict)
def tool_call(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Adapter para ToolRegistry.call("layout_autolisp", payload)
    Retorna dict serializable.
    """
    art = build_layout_lsp(payload)
    return {"artifact": art.model_dump()}
