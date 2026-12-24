import json
import math
import subprocess
import sys

import pytest

import dimensa
from dimensa import CalcError, UnitRegistry, calc, calculate, constants
from dimensa.__main__ import main
from dimensa.calculator import CONSTANTS, convert, list_units


@pytest.mark.parametrize("expression, to, expected", [
    ("80 kg * 9.81 m/s^2", "N", 784.8),
    ("10 km / 2 h", "km/h", 5),
    ("10 km / (2 h)", "km/h", 5),
    ("100 km/h * 30 min", "km", 50),
    ("100 km/h*30 min", "km", 50),
    ("5 kW * 3 h", "kWh", 15),
    ("4184 J/(kg*K) * 2 kg * 10 K", "kJ", 83.68),
    ("4184 J/kg/K * 2 kg * 10 K", "kJ", 83.68),
    ("4184 J/kg K * 2 kg * 10 K", "kJ", 83.68),
    ("(5 m)^2", "m^2", 25),
    ("5 m^2", "m^2", 5),
    ("(5 + 3) cm", "mm", 80),
    ("6.674*10^-11 N*m^2/kg^2 * (2 kg)^2 / (1 m)^2", "N", 2.6696e-10),
    ("10^-3 m", "mm", 1),
    ("sqrt(2 * g_0 * 5 m)", "m/s", 9.902853124226),
    ("cbrt(-8 m^3)", "m", -2),
    ("atan(1)", "deg", 45),
    ("atan2(1 m, 100 cm)", "deg", 45),
    ("max(3 m, 200 cm)", "m", 3),
    ("abs(-3 m)", "m", 3),
    ("60% * 200 W", "W", 120),
    ("5 [N * m] / 2 [m]", "N", 2.5),
    ("1 min + 30 s", "s", 90),
    ("R_gas * 300 K / (24 L/mol)", "kPa", 103.93078),
    ("-5 degC", "K", 268.15),
    ("20 degC + 5 K", "degC", 25),
    ("4184 J/(kg*degC) * 1 kg * (100 degC - 20 degC)", "kJ", 334.72),
    # Other ways to write symbols
    ("5 m² + 3 cm²", "m^2", 5.0003),
    ("3 m·s⁻¹", "m/s", 3),
    ("6 m ÷ 2 s × 1 s", "m", 3),
    ("25 °C", "degF", 77),
    ("5 \u03bcm", "um", 5),
])
def test_values(expression, to, expected):
    assert calc(expression, to).value == pytest.approx(expected)


@pytest.mark.parametrize("expression, expected", [
    ("2 + 3 * 4", 14), ("(2 + 3) * 4", 20), ("2 - 3 - 4", -5), ("12 / 3 / 2", 2),
    ("-3^2", -9), ("(-3)^2", 9), ("2^-1", 0.5), ("2**3", 8), ("3 - -2", 5), ("2 * -3", -6),
    ("2^(1 + 2)", 8), (".5e1", 5), ("sin(30 deg)", 0.5), ("cos(pi)", -1), ("ln(exp(2))", 2),
    ("log10(1000)", 3), ("1 km / 1 m", 1000),
])
def test_plain_arithmetic(expression, expected):
    assert float(calc(expression)) == pytest.approx(expected)


def test_variables():
    energy = calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")
    assert energy.value == pytest.approx(375)
    assert calc("x * y", x=3, y=UnitRegistry().parse("2 m")).to('m').value == 6
    assert calc("to * 2", variables={'to': 4}).value == 8
    heat = calc("m * cp * (T2 - T1)", "kJ", m="1.5 kg", cp="4184 J/(kg*K)", T1="20 degC", T2="100 degC")
    assert heat.value == pytest.approx(502.08)


def test_a_variable_wins_over_a_unit_only_when_it_is_clear():
    # m is the variable alone, and the meter in m/s^2
    assert calc("m * 9.81 m/s^2", "N", m="80 kg").value == pytest.approx(784.8)
    assert calc("m * 9.81 m/s^2 * h", "J", m="80 kg", h="3 meter").value == pytest.approx(2354.4)
    for expression in ("m * 3 m", "9.81 m/s^2*h", "5 N*m", "5 km/h", "5 N m"):
        with pytest.raises(CalcError) as info:
            calc(expression, m="80 kg", h="3 meter")
        assert info.value.kind == 'ambiguous', expression
    assert calc("m * 3 [m]", m="80 kg").dimensions() == {'kg': 1, 'meter': 1}


