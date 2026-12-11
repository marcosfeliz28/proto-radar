# Estado y trazabilidad de PROTO RADAR

Fecha: 10 de diciembre de 2026, America/Santo_Domingo. Documento de preparación; no contiene nuevos parches del motor.

## Fuentes

| Fuente | Procedencia y alcance |
|---|---|
| Base 3.2.0 | `app/`, importada desde el paquete entregado; hashes en `BASELINE_MANIFEST.json` y `app/SHA256SUMS.txt`. |
| Informe Claude 3.2 completo | Recuperado de GitHub: `marcosfeliz28/Bug-rep`, rama `claude/ecstatic-hypatia-2u6y42`; copia en `fuentes/AUDITORIA_V3_2_CLAUDE.md`. Blob `ec16736fd543eefbbc9db8c7666c8847b17c4af5`. |
| Informe Gemini 3.1 | Texto aportado por Marcos en el chat. El resumen siguiente no se presenta como una nueva auditoría de Gemini de la versión 3.2. |
| Revisión comparativa | Lectura y reproducciones locales realizadas por ChatGPT y sus agentes en esta conversación. No son una nueva ejecución de Binance, Telegram ni Chromium. |
| Pruebas históricas | `app/verification/summary-v32.json`: 193 casos, 186 aprobados, 7 omitidos por navegador. Claude informa 185 aprobados y 8 omitidos, incluyendo IPv6. |
| Evidencia histórica en vivo | Barrido y ensayo construido identificados en `app/verification/`. No constituyen una muestra de rentabilidad. |

## Hallazgos actuales

| ID de origen | Estado comprobado | Tarea |
|---|---|---|
| Claude N1: vela ausente sin plazo terminal | Reproducido: abierto a las 80 horas, repite solicitud y bloquea símbolo. | RDR-002 |
| Claude N2: veinte páginas acumuladas | Reproducido incluso con 20.000 registros exactos; necesita consulta terminal adicional. | RDR-003 |
| Claude N3: socket cerrado tras pausa | Reproducido si el servidor cierra sin aviso. Con reintentos se recupera; no falla necesariamente en toda pausa. | RDR-007 |
| Claude N4: demo sin aggTrades | Reproducido. Puede cerrar tras 48 horas, pero excluido; además las velas simuladas ignoran límites temporales. | RDR-006 |
| Claude N5: escritura por petición de datos | Confirmado para `/futures/data/*`; finalidad defensiva. No se midió un cuello de botella. | RDR-008 |
| Cobertura de muestra | Pendientes vencidos deben separarse de seguimientos normales; hoy pueden quedar fuera del contador de excluidos cerrados. | RDR-004 |
| Política de salida | Filtro TP2 y estadística principal TP1 requieren identidad visible. | RDR-005 |

## Hallazgos de Gemini ya tratados en 3.2

La causa original de `entry_partial`, el transporte sin reutilización, el desfase del navegador, las listas inconsistentes de objetivos/ratios, el contador independiente de datos, los valores MFE/MAE inválidos y las mezclas de reloj del escáner tienen correcciones verificables en el código importado. Eso no resuelve automáticamente los nuevos límites de cobertura.

La observación sobre `MIN_NET_RR=1` en TP2 sigue siendo matemáticamente válida y está documentada. Cambiar el umbral no demuestra una mejora económica. Las pruebas visuales realizadas por Claude se atribuyen a su informe, no a la ejecución histórica de ChatGPT.

## Precisiones que no deben perderse

- Las aproximadamente 21.600 operaciones por cinco minutos son extrapolación de 1.645 registros agregados en 22,877 segundos. La evidencia real cubrió ese tramo con dos páginas. No mide frecuencia de exclusiones durante pumps ni demuestra un momento tranquilo.
- La dirección y magnitud del sesgo por cobertura no se midieron. Existe un mecanismo que puede seleccionar observaciones según actividad; no se afirma que siempre mejore o empeore la rentabilidad publicada.
- Un minuto OHLC sigue incluyendo precios anteriores a una entrada dentro de ese minuto. Un diseño híbrido solo puede usar minutos completos posteriores y debe declarar sus ambigüedades.
- Con `offset=servidor-local`, se suma el offset al reloj local. La propuesta de restarlo en el texto de Gemini tiene signo contrario.
- El cierre temprano de descargas solo es válido con cobertura suficiente para cada política y una definición de MFE/MAE. Encontrar un precio aislado no prueba la trayectoria previa.
- Persistir la cuota solo al final de un ciclo debilita la recuperación tras fallos. Cualquier agrupación debe mantener reserva durable o garantía equivalente.
- Dos semanas de observación y un 10 % de exclusiones son propuestas del informe, no umbrales que certifiquen representatividad o rentabilidad.

## Verificación de esta preparación

Se comprueba la integridad de la importación y la coherencia de los documentos. No se atribuye a este cambio documental una nueva ejecución de las 193 pruebas, un despliegue remoto ni una validación económica. Las nuevas tareas deben adjuntar sus propios comandos y resultados al commit que realmente se pruebe.


## Publicación del espacio de construcción

Repositorio privado `marcosfeliz28/proto-radar`, rama `main`. La importación completa se verificó en `18f36396f29674e42bb3e66640fb87bbdfacff07`: 75 archivos remotos coinciden por identificador Git con la preparación local. Se conservaron los 57 hashes originales de la base. La actualización documental posterior registra este hecho. Esta comprobación es de integridad de publicación; no es una prueba nueva del motor, de Binance ni de rentabilidad.


## Revisión de Claude, RDR-000

11 de diciembre de 2026 (UTC), sobre `main` en `34b6e507187c1824f74866af2f88f47b704c2202`. Ejecutado por Claude: suite completa (193 pruebas, 0 fallos, 8 omitidas, Python 3.13.18) y reproducción de N1 y N2 con cliente falso (`docs/evidencia/RDR-000/`). No ejecutado: Binance real, Telegram, navegador, N3, N4 ni N5. La decisión está en `docs/decisiones/ADR-0001-cobertura.md`. Es una decisión de contrato; no hay cambios en `app/`.
