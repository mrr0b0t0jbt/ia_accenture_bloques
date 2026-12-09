"""Bloque 41: registrar_ejecucion.py arma el registro con hechos medidos, conserva lo manual y se niega a escribir (sin red, sin Docker)."""
import json
from pathlib import Path

import httpx2
import pytest

import ejecutar_escenarios as ee
import registrar_ejecucion as rg
import verificar_ejecucion as ve

RAIZ = Path(__file__).resolve().parents[2]
CANARIO = "PRUEBA_" + "KEY=" + "CANARIO-c30-7f3a9d2e11b84c05"
MANUAL = "\n\n## Qué se observó\n\nTexto escrito a mano.\n\n## Qué no se probó\n\nOtro texto.\n\n## Siguiente paso\n\nUna acción.\n"


def resultado(id_, motivos=()):
    return {"id": id_, "categoria": "frecuente", "estado": 200, "ms": 1, "motivos": list(motivos), "cuerpo": "", "descripcion": "d"}


@pytest.fixture
def entorno(monkeypatch, tmp_path):
    """Todo lo que toca el mundo exterior sustituido: git, Compose, pytest, escenarios y la bitácora."""
    bitacora = tmp_path / "bitacora.md"
    bitacora.write_text("| Iteración | x |\n|---|---|\n| 1 | a | conservar |\n| 2 | b | descartar |\n", encoding="utf-8")
    monkeypatch.setattr(rg, "BITACORA", bitacora)
    monkeypatch.setattr(rg, "REGISTRO", tmp_path / "docs" / "registro_ejecucion.md")
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(ee, "correr", lambda destino="interfaz": [resultado("E-01"), resultado("E-02", ["falta 'x'"])])
    monkeypatch.setattr(rg, "pruebas", lambda: (10, 0, 1))
    monkeypatch.setattr(rg, "commit_del_codigo", lambda: "abc1234 (sin cambios)")
    monkeypatch.setattr(rg, "servicios", lambda: [{"Image": "api:0.3", "Health": "healthy"}])
    monkeypatch.setattr(rg, "comando_de_la_api", lambda: "uvicorn servicio.simulado:app --port 8000")
    return tmp_path


def comando_falso(respuestas, vistos=None):
    """Sustituye rg.comando: devuelve la respuesta cuyo primer argumento distintivo coincide."""

    def falso(*args):
        if vistos is not None:
            vistos.append(args)
        for clave, valor in respuestas.items():
            if clave in args:
                return valor
        return 1, "no previsto"

    return falso


# --- armar: lo manual se conserva ---


def test_armar_sin_archivo_previo_crea_las_marcas_y_las_tres_secciones_por_completar():
    texto = rg.armar("ZONA", "")
    assert texto.startswith("# Registro de ejecución\n")
    assert f"{rg.INICIO}\nZONA\n{rg.FIN}" in texto
    for seccion in ("Qué se observó", "Qué no se probó", "Siguiente paso"):
        assert f"## {seccion}" in texto
    assert texto.count("[COMPLETAR]") == 3


def test_armar_reemplaza_solo_la_zona_y_conserva_lo_de_antes_y_lo_de_despues():
    previo = f"# Titulo mio\n\nnota previa\n{rg.INICIO}\nZONA VIEJA\n{rg.FIN}{MANUAL}"
    texto = rg.armar("ZONA NUEVA", previo)
    assert "ZONA VIEJA" not in texto
    assert texto == f"# Titulo mio\n\nnota previa\n{rg.INICIO}\nZONA NUEVA\n{rg.FIN}{MANUAL}"


def test_armar_es_idempotente_con_la_misma_zona():
    uno = rg.armar("ZONA", "")
    assert rg.armar("ZONA", uno) == uno


def test_armar_con_un_previo_sin_marcas_no_lo_conserva_y_crea_uno_nuevo():
    texto = rg.armar("ZONA", "texto sin marcas\n")
    assert "texto sin marcas" not in texto
    assert rg.INICIO in texto and rg.FIN in texto


