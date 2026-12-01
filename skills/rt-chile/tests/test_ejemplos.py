"""Ejemplos versionados: Casa Los Coihues (Dalcahue) y edificio ficticio en Temuco con varias UH."""
import datetime as dt
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import informe  # noqa: E402

HOY = dt.date(2026, 11, 30)
EJ = ROOT / "examples"
TITULOS = ["## 1. Portada", "## 2. Descripción del proyecto", "### 2.1 Uso y emplazamiento", "### 2.2 Edificación",
           "### 2.3 Recorrido de la envolvente", "## 3. Metodología", "## 4. Exigencia A: envolvente", "### A.1 Techumbre",
           "### A.2 Muros perimetrales", "### A.3 Piso ventilado", "### A.4 Puertas", "### A.5 Ventanas por unidad habitacional",
           "### A.6 Sobrecimiento", "## 5. Exigencia B: condensación", "## 6. Exigencia C: infiltración y permeabilidad",
           "## 7. Exigencia D: ventilación", "## 8. Soluciones para lo que no cumple", "## 9. Resumen, supuestos y datos faltantes",
           "## 10. Origen de los datos", "## 11. Límites y fuentes oficiales"]


def _datos(nombre):
    p = yaml.safe_load((EJ / nombre).read_text(encoding="utf-8"))
    p["_base"] = str(EJ)
    return p


def _informe(nombre):
    return informe.generar(_datos(nombre), HOY)


def _seccion(txt, titulo):
    return txt.split(titulo, 1)[1].split("\n## ", 1)[0].split("\n### ", 1)[0]


def test_titulos_en_orden_en_ambos_ejemplos():
    for nombre in ("los-coihues.yaml", "edificio-ejemplo.yaml"):
        lineas = _informe(nombre).splitlines()
        pos = [lineas.index(t) for t in TITULOS]
        assert pos == sorted(pos), nombre


def test_los_coihues_puerta_muro_y_pilotes():
    txt = _informe("los-coihues.yaml")
    assert "| Puertas exteriores (2) | 2,035 | 1,7 | DS 15 Tabla 1 | **No cumple** |" in txt
    assert "U proyecto 0,438 W/m²K" in _seccion(txt, "### A.2 Muros perimetrales")
    a6 = _seccion(txt, "### A.6 Sobrecimiento")
    assert "No aplica" in a6 and "pilotes" in a6


def test_los_coihues_b_por_tipo_soluciones_y_resumen():
    txt = _informe("los-coihues.yaml")
    for tipo in ("Techumbre", "Muro perimetral", "Piso ventilado"):
        assert txt.count(f"#### B: {tipo}\n") == 1
    sol = txt.split("## 8. Soluciones para lo que no cumple", 1)[1].split("\n## ", 1)[0]
    muro = sol.split("**Muro perimetral (U", 1)[1].split("\n\n**", 1)[0]
    assert muro.count("\n- ") >= 2
    piso = sol.split("**Piso ventilado (U", 1)[1].split("\n\n**", 1)[0]
    assert "Terciado" not in piso and "λ ilustrativas" in piso  # sin aislante: capa nueva, no terciado más grueso
    res = txt.split("## 9. Resumen, supuestos y datos faltantes", 1)[1].split("\n## ", 1)[0]
    assert "Ninguno" not in res
    sup = res.split("**Supuestos:**", 1)[1].split("**Datos faltantes:**", 1)[0]
    assert "λ o R sin fuente declarada en EPS 78 mm" in sup and "Pino oregón 45 mm" in sup  # λ como supuestos


def test_los_coihues_sin_nombres_privados():
    texto = (EJ / "los-coihues.yaml").read_text(encoding="utf-8")
    assert "Dalcahue" in texto
    privados = ["Cas" + "tro", "Arau" + "caria", "Impe" + "rio", "Casa " + "Do"]
    assert not any(n in texto for n in privados)


def test_edificio_uh_bodega_y_plan():
    datos = _datos("edificio-ejemplo.yaml")
    txt = informe.generar(datos, HOY)
    assert txt.count("#### UH ") == len(datos["unidades"]) >= 3
    exentos = [l for l in txt.splitlines() if l.startswith("Recintos dentro de la envolvente exentos de A.5")][0]
    assert "Bodega" in exentos and "Estacionamiento" not in exentos
    a5 = txt.split("### A.5 Ventanas por unidad habitacional", 1)[1].split("### A.6", 1)[0]
    assert a5.count("Régimen: plan (pda-temuco-ds8-2025") == len(datos["unidades"])
    assert "| Sur | 2,8 | 30 | 28 | **No cumple** |" in a5


def test_los_coihues_a_carpeta_con_svg(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "scripts" / "informe.py"), str(EJ / "los-coihues.yaml"), "--salida",
                    f"{tmp_path / 'lc'}/"], check=True, capture_output=True)
    assert (tmp_path / "lc" / "informe.md").stat().st_size > 0
    svgs = sorted(p.name for p in (tmp_path / "lc" / "esquemas").glob("*.svg"))
    assert "muro-seccion.svg" in svgs and "muro-glaser.svg" in svgs
