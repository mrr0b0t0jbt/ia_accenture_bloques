"""Registro de la prueba de transferencia con una persona real (Bloque 45, parte B).

Una persona que no conoce el proyecto lo pone en marcha usando solo el README y docs/api.md, mientras quien lo hizo la
observa sin ayudarla. Aqui se anota lo que paso, no lo que se quiso decir.

ESTADO: PENDIENTE. Todavia no la hizo ninguna persona. PASADAS y OBSERVACIONES estan vacias a proposito: no se inventan
observaciones. Mientras no haya una pasada real, verificar_transferencia.py falla TRA-2 (la meta no se puede cumplir sin
ninguna pasada) y esa falla es la forma declarada de decir que la prueba falta.

Para registrarla, despues de la sesion:
1. LECTOR: quien fue la persona (con su acuerdo) y su sistema operativo.
2. PASADAS: una entrada por intento, con los minutos hasta la primera respuesta, las preguntas que hizo al autor y si
   llego a la respuesta.
3. OBSERVACIONES: una por cada vez que la persona se detuvo, con este formato (las de causa "producto" llevan "ref" y
   las demas llevan "verificacion"):
       {"id": "T-01", "pasada": 1, "momento": "usar la API", "que_paso": "...", "pregunto": False,
        "causa": "documentacion", "arreglo": "...", "verificacion": ("docs/api.md", "frase que debe aparecer"),
        "estado": "resuelta"}
       {"id": "T-02", "pasada": 1, "momento": "hacer preguntas", "que_paso": "...", "pregunto": False,
        "causa": "producto", "arreglo": "...", "ref": "LIM-05", "estado": "declarada"}
4. python registrar_transferencia.py --escribir  y  PYTHONPATH=src:. python verificar_transferencia.py
Las observaciones de causa "producto" tambien deben tener su fila en docs/limitaciones.md, con el origen
transferencia:T-nn (lo comprueba verificar_decisiones.py, regla DEC-7).
"""

LECTOR = ""
META = {"minutos": 30, "preguntas": 0}
CAUSAS = ("documentacion", "entorno", "expectativa", "producto")
ESTADOS = ("resuelta", "declarada")

# Las cinco tareas de la sesion, en orden. Se cronometra desde que la persona clona el repositorio.
TAREAS = [
    {"numero": 1, "tarea": "Poner el servicio en marcha",
     "termina": "/salud responde 200 con el estado ok."},
    {"numero": 2, "tarea": "Consultar el plazo para mitigar un aviso critico",
     "termina": "La respuesta trae politica_parcheo.md en las fuentes."},
    {"numero": 3, "tarea": "Hacer una pregunta que los avisos no cubren",
     "termina": "Entiende por que el servicio dice que no tiene informacion."},
    {"numero": 4, "tarea": "Provocar un error a su eleccion",
     "termina": "Entiende que recibio y por que."},
    {"numero": 5, "tarea": "Hacer dos preguntas propias",
     "termina": "Sabe si cada respuesta es correcta."},
]

PASADAS = []

OBSERVACIONES = []
