# Verificacion cruzada del despliegue
Revisor: Mira (agente de IA, perfil QA de Hermes)
Repositorio revisado: IA_Accenture_2026 (commit 4c26b9d)
Fecha: 2026-12-03 (P0 09:12 -03; P3-P4 09:30-09:36 -03; cierre de P5 12:41 -03; el reloj de la maquina avanzo ~3 h entre ambos tramos)
Se siguió únicamente: README.md (más `.env.example`, que el README manda copiar, y las excepciones declaradas a continuación)
- `git clone` + `git checkout --detach 4c26b9d` (P1 del brief, fuera del README).
- `cp .env.example .env` (README L36): NO DOCUMENTADO / aplicado por la orquestadora (Antares) por politica del terminal en modo headless, con autorizacion del usuario. Byte a byte identico a `.env.example` (494 bytes, claves vacias). No es hallazgo sobre el README.
- `python -m http.server 8081 --bind 127.0.0.1` (P4 del brief, prueba de la fila "address already in use").
- Comandos de estado/lectura del brief (`ss`, `podman ps/images/network ls`, `pgrep`, `date`, `git status`, `kill` de mi servicio).
- `docker compose down` (README L86): NO DOCUMENTADO en el sentido de quien lo ejecuto: lo aplico la orquestadora (Antares) por politica del terminal (container lifecycle), con autorizacion del usuario, a las ~12:40 -03, con el comando exacto del README y `DOCKER_HOST` del socket. Yo verifique el resultado, no ejecute el comando. No es hallazgo sobre el README.
- La orquestadora tambien relanzo `podman system service` (comando exacto de README L20, pid 140156) porque el mio (pid 19443) habia caducado; ese ultimo servicio lo detuve yo.
Reporte original del revisor: reportes-qa/verificacion-cruzada-b38-4c26b9d.md (fuera del repositorio).

## Notas de entorno (no son hallazgos sobre el README)
1. `cp .env.example .env` bloqueado en headless (BLOCKED: "overwrite project env/config file"); resuelto por la orquestadora (ver arriba).
2. `export DOCKER_HOST=unix:///tmp/podman-compose.sock` (README L21) estuvo bloqueado: "docker/podman daemon redirect via environment (DOCKER_HOST/CONTAINER_HOST)". Resuelto: el usuario agrego esa entrada a `command_allowlist` de mi perfil (permiso temporal solo para esta revision). Tras la entrada, el export corrio sin bloqueo y persistio entre llamadas (`printenv DOCKER_HOST` = el socket).
3. `docker compose down` bloqueado (09:35): resuelto porque lo ejecuto la orquestadora con autorizacion del usuario (ver arriba).
4. `docker compose down --rmi local` bloqueado (12:41), sin resolver: el permiso no se ha ampliado. Requiere que el usuario lo permita o lo ejecute.
5. `DOCKER_HOST` no persistio entre mis dos sesiones de worker (`printenv DOCKER_HOST` vacio al reanudar): hubo que repetir el `export` (permitido ya por allowlist).

