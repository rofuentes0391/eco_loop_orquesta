# Arquitectura — eco_loop_orquesta

## 1) Objetivo arquitectónico
Construir una app modular que permita:
- Orquestación multi‑agente con reglas (veto APR/ENV, QA Gate)
- Validación de información con evidencia/citas
- Generación de informe + exportadores (DOCX/PDF)
- Persistencia (SQLite) y posibilidad de importar CSV legado
- API + GUI desacopladas

---

## 2) Componentes principales

### 2.1 Orchestrator (núcleo)
- Selecciona arquetipos
- Coordina contribuciones
- Integra respuesta ejecutiva
- Ejecuta QA Gate
- Envía claims al EvidenceManager
- Produce `ReportPackage`

### 2.2 EvidenceManager
- Extrae claims
- Requiere citas según política
- Asigna confianza
- Marca supuestos si falta evidencia

### 2.3 QA Gate
- Reglas de veto:
  - APR: seguridad/HSEC (veto)
  - ENV: cumplimiento ambiental/normativo (veto)
- QA: consistencia, completitud, “qué podría fallar”

### 2.4 Report Composer + Exporters
- Construye informe por secciones
- Formatea citas
- Exporta a DOCX/PDF

### 2.5 Repo (persistencia)
- SQLite como backend (futuro)
- Repo en memoria para pruebas

### 2.6 API + GUI
- API: orquesta, expone endpoints, exporta informes
- GUI: dashboard, bitácora, tareas, generación de informe

---

## 3) Diagrama de flujo (alto nivel)

```mermaid
flowchart LR
  U[Usuario] --> GUI[GUI Streamlit]
  GUI --> API[API FastAPI]
  API --> ORCH[Orchestrator]
  ORCH --> AG[Arquetipos]
  ORCH --> QA[QA Gate]
  ORCH --> EV[EvidenceManager]
  ORCH --> REP[Report Composer]
  REP --> EXP[Exporters DOCX/PDF]
  ORCH --> REPO[Repo (SQLite/InMemory)]
  EV --> REPO
  QA --> REPO
  EXP --> REPO
