"""Pruebas de registrar_transferencia.py y verificar_transferencia.py (Bloque 45, parte B).

Los datos de las pasadas y las observaciones de este archivo son DE EJEMPLO, para probar las reglas: no describen una
prueba real. La prueba real con una persona sigue pendiente (transferencia.PASADAS vacia) y ninguna prueba de aqui
depende de que siga vacia o de que se llene.
"""
import copy

import pytest

import registrar_transferencia as reg
import transferencia as t
import verificar_transferencia as v

LECTOR_EJEMPLO = "Persona de ejemplo (dato de prueba, no es una prueba real)"
PASADAS_EJEMPLO = [
    {"numero": 1, "minutos": 34, "preguntas_al_autor": 2, "llego_a_respuesta": True},
    {"numero": 2, "minutos": 19, "preguntas_al_autor": 0, "llego_a_respuesta": True},
]
OBSERVACIONES_EJEMPLO = [
    {"id": "T-01", "pasada": 1, "momento": "usar la API", "que_paso": "No sabia que preguntas responde el servicio.",
     "pregunto": True, "causa": "documentacion", "arreglo": "Una frase con las preguntas de ejemplo.",
     "verificacion": ("docs/api.md", "Preguntas de ejemplo"), "estado": "resuelta"},
    {"id": "T-02", "pasada": 1, "momento": "usar la API", "que_paso": "curl no acepto el cuerpo en PowerShell.",
     "pregunto": False, "causa": "entorno", "arreglo": "Un ejemplo en Python.",
     "verificacion": ("docs/api.md", "En Windows PowerShell"), "estado": "resuelta"},
    {"id": "T-03", "pasada": 1, "momento": "probar un error", "que_paso": "Un 500 sin explicacion | con barra.",
     "pregunto": True, "causa": "documentacion", "arreglo": "Se declara el 500.",
     "verificacion": ("docs/api.md", "E-07"), "estado": "resuelta"},
    {"id": "T-04", "pasada": 1, "momento": "hacer preguntas", "que_paso": "Una pregunta en ingles no encuentra respuesta.",
     "pregunto": False, "causa": "producto", "arreglo": "Se declara como limitacion.", "ref": "LIM-05",
     "estado": "declarada"},
]
DOCUMENTO_EJEMPLO = "Preguntas de ejemplo\nEn Windows PowerShell\nE-07\n"


@pytest.fixture
def muestra(tmp_path, monkeypatch):
    """Datos de ejemplo, un docs/api.md temporal con las frases y un registro temporal ya escrito."""
    monkeypatch.setattr(t, "LECTOR", LECTOR_EJEMPLO)
    monkeypatch.setattr(t, "PASADAS", copy.deepcopy(PASADAS_EJEMPLO))
    monkeypatch.setattr(t, "OBSERVACIONES", copy.deepcopy(OBSERVACIONES_EJEMPLO))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "api.md").write_text(DOCUMENTO_EJEMPLO, encoding="utf-8")
    monkeypatch.setattr(reg, "REGISTRO", tmp_path / "docs" / "prueba_transferencia.md")
    reg.escribir_registro()
    return tmp_path


@pytest.fixture
def vacia(tmp_path, monkeypatch):
    """El estado real de hoy: ninguna persona hizo la prueba."""
    monkeypatch.setattr(t, "LECTOR", "")
    monkeypatch.setattr(t, "PASADAS", [])
    monkeypatch.setattr(t, "OBSERVACIONES", [])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(reg, "REGISTRO", tmp_path / "docs" / "prueba_transferencia.md")
    return tmp_path


def test_los_datos_reales_pasan_las_reglas_de_forma(monkeypatch):
    for regla in (v.estructura, v.preguntas_coherentes, v.productos_declarados):
        ok, evidencia = regla()
        assert ok, evidencia


