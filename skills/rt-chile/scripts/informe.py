"""Borrador de informe de cumplimiento del Art. 4.1.10 OGUC (DS 15/2024, y PDA/PPA), en el orden del formato del MRT.

Reúne zona.py, pda.py, u_check.py, ventanas.py, condensacion.py, soluciones.py, esquemas.py y checklist.py en un
Markdown editable con la estructura propuesta por el MRT V1.04 (Tabla 52; ver references/recorrido-e-informe.md §3):
portada, descripción con recorrido de la envolvente, metodología, A.1–A.6 (A.5 por unidad habitacional), B, C, D,
soluciones, resumen, origen de los datos y límites. No emite un veredicto global: informa el estado de cada
verificación, lo que falta y qué documento debe elaborar cada profesional. Es un borrador: no es una memoria de
cálculo, no reemplaza al profesional competente y no se firma.

Uso:
  python informe.py proyecto.yaml                       # a la pantalla
  python informe.py proyecto.yaml --salida informe.md   # un archivo
  python informe.py proyecto.yaml --salida carpeta/     # carpeta: informe.md + esquemas/*.svg
(carpeta = directorio existente o ruta terminada en "/"; lo demás = archivo). Formato: examples/proyecto-ejemplo.yaml,
con claves opcionales: direccion, propietario, arquitecto, autor_informe, proposito (permiso|recepcion),
edificacion{descripcion, superficie_util_m2, pisos, viviendas}, planos[{titulo, archivo}],
recintos[{nombre, tipo, dentro_envolvente, motivo, uh}], elementos[{id, nombre, elemento, capas|secciones|u_declarado,
acreditacion, nota, superficie_m2}] (cada sección puede llevar `nombre`, que el informe muestra en la tabla de secciones) (elemento: muro|techumbre|piso_ventilado|puerta|sobrecimiento), unidades[{id, exposicion_muros_pct,
u_muro, orientaciones, ventanas_techumbre}]. La clave vieja `ventanas` equivale a una unidad «UH-1».
Un elemento puede llevar además las opciones de `u_check.py` (entretecho_ventilado, espacio_no_calefaccionado,
aberturas_camara_mm2, huecos_nivel, fijaciones_metalicas, techo_invertido, espesor_variable) y `mobiliario` para la
condensación; una capa puede dar `material` y `densidad` en vez de λ (Tabla G.1 de la NCh 853).
`ventilacion{...}`: datos de `ventilacion.py` (vivienda: superficie_util_m2, dormitorios, banos, cocina, …; si falta la
superficie se usa la de `edificacion`) o, en educación, {sistema, recintos} de `ventilacion.py --educacion`.

Al cargarse agrega su carpeta a sys.path (comportamiento histórico de este script) para importar sus hermanos.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checklist as chk  # noqa: E402
import condensacion as cmod  # noqa: E402
import esquemas as emod  # noqa: E402
import pda as pmod  # noqa: E402
import soluciones as smod  # noqa: E402
import u_check as ucheck  # noqa: E402
import ventanas as vmod  # noqa: E402
import zona as zmod  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
VERIFICADO = "2026-11-30"  # fecha de la última verificación del corpus de la skill
VIGENCIA_DS15 = dt.date(2025, 11, 28)
NOMBRE = {"muro": "Muro perimetral", "techumbre": "Techumbre", "piso_ventilado": "Piso ventilado"}
NOMBRE_TODOS = {**NOMBRE, "puerta": "Puerta", "sobrecimiento": "Sobrecimiento"}
PATRON_PDA = {"muro": r"^muros?( perimetral(es)?)?$", "techumbre": r"^(techo|techumbre)$",
              "piso_ventilado": r"^piso ventilado$", "puerta": r"^puertas?( opacas?)?$"}
SUBSECCION_A = [("A.1 Techumbre", "techumbre"), ("A.2 Muros perimetrales", "muro"), ("A.3 Piso ventilado", "piso_ventilado"),
                ("A.4 Puertas", "puerta")]
VIA_OPACO = ("aislante rotulado NCh 2251 con R100 ≥ Tabla 2/11, Informe de Ensayo NCh 851 (lab DS 10, ≤ 10 años), "
             "Memoria de Cálculo NCh 853/3117 o solución LOSCAT vigente")
VIA_PUERTA = "Informe de Ensayo NCh 3076/1-2 (lab DS 10), Memoria de Cálculo NCh 3137/1-2 o solución LOSCAT vigente"
FUENTES = [
    ("DS 15/2024 en el Diario Oficial", "https://www.diariooficial.interior.gob.cl/publicaciones/2024/05/27/43860/01/2494861.pdf"),
    ("Reglamentación térmica y planilla «Análisis higrotérmico», MINVU", "https://www.minvu.gob.cl/nueva-reglamentacion-termica/"),
    ("Manual de Reglamentación Térmica (MRT), Instituto de la Construcción", "https://www.reglamentaciontermica.cl/registro-de-cambio"),
    ("LOSCAT y listados DITEC", "https://www.minvu.gob.cl/ditec/"),
    ("Planes de descontaminación, MMA", "https://ppda.mma.gob.cl/"),
    ("Visor de normas NCh, MINVU", "https://normastecnicas.minvu.cl/"),
]
SIN_ZONA = "la zona térmica no está determinada"


def limite_pda(plan_id: str, elemento: str) -> dict | None:
    """Límite U del plan para vivienda nueva; con varias etapas devuelve el más exigente y lo declara."""
    filas = []
    for r in pmod.exigencias(plan_id)["decreto"]:
        if r["aplica_a"] not in ("vivienda_nueva", "ambos") or r["parametro"] != "U" or "upvm" in r["condicion"].lower():
            continue
        if not re.match(PATRON_PDA[elemento], r["elemento"].strip().lower()):
            continue
        try:
            filas.append((float(r["valor"].replace(",", ".")), r))
        except ValueError:
            continue
    if not filas:
        return None
    valor, r = min(filas, key=lambda x: x[0])
    return {"valor": valor, "fuente": f"{r['decreto']}, {r['articulo']}, {r['tabla']}".rstrip(", "),
            "varias_etapas": len({f[0] for f in filas}) > 1}


def u_max_tabla12(zona: str) -> float | None:
    with (DATA / "ds15_t12_ventanas_edu_salud_hoteles.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["zona"] == zona and r["ventana_u"]:
                return float(r["ventana_u"])
    return None


def _num(v: float | None, dec: int = 3) -> str:
    if v is None:
        return "—"
    t = f"{v:.{dec}f}"
    return (t.rstrip("0").rstrip(".") if "." in t else t).replace(".", ",")  # sin decimales no se recortan ceros


def _estado(cumple: bool | None) -> str:
    return "**Falta dato**" if cumple is None else ("Cumple" if cumple else "**No cumple**")


ESTADO_SOBRE = {"cumple": "Cumple", "no cumple": "**No cumple**", "falta dato": "**Falta dato**", "no aplica": "No aplica",
                "sin exigencia": "Sin exigencia"}


def _planes_envolvente(z: dict, uso: str) -> list[dict]:
    return [x for x in z["pda"] if x["exige_envolvente"] == "si"] if uso == "residencial" else []


def _r_capa(c: dict) -> float | None:
    if "R" in c:
        return float(c["R"])
    if c.get("e_m") is not None and c.get("lambda"):
        return float(c["e_m"]) / float(c["lambda"]) if float(c["e_m"]) > 0 else 0.0
    return 0.0 if c.get("e_m") == 0 else None


OPCIONES_U = ("entretecho_ventilado", "espacio_no_calefaccionado", "aberturas_camara_mm2", "huecos_nivel",
              "fijaciones_metalicas", "techo_invertido", "espesor_variable")


def _fuente_capa(cp: dict) -> str | None:
    return cp.get("fuente") or cp.get("fuente_lambda") or cp.get("fuente_R")


def _archivo(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(s)).strip("-") or "elemento"


class _Ctx:
    """Estado compartido mientras se arma el informe."""

    def __init__(self, p: dict, hoy: dt.date, carpeta: Path | None):
        self.p, self.hoy, self.carpeta = p, hoy, carpeta
        self.uso = p["uso"]
        self.faltantes: list[str] = []
        self.supuestos: list[str] = ["Obra nueva."]
        self.origen: list[tuple[str, str]] = []
        self.resumen: list[tuple[str, str, str]] = []
        self.soluciones: list[str] = []

    def svg(self, nombre: str, contenido: str) -> str | None:
        if self.carpeta is None:
            return None
        d = self.carpeta / "esquemas"
        d.mkdir(parents=True, exist_ok=True)
        (d / nombre).write_text(contenido, encoding="utf-8")
        return f"esquemas/{nombre}"


# --------------------------------------------------------------------------------------------- secciones 1 y 2
def _portada(c: _Ctx, z: dict | None) -> list[str]:
    p = c.p
    campos = [("Proyecto", p.get("nombre")), ("Dirección", p.get("direccion")), ("Propietario", p.get("propietario")),
              ("Arquitecto", p.get("arquitecto")),
              ("Autor (profesional competente o especialista)", p.get("autor_informe"))]
    prop = {"permiso": "Presentación a la DOM con la solicitud de permiso de edificación",
            "recepcion": "Presentación a la DOM con la solicitud de recepción de obra"}.get(p.get("proposito"))
    out = ["## 1. Portada", "", "| Campo | Valor |", "|---|---|"]
    for k, v in campos:
        out.append(f"| {k} | {v if v else '**falta**'} |")
        if not v:
            c.faltantes.append(f"Portada: falta {k.split(' (')[0].lower()}.")
    out.append(f"| Propósito del informe | {prop or '**falta** (permiso o recepción)'} |")
    if not prop:
        c.faltantes.append("Portada: falta el propósito (permiso o recepción).")
    out += ["| Firmas | Fecha y firmas del autor y del arquitecto: este borrador **no se firma** |", "",
            f"Generado: {c.hoy:%d-%m-%Y}. Corpus verificado: {VERIFICADO}.", ""]
    if z is not None and z["estado"] != "determinada":
        out += [f"No se puede verificar la envolvente: **{SIN_ZONA}** ({z['estado']}).", ""]
    return out


def _uso_emplazamiento(c: _Ctx, z: dict) -> list[str]:
    uso, p = c.uso, c.p
    ingreso = p.get("fecha_ingreso")
    out = ["### 2.1 Uso y emplazamiento", "", f"- **Uso:** {uso}",
           f"- **Comuna:** {z['comuna']} ({z['provincia']}, {z['region']})", f"- **Fecha de ingreso:** {ingreso or 'no indicada'}"]
    if z["estado"] != "determinada":
        escenarios = "; ".join(f"{e['zona']} ({e['condicion']})" for e in z["zonas_posibles"]) or "sin zona en la tabla oficial"
        out += [f"- **Zona térmica:** {SIN_ZONA} ({z['estado']}); zonas posibles: {escenarios}", *[f"- {a}" for a in z["avisos"]], ""]
        return out
    out += [f"- **Zona térmica:** {z['zona']} (tabla MINVU de zonas)",
            f"- **Infiltración máx. de la provincia:** {z['infiltracion_ach50_max']} (ach a 50 Pa; DS 15 Tablas 7 y 14)"]
    c.origen += [("Zona térmica y provincia", "Tabla MINVU de zonas (`ds15-tabla-zonas`), por comuna"),
                 ("Clase de infiltración", "DS 15 Tablas 7 y 14, por provincia")]
    planes = _planes_envolvente(z, uso)
    for x in planes:
        out.append(f"- **PDA/PPA:** {x['nombre']}, {x['decreto']}, cobertura {x['cobertura']}: **mandan sus tablas** en vivienda (Art. 4.1.10 inc. 2°)")
        for r in pmod.otras_exigencias(x["plan_id"]):
            out.append(f"  - Otra exigencia del plan: {r['articulo']} ({r['decreto']}): {r['exigencia']}")
        c.origen.append((f"Exigencias del plan {x['nombre']}", f"`{x['plan_id']}` (decreto y actos MINVU, data/pda*.csv)"))
    if not planes and any(x["exige_envolvente"] == "si" for x in z["pda"]):
        out.append("- **PDA/PPA:** existe un plan en la comuna, pero el inc. 2° solo aplica a viviendas: rige el 4.1.10.")
    if not z["pda"]:
        out.append("- **PDA/PPA:** sin plan registrado para la comuna a la fecha de verificación.")
    elif all(x["exige_envolvente"] != "si" for x in z["pda"]):
        out.append(f"- **PDA/PPA:** {z['pda'][0]['nombre']}, {z['pda'][0]['decreto']}: sin exigencia de envolvente registrada; rige el 4.1.10.")
    if uso != "hotel" and z["clima_condensacion"]:
        cl = z["clima_condensacion"][0]
        out.append(f"- **Clima para condensación:** {_num(cl['t_ext_c'])} °C y {cl['hr_ext_pct']} % HR exterior (Res. Ex. 1802, Anexo 1)")
        c.origen.append(("Clima exterior para condensación", "Res. Ex. 1802 Anexo 1 (`res-ex-1802-2025`), por comuna"))
    out += [f"- Aviso: {a}" for a in z["avisos"]] + [""]
    return out


def _edificacion(c: _Ctx) -> list[str]:
    e = c.p.get("edificacion") or {}
    out = ["### 2.2 Edificación", ""]
    if not e:
        c.faltantes.append("Edificación: breve caracterización (descripción, superficie útil, pisos, viviendas).")
        return out + ["Sin caracterización de la edificación en los datos.", ""]
    for k, t in (("descripcion", "Descripción"), ("superficie_util_m2", "Superficie útil (m²)"), ("pisos", "Pisos"),
                 ("viviendas", "Viviendas")):
        v = e.get(k)
        out.append(f"- **{t}:** {(_num(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) if v is not None else 'no indicado'}")
    return out + [""]


def _recorrido(c: _Ctx) -> list[str]:
    p = c.p
    out = ["### 2.3 Recorrido de la envolvente", "",
           "Criterio del MRT V1.04 (Tablas 50 y 51; ver `recorrido-e-informe.md`): los recintos de las unidades habitacionales "
           "quedan dentro; los semiabiertos o con ventilación permanente, nunca.", ""]
    recintos = p.get("recintos") or []
    if recintos:
        out += ["| Recinto | Tipo | Dentro de la envolvente | Motivo | UH |", "|---|---|---|---|---|"]
        for r in recintos:
            out.append(f"| {r.get('nombre', '—')} | {r.get('tipo', 'vivienda')} | {'sí' if r.get('dentro_envolvente') else 'no'} | "
                       f"{r.get('motivo', '') or '—'} | {r.get('uh', '') or '—'} |")
        exentos = [r.get("nombre", "—") for r in recintos if vmod.exento_a5(r)]
        if exentos:
            out += ["", f"Recintos dentro de la envolvente exentos de A.5: {', '.join(exentos)}. {vmod.CITA_EXENTO_A5}"]
        c.origen.append(("Recorrido de la envolvente y recintos", "datos del proyecto; criterio MRT V1.04 Tablas 50–51 (`mrt-v1-04`)"))
    else:
        c.faltantes.append("Recorrido de la envolvente: recintos dentro y fuera, con su motivo (MRT V1.04 Tabla 50).")
        out.append("Sin recintos declarados.")
    no_calef = [(e, k) for e in (p.get("elementos") or []) for k in ("entretecho_ventilado", "espacio_no_calefaccionado")
                if e.get(k)]
    if no_calef:
        out += ["", "**Espacios fuera de la envolvente que modifican el cálculo** (NCh 853:2021; el elemento verificado es el "
                "que separa el espacio calefaccionado):", ""]
        for e, k in no_calef:
            nombre = e.get("nombre") or NOMBRE.get(e.get("elemento"), e.get("elemento", "elemento"))
            out.append(f"- {nombre}: " + (f"entretecho ventilado ({e[k]}), fuera de la envolvente; se suma su resistencia "
                                          "(Tabla 9)." if k == "entretecho_ventilado" else
                                          "espacio no calefaccionado contiguo, fuera de la envolvente; se suma su "
                                          "resistencia (5.10.3)."))
    planos = p.get("planos") or []
    if planos:
        out += ["", "**Planos o esquemas del recorrido:**", ""]
        base = Path(p.get("_base", "."))
        for pl in planos:
            ruta = base / str(pl.get("archivo", ""))
            out.append(f"- {pl.get('titulo', 'plano')}: `{pl.get('archivo', '')}`" + ("" if ruta.exists() else " (**no encontrado**)"))
            if not ruta.exists():
                c.faltantes.append(f"Plano «{pl.get('titulo', pl.get('archivo', ''))}»: el archivo {pl.get('archivo', '')} no existe.")
    else:
        c.faltantes.append("Recorrido de la envolvente: dibujos o esquemas en planta y corte.")
    return out + [""]


# --------------------------------------------------------------------------------------------- sección 4 (A)
def _elementos(c: _Ctx) -> list[dict]:
    out = []
    for n, e in enumerate(c.p.get("elementos") or [], start=1):
        el = e.get("elemento")
        if el not in NOMBRE_TODOS:
            raise ValueError(f"elemento inválido: {el}")
        out.append({**e, "_id": _archivo(e.get("id") or f"{el}-{n}"), "_nombre": e.get("nombre") or NOMBRE_TODOS[el]})
    return out


def _secciones(e: dict) -> list[dict] | None:
    if e.get("secciones"):
        return e["secciones"]
    if e.get("capas"):
        return [{"fraccion": 1, "capas": e["capas"]}]
    return None


def _exigencia_u(c: _Ctx, z: dict, el: str) -> tuple[float | None, str]:
    planes = _planes_envolvente(z, c.uso)
    limites = [x for x in (limite_pda(x["plan_id"], el) for x in planes) if x]
    nombre = NOMBRE_TODOS[el]
    if limites:
        lim = min(limites, key=lambda x: x["valor"])
        umax, fuente = lim["valor"], lim["fuente"]
        u_4110 = ucheck.exigencia(el, z["zona"], c.uso)
        if u_4110 is not None:
            fuente += f"; Art. 4.1.10, Tabla 1: {_num(u_4110)} (informativo)"
            if u_4110 < umax:
                c.supuestos.append(f"{nombre}: el Art. 4.1.10 ({_num(u_4110)}) es más estricto que el plan ({_num(umax)}). El inc. 2° remite al "
                                   "plan, pero no hay interpretación oficial confirmada: se recomienda usar el valor más estricto o consultar a la DOM.")
        if lim["varias_etapas"]:
            c.supuestos.append(f"{nombre}: el plan tiene varias etapas con límites distintos; se usó el más exigente. "
                               "Confirmar la etapa según la fecha de ingreso.")
        return umax, fuente
    return ucheck.exigencia(el, z["zona"], c.uso), ("DS 15 Tabla 10" if c.uso in ("educacion", "salud") else "DS 15 Tabla 1")


def _desc_seccion(s: dict, base: dict) -> str:
    """Name of a section: its own `nombre`, or the layers where it differs from the main section."""
    if s.get("nombre"):
        return s["nombre"]
    if s is base:
        return "sección principal: " + ", ".join(c.get("nombre", "capa") for c in s["capas"] if c.get("aislante")) if any(
            c.get("aislante") for c in s["capas"]) else "sección principal"
    dif = [c.get("nombre", "capa") for c, b in zip(s["capas"], base["capas"]) if c.get("nombre") != b.get("nombre")]
    return "cambia: " + ", ".join(dif) if dif else "igual a la principal"


def _tabla_capas(calc: dict, secs: list[dict]) -> list[str]:
    """Layers, and for a heterogeneous element the table of sections and the two bounds of Rt (Res. Ex. 1802 num. 3)."""
    rs = calc["Rsi"] + calc["Rse"]
    cab = (f"Capas de interior a exterior (Rsi {_num(calc['Rsi'])}, Rse {_num(calc['Rse'])}; Res. Ex. 1802 Anexo 2; "
           f"método simplificado propio de `u_check.py`)")
    fila = lambda cp: (f"| {cp.get('nombre', '—')} | {_num(cp['e_m'] * 1000 if cp.get('e_m') is not None else None)} | "
                       f"{_num(cp.get('lambda'), 4)} | {_num(_r_capa(cp))} | {_fuente_capa(cp) or 'sin fuente'} |")
    head = ["| Capa | e (mm) | λ (W/mK) | R (m²K/W) | Fuente del dato |", "|---|---:|---:|---:|---|"]
    if len(secs) == 1:
        return [cab + f"; Rt {_num(calc['Rt'])} m²K/W", "", *head, *[fila(cp) for cp in secs[0]["capas"]], ""]
    base = max(secs, key=lambda x: float(x["fraccion"]))
    out = [cab + ".", "", "Elemento heterogéneo: cada capa que tiene madera u otro material entre el aislante abre otro camino "
           "para el calor. Cada combinación es una **sección**, con la fracción de la superficie que ocupa.", "",
           "Capas de la sección principal:", "", *head, *[fila(cp) for cp in base["capas"]], ""]
    otras = {}
    for s in secs:
        for cp, b in zip(s["capas"], base["capas"]):
            if cp.get("nombre") != b.get("nombre"):
                otras[cp.get("nombre")] = cp
    if otras:
        out += ["Capas que reemplazan a las de la sección principal en las demás secciones:", "", *head,
                *[fila(cp) for cp in otras.values()], ""]
    out += ["| Sección | Qué cruza el calor | Fracción | Rt (m²K/W) | U (W/m²K) |", "|---:|---|---:|---:|---:|"]
    for k, s in enumerate(secs, start=1):
        rt = rs + sum(_r_capa(cp) or 0 for cp in s["capas"])
        out.append(f"| {k} | {_desc_seccion(s, base)} | {_num(float(s['fraccion']) * 100, 2)} % | {_num(rt)} | {_num(1 / rt)} |")
    out += ["", f"Cálculo ponderado (Res. Ex. 1802 num. 3; no es un promedio simple de las U):", "",
            f"- Límite superior de Rt, caminos en paralelo: 1 / Σ (fracción / Rt de la sección) = **{_num(calc['limite_superior_Rt'])}** m²K/W.",
            f"- Límite inferior de Rt, capa por capa: cada capa con la conductancia ponderada de sus materiales, más Rsi y Rse = "
            f"**{_num(calc['limite_inferior_Rt'])}** m²K/W.",
            f"- Rt = promedio de los dos límites = **{_num(calc['Rt'])}** m²K/W; error relativo {_num(calc['error_relativo'] * 100, 1)} % "
            f"(máximo 20 %). U = 1 / Rt = **{_num(calc['U'])}** W/m²K.", ""]
    return out


def _seccion_a(c: _Ctx, z: dict) -> list[str]:
    elementos = _elementos(c)
    plan_id = (_planes_envolvente(z, c.uso) or [{}])[0].get("plan_id")
    tabla = ["| Elemento | U proyecto (W/m²K) | U máx. (W/m²K) | Fuente de la exigencia | Estado |", "|---|---:|---:|---|---|"]
    detalle: dict[str, list[str]] = {k: [] for _, k in SUBSECCION_A}
    for e in [x for x in elementos if x["elemento"] in detalle]:
        el, nombre = e["elemento"], e["_nombre"]
        u, avisos, calc = None, [], None
        secs = _secciones(e)
        bloque = [f"**{nombre}**", ""]
        if "u_declarado" in e:
            u = float(e["u_declarado"])
            if not e.get("acreditacion"):
                c.faltantes.append(f"{nombre}: indicar cómo se acredita el U declarado.")
            bloque.append(f"U declarado: {_num(u)} W/m²K.")
            c.origen.append((f"U de {nombre}", "declarado en los datos del proyecto" + (f" ({e['acreditacion']})" if e.get("acreditacion") else "")))
        elif secs:
            secs = ucheck.resolver_capas(secs, el)  # λ de la Tabla G.1 y R de cámaras (NCh 853)
            calc = ucheck.calcular(dict({k: e[k] for k in OPCIONES_U if k in e},
                                        elemento=el, secciones=secs, zona=z["zona"], uso=c.uso))
            u, avisos = calc.get("U_corregido", calc["U"]), [a for a in calc["avisos"] if "zona PDA" not in a]
            for k, s in enumerate(secs, start=1):
                for j, cp in enumerate(s["capas"], start=1):
                    if not _fuente_capa(cp):
                        txt = (f"{nombre}: λ o R sin fuente declarada en {cp.get('nombre', 'capa')} (capa {j}); reemplazar por "
                               "ficha técnica, NCh 853 (visor oficial) o ensayo.")
                        if txt not in c.supuestos:
                            c.supuestos.append(txt)
                    c.origen.append((f"λ/R de «{cp.get('nombre', 'capa')}» ({nombre})", _fuente_capa(cp) or "sin fuente (supuesto)"))
            if e.get("superficie_m2"):
                bloque += [f"Superficie: {_num(float(e['superficie_m2']), 1)} m².", ""]
            if e.get("nota"):
                bloque += [e["nota"], ""]
            bloque += _tabla_capas(calc, secs)
            if "U_corregido" in calc:
                bloque.append(f"Correcciones de la NCh 853:2021 Anexo F: ΔU = {_num(calc['delta_U'], 4)} W/m²K "
                              f"({', '.join(f'{k} {_num(v, 4)}' for k, v in calc['correcciones_anexo_F'].items())}); "
                              f"U corregido = **{_num(calc['U_corregido'])}** W/m²K.")
                bloque.append("")
            if "R100_exigido" in calc:
                bloque.append(f"Vía alternativa R100 (basta cumplir una vía, U o R100; criterio declarado: se toma la sección "
                              f"con menos aislante): aislante {_num(calc['R100_aislante'])} frente a {_num(calc['R100_exigido'])} "
                              f"({calc['fuente_r100']}): {_estado(calc['cumple_r100'])}.")
            ruta = c.svg(f"{e['_id']}-seccion.svg", emod.seccion_svg({"elemento": el, "secciones": secs}, nombre))
            if ruta:
                bloque += ["", f"![Sección de {nombre}]({ruta})"]
        else:
            c.faltantes.append(f"{nombre}: capas o U acreditado.")
            bloque.append("Sin capas ni U declarado.")
        umax, fuente = _exigencia_u(c, z, el)
        cumple = None if u is None or umax is None else u <= umax + 1e-9
        via = (f"Vía declarada: {e['acreditacion']}." if e.get("acreditacion")
               else f"Vía: **por acreditar** ({VIA_PUERTA if el == 'puerta' else VIA_OPACO}).")
        if e.get("acreditacion"):
            fuente += f"; acreditación declarada: {e['acreditacion']}"
        bloque += ["", f"U proyecto {_num(u)} W/m²K; U máx. {_num(umax)} W/m²K ({fuente}). {via} Estado: {_estado(cumple)}.",
                   *[f"- {a}" for a in avisos], ""]
        detalle[el] += bloque
        tabla.append(f"| {nombre} | {_num(u)} | {_num(umax)} | {fuente} | {_estado(cumple)} |")
        c.resumen.append((f"A. {nombre}", _estado(cumple), f"U {_num(u)} / máx. {_num(umax)}"))
        if cumple is False and secs:
            alts = (smod.alternativas_puerta if el == "puerta" else smod.alternativas_opaco)(
                {"elemento": el, "secciones": secs}, z["zona"], c.uso, plan_id)
            c.soluciones += _render_alternativas(f"{nombre} (U {_num(u)} > {_num(umax)})", alts)
    faltan = [NOMBRE[k] for k in NOMBRE if k not in {e["elemento"] for e in elementos}]
    if faltan:
        c.faltantes.append(f"Elementos no entregados: {', '.join(faltan)}.")
    c.origen.append(("U máximo de cada elemento", "DS 15 Tabla 1 o 10 (`ds15-2024`), o la tabla del plan si rige"))
    out = ["## 4. Exigencia A: envolvente", ""] + (tabla if len(tabla) > 2 else
                                                   ["Sin elementos en los datos del proyecto: no se verificó ningún U.", ""])
    if len(tabla) > 2:
        out.append("")
    for titulo, k in SUBSECCION_A:
        out += [f"### {titulo}", ""] + (detalle[k] or ["Sin elementos de este tipo en los datos.", ""])
    out += _a5(c, z) + _a6(c, z, elementos, plan_id)
    return out


def _unidades(p: dict) -> list[dict]:
    if p.get("unidades"):
        return list(p["unidades"])
    v = p.get("ventanas")
    if not v or not v.get("orientaciones"):
        return []
    upvm = v.get("opcion") == "upvm"
    ors = [dict(o, sup_paramentos_upvm_m2=o["sup_paramentos_m2"]) if upvm else dict(o) for o in v["orientaciones"]]
    u_muro = next((o["u_muro"] for o in v["orientaciones"] if "u_muro" in o), None)
    uh = {"id": "UH-1", "exposicion_muros_pct": v.get("exposicion_muros_pct", 100), "orientaciones": ors,
          "ventanas_techumbre": v.get("ventanas_techumbre", [])}
    if u_muro is not None:
        uh["u_muro"] = u_muro
    return [uh]


def _a5(c: _Ctx, z: dict) -> list[str]:
    out = ["### A.5 Ventanas por unidad habitacional", ""]
    uso, zona, p = c.uso, z["zona"], c.p
    v = p.get("ventanas")
    if uso != "residencial":
        if not v:
            c.faltantes.append("Ventanas: U de la ventana (DS 15 Tabla 12).")
            c.resumen.append(("A.5 Ventanas", "**Falta dato**", ""))
            return out + ["Sin ventanas en los datos del proyecto: no se verificaron.", ""]
        umax = u_max_tabla12(zona)
        u = max((float(o["u_ventana"]) for o in v.get("orientaciones", [])), default=v.get("u_ventana"))
        cumple = None if u is None or umax is None else float(u) <= umax + 1e-9
        c.resumen.append(("A.5 Ventanas", _estado(cumple), f"U {_num(u)} / máx. {_num(umax)}"))
        return out + [f"U de ventana {_num(u)} W/m²K frente a U máx. {_num(umax)} (DS 15 Tabla 12): {_estado(cumple)}. "
                      "Este uso no verifica % por orientación ni Upvm.", ""]
    unidades = _unidades(p)
    if not unidades:
        c.faltantes.append("Ventanas: superficies y U por orientación de cada unidad habitacional.")
        c.resumen.append(("A.5 Ventanas", "**Falta dato**", ""))
        return out + ["Sin unidades habitacionales con ventanas en los datos del proyecto: no se verificaron.", ""]
    planes = _planes_envolvente(z, uso)
    plan_id = planes[0]["plan_id"] if planes else None
    for uh in unidades:
        r = vmod.verificar_uh(uh, zona, plan_id)
        out += [f"#### UH {r['uh']}", "", f"Régimen: {'plan (' + r['fuentes'][0] + ')' if r['regimen'] == 'pda' else 'DS 15 (1.A.5)'}; "
                f"vía: {r['via']}.", "", "| Orientación | U ventana | % proyecto | % máx. | Estado |", "|---|---:|---:|---:|---|"]
        for o in r["orientaciones"]:
            if o.get("pct_max") is None and o.get("pct_proyecto") is None:
                continue
            out.append(f"| {o['orientacion']} | {_num(o['u_ventana'])} | {_num(o['pct_proyecto'])} | {_num(o['pct_max'])} | {_estado(o['cumple'])} |")
        for o in r["orientaciones"]:
            alt = o.get("alternativa_upvm")
            if alt:
                out.append(f"- Upvm {o['orientacion']}: {_num(alt['Upvm'])} frente a {_num(alt['Upvm_max'])} (DS 15 Tabla 5): {_estado(alt['cumple'])}.")
        for t in r["techumbre"]:
            out.append(f"- Ventana en techumbre {t['id']}: U {_num(t['u'])} frente a {_num(t['u_max'])} ({t['fuente']}): {_estado(t['cumple'])}.")
        if r["regimen"] == "pda":
            out.append("- Se usó la última etapa del plan. **Revisar con el plan** la etapa que corresponde a la fecha de ingreso.")
            info = r["informativo_ds15"]
            out.append("- Informativo DS 15 (Tabla 3): " + "; ".join(
                f"{o['orientacion']} {_num(o['pct_max'])} %" for o in info["orientaciones"]) + ".")
        out += [f"- {a}" for a in r["avisos"]]
        for f in r["faltantes"]:
            c.faltantes.append(f"UH {r['uh']}: {f}.")
        out.append("")
        c.resumen.append((f"A.5 UH {r['uh']}", _estado(r["cumple"]), f"régimen {r['regimen']}, vía {r['via']}"
                          + ("; **Revisar con el plan**" if r["regimen"] == "pda" else "")))
        originales = {o["orientacion"]: o for o in uh.get("orientaciones", [])}
        for o in r["orientaciones"]:
            if o["cumple"] is False and o["orientacion"] in originales and not (o.get("alternativa_upvm") or {}).get("cumple"):
                alts = smod.alternativas_ventanas(originales[o["orientacion"]], zona, uh.get("u_muro"), plan_id)
                c.soluciones += _render_alternativas(f"Ventanas {o['orientacion']} de la UH {r['uh']} "
                                                     f"({_num(o['pct_proyecto'])} % > {_num(o['pct_max'])} %)", alts)
    c.origen.append(("Superficies y U de ventanas", "datos del proyecto por unidad habitacional; exigencia DS 15 Tablas 3–5 o tabla del plan"))
    return out


def _a6(c: _Ctx, z: dict, elementos: list[dict], plan_id: str | None) -> list[str]:
    out = ["### A.6 Sobrecimiento", ""]
    sobres = [e for e in elementos if e["elemento"] == "sobrecimiento"]
    if not sobres:
        c.faltantes.append("A.6 Sobrecimiento: indicar si existe (con su aislante) o el motivo si no existe (p. ej. casa sobre pilotes).")
        c.resumen.append(("A.6 Sobrecimiento", "**Falta dato**", ""))
        return out + ["Sin sobrecimiento declarado en los datos.", ""]
    for e in sobres:
        entrada = {"zona": z["zona"], "uso": c.uso, "existe": e.get("existe", True), "motivo": e.get("motivo"),
                   "aislante": e.get("aislante"), "plan_id": plan_id if c.uso == "residencial" else None}
        if "r100" in e:
            entrada["r100"] = e["r100"]
        r = ucheck.sobrecimiento(entrada)
        estado = ESTADO_SOBRE[r["estado"]]
        out += [f"**{e['_nombre']}**: {estado}. R100 proyecto {_num(r['r100_proyecto'])}; mínimo {_num(r['r100_min'])} "
                f"({r['fuente_exigencia'] or '—'}). {r['cita']}.", *[f"- {a}" for a in r["avisos"]], ""]
        c.resumen.append(("A.6 Sobrecimiento", estado, f"R100 {_num(r['r100_proyecto'])} / mín. {_num(r['r100_min'])}"))
        if r["estado"] == "falta dato":
            c.faltantes.append("A.6 Sobrecimiento: aislante (e_m y λ) o R100 declarado.")
        if r["estado"] == "no cumple":
            c.soluciones += _render_alternativas("Sobrecimiento", smod.alternativas_sobrecimiento(entrada))
    return out


# --------------------------------------------------------------------------------------------- secciones 5 a 8
def _seccion_b(c: _Ctx, z: dict) -> list[str]:
    out = ["## 5. Exigencia B: condensación", ""]
    if c.uso == "hotel":
        c.resumen.append(("B, C y D", "Exento", "DS 15 num. 1.B, 1.C y 1.D"))
        return out + ["Exento: los hoteles no verifican condensación (DS 15; `vias-acreditacion.md` §2).", ""]
    out += ["Cálculo de apoyo en un momento único, con las condiciones de la Res. Ex. 1802 (interior 19 °C y 75 %, clima del "
            "Anexo 1, Rsi/Rse del Anexo 2) y el método de la planilla MINVU. La exigencia se acredita con la planilla MINVU "
            "«Análisis higrotérmico» o una memoria de cálculo (DS 15 num. 1.B; Res. Ex. 1802).", ""]
    elementos = [e for e in _elementos(c) if e["elemento"] in NOMBRE]
    riesgos, sin_calculo = [], []
    for el in ("techumbre", "muro", "piso_ventilado"):
        grupo = [e for e in elementos if e["elemento"] == el]
        if not grupo:
            continue
        out += [f"#### B: {NOMBRE[el]}", ""]
        for e in grupo:
            secs = _secciones(e)
            if not secs:
                c.faltantes.append(f"B: {e['_nombre']}: sin capas (con μ) no se calcula la condensación.")
                sin_calculo.append(e["_nombre"])
                out += [f"**{e['_nombre']}**: sin capas declaradas; no se calcula.", ""]
                continue
            el_dict = {"elemento": el, "secciones": secs}
            r = cmod.calcular(el_dict, comuna=z["comuna"], zona=z["zona"], uso=c.uso, mobiliario=bool(e.get("mobiliario")))
            for f in r["faltantes"]:
                c.faltantes.append(f"B: {e['_nombre']}: {f}.")
            for s in secs:
                for cp in s["capas"]:
                    if ("mu" in cp or "sd_m" in cp) and not cp.get("fuente_mu"):
                        c.supuestos.append(f"{e['_nombre']}: μ o Sd sin fuente declarada en {cp.get('nombre', 'capa')}.")
                    if "mu" in cp or "sd_m" in cp:
                        c.origen.append((f"μ/Sd de «{cp.get('nombre', 'capa')}» ({e['_nombre']})", cp.get("fuente_mu") or "sin fuente (supuesto)"))
            out.append(f"**{e['_nombre']}**" + (f" (excepciones Res. Ex. 1802 num. 1.3: {', '.join(r['excepciones_aplicadas'])})"
                                                 if r["excepciones_aplicadas"] else ""))
            out.append("")
            for letra in ("A", "B"):
                sec = r["secciones"].get(letra)
                if not sec:
                    continue
                sup = sec["superficial"]
                out.append(f"- Sección {letra}: Rt {_num(sec['Rt'])} m²K/W; θsi {_num(sup['theta_si'])} °C; φsi {_num(sup['phi_si_pct'])} % "
                           f"frente a {_num(r['phi_crit_pct'])} %: superficial {'**con riesgo**' if sup['riesgo'] else 'sin riesgo'}.")
                it = sec["intersticial"]
                if it is None:
                    out.append(f"- Sección {letra}: intersticial **falta dato** (μ o Sd de alguna capa).")
                elif it.get("exceptuado"):
                    out.append(f"- Sección {letra}: intersticial exceptuado (Res. Ex. 1802 num. 1.3).")
                else:
                    out += ["", "| Interfaz (desde el exterior) | Capa | θ (°C) | psat (Pa) | pv (Pa) | Condensa |", "|---:|---|---:|---:|---:|---|"]
                    out += [f"| {i['posicion']} | {i['capa']} | {_num(i['theta'])} | {_num(i['psat'])} | {_num(i['pv'])} | "
                            f"{'**sí**' if i['condensa'] else 'no'} |" for i in it["interfaces"]]
                    out += ["", f"- Sección {letra}: intersticial {'**con riesgo**' if it['riesgo'] else 'sin riesgo'}."]
            otras = [t for t in r.get("todas_las_secciones", [])
                     if t["riesgo_superficial"] or t["riesgo_intersticial"] or t["riesgo_subcapas"]]
            if len(r.get("todas_las_secciones", [])) > 2 or otras:
                out += ["", "- Todas las secciones (NCh 1973:2014 5.1 y 6.1; capas gruesas en subcapas de R ≤ 0,25, 6.4.1): " +
                        ("; ".join(f"sección {t['indice']} (Rt {_num(t['Rt'])}) con riesgo" + (" dentro de una capa" if t["riesgo_subcapas"] and not t["riesgo_intersticial"] else "")
                                   for t in otras) if otras else "ninguna con riesgo") + "."]
            ruta = c.svg(f"{e['_id']}-glaser.svg", emod.glaser_svg(r, "A", elemento=el_dict))
            if ruta:
                out += ["", f"![Glaser de {e['_nombre']}]({ruta})"]
            out += [""] + [f"- {a}" for a in r["avisos"]] + [""]
            riesgos.append(True if r.get("riesgo_todas_secciones") is True else r["riesgo"])
    if not elementos:
        c.faltantes.append("B: capas de techumbre, muros y piso ventilado (con μ) para el cálculo de condensación.")
        out += ["Sin elementos opacos en los datos.", ""]
    c.origen.append(("Condiciones de condensación", "Res. Ex. 1802 num. 1.1–1.3, Anexos 1 y 2 (`res-ex-1802-2025`)"))
    apoyo = ("cálculo de apoyo con riesgo" if any(x is True for x in riesgos) else
             "cálculo de apoyo con datos faltantes" if (any(x is None for x in riesgos) or sin_calculo or not riesgos)
             else "cálculo de apoyo sin riesgo")
    c.resumen.append(("B. Condensación", "Por acreditar", f"{apoyo}; planilla MINVU o memoria NCh 1973 + Res. Ex. 1802"))
    return out


def _seccion_c(c: _Ctx, z: dict) -> list[str]:
    out = ["## 6. Exigencia C: infiltración y permeabilidad", ""]
    if c.uso == "hotel":
        return out + ["Exento: los hoteles no verifican infiltración ni permeabilidad (DS 15).", ""]
    filas = [x for x in chk.checklist(c.p).splitlines() if x.startswith("| C |")]
    out += ["Exigencia declarativa (no se calcula): se acredita con los documentos de la tabla.", "",
            "| Ex. | Qué | Vía / documento | Elabora · firma | Etapa |", "|---|---|---|---|---|", *filas, ""]
    if _planes_envolvente(z, c.uso):
        out += ["> [!WARNING] Esta tabla describe el régimen general del DS 15. En vivienda con plan, las muestras de infiltración, "
                "los sellos y las condiciones de condensación son **las del plan**: revísalas con `scripts/pda.py`.", ""]
    c.resumen += [("C. Infiltración", "Por acreditar", "Ensayo NCh 3295 en obra terminada, para la recepción"),
                  ("C. Permeabilidad", "Por acreditar", "Ensayo NCh 3296/3297 o LOSCAT")]
    return out


def _seccion_d(c: _Ctx, z: dict | None = None) -> list[str]:
    out = ["## 7. Exigencia D: ventilación", ""]
    if c.uso == "hotel":
        return out + ["Exento (DS 15).", ""]
    if c.uso == "salud":
        c.resumen.append(("D. Ventilación", "Eximida", "DS 15 num. 2.D"))
        return out + ["Eximida: los recintos de salud no verifican la exigencia D (DS 15 num. 2.D).", ""]
    via = ("Vía: informe de cumplimiento de la tasa, que puede apoyarse en la planilla oficial MINVU de ventilación. Elabora "
           "un profesional (p. ej. ingeniero mecánico) y lo suscribe el arquitecto.")
    for x in (_planes_envolvente(z, c.uso) if z else []):
        vp = pmod.ventilacion_plan(x["plan_id"])
        if vp:
            pts = f", con al menos {vp['puntos_extraccion_min']} puntos de extracción" if vp["puntos_extraccion_min"] else ""
            out += [f"> [!IMPORTANT] {x['nombre']} ({x['decreto']}, {vp['articulo']}): además de los caudales de la NCh, el plan "
                    f"exige extracción mecánica en baños y cocina con higrostato{pts}; {vp['entradas_aire_texto']}.", ""]
            c.origen.append((f"Ventilación del plan {x['nombre']}", f"`{x['plan_id']}` (data/pda_ventilacion.csv)"))
    datos = c.p.get("ventilacion")
    if not datos:
        c.resumen.append(("D. Ventilación", "Por acreditar", "Informe de tasa"))
        c.faltantes.append("D: datos de ventilación (clave `ventilacion`) para el cálculo de apoyo con `ventilacion.py`.")
        return out + ["Sin datos de ventilación: no se calculó. La tasa se calcula con `scripts/ventilacion.py` "
                      "(NCh 3309:2022 en vivienda, NCh 3308:2024 en educación; edición exigible en `normas-nch.md`). " + via, ""]
    import ventilacion as vent  # solo aquí: el informe no lo necesita si no hay datos de ventilación
    try:
        if c.uso == "educacion":
            r = vent.verificar_educacion(datos)
            out += _d_educacion(c, r)
        else:
            d = dict(datos)
            if "superficie_util_m2" not in d and (c.p.get("edificacion") or {}).get("superficie_util_m2"):
                d["superficie_util_m2"] = c.p["edificacion"]["superficie_util_m2"]
                c.supuestos.append("D: superficie útil de ventilación = la de la edificación.")
            r = vent.verificar(d)
            out += _d_vivienda(c, r)
    except (KeyError, ValueError) as ex:
        c.faltantes.append(f"D: datos de ventilación incompletos o inválidos ({ex}).")
        c.resumen.append(("D. Ventilación", "Por acreditar", "datos de ventilación incompletos"))
        return out + [f"No se pudo calcular la ventilación: {ex}. " + via, ""]
    c.origen.append(("Valores de ventilación", "NCh 3309:2022 o NCh 3308:2024 (tablas propias con su cláusula, "
                     "`data/nch33*.csv`) y planilla MINVU V3.1 para el reparto por recinto"))
    return out + [via, ""]


def _d_vivienda(c: _Ctx, r: dict) -> list[str]:
    g = r["ventilacion_general"]
    out = ["Cálculo de apoyo con `ventilacion.py` (NCh 3309:2022; reparto por recinto con el criterio de la planilla MINVU).", "",
           f"- Tasa total de la vivienda: **{_num(r['caudal_vivienda_ls'], 2)} l/s** ({r['caudal_vivienda_m3h']} m³/h), con "
           f"{_num(r['superficie_util_m2'], 2)} m² y {r['dormitorios']} dormitorios (4.1.1); la planilla MINVU la redondea a "
           f"{_num(r['caudal_planilla_ls'], 0)} l/s.",
           f"- Sistema general ({g.get('tipo') or 'sin declarar'}): " + (
               f"proyectado {_num(g['proyectado_ls'], 2)} l/s frente a {_num(g['exigido_ls'], 2)} l/s, "
               f"{'con' if g['mecanica'] else 'sin'} componente mecánico: {_estado(g['cumple'])}." if "cumple" in g
               else "sin declarar."), ""]
    out += ["| Extracción local | Cantidad | Mínimo (l/s) | Mínimo (m³/h) | Proyectado (m³/h) | Estado | Fuente |",
            "|---|---:|---:|---:|---:|---|---|"]
    out += [f"| {x['recinto']} | {x['cantidad']} | {_num(x['requerido_ls'], 2)} | {x['requerido_m3h']} | "
            f"{_num(x.get('proyectado_m3h'), 0)} | {_estado(x.get('cumple'))} | {x['fuente']} |" for x in r["extraccion"]]
    out += ["", "| Ingreso de aire (criterio DITEC, planilla) | Cantidad | Caudal (l/s c/u) | Abertura mín. (cm²) | Proyectada (cm²) | Estado |",
            "|---|---:|---:|---:|---:|---|"]
    out += [f"| {x['recinto']} | {x['cantidad']} | {_num(x['caudal_ls'], 2)} | {x['abertura_min_cm2']} | "
            f"{_num(x.get('abertura_proyectada_cm2'), 1)} | {_estado(x.get('cumple'))} |" for x in r["ingresos"]]
    if r.get("aberturas_operables"):
        out += ["", "| Abertura operable | Tipo | Superficie (m²) | Mínimo (m²) | Proyectada (m²) | Estado |", "|---|---|---:|---:|---:|---|"]
        out += [f"| {x['nombre']} | {x['tipo']} | {_num(x['superficie_m2'], 2)} | {_num(x['abertura_min_m2'], 2)} | "
                f"{_num(x.get('abertura_operable_m2'), 2)} | {_estado(x.get('cumple'))} |" for x in r["aberturas_operables"]]
    if r.get("combustion"):
        cb = r["combustion"]
        out += ["", f"- Aparatos de combustión: los dos extractores mayores suman {_num(cb.get('dos_mayores_ls'), 2)} l/s frente a "
                f"un máximo de {_num(cb['maximo_ls'], 2)} l/s (6.4.2): {_estado(cb.get('cumple'))}."]
    out += ["", *[f"- {a}" for a in r["advertencias"]], ""]
    c.resumen.append(("D. Ventilación", _estado(r["cumple"]) if r["cumple"] is not None else "Por acreditar",
                      f"cálculo de apoyo NCh 3309: {_num(r['caudal_vivienda_ls'], 1)} l/s; se acredita con el informe de tasa"))
    return out


def _d_educacion(c: _Ctx, r: dict) -> list[str]:
    out = ["Cálculo de apoyo con `ventilacion.py --educacion` (NCh 3308:2024, procedimiento de tasa 6.2).", "",
           "| Recinto | Uso (Tabla 2) | Sup. (m²) | Personas | Rp (l/s·p) | Ra (l/s·m²) | Ez | Voz (l/s) |",
           "|---|---|---:|---:|---:|---:|---:|---:|"]
    for x in r["recintos"]:
        out.append(f"| {x['nombre'] or '—'} | {x.get('categoria', '—')} | {_num(x['superficie_m2'], 1)} | {_num(x.get('personas'), 1)} | "
                   f"{_num(x.get('rp_ls_persona'), 2)} | {_num(x.get('ra_ls_m2'), 2)} | {_num(x.get('ez'), 2)} | {_num(x.get('voz_ls'), 1)} |")
    out += ["", f"- Aire exterior del sistema ({r['sistema']}): **{_num(r['vot_ls'], 1)} l/s** ({r['fuente_vot']})."]
    for x in r["recintos"]:
        if x.get("extraccion"):
            e = x["extraccion"]
            out.append(f"- Extracción de {x['nombre'] or 'recinto'} ({e['categoria']}): mínimo {_num(e['requerido_ls'], 1)} l/s"
                       + (f", proyectado {_num(e['proyectado_ls'], 1)}: {_estado(e['cumple'])}" if "cumple" in e else "")
                       + (f". {e['aviso']}" if e.get("aviso") else "") + f" ({e['fuente']}).")
        if x.get("ventilacion_natural"):
            vn = x["ventilacion_natural"]
            out.append(f"- Ventilación natural de {x['nombre'] or 'recinto'}: profundidad {_num(vn['profundidad_m'], 1)} m frente a "
                       f"{_num(vn['maximo_m'], 1)} m ({vn['fuente']}): {_estado(vn['cumple'])}.")
    for f in r["pendientes"]:
        c.faltantes.append(f"D: {f}.")
    c.supuestos += [f"D: {a}" for a in r["avisos"]]
    out += ["", *[f"- {a}" for a in r["advertencias"]], ""]
    c.resumen.append(("D. Ventilación", "Por acreditar",
                      f"cálculo de apoyo NCh 3308: {_num(r['vot_ls'], 1)} l/s de aire exterior; se acredita con el informe de tasa"))
    return out


def _render_alternativas(titulo: str, alts: list[dict]) -> list[str]:
    if not alts:
        return []
    out = [f"**{titulo}**", ""]
    for a in alts:
        estado = "cumple" if a["cumple"] is True else ("no cumple" if a["cumple"] is False else "falta dato")
        extra = f" Falta: {a['faltante']}." if a.get("faltante") else ""
        out.append(f"- {a['descripcion']}: **{estado}**. Vía: {a['via']}. Ejecuta: {a['ejecuta']}. Cita: {a['cita']}.{extra}")
    return out + [""]


# --------------------------------------------------------------------------------------------- 9 a 11 y armado
def _resumen(c: _Ctx, sin_zona: bool = False) -> list[str]:
    out = ["## 9. Resumen, supuestos y datos faltantes", ""]
    if sin_zona:
        out += [f"No se verificó la envolvente porque **{SIN_ZONA}**. Este informe **no declara que el proyecto cumpla**.", ""]
    else:
        out += ["Estado de cada verificación. Este informe **no declara que el proyecto cumpla**: las exigencias "
                "pendientes se acreditan con los documentos indicados en cada sección.", "",
                "| Verificación | Estado | Detalle |", "|---|---|---|", *[f"| {a} | {b} | {d} |" for a, b, d in c.resumen], ""]
    out += ["**Supuestos:**", "", *[f"- {x}" for x in c.supuestos], "", "**Datos faltantes:**", ""]
    out += [f"- {x}" for x in dict.fromkeys(c.faltantes)] or ["- Ninguno en lo que este borrador verifica."]
    out += ["", "**A revisar siempre:** vigencia de la ficha LOSCAT a la fecha del permiso (la mayoría de la E14 vence en diciembre de 2026) "
            "y registros vigentes DS 10 y DS 135.", ""]
    return out


def _origen(c: _Ctx) -> list[str]:
    out = ["## 10. Origen de los datos", "", "| Dato | Origen |", "|---|---|"]
    out += [f"| {a} | {b} |" for a, b in dict.fromkeys(c.origen + [("Datos del proyecto", "archivo entregado por el usuario")])]
    return out + [""]


def cierre(sin_zona: bool = False) -> list[str]:
    nota = [f"Como {SIN_ZONA}, este borrador no verifica la envolvente: indicar la altitud o el meridiano del terreno.", ""] if sin_zona else []
    return ["## 11. Límites y fuentes oficiales", "", *nota,
            "Orientación técnica para apoyar el trabajo profesional. La responsabilidad de los cálculos y de lo que se presente a la DOM es de quien los firma. "
            "Las normas NCh son propiedad del INN y este informe no reproduce su contenido. Estructura según el formato propuesto "
            "por el MRT V1.04 (Tabla 52).", "",
            *[f"- {t}: {u}" for t, u in FUENTES], ""]


def _generar(p: dict, hoy: dt.date | None, carpeta: Path | None) -> str:
    hoy = hoy or dt.date.today()
    if p.get("uso") not in chk.TABLAS:
        raise ValueError("uso debe ser residencial, hotel, educacion o salud")
    if not p.get("comuna") or not p.get("nombre"):
        raise ValueError("faltan datos obligatorios: nombre y comuna")
    c = _Ctx(p, hoy, carpeta)
    _elementos(c)  # valida los elementos antes de todo
    ingreso = p.get("fecha_ingreso")
    if ingreso is None:
        c.supuestos.append(f"Permiso ingresado desde el {VIGENCIA_DS15:%d-%m-%Y}, cuando rige el DS 15 (OGUC Art. 1.1.3).")
    elif dt.date.fromisoformat(str(ingreso)) < VIGENCIA_DS15:
        c.supuestos.append("El ingreso es anterior al 28-11-2025: podría regir el texto anterior del 4.1.10. Este informe aplica el DS 15 solo como referencia.")
    z = zmod.zona(p["comuna"], p.get("altitud"), p.get("lon_oeste"))
    cab = [f"# Informe de cumplimiento Art. 4.1.10 OGUC: {p['nombre']}", "",
           "> [!WARNING] Borrador de trabajo generado con la skill rt-chile. **No es una memoria de cálculo, no se firma** y no "
           "reemplaza al profesional competente, al arquitecto, al laboratorio DS 10, al consultor DS 135 ni a la DOM. "
           "Verifica cada exigencia en las fuentes oficiales de la sección 11 antes de usarla.", ""]
    portada = _portada(c, z)
    descripcion = ["## 2. Descripción del proyecto", ""] + _uso_emplazamiento(c, z)
    if z["estado"] != "determinada":
        c.faltantes.append("Altitud o meridiano del terreno para determinar la zona térmica.")
        descripcion = descripcion[:2] + [f"No se puede verificar la envolvente: **{SIN_ZONA}**.", ""] + descripcion[2:]
        return "\n".join(cab + portada + descripcion + _resumen(c, sin_zona=True) + cierre(sin_zona=True))
    descripcion += _edificacion(c) + _recorrido(c)
    metodologia = ["## 3. Metodología", "",
                   "Planillas y herramientas usadas (scripts de la skill rt-chile, algoritmos propios que no reproducen normas NCh):", "",
                   "- `zona.py` y `pda.py`: zona térmica, provincia y plan de descontaminación por comuna.",
                   "- `u_check.py`: U por resistencias en serie (método simplificado; límites superior e inferior en soluciones heterogéneas, "
                   "Res. Ex. 1802 num. 3), vía R100 y sobrecimiento.",
                   "- `ventanas.py`: A.5 por unidad habitacional (tabla del plan, OGT, Tabla 3, Upvm y ventanas en techumbre).",
                   "- `condensacion.py`: condensación superficial e intersticial en un momento único (Res. Ex. 1802), con el método de la "
                   "planilla MINVU «Análisis higrotérmico» (paridad comprobada con la planilla v2026.07.13).",
                   "- `soluciones.py`: aislante mínimo y alternativas recalculadas; `esquemas.py`: secciones y diagramas de Glaser.",
                   "- `ventilacion.py`: tasa de ventilación (NCh 3309:2022 en vivienda; NCh 3308:2024 en educación).",
                   "- `checklist.py`: exigencias C y documentos.", "",
                   "Las λ las entrega el usuario con su fuente o salen de la Tabla G.1 de la NCh 853 (capa con `material`); las μ las entrega el usuario; lo que no tiene fuente se declara como supuesto (sección 9).", ""]
    a = _seccion_a(c, z)
    b, cc, d = _seccion_b(c, z), _seccion_c(c, z), _seccion_d(c, z)
    sol = ["## 8. Soluciones para lo que no cumple", ""] + (c.soluciones or ["No hay incumplimientos calculados que requieran alternativas.", ""])
    return "\n".join(cab + portada + descripcion + metodologia + a + b + cc + d + sol + _resumen(c) + _origen(c) + cierre())


def generar(p: dict, hoy: dt.date | None = None) -> str:
    """Informe en Markdown (sin escribir archivos)."""
    return _generar(p, hoy, None)


def generar_carpeta(p: dict, carpeta, hoy: dt.date | None = None) -> Path:
    """Escribe <carpeta>/informe.md y <carpeta>/esquemas/<id>-seccion.svg y <id>-glaser.svg, enlazados desde el informe."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    texto = _generar(p, hoy, carpeta)
    destino = carpeta / "informe.md"
    destino.write_text(texto, encoding="utf-8")
    return destino


def main() -> None:
    ap = argparse.ArgumentParser(description="Borrador de informe de cumplimiento del Art. 4.1.10")
    ap.add_argument("proyecto", help="archivo .yaml o .json")
    ap.add_argument("--salida", help="archivo Markdown, o carpeta (directorio existente o ruta terminada en /) para informe.md + SVG")
    args = ap.parse_args()
    p = chk._load(args.proyecto)
    p.setdefault("_base", str(Path(args.proyecto).resolve().parent))
    if args.salida and (Path(args.salida).is_dir() or args.salida.endswith("/")):
        generar_carpeta(p, args.salida)
    elif args.salida:
        Path(args.salida).write_text(generar(p), encoding="utf-8")
    else:
        print(generar(p))


if __name__ == "__main__":
    main()
