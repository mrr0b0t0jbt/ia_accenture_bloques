"""Pruebas de verificar_imagen.py con un docker simulado: no usan red, ni contenedores, ni el binario real."""
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx2
import pytest

import verificar_imagen as vi
from casos import CASOS

RAIZ = Path(__file__).resolve().parents[2]


class Respuesta:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text


class ClienteSimulado:
    """Contesta cada caso como el servicio sano y anota que se pidio; `falla` hace que una ruta corte la conexion."""

    def __init__(self, falla=None, **_):
        self.pedidos = []
        self.falla = falla

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def request(self, metodo, ruta, json=None, content=None, headers=None):
        self.pedidos.append((metodo, ruta, json, content))
        if ruta == self.falla:
            raise httpx2.ReadError("conexion reiniciada")
        for caso in CASOS:
            if (caso["metodo"], caso["ruta"], caso.get("json"), caso.get("contenido")) == (metodo, ruta, json, content):
                return Respuesta(caso["estado"], caso["contiene"])
        raise AssertionError(f"peticion fuera de la tabla: {metodo} {ruta} {json!r}")


@pytest.fixture
def sin_esperas(monkeypatch):
    monkeypatch.setattr(vi, "time", SimpleNamespace(time=lambda: 0.0, sleep=lambda _: None))


def docker_falso(monkeypatch, respuestas):
    """Reemplaza vi.docker: `respuestas` mapea el primer argumento a (codigo, salida) o a una lista que se consume en orden."""
    llamadas = []

    def falso(*args):
        llamadas.append(args)
        valor = respuestas.get(args[0], (0, ""))
        if isinstance(valor, list):
            return valor.pop(0) if len(valor) > 1 else valor[0]
        return valor

    monkeypatch.setattr(vi, "docker", falso)
    return llamadas


def test_los_casos_omitidos_existen_en_la_tabla():
    ids = {c["id"] for c in CASOS}
    assert set(vi.CASOS_CON_MODELO) <= ids
    assert vi.CASOS_CON_MODELO == ("V-01", "V-04")


def test_el_binario_sale_de_docker_bin_y_por_omision_es_docker(monkeypatch):
    monkeypatch.delenv("DOCKER_BIN", raising=False)
    assert runpy.run_path(str(RAIZ / "verificar_imagen.py"), run_name="importado")["BINARIO"] == "docker"
    monkeypatch.setenv("DOCKER_BIN", "/usr/sbin/podman")
    assert runpy.run_path(str(RAIZ / "verificar_imagen.py"), run_name="importado")["BINARIO"] == "/usr/sbin/podman"


def test_docker_ejecuta_el_binario_configurado_y_junta_salida_y_error(monkeypatch):
    anotado = {}

    def falso(comando, capture_output, text):
        anotado["comando"] = comando
        return SimpleNamespace(returncode=3, stdout=" salida\n", stderr="error \n")

    monkeypatch.setattr(vi, "BINARIO", "podman")
    monkeypatch.setattr(subprocess, "run", falso)
    assert vi.docker("ps", "-a") == (3, "salida\nerror")
    assert anotado["comando"] == ["podman", "ps", "-a"]


