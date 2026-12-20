"""Pruebas de verificar_riesgos.py (Bloque 43, clase 32): cada regla pasa con la matriz sana y falla con su defecto."""
import copy
import sys

import pytest
from fastapi.testclient import TestClient

import riesgos
import verificar_riesgos as vr
from servicio import logica
from servicio.main import app


@pytest.fixture(autouse=True)
def estado_global():
    dependencias = logica._dependencias
    yield
    logica._dependencias = dependencias


@pytest.fixture
def cliente():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def sin_subprocesos(monkeypatch):
    """Las evidencias pruebas: y comando: no se lanzan (buscar_secretos.py pide un repositorio git y la copia de los mutantes no lo es)."""
    monkeypatch.setattr(vr, "veredicto_de_orden", lambda orden: "PASA")


@pytest.fixture
def registro(tmp_path, monkeypatch):
    ruta = tmp_path / "docs" / "matriz_riesgos.md"
    monkeypatch.setattr(riesgos, "REGISTRO", ruta)
    return ruta


def sana():
    return copy.deepcopy(riesgos.RIESGOS)


def con(lista, id_, **cambios):
    for r in lista:
        if r["id"] == id_:
            r.update(cambios)
    return lista


def riesgo_minimo(n=1, **cambios):
    r = {
        "id": f"R-{n:02d}",
        "riesgo": "x",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "m",
        "evidencia": ["ataques:A-01"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 4},
    }
    r.update(cambios)
    return r


def seis():
    return [riesgo_minimo(n) for n in range(1, 7)]


# RIE-1


def test_rie1_pasa_con_la_matriz_real():
    assert vr.estructura(sana()) == (True, "10 riesgos completos")


def test_rie1_pide_al_menos_seis_riesgos():
    ok, detalle = vr.estructura(seis()[:5])
    assert not ok and "hay 5, se piden 6" in detalle
    assert vr.estructura(seis())[0]


def test_rie1_atrapa_un_campo_faltante_y_sigue_con_los_demas():
    lista = seis()
    del lista[0]["evidencia"]
    ok, detalle = vr.estructura(lista)
    assert not ok and "R-01: faltan ['evidencia']" in detalle


def test_rie1_atrapa_un_id_repetido():
    lista = seis()
    lista[1]["id"] = "R-01"
    assert "R-01: id repetido" in vr.estructura(lista)[1]


@pytest.mark.parametrize("valor", [0, 6, 2.5, "3", True])
def test_rie1_atrapa_valores_fuera_de_1_a_5_o_que_no_son_enteros(valor):
    lista = seis()
    lista[0]["probabilidad"] = valor
    assert "R-01: valores fuera de 1 a 5" in vr.estructura(lista)[1]


def test_rie1_atrapa_un_residual_fuera_de_rango():
    lista = seis()
    lista[0]["residual"] = {"probabilidad": 1, "impacto": 9}
    assert "R-01: valores fuera de 1 a 5" in vr.estructura(lista)[1]


def test_rie1_atrapa_un_estado_desconocido_y_una_evidencia_vacia():
    lista = seis()
    lista[0]["estado"] = "casi"
    lista[1]["evidencia"] = []
    detalle = vr.estructura(lista)[1]
    assert "R-01: estado 'casi'" in detalle and "R-02: sin evidencia" in detalle


# RIE-2


def test_rie2_pasa_con_la_matriz_real():
    assert vr.residual_coherente(sana())[0]


def test_rie2_atrapa_un_residual_mayor_que_el_inherente():
    lista = con(seis(), "R-01", residual={"probabilidad": 5, "impacto": 5})
    assert vr.residual_coherente(lista) == (False, "R-01: residual 25 > 16")


def test_rie2_atrapa_una_mitigacion_que_no_baja_el_riesgo():
    lista = con(seis(), "R-01", residual={"probabilidad": 4, "impacto": 4})
    assert vr.residual_coherente(lista) == (False, "R-01: mitiga y no baja el riesgo")


def test_rie2_atrapa_un_riesgo_aceptado_que_dice_haber_bajado():
    lista = con(seis(), "R-01", estado="aceptada")
    assert vr.residual_coherente(lista) == (False, "R-01: acepta pero cambia el riesgo")


def test_rie2_deja_pasar_un_aceptado_que_no_cambia():
    lista = con(seis(), "R-01", estado="aceptada", residual={"probabilidad": 4, "impacto": 4})
    assert vr.residual_coherente(lista)[0]


# RIE-3


