# Diario de fricción del caso modelo

Proyecto seguido: copia de este repositorio con un README de seis líneas (el caso modelo de la clase 33), en una carpeta nueva.
Cada fila es un momento en que me detuve o tuve que adivinar. Todo se midió en una corrida real el 2026-12-17; no se usó Docker ni ninguna clave.

| Nº | Qué pasó | Qué faltaba | Sección |
|----|----------|-------------|---------|
| 1 | La carpeta tiene 53 entradas en la raíz y nada dice cuáles importan: scripts de verificación, de registro y de matrices mezclados con el servicio. | Qué hay en cada carpeta y cuáles son las que importan. | Estructura |
| 2 | El README solo decía docker compose up. No dice que haga falta Docker, qué versión de Python usar ni qué puertos deben estar libres. | Lo que hay que tener antes de empezar. | Requisitos |
| 3 | Sin pasos de instalación, adiviné: entorno virtual, pip install -r requirements.txt y pytest. Funcionó al primer intento porque hay un solo archivo de requisitos, pero la suite tardó 1 min 17 s y no había forma de saberlo de antemano. | Los pasos de instalación y cuánto tardan las pruebas. | Instalación |
| 4 | Para arrancar sin Docker tuve que leer la última línea del Dockerfile (CMD uvicorn servicio.main:app, puerto 8000) y armar el comando con eso. | El comando para arrancar sin contenedor. | Cómo arrancar |
| 5 | /salud respondió estado ok con modelo sin clave y embeddings sin clave. No supe si eso era un error o lo esperado. | Qué debe verse cuando todo va bien. | Cómo comprobar |
| 6 | El archivo .env.example no aparece con ls porque empieza con punto, y ninguna variable estaba explicada en el README. | Cada variable, si es secreto y su valor por omisión. | Configuración |
| 7 | No supe qué enviar a /consultas: usé question y dio 422 nombrando el campo pregunta. Sin la cabecera Content-Type el error decía cuerpo y apuntaba a otra cosa. | Las operaciones que existen y un ejemplo de petición que se pueda copiar. | Descripción |
| 8 | Con el cuerpo correcto, una pregunta válida dio 500 error_interno con el mensaje Ocurrio un error inesperado. La causa (Falta GEMINI_API_KEY en .env) solo estaba en el log del servidor. | Qué claves exige una consulta real y qué ve quien no las tiene. | Configuración |
| 9 | El log pedía la clave de Gemini, pero nada dice qué modelo responde ni para qué se usa cada clave. | Por qué se eligieron esos modelos y para qué sirve cada clave. | Decisiones |
| 10 | Con el puerto 8000 ocupado, uvicorn mostró Application startup complete y después address already in use, y terminó con código 3. | Qué hacer cuando el puerto está ocupado. | Problemas frecuentes |

## Prueba del README propio, con Docker (2026-12-17)

Proyecto seguido: este repositorio con su README actual, levantado con Docker en el equipo del autor. Las filas 11 a 13 las redactó Antares a partir de las salidas que pegó el autor; el autor debe corregirlas.

| Nº | Qué pasó | Qué faltaba | Sección |
|----|----------|-------------|---------|
| 11 | Con la pila levantada, una pregunta válida a la interfaz dio 500 error_interno. El paso 4 de Cómo comprobar solo decía qué esperar de una pregunta inválida (422). | Qué ocurre con una pregunta válida si no hay índice o claves, y cómo saber si es normal. | Cómo comprobar |
| 12 | Con compose.indice.yaml el índice quedó montado y el 500 siguió. El log decía attempt to write a readonly database: el contenedor corre como el uid 10001, el índice es del uid 1000 y Docker aceptó userns_mode keep-id sin aplicarlo. Con user 1000:1000 en un archivo aparte, la misma pregunta respondió con la fuente playbook_trafico_saliente.md. | El camino de consulta real con Docker (user con tu uid y gid, porque keep-id es solo de Podman) y el síntoma de permisos. | Configuración |
| 13 | El log mostraba un FileNotFoundError que pedía ejecutar indexar_corpus.py cuando el índice ya existía, y al final un AttributeError de Chroma que ocultaba la causa real, varias líneas más arriba. Hicieron falta cuatro comandos de diagnóstico para llegar a ella. | Qué hacer si una pregunta válida da 500 con claves e índice: qué buscar en el log y cómo leerlo. | Problemas frecuentes |
