# Roadmap de rt-chile

Lo que viene, con su estado. El historial de lo hecho está en `CHANGELOG.md`; el backlog de fases, en
`robert-os/tools/rt-chile/backlog.md`. Origen de esta lista: el uso de la skill en un proyecto de vivienda
(2026-12-18). Ningún dato de proyectos entra a la skill.

## R1. Tabla de secciones y cálculo ponderado en el informe — hecho (commit 23ddb1f)

**Problema:** en un elemento con madera entre el aislante, `informe.py` listaba las capas de todas las secciones en una
sola tabla y daba solo Rt y U. No se entendía qué era cada sección ni cómo salía el U.

**Cómo se hizo** (`skills/rt-chile/scripts/informe.py`):
- Nueva función `_tabla_capas(calc, secs)`. Con una sección, imprime la tabla de capas como antes. Con varias:
  1. las capas de la sección principal, que es la de mayor fracción;
  2. las capas que la reemplazan en las otras secciones (madera en vez de aislante);
  3. una tabla con cada sección: nombre, fracción, Rt y U de ese camino;
  4. el cálculo ponderado: límite superior (caminos en paralelo, 1/Σ f/Rt), límite inferior (capa por capa, con la
     conductancia ponderada de cada capa), Rt promedio, error relativo frente al 20 % de la Res. Ex. 1802 num. 3, y U.
- Los límites ya los calculaba `u_check.calcular()`; el cambio solo los muestra. No cambia ningún resultado.
- Nueva función `_desc_seccion()`: usa la clave opcional `nombre` de cada sección; si falta, escribe «sección
  principal» o «cambia: <capas distintas>».
- Claves opcionales nuevas en cada elemento: `nota` (texto que se imprime antes de las capas) y `superficie_m2`.
- Los supuestos de una capa sin fuente ya no se repiten una vez por sección.
- Se editó primero la copia instalada en `~/.claude/skills/rt-chile` y luego se copió al repo. Pruebas:
  `.venv/bin/python -m pytest -q skills/rt-chile/tests` → 328 passed (2026-12-18). Los 3 ejemplos de `examples/`
  generan su informe. **Falta:** correr `python evals/run.py` (con autorización del mantenedor), agregar una prueba
  propia de la tabla de secciones y documentar `nombre`, `nota` y `superficie_m2` en
  `examples/proyecto-ejemplo.yaml` (archivo protegido: lo edita el mantenedor). El CHANGELOG ya lo anota.

## R2. Exigencia D: «¿las entradas de aire son obligatorias?» — hecho (2026-12-18), salvo el punto 4

**Pregunta real de un usuario:** con extracción mecánica continua en baños y logia, ¿hay que poner aireadores en
dormitorios y living, o basta con las ventanas?

**Qué dicen las fuentes públicas** (verificado el 2026-12-18):
- DS 15, Art. 4.1.10 num. 1.D: pide un sistema que asegure la tasa de la NCh 3308/3309 y el informe que la acredita.
  No menciona entradas de aire.
  https://www.diariooficial.interior.gob.cl/publicaciones/2024/05/27/43860/01/2494861.pdf
- MRT V1.04 (IC, 02-10-2026), §3.6.1–3.6.2, pp. impresas 110–112: la NCh fija tasas y no el diseño del sistema. La
  ventilación natural por ventana puede cumplir si un especialista demuestra la tasa con un proyecto. La Ficha V1 y la
  planilla V3.1 se hicieron para reacondicionamiento en zonas PDA y no se ajustan a la NCh 3309:2022.
  https://www.reglamentaciontermica.cl/registro-de-cambio. **Ojo:** la Tabla 47 del MRT copia tasas de la NCh; no
  se lleva a la skill.
- Planes de descontaminación: sí exigen entradas de aire, naturales o mecánicas, y extracción con higrostato:
  Osorno DS 47/2015 art. 7; Coyhaique DS 7/2018 art. 20; Temuco DS 8/2023 art. 27 N° 4 («dispositivos de entrada de
  aire»); Quillota DS 18/2023 art. 56 (enlaces en el informe del 2026-12-18, abajo).
