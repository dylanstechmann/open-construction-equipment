# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 2 bench die mechanics, test matrix and run-record analyzer.

Rig 2 is the single-cavity 150 mm bench coupon die that de-risks the M-PRESS
20 MPa dry-compaction process on a shop hydraulic press. Everything here is a
deterministic SI screening calculation or a statistics helper for data that a
future physical campaign would supply. All outputs remain AGENT_AUTHORED_UNREVIEWED
and physicalValidationPerformed is always false; bundled example records are
synthetic analyzer self-test data, never evidence.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

from .acms_v2_physics import ACMS_V2_SCHEMA_VERSION
from .config import ConfigError
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2

ACMS_V2_RIG2_SCHEMA = "open-construction-equipment/acms-v2-rig2/1"
STEEL_DENSITY_KG_M3 = 7850.0
STEEL_MODULUS_PA = 200.0e9

# Orthogonal array L9(3^4): every pair of columns contains each of the 9 level pairs once.
L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
    (0, 0, 0, 0),
    (0, 1, 1, 1),
    (0, 2, 2, 2),
    (1, 0, 1, 2),
    (1, 1, 2, 0),
    (1, 2, 0, 1),
    (2, 0, 2, 1),
    (2, 1, 0, 2),
    (2, 2, 1, 0),
)
FACTORS: tuple[tuple[str, str, tuple[float, float, float]], ...] = (
    ("moisture_delta_pct", "% points vs soil OMC", (-2.0, 0.0, 2.0)),
    ("stabilizer_pct", "% binder by dry mass", (0.0, 4.0, 8.0)),
    ("pressure_MPa", "MPa", (12.0, 16.0, 20.0)),
    ("dwell_s", "s", (0.0, 5.0, 15.0)),
)
SOILS: tuple[tuple[str, float, float], ...] = (
    ("sand_dominant", 9.0, 2650.0),
    ("silt_clay_loam", 13.0, 2700.0),
    ("gravelly_laterite", 14.0, 2900.0),
)
REPLICATES = 5
# EN 1990 Annex D 5% characteristic fractile factors, unknown coefficient of variation.
KN_UNKNOWN_V: tuple[tuple[int, float], ...] = (
    (3, 3.37), (4, 2.63), (5, 2.33), (6, 2.18), (8, 2.00), (10, 1.92), (20, 1.76), (30, 1.73),
)
GATE_NAMES = ("density", "strength", "dimensionScatter", "ejection", "energy")
RECORD_FIELDS = (
    "soil", "run_id", "replicate", "moisture_delta_pct", "stabilizer_pct", "pressure_MPa", "dwell_s",
    "mass_kg", "cavity_side_mm", "side_a_mm", "side_b_mm", "height_mm", "peak_force_kN", "stroke_mm",
    "eject_force_kN", "green_strength_MPa", "strength_28d_MPa",
)
SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"