def test_la_meta_exige_tiempo_y_cero_preguntas():
    buena = {"llego_a_respuesta": True, "minutos": 30, "preguntas_al_autor": 0}
    assert reg.cumple(buena)
    assert not reg.cumple({**buena, "minutos": 31})
    assert not reg.cumple({**buena, "preguntas_al_autor": 1})
    assert not reg.cumple({**buena, "llego_a_respuesta": False})


def test_la_meta_usa_la_ultima_pasada(muestra):
    ok, evidencia = v.meta_cumplida()
    assert ok
    assert "la pasada 2 llego en 19 min y sin preguntas" in evidencia


def test_una_ultima_pasada_lenta_o_con_preguntas_no_cumple(muestra):
    t.PASADAS[-1].update(minutos=25, preguntas_al_autor=1)
    ok, evidencia = v.meta_cumplida()
    assert not ok
    assert "tardo 25 min con 1 preguntas" in evidencia


def test_una_ultima_pasada_que_no_llego_a_la_respuesta_se_nombra(muestra):
    t.PASADAS[-1]["llego_a_respuesta"] = False
    ok, evidencia = v.meta_cumplida()
    assert not ok
    assert "no llego a la respuesta" in evidencia


def test_una_ultima_pasada_incompleta_no_rompe_la_regla(muestra):
    t.PASADAS[-1].pop("minutos")
    ok, evidencia = v.meta_cumplida()
    assert not ok
    assert "incompleta" in evidencia


def test_sin_pasadas_la_meta_falla_y_dice_que_esta_pendiente(vacia):
    ok, evidencia = v.meta_cumplida()
    assert not ok
    assert "pendiente" in evidencia


def test_sin_datos_las_demas_reglas_pasan(vacia):
    ok, evidencia = v.estructura()
    assert ok and "pendiente" in evidencia
    assert v.preguntas_coherentes()[0]
    assert v.arreglos_aplicados() == (True, "0 arreglos aparecen donde se dijo")
    assert v.productos_declarados()[0]


def test_la_estructura_con_datos_de_ejemplo_pasa(muestra):
    ok, evidencia = v.estructura()
    assert ok, evidencia
    assert "2 pasadas y 4 observaciones" in evidencia


@pytest.mark.parametrize("cambio, esperado", [
    (lambda: t.OBSERVACIONES[0].pop("causa"), "T-01: faltan ['causa']"),
    (lambda: t.OBSERVACIONES[1].update(id="T-01"), "T-01 repetido"),
    (lambda: t.OBSERVACIONES[0].update(causa="mala suerte"), "T-01: causa 'mala suerte'"),
    (lambda: t.OBSERVACIONES[0].update(estado="olvidada"), "T-01: estado 'olvidada'"),
    (lambda: t.OBSERVACIONES[0].update(pasada=9), "T-01: la pasada 9 no existe"),
    (lambda: t.PASADAS[0].pop("minutos"), "pasada 1: faltan ['minutos']"),
    (lambda: t.PASADAS[1].update(numero=1), "pasada 1 repetida"),
    (lambda: setattr(t, "LECTOR", ""), "no se dice quien fue el lector"),
])
def test_cada_defecto_de_estructura_se_nombra(muestra, cambio, esperado):
    cambio()
    ok, evidencia = v.estructura()
    assert not ok
    assert esperado in evidencia


def test_las_preguntas_de_cada_pasada_coinciden(muestra):
    ok, evidencia = v.preguntas_coherentes()
    assert ok, evidencia


def test_una_pregunta_de_mas_se_detecta(muestra):
    t.PASADAS[1]["preguntas_al_autor"] = 1
    ok, evidencia = v.preguntas_coherentes()
    assert not ok
    assert "pasada 2: dice 1 y las observaciones suman 0" in evidencia


def test_una_observacion_que_no_pregunto_descuadra_la_pasada(muestra):
    t.OBSERVACIONES[0]["pregunto"] = False
    ok, evidencia = v.preguntas_coherentes()
    assert not ok
    assert "pasada 1: dice 2 y las observaciones suman 1" in evidencia


