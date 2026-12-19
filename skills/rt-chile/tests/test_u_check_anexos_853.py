"""NCh 853:2021 Anexos D (cámaras), F (correcciones) y G (λ de materiales) en u_check y condensacion."""
import csv
import importlib.util
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]


def _mod(nombre):
    spec = importlib.util.spec_from_file_location("ax853_" + nombre, SKILL / "scripts" / (nombre + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


u = _mod("u_check")
c = _mod("condensacion")


def test_tabla_g1_completa_y_busqueda():
    with (SKILL / "data" / "nch853_2021_conductividades.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert len(filas) == 152 and all(r["fuente"] == "nch853" for r in filas)
    assert u.lambda_material("Yeso-cartón", 650)[0] == pytest.approx(0.24)
    assert u.lambda_material("yeso carton", 870)[0] == pytest.approx(0.31)          # sin tildes ni guion
    assert u.lambda_material("OSB")[0] == pytest.approx(0.14)                        # una sola fila
    assert u.lambda_material("Madera pino insigne")[0] == pytest.approx(0.104)
    assert u.lambda_material("Poliestireno expandido", 15)[0] == pytest.approx(0.0413)
    assert u.lambda_material("Hormigón de fibras de madera", 450)[0] == pytest.approx(0.14)  # dentro del rango
    lam, cita = u.lambda_material("Poliestireno expandido", 12)                      # entre 10 y 15: λ mayor
    assert lam == pytest.approx(0.0430) and "mayor" in cita
    assert u.lambda_material("Mármol", 2600)[0] == pytest.approx(3.5)                # rango de λ: valor alto
    with pytest.raises(ValueError):
        u.lambda_material("Poliestireno expandido")                                  # falta densidad
    with pytest.raises(ValueError):
        u.lambda_material("Kriptonita", 100)


def test_capa_por_material_en_u_y_condensacion():
    capas = [{"nombre": "yeso", "material": "Yeso-cartón", "densidad": 650, "e_m": 0.015, "mu": 8},
             {"nombre": "lana", "material": "Lana de vidrio", "e_m": 0.1, "mu": 1, "aislante": True},
             {"nombre": "OSB", "material": "OSB", "e_m": 0.011, "mu": 150}]
    rt = 0.13 + 0.04 + 0.015 / 0.24 + 0.1 / 0.042 + 0.011 / 0.14
    r = u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": capas}]})
    assert r["Rt"] == pytest.approx(rt, abs=1e-3) and any("Tabla G.1" in a for a in r["avisos"])
    rc = c.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": capas}]},
                    clima={"t_ext_c": 3.5, "hr_ext_pct": 98})
    assert rc["secciones"]["A"]["Rt"] == pytest.approx(rt, abs=1e-3)


@pytest.mark.parametrize("flujo", ["ascendente", "horizontal", "descendente"])
def test_anexo_d_reproduce_tabla_8(flujo):
    for r in u._tabla_853():
        if r["tabla"] == "camara_no_ventilada" and r["flujo"] == flujo and float(r["espesor_mm"]) > 0:
            d = float(r["espesor_mm"]) / 1000
            assert u.r_camara_anexo_d(d, flujo, 0.9, 0.9) == pytest.approx(float(r["r_m2k_w"]), abs=0.005)


def test_camara_con_foil_por_anexo_d():
    foil = {"nombre": "cámara", "camara_aire": True, "e_m": 0.025, "emisividades": [0.9, 0.05]}
    r = u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [foil]}]})
    assert r["capas"][0][0]["R"] > 0.5 > u.r_camara(25, "horizontal")  # la cara reflectante sube mucho la R
    with pytest.raises(ValueError):
        u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
            {"camara_aire": True, "e_m": 0.025, "baja_emisividad": True}]}]})


BASE = {"elemento": "techumbre", "zona": "D", "secciones": [{"fraccion": 1, "capas": [
    {"nombre": "losa", "e_m": 0.15, "lambda": 1.63},
    {"nombre": "XPS", "e_m": 0.08, "lambda": 0.034, "aislante": True}]}]}


def _rt():
    return 0.10 + 0.04 + 0.15 / 1.63 + 0.08 / 0.034


