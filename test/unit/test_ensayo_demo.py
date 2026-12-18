"""Pruebas de ensayo_demo.py: sin red, sin procesos y sin puertos reales."""

import re

import pytest

import ensayo_demo as e
import medir_guion as m


def paso(estado=200, contiene=("ok",)):
    return {"estado": estado, "contiene": list(contiene)}


def test_la_demo_tiene_siete_pasos_con_forma_completa():
    assert [p["id"] for p in e.PASOS] == [f"PASO-{i}" for i in range(1, 8)]
    for p in e.PASOS:
        assert {"id", "titulo", "dices", "servidor", "peticion",
                "estado", "contiene"} <= set(p)
        assert p["servidor"] in e.PUERTOS
        assert p["contiene"]


def test_el_paso_siete_usa_la_copia_sin_claves_y_los_demas_la_simulada():
    assert e.PASOS[-1]["servidor"] == "sin_claves"
    assert {p["servidor"] for p in e.PASOS[:-1]} == {"simulado"}
    assert e.PUERTOS == {"simulado": 8000, "sin_claves": 8081}
    assert e.MODULOS["sin_claves"] == "servicio.main:app"
    assert e.MODULOS["simulado"] == "servicio.simulado:app"


def test_los_pasos_reales_caben_en_el_tiempo_de_la_demo():
    habla = sum(e.segundos_de_habla(p) for p in e.PASOS)
    ok, evidencia = e.tiempo(habla, 1.0)
    assert ok, evidencia


def test_un_paso_con_la_respuesta_esperada_pasa():
    ok, _ = e.evaluar(paso(), 200, "todo ok aqui", 0.1)
    assert ok


def test_un_estado_distinto_falla():
    ok, evidencia = e.evaluar(paso(), 500, "ok", 0.1)
    assert not ok
    assert "estado 500 y se esperaba 200" in evidencia


def test_un_texto_ausente_falla():
    ok, evidencia = e.evaluar(paso(), 200, "nada", 0.1)
    assert not ok
    assert "no contiene ok" in evidencia


def test_una_respuesta_lenta_falla_y_una_justo_en_el_tope_pasa():
    ok, evidencia = e.evaluar(paso(), 200, "ok", 2.5)
    assert not ok
    assert "tardo 2.5 s" in evidencia
    assert e.evaluar(paso(), 200, "ok", e.TOPE_DE_RESPUESTA)[0]


def test_si_el_servicio_no_arranca_ningun_paso_pasa_en_vacio():
    resultados, _, servicio = e.ensayar(
        {"simulado": None, "sin_claves": None}
    )
    assert len(resultados) == len(e.PASOS)
    assert not any(ok for _, _, ok, _ in resultados)
    assert servicio == 0.0


def test_si_solo_falta_una_copia_solo_fallan_sus_pasos(monkeypatch):
    def falso(puerto, peticion):
        paso = next(p for p in e.PASOS if p["peticion"] is peticion)
        return paso["estado"], " ".join(paso["contiene"]), 0.0

    monkeypatch.setattr(e, "pedir", falso)
    resultados, _, _ = e.ensayar({"simulado": object(), "sin_claves": None})
    estado = {i: ok for i, _, ok, _ in resultados}
    assert estado["PASO-7"] is False
    assert all(ok for i, ok in estado.items() if i != "PASO-7")
    assert resultados[-1][3] == "no arranco el servicio (8081)"


def test_ensayar_pide_cada_paso_a_su_puerto(monkeypatch):
    pedidos = []

    def falso(puerto, peticion):
        pedidos.append((puerto, peticion["ruta"]))
        return 200, "{}", 0.25

    monkeypatch.setattr(e, "pedir", falso)
    _, habla, servicio = e.ensayar({"simulado": 1, "sin_claves": 1})
    assert [p for p, _ in pedidos] == [8000] * 6 + [8081]
    assert servicio == pytest.approx(0.25 * 7)
    assert habla == pytest.approx(
        sum(e.segundos_de_habla(p) for p in e.PASOS)
    )


def test_registrar_guarda_estado_y_texto_de_cada_paso(monkeypatch):
    llamadas = []

    def falso(puerto, peticion):
        llamadas.append(puerto)
        return 200 + len(llamadas), f"texto {len(llamadas)}", 0.0

    monkeypatch.setattr(e, "pedir", falso)
    registros = e.registrar({})
    assert registros == [[200 + i, f"texto {i}"] for i in range(1, 8)]
    assert llamadas == [8000] * 6 + [8081]


