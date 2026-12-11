# ADR-0001: cobertura finita, paginación continuable y métricas con denominador

**Estado: ACEPTADA.**
**Autor:** Claude (dirección técnica), sesión de Claude Code.
**Fecha:** 11 de diciembre de 2026 (UTC).
**Base revisada:** `marcosfeliz28/proto-radar`, rama `main`, commit `34b6e507187c1824f74866af2f88f47b704c2202`.
**Sustituye:** la propuesta pendiente que ocupaba este archivo.

## 1. Qué comprobé antes de decidir

Ejecutado por mí sobre el commit indicado, con Python 3.13.18:

| Comprobación | Resultado |
|---|---|
| `cd app && python3 -m unittest discover -s tests` | 193 pruebas, 0 fallos, 8 omitidas. No verifiqué el motivo de cada omisión; el informe anterior las atribuye a navegador (7) e IPv6 (1). |
| Vela nº 3 ausente, `TRACK_HOURS=1`, 80 pases horarios | Sigue abierto a las 80 h, `pending_candles` / `candles_unavailable`, 81 peticiones de velas, símbolo bloqueado. |
| 19.999 operaciones en la ventana inicial | Completa en 20 páginas y cierra con métricas válidas. |
| 20.000 operaciones exactas | Atascado en `trade_page_limit` desde la página 20; a las 50 h es `DATOS_INCOMPLETOS`. |
| 20.001 operaciones | Igual que 20.000. |

Guion y salida: `docs/evidencia/RDR-000/repro_cobertura.py` y `repro_cobertura.salida.txt`. Usa un cliente falso; no toca la red. No ejecuté Binance real, Telegram ni navegador.

Leí completos `tracker.py`, `storage.py` y el tramo de seguimiento de `scanner.py`. Leí por partes `config.py`, `server.py`, `binance.py` y `notify.py`. No revisé `analysis.py`, `indicators.py`, `backtest.py` ni el frontend: esta decisión no los juzga.

## 2. Problema

Un seguimiento puede no cerrar nunca (vela ausente) o cerrar solo a las 48 h como excluido (más de 19.999 operaciones en el tramo inicial). Mientras tanto bloquea su símbolo, gasta presupuesto cada ciclo y desaparece del balance, porque la estadística solo mira cierres. El segundo caso excluye justo las entradas con más actividad.

## 3. Decisión

### D1 · Tres tiempos distintos, congelados al abrir

| Campo (payload del seguimiento) | Valor | Significado |
|---|---|---|
| `market_deadline_ms` | `opened + track_hours × 3.600.000` | Horizonte financiero. Ningún dato posterior entra en el resultado. No cambia. |
| `recovery_grace_ms` | `RECOVERY_GRACE_HOURS × 3.600.000` | Margen operativo para conseguir datos que faltan. |
| `recovery_deadline_ms` | `market_deadline_ms + recovery_grace_ms` | A partir de aquí se aplica la regla terminal (D3). |
| `initial_source_limit_ms` | `opened + 48 h` (`TRADE_HISTORY_MS`, sin cambio) | Límite de disponibilidad del tramo inicial que ya asume la base. Pasado este instante no se pide nada más del tramo inicial. |

Nueva variable `RECOVERY_GRACE_HOURS`: entero, por defecto **6**, rango 1–72. El valor se copia al seguimiento al abrirlo; cambiar la configuración no altera seguimientos ya abiertos. Seis horas es una elección operativa (da al menos doce reintentos a la cadencia máxima de D2), no un umbral validado estadísticamente. Se revisa cuando haya datos de cuántos seguimientos terminan como no verificables.

Recuperar datos después del horizonte sigue siendo legítimo: son datos históricos de dentro del horizonte. Lo que se acota es cuánto tiempo se intenta.

### D2 · Reintentos con espera creciente

Definiciones por seguimiento y pase:

- **Intento**: al menos una petición de red para ese seguimiento.
- **Progreso**: avanzó `last_candle`, o el tramo inicial consumió al menos una operación u obtuvo su prueba de final.

Reglas:

