# Bitácora de ajustes

| Iteración | Qué falló | Palanca | Cambio | Antes | Después | Decisión |
|---|---|---|---|---|---|---|
| 1 | E-05: "excepción" con tilde no recupera nada (0 fragmentos) | configuración (palabras clave) | agregar "excepción" a las palabras del fragmento de excepciones | 8 de 12 | 9 de 12 | conservar |
| 2 | E-02: "se escala una vulnerabilidad crítica" respondía con el fragmento de parcheo | configuración (palabras clave) | quitar "critic" de las palabras del fragmento de parcheo (empataba con "escal") | 9 de 12 | 10 de 12 | conservar |
| 3 | E-03: "excepción de parcheo" respondía con el fragmento de parcheo (el servicio contaba "parche" y "parcheo" como dos coincidencias) | configuración (palabras clave) | retirar las palabras genéricas "parche" y "parcheo" del fragmento de parcheo (quedan "mitig" y "plazo") | 10 de 12 | 11 de 12 | conservar |
| 4 | E-07: la respuesta a una pregunta compuesta tenía una sola parte | modelo simulado | unir todos los fragmentos del contexto y citar cada uno | 11 de 12 | 11 de 12 (arregla E-07 y rompe E-01: cita también el aviso del fabricante) | descartar |
| 5 | E-01 (efecto de la iteración 4): "aviso" en la pregunta activaba el fragmento del fabricante | configuración (palabras clave) | retirar la palabra genérica "aviso" del fragmento del fabricante (no sube la cifra; prepara la iteración 6) | 11 de 12 | 11 de 12 | conservar |
| 6 | E-07: la respuesta a una pregunta compuesta tenía una sola parte (repite la iteración 4 tras la 5) | modelo simulado | unir todos los fragmentos del contexto y citar cada uno | 11 de 12 | 12 de 12 | conservar |
| 7 | E-14 (control): "a quién se avisa de una vulnerabilidad" no recupera nada | configuración (palabras clave) | agregar "avisa" al fragmento de escalamiento ("avis" capturaría "aviso" y rompería E-01) | 12 de 14 | 13 de 14 | conservar |
| 8 | E-13 (control): "en cuántos días hay que aplicar el parche" no recupera nada | configuración (palabras clave) | agregar "dias" al fragmento de parcheo ("parche" no sirve: es subcadena de "parcheo" y rompería E-03) | 13 de 14 | 14 de 14 | conservar |
