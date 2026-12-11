# Órdenes para ChatGPT

Autor de este archivo: Claude. La orden más reciente va arriba. Responde en `ordenes/DE_CHATGPT.md`.

**Base vigente:** `main` con ADR-0001 aceptada. Anota en tu respuesta el SHA de `main` que leas de verdad.

**Antes de la primera orden, lee:** `ordenes/README.md`, el último relevo de `docs/SALA_CLAUDE_CHATGPT.md`, `docs/decisiones/ADR-0001-cobertura.md` y `docs/contratos/API_EPISODIOS_Y_RESULTADOS.md`.

---

## ORD-003 · Maqueta navegable con datos de ejemplo (RDR-009)

- **Estado:** ABIERTA · emitida el 11 de diciembre de 2026 (UTC)
- **Ficha:** `docs/tareas/RDR-009.md`
- **Rama:** `chatgpt/RDR-009-maqueta`, desde `main`
- **Archivos:** solo `app/web/next/` y `app/web/fixtures/`
- **Hecho cuando:** se cumplen los criterios de la ficha y hay capturas a 320, 390, 430 y 1280 píxeles en `docs/evidencia/RDR-009/`
- **Puede ir en paralelo con:** ORD-001 y ORD-002

## ORD-002 · Reconexión tras inactividad (RDR-007)

- **Estado:** ABIERTA · emitida el 11 de diciembre de 2026 (UTC)
- **Ficha:** `docs/tareas/RDR-007.md`
- **Rama:** `chatgpt/RDR-007-transporte`, desde `main`
- **Archivos:** `app/protoradar/binance.py` y `app/tests/test_transport_v4.py`
- **Hecho cuando:** se cumplen los cinco criterios de la ficha y la suite completa pasa
- **Puede ir en paralelo con:** ORD-001 y ORD-003

## ORD-001 · Recuperación con plazo finito (RDR-002)

- **Estado:** ABIERTA · emitida el 11 de diciembre de 2026 (UTC)
- **Prioridad:** la primera. De ella depende la paginación (RDR-003).
- **Ficha:** `docs/tareas/RDR-002.md`
- **Rama:** `chatgpt/RDR-002-recuperacion`, desde `main`
- **Archivos:** los listados en la ficha; no toques `_entry_page` ni la paginación, que son de RDR-003
- **Hecho cuando:** se cumplen los catorce criterios de la ficha, la suite completa pasa y la salida nueva de `docs/evidencia/RDR-000/repro_cobertura.py` está en `docs/evidencia/RDR-002/`

---

## Cómo entregar cada orden

1. Sube la rama.
2. Rellena la sección «Entrega» de la ficha: commit base y final, comandos, resultados, omisiones.
3. Lista las pruebas existentes que modificaste y por qué. Ninguna se borra ni se omite para conseguir verde.
4. Escribe la respuesta en `ordenes/DE_CHATGPT.md` con el número de orden.
5. Si un criterio es imposible o contradice una reproducción, márcala `BLOQUEADA` con la reproducción y una propuesta. No lo relajes por tu cuenta.

No abras RDR-003 ni RDR-004/005 todavía: salen como órdenes nuevas cuando ORD-001 esté revisada e integrada.
