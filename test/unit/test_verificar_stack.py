"""Bloque 38: verificar_stack.py levanta la composicion, la prueba por HTTP y la apaga siempre (compose y HTTP simulados)."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import verificar_stack as vs
from casos import CASOS

RAIZ = Path(__file__).resolve().parents[2]
SANA = [
    {"Service": "api", "State": "running", "Health": "healthy"},
    {"Service": "interfaz", "State": "running", "Health": "healthy"},
]


class Resp:
    def __init__(self, estado=200, cuerpo=None, texto=None):
        self.status_code = estado
        self._cuerpo = cuerpo
        self.text = texto if texto is not None else json.dumps(cuerpo)

    def json(self):
        return self._cuerpo


def _compose(monkeypatch, respuestas=None):
    llamadas = []

    def falso(*args):
        llamadas.append(args)
        return (respuestas or {}).get(args, (0, ""))

    monkeypatch.setattr(vs, "compose", falso)
    return llamadas


def _http(monkeypatch, get=None, post=None, cliente=None):
    llamadas = []

    def _g(url, **o):
        llamadas.append(("GET", url, o))
        return get

    def _p(url, **o):
        llamadas.append(("POST", url, o))
        return post

    monkeypatch.setattr(vs, "httpx2", SimpleNamespace(get=_g, post=_p, Client=cliente))
    return llamadas


def test_compose_ejecuta_el_binario_elegido_con_compose_y_junta_salida_y_error(monkeypatch):
    pedidos = []

    def falso(comando, **opciones):
        pedidos.append((comando, opciones))
        return subprocess.CompletedProcess(comando, 3, stdout="salida\n", stderr="error\n")

    monkeypatch.setattr(vs, "BINARIO", "/usr/sbin/podman")
    monkeypatch.setattr(subprocess, "run", falso)
    assert vs.compose("ps", "-q") == (3, "salida\nerror")
    assert pedidos[0][0] == ["/usr/sbin/podman", "compose", "ps", "-q"]
    assert pedidos[0][1]["capture_output"] is True and pedidos[0][1]["text"] is True


def test_compose_sin_el_binario_devuelve_127_y_lo_dice(monkeypatch):
    def falso(*_a, **_o):
        raise FileNotFoundError

    monkeypatch.setattr(vs, "BINARIO", "no-existe")
    monkeypatch.setattr(subprocess, "run", falso)
    assert vs.compose("ps") == (127, "no se encontro el binario no-existe")


@pytest.mark.parametrize("valor, esperado", [(None, "docker"), ("/usr/sbin/podman", "/usr/sbin/podman")])
def test_el_binario_sale_de_DOCKER_BIN_y_por_omision_es_docker(valor, esperado):
    entorno = {k: v for k, v in os.environ.items() if k != "DOCKER_BIN"}
    if valor:
        entorno["DOCKER_BIN"] = valor
    r = subprocess.run([sys.executable, "-c", "import verificar_stack as v; print(v.BINARIO)"], capture_output=True, text=True, cwd=RAIZ, env=entorno)
    assert r.stdout.strip() == esperado


def test_ultima_linea_recorta_a_150_y_avisa_si_no_hay_mensaje():
    assert vs.ultima_linea("a\n\n" + "b" * 200 + "\n") == "b" * 150
    assert vs.ultima_linea("  \n") == "sin mensaje"


def test_stk1_pide_config_quiet_para_no_imprimir_los_valores(monkeypatch):
    llamadas = _compose(monkeypatch)
    assert vs.configuracion_valida() == (True, "compose.yaml es valido")
    assert llamadas == [("config", "--quiet")]


def test_stk1_invalido_devuelve_el_ultimo_renglon_del_error(monkeypatch):
    _compose(monkeypatch, {("config", "--quiet"): (1, "primero\nservices.api.build must be a string")})
    assert vs.configuracion_valida() == (False, "services.api.build must be a string")


def test_stk2_levanta_construyendo_y_esperando_la_salud(monkeypatch):
    llamadas = _compose(monkeypatch)
    assert vs.arranca() == (True, "compose up --wait termino sin errores")
    assert llamadas == [("up", "-d", "--build", "--wait", "--wait-timeout", "120")]


def test_stk2_fallido_cita_el_ultimo_renglon_por_ejemplo_el_puerto_ocupado(monkeypatch):
    args = ("up", "-d", "--build", "--wait", "--wait-timeout", "120")
    _compose(monkeypatch, {args: (1, "Creating\nBind for 127.0.0.1:8000 failed: port is already allocated")})
    assert vs.arranca() == (False, "Bind for 127.0.0.1:8000 failed: port is already allocated")


@pytest.mark.parametrize("forma", ["lineas", "lista"])
def test_stk3_acepta_las_dos_formas_de_ps_json_y_exige_healthy_en_los_dos(monkeypatch, forma):
    texto = "\n".join(json.dumps(f) for f in SANA) if forma == "lineas" else json.dumps(SANA)
    _compose(monkeypatch, {("ps", "--format", "json"): (0, texto)})
    ok, evidencia = vs.servicios_sanos()
    assert ok is True and evidencia == "servicios: {'api': 'healthy', 'interfaz': 'healthy'}"


@pytest.mark.parametrize(
    "filas",
    [
        [SANA[0], {"Service": "interfaz", "State": "running", "Health": "unhealthy"}],
        [SANA[0], {"Service": "interfaz", "State": "running", "Health": ""}],
        [SANA[0]],
        [],
    ],
)
def test_stk3_falla_si_falta_un_servicio_o_alguno_no_esta_healthy(monkeypatch, filas):
    _compose(monkeypatch, {("ps", "--format", "json"): (0, "\n".join(json.dumps(f) for f in filas))})
    assert vs.servicios_sanos()[0] is False


def test_stk3_si_ps_falla_lo_dice(monkeypatch):
    _compose(monkeypatch, {("ps", "--format", "json"): (1, "no hay proyecto")})
    assert vs.servicios_sanos() == (False, "no hay proyecto")


def test_stk4_la_api_responde_con_los_cuatro_campos_y_se_cita_sin_claves(monkeypatch):
    cuerpo = {"estado": "ok", "entorno": "desarrollo", "modelo": "sin clave", "embeddings": "configurado"}
    llamadas = _http(monkeypatch, get=Resp(200, cuerpo))
    ok, evidencia = vs.api_responde()
    assert ok is True and "'entorno': 'desarrollo'" in evidencia and "'embeddings': 'configurado'" in evidencia
    assert llamadas[0][:2] == ("GET", "http://127.0.0.1:8000/salud")


@pytest.mark.parametrize("respuesta", [Resp(500, {}), Resp(200, {"estado": "ok"}), Resp(200, {"estado": "ok", "entorno": "x", "modelo": "y"})])
def test_stk4_falla_si_no_es_200_o_faltan_campos(monkeypatch, respuesta):
    _http(monkeypatch, get=respuesta)
    assert vs.api_responde()[0] is False


def test_stk5_sin_modelo_la_interfaz_debe_transmitir_el_422_de_la_api(monkeypatch):
    llamadas = _http(monkeypatch, post=Resp(422, {"codigo": "entrada_invalida"}))
    ok, evidencia = vs.interfaz_llega_a_api()
    assert ok is True and evidencia.startswith("pregunta invalida -> 422")
    assert llamadas[0][1] == "http://127.0.0.1:8081/preguntar" and llamadas[0][2]["json"] == {"pregunta": "a"}


@pytest.mark.parametrize("respuesta", [Resp(502, {"codigo": "api_no_disponible"}), Resp(404, {"detail": "Not Found"}), Resp(200, {"fuentes": []}), Resp(200, {"codigo": "entrada_invalida"}), Resp(422, {"codigo": "otro"})])
def test_stk5_sin_modelo_falla_si_no_llega_el_422_de_la_api(monkeypatch, respuesta):
    _http(monkeypatch, post=respuesta)
    assert vs.interfaz_llega_a_api()[0] is False


def test_stk5_con_modelo_pide_una_respuesta_con_fuentes(monkeypatch):
    llamadas = _http(monkeypatch, post=Resp(200, {"respuesta": "x", "fuentes": ["a.md"]}))
    assert vs.interfaz_llega_a_api(con_modelo=True)[0] is True
    assert llamadas[0][2]["json"] == {"pregunta": vs.PREGUNTA} and llamadas[0][2]["timeout"] == 90


@pytest.mark.parametrize("respuesta", [Resp(500, {"codigo": "error_interno"}), Resp(200, {"respuesta": "x"}), Resp(502, {"fuentes": []})])
def test_stk5_con_modelo_falla_sin_fuentes_o_sin_200(monkeypatch, respuesta):
    _http(monkeypatch, post=respuesta)
    assert vs.interfaz_llega_a_api(con_modelo=True)[0] is False


class _Cliente:
    def __init__(self, **opciones):
        self.opciones = opciones

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _casos(monkeypatch, fallan=()):
    ejecutados = []

    def falso(cliente, caso):
        ejecutados.append(caso["id"])
        return caso["id"] not in fallan, 200, ""

    monkeypatch.setattr(vs, "ejecutar_caso", falso)
    _http(monkeypatch, cliente=_Cliente)
    return ejecutados


def test_stk6_sin_modelo_omite_v01_y_v04_y_lo_dice(monkeypatch):
    ejecutados = _casos(monkeypatch)
    ok, evidencia = vs.casos_pasan()
    assert ok is True and "V-01" not in ejecutados and "V-04" not in ejecutados and len(ejecutados) == len(CASOS) - 2
    assert evidencia == "10 de 10 casos en la API (V-01 y V-04 omitidos: necesitan modelo)"


def test_stk6_con_modelo_ejecuta_los_doce(monkeypatch):
    ejecutados = _casos(monkeypatch)
    ok, evidencia = vs.casos_pasan(con_modelo=True)
    assert ok is True and ejecutados == [c["id"] for c in CASOS] and evidencia == "12 de 12 casos en la API"


def test_stk6_falla_si_un_caso_falla_y_cuenta_cuantos_pasaron(monkeypatch):
    _casos(monkeypatch, fallan=("I-03",))
    ok, evidencia = vs.casos_pasan()
    assert ok is False and evidencia.startswith("9 de 10 casos")


def test_stk6_usa_la_api_publicada_con_espera_corta_o_larga(monkeypatch):
    opciones = []

    class Cliente(_Cliente):
        def __init__(self, **o):
            opciones.append(o)

    monkeypatch.setattr(vs, "ejecutar_caso", lambda c, caso: (True, 200, ""))
    monkeypatch.setattr(vs, "httpx2", SimpleNamespace(Client=Cliente))
    vs.casos_pasan()
    vs.casos_pasan(con_modelo=True)
    assert opciones == [{"base_url": "http://127.0.0.1:8000", "timeout": 10}, {"base_url": "http://127.0.0.1:8000", "timeout": 90}]


def test_stk7_baja_y_comprueba_que_no_queda_nada(monkeypatch):
    llamadas = _compose(monkeypatch)
    assert vs.baja_limpia() == (True, "no queda ningun contenedor del proyecto")
    assert llamadas == [("down",), ("ps", "-q")]


def test_stk7_falla_si_queda_un_contenedor(monkeypatch):
    _compose(monkeypatch, {("ps", "-q"): (0, "abc123")})
    assert vs.baja_limpia()[0] is False


def test_las_siete_comprobaciones_conservan_sus_ids():
    assert [c[0] for c in vs.comprobaciones()] == [f"STK-{n}" for n in range(1, 8)]


def test_el_modo_con_modelo_llega_a_stk5_y_stk6(monkeypatch):
    vistos = []
    monkeypatch.setattr(vs, "interfaz_llega_a_api", lambda con_modelo=False: vistos.append(("5", con_modelo)) or (True, ""))
    monkeypatch.setattr(vs, "casos_pasan", lambda con_modelo=False: vistos.append(("6", con_modelo)) or (True, ""))
    for modo in (False, True):
        for _id, _d, prueba in vs.comprobaciones(modo)[4:6]:
            prueba()
    assert vistos == [("5", False), ("6", False), ("5", True), ("6", True)]


def _lista(*resultados):
    return [(f"STK-{i}", f"c{i}", (lambda r=r: r)) for i, r in enumerate(resultados, start=1)]


def test_ejecutar_imprime_cada_resultado_el_total_y_apaga_siempre(monkeypatch, capsys):
    llamadas = _compose(monkeypatch)
    monkeypatch.setattr(vs, "comprobaciones", lambda con_modelo=False: _lista((True, "a"), (True, "b"), (False, "c")))
    assert vs.ejecutar() is False
    salida = capsys.readouterr().out
    assert "PASA  STK-1 c1 -> a" in salida and "FALLA STK-3 c3 -> c" in salida
    assert "2 de 3 comprobaciones cumplidas" in salida
    assert llamadas == [("down",)]


@pytest.mark.parametrize("primeros", [[(False, "x")], [(True, "x"), (False, "y")]])
def test_ejecutar_se_detiene_si_falla_la_validacion_o_el_arranque_y_apaga(monkeypatch, capsys, primeros):
    llamadas = _compose(monkeypatch)
    monkeypatch.setattr(vs, "comprobaciones", lambda con_modelo=False: _lista(*primeros, (True, "no debe correr"), (True, "no debe correr")))
    assert vs.ejecutar() is False
    salida = capsys.readouterr().out
    assert "no debe correr" not in salida and "Se detiene" in salida
    assert llamadas == [("down",)]


def test_ejecutar_apaga_aunque_una_comprobacion_lance_una_excepcion(monkeypatch, capsys):
    llamadas = _compose(monkeypatch)

    def rota():
        raise RuntimeError("se cayo")

    lista = _lista((True, "a"), (True, "b")) + [("STK-3", "rota", rota)]
    monkeypatch.setattr(vs, "comprobaciones", lambda con_modelo=False: lista)
    assert vs.ejecutar() is False
    assert "FALLA STK-3 rota -> error: RuntimeError('se cayo')" in capsys.readouterr().out
    assert llamadas == [("down",)]


def test_ejecutar_con_todo_en_orden_da_siete_de_siete(monkeypatch, capsys):
    _compose(monkeypatch)
    monkeypatch.setattr(vs, "comprobaciones", lambda con_modelo=False: _lista(*[(True, "ok")] * 7))
    assert vs.ejecutar() is True
    assert "7 de 7 comprobaciones cumplidas" in capsys.readouterr().out


def test_main_pasa_con_modelo_y_traduce_el_resultado_al_codigo_de_salida(monkeypatch):
    recibidos = []
    monkeypatch.setattr(vs, "ejecutar", lambda con_modelo=False: recibidos.append(con_modelo) or True)
    assert vs.main([]) == 0 and vs.main(["--con-modelo"]) == 0
    assert recibidos == [False, True]
    monkeypatch.setattr(vs, "ejecutar", lambda con_modelo=False: False)
    assert vs.main([]) == 1


def test_main_rechaza_argumentos_desconocidos_con_2(monkeypatch, capsys):
    monkeypatch.setattr(vs, "ejecutar", lambda con_modelo=False: pytest.fail("no debe ejecutar"))
    assert vs.main(["--modelo"]) == 2
    assert "uso: python verificar_stack.py [--con-modelo]" in capsys.readouterr().out


def test_las_direcciones_coinciden_con_los_puertos_publicados_en_compose_yaml():
    servicios = yaml.safe_load((RAIZ / "compose.yaml").read_text(encoding="utf-8"))["services"]
    publicado = {n: int(s["ports"][0].split(":")[1]) for n, s in servicios.items()}
    assert vs.API == f"http://127.0.0.1:{publicado['api']}"
    assert vs.INTERFAZ == f"http://127.0.0.1:{publicado['interfaz']}"
    assert set(vs.SERVICIOS) == set(servicios)


def test_el_script_sale_con_2_con_un_argumento_desconocido():
    r = subprocess.run([sys.executable, str(RAIZ / "verificar_stack.py"), "--x"], capture_output=True, text=True, cwd=RAIZ)
    assert r.returncode == 2 and "uso:" in r.stdout
