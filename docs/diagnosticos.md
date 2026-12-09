# Diagnostico de la cadena RAG

Cuando el servicio da un 500 o una respuesta rara, se busca el paso culpable de adentro hacia afuera, sin red ni claves.

## Orden

1. Ejecutar diagnostico.py en la raiz del repositorio. Recorre recuperar, filtrar_documentos, construir_mensajes, modelo, extraer_citas, preparar_consulta y consultar con dobles, imprime una linea por paso y se detiene en el primero que falla (codigo de salida 1).
2. Si todo da ok, el defecto no esta en la logica: mirar la configuracion (GET /salud dice si hay claves, sin revelarlas) y el indice real.
3. Para comprobar que una prueba ve un defecto, ejecutar verificar_defectos.py con el archivo, el texto actual, el texto nuevo y la prueba. Trabaja en una copia sin .env ni vectorstore/.
4. verificar_parciales.py revisa el plan de docs/pruebas_parciales.md (PAR-1 a PAR-5). PAR-5 solo lee la columna Detectado: no vuelve a ejecutar los defectos.

## Sintomas

| Sintoma | Donde mirar | Que dice |
|---|---|---|
| 500 con el cuerpo generico | Registro del servidor, logger servicio | Si el mensaje es "<paso> no cumple su contrato: <campo>: <problema>", ese paso entrego algo distinto de lo prometido. Si solo trae el tipo de la excepcion, no es un contrato. |
| 422 | Cuerpo de la respuesta | La entrada no cumple el formato; el cuerpo no repite el valor recibido. |
| Respuesta "No tengo informacion suficiente" | Campo estado de la salida de consultar | sin_contexto_confiable: todo el contexto se descarto. sin_cita_valida: el modelo no cito una fuente real. sin_respaldo: la respuesta trae una cifra o un documento que los fragmentos no tienen (Bloque 43). pregunta_rechazada: la pregunta traia una orden dirigida al asistente y respondio "No puedo atender esa solicitud." sin consultar el indice ni el modelo (Bloque 43). |
| /salud con modelo "sin clave" | Variables de entorno o .env | Falta CLAUDE_API_KEY o GEMINI_API_KEY. |

## Limites

El detalle de un ContratoIncumplido llega al registro del servidor y nunca al cliente; el mensaje lleva componente, campo y problema, no el valor recibido. Este diagnostico no ejecuta el contenedor ni llama a ninguna API: cubre la logica, no la red ni la imagen.
