from __future__ import annotations

from pathlib import Path
from typing import List

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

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


def _escape_xml(s: str) -> str:
    """
    ReportLab Paragraph interpreta markup tipo XML (por ejemplo <b>).
    Si llega texto con <, > o &, puede romper el PDF.
    """
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_pdf(report_package: ReportPackage, output_dir: str = "out") -> str:
    """
    Exporta ReportPackage a PDF.
    Devuelve ruta del archivo generado.

    Render simple:
    - headings y párrafos a partir del markdown compuesto
    - soporta bloques de código ``` (render como Preformatted)
    """
    out_dir = _ensure_dir(output_dir)
    filename = f"{_sanitize_filename(report_package.title)}_{report_package.report_id}.pdf"
    out_path = out_dir / filename

    composed = compose_report(report_package)
    md = composed["full_markdown"]

    styles = getSampleStyleSheet()
    style_h1 = styles["Heading1"]
    style_h2 = styles["Heading2"]
    style_h3 = styles["Heading3"]
    style_p = styles["BodyText"]
    style_code = styles.get("Code", styles["BodyText"])

    story: List[object] = []

    in_code = False
    code_lines: List[str] = []

    for raw in md.splitlines():
        line = (raw or "").rstrip("\n")

        if line.strip().startswith("```"):
            if not in_code:
                in_code = True
                code_lines = []
            else:
                in_code = False
                block = "\n".join(code_lines)
                story.append(Preformatted(_escape_xml(block), style_code))
                story.append(Spacer(1, 0.25 * cm))
            continue

        if in_code:
            code_lines.append(line)
            continue

        t = (line or "").strip()
        if not t:
            story.append(Spacer(1, 0.25 * cm))
            continue

        if t.startswith("# "):
            story.append(Paragraph(_escape_xml(t[2:].strip()), style_h1))
            story.append(Spacer(1, 0.2 * cm))
            continue
        if t.startswith("## "):
            story.append(Paragraph(_escape_xml(t[3:].strip()), style_h2))
            story.append(Spacer(1, 0.15 * cm))
            continue
        if t.startswith("### "):
            story.append(Paragraph(_escape_xml(t[4:].strip()), style_h3))
            story.append(Spacer(1, 0.1 * cm))
            continue
        if t.startswith("- "):
            story.append(Paragraph(_escape_xml(f"• {t[2:].strip()}"), style_p))
            continue

        story.append(Paragraph(_escape_xml(t), style_p))

    if in_code and code_lines:
        block = "\n".join(code_lines)
        story.append(Preformatted(_escape_xml(block), style_code))

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    doc.build(story)
    return str(out_path)
