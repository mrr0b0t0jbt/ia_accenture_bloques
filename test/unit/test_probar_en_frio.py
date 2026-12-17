import io
import json
import subprocess
import sys
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

import probar_en_frio as f

BT = chr(96)
VALLA = BT * 3


def bloque(*lineas, lenguaje="bash"):
    return "\n".join([VALLA + lenguaje, *lineas, VALLA, ""])


def readme(instalacion=("echo instalado",), pruebas=("echo pytest",), arranque=("python -m uvicorn servicio.main:app --port 8000",)):
    partes = ["# Proyecto", ""]
    if instalacion is not None:
        partes += ["## Instalación para desarrollo", "", bloque(*instalacion)]
    if pruebas is not None:
        partes += ["## Pruebas", "", bloque(*pruebas)]
    if arranque is not None:
        partes += ["## Cómo arrancar", "", bloque(*arranque)]
    return "\n".join(partes)


def repo_git(tmp_path, texto, nombre="origen"):
    carpeta = tmp_path / nombre
    carpeta.mkdir()
    (carpeta / "README.md").write_text(texto, encoding="utf-8")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(git + ["init", "-q", "-b", "main"], cwd=carpeta, check=True)
    subprocess.run(git + ["add", "-A"], cwd=carpeta, check=True)
    subprocess.run(git + ["commit", "-q", "-m", "r"], cwd=carpeta, check=True)
    return carpeta


class Proceso:
    def __init__(self):
        self.pid = 4321
        self.llamadas = []

    def terminate(self):
        self.llamadas.append("terminate")

    def wait(self):
        self.llamadas.append("wait")


# --- lineas_de_codigo y ordenes ----------------------------------------------------------

def test_lineas_de_codigo_toma_el_primer_bloque_de_la_seccion_sin_comentarios_ni_vacias():
    texto = "## Instalación\n\n" + bloque("python -m venv .venv", "", "# comentario", "pip install -r requirements.txt")
    assert f.lineas_de_codigo(texto, "instalacion") == ["python -m venv .venv", "pip install -r requirements.txt"]


def test_lineas_de_codigo_no_pierde_la_primera_orden_de_un_bloque_sin_lenguaje():
    texto = "## Instalación\n\n" + bloque("python -m venv .venv", "pip install x", lenguaje="")
    assert f.lineas_de_codigo(texto, "instalacion") == ["python -m venv .venv", "pip install x"]


def test_lineas_de_codigo_elige_el_bloque_que_contiene_lo_pedido():
    texto = "## Pruebas\n\n" + bloque("ls") + "\n" + bloque("python -m pytest -v")
    assert f.lineas_de_codigo(texto, "pruebas", "pytest") == ["python -m pytest -v"]
    assert f.lineas_de_codigo(texto, "pruebas") == ["ls"]


def test_lineas_de_codigo_de_una_seccion_o_un_bloque_inexistente_es_una_lista_vacia():
    assert f.lineas_de_codigo("## Otra\n\n" + bloque("ls"), "instalacion") == []
    assert f.lineas_de_codigo("## Pruebas\n\n" + bloque("ls"), "pruebas", "pytest") == []


def test_las_ordenes_de_instalacion_omiten_la_preparacion_y_los_marcadores():
    texto = readme(instalacion=(
        "git clone <url-del-repositorio>", "cd <carpeta>", "python -m venv .venv",
        "source .venv/bin/activate", ".venv\\Scripts\\activate", "pip install -r requirements.txt",
    ))
    assert f.ordenes_de_instalacion(texto) == ["python -m venv .venv", "pip install -r requirements.txt"]


def test_las_ordenes_de_instalacion_omiten_git_clone_y_cd_aunque_no_lleven_marcador():
    texto = readme(instalacion=("git clone https://ejemplo.org/p.git", "cd proyecto", "pip install -r requirements.txt"))
    assert f.ordenes_de_instalacion(texto) == ["pip install -r requirements.txt"]


def test_una_orden_con_un_marcador_se_omite_aunque_no_sea_de_preparacion():
    texto = readme(instalacion=("pip install <paquete>", "pip install -r requirements.txt"))
    assert f.ordenes_de_instalacion(texto) == ["pip install -r requirements.txt"]


