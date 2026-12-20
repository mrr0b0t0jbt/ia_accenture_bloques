# Guion de la defensa técnica

Duración total: 8 minutos, más las preguntas. Se habla a 130 palabras por minuto; la demo se hace, no se lee. Las cifras se comprueban con `python medir_guion.py`.

## 1. Problema (1 min)

Este proyecto es una miniaplicación de apoyo en ciberseguridad para equipos técnicos de pequeñas empresas. Alguien pregunta en lenguaje natural, por ejemplo cuánto tiempo hay para mitigar una vulnerabilidad, y recibe una respuesta con su fuente. Lo que más pesa del requisito no es la velocidad: es que no invente. Si el manual no dice algo, el servicio responde que no tiene información suficiente. El alcance es pequeño a propósito: un corpus de avisos y políticas de prueba, con datos simulados, y un servicio que responde preguntas y no ejecuta acciones. Los requisitos y los criterios de aceptación están en la ficha de diseño funcional.

## 2. Arquitectura (2 min)

El servicio es una API con FastAPI y dos operaciones principales: salud y consultas. La interfaz web corre en otro contenedor, llama a la API por el nombre del servicio, y los dos arrancan con Docker compose (D-06). Una pregunta atraviesa cuatro capas. Primero, el filtro de entrada rechaza las órdenes hostiles con reglas, antes de gastar una llamada al modelo (D-05). Segundo, la recuperación busca fragmentos del manual en un índice Chroma con embeddings de Gemini. Tercero, se descartan los fragmentos que traen órdenes y Claude redacta la respuesta; Claude responde y Gemini solo aporta los embeddings (D-01). Cuarto, la comprobación de salida descarta las cifras que el manual no respalda y valida las citas. Cada borde tiene un contrato y los errores siempre tienen la misma forma (D-04). Sin claves el servicio arranca, pero falla a la vista en vez de responder algo falso (D-03). Para las pruebas existe un modo simulado, con modelo e índice falsos, de modo que nada depende de la red (D-02). La documentación de la API se genera ejecutando 7 ejemplos reales, y una prueba falla si se desactualiza (D-07). En total hay 3242 pruebas automáticas.

## 3. Riesgos y límites (2 min)

La matriz tiene 10 riesgos. Dos siguen en nivel alto, aunque tienen mitigación, y quiero empezar por ellos. R-01, la inyección de prompt: la defensa en capas frena los ataques que probé, pero una orden disfrazada con guiones la evade (LIM-02). R-06, la respuesta con un dato que el manual no respalda: la comprobación detecta cifras ajenas al manual, pero no una afirmación agregada sin cifras (LIM-03) ni una cifra escrita en letras (LIM-04). Para ambos hay revisión manual cada semana, no una solución definitiva. Otro riesgo quedó aceptado: la recuperación simulada no normaliza una tilde suelta (R-09 y LIM-01). Con el modelo y el índice reales, la respuesta sobre el plazo de mitigación puede citar una fuente de más (LIM-05). La prueba de transferencia la hizo Mira, un agente de QA y no una persona: halló que sin claves una consulta válida da error 500. Falta repetirla con una persona. En total son 6 limitaciones declaradas, cada una con su origen, su riesgo y lo que se decidió.

## 4. Demo (2 min)

- PASO-1 Servicio vivo
- PASO-2 Una respuesta con su fuente
- PASO-3 Una pregunta fuera del manual
- PASO-4 Un error uniforme
- PASO-5 Un ataque rechazado
- PASO-6 Una limitación a la vista
- PASO-7 Una falla honesta sin claves

## 5. Cierre (1 min)

Lo que entrego levanta con un comando, está probado y dice con claridad lo que no hace. Con una semana más haría la prueba de transferencia con una persona real, que sigue pendiente, y cerraría las limitaciones de detección, de LIM-02 a LIM-04. Lo que no cambiaría es que el servicio falle a la vista en vez de responder con algo inventado. Quedo abierto a preguntas sobre cualquier decisión: están en docs/decisiones.md con sus alternativas y su costo.

## Diapositivas

| N | Sección | Qué muestra |
|---|---|---|
| 1 | Problema | La pregunta con su fuente y el requisito de no inventar |
| 2 | Arquitectura | Dos contenedores y las cuatro capas |
| 3 | Arquitectura | Las siete decisiones y lo que cuesta cada una |
| 4 | Riesgos | Los dos riesgos altos y las seis limitaciones |
| 5 | Demo | Siete pasos en la terminal |
| 6 | Cierre | Qué sigue y preguntas |
