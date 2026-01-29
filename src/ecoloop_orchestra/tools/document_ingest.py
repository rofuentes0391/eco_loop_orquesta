from __future__ import annotations

import mimetypes
import time
from pathlib import Path
from typing import Any, Dict, Tuple

from ecoloop_orchestra.core.types import Artifact, ArtifactType, Citation, SourceType


SUPPORTED_EXTS = {".pdf", ".docx", ".txt"}


def _mk_ids() -> Tuple[str, str]:
    """
    Genera IDs que calzan con regex:
      - Artifact: a-\d{4,}
      - Citation: c-\d{4,}
    """
    ts = int(time.time() * 1000)
    return f"a-{ts}", f"c-{ts}"


def _safe_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".", " ") else "_" for ch in (name or "")).strip()
    safe = " ".join(safe.split())
    return safe[:140] if safe else "upload"


def _guess_mime(path: Path) -> str:
    mt, _ = mimetypes.guess_type(str(path))
    if mt:
        return mt
    ext = path.suffix.lower()
    if ext == ".pdf":
        return "application/pdf"
    if ext == ".docx":
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if ext == ".txt":
        return "text/plain"
    return "application/octet-stream"


def _read_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _read_docx(path: Path) -> str:
    from docx import Document  # python-docx

    doc = Document(str(path))
    parts = []
    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            parts.append(t)
    return "\n".join(parts).strip()


def _read_pdf(path: Path) -> str:
    """
    PDF text extraction (MVP):
    - Intenta `pypdf` (recomendado)
    - Si no existe, intenta `PyPDF2`
    """
    reader = None
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
    except Exception:
        try:
            from PyPDF2 import PdfReader  # type: ignore

            reader = PdfReader(str(path))
        except Exception as e:
            raise RuntimeError(
                "No hay librería para leer PDF. Instala una de estas:\n"
                "  - pip install pypdf\n"
                "  - pip install PyPDF2\n"
                f"Detalle: {e}"
            )

    parts = []
    for page in reader.pages:
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        txt = txt.strip()
        if txt:
            parts.append(txt)
    return "\n\n".join(parts).strip()


def document_ingest(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tool: document_ingest

    Lee un archivo (PDF/DOCX/TXT), extrae texto y genera:
    - un Artifact tipo "file" (texto extraído guardado como .txt)
    - una Citation tipo user_provided (apunta al archivo original)

    Params esperados:
    - path: str (obligatorio)
    - project_id: str (opcional, para decidir output_dir)
    - output_dir: str (opcional) -> default: data/uploads/<project_id>/_ingested
    - max_excerpt_chars: int (opcional) -> default: 1200

    Return dict:
    - artifact: Artifact (ruta al .txt generado)
    - citation: Citation
    - text_excerpt: str
    - text_len: int
    """
    raw_path = (params or {}).get("path")
    if not raw_path:
        raise ValueError("document_ingest requiere params['path']")

    src_path = Path(str(raw_path)).expanduser()
    if not src_path.exists() or not src_path.is_file():
        raise FileNotFoundError(f"No existe archivo para ingestión: {src_path}")

    ext = src_path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ValueError(f"Extensión no soportada para ingestión: {ext}. Soportadas: {sorted(SUPPORTED_EXTS)}")

    project_id = (params or {}).get("project_id") or "default"
    max_excerpt = int((params or {}).get("max_excerpt_chars") or 1200)

    out_dir = (params or {}).get("output_dir")
    if out_dir:
        out_base = Path(str(out_dir))
    else:
        out_base = Path("data") / "uploads" / str(project_id) / "_ingested"
    out_base.mkdir(parents=True, exist_ok=True)

    if ext == ".txt":
        text = _read_txt(src_path)
    elif ext == ".docx":
        text = _read_docx(src_path)
    else:
        text = _read_pdf(src_path)

    text = (text or "").strip()
    excerpt = text[:max_excerpt].strip()

    safe_stem = _safe_filename(src_path.stem)
    out_txt = out_base / f"{safe_stem}.extracted.txt"
    out_txt.write_text(text, encoding="utf-8", errors="replace")

    artifact_id, citation_id = _mk_ids()
    citation = Citation(
        citation_id=citation_id,
        source_type=SourceType.user_provided,
        title=src_path.name,
        reference=str(src_path),
        summary="Documento provisto por el usuario (ingestado a texto).",
        excerpt=excerpt,
        reliability="A",
        tags=["user_upload", "document_ingest"],
        metadata={
            "tool": "document_ingest",
            "original_path": str(src_path),
            "ingested_path": str(out_txt),
            "mime_type": _guess_mime(src_path),
        },
    )

    artifact = Artifact(
        artifact_id=artifact_id,
        artifact_type=ArtifactType.file,
        description=f"Texto extraído de {src_path.name}",
        mime_type="text/plain",
        filename=out_txt.name,
        path=str(out_txt),
        produced_by="document_ingest",
        citations=[citation],
        metadata={"project_id": str(project_id), "source_path": str(src_path), "text_len": len(text)},
    )

    return {
        "artifact": artifact,
        "citation": citation,
        "text_excerpt": excerpt,
        "text_len": len(text),
    }
