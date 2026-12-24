import re

from .quantity import Quantity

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

class UnitRegistry:
    def __init__(self, autoload=True):
        self._units = {}
        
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

        # Mass (prefixes apply to the gram: 'milligram', 'kilogram')
        self.define('gram', 'kg', 0.001)
        self.alias('g', 'gram')
        self.define('lb', 'kg', 0.45359237)
        self.define('oz', 'lb', 1/16)

        # Time
        self.define('min', 's', 60)
        self.define('hr', 'min', 60)
        self.define('day', 'hr', 24)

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

        # Pressure
        self.define('pascal', 'N/m^2')
        self.alias('Pa', 'pascal')
        self.define('kPa', 'pascal', 1000)
        self.define('mmHg', 'pascal', 133.3223684)

        # Volume
        self.define('liter', 'm^3', 0.001)
        self.alias('L', 'liter')
        self.alias('l', 'liter')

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
        """Parse a string like '10 km/hr' into a Quantity. The number defaults to 1."""
        expression = expression.strip()
        match = _NUMBER.match(expression)
        if match:
            return self.Quantity(float(match.group()), expression[match.end():].strip())
        return self.Quantity(1, expression)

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
