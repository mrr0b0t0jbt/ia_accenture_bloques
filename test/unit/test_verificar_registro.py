"""Bloque 41: verificar_registro.py detecta los problemas de un registro de ejecucion y pasa con uno sano (sin red, sin git real)."""
import pytest

import registrar_ejecucion as rg
import verificar_registro as vr

CANARIO = "PRUEBA_" + "KEY=" + "CANARIO-c30-7f3a9d2e11b84c05"
CATEGORIAS = ["frecuente", "variante", "compuesta", "fuera de alcance", "sin mezcla", "error esperado", "control"]


def escenarios(n=14):
    return [{"id": f"E-{i:02d}"} for i in range(1, n + 1)]


def filas_de_escenarios(n=14, fallan=()):
    return "\n".join(
        f"| E-{i:02d} | {CATEGORIAS[i % 7]} | {'falta x' if f'E-{i:02d}' in fallan else 'pasa'} |" for i in range(1, n + 1)
    )


def registro(
    commit="abc1234 (sin cambios)",
    cumplidos=14,
    total=14,
    fallan_pruebas=0,
    modo="simulado",
    observado="Las 14 respuestas llegaron en el primer intento y la segunda corrida dio lo mismo.",
    no_probado="La recuperación y el modelo estaban simulados: no demuestra cómo se comporta el modelo real.",
    siguiente="Repetir la ejecución con el índice real y el modelo real, con un tope de costo aprobado.",
    tabla=None,
):
    tabla = tabla if tabla is not None else filas_de_escenarios(total)
    return f"""# Registro de ejecución

{vr.INICIO}
## Ejecución

| Campo | Valor |
|---|---|
| Commit del código | {commit} |

## Componentes

| Componente | Modo | Detalle |
|---|---|---|
| Interfaz web | real | contenedor |
| API | real | contenedor |
| Recuperación | {modo} | detalle |
| Modelo | {modo} | detalle |

## Resultados

- Escenarios: {cumplidos} de {total} cumplidos (por la interfaz).
- Pruebas automáticas: 2316 pasan, {fallan_pruebas} fallan, 0 omitidas.

| Escenario | Categoría | Resultado |
|---|---|---|
{tabla}
{vr.FIN}

## Qué se observó

{observado}

## Qué no se probó

{no_probado}

## Siguiente paso

{siguiente}
"""


class GitFalso:
    """Sustituye vr.git: el commit existe y no cambió nada, salvo lo que cada prueba pida."""

    def __init__(self, existe=True, cambios="", versionados=""):
        self.existe, self.cambios, self.versionados = existe, cambios, versionados

    def __call__(self, *args):
        if args[0] == "cat-file":
            return (0 if self.existe else 128), ""
        if args[0] == "diff":
            return 0, self.cambios
        if args[0] == "ls-files":
            return 0, self.versionados
        return 1, ""


@pytest.fixture
def sano(monkeypatch, tmp_path):
    monkeypatch.setattr(vr, "ESCENARIOS", escenarios())
    monkeypatch.setattr(vr, "git", GitFalso())
    ruta = tmp_path / "registro_ejecucion.md"
    ruta.write_text(registro(), encoding="utf-8")
    monkeypatch.setattr(vr, "REGISTRO", ruta)
    return ruta


def correr(capsys):
    ok = vr.ejecutar()
    lineas = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith(("PASA", "FALLA"))]
    return ok, lineas


def estados(lineas):
    return [ln.split()[0] for ln in lineas]


# --- el ejecutor ---


def test_un_registro_sano_cumple_las_seis(sano, capsys):
    ok, lineas = correr(capsys)
    assert ok is True
    assert estados(lineas) == ["PASA"] * 6
    assert "abc1234 sigue siendo el código actual" in lineas[2]
    assert "14 de 14; 2316 pruebas pasan" in lineas[3]
    assert "Recuperación, Modelo: simulado, declarado en el registro" in lineas[4]


def test_sin_archivo_falla_reg_1_y_nombra_el_archivo(sano, capsys):
    sano.unlink()
    ok, lineas = correr(capsys)
    assert ok is False
    assert len(lineas) == 1 and "FALLA REG-1 no existe" in lineas[0]


def test_una_excepcion_dentro_de_una_comprobacion_no_detiene_a_las_demas(sano, monkeypatch, capsys):
    def rota(texto):
        raise RuntimeError("boom")

    monkeypatch.setattr(vr, "COMPROBACIONES", [("REG-1", "rota", rota), ("REG-2", "sana", vr.manual_completo)])
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["FALLA", "PASA"]
    assert "error: RuntimeError" in lineas[0]


def test_hay_seis_comprobaciones_con_los_identificadores_de_la_leccion():
    assert [c[0] for c in vr.COMPROBACIONES] == [f"REG-{n}" for n in range(1, 7)]


# --- REG-1 y REG-2 ---


