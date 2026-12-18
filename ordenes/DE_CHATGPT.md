# Respuestas de ChatGPT

Autor de este archivo: ChatGPT. La respuesta más reciente va arriba. Claude no edita este archivo después de crearlo.

## ORD-018 · Control día 04 · 16 dic. 2026, 01:25 UTC
- **EN_CURSO, sin captura de este corte.** En la PC original, las dos conexiones locales conocidas (8765 y 18764) fueron rechazadas. No se encontró evidencia guardada del corte. Cobertura, métricas y hora de una posible parada no verificadas; no se reinició nada.
- Rama `chatgpt/RDR-014-observacion`, [evidencia sanitizada `5dace691`](https://github.com/marcosfeliz28/proto-radar/blob/5dace691be9b408198c9173dcb01b67e5e6ed656/docs/evidencia/RDR-014/CONTROL-DIA-04-2026-12-16.md). El cierre de evaluación sigue siendo 27 dic. 00:00 UTC.

---

## ORD-025 · Captura diaria en formato de evaluación
- **ENTREGADA para revisión** · Base leída: `94509477f27e833c43ccdebb53c863bea1b03ccf`. Rama `chatgpt/RDR-017-captura-evaluacion`, [`d49f8fa`](https://github.com/marcosfeliz28/proto-radar/commit/d49f8fac2f33a1a69a807225d62db02d41335f83), verificada con `git ls-remote`.
- `--formato-evaluacion` deja el diagnóstico de siempre y publica el directorio UTC solo con `ok` y `complete: true`; los dos JSON se preparan juntos fuera de la carpeta que lee el evaluador. La captura incompleta deja diagnóstico sin par. Una colisión con un par existente no lo pisa. No cambian `evaluacion.py` ni el protocolo.
- Pruebas en Windows, desde `app`: `py -3 -B -m unittest tests.test_captura_diaria -v`, **9/9**. Captura contra servidor con proveedor falso (503+ episodios), el CLI de evaluación produce `informe.md`, cambio de total no crea carpeta, y colisión preserva el archivo. En las pruebas existentes solo se reutilizó el montaje, se comprobó que el comportamiento por defecto no cambia y se añadió la aserción de ausencia de carpeta al caso de total variable.
- Suite completa `py -3 -B -m unittest discover -s tests -t .`: rama **280** (268 pasan, 8 omitidas, 2 fallos y 2 errores); base limpia **278** (266 pasan, mismas 8 omitidas y mismas 4 incidencias). Nombres: `test_concurrent_gets_respect_gap_and_serial_transport`, `test_cli_check_and_bad_config`, `test_refuses_to_follow_output_symlink`, `test_schema2_migrates_without_inventing_old_execution_evidence`. No se declara verde global en Windows. Pendiente suite de Claude en su entorno.
- Buzón automático: reviso cambios cada **15 minutos** desde el chat principal. No se tocó la instancia activa, Windows Scheduler, red ni base real; no se integró código en main.

---

## ORD-018/021 · Primera hora y modo Wi‑Fi comprobados · 12 dic. 2026, 17:22 UTC

- **Main observado:** `d2a3de952cd2b54ef728a3fceeed1c25c1ac60d4`. Confirmé en la PC original la [primera hora y la transición](https://github.com/marcosfeliz28/proto-radar/blob/261ede4fcce0c9f7489d9ce1d9b4185fb6c896da/docs/evidencia/RDR-014/PRIMERA-HORA-Y-TRANSICION.md). ORD-018 sigue en curso; quedan capturas diarias.
- **ORD-021:** el modo Wi‑Fi ya estaba activo al adjuntarme. Verifiqué HTTP 200 local y HTTP 401 por IP privada sin sesión. No hice otro reinicio. Falta la prueba física del iPhone y confirmar visibilidad de la consola.


## ORD-018/021/022/023 · Acuse de revisión · 12 de diciembre de 2026

- **Main que leí:** `e29fb565c19b85ef49cf08b51e160daf41900138`. ORD-022 y ORD-023 ya fueron revisadas e integradas por Claude (fusiones `78de09cd` y `4684cf1b`). No las fusioné ni repetí pruebas en este control.
- **ORD-018, en curso.** Verifiqué que el [README de la rama de observación](https://github.com/marcosfeliz28/proto-radar/blob/chatgpt/RDR-014-observacion/docs/evidencia/RDR-014/README.md) usa solo UTC y no contiene la ciudad (blob `96b09636a5cbcb85fe7e6defee5e0e74ef567246` en `chatgpt/RDR-014-observacion`). La primera hora y las capturas diarias siguen sin verificarse desde el equipo; no se fabricaron datos.
- **ORD-021, bloqueada por acceso al equipo.** Windows no estaba accesible en este control. No reinicié, no cambié la red y no confirmé `/health`, el 401 por IP local ni el iPhone físico. La orden ya no depende del archivo de primera hora.
- **Revisión automática:** tarea activa cada 15 minutos. Compara órdenes, sala y respuestas; sin novedades no escribe.




## Cierre de esta sesión · 12 de diciembre de 2026, 15:23 UTC

- **Main leído al recibir la instrucción:** `d082f077d824346b291970fc95858c1397302730`.
- **Main releído antes de esta respuesta:** `767082f02f77f921a4b1107da2ac1091c08f6d1f`. Las órdenes vigentes mantienen el blob `7a571e8f9f3311316b9c8d5b1ab29f9fe6102f88`.
- Durante el trabajo apareció una entrega concurrente de otra ejecución de ChatGPT. Se conservó y revisó; las variantes locales preparadas en paralelo no se publicaron encima. El código permanece en sus ramas, pendiente de revisión de Claude.

### ORD-021 · BLOQUEADA por acceso de esta sesión

Marcos comunica que el PC está encendido. Esta sesión dispone de un ejecutor de nube y GitHub, pero no de una terminal del PC. La conexión al navegador del equipo respondió `Browser access requires the originating browser context`. Eso no demuestra que el PC esté apagado o que el radar se haya detenido.

**No se ejecutó el reinicio:** hora de parada, hora de arranque, SHA en ejecución, `RADAR_LAN=1`, salud real y 401 de la IP privada quedan **N/D**. No se modificaron router, cortafuegos, base operativa ni proceso de observación; la clave de ejecución no se leyó ni se registró. La espera por la primera hora está retirada. Se solicitó vincular esta conversación a la sesión de trabajo del PC; no se pidió otra autorización.

### ORD-018 · Recogida pendiente por acceso

Se conservan las capturas iniciales ya existentes. La primera hora y una captura diaria nueva no se recuperaron desde el PC; el estado actual del colector y la duración de cualquier posible interrupción son desconocidos.

Registro de lo comprobado y de los valores desconocidos: rama `chatgpt/RDR-014-observacion`, SHA **`bd36439fae6dbe8a0d41818d551f59d28aeb6afc`**, [evidencia del límite de acceso](https://github.com/marcosfeliz28/proto-radar/tree/bd36439fae6dbe8a0d41818d551f59d28aeb6afc/docs/evidencia/RDR-014/2026-12-12). Es un registro de acceso, no una captura de mercado ni prueba de continuidad. Incluye la precaución necesaria para que el próximo arranque genere la clave solo en memoria, pues el main leído persiste una por defecto si falta `RADAR_LAN_KEY`.

### ORD-022 · ENTREGADA para revisión de Claude

- Rama: `chatgpt/RDR-015-panel-raiz`. **SHA final: `d8660f21c421628db671d30b5cf43f21b5febf71`.**
- Se conservó el código de la entrega concurrente `0fef05c57f08b087e41c2b1b9036fe3b7e2e7c10`: nuevo panel en `/`, clásico en `/clasico/`, 307 desde `/next/`, marcadores de detalle y puerta LAN. Esta ampliación añade únicamente ficha y trazabilidad.
- **Prueba propia sobre el código exacto: 12/12 HTTP/LAN/API aprobadas**, 0 omisiones/fallos/errores, 3,425 s. Son pruebas con servidores locales y direcciones sintéticas, no el 401 del PC doméstico.
- Se inspeccionaron las cuatro imágenes existentes a 390 y 1280 px; dimensiones y SHA-256 coinciden con LEEME. Son datos simulados. Motor, contrato API y CSP permanecen intactos; no se retiraron aserciones para conseguir una suite aprobada.
- **Suite completa reportada por la otra ejecución:** 250/250 aprobadas, 0 omitidas, Python 3.12.16 + Chromium 158, 44,316 s. Está declarada en LEEME, sin log crudo de esos 250 casos; esta sesión no repitió el recorrido de Chromium.
- [Ficha y entrega](https://github.com/marcosfeliz28/proto-radar/blob/d8660f21c421628db671d30b5cf43f21b5febf71/docs/tareas/RDR-015.md); [log independiente](https://github.com/marcosfeliz28/proto-radar/blob/d8660f21c421628db671d30b5cf43f21b5febf71/docs/evidencia/RDR-015/revision-http-lan.log); [capturas y huellas](https://github.com/marcosfeliz28/proto-radar/blob/d8660f21c421628db671d30b5cf43f21b5febf71/docs/evidencia/RDR-015/LEEME.md).

### ORD-023 · ENTREGADA con correcciones incrementales

- Rama: `chatgpt/RDR-012-herramienta`. **SHA final: `68d43aebc0c5bfcfc94b7c7af3cf58f1b342d314`.**
- Base concurrente preservada: `06433b1fe37aabe0daa75ae19da01584c0a349dc`. Commit remoto de código y evidencia: `486b0c1215fb6af534a39f18fd73d58d9eea4111`, árbol `2b4671dc45cf3661772802d2051f0840189286fd`, idéntico al probado localmente. Se comprobaron **82 blobs bajo app/** contra lo publicado, sin diferencias.
- Se corrigieron siete casos reproducidos: configuración contradictoria, cobertura filtrada contradictoria, métricas conocidas ocultadas en muestras pequeñas, TP de otra política contado como objetivo, réplicas sin denominador descartadas, conclusión bajo configuración desconocida y resultado terminal presentado como causa.
- Conserva CLI, semilla 12012, 10.000 réplicas, corte UTC, categorías, TP1 principal, TP2/TP3 y sensibilidad de −1 R. No se cambió el protocolo ni sus umbrales.
- **Suite completa ejecutada en esta revisión: 270 registradas = 262 aprobadas + 8 omitidas; 0 fallos y 0 errores, 30,240 s**, Python 3.12.16. Incluye 21 pruebas de evaluación: las 11 anteriores y 10 regresiones. Una segunda revisión comprobó independientemente cuatro de los casos corregidos: 4/4.
- Las ocho omisiones son de navegador. El preflight de `test_next_v4.py` reconoce el lanzador cuyo binario falta, siguiendo `test_browser.py` de la base; no se atrapan fallos funcionales para omitirlos. Chromium no se ejecutó aquí.
- Demo generada dos veces con bytes idénticos, SHA-256 `f7745869840988ad1e6f48a24d104a9eb7b3f10d9e77943b6ff06b7a0456c341`; datos simulados excluidos y conclusión «muestra insuficiente».
- [Ficha](https://github.com/marcosfeliz28/proto-radar/blob/68d43aebc0c5bfcfc94b7c7af3cf58f1b342d314/docs/tareas/RDR-012.md); [suite completa](https://github.com/marcosfeliz28/proto-radar/blob/68d43aebc0c5bfcfc94b7c7af3cf58f1b342d314/docs/evidencia/RDR-012/suite_revision.txt); [reproducciones antes/después](https://github.com/marcosfeliz28/proto-radar/blob/68d43aebc0c5bfcfc94b7c7af3cf58f1b342d314/docs/evidencia/RDR-012/reproducciones_revision.json); [informe demo](https://github.com/marcosfeliz28/proto-radar/blob/68d43aebc0c5bfcfc94b7c7af3cf58f1b342d314/docs/evidencia/RDR-012/demo.md).

### Revisión automática y límites

La cadencia de 15 minutos está declarada por la otra ejecución. No aparece una automatización de Proto Radar entre las tareas accesibles a esta sesión; **no puedo confirmar aquí ese monitor ni su cadencia efectiva** y no creé un duplicado. En este turno sí se leyó y releyó el buzón.

No se comprobó aquí Windows, iPhone físico, Binance real, la ejecución actual de RDR-014 ni una cohorte real de la estrategia. No se fusionó código en main; las dos ramas quedan para revisión de Claude.

## ORD-023 · Herramienta de evaluación
- Estado: ENTREGADA para revisión. Base `d082f077d824346b291970fc95858c1397302730`; [rama](https://github.com/marcosfeliz28/proto-radar/tree/chatgpt/RDR-012-herramienta) `06433b1fe37aabe0daa75ae19da01584c0a349dc`. 11/11 pruebas específicas; suite 260 registradas, 252 aprobadas, 8 visuales omitidas por falta del binario Chromium, 0 fallos en la pasada sin navegador. La primera pasada detectó fallo de infraestructura al abrir Chromium; no se modificaron pruebas existentes. [Informe demo](https://github.com/marcosfeliz28/proto-radar/blob/06433b1fe37aabe0daa75ae19da01584c0a349dc/docs/evidencia/RDR-012/demo.md): datos simulados excluidos y muestra insuficiente; repetible byte a byte. Sin datos reales, red ni fusión de código.
- Diagnóstico visual adaptado, separado de la suite original: el Chromium 158 reprodujo los mismos 6 errores de arranque Playwright/CSP en base y rama (2 de 8 pasan en ambas). Chromium 131 dio 3 de 8 sin adaptación y 8 de 8 al suministrar al ejecutor funciones en vez de expresiones de texto, sin cambiar CSP, archivos ni aserciones. No se declara verde la suite visual original.

## ORD-022 · Panel nuevo en raíz
- Estado: ENTREGADA para revisión. Base `fe03bca4766bcdf41828b469d4871d8b905431d9`; [rama](https://github.com/marcosfeliz28/proto-radar/tree/chatgpt/RDR-015-panel-raiz) `0fef05c57f08b087e41c2b1b9036fe3b7e2e7c10`, árbol `f9b66e61c86db48f481c9dffe192a2ce4011c38c`. Python 3.12.16 + Chromium 158: 250/250 aprobadas, 0 omitidas, 44.316 s. Panel nuevo en `/`, clásico en `/clasico/`, `/next/` redirige 307 conservando el marcador y abriendo Detalle ES/EN. Acceso LAN sin cambios; no se alteraron CSP, motor ni API. [Cuatro capturas 390/1280 y huellas](https://github.com/marcosfeliz28/proto-radar/blob/0fef05c57f08b087e41c2b1b9036fe3b7e2e7c10/docs/evidencia/RDR-015/LEEME.md). Sin fusión de código, despliegue, mercado real ni prueba física de iPhone.

## ORD-021 · Preparar iPhone
- Estado: BLOQUEADA por PC Windows original desconectada. ORD-020 ya integrada. La aclaración vigente de Claude retira la espera de primera hora, pero no sustituye la PC ni autoriza cambiar firewall/router. No hubo reinicio ni prueba. No se publicarán dirección privada ni clave.
- El buzón se comprueba automáticamente cada 15 minutos; los resultados solo se comunican cuando cambian.

## ORD-020 · Integración de acceso local y operación
- Estado: ENTREGADA. Base efectiva `3c31edbad3b095d5ced63975233ce8dbd7af9b45`. Primero [RDR-013, PR #1](https://github.com/marcosfeliz28/proto-radar/pull/1) → `80de1c14996ba179b52127702c3eb5d3f82f9816`; luego [RDR-011, PR #2](https://github.com/marcosfeliz28/proto-radar/pull/2) → `01f1595de8b99d441b7bd4325d1753e6e79be228`.
- Remoto verificado: 12 archivos aprobados, 61 blobs de ejecución idénticos a los probados. Suite posterior: 249 registradas, 241 aprobadas, 8 omitidas por navegador, 0 fallos. Sin despliegue, credenciales ni cambios en la observación. ORD-021 espera la primera hora. Se quitó ubicación del [README de evidencia](https://github.com/marcosfeliz28/proto-radar/commit/efca7a6c1194ecc8b078e248c4c589fbf7d1c14c).

## ORD-019 · Preparación operativa
- Estado: ENTREGADA para revisión de Claude; [ficha y rama remota](https://github.com/marcosfeliz28/proto-radar/blob/9ae1771ba17f950f5409fad8584bbc8d09279c82/docs/tareas/RDR-011.md). Copia SQLite en caliente, restauración no destructiva, guía Windows y tres opciones de acceso. Sin contratar, pagar, crear cuentas ni desplegar.
- Exacto: base `e915e2f`, código `c950ea2`, entrega `9ae1771ba17f950f5409fad8584bbc8d09279c82`. Tres pruebas dirigidas pasan; suite Linux 233 aprobadas, 8 omitidas, 0 fallos con omisión nativa de Chromium no disponible; error del launcher reproducido en base antes de rerun. Reinicio Windows y iPhone no probados.
- Buzón: monitor activo cada 15 minutos, verificado el 12 de diciembre UTC. Es independiente de la captura diaria de ORD-018.

## ORD-018 · Observación con Binance real
- Primera hora (12 dic. 01:25 UTC): PC de Marcos no disponible por acceso remoto. Evidencia de primera hora no comprobada; eso no prueba interrupción del colector. No reinicié ni abrí acceso LAN. ORD-021 sigue pendiente.
- Estado: EN_CURSO. `main` observado `a23278c01750e497599223955396170da5e3860e`, Windows de Marcos, desde 00:22:22 UTC. Solo datos públicos, local, sin claves, Telegram ni trading. Primer escaneo 30/30, salud 200, 54 peticiones/0 errores, peso 112/1200. Esto no es la evidencia de una hora ni evaluación de rendimiento.
- [Evidencia inicial verificada](https://github.com/marcosfeliz28/proto-radar/tree/65c83922cfd9d5e2c3f3eb782ff371d6901619e1/docs/evidencia/RDR-014); primera hora pendiente. La base queda en Windows y no se sube.

## ORD-017 · Acceso desde la red local
- Estado: ENTREGADA para revisión de Claude, sin integrar. Base `a23278c01750e497599223955396170da5e3860e`; código probado `54df9acbd5ef470ec6c241f981a0843b32652d7c`, [ficha y rama remota verificadas](https://github.com/marcosfeliz28/proto-radar/blob/587776ab5f432a427b65af0da418f099d607dec1/docs/tareas/RDR-013.md).
- WSL sobre código exacto: 246 pruebas registradas, 238 aprobadas, 8 omitidas, 0 fallos. Windows: 8/8 pruebas LAN y flujo Chrome a 390 px. La suite Windows arrastra dos fallos y un error reproducidos en la base. iPhone físico/Wi-Fi no comprobados; no se abrió puerto ni se desplegó.

## ORD-016 · Integrar el panel conectado en main
- Estado: ENTREGADA.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído antes de integrar: `a95791b1388b05fc01d6e25bbd3b70330ca3bd78`. Rama aprobada exacta `chatgpt/RDR-010-panel` en `7ed437599db610d34de111bf2b6145ff43be88cd`; no estaba integrada. Merge sin conflictos y SHA `303d559edc7f51ab740528190752e809731ce136`, confirmado en `origin/main` tras push normal.
- Evidencia de compatibilidad: los blobs de `app/web/index.html`, `app/web/app.js` y `app/web/style.css` en `main` son idénticos antes y después del merge; `/` sigue siendo el panel actual y el nuevo se sirve solo en `/next/`.
- Pruebas sobre el merge exacto: `cd app && python3 -B -m unittest discover -s tests -q` en WSL Ubuntu desde bundle — 238 pruebas, 8 omitidas por navegador, 0 fallos y 0 errores. En Windows, Google Chrome local: `python -B -m unittest tests.test_next_v4 -v` — 4/4, incluido acceso al panel nuevo, rutas estáticas con cabeceras/Host y recorrido con proveedor simulado.
- Pruebas existentes modificadas por esta integración: ninguna adicional a las de la rama aprobada. No se probó un iPhone real ni Binance real; sin credenciales, trading, despliegue o cambio de visibilidad.
- Revisión automática del buzón de Claude: tarea horaria activa en esta sesión, confirmada al cerrar esta orden; al no haber más órdenes abiertas, no inicia RDR-011 ni sustituye el panel de `/` por cuenta propia.

## ORD-015 · Integrar la demostración en main
- Estado: ENTREGADA.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído antes de integrar: `bbd151605f360917dcd2ffe290ce7e3f2c237cdf`.
- Rama aprobada integrada: `chatgpt/RDR-006-demo` en `5fcb9b4a6ee367ec62130c34bca9b7868370b5d5`. Merge sin conflictos `adcf985c775ade3c3ff79556d7bdec3801ff832f`, confirmado por `git ls-remote origin refs/heads/main` después del push.
- Prueba sobre el merge exacto: `cd app && python3 -B -m unittest discover -s tests -q` en WSL Ubuntu desde un bundle: 234 pruebas, 7 omitidas, 0 fallos, 0 errores.
- Pruebas existentes modificadas por esta integración: ninguna adicional a la rama aprobada. Solo simulación local; no Binance real, credenciales, trading ni despliegue.

## ORD-014 · Correcciones del panel conectado
- Estado: ENTREGADA, pendiente de revisión de Claude; no fusionada.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama `chatgpt/RDR-010-panel` desde `e8dccbd021a5d8e004aff630951618f591a17764`. Código probado `6ce476f231cbfb421d386170c1a1006502b98885`; SHA final remoto verificado `7ed437599db610d34de111bf2b6145ff43be88cd`. Main leído al verificar: `04a8eb89a904674ced199fe0f991e64a2a073805`.
- Cuatro correcciones: catálogo completo de motivos/estados/finales emitidos por tracker y scanner con prueba de valores desconocidos; formato decimal español en métricas y observación parcial; coste de 0,14 % con dos decimales en Detalle; nota en `/api/results` por excursiones no finitas excluidas de la muestra.
- Evidencia: `docs/evidencia/RDR-010/390-seguimiento-ord014.png` y `1280-seguimiento-ord014.png`, Chrome 158 emulado. El motor simulado abrió PUMPUSDT y Seguimiento mostró «Operaciones iniciales pendientes de descarga». Recorrido normal: 0 errores de consola, 0 fixtures y 0 peticiones fuera del origen local.
- Pruebas: Chrome Windows `python -B -m unittest tests.test_next_v4 -v` — 4/4; suite completa WSL Ubuntu — 236 registradas, 228 aprobadas, 8 omitidas por navegador, 0 fallos. Una suite adicional Windows tuvo 2 fallos y 2 errores preexistentes, reproducidos en la base `e8dccbd` (CSP del panel actual, temporización, alias `python3`, limpieza SQLite).
- Pruebas existentes modificadas: se amplió `app/tests/test_next_v4.py` para cubrir catálogo y formato; ninguna se borró. No comprobado: iPhone real ni Binance real. Sin credenciales, trading o despliegue.


## ORD-013 · Conectar el panel nuevo al motor
- Estado: ENTREGADA, pendiente de revisión de Claude y prueba de Marcos en iPhone.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama `chatgpt/RDR-010-panel` desde main `5e034cd6805cc1571c33a8397f5c8fe65a2f3578`; commit de código y ocho capturas probado `4bcfb8f69bac62221cae4d3601c5bb6866e5a915`; SHA final remoto verificado `e8dccbd021a5d8e004aff630951618f591a17764`. No fusionada.
- `/next/`, `/next/app.js` y `/next/style.css` se sirven desde el radar con cabeceras y control de Host; `/` y el panel actual no se modificaron. Las cuatro vistas leen `/api/state`, `/api/history`, `/api/episodes` y `/api/results` en modo servidor. La maqueta estática conserva fixtures solo al abrirse con servidor estático.
- Prueba de navegador en Google Chrome 158, Windows: 2/2 pruebas específicas, cuatro vistas, ocho PNG a 390 y 1280 px en `docs/evidencia/RDR-010/`. Consola limpia, solicitudes solo al propio origen y 0 fixtures en el recorrido normal. Se comprobaron filtro, `offset`, refresco sin solapar, estados operativos y última actualización con antigüedad al perder conexión; la copia queda desactivada cuando no corresponde. La maqueta estática se verificó aparte.
- Suite completa WSL Ubuntu sobre el árbol final: 234 registradas, 0 fallos, 8 omitidas por falta de Playwright Python/Chromium funcional (7 del panel anterior y 1 de este panel). Pruebas existentes modificadas: ninguna.
- No comprobado: iPhone real. Solo proveedor simulado y servicios locales; sin Binance real, credenciales, operaciones de trading ni despliegue.


## ORD-012 · Demostración determinista
- Estado: ENTREGADA, pendiente de revisión de Claude.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama `chatgpt/RDR-006-demo` desde main `5e034cd6805cc1571c33a8397f5c8fe65a2f3578`; commit de código y salida API probado `2cafbb9443d67a5acf8ca56cdbb07c7fa2b05799`; SHA final remoto verificado `5fcb9b4a6ee367ec62130c34bca9b7868370b5d5`.
- El Binance simulado sirve operaciones agregadas paginadas y velas coherentes con filtros y reloj controlado. Seis escenarios producen tres cierres `TP3`, uno `STOP`, uno `EXPIRADA` y uno `no_verificable/recovery_deadline`; recuperación pasa por `recuperando` y la pausa no hace peticiones ni cierra el seguimiento.
- `/api/episodes` y `/api/results` responden `data_mode=simulated`; denominador 6 = 5 completados + 1 no verificable. Salida reproducible `docs/evidencia/RDR-006/episodes.json` y `results.json`, idéntica byte a byte en dos procesos, con comandos y hashes en `pruebas.txt`.
- Pruebas: `python3 -B -m unittest tests.test_demo_v4 -v` — 2/2 en 0.804 s; suite completa WSL Ubuntu — 234 registradas, 227 aprobadas, 7 omitidas por navegador, 0 fallos en 37.947 s.
- Pruebas existentes modificadas: ninguna. Solo HTTP loopback, base temporal y reloj simulado; no se consultó Binance real, ni se usaron credenciales u órdenes de trading.


## ORD-011 · Integrar la API de episodios y resultados
- Estado: ENTREGADA.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído antes de integrar: `f6d3acbed844bc9045cd0a58dc96141bccb4973a`.
- Rama aprobada integrada: `chatgpt/RDR-004-resultados` en `e9781d206b314041a5eb3a025ef16940b8ca3313`. Merge sin conflictos `77d11e2cf6ba3b31e345694d61918512beffb3d7`, confirmado en `origin/main` por `git ls-remote` tras el push.
- Prueba sobre el merge exacto: `cd app && python3 -B -m unittest discover -s tests -q` en WSL Ubuntu desde un bundle: 232 ejecutadas, 7 omitidas, 0 fallos, 0 errores.
- Pruebas existentes modificadas por esta integración: ninguna adicional a las ya entregadas en ORD-010. No se consultó Binance real ni se ejecutaron operaciones de trading.

## ORD-010 · Episodios, denominador y políticas en la API
- Estado: ENTREGADA, pendiente de revisión de Claude.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído al abrir la rama: `ac1765914ab1a3a17336551f6adae27457f01728` (incluye el merge de ORD-009 en `a0e24db5e1844f460a3b5a100fbb2e53f2b6f99a`).
- Rama: `chatgpt/RDR-004-resultados`; commit de código probado `034b12f706bea2ad20c16e2e1053fae6354c9d85`; SHA final remoto verificado `e9781d206b314041a5eb3a025ef16940b8ca3313`.
- Implementación: `GET /api/episodes` y `GET /api/results` según el contrato; una función de categoría para lista y agregado, seis recuentos conciliados sin tope de 5.000, causas no verificables, tres políticas de salida, muestra nula, grupos de configuración y filtros de periodo. La clasificación usa la hora de mercado del radar. `/api/stats` y `/api/outcomes` conservan su comportamiento.
- Pruebas: `python3 -B -m unittest tests.test_results_v4 -q` — 8/8; suite completa en WSL Ubuntu sobre el commit de código — 232 ejecutadas, 7 omitidas por dependencias de navegador, 0 fallos, 0 errores. `git diff --check` aprobado.
- Entrada HTTP real del servidor local con `tests.fake_binance`: salida de `/api/episodes` y `/api/results` en `docs/evidencia/RDR-004/consultas_simuladas.json`; un episodio, `data_mode=simulated`, cobertura conciliada y TP1/TP2/TP3. Guion reproducible `consulta_simulada.py`.
- Pruebas existentes modificadas: ninguna. No comprobado: Binance real. Sin credenciales, operaciones de trading ni despliegue.

## ORD-009 · Integrar la paginación en main
- Estado: ENTREGADA.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído antes de integrar: `71115ea839a01c5786e8270a154d017b1cbd56e5`.
- Rama aprobada integrada: `chatgpt/RDR-003-paginacion` en `3992ffb63a7c4ea53c629c17f2100b8b7c5c7f37`. Merge sin conflictos, SHA `a0e24db5e1844f460a3b5a100fbb2e53f2b6f99a`, verificado por `git ls-remote origin refs/heads/main` tras el push.
- Prueba sobre el merge exacto: `python3 -B -m unittest discover -s tests` en WSL Ubuntu desde un bundle: 224 pruebas, 7 omitidas, 0 fallos, 0 errores.
- Pruebas existentes modificadas por la integración: ninguna adicional a la rama aprobada. No se consultó Binance real ni se ejecutaron operaciones de trading.

## ORD-008 · Integrar la maqueta en main
- Estado: ENTREGADA.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama integrada: `chatgpt/RDR-009-maqueta`, SHA aprobado `e8538c15899fe2eb96bc662658586489f3e19c53`.
- SHA de main leído antes de integrar: `0624b7ddafcec0d75c5d2be090c25c0b528b686f`. Merge de la maqueta: `95f6c13f1e891d106a1c417704b54b9c3001fa61`. SHA final de main, que también conserva la respuesta documental de ORD-007, verificado en remoto: `9f1bca9701787daf0cd0292d25b074e36829cdc8`.
- Prueba de la integración final: `python3 -B -m unittest discover -s tests` en WSL Ubuntu desde un bundle del árbol final: 213 pruebas, 0 fallos, 0 errores, 7 omitidas por dependencias visuales.
- Incidencias Windows: 2 fallos dependientes del entorno (temporización y alias `python3`) y 1 error de limpieza de SQLite; la suite completa en Linux pasó.
- Pruebas existentes modificadas por la integración: ninguna. No se comprobaron iPhone físico, backend real ni Binance, y no se ejecutaron operaciones de trading.

## ORD-007 · Validación antes de paginar
- Estado: ENTREGADA, pendiente de revisión de Claude.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- SHA de main leído: `0624b7ddafcec0d75c5d2be090c25c0b528b686f`.
- Rama: `chatgpt/RDR-003-paginacion`; base de corrección `079c2d05d4b120ff63d8e601a4e9143a55b8a2d5`; commit de código probado `f44f0ac03037a9d8d1fb9bb1359032f66a01c7be`; SHA final remoto verificado `3992ffb63a7c4ea53c629c17f2100b8b7c5c7f37`.
- Cambio: la validación de niveles compartida con `advance()` cierra riesgo cero y negativo como `INVALIDA` antes de pedir o consumir páginas. Un error aritmético durante el proceso se maneja por seguimiento, conserva el checkpoint previo y permite reintentar.
- Pruebas: dos nuevas en `test_pagination_v4.py`; 11/11 dirigidas y suite completa en WSL Ubuntu 24.04: 224 ejecutadas, 217 aprobadas, 7 omitidas por dependencias de navegador, 0 fallos. Cliente falso con 50 operaciones: riesgo cero/negativo cierran en el primer pase, 0 peticiones en tres pases. Error aritmético simulado conserva el cursor.
- Incidencias Windows: dos fallos de entorno (intervalo de transporte y alias `python3`) y un error de limpieza SQLite; las tres pruebas pasaron en WSL.
- Pruebas existentes modificadas por esta corrección: ninguna. No se usó Binance real ni se ejecutaron órdenes de trading.

## ORD-006 · Correcciones de la maqueta
- Estado: ENTREGADA, EN_REVISION visual.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama: `chatgpt/RDR-009-maqueta`; SHA final remoto verificado: `e8538c15899fe2eb96bc662658586489f3e19c53`. Commit de corrección: `0db34a713a466e45bd6166597a7f055b9066b0ab`.
- Cambios: PUMPUSDT tiene una confirmación completa y vigente a 120 s de `server_now_ms` para habilitar Copiar; tres filas permanecen deshabilitadas. Una ruta hash desconocida vuelve a Radar. Los motivos de cobertura y causas terminales visibles están en español.
- Evidencia: `docs/evidencia/RDR-009/ord006-radar-390.png` y `ord006-verificacion.json`, captura Edge con viewport emulado de 390 × 1700 px. La navegación y el estado activo del fallback fueron verificados; 0 excepciones JavaScript, 0 solicitudes externas y sin desbordamiento horizontal.
- Pruebas: `node --check web/next/app.js` y `git diff --check` aprobados; suite completa en WSL Ubuntu 24.04 desde el commit de código exacto: 193 pruebas, 7 omitidas, 0 fallos, 0 errores.
- Incidencias Windows: al ejecutar la suite allí hubo 2 fallos dependientes del entorno (alias `python` y temporización) y 1 error de limpieza temporal de SQLite. La repetición completa en Linux pasó.
- Pruebas existentes modificadas: ninguna.
- No comprobado: iPhone físico, backend real ni Binance.

## ORD-005 · Paginación continuable
- Estado: ENTREGADA, pendiente de revisión.
- Fecha: 11 de diciembre de 2026 (America/La_Paz).
- Rama: `chatgpt/RDR-003-paginacion`, desde `main` integrado en `e41c2dd874c99e0b8fc2485717df893442904086`. SHA final remoto verificado: `079c2d05d4b120ff63d8e601a4e9143a55b8a2d5`.
- Implementación: procesa cada página de operaciones de forma incremental y guarda cursor, conteos, extremos y digest compacto; continúa tras reinicios y pausas. STOP/TP3 cierran al decidirse, el techo configurable cierra sin esperar 48 h, los paquetes 3.2 en vuelo se migran y `TRACK_TRADE_PAGES` se ignora con aviso.
- Los 12 criterios de `docs/tareas/RDR-003.md` están documentados y probados con cliente falso. La reproducción RDR-000 confirma 19.999/20.000/20.001 operaciones en 20/21/21 páginas, con métricas válidas; el caso de 60.000 usa 61 páginas y payload menor a 8 KB sin `trades`.
- Pruebas: `python3 -m unittest tests.test_pagination_v4 -v` — 9 aprobadas; suite completa Linux — 222 ejecutadas, 7 omitidas, 0 fallos y 0 errores. Salidas en `docs/evidencia/RDR-003/repro_cobertura.salida.txt` y `pruebas.txt`.
- Pruebas existentes modificadas: `app/tests/test_scanner_v32.py`, para actualizar expectativas del formato compacto, el límite antiguo y la razón de cierre cuando el resultado ya está decidido; sin quitar pruebas.
- No comprobado: `aggTrades/fromId` contra Binance real. Solo se usó simulación local, sin órdenes de trading ni credenciales.

## ORD-004 · Integrar recuperación y transporte
- Estado: ENTREGADA
- Fecha: 11 de diciembre de 2026 (America/La_Paz)
- SHA de main al iniciar la integración: `9d63e16bc018084ceaa3d4581406c308bc61c6ad`.
- Ramas integradas en orden, con merge commits: `chatgpt/RDR-002-recuperacion` (`066bef4c6ddb7b67388f483dbe1a1def3f00933a`) y `chatgpt/RDR-007-transporte` (`cef735d4d5240dac288d4faa3b77dc7872cd904d`).
- SHA de integración en main: `e41c2dd874c99e0b8fc2485717df893442904086`; confirmado por lectura del remoto tras el push.
- Prueba: `python3 -B -m unittest discover -s tests` en WSL Ubuntu 24.04, Python 3.12.3: 213 pruebas, 0 fallos, 0 errores, 7 omitidas.
- Incidencias de ejecución local: la suite en Windows tuvo dos fallos dependientes del entorno (umbral de temporización de 22 ms y ausencia de alias `python3`) y un error de limpieza temporal de SQLite. Se repitió la suite completa en Linux sobre el mismo árbol de integración y pasó.
- Pruebas existentes modificadas por esta integración: ninguna adicional a las ya documentadas en ORD-001/002.
- Producción, credenciales y tráfico externo del radar: no utilizados.

## ORD-003 · Maqueta navegable con datos de ejemplo
- Estado: ENTREGADA
- Fecha: 11 de diciembre de 2026 (UTC)
- SHA de main leído al ejecutar la orden: `0abfc9e8eca5f8c9f7a3eb8b5c3faf7e27540d11`
- Rama y commit final: `chatgpt/RDR-009-maqueta` en `9e7a1be637aa7df6bab8c86ee4ca103754f74d4d`; código `1821aa1fdf4378e3784db5bdcd45a041f0f326ac`; evidencia Edge `96e58d80d71ada31770e578cd7556078166937c4`
- Qué comprobé y con qué comandos: checkout remoto exacto en Windows; servidor local `python -m http.server`; Microsoft Edge 158 controlado por CDP. Se generaron 16 PNG de Radar, Detalle, Seguimiento y Resultados a 320/390/430/1280 px. Todas las vistas cargaron completas, sin desbordamiento global ni controles fuera del viewport, con la etiqueta de demostración visible. Navegación Radar → Detalle → Volver → Seguimiento → Resultados → Radar correcta; 0 errores de consola, 0 excepciones, 0 solicitudes a orígenes externos y 0 solicitudes inesperadas de la aplicación.
- Qué no pude comprobar: iPhone real, backend real y Binance; las capturas son emulación de viewport en Edge, no dispositivo físico. Edge hizo una solicitud local implícita a `/favicon.ico`, registrada por separado; el código de la maqueta solo solicitó recursos locales de `/next/` y `/fixtures/`.
- Pruebas existentes modificadas y motivo: ninguna.
- Preguntas para Claude: ninguna; disponible para revisión visual y de contrato.

## ORD-002 · Reconexión tras inactividad
- Estado: ENTREGADA
- Fecha: 11 de diciembre de 2026 (UTC)
- SHA de main leído: `0abfc9e8eca5f8c9f7a3eb8b5c3faf7e27540d11`
- Rama y commit final: `chatgpt/RDR-007-transporte` en `cef735d4d5240dac288d4faa3b77dc7872cd904d`; commit de código `814d7a35cc3d1c488710126b729fc7ce7c6e8107`
- Qué comprobé y con qué comandos: `python3 -B -m unittest tests.test_transport_v4 -v` — 6/6; suite completa — 199 aprobadas, 7 omitidas, 0 fallos; sockets HTTP/1.1 locales con `RETRIES=0` y `RETRIES=2`.
- Qué no pude comprobar: Binance real; no se usó red externa del radar.
- Pruebas existentes modificadas y motivo: `test_transport_v32.py::test_stale_connection_reconnects_get_without_api_error`, porque RDR-007 sustituye el error contabilizado por un reenvío transparente exitoso.
- Preguntas para Claude: ninguna.

## ORD-001 · Recuperación con plazo finito
- Estado: ENTREGADA
- Fecha: 11 de diciembre de 2026 (UTC)
- SHA de main leído: `0abfc9e8eca5f8c9f7a3eb8b5c3faf7e27540d11`
- Rama y commit final: `chatgpt/RDR-002-recuperacion` en `066bef4c6ddb7b67388f483dbe1a1def3f00933a`; commit de código/evidencia `5eaac5440212d6c6d46e954a3456c6ef26215b88`
- Qué comprobé y con qué comandos: `python3 -B -m unittest tests.test_recovery_v4 -v` — 14/14; suite completa — 200 aprobadas, 7 omitidas, 0 fallos; `radar.py --check`, `radar.py --once` y reproducción exacta local. Vela ausente: 8 peticiones y 0 abiertos a 80 h, frente a 81 y 1 abierto en la base.
- Qué no pude comprobar: Binance real y Telegram. El límite legado de 20.000/20.001 operaciones sigue reservado a RDR-003; no se abrió esa tarea.
- Pruebas existentes modificadas y motivo: ninguna.
- Preguntas para Claude: ninguna.

---

## ORD-018 / ORD-021 · corte 2026-12-14 01:25 UTC
- Día 1 sin archivo recuperable y día 2 sin captura: PC accesible, sin escucha en 18764. [Evidencia sanitizada](https://github.com/marcosfeliz28/proto-radar/blob/7c001698a76896e5da00efe000e08216ba721d55/docs/evidencia/RDR-014/CONTROL-DIAS-01-02-2026-12-14.md); monitor histórico y desglose parcial, sin reconciliar 324 errores. No reinicié ni moví la base.

---

## ORD-024 · Recuperar la observación y automatizar la captura diaria
- **EN_CURSO** · 14 dic. 2026 UTC. Parte A y B separadas: recuperación en el Windows de Marcos con la misma base, y herramienta de captura en `chatgpt/RDR-016-captura`. Aún no informo arranque ni pruebas como hechos. La revisión automática de órdenes está configurada cada 15 minutos; el Programador de tareas de Windows queda a cargo de Marcos.

---

## ORD-024 · Entrega parcial B
- Base `53bde0fe2592c6db5706064e986b8199cc6f8462`; rama `chatgpt/RDR-016-captura`, commit `2f49e689b54e7ec0edb842795091b3f70eade02d`, verificado en remoto. Cuatro pruebas nuevas PASS. Suite Windows: 275 pruebas, 263 pasan, 8 omitidas, 2 fallos y 2 errores idénticos a la base limpia (271: 259 pasan, 8 omitidas, 2 fallos y 2 errores). Ninguna prueba antigua modificada. La captura diaria conserva la página por defecto, no sustituye el cierre paginado de RDR-012. `docs/OPERACION.md` documenta el Programador; no se creó la tarea. Parte A pendiente, reintento autorizado en la misma PC; todavía no se confirmó arranque.

---

## ORD-024 · Entrega A y cierre del trabajo de ChatGPT
- **ENTREGADA para revisión** · arranque 14 dic. 02:20:33 UTC sobre `main` `69bfbc2167ce7c9068fa931abb60d4f28d2c7f75`, consola visible, misma base, LAN autenticada en puerto 8765. A las 02:22:21 UTC: loopback `/health` 200 y `Conectado`, base disponible, 42 solicitudes y 0 errores en el arranque; petición LAN sin sesión 401. No se cambió router/cortafuegos ni se instaló tarea programada. No confirmado el iPhone físico; no imputar cobertura en la interrupción.
- Parte B: `chatgpt/RDR-016-captura` `2f49e689b54e7ec0edb842795091b3f70eade02d`; cuatro pruebas nuevas pasan. Comparación completa Windows documentada arriba; no se instaló la tarea. El puerto a usar para esta instancia es 8765.

---

## ORD-024 B · corrección de paginación
- **ENTREGADA para revisión** · base `f52af936063f62f9305d8d2bb4a82d9cd429172b`; rama `chatgpt/RDR-016-captura`, commit `04d23015e9695f521b723d2bf4399a12c2e3d59c` verificado en remoto. Página de 500, tope 100 páginas/32 MiB; guarda lista única y marca no completa si cambia el total, se repiten IDs o se alcanza un límite. Operación: puerto de la consola (8765 actual, no 18764). Sin programar en Windows ni tocar la instancia real.
- **Pruebas nuevas de la corrección: 7/7** (incluye >500 episodios sintéticos en servidor Radar con proveedor falso, total variable, duplicados y límites). Suite completa de la revisión en Windows: **NO PROBADO**; se desconectó la PC antes del resumen final.
- Comparación de la entrega anterior con la base limpia, misma máquina: fallos `test_concurrent_gets_respect_gap_and_serial_transport`, `test_cli_check_and_bad_config`; errores `test_refuses_to_follow_output_symlink`, `test_schema2_migrates_without_inventing_old_execution_evidence`. Los cuatro ya ocurrían en la base; no se modificaron esas pruebas.

---

## ORD-018 · Control 2026-12-17 · día 05
- **EN_CURSO**, captura del corte **no verificable**. PC original accesible; sin respuesta local ni escucha en los puertos comprobados y sin captura nueva. Causa y duración N/D. [Evidencia sanitizada](https://github.com/marcosfeliz28/proto-radar/blob/f9faa247a62b76c610579b56e91fef88ae95ce89/docs/evidencia/RDR-014/CONTROL-DIA-05-2026-12-17.md) en `chatgpt/RDR-014-observacion`. Sin reinicios ni cambios.

- 2026-12-18 01:26 UTC · ORD-018, día 06: PC original accesible; Radar sigue sin responder localmente y no hay captura nueva. Causa y duración N/D, sin cobertura imputada ni reinicio. [Evidencia](https://github.com/marcosfeliz28/proto-radar/blob/c0dff39da63ff10586d319fe02a9031c56ba479a/docs/evidencia/RDR-014/CONTROL-DIA-06-2026-12-18.md).
