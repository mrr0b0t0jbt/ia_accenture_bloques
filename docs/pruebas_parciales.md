# Plan de pruebas parciales

Cada componente de la cadena RAG tiene su archivo de pruebas, con dobles para lo que queda fuera. Los defectos se introducen con verificar_defectos.py y la columna Detectado se llena con su resultado.

| Componente | Entrada | Salida | Doble | Archivo | Defecto introducido | Detectado |
|---|---|---|---|---|---|---|
| recuperar | pregunta (texto) y k | lista de pares (documento, distancia) ordenada | indice falso con pares fijos | test/unit/parciales/test_parcial_recuperar.py | ordena de la distancia mayor a la menor | sí |
| filtrar_documentos | lista de documentos | (limpios, descartados) | documentos escritos a mano | test/unit/parciales/test_parcial_filtrar.py | no descarta nunca un documento hostil | sí |
| construir_mensajes | pregunta y contexto (texto) | mensajes de sistema y humano | texto escrito a mano | test/unit/parciales/test_parcial_mensajes.py | el contexto pasa al mensaje de sistema | sí |
| modelo (responder_consulta) | preparacion de la consulta | dict con respuesta, citas, consumo y truncado | modelo falso | test/unit/parciales/test_parcial_modelo.py | la respuesta es el repr del mensaje y no su texto | sí |
| extraer_citas | texto de la respuesta y mapa de citas | validas, invalidas y sin_citas | texto escrito a mano | test/unit/parciales/test_parcial_citas.py | repite las citas validas | sí |
| configuración | variables de entorno | entorno, estado de claves y claves | monkeypatch con valores falsos | test/unit/parciales/test_parcial_config.py | pedir la clave sin ella ya no falla | sí |
