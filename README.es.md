<div align="center">

<h1>
<picture>
<source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/dimensa-logo-dark.svg">
<img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/dimensa-logo.svg" alt="Dimensa" width="420">
</picture>
</h1>

**Unidades físicas para Python que detectan tus errores antes de que lleguen al resultado.**

[![Tests](https://github.com/EdgarConD/Dimensa/actions/workflows/tests.yml/badge.svg)](https://github.com/EdgarConD/Dimensa/actions/workflows/tests.yml)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-green)](https://github.com/EdgarConD/Dimensa/blob/main/LICENSE)

[English](https://github.com/EdgarConD/Dimensa/blob/main/README.md) · **Español**

</div>

```python
from dimensa import UnitRegistry

reg = UnitRegistry()

speed = 10 * reg.km / (30 * reg.min)
print(speed.to('m/s'))                   # 5.555555555555555 m/s

force = 80 * reg.kg * (9.81 * reg.m / reg.s**2)
print(f"{force.to('N'):.1f}")            # 784.8 N
```

Si mezclas mal las unidades, Dimensa te avisa:

```python
try:
    1 * reg.m + 1 * reg.s
except ValueError as error:
    print(error)  # Incompatible dimensions: {'meter': 1} vs {'second': 1}
```

<div align="center">
<a href="https://www.youtube.com/watch?v=2Kp1QsyLRWE"><img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/video.png" alt="Ver el demo de Dimensa en YouTube" width="480"></a>

**[▶ Mira el demo de 34 segundos (en inglés)](https://www.youtube.com/watch?v=2Kp1QsyLRWE)**

</div>

## Características

| | |
|---|---|
| **Sintaxis natural** | `10 * reg.km` o `reg.parse("10 km/hr")` |
| **Análisis dimensional de verdad** | `N*m`, `J` y `W*s` son lo mismo, porque todas las unidades parten de las dimensiones base del SI |
| **Temperaturas seguras** | Nunca se confunde una temperatura absoluta con una diferencia |
| **Prefijos SI** | `reg.kilometer`, `reg.nm`, `reg.GW`, … |
| **Tus propias unidades** | `reg.define('mpg', 'mile/gallon')` |
| **Incertidumbre** | `9.81 ± 0.02 m/s^2` se propaga por todo el cálculo |
| **Ecuaciones** | Fórmulas en LaTeX para Jupyter e informes |
| **Lista para IA** | Una calculadora de texto y un servidor MCP, con errores que se explican solos |
| **Funciona con tus herramientas** | NumPy, pandas y SymPy conservan las unidades; SciPy, con un patrón sencillo |

## Contenido

[Instalación](#instalación) ·
[Lo básico](#lo-básico) ·
[Calculadora rápida](#calculadora-rápida) ·
[Incertidumbre](#incertidumbre) ·
[Ecuaciones](#ecuaciones) ·
[Asistentes de IA](#para-asistentes-de-ia) ·
[Temperatura](#temperatura) ·
[NumPy](#numpy) ·
[pandas](#pandas) ·
[SymPy](#sympy) ·
[SciPy](#scipy) ·
[Problemas resueltos](#problemas-resueltos) ·
[Unidades disponibles](#unidades-disponibles) ·
[Conviene saber](#conviene-saber) ·
[Desarrollo](#desarrollo)

## Instalación

```bash
pip install dimensa
```

Necesita Python 3.8 o posterior, e instala NumPy y uncertainties.

## Lo básico

### Crear y convertir

```python
distance = 5 * reg.km
print(f"{distance.to('mile'):.2f}")      # 3.11 mile
print(distance.value)                    # 5

q = reg.parse("50 kg*m/s^2")
print(q.to('N'))                         # 50.0 N
```

En el texto de una unidad, un espacio o `*` multiplica, `^` o `**` es una
potencia, y los paréntesis agrupan:

```python
print(reg.parse("25 W/(m^2 K)"))         # 25.0 W/(K m^2)
```

### Calcular

Las unidades compatibles se pueden mezclar. El resultado de una suma usa las
unidades de la izquierda:

```python
print(1 * reg.m + 25 * reg.cm)           # 1.25 m
print((2 * reg.N * (3 * reg.m)).to('J')) # 6.0 J
print((9 * reg.m**2) ** 0.5)             # 3.0 m
```

### Comparar

```python
print(1 * reg.m == 100 * reg.cm)         # True
print(1 * reg.mile > 1 * reg.km)         # True
```

### Dar formato

```python
print(f"{2 / 3 * reg.m:.2f}")            # 0.67 m
print(f"{1234567 * reg.Pa:,.0f}")        # 1,234,567 Pa
```

### Definir tus propias unidades

```python
import math

reg.define('rpm', 'rad/min', 2 * math.pi)  # 1 vuelta = 2 pi rad
reg.define('mpg', 'mile/gallon')         # A partir de otras unidades
reg.define('dollar')                     # Una dimensión nueva

print(f"{(1500 * reg.rpm).to('rad/s'):.1f}")  # 157.1 rad/s
price = 0.15 * reg.dollar / reg.kWh
print(f"{(price * (25 * reg.kWh)).to('dollar'):.2f}")  # 3.75 dollar
```

### Constantes físicas

```python
from dimensa import constants

photon = constants.h * constants.c / (500 * reg.nm)
print(f"{photon.to('J'):.3e}")           # 3.973e-19 J
```

| Constante | Significado |
|---|---|
| `constants.c` | Velocidad de la luz |
| `constants.G` | Constante de gravitación universal |
| `constants.g_0` | Gravedad estándar |
| `constants.h` | Constante de Planck |
| `constants.k_B` | Constante de Boltzmann |
| `constants.N_A` | Constante de Avogadro |
| `constants.R` | Constante de los gases |
| `constants.e` | Carga elemental |
| `constants.m_e`, `constants.m_p` | Masa del electrón y del protón |
| `constants.epsilon_0` | Permitividad del vacío |
| `constants.sigma` | Constante de Stefan-Boltzmann |

## Calculadora rápida

`calc` resuelve un cálculo completo escrito como texto:

```python
from dimensa import calc

energy = calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")
print(energy)                            # 375.0 kJ
```

- **La unidad va después de su número**, unida sin espacios alrededor de `*` y `/`. Así,
  `10 km / 2 h` es `(10 km) / (2 h)`.
- **Escribe todas las multiplicaciones** con `*`.
- **Funciones:** `sqrt` `cbrt` `abs` `min` `max` `exp` `ln` `log10` `log2`, y las
  trigonométricas.
- **Constantes:** `pi` `c_0` `g_0` `G_N` `h_P` `k_B` `N_A` `R_gas` `q_e` `m_e` `m_p`
  `eps_0` `sigma_SB`.

Si algo se puede leer de dos formas, da un error que dice cómo escribirlo. El texto
nunca se ejecuta como código Python.

También funciona desde la terminal:

```bash
dimensa "80 kg * 9.81 m/s^2" --to N
dimensa "0.5 * m * v^2" --to kJ --var m="1200 kg" --var v="90 km/h" --json
```

## Incertidumbre

Las mediciones tienen incertidumbre, y Dimensa la propaga a lo largo del cálculo:

```python
g = reg.measure(9.81, 0.02, 'm/s^2')     # O reg.parse("9.81 ± 0.02 m/s^2")
weight = reg.measure(80, 0.5, 'kg') * g
print(weight.to('N'))                    # (785 ± 5) N
print(f"{weight.nominal.to('N'):.1f}")   # 784.8 N
print(f"{weight.uncertainty.to('N'):.1f}")  # 5.2 N
```

También funciona en `calc`, con un valor o un porcentaje:

```python
print(calc("U / I", to="ohm", U="12.0 ± 0.1 V", I="2.00 A ± 1%"))  # (6.00 ± 0.08) ohm
```

- El número después de ± es una desviación estándar, y el resultado se redondea según ella.
- Una medición usada dos veces cuenta como la misma, así que `x - x` es exactamente 0.
- La propagación es la aproximación lineal habitual, hecha con el paquete
  [uncertainties](https://pypi.org/project/uncertainties/). Es buena para incertidumbres
  pequeñas.
- Las comparaciones usan el valor central, y las constantes como `G_N` se toman como
  exactas.

## Ecuaciones

`equation` escribe la fórmula, la fórmula con sus valores y el resultado. En Jupyter se
ve así:

```python
from dimensa import equation

pendulum = equation("g = 4 * pi^2 * L / T^2", to="m/s^2",
                    L="1.000 ± 0.002 m", T="2.007 ± 0.005 s")
print(pendulum)                          # g = 4 * pi^2 * L / T^2 = (9.80 ± 0.05) m/s^2
```

<div align="center">
<img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/equation.png" alt="g = 4 pi^2 L / T^2, después lo mismo con sus valores, y el resultado (9.80 ± 0.05) m/s^2" width="380">
</div>

`pendulum.latex` tiene el LaTeX para tu informe, y `pendulum.result` la cantidad. En la
terminal, usa `dimensa "..." --latex`. En Jupyter, cualquier cantidad con un solo valor
también se muestra como ecuación, y `q.to_latex()` da su código.

## Para asistentes de IA

Los modelos de lenguaje eligen bien la fórmula, pero fallan más en la aritmética y al
convertir unidades. Dimensa puede hacer esa parte y avisarles si la fórmula no cuadra.

`calculate` devuelve un diccionario listo para JSON, con errores que explican cómo
corregir el cálculo:

```python
from dimensa import calculate

answer = calculate("80 kg * 9.81 m/s^2", to="J")
print(answer['message'])                 # The result is force (N), not energy (J)
print(answer['hint'])                    # To get energy (J), multiply by length (m)
```

Cuando funciona, la respuesta trae `result`, `value`, `unit`, `kind` e
`interpreted_as`, que muestra cómo se leyó la expresión. Los valores medidos
añaden `uncertainty`, y `latex=True` añade la ecuación.

El **servidor MCP** ofrece las herramientas `calculate`, `convert` y `list_units` a
cualquier asistente compatible. Necesita Python 3.10 o posterior. En Claude Code:

```bash
pip install "dimensa[mcp]"
claude mcp add dimensa -- dimensa-mcp
```

En otras aplicaciones, añádelo a su configuración de MCP:

```json
{
  "mcpServers": {
    "dimensa": { "command": "dimensa-mcp" }
  }
}
```

Dimensa comprueba las unidades, no la física: una fórmula equivocada con las
dimensiones correctas seguirá dando un resultado equivocado.

## Temperatura

`degC` y `degF` son temperaturas absolutas. Para una diferencia se usa
`delta_degC`, `delta_degF` o `K`:

```python
room = 20 * reg.degC
print(room.to('K'))                      # 293.15 K
print(room + 5 * reg.delta_degC)         # 25 degC
print(30 * reg.degC - room)              # 10 delta_degC
```

Las operaciones sin un significado claro dan error, no un número equivocado:

```python
try:
    room + 5 * reg.degC
except ValueError:
    print("Ambiguous!")                  # Ambiguous!
```

Para multiplicar o dividir, convierte a `K` o usa la unidad de diferencia, como en
`reg.J / reg.delta_degC`. En un texto como `"4184 J/kg/degC"`, `degC` siempre es
una diferencia.

## NumPy

```python
import numpy as np

x = np.array([3.0, 4.0]) * reg.m
print(x.to('cm'))                        # [300. 400.] cm
print(np.sqrt(x**2))                     # [3. 4.] m
print(np.mean(x))                        # 3.5 m
print(np.var(x))                         # 0.25 m^2
print(np.sin(90 * reg.deg))              # 1.0
print(x[0])                              # 3.0 m
print(x > 350 * reg.cm)                  # [False  True]
```

Las funciones de NumPy que Dimensa no conoce dan un `TypeError`, así que las
unidades nunca se pierden en silencio.

## pandas

Multiplica una columna por su unidad. Se conserva el índice, y `.value` devuelve el
objeto de pandas:

```python
import pandas as pd

df = pd.DataFrame({'dist_km': [10.0, 30.0], 'time_hr': [2.0, 3.0]})

speed = df['dist_km'] * reg.km / (df['time_hr'] * reg.hr)
df['speed_ms'] = speed.to('m/s').value

fast = df[speed > 2 * reg.m / reg.s]     # Solo la segunda fila
print(len(fast))                         # 1
```

Las columnas no pueden guardar unidades, así que guarda siempre `.value` en ellas.
Se necesita pandas 2.1 o posterior; en versiones anteriores, escribe la unidad
primero: `reg.km * serie`.

## SymPy

Los símbolos pueden tener unidades:

```python
import sympy as sp

x, a = sp.symbols('x a', positive=True)
print((x * reg.km).to('m'))              # 1000.0*x m
```

Y una fórmula evaluada con cantidades comprueba sus propias dimensiones:

```python
speed = sp.lambdify([x, a], sp.sqrt(2 * a * x))
v = speed(5 * reg.m, 10 * reg.m / reg.s**2)
print(f"{v.to('m/s'):.2f}")              # 10.00 m/s
```

Para derivar, integrar o resolver, trabaja con la expresión (`q.value`) y multiplica
el resultado por su unidad.

## SciPy

SciPy solo entiende números. Usa unidades dentro de tu función y convierte al entrar
y al salir:

```python
from scipy import integrate

def force(position):                     # Un resorte de 20 N/cm
    return (20 * reg.N / reg.cm * (position * reg.m)).to('N').value

joules, _ = integrate.quad(force, 0, (10 * reg.cm).to('m').value)
print(f"{joules * reg.J:.2f}")           # 10.00 J
```

Si una librería convierte una cantidad en números, verás un aviso
`UnitStrippedWarning`.

## Problemas resueltos

**Calentar agua.** ¿Cuánto tarda un hervidor de 2 kW en calentar 1.5 L de agua de
20 °C a 100 °C?

```python
mass = 1.5 * reg.L * (1 * reg.kg / reg.L)
heat = mass * reg.parse("4184 J/kg/degC") * (100 * reg.degC - 20 * reg.degC)
time = heat / (2 * reg.kW)
print(f"{heat.to('kJ'):.0f}")            # 502 kJ
print(f"{time.to('min'):.1f}")           # 4.2 min
```

**Potencia de una bomba.** Mover 40 L/min contra 250 kPa, con una eficiencia del 60 %:

```python
power = (40 * reg.L / reg.min) * (250 * reg.kPa) / 0.6
print(f"{power.to('W'):.0f}")            # 278 W
```

**Velocidad orbital.** ¿A qué velocidad se mueve un satélite a 400 km de altura?

```python
earth_mass, radius = 5.972e24 * reg.kg, 6371 * reg.km + 400 * reg.km
v = np.sqrt(constants.G * earth_mass / radius)
print(f"{v.to('km/s'):.2f}")             # 7.67 km/s
```

Programas completos, en [`examples/`](https://github.com/EdgarConD/Dimensa/tree/main/examples):

| Ejemplo | Problema |
|---|---|
| `demo.py` | Un recorrido rápido |
| `fluid_mechanics_example.py` | Potencia del motor de una bomba |
| `heat_transfer_example.py` | Flujo de calor en el fondo de una olla |
| `skydiver_example.py` | Caída libre con resistencia del aire, con SymPy y SciPy, comprobada con la solución exacta |

## Unidades disponibles

| Magnitud | Unidades |
|---|---|
| Longitud | `m` `meter` `inch` `ft` `yd` `mile` `nmi` `angstrom` `au` `ly` |
| Área | `ha` `acre` |
| Volumen | `L` `l` `liter` `gallon` `quart` `pint` `cup` `floz` |
| Masa | `kg` `g` `gram` `t` `tonne` `lb` `oz` |
| Tiempo | `s` `second` `min` `minute` `h` `hr` `hour` `day` `week` `year` |
| Frecuencia | `Hz` `hertz` |
| Velocidad | `kph` `mph` `knot` |
| Temperatura | `K` `kelvin` `degC` `celsius` `degF` `fahrenheit` `degR` `rankine` |
| Fuerza | `N` `newton` `kgf` `lbf` `dyn` |
| Presión | `Pa` `pascal` `kPa` `bar` `atm` `psi` `mmHg` `torr` |
| Energía | `J` `joule` `Wh` `cal` `BTU` `eV` |
| Potencia | `W` `watt` `hp` `cv` |
| Corriente eléctrica | `A` `ampere` |
| Carga eléctrica | `coulomb` `Ah` |
| Voltaje | `V` `volt` |
| Resistencia, conductancia | `ohm` `Ω` `S` `siemens` |
| Capacitancia, inductancia | `farad` `H` `henry` |
| Magnetismo | `T` `tesla` `Wb` `weber` |
| Cantidad de sustancia | `mol` `mole` |
| Intensidad luminosa | `cd` `candela` |
| Ángulo | `rad` `radian` `deg` `degree` |

Todas aceptan prefijos SI, cortos (`k`, `m`, `u`, `n`, …) o largos (`kilo`, `milli`,
`micro`, `nano`, …): `reg.mL`, `reg.kWh`, `reg.kcal`, `reg.um`.

Los volúmenes son los de EE. UU., `hp` es el caballo de fuerza mecánico, `cv` el
caballo de vapor y `cal` equivale a 4.184 J.

## Conviene saber

- **Todo lo que va después de `/` divide:** `"J/kg K"` significa `J/(kg K)`. En caso
  de duda, usa paréntesis.
- **`C` y `F` son temperaturas.** Escribe `coulomb` y `farad` completos.
- **No hay `rpm`**, porque en el SI `Hz` y `rad/s` son ambos `1/s` y una de las
  conversiones sería errónea. [Defínela](#definir-tus-propias-unidades) como la necesites.
- **Usa arrays para cálculos grandes.** Una operación tarda unos microsegundos, sea
  con un solo número o con un array pequeño.
- **Los ángulos son adimensionales**, como en el SI, así que `rad/s` y `1/s` son
  compatibles.
- **La igualdad admite el error de redondeo**, así que `3 * reg.ft == 1 * reg.yd`.
  Por eso las cantidades no pueden ser claves de un diccionario.
- **`plt.plot` y `plt.scatter` aceptan cantidades**, con un aviso. `plt.bar` necesita
  `q.value`.

## Desarrollo

```bash
git clone https://github.com/EdgarConD/Dimensa
cd Dimensa
pip install -e ".[test]"
pytest
```

Los tests también ejecutan todos los ejemplos de este README y comprueban su salida.

## Licencia

[MIT](https://github.com/EdgarConD/Dimensa/blob/main/LICENSE)
