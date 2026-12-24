import copy
import pickle

import pytest

from dimensa import UnitRegistry, constants


@pytest.fixture
def reg():
    return UnitRegistry()


# --- Derived units ---

@pytest.mark.parametrize("source, target, expected", [
    ("50 kg*m/s^2", "N", 50),
    ("1 N*m", "J", 1),
    ("1 J/s", "W", 1),
    ("1 N/m^2", "Pa", 1),
    ("1 L", "m^3", 0.001),
    ("1 kPa*L/s", "W", 1),
    ("3.6 kJ/hr", "W", 1),
    ("1 km/m", "", 1000),
    ("1 m/meter", "", 1),
    ("180 deg/s", "rad/s", 3.141592653589793),
])
def test_derived_conversions(reg, source, target, expected):
    assert reg.parse(source).to(target).value == pytest.approx(expected, rel=1e-12)


def test_incompatible_conversion_raises(reg):
    with pytest.raises(ValueError, match="Incompatible dimensions"):
        (1 * reg.N).to('J')


def test_define_from_compound_expression(reg):
    reg.define('volt', 'W/A')
    reg.define('bar', 'Pa', 1e5)
    assert (2 * reg.volt * (3 * reg.A)).to('W').value == pytest.approx(6)
    assert (1 * reg.mbar).to('Pa').value == pytest.approx(100)


def test_define_new_dimension(reg):
    reg.define('dollar')
    assert (3 * reg.kdollar).to('dollar').value == 3000
    with pytest.raises(ValueError):
        (1 * reg.dollar).to('m')


# --- Addition and subtraction ---

def test_add_mixed_compound_units(reg):
    total = 1 * reg.m / reg.s + 3.6 * reg.km / reg.hr
    assert total.value == pytest.approx(2)
    assert total == 2 * reg.m / reg.s
    assert (1 * reg.J - 0.5 * reg.N * reg.m).to('J').value == pytest.approx(0.5)


def test_add_mixed_units_lists(reg):
    total = [1, 2] * reg.m + [100, 200] * reg.cm
    assert list(total.value) == pytest.approx([2, 4])


def test_add_incompatible_raises(reg):
    with pytest.raises(ValueError, match="Incompatible dimensions"):
        1 * reg.m + 1 * reg.s


# --- Temperature ---

def test_absolute_conversions(reg):
    assert (20 * reg.degC).to('K').value == pytest.approx(293.15)
    assert (20 * reg.degC).to('degF').value == pytest.approx(68)
    assert 100 * reg.degC == 212 * reg.degF


def test_absolute_plus_difference(reg):
    for step in (5 * reg.K, 5 * reg.delta_degC, 9 * reg.delta_degF):
        for total in (20 * reg.degC + step, step + 20 * reg.degC):
            assert total.value == pytest.approx(25)
            assert total._units == {'degC': 1}
        assert (20 * reg.degC - step).value == pytest.approx(15)


def test_difference_of_absolutes(reg):
    diff = 30 * reg.degC - 20 * reg.degC
    assert diff.to('K').value == pytest.approx(10)
    assert diff.to('delta_degF').value == pytest.approx(18)
    assert (30 * reg.degC - 68 * reg.degF).to('K').value == pytest.approx(10)


def test_offset_unit_in_compound_is_a_difference(reg):
    cp = reg.parse("4184 J/kg/degC")
    assert cp.to('J/kg/K').value == pytest.approx(4184)
    heat = (2 * reg.kg) * cp * (30 * reg.degC - 20 * reg.degC)
    assert heat.to('J').value == pytest.approx(83680)
    # Dividing the units out leaves a difference, not an absolute temperature
    assert (100 * reg.J / reg.parse("10 J/degC")).to('K').value == pytest.approx(10)


@pytest.mark.parametrize("operation", [
    lambda r: 20 * r.degC + 5 * r.degC,
    lambda r: 5 * r.K - 20 * r.degC,
    lambda r: 20 * r.degC * r.J,
    lambda r: r.J / (20 * r.degC),
    lambda r: 1 / (20 * r.degC),
    lambda r: (20 * r.degC) ** 2,
    lambda r: (5 * r.delta_degC).to('degC'),
    lambda r: (5 * r.degC).to('delta_degC'),
    lambda r: 5 * r.degC < 5 * r.delta_degC,
])
def test_ambiguous_temperature_operations_raise(reg, operation):
    with pytest.raises(ValueError):
        operation(reg)


# --- Comparisons ---

def test_equality(reg):
    assert 1 * reg.m == 100 * reg.cm
    assert 3 * reg.ft == 1 * reg.yd
    assert 1 * reg.J == 1 * reg.N * reg.m
    assert 1 * reg.m != 1 * reg.cm
    assert not (1 * reg.m != 1 * reg.m)
    assert 1 * reg.m != 1 * reg.s
    assert 1 * reg.m != 1
    assert 1 * reg.m != "1 m"
    assert 1 * reg.km / reg.m == 1000


def test_ordering(reg):
    assert 1 * reg.m < 1 * reg.km
    assert 1 * reg.km > 1 * reg.m
    assert 3 * reg.ft <= 1 * reg.yd
    assert 3 * reg.ft >= 1 * reg.yd
    assert not 3 * reg.ft < 1 * reg.yd
    assert not 3 * reg.ft > 1 * reg.yd
    assert 0 * reg.degC > 0 * reg.K
    with pytest.raises(ValueError, match="Incompatible dimensions"):
        1 * reg.m < 1 * reg.s


def test_list_comparison(reg):
    lengths = [1, 2, 3] * reg.m
    assert list(lengths > 200 * reg.cm) == [False, False, True]
    assert list(lengths == 200 * reg.cm) == [False, True, False]
    assert list(lengths != 200 * reg.cm) == [True, False, True]


# --- Numpy ---

def test_numpy_operators(reg):
    np = pytest.importorskip("numpy")
    arr = np.array([1, 2])
    area = arr * reg.m ** 2
    np.testing.assert_allclose(area.to('cm^2').value, [1e4, 2e4])
    np.testing.assert_allclose(np.add(arr * reg.m, 50 * reg.cm).value, [1.5, 2.5])
    np.testing.assert_allclose((arr / (2 * reg.s)).value, [0.5, 1])
    assert np.float64(2) * reg.m == 200 * reg.cm
    assert np.float64(1000) == 1 * reg.km / reg.m
    assert list(np.array([500, 2000]) < 1 * reg.km / reg.m) == [True, False]
    with pytest.raises(TypeError):
        arr + 1 * reg.m
    with pytest.raises(TypeError):
        arr - 1 * reg.m


def test_conversion_does_not_share_data(reg):
    np = pytest.importorskip("numpy")
    q = np.array([1.0, 2.0]) * reg.m
    q.to('m').value[0] = 9
    assert q.value[0] == 1


# --- Registries ---

def test_constants_mix_with_other_registries(reg):
    energy = constants.h * constants.c / (500 * reg.nm)
    assert energy.to('J').value == pytest.approx(3.9728917e-19)
    assert constants.k_B * (300 * reg.K) == 300 * constants.k_B * reg.K


def test_copy_and_pickle(reg):
    q = 5 * reg.km
    assert copy.deepcopy(q) == q
    assert pickle.loads(pickle.dumps(q)) == q
