import pytest

from dimensa import UnitRegistry


@pytest.fixture
def reg():
    return UnitRegistry()


@pytest.mark.parametrize("text, units", [
    ("", {}),
    ("m", {'m': 1}),
    ("m/s^2", {'m': 1, 's': -2}),
    ("kg * m / s ^ 2", {'kg': 1, 'm': 1, 's': -2}),
    ("m s^-1", {'m': 1, 's': -1}),
    ("m**2", {'m': 2}),
    ("m^0.5", {'m': 0.5}),
    ("m^(-2)", {'m': -2}),
    ("W/(m^2 K)", {'W': 1, 'm': -2, 'K': -1}),
    ("W/(m^2*K)", {'W': 1, 'm': -2, 'K': -1}),
    ("J/(kg/s)", {'J': 1, 'kg': -1, 's': 1}),
    ("(m/s)^2", {'m': 2, 's': -2}),
    ("(m/s)(kg/s)", {'m': 1, 's': -2, 'kg': 1}),
    ("((m))", {'m': 1}),
    ("1/s", {'s': -1}),
    ("/s", {'s': -1}),
    # Everything after a / divides
    ("J/kg K", {'J': 1, 'kg': -1, 'K': -1}),
    ("m/s/kg", {'m': 1, 's': -1, 'kg': -1}),
    ("m/m", {}),
])
def test_unit_strings(reg, text, units):
    assert reg.parse_units(text) == units


@pytest.mark.parametrize("text", [
    "m/(s", "m)", "()", "m^", "^2", "m*", "m/", "m//s", "*m", "m/*s", "(m*)",
    "m^2^3", "m^x", "m^2x", "m^1.2.3", "2 m", ".2 m", "m/(^2)",
])
def test_malformed_unit_strings(reg, text):
    with pytest.raises(ValueError, match="Cannot parse unit"):
        reg.parse_units(text)


def test_unknown_unit(reg):
    with pytest.raises(ValueError, match="Unknown unit: foo"):
        reg.parse("5 m/(foo s)")


@pytest.mark.parametrize("text, value", [
    ("5 m", 5), ("5m", 5), ("5. m", 5), (".5 m", 0.5), ("-1.5e3 m", -1500), ("m", 1),
])
def test_numbers(reg, text, value):
    q = reg.parse(text)
    assert q.value == value
    assert q._units == {'m': 1}


@pytest.mark.parametrize("text", [
    "5.0 W/(K m^2)", "5.0 1/s", "5.0 1/(K s)", "5.0 kg m^0.5/s^2", "5.0", "-5.0 delta_degC",
])
def test_printed_quantities_parse_back(reg, text):
    q = reg.parse(text)
    assert str(q) == text
    assert reg.parse(str(q)) == q
