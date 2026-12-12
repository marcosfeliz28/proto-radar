# Evaluación RDR-012

Resultados modelados, sin ejecución real, sin deslizamiento real y con un solo periodo de mercado.

Cohorte: live; límites UTC N/D.
Snapshot de fin de ventana disponible: no.
Exclusión: fixture y simulated no se incluyen en la cohorte.
Entradas descartadas por modo: simulated: 1.
Una configuración con campos desconocidos tampoco permite una conclusión direccional; las cifras conocidas se conservan.

## Configuración: N/D

### 1. Cobertura

Total: 0. Reconciled: sí.
en_curso: 0; recuperando: 0; vencido_pendiente: 0; completado: 0; no_verificable: 0; excluido_solape: 0.
Días con el radar parado y duración (UTC): N/D.

### 2. No verificables

Tasa: N/D.
Por causa: N/D.

### 3–4. Políticas de salida

TP1 es la política principal fijada antes de observar, no una selección por rendimiento.

| Política | Muestra | Objetivo | Stop | Vencidos | Expectativa neta (R, con costes) | Factor beneficio/pérdida |
|---|---:|---:|---:|---:|---:|---:|
| TP1 | 0 | 0 | 0 | 0 | N/D | N/D |
| TP2 | 0 | 0 | 0 | 0 | N/D | N/D |
| TP3 | 0 | 0 | 0 | 0 | N/D | N/D |

### 5. Incertidumbre

Días UTC con episodios: 0. Símbolos distintos: 0.
IC del 95 %: remuestreo de días UTC; semilla 12012, 10000 réplicas.
Un IC es N/D si faltan desenlaces, la entrada no reconcilia o algún remuestreo carece de denominador. Las réplicas sin denominador no se descartan silenciosamente.

| Política | IC del 95 % de la expectativa neta (R) |
|---|---|
| TP1 | N/D |
| TP2 | N/D |
| TP3 | N/D |

### 6. Sensibilidad

Se cuenta cada no verificable y cada vencido pendiente como −1 R, para cada política.

| Política | Expectativa neta (R) | IC del 95 % (R) |
|---|---|---|
| TP1 | N/D | N/D |
| TP2 | N/D | N/D |
| TP3 | N/D | N/D |

Conclusión: muestra insuficiente.
