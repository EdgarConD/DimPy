"""
The structure of a calculation, as read by the calculator, and its two forms:
plain text that can be read back, and LaTeX.
"""
from collections import namedtuple

from .latex import name_latex, number_latex, quantity_latex, unit_latex

# text and error as written; the error is a number, a percentage or, with
# error_unit, a number with units of its own
Num = namedtuple('Num', 'text unit error error_unit', defaults=(None, None, None))
Name = namedtuple('Name', 'name')
Neg = namedtuple('Neg', 'arg')
Chain = namedtuple('Chain', 'kind first rest')  # 'sum' or 'product'; rest: [(operator, node)]
Pow = namedtuple('Pow', 'base exponent')
Call = namedtuple('Call', 'name args')
WithUnit = namedtuple('WithUnit', 'arg unit')

_LOOSE = (Neg, Chain)  # Need parentheses inside other operations


def to_text(node):
    if isinstance(node, Num):
        unit = f" [{node.unit}]" if node.unit else ""
        if node.error is None:
            return node.text + unit
        if node.error_unit:
            return f"{node.text}{unit} ± {node.error} [{node.error_unit}]"
        return f"{node.text} ± {node.error}{unit}"
    if isinstance(node, Name):
        return node.name
    if isinstance(node, Neg):
        return f"-{_text_atom(node.arg)}"
    if isinstance(node, Pow):
        exponent = to_text(node.exponent)
        if not isinstance(node.exponent, Num):
            exponent = f"({exponent})"
        base = _text_atom(node.base)
        if isinstance(node.base, (Num, WithUnit)) and base.endswith(']'):
            base = f"({base})"
        return f"{base}^{exponent}"
    if isinstance(node, Call):
        return f"{node.name}({', '.join(map(to_text, node.args))})"
    if isinstance(node, WithUnit):
        return f"{_text_atom(node.arg)} [{node.unit}]"

    # A loop and not recursion, because these can be very long
    if node.kind == 'sum':
        text = to_text(node.first)
        for op, term in node.rest:
            text += f" {op} {_text_atom(term) if op == '-' else to_text(term)}"
        return text
    text = _text_atom(node.first)
    divided = False
    for op, factor in node.rest:
        # a * b * c is clear, but (a / b) * c is better with parentheses
        text = f"({text})" if divided else text
        text += f" {op} {_text_atom(factor)}"
        divided = op == '/'
    return text


def _text_atom(node):
    text = to_text(node)
    loose = isinstance(node, _LOOSE) or (isinstance(node, Num) and node.error is not None)
    return f"({text})" if loose else text


def to_latex(node, values=None):
    """LaTeX of a calculation, with the names in values replaced by their quantity."""
    values = values or {}

    def number(node):
        text = number_latex(node.text)
        unit = r"\," + unit_latex(node.unit) if node.unit else ""
        if node.error is None:
            return text + unit
        error = number_latex(node.error)
        if node.error_unit:
            return rf"\left({text}{unit} \pm {error}\,{unit_latex(node.error_unit)}\right)"
        return rf"\left({text} \pm {error}\right){unit}"

    def grouped(node, signs_only=False):
        """Parentheses where a product or a subtraction needs them."""
        text = render(node)
        loose = isinstance(node, Neg) or (isinstance(node, Chain) and node.kind == 'sum')
        negative = isinstance(node, Name) and node.name in values and text.startswith('-')
        return rf"\left({text}\right)" if loose or negative else text

    def render(node):
        if isinstance(node, Num):
            return number(node)
        if isinstance(node, Name):
            if node.name in values:
                return quantity_latex(values[node.name])
            return name_latex(node.name)
        if isinstance(node, Neg):
            return f"-{grouped(node.arg)}"
        if isinstance(node, Pow):
            base = render(node.base)
            simple = (isinstance(node.base, Num) and not node.base.unit and not node.base.error) or (
                isinstance(node.base, Name) and node.base.name not in values)
            if not simple:
                base = rf"\left({base}\right)"
            return f"{base}^{{{render(node.exponent)}}}"
        if isinstance(node, Call):
            return call(node)
        if isinstance(node, WithUnit):
            return rf"\left({render(node.arg)}\right)\,{unit_latex(node.unit)}"

        if node.kind == 'sum':
            text = render(node.first)
            for op, term in node.rest:
                text += f" {op} {grouped(term)}"
            return text
        first = node.first
        text = None
        for op, factor in node.rest:
            if op == '/':
                text = rf"\frac{{{render(first) if text is None else text}}}{{{render(factor)}}}"
            else:
                text = rf"{grouped(first) if text is None else text} \cdot {grouped(factor)}"
        return text

    def call(node):
        args = [render(arg) for arg in node.args]
        if node.name == 'sqrt':
            return rf"\sqrt{{{args[0]}}}"
        if node.name == 'cbrt':
            return rf"\sqrt[3]{{{args[0]}}}"
        if node.name == 'abs':
            return rf"\left|{args[0]}\right|"
        if node.name == 'exp':
            return f"e^{{{args[0]}}}"
        function = {'asin': r'\arcsin', 'acos': r'\arccos', 'atan': r'\arctan',
                    'atan2': r'\operatorname{atan2}', 'log10': r'\log_{10}',
                    'log2': r'\log_{2}'}.get(node.name, '\\' + node.name)
        return rf"{function}\left({', '.join(args)}\right)"

    return render(node)


def names_in(node):
    """Names of variables and constants that a calculation uses."""
    found, pending = set(), [node]
    while pending:
        node = pending.pop()
        if isinstance(node, Name):
            found.add(node.name)
        elif isinstance(node, Chain):
            pending += [node.first] + [term for _, term in node.rest]
        elif isinstance(node, Call):
            pending += node.args
        elif isinstance(node, Pow):
            pending += [node.base, node.exponent]
        elif isinstance(node, (Neg, WithUnit)):
            pending.append(node.arg)
    return found