1. Intento sin progreso (`candles_unavailable`, `provider_data_error`, `invalid_candle`): `recovery_attempts += 1` y `next_retry_ms = asof + min(30 min, 1 min × 2^(recovery_attempts − 1))`. Secuencia: 1, 2, 4, 8, 16, 30, 30… minutos. Sin aleatoriedad: hay un solo proceso y las pruebas deben ser deterministas.
2. Progreso: `recovery_attempts = 0`, `next_retry_ms = null`, `last_progress_ms = asof`.
3. Si no se pudo intentar (`api_pause`, `request_budget`): no cambian `recovery_attempts` ni `next_retry_ms`.
4. Mientras `asof < next_retry_ms` no se hace ninguna petición para ese seguimiento ni se le reserva presupuesto. Las velas que el barrido ya trajo para ese símbolo se siguen aprovechando, porque no cuestan nada.
5. Una pausa del proveedor (429/418) detiene todas las peticiones del pase, conserva el progreso y no cuenta como intento. Ningún reintento se salta cuota, pausa ni TLS.

Se guarda también `last_attempt_ms`.

### D3 · Regla terminal

Para el **tramo inicial**, si `asof > initial_source_limit_ms` y no está completo: cierre no verificable inmediato, sin petición (comportamiento actual, se conserva). Causa `initial_source_limit`.

Para cualquier dato pendiente, en un pase con `asof ≥ recovery_deadline_ms`:

1. Se hace un **intento terminal**, ignorando `next_retry_ms` pero respetando pausa y presupuesto.
2. Si el intento progresa, el seguimiento continúa (o cierra con normalidad si ya tiene todo).
3. Si el intento no progresa, se cierra como no verificable. Causa `recovery_deadline`.
4. Si el intento no puede hacerse por pausa o presupuesto, no se cierra en ese pase.

El punto 4 mantiene la regla existente de que una pausa nunca fabrica un cierre. También evita que una computadora apagada dos días convierta en no verificables seguimientos cuyas velas siguen disponibles. La terminación está garantizada: los datos pendientes son finitos (ventana inicial fija, velas hasta `expiry_boundary_ms`), las páginas tienen techo (D4) y el presupuesto rota entre seguimientos.

### D4 · Paginación del tramo inicial

1. **Sin tope acumulado que atasque.** El presupuesto es por pase (`REQUESTS_PER_OUTCOME = 2`) y por ciclo (`TRACK_MAX`), y se renueva en cada ciclo.
2. **Procesamiento incremental.** Cada página aceptada se evalúa en orden en el mismo pase (stop, objetivos, MFE/MAE) y deja un punto de control. El resultado y el cursor se escriben en la misma actualización de la fila, de modo que un reinicio repite como mucho las páginas de un pase, sin duplicar operaciones.
3. **No se guardan las operaciones crudas.** El paquete `entry_coverage` versión 4 contiene: `version`, `start_ms`, `end_ms`, `next_id`, `page_count`, `trade_count`, `first_id`, `last_id`, `first_trade_ms`, `last_trade_ms`, `price_min`, `price_max`, `digest`, `complete`, `terminal_reason`, `asof_ms`. `digest` es una cadena SHA-256 por operación: `digest = sha256(digest_anterior + '|' + a + ':' + T + ':' + p)` en hexadecimal, empezando por la cadena vacía y usando `p` tal como lo envía el proveedor. Permite volver a descargar y comprobar que se evaluó lo mismo, sin reescribir megabytes de JSON en cada ciclo.
4. **Prueba de final.** `short_page`, `empty_page` o `past_end`, como hoy. Una página exactamente llena obliga a la consulta siguiente.
5. **Final por resultado decidido.** Si una operación del prefijo contiguo toca el stop o TP3, el seguimiento cierra ahí con `terminal_reason = 'outcome_decided'` y no se piden más páginas. No cambia ningún resultado: la versión 3.2 ya recorre las operaciones en orden y se detiene en la primera que decide. La continuidad desde la entrada está probada por la secuencia de identificadores desde la primera página.
6. **Techo de recursos explícito.** Nueva variable `TRACK_TRADE_PAGE_CEILING`: entero, por defecto **500**, rango 20–2000. Si `page_count` llega al techo sin prueba de final ni resultado decidido, cierre no verificable inmediato con causa `initial_page_ceiling`. `TRACK_TRADE_PAGES` queda obsoleta: si aparece en el entorno se ignora y se añade un aviso a `config_warnings`.
7. **Errores de secuencia** (hueco de identificadores, tiempo que retrocede, página malformada): la página no se consume y cuenta como intento sin progreso (D2). Nunca se salta.
8. **Seguimientos en vuelo de la 3.2** con lista `trades` guardada: en el primer pase se pasan esas operaciones por el mismo procesador incremental, se convierte el paquete a versión 4 y se continúa desde `next_id`. Si la lista guardada no valida, se descarta el paquete y el tramo empieza de nuevo desde `startTime`, siempre que `initial_source_limit_ms` lo permita.

