# DimPy

A lightweight, flexible Python library for handling physical units, supporting arithmetic operations, dimensional analysis, and smart conversions.

## Features

-   **Intuitive Syntax**: `10 * reg.km` or `reg.parse("10 km")`
-   **Arithmetic**: Add, subtract, multiply, and divide quantities (`m/s`, `kg * m/s^2`).
-   **Conversions**: Easily convert between compatible units (`val.to('km')`).
-   **Dimensional Analysis**: Derived units are built on the SI base dimensions, so `N*m`, `J` and `W*s` are interchangeable, and mixing incompatible units raises an error.
-   **Comparisons**: `1 * reg.m == 100 * reg.cm`, `<`, `>=`, etc.
-   **SI Prefixes**: Automatically handles prefixes like `micro`, `giga`, `nano` (e.g. `micrometer`).
-   **Numpy Support**: Seamlessly works with Numpy arrays for high-performance calculations on vectors.
-   **Physical Constants**: Includes standard constants like Speed of Light ($c$), Gravity ($g_0$), etc.

## Installation

```bash
pip install .
```

## Usage

```python
from dimpy import UnitRegistry

# Initialize registry (loads default units)
reg = UnitRegistry()

# 1. Simple Quantity Creation
distance = 10 * reg.km
time = 0.5 * reg.hr
speed = distance / time
print(speed)                # 20.0 km / hr
print(speed.to('m/s'))      # 5.555... m / s

# 2. String Parsing
q = reg.parse("50 kg * m / s^2")
print(q)                    # 50.0 kg m/s^2
print(q.to('N'))            # 50.0 N

# 3. Array / Numpy Support
lengths = [1, 2, 3] * reg.meter
print(lengths.to('cm'))     # [100., 200., 300.] centimeter

# 4. Physical Constants
from dimpy import constants
energy = constants.h * constants.c / (500 * reg.nm)
print(energy.to('J'))

# 5. Derived Units
print((1 * reg.N * reg.m).to('J'))    # 1.0 J
print((1 * reg.L).to('m^3'))          # 0.001 m^3

# 6. Your Own Units
reg.define('bar', 'Pa', 1e5)
reg.define('volt', 'W/A')
```

### Unit Strings

Space or `*` multiplies, `^` or `**` is a power, and parentheses group:
`"W/(m^2 K)"`, `"kg*m**2/s^3"`. Everything after a `/` divides, so `"J/kg K"` is
the same as `"J/(kg K)"`.

### Numpy and Python Operators

```python
import numpy as np
x = np.array([3.0, 4.0]) * reg.m
print(np.sqrt(x ** 2))                # [3. 4.] m
print(np.mean(x), np.sum(x))          # 3.5 m 7.0 m
print(np.sin(90 * reg.deg))           # 1.0
print(x[0], len(x), -x)               # 3.0 m 2 [-3. -4.] m
print(f"{2 / 3 * reg.m:.2f}")         # 0.67 m
```

Trigonometric functions, `exp` and `log` need dimensionless input. Numpy
functions that DimPy does not support raise a `TypeError` instead of dropping the
units; use `q.value` to drop them on purpose (`plt.bar`, for example, needs it).

Other libraries may still turn a quantity into a plain array. DimPy then emits a
`UnitStrippedWarning`; avoid it with `q.to('m').value`, which also makes the unit
explicit.

### Pandas

Multiply a `Series` or `DataFrame` by a unit. The result keeps the index, and
`.value` gives the pandas object back:

```python
import pandas as pd
df = pd.DataFrame({'dist_km': [10.0, 30.0], 'time_hr': [2.0, 3.0]})

speed = df['dist_km'] * reg.km / (df['time_hr'] * reg.hr)
df['speed_ms'] = speed.to('m/s').value
print(df[speed > 2 * reg.m / reg.s])  # Only the second row
```

-   Always store `.value` in a column. pandas columns cannot hold units, so
    `df['x'] = q` and `pd.Series(q)` drop the unit (with a warning) and the index.
-   pandas 2.1 or later is needed. Older versions drop the unit in `series * unit`;
    there, write the unit first (`reg.km * series`).

### SymPy

Symbols can have units, and a formula evaluated with quantities checks its own
dimensions:

```python
import sympy as sp
x, a = sp.symbols('x a', positive=True)
print((x * reg.km).to('m'))           # 1000.0*x m

speed = sp.lambdify([x, a], sp.sqrt(2 * a * x))
v = speed(5 * reg.m, 10 * reg.m / reg.s**2)
print(f"{v.to('m/s'):.2f}")           # 10.00 m/s
```

To differentiate, integrate or solve, work on the expression (`q.value`) and
multiply the result by its unit.

### SciPy

SciPy only works with plain numbers. Use units inside your function and convert
at the border:

```python
from scipy import integrate

def force(position):                  # Spring of 20 N/cm
    return (20 * reg.N / reg.cm * (position * reg.m)).to('N').value

work = integrate.quad(force, 0, (10 * reg.cm).to('m').value)[0] * reg.J
print(f"{work:.2f}")                  # 10.00 J
```

`examples/skydiver_example.py` solves a complete problem with both libraries.

### Temperature

`degC` and `degF` are absolute temperatures. Differences use the matching
`delta_` unit (or `K`):

```python
t = 20 * reg.degC
print(t.to('K'))                      # 293.15 K
print(t + 5 * reg.delta_degC)         # 25 degC
print(30 * reg.degC - t)              # 10 delta_degC
```

Ambiguous operations raise a `ValueError`: adding two absolute temperatures, or
multiplying or dividing by one. Convert to `K` first, or use the `delta_` unit,
e.g. `reg.J / reg.delta_degC`. In a string such as `"4184 J/kg/degC"`, `degC` is
always read as a difference.

## Project Structure

-   `dimpy/`: Core package code.
-   `examples/demo.py`: Demo script.
-   `examples/fluid_mechanics_example.py`: Example solution for a pump calculation.
-   `examples/heat_transfer_example.py`: Example solution for a heat transfer problem.
-   `examples/skydiver_example.py`: Free fall with drag, using SymPy and SciPy.
-   `tests/`: Test suite. Run it with `pip install -e ".[test]"` and `pytest`.

## License

MIT
