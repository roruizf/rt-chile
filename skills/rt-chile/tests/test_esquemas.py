"""esquemas.py: SVG de sección de capas y de Glaser, deterministas y seguros."""
import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "rt-chile" / "scripts"
NS = "{http://www.w3.org/2000/svg}"


def _mod(nombre):
    spec = importlib.util.spec_from_file_location(f"_esq_test_{nombre}", SCRIPTS / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


esq, cond = _mod("esquemas"), _mod("condensacion")
OSB = {"nombre": "OSB", "e_m": 0.0111, "lambda": 0.10, "mu": 371}
EPS = {"nombre": "EPS", "e_m": 0.078, "lambda": 0.0413, "mu": 35}
MURO = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, EPS, OSB]}]}


def test_cli_seccion_empieza_con_svg():
    out = subprocess.run([sys.executable, str(SCRIPTS / "esquemas.py"), "/dev/stdin"], check=True, capture_output=True,
                         text=True, input=json.dumps({"tipo": "seccion", "elemento": MURO})).stdout
    assert out.startswith("<svg") and 'xmlns="http://www.w3.org/2000/svg"' in out


def test_seccion_un_rect_por_capa_y_determinista():
    a, b = esq.seccion_svg(MURO, "Muro"), esq.seccion_svg(MURO, "Muro")
    assert a == b
    raiz = ET.fromstring(a)
    rects = raiz.findall(f"{NS}rect")[1:]  # el primero es el fondo
    assert len(rects) == 3
    anchos = [float(r.get("width")) for r in rects]
    assert anchos[1] > anchos[0] == anchos[2]  # proporcional al espesor


def test_capa_de_espesor_cero_y_camara_visibles():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, {"nombre": "barrera", "e_m": 0}, {"nombre": "cámara", "R": 0.17}, EPS]}]}
    rects = ET.fromstring(esq.seccion_svg(m)).findall(f"{NS}rect")[1:]
    assert [float(r.get("width")) for r in rects][1:3] == [esq.MIN_PX, esq.MIN_PX]


def test_escape_sin_script_ni_href():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [dict(OSB, nombre='<script>alert("x")</script> & "OSB"')]}]}
    s = esq.seccion_svg(m)
    assert "<script" not in s and "href" not in s and "&lt;script&gt;" in s and "&amp;" in s
    ET.fromstring(s)


def test_glaser_dos_polilineas_y_riesgo():
    r = cond.calcular(MURO, comuna="Dalcahue")
    g = esq.glaser_svg(r)
    assert g == esq.glaser_svg(r)
    raiz = ET.fromstring(g)
    lineas = raiz.findall(f"{NS}polyline")
    assert sorted(p.get("class") for p in lineas) == ["psat", "pv"]
    assert len(lineas[0].get("points").split()) == 4  # 3 interfaces + superficie exterior
    assert len(raiz.findall(f"{NS}circle")) == 1  # la interfaz fría del OSB exterior condensa
    assert "<script" not in g


def test_glaser_sin_intersticial():
    sin_mu = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, {"nombre": "EPS", "e_m": 0.078, "lambda": 0.0413}]}]}
    g = esq.glaser_svg(cond.calcular(sin_mu, comuna="Dalcahue"))
    assert "sin cálculo intersticial: falta dato" in g and "<polyline" not in g
    exc = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [{"nombre": "barrera", "e_m": 0.0002, "lambda": 0.2, "mu": "inf"}, EPS]}]}
    assert "exceptuado" in esq.glaser_svg(cond.calcular(exc, comuna="Dalcahue"))
    ET.fromstring(g)


def test_glaser_eje_sd_pv_colineal_y_determinista():
    r = cond.calcular(MURO, comuna="Dalcahue")
    g = esq.glaser_svg(r, elemento=MURO)
    assert g == esq.glaser_svg(r, elemento=MURO)
    assert "S'd [m]" in g
    raiz = ET.fromstring(g)
    pv = next(p for p in raiz.findall(f"{NS}polyline") if p.get("class") == "pv")
    pts = [tuple(map(float, q.split(","))) for q in pv.get("points").split()]
    assert len(pts) == 4
    (xa, ya), (xb, yb) = pts[0], pts[-1]
    for x, yv in pts[1:-1]:  # colineal: dentro del redondeo de 2 decimales
        assert abs((yv - ya) * (xb - xa) - (yb - ya) * (x - xa)) < 0.01 * abs(xb - xa) * 2
    # x por S'd: OSB interior 0,0111·371 = 4,1181 m de 10,9662 m totales
    assert abs((pts[1][0] - xa) / (xb - xa) - 4.1181 / 10.9662) < 1e-3
    assert esq.glaser_svg(r) != g  # sin elemento sigue equiespaciado
