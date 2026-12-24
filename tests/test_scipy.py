import importlib.util
import pathlib

import pytest

from dimensa import UnitRegistry, UnitStrippedWarning

np = pytest.importorskip("numpy")
integrate = pytest.importorskip("scipy.integrate")


@pytest.fixture
def reg():
    return UnitRegistry()


def test_losing_the_units_warns(reg):
    with pytest.warns(UnitStrippedWarning, match="'km' is lost"):
        integrate.cumulative_trapezoid([1.0, 2.0] * reg.km)


def test_dimensionless_values_do_not_warn(reg, recwarn):
    np.asarray(np.sin([0, 90] * reg.deg))
    assert not recwarn


def test_quad_with_units_inside(reg):
    def force(position):
        return (20 * reg.N / reg.cm * (position * reg.m)).to('N').value
    work = integrate.quad(force, 0, (10 * reg.cm).to('m').value)[0] * reg.J
    assert work.value == pytest.approx(10)


def test_skydiver_example():
    pytest.importorskip("sympy")
    path = pathlib.Path(__file__).parent.parent / 'examples' / 'skydiver_example.py'
    spec = importlib.util.spec_from_file_location('skydiver_example', path)
    example = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(example)

    v_terminal, time, speed, energy, exact, balance = example.solve_skydiver_problem()
    # By hand: sqrt(2 * 79.832 kg * 9.80665 / (1.2 * 0.7)) = 43.174 m/s
    assert v_terminal.value == pytest.approx(43.174, abs=1e-3)
    assert speed.value == pytest.approx(exact.to('m/s').value, rel=1e-6)
    assert energy.value == pytest.approx(balance.to('kJ').value, rel=1e-6)
