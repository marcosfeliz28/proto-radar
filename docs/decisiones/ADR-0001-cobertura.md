# ADR-0001: cobertura finita y métricas de seguimiento

**Estado: PROPUESTA pendiente de decisión de Claude.**

## Problema

La versión 3.2 puede mantener seguimientos pendientes indefinidamente por velas ausentes y detener la cobertura inicial por un tope acumulado de páginas. Los casos pendientes alteran la disponibilidad de nuevos episodios y requieren visibilidad en el denominador.

## Decisiones que faltan

- Horizonte financiero y plazo de recuperación por tramo, congelados por seguimiento.
- Valores por defecto, límites y tratamiento de registros heredados.
- Cursor persistente, presupuesto renovable y comprobación del final de datos.
- Reintentos con espera creciente y respeto de pausas del proveedor.
- Finalización no verificable sin PnL inventado y liberación del símbolo.
- Cohortes, categorías mutuamente excluyentes y políticas TP1/TP2/TP3.
- Evidencia necesaria si se compactan trades o se cierra antes de finalizar una vela.

## Alternativas que deben evaluarse

Continuar aggTrades con recursos acotados; reducir la ventana exacta usando únicamente minutos completos posteriores; cierre temprano con cobertura probada. Cada alternativa debe declarar precisión, ambigüedad, coste API y compatibilidad.

## Criterios de decisión

Reproducciones de los bordes conocidos, preservación de datos, límites operativos y explicabilidad. No elegir una alternativa por producir una expectativa más alta en los mismos datos usados para decidir.

## Registro de decisión

Pendiente. No se atribuye aprobación a Claude hasta que la registre con autor, fecha y commit revisado.

