"""Aislante mínimo y alternativas recalculadas cuando un elemento no cumple (Art. 4.1.10, DS 15; o el PDA/PPA).

Método propio: recalcula con u_check.py (U por resistencias en serie) y ventanas.py (Tablas 3 y 5). Las λ las entrega
el usuario o salen de la Tabla G.1 de la NCh 853 (capa con "material"). El espesor recomendado es el múltiplo de 0,01 m igual o superior al mayor de los mínimos: es un criterio
declarado de esta herramienta, no una exigencia normativa. Herramienta de apoyo: no reemplaza la Memoria de Cálculo,
el Informe de Ensayo ni la ficha LOSCAT, ni la firma del profesional competente y del arquitecto.

Uso:
  python soluciones.py entrada.json
  {"accion": "aislante_minimo", "zona": "G", "uso": "residencial", "plan_id": null, "elemento": {...u_check...}}
  {"accion": "alternativas_opaco" | "alternativas_puerta", "zona": "G", "elemento": {...u_check...}}
  {"accion": "alternativas_ventanas", "zona": "G", "orientacion": {"orientacion": "Sur", "sup_paramentos_m2": 39.28,
   "sup_ventanas_m2": 13.75, "u_ventana": 2.8, "sup_paramentos_upvm_m2": 35.0}, "u_muro": 0.4, "plan_id": null}
  {"accion": "alternativas_sobrecimiento", "zona": "G", "aislante": {"e_m": 0.03, "lambda": 0.038}}
"""
from __future__ import annotations

