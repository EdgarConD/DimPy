import re
from collections import namedtuple

from .quantity import Quantity, make_uncertain

_NUMBER = re.compile(r'[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?')

_UNIT_TOKEN = re.compile(r'''
    \s*(?:
        (?:\*\*|\^)\s*(?P<power>[-+]?(?:\d+\.?\d*|\.\d+)(?![\w.])
                       |\(\s*[-+]?(?:\d+\.?\d*|\.\d+)\s*\))
        |(?P<symbol>[*/()])
        |(?P<one>1)(?![\w.])
        |(?P<name>[^\s*/^()\d.][^\s*/^()]*)
    )
''', re.VERBOSE)

# What a combination of units amounts to in base units
UnitInfo = namedtuple('UnitInfo', 'factor dims offset delta')

_CACHE_SIZE = 1000


class UnitRegistry:
    def __init__(self, autoload=True):
        self._units = {}
        # Caches of normalize_units and unit_info, emptied when a unit is defined
        self._normalized = {}
        self._info = {}
        
        # SI Prefixes
        self._prefixes = {
            'yotta': 1e24, 'zetta': 1e21, 'exa': 1e18, 'peta': 1e15, 'tera': 1e12, 'giga': 1e9, 'mega': 1e6, 'kilo': 1e3, 'hecto': 1e2, 'deca': 10,
            'deci': 1e-1, 'centi': 1e-2, 'milli': 1e-3, 'micro': 1e-6, 'nano': 1e-9, 'pico': 1e-12, 'femto': 1e-15, 'atto': 1e-18, 'zepto': 1e-21, 'yocto': 1e-24,
            # Short forms
            'Y': 1e24, 'Z': 1e21, 'E': 1e18, 'P': 1e15, 'T': 1e12, 'G': 1e9, 'M': 1e6, 'k': 1e3, 'h': 1e2, 'da': 10,
            'd': 1e-1, 'c': 1e-2, 'm': 1e-3, 'u': 1e-6, 'µ': 1e-6, 'n': 1e-9, 'p': 1e-12, 'f': 1e-15, 'a': 1e-18, 'z': 1e-21, 'y': 1e-24
        }
        
        if autoload:
            self.load_defaults()

    def load_defaults(self):
        # The seven SI base dimensions
        self.define('meter')
        self.define('kg')
        self.define('second')
        self.define('ampere')
        self.define('kelvin')
        self.define('mole')
        self.define('candela')
        self.alias('m', 'meter')
        self.alias('s', 'second')
        self.alias('A', 'ampere')
        self.alias('K', 'kelvin')
        self.alias('mol', 'mole')
        self.alias('cd', 'candela')

        # Length
        self.define('inch', 'meter', 0.0254)
        self.define('ft', 'inch', 12)
        self.define('yd', 'ft', 3)
        self.define('mile', 'yd', 1760)
        self.define('nmi', 'm', 1852)  # Nautical mile
        self.define('angstrom', 'm', 1e-10)
        self.define('au', 'm', 149597870700)  # Astronomical unit
        self.define('ly', 'm', 9460730472580800)  # Light-year

        # Mass (prefixes apply to the gram: 'milligram', 'kilogram')
        self.define('gram', 'kg', 0.001)
        self.alias('g', 'gram')
        self.define('lb', 'kg', 0.45359237)
        self.define('oz', 'lb', 1/16)
        self.define('tonne', 'kg', 1000)
        self.alias('t', 'tonne')

        # Time
        self.define('min', 's', 60)
        self.define('hr', 'min', 60)
        self.define('day', 'hr', 24)
        self.define('week', 'day', 7)
        self.define('year', 'day', 365.25)  # Julian year
        self.alias('minute', 'min')
        self.alias('hour', 'hr')
        self.alias('h', 'hr')

        # Frequency. There is no rpm: in SI both rad/s and Hz are 1/s, so
        # whichever way it was defined, one of the conversions would be wrong
        self.define('hertz', '1/s')
        self.alias('Hz', 'hertz')

        # Speed
        self.define('kph', 'km/h')
        self.define('mph', 'mile/h')
        self.define('knot', 'nmi/h')

        # Area
        self.define('ha', 'm^2', 1e4)
        self.define('acre', 'yd^2', 4840)

        # Temperature
        self.define('celsius', 'kelvin', 1.0, 273.15)
        self.alias('degC', 'celsius')
        self.define('rankine', 'kelvin', 5/9, 0)
        self.alias('degR', 'rankine')
        self.define('fahrenheit', 'kelvin', 5/9, 255.37222222222222)
        self.alias('degF', 'fahrenheit')
        self.alias('C', 'celsius')
        self.alias('F', 'fahrenheit')

        # Force, energy and power
        self.define('newton', 'kg*m/s^2')
        self.alias('N', 'newton')
        self.define('joule', 'N*m')
        self.alias('J', 'joule')
        self.define('watt', 'J/s')
        self.alias('W', 'watt')
        self.define('dyn', 'N', 1e-5)
        self.define('kgf', 'N', 9.80665)
        self.define('lbf', 'kgf', 0.45359237)
        self.define('cal', 'J', 4.184)  # Thermochemical
        self.define('BTU', 'J', 1055.05585262)  # International Table
        self.define('eV', 'J', 1.602176634e-19)
        self.define('Wh', 'W*h')
        self.define('hp', 'ft*lbf/s', 550)  # Mechanical
        self.define('cv', 'kgf*m/s', 75)  # Metric horsepower

        # Pressure
        self.define('pascal', 'N/m^2')
        self.alias('Pa', 'pascal')
        self.define('kPa', 'pascal', 1000)
        self.define('mmHg', 'pascal', 133.3223684)
        self.define('bar', 'pascal', 1e5)
        self.define('atm', 'pascal', 101325)
        self.define('torr', 'atm', 1/760)
        self.define('psi', 'lbf/inch^2')

        # Volume
        self.define('liter', 'm^3', 0.001)
        self.alias('L', 'liter')
        self.alias('l', 'liter')
        self.define('gallon', 'inch^3', 231)  # US
        self.define('quart', 'gallon', 1/4)
        self.define('pint', 'gallon', 1/8)
        self.define('cup', 'gallon', 1/16)
        self.define('floz', 'gallon', 1/128)

        # Electricity and magnetism. C and F already are celsius and fahrenheit,
        # so coulomb and farad only have their full names
        self.define('coulomb', 'A*s')
        self.define('Ah', 'A*h')
        self.define('volt', 'W/A')
        self.alias('V', 'volt')
        self.define('ohm', 'V/A')
        self.alias('\u03a9', 'ohm')  # Greek omega
        self.alias('\u2126', 'ohm')  # Ohm sign
        self.define('siemens', 'A/V')
        self.alias('S', 'siemens')
        self.define('farad', 'coulomb/V')
        self.define('weber', 'V*s')
        self.alias('Wb', 'weber')
        self.define('tesla', 'Wb/m^2')
        self.alias('T', 'tesla')
        self.define('henry', 'Wb/A')
        self.alias('H', 'henry')

        # Angles (dimensionless in SI)
        self.define('radian', '')
        self.alias('rad', 'radian')
        self.define('degree', 'radian', 0.017453292519943295)
        self.alias('deg', 'degree')

    def define(self, unit_name, base_unit=None, factor=1.0, offset=0.0):
        """
        Define a unit.

        Without base_unit it becomes a new base dimension. Otherwise base_unit
        is any unit expression ('meter', 'kg*m/s^2', or '' for dimensionless)
        and one unit_name equals factor * base_unit (+ offset).
        """
        if base_unit is None:
            info = {'dims': {unit_name: 1}, 'factor': 1.0, 'offset': 0.0, 'delta': False}
        else:
            units = self.parse_units(base_unit)
            for u in units:
                if not self.resolve_unit(u):
                    raise ValueError(f"Unknown base unit: {u}")

            base_factor, dims = self.reduce_units(units)
            # Offsets only carry over from a single unit (degC -> celsius)
            parent = self._units[next(iter(units))] if list(units.values()) == [1] else {}
            info = {
                'dims': dims,
                'factor': factor * base_factor,
                'offset': offset * base_factor + parent.get('offset', 0.0),
                'delta': parent.get('delta', False),
            }
        self._units[unit_name] = info
        self._normalized.clear()
        self._info.clear()
        self._units.pop('delta_' + unit_name, None)  # Drop it if it is now stale

    def alias(self, alias_name, target_name):
        self.define(alias_name, target_name) # Factor 1, offset 0

    def resolve_unit(self, name):
        """Check that a unit exists, creating prefixed and 'delta_' units on demand"""
        if name in self._units:
            return True

        if name.startswith('delta_'):
            parent = name[len('delta_'):]
            if self.resolve_unit(parent) and self.get_offset(parent) != 0:
                self._units[name] = dict(self._units[parent], offset=0.0, delta=True)
                return True
            return False

        # Check prefixes
        for prefix, mp in self._prefixes.items():
            if name.startswith(prefix):
                base = name[len(prefix):]
                if base in self._units:
                    # Found it! Define it dynamically
                    self.define(name, base, mp)
                    return True
        return False

    def delta_unit(self, name):
        """Name of the unit for differences of an offset unit (degC -> delta_degC)"""
        delta = 'delta_' + name
        self.resolve_unit(delta)
        return delta

    def is_delta(self, name):
        return self._units.get(name, {}).get('delta', False)

    def reduce_units(self, units):
        """
        Reduce {unit: exponent} to base units, ignoring offsets.
        Returns (factor, {base dimension: exponent}).
        """
        factor = 1.0
        dims = {}
        for u, exp in units.items():
            info = self._units[u]
            factor *= info['factor'] ** exp
            for dim, dim_exp in info['dims'].items():
                dims[dim] = dims.get(dim, 0) + dim_exp * exp
        # Rounding hides float noise from fractional powers
        dims = {d: round(e, 10) for d, e in dims.items()}
        return factor, {d: e for d, e in dims.items() if e != 0}

    def normalize_units(self, unit):
        """
        Turn a unit string or dict into the {unit: exponent} that quantities keep.

        Checks that the units exist, and changes offset units inside a compound
        unit to their differences: J/degC becomes J/delta_degC.
        """
        key = unit if isinstance(unit, str) else tuple(unit.items())
        cached = self._normalized.get(key)
        if cached is not None:
            return cached

        units = self.parse_units(unit) if isinstance(unit, str) else unit
        units = {u: e for u, e in units.items() if e != 0}
        for u in units:
            if not self.resolve_unit(u):
                raise ValueError(f"Unknown unit: {u}")

        if list(units.values()) != [1]:
            compound = {}
            for u, exp in units.items():
                if self.get_offset(u) != 0:
                    u = self.delta_unit(u)
                compound[u] = compound.get(u, 0) + exp
            units = {u: e for u, e in compound.items() if e != 0}

        # Whole exponents as int: the square root of m^4 is m^2, not m^2.0
        units = {u: int(e) if e == int(e) else e for u, e in units.items()}
        if len(self._normalized) >= _CACHE_SIZE:
            self._normalized.clear()
        self._normalized[key] = units
        return units

    def unit_info(self, units):
        """Factor, dimensions and offset of a normalized {unit: exponent}."""
        key = tuple(units.items())
        info = self._info.get(key)
        if info is None:
            factor, dims = self.reduce_units(units)
            single = next(iter(units)) if list(units.values()) == [1] else None
            info = UnitInfo(factor, dims, self.get_offset(single), self.is_delta(single))
            if len(self._info) >= _CACHE_SIZE:
                self._info.clear()
            self._info[key] = info
        return info

    def parse_units(self, unit_str):
        """
        Parse a unit string like 'm/s^2', 'W/(m^2 K)' or 'kg * m**2 s^-1'.
        Returns {unit: exponent}.

        Space or * multiplies, ^ or ** is a power, and everything after a /
        divides, up to the end of its parentheses: 'J/kg K' is J/(kg K).
        """
        if unit_str in self._units:
            return {unit_str: 1}

        def fail(reason):
            raise ValueError(f"Cannot parse unit '{unit_str}': {reason}")

        # One [units, sign, last factor] per open parenthesis. The last factor
        # is kept apart until we know whether a power follows it.
        stack = [[{}, 1, None]]
        pending = False  # An operator is waiting for its right operand

        def flush():
            group = stack[-1]
            units, sign, factor = group
            for u, exp in (factor or {}).items():
                units[u] = units.get(u, 0) + sign * exp
            group[2] = None

        pos, text = 0, unit_str.rstrip()
        while pos < len(text):
            match = _UNIT_TOKEN.match(text, pos)
            if not match:
                fail(f"unexpected '{text[pos:].strip()}'")
            pos = match.end()
            kind, token = match.lastgroup, match.group(match.lastgroup)
            group = stack[-1]

            if kind == 'power':
                if group[2] is None or pending:
                    fail("a power needs a unit before it")
                token = token.strip('() ')
                power = float(token) if '.' in token else int(token)
                group[2] = {u: exp * power for u, exp in group[2].items()}
                flush()
            elif kind in ('name', 'one'):
                flush()
                group[2] = {token: 1} if kind == 'name' else {}
                pending = False
            elif token == '(':
                flush()
                stack.append([{}, 1, None])
                pending = True
            elif token == ')':
                if len(stack) == 1:
                    fail("unbalanced ')'")
                if pending:
                    fail("missing unit before ')'")
                flush()
                units = stack.pop()[0]
                stack[-1][2] = units
            else:
                # Only a leading / may lack a left operand, as in '5 /s'
                if pending or (token == '*' and group[2] is None and not group[0]):
                    fail(f"unexpected '{token}'")
                flush()
                if token == '/':
                    group[1] = -1
                pending = True

        if len(stack) > 1:
            fail("unbalanced '('")
        if pending:
            fail("missing unit at the end")
        flush()
        return {u: e for u, e in stack[0][0].items() if e != 0}

    def parse(self, expression):
        """
        Parse a string like '10 km/hr' or '9.81 ± 0.02 m/s^2' into a Quantity.
        The number defaults to 1.
        """
        if '±' in expression or '+/-' in expression:
            from .calculator import parse_uncertain
            return parse_uncertain(expression, self)
        expression = expression.strip()
        match = _NUMBER.match(expression)
        if match:
            return self.Quantity(float(match.group()), expression[match.end():].strip())
        return self.Quantity(1, expression)

    def measure(self, value, uncertainty, unit=''):
        """A measured value with its standard uncertainty: measure(9.81, 0.02, 'm/s^2')"""
        return self.Quantity(make_uncertain(value, uncertainty), unit)

    def __getattr__(self, name):
        # Private names are never units; copy and pickle probe for them before
        # _units exists, which would recurse forever
        if name.startswith('_'):
            raise AttributeError(f"'UnitRegistry' object has no attribute '{name}'")
        if self.resolve_unit(name):
             return self.Quantity(1, name)
        raise AttributeError(f"'UnitRegistry' object has no attribute '{name}'")
    
    def get_factor(self, unit_name):
        return self._units.get(unit_name, {}).get('factor', 1.0)
    
    def get_offset(self, unit_name):
        return self._units.get(unit_name, {}).get('offset', 0.0)
        
    def Quantity(self, value, unit):
        return Quantity(value, unit, self)
