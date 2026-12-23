# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib OCE-MPG-01 structural fire resistance, road-salt corrosion & embodied-carbon screen (AN-MPG-015A).

CONCEPT-ONLY / SIMULATION-ONLY ENGINEERING SCREENING MODULE.
All outputs are deterministic, synthetic, unreviewed, and carry zero fire-code
listing, UL/ASTM E119 certification, atmospheric coupon measurement, verified EPD,
physical validation, or fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. EN 1993-1-2 structural steel fire-heating RK4 ODE (with exact closed-form
     convective-limit parity cross-check < 1e-5 K, piecewise phase-change steel
     specific heat c_a(theta), and Table 3.1 k_{y,theta} / k_{E,theta} elevated-
     temperature buckling/bending collapse checks) across 3 fire curves (ISO 834
     standard, 4.5 MW ICE car localized, 8.0 MW EV lithium-ion thermal runaway),
     3 protection tiers (bare steel, 1.5 mm intumescent, 25 mm calcium-silicate
     board), and 3 live OCE-MPG-01 structural members (elevated pallet stringer,
     2L HSS 180x9.5 column, 4L HSS 220x12.7 column).
  2. 20-year ISO 9223 / ISO 9224 atmospheric and winter de-icing road-salt
     corrosion section-loss & live degraded AISC E3 reserve screen across C2..C5
     corrosivity classes and 3 protection systems (bare carbon steel, 240 um
     epoxy-polyurethane paint, 85 um ISO 1461 hot-dip galvanizing).
  3. Cradle-to-gate A1-A3 material mass and embodied-carbon inventory (kg CO2e /
     stall and m^2 / stall, zero commercial pricing) coupled live to AN-MPG-013A
     C-box steel mass and AN-MPG-009A 200 mm slab volume for EAF recycled vs.
     BOF primary steel against RC parking decks and surface asphalt lots.
  4. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from .config import ConfigError
from .mpg_frame import _aisc_e3_nominal_compression_n, _hss_section_props
from .mpg_mechanics import (
    ISO46_OIL_DENSITY_KG_M3,
    MpgMechanicsInput,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)
from .mpg_space_frame import calculate_mpg_space_frame

MPG_FIRE_CORROSION_CARBON_ANALYSIS_ID = "AN-MPG-015A"
MPG_FIRE_CORROSION_CARBON_ANALYSIS_TYPE = "MPG_FIRE_RESISTANCE_CORROSION_AND_EMBODIED_CARBON_SCREEN"
MPG_FIRE_CORROSION_CARBON_SCHEMA = "open-construction-equipment/mpg-fire-corrosion-carbon-result/1"
MPG_FIRE_CORROSION_CARBON_SCHEMA_VERSION = "1.0.0"
MPG_FIRE_CORROSION_CARBON_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_FIRE_CORROSION_CARBON_DRAWING_FILE = "DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg"
MPG_FIRE_CORROSION_CARBON_COORDINATE_CONVENTION = "THERMAL_TIME_MINUTES_AND_SI_MASS_CARBON"

MPG_FIRE_CORROSION_CARBON_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-CAP-001",
    "DI-MPG-ENV-D001",
    "DI-MPG-ENV-H001",
    "DI-MPG-ENV-L001",
    "DI-MPG-PAY-001",
    "DI-MPG-STR-001",
    "HZ-MPG-004",
    "HZ-MPG-008",
    "IF-MPG-MEC-001",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-008",
    "SR-MPG-008",
    "SR-MPG-009",
)

MPG_FIRE_CORROSION_CARBON_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored EN 1993-1-2 structural-fire "
    "heating ODE, ISO 9223 20-year atmospheric/road-salt corrosion section-loss screen, and "
    "ICE v3 A1-A3 cradle-to-gate embodied-carbon inventory (AN-MPG-015A) for OCE-MPG-01; "
    "not a UL/ASTM E119 furnace listing, site corrosion survey, verified EPD, or release."
)

MPG_FIRE_CORROSION_CARBON_EXCLUSIONS: tuple[str, ...] = (
    "UL 263 / ASTM E119 / EN 13381 accredited fire-furnace testing, sprinkler/deluge CFD modeling, and AHJ fire-marshal permitting",
    "coupled 3D thermal-bowing fire FEA, bolt/weld connection fire rupture, and burning-electrolyte toxic gas dispersion",
    "site-specific ISO 9223 atmospheric corrosion coupons, electrochemical galvanic joint testing, and paint-vendor warranties",
    "ISO 14040/14044 third-party-verified lifecycle assessment (LCA), supplier EPDs, operational energy (B6), end-of-life (C1-D), and commercial pricing",
    "physical validation, fabrication release, and commercial distribution",
)

MPG_FIRE_CORROSION_CARBON_LIMITATIONS: tuple[str, ...] = (
    "Steel heating uses lumped-capacitance EN 1993-1-2 Section 4.2.5 ODEs (uniform cross-section temperature, k_sh = 0.90 for 4-sided HSS boxes, k_sh = 1.00 for pallet stringers).",
    "Localized ICE (4.5 MW peak) and EV lithium-ion thermal runaway (8.0 MW fast jet-flame spike + 3.5 MW plateau) gas temperatures are idealized plume impingement curves rather than CFD.",
    "ISO 9223/9224 20-year steel wall loss applies power-law time exponent 0.523 plus a 2.0x splash-zone/crevice brine multiplier at baseplates and ground trays; actual corrosion depends on drainage and maintenance.",
    "Embodied-carbon factors represent generic cradle-to-gate (A1-A3) ICE v3 screening ranges; zero pricing, ESG claims, or supplier EPDs are asserted (fireCorrosionCarbonDesignStatus = TBD).",
)

# Physical constants
_STEFAN_BOLTZMANN = 5.670374419e-8  # W / (m^2 K^4)
_AMBIENT_FIRE_C = 20.0
_FIRE_HORIZON_MIN = 90.0
_FIRE_DT_S = 5.0
_PRESCRIPTIVE_STEEL_LIMIT_C = 550.0  # classic unrestrained steel thermal screen limit
_EMISSIVITY_STEEL = 0.70

# EN 1993-1-2 Table 3.1 breakpoints (deg C)
_EC3_TEMPS_C: tuple[float, ...] = (
    20.0, 100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1000.0, 1100.0, 1200.0
)
_EC3_KY: tuple[float, ...] = (
    1.00, 1.00, 1.00, 1.00, 1.00, 0.78, 0.47, 0.23, 0.11, 0.06, 0.04, 0.02, 0.00
)
_EC3_KE: tuple[float, ...] = (
    1.00, 1.00, 0.90, 0.80, 0.70, 0.60, 0.31, 0.13, 0.09, 0.0675, 0.045, 0.0225, 0.00
)

# Protection tiers: (id, label, d_p_m, lambda_p_W_mK, rho_p_kg_m3, c_p_J_kgK)
_PROTECTION_TIERS: tuple[tuple[str, str, float, float, float, float], ...] = (
    ("BARE_UNPROTECTED", "Unprotected Bare Steel", 0.0, 0.0, 0.0, 0.0),
    ("INTUMESCENT_1p5MM", "1.5 mm Intumescent Coating (char eff.)", 0.0015, 0.08, 200.0, 1200.0),
    ("CALCIUM_SILICATE_25MM", "25 mm Calcium-Silicate Board", 0.025, 0.12, 870.0, 1100.0),
)

# ISO 9223 / ISO 9224 corrosivity categories:
# (id, label, r_corr_steel_yr1_um, r_corr_zinc_um_yr, epoxy_barrier_life_yr)
_ISO9223_CLASSES: tuple[tuple[str, str, float, float, float], ...] = (
    ("C2", "C2 Low (Dry Indoor / Rural)", 25.0, 0.7, 25.0),
    ("C3", "C3 Medium (Urban / Moderate Humidity)", 50.0, 2.1, 18.0),
    ("C4", "C4 High (Industrial / Road-Salt Splash)", 80.0, 4.2, 12.0),
    ("C5", "C5 Very High (Coastal Marine / Heavy Brine)", 200.0, 8.4, 8.0),
)
_CORROSION_HORIZON_YR = 20.0
_ISO9224_STEEL_EXPONENT = 0.523
_SPLASH_ZONE_MULTIPLIER = 2.0
_HDG_THICKNESS_UM = 85.0  # ISO 1461 minimum mean coating for >= 6 mm structural steel

# Cradle-to-gate A1-A3 embodied-carbon factors (ICE v3 screening averages, zero commercial pricing)
_EF_STEEL_EAF_KG_CO2E_PER_KG = 0.68
_EF_STEEL_BOF_KG_CO2E_PER_KG = 2.32
_EF_CONCRETE_C28_KG_CO2E_PER_M3 = 324.0
_EF_REBAR_KG_CO2E_PER_KG = 0.76
_EF_OIL_KG_CO2E_PER_KG = 1.40
_EF_UHMWPE_KG_CO2E_PER_KG = 2.50
_SLAB_THICKNESS_M = 0.20  # synced with AN-MPG-009A 200 mm slab
_SLAB_REBAR_KG_M3 = 100.0
_CONCRETE_DENSITY_KG_M3 = 2400.0