def test_orden_de_pruebas_es_la_linea_con_pytest():
    texto = readme(pruebas=("cd x", ".venv/bin/python -m pytest -v"))
    assert f.orden_de_pruebas(texto) == ".venv/bin/python -m pytest -v"


def test_orden_de_pruebas_sin_pytest_es_none():
    assert f.orden_de_pruebas(readme(pruebas=("ls",))) is None
    assert f.orden_de_pruebas(readme(pruebas=None)) is None


# --- ejecutar, entorno y proceso -----------------------------------------------------------

def test_ejecutar_devuelve_el_codigo_y_la_ultima_linea(tmp_path):
    codigo, ultima = f.ejecutar("echo uno; echo dos", tmp_path, None)
    assert (codigo, ultima) == (0, "dos")


def test_ejecutar_un_fallo_devuelve_su_codigo_y_la_ultima_linea_del_error(tmp_path):
    codigo, ultima = f.ejecutar("echo malo 1>&2; exit 3", tmp_path, None)
    assert (codigo, ultima) == (3, "malo")


def test_ejecutar_corta_lo_que_se_pasa_del_tiempo(tmp_path):
    orden = f"{sys.executable} -c \"import time; time.sleep(30)\""
    codigo, ultima = f.ejecutar(orden, tmp_path, None, tope=1)
    assert (codigo, ultima) == (124, "tardo mas de 1 s")


def test_ejecutar_sin_salida_devuelve_una_cadena_vacia(tmp_path):
    assert f.ejecutar("true", tmp_path, None) == (0, "")


def test_ejecutar_acorta_la_ultima_linea_a_110_caracteres(tmp_path):
    assert f.ejecutar(f"{sys.executable} -c \"print(chr(97) * 300)\"", tmp_path, None)[1] == "a" * 110


def test_ejecutar_usa_la_carpeta_pedida(tmp_path):
    assert f.ejecutar("pwd", tmp_path, None)[1] == str(tmp_path)


def test_carpeta_scripts_depende_del_sistema(monkeypatch):
    monkeypatch.setattr(f, "WINDOWS", False)
    assert f.carpeta_scripts(Path("v")) == Path("v") / "bin"
    monkeypatch.setattr(f, "WINDOWS", True)
    assert f.carpeta_scripts(Path("v")) == Path("v") / "Scripts"


def test_detener_pide_terminar_y_espera(monkeypatch):
    monkeypatch.setattr(f, "WINDOWS", False)
    p = Proceso()
    f.detener(p)
    assert p.llamadas == ["terminate", "wait"]


def test_detener_en_windows_usa_taskkill_y_espera(monkeypatch):
    monkeypatch.setattr(f, "WINDOWS", True)
    ordenes = []
    monkeypatch.setattr(f, "subprocess", SimpleNamespace(run=lambda orden, **kw: ordenes.append(orden)))
    p = Proceso()
    f.detener(p)
    assert ordenes == [["taskkill", "/F", "/T", "/PID", "4321"]]
    assert p.llamadas == ["wait"]


# --- pedir, esperar_salud y paso ---------------------------------------------------------------

class Respuesta:
    def __init__(self, cuerpo, status=200):
        self.cuerpo = cuerpo
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.cuerpo).encode()


def test_pedir_devuelve_estado_y_json(monkeypatch):
    vistas = []

    def abrir(peticion, timeout):
        vistas.append((peticion, timeout))
        return Respuesta({"estado": "ok"})

    monkeypatch.setattr(f.urllib.request, "urlopen", abrir)
    assert f.pedir("/salud") == (200, {"estado": "ok"})
    peticion, timeout = vistas[0]
    assert peticion.full_url == "http://127.0.0.1:8000/salud"
    assert peticion.data is None
    assert timeout == 5


def test_pedir_devuelve_el_estado_que_trae_la_respuesta(monkeypatch):
    monkeypatch.setattr(f.urllib.request, "urlopen", lambda p, timeout: Respuesta({"a": 1}, status=201))
    assert f.pedir("/x") == (201, {"a": 1})


