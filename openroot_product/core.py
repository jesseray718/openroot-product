"""Core thermal computations. Pure functions — no I/O, fully testable."""
KELVIN = 273.15
STEFAN_BOLTZMANN = 5.670374419e-8  # W/(m^2 K^4)
LATENT_HEAT_VAPORIZATION = 2.26e6   # J/kg

def carnot_efficiency(t_hot_k: float, t_cold_k: float) -> float:
    if t_hot_k <= t_cold_k: raise ValueError("t_hot must exceed t_cold")
    return 1.0 - t_cold_k / t_hot_k

def carnot_from_c(c_hot: float, c_cold: float) -> float:
    return carnot_efficiency(c_hot + KELVIN, c_cold + KELVIN)

def radiative_power(area_m2, t_surface_k, t_ambient_k, emissivity=0.95):
    return emissivity * STEFAN_BOLTZMANN * area_m2 * (t_surface_k**4 - t_ambient_k**4)

def solar_absorbed(irradiance_w_m2, area_m2, absorptance=0.95):
    return irradiance_w_m2 * area_m2 * absorptance

def stirling_power_estimate(q_in_w, t_hot_k, t_cold_k, mechanical_eff=0.40):
    return q_in_w * carnot_efficiency(t_hot_k, t_cold_k) * mechanical_eff

def evaporation_cooling_w(flow_kg_h):
    return flow_kg_h / 3600.0 * LATENT_HEAT_VAPORIZATION

REGISTRY = {
    "carnot": lambda a: carnot_from_c(a["t_hot_c"], a["t_cold_c"]),
    "radiative": lambda a: radiative_power(a["area_m2"],
        a["t_surface_c"] + KELVIN, a["t_ambient_c"] + KELVIN, a.get("emissivity", 0.95)),
    "solar_absorbed": lambda a: solar_absorbed(a["irradiance"], a["area_m2"], a.get("absorptance", 0.95)),
    "stirling": lambda a: stirling_power_estimate(a["q_in_w"],
        a["t_hot_c"] + KELVIN, a["t_cold_c"] + KELVIN, a.get("mech_eff", 0.40)),
    "evap_cooling": lambda a: evaporation_cooling_w(a["flow_kg_h"]),
}

def dispatch(name: str, args: dict):
    if name not in REGISTRY: raise KeyError(f"unknown endpoint: {name}")
    return REGISTRY[name](args)
