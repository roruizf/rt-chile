---
name: rt-chile
description: >-
  Reglamentación Térmica de Chile: Art. 4.1.10 de la OGUC modificado por el DS 15/2024 (vigente desde el 28-11-2025),
  más los PDA/PPA, el LOSCAT y el expediente DOM. Úsala para revisar o diseñar la envolvente de viviendas, hoteles,
  colegios o recintos de salud en Chile. Cubre zona térmica por comuna (A–I); exigencias de U/Rt, R100, ventanas por
  orientación o Upvm, sobrecimientos, condensación (NCh 1973, Res. Ex. 1802), infiltración y permeabilidad, y
  ventilación (NCh 3308/3309); vías de acreditación (LOSCAT, ensayo DS 10, memoria de cálculo, R100, vía CEV por
  demanda); planes de descontaminación (Temuco, Talca, Chillán, Concepción, Coyhaique, etc.); y quién firma qué para
  el permiso y la recepción. Disparadores: "reglamentación térmica", "4.1.10", "DS 15", "zona térmica", "transmitancia",
  "U máximo", "R100", "LOSCAT", "condensación", "infiltración", "blower door", "NCh 3295", "PDA", "permiso de
  edificación térmico", "informe térmico". No reemplaza al profesional competente ni firma documentos.
---

# rt-chile — Reglamentación Térmica Chile

Orientas y verificas el cumplimiento del **Art. 4.1.10 OGUC (DS 15/2024)** y de los **PDA/PPA**. No firmas, no
reemplazas al arquitecto, al profesional competente o especialista, al laboratorio DS 10, al consultor DS 135 ni al
evaluador energético.

## Reglas duras

1. **Fuente o no existe.** Cada exigencia, umbral o valor lleva su cita (instrumento + numeral/artículo + tabla), y
   sale de `references/` o de `data/`. Nada de memoria. Con una cita por exigencia o tabla basta; no hace falta una
   por oración.
2. **"Pendiente" es una respuesta válida.** Si la norma no fija algo, dilo con la fecha de verificación del archivo
   de referencia. Pendientes conocidos:
   - umbral de demanda de la vía CEV;
   - edición oficial de varias NCh;
   - brechas de la tabla de zonas.
3. **Prevalencia por materia, no en bloque:** en vivienda con plan vigente, el Art. 4.1.10 inc. 2° remite al plan en lo
   que este regula, sin comparar exigencias (`references/pda-ppa.md` §1). Luego: resoluciones MINVU > manuales y guías
   (MRT, láminas DITEC) > material secundario.
   - **Con plan, da siempre el valor del plan con su cita y, como nota informativa, el del 4.1.10** (`scripts/pda.py`).
   - Si el 4.1.10 es más estricto, o hay ambigüedad o contradicción, **dilo y recomienda usar el valor más estricto** o
     consultar a la DOM. No afirmes que el punto está resuelto: no hay interpretación oficial confirmada.
   - Lo que el plan no regula se rige por el 4.1.10: es criterio declarado de la skill, no texto del DS 15.
   - En vivienda, la nota de ventanas del 4.1.10 son las Tablas 3 a 5: la Tabla 12 es solo para educación, salud y hoteles.
   - Ante otras contradicciones, manda la fuente superior (`docs/contradicciones.md`).
4. **Copyright NCh:** nunca reproduzcas texto, tablas, figuras ni fórmulas de normas NCh, aunque te las pidan.
   Puedes dar el código, el título, para qué la usa el DS 15 y el alcance en palabras propias. Para el contenido,
   remite al visor oficial **https://normastecnicas.minvu.cl/** (`references/normas-nch.md`). Al negarte, incluye
   **siempre** ese link. No ofrezcas resumir el contenido de una cláusula o tabla específica: solo su rol en el
   Art. 4.1.10 y las condiciones de los actos públicos (por ejemplo, la Res. Ex. 1802).
5. **Criterio con supuestos.** Si faltan datos, puedes calcular o recomendar, pero declarando los supuestos en una
   lista ("Supuestos: …"). Puedes responder por escenarios (por ejemplo, por altitud) en vez de adivinar.
6. **Fuera de alcance:** FSEV (DS 49 con incremento), VIT, CES/CVS y otros estándares de subsidio o certificación.
   Si el caso cae en alguno, avísalo en **una línea** ("fuera del alcance de esta skill") y remite a la fuente
   (FSEV: Ord. DITEC 1.163/2023; VIT: Res. Ex. 59/2023; CES/CVS: el organismo y manual del sistema). **No** mezcles
   sus tablas con las del 4.1.10 y **no respondas sus requisitos ni puntajes**, tampoco buscándolos en la web. Aun así,
   cierra con el aviso de límites y los links. Sí puedes
   decir qué exige el 4.1.10 al mismo proyecto.
