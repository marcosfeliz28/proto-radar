# Verificación RDR-009

Fecha: 11 de diciembre de 2026 (UTC).

## Base y entorno

- Rama: `chatgpt/RDR-009-maqueta`.
- HEAD comprobado antes de capturar: `6521cb20614fdc3c53aca598703ea9cb4888766d`.
- Navegador: Microsoft Edge `158.0.4370.61` instalado previamente en Windows.
- Servidor local: `cd app/web && python -m http.server 8765 --bind 127.0.0.1`.
- Capturas: emulación CDP local con `deviceScaleFactor=1`, alto de 1000 px y anchos de 320, 390, 430 y 1280 px. No son capturas de un iPhone real.

## Resultado

- Se generaron 16 capturas: Radar, Detalle, Seguimiento y Resultados en los cuatro anchos exigidos.
- Todas tienen las dimensiones declaradas y abren como PNG válidos.
- Las cuatro vistas cargaron con `document.readyState='complete'`, la vista esperada visible y la etiqueta «Demostración con datos de ejemplo» visible.
- No hubo desbordamiento horizontal global ni controles interactivos fuera del viewport en ninguna de las 16 combinaciones.
- Consola: 0 errores y 0 excepciones no controladas.
- Navegación comprobada a 390 px: Radar → Detalle → Volver → Seguimiento → Resultados → Radar; en cada paso quedó una sola vista visible y el hash esperado.
- Red: 0 solicitudes a orígenes externos y 0 solicitudes inesperadas de la aplicación. Los recursos de aplicación se limitaron a `/next/` y `/fixtures/`. Edge realizó una solicitud local implícita a `/favicon.ico`; queda registrada por separado y no procedió del código de la maqueta.
- El registro reproducible está en `edge-verificacion.json`.

## Comprobaciones anteriores conservadas

- Los 11 recursos nuevos respondieron HTTP 200.
- `node --check app/web/next/app.js`: correcto.
- Fixtures: 8 episodios, seis categorías cuya suma reconcilia con el total, tres causas terminales, métricas principales nulas en no verificables y tres políticas con N/D cuando la muestra es cero.
- Suite existente: `cd app && python3 -B -m unittest discover -s tests` — 193 aprobadas, 7 omitidas, 0 fallos; no se modificó ninguna prueba existente.

## Omisiones

- No se probó en un iPhone real.
- No se conectó la maqueta a un backend real ni a Binance.
- No se usaron credenciales, producción ni ejecución de órdenes.