import copy
import importlib.util
import json
import math
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def _hermano(nombre: str):
    """Carga un script hermano por ruta, con nombre privado y sin tocar sys.path."""
    spec = importlib.util.spec_from_file_location(f"_rt_sol_{nombre}", AQUI / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


uc = _hermano("u_check")
vt = _hermano("ventanas")

CRITERIO_REDONDEO = ("Criterio declarado (no normativo): espesor recomendado = múltiplo de 0,01 m igual o superior al "
                     "mayor de los mínimos por U y por R100.")
CITA_VIAS = "references/vias-acreditacion.md §2 (matriz exigencia × vía)"
PASO = 0.0001  # resolución de la bisección (m)
LAMBDA_AISLANTE_MAX = 0.06  # criterio declarado: una capa con λ <= 0,06 W/mK se trata como aislante
LAMBDAS_ILUSTRATIVAS = (0.035, 0.040, 0.045)
SUPUESTO_LAMBDAS = "supuesto: λ ilustrativas, reemplazar por la ficha del aislante"
FALTA_LAMBDA_NUEVA = "λ del aislante a agregar"
ELEMENTO_PDA = {"techumbre": "techumbre", "muro": "muro", "piso_ventilado": "piso ventilado", "puerta": "puerta opaca"}


def _c(x: float, dec: int | None = None) -> str:
    """Número con coma decimal para los textos (dec fijo, o hasta 3 decimales sin ceros finales)."""
    if dec is not None:
        return f"{x:.{dec}f}".replace(".", ",")
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def _techo(x: float, paso: float) -> float:
    """Redondeo hacia arriba a la grilla `paso` (tolerancia de coma flotante)."""
    return round(math.ceil(x / paso - 1e-9) * paso, 6)


def _plan_valor(plan_id: str, elemento: str, parametro: str) -> dict | None:
    """Valor del plan (decreto; si no hay, actos; última etapa). Carga pda.py solo aquí: pda.py toca sys.path."""
    pda = _hermano("pda")
    nombre = ELEMENTO_PDA.get(elemento)
    patron = next((c[2] for c in pda.COMPARABLES if c[0] == nombre and c[1] == parametro), None)
    if patron is None:
        return None
    ex = pda.exigencias(plan_id)
    fila = pda._ultimo_valor(ex["decreto"], parametro, patron) or pda._ultimo_valor(ex["actos_minvu"], parametro, patron)
    if fila is None:
        return None
    return {"valor": pda._numero(fila["valor"]),
            "fuente": f"{plan_id}: {fila['decreto']}, {fila['articulo']}, {fila['tabla']}".rstrip(", ")}


def exigencia_u(elemento: str, zona: str, uso: str = "residencial", plan_id: str | None = None) -> tuple:
    if plan_id and uso == "residencial":
        v = _plan_valor(plan_id, elemento, "U")
        if v and v["valor"] is not None:
            return v["valor"], v["fuente"]
    tabla = "DS 15 Tabla 10" if uso in ("educacion", "salud") else "DS 15 Tabla 1"
    return uc.exigencia(elemento, zona, uso), tabla


def exigencia_r100(elemento: str, zona: str, uso: str = "residencial", plan_id: str | None = None) -> tuple:
    if plan_id and uso == "residencial":
        v = _plan_valor(plan_id, elemento, "R100")
        if v and v["valor"] is not None:
            return v["valor"], v["fuente"]
    return uc.exigencia_r100(elemento, zona, uso)


def _idx_aislante(el: dict) -> int:
    """Capa aislante: la marcada "aislante": true; si no hay, la de mayor R en la primera sección."""
    for s in el["secciones"]:
        for i, c in enumerate(s["capas"]):
            if c.get("aislante"):
                return i
    capas = el["secciones"][0]["capas"]
    return max(range(len(capas)), key=lambda i: uc.r_capa(capas[i]))


def _idx_aislante_opaco(el: dict) -> int | None:
    """Capa a engrosar en un opaco: la marcada aislante; si no, la de mayor R con λ <= 0,06; si no hay, None (agregar)."""
    for s in el["secciones"]:
        for i, c in enumerate(s["capas"]):
            if c.get("aislante"):
                return i
    capas = el["secciones"][0]["capas"]
    cand = [i for i, c in enumerate(capas) if c.get("lambda") is not None and float(c["lambda"]) <= LAMBDA_AISLANTE_MAX]
    return max(cand, key=lambda i: uc.r_capa(capas[i])) if cand else None


def _con_capa_nueva(el: dict, lam: float) -> tuple[dict, int]:
    base = copy.deepcopy(el)
    for s in base["secciones"]:
        s["capas"].append({"nombre": "aislante nuevo", "e_m": 0.0, "lambda": float(lam)})
    return base, len(base["secciones"][0]["capas"]) - 1


def _con_espesor(el: dict, idx: int, e: float) -> dict:
    out = copy.deepcopy(el)
    for s in out["secciones"]:
        c = s["capas"][idx]
        if "R" not in c:
            c["e_m"] = e
    return out


def _u(el: dict) -> float:
    return uc.calcular({k: v for k, v in el.items() if k not in ("zona", "uso")})["U"]


def _rt_exacto(el: dict) -> float:
    """Rt sin redondeo, con el mismo método de u_check.calcular (promedio de límites si hay varias secciones)."""
    rsi, rse = uc._rs()[uc.ELEMENTO_RS[el["elemento"]]]
    secs = el["secciones"]
    fr = [float(s["fraccion"]) for s in secs]
    rt_sec = [rsi + rse + sum(uc.r_capa(c) for c in s["capas"]) for s in secs]
    if len(secs) == 1:
        return rt_sec[0]
    sup = 1 / sum(f / r for f, r in zip(fr, rt_sec))
    inf = rsi + rse + sum(uc._paralelo(fr, [uc.r_capa(s["capas"][i]) for s in secs]) for i in range(len(secs[0]["capas"])))
    return (sup + inf) / 2


def _u_exacto(el: dict) -> float:
    return 1 / _rt_exacto(el)


def _espesor_para_u(el: dict, idx: int, umax: float) -> float | None:
    """Menor espesor (grilla 0,0001 m) de la capa idx, en todas las secciones, con U <= umax. None si 2 m no alcanzan."""
    def u_de(e: float) -> float:
        return _u_exacto(_con_espesor(el, idx, e))
    if u_de(0.0) <= umax + 1e-12:
        return 0.0
    lo, hi = 0.0, 2.0
    if u_de(hi) > umax:
        return None
    while hi - lo > PASO / 10:
        mid = (lo + hi) / 2
        if u_de(mid) <= umax + 1e-12:
            hi = mid
        else:
            lo = mid
    return round(_techo(hi, PASO), 4)


def aislante_minimo(elemento: dict, zona: str, uso: str = "residencial", plan_id: str | None = None) -> dict:
    """Espesor mínimo del aislante por U (bisección) y por R100 (R100/100 × λ), y el recomendado."""
    zona = zona.upper()
    tipo = elemento["elemento"]
    idx = _idx_aislante_opaco(elemento)
    umax, fuente = exigencia_u(tipo, zona, uso, plan_id)
    r100_min, fuente_r100 = exigencia_r100(tipo, zona, uso, plan_id)
    if idx is None:
        return _aislante_nuevo(elemento, zona, umax, fuente, r100_min, fuente_r100)
    capa = elemento["secciones"][0]["capas"][idx]
    lam = capa.get("lambda")
    faltantes = []
    if lam is None:
        faltantes.append(f"lambda de la capa aislante «{capa.get('nombre', idx)}» (sin λ no se puede variar su espesor)")
    e_u = None if (umax is None or lam is None) else _espesor_para_u(elemento, idx, umax)
    e_r = None if (r100_min is None or lam is None) else round(_techo(r100_min / 100 * float(lam), PASO), 4)
    mins = [e for e in (e_u, e_r) if e is not None]
    out = {"modo": "engrosar", "capa": capa.get("nombre", f"capa {idx + 1}"), "U_max": umax, "fuente": fuente,
           "espesor_min_u_m": e_u, "R100_min": r100_min, "fuente_r100": fuente_r100 if r100_min is not None else None,
           "espesor_min_r100_m": e_r,
           "espesor_recomendado_m": round(_techo(max(mins), 0.01), 2) if mins else None,
           "criterio_redondeo": CRITERIO_REDONDEO, "faltantes": faltantes}
    if umax is None:
        out["faltantes"].append(f"zona {zona}: sin U máximo para {tipo} (sin exigencia)")
    return out


def _espesores_nuevos(elemento: dict, umax, r100_min, lam: float) -> dict:
    """Espesores de una capa aislante nueva (continua, en todas las secciones) para una λ dada."""
    base, n = _con_capa_nueva(elemento, lam)
    e_u = None if umax is None else _espesor_para_u(base, n, umax)
    e_r = None if r100_min is None else round(_techo(r100_min / 100 * lam, PASO), 4)
    mins = [e for e in (e_u, e_r) if e is not None]
    return {"lambda": lam, "espesor_min_u_m": e_u, "espesor_min_r100_m": e_r,
            "espesor_recomendado_m": round(_techo(max(mins), 0.01), 2) if mins else None}


def _aislante_nuevo(elemento: dict, zona: str, umax, fuente, r100_min, fuente_r100) -> dict:
    """Sin capa aislante en el elemento: R que falta y espesor de una capa nueva (no se engrosa ninguna capa existente)."""
    rt = _rt_exacto(elemento)
    lam = elemento.get("lambda_aislante")
    out = {"modo": "agregar", "capa": "aislante nuevo (a agregar)", "U_max": umax, "fuente": fuente,
           "R_falta_u_m2k_w": None if umax is None else round(max(0.0, 1 / umax - rt), 4),
           "R100_min": r100_min, "fuente_r100": fuente_r100 if r100_min is not None else None,
           "R_r100_m2k_w": None if r100_min is None else round(r100_min / 100, 4),
           "lambda_aislante": lam, "espesor_min_u_m": None, "espesor_min_r100_m": None, "espesor_recomendado_m": None,
           "tabla_parametrica": None, "criterio_redondeo": CRITERIO_REDONDEO, "faltantes": []}
    if umax is None:
        out["faltantes"].append(f"zona {zona}: sin U máximo para {elemento['elemento']} (sin exigencia)")
    if lam is not None:
        out.update({k: v for k, v in _espesores_nuevos(elemento, umax, r100_min, float(lam)).items() if k != "lambda"})
    else:
        out["tabla_parametrica"] = [_espesores_nuevos(elemento, umax, r100_min, x) for x in LAMBDAS_ILUSTRATIVAS]
        out["supuesto_tabla"] = SUPUESTO_LAMBDAS
        out["faltantes"].append(FALTA_LAMBDA_NUEVA)
    return out


def _texto_tabla(tabla: list[dict], clave: str) -> str:
    """Espesor mínimo por λ, redondeado hacia arriba a 0,01 m (nunca queda bajo el mínimo)."""
    return "; ".join(f"λ {_c(f['lambda'])} → {_c(_techo(f[clave], 0.01), 2) if f[clave] is not None else '—'} m"
                     for f in tabla) + " (mínimos redondeados hacia arriba a 0,01 m)"


def _alt(descripcion: str, recalculo: dict | None, cumple, ejecuta: str, via: str, cita: str, **extra) -> dict:
    d = {"descripcion": descripcion, "recalculo": recalculo, "cumple": cumple, "ejecuta": ejecuta, "via": via, "cita": cita}
    d.update(extra)
    return d


EJECUTA_OPACO = "Arquitecto (especificación en EETT y planos) y profesional competente o especialista (memoria)"


def alternativas_opaco(elemento: dict, zona: str, uso: str = "residencial", plan_id: str | None = None) -> list[dict]:
    """2–3 alternativas recalculadas para techumbre, muro o piso ventilado que no cumple U (o [] si ya cumple)."""
    zona = zona.upper()
    tipo = elemento["elemento"]
    am = aislante_minimo(elemento, zona, uso, plan_id)
    umax = am["U_max"]
    if umax is None or _u_exacto(elemento) <= umax + 1e-9:
        return []
    if am["modo"] == "agregar":
        return _alternativas_agregar(elemento, am)
    idx = _idx_aislante_opaco(elemento)
    capa = elemento["secciones"][0]["capas"][idx]
    lam = capa.get("lambda")
    out = []
    e = am["espesor_recomendado_m"]
    if e is None:
        out.append(_alt("Aumentar el espesor del aislante", None, None, EJECUTA_OPACO, "Memoria de Cálculo",
                        CITA_VIAS, faltante="; ".join(am["faltantes"]) or "espesor calculable"))
    else:
        u_new = _u(_con_espesor(elemento, idx, e))
        out.append(_alt(f"Aumentar «{am['capa']}» a {_c(e, 2)} m en todas las secciones (criterio declarado: múltiplo de 0,01 m)",
                        {"espesor_m": e, "U": u_new, "U_max": umax, "fuente": am["fuente"]}, u_new <= umax + 1e-9,
                        EJECUTA_OPACO, "Memoria de Cálculo (NCh 853 y NCh 3117, condiciones Res. Ex. 1802) o solución LOSCAT",
                        f"{CITA_VIAS}; {am['fuente']}"))
    if am["R100_min"] is not None:
        if lam is None:
            out.append(_alt("Aislante rotulado NCh 2251 con R100 ≥ el mínimo", None, None, EJECUTA_OPACO,
                            "Aislante rotulado NCh 2251 (R100)", CITA_VIAS, faltante="lambda del aislante"))
        else:
            e2 = round(_techo(am["espesor_min_r100_m"], 0.01), 2)
            r100 = round(e2 / float(lam) * 100, 1)
            out.append(_alt(f"Aislante rotulado NCh 2251 de {_c(e2, 2)} m (R100 {_c(r100)} ≥ {_c(am['R100_min'])})",
                            {"espesor_m": e2, "R100": r100, "R100_min": am["R100_min"], "fuente": am["fuente_r100"]},
                            r100 >= am["R100_min"] - 1e-9, EJECUTA_OPACO, "Aislante rotulado NCh 2251 (R100)",
                            f"{CITA_VIAS}; {am['fuente_r100']}"))
    # capa continua adicional (corta los puentes térmicos de las secciones)
    if lam is None:
        out.append(_alt("Capa continua adicional de aislante", None, None, EJECUTA_OPACO, "Memoria de Cálculo",
                        CITA_VIAS, faltante="lambda de la capa adicional"))
    else:
        base = copy.deepcopy(elemento)
        for s in base["secciones"]:
            s["capas"].append({"nombre": "aislante continuo adicional", "e_m": 0.0, "lambda": float(lam)})
        n = len(base["secciones"][0]["capas"]) - 1
        e3 = _espesor_para_u(base, n, umax)
        if e3 is None:
            out.append(_alt("Capa continua adicional de aislante", None, False, EJECUTA_OPACO, "Memoria de Cálculo",
                            CITA_VIAS, faltante="ningún espesor ≤ 2 m alcanza el U máximo"))
        else:
            e3 = round(_techo(e3, 0.01), 2)
            u3 = _u(_con_espesor(base, n, e3))
            out.append(_alt(f"Agregar una capa continua de {_c(e3, 2)} m (λ {_c(float(lam), 4)}) en todas las secciones",
                            {"espesor_m": e3, "U": u3, "U_max": umax, "fuente": am["fuente"]}, u3 <= umax + 1e-9,
                            EJECUTA_OPACO, "Memoria de Cálculo (NCh 853 y NCh 3117)", f"{CITA_VIAS}; {am['fuente']}"))
    return out[:3]


def _alternativas_agregar(elemento: dict, am: dict) -> list[dict]:
    """Alternativas cuando el elemento no tiene capa aislante: agregar una capa nueva (no engrosar las existentes)."""
    umax, lam, out = am["U_max"], am["lambda_aislante"], []
    cita_u = f"{CITA_VIAS}; {am['fuente']}"
    if lam is not None and am["espesor_recomendado_m"] is not None:
        base, n = _con_capa_nueva(elemento, float(lam))
        e = am["espesor_recomendado_m"]
        u_new = _u(_con_espesor(base, n, e))
        out.append(_alt(f"Agregar una capa aislante continua de {_c(e, 2)} m (λ {_c(float(lam), 4)}) en todas las secciones "
                        "(criterio declarado: múltiplo de 0,01 m)",
                        {"R_falta_u_m2k_w": am["R_falta_u_m2k_w"], "espesor_m": e, "U": u_new, "U_max": umax, "fuente": am["fuente"]},
                        u_new <= umax + 1e-9, EJECUTA_OPACO,
                        "Memoria de Cálculo (NCh 853 y NCh 3117, condiciones Res. Ex. 1802) o solución LOSCAT", cita_u))
    else:
        out.append(_alt(f"Agregar una capa aislante continua: faltan {_c(am['R_falta_u_m2k_w'])} m²K/W para U ≤ {_c(umax)}; "
                        f"espesores ({SUPUESTO_LAMBDAS}): {_texto_tabla(am['tabla_parametrica'] or [], 'espesor_min_u_m')}",
                        {"R_falta_u_m2k_w": am["R_falta_u_m2k_w"], "tabla_parametrica": am["tabla_parametrica"],
                         "supuesto": SUPUESTO_LAMBDAS, "U_max": umax, "fuente": am["fuente"]}, None, EJECUTA_OPACO,
                        "Memoria de Cálculo (NCh 853 y NCh 3117)", cita_u, faltante=FALTA_LAMBDA_NUEVA))
    if am["R100_min"] is not None:
        cita_r = f"{CITA_VIAS}; {am['fuente_r100']}"
        if lam is not None:
            e2 = round(_techo(am["R_r100_m2k_w"] * float(lam), 0.01), 2)
            r100 = round(e2 / float(lam) * 100, 1)
            out.append(_alt(f"Agregar un aislante rotulado NCh 2251 de {_c(e2, 2)} m (R100 {_c(r100)} ≥ {_c(am['R100_min'])})",
                            {"espesor_m": e2, "R100": r100, "R100_min": am["R100_min"], "fuente": am["fuente_r100"]},
                            r100 >= am["R100_min"] - 1e-9, EJECUTA_OPACO, "Aislante rotulado NCh 2251 (R100)", cita_r))
        else:
            out.append(_alt(f"Agregar un aislante rotulado NCh 2251 con R100 ≥ {_c(am['R100_min'])} ({am['fuente_r100']}), "
                            f"es decir R ≥ {_c(am['R_r100_m2k_w'])} m²K/W; espesores ({SUPUESTO_LAMBDAS}): "
                            f"{_texto_tabla(am['tabla_parametrica'] or [], 'espesor_min_r100_m')}",
                            {"R_r100_m2k_w": am["R_r100_m2k_w"], "tabla_parametrica": am["tabla_parametrica"],
                             "supuesto": SUPUESTO_LAMBDAS, "R100_min": am["R100_min"], "fuente": am["fuente_r100"]},
                            None, EJECUTA_OPACO, "Aislante rotulado NCh 2251 (R100)", cita_r, faltante=FALTA_LAMBDA_NUEVA))
    out.append(_alt(f"Solución constructiva inscrita en el LOSCAT con U ≤ {_c(umax)}", None, None, EJECUTA_OPACO,
                    "Solución LOSCAT", cita_u, faltante="ficha LOSCAT vigente que cumpla el U máximo"))
    return out[:3]


def alternativas_puerta(elemento: dict, zona: str, uso: str = "residencial", plan_id: str | None = None,
                        u_certificado: float | None = None) -> list[dict]:
    """Alternativas para una puerta opaca que no cumple (o [] si cumple o la zona no tiene exigencia)."""
    zona = zona.upper()
    umax, fuente = exigencia_u("puerta", zona, uso, plan_id)
    if umax is None or _u_exacto(elemento) <= umax + 1e-9:
        return []
    idx = _idx_aislante(elemento)
    capa = elemento["secciones"][0]["capas"][idx]
    lam = capa.get("lambda")
    out = []
    e = None if lam is None else _espesor_para_u(elemento, idx, umax)
    if e is None:
        out.append(_alt("Núcleo de mayor espesor (orientativo)", None, None, "Fabricante y arquitecto", "Memoria de Cálculo",
                        CITA_VIAS, faltante="lambda del núcleo" if lam is None else "ningún espesor ≤ 2 m alcanza el U"))
    else:
        e = round(_techo(e, 0.001), 3)
        u_new = _u(_con_espesor(elemento, idx, e))
        out.append(_alt(f"Núcleo «{capa.get('nombre', idx)}» de {_c(e, 3)} m: orientativo: un U por capas homogéneas no "
                        f"acredita una puerta", {"espesor_m": e, "U": u_new, "U_max": umax, "fuente": fuente},
                        u_new <= umax + 1e-9, "Fabricante y arquitecto", "Orientativo (acreditar por ensayo, memoria o LOSCAT)",
                        f"{CITA_VIAS}; {fuente}", orientativo=True))
    cert = _alt("Puerta con U certificado: Informe de Ensayo NCh 3076/1-2 (lab DS 10, ≤ 10 años), Memoria de Cálculo "
                "NCh 3137/1-2 o solución LOSCAT", None, None, "Fabricante (ensayo o memoria) y arquitecto (EETT)",
                "Informe de Ensayo, Memoria de Cálculo o LOSCAT", f"{CITA_VIAS}; {fuente}")
    if u_certificado is None:
        cert["faltante"] = f"U certificado de la puerta (≤ {_c(umax)})"
    else:
        cert.update({"recalculo": {"U": float(u_certificado), "U_max": umax}, "cumple": float(u_certificado) <= umax + 1e-9})
    out.append(cert)
    ais = [c for c in elemento["secciones"][0]["capas"] if c.get("aislante")]
    r100_alt = _alt("Puerta con aislante R100 ≥ 70, si la solución LOSCAT E14 lo admite", None, None,
                    "Fabricante y arquitecto", "Solución LOSCAT", f"{CITA_VIAS}; `loscat-e14`")
    if not ais or any(c.get("lambda") is None and "R" not in c for c in ais):
        r100_alt["faltante"] = "capa aislante marcada (\"aislante\": true) con e_m y lambda"
    else:
        r100 = round(sum(uc.r_capa(c) for c in ais) * 100, 1)
        r100_alt.update({"recalculo": {"R100": r100, "R100_min": 70.0}, "cumple": r100 >= 70 - 1e-9})
    out.append(r100_alt)
    return out


def alternativas_ventanas(orientacion: dict, zona: str, u_muro: float | None = None,
                          plan_id: str | None = None) -> list[dict]:
    """Alternativas para una orientación que excede el % de ventanas (Tabla 3 o la del plan)."""
    zona = zona.upper()
    o = vt._orientacion(orientacion)
    ori, sp, sv, uv = o["orientacion"], o["sp"], o["sv"], o["uv"]
    tabla = vt.tabla_pda(plan_id) if plan_id else None
    if tabla:
        fila = tabla["filas"].get(vt.FILA[ori], {})
        fuente = tabla["cita"]
    else:
        fila = {k: float(v) for k, v in vt.T3[(zona, vt.FILA[ori])].items() if v not in ("", "na")}
        fuente = "DS 15 Tabla 3"
    col = vt.columna_u(uv, list(fila))
    lim = None if col is None else fila[col]
    pct = 100 * sv / sp if sp else 0.0
    if lim is not None and pct <= lim + 1e-9:
        return []
    out = []
    ejecuta = "Arquitecto (planos y EETT); informe por orientación"
    if lim is None:
        out.append(_alt("Reducir la superficie de ventanas", None, None, ejecuta, "Informe por orientación",
                        f"{CITA_VIAS}; {fuente}", faltante=f"U de ventana {_c(uv)} fuera de la tabla"))
    else:
        smv = round(sp * lim / 100, 4)
        out.append(_alt(f"Reducir las ventanas {ori} a la SMV: {_c(smv, 4).rstrip('0').rstrip(',')} m² ({_c(lim)} % de {_c(sp)} m²)",
                        {"sup_ventanas_m2": smv, "pct": lim, "pct_max": lim, "fuente": fuente}, True, ejecuta,
                        "Informe por orientación (Tabla 3)" if not tabla else "Informe por orientación (tabla del plan)",
                        f"{CITA_VIAS}; {fuente}"))
    admite = [x for x in sorted(fila) if fila[x] >= pct - 1e-9]
    if admite:
        x = max(admite)
        out.append(_alt(f"Bajar el U de las ventanas {ori} a ≤ {_c(x)} W/m²K (admite {_c(fila[x])} %)",
                        {"u_ventana_max": x, "pct": round(pct, 2), "pct_max": fila[x], "fuente": fuente}, True,
                        "Arquitecto y fabricante (U por ensayo NCh 3076, memoria NCh 3137 o LOSCAT)",
                        "Informe de Ensayo, Memoria de Cálculo o LOSCAT (U de la ventana)", f"{CITA_VIAS}; {fuente}"))
    else:
        out.append(_alt(f"Bajar el U de las ventanas {ori}: no existe U de ventana que admita {_c(pct, 2)} %",
                        {"pct": round(pct, 2), "pct_max_tabla": max(fila.values()) if fila else None, "fuente": fuente},
                        False, "Arquitecto", "—", f"{CITA_VIAS}; {fuente}"))
    if not tabla and zona != "A":
        sp_u = o["sp_upvm"]
        alt = _alt(f"Upvm (Tabla 5) para la orientación {ori}", None, None, "Profesional competente (informe Upvm)",
                   "Informe Upvm por orientación (Tabla 5)", f"{CITA_VIAS}; DS 15 Tabla 5")
        if u_muro is None or sp_u is None:
            alt["faltante"] = " y ".join(n for n, v in (("u_muro", u_muro), ("sup_paramentos_upvm_m2 (sin medianeros)", sp_u))
                                         if v is None)
        else:
            sp_u = float(sp_u)
            upvm = (float(u_muro) * (sp_u - sv) + uv * sv) / sp_u
            lim5 = vt.upvm_max(zona, ori, uv)
            alt.update({"recalculo": {"Upvm": round(upvm, 3), "Upvm_max": lim5, "fuente": "DS 15 Tabla 5"},
                        "cumple": lim5 is not None and upvm <= lim5 + 1e-9})
        out.append(alt)
    return out


def alternativas_sobrecimiento(p: dict) -> list[dict]:
    """Alternativas para un sobrecimiento que no cumple el R100 (o [] si cumple, no aplica o no tiene exigencia)."""
    r = uc.sobrecimiento(p)
    if r["estado"] in ("cumple", "no aplica", "sin exigencia"):
        return []
    ais = p.get("aislante") or {}
    lam = ais.get("lambda")
    ejecuta = "Arquitecto (EETT) y constructor (colocación por el exterior)"
    a1 = _alt(f"Aislante rotulado NCh 2251 con R100 ≥ {_c(r['r100_min'])}", None, None, ejecuta,
              "Aislante rotulado NCh 2251 (R100)", f"{CITA_VIAS}; {r['fuente_exigencia']}")
    if lam is None:
        a1["faltante"] = "lambda del aislante"
    else:
        e = round(_techo(r["r100_min"] / 100 * float(lam), 0.01), 2)
        r100 = round(e / float(lam) * 100, 1)
        a1.update({"descripcion": f"Aislante rotulado NCh 2251 de {_c(e, 2)} m (R100 {_c(r100)} ≥ {_c(r['r100_min'])})",
                   "recalculo": {"espesor_m": e, "R100": r100, "R100_min": r["r100_min"]},
                   "cumple": r100 >= r["r100_min"] - 1e-9})
    a2 = _alt("Solución de sobrecimiento inscrita en el LOSCAT", None, None, ejecuta, "Solución LOSCAT",
              f"{CITA_VIAS}; {r['fuente_exigencia']}", faltante="ficha LOSCAT vigente con su R100")
    return [a1, a2]


def ejecutar(e: dict):
    accion = e.get("accion")
    zona = e.get("zona", "")
    if accion == "aislante_minimo":
        return aislante_minimo(e["elemento"], zona, e.get("uso", "residencial"), e.get("plan_id"))
    if accion == "alternativas_opaco":
        return alternativas_opaco(e["elemento"], zona, e.get("uso", "residencial"), e.get("plan_id"))
    if accion == "alternativas_puerta":
        return alternativas_puerta(e["elemento"], zona, e.get("uso", "residencial"), e.get("plan_id"),
                                   e.get("u_certificado"))
    if accion == "alternativas_ventanas":
        return alternativas_ventanas(e["orientacion"], zona, e.get("u_muro"), e.get("plan_id"))
    if accion == "alternativas_sobrecimiento":
        return alternativas_sobrecimiento(e)
    raise ValueError(f"accion desconocida: {accion}")


if __name__ == "__main__":
    print(json.dumps(ejecutar(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))
