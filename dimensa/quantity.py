import numbers
import re
import sys
import warnings

from .latex import quantity_latex

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None

# Relative tolerance for comparisons, so that float rounding inside the
# conversion factors does not make e.g. 3 ft differ from 1 yd.
_REL_TOL = 1e-12
_SCALE = 1 + _REL_TOL


class UnitStrippedWarning(UserWarning):
    """A quantity was turned into a plain array, losing its units."""


def _is_sympy(value):
    """True for a SymPy expression or matrix, without importing sympy."""
    sp = sys.modules.get('sympy')
    return sp is not None and isinstance(value, (sp.Expr, sp.MatrixBase))


def _is_uncertain(value):
    """True for a number with uncertainty, without importing uncertainties."""
    module = sys.modules.get('uncertainties')
    return module is not None and isinstance(value, module.UFloat)


def make_uncertain(value, error):
    """A number with uncertainty, or a plain one if the error is zero."""
    from uncertainties import ufloat
    if not error >= 0:
        raise ValueError("The uncertainty must be a positive number")
    return ufloat(value, error) if error else value


def _is_pandas(value):
    """True for a Series, DataFrame or Index, without importing pandas."""
    pd = sys.modules.get('pandas')
    return pd is not None and isinstance(value, (pd.Series, pd.DataFrame, pd.Index))


def _is_array(value):
    return (HAS_NUMPY and isinstance(value, np.ndarray)) or _is_pandas(value)


def _has_objects(value):
    """True if a pandas object holds Python objects, such as Quantity instances."""
    dtypes = value.dtypes if value.ndim == 2 else [value.dtype]
    return any(dtype == object for dtype in dtypes)


def _is_plain(value):
    """True for unitless operands: numbers, lists, numpy, pandas and sympy objects."""
    return (isinstance(value, (numbers.Number, list))
            or (HAS_NUMPY and isinstance(value, np.ndarray))
            or _is_sympy(value)
            or _is_uncertain(value)
            or (_is_pandas(value) and not _has_objects(value)))


def _apply(func, a, b):
    """Compute func(a, b), element by element for lists when numpy is missing."""
    if HAS_NUMPY:
        a = np.array(a) if isinstance(a, list) else a
        b = np.array(b) if isinstance(b, list) else b
        return func(a, b)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise ValueError("List lengths differ")
        return [func(x, y) for x, y in zip(a, b)]
    if isinstance(a, list):
        return [func(x, b) for x in a]
    if isinstance(b, list):
        return [func(a, y) for y in b]
    return func(a, b)


def _close(a, b):
    if _is_sympy(a) or _is_sympy(b):
        if a == b:
            return True
        sp = sys.modules['sympy']
        if b == 0 or isinstance(a, sp.MatrixBase) or isinstance(b, sp.MatrixBase):
            return False
        ratio = sp.simplify(a / b)
        return bool(ratio.is_number and abs(ratio - 1) <= _REL_TOL)
    if _is_array(a) or _is_array(b):
        if np.iscomplexobj(a) or np.iscomplexobj(b):
            return np.isclose(a, b, rtol=_REL_TOL, atol=0.0)
        # The same as _less_equal both ways, sharing the products
        a_up, b_up = a * _SCALE, b * _SCALE
        return ((a <= b_up) | (a_up <= b)) & ((b <= a_up) | (b_up <= a))
    # Strictly less, or -inf would be close to inf
    return bool(a == b or abs(a - b) < _REL_TOL * min(abs(a), abs(b)))


def _less(a, b):
    if _is_sympy(a) or _is_sympy(b):
        return False if _close(a, b) else a < b
    # Scaling up covers both signs: it matters for a if positive, for b if negative
    return (a * _SCALE < b) & (a < b * _SCALE)


def _less_equal(a, b):
    if _is_sympy(a) or _is_sympy(b):
        return True if _close(a, b) else a <= b
    return (a <= b * _SCALE) | (a * _SCALE <= b)


def _not(value):
    if isinstance(value, list):
        return [not v for v in value]
    if _is_array(value):
        return ~value
    return not value


