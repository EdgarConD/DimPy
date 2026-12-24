"""
Calculations with units written as text, for quick use by people and AI agents.

    calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")

The text is parsed here and never reaches eval(). Anything that could be read in
two ways is an error that says how to write it, rather than a guess.
"""
import difflib
import math
import re

from . import constants
from .quantity import Quantity
from .registry import UnitRegistry

MAX_LENGTH = 2000
MAX_DEPTH = 50

# Names are explicit on purpose: a bare c, h or R is more often a variable that
# somebody forgot to pass than a physical constant
CONSTANTS = {
    'pi': (math.pi, 'pi'),
    'c_0': (constants.c, 'speed of light in vacuum'),
    'g_0': (constants.g_0, 'standard gravity'),
    'G_N': (constants.G, 'Newtonian constant of gravitation'),
    'h_P': (constants.h, 'Planck constant'),
    'k_B': (constants.k_B, 'Boltzmann constant'),
    'N_A': (constants.N_A, 'Avogadro constant'),
    'R_gas': (constants.R, 'molar gas constant'),
    'q_e': (constants.e, 'elementary charge'),
    'm_e': (constants.m_e, 'electron mass'),
    'm_p': (constants.m_p, 'proton mass'),
    'eps_0': (constants.epsilon_0, 'vacuum permittivity'),
    'sigma_SB': (constants.sigma, 'Stefan-Boltzmann constant'),
}

# Dimensionless input and output; angles in radians
_MATH_FUNCTIONS = {name: getattr(math, name) for name in (
    'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'sinh', 'cosh', 'tanh', 'exp',
    'log10', 'log2')}
_MATH_FUNCTIONS['ln'] = math.log

FUNCTIONS = sorted([*_MATH_FUNCTIONS, 'sqrt', 'cbrt', 'abs', 'min', 'max', 'atan2'])

# Names of quantities and the unit that expresses each one
_QUANTITIES = [
    ('length', 'm'), ('area', 'm^2'), ('volume', 'm^3'), ('mass', 'kg'), ('time', 's'),
    ('temperature', 'K'), ('electric current', 'A'), ('amount of substance', 'mol'),
    ('luminous intensity', 'cd'), ('frequency', '1/s'), ('speed', 'm/s'),
    ('acceleration', 'm/s^2'), ('force', 'N'), ('energy', 'J'), ('power', 'W'),
    ('pressure', 'Pa'), ('density', 'kg/m^3'), ('momentum', 'N*s'),
    ('volume flow', 'm^3/s'), ('mass flow', 'kg/s'), ('electric charge', 'coulomb'),
    ('voltage', 'V'), ('resistance', 'ohm'), ('conductance', 'S'), ('capacitance', 'farad'),
    ('inductance', 'H'), ('magnetic flux', 'Wb'), ('magnetic flux density', 'T'),
    ('specific heat', 'J/(kg*K)'), ('heat capacity', 'J/K'), ('specific energy', 'J/kg'),
    ('heat flux', 'W/m^2'), ('thermal conductivity', 'W/(m*K)'),
    ('heat transfer coefficient', 'W/(m^2*K)'), ('dynamic viscosity', 'Pa*s'),
    ('kinematic viscosity', 'm^2/s'),
]

# Unit names people try that are not units here
_UNIT_HINTS = {
    'rpm': "there is no rpm; for an angular speed multiply by 2*pi rad/min, "
           "for a frequency by 1/min",
    'metro': 'm', 'segundo': 's', 'minuto': 'min', 'hora': 'h', 'dia': 'day', 'día': 'day',
    'semana': 'week', 'gramo': 'g', 'kilo': 'kg', 'kilogramo': 'kg', 'tonelada': 't',
    'litro': 'L', 'pulgada': 'inch', 'pie': 'ft', 'milla': 'mile', 'libra': 'lb',
    'grado': 'deg', 'galon': 'gallon', 'pound': 'lb', 'ounce': 'oz', 'foot': 'ft',
    'feet': 'ft', 'yard': 'yd', 'sec': 's', 'litre': 'L', 'metre': 'm', 'ton': 't',
    'mi': 'mile', 'in': 'inch', 'gal': 'gallon', 'yr': 'year', 'amp': 'A', 'kmh': 'km/h',
    'km_h': 'km/h', 'calorie': 'cal', 'hectare': 'ha',
}

