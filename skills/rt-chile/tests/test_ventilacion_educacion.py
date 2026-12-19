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
    assert r["vot_ls"] is None and "rp_ls_persona" in r["pendientes"][0]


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


def test_aula_con_tablas_2_y_5():
    # Aula > 9 años, 56 m², 36 alumnos, inyección de aire frío por el techo (Ez 1,0): 5·36 + 0,6·56 = 213,6 l/s
    r = v.verificar_educacion({"recintos": [{"nombre": "Sala", "superficie_m2": 56, "personas": 36,
                                             "categoria": "aula_9_mas", "distribucion": "techo_aire_frio"}]})
    x = r["recintos"][0]
    assert (x["rp_ls_persona"], x["ra_ls_m2"], x["ez"]) == (5.0, 0.6, 1.0)
    assert x["voz_ls"] == pytest.approx(213.6) and r["vot_ls"] == pytest.approx(213.6)


def test_personas_por_densidad_y_ez_menor_que_uno():
    # Sin personas: densidad 35 por 100 m² → 19,6 personas; Ez 0,8 (aire caliente por techo y retorno por techo)
    r = v.verificar_educacion({"recintos": [{"superficie_m2": 56, "categoria": "aula_9_mas",
                                             "distribucion": "techo_caliente_8c_o_mas_retorno_techo"}]})
    x = r["recintos"][0]
    assert x["personas"] == pytest.approx(19.6)
    assert x["voz_ls"] == pytest.approx((5 * 19.6 + 0.6 * 56) / 0.8, abs=0.01)
    assert any("densidad" in a for a in r["avisos"])


def test_natural_sin_distribucion_usa_vbz():
    r = v.verificar_educacion({"recintos": [{"superficie_m2": 50, "personas": 30, "categoria": "aula_5_8",
                                             "ventilacion_natural": {"aberturas": "dos_lados",
                                                                     "altura_cielo_m": 2.6, "profundidad_m": 7}}]})
    assert r["recintos"][0]["voz_ls"] == pytest.approx(5 * 30 + 0.6 * 50) and r["pendientes"] == []


def test_extraccion_tabla_3():
    banos = v.verificar_educacion({"recintos": [dict(SALA, extraccion={"categoria": "bano_publico", "unidades": 4,
                                                                       "tasa": "alta", "proyectado_ls": 120})]})
    e = banos["recintos"][0]["extraccion"]
    assert e["requerido_ls"] == pytest.approx(140) and e["cumple"] is False
    lab = v.verificar_educacion({"recintos": [dict(SALA, extraccion={"categoria": "laboratorio_ciencias"})]})
    assert lab["recintos"][0]["extraccion"]["requerido_ls"] == pytest.approx(5.0 * 50)


def test_csv_3308_citan_fuente_verificada():
    import csv
    for nombre in (v.CSV_3308_TASAS, v.CSV_3308_EZ, v.CSV_3308_ESCAPE):
        with (SKILL / "data" / nombre).open(encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        assert filas and all(r["fuente"] == "nch3308" and r["clausula"][0].isdigit() for r in filas)


def test_tabla_2_completa_y_extraccion_sin_caudal():
    import csv
    with (SKILL / "data" / v.CSV_3308_TASAS).open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert len(filas) == 90 and {"animales", "hoteles", "retail", "deportes"} <= {r["grupo"] for r in filas}
    r = v.verificar_educacion({"recintos": [dict(SALA, extraccion={"categoria": "cabina_pintura"})]})
    assert r["recintos"][0]["extraccion"]["requerido_ls"] is None
