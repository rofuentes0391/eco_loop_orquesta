from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# -------------------------
# Helpers
# -------------------------

def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return _now_dt().isoformat().replace("+00:00", "Z")


# -------------------------
# Primitive types / Enums
# -------------------------

AgentId = Literal[
    "CFO", "CMO", "CORFO", "QA", "ARQ", "PROC", "MECH", "ELEC", "ROBOT", "HVAC", "SOLAR",
    "ENV", "APR", "LEG", "HR"
]


class Tag(str, Enum):
    PRESUPUESTO = "PRESUPUESTO"
    DISENO = "DISEÑO"
    INFRAESTRUCTURA = "INFRAESTRUCTURA"
    TECNOLOGIA = "TECNOLOGIA"
    NORMATIVA = "NORMATIVA"
    PERSONAS = "PERSONAS"
    ESTRATEGIA = "ESTRATEGIA"
    INVESTIGACION = "INVESTIGACION"
    AUDITORIA = "AUDITORIA"


class EventType(str, Enum):
    DECISION = "DECISION"
    CAMBIO = "CAMBIO"
    HITO = "HITO"
    AUDITORIA = "AUDITORIA"
    HALLAZGO = "HALLAZGO"
    NO_CONFORMIDAD = "NO_CONFORMIDAD"


class Severity(str, Enum):
    ALTO = "ALTO"
    MEDIO = "MEDIO"
    BAJO = "BAJO"


class TaskStatus(str, Enum):
    PENDIENTE = "PENDIENTE"
    COMPLETADA = "COMPLETADA"


class Priority(str, Enum):
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"


class TaskType(str, Enum):
    EJECUCION = "EJECUCION"
    INVESTIGACION = "INVESTIGACION"
    CORRECCION_QA = "CORRECCION_QA"


class SourceType(str, Enum):
    user_provided = "user_provided"
    internal_doc = "internal_doc"
    web = "web"
    calculated = "calculated"
    assumption = "assumption"


class ArtifactType(str, Enum):
    file = "file"
    text = "text"
    json = "json"
    link = "link"


class Confidence(str, Enum):
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"


# -------------------------
# Regex constraints
# -------------------------

RE_PROJECT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,50}$")
RE_TASK_ID = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
RE_EVENT_ID = re.compile(r"^bbx-[A-Za-z0-9_-]{4,}$")
RE_CITATION_ID = re.compile(r"^c-\d{4,}$")
RE_ARTIFACT_ID = re.compile(r"^a-\d{4,}$")
RE_CLAIM_ID = re.compile(r"^cl-\d{4,}$")


# -------------------------
# Core models
# -------------------------

class Citation(BaseModel):
    """
    Alineado con schemas/citation.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    citation_id: str
    source_type: SourceType
    title: str = Field(min_length=3)
    reference: str = Field(min_length=3)

    author: Optional[str] = None
    publisher: Optional[str] = None
    published_at: Optional[datetime] = None
    accessed_at: datetime = Field(default_factory=_now_dt)

    excerpt: Optional[str] = None
    summary: Optional[str] = None
    reliability: Optional[Literal["A", "B", "C"]] = None
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("citation_id")
    @classmethod
    def _validate_citation_id(cls, v: str) -> str:
        if not RE_CITATION_ID.match(v):
            raise ValueError("citation_id debe seguir patrón c-0001 (ej: c-0001)")
        return v


class Artifact(BaseModel):
    """
    Alineado con schemas/artifact.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    artifact_type: ArtifactType
    created_at: datetime = Field(default_factory=_now_dt)
    description: str = Field(min_length=3)

    mime_type: Optional[str] = None
    filename: Optional[str] = None
    path: Optional[str] = None
    uri: Optional[str] = None

    produced_by: Optional[str] = None
    citations: List[Citation] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("artifact_id")
    @classmethod
    def _validate_artifact_id(cls, v: str) -> str:
        if not RE_ARTIFACT_ID.match(v):
            raise ValueError("artifact_id debe seguir patrón a-0000 (ej: a-1730000000)")
        return v


class Claim(BaseModel):
    """
    Alineado con schemas/agent_message.schema.json (Claims anidados)
    """
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    text: str = Field(min_length=3)
    needs_citation: bool = False
    confidence: Confidence = Confidence.MEDIA
    citation_ids: List[str] = Field(default_factory=list)

    @field_validator("claim_id")
    @classmethod
    def _validate_claim_id(cls, v: str) -> str:
        if not RE_CLAIM_ID.match(v):
            raise ValueError("claim_id debe seguir patrón cl-0000 (ej: cl-1730000000)")
        return v