def test_los_arreglos_aparecen_donde_se_dijo(muestra):
    ok, evidencia = v.arreglos_aplicados()
    assert ok, evidencia
    assert "3 arreglos" in evidencia


def test_un_arreglo_que_no_esta_en_el_documento_se_nombra(muestra):
    t.OBSERVACIONES[2]["verificacion"] = ("docs/api.md", "E-99")
    ok, evidencia = v.arreglos_aplicados()
    assert not ok
    assert "T-03: docs/api.md no dice 'E-99'" in evidencia


def test_un_arreglo_en_un_archivo_que_no_existe_se_nombra(muestra):
    t.OBSERVACIONES[0]["verificacion"] = ("docs/otro.md", "x")
    ok, evidencia = v.arreglos_aplicados()
    assert not ok
    assert "T-01: no existe docs/otro.md" in evidencia


def test_un_arreglo_sin_verificacion_se_nombra(muestra):
    t.OBSERVACIONES[1].pop("verificacion")
    ok, evidencia = v.arreglos_aplicados()
    assert not ok
    assert "T-02: sin verificacion" in evidencia


def test_lo_que_es_del_producto_no_necesita_verificacion(muestra):
    assert "verificacion" not in t.OBSERVACIONES[3]
    ok, evidencia = v.arreglos_aplicados()
    assert ok, evidencia


def test_un_producto_sin_limitacion_no_pasa(muestra):
    t.OBSERVACIONES[3]["ref"] = "pendiente"
    ok, evidencia = v.productos_declarados()
    assert not ok
    assert "T-04: sin limitacion LIM-xx" in evidencia


def test_un_producto_resuelto_en_vez_de_declarado_no_pasa(muestra):
    t.OBSERVACIONES[3]["estado"] = "resuelta"
    ok, evidencia = v.productos_declarados()
    assert not ok
    assert "T-04: debe quedar declarada" in evidencia


def test_las_reglas_no_se_caen_con_una_observacion_incompleta(muestra):
    t.OBSERVACIONES.append({"id": "T-09"})
    for regla in (v.preguntas_coherentes, v.arreglos_aplicados, v.productos_declarados):
        regla()
    ok, evidencia = v.estructura()
    assert not ok
    assert "T-09: faltan" in evidencia


def test_la_huella_cambia_si_cambia_una_observacion(muestra, monkeypatch):
    antes = reg.huella()
    monkeypatch.setattr(t, "OBSERVACIONES", [dict(t.OBSERVACIONES[0], que_paso="otra cosa")])
    assert reg.huella() != antes


def test_la_huella_cambia_si_cambia_el_lector_o_una_pasada(muestra, monkeypatch):
    antes = reg.huella()
    monkeypatch.setattr(t, "LECTOR", "otra persona")
    assert reg.huella() != antes
    monkeypatch.setattr(t, "LECTOR", LECTOR_EJEMPLO)
    assert reg.huella() == antes
    monkeypatch.setattr(t, "PASADAS", [dict(t.PASADAS[0], minutos=99)])
    assert reg.huella() != antes


def test_la_huella_no_depende_de_las_tareas(muestra, monkeypatch):
    antes = reg.huella()
    monkeypatch.setattr(t, "TAREAS", [])
    assert reg.huella() == antes


def test_el_registro_recien_escrito_esta_vigente(muestra):
    ok, evidencia = v.registro_vigente()
    assert ok, evidencia
    assert reg.huella() in evidencia


def test_un_dato_cambiado_sin_regenerar_el_registro_se_nombra(muestra):
    t.PASADAS[1]["minutos"] = 20
    ok, evidencia = v.registro_vigente()
    assert not ok
    assert "huella" in evidencia and reg.huella() in evidencia


def test_sin_registro_o_sin_huella_se_nombra(muestra):
    reg.REGISTRO.write_text("# Prueba de transferencia\n", encoding="utf-8")
    ok, evidencia = v.registro_vigente()
    assert not ok and "no trae huella" in evidencia
    reg.REGISTRO.unlink()
    ok, evidencia = v.registro_vigente()
    assert not ok and "no existe" in evidencia


