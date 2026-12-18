"""Transmitancia U de un complejo multicapa y comparación con la exigencia del Art. 4.1.10 (DS 15/2024).

Método propio (no reproduce la NCh 853): resistencias en serie con las resistencias superficiales del Anexo 2 de la
Res. Ex. 1802 y, para capas heterogéneas, promedio de los límites superior e inferior con control del error relativo
≤ 20 % (Res. Ex. 1802, num. 3). Las conductividades λ y las resistencias de cámaras de aire las ENTREGA EL USUARIO
(ficha técnica, NCh 853 en el visor oficial o un ensayo). Herramienta de apoyo, no reemplaza la Memoria de Cálculo.

Uso:
  python u_check.py complejo.json
  python u_check.py --sobrecimiento sobrecimiento.json   # A.6: ver sobrecimiento()
  {"elemento": "muro" | "techumbre" | "piso_ventilado" | "puerta", "zona": "F", "uso": "residencial" | "educacion" | "salud" | "hotel",
   "secciones": [                                  # una sección = solución homogénea; varias = heterogénea
      {"fraccion": 0.85, "capas": [{"nombre": "yeso", "e_m": 0.015, "lambda": 0.26},
                                   {"nombre": "lana", "e_m": 0.08, "lambda": 0.04},
                                   {"nombre": "cámara", "R": 0.17}]},
      {"fraccion": 0.15, "capas": [...misma cantidad de capas, en el mismo orden...]}]}
Una capa con "e_m": 0 vale R = 0 (no exige λ); sirve para alinear secciones. Con "zona" y una capa marcada
"aislante": true se agrega la vía R100 (Tabla 2 o 11): R100 del aislante = suma de R de las capas aislantes × 100.

Condiciones de la NCh 853:2021 (fuente `nch853`, leída el 2026-12-18) que el cálculo aplica:
- 5.7.2.1: el método simplificado no vale si el límite superior supera 1,5 veces el inferior (equivale al error de
  20 % de la Res. Ex. 1802) ni si un **metal puentea una capa aislante** (p. ej. perfiles de acero galvanizado entre la
  lana). Marque esas capas con "metal": true (también se detecta λ >= 10 W/mK, criterio propio); el resultado queda
  "calculo_valido": false y hay que acreditar por el método detallado, ensayo, LOSCAT o R100.
- 5.7.2.1 y Anexo F.3: las fijaciones metálicas que atraviesan el aislante exigen una corrección que este cálculo no
  hace: declare "fijaciones_metalicas": true y se avisa.
- 5.9.4: un revestimiento exterior sobre cámara muy ventilada no se cuenta. Marque esas capas (las más exteriores, al
  final de la lista) con "exterior_ventilado": true: se descartan y la resistencia superficial exterior pasa a ser la
  del aire en reposo (igual a Rsi).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
LAMBDA_METAL = 10.0  # W/mK: sobre este valor una capa se trata como metal (criterio propio; acero ~50, aluminio ~160+)
ELEMENTO_RS = {"techumbre": "techo", "muro": "muro", "piso_ventilado": "piso_ventilado", "puerta": "muro"}
COLUMNA = {"puerta": "puerta_opaca"}  # columna de las Tablas 1 y 10
AVISO_PUERTA_RS = ("Puerta: el Anexo 2 de la Res. Ex. 1802 no trae fila de puertas; se usan Rsi/Rse de muro "
                   "(flujo horizontal) como criterio declarado.")
AVISO_PUERTA_VIAS = ("Puertas opacas: se acreditan por ensayo (NCh 3076/1-2), Memoria de Cálculo (NCh 3137/1-2) o "
                     "solución del LOSCAT; no tienen vía R100 en la Tabla 2, pero el LOSCAT admite puertas con aislante "
                     "con R100 >= 70 (`loscat-e14`; ver loscat.md y exigencias-A-envolvente.md).")


def _rs() -> dict[str, tuple[float, float]]:
    with (DATA / "res1802_anexo2_rs.csv").open(encoding="utf-8") as f:
        return {r["elemento"]: (float(r["rsi_m2k_w"]), float(r["rse_m2k_w"])) for r in csv.DictReader(f)}


def exigencia(elemento: str, zona: str, uso: str) -> float | None:
    """U máx. según Tabla 1 (residencial y hotel) o Tabla 10 (educación y salud)."""
    tabla = "ds15_t10_u_rt_edu_salud.csv" if uso in ("educacion", "salud") else "ds15_t01_u_rt_residencial.csv"
    with (DATA / tabla).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["zona"] == zona:
                v = r[f"{COLUMNA.get(elemento, elemento)}_u"]
                return float(v) if v else None
    raise ValueError(f"zona inválida: {zona}")


def exigencia_r100(elemento: str, zona: str, uso: str) -> tuple[float | None, str]:
    """R100 mínimo según Tabla 2 (residencial y hotel) o Tabla 11 (educación y salud). Puertas: sin vía R100."""
    edu = uso in ("educacion", "salud")
    fuente = "DS 15 Tabla 11" if edu else "DS 15 Tabla 2"
    if elemento not in ("techumbre", "muro", "piso_ventilado"):
        return None, fuente
    tabla = "ds15_t11_r100_edu_salud.csv" if edu else "ds15_t02_r100_residencial.csv"
    with (DATA / tabla).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["zona"] == zona:
                v = r[f"{elemento}_r100"]
                return (float(v) if v else None), fuente
    raise ValueError(f"zona inválida: {zona}")


def r_capa(c: dict) -> float:
    if "R" in c:
        return float(c["R"])
    e = float(c["e_m"])
    if e < 0:
        raise ValueError(f"e_m debe ser >= 0 en {c}")
    if e == 0:
        return 0.0
    lam = float(c["lambda"])
    if lam <= 0:
        raise ValueError(f"λ debe ser > 0 en {c}")
    return e / lam


def _capa_salida(c: dict) -> dict:
    return {"nombre": c.get("nombre", ""), "e_m": c.get("e_m"), "lambda": c.get("lambda"), "R": round(r_capa(c), 4)}


def _paralelo(fr: list[float], rs: list[float]) -> float:
    """Capa equivalente por conductancia ponderada; una R = 0 en alguna sección da 0 (sin dividir por cero)."""
    if any(r == 0 for r in rs):
        return 0.0
    return 1 / sum(f / r for f, r in zip(fr, rs))


def _es_metal(c: dict) -> bool:
    if c.get("metal"):
        return True
    try:
        return float(c.get("lambda", 0)) >= LAMBDA_METAL
    except (TypeError, ValueError):
        return False


def _es_aislante(c: dict) -> bool:
    return bool(c.get("aislante"))


def _sin_ventilado(secs: list) -> tuple:
    """Descarta las capas exterior_ventilado (las últimas de cada sección; NCh 853:2021 5.9.4)."""
    out, hubo = [], False
    for s in secs:
        capas = list(s["capas"])
        vent = [i for i, c in enumerate(capas) if c.get("exterior_ventilado")]
        if vent:
            if vent != list(range(len(capas) - len(vent), len(capas))):
                raise ValueError("las capas exterior_ventilado deben ser las más exteriores (al final de la lista)")
            capas = capas[:len(capas) - len(vent)]
            hubo = True
        out.append(dict(s, capas=capas))
    return out, hubo


def puenteo_metalico(secs: list) -> list:
    """Capas (índice desde 0, de interior a exterior) donde un metal en una sección reemplaza aislante en otra."""
    n = len(secs[0]["capas"]) if secs else 0
    out = []
    for i in range(n):
        capas = [s["capas"][i] for s in secs]
        if any(_es_metal(c) for c in capas) and any(_es_aislante(c) for c in capas):
            out.append(i)
    return out


def calcular(p: dict) -> dict:
    elemento = p["elemento"]
    rsi, rse = _rs()[ELEMENTO_RS[elemento]]
    secs, ventilado = _sin_ventilado(p["secciones"])
    if ventilado:
        rse = rsi  # NCh 853:2021 5.9.4: resistencia superficial exterior de aire en reposo
    fr = [float(s["fraccion"]) for s in secs]
    if abs(sum(fr) - 1) > 1e-6:
        raise ValueError(f"las fracciones deben sumar 1 (suman {sum(fr)})")
    n = {len(s["capas"]) for s in secs}
    if len(n) != 1:
        raise ValueError("todas las secciones deben tener la misma cantidad de capas, en el mismo orden")
    rt_sec = [rsi + rse + sum(r_capa(c) for c in s["capas"]) for s in secs]
    if len(secs) == 1:
        rt, err, sup, inf = rt_sec[0], 0.0, rt_sec[0], rt_sec[0]
    else:
        sup = 1 / sum(f / r for f, r in zip(fr, rt_sec))  # caminos en paralelo
        capas_eq = []
        for i in range(n.pop()):  # capas en serie, cada una con conductancia ponderada
            capas_eq.append(_paralelo(fr, [r_capa(s["capas"][i]) for s in secs]))
        inf = rsi + rse + sum(capas_eq)
        rt = (sup + inf) / 2
        err = (sup - inf) / (2 * rt)
    u = 1 / rt
    out = {"elemento": elemento, "Rsi": rsi, "Rse": rse, "Rt": round(rt, 3), "U": round(u, 3),
           "limite_superior_Rt": round(sup, 3), "limite_inferior_Rt": round(inf, 3), "error_relativo": round(err, 3),
           "calculo_valido": err <= 0.20 + 1e-9, "avisos": [],
           "capas": [[_capa_salida(c) for c in s["capas"]] for s in secs]}
    if elemento == "puerta":
        out["avisos"] += [AVISO_PUERTA_RS, AVISO_PUERTA_VIAS]
    if ventilado:
        out["exterior_ventilado"] = True
        out["avisos"].append("Revestimiento sobre cámara muy ventilada: no se cuentan esas capas y Rse = Rsi (aire en "
                             "reposo), NCh 853:2021 5.9.4. Si la cámara no es muy ventilada (aberturas < 1 500 mm² por "
                             "metro), no marque exterior_ventilado.")
    metal = puenteo_metalico(secs) if len(secs) > 1 else []
    if metal:
        out["puenteo_metalico_capas"] = [i + 1 for i in metal]
        out["calculo_valido"] = False
        out["avisos"].append("Aislante puenteado por metal (capa {}): el método simplificado de la NCh 853:2021 no es "
                             "aplicable (5.7.2.1). Acreditar con el método detallado (NCh 853 4.3), ensayo (NCh 851), "
                             "solución LOSCAT o R100 del aislante.".format(", ".join(str(i + 1) for i in metal)))
    if p.get("fijaciones_metalicas"):
        out["avisos"].append("Fijaciones metálicas que atraviesan el aislante: falta la corrección de la NCh 853:2021 "
                             "Anexo F.3; el U calculado queda por debajo del real.")
    if not out["calculo_valido"] and not metal:
        out["avisos"].append("Error relativo > 20 %: usar el método detallado de la NCh 853 o acreditar por R100 "
                             "(Res. Ex. 1802 num. 3).")
    if "zona" in p:
        uso = p.get("uso", "residencial")
        umax = exigencia(elemento, p["zona"].upper(), uso)
        out.update({"zona": p["zona"].upper(), "uso": uso, "U_max": umax,
                    "fuente_exigencia": "DS 15 Tabla 10" if uso in ("educacion", "salud") else "DS 15 Tabla 1",
                    "cumple": None if umax is None else u <= umax + 1e-9})
        if umax is None:
            out["avisos"].append(f"Zona {out['zona']}: el DS 15 no fija U máximo para {elemento} (sin exigencia).")
        aislantes = [sum(r_capa(c) for c in s["capas"] if c.get("aislante")) for s in secs
                     if any(c.get("aislante") for c in s["capas"])]
        if aislantes:
            r100_min, fuente_r100 = exigencia_r100(elemento, out["zona"], uso)
            r100 = round(min(aislantes) * 100, 1)  # la sección con menos aislante manda (criterio declarado)
            out.update({"R100_exigido": r100_min, "fuente_r100": fuente_r100, "R100_aislante": r100,
                        "cumple_r100": None if r100_min is None else r100 >= r100_min - 1e-9})
        if uso in ("residencial", "hotel"):
            out["avisos"].append("Si la vivienda está en zona PDA, mandan las tablas del plan (pda-ppa.md).")
    return out


AVISO_SOBRE_COLOCACION = ("Colocación: el aislante va por el exterior del sobrecimiento (o del elemento que cumpla su "
                          "función), desde el nivel de piso terminado hasta el hombro de la fundación o hasta 30 cm "
                          "bajo el nivel de terreno; el radier o la losa sobre el terreno no exige aislante bajo ellos.")
AVISO_SOBRE_VIAS = "Vías: aislante rotulado según NCh 2251 con R100 >= el mínimo, o solución inscrita en el LOSCAT."
AVISO_SIN_SOBRE = ("Si hay piso sobre el terreno sin sobrecimiento, el elemento que separa el piso terminado y los "
                   "muros del terreno debe cumplir el mismo R100: en ese caso declare existe: true con ese elemento.")


def _plan_r100_sobrecimiento(plan_id: str) -> dict | None:
    """R100 de sobrecimiento del plan (decreto; si no hay, actos MINVU; última etapa). Carga pda.py aquí, no al importar."""
    spec = importlib.util.spec_from_file_location("_rt_pda", Path(__file__).resolve().parent / "pda.py")
    pda = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pda)
    ex = pda.exigencias(plan_id)
    fila = pda._ultimo_valor(ex["decreto"], "R100", r"^sobrecimientos?$") \
        or pda._ultimo_valor(ex["actos_minvu"], "R100", r"^sobrecimientos?$")
    if fila is None:
        return None
    return {"r100": float(str(fila["valor"]).replace(",", ".")),
            "fuente": f"{plan_id}: {fila['decreto']}, {fila['articulo']}, {fila['tabla']}".rstrip(", ")}


def sobrecimiento(p: dict) -> dict:
    """A.6: R100 del aislante de sobrecimiento frente a la Tabla 6 (residencial, hotel) o 13 (educación, salud).

    Entrada: {zona, uso, existe, motivo, aislante: {nombre, e_m, lambda, fuente} | {r100, acreditacion}, plan_id}.
    Con plan_id y uso residencial, el R100 del plan prevalece (inc. 2°) y el DS 15 queda como nota.
    """
    zona = str(p["zona"]).upper()
    uso = p.get("uso", "residencial")
    edu = uso in ("educacion", "salud")
    num, tabla = ("2.A.6", "Tabla 13") if edu else ("1.A.6", "Tabla 6")
    archivo = "ds15_t13_r100_sobrecimiento_edu_salud.csv" if edu else "ds15_t06_r100_sobrecimiento_residencial.csv"
    cita = f"DS 15, Art. 4.1.10 num. {num} ({tabla}): sobrecimientos de pisos sobre el terreno"
    out = {"aplica": True, "estado": None, "r100_proyecto": None, "r100_min": None,
           "fuente_exigencia": f"DS 15 {tabla}", "cita": cita, "avisos": []}
    if p.get("existe", True) is False:
        motivo = p.get("motivo") or "sin sobrecimiento"
        out.update({"aplica": False, "estado": "no aplica", "fuente_exigencia": None,
                    "cita": f"{cita}; Art. 4.1.10, definición de complejo de piso ventilado (piso que no está en contacto "
                            f"directo con el terreno: se verifica como A.3). Motivo: {motivo}"})
        out["avisos"].append(AVISO_SIN_SOBRE)
        return out
    with (DATA / archivo).open(encoding="utf-8") as f:
        fila = next((r for r in csv.DictReader(f) if r["zona"] == zona), None)
    if fila is None:
        raise ValueError(f"zona inválida: {zona}")
    ds15 = float(fila["sobrecimiento_r100"]) if fila["sobrecimiento_r100"] else None
    r100_min = ds15
    if p.get("plan_id") and uso == "residencial":
        plan = _plan_r100_sobrecimiento(p["plan_id"])
        if plan:
            r100_min = plan["r100"]
            out["fuente_exigencia"] = plan["fuente"]
            out["avisos"].append(f"Prevalece el plan (Art. 4.1.10 inc. 2°); DS 15 {tabla}, zona {zona}: "
                                 + (f"R100 {ds15:g}." if ds15 is not None else "sin exigencia."))
        else:
            out["avisos"].append(f"El plan {p['plan_id']} no fija R100 de sobrecimiento: rige el DS 15 {tabla}.")
    out["r100_min"] = r100_min
    ais = p.get("aislante") or {}
    if "r100" in ais or "r100" in p:
        out["r100_proyecto"] = round(float(ais.get("r100", p.get("r100"))), 1)
    elif "e_m" in ais and "lambda" in ais:
        out["r100_proyecto"] = round(r_capa(ais) * 100, 1)
    out["avisos"] += [AVISO_SOBRE_COLOCACION, AVISO_SOBRE_VIAS]
    if r100_min is None:
        out["estado"] = "sin exigencia"
    elif out["r100_proyecto"] is None:
        out["estado"] = "falta dato"
        out["avisos"].append("Falta el aislante: e_m y lambda, o el r100 declarado.")
    else:
        out["estado"] = "cumple" if out["r100_proyecto"] >= r100_min - 1e-9 else "no cumple"
    return out


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--sobrecimiento":
        print(json.dumps(sobrecimiento(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(calcular(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))