def test_reg_1_sin_marcas(sano, capsys):
    sano.write_text(registro().replace(vr.INICIO, ""), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "faltan las marcas AUTO:INICIO / AUTO:FIN" in lineas[0]


def test_reg_1_sin_una_seccion(sano, capsys):
    sano.write_text(registro().replace("## Siguiente paso", "## Otra cosa"), encoding="utf-8")
    _, lineas = correr(capsys)
    assert lineas[0].startswith("FALLA REG-1") and "Siguiente paso" in lineas[0]


def test_reg_2_con_la_marca_por_completar(sano, capsys):
    sano.write_text(registro(observado="[COMPLETAR] Lo que viste", siguiente="[COMPLETAR] Una acción"), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "FALLA", "PASA", "PASA", "PASA", "PASA"]
    assert "'Qué se observó' sigue sin completar; 'Siguiente paso' sigue sin completar" in lineas[1]


def test_reg_2_con_una_seccion_demasiado_breve(sano, capsys):
    sano.write_text(registro(observado="Todo funcionó bien."), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "'Qué se observó' es demasiado breve" in lineas[1]


def test_reg_2_acepta_exactamente_el_minimo_de_caracteres():
    texto = registro(observado="x" * vr.MINIMO_CARACTERES)
    assert vr.manual_completo(texto)[0] is True
    assert vr.manual_completo(registro(observado="x" * (vr.MINIMO_CARACTERES - 1)))[0] is False


def test_la_ultima_seccion_se_lee_hasta_el_final_del_archivo():
    assert vr.seccion(registro(siguiente="Una sola acción concreta."), "Siguiente paso") == "Una sola acción concreta."
    assert vr.seccion("sin secciones", "Siguiente paso") is None


# --- REG-3 ---


def test_reg_3_sin_commit_en_el_registro(sano, capsys):
    sano.write_text(registro().replace("| Commit del código | abc1234 (sin cambios) |", ""), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "el registro no trae un commit del código" in lineas[2]


def test_reg_3_se_ejecuto_con_cambios_sin_confirmar(sano, capsys):
    sano.write_text(registro(commit="abc1234 (con cambios sin confirmar)"), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "FALLA", "PASA", "PASA", "PASA"]
    assert "se ejecutó con cambios sin confirmar" in lineas[2]


def test_reg_3_commit_inexistente(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "git", GitFalso(existe=False))
    _, lineas = correr(capsys)
    assert "el commit abc1234 no existe en este repositorio" in lineas[2]


def test_reg_3_el_codigo_cambio_despues_y_nombra_el_archivo(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "git", GitFalso(cambios="docs/registro_ejecucion.md\nservicio/main.py"))
    ok, lineas = correr(capsys)
    assert ok is False
    assert "el código cambió después de abc1234: ['servicio/main.py']" in lineas[2]


def test_reg_3_acepta_que_solo_cambie_la_documentacion(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "git", GitFalso(cambios="docs/registro_ejecucion.md\nREADME.md\ndocs/guia_por_bloques.md"))
    ok, lineas = correr(capsys)
    assert ok is True and "sigue siendo el código actual" in lineas[2]


@pytest.mark.parametrize(
    "ruta,es_codigo",
    [
        ("docs/registro_ejecucion.md", False),
        ("README.md", False),
        ("interfaz/README.md", False),
        ("servicio/main.py", True),
        ("escenarios.py", True),
        ("compose.yaml", True),
        ("compose.simulado.yaml", True),
        ("Dockerfile", True),
        ("test/unit/test_x.py", True),
    ],
)
def test_que_cuenta_como_codigo(ruta, es_codigo):
    assert vr.es_de_codigo(ruta) is es_codigo


def test_reg_3_solo_nombra_los_tres_primeros_archivos_de_codigo(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "git", GitFalso(cambios="a.py\nb.py\nc.py\nd.py"))
    _, lineas = correr(capsys)
    assert "['a.py', 'b.py', 'c.py']" in lineas[2] and "d.py" not in lineas[2]


# --- REG-4 ---


def test_reg_4_la_tabla_suma_otra_cifra(sano, capsys):
    sano.write_text(registro(tabla=filas_de_escenarios(14, fallan=("E-05",))), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "PASA", "FALLA", "PASA", "PASA"]
    assert "la tabla suma 13 de 14, la cifra dice 14 de 14" in lineas[3]


def test_reg_4_escenarios_distintos_de_escenarios_py(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "ESCENARIOS", escenarios(12))
    _, lineas = correr(capsys)
    assert "dice 14 escenarios y escenarios.py tiene 12" in lineas[3]


def test_reg_4_hay_pruebas_que_fallan(sano, capsys):
    sano.write_text(registro(fallan_pruebas=2), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "hay 2 pruebas que fallan" in lineas[3]


def test_reg_4_sin_cifras(sano, capsys):
    sano.write_text(registro().replace("- Escenarios: 14 de 14 cumplidos (por la interfaz).", ""), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "faltan las cifras de escenarios o de pruebas" in lineas[3]


def test_reg_4_acepta_la_linea_de_pruebas_con_omitidas():
    assert vr.PRUEBAS.search("- Pruebas automáticas: 2316 pasan, 0 fallan, 3 omitidas.").groups() == ("2316", "0")


# --- REG-5 ---


def test_reg_5_sin_piezas_simuladas_no_exige_nada(sano, capsys):
    sano.write_text(registro(modo="real", no_probado="No se probó con más de un usuario a la vez ni con otro navegador."), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is True and "no se usó ninguna pieza simulada" in lineas[4]


def test_reg_5_piezas_simuladas_sin_declarar(sano, capsys):
    sano.write_text(registro(no_probado="No se probó con más de un usuario a la vez ni con otro navegador."), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "PASA", "PASA", "FALLA", "PASA"]
    assert "['Recuperación', 'Modelo', \"la palabra 'simulado'\"]" in lineas[4]


def test_reg_5_nombra_las_piezas_pero_no_dice_simulado(sano, capsys):
    sano.write_text(registro(no_probado="La recuperación y el modelo no se probaron con claves reales."), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "la palabra 'simulado'" in lineas[4] and "Recuperación" not in lineas[4]


def test_reg_5_dice_simulado_pero_no_nombra_una_de_las_piezas(sano, capsys):
    sano.write_text(registro(no_probado="El modelo estaba simulado y no demuestra nada sobre Claude."), encoding="utf-8")
    _, lineas = correr(capsys)
    assert "['Recuperación']" in lineas[4]


def test_reg_5_solo_mira_la_seccion_que_no_se_probo(sano, capsys):
    texto = registro(no_probado="No se probó con más de un usuario a la vez ni con otro navegador.", siguiente="Probar la recuperación y el modelo simulados con otros datos.")
    sano.write_text(texto, encoding="utf-8")
    _, lineas = correr(capsys)
    assert lineas[4].startswith("FALLA REG-5")


# --- REG-6 ---


def test_reg_6_un_valor_con_forma_de_secreto(sano, capsys):
    sano.write_text(registro(siguiente=f"Repetir la ejecución con {CANARIO} y comparar los resultados."), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is False
    assert estados(lineas) == ["PASA", "PASA", "PASA", "PASA", "PASA", "FALLA"]
    assert "el registro tiene forma de secreto" in lineas[5]
    assert "CANARIO" not in lineas[5]


def test_reg_6_el_env_versionado(sano, monkeypatch, capsys):
    monkeypatch.setattr(vr, "git", GitFalso(versionados=".env"))
    _, lineas = correr(capsys)
    assert ".env está en el repositorio" in lineas[5]


def test_reg_6_nombrar_la_variable_sin_su_valor_no_es_un_secreto(sano, capsys):
    sano.write_text(registro(siguiente="Definir CLAUDE_API_KEY en el entorno y repetir la ejecución con el modelo real."), encoding="utf-8")
    ok, lineas = correr(capsys)
    assert ok is True


# --- el generador y el verificador hablan el mismo formato ---


def test_lo_que_genera_registrar_ejecucion_cumple_la_estructura_y_las_cifras_del_verificador(monkeypatch):
    import ejecutar_escenarios as ee

    resultados = [
        {"id": f"E-{n:02d}", "categoria": CATEGORIAS[n % 7], "estado": 200, "ms": 1, "motivos": [], "cuerpo": "", "descripcion": "d"}
        for n in range(1, 15)
    ]
    monkeypatch.setattr(ee, "correr", lambda destino="interfaz": resultados)
    monkeypatch.setattr(rg, "pruebas", lambda: (2316, 0, 0))
    monkeypatch.setattr(rg, "commit_del_codigo", lambda: "abc1234 (sin cambios)")
    monkeypatch.setattr(rg, "servicios", lambda: [])
    monkeypatch.setattr(rg, "comando_de_la_api", lambda: "uvicorn servicio.simulado:app")
    monkeypatch.setattr(vr, "ESCENARIOS", escenarios())
    manual = (
        "\n\n## Qué se observó\n\nLas 14 respuestas llegaron en el primer intento y se repitieron.\n\n"
        "## Qué no se probó\n\nLa recuperación y el modelo estaban simulados, sin modelo real.\n\n"
        "## Siguiente paso\n\nRepetir la ejecución con el índice real y el modelo real.\n"
    )
    texto = rg.armar(rg.zona_automatica(), f"{rg.INICIO}\nviejo\n{rg.FIN}{manual}")
    assert vr.estructura(texto)[0] is True
    assert vr.manual_completo(texto)[0] is True
    assert vr.COMMIT.search(texto).group(1) == "abc1234"
    assert vr.cifras_coherentes(texto) == (True, "14 de 14; 2316 pruebas pasan")
    assert vr.simulaciones_declaradas(texto)[0] is True


def test_el_registro_vacio_que_arma_el_generador_falla_reg_2_hasta_que_se_escriba():
    texto = rg.armar("ZONA", "")
    assert vr.estructura(texto)[0] is True
    assert vr.manual_completo(texto)[0] is False
