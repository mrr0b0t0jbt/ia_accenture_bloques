"""Bloque 38: buscar_secretos.py encuentra secretos en archivos, en git y en una imagen sin imprimir ningun valor completo."""
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

import buscar_secretos as bs

RAIZ = Path(__file__).resolve().parents[2]
CANARIO = "CANARIO-B38-buscar-3f2a"
CLAVE_GOOGLE = "AIza" + "A" * 35  # se arma al vuelo para que este archivo no tenga un valor con forma de secreto
CLAVE_ANTHROPIC = "sk-ant-" + "B" * 30
ASIGNA = " = "  # el signo de asignacion se compone aparte por la misma razon


def _repo(tmp_path, monkeypatch, archivos, versionar=()):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for nombre, texto in archivos.items():
        ruta = tmp_path / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    if versionar:
        subprocess.run(["git", "add", *versionar], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _bueno(tmp_path, monkeypatch):
    return _repo(
        tmp_path,
        monkeypatch,
        {
            ".gitignore": ".env\n",
            ".env": f"GEMINI_API_KEY={CANARIO}\n",
            ".env.example": "GEMINI_API_KEY=\nCLAUDE_API_KEY=\nENTORNO=desarrollo\n",
            "app.py": "import os\n\n\ndef clave():\n    return os.environ['GEMINI_API_KEY']\n",
            "README.md": "Define GEMINI_API_KEY en tu archivo .env\n",
        },
        [".gitignore", ".env.example", "app.py", "README.md"],
    )


def _malo(tmp_path, monkeypatch):
    return _repo(
        tmp_path,
        monkeypatch,
        {
            ".env": f"GEMINI_API_KEY={CANARIO}\n",
            ".env.example": f"GEMINI_API_KEY={CANARIO}\n",
            "Dockerfile": f"FROM python:3.12-slim\nENV GEMINI_API_KEY={CANARIO}\n",
            "servicio/config.py": f'CLAVE = "{CLAVE_GOOGLE}"\nOTRA_KEY' + ASIGNA + f'"{CANARIO}"\n',
            "notas.md": f"TOKEN_API: {CANARIO}\n",
        },
        [".env", ".env.example", "Dockerfile", "servicio/config.py", "notas.md"],
    )


def _imagen_falsa(monkeypatch, entorno="", historial="", codigo_entorno=0, codigo_historial=0):
    llamadas = []

    def falso(*args):
        llamadas.append(args)
        if args[0] == "image":
            return codigo_entorno, entorno
        return codigo_historial, historial

    monkeypatch.setattr(bs, "docker_salida", falso)
    return llamadas


def test_ocultar_deja_tres_caracteres_y_asteriscos():
    assert bs.ocultar("CANARIO-B38") == "CAN***"
    assert bs.ocultar("ab") == "ab***"


@pytest.mark.parametrize(
    "linea, valor",
    [
        ("GEMINI_API_KEY=abcdef123", "abcdef123"),
        ("TOKEN_API: abcdef123", "abcdef123"),
        ("DB_PASSWORD=" + "'hunter2hunter'", "hunter2hunter"),
        ('CLAUDE_API_KEY: "valor-largo-1"', "valor-largo-1"),
        ("ENV GEMINI_API_KEY=abcdef123", "abcdef123"),
        ("GEMINI_API_KEY=abcdef", "abcdef"),
    ],
)
def test_la_asignacion_con_nombre_de_secreto_y_valor_se_detecta(linea, valor):
    m = bs.ASIGNACION.search(linea)
    assert m is not None and m.group(1) == valor


@pytest.mark.parametrize(
    "linea",
    [
        "GEMINI_API_KEY=",
        "GEMINI_API_KEY=${GEMINI_API_KEY}",
        "GEMINI_API_KEY=<tu clave>",
        "GEMINI_API_KEY={clave}",
        "GEMINI_API_KEY=abcde",
        "GEMINI_API_KEY==abcdef",
        "PATH=/usr/local/bin:/usr/bin",
        "monkey=banana1234",
        "monkeyKEY=abcdefgh",
        "ARG GEMINI_API_KEY",
        "ENTORNO=desarrollo",
    ],
)
def test_referencias_vacios_cortos_y_nombres_sin_forma_de_secreto_no_se_detectan(linea):
    assert bs.ASIGNACION.search(linea) is None


@pytest.mark.parametrize(
    "linea, detecta",
    [
        ("CLAVE_KEY" + ASIGNA + '"valorsecreto1"', True),
        ("CLAVE_KEY" + ASIGNA + "'valorsecreto1'", True),
        ("CLAVE_KEY" + ASIGNA + "valorsecreto1", False),
        ("CLAVE_KEY" + ASIGNA + "os.environ['GEMINI_API_KEY']", False),
        ("CLAVE_KEY" + ASIGNA + '"${GEMINI_API_KEY}"', False),
        ("CLAVE_KEY" + ASIGNA + '"corta"', False),
        ("TOKEN_API" + ASIGNA + '"valorsecreto1"', True),
        ("clave_key" + ASIGNA + '"valorsecreto1"', False),
    ],
)
def test_en_python_el_valor_debe_ir_entre_comillas(linea, detecta):
    assert (bs.ASIGNACION_PY.search(linea) is not None) is detecta


def test_las_claves_con_forma_de_google_y_de_anthropic_se_detectan():
    assert bs.CLAVE_GOOGLE.search(CLAVE_GOOGLE)
    assert bs.CLAVE_GOOGLE.search("AIza" + "A" * 34) is None
    assert bs.CLAVE_ANTHROPIC.search(CLAVE_ANTHROPIC)
    assert bs.CLAVE_ANTHROPIC.search("sk-ant-" + "B" * 20)
    assert bs.CLAVE_ANTHROPIC.search("sk-ant-" + "B" * 19) is None
    assert set(bs.CLAVES_CON_FORMA) == {bs.CLAVE_GOOGLE, bs.CLAVE_ANTHROPIC}


@pytest.mark.parametrize(
    "nombre, es_secreto",
    [("GEMINI_API_KEY", True), ("TOKEN_API", True), ("DB_PASSWORD", True), ("CLIENT_SECRET", True), ("ENTORNO", False), ("PATH", False), ("clave_key", False), ("GEMINI_API_KEYx", False)],
)
def test_nombre_secreto(nombre, es_secreto):
    assert (bs.NOMBRE_SECRETO.match(nombre) is not None) is es_secreto


def test_sec1_un_repositorio_sin_secretos_pasa_y_no_lee_el_env(tmp_path, monkeypatch, capsys):
    _bueno(tmp_path, monkeypatch)
    assert bs.archivos_limpios() == (True, "ningun valor con forma de secreto")
    assert CANARIO not in capsys.readouterr().out


def test_sec1_un_repositorio_con_cinco_fallos_los_cuenta_y_no_imprime_valores(tmp_path, monkeypatch):
    _malo(tmp_path, monkeypatch)
    ok, evidencia = bs.archivos_limpios()
    assert ok is False
    assert evidencia.startswith("5 hallazgos: ")
    assert evidencia.count("***") == 3
    assert ".env.example:1 valor CAN***" in evidencia
    assert "CANARIO" not in evidencia and "AIzaAAAA" not in evidencia
    hallazgos = bs.buscar_en_archivos()
    assert len(hallazgos) == 5
    assert all("CANARIO" not in h and CLAVE_GOOGLE not in h for h in hallazgos)
    assert "servicio/config.py:1 AIz***" in hallazgos


def test_sec1_detecta_la_clave_de_anthropic_sin_nombre(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, {"nota.md": f"pegue {CLAVE_ANTHROPIC} por error\n"}, ["nota.md"])
    assert bs.buscar_en_archivos() == ["nota.md:1 sk-***"]


def test_sec1_revisa_archivos_sin_versionar_pero_no_los_ignorados_por_git(tmp_path, monkeypatch):
    _repo(
        tmp_path,
        monkeypatch,
        {".gitignore": "privado.md\n", "privado.md": f"{CLAVE_GOOGLE}\n", "nuevo.md": f"{CLAVE_GOOGLE}\n"},
        [".gitignore"],
    )
    assert bs.buscar_en_archivos() == ["nuevo.md:1 AIz***"]


def test_sec1_no_revisa_el_env_ni_las_carpetas_excluidas(tmp_path, monkeypatch):
    _repo(
        tmp_path,
        monkeypatch,
        {".env": f"{CLAVE_GOOGLE}\n", "sub/.env": f"{CLAVE_GOOGLE}\n"},
        [".env", "sub/.env"],
    )
    assert bs.buscar_en_archivos() == []


@pytest.mark.parametrize("carpeta", [".venv", "node_modules", "__pycache__", ".worktrees", ".pytest_cache", "vectorstore"])
def test_sec1_no_revisa_las_carpetas_excluidas_a_ninguna_profundidad(tmp_path, monkeypatch, carpeta):
    archivos = {f"{carpeta}/a.txt": f"{CLAVE_GOOGLE}\n", f"sub/{carpeta}/b.txt": f"{CLAVE_GOOGLE}\n", "visible.txt": "nada\n"}
    _repo(tmp_path, monkeypatch, archivos, list(archivos))
    assert bs.buscar_en_archivos() == []


def test_sec1_salta_los_archivos_mas_grandes_que_el_limite(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, {"grande.md": f"{CLAVE_GOOGLE}\n", "chico.md": f"{CLAVE_GOOGLE}\n"}, ["grande.md", "chico.md"])
    monkeypatch.setattr(bs, "MAX_BYTES", len(f"{CLAVE_GOOGLE}\n"))
    assert sorted(bs.buscar_en_archivos()) == ["chico.md:1 AIz***", "grande.md:1 AIz***"]
    monkeypatch.setattr(bs, "MAX_BYTES", len(f"{CLAVE_GOOGLE}\n") - 1)
    assert bs.buscar_en_archivos() == []


def test_sec1_sin_git_recorre_la_carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    (tmp_path / "a.md").write_text(f"{CLAVE_GOOGLE}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert bs.git("rev-parse", "--git-dir")[0] != 0
    assert bs.buscar_en_archivos() == ["a.md:1 AIz***"]


def test_sec1_las_referencias_y_los_vacios_no_son_hallazgos(tmp_path, monkeypatch):
    _repo(
        tmp_path,
        monkeypatch,
        {
            "a.py": "clave = os.environ.get('GEMINI_API_KEY')\nOTRA_KEY" + ASIGNA + "os.environ['GEMINI_API_KEY']\n",
            "Dockerfile": "ARG GEMINI_API_KEY\nENV GEMINI_API_KEY=${GEMINI_API_KEY}\n",
            "c.yaml": "environment:\n  GEMINI_API_KEY: ${GEMINI_API_KEY:-}\n",
            "d.md": "GEMINI_API_KEY=<tu clave>\nGEMINI_API_KEY=\n",
        },
        ["a.py", "Dockerfile", "c.yaml", "d.md"],
    )
    assert bs.archivos_limpios()[0] is True


def test_sec2_el_env_ignorado_pasa_y_el_no_ignorado_falla(tmp_path, monkeypatch):
    carpeta = tmp_path / "con"
    carpeta.mkdir()
    _repo(carpeta, monkeypatch, {".gitignore": ".env\n"}, [".gitignore"])
    assert bs.env_ignorado() == (True, ".env figura en .gitignore")
    otra = tmp_path / "sin"
    otra.mkdir()
    _repo(otra, monkeypatch, {".gitignore": "__pycache__/\n"}, [".gitignore"])
    assert bs.env_ignorado()[0] is False


def test_sec3_el_env_versionado_falla_y_el_no_versionado_pasa(tmp_path, monkeypatch):
    versionado = tmp_path / "v"
    versionado.mkdir()
    _repo(versionado, monkeypatch, {".env": "ENTORNO=desarrollo\n"}, [".env"])
    assert bs.env_no_versionado()[0] is False
    libre = tmp_path / "l"
    libre.mkdir()
    _repo(libre, monkeypatch, {".env": "ENTORNO=desarrollo\n", ".gitignore": ".env\n"}, [".gitignore"])
    assert bs.env_no_versionado() == (True, "git no sigue el archivo .env")


def test_sec4_sin_env_example_falla(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, {})
    assert bs.ejemplo_sin_valores() == (False, "no existe .env.example")


@pytest.mark.parametrize(
    "texto, ok",
    [
        ("GEMINI_API_KEY=\nCLAUDE_API_KEY=\nENTORNO=desarrollo\n", True),
        ("# comentario sin secretos\nENTORNO=produccion\n", True),
        ("GEMINI_API_KEY=algo\n", False),
        ("CLAUDE_API_KEY=\nGEMINI_API_KEY=algo\n", False),
        ("GEMINI_API_KEY= \n", True),
        ("DB_PASSWORD=hunter2\n", False),
        ("mi_api_key=algo\n", False),
        ("Api_Key=algo\n", False),
        ("mi_api_key=\n", True),
        ("# nota: token=abc\n", True),
        ("api_key_prod=algo\n", False),
        ("# usar la api_key=algo\n", True),
        ("api_key de la cuenta=algo\n", True),
    ],
)
def test_sec4_el_ejemplo_solo_puede_traer_secretos_vacios(tmp_path, monkeypatch, texto, ok):
    _repo(tmp_path, monkeypatch, {".env.example": texto})
    resultado, evidencia = bs.ejemplo_sin_valores()
    assert resultado is ok
    assert "algo" not in evidencia and "hunter2" not in evidencia
    if not ok:
        assert evidencia.startswith("secretos con valor: [")


def test_sec4_nombra_las_variables_con_valor_sin_mostrar_el_valor(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, {".env.example": f"CLAUDE_API_KEY=\nGEMINI_API_KEY={CANARIO}\n"})
    assert bs.ejemplo_sin_valores() == (False, "secretos con valor: ['GEMINI_API_KEY']")


def test_sec5_sin_imagen_se_omite(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["buscar_secretos.py"])
    llamadas = _imagen_falsa(monkeypatch, entorno=f"GEMINI_API_KEY={CANARIO}")
    assert bs.imagen_limpia() == (None, "sin imagen indicada: SEC-5 omitida, pasa el nombre de la imagen para revisarla")
    assert llamadas == []


def test_sec5_una_imagen_limpia_pasa_y_pide_inspect_e_historial(monkeypatch):
    llamadas = _imagen_falsa(monkeypatch, entorno="PATH=/usr/bin\nLANG=C.UTF-8", historial="RUN pip install -r requirements.txt")
    assert bs.imagen_limpia("asistente:0.3") == (True, "asistente:0.3 no guarda valores de secretos")
    assert llamadas == [
        ("image", "inspect", "-f", "{{range .Config.Env}}{{println .}}{{end}}", "asistente:0.3"),
        ("history", "--no-trunc", "--format", "{{.CreatedBy}}", "asistente:0.3"),
    ]


def test_sec5_la_imagen_se_toma_del_primer_argumento(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["buscar_secretos.py", "otra:9"])
    llamadas = _imagen_falsa(monkeypatch)
    assert bs.imagen_limpia() == (True, "otra:9 no guarda valores de secretos")
    assert llamadas[0][-1] == "otra:9" and llamadas[1][-1] == "otra:9"


def test_sec5_un_valor_en_el_entorno_o_en_el_historial_falla_y_se_cuenta_sin_mostrarlo(monkeypatch):
    _imagen_falsa(
        monkeypatch,
        entorno=f"PATH=/usr/bin\nGEMINI_API_KEY={CANARIO}",
        historial=f"|1 GEMINI_API_KEY={CANARIO} /bin/sh -c pip install\nENV GEMINI_API_KEY={CANARIO}",
    )
    ok, evidencia = bs.imagen_limpia("fuga:env")
    assert ok is False
    assert evidencia == "fuga:env guarda 3 valores"
    assert "CANARIO" not in evidencia


@pytest.mark.parametrize(
    "entorno, historial",
    [
        (f"GEMINI_API_KEY={CANARIO}", ""),
        ("", f"|1 GEMINI_API_KEY={CANARIO} /bin/sh -c pip install"),
    ],
)
def test_sec5_basta_el_entorno_o_basta_el_historial(monkeypatch, entorno, historial):
    _imagen_falsa(monkeypatch, entorno=entorno, historial=historial)
    assert bs.imagen_limpia("x:1") == (False, "x:1 guarda 1 valores")


def test_sec5_las_referencias_sin_expandir_del_historial_no_cuentan(monkeypatch):
    _imagen_falsa(monkeypatch, historial="ENV GEMINI_API_KEY=${GEMINI_API_KEY}\nARG GEMINI_API_KEY")
    assert bs.imagen_limpia("x:1")[0] is True


def test_sec5_la_huella_publica_de_la_imagen_base_no_cuenta(monkeypatch):
    huella = "7169605F62C751356D054A26A821E680E5FA6305"
    _imagen_falsa(monkeypatch, entorno=f"GPG_KEY={huella}\nPYTHON_VERSION=3.12.15", historial=f"ENV GPG_KEY={huella}")
    assert bs.imagen_limpia("python:3.12-slim")[0] is True
    assert bs.PUBLICOS_IMAGEN_BASE == ("GPG_KEY",)


def test_sec5_la_excepcion_es_solo_para_gpg_key(monkeypatch):
    _imagen_falsa(monkeypatch, entorno=f"GPG_KEY={CANARIO}\nOTRA_KEY={CANARIO}")
    assert bs.imagen_limpia("x:1") == (False, "x:1 guarda 1 valores")


@pytest.mark.parametrize("nombre", ["GPG_KEY_OTRA", "GPG_KEY_PASSPHRASE", "MY_GPG_KEY", "GPG_KEYS"])
def test_sec5_la_excepcion_es_por_nombre_exacto_y_no_por_prefijo(monkeypatch, nombre):
    _imagen_falsa(monkeypatch, entorno=f"{nombre}={CANARIO}", historial=f"|1 {nombre}={CANARIO} /bin/sh -c pip install")
    assert bs.imagen_limpia("x:1") == (False, "x:1 guarda 2 valores")


def test_sec5_la_exencion_vale_tambien_en_una_linea_de_historial_con_prefijo(monkeypatch):
    huella = "7169605F62C751356D054A26A821E680E5FA6305"
    _imagen_falsa(monkeypatch, historial=f"|1 GPG_KEY={huella} /bin/sh -c pip install")
    assert bs.imagen_limpia("x:1")[0] is True


@pytest.mark.parametrize("nombre", ["mi_api_key", "Api_Key", "my_token", "db_password", "client_secret", "gpg_key", "my_token_value"])
def test_sec5_un_nombre_en_minusculas_o_mixto_tambien_cuenta(monkeypatch, nombre):
    _imagen_falsa(monkeypatch, entorno=f"{nombre}={CANARIO}", historial=f"|1 {nombre}={CANARIO} /bin/sh -c pip install")
    assert bs.imagen_limpia("x:1") == (False, "x:1 guarda 2 valores")


@pytest.mark.parametrize(
    "entorno",
    ["python_version=3.12.15", "lang=C.UTF-8", "PYTHON_SHA256=" + "0" * 64, "mi_api_key=${MI_API_KEY}", "mi_api_key=corto", "mi_api_key="],
)
def test_sec5_los_nombres_sin_forma_de_secreto_y_los_valores_vacios_cortos_o_referencias_no_cuentan(monkeypatch, entorno):
    _imagen_falsa(monkeypatch, entorno=entorno)
    assert bs.imagen_limpia("x:1")[0] is True


def test_sec5_tambien_se_detecta_la_forma_con_dos_puntos(monkeypatch):
    _imagen_falsa(monkeypatch, entorno=f"token_api: {CANARIO}")
    assert bs.imagen_limpia("x:1") == (False, "x:1 guarda 1 valores")


def test_sec5_la_exencion_de_gpg_key_distingue_mayusculas(monkeypatch):
    huella = "7169605F62C751356D054A26A821E680E5FA6305"
    _imagen_falsa(monkeypatch, entorno=f"GPG_KEY={huella}")
    assert bs.imagen_limpia("x:1")[0] is True
    _imagen_falsa(monkeypatch, entorno=f"Gpg_Key={huella}")
    assert bs.imagen_limpia("x:1")[0] is False


@pytest.mark.parametrize("codigo_entorno, codigo_historial", [(1, 0), (0, 1), (125, 125)])
def test_sec5_una_imagen_que_no_se_puede_inspeccionar_falla(monkeypatch, codigo_entorno, codigo_historial):
    _imagen_falsa(monkeypatch, codigo_entorno=codigo_entorno, codigo_historial=codigo_historial)
    assert bs.imagen_limpia("no-existe:0") == (False, "no se pudo inspeccionar no-existe:0")


def test_el_binario_es_docker_salvo_que_DOCKER_BIN_diga_otro(monkeypatch):
    monkeypatch.delenv("DOCKER_BIN", raising=False)
    assert bs.binario() == "docker"
    monkeypatch.setenv("DOCKER_BIN", "/usr/sbin/podman")
    assert bs.binario() == "/usr/sbin/podman"


def test_docker_salida_usa_el_binario_elegido_y_devuelve_codigo_y_salida_sin_espacios(monkeypatch):
    pedidos = []

    def falso(comando, **opciones):
        pedidos.append((comando, opciones))
        return subprocess.CompletedProcess(comando, 3, stdout="  hola\n", stderr="")

    monkeypatch.setenv("DOCKER_BIN", "/usr/sbin/podman")
    monkeypatch.setattr(subprocess, "run", falso)
    assert bs.docker_salida("history", "x") == (3, "hola")
    assert pedidos[0][0] == ["/usr/sbin/podman", "history", "x"]
    assert pedidos[0][1]["capture_output"] is True and pedidos[0][1]["text"] is True


def test_las_cinco_comprobaciones_conservan_sus_ids_de_la_clase():
    assert [c[0] for c in bs.COMPROBACIONES] == ["SEC-1", "SEC-2", "SEC-3", "SEC-4", "SEC-5"]


def test_ejecutar_imprime_cada_resultado_y_el_total(monkeypatch, capsys):
    monkeypatch.setattr(
        bs,
        "COMPROBACIONES",
        [("SEC-1", "uno", lambda: (True, "bien")), ("SEC-2", "dos", lambda: (False, "mal")), ("SEC-3", "tres", lambda: 1 / 0)],
    )
    assert bs.ejecutar() is False
    salida = capsys.readouterr().out
    assert "PASA  SEC-1 uno -> bien" in salida
    assert "FALLA SEC-2 dos -> mal" in salida
    assert "FALLA SEC-3 tres -> error: ZeroDivisionError" in salida
    assert "1 de 3 comprobaciones cumplidas" in salida


def test_ejecutar_una_comprobacion_omitida_no_falla_ni_cuenta_como_cumplida(monkeypatch, capsys):
    monkeypatch.setattr(bs, "COMPROBACIONES", [("SEC-1", "uno", lambda: (True, "bien")), ("SEC-2", "dos", lambda: (None, "nada"))])
    assert bs.ejecutar() is True
    salida = capsys.readouterr().out
    assert "PASA  SEC-1 uno -> bien" in salida
    assert "OMITE SEC-2 dos -> nada" in salida
    assert "1 de 2 comprobaciones cumplidas (1 omitida, sin revisar)" in salida


def test_ejecutar_cuenta_las_omitidas_en_plural_y_una_falla_sigue_fallando(monkeypatch, capsys):
    monkeypatch.setattr(
        bs,
        "COMPROBACIONES",
        [("SEC-1", "uno", lambda: (None, "a")), ("SEC-2", "dos", lambda: (None, "b")), ("SEC-3", "tres", lambda: (False, "mal"))],
    )
    assert bs.ejecutar() is False
    assert "0 de 3 comprobaciones cumplidas (2 omitidas, sin revisar)" in capsys.readouterr().out


def test_ejecutar_con_imagen_cumple_las_cinco_y_no_omite_nada(tmp_path, monkeypatch, capsys):
    _bueno(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["buscar_secretos.py", "x:1"])
    _imagen_falsa(monkeypatch, entorno="PATH=/usr/bin", historial="RUN pip install")
    assert bs.ejecutar() is True
    salida = capsys.readouterr().out
    assert "PASA  SEC-5 imagen sin secretos -> x:1 no guarda valores de secretos" in salida
    assert "5 de 5 comprobaciones cumplidas" in salida
    assert "omitida" not in salida and "OMITE" not in salida


def test_el_script_sale_con_0_en_un_repositorio_limpio_y_no_imprime_la_clave(tmp_path, monkeypatch, capsys):
    _bueno(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["buscar_secretos.py"])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "buscar_secretos.py"), run_name="__main__")
    assert salida.value.code == 0
    texto = capsys.readouterr().out
    assert "4 de 5 comprobaciones cumplidas (1 omitida, sin revisar)" in texto
    assert "OMITE SEC-5" in texto
    assert CANARIO not in texto