def test_hablar_mas_de_la_cuenta_no_cabe():
    ok, _ = e.tiempo(habla=70, servicio=0.0)
    assert not ok
    ok, _ = e.tiempo(habla=40, servicio=0.0)
    assert ok


def test_el_teclado_cuenta_en_el_tiempo():
    teclado = len(e.PASOS) * e.SEGUNDOS_POR_PASO
    tope = e.MINUTOS_DE_DEMO * 60
    assert e.tiempo(tope - teclado, 0.0)[0]
    ok, evidencia = e.tiempo(tope - teclado + 1, 0.0)
    assert not ok
    assert f"{teclado} s de teclado" in evidencia


def test_los_segundos_de_habla_salen_de_130_palabras_por_minuto():
    assert e.segundos_de_habla({"dices": " ".join(["a"] * 130)}) == 60
    assert e.segundos_de_habla({"dices": "a"}) == pytest.approx(60 / 130)
    assert e.PALABRAS_POR_MINUTO is m.PALABRAS_POR_MINUTO


def test_la_huella_cambia_si_cambia_una_respuesta():
    a = [[200, "x"], [404, "y"]]
    b = [[200, "x"], [404, "z"]]
    assert e.huella(a) == e.huella([[200, "x"], [404, "y"]])
    assert e.huella(a) != e.huella(b)
    assert re.fullmatch(r"[0-9a-f]{12}", e.huella(a))


def registros_de_prueba():
    return [[p["estado"], "respuesta " + p["id"]] for p in e.PASOS]


def test_el_documento_lleva_cada_paso_con_lo_que_dices_y_lo_que_responde():
    texto = e.documento(registros_de_prueba())
    assert texto.endswith("\n") and not texto.endswith("\n\n")
    assert f"Huella del respaldo: {e.huella(registros_de_prueba())}" in texto
    for p in e.PASOS:
        assert f"## {p['id']} {p['titulo']}" in texto
        assert "Que dices: " + p["dices"] in texto
        assert f"Respuesta ({p['estado']}):" in texto
    assert "Peticion: `GET /salud`" in texto
    assert "POST /consultas con {\"pregunta\": \"a\"}" in texto
    # el signo de apertura de la pregunta del paso 6 no se escapa
    assert "\xbfC\xf3mo se pide" in texto


def test_puerto_libre_lee_connect_ex(monkeypatch):
    resultado = {"valor": 0}

    class Falso:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def connect_ex(self, direccion):
            assert direccion == ("127.0.0.1", 8000)
            return resultado["valor"]

    monkeypatch.setattr(e.socket, "socket", lambda: Falso())
    assert e.puerto_libre(8000) is False
    resultado["valor"] = 111
    assert e.puerto_libre(8000) is True


class RespuestaFalsa:
    def __init__(self, status, cuerpo):
        self.status = status
        self._cuerpo = cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self._cuerpo.encode()


def test_pedir_arma_la_url_y_el_cuerpo_y_no_lanza_con_un_4xx(monkeypatch):
    vistos = []

    def abrir(pedido, timeout):
        vistos.append((pedido.full_url, pedido.get_method(), pedido.data))
        return RespuestaFalsa(200, "{\"estado\":\"ok\"}")

    monkeypatch.setattr(e.urllib.request, "urlopen", abrir)
    estado, texto, seg = e.pedir(8000, {"metodo": "GET", "ruta": "/salud"})
    assert (estado, texto) == (200, "{\"estado\":\"ok\"}")
    assert vistos[0] == ("http://127.0.0.1:8000/salud", "GET", None)
    e.pedir(8081, e.consulta("hola"))
    assert vistos[1][1] == "POST"
    assert vistos[1][2] == b'{"pregunta": "hola"}'

    import io
    import urllib.error

    def falla(pedido, timeout):
        raise urllib.error.HTTPError(
            pedido.full_url, 503, "x", {}, io.BytesIO(b"{\"codigo\":\"x\"}")
        )

    monkeypatch.setattr(e.urllib.request, "urlopen", falla)
    estado, texto, _ = e.pedir(8000, {"metodo": "GET", "ruta": "/x"})
    assert (estado, texto) == (503, "{\"codigo\":\"x\"}")


class ProcesoFalso:
    def __init__(self):
        self.terminado = False
        self.esperado = False

    def terminate(self):
        self.terminado = True

    def wait(self):
        self.esperado = True


