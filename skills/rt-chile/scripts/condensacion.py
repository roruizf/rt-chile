"""Riesgo de condensación superficial e intersticial en un momento único (DS 15 num. 1.B / 2.B; Res. Ex. 1802).

Algoritmo propio, escrito a partir de las fórmulas de la planilla MINVU «Análisis higrotérmico» v2026.07.13
(`minvu-analisis-higrotermico-2026-07-13`, copia en sources/private/, leída como ZIP/XML), en su modo de condición única
(hoja Cálculos: Método_temperatura_exterior = Método_humedad_relativa_exterior = 3, celdas BZ8 y BZ9; mes de análisis 7,
BZ15; φsicr = 1 en ese modo, BZ13; Rsi de condensación = Rsi del Anexo 2 sin mobiliario, BZ19):

- Presión de saturación (Pa), hoja Cálculos, tabla CLIMA, celdas CI4 y CR4 (y COND_INTERSTICIAL!DE20):
  θ >= 0: 610,5·exp(17,269·θ/(237,3 + θ));  θ < 0: 610,5·exp(21,875·θ/(265,5 + θ)).
- Presiones de vapor: Pe = φe·psat(θe) (CLIMA, CM4) y Pi = φi·psat(θi) (CLIMA, CV4, método de HR interior 3).
- Superficial: la planilla calcula psat(θsi,mín) = Pi/φsicr (COND_SUPERFICIAL_CONDICIONES, CE20), invierte la
  expresión de psat (CF20), obtiene fRsi,mín y Rt,mín = Rsi/(1 − fRsi,mín) (CG20, CH20) y marca riesgo si
  Rt <= Rt,mín (COND_SUPERFICIAL, CN20). Aquí se usa la forma equivalente: θsi = θi − Rsi·(θi − θe)/Rt,
  φsi = Pi/psat(θsi) y riesgo si φsi >= φsicr; se informa además Rt_min.
- Intersticial: capas numeradas desde el exterior (SECCIONES_CAPAS). Interfaz n = cara interior de la capa n:
  R'n = Rse + ΣR(1..n) (X16), θn = θe + R'n·(θi − θe)/Rt (COND_INTERSTICIAL, DB20); S'd,n = ΣSd(1..n) con Sd = μ·d
  o Sd dado (AB16, AC16), Pn = Pe + S'd,n·(Pi − Pe)/SdT (DF20); condensa si Pn >= psat(θn) (DG20).
  La última interfaz es la superficie interior. La planilla además acumula agua mes a mes; aquí no (momento único).

Condiciones de la Res. Ex. 1802 (data/res1802_condiciones.csv): interior 19 °C / 75 %, φsicr 100 % (80 % para moho,
opcional), μ infinito = 1·10^6; clima exterior del Anexo 1 por comuna (zona.py) o explícito. Excepciones del num. 1.3:
(1) revestimiento interior con μ infinito → solo superficial; (2) revestimiento exterior con cámara de aire
(`"exterior_ventilado": true`) → no se considera; (3) techumbre: revestimiento exterior de μ infinito sobre barrera
hidrófuga (`"excluir_intersticial": true`) → fuera del cálculo intersticial; (4) sección de puente térmico puntual
(`"puntual": true`) con fracción <= 0,10 → exceptuada.

Además, según la NCh 1973:2014 (fuente `nch1973`, leída el 2026-12-18), sin cambiar el resultado A/B de la planilla:
- 5.1 y 6.1 (texto chileno): el cálculo vale para **todas** las secciones. Se calculan todas las no exceptuadas en
  "todas_las_secciones" y "riesgo_todas_secciones"; si una sección intermedia condensa y A/B no, se avisa.
- 6.4.1: capas con R > 0,25 se dividen en subcapas imaginarias de R <= 0,25 ("riesgo_subcapas"), para no pasar por
  alto condensación dentro de un aislante grueso.
- Res. Ex. 1802 Anexo 2: "mobiliario": true usa Rsi 0,25 en la condensación superficial (opción de la resolución).
- Cámara muy ventilada: se descartan las capas exteriores (excepción 2); se mantiene Rse 0,04 del Anexo 2, del lado
  seguro frente a la Rse = Rsi de la NCh 1973 6.4.2.

Entrada: las capas de cada sección van del INTERIOR al EXTERIOR, cada una con e_m y lambda (o R) y, para el cálculo
intersticial, "mu" o "sd_m" (μ nunca se supone: si falta, el resultado intersticial es null y se nombra la capa).

Uso:
  python condensacion.py entrada.json [--moho]
  {"comuna": "Dalcahue" | "zona": "G" | "clima": {"t_ext_c": 3.5, "hr_ext_pct": 98}, "uso": "residencial",
   "elemento": {"elemento": "muro", "secciones": [{"fraccion": 1, "capas": [{...}, ...]}]}}
Herramienta de apoyo: no reemplaza la memoria de cálculo ni la planilla MINVU.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DATA = AQUI.parent / "data"
ELEMENTO_RS = {"techumbre": "techo", "muro": "muro", "piso_ventilado": "piso_ventilado"}
AVISO_PLANILLA = ("Acreditar con la planilla MINVU «Análisis higrotérmico» o una memoria de cálculo "
                  "(DS 15 num. 1.B; Res. Ex. 1802).")
FUENTE_COND = "Res. Ex. 1802 num. 1.1–1.3 (`res-ex-1802-2025`)"


def _zona_mod():
    spec = importlib.util.spec_from_file_location("_rt_cond_zona", AQUI / "zona.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def condiciones() -> dict[str, float]:
    with (DATA / "res1802_condiciones.csv").open(encoding="utf-8") as f:
        return {r["parametro"]: float(r["valor"]) for r in csv.DictReader(f)}


def _rs(elemento: str) -> tuple[float, float]:
    with (DATA / "res1802_anexo2_rs.csv").open(encoding="utf-8") as f:
        rs = {r["elemento"]: (float(r["rsi_m2k_w"]), float(r["rse_m2k_w"])) for r in csv.DictReader(f)}
    return rs[ELEMENTO_RS[elemento]]


def _rs_mobiliario() -> float:
    with (DATA / "res1802_anexo2_rs.csv").open(encoding="utf-8") as f:
        return next(float(r["rsi_m2k_w"]) for r in csv.DictReader(f) if r["elemento"].startswith("mobiliario"))


def psat(theta: float) -> float:
    """Presión de saturación (Pa) con la expresión de la planilla MINVU (Cálculos, CLIMA!CI4)."""
    if theta >= 0:
        return 610.5 * math.exp(17.269 * theta / (237.3 + theta))
    return 610.5 * math.exp(21.875 * theta / (265.5 + theta))


def theta_de_psat(p: float) -> float:
    """Inversa de psat (COND_SUPERFICIAL_CONDICIONES!CF20)."""
    x = math.log(p / 610.5)
    return 237.3 * x / (17.269 - x) if p >= 610.5 else 265.5 * x / (21.875 - x)


def _r(c: dict) -> float:
    if "R" in c:
        return float(c["R"])
    e = float(c["e_m"])
    if e < 0:
        raise ValueError(f"e_m debe ser >= 0 en {c}")
    return 0.0 if e == 0 else e / float(c["lambda"])


def _sd(c: dict, mu_inf: float) -> float | None:
    if "sd_m" in c:
        return float(c["sd_m"])
    if "mu" not in c:
        return None
    mu = mu_inf if str(c["mu"]).lower() in ("inf", "infinito") else float(c["mu"])
    return mu * float(c.get("e_m", 0))


def _mu_infinito(c: dict, mu_inf: float) -> bool:
    if "mu" not in c:
        return False
    return str(c["mu"]).lower() in ("inf", "infinito") or float(c["mu"]) >= mu_inf


def _clima(comuna, zona, clima, faltantes: list, avisos: list) -> dict | None:
    if clima:
        return {"t_ext_c": float(clima["t_ext_c"]), "hr_ext_pct": float(clima["hr_ext_pct"]),
                "fuente": clima.get("fuente", "declarado por el usuario")}
    if not comuna:
        faltantes.append("clima exterior: comuna (Anexo 1 de la Res. Ex. 1802) o clima {t_ext_c, hr_ext_pct}")
        return None
    z = _zona_mod().zona(comuna)
    opciones = z.get("clima_condensacion") or []
    if zona:
        opciones = [o for o in opciones if o.get("zona") == str(zona).upper()]
    if len(opciones) != 1:
        faltantes.append(f"clima exterior de {comuna}: " + ("sin dato en el Anexo 1" if not opciones else
                         f"{len(opciones)} climas posibles según la zona o localidad; indicar zona o clima"))
        return None
    o = opciones[0]
    if o.get("condicion"):
        avisos.append(f"Clima del Anexo 1 con condición: {o['condicion']}.")
    return {"t_ext_c": float(o["t_ext_c"]), "hr_ext_pct": float(o["hr_ext_pct"]),
            "fuente": f"Res. Ex. 1802 Anexo 1, {z['comuna']} (zona {o.get('zona')})"}


def _superficial(rt: float, rsi: float, ti: float, te: float, pi: float, phi_crit: float) -> dict:
    theta_si = ti - rsi * (ti - te) / rt
    ps = psat(theta_si)
    phi = pi / ps
    theta_min = theta_de_psat(pi / phi_crit)
    f_min = (theta_min - te) / (ti - te)
    return {"theta_si": theta_si, "psat_si": ps, "pv_int": pi, "phi_si_pct": 100 * phi,
            "Rt_min": rsi / (1 - f_min) if f_min < 1 else None, "riesgo": phi >= phi_crit - 1e-12}


def _intersticial(capas_ie: list[dict], rsi: float, rse: float, ti: float, te: float, pi: float, pe: float,
                  mu_inf: float, faltantes: list, nombre_sec: str) -> dict | None:
    """capas_ie: interior → exterior. Interfaces numeradas desde el exterior (como la planilla)."""
    ext = list(reversed(capas_ie))
    sds = [_sd(c, mu_inf) for c in ext]
    sin = [c.get("nombre", f"capa {len(ext) - i}") for i, (c, s) in enumerate(zip(ext, sds)) if s is None]
    if sin:
        faltantes.append(f"sección {nombre_sec}: μ o sd_m de " + ", ".join(sin) + " (no se supone)")
        return None
    sdt = sum(sds)
    if sdt <= 0:
        faltantes.append(f"sección {nombre_sec}: Sd total 0 (sin resistencia al vapor declarada)")
        return None
    rt = rsi + rse + sum(_r(c) for c in ext)
    interfaces, r_acc, sd_acc = [], rse, 0.0
    for n, (c, sd) in enumerate(zip(ext, sds), start=1):
        r_acc += _r(c)
        sd_acc += sd
        th = te + r_acc * (ti - te) / rt
        ps = psat(th)
        pv = pe + sd_acc * (pi - pe) / sdt
        interfaces.append({"posicion": n, "capa": c.get("nombre", f"capa {n}"), "theta": th, "psat": ps, "pv": pv,
                           "condensa": pv >= ps})
    return {"interfaces": interfaces, "riesgo": any(i["condensa"] for i in interfaces), "exceptuado": False,
            "riesgo_subcapas": _riesgo_subcapas(ext, sds, rsi, rse, ti, te, pi, pe),
            "orden": "posicion 1 = cara interior de la capa más exterior; la última es la superficie interior"}


R_SUBCAPA = 0.25  # NCh 1973:2014 6.4.1: R máximo de cada subcapa imaginaria


def _riesgo_subcapas(ext: list, sds: list, rsi: float, rse: float, ti: float, te: float, pi: float, pe: float) -> dict:
    """Glaser con las capas de R > 0,25 divididas en subcapas iguales de R <= 0,25 (NCh 1973 6.4.1)."""
    rt = rsi + rse + sum(_r(c) for c in ext)
    sdt = sum(sds)
    r_acc, sd_acc, capas = rse, 0.0, []
    for c, sd in zip(ext, sds):
        r = _r(c)
        n = max(1, int(math_ceil(r / R_SUBCAPA)))
        for k in range(n):
            r_acc += r / n
            sd_acc += sd / n
            if pe + sd_acc * (pi - pe) / sdt >= psat(te + r_acc * (ti - te) / rt) and k < n - 1:
                capas.append(c.get("nombre", ""))
    capas = sorted(set(capas))
    return {"riesgo": bool(capas), "capas_con_condensacion_interna": capas}


def math_ceil(x: float) -> int:
    return int(math.ceil(x - 1e-12))


def calcular(elemento: dict, comuna: str | None = None, zona: str | None = None, clima: dict | None = None,
             uso: str = "residencial", moho: bool = False, mobiliario: bool = False) -> dict:
    tipo = elemento["elemento"]
    faltantes: list[str] = []
    avisos: list[str] = [AVISO_PLANILLA]
    exc: list[str] = []
    out = {"elemento": tipo, "aplica": True, "interior": None, "clima": None, "phi_crit_pct": None,
           "secciones": {"A": None, "B": None}, "riesgo": None, "excepciones_aplicadas": exc,
           "faltantes": faltantes, "avisos": avisos, "fuentes": [FUENTE_COND, "Res. Ex. 1802 Anexo 2 (Rsi/Rse)"]}
    if uso == "hotel":
        out["aplica"] = False
        avisos.append("Hoteles: la exigencia B no aplica (vias-acreditacion.md §2).")
        return out
    if tipo not in ELEMENTO_RS:
        raise ValueError(f"la condensación se verifica en techumbre, muro o piso_ventilado (no {tipo})")
    cond = condiciones()
    mu_inf = cond["mu_infinito"]
    ti, hri = cond["t_int_c"], cond["hr_int_pct"]
    phi_crit = (cond["phi_moho_pct"] if moho else cond["phi_crit_pct"]) / 100
    out["interior"] = {"t_c": ti, "hr_pct": hri, "fuente": "Res. Ex. 1802 num. 1.2"}
    out["phi_crit_pct"] = phi_crit * 100
    if moho:
        avisos.append("Evaluación de moho: φsicr = 80 % (Res. Ex. 1802 num. 1.1, opcional).")
    cl = _clima(comuna, zona, clima, faltantes, avisos)
    out["clima"] = cl
    rsi, rse = _rs(tipo)
    rsi_sup = rsi
    if mobiliario or elemento.get("mobiliario"):
        rsi_sup = _rs_mobiliario()
        avisos.append("Condensación superficial con Rsi {} por mobiliario (Res. Ex. 1802 Anexo 2, opcional).".format(rsi_sup))
    # λ por material (Tabla G.1) y cámaras de aire sin R (Tabla 8 o Anexo D) de la NCh 853:2021, igual que u_check.py
    spec = importlib.util.spec_from_file_location("_rt_cond_u", AQUI / "u_check.py")
    um = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(um)
    secciones = um.resolver_capas(elemento["secciones"], tipo)
    # excepción 2: revestimiento exterior con cámara de aire
    secs = []
    for s in secciones:
        capas = list(s["capas"])
        vent = [i for i, c in enumerate(capas) if c.get("exterior_ventilado")]
        if vent:
            if vent != list(range(len(capas) - len(vent), len(capas))):
                raise ValueError("las capas exterior_ventilado deben ser las más exteriores (capas de interior a exterior)")
            capas = capas[:len(capas) - len(vent)]
            if "1.3-2" not in exc:
                exc.append("1.3-2")
                avisos.append("Excepción 2 (num. 1.3): no se considera el revestimiento exterior con cámara de aire.")
        secs.append(dict(s, capas=capas))
    rt_sec = [rsi + rse + sum(_r(c) for c in s["capas"]) for s in secs]
    # excepción 4: puentes térmicos puntuales <= 10 %
    validas = []
    for i, s in enumerate(secs):
        if s.get("puntual") and float(s.get("fraccion", 1)) <= 0.10 + 1e-12:
            if "1.3-4" not in exc:
                exc.append("1.3-4")
            avisos.append(f"Excepción 4 (num. 1.3): sección {i + 1} (puente térmico puntual, fracción "
                          f"{float(s['fraccion']):g}) exceptuada del cálculo.")
        else:
            validas.append(i)
    if not validas:
        faltantes.append("ninguna sección sin exceptuar")
        return out
    ia = max(validas, key=lambda i: rt_sec[i])
    ib = min(validas, key=lambda i: rt_sec[i])
    if ib == ia:
        ib = None
        avisos.append("Supuesto: una sola sección calculable; sin puente térmico declarado, la sección B queda vacía.")
    if cl is None:
        return out
    te, hre = cl["t_ext_c"], cl["hr_ext_pct"]
    pi = hri / 100 * psat(ti)
    pe = hre / 100 * psat(te)
    riesgos = []
    for letra, i in (("A", ia), ("B", ib)):
        if i is None:
            continue
        s = secs[i]
        rt = rt_sec[i]
        sec = {"indice": i + 1, "fraccion": float(s.get("fraccion", 1)), "Rt": rt, "U": 1 / rt,
               "superficial": _superficial(rt, rsi_sup, ti, te, pi, phi_crit), "intersticial": None}
        riesgos.append(sec["superficial"]["riesgo"])
        capas = s["capas"]
        if capas and _mu_infinito(capas[0], mu_inf):
            if "1.3-1" not in exc:
                exc.append("1.3-1")
                avisos.append("Excepción 1 (num. 1.3): revestimiento interior con μ infinito: solo condensación superficial.")
            sec["intersticial"] = {"interfaces": [], "riesgo": None, "exceptuado": True}
        else:
            capas_i = capas
            if any(c.get("excluir_intersticial") for c in capas):
                if tipo == "techumbre":
                    capas_i = [c for c in capas if not c.get("excluir_intersticial")]
                    if "1.3-3" not in exc:
                        exc.append("1.3-3")
                        avisos.append("Excepción 3 (num. 1.3): revestimiento exterior de μ infinito sobre barrera "
                                      "hidrófuga fuera del cálculo intersticial.")
                else:
                    avisos.append("excluir_intersticial solo aplica a techumbres (num. 1.3, excepción 3): ignorado.")
            sec["intersticial"] = _intersticial(capas_i, rsi, rse, ti, te, pi, pe, mu_inf, faltantes, letra)
            riesgos.append(None if sec["intersticial"] is None else sec["intersticial"]["riesgo"])
        out["secciones"][letra] = sec
    out["clima"] = dict(cl, pv_ext=pe)
    out["riesgo"] = True if any(r is True for r in riesgos) else (None if any(r is None for r in riesgos) else False)
    # NCh 1973 5.1 y 6.1: todas las secciones no exceptuadas
    todas = []
    for i in validas:
        s = secs[i]
        sup = _superficial(rt_sec[i], rsi_sup, ti, te, pi, phi_crit)
        inter = None
        if s["capas"] and _mu_infinito(s["capas"][0], mu_inf):
            inter = {"riesgo": None, "exceptuado": True, "riesgo_subcapas": {"riesgo": False}}
        else:
            capas_i = s["capas"]
            if tipo == "techumbre":
                capas_i = [c for c in capas_i if not c.get("excluir_intersticial")]
            inter = _intersticial(capas_i, rsi, rse, ti, te, pi, pe, mu_inf, [], str(i + 1))
        todas.append({"indice": i + 1, "fraccion": float(s.get("fraccion", 1)), "Rt": rt_sec[i],
                      "riesgo_superficial": sup["riesgo"],
                      "riesgo_intersticial": None if inter is None else inter["riesgo"],
                      "riesgo_subcapas": None if inter is None else inter["riesgo_subcapas"]["riesgo"]})
    out["todas_las_secciones"] = todas
    vals = [t["riesgo_superficial"] for t in todas] + [t["riesgo_intersticial"] for t in todas]
    out["riesgo_todas_secciones"] = True if any(v is True for v in vals) else (
        None if any(v is None for v in vals) else False)
    if out["riesgo_todas_secciones"] is True and out["riesgo"] is False:
        avisos.append("Una sección distinta de A y B tiene riesgo: la NCh 1973 (5.1 y 6.1) pide que cumplan todas las "
                      "secciones. Revisar esa sección.")
    if any(t["riesgo_subcapas"] for t in todas):
        avisos.append("Con las capas gruesas divididas en subcapas de R <= 0,25 (NCh 1973 6.4.1) aparece condensación "
                      "dentro de una capa: revisar la barrera de vapor o la posición del aislante.")
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--moho"]
    e = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    print(json.dumps(calcular(e["elemento"], e.get("comuna"), e.get("zona"), e.get("clima"), e.get("uso", "residencial"),
                              "--moho" in sys.argv[1:] or bool(e.get("moho")), bool(e.get("mobiliario"))),
                     ensure_ascii=False, indent=2))
