from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from ecoloop_orchestra.core.types import AgentId, BlackboxEvent, EventType, Severity, Tag


# -------------------------
# Internal helpers
# -------------------------

def _dt_to_iso_z(dt: datetime) -> str:
    """Serialize datetime as ISO-8601 with Z."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_event_type(v: Union[EventType, str]) -> EventType:
    if isinstance(v, EventType):
        return v
    s = (v or "").strip().upper()
    # tolerancias
    s = s.replace(" ", "_")
    if s == "NO-CONFORMIDAD":
        s = "NO_CONFORMIDAD"
    try:
        return EventType(s)
    except ValueError as e:
        raise ValueError(f"tipo_evento inválido: {v}") from e


def _normalize_tag(v: Union[Tag, str]) -> Tag:
    if isinstance(v, Tag):
        return v
    s = (v or "").strip().upper()
    # tolerancias comunes
    if s == "DISENO":
        s = "DISEÑO"
    if s == "TECNOLOGÍA":
        s = "TECNOLOGIA"
    try:
        return Tag(s)
    except ValueError as e:
        raise ValueError(f"tag inválido: {v}") from e


def _normalize_agent(v: Union[AgentId, str]) -> AgentId:
    if isinstance(v, AgentId):
        return v
    s = (v or "").strip().upper()
    try:
        return AgentId(s)
    except ValueError as e:
        raise ValueError(f"responsable inválido: {v}") from e


def _normalize_severity(v: Union[Severity, str]) -> Severity:
    if isinstance(v, Severity):
        return v
    s = (v or "").strip().upper()
    try:
        return Severity(s)
    except ValueError as e:
        raise ValueError(f"impacto inválido: {v}") from e


def _make_event_id() -> str:
    # Debe calzar con regex: bbx-[A-Za-z0-9_-]{4,}
    return f"bbx-{int(time.time())}"


# -------------------------
# Public API
# -------------------------

def should_log_blackbox(user_action: str, parsed_intent: Dict[str, Any]) -> bool:
    """
    Decide si se debe registrar un evento en Caja Negra.

    Reglas:
    - Si parsed_intent fuerza blackbox -> True
    - Si parsed_intent incluye tipo_evento válido -> True (DECISION/CAMBIO/HITO/AUDITORIA y también HALLAZGO/NO_CONFORMIDAD si corresponde)
    - Si el texto del usuario contiene keywords típicas de aprobación/decisión/cambio/hito/auditoría/registro -> True

    Nota:
    - Este es un heurístico MVP. El orquestador puede refinarlo luego.
    """
    if parsed_intent.get("force_blackbox") is True:
        return True

    # Si ya viene un tipo de evento explícito
    maybe_event = (
        parsed_intent.get("tipo_evento")
        or parsed_intent.get("event_type")
        or parsed_intent.get("intent_type")
        or parsed_intent.get("action_type")
    )
    if maybe_event:
        try:
            _normalize_event_type(str(maybe_event))
            return True
        except Exception:
            # si trae algo raro, no activamos por esto
            pass

    text = (user_action or "").lower()

    # Keywords: decisión / cambio / hito / auditoría / registro
    keywords = [
        "decid", "aprob", "queda", "confirm", "cerramos", "acord",
        "cambio", "modific", "actualiz", "reemplaz",
        "hito", "milestone",
        "auditor", "auditar",
        "registra", "regístr", "bitácora", "caja negra", "log",
    ]
    return any(k in text for k in keywords)


def build_blackbox_event(
    *,
    project_id: str,
    tipo_evento: Union[EventType, str],
    tag: Union[Tag, str],
    descripcion: str,
    responsable: Union[AgentId, str],
    impacto: Union[Severity, str] = Severity.MEDIO,
    impacto_detectado: Optional[List[str]] = None,
    event_id: Optional[str] = None,
    created_at: Optional[datetime] = None,
    evidence_citation_ids: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> BlackboxEvent:
    """
    Construye un evento de Caja Negra (compatible con repo_interface.create_blackbox_event).

    Importante:
    - tipo_evento soporta DECISION, CAMBIO, HITO, AUDITORIA
    - también permite HALLAZGO/NO_CONFORMIDAD (si así lo define el contrato)
    """
    ev_type = _normalize_event_type(tipo_evento)
    ev_tag = _normalize_tag(tag)
    ev_agent = _normalize_agent(responsable)
    ev_sev = _normalize_severity(impacto)

    if not descripcion or len(descripcion.strip()) < 3:
        raise ValueError("descripcion debe tener al menos 3 caracteres")

    ev = BlackboxEvent(
        event_id=event_id or _make_event_id(),
        project_id=project_id,
        created_at=created_at or datetime.now(timezone.utc),
        tipo_evento=ev_type,
        tag=ev_tag,
        descripcion=descripcion.strip(),
        responsable=ev_agent,
        impacto=ev_sev,
        impacto_detectado=[s.strip() for s in (impacto_detectado or []) if s and s.strip()],
        evidence_citation_ids=list(evidence_citation_ids or []),
        metadata=dict(metadata or {}),
    )
    return ev


def serialize_blackbox_event(event: BlackboxEvent) -> Dict[str, Any]:
    """
    Serializa a dict JSON-estricto (apto para JSON.dumps) y con datetimes en ISO-Z.
    """
    payload = event.model_dump()
    # convertir datetimes a string ISO-Z
    payload["created_at"] = _dt_to_iso_z(event.created_at)

    # asegurar strings (enums) para JSON estricto
    payload["tipo_evento"] = event.tipo_evento.value
    payload["tag"] = event.tag.value
    payload["responsable"] = event.responsable.value
    payload["impacto"] = event.impacto.value

    # limpieza final
    payload["impacto_detectado"] = [s for s in (payload.get("impacto_detectado") or []) if isinstance(s, str) and s.strip()]
    payload["evidence_citation_ids"] = list(payload.get("evidence_citation_ids") or [])

    return payload
