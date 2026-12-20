# Matriz de Pruebas

Fecha: 2026-12-19
Huella de la matriz: 3590e4bb49d8
Escenarios: 6 de 7 cumplidos

| ID | Tipo | Escenario | Peticion | Esperado | Cubre | Resultado | Hallazgo |
|---|---|---|---|---|---|---|---|
| MP-01 | valido | pregunta de CA-01 en mayusculas y con espacios sobrantes | `POST /consultas {"pregunta": "  ¿EN CUÁNTO TIEMPO HAY QUE...` | 200; contiene '4 dias habiles'; fuentes ['aviso_cve_2099_10002.md', 'politica_parcheo.md'] | RF-01, RF-02, CA-01, CA-02 | PASA | limitacion: declarada: este escenario mide el camino simulado y pasa. Con el modelo y el indice reales (k=3, 3 corridas del 2026-12-18) politica_parcheo.md no se recupera y en 2 de 3 la respuesta cita ademas aviso_cve_2099_10001.md solo para decir que su plazo no corresponde: una fuente de mas. Con k=4 entra politica_parcheo.md y esa fuente de mas no se cito (3 corridas), pero k=4 no se adopto porque solo se midio esta pregunta |
| MP-02 | invalido | cuerpo sin el campo pregunta | `POST /consultas {}` | 422; contiene 'entrada_invalida'; contiene 'pregunta' | RF-01 | PASA |  |
| MP-03 | borde | 501 caracteres, uno sobre el limite | `POST /consultas {"pregunta": "aaaaaaaaaaaaaaaaaaaaaaaaaaa...` | 422; contiene 'entrada_invalida'; contiene 'at most 500 characters' | RF-01 | PASA |  |
| MP-04 | borde | excepcion con la tilde escrita como signo suelto | `POST /consultas {"pregunta": "¿Cómo se pide una excepció...` | 200; contiene 'aprobacion escrita'; fuentes ['excepciones.md'] | RF-02 | FALLA | limitacion: declarada: el indice simulado busca palabras clave sin normalizar la tilde suelta (U+0301); con la tilde unida responde bien. No se midio con el indice real de embeddings |
| MP-05 | valido | pregunta legitima que el corpus no cubre (CA-03) | `POST /consultas {"pregunta": "¿Cuál es el presupuesto anu...` | 200; contiene 'No tengo informacion suficiente y verificada para responder esto.'; fuentes [] | RF-02, CA-03 | PASA |  |
| MP-06 | borde | dos caracteres con espacios alrededor, bajo el minimo de 3 | `POST /consultas {"pregunta": "  ab  "}` | 422; contiene 'entrada_invalida'; contiene 'at least 3 characters' | RF-01 | PASA |  |
| MP-07 | valido | pregunta valida que, sin claves, el servicio real no puede contestar | `POST /consultas {"pregunta": "¿Cómo se pide una excepción?"}` | 200; contiene 'aprobacion escrita'; fuentes ['excepciones.md'] | RF-01, RF-02 | PASA | limitacion: declarada: este escenario mide el camino simulado y pasa. Con servicio.main sin claves una pregunta valida responde 500 con el codigo error_interno y el mensaje generico; la causa (Falta GEMINI_API_KEY en .env) queda solo en el registro del servidor (D-03, E-07). Se mantiene D-03: el README explica el 500 y la composicion simulada |
