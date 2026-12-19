"""informe.py: sección D con ventilacion.py y opciones nuevas de u_check y condensacion."""
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import informe  # noqa: E402

HOY = dt.date(2026, 12, 18)
VIV = {"superficie_util_m2": 57.08, "dormitorios": 3, "banos": 1, "cocina": {"volumen_m3": 7.245},
       "ventilacion_general": {"tipo": "extraccion", "mecanica": True, "caudal_ls": 25},
       "extractores_m3h": {"bano": 40, "cocina": 100}}


def gen(uso="residencial", **kw):
    return informe.generar({"nombre": "P", "uso": uso, "comuna": "Santiago", **kw}, HOY)


def test_vivienda_con_ventilacion_calcula_nch3309():
    txt = gen(ventilacion=VIV)
    assert "Tasa total de la vivienda: **22,56 l/s**" in txt
    assert "| bano | 1 | 10 | 36 | 40 | Cumple | nch3309, NCh 3309:2022 5.3.2 Tabla 6 |" in txt
    assert "| D. Ventilación | Cumple | cálculo de apoyo NCh 3309" in txt
    assert "informe de cumplimiento de la tasa" in txt


def test_vivienda_toma_superficie_de_la_edificacion():
    d = {k: v for k, v in VIV.items() if k != "superficie_util_m2"}
    txt = gen(ventilacion=d, edificacion={"superficie_util_m2": 57.08})
    assert "22,56 l/s" in txt and "superficie útil de ventilación = la de la edificación" in txt


def test_sin_datos_de_ventilacion_queda_faltante():
    txt = gen()
    assert "| D. Ventilación | Por acreditar | Informe de tasa |" in txt and "clave `ventilacion`" in txt


def test_datos_invalidos_no_rompen_el_informe():
    txt = gen(ventilacion={"dormitorios": 2})
    assert "No se pudo calcular la ventilación" in txt and "datos de ventilación incompletos" in txt


def test_educacion_con_nch3308():
    txt = gen(uso="educacion", ventilacion={"recintos": [
        {"nombre": "Sala 1", "superficie_m2": 56, "personas": 36, "categoria": "aula_9_mas", "distribucion": "techo_aire_frio",
         "extraccion": {"categoria": "laboratorio_ciencias"}}]})
    assert "| Sala 1 | aula_9_mas | 56 | 36 | 5 | 0,6 | 1 | 213,6 |" in txt
    assert "**213,6 l/s**" in txt and "| D. Ventilación | Por acreditar | cálculo de apoyo NCh 3308" in txt


def test_elemento_con_material_entretecho_y_correccion():
    techo = {"elemento": "techumbre", "entretecho_ventilado": "lamina_o_tejas_con_fieltro", "huecos_nivel": 1,
             "capas": [{"nombre": "yeso-cartón", "material": "Yeso-cartón", "densidad": 650, "e_m": 0.01},
                       {"nombre": "lana", "material": "Lana de vidrio", "e_m": 0.1, "aislante": True}]}
    txt = gen(elementos=[techo])
    assert "NCh 853:2021 Anexo G Tabla G.1" in txt and "sin fuente declarada en lana" not in txt
    assert "U corregido" in txt and "Tabla 9" in txt


def test_condensacion_informa_todas_las_secciones():
    pe = {"nombre": "polietileno", "e_m": 0.0002, "R": 0, "mu": 400000, "fuente": "f", "fuente_mu": "f"}
    yeso = {"nombre": "yeso", "e_m": 0.015, "lambda": 0.26, "mu": 8, "fuente": "f", "fuente_mu": "f"}
    osb = {"nombre": "OSB", "e_m": 0.011, "lambda": 0.14, "mu": 150, "fuente": "f", "fuente_mu": "f"}
    lana = lambda e: {"nombre": "lana", "e_m": e, "lambda": 0.04, "mu": 1, "fuente": "f", "fuente_mu": "f"}
    muro = {"elemento": "muro", "secciones": [
        {"fraccion": 0.8, "capas": [yeso, pe, lana(0.09), osb]},
        {"fraccion": 0.08, "capas": [yeso, lana(0.05), {"nombre": "aire", "e_m": 0.04, "R": 0.18, "mu": 1, "fuente": "f",
                                                        "fuente_mu": "f"}, osb]},
        {"fraccion": 0.12, "capas": [yeso, pe, {"nombre": "pino", "e_m": 0.09, "lambda": 0.104, "mu": 40, "fuente": "f",
                                                "fuente_mu": "f"}, osb]}]}
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Temuco", "elementos": [muro]}, HOY)
    assert "Todas las secciones (NCh 1973:2014" in txt and "cálculo de apoyo con riesgo" in txt