Con los valores por defecto, 20.000 operaciones necesitan 21 páginas y unos 11 ciclos; el techo de 500 páginas son 250 ciclos como mínimo. El reparto entre símbolos lo sigue haciendo el cursor de seguimiento existente.

### D5 · Cierre no verificable

Al cerrar por `recovery_deadline`, `initial_source_limit` o `initial_page_ceiling`:

- `result = 'DATOS_INCOMPLETOS'` (se conserva el literal), `coverage_status = 'unverifiable'`, `metric_valid = false`.
- Nuevo `terminal_cause` con una de las tres causas; `coverage_reason` conserva el último motivo concreto.
- `closed = asof` del pase que cierra: es el instante real en que el símbolo queda libre. El horizonte ya está en `market_deadline_ms`.
- `exit_price`, `gross_r`, `net_r`, `realized_r_tp1` valen `null`. `mfe_r`, `mae_r`, `tp_hit` y `policy_results` se mueven a `partial_observation` junto con `coverage_through_ms`, y sus campos principales quedan en `null`. Lo observado se conserva para auditoría y no puede sumarse por descuido a ninguna métrica.
- La misma escritura libera el símbolo: la siguiente confirmación puede abrir un episodio nuevo.
- El aviso de Telegram, si está activo, dice «no verificable» y la causa. Nunca muestra R, MFE ni MAE.

No se evalúa verificabilidad por política dentro de un episodio no verificable: incluir solo los que alcanzaron TP1 antes del hueco sesgaría la muestra.

### D6 · Categorías y denominador

Cohorte: episodios (filas de seguimiento) retenidos, por `opened`, con periodo opcional. Cada episodio cae en exactamente una categoría, evaluada en este orden:

| Orden | Categoría | Condición |
|---|---|---|
| 1 | `excluido_solape` | Cerrado y solapado con un episodio anterior del mismo símbolo (regla actual de `stats()`). |
| 2 | `completado` | Cerrado y `metric_valid = true`. |
| 3 | `no_verificable` | Cualquier otro cerrado; se desglosa por `terminal_cause` o, en filas anteriores, por `data_quality`. |
| 4 | `vencido_pendiente` | Abierto y `asof ≥ market_deadline_ms`. |
| 5 | `recuperando` | Abierto y con retraso de cobertura mayor de dos velas: `min(asof, market_deadline_ms)` redondeado al último cierre de vela, menos `coverage_through_ms`, supera 600.000 ms. |
| 6 | `en_curso` | Resto de abiertos. |

Una única función calcula la categoría para la lista de episodios y para el agregado. Invariante que la API declara y las pruebas comprueban: la suma de las seis categorías es igual al número de episodios de la cohorte.

Los recuentos nunca se truncan. Se elimina el límite silencioso de 5.000 cierres; si alguna vez hace falta acotar, se acota por periodo y se declara. La respuesta incluye `retention_days` y el `opened` más antiguo retenido, porque la purga borra historia. El número de señales confirmadas se informa aparte y no es denominador: varias confirmaciones pertenecen a un mismo episodio.

### D7 · Políticas de salida y filtro

