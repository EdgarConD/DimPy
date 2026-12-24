import math

import pytest

from dimensa import UnitRegistry, UnitStrippedWarning


@pytest.fixture
def reg():
    return UnitRegistry()


# --- Plain Python ---

def test_sign_and_rounding(reg):
    assert -(2 * reg.m) == -2 * reg.m
    assert +(2 * reg.m) == 2 * reg.m
    assert abs(-2 * reg.m) == 2 * reg.m
    assert round(1.26 * reg.m, 1).value == 1.3
    assert list(round([1.26, 2.31] * reg.m, 1).value) == [1.3, 2.3]
    assert list(abs([-1, 2] * reg.m).value) == [1, 2]
    with pytest.raises(ValueError):
        abs(-5 * reg.degC)


def test_sequence_protocol(reg):
    q = [1, 2, 3] * reg.m
    assert len(q) == 3
    assert q[0] == 1 * reg.m
    assert list(q[1:].value) == [2, 3]
    assert [x.to('cm').value for x in q] == [100, 200, 300]
    assert sum(q) == 6 * reg.m
    assert max(q) == 3 * reg.m
    for operation in (len, iter, lambda x: x[0]):
        with pytest.raises(TypeError):
            operation(1 * reg.m)


def test_truth_value(reg):
    assert 1 * reg.m
    assert not 0 * reg.m
    assert 0 * reg.degC


def test_format(reg):
    assert f"{1.23456 * reg.m:.2f}" == "1.23 m"
    assert f"{12345.678 * reg.W / reg.m ** 2:,.1f}" == "12,345.7 W/m^2"
    assert f"{5 * reg.m}" == "5 m"
    assert f"{0.5 * reg.m / reg.m:.0%}" == "50%"
    assert "1.00" in f"{[1, 2] * reg.m:.2f}"


def test_dimensionless_values(reg):
    ratio = 1 * reg.km / (1 * reg.m)
    assert float(ratio) == 1000
    assert (ratio + 1).to('').value == pytest.approx(1001)
    assert (1 + ratio).to('').value == pytest.approx(1001)
    assert (1 - ratio).to('').value == pytest.approx(-999)
    assert math.sin(90 * reg.deg) == pytest.approx(1)
    with pytest.raises(TypeError):
        float(1 * reg.m)
    with pytest.raises(TypeError):
        1 * reg.m + 1


# --- Numpy ---

@pytest.fixture
def np():
    return pytest.importorskip("numpy")


def check(q, values, units):
    import numpy
    numpy.testing.assert_allclose(q.value, values)
    assert q._units == units


def test_power_ufuncs(reg, np):
    area = np.array([4.0, 9.0]) * reg.m ** 2
    check(np.sqrt(area), [2, 3], {'m': 1})
    check(np.square(area), [16, 81], {'m': 4})
    check(np.power(area, 2), [16, 81], {'m': 4})
    check(area ** np.int64(2), [16, 81], {'m': 4})
    check(np.reciprocal(area), [1 / 4, 1 / 9], {'m': -2})
    check(np.cbrt(np.array([-8.0]) * reg.m ** 3), [-2], {'m': 1})
    assert str(np.sqrt(4.0 * reg.m ** 4)) == "2.0 m^2"


def test_dimensionless_ufuncs(reg, np):
    check(np.sin([0, 90] * reg.deg), [0, 1], {})
    check(np.exp(1 * reg.m / (100 * reg.cm)), np.e, {})
    assert np.arctan2(1 * reg.m, 100 * reg.cm).to('deg').value == pytest.approx(45)
    check(1 - np.cos(60 * reg.deg), 0.5, {})
    with pytest.raises(TypeError, match="dimensionless"):
        np.exp(1 * reg.m)


def test_same_unit_ufuncs(reg, np):
    check(np.maximum([1, 3] * reg.m, 200 * reg.cm), [2, 3], {'m': 1})
    check(np.hypot(3 * reg.m, 400 * reg.cm), 5, {'m': 1})
    check(np.floor([1.5, 2.5] * reg.m), [1, 2], {'m': 1})
    assert list(np.isnan([1, np.nan] * reg.m)) == [False, True]


def test_reductions(reg, np):
    q = np.array([[1.0, 2.0], [3.0, 6.0]]) * reg.m
    check(np.sum(q), 12, {'m': 1})
    check(np.sum(q, axis=0), [4, 8], {'m': 1})
    check(np.mean(q), 3, {'m': 1})
    check(np.median(q), 2.5, {'m': 1})
    check(np.max(q), 6, {'m': 1})
    check(np.std(q), np.std(q.value), {'m': 1})
    check(np.var(q), np.var(q.value), {'m': 2})
    assert np.argmax(q) == 3


def test_temperature_statistics(reg, np):
    t = [10, 20, 30] * reg.degC
    check(np.mean(t), 20, {'degC': 1})
    check(np.diff(t), [10, 10], {'delta_degC': 1})
    check(np.std(t), np.std(t.value), {'delta_degC': 1})
    check(np.var(t), np.var(t.value), {'delta_degC': 2})
    with pytest.raises(ValueError):
        np.sum(t)


def test_array_functions(reg, np):
    q = [1.0, 2.0] * reg.m
    check(np.concatenate([q, [300] * reg.cm]), [1, 2, 3], {'m': 1})
    check(np.where(np.array([True, False]), q, 0 * reg.m), [1, 0], {'m': 1})
    check(np.clip(q, 150 * reg.cm, None), [1.5, 2], {'m': 1})
    check(np.linspace(0 * reg.m, 100 * reg.cm, 3), [0, 0.5, 1], {'m': 1})
    check(np.dot([1, 2] * reg.N, q), 5, {'N': 1, 'm': 1})
    check(np.linalg.norm([3, 4] * reg.m), 5, {'m': 1})
    assert np.allclose(q, [100, 200] * reg.cm)
    assert not np.allclose(q, [100, 201] * reg.cm)


def test_trapezoid(reg, np):
    if not hasattr(np, "trapezoid"):
        pytest.skip("numpy < 2")
    speed, time = [0, 10] * reg.m / reg.s, [0, 4] * reg.s
    assert np.trapezoid(speed, time) == 20 * reg.m
    # Heat from a temperature range
    cp = [2, 2] * reg.J / reg.K
    heat = np.trapezoid(cp, [20, 30] * reg.degC)
    assert heat.to('J').value == pytest.approx(20)


def test_unsupported_functions_raise(reg, np):
    q = [1.0, 2.0] * reg.m
    for operation in (np.prod, np.fft.fft, np.add.reduce, lambda x: np.concatenate([x, [1.0]]),
                      lambda x: np.add(x, x, out=np.zeros(2))):
        with pytest.raises(TypeError):
            operation(q)
    with pytest.warns(UnitStrippedWarning):
        assert list(np.asarray(q)) == [1, 2]


def test_shape(reg, np):
    q = [1.0, 2.0] * reg.m
    assert (q.shape, q.ndim, q.size) == ((2,), 1, 2)


def test_matplotlib(reg):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    plt = pytest.importorskip("matplotlib.pyplot")
    x, y = [1, 2, 3] * reg.s, [1, 2, 3] * reg.m
    for draw in (plt.plot, plt.scatter):
        with pytest.warns(UnitStrippedWarning):
            draw(x, y)
    plt.close("all")