def test_armar_con_solo_una_marca_crea_uno_nuevo():
    texto = rg.armar("ZONA", f"algo\n{rg.INICIO}\nsin fin\n")
    assert texto.count(rg.INICIO) == 1 and "sin fin" not in texto


# --- secretos ---


def test_un_valor_con_forma_de_secreto_se_detecta():
    assert rg.con_forma_de_secreto(f"texto\n{CANARIO}\n") is True


def test_una_clave_de_google_se_detecta():
    assert rg.con_forma_de_secreto("AIza" + "A" * 35) is True


def test_un_nombre_sin_valor_no_es_un_secreto():
    assert rg.con_forma_de_secreto("La variable CLAUDE_API_KEY no se imprime.") is False


# --- git ---


def test_commit_sin_cambios(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"rev-parse": (0, "abc1234"), "status": (0, "")}))
    assert rg.commit_del_codigo() == "abc1234 (sin cambios)"


def test_commit_con_cambios_sin_confirmar(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"rev-parse": (0, "abc1234"), "status": (0, " M servicio/main.py")}))
    assert rg.commit_del_codigo() == "abc1234 (con cambios sin confirmar)"


def test_sin_repositorio_git(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"rev-parse": (128, "fatal: not a git repository")}))
    assert rg.commit_del_codigo() == "sin repositorio git"


def test_el_estado_de_git_excluye_el_propio_registro(monkeypatch):
    vistos = []
    monkeypatch.setattr(rg, "comando", comando_falso({"rev-parse": (0, "abc1234"), "status": (0, "")}, vistos))
    rg.commit_del_codigo()
    estado = next(a for a in vistos if "status" in a)
    assert f":!{rg.REGISTRO}" in estado


# --- Compose ---


FILA_API = {"Service": "api", "Image": "docker.io/x/api:0.3", "Health": "healthy", "State": "running"}
FILA_INTERFAZ = {"Service": "interfaz", "Image": "docker.io/x/interfaz:0.1", "Health": "", "State": "running"}


def test_servicios_lee_una_lista_json(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"ps": (0, json.dumps([FILA_API, FILA_INTERFAZ]))}))
    assert [f["Service"] for f in rg.servicios()] == ["api", "interfaz"]


def test_servicios_lee_un_objeto_json_por_linea(monkeypatch):
    texto = json.dumps(FILA_API) + "\n" + json.dumps(FILA_INTERFAZ)
    monkeypatch.setattr(rg, "comando", comando_falso({"ps": (0, texto)}))
    assert [f["Service"] for f in rg.servicios()] == ["api", "interfaz"]


def test_servicios_con_un_solo_objeto(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"ps": (0, json.dumps(FILA_API))}))
    assert [f["Service"] for f in rg.servicios()] == ["api"]


@pytest.mark.parametrize("respuesta", [(1, "error"), (0, "")])
def test_servicios_sin_composicion_devuelve_vacio(monkeypatch, respuesta):
    monkeypatch.setattr(rg, "comando", comando_falso({"ps": respuesta}))
    assert rg.servicios() == []


def test_imagenes_usa_la_salud_y_si_no_hay_el_estado():
    assert rg.imagenes([FILA_API, FILA_INTERFAZ]) == "docker.io/x/api:0.3 (healthy), docker.io/x/interfaz:0.1 (running)"


def test_imagenes_sin_servicios_es_texto_vacio():
    assert rg.imagenes([]) == ""


def test_comando_de_la_api_une_los_argumentos_del_contenedor(monkeypatch):
    respuestas = {"ps": (0, "abc123"), "inspect": (0, '["uvicorn","servicio.simulado:app","--port","8000"]')}
    monkeypatch.setattr(rg, "comando", comando_falso(respuestas))
    assert rg.comando_de_la_api() == "uvicorn servicio.simulado:app --port 8000"


