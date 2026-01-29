from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, TypedDict, Union

from ecoloop_orchestra.core.types import (
    AgentId,
    Confidence,
    ReportPackage,
    Severity,
    Tag,
)


class Conflict(TypedDict, total=False):
    """
    Estructura flexible para conflictos.
    (MVP: el orquestador puede pasar dicts simples con domain/message/severity/raised_by)
    """
    domain: str              # ej: "HSEC", "AMBIENTAL", "LEGAL", "FINANZAS", "EVIDENCIA"
    message: str
    severity: str            # ej: "ALTO", "MEDIO", "BAJO"
    raised_by: str           # ej: "APR", "ENV", "QA", "LEG", "CFO"
    evidence_missing: bool
    requires_veto: bool


def _norm_str(x: Any) -> str:
    return str(x).strip().upper()


def _tags_to_str(tags: Sequence[Union[Tag, str]]) -> List[str]:
    out: List[str] = []
    for t in tags:
        if isinstance(t, Tag):
            out.append(t.value)
        else:
            s = _norm_str(t)
            if s == "DISENO":
                s = "DISEÑO"
            out.append(s)
    return out


def _severity_to_str(sev: Union[Severity, str]) -> str:
    return sev.value if isinstance(sev, Severity) else _norm_str(sev)


def apply_tie_breakers(conflicts: Sequence[Conflict]) -> Dict[str, Any]:
    """
    Aplica reglas de desempate/veto según AGENT_MANUAL:

    1) Seguridad/HSEC -> APR veta (veto absoluto)
    2) Ambiental/Normativa -> ENV veta (veto absoluto)
    3) Legal -> LEG define mínimos no negociables (condiciones)
    4) Duda/contradicción/evidencia -> QA exige evidencia (QA_REQUIRED)
    5) Empate operativo/financiero -> CFO define criterio (RESOLVED_BY_CFO)

    Retorna dict "resolution" estable para log/uso por orquestador.
    """
    if not conflicts:
        return {
            "status": "NO_CONFLICTS",
            "decider": "ORCHESTRATOR",
            "reason": "No se reportaron conflictos.",
            "conditions": [],
        }

    domains = [_norm_str(c.get("domain", "")) for c in conflicts]
    messages = " | ".join([str(c.get("message", "")) for c in conflicts]).lower()

    # Detectores
    is_hsec = any(d in {"HSEC", "SEGURIDAD", "SAFETY"} for d in domains) or ("ds 594" in messages) or ("hsec" in messages)
    is_env = any(d in {"AMBIENTAL", "ENV", "NORMATIVA"} for d in domains) or ("ley 19.300" in messages) or ("rca" in messages)
    is_legal = any(d in {"LEGAL", "CONTRATO", "JURIDICO", "JURÍDICO"} for d in domains)
    is_evidence = any(d in {"EVIDENCIA", "INCERTIDUMBRE", "QA"} for d in domains) or any(bool(c.get("evidence_missing")) for c in conflicts)

    # 1) APR veto
    if is_hsec or any(_norm_str(c.get("raised_by", "")) == "APR" and bool(c.get("requires_veto")) for c in conflicts):
        return {
            "status": "VETO",
            "decider": "APR",
            "reason": "Conflicto HSEC/seguridad detectado. APR tiene poder de veto absoluto.",
            "conditions": [
                "No avanzar a implementación hasta cerrar controles críticos HSEC.",
                "Completar IPER / controles de seguridad aplicables (ej. DS 594 si corresponde) y evidencias.",
            ],
            "conflicts": list(conflicts),
        }

    # 2) ENV veto
    if is_env or any(_norm_str(c.get("raised_by", "")) == "ENV" and bool(c.get("requires_veto")) for c in conflicts):
        return {
            "status": "VETO",
            "decider": "ENV",
            "reason": "Conflicto ambiental/normativo detectado. ENV tiene poder de veto absoluto.",
            "conditions": [
                "No avanzar hasta validar permisos/cumplimiento ambiental aplicable.",
                "Adjuntar evidencia oficial o criterios normativos citados (si aplica).",
            ],
            "conflicts": list(conflicts),
        }

    # 3) LEG condiciones mínimas
    if is_legal or any(_norm_str(c.get("raised_by", "")) == "LEG" for c in conflicts):
        return {
            "status": "CONDITIONAL_APPROVAL",
            "decider": "LEG",
            "reason": "Riesgo legal/contractual detectado. LEG define mínimos no negociables.",
            "conditions": [
                "Definir alcance contractual por escrito.",
                "Asegurar cláusulas: responsabilidad, confidencialidad, PI, garantías y plazos.",
            ],
            "conflicts": list(conflicts),
        }

    # 4) QA Gate por evidencia/duda
    if is_evidence or any(_norm_str(c.get("raised_by", "")) == "QA" for c in conflicts):
        return {
            "status": "QA_REQUIRED",
            "decider": "QA",
            "reason": "Dudas de veracidad/inconsistencias o falta de evidencia. QA Gate requerido.",
            "conditions": [
                "Aportar fuentes/citas para claims críticos (costos, normativa, capacidad, seguridad).",
                "Marcar supuestos explícitos con confianza BAJA cuando no haya evidencia.",
            ],
            "conflicts": list(conflicts),
        }

    # 5) Si aparece finanzas/presupuesto: CFO
    if any(d in {"FINANZAS", "PRESUPUESTO", "COSTOS", "CAPEX", "OPEX"} for d in domains) or any(_norm_str(c.get("raised_by", "")) == "CFO" for c in conflicts):
        return {
            "status": "RESOLVED_BY_CFO",
            "decider": "CFO",
            "reason": "Conflicto con componente financiero. CFO decide por criterio de rentabilidad/riesgo.",
            "conditions": [
                "Entregar VAN/TIR o criterio equivalente y sensibilidad.",
                "Declarar supuestos (CAPEX/OPEX/volúmenes) con evidencia o confianza.",
            ],
            "conflicts": list(conflicts),
        }

    # Fallback
    return {
        "status": "RESOLVED",
        "decider": "ORCHESTRATOR",
        "reason": "Conflicto menor resuelto por orquestación estándar.",
        "conditions": [],
        "conflicts": list(conflicts),
    }