def test_arrancar_quita_las_claves_del_entorno_y_apunta_al_modulo(
    monkeypatch,
):
    monkeypatch.setenv("CLAUDE_API_KEY", "valor-que-no-debe-llegar")
    monkeypatch.setenv("GEMINI_API_KEY", "valor-que-no-debe-llegar")
    monkeypatch.setenv("ENTORNO", "produccion")
    lanzado = {}

    def popen(orden, env, **kw):
        lanzado.update(orden=orden, env=env)
        return ProcesoFalso()

    monkeypatch.setattr(e.subprocess, "Popen", popen)
    monkeypatch.setattr(e, "pedir", lambda *a: (200, "{}", 0.0))
    assert e.arrancar("sin_claves") is not None
    assert lanzado["env"]["CLAUDE_API_KEY"] == ""
    assert lanzado["env"]["GEMINI_API_KEY"] == ""
    assert lanzado["env"]["ENTORNO"] == ""
    orden = lanzado["orden"]
    assert "servicio.main:app" in orden
    assert orden[orden.index("--port") + 1] == "8081"
    assert orden[orden.index("--host") + 1] == "127.0.0.1"
    e.arrancar("simulado")
    assert "servicio.simulado:app" in lanzado["orden"]


def test_arrancar_devuelve_none_y_detiene_si_el_servicio_no_responde(
    monkeypatch,
):
    proceso = ProcesoFalso()
    monkeypatch.setattr(e.subprocess, "Popen", lambda *a, **k: proceso)

    def no_responde(*a):
        raise OSError("sin conexion")

    monkeypatch.setattr(e, "pedir", no_responde)
    monkeypatch.setattr(e.time, "sleep", lambda s: None)
    assert e.arrancar("simulado") is None
    assert proceso.terminado and proceso.esperado


def test_detener_termina_y_espera():
    proceso = ProcesoFalso()
    e.detener(proceso)
    assert proceso.terminado and proceso.esperado


@pytest.fixture
def demo_simulada(monkeypatch, tmp_path):
    """main() con servidores y peticiones falsos y el respaldo en tmp_path."""
    procesos = {}

    def arrancar(clave):
        procesos[clave] = ProcesoFalso()
        return procesos[clave]

    def pedir(puerto, peticion):
        for p in e.PASOS:
            if p["peticion"] is peticion:
                return p["estado"], " ".join(p["contiene"]), 0.01
        return 200, "{}", 0.01

    monkeypatch.setattr(e, "RESPALDO", tmp_path / "demo_respaldo.md")
    monkeypatch.setattr(e, "puerto_libre", lambda puerto: True)
    monkeypatch.setattr(e, "arrancar", arrancar)
    monkeypatch.setattr(e, "pedir", pedir)
    return procesos


def test_main_ensaya_y_apaga_los_dos_servicios(demo_simulada, capsys):
    assert e.main([]) == 0
    salida = capsys.readouterr().out
    assert "8 de 8 comprobaciones cumplidas" in salida
    assert all(p.terminado for p in demo_simulada.values())
    assert set(demo_simulada) == {"simulado", "sin_claves"}


def test_main_con_los_puertos_ocupados_no_arranca_nada(
    monkeypatch, capsys,
):
    monkeypatch.setattr(e, "puerto_libre", lambda puerto: puerto != 8081)
    llamado = []
    monkeypatch.setattr(e, "arrancar", lambda c: llamado.append(c))
    assert e.main([]) == 1
    assert "[8081]" in capsys.readouterr().out
    assert llamado == []


def test_main_apaga_los_servicios_aunque_el_ensayo_falle(
    demo_simulada, monkeypatch,
):
    def explota(servidores):
        raise RuntimeError("fallo del ensayo")

    monkeypatch.setattr(e, "ensayar", explota)
    with pytest.raises(RuntimeError):
        e.main([])
    assert all(p.terminado for p in demo_simulada.values())


def test_main_con_un_paso_que_falla_devuelve_uno_y_no_escribe(
    demo_simulada, monkeypatch, capsys,
):
    monkeypatch.setattr(e, "pedir", lambda puerto, peticion: (500, "x", 0.0))
    assert e.main(["--respaldo"]) == 1
    assert "FALLA PASO-1" in capsys.readouterr().out
    assert not e.RESPALDO.exists()


def test_respaldo_escribe_la_pagina_y_comprobar_la_acepta(demo_simulada):
    assert e.main(["--respaldo"]) == 0
    assert e.RESPALDO.exists()
    assert e.main(["--comprobar"]) == 0


def test_comprobar_falla_con_un_respaldo_viejo_o_ausente(
    demo_simulada, capsys,
):
    assert e.main(["--comprobar"]) == 1
    assert "no existe" in capsys.readouterr().out
    e.RESPALDO.write_text("otra cosa\n", encoding="utf-8")
    assert e.main(["--comprobar"]) == 1
    assert "desactualizado" in capsys.readouterr().out