def _finite(val: Any, label: str, *, positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ConfigError(f"{label} must be a finite real number")
    out = float(val)
    if positive and out <= 0.0:
        raise ConfigError(f"{label} must be strictly positive")
    if non_negative and out < 0.0:
        raise ConfigError(f"{label} must be non-negative")
    return out


def _r(val: float, digits: int = 6) -> float:
    return round(val, digits) + 0.0


def solve_rig2_die_mechanics(
    *,
    cavity_side_m: float = 0.150,
    compacted_height_m: float = 0.150,
    fill_ratio: float = 1.30,
    target_pressure_pa: float = 20.0e6,
    wall_thickness_m: float = 0.040,
    lateral_ratio: float = 0.60,
    residual_lateral_fraction: float = 0.30,
    wall_friction_dry: float = 0.25,
    wall_friction_lubricated: float = 0.12,
    final_density_kg_m3: float = 2200.0,
    die_cyclic_allowable_pa: float = 300.0e6,
) -> dict[str, Any]:
    """Size the 150 mm monobloc bench die: fill, force, wall stress, ejection and springback budget."""
    a = _finite(cavity_side_m, "cavity_side_m", positive=True)
    h = _finite(compacted_height_m, "compacted_height_m", positive=True)
    fill = _finite(fill_ratio, "fill_ratio", positive=True)
    pressure = _finite(target_pressure_pa, "target_pressure_pa", positive=True)
    t = _finite(wall_thickness_m, "wall_thickness_m", positive=True)
    k0 = _finite(lateral_ratio, "lateral_ratio", positive=True)
    f_res = _finite(residual_lateral_fraction, "residual_lateral_fraction", non_negative=True)
    mu_dry = _finite(wall_friction_dry, "wall_friction_dry", non_negative=True)
    mu_lub = _finite(wall_friction_lubricated, "wall_friction_lubricated", non_negative=True)
    rho = _finite(final_density_kg_m3, "final_density_kg_m3", positive=True)
    allow = _finite(die_cyclic_allowable_pa, "die_cyclic_allowable_pa", positive=True)
    if fill <= 1.0 or k0 > 1.0 or f_res > 1.0:
        raise ConfigError("fill_ratio must exceed 1 and lateral ratios must not exceed 1")

    area = a * a
    force = pressure * area
    volume = area * h
    mass = rho * volume
    fill_depth = h * fill
    stroke = fill_depth - h
    work_ideal = 0.5 * force * stroke
    ideal_kwh_per_t = work_ideal / 3.6e6 / (mass / 1000.0)

    def wall_case(lateral_fraction: float) -> dict[str, Any]:
        p_lat = lateral_fraction * pressure
        strip_stress = p_lat * a * a / (2.0 * t * t)
        strip_defl = p_lat * a**4 / (32.0 * STEEL_MODULUS_PA * t**3)
        ri = a / math.sqrt(math.pi)
        ro = ri + t
        hoop = p_lat * (ro * ro + ri * ri) / (ro * ro - ri * ri) * 2.0  # Kt = 2.0 corner factor
        governing = max(strip_stress, hoop)
        return {
            "lateralPressure_Pa": _r(p_lat, 1),
            "stripBendingStress_Pa": _r(strip_stress, 1),
            "stripMidspanDeflection_m": _r(strip_defl, 9),
            "lameHoopStressWithKt2_Pa": _r(hoop, 1),
            "governingStress_Pa": _r(governing, 1),
            "utilizationVsCyclicAllowable": _r(governing / allow, 4),
            "withinCyclicAllowable": governing <= allow,
        }

    contact = 4.0 * a * h

    def eject(mu: float) -> dict[str, Any]:
        f = mu * f_res * k0 * pressure * contact
        return {
            "wallFriction": mu,
            "ejectionForce_N": _r(f, 1),
            "fractionOfPressForce": _r(f / force, 4),
            "axialEjectionStress_Pa": _r(f / area, 1),
        }

    eps_a, eps_l, sigma_eps = 0.005, 0.0025, 0.0005
    allowed_fraction = 0.3 / 750.0
    return {
        "analysisId": "AN-V2R2-001A",
        "cavitySide_m": a,
        "compactedHeight_m": h,
        "fillRatio": fill,
        "fillDepth_m": _r(fill_depth, 6),
        "pressStroke_m": _r(stroke, 6),
        "dieBoreDepth_m": 0.300,
        "dieOuterSide_m": _r(a + 2.0 * t, 6),
        "wallThickness_m": t,
        "dieMass_kg": _r(((a + 2.0 * t) ** 2 - area) * 0.300 * STEEL_DENSITY_KG_M3, 3),
        "coupon": {
            "volume_m3": _r(volume, 9),
            "targetDensity_kg_m3": rho,
            "mass_kg": _r(mass, 4),
            "netFaceArea_m2": _r(area, 6),
        },
        "pressForce_N": _r(force, 1),
        "idealCompactionWork_J": _r(work_ideal, 1),
        "idealSpecificEnergy_kWh_per_t": _r(ideal_kwh_per_t, 4),
        "fullScaleParityIdealSpecificEnergy_kWh_per_t": 0.3790,
        "bolsterBearingPressure_Pa": _r(force / ((a + 2.0 * t) ** 2), 1),
        "wallDesignCaseK0": wall_case(k0),
        "wallHydrostaticUpperBound": wall_case(1.0),
        "ejectionDry": eject(mu_dry),
        "ejectionLubricated": eject(mu_lub),
        "springbackBudget": {
            "assumedAxialSpringback_fraction": eps_a,
            "assumedLateralSpringback_fraction": eps_l,
            "assumedSpringbackScatterSigma_fraction": sigma_eps,
            "compensatedCavitySide_m": _r(a / (1.0 + eps_l), 6),
            "compensatedPressedHeight_m": _r(h / (1.0 + eps_a), 6),
            "fullScaleToleranceFraction": _r(allowed_fraction, 6),
            "benchEquivalentTolerance_m": _r(allowed_fraction * a, 6),
            "assumedThreeSigmaScatter_m": _r(3.0 * sigma_eps * a, 6),
            "scatterToToleranceRatio": _r(3.0 * sigma_eps / allowed_fraction, 3),
            "meetsDimensionTolerance": 3.0 * sigma_eps <= allowed_fraction,
            "maxScatterSigmaForTolerance_fraction": _r(allowed_fraction / 3.0, 6),
            "status": "OPEN_REQUIRES_RIG2_MEASUREMENT",
        },
        "punchToBoreRadialClearance_m": 0.00004,
        "gravity_mps2": STANDARD_GRAVITY_MPS2,
    }


def evaluate_rig2_press_classes(
    *, target_pressure_pa: float = 20.0e6, cavity_side_m: float = 0.150
) -> list[dict[str, Any]]:
    pressure = _finite(target_pressure_pa, "target_pressure_pa", positive=True)
    area = _finite(cavity_side_m, "cavity_side_m", positive=True) ** 2
    rows = []
    for label, tonnes in (("50 t shop press", 50.0), ("100 t shop press", 100.0)):
        rated = tonnes * 1000.0 * STANDARD_GRAVITY_MPS2
        rows.append(
            {
                "pressClass": label,
                "ratedForce_N": _r(rated, 1),
                "utilizationAt20MPa": _r(pressure * area / rated, 4),
                "utilizationAt25MPa": _r(25.0e6 * area / rated, 4),
                "maxPressureAt90PctRating_MPa": _r(0.9 * rated / area / 1.0e6, 3),
                "supportsFullMatrixWithMargin": pressure * area / rated <= 0.6,
            }
        )
    return rows


def heckel_relative_density(pressure_mpa: float, k_per_mpa: float, a_const: float) -> float:
    return 1.0 - math.exp(-(k_per_mpa * pressure_mpa + a_const))


def fit_heckel(points: list[tuple[float, float]]) -> dict[str, float] | None:
    """Least-squares Heckel fit of -ln(1-D) = K*P + A from (pressure_MPa, relative_density) points."""
    if len(points) < 3 or len({round(p, 9) for p, _ in points}) < 3:
        return None
    xs, ys = [], []
    for pressure, density in points:
        p = _finite(pressure, "heckel pressure", positive=True)
        d = _finite(density, "heckel relative density", positive=True)
        if d >= 1.0:
            raise ConfigError("relative density must be below 1.0 for a Heckel fit")
        xs.append(p)
        ys.append(-math.log(1.0 - d))
    n = float(len(xs))
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx <= 0.0:
        return None
    k = sxy / sxx
    a_const = my - k * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (k * x + a_const)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0.0 else 1.0
    return {
        "K_per_MPa": _r(k, 6),
        "A": _r(a_const, 6),
        "r2": _r(r2, 6),
        "yieldPressure_MPa": _r(1.0 / k, 4) if k > 0.0 else 0.0,
    }


def build_rig2_test_matrix() -> dict[str, Any]:
    factors = [
        {"name": name, "unit": unit, "levels": list(levels)} for name, unit, levels in FACTORS
    ]
    soils = []
    for soil, omc, rho_true in SOILS:
        runs = []
        for idx, row in enumerate(L9_ARRAY, start=1):
            runs.append(
                {
                    "runId": f"R{idx}",
                    "moisture_delta_pct": FACTORS[0][2][row[0]],
                    "moisture_pct": _r(omc + FACTORS[0][2][row[0]], 3),
                    "stabilizer_pct": FACTORS[1][2][row[1]],
                    "pressure_MPa": FACTORS[2][2][row[2]],
                    "dwell_s": FACTORS[3][2][row[3]],
                }
            )
        soils.append({"soil": soil, "omc_pct": omc, "trueDensity_kg_m3": rho_true, "runs": runs})
    return {
        "arrayId": "L9(3^4)",
        "factors": factors,
        "soils": soils,
        "replicatesPerRun": REPLICATES,
        "runCount": len(SOILS) * len(L9_ARRAY),
        "couponCount": len(SOILS) * len(L9_ARRAY) * REPLICATES,
    }


def acceptance_gates() -> list[dict[str, Any]]:
    basis = "ASSUMED_UNREVIEWED"
    return [
        {"id": "G-R2-01", "name": "density", "threshold": 0.79, "unit": "relative density vs assumed true density (95% of the 0.83 target)", "comparison": "mean >=", "basis": basis},
        {"id": "G-R2-02", "name": "strength", "threshold": 15.0, "unit": "MPa", "comparison": "5% characteristic 28-day >=", "basis": basis},
        {"id": "G-R2-03", "name": "dimensionScatter", "threshold": 0.04, "unit": "% of side (3 sigma)", "comparison": "<=", "basis": basis},
        {"id": "G-R2-04", "name": "ejection", "threshold": 1.5, "unit": "green strength / ejection stress", "comparison": ">=", "basis": basis},
        {"id": "G-R2-05", "name": "energy", "threshold": 0.40, "unit": "kWh/t ideal work", "comparison": "<=", "basis": basis},
    ]


def _kn(n: int) -> float | None:
    chosen = None
    for count, factor in KN_UNKNOWN_V:
        if n >= count:
            chosen = factor
    return chosen


def parse_rig2_csv(text: str) -> list[dict[str, Any]]:
    """Strictly parse a Rig 2 run-record CSV into typed records."""
    if not isinstance(text, str) or not text.strip():
        raise ConfigError("Rig 2 run-record CSV is empty")
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    if reader.fieldnames is None or tuple(reader.fieldnames) != RECORD_FIELDS:
        raise ConfigError("Rig 2 CSV header must be exactly: " + ",".join(RECORD_FIELDS))
    records: list[dict[str, Any]] = []
    for line_no, row in enumerate(reader, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 2 CSV row {line_no} has the wrong number of columns")
        rec: dict[str, Any] = {"soil": row["soil"].strip(), "run_id": row["run_id"].strip()}
        for name in RECORD_FIELDS[2:]:
            try:
                value = float(row[name])
            except ValueError as exc:
                raise ConfigError(f"Rig 2 CSV row {line_no} field {name} is not numeric") from exc
            if not math.isfinite(value):
                raise ConfigError(f"Rig 2 CSV row {line_no} field {name} must be finite")
            rec[name] = value
        records.append(rec)
    return records


def rig2_records_to_csv(records: list[dict[str, Any]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(RECORD_FIELDS)
    for rec in records:
        writer.writerow([rec[name] if isinstance(rec[name], str) else repr(float(rec[name])) for name in RECORD_FIELDS])
    return out.getvalue()


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def analyze_rig2_records(records: list[dict[str, Any]], *, provenance: str) -> dict[str, Any]:
    """Aggregate per-run statistics, evaluate the five acceptance gates and report main effects."""
    if provenance not in (SYNTHETIC_PROVENANCE, USER_PROVENANCE):
        raise ConfigError("unsupported Rig 2 data provenance")
    if not records:
        raise ConfigError("Rig 2 analysis requires at least one run record")
    true_density = {soil: rho for soil, _, rho in SOILS}
    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if rec["soil"] not in true_density:
            raise ConfigError(f"unknown Rig 2 soil class {rec['soil']!r}")
        for name in RECORD_FIELDS[3:]:
            _finite(rec[name], name)
        for name in ("cavity_side_mm", "side_a_mm", "side_b_mm", "height_mm", "mass_kg", "peak_force_kN", "stroke_mm", "pressure_MPa", "eject_force_kN", "strength_28d_MPa"):
            _finite(rec[name], name, positive=True)
        key3 = (rec["soil"], rec["run_id"], int(rec["replicate"]))
        if key3 in seen:
            raise ConfigError(f"duplicate Rig 2 record {key3}")
        seen.add(key3)
        groups.setdefault((rec["soil"], rec["run_id"]), []).append(rec)

    gates = {g["name"]: g for g in acceptance_gates()}
    runs: list[dict[str, Any]] = []
    for (soil, run_id), rows in sorted(groups.items()):
        for name in ("moisture_delta_pct", "stabilizer_pct", "pressure_MPa", "dwell_s", "cavity_side_mm"):
            if len({r[name] for r in rows}) != 1:
                raise ConfigError(f"Rig 2 run {soil}/{run_id} has inconsistent {name}")
        n = len(rows)
        density = []
        strength = []
        springback = []
        sides = []
        energy = []
        margin = []
        for r in rows:
            vol_m3 = (r["side_a_mm"] / 1000.0) * (r["side_b_mm"] / 1000.0) * (r["height_mm"] / 1000.0)
            density.append(r["mass_kg"] / vol_m3)
            strength.append(r["strength_28d_MPa"])
            springback.append((r["side_a_mm"] / r["cavity_side_mm"] - 1.0) * 100.0)
            sides.extend([r["side_a_mm"], r["side_b_mm"]])
            energy.append(0.5 * r["peak_force_kN"] * 1000.0 * (r["stroke_mm"] / 1000.0) / 3.6e6 / (r["mass_kg"] / 1000.0))
            eject_stress = r["eject_force_kN"] * 1000.0 / ((r["cavity_side_mm"] / 1000.0) ** 2) / 1.0e6
            margin.append(r["green_strength_MPa"] / eject_stress if eject_stress > 0.0 else math.inf)
        kn = _kn(n)
        mean_s = _mean(strength)
        std_s = _std(strength)
        char = mean_s - kn * std_s if kn is not None else None
        side_mean = _mean(sides)
        scatter_pct = 3.0 * _std(sides) / side_mean * 100.0 if n >= 3 else None
        status: dict[str, str] = {}
        mean_density = _mean(density)
        mean_rel_density = mean_density / true_density[soil]
        status["density"] = "PASS" if mean_rel_density >= gates["density"]["threshold"] else "FAIL"
        status["strength"] = "INSUFFICIENT" if char is None else ("PASS" if char >= gates["strength"]["threshold"] else "FAIL")
        status["dimensionScatter"] = (
            "INSUFFICIENT" if scatter_pct is None else ("PASS" if scatter_pct <= gates["dimensionScatter"]["threshold"] else "FAIL")
        )
        min_margin = min(margin)
        status["ejection"] = "PASS" if min_margin >= gates["ejection"]["threshold"] else "FAIL"
        mean_energy = _mean(energy)
        status["energy"] = "PASS" if mean_energy <= gates["energy"]["threshold"] else "FAIL"
        first = rows[0]
        runs.append(
            {
                "soil": soil,
                "runId": run_id,
                "replicates": n,
                "moisture_delta_pct": first["moisture_delta_pct"],
                "stabilizer_pct": first["stabilizer_pct"],
                "pressure_MPa": first["pressure_MPa"],
                "dwell_s": first["dwell_s"],
                "meanDensity_kg_m3": _r(mean_density, 2),
                "meanRelativeDensity": _r(mean_rel_density, 5),
                "meanStrength_MPa": _r(mean_s, 4),
                "stdStrength_MPa": _r(std_s, 4),
                "characteristicStrength_MPa": None if char is None else _r(char, 4),
                "meanSpringback_pct": _r(_mean(springback), 5),
                "dimensionScatter3Sigma_pct": None if scatter_pct is None else _r(scatter_pct, 5),
                "minEjectionMargin": _r(min_margin, 4),
                "meanIdealEnergy_kWh_per_t": _r(mean_energy, 5),
                "gateStatus": {name: status[name] for name in GATE_NAMES},
                "allGatesPass": all(status[name] == "PASS" for name in GATE_NAMES),
            }
        )

    main_effects: list[dict[str, Any]] = []
    heckel: list[dict[str, Any]] = []
    for soil, _, rho_true in SOILS:
        soil_runs = [r for r in runs if r["soil"] == soil]
        if not soil_runs:
            continue
        for fname, _, _ in FACTORS:
            levels: dict[float, list[float]] = {}
            for r in soil_runs:
                levels.setdefault(float(r[fname]), []).append(r["meanStrength_MPa"])
            main_effects.append(
                {
                    "soil": soil,
                    "factor": fname,
                    "levels": [
                        {"level": lvl, "meanStrength_MPa": _r(_mean(vals), 4)} for lvl, vals in sorted(levels.items())
                    ],
                }
            )
        fit = fit_heckel([(r["pressure_MPa"], r["meanDensity_kg_m3"] / rho_true) for r in soil_runs])
        if fit is not None:
            heckel.append({"soil": soil, **fit})
    passing = [f"{r['soil']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "mainEffects": main_effects,
        "heckelFits": heckel,
        "passingRuns": passing,
        "passingRunCount": len(passing),
    }


def synthetic_rig2_records() -> list[dict[str, Any]]:
    """Deterministic analyzer self-test records generated from an assumed Heckel/strength model."""
    matrix = build_rig2_test_matrix()
    k_by_soil = {"sand_dominant": 0.038, "silt_clay_loam": 0.034, "gravelly_laterite": 0.040}
    s_by_soil = {"sand_dominant": 1.0, "silt_clay_loam": 0.8, "gravelly_laterite": 1.1}
    a0 = -math.log(1.0 - 1692.0 / 2650.0)
    cavity = 150.0 / 1.0025
    state = 20261215

    def noise() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) % 2147483648
        return state / 1073741824.0 - 1.0

    records: list[dict[str, Any]] = []
    for soil_row in matrix["soils"]:
        soil = soil_row["soil"]
        rho_true = soil_row["trueDensity_kg_m3"]
        for run in soil_row["runs"]:
            delta = run["moisture_delta_pct"]
            stab, press, dwell = run["stabilizer_pct"], run["pressure_MPa"], run["dwell_s"]
            k_eff = k_by_soil[soil] * (1.0 + 0.01 * math.sqrt(dwell))
            rel = heckel_relative_density(press, k_eff, a0 - 0.004 * delta * delta)
            for rep in range(1, REPLICATES + 1):
                dens = rho_true * rel * (1.0 + 0.002 * noise())
                amp = 0.02 + 0.012 * abs(delta)
                a_mm = cavity * 1.0025 + amp * noise()
                b_mm = cavity * 1.0025 + amp * noise()
                h_mm = 150.0 + 0.05 * noise()
                mass = dens * (a_mm / 1000.0) * (b_mm / 1000.0) * (h_mm / 1000.0)
                s28 = (
                    7.0 * s_by_soil[soil] * (1.0 + 0.35 * stab) * (rel / 0.83) ** 14
                    * (1.0 - 0.015 * delta * delta) * (1.0 + 0.04 * noise())
                )
                force_kn = press * (cavity / 1000.0) ** 2 * 1000.0
                eject_kn = 0.12 * 0.30 * 0.60 * press * 1.0e6 * 4.0 * (cavity / 1000.0) * (h_mm / 1000.0) / 1000.0
                records.append(
                    {
                        "soil": soil,
                        "run_id": run["runId"],
                        "replicate": float(rep),
                        "moisture_delta_pct": delta,
                        "stabilizer_pct": stab,
                        "pressure_MPa": press,
                        "dwell_s": dwell,
                        "mass_kg": round(mass, 4),
                        "cavity_side_mm": round(cavity, 4),
                        "side_a_mm": round(a_mm, 4),
                        "side_b_mm": round(b_mm, 4),
                        "height_mm": round(h_mm, 4),
                        "peak_force_kN": round(force_kn, 3),
                        "stroke_mm": round(45.0 * (1.0 + 0.02 * noise()), 3),
                        "eject_force_kN": round(eject_kn * (1.0 + 0.05 * noise()), 3),
                        "green_strength_MPa": round(0.9 + 0.1 * s28, 4),
                        "strength_28d_MPa": round(s28, 4),
                    }
                )
    return records


def run_acms_v2_rig2_suite(records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Assemble the deterministic Rig 2 design suite, optionally analyzing user-supplied run records."""
    die = solve_rig2_die_mechanics()
    k, a_const = 0.038, -math.log(1.0 - 1692.0 / 2650.0)
    curve = []
    for p in (0.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0):
        rel = heckel_relative_density(p, k, a_const)
        curve.append({"pressure_MPa": p, "relativeDensity": _r(rel, 5), "density_kg_m3": _r(2650.0 * rel, 2)})
    if records is None:
        analysis = analyze_rig2_records(synthetic_rig2_records(), provenance=SYNTHETIC_PROVENANCE)
    else:
        analysis = analyze_rig2_records(records, provenance=USER_PROVENANCE)
    return {
        "schema": ACMS_V2_RIG2_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "unitSystem": "SI",
        "dieMechanics": die,
        "pressClasses": evaluate_rig2_press_classes(),
        "compactionModel": {
            "model": "heckel_assumed_unreviewed",
            "trueDensity_kg_m3": 2650.0,
            "K_per_MPa": k,
            "A": _r(a_const, 6),
            "curve": curve,
        },
        "testMatrix": build_rig2_test_matrix(),
        "acceptanceGates": acceptance_gates(),
        "recordAnalysis": analysis,
        "physicalProofRequired": [
            "Press 135 coupons (3 soils x L9 x 5 replicates) on a calibrated 100 t press with die-wall instrumentation",
            "Measure springback scatter per soil and per moisture level against the 0.04 percent three-sigma dimension gate",
            "Cure 28 days and test 5%-fractile compressive strength, wet strength, and freeze-thaw retention to a recognized standard",
        ],
        "exclusions": [
            "Hollow-core 35 percent void geometry and core-pin friction (bench coupon is solid)",
            "Die fatigue life, hardness procurement and heat treatment, and pressure-vessel or press-frame certification",
            "Multi-cavity fill uniformity, blender dosing accuracy and full-scale 6.825 MN frame effects",
        ],
        "limitations": [
            "All material constants, springback fractions and friction coefficients are assumed and unreviewed",
            "Bundled analyzer records are synthetic and are never evidence of any physical result",
            "Characteristic strength uses EN 1990 Annex D unknown-variance factors; confidence is only as good as the sample",
        ],
    }


def acms_v2_rig2_json(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG2_SCHEMA",
    "L9_ARRAY",
    "RECORD_FIELDS",
    "SYNTHETIC_PROVENANCE",
    "acms_v2_rig2_json",
    "acceptance_gates",
    "analyze_rig2_records",
    "build_rig2_test_matrix",
    "evaluate_rig2_press_classes",
    "fit_heckel",
    "heckel_relative_density",
    "parse_rig2_csv",
    "rig2_records_to_csv",
    "run_acms_v2_rig2_suite",
    "solve_rig2_die_mechanics",
    "synthetic_rig2_records",
]
