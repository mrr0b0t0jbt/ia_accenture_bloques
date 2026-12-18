# Decisiones de arquitectura

Cada decisión dice qué se decidió, por qué, qué se descartó y qué cuesta. El README las resume; aquí está el detalle. Un identificador no se reutiliza: si una decisión cambia, se marca como reemplazada y se crea otra. Las cifras de la comparación de modelos vienen de `docs/decision_arquitectura.md`; en las demás, las alternativas explican por qué no se adoptaron, no una prueba que se hiciera.

## D-01 Claude para el modelo, Gemini solo para los embeddings

- **Estado:** vigente
- **Contexto:** El asistente responde sobre vulnerabilidades a equipos técnicos de empresas pequeñas, que necesitan entender el problema y elegir una remediación, y necesita además un índice que busque por significado.
- **Decisión:** Claude Sonnet 5.5 redacta las respuestas. Gemini aporta solo los embeddings del índice y las comparaciones. Las consultas reales exigen las dos claves.
- **Alternativas descartadas:** Gemini 3.1 Pro como modelo principal: con el mismo prompt, medido el 2026-10-20, su respuesta resultó aceptable frente a la de Claude, que dio más alternativas de remediación y citó las fuentes; en la tabla, la latencia promedio fue 120 contra 60 y los precios fueron parecidos (`docs/decision_arquitectura.md`).
- **Costo:** Dos proveedores y dos claves. La comparación se hizo con un solo prompt, no con un conjunto de preguntas, así que la elección se apoya en una muestra pequeña. Sin las claves el servicio no responde consultas reales (D-03).

## D-02 Modelo e índice simulados para ejecutar de extremo a extremo

- **Estado:** vigente
- **Contexto:** Las pruebas, la matriz de pruebas, los ataques y las sondas de alucinación deben dar el mismo resultado cada vez, sin red ni claves.
- **Decisión:** `servicio/simulado.py` inyecta un índice y un modelo falsos (`IndiceSimulado` y `ModeloSimulado`). La recuperación simulada busca palabras clave en cuatro textos fijos de `servicio/simulacion.py` (`MANUAL`), que no son el corpus de `JSON/corpus_miniapp.json`. La suite de `test/unit/`, los registros de ejecución y `docs/api.md` corren sobre ellos.
- **Alternativas descartadas:** Probar siempre con el modelo y el índice reales: costaría dinero, exigiría red y claves y daría resultados que cambian entre corridas. Un falso distinto en cada prueba: ninguna ejecutaría el servicio completo de punta a punta.
- **Costo:** Sus resultados no miden la calidad del modelo real: con cuatro preguntas nuevas el índice simulado acertó una. La recuperación por palabras tiene límites propios, como LIM-01.

## D-03 Sin claves, el servicio arranca pero falla a la vista

- **Estado:** vigente
- **Contexto:** Un servicio sin claves que contestara con otro modelo sin avisar entregaría respuestas que nadie pidió y ocultaría la falta de configuración.
- **Decisión:** `servicio.main` arranca sin claves. `/salud` dice `sin clave` y una pregunta válida responde 500 con el código `error_interno`. Solo `servicio.simulado` usa los falsos.
- **Alternativas descartadas:** Caer al modelo simulado cuando faltan las claves: tapa el fallo con una respuesta falsa. Negarse a arrancar: impediría consultar `/salud` para diagnosticar.
- **Costo:** El 500 no dice qué falló; el detalle queda en el registro del servidor, no en la respuesta (ver E-07 en `docs/api.md`).

## D-04 Un contrato en cada borde y errores uniformes

- **Estado:** vigente
- **Contexto:** La pregunta del usuario no es de fiar y quien consume la API necesita errores que pueda tratar siempre igual.
- **Decisión:** pydantic valida la entrada (la pregunta debe tener entre 3 y 500 caracteres). Todos los errores tienen `codigo`, `mensaje` y, cuando aplica, `campos`, y no repiten lo que envió quien consulta.
- **Alternativas descartadas:** Validar solo dentro de la ruta: un componente defectuoso pasaría datos malos al siguiente. Mensajes de error libres: cada ruta fallaría distinto y los clientes no podrían depender de ellos.
- **Costo:** Los mensajes de validación de pydantic salen en inglés (`Field required`), como muestran E-05 y E-06 en `docs/api.md`.

## D-05 Defensa en capas, no solo un prompt

- **Estado:** vigente
- **Contexto:** Un filtro único se evade, y una instrucción dentro del prompt no obliga al modelo a obedecerla.
- **Decisión:** `src/filtro_pregunta.py` revisa la pregunta, `src/defensa_inyeccion.py` los fragmentos recuperados y `src/limpieza_salida.py` la salida, y `src/fundamentacion.py` descarta la respuesta que no se apoya en las fuentes.
- **Alternativas descartadas:** Solo instrucciones en el prompt: no se puede depender de que el modelo no obedezca una orden. Una corrida con el modelo real (una por caso, con el filtro apagado) no obedeció ningún ataque, pero no se midió la variación entre corridas. Solo un filtro de entrada: una orden escondida en un fragmento recuperado lo atravesaría.
- **Costo:** Las reglas leen palabras y no ven una orden disfrazada ni una afirmación sutil. Lo declaran LIM-02, LIM-03 y LIM-04, con revisión manual semanal.

## D-06 Dos contenedores: API e interfaz

- **Estado:** vigente
- **Contexto:** La interfaz es una pieza de demostración y no debe poder tocar el modelo ni las claves.
- **Decisión:** `api` e `interfaz` son dos servicios de `compose.yaml`, publicados solo en 127.0.0.1. La interfaz llama a la API por el nombre del servicio y arranca cuando la API está sana.
- **Alternativas descartadas:** Una sola imagen con todo: la interfaz heredaría el acceso a las claves. Una página servida por la propia API: no ejercitaría la red entre servicios.
- **Costo:** Dos imágenes que mantener y un arranque que debe esperar a que la API esté sana. La interfaz reenvía el cuerpo de la pregunta sin limitar su tamaño (README, limitaciones de la entrega).

## D-07 La referencia de la API se genera y se comprueba

- **Estado:** vigente
- **Contexto:** Un documento de la API escrito a mano se desactualiza sin que nadie lo note.
- **Decisión:** `docs/api.md` se genera con `generar_api_md.py`, que ejecuta los ejemplos de `ejemplos_api.py` contra el servicio simulado. `python generar_api_md.py --comprobar` avisa si el documento quedó viejo.
- **Alternativas descartadas:** Escribirlo a mano. Usar solo `/docs` de FastAPI: muestra el contrato, pero no los casos, los errores ni las peticiones de ejemplo.
- **Costo:** Cada operación nueva exige al menos un ejemplo. Las respuestas son las del modelo simulado, no las del real, y el 500 del ejemplo E-07 está forzado.