@pytest.mark.parametrize("expression, kind, text", [
    ("", 'syntax', "empty"),
    ("2 +", 'syntax', "ends too early"),
    ("((2)", 'syntax', "without its ')'"),
    ("2)", 'syntax', "without its '('"),
    ("sin(2", 'syntax', "missing its ')'"),
    ("sin(1, 2)", 'syntax', "takes 1 argument"),
    ("5 [m", 'syntax', "without its ']'"),
    ("1,234.5 m", 'syntax', "no thousands separator"),
    ("2 (3)", 'syntax', "multiplication with *"),
    ("2 pi", 'syntax', "multiplication with *"),
    ("2 $ 3", 'syntax', "Unexpected '$ 3'"),
    ("sqrt * 2", 'syntax', "Write sqrt(...)"),
    ("m * 2", 'ambiguous', "variable m, or write 1 m"),
    ("80 kg * g", 'ambiguous', "use g_0"),
    ("5 km / h", 'ambiguous', "without spaces"),
    ("25 W/m^2*K", 'ambiguous', "two ways"),
    ("5 J/kg/s K", 'ambiguous', "two ways"),
    ("5 m ^2", 'ambiguous', "(5 m)^2"),
    ("2^3^2", 'ambiguous', "parentheses"),
    ("log(5)", 'ambiguous', "ln or log10"),
    ("(2 m) s", 'ambiguous', "already has units"),
    ("5 metros", 'unknown_name', "'m'"),
    ("5 meters", 'unknown_name', "'meter'"),
    ("5 kgg", 'unknown_name', "'kg'"),
    ("5 J/kgg", 'unknown_name', "'kg'"),
    ("1500 rpm", 'unknown_name', "2*pi rad/min"),
    ("sqr(4)", 'unknown_name', "'sqrt'"),
    ("foo_bar * 2", 'unknown_name', "Pass a value for foo_bar"),
    ("5 kg + 3 m", 'dimensions', "add mass (kg) and length (m)"),
    ("5 kg - 3", 'dimensions', "subtract mass (kg) and a plain number"),
    ("exp(5 m)", 'dimensions', "not length (m)"),
    ("2^(3 m)", 'dimensions', "exponent"),
    ("max(1 m, 1 s)", 'dimensions', "same kind"),
    ("20 degC + 5 degC", 'temperature', "K or delta_degC"),
    ("20 degC * 5 J/K", 'temperature', "use K in products"),
    ("1/0", 'math', "zero"),
    ("9^9999", 'math', "too large"),
    ("sqrt(-4 m^2)", 'math', "negative"),
    ("(-8)^0.5", 'math', "negative"),
    ("ln(0)", 'math', ""),
])
def test_errors_explain_themselves(expression, kind, text):
    with pytest.raises(CalcError) as info:
        calc(expression)
    assert info.value.kind == kind
    assert text in str(info.value)


def test_wrong_result_says_what_is_missing():
    with pytest.raises(CalcError, match=r"The result is force \(N\), not energy \(J\)") as info:
        calc("80 kg * 9.81 m/s^2", to="J")
    assert info.value.hint == "To get energy (J), multiply by length (m)"


@pytest.mark.parametrize("expression", [
    "__import__('os').system('ls')", "().__class__", "x.y", "[1 for x in y]", "lambda: 1",
    "'a' * 9", "a = 1", "(" * 500 + "1" + ")" * 500, "-" * 1500 + "1", "1+" * 2000 + "1",
    "sqrt(" * 300 + "1" + ")" * 300, "2^" + "(2^" * 200 + "2" + ")" * 200,
])
def test_hostile_input_is_rejected(expression):
    with pytest.raises(CalcError):
        calc(expression)


def test_both_characters_for_mu():
    for mu in ('\u03bc', '\u00b5'):
        for other in ('\u03bc', '\u00b5'):
            assert calc(f"2 * {mu}_1", variables={f"{other}_1": 3}).value == 6


def test_invalid_variables():
    for variables in ({'pi': 3}, {'sin': 1}, {'a b': 1}, {'x': "5 kgg"}, {'x': None}):
        with pytest.raises(CalcError):
            calc("1", variables=variables)
    with pytest.raises(CalcError, match="In the variable x"):
        calc("x", x="5 kgg")


