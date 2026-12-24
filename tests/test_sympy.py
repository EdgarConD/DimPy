import pytest

from dimensa import UnitRegistry

sp = pytest.importorskip("sympy")

x, y = sp.symbols('x y', positive=True)


@pytest.fixture
def reg():
    return UnitRegistry()


def test_symbolic_values_have_units(reg):
    for q in (x * reg.m, reg.m * x):
        assert q.value == x
        assert q._units == {'m': 1}
    assert (reg.m / x)._units == {'m': 1}
    assert (x / reg.s)._units == {'s': -1}
    assert ((x * reg.m) ** 2).value == x ** 2
    assert (sp.Rational(1, 2) * reg.m).value == sp.Rational(1, 2)
    assert (sp.Matrix([x, 2]) * reg.m)._units == {'m': 1}


def test_symbolic_conversion_and_sum(reg):
    assert (x * reg.km).to('m').value == 1000.0 * x
    total = x * reg.m + 50 * reg.cm
    assert total.value.subs(x, 2) == pytest.approx(2.5)
    with pytest.raises(ValueError, match="Incompatible dimensions"):
        x * reg.m + y * reg.s
    with pytest.raises(TypeError):
        x + 1 * reg.m


def test_symbolic_comparisons(reg):
    assert x * reg.m == 100 * x * reg.cm
    assert 3 * x * reg.ft == x * reg.yd
    assert x * reg.m != 2 * x * reg.m
    assert x * reg.m != y * reg.m
    assert (x * reg.m < 2 * reg.m) == (x < 2)
    assert (x * reg.m <= 2 * reg.m) == (x <= 2)
    assert (x * reg.m > 2 * reg.m) == (x > 2)
    assert x * reg.m <= 100 * x * reg.cm
    assert not x * reg.m < 100 * x * reg.cm


def test_lambdify_checks_the_units_of_a_formula(reg):
    pytest.importorskip("numpy")
    speed = sp.lambdify([x, y], sp.sqrt(2 * x * y))
    assert speed(5 * reg.m, 10 * reg.m / reg.s ** 2).to('m/s').value == pytest.approx(10)
    with pytest.raises(ValueError, match="Incompatible dimensions"):
        sp.lambdify(x, x ** 2 + x)(3 * reg.m)
