"""
Numpy integration: how each ufunc and array function treats units.

Anything not listed here raises TypeError, so that numpy never drops the units
silently. Use q.value or np.asarray(q) to drop them on purpose.
"""
import operator

import numpy as np

from .quantity import Quantity, _is_uncertain

# --- Ufuncs ---

# ufunc -> (method on the left operand, method on the right operand)
_OPERATORS = {
    np.add: ('__add__', '__radd__'),
    np.subtract: ('__sub__', '__rsub__'),
    np.multiply: ('__mul__', '__rmul__'),
    np.true_divide: ('__truediv__', '__rtruediv__'),
    np.equal: ('__eq__', '__eq__'),
    np.not_equal: ('__ne__', '__ne__'),
    np.less: ('__lt__', '__gt__'),
    np.less_equal: ('__le__', '__ge__'),
    np.greater: ('__gt__', '__lt__'),
    np.greater_equal: ('__ge__', '__le__'),
}

_UNARY = {
    np.negative: operator.neg,
    np.positive: operator.pos,
    np.absolute: abs,
    np.fabs: abs,
    np.square: lambda q: q ** 2,
    np.sqrt: lambda q: q ** 0.5,
    np.cbrt: lambda q: Quantity(np.cbrt(q.value), (_like(q, 1.0) ** (1 / 3))._units, q.registry),
    np.reciprocal: lambda q: 1 / q,
}

_ROUNDING = {np.floor, np.ceil, np.rint, np.trunc}

# Dimensionless input (angles in radians) and output
_DIMENSIONLESS = {
    np.sin, np.cos, np.tan, np.arcsin, np.arccos, np.arctan,
    np.sinh, np.cosh, np.tanh, np.arcsinh, np.arccosh, np.arctanh,
    np.exp, np.exp2, np.expm1, np.log, np.log2, np.log10, np.log1p,
}

# Plain result without units
_PLAIN = {np.isnan, np.isinf, np.isfinite, np.sign, np.signbit}

# Both operands in the same unit, which the result keeps
_SAME_UNIT = {np.maximum, np.minimum, np.fmax, np.fmin, np.hypot}


def array_ufunc(ufunc, method, inputs, kwargs):
    if method != '__call__' or kwargs:
        return NotImplemented

    if ufunc in _OPERATORS:
        left, right = inputs
        left_method, right_method = _OPERATORS[ufunc]
        if isinstance(left, Quantity):
            return getattr(left, left_method)(right)
        return getattr(right, right_method)(left)

    if ufunc is np.power:
        base, exponent = inputs
        return base ** exponent if isinstance(base, Quantity) else NotImplemented

    q = inputs[0]
    if ufunc in _UNARY:
        return _UNARY[ufunc](q)
    if ufunc in _ROUNDING:
        return _like(q, ufunc(q.value))
    if ufunc in _PLAIN:
        return ufunc(q.value)
    if ufunc in _DIMENSIONLESS:
        value = q._dimensionless_value()
        if _is_uncertain(value):
            from uncertainties import umath
            function = getattr(umath, ufunc.__name__.replace('arc', 'a'), None)
            return NotImplemented if function is None else Quantity(function(value), {}, q.registry)
        return Quantity(ufunc(value), {}, q.registry)

    if ufunc in _SAME_UNIT:
        unit, values = _common(inputs)
        if ufunc is np.hypot:
            unit._require_not_absolute("take the hypotenuse of")
        return _like(unit, ufunc(*values))
    if ufunc is np.arctan2:
        unit, values = _common(inputs)
        unit._require_not_absolute("take the angle of")
        return Quantity(ufunc(*values), {}, unit.registry)

    return NotImplemented


# --- Array functions ---

def _like(q, value):
    return Quantity(value, q._units, q.registry)


def _common(items):
    """Express all items in the units of the first Quantity among them."""
    unit = next(q for q in items if isinstance(q, Quantity))
    return unit, [unit._operand(q)._value_in(unit) for q in items]


def _keep(func):
    """The result has the units of the first argument."""
    def wrapper(a, *args, **kwargs):
        if not isinstance(a, Quantity):
            return NotImplemented
        return _like(a, func(a.value, *args, **kwargs))
    return wrapper


def _total(func):
    """Like _keep, but adding up absolute temperatures is an error."""
    def wrapper(a, *args, **kwargs):
        if not isinstance(a, Quantity):
            return NotImplemented
        a._require_not_absolute("add up")
        return _like(a, func(a.value, *args, **kwargs))
    return wrapper


