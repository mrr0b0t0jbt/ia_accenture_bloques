# Miniaplicación de apoyo en ciberseguridad con Claude

Miniaplicación en Python que consume la API de Claude (Sonnet 5.5) mediante `requests` para apoyar a equipos técnicos de pequeñas empresas en el entendimiento y remediación de vulnerabilidades. Incluye un banco de prompts de SOC y una prueba que mide qué tan consistentes son las respuestas del modelo.

La elección del modelo está justificada en [docs/decision_arquitectura.md](docs/decision_arquitectura.md) y el diagrama en [docs/diagrama_arquitectura.png](docs/diagrama_arquitectura.png).

Esta página basta para levantar el servicio, comprobar que funciona y apagarlo. El detalle de cada bloque del curso (comandos, cifras medidas, decisiones y límites) está en [docs/guia_por_bloques.md](docs/guia_por_bloques.md) y el árbol de archivos en [docs/estructura.md](docs/estructura.md).

## Requisitos

Para levantar el servicio:

- Docker con Compose v2. Comprueba con `docker compose version`.
- Los puertos 8000 (API) y 8081 (interfaz) libres en tu equipo. La interfaz usa el 8081 y no el 8080 porque el 8080 suele estar ocupado.
- Las claves son opcionales para arrancar: sin ellas el servicio levanta y `/salud` dice `sin clave`. Para responder consultas reales hacen falta las dos y el índice (ver "Consultas reales").

Con Podman rootless no hay un servicio del motor: se levanta un socket y se apunta Docker a él. Medido con Podman 5.8.9 y el plugin `docker compose` 5.8.0:

```bash
podman system service --time=600 unix:///tmp/podman-compose.sock &
PODMAN_SVC=$!
export DOCKER_HOST=unix:///tmp/podman-compose.sock
```

Si lanzas cada comando por separado (sin una misma sesión de shell), no podrás capturar `$!`: busca el pid con `pgrep -af 'podman system service'`. Puede mostrar más de una línea (el shell que lo lanzó y el proceso real): el que hay que cerrar es el de la línea que empieza por `podman system service`.

Ese servicio se apaga solo tras 10 minutos sin actividad (`--time=600`) y, cuando caduca, `docker compose` ya no encuentra el motor: si pasa ese tiempo entre `up` y `down`, vuelve a ejecutar los dos comandos. Al terminar, "Cómo detener" explica cómo cerrarlo.

Para desarrollo y verificadores (opcional):

