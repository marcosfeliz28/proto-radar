# RDR-012 · herramienta offline

- Protocolo: [RDR-012](../../tareas/RDR-012.md). Base comprobada: `d082f077d824346b291970fc95858c1397302730`.
- Datos de esta entrega: exclusivamente la demo archivada de RDR-006 y casos sintéticos. Los números de prueba no describen resultados reales. No se ejecutó ninguna observación ni se leyó la evidencia real de RDR-014.
- Salida de la demo: [demo.md](demo.md), SHA-256 `7d728b93b9c7f19ec59d1396960341e85122063623a325b3c527bb5652ec1147`. Dos ejecuciones, mismos bytes.

## Uso desde la raíz del repositorio

```bash
mkdir /tmp/rdr012-demo
python3 -B app/tools/evaluacion.py docs/evidencia/RDR-006 /tmp/rdr012-demo
cd app && python3 -B -m unittest tests.test_evaluacion_rdr012 -v
```

Entrada: un directorio con el par `episodes.json` + `results.json`, o pares en subdirectorios diarios. Para una futura evaluación supervisada, `--inicio-ms` debe ser el inicio UTC Unix en milisegundos anotado en RDR-014, nunca la fecha inferida de la primera señal. El fin excluido se sitúa al terminar los 14 días UTC completos posteriores (el día de arranque se cuenta completo si comenzó a las 00:00 UTC). El informe incluye los episodios de la fracción inicial, si la hay. No da conclusión direccional sin un snapshot que alcance ese fin, ni cuando falta cobertura reconciliada. Los episodios repetidos se deduplican por ID conservando el snapshot más reciente. Los snapshots truncados por paginación se marcan incompletos; se requieren exportaciones completas para respaldar una conclusión. Si se mezclan configuraciones, cada una se informa por separado.

Para tiempos de parada, el archivo opcional `paradas.json` en la raíz de entrada admite `{"intervals": [{"start_ms": 0, "end_ms": 1000}]}` (ejemplo sintético). Se unen solapes y se desglosa el tiempo por día. Sin registro, se informa N/D, no cero. El informe solo se crea como `informe.md` en un directorio de salida existente, sin reemplazar archivos previos. No se conecta a un servicio ni modifica la entrada.

Remuestreo reproducible: 10.000 réplicas, semilla fija 12012, bloques por día UTC de apertura, percentiles 2.5/97.5 con interpolación lineal; para sensibilidad se reaplica el mismo esquema, sumando −1 R a cada episodio de las dos categorías fijadas en el protocolo. No se modifica el motor, la aplicación, los umbrales o las fuentes.
