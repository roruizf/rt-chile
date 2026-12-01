"""soluciones.py: aislante mínimo y alternativas recalculadas por incumplimiento."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "soluciones.py"


def _cargar():
    spec = importlib.util.spec_from_file_location("_soluciones_test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s = _cargar()
OSB = {"nombre": "OSB", "e_m": 0.0111, "lambda": 0.1}
MURO = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [
    OSB, {"nombre": "EPS", "e_m": 0.078, "lambda": 0.0413, "aislante": True}, OSB]}]}
SUR = {"orientacion": "Sur", "sup_paramentos_m2": 39.28, "sup_ventanas_m2": 13.75, "u_ventana": 2.8}


def test_sys_path_intacto_al_cargar():
    antes = list(sys.path)
    _cargar()
    assert sys.path == antes


def test_aislante_minimo_muro_los_coihues_cli():
    out = subprocess.run([sys.executable, str(SCRIPT), "/dev/stdin"], check=True, capture_output=True, text=True,
                         input=json.dumps({"accion": "aislante_minimo", "zona": "G", "elemento": MURO})).stdout
    r = json.loads(out)
    assert r["espesor_min_u_m"] == pytest.approx(0.0871, abs=1e-4)
    assert r["espesor_min_r100_m"] == pytest.approx(0.10325, abs=1e-4)
    assert r["espesor_recomendado_m"] == 0.11 and "no normativo" in r["criterio_redondeo"]
    assert (r["U_max"], r["fuente"], r["R100_min"]) == (0.4, "DS 15 Tabla 1", 250.0)


def test_capa_aislante_sin_marca_es_la_de_mayor_r():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, {"nombre": "lana", "e_m": 0.05, "lambda": 0.04}, OSB]}]}
    assert s.aislante_minimo(m, "G")["capa"] == "lana"


def test_alternativas_opaco_recalculadas():
    alts = s.alternativas_opaco(MURO, "G")
    assert 2 <= len(alts) <= 3
    for a in alts:
        assert a["recalculo"] and a["ejecuta"] and a["via"] and a["cita"] and a["cumple"] is True
    assert alts[0]["recalculo"]["U"] <= 0.4
    assert s.alternativas_opaco(dict(MURO, secciones=[{"fraccion": 1, "capas": [OSB, dict(MURO["secciones"][0]["capas"][1], e_m=0.11), OSB]}]), "G") == []


def test_ventanas_sur_smv_y_sin_u_que_lo_admita():
    alts = s.alternativas_ventanas(SUR, "G")
    smv = alts[0]
    assert smv["recalculo"]["sup_ventanas_m2"] == pytest.approx(7.4632, abs=1e-4) and smv["cumple"] is True
    assert "no existe U de ventana que admita 35,01 %" in alts[1]["descripcion"] and alts[1]["cumple"] is False
    upvm = alts[2]
    assert upvm["cumple"] is None and "u_muro" in upvm["faltante"]


def test_ventanas_upvm_con_u_muro_y_bajar_u():
    alts = s.alternativas_ventanas(dict(SUR, sup_paramentos_upvm_m2=39.28), "G", u_muro=0.4)
    assert alts[2]["recalculo"]["Upvm"] == 1.24 and alts[2]["cumple"] is False
    baja = s.alternativas_ventanas({"orientacion": "Sur", "sup_paramentos_m2": 40, "sup_ventanas_m2": 10, "u_ventana": 2.8}, "G")
    assert baja[1]["recalculo"]["u_ventana_max"] == 1.6 and baja[1]["cumple"] is True  # 25 % ≤ 26 % (G Sur, U ≤ 1.6)


def test_puerta_alternativas_y_dato_faltante():
    puerta = {"elemento": "puerta", "secciones": [{"fraccion": 1, "capas": [{"nombre": "pino", "e_m": 0.045, "lambda": 0.14}]}]}
    alts = s.alternativas_puerta(puerta, "G")
    assert len(alts) == 3
    assert alts[0]["orientativo"] and "no acredita una puerta" in alts[0]["descripcion"]
    assert alts[1]["cumple"] is None and "U certificado" in alts[1]["faltante"]
    assert alts[2]["cumple"] is None and "aislante" in alts[2]["faltante"] and "loscat-e14" in alts[2]["cita"]
    assert s.alternativas_puerta(puerta, "G", u_certificado=1.6)[1]["cumple"] is True
    assert s.alternativas_puerta(puerta, "A") == []


def test_sobrecimiento_alternativas():
    alts = s.alternativas_sobrecimiento({"zona": "G", "aislante": {"e_m": 0.03, "lambda": 0.038}})
    assert alts[0]["recalculo"]["espesor_m"] == 0.04 and alts[0]["cumple"] is True
    assert alts[1]["cumple"] is None and alts[1]["faltante"]
    sin = s.alternativas_sobrecimiento({"zona": "G", "aislante": {"r100": 50}})
    assert sin[0]["cumple"] is None and sin[0]["faltante"] == "lambda del aislante"
    assert s.alternativas_sobrecimiento({"zona": "G", "existe": False, "motivo": "pilotes"}) == []


def test_sin_lambda_cumple_null_nombra_el_dato():
    m = {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [OSB, {"nombre": "panel", "R": 0.5, "aislante": True}, OSB]}]}
    am = s.aislante_minimo(m, "G")
    assert am["espesor_min_u_m"] is None and any("lambda" in f for f in am["faltantes"])
    alts = s.alternativas_opaco(m, "G")
    assert alts and all(a["cumple"] is None and "lambda" in a["faltante"] for a in alts)


def test_plan_temuco_usa_u_del_plan():
    am = s.aislante_minimo(MURO, "F", plan_id="pda-temuco-ds8-2025")
    assert am["U_max"] == 0.45 and am["fuente"].startswith("pda-temuco-ds8-2025:")


def test_accion_desconocida():
    with pytest.raises(ValueError):
        s.ejecutar({"accion": "otra"})


PISO = {"elemento": "piso_ventilado", "secciones": [{"fraccion": 1, "capas": [{"nombre": "terciado", "e_m": 0.018, "lambda": 0.13}]}]}


def test_sin_aislante_no_engrosa_y_propone_capa_nueva_parametrica():
    # Rt = 0,17 + 0,04 + 0,018/0,13 = 0,348462; R que falta = 1/0,39 − Rt = 2,215641; R100 G piso 256 → R 2,56
    am = s.aislante_minimo(PISO, "G")
    assert am["modo"] == "agregar" and am["capa"] == "aislante nuevo (a agregar)"
    assert am["R_falta_u_m2k_w"] == pytest.approx(2.2156, abs=1e-4) and am["R_r100_m2k_w"] == 2.56
    assert am["espesor_recomendado_m"] is None and "λ del aislante a agregar" in am["faltantes"]
    assert [f["lambda"] for f in am["tabla_parametrica"]] == [0.035, 0.040, 0.045]
    f40 = am["tabla_parametrica"][1]
    assert f40["espesor_min_u_m"] == pytest.approx(0.0887, abs=1e-4) and f40["espesor_min_r100_m"] == pytest.approx(0.1024, abs=1e-4)
    alts = s.alternativas_opaco(PISO, "G")
    assert 2 <= len(alts) <= 3
    textos = " ".join(a["descripcion"] for a in alts)
    assert "terciado" not in textos and "0,34" not in textos  # ya no propone terciado de 0,34 m
    assert "supuesto: λ ilustrativas, reemplazar por la ficha del aislante" in alts[0]["descripcion"]
    assert alts[0]["cumple"] is None and alts[0]["faltante"] == "λ del aislante a agregar"


def test_sin_aislante_con_lambda_del_usuario():
    am = s.aislante_minimo(dict(PISO, lambda_aislante=0.04), "G")
    assert am["tabla_parametrica"] is None and am["faltantes"] == []
    assert am["espesor_min_u_m"] == pytest.approx(0.0887, abs=1e-4) and am["espesor_recomendado_m"] == 0.11
    alts = s.alternativas_opaco(dict(PISO, lambda_aislante=0.04), "G")
    assert alts[0]["cumple"] is True and alts[0]["recalculo"]["U"] <= 0.39 and "0,11 m" in alts[0]["descripcion"]
    assert alts[1]["recalculo"]["R100"] >= 256 and alts[1]["cumple"] is True


def test_coma_decimal_en_textos_y_numeros_en_json():
    textos = []
    for alts in (s.alternativas_opaco(MURO, "G"), s.alternativas_ventanas(SUR, "G"),
                 s.alternativas_sobrecimiento({"zona": "G", "aislante": {"e_m": 0.03, "lambda": 0.038}}),
                 s.alternativas_puerta({"elemento": "puerta", "secciones": [{"fraccion": 1, "capas": [{"nombre": "pino", "e_m": 0.045, "lambda": 0.14}]}]}, "G")):
        for a in alts:
            textos += [a["descripcion"], a.get("faltante") or ""]
            for v in (a["recalculo"] or {}).values():
                assert not isinstance(v, str) or not v.replace(".", "").isdigit()  # los números siguen siendo números
    import re
    assert not [t for t in textos if re.search(r"\d\.\d", t)], textos
    assert "Reducir las ventanas Sur a la SMV: 7,4632 m² (19 % de 39,28 m²)" in textos
    assert isinstance(s.alternativas_opaco(MURO, "G")[0]["recalculo"]["espesor_m"], float)


def test_tabla_parametrica_redondea_hacia_arriba():
    alts = s.alternativas_opaco(PISO, "G")
    # R100 256 → λ 0,04 · 2,56 = 0,1024 m → se muestra 0,11 m (nunca 0,10, que quedaría bajo el mínimo)
    assert "λ 0,04 → 0,11 m" in alts[1]["descripcion"] and "λ 0,04 → 0,10 m" not in alts[1]["descripcion"]
    assert "redondeados hacia arriba" in alts[0]["descripcion"]
