"""
MCP server that gives AI assistants a calculator with units.

Needs Python 3.10+ and the 'mcp' extra of the package. Run with: dimensa-mcp
"""
from typing import Any, Dict, Optional, Union

try:
    from mcp.server import MCPServer
except ImportError as error:
    raise ImportError("The MCP server needs Python 3.10+ and the 'mcp' extra: pip install mcp") from error

from . import calculator

server = MCPServer("dimensa", instructions=(
    "Calculator with physical units. Use it for any arithmetic with units or unit "
    "conversion instead of computing by hand. It checks the dimensions of the formula. "
    "Always pass 'to' with the unit you expect, so that a wrong formula is detected, and "
    "check 'interpreted_as' in the answer."))


@server.tool()
def calculate(expression: str, to: Optional[str] = None,
              variables: Optional[Dict[str, Union[float, str]]] = None,
              latex: bool = False) -> Dict[str, Any]:
    """Evaluate a calculation with physical units, checking its dimensions.

    Examples:
      expression="80 kg * 9.81 m/s^2", to="N"
      expression="0.5 * m * v^2", to="kJ", variables={"m": "1200 kg", "v": "90 km/h"}
      expression="m * cp * (T2 - T1)", to="kJ",
        variables={"m": "1.5 kg", "cp": "4184 J/(kg*K)", "T1": "20 degC", "T2": "100 degC"}

    Syntax: write every multiplication with *. A unit follows its number, joined without
    spaces around * and /, so 10 km / 2 h is (10 km) / (2 h). Powers with ^. Angles are in
    radians unless written with deg. Prefer variables for long formulas.
    Functions: sqrt cbrt abs min max sin cos tan asin acos atan atan2 sinh cosh tanh exp ln
    log10 log2. Constants: pi c_0 g_0 G_N h_P k_B N_A R_gas q_e m_e m_p eps_0 sigma_SB.
    Temperatures: degC and degF are absolute; a difference is delta_degC or K.

    Measured values can have an uncertainty, "9.81 ± 0.02 m/s^2" or "5 m ± 1%". It is
    propagated (one standard deviation, linear approximation), and a variable used twice
    counts as the same measurement, so give each measurement its own variable.

    With latex=true the answer has a LaTeX equation with the formula, the values and the
    result, to show to a person; the expression may then start with a name, as in "E = ...".

    Returns the value and unit, or ok=false with a message and a hint to fix it.
    """
    return calculator.calculate(expression, to, variables, latex=latex)


@server.tool()
def convert(value: float, from_unit: str, to_unit: str) -> Dict[str, Any]:
    """Convert a value between units, e.g. value=90, from_unit="km/h", to_unit="m/s"."""
    return calculator.convert(value, from_unit, to_unit)


@server.tool()
def list_units() -> Dict[str, Any]:
    """List the units by kind of quantity, and the prefixes, constants and functions."""
    return calculator.list_units()


def main():
    server.run()


if __name__ == '__main__':
    main()
