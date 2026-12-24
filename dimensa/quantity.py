import numbers
import sys
import warnings

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None

# Relative tolerance for comparisons, so that float rounding inside the
# conversion factors does not make e.g. 3 ft differ from 1 yd.
_REL_TOL = 1e-12


class UnitStrippedWarning(UserWarning):
    """A quantity was turned into a plain array, losing its units."""


def _is_sympy(value):
    """True for a SymPy expression or matrix, without importing sympy."""
    sp = sys.modules.get('sympy')
    return sp is not None and isinstance(value, (sp.Expr, sp.MatrixBase))


def _is_pandas(value):
    """True for a Series, DataFrame or Index, without importing pandas."""
    pd = sys.modules.get('pandas')
    return pd is not None and isinstance(value, (pd.Series, pd.DataFrame, pd.Index))


def _has_objects(value):
    """True if a pandas object holds Python objects, such as Quantity instances."""
    dtypes = value.dtypes if value.ndim == 2 else [value.dtype]
    return any(dtype == object for dtype in dtypes)


def _is_plain(value):
    """True for unitless operands: numbers, lists, numpy, pandas and sympy objects."""
    return (isinstance(value, (numbers.Number, list))
            or (HAS_NUMPY and isinstance(value, np.ndarray))
            or _is_sympy(value)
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
    if _is_pandas(a) or _is_pandas(b):
        # np.isclose would drop the index
        return (a == b) | (abs(a - b) <= _REL_TOL * np.minimum(abs(a), abs(b)))
    if HAS_NUMPY and (isinstance(a, np.ndarray) or isinstance(b, np.ndarray)):
        return np.isclose(a, b, rtol=_REL_TOL, atol=0.0)
    return bool(a == b or abs(a - b) <= _REL_TOL * min(abs(a), abs(b)))


def _less(a, b):
    if _is_sympy(a) or _is_sympy(b):
        return False if _close(a, b) else a < b
    return (a < b) & _not(_close(a, b))


def _less_equal(a, b):
    if _is_sympy(a) or _is_sympy(b):
        return True if _close(a, b) else a <= b
    return (a < b) | _close(a, b)


def _not(value):
    if isinstance(value, list):
        return [not v for v in value]
    if _is_pandas(value) or (HAS_NUMPY and isinstance(value, np.ndarray)):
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

        if isinstance(unit, str):
            units = registry.parse_units(unit)
        elif isinstance(unit, dict):
            units = {u: e for u, e in unit.items() if e != 0}
        else:
            raise TypeError("Unit must be a string or dictionary")

        for u in units:
            if not registry.resolve_unit(u):
                raise ValueError(f"Unknown unit: {u}")

        if list(units.values()) != [1]:
            compound = {}
            for u, exp in units.items():
                if registry.get_offset(u) != 0:
                    u = registry.delta_unit(u)
                compound[u] = compound.get(u, 0) + exp
            units = {u: e for u, e in compound.items() if e != 0}
        # Whole exponents as int: the square root of m^4 is m^2, not m^2.0
        self._units = {u: int(e) if e == int(e) else e for u, e in units.items()}

    # --- Dimensional helpers ---

    def is_single_unit(self):
        return list(self._units.values()) == [1]

    def _is_absolute(self):
        return self._offset() != 0

    def _is_delta(self):
        return self.is_single_unit() and self.registry.is_delta(next(iter(self._units)))

    def _offset(self):
        if self.is_single_unit():
            return self.registry.get_offset(next(iter(self._units)))
        return 0.0

    def _factor(self):
        return self.registry.reduce_units(self._units)[0]

    def dimensions(self):
        """Exponents of the base dimensions, e.g. {'meter': 1, 'second': -2}."""
        return self.registry.reduce_units(self._units)[1]

    def _check_dimensions(self, other):
        dims, other_dims = self.dimensions(), other.dimensions()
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
        return bool(self._base_value() if self._is_absolute() else self.value)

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
        return self._with_unit(str(self.value))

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
        # Same units: compare the values as they are, without rounding
        if self._units == other._units:
            return _apply(func, self.value, other.value)
        return _apply(func, self._base_value(), other._base_value())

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
