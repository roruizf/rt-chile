"""u_check y condensacion: Tabla 8 (cámaras), 5.9.3 (ligeramente ventilada) y Tabla 9 (entretecho) de la NCh 853:2021."""
import importlib.util
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]


def _mod(nombre):
    spec = importlib.util.spec_from_file_location("t853_" + nombre, SKILL / "scripts" / (nombre + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


u = _mod("u_check")
c = _mod("condensacion")
YESO = {"nombre": "yeso", "e_m": 0.015, "lambda": 0.26}
LANA = {"nombre": "lana", "e_m": 0.1, "lambda": 0.04}


def test_tabla_8_valores_e_interpolacion():
    assert u.r_camara(25, "horizontal") == pytest.approx(0.18)
    assert u.r_camara(50, "descendente") == pytest.approx(0.21)
    assert u.r_camara(12.5, "ascendente") == pytest.approx(0.155)  # entre 10 (0,15) y 15 (0,16)
    assert u.r_camara(20, "descendente") == pytest.approx(0.18)    # entre 15 (0,17) y 25 (0,19)
    with pytest.raises(ValueError):
        u.r_camara(400, "horizontal")


def test_camara_en_muro_usa_flujo_horizontal_y_en_techo_ascendente():
    cam = {"nombre": "cámara", "camara_aire": True, "e_m": 0.05}
    muro = u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [YESO, LANA, cam]}]})
    techo = u.calcular({"elemento": "techumbre", "secciones": [{"fraccion": 1, "capas": [YESO, LANA, cam]}]})
    assert muro["capas"][0][2]["R"] == pytest.approx(0.18) and techo["capas"][0][2]["R"] == pytest.approx(0.16)
    with pytest.raises(ValueError):
        u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
            YESO, dict(cam, baja_emisividad=True)]}]})


def _muro_ventilado(aberturas):
    capas = [YESO, LANA, {"nombre": "cámara", "camara_aire": True, "e_m": 0.025, "exterior_ventilado": True},
             {"nombre": "siding", "e_m": 0.012, "lambda": 0.14, "exterior_ventilado": True}]
    p = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": capas}]}
    if aberturas is not None:
        p["aberturas_camara_mm2"] = aberturas
    return u.calcular(p)


def test_camara_ligeramente_ventilada_interpola():
    nve, ve = _muro_ventilado(500)["Rt"], _muro_ventilado(1500)["Rt"]
    assert nve == pytest.approx(0.13 + 0.04 + 0.015 / 0.26 + 2.5 + 0.18 + 0.012 / 0.14, abs=1e-3)
    assert ve == pytest.approx(_muro_ventilado(None)["Rt"]) == pytest.approx(0.13 + 0.13 + 0.015 / 0.26 + 2.5, abs=1e-3)
    assert _muro_ventilado(1000)["Rt"] == pytest.approx((nve + ve) / 2, abs=2e-3)


def test_entretecho_ventilado_tabla_9():
    base = {"elemento": "techumbre", "secciones": [{"fraccion": 1, "capas": [YESO, LANA]}]}
    sin = u.calcular(base)
    con = u.calcular(dict(base, entretecho_ventilado="lamina_o_tejas_con_fieltro"))
    assert con["Rt"] == pytest.approx(sin["Rt"] + 0.2, abs=1e-3) and con["Rse"] == sin["Rse"]
    with pytest.raises(ValueError):
        u.calcular(dict(base, entretecho_ventilado="paja"))
    with pytest.raises(ValueError):
        u.calcular(dict(base, elemento="muro", entretecho_ventilado="placas_y_fieltro"))


def test_condensacion_acepta_camara_sin_r():
    el = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
        dict(YESO, mu=8), dict(LANA, mu=1), {"nombre": "cámara", "camara_aire": True, "e_m": 0.025, "mu": 1},
        {"nombre": "OSB", "e_m": 0.011, "lambda": 0.14, "mu": 150}]}]}
    r = c.calcular(el, clima={"t_ext_c": 3.5, "hr_ext_pct": 98})
    assert r["secciones"]["A"]["Rt"] == pytest.approx(0.13 + 0.04 + 0.015 / 0.26 + 2.5 + 0.18 + 0.011 / 0.14, abs=1e-3)


def test_espacio_no_calefaccionado_5_10_3():
    e = {"area_interior_m2": 15, "volumen_m3": 40,
         "elementos_exteriores": [{"area_m2": 30, "U": 1.5}, {"area_m2": 12}]}  # el segundo toma U = 2
    ru = u.r_espacio_no_calefaccionado(e)
    assert ru == pytest.approx(15 / (30 * 1.5 + 12 * 2 + 0.33 * 3 * 40))
    base = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [YESO, LANA]}]}
    assert u.calcular(dict(base, espacio_no_calefaccionado=e))["Rt"] == pytest.approx(
        u.calcular(base)["Rt"] + ru, abs=1e-3)


def test_tabla_7_coincide_con_res1802_anexo2():
    import csv
    with (SKILL / "data" / "res1802_anexo2_rs.csv").open(encoding="utf-8") as f:
        res = {r["direccion_flujo"]: (float(r["rsi_m2k_w"]), float(r["rse_m2k_w"])) for r in csv.DictReader(f)}
    nch = {}
    for r in u._tabla_853():
        if r["tabla"] == "superficial":
            nch.setdefault(r["flujo"], {})[r["caso"]] = float(r["r_m2k_w"])
    for flujo in ("ascendente", "horizontal", "descendente"):
        assert res[flujo] == (nch[flujo]["rsi"], nch[flujo]["rse"])
