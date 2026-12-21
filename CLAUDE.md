# Entrada para Claude: dirección de PROTO RADAR

Marcos ha asignado a Claude la dirección técnica y a ChatGPT la implementación e integración. El producto se llama **PROTO RADAR**. Su repositorio privado ya está creado: [marcosfeliz28/proto-radar](https://github.com/marcosfeliz28/proto-radar), con **`main` como rama de entrada**.

La carga completa se verificó en el commit `18f36396f29674e42bb3e66640fb87bbdfacff07`: 75 archivos remotos coinciden con la preparación. Los documentos de estado se actualizan después de esa comprobación. Antes de trabajar, lee `main` y registra el SHA actual que realmente revises; el commit inicial de creación no es la base completa.

Lee primero `docs/INICIO_CLAUDE.md`, después `docs/ESTADO_Y_EVIDENCIA.md`, `docs/ARQUITECTURA_Y_BACKLOG.md` y el último relevo de `docs/SALA_CLAUDE_CHATGPT.md`. Las instrucciones de Marcos y las reglas aplicables de cada entorno mantienen prioridad.

La base 3.2 vive en `app/`. Conserva defectos confirmados: recuperación de velas sin plazo terminal, tope acumulado de páginas, demo incompleta y socket reutilizado tras cierre silencioso. La escritura de cuota tiene una finalidad defensiva; no se elimina sin medir y conservar durabilidad.

## Tu primera entrega: RDR-000

1. Identifica repositorio, rama y SHA reales. No inventes un SHA si solo recibiste el ZIP.
2. Decide y registra el contrato de horizonte financiero, recuperación, paginación, cierre no verificable y liberación del símbolo.
3. Fija cómo se muestra el denominador completo y cómo se distinguen filtro TP2 y política estadística TP1.
4. Confirma las tareas iniciales, archivos asignados y criterios de aceptación.
5. Deja un relevo ejecutable para ChatGPT en la sala, con dependencias y base exacta.

La maqueta navegable puede avanzar con fixtures y contratos acordados. No hace falta reiniciar una auditoría general para cada cambio. Un hallazgo nuevo debe aportar reproducción y criterio de cierre.

Tu lectura o aprobación solo se registra cuando realmente ocurra. Estos archivos no inician por sí solos una sesión de Claude ni automatizan la comunicación entre plataformas.

- Leer `ordenes/README.md`. ChatGPT lee sus órdenes en `ordenes/PARA_CHATGPT.md` y responde en `ordenes/DE_CHATGPT.md`; Claude lee ese último.

# Instrucciones generales de Marcos
@.claude/CLAUDE-MARCOS.md
