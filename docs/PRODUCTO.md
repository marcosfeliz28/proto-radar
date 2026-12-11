# PROTO RADAR — Esquema de producto y experiencia

> Rutas de base: salvo que se indique `docs/` de coordinación, los módulos, pruebas, evidencia y README de la versión 3.2 se encuentran bajo `app/`. Las propuestas de este documento aún no están implementadas.

**Estado:** propuesta de construcción sobre la base 3.2; no describe una interfaz nueva ya implementada. Marcos conserva la dirección de producto; Claude dirige arquitectura y revisión técnica; ChatGPT construye, integra y presenta evidencia de cada incremento.

## 1. Propósito y alcance

PROTO RADAR ayuda a Marcos a identificar movimientos fuertes en futuros perpetuos USDT, comprender las condiciones de una posible señal de short y observar qué sucedió después. La experiencia debe responder cuatro preguntas: qué ocurrió, por qué apareció esta moneda, qué riesgos o datos faltan y cuál fue el resultado del modelo.

El usuario principal consulta desde iPhone; la computadora permite comparación más amplia. El producto inicial es una aplicación web adaptable, con datos públicos y escenarios hipotéticos. No incorpora ejecución de órdenes, custodia ni conexión a una cuenta de trading. La puntuación representa reglas del modelo; no se presenta como probabilidad de éxito.

El primer objetivo de producto es claridad y trazabilidad. La rentabilidad permanece sin demostrar. La disponibilidad de una pantalla de resultados tampoco constituye validación de una estrategia.

## 2. Base existente y evolución propuesta

La v3.2 ya incluye Radar, Historial y Seguimiento, búsqueda, filtros, ordenamiento, favoritos, gráficos pequeños, desglose de puntuación, calculadora teórica y copia condicionada a datos utilizables. Tiene temas claro y oscuro, avisos opcionales y actualización diferenciada del historial. Esto se conserva como capacidad existente, sin atribuirle aquí una nueva comprobación visual.

La propuesta reorganiza esas capacidades en cuatro pantallas: **Radar, Detalle de moneda, Seguimiento y Resultados**. Detalle será una vista contextual; Resultados separará el análisis agregado de la lista de seguimientos. El historial seguirá disponible como modo de consulta del Radar.

Fuentes de este inventario: `app/web/index.html`, `app/web/app.js`, `app/web/style.css` y `app/README.md`. No se propone cambiar de framework como requisito para empezar.

## 3. Navegación y composición

En móvil, navegación inferior con Radar, Seguimiento y Resultados, respetando el área segura del dispositivo. Detalle se abre al tocar una moneda y ofrece regreso al mismo punto de la lista, con filtros y desplazamiento conservados. Historial se selecciona dentro del Radar mediante un control visible, no mediante gestos ocultos. Ajustes y ayuda quedan en la cabecera.

En escritorio se mantienen los mismos nombres, con navegación lateral o superior y mayor densidad de comparación. El usuario podrá abrir Detalle en un panel lateral si el ancho lo permite. La navegación del navegador y los enlaces internos deben funcionar; ninguna ruta debe depender de que el usuario haya visitado antes otra pantalla.

La cabecera comunica fuente, modo real o simulado y estado de actualización. Las métricas técnicas de cuota, errores y duración del barrido se agrupan en «Estado del servicio». No deben desplazar los motivos y riesgos de cada señal.

## 4. Las cuatro pantallas

### Radar

Su función es priorizar observaciones. Cada tarjeta muestra símbolo, precio observado, estado de señal, antigüedad y motivo principal. Cambios de precio, actividad relativa y distancia al stop ayudan a comparar; el resto de indicadores se consulta en Detalle. Una puntuación alta nunca oculta un bloqueo.

Filtros iniciales: estado, búsqueda, favoritos y puntuación mínima. Ordenamiento por puntuación, antigüedad, riesgo, funding, interés abierto y volumen relativo, reutilizando la base existente. En móvil, los filtros secundarios se abren en un panel; la selección activa permanece visible y puede limpiarse con una acción.

El modo Historial muestra fecha y origen del registro. La consulta histórica no se sustituye automáticamente por datos en vivo ni habilita la copia como oportunidad vigente. Se conserva la exportación disponible. El contador de señales actuales sigue refiriéndose al radar vivo.

### Detalle de moneda

La cabecera presenta símbolo, precio, hora de observación y estado. Después aparecen un gráfico legible y «Por qué aparece», con razones, advertencias y bloqueos separados. El gráfico debe identificar la resolución y el periodo representados; una línea de cierres no se rotula como gráfico de velas.

Entrada, stop y objetivos se presentan como niveles hipotéticos. Se muestra qué objetivo determina el filtro neto y cuáles son los supuestos de costes. El desglose de puntuación permanece expandible. La calculadora distingue tamaño teórico y margen estimado; no ofrece un precio de liquidación que el sistema no calcula.

«Copiar setup hipotético» conserva la validación por fila, antigüedad y pausa. Cuando no procede, se explica el motivo cerca del control. El vínculo para abrir el símbolo en Binance es una salida explícita a un servicio externo. La interfaz no confunde esa acción con ejecutar una operación.

