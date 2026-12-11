# ORD-013 / RDR-010 · Evidencia del panel conectado

Las cuatro vistas se abrieron en Chromium 158.0.8127.108 (Google Chrome headless en Windows) contra el servidor Python del radar y el proveedor Binance simulado en localhost. La base SQLite temporal recibió episodios sintéticos para poder recorrer las categorías, la paginación y la cohorte mixta. Las capturas usan un viewport móvil emulado de 390 × 844 píxeles CSS con entrada táctil y uno de escritorio de 1280 × 960. Son capturas de página completa.

| Vista | 390 px | 1280 px |
|---|---|---|
| Radar | [captura](390-radar.png) | [captura](1280-radar.png) |
| Detalle | [captura](390-detalle.png) | [captura](1280-detalle.png) |
| Seguimiento | [captura](390-seguimiento.png) | [captura](1280-seguimiento.png) |
| Resultados | [captura](390-resultados.png) | [captura](1280-resultados.png) |

La navegación automatizada comprobó «Datos simulados», el acceso a Detalle desde Radar, el historial, las seis categorías, el filtro HTTP, carga con `offset=20`, el refresco sin solapar peticiones a la misma ruta y la conservación del filtro, las filas cargadas y el desplazamiento. Se registraron las URL y errores de consola de las cuatro vistas en los dos tamaños. Todas las peticiones del navegador fueron a su propio origen y no hubo solicitudes de fixtures ni errores de consola en el recorrido normal. La prueba de desconexión abortó una petición de forma deliberada para verificar la recuperación. Se probaron también pausa, pérdida de conexión al proveedor, antigüedad, vacío, reconciliación fallida, muestra cero y modo `live` con respuestas locales.

Con Playwright Python y un Chromium instalado:

```powershell
cd app
$env:RADAR_TEST_CHROMIUM = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:RADAR_NEXT_EVIDENCE = (Join-Path (Split-Path $PWD) 'docs\evidencia\RDR-010')
python -B -m unittest tests.test_next_v4 -v
```

En Linux (Ubuntu 24.04 en WSL), `python3 -B -m unittest discover -s tests -v` informó 234 pruebas, 0 fallos y 8 omitidas. Las omisiones corresponden a 7 pruebas de Chromium del panel actual y 1 de este panel por falta de Playwright Python en ese entorno. En Windows pasaron las 2 pruebas específicas de RDR-010 con Chromium. En un recorrido aparte con el servidor estático de Python, Chromium mostró la etiqueta de ejemplo y el escenario vacío al cambiar el selector. Todas las peticiones de datos de ese recorrido fueron a fixtures. Se revisaron las capturas generadas. Queda pendiente la prueba en un iPhone real.


## ORD-014 · Episodio recién abierto

| Seguimiento | Captura |
|---|---|
| Móvil emulado, 390 × 844 | [PUMPUSDT en curso](390-seguimiento-ord014.png) |
| Escritorio, 1280 × 960 | [PUMPUSDT en curso y observación parcial](1280-seguimiento-ord014.png) |

Chrome 158.0.8127.108 en Windows, con Playwright y los dos servidores en localhost. `Scanner.scan_once()` abrió PUMPUSDT al analizar el proveedor simulado. `/api/episodes` entregó el episodio en `en_curso` con `coverage.reason=initial_trades_not_fetched`, que Seguimiento muestra como «Operaciones iniciales pendientes de descarga». Los demás episodios de estas capturas se prepararon en la base SQLite temporal para recorrer cobertura, paginación y resultados. En escritorio, la observación parcial muestra «0,5 R» y «0,1 R».

El recorrido dirigido comprobó Detalle con «1,25 R» y «0,14 %», la nota de excursiones en Resultados y las cuatro vistas sin desbordamiento horizontal, errores de consola durante la navegación normal, peticiones a fixtures ni peticiones fuera del origen local. Para reproducirlo, usa los comandos anteriores con `RADAR_NEXT_EVIDENCE` apuntando a un directorio temporal. Las capturas se revisaron visualmente. Sigue pendiente la prueba en un iPhone real.