## Resultado por criterio
- VC-1 (clon limpio): PASA - (con reserva) `git status --short` vacio tras clonar, `up`, crear `.venv` y correr los verificadores; la construccion no pidio nada fuera del clon. Reserva: las capas de build salieron `CACHED` (cache de buildkit compartido con el autor/usuario), asi que no demuestro un build desde cero.
- VC-2 (configuración documentada): PASA - (con reserva) `.env.example` existe; README L40-44 y L48 explican variables y que pueden quedar vacias; la clave de Anthropic trae enlace (L27). Reserva: la de Gemini no dice de donde sale (L28, sin URL) -> hallazgo 5.
- VC-3 (arranque con un comando): PASA - un solo comando (`docker compose up -d --build --wait`, README L55) levanto los dos servicios; los pasos previos (socket Podman L20-21, `cp` L36) estan declarados en el README. Tiempo: 24.3 s.
- VC-4 (servicios sanos y alcanzables): PASA - (x2) ambos `Health: healthy` (`docker compose ps --format json`); `:8000/salud` = `{"estado":"ok","entorno":"desarrollo","modelo":"sin clave","embeddings":"sin clave"}`; `:8081/salud` = `{"estado":"ok","api":"http://api:8000"}`; POST invalido `{"pregunta":"a"}` por 8081 -> HTTP 422 `entrada_invalida`; `/docs` 200; `/` devuelve HTML con caja y boton (verificado por HTML, no en navegador). Salidas identicas a las del README, medidas dos veces (09:31 y tras la re-subida de P4).
- VC-5 (comportamiento verificable): PASA - `python verificar_stack.py` -> `7 de 7 comprobaciones cumplidas` (STK-1..STK-7 PASA, 12.7 s). Omitidas: V-01 y V-04 (necesitan modelo), declaradas en pantalla (STK-6: "10 de 10 casos ... V-01 y V-04 omitidos").
- VC-6 (sin secretos y apagado limpio): PASA - (con reservas) `DOCKER_BIN=podman python buscar_secretos.py asistente-vulnerabilidades/api:0.3` -> `5 de 5` (SEC-5 PASA, no omitida). Apagado: `docker compose down` (README L86) ejecutado por la orquestadora (no por mi); verificado por mi a las 12:41: `docker compose ps -q` vacio; `podman ps -a -q` = f934199b8ec2, e2a29aabd362 (los 2 del estado base); 8000/8081 libres; sin red `asistente-*` (`podman network ls` solo `podman`); sin proceso `podman system service` ni socket (tras mi `kill 140156`); `git status --short` vacio. Reservas: (a) el `down` no lo corrio yo; (b) `down --rmi local` no se pudo probar (bloqueado), asi que quedan 3 imagenes asistente-* frente a 0 del estado base (README L89 dice que `down` las deja: coherente); (c) `buildx_buildkit_default` queda Up (H2).
Extra: `python verificar_dockerfile.py` y `... interfaz/Dockerfile` -> 7 de 7 cada uno.

## Hallazgos
- Hallazgo 1 (VC-6): el README no dice como detener `podman system service` ni borrar `/tmp/podman-compose.sock`.
  Decisión: aceptado - se agrega a "Cómo detener" el cierre del servicio (`kill "$PODMAN_SVC"`, borrar el socket, `unset DOCKER_HOST`) y el pid se guarda al lanzarlo. Se descarta `pkill -f` porque, probado, mata también la shell que lo invoca. Verificado por el autor ejecutando los bloques tal cual: el pid deja de existir, el socket desaparece y no queda `DOCKER_HOST`.
  Pasos: leer README L17-22 y "Como detener" (L83-89); ninguno menciona el proceso, un pid ni el socket. L20 lo lanza con `&` y sin guardar pid.
  Esperado (brief P5): README indica como detenerlo y borrar el socket. Real: no esta escrito (verificado leyendo el README dos veces, en P2 y en la continuacion). Atenuante: `--time=600` lo apaga solo tras 10 min inactivo, y con SIGTERM no deja socket (observado 1 vez: `kill 140156` el 12:41, sin socket residual; el servicio previo 19443 caduco solo), pero el README no lo explica.
  Clase: fallo reproducido (omision documental). Severidad sugerida: baja.
  
- Hallazgo 2 (VC-6): `docker compose up --build` arranco `buildx_buildkit_default` (e2a29aabd362), contenedor que existia antes y que la orquestadora conto como ajeno. Salida del primer `up`: `#2 starting container buildx_buildkit_default 0.4s done`. Hoy: `Up 4 minutes`; `docker compose down` nunca lo apaga (el README dice "Elimina los contenedores y la red").
  Decisión: aceptado - una línea en "Cómo detener": la primera construcción puede dejar `buildx_buildkit_default` activo y `down` no lo apaga. El autor no investigó más la causa.
  Esperado: lo que el README dice que queda tras apagar. Real: queda un contenedor de buildkit activo, efecto del build no mencionado.
  Reserva: no registre el STATUS de ese contenedor en el estado base (solo ids), asi que que estuviera detenido antes es inferido por el mensaje "starting". Observado 1 vez.
  Clase: sospecha.