def test_anexo_f_huecos_fijaciones_y_techo_invertido():
    f2 = ((0.08 / 0.034) / _rt()) ** 2
    sin = u.calcular(BASE)
    h = u.calcular(dict(BASE, huecos_nivel=2))
    assert h["delta_U"] == pytest.approx(0.04 * f2, abs=1e-4)
    assert h["U_corregido"] == pytest.approx(sin["U"] + 0.04 * f2, abs=1e-3)
    fij = {"lambda": 50, "area_mm2": 12.6, "por_m2": 4, "d1_m": 0.08}
    rf = u.calcular(dict(BASE, fijaciones_metalicas=fij))
    assert rf["delta_U"] == pytest.approx(0.8 * 50 * 12.6e-6 * 4 / 0.08 * f2, abs=1e-4)
    emp = u.calcular(dict(BASE, fijaciones_metalicas=dict(fij, d1_m=0.04, d0_m=0.08)))
    r1f = (0.04 / 0.034)
    assert emp["delta_U"] == pytest.approx(0.8 * 0.5 * 50 * 12.6e-6 * 4 / 0.04 * (r1f / _rt()) ** 2, abs=1e-4)
    assert u.calcular(dict(BASE, fijaciones_metalicas=dict(fij, **{"lambda": 0.5})))["delta_U"] == 0
    ti = u.calcular(dict(BASE, techo_invertido={"p_mm_dia": 2.0}))
    assert ti["delta_U"] == pytest.approx(2.0 * 0.04 * f2, abs=1e-4)
    with pytest.raises(ValueError):
        u.calcular(dict(BASE, elemento="muro", techo_invertido={"p_mm_dia": 2.0}))


def test_cumple_usa_u_corregido():
    p = dict(BASE, huecos_nivel=2)
    r = u.calcular(p)
    assert r["cumple"] == (r["U_corregido"] <= r["U_max"] + 1e-9)


def test_anexo_d4_camara_pequena():
    ancha = u.r_camara_anexo_d(0.05, "horizontal", 0.9, 0.9)
    angosta = u.r_camara_anexo_d(0.05, "horizontal", 0.9, 0.9, ancho_m=0.1)
    assert angosta > ancha                                          # menos radiación en un hueco angosto
    assert u.r_camara_anexo_d(0.05, "horizontal", 0.9, 0.9, ancho_m=10) == pytest.approx(ancha)  # b >= 10 d: D.2


def _integral_triangulo(r0, ra, rb, rc, n=400):
    s = m = 0
    for i in range(n):
        for j in range(n - i):
            a, b = (i + 1 / 3) / n, (j + 1 / 3) / n
            s += 1 / (r0 + a * ra + b * rb + (1 - a - b) * rc)
            m += 1
    return s / m


@pytest.mark.parametrize("forma,vertices", [("triangular_max_vertice", (3.0, 0, 0)),
                                            ("triangular_min_vertice", (0, 3.0, 3.0)),
                                            ("triangular_distintos", (0, 1.2, 3.0))])
def test_anexo_e_formulas_coinciden_con_integral(forma, vertices):
    r1 = 1.2 if forma == "triangular_distintos" else None
    assert u.u_espesor_variable_parte(forma, 2.0, 3.0, r1) == pytest.approx(
        _integral_triangulo(2.0, *vertices), rel=2e-3)


def test_anexo_e_en_calcular():
    from math import log
    p = {"elemento": "techumbre", "secciones": [{"fraccion": 1, "capas": [{"nombre": "losa", "e_m": 0.15, "lambda": 1.63},
                                                                          {"nombre": "XPS", "e_m": 0.08, "lambda": 0.034}]}],
         "espesor_variable": {"lambda": 0.06, "partes": [{"forma": "rectangular", "area_m2": 30, "d2_m": 0.1},
                                                         {"forma": "triangular_max_vertice", "area_m2": 10, "d2_m": 0.1}]}}
    r = u.calcular(p)
    r0, r2 = 0.10 + 0.04 + 0.15 / 1.63 + 0.08 / 0.034, 0.1 / 0.06
    u_esp = (30 * log(1 + r2 / r0) / r2 + 10 * 2 / r2 * ((1 + r0 / r2) * log(1 + r2 / r0) - 1)) / 40
    assert r["U"] == pytest.approx(u_esp, abs=1e-3) and r["espesor_variable"]["R0"] == pytest.approx(r0, abs=1e-3)
    p["espesor_variable"]["partes"][0]["pendiente_pct"] = 8
    assert u.calcular(p)["calculo_valido"] is False


def test_techo_invertido_lluvia_por_defecto():
    r = u.calcular(dict(BASE, techo_invertido={}))
    f2 = ((0.08 / 0.034) / _rt()) ** 2
    assert r["delta_U"] == pytest.approx(3 * 0.04 * f2, abs=1e-4) and any("Tabla B.7" in a for a in r["avisos"])
