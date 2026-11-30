"""A.6 sobrecimiento (DS 15 num. 1.A.6 Tabla 6 / 2.A.6 Tabla 13, o el plan) y casa sobre pilotes."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "u_check.py"
SPEC = importlib.util.spec_from_file_location("u_check_sobre", SCRIPT)
u = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(u)


def _ais(e):
    return {"nombre": "EPS", "e_m": e, "lambda": 0.038, "fuente": "ficha técnica (ilustrativa)"}


def test_casa_sobre_pilotes_no_aplica_cli():
    out = subprocess.run([sys.executable, str(SCRIPT), "--sobrecimiento", "/dev/stdin"], check=True, capture_output=True,
                         text=True, input=json.dumps({"zona": "G", "existe": False, "motivo": "casa sobre pilotes"})).stdout
    r = json.loads(out)
    assert r["aplica"] is False and r["estado"] == "no aplica"
    assert "1.A.6" in r["cita"] and "piso ventilado" in r["cita"] and "casa sobre pilotes" in r["cita"]


def test_no_aplica_educacion_cita_2a6():
    r = u.sobrecimiento({"zona": "G", "uso": "educacion", "existe": False, "motivo": "pilotes"})
    assert r["aplica"] is False and "2.A.6" in r["cita"] and "Tabla 13" in r["cita"]


def test_zona_g_40mm_cumple_30mm_no():
    r = u.sobrecimiento({"zona": "G", "existe": True, "aislante": _ais(0.040)})
    assert r["r100_proyecto"] >= 91 and r["r100_min"] == 91 and r["estado"] == "cumple"
    assert r["fuente_exigencia"] == "DS 15 Tabla 6"
    assert any("hombro de la fundación" in a for a in r["avisos"]) and any("NCh 2251" in a for a in r["avisos"])
    assert u.sobrecimiento({"zona": "G", "aislante": _ais(0.030)})["estado"] == "no cumple"


def test_plan_temuco_prevalece():
    r = u.sobrecimiento({"zona": "F", "plan_id": "pda-temuco-ds8-2025", "aislante": _ais(0.040)})
    assert r["r100_min"] == 91 and r["fuente_exigencia"].startswith("pda-temuco-ds8-2025:")
    assert "Tabla N° 11" in r["fuente_exigencia"]
    assert any("Prevalece el plan" in a for a in r["avisos"])


def test_zona_a_sin_exigencia():
    r = u.sobrecimiento({"zona": "A", "aislante": _ais(0.02)})
    assert r["estado"] == "sin exigencia" and r["r100_min"] is None


def test_r100_declarado_falta_dato_y_tabla_13():
    assert u.sobrecimiento({"zona": "D", "aislante": {"r100": 45, "acreditacion": "LOSCAT"}})["estado"] == "cumple"
    r = u.sobrecimiento({"zona": "D"})
    assert r["estado"] == "falta dato" and r["r100_proyecto"] is None
    s = u.sobrecimiento({"zona": "F", "uso": "salud", "aislante": _ais(0.040)})
    assert s["fuente_exigencia"] == "DS 15 Tabla 13" and "2.A.6" in s["cita"]


def test_cli_viejo_sin_cambios():
    out = subprocess.run([sys.executable, str(SCRIPT), "/dev/stdin"], check=True, capture_output=True, text=True,
                         input=json.dumps({"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [{"R": 2.0}]}]})).stdout
    assert json.loads(out)["Rt"] == 2.17