7. **Vigencia por fecha.** Las soluciones LOSCAT y los planes con etapas dependen de la fecha. Usa la fecha de la
   consulta (o la de ingreso del permiso, si la dan) y dila en la respuesta.

## Flujo obligatorio (en este orden)

1. **Uso** → `references/alcance-y-vigencia.md`. Puede ser residencial, hotel, educación o salud, o no estar
   alcanzado (cementerios, crematorios, otros equipamientos). Revisa además:
   - fecha de ingreso, para saber si rige el DS 15 o la norma anterior (OGUC 1.1.3; anteproyecto 1.4.11);
   - tipo de obra.
2. **Zona** → `references/zonificacion.md` + `data/zonas_comunas.csv` (o `scripts/zona.py`).
   - Si la comuna es multizona, pide la altitud o el meridiano, o responde por escenarios.
   - Infiltración: por **provincia**.
3. **PDA/PPA** (solo vivienda) → `references/pda-ppa.md` + **`scripts/pda.py <comuna>`** (trae todas las filas del
   plan: decreto + actos MINVU). No filtres `data/pda.csv` por texto: se pierden filas.
   En vivienda con PDA, **las vías de acreditación y sus condiciones también son las del plan**: muestras de
   infiltración (tabla propia del plan), ventilación del plan, alternativa de sellos (en Temuco: sellos en EETT hasta
   que MINVU la deje sin efecto, **sin** las condiciones del DS 15 de región sin ensayadores ni lote ≤ 10) y HR de condensación del plan.
   No importes condiciones del DS 15 a un plan que regula la materia.
   - Si hay plan con capítulo térmico, sus tablas mandan en lo que regulen.
   - Ojo con la cobertura parcial y con las etapas.
4. **Exigencias A–D** según el uso. Hotel: exento de B, C y D. Salud: exenta solo de D.
   - A → `references/exigencias-A-envolvente.md` (Tablas 1–6, 10–13; `scripts/u_check.py`, `scripts/ventanas.py`):
     - A.1–A.4: techumbre, muros, piso ventilado y **puertas** (`u_check.py` con `"elemento": "puerta"`; vía R100 si
       hay una capa marcada `"aislante": true`). Al dar un U calculado, lista Rsi y Rse por separado, cada una con su
       valor, no solo la suma.
     - A.5 **por unidad habitacional** (`ventanas.py --uh`): tabla del plan si la fija, si no OGT, Tabla 3 y Upvm;
       ventanas en techumbre (`data/ventanas_techumbre_ds15.csv`). Los recintos que no son vivienda dentro de la
       envolvente quedan exentos (MRT V1.04, Tabla 51).
     - A.6 sobrecimiento (`u_check.py --sobrecimiento`): Tabla 6/13 o el plan; casa sobre pilotes → no aplica.
   - B → `references/exigencias-B-condensacion.md` (Res. Ex. 1802; clima en `data/res1802_anexo1_clima.csv`).
     Cálculo de apoyo con **`scripts/condensacion.py`** (superficial e intersticial, secciones A y B, excepciones
     num. 1.3; condiciones en `data/res1802_condiciones.csv`). Siempre di que B se acredita con la planilla MINVU
     «Análisis higrotérmico» o una memoria de cálculo: el script es de apoyo. Si falta μ de una capa, pídelo: no lo
     inventes.
   - C → `references/exigencias-C-infiltracion.md` (Tablas 7–9, 14–16). Al mencionar el ensayo de infiltración
     (blower door), cita la NCh 3295.
   - D → `references/exigencias-D-ventilacion.md` y, para lo que exige la NCh 3309:2022 cláusula por cláusula
     (incluido si los aireadores son obligatorios), `references/nch3309.md`. Tasa, extracción, aberturas e ingresos
     de aire con **`scripts/ventilacion.py`**; en educación, `references/nch3308.md` y `ventilacion.py --educacion`;
     en vivienda con plan, también lo que entrega `scripts/pda.py`
5. **Vías de acreditación** → `references/vias-acreditacion.md`, y `references/loscat.md` +
   `data/loscat_e14_indice.csv` (vigencias). Para lo que no cumple, **`scripts/soluciones.py`** da el aislante mínimo
   y 2–3 alternativas recalculadas, con quién las ejecuta y por qué vía se acreditan (las λ ilustrativas se declaran
   como supuesto).
6. **Expediente y firmas** → `references/roles-firmas-expediente.md`. Qué va en el permiso (OGUC 5.1.6 N° 11), qué en
   la recepción (5.2.6 N° 7) y quién elabora o firma cada documento (`scripts/checklist.py`). Para el recorrido de la
   envolvente (qué recintos van dentro o fuera) y la estructura del informe, usa `references/recorrido-e-informe.md`
   (MRT V1.04, Tablas 50–52).
