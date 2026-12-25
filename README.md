<div align="center">

<h1>
<picture>
<source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/dimensa-logo-dark.svg">
<img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/dimensa-logo.svg" alt="Dimensa" width="420">
</picture>
</h1>

**Physical units for Python that catch your mistakes before they reach the result.**

[![Tests](https://github.com/EdgarConD/Dimensa/actions/workflows/tests.yml/badge.svg)](https://github.com/EdgarConD/Dimensa/actions/workflows/tests.yml)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/EdgarConD/Dimensa/blob/main/LICENSE)

**English** · [Español](https://github.com/EdgarConD/Dimensa/blob/main/README.es.md)

</div>

```python
from dimensa import UnitRegistry

reg = UnitRegistry()

speed = 10 * reg.km / (30 * reg.min)
print(speed.to('m/s'))                   # 5.555555555555555 m/s

force = 80 * reg.kg * (9.81 * reg.m / reg.s**2)
print(f"{force.to('N'):.1f}")            # 784.8 N
```

Mix up the units and Dimensa stops you:

```python
try:
    1 * reg.m + 1 * reg.s
except ValueError as error:
    print(error)  # Incompatible dimensions: {'meter': 1} vs {'second': 1}
```

<div align="center">
<a href="https://www.youtube.com/watch?v=2Kp1QsyLRWE"><img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/images/video.png" alt="Watch the Dimensa demo on YouTube" width="480"></a>

**[▶ Watch the 34-second demo](https://www.youtube.com/watch?v=2Kp1QsyLRWE)**

</div>

## Features

| | |
|---|---|
| **Natural syntax** | `10 * reg.km` or `reg.parse("10 km/hr")` |
| **Real dimensional analysis** | `N*m`, `J` and `W*s` are the same thing, because every unit is built on the SI base dimensions |
| **Safe temperatures** | Absolute temperatures and differences are never confused |
| **SI prefixes** | `reg.kilometer`, `reg.nm`, `reg.GW`, … |
| **Your own units** | `reg.define('mpg', 'mile/gallon')` |
| **Uncertainty** | `9.81 ± 0.02 m/s^2` is carried through the whole calculation |
| **Equations** | Formulas in LaTeX for Jupyter and reports |
| **Ready for AI** | A text calculator and an MCP server, with errors that explain themselves |
| **Works with your tools** | NumPy, pandas and SymPy keep the units; SciPy with a simple pattern |

## Contents

[Installation](#installation) ·
[Basics](#basics) ·
[Quick calculator](#quick-calculator) ·
[Uncertainty](#uncertainty) ·
[Equations](#equations) ·
[AI assistants](#for-ai-assistants) ·
[Temperature](#temperature) ·
[NumPy](#numpy) ·
[pandas](#pandas) ·
[SymPy](#sympy) ·
[SciPy](#scipy) ·
[Solved problems](#solved-problems) ·
[Available units](#available-units) ·
[Good to know](#good-to-know) ·
[Development](#development)

## Installation

```bash
pip install dimensa
```

It needs Python 3.8 or later, and installs NumPy and uncertainties.

## Basics

### Create and convert

```python
distance = 5 * reg.km
print(f"{distance.to('mile'):.2f}")      # 3.11 mile
print(distance.value)                    # 5

q = reg.parse("50 kg*m/s^2")
print(q.to('N'))                         # 50.0 N
```

In a unit string, a space or `*` multiplies, `^` or `**` is a power, and
parentheses group:

```python
print(reg.parse("25 W/(m^2 K)"))         # 25.0 W/(K m^2)
```

### Calculate

Compatible units mix freely. The result of a sum uses the units on the left:

```python
print(1 * reg.m + 25 * reg.cm)           # 1.25 m
print((2 * reg.N * (3 * reg.m)).to('J')) # 6.0 J
print((9 * reg.m**2) ** 0.5)             # 3.0 m
```

### Compare

```python
print(1 * reg.m == 100 * reg.cm)         # True
print(1 * reg.mile > 1 * reg.km)         # True
```

### Format

```python
print(f"{2 / 3 * reg.m:.2f}")            # 0.67 m
print(f"{1234567 * reg.Pa:,.0f}")        # 1,234,567 Pa
```

### Define your own units

```python
import math

reg.define('rpm', 'rad/min', 2 * math.pi)  # 1 turn = 2 pi rad
reg.define('mpg', 'mile/gallon')         # From other units
reg.define('dollar')                     # A new dimension

print(f"{(1500 * reg.rpm).to('rad/s'):.1f}")  # 157.1 rad/s
price = 0.15 * reg.dollar / reg.kWh
print(f"{(price * (25 * reg.kWh)).to('dollar'):.2f}")  # 3.75 dollar
```

### Physical constants

```python
from dimensa import constants

photon = constants.h * constants.c / (500 * reg.nm)
print(f"{photon.to('J'):.3e}")           # 3.973e-19 J
```

| Constant | Meaning |
|---|---|
| `constants.c` | Speed of light |
| `constants.G` | Gravitational constant |
| `constants.g_0` | Standard gravity |
| `constants.h` | Planck constant |
| `constants.k_B` | Boltzmann constant |
| `constants.N_A` | Avogadro constant |
| `constants.R` | Molar gas constant |
| `constants.e` | Elementary charge |
| `constants.m_e`, `constants.m_p` | Electron and proton mass |
| `constants.epsilon_0` | Vacuum permittivity |
| `constants.sigma` | Stefan-Boltzmann constant |

## Quick calculator

`calc` solves a whole calculation written as text:

```python
from dimensa import calc

energy = calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")
print(energy)                            # 375.0 kJ
```

- **A unit follows its number**, joined without spaces around `*` and `/`. So
  `10 km / 2 h` is `(10 km) / (2 h)`.
- **Write every multiplication** with `*`.
- **Functions:** `sqrt` `cbrt` `abs` `min` `max` `exp` `ln` `log10` `log2`, and the
  trigonometric ones.
- **Constants:** `pi` `c_0` `g_0` `G_N` `h_P` `k_B` `N_A` `R_gas` `q_e` `m_e` `m_p`
  `eps_0` `sigma_SB`.

If something can be read in two ways, it is an error that says how to write it. The
text is never run as Python code.

It also works from the terminal:

```bash
dimensa "80 kg * 9.81 m/s^2" --to N
dimensa "0.5 * m * v^2" --to kJ --var m="1200 kg" --var v="90 km/h" --json
```

## Uncertainty

Measurements have an uncertainty, and Dimensa carries it through the calculation:

```python
g = reg.measure(9.81, 0.02, 'm/s^2')     # Or reg.parse("9.81 ± 0.02 m/s^2")
weight = reg.measure(80, 0.5, 'kg') * g
print(weight.to('N'))                    # (785 ± 5) N
print(f"{weight.nominal.to('N'):.1f}")   # 784.8 N
print(f"{weight.uncertainty.to('N'):.1f}")  # 5.2 N
```

It also works in `calc`, with a value or a percentage:

```python
print(calc("U / I", to="ohm", U="12.0 ± 0.1 V", I="2.00 A ± 1%"))  # (6.00 ± 0.08) ohm
```

- The number after ± is one standard deviation, and the result is rounded to match it.
- A measurement used twice counts as the same one, so `x - x` is exactly 0.
- The propagation is the usual linear approximation, done by the
  [uncertainties](https://pypi.org/project/uncertainties/) package. It is good for small
  uncertainties.
- Comparisons use the central value, and constants such as `G_N` are taken as exact.

## Equations

`equation` writes the formula, the formula with its values, and the result. In Jupyter
it is shown like this:

```python
from dimensa import equation

pendulum = equation("g = 4 * pi^2 * L / T^2", to="m/s^2",
                    L="1.000 ± 0.002 m", T="2.007 ± 0.005 s")
print(pendulum)                          # g = 4 * pi^2 * L / T^2 = (9.80 ± 0.05) m/s^2
```

<div align="center">
<img src="https://raw.githubusercontent.com/EdgarConD/Dimensa/main/docs/equation.png" alt="g = 4 pi^2 L / T^2, then the same with its values, and the result (9.80 ± 0.05) m/s^2" width="380">
</div>

`pendulum.latex` has the LaTeX for your report, and `pendulum.result` the quantity. In
the terminal, use `dimensa "..." --latex`. Any single quantity is also shown as an
equation in Jupyter, and `q.to_latex()` gives its code.

## For AI assistants

Language models are good at choosing a formula, and less so at arithmetic and unit
conversions. Dimensa can do that part, and tell them when the formula does not add up.

`calculate` returns a dictionary ready for JSON, with errors that explain how to fix
the calculation:

```python
from dimensa import calculate

answer = calculate("80 kg * 9.81 m/s^2", to="J")
print(answer['message'])                 # The result is force (N), not energy (J)
print(answer['hint'])                    # To get energy (J), multiply by length (m)
```

When it works, the answer has `result`, `value`, `unit`, `kind` and `interpreted_as`,
which shows how the expression was read. Measured values add `uncertainty`, and
`latex=True` adds the equation.

The **MCP server** offers the tools `calculate`, `convert` and `list_units` to any
compatible assistant. It needs Python 3.10 or later. In Claude Code:

```bash
pip install "dimensa[mcp]"
claude mcp add dimensa -- dimensa-mcp
```

In other applications, add it to their MCP configuration:

```json
{
  "mcpServers": {
    "dimensa": { "command": "dimensa-mcp" }
  }
}
```

Dimensa checks the units, not the physics: a wrong formula with the right dimensions
still gives a wrong result.

## Temperature

`degC` and `degF` are absolute temperatures. A difference uses `delta_degC`,
`delta_degF` or `K`:

```python
room = 20 * reg.degC
print(room.to('K'))                      # 293.15 K
print(room + 5 * reg.delta_degC)         # 25 degC
print(30 * reg.degC - room)              # 10 delta_degC
```

Operations with no clear meaning raise an error instead of a wrong number:

```python
try:
    room + 5 * reg.degC
except ValueError:
    print("Ambiguous!")                  # Ambiguous!
```

To multiply or divide, convert to `K` or use the difference unit, as in
`reg.J / reg.delta_degC`. In a string such as `"4184 J/kg/degC"`, `degC` is
always a difference.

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

NumPy functions that Dimensa does not know raise a `TypeError`, so units are
never lost in silence.

## pandas

Multiply a column by its unit. The index is kept, and `.value` gives the pandas
object back:

```python
import pandas as pd

df = pd.DataFrame({'dist_km': [10.0, 30.0], 'time_hr': [2.0, 3.0]})

speed = df['dist_km'] * reg.km / (df['time_hr'] * reg.hr)
df['speed_ms'] = speed.to('m/s').value

fast = df[speed > 2 * reg.m / reg.s]     # Only the second row
print(len(fast))                         # 1
```

Columns cannot hold units, so always store `.value` in them. pandas 2.1 or later
is needed; in older versions, write the unit first: `reg.km * series`.

## SymPy

Symbols can have units:

```python
import sympy as sp

x, a = sp.symbols('x a', positive=True)
print((x * reg.km).to('m'))              # 1000.0*x m
```

And a formula evaluated with quantities checks its own dimensions:

```python
speed = sp.lambdify([x, a], sp.sqrt(2 * a * x))
v = speed(5 * reg.m, 10 * reg.m / reg.s**2)
print(f"{v.to('m/s'):.2f}")              # 10.00 m/s
```

To differentiate, integrate or solve, work on the expression (`q.value`) and
multiply the result by its unit.

## SciPy

SciPy only understands plain numbers. Use units inside your function, and convert
on the way in and out:

```python
from scipy import integrate

def force(position):                     # A spring of 20 N/cm
    return (20 * reg.N / reg.cm * (position * reg.m)).to('N').value

joules, _ = integrate.quad(force, 0, (10 * reg.cm).to('m').value)
print(f"{joules * reg.J:.2f}")           # 10.00 J
```

If a library turns a quantity into plain numbers, you get a
`UnitStrippedWarning`.

## Solved problems

**Heating water.** How long does a 2 kW kettle take to heat 1.5 L of water from
20 °C to 100 °C?

```python
mass = 1.5 * reg.L * (1 * reg.kg / reg.L)
heat = mass * reg.parse("4184 J/kg/degC") * (100 * reg.degC - 20 * reg.degC)
time = heat / (2 * reg.kW)
print(f"{heat.to('kJ'):.0f}")            # 502 kJ
print(f"{time.to('min'):.1f}")           # 4.2 min
```

**Pump power.** Moving 40 L/min against 250 kPa, with an efficiency of 60 %:

```python
power = (40 * reg.L / reg.min) * (250 * reg.kPa) / 0.6
print(f"{power.to('W'):.0f}")            # 278 W
```

**Orbital speed.** How fast does a satellite move 400 km above the Earth?

```python
earth_mass, radius = 5.972e24 * reg.kg, 6371 * reg.km + 400 * reg.km
v = np.sqrt(constants.G * earth_mass / radius)
print(f"{v.to('km/s'):.2f}")             # 7.67 km/s
```

Complete programs, in [`examples/`](https://github.com/EdgarConD/Dimensa/tree/main/examples):

| Example | Problem |
|---|---|
| `demo.py` | A quick tour |
| `fluid_mechanics_example.py` | Motor power of a pump |
| `heat_transfer_example.py` | Heat flux at the bottom of a pan |
| `skydiver_example.py` | Free fall with air drag, using SymPy and SciPy, checked against the exact solution |

## Available units

| Quantity | Units |
|---|---|
| Length | `m` `meter` `inch` `ft` `yd` `mile` `nmi` `angstrom` `au` `ly` |
| Area | `ha` `acre` |
| Volume | `L` `l` `liter` `gallon` `quart` `pint` `cup` `floz` |
| Mass | `kg` `g` `gram` `t` `tonne` `lb` `oz` |
| Time | `s` `second` `min` `minute` `h` `hr` `hour` `day` `week` `year` |
| Frequency | `Hz` `hertz` |
| Speed | `kph` `mph` `knot` |
| Temperature | `K` `kelvin` `degC` `celsius` `degF` `fahrenheit` `degR` `rankine` |
| Force | `N` `newton` `kgf` `lbf` `dyn` |
| Pressure | `Pa` `pascal` `kPa` `bar` `atm` `psi` `mmHg` `torr` |
| Energy | `J` `joule` `Wh` `cal` `BTU` `eV` |
| Power | `W` `watt` `hp` `cv` |
| Electric current | `A` `ampere` |
| Electric charge | `coulomb` `Ah` |
| Voltage | `V` `volt` |
| Resistance, conductance | `ohm` `Ω` `S` `siemens` |
| Capacitance, inductance | `farad` `H` `henry` |
| Magnetism | `T` `tesla` `Wb` `weber` |
| Amount of substance | `mol` `mole` |
| Luminous intensity | `cd` `candela` |
| Angle | `rad` `radian` `deg` `degree` |

All of them accept SI prefixes, short (`k`, `m`, `u`, `n`, …) or long (`kilo`,
`milli`, `micro`, `nano`, …): `reg.mL`, `reg.kWh`, `reg.kcal`, `reg.um`.

Volumes are US units, `hp` is mechanical, `cv` is metric horsepower and `cal` is
4.184 J.

## Good to know

- **Everything after a `/` divides:** `"J/kg K"` means `J/(kg K)`. Use
  parentheses if in doubt.
- **`C` and `F` are temperatures.** Write `coulomb` and `farad` in full.
- **There is no `rpm`**, because `Hz` and `rad/s` are both `1/s` in the SI and one of
  the conversions would be wrong. [Define it](#define-your-own-units) the way you need.
- **Use arrays for large calculations.** An operation takes a few microseconds,
  whether it is on one number or on a small array.
- **Angles are dimensionless**, as in the SI, so `rad/s` and `1/s` are compatible.
- **Equality allows for rounding error**, so `3 * reg.ft == 1 * reg.yd`. For that
  reason, quantities cannot be dictionary keys.
- **`plt.plot` and `plt.scatter` accept quantities** with a warning. `plt.bar`
  needs `q.value`.

## Development

```bash
git clone https://github.com/EdgarConD/Dimensa
cd Dimensa
pip install -e ".[test]"
pytest
```

The tests also run every example in this README and check its output.

## License

[MIT](https://github.com/EdgarConD/Dimensa/blob/main/LICENSE)
