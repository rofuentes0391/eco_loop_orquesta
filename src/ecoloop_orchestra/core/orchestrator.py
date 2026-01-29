from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ecoloop_orchestra.core.blackbox import build_blackbox_event, should_log_blackbox, serialize_blackbox_event
from ecoloop_orchestra.core.evidence.claim_extractor import extract_claims
from ecoloop_orchestra.core.evidence.evidence_manager import EvidenceManager
from ecoloop_orchestra.core.prompts import CENTRAL_PROMPT, get_agent_spec, list_agent_ids
from ecoloop_orchestra.core.qa_gate import apply_tie_breakers, qa_required, qa_review
from ecoloop_orchestra.core.types import (
    AgentId,
    Artifact,
    BitacoraRow,
    BlackboxEvent,
    Claim,
    Confidence,
    EventType,
    Priority,
    ReportPackage,
    ReportRequest,
    ReportSection,
    Severity,
    Tag,
    Task,
    TaskStatus,
    TaskType,
)
from ecoloop_orchestra.data.repo_interface import RepoInterface
from ecoloop_orchestra.tools.tool_registry import ToolRegistry


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _safe_lower(s: str) -> str:
    return (s or "").lower()


def _mk_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time())}"


def _as_tag_values(tags: Sequence[Tag]) -> List[str]:
    return [t.value for t in tags]


@dataclass
class IntentAnalysis:
        domains: List[str]
        severity: Severity = Severity.MEDIO
        text: str = ""
        tags: List[Tag] = field(default_factory=list)
        user_action: str = ""
        parsed_intent: Dict[str, Any] = field(default_factory=dict)