class Quantity:
    """
    A value (number, list, numpy array, pandas object or sympy
    expression) with units.

    Units are kept as written, as {unit: exponent}. The registry knows the
    factor and the base dimensions of each one, and every conversion, sum and
    comparison goes through those.

    A quantity whose only unit has an offset (degC, degF) is an *absolute*
    temperature. Differences use the matching 'delta_' unit (delta_degC), and
    so does any offset unit that is part of a compound unit such as J/degC.
    """

    # Makes pandas (2.1+) leave series * quantity to Quantity, which keeps the units
    __pandas_priority__ = 5000
    # The same for sympy (its own expressions have 10)
    _op_priority = 1000

    def __init__(self, value, unit, registry):
        if HAS_NUMPY and isinstance(value, list):
            self.value = np.array(value)
        else:
            self.value = value
        self.registry = registry

        if not isinstance(unit, (str, dict)):
            raise TypeError("Unit must be a string or dictionary")
        # Shared between quantities: never modify it in place
        self._units = registry.normalize_units(unit)

    # --- Dimensional helpers ---

    def is_single_unit(self):
        return list(self._units.values()) == [1]

    def _is_absolute(self):
        return self._offset() != 0

    def _is_delta(self):
        return self.registry.unit_info(self._units).delta

    def _offset(self):
        return self.registry.unit_info(self._units).offset

    def _factor(self):
        return self.registry.unit_info(self._units).factor

    def dimensions(self):
        """Exponents of the base dimensions, e.g. {'meter': 1, 'second': -2}."""
        return dict(self.registry.unit_info(self._units).dims)

    def _check_dimensions(self, other):
        dims = self.registry.unit_info(self._units).dims
        other_dims = other.registry.unit_info(other._units).dims
        if dims != other_dims:
            raise ValueError(f"Incompatible dimensions: {dims} vs {other_dims}")

    def _mixes_delta(self, other):
        return (self._is_delta() and other._is_absolute()) or (
            self._is_absolute() and other._is_delta())

    def _base_value(self):
        """Value in base units, with the offset applied."""
        factor, offset = self._factor(), self._offset()
        return _apply(lambda v, f: v * f + offset, self.value, factor)

    def _value_in(self, target):
        """Value expressed in the units of another Quantity."""
        if self._units == target._units:
            return self.value
        self._check_dimensions(target)
        if self._mixes_delta(target):
            raise ValueError(
                "Cannot convert between an absolute temperature and a temperature difference")
        if self._offset() == target._offset():
            ratio = self._factor() / target._factor()
            return _apply(lambda v, r: v * r, self.value, ratio)
        offset, factor = target._offset(), target._factor()
        return _apply(lambda v, f: (v - offset) / f, self._base_value(), factor)

    def _require_not_absolute(self, operation):
        if self._is_absolute():
            unit = next(iter(self._units))
            raise ValueError(
                f"Cannot {operation} an absolute temperature in {unit}: convert it with "
                f".to('K'), or use '{self.registry.delta_unit(unit)}' for a difference")

    def to(self, target_unit):
        """Convert to other units, given as a string ('km/hr') or a dict."""
        if not isinstance(target_unit, (str, dict)):
            raise TypeError("Target unit must be string or dict")
        target = Quantity(1, target_unit, self.registry)
        value = self._value_in(target)
        if value is self.value and hasattr(value, 'copy'):
            value = value.copy()
        return Quantity(value, target._units, self.registry)

    # --- Uncertainty ---

    @property
    def nominal(self):
        """The central value, without its uncertainty."""
        value = self.value.nominal_value if _is_uncertain(self.value) else self.value
        return Quantity(value, self._units, self.registry)

    @property
    def uncertainty(self):
        """The standard uncertainty, as a quantity; zero if the value is exact."""
        error = self.value.std_dev if _is_uncertain(self.value) else 0.0
        return Quantity(error, self._difference()._units, self.registry)

    # --- Numpy protocol (only used when numpy is installed) ---

    def __array__(self, dtype=None, copy=None):
        """Convert to a numpy array, warning that the units are lost"""
        if self._units:
            warnings.warn(
                f"The unit '{self._unit_str()}' is lost when converting to a plain array; "
                "use .to(unit).value to choose the unit", UnitStrippedWarning, stacklevel=2)
        return np.array(self.value, dtype=dtype)

    @property
    def shape(self):
        return np.shape(self.value)

    @property
    def ndim(self):
        return np.ndim(self.value)

    @property
    def size(self):
        return np.size(self.value)

    def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
        from ._numpy import array_ufunc
        return array_ufunc(ufunc, method, inputs, kwargs)

    def __array_function__(self, func, types, args, kwargs):
        from ._numpy import array_function
        return array_function(func, args, kwargs)

    # --- Container and number protocols ---

    def __len__(self):
        return len(self.value)

    def __getitem__(self, key):
        return Quantity(self.value[key], self._units, self.registry)

    def __iter__(self):
        return (Quantity(v, self._units, self.registry) for v in iter(self.value))

    def __bool__(self):
        # Needed because __len__ would otherwise decide it, and scalars have none
        q = self.nominal
        return bool(q._base_value() if q._is_absolute() else q.value)

    def __float__(self):
        return float(self._dimensionless_value())

    def _dimensionless_value(self):
        """Plain value of a dimensionless quantity (angles in radians)."""
        if self.dimensions():
            raise TypeError(f"Expected a dimensionless quantity, got units of {self._unit_str()}")
        return self._base_value() if self._units else self.value

    # --- Text ---

    def _unit_str(self):
        numerator = []
        denominator = []

        for u, exp in sorted(self._units.items()):
            text = u if abs(exp) == 1 else f"{u}^{abs(exp)}"
            (numerator if exp > 0 else denominator).append(text)

        num_str = " ".join(numerator)
        if not denominator:
            return num_str

        den_str = " ".join(denominator)
        if len(denominator) > 1:
            den_str = f"({den_str})"
        return f"{num_str or '1'}/{den_str}"

    def __str__(self):
        if _is_uncertain(self.value):
            return self._with_unit(self._uncertain_text(f"{self.value:P}"))
        return self._with_unit(str(self.value))

    def _uncertain_text(self, text):
        """Write (9.81 ± 0.02) m/s^2, where the parentheses show what the unit covers."""
        text = re.sub(r'\s*(±|\+/-)\s*', ' ± ', text)
        return f"({text})" if self._units and not text.startswith('(') else text

    def to_latex(self, digits=None):
        """LaTeX of a single value, rounded to some significant digits (6 by default)."""
        if np is not None and np.ndim(self.value) or isinstance(self.value, list):
            raise TypeError("Only a single value can be written in LaTeX")
        return quantity_latex(self, digits)

    def _repr_latex_(self):
        """How Jupyter shows a quantity. Arrays and tables keep their usual form."""
        try:
            return f"${self.to_latex()}$"
        except TypeError:
            return None

    def _with_unit(self, text):
        # Tables take several lines, so their unit goes on a line of its own
        separator = "\nUnits: " if _is_pandas(self.value) and self._units else " "
        return f"{text}{separator}{self._unit_str()}".strip()

    def __format__(self, spec):
        """Apply the format spec to the value: f"{q:.2f}" -> '1.23 m'"""
        if not spec:
            return str(self)
        if _is_pandas(self.value) and hasattr(self.value, 'to_string'):
            text = self.value.to_string(float_format=lambda v: format(v, spec))
        elif HAS_NUMPY and isinstance(self.value, np.ndarray):
            text = np.array2string(self.value, formatter={'all': lambda v: format(v, spec)})
        elif isinstance(self.value, list):
            text = "[" + ", ".join(format(v, spec) for v in self.value) + "]"
        elif _is_uncertain(self.value):
            text = self._uncertain_text(format(self.value, spec))
        else:
            text = format(self.value, spec)
        return self._with_unit(text)

    def __repr__(self):
        return f"<Quantity({self.value}, {self._units})>"

    # --- Addition and subtraction ---

    def _operand(self, other):
        """Return other as a Quantity. Plain numbers only match dimensionless ones."""
        if isinstance(other, Quantity):
            return other
        if _is_plain(other) and not self.dimensions():
            return Quantity(other, {}, self.registry)
        raise TypeError("Operands must be Quantity instances")

    def __add__(self, other):
        other = self._operand(other)
        self._check_dimensions(other)
        if other._is_absolute():
            if self._is_absolute():
                raise ValueError(
                    "Cannot add two absolute temperatures; use a 'delta_' unit or K "
                    "for the difference")
            return other + self

        value = _apply(lambda a, b: a + b, self.value, other._value_in(self._difference()))
        return Quantity(value, self._units, self.registry)

    def __sub__(self, other):
        other = self._operand(other)
        self._check_dimensions(other)
        difference = self._difference()
        if other._is_absolute():
            if not self._is_absolute():
                raise ValueError(
                    "Cannot subtract an absolute temperature from a difference; "
                    "convert both to the same scale first")
            other_value, units = other._value_in(self), difference._units
        else:
            other_value, units = other._value_in(difference), self._units
        value = _apply(lambda a, b: a - b, self.value, other_value)
        return Quantity(value, units, self.registry)

    def _difference(self):
        """Unit in which differences of this quantity are measured."""
        if self._is_absolute():
            unit = self.registry.delta_unit(next(iter(self._units)))
            return Quantity(1, {unit: 1}, self.registry)
        return self

    def __radd__(self, other):
        if isinstance(other, numbers.Number) and other == 0:
            return self  # The start value of the built-in sum()
        return self + other

    def __rsub__(self, other):
        return self._operand(other) - self

    def __neg__(self):
        return self * -1

    def __pos__(self):
        return self

    def __abs__(self):
        self._require_not_absolute("take the absolute value of")
        if _is_uncertain(self.value):
            return -self if self.value.nominal_value < 0 else self
        return self._map(abs)

    def __round__(self, ndigits=None):
        if HAS_NUMPY and isinstance(self.value, np.ndarray):
            return self._map(lambda v: np.round(v, ndigits or 0))
        return self._map(lambda v: round(v, ndigits))

    def _map(self, func):
        """Apply func to the value, element by element for plain lists."""
        value = [func(v) for v in self.value] if isinstance(self.value, list) else func(self.value)
        return Quantity(value, self._units, self.registry)

    # --- Multiplication, division and powers ---

    def _combine_units(self, other, sign):
        units = self._units.copy()
        for u, exp in other._units.items():
            units[u] = units.get(u, 0) + sign * exp
        return units

    def __mul__(self, other):
        if _is_plain(other):
            # Plain scaling must stay allowed: it is how 20 * reg.degC is built
            other_value, units = other, self._units
        elif isinstance(other, Quantity):
            self._require_not_absolute("multiply")
            other._require_not_absolute("multiply")
            other_value, units = other.value, self._combine_units(other, 1)
        else:
            return NotImplemented
        value = _apply(lambda a, b: a * b, self.value, other_value)
        return Quantity(value, units, self.registry)

    __rmul__ = __mul__

    def __truediv__(self, other):
        if _is_plain(other):
            other_value, units = other, self._units
        elif isinstance(other, Quantity):
            self._require_not_absolute("divide")
            other._require_not_absolute("divide by")
            other_value, units = other.value, self._combine_units(other, -1)
        else:
            return NotImplemented
        value = _apply(lambda a, b: a / b, self.value, other_value)
        return Quantity(value, units, self.registry)

    def __rtruediv__(self, other):
        if not _is_plain(other):
            return NotImplemented
        self._require_not_absolute("divide by")
        value = _apply(lambda a, b: a / b, other, self.value)
        return Quantity(value, {u: -e for u, e in self._units.items()}, self.registry)

    def __pow__(self, power):
        if not isinstance(power, numbers.Real):
            raise TypeError("Power must be a number")
        if power != 1:
            self._require_not_absolute("raise to a power")
        value = _apply(lambda v, p: v ** p, self.value, power)
        return Quantity(value, {u: e * power for u, e in self._units.items()}, self.registry)

    # --- Comparisons ---
    # Element-wise for arrays. Plain numbers count as dimensionless.

    def _comparable(self, other):
        """Return other as a Quantity, or None if it is some unrelated type."""
        if _is_plain(other):
            return Quantity(other, {}, self.registry)
        if _is_pandas(other):
            raise TypeError("Cannot compare a quantity with a pandas object of dtype object")
        return other if isinstance(other, Quantity) else None

    def _compare(self, func, other):
        if _is_uncertain(self.value) or _is_uncertain(other.value):
            return self.nominal._compare(func, other.nominal)
        # Same units: compare the values as they are, without rounding
        if self._units == other._units:
            return _apply(func, self.value, other.value)
        if self._is_absolute() or other._is_absolute():
            # From absolute zero, so that the tolerance also works around 0 degC
            return _apply(func, self._base_value(), other._base_value())
        return _apply(func, self.value, other._value_in(self))

    def __eq__(self, other):
        other = self._comparable(other)
        if other is None:
            return NotImplemented
        if self.dimensions() != other.dimensions() or self._mixes_delta(other):
            return False
        return self._compare(_close, other)

    def __ne__(self, other):
        result = self.__eq__(other)
        return result if result is NotImplemented else _not(result)

    # Equality has a tolerance, so no hash can be consistent with it
    __hash__ = None

    def _order(self, func, other):
        other = self._comparable(other)
        if other is None:
            return NotImplemented
        self._check_dimensions(other)
        if self._mixes_delta(other):
            raise ValueError(
                "Cannot compare an absolute temperature with a temperature difference")
        return self._compare(func, other)

    def __lt__(self, other):
        return self._order(_less, other)

    def __le__(self, other):
        return self._order(_less_equal, other)

    def __gt__(self, other):
        return self._order(lambda a, b: _less(b, a), other)

    def __ge__(self, other):
        return self._order(lambda a, b: _less_equal(b, a), other)
