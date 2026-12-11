# PROTO RADAR

Radar de observación de futuros perpetuos USDT, con señales explicables y seguimiento de resultados hipotéticos. Proyecto de Marcos Félix.

**Dirección técnica: Claude. Implementación e integración: ChatGPT.**

Este paquete de arranque reúne la base 3.2, las auditorías y el esquema de construcción del producto. La base y el esquema ya están publicados y verificados en GitHub. No es una versión 3.3 ni una certificación de rentabilidad. Los defectos nuevos del seguimiento siguen pendientes.

## Empezar por aquí

1. [Introducción y primer encargo para Claude](docs/INICIO_CLAUDE.md).
2. [Producto y experiencia móvil](docs/PRODUCTO.md).
3. [Arquitectura, backlog y aceptación](docs/ARQUITECTURA_Y_BACKLOG.md).
4. [Coordinación entre Claude y ChatGPT](docs/COORDINACION.md).
5. [Estado, auditorías y evidencia](docs/ESTADO_Y_EVIDENCIA.md).
6. [Sala de trabajo y relevo inicial](docs/SALA_CLAUDE_CHATGPT.md).

## Estado de este paquete

| Elemento | Estado |
|---|---|
| Nombre del producto | PROTO RADAR |
| Repositorio de trabajo | [marcosfeliz28/proto-radar](https://github.com/marcosfeliz28/proto-radar), privado |
| Rama de entrada | `main` |
| Creación remota | Confirmada el 10 de diciembre de 2026, 22:57, America/Santo_Domingo |
| Commit inicial de GitHub | `54cbcf0a63771653156b88988b66697f8e1c4efc`; creación del repositorio |
| Carga del paquete | Verificada: 75 archivos coinciden con la preparación, commit `18f36396f29674e42bb3e66640fb87bbdfacff07` |
| Base importada | 3.2.0, 57 archivos del manifiesto comprobados, código sin modificar |
| Esquema de construcción | Preparado para dirección de Claude |
| Nuevas correcciones | Pendientes de implementación |
| Nueva interfaz | Especificada, todavía no construida |
| Servidor accesible desde iPhone | Pendiente de diseño operativo y despliegue |
| Rentabilidad de la estrategia | No demostrada |

La carpeta `app/` conserva la entrega original y su propio manifiesto. Sus documentos describen aquella entrega; el estado posterior de las auditorías está en `docs/ESTADO_Y_EVIDENCIA.md`. El nombre público de referencia `Bug-rep` no es el nombre del producto.

## Estructura

| Ruta | Uso |
|---|---|
| `app/protoradar/` | Motor Python y API actuales |
| `app/web/` | Interfaz actual |
| `app/tests/` | Pruebas y proveedor simulado actuales |
| `app/verification/` | Evidencia histórica de la entrega 3.2 |
| `docs/` | Producto, arquitectura, tareas y coordinación |
| `docs/fuentes/` | Auditoría externa y procedencia |
| `docs/decisiones/` | Decisiones técnicas y alternativas |
| `docs/plantillas/` | Contratos de tarea y entrega |
| `BASELINE_MANIFEST.json` | Procedencia y hashes de la base importada |

## Ejecutar la base local

Requiere Python 3.10 o posterior. Desde la carpeta `app`:

```bash
python3 radar.py --check
python3 radar.py --open
```

En Windows puede usarse `py -3` y el lanzador `app/iniciar.bat`. La guía original está en [app/README.md](app/README.md). El programa utiliza datos públicos y no ejecuta órdenes.

Para las comprobaciones de la base:

```bash
cd app
python3 -m unittest discover -s tests -v
```

No se afirma una nueva ejecución de esa suite por haber importado los archivos. Las comprobaciones históricas, locales actuales, simuladas y en vivo deben seguir identificadas por separado.

## Código y servicio

El repositorio privado de GitHub contiene el código y los documentos de coordinación. El radar continuo necesita un proceso servidor, almacenamiento persistente y una ruta HTTPS autenticada para consultarlo desde el iPhone. El servidor actual es local; este paquete no publica un servicio ni contrata alojamiento.

## Primer incremento

Claude define el contrato conjunto de recuperación finita, paginación y cobertura de métricas. ChatGPT implementa esos cambios mientras construye las cuatro vistas con datos de demostración identificados. La revisión se centra en criterios concretos y evidencia del commit entregado.

