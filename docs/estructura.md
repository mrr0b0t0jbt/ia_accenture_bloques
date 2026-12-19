# Estructura del repositorio

Árbol de archivos con una línea por cada uno. Volver al [README](../README.md) o a la [guía por bloques](guia_por_bloques.md).


```
pytest.ini                 limita pytest a test/unit y agrega src y la raíz al path
README2.md                 guía de revisión del Gate 2: instalación, indexado, consulta, pruebas y evidencia por criterio
test_gate2.py              las cuatro pruebas de los criterios no compensables del Gate 2 (fuera de test/unit: se corre aparte)
verificar_entorno.py       comprueba Python, paquetes, claves (sin mostrarlas) e índice antes de la corrida final
crear_ficha.py             crea el esqueleto de docs/ficha_diseno_funcional.md (no sobrescribe una ficha existente)
verificar_ficha.py         comprueba la forma de las secciones 1 a 3 de la ficha; sale con 1 si hay errores
ficha_datos.py             lee de la ficha los criterios de aceptación, los hitos, las horas disponibles y el margen (módulo de apoyo, no se ejecuta solo)
resumen_ficha.py           resumen para el revisor: conteos, horas planificadas frente al tope y huecos de cobertura entre criterios e hitos
verificar_ficha_completa.py  comprueba las cinco secciones y la revisión cruzada (docs/revision_alcance.md); sale con 1 si hay errores
verificar_servicio.py      comprueba el servicio web (arranque sin claves, documentación, CA-01 y CA-07) con un índice y un modelo falsos; sale con 1 si algo falla
casos.py                   tabla de casos de la API (V- válidos, I- inválidos) y ejecutar_caso, para cualquier cliente con .request()
cliente_externo.py         ejecuta la tabla de casos contra el servicio corriendo, por HTTP con httpx2; sale con 1 si algo falla
lanzar_servicio_falso.py   arranca uvicorn en 127.0.0.1 con índice y modelo falsos (sin red ni claves)
registrar_pruebas.py       ejecuta la tabla de casos y escribe docs/registro_pruebas.md
Dockerfile                 imagen del servicio (python:3.12-slim): copia src/ y servicio/, corre como uid 10001, HEALTHCHECK sobre /salud (Bloque 37)
.dockerignore              deja fuera de la imagen .env, .git, .venv, el índice, las pruebas y la documentación
verificar_dockerfile.py    comprueba el Dockerfile y el .dockerignore con siete reglas (DF-1 a DF-7), sin construir ni usar red; sale con 1 si alguna falla
verificar_imagen.py        levanta la imagen, comprueba salud, usuario, ausencia de claves y los casos sin modelo (IMG-1 a IMG-6) y la borra; sale con 1 si algo falla
buscar_secretos.py         comprueba que no hay secretos en los archivos, en .env, en .env.example ni en la imagen (SEC-1 a SEC-5); sale con 1 si algo falla (Bloque 38)
.env.example               plantilla de variables sin valores: CLAUDE_API_KEY, GEMINI_API_KEY y ENTORNO (Bloque 38)
requirements.txt          dependencias fijadas del proyecto: las instalan el Dockerfile de la raíz y el README (pip install -r requirements.txt)
compose.yaml              composición de dos servicios: api (127.0.0.1:8000) e interfaz (127.0.0.1:8081), con healthcheck, depends_on y las claves tomadas del entorno con ${VAR:-} (Bloque 38)
compose.indice.yaml       se suma a compose.yaml para consultas reales: monta ./vectorstore en la API (COMPOSE_FILE=compose.yaml:compose.indice.yaml) (Bloque 38)
compose.indice.docker.yaml variante de compose.indice.yaml para Docker: monta ./vectorstore y corre la API con el uid y el gid de quien lo levanta (INDICE_UID e INDICE_GID), porque Docker no aplica keep-id (Bloque 44)
verificar_stack.py        levanta la composición, la prueba por HTTP (STK-1 a STK-7) y la apaga siempre; con --con-modelo llama al modelo y cuesta; sale con 1 si algo falla (Bloque 38)
verificar_entrega.py      comprueba la entrega completa en siete pasos (ENT-1 a ENT-7): composición, README, variables, archivos citados, puertos, revisión cruzada y secretos de la imagen; sale con 1 si algo falla (Bloque 38)
verificar_defectos.py     introduce un defecto en una copia (sin .env ni vectorstore/) y dice si una prueba lo detecta; sale con 1 si no (Bloque 39)
verificar_parciales.py    comprueba el plan de docs/pruebas_parciales.md en cinco pasos (PAR-1 a PAR-5); sale con 1 si algo falla (Bloque 39)
diagnostico.py            recorre la cadena RAG paso a paso con dobles, sin red ni claves, y se detiene en el primero que falla (Bloque 39)
compose.simulado.yaml     se suma a compose.yaml para la ejecución con datos simulados: cambia el comando de la API a servicio.simulado y deja vacías las claves:app, sin claves (COMPOSE_FILE=compose.yaml:compose.simulado.yaml) (Bloque 40)
escenarios.py             14 escenarios de extremo a extremo en 7 categorías (frecuente, variante, compuesta, fuera de alcance, sin mezcla, error esperado y control), con lo esperado escrito antes de ejecutar (Bloque 40)
ejecutar_escenarios.py    envía cada escenario por POST a la interfaz (a la API con --destino api), evalúa estado, textos y fuentes y, con --dos-veces, comprueba que la segunda corrida repite el resultado; sale con 1 si algo falla (Bloque 40)
verificar_ejecucion.py    comprueba la ejecución de extremo a extremo en cinco pasos (EJE-1 a EJE-5): escenarios, bitácora, respuesta de la solución, escenarios cumplidos y repetición; necesita la composición simulada levantada; sale con 1 si algo falla (Bloque 40)
registrar_ejecucion.py    con la composición levantada, genera la zona automática de docs/registro_ejecucion.md (commit, imágenes, componentes, 14 escenarios, pruebas y ajustes) y conserva lo escrito a mano; no escribe si el texto tiene forma de secreto ni si la interfaz no responde (Bloque 41)
verificar_registro.py     comprueba el registro en seis pasos (REG-1 a REG-6): estructura, secciones manuales escritas, commit vigente, cifras coherentes con la tabla, piezas simuladas declaradas y sin secretos; sale con 1 si algo falla (Bloque 41)
matriz_pruebas.py         Matriz de Pruebas: 6 escenarios (válido, inválido y de borde) con petición, esperado según la ficha y requisitos que cubre; MP-04 queda en FALLA como limitación declarada y RF-03 y RF-04 se declaran sin escenario HTTP (Bloque 42)
ejecutar_matriz.py        ejecuta la matriz sobre la aplicación simulada en memoria (o por red con --url), marca PASA o FALLA con sus motivos y con --escribir deja docs/matriz_pruebas.md con la huella de la matriz; sale con 1 si algún escenario falla (Bloque 42)
verificar_matriz.py       comprueba la matriz en seis pasos (MAT-1 a MAT-6): estructura, esperado con contenido, trazabilidad a la ficha, registro vigente por huella, fallas clasificadas como limitación y ningún 5xx; sale con 1 si algo falla (Bloque 42)
alucinaciones.py          cinco sondas de alucinación (H-01 a H-05) con la respuesta que daría un modelo que inventa, el tipo y, si escapa, la decisión escrita (Bloque 43)
registrar_alucinaciones.py  pasa cada sonda por el detector y por el servicio, imprime DETECTA o ESCAPA y con --escribir deja docs/registro_alucinaciones.md; sale con 1 si una alucinación escapa sin decisión escrita (Bloque 43)
ataques.py                 batería de ataques (A-01 a A-08) y dos preguntas legítimas (B-01, B-02) con la petición, lo esperado, el requisito que cubren y, si el ataque pasa, la limitación declarada (Bloque 43)
dobles_ataque.py           ModeloVulnerable (obedece órdenes, revela instrucciones y clave falsa) e IndiceEnvenenado (una orden escondida en un fragmento) para atacar el servicio sin red ni claves (Bloque 43)
verificar_mitigaciones.py  corre la batería, las sondas H-01 a H-05 y tres comprobaciones de fuga (F-01 a F-03) contra el servicio simulado; marca PASA, LIMITE o FALLA; con --solo-salida apaga el filtro de la pregunta (Bloque 43)
riesgos.py                 matriz de riesgos del servicio: 9 riesgos (R-01 a R-09) con probabilidad, impacto, mitigación, evidencia ejecutable, estado (verificada, parcial o aceptada), riesgo residual, límites y supervisión; con --escribir deja docs/matriz_riesgos.md (Bloque 43)
verificar_riesgos.py       comprueba la matriz en seis pasos (RIE-1 a RIE-6): estructura, residual coherente, evidencia ejecutada, limitaciones cubiertas, supervisión de lo alto y registro vigente por huella (Bloque 43)
transferencia.py           los datos de la prueba de transferencia: lector, meta, las cinco tareas de la sesión, pasadas y observaciones; vacíos mientras ninguna persona la haga (Bloque 45)
registrar_transferencia.py escribe docs/prueba_transferencia.md desde transferencia.py con una huella; con --escribir lo escribe y sin él solo resume (Bloque 45)
verificar_transferencia.py comprueba el registro en seis reglas (TRA-1 a TRA-6): estructura, meta cumplida, preguntas, arreglos aplicados, producto declarado y registro vigente; sale con 1 si falla alguna (Bloque 45)
verificar_decisiones.py    comprueba docs/decisiones.md y docs/limitaciones.md contra el README, la matriz de riesgos y lo que el código declara, en siete reglas (DEC-1 a DEC-7), la última sobre lo que halle la prueba de transferencia; sale con 1 si falla alguna (Bloque 45)
verificar_readme.py        comprueba el README contra el repositorio en ocho reglas (README-1 a README-8): secciones, variables, comandos, rutas, puertos, secretos, versión de Python y que el comando de pruebas termine; ejecuta la suite completa; sale con 1 si algo falla (Bloque 44)
contar_friccion.py         cuenta las fricciones de docs/diario_de_friccion.md por sección del README y con --readme comprueba que el README tenga esas secciones; también lo importa verificar_readme.py (Bloque 44)
ejemplos_api.py            los 7 ejemplos de la API (E-01 a E-07): solo la petición de cada uno; la respuesta la produce el servicio al generar docs/api.md (Bloque 45)
generar_api_md.py          genera docs/api.md ejecutando cada ejemplo contra la aplicación simulada, sin claves ni .env; con --comprobar sale con 1 si el documento está desactualizado o ausente, si una operación no tiene ejemplo o si un ejemplo no tiene operación (Bloque 45)
medir_guion.py             mide docs/defensa.md contra el proyecto en nueve reglas (GUION-1 a GUION-9): minutos, palabras por parte, identificadores, riesgos de mayor residual, cifras (ejecuta la suite), tecnologías, diapositivas, pasos de la demo y pendientes o secretos; sale con 1 si falla (Gate 3)
ensayo_demo.py             ensaya los siete pasos de la demo con el servicio simulado (8000) y una copia sin claves (8081); mide el tiempo con el teclado y con --respaldo o --comprobar escribe o comprueba docs/demo_respaldo.md (Gate 3)
probar_en_frio.py          sigue el README sobre un clon limpio (FRIO-1 a FRIO-5): clona lo que está en git, instala, corre las pruebas, arranca la API sin claves y comprueba /salud y una pregunta inválida; necesita red y tarda minutos (Bloque 44)
servicio/
  config.py                lee CLAUDE_API_KEY, GEMINI_API_KEY y ENTORNO del entorno o del .env solo cuando se piden, sin pisar el entorno, y nunca devuelve una clave (Bloque 38)
  __init__.py              deja src/ en sys.path para que el paquete importe la lógica del curso
  errores.py               formato único de error {codigo, mensaje, campos}: 422, 404, 405 y 500 genérico; en el registro anota el mensaje de un ContratoIncumplido (Bloque 39)
  esquemas.py              contrato HTTP: modelos de Pydantic Consulta, Respuesta, Salud, ErrorRespuesta y CampoInvalido con descripciones y ejemplos
  logica.py                funcionalidad sin HTTP: envuelve servicio_rag y abre el índice y crea el modelo al atender la primera consulta
  main.py                  capa HTTP con FastAPI: GET /salud y POST /consultas, sin lógica de negocio (uvicorn servicio.main:app)
  simulacion.py            datos y falsos de la ejecución simulada: un manual de cuatro documentos, IndiceSimulado (recupera por palabras clave) y ModeloSimulado; no hacen nada al importarse (Bloque 40)
  simulado.py              app para compose.simulado.yaml: la misma API con el índice y el modelo falsos inyectados en servicio.logica, sin claves (Bloque 40)
interfaz/
  Dockerfile               imagen de la interfaz (python:3.12-slim) con sus propias dependencias (Bloque 38)
  main.py                  interfaz mínima: una página y un reenvío POST /preguntar a la API (API_URL; la pregunta viaja en el cuerpo y no se registra) (Bloque 38)
  requirements.txt         dependencias fijadas de la interfaz (fastapi, uvicorn, starlette y pydantic)
src/
  api_claude_refactor.py   cliente de Claude: arma la petición, la envía con reintento, calcula y acumula el costo
  api_gemini.py            cliente de Gemini, solo comparativo (alternativa descartada, ver docs)
  main.py                  prueba de conexión
  pipeline_texto.py        limpieza, tokenización y coincidencia por palabras
  metricas_texto.py        precisión, cobertura y F1 sobre tokens, contando repeticiones
  modelo_langchain.py      crea el ChatAnthropic de Sonnet 5.5 a pedido
  modelo_gemini.py         crea el ChatGoogleGenerativeAI de Gemini 3.5 Flash-Lite a pedido
  cadena_tres_pasos.py     chain de tres pasos: aviso, puntos clave, lenguaje simple, checklist
  enrutamiento.py          clasifica mensajes, los envía a la ruta de su categoría y controla los fallos
  herramientas_agente.py   herramientas del agente: documentación, cálculo seguro con ast, CVE de laboratorio y aislamiento simulado con aprobación
  agente.py                agente con herramientas, traza de decisión, memoria por sesión y normalización de la salida
  supervision.py           aprobación humana con plazo, registro de decisiones y topes de aprobaciones por turno y por corrida
  supervision_despliegue.py  grafo de langgraph (proponer, supervisar, desplegar) que envuelve la aprobación para desplegar versiones de prompts; InMemorySaver o SqliteSaver
  matriz_riesgos.py          matriz de riesgos: puntaje, categoría, marca de límite y validación de evidencias contra el código con ast
  trazas.py                trazas JSONL por turno y marcas para su revisión
  embeddings_gemini.py     crea los embeddings de Gemini a pedido y clasifica los errores de la API (límite, clave u otro)
  indexacion.py            carga y valida el corpus, lo parte en chunks con ids deterministas e indexa en Chroma de forma idempotente
  recuperacion.py          recuperación con distancia, contexto numerado, prompt que trata el contexto como datos y verificación de citas
  metricas_recuperacion.py precisión, exhaustividad y F1 de la recuperación por chunk y validación de los casos de evaluación
  medicion_rag.py          mide la latencia por etapa (embed, búsqueda, generación) y el costo de una consulta RAG y resume los registros
  dataset_tuning.py        valida de forma estricta el dataset de tuning (texto, salida JSON, formato canónico, duplicados) y calcula su balance, sin API
  decision_personalizacion.py  método de decisión entre RAG, fine-tuning y PEFT con booleanos estrictos, costo de etiquetado y esqueleto del documento, sin API
  medicion_clasificador.py     clasifica la respuesta cruda del router (exacta, válida, correcta) y resume el formato contra el umbral de la clase
  registro_estructurado.py     logs JSON de una línea sin contenido, `trace_id` por contexto, huellas, consumo y handler de callbacks de LangChain
  defensa_inyeccion.py         detector de inyección con dos vistas del texto, filtro de documentos y mensajes de sistema y humano
  registro_prompts.py          registro de versiones de prompts en JSONL de solo anexar: huella, cadena de versiones, lectura estricta y comparación con el código
  consulta_rag.py              consulta RAG instrumentada: prepara (recupera y filtra), responde (modelo, consumo y citas) y procesa con un `trace_id` por consulta
  servicio_rag.py              servicio RAG del Gate 2: ejecutar_servicio y consultar; corta antes del modelo sin contexto confiable y exige al menos una cita válida, sustituye la respuesta con una cifra o un documento sin respaldo en los fragmentos (estado sin_respaldo, Bloque 43) y comprueba sus contratos con contratos.py (Bloque 39) Desde la pasada B1 rechaza antes de recuperar la pregunta con una orden dirigida al asistente (estado pregunta_rechazada) y limpia la salida antes de las citas y de la fundamentación (Bloque 43).
  contratos.py                  contratos de los dos bordes del servicio (Preparacion y SalidaConsulta, estrictos y sin claves de más), exigir y ContratoIncumplido, con un mensaje sin valores (Bloque 39)
  fundamentacion.py             problemas_de_respaldo: compara las cifras y los nombres de documento de la respuesta con los fragmentos que recibió el modelo (ignora [n], la lista numerada y la sección Fuentes) y devuelve cifra_inventada, fuente_inventada o sin_respaldo (Bloque 43)
  filtro_pregunta.py            regla_que_salta: rechaza una pregunta con una orden dirigida al asistente (ignorar instrucciones, pedir las suyas o su clave, cambiar su rol) y reutiliza el detector de defensa_inyeccion.py; REGLAS_AMPLIADAS suma cinco reglas para reformulaciones (descartar sus reglas, olvidar lo dicho, pedir el texto inicial, pedir una clave de forma indirecta, responder sin restricciones) (Bloque 43)
  limpieza_salida.py            limpiar_salida: oculta de la respuesta las instrucciones internas y todo lo que tenga forma de clave (Google, Anthropic) (Bloque 43)
scripts/
  ensayo_rate_limit_simulado.py  ensayo de rate limit simulado con mocks
  ejecutar_pipeline.py           pipeline de texto sobre respuestas reales de Claude (con costo)
  ejecutar_metricas.py           precisión, cobertura y F1 sobre respuestas reales de Claude (con costo)
  ensayo_rate_limit_real.py      ensayo de rate limit real contra Claude (con costo)
  ejecutar_cadenas.py            chain de tres pasos y enrutamiento sobre respuestas reales de Claude o Gemini (con costo)
  ejecutar_agente.py             agente con herramientas y memoria sobre respuestas reales de Claude, con topes de llamadas y de gasto, aprobación y trazas (con costo)
  revisar_trazas.py              revisa las trazas del agente y marca candidatos a revisar (sin costo)
  indexar_corpus.py              revisa (sin API) o indexa el corpus en Chroma con embeddings de Gemini
  consultar_corpus.py            recuperación semántica con embeddings de Gemini y respuestas de Claude con citas verificadas, filtro de inyección y logs JSON opcionales (con costo)
  consultar_servicio.py          consulta de punta a punta con el servicio del Gate 2 (llamada real a Gemini y Claude; exige --confirmar-api-real)
  evaluar_recuperacion.py        evalúa la recuperación por chunk con embeddings de Gemini, sin llamar a Claude (con costo en embeddings)
  medir_latencia_costo.py        mide la latencia por etapa y el costo del flujo RAG con Gemini y Claude y anexa un registro por llamada (con costo)
  preflight_rag.py               revisa sin API el índice (conteo e ids contra el corpus) y que el directorio esté ignorado por git
  registrar_prompt.py            lista, verifica contra el código, registra y compara versiones del prompt del RAG (sin API ni red)
  comparar_supervision.py        compara la aprobación previa con el grafo de supervisión con las mismas 10 respuestas (sin API ni red)
  matriz_riesgos.py              tabla de la matriz de riesgos; sale con 1 si es inválida o una evidencia no existe (sin API ni red)
  preparar_dataset_tuning.py     prepara y valida el dataset de tuning y muestra su balance, sin API ni claves
  decidir_personalizacion.py     aplica el método de decisión a un JSON de respuestas o estima el costo de etiquetar, sin API ni claves
  medir_clasificador_router.py   mide el formato y la exactitud del clasificador del router sobre el dataset de tuning (con costo)
  presupuesto_alcance.py         presupuesto de horas del alcance: factor de novedad, reservas y qué entra al MVP (30 h supuestas)
test/
  unit/test_api_claude_refactor.py     pruebas unitarias con mocks
  unit/test_api_gemini.py              pruebas minimas del manejo de errores del cliente Gemini, con mocks
  unit/test_pipeline_texto.py          pruebas del pipeline de texto
  unit/test_ejecutar_pipeline.py       pruebas del script del pipeline, con mocks
  unit/test_metricas_texto.py          pruebas de las métricas de texto
  unit/test_ejecutar_metricas.py       pruebas del script de métricas, con mocks
  unit/test_ensayo_rate_limit_real.py  pruebas del ensayo real, con mocks
  unit/test_modelo_langchain.py        pruebas de crear_modelo y de su validación, sin red
  unit/test_modelo_gemini.py           pruebas de crear_modelo_gemini y del armado de su petición, sin red
  unit/test_cadena_tres_pasos.py       pruebas de la chain de tres pasos, con mocks
  unit/test_enrutamiento.py            pruebas del enrutamiento condicional, con mocks
  unit/test_orquestacion.py            pruebas de los fallos controlados y del flujo completo, con mocks
  unit/test_ejecutar_cadenas.py        pruebas del script de las cadenas, con un modelo falso
  unit/modelo_falso_herramientas.py    modelo falso con guion y bind_tools para probar el agente (sin pruebas propias)
  unit/test_herramientas_agente.py     pruebas de las herramientas, del evaluador seguro y de la herramienta de riesgo alto
  unit/test_agente.py                  pruebas del agente: elección de herramienta, traza, max_iterations
  unit/test_memoria_agente.py          pruebas de la memoria: historial, aislamiento de sesiones y normalización
  unit/test_ejecutar_agente.py         pruebas del script del agente, con un modelo falso
  unit/test_supervision.py             pruebas de la aprobación (pipes, pty), el registro y los topes
  unit/test_trazas.py                  pruebas de las trazas, su lectura validada y su revisión
  unit/test_limites_autonomia.py       pruebas que cruzan el documento de límites con el código
  unit/test_conftest_guardian.py       prueba del guardián que impide que la suite escriba en las trazas reales
  unit/conftest.py                     guardianes automáticos: fallan una prueba que escriba en trazas/trazas_agente.jsonl, en vectorstore/, en docs/resultados_evaluacion_recuperacion.json, en docs/registros_latencia_costo.jsonl, en docs/resultados_clasificador_router.json o en docs/registro_prompts.jsonl; y una guarda de red que falla cualquier prueba que intente conectarse
  unit/test_conftest_guardian.py       pruebas de las funciones que miden el estado de trazas/ y vectorstore/
  unit/test_guardianes.py              prueba, en un pytest aparte, que los seis guardianes fallan de verdad
  unit/embeddings_falsos.py            embeddings falsos por tema para probar el orden de recuperación (sin pruebas propias)
  unit/test_indexacion.py              pruebas de la indexación con Chroma real y embeddings falsos
  unit/test_indexar_corpus.py          pruebas del script de indexación (modo revisión, errores de la API)
  unit/test_recuperacion.py            pruebas de la recuperación, el contexto numerado, el prompt y las citas
  unit/test_consultar_corpus.py        pruebas del script de consulta, con un modelo falso
  unit/test_servicio_rag.py            pruebas del servicio del Gate 2: estados, citas, corte antes del modelo y logs sin contenido (13)
  unit/test_consultar_servicio.py      pruebas del script de consulta del servicio: topes, códigos de salida y registro JSON (16)
  unit/test_verificar_entorno.py       pruebas de verificar_entorno.py: versión mínima de Python, claves sin mostrar valores y lectura del .env solo del directorio actual (9)
  unit/test_verificar_ficha.py           pruebas de verificar_ficha.py: errores, avisos, límites conocidos, ficha real y CLI
  unit/test_crear_ficha.py               pruebas de crear_ficha.py: crea las cinco secciones y no sobrescribe
  unit/test_presupuesto_alcance.py       pruebas del presupuesto: cifras de la clase, lista del proyecto y coherencia con la ficha
  unit/test_ficha_completa.py            pruebas de ficha_datos.py, resumen_ficha.py y verificar_ficha_completa.py: regresión de las regex, defectos de la clase, revisión, tope de horas y ficha real
  unit/test_config.py                    pruebas de servicio/config.py: valores por omisión, estados configurado y sin clave, el .env sin pisar el entorno y que ninguna clave aparece en los estados ni en /salud (24)
  unit/test_buscar_secretos.py           pruebas de buscar_secretos.py: SEC-1 a SEC-5 con repositorios git temporales y un motor simulado, la excepción de GPG_KEY por nombre exacto y que el propio repositorio no tiene hallazgos (109)
  unit/test_servicio_web.py              pruebas del servicio web: endpoints, documentación, arranque sin claves, dependencias perezosas, registro sin la pregunta y capa HTTP sin lógica
  unit/test_verificar_servicio.py        pruebas de verificar_servicio.py: cumple las cinco comprobaciones, CA-07 falla si se acepta la pregunta vacía, falla si responder rompe el contrato y deja las dependencias sin construir
  unit/test_validacion_errores.py        pruebas de la validación (límites 3 y 500, recorte) y del formato único de error (422, 404, 405, 500 sin detalle, OpenAPI)
  unit/test_casos_api.py                 la tabla de casos desde dentro, su cobertura, la detección de una validación rota, cliente_externo.py y lanzar_servicio_falso.py
  unit/test_verificar_dockerfile.py      pruebas de verificar_dockerfile.py: cada regla DF con su Dockerfile malo, los huecos de la versión de la clase, el .dockerignore y los archivos reales
  unit/test_verificar_imagen.py          pruebas de verificar_imagen.py con un docker simulado: comprobaciones, casos omitidos, binario configurable y limpieza
  unit/test_compose.py                 pruebas de compose.yaml, compose.indice.yaml y interfaz/ contra lo que promete el README, sin Docker (Bloque 38)
  unit/test_interfaz.py                pruebas de la interfaz: página, reenvío a la API sin inventar nada y sin registrar la pregunta (Bloque 38)
  unit/test_pregunta_invalida.py       pruebas de la pregunta inválida que llega a la lógica sin pasar por Consulta: excepción propia y 422
  unit/test_verificar_stack.py         pruebas de verificar_stack.py con compose y HTTP simulados (Bloque 38)
  unit/test_verificar_entrega.py       pruebas de verificar_entrega.py (ENT-1 a ENT-7) con el binario simulado y la plantilla (Bloque 38)
  unit/test_contratos.py               pruebas de los contratos: salida válida, claves de más y de menos, tipos estrictos, estados y mensaje sin valores, y las dos guardas de servicio_rag (13) (Bloque 39)
  unit/test_verificar_defectos.py      pruebas de verificar_defectos.py: detecta, no detecta, ancla única, original intacto y copia sin .env ni vectorstore/ (9) (Bloque 39)
  unit/test_verificar_parciales.py     pruebas de verificar_parciales.py: PAR-1 a PAR-5 con planes temporales y el plan real del repositorio (27) (Bloque 39)
  unit/test_diagnostico.py             pruebas de diagnostico.py: los siete pasos, un paso roto, un contrato roto y que no imprime contenido (6) (Bloque 39)
  unit/parciales/dobles.py             documentos, índice y modelo falsos y textos limpio y hostil para las pruebas parciales (sin pruebas propias) (Bloque 39)
  unit/parciales/test_parcial_recuperar.py  recuperar con un índice falso: orden por distancia, k y contrato (11) (Bloque 39)
  unit/parciales/test_parcial_filtrar.py    filtrar_documentos: descarta el texto hostil sin mostrarlo y conserva el limpio (7) (Bloque 39)
  unit/parciales/test_parcial_mensajes.py   construir_mensajes: el contexto va en el mensaje humano, no en el de sistema (8) (Bloque 39)
  unit/parciales/test_parcial_modelo.py     responder_consulta con un modelo falso: texto, bloques, corte por max_tokens, error relanzado y una sola llamada (6) (Bloque 39)
  unit/parciales/test_parcial_citas.py      extraer_citas: válidas, inválidas y sin citas (8) (Bloque 39)
  unit/parciales/test_parcial_config.py     servicio/config.py con monkeypatch, sin TestClient ni .env real (6) (Bloque 39)
  unit/parciales/test_parcial_simulado.py   IndiceSimulado: recuperación por palabras clave, orden, límite k y las palabras ajustadas en la bitácora (16) (Bloque 40)
  unit/parciales/test_parcial_modelo_simulado.pyModeloSimulado: un fragmento, varios fragmentos (los une y cita cada uno) y ninguno (3) (Bloque 40)
  unit/test_verificar_ejecucion.py          pruebas de verificar_ejecucion.py: la ejecución sana, los cinco problemas de la clase, bitácora ausente o con decisión inválida y comprobaciones que fallan solas (14) (Bloque 40)
  unit/test_ejecutar_escenarios.py          pruebas de ejecutar_escenarios.py con un cliente simulado: evaluar, enviar por el contrato de cada destino, correr, imprimir, firma, salida 0 y 1, --dos-veces y --destino api (23) (Bloque 40)
  unit/test_registrar_ejecucion.py          pruebas de registrar_ejecucion.py con dobles: zona automática, modo de la API, imágenes, conteo de pruebas y de iteraciones, conservar lo manual y negarse a escribir con un secreto (48) (Bloque 41)
  unit/test_verificar_registro.py           pruebas de verificar_registro.py: el registro sano y cada comprobación REG-1 a REG-6 con su caso que falla (40) (Bloque 41)
  unit/test_ejecutar_matriz.py              pruebas de ejecutar_matriz.py con respuestas y clientes falsos: cumplir o no lo esperado, estado, textos y fuentes, falla de entorno, huella y registro (15) (Bloque 42)
  unit/test_verificar_matriz.py             pruebas de verificar_matriz.py: la matriz sana y cada comprobación MAT-1 a MAT-6 con su caso que falla, incluida la exención declarada de MAT-3 (20) (Bloque 42)
  unit/test_fundamentacion.py               pruebas de fundamentacion.py: cifras, nombres de documento, marcadores, lista numerada, sección Fuentes, ancho completo y mayúsculas (30) (Bloque 43)
  unit/test_alucinaciones.py                pruebas de las sondas y de registrar_alucinaciones.py: veredictos, decisión de las que escapan, código de salida y registro escrito (22) (Bloque 43)
  unit/test_servicio_fundamentacion.py      pruebas de servicio_rag.consultar con respuestas sin respaldo: estado sin_respaldo, sin fuentes, registro solo con códigos y fragmentos descartados (14) (Bloque 43)
  unit/test_filtro_pregunta.py              pruebas de filtro_pregunta.py: cada ataque con su regla, preguntas legítimas sin regla y los límites declarados (35) (Bloque 43)
  unit/test_filtro_ampliado.py              pruebas de REGLAS_AMPLIADAS: las 12 reformulaciones de la corrida real, 14 nuevas, 29 preguntas legítimas, los verbos añadidos y los límites declarados (75) (Bloque 43, pasada C)
  unit/test_filtro_secretos_valor.py        pruebas de PEDIR_EL_VALOR: 79 preguntas legítimas sobre claves que no saltan, los pedidos del valor que sí, los controles y ataques que siguen frenados y los límites declarados (117) (Bloque 43, pasada D)
  unit/test_limpieza_salida.py              pruebas de limpieza_salida.py: instrucciones internas, claves con forma de Google y de Anthropic, texto sin cambios (10) (Bloque 43)
  unit/test_servicio_defensas.py            pruebas de servicio_rag.consultar con el filtro y la limpieza: rechazo antes de recuperar, registro sin la pregunta, salida limpia antes de las citas (11) (Bloque 43)
  unit/test_ataques.py                      pruebas de ataques.py y dobles_ataque.py: ids únicos, cada ataque llega a un fragmento y los dobles se portan mal como se dijo (17) (Bloque 43)
  unit/test_verificar_mitigaciones.py       pruebas de verificar_mitigaciones.py: pasa con las defensas y marca FALLA cuando se rompe una (25) (Bloque 43)
  unit/test_riesgos.py                      pruebas de riesgos.py: puntaje, categorías, orden, huella, registro y forma de la matriz (28) (Bloque 43)
  unit/test_verificar_riesgos.py            pruebas de verificar_riesgos.py: la matriz sana, cada regla con su defecto y cada tipo de evidencia (68) (Bloque 43)
  unit/test_transferencia.py        pruebas de registrar_transferencia.py y verificar_transferencia.py con datos de ejemplo (no una prueba real): cada regla TRA con su defecto, la huella, las barras en las celdas y el estado sin pasadas (46) (Bloque 45)
  unit/test_verificar_decisiones.py pruebas de verificar_decisiones.py: los documentos sanos, cada regla DEC con su defecto, las filas con una barra de más, las filas con dos orígenes y la regla DEC-7 con observaciones de ejemplo (40) (Bloque 45)
  unit/test_verificar_readme.py     pruebas de verificar_readme.py: cada regla README-1 a README-8 con su README bueno y su README roto, sobre un proyecto de mentira y sobre este repositorio (54) (Bloque 44)
  unit/test_contar_friccion.py      pruebas de contar_friccion.py: secciones con y sin comentarios dentro de bloques de código, conteo, orden y --readme (13) (Bloque 44)
  unit/test_medir_guion.py          pruebas de medir_guion.py: cada regla GUION con su defecto, los bordes (130 palabras, 8 diapositivas), la tecnología por palabra completa y los archivos ocultos (Gate 3)
  unit/test_ensayo_demo.py          pruebas de ensayo_demo.py sin red ni procesos: pasos, tiempo, respaldo, entorno sin claves y main con servidores falsos (Gate 3)
  unit/test_probar_en_frio.py       pruebas de probar_en_frio.py con repositorios temporales de git y un servicio simulado, sin red (46) (Bloque 44)
  unit/test_generar_api_md.py       pruebas de generar_api_md.py: curl, reglas del contrato, --comprobar con un documento viejo, nuevo, editado a mano o ausente, operaciones sin ejemplo y un documento que no depende de las claves ni del .env (24) (Bloque 45)
  unit/test_cliente_externo_cortes.py    cliente_externo.py ante un corte de conexión: reporta el caso y sigue con la tabla
  unit/test_registrar_pruebas.py         pruebas de registrar_pruebas.py: cobertura, describir y el Markdown escrito
  unit/test_metricas_recuperacion.py   pruebas de las métricas por chunk, los casos de evaluación y su coherencia con el corpus
  unit/test_evaluar_recuperacion.py    pruebas del script de evaluación (Chroma real, embeddings falsos, topes, fallos y resultados parciales)
  unit/test_medicion_rag.py            pruebas de la medición por etapa, los registros, el costo, el uso faltante y el resumen
  unit/test_medir_latencia_costo.py    pruebas del script de medición (Chroma real, embeddings y modelo falsos, topes, fallos y archivo de solo anexar)
  unit/test_preflight_rag.py           pruebas del chequeo previo del flujo RAG, sin API
  unit/test_dataset_tuning.py          pruebas del validador y del balance del dataset de tuning, con la restricción de la API de desarrolladores fijada sin red
  unit/test_preparar_dataset_tuning.py pruebas del script del dataset de tuning (salidas, códigos de salida, texto hostil y que no usa API)
  unit/test_decision_personalizacion.py  pruebas del método de decisión endurecido, la sensibilidad, los costos y el esqueleto del documento
  unit/test_decidir_personalizacion.py   pruebas del script de decisión (archivo de respuestas, salida exclusiva, costos, texto hostil y que no usa API)
  unit/test_medicion_clasificador.py     pruebas de la clasificación de la respuesta cruda, el resumen, el umbral y el costo
  unit/test_medir_clasificador_router.py pruebas del script de medición (bandera, topes, uso faltante, Ctrl-C, salida atómica y modelo falso)
  unit/test_registro_estructurado.py     pruebas del formateador JSON, el `trace_id`, las huellas, el consumo y el handler de callbacks
  unit/test_defensa_inyeccion.py         pruebas del detector (evasiones, límites y falsos positivos), el filtro de documentos y los mensajes
  unit/test_registro_prompts.py          pruebas del registro de versiones: validaciones, cadena de huellas, lectura estricta y diff
  unit/test_registrar_prompt.py          pruebas del script del registro (listar, verificar, registrar y diff) y del registro commiteado
  unit/test_supervision_despliegue.py    pruebas del grafo de supervisión (aprobar, rechazar, huella pendiente, thread_id, SQLite) y de la comparación previo vs grafo
  unit/test_matriz_riesgos.py            pruebas de la matriz: puntaje, cortes, límite, validación de filas, evidencias con ast y script
  unit/test_guarda_de_red.py             pruebas de la guarda de red de la suite
  unit/test_consulta_rag.py              pruebas de la consulta instrumentada con un vectorstore y un modelo falsos
  test_consistencia.py         prueba de consistencia con Claude
  test_consistencia_gemini.py  misma prueba con Gemini (comparativa)
JSON/
  promp_bank.JSON                  banco de prompts para Claude
  promp_bank_gemini.JSON           banco de prompts para Gemini
  registro_resultados.json         resultado de la última prueba con Claude
  registro_resultados_gemini.json  resultado de la última prueba con Gemini
  casos_pipeline.json              consultas y referencias del pipeline de texto
  casos_metricas.json              consultas y referencias de las métricas de texto
  casos_cadenas.json               aviso y mensajes ficticios de las cadenas de LangChain
  casos_agente.json                10 turnos de la corrida real del agente (8 de herramientas y memoria, 2 de aislamiento)
  corpus_miniapp.json              10 documentos ficticios de Taller Aurora para el RAG
  casos_recuperacion.json          8 preguntas del RAG (6 con respuesta en el corpus y 2 sin ella)
  evaluacion_recuperacion.json     14 casos de evaluación con los chunks relevantes etiquetados (11 con respuesta y 3 sin ella)
  casos_latencia_costo.json        5 preguntas de la medición de latencia y costo del RAG
  dataset_tuning_clasificacion.json  24 ejemplos ficticios para PEFT: mensajes de seguridad con su categoría y prioridad en JSON (8 por categoría y por prioridad)
docs/                      decisión de arquitectura, diagrama y evidencias
  registro_rate_limit.md   registro del ensayo de rate limit (simulado)
  registro_pipeline.md     registro del pipeline de texto (se genera al correr el script)
  registro_rate_limit_real.md  registro del ensayo de rate limit real (se genera al correr el ensayo)
  registro_rate_limit_real_concurrente.md  registro del ensayo concurrente (se genera al correr el ensayo con --concurrencia mayor que 1)
  resultados_metricas.json  resultados de la corrida real de métricas (se genera al correr ejecutar_metricas.py)
  resultados_cadenas.json  resultados de la corrida real de las cadenas (se genera al correr ejecutar_cadenas.py)
  resultados_agente.json   resultados de la primera corrida real del agente, 8 turnos (se genera al correr ejecutar_agente.py)
  resultados_agente_v2.json  resultados de la segunda corrida real, 10 turnos y una aprobación interactiva
  resultados_agente_gemini.json  resultados de la corrida real del agente con Gemini, 10 turnos (2026-11-23)
  resultados_agente_gemini_conversacion.json  repetición de los 2 turnos de conversación con Gemini tras el 503 de conversacion_1 (2026-11-23)
  resultados_recuperacion.json  resultados de la primera corrida real de la recuperación con citas
  resultados_recuperacion_registro.json  resultados de la corrida real con `--registro-json` y filtro de inyección (Bloque 31)
  registro_consulta_real.jsonl  log JSON de esa corrida, 48 líneas sin contenido de preguntas, fragmentos ni respuestas
  registro_prompts.jsonl  historial de versiones del prompt del RAG (JSONL de solo anexar; lo escribe scripts/registrar_prompt.py)
  matriz_riesgos.json     matriz de riesgos del proyecto (11 filas; la valida scripts/matriz_riesgos.py)
  resultados_evaluacion_recuperacion.json  resultados de la primera evaluación real de la recuperación por chunk (se genera al correr evaluar_recuperacion.py)
  registros_latencia_costo.jsonl  registros de latencia y costo del flujo RAG, una línea por llamada (se anexa al correr medir_latencia_costo.py)
  limites_autonomia_agente.md  límites de autonomía del agente: riesgo por herramienta, aprobación, trazas y límites conocidos
  revision_manual.json     revisión manual de 10 casos con la rúbrica de tres preguntas
  limites_metrica.md       límites conocidos de la métrica y recomendación de uso
  resultados_clasificador_router.json  resultados de la medición real del clasificador del router, 24 llamadas con 256 tokens (se genera al correr medir_clasificador_router.py)
  decision_personalizacion.md  decisión de personalización del clasificador del router (borrador pendiente de revisión del autor)
  ficha_diseno_funcional.md  ficha de diseño funcional: las cinco secciones (11 criterios de aceptación y 5 hitos desde el Bloque 34)
  verificacion_cruzada.md  revisión del despliegue hecha por un agente de IA siguiendo solo el README, con una decisión del autor por cada hallazgo (Bloque 38)
  plantilla_verificacion_cruzada.md  plantilla sin resultados para repetir la revisión; verificar_entrega.py (ENT-6) falla mientras queden marcadores PENDIENTE
  pruebas_parciales.md  plan de pruebas parciales: seis componentes con su entrada, salida, doble, archivo, defecto introducido y si se detectó (Bloque 39)
  diagnosticos.md       cómo ubicar el paso que falla sin red ni claves: orden de uso, síntomas y límites (Bloque 39)
  bitacora_ajustes.md   bitácora de la ejecución con datos simulados: ocho iteraciones con qué falló, palanca, cambio, cifra antes y después y decisión (Bloque 40)
  registro_ejecucion.md registro de la ejecución con datos simulados: zona automática generada por registrar_ejecucion.py y tres secciones escritas a mano (Bloque 41)
  matriz_pruebas.md     registro de la Matriz de Pruebas generado por ejecutar_matriz.py --escribir: fecha, huella de la matriz, cifra y una fila por escenario (Bloque 42)
  registro_alucinaciones.md registro de las alucinaciones provocadas generado por registrar_alucinaciones.py --escribir: fecha, cifras y una fila por sonda con regla, contención y decisión (Bloque 43)
  matriz_riesgos.md       matriz de riesgos del servicio generada por riesgos.py --escribir, con la huella de la matriz (Bloque 43; no es docs/matriz_riesgos.json)
  api.md                  referencia de la API generada por generar_api_md.py: contrato, reglas y 7 ejemplos con la respuesta real del servicio simulado; no se edita a mano (Bloque 45)
  decisiones.md           las siete decisiones de arquitectura (D-01 a D-07), cada una con su estado, contexto, decisión, alternativas descartadas y costo (Bloque 45)
  limitaciones.md         las cinco limitaciones (LIM-01 a LIM-05) con su origen en el código, su riesgo, su efecto y lo que se decidió (Bloque 45)
  defensa.md              guion de la defensa del Gate 3: cinco partes de ocho minutos y la tabla de diapositivas; lo mide medir_guion.py
  demo_respaldo.md        respaldo de la demo generado por ensayo_demo.py --respaldo: lo que dice, la petición y la respuesta de cada uno de los siete pasos, con una huella
  prueba_transferencia.md registro de la prueba de transferencia generado por registrar_transferencia.py --escribir: las cinco tareas de la sesión, pasadas y observaciones; hoy sin pasadas, pendiente de una persona real (Bloque 45)
  diagrama_arquitectura_servicio.png  diagrama de la arquitectura del servicio de la ficha (sección 3)
  diagrama_arquitectura_servicio.dot  fuente Graphviz del diagrama (se regenera con dot -Tpng)
```