class Orchestrator:
    def __init__(self, *, allow_web: bool = False) -> None:
        # ✅ FIX: EvidenceManager acepta web_search_tool opcional
        self.allow_web = allow_web

    def run(self, request: ReportRequest, repo: RepoInterface, tools: ToolRegistry) -> ReportPackage:
        intent = self._analyze_intent(request)
        selected_agents = self._select_agents(
            request=request,
            domains=intent.domains,
            tags=intent.tags,
        )
        agent_messages = self._simulate_agents(
            agent_ids=selected_agents,
            request=request,
            intent=intent,
        )
        sections = self._build_sections(
            request=request,
            intent=intent,
            agent_outputs=agent_messages,
        )

        # ✅ FIX: invocación correcta y coherente con EvidenceManager
        evidence_mgr = EvidenceManager(web_search_tool=None, allow_web=self.allow_web)

        candidate_citations = self._collect_candidate_citations(request)
        evidence_mgr.add_candidate_sources(candidate_citations)

        report_level_citations: Dict[str, Any] = {}
        total_assumptions: List[str] = []

        validated_sections: List[ReportSection] = []
        for sec in sections:
            claims = extract_claims(sec.markdown)
            validation = evidence_mgr.validate_claims(claims)

            sec_updated = sec.model_copy(
                update={
                    "claims": validation.claims,
                    "citations": list(validation.used_citations),
                    "assumptions": [c.text for c in validation.assumption_claims],
                }
            )

            sec_conf = self._section_confidence(sec_updated.claims)
            sec_updated = sec_updated.model_copy(update={"confidence": sec_conf})

            validated_sections.append(sec_updated)

            for cit in validation.used_citations:
                report_level_citations[cit.citation_id] = cit

            total_assumptions.extend(sec_updated.assumptions)

        report = ReportPackage(
            report_id=_mk_id("r"),
            project_id=request.project_id,
            created_at=_now_dt(),
            title=request.title,
            sections=validated_sections,
            citations=list(report_level_citations.values()),
            artifacts=list(request.inputs),
            summary=self._build_report_summary(request, selected_agents, intent),
            metadata={
                "domains": intent.domains,
                "severity": intent.severity.value,
                "requested_tags": [t.value for t in request.requested_tags],
                "agents_selected": list(selected_agents),
                "assumptions_count": len(total_assumptions),
                "objective": request.objective,
                "scope": request.scope,
            },
        )

        qa_needed = request.orchestrator_config.force_qa_gate or qa_required(
            intent.severity,
            request.requested_tags,
            intent.domains,
        )
        if qa_needed:
            qa_result = qa_review(report)
            report = report.model_copy(update={"metadata": {**report.metadata, "qa": qa_result}})

            conflicts = self._build_conflicts_from_qa(qa_result)
            resolution = apply_tie_breakers(conflicts)
            report = report.model_copy(update={"metadata": {**report.metadata, "tie_breaker_resolution": resolution}})

            report = self._append_qa_to_risks_section(report, qa_result, resolution)
            self._create_tasks_from_qa(repo, request, qa_result, intent)

        self._maybe_log_blackbox(repo, request, intent, selected_agents, report)
        return report

    # -------------------------
    # Internals
    # -------------------------

    def _analyze_intent(self, request: ReportRequest) -> IntentAnalysis:
        """
        Heurística simple:
        - si objective/scope menciona finanzas, VAN/TIR => finanzas
        - si menciona ambiental, HSEC, residuos => ambiental/hsec
        - si menciona legal/permiso/ley => legal
        - severidad: default MEDIO; si tags críticos => ALTO
        - tags: por requested_tags o heurística
        - user_action/parsed_intent: se leen desde metadata (para caja negra)
        """
        text = f"{request.title}\n{request.objective}\n{request.scope}\n" + "\n".join(request.constraints or [])
        tl = (text or "").lower()

        domains: List[str] = []
        if any(k in tl for k in ["van", "tir", "capex", "opex", "flujo", "cashflow", "finanzas"]):
            domains.append("finanzas")
        if any(k in tl for k in ["ambient", "hsec", "residuo", "emisión", "emision", "permiso", "impacto"]):
            domains.append("hsec_ambiental")
        if any(k in tl for k in ["legal", "ley", "decreto", "norma", "permiso", "compliance"]):
            domains.append("legal")
        if any(k in tl for k in ["mecán", "mecan", "eléct", "elect", "hvac", "robot", "solar"]):
            domains.append("ingenieria")

        if not domains:
            domains = ["general"]

        tags: List[Tag] = []
        for t in request.requested_tags:
            try:
                tags.append(Tag(t))
            except Exception:
                pass
        if not tags:
            tags = [Tag.ESTRATEGIA]

        # ✅ FIX CRÍTICO: Severity se llama MEDIO, no MEDIA
        severity = Severity.MEDIO

        # Si hay tags de riesgo, eleva severidad
        risk_tags = {Tag.NORMATIVA, Tag.AUDITORIA}
        if any(t in risk_tags for t in tags):
            severity = Severity.ALTO

        md = request.metadata if isinstance(request.metadata, dict) else {}
        user_action = str(md.get("user_action") or "orquestar")
        parsed_intent = md.get("parsed_intent") or {}
        if not isinstance(parsed_intent, dict):
            parsed_intent = {}

        return IntentAnalysis(
            domains=domains,
            tags=tags,
            severity=severity,
            user_action=user_action,
            parsed_intent=parsed_intent,
        )

    def _select_agents(
        self,
        domains: Optional[List[str]] = None,
        tags: Optional[List[Tag]] = None,
        request: Optional[ReportRequest] = None,
        *,
        intent: Optional[IntentAnalysis] = None,
    ) -> List[str]:
        """
        Selección simple:
        - Si user pidió agentes específicos, respeta (cap a 6)
        - Si no, selecciona por dominios
        """
        if request is None:
            raise ValueError("_select_agents requiere request=ReportRequest válido.")

        if intent is not None:
            if domains is None:
                domains = list(intent.domains)
            if tags is None:
                tags = list(intent.tags)

        if domains is None:
            domains = []
        if tags is None:
            tags = []

        valid_agents = set(list_agent_ids())

        cap = int(getattr(request.orchestrator_config, "max_agents", 6) or 6)
        preferred = list(request.orchestrator_config.preferred_agents or [])
        if preferred:
            return [a for a in preferred if a in valid_agents][:cap]

        chosen: List[str] = ["ARQ", "QA"]
        if "finanzas" in domains:
            chosen.append("CFO")
        if "hsec_ambiental" in domains:
            chosen.append("ENV")
            chosen.append("APR")
        if "legal" in domains:
            chosen.append("LEG")
        if "ingenieria" in domains:
            chosen.append("PROC")

        # dedupe manteniendo orden + cap 6
        out: List[str] = []
        for a in chosen:
            if a not in out and a in valid_agents:
                out.append(a)
        return out[:cap]

    def _simulate_agents(self, agent_ids: List[str], request: ReportRequest, intent: IntentAnalysis) -> Dict[str, str]:
        """
        Stub: no LLM real.
        Retorna placeholders por agente.
        """
        valid_agents = set(list_agent_ids())
        outputs: Dict[str, str] = {}
        for aid in agent_ids:
            if aid not in valid_agents:
                continue
            agent = get_agent_spec(aid)
            outputs[aid] = (
                f"### Aporte de {aid}\n"
                f"- (stub) Basado en: {', '.join(intent.domains)} / tags: {', '.join([t.value for t in intent.tags])}\n"
                f"- Prompt guía: {agent.get('capabilities', [])}\n"
                f"- TODO: Conectar a LLM real\n"
            )
        return outputs

    def _build_sections(
        self, request: ReportRequest, intent: IntentAnalysis, agent_outputs: Dict[str, str]
    ) -> List[ReportSection]:
        """
        Secciones mínimas requeridas:
        - resumen
        - plan
        - riesgos
        - próximos pasos
        - anexos
        """
        resumen = ReportSection(
            section_id="sec-resumen",
            title="Resumen ejecutivo",
            markdown=(
                f"**Objetivo:** {request.objective}\n\n"
                f"**Alcance:** {request.scope}\n\n"
                f"**Dominios detectados:** {', '.join(intent.domains)}\n\n"
                f"**Tags:** {', '.join([t.value for t in intent.tags])}\n\n"
                f"> Nota: Este reporte está en modo stub (sin LLM)."
            ),
        )

        plan = ReportSection(
            section_id="sec-plan",
            title="Plan de trabajo",
            markdown=(
                "1) Levantar datos mínimos (bitácora, costos, restricciones)\n"
                "2) Definir supuestos y validar con evidencia\n"
                "3) Ejecutar análisis por arquetipos\n"
                "4) Consolidar informe + QA Gate\n"
            ),
        )

        riesgos = ReportSection(
            section_id="sec-riesgos",
            title="Riesgos y mitigaciones",
            markdown=(
                "- Riesgo: datos insuficientes → Mitigación: solicitar inputs y evidencias\n"
                "- Riesgo: incumplimiento ambiental/permiso → Mitigación: ENV/APR veto y revisión legal\n"
                "- Riesgo: decisiones sin respaldo → Mitigación: EvidenceManager + QA\n"
            ),
        )

        prox = ReportSection(
            section_id="sec-proximos",
            title="Próximos pasos",
            markdown=(
                "- Completar bitácora inicial\n"
                "- Subir documentos base (DOCX/PDF/TXT)\n"
                "- Generar un reporte con evidencia (cuando se integre ingest)\n"
            ),
        )

        anexos = ReportSection(
            section_id="sec-anexos",
            title="Anexos",
            markdown="".join([agent_outputs[k] + "\n" for k in agent_outputs.keys()]) or "(sin anexos)",
        )

        return [resumen, plan, riesgos, prox, anexos]

    def _collect_candidate_citations(self, request: ReportRequest) -> List[Any]:
        """
        Candidatos de evidencia desde inputs del request y metadata (si existe).
        No inventa citas; solo reusa las provistas por el usuario/sistema.
        """
        candidates: List[Any] = []

        inputs = list(request.inputs or [])
        for art in inputs:
            citations = None
            if isinstance(art, dict):
                citations = art.get("citations")
            else:
                citations = getattr(art, "citations", None)

            if citations:
                for c in citations:
                    candidates.append(c)

        md = request.metadata if isinstance(request.metadata, dict) else {}
        md_citations = md.get("citations") or []
        if isinstance(md_citations, list):
            candidates.extend(md_citations)

        return candidates

    def _section_confidence(self, claims: List[Claim]) -> Optional[Confidence]:
        if not claims:
            return None
        if any(c.confidence == Confidence.BAJA for c in claims):
            return Confidence.BAJA
        if any(c.confidence == Confidence.MEDIA for c in claims):
            return Confidence.MEDIA
        return Confidence.ALTA

    def _build_conflicts_from_qa(self, qa_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        findings = qa_result.get("findings") if isinstance(qa_result, dict) else None
        if not isinstance(findings, list):
            return []

        conflicts: List[Dict[str, Any]] = []
        for f in findings:
            if not isinstance(f, dict):
                continue
            ftype = str(f.get("type", "")).upper()
            domain = "QA"
            if "ENV" in ftype or "AMBIENTAL" in ftype or "NORMATIVA" in ftype:
                domain = "AMBIENTAL"
            elif "HSEC" in ftype or "SEGURIDAD" in ftype:
                domain = "HSEC"
            elif "LEGAL" in ftype:
                domain = "LEGAL"
            elif "CITATION" in ftype or "EVIDENCE" in ftype:
                domain = "EVIDENCIA"

            conflicts.append(
                {
                    "domain": domain,
                    "message": f.get("action") or f.get("claim") or f.get("summary") or ftype,
                    "severity": f.get("severity") or "MEDIO",
                    "raised_by": "QA",
                    "evidence_missing": ftype in {"MISSING_CITATION", "BROKEN_CITATION_REFERENCE"},
                    "requires_veto": domain in {"HSEC", "AMBIENTAL"},
                }
            )
        return conflicts

    def _append_qa_to_risks_section(
        self, report: ReportPackage, qa_result: Dict[str, Any], resolution: Dict[str, Any]
    ) -> ReportPackage:
        findings = qa_result.get("findings") if isinstance(qa_result, dict) else []
        if not isinstance(findings, list):
            findings = []

        lines: List[str] = []
        lines.append("")
        lines.append("### QA Gate")
        if qa_result.get("recommendation"):
            lines.append(f"**Recomendación:** {qa_result.get('recommendation')}")
        if qa_result.get("summary"):
            lines.append(f"**Resumen:** {qa_result.get('summary')}")
        if resolution:
            lines.append(f"**Resolución:** {resolution.get('status')}")

        if findings:
            lines.append("")
            lines.append("**Hallazgos:**")
            for f in findings[:10]:
                if not isinstance(f, dict):
                    continue
                msg = f.get("action") or f.get("claim") or f.get("type") or "Hallazgo"
                lines.append(f"- {msg}")

        qa_block = "\n".join(lines).strip()

        updated_sections: List[ReportSection] = []
        inserted = False
        for sec in report.sections:
            if sec.section_id == "sec-riesgos":
                merged_md = (sec.markdown or "").rstrip() + "\n\n" + qa_block + "\n"
                updated_sections.append(sec.model_copy(update={"markdown": merged_md}))
                inserted = True
            else:
                updated_sections.append(sec)

        if not inserted:
            updated_sections.append(
                ReportSection(
                    section_id="sec-riesgos",
                    title="Riesgos y mitigaciones",
                    markdown=qa_block,
                    claims=[],
                    citations=[],
                    artifacts=[],
                    confidence=None,
                    assumptions=[],
                    metadata={},
                )
            )

        return report.model_copy(update={"sections": updated_sections})

    def _create_tasks_from_qa(
        self, repo: RepoInterface, request: ReportRequest, qa_result: Dict[str, Any], intent: IntentAnalysis
    ) -> None:
        findings = qa_result.get("findings") if isinstance(qa_result, dict) else None
        if not isinstance(findings, list) or not findings:
            return

        tags = list(intent.tags or []) or [Tag.ESTRATEGIA]
        base_ts = int(time.time())

        for idx, f in enumerate(findings, start=1):
            if not isinstance(f, dict):
                continue
            sev = str(f.get("severity") or "MEDIA").upper()
            ftype = str(f.get("type") or "HALLAZGO_QA")

            if sev == "ALTA":
                tipo_tarea = TaskType.CORRECCION_QA
                prioridad = Priority.ALTA
                de_entidad = "QA"
            else:
                tipo_tarea = TaskType.INVESTIGACION
                prioridad = Priority.MEDIA
                de_entidad = "Equipo"

            entregable = f.get("action") or f.get("claim") or ftype
            if isinstance(entregable, str):
                entregable = entregable.strip()
            else:
                entregable = ftype

            task = Task(
                task_id=f"t-{base_ts}-{idx:02d}",
                project_id=request.project_id,
                created_at=_now_dt(),
                updated_at=None,
                de_entidad=de_entidad,
                a_entidad="Orquestador",
                entregable=str(entregable),
                tipo_tarea=tipo_tarea,
                prioridad=prioridad,
                estado=TaskStatus.PENDIENTE,
                tags=tags,
                linked_event_id=None,
                notes=f"QA Gate: {ftype}",
                due_at=None,
                metadata={"qa": f},
            )
            try:
                repo.create_task(task)
            except Exception:
                # No bloquea la orquestación si el repo no puede persistir tareas.
                continue

    def _maybe_log_blackbox(
        self,
        repo: RepoInterface,
        request: ReportRequest,
        intent: IntentAnalysis,
        selected_agents: List[AgentId],
        report: ReportPackage,
    ) -> None:
        md = request.metadata if isinstance(request.metadata, dict) else {}
        user_action = str(md.get("user_action") or "")
        parsed_intent = md.get("parsed_intent") if isinstance(md.get("parsed_intent"), dict) else {}

        if not md.get("log_blackbox") and not should_log_blackbox(user_action, parsed_intent):
            return

        payload = self._normalize_event_payload(request)
        tipo_evento = payload.get("tipo_evento") or parsed_intent.get("tipo_evento") or "DECISION"
        tag = payload.get("tag") or (intent.tags[0].value if intent.tags else Tag.ESTRATEGIA.value)
        descripcion = payload.get("descripcion") or f"Orquestación: {request.title}"
        responsable = payload.get("responsable") or (selected_agents[0] if selected_agents else "QA")
        impacto = payload.get("impacto") or intent.severity
        impacto_detectado = payload.get("impacto_detectado") or []
        evidence_citation_ids = payload.get("evidence_citation_ids") or []

        try:
            ev = build_blackbox_event(
                project_id=request.project_id,
                tipo_evento=tipo_evento,
                tag=tag,
                descripcion=descripcion,
                responsable=responsable,
                impacto=impacto,
                impacto_detectado=impacto_detectado,
                evidence_citation_ids=evidence_citation_ids,
                metadata={
                    "from_orchestrator": True,
                    "report_id": report.report_id,
                },
            )
            _ = repo.create_blackbox_event(ev)
        except Exception:
            # No bloquea la orquestación si falla el log de Caja Negra.
            return

    def _build_report_summary(
        self, request: ReportRequest, selected_agents: List[AgentId], intent: IntentAnalysis
    ) -> str:
        """
        Resumen corto y auditable (no inventa datos).
        """
        agents_txt = ", ".join(selected_agents) if selected_agents else "-"
        domains_txt = ", ".join(intent.domains) if intent.domains else "-"
        tags_txt = ", ".join([t.value for t in intent.tags]) if intent.tags else "-"
        return (
            f"Objetivo: {request.objective}\n"
            f"Dominios detectados: {domains_txt}\n"
            f"Tags: {tags_txt}\n"
            f"Agentes seleccionados: {agents_txt}"
        )

    def _collect_citations(self, sections: List[ReportSection]) -> List[Any]:
        seen = set()
        out = []
        for s in sections:
            for c in s.citations or []:
                cid = getattr(c, "citation_id", None) or str(c)
                if cid in seen:
                    continue
                seen.add(cid)
                out.append(c)
        return out

    def _normalize_event_payload(self, request: ReportRequest) -> Dict[str, Any]:
        md = request.metadata if isinstance(request.metadata, dict) else {}
        raw = md.get("blackbox_event") or {}
        if not isinstance(raw, dict):
            raw = {}
        return raw
