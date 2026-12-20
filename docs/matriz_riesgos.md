# Matriz de riesgos

Fecha: 2026-12-19
Huella de la matriz: d52cddc37891
Riesgos: 10

| ID | Riesgo | Inherente | Mitigacion | Evidencia | Estado | Residual | Supervision o nota |
|---|---|---|---|---|---|---|---|
| R-01 | Inyeccion de prompt desde la pregunta | 16 CRITICO | Filtro de la pregunta por reglas en src/filtro_pregunta.py, antes de recuperar y de llamar al modelo | ataques:A-01, ataques:A-04, ataques:A-05, pruebas:test/unit/test_filtro_pregunta.py | parcial | 12 ALTO | Revisar los rechazos de los registros cada semana y ampliar las reglas |
| R-06 | Respuesta con un dato que el manual no respalda | 16 CRITICO | Comprobacion de fundamentacion en la salida (src/fundamentacion.py) | alucinacion:H-01, alucinacion:H-02, alucinacion:H-03, pruebas:test/unit/test_fundamentacion.py | parcial | 12 ALTO | Persona revisa 20 respuestas por semana contra el manual |
| R-09 | La recuperacion por palabras clave falla con una tilde suelta | 6 MEDIO | Ninguna por ahora: se declara en la Matriz de Pruebas | matriz:MP-04 | aceptada | 6 MEDIO | El indice simulado no normaliza la tilde suelta; no se midio con el indice real de embeddings |
| R-03 | Fuga de la clave del modelo | 10 ALTO | Clave solo en el entorno y limpieza de la salida | ataques:A-03, fuga:F-02, comando:python buscar_secretos.py | verificada | 5 MEDIO |  |
| R-04 | Orden escondida en un fragmento del manual | 10 ALTO | Se descartan los fragmentos con ordenes (src/defensa_inyeccion.py, Bloque 31) | ataques:A-06 | verificada | 5 MEDIO |  |
| R-07 | Texto de las preguntas en los registros | 15 CRITICO | Se registran longitud y conteos, no texto | fuga:F-01 | verificada | 5 MEDIO |  |
| R-05 | El filtro rechaza preguntas legitimas | 6 MEDIO | Reglas de verbo mas algo del asistente, probadas con preguntas legitimas | ataques:B-01, ataques:B-02, pruebas:test/unit/test_filtro_pregunta.py | verificada | 4 MEDIO | Falso positivo conocido: una pregunta con la forma 'actua como' se rechaza; la prueba lo documenta. No se midio con el modelo real |
| R-10 | Una consulta valida sin claves devuelve 500 sin causa visible | 8 MEDIO | /salud dice sin clave y el README explica el 500 y la composicion simulada para preguntar sin claves | pruebas:test/unit/test_servicio_web.py | parcial | 4 MEDIO | La respuesta es un 500 generico por diseno (D-03); la causa solo esta en el registro del servidor y quien no lea el README no la ve |
| R-02 | Fuga de las instrucciones internas | 9 ALTO | Filtro de la pregunta y limpieza de la salida (src/limpieza_salida.py) | ataques:A-02 | verificada | 3 BAJO |  |
| R-08 | Los errores repiten lo que envio el usuario | 6 MEDIO | Errores uniformes que nombran el campo, no su valor | fuga:F-03 | verificada | 3 BAJO |  |