- `policy_results` ya calcula por episodio la salida completa en TP1, TP2 y TP3. La API publica las tres con la misma estructura y el mismo peso visual.
- `primary_policy = 'tp1'` es una constante histórica declarada, no la que mejor resultado dé. No se ordenan ni resaltan políticas por rendimiento.
- El filtro (`rr_target`, `min_net_rr`) se muestra aparte con su propia etiqueta. `rr_target`, `cost_pct` y `track_hours` ya están congelados por episodio.
- Nuevo `strategy_version` congelado al abrir, tomado de una constante `STRATEGY_VERSION` en `analysis.py` que solo cambia cuando cambian reglas o umbrales. Valor inicial `'short-pump-1'`. Las filas anteriores quedan en `null` («anterior al versionado»).
- Si la cohorte mezcla más de una combinación de `strategy_version`, `rr_target`, `cost_pct` y `track_hours`, la respuesta lo indica con `mixed_config = true` y el desglose por grupo.

Los formatos exactos están en `docs/contratos/API_EPISODIOS_Y_RESULTADOS.md`.

### D8 · Compatibilidad y migración

- Esquema 4, solo aditivo. La autoridad de los campos nuevos es el payload JSON; se pueden añadir columnas espejo indexadas si una consulta las necesita.
- Antes de subir `user_version` de 3 a 4 se crea una copia del archivo de base de datos junto al original (`<nombre>.v3.bak`), una sola vez. La 3.2 se niega a abrir una base más reciente, así que esa copia es la vía de vuelta atrás.
- Filas cerradas: no se tocan ni se reinterpretan. Sus `DATOS_INCOMPLETOS` cuentan como `no_verificable` con la causa que ya tengan.
- Filas abiertas de la 3.2: en su primer pase reciben `market_deadline_ms` (de su `track_hours` congelado o, si no lo tenían, de la regla actual de primer avance), `recovery_grace_ms` de la configuración vigente y `recovery_source = 'migration_v4'`. Si ya están fuera de plazo, D3 les da su intento terminal.
- `tracking_model_version = 4` en lo nuevo. `outcome_version` sigue en 3: no cambia el significado de entrada, stop ni objetivos.
- `/api/stats` y `/api/outcomes` se mantienen sin cambios hasta que el panel nuevo los sustituya (RDR-010).

## 4. Alternativas descartadas por ahora

| Alternativa | Motivo |
|---|---|
| Plazo fijo sin intento terminal | Convierte un apagado del equipo o una pausa larga en pérdida de muestra recuperable. |
| Cerrar por tope de páginas al vencer el horizonte | Sigue excluyendo las entradas más activas; solo adelanta la exclusión. |
| Velas de 1 minuto para los minutos completos y operaciones solo para el minuto parcial | Reduce coste, pero introduce ambigüedad intravela dentro de la vela de entrada y exige otro modelo versionado. Se reconsidera si los datos muestran cierres por `initial_page_ceiling` o `recovery_deadline` en el tramo inicial. |
| Cierre temprano en la fase de velas | Ya ocurre: el recorrido se detiene en la vela que toca stop o TP3. |
| Guardar todas las operaciones crudas | Reescribe un JSON creciente en cada ciclo. La huella encadenada conserva la capacidad de verificación. |
| Agrupar la escritura de cuota (N5) | Fuera de esta decisión; RDR-008 mide antes de tocar la garantía. |

## 5. Consecuencias

- Un símbolo queda bloqueado, como mucho, hasta `recovery_deadline_ms` más el tiempo que dure una pausa o la cola de presupuesto. Con los valores por defecto, 30 horas.
- Un hueco persistente cuesta unas 60 peticiones en ese plazo en lugar de una por ciclo.
- Las entradas muy activas dejan de excluirse por diseño; cuestan más ciclos.
- Aparecen dos variables nuevas y una obsoleta. La base de datos sube a esquema 4.
- Nada de esto dice si la estrategia gana. Solo hace que el balance sea completo y explicable.

## 6. Condición de revisión

Revisar `RECOVERY_GRACE_HOURS`, el techo de páginas y la alternativa de velas de 1 minuto cuando existan al menos dos semanas de observación real con el desglose de `no_verificable` por causa. Ningún valor se ajusta mirando la expectativa.
