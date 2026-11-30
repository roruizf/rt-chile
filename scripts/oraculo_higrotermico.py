"""Oráculo higrotérmico: paridad de u_check.py + condensacion.py con la planilla MINVU «Análisis higrotérmico».

Herramienta de desarrollo (no va al wheel). Fuente: `minvu-analisis-higrotermico-2026-07-13`, copia en
sources/private/analisis-higrotermico-v2026-07-13.xlsm (sha256 en el manifiesto). Nunca se calcula sobre la fuente
ni sobre Drive: cada caso usa una copia en sources/private/oraculo-higrotermico/trabajo/.

  .venv/bin/python scripts/oraculo_higrotermico.py preparar [--para-excel]
  .venv/bin/python scripts/oraculo_higrotermico.py recalcular
  .venv/bin/python scripts/oraculo_higrotermico.py comparar --fuente lo|excel|auto

`recalcular` llama a scripts/recalcular_lo_higrotermico.py con /usr/bin/python3 (LibreOffice + UNO, un solo
soffice). Respaldo Excel: `preparar --para-excel` deja copias con las entradas en para-excel/; se recalculan en Excel
y se guardan en excel/<caso>.xlsm; `comparar --fuente excel` las lee (openpyxl, solo en esa ruta). La planilla se
configura en el modo de condición única (métodos exteriores 3/3, mes 7), que es el que reproduce condensacion.py.
Detalle, mapa y tolerancia: docs/oraculo-higrotermico.md.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "rt-chile" / "scripts"
FUENTE = ROOT / "sources" / "private" / "analisis-higrotermico-v2026-07-13.xlsm"
BASE = ROOT / "sources" / "private" / "oraculo-higrotermico"
PRIVADOS = BASE / "casos-privados.json"
HELPER = ROOT / "scripts" / "recalcular_lo_higrotermico.py"
TOL_REL = 1e-6
TOL_ABS = 1e-9  # para valores cercanos a cero
MAX_CAPAS, MAX_USUARIO = 7, 5
TIPO_PLANILLA = {"muro": "Muro", "techumbre": "Techo", "piso_ventilado": "Piso ventilado"}

# Mapa de celdas (hoja, celda) de la planilla v2026.07.13. Capa 1 de la planilla = la más exterior.
MAPA = {
    "tipo_elemento": ("Configuración", "D14"),          # lista Aux!H2:H4
    "espacio_bajo_cubierta": ("Configuración", "D19"),  # "No aplica" → Ru = 0 (Cálculos!AH7)
    "nombre_sec": [("Configuración", "E25"), ("Configuración", "F25")],
    "fraccion_sec": [("Configuración", "E26"), ("Configuración", "F26")],
    "espesor_capa": [("Configuración", f"C{27 + i}") for i in range(MAX_CAPAS)],
    "material_sec_a": [("Configuración", f"E{27 + i}") for i in range(MAX_CAPAS)],
    "material_sec_b": [("Configuración", f"F{27 + i}") for i in range(MAX_CAPAS)],
    # biblioteca de usuario (tabla MATERIALES_USUARIO, Materiales!C28:M33) y su selección en MATERIALES (B7:K22)
    "usuario_material": [("Materiales", f"F{29 + j}") for j in range(MAX_USUARIO)],
    "usuario_prop_termica": [("Materiales", f"H{29 + j}") for j in range(MAX_USUARIO)],
    "usuario_valor_termico": [("Materiales", f"I{29 + j}") for j in range(MAX_USUARIO)],
    "usuario_prop_vapor": [("Materiales", f"K{29 + j}") for j in range(MAX_USUARIO)],
    "usuario_valor_vapor": [("Materiales", f"L{29 + j}") for j in range(MAX_USUARIO)],
    "sel_biblioteca": [("Materiales", f"E{8 + j}") for j in range(MAX_USUARIO)],
    "sel_material": [("Materiales", f"F{8 + j}") for j in range(MAX_USUARIO)],
    "sel_nombre_largo": [("Materiales", f"C{8 + j}") for j in range(MAX_USUARIO)],
    # modo de condición única y clima (Cálculos)
    "selector_te": ("Cálculos", "BZ4"), "selector_hre": ("Cálculos", "BZ5"),
    "metodo_te": ("Cálculos", "BZ8"), "metodo_hre": ("Cálculos", "BZ9"),
    "metodo_ti": ("Cálculos", "BZ10"), "metodo_hri": ("Cálculos", "BZ11"),
    "phi_sicr_usuario": ("Condensación", "C11"), "mobiliario": ("Condensación", "C12"),
    "te_usuario_mes7": ("Cálculos", "CG10"), "hre_usuario_mes7": ("Cálculos", "CK10"),
    # salidas
    "phi_sicr": ("Cálculos", "BZ13"), "mes": ("Cálculos", "BZ15"),
    "Rsi": ("Cálculos", "AH14"), "Rse": ("Cálculos", "AH15"), "R_tot": ("Cálculos", "AH19"),
    "te": ("Cálculos", "CH10"), "phie": ("Cálculos", "CL10"), "pe": ("Cálculos", "CM10"),
    "ti": ("Cálculos", "CP10"), "pi": ("Cálculos", "CV10"), "phii": ("Cálculos", "CY10"),
    "Rt_A": ("Cálculos", "BD5"), "U_A": ("Cálculos", "BG5"), "SdT_A": ("Cálculos", "BP5"),
    "cumple_sup_A": ("Cálculos", "BN5"),
    # COND_INTERSTICIAL (Cálculos!CW19:EI187): mes 7, sección 1, capas 1..7 en las filas 20..26
    "int_mes": [("Cálculos", f"CW{20 + i}") for i in range(MAX_CAPAS)],
    "int_seccion": [("Cálculos", f"CX{20 + i}") for i in range(MAX_CAPAS)],
    "int_capa": [("Cálculos", f"CY{20 + i}") for i in range(MAX_CAPAS)],
    "int_theta": [("Cálculos", f"DB{20 + i}") for i in range(MAX_CAPAS)],
    "int_psat": [("Cálculos", f"DE{20 + i}") for i in range(MAX_CAPAS)],
    "int_pn": [("Cálculos", f"DF{20 + i}") for i in range(MAX_CAPAS)],
    "int_condensa": [("Cálculos", f"DG{20 + i}") for i in range(MAX_CAPAS)],
}

# Casos públicos: Casa Los Coihues (Dalcahue). Capas de interior a exterior; μ de la hoja Materiales de la planilla.
CASOS_PUBLICOS = [
    {"id": "coihues-muro", "comuna": "Dalcahue", "uso": "residencial", "elemento": {"elemento": "muro", "secciones": [
        {"fraccion": 1, "capas": [
            {"nombre": "OSB 11,1 mm", "e_m": 0.0111, "lambda": 0.10, "mu": 371,
             "fuente_mu": "planilla, Materiales fila 76 (OSB ρ 650, DITEC); λ del proyecto"},
            {"nombre": "EPS 78 mm", "e_m": 0.078, "lambda": 0.0413, "mu": 35, "aislante": True,
             "fuente_mu": "planilla, Materiales fila 48 (EPS ρ 15, λ 0,0413)"},
            {"nombre": "OSB 11,1 mm", "e_m": 0.0111, "lambda": 0.10, "mu": 371,
             "fuente_mu": "planilla, Materiales fila 76 (OSB ρ 650, DITEC); λ del proyecto"}]}]}},
    {"id": "coihues-techumbre", "comuna": "Dalcahue", "uso": "residencial", "elemento": {"elemento": "techumbre", "secciones": [
        {"fraccion": 1, "capas": [
            {"nombre": "yeso-cartón 10 mm", "e_m": 0.010, "lambda": 0.25, "mu": 20,
             "fuente_mu": "planilla, Materiales fila 106 (Yeso Cartón ST); λ del proyecto"},
            {"nombre": "fibra de poliéster 100 mm", "e_m": 0.100, "lambda": 0.040, "mu": 2, "aislante": True,
             "fuente_mu": "planilla, Materiales fila 55 (Fibra de poliéster); λ del proyecto"}]}]}},
    {"id": "coihues-piso", "comuna": "Dalcahue", "uso": "residencial", "elemento": {"elemento": "piso_ventilado", "secciones": [
        {"fraccion": 1, "capas": [
            {"nombre": "terciado 18 mm", "e_m": 0.018, "lambda": 0.13, "mu": 200,
             "fuente_mu": "planilla, Materiales fila 257 (contrachapada ρ 500, λ 0,13; μ seco)"}]}]}},
]


def _modulo(nombre: str):
    spec = importlib.util.spec_from_file_location(f"_oraculo_{nombre}", SCRIPTS / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def casos_privados() -> list[dict]:
    if not PRIVADOS.exists():
        return []
    d = json.loads(PRIVADOS.read_text(encoding="utf-8"))
    return list(d["casos"] if isinstance(d, dict) else d)


def todos_los_casos() -> list[dict]:
    return CASOS_PUBLICOS + casos_privados()


def calcular_rt(caso: dict) -> dict:
    """Resultado de rt-chile (u_check + condensacion) para un caso."""
    uc, co = _modulo("u_check"), _modulo("condensacion")
    el = caso["elemento"]
    r = co.calcular(el, comuna=caso.get("comuna"), clima=caso.get("clima"), uso=caso.get("uso", "residencial"))
    return {"u_check": uc.calcular(el), "condensacion": r}


def _plan_caso(caso: dict, rt: dict, copia: Path, salida: Path, formulas: bool = False) -> dict:
    """Escrituras y lecturas de un caso. formulas=True escribe referencias (para Excel) en vez de la copia en 2 pasadas."""
    el = caso["elemento"]
    if len(el["secciones"]) != 1:
        raise ValueError(f"{caso['id']}: el oráculo compara casos de una sección")
    capas = list(reversed(el["secciones"][0]["capas"]))  # planilla: capa 1 = exterior
    if len(capas) > MAX_CAPAS:
        raise ValueError(f"{caso['id']}: más de {MAX_CAPAS} capas")
    clima = rt["condensacion"]["clima"]
    if clima is None:
        raise ValueError(f"{caso['id']}: sin clima ({rt['condensacion']['faltantes']})")
    w = [
        (*MAPA["tipo_elemento"], TIPO_PLANILLA[el["elemento"]]), (*MAPA["espacio_bajo_cubierta"], "No aplica"),
        (*MAPA["nombre_sec"][0], "A"), (*MAPA["nombre_sec"][1], "B"),
        (*MAPA["fraccion_sec"][0], 1), (*MAPA["fraccion_sec"][1], 0),
        (*MAPA["metodo_te"], 3), (*MAPA["metodo_hre"], 3), (*MAPA["metodo_ti"], 2), (*MAPA["metodo_hri"], 3),
        (*MAPA["selector_te"], 2), (*MAPA["selector_hre"], 2),
        (*MAPA["te_usuario_mes7"], clima["t_ext_c"]), (*MAPA["hre_usuario_mes7"], clima["hr_ext_pct"] / 100),
        (*MAPA["phi_sicr_usuario"], 1), (*MAPA["mobiliario"], "No"),
    ]
    materiales: dict[tuple, int] = {}
    copiar = []
    for i, c in enumerate(capas):
        if "lambda" not in c:
            raise ValueError(f"{caso['id']}: capa sin λ ({c.get('nombre')})")
        vapor = ("Sd [m]", float(c["sd_m"])) if "sd_m" in c else ("μ []", 1e6 if str(c["mu"]).lower() in ("inf", "infinito") else float(c["mu"]))
        clave = (float(c["lambda"]), vapor)
        if clave not in materiales:
            j = len(materiales)
            if j >= MAX_USUARIO:
                raise ValueError(f"{caso['id']}: más de {MAX_USUARIO} materiales distintos")
            materiales[clave] = j
            nombre = f"rtc-m{j + 1}"
            w += [(*MAPA["usuario_material"][j], nombre), (*MAPA["usuario_prop_termica"][j], "λ [W/mK]"),
                  (*MAPA["usuario_valor_termico"][j], float(c["lambda"])), (*MAPA["usuario_prop_vapor"][j], vapor[0]),
                  (*MAPA["usuario_valor_vapor"][j], vapor[1]),
                  (*MAPA["sel_biblioteca"][j], "Usuario"), (*MAPA["sel_material"][j], nombre)]
        j = materiales[clave]
        w.append((*MAPA["espesor_capa"][i], float(c["e_m"])))
        src = MAPA["sel_nombre_largo"][j]
        for dst in (MAPA["material_sec_a"][i], MAPA["material_sec_b"][i]):
            if formulas:
                w.append((*dst, f"={src[0]}!{src[1]}"))
            else:
                copiar.append([*dst, *src])
    leer = {}
    for k, v in MAPA.items():
        if k.startswith(("usuario_", "sel_", "material_", "espesor_", "nombre_", "fraccion_")) or k in (
                "tipo_elemento", "espacio_bajo_cubierta", "selector_te", "selector_hre", "te_usuario_mes7",
                "hre_usuario_mes7", "phi_sicr_usuario", "mobiliario"):
            continue
        if isinstance(v, list):
            for n, cel in enumerate(v, start=1):
                leer[f"{k}_{n}"] = list(cel)
        else:
            leer[k] = list(v)
    return {"id": caso["id"], "copia": str(copia), "salida": str(salida), "escribir": [list(x) for x in w],
            "copiar": copiar, "leer": leer, "n_capas": len(capas)}


def preparar(para_excel: bool = False) -> list[dict]:
    if not FUENTE.exists():
        raise SystemExit(f"falta la copia de la planilla: {FUENTE.relative_to(ROOT)}")
    destino = BASE / ("para-excel" if para_excel else "trabajo")
    destino.mkdir(parents=True, exist_ok=True)
    planes = []
    for caso in todos_los_casos():
        copia = destino / f"{caso['id']}.xlsm"
        shutil.copyfile(FUENTE, copia)
        planes.append(_plan_caso(caso, calcular_rt(caso), copia, BASE / "resultados" / f"{caso['id']}.json",
                                 formulas=para_excel))
    if para_excel:
        import openpyxl  # solo en la ruta Excel
        for p in planes:
            wb = openpyxl.load_workbook(p["copia"], keep_vba=True)
            for hoja, celda, valor in p["escribir"]:
                wb[hoja][celda] = valor
            wb.save(p["copia"])
        print(f"copias para Excel en {destino.relative_to(ROOT)}: recalcular en Excel y guardar en "
              f"{(BASE / 'excel').relative_to(ROOT)}/<caso>.xlsm")
    (BASE / "plan.json").write_text(json.dumps({"casos": planes}, ensure_ascii=False, indent=1), encoding="utf-8")
    return planes


def recalcular() -> list[dict]:
    planes = preparar()
    r = subprocess.run(["/usr/bin/python3", str(HELPER), str(BASE / "plan.json")])
    if r.returncode != 0:
        raise SystemExit(f"recalcular_lo_higrotermico.py terminó con código {r.returncode}")
    return planes


def _valores_excel(plan: dict) -> dict:
    import openpyxl  # solo en la ruta Excel
    wb = openpyxl.load_workbook(BASE / "excel" / f"{plan['id']}.xlsm", data_only=True)
    return {k: wb[h][c].value for k, (h, c) in plan["leer"].items()}


def igual(rt: float, planilla, tol_rel: float = TOL_REL, tol_abs: float = TOL_ABS) -> bool:
    """Comparación estricta: |rt − planilla| <= max(tol_rel·|planilla|, tol_abs)."""
    if not isinstance(planilla, (int, float)) or isinstance(planilla, bool):
        return False
    return abs(float(rt) - float(planilla)) <= max(tol_rel * abs(float(planilla)), tol_abs)


def comparar_caso(caso: dict, v: dict, n_capas: int) -> tuple[list, str | None]:
    """Lista de (campo, rt, planilla) comparados y el primer campo distinto (o None)."""
    rt = calcular_rt(caso)
    co, uc = rt["condensacion"], rt["u_check"]
    a = co["secciones"]["A"]
    pares = [("modo.metodo_te", 3, v["metodo_te"]), ("modo.metodo_hre", 3, v["metodo_hre"]), ("modo.mes", 7, v["mes"]),
             ("phi_sicr", co["phi_crit_pct"] / 100, v["phi_sicr"]),
             ("te", co["clima"]["t_ext_c"], v["te"]), ("phie", co["clima"]["hr_ext_pct"] / 100, v["phie"]),
             ("ti", co["interior"]["t_c"], v["ti"]), ("phii", co["interior"]["hr_pct"] / 100, v["phii"]),
             ("pe", co["clima"]["pv_ext"], v["pe"]), ("pi", a["superficial"]["pv_int"], v["pi"]),
             ("Rt_A", a["Rt"], v["Rt_A"]), ("U_A", a["U"], v["U_A"]),
             # u_check publica U con 3 decimales: se compara a esa precisión contra 1/R_tot de la planilla
             ("U_u_check_3dec", uc["U"], round(1 / v["R_tot"], 3) if isinstance(v["R_tot"], (int, float)) else v["R_tot"]),
             ("theta_si", a["superficial"]["theta_si"], v[f"int_theta_{MAX_CAPAS}"])]
    inter = a["intersticial"]["interfaces"] if a["intersticial"] else []
    for n in range(1, n_capas + 1):
        i = inter[n - 1] if n <= len(inter) else {"theta": None, "psat": None, "pv": None}
        pares += [(f"interfaz{n}.theta", i["theta"], v[f"int_theta_{n}"]), (f"interfaz{n}.psat", i["psat"], v[f"int_psat_{n}"]),
                  (f"interfaz{n}.pv", i["pv"], v[f"int_pn_{n}"])]
    booleanos = [("riesgo_superficial", a["superficial"]["riesgo"], not v["cumple_sup_A"] if isinstance(v["cumple_sup_A"], (bool, int, float)) else v["cumple_sup_A"]),
                 ("riesgo_intersticial", a["intersticial"]["riesgo"] if a["intersticial"] else None,
                  any(bool(v[f"int_condensa_{n}"]) for n in range(1, n_capas + 1)))]
    for campo, x, y in pares:
        if x is None or not igual(x, y):
            return pares + booleanos, f"{campo} rt={x} planilla={y}"
    for campo, x, y in booleanos:
        if x is None or bool(x) != bool(y):
            return pares + booleanos, f"{campo} rt={x} planilla={y}"
    return pares + booleanos, None


def comparar(fuente: str) -> int:
    casos = todos_los_casos()
    if fuente == "auto":
        fuente = "excel" if all((BASE / "excel" / f"{c['id']}.xlsm").exists() for c in casos) else "lo"
    planes = recalcular() if fuente == "lo" else preparar()
    por_id = {c["id"]: c for c in casos}
    for p in planes:
        caso = por_id[p["id"]]
        if fuente == "lo":
            v = json.loads(Path(p["salida"]).read_text(encoding="utf-8"))["valores"]
        else:
            v = _valores_excel(p)
        try:
            pares, fallo = comparar_caso(caso, v, p["n_capas"])
        except (KeyError, TypeError, ZeroDivisionError) as e:
            print(f"HIGROTERMICO FAIL: {caso['id']} lectura rt=- planilla={e!r}")
            return 1
        if fallo:
            print(f"HIGROTERMICO FAIL: {caso['id']} {fallo}")
            return 1
        print(f"{caso['id']}: OK ({len(pares)} valores, fuente {fuente})")
    print(f"HIGROTERMICO OK ({len(planes)} casos)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("preparar")
    pr.add_argument("--para-excel", action="store_true")
    sub.add_parser("recalcular")
    co = sub.add_parser("comparar")
    co.add_argument("--fuente", choices=("lo", "excel", "auto"), default="auto")
    a = ap.parse_args(argv)
    if a.cmd == "preparar":
        preparar(a.para_excel)
        return 0
    if a.cmd == "recalcular":
        recalcular()
        return 0
    return comparar(a.fuente)


if __name__ == "__main__":
    sys.exit(main())
