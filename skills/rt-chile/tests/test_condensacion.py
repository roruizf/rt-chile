"""Condensación superficial e intersticial (Res. Ex. 1802), con valores resueltos a mano.

psat(θ) = 610,5·exp(17,269θ/(237,3+θ)) (θ >= 0) o 610,5·exp(21,875θ/(265,5+θ)) (θ < 0): planilla MINVU, Cálculos!CI4.
Interior 19 °C / 75 % → Pi = 0,75·psat(19) = 1647,1134 Pa (el mismo valor que guarda la planilla en Cálculos!CE20).
Dalcahue (Anexo 1): 3,5 °C / 98 % → Pe = 0,98·psat(3,5) = 768,9904 Pa.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills" / "rt-chile" / "scripts" / "condensacion.py"
SPEC = importlib.util.spec_from_file_location("_condensacion_test", SCRIPT)
c = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(c)

OSB = {"nombre": "OSB", "e_m": 0.0111, "lambda": 0.10, "mu": 200}
EPS = {"nombre": "EPS", "e_m": 0.078, "lambda": 0.0413, "mu": 60}
MURO = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, EPS, OSB]}]}
# capas de interior a exterior
DOS = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
    {"nombre": "capa de prueba 1", "e_m": 0.012, "lambda": 0.2, "mu": 50},
    {"nombre": "capa de prueba 2", "e_m": 0.1, "lambda": 0.04, "mu": 1}]}]}


def test_psat_expresion_de_la_planilla():
    assert c.psat(0) == pytest.approx(610.5)
    assert c.psat(19) == pytest.approx(2196.151243, abs=1e-5)
    assert c.psat(-5) == pytest.approx(401.180981, abs=1e-5)  # rama bajo 0 °C
    assert c.theta_de_psat(c.psat(12.3)) == pytest.approx(12.3)
    assert c.theta_de_psat(c.psat(-3.1)) == pytest.approx(-3.1)


def test_dalcahue_cli_condiciones_y_aviso():
    out = subprocess.run([sys.executable, str(SCRIPT), "/dev/stdin"], check=True, capture_output=True, text=True,
                         input=json.dumps({"comuna": "Dalcahue", "elemento": DOS})).stdout
    r = json.loads(out)
    assert (r["interior"]["t_c"], r["interior"]["hr_pct"]) == (19.0, 75.0)
    assert (r["clima"]["t_ext_c"], r["clima"]["hr_ext_pct"]) == (3.5, 98.0)
    assert any("planilla MINVU" in a and "memoria de cálculo" in a for a in r["avisos"])


def test_muro_los_coihues_theta_si():
    # Rt = 0,13 + 0,04 + 2·0,111 + 0,078/0,0413 = 2,280596; θsi = 19 − 0,13·15,5/Rt = 18,116468
    r = c.calcular(MURO, comuna="Dalcahue")
    a = r["secciones"]["A"]
    assert a["Rt"] == pytest.approx(2.280620, abs=1e-6)
    assert a["superficial"]["theta_si"] == pytest.approx(18.116468, abs=1e-4)
    assert r["secciones"]["B"] is None and any("sin puente térmico declarado" in x for x in r["avisos"])


def test_dos_capas_superficial_e_intersticial_a_mano():
    r = c.calcular(DOS, clima={"t_ext_c": 3.5, "hr_ext_pct": 98})
    a = r["secciones"]["A"]
    # Rt = 0,13 + 0,04 + 0,06 + 2,5 = 2,73; θsi = 19 − 0,13·15,5/2,73 = 18,261905; φsi = 1647,1134/psat(θsi) = 78,54 %
    s = a["superficial"]
    assert s["theta_si"] == pytest.approx(18.261905, abs=1e-6)
    assert s["pv_int"] == pytest.approx(1647.113432, abs=1e-5)
    assert s["phi_si_pct"] == pytest.approx(78.544540, abs=1e-5) and s["riesgo"] is False
    i1, i2 = a["intersticial"]["interfaces"]
    # interfaz 1 (cara interior de la capa exterior): R' = 0,04 + 2,5; θ = 3,5 + 2,54·15,5/2,73 = 17,921245
    # Sd: 0,1·1 = 0,1 (exterior) y 0,012·50 = 0,6; pv = Pe + 0,1/0,7·(Pi − Pe) = 894,4366
    assert (i1["posicion"], i1["capa"]) == (1, "capa de prueba 2")
    assert i1["theta"] == pytest.approx(17.921245, abs=1e-6)
    assert i1["pv"] == pytest.approx(894.436552, abs=1e-5) and i1["psat"] == pytest.approx(2052.637962, abs=1e-5)
    assert i2["theta"] == pytest.approx(s["theta_si"]) and i2["pv"] == pytest.approx(s["pv_int"])  # superficie interior
    assert a["intersticial"]["riesgo"] is False and r["riesgo"] is False


def test_riesgo_intersticial_con_barrera_exterior():
    # capa exterior muy cerrada (Sd 100 m): pv ≈ Pi en la interfaz fría → condensa
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
        {"nombre": "yeso", "e_m": 0.01, "lambda": 0.25, "mu": 8},
        {"nombre": "lana", "e_m": 0.1, "lambda": 0.04, "mu": 1},
        {"nombre": "lámina exterior", "e_m": 0.001, "lambda": 0.2, "sd_m": 100}]}]}
    r = c.calcular(m, clima={"t_ext_c": 0, "hr_ext_pct": 90})
    assert r["secciones"]["A"]["intersticial"]["riesgo"] is True and r["riesgo"] is True


def test_mu_faltante_no_se_inventa():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, {"nombre": "EPS sin μ", "e_m": 0.078, "lambda": 0.0413}, OSB]}]}
    r = c.calcular(m, comuna="Dalcahue")
    assert r["secciones"]["A"]["intersticial"] is None
    assert any("EPS sin μ" in f for f in r["faltantes"]) and r["riesgo"] is None
    assert r["secciones"]["A"]["superficial"]["theta_si"] == pytest.approx(18.116468, abs=1e-4)


def test_excepcion_1_interior_mu_infinito():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [{"nombre": "barrera", "e_m": 0.0002, "lambda": 0.2, "mu": "inf"}, EPS, OSB]}]}
    r = c.calcular(m, comuna="Dalcahue")
    assert "1.3-1" in r["excepciones_aplicadas"]
    assert r["secciones"]["A"]["intersticial"]["exceptuado"] is True


def test_excepcion_2_revestimiento_ventilado_fuera():
    ext = {"nombre": "tinglado", "e_m": 0.02, "lambda": 0.13, "mu": 50, "exterior_ventilado": True}
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, EPS, OSB, ext]}]}
    r = c.calcular(m, comuna="Dalcahue")
    assert "1.3-2" in r["excepciones_aplicadas"]
    assert r["secciones"]["A"]["Rt"] == pytest.approx(2.280620, abs=1e-6)  # igual que sin el tinglado


def test_excepcion_4_puntual_y_secciones_a_b():
    pie = {"nombre": "pie derecho", "e_m": 0.078, "lambda": 0.13, "mu": 50}
    m = {"elemento": "muro", "secciones": [{"fraccion": 0.85, "capas": [OSB, EPS, OSB]},
                                           {"fraccion": 0.15, "capas": [OSB, pie, OSB]}]}
    r = c.calcular(m, comuna="Dalcahue")
    assert r["secciones"]["A"]["indice"] == 1 and r["secciones"]["B"]["indice"] == 2
    assert r["secciones"]["B"]["Rt"] < r["secciones"]["A"]["Rt"]
    m["secciones"][1] = dict(m["secciones"][1], fraccion=0.08, puntual=True)
    m["secciones"][0] = dict(m["secciones"][0], fraccion=0.92)
    r = c.calcular(m, comuna="Dalcahue")
    assert "1.3-4" in r["excepciones_aplicadas"] and r["secciones"]["B"] is None


def test_hotel_no_aplica_y_moho():
    assert c.calcular(MURO, comuna="Dalcahue", uso="hotel")["aplica"] is False
    r = c.calcular(DOS, clima={"t_ext_c": 3.5, "hr_ext_pct": 98}, moho=True)
    assert r["phi_crit_pct"] == 80 and r["secciones"]["A"]["superficial"]["riesgo"] is False  # 78,54 % < 80 %


def test_clima_faltante_y_condiciones_csv():
    r = c.calcular(MURO)
    assert r["secciones"]["A"] is None and any("clima exterior" in f for f in r["faltantes"])
    assert c.condiciones() == {"t_int_c": 19, "hr_int_pct": 75, "phi_crit_pct": 100, "phi_moho_pct": 80,
                               "mu_infinito": 1000000}