def _spread(func, power=1):
    """The result is a difference between values: degC gives delta_degC."""
    def wrapper(a, *args, **kwargs):
        if not isinstance(a, Quantity):
            return NotImplemented
        units = (a._difference() ** power)._units
        return Quantity(func(a.value, *args, **kwargs), units, a.registry)
    return wrapper


def _strip(func):
    """The result has no units (an index, a shape)."""
    def wrapper(a, *args, **kwargs):
        if not isinstance(a, Quantity):
            return NotImplemented
        return func(a.value, *args, **kwargs)
    return wrapper


def _join(func):
    def wrapper(arrays, *args, **kwargs):
        # A Quantity here is one array to split along its first axis
        if isinstance(arrays, Quantity):
            return _like(arrays, func(arrays.value, *args, **kwargs))
        unit, values = _common(arrays)
        return _like(unit, func(values, *args, **kwargs))
    return wrapper


def _product(func):
    def wrapper(a, b, *args, **kwargs):
        # Multiplying the bare units applies the usual unit rules
        registry = (a if isinstance(a, Quantity) else b).registry
        a, b = [x if isinstance(x, Quantity) else Quantity(x, {}, registry) for x in (a, b)]
        units = (_like(a, 1) * _like(b, 1))._units
        return Quantity(func(a.value, b.value, *args, **kwargs), units, registry)
    return wrapper


def _where(condition, *choices):
    if isinstance(condition, Quantity) or len(choices) != 2:
        return NotImplemented
    unit, values = _common(choices)
    return _like(unit, np.where(condition, *values))


def _clip(a, a_min=None, a_max=None):
    if not isinstance(a, Quantity):
        return NotImplemented
    limits = [None if x is None else a._operand(x)._value_in(a) for x in (a_min, a_max)]
    return _like(a, np.clip(a.value, *limits))


def _linspace(start, stop, num=50, endpoint=True):
    unit, values = _common([start, stop])
    return _like(unit, np.linspace(*values, num=num, endpoint=endpoint))


def _trapezoid(func):
    def wrapper(y, x=None, dx=1.0, axis=-1):
        registry = next(q for q in (y, x, dx) if isinstance(q, Quantity)).registry
        y, step = [q if isinstance(q, Quantity) else Quantity(q, {}, registry)
                   for q in (y, dx if x is None else x)]
        # The integral uses differences of x, but y itself
        units = (_like(y, 1) * step._difference())._units
        spacing = {'dx' if x is None else 'x': step.value}
        return Quantity(func(y.value, axis=axis, **spacing), units, registry)
    return wrapper


def _closeness(func):
    def wrapper(a, b, rtol=1e-05, atol=1e-08, equal_nan=False):
        unit, values = _common([a, b])
        if isinstance(atol, Quantity):
            atol = atol._value_in(unit._difference())
        return func(*values, rtol=rtol, atol=atol, equal_nan=equal_nan)
    return wrapper


def _build_functions():
    kinds = {
        _keep: ['mean', 'nanmean', 'median', 'nanmedian', 'average', 'percentile',
                'nanpercentile', 'quantile', 'nanquantile', 'max', 'amax', 'nanmax',
                'min', 'amin', 'nanmin', 'round', 'around', 'sort', 'copy', 'reshape',
                'ravel', 'transpose', 'squeeze', 'expand_dims', 'atleast_1d',
                'atleast_2d', 'broadcast_to', 'flip', 'roll', 'repeat', 'tile'],
        _total: ['sum', 'nansum', 'cumsum', 'nancumsum', 'linalg.norm'],
        _spread: ['std', 'nanstd', 'ptp', 'diff'],
        _strip: ['argmax', 'argmin', 'argsort', 'shape', 'ndim', 'size'],
        _join: ['concatenate', 'stack', 'hstack', 'vstack'],
        _product: ['dot', 'cross'],
        _trapezoid: ['trapezoid', 'trapz'],
        _closeness: ['isclose', 'allclose'],
    }
    functions = {
        np.var: _spread(np.var, 2),
        np.nanvar: _spread(np.nanvar, 2),
        np.where: _where,
        np.clip: _clip,
        np.linspace: _linspace,
    }
    for kind, names in kinds.items():
        for name in names:
            if name == 'trapz' and hasattr(np, 'trapezoid'):
                continue  # Deprecated alias
            try:
                func = operator.attrgetter(name)(np)
            except AttributeError:
                continue  # Not in this numpy version
            functions[func] = kind(func)
    return functions


_FUNCTIONS = _build_functions()


def array_function(func, args, kwargs):
    if func not in _FUNCTIONS or kwargs.get('out') is not None:
        return NotImplemented
    return _FUNCTIONS[func](*args, **kwargs)