def qa_required(
    severity: Union[Severity, str],
    tags: Sequence[Union[Tag, str]],
    domains: Optional[Sequence[str]] = None,
) -> bool:
    """
    Define si QA Gate es obligatorio.

    Reglas (MVP):
    - Impacto ALTO -> True
    - Tags incluyen NORMATIVA o AUDITORIA -> True
    - Domains incluyen HSEC/AMBIENTAL/LEGAL/FINANZAS -> True
    """
    sev = _severity_to_str(severity)
    tag_vals = _tags_to_str(tags)
    dom_vals = [_norm_str(d) for d in (domains or [])]

    if sev == "ALTO":
        return True
    if "NORMATIVA" in tag_vals or "AUDITORIA" in tag_vals:
        return True
    if any(d in {"HSEC", "SEGURIDAD", "AMBIENTAL", "ENV", "LEGAL", "FINANZAS", "PRESUPUESTO"} for d in dom_vals):
        return True
    return False


def _collect_all_citation_ids(report: ReportPackage) -> set[str]:
    ids: set[str] = set()
    for c in report.citations:
        ids.add(c.citation_id)
    for s in report.sections:
        for c in s.citations:
            ids.add(c.citation_id)
        for a in s.artifacts:
            for c in a.citations:
                ids.add(c.citation_id)
    for a in report.artifacts:
        for c in a.citations:
            ids.add(c.citation_id)
    return ids


def _critical_claim_heuristic(claim_text: str) -> bool:
    """
    Heurístico simple para considerar un claim como crítico.
    (Se refinará con claim_extractor posteriormente).
    """
    t = claim_text.lower()
    if any(x in t for x in ["ds 594", "ley", "rca", "decreto", "norma"]):
        return True
    if any(ch.isdigit() for ch in t):
        return True
    if any(x in t for x in ["capex", "opex", "van", "tir", "ton", "kg", "kw", "m3", "ppm"]):
        return True
    return False


