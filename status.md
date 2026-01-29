# STATUS

## Estado actual
- API: OK (uvicorn)
- GUI: OK (streamlit)
- Orchestrate: OK (genera ReportPackage)
- Export: MD OK, DOCX/PDF OK (si aplica)

## Decisiones
- Se renombró apps/ a api_app/ para evitar colisión de imports.
- ToolRegistry mínimo: default_tool_registry()

## Pendientes (Top 5)
1) Integrar tools: financial_excel, layout_autolisp
2) Endpoints de tool-call (si se requiere)
3) Ajustar QA Gate reglas finas
4) Mejorar evidencia/citas
5) CI básico (pytest)

## Próximo paso (1)
- Ejecutar AUDIT Paso 1 (Contrato vs Implementación)
