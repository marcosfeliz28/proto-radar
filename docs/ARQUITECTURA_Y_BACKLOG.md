# PROTO RADAR — arquitectura evolutiva y plan de construcción

> Rutas de base: salvo que se indique `docs/` de coordinación, los módulos, pruebas, evidencia y README de la versión 3.2 se encuentran bajo `app/`. Las propuestas de este documento aún no están implementadas.

**Estado:** propuesta para dirección y revisión de Claude. No describe cambios ya implementados. **Base inspeccionada:** entrega 3.2.0. **Finalidad:** construir un radar de observación y seguimiento de oportunidades hipotéticas, con datos públicos y resultados explicables. La aplicación no ejecuta órdenes y no tiene rentabilidad demostrada.

## 1. Punto de partida comprobado

La base ya separa configuración, cliente de mercado, indicadores, análisis, escáner, seguimiento, persistencia, servidor y panel. Conserva SQLite con WAL, cuotas y pausas persistentes, conexiones HTTP reutilizables, filtros de microestructura y protección del DOM. El manifiesto de entrega y la evidencia deben preservarse como referencia, no sustituirse al crear una nueva versión. Fuentes: `app/protoradar/`, `app/web/`, `app/verification/summary-v32.json`, `app/docs/REVISION_V3_2.md`.

Los informes no evalúan la misma versión: Gemini describe 3.1.0 y Claude revisa 3.2. Los defectos originales de entrada dentro de vela, transporte sin reutilización y reloj del navegador tienen correcciones reales en 3.2. Las reproducciones posteriores identificaron dos defectos pendientes: una vela ausente puede mantener un seguimiento abierto más allá de su horizonte sin plazo terminal; el límite acumulado de veinte páginas puede impedir terminar la cobertura inicial, incluso con exactamente veinte mil registros. Fuentes: `app/protoradar/scanner.py`, `app/protoradar/tracker.py`, `app/protoradar/config.py`; reproducciones de la revisión compartida en esta conversación.

También están pendientes la demo sin operaciones agregadas y la reutilización de sockets cerrados silenciosamente tras inactividad. La escritura del contador de cuota antes de peticiones `/futures/data/*` es intencional; su posible coste debe medirse antes de modificar la garantía. Fuentes: `app/tests/fake_binance.py`, `app/protoradar/binance.py`.

Estos hechos permiten empezar diseño e implementación. No permiten presentar el porcentaje de aciertos como prueba de ventaja económica.

## 2. Arquitectura propuesta: conservar y delimitar responsabilidades

| Componente existente | Responsabilidad que se conserva | Evolución propuesta |
|---|---|---|
| `config.py` | Validación y parámetros explícitos | Incorporar plazos y presupuestos de recuperación, con límites y procedencia guardada. |
| `binance.py` | Transporte, reloj, cuota y pausas | Renovar sockets inactivos; mantener todos los intentos dentro del control de cuota. |
| `indicators.py` / `analysis.py` | Cálculo y explicación de señales | Versionar reglas y costes; separar objetivo del filtro y política de salida evaluada. |
| `scanner.py` | Descubrimiento y asignación de trabajo | Separar presupuesto del barrido y recuperación; continuar por cursor sin hambre entre símbolos. |
| `tracker.py` | Evolución determinista de observaciones | Añadir finalización explícita por cobertura agotada; ninguna pérdida o ganancia inventada. |
| `storage.py` | Persistencia y consultas | Migraciones aditivas, cohortes y motivos de exclusión consultables. |
| `server.py` | API y contenido web | Mantener rutas existentes; añadir campos versionados para cobertura y políticas. |
| `app/web/` | Interfaz y presentación | Radar, detalle, seguimiento y resultados adaptados a móvil y escritorio. |
| `notify.py` | Avisos opcionales | Usar elegibilidad por fila y avisos deduplicados; diferenciar señales y resultados modelados. |

No se justifica sustituir toda la base por otro framework antes de cerrar los defectos identificados. Un nuevo módulo solo debe extraer una responsabilidad concreta y contar con pruebas que preserven el comportamiento existente. WebSocket, calibración automática y paralelización amplia son ampliaciones posteriores, sujetas a una necesidad medida.

**Código y ejecución son destinos distintos.** GitHub será la fuente del código, decisiones y revisiones. El proceso que consulta el mercado y conserva SQLite necesita una computadora o servidor en funcionamiento. La disponibilidad remota para iPhone exige un despliegue separado, autenticación y TLS; publicar archivos estáticos en GitHub no pone en marcha el escáner. La base actual solo admite loopback en `Config.from_env()`.

## 3. Contratos que Claude debe cerrar antes de programar recuperación

> **Cerrados el 11 de diciembre de 2026 en ADR-0001.** Esta sección conserva la propuesta original; donde difiera, manda la ADR. Diferencias principales: plazo único de recuperación más límite de fuente para el tramo inicial, regla de intento terminal, operaciones no almacenadas con huella encadenada y rutas nuevas `/api/episodes` y `/api/results` en lugar de ampliar `/api/stats`.

