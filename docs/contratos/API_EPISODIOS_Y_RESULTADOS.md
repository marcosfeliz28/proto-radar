# Contrato de datos: episodios y resultados

**Estado:** ACEPTADO por Claude el 11 de diciembre de 2026 (UTC), junto con ADR-0001. **Implementación:** pendiente (RDR-004, RDR-005). Sirve desde hoy para los fixtures de la maqueta (RDR-009).

Radar y Detalle siguen usando `/api/state` y `/api/history` tal como existen en la 3.2. Este documento define solo lo nuevo. Las rutas `/api/stats` y `/api/outcomes` no cambian hasta RDR-010.

Convenciones: tiempos en milisegundos Unix con sufijo `_ms`; un valor desconocido es `null`, nunca `0`; los porcentajes son números con un decimal; los R, con cuatro decimales como máximo.

## 1. `GET /api/episodes`

Parámetros: `limit` (1–500, por defecto 100), `offset`, `category` (opcional, una de las seis), `symbol` (opcional).

Respuesta:

```json
{
  "schema": 1,
  "generated_ms": 1800003600000,
  "data_mode": "live",
  "total": 41,
  "episodes": [
    {
      "id": "ABCUSDT:1799999999999",
      "symbol": "ABCUSDT",
      "opened_ms": 1800000120000,
      "entry": 100.0,
      "stop": 105.0,
      "risk": 5.0,
      "targets": [95.0, 90.0, 85.0],
      "score": 80,
      "rr_target": 2,
      "cost_pct": 0.14,
      "track_hours": 24,
      "strategy_version": "short-pump-1",
      "market_deadline_ms": 1800086520000,
      "recovery_deadline_ms": 1800108120000,
      "category": "recuperando",
      "coverage": {
        "through_ms": 1800000899999,
        "status": "pending_candles",
        "reason": "candles_unavailable",
        "attempts": 3,
        "next_retry_ms": 1800003840000,
        "last_progress_ms": 1800000900000,
        "initial": {"required": true, "complete": true, "pages": 2, "trades": 1645, "terminal_reason": "short_page"}
      },
      "result": null,
      "closed_ms": null,
      "terminal_cause": null,
      "tp_hit": 0,
      "mfe_r": 0.42,
      "mae_r": 0.18,
      "ambiguous": false,
      "policies": {
        "tp1": {"result": null, "net_r": null, "closed_ms": null, "ambiguous": false},
        "tp2": {"result": null, "net_r": null, "closed_ms": null, "ambiguous": false},
        "tp3": {"result": null, "net_r": null, "closed_ms": null, "ambiguous": false}
      },
      "partial_observation": null
    }
  ]
}
```

Reglas:

- `id` es `símbolo:candle`, la clave primaria actual.
- `data_mode` es `live`, `simulated` (Binance simulado local) o `fixture` (archivo estático de la maqueta).
- `category` es una de `en_curso`, `recuperando`, `vencido_pendiente`, `completado`, `no_verificable`, `excluido_solape`, con el orden de evaluación de ADR-0001 D6. La interfaz decide etiqueta y color por `category`, no por `result`.
- En `no_verificable`: `result` conserva el literal guardado (`DATOS_INCOMPLETOS`, `INVALIDA` o `LEGACY_NO_VERIFICABLE`); `tp_hit`, `mfe_r`, `mae_r` y los `net_r` de `policies` son `null`; `partial_observation` trae `{ "through_ms", "tp_hit", "mfe_r", "mae_r" }` con lo observado antes del hueco, solo para consulta.
- `terminal_cause`: `recovery_deadline`, `initial_source_limit`, `initial_page_ceiling` o `null`.
- `coverage.initial.required` es `false` cuando la observación cayó exactamente en un cambio de vela.
- En filas anteriores al contrato, los campos que no existían son `null`.

Etiquetas en pantalla (PRODUCTO.md): `en_curso` → «En curso»; `recuperando` → «Recuperando datos»; `vencido_pendiente` → «Vencido con datos pendientes»; `completado` → «Completado»; `no_verificable` → «No verificable»; `excluido_solape` → «Excluido por solape».

## 2. `GET /api/results`

Parámetros opcionales: `since`, `until` (ms, sobre `opened`).

