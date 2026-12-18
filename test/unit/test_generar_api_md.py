import re

import pytest

import generar_api_md as g
from servicio import logica


@pytest.fixture(autouse=True)
def _restaura_las_dependencias_del_servicio():
    guardadas = logica._dependencias
    yield
    logica._dependencias = guardadas


def test_curl_de_un_get():
    ej = {"metodo": "GET", "ruta": "/salud"}
    assert g.curl(ej) == "curl -s http://127.0.0.1:8000/salud"


def test_curl_de_un_post_lleva_cabecera_y_cuerpo():
    ej = {"metodo": "POST", "ruta": "/consultas", "json": {"a": "\xe9"}}
    orden = g.curl(ej)
    assert "Content-Type: application/json" in orden
    assert "-X POST http://127.0.0.1:8000/consultas" in orden
    assert "'{\"a\": \"\xe9\"}'" in orden


def test_curl_escapa_la_comilla_simple_del_cuerpo():
    ej = {"metodo": "POST", "ruta": "/consultas", "json": {"a": "it's"}}
    assert "it'\\''s" in g.curl(ej)


def test_regla_resume_longitud_y_formato():
    assert g.regla({"minLength": 3, "maxLength": 500}) == "3 a 500 caracteres"
    assert g.regla({"pattern": "^PED-$"}) == "formato `^PED-$`"
    assert g.regla({"minLength": 3}) == "sin restriccion"
    assert g.regla({}) == "sin restriccion"


def test_la_celda_escapa_la_barra_y_el_salto_de_linea():
    assert g.celda("a|b\nc") == "a\\|b c"


def test_comprobar_detecta_un_documento_viejo(tmp_path, monkeypatch):
    viejo = tmp_path / "api.md"
    viejo.write_text("# otra cosa", encoding="utf-8")
    monkeypatch.setattr(g, "SALIDA", viejo)
    assert g.main(["--comprobar"]) == 1


def test_comprobar_falla_si_el_documento_no_existe(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "SALIDA", tmp_path / "no_existe.md")
    assert g.main(["--comprobar"]) == 1


def test_comprobar_acepta_el_documento_nuevo(tmp_path, monkeypatch):
    nuevo = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", nuevo)
    assert g.main([]) == 0
    contenido = nuevo.read_text(encoding="utf-8")
    assert contenido.endswith("\n")
    assert not contenido.endswith("\n\n")
    assert g.main(["--comprobar"]) == 0


def test_escribir_crea_la_carpeta_si_falta(tmp_path, monkeypatch):
    nuevo = tmp_path / "docs" / "api.md"
    monkeypatch.setattr(g, "SALIDA", nuevo)
    assert g.main([]) == 0
    assert nuevo.is_file()


def test_comprobar_detecta_una_edicion_a_mano(tmp_path, monkeypatch):
    nuevo = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", nuevo)
    assert g.main([]) == 0
    nuevo.write_text(
        nuevo.read_text(encoding="utf-8").replace("4 dias", "5 dias"),
        encoding="utf-8",
    )
    assert g.main(["--comprobar"]) == 1


def test_un_argumento_desconocido_sale_con_2_sin_escribir(
    tmp_path, monkeypatch
):
    destino = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", destino)
    assert g.main(["--otra"]) == 2
    assert not destino.exists()


def test_todas_las_operaciones_tienen_ejemplos():
    assert g.sin_ejemplos(g.app.openapi()) == []
    assert g.ejemplos_huerfanos(g.app.openapi()) == []


def test_una_operacion_sin_ejemplos_se_nombra(monkeypatch):
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS[:1])
    assert g.sin_ejemplos(g.app.openapi()) == ["POST /consultas"]


def test_las_operaciones_sin_ejemplos_salen_en_orden(monkeypatch):
    monkeypatch.setattr(g, "EJEMPLOS", [])
    assert g.sin_ejemplos(g.app.openapi()) == [
        "GET /salud", "POST /consultas"
    ]


def test_el_generador_se_niega_si_falta_un_ejemplo(tmp_path, monkeypatch):
    destino = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", destino)
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS[:1])
    assert g.main([]) == 1
    assert not destino.exists()