def qa_review(output_package: ReportPackage) -> Dict[str, Any]:
    """
    Revisión QA del paquete de salida del orquestador.

    Retorna:
    - findings: lista de hallazgos (con severidad y acción recomendada)
    - recommendation: APROBAR | APROBAR_CON_CONDICIONES | RECHAZAR
    - summary: breve resumen
    """
    findings: List[Dict[str, Any]] = []

    citation_ids = _collect_all_citation_ids(output_package)

    # 1) Claims sin citas cuando se requieren
    for section in output_package.sections:
        for clm in section.claims:
            needs = bool(getattr(clm, "needs_citation", False)) or _critical_claim_heuristic(clm.text)

            if needs and not clm.citation_ids:
                findings.append({
                    "type": "MISSING_CITATION",
                    "severity": "ALTA",
                    "section_id": section.section_id,
                    "section_title": section.title,
                    "claim_id": clm.claim_id,
                    "claim": clm.text,
                    "action": "Agregar evidencia/citas o marcar explícitamente como supuesto con confianza BAJA.",
                })
                continue

            # 2) IDs de cita que no existen en el paquete
            missing_ids = [cid for cid in clm.citation_ids if cid not in citation_ids]
            if missing_ids:
                findings.append({
                    "type": "BROKEN_CITATION_REFERENCE",
                    "severity": "ALTA",
                    "section_id": section.section_id,
                    "section_title": section.title,
                    "claim_id": clm.claim_id,
                    "claim": clm.text,
                    "missing_citation_ids": missing_ids,
                    "action": "Incluir las citas faltantes en el paquete o corregir los IDs.",
                })

            # 3) Confianza baja en claims críticos
            if needs and clm.confidence == Confidence.BAJA:
                findings.append({
                    "type": "LOW_CONFIDENCE_CRITICAL_CLAIM",
                    "severity": "MEDIA",
                    "section_id": section.section_id,
                    "section_title": section.title,
                    "claim_id": clm.claim_id,
                    "claim": clm.text,
                    "action": "Subir evidencia primaria o convertir el claim en supuesto validable.",
                })

    # 4) Supuestos activos
    assumptions_count = sum(len(s.assumptions) for s in output_package.sections)
    if assumptions_count > 0:
        findings.append({
            "type": "ASSUMPTIONS_PRESENT",
            "severity": "MEDIA" if assumptions_count <= 5 else "ALTA",
            "count": assumptions_count,
            "action": "Validar supuestos críticos. Crear tareas INVESTIGACION/CORRECCION_QA según impacto.",
        })

    # 5) Chequeos de cobertura por dominios/tags
    requested_tags = output_package.metadata.get("requested_tags", [])
    domains = output_package.metadata.get("domains", [])
    tag_vals = _tags_to_str([t for t in requested_tags]) if isinstance(requested_tags, list) else []
    dom_vals = [_norm_str(d) for d in domains] if isinstance(domains, list) else []

    titles = " | ".join([s.title.lower() for s in output_package.sections])

    if ("NORMATIVA" in tag_vals or "AMBIENTAL" in dom_vals or "ENV" in dom_vals) and not any(k in titles for k in ["ambiental", "normativa", "ley", "permisos", "rca"]):
        findings.append({
            "type": "MISSING_ENV_SECTION",
            "severity": "ALTA",
            "action": "Incluir sección Ambiental/Normativa y validación ENV (veto si aplica).",
        })

    if ("HSEC" in dom_vals or "SEGURIDAD" in dom_vals or "APR" in dom_vals) and not any(k in titles for k in ["hsec", "seguridad", "prevención", "riesgos", "ds 594"]):
        findings.append({
            "type": "MISSING_HSEC_SECTION",
            "severity": "ALTA",
            "action": "Incluir sección HSEC (IPER/controles) y validación APR (veto si aplica).",
        })

    # Recomendación final
    BLOCKING_TYPES = {
        "MISSING_CITATION",
        "BROKEN_CITATION_REFERENCE",
        "MISSING_ENV_SECTION",
        "MISSING_HSEC_SECTION",
    }

    has_blocker = any(f.get("severity") == "ALTA" and f.get("type") in BLOCKING_TYPES for f in findings)
    has_major = any(f.get("severity") == "ALTA" for f in findings)

    if has_blocker:
        recommendation = "RECHAZAR"
        summary = "QA Gate rechaza por bloqueantes: evidencia/citas faltantes o cobertura crítica ausente (HSEC/ENV)."
    elif has_major:
        recommendation = "APROBAR_CON_CONDICIONES"
        summary = "QA Gate aprueba con condiciones: hay hallazgos relevantes a corregir antes de cerrar."
    elif findings:
        recommendation = "APROBAR_CON_CONDICIONES"
        summary = "QA Gate detecta ajustes menores/supuestos a validar."
    else:
        recommendation = "APROBAR"
        summary = "QA Gate sin hallazgos críticos. Aprobación recomendada."

    return {
        "required": True,
        "recommendation": recommendation,
        "summary": summary,
        "findings": findings,
        "policy": {
            "apr_veto": True,
            "env_veto": True,
            "no_claim_without_evidence": True,
        },
        "todo": [
            "TODO: integrar un clasificador de claims más robusto (claim_extractor).",
            "TODO: integrar verificación real de fuentes (web/internal).",
        ],
    }