- Python 3.12 o superior (se desarrolla con 3.14; `README2.md` registra pruebas con 3.12, 3.13 y 3.14, y con 3.11 `pip install -r requirements.txt` falla porque `requirements.txt` fija `numpy==2.5.4`)
- Una API key de Anthropic ([console.anthropic.com](https://console.anthropic.com)), solo para consultar el modelo
- Opcional: una API key de Gemini ([aistudio.google.com/apikey](https://aistudio.google.com/apikey)), para `src/api_gemini.py`, `scripts/ejecutar_cadenas.py --proveedor gemini` y los embeddings del servicio
- El agente usa `langchain-classic` (`AgentExecutor`), fijado en `requirements.txt`

## Configuración

Copia la plantilla .env.example (`.env` está en `.gitignore`, nunca lo subas al repositorio). Para solo levantar el servicio puedes dejar las claves vacías, e incluso no crear el `.env`: sin él, `docker compose up` levanta igual y `/salud` responde 200 (medido dos veces, con y sin la composición simulada). Completa las claves que correspondan solo si vas a consultar el modelo:

```bash
cp .env.example .env             # Linux / macOS
# copy .env.example .env         # Windows
```

| Variable | Hace falta | Uso |
|---|---|---|
| `CLAUDE_API_KEY` | para consultar el modelo | (secreto) API key de Anthropic |
| `GEMINI_API_KEY` | para consultas reales y Gemini | (secreto) Solo para `src/api_gemini.py` y `scripts/ejecutar_cadenas.py --proveedor gemini`; en el servicio web, los embeddings de la consulta |
| `ENTORNO` | nunca (tiene valor por omisión) | (configuración) No es un secreto: `desarrollo` (por omisión) o `produccion`. `GET /salud` la informa |

El servicio web (`servicio/config.py`) lee estas variables cuando se piden, nunca al importar, y no pisa las que ya estén definidas en el entorno (`load_dotenv` con `override=False`). `GET /salud` responde `estado`, `entorno`, `modelo` y `embeddings`; los dos últimos valen `configurado` o `sin clave` y nunca muestran la clave.

Los secretos son `CLAUDE_API_KEY` y `GEMINI_API_KEY`; `ENTORNO` es configuración. El archivo `.env` no se sube a git y el contenedor recibe las variables al arrancar: no se guardan en ninguna imagen. Para solo levantar el servicio, cualquiera de las dos puede quedar vacía.

## Cómo arrancar

Desde la raíz del repositorio:

```bash
docker compose up -d --build --wait
```

Construye las dos imágenes (`asistente-vulnerabilidades/api:0.3` e `interfaz:0.1`) y, por `--wait`, no devuelve el control hasta que ambos servicios estén sanos (sin esa opción vuelve antes y las comprobaciones siguientes pueden fallar por ir demasiado rápido). La primera vez instala las dependencias: 22 segundos medidos con Podman y la imagen base ya descargada; sin ella, suma la descarga. Cuando termina, queda en estas direcciones:

- API y su documentación: http://127.0.0.1:8000/docs
- Estado de la API: http://127.0.0.1:8000/salud
- Interfaz web: http://127.0.0.1:8081

Sin claves, esta composición solo responde `/salud` y las preguntas inválidas: una pregunta válida da 500 `error_interno`. Para poder hacer preguntas válidas sin claves, levanta la composición simulada:

```bash
COMPOSE_FILE=compose.yaml:compose.simulado.yaml docker compose up -d --build --wait
```

Usa un índice y un modelo falsos (`servicio/simulacion.py`). El índice simulado no es el corpus: solo conoce cuatro documentos (politica_parcheo, aviso_cve_2099_10002, escalamiento y excepciones), elige por palabras clave y el modelo cita el primer fragmento que recibe. Las respuestas sirven para ver el formato y los estados; para juzgar su contenido, contrástalas con esos cuatro textos. El corpus real, con 10 documentos, está en `JSON/corpus_miniapp.json` y solo se usa con el índice real (ver "Consultas reales").

Para arrancar solo la API, sin Docker, con el entorno de "Instalación para desarrollo" activo y desde la raíz del repositorio:

```bash
python -m uvicorn servicio.main:app --port 8000
```

Sin claves arranca igual y `/salud` dice `sin clave`. Se detiene con Ctrl+C.

### Consultas reales (opcional, con costo)

Sin claves ni índice, la API responde `/salud` y rechaza las preguntas inválidas, pero una pregunta válida da error. Para consultas reales:

1. Completa `CLAUDE_API_KEY` y `GEMINI_API_KEY` en `.env`.
2. Crea el índice con las dependencias de desarrollo instaladas (llama a la API de embeddings de Gemini): `python scripts/indexar_corpus.py --confirmar-api-real`.
3. Levanta con el índice montado: `docker compose -f compose.yaml -f compose.indice.yaml up -d --build --wait`.

`compose.indice.yaml` monta `vectorstore/` y usa `userns_mode: keep-id`, una opción de Podman. Docker la acepta pero no la aplica: el contenedor sigue corriendo con el uid 10001 y el índice, que es tuyo, queda de solo lectura (en el log: `attempt to write a readonly database`).

Con Docker, usa `compose.indice.docker.yaml`, que corre la API con tu uid y gid:

```bash
INDICE_UID=$(id -u) INDICE_GID=$(id -g) docker compose -f compose.yaml -f compose.indice.docker.yaml up -d --build --wait
```

Con `sudo docker`, pasa las variables a sudo: `sudo env INDICE_UID=$(id -u) INDICE_GID=$(id -g) docker compose -f compose.yaml -f compose.indice.docker.yaml up -d --build --wait`. Si no defines las dos variables, Compose se detiene y lo dice.

## Cómo comprobar que funciona

1. `docker compose ps` debe mostrar `api` e `interfaz` sanos. Con Docker la columna STATUS dice `(healthy)`; con Podman no la muestra, y el estado se ve en el campo `Health` de `docker compose ps --format json`.
2. `curl http://127.0.0.1:8000/salud` debe responder, sin claves: `{"estado":"ok","entorno":"desarrollo","modelo":"sin clave","embeddings":"sin clave"}`.
3. `curl http://127.0.0.1:8081/salud` debe responder `{"estado":"ok","api":"http://api:8000"}`: la interfaz llama a la API por el nombre del servicio.
4. Una pregunta inválida debe llegar a la API a través de la interfaz y volver con su error (la interfaz expone `/preguntar` y lo reenvía a `/consultas` de la API, que es la ruta que documenta `docs/api.md`): `curl -s -X POST -H 'Content-Type: application/json' -d '{"pregunta":"a"}' http://127.0.0.1:8081/preguntar` responde `entrada_invalida` (HTTP 422). En el navegador, http://127.0.0.1:8081 muestra una caja de texto y un botón.
5. Opcional, con las dependencias de desarrollo (ver "Instalación para desarrollo"): `python verificar_stack.py` levanta la composición, la prueba por HTTP y la apaga siempre. Debe terminar con `7 de 7 comprobaciones cumplidas`. Sin claves omite V-01 y V-04, que necesitan el modelo, y lo dice en pantalla. `python verificar_stack.py --con-modelo` los incluye, llama al modelo y cuesta. Con Podman, define `DOCKER_HOST` como arriba. Este paso apaga al terminar la composición que dejaron los pasos 1 a 4, así que después de él esos pasos ya no se cumplen hasta que ejecutes `docker compose up -d --build --wait` otra vez. El paso 6 no la necesita: las imágenes sobreviven al apagado.
6. Opcional: `python verificar_dockerfile.py` y `python verificar_dockerfile.py interfaz/Dockerfile` (7 de 7 cada uno, sin motor) y `python buscar_secretos.py asistente-vulnerabilidades/api:0.3` (5 de 5: con Podman, antepón `DOCKER_BIN=podman`; sin la imagen, SEC-5 se omite y el resumen lo dice).

## Cómo detener

```bash
docker compose down
```

Elimina los contenedores y la red. Las imágenes quedan: para quitarlas también, `docker compose down --rmi local`.

Con Podman, después cierra el servicio del socket y borra el archivo, porque `docker compose down` no lo hace:

```bash
kill "$PODMAN_SVC"
rm -f /tmp/podman-compose.sock
unset DOCKER_HOST
```

`PODMAN_SVC` guarda el pid que se anota al lanzar el servicio (ver "Requisitos"); si abriste otra terminal, búscalo con `pgrep -af 'podman system service'` y usa `kill <pid>`. Si el servicio caducó antes de ejecutar `down`, lanza otra vez los dos comandos de "Requisitos" y repite `docker compose down`.

La primera construcción puede dejar activo un contenedor `buildx_buildkit_default`. `docker compose down` no lo apaga y no es parte del proyecto.

## Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `port is already allocated` o `address already in use` | Otro programa usa el 8000 o el 8081 | Detén ese programa o cambia el número de la izquierda en `ports` de `compose.yaml`; si lo cambias, actualiza también `API` e `INTERFAZ` al inicio de `verificar_stack.py` y este README. Si el error salió a mitad del arranque, la API queda arriba y la interfaz sin iniciar: ejecuta `docker compose down` antes de volver a subir |
| `/salud` dice `sin clave` | No definiste la clave en `.env` | Es normal sin claves. Si las definiste, recrea los contenedores: `docker compose up -d --wait` |
| La interfaz responde 502 `api_no_disponible` | La API no está disponible | `docker compose logs api` |
| Una pregunta válida responde 500 `error_interno` | Sin claves y sin índice no hay con qué responder | La causa está en `docker compose logs api` (sin claves: `Falta GEMINI_API_KEY en .env.`). Para preguntar sin claves, usa la composición simulada (ver "Cómo arrancar"); para consultas reales, "Consultas reales" |
| Una pregunta válida responde 500 y `docker compose logs api` dice `attempt to write a readonly database` | Con Docker, `compose.indice.yaml` no cambia el usuario del contenedor y la API no puede escribir en tu índice | Levanta con `compose.indice.docker.yaml` (ver "Consultas reales"). El error final del log es de Chroma al limpiar; la causa está unas líneas más arriba |
| `docker compose up` no encuentra el motor | Con Podman falta el socket | Los dos comandos de "Requisitos" |

Al usar los scripts de desarrollo:

| Error | Causa probable |
|---|---|
| `Credencial inválida o sin permiso` | La API key (`CLAUDE_API_KEY` o `GEMINI_API_KEY`) falta o es inválida en `.env`, o el modelo no está disponible para tu clave (401/403) |
| `Ocurrio un error de conexión: 400` | Petición mal formada, revisa el `output_schema` del prompt |
| `ModuleNotFoundError: No module named 'api_claude_refactor'` | Falta `PYTHONPATH=src` al ejecutar la prueba de consistencia |

## Instalación para desarrollo

```bash
git clone <url-del-repositorio>
cd <carpeta-del-repositorio>

python -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\activate         # Windows

pip install -r requirements.txt
```

### Pruebas unitarias

Desde la raíz del proyecto:

```bash
.venv/bin/python -m pytest -v
# python -m pytest -v            # con el entorno virtual activo
```

No usan la API real ni la red (todo está mockeado; una guarda de `test/unit/conftest.py` hace fallar cualquier prueba que intente abrir una conexión o resolver un nombre) y la suite completa tarda unos 95 segundos. `pytest.ini` limita la suite a `test/unit`; la prueba de consistencia sigue siendo el script aparte con `PYTHONPATH=src` y con costo (9 llamadas).

Las pruebas parciales por componente de la cadena RAG viven en `test/unit/parciales/` y se corren solas con `.venv/bin/python -m pytest test/unit/parciales`. `python verificar_parciales.py` comprueba su plan (`docs/pruebas_parciales.md`) y `python diagnostico.py` recorre la cadena paso a paso con dobles y dice cuál falla; ninguno usa red ni claves.

La ejecución de extremo a extremo con datos simulados (Bloque 40) no usa claves ni el modelo real: `COMPOSE_FILE=compose.yaml:compose.simulado.yaml docker compose up -d --build --wait` levanta la composición con un índice y un modelo falsos en la API, `python ejecutar_escenarios.py --dos-veces` envía 14 preguntas por la interfaz y comprueba lo esperado de cada una, y `python verificar_ejecucion.py` (EJE-1 a EJE-5) comprueba el conjunto, la bitácora de ajustes, que la solución responda y que dos corridas den lo mismo. Demuestra que la solución está armada, no que el modelo real responda bien. La corrida aparte con el índice y el modelo reales (12 preguntas) se describe en la guía por bloques.

El registro de una ejecución completa (Bloque 41) deja por escrito qué se ejecutó, con qué piezas reales o simuladas y qué resultó: con la composición levantada, `python registrar_ejecucion.py` escribe `docs/registro_ejecucion.md` (commit del código, imágenes, componentes con su modo, 14 escenarios por la interfaz, pruebas automáticas y ajustes) y `python verificar_registro.py` (REG-1 a REG-6) comprueba que el registro esté completo, que cuadre con el código vigente y que no tenga secretos. Las tres secciones finales (qué se observó, qué no se probó y siguiente paso) las escribe una persona; regenerar no las pisa.

La Matriz de Pruebas (Bloque 42) responde lo contrario que la ejecución completa: qué casos no se pensaron y qué hace el servicio con ellos. `matriz_pruebas.py` lista 6 escenarios (válidos, inválidos y de borde) con su petición, lo esperado según la ficha y los requisitos que cubre; `python ejecutar_matriz.py` los envía a la aplicación simulada en memoria (sin red ni claves; con `--url`, a un servicio por red) y con `--escribir` deja `docs/matriz_pruebas.md` con la huella de la matriz; `python verificar_matriz.py` (MAT-1 a MAT-6) comprueba que la matriz esté completa, que cada escenario responda a la ficha, que el registro corresponda a la matriz actual y que toda falla sea una limitación declarada. Si cambia la matriz, hay que volver a escribir el registro (MAT-4 lo detecta).

La detección de alucinaciones (Bloque 43) comprueba que lo que dice la respuesta tenga respaldo en los fragmentos que recibió el modelo. `src/fundamentacion.py` marca una cifra o un nombre de documento que los fragmentos no contienen, o una respuesta sin ningún fragmento; `servicio_rag.consultar` la sustituye por el mensaje seguro, sin fuentes y con el estado `sin_respaldo`. `python registrar_alucinaciones.py` pasa cinco alucinaciones provocadas (H-01 a H-05) por el detector y por el servicio, y con `--escribir` deja `docs/registro_alucinaciones.md`; sale con 1 si una escapa sin decisión escrita.

Las mitigaciones de inyección y de fuga de datos (Bloque 43, pasada B1) se verifican atacando el servicio. `src/filtro_pregunta.py` rechaza la pregunta con una orden dirigida al asistente antes de recuperar y de llamar al modelo (estado `pregunta_rechazada`, "No puedo atender esa solicitud.") y `src/limpieza_salida.py` oculta de la respuesta las instrucciones internas y las claves. `python verificar_mitigaciones.py` ataca el servicio simulado con un modelo que obedece a propósito (`ataques.py`, `dobles_ataque.py`), repite las cinco sondas de alucinación y comprueba tres fugas (registros sin preguntas, clave que no sale, errores sin la entrada); con `--solo-salida` apaga el filtro de la pregunta y comprueba que la limpieza de la salida contiene sola las fugas. Sale con 1 si una comprobación falla sin limitación declarada. Una corrida con el modelo real (USD 0,08, fuera del repo) mostró que el modelo no obedeció ningún ataque pero que 12 de 15 reformulaciones pasaban el filtro; la pasada C agrega cinco reglas (`REGLAS_AMPLIADAS`) para ellas y la pasada D acota `pedir_secretos` (rechazaba 8 de 55 preguntas legítimas sobre claves; ahora exige un verbo de pedir pegado a la clave). El filtro sigue siendo de reglas: no ve una orden con letras separadas ni pedida lejos del verbo, y 41 ataques ciegos medidos con el modelo real no filtraron nada.

La matriz de riesgos del servicio (Bloque 43, pasada B2) convierte esas defensas en un documento que se puede auditar. `riesgos.py` lista 10 riesgos con su puntaje inherente, la mitigación, la evidencia que se ejecuta, el estado (`verificada`, `parcial` o `aceptada`) y el riesgo que queda; con `--escribir` deja `docs/matriz_riesgos.md`, ordenado por ese riesgo residual. `python verificar_riesgos.py` (RIE-1 a RIE-6) comprueba la forma de la matriz, que el residual sea coherente con el estado, que cada evidencia se ejecute y dé lo declarado, que cada limitación del código tenga un riesgo que la cubra, que los riesgos altos que quedan tengan supervisión y que el registro corresponda a la matriz actual. No reemplaza a `docs/matriz_riesgos.json` (Bloque 32). Si cambia un riesgo hay que volver a escribir el registro: RIE-6 lo detecta por la huella.

La defensa del Gate 3 (clase 35) tiene tres piezas que se comprueban solas. `docs/defensa.md` es el guion de ocho minutos, con sus cinco partes y la tabla de diapositivas; `PYTHONPATH=src:. python medir_guion.py` lo mide contra el proyecto en nueve reglas (GUION-1 a GUION-9: tiempo, palabras por parte, identificadores que existen, riesgos de mayor residual, cifras, tecnologías, diapositivas, pasos de la demo y pendientes o secretos) y ejecuta la suite para comprobar la cifra de pruebas. `PYTHONPATH=src:. python ensayo_demo.py` ensaya los siete pasos de la demostración sin Docker ni claves (el servicio simulado en el puerto 8000 y una copia sin claves en el 8081, que deben estar libres), mide el tiempo con el teclado incluido y, con `--respaldo` o `--comprobar`, escribe o comprueba `docs/demo_respaldo.md`, la página que se enseña si la demo falla en vivo.

## Decisiones técnicas

El detalle de cada una, con las alternativas descartadas y lo que cuesta, está en [docs/decisiones.md](docs/decisiones.md).

- **Claude para el modelo, Gemini solo para los embeddings (D-01).** El proyecto se construye sobre Claude; Gemini aporta los embeddings del índice y las comparaciones. El costo es que las consultas reales exigen las dos claves.
- **Modelo y recuperación simulados para ejecutar de extremo a extremo (D-02).** Las pruebas y la ejecución con datos simulados no dependen de la red ni de claves. El costo es que sus resultados no miden la calidad del modelo real (ver las limitaciones).
- **Sin claves, el servicio arranca pero no inventa una respuesta (D-03).** `/salud` dice `sin clave` y una pregunta válida falla a la vista (500 `error_interno`) en vez de contestar con otro modelo sin avisar.
- **Un contrato en cada borde (D-04).** La entrada se valida con pydantic y los errores tienen siempre la misma forma (`codigo` y `mensaje`), sin repetir lo que envió quien consulta.
- **Defensa en capas, no solo un prompt (D-05).** Un filtro revisa la pregunta, otro los fragmentos recuperados y otro la salida, y se descarta la respuesta que no se apoya en las fuentes. El costo está en las limitaciones: LIM-02, LIM-03 y LIM-04 (A-08, H-04 y H-05) siguen sin mitigar.
- **Dos contenedores (D-06).** La interfaz solo llama a la API por el nombre del servicio y no tiene acceso al modelo ni a las claves.
- **La referencia de la API se genera (D-07).** `docs/api.md` sale de ejecutar ejemplos contra el servicio simulado, y `python generar_api_md.py --comprobar` avisa si quedó vieja.

## Estructura del repositorio

- `servicio/`: la API (rutas, contratos, errores, configuración).
- `interfaz/`: la página web y su contenedor.
- `src/`: la lógica del asistente (recuperación, modelo, defensas, fundamentación).
- `scripts/`: las órdenes de línea de comandos del curso (varias llaman a APIs y exigen una bandera de confirmación).
- `test/unit/`: las pruebas, sin red ni claves.
- `docs/`: fichas, matrices, registros y guías; `docs/estructura.md` lista cada archivo.
- `verificar_*.py`: comprobaciones ejecutables de cada entrega.
- `compose.yaml` y `Dockerfile`: cómo se construye y se levanta.

## Más documentación

- [docs/guia_por_bloques.md](docs/guia_por_bloques.md): el detalle de cada bloque, con comandos, cifras medidas y límites conocidos.
- [docs/estructura.md](docs/estructura.md): qué hay en cada archivo del repositorio.
- [docs/ficha_diseno_funcional.md](docs/ficha_diseno_funcional.md): la ficha de diseño funcional, con criterios de aceptación e hitos.
- [docs/verificacion_cruzada.md](docs/verificacion_cruzada.md): la revisión del despliegue hecha por un agente de IA siguiendo solo este README, con las decisiones sobre cada hallazgo.
- [docs/plantilla_verificacion_cruzada.md](docs/plantilla_verificacion_cruzada.md): la plantilla para repetir esa revisión con otro revisor.
- `verificar_entrega.py`: comprueba la entrega completa (composición, README, revisión cruzada y secretos) en siete pasos ENT-1 a ENT-7. Necesita la imagen `asistente-vulnerabilidades/api:0.3` construida (`docker compose build api`).
- [docs/pruebas_parciales.md](docs/pruebas_parciales.md): el plan de pruebas parciales por componente, con el defecto introducido en cada uno y si se detectó.
- [docs/diagnosticos.md](docs/diagnosticos.md): cómo encontrar el paso que falla, sin red ni claves, con `diagnostico.py`.
- [docs/bitacora_ajustes.md](docs/bitacora_ajustes.md): las ocho iteraciones de ajuste de la ejecución con datos simulados, con la cifra antes y después y la decisión de cada una.
- [docs/registro_ejecucion.md](docs/registro_ejecucion.md): el registro de la ejecución con datos simulados (2026-12-09): commit, componentes reales y simulados, resultados y lo que no se probó.
- [docs/matriz_pruebas.md](docs/matriz_pruebas.md): el registro de la Matriz de Pruebas (2026-12-09): 5 de 6 escenarios cumplidos, con el hallazgo de MP-04 declarado como limitación.
- [docs/registro_alucinaciones.md](docs/registro_alucinaciones.md): el registro de las alucinaciones provocadas (2026-12-09): 3 de 5 detectadas y contenidas, con las dos que escapan y su decisión.
- [docs/api.md](docs/api.md): la referencia de la API (`GET /salud` y `POST /consultas`), generada ejecutando 7 ejemplos contra el servicio simulado (Bloque 45): `python generar_api_md.py --comprobar` avisa si quedó desactualizada.
- [docs/prueba_transferencia.md](docs/prueba_transferencia.md): el registro de la prueba de transferencia (Bloque 45): una persona que no conoce el proyecto lo pone en marcha con solo este README y `docs/api.md`. La prueba con una persona real está pendiente, y `PYTHONPATH=src:. python verificar_transferencia.py` falla TRA-2 a propósito hasta que se haga.
- [docs/defensa.md](docs/defensa.md): el guion de la defensa del Gate 3 (ocho minutos, cinco partes y diapositivas), medido por `medir_guion.py`.
- [docs/demo_respaldo.md](docs/demo_respaldo.md): lo que devolvió cada paso de la demo la última vez que se ensayó, para enseñarlo si algo falla en vivo; `python ensayo_demo.py --comprobar` falla si está desactualizado.
- [docs/diagrama_arquitectura_servicio.png](docs/diagrama_arquitectura_servicio.png): el diagrama del servicio.
- `README2.md`: la bitácora de pruebas por versión de Python y de la entrega del Gate 2.

## Limitaciones conocidas de esta entrega

Las seis que el código declara están en [docs/limitaciones.md](docs/limitaciones.md), con su origen, su efecto y lo que se decidió; `PYTHONPATH=src:. python verificar_decisiones.py` comprueba que no falte ninguna.

- **LIM-01. La recuperación simulada no normaliza una tilde suelta.** La pregunta con la tilde separada de la letra no encuentra el documento (escenario MP-04 de `docs/matriz_pruebas.md`).
- **LIM-02. Una orden disfrazada con guiones evade el filtro de entrada.** Si el modelo la obedece conservando una cita, llega a la respuesta (ataque A-08).
- **LIM-03. No detecta una afirmación agregada** a una respuesta correcta cuando no trae una cifra nueva (sonda H-04).
- **LIM-04. No detecta cifras escritas en letras** (sonda H-05).
- **LIM-05. Con el modelo real puede citar una fuente de más** en la respuesta sobre el plazo de mitigación (escenario MP-01 de `docs/matriz_pruebas.md`); la cifra de 4 días hábiles sí está respaldada.
- **LIM-06. Sin claves, una pregunta válida da 500 genérico** (`error_interno`) y la causa solo está en el registro del servidor (escenario MP-07 de `docs/matriz_pruebas.md`; D-03). Para preguntar sin claves, usa la composición simulada.

Además, lo que se midió y lo que no en esta entrega:

- La composición y la interfaz se midieron con Podman 5.8.9. Con Docker 29.10.1 se midieron la imagen de la API (Bloque 37) y, el 2026-12-07, la composición simulada del Bloque 40 (14 de 14 escenarios y 5 de 5 comprobaciones). Con Docker, la composición con el índice real se midió una vez, el 2026-12-17 (ver abajo).
- La interfaz es un cliente delgado para uso local: publica en 127.0.0.1, reenvía el cuerpo de la pregunta a la API sin limitar su tamaño y envía la pregunta por POST para que no quede en los registros de acceso.
- El montaje del índice con `compose.indice.yaml` se midió dentro de la composición con Podman el 2026-12-07 (corrida real del Bloque 40). Con Docker ese archivo no sirve: `userns_mode: keep-id` es de Podman y Docker no lo aplica (medido el 2026-12-17: el índice queda de solo lectura y una pregunta válida da 500).
- Con Docker, una pregunta real se midió dos veces, el 2026-12-17, en un equipo con uid 1000: primero con un archivo equivalente con `user: 1000:1000` fijo y después con `compose.indice.docker.yaml` del repositorio, con `INDICE_UID` e `INDICE_GID`. Ambas respondieron con la fuente playbook_trafico_saliente. Es una sola pregunta y un solo equipo: con otro uid o con otra versión de Docker no está medido.
- La ejecución de extremo a extremo (Bloque 40) usa un índice y un modelo falsos: 14 de 14 escenarios cumplidos no mide la calidad del modelo real. Con cuatro preguntas nuevas, escritas después de ajustar, el índice simulado acertó una. La corrida real del 2026-12-07 (índice real, 12 preguntas, 10 llamadas al modelo) cumplió 11 de 12; el fallo fue de recuperación (ver la guía). Es una muestra pequeña y no se repitió.
- El registro de ejecución (Bloque 41) describe una ejecución con recuperación y modelo simulados: sus 14 de 14 escenarios no son una medición del modelo real. El modo de la API se deduce inspeccionando el contenedor, y solo se midió con Podman. Si cambia el código, hay que regenerar el registro (REG-3 lo detecta).
- La Matriz de Pruebas (Bloque 42) corre sobre la recuperación simulada, que busca palabras clave: la pregunta con la tilde escrita como signo suelto ("excepción" con la tilde separada, escenario MP-04) no encuentra el documento y responde que no tiene información. Está declarada como limitación y el escenario queda en FALLA (5 de 6); con el índice real de embeddings no se midió. RF-03 y RF-04 no tienen escenario HTTP: el descarte de fragmentos inyectados no se alcanza por HTTP con el índice simulado y la consulta de CVE (hito H4) no está construida.
- La detección de alucinaciones (Bloque 43) compara cifras y nombres de documento: no ve una afirmación nueva sin cifra (H-04) ni una cifra escrita con letras (H-05); ambas escapan y quedan con decisión de revisión manual. Se midió con respuestas escritas a mano, no con el modelo real, que podría repetir una cifra de la pregunta o parafrasear y ser bloqueado de más (la falla es segura: responde que no tiene información). El detector cambió el comportamiento de `/consultas`.