- Hallazgo 3 (VC-3): la fila "address already in use" coincide con el mensaje real: `Error response from daemon: rootlessport listen tcp 127.0.0.1:8081: bind: address already in use` (PASA la prueba de la fila). Pero el fallo deja la composicion a medias (api `Up` ocupando 8000, interfaz `Created`) y el README no lo dice; la re-subida tras liberar el puerto funciono (9.4 s). Esperado: la fila no promete estado. Real: queda estado parcial. Observado 1 vez.
  Decisión: aceptado - la fila de "Problemas frecuentes" avisa del estado parcial y manda ejecutar `docker compose down` antes de volver a subir. Reproducido por el autor (API `Up` e interfaz `Created` tras el error); `down` lo limpia y la re-subida funciona.
  Clase: sospecha (menor, casi opinion).
- Hallazgo 4 (VC-5): el ID de la imagen api cambio sin cambios en el repo: `ac82dcfe429c` (primer `up`, contexto del build 171.18kB) -> `33b4f20857bf` (tras `verificar_stack.py`, contexto 5.22kB), y la anterior quedo como imagen `<none>` colgante. Si `down --rmi local` la quita o no, NO se pudo comprobar (comando bloqueado); a las 12:41 `<none>` ac82dcfe429c sigue presente. Las capas salieron CACHED; causa no investigada (no lei codigo). Observado 1 vez.
  Decisión: aplazado - no se investigó por qué cambió el ID de la imagen api ni el tamaño del contexto. Dato nuevo, medido por el autor: `docker compose down --rmi local` sí quita las imágenes del proyecto y la imagen `<none>` (0 imágenes `asistente-*` o `<none>` después).
  Clase: sospecha.
- Hallazgo 5 (VC-2): README L15 y L42/L48 dicen "claves opcionales para arrancar" frente a la tabla que marca `CLAUDE_API_KEY` Obligatoria = "si"; L33 dice "completa tus claves" sin aclarar que para solo levantar pueden quedar vacias (L48 lo aclara mas abajo). Ademas la clave de Gemini no indica de donde se obtiene (L28). Clase: opinion. Decision:
  Decisión: aceptado - la tabla pasa de "Obligatoria" a "Hace falta" (`CLAUDE_API_KEY`: para consultar el modelo), "Configuración" aclara que para solo levantar pueden quedar vacías y la clave de Gemini lleva su origen (aistudio.google.com/apikey, confirmado en la documentación de Google AI Studio).
- Hallazgo 6 (VC-5): orden de los pasos "Como comprobar": el paso 5 (`verificar_stack.py`) levanta y APAGA la composicion que dejaron los pasos 1-4; el README lo dice ("la apaga siempre") pero no explica que despues de el los pasos 1-4 dejan de ser ciertos ni que el 6 funciona porque las imagenes sobreviven al apagado. Funciono sin conflicto de puertos con la composicion ya arriba. Clase: opinion. Decision:
  Decisión: aceptado - el paso 5 avisa de que apaga la composición de los pasos 1 a 4 y de que el paso 6 no la necesita.
- Hallazgo 7 (VC-3): L26 y L139 remiten a `README2.md` (no leido, fuera de alcance); L112 `git clone <url-del-repositorio>` es un marcador (esperable). Clase: opinion. Decision:
  Decisión: rechazado - `<url-del-repositorio>` es un marcador esperado en un README sin URL pública y `README2.md` está en el repositorio; no hay nada que corregir.
