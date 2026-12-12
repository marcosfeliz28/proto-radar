# RDR-014 · Observación inicial (no es cierre)

- Base oficial `main`: `a23278c01750e497599223955396170da5e3860e`; Windows 11 Pro 10.0.26300 y Python 3.12.10.
- Comienzo: 2026-12-12 00:22:22.387 UTC (11 dic., 20:22:22 en Santo Domingo). Se partió de una base nueva, fuera del repo y no incluida aquí.
- Fuente: Binance por HTTPS, endpoints públicos de mercado, sin claves ni órdenes. Telegram apagado. TCP verificado solo en `127.0.0.1:18764`.
- Comprobación previa: el reloj público de Binance devolvió HTTP 200 a las 00:21:45 UTC. La captura de arranque muestra `/health` HTTP 503 mientras iniciaba. Los otros tres endpoints devolvieron HTTP 200 y `data_mode=live`.
- Primer barrido a las 00:22:39 UTC: 30/30 símbolos, 5 resultados técnicos, 0 errores; catálogo de 522 perpetuos USDT. Después del barrido, `/health` devolvió HTTP 200 y `Conectado`; 54 peticiones, 0 errores API y sin pausa. Peso local observado 112/1,200 por minuto; subcuota de datos 10/700 por 5 min. Son lecturas iniciales, no máximos de la hora.
- Las dos capturas JSON de este directorio omiten las listas de filas del radar y episodios; no alteran códigos, totales, configuración visible ni resultados.
- Captura de la primera hora pendiente (objetivo 01:22:22 UTC). Seguimiento diario y continuidad aún por verificar; el registro local debe anotar interrupciones y conservar los errores.
- Un guardián externo al repositorio detiene el proceso ante HTTP 403/451 y registra código y ruta. No se cambió el código del motor ni se modificaron sus límites, pausas o TLS.
- Estas observaciones no califican la estrategia.
