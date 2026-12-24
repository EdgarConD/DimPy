import pathlib
import re

import pytest

from dimensa import UnitRegistry


@pytest.fixture
def reg():
    return UnitRegistry()


@pytest.mark.parametrize("source, target, expected", [
    ("1 nmi", "m", 1852),
    ("1 ly", "au", 63241.077),
    ("1 acre", "m^2", 4046.8564224),
    ("1 ha", "m^2", 10000),
    ("1 gallon", "L", 3.785411784),
    ("16 cup", "gallon", 1),
    ("1 floz", "mL", 29.5735295625),
    ("1 t", "kg", 1000),
    ("1 year", "day", 365.25),
    ("36 km/h", "m/s", 10),
    ("60 mph", "kph", 96.56064),
    ("1 knot", "kph", 1.852),
    ("50 Hz", "1/s", 50),
    ("1 lbf", "N", 4.4482216152605),
    ("1 bar", "kPa", 100),
    ("1 atm", "psi", 14.695948775513),
    ("760 torr", "atm", 1),
    ("1 mmHg", "torr", 1),
    ("1 kcal", "J", 4184),
    ("1 kWh", "MJ", 3.6),
    ("1 BTU", "J", 1055.05585262),
    ("1 eV", "J", 1.602176634e-19),
    ("1 hp", "W", 745.69987158227),
    ("1 cv", "W", 735.49875),
    ("1000 mAh", "coulomb", 3600),
    ("12 V*A", "W", 12),
    ("5 V/ohm", "A", 5),
    ("1 k\u03a9", "ohm", 1000),
    ("1 S*ohm", "", 1),
    ("1 farad*V", "coulomb", 1),
    ("1 ohm*farad", "s", 1),
    ("1 H/ohm", "s", 1),
    ("1 T*m^2", "Wb", 1),
    ("1 T*A*m", "N", 1),
])
def test_unit_values(reg, source, target, expected):
    assert reg.parse(source).to(target).value == pytest.approx(expected, rel=1e-7)


def test_prefixes_are_not_ambiguous(reg):
    """No name can be read as two different units, whatever the prefix."""
    units = dict(reg._units)
    readings = {}
    for prefix, scale in reg._prefixes.items():
        for unit, info in units.items():
            # 'ft' is a foot, never a femtotonne
            if prefix + unit not in units:
                meaning = (round(scale * info['factor'], 40), str(info['dims']))
                readings.setdefault(prefix + unit, set()).add(meaning)
    assert {name for name, meanings in readings.items() if len(meanings) > 1} == set()


@pytest.mark.parametrize("name", ["README.md", "README.es.md"])
def test_readme_lists_every_unit(reg, name):
    path = pathlib.Path(__file__).parent.parent / name
    rows = [line for line in path.read_text(encoding="utf-8").splitlines()
            if re.match(r"\| [^|`*]+ \| (`[^\s`]+` ?)+\|$", line)]
    listed = {unit for row in rows for unit in re.findall(r"`([^`]+)`", row)}
    # C and F are explained apart; the two ohm symbols look the same
    assert listed == set(reg._units) - {'C', 'F', '\u2126', 'km'}


def test_redefining_a_unit_takes_effect(reg):
    reg.define('widget', 'kg', 2)
    q = 3 * reg.widget
    assert q.to('kg').value == pytest.approx(6)
    reg.define('widget', 'kg', 5)
    assert q.to('kg').value == pytest.approx(15)


def test_dimensions_cannot_corrupt_the_cache(reg):
    (1 * reg.N).dimensions().clear()
    assert (1 * reg.N).dimensions() == {'kg': 1, 'meter': 1, 'second': -2}


def test_comparisons_at_the_edges(reg):
    np = pytest.importorskip("numpy")
    inf, nan = float('inf'), float('nan')
    a = np.array([1, -1, 0, 0, inf, -inf, inf, nan, -3, 3, 1 + 1e-14]) * reg.m
    b = np.array([1, 1, 0, 5, inf, inf, 1, nan, -2, -3, 1]) * reg.m
    expected = {
        'lt': [0, 1, 0, 1, 0, 1, 0, 0, 1, 0, 0],
        'eq': [1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1],
        'gt': [0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0],
        'le': [1, 1, 1, 1, 1, 1, 0, 0, 1, 0, 1],
        'ge': [1, 0, 1, 0, 1, 0, 1, 0, 0, 1, 1],
    }
    for other in (b, b.to('cm')):
        for name, result in expected.items():
            method = f'__{name}__'
            assert list(getattr(a, method)(other)) == result, name
            # Scalars must agree with arrays
            assert [getattr(x, method)(y) for x, y in zip(a, other)] == result, name
    assert 0 * reg.degC == 273.15 * reg.K
    assert list(np.array([1j, 2]) * reg.m == 100j * reg.cm) == [True, False]
