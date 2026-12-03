"""Pruebas de verificar_dockerfile.py: cada regla DF-* con un Dockerfile malo, los huecos de la version de la clase y los archivos reales."""
import re
import runpy
import sys
from pathlib import Path

import pytest

import verificar_dockerfile as vd
from verificar_entorno import VERSION_MINIMA

RAIZ = Path(__file__).resolve().parents[2]

BUENO = """FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY servicio/ servicio/

RUN useradd --create-home --uid 10001 app
USER app

HEALTHCHECK --interval=5s \\
  CMD python -c "print(1)"

CMD ["uvicorn", "servicio.main:app", "--host", "0.0.0.0", "--port", "8000"]
"""
IGNORE_BUENO = ".git\n.venv\n.env\nvectorstore\n"


def reglas(texto, ignore=IGNORE_BUENO, tmp_path=None, capsys=None):
    """Devuelve {id: ok} de las reglas aplicadas a un Dockerfile y un .dockerignore escritos en tmp_path."""
    (tmp_path / "Dockerfile").write_text(texto, encoding="utf-8", newline="")
    if ignore is not None:
        (tmp_path / ".dockerignore").write_text(ignore, encoding="utf-8", newline="")
    vd.ejecutar(str(tmp_path / "Dockerfile"))
    salida = capsys.readouterr().out
    return {m.group(2): m.group(1) == "PASA" for m in re.finditer(r"^(PASA|FALLA)\s+(DF-\d)", salida, re.M)}


@pytest.fixture
def evaluar(tmp_path, capsys):
    def _evaluar(texto, ignore=IGNORE_BUENO):
        return reglas(texto, ignore, tmp_path, capsys)

    return _evaluar


def test_el_dockerfile_bueno_cumple_las_siete_reglas(evaluar):
    assert evaluar(BUENO) == {f"DF-{i}": True for i in range(1, 8)}


def test_los_archivos_reales_del_repo_cumplen_las_siete_reglas():
    assert vd.ejecutar(str(RAIZ / "Dockerfile")) is True


def test_el_dockerfile_copia_src_y_servicio_porque_servicio_importa_src():
    destinos = [resto.split()[0] for nombre, resto in vd.instrucciones((RAIZ / "Dockerfile").read_text()) if nombre == "COPY"]
    assert "src/" in destinos and "servicio/" in destinos


def test_la_imagen_base_cumple_la_version_minima_de_python():
    base = vd._etapas(vd.instrucciones((RAIZ / "Dockerfile").read_text()))[0][0]
    version = tuple(int(x) for x in re.match(r"python:(\d+)\.(\d+)", base).groups())
    assert version >= VERSION_MINIMA


@pytest.mark.parametrize(
    "de, a, regla",
    [
        ("FROM python:3.12-slim", "FROM python", "DF-1"),
        ("FROM python:3.12-slim", "FROM python:latest", "DF-1"),
        ("FROM python:3.12-slim", "FROM python:latest AS base", "DF-1"),
        ("FROM python:3.12-slim", "FROM localhost:5000/python", "DF-1"),
        ("COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n\nCOPY src/ src/\nCOPY servicio/ servicio/",
         "COPY src/ src/\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY servicio/ servicio/", "DF-2"),
        ("COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n", "COPY requirements.txt .\n", "DF-2"),
        ("COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n", "RUN pip install flask\n", "DF-2"),
        ('"--host", "0.0.0.0"', '"--host", "127.0.0.1"', "DF-3"),
        ('"--host", "0.0.0.0"', '"--host", "0.0.0.0.nip.io"', "DF-3"),
        ("FROM python:3.12-slim", "FROM python:3.12-slim AS base\nFROM ubuntu", "DF-1"),
        ("COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n",
         "ADD . /app/\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n", "DF-2"),
        ('CMD ["uvicorn", "servicio.main:app", "--host", "0.0.0.0", "--port", "8000"]',
         'ENTRYPOINT ["echo", "0.0.0.0"]\nCMD ["uvicorn", "servicio.main:app", "--host", "127.0.0.1"]', "DF-3"),
        ("USER app", "", "DF-4"),
        ("USER app", "USER app\nUSER root", "DF-4"),
        ("USER app", "USER 0:0", "DF-4"),
        ("USER app", "USER root:root", "DF-4"),
        ("ENV PYTHONUNBUFFERED=1", "ENV GEMINI_API_KEY=abc", "DF-5"),
        ("ENV PYTHONUNBUFFERED=1", "ENV GEMINI_API_KEY abc", "DF-5"),
        ("ENV PYTHONUNBUFFERED=1", "ENV A=1 DB_PWD=hunter2", "DF-5"),
        ("ENV PYTHONUNBUFFERED=1", "ARG TOKEN", "DF-5"),
        ("ENV PYTHONUNBUFFERED=1", "ENV NOMBRE=sk-ant-api03-abcdefghij", "DF-5"),
        ("ENV PYTHONUNBUFFERED=1", "ENV NOMBRE=AIzaSyA1234567890abcdefghij", "DF-5"),
        ("COPY servicio/ servicio/", "COPY servicio/ servicio/\nCOPY .env .env", "DF-5"),
        ("COPY servicio/ servicio/", "COPY --chown=app:app config/.env.produccion /app/", "DF-5"),
        ("HEALTHCHECK --interval=5s \\\n  CMD python -c \"print(1)\"\n", "", "DF-7"),
        ("HEALTHCHECK --interval=5s \\\n  CMD python -c \"print(1)\"\n", "HEALTHCHECK NONE\n", "DF-7"),
        ("HEALTHCHECK --interval=5s \\\n  CMD python -c \"print(1)\"\n", "# HEALTHCHECK CMD true\n", "DF-7"),
    ],
)
def test_cada_regla_falla_con_su_dockerfile_malo(evaluar, de, a, regla):
    assert de in BUENO, f"el caso esta mal escrito: {de!r} no esta en BUENO"
    resultado = evaluar(BUENO.replace(de, a))
    assert resultado[regla] is False
    assert [r for r, ok in resultado.items() if not ok] == [regla]