- Estándar higrotérmico DITEC para vivienda industrializada, §6: dispositivos de ingreso en dormitorios, estar y
  comedor. https://www.minvu.gob.cl/wp-content/uploads/2023/04/Estandar-higrotermico-Ditec.pdf
- Ficha MINVU V1 (2021), pp. 1 y 4: https://csustentable.minvu.gob.cl/wp-content/uploads/2021/05/V1-VENTILACION-1.pdf
- Planilla DITEC V3.1, hoja «V1 Cálculo», celdas B4 y B7: el dispositivo de ingreso por recinto seco es un criterio
  DITEC de la planilla, no de la norma.
  https://pdao.mma.gob.cl/wp-content/uploads/2020/11/VERIFICACION-DE-VENTILACION-NCH-3309-V3.1.xlsx
- NCh 3309:2022, cláusula 4.2 «Tipo de sistema»: el mantenedor la leyó en el visor el 2026-12-18. La skill no la
  reproduce ni la resume (regla 4); remite a https://normastecnicas.minvu.cl/.

**Qué agregar:**
1. **Hecho en lo que no depende de la NCh (2026-12-18).** En `references/exigencias-D-ventilacion.md`, una sección «¿Entradas de aire obligatorias?» con esta regla, cada
   punto con su cita: el DS 15 exige la tasa, no el dispositivo; fuera de PDA, la ventana o la infiltración valen solo
   si el informe demuestra el caudal (MRT p. 112); en PDA/PPA y en vivienda industrializada DITEC, las entradas de
   aire se exigen por decreto o estándar; lo que diga la NCh se lee en el visor (cláusula 4.2).
2. **Hecho (2026-12-18):** `data/pda_ventilacion.csv`, leído en los 11 decretos. Solo Temuco (Art. 27 N° 4) y
   Quillota (Art. 56 N° 6) exigen dispositivos de entrada de aire; Osorno, Coyhaique, Chillán, Talca, Valdivia, Curicó,
   Los Ángeles, O'Higgins y Concepción dejan elegir entradas naturales o mecánicas. `pda.py` e `informe.py` lo muestran.
3. **Hecho:** casos `ventilacion-entradas-01` (fuera de PDA) y `ventilacion-entradas-02` (Temuco) en `evals/build_cases.py`.
4. Cargar las pp. 110–113 del MRT V1.04 al cuaderno NotebookLM de reglamentación térmica (hoy responde «no consta»).

**Decisión del mantenedor (2026-12-18): sí.** `references/` puede decir en palabras propias qué cubre una cláusula NCh
y qué no menciona (por ejemplo, «la 4.2 no nombra entradas de aire»), sin copiar su texto. `docs/COPYRIGHT-POLICY.md`
ya lo permite («contenido sí, texto no»); falta alinear la regla 1 de `AGENTS.md`, que edita el mantenedor. Aplicado en
`exigencias-D-ventilacion.md` y `nch3309.md`; casos de eval `ventilacion-entradas-01` y `-02`.

## R3. Textos de normas convertidos a Markdown — idea por ubicar

El mantenedor recuerda una herramienta pensada para navegar el visor y convertir las normas a Markdown. No está en
`~/projects` con ese propósito (`doc2md` convierte documentos y `web2md` es una extensión de Chrome para páginas web;
ninguna trata normas). Si se usa una de ellas o se crea otra:
- el texto NCh convertido va solo a `sources/private/`, que no se versiona (`.gitignore`), y sirve para verificar;
- nunca entra a `references/`, `data/`, al cuaderno NotebookLM compartido ni a las respuestas;
- de cada cláusula verificada se registra solo código, edición, número de cláusula y fecha de lectura en
  `references/normas-nch.md`.

## R4. Detalles del informe que confunden — hecho (2026-12-18)

1. **Hecho:** el informe rotula «Vía alternativa R100 (basta cumplir una vía, U o R100; criterio declarado: se toma la
   sección con menos aislante)».
2. Techumbre bajo un entretecho ventilado: **hecho en el cálculo** (2026-12-18). `u_check.py` e `informe.py`
   aceptan `"entretecho_ventilado"` (NCh 853:2021 Tabla 9) y `"espacio_no_calefaccionado"` (5.10.3), y el recorrido
   de la envolvente (2.3) los muestra como espacios fuera de la envolvente.
