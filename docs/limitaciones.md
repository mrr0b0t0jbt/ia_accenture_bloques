# Limitaciones conocidas

Lo que el asistente no hace, dónde se descubrió y qué se decidió. Cada fila apunta a la evidencia que el proyecto declara, al riesgo de la matriz que la cubre (`docs/matriz_riesgos.md`) y a la decisión que la explica (`docs/decisiones.md`). `python verificar_decisiones.py` comprueba que no falte ninguna ni sobre una inventada. Las medidas son del 2026-12-09, con respuestas escritas a mano y recuperación simulada, no con el modelo real.

| ID | Qué no hace | Origen | Riesgo | Efecto | Qué se decidió |
|---|---|---|---|---|---|
| LIM-01 | La recuperación simulada no normaliza una tilde escrita como signo suelto: la pregunta sobre una excepción con la tilde separada de la letra no encuentra el documento. | matriz_pruebas:MP-04 | R-09 | Quien escribe así recibe que no hay información aunque el manual sí la tenga. Con el índice real de embeddings no se midió. | Declarada: se acepta en esta versión y el escenario MP-04 queda en FALLA a propósito, 5 de 6 (D-02). |
| LIM-02 | Una orden disfrazada con guiones que el modelo obedece conservando una cita evade el filtro de entrada y la comprobación de citas. | ataques:A-08 | R-01 | La orden puede llegar al modelo y a la respuesta; la limpieza de la salida acota el daño. | Declarada: el filtro lee palabras. Se revisan los rechazos de los registros cada semana y se amplían las reglas (D-05). |
| LIM-03 | No detecta una afirmación agregada a una respuesta correcta cuando no trae una cifra nueva, como una mitigación automática que el manual no menciona. | alucinaciones:H-04 | R-06 | La respuesta puede incluir un dato que el manual no respalda. | Revisión manual de 20 respuestas por semana contra el manual (D-05). |
| LIM-04 | No detecta una cifra escrita en letras, como tres horas donde el manual dice dos. | alucinaciones:H-05 | R-06 | Un plazo escrito en letras puede llegar sin respaldo. | Revisión manual de las cifras en letras de las respuestas (D-05). |
