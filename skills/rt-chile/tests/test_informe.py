"""scripts/informe.py: valores contra data/ y casos que no deben dar un resultado falso."""
import datetime as dt
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import informe  # noqa: E402

HOY = dt.date(2026, 11, 5)
MURO = {"elemento": "muro", "capas": [{"nombre": "aislante", "e_m": 0.1, "lambda": 0.04, "fuente": "ficha"}]}  # U = 0,375


def gen(**kw):
    return informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Santiago", **kw}, HOY)


def test_ejemplo_genera_todas_las_secciones():
    txt = informe.generar(yaml.safe_load((ROOT / "examples/proyecto-ejemplo.yaml").read_text(encoding="utf-8")), HOY)
    for titulo in ("## 1. Portada", "## 2. Descripción", "## 4. Exigencia A", "### A.5 Ventanas", "## 6. Exigencia C", "## 9. Resumen", "## 11. Límites"):
        assert titulo in txt
    assert "No se firma".lower() in txt.lower() and "https://normastecnicas.minvu.cl/" in txt
    assert "| Sur | 3,6 | 53,33 | 40 | **No cumple** |" in txt  # DS 15 Tabla 3, zona D, Sur, U ≤ 3,6
    assert "| Poniente | 3,6 | 45 | 53 | Cumple |" in txt  # fila O-P


def test_nunca_declara_cumplimiento_global():
    txt = gen(elementos=[MURO])
    assert "no declara que el proyecto cumpla" in txt
    assert "| B. Condensación | Por acreditar" in txt and "| C. Infiltración | Por acreditar" in txt


def test_zona_multizona_no_inventa_verificacion():
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Arica", "elementos": [MURO]}, HOY)
    assert "la zona térmica no está determinada" in txt and "## 4. Exigencia A" not in txt
    assert "Altitud o meridiano" in txt


def test_pda_prevalece_en_vivienda_y_no_en_otros_usos():
    base = {"nombre": "P", "comuna": "Temuco", "elementos": [MURO]}
    viv = informe.generar({**base, "uso": "residencial"}, HOY)
    assert "son **las del plan**" in viv
    assert "mandan sus tablas" in viv and "| Muro perimetral | 0,375 | 0,45 | DS" in viv  # DS 8/2023 Tabla N° 10
    ventanas = {"orientaciones": [{"orientacion": "Norte", "sup_paramentos_m2": 30, "sup_ventanas_m2": 9, "u_ventana": 2.8}]}
    assert "**Revisar con el plan**" in informe.generar({**base, "uso": "residencial", "ventanas": ventanas}, HOY)
    edu = informe.generar({**base, "uso": "educacion"}, HOY)
    assert "solo aplica a viviendas" in edu and "DS 15 Tabla 10" in edu


def test_limite_pda_con_etapas_usa_el_mas_exigente():
    lim = informe.limite_pda("pda-valdivia-ds25-2016", "piso_ventilado")
    assert lim["valor"] == 0.39 and lim["varias_etapas"] and "16b" in lim["fuente"]  # 0,50 en la etapa anterior


def test_hotel_exento_y_ventana_tabla_12():
    txt = informe.generar({"nombre": "H", "uso": "hotel", "comuna": "Valparaíso", "ventanas": {"u_ventana": 3.0}}, HOY)
    assert "| B, C y D | Exento" in txt and "U máx. 3,6" in txt and "Cumple" in txt  # zona C, Tabla 12


def test_salud_eximida_de_ventilacion():
    assert "| D. Ventilación | Eximida" in informe.generar({"nombre": "S", "uso": "salud", "comuna": "Santiago"}, HOY)


def test_faltantes_y_supuestos_quedan_declarados():
    sin_fuente = {"elemento": "muro", "capas": [{"nombre": "lana", "e_m": 0.1, "lambda": 0.04}]}
    txt = gen(elementos=[sin_fuente])
    assert "sin fuente declarada en lana" in txt and "Elementos no entregados: Techumbre, Piso ventilado" in txt
    assert "**Falta dato**" in gen()


def test_ingreso_anterior_al_ds15_se_advierte():
    assert "anterior al 28-11-2025" in gen(fecha_ingreso="2025-01-15")


def test_datos_invalidos_fallan_con_mensaje():
    with pytest.raises(ValueError):
        informe.generar({"nombre": "P", "uso": "bodega", "comuna": "Santiago"}, HOY)
    with pytest.raises(ValueError):
        gen(elementos=[{"elemento": "losa", "u_declarado": 1}])


CONTRATO = ["# Informe de cumplimiento Art. 4.1.10 OGUC:", "## 1. Portada", "## 2. Descripción del proyecto",
            "### 2.1 Uso y emplazamiento", "### 2.2 Edificación", "### 2.3 Recorrido de la envolvente", "## 3. Metodología",
            "## 4. Exigencia A: envolvente", "### A.1 Techumbre", "### A.2 Muros perimetrales", "### A.3 Piso ventilado",
            "### A.4 Puertas", "### A.5 Ventanas por unidad habitacional", "### A.6 Sobrecimiento",
            "## 5. Exigencia B: condensación", "## 6. Exigencia C: infiltración y permeabilidad",
            "## 7. Exigencia D: ventilación", "## 8. Soluciones para lo que no cumple",
            "## 9. Resumen, supuestos y datos faltantes", "## 10. Origen de los datos", "## 11. Límites y fuentes oficiales"]