def test_pedir_con_cuerpo_envia_json(monkeypatch):
    vistas = []
    monkeypatch.setattr(f.urllib.request, "urlopen", lambda p, timeout: vistas.append(p) or Respuesta({}))
    f.pedir("/consultas", {"pregunta": "x"})
    assert json.loads(vistas[0].data) == {"pregunta": "x"}
    assert vistas[0].get_header("Content-type") == "application/json"


def test_pedir_un_error_http_no_lanza_y_devuelve_su_cuerpo(monkeypatch):
    def abrir(peticion, timeout):
        raise urllib.error.HTTPError(peticion.full_url, 422, "x", {}, io.BytesIO(b"{\"codigo\": \"entrada_invalida\"}"))

    monkeypatch.setattr(f.urllib.request, "urlopen", abrir)
    assert f.pedir("/consultas", {"pregunta": "x"}) == (422, {"codigo": "entrada_invalida"})


def test_esperar_salud_reintenta_hasta_que_responde(monkeypatch):
    respuestas = iter([OSError("no"), OSError("no"), (200, {"estado": "ok"})])

    def pedir(ruta):
        r = next(respuestas)
        if isinstance(r, Exception):
            raise r
        return r

    pausas = []
    monkeypatch.setattr(f, "pedir", pedir)
    monkeypatch.setattr(f.time, "sleep", pausas.append)
    assert f.esperar_salud() == {"estado": "ok"}
    assert pausas == [0.5, 0.5]


def test_esperar_salud_devuelve_none_si_nunca_responde(monkeypatch):
    def pedir(ruta):
        raise OSError("no")

    pausas = []
    monkeypatch.setattr(f, "pedir", pedir)
    monkeypatch.setattr(f, "INTENTOS_DE_SALUD", 3)
    monkeypatch.setattr(f.time, "sleep", pausas.append)
    assert f.esperar_salud() is None
    assert len(pausas) == 3


def test_paso_registra_imprime_y_devuelve_el_resultado(capsys):
    resultados = []
    assert f.paso(resultados, "FRIO-9", "algo", True, "bien") is True
    assert f.paso(resultados, "FRIO-8", "otro", False, "mal") is False
    assert resultados == [("FRIO-9", "algo", True, "bien"), ("FRIO-8", "otro", False, "mal")]
    salida = capsys.readouterr().out.splitlines()
    assert salida == ["PASA  FRIO-9 algo -> bien", "FALLA FRIO-8 otro -> mal"]


# --- recorrido ------------------------------------------------------------------------------------

def correr(raiz):
    resultados = []
    f.recorrido(resultados, raiz)
    return resultados


def test_un_directorio_que_no_es_un_repositorio_falla_en_el_clon_y_se_detiene(tmp_path):
    resultados = correr(tmp_path)
    assert resultados == [("FRIO-1", "clon limpio", False, "0 archivos llegan desde git")]


def test_un_repositorio_sin_commits_clona_pero_no_trae_archivos_y_falla(tmp_path):
    carpeta = tmp_path / "vacio"
    carpeta.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=carpeta, check=True)
    assert correr(carpeta) == [("FRIO-1", "clon limpio", False, "0 archivos llegan desde git")]


def test_se_sigue_el_readme_del_clon_y_no_el_de_la_carpeta_de_trabajo(tmp_path):
    raiz = repo_git(tmp_path, readme(instalacion=("echo guardado",), pruebas=None, arranque=None))
    (raiz / "README.md").write_text("# Sin nada\n", encoding="utf-8")
    resultados = correr(raiz)
    assert resultados[1] == ("FRIO-2", "instalacion", True, "1 comandos del README terminaron bien")


def test_el_recorrido_avisa_de_los_cambios_sin_guardar(tmp_path, capsys):
    raiz = repo_git(tmp_path, readme(instalacion=None))
    (raiz / "README.md").write_text("# Cambiado\n", encoding="utf-8")
    correr(raiz)
    assert "AVISO: 1 cambios sin guardar en git" in capsys.readouterr().out


def test_el_clon_cuenta_los_archivos_que_llegan_desde_git(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme(instalacion=None))
    resultados = correr(raiz)
    assert resultados[0] == ("FRIO-1", "clon limpio", True, "1 archivos llegan desde git")
    assert resultados[1][:3] == ("FRIO-2", "instalacion", False)
    assert resultados[1][3] == "el README no trae comandos de instalacion"
    assert len(resultados) == 2


