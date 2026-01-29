from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from ecoloop_orchestra.core.types import ReportPackage, ReportSection


@dataclass(frozen=True)
class SectionTemplate:
    section_id: str
    title: str
    placeholder_md: str


# Plantilla basada en docs/REPORT_TEMPLATE.md (versión MVP)
DEFAULT_SECTION_TEMPLATES: List[SectionTemplate] = [
    SectionTemplate(
        section_id="sec-portada",
        title="Portada",
        placeholder_md=(
            "- Proyecto: {{project_id}}\n"
            "- Título: {{title}}\n"
            "- Fecha: {{created_at}}\n"
            "- Versión: {{version}}\n"
        ),
    ),
    SectionTemplate(
        section_id="sec-control-versiones",
        title="Control de versiones (Caja Negra)",
        placeholder_md=(
            "_Placeholder: aquí se listan decisiones/cambios/hitos/auditorías relevantes._\n"
        ),
    ),
    SectionTemplate(
        section_id="sec-resumen",
        title="Resumen ejecutivo",
        placeholder_md="_Placeholder resumen ejecutivo._\n",
    ),
    SectionTemplate(
        section_id="sec-objetivo",
        title="Objetivo, alcance y supuestos",
        placeholder_md=(
            "## Objetivo\n"
            "{{objective}}\n\n"
            "## Alcance\n"
            "{{scope}}\n\n"
            "## Supuestos\n"
            "- _Placeholder supuestos._\n"
        ),
    ),
    SectionTemplate(
        section_id="sec-estrategia",
        title="Modelo de negocio y estrategia comercial",
        placeholder_md="_Placeholder estrategia/comercial._\n",
    ),
    SectionTemplate(
        section_id="sec-proceso",
        title="Proceso y tecnología",
        placeholder_md="_Placeholder proceso/tecnología (incluye diagrama de flujo si aplica)._\n",
    ),
    SectionTemplate(
        section_id="sec-balances",
        title="Capacidad y balances (masa/energía)",
        placeholder_md="_Placeholder balances._\n",
    ),
    SectionTemplate(
        section_id="sec-diseno",
        title="Diseño de planta y layout",
        placeholder_md="_Placeholder layout y criterios._\n",
    ),
    SectionTemplate(
        section_id="sec-infraestructura",
        title="Infraestructura (eléctrica, HVAC, servicios)",
        placeholder_md="_Placeholder infraestructura._\n",
    ),
    SectionTemplate(
        section_id="sec-hsec",
        title="HSEC — Prevención de riesgos (APR)",
        placeholder_md="_Placeholder HSEC (IPER/DS 594 checklist)._\n",
    ),
    SectionTemplate(
        section_id="sec-ambiental",
        title="Ambiental y normativa (ENV)",
        placeholder_md="_Placeholder ambiental/normativa (Ley 19.300 / permisos / RCA si aplica)._\n",
    ),
    SectionTemplate(
        section_id="sec-plan",
        title="Plan de implementación",
        placeholder_md="_Placeholder plan/carta Gantt/hitos/ruta crítica._\n",
    ),
    SectionTemplate(
        section_id="sec-finanzas",
        title="Presupuesto y evaluación financiera (CFO)",
        placeholder_md="_Placeholder CAPEX/OPEX/VAN/TIR/sensibilidades._\n",
    ),
    SectionTemplate(
        section_id="sec-riesgos",
        title="Riesgos y mitigaciones (QA Gate)",
        placeholder_md="_Placeholder riesgos y mitigaciones._\n",
    ),
    SectionTemplate(
        section_id="sec-next",
        title="Próximos pasos",
        placeholder_md="_Placeholder checklist próximos pasos._\n",
    ),
    SectionTemplate(
        section_id="sec-anexos",
        title="Anexos",
        placeholder_md="_Placeholder anexos (tablas, cálculos, artefactos)._ \n",
    ),
]


def template_order() -> List[str]:
    return [t.section_id for t in DEFAULT_SECTION_TEMPLATES]


def merge_with_template(report: ReportPackage) -> List[ReportSection]:
    """
    Reordena secciones del ReportPackage según plantilla y agrega placeholders faltantes.

    - Si una sección ya existe en report.sections, se usa tal cual.
    - Si falta, se crea con placeholder.
    """
    by_id: Dict[str, ReportSection] = {s.section_id: s for s in report.sections}

    merged: List[ReportSection] = []
    for tmpl in DEFAULT_SECTION_TEMPLATES:
        if tmpl.section_id in by_id:
            merged.append(by_id[tmpl.section_id])
        else:
            merged.append(
                ReportSection(
                    section_id=tmpl.section_id,
                    title=tmpl.title,
                    markdown=tmpl.placeholder_md,
                    claims=[],
                    citations=[],
                    artifacts=[],
                    confidence=None,
                    assumptions=[],
                    metadata={"placeholder": True},
                )
            )

    # Agregar cualquier sección extra no prevista por plantilla al final
    extras = [s for s in report.sections if s.section_id not in set(template_order())]
    merged.extend(extras)
    return merged


def render_template_markdown(report: ReportPackage, version: str = "v0") -> str:
    """
    Renderiza un markdown base de la plantilla, sin usar report.sections.
    Útil si quieres generar un "esqueleto" inicial.
    """
    md: List[str] = []
    md.append(f"# {report.title}")
    md.append("")
    for tmpl in DEFAULT_SECTION_TEMPLATES:
        md.append(f"## {tmpl.title}")
        md.append(
            tmpl.placeholder_md
            .replace("{{project_id}}", report.project_id)
            .replace("{{title}}", report.title)
            .replace("{{created_at}}", report.created_at.isoformat().replace("+00:00", "Z"))
            .replace("{{version}}", version)
            .replace("{{objective}}", report.metadata.get("objective", ""))
            .replace("{{scope}}", report.metadata.get("scope", ""))
        )
        md.append("")
    return "\n".join(md).strip() + "\n"
