"""ventilacion.py: tasa y extracción según la NCh 3309:2022 (valores en data/) y reparto de la planilla MINVU V3.1."""
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
spec = importlib.util.spec_from_file_location("ventilacion", SKILL / "scripts" / "ventilacion.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

# Caso de ejemplo que trae la planilla 2018 (V1 Cálculo, celdas B30:B33, E37:E39, F46:F47) y sus resultados guardados.
EJEMPLO_2018 = {"superficie_util_m2": 57.08, "dormitorios": 3, "banos": 1, "cocina": {"volumen_m3": 7.245},
                "ingresos_cm2": {"dormitorio_principal": 44.15, "dormitorio_simple": 44.15, "estar_comedor": 44.15},
                "extractores_m3h": {"bano": 90, "cocina": 90}}
GENERAL = {"tipo": "extraccion", "mecanica": True, "caudal_ls": 25}


def _por(lista, recinto):
    return next(x for x in lista if x["recinto"] == recinto)


def _fuentes():
    return {s["id"]: s for s in yaml.safe_load((ROOT / "sources/manifest.yaml").read_text(encoding="utf-8"))
            ["sources"]}


def _filas(nombre):
    with (SKILL / "data" / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_reproduce_el_ejemplo_de_la_planilla_2018():
    r = v.verificar(EJEMPLO_2018)
    assert r["caudal_planilla_ls"] == 23  # E29
    assert r["caudal_vivienda_ls"] == pytest.approx(22.562)  # NCh 4.1.1 sin redondeo
    p, s, e = (_por(r["ingresos"], k) for k in ("dormitorio_principal", "dormitorio_simple", "estar_comedor"))
    assert (p["cantidad"], p["caudal_ls"], p["abertura_min_cm2"]) == (1, 7, 28)  # B37, D37, C37
    assert (s["cantidad"], s["caudal_ls"], s["abertura_min_cm2"]) == (2, 3.5, 14)  # B38, D38, C38
    assert (e["caudal_ls"], e["abertura_min_cm2"]) == (9, 36)  # D39, C39
    assert p["capacidad_ls"] == pytest.approx(11.0375)  # F37
    assert r["ingreso_proyectado_ls"] == pytest.approx(44.15)  # F40
    b, c = _por(r["extraccion"], "bano"), _por(r["extraccion"], "cocina")
    assert (b["requerido_ls"], b["requerido_m3h"]) == (10, 36)  # C47, D47
    assert c["requerido_ls"] == pytest.approx(10.0625, abs=1e-4) and c["requerido_m3h"] == 36  # C46, D46
    assert r["cumple"] is None  # sin sistema general declarado no se concluye (4.1)
    assert v.verificar(dict(EJEMPLO_2018, ventilacion_general=GENERAL))["cumple"] is True


def test_tasa_total_nch_y_dormitorio_minimo():
    assert v.caudal_vivienda(54, 3)["caudal_ls"] == pytest.approx(22.1)
    assert v.caudal_vivienda(54, 3)["caudal_planilla_ls"] == 23  # C35: no 15 (0.015 de la copia PDAO)
    estudio = v.caudal_vivienda(30, 0)
    assert estudio["dormitorios_calculo"] == 1 and estudio["caudal_ls"] == pytest.approx(11.5)  # 4.1.1
    assert v.caudal_vivienda(54, 3, ocupantes=6)["caudal_ls"] == pytest.approx(22.1 + 2 * 3.5)  # 4.1.2


def test_extraccion_por_demanda_tabla_5():
    r = v.verificar({"superficie_util_m2": 46, "dormitorios": 2, "regimen": "demanda",
                     "cocina": {"extractor": "campana"}, "extractores_m3h": {"bano": 90, "cocina": 185}})
    b, c = _por(r["extraccion"], "bano"), _por(r["extraccion"], "cocina")
    assert (c["requerido_ls"], c["requerido_m3h"], b["requerido_ls"], b["requerido_m3h"]) == (50, 180, 25, 90)
    otro = v.verificar({"superficie_util_m2": 46, "dormitorios": 2, "regimen": "intermitente",
                        "cocina": {"extractor": "otro", "volumen_m3": 20}})
    assert _por(otro["extraccion"], "cocina")["requerido_ls"] == pytest.approx(5 * 20 / 3.6)  # 5 ren/h, cerrada
    abierta = v.verificar({"superficie_util_m2": 46, "dormitorios": 2, "regimen": "demanda",
                           "cocina": {"extractor": "otro", "abierta": True, "volumen_m3": 20}})
    assert _por(abierta["extraccion"], "cocina")["requerido_ls"] == 150


def test_cocina_abierta_con_extraccion_continua_no_cumple():
    r = v.verificar({"superficie_util_m2": 46, "dormitorios": 2, "cocina": {"abierta": True, "volumen_m3": 20},
                     "ventilacion_general": GENERAL})
    assert r["cumple"] is False and any("5.1" in a for a in r["advertencias"])


def test_sistema_general_sin_componente_mecanico_no_cumple():
    r = v.verificar(dict(EJEMPLO_2018, ventilacion_general={"tipo": "natural", "mecanica": False, "caudal_ls": 40}))
    assert r["cumple"] is False and r["ventilacion_general"]["cumple"] is False


def test_aberturas_operables_6_6():
    r = v.verificar({"superficie_util_m2": 54, "dormitorios": 1, "cocina": {"volumen_m3": 7},
                     "recintos": [{"nombre": "Living", "tipo": "habitable", "superficie_m2": 20,
                                   "abertura_operable_m2": 0.7},
                                  {"nombre": "Dorm", "tipo": "habitable", "superficie_m2": 9,
                                   "abertura_operable_m2": 0.4},
                                  {"nombre": "Baño", "tipo": "servicio", "superficie_m2": 3}]})
    liv, dor, ban = r["aberturas_operables"]
    assert liv["abertura_min_m2"] == pytest.approx(0.8) and liv["cumple"] is False  # 4 % de 20 m²
    assert dor["abertura_min_m2"] == pytest.approx(0.5) and dor["cumple"] is False  # piso de 0,5 m²
    assert ban["abertura_min_m2"] == pytest.approx(0.15) and "cumple" not in ban


def test_combustion_6_4_2():
    r = v.verificar(dict(EJEMPLO_2018, combustion_atmosferica=True, extractores_m3h={"bano": 90, "cocina": 540}))
    assert r["combustion"]["maximo_ls"] == pytest.approx(0.75 * 57.08, abs=0.01)
    assert r["combustion"]["dos_mayores_ls"] == pytest.approx(175) and r["combustion"]["cumple"] is False


def test_entradas_de_aire_no_son_exigencia_de_la_norma():
    r = v.verificar(EJEMPLO_2018)
    assert any("no exige dispositivos de ingreso" in a for a in r["advertencias"])


def test_errores_de_entrada():
    with pytest.raises(ValueError):
        v.verificar({"superficie_util_m2": 54, "dormitorios": 3})  # continuo sin volumen de cocina
    with pytest.raises(ValueError):
        v.verificar({"superficie_util_m2": 54, "dormitorios": 3, "regimen": "natural"})


def test_constantes_citan_fuentes_verificadas():
    fuentes = _fuentes()
    filas_p = _filas(v.CSV)
    assert filas_p
    for r in filas_p:
        assert fuentes[r["fuente"]]["status"] == "verified" and fuentes[r["fuente"]]["license"] == "minvu-pub"
        assert r["celda"].startswith("V1 Cálculo!")
    filas_n = _filas(v.CSV_NCH)
    assert filas_n
    for r in filas_n:
        assert r["fuente"] == "nch3309" and fuentes["nch3309"]["status"] == "verified"
        assert r["clausula"][0].isdigit()


def test_cli(tmp_path):
    p = tmp_path / "v.json"
    p.write_text(json.dumps(EJEMPLO_2018), encoding="utf-8")
    out = subprocess.run([sys.executable, str(SKILL / "scripts" / "ventilacion.py"), str(p)],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["caudal_planilla_ls"] == 23


def test_extraccion_continua_usa_tabla_6_nch3309():
    r = v.verificar(dict(EJEMPLO_2018))
    citas = {e["recinto"]: e["fuente"] for e in r["extraccion"]}
    assert "Tabla 6" in citas["bano"] and "Tabla 6" in citas["cocina"]
    assert not any("no es legible" in a for a in r["advertencias"])
