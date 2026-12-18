"""u_check.py aplica las condiciones del método simplificado de la NCh 853:2021 (5.7.2.1, 5.9.4, Anexo F.3)."""
import importlib.util
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("u_check_853", SKILL / "scripts" / "u_check.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)

YESO = {"nombre": "yeso", "e_m": 0.015, "lambda": 0.26}
OSB = {"nombre": "OSB", "e_m": 0.011, "lambda": 0.14}


def _muro(entre, montante, extra=None, f=0.85):
    extra = extra or []
    return {"elemento": "muro", "secciones": [
        {"fraccion": f, "capas": [YESO, entre, OSB] + extra},
        {"fraccion": round(1 - f, 6), "capas": [YESO, montante, OSB] + extra}]}


def test_tabique_de_madera_sigue_valido():
    r = u.calcular(_muro({"nombre": "lana", "e_m": 0.09, "lambda": 0.04, "aislante": True},
                         {"nombre": "pino", "e_m": 0.09, "lambda": 0.104}))
    assert r["calculo_valido"] is True and "puenteo_metalico_capas" not in r


def test_perfil_metalico_entre_aislante_invalida_el_metodo():
    r = u.calcular(_muro({"nombre": "lana", "e_m": 0.09, "lambda": 0.04, "aislante": True},
                         {"nombre": "montante acero", "e_m": 0.09, "lambda": 50}, f=0.98))
    assert r["puenteo_metalico_capas"] == [2] and r["calculo_valido"] is False
    assert any("5.7.2.1" in a for a in r["avisos"])
    marcado = u.calcular(_muro({"nombre": "lana", "e_m": 0.09, "lambda": 0.04, "aislante": True},
                               {"nombre": "perfil", "e_m": 0.09, "lambda": 1.0, "metal": True}, f=0.98))
    assert marcado["calculo_valido"] is False


def test_revestimiento_ventilado_se_descarta_y_rse_es_rsi():
    vent = [{"nombre": "cámara", "R": 0, "exterior_ventilado": True},
            {"nombre": "siding", "e_m": 0.01, "lambda": 0.2, "exterior_ventilado": True}]
    con = u.calcular(_muro({"nombre": "lana", "e_m": 0.09, "lambda": 0.04, "aislante": True},
                           {"nombre": "pino", "e_m": 0.09, "lambda": 0.104}, extra=vent))
    sin = u.calcular(_muro({"nombre": "lana", "e_m": 0.09, "lambda": 0.04, "aislante": True},
                           {"nombre": "pino", "e_m": 0.09, "lambda": 0.104}))
    assert con["Rse"] == con["Rsi"] == 0.13 and con["exterior_ventilado"] is True
    assert con["Rt"] > sin["Rt"]
    homo = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [YESO, OSB] + vent}]}
    base = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [YESO, OSB]}]}
    assert u.calcular(homo)["Rt"] == pytest.approx(u.calcular(base)["Rt"] + 0.13 - 0.04, abs=1e-3)
    with pytest.raises(ValueError):
        u.calcular({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [vent[0], YESO]}]})


def test_fijaciones_metalicas_avisan():
    r = u.calcular({"elemento": "muro", "fijaciones_metalicas": True,
                    "secciones": [{"fraccion": 1, "capas": [YESO, OSB]}]})
    assert any("F.3" in a for a in r["avisos"])
