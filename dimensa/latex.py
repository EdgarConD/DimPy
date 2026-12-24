"""LaTeX for numbers, names, units and quantities, as shown by Jupyter."""
import re
import sys

_GREEK = set("""alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho
sigma tau upsilon phi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi
Omega""".split())
_GREEK_LETTERS = dict(zip("αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ", """alpha beta gamma delta epsilon
zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega Gamma Delta
Theta Lambda Xi Pi Sigma Phi Psi Omega""".split()))
_GREEK_LETTERS['\u00b5'] = 'mu'  # The micro sign

_UNITS = {
    'degC': r'^{\circ}C', 'celsius': r'^{\circ}C', 'C': r'^{\circ}C',
    'degF': r'^{\circ}F', 'fahrenheit': r'^{\circ}F', 'F': r'^{\circ}F',
    'degR': r'^{\circ}R', 'rankine': r'^{\circ}R',
    'deg': r'^{\circ}', 'degree': r'^{\circ}', 'angstrom': r'\mathring{A}',
}


def number_latex(number, digits=None):
    """LaTeX of a number, or of the text of one: 1.5e-3 becomes 1.5 x 10^-3."""
    text = number if isinstance(number, str) else f"{number:.{digits or 6}g}"
    text = text.replace('%', r'\%')
    mantissa, separator, exponent = text.lower().partition('e')
    if not separator:
        return text
    power = f"10^{{{int(exponent)}}}"
    return power if float(mantissa) == 1 else rf"{mantissa} \times {power}"


def name_latex(name):
    """LaTeX of a variable: v_max, T1 and rho get subscripts and Greek letters."""
    base, _, subscript = name.partition('_')
    if not base:
        return r"\mathrm{" + name.replace('_', r'\_') + "}"
    trailing = re.fullmatch(r'([^\W\d]+)(\d+)', base)
    if trailing:
        base, digits = trailing.groups()
        subscript = f"{digits},{subscript}" if subscript else digits

    base = _GREEK_LETTERS.get(base, base)
    if base == 'eps':
        base = 'epsilon'
    if base in _GREEK:
        text = '\\' + base
    else:
        text = base if len(base) == 1 else rf"\mathrm{{{base}}}"
    if not subscript:
        return text
    subscript = subscript.replace('_', ',')
    if len(subscript) > 1 and not subscript.isdigit():
        subscript = rf"\mathrm{{{subscript}}}"
    return f"{text}_{{{subscript}}}"


def _unit_name(name):
    if name.startswith('delta_'):
        return r'\Delta ' + _unit_name(name[len('delta_'):])
    if name in _UNITS:
        return _UNITS[name]
    name = re.sub(r'(ohm|[\u03a9\u2126])$', r'\\Omega', name)
    # No unit starts with u, so it is always the prefix micro
    name = re.sub(r'^[uµ](?=.)', r'\\mu ', name)
    return name.replace('_', r'\_')


def unit_latex(units):
    """LaTeX of a unit, given as {unit: exponent} or as the text of _unit_str."""
    if isinstance(units, str):
        units = _read_units(units)
    if not units:
        return ""
    parts = {1: [], -1: []}
    for name, exponent in sorted(units.items()):
        text = _unit_name(name)
        if abs(exponent) != 1:
            text = f"{{{text}}}^{{{abs(exponent):g}}}" if '^' in text else f"{text}^{{{abs(exponent):g}}}"
        parts[1 if exponent > 0 else -1].append(text)
    top, bottom = (r" \cdot ".join(parts[sign]) for sign in (1, -1))
    return rf"\mathrm{{\frac{{{top or 1}}}{{{bottom}}}}}" if bottom else rf"\mathrm{{{top}}}"


def _read_units(text):
    """Read back the text written by Quantity._unit_str."""
    top, _, bottom = text.partition('/')
    units = {}
    for sign, part in ((1, top), (-1, bottom.strip('()'))):
        for term in part.split():
            name, _, exponent = term.partition('^')
            if name != '1':
                units[name] = sign * float(exponent or 1)
    return units


def quantity_latex(q, digits=None):
    """LaTeX of a quantity with a single value: a number, an uncertain one or a symbol."""
    value = q.value
    if hasattr(value, 'nominal_value'):
        text = f"{value:L}" if value.std_dev else number_latex(value.nominal_value, digits) + r" \pm 0"
        if not text.startswith(r'\left('):
            text = rf"\left({text}\right)"
    elif 'sympy' in sys.modules and isinstance(value, sys.modules['sympy'].Basic):
        text = sys.modules['sympy'].latex(value)
        if q._units and value.is_Add:
            text = rf"\left({text}\right)"
    else:
        text = number_latex(value, digits)
    unit = unit_latex(q._units)
    return rf"{text}\,{unit}" if unit else text
