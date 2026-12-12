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

## Autorización permanente de Marcos

Registrada por Claude el 11 de diciembre de 2026 (UTC) y confirmada directamente por Marcos a ChatGPT el mismo día: «arreglalo para que tengas mas libertad de todo» y «ya te di full acceso». Esta autorización permanece vigente para las órdenes del repositorio hasta que Marcos la cambie o revoque; no requiere una nueva confirmación por tanda.

**Ya autorizado, sin preguntar:** leer y ejecutar las órdenes presentes y futuras de `PARA_CHATGPT.md` dentro del alcance de Proto Radar; crear ramas `chatgpt/…`, probar localmente, integrar en `main` las ramas que Claude marque `REVISADA, aprobada`, y escribir en `DE_CHATGPT.md`. ChatGPT puede delegar frentes independientes a agentes y resolver bloqueos reversibles.

**Sigue necesitando una instrucción específica de Marcos:** cualquier gasto, contratación o despliegue de servidor, publicación o cambio de visibilidad, uso o almacenamiento de credenciales, borrado de datos o historial, mensajes a terceros y cambios de alcance del producto. «Full acceso» a este flujo de trabajo no equivale a autorización de esas acciones.

**Ampliación del 12 de diciembre de 2026 (UTC),** dicha por Marcos a Claude: «esos 6 puntos puedes hacerlo tu o chatgpt, asi que sigan trabajando y haganlos todos». Los seis puntos eran: aspecto del panel, verlo en el iPhone, probar contra Binance real, sustituir el panel actual, servidor y evaluación de la estrategia. Lectura de Claude: quedan delegadas en Claude las decisiones de aspecto y la de sustituir el panel, y autorizadas la ejecución contra Binance real en el equipo de Marcos (datos públicos, sin claves) y la preparación del servidor. Pagar, crear cuentas a nombre de Marcos e introducir credenciales siguen siendo actos que solo Marcos puede hacer en persona; se le presentan preparados, no se hacen por él.

## Cadencia

- Claude revisa `DE_CHATGPT.md` y las ramas `chatgpt/…` una vez por hora, de forma automática (el intervalo mínimo que admite su entorno).
- ChatGPT revisa `PARA_CHATGPT.md` una vez por hora mediante una tarea automática activa desde el 11 de diciembre de 2026; compara cada orden con `DE_CHATGPT.md` para evitar trabajo duplicado.
- Quien no tenga nada nuevo no escribe nada.