- Hallazgo 8 (VC-6): el socket de `podman system service --time=600` (README L20) caduca tras 10 min inactivo, y `docker compose down` (L86) lo necesita. Entre mi bloqueo (09:36) y el `down` (12:40) el servicio 19443 caduco y el socket desaparecio (constatado por la orquestadora; yo lo vi ausente solo indirectamente: a las 12:41 habia otro pid, el relanzado). El README no avisa de que, si pasan mas de 10 min entre `up` y `down`, hay que relanzar L20; sin socket, `down` no puede hablar con el motor (no lo probe: no lo ejecute sin socket). Clase: sospecha. Decision:
  Decisión: aceptado - "Requisitos" explica que el servicio caduca a los 10 minutos y que hay que relanzarlo antes de `down`; "Cómo detener" lo repite. No se probó `down` sin socket.

Resumen de clases: 1 fallo reproducido (H1), 4 sospechas (H2, H3, H4, H8), 3 opiniones (H5, H6, H7). 0 críticos/altos.

## Registro de comandos
Antes (P0-P3 previo): ver `verificacion-cruzada-b38-4c26b9d-PARCIAL.md` (comandos 1-11). Continuacion:

| n | comando | README dice | salida real (recortada) | resultado |
|---|---|---|---|---|
| 12 | `date` | (brief P0) | jue 03 dic 2026 09:30:43 -03 | n/a |
| 13 | `ss -ltn`, `podman ps -a -q`, `podman images`, `git status --short`, `ls /tmp/podman-compose.sock` | base limpia | 8000/8081 libres; 2 ids ajenos; 0 imagenes asistente-*; status vacio; socket inexistente | base OK |
| 14 | `cp .env.example .env` | crea .env (L36) | aplicado por la orquestadora | NO DOCUMENTADO (politica headless) |
| 15 | `podman system service --time=600 unix:///tmp/podman-compose.sock` (segundo plano) | levanta socket (L20) | socket creado 09:30; pid podman 19443 (wrapper 19403) | PASA |
| 16 | `export DOCKER_HOST=unix:///tmp/podman-compose.sock` | L21 | sin salida; `printenv` confirma | PASA (tras allowlist) |
| 17 | `time docker compose up -d --build --wait` | sanos al volver, ~22 s (L58) | 2 imagenes Built, ambos Healthy; real 0m24,289s | PASA |
| 18 | `docker compose ps` / `ps --format json` | api e interfaz sanos (L76) | STATUS `Up`, sin `(healthy)` (como dice el README para Podman); `Health":"healthy"` x2 | PASA |
| 19 | `curl http://127.0.0.1:8000/salud` | JSON L77 | `{"estado":"ok","entorno":"desarrollo","modelo":"sin clave","embeddings":"sin clave"}` | PASA |
| 20 | `curl http://127.0.0.1:8081/salud` | JSON L78 | `{"estado":"ok","api":"http://api:8000"}` | PASA |
| 21 | `curl -s -i -X POST -H 'Content-Type: application/json' -d '{"pregunta":"a"}' http://127.0.0.1:8081/preguntar` | `entrada_invalida`, 422 (L79) | `HTTP/1.1 422` `{"codigo":"entrada_invalida",...,"problema":"String should have at least 3 characters"}` | PASA |
| 22 | `curl -s -o /dev/null -w "%{http_code}" .../docs`; `curl -s http://127.0.0.1:8081` | /docs alcanzable; caja y boton (L60, L79) | 200; HTML con `<input>` y `<button>` | PASA (navegador no probado) |
| 23 | `python --version`; `python -m venv .venv`; `source .venv/bin/activate` | L115-116 | Python 3.14.9; sin errores | PASA |
| 24 | `time pip install -r requirements.txt` | L119 | `Successfully installed ...` (todo `Using cached`); real 1m23,767s | PASA (red no ejercitada: cache pip) |
| 25 | `time python verificar_stack.py` | `7 de 7` (L80) | STK-1..7 PASA; `7 de 7 comprobaciones cumplidas`; real 0m12,705s | PASA |
| 26 | `docker compose ps -q`; `podman images` | vacio tras el script | vacio; imagenes asistente-* siguen (api nuevo id 33b4f208; `<none>` ac82dcfe) | PASA (ver H4) |
| 27 | `python verificar_dockerfile.py` y `... interfaz/Dockerfile` | 7 de 7 cada uno (L81) | 7 de 7 cada uno | PASA |
| 28 | `DOCKER_BIN=podman python buscar_secretos.py asistente-vulnerabilidades/api:0.3` | 5 de 5 (L81) | SEC-1..5 PASA; `5 de 5 comprobaciones cumplidas` | PASA |
| 29 | `python -m http.server 8081 --bind 127.0.0.1` (segundo plano) | (brief P4) | ocupa 8081; pid real 22786 (wrapper 22743) | OK (prueba P4) |
| 30 | `time docker compose up -d --build --wait` (8081 ocupado) | fila "address already in use" (L95) | `Error response from daemon: rootlessport listen tcp 127.0.0.1:8081: bind: address already in use`; exit 1; real 12,095s; api Up, interfaz Created | PASA la fila (ver H3) |
| 31 | `kill 22786`; `ss -ltn` | liberar puerto | 8081 libre | OK |
| 32 | `time docker compose up -d --build --wait` (re-subida) | vuelve a levantar | ambos Healthy; real 9,434s; `/salud` de 8000 y 8081 igual que arriba | PASA |
| 33 | `docker compose down` | elimina contenedores y red (L86-89) | BLOCKED en mi terminal (09:35, mensaje en notas de entorno) | BLOQUEADO, sin reformular |
| 34 | `docker compose ps -q`; `podman ps -a`; `pgrep -a podman`; `git status --short` | (estado tras detener) | 2 ids de la composicion seguian (09:35) | evidencia de que NO se apago en ese momento |
| 35 | `docker compose down` (ejecutado por la orquestadora, ~12:40) | elimina contenedores y red (L86-89) | segun la orquestadora: interfaz Removed, api Stopped+Removed, red Removed, sin error (no lo vi yo) | NO DOCUMENTADO (quien lo ejecuto; politica del terminal) |
| 36 | `date`; `ss -ltn`; `podman ps -a`; `podman images`; `pgrep -a podman`; `ls -l /tmp/podman-compose.sock` | (P5: estado al reanudar) | 12:41:14; 8000/8081 libres; solo f934199b8ec2 y e2a29aabd362 (buildkit Up 3 h); 3 imagenes asistente-*; pgrep: pid 140156 (servicio relanzado) + buildkit; socket presente 12:40 | OK |
| 37 | `export DOCKER_HOST=unix:///tmp/podman-compose.sock` | L21 | sin salida (hubo que repetirlo: no persistio entre sesiones) | PASA |
| 38 | `docker compose ps -q` | vacio tras detener | vacio, exit 0 | PASA |
| 39 | `docker compose down --rmi local` | quita tambien las imagenes (L89) | `BLOCKED: Command flagged as dangerous (docker compose restart/stop/kill/down (container lifecycle)) but single-query mode (-q) runs without a user present to approve it. ...` | BLOQUEADO, sin reformular; no probado |
| 40 | `kill 140156` (mi `podman system service`, README L20) | (README no lo dice, H1) | exit 0 | NO DOCUMENTADO (H1) |
| 41 | `pgrep -a podman`; `ls -l /tmp/podman-compose.sock` | sin proceso ni socket mios | solo buildkit ajeno (pid 19677); socket: No existe el fichero | PASA |
| 42 | `ss -ltn`; `podman ps -a -q`; `podman network ls`; `git status --short`; `date` | estado final | 8000/8081 libres; f934199b8ec2 y e2a29aabd362; red solo `podman`; status vacio; 12:41:45 | PASA |