def test_el_script_sale_con_1_si_falla_alguna_y_no_imprime_valores(tmp_path, monkeypatch, capsys):
    _malo(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["buscar_secretos.py"])
    with pytest.raises(SystemExit) as salida:
        runpy.run_path(str(RAIZ / "buscar_secretos.py"), run_name="__main__")
    assert salida.value.code == 1
    texto = capsys.readouterr().out
    assert "0 de 5 comprobaciones cumplidas (1 omitida, sin revisar)" in texto
    assert "FALLA SEC-1" in texto and "FALLA SEC-2" in texto and "FALLA SEC-3" in texto and "FALLA SEC-4" in texto
    assert "CANARIO" not in texto and CLAVE_GOOGLE not in texto


def test_el_propio_repositorio_no_tiene_valores_con_forma_de_secreto(monkeypatch):
    monkeypatch.chdir(RAIZ)
    assert bs.buscar_en_archivos() == []


def test_los_nombres_en_minusculas_se_reconocen_en_el_entorno_pero_no_en_los_archivos(tmp_path, monkeypatch):
    assert bs.NOMBRE_ENTORNO_SECRETO.match("mi_api_key") is not None
    assert bs.NOMBRE_SECRETO.match("mi_api_key") is None
    codigo = 'cadena = Config(input_messages_key="entrada", history_messages_key="chat_history")\n'
    _repo(tmp_path, monkeypatch, {"agente.py": codigo, "nota.md": "no es un secreto: usa la clave de tu cuenta\n"}, ["agente.py", "nota.md"])
    assert bs.buscar_en_archivos() == []
