# Guía de uso

Tres casos completos. Los dos primeros son conversaciones con el agente; el tercero genera un informe. Instala primero la skill ([instrucciones](instalacion.md)).

> [!WARNING]
> Los valores de esta guía se revisaron contra `skills/rt-chile/data/` el 2026-11-05 y pueden cambiar. Verifícalos en la fuente oficial antes de usarlos.

## Qué conviene incluir en la pregunta

| Dato | Para qué sirve |
|---|---|
| **Uso** (vivienda, hotel, educación, salud) | Define las tablas y las exenciones |
| **Comuna** | Da la zona, la provincia y el plan de descontaminación |
| **Altitud o meridiano** | Solo en comunas multizona |
| **Fecha de ingreso del permiso** | Define si rige el DS 15, la etapa del plan y la vigencia del LOSCAT |
| **Capas, U de ventanas y superficies** | Permiten calcular y comparar |

Si falta algo, la skill lo pide o responde con supuestos declarados. Revisa siempre esos supuestos.

## Caso 1: vivienda en una comuna con PDA

**Pregunta al agente:**

> Vivienda nueva en Temuco, permiso a ingresar en noviembre de 2026. ¿Qué exigencias térmicas aplican y qué documentos necesito?

**Qué debe hacer la skill:**

1. **Zona:** F, comuna completa.
2. **Plan:** detecta el PDA de Temuco y Padre Las Casas (DS 8/2023), cuyas tablas prevalecen en vivienda.
3. **Exigencias:** muro U ≤ 0,45, techumbre U ≤ 0,28, piso ventilado U ≤ 0,50 y ventana U ≤ 3,20, más la Res. Ex. 9868/2018 (Art. 27, Tabla N° 10).
4. **Condiciones propias del plan:** toma del plan las muestras de infiltración, los sellos y la humedad de condensación, no las del DS 15.
5. **Documentos:** separa lo del permiso (OGUC 5.1.6 N° 11) de lo de la recepción (5.2.6 N° 7).

**Qué debes revisar tú:** la etapa del plan según tu fecha, la vigencia de la ficha LOSCAT que uses y las condiciones del Art. 27 en el decreto.

También puedes consultarlo directo: `python skills/rt-chile/scripts/pda.py Temuco`

## Caso 2: colegio en una comuna multizona

**Pregunta al agente:**

> Colegio en Arica. ¿Qué valores aplican?

**Qué debe hacer la skill:** como Arica tiene varias zonas según la altitud, pide ese dato o responde por escenarios. Con *"a 350 msnm"*, resuelve:

| Elemento | Exigencia | Fuente |
|---|---|---|
| Zona | A (bajo 1.100 m) | Tabla MINVU de zonas |
| Techumbre, muro y piso ventilado | U ≤ 0,84, 2,00 y 3,60 | DS 15, Tabla 10 |
| Ventanas | U ≤ 5,80 | DS 15, Tabla 12 |
| Condensación | Memoria de cálculo; clima 13,6 °C y 73 % HR | Res. Ex. 1802, Anexo 1 |
| Infiltración | Sin exigencia en la provincia de Arica | DS 15, Tabla 14 |
| Ventilación | Informe de tasa por NCh 3308 | DS 15, num. 2.D |

El contraste importa: si fuera una vivienda se usaría la Tabla 1, con otros valores; si fuera un recinto de salud, estaría eximido de ventilación.

## Caso 3: informe de un proyecto

Puedes pedirle al agente *"prepárame un informe térmico de este proyecto"* y entregarle los datos, o generarlo tú. El
ejemplo es la Casa Los Coihues: una vivienda de 101,2 m² en Dalcahue (zona G), de un piso y sobre pilotes.

**1. Describe el proyecto en un archivo YAML.** Parte desde [el ejemplo de Los Coihues](../skills/rt-chile/examples/los-coihues.yaml)
(o del [formato mínimo](../skills/rt-chile/examples/proyecto-ejemplo.yaml)). Un extracto:

```yaml
nombre: "Casa Los Coihues"
uso: residencial
comuna: "Dalcahue"
proposito: permiso
recintos:
  - {nombre: "Living-comedor-cocina", tipo: vivienda, dentro_envolvente: true, uh: UH-1}
  - {nombre: "Espacio bajo el piso", tipo: no_habitable, dentro_envolvente: false, motivo: "casa sobre pilotes"}
elementos:
  - id: muro
    elemento: muro
    capas:   # de interior a exterior; λ y μ con su fuente (sin fuente, salen como supuestos)
      - {nombre: "OSB 11,1 mm", e_m: 0.0111, lambda: 0.10, mu: 371}
      - {nombre: "EPS 78 mm", e_m: 0.078, lambda: 0.0413, mu: 35, aislante: true}
      - {nombre: "OSB 11,1 mm", e_m: 0.0111, lambda: 0.10, mu: 371}
  - {id: puertas, elemento: puerta, capas: [{nombre: "Pino oregón 45 mm", e_m: 0.045, lambda: 0.14}]}
  - {id: sobrecimiento, elemento: sobrecimiento, existe: false, motivo: "casa sobre pilotes"}
unidades:
  - id: UH-1
    orientaciones:
      - {orientacion: Sur, sup_paramentos_m2: 39.28, sup_ventanas_m2: 13.75, u_ventana: 2.8}
      # ... Norte, Oriente y Poniente
```

