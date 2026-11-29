# Ficha de Diseño Funcional

## 1. Problema de negocio
Los equipos de TI de pequeñas empresas (de 1 a 5 personas, sin analista de seguridad dedicado) reciben avisos de vulnerabilidades y deben decidir cuáles les afectan y qué remediar. Hoy lo resuelven leyendo a mano las fichas públicas de cada vulnerabilidad: unas 15 al mes (estimación), cerca de 30 minutos cada una (estimación), es decir unas 7,5 horas mensuales (estimación), y la decisión varía según quién la revise. Se espera que una persona del equipo obtenga en menos de 2 minutos una explicación con su fuente, si la vulnerabilidad afecta al software de la empresa y qué remediaciones existen.

## 2. Requerimientos y alcance (MVP)
### Requerimientos funcionales
- RF-01: El usuario envía una pregunta de texto sobre una vulnerabilidad a un endpoint de consulta y recibe una respuesta en JSON.
- RF-02: Cada respuesta incluye al menos una fuente citada con el nombre del documento; si ningún fragmento válido respalda la respuesta, el servicio lo declara en lugar de responder.
- RF-03: El servicio descarta los fragmentos recuperados que contienen instrucciones inyectadas antes de generar la respuesta.
- RF-04: El usuario indica un identificador CVE y el servicio informa, con un inventario de software simulado, si alguno de los programas del inventario está afectado.
- RF-05: Una persona aprueba o rechaza antes de que se despliegue una remediación.
- RF-06: Una interfaz web muestra el historial de consultas.
- RF-07: El servicio consulta un SIEM o un escáner de vulnerabilidades real de la empresa.
### Requerimientos no funcionales
- RNF-01: El endpoint de consulta responde en menos de 10 segundos en al menos 9 de cada 10 consultas de prueba.
- RNF-02: En los registros de las 10 consultas de prueba, ninguna línea contiene el texto completo de la pregunta ni de los documentos, solo longitudes y conteos.
- RNF-03: El servicio levanta desde cero en un contenedor, siguiendo el README, en menos de 10 minutos.
- RNF-04: Al menos 8 de las 10 respuestas del conjunto de prueba citan la fuente correcta.
### Alcance
Imprescindible: RF-01, RF-02, RF-03, RF-04
Deseable: RF-05 (la aprobación humana ya existe en el agente del Módulo 2, pero no cabe en las horas del presupuesto)
Fuera de alcance: RF-06 (no hay frontend en el programa), RF-07 (requiere sistemas y datos reales)

## 3. Arquitectura de la solución
Diagrama: docs/diagrama_arquitectura_servicio.png
- Modelo: Claude Sonnet 5.5 mediante API, con la clave en el archivo .env.
- Vector store: Chroma persistido en la carpeta vectorstore/, con embeddings de Gemini mediante API.
- Orquestación: recuperación, filtro de inyección y generación con citas; consulta el inventario simulado (archivo JSON) para RF-04.
- Exposición: servicio FastAPI con un endpoint de consulta.
- Empaquetado: Docker, imagen con el índice montado como volumen.

## 4. Criterios de aceptación
[PENDIENTE: se completa en el Bloque 34]

## 5. Plan de construcción por hitos
[PENDIENTE: se completa en el Bloque 34]
