# PROTO RADAR: esquema introductorio de construcción

**Fecha de preparación:** 10 de diciembre de 2026, America/Santo_Domingo.  
**Propietario del producto:** Marcos Félix.  
**Director técnico:** Claude.  
**Implementación e integración:** ChatGPT.  
**Estado:** base y esquema publicados y verificados en el repositorio privado. La revisión de Claude y los nuevos cambios técnicos siguen pendientes.

## 1. Mandato

Construir una aplicación web que Marcos pueda consultar desde su iPhone y computadora para descubrir movimientos fuertes en futuros perpetuos USDT, entender una posible señal de short y seguir su resultado hipotético. La experiencia debe explicar qué observó, cuándo lo observó, por qué aparece una moneda y qué información falta.

El producto se llama **PROTO RADAR**. El repositorio [marcosfeliz28/proto-radar](https://github.com/marcosfeliz28/proto-radar) ya está creado con visibilidad privada y **rama de entrada `main`**. El repositorio público anterior `Bug-rep` contiene la referencia de auditoría, pero no define el nombre ni la ubicación final del producto.

La creación se comprobó el 10 de diciembre de 2026 a las 22:57, America/Santo_Domingo (11 de diciembre, 02:57 UTC). El commit inicial generado por GitHub es `54cbcf0a63771653156b88988b66697f8e1c4efc`: es la base de publicación, no el commit del paquete completo. La carga completa quedó verificada en `18f36396f29674e42bb3e66640fb87bbdfacff07`: 75 archivos coinciden con la preparación. Los documentos de estado posteriores registran ese resultado; cada sesión debe identificar el SHA actual de `main` que revise.

La solicitud de Marcos autoriza preparar y construir el proyecto. No implica que una sesión de Claude ya esté activa o haya aprobado este esquema. La coordinación se hace mediante archivos y commits legibles por ambas sesiones; cada revisión debe quedar efectivamente registrada.

## 2. Qué existe y qué falta

Existe una base 3.2.0 funcional para observación local: Python, SQLite, cliente de mercado con cuotas y pausas, análisis de señales, seguimiento y panel web. La importación en `app/` conserva los 57 archivos comprobados del manifiesto. No se ha reescrito el código para preparar este esquema.

Las auditorías de Gemini sobre 3.1 y Claude sobre 3.2 deben leerse con su versión. La mayoría de los defectos originales ya tienen correcciones; los problemas actuales más relevantes son recuperación de velas sin fecha terminal y paginación que se detiene al agotar un límite acumulado. También faltan una demo coherente y un tratamiento mejor de conexiones inactivas. El detalle y las fuentes están en [ESTADO_Y_EVIDENCIA.md](ESTADO_Y_EVIDENCIA.md).

Todavía no existe una nueva interfaz terminada, un servidor remoto verificado ni una estrategia con rentabilidad demostrada. El siguiente paso es construir incrementos utilizables con evidencia, no atribuir al proyecto funciones propuestas como si ya estuvieran operativas.

## 3. Producto inicial

| Vista | Pregunta que responde | Contenido principal |
|---|---|---|
| Radar | ¿Qué merece observar ahora? | Monedas, motivo, estado, precio observado, antigüedad, filtros y favoritos. |
| Detalle | ¿Por qué aparece y qué riesgos tiene? | Gráfico con resolución identificada, indicadores, razones, bloqueos, niveles y costes hipotéticos. |
| Seguimiento | ¿Qué ocurrió desde la observación? | Episodios, horizonte, cobertura, objetivos, stop, expiración o resultado no verificable. |
| Resultados | ¿Qué podemos concluir de la muestra disponible? | Cohorte, pendientes, exclusiones, cobertura y métricas por política de salida. |

En móvil habrá tres destinos principales: Radar, Seguimiento y Resultados. Detalle se abre desde una moneda y vuelve al punto anterior. Historial permanece accesible dentro de Radar. Fuente, modo simulado/real y antigüedad deben estar visibles. El documento [PRODUCTO.md](PRODUCTO.md) define los estados y criterios de aceptación.

## 4. Reparto de decisiones

**Claude** decide arquitectura, contratos entre módulos, dependencias y aceptación; revisa los cambios que afectan esos contratos. Entrega decisiones concretas, no aprobaciones genéricas.

**ChatGPT** convierte las tareas listas en código, pantallas, integración y pruebas. Resuelve decisiones rutinarias compatibles, documenta riesgos y devuelve evidencia del commit entregado. Si una propuesta contradice una reproducción, informa el conflicto y propone una alternativa.

**Marcos** decide cambios materiales de producto, presupuesto y publicación fuera de lo autorizado. No debe actuar como mensajero de cada decisión rutinaria. Cuando haga falta una decisión suya, el equipo prepara primero una opción concreta y explica la consecuencia.

```mermaid
flowchart TD
    M["Marcos: objetivo y alcance"] --> C["Claude: contratos y tareas"]
    C --> G["ChatGPT: implementación y pruebas"]
    G --> E["Entrega con commit y evidencia"]
    E --> R{"Revisión de criterios"}
    R -->|Cumple| I["Integración del incremento"]
    R -->|Falla reproducible| G
    I --> C
```

GitHub conserva las decisiones y los relevos. Este esquema no instala una comunicación automática entre los servicios de Claude y ChatGPT. El registro común hace que otra sesión pueda continuar con la base y el encargo exactos.

## 5. Arquitectura que se propone conservar

Mantener la separación actual: cliente de mercado; indicadores y análisis; escáner; tracker; almacenamiento; API; frontend. No hay una necesidad demostrada de cambiar de framework para iniciar el producto.

El contrato central separará **horizonte financiero**, **plazo de recuperación** y **resultado modelado**. Un hueco puede recuperarse mientras exista plazo; si no se consigue, termina como no verificable, con motivo y sin inventar PnL. La paginación continuará desde su cursor con presupuesto renovable y límites de recursos. Las métricas contabilizarán también lo pendiente y lo excluido.

El filtro usa TP2 por defecto mientras la estadística principal actual evalúa una política de TP1. La interfaz y API deben identificar ambas decisiones; no se elegirá retrospectivamente la política más favorable para atribuirla a la estrategia.

## 6. Primer encargo para Claude: RDR-000

Leer este esquema, el estado y el backlog desde `main` en `marcosfeliz28/proto-radar`. Confirmar el SHA que contenga la carga completa antes de atribuirle una revisión; el commit inicial de creación no basta. Devolver una decisión escrita en `docs/decisiones/ADR-0001-cobertura.md` y un relevo en `docs/SALA_CLAUDE_CHATGPT.md` con:

1. Plazos por tramo, política de reintentos y migración de seguimientos existentes.
2. Cursor persistente y presupuesto de paginación que no condene un seguimiento al alcanzar veinte páginas.
3. Categorías y denominador de las métricas, con política de salida identificada.
4. Tareas iniciales para ChatGPT, rutas asignadas y criterios de aceptación.
5. Contratos mínimos para que el diseño móvil avance con fixtures mientras se corrige el motor.

La aceptación debe incluir: vela que nunca aparece y sigue faltando a las 80 horas; fronteras de 19.999, 20.000 y 20.001 registros; reinicio durante recuperación; pausa del proveedor; cierre no verificable; liberación del símbolo; y reconciliación del conteo de episodios.

No se exige una nueva auditoría general para autorizar cada modificación. La revisión comprueba los criterios del cambio y cualquier riesgo restante concreto.

## 7. Orden de entrega

**Incremento 1: base y navegación.** Claude fija contratos. ChatGPT prepara Radar, Detalle, Seguimiento y Resultados con datos simulados identificados y estados completos. La base importada permanece trazable.

**Incremento 2: seguimiento verificable.** Recuperación finita, paginación continuable, denominadores visibles y demo determinista. Cada defecto tiene reproducción y criterio de cierre.

**Incremento 3: integración operativa.** Pantallas conectadas al backend, renovación de conexiones, pruebas reales de navegador y preparación de acceso remoto.

**Incremento 4: uso desde iPhone.** Servidor persistente, HTTPS, autenticación, copias de seguridad y prueba desde el dispositivo. La selección de proveedor y presupuesto se presenta con datos actuales antes de contratar.

La evaluación económica de la estrategia será posterior y separada: cohorte definida, costes explícitos, exclusiones visibles y prueba fuera de la muestra usada para ajustar.

## 8. Dónde vivirá

**GitHub:** repositorio privado `marcosfeliz28/proto-radar`, rama de entrada `main`. Contiene la base, la documentación, las propuestas de decisión y la evidencia histórica, con su carga verificada.

**Servidor de ejecución:** proceso del radar y datos persistentes. Su ubicación todavía no está contratada ni desplegada. La base actual admite solo acceso local; publicar el HTML no ejecuta el escáner.

**iPhone:** acceso web a la dirección autenticada del servicio una vez verificada. Guardar un ZIP de Python en el teléfono no crea una aplicación iOS.

## 9. Definición de entrega terminada

Una entrega identifica commit base y final, problema, archivos, comportamiento nuevo, comprobaciones ejecutadas y límites. Debe estar integrada y satisfacer los criterios aplicables. Pruebas omitidas, simuladas o informadas por terceros se identifican como tales.

El motor estará listo para observación cuando los recorridos acordados terminen y los problemas de datos se representen con honestidad. Una interfaz completa y una suite aprobada no equivalen a demostrar que la estrategia gana.

