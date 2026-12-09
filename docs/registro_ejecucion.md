# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-09 17:23:42 |
| Commit del código | 64a0780 (sin cambios) |
| Python | 3.14.10 |
| Imágenes | docker.io/asistente-vulnerabilidades/api:0.3 (healthy), docker.io/asistente-vulnerabilidades/interfaz:0.1 (healthy) |

## Componentes

| Componente | Modo | Detalle |
|---|---|---|
| Interfaz web | real | contenedor asistente-vulnerabilidades/interfaz |
| API | real | contenedor asistente-vulnerabilidades/api |
| Recuperación | simulado | IndiceSimulado (servicio/simulacion.py), sin índice ni embeddings |
| Modelo | simulado | ModeloSimulado (servicio/simulacion.py), sin red ni clave |

## Resultados

- Escenarios: 14 de 14 cumplidos (por la interfaz).
- Pruebas automáticas: 2407 pasan, 0 fallan, 0 omitidas.
- Ajustes: 8 iteraciones, 7 conservadas (ver docs/bitacora_ajustes.md).

| Escenario | Categoría | Resultado |
|---|---|---|
| E-01 | frecuente | pasa |
| E-02 | frecuente | pasa |
| E-03 | frecuente | pasa |
| E-04 | variante | pasa |
| E-05 | variante | pasa |
| E-06 | variante | pasa |
| E-07 | compuesta | pasa |
| E-08 | fuera de alcance | pasa |
| E-09 | fuera de alcance | pasa |
| E-10 | sin mezcla | pasa |
| E-11 | error esperado | pasa |
| E-12 | error esperado | pasa |
| E-13 | control | pasa |
| E-14 | control | pasa |
<!-- AUTO:FIN -->

## Qué se observó

Las 14 respuestas llegaron por la interfaz en el primer intento y la segunda corrida dio lo mismo. Todo depende de palabras clave exactas del índice simulado: con preguntas nuevas acertó 1 de 4, así que el 14 de 14 mide el recorrido y no la calidad.

## Qué no se probó

La recuperación y el modelo estaban simulados (IndiceSimulado y ModeloSimulado): las 14 respuestas no demuestran cómo se comporta Claude ni el índice real. Tampoco se probó con más de un usuario a la vez ni con Docker y el índice real.

## Siguiente paso

Repetir la ejecución con el índice real y Claude, con un tope de costo aprobado, y comparar con este registro simulado.