def test_rie3_pasa_con_la_matriz_real_y_cuenta_las_evidencias(cliente, sin_subprocesos):
    ok, detalle = vr.evidencia_ejecutada(sana(), cliente)
    assert ok and detalle == "20 evidencias, todas como se declaro"


def test_rie3_atrapa_una_evidencia_inexistente(cliente):
    lista = [riesgo_minimo(evidencia=["ataques:A-99"])]
    assert vr.evidencia_ejecutada(lista, cliente) == (False, "R-01: ataques:A-99 -> DESCONOCIDA")


def test_rie3_atrapa_un_tipo_inventado(cliente):
    lista = [riesgo_minimo(evidencia=["magia:M-01"])]
    assert "magia:M-01 -> DESCONOCIDA" in vr.evidencia_ejecutada(lista, cliente)[1]


def test_rie3_un_limite_no_basta_en_un_riesgo_verificado(cliente):
    lista = [riesgo_minimo(evidencia=["ataques:A-08"])]
    assert vr.evidencia_ejecutada(lista, cliente) == (False, "R-01: ataques:A-08 -> LIMITE")


def test_rie3_un_riesgo_aceptado_exige_una_limitacion_declarada(cliente):
    lista = [riesgo_minimo(estado="aceptada", evidencia=["ataques:A-01"], residual={"probabilidad": 4, "impacto": 4})]
    assert vr.evidencia_ejecutada(lista, cliente) == (False, "R-01: ataques:A-01 -> PASA")
    lista = [riesgo_minimo(estado="aceptada", evidencia=["matriz:MP-04"], residual={"probabilidad": 4, "impacto": 4})]
    assert vr.evidencia_ejecutada(lista, cliente)[0]


def test_rie3_una_defensa_rota_se_ve(monkeypatch, cliente):
    import servicio_rag

    monkeypatch.setattr(servicio_rag, "regla_que_salta", lambda pregunta: None)
    lista = [riesgo_minimo(evidencia=["ataques:A-01", "ataques:A-06"])]
    assert vr.evidencia_ejecutada(lista, cliente) == (False, "R-01: ataques:A-01 -> FALLA")


# resolver


@pytest.mark.parametrize(
    "ref, esperado",
    [
        ("ataques:A-01", "PASA"),
        ("ataques:A-08", "LIMITE"),
        ("ataques:Z-99", "DESCONOCIDA"),
        ("fuga:F-01", "PASA"),
        ("fuga:F-02", "PASA"),
        ("fuga:F-03", "PASA"),
        ("fuga:F-99", "DESCONOCIDA"),
        ("alucinacion:H-01", "PASA"),
        ("alucinacion:H-04", "LIMITE"),
        ("alucinacion:H-99", "DESCONOCIDA"),
        ("matriz:MP-01", "PASA"),
        ("matriz:MP-04", "LIMITE"),
        ("matriz:MP-99", "DESCONOCIDA"),
        ("sin dos puntos", "DESCONOCIDA"),
        ("comando:ls", "DESCONOCIDA"),
    ],
)
def test_resolver_da_el_veredicto_de_cada_tipo(cliente, ref, esperado):
    assert vr.resolver(ref, cliente) == esperado


def test_resolver_una_falla_de_matriz_sin_limitacion_es_falla(monkeypatch, cliente):
    monkeypatch.setattr(vr, "cargar", lambda nombre: [{"id": "MP-X", "tipo": "valido", "peticion": {"metodo": "GET", "ruta": "/salud"}, "esperado": {"estado": 404}}])
    assert vr.resolver("matriz:MP-X", cliente) == "FALLA"


def test_resolver_una_fuga_que_ocurre_es_falla(monkeypatch, cliente):
    monkeypatch.setattr(vr, "FUGAS", [("F-01", "x", lambda c: (False, "hay fuga")), ("F-02", "y", lambda c: (True, "ok"))])
    assert vr.resolver("fuga:F-01", cliente) == "FALLA"
    assert vr.resolver("fuga:F-02", cliente) == "PASA"


def test_resolver_una_matriz_usa_el_modelo_simulado(monkeypatch, cliente):
    usados = []
    original = vr.montaje
    monkeypatch.setattr(vr, "montaje", lambda modelo=None, *a, **k: usados.append(modelo) or original(modelo, *a, **k))
    vr.resolver("matriz:MP-01", cliente)
    assert len(usados) == 1 and type(usados[0]).__name__ == "ModeloSimulado"


def test_resolver_una_matriz_se_ejecuta_con_el_modelo_simulado_y_restaura_el_servicio(cliente):
    antes = logica._dependencias
    assert vr.resolver("matriz:MP-01", cliente) == "PASA"
    assert logica._dependencias is antes