def test_num_sin_decimales_no_recorta_ceros():
    assert informe._num(40.0, 0) == "40" and informe._num(100, 0) == "100" and informe._num(2.50, 2) == "2,5"


def test_pda_ventilacion_csv_cubre_los_planes_con_envolvente():
    import csv
    sys.path.insert(0, str(ROOT / "scripts"))
    import pda
    data = ROOT / "data"
    con_env = {r["plan_id"] for r in csv.DictReader((data / "pda_planes.csv").open(encoding="utf-8")) if r["exige_envolvente"] == "si"}
    filas = list(csv.DictReader((data / "pda_ventilacion.csv").open(encoding="utf-8")))
    assert {r["plan_id"] for r in filas} == con_env and len(filas) == 11
    assert {r["plan_id"] for r in filas if r["entradas_aire"] == "dispositivos_exigidos"} == {
        "pda-temuco-ds8-2025", "ppa-quillota-ds18-2023"}
    # el artículo coincide con la nota de ventilación de pda.csv (vivienda nueva)
    notas = {(r["plan_id"], r["articulo"].replace(" ", "")) for r in csv.DictReader((data / "pda.csv").open(encoding="utf-8"))
             if "higrostato" in r["nota"].lower()}
    for r in filas:
        art = r["articulo"].replace(" ", "")
        assert (r["plan_id"], art) in notas or (r["plan_id"], art.split("N°")[0]) in notas, r
    assert pda.ventilacion_plan("ppda-rm-ds31-2016") is None


def test_informe_temuco_avisa_dispositivos_de_entrada():
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Temuco"}, HOY)
    assert "Art. 27 N° 4): además de los caudales de la NCh" in txt and "exige dispositivos de entrada de aire" in txt
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Osorno"}, HOY)
    assert "al menos 2 puntos de extracción" in txt and "no exige dispositivos" in txt


def test_r100_se_rotula_como_via_alternativa():
    muro = {"elemento": "muro", "capas": [{"nombre": "aislante", "e_m": 0.1, "lambda": 0.04, "fuente": "ficha", "aislante": True}]}
    txt = gen(elementos=[muro])
    assert "Vía alternativa R100 (basta cumplir una vía, U o R100" in txt


def test_recorrido_muestra_entretecho_aparte():
    techo = {"elemento": "techumbre", "nombre": "Cielo", "entretecho_ventilado": "lamina_o_tejas_con_fieltro",
             "capas": [{"nombre": "lana", "e_m": 0.1, "lambda": 0.04, "fuente": "ficha"}]}
    txt = gen(elementos=[techo])
    i = txt.index("### 2.3 Recorrido")
    assert "Cielo: entretecho ventilado (lamina_o_tejas_con_fieltro), fuera de la envolvente" in txt[i:txt.index("## 3.")]


def test_ejemplo_vivienda_completa_usa_todas_las_claves_nuevas():
    import yaml
    p = yaml.safe_load((ROOT / "examples/vivienda-completa.yaml").read_text(encoding="utf-8"))
    txt = informe.generar(p, HOY)
    assert "Tasa total de la vivienda" in txt and "| D. Ventilación | Cumple" in txt          # ventilacion
    assert "Art. 27 N° 4): además de los caudales de la NCh" in txt                          # PDA Temuco
    assert "U corregido" in txt and "entretecho ventilado (lamina_o_tejas_con_fieltro)" in txt  # Tabla 9 y Anexo F
    assert "| λ/R de «Lana de vidrio» (Muro de tabiquería) | NCh 853:2021 Anexo G Tabla G.1 |" in txt  # material
    assert "entre pies derechos (aislante)" in txt and "Pies derechos de pino" in txt         # nombre de sección y nota