def test_un_comando_de_instalacion_que_falla_detiene_el_recorrido_y_lo_cita(tmp_path):
    raiz = repo_git(tmp_path, readme(instalacion=("echo ok", "echo roto 1>&2; exit 3", "echo no llega")))
    resultados = correr(raiz)
    assert [r[0] for r in resultados] == ["FRIO-1", "FRIO-2"]
    assert resultados[1][2] is False
    assert resultados[1][3] == repr("echo roto 1>&2; exit 3") + " termina con 3: roto"


def test_sin_comando_de_pruebas_ni_de_arranque_fallan_los_dos_pasos(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme(pruebas=None, arranque=None))
    monkeypatch.setattr(f, "puerto_libre", lambda: True)
    resultados = correr(raiz)
    assert [(r[0], r[2]) for r in resultados] == [
        ("FRIO-1", True), ("FRIO-2", True), ("FRIO-3", False), ("FRIO-4", False),
    ]
    assert resultados[2][3] == "el README no trae el comando de pruebas"
    assert resultados[3][3] == "el README no dice como arrancar sin Docker"


def test_las_pruebas_se_ejecutan_con_la_orden_del_readme(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme(pruebas=("echo pytest 5 passed",), arranque=None))
    resultados = correr(raiz)
    assert resultados[2] == ("FRIO-3", "pruebas", True, "pytest 5 passed")
    raiz2 = repo_git(tmp_path, readme(pruebas=("echo pytest; exit 1",), arranque=None), nombre="otro")
    assert correr(raiz2)[2][2] is False


def test_un_puerto_ocupado_falla_el_arranque_sin_lanzar_el_servicio(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme())
    lanzados = []
    monkeypatch.setattr(f, "puerto_libre", lambda: False)
    monkeypatch.setattr(f, "lanzar", lambda *a: lanzados.append(a))
    resultados = correr(raiz)
    assert resultados[-1][:3] == ("FRIO-4", "arranque", False)
    assert "puerto 8000 esta ocupado" in resultados[-1][3]
    assert lanzados == []


class Servidor:
    def __init__(self):
        self.creado = []
        self.detenido = 0


def simular_servicio(monkeypatch, salud, respuesta):
    estado = Servidor()
    proceso = Proceso()

    def lanzar(orden, carpeta, entorno):
        estado.creado.append((orden, {"cwd": carpeta, "env": entorno}))
        return proceso

    monkeypatch.setattr(f, "puerto_libre", lambda: True)
    monkeypatch.setattr(f, "lanzar", lanzar)
    monkeypatch.setattr(f, "esperar_salud", lambda: salud)
    monkeypatch.setattr(f, "pedir", lambda ruta, cuerpo=None: respuesta)
    monkeypatch.setattr(f, "detener", lambda p: setattr(estado, "detenido", estado.detenido + 1))
    return estado


def test_el_camino_completo_cumple_los_cinco_pasos_y_apaga_el_servicio(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme())
    estado = simular_servicio(monkeypatch, {"estado": "ok"}, (422, {"codigo": "entrada_invalida"}))
    resultados = correr(raiz)
    assert [(r[0], r[2]) for r in resultados] == [(f"FRIO-{n}", True) for n in range(1, 6)]
    assert resultados[3][3] == "/salud responde " + str({"estado": "ok"})
    assert resultados[4][3] == "POST /consultas con una pregunta invalida: 422 entrada_invalida"
    assert estado.detenido == 1
    orden, kw = estado.creado[0]
    assert orden == "exec python -m uvicorn servicio.main:app --port 8000"
    assert kw["cwd"].name == "proyecto"


def test_la_consulta_que_se_envia_es_una_pregunta_invalida_a_consultas(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme())
    simular_servicio(monkeypatch, {"estado": "ok"}, (422, {"codigo": "entrada_invalida"}))
    enviadas = []

    def pedir(ruta, cuerpo=None):
        enviadas.append((ruta, cuerpo))
        return 422, {"codigo": "entrada_invalida"}

    monkeypatch.setattr(f, "pedir", pedir)
    correr(raiz)
    assert enviadas == [("/consultas", {"pregunta": "x"})]


