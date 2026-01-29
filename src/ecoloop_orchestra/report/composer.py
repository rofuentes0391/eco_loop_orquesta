from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from ecoloop_orchestra.core.types import Citation, Claim, ReportPackage, ReportSection
from ecoloop_orchestra.report.templates import merge_with_template


@dataclass(frozen=True)
class ComposedReport:
    sections_md: Dict[str, str]
    full_markdown: str
    citation_index: Dict[str, int]  # citation_id -> n


def _build_citation_index(citations: List[Citation]) -> Dict[str, int]:
    """
    Índice estable: orden por citation_id (c-0001, c-0002, ...).
    Esto hace que la numeración no "salte" entre corridas.
    """
    sorted_cits = sorted(citations, key=lambda c: c.citation_id)
    return {c.citation_id: i + 1 for i, c in enumerate(sorted_cits)}


def _render_claims_block(claims: List[Claim], cite_idx: Dict[str, int]) -> str:
    if not claims:
        return "_(Sin claims detectados en esta sección)_\n"

    lines: List[str] = []
    for clm in claims:
        nums: List[int] = []
        for cid in clm.citation_ids:
            n = cite_idx.get(cid)
            if n is not None:
                nums.append(n)

        nums = sorted(set(nums))
        suffix = "".join([f"[{n}]" for n in nums]) if nums else ""
        lines.append(f"- {clm.text} _(confianza: {clm.confidence.value})_ {suffix}".rstrip())

    return "\n".join(lines) + "\n"


def _render_references(citations: List[Citation], cite_idx: Dict[str, int]) -> str:
    if not citations:
        return "_(Sin referencias)_\n"

    sorted_cits = sorted(citations, key=lambda c: cite_idx.get(c.citation_id, 10**9))
    lines: List[str] = []
    for c in sorted_cits:
        n = cite_idx.get(c.citation_id)
        n_txt = f"[{n}]" if n is not None else "[?]"
        title = (c.title or "").strip() or "(sin título)"
        ref = (c.reference or "").strip() or "(sin referencia)"
        src = c.source_type.value
        rel = c.reliability or ""
        rel_txt = f" (reliability: {rel})" if rel else ""
        lines.append(f"- {n_txt} **{title}** — {ref} _(source: {src})_{rel_txt}")

    return "\n".join(lines) + "\n"


def _confidence_summary(sections: List[ReportSection]) -> Tuple[Dict[str, int], Dict[str, List[str]]]:
    counts = {"ALTA": 0, "MEDIA": 0, "BAJA": 0, "N/A": 0}
    assumptions_by_section: Dict[str, List[str]] = {}

    for s in sections:
        if s.confidence is None:
            counts["N/A"] += 1
        else:
            counts[s.confidence.value] += 1

        if s.assumptions:
            assumptions_by_section[s.section_id] = list(s.assumptions)

    return counts, assumptions_by_section


def compose_report(report_package: ReportPackage) -> Dict[str, str]:
    """
    Compone el informe a Markdown.

    Devuelve:
    - "sections": {section_id: markdown}
    - "full_markdown": markdown completo
    """
    sections = merge_with_template(report_package)

    all_citations_map: Dict[str, Citation] = {c.citation_id: c for c in report_package.citations}
    for s in sections:
        for c in s.citations:
            all_citations_map[c.citation_id] = c
        for a in s.artifacts:
            for c in a.citations:
                all_citations_map[c.citation_id] = c

    all_citations = list(all_citations_map.values())
    cite_idx = _build_citation_index(all_citations)

    out_sections: Dict[str, str] = {}
    full: List[str] = []
    full.append(f"# {report_package.title}")
    full.append("")

    for s in sections:
        full.append(f"## {s.title}")
        full.append((s.markdown or "").strip())
        full.append("")

        if s.claims or s.metadata.get("placeholder", False):
            full.append("### Claims y evidencias")
            full.append(_render_claims_block(s.claims, cite_idx).strip())
            full.append("")

        if s.assumptions:
            full.append("### Supuestos activos")
            for a in s.assumptions:
                full.append(f"- {a}")
            full.append("")

        indiv: List[str] = []
        indiv.append(f"## {s.title}")
        indiv.append((s.markdown or "").strip())
        indiv.append("")

        if s.claims or s.metadata.get("placeholder", False):
            indiv.append("### Claims y evidencias")
            indiv.append(_render_claims_block(s.claims, cite_idx).strip())
            indiv.append("")

        if s.assumptions:
            indiv.append("### Supuestos activos")
            for a in s.assumptions:
                indiv.append(f"- {a}")
            indiv.append("")

        out_sections[s.section_id] = "\n".join(indiv).strip() + "\n"

    counts, assumptions_by_section = _confidence_summary(sections)
    full.append("## Evidencias y Confianza")
    full.append("")
    full.append("### Confianza por sección (conteo)")
    full.append(f"- ALTA: {counts['ALTA']}")
    full.append(f"- MEDIA: {counts['MEDIA']}")
    full.append(f"- BAJA: {counts['BAJA']}")
    full.append(f"- N/A: {counts['N/A']}")
    full.append("")

    if assumptions_by_section:
        full.append("### Supuestos activos por sección")
        for sec_id, items in assumptions_by_section.items():
            full.append(f"- **{sec_id}**:")
            for it in items[:10]:
                full.append(f"  - {it}")
            if len(items) > 10:
                full.append("  - ...(más supuestos)")
        full.append("")
    else:
        full.append("_(Sin supuestos activos registrados)_")
        full.append("")

    full.append("## Referencias")
    full.append(_render_references(all_citations, cite_idx).strip())
    full.append("")

    return {
        "sections": out_sections,
        "full_markdown": "\n".join(full).strip() + "\n",
    }