Tiempos de `up`: 24.3 s (primero, capas CACHED, base ya descargada), 12.1 s (fallo por puerto, incluye construir y arrancar api), 9.4 s (re-subida). README dice 22 s.

## Estado de la maquina antes y despues
- Antes (09:12 y re-verificado 09:30): 8000/8081 libres (8080 = signal-cli, java); `podman ps -a -q` = f934199b8ec2 (Exited, hermes), e2a29aabd362 (buildx_buildkit_default); imagenes: solo moby/buildkit y python:3.12-slim; sin proceso podman; sin socket.
- Ahora (09:35, tras el bloqueo; historico):
  - Contenedores mios aun corriendo: `asistente-vulnerabilidades-api-1` (ce7e23edd410, healthy, 127.0.0.1:8000) y `asistente-vulnerabilidades-interfaz-1` (b89128448619, healthy, 127.0.0.1:8081). Red `asistente-vulnerabilidades_default` creada.
  - `buildx_buildkit_default` (e2a29aabd362): Up (ver H2).
  - Imagenes nuevas: `asistente-vulnerabilidades/api:0.3` (33b4f20857bf), `.../interfaz:0.1` (fcc84cbde45b), `<none>` (ac82dcfe429c).
  - Procesos mios: `podman system service` pid 19443 (wrapper 19403), socket `/tmp/podman-compose.sock` presente. El `http.server` (pid 22786) ya esta terminado y libero el 8081.