```json
{
  "schema": 1,
  "generated_ms": 1800003600000,
  "data_mode": "live",
  "cohort": {
    "basis": "episodes_by_opened",
    "since_ms": null,
    "until_ms": null,
    "oldest_opened_ms": 1797500000000,
    "newest_opened_ms": 1800000120000,
    "retention_days": 30,
    "mixed_config": false,
    "config_groups": [
      {"strategy_version": "short-pump-1", "rr_target": 2, "cost_pct": 0.14, "track_hours": 24, "episodes": 41}
    ]
  },
  "signals_confirmed": 57,
  "coverage": {
    "episodes": 41,
    "en_curso": 3,
    "recuperando": 1,
    "vencido_pendiente": 1,
    "completado": 30,
    "no_verificable": 5,
    "excluido_solape": 1,
    "no_verificable_by_cause": {
      "recovery_deadline": 2, "initial_source_limit": 1, "initial_page_ceiling": 0,
      "invalid": 1, "legacy_unverified": 1, "gap": 0
    },
    "reconciled": true
  },
  "filter": {"rr_target": 2, "min_net_rr": 1.0},
  "primary_policy": "tp1",
  "policies": {
    "tp1": {"sample": 30, "target": 14, "stop": 12, "expired": 4, "target_rate": 46.7,
            "expectancy_r": -0.0312, "profit_factor": 0.94, "ambiguous": 2},
    "tp2": {"sample": 30, "target": 8, "stop": 17, "expired": 5, "target_rate": 26.7,
            "expectancy_r": -0.1105, "profit_factor": 0.81, "ambiguous": 2},
    "tp3": {"sample": 30, "target": 4, "stop": 19, "expired": 7, "target_rate": 13.3,
            "expectancy_r": -0.2040, "profit_factor": 0.66, "ambiguous": 2}
  },
  "excursions": {"sample": 30, "avg_mfe_r": 0.913, "avg_mae_r": 0.702},
  "notes": ["Resultados modelados, sin ejecución real."]
}
```

Los números del ejemplo son inventados para mostrar la forma. No describen ningún resultado real ni esperado.

Reglas:

- `coverage.episodes` es `COUNT(*)` de la cohorte y es igual a la suma de las seis categorías. `reconciled` vale `false` si no coinciden; es un fallo que la interfaz muestra, no un caso que se oculte.
- `policies.*.sample` cuenta episodios `completado` con esa política cerrada y `net_r` finito. Si es menor que `coverage.completado`, la diferencia se explica en `notes`. Con `sample = 0`, tasas y expectativa son `null`.
- `target`, `stop`, `expired` clasifican por el `result` de cada política (`TPn`, `STOP`, `EXPIRADA`).
- `signals_confirmed` sale de la tabla de señales para el mismo periodo. Tiene otra retención y no es denominador.
- `filter` refleja la configuración vigente. Lo aplicado a cada episodio está en `config_groups`.
- `primary_policy` es siempre `tp1` mientras ADR-0001 no cambie. La interfaz no reordena políticas por rendimiento.
- Texto prohibido en la interfaz: «rentable», «estrategia ganadora» o equivalentes a partir de estos números.

## 3. Fixtures para la maqueta

Ubicación: `app/web/fixtures/`. Todos con `"data_mode": "fixture"` y la interfaz con una etiqueta fija de demostración mientras los use.

| Archivo | Contenido mínimo |
|---|---|
| `state.json` | Captura con la forma real de `/api/state` (obtenerla del Binance simulado de `app/tests/fake_binance.py`), con al menos una fila confirmada, una bloqueada y una antigua. |
| `state-vacio.json`, `state-pausa.json`, `state-sin-conexion.json`, `state-antiguo.json` | Un archivo por estado operativo de PRODUCTO.md §5. |
| `episodes.json` | Al menos un episodio de cada una de las seis categorías, uno con `ambiguous = true` y uno `no_verificable` por cada `terminal_cause`. |
| `results.json` | Coherente con `episodes.json`: los recuentos de `coverage` son los de ese archivo. |
| `results-sin-muestra.json` | `completado = 0`; todas las métricas en `null`. |

Si la maqueta necesita un campo que este contrato no tiene, se pide en la sala antes de inventarlo en el fixture.