@pytest.mark.parametrize(
    "texto",
    [
        BUENO.replace("python:3.12-slim", "python:3.12-slim@sha256:" + "a" * 64),
        BUENO.replace("python:3.12-slim", "python@sha256:" + "b" * 64),
        BUENO.replace("python:3.12-slim", "--platform=linux/amd64 python:3.12-slim"),
        "FROM python:3.12-slim AS base\n" + BUENO.replace("FROM python:3.12-slim", "FROM base AS final"),
        BUENO.replace("FROM python:3.12-slim", "FROM python:3.12-slim\nFROM scratch"),
        BUENO.replace("USER app", "USER root\nUSER app:app"),
        BUENO.replace("USER app", "USER 10001"),
        BUENO.replace("ENV PYTHONUNBUFFERED=1", "ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1"),
        BUENO.replace("COPY servicio/ servicio/", "COPY servicio/ servicio/\nCOPY datos.txt /app/.env.d/"),
    ],
)
def test_variantes_validas_de_un_dockerfile_no_dan_falsos_positivos(evaluar, texto):
    resultado = evaluar(texto)
    assert all(resultado.values()), resultado


def test_falso_positivo_conocido_un_nombre_con_token_se_marca_aunque_no_sea_secreto(evaluar):
    # DF-5 juzga por el nombre de la variable: TOKENIZERS_PARALLELISM contiene TOKEN. Se acepta el exceso de celo.
    resultado = evaluar(BUENO.replace("ENV PYTHONUNBUFFERED=1", "ENV TOKENIZERS_PARALLELISM=false"))
    assert resultado["DF-5"] is False


def test_un_comentario_con_0_0_0_0_o_con_secretos_no_cuenta(evaluar):
    texto = BUENO.replace('"0.0.0.0"', '"127.0.0.1"') + "\n# --host 0.0.0.0\n"
    assert evaluar(texto)["DF-3"] is False
    assert evaluar(BUENO + "\n# ENV GEMINI_API_KEY=abc\n")["DF-5"] is True


def test_los_saltos_de_linea_crlf_no_rompen_las_reglas(evaluar):
    assert all(evaluar(BUENO.replace("\n", "\r\n"), IGNORE_BUENO.replace("\n", "\r\n")).values())


def test_un_comentario_dentro_de_una_instruccion_continuada_se_ignora():
    texto = 'RUN pip install \\\n  # comentario\n  -r requirements.txt\n'
    assert vd.instrucciones(texto) == [("RUN", "pip install -r requirements.txt")]


@pytest.mark.parametrize(
    "ignore, completo",
    [
        (None, False),
        ("", False),
        (".git\n.venv\n.env\n", False),
        (".git\n.venv\nvectorstore\n", False),
        ("# .env\n.git\n.venv\nvectorstore\n.env\n", True),
        ("/.git\n/.venv\n/.env\n/vectorstore\n", True),
        (".git\n.venv\n.env*\nvectorstore\n", True),
        ("**/.git\n**/.venv\n**/.env\nvectorstore/\n", True),
        (".git\n.venv\n.env\nvectorstore\n!.env\n", False),
        (".git\n.venv\n.env\nvectorstore\n!.env.example\n", True),
        (".*\nvectorstore\n", True),
    ],
)
def test_dockerignore_acepta_las_formas_de_docker_y_rechaza_lo_incompleto(evaluar, ignore, completo):
    assert evaluar(BUENO, ignore)["DF-6"] is completo


def test_el_dockerignore_se_busca_junto_al_dockerfile_y_no_en_el_directorio_actual(tmp_path, monkeypatch, capsys):
    otro = tmp_path / "otro"
    otro.mkdir()
    monkeypatch.chdir(otro)
    (otro / ".dockerignore").write_text(IGNORE_BUENO)
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    (carpeta / "Dockerfile").write_text(BUENO)
    vd.ejecutar(str(carpeta / "Dockerfile"))
    assert "FALLA DF-6" in capsys.readouterr().out


def test_ejecutar_sin_dockerfile_avisa_y_devuelve_false(tmp_path, capsys):
    assert vd.ejecutar(str(tmp_path / "no_existe")) is False
    assert "No se encontro" in capsys.readouterr().out


def test_ejecutar_devuelve_false_si_falla_una_sola_regla(tmp_path, capsys):
    (tmp_path / "Dockerfile").write_text(BUENO.replace("USER app", ""))
    (tmp_path / ".dockerignore").write_text(IGNORE_BUENO)
    assert vd.ejecutar(str(tmp_path / "Dockerfile")) is False
    assert "6 de 7 reglas cumplidas" in capsys.readouterr().out


@pytest.mark.parametrize("texto, codigo", [(BUENO, 0), (BUENO.replace("USER app", ""), 1)])
def test_el_script_sale_con_0_o_1_segun_el_resultado(tmp_path, monkeypatch, texto, codigo, capsys):
    (tmp_path / "Dockerfile").write_text(texto)
    (tmp_path / ".dockerignore").write_text(IGNORE_BUENO)
    monkeypatch.setattr(sys, "argv", ["verificar_dockerfile.py", str(tmp_path / "Dockerfile")])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "verificar_dockerfile.py"), run_name="__main__")
    assert salida.value.code == codigo