@pytest.mark.parametrize("expression, result", [
    ("80 kg * 9.81 m/s^2", "784.8 N"),
    ("100 km / 2 h", "50 km/h"),
    ("5 N * 2 m", "10 N m"),
    ("5 N * 2 cm", "0.1 J"),
    ("4184 J/(kg*K)", "4184 J/(K kg)"),
    ("5 V / 2 ohm", "2.5 A"),
    ("1 km / 1 m", "1000"),
    ("90 deg", "90 deg"),
    ("5 km * 3 m", "15000 m^2"),
])
def test_result_uses_a_usual_unit(expression, result):
    assert calculate(expression)['result'] == result


def test_structured_answers():
    answer = calculate("0.5 * m * v^2", "kJ", {'m': "1200 kg", 'v': "90 km/h"})
    assert answer == {
        'ok': True, 'result': "375 kJ", 'value': pytest.approx(375), 'unit': "kJ", 'kind': "energy",
        'interpreted_as': "0.5 * m * v^2"}
    failure = calculate("5 metros")
    assert failure == {'ok': False, 'error': 'unknown_name', 'message': "Unknown unit 'metros'",
                       'hint': "Did you mean 'm'?"}
    json.dumps([answer, failure, list_units()])


@pytest.mark.parametrize("expression", [
    "10 km / 2 h", "2 + 3 * 4", "2 - (3 - 4)", "8 / (4 / 2)", "-(2 + 3)^2", "(2 * 3)^2",
    "4184 J/(kg*K) * 2 kg * 10 K", "10^-3 m", "(5 + 3) cm", "2 * -3", "3 - -2", "(1/2) m",
    "atan2(1 m, 2 m) / 3", "2 * 3 / 4 * 5", "2 / 3 / 4", "(5 m)^2", "((5 + 3) cm)^2",
])
def test_interpretation_gives_the_same_result(expression):
    answer = calculate(expression)
    again = calculate(answer['interpreted_as'])
    assert again['value'] == pytest.approx(answer['value'])
    assert again['unit'] == answer['unit']


def test_convert():
    assert convert(90, "km/h", "m/s")['result'] == "25 m/s"
    assert convert(20, "degC", "degF")['value'] == pytest.approx(68)
    assert convert(1, "m²", "cm^2")['value'] == pytest.approx(1e4)
    assert convert(1, "m", "s")['error'] == 'dimensions'
    assert convert(1, "degC", "delta_degC")['error'] == 'temperature'
    assert convert(1, "m", "foo")['ok'] is False


def test_list_units():
    listing = list_units()
    assert 'N' in listing['units']['force']
    assert 'rad' in listing['units']['dimensionless and angles']
    names = [name for group in listing['units'].values() for name in group]
    # Calculations must not leave prefixed units in the list
    calc("5 mm + 3 km")
    assert names == [name for group in list_units()['units'].values() for name in group]
    assert 'mm' not in names and 'ft' in names and 'min' in names and 'cd' in names


def test_custom_registry():
    reg = UnitRegistry()
    reg.define('widget')
    assert calc("3 widget * 2", registry=reg).value == 6
    with pytest.raises(CalcError):
        calc("3 widget")


def test_constants():
    assert set(CONSTANTS) == set(list_units()['constants'])
    # Known relations between the constants
    assert (constants.N_A * constants.k_B).to('J/(mol K)').value == pytest.approx(8.31446261815324)
    sigma = 2 * math.pi**5 * constants.k_B**4 / (15 * constants.h**3 * constants.c**2)
    assert sigma.to('W/(m^2 K^4)').value == pytest.approx(constants.sigma.value, rel=1e-9)
    bohr = (constants.epsilon_0 * constants.h**2 / (math.pi * constants.m_e * constants.e**2)).to('m')
    assert bohr.value == pytest.approx(5.29177210544e-11, rel=1e-9)
    assert (constants.m_p / constants.m_e).to('').value == pytest.approx(1836.152673, rel=1e-8)


# --- Command line ---

def test_command_line(capsys):
    assert main(["0.5 * m * v^2", "--to", "kJ", "--var", "m=1200 kg", "--var", "v=90 km/h"]) == 0
    assert capsys.readouterr().out == "375 kJ\n"
    assert main(["5 kg + 3 m"]) == 1
    assert "Cannot add" in capsys.readouterr().err
    assert main(["5 kg", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)['value'] == 5
    assert main(["--units"]) == 0
    assert 'units' in json.loads(capsys.readouterr().out)


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out == f"dimensa {dimensa.__version__}\n"


def test_run_as_module():
    done = subprocess.run([sys.executable, "-m", "dimensa", "80 kg * 9.81 m/s^2"],
                          stdout=subprocess.PIPE, universal_newlines=True)
    assert done.stdout == "784.8 N\n"
