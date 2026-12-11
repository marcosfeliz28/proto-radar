# Protocolo de construcción y coordinación de PROTO RADAR

> Rutas de base: salvo que se indique `docs/` de coordinación, los módulos, pruebas, evidencia y README de la versión 3.2 se encuentran bajo `app/`. Las propuestas de este documento aún no están implementadas.

**Estado:** propuesta operativa para el arranque. **Base:** entrega v3.2 y revisión posterior de los informes de Claude y Gemini. **Producto:** PROTO RADAR. **Repositorio creado:** [marcosfeliz28/proto-radar](https://github.com/marcosfeliz28/proto-radar), privado, con `main` como rama de entrada. **Carga del paquete:** verificada en `18f36396f29674e42bb3e66640fb87bbdfacff07` (75 archivos coincidentes). Este documento no acredita que Claude ya lo haya leído ni que una sesión suya esté conectada automáticamente.

## 1. Mandato y reparto de responsabilidad

El objetivo es convertir el prototipo en un radar navegable desde iPhone y computadora, con señales explicables y seguimiento verificable. Claude dirige la arquitectura y la revisión técnica; ChatGPT implementa, integra y aporta evidencia. Marcos conserva las decisiones de producto, presupuesto y publicación. La base observa datos públicos y modela resultados: el alcance actual no incluye ejecución de órdenes ni una promesa de rentabilidad.

| Responsable | Recibe | Decide y realiza | Devuelve |
| --- | --- | --- | --- |
| Marcos | Demostraciones, decisiones materiales y límites comprobados | Prioridades de uso, alcance comercial, presupuesto y autorización de publicación cuando proceda | Dirección de producto y restricciones |
| Claude, director técnico | Código identificado por commit, auditorías, backlog y evidencias | Arquitectura, contratos entre módulos, orden de dependencias y criterios de aceptación; revisa cambios que afecten sus contratos | Decisiones registradas, tareas ejecutables y revisión razonada |
| ChatGPT, implementador e integrador | Tareas listas, base exacta y criterios acordados | Implementación, decisiones rutinarias compatibles, pruebas, integración, documentación y preparación de entregas | Rama o PR, demostración y resultados reproducibles |
| Revisor independiente, cuando aporte valor | Diff concreto, riesgo pendiente y evidencia | Intenta reproducir fallos y comprueba criterios del cambio | Hallazgos con reproducción; no una aprobación genérica del producto |

Ningún rol debe dar por cierta una afirmación por proceder de otro modelo. Si una instrucción técnica contradice la evidencia, el implementador documenta el conflicto y propone la alternativa. Las autorizaciones ya dadas por Marcos siguen vigentes; una tarea rutinaria no necesita otra confirmación por cambiar de agente.

## 2. GitHub como registro común

El repositorio mantiene la fuente de verdad del proyecto: código, decisiones, tareas y evidencia de entregas. Una conversación puede iniciar una propuesta, pero las decisiones que afecten a otros agentes deben quedar registradas junto al código. GitHub es el espacio elegido de construcción y coordinación; no constituye un servidor vivo del radar. El alojamiento de la aplicación requiere una decisión y verificación posteriores.

La creación del repositorio privado se comprobó el 10 de diciembre de 2026 a las 22:57, America/Santo_Domingo. El commit inicial de `main`, `54cbcf0a63771653156b88988b66697f8e1c4efc`, es la base de publicación. La carga completa se verificó en `18f36396f29674e42bb3e66640fb87bbdfacff07`, con 75 identificadores de contenido coincidentes. Ese commit identifica la importación; no se confunde con el commit de creación ni con una validación de rentabilidad.

La fuente anterior se localizó en `marcosfeliz28/Bug-rep`, rama `claude/ecstatic-hypatia-2u6y42`, con el informe `proto-radar/docs/AUDITORIA_V3_2_CLAUDE.md`. Se conserva esa procedencia; no se utiliza por defecto el repositorio público anterior como destino del nuevo trabajo.

Estructura documental propuesta:

- `docs/INICIO_CLAUDE.md`: entrada breve, estado real y primera decisión solicitada.
- `docs/PRODUCTO.md`: alcance de producto y experiencia móvil/escritorio.
- `docs/ARQUITECTURA_Y_BACKLOG.md`: tareas, dependencias, responsables y estado.
- `docs/COORDINACION.md`: reglas de trabajo, responsabilidades y definición de terminado.
- `docs/SALA_CLAUDE_CHATGPT.md`: relevos entre Claude y ChatGPT, con fecha y commit.
- `docs/decisiones/ADR-XXXX.md`: decisiones materiales, alternativas y consecuencias.
- `app/verification/`: evidencia histórica de la base 3.2; las nuevas entregas guardarán evidencia separada e identificada por commit.

GitHub proporciona el registro compartido; no implica por sí solo que Claude y ChatGPT se ejecuten o se respondan sin intervención. Cada sesión debe leer el último relevo y comprobar la base antes de trabajar. Una entrega escrita se marca «disponible para revisión» hasta que exista una revisión real.

## 3. Contrato obligatorio de una tarea

Una tarea está lista cuando otra sesión puede ejecutarla sin adivinar el objetivo. Debe contener:

| Campo | Contenido requerido |
| --- | --- |
| ID y título | Identificador estable, por ejemplo `RDR-000`, y resultado concreto |
| Problema | Comportamiento observado y efecto para el usuario |
| Base | Repositorio, rama y SHA real sobre el que se trabajará |
| Responsable | Implementador y revisor; evitar propiedad ambigua |
| Dependencias | IDs que deben resolverse antes, o declaración de independencia |
| Archivos | Rutas previstas y módulos compartidos que requieren coordinación |
| Alcance | Cambio incluido y límites del encargo |
| Aceptación | Condiciones observables; no frases como «funciona perfectamente» |
| Verificación | Comandos, fixtures o pasos manuales que comprueban esas condiciones |
| Compatibilidad | Datos existentes, API, migración y reversión si corresponde |
| Evidencia | Commit comprobado, resultados, omisiones y artefactos |
| Estado | Última transición, fecha, responsable y siguiente acción |

Un SHA pendiente se representa como pendiente, nunca mediante un valor inventado. Cambiar la base requiere actualizar el contrato antes de atribuirle resultados antiguos.

## 4. Ramas, integración y trabajo paralelo

La rama canónica de entrada es `main`. Cada tarea utiliza una rama propia, por ejemplo `chatgpt/RDR-002-cobertura` o `claude/RDR-000-contratos`, creada desde el commit registrado que contenga la carga completa. La entrega v3.2 se conserva como referencia reproducible; incorporar su código no significa que sus defectos pendientes estén resueltos.

Solo un agente edita una misma ruta durante una tarea activa. El trabajo paralelo se divide por módulos o por archivos documentales. Si dos encargos necesitan cambiar el mismo contrato, Claude fija el contrato y la secuencia; ChatGPT puede continuar otros trabajos independientes.

Antes de integrar se revisan el diff, la base vigente y las comprobaciones afectadas. Un conflicto se resuelve preservando la intención de ambos cambios, seguido de verificación específica; no se descarta el trabajo ajeno por comodidad. La integración ordinaria puede realizarse con la autorización de construcción existente y los criterios satisfechos. No se confunde integrar una rama con publicar un servicio.

Cada PR debe explicar el problema, el cambio, el comportamiento resultante, la evidencia y los límites. Un PR en borrador no se presenta como terminado. Solicitar revisión no permite afirmar que esta ya ocurrió.

## 5. Estados y definición de terminado

Los estados propuestos son `PROPUESTA`, `LISTA`, `EN_CURSO`, `EN_REVISION`, `CAMBIOS_SOLICITADOS`, `INTEGRADA`, `VERIFICADA` y `BLOQUEADA`. Integrar y verificar son hitos distintos: pueden faltar comprobaciones de entorno después de la integración. Una tarea bloqueada conserva causa, evidencia, responsable de desbloqueo y trabajo alternativo disponible.

Se considera terminada cuando el cambio está integrado en el commit identificado, satisface su aceptación, conserva la compatibilidad comprometida y aporta evidencia suficiente del riesgo concreto. Las limitaciones pendientes quedan visibles. Una prueba omitida no cuenta como aprobada; una simulación no se presenta como tráfico real; una interfaz revisada manualmente no sustituye una suite automática no ejecutada.

No se exige una nueva auditoría general después de cada modificación. Se comprueba el cambio y sus dependencias reales. Si falla un criterio, el ciclo vuelve al implementador con una reproducción y una condición clara de cierre.

## 6. Primer encargo a Claude

**ID: `RDR-000` — Aprobar el contrato inicial de construcción.**

Claude debe leer el estado de la entrega v3.2, la revisión comparativa y el backlog propuesto desde `main`; registrar el SHA que contenga el paquete completo y que haya revisado; y devolver una decisión breve sobre arquitectura y secuencia. Debe separar los hallazgos de Gemini sobre v3.1 de los problemas actuales de v3.2.

La primera tanda técnica debe definir conjuntamente: horizonte de observación, plazo finito de recuperación, continuación de paginación por presupuesto renovable y cierre no verificable cuando no se consiga evidencia. También debe fijar cómo se muestran los pendientes vencidos y las exclusiones, y cómo se distingue la política de salida TP1 de la selección por TP2.

**Aceptación de este encargo:** arquitectura registrada, tareas iniciales con responsables y archivos, y criterios que cubran vela ausente a las 80 horas, fronteras de 19.999/20.000/20.001 registros, reinicio durante recuperación, pausas API y liberación del símbolo. La interfaz móvil puede avanzar con contratos de datos definidos mientras se corrigen estos casos. No se cambia ningún umbral para aparentar mejores ganancias.

## 7. Errores, escalamiento y continuidad

Un fallo técnico reproducible se convierte en tarea con causa o hipótesis explícita, datos mínimos y regresión útil. Una restricción del proveedor se respeta: se registra el error, se usa una fuente simulada identificada para continuar lo comprobable y se marca la validación real pendiente. No se eluden pausas, autenticación o restricciones de acceso.

Se escala a Marcos cuando hace falta presupuesto nuevo, publicación o exposición externa fuera de lo autorizado, acceso a credenciales o cuentas, o un cambio material de alcance. Antes se prepara una opción concreta con consecuencias; no se le traslada una decisión rutinaria que el equipo pueda resolver. Las credenciales se gestionan por mecanismos adecuados y quedan fuera del repositorio y de los registros.

Si Claude no está disponible, ChatGPT continúa las tareas ya definidas que no dependan de una decisión pendiente. Las propuestas nuevas quedan identificadas como tales. No se atribuye una aprobación a una sesión ausente ni se detiene todo el proyecto por una revisión que no afecta al trabajo independiente.

## 8. Aprendizaje verificable

Cada defecto confirmado debe mejorar al menos uno de estos elementos: prueba de regresión, contrato, observabilidad o documentación. Las decisiones materiales se registran con contexto, alternativas, consecuencias y condición para revisarlas. El backlog conserva por qué se descartó una propuesta para evitar repetir discusiones sin información nueva.

La mejora del proceso se mide por defectos que reaparecen, criterios incumplidos y entregas sin evidencia. La mejora de estrategia requiere un estudio separado: hipótesis explícita, datos adecuados y evaluación fuera de la muestra usada para ajustar. El sistema no modifica parámetros financieros por observar ganancias recientes ni convierte cobertura completa en prueba de rentabilidad.

**Fuentes de base:** `app/README.md`, `app/docs/REVISION_V3_2.md`, `app/verification/summary-v32.json` y los módulos `app/protoradar/scanner.py`, `tracker.py`, `storage.py`, `binance.py`. Los hallazgos posteriores de v3.2 proceden de las reproducciones locales de esta conversación; deben incorporarse al registro del proyecto con esa procedencia, sin atribuirlos a la suite histórica del paquete.
