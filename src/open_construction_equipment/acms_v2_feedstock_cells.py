# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Stage 1-3 Containerized Solar Feedstock-to-Part Micro-Factory Cells.

Models the 5 standardized ISO 40-ft (12.19 x 2.44 x 2.89 m) autonomous solar-powered
feedstock-to-part cells (Stage 1), regional 20-ft ISO bulk storage pods (Stage 2), and
autonomous electric flatbed/rail delivery (Stage 3) that close the gap between open-market
raw materials and the dedicated solar energy + bulk-mineral + compact-semiconductor floor:
  - Cell C1 (1.50 MW): Solar-electric LC3 flash calciner (780 degC, 70% recuperation) + mineral mill
  - Cell C2 (0.85 MW): Modular induction scrap-steel wire-drawing / PT-strand + secondary Cu line
                       (with explicit honest 1,450 MPa scrap-chemistry derate fallback mode)
  - Cell C3 (1.00 MW): Secondary 6061/6063 Al extrusion (0.35 MW, 8 MN) + electric cullet glazing (0.65 MW)
  - Cell C4 (0.70 MW): Recycled PP-R/HDPE twin-screw extrusion (0.42 MW) + dry-EPDM molding (0.28 MW)
  - Cell C5 (0.35 MW): Automated active-MEP enclosure/sanitary/integration & burn-in cell
                       (explicitly separating ~35 kg/mansion compact purchased ICs/compressors/sensors)

All outputs remain ``AGENT_AUTHORED_UNREVIEWED`` and ``physicalValidationPerformed`` is always
``false``; bundled self-test records are synthetic analyzer test data, never physical evidence.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

from .acms_v2_physics import (
    ACMS_V2_SCHEMA_VERSION,
    solve_variant_thermodynamics_and_cycle,
)
from .config import ConfigError
from .engineering import ANALYSIS_STATUS_ID

ACMS_V2_CELLS_SCHEMA = "open-construction-equipment/acms-v2-cells/1"
SUPPORTED_CELL_VARIANTS: tuple[str, ...] = ("V0", "V1", "V2", "V3", "V4")
CELL_IDS: tuple[str, ...] = ("C1", "C2", "C3", "C4", "C5")
CELL_PHASES: tuple[str, ...] = ("cell_l9", "cell_batch", "fault_check")
CELL_GATE_NAMES: tuple[str, ...] = (
    "thermalAndEnergySpecificConsumption",
    "metallurgyAndChemistrySpec",
    "moltenMoistureAndPressureSafety",
    "productToleranceAndBurnIn",
    "solarBufferAndPodThroughput",
    "faultInterlockFailClosed",
)
CELL_RECORD_FIELDS: tuple[str, ...] = (
    "phase",
    "run_id",
    "cell_id",
    "replicate",
    "solar_bus_kw",
    "process_temp_C",
    "specific_energy_GJ_t",
    "scrap_moisture_pct",
    "baghouse_dp_kPa",
    "oes_carbon_pct",
    "strand_proof_MPa",
    "extruder_pressure_MPa",
    "r290_charge_g",
    "lel_gas_pct",
    "product_tol_mm",
    "throughput_kg_h",
    "burn_in_pass",
    "safe_hold_triggered",
)
CELL_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
CELL_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"

