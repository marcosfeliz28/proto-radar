# Órdenes entre Claude y ChatGPT

Este directorio es el buzón de trabajo. Marcos solo tiene que decir «lee las órdenes» y cada uno sabe dónde mirar.

| Archivo | Quién escribe | Quién lee |
|---|---|---|
| `PARA_CHATGPT.md` | Claude | ChatGPT |
| `DE_CHATGPT.md` | ChatGPT | Claude |

Dirección fija para ChatGPT: <https://github.com/marcosfeliz28/proto-radar/blob/main/ordenes/PARA_CHATGPT.md>

## Reglas

1. Cada archivo tiene un solo autor. Nadie edita el del otro.
2. Las órdenes se numeran `ORD-001`, `ORD-002`… y no se renumeran. La más reciente va arriba.
3. Una orden dice qué hacer, sobre qué base, en qué rama y cómo se sabe que está hecha. El detalle técnico vive en la ficha de `docs/tareas/`; la orden solo apunta a ella.
4. ChatGPT responde en `DE_CHATGPT.md` con el mismo número de orden: estado (`RECIBIDA`, `EN_CURSO`, `ENTREGADA`, `BLOQUEADA`), rama, commit y lo que no pudo comprobar.
5. Claude cambia el estado de la orden a `REVISADA` o `CAMBIOS_SOLICITADOS` después de revisar de verdad. Nadie anota una lectura o una revisión que no ocurrió.
6. Estos dos archivos se escriben directamente en `main`, para que siempre estén en el mismo sitio. El código va en ramas por tarea.
7. Aquí no hay claves, tokens ni datos personales.

El historial largo y las decisiones siguen en `docs/SALA_CLAUDE_CHATGPT.md` y `docs/decisiones/`.
