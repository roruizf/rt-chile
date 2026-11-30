"""Tests unitarios de los scripts de mantención de fuentes (no requieren PDFs privados)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_loscat_code_regex_and_chapter():
    m = _load("loscat_diff")
    text = "1.1.M.B1.2.1 Losa ... 3.2.V.A.0.12 ventana ... 3.1.P.M.0.04 puerta"
    assert set(m.CODE.findall(text)) == {"1.1.M.B1.2.1", "3.2.V.A.0.12", "3.1.P.M.0.04"}
    assert m.chapter("3.2.V.A.0.12") == "Ventanas"
    assert m.chapter("1.2.G.A1.1") == "Muros"


def test_source_ids_num_pattern():
    import re

    m = _load("source_ids")
    pat = re.compile(m.PATTERNS["num"])
    assert pat.search("ORDEN GENERAL Núm. 43.860 | Lunes ... Núm. 15. Visto:").group(1) == "15"


def test_arnes_detecta_copia_instalada_desactualizada(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("run", ROOT / "evals" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    monkeypatch.setattr(run.Path, "home", classmethod(lambda cls: tmp_path))
    assert run.copias_desactualizadas() == []
    copia = tmp_path / ".agents/skills/rt-chile"
    copia.mkdir(parents=True)
    (copia / "SKILL.md").write_text("antigua", encoding="utf-8")
    assert run.copias_desactualizadas() == [str(copia)]


def test_arnes_aisla_el_directorio_de_trabajo(tmp_path, monkeypatch):
    """OpenCode usa PWD antes que cwd: heredado, el agente corría en el repo y podía leer los casos."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_evals", Path(__file__).resolve().parents[3] / "evals" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    monkeypatch.setenv("PWD", "/otro")
    r = run.run_cmd(["sh", "-c", 'printf %s "$PWD"'], tmp_path, 10)
    assert r.stdout == str(tmp_path)


def test_oraculo_tolerancia_relativa_estricta():
    o = _load("oraculo_higrotermico")
    assert o.TOL_REL == 1e-6
    assert o.igual(18.116468, 18.116468 * (1 + 9e-7))
    assert not o.igual(18.116468, 18.116468 * (1 + 2e-6))
    assert o.igual(0.0, 5e-10) and not o.igual(0.0, 1e-8)  # piso absoluto cerca de cero
    assert not o.igual(1.0, "#N/A") and not o.igual(1.0, None) and not o.igual(1.0, True)


def test_oraculo_casos_publicos_dalcahue_sin_planilla():
    import json

    o = _load("oraculo_higrotermico")
    ids = [c["id"] for c in o.CASOS_PUBLICOS]
    assert ids == ["coihues-muro", "coihues-techumbre", "coihues-piso"]
    texto = json.dumps(o.CASOS_PUBLICOS, ensure_ascii=False)
    assert {c["comuna"] for c in o.CASOS_PUBLICOS} == {"Dalcahue"} and "privad" not in texto.lower()
    assert not set(ids) & {c["id"] for c in o.casos_privados()}  # los privados viven solo en sources/private/
    for c in o.CASOS_PUBLICOS:
        assert c["comuna"] == "Dalcahue"
        for capa in c["elemento"]["secciones"][0]["capas"]:
            assert "mu" in capa and capa.get("fuente_mu", "").startswith("planilla, Materiales fila")
    rt = o.calcular_rt(o.CASOS_PUBLICOS[0])
    a = rt["condensacion"]["secciones"]["A"]
    assert rt["condensacion"]["clima"]["t_ext_c"] == 3.5 and abs(a["superficial"]["theta_si"] - 18.116468) < 1e-4


def test_oraculo_comparar_caso_detecta_diferencia():
    """Con valores de planilla iguales a los de rt-chile pasa; con uno alterado, falla nombrando el campo."""
    o = _load("oraculo_higrotermico")
    caso = o.CASOS_PUBLICOS[2]  # piso, 1 capa
    rt = o.calcular_rt(caso)
    co = rt["condensacion"]
    a = co["secciones"]["A"]
    i1 = a["intersticial"]["interfaces"][0]
    v = {"metodo_te": 3, "metodo_hre": 3, "mes": 7, "phi_sicr": 1.0, "te": 3.5, "phie": 0.98, "ti": 19.0, "phii": 0.75,
         "pe": co["clima"]["pv_ext"], "pi": a["superficial"]["pv_int"], "Rt_A": a["Rt"], "U_A": a["U"], "R_tot": a["Rt"],
         "cumple_sup_A": not a["superficial"]["riesgo"], "int_theta_1": i1["theta"], "int_psat_1": i1["psat"],
         "int_pn_1": i1["pv"], "int_condensa_1": i1["condensa"], f"int_theta_{o.MAX_CAPAS}": a["superficial"]["theta_si"]}
    _, fallo = o.comparar_caso(caso, v, 1)
    assert fallo is None
    v["int_pn_1"] *= 1 + 1e-5
    _, fallo = o.comparar_caso(caso, v, 1)
    assert fallo.startswith("interfaz1.pv rt=") and "planilla=" in fallo


def test_oraculo_sin_openpyxl_ni_uno_al_importar():
    src = (ROOT / "scripts" / "oraculo_higrotermico.py").read_text(encoding="utf-8")
    cabecera = src.split("def ", 1)[0]
    assert "import openpyxl" not in cabecera and "import uno" not in cabecera