### 3.1 Tiempo, cobertura y resultado

Cada observación conservará entrada observada, niveles, horizonte, versión de estrategia, costes y política de salida. Esos valores quedan congelados al abrirse. Una migración no puede reinterpretar silenciosamente resultados antiguos.

Se distinguirán tres conceptos: **horizonte del mercado**, **plazo de recuperación** y **resultado modelado**. El horizonte limita los datos utilizados para evaluar el movimiento. La recuperación puede continuar un tiempo adicional sin extender el horizonte financiero. El plazo por tramo debe respetar la disponibilidad de la fuente: el tramo inicial de operaciones agregadas y las velas posteriores no tienen por qué compartir la misma fecha límite.

Estados propuestos: observación activa, recuperación pendiente, cierre verificable y cierre no verificable. Un cierre no verificable guardará motivo, instante y datos faltantes; su rentabilidad será nula en el sentido de ausencia de valor (`null`), no cero ni −1R. Liberará el bloqueo operativo del símbolo y conservará la historia para auditoría.

Campos propuestos: `market_deadline_ms`, `recovery_deadline_ms`, `next_retry_ms`, `last_progress_ms`, `recovery_attempts`, `coverage_reason`, `strategy_version` y `exit_policy`. Claude fijará nombres finales, valores por defecto y tratamiento de registros heredados mediante una decisión de arquitectura.

### 3.2 Paginación y presupuesto

El presupuesto renovable por ciclo controla peticiones; el cursor persistido controla progreso. Un número acumulado de páginas no debe convertirse en una espera irreversible mientras la fuente todavía permita recuperar datos. Se conservarán límites explícitos de recursos y una fecha terminal, con reparto entre observaciones.

La cobertura solo termina cuando existe evidencia suficiente: página corta o vacía, o registros posteriores al intervalo. Un lote exactamente lleno necesita permitir la siguiente consulta de comprobación. Reiniciar debe continuar desde el mismo punto sin duplicar eventos. Una pausa 429/418 mantiene el progreso y evita nuevas peticiones durante la pausa.

El almacenamiento incremental deberá mantener secuencia y evidencia verificables. Si se compactan operaciones ya procesadas, conservar el checkpoint y la versión del cálculo; no descartar datos necesarios para reproducirlo sin definir antes una política de evidencia.

### 3.3 Estadísticas con denominador visible

La API presentará señales, episodios únicos, seguimientos activos dentro del horizonte, pendientes vencidos, cierres verificables y cierres no verificables. Las categorías de seguimiento serán mutuamente excluyentes dentro de una cohorte identificada. El número de señales no se confundirá con el de episodios: hoy varias confirmaciones pueden pertenecer al mismo seguimiento.

Toda métrica indicará periodo, política de salida, versión de estrategia, muestra elegible y cobertura. Los límites de retención y consulta deben mostrarse: actualmente la estadística trabaja con una selección de cierres retenidos y un máximo de 5.000. Los pendientes no pueden desaparecer del balance por no haber cerrado. Fuente: `storage.py:stats()` y `save_signals()`.

Filtrar por TP2 y mostrar expectativa de TP1 es posible si se etiqueta; no demuestra el rendimiento de TP2. La propuesta es un selector de política explícito con métricas separadas, sin mezclar políticas ni seleccionar retrospectivamente la mejor como resultado de la estrategia.

## 4. Backlog inicial con aceptación comprobable

Las tareas de implementación están **propuestas**, no terminadas. La importación y la comprobación local y remota de RDR-001 ya están realizadas; la revisión de los contratos RDR-000 y las nuevas correcciones siguen pendientes. ChatGPT implementa; Claude decide el contrato y revisa la evidencia.