@pytest.mark.parametrize(
    "respuestas",
    [
        {"ps": (1, "error"), "inspect": (0, '["uvicorn"]')},
        {"ps": (0, ""), "inspect": (0, '["uvicorn"]')},
        {"ps": (0, "abc123"), "inspect": (1, "no such container")},
        {"ps": (0, "abc123"), "inspect": (1, '["uvicorn","servicio.simulado:app"]')},
        {"ps": (0, "abc123"), "inspect": (0, "no es json")},
    ],
)
def test_comando_de_la_api_sin_contenedor_o_con_respuesta_rota_es_none(monkeypatch, respuestas):
    monkeypatch.setattr(rg, "comando", comando_falso(respuestas))
    assert rg.comando_de_la_api() is None


def test_comando_de_la_api_con_json_null_es_texto_vacio_y_no_falla(monkeypatch):
    monkeypatch.setattr(rg, "comando", comando_falso({"ps": (0, "abc123"), "inspect": (0, "null")}))
    assert rg.comando_de_la_api() == ""


def test_modo_de_la_api():
    assert rg.modo_de_la_api(None) == "desconocido"
    assert rg.modo_de_la_api("uvicorn servicio.simulado:app --port 8000") == "simulado"
    assert rg.modo_de_la_api("uvicorn servicio.main:app --port 8000") == "real"
    assert rg.modo_de_la_api("") == "real"


@pytest.mark.parametrize("modo", ["simulado", "real", "desconocido"])
def test_componentes_variables_declara_recuperacion_y_modelo_con_el_modo(modo):
    filas = rg.componentes_variables(modo)
    assert [f[0] for f in filas] == ["Recuperación", "Modelo"]
    assert all(f[1] == modo for f in filas)


def test_los_componentes_fijos_son_reales():
    assert [(c, m) for c, m, _ in rg.COMPONENTES_FIJOS] == [("Interfaz web", "real"), ("API", "real")]


# --- pruebas y bitácora ---


@pytest.mark.parametrize(
    "salida,esperado",
    [
        ("2316 passed in 69.10s", (2316, 0, 0)),
        ("5 passed, 1 skipped in 1s", (5, 0, 1)),
        ("3 failed, 5 passed, 2 skipped in 2s", (5, 3, 2)),
        ("no hay resumen", (0, 0, 0)),
    ],
)
def test_pruebas_extrae_pasan_fallan_y_omitidas(monkeypatch, salida, esperado):
    monkeypatch.setattr(rg, "comando", lambda *args: (0, salida))
    assert rg.pruebas() == esperado


def test_iteraciones_cuenta_filas_y_conservadas(entorno):
    assert rg.iteraciones() == (2, 1)


def test_iteraciones_sin_bitacora_es_cero(entorno):
    rg.BITACORA.unlink()
    assert rg.iteraciones() == (0, 0)


def test_iteraciones_con_otro_formato_dice_cero_en_lugar_de_fallar(entorno):
    rg.BITACORA.write_text("Iteracion uno: se conservo\nIteracion dos: se descarto\n", encoding="utf-8")
    assert rg.iteraciones() == (0, 0)


@pytest.mark.parametrize("linea", ["| ", "| x |", "|  |"])
def test_iteraciones_ignora_lineas_cortas_o_sin_numero_en_lugar_de_fallar(entorno, linea):
    rg.BITACORA.write_text("| Iteración | x |\n|---|---|\n| 1 | a | conservar |\n" + linea + "\n| 2 | b | descartar |\n", encoding="utf-8")
    assert rg.iteraciones() == (2, 1)


def test_la_bitacora_real_se_cuenta_como_la_cuenta_verificar_ejecucion(monkeypatch):
    monkeypatch.setattr(rg, "BITACORA", RAIZ / "docs" / "bitacora_ajustes.md")
    hechas, conservadas = rg.iteraciones()
    filas = ve.filas_de_la_bitacora()
    assert hechas == len(filas) and hechas > 0
    assert conservadas == sum(1 for f in filas if f["Decisión"] == "conservar")


# --- la zona automática ---