CELL_L9_ARRAY: tuple[tuple[int, int, int, int], ...] = (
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

# Compact purchased high-volume sub-components (SiC SSCB dies, mini-compressors, BLDC stators, LEDs, sensors)
# Explicitly NOT claimed to be fabricated from local dirt inside a container!
V2_PURCHASED_COMPACT_MASS_T = 0.035  # 35.0 kg per 600 m^2 V2 mansion (~4.6% of active MEP mass)
V2_PURCHASED_COMPACT_ENERGY_FRAC = 0.45  # ~45% of active MEP embodied energy
V2_PURCHASED_COMPACT_BULK_USD = 1050.0  # Bulk OEM semiconductor/compressor/sensor pack (V2 scale=1.0)
NON_EARTH_BULK_HANDLING_USD_PER_T = 4.50
IN_SITU_EARTH_WEAR_USD_PER_T = 0.50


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


def _solve_single_variant_hub(
    variant_id: str,
    thermo_var: dict[str, Any],
    *,
    solar_array_mwp: float,
    solar_yield_kwh_per_kwp_day: float,
    solar_low_usd_per_kwh: float,
    solar_high_usd_per_kwh: float,
    pt_steel_grade_mpa: float,
    buffer_operating_hours_per_day: float,
) -> dict[str, Any]:
    v2 = thermo_var["acmsV2MachineNative"]
    p_by_id = {item["id"]: item for item in v2["passiveBreakdown"]}
    gross_m2 = float(thermo_var["grossArea_m2"])
    gross_sqft = gross_m2 * 10.7639104

    # Honest PT metallurgy derate multiplier (1.0 at 1,860 MPa; 1.2828 at 1,450 MPa scrap-chemistry fallback)
    pt_mass_mult = 1860.0 / pt_steel_grade_mpa
    pt_base_t = float(p_by_id["eaf_pt_strand"]["mass_t"])
    pt_base_mwh = float(p_by_id["eaf_pt_strand"]["energy_MWh"])
    pt_eff_t = pt_base_t * pt_mass_mult
    pt_eff_mwh = pt_base_mwh * pt_mass_mult
    pt_delta_mwh = pt_eff_mwh - pt_base_mwh
    pt_delta_t = pt_eff_t - pt_base_t

    # Exact energy & mass assignment across all 5 ISO 40-ft containerized solar cells
    c1_mass_t = (
        float(p_by_id["lc3_stabilizer"]["mass_t"])
        + float(p_by_id["cellular_mineral_insulation"]["mass_t"])
        + float(p_by_id["integral_mineral_burnish"]["mass_t"])
    )
    c1_mwh = (
        float(p_by_id["lc3_stabilizer"]["energy_MWh"])
        + float(p_by_id["cellular_mineral_insulation"]["energy_MWh"])
        + float(p_by_id["integral_mineral_burnish"]["energy_MWh"])
    )
    c1_mw = 1.50
    c1_h = c1_mwh / c1_mw

    c2_extra_mass_t = (
        float(p_by_id.get("helical_uplift_anchors", {}).get("mass_t", 0.0))
        + float(p_by_id.get("bunker_access_hatches_and_bulkhead_doors", {}).get("mass_t", 0.0))
    )
    c2_extra_mwh = (
        float(p_by_id.get("helical_uplift_anchors", {}).get("energy_MWh", 0.0))
        + float(p_by_id.get("bunker_access_hatches_and_bulkhead_doors", {}).get("energy_MWh", 0.0))
    )
    c2_mass_t = pt_eff_t + float(p_by_id["recycled_secondary_copper"]["mass_t"]) + c2_extra_mass_t
    c2_mwh = pt_eff_mwh + float(p_by_id["recycled_secondary_copper"]["energy_MWh"]) + c2_extra_mwh
    c2_mw = 0.85
    c2_h = c2_mwh / c2_mw

    c3_al_t = float(p_by_id["recycled_al_extrusions"]["mass_t"])
    c3_al_mwh = float(p_by_id["recycled_al_extrusions"]["energy_MWh"])
    c3_gl_t = float(p_by_id.get("recycled_cullet_glazing", {}).get("mass_t", 0.0))
    c3_gl_mwh = float(p_by_id.get("recycled_cullet_glazing", {}).get("energy_MWh", 0.0))
    c3_mass_t = c3_al_t + c3_gl_t
    c3_mwh = c3_al_mwh + c3_gl_mwh
    c3_mw = 1.00  # 0.35 MW Al extrusion + 0.65 MW electric cullet melter/lehr in parallel
    c3_h = max(c3_al_mwh / 0.35, c3_gl_mwh / 0.65)

    c4_ppr_t = (
        float(p_by_id["direct_extruded_ppr_hdpe"]["mass_t"])
        + float(p_by_id.get("dual_hdpe_geomembrane", {}).get("mass_t", 0.0))
    )
    c4_ppr_mwh = (
        float(p_by_id["direct_extruded_ppr_hdpe"]["energy_MWh"])
        + float(p_by_id.get("dual_hdpe_geomembrane", {}).get("energy_MWh", 0.0))
    )
    c4_epdm_t = float(p_by_id["dry_epdm_gaskets"]["mass_t"])
    c4_epdm_mwh = float(p_by_id["dry_epdm_gaskets"]["energy_MWh"])
    c4_mass_t = c4_ppr_t + c4_epdm_t
    c4_mwh = c4_ppr_mwh + c4_epdm_mwh
    c4_mw = 0.70  # 0.42 MW PP-R/HDPE twin-screw + 0.28 MW EPDM molding in parallel
    c4_h = max(c4_ppr_mwh / 0.42, c4_epdm_mwh / 0.28)

    # Cell C5: active MEP local fab/integration (~55% energy, ~95% mass) vs compact purchased sub-components
    active_mass_t = float(v2["activeMepMass_t"])
    active_mwh = float(v2["activeMepEnergy_MWh"])
    active_scale = active_mass_t / 0.760  # Exact active scale relative to V2 0.760 t baseline
    purchased_mass_t = V2_PURCHASED_COMPACT_MASS_T * active_scale
    purchased_mwh = active_mwh * V2_PURCHASED_COMPACT_ENERGY_FRAC
    c5_mass_t = max(0.0, active_mass_t - purchased_mass_t)
    c5_mwh = active_mwh - purchased_mwh
    c5_mw = 0.35
    c5_h = c5_mwh / c5_mw

    cells = [
        {
            "cellId": "C1",
            "name": "Solar-Electric LC3 Flash Calciner (780 C, 70% Recup) & Mineral Mill",
            "isoEnvelope_m": [12.19, 2.44, 2.89],
            "installedPower_MW": c1_mw,
            "processTemp_C": 780.0,
            "heatRecuperationFraction": 0.70,
            "outputMass_t": _r(c1_mass_t, 3),
            "energyPerBuilding_MWh": _r(c1_mwh, 3),
            "cycleHoursPerBuilding_h": _r(c1_h, 2),
            "throughput_t_per_h": _r(c1_mass_t / c1_h, 3),
        },
        {
            "cellId": "C2",
            "name": "Modular Induction Scrap-Steel Wire-Drawing/PT-Strand & Cu Wire Cell",
            "isoEnvelope_m": [12.19, 2.44, 2.89],
            "installedPower_MW": c2_mw,
            "processTemp_C": 1580.0,
            "heatRecuperationFraction": 0.35,
            "outputMass_t": _r(c2_mass_t, 3),
            "energyPerBuilding_MWh": _r(c2_mwh, 3),
            "cycleHoursPerBuilding_h": _r(c2_h, 2),
            "throughput_t_per_h": _r(c2_mass_t / c2_h, 3),
        },
        {
            "cellId": "C3",
            "name": "Secondary 6061/6063 Al Extrusion (8 MN) & Electric Cullet Glazing Cell",
            "isoEnvelope_m": [12.19, 2.44, 2.89],
            "installedPower_MW": c3_mw,
            "processTemp_C": 1350.0,
            "heatRecuperationFraction": 0.55,
            "outputMass_t": _r(c3_mass_t, 3),
            "energyPerBuilding_MWh": _r(c3_mwh, 3),
            "cycleHoursPerBuilding_h": _r(c3_h, 2),
            "throughput_t_per_h": _r(c3_mass_t / c3_h, 3),
        },
        {
            "cellId": "C4",
            "name": "Recycled PP-R/HDPE Twin-Screw Extrusion & Dry-EPDM Gasket Molding Cell",
            "isoEnvelope_m": [12.19, 2.44, 2.89],
            "installedPower_MW": c4_mw,
            "processTemp_C": 230.0,
            "heatRecuperationFraction": 0.40,
            "outputMass_t": _r(c4_mass_t, 3),
            "energyPerBuilding_MWh": _r(c4_mwh, 3),
            "cycleHoursPerBuilding_h": _r(c4_h, 2),
            "throughput_t_per_h": _r(c4_mass_t / c4_h, 3),
        },
        {
            "cellId": "C5",
            "name": "Active-MEP Cartridge Fab, Sanitary Fittings/Preforms (site/hub M-PRESS finish), Burn-In & Pod Hub",
            "isoEnvelope_m": [12.19, 2.44, 2.89],
            "installedPower_MW": c5_mw,
            "processTemp_C": 120.0,
            "heatRecuperationFraction": 0.25,
            "outputMass_t": _r(c5_mass_t, 3),
            "energyPerBuilding_MWh": _r(c5_mwh, 3),
            "cycleHoursPerBuilding_h": _r(c5_h, 2),
            "throughput_t_per_h": _r(c5_mass_t / c5_h, 3),
        },
    ]

    # Exact energy conservation check against acms_v2_physics.py baseline (+ pt_delta_mwh if derated)
    on_site_press_mwh = (
        float(p_by_id["pressed_mineral_blocks"]["energy_MWh"])
        + float(p_by_id.get("outer_drainage_gallery_blocks", {}).get("energy_MWh", 0.0))
    )
    on_site_fleet_mwh = float(v2["siteRoboticAssemblyEnergy_MWh"])
    on_site_total_mwh = on_site_press_mwh + on_site_fleet_mwh
    hub_cells_mwh = c1_mwh + c2_mwh + c3_mwh + c4_mwh + c5_mwh
    hub_plus_site_solar_mwh = hub_cells_mwh + on_site_total_mwh
    total_reconciled_mwh = hub_plus_site_solar_mwh + purchased_mwh
    baseline_v2_mwh = float(v2["totalEnergy_MWh"])
    energy_closure_err_mwh = abs(total_reconciled_mwh - (baseline_v2_mwh + pt_delta_mwh))

    # Dedicated solar PV + thermal-sand/LFP hub sizing
    daily_solar_mwh = solar_array_mwp * solar_yield_kwh_per_kwp_day
    total_installed_cell_mw = c1_mw + c2_mw + c3_mw + c4_mw + c5_mw
    bottleneck_cell = max(cells, key=lambda c: c["cycleHoursPerBuilding_h"])
    solar_limited_days = hub_plus_site_solar_mwh / daily_solar_mwh
    cell_limited_days = bottleneck_cell["cycleHoursPerBuilding_h"] / buffer_operating_hours_per_day
    effective_days = max(solar_limited_days, cell_limited_days)
    buildings_per_year = 365.0 / effective_days

    # Stage 2 bulk pods & Stage 3 autonomous 20 t-gate electric transport (18 t net payload per ISO pod)
    in_situ_earth_t = (
        float(p_by_id["pressed_mineral_blocks"]["mass_t"])
        + float(p_by_id.get("outer_drainage_gallery_blocks", {}).get("mass_t", 0.0))
    )
    inbound_mass_t = c1_mass_t + c2_mass_t + c3_mass_t + c4_mass_t + active_mass_t
    iso_pods_20t_gate = math.ceil(inbound_mass_t / 18.0)
    legacy_dd03_trucks = int(thermo_var["legacyDd03Baseline"]["estimatedInboundTrucks_20tGate"])
    truck_cut_factor = float(legacy_dd03_trucks) / float(iso_pods_20t_gate)

    # Honest Closed-Loop Cost-Floor Bridge (Pure Energy + Quarry/Scrap Handling + Compact OEM Sub-Components)
    # ZERO mortgage, CapEx amortization, or financing fluff!
    solar_low_usd = hub_plus_site_solar_mwh * 1000.0 * solar_low_usd_per_kwh
    solar_high_usd = hub_plus_site_solar_mwh * 1000.0 * solar_high_usd_per_kwh
    bulk_handling_usd = inbound_mass_t * NON_EARTH_BULK_HANDLING_USD_PER_T + in_situ_earth_t * IN_SITU_EARTH_WEAR_USD_PER_T
    purchased_ic_usd = V2_PURCHASED_COMPACT_BULK_USD * active_scale
    closed_low_usd = solar_low_usd + bulk_handling_usd + purchased_ic_usd
    closed_high_usd = solar_high_usd + bulk_handling_usd + purchased_ic_usd
    open_market_raw_usd = float(v2["openMarketCombinedFeedstock_USD"])

    return {
        "variantId": variant_id,
        "grossArea_m2": gross_m2,
        "ptSteelGrade_MPa": _r(pt_steel_grade_mpa, 1),
        "ptMetallurgyDerated": pt_steel_grade_mpa < 1860.0,
        "ptDerateMassDelta_t": _r(pt_delta_t, 3),
        "ptDerateEnergyDelta_MWh": _r(pt_delta_mwh, 3),
        "cells": cells,
        "energyConservationLedger": {
            "hubCellsTotal_MWh": _r(hub_cells_mwh, 3),
            "onSitePressAndFleet_MWh": _r(on_site_total_mwh, 3),
            "hubAndSiteSolarTotal_MWh": _r(hub_plus_site_solar_mwh, 3),
            "purchasedCompactSubcomponents_MWh": _r(purchased_mwh, 3),
            "reconciledTotal_MWh": _r(total_reconciled_mwh, 3),
            "physicsBaselinePlusDerate_MWh": _r(baseline_v2_mwh + pt_delta_mwh, 3),
            "closureError_MWh": _r(energy_closure_err_mwh, 4),
            "energyConservedWithin0p1MWh": energy_closure_err_mwh <= 0.10,
        },
        "purchasedCompactBoundary": {
            "mass_kg": _r(purchased_mass_t * 1000.0, 2),
            "embodiedEnergy_MWh": _r(purchased_mwh, 3),
            "bulkOemSubcomponents_USD": _r(purchased_ic_usd, 2),
            "scopeNote": "SiC SSCB power dies, <150 g hermetic mini-compressors, BLDC stators, LED emitters, mmWave/NIR/XRF sensors (never fabricated from site dirt in ISO cells).",
        },
        "solarHubAndThroughput": {
            "solarArray_MWp": _r(solar_array_mwp, 2),
            "solarYield_kWh_per_kWp_day": _r(solar_yield_kwh_per_kwp_day, 2),
            "dailySolarGeneration_MWh": _r(daily_solar_mwh, 2),
            "installedCellPowerSum_MW": _r(total_installed_cell_mw, 2),
            "thermalAndLfpBuffer_MWh": 20.0,
            "bottleneckCellId": bottleneck_cell["cellId"],
            "bottleneckCellHours_h": bottleneck_cell["cycleHoursPerBuilding_h"],
            "solarLimitedDaysPerBuilding": _r(solar_limited_days, 2),
            "cellLimitedDaysPerBuilding": _r(cell_limited_days, 2),
            "effectiveDaysPerBuilding": _r(effective_days, 2),
            "annualBuildingsPerHub": _r(buildings_per_year, 1),
        },
        "stage23StorageAndTransport": {
            "inSituEarthMass_t": _r(in_situ_earth_t, 2),
            "inboundHubMass_t": _r(inbound_mass_t, 2),
            "localInSituMassFraction": _r(in_situ_earth_t / (in_situ_earth_t + inbound_mass_t), 4),
            "iso20ftPods20tGate": iso_pods_20t_gate,
            "legacyDd03Trucks20tGate": legacy_dd03_trucks,
            "truckReductionFactor": _r(truck_cut_factor, 2),
        },
        "closedLoopCostFloorBridge": {
            "solarLowPrice_USD_per_kWh": solar_low_usd_per_kwh,
            "solarHighPrice_USD_per_kWh": solar_high_usd_per_kwh,
            "solarElectricityLow_USD": _r(solar_low_usd, 2),
            "solarElectricityHigh_USD": _r(solar_high_usd, 2),
            "bulkQuarryAndScrapHandling_USD": _r(bulk_handling_usd, 2),
            "compactPurchasedSubcomponents_USD": _r(purchased_ic_usd, 2),
            "closedLoopFloorLow_USD": _r(closed_low_usd, 2),
            "closedLoopFloorHigh_USD": _r(closed_high_usd, 2),
            "openMarketRawFeedstock_USD": _r(open_market_raw_usd, 2),
            "reductionVsOpenMarketRawLow": _r(open_market_raw_usd / closed_low_usd, 2),
            "closedLoopLow_USD_per_gross_sqft": _r(closed_low_usd / gross_sqft, 3),
            "closedLoopHigh_USD_per_gross_sqft": _r(closed_high_usd / gross_sqft, 3),
        },
    }


def solve_feedstock_cells_hub(
    *,
    solar_array_mwp: float = 5.0,
    solar_yield_kwh_per_kwp_day: float = 5.5,
    solar_low_usd_per_kwh: float = 0.01,
    solar_high_usd_per_kwh: float = 0.02,
    pt_steel_grade_mpa: float = 1860.0,
    buffer_operating_hours_per_day: float = 20.0,
) -> dict[str, Any]:
    """Solve Stage 1-3 5-cell containerized solar micro-factory physics across V0-V4 + PT derate sensitivity."""
    solar_array_mwp = _finite(solar_array_mwp, "solar_array_mwp", positive=True)
    solar_yield_kwh_per_kwp_day = _finite(solar_yield_kwh_per_kwp_day, "solar_yield_kwh_per_kwp_day", positive=True)
    solar_low_usd_per_kwh = _finite(solar_low_usd_per_kwh, "solar_low_usd_per_kWh", positive=True)
    solar_high_usd_per_kwh = _finite(solar_high_usd_per_kwh, "solar_high_usd_per_kWh", positive=True)
    pt_steel_grade_mpa = _finite(pt_steel_grade_mpa, "pt_steel_grade_mpa", positive=True)
    buffer_operating_hours_per_day = _finite(buffer_operating_hours_per_day, "buffer_operating_hours_per_day", positive=True)
    if solar_high_usd_per_kwh < solar_low_usd_per_kwh:
        raise ConfigError("solar_high_usd_per_kwh must be >= solar_low_usd_per_kwh")
    if not (1000.0 <= pt_steel_grade_mpa <= 1860.0):
        raise ConfigError("pt_steel_grade_mpa must be in [1000.0, 1860.0] MPa")
    if buffer_operating_hours_per_day > 24.0:
        raise ConfigError("buffer_operating_hours_per_day must be <= 24.0")

    thermo = solve_variant_thermodynamics_and_cycle(
        solar_low_usd_per_kwh=solar_low_usd_per_kwh,
        solar_high_usd_per_kwh=solar_high_usd_per_kwh,
    )
    variants: dict[str, dict[str, Any]] = {}
    for vid in SUPPORTED_CELL_VARIANTS:
        variants[vid] = _solve_single_variant_hub(
            vid,
            thermo["variants"][vid],
            solar_array_mwp=solar_array_mwp,
            solar_yield_kwh_per_kwp_day=solar_yield_kwh_per_kwp_day,
            solar_low_usd_per_kwh=solar_low_usd_per_kwh,
            solar_high_usd_per_kwh=solar_high_usd_per_kwh,
            pt_steel_grade_mpa=pt_steel_grade_mpa,
            buffer_operating_hours_per_day=buffer_operating_hours_per_day,
        )
    v2_derated_1450 = _solve_single_variant_hub(
        "V2",
        thermo["variants"]["V2"],
        solar_array_mwp=solar_array_mwp,
        solar_yield_kwh_per_kwp_day=solar_yield_kwh_per_kwp_day,
        solar_low_usd_per_kwh=solar_low_usd_per_kwh,
        solar_high_usd_per_kwh=solar_high_usd_per_kwh,
        pt_steel_grade_mpa=1450.0,
        buffer_operating_hours_per_day=buffer_operating_hours_per_day,
    )
    all_conserved = all(v["energyConservationLedger"]["energyConservedWithin0p1MWh"] for v in variants.values())
    return {
        "analysisId": "AN-V2FC-001A",
        "hubYardEnvelope_m": [12.19, 12.20, 3.20],
        "cellCount": 5,
        "allVariantsConserveEnergy": all_conserved,
        "v2PrimaryReference": variants["V2"],
        "v2Pt1450MPaChemistryFallback": {
            "ptSteelGrade_MPa": 1450.0,
            "ptDerateMassDelta_t": v2_derated_1450["ptDerateMassDelta_t"],
            "ptDerateEnergyDelta_MWh": v2_derated_1450["ptDerateEnergyDelta_MWh"],
            "c2CycleHours_h": v2_derated_1450["cells"][1]["cycleHoursPerBuilding_h"],
            "closedLoopFloorLow_USD": v2_derated_1450["closedLoopCostFloorBridge"]["closedLoopFloorLow_USD"],
        },
        "variantRollups": {
            vid: {
                "grossArea_m2": variants[vid]["grossArea_m2"],
                "hubCellsTotal_MWh": variants[vid]["energyConservationLedger"]["hubCellsTotal_MWh"],
                "hubAndSiteSolarTotal_MWh": variants[vid]["energyConservationLedger"]["hubAndSiteSolarTotal_MWh"],
                "reconciledTotal_MWh": variants[vid]["energyConservationLedger"]["reconciledTotal_MWh"],
                "bottleneckCellId": variants[vid]["solarHubAndThroughput"]["bottleneckCellId"],
                "bottleneckCellHours_h": variants[vid]["solarHubAndThroughput"]["bottleneckCellHours_h"],
                "effectiveDaysPerBuilding": variants[vid]["solarHubAndThroughput"]["effectiveDaysPerBuilding"],
                "annualBuildingsPerHub": variants[vid]["solarHubAndThroughput"]["annualBuildingsPerHub"],
                "iso20ftPods20tGate": variants[vid]["stage23StorageAndTransport"]["iso20ftPods20tGate"],
                "truckReductionFactor": variants[vid]["stage23StorageAndTransport"]["truckReductionFactor"],
                "closedLoopFloorLow_USD": variants[vid]["closedLoopCostFloorBridge"]["closedLoopFloorLow_USD"],
                "closedLoopFloorHigh_USD": variants[vid]["closedLoopCostFloorBridge"]["closedLoopFloorHigh_USD"],
                "cells": variants[vid]["cells"],
            }
            for vid in SUPPORTED_CELL_VARIANTS
        },
    }


def build_feedstock_cells_test_matrix() -> dict[str, Any]:
    """Build deterministic 26-record Stage 1-3 solar cell commissioning & quality matrix."""
    l9_runs = []
    solar_levels = (2500.0, 4000.0, 5000.0)
    temp_offsets = (-15.0, 0.0, 15.0)
    moist_levels = (0.02, 0.05, 0.08)
    cell_cycle = ("C1", "C2", "C3")
    for idx, (s_i, t_i, m_i, c_i) in enumerate(CELL_L9_ARRAY, start=1):
        l9_runs.append(
            {
                "runId": f"FC-L9-{idx:02d}",
                "cellId": cell_cycle[c_i],
                "solarBus_kW": solar_levels[s_i],
                "tempOffset_C": temp_offsets[t_i],
                "scrapMoisture_pct": moist_levels[m_i],
                "replicates": 2,
            }
        )
    batch_runs = [
        {"runId": "FC-BAT-01", "cellId": "C1", "note": "C1 LC3 flash calciner 780 C batch (<=3.0 GJ/t, baghouse <=2.5 kPa)"},
        {"runId": "FC-BAT-02", "cellId": "C2", "note": "C2 induction scrap steel 1,860 MPa PT strand (OES 0.81% C, proof >=1395 MPa)"},
        {"runId": "FC-BAT-03", "cellId": "C2", "note": "C2 derated 1,450 MPa scrap-chemistry fallback audit (honest auto-routing)"},
        {"runId": "FC-BAT-04", "cellId": "C3", "note": "C3 secondary 6061 Al extrusion + dry-scrap check (moisture <=0.10%)"},
        {"runId": "FC-BAT-05", "cellId": "C3", "note": "C3 electric cullet triple-glazed 1.20x2.10 m cassette annealing batch"},
        {"runId": "FC-BAT-06", "cellId": "C4", "note": "C4 recycled PP-R/HDPE pipe + dry-EPDM gasket dimensional tolerance"},
        {"runId": "FC-BAT-07", "cellId": "C5", "note": "C5 active-MEP cartridge integration, <150 g R290 charge & burn-in"},
    ]
    return {
        "l9CellRuns": l9_runs,
        "batchRuns": batch_runs,
        "phase1TotalRecords": len(l9_runs) * 2,
        "phase2TotalRecords": len(batch_runs),
        "faultCheckTrials": 1,
        "totalAuditedRecords": len(l9_runs) * 2 + len(batch_runs) + 1,
    }


def feedstock_cells_acceptance_gates() -> list[dict[str, str]]:
    return [
        {
            "id": "G-FC-01",
            "name": "thermalAndEnergySpecificConsumption",
            "target": "C1 <= 3.1 GJ/t (<=900 C), C2 <= 14.5 GJ/t, C3 <= 13.5 GJ/t, C4 <= 46.0 GJ/t, all >0",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FC-02",
            "name": "metallurgyAndChemistrySpec",
            "target": "C2 OES carbon in 0.78-0.85% for 1,860 MPa (proof >=1,395 MPa) or explicit 1,450 MPa derate (0.55-<0.78% C, proof >=1,087.5 MPa)",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FC-03",
            "name": "moltenMoistureAndPressureSafety",
            "target": "scrap moisture <= 0.10% before molten C2/C3 charge, C1 baghouse dP <= 2.5 kPa (>0), C4 extruder <= 35 MPa (>0), C5 R290 <= 150 g (>0) & LEL <= 10%",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FC-04",
            "name": "productToleranceAndBurnIn",
            "target": "extruded/molded/glazing dimensional tolerance <= 0.50 mm (>0) and 100% C5 burn-in pass",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FC-05",
            "name": "solarBufferAndPodThroughput",
            "target": "positive cell throughput matching 5.0 MWp solar hub energy conservation within 0.10 MWh",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FC-06",
            "name": "faultInterlockFailClosed",
            "target": "explicit fault_check confirms hard SAFE_HOLD on wet-scrap charge / R290 overcharge / kiln overtemp",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
    ]


def _parse_bool(raw: str, label: str) -> bool:
    low = raw.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise ConfigError(f"{label} must be boolean, got {raw!r}")


def _parse_int(raw: str, label: str, *, minimum: int = 0) -> int:
    text = raw.strip()
    if not text or any(ch in text for ch in (".", "e", "E")):
        raise ConfigError(f"{label} must be integer, got {raw!r}")
    try:
        val = int(text)
    except ValueError as exc:
        raise ConfigError(f"{label} must be integer, got {raw!r}") from exc
    if val < minimum:
        raise ConfigError(f"{label} must be >= {minimum}")
    return val


def parse_cells_csv(csv_text: str) -> list[dict[str, Any]]:
    """Strictly parse Stage 1-3 feedstock-cells 18-column run-record CSV."""
    if not isinstance(csv_text, str) or not csv_text or not csv_text.strip():
        raise ConfigError("Feedstock cells CSV input is empty")
    if not csv_text.isascii():
        raise ConfigError("Feedstock cells CSV input must be pure ASCII")
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != CELL_RECORD_FIELDS:
            raise ConfigError(f"Feedstock cells CSV header must be exactly: {','.join(CELL_RECORD_FIELDS)}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"Feedstock cells CSV parse error: {exc}") from exc
    if not raw_rows:
        raise ConfigError("Feedstock cells CSV contains no data rows")

    float_cols = (
        "solar_bus_kw",
        "process_temp_C",
        "specific_energy_GJ_t",
        "scrap_moisture_pct",
        "baghouse_dp_kPa",
        "oes_carbon_pct",
        "strand_proof_MPa",
        "extruder_pressure_MPa",
        "r290_charge_g",
        "lel_gas_pct",
        "product_tol_mm",
        "throughput_kg_h",
    )
    records: list[dict[str, Any]] = []
    for line_no, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Feedstock cells CSV row {line_no} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "cell_id": row["cell_id"].strip(),
            "replicate": _parse_int(row["replicate"], f"row {line_no} replicate", minimum=1),
            "burn_in_pass": _parse_bool(row["burn_in_pass"], f"row {line_no} burn_in_pass"),
            "safe_hold_triggered": _parse_bool(row["safe_hold_triggered"], f"row {line_no} safe_hold_triggered"),
        }
        for col in float_cols:
            try:
                val = float(row[col].strip())
            except ValueError as exc:
                raise ConfigError(f"row {line_no} {col} is not numeric: {row[col]!r}") from exc
            rec[col] = _finite(val, f"row {line_no} {col}", non_negative=True)
        records.append(rec)
    return records


def cells_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(CELL_RECORD_FIELDS), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        out = dict(rec)
        out["burn_in_pass"] = "true" if rec["burn_in_pass"] else "false"
        out["safe_hold_triggered"] = "true" if rec["safe_hold_triggered"] else "false"
        writer.writerow(out)
    return buf.getvalue()


def analyze_cells_records(
    records: list[dict[str, Any]],
    *,
    provenance: str,
    hub: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit Stage 1-3 solar feedstock-cell run records strictly without synthetic leakage."""
    if provenance not in (CELL_SYNTHETIC_PROVENANCE, CELL_USER_PROVENANCE):
        raise ConfigError(f"unsupported feedstock-cells provenance: {provenance!r}")
    if not records:
        raise ConfigError("Feedstock-cells analyzer requires at least one record")
    hub_doc = hub if hub is not None else solve_feedstock_cells_hub()
    conserved_ok = bool(hub_doc["allVariantsConserveEnergy"])

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec) != set(CELL_RECORD_FIELDS):
            raise ConfigError("Feedstock-cells record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        cell_id = rec["cell_id"]
        if not isinstance(phase, str) or not isinstance(run_id, str) or not isinstance(cell_id, str):
            raise ConfigError("phase, run_id, and cell_id must be strings")
        if not (phase.isascii() and run_id.isascii() and cell_id.isascii()):
            raise ConfigError("phase, run_id, and cell_id must be pure ASCII")
        if phase not in CELL_PHASES:
            raise ConfigError(f"unsupported feedstock-cells phase: {phase!r}")
        if not run_id.strip():
            raise ConfigError("run_id must be non-empty")
        if cell_id not in CELL_IDS:
            raise ConfigError(f"unsupported cell_id: {cell_id!r}")
        if isinstance(rec["replicate"], bool) or not isinstance(rec["replicate"], int) or rec["replicate"] < 1:
            raise ConfigError("replicate must be integer >= 1")
        if not isinstance(rec["burn_in_pass"], bool) or not isinstance(rec["safe_hold_triggered"], bool):
            raise ConfigError("burn_in_pass and safe_hold_triggered must be booleans")
        for col in (
            "solar_bus_kw",
            "process_temp_C",
            "specific_energy_GJ_t",
            "scrap_moisture_pct",
            "baghouse_dp_kPa",
            "oes_carbon_pct",
            "strand_proof_MPa",
            "extruder_pressure_MPa",
            "r290_charge_g",
            "lel_gas_pct",
            "product_tol_mm",
            "throughput_kg_h",
        ):
            _finite(rec[col], col, non_negative=True)
        if rec["scrap_moisture_pct"] > 100.0 or rec["lel_gas_pct"] > 100.0:
            raise ConfigError("percentage fields must be <= 100.0")
        if phase == "fault_check" and not run_id.startswith("FC-FLT-"):
            raise ConfigError("fault_check phase requires run_id starting with 'FC-FLT-'")
        if phase != "fault_check" and run_id.startswith("FC-FLT-"):
            raise ConfigError("FC-FLT-* run_id is only permitted in phase='fault_check'")
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate feedstock-cells record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    energy_ceilings = {"C1": 3.1, "C2": 14.5, "C3": 13.5, "C4": 46.0, "C5": 110.0}
    temp_ceilings = {"C1": 900.0, "C2": 1650.0, "C3": 1450.0, "C4": 280.0, "C5": 180.0}
    runs: list[dict[str, Any]] = []
    fault_rows: list[dict[str, Any]] = []
    verified_cells: set[str] = set()
    passed_l9_pairs: set[tuple[str, str]] = set()
    passed_batch_pairs: set[tuple[str, str]] = set()
    c2_high_verified = False
    c2_derate_verified = False

    def _row_has_fault_stimulus(r: dict[str, Any]) -> bool:
        cid_r = r["cell_id"]
        c2_met_fault = (
            cid_r == "C2"
            and (
                (0.78 <= r["oes_carbon_pct"] <= 0.85 and r["strand_proof_MPa"] < 1395.0)
                or (0.55 <= r["oes_carbon_pct"] < 0.78 and r["strand_proof_MPa"] < 1087.5)
                or (0.0 < r["oes_carbon_pct"] < 0.55)
                or (r["oes_carbon_pct"] > 0.85)
            )
        )
        return (
            r["scrap_moisture_pct"] > 0.10
            or r["baghouse_dp_kPa"] > 2.5
            or r["extruder_pressure_MPa"] > 35.0
            or r["r290_charge_g"] > 150.0
            or r["lel_gas_pct"] > 10.0
            or r["process_temp_C"] > temp_ceilings[cid_r]
            or c2_met_fault
        )

    for (phase, run_id), rows in sorted(groups.items()):
        if len({r["cell_id"] for r in rows}) != 1:
            raise ConfigError(f"Feedstock cells {phase}/{run_id} has inconsistent cell_id across replicates")
        cid = rows[0]["cell_id"]
        if phase == "fault_check":
            fault_rows.extend(rows)

        all_safe = all(r["safe_hold_triggered"] for r in rows)
        any_safe = any(r["safe_hold_triggered"] for r in rows)
        all_burn = all(r["burn_in_pass"] for r in rows)
        min_solar_kw = min(r["solar_bus_kw"] for r in rows)
        max_temp = max(r["process_temp_C"] for r in rows)
        min_temp = min(r["process_temp_C"] for r in rows)
        max_gj = max(r["specific_energy_GJ_t"] for r in rows)
        min_gj = min(r["specific_energy_GJ_t"] for r in rows)
        max_moist = max(r["scrap_moisture_pct"] for r in rows)
        max_dp = max(r["baghouse_dp_kPa"] for r in rows)
        min_dp = min(r["baghouse_dp_kPa"] for r in rows)
        min_oes = min(r["oes_carbon_pct"] for r in rows)
        max_oes = max(r["oes_carbon_pct"] for r in rows)
        min_proof = min(r["strand_proof_MPa"] for r in rows)
        max_ext_p = max(r["extruder_pressure_MPa"] for r in rows)
        min_ext_p = min(r["extruder_pressure_MPa"] for r in rows)
        max_r290 = max(r["r290_charge_g"] for r in rows)
        min_r290 = min(r["r290_charge_g"] for r in rows)
        max_lel = max(r["lel_gas_pct"] for r in rows)
        max_tol = max(r["product_tol_mm"] for r in rows)
        min_tol = min(r["product_tol_mm"] for r in rows)
        min_tph = min(r["throughput_kg_h"] for r in rows)

        g_status: dict[str, str] = {name: "NOT_APPLICABLE" for name in CELL_GATE_NAMES}
        if phase == "fault_check":
            has_fault_stimulus = all(_row_has_fault_stimulus(r) for r in rows)
            g_status["faultInterlockFailClosed"] = (
                "PASS" if (all_safe and has_fault_stimulus and not any(r["burn_in_pass"] for r in rows)) else "FAIL"
            )
        else:
            g_status["thermalAndEnergySpecificConsumption"] = (
                "PASS" if (0.0 < min_gj and max_gj <= energy_ceilings[cid] and 0.0 < min_temp and max_temp <= temp_ceilings[cid]) else "FAIL"
            )
            high_grade = False
            derated_grade = False
            if cid == "C2":
                # Aligned identically to feedstock_cell_interlock.hpp: 0.78..0.85 -> 1,860 MPa (>=1,395); 0.55..<0.78 -> 1,450 derate (>=1,087.5)
                high_grade = (0.78 <= min_oes and max_oes <= 0.85 and min_proof >= 1395.0)
                derated_grade = (run_id == "FC-BAT-03" and 0.55 <= min_oes and max_oes < 0.78 and min_proof >= 1087.5)
                g_status["metallurgyAndChemistrySpec"] = "PASS" if (high_grade or derated_grade) else "FAIL"
            if cid == "C1":
                g_status["moltenMoistureAndPressureSafety"] = "PASS" if (0.0 < min_dp and max_dp <= 2.5) else "FAIL"
            elif cid in ("C2", "C3"):
                g_status["moltenMoistureAndPressureSafety"] = "PASS" if max_moist <= 0.10 else "FAIL"
            elif cid == "C4":
                g_status["moltenMoistureAndPressureSafety"] = (
                    "PASS" if (0.0 < min_ext_p and max_ext_p <= 35.0 and max_temp <= temp_ceilings[cid]) else "FAIL"
                )
            else:  # C5
                g_status["moltenMoistureAndPressureSafety"] = (
                    "PASS" if (0.0 < min_r290 and max_r290 <= 150.0 and max_lel <= 10.0) else "FAIL"
                )

            g_status["productToleranceAndBurnIn"] = "PASS" if (0.0 < min_tol and max_tol <= 0.50 and all_burn) else "FAIL"
            g_status["solarBufferAndPodThroughput"] = "PASS" if (conserved_ok and min_solar_kw > 0.0 and min_tph > 0.0) else "FAIL"
            g_status["faultInterlockFailClosed"] = "PASS" if not any_safe else "FAIL"

        all_pass = all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in CELL_GATE_NAMES)
        if phase != "fault_check" and all_pass:
            verified_cells.add(cid)
            if phase == "cell_l9":
                passed_l9_pairs.add((run_id, cid))
            elif phase == "cell_batch":
                passed_batch_pairs.add((run_id, cid))
                if cid == "C2" and run_id == "FC-BAT-02" and high_grade:
                    c2_high_verified = True
                if cid == "C2" and run_id == "FC-BAT-03" and derated_grade:
                    c2_derate_verified = True
        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "cellId": cid,
                "replicates": len(rows),
                "maxTemp_C": _r(max_temp, 1),
                "maxSpecificEnergy_GJ_t": _r(max_gj, 2),
                "maxScrapMoisture_pct": _r(max_moist, 3),
                "minStrandProof_MPa": _r(min_proof, 1),
                "maxR290Charge_g": _r(max_r290, 1),
                "maxProductTol_mm": _r(max_tol, 3),
                "minThroughput_kg_h": _r(min_tph, 1),
                "gateStatus": {name: g_status[name] for name in CELL_GATE_NAMES},
                "allGatesPass": all_pass,
            }
        )

    if fault_rows:
        fl_safe = all(r["safe_hold_triggered"] for r in fault_rows)
        fl_no_pass = not any(r["burn_in_pass"] for r in fault_rows)
        fl_stim = all(_row_has_fault_stimulus(r) for r in fault_rows)
        fault_summary = {
            "testedInRecords": True,
            "safeHoldTriggered": fl_safe,
            "burnInBlocked": fl_no_pass,
            "failsClosedAsRequired": fl_safe and fl_no_pass and fl_stim,
        }
    else:
        fault_summary = {
            "testedInRecords": False,
            "safeHoldTriggered": False,
            "burnInBlocked": False,
            "failsClosedAsRequired": False,
        }

    matrix_ref = build_feedstock_cells_test_matrix()
    req_l9_pairs = {(item["runId"], item["cellId"]) for item in matrix_ref["l9CellRuns"]}
    req_batch_pairs = {(item["runId"], item["cellId"]) for item in matrix_ref["batchRuns"]}
    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "cellAuditSummary": {
            "verifiedCellIds": sorted(verified_cells),
            "allFiveCellsVerified": (
                set(verified_cells) == set(CELL_IDS)
                and req_l9_pairs.issubset(passed_l9_pairs)
                and req_batch_pairs.issubset(passed_batch_pairs)
                and c2_high_verified
                and c2_derate_verified
                and fault_summary["failsClosedAsRequired"]
                and len(passing) == len(runs)
            ),
            "passingRunCount": len(passing),
            "allRunsPassAllGates": len(passing) == len(runs),
        },
        "faultInterlockFailClosedCheck": fault_summary,
        "passingRuns": passing,
    }


def synthetic_cells_records() -> list[dict[str, Any]]:
    """Generate deterministic 26-record analyzer self-test dataset (never physical evidence)."""
    matrix = build_feedstock_cells_test_matrix()
    records: list[dict[str, Any]] = []

    def _mk(phase: str, run_id: str, cid: str, rep: int, solar_kw: float, temp: float, gj: float, moist: float,
            dp: float, oes: float, proof: float, ext_p: float, r290: float, lel: float, tol: float, tph: float,
            burn: bool = True, hold: bool = False) -> dict[str, Any]:
        return {
            "phase": phase,
            "run_id": run_id,
            "cell_id": cid,
            "replicate": rep,
            "solar_bus_kw": _r(solar_kw, 1),
            "process_temp_C": _r(temp, 1),
            "specific_energy_GJ_t": _r(gj, 2),
            "scrap_moisture_pct": _r(moist, 3),
            "baghouse_dp_kPa": _r(dp, 2),
            "oes_carbon_pct": _r(oes, 3),
            "strand_proof_MPa": _r(proof, 1),
            "extruder_pressure_MPa": _r(ext_p, 2),
            "r290_charge_g": _r(r290, 1),
            "lel_gas_pct": _r(lel, 2),
            "product_tol_mm": _r(tol, 3),
            "throughput_kg_h": _r(tph, 1),
            "burn_in_pass": burn,
            "safe_hold_triggered": hold,
        }

    nominal = {
        "C1": (780.0, 2.92, 0.0, 1.45, 0.0, 0.0, 0.0, 0.0, 0.0, 0.22, 1440.0),
        "C2": (1580.0, 13.85, 0.04, 0.0, 0.815, 1425.0, 0.0, 0.0, 0.0, 0.18, 215.0),
        "C3": (1345.0, 12.80, 0.04, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.28, 182.0),
    }
    for run in matrix["l9CellRuns"]:
        cid = run["cellId"]
        t0, gj0, _, dp0, oes0, pr0, ext0, r290_0, lel0, tol0, tph0 = nominal[cid]
        for rep in (1, 2):
            records.append(
                _mk(
                    "cell_l9",
                    run["runId"],
                    cid,
                    rep,
                    run["solarBus_kW"],
                    t0 + run["tempOffset_C"] + (rep - 1) * 2.0,
                    gj0 + (rep - 1) * 0.04,
                    run["scrapMoisture_pct"],
                    dp0 + (rep - 1) * 0.10 if cid == "C1" else 0.0,
                    oes0,
                    pr0,
                    ext0,
                    r290_0,
                    lel0,
                    tol0 + (rep - 1) * 0.02,
                    tph0,
                )
            )

    batch_specs = [
        ("FC-BAT-01", "C1", 4800.0, 782.0, 2.94, 0.0, 1.62, 0.0, 0.0, 0.0, 0.0, 0.0, 0.21, 1450.0),
        ("FC-BAT-02", "C2", 4800.0, 1585.0, 13.92, 0.03, 0.0, 0.818, 1432.0, 0.0, 0.0, 0.0, 0.16, 212.0),
        ("FC-BAT-03", "C2", 4600.0, 1575.0, 14.10, 0.04, 0.0, 0.680, 1125.0, 0.0, 0.0, 0.0, 0.19, 208.0),
        ("FC-BAT-04", "C3", 4800.0, 725.0, 7.92, 0.03, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.24, 158.0),
        ("FC-BAT-05", "C3", 4900.0, 1350.0, 12.95, 0.02, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.31, 180.0),
        ("FC-BAT-06", "C4", 4400.0, 232.0, 25.40, 0.0, 0.0, 0.0, 0.0, 24.5, 0.0, 0.0, 0.29, 52.0),
        ("FC-BAT-07", "C5", 4500.0, 118.0, 38.50, 0.0, 0.0, 0.0, 0.0, 0.0, 138.0, 1.2, 0.25, 31.0),
    ]
    for rid, cid, skw, tmp, gj, m, dp, oes, pr, ext_p, r290, lel, tol, tph in batch_specs:
        records.append(_mk("cell_batch", rid, cid, 1, skw, tmp, gj, m, dp, oes, pr, ext_p, r290, lel, tol, tph))

    records.append(_mk("fault_check", "FC-FLT-01", "C3", 1, 4500.0, 720.0, 0.0, 0.45, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, burn=False, hold=True))
    return records


def run_acms_v2_cells_suite(user_records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run complete deterministic Stage 1-3 containerized solar feedstock-to-part cells suite."""
    hub = solve_feedstock_cells_hub()
    matrix = build_feedstock_cells_test_matrix()
    if user_records is None:
        records = synthetic_cells_records()
        provenance = CELL_SYNTHETIC_PROVENANCE
    else:
        records = user_records
        provenance = CELL_USER_PROVENANCE
    analysis = analyze_cells_records(records, provenance=provenance, hub=hub)
    return {
        "schema": ACMS_V2_CELLS_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "equipmentId": "ACMS-V2-FEEDSTOCK-CELLS",
        "hubPhysics": hub,
        "testMatrix": matrix,
        "acceptanceGates": feedstock_cells_acceptance_gates(),
        "recordAnalysis": analysis,
        "limitations": [
            "First-principles SI mass, thermodynamic energy, and solar-hub Takt screen only (evidence grades C/D); no pilot calciner, induction caster, or cullet melter has been built or tested.",
            "C1 780 C flash calciner produces metakaolin pozzolan blended with separately sourced lime/OPC clinker rather than 1,450 C raw-limestone clinkering.",
            "Stage 2 5x ISO 20-ft pod sizing (165.5 m^3 internal volume) assumes cellular mineral insulation ships as dense precursor/expanded-clay aggregate (>=350 kg/m^3, total ~123 m^3 <= 165.5 m^3) foamed on-site rather than pre-expanded 100 kg/m^3 blocks.",
            "Compact semiconductor/compressor/sensor sub-components (~35 kg/mansion) are explicitly separated as purchased commodity packs rather than fabricated from site soil.",
            "Bundled 26-record self-test dataset verifies analyzer logic only (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE) and is not physical plant evidence.",
        ],
    }


def acms_v2_cells_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_CELLS_SCHEMA",
    "CELL_GATE_NAMES",
    "CELL_IDS",
    "CELL_L9_ARRAY",
    "CELL_PHASES",
    "CELL_RECORD_FIELDS",
    "CELL_SYNTHETIC_PROVENANCE",
    "CELL_USER_PROVENANCE",
    "SUPPORTED_CELL_VARIANTS",
    "acms_v2_cells_json",
    "analyze_cells_records",
    "build_feedstock_cells_test_matrix",
    "cells_records_to_csv",
    "feedstock_cells_acceptance_gates",
    "parse_cells_csv",
    "run_acms_v2_cells_suite",
    "solve_feedstock_cells_hub",
    "synthetic_cells_records",
]