class AgentMessage(BaseModel):
    """
    Alineado con schemas/agent_message.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    message_id: str
    agent_id: AgentId
    created_at: datetime = Field(default_factory=_now_dt)

    role: Literal["system", "user", "assistant", "tool"] = "assistant"
    content: str = Field(min_length=3)
    tags: List[Tag] = Field(default_factory=list)

    claims: List[Claim] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    artifacts: List[Artifact] = Field(default_factory=list)

    metadata: Dict[str, Any] = Field(default_factory=dict)


class BlackboxEvent(BaseModel):
    """
    Alineado con schemas/blackbox_event.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    event_id: str
    project_id: str
    tag: Tag
    created_at: datetime = Field(default_factory=_now_dt)

    tipo_evento: EventType
    descripcion: str = Field(min_length=3)
    responsable: AgentId
    impacto: Severity = Severity.MEDIO
    impacto_detectado: List[str] = Field(default_factory=list)
    evidence_citation_ids: List[str] = Field(default_factory=list)

    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_id")
    @classmethod
    def _validate_event_id(cls, v: str) -> str:
        if not RE_EVENT_ID.match(v):
            raise ValueError("event_id debe seguir patrón bbx-xxxx (ej: bbx-1730000000)")
        return v

    @field_validator("project_id")
    @classmethod
    def _validate_project_id(cls, v: str) -> str:
        vv = (v or "").strip()
        if not RE_PROJECT_ID.match(vv):
            raise ValueError("project_id inválido. Ej: eco-loop, eco_loop, eco-loop-1")
        return vv

    @field_validator("impacto_detectado")
    @classmethod
    def _validate_impacto_detectado(cls, v: List[str]) -> List[str]:
        return [str(x).strip() for x in (v or []) if str(x).strip()]


class Task(BaseModel):
    """
    Alineado con schemas/task.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    task_id: str
    project_id: str
    created_at: datetime = Field(default_factory=_now_dt)
    updated_at: Optional[datetime] = None

    de_entidad: str = Field(min_length=1)
    a_entidad: str = Field(min_length=1)
    entregable: str = Field(min_length=3)

    tipo_tarea: TaskType
    prioridad: Priority
    estado: TaskStatus = TaskStatus.PENDIENTE

    tags: List[Tag] = Field(default_factory=list)
    linked_event_id: Optional[str] = None
    notes: Optional[str] = None
    due_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("task_id")
    @classmethod
    def _validate_task_id(cls, v: str) -> str:
        if not RE_TASK_ID.match(v):
            raise ValueError("task_id inválido. Usa timestamp o uuid simple (letras/números/_/-).")
        return v

    @field_validator("project_id")
    @classmethod
    def _validate_project_id(cls, v: str) -> str:
        vv = (v or "").strip()
        if not RE_PROJECT_ID.match(vv):
            raise ValueError("project_id inválido. Ej: eco-loop, eco_loop, eco-loop-1")
        return vv


class OrchestratorConfig(BaseModel):
    """
    Alineado con schemas/report_request.schema.json (orchestrator_config)
    """
    model_config = ConfigDict(extra="forbid")

    max_agents: int = Field(default=6, ge=1, le=12)
    preferred_agents: List[AgentId] = Field(default_factory=list)
    force_qa_gate: bool = False


class ReportRequest(BaseModel):
    """
    Alineado con schemas/report_request.schema.json
    """
    model_config = ConfigDict(extra="forbid")

    project_id: str
    title: str = Field(min_length=3)
    objective: str = Field(min_length=3)
    scope: str = Field(min_length=3)

    audience: Optional[str] = None
    location: Optional[str] = None
    currency: Optional[str] = None

    desired_formats: List[Literal["md", "docx", "pdf"]] = Field(min_length=1)
    requested_tags: List[Tag] = Field(default_factory=list)

    constraints: List[str] = Field(default_factory=list)
    inputs: List[Artifact] = Field(default_factory=list)

    language: str = "es"
    orchestrator_config: OrchestratorConfig = Field(default_factory=OrchestratorConfig)

    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("project_id")
    @classmethod
    def _validate_project_id(cls, v: str) -> str:
        vv = (v or "").strip()
        if not RE_PROJECT_ID.match(vv):
            raise ValueError("project_id inválido. Ej: eco-loop, eco_loop, eco-loop-1")
        return vv


# -------------------------
# Report models (internos)
# -------------------------

class ReportSection(BaseModel):
    """
    No hay schema aún (interno), pero lo mantenemos estable.
    Se usa dentro de ReportPackage.
    """
    model_config = ConfigDict(extra="forbid")

    section_id: str = Field(min_length=3)
    title: str = Field(min_length=1)
    markdown: str = Field(default="")

    claims: List[Claim] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    artifacts: List[Artifact] = Field(default_factory=list)
    confidence: Optional[Confidence] = None
    assumptions: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReportPackage(BaseModel):
    """
    Contenedor final para exportadores.
    """
    model_config = ConfigDict(extra="forbid")

    report_id: str
    project_id: str
    title: str = Field(min_length=3)
    created_at: datetime

    sections: List[ReportSection] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    artifacts: List[Artifact] = Field(default_factory=list)

    summary: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("project_id")
    @classmethod
    def _validate_project_id(cls, v: str) -> str:
        vv = (v or "").strip()
        if not RE_PROJECT_ID.match(vv):
            raise ValueError("project_id inválido. Ej: eco-loop, eco_loop, eco-loop-1")
        return vv


# -------------------------
# Bitácora (interno / compat CSV legado)
# -------------------------

class BitacoraRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row_id: str
    project_id: str

    fecha: datetime = Field(default_factory=_now_dt)
    tipo: EventType
    tag: Tag
    descripcion: str = Field(min_length=3)
    responsable: str = Field(min_length=1)
    impacto_detectado: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("project_id")
    @classmethod
    def _validate_project_id(cls, v: str) -> str:
        vv = (v or "").strip()
        if not RE_PROJECT_ID.match(vv):
            raise ValueError("project_id inválido. Ej: eco-loop, eco_loop, eco-loop-1")
        return vv