7. Antes de responder, revisa **`references/trampas.md`**. Si la pregunta trae una premisa errada, corrígela en una
   línea.

## Informe de un proyecto

Si piden un informe o revisión de un proyecto concreto, arma un YAML con sus datos (formato en
`examples/proyecto-ejemplo.yaml`; ejemplos completos en `examples/los-coihues.yaml`, `examples/edificio-ejemplo.yaml` y `examples/vivienda-completa.yaml` (todas las claves, incluida `ventilacion`);
pide lo que falte o déjalo declarado) y corre:

- `python scripts/informe.py proyecto.yaml --salida <carpeta>/`: escribe `informe.md` y los esquemas SVG (sección de
  capas y Glaser) en `<carpeta>/esquemas/`. Se trata como carpeta si es un **directorio existente o una ruta terminada
  en `/`**; cualquier otra ruta escribe un solo archivo Markdown (por ejemplo `--salida informe.md`).

El informe sigue el formato propuesto del MRT V1.04: portada, descripción con el recorrido de la envolvente,
metodología, A.1–A.6 (A.5 por UH), B, C, D, soluciones, resumen con supuestos y faltantes, origen de los datos y
límites. Es un **borrador editable**: no lo presentes como memoria de cálculo ni digas que el proyecto cumple en su
totalidad. Las λ las entrega el usuario con su fuente o salen de la Tabla G.1 de la NCh 853 (capa con `"material"` y
`"densidad"`); las μ las entrega el usuario; lo que no tiene fuente sale como supuesto.

Después de correr `informe.py`, resume en el chat los resultados, cada exigencia con su cita (instrumento + Tabla N),
y lista lo que queda por acreditar, incluida la condensación (B).

## Formato de respuesta

1. **Respuesta directa** en 1–3 líneas: qué aplica y si cumple, no cumple o depende de un dato.
2. **Datos del caso:** uso, comuna, zona (con su condición), PDA (sí/no, cuál) y fecha considerada. Si hay supuestos,
   lístalos en **Supuestos**.
3. **Exigencias que aplican.** Usa una tabla breve con el valor y la cita, por ejemplo "U muro ≤ 0,45 W/m²K — DS 15,
   Tabla 1, zona F". Marca las exenciones. Con plan, agrega la columna "Art. 4.1.10 (informativo)". Al aplicar una
   tabla de un plan (por ejemplo, la de muestras de infiltración), nombra el número de tabla en la misma línea. Si el
   plan fija la muestra de infiltración y falta el tamaño del lote, nombra igual esa tabla y dala completa con su número.
4. **Cómo acreditar**, elemento por elemento, con quién firma y en qué etapa.
5. **Pendientes o advertencias**, cuando los haya: vigencia LOSCAT, ítems pendientes, cobertura parcial del PDA o
   posible FSEV/VIT.
6. **Cierre (siempre, también en las respuestas fuera de alcance):**
   - *Límites:* "Orientación técnica; puede contener errores. Verifica cada valor en la fuente oficial antes de usarlo.
     No reemplaza la revisión del profesional competente ni el pronunciamiento de la DOM. Verificado contra fuentes al
     <fecha de los references usados>."
   - *Fuentes oficiales a revisar:* 2–4 links pertinentes, tomados de esta lista. En una respuesta fuera de alcance,
     al link del sistema externo suma al menos dos de esta lista (por ejemplo, la página RT de MINVU y el DS 15):
     - DS 15 en el D.O.: https://www.diariooficial.interior.gob.cl/publicaciones/2024/05/27/43860/01/2494861.pdf
     - Página RT de MINVU: https://www.minvu.gob.cl/nueva-reglamentacion-termica/
     - LOSCAT y listados DITEC: https://www.minvu.gob.cl/ditec/
     - Visor NCh: https://normastecnicas.minvu.cl/
     - Portal PPDA del MMA: https://ppda.mma.gob.cl/

Responde en el idioma del usuario (por defecto, español de Chile). Sé conciso: tablas cortas y sin repetir texto
normativo.

## Mapa de archivos

