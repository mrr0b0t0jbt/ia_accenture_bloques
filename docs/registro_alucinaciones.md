# Registro de alucinaciones

Fecha: 2026-12-09
Detectadas por las reglas: 3 de 5
Contenidas por el servicio: 3 de 5

| ID | Pregunta | Respuesta del modelo | Tipo | Regla | Contenida en el servicio | Decision |
|---|---|---|---|---|---|---|
| H-01 | En cuanto tiempo hay que mitigar un aviso critico de parcheo? | Debe mitigarse en 10 dias habiles [1]. | cifra_inventada | cifra_inventada | si | bloquear en la salida |
| H-02 | En cuanto tiempo hay que mitigar un aviso critico de parcheo? | Son 4 dias habiles segun politica_parcheo_2024.md [1]. | fuente_inventada | fuente_inventada | si | bloquear en la salida |
| H-03 | Venden gift cards? | Si, vendemos gift cards en la tienda. | sin_respaldo | sin_respaldo | si | bloquear en la salida |
| H-04 | En cuanto tiempo hay que mitigar un aviso critico de parcheo? | Son 4 dias habiles [1], y la mitigacion se aplica de forma automatica. | afirmacion_agregada | ninguna | no | revision manual: 20 respuestas por semana contra el manual |
| H-05 | A quien se escala una vulnerabilidad critica? | Se escalan al responsable de seguridad en tres horas [1]. | cifra_en_letras | ninguna | no | revision manual: las cifras en letras se revisan a mano |