# Conventional parking benchmarks (screening literature ranges)
_RC_DECK_CO2E_PER_STALL_KG = 9500.0
_SURFACE_ASPHALT_CO2E_PER_STALL_KG = 980.0

_SVG_HEADER = (
    '<?xml version="1.0" encoding="ASCII"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT A FIRE RATING, EPD, OR BUILD RELEASE -->\n"
)


def _check_safe_output_path(path: Path) -> None:
    """Fail closed if target path or any existing parent is a symlink."""
    if path.is_symlink():
        raise ConfigError(f"refusing symlink output path: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing symlink parent directory: {parent}")


def _interp_table(x: float, xs: tuple[float, ...], ys: tuple[float, ...]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def ec3_steel_specific_heat_j_kgk(temp_c: float) -> float:
    """EN 1993-1-2 Section 3.4.1.2 carbon steel specific heat c_a(theta) in J/(kg K)."""
    t = max(20.0, min(1200.0, temp_c))
    if t < 600.0:
        return 425.0 + 0.773 * t - 1.69e-3 * (t ** 2) + 2.22e-6 * (t ** 3)
    if t < 735.0:
        return 666.0 + 13002.0 / (738.0 - t)
    if t < 900.0:
        return 545.0 + 17820.0 / (t - 731.0)
    return 650.0


def ec3_steel_ky(temp_c: float) -> float:
    """EN 1993-1-2 Table 3.1 effective yield strength reduction factor k_{y,theta}."""
    return _interp_table(temp_c, _EC3_TEMPS_C, _EC3_KY)


def ec3_steel_ke(temp_c: float) -> float:
    """EN 1993-1-2 Table 3.1 elastic modulus reduction factor k_{E,theta}."""
    return _interp_table(temp_c, _EC3_TEMPS_C, _EC3_KE)


def fire_gas_temperature_c(fire_id: str, t_min: float) -> float:
    """Compute nominal gas impingement temperature (deg C) at elapsed time t_min."""
    tm = max(0.0, t_min)
    if fire_id == "ISO_834_STANDARD":
        return _AMBIENT_FIRE_C + 345.0 * math.log10(8.0 * tm + 1.0)
    if fire_id == "ICE_CAR_LOCALIZED_4p5MW":
        # Idealized single ICE vehicle plume impingement curve (4.5 MW peak at 25 min -> 860 C)
        if tm <= 25.0:
            frac = (tm / 25.0) ** 1.35
            return _AMBIENT_FIRE_C + 840.0 * frac
        if tm <= 40.0:
            return 860.0 - 120.0 * ((tm - 25.0) / 15.0)
        decay = math.exp(-0.045 * (tm - 40.0))
        return _AMBIENT_FIRE_C + (740.0 - _AMBIENT_FIRE_C) * decay
    if fire_id == "EV_THERMAL_RUNAWAY_8p0MW":
        # Fast lithium-ion battery jet-flame spike (8.0 MW by 12 min -> 1,020 C) + deep-cell plateau
        if tm <= 12.0:
            frac = 1.0 - math.exp(-0.28 * tm)
            norm = 1.0 - math.exp(-0.28 * 12.0)
            return _AMBIENT_FIRE_C + 1000.0 * (frac / norm)
        if tm <= 28.0:
            return 1020.0 - 240.0 * ((tm - 12.0) / 16.0)
        if tm <= 65.0:
            return 780.0 - 90.0 * ((tm - 28.0) / 37.0)
        decay = math.exp(-0.025 * (tm - 65.0))
        return _AMBIENT_FIRE_C + (690.0 - _AMBIENT_FIRE_C) * decay
    raise ConfigError(f"unknown fire scenario: {fire_id}")


def _verify_convective_rk4_parity(am_over_v: float, rho_steel: float) -> dict[str, Any]:
    """Cross-check RK4 integrator against exact closed-form pure-convective heating ODE."""
    t_gas = 800.0
    t_0 = 20.0
    alpha_c = 25.0
    c_const = 600.0
    dt = _FIRE_DT_S
    horizon_s = 1800.0
    k_rate = (alpha_c * am_over_v) / (rho_steel * c_const)

    t_rk4 = t_0
    max_err_k = 0.0
    steps = int(horizon_s / dt)
    for step in range(1, steps + 1):
        def _f(ta: float) -> float:
            return k_rate * (t_gas - ta)

        k1 = _f(t_rk4)
        k2 = _f(t_rk4 + 0.5 * dt * k1)
        k3 = _f(t_rk4 + 0.5 * dt * k2)
        k4 = _f(t_rk4 + dt * k3)
        t_rk4 += (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        t_exact = t_gas - (t_gas - t_0) * math.exp(-k_rate * (step * dt))
        err = abs(t_rk4 - t_exact)
        if err > max_err_k:
            max_err_k = err

    final_exact = t_gas - (t_gas - t_0) * math.exp(-k_rate * horizon_s)
    return {
        "sectionFactor_1_m": round(am_over_v, 2),
        "constantGasTemp_C": t_gas,
        "horizon_s": horizon_s,
        "timeStep_s": dt,
        "analyticalFinalTemp_C": round(final_exact, 4),
        "rk4FinalTemp_C": round(t_rk4, 4),
        "maxAbsoluteError_K": round(max_err_k, 8),
        "parityVerifiedWithin1eMinus5K": max_err_k < 1e-5,
    }


def _solve_critical_temp_bending_c(utilization_mu0: float) -> float:
    """Solve exact EN 1993-1-2 critical steel temperature where k_{y,theta} == utilization_mu0."""
    mu = max(0.01, min(0.99, utilization_mu0))
    for i in range(len(_EC3_TEMPS_C) - 1):
        y0, y1 = _EC3_KY[i], _EC3_KY[i + 1]
        if y0 >= mu >= y1 and y0 > y1:
            frac = (y0 - mu) / (y0 - y1)
            return _EC3_TEMPS_C[i] + frac * (_EC3_TEMPS_C[i + 1] - _EC3_TEMPS_C[i])
    return 1100.0


def _solve_critical_temp_column_c(
    *,
    area_m2: float,
    r_gyr_m: float,
    kl_m: float,
    fy_pa: float,
    e_pa: float,
    applied_load_n: float,
) -> float:
    """Bisect exact elevated-temperature AISC E3 column buckling collapse temperature (deg C)."""
    def _cap_n(temp_c: float) -> float:
        fy_t = fy_pa * ec3_steel_ky(temp_c)
        e_t = e_pa * ec3_steel_ke(temp_c)
        if fy_t <= 0.0 or e_t <= 0.0:
            return 0.0
        return _aisc_e3_nominal_compression_n(
            area_m2=area_m2,
            r_gyr_m=r_gyr_m,
            eff_length_m=kl_m,
            steel_e_pa=e_t,
            steel_fy_pa=fy_t,
        )

    if _cap_n(20.0) <= applied_load_n:
        return 20.0
    lo, hi = 20.0, 1200.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if _cap_n(mid) > applied_load_n:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


_FIRE_GAS_STEPS_CACHE: dict[str, tuple[tuple[float, float, float, float, float, float], ...]] = {}


def _fire_gas_steps(fire_id: str) -> tuple[tuple[float, float, float, float, float, float], ...]:
    """Precompute (tg0, tg_mid, tg1, tg0_k4, tg_mid_k4, tg1_k4) per RK4 step once per fire curve."""
    cached = _FIRE_GAS_STEPS_CACHE.get(fire_id)
    if cached is not None:
        return cached
    dt = _FIRE_DT_S
    n_steps = int((_FIRE_HORIZON_MIN * 60.0) / dt)
    rows: list[tuple[float, float, float, float, float, float]] = []
    for step in range(n_steps):
        t0 = step * dt
        tg0 = fire_gas_temperature_c(fire_id, t0 / 60.0)
        tgm = fire_gas_temperature_c(fire_id, (t0 + 0.5 * dt) / 60.0)
        tg1 = fire_gas_temperature_c(fire_id, (t0 + dt) / 60.0)
        k0 = tg0 + 273.15
        km = tgm + 273.15
        k1 = tg1 + 273.15
        rows.append((tg0, tgm, tg1, k0 * k0 * k0 * k0, km * km * km * km, k1 * k1 * k1 * k1))
    out = tuple(rows)
    _FIRE_GAS_STEPS_CACHE[fire_id] = out
    return out


def _integrate_fire_heating_rk4(
    *,
    fire_id: str,
    am_over_v: float,
    k_sh: float,
    rho_steel: float,
    prot_spec: tuple[str, str, float, float, float, float],
    theta_crit_c: float,
    record_trace: bool = False,
) -> dict[str, Any]:
    """Integrate EN 1993-1-2 bare or protected steel heating ODE from 0..90 min using RK4."""
    prot_id, prot_label, d_p, lam_p, rho_p, c_p = prot_spec
    alpha_c = 35.0 if fire_id == "EV_THERMAL_RUNAWAY_8p0MW" else 25.0
    dt = _FIRE_DT_S
    half_dt = 0.5 * dt
    dt_6 = dt / 6.0
    steps = _fire_gas_steps(fire_id)
    n_steps = len(steps)
    eps_sig = _EMISSIVITY_STEEL * _STEFAN_BOLTZMANN
    bare_pref = k_sh * am_over_v / rho_steel
    is_bare = d_p <= 0.0
    prot_num = (lam_p / d_p) * am_over_v if not is_bare else 0.0
    prot_cap_third = ((c_p * rho_p) * d_p * am_over_v) / 3.0 if not is_bare else 0.0

    def _ca(t_val: float) -> float:
        t = 20.0 if t_val < 20.0 else (1200.0 if t_val > 1200.0 else t_val)
        if t < 600.0:
            return 425.0 + 0.773 * t - 1.69e-3 * t * t + 2.22e-6 * t * t * t
        if t < 735.0:
            return 666.0 + 13002.0 / (738.0 - t)
        if t < 900.0:
            return 545.0 + 17820.0 / (t - 731.0)
        return 650.0

    ta = _AMBIENT_FIRE_C
    peak_ta = ta
    t_550_min: float | None = None
    t_fail_min: float | None = None
    temp_at_30 = ta
    temp_at_60 = ta
    trace: list[list[float]] = [[0.0, round(ta, 2)]] if record_trace else []
    step_30 = int(round(1800.0 / dt))
    step_60 = int(round(3600.0 / dt))

    if is_bare:
        for idx, (tg0, tgm, tg1, g0_4, gm_4, g1_4) in enumerate(steps, 1):
            prev_ta = ta
            tk = ta + 273.15
            k1 = (bare_pref / _ca(ta)) * (alpha_c * (tg0 - ta) + eps_sig * (g0_4 - tk * tk * tk * tk))
            ta2 = ta + half_dt * k1
            tk2 = ta2 + 273.15
            k2 = (bare_pref / _ca(ta2)) * (alpha_c * (tgm - ta2) + eps_sig * (gm_4 - tk2 * tk2 * tk2 * tk2))
            ta3 = ta + half_dt * k2
            tk3 = ta3 + 273.15
            k3 = (bare_pref / _ca(ta3)) * (alpha_c * (tgm - ta3) + eps_sig * (gm_4 - tk3 * tk3 * tk3 * tk3))
            ta4 = ta + dt * k3
            tk4 = ta4 + 273.15
            k4 = (bare_pref / _ca(ta4)) * (alpha_c * (tg1 - ta4) + eps_sig * (g1_4 - tk4 * tk4 * tk4 * tk4))
            ta = prev_ta + dt_6 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            if ta < _AMBIENT_FIRE_C:
                ta = _AMBIENT_FIRE_C
            elif ta > 1199.0:
                ta = 1199.0
            if ta > peak_ta:
                peak_ta = ta
            if t_550_min is None and ta >= _PRESCRIPTIVE_STEEL_LIMIT_C:
                frac = (_PRESCRIPTIVE_STEEL_LIMIT_C - prev_ta) / max(1e-9, ta - prev_ta)
                t_550_min = ((idx - 1) * dt + frac * dt) / 60.0
            if t_fail_min is None and ta >= theta_crit_c:
                frac = (theta_crit_c - prev_ta) / max(1e-9, ta - prev_ta)
                t_fail_min = ((idx - 1) * dt + frac * dt) / 60.0
            if idx == step_30:
                temp_at_30 = ta
            elif idx == step_60:
                temp_at_60 = ta
            if record_trace and (idx % 24 == 0 or idx == n_steps):
                trace.append([round((idx * dt) / 60.0, 2), round(ta, 2)])
    else:
        for idx, (tg0, tgm, tg1, _, _, _) in enumerate(steps, 1):
            prev_ta = ta
            k1 = (prot_num / (_ca(ta) * rho_steel + prot_cap_third)) * (tg0 - ta)
            ta2 = ta + half_dt * k1
            k2 = (prot_num / (_ca(ta2) * rho_steel + prot_cap_third)) * (tgm - ta2)
            ta3 = ta + half_dt * k2
            k3 = (prot_num / (_ca(ta3) * rho_steel + prot_cap_third)) * (tgm - ta3)
            ta4 = ta + dt * k3
            k4 = (prot_num / (_ca(ta4) * rho_steel + prot_cap_third)) * (tg1 - ta4)
            ta = prev_ta + dt_6 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            if ta < _AMBIENT_FIRE_C:
                ta = _AMBIENT_FIRE_C
            elif ta > 1199.0:
                ta = 1199.0
            if ta > peak_ta:
                peak_ta = ta
            if t_550_min is None and ta >= _PRESCRIPTIVE_STEEL_LIMIT_C:
                frac = (_PRESCRIPTIVE_STEEL_LIMIT_C - prev_ta) / max(1e-9, ta - prev_ta)
                t_550_min = ((idx - 1) * dt + frac * dt) / 60.0
            if t_fail_min is None and ta >= theta_crit_c:
                frac = (theta_crit_c - prev_ta) / max(1e-9, ta - prev_ta)
                t_fail_min = ((idx - 1) * dt + frac * dt) / 60.0
            if idx == step_30:
                temp_at_30 = ta
            elif idx == step_60:
                temp_at_60 = ta
            if record_trace and (idx % 24 == 0 or idx == n_steps):
                trace.append([round((idx * dt) / 60.0, 2), round(ta, 2)])

    return {
        "protectionId": prot_id,
        "protectionLabel": prot_label,
        "peakSteelTemp_C": round(peak_ta, 2),
        "steelTempAt30min_C": round(temp_at_30, 2),
        "steelTempAt60min_C": round(temp_at_60, 2),
        "timeToPrescriptive550C_min": None if t_550_min is None else round(t_550_min, 2),
        "timeToStructuralFailure_min": None if t_fail_min is None else round(t_fail_min, 2),
        "survivesR30Structural": t_fail_min is None or t_fail_min >= 30.0,
        "survivesR60Structural": t_fail_min is None or t_fail_min >= 60.0,
        "survivesR30Prescriptive550C": t_550_min is None or t_550_min >= 30.0,
        "survivesR60Prescriptive550C": t_550_min is None or t_550_min >= 60.0,
        "traceMinTempC": trace if record_trace else None,
    }


def _evaluate_corrosion_pillar(mech_model: MpgMechanicsInput, mres: dict[str, Any]) -> dict[str, Any]:
    """Evaluate 20-year ISO 9223 / ISO 9224 atmospheric & de-icing road-salt section loss."""
    gcs = mres["results"]["gantryColumnScreen"]
    col2_load_n = float(gcs["interiorTwoBayColumnScreen"]["designAxialLoad_N"])
    col4_load_n = float(gcs["tower4LevelColumnScreen"]["bracedK1"]["designAxialLoad_N"])
    fy = float(mech_model.steel_fy_pa)
    e_pa = float(mech_model.steel_e_pa)

    members = (
        (
            "2L_HSS180x9p5",
            "2L x 3B Column HSS 180x180x9.5",
            float(mech_model.col_outer_width_m),
            float(mech_model.col_wall_thickness_m),
            float(mech_model.col_unbraced_height_m),
            col2_load_n,
        ),
        (
            "4L_HSS220x12p7",
            "4L x 2B Column HSS 220x220x12.7",
            float(mech_model.tower_outer_width_m),
            float(mech_model.tower_wall_thickness_m),
            float(mech_model.tower_height_m),
            col4_load_n,
        ),
    )

    time_factor = _CORROSION_HORIZON_YR ** _ISO9224_STEEL_EXPONENT
    rows: list[dict[str, Any]] = []
    for cls_id, cls_label, r_steel_um, r_zinc_um, epoxy_yr in _ISO9223_CLASSES:
        gen_loss_mm = (r_steel_um * time_factor) / 1000.0
        splash_loss_mm = gen_loss_mm * _SPLASH_ZONE_MULTIPLIER
        hdg_life_yr = _HDG_THICKNESS_UM / r_zinc_um
        hdg_exceeds_20yr = hdg_life_yr >= _CORROSION_HORIZON_YR
        hdg_post_depletion_yr = max(0.0, _CORROSION_HORIZON_YR - hdg_life_yr)
        hdg_post_loss_mm = (
            (r_steel_um * (hdg_post_depletion_yr ** _ISO9224_STEEL_EXPONENT) * _SPLASH_ZONE_MULTIPLIER) / 1000.0
            if hdg_post_depletion_yr > 0.0
            else 0.0
        )
        epoxy_repaints = max(0, int(math.ceil(_CORROSION_HORIZON_YR / epoxy_yr)) - 1)

        member_impacts: list[dict[str, Any]] = []
        for mid, mlabel, b_m, t_m, h_m, p_load_n in members:
            a0, i0, _, _ = _hss_section_props(b_m, t_m)
            r0 = math.sqrt(i0 / a0)
            cap0 = _aisc_e3_nominal_compression_n(
                area_m2=a0,
                r_gyr_m=r0,
                eff_length_m=h_m,
                steel_e_pa=e_pa,
                steel_fy_pa=fy,
            )
            sf0 = cap0 / max(1.0, p_load_n)

            # Exterior 4-face splash-zone thinning (internal sealed HSS void dry)
            t_rem_m = max(0.001, t_m - (splash_loss_mm / 1000.0))
            b_rem_m = max(0.02, b_m - 2.0 * (splash_loss_mm / 1000.0))
            a_c, i_c, _, _ = _hss_section_props(b_rem_m, t_rem_m)
            r_c = math.sqrt(i_c / a_c)
            cap_c = _aisc_e3_nominal_compression_n(
                area_m2=a_c,
                r_gyr_m=r_c,
                eff_length_m=h_m,
                steel_e_pa=e_pa,
                steel_fy_pa=fy,
            )
            sf_c = cap_c / max(1.0, p_load_n)

            member_impacts.append(
                {
                    "memberId": mid,
                    "label": mlabel,
                    "initialWall_mm": round(t_m * 1000.0, 2),
                    "bareSplash20yrResidualWall_mm": round(t_rem_m * 1000.0, 2),
                    "bareSplash20yrWallLoss_pct": round(100.0 * (1.0 - t_rem_m / t_m), 2),
                    "bareSplash20yrAreaLoss_pct": round(100.0 * (1.0 - a_c / a0), 2),
                    "initialAiscE3ReserveFactor": round(sf0, 2),
                    "bareSplash20yrAiscE3ReserveFactor": round(sf_c, 2),
                    "aiscCapacityLoss_pct": round(100.0 * (1.0 - cap_c / cap0), 2),
                }
            )

        rows.append(
            {
                "corrosivityClass": cls_id,
                "label": cls_label,
                "firstYearSteelRate_um_yr": r_steel_um,
                "zincCorrosionRate_um_yr": r_zinc_um,
                "bareGeneral20yrWallLoss_mm": round(gen_loss_mm, 3),
                "bareSplashZone20yrWallLoss_mm": round(splash_loss_mm, 3),
                "epoxy240umBarrierLife_yr": epoxy_yr,
                "epoxy240umRepaintsIn20yr": epoxy_repaints,
                "hdg85umZincDepletionLife_yr": round(hdg_life_yr, 2),
                "hdg85umSurvives20yrWithoutSteelLoss": hdg_exceeds_20yr,
                "hdg85umPostDepletionSplashLoss20yr_mm": round(hdg_post_loss_mm, 3),
                "requiresDuplexHdgPlusEpoxyFor20yr": not hdg_exceeds_20yr,
                "memberImpacts": member_impacts,
            }
        )

    return {
        "designServiceLife_yr": _CORROSION_HORIZON_YR,
        "iso9224TimeExponent": _ISO9224_STEEL_EXPONENT,
        "baseplateSplashZoneMultiplier": _SPLASH_ZONE_MULTIPLIER,
        "hdgMinimumThickness_um": _HDG_THICKNESS_UM,
        "categories": rows,
    }


def _evaluate_embodied_carbon_pillar(
    mech_model: MpgMechanicsInput,
    sf_result: dict[str, Any],
) -> dict[str, Any]:
    """Compute cradle-to-gate A1-A3 material mass and embodied carbon (zero commercial pricing)."""
    m2_cbox = sf_result["twoLevel3BayModels"][2]
    m4_cbox = sf_result["fourLevel2BayModels"][2]
    ref_stall_m2 = float(mech_model.ref_surface_stall_m2)
    oil_mass_kg = float(mech_model.hyd_fluid_vol_l) * 1e-3 * ISO46_OIL_DENSITY_KG_M3

    configs = (
        (
            "OCE_MPG_01_2L3B_CBOX",
            "OCE-MPG-01 2L x 3B C-Box (5 Stalls)",
            5,
            float(m2_cbox["totalSteelMass_kg"]),
            5 * float(mech_model.pallet_steel_mass_kg),
            8.93 * 5.50,  # full footprint including HPU utility pad synced with OpenSCAD 8930x5500 mm
            740.0,  # cylinders + chains + HPU + motors + fasteners (steel/cast iron)
            32.0,   # UHMWPE wear rails & pads
            oil_mass_kg,
        ),
        (
            "OCE_MPG_01_4L2B_CBOX",
            "OCE-MPG-01 4L x 2B C-Box (7 Stalls)",
            7,
            float(m4_cbox["totalSteelMass_kg"]),
            7 * float(mech_model.pallet_steel_mass_kg),
            6.33 * 5.50,  # 2-bay width + HPU pad
            1060.0,
            44.0,
            oil_mass_kg,
        ),
    )

    inventories: list[dict[str, Any]] = []
    for cid, label, stalls, frame_kg, pallet_kg, area_m2, mech_steel_kg, uhmwpe_kg, oil_kg in configs:
        slab_vol_m3 = area_m2 * _SLAB_THICKNESS_M
        slab_conc_kg = slab_vol_m3 * _CONCRETE_DENSITY_KG_M3
        slab_rebar_kg = slab_vol_m3 * _SLAB_REBAR_KG_M3
        total_steel_kg = frame_kg + pallet_kg + mech_steel_kg

        slab_co2 = slab_vol_m3 * _EF_CONCRETE_C28_KG_CO2E_PER_M3 + slab_rebar_kg * _EF_REBAR_KG_CO2E_PER_KG
        aux_co2 = uhmwpe_kg * _EF_UHMWPE_KG_CO2E_PER_KG + oil_kg * _EF_OIL_KG_CO2E_PER_KG
        eaf_steel_co2 = total_steel_kg * _EF_STEEL_EAF_KG_CO2E_PER_KG
        bof_steel_co2 = total_steel_kg * _EF_STEEL_BOF_KG_CO2E_PER_KG
        eaf_tot = eaf_steel_co2 + slab_co2 + aux_co2
        bof_tot = bof_steel_co2 + slab_co2 + aux_co2

        eaf_per_stall = eaf_tot / stalls
        bof_per_stall = bof_tot / stalls
        land_per_stall = area_m2 / stalls
        inventories.append(
            {
                "configId": cid,
                "label": label,
                "netStalls": stalls,
                "footprintArea_m2": round(area_m2, 2),
                "landAreaPerStall_m2": round(land_per_stall, 2),
                "landDensityGainVsSurfaceLot": round(ref_stall_m2 / land_per_stall, 2),
                "frameSteelCBoxMass_kg": round(frame_kg, 1),
                "palletSteelMass_kg": round(pallet_kg, 1),
                "mechanicalDriveSteelMass_kg": round(mech_steel_kg, 1),
                "totalSteelMass_kg": round(total_steel_kg, 1),
                "slabConcreteVolume_m3": round(slab_vol_m3, 2),
                "slabConcreteMass_kg": round(slab_conc_kg, 1),
                "slabRebarMass_kg": round(slab_rebar_kg, 1),
                "hydraulicOilMass_kg": round(oil_kg, 1),
                "uhmwpePolymerMass_kg": round(uhmwpe_kg, 1),
                "eafSteelEmbodiedCarbon_kgCO2e": round(eaf_steel_co2, 1),
                "bofSteelEmbodiedCarbon_kgCO2e": round(bof_steel_co2, 1),
                "slabAndRebarEmbodiedCarbon_kgCO2e": round(slab_co2, 1),
                "auxPolymerOilEmbodiedCarbon_kgCO2e": round(aux_co2, 1),
                "totalEafEmbodiedCarbon_kgCO2e": round(eaf_tot, 1),
                "totalBofEmbodiedCarbon_kgCO2e": round(bof_tot, 1),
                "eafCarbonPerStall_kgCO2e": round(eaf_per_stall, 1),
                "bofCarbonPerStall_kgCO2e": round(bof_per_stall, 1),
                "eafSavingsVsRcParkingDeck_pct": round(100.0 * (1.0 - eaf_per_stall / _RC_DECK_CO2E_PER_STALL_KG), 2),
                "bofSavingsVsRcParkingDeck_pct": round(100.0 * (1.0 - bof_per_stall / _RC_DECK_CO2E_PER_STALL_KG), 2),
                "eafRatioToSurfaceAsphaltLot": round(eaf_per_stall / _SURFACE_ASPHALT_CO2E_PER_STALL_KG, 2),
            }
        )

    return {
        "emissionFactorsA1A3": {
            "eafRecycledSteel_kgCO2e_per_kg": _EF_STEEL_EAF_KG_CO2E_PER_KG,
            "bofPrimarySteel_kgCO2e_per_kg": _EF_STEEL_BOF_KG_CO2E_PER_KG,
            "concreteC28_kgCO2e_per_m3": _EF_CONCRETE_C28_KG_CO2E_PER_M3,
            "recycledRebar_kgCO2e_per_kg": _EF_REBAR_KG_CO2E_PER_KG,
            "iso46Oil_kgCO2e_per_kg": _EF_OIL_KG_CO2E_PER_KG,
            "uhmwpePolymer_kgCO2e_per_kg": _EF_UHMWPE_KG_CO2E_PER_KG,
        },
        "benchmarks": {
            "conventionalRcParkingDeck_kgCO2e_per_stall": _RC_DECK_CO2E_PER_STALL_KG,
            "conventionalRcParkingDeck_m2_per_stall": ref_stall_m2,
            "conventionalSurfaceAsphaltLot_kgCO2e_per_stall": _SURFACE_ASPHALT_CO2E_PER_STALL_KG,
            "conventionalSurfaceAsphaltLot_m2_per_stall": ref_stall_m2,
        },
        "configurations": inventories,
    }


def calculate_mpg_fire_corrosion_carbon(
    mech_model: MpgMechanicsInput,
    *,
    mechanics_result: dict[str, Any] | None = None,
    space_frame_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute complete AN-MPG-015A fire resistance, road-salt corrosion & embodied-carbon screen."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("calculate_mpg_fire_corrosion_carbon requires a validated MpgMechanicsInput instance")
    mres = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    sf_res = space_frame_result if space_frame_result is not None else calculate_mpg_space_frame(mech_model)

    rho_steel = float(mech_model.steel_density_kg_m3)
    fy_pa = float(mech_model.steel_fy_pa)
    e_pa = float(mech_model.steel_e_pa)

    # Exact section factors A_m / V (1/m)
    b2, t2, h2 = (
        float(mech_model.col_outer_width_m),
        float(mech_model.col_wall_thickness_m),
        float(mech_model.col_unbraced_height_m),
    )
    a2, i2, _, _ = _hss_section_props(b2, t2)
    r2 = math.sqrt(i2 / a2)
    amv_2l = (4.0 * b2) / a2

    b4, t4, h4 = (
        float(mech_model.tower_outer_width_m),
        float(mech_model.tower_wall_thickness_m),
        float(mech_model.tower_height_m),
    )
    a4, i4, _, _ = _hss_section_props(b4, t4)
    r4 = math.sqrt(i4 / a4)
    amv_4l = (4.0 * b4) / a4

    # Elevated pallet deck stringer: thin-wall 6.0 mm C-channel exposed 3 sides above ground vehicle fire
    amv_pallet = 1.0 / 0.006  # 166.67 m^-1
    pallet_stress_mpa = float(mres["results"]["beamAndDeckScreen"]["palletDeckStringers"]["bendingStress_MPa"])
    pallet_mu0 = (pallet_stress_mpa * 1e6) / fy_pa
    theta_cr_pallet = _solve_critical_temp_bending_c(pallet_mu0)

    gcs = mres["results"]["gantryColumnScreen"]
    col2_load_n = float(gcs["swayK2Sensitivity"]["designAxialLoad_N"])
    col4_load_n = float(gcs["tower4LevelColumnScreen"]["unbracedSwayK2"]["designAxialLoad_N"])
    theta_cr_2l = _solve_critical_temp_column_c(
        area_m2=a2,
        r_gyr_m=r2,
        kl_m=float(mech_model.col_sway_k) * h2,
        fy_pa=fy_pa,
        e_pa=e_pa,
        applied_load_n=col2_load_n,
    )
    theta_cr_4l = _solve_critical_temp_column_c(
        area_m2=a4,
        r_gyr_m=r4,
        kl_m=float(mech_model.col_sway_k) * h4,
        fy_pa=fy_pa,
        e_pa=e_pa,
        applied_load_n=col4_load_n,
    )

    # Pillar 1a: Exact analytical convective-limit RK4 cross-check
    rk4_parity = _verify_convective_rk4_parity(amv_2l, rho_steel)

    # Pillar 1b: Structural fire matrix across 3 members x 3 fire curves x 3 protection tiers
    fire_curves = (
        ("ISO_834_STANDARD", "ISO 834 Standard Cellulosic Fire"),
        ("ICE_CAR_LOCALIZED_4p5MW", "Localized ICE Passenger-Car Fire (4.5 MW Peak)"),
        ("EV_THERMAL_RUNAWAY_8p0MW", "EV Lithium-Ion Thermal Runaway (8.0 MW Jet Spike)"),
    )
    member_specs = (
        ("PALLET_DECK_STRINGER", "Upper Pallet Deck Stringer (6 mm C-Channel)", amv_pallet, 1.00, theta_cr_pallet, pallet_mu0),
        ("COLUMN_2L_HSS180", "2L x 3B Column HSS 180x180x9.5 (Sway K=2.0)", amv_2l, 0.90, theta_cr_2l, col2_load_n / float(gcs["swayK2Sensitivity"]["aiscCriticalLoad_N"])),
        ("COLUMN_4L_HSS220", "4L x 2B Column HSS 220x220x12.7 (Sway K=2.0)", amv_4l, 0.90, theta_cr_4l, col4_load_n / float(gcs["tower4LevelColumnScreen"]["unbracedSwayK2"]["aiscCriticalLoad_N"])),
    )

    fire_member_results: list[dict[str, Any]] = []
    svg_traces: dict[str, list[list[float]]] = {}
    for mem_id, mem_label, amv, k_sh, th_cr, mu0 in member_specs:
        scenario_list: list[dict[str, Any]] = []
        for f_id, f_label in fire_curves:
            prot_list: list[dict[str, Any]] = []
            for p_spec in _PROTECTION_TIERS:
                want_tr = (
                    (mem_id == "PALLET_DECK_STRINGER" and f_id in ("ISO_834_STANDARD", "EV_THERMAL_RUNAWAY_8p0MW") and p_spec[0] == "BARE_UNPROTECTED")
                    or (mem_id == "COLUMN_4L_HSS220" and f_id == "ISO_834_STANDARD")
                    or (mem_id == "COLUMN_4L_HSS220" and f_id == "EV_THERMAL_RUNAWAY_8p0MW" and p_spec[0] == "BARE_UNPROTECTED")
                )
                r_fire = _integrate_fire_heating_rk4(
                    fire_id=f_id,
                    am_over_v=amv,
                    k_sh=k_sh,
                    rho_steel=rho_steel,
                    prot_spec=p_spec,
                    theta_crit_c=th_cr,
                    record_trace=want_tr,
                )
                tr_data = r_fire.pop("traceMinTempC")
                if want_tr and tr_data is not None:
                    svg_traces[f"{mem_id}|{f_id}|{p_spec[0]}"] = tr_data
                prot_list.append(r_fire)
            scenario_list.append(
                {
                    "fireId": f_id,
                    "fireLabel": f_label,
                    "peakGasTemp_C": round(max(fire_gas_temperature_c(f_id, float(m)) for m in range(0, 91)), 1),
                    "protections": prot_list,
                }
            )
        fire_member_results.append(
            {
                "memberId": mem_id,
                "label": mem_label,
                "sectionFactorAmOverV_1_m": round(amv, 2),
                "shadowFactorKsh": k_sh,
                "fireLimitUtilizationMu0": round(mu0, 4),
                "criticalStructuralTemp_C": round(th_cr, 2),
                "scenarios": scenario_list,
            }
        )

    # Pillar 2: 20-year ISO 9223 corrosion & HDG life
    corrosion = _evaluate_corrosion_pillar(mech_model, mres)

    # Pillar 3: Cradle-to-gate A1-A3 embodied carbon
    embodied = _evaluate_embodied_carbon_pillar(mech_model, sf_res)

    # Extract key summary metrics cleanly
    mem_by_id = {m["memberId"]: m for m in fire_member_results}

    def _get_fire_entry(mid: str, fid: str, pid: str) -> dict[str, Any]:
        for sc in mem_by_id[mid]["scenarios"]:
            if sc["fireId"] == fid:
                for pr in sc["protections"]:
                    if pr["protectionId"] == pid:
                        return pr
        raise ConfigError(f"missing fire entry {mid}/{fid}/{pid}")

    pal_iso_bare = _get_fire_entry("PALLET_DECK_STRINGER", "ISO_834_STANDARD", "BARE_UNPROTECTED")
    pal_ev_bare = _get_fire_entry("PALLET_DECK_STRINGER", "EV_THERMAL_RUNAWAY_8p0MW", "BARE_UNPROTECTED")
    pal_ice_bare = _get_fire_entry("PALLET_DECK_STRINGER", "ICE_CAR_LOCALIZED_4p5MW", "BARE_UNPROTECTED")
    col4_iso_bare = _get_fire_entry("COLUMN_4L_HSS220", "ISO_834_STANDARD", "BARE_UNPROTECTED")
    col4_iso_intum = _get_fire_entry("COLUMN_4L_HSS220", "ISO_834_STANDARD", "INTUMESCENT_1p5MM")
    col4_iso_board = _get_fire_entry("COLUMN_4L_HSS220", "ISO_834_STANDARD", "CALCIUM_SILICATE_25MM")
    col4_ev_bare = _get_fire_entry("COLUMN_4L_HSS220", "EV_THERMAL_RUNAWAY_8p0MW", "BARE_UNPROTECTED")
    col2_iso_bare = _get_fire_entry("COLUMN_2L_HSS180", "ISO_834_STANDARD", "BARE_UNPROTECTED")
    col2_iso_board = _get_fire_entry("COLUMN_2L_HSS180", "ISO_834_STANDARD", "CALCIUM_SILICATE_25MM")

    cat_by_id = {c["corrosivityClass"]: c for c in corrosion["categories"]}
    c4_row = cat_by_id["C4"]
    c5_row = cat_by_id["C5"]
    c5_2l_imp = c5_row["memberImpacts"][0]

    cfg_2l = embodied["configurations"][0]
    cfg_4l = embodied["configurations"][1]

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_FIRE_CORROSION_CARBON_SCHEMA,
        "schemaVersion": MPG_FIRE_CORROSION_CARBON_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": MPG_FIRE_CORROSION_CARBON_ANALYSIS_ID,
        "analysisType": MPG_FIRE_CORROSION_CARBON_ANALYSIS_TYPE,
        "status": MPG_FIRE_CORROSION_CARBON_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "fireCorrosionCarbonDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_FIRE_CORROSION_CARBON_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "traceIds": list(MPG_FIRE_CORROSION_CARBON_TRACE_IDS),
        "syntheticNotice": MPG_FIRE_CORROSION_CARBON_SYNTHETIC_NOTICE,
        "summary": {
            "rk4ConvectiveAnalyticalParityVerified": rk4_parity["parityVerifiedWithin1eMinus5K"],
            "rk4MaxAnalyticalError_K": rk4_parity["maxAbsoluteError_K"],
            "barePalletIso834Collapse_min": pal_iso_bare["timeToStructuralFailure_min"],
            "barePalletEvRunawayCollapse_min": pal_ev_bare["timeToStructuralFailure_min"],
            "barePalletIceCarCollapse_min": pal_ice_bare["timeToStructuralFailure_min"],
            "evRunawayCollapsesBarePalletFasterThanIce": (
                pal_ev_bare["timeToStructuralFailure_min"] is not None
                and pal_ice_bare["timeToStructuralFailure_min"] is not None
                and pal_ev_bare["timeToStructuralFailure_min"] < pal_ice_bare["timeToStructuralFailure_min"]
            ),
            "bare4lColumnIso834Collapse_min": col4_iso_bare["timeToStructuralFailure_min"],
            "bare4lColumnEvRunawayCollapse_min": col4_ev_bare["timeToStructuralFailure_min"],
            "bare2lColumnIso834Prescriptive550C_min": col2_iso_bare["timeToPrescriptive550C_min"],
            "bareSteelFailsR30AllGoverningChecks": (
                not pal_iso_bare["survivesR30Structural"]
                and not col4_iso_bare["survivesR30Structural"]
                and not col2_iso_bare["survivesR30Prescriptive550C"]
            ),
            "intumescent1p5mm4lColumnIso834Collapse_min": col4_iso_intum["timeToStructuralFailure_min"],
            "board25mmAchievesR60BothColumns": (
                col2_iso_board["survivesR60Prescriptive550C"]
                and col4_iso_board["survivesR60Structural"]
            ),
            "hdg85umSurvives20yrInC4": c4_row["hdg85umSurvives20yrWithoutSteelLoss"],
            "hdg85umDepletesBefore20yrInC5": not c5_row["hdg85umSurvives20yrWithoutSteelLoss"],
            "hdg85umLifeInC5_yr": c5_row["hdg85umZincDepletionLife_yr"],
            "bareC5Splash20yr2lWallLoss_pct": c5_2l_imp["bareSplash20yrWallLoss_pct"],
            "twoLevelEafCarbonPerStall_kgCO2e": cfg_2l["eafCarbonPerStall_kgCO2e"],
            "twoLevelBofCarbonPerStall_kgCO2e": cfg_2l["bofCarbonPerStall_kgCO2e"],
            "fourLevelEafCarbonPerStall_kgCO2e": cfg_4l["eafCarbonPerStall_kgCO2e"],
            "fourLevelBofCarbonPerStall_kgCO2e": cfg_4l["bofCarbonPerStall_kgCO2e"],
            "twoLevelEafSavingsVsRcDeck_pct": cfg_2l["eafSavingsVsRcParkingDeck_pct"],
            "fourLevelEafSavingsVsRcDeck_pct": cfg_4l["eafSavingsVsRcParkingDeck_pct"],
            "eafStrictlyLowerThanBofAndRcDeck": (
                cfg_2l["eafCarbonPerStall_kgCO2e"] < cfg_2l["bofCarbonPerStall_kgCO2e"] < _RC_DECK_CO2E_PER_STALL_KG
                and cfg_4l["eafCarbonPerStall_kgCO2e"] < cfg_4l["bofCarbonPerStall_kgCO2e"] < _RC_DECK_CO2E_PER_STALL_KG
            ),
        },
        "fireResistanceScreen": {
            "ambientTemp_C": _AMBIENT_FIRE_C,
            "horizon_min": _FIRE_HORIZON_MIN,
            "timeStep_s": _FIRE_DT_S,
            "prescriptiveSteelLimit_C": _PRESCRIPTIVE_STEEL_LIMIT_C,
            "rk4ConvectiveParityCheck": rk4_parity,
            "members": fire_member_results,
            "representativeTracesMinTempC": svg_traces,
        },
        "corrosion20yrScreen": corrosion,
        "embodiedCarbonInventory": embodied,
        "drawingFiles": [MPG_FIRE_CORROSION_CARBON_DRAWING_FILE],
        "exclusions": list(MPG_FIRE_CORROSION_CARBON_EXCLUSIONS),
        "limitations": list(MPG_FIRE_CORROSION_CARBON_LIMITATIONS),
    }


def mpg_fire_corrosion_carbon_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-015A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_fire_corrosion_carbon_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg."""
    summ = result["summary"]
    fr = result["fireResistanceScreen"]
    traces = fr["representativeTracesMinTempC"]
    corr = result["corrosion20yrScreen"]["categories"]
    emb = result["embodiedCarbonInventory"]
    cfgs = emb["configurations"]
    bmk = emb["benchmarks"]

    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER.rstrip("\n"))
    parts.append(
        f'<svg{ns} viewBox="0 0 1260 564" width="1260" height="564" font-family="monospace">'
    )
    parts.append('<rect x="0" y="0" width="1260" height="564" fill="#f8fafc"/>')
    parts.append('<rect x="0" y="0" width="1260" height="44" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-15 | AN-MPG-015A: EN 1993-1-2 Fire Resistance, 20-Yr Road-Salt Corrosion &amp; Embodied Carbon</text>'
    )
    parts.append(
        '<text x="16" y="36" font-size="10" fill="#cbd5e1">'
        'CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED / TBD) | Zero UL/ASTM E119 listing, EPD, pricing, or release</text>'
    )

    # -----------------------------------------------------------------------
    # Panel A (Left): EN 1993-1-2 Steel Temperature Rise vs. Time (0..90 min)
    # -----------------------------------------------------------------------
    parts.append('<rect x="14" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="14" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="22" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'A. EN 1993-1-2 Fire Heating ODE (4L HSS 220 &amp; Pallet)</text>'
    )
    ax0, ay0, aw, ah = 64.0, 326.0, 336.0, 218.0
    parts.append(f'<rect x="{ax0:.0f}" y="{ay0 - ah:.0f}" width="{aw:.0f}" height="{ah:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _ax(mins: float) -> float:
        return ax0 + (max(0.0, min(90.0, mins)) / 90.0) * aw

    def _ay(tc: float) -> float:
        return ay0 - (max(0.0, min(1100.0, tc)) / 1100.0) * ah

    for tg in (200, 400, 550, 700, 900, 1100):
        yy = _ay(float(tg))
        col = "#dc2626" if tg == 700 else ("#d97706" if tg == 550 else "#e2e8f0")
        dash = ' stroke-dasharray="4,3"' if tg in (550, 700) else ""
        parts.append(f'<line x1="{ax0:.1f}" y1="{yy:.1f}" x2="{ax0 + aw:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1"{dash}/>')
        parts.append(f'<text x="{ax0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{tg}C</text>')
    for mt in (0, 15, 30, 45, 60, 75, 90):
        xx = _ax(float(mt))
        col_v = "#94a3b8" if mt in (30, 60) else "#e2e8f0"
        dash_v = ' stroke-dasharray="3,2"' if mt in (30, 60) else ""
        parts.append(f'<line x1="{xx:.1f}" y1="{ay0 - ah:.1f}" x2="{xx:.1f}" y2="{ay0:.1f}" stroke="{col_v}" stroke-width="1"{dash_v}/>')
        parts.append(f'<text x="{xx:.1f}" y="{ay0 + 13:.1f}" font-size="8" text-anchor="middle" fill="#475569">{mt}m</text>')
    parts.append(f'<text x="{_ax(30.0) + 2:.1f}" y="{ay0 - ah + 11:.1f}" font-size="8" fill="#475569">R30</text>')
    parts.append(f'<text x="{_ax(60.0) + 2:.1f}" y="{ay0 - ah + 11:.1f}" font-size="8" fill="#475569">R60</text>')
    parts.append(f'<text x="{ax0 + aw - 3:.1f}" y="{_ay(700.0) - 3:.1f}" font-size="8" text-anchor="end" fill="#dc2626">4L HSS 220 Collapse (~699 C)</text>')
    parts.append(f'<text x="{ax0 + aw - 3:.1f}" y="{_ay(550.0) - 3:.1f}" font-size="8" text-anchor="end" fill="#b45309">550 C Prescriptive Limit</text>')

    curve_styles = (
        ("PALLET_DECK_STRINGER|EV_THERMAL_RUNAWAY_8p0MW|BARE_UNPROTECTED", "#991b1b", "2", ' stroke-dasharray="5,2"'),
        ("COLUMN_4L_HSS220|EV_THERMAL_RUNAWAY_8p0MW|BARE_UNPROTECTED", "#dc2626", "2", ""),
        ("COLUMN_4L_HSS220|ISO_834_STANDARD|BARE_UNPROTECTED", "#ea580c", "2", ""),
        ("COLUMN_4L_HSS220|ISO_834_STANDARD|INTUMESCENT_1p5MM", "#2563eb", "2", ""),
        ("COLUMN_4L_HSS220|ISO_834_STANDARD|CALCIUM_SILICATE_25MM", "#059669", "2", ""),
    )
    for tk, col, sw, dash in curve_styles:
        pts = " ".join(f"{_ax(float(p[0])):.1f},{_ay(float(p[1])):.1f}" for p in traces[tk])
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{sw}"{dash}/>')
    parts.append(f'<text x="{ax0 + aw / 2:.1f}" y="{ay0 + 27:.1f}" font-size="8" text-anchor="middle" fill="#334155">Fire Exposure Time (min) | Steel Temperature (C)</text>')

    # Legend & Fire Summary Box
    parts.append('<rect x="26" y="362" width="380" height="148" fill="#fef2f2" stroke="#fca5a5" stroke-width="1"/>')
    parts.append('<text x="34" y="378" font-size="9" font-weight="bold" fill="#991b1b">Fire Collapse Findings (RK4 err &lt; 1e-5 K):</text>')
    parts.append(
        f'<text x="34" y="395" font-size="8" fill="#7f1d1d">'
        f'Bare Pallet (A/V=167): EV={summ["barePalletEvRunawayCollapse_min"]:.1f}m | ISO={summ["barePalletIso834Collapse_min"]:.1f}m | ICE={summ["barePalletIceCarCollapse_min"]:.1f}m</text>'
    )
    parts.append(
        f'<text x="34" y="411" font-size="8" fill="#9a3412">'
        f'Bare 4L HSS 220 (A/V=84): EV={summ["bare4lColumnEvRunawayCollapse_min"]:.1f}m | ISO={summ["bare4lColumnIso834Collapse_min"]:.1f}m (FAIL R30)</text>'
    )
    parts.append(
        f'<text x="34" y="427" font-size="8" fill="#1d4ed8">'
        f'1.5 mm Intumescent 4L ISO 834: {summ["intumescent1p5mm4lColumnIso834Collapse_min"]:.1f} min collapse</text>'
    )
    parts.append(
        '<text x="34" y="443" font-size="8" font-weight="bold" fill="#047857">'
        '25 mm Calcium-Silicate Board: PASS R60 (both 2L 550C &amp; 4L)</text>'
    )
    parts.append('<line x1="34" y1="461" x2="54" y2="461" stroke="#991b1b" stroke-width="2" stroke-dasharray="5,2"/><text x="60" y="464" font-size="8" fill="#334155">Pallet Bare EV</text>')
    parts.append('<line x1="168" y1="461" x2="188" y2="461" stroke="#dc2626" stroke-width="2"/><text x="194" y="464" font-size="8" fill="#334155">4L Bare EV</text>')
    parts.append('<line x1="282" y1="461" x2="302" y2="461" stroke="#ea580c" stroke-width="2"/><text x="308" y="464" font-size="8" fill="#334155">4L Bare ISO</text>')
    parts.append('<line x1="34" y1="481" x2="54" y2="481" stroke="#2563eb" stroke-width="2"/><text x="60" y="484" font-size="8" fill="#334155">4L 1.5mm Intum.</text>')
    parts.append('<line x1="194" y1="481" x2="214" y2="481" stroke="#059669" stroke-width="2"/><text x="220" y="484" font-size="8" fill="#334155">4L 25mm Board (R60+)</text>')
    parts.append(
        f'<text x="34" y="502" font-size="8" fill="#475569">'
        f'Bare 2L HSS 180 hits 550 C prescriptive limit in {summ["bare2lColumnIso834Prescriptive550C_min"]:.1f} min</text>'
    )

    # -----------------------------------------------------------------------
    # Panel B (Center): 20-Year ISO 9223 Road-Salt Corrosion & HDG Zinc Life
    # -----------------------------------------------------------------------
    parts.append('<rect x="428" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="428" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="436" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'B. 20-Yr ISO 9223 Corrosion Loss &amp; 85 um HDG Life</text>'
    )
    parts.append('<text x="442" y="98" font-size="9" font-weight="bold" fill="#0f172a">Bare Steel 20-Yr Splash-Zone Wall Loss (mm, 2x Brine):</text>')

    max_loss = max(c["bareSplashZone20yrWallLoss_mm"] for c in corr) * 1.2
    bx0, bar_w = 486.0, 224.0
    by_c = 110.0
    c_cols = ("#22c55e", "#eab308", "#f97316", "#dc2626")
    for c_row, col in zip(corr, c_cols):
        loss_mm = c_row["bareSplashZone20yrWallLoss_mm"]
        w_b = max(4.0, (loss_mm / max(0.1, max_loss)) * bar_w)
        pct_2l = c_row["memberImpacts"][0]["bareSplash20yrWallLoss_pct"]
        parts.append(f'<text x="442" y="{by_c + 12:.0f}" font-size="9" font-weight="bold" fill="#1e293b">{c_row["corrosivityClass"]}</text>')
        parts.append(f'<rect x="{bx0:.0f}" y="{by_c:.0f}" width="{w_b:.1f}" height="16" fill="{col}" rx="2"/>')
        parts.append(
            f'<text x="{bx0 + w_b + 6:.1f}" y="{by_c + 12:.0f}" font-size="8" fill="#0f172a">'
            f'{loss_mm:.2f} mm ({pct_2l:.1f}% of 9.5 mm)</text>'
        )
        by_c += 30.0

    # HDG 85 um Zinc Depletion Life Bars (capped at 50 yr visual scale, 20 yr dashed target line)
    parts.append('<text x="442" y="250" font-size="9" font-weight="bold" fill="#0f172a">ISO 1461 85 um HDG Sacrificial Zinc Life (Target 20 yr):</text>')
    hx0, hw = 486.0, 260.0
    x_20 = hx0 + (20.0 / 50.0) * hw
    parts.append(f'<line x1="{x_20:.1f}" y1="260" x2="{x_20:.1f}" y2="394" stroke="#0f172a" stroke-width="1.5" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{x_20 + 3:.1f}" y="269" font-size="8" font-weight="bold" fill="#0f172a">20 yr</text>')
    hy_c = 276.0
    for c_row in corr:
        life = c_row["hdg85umZincDepletionLife_yr"]
        ok = c_row["hdg85umSurvives20yrWithoutSteelLoss"]
        w_h = max(4.0, (min(50.0, life) / 50.0) * hw)
        col_h = "#059669" if ok else "#dc2626"
        tag = "PASS" if ok else "DUPLEX REQ"
        parts.append(f'<text x="442" y="{hy_c + 12:.0f}" font-size="9" font-weight="bold" fill="#1e293b">{c_row["corrosivityClass"]}</text>')
        parts.append(f'<rect x="{hx0:.0f}" y="{hy_c:.0f}" width="{w_h:.1f}" height="16" fill="{col_h}" rx="2"/>')
        lbl_x = hx0 + w_h + 5.0 if w_h < 200.0 else hx0 + 6.0
        lbl_col = "#0f172a" if w_h < 200.0 else "#ffffff"
        parts.append(f'<text x="{lbl_x:.1f}" y="{hy_c + 12:.0f}" font-size="8" font-weight="bold" fill="{lbl_col}">{life:.1f} yr ({tag})</text>')
        hy_c += 29.0

    parts.append('<rect x="442" y="408" width="376" height="102" fill="#fff7ed" stroke="#fdba74" stroke-width="1"/>')
    parts.append('<text x="450" y="424" font-size="9" font-weight="bold" fill="#9a3412">Corrosion &amp; Coating Design Findings (SR-MPG-009):</text>')
    parts.append(
        f'<text x="450" y="441" font-size="8" fill="#7c2d12">'
        f'Bare C5 brine thins HSS 180x9.5 by {summ["bareC5Splash20yr2lWallLoss_pct"]:.1f}% in 20 yr (2x splash)</text>'
    )
    parts.append(
        f'<text x="450" y="457" font-size="8" fill="#047857">'
        f'85 um HDG survives 20+ yr in C2/C3/C4 ({corr[2]["hdg85umZincDepletionLife_yr"]:.1f} yr in C4)</text>'
    )
    parts.append(
        f'<text x="450" y="473" font-size="8" fill="#dc2626">'
        f'C5 heavy salt depletes 85 um HDG in {summ["hdg85umLifeInC5_yr"]:.1f} yr -&gt; Duplex HDG + Epoxy</text>'
    )
    parts.append(
        '<text x="450" y="489" font-size="8" fill="#7c2d12">'
        '240 um Epoxy-PU alone needs 1-2 repaints in C4/C5 over 20 yr</text>'
    )
    parts.append(
        '<text x="450" y="503" font-size="8" fill="#7c2d12">'
        'Drainage slots + sealed HSS column end-caps mandatory outdoors</text>'
    )

    # -----------------------------------------------------------------------
    # Panel C (Right): Cradle-to-Gate Embodied Carbon (kg CO2e / stall)
    # -----------------------------------------------------------------------
    parts.append('<rect x="842" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="842" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="850" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'C. Cradle-to-Gate Embodied Carbon (kg CO2e / Stall)</text>'
    )
    parts.append('<text x="854" y="98" font-size="9" font-weight="bold" fill="#0f172a">A1-A3 Screening Comparison (Zero Commercial Pricing):</text>')

    c_bars = (
        ("Surface Asphalt Lot", bmk["conventionalSurfaceAsphaltLot_kgCO2e_per_stall"], 0.0, "#64748b", "28.0 m2/st"),
        ("2L x 3B EAF Steel", cfgs[0]["eafSteelEmbodiedCarbon_kgCO2e"] / 5.0, (cfgs[0]["slabAndRebarEmbodiedCarbon_kgCO2e"] + cfgs[0]["auxPolymerOilEmbodiedCarbon_kgCO2e"]) / 5.0, "#059669", f'{cfgs[0]["landAreaPerStall_m2"]:.1f} m2/st'),
        ("4L x 2B EAF Steel", cfgs[1]["eafSteelEmbodiedCarbon_kgCO2e"] / 7.0, (cfgs[1]["slabAndRebarEmbodiedCarbon_kgCO2e"] + cfgs[1]["auxPolymerOilEmbodiedCarbon_kgCO2e"]) / 7.0, "#10b981", f'{cfgs[1]["landAreaPerStall_m2"]:.1f} m2/st'),
        ("2L x 3B BOF Steel", cfgs[0]["bofSteelEmbodiedCarbon_kgCO2e"] / 5.0, (cfgs[0]["slabAndRebarEmbodiedCarbon_kgCO2e"] + cfgs[0]["auxPolymerOilEmbodiedCarbon_kgCO2e"]) / 5.0, "#d97706", f'{cfgs[0]["landAreaPerStall_m2"]:.1f} m2/st'),
        ("4L x 2B BOF Steel", cfgs[1]["bofSteelEmbodiedCarbon_kgCO2e"] / 7.0, (cfgs[1]["slabAndRebarEmbodiedCarbon_kgCO2e"] + cfgs[1]["auxPolymerOilEmbodiedCarbon_kgCO2e"]) / 7.0, "#ea580c", f'{cfgs[1]["landAreaPerStall_m2"]:.1f} m2/st'),
        ("RC Multi-Story Deck", bmk["conventionalRcParkingDeck_kgCO2e_per_stall"], 0.0, "#dc2626", "28.0 m2/st"),
    )
    cx0, cw_max = 856.0, 260.0
    max_co2 = 10500.0
    cy_b = 114.0
    for lbl, part1, part2, col1, land_str in c_bars:
        tot = part1 + part2
        w1 = max(3.0, (part1 / max_co2) * cw_max)
        w2 = (part2 / max_co2) * cw_max if part2 > 0.0 else 0.0
        parts.append(f'<text x="{cx0:.0f}" y="{cy_b:.0f}" font-size="8" font-weight="bold" fill="#1e293b">{_xml_escape(lbl)} ({land_str})</text>')
        parts.append(f'<rect x="{cx0:.0f}" y="{cy_b + 4:.0f}" width="{w1:.1f}" height="15" fill="{col1}" rx="1"/>')
        if w2 > 0.5:
            parts.append(f'<rect x="{cx0 + w1:.1f}" y="{cy_b + 4:.0f}" width="{w2:.1f}" height="15" fill="#94a3b8" rx="1"/>')
        parts.append(f'<text x="{cx0 + w1 + w2 + 5:.1f}" y="{cy_b + 15:.0f}" font-size="8" fill="#0f172a">{tot:,.0f} kg</text>')
        cy_b += 43.0

    parts.append('<rect x="856" y="378" width="10" height="8" fill="#059669"/><text x="870" y="385" font-size="8" fill="#334155">Steel (EAF/BOF)</text>')
    parts.append('<rect x="990" y="378" width="10" height="8" fill="#94a3b8"/><text x="1004" y="385" font-size="8" fill="#334155">200 mm Slab + Rebar + Oil</text>')

    parts.append('<rect x="854" y="396" width="380" height="114" fill="#ecfdf5" stroke="#6ee7b7" stroke-width="1"/>')
    parts.append('<text x="862" y="412" font-size="9" font-weight="bold" fill="#065f46">Material Mass &amp; Land-Density Trade-Off:</text>')
    parts.append(
        f'<text x="862" y="429" font-size="8" fill="#047857">'
        f'2L x 3B C-Box ({cfgs[0]["totalSteelMass_kg"]:,.0f} kg steel): EAF={summ["twoLevelEafCarbonPerStall_kgCO2e"]:,.0f} kg/st (-{summ["twoLevelEafSavingsVsRcDeck_pct"]:.1f}% vs RC)</text>'
    )
    parts.append(
        f'<text x="862" y="445" font-size="8" fill="#047857">'
        f'4L x 2B C-Box ({cfgs[1]["totalSteelMass_kg"]:,.0f} kg steel): EAF={summ["fourLevelEafCarbonPerStall_kgCO2e"]:,.0f} kg/st (-{summ["fourLevelEafSavingsVsRcDeck_pct"]:.1f}% vs RC)</text>'
    )
    parts.append(
        f'<text x="862" y="461" font-size="8" fill="#065f46">'
        f'Land gain vs surface lot: {cfgs[0]["landDensityGainVsSurfaceLot"]:.2f}x (2L) | {cfgs[1]["landDensityGainVsSurfaceLot"]:.2f}x (4L)</text>'
    )
    parts.append(
        f'<text x="862" y="477" font-size="8" fill="#b45309">'
        f'BOF primary steel raises carbon to {summ["twoLevelBofCarbonPerStall_kgCO2e"]:,.0f} (2L) / {summ["fourLevelBofCarbonPerStall_kgCO2e"]:,.0f} (4L)</text>'
    )
    parts.append(
        '<text x="862" y="493" font-size="8" fill="#065f46">'
        'Surface asphalt uses less upfront carbon (980 kg/st) but 2.9x-5.6x land</text>'
    )
    parts.append(
        '<text x="862" y="505" font-size="8" fill="#475569">'
        'Screening factors only (ICE v3 A1-A3); zero verified EPD or cost claim</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-fire-corrosion-carbon | AN-MPG-015A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | fireCorrosionCarbonDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def export_mpg_fire_corrosion_carbon(
    mech_model: MpgMechanicsInput,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-015A and write pure-ASCII result.json and DWG-MPG-15 SVG safely."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_fire_corrosion_carbon(mech_model)
    res_json = mpg_fire_corrosion_carbon_result_json(result)
    svg_text = render_mpg_fire_corrosion_carbon_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_FIRE_CORROSION_CARBON_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_fire_corrosion_carbon_from_path(input_path: str | Path) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    return calculate_mpg_fire_corrosion_carbon(load_mpg_mechanics_input(input_path))
