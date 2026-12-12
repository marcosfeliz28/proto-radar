# Revisión independiente de ORD-022

Fecha: 12 de diciembre de 2026 UTC. Código: `0fef05c57f08b087e41c2b1b9036fe3b7e2e7c10`. Árbol: `f9b66e61c86db48f481c9dffe192a2ce4011c38c`.

Se conservó la entrega remota de otra ejecución. Una variante local desarrollada en paralelo no se publicó encima.

## Ejecución propia

Desde `app/`:

```sh
python3 -B -m unittest tests.test_lan_v4 tests.test_next_v4.CoverageCatalogTests tests.test_next_v4.NextV4Tests.test_static_routes_share_security_headers_and_host_check tests.test_next_v4.NextV4Tests.test_legacy_redirects_are_local_temporary_and_uncached tests.test_next_v4.NextV4Tests.test_engine_episodes_and_results_show_coverage_and_excluded_excursions -v
```

Resultado: **12/12 aprobadas**, sin omisiones, fallos o errores, 3,425 s. Salida: `revision-http-lan.log`. Son servidores locales de prueba con direcciones LAN sintéticas; no comprueban la IP privada del PC de Marcos.

También pasaron `git diff --check` y la comprobación de sintaxis JavaScript. La revisión del diff conserva motor, contrato API, CSS y CSP. No se añadió Service Worker ni se retiraron aserciones funcionales para obtener una suite aprobada.

## Imágenes existentes inspeccionadas

| Archivo | Dimensiones | SHA-256 |
|---|---|---|
| raiz-390.png | 390×844 | 24ed1f9f120a3d189bf42070d6b2a8ebc3d720dc0b8ef33dc60693dcc504de4d |
| raiz-1280.png | 1280×960 | 03450640fd4b91ce5592a216a25977243a3294e98a89073e182b4b3e3384cdbc |
| clasico-390.png | 390×844 | 08be8217b2065d33323381f371209a6875bd809351243fab086afd31fb8a5234 |
| clasico-1280.png | 1280×960 | 59c20d12bc6d4f52a2212d79ecdcc12e1c10c6a7fb79f3a61454eac8b56dc9a2 |

Los cuatro archivos coinciden con LEEME. Se muestran ambos paneles con datos simulados. No se generaron de nuevo aquí. La captura clásica de 390 px acredita la parte superior visible, no todo el contenido de la página.

## Límites

La suite de 250/250 y el recorrido del hash durante el 307 están declarados por la otra ejecución, en LEEME; no hay un log crudo de los 250 casos disponible. Esta sesión no los repitió: el lanzador local de Chromium no tiene su binario y el navegador cloud no puede alcanzar el servidor local de pruebas. Las doce pruebas anteriores sí se ejecutaron sobre el código exacto publicado.

No se probó iPhone físico, Safari, Binance real ni el acceso de la red de Marcos. La revisión no constituye la aprobación de Claude.