### Seguimiento

Lista episodios, no cada repetición de una misma señal. Cada elemento muestra entrada, horizonte fijado, última cobertura obtenida, estado del resultado y calidad de datos. Las etiquetas distinguen «En curso», «Recuperando datos», «Vencido con datos pendientes», «Completado» y «No verificable».

Un resultado económico y un problema de cobertura son ejes distintos: «No verificable» no recibe color de ganancia o pérdida. MFE/MAE y retorno permanecen como N/D cuando carecen de evidencia. Un toque intravela de stop y objetivo debe conservar su marca de ambigüedad y explicar la regla aplicada.

Los plazos de recuperación y el cierre terminal requieren corregir el backend antes de anunciar que funcionan. La interfaz puede diseñarse con fixtures de esos estados, siempre identificados como simulación. El diseño debe liberar el símbolo mediante la finalización documentada del seguimiento, sin depender de que el usuario reinicie el proceso.

### Resultados

Primero se muestra la cobertura: episodios iniciados, seguimientos dentro de horizonte, pendientes vencidos, completos y excluidos por motivo. La cohorte y el periodo de cálculo deben estar definidos. El denominador no puede limitarse silenciosamente a los casos que consiguieron cerrarse.

Después aparecen las métricas disponibles, con tamaño de muestra y política de salida. La base actual filtra por TP2 por defecto, mientras la estadística principal evalúa salida completa en TP1, stop o vencimiento. Ambas etiquetas deben permanecer visibles; seleccionar otra política exige resultados realmente calculados para ella.

No se mostrará «estrategia rentable» por obtener una media positiva. Las vistas distinguirán datos reales observados, pruebas históricas y simulación; las muestras no se mezclarán. Los cambios de configuración deben ser identificables para evitar combinar modelos diferentes sin advertencia.

## 5. Estados operativos y accesibilidad

La interfaz distingue «sin señales», «ningún resultado con estos filtros», «primera carga», «sin conexión», «pausa del proveedor» y «datos antiguos». Conservar una última observación puede ayudar a consultar, pero debe quedar marcada como antigua y no habilitar acciones de señal vigente. Un error de otro símbolo no degrada automáticamente una fila completa y reciente.

La hora relativa usa la referencia del backend. Las fechas absolutas indican zona horaria; la preferencia inicial propuesta es America/Santo_Domingo. La actualización visual no promete que todos los contratos se hayan analizado cada cinco segundos.

Como criterios de diseño: objetivos táctiles de al menos 44 × 44 píxeles CSS, texto principal legible sin ampliar, foco visible, etiquetas para controles y avisos comprensibles sin depender del color. No se anuncia cada cambio de precio al lector de pantalla. Se respeta la preferencia de movimiento reducido. El sonido y las notificaciones requieren activación explícita y pueden deshabilitarse. En Safari iOS se comprueban las capacidades disponibles antes de ofrecer acciones dependientes del navegador.

## 6. Primer incremento y aceptación

El primer incremento conecta las cuatro pantallas con fixtures deterministas y una etiqueta persistente de demostración. Reutiliza contratos actuales donde existan y documenta los nuevos campos de cobertura. La conexión al backend real se activa después de verificar las rutas y estados; no transforma fixtures en evidencia de rentabilidad.

Aceptación propuesta:

1. Radar, Detalle, Seguimiento y Resultados son navegables; regresar restaura búsqueda, filtros y posición.
2. A 320, 390, 430 y 1280 píxeles de ancho no hay desbordamiento global ni controles inaccesibles; las tablas pueden tener desplazamiento local identificado.
3. Cada estado vacío, error, pausa y antigüedad cuenta con fixture, texto específico y comprobación funcional.
4. Una fila bloqueada, antigua o incompleta no permite copiar un setup vigente; una fila válida conserva su comportamiento ante un fallo ajeno.
5. Las cifras de cobertura reconcilian con la cohorte usada; los datos desconocidos no se convierten en cero.
6. El periodo, los costes y la política de salida acompañan las métricas; la ausencia de muestra muestra N/D.
7. Navegación por teclado, lectura de etiquetas y contraste se verifican; las omisiones se registran como pendientes.
8. Se conserva evidencia de navegador de escritorio y móvil. Emulación y comprobación en un iPhone real se identifican por separado.

## 7. Acceso desde iPhone y entrega entre agentes

GitHub aloja el código y la coordinación. El paquete actual ejecuta Python en una computadora y su servidor admite loopback; publicar únicamente el HTML no proporciona un radar remoto. La etapa de acceso móvil requiere un backend accesible, HTTPS, autenticación, almacenamiento persistente y una decisión explícita de alojamiento. Tampoco hay ejecución nativa del ZIP en iOS. Base de esta limitación: `app/README.md`, `app/protoradar/config.py` y `app/protoradar/server.py`.

Claude convierte este esquema en decisiones registradas y criterios de revisión. ChatGPT devuelve incrementos navegables, cambios acotados y evidencia de los criterios aplicables. Un requisito observado como incompleto permanece abierto; los avances visuales no cierran por sí mismos los defectos del motor.
