"""ventilacion.py --educacion: NCh 3308:2024 6.2.1-6.2.3 y 6.4.1 (Rp, Ra y Ez los entrega el usuario)."""
import importlib.util
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("vent_edu", SKILL / "scripts" / "ventilacion.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

# Valores unitarios ficticios del test (no son de la norma): la skill no trae la Tabla 2.
SALA = {"nombre": "Sala", "superficie_m2": 50, "personas": 30, "rp_ls_persona": 2.0, "ra_ls_m2": 1.0, "ez": 0.8}


def test_voz_y_vot_de_zona_unica():
    r = v.verificar_educacion({"recintos": [SALA]})
    x = r["recintos"][0]
    assert x["vbz_ls"] == pytest.approx(2.0 * 30 + 1.0 * 50) and x["voz_ls"] == pytest.approx(110 / 0.8)
    assert r["vot_ls"] == pytest.approx(137.5) and r["pendientes"] == []


def test_sin_tasas_queda_pendiente():
    r = v.verificar_educacion({"recintos": [{"nombre": "Sala", "superficie_m2": 50, "personas": 30}]})
    assert r["vot_ls"] is None and "Tablas 2 y 5" in r["pendientes"][0]


def test_aire_exterior_100_suma_zonas_y_multizona_no_implementado():
    r = v.verificar_educacion({"sistema": "aire_exterior_100", "recintos": [SALA, dict(SALA, nombre="Sala 2")]})
    assert r["vot_ls"] == pytest.approx(275)
    with pytest.raises(ValueError):
        v.verificar_educacion({"sistema": "recirculacion_multizona", "recintos": [SALA]})
    with pytest.raises(ValueError):
        v.verificar_educacion({"recintos": [SALA, SALA]})


def test_profundidad_de_ventilacion_natural():
    un = dict(SALA, ventilacion_natural={"aberturas": "un_lado", "altura_cielo_m": 2.6, "profundidad_m": 6})
    dos = dict(SALA, ventilacion_natural={"aberturas": "dos_lados", "altura_cielo_m": 2.6, "profundidad_m": 12})
    assert v.verificar_educacion({"recintos": [un]})["recintos"][0]["ventilacion_natural"]["cumple"] is False
    assert v.verificar_educacion({"recintos": [dos]})["recintos"][0]["ventilacion_natural"]["cumple"] is True
