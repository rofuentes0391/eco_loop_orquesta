# Política de fuentes, evidencia y confianza — eco_loop_orquesta

## 1) Objetivo
Evitar errores “convincentes” y construir resultados auditables:
- Detectar **claims** (afirmaciones factuales)
- Exigir **citas** donde corresponda
- Mostrar **confianza** y **supuestos**
- Activar **QA Gate** cuando el riesgo es alto

---

## 2) Tipos de fuente (SourceType)
1) **user_provided**: datos entregados por el usuario (excel, cotización, mail, etc.)
2) **internal_doc**: documentos internos del proyecto (Drive/Notion/Repo)
3) **web**: fuentes públicas (documentación oficial, reguladores, papers)
4) **calculated**: resultado de un cálculo reproducible (fórmula/código)
5) **assumption**: supuesto explícito (no evidencia)

---

## 3) Qué requiere evidencia obligatoria
Requieren evidencia o cálculo reproducible:
- números (costos, CAPEX, OPEX, rendimientos, toneladas, potencia, caudales)
- normativa (leyes, decretos, resoluciones, límites)
- fechas y plazos regulatorios
- afirmaciones comparativas (“X es el doble que Y”)

Si no hay evidencia disponible:
- marcar el claim como **assumption**
- asignar confianza **BAJA**
- crear tarea `INVESTIGACION` o `CORRECCION_QA`

---

## 4) Niveles de confianza
- **ALTA**: cita confiable o cálculo reproducible + inputs claros
- **MEDIA**: evidencia parcial o fuente indirecta, requiere validación
- **BAJA**: sin evidencia, supuesto o información contradictoria

---

## 5) Formato de citas
Las citas se representan como `Citation` (ver schema) y se referencian en informe como:
- `[1]`, `[2]`, ... al final del documento
- cada claim indica `citation_ids` si aplica

---

## 6) Fuentes preferidas (web)
Cuando se use web:
- preferir reguladores, normas oficiales, documentación técnica oficial, papers
- evitar fuentes sin autor, blogs sin referencias, contenido promocional sin sustento

---

## 7) QA Gate y evidencia
Si:
- impacto = ALTO
- o tag incluye NORMATIVA / AUDITORIA
- o involucra HSEC / ambiental / legal / finanzas

Entonces QA Gate debe:
- listar evidencias faltantes
- exigir confirmación antes de “cerrar” decisiones
- aplicar vetos APR/ENV si corresponde

---

## 8) Registro (Caja Negra)
Decisiones/cambios/hitos/auditorías deben registrar:
- qué se decidió
- responsable
- impacto
- a quién notificar
- (ideal) evidencia asociada o supuestos

Ver `schemas/blackbox_event.schema.json`.