def test_la_zona_automatica_reune_los_hechos_medidos(entorno):
    zona = rg.zona_automatica()
    assert "| Commit del código | abc1234 (sin cambios) |" in zona
    assert "| Imágenes | api:0.3 (healthy) |" in zona
    assert "- Escenarios: 1 de 2 cumplidos (por la interfaz)." in zona
    assert "- Pruebas automáticas: 10 pasan, 0 fallan, 1 omitidas." in zona
    assert "- Ajustes: 2 iteraciones, 1 conservadas (ver docs/bitacora_ajustes.md)." in zona
    assert "| E-01 | frecuente | pasa |" in zona
    assert "| E-02 | frecuente | falta 'x' |" in zona


def test_la_zona_automatica_declara_el_modo_de_cada_pieza(entorno):
    zona = rg.zona_automatica()
    assert "| Interfaz web | real |" in zona
    assert "| API | real |" in zona
    assert "| Recuperación | simulado |" in zona
    assert "| Modelo | simulado |" in zona


def test_la_zona_automatica_no_declara_simulado_si_la_api_arranca_normal(entorno, monkeypatch):
    monkeypatch.setattr(rg, "comando_de_la_api", lambda: "uvicorn servicio.main:app")
    zona = rg.zona_automatica()
    assert "| Modelo | real |" in zona
    assert "simulado" not in zona


def test_la_zona_automatica_dice_desconocido_si_no_puede_leer_el_contenedor(entorno, monkeypatch):
    monkeypatch.setattr(rg, "comando_de_la_api", lambda: None)
    assert "| Modelo | desconocido |" in rg.zona_automatica()


def test_la_zona_automatica_no_trae_marcas_ni_forma_de_secreto(entorno):
    zona = rg.zona_automatica()
    assert rg.INICIO not in zona and rg.FIN not in zona
    assert rg.con_forma_de_secreto(zona) is False


# --- main ---


def test_main_sin_solucion_no_escribe_y_lo_dice(entorno, monkeypatch, capsys):
    def get(url, timeout):
        raise httpx2.ConnectError("sin respuesta")

    monkeypatch.setattr(rg.httpx2, "get", get)
    assert rg.main() == 1
    assert "La solución no responde" in capsys.readouterr().out
    assert not rg.REGISTRO.exists()


def test_main_escribe_el_registro_y_conserva_lo_manual_en_la_segunda_vez(entorno, monkeypatch, capsys):
    monkeypatch.setattr(rg.httpx2, "get", lambda url, timeout: None)
    assert rg.main() == 0
    primero = rg.REGISTRO.read_text(encoding="utf-8")
    manual = primero.split(rg.FIN)[1]
    escrito = primero.replace("[COMPLETAR] Lo que viste al ejecutar y que las cifras no dicen.", "Lo que vi, con detalle.")
    rg.REGISTRO.write_text(escrito, encoding="utf-8")
    assert rg.main() == 0
    segundo = rg.REGISTRO.read_text(encoding="utf-8")
    assert "Lo que vi, con detalle." in segundo
    assert segundo.split(rg.FIN)[1] == escrito.split(rg.FIN)[1] != manual
    assert "Registro escrito en" in capsys.readouterr().out


def test_main_se_niega_a_escribir_si_el_texto_parece_un_secreto_y_no_toca_el_archivo(entorno, monkeypatch, capsys):
    monkeypatch.setattr(rg.httpx2, "get", lambda url, timeout: None)
    rg.REGISTRO.write_text("# previo\n", encoding="utf-8")
    monkeypatch.setattr(rg, "COMPONENTES_FIJOS", [("API", "real", CANARIO)])
    assert rg.main() == 1
    assert "forma de secreto" in capsys.readouterr().out
    assert rg.REGISTRO.read_text(encoding="utf-8") == "# previo\n"


def test_el_mensaje_de_secreto_no_imprime_el_valor(entorno, monkeypatch, capsys):
    monkeypatch.setattr(rg.httpx2, "get", lambda url, timeout: None)
    monkeypatch.setattr(rg, "COMPONENTES_FIJOS", [("API", "real", CANARIO)])
    rg.main()
    assert "CANARIO" not in capsys.readouterr().out
