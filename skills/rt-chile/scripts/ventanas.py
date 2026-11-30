"""Verifica el complejo de ventanas residencial (Art. 4.1.10 num. 1.A.5, DS 15/2024).

Opción 1: % máximo de ventanas por orientación según el U de la ventana (Tabla 3).
Opción 2 (zonas B–I): U ponderado ventana + muro, Upvm (Tabla 5).
Datos: skills/rt-chile/data/ds15_t03_*.csv y ds15_t05_*.csv (acto público, verificados).

Uso:
  python ventanas.py proyecto.json
  {"zona": "D", "opcion": "pct" | "upvm", "exposicion_muros_pct": 100,
   "orientaciones": [{"orientacion": "Norte", "sup_paramentos_m2": 40, "sup_ventanas_m2": 12,
                      "u_ventana": 2.8, "u_muro": 0.6}, ...]}
  "sup_paramentos_m2" es la suma de las superficies INTERIORES de los paramentos verticales de esa orientación:
  incluye medianeros en la opción pct y los excluye en la opción upvm (DS 15, 1.A.5 c/b).
  Orientaciones válidas: Norte, Oriente, Sur, Poniente (Oriente y Poniente usan la fila "O-P"), u OGT.
Salida: JSON con el resultado por orientación. Es una herramienta de apoyo, no un informe firmado.

A.5 por unidad habitacional (UH): python ventanas.py --uh uh.json   (ver verificar_uh)
  {"zona": "G", "plan_id": "pda-...", "uh": {"id": "UH-1", "exposicion_muros_pct": 100, "u_muro": 0.4,
   "orientaciones": [{"orientacion": "Sur", "sup_paramentos_m2": 39.3, "sup_paramentos_upvm_m2": 35.0,
                      "ventanas": [{"id": "V1", "sup_m2": 2.0, "u": 2.8}]  |  "sup_ventanas_m2": 2.0, "u_ventana": 2.8}],
   "ventanas_techumbre": [{"id": "VT1", "sup_m2": 0.8, "u": 3.0}]}}
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
FILA = {"Norte": "Norte", "Oriente": "O-P", "Poniente": "O-P", "Sur": "Sur", "OGT": "OGT"}


def _tabla(nombre: str) -> dict[tuple[str, str], dict[float, str]]:
    out = {}
    with (DATA / nombre).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[(r["zona"], r["orientacion"])] = {float(k[5:]): v for k, v in r.items() if k.startswith("u_le_")}
    return out


T3 = _tabla("ds15_t03_ventanas_pct_residencial.csv")
T5 = _tabla("ds15_t05_upvm_residencial.csv")


def columna_u(u_ventana: float, columnas: list[float]) -> float | None:
    """Primera columna 'U ≤ x' que contiene el U de la ventana (None si supera la última)."""
    for x in sorted(columnas):
        if u_ventana <= x + 1e-9:
            return x
    return None


def azimut_a_orientacion(azimut: float) -> str:
    """Tabla 4: N [315,45), O [45,135), S [135,225), P [225,315); 0° = norte geográfico."""
    a = azimut % 360
    if a >= 315 or a < 45:
        return "Norte"
    if a < 135:
        return "Oriente"
    if a < 225:
        return "Sur"
    return "Poniente"


def pct_max(zona: str, orientacion: str, u_ventana: float) -> float | None:
    fila = T3[(zona, FILA[orientacion])]
    col = columna_u(u_ventana, list(fila))
    return None if col is None else float(fila[col])


def upvm_max(zona: str, orientacion: str, u_ventana: float) -> float | None:
    if orientacion == "OGT":
        raise ValueError("La Tabla 5 no tiene fila OGT")
    fila = T5[(zona, FILA[orientacion])]
    col = columna_u(u_ventana, list(fila))
    if col is None or fila[col] in ("na", ""):
        return None
    return float(fila[col])


def verificar(p: dict) -> dict:
    zona, opcion = p["zona"].upper(), p.get("opcion", "pct")
    if zona not in "ABCDEFGHI" or len(zona) != 1:
        raise ValueError(f"zona inválida: {zona}")
    if opcion == "upvm" and zona == "A":
        raise ValueError("Upvm solo se permite en zonas B a I (DS 15, 1.A.5)")
    avisos = []
    orients = p["orientaciones"]
    if opcion == "pct" and p.get("exposicion_muros_pct", 100) < 60:
        # menos del 60 % expuesto: solo OGT sobre el total de paramentos
        avisos.append("Exposición < 60 %: se aplica solo la fila OGT sobre el total de paramentos (1.A.5).")
        orients = [{"orientacion": "OGT",
                    "sup_paramentos_m2": sum(o["sup_paramentos_m2"] for o in orients),
                    "sup_ventanas_m2": sum(o["sup_ventanas_m2"] for o in orients),
                    "u_ventana": max(o["u_ventana"] for o in orients)}]
    res = []
    for o in orients:
        ori = o["orientacion"]
        if ori not in FILA:
            raise ValueError(f"orientación inválida: {ori}")
        sp, sv, uv = float(o["sup_paramentos_m2"]), float(o["sup_ventanas_m2"]), float(o["u_ventana"])
        if opcion == "pct":
            lim = pct_max(zona, ori, uv)
            smv = None if lim is None else sp * lim / 100
            ok = smv is not None and sv <= smv + 1e-9
            res.append({"orientacion": ori, "u_ventana": uv, "pct_max": lim, "SMV_m2": smv,
                        "sup_ventanas_m2": sv, "pct_proyecto": round(100 * sv / sp, 2) if sp else None,
                        "cumple": ok, "fuente": "DS 15 Tabla 3"})
        else:
            um = float(o["u_muro"])
            sm = sp - sv
            if sm < 0:
                raise ValueError(f"{ori}: superficie de ventanas mayor que la de paramentos")
            upvm = (um * sm + uv * sv) / (sm + sv) if (sm + sv) else 0.0
            lim = upvm_max(zona, ori, uv)
            res.append({"orientacion": ori, "u_ventana": uv, "u_muro": um, "Upvm": round(upvm, 3),
                        "Upvm_max": lim, "cumple": lim is not None and upvm <= lim + 1e-9,
                        "fuente": "DS 15 Tabla 5"})
        if res[-1]["cumple"] is False and (res[-1].get("pct_max") is None and res[-1].get("Upvm_max") is None):
            avisos.append(f"{ori}: U de ventana {uv} fuera del rango de la tabla (o 'na').")
    if zona != "A":
        avisos.append("Recordar: ventanas en techumbre (≤60°) en zonas B–I deben tener U ≤ 3,6 W/m²K.")
    if opcion == "upvm":
        avisos.append("Upvm: el muro debe cumplir además la Tabla 1 por sí solo; paramentos sin medianeros.")
    return {"zona": zona, "opcion": opcion, "resultado": res,
            "cumple_todo": all(r["cumple"] for r in res), "avisos": avisos}


# ---------------------------------------------------------------------------------------------------------------
# A.5 por unidad habitacional
# ---------------------------------------------------------------------------------------------------------------
CITA_EXENTO_A5 = ("MRT V1.04 (`mrt-v1-04`), Tabla 51, p. 120: en espacios de uso fuera del alcance de la RT dentro de "
                  "la envolvente de una edificación residencial, A.5 no aplica (ver recorrido-e-informe.md §2).")
TIPOS_RECINTO = {"vivienda", "comun", "bodega", "servicio", "estacionamiento", "no_habitable"}
ORI_PDA = {"norte": "Norte", "sur": "Sur", "o-p": "O-P", "oriente-poniente": "O-P", "pond": "POND",
           "ponderado": "POND", "ogt": "POND"}


def exento_a5(recinto: dict) -> bool:
    """Un recinto dentro de la envolvente cuyo tipo no es vivienda queda fuera de A.5 (CITA_EXENTO_A5)."""
    tipo = recinto.get("tipo", "vivienda")
    if tipo not in TIPOS_RECINTO:
        raise ValueError(f"tipo de recinto inválido: {tipo}")
    return bool(recinto.get("dentro_envolvente")) and tipo != "vivienda"


def _csv(nombre: str) -> list[dict]:
    with (DATA / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _cond_pda(cond: str) -> tuple[str, float] | None:
    """(fila, U) desde los formatos de condición de pda.csv y pda_minvu_actos.csv."""
    m = re.search(r"(?:orientacion[= ]\s*)?(Norte|Sur|O\s*-\s*P|Oriente\s*-\s*Poniente|POND|Ponderado|OGT)\s*;\s*"
                  r"U[ _]ventana\s*(?:<=|≤)\s*([\d.,]+)", cond, re.I)
    if not m:
        return None
    ori = ORI_PDA[re.sub(r"\s+", "", m.group(1)).lower()]
    return ori, float(m.group(2).replace(",", "."))


def tabla_pda(plan_id: str) -> dict | None:
    """Tabla de % máximo de ventanas del plan: decreto antes que actos; dentro de cada uno, la última etapa
    (último grupo en el orden del archivo). Lee los CSV con `csv`: no carga pda.py."""
    for archivo in ("pda.csv", "pda_minvu_actos.csv"):
        grupos: dict[tuple, list[dict]] = {}
        for r in _csv(archivo):
            if r["plan_id"] == plan_id and r["parametro"] == "pct_max_ventana" \
                    and r["aplica_a"] in ("vivienda_nueva", "ambos"):
                grupos.setdefault((r["decreto"], r["articulo"], r["tabla"], r["etapa"]), []).append(r)
        if grupos:
            (dec, art, tab, _), rows = list(grupos.items())[-1]
            filas: dict[str, dict[float, float]] = {}
            for r in rows:
                c = _cond_pda(r["condicion"])
                if c and r["valor"] != "":
                    filas.setdefault(c[0], {})[c[1]] = float(r["valor"].replace(",", "."))
            return {"filas": filas, "cita": f"{plan_id}: {dec}, {art}, {tab}".rstrip(", ")}
    return None


def _plan_menciona_upvm(plan_id: str) -> bool:
    return any(r["plan_id"] == plan_id and "upvm" in " ".join((r["parametro"], r["condicion"], r["nota"])).lower()
               for a in ("pda.csv", "pda_minvu_actos.csv") for r in _csv(a))


def _orientacion(o: dict) -> dict:
    """U = el mayor de las ventanas de la orientación (1.A.5); superficie = suma."""
    if "ventanas" in o:
        vs = o["ventanas"]
        sv = sum(float(v["sup_m2"]) for v in vs)
        uv = max((float(v["u"]) for v in vs), default=0.0)
    else:
        sv, uv = float(o.get("sup_ventanas_m2", 0)), float(o.get("u_ventana", 0))
    ori = o["orientacion"]
    if ori not in FILA or ori == "OGT":
        raise ValueError(f"orientación inválida: {ori}")
    return {"orientacion": ori, "sp": float(o["sup_paramentos_m2"]), "sv": sv, "uv": uv,
            "sp_upvm": o.get("sup_paramentos_upvm_m2")}


def _fila_pct(ori: str, sp: float, sv: float, uv: float, lim: float | None, fuente: str) -> dict:
    smv = None if lim is None else round(sp * lim / 100, 2)
    return {"orientacion": ori, "u_ventana": uv, "pct_proyecto": round(100 * sv / sp, 2) if sp else None,
            "pct_max": lim, "SMV_m2": smv, "sup_ventanas_m2": round(sv, 2),
            "cumple": smv is not None and sv <= smv + 1e-9, "fuente": fuente, "alternativa_upvm": None}


def _pct_ds15(zona: str, ors: list[dict], expo: float) -> tuple[str, list[dict]]:
    if expo < 60:
        sp, sv, uv = sum(o["sp"] for o in ors), sum(o["sv"] for o in ors), max(o["uv"] for o in ors)
        return "ogt", [_fila_pct("OGT", sp, sv, uv, pct_max(zona, "OGT", uv), "DS 15 Tabla 3 (OGT)")]
    return "tabla3", [_fila_pct(o["orientacion"], o["sp"], o["sv"], o["uv"], pct_max(zona, o["orientacion"], o["uv"]),
                                "DS 15 Tabla 3") for o in ors]


def _u_muro_max(zona: str) -> float | None:
    v = next(r["muro_u"] for r in _csv("ds15_t01_u_rt_residencial.csv") if r["zona"] == zona)
    return float(v) if v else None


def verificar_uh(uh: dict, zona: str, plan_id: str | None = None) -> dict:
    """Árbol A.5 de una unidad habitacional: régimen del plan (si fija % de ventanas) o DS 15 (OGT / Tabla 3 y, si
    falla, Upvm para toda la UH en zonas B–I), más las ventanas en techumbre. No usa ni modifica verificar()."""
    zona = zona.upper()
    if len(zona) != 1 or zona not in "ABCDEFGHI":
        raise ValueError(f"zona inválida: {zona}")
    expo = float(uh.get("exposicion_muros_pct", 100))
    ors = [_orientacion(o) for o in uh.get("orientaciones", [])]
    avisos: list[str] = []
    faltantes: list[str] = []
    fuentes = ["`ds15-2024` num. 1.A.5"]
    informativo = None
    tabla = tabla_pda(plan_id) if plan_id else None
    if plan_id and tabla is None:
        avisos.append(f"El plan {plan_id} no fija % de ventanas: rige el DS 15 (1.A.5).")
    if tabla:
        regimen = "pda"
        fuentes.insert(0, tabla["cita"])
        if expo < 60:
            via = "pond"
            sp, sv, uv = sum(o["sp"] for o in ors), sum(o["sv"] for o in ors), max(o["uv"] for o in ors)
            fila = tabla["filas"].get("POND", {})
            col = columna_u(uv, list(fila))
            res = [_fila_pct("POND", sp, sv, uv, None if col is None else fila[col], tabla["cita"])]
        else:
            via = "pda"
            res = []
            for o in ors:
                fila = tabla["filas"].get(FILA[o["orientacion"]], {})
                col = columna_u(o["uv"], list(fila))
                res.append(_fila_pct(o["orientacion"], o["sp"], o["sv"], o["uv"],
                                     None if col is None else fila[col], tabla["cita"]))
        _, info = _pct_ds15(zona, ors, expo)
        informativo = {"fuente": "DS 15 Tabla 3 (informativo; prevalece el plan, Art. 4.1.10 inc. 2°)",
                       "orientaciones": info}
        if _plan_menciona_upvm(plan_id):
            avisos.append("El plan menciona Upvm: en régimen PDA no se calcula aquí; revisar el decreto o acto.")
        cumple = all(r["cumple"] for r in res)
    else:
        regimen = "ds15"
        via, res = _pct_ds15(zona, ors, expo)
        cumple = all(r["cumple"] for r in res)
        if not cumple and zona != "A":
            u_muro = uh.get("u_muro")
            sin = [o["orientacion"] for o in ors if o["sp_upvm"] is None]
            if u_muro is None or sin:
                faltantes.append("u_muro / superficie sin medianeros (sup_paramentos_upvm_m2"
                                 + (f" en {', '.join(sin)}" if sin else "") + ") para evaluar Upvm (Tabla 5)")
                cumple = None
            else:
                um = float(u_muro)
                ok_upvm = True
                por_ori = {r["orientacion"]: r for r in res}
                for o in ors:
                    sp = float(o["sp_upvm"])
                    sm = sp - o["sv"]
                    if sm < 0:
                        raise ValueError(f"{o['orientacion']}: ventanas mayores que los paramentos sin medianeros")
                    upvm = (um * sm + o["uv"] * o["sv"]) / sp if sp else 0.0
                    lim = upvm_max(zona, o["orientacion"], o["uv"])
                    alt = {"Upvm": round(upvm, 3), "Upvm_max": lim, "cumple": lim is not None and upvm <= lim + 1e-9,
                           "fuente": "DS 15 Tabla 5"}
                    ok_upvm = ok_upvm and alt["cumple"]
                    if o["orientacion"] in por_ori:
                        por_ori[o["orientacion"]]["alternativa_upvm"] = alt
                    else:  # vía OGT: el Upvm se evalúa por orientación real
                        res.append({"orientacion": o["orientacion"], "u_ventana": o["uv"], "pct_proyecto": None,
                                    "pct_max": None, "SMV_m2": None, "cumple": None, "fuente": None,
                                    "alternativa_upvm": alt})
                umax = _u_muro_max(zona)
                if umax is not None and um > umax + 1e-9:
                    ok_upvm = False
                    avisos.append(f"Upvm: el muro (U {um:g}) no cumple por sí solo la Tabla 1 (U ≤ {umax:g}).")
                fuentes.append("`ds15-2024` num. 1.A.5, Tabla 5 (Upvm)")
                if ok_upvm:
                    via, cumple = "upvm", True
    # ventanas en techumbre
    vt = {r["zona"]: r for r in _csv("ventanas_techumbre_ds15.csv")}[zona]
    umax_t = float(vt["u_max_w_m2k"]) if vt["u_max_w_m2k"] else None
    techumbre = []
    for v in uh.get("ventanas_techumbre", []):
        uv = float(v["u"])
        techumbre.append({"id": v.get("id"), "u": uv, "u_max": umax_t,
                          "cumple": None if umax_t is None else uv <= umax_t + 1e-9, "fuente": vt["fuente"]})
    if techumbre:
        fuentes.append(vt["fuente"])
        if any(t["cumple"] is False for t in techumbre):
            cumple = False
    return {"uh": uh.get("id"), "regimen": regimen, "via": via, "orientaciones": res, "techumbre": techumbre,
            "informativo_ds15": informativo, "cumple": cumple, "faltantes": faltantes, "avisos": avisos,
            "fuentes": fuentes}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--uh":
        e = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        print(json.dumps(verificar_uh(e["uh"], e["zona"], e.get("plan_id")), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(verificar(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))),
                         ensure_ascii=False, indent=2))
