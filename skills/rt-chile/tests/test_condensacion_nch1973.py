"""condensacion.py: todas las secciones (NCh 1973 5.1/6.1), subcapas (6.4.1) y mobiliario (Res. Ex. 1802 Anexo 2)."""
import importlib.util
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cond_1973", SKILL / "scripts" / "condensacion.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

CLIMA = {"t_ext_c": 3.5, "hr_ext_pct": 98}
YESO = {"nombre": "yeso", "e_m": 0.015, "lambda": 0.26, "mu": 8}
PE = {"nombre": "polietileno", "e_m": 0.0002, "R": 0, "mu": 400000}
OSB = {"nombre": "OSB", "e_m": 0.011, "lambda": 0.14, "mu": 150}
FIELTRO = {"nombre": "fieltro", "e_m": 0.001, "R": 0, "mu": 50}


def _lana(e):
    return {"nombre": "lana", "e_m": e, "lambda": 0.04, "mu": 1}


# Sección 2 (intermedia en Rt) sin barrera de vapor: condensa aunque A y B no.
MURO = {"elemento": "muro", "secciones": [
    {"fraccion": 0.80, "capas": [YESO, PE, _lana(0.09), OSB, FIELTRO]},
    {"fraccion": 0.08, "capas": [YESO, _lana(0.05), {"nombre": "aire", "e_m": 0.04, "R": 0.18, "mu": 1}, OSB, FIELTRO]},
    {"fraccion": 0.12, "capas": [YESO, PE, {"nombre": "pino", "e_m": 0.09, "lambda": 0.104, "mu": 40}, OSB, FIELTRO]}]}


def test_seccion_intermedia_con_riesgo_se_detecta():
    r = c.calcular(MURO, clima=CLIMA)
    assert r["riesgo"] is False  # A y B (Res. Ex. 1802, planilla) sin riesgo
    assert r["riesgo_todas_secciones"] is True
    assert [t["indice"] for t in r["todas_las_secciones"] if t["riesgo_intersticial"]] == [2]
    assert any("5.1 y 6.1" in a for a in r["avisos"])


def test_subcapas_detectan_condensacion_dentro_del_aislante():
    el = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
        YESO, _lana(0.15), {"nombre": "membrana", "e_m": 0.001, "R": 0, "mu": 20000}]}]}
    sub = c.calcular(el, clima=CLIMA)["secciones"]["A"]["intersticial"]["riesgo_subcapas"]
    assert sub == {"riesgo": True, "capas_con_condensacion_interna": ["lana"]}


def test_mobiliario_usa_rsi_025_en_superficial():
    con = c.calcular(MURO, clima=CLIMA, mobiliario=True)["secciones"]["B"]["superficial"]
    sin = c.calcular(MURO, clima=CLIMA)["secciones"]["B"]["superficial"]
    assert con["theta_si"] < sin["theta_si"] and con["phi_si_pct"] > sin["phi_si_pct"]