| ID | Prioridad / dependencia | Entrega y criterio de aceptación |
|---|---|---|
| RDR-000 | Decidida / base disponible | Dirección inicial de Claude: `docs/decisiones/ADR-0001-cobertura.md` (aceptada), `docs/contratos/API_EPISODIOS_Y_RESULTADOS.md` y tareas en `docs/tareas/`. Base revisada: `34b6e507187c1824f74866af2f88f47b704c2202`. |
| RDR-001 | Realizada / ninguna | Base importada y verificada: 57 hashes originales conservados y 75 archivos remotos coincidentes en `18f36396f29674e42bb3e66640fb87bbdfacff07`. Fuentes y límites identificados; no constituye revisión de Claude ni nueva ejecución de la suite. |
| RDR-002 | P0 / 000, 001 | Cerrar recuperación con plazo finito. Vela nunca disponible termina como no verificable, libera símbolo y no inventa PnL; reintentos crecen en espera; reinicios conservan el plazo. **Estado: LISTA. Ficha: `docs/tareas/RDR-002.md`.** |
| RDR-003 | P0 / 000, 001; contrato conjunto con 002 | Renovar presupuesto de paginación. Casos 19.999, 20.000, 20.001 y secuencia mayor completan con varios ciclos o finalizan explícitamente por una causa documentada; sin atasco por el antiguo tope. **Estado: LISTA tras integrar RDR-002. Ficha: `docs/tareas/RDR-003.md`.** |
| RDR-004 | P0 / 002, 003 | Cobertura de cohortes en API y panel. Cada episodio aparece en una categoría; pendientes vencidos visibles; exclusiones por razón; denominadores reconciliados con la base y retención declarada. **Estado: LISTA tras integrar RDR-003; se entrega junto con RDR-005. Ficha: `docs/tareas/RDR-004-005.md`.** |
| RDR-005 | P1 / 001; integración con 004 | Política de salida y costes identificados. TP1, TP2 y TP3 tienen resultados independientes; filtro elegido visible; no se agregan configuraciones incompatibles sin advertencia. **Ficha conjunta con RDR-004.** |
| RDR-006 | P1 / contratos 002–005 | Demo determinista. Respeta tiempo, límites y paginación; completa TP, stop, expiración, pausa y recuperación; las velas concuerdan con las operaciones agregadas. **Estado: LISTA; ficha `docs/tareas/RDR-006.md`, orden ORD-012.** |
| RDR-007 | P1 / 001 | Conexión tras inactividad. Servidor local cierra socket sin aviso; nueva petición recupera según contrato explícito, también con `RETRIES=0`; ninguna recuperación evita cuotas o pausas. **Estado: LISTA, en paralelo. Ficha: `docs/tareas/RDR-007.md`.** |
| RDR-008 | P2 / 001 | Medir SQLite. Registrar tiempo y commits del contador bajo carga representativa. Optimizar solo si existe impacto; reinicio o fallo no reduce artificialmente cuota consumida. |
| RDR-009 | P1 / API acordada; puede avanzar con fixtures | Interfaz navegable. Cuatro vistas, datos de ejemplo etiquetados, estado vacío/error/pausa/antigüedad, navegación móvil y escritorio; copiar solo filas vigentes y completas. **Estado: LISTA, en paralelo. Ficha: `docs/tareas/RDR-009.md`.** |
| RDR-010 | P1 / 004–007, 009 | Integración real del panel. Datos y estados corresponden a API; pruebas de navegador ejecutadas con consola limpia y evidencia por pantalla; las omisiones permanecen visibles. |
| RDR-011 | P1 / 010 | Preparación operativa. Documentar proceso persistente, almacenamiento, respaldo/restauración, autenticación y TLS; probar la dirección final desde iPhone antes de declarar acceso remoto terminado. |
| RDR-012 | Investigación / 004, 005 y muestra verificable | Evaluación de estrategia. Definir cohorte y política antes del análisis; informar costes, exclusiones y dependencia. Ningún número de tests ni caso construido se etiqueta como rentabilidad demostrada. |

## 5. Propuestas del informe que requieren decisión

Cerrar la descarga al alcanzar stop o TP3 puede ahorrar datos, pero requiere demostrar cobertura continua desde la entrada hasta el evento, cerrar correctamente cada política y definir hasta dónde se miden MFE/MAE. No basta encontrar un precio favorable en una página aislada.

Un modelo híbrido con velas de un minuto solo debe usar minutos completos posteriores a la entrada; el minuto inicial sigue necesitando resolución suficiente. OHLC no demuestra orden intravela: cualquier cambio de precisión exige explicitar ambigüedad y versionar el modelo, sin mezclar silenciosamente resultados.

Guardar la cuota únicamente al final del barrido puede perder consumo tras un fallo. Si se agrupan escrituras, debe existir una reserva durable previa o garantía equivalente. La propuesta de observar dos semanas y vigilar un 10 % de exclusiones puede servir como alarma operativa; ninguno de esos umbrales acredita por sí solo representatividad o rentabilidad. Son propuestas del informe, no criterios estadísticos validados.

## 6. Orden de construcción y revisión

**Primera entrega:** base trazable, contrato de cobertura y maqueta navegable con fixtures. Arquitectura y diseño pueden avanzar juntos; la maqueta no debe fingir conexión viva.

**Segunda entrega:** recuperación finita, paginación continuable y métricas de cobertura, junto con la demo que reproduce los escenarios. La revisión de Claude se concentra en los contratos y las regresiones que motivaron el cambio.

**Tercera entrega:** panel conectado, recuperación de transporte y comprobación real de navegador. Después se prepara el acceso remoto y se verifica en el dispositivo del usuario.

Cada entrega identificará commit base y final, archivos modificados, motivo, criterios cumplidos, comandos ejecutados, resultados y limitaciones. Una prueba omitida no cuenta como aprobada. Una captura no sustituye probar una interacción; un ensayo con setup construido no sustituye una señal espontánea. Si una revisión revela un defecto, se abre una tarea vinculada a su reproducción y se comprueba específicamente el arreglo.

El trabajo puede declararse funcional para observación cuando los recorridos acordados terminan y los fallos operativos se muestran con precisión. La validación de una ventaja económica es una etapa distinta y no se presume por haber completado la construcción.
