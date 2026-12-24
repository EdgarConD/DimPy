"""Physical constants, with their units (CODATA 2022)."""
from .registry import UnitRegistry

# Quantities of different registries can be mixed, so one of its own is enough
_reg = UnitRegistry()

c = 299792458 * _reg.m / _reg.s  # Speed of light
G = 6.67430e-11 * _reg.m**3 / (_reg.kg * _reg.s**2)  # Gravitation
g_0 = 9.80665 * _reg.m / _reg.s**2  # Standard gravity
h = 6.62607015e-34 * _reg.J * _reg.s  # Planck
k_B = 1.380649e-23 * _reg.J / _reg.K  # Boltzmann
N_A = 6.02214076e23 / _reg.mol  # Avogadro
R = 8.31446261815324 * _reg.J / (_reg.mol * _reg.K)  # Molar gas constant
e = 1.602176634e-19 * _reg.coulomb  # Elementary charge
m_e = 9.1093837139e-31 * _reg.kg  # Electron mass
m_p = 1.67262192595e-27 * _reg.kg  # Proton mass
epsilon_0 = 8.8541878188e-12 * _reg.farad / _reg.m  # Vacuum permittivity
sigma = 5.670374419e-8 * _reg.W / (_reg.m**2 * _reg.K**4)  # Stefan-Boltzmann

angle_degree = 0.017453292519943295 * _reg.rad