SCRIPT = ROOT / "scripts" / "informe.py"
EJEMPLO = ROOT / "examples" / "proyecto-ejemplo.yaml"


def _cli(*args):
    import subprocess
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], check=True, capture_output=True, text=True)


def test_titulos_del_contrato_en_orden():
    lineas = informe.generar(yaml.safe_load(EJEMPLO.read_text(encoding="utf-8")), HOY).splitlines()
    pos = []
    for t in CONTRATO:
        pos.append(next(i for i, l in enumerate(lineas) if l.startswith(t)))
    assert pos == sorted(pos)
    txt = "\n".join(lineas)
    assert txt.index("## 4. Exigencia A: envolvente") < txt.index("| Elemento | U proyecto (W/m²K) | U máx. (W/m²K) | Fuente de la exigencia | Estado |")
    assert "#### UH UH-1" in txt and "#### B: Muro perimetral" in txt


def test_salida_a_carpeta_escribe_informe_y_svg(tmp_path):
    proyecto = tmp_path / "p.yaml"
    proyecto.write_text(yaml.safe_dump({"nombre": "P", "uso": "residencial", "comuna": "Dalcahue", "elementos": [
        {"id": "muro", "elemento": "muro", "capas": [{"nombre": "OSB", "e_m": 0.0111, "lambda": 0.1, "mu": 371},
                                                     {"nombre": "EPS", "e_m": 0.078, "lambda": 0.0413, "mu": 35}]}]},
        allow_unicode=True), encoding="utf-8")
    _cli(proyecto, "--salida", f"{tmp_path / 'informe'}/")
    md = (tmp_path / "informe" / "informe.md").read_text(encoding="utf-8")
    assert (tmp_path / "informe" / "esquemas" / "muro-seccion.svg").read_text(encoding="utf-8").startswith("<svg")
    assert (tmp_path / "informe" / "esquemas" / "muro-glaser.svg").exists()
    assert "](esquemas/muro-seccion.svg)" in md and "](esquemas/muro-glaser.svg)" in md
    existente = tmp_path / "existente"
    existente.mkdir()
    _cli(proyecto, "--salida", existente)
    assert (existente / "informe.md").exists()


def test_salida_a_archivo_md_o_existente(tmp_path):
    _cli(EJEMPLO, "--salida", tmp_path / "x.md")
    assert (tmp_path / "x.md").read_text(encoding="utf-8").startswith("# Informe de cumplimiento")
    previo = tmp_path / "previo.txt"
    previo.write_text("viejo", encoding="utf-8")
    _cli(EJEMPLO, "--salida", previo)
    assert previo.read_text(encoding="utf-8").startswith("# Informe de cumplimiento")
    _cli(EJEMPLO, "--salida", tmp_path / "sin_sufijo")
    assert (tmp_path / "sin_sufijo").is_file()


def test_lambda_sin_fuente_es_supuesto_con_elemento_y_capa():
    m = {"elemento": "muro", "nombre": "Muro norte", "capas": [{"nombre": "OSB", "e_m": 0.011, "lambda": 0.1, "fuente": "ficha"},
                                                               {"nombre": "lana", "e_m": 0.1, "lambda": 0.04}]}
    txt = gen(elementos=[m])
    sup = txt.split("**Supuestos:**", 1)[1].split("**Datos faltantes:**", 1)[0]
    assert "Muro norte: λ o R sin fuente declarada en lana (capa 2)" in sup and "en OSB" not in sup


def test_faltantes_sin_ninguno():
    txt = gen(elementos=[MURO])
    faltan = txt.split("**Datos faltantes:**", 1)[1].split("**A revisar siempre:**", 1)[0]
    assert "Ninguno" not in faltan and "- Portada: falta dirección." in faltan


def test_columna_r_llena():
    assert "| aislante | 100 | 0,04 | 2,5 | ficha |" in gen(elementos=[MURO])


def test_zona_no_determinada_en_secciones_1_2_9_11():
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Arica"}, HOY)
    partes = {t: txt.split(t, 1)[1].split("\n## ", 1)[0] for t in ("## 1. Portada", "## 2. Descripción del proyecto",
                                                                      "## 9. Resumen", "## 11. Límites")}
    assert all("la zona térmica no está determinada" in v for v in partes.values())
    assert "## 4. Exigencia A" not in txt and "## 5. Exigencia B" not in txt


def test_sobrecimiento_pilotes_y_otras_exigencias_del_plan():
    txt = informe.generar({"nombre": "P", "uso": "residencial", "comuna": "Temuco", "elementos": [
        MURO, {"elemento": "sobrecimiento", "existe": False, "motivo": "casa sobre pilotes"}]}, HOY)
    a6 = txt.split("### A.6 Sobrecimiento", 1)[1].split("\n## ", 1)[0]
    assert "No aplica" in a6 and "1.A.6" in a6 and "casa sobre pilotes" in a6
    assert "Otra exigencia del plan: Art. 15 (DS 8/2023 MMA)" in txt
