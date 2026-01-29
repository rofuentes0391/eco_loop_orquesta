from __future__ import annotations

from pathlib import Path

from docx import Document

from ecoloop_orchestra.core.types import ReportPackage
from ecoloop_orchestra.report.composer import compose_report


def _ensure_dir(path: str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _sanitize_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", " ") else "_" for ch in (name or "")).strip()
    safe = " ".join(safe.split())
    return safe[:120] if safe else "informe"


def _add_markdown_line(doc: Document, line: str) -> None:
    """
    Parser MUY simple de Markdown:
    - '# ' -> heading 0 (título)
    - '## ' -> heading 1
    - '### ' -> heading 2
    - '- ' -> bullet
    - lo demás -> párrafo

    Importante:
    - Si el estilo "List Bullet" no existe, cae a párrafo normal con "• ".
    """
    line = (line or "").rstrip()
    if not line.strip():
        doc.add_paragraph("")
        return

    if line.startswith("# "):
        doc.add_heading(line[2:].strip(), level=0)
        return
    if line.startswith("## "):
        doc.add_heading(line[3:].strip(), level=1)
        return
    if line.startswith("### "):
        doc.add_heading(line[4:].strip(), level=2)
        return
    if line.startswith("- "):
        text = line[2:].strip()
        try:
            doc.add_paragraph(text, style="List Bullet")
        except KeyError:
            doc.add_paragraph(f"• {text}")
        return

    doc.add_paragraph(line)


def export_docx(report_package: ReportPackage, output_dir: str = "out") -> str:
    """
    Exporta ReportPackage a DOCX.
    Devuelve ruta del archivo generado.
    """
    out_dir = _ensure_dir(output_dir)

    composed = compose_report(report_package)
    md = composed["full_markdown"]

    filename = f"{_sanitize_filename(report_package.title)}_{report_package.report_id}.docx"
    out_path = out_dir / filename

    doc = Document()
    for line in md.splitlines():
        _add_markdown_line(doc, line)

    doc.save(str(out_path))
    return str(out_path)
