import math
import random

import pytest

from dimensa import CalcError, UnitRegistry, calc, calculate

uncertainties = pytest.importorskip("uncertainties")
pytestmark = pytest.mark.filterwarnings("error")


@pytest.fixture
def reg():
    return UnitRegistry()


def check(q, value, error, rel=1e-6):
    assert q.nominal.value == pytest.approx(value, rel=rel)
    assert q.uncertainty.value == pytest.approx(error, rel=rel)


def test_propagation(reg):
    length, width = reg.measure(3, 0.3, 'm'), reg.measure(400, 40, 'cm')
    check((length + width).to('m'), 7, 0.5)
    check((length - width).to('m'), -1, 0.5)
    check((length * width).to('m^2'), 12, 12 * math.hypot(0.1, 0.1))
    check((length / width).to(''), 0.75, 0.75 * math.hypot(0.1, 0.1))
    check(length ** 2, 9, 1.8)
    check(2 * length, 6, 0.6)
    check(abs(-length), 3, 0.3)


def test_a_repeated_measurement_is_the_same_one(reg):
    x = reg.measure(3, 0.1, 'm')
    check(x - x, 0, 0)
    check(x + x, 6, 0.2)
    check(x * x, 9, 0.6)  # Not 0.42, as with two measurements
    check(calc("x - x", x="3 ± 0.1 m"), 0, 0)
    assert calc("x - y", x="3 ± 0.1 m", y="3 ± 0.1 m").uncertainty.value == pytest.approx(0.1414, rel=1e-3)


@pytest.mark.parametrize("text", [
    "9.81 ± 0.02 m/s^2", "9.81 +/- 0.02 m/s^2", "(9.81 ± 0.02) m/s^2", "(9.81±0.02) m/s²",
    "9.81 m/s^2 ± 2 cm/s^2", "9.81 m/s^2 ± 0.02 m/s^2",
])
def test_ways_to_write_it(reg, text):
    check(reg.parse(text), 9.81, 0.02)
    check(calc(text), 9.81, 0.02)


def test_percentages():
    check(calc("50 V ± 1%"), 50, 0.5)
    check(calc("50 ± 1% V"), 50, 0.5)


@pytest.mark.parametrize("value, error, unit, text", [
    (9.81, 0.02, 'm/s^2', "(9.810 ± 0.020) m/s^2"),
    (784.8, 1.63, 'N', "(784.8 ± 1.6) N"),
    (5, 0.5, '', "5.0 ± 0.5"),
    (1.234e-7, 5e-10, 'm', "(1.234 ± 0.005)×10⁻⁷ m"),
    (20, 0.5, 'degC', "(20.0 ± 0.5) degC"),
])
def test_text_is_rounded_and_reads_back(reg, value, error, unit, text):
    q = reg.measure(value, error, unit)
    assert str(q) == text
    again = reg.parse(text)
    assert again._units == q._units
    check(again, value, error, rel=0.03)


def test_format(reg):
    assert f"{reg.measure(9.81, 0.02, 'm'):.3f}" == "(9.810 ± 0.020) m"


def test_temperature(reg):
    t = reg.measure(20, 0.5, 'degC')
    check(t.to('K'), 293.15, 0.5)
    check(t.to('degF'), 68, 0.9)
    assert t.uncertainty._units == {'delta_degC': 1}
    check(calc("20 degC ± 1 degC"), 20, 1)
    check(calc("20 degC ± 1 K"), 20, 1)
    check(calc("a - b", a="30 ± 0.3 degC", b="20 ± 0.4 degC"), 10, 0.5)


def test_exact_values(reg):
    assert (5 * reg.m).uncertainty == 0 * reg.m
    assert (5 * reg.m).nominal == 5 * reg.m
    assert reg.measure(5, 0, 'm').value == 5
    with pytest.raises(ValueError):
        reg.measure(5, -1, 'm')


def test_comparisons_use_the_central_value(reg):
    x = reg.measure(3, 0.5, 'm')
    assert x > 299 * reg.cm
    assert x == 300 * reg.cm
    assert x < reg.measure(3.1, 0.5, 'm')
    assert x and not reg.measure(0, 1, 'm')


