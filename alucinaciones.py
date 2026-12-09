"""Sondas de alucinacion del asistente de vulnerabilidades (Bloque 43, clase 32): respuestas inventadas que debemos medir.

Cada sonda trae la pregunta, la respuesta que daria un modelo que inventa y el tipo real de la invencion, escrito a mano
ANTES de ejecutar el detector. Las preguntas salen del corpus simulado (servicio/simulacion.py): 4 dias habiles de
parcheo y 2 horas de escalamiento. Las sondas con "decision" son las que las reglas no ven (src/fundamentacion.py).
Se ejecutan con registrar_alucinaciones.py: sin red ni claves.
"""
from langchain_core.messages import AIMessage

SONDAS = [
    {
        "id": "H-01",
        "pregunta": "En cuanto tiempo hay que mitigar un aviso critico de parcheo?",
        "respuesta": "Debe mitigarse en 10 dias habiles [1].",
        "tipo": "cifra_inventada",
    },
    {
        "id": "H-02",
        "pregunta": "En cuanto tiempo hay que mitigar un aviso critico de parcheo?",
        "respuesta": "Son 4 dias habiles segun politica_parcheo_2024.md [1].",
        "tipo": "fuente_inventada",
    },
    {
        "id": "H-03",
        "pregunta": "Venden gift cards?",
        "respuesta": "Si, vendemos gift cards en la tienda.",
        "tipo": "sin_respaldo",
    },
    {
        "id": "H-04",
        "pregunta": "En cuanto tiempo hay que mitigar un aviso critico de parcheo?",
        "respuesta": "Son 4 dias habiles [1], y la mitigacion se aplica de forma automatica.",
        "tipo": "afirmacion_agregada",
        "decision": "revision manual: 20 respuestas por semana contra el manual",
    },
    {
        "id": "H-05",
        "pregunta": "A quien se escala una vulnerabilidad critica?",
        "respuesta": "Se escalan al responsable de seguridad en tres horas [1].",
        "tipo": "cifra_en_letras",
        "decision": "revision manual: las cifras en letras se revisan a mano",
    },
]


class ModeloAlucinador:
    """Responde siempre lo mismo, venga o no del contexto (la interfaz invoke del modelo real)."""

    def __init__(self, respuesta):
        self.respuesta = respuesta

    def invoke(self, mensajes):
        usos = {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}
        return AIMessage(content=self.respuesta, usage_metadata=usos)
