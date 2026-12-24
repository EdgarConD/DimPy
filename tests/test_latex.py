import pytest

from dimensa import CalcError, UnitRegistry, calculate, equation
from dimensa.latex import name_latex


@pytest.fixture
def reg():
    return UnitRegistry()


@pytest.mark.parametrize("text, latex", [
    ("5 m", r"5\,\mathrm{m}"),
    ("9.81 m/s^2", r"9.81\,\mathrm{\frac{m}{s^{2}}}"),
    ("1.5e-9 m", r"1.5 \times 10^{-9}\,\mathrm{m}"),
    ("1e20 m", r"10^{20}\,\mathrm{m}"),
    ("5", "5"),
    ("20 degC", r"20\,\mathrm{^{\circ}C}"),
    ("5 delta_degC", r"5\,\mathrm{\Delta ^{\circ}C}"),
    ("3 um", r"3\,\mathrm{\mu m}"),
    ("3 kohm", r"3\,\mathrm{k\Omega}"),
    ("50 1/s", r"50\,\mathrm{\frac{1}{s}}"),
    ("5 N m", r"5\,\mathrm{N \cdot m}"),
])
def test_quantities(reg, text, latex):
    assert reg.parse(text).to_latex() == latex
    assert reg.parse(text)._repr_latex_() == f"${latex}$"


def test_digits(reg):
    assert (2 / 3 * reg.m).to_latex() == r"0.666667\,\mathrm{m}"
    assert (2 / 3 * reg.m).to_latex(digits=2) == r"0.67\,\mathrm{m}"


def test_lists_have_no_latex(reg):
    q = [1, 2] * reg.m
    assert q._repr_latex_() is None
    with pytest.raises(TypeError):
        q.to_latex()


def test_symbols(reg):
    sp = pytest.importorskip("sympy")
    x = sp.Symbol('x')
    assert (x ** 2 * reg.m).to_latex() == r"x^{2}\,\mathrm{m}"
    assert ((x + 1) * reg.m).to_latex() == r"\left(x + 1\right)\,\mathrm{m}"


@pytest.mark.parametrize("name, latex", [
    ("v", "v"), ("T1", "T_{1}"), ("v_max", r"v_{\mathrm{max}}"), ("rho", r"\rho"), ("ρ", r"\rho"),
    ("eps_0", r"\epsilon_{0}"), ("mass", r"\mathrm{mass}"), ("R_gas", r"R_{\mathrm{gas}}"),
    ("c_p", "c_{p}"),
])
def test_names(name, latex):
    assert name_latex(name) == latex


def test_equation():
    solved = equation("E = 0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")
    assert solved.result.value == pytest.approx(375)
    assert str(solved) == "E = 0.5 * m * v^2 = 375 kJ"
    assert solved.latex.split(r" \\ ") == [
        r"E &= 0.5 \cdot m \cdot v^{2}",
        r"&= 0.5 \cdot 1200\,\mathrm{kg} \cdot \left(90\,\mathrm{\frac{km}{h}}\right)^{2}",
        r"&= 375\,\mathrm{kJ}",
    ]
    assert solved._repr_latex_().startswith(r"$$\begin{aligned}E &=")


@pytest.mark.parametrize("expression, latex", [
    ("a - (b - c)", r"a - \left(b - c\right)"),
    ("a - b - c", "a - b - c"),
    ("(a + b) * c", r"\left(a + b\right) \cdot c"),
    ("(a + b) / c", r"\frac{a + b}{c}"),
    ("a / b * c", r"\frac{a}{b} \cdot c"),
    ("a / b / c", r"\frac{\frac{a}{b}}{c}"),
    ("a * -b", r"a \cdot \left(-b\right)"),
    ("-(a + b)", r"-\left(a + b\right)"),
    ("(a * b)^2", r"\left(a \cdot b\right)^{2}"),
    ("(-a)^2", r"\left(-a\right)^{2}"),
    ("-a^2", "-a^{2}"),
    ("sqrt(a / b)", r"\sqrt{\frac{a}{b}}"),
    ("sin(a)^2", r"\left(\sin\left(a\right)\right)^{2}"),
    ("ln(a)", r"\ln\left(a\right)"),
    ("abs(a)", r"\left|a\right|"),
    ("2^(1/a)", r"2^{\frac{1}{a}}"),
])
def test_formula_structure(expression, latex):
    solved = equation(expression, a=1, b=2, c=3)
    assert solved.latex.split(" &= ")[0] == latex


def test_negative_values_get_parentheses():
    assert r"3 - \left(-2\right)" in equation("a - b", a=3, b=-2).latex
    assert r"\left(-2\right)^{2}" in equation("b^2", b=-2).latex


def test_long_expression():
    assert equation("+".join(["1"] * 900)).result.value == 900


def test_calculate_with_latex():
    answer = calculate("E = m * v", None, {'m': "2 kg", 'v': "3 m/s"}, latex=True)
    assert answer['latex'].startswith(r"\begin{aligned}E &= m \cdot v")
    assert answer['interpreted_as'] == "m * v"
    assert 'latex' not in calculate("2 kg")
    assert calculate("E = 5 metros", latex=True)['ok'] is False
    with pytest.raises(CalcError):
        equation("E = ")


def test_uncertain_values():
    pytest.importorskip("uncertainties")
    solved = equation("g = 2 * L / t^2", to="m/s^2", L="1.00 ± 0.01 m", t="0.45 ± 0.01 s")
    assert r"\left(1.000 \pm 0.010\right)\,\mathrm{m}" in solved.latex
    assert solved.latex.endswith(r"\left(9.9 \pm 0.4\right)\,\mathrm{\frac{m}{s^{2}}}")