def test_el_servicio_se_arranca_con_las_claves_vacias_aunque_el_entorno_las_tenga(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", "canario-claude-0001")
    monkeypatch.setenv("GEMINI_API_KEY", "canario-gemini-0002")
    monkeypatch.setenv("PYTHONPATH", "/no/debe/pasar")
    raiz = repo_git(tmp_path, readme())
    estado = simular_servicio(monkeypatch, {"estado": "ok"}, (422, {"codigo": "entrada_invalida"}))
    entornos = []
    original = f.ejecutar
    monkeypatch.setattr(f, "ejecutar", lambda orden, carpeta, entorno, tope=1: entornos.append(entorno) or original(orden, carpeta, entorno))
    correr(raiz)
    entornos.append(estado.creado[0][1]["env"])
    assert len(entornos) == 3
    for e in entornos:
        assert e["CLAUDE_API_KEY"] == ""
        assert e["GEMINI_API_KEY"] == ""
        assert "PYTHONPATH" not in e
        assert e["PYTHONUTF8"] == "1"
        assert e["PATH"].split(f.os.pathsep)[0].endswith(str(Path("proyecto/.venv") / f.carpeta_scripts(Path("v")).name))


def test_un_servicio_que_no_responde_falla_el_arranque_y_se_apaga(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme())
    estado = simular_servicio(monkeypatch, None, (422, {}))
    resultados = correr(raiz)
    assert resultados[-1][:3] == ("FRIO-4", "arranque", False)
    assert "no respondio en 60 segundos" in resultados[-1][3]
    assert len(resultados) == 4
    assert estado.detenido == 1


@pytest.mark.parametrize("respuesta", [
    (200, {"respuesta": "x"}),
    (422, {"codigo": "otra"}),
    (500, {"codigo": "entrada_invalida"}),
])
def test_una_pregunta_invalida_que_no_vuelve_con_422_y_el_codigo_uniforme_falla(tmp_path, monkeypatch, respuesta):
    raiz = repo_git(tmp_path, readme())
    simular_servicio(monkeypatch, {"estado": "ok"}, respuesta)
    resultados = correr(raiz)
    assert resultados[-1][:3] == ("FRIO-5", "entrada invalida", False)


def test_si_la_consulta_revienta_el_servicio_se_apaga_igual(tmp_path, monkeypatch):
    raiz = repo_git(tmp_path, readme())
    estado = simular_servicio(monkeypatch, {"estado": "ok"}, None)

    def pedir(ruta, cuerpo=None):
        raise RuntimeError("se cayo")

    monkeypatch.setattr(f, "pedir", pedir)
    with pytest.raises(RuntimeError):
        correr(raiz)
    assert estado.detenido == 1


# --- avisar_si_hay_cambios_sin_guardar y main --------------------------------------------------------

def test_avisa_cuando_hay_cambios_sin_guardar(tmp_path, capsys):
    raiz = repo_git(tmp_path, readme())
    f.avisar_si_hay_cambios_sin_guardar(raiz)
    assert capsys.readouterr().out == ""
    (raiz / "nuevo.txt").write_text("x", encoding="utf-8")
    f.avisar_si_hay_cambios_sin_guardar(raiz)
    assert capsys.readouterr().out.strip() == "AVISO: 1 cambios sin guardar en git; el clon no los recibe"


def test_main_cuenta_los_pasos_y_sale_con_0_si_todos_cumplen(monkeypatch, capsys):
    monkeypatch.setattr(f, "recorrido", lambda r, raiz: r.extend([("A", "a", True, ""), ("B", "b", True, "")]))
    assert f.main() == 0
    assert "2 de 2 pasos cumplidos" in capsys.readouterr().out


def test_main_sale_con_1_si_un_paso_falla(monkeypatch, capsys):
    monkeypatch.setattr(f, "recorrido", lambda r, raiz: r.extend([("A", "a", True, ""), ("B", "b", False, "")]))
    assert f.main() == 1
    assert "1 de 2 pasos cumplidos" in capsys.readouterr().out


def test_main_sin_ningun_paso_no_pasa_en_vacio(monkeypatch, capsys):
    monkeypatch.setattr(f, "recorrido", lambda r, raiz: None)
    assert f.main() == 1
    assert "0 de 0 pasos cumplidos" in capsys.readouterr().out
