"""A.5 por unidad habitacional: régimen PDA o DS 15 (OGT, Tabla 3, Upvm), ventanas en techumbre y recintos exentos."""
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills" / "rt-chile" / "scripts" / "ventanas.py"
DATA = ROOT / "skills" / "rt-chile" / "data"


def _cargar():
    spec = importlib.util.spec_from_file_location("_ventanas_uh", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


v = _cargar()
SUR = {"orientacion": "Sur", "sup_paramentos_m2": 39.28, "sup_ventanas_m2": 13.75, "u_ventana": 2.8}


def test_los_coihues_sur_cli_no_cumple():
    out = subprocess.run([sys.executable, str(SCRIPT), "--uh", "/dev/stdin"], check=True, capture_output=True, text=True,
                         input=json.dumps({"zona": "G", "uh": {"id": "UH-1", "exposicion_muros_pct": 100,
                                                               "orientaciones": [SUR]}})).stdout
    r = json.loads(out)
    s = r["orientaciones"][0]
    assert r["regimen"] == "ds15" and (s["pct_proyecto"], s["pct_max"], s["cumple"]) == (35.01, 19.0, False)
    assert r["cumple"] is None and any("u_muro" in f for f in r["faltantes"])


def test_upvm_para_toda_la_uh_cuando_falla_una_orientacion():
    uh = {"id": "UH-1", "u_muro": 0.4, "orientaciones": [dict(SUR, sup_paramentos_upvm_m2=39.28)]}
    r = v.verificar_uh(uh, "G")
    alt = r["orientaciones"][0]["alternativa_upvm"]
    # (0.4 × 25.53 + 2.8 × 13.75) / 39.28 = 1.240 > 0.86 (Tabla 5, G Sur, U ≤ 2.8)
    assert alt["Upvm"] == 1.24 and alt["Upvm_max"] == 0.86 and alt["cumple"] is False
    assert r["cumple"] is False and r["via"] == "tabla3"
    ok = v.verificar_uh({"id": "UH-2", "u_muro": 0.3, "orientaciones": [
        {"orientacion": "Sur", "sup_paramentos_m2": 40, "sup_paramentos_upvm_m2": 40, "sup_ventanas_m2": 12, "u_ventana": 1.0}]}, "G")
    # 30 % > 28 % (Tabla 3, G Sur, U ≤ 1.2); Upvm = (0.3 × 28 + 1.0 × 12) / 40 = 0.51 ≤ 0.62 (Tabla 5)
    assert ok["orientaciones"][0]["cumple"] is False and ok["orientaciones"][0]["alternativa_upvm"]["Upvm"] == 0.51
    assert ok["via"] == "upvm" and ok["cumple"] is True


def test_coyhaique_pda_norte_u_1():
    uh = {"id": "UH-1", "orientaciones": [{"orientacion": "Norte", "sup_paramentos_m2": 40, "sup_ventanas_m2": 10,
                                           "ventanas": [{"id": "V1", "sup_m2": 10, "u": 1.0}]}]}
    r = v.verificar_uh(uh, "H", plan_id="pda-coyhaique-ds7-2018")
    n = r["orientaciones"][0]
    assert r["regimen"] == "pda" and n["pct_max"] == 70 and n["cumple"] is True
    assert "Tabla 12" in n["fuente"] and r["fuentes"][0].startswith("pda-coyhaique-ds7-2018:")
    assert r["informativo_ds15"]["orientaciones"][0]["fuente"] == "DS 15 Tabla 3"


def test_pda_pond_con_exposicion_baja():
    uh = {"id": "UH-1", "exposicion_muros_pct": 40, "orientaciones": [
        {"orientacion": "Norte", "sup_paramentos_m2": 20, "sup_ventanas_m2": 3, "u_ventana": 2.0},
        {"orientacion": "Sur", "sup_paramentos_m2": 20, "sup_ventanas_m2": 1, "u_ventana": 2.0}]}
    r = v.verificar_uh(uh, "H", plan_id="pda-coyhaique-ds7-2018")
    assert r["via"] == "pond" and r["orientaciones"][0]["orientacion"] == "POND"
    assert r["orientaciones"][0]["pct_max"] is not None


def test_u_mayor_de_la_orientacion():
    uh = {"id": "UH-1", "orientaciones": [{"orientacion": "Norte", "sup_paramentos_m2": 40, "ventanas": [
        {"id": "V1", "sup_m2": 5, "u": 2.0}, {"id": "V2", "sup_m2": 3, "u": 2.8}]}]}
    n = v.verificar_uh(uh, "G")["orientaciones"][0]
    assert n["u_ventana"] == 2.8 and n["sup_ventanas_m2"] == 8 and n["pct_max"] == 67


def test_ogt_con_exposicion_menor_60():
    uh = {"id": "UH-1", "exposicion_muros_pct": 50, "orientaciones": [
        {"orientacion": "Norte", "sup_paramentos_m2": 30, "sup_ventanas_m2": 4, "u_ventana": 2.8},
        {"orientacion": "Poniente", "sup_paramentos_m2": 10, "sup_ventanas_m2": 1, "u_ventana": 2.0}]}
    r = v.verificar_uh(uh, "G")
    assert r["via"] == "ogt" and r["orientaciones"][0]["pct_max"] == 21 and r["cumple"] is True


def test_ventana_en_techumbre_zona_g():
    uh = {"id": "UH-1", "orientaciones": [], "ventanas_techumbre": [{"id": "VT1", "sup_m2": 0.8, "u": 4.0},
                                                                    {"id": "VT2", "sup_m2": 0.8, "u": 3.0}]}
    r = v.verificar_uh(uh, "G")
    assert [(t["id"], t["u_max"], t["cumple"]) for t in r["techumbre"]] == [("VT1", 3.6, False), ("VT2", 3.6, True)]
    assert r["cumple"] is False
    assert v.verificar_uh(dict(uh, ventanas_techumbre=[{"id": "VT", "u": 4.0}]), "A")["techumbre"][0]["cumple"] is None


def test_csv_ventanas_techumbre():
    rs = list(csv.DictReader((DATA / "ventanas_techumbre_ds15.csv").open(encoding="utf-8")))
    assert [r["zona"] for r in rs] == list("ABCDEFGHI")
    assert rs[0]["u_max_w_m2k"] == "" and {r["u_max_w_m2k"] for r in rs[1:]} == {"3.6"}
    assert all(r["fuente"].startswith("ds15-2024 num. 1.A.5") for r in rs)
    assert "ventanas_techumbre_ds15.csv" in (DATA / "README.md").read_text(encoding="utf-8")


def test_exento_a5():
    assert v.exento_a5({"nombre": "bodega", "tipo": "bodega", "dentro_envolvente": True}) is True
    assert v.exento_a5({"nombre": "dormitorio", "tipo": "vivienda", "dentro_envolvente": True}) is False
    assert v.exento_a5({"nombre": "bodega", "tipo": "bodega", "dentro_envolvente": False}) is False
    assert "Tabla 51" in v.CITA_EXENTO_A5 and "mrt-v1-04" in v.CITA_EXENTO_A5


def test_plan_sin_tabla_de_ventanas_usa_ds15():
    r = v.verificar_uh({"id": "UH-1", "orientaciones": [SUR]}, "D", plan_id="ppda-rm-ds31-2016")
    assert r["regimen"] == "ds15" and any("no fija % de ventanas" in a for a in r["avisos"])


def test_sys_path_intacto_con_plan_id():
    antes = list(sys.path)
    m = _cargar()
    m.verificar_uh({"id": "UH-1", "orientaciones": [SUR]}, "H", plan_id="pda-coyhaique-ds7-2018")
    assert sys.path == antes
