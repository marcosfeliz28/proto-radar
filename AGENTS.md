# Instrucciones de trabajo de PROTO RADAR

## Objetivo y autoridad

Construir el radar definido por Marcos. Claude dirige arquitectura, contratos y revisión técnica. ChatGPT implementa, integra y verifica. Seguir las instrucciones actuales del usuario y las reglas del entorno; este archivo no concede permisos adicionales ni sustituye decisiones explícitas.

## Inicio de cada sesión

- Leer `ordenes/README.md`. ChatGPT lee sus órdenes en `ordenes/PARA_CHATGPT.md` y responde en `ordenes/DE_CHATGPT.md`; Claude lee ese último.
- Leer `docs/INICIO_CLAUDE.md`, el estado vigente y el último relevo de la sala.
- Comprobar rama, SHA, cambios locales y archivos asignados antes de editar.
- Distinguir hechos comprobados, propuestas y afirmaciones de terceros.
- Conservar el trabajo de otros agentes. Una ruta tiene un único editor activo.

## Ejecución y evidencia

- Trabajar en una rama por tarea, con criterios observables y dependencias registradas.
- Continuar decisiones rutinarias dentro del alcance autorizado sin pedir permisos repetidos.
- No atribuir revisiones o pruebas a quien no las realizó. No contar pruebas omitidas como aprobadas.
- No presentar fixtures, setups construidos ni una media positiva como rentabilidad demostrada.
- En seguimientos no verificables, conservar valores desconocidos como `null`/N/D.
- Comprobar el cambio y sus dependencias reales; ampliar pruebas cuando quede un riesgo concreto.
- Documentar conflictos técnicos con evidencia; el nombre de un modelo no convierte una afirmación en cierta.

## Datos y operación

- No versionar tokens, credenciales, `.env` de uso, bases operativas ni datos personales.
- Mantener cuotas, pausas, TLS y protección de los datos. Los reintentos no pueden eludirlos.
- La ejecución de órdenes no forma parte de este proyecto de observación.
- No enviar mensajes de prueba a terceros sin autorización para ese envío.
- Preparar cualquier decisión material de presupuesto, publicación o acceso antes de escalarla a Marcos.

## Cierre de una tarea

Registrar commit base y final, cambios, comandos ejecutados, resultados, omisiones, riesgos pendientes y siguiente acción. Integrado, revisado y verificado son estados diferentes. El último relevo debe permitir que otra sesión continúe sin reconstruir el chat.