def test_docker_sin_el_binario_devuelve_127_y_lo_nombra(monkeypatch):
    def falso(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(vi, "BINARIO", "nada-instalado")
    monkeypatch.setattr(subprocess, "run", falso)
    codigo, salida = vi.docker("ps")
    assert codigo == 127 and "nada-instalado" in salida


def test_arrancar_publica_el_puerto_y_nombra_el_contenedor(monkeypatch):
    llamadas = docker_falso(monkeypatch, {})
    vi.arrancar("mi-imagen:1")
    assert llamadas == [("run", "-d", "--name", vi.NOMBRE, "-p", f"{vi.PUERTO}:8000", "mi-imagen:1")]


def test_existe_imagen(monkeypatch):
    docker_falso(monkeypatch, {"image": (0, "{}")})
    assert vi.existe_imagen("x:1") == (True, "imagen x:1")
    docker_falso(monkeypatch, {"image": (1, "Error: no such image")})
    ok, evidencia = vi.existe_imagen("x:1")
    assert ok is False and "no existe la imagen x:1" in evidencia


@pytest.mark.parametrize("uid, esperado", [("10001", True), ("1", True), ("0", False), ("", False), ("Error: no such container", False)])
def test_usuario_comun(monkeypatch, uid, esperado):
    docker_falso(monkeypatch, {"exec": (0, uid)})
    assert vi.usuario_comun()[0] is esperado


@pytest.mark.parametrize(
    "respuesta, esperado",
    [((0, ""), True), ((0, "/app/.env"), False), ((0, "/app/.git"), False), ((0, "/app/src/.env.local"), False),
     ((0, "/app/.venv"), False), ((1, ""), False)],
)
def test_sin_claves_busca_en_todo_app_y_no_da_por_bueno_un_error(monkeypatch, respuesta, esperado):
    llamadas = docker_falso(monkeypatch, {"exec": respuesta})
    assert vi.sin_claves()[0] is esperado
    assert llamadas[0] == (
        "exec", vi.NOMBRE, "find", "/app", "(", "-name", ".env*", "-o", "-name", ".git", "-o", "-name", ".venv", ")"
    )


def test_casos_pasan_ejecuta_solo_los_que_no_usan_modelo_y_lo_declara(monkeypatch):
    cliente = ClienteSimulado()
    monkeypatch.setattr(httpx2, "Client", lambda **_: cliente)
    ok, evidencia = vi.casos_pasan()
    assert ok is True
    assert len(cliente.pedidos) == len(CASOS) - 2
    assert "10 de 10 casos" in evidencia and "V-01, V-04" in evidencia
    pedidos = {(m, r, repr(j)) for m, r, j, _ in cliente.pedidos}
    assert ("POST", "/consultas", repr(CASOS[0]["json"])) not in pedidos
    assert ("POST", "/consultas", repr({"pregunta": "a" * 500})) not in pedidos


def test_casos_pasan_un_corte_de_conexion_cuenta_como_falla_y_sigue(monkeypatch):
    cliente = ClienteSimulado(falla="/salud")
    monkeypatch.setattr(httpx2, "Client", lambda **_: cliente)
    ok, evidencia = vi.casos_pasan()
    assert ok is False
    assert "9 de 10 casos" in evidencia
    assert len(cliente.pedidos) == 10


def test_casos_pasan_un_estado_distinto_al_esperado_falla(monkeypatch):
    class Roto(ClienteSimulado):
        def request(self, metodo, ruta, **kw):
            respuesta = super().request(metodo, ruta, **kw)
            return Respuesta(500, respuesta.text) if ruta == "/salud" else respuesta

    monkeypatch.setattr(httpx2, "Client", lambda **_: Roto())
    assert vi.casos_pasan()[0] is False


@pytest.mark.parametrize(
    "estados, esperado, texto",
    [
        ([(0, "healthy")], True, "healthy"),
        ([(0, "starting"), (0, "starting"), (0, "healthy")], True, "healthy"),
        ([(0, "unhealthy")], False, "unhealthy"),
        ([(0, "sin healthcheck")], False, "--format docker"),
    ],
)
def test_con_salud(monkeypatch, sin_esperas, estados, esperado, texto):
    docker_falso(monkeypatch, {"inspect": estados})
    ok, evidencia = vi.con_salud()
    assert ok is esperado and texto in evidencia


def test_con_salud_no_espera_veinte_veces_si_ya_es_unhealthy(monkeypatch, sin_esperas):
    llamadas = docker_falso(monkeypatch, {"inspect": [(0, "unhealthy")]})
    vi.con_salud()
    assert len(llamadas) == 1


def test_con_salud_se_rinde_tras_veinte_intentos_si_sigue_starting(monkeypatch, sin_esperas):
    llamadas = docker_falso(monkeypatch, {"inspect": [(0, "starting")]})
    assert vi.con_salud()[0] is False
    assert len(llamadas) == 20


def test_esperar_reintenta_hasta_recibir_200(monkeypatch, sin_esperas):
    respuestas = [httpx2.ConnectError("no"), Respuesta(500, ""), Respuesta(200, "ok")]

    def get(url, timeout):
        valor = respuestas.pop(0)
        if isinstance(valor, Exception):
            raise valor
        return valor

    monkeypatch.setattr(httpx2, "get", get)
    assert vi.esperar("http://x/salud") is True
    assert respuestas == []


def test_esperar_devuelve_false_al_vencer_el_plazo(monkeypatch):
    reloj = iter(range(0, 1000, 5))
    monkeypatch.setattr(vi, "time", SimpleNamespace(time=lambda: next(reloj), sleep=lambda _: None))
    monkeypatch.setattr(httpx2, "get", lambda url, timeout: (_ for _ in ()).throw(httpx2.ConnectError("no")))
    assert vi.esperar("http://x/salud", segundos=20) is False


def simular_comprobaciones(monkeypatch, resultados):
    for nombre, valor in resultados.items():
        monkeypatch.setattr(vi, nombre, lambda *a, valor=valor: valor)


TODO_BIEN = {n: (True, "bien") for n in ("existe_imagen", "responde_salud", "usuario_comun", "sin_claves", "casos_pasan", "con_salud")}


def test_ejecutar_con_todo_bien_devuelve_true_arranca_una_vez_y_limpia_al_final(monkeypatch, capsys):
    llamadas = docker_falso(monkeypatch, {})
    simular_comprobaciones(monkeypatch, TODO_BIEN)
    assert vi.ejecutar("x:1") is True
    salida = capsys.readouterr().out
    assert salida.count("PASA ") == 6 and "6 de 6 comprobaciones cumplidas" in salida
    assert [c[0] for c in llamadas] == ["rm", "run", "rm"]
    assert llamadas[0] == ("rm", "-f", vi.NOMBRE) and llamadas[-1] == ("rm", "-f", vi.NOMBRE)


def test_ejecutar_sin_imagen_se_detiene_en_img_1_sin_arrancar(monkeypatch, capsys):
    llamadas = docker_falso(monkeypatch, {})
    simular_comprobaciones(monkeypatch, {**TODO_BIEN, "existe_imagen": (False, "no existe")})
    assert vi.ejecutar("x:1") is False
    salida = capsys.readouterr().out
    assert "FALLA IMG-1" in salida and "IMG-2" not in salida and "0 de 6" in salida
    assert "run" not in [c[0] for c in llamadas]


def test_ejecutar_si_el_contenedor_no_arranca_lo_dice_y_limpia(monkeypatch, capsys):
    llamadas = docker_falso(monkeypatch, {"run": (125, "puerto ocupado")})
    simular_comprobaciones(monkeypatch, TODO_BIEN)
    assert vi.ejecutar("x:1") is False
    salida = capsys.readouterr().out
    assert "no se pudo arrancar" in salida and "puerto ocupado" in salida and "IMG-3" not in salida
    assert llamadas[-1] == ("rm", "-f", vi.NOMBRE)


def test_ejecutar_una_comprobacion_que_lanza_una_excepcion_falla_y_sigue(monkeypatch, capsys):
    docker_falso(monkeypatch, {})

    def explota():
        raise RuntimeError("se cayo")

    simular_comprobaciones(monkeypatch, TODO_BIEN)
    monkeypatch.setattr(vi, "usuario_comun", explota)
    assert vi.ejecutar("x:1") is False
    salida = capsys.readouterr().out
    assert "FALLA IMG-3" in salida and "RuntimeError" in salida and "PASA  IMG-4" in salida and "5 de 6" in salida


def test_una_sola_comprobacion_que_falla_basta_para_devolver_false(monkeypatch, capsys):
    docker_falso(monkeypatch, {})
    simular_comprobaciones(monkeypatch, {**TODO_BIEN, "con_salud": (False, "unhealthy")})
    assert vi.ejecutar("x:1") is False
    assert "5 de 6" in capsys.readouterr().out


@pytest.mark.parametrize("argv, imagen", [([], "asistente-vulnerabilidades:0.2"), (["otra:9"], "otra:9")])
def test_el_script_usa_la_imagen_pedida_y_sale_con_1_si_no_existe(monkeypatch, capsys, argv, imagen):
    pedidos = []

    def falso(comando, capture_output, text):
        pedidos.append(comando)
        return SimpleNamespace(returncode=1, stdout="", stderr="no existe")

    monkeypatch.setattr(subprocess, "run", falso)
    monkeypatch.setattr(sys, "argv", ["verificar_imagen.py", *argv])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "verificar_imagen.py"), run_name="__main__")
    assert salida.value.code == 1
    assert ["docker", "image", "inspect", imagen] in pedidos
