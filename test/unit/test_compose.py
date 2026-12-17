"""Bloque 38: compose.yaml, compose.indice.yaml y la carpeta interfaz/ cumplen lo que promete el README (sin Docker)."""
import re
from pathlib import Path

import pytest
import yaml

import verificar_dockerfile as vd

RAIZ = Path(__file__).resolve().parents[2]
COMPOSE = yaml.safe_load((RAIZ / "compose.yaml").read_text(encoding="utf-8"))
SERVICIOS = COMPOSE["services"]
SALUD = "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud')"


def test_la_composicion_tiene_un_nombre_y_exactamente_dos_servicios_con_su_carpeta_de_construccion():
    assert COMPOSE["name"] == "asistente-vulnerabilidades"
    assert set(SERVICIOS) == {"api", "interfaz"}
    assert SERVICIOS["api"]["build"] == "." and SERVICIOS["interfaz"]["build"] == "./interfaz"


@pytest.mark.parametrize("servicio", ["api", "interfaz"])
def test_cada_imagen_lleva_version_y_nunca_latest(servicio):
    imagen = SERVICIOS[servicio]["image"]
    assert re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+:\d+\.\d+", imagen) and not imagen.endswith(":latest")


def test_la_interfaz_espera_a_que_la_api_este_sana_y_la_llama_por_el_nombre_del_servicio():
    assert SERVICIOS["interfaz"]["depends_on"] == {"api": {"condition": "service_healthy"}}
    assert SERVICIOS["interfaz"]["environment"] == {"API_URL": "http://api:8000"}
    assert "localhost" not in str(SERVICIOS["interfaz"]["environment"])


def test_los_secretos_se_toman_del_env_sin_valor_escrito_y_la_configuracion_con_su_omision():
    entorno = SERVICIOS["api"]["environment"]
    assert entorno["CLAUDE_API_KEY"] == "${CLAUDE_API_KEY:-}"
    assert entorno["GEMINI_API_KEY"] == "${GEMINI_API_KEY:-}"
    assert entorno["ENTORNO"] == "${ENTORNO:-desarrollo}"


def test_las_variables_de_la_api_son_las_del_env_example():
    try:
        ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    except PermissionError:
        pytest.skip("el sandbox de cc-delegate bloquea la lectura de .env.example; la prueba corre fuera de el")
    nombres = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", ejemplo, re.MULTILINE))
    assert nombres == set(SERVICIOS["api"]["environment"])


@pytest.mark.parametrize("servicio, publicado", [("api", "127.0.0.1:8000:8000"), ("interfaz", "127.0.0.1:8081:8000")])
def test_los_puertos_se_publican_solo_en_el_equipo_local(servicio, publicado):
    assert SERVICIOS[servicio]["ports"] == [publicado]


def test_los_puertos_del_equipo_son_distintos_entre_servicios():
    publicados = [s["ports"][0].split(":")[1] for s in SERVICIOS.values()]
    assert len(set(publicados)) == len(publicados)


@pytest.mark.parametrize("servicio", ["api", "interfaz"])
def test_la_salud_esta_declarada_en_la_composicion_porque_podman_descarta_la_del_Dockerfile(servicio):
    salud = SERVICIOS[servicio]["healthcheck"]
    assert salud["test"] == ["CMD", "python", "-c", SALUD]
    assert salud["interval"] == "5s" and salud["timeout"] == "3s" and salud["retries"] == 5


@pytest.mark.parametrize("dockerfile", ["Dockerfile", "interfaz/Dockerfile"])
def test_la_salud_de_la_composicion_es_la_misma_que_la_del_Dockerfile(dockerfile):
    assert SALUD in (RAIZ / dockerfile).read_text(encoding="utf-8")


@pytest.mark.parametrize("ruta", ["Dockerfile", "interfaz/Dockerfile"])
def test_los_dos_Dockerfile_cumplen_las_siete_reglas(ruta, capsys):
    assert vd.ejecutar(str(RAIZ / ruta)) is True
    assert "7 de 7 reglas cumplidas" in capsys.readouterr().out