def test_el_registro_escrito_trae_las_tablas_y_escapa_las_barras(muestra):
    texto = reg.REGISTRO.read_text(encoding="utf-8")
    assert "## Tareas de la sesion" in texto and "## Pasadas" in texto and "## Observaciones" in texto
    assert "| 2 | 19 | 0 | cumple |" in texto
    assert "| 1 | 34 | 2 | no cumple |" in texto
    assert "Un 500 sin explicacion / con barra." in texto
    assert "PENDIENTE" not in texto
    for linea in texto.splitlines():
        if linea.startswith("| T-"):
            assert linea.count("|") == 8


def test_el_registro_sin_pasadas_dice_que_esta_pendiente(vacia):
    reg.escribir_registro()
    texto = reg.REGISTRO.read_text(encoding="utf-8")
    assert "Estado: PENDIENTE" in texto
    assert "(sin lector todavia)" in texto
    assert "| 5 | Hacer dos preguntas propias |" in texto
    assert v.registro_vigente()[0]


def test_el_resumen_cuenta_pasadas_y_observaciones(muestra):
    assert reg.resumen() == [
        "pasada 1: 34 min, 2 preguntas, no cumple",
        "pasada 2: 19 min, 0 preguntas, cumple la meta",
        "4 observaciones: 3 resueltas, 1 declaradas",
    ]


def test_el_resumen_sin_pasadas_lo_dice(vacia):
    assert reg.resumen() == [
        "sin pasadas: la prueba con una persona real esta pendiente",
        "0 observaciones: 0 resueltas, 0 declaradas",
    ]


def test_registrar_con_escribir_crea_la_carpeta_y_el_archivo(vacia, capsys):
    assert not (vacia / "docs").exists()
    assert reg.main(["--escribir"]) == 0
    assert reg.REGISTRO.is_file()
    assert "registro escrito en" in capsys.readouterr().out


def test_registrar_sin_escribir_no_toca_el_registro(vacia, capsys):
    assert reg.main([]) == 0
    assert not reg.REGISTRO.exists()


def test_main_con_los_datos_de_ejemplo_sale_con_cero(muestra, capsys):
    assert v.main() == 0
    salida = capsys.readouterr().out
    assert "6 de 6 comprobaciones cumplidas" in salida
    assert "FALLA" not in salida


def test_main_sin_pasadas_sale_con_uno_y_solo_falla_la_meta(vacia, capsys):
    reg.escribir_registro()
    assert v.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA TRA-2" in salida
    assert salida.count("FALLA") == 1
    assert "5 de 6 comprobaciones cumplidas" in salida


def test_main_sin_registro_falla_tambien_tra_6(vacia, capsys):
    assert v.main() == 1
    salida = capsys.readouterr().out
    assert "FALLA TRA-6" in salida
    assert "4 de 6 comprobaciones cumplidas" in salida


def test_una_pasada_incompleta_no_rompe_la_regla_de_preguntas(muestra):
    t.PASADAS[0].pop("preguntas_al_autor")
    ok, evidencia = v.preguntas_coherentes()
    assert ok, evidencia


def test_una_observacion_sin_el_campo_pregunto_no_cuenta_como_pregunta(muestra):
    t.OBSERVACIONES.append({"id": "T-09", "pasada": 1})
    ok, evidencia = v.preguntas_coherentes()
    assert ok, evidencia


def test_un_salto_de_linea_en_una_celda_no_parte_la_fila(muestra):
    t.OBSERVACIONES[0]["que_paso"] = "primera linea\nsegunda linea"
    reg.escribir_registro()
    texto = reg.REGISTRO.read_text(encoding="utf-8")
    assert "| primera linea segunda linea |" in texto
    assert "segunda linea" not in [linea.strip() for linea in texto.splitlines()]
