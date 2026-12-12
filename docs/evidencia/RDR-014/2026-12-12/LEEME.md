# RDR-014 · Comprobación de acceso del 12 de diciembre

Registro hecho a las **15:14:15 UTC**. Main leído al comenzar: `d082f077d824346b291970fc95858c1397302730`.

## Qué ocurrió

Marcos indicó que el PC estaba encendido y sin suspensión. Esta sesión tiene un ejecutor de nube y acceso al repositorio, pero no una terminal remota de ese PC. La conexión al navegador del equipo devolvió: `Browser access requires the originating browser context. Open ChatGPT in the browser with the connected extension and try again.`

Esto demuestra una limitación de acceso de esta sesión; **no demuestra que el PC esté apagado ni que el radar se haya detenido**. Se solicitó abrir esta conversación en la sesión de trabajo vinculada al PC, mientras continuaban las tareas de código.

## ORD-021

No se ejecutó un reinicio en el PC. Parada, arranque, SHA en ejecución, `/health` y 401 de una petición a la IP privada quedan desconocidos (`null` en el registro). No se cambiaron router, cortafuegos, proceso de observación ni base operativa. La clave de ejecución no se leyó ni se registró.

La espera por la primera hora está retirada según la orden vigente. El único bloqueo registrado aquí es el acceso efectivo al PC.

## ORD-018

Se conservan las capturas iniciales ya publicadas en esta rama: inicio a las 00:22:22.387 UTC y primer barrido documentado a las 00:22:39 UTC. Son evidencia de la ejecución anterior; esta sesión no repitió esas comprobaciones.

La captura objetivo de la primera hora, 01:22:22.387 UTC, y una captura diaria nueva no se pudieron recuperar desde el PC. No se sustituyen por datos simulados ni por una captura posterior etiquetada con una hora anterior. Estado actual del colector y duración de cualquier posible interrupción: N/D.

## Continuación preparada

Cuando esté disponible la sesión vinculada al PC, identificar la base y el proceso reales de la observación, conservar esa base y ejecutar ORD-021 desde el main actual en una consola visible. Anotar las horas efectivas antes y después; comprobar salud por bucle local y el 401 por IP privada sin sesión; después recuperar registros existentes de la primera hora y la captura diaria, con sus horas reales.

La instrucción actual de Marcos exige no guardar la clave. El main leído persiste una clave por defecto cuando `RADAR_LAN_KEY` no está presente. Para cumplir la instrucción, el arranque deberá generar la clave únicamente en memoria y pasarla al entorno del proceso hijo, para que el radar la muestre en la consola visible, sin copiar su valor a archivos, argumentos, historial o registros. Esta nota no contiene una clave y ese arranque no se ha ejecutado.

No se afirma continuidad observada ni se extrae una conclusión sobre la estrategia.