**2. Genera el informe en una carpeta:**

```bash
python skills/rt-chile/scripts/informe.py skills/rt-chile/examples/los-coihues.yaml --salida informe-los-coihues/
```

`--salida <carpeta>/` se usa cuando la ruta es un **directorio existente o termina en `/`**: escribe `informe.md` y los
esquemas SVG (sección de capas y diagrama de Glaser de cada elemento) en `informe-los-coihues/esquemas/`. Cualquier otra
ruta, como `--salida informe.md`, escribe un solo archivo Markdown, y sin `--salida` el informe sale por pantalla.

**3. Lee el informe.** Sigue el formato propuesto por el MRT V1.04: portada, descripción con el recorrido de la
envolvente, metodología, A.1 a A.6 (A.5 por unidad habitacional), B, C, D, soluciones, resumen, origen de los datos y
límites. El resumen de Los Coihues:

| Verificación | Estado | Detalle |
|---|---|---|
| A. Muro perimetral | **No cumple** | U 0,438 / máx. 0,4 |
| A. Techumbre | **No cumple** | U 0,373 / máx. 0,28 |
| A. Piso ventilado | **No cumple** | U 2,87 / máx. 0,39 |
| A. Puertas exteriores (2) | **No cumple** | U 2,035 / máx. 1,7 |
| A.5 UH UH-1 | **Falta dato** | régimen ds15, vía tabla3 |
| A.6 Sobrecimiento | No aplica | R100 — / mín. — |
| B. Condensación | Por acreditar | cálculo de apoyo con riesgo; planilla MINVU o memoria NCh 1973 + Res. Ex. 1802 |
| C. Infiltración | Por acreditar | Ensayo NCh 3295 en obra terminada, para la recepción |
| C. Permeabilidad | Por acreditar | Ensayo NCh 3296/3297 o LOSCAT |
| D. Ventilación | Por acreditar | Informe de tasa |

Cómo leerlo:

- **A.5 «Falta dato»:** la fachada sur tiene 35,01 % de ventanas frente al 19 % de la Tabla 3 (zona G, U ≤ 2,8). Como el
  DS 15 permite la vía Upvm, el informe no la da por perdida: pide el U del muro y la superficie sin medianeros para
  evaluarla.
- **A.6 «No aplica»:** sin piso sobre el terreno no hay sobrecimiento; el piso es piso ventilado y se verifica en A.3.
- **B:** el cálculo de apoyo (`condensacion.py`) marca riesgo de condensación intersticial en el muro, en la cara
  interior del OSB exterior, y riesgo superficial en el piso. La exigencia se acredita con la planilla MINVU «Análisis
  higrotérmico» o una memoria de cálculo.
- **Sección 8, soluciones:** para cada incumplimiento, 2–3 alternativas recalculadas, con quién las ejecuta y por qué
  vía se acreditan. Por ejemplo, subir el EPS del muro a 0,11 m, o agregar al piso una capa aislante nueva. Si no das la
  λ del aislante, los espesores van con λ ilustrativas declaradas como supuesto.

**4. Completa lo que falta.** La sección 9 lista los supuestos (por ejemplo, cada λ sin fuente, con su elemento y su
capa) y los datos faltantes reales. Solo dice «Ninguno» si de verdad no falta nada.

**Límites del informe:**

- Es un **borrador editable**: no es una memoria de cálculo y no se firma.
- Nunca declara que el proyecto cumple en su totalidad. La condensación (B) se acredita con la planilla MINVU o una
  memoria; la infiltración y la permeabilidad (C) son declarativas, y la ventilación (D) se declara sin calcular caudales.
- En vivienda con PDA usa los U y el % de ventanas del plan (última etapa), y conviene confirmar la etapa con
  `scripts/pda.py`.
- Los cálculos usan las λ y μ que tú entregas. El U usa el método simplificado con secciones (no un análisis detallado
  de puentes térmicos).

## Otros comandos útiles

```bash
python skills/rt-chile/scripts/zona.py Mostazal --altitud 600   # zona, provincia, PDA y clima
python skills/rt-chile/scripts/pda.py Valdivia                  # todas las exigencias del plan
python skills/rt-chile/scripts/checklist.py mi-proyecto.yaml    # exigencias y documentos
python skills/rt-chile/scripts/u_check.py complejo.json         # U de un complejo multicapa
python skills/rt-chile/scripts/ventanas.py ventanas.json        # % de ventanas o Upvm
python skills/rt-chile/scripts/ventanas.py --uh uh.json         # A.5 por unidad habitacional (con el plan, si hay)
python skills/rt-chile/scripts/u_check.py --sobrecimiento s.json # A.6 sobrecimiento
python skills/rt-chile/scripts/condensacion.py muro.json        # condensación superficial e intersticial
python skills/rt-chile/scripts/soluciones.py entrada.json       # aislante mínimo y alternativas
```

Los archivos YAML requieren `pyyaml`; también se aceptan JSON sin dependencias.

## Si encuentras un error

Repórtalo con la pregunta, el agente, la respuesta y la fuente que la contradice. Instrucciones en [CONTRIBUTING.md](../CONTRIBUTING.md).
