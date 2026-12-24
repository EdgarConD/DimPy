"""
Free fall with air drag, solved with SymPy, SciPy and Dimensa.

A 176 lb skydiver jumps from 1500 m and opens the parachute at 2500 ft.
The drag area (drag coefficient * area) is 0.7 m^2 and the air density 1.2 kg/m^3.

1. What is the terminal velocity?            (SymPy derives the formula)
2. When does the parachute open, and at what speed?  (SciPy integrates the fall)
3. How much energy did the air absorb?       (SciPy, checked by energy balance)
"""
import numpy as np
import sympy as sp
from scipy import integrate

from dimensa import UnitRegistry, constants

reg = UnitRegistry()

mass = 176 * reg.lb
start = 1500 * reg.m
opening = 2500 * reg.ft
drag_area = 0.7 * reg.m**2
density = 1.2 * reg.kg / reg.m**3
gravity = constants.g_0


def drag_force(speed):
    return 0.5 * density * drag_area * speed**2


def terminal_velocity():
    """Solve weight = drag for the speed, then evaluate the formula with units."""
    m, g, rho, cda, v = sp.symbols('m g rho C_dA v', positive=True)
    formula = sp.solve(sp.Eq(m * g, rho * cda * v**2 / 2), v)[0]
    print(f"Formula: v = {formula}")
    evaluate = sp.lambdify([m, g, rho, cda], formula, 'numpy')
    # The units come out of the formula itself: a wrong one would raise here
    return evaluate(mass, gravity, density, drag_area).to('m/s')


def simulate_fall():
    """Integrate the fall. SciPy only sees plain numbers, in m, s and m/s."""
    def derivatives(t, state):
        speed = state[1] * reg.m / reg.s
        acceleration = gravity - drag_force(speed) / mass
        return [speed.to('m/s').value, acceleration.to('m/s^2').value]

    distance = (start - opening).to('m').value

    def parachute_opens(t, state):
        return state[0] - distance
    parachute_opens.terminal = True

    solution = integrate.solve_ivp(
        derivatives, (0, 120), [0, 0], events=parachute_opens,
        dense_output=True, rtol=1e-9, atol=1e-9)
    time = solution.t[-1] * reg.s
    speed = solution.y[1, -1] * reg.m / reg.s
    return time, speed, solution.sol


def solve_skydiver_problem():
    print("--- Solving Skydiver Problem ---")

    v_terminal = terminal_velocity()
    print(f"Terminal velocity = {v_terminal:.2f} = {v_terminal.to('km/hr'):.1f}")

    time, speed, state_at = simulate_fall()
    print(f"Parachute opens after {time:.2f} at {speed:.2f} ({speed / v_terminal:.1%} of terminal)")

    # Energy absorbed by the air: integral of drag power over time
    def drag_power(t):
        v = state_at(t)[1] * reg.m / reg.s
        return (drag_force(v) * v).to('W').value

    joules, _ = integrate.quad(drag_power, 0, time.to('s').value)
    energy = (joules * reg.J).to('kJ')
    print(f"Energy absorbed by the air = {energy:.1f}")

    print("\n--- Verification ---")
    # Exact solution: v = vt * tanh(g t / vt)
    exact = v_terminal * np.tanh(gravity * time / v_terminal)
    print(f"Exact speed    = {exact.to('m/s'):.6f} (simulated {speed:.6f})")

    # Potential energy lost - kinetic energy gained
    balance = mass * gravity * (start - opening) - 0.5 * mass * speed**2
    print(f"Energy balance = {balance.to('kJ'):.6f} (integrated {energy:.6f})")
    return v_terminal, time, speed, energy, exact, balance


if __name__ == "__main__":
    solve_skydiver_problem()
