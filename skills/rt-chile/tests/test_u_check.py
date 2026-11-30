import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("u_check", Path(__file__).resolve().parents[1] / "scripts" / "u_check.py")
u = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(u)

# λ ilustrativos entregados "por el usuario" (no provienen de la NCh 853)
YESO = {"e_m": 0.015, "lambda": 0.25}
LANA = {"e_m": 0.10, "lambda": 0.04}
OSB = {"e_m": 0.011, "lambda": 0.10}


def test_homogenea_a_mano():
    # Rt = 0.13 + 0.06 + 2.5 + 0.11 + 0.04 = 2.84 -> U = 0.352
    r = u.calcular({"elemento": "muro", "zona": "F", "secciones": [{"fraccion": 1, "capas": [YESO, LANA, OSB]}]})
    assert r["Rt"] == pytest.approx(2.84, abs=1e-3) and r["U"] == pytest.approx(0.352, abs=1e-3)
    assert r["U_max"] == 0.45 and r["cumple"] is True


def test_exigencias_por_uso():
    assert u.exigencia("muro", "D", "residencial") == 0.80
    assert u.exigencia("muro", "D", "educacion") == 0.60   # Tabla 10 difiere en muros
    assert u.exigencia("muro", "D", "hotel") == 0.80       # hotel = residencial (Tabla 1)
    assert u.exigencia("techumbre", "H", "salud") == 0.25
    assert u.exigencia("puerta_opaca", "A", "residencial") is None


def test_heterogenea_limites():
    pie = {"e_m": 0.10, "lambda": 0.13}  # pie derecho de madera en la capa de aislación
    r = u.calcular({"elemento": "muro", "secciones": [
        {"fraccion": 0.85, "capas": [YESO, LANA, OSB]},
        {"fraccion": 0.15, "capas": [YESO, pie, OSB]}]})
    assert r["limite_superior_Rt"] >= r["Rt"] >= r["limite_inferior_Rt"]
    assert r["calculo_valido"] and 0 <= r["error_relativo"] <= 0.2


def test_techo_usa_rsi_ascendente_y_educacion():
    r = u.calcular({"elemento": "techumbre", "zona": "D", "uso": "educacion",
                    "secciones": [{"fraccion": 1, "capas": [{"R": 2.4}]}]})
    assert r["Rsi"] == 0.10 and r["Rt"] == pytest.approx(2.54) and r["U_max"] == 0.38 and r["cumple"] is False


def test_validaciones():
    with pytest.raises(ValueError):
        u.calcular({"elemento": "muro", "secciones": [{"fraccion": 0.5, "capas": [YESO]}]})


PINO = {"nombre": "pino oregón 45 mm", "e_m": 0.045, "lambda": 0.14}


def test_puerta_los_coihues_zona_g():
    # Rt = 0.13 + 0.04 + 0.045/0.14 = 0.4914 -> U = 2.035 (Rsi/Rse de muro, criterio declarado)
    r = u.calcular({"elemento": "puerta", "zona": "G", "secciones": [{"fraccion": 1, "capas": [PINO]}]})
    assert (r["U"], r["U_max"], r["cumple"]) == (2.035, 1.7, False)
    assert (r["Rsi"], r["Rse"]) == (0.13, 0.04)
    assert any("criterio declarado" in a for a in r["avisos"])
    assert any("NCh 3076" in a and "NCh 3137" in a and "loscat-e14" in a for a in r["avisos"])
    assert "R100_exigido" not in r


def test_puerta_zona_a_sin_exigencia():
    r = u.calcular({"elemento": "puerta", "zona": "A", "secciones": [{"fraccion": 1, "capas": [PINO]}]})
    assert r["U_max"] is None and r["cumple"] is None
    assert any("sin exigencia" in a for a in r["avisos"])


def test_capa_de_espesor_cero_en_dos_secciones():
    pie = {"e_m": 0.10, "lambda": 0.13}
    cero = {"nombre": "barrera de vapor", "e_m": 0}  # sin λ
    base = u.calcular({"elemento": "muro", "secciones": [
        {"fraccion": 0.85, "capas": [YESO, LANA, OSB]}, {"fraccion": 0.15, "capas": [YESO, pie, OSB]}]})
    con = u.calcular({"elemento": "muro", "secciones": [
        {"fraccion": 0.85, "capas": [YESO, cero, LANA, OSB]}, {"fraccion": 0.15, "capas": [YESO, cero, pie, OSB]}]})
    assert con["U"] == base["U"] and con["Rt"] == base["Rt"]
    assert con["capas"][0][1]["R"] == 0.0


def test_espesor_negativo_y_lambda_cero():
    with pytest.raises(ValueError):
        u.r_capa({"e_m": -0.01, "lambda": 0.04})
    with pytest.raises(ValueError):
        u.r_capa({"e_m": 0.01, "lambda": 0})


def test_capas_r_es_e_sobre_lambda():
    r = u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [YESO, LANA, OSB, {"R": 0.17}]}]})
    assert [c["R"] for c in r["capas"][0]] == [0.06, 2.5, 0.11, 0.17]


def test_r100_eps_100mm_muro_zona_g():
    eps = {"nombre": "EPS 100 mm", "e_m": 0.10, "lambda": 0.04, "aislante": True}
    r = u.calcular({"elemento": "muro", "zona": "G", "secciones": [{"fraccion": 1, "capas": [YESO, eps, OSB]}]})
    assert (r["R100_aislante"], r["R100_exigido"], r["fuente_r100"], r["cumple_r100"]) == (250.0, 250.0, "DS 15 Tabla 2", True)
    e = u.calcular({"elemento": "muro", "zona": "A", "uso": "educacion", "secciones": [{"fraccion": 1, "capas": [eps]}]})
    assert (e["R100_exigido"], e["fuente_r100"]) == (50.0, "DS 15 Tabla 11")


def test_sin_aislante_o_sin_zona_no_agrega_r100():
    assert "R100_exigido" not in u.calcular({"elemento": "muro", "zona": "G", "secciones": [{"fraccion": 1, "capas": [LANA]}]})
    eps = {"e_m": 0.10, "lambda": 0.04, "aislante": True}
    assert "R100_exigido" not in u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [eps]}]})
