import contar_friccion as c

VALLA = chr(96) * 3

DIARIO = "\n".join([
    "# Diario de friccion",
    "",
    "| N | Que paso | Que faltaba | Seccion |",
    "|---|----------|-------------|---------|",
    "| 1 | a | b | Estructura |",
    "| 2 | a | b | Requisitos |",
    "| 3 | a | b | Requisitos |",
    "| 4 | una tuberia | en el texto | b | Instalación |",
    "",
])

README_COMPLETO = "\n".join([
    "# Proyecto",
    "",
    "Linea uno.",
    "Linea dos.",
    "Linea tres.",
    "",
    "## Requisitos",
    "x",
    "## Estructura del repositorio",
    "x",
    "",
])


def escribir(tmp_path, nombre, texto):
    ruta = tmp_path / nombre
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def test_normal_ignora_tildes_y_mayusculas():
    assert c.normal("Cómo ARRANCAR") == "como arrancar"


def test_secciones_separa_por_encabezado_y_normaliza_el_titulo():
    partes = c.secciones("# Uno\nA\n## Dos Ñandú\nB\n### Tres\nC\n")
    assert list(partes) == ["uno", "dos nandu", "tres"]
    assert partes["uno"].strip() == "A"
    assert partes["dos nandu"].strip() == "B"
    assert partes["tres"].strip() == "C"


def test_secciones_conserva_la_ultima_seccion_aunque_no_termine_en_salto():
    assert c.secciones("# Uno\nA\n## Dos\nultima")["dos"].strip() == "ultima"


def test_secciones_no_toma_un_comentario_de_un_bloque_de_codigo_por_un_titulo():
    texto = "\n".join([
        "## Configuracion", "", VALLA + "bash", "cp a b",
        "# copy a b", VALLA, "", "Despues del bloque.", "## Otra", "x", "",
    ])
    partes = c.secciones(texto)
    assert list(partes) == ["configuracion", "otra"]
    assert "Despues del bloque." in partes["configuracion"]
    assert "# copy a b" in partes["configuracion"]


def test_secciones_vuelve_a_leer_titulos_al_cerrar_el_bloque():
    texto = "## A\n" + VALLA + "\n# no\n" + VALLA + "\n## B\nx\n"
    assert list(c.secciones(texto)) == ["a", "b"]


def test_secciones_no_toma_un_titulo_de_cuarto_nivel():
    assert list(c.secciones("# A\n#### no\n")) == ["a"]


def test_leer_diario_devuelve_la_ultima_columna_de_las_filas_numeradas(tmp_path):
    ruta = escribir(tmp_path, "diario.md", DIARIO)
    assert c.leer_diario(ruta) == ["Estructura", "Requisitos", "Requisitos"]


def test_leer_diario_ignora_una_fila_con_una_barra_en_el_texto(tmp_path):
    ruta = escribir(tmp_path, "diario.md", DIARIO)
    assert "Instalación" not in c.leer_diario(ruta)


def test_falta_en_descripcion_pide_tres_lineas_bajo_el_titulo(tmp_path):
    corto = escribir(tmp_path, "corto.md", "# P\n\nUna.\nDos.\n## Requisitos\nx\n")
    largo = escribir(tmp_path, "largo.md", README_COMPLETO)
    assert c.falta_en(corto, "Descripción") is True
    assert c.falta_en(largo, "Descripción") is False


def test_falta_en_busca_el_nombre_normalizado_en_los_titulos(tmp_path):
    ruta = escribir(tmp_path, "r.md", README_COMPLETO)
    assert c.falta_en(ruta, "Estructura") is False
    assert c.falta_en(ruta, "Cómo arrancar") is True


def test_main_cuenta_las_fricciones_por_seccion_en_orden(tmp_path, capsys):
    ruta = escribir(tmp_path, "diario.md", DIARIO)
    assert c.main([], diario=ruta) == 0
    salida = capsys.readouterr().out.splitlines()
    assert salida[0].split() == ["Requisitos", "2"]
    assert salida[1].split() == ["Estructura", "1"]
    assert "3 fricciones en 2 secciones" in salida


def test_main_con_un_readme_incompleto_sale_con_1_y_nombra_lo_que_falta(tmp_path, capsys):
    diario = escribir(tmp_path, "diario.md", DIARIO)
    readme = escribir(tmp_path, "r.md", "# P\n\nUna.\n")
    assert c.main(["--readme", str(readme)], diario=diario) == 1
    salida = capsys.readouterr().out
    assert "FALTA la seccion Estructura" in salida
    assert "FALTA la seccion Requisitos" in salida


def test_main_con_un_readme_completo_sale_con_0(tmp_path, capsys):
    diario = escribir(tmp_path, "diario.md", DIARIO)
    readme = escribir(tmp_path, "r.md", README_COMPLETO)
    assert c.main(["--readme", str(readme)], diario=diario) == 0
    assert "tiene las 2 secciones del diario" in capsys.readouterr().out
