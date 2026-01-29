4.1 ReportRequest (ejemplo)
{
  "project_id": "eco-loop",
  "title": "Informe Eco Loop - Planta Reciclaje",
  "objective": "Definir y validar informe completo para planta de reciclaje industrial",
  "scope": "Diseño, proceso, HSEC, ambiental, presupuesto, cronograma",
  "location": "Chile",
  "currency": "CLP",
  "desired_formats": ["md", "docx", "pdf"],
  "requested_tags": ["DISEÑO", "NORMATIVA", "PRESUPUESTO"],
  "constraints": [
    "Cumplimiento HSEC y DS 594",
    "No inventar datos sin evidencia"
  ],
  "inputs": [],
  "orchestrator_config": {
    "max_agents": 6,
    "preferred_agents": ["APR", "ENV", "CFO", "QA"]
  }
}

4.2 Task (ejemplo)
{
  "task_id": "1730000000",
  "project_id": "eco-loop",
  "created_at": "2026-01-26T12:00:00Z",
  "de_entidad": "QA",
  "a_entidad": "PROC",
  "entregable": "Balance de masa con supuestos y sensibilidad",
  "tipo_tarea": "INVESTIGACION",
  "prioridad": "ALTA",
  "estado": "PENDIENTE",
  "tags": ["INVESTIGACION", "TECNOLOGIA"]
}

{
  "task_id": "1730000000",
  "project_id": "eco-loop",
  "created_at": "2026-01-26T12:00:00Z",
  "de_entidad": "QA",
  "a_entidad": "PROC",
  "entregable": "Balance de masa con supuestos y sensibilidad",
  "tipo_tarea": "INVESTIGACION",
  "prioridad": "ALTA",
  "estado": "PENDIENTE",
  "tags": ["INVESTIGACION", "TECNOLOGIA"]
}
4.3 BlackboxEvent (ejemplo)
{
  "event_id": "bbx-1730000000",
  "project_id": "eco-loop",
  "created_at": "2026-01-26T12:01:00Z",
  "tipo_evento": "DECISION",
  "tag": "DISEÑO",
  "descripcion": "Se aprueba layout preliminar de planta con flujo lineal",
  "responsable": "ARQ",
  "impacto": "MEDIO",
  "impacto_detectado": ["OPERACIONES", "HSEC", "AMBIENTAL"]
}
