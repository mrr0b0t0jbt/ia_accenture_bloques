# Revisión de alcance (autorrevisión)

Fecha de la revisión: 2026-12-18
Quién revisa: yo mismo (autorrevisión; la revisión con otra persona queda aparte, ver el final)
Documento revisado: docs/ficha_diseno_funcional.md (secciones 1 a 5), commit `main` 8e76ec6

## Qué mirar (una pasada por la ficha, con ojos de otra persona)
1. Alcance: ¿cada RF/RNF imprescindible tiene criterio de aceptación y hito?
2. Criterios: ¿cada CA lleva un dato concreto y se puede medir con lo que existe hoy?
3. Plan: ¿las horas de los hitos caben en las disponibles menos el margen? ¿el orden H1 a H5 tiene sentido?
4. Riesgos: ¿las categorías de la matriz de riesgos cubren lo que puede salir mal?

## Puntos de partida (estado al 2026-12-18, medido por Antares; los hallazgos de abajo salen de aquí)
- CA-02 y CA-03 se midieron con el modelo y el índice reales (k=3, 3 corridas cada una, 2026-12-18); CA-02 se ajustó en la ficha (0fa7291) y CA-03 en el servicio (f58da6c).
- CA-10 (RNF-03) y CA-11 (RNF-04) son criterios futuros sin medir (candidato: el equipo K12).
- `JSON/casos_recuperacion.json` tiene 8 casos (6 respondibles) y `JSON/evaluacion_recuperacion.json` tiene 14; CA-08, CA-09 y CA-11 hablan de 10 consultas de prueba.
- Los hitos suman 23,5 h y el tope es 24,0 h (30 h disponibles menos 6 h de margen): sobran 0,5 h.
- Las 30 h disponibles son supuestas.

## Hallazgos
- Hallazgo 1 (criterios): CA-02 exigía las fuentes aviso_cve_2099_10002.md y politica_parcheo.md. Con el modelo y el índice reales (k=3, 3 corridas) politica_parcheo.md nunca se recupera, porque los 4 días hábiles están en el propio aviso 10002; en 2 de 3 corridas la respuesta cita además aviso_cve_2099_10001.md, una fuente de más (LIM-05). Con k=4 entra politica_parcheo.md, pero se midió una sola pregunta y no se adoptó.
  Decisión: aceptado - la ficha se ajustó el 2026-12-18 (0fa7291) y la fuente de más quedó declarada como LIM-05; se mantiene k=3.
- Hallazgo 2 (criterios): CA-03 pide la frase "No tengo informacion suficiente y verificada para responder esto."; con el modelo real el servicio devolvía la frase del modelo ("El contexto no alcanza para responder esa pregunta.") en 3 de 3 corridas.
  Decisión: aceptado - el servicio devuelve la frase de la ficha desde f58da6c (3 de 3 corridas con el modelo real tras el cambio); se pierde la explicación propia del modelo.
- Hallazgo 3 (criterios): CA-10 (RNF-03, levantar el servicio en 10 minutos o menos siguiendo solo el README) y CA-11 (RNF-04, 8 de 10 respuestas con la fuente correcta) están escritos como criterios futuros y no se han medido.
  Decisión: aplazado - se miden cuando haya un equipo limpio (candidato: el K12) y un conjunto de preguntas definido; hoy no hay medición.
- Hallazgo 4 (plan): los hitos H1 a H5 suman 23,5 h frente a un tope de 24,0 h (30 h disponibles menos 6 h de margen), y las 30 h son un supuesto, no un dato medido.
  Decisión: aceptado - el plan cabe con 0,5 h de holgura; las 30 h se mantienen como supuesto declarado.
- Hallazgo 5 (criterios): CA-08, CA-09 y CA-11 hablan de "las 10 consultas de prueba", pero no hay un conjunto definido de 10: JSON/casos_recuperacion.json tiene 8 casos (6 respondibles) y JSON/evaluacion_recuperacion.json tiene 14.
  Decisión: aceptado - el hallazgo es correcto; el conjunto de 10 consultas se define cuando se midan CA-08, CA-09 y CA-11 (sin medir hoy).

## Revisión con otra persona (pendiente, aparte de esta autorrevisión)
- Categorías de la matriz de riesgos (`docs/matriz_riesgos.json`): revisarlas con otra persona.
