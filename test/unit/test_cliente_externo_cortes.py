"""cliente_externo.py ante un corte de conexion a mitad de la tabla: reporta el caso y sigue, sin traceback."""
import httpx2

import cliente_externo
from casos import CASOS


class Respuesta:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text


class ClienteQueSeCorta:
    """Responde /salud y cada caso como un servicio sano, salvo POST /consultas, donde corta la conexion."""

    def get(self, ruta):
        return Respuesta(200, "ok")

    def request(self, metodo, ruta, json=None, content=None, headers=None):
        if (metodo, ruta) == ("POST", "/consultas") and json and str(json.get("pregunta", "")).startswith("a"):
            raise httpx2.ReadError("Connection reset by peer")
        for caso in CASOS:
            if (caso["metodo"], caso["ruta"], caso.get("json"), caso.get("contenido")) == (metodo, ruta, json, content):
                return Respuesta(caso["estado"], caso["contiene"])
        raise AssertionError(f"peticion fuera de la tabla: {metodo} {ruta} {json!r}")


def test_un_corte_de_conexion_en_un_caso_se_reporta_y_el_resto_se_ejecuta(capsys):
    assert cliente_externo.main("http://x", cliente=ClienteQueSeCorta()) is False
    salida = capsys.readouterr().out
    lineas = [ln for ln in salida.splitlines() if ln.startswith(("PASA", "FALLA"))]
    assert len(lineas) == len(CASOS)
    cortados = [ln for ln in lineas if "error de transporte (ReadError)" in ln]
    assert len(cortados) == 2 and all(ln.startswith("FALLA") for ln in cortados)
    assert f"{len(CASOS) - 2} de {len(CASOS)} casos cumplidos" in salida


def test_un_corte_de_conexion_no_se_confunde_con_un_caso_cumplido(capsys):
    class TodoSeCorta(ClienteQueSeCorta):
        def request(self, *a, **kw):
            raise httpx2.ReadError("reinicio")

    assert cliente_externo.main("http://x", cliente=TodoSeCorta()) is False
    assert f"0 de {len(CASOS)} casos cumplidos" in capsys.readouterr().out