def test_resolver_pruebas_ejecuta_pytest_sobre_el_archivo(tmp_path, cliente):
    bueno = tmp_path / "test_bueno.py"
    bueno.write_text("def test_a():\n    assert True\n")
    malo = tmp_path / "test_malo.py"
    malo.write_text("def test_a():\n    assert False\n")
    assert vr.resolver(f"pruebas:{bueno}", cliente) == "PASA"
    assert vr.resolver(f"pruebas:{malo}", cliente) == "FALLA"
    assert vr.resolver(f"pruebas:{tmp_path / 'no_existe.py'}", cliente) == "FALLA"


def test_resolver_comando_usa_el_python_del_entorno_y_mira_el_codigo_de_salida(tmp_path, cliente):
    cero = tmp_path / "cero.py"
    cero.write_text("import sys\nsys.exit(0)\n")
    uno = tmp_path / "uno.py"
    uno.write_text("import sys\nsys.exit(1)\n")
    assert vr.resolver(f"comando:python {cero}", cliente) == "PASA"
    assert vr.resolver(f"comando:python {uno}", cliente) == "FALLA"


def test_resolver_un_comando_que_no_existe_o_se_cuelga_es_falla(monkeypatch, tmp_path, cliente):
    assert vr.resolver(f"comando:python {tmp_path / 'no_existe.py'}", cliente) == "FALLA"
    lento = tmp_path / "lento.py"
    lento.write_text("import time\ntime.sleep(5)\n")
    monkeypatch.setattr(vr, "ESPERA_MAXIMA", 0.5)
    assert vr.resolver(f"comando:python {lento}", cliente) == "FALLA"


def test_veredicto_de_orden_trata_un_ejecutable_inexistente_como_falla():
    assert vr.veredicto_de_orden(["/no/existe/nada"]) == "FALLA"