_SUPERSCRIPTS = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁻', '0123456789-')
_SYMBOLS = {'×': '*', '·': '*', '⋅': '*', '÷': '/', '−': '-', '–': '-', '\u03bc': 'µ', 'π': 'pi',
            '\u00a0': ' ', '°C': 'degC', '°F': 'degF', '°': 'deg'}

_NUMBER = re.compile(r'(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_NAME = re.compile(r'[^\W\d]\w*')
_EXPONENT = r'(?:(?:\^|\*\*)(?:-?\d+(?:\.\d+)?|\(\s*-?\d+(?:\.\d+)?\s*\)))?'
_UNIT = re.compile(r'(?P<name>[^\W\d]\w*)\b(?!\s*\()' + _EXPONENT)
_UNIT_GROUP = re.compile(
    r'\(\s*' + _UNIT.pattern.replace('?P<name>', '?:') +
    r'(?:\s*[*/\s]\s*' + _UNIT.pattern.replace('?P<name>', '?:') + r')*\s*\)' + _EXPONENT)


class CalcError(ValueError):
    """
    A calculation that cannot be done as written.

    kind is one of 'syntax', 'ambiguous', 'unknown_name', 'dimensions',
    'temperature' and 'math'; hint says how to fix it, if known.
    """

    def __init__(self, kind, message, hint=None):
        super().__init__(f"{message}. {hint}" if hint else message)
        self.kind = kind
        self.message = message
        self.hint = hint


def _default_registry():
    global _registry
    if _registry is None:
        _registry = UnitRegistry()
    return _registry


_registry = None


# --- Describing dimensions ---

def _describe(quantity):
    """'force (N)', or the bare units when the quantity has no usual name."""
    dims = quantity.dimensions()
    if not dims:
        return 'a plain number'
    for name, unit in _QUANTITIES:
        if quantity.registry.Quantity(1, unit).dimensions() == dims:
            return f"{name} ({unit})"
    return _si_unit(dims, quantity.registry)


def _si_unit(dims, registry):
    names = {'meter': 'm', 'second': 's', 'ampere': 'A', 'kelvin': 'K', 'mole': 'mol',
             'candela': 'cd'}
    return registry.Quantity(1, {names.get(d, d): e for d, e in dims.items()})._unit_str()


def _suggest(name, registry, extra=()):
    singular = name[:-1] if name.endswith('s') and len(name) > 2 else name
    for candidate in (name, singular, name.lower(), singular.lower()):
        if candidate in _UNIT_HINTS:
            hint = _UNIT_HINTS[candidate]
            return hint[0].upper() + hint[1:] if ' ' in hint else f"Did you mean '{hint}'?"
        if candidate != name and registry.resolve_unit(candidate):
            return f"Did you mean '{candidate}'?"
    close = difflib.get_close_matches(name, [*extra, *CONSTANTS, *FUNCTIONS, *registry._units], 3, 0.7)
    return "Did you mean " + " or ".join(f"'{c}'" for c in close) + "?" if close else None


# --- Parser ---

class _Parser:
    """
    Recursive descent parser that computes as it reads.

    Each rule returns (value, text, is_atom): the value as a Quantity, and the
    text it was understood as, with the units in brackets.
    """

    def __init__(self, text, variables, registry):
        for symbol, plain in _SYMBOLS.items():
            text = text.replace(symbol, plain)
        self.text = re.sub('[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+',
                           lambda m: f"^({m.group().translate(_SUPERSCRIPTS)})", text)
        self.variables = variables
        self.registry = registry
        self.pos = 0
        self.depth = 0

    # Reading

    def skip(self):
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1

    def peek(self):
        self.skip()
        return self.text[self.pos:self.pos + 1]

    def take(self, *symbols):
        self.skip()
        for symbol in symbols:
            if self.text.startswith(symbol, self.pos):
                self.pos += len(symbol)
                return symbol
        return None

    def match(self, pattern):
        self.skip()
        match = pattern.match(self.text, self.pos)
        if match:
            self.pos = match.end()
        return match

    def is_unit(self, name):
        return self.registry.resolve_unit(name)

    def quantity(self, value, unit=''):
        return self.registry.Quantity(value, unit)

    # Rules, from the loosest to the tightest

    def parse(self):
        if not self.peek():
            raise CalcError('syntax', "The expression is empty")
        result = self.sum()
        if self.peek():
            self.unexpected()
        return result

    def unexpected(self):
        rest = self.text[self.pos:].strip()
        if not rest:
            raise CalcError('syntax', "The expression ends too early")
        if rest[0] == ',':
            raise CalcError('syntax', "Unexpected ','",
                            "Write decimals with a point and no thousands separator: 1234.5")
        if rest[0] == ')':
            raise CalcError('syntax', "There is a ')' without its '('")
        if rest[0].isalnum() or rest[0] in '(_.':
            raise CalcError('syntax', f"Missing operator before '{rest[:20]}'",
                            "Write every multiplication with *")
        raise CalcError('syntax', f"Unexpected '{rest[:20]}'")

    def sum(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError('syntax', "Too many nested parentheses")
        value, text, atom = self.product()
        while True:
            op = self.take('+', '-')
            if not op:
                self.depth -= 1
                return value, text, atom
            other, other_text, other_atom = self.product()
            if value.dimensions() != other.dimensions():
                verb = 'add' if op == '+' else 'subtract'
                raise CalcError('dimensions', f"Cannot {verb} {_describe(value)} and "
                                f"{_describe(other)}: {text} {op} {other_text}")
            value = value + other if op == '+' else value - other
            if op == '-' and not other_atom:
                other_text = f"({other_text})"
            text, atom = f"{text} {op} {other_text}", False

    def product(self):
        value, text, atom = self.signed()
        while True:
            self.skip()
            if self.text.startswith('**', self.pos):
                return value, text, atom
            op = self.take('*', '/')
            if not op:
                return value, text, atom
            other, other_text, other_atom = self.signed()
            value = value * other if op == '*' else value / other
            text = text if atom else f"({text})"
            other_text = other_text if other_atom else f"({other_text})"
            text, atom = f"{text} {op} {other_text}", False

    def signed(self):
        sign = self.take('-', '+')
        if not sign:
            return self.power()
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError('syntax', "Too many signs")
        value, text, atom = self.signed()
        self.depth -= 1
        if sign == '+':
            return value, text, atom
        return -value, f"-{text}" if atom else f"-({text})", False

    def power(self):
        value, text, atom, can_have_unit = self.atom()
        if self.take('^', '**'):
            exponent, exponent_text = self.exponent()
            base = value.value if not value._units else None
            if base is not None and base < 0 and exponent != int(exponent):
                raise CalcError('math', f"Cannot raise a negative number to {exponent:g}")
            value = value ** exponent
            text, atom = f"{text if atom else f'({text})'}^{exponent_text}", True
            if self.take('^', '**'):
                raise CalcError('ambiguous', "Two powers in a row", "Group them with parentheses")
        if can_have_unit:
            unit = self.unit()
            if unit:
                if value.dimensions():
                    raise CalcError('ambiguous', f"'{text}' already has units before [{unit}]",
                                    "Write every multiplication with *")
                value = self.quantity(float(value), unit)
                text, atom = f"{text if atom else f'({text})'} [{unit}]", True
        return value, text, atom

    def exponent(self):
        sign = -1 if self.take('-') else 1
        number = self.match(_NUMBER)
        if number:
            return sign * float(number.group()), f"{'-' if sign < 0 else ''}{number.group()}"
        value, text, _, _ = self.atom()
        if value.dimensions():
            raise CalcError('dimensions', f"An exponent must be a plain number, not {_describe(value)}")
        return sign * float(value), f"({'-' if sign < 0 else ''}{text})"

    def atom(self):
        """Returns also whether a unit may follow: after a number or parentheses."""
        if self.take('('):
            value, text, atom = self.sum()
            if not self.take(')'):
                self.unexpected() if self.peek() else None
                raise CalcError('syntax', "There is a '(' without its ')'")
            return value, text, atom, True

        number = self.match(_NUMBER)
        if number:
            text = number.group()
            value = float(text)
            if self.take('%'):
                return self.quantity(value / 100), f"{text}%", True, False
            if self.peek() == '^' or self.text.startswith('**', self.pos):
                return self.quantity(value), text, True, True
            unit = self.unit()
            if unit:
                return self.quantity(value, unit), f"{text} [{unit}]", True, False
            return self.quantity(value), text, True, False

        name = self.match(_NAME)
        if not name:
            self.unexpected()
        name = name.group()
        if self.peek() == '(' and name not in self.variables:
            return self.function(name)
        if name in self.variables:
            return self.variables[name], name, True, False
        if name in CONSTANTS:
            constant = CONSTANTS[name][0]
            if not isinstance(constant, Quantity):
                return self.quantity(constant), name, True, False
            return self.quantity(constant.value, constant._units), name, True, False
        if name in FUNCTIONS:
            raise CalcError('syntax', f"'{name}' is a function", f"Write {name}(...)")
        if self.is_unit(name):
            raise CalcError(
                'ambiguous', f"'{name}' is not a variable here, and as a unit it needs a number",
                f"Pass a value for the variable {name}, or write 1 {name} for the unit. Join "
                "units without spaces around * and /, as in 5 km/h" + self.constant_hint(name))
        raise CalcError('unknown_name', f"Unknown name '{name}'",
                        _suggest(name, self.registry, self.variables) or f"Pass a value for {name}")

    @staticmethod
    def constant_hint(name):
        matches = [c for c in CONSTANTS if c.split('_')[0] == name and '_' in c]
        return "".join(f". For the {CONSTANTS[c][1]}, use {c}" for c in matches)

    def function(self, name):
        if name in ('log', 'lg'):
            raise CalcError('ambiguous', f"'{name}' can be natural or base 10", "Use ln or log10")
        if name not in FUNCTIONS:
            raise CalcError('unknown_name', f"Unknown function '{name}'",
                            _suggest(name, self.registry) or "Available: " + ", ".join(FUNCTIONS))
        self.take('(')
        args, texts = [], []
        while True:
            value, text, _ = self.sum()
            args.append(value)
            texts.append(text)
            if not self.take(','):
                break
        if not self.take(')'):
            self.unexpected() if self.peek() else None
            raise CalcError('syntax', f"'{name}(' is missing its ')'")
        return self.call(name, args), f"{name}({', '.join(texts)})", True, True

    def call(self, name, args):
        expected = {'min': None, 'max': None, 'atan2': 2}.get(name, 1)
        if expected and len(args) != expected:
            raise CalcError('syntax', f"{name}() takes {expected} argument{'s' * (expected > 1)}, "
                            f"not {len(args)}")
        x = args[0]
        for other in args[1:]:
            if other.dimensions() != x.dimensions():
                raise CalcError('dimensions', f"{name}() needs values of the same kind, not "
                                f"{_describe(x)} and {_describe(other)}")
        if name in ('min', 'max'):
            return min(args) if name == 'min' else max(args)
        if name == 'atan2':
            return self.quantity(math.atan2(x.value, args[1]._value_in(x)))
        if name == 'abs':
            return abs(x)
        if name == 'sqrt':
            if x.value < 0:
                raise CalcError('math', "Square root of a negative number")
            return x ** 0.5
        if name == 'cbrt':
            root = abs(x) ** (1 / 3)
            return -root if x.value < 0 else root
        if x.dimensions():
            raise CalcError('dimensions', f"{name}() needs a plain number or an angle, not {_describe(x)}")
        return self.quantity(_MATH_FUNCTIONS[name](float(x)))

    # Units

    def unit(self):
        """
        Read the unit after a number. It goes on while the units are joined by
        spaces or by a tight * or /, so 10 km / 2 h is (10 km) / (2 h).
        """
        if self.take('['):
            end = self.text.find(']', self.pos)
            if end < 0:
                raise CalcError('syntax', "There is a '[' without its ']'")
            unit = self.text[self.pos:end].strip()
            self.pos = end + 1
            return self.checked(unit)

        self.skip()
        start = self.pos
        first = _UNIT.match(self.text, self.pos)
        if not first:
            return None
        name = first.group('name')
        if not self.is_unit(name):
            if name in self.variables or name in CONSTANTS or name in FUNCTIONS:
                self.unexpected()
            raise CalcError('unknown_name', f"Unknown unit '{name}'", _suggest(name, self.registry))
        self.pos = first.end()

        divided = spaced_after_division = starred_after_division = False
        while self.pos < len(self.text):
            joint = re.compile(r'\s+(?=[^\W\d]|\()|\*(?!\*)(?=\S)|/(?=\S)').match(self.text, self.pos)
            if not joint:
                break
            part = _UNIT_GROUP.match(self.text, joint.end()) or _UNIT.match(self.text, joint.end())
            if not part or (part.group()[0] == '(' and joint.group().isspace()):
                break
            names = [n for n in re.findall(r'[^\W\d]\w*', part.group())]
            if not all(self.is_unit(n) for n in names):
                break
            clash = [n for n in names if n in self.variables]
            if clash:
                self.clash(clash[0], self.text[start:part.end()])
            if joint.group() == '/':
                divided = True
            elif divided and joint.group() == '*':
                starred_after_division = True
            elif divided:
                spaced_after_division = True
            self.pos = part.end()

        unit = self.text[start:self.pos]
        if starred_after_division:
            raise CalcError('ambiguous', f"'{unit}' can be read in two ways",
                            "Group the units, as in J/(kg*K), or write W/m^2*K as [W K/m^2]")
        if spaced_after_division and '/' in unit.split('/', 1)[1]:
            raise CalcError('ambiguous', f"'{unit}' can be read in two ways",
                            "Group the units with parentheses, as in J/(kg K)")
        if name in self.variables and unit == name:
            self.clash(name, unit)
        if self.peek() == '^' or self.text.startswith('**', self.pos):
            raise CalcError('ambiguous', f"It is not clear what the power after '{unit}' applies to",
                            "Write (5 m)^2 or 5 m^2")
        return self.checked(unit)

    def clash(self, name, unit):
        raise CalcError('ambiguous', f"In '{unit}', '{name}' can be the variable or the unit",
                        f"Rename the variable, or write [{unit}] if you mean the unit")

    def checked(self, unit):
        """Validate a unit and return it as it was understood."""
        return _parse_unit(unit, self.registry)._unit_str() or unit


def _parse_unit(unit, registry):
    """A Quantity of 1 with the given unit, or a CalcError that helps."""
    for symbol, plain in _SYMBOLS.items():
        unit = unit.replace(symbol, plain)
    unit = re.sub('[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+', lambda m: f"^({m.group().translate(_SUPERSCRIPTS)})", unit)
    try:
        return registry.Quantity(1.0, unit)
    except ValueError as error:
        unknown = re.match(r"Unknown unit: (.*)", str(error))
        if unknown:
            raise CalcError('unknown_name', f"Unknown unit '{unknown.group(1)}'",
                            _suggest(unknown.group(1), registry)) from None
        raise CalcError('syntax', str(error)) from None


# --- Results ---

def _tidy(q):
    """Express a result in a usual unit when its own are a mix, like kg m/s^2."""
    units, registry = q._units, q.registry
    if len(units) < 2 and list(units.values()) in ([], [1]):
        return q
    dims = q.dimensions()
    if not dims:
        return q.to('')
    bases = [d for u in units for d in registry.Quantity(1, {u: 1}).dimensions()]
    only_base = all(len(registry.Quantity(1, {u: 1}).dimensions()) <= 1 for u in units)
    repeated = len(bases) != len(set(bases))
    if units == {'N': 1, 'm': 1}:
        return q  # Could be a torque
    if repeated or only_base:
        for _, unit in _QUANTITIES:
            # Units like km/h are fine as they are; only a mix like J/N is not
            if (repeated or unit.isalpha()) and registry.Quantity(1, unit).dimensions() == dims:
                return q.to(unit)
    return q.to(_si_unit(dims, registry)) if repeated else q


def _convert(q, to):
    target = _parse_unit(to, q.registry)
    if q.dimensions() == target.dimensions():
        return q.to(target._units)
    missing = target / q if not (target._is_absolute() or q._is_absolute()) else None
    hint = None
    if missing is not None and q.dimensions():
        for verb, factor in (('multiply', missing), ('divide', 1 / missing)):
            described = _describe(factor)
            if described[-1] == ')' and any(described == f"{n} ({u})" for n, u in _QUANTITIES):
                hint = f"To get {_describe(target)}, {verb} by {described}"
                break
    raise CalcError('dimensions', f"The result is {_describe(q)}, not {_describe(target)}", hint)


def _library_error(error):
    """Turn a ValueError of Quantity or math into a CalcError."""
    message = str(error)
    if 'temperature' not in message:
        return CalcError('math', message)
    message = re.split(r'[:;] (?:convert|use) ', message)[0]
    return CalcError('temperature', message, "degC and degF are absolute: use K in products, "
                     "and K or delta_degC for a difference")


def _evaluate(expression, to, variables, registry):
    """Returns (result, text of the expression as understood)."""
    if not isinstance(expression, str):
        raise TypeError("The expression must be a string")
    if len(expression) > MAX_LENGTH:
        raise CalcError('syntax', f"The expression is longer than {MAX_LENGTH} characters")

    values = {}
    for name, value in variables.items():
        if not _NAME.fullmatch(name):
            raise CalcError('syntax', f"'{name}' is not a valid variable name")
        if name in CONSTANTS or name in FUNCTIONS:
            raise CalcError('ambiguous', f"'{name}' is already a constant or a function",
                            "Rename the variable")
        if isinstance(value, str):
            try:
                value, _ = _evaluate(value, None, {}, registry)
            except CalcError as error:
                raise CalcError(error.kind, f"In the variable {name}: {error.message}",
                                error.hint) from None
        elif not isinstance(value, Quantity):
            try:
                value = registry.Quantity(float(value), {})
            except (TypeError, ValueError):
                raise CalcError('syntax', f"The variable {name} must be a text or a number") from None
        values[name] = value

    try:
        result, text, _ = _Parser(expression, values, registry).parse()
        if isinstance(result.value, complex) or not math.isfinite(result.value):
            raise CalcError('math', "The result is not a finite number")
        return (_convert(result, to) if to is not None else _tidy(result)), text
    except CalcError:
        raise
    except ZeroDivisionError:
        raise CalcError('math', "Division by zero") from None
    except OverflowError:
        raise CalcError('math', "The result is too large") from None
    except ValueError as error:
        # What remains comes from Quantity and math
        raise _library_error(error) from None


def calc(expression, to=None, variables=None, registry=None, **named):
    """
    Evaluate a calculation with units and return a Quantity.

        calc("80 kg * 9.81 m/s^2", to="N")
        calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")

    Variables are texts, numbers or quantities. Raises CalcError, a ValueError
    whose message says how to fix the expression.
    """
    result, _ = _evaluate(expression, to, {**(variables or {}), **named},
                          registry or _default_registry())
    return result


def calculate(expression, to=None, variables=None, registry=None):
    """
    Like calc, but returns a dict ready for JSON and never raises CalcError.

    'interpreted_as' shows how the expression was read, with units in brackets.
    """
    registry = registry or _default_registry()
    try:
        q, text = _evaluate(expression, to, variables or {}, registry)
    except CalcError as error:
        return _failure(error)
    return _answer(q, text)


def _failure(error):
    return {'ok': False, 'error': error.kind, 'message': error.message, 'hint': error.hint}


def _answer(q, text):
    return {
        'ok': True,
        'result': f"{q:.10g}",
        'value': float(q.value),
        'unit': q._unit_str(),
        'kind': _describe(q).rsplit(' (', 1)[0] if q.dimensions() else 'dimensionless',
        'interpreted_as': text,
    }


def convert(value, from_unit, to_unit, registry=None):
    """Convert a plain value between units. Returns the same dict as calculate."""
    registry = registry or _default_registry()
    try:
        source = _parse_unit(from_unit, registry)
        q = _convert(source * float(value), to_unit)
        return _answer(q, f"{float(value):.10g} [{source._unit_str()}]")
    except CalcError as error:
        return _failure(error)
    except ValueError as error:
        return _failure(_library_error(error))


def list_units(registry=None):
    """Units by kind of quantity, plus the constants and functions of calc."""
    registry = registry or _default_registry()
    prefixed = re.compile('|'.join(sorted(registry._prefixes, key=len, reverse=True)))
    units = {}
    for name in _default_names(registry, prefixed):
        kind = _describe(registry.Quantity(1, name))
        kind = 'dimensionless and angles' if kind == 'a plain number' else kind.rsplit(' (', 1)[0]
        units.setdefault(kind, []).append(name)
    return {
        'units': units,
        'prefixes': list(registry._prefixes),
        'constants': {name: f"{meaning} = {value}" for name, (value, meaning) in CONSTANTS.items()},
        'functions': FUNCTIONS,
    }


def _default_names(registry, prefixed):
    """Unit names, without the prefixed and delta ones created on demand."""
    for name in list(registry._units):
        match = prefixed.match(name)
        base = name[match.end():] if match else None
        if name.startswith('delta_') or (base in registry._units and name not in ('kg', 'kPa', 'ft')):
            continue
        yield name
