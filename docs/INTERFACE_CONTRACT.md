# Contrato de Interfaz — eco_loop_orquesta

Este documento define los **tipos**, **endpoints** y **flujos** esperados.
Los payloads se validan con `schemas/*.schema.json`.

---

## 1) Tipos (referencia)
Schemas:
- `schemas/agent_message.schema.json`
- `schemas/report_request.schema.json`
- `schemas/task.schema.json`
- `schemas/blackbox_event.schema.json`
- `schemas/citation.schema.json`
- `schemas/artifact.schema.json`

Regla: cualquier módulo (API, GUI, core) debe emitir/consumir datos compatibles con esos schemas.

### 1.1 Campos generados por servidor y defaults (alineación Schemas ↔ OpenAPI)

Para mantener **consistencia** entre:
- los JSON Schemas en `schemas/*.schema.json` (validación de payloads), y
- el OpenAPI generado por FastAPI/Pydantic (lo que ven GUI/clients en `/docs`),

se adopta esta regla:

- **Campos generados por servidor**: `created_at` y `accessed_at` son **opcionales en requests**. Si el cliente no los envía, el servidor los completa con UTC.
- **Listas con default**: campos como `requested_tags`, `tags` e `impacto_detectado` son **opcionales en requests** y por defecto se interpretan como `[]`.
- **Respuestas**: el servidor normalmente devuelve esos campos completos (aunque el schema los mantiene opcionales para no obligar al cliente a enviarlos).

Checklist rápido:
- Si cambias un modelo Pydantic (campos requeridos/por defecto), **actualiza también** el schema JSON correspondiente.
- Verifica coherencia con OpenAPI exportando `/openapi.json` o usando el test de alineación (si está presente).

---

## 2) Endpoints API (propuestos)

Base URL: `/`

### 2.1 Health
- `GET /health`
  - 200 OK `{ "status": "ok" }`

### 2.2 Projects (mínimo viable)
- `GET /projects`
- `POST /projects`
- `GET /projects/{project_id}`

> Nota: `project_id` se usa para agrupar bitácora, tareas, eventos y reportes.

### 2.3 Bitácora
- `GET /projects/{project_id}/bitacora`
- `POST /projects/{project_id}/bitacora`
  - Body: evento bitácora (puede mapear a `BlackboxEvent` o a un “bitacora row” interno)

### 2.4 Tareas
- `GET /projects/{project_id}/tasks`
- `POST /projects/{project_id}/tasks` (body `Task`)
- `PATCH /projects/{project_id}/tasks/{task_id}` (cambia estado/prioridad/nota)

### 2.5 Orquestación (generación)
- `POST /projects/{project_id}/orchestrate`
  - Body: `ReportRequest`
  - Response: `ReportPackage` (estructura definida en código; mínimo: secciones + citas + artefactos)

### 2.6 Reportes (export)
- `POST /projects/{project_id}/reports/export`
  - Body: `{ "format": "docx|pdf|md", "report_id": "..." }`
  - Response: `{ "artifact": Artifact }`

- `GET /projects/{project_id}/reports`
  - lista de reportes generados (metadata)

---

## 3) Flujo principal (GUI → API → Core)

```mermaid
sequenceDiagram
  participant U as Usuario
  participant G as GUI
  participant A as API
  participant O as Orchestrator
  participant Q as QA Gate
  participant E as EvidenceManager
  participant R as ReportComposer
  participant D as Repo

  U->>G: Define objetivo y datos
  G->>A: POST /orchestrate (ReportRequest)
  A->>O: run(request)
  O->>E: extract claims + validate
  O->>Q: QA Gate (si aplica)
  O->>R: compose report
  R->>A: report package
  O->>D: save tasks/blackbox/events
  A->>G: report + artifacts + citations