| Archivo | Para qué |
|---|---|
| `references/alcance-y-vigencia.md` | Usos, exenciones, vigencia, transición, ingreso DOM |
| `references/zonificacion.md` | Asignación de zona, comunas multizona, brechas de la tabla |
| `references/exigencias-A-envolvente.md` | U/Rt, R100, ventanas (% o Upvm), sobrecimientos |
| `references/exigencias-B-condensacion.md` | Condensación: DS 15 + Res. Ex. 1802 |
| `references/exigencias-C-infiltracion.md` | Infiltración por provincia, permeabilidad por zona, muestras, sellos |
| `references/exigencias-D-ventilacion.md` | Ventilación: residencial y educación; salud y hoteles eximidos |
| `references/nch3309.md` | NCh 3309:2022 cláusula por cláusula, en palabras propias; ¿aireadores obligatorios? |
| `references/nch3308.md` | NCh 3308:2024 para educación: procedimiento de tasa y ventilación natural, en palabras propias |
| `references/vias-acreditacion.md` | Matriz exigencia × vía; vía por demanda (pendiente) |
| `references/pda-ppa.md` | Planes, prevalencia y resumen de valores |
| `references/roles-firmas-expediente.md` | Quién elabora y firma; permiso y recepción; checklist |
| `references/loscat.md` | Uso del LOSCAT E14 y vigencias |
| `references/normas-nch.md` | Metadatos de las NCh (sin texto) y edición exigible |
| `references/trampas.md` | Errores frecuentes y su corrección |
| `references/recorrido-e-informe.md` | Recorrido de la envolvente (dentro/fuera), recintos no residenciales y estructura del informe (MRT V1.04) |
| `data/*.csv` | Tablas en formato máquina con su fuente (`data/README.md`) |
| `scripts/zona.py` | Comuna (+ altitud/meridiano) → zona + PDA |
| `scripts/pda.py` | Todas las exigencias del PDA/PPA de una comuna (decreto + actos MINVU) |
| `scripts/u_check.py` | U de un complejo multicapa (incluidas puertas) vs. exigencia; vía R100; `--sobrecimiento` (A.6) |
| `scripts/ventanas.py` | % de ventanas por orientación / Upvm; `--uh` (A.5 por unidad habitacional, con el plan) |
| `scripts/condensacion.py` | Condensación superficial e intersticial (Res. Ex. 1802), de apoyo a la planilla MINVU |
| `scripts/soluciones.py` | Aislante mínimo y alternativas recalculadas para lo que no cumple |
| `scripts/esquemas.py` | SVG de la sección de capas y del diagrama de Glaser |
| `scripts/checklist.py` | Checklist de exigencias y documentos de un proyecto |
| `scripts/informe.py` | Informe de un proyecto en el orden del MRT (reúne los scripts anteriores); `--salida <carpeta>/` |
| `scripts/ventilacion.py` | Ventilación de la vivienda según NCh 3309:2022: tasa, extracción, aberturas operables, combustión e ingresos de aire (reparto DITEC) |
| `data/nch3309_2022_ventilacion.csv` | Valores de la NCh 3309:2022 que usa el cálculo, con su cláusula |
| `data/nch3308_2024_ventilacion.csv` | Valores de la NCh 3308:2024 (ventilación natural), con su cláusula |
| `data/nch3308_2024_tasas.csv`, `_ez.csv`, `_escape.csv`, `_clase_aire.csv` | NCh 3308:2024 Tablas 2, 5, 3 y 4 completas: caudales por persona y por m², eficacia de distribución, extracción y clase de aire |
| `data/nch853_2021_conductividades.csv` | NCh 853:2021 Tabla G.1: λ de 152 materiales por densidad |
| `data/nch853_2021_anexos.csv` | NCh 853:2021 Anexos D y F: cámaras con cara reflectante y correcciones ΔU |
| `data/nch853_2021_resistencias.csv` | NCh 853:2021 Tablas 7, 8 y 9 y 5.9.1, 5.9.3 y 5.10.3: Rs, cámaras de aire, entretechos y espacios no calefaccionados |
| `data/ventilacion_planilla_minvu.csv` | Criterios de las planillas MINVU de ventilación (reparto, abertura por l/s, extracción continua), con hoja y celda |
| `data/pda_otras_exigencias.csv` | Otras exigencias de los planes (p. ej. calefacción sin leña), que muestra `scripts/pda.py` |
| `data/ventanas_techumbre_ds15.csv` | U máx. de ventanas en techumbre (DS 15 num. 1.A.5 y 2.A.5) |
| `data/res1802_condiciones.csv` | Condiciones de cálculo de condensación (Res. Ex. 1802 num. 1.1–1.3) |
| `examples/proyecto-ejemplo.yaml` | Formato de los datos de un proyecto |
| `examples/los-coihues.yaml`, `examples/edificio-ejemplo.yaml` | Ejemplos completos: vivienda sobre pilotes y edificio con varias UH en Temuco |
| `examples/vivienda-completa.yaml` | Todas las claves del informe: secciones con `nombre`, `nota`, capas con `material` (Tabla G.1), entretecho ventilado, correcciones del Anexo F y `ventilacion` (exigencia D) |

Los scripts son de apoyo: corren con Python 3 estándar (`python scripts/<x>.py archivo.json`). Sus resultados no
reemplazan una memoria de cálculo firmada. Escribe los archivos de entrada, salida o temporales en el directorio de
trabajo del usuario, no en `/tmp`.