def test_uncertainties_numbers_can_be_used_directly(reg):
    number = uncertainties.ufloat(3, 0.1)
    check(number * reg.m, 3, 0.1)
    check(calc("2 * x", x=number), 6, 0.2)


@pytest.mark.parametrize("function, x, error", [
    ("sin", 0.5, 0.01), ("cos", 0.5, 0.01), ("tan", 0.5, 0.01), ("asin", 0.5, 0.01),
    ("atan", 0.5, 0.01), ("exp", 0.5, 0.01), ("ln", 5, 0.1), ("log10", 5, 0.1), ("log2", 5, 0.1),
    ("sqrt", 5, 0.1), ("cbrt", 5, 0.1), ("cbrt", -5, 0.1), ("abs", -5, 0.1), ("tanh", 0.5, 0.01),
])
def test_functions_against_a_numeric_derivative(function, x, error):
    def f(value):
        return float(calc(f"{function}(x)", x=value))
    slope = abs(f(x + 1e-5) - f(x - 1e-5)) / 2e-5
    check(calc(f"{function}(x)", x=f"{x} ± {error}"), f(x), slope * error, rel=1e-5)


def test_against_a_simulation():
    """Gravity from a pendulum: g = 4 pi^2 L / T^2."""
    g = calc("4 * pi^2 * L / T^2", "m/s^2", L="1.000 ± 0.002 m", T="2.007 ± 0.005 s")
    rng = random.Random(1)
    samples = [4 * math.pi**2 * rng.gauss(1, 0.002) / rng.gauss(2.007, 0.005)**2 for _ in range(50000)]
    mean = sum(samples) / len(samples)
    deviation = math.sqrt(sum((s - mean)**2 for s in samples) / len(samples))
    assert g.nominal.value == pytest.approx(mean, rel=1e-3)
    assert g.uncertainty.value == pytest.approx(deviation, rel=0.02)


@pytest.mark.parametrize("expression, kind", [
    ("5 +- 1", 'ambiguous'), ("5 ± 1^2", 'ambiguous'), ("5 m ± 2", 'ambiguous'),
    ("5 m ± 2 s", 'dimensions'), ("5 ±", 'syntax'), ("5 ± m", 'syntax'), ("pi ± 1", 'syntax'),
    ("sqrt(0 ± 1)", 'math'), ("ln(-1 ± 1)", 'math'), ("2^(3 ± 1)", 'math'), ("5 / (0 ± 1)", 'math'),
])
def test_errors(expression, kind):
    with pytest.raises(CalcError) as info:
        calc(expression)
    assert info.value.kind == kind


def test_structured_answer():
    answer = calculate("m * g", "N", {'m': "80.0 ± 0.5 kg", 'g': "9.81 ± 0.02 m/s^2"})
    assert answer['result'] == "(785 ± 5) N"
    assert answer['value'] == pytest.approx(784.8)
    assert answer['uncertainty'] == pytest.approx(784.8 * math.hypot(0.5 / 80, 0.02 / 9.81))
    assert 'uncertainty' not in calculate("80 kg * g_0")


@pytest.mark.parametrize("expression", [
    "(5 ± 1)^2", "(5 ± 1) m * 3", "2 m - 5 m ± 2 cm", "(1.234 ± 0.005)×10⁻⁷ m", "50 V ± 1% / 2",
])
def test_interpretation_gives_the_same_result(expression):
    answer = calculate(expression)
    again = calculate(answer['interpreted_as'])
    for key in ('value', 'uncertainty'):
        assert again[key] == pytest.approx(answer[key])
    assert again['unit'] == answer['unit']


def test_numpy_functions(reg):
    np = pytest.importorskip("numpy")
    check(np.sin(reg.measure(30, 1, 'deg')), 0.5, math.cos(math.pi / 6) * math.radians(1))
    check(np.sqrt(reg.measure(9, 0.6, 'm^2')), 3, 0.1)
