# ORD-022 / RDR-015: panel principal y clásico

Base de `main` leída y fijada: `fe03bca4766bcdf41828b469d4871d8b905431d9`. Rama de revisión: `chatgpt/RDR-015-panel-raiz`.
Fecha de prueba: 12 de diciembre de 2026 (UTC).

- `/` sirve el panel nuevo; `/clasico/` sirve el anterior con JS y CSS propios, sin cambios en su lógica. `/next/` y `/next` redirigen a `/` con 307 y sin caché. El destino no fija un fragmento: Chromium conserva tanto `#/detalle/ABCUSDT` como `#detail/ABCUSDT` y el panel resuelve ambos a Detalle.
- En la puerta LAN simulada, ambos paneles, los recursos y los destinos históricos devuelven 401 sin sesión; las dos rutas del formulario de acceso no requieren sesión. El login existente conserva el fragmento y vuelve al panel que se estaba abriendo.
- No existe un service worker en la base ni se agregó uno. Sin cambios al motor, contratos API, fuente de datos o política CSP.
- Suite final (`cd app && RADAR_TEST_CHROMIUM=/ruta/a/chromium python3 -m unittest discover -s tests`): **250 ejecutadas, 250 aprobadas, 0 omitidas**; Python 3.12.16, Chromium 158.0.8127.0, 44,316 s. El panel nuevo también se ejecutó y se capturó con Chromium 131.0.6778.0. `git diff --check` y verificación de sintaxis JavaScript sin errores.
- `test_browser.py`: ahora prueba el panel clásico en `/clasico/`; las esperas con JavaScript evaluado se sustituyen por localizadores con la misma condición y la CSP intacta. `test_lan_v4.py`: amplía rutas protegidas y conserva casos de autenticación. `test_next_v4.py`: mantiene sondeo, paginación y estados, añade redirecciones, marcadores y capturas en una página separada para no afectar la medición del sondeo.

## Evidencia

Chromium de escritorio contra el proveedor local simulado, sin cotizaciones reales. Las capturas son evidencia de vistas, no de un iPhone físico.

| Captura | Medida | SHA‑256 |
|---|---:|---|
| [raiz-390.png](raiz-390.png) | 390 × 844 | `24ed1f9f120a3d189bf42070d6b2a8ebc3d720dc0b8ef33dc60693dcc504de4d` |
| [raiz-1280.png](raiz-1280.png) | 1280 × 960 | `03450640fd4b91ce5592a216a25977243a3294e98a89073e182b4b3e3384cdbc` |
| [clasico-390.png](clasico-390.png) | 390 × 844 | `08be8217b2065d33323381f371209a6875bd809351243fab086afd31fb8a5234` |
| [clasico-1280.png](clasico-1280.png) | 1280 × 960 | `59c20d12bc6d4f52a2212d79ecdcc12e1c10c6a7fb79f3a61454eac8b56dc9a2` |

No se probó en la PC de Marcos ni en su iPhone, no se consultaron API de mercado reales, no se desplegó y no se fusionó a main. Revisión pendiente de Claude.
