"""Ventilación de una vivienda según la NCh 3309:2022 (Art. 4.1.10 num. 1.D) y reparto por recinto de la planilla MINVU.

Qué calcula:
- Tasa de ventilación total de la vivienda (NCh 3309:2022, 4.1.1 y 4.1.2) y verificación del sistema general (4.1):
  continuo, con al menos un componente mecánico; la extracción local continua puede contarse (4.2).
- Extracción local en cocina y baños (5.1): Tabla 5 si es por demanda, Tabla 6 si es continua (5.3.2).
- Aberturas operables por recinto (6.6), límite de extracción con aparatos de combustión (6.4.2) y condiciones de las
  entradas de aire del diseño (6.8).
- Reparto del caudal en los recintos secos y abertura útil de cada dispositivo de ingreso: es un criterio DITEC de
  las planillas MINVU V3.1, no de la norma (la norma no exige dispositivos de ingreso; ver `references/nch3309.md`).
Constantes: `data/nch3309_2022_ventilacion.csv` (cláusula) y `data/ventilacion_planilla_minvu.csv` (hoja y celda).

Uso:
  python ventilacion.py vivienda.json
  {"superficie_util_m2": 54, "dormitorios": 3, "banos": 1, "ocupantes": null,
   "regimen": "continuo" | "demanda",            # extracción local de cocina y baños (por defecto "continuo")
   "cocina": {"abierta": false, "extractor": "campana" | "otro", "volumen_m3": 7.2},
   "ventilacion_general": {"tipo": "extraccion" | "inyeccion" | "balanceada", "mecanica": true, "caudal_ls": 25},
   "extractores_m3h": {"bano": 90, "cocina": 90},
   "estar_comedor": 1,
   "ingresos_cm2": {"dormitorio_principal": 44, "dormitorio_simple": 44, "estar_comedor": 44},
   "recintos": [{"nombre": "Dormitorio 1", "tipo": "habitable" | "servicio", "superficie_m2": 10.5,
                 "abertura_operable_m2": 0.6}],
   "combustion_atmosferica": false,
   "plan_id": "pda-temuco-ds8-2025"}
  Todo salvo superficie y dormitorios es opcional; lo que falta queda «sin verificar». Un estudio va con 0 dormitorios.
Salida: JSON. Es una herramienta de apoyo: no reemplaza el informe de tasa que firma el profesional (num. 1.D).

Educación (num. 2.D, NCh 3308:2024, procedimiento de tasa de ventilación 6.2): python ventilacion.py --educacion x.json
  {"sistema": "zona_unica" | "aire_exterior_100",
   "recintos": [{"nombre": "Sala 1", "superficie_m2": 56, "personas": 36,
                 "categoria": "aula_9_mas",           # Tabla 2: data/nch3308_2024_tasas.csv (o rp_ls_persona y ra_ls_m2)
                 "distribucion": "techo_aire_frio",   # Tabla 5: data/nch3308_2024_ez.csv (o "ez")
                 "extraccion": {"categoria": "bano_publico", "unidades": 4, "tasa": "baja" | "alta"},  # Tabla 3
                 "ventilacion_natural": {"aberturas": "un_lado" | "dos_lados" | "esquina", "altura_cielo_m": 2.6,
                                         "profundidad_m": 7}}]}
  Sin "personas" se usa la densidad de la Tabla 2 (excepción 2 de 6.2.1.1.7). Un recinto ventilado naturalmente
  sin "distribucion" usa el caudal de la zona de respiración (6.4.1.6). Ver `references/nch3308.md`.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CSV_NCH = "nch3309_2022_ventilacion.csv"
CSV = "ventilacion_planilla_minvu.csv"
REGIMENES = {"continuo": "continuo", "demanda": "demanda", "intermitente": "demanda"}
EPS = 1e-9


def _leer(nombre: str, clave_regimen: bool) -> dict:
    out = {}
    with (DATA / nombre).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = (r["parametro"], r["regimen"]) if clave_regimen else r["parametro"]
            out[k] = {"valor": float(r["valor"]), "cita": "{}, {}".format(
                r["fuente"], r["celda"] if clave_regimen else "NCh 3309:2022 " + r["clausula"])}
    return out


N = _leer(CSV_NCH, False)
P = _leer(CSV, True)


def _aviso_plan(plan_id: str) -> str:
    """Lo que el plan de descontaminación agrega a la ventilación (data/pda_ventilacion.csv)."""
    with (DATA / "pda_ventilacion.csv").open(encoding="utf-8") as f:
        r = [x for x in csv.DictReader(f) if x["plan_id"] == plan_id]
    if not r:
        return ("Vivienda en zona con plan ({}): sin regla de ventilación registrada para ese plan; revisar el decreto "
                "con `scripts/pda.py`.".format(plan_id))
    r = r[0]
    pts = ", al menos {} puntos".format(r["puntos_extraccion_min"]) if r["puntos_extraccion_min"] else ""
    ent = ("exige dispositivos de entrada de aire (naturales o mecánicos)" if r["entradas_aire"] == "dispositivos_exigidos"
           else "deja elegir entradas de aire naturales o mecánicas (no exige dispositivos)")
    return ("Vivienda en zona con plan ({}, {}): además de la tasa, extracción mecánica en baños y cocina con higrostato{}; "
            "{}.".format(plan_id, r["articulo"], pts, ent))


def _n(p: str) -> float:
    return N[p]["valor"]


def _p(p: str, regimen: str = "todos") -> float:
    return P[(p, regimen)]["valor"]


def _hacia_arriba(x: float, paso: float = 1.0) -> float:
    """Redondeo hacia arriba (ROUNDUP de la planilla) sin que el error de coma flotante sume un paso."""
    return math.ceil(x / paso - EPS) * paso


def _m3h(ls: float) -> int:
    """l/s → m³/h redondeado al entero (ROUND de la planilla; .5 hacia arriba)."""
    return int(math.floor(ls * 3.6 + 0.5))


def caudal_vivienda(superficie_m2: float, dormitorios: int, ocupantes=None) -> dict:
    """Tasa total NCh 3309:2022 4.1.1 (ec. 1b), con la corrección por más ocupantes de 4.1.2."""
    n_calc = max(dormitorios, int(_n("dormitorios_min")))
    supuestos = n_calc + _n("personas_sobre_dormitorios")
    extra = max(float(ocupantes) - supuestos, 0.0) if ocupantes is not None else 0.0
    q = _n("caudal_por_m2") * superficie_m2 + _n("caudal_por_persona") * (supuestos + extra)
    return {"dormitorios_calculo": n_calc, "ocupantes": supuestos + extra, "caudal_ls": round(q, 3),
            "caudal_planilla_ls": _hacia_arriba(q, _p("redondeo_caudal_total")),
            "fuente": N["caudal_por_m2"]["cita"]}


def _ingreso(tipo: str, cantidad: int, caudal_ls: float, abertura_cm2) -> dict:
    por_ls = _p("abertura_cm2_por_ls")
    r = {"recinto": tipo, "cantidad": cantidad, "caudal_ls": round(caudal_ls, 3),
         "abertura_min_cm2": int(_hacia_arriba(por_ls * caudal_ls)) if caudal_ls > 0 else 0}
    if abertura_cm2 is not None and cantidad > 0:
        cap = float(abertura_cm2) / por_ls
        r.update({"abertura_proyectada_cm2": float(abertura_cm2), "capacidad_ls": round(cap, 4),
                  "cumple": cap + EPS >= caudal_ls})
    return r


def _extraccion(tipo: str, cantidad: int, requerido_ls: float, proyectado_m3h, cita: str) -> dict:
    r = {"recinto": tipo, "cantidad": cantidad, "requerido_ls": round(requerido_ls, 4),
         "requerido_m3h": _m3h(requerido_ls), "fuente": cita}
    if proyectado_m3h is not None and cantidad > 0:
        r.update({"proyectado_m3h": float(proyectado_m3h), "cumple": float(proyectado_m3h) >= r["requerido_m3h"]})
    return r


def _cocina(regimen: str, cocina: dict) -> tuple:
    if regimen == "continuo":
        if cocina.get("volumen_m3") is None:
            raise ValueError("con extracción continua falta cocina.volumen_m3")
        q = _n("extraccion_continua_cocina_cerrada_renovaciones") * float(cocina["volumen_m3"]) / 3.6
        return q, N["extraccion_continua_cocina_cerrada_renovaciones"]["cita"]
    if cocina.get("extractor", "campana") == "campana":
        return _n("extraccion_demanda_cocina_campana"), N["extraccion_demanda_cocina_campana"]["cita"]
    q = _n("extraccion_demanda_cocina_otro")
    if not cocina.get("abierta") and cocina.get("volumen_m3") is not None:  # cocina cerrada: 5 ren/h es alternativa
        q = min(q, _n("extraccion_demanda_cocina_otro_renovaciones") * float(cocina["volumen_m3"]) / 3.6)
    return q, N["extraccion_demanda_cocina_otro"]["cita"]


def _aberturas(recintos: list) -> list:
    out = []
    for r in recintos:
        tipo = r.get("tipo", "habitable")
        if tipo not in ("habitable", "servicio"):
            raise ValueError("tipo de recinto debe ser 'habitable' o 'servicio'")
        pct, piso = _n("abertura_operable_{}_pct".format(tipo)), _n("abertura_operable_{}_min".format(tipo))
        minimo = max(pct / 100.0 * float(r["superficie_m2"]), piso)
        x = {"nombre": r.get("nombre", ""), "tipo": tipo, "superficie_m2": float(r["superficie_m2"]),
             "abertura_min_m2": round(minimo, 3),
             "fuente": N["abertura_operable_{}_pct".format(tipo)]["cita"]}
        if r.get("abertura_operable_m2") is not None:
            x.update({"abertura_operable_m2": float(r["abertura_operable_m2"]),
                      "cumple": float(r["abertura_operable_m2"]) + EPS >= minimo})
        out.append(x)
    return out


def verificar(d: dict) -> dict:
    regimen = REGIMENES.get(d.get("regimen", "continuo"))
    if regimen is None:
        raise ValueError("regimen debe ser 'continuo' o 'demanda'")
    sup = float(d["superficie_util_m2"])
    dorm = int(d["dormitorios"])
    banos = int(d.get("banos", 1))
    n_estar = int(d.get("estar_comedor", 1))
    if sup <= 0 or dorm < 0 or banos < 0 or n_estar < 0:
        raise ValueError("superficie_util_m2 > 0; dormitorios, banos y estar_comedor ≥ 0")
    cocina = d.get("cocina") or {}
    if "cocina_volumen_m3" in d and "volumen_m3" not in cocina:  # clave plana de la primera versión
        cocina = dict(cocina, volumen_m3=d["cocina_volumen_m3"])
    ing = d.get("ingresos_cm2") or {}
    ext = d.get("extractores_m3h") or {}
    adv = []
    chequeos = []

    total = caudal_vivienda(sup, dorm, d.get("ocupantes"))
    if dorm < total["dormitorios_calculo"]:
        adv.append("Vivienda sin dormitorios: la NCh calcula con 1 dormitorio (4.1.1).")

    # Sistema general (4.1, 4.2)
    gen = d.get("ventilacion_general")
    general = {"exigido_ls": total["caudal_ls"], "fuente": "NCh 3309:2022 4.1 y 4.2"}
    q_local_continua = 0.0
    if regimen == "continuo":
        q_local_continua = banos * _n("extraccion_continua_bano")
    if gen:
        caudal = float(gen.get("caudal_ls", 0.0))
        general.update({"tipo": gen.get("tipo"), "mecanica": bool(gen.get("mecanica")), "proyectado_ls": caudal,
                        "cumple": bool(gen.get("mecanica")) and caudal + EPS >= total["caudal_ls"]})
        chequeos.append(general["cumple"])
        if not gen.get("mecanica"):
            adv.append("La NCh 3309:2022 (4.1) pide ventilación continua con al menos un componente mecánico "
                       "(extracción, inyección o ambas): solo ventanas o solo infiltración no cumple.")
    else:
        adv.append("Sistema general sin declarar: debe ser continuo y con al menos un componente mecánico (4.1). La "
                   "extracción local continua puede contarse para la tasa total (4.2).")

    # Cocina abierta (5.1)
    if cocina.get("abierta") and regimen == "continuo":
        adv.append("Cocina abierta: la NCh 3309:2022 (5.1) exige extracción controlada por demanda (Tabla 5); "
                   "se calcula igual con el régimen continuo pedido, pero no cumple 5.1.")
        chequeos.append(False)

    # Extracción local (5)
    q_cocina, cita_cocina = _cocina(regimen, cocina)
    if regimen == "continuo":
        q_bano, cita_bano = _n("extraccion_continua_bano"), N["extraccion_continua_bano"]["cita"]
    else:
        q_bano, cita_bano = _n("extraccion_demanda_bano"), N["extraccion_demanda_bano"]["cita"]
    extraccion = [_extraccion("bano", banos, q_bano, ext.get("bano"), cita_bano),
                  _extraccion("cocina", 1, q_cocina, ext.get("cocina"), cita_cocina)]

    # Reparto DITEC en recintos secos (planilla)
    q_ppal = _p("personas_dormitorio_principal") * _n("caudal_por_persona")
    q_simple = _p("personas_dormitorio_simple") * _n("caudal_por_persona")
    n_ppal = 1 if dorm >= 1 else 0
    n_simple = max(dorm - 1, 0)
    resto = max(total["caudal_planilla_ls"] - n_ppal * q_ppal - n_simple * q_simple, 0.0)
    q_estar = resto / n_estar if n_estar else 0.0
    ingresos = [_ingreso("dormitorio_principal", n_ppal, q_ppal, ing.get("dormitorio_principal")),
                _ingreso("dormitorio_simple", n_simple, q_simple, ing.get("dormitorio_simple")),
                _ingreso("estar_comedor", n_estar, q_estar, ing.get("estar_comedor"))]
    if n_estar == 0 and resto > 0:
        adv.append("Sin estar-comedor con ingreso de aire: faltan {:.1f} l/s de ingreso en el reparto DITEC."
                   .format(resto))

    aberturas = _aberturas(d.get("recintos") or [])

    combustion = None
    if d.get("combustion_atmosferica"):
        caps = sorted([float(ext["cocina"]) / 3.6] * (1 if ext.get("cocina") is not None else 0)
                      + [float(ext["bano"]) / 3.6] * (banos if ext.get("bano") is not None else 0), reverse=True)
        maximo = _n("combustion_extraccion_max") * sup
        combustion = {"maximo_ls": round(maximo, 2), "fuente": N["combustion_extraccion_max"]["cita"]}
        if len(caps) >= 1:
            neto = sum(caps[:2])
            combustion.update({"dos_mayores_ls": round(neto, 2), "cumple": neto <= maximo + EPS})
            if not combustion["cumple"]:
                adv.append("Con aparatos de combustión atmosféricos, los dos extractores mayores superan el máximo "
                           "de 6.4.2: reducir la extracción o dar aire exterior de reposición.")
        adv.append("Con aparatos de combustión, prefiera equipos de cámara estanca o de ventilación directa (6.4).")

    adv += [
        "La NCh 3309:2022 no exige dispositivos de ingreso de aire. Un ingreso por recinto seco es un criterio DITEC "
        "de la planilla MINVU (V1 Cálculo!B7) y en zona PDA lo exigen expresamente los planes de Temuco y Quillota (los demás dejan elegir entradas naturales o mecánicas; `pda.py`); si el diseño los usa, "
        "deben cumplir 6.8 (3 m de fuentes de contaminación; malla de 13 mm o menos en ingresos forzados).",
        "Edición exigible de la NCh 3309: pendiente de decreto (C28). Lo confirma quien firma el informe de tasa "
        "(num. 1.D).",
    ]
    if d.get("plan_id"):
        adv.append(_aviso_plan(d["plan_id"]))

    chequeos += [x["cumple"] for x in ingresos + extraccion + aberturas if "cumple" in x]
    if combustion and "cumple" in combustion:
        chequeos.append(combustion["cumple"])
    return {
        "norma": "NCh 3309:2022",
        "regimen_extraccion_local": regimen,
        "superficie_util_m2": sup, "dormitorios": dorm, "banos": banos,
        "ocupantes": total["ocupantes"],
        "caudal_vivienda_ls": total["caudal_ls"],
        "caudal_vivienda_m3h": _m3h(total["caudal_ls"]),
        "caudal_planilla_ls": total["caudal_planilla_ls"],
        "extraccion_local_continua_ls": q_local_continua,
        "ventilacion_general": general,
        "extraccion": extraccion,
        "ingresos": ingresos,
        "ingreso_proyectado_ls": round(sum(x.get("capacidad_ls", 0) * x["cantidad"] for x in ingresos), 4),
        "aberturas_operables": aberturas,
        "combustion": combustion,
        "cumple": False if not all(chequeos) else (True if gen and chequeos else None),
        "fuentes": sorted({total["fuente"], cita_cocina, cita_bano, P[("abertura_cm2_por_ls", "todos")]["cita"]}),
        "advertencias": adv,
    }


CSV_3308 = "nch3308_2024_ventilacion.csv"
CSV_3308_TASAS = "nch3308_2024_tasas.csv"
CSV_3308_EZ = "nch3308_2024_ez.csv"
CSV_3308_ESCAPE = "nch3308_2024_escape.csv"


def _leer_3308() -> dict:
    with (DATA / CSV_3308).open(encoding="utf-8") as f:
        return {r["parametro"]: {"valor": float(r["valor"]), "cita": "NCh 3308:2024 " + r["clausula"]}
                for r in csv.DictReader(f)}


def _tabla(nombre: str, clave: str) -> dict:
    with (DATA / nombre).open(encoding="utf-8") as f:
        return {r[clave]: r for r in csv.DictReader(f)}


def _num(x):
    return None if x in (None, "") else float(x)


def _extraccion_edu(x: dict, e: dict, escape: dict) -> dict:
    fila = escape.get(e.get("categoria"))
    if fila is None:
        raise ValueError("extraccion.categoria desconocida: {} (ver {})".format(e.get("categoria"), CSV_3308_ESCAPE))
    if _num(fila["ls_m2"]) is None and _num(fila["ls_unidad"]) is None:
        return {"categoria": fila["categoria"], "requerido_ls": None, "clase_aire": fila["clase_aire"],
                "notas": fila["notas"], "fuente": "NCh 3308:2024 " + fila["clausula"],
                "aviso": "La Tabla 3 no da caudal para este uso (nota {}): {}".format(
                    fila["notas"], "rigen otras normas de escape" if "F" in fila["notas"] else fila["descripcion"])}
    if _num(fila["ls_m2"]) is not None:
        q = _num(fila["ls_m2"]) * x["superficie_m2"]
    else:
        unidades = float(e.get("unidades", 0))
        if unidades <= 0:
            raise ValueError("extraccion.unidades > 0 para {}".format(fila["categoria"]))
        q = _num(fila["ls_unidad_alta"] if e.get("tasa") == "alta" else fila["ls_unidad"]) * unidades
    r = {"categoria": fila["categoria"], "requerido_ls": round(q, 2), "clase_aire": fila["clase_aire"],
         "fuente": "NCh 3308:2024 " + fila["clausula"]}
    if e.get("proyectado_ls") is not None:
        r.update({"proyectado_ls": float(e["proyectado_ls"]), "cumple": float(e["proyectado_ls"]) + EPS >= q})
    return r


def verificar_educacion(d: dict) -> dict:
    """Caudal de aire exterior por recinto (Voz) y del sistema (Vot) según la NCh 3308:2024 6.2.1–6.2.3."""
    t = _leer_3308()
    tasas, ezs, escape = (_tabla(CSV_3308_TASAS, "categoria"), _tabla(CSV_3308_EZ, "configuracion"),
                          _tabla(CSV_3308_ESCAPE, "categoria"))
    sistema = d.get("sistema", "zona_unica")
    if sistema not in ("zona_unica", "aire_exterior_100"):
        raise ValueError("sistema: 'zona_unica' o 'aire_exterior_100'. Los sistemas de recirculación de zonas "
                         "múltiples (6.2.4) requieren el cálculo de eficiencia del sistema y no están implementados.")
    recintos = d.get("recintos") or []
    if sistema == "zona_unica" and len(recintos) != 1:
        raise ValueError("un sistema de zona única abastece un solo recinto o zona (6.2.2)")
    out, pendientes, avisos = [], [], []
    factor = {"un_lado": "profundidad_natural_un_lado", "dos_lados": "profundidad_natural_dos_lados",
              "esquina": "profundidad_natural_esquina"}
    for r in recintos:
        x = {"nombre": r.get("nombre", ""), "superficie_m2": float(r["superficie_m2"])}
        nombre = x["nombre"] or "recinto"
        fila = None
        if r.get("categoria") is not None:
            fila = tasas.get(r["categoria"])
            if fila is None:
                raise ValueError("categoria desconocida: {} (ver {})".format(r["categoria"], CSV_3308_TASAS))
            x.update({"categoria": fila["categoria"], "clase_aire": fila["clase_aire"] or None})
        rp = _num(r.get("rp_ls_persona")) if r.get("rp_ls_persona") is not None else (
            _num(fila["rp_ls_persona"]) if fila else None)
        ra = _num(r.get("ra_ls_m2")) if r.get("ra_ls_m2") is not None else (_num(fila["ra_ls_m2"]) if fila else None)
        if r.get("personas") is not None:
            x["personas"] = float(r["personas"])
        elif fila and _num(fila["densidad_100m2"]) is not None:
            x["personas"] = round(_num(fila["densidad_100m2"]) * x["superficie_m2"] / 100.0, 2)
            avisos.append("{}: personas estimadas con la densidad de la Tabla 2 (6.2.1.1.7, excepción 2); "
                          "si se conoce la ocupación de diseño, declárela.".format(nombre))
        elif rp == 0:
            x["personas"] = 0.0
        else:
            x["personas"] = None
        if r.get("ez") is not None:
            ez = float(r["ez"])
        elif r.get("distribucion") is not None:
            if r["distribucion"] not in ezs:
                raise ValueError("distribucion desconocida: {} (ver {})".format(r["distribucion"], CSV_3308_EZ))
            ez = float(ezs[r["distribucion"]]["ez"])
        else:
            ez = None
        faltan = [k for k, val in (("categoria o rp_ls_persona", rp), ("categoria o ra_ls_m2", ra),
                                   ("personas", x["personas"])) if val is None]
        if not faltan:
            vbz = rp * x["personas"] + ra * x["superficie_m2"]
            x.update({"rp_ls_persona": rp, "ra_ls_m2": ra, "vbz_ls": round(vbz, 2),
                      "fuente": "NCh 3308:2024 6.2.1.1 (ec. 1, Tabla 2)"})
            if ez is not None:
                x.update({"ez": ez, "voz_ls": round(vbz / ez, 2),
                          "fuente": "NCh 3308:2024 6.2.1.1 y 6.2.1.3 (ec. 1 y 2, Tablas 2 y 5)"})
            elif r.get("ventilacion_natural"):
                x["voz_ls"] = round(vbz, 2)  # 6.4.1.6: caudal de 6.2.1.1 para dimensionar las aberturas
            else:
                x["voz_ls"] = None
                pendientes.append("{}: falta distribucion o ez (Tabla 5, data/{})".format(nombre, CSV_3308_EZ))
        else:
            x["voz_ls"] = None
            pendientes.append("{}: falta {}".format(nombre, ", ".join(faltan)))
        if r.get("extraccion"):
            x["extraccion"] = _extraccion_edu(x, r["extraccion"], escape)
        vn = r.get("ventilacion_natural")
        if vn:
            k = factor.get(vn.get("aberturas"))
            if k is None:
                raise ValueError("ventilacion_natural.aberturas: un_lado, dos_lados o esquina")
            maximo = t[k]["valor"] * float(vn["altura_cielo_m"])
            x["ventilacion_natural"] = {"profundidad_m": float(vn["profundidad_m"]), "maximo_m": round(maximo, 2),
                                        "cumple": float(vn["profundidad_m"]) <= maximo + EPS, "fuente": t[k]["cita"]}
        out.append(x)
    voz = [x["voz_ls"] for x in out]
    vot = None if any(v is None for v in voz) else round(sum(voz), 2)
    return {"norma": "NCh 3308:2024", "sistema": sistema, "recintos": out, "vot_ls": vot,
            "fuente_vot": "NCh 3308:2024 6.2.2 (ec. 3)" if sistema == "zona_unica" else "NCh 3308:2024 6.2.3 (ec. 4)",
            "pendientes": pendientes, "avisos": avisos,
            "advertencias": [
                "Ventilación natural (6.4.1): la zona debe tener además un sistema mecánico según 6.2, salvo que las "
                "aberturas queden abiertas durante la ocupación (o permanentemente) o que la zona no tenga equipos de "
                "calefacción ni refrigeración. El área de las aberturas se dimensiona por flotabilidad (6.4.1.6).",
                "Las densidades de ocupación de la Tabla 2 son referenciales; un uso no listado toma la categoría más "
                "parecida (6.2.1.1.1). Las tasas valen solo si se cumplen los demás requisitos de la norma.",
                "Educación se acredita con el informe de cumplimiento de la tasa (num. 2.D); salud y hoteles están "
                "eximidos."]}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    edu = "--educacion" in argv
    argv = [a for a in argv if a != "--educacion"]
    if len(argv) != 1:
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        d = json.load(f)
    print(json.dumps(verificar_educacion(d) if edu else verificar(d), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