def test_la_interfaz_se_construye_solo_con_lo_que_hay_en_su_carpeta():
    ins = vd.instrucciones((RAIZ / "interfaz" / "Dockerfile").read_text(encoding="utf-8"))
    origenes = [resto.split()[0] for nombre, resto in ins if nombre == "COPY"]
    assert origenes == ["requirements.txt", "main.py"]
    assert all((RAIZ / "interfaz" / o).is_file() for o in origenes)
    comando = [resto for nombre, resto in ins if nombre == "CMD"][0]
    assert "interfaz.main:app" in comando and "0.0.0.0" in comando


def test_los_requisitos_de_la_interfaz_estan_fijados_y_coinciden_con_los_de_la_raiz():
    raiz = dict(ln.split("==") for ln in (RAIZ / "requirements.txt").read_text(encoding="utf-8").split() if "==" in ln)
    lineas = (RAIZ / "interfaz" / "requirements.txt").read_text(encoding="utf-8").split()
    assert lineas and all("==" in ln for ln in lineas)
    for linea in lineas:
        nombre, version = linea.split("==")
        assert raiz[nombre.lower()] == version, nombre
    assert {"fastapi", "uvicorn"} <= {ln.split("==")[0] for ln in lineas}


def test_la_interfaz_no_necesita_librerias_de_pruebas_ni_del_servicio():
    nombres = {ln.split("==")[0] for ln in (RAIZ / "interfaz" / "requirements.txt").read_text(encoding="utf-8").split()}
    assert not nombres & {"pytest", "chromadb", "langchain", "anthropic", "numpy"}


def test_el_indice_se_suma_con_un_archivo_aparte_y_no_va_en_la_composicion_base():
    adicional = yaml.safe_load((RAIZ / "compose.indice.yaml").read_text(encoding="utf-8"))
    assert set(adicional["services"]) == {"api"}
    api = adicional["services"]["api"]
    assert api["volumes"] == ["./vectorstore:/app/vectorstore:Z"]
    assert api["userns_mode"] == "keep-id:uid=10001,gid=10001"
    assert "volumes" not in SERVICIOS["api"] and "userns_mode" not in SERVICIOS["api"]


def test_la_variante_para_docker_no_usa_keep_id_y_exige_el_uid_y_el_gid_del_usuario():
    adicional = yaml.safe_load((RAIZ / "compose.indice.docker.yaml").read_text(encoding="utf-8"))
    assert set(adicional["services"]) == {"api"}
    api = adicional["services"]["api"]
    assert api["volumes"] == ["./vectorstore:/app/vectorstore"]
    assert "userns_mode" not in api
    assert re.fullmatch(r"\$\{INDICE_UID:\?[^}]+\}:\$\{INDICE_GID:\?[^}]+\}", api["user"])


def test_el_uid_del_indice_es_el_del_usuario_de_la_imagen():
    assert "--uid 10001" in (RAIZ / "Dockerfile").read_text(encoding="utf-8")


def test_los_archivos_de_la_composicion_no_estan_ignorados_por_git():
    import subprocess

    for ruta in ("compose.yaml", "compose.indice.yaml", "compose.indice.docker.yaml", "interfaz/main.py", "interfaz/Dockerfile", "interfaz/requirements.txt", "interfaz/.dockerignore", "verificar_stack.py"):
        r = subprocess.run(["git", "check-ignore", "-q", ruta], cwd=RAIZ)
        assert r.returncode != 0, f"{ruta} esta en .gitignore"


@pytest.mark.parametrize("ruta", ["Dockerfile", "interfaz/Dockerfile"])
def test_cada_imagen_escucha_en_el_puerto_interno_que_compose_publica_y_que_vigila_la_salud(ruta):
    texto = (RAIZ / ruta).read_text(encoding="utf-8")
    assert re.search(r'"--port",\s*"8000"', texto) and "EXPOSE 8000" in texto
    assert all(s["ports"][0].endswith(":8000") for s in SERVICIOS.values())