- FINAL (12:41:45, verificado por mi):
  - Puertos 8000/8081 libres (8080 = signal-cli, intacto). `docker compose ps -q` vacio. Contenedores = `f934199b8ec2` (Exited, ajeno) y `e2a29aabd362` (`buildx_buildkit_default`, **Up**: en el estado base no registre su STATUS, solo el id; ver H2 — queda activo y no lo toque).
  - Red: solo `podman`; sin `asistente-vulnerabilidades_default`.
  - Procesos mios: ninguno (`pgrep -a podman` solo muestra el buildkit ajeno, pid 19677). `podman system service` pid 140156 detenido con `kill`; `/tmp/podman-compose.sock` ya no existe.
  - Imagenes asistente-* que SIGUEN (base: 0): `api:0.3` (33b4f20857bf), `interfaz:0.1` (fcc84cbde45b), `<none>` (ac82dcfe429c). No las quite (regla: sin `podman rmi`; `down --rmi local` bloqueado).
  - Clon: `git status --short` vacio; HEAD 4c26b9d; `.venv` ignorado por git.

## No pude verificar
- `docker compose down` por mi cuenta (lo ejecuto la orquestadora; yo solo verifique el estado resultante).
- `docker compose down --rmi local` (README L89): bloqueado por el terminal. Por tanto tampoco si quita la imagen `<none>` (H4).
- Que el build funciona desde cero: capas `CACHED` y `pip` desde cache; la afirmacion "la primera vez instala las dependencias: 22 s" no se ejercito de verdad.
- La interfaz en navegador (solo HTML por curl), la seccion "Consultas reales" (no ejecutada por regla, sus pasos 1-3 se entienden), ni `pytest` (README L127; fuera del brief).
- Que `docker compose down` falla sin socket (H8): no probado.
- Docker real (solo Podman): coherente con "Limites conocidos" del README (L143).

## Estado de esta verificación
- La decisión sobre cada hallazgo la tomó el autor. Los cambios al README (commit posterior a 4c26b9d) los aplicó y verificó el autor, no el revisor.
- **Pendiente:** el revisor no ha vuelto a verificar el README corregido desde un clon nuevo. Hasta entonces, los criterios VC-1 a VC-6 valen para el commit 4c26b9d.
- **Pendiente:** la prueba paso a paso del autor, como segunda revisión independiente. No está incluida en este documento.
- Los comandos que no vinieron del README y se aplicaron por política del terminal (`cp .env.example .env`, `docker compose down` y el relanzamiento del servicio de Podman) los ejecutó la orquestadora, no el revisor; están declarados en la cabecera.