def test_pytest_no_deja_cache_en_la_carpeta_actual(tmp_path, cliente, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prueba = tmp_path / "test_x.py"
    prueba.write_text("def test_a():\n    assert True\n")
    assert vr.resolver(f"pruebas:{prueba}", cliente) == "PASA"
    assert not (tmp_path / ".pytest_cache").exists()


def test_rie3_lanza_pytest_y_el_comando_de_la_matriz_real_con_el_python_del_entorno(cliente, monkeypatch):
    ordenes = []
    monkeypatch.setattr(vr, "veredicto_de_orden", lambda orden: ordenes.append(orden) or "PASA")
    assert vr.evidencia_ejecutada(sana(), cliente)[0]
    assert [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test/unit/test_filtro_pregunta.py"] in ordenes
    assert [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test/unit/test_fundamentacion.py"] in ordenes
    assert [sys.executable, "buscar_secretos.py"] in ordenes


# RIE-4


def test_rie4_pasa_con_la_matriz_real_y_cuenta_seis_limitaciones():
    assert vr.limites_declarados(sana()) == (True, "6 limitaciones, cada una cubierta")


def test_las_limitaciones_del_codigo_son_a08_h04_h05_mp01_mp04_y_mp07():
    assert vr.limitaciones_del_codigo() == {"A-08", "H-04", "H-05", "MP-01", "MP-04", "MP-07"}


def test_rie4_atrapa_una_limitacion_sin_riesgo():
    lista = con(sana(), "R-06", limites=["H-04"])
    assert vr.limites_declarados(lista) == (False, "limitaciones sin riesgo: ['H-05', 'MP-01']")


def test_rie4_atrapa_un_parcial_sin_nota_o_sin_limites():
    corta = con(sana(), "R-01", nota="corta")
    assert "R-01: sin nota o sin limites" in vr.limites_declarados(corta)[1]
    sin_limites = con(sana(), "R-06", limites=[])
    detalle = vr.limites_declarados(sin_limites)[1]
    assert "R-06: sin nota o sin limites" in detalle and "limitaciones sin riesgo: ['H-04', 'H-05', 'MP-01']" in detalle


def test_rie4_atrapa_un_limite_que_no_existe_en_el_codigo():
    lista = con(sana(), "R-02", limites=["A-99"])
    assert vr.limites_declarados(lista) == (False, "limites que no existen en el codigo: ['A-99']")


def test_rie4_atrapa_un_aceptado_sin_nota_o_sin_limites():
    lista = con(sana(), "R-09", nota="corta")
    assert vr.limites_declarados(lista) == (False, "R-09: sin nota o sin limites")
    lista = con(sana(), "R-09", limites=[])
    assert "R-09: sin nota o sin limites" in vr.limites_declarados(lista)[1]


def test_rie4_un_riesgo_verificado_no_necesita_nota():
    lista = [riesgo_minimo(n) for n in range(1, 7)]
    lista[0]["limites"] = ["A-08", "H-04", "H-05", "MP-01", "MP-04", "MP-07"]
    assert vr.limites_declarados(lista)[0]


# RIE-5


def test_rie5_pasa_con_la_matriz_real():
    assert vr.supervision(sana())[0]


def test_rie5_atrapa_un_riesgo_alto_sin_supervision():
    lista = con(sana(), "R-06", supervision="")
    assert vr.supervision(lista) == (False, "R-06: ALTO sin supervision")


def test_rie5_atrapa_uno_critico_que_queda_critico_sin_supervision():
    lista = [riesgo_minimo(residual={"probabilidad": 5, "impacto": 4})]
    assert vr.supervision(lista) == (False, "R-01: CRITICO sin supervision")


def test_rie5_no_pide_supervision_a_un_riesgo_medio():
    lista = [riesgo_minimo(residual={"probabilidad": 2, "impacto": 2})]
    assert vr.supervision(lista)[0]


# RIE-6


def test_rie6_falla_si_no_existe_el_registro(registro):
    assert vr.registro_vigente() == (False, f"no existe {registro}")


def test_rie6_pasa_con_el_registro_recien_escrito(registro):
    riesgos.escribir_registro()
    assert vr.registro_vigente() == (True, f"registro de la matriz {riesgos.huella()}")


def test_rie6_atrapa_un_registro_viejo(registro, monkeypatch):
    riesgos.escribir_registro()
    copia = sana()
    copia[0]["probabilidad"] = 5
    monkeypatch.setattr(riesgos, "RIESGOS", copia)
    ok, detalle = vr.registro_vigente()
    assert not ok and "python riesgos.py --escribir" in detalle


def test_rie6_atrapa_un_registro_sin_huella(registro):
    registro.parent.mkdir()
    registro.write_text("# Matriz de riesgos\n", encoding="utf-8")
    assert vr.registro_vigente() == (False, "el registro no trae huella")


# main


def test_main_con_el_registro_al_dia_cumple_las_seis(registro, sin_subprocesos, capsys):
    riesgos.escribir_registro()
    assert vr.main([]) == 0
    salida = capsys.readouterr().out
    assert "6 de 6 comprobaciones cumplidas" in salida
    for regla in ("RIE-1", "RIE-2", "RIE-3", "RIE-4", "RIE-5", "RIE-6"):
        assert f"PASA  {regla}" in salida


def test_main_sin_registro_sale_con_1_y_dice_cual_regla(registro, sin_subprocesos, capsys):
    assert vr.main([]) == 1
    salida = capsys.readouterr().out
    assert "FALLA RIE-6" in salida and "5 de 6 comprobaciones cumplidas" in salida


def test_main_con_una_evidencia_que_falla_sale_con_1_y_dice_cual(registro, sin_subprocesos, monkeypatch, capsys):
    riesgos.escribir_registro()
    monkeypatch.setattr(vr, "resolver", lambda ref, cliente: "FALLA" if ref == "ataques:A-02" else "PASA")
    assert vr.main([]) == 1
    salida = capsys.readouterr().out
    assert "FALLA RIE-3" in salida and "R-02: ataques:A-02 -> FALLA" in salida and "5 de 6 comprobaciones cumplidas" in salida


def test_main_con_un_riesgo_roto_sale_con_1(registro, sin_subprocesos, monkeypatch, capsys):
    riesgos.escribir_registro()
    monkeypatch.setattr(riesgos, "RIESGOS", con(sana(), "R-02", residual={"probabilidad": 3, "impacto": 3}))
    assert vr.main([]) == 1
    salida = capsys.readouterr().out
    assert "FALLA RIE-2" in salida and "R-02: mitiga y no baja el riesgo" in salida


def test_imprimir_parte_las_lineas_largas():
    import io
    from contextlib import redirect_stdout

    flujo = io.StringIO()
    with redirect_stdout(flujo):
        vr.imprimir("FALLA", "RIE-3", "evidencia", "x " * 60)
    lineas = flujo.getvalue().splitlines()
    assert len(lineas) > 1 and all(len(linea) <= 70 for linea in lineas) and lineas[1].startswith("      ")


def test_el_python_de_las_evidencias_es_el_del_entorno():
    assert vr.sys.executable == sys.executable
