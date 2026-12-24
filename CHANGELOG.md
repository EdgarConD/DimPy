# Changelog

## 0.1.0

First release.

- **Units:** about 100 unit names built on the SI base dimensions, with prefixes and your own
  units. Incompatible operations raise an error.
- **Temperature:** absolute temperatures and differences are kept apart.
- **NumPy, pandas and SymPy:** operations keep the units, and there is a warning when another
  library drops them.
- **Calculator:** `calc("0.5 * m * v^2", to="kJ", m="1200 kg", v="90 km/h")`, also as the
  `dimensa` command.
- **Uncertainty:** `9.81 ± 0.02 m/s^2` is carried through the calculation.
- **Equations:** formulas, values and results in LaTeX, shown by Jupyter.
- **AI assistants:** an MCP server, `dimensa-mcp`, in the optional `mcp` extra.