def test_un_ejemplo_de_una_ruta_que_no_existe_se_nombra(
    tmp_path, monkeypatch
):
    huerfano = {"id": "E-99", "titulo": "x", "metodo": "GET",
                "ruta": "/version"}
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS + [huerfano])
    assert g.ejemplos_huerfanos(g.app.openapi()) == ["E-99"]
    destino = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", destino)
    assert g.main([]) == 1
    assert not destino.exists()


def test_el_documento_ejecuta_un_ejemplo_por_cada_estado_declarado():
    texto = g.documento()
    declarados = {
        codigo
        for metodos in g.app.openapi()["paths"].values()
        for op in metodos.values()
        for codigo in op["responses"]
    }
    ejecutados = set(re.findall(r"Respuesta: estado \*\*(\d+)\*\*", texto))
    assert declarados == {"200", "422", "500"}
    assert declarados <= ejecutados


def test_el_documento_trae_las_reglas_y_los_campos_del_contrato():
    texto = g.documento()
    assert "3 a 500 caracteres" in texto
    assert "| `embeddings` |" in texto
    assert "| `fuentes` |" in texto
    assert "## Formato de los errores" in texto
    assert "| `codigo` |" in texto
    assert "| 200 | Respuesta correcta. |" in texto
    assert "Este ejemplo fuerza un modelo que lanza una excepcion." in texto


def test_cada_operacion_muestra_solo_sus_ejemplos(monkeypatch):
    propio = {"id": "E-92", "titulo": "x", "metodo": "POST",
              "ruta": "/consultas", "json": {"pregunta": "plazo mitigar"}}
    otro_metodo = dict(propio, id="E-90", metodo="GET")
    otra_ruta = dict(propio, id="E-91", ruta="/salud")
    monkeypatch.setattr(g, "EJEMPLOS", [propio, otro_metodo, otra_ruta])
    spec = g.app.openapi()
    op = spec["paths"]["/consultas"]["post"]
    lineas = g.seccion_operacion(g.abrir_cliente(), spec, "post",
                                 "/consultas", op)
    texto = "\n".join(lineas)
    assert "E-92" in texto
    assert "E-90" not in texto
    assert "E-91" not in texto


def test_el_documento_no_depende_de_las_claves_ni_del_entorno(monkeypatch):
    monkeypatch.delenv("CLAUDE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ENTORNO", raising=False)
    sin_claves = g.documento()
    monkeypatch.setenv("CLAUDE_API_KEY", "clave-canario-ZX81")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-canario-ZX82")
    monkeypatch.setenv("ENTORNO", "produccion")
    con_claves = g.documento()
    assert con_claves == sin_claves
    assert '"modelo": "sin clave"' in con_claves
    assert '"entorno": "desarrollo"' in con_claves
    assert "canario" not in con_claves


def test_con_entorno_restaura_lo_que_habia(monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", "previa")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with g.con_entorno({"CLAUDE_API_KEY": "", "GEMINI_API_KEY": ""}):
        assert g.os.environ["CLAUDE_API_KEY"] == ""
        assert g.os.environ["GEMINI_API_KEY"] == ""
    assert g.os.environ["CLAUDE_API_KEY"] == "previa"
    assert "GEMINI_API_KEY" not in g.os.environ


def test_con_entorno_restaura_aunque_falle(monkeypatch):
    monkeypatch.setenv("CLAUDE_API_KEY", "previa")
    with pytest.raises(RuntimeError):
        with g.con_entorno({"CLAUDE_API_KEY": ""}):
            raise RuntimeError("falla")
    assert g.os.environ["CLAUDE_API_KEY"] == "previa"


def test_el_documento_es_el_mismo_en_cada_ejecucion():
    assert g.documento() == g.documento()


def test_el_ejemplo_del_modelo_que_falla_da_500_y_no_contamina_a_los_demas():
    cliente = g.abrir_cliente()
    falla = next(e for e in g.EJEMPLOS if e.get("modelo") == "falla")
    normal = dict(falla, modelo=None)
    estado, cuerpo = g.ejecutar(cliente, falla)
    assert estado == 500
    assert cuerpo["codigo"] == "error_interno"
    estado, cuerpo = g.ejecutar(cliente, normal)
    assert estado == 200
    assert cuerpo["fuentes"]
