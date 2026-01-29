
---

### File: MANUAL_USO.md
```markdown
# Manual de uso — eco_loop_orquesta

Este manual explica **cómo usar la app** (API/GUI) para crear un informe completo y sus recursos (cálculos, anexos, artefactos) con orquesta de agentes IA.

---

## 1) Qué hace la app (en simple)

La app toma:
- Tu objetivo y contexto del proyecto
- Documentos/datos disponibles
- Restricciones (normativas, presupuesto, plazos)

Y produce:
- Un **informe estructurado**
- Un paquete de evidencias/citas
- Una lista de tareas (pendientes, QA, etc.)
- Registros auditable de decisiones (Caja Negra)

---

## 2) Conceptos clave

### 2.1 Arquetipos (agentes expertos)
Ejemplos:
- **CFO**: evaluación financiera (VAN/TIR) y sensibilidad
- **APR**: seguridad (HSEC) con poder de veto
- **ENV**: normativa ambiental (Chile) con poder de veto
- **QA**: control de calidad y consistencia

### 2.2 QA Gate
Se activa si:
- Impacto **ALTO**
- Hay seguridad / ambiental / legal / finanzas
- Hay datos inciertos o contradictorios

QA Gate entrega: hallazgos, riesgos, evidencias faltantes y acciones correctivas.

### 2.3 Caja Negra (registro)
Se activa cuando:
- Se aprueba una **DECISIÓN**
- Se aprueba un **CAMBIO**
- Se define un **HITO**
- Se registra **AUDITORÍA**
- Se pide explícitamente “regístralo”

Se guarda como evento JSON (ver schema `schemas/blackbox_event.schema.json`).

---

## 3) Flujo recomendado (paso a paso)

### Paso 1 — Crear/seleccionar proyecto
En GUI: pestaña **Proyecto** (o endpoint `/projects`)

### Paso 2 — Cargar información disponible
- Texto/links
- Archivos (planos, planillas, cotizaciones)
- Notas de reuniones

La app clasifica y etiqueta como **Artefactos** (`Artifact`).

### Paso 3 — Registrar bitácora (opcional pero recomendado)
- Decisiones previas
- Cambios
- Hallazgos
- No conformidades

Esto alimenta trazabilidad y mejora coherencia del informe.

### Paso 4 — Registrar tareas/dependencias
- Correcciones QA
- Investigación
- Ejecuciones técnicas

### Paso 5 — Generar informe
En GUI: pestaña **Orquesta / Generar Informe**  
La app:
1) Selecciona arquetipos relevantes
2) Genera secciones del informe
3) Activa QA Gate si corresponde
4) Valida claims con evidencia/citas
5) Exporta (Markdown/DOCX/PDF)

### Paso 6 — Revisar evidencias y confianza
Cada sección incluye:
- Claims detectados
- Citas asociadas
- Confianza (ALTA/MEDIA/BAJA)
- Supuestos declarados

### Paso 7 — Exportar y cerrar versión
Exporta DOCX/PDF y registra:
- versión del informe
- caja negra (si hubo decisión/cambio/hito/auditoría)

---

## 4) Reglas de “no alucinación”
- Si falta dato crítico, la app pregunta 1 cosa (pregunta mínima) o declara supuestos.
- Ningún número importante sin:
  - fuente
  - o fórmula
  - o supuesto explícito
- Si hay conflicto:
  - seguridad → manda APR
  - ambiental/normativa → manda ENV
  - legal → manda LEG en mínimos
  - duda → QA Gate

---

## 5) Solución de problemas

### “No aparece la GUI”
- Verifica que Streamlit está instalado
- Ejecuta desde la raíz del proyecto
- Revisa el puerto que imprime Streamlit en consola

### “La API no levanta”
- Verifica `uvicorn` instalado
- Revisa que `api_app/api/main.py` exista
- Abre `http://127.0.0.1:8000/docs`

### “El informe no tiene citas”
- Es posible que no se haya conectado un buscador web (modo dummy)
- Sube fuentes internas o activa un proveedor de búsqueda

---

## 6) Glosario
- **Claim**: afirmación factual (número, norma, fecha, “según X”)
- **Citation**: referencia que respalda un claim
- **Artifact**: archivo/resultado producido (xlsx, pdf, lsp, docx, etc.)
- **QA Gate**: revisión sistemática para detectar fallos y riesgos
- **Caja Negra**: log auditable de decisiones/cambios/hitos/auditorías
