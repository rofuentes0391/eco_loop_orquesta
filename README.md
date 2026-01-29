# eco_loop_orquesta

Orquestador multi‑agente para apoyar integralmente la creación de **informes de proyecto** (Eco Loop y reutilizable para otros), con:
- **Arquetipos expertos** (CFO, APR, ENV, QA, etc.)
- **Reglas de veto** (APR/ENV) y **QA Gate**
- **Caja Negra** (registro auditable de decisiones/cambios/hitos/auditorías)
- **Evidencia y citas** + niveles de confianza
- **Generación de informe** (Markdown → DOCX/PDF) y artefactos (Excel financiero, AutoLISP, etc.)

> Este repositorio define primero la **arquitectura, contratos y manuales**. El código se implementa en etapas posteriores siguiendo `docs/INTERFACE_CONTRACT.md` y `docs/AGENT_MANUAL.md`.

---

## 1) Requisitos

- Python 3.11+ (recomendado 3.12)
- Git (opcional)
- VS Code (opcional)

---

## 2) Setup local (paso a paso)

### 2.1 Crear entorno virtual
**Windows (PowerShell)**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
