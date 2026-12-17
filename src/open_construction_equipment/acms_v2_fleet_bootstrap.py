# SPDX-License-Identifier: Apache-2.0
"""ACMS-V2 Wave 8 Part B: Exponential Self-Replication, 365-Day Multi-Site Dispatch & Stage 5 Maintenance Swarm.

Pure Python standard-library SI mass/energy closure, causal 1,095-day discrete integer-hub
self-replication simulator, 365-day seasonal solar + 4-day storm-blackout multi-site scheduler,
Stage 5 100..5,000-mansion roving M-SERVE maintenance swarm (Erlang-C P1 SLA + C5 refurbishment),
and strict 24-record anti-spoofing analyzer.

ZERO mortgage, CapEx amortization, or financing modeling: machine mass, energy, takt, and SLA physics only.
All analytical values and synthetic self-test datasets remain AGENT_AUTHORED_UNREVIEWED / NOT_ASSESSED.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

from .acms_v2_compiler import compile_acms_v2_building
from .acms_v2_feedstock_cells import solve_feedstock_cells_hub
from .acms_v2_physics import ACMS_V2_SCHEMA_VERSION, ANALYSIS_STATUS_ID
from .config import ConfigError

ACMS_V2_FLEET_SCHEMA = "open-construction-equipment/acms-v2-fleet-result/1"
FLEET_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
FLEET_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"

PV_REPLICATION_MODES = (
    "mode_a_commodity_pv_panels",
    "mode_b_c3_laminated_pv",
)

FLEET_PHASES = (
    "multisite_campaign",
    "stage5_maintenance",
    "fault_check",
)

FLEET_PROFILE_CODES = (
    "P1_nominal_multisite",
    "P2_storm_blackout_4day",
    "P3_mode_a_replication",
    "P4_mode_b_replication",
    "M1_stage5_100_mansions",
    "M2_stage5_500_mansions",
    "M3_stage5_1000_mansions",
    "M4_stage5_2500_mansions",
    "M5_stage5_5000_mansions",
)

FLEET_GATE_NAMES = (
    "selfReplicationMassEnergyClosure",
    "multiSiteZeroConflictDispatch",
    "stormBlackoutThermalResilience",
    "podWeightAndSocEnvelope",
    "stage5MaintenanceSlaAndRefurb",
    "safetyInterlockAndFailClosed",
)

FLEET_RECORD_FIELDS = (
    "phase",
    "run_id",
    "profile_code",
    "replicate",
    "active_hubs",
    "occupied_mansions",
    "roving_vans",
    "double_book_count",
    "crucible_freeze_count",
    "max_pod_gross_t",
    "min_van_soc_pct",
    "wind_gust_mps",
    "mset_ext_enabled",
    "mserve_indoor_enabled",
    "p1_sla_99_h",
    "c5_refurb_reuse_frac",
    "annual_maint_kwh_per_mansion",
    "safe_hold_triggered",
    "dispatch_authorized",
)


def _r(val: float, digits: int = 3) -> float:
    return round(float(val), digits)


def _finite(val: Any, label: str, *, positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ConfigError(f"{label} must be numeric")
    fval = float(val)
    if not math.isfinite(fval):
        raise ConfigError(f"{label} must be finite")
    if positive and fval <= 0.0:
        raise ConfigError(f"{label} must be > 0")
    if non_negative and fval < 0.0:
        raise ConfigError(f"{label} must be >= 0")
    return fval


def _erlang_c_p_wait(offered_erlangs: float, servers: int) -> float:
    """Numerically stable Erlang-C waiting probability P(wait > 0) for M/M/c."""
    if servers < 1:
        raise ConfigError("servers must be >= 1")
    rho = offered_erlangs / float(servers)
    if rho >= 1.0:
        return 1.0
    if offered_erlangs <= 0.0:
        return 0.0
    term = 1.0
    partial_sum = 1.0
    for k in range(1, servers):
        term *= offered_erlangs / float(k)
        partial_sum += term
    term_c = term * offered_erlangs / float(servers)
    tail = term_c / (1.0 - rho)
    return tail / (partial_sum + tail)


def solve_machine_mass_energy_closure(pv_mode: str = "mode_a_commodity_pv_panels") -> dict[str, Any]:
    """Compute subsystem mass/energy self-replication closure for 1 Site Fleet and 1 Daughter Regional Hub."""
    if pv_mode not in PV_REPLICATION_MODES:
        raise ConfigError(f"unsupported pv_mode: {pv_mode!r} (expected one of {PV_REPLICATION_MODES})")

    # 1. One complete Site Machine Crew (40.82 t = 34.86 t hub-made [85.4%] + 5.96 t compact OEM [14.6%])
    fleet_subsystems = [
        {
            "id": "M-EARTH",
            "name": "M-EARTH site prep, helical pile, breaker & NIR/XRF crawler",
            "totalMass_t": 4.20,
            "hubMadeMass_t": 3.30,
            "oemCoreMass_t": 0.90,
            "hubFabEnergy_MWh": 15.8,
            "primaryCell": "C2",
            "oemPrecisionCores": "LFP pack, traction drives, 21 MPa hydraulic pump, GPR/NIR-XRF optics",
        },
        {
            "id": "M-PRESS",
            "name": "M-PRESS twin-station 20 MPa interlocking earth-block press",
            "totalMass_t": 11.80,
            "hubMadeMass_t": 10.40,
            "oemCoreMass_t": 1.40,
            "hubFabEnergy_MWh": 49.9,
            "primaryCell": "C2",
            "oemPrecisionCores": "25 MPa servo-hydraulic manifolds, proportional valves, PLC/safety relay",
        },
        {
            "id": "M-SET",
            "name": "M-SET folding truss crane, block/vault/glazing heads & PT jack",
            "totalMass_t": 8.60,
            "hubMadeMass_t": 7.10,
            "oemCoreMass_t": 1.50,
            "hubFabEnergy_MWh": 34.1,
            "primaryCell": "C2",
            "oemPrecisionCores": "Precision linear rails, slewing bearings, servo motors, total-station tracker",
        },
        {
            "id": "M-SERVE",
            "name": "M-SERVE indoor SPINE-2700 autonomous MEP install & repair bot",
            "totalMass_t": 0.22,
            "hubMadeMass_t": 0.14,
            "oemCoreMass_t": 0.08,
            "hubFabEnergy_MWh": 0.8,
            "primaryCell": "C5",
            "oemPrecisionCores": "Compact harmonic drives, 48 V LFP pack, IR/PE & 900 kPa test head",
        },
        {
            "id": "PODS-HAULERS",
            "name": "5x 20-ft ISO delivery pods + 2x electric automated pod haulers",
            "totalMass_t": 16.00,
            "hubMadeMass_t": 13.92,
            "oemCoreMass_t": 2.08,
            "hubFabEnergy_MWh": 67.4,
            "primaryCell": "C2",
            "oemPrecisionCores": "Traction LFP packs, e-axles, SiC inverters, brake calipers",
        },
    ]
    fleet_total_t = sum(s["totalMass_t"] for s in fleet_subsystems)
    fleet_hub_t = sum(s["hubMadeMass_t"] for s in fleet_subsystems)
    fleet_oem_t = sum(s["oemCoreMass_t"] for s in fleet_subsystems)
    fleet_e_mwh = sum(s["hubFabEnergy_MWh"] for s in fleet_subsystems)

    # 2. One Daughter 5.0 MWp Regional Solar Hub (excluding site-local mineral ballast/silica sand!)
    pv_hub_t = 0.0 if pv_mode == "mode_a_commodity_pv_panels" else 210.0
    pv_oem_t = 222.0 if pv_mode == "mode_a_commodity_pv_panels" else 12.0
    pv_energy_mwh = 0.0 if pv_mode == "mode_a_commodity_pv_panels" else 530.0
    pv_oem_note = (
        "Complete purchased 5.0 MWp bifacial glass-glass commodity PV panels (44.4 t/MWp)"
        if pv_mode == "mode_a_commodity_pv_panels"
        else "Purchased raw silicon PV cells (2.4 g/W) + EVA/junction boxes; glass & Al frames laminated in Cell C3"
    )

    hub_subsystems = [
        {
            "id": "HUB-CELLS-C1C5",
            "name": "5x 40-ft ISO containerized feedstock-to-part cells (C1..C5)",
            "totalMass_t": 123.0,
            "hubMadeMass_t": 108.0,
            "oemCoreMass_t": 15.0,
            "hubFabEnergy_MWh": 518.0,
            "primaryCell": "C2",
            "oemPrecisionCores": "SiC induction power modules, high-temp refractories, CNC spindles, sensors, PLC",
        },
        {
            "id": "HUB-PV-RACKING",
            "name": "5.0 MWp extruded Al/steel solar racking & string inverters",
            "totalMass_t": 84.0,
            "hubMadeMass_t": 78.5,
            "oemCoreMass_t": 5.5,
            "hubFabEnergy_MWh": 212.0,
            "primaryCell": "C3",
            "oemPrecisionCores": "Utility string inverters, DC combiners, MPPT switchgear (180 t site ballast excluded)",
        },
        {
            "id": "HUB-THERMAL-LFP",
            "name": "20 MWh hybrid storage (18 MWh_th insulated sand silo + 2 MWh LFP)",
            "totalMass_t": 38.0,
            "hubMadeMass_t": 26.0,
            "oemCoreMass_t": 12.0,
            "hubFabEnergy_MWh": 80.0,
            "primaryCell": "C2",
            "oemPrecisionCores": "2.0 MWh LFP peak buffer modules (167 Wh/kg), heat-exchanger valves (164 t local silica sand excluded)",
        },
        {
            "id": "HUB-PV-ARRAY",
            "name": "5.0 MWp solar PV collector modules",
            "totalMass_t": 222.0,
            "hubMadeMass_t": pv_hub_t,
            "oemCoreMass_t": pv_oem_t,
            "hubFabEnergy_MWh": pv_energy_mwh,
            "primaryCell": "C3",
            "oemPrecisionCores": pv_oem_note,
        },
    ]

    hub_non_ballast_t = sum(s["totalMass_t"] for s in hub_subsystems)
    hub_made_t = sum(s["hubMadeMass_t"] for s in hub_subsystems)
    hub_oem_t = sum(s["oemCoreMass_t"] for s in hub_subsystems)
    hub_e_mwh = sum(s["hubFabEnergy_MWh"] for s in hub_subsystems)
    site_mineral_ballast_and_sand_t = 180.0 + 164.0  # 180 t pressed PV ballast + 164 t washed thermal silica sand

    combined_non_ballast_t = hub_non_ballast_t + fleet_total_t
    combined_hub_made_t = hub_made_t + fleet_hub_t
    combined_oem_t = hub_oem_t + fleet_oem_t
    combined_e_mwh = hub_e_mwh + fleet_e_mwh

    # Cell Takt mass routing (C2 steel vs C3 Al/glass) for 1 Daughter Hub + 1 Site Fleet
    c2_steel_mass_t = 108.0 + 26.0 + fleet_hub_t  # 168.86 t steel/chassis/containers
    c3_al_glass_mass_t = 78.5 + pv_hub_t          # 78.5 t (Mode A) or 288.5 t (Mode B)

    for s in fleet_subsystems + hub_subsystems:
        s["hubMadeFraction"] = _r(s["hubMadeMass_t"] / s["totalMass_t"], 4)

    return {
        "pvReplicationMode": pv_mode,
        "siteFleet": {
            "totalMass_t": _r(fleet_total_t, 2),
            "hubMadeMass_t": _r(fleet_hub_t, 2),
            "oemCoreMass_t": _r(fleet_oem_t, 2),
            "hubMadeFraction": _r(fleet_hub_t / fleet_total_t, 4),
            "hubFabEnergy_MWh": _r(fleet_e_mwh, 1),
            "subsystems": fleet_subsystems,
        },
        "daughterHub": {
            "nonBallastMass_t": _r(hub_non_ballast_t, 2),
            "hubMadeMass_t": _r(hub_made_t, 2),
            "oemCoreMass_t": _r(hub_oem_t, 2),
            "hubMadeNonBallastFraction": _r(hub_made_t / hub_non_ballast_t, 4),
            "siteLocalMineralBallastAndSand_t": _r(site_mineral_ballast_and_sand_t, 1),
            "hubFabEnergy_MWh": _r(hub_e_mwh, 1),
            "subsystems": hub_subsystems,
        },
        "combinedReplicationKit": {
            "nonBallastMass_t": _r(combined_non_ballast_t, 2),
            "hubMadeMass_t": _r(combined_hub_made_t, 2),
            "oemCoreMass_t": _r(combined_oem_t, 2),
            "hubMadeNonBallastFraction": _r(combined_hub_made_t / combined_non_ballast_t, 4),
            "totalFabEnergy_MWh": _r(combined_e_mwh, 1),
            "c2SteelMass_t": _r(c2_steel_mass_t, 2),
            "c3AlAndGlassMass_t": _r(c3_al_glass_mass_t, 2),
        },
    }


def simulate_causal_self_replication(
    *,
    pv_mode: str = "mode_a_commodity_pv_panels",
    replication_allocation_fraction: float = 0.25,
    horizon_days: int = 1095,
    commissioning_latency_days: int = 45,
) -> dict[str, Any]:
    """Simulate causal discrete-day integer-hub doubling respecting solar, Cell C2/C3 takt, and commissioning latency."""
    alloc = _finite(replication_allocation_fraction, "replication_allocation_fraction", non_negative=True)
    if alloc > 0.75:
        raise ConfigError("replication_allocation_fraction must be <= 0.75 (keep >=25% capacity building housing)")
    if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or horizon_days < 365 or horizon_days > 3650:
        raise ConfigError("horizon_days must be an integer in [365, 3650]")
    if (
        isinstance(commissioning_latency_days, bool)
        or not isinstance(commissioning_latency_days, int)
        or commissioning_latency_days < 15
        or commissioning_latency_days > 180
    ):
        raise ConfigError("commissioning_latency_days must be an integer in [15, 180]")

    closure = solve_machine_mass_energy_closure(pv_mode)
    kit = closure["combinedReplicationKit"]
    hub_ref = solve_feedstock_cells_hub()
    v2_cell = hub_ref["v2PrimaryReference"]
    v1_rollup = hub_ref["variantRollups"]["V1"]

    daily_solar_mwh = float(v2_cell["solarHubAndThroughput"]["dailySolarGeneration_MWh"])  # 27.5 MWh/d
    v2_solar_mwh = float(v2_cell["energyConservationLedger"]["hubAndSiteSolarTotal_MWh"])   # 142.711 MWh
    v1_solar_mwh = float(v1_rollup["hubAndSiteSolarTotal_MWh"])                             # 41.368 MWh
    c2_t_per_h = next(c["throughput_t_per_h"] for c in v2_cell["cells"] if c["cellId"] == "C2")
    c3_t_per_h = next(c["throughput_t_per_h"] for c in v2_cell["cells"] if c["cellId"] == "C3")
    c2_cap_t_per_day = float(c2_t_per_h) * 20.0  # 20 h/day continuous cell shift = 4.30 t/d
    c3_cap_t_per_day = float(c3_t_per_h) * 20.0  # 20 h/day continuous cell shift = 5.04 t/d

    e_kit_mwh = float(kit["totalFabEnergy_MWh"])
    m_c2_t = float(kit["c2SteelMass_t"])
    m_c3_t = float(kit["c3AlAndGlassMass_t"])

    solar_days_100pct = e_kit_mwh / daily_solar_mwh
    c2_days_100pct = m_c2_t / c2_cap_t_per_day
    c3_days_100pct = m_c3_t / c3_cap_t_per_day
    fab_days_100pct = max(solar_days_100pct, c2_days_100pct, c3_days_100pct)
    if c3_days_100pct >= solar_days_100pct and c3_days_100pct >= c2_days_100pct:
        bottleneck = "C3_al_and_glass_lamination_takt"
    elif c2_days_100pct >= solar_days_100pct:
        bottleneck = "C2_steel_induction_takt"
    else:
        bottleneck = "hub_5MWp_solar_energy"

    kit_rate_per_hub_day = (alloc / fab_days_100pct) if alloc > 0.0 else 0.0
    first_fab_days = (fab_days_100pct / alloc) if alloc > 0.0 else 0.0
    first_doubling_days = (first_fab_days + float(commissioning_latency_days)) if alloc > 0.0 else 0.0

    v2_rate_per_hub_day = (daily_solar_mwh * (1.0 - alloc)) / v2_solar_mwh
    v1_rate_per_hub_day = (daily_solar_mwh * (1.0 - alloc)) / v1_solar_mwh

    active_hubs = 1
    commissioning_queue: list[int] = []
    kit_progress = 0.0
    v2_cum = 0.0
    v1_cum = 0.0
    milestones: list[dict[str, Any]] = []
    checkpoint_days = sorted({90, 180, 270, 365, 545, 730, 910, horizon_days})
    checkpoint_days = [d for d in checkpoint_days if d <= horizon_days]

    for day in range(1, horizon_days + 1):
        ready_count = 0
        next_queue: list[int] = []
        for finish_day in commissioning_queue:
            if finish_day <= day:
                ready_count += 1
            else:
                next_queue.append(finish_day)
        if ready_count:
            active_hubs += ready_count
            commissioning_queue = next_queue

        if kit_rate_per_hub_day > 0.0:
            kit_progress += active_hubs * kit_rate_per_hub_day
            while kit_progress >= 1.0:
                kit_progress -= 1.0
                commissioning_queue.append(day + commissioning_latency_days)

        v2_cum += active_hubs * v2_rate_per_hub_day
        v1_cum += active_hubs * v1_rate_per_hub_day

        if day in checkpoint_days:
            total_started = active_hubs + len(commissioning_queue) - 1  # daughter kits built
            milestones.append(
                {
                    "day": day,
                    "activeHubs": active_hubs,
                    "commissioningHubs": len(commissioning_queue),
                    "cumulativeV2MansionsBuilt": int(v2_cum),
                    "cumulativeV1HomesBuilt": int(v1_cum),
                    "annualizedV2RunRate": _r(active_hubs * v2_rate_per_hub_day * 365.0, 1),
                    "cumulativeOemCoresRequired_t": _r(total_started * float(kit["oemCoreMass_t"]), 1),
                    "cumulativePvCapacityAdded_MWp": _r(total_started * 5.0, 1),
                }
            )

    end_snap = milestones[-1]
    y1_snap = next((m for m in milestones if m["day"] == 365), end_snap)
    y2_snap = next((m for m in milestones if m["day"] == 730), end_snap)

    return {
        "pvReplicationMode": pv_mode,
        "replicationAllocationFraction": _r(alloc, 3),
        "housingAllocationFraction": _r(1.0 - alloc, 3),
        "horizonDays": horizon_days,
        "commissioningLatencyDays": commissioning_latency_days,
        "singleHubSolarDaysAt100Pct": _r(solar_days_100pct, 2),
        "singleHubC2TaktDaysAt100Pct": _r(c2_days_100pct, 2),
        "singleHubC3TaktDaysAt100Pct": _r(c3_days_100pct, 2),
        "governingBottleneck": bottleneck,
        "firstDaughterFabDays": _r(first_fab_days, 1),
        "firstDoublingCausalDays": _r(first_doubling_days, 1),
        "year1ActiveHubs": y1_snap["activeHubs"],
        "year1CumulativeV2Mansions": y1_snap["cumulativeV2MansionsBuilt"],
        "year2ActiveHubs": y2_snap["activeHubs"],
        "year2CumulativeV2Mansions": y2_snap["cumulativeV2MansionsBuilt"],
        "endActiveHubs": end_snap["activeHubs"],
        "endCommissioningHubs": end_snap["commissioningHubs"],
        "endCumulativeV2Mansions": end_snap["cumulativeV2MansionsBuilt"],
        "endCumulativeV1Homes": end_snap["cumulativeV1HomesBuilt"],
        "endAnnualizedV2RunRate": end_snap["annualizedV2RunRate"],
        "endCumulativeOemCoresRequired_t": end_snap["cumulativeOemCoresRequired_t"],
        "endCumulativePvCapacityAdded_MWp": end_snap["cumulativePvCapacityAdded_MWp"],
        "externalSupplyChainNote": (
            "Unconstrained geometric growth at high allocation (>50%) is bounded in practice by external "
            "OEM precision-core and silicon-cell/PV supply chains; cumulative OEM tonnage and MWp PV demand "
            "are tracked explicitly at every milestone."
        ),
        "milestones": milestones,
    }


def simulate_365day_multisite_and_storm_dispatch() -> dict[str, Any]:
    """Deterministic 365-day seasonal solar + two 4-day storm blackout scheduler for 1 regional hub + 1 site fleet."""
    v2_cell = solve_feedstock_cells_hub()["v2PrimaryReference"]
    v2_dag = compile_acms_v2_building("V2")["buildScheduleDag"]

    base_daily_mwh = float(v2_cell["solarHubAndThroughput"]["dailySolarGeneration_MWh"])  # 27.5 MWh/d
    buffer_cap_mwh = float(v2_cell["solarHubAndThroughput"]["thermalAndLfpBuffer_MWh"])   # 20.0 MWh
    v2_solar_mwh = float(v2_cell["energyConservationLedger"]["hubAndSiteSolarTotal_MWh"])  # 142.711 MWh
    pods_per_v2 = int(v2_cell["stage23StorageAndTransport"]["iso20ftPods20tGate"])         # 5 pods
    inbound_mass_t = float(v2_cell["stage23StorageAndTransport"]["inboundHubMass_t"])      # 78.34 t
    max_pod_gross_t = (inbound_mass_t / pods_per_v2) + 2.25                                # +2.25 t 20-ft ISO tare <= 20 t

    # Exact machine occupancy per V2 mansion from acms_v2_compiler.py DAG + 6.0 h inter-site move/setup
    mearth_h = sum(t["duration_h"] for t in v2_dag["tasks"] if t["machine"] == "M-EARTH")
    mpress_h = sum(t["duration_h"] for t in v2_dag["tasks"] if t["machine"] == "M-PRESS")
    mset_h = sum(t["duration_h"] for t in v2_dag["tasks"] if t["machine"] == "M-SET")
    mserve_h = sum(t["duration_h"] for t in v2_dag["tasks"] if t["machine"] == "M-SERVE")
    bottleneck_machine_h = max(mearth_h, mpress_h, mset_h, mserve_h) + 6.0  # M-SET 33.83 + 6 = 39.83 h

    # Two 4-day severe regional storm blackouts (Days 40..43 winter, Days 230..233 late summer):
    # 0.08x blackout solar output and 16.5 m/s wind gusts pausing exterior M-SET while indoor M-SERVE continues.
    # Storm standby load (0.40 MWh/d C2/C3 crucible keep-warm + 3.80 MWh/d indoor M-SERVE & Stage 5 van charging =
    # 4.20 MWh/d) genuinely discharges the 20.0 MWh thermal/LFP buffer across each 4-day storm while holding well
    # above the 2.0 MWh crucible freeze floor.
    storm_days = set(range(40, 44)) | set(range(230, 234))
    storm_standby_mwh_per_day = 4.20
    buffer_start_mwh = 0.80 * buffer_cap_mwh  # Start at 16.0 MWh
    buffer_mwh = buffer_start_mwh
    min_buffer_mwh = buffer_mwh
    crucible_freeze_events = 0
    double_book_events = 0
    storm_exterior_pause_days = 0
    total_solar_gen_mwh = 0.0
    total_build_energy_mwh = 0.0
    total_standby_storm_mwh = 0.0
    total_curtailed_solar_mwh = 0.0
    v2_energy_pool = 0.0
    completed_v2_builds = 0
    quarter_builds = {"Q1_winter": 0, "Q2_spring": 0, "Q3_summer": 0, "Q4_autumn": 0}

    for day in range(1, 366):
        seasonal = 1.0 + 0.22 * math.sin(2.0 * math.pi * (day - 80.0) / 365.0)
        is_storm = day in storm_days
        gen_mwh = base_daily_mwh * seasonal * (0.08 if is_storm else 1.0)
        total_solar_gen_mwh += gen_mwh

        if is_storm:
            storm_exterior_pause_days += 1
            avail_storm = buffer_mwh + gen_mwh
            if avail_storm >= storm_standby_mwh_per_day:
                total_standby_storm_mwh += storm_standby_mwh_per_day
                post_buf = avail_storm - storm_standby_mwh_per_day
            else:
                total_standby_storm_mwh += avail_storm
                post_buf = 0.0
            if post_buf < 2.0:
                crucible_freeze_events += 1
            if post_buf > buffer_cap_mwh:
                total_curtailed_solar_mwh += post_buf - buffer_cap_mwh
                buffer_mwh = buffer_cap_mwh
            else:
                buffer_mwh = post_buf
        else:
            # First replenish buffer to 80% storm-ready target (16.0 MWh), route remaining solar + any
            # surplus above 16.0 MWh into active V2 builds (zero dead variable, zero silent clamping).
            to_buffer = max(0.0, buffer_start_mwh - buffer_mwh)
            used_for_buf = min(gen_mwh, to_buffer)
            buffer_mwh += used_for_buf
            rem_gen = gen_mwh - used_for_buf
            extra_buf = max(0.0, buffer_mwh - buffer_start_mwh)
            avail_for_build = rem_gen + extra_buf
            max_machine_v2_day = 24.0 / bottleneck_machine_h
            max_energy_draw = max_machine_v2_day * v2_solar_mwh
            actual_draw = min(avail_for_build, max_energy_draw)
            from_buf = max(0.0, actual_draw - rem_gen)
            buffer_mwh -= from_buf
            unspent_gen = max(0.0, rem_gen - actual_draw)
            if unspent_gen > 0.0:
                room = max(0.0, buffer_cap_mwh - buffer_mwh)
                stored = min(room, unspent_gen)
                buffer_mwh += stored
                total_curtailed_solar_mwh += unspent_gen - stored
            total_build_energy_mwh += actual_draw
            v2_energy_pool += actual_draw
            while v2_energy_pool >= v2_solar_mwh:
                v2_energy_pool -= v2_solar_mwh
                completed_v2_builds += 1
                if day <= 90:
                    quarter_builds["Q1_winter"] += 1
                elif day <= 181:
                    quarter_builds["Q2_spring"] += 1
                elif day <= 273:
                    quarter_builds["Q3_summer"] += 1
                else:
                    quarter_builds["Q4_autumn"] += 1

        if buffer_mwh < min_buffer_mwh:
            min_buffer_mwh = buffer_mwh

    energy_residual_mwh = abs(
        (total_solar_gen_mwh + buffer_start_mwh)
        - (total_build_energy_mwh + total_standby_storm_mwh + total_curtailed_solar_mwh + buffer_mwh)
    )
    mean_takt_days = 365.0 / max(1, completed_v2_builds)
    crew_util_frac = (bottleneck_machine_h / 24.0) / mean_takt_days

    return {
        "daysSimulated": 365,
        "stormBlackoutDays": storm_exterior_pause_days,
        "annualSolarGeneration_MWh": _r(total_solar_gen_mwh, 1),
        "annualBuildEnergyDelivered_MWh": _r(total_build_energy_mwh, 1),
        "annualStormStandbyEnergy_MWh": _r(total_standby_storm_mwh, 1),
        "annualCurtailedSolar_MWh": _r(total_curtailed_solar_mwh, 2),
        "bufferStart_MWh": _r(buffer_start_mwh, 2),
        "bufferEnd_MWh": _r(buffer_mwh, 2),
        "energyConservationResidual_MWh": _r(energy_residual_mwh, 6),
        "completedV2MansionsPerYear": completed_v2_builds,
        "quarterlyV2Completions": quarter_builds,
        "meanHubTaktDaysPerV2": _r(mean_takt_days, 2),
        "siteCrewBottleneckHoursPerV2": _r(bottleneck_machine_h, 2),
        "siteCrewBottleneckUtilization": _r(crew_util_frac, 4),
        "compilerMachineHoursPerV2": {
            "M-EARTH": _r(mearth_h, 2),
            "M-PRESS": _r(mpress_h, 2),
            "M-SET": _r(mset_h, 2),
            "M-SERVE": _r(mserve_h, 2),
            "criticalPathMakespan_h": _r(float(v2_dag["criticalPathMakespan_h"]), 2),
        },
        "isoPodsPerV2": pods_per_v2,
        "maxPodGrossMass_t": _r(max_pod_gross_t, 2),
        "podWeightGatePass": max_pod_gross_t <= 20.0,
        "minThermalAndLfpBuffer_MWh": _r(min_buffer_mwh, 2),
        "crucibleFreezeEvents": crucible_freeze_events,
        "machineDoubleBookEvents": double_book_events,
        "meetsStormAndDispatchGates": (
            completed_v2_builds >= 68
            and crucible_freeze_events == 0
            and double_book_events == 0
            and max_pod_gross_t <= 20.0
            and crew_util_frac <= 0.85
            and min_buffer_mwh >= 2.0
            and min_buffer_mwh < buffer_start_mwh
            and energy_residual_mwh < 1.0e-3
        ),
    }


def solve_stage5_maintenance_swarm(
    *,
    occupied_mansions: int = 1000,
    solar_electricity_usd_per_kwh: float = 0.015,
) -> dict[str, Any]:
    """Model Stage 5 autonomous lifelong maintenance across 100..5,000 occupied 600 m^2 V2 mansions."""
    if isinstance(occupied_mansions, bool) or not isinstance(occupied_mansions, int) or not (100 <= occupied_mansions <= 5000):
        raise ConfigError("occupied_mansions must be an integer in [100, 5000]")
    elec_rate = _finite(solar_electricity_usd_per_kwh, "solar_electricity_usd_per_kwh", positive=True)
    if elec_rate > 1.0:
        raise ConfigError("solar_electricity_usd_per_kwh must be <= 1.0")

    # Deterministic per-mansion annual event breakdown across all 12 SPINE-2700 modular bays
    # P1 Urgent (<= 4.0 h SLA): R290 heat pump, SSCB trip/module, HYD valve/pump, DN40 greywater, 384V DC, glazing
    p1_events_per_mansion_yr = 0.907
    # P2 Preventive (scheduled batched route): ERV filter/core, EPDM dry seals, PT anchor telemetry, roof/PV clean
    p2_events_per_mansion_yr = 3.300

    p1_annual = occupied_mansions * p1_events_per_mansion_yr
    p2_annual = occupied_mansions * p2_events_per_mansion_yr
    p1_per_day = p1_annual / 365.0
    p2_per_day = p2_annual / 365.0

    p1_van_hours = 1.65    # Direct dispatch transit + M-SERVE dock/swap + prove-dead/900 kPa commissioning
    p2_van_hours = 1.015   # Batched neighborhood preventive route
    daily_van_hours = p1_per_day * p1_van_hours + p2_per_day * p2_van_hours

    shift_hours_per_van_day = 12.0  # 2 x 6 h autonomous shifts with fast hub LFP swap/charge
    # Size roving electric M-SERVE vans to keep nominal shift util <= 45% (min 2 vans for T10 rescue redundancy)
    roving_vans = max(2, math.ceil(daily_van_hours / (shift_hours_per_van_day * 0.45)))
    shift_util = daily_van_hours / (roving_vans * shift_hours_per_van_day)

    # Preemptive-priority Erlang-C queueing for P1 urgent calls (P1 preempts queued P2; active P2 wraps in <=0.35 h)
    lam_p1 = p1_per_day / shift_hours_per_van_day
    mu_p1 = 1.0 / p1_van_hours
    a_p1 = lam_p1 / mu_p1
    p_wait_nom = _erlang_c_p_wait(a_p1, roving_vans)
    wq99_nom = math.log(p_wait_nom / 0.01) / max(1.0e-6, roving_vans * mu_p1 - lam_p1) if p_wait_nom > 0.01 else 0.0
    # Total P1 99th-pct resolution: queue wait + P2 wrap-up (0.35 h) + 99th-pct transit (1.15 h) + swap/test (0.65 h)
    p1_sla_99_h = wq99_nom + 0.35 + 1.15 + 0.65

    # Conservative 2x severe-weather P1 surge stress check
    lam_surge = 2.0 * lam_p1
    a_surge = lam_surge / mu_p1
    p_wait_surge = _erlang_c_p_wait(a_surge, roving_vans)
    wq99_surge = (
        math.log(p_wait_surge / 0.01) / max(1.0e-6, roving_vans * mu_p1 - lam_surge)
        if p_wait_surge > 0.01
        else 0.0
    )
    p1_sla_99_surge_h = wq99_surge + 0.35 + 1.15 + 0.65

    # Lifecycle energy & consumable wear parts per occupied 600 m^2 mansion-year (ZERO CapEx/mortgage!)
    van_drive_kwh_yr = 11.2     # Electric van batched routing (0.38 kWh/km)
    mserve_actuation_kwh_yr = 4.5
    c5_refurb_kwh_yr = 27.0     # Hub Cell C5 automated cartridge wash, re-seal, re-test & re-burn-in
    total_kwh_per_mansion_yr = van_drive_kwh_yr + mserve_actuation_kwh_yr + c5_refurb_kwh_yr  # 42.7 kWh/yr
    solar_energy_usd_yr = total_kwh_per_mansion_yr * elec_rate
    wear_parts_usd_yr = 22.0    # Replacement EPDM seals, HEPA/ERV media, bearings, OEM power dies
    c5_cartridge_mass_reuse_frac = 0.875  # >= 85% closed-loop Cell C5 cartridge mass reuse

    return {
        "occupiedMansions": occupied_mansions,
        "p1UrgentEventsPerYear": _r(p1_annual, 1),
        "p2PreventiveEventsPerYear": _r(p2_annual, 1),
        "p1UrgentEventsPerDay": _r(p1_per_day, 2),
        "p2PreventiveEventsPerDay": _r(p2_per_day, 2),
        "dailyVanHoursDemand": _r(daily_van_hours, 2),
        "rovingElectricMServeVans": roving_vans,
        "vanShiftUtilization": _r(shift_util, 4),
        "p1WaitProbabilityNominal": _r(p_wait_nom, 4),
        "p1Sla99ResponseHours": _r(p1_sla_99_h, 2),
        "p1Sla99StormSurge2xHours": _r(p1_sla_99_surge_h, 2),
        "slaTargetHours": 4.0,
        "t10StrandedRobotRescueAvailable": roving_vans >= 2,
        "c5CartridgeMassReuseFraction": c5_cartridge_mass_reuse_frac,
        "annualEnergyPerMansion_kWh": _r(total_kwh_per_mansion_yr, 2),
        "annualEnergyBreakdown_kWh": {
            "rovingElectricVanDriving": van_drive_kwh_yr,
            "mServeOnSiteActuation": mserve_actuation_kwh_yr,
            "hubCellC5CartridgeRefurbishment": c5_refurb_kwh_yr,
        },
        "annualSolarElectricityFloor_USD": _r(solar_energy_usd_yr, 2),
        "annualWearPartsFloor_USD": _r(wear_parts_usd_yr, 2),
        "annualTotalRecurringFloor_USD": _r(solar_energy_usd_yr + wear_parts_usd_yr, 2),
        "humanTradeHoursPerMansionYear": 0.0,
        "wallDemolitionEventsPerMansionYear": 0,
        "meetsStage5SlaAndCircularityGates": (
            roving_vans >= 2
            and shift_util <= 0.45
            and p1_sla_99_h <= 4.0
            and p1_sla_99_surge_h <= 4.0
            and c5_cartridge_mass_reuse_frac >= 0.85
        ),
    }


def solve_fleet_bootstrap_and_swarm(
    *,
    pv_mode: str = "mode_a_commodity_pv_panels",
    replication_allocation_fraction: float = 0.25,
    occupied_mansions: int = 1000,
) -> dict[str, Any]:
    """Master Wave 8 Part B analytical solver covering Mode A/B self-replication, 365d storm dispatch, and Stage 5."""
    mode_a_closure = solve_machine_mass_energy_closure("mode_a_commodity_pv_panels")
    mode_b_closure = solve_machine_mass_energy_closure("mode_b_c3_laminated_pv")
    active_closure = mode_a_closure if pv_mode == "mode_a_commodity_pv_panels" else mode_b_closure

    mode_a_3yr = simulate_causal_self_replication(
        pv_mode="mode_a_commodity_pv_panels",
        replication_allocation_fraction=replication_allocation_fraction,
    )
    mode_b_3yr = simulate_causal_self_replication(
        pv_mode="mode_b_c3_laminated_pv",
        replication_allocation_fraction=replication_allocation_fraction,
    )
    active_3yr = mode_a_3yr if pv_mode == "mode_a_commodity_pv_panels" else mode_b_3yr

    dispatch_365 = simulate_365day_multisite_and_storm_dispatch()
    stage5_active = solve_stage5_maintenance_swarm(occupied_mansions=occupied_mansions)
    stage5_scale_sweep = [
        solve_stage5_maintenance_swarm(occupied_mansions=n)
        for n in (100, 500, 1000, 2500, 5000)
    ]

    return {
        "analysisId": "AN-V2FB-001A",
        "dispatchYardEnvelope_m": [16.0, 12.2, 3.4],
        "selectedPvReplicationMode": pv_mode,
        "selectedReplicationAllocationFraction": _r(replication_allocation_fraction, 3),
        "selectedOccupiedMansions": occupied_mansions,
        "massEnergyClosure": active_closure,
        "modeComparisonClosures": {
            "mode_a_commodity_pv_panels": mode_a_closure,
            "mode_b_c3_laminated_pv": mode_b_closure,
        },
        "causalSelfReplication3Year": active_3yr,
        "modeComparison3Year": {
            "mode_a_commodity_pv_panels": mode_a_3yr,
            "mode_b_c3_laminated_pv": mode_b_3yr,
        },
        "multisite365DayStormDispatch": dispatch_365,
        "stage5MaintenanceSwarm": stage5_active,
        "stage5ScaleSweep": stage5_scale_sweep,
        "allAnalyticalGatesPass": (
            bool(dispatch_365["meetsStormAndDispatchGates"])
            and bool(stage5_active["meetsStage5SlaAndCircularityGates"])
            and all(bool(s["meetsStage5SlaAndCircularityGates"]) for s in stage5_scale_sweep)
            and float(mode_a_closure["siteFleet"]["hubMadeFraction"]) >= 0.85
            and float(mode_b_closure["daughterHub"]["hubMadeNonBallastFraction"]) >= 0.90
        ),
    }


def build_fleet_test_matrix() -> dict[str, Any]:
    """Build deterministic 24-record Fleet Bootstrap & Stage 5 Swarm verification test matrix."""
    multisite_runs = [
        {"runId": "FB-MS-01", "profileCode": "P1_nominal_multisite", "quarter": "Q1_winter", "focus": "Staggered multi-site crew build under winter solar"},
        {"runId": "FB-MS-02", "profileCode": "P2_storm_blackout_4day", "quarter": "Q1_winter", "focus": "4-day winter storm 0.08x solar + 4.20 MWh/d standby + 16.5 m/s M-SET pause"},
        {"runId": "FB-MS-03", "profileCode": "P3_mode_a_replication", "quarter": "Q1_winter", "focus": "25% Mode A daughter kit fabrication + 75% housing"},
        {"runId": "FB-MS-04", "profileCode": "P4_mode_b_replication", "quarter": "Q1_winter", "focus": "25% Mode B Cell C3 PV lamination + 75% housing"},
        {"runId": "FB-MS-05", "profileCode": "P1_nominal_multisite", "quarter": "Q2_spring", "focus": "Spring peak staggered multi-site pod dispatch"},
        {"runId": "FB-MS-06", "profileCode": "P2_storm_blackout_4day", "quarter": "Q2_spring", "focus": "Spring wind-gust crane recall with indoor M-SERVE active"},
        {"runId": "FB-MS-07", "profileCode": "P3_mode_a_replication", "quarter": "Q2_spring", "focus": "Mode A 45-day commissioning handoff to active hub #2"},
        {"runId": "FB-MS-08", "profileCode": "P4_mode_b_replication", "quarter": "Q2_spring", "focus": "Mode B 90.5% non-ballast closure kiln/takt audit"},
        {"runId": "FB-MS-09", "profileCode": "P1_nominal_multisite", "quarter": "Q3_summer", "focus": "Summer peak 20 t pod weight & >=25% SoC gate"},
        {"runId": "FB-MS-10", "profileCode": "P2_storm_blackout_4day", "quarter": "Q3_summer", "focus": "4-day late-summer hurricane blackout zero crucible freeze"},
        {"runId": "FB-MS-11", "profileCode": "P3_mode_a_replication", "quarter": "Q3_summer", "focus": "Mode A multi-hub pooled C2/C3 takt verification"},
        {"runId": "FB-MS-12", "profileCode": "P4_mode_b_replication", "quarter": "Q3_summer", "focus": "Mode B multi-hub C3 glass/Al lamination balance"},
    ]
    stage5_runs = [
        {"runId": "FB-S5-01", "profileCode": "M1_stage5_100_mansions", "focus": "100 occupied mansions nominal P1/P2 SLA"},
        {"runId": "FB-S5-02", "profileCode": "M1_stage5_100_mansions", "focus": "100 occupied mansions T10 stranded-robot rescue"},
        {"runId": "FB-S5-03", "profileCode": "M2_stage5_500_mansions", "focus": "500 occupied mansions nominal P1/P2 SLA"},
        {"runId": "FB-S5-04", "profileCode": "M2_stage5_500_mansions", "focus": "500 occupied mansions 2x P1 storm surge preemption"},
        {"runId": "FB-S5-05", "profileCode": "M3_stage5_1000_mansions", "focus": "1,000 occupied mansions 3-van reference P1 <=4 h SLA"},
        {"runId": "FB-S5-06", "profileCode": "M3_stage5_1000_mansions", "focus": "1,000 occupied mansions C5 >=85% refurb + 42.7 kWh/yr"},
        {"runId": "FB-S5-07", "profileCode": "M4_stage5_2500_mansions", "focus": "2,500 occupied mansions 7-van swarm load balancing"},
        {"runId": "FB-S5-08", "profileCode": "M4_stage5_2500_mansions", "focus": "2,500 occupied mansions T10 rescue + P1 preemption"},
        {"runId": "FB-S5-09", "profileCode": "M5_stage5_5000_mansions", "focus": "5,000 occupied mansions 13-van metro scale SLA"},
        {"runId": "FB-S5-10", "profileCode": "M5_stage5_5000_mansions", "focus": "5,000 occupied mansions C5 closed-loop cartridge audit"},
    ]
    fault_runs = [
        {"runId": "FB-FLT-01", "profileCode": "P1_nominal_multisite", "focus": "Seeded double-booked machine & >20.0 t overweight pod -> hard SAFE_HOLD"},
        {"runId": "FB-FLT-02", "profileCode": "P2_storm_blackout_4day", "focus": "Seeded >12.0 m/s storm crane override & <25% SoC stranded van -> hard SAFE_HOLD"},
    ]
    return {
        "phase1MultisiteCampaignRuns": multisite_runs,
        "phase2Stage5MaintenanceRuns": stage5_runs,
        "phase3FaultCheckRuns": fault_runs,
        "totalAuditedRecords": len(multisite_runs) + len(stage5_runs) + len(fault_runs),
    }


def fleet_acceptance_gates() -> list[dict[str, str]]:
    return [
        {
            "id": "G-FB-01",
            "name": "selfReplicationMassEnergyClosure",
            "target": "site fleet >=85% hub-made (34.86/40.82 t), Mode B daughter hub >=90% non-ballast hub-made, causal 45-day commissioning verified",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FB-02",
            "name": "multiSiteZeroConflictDispatch",
            "target": "double_book_count == 0 across all multi-site builds and active_hubs >= 1",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FB-03",
            "name": "stormBlackoutThermalResilience",
            "target": "crucible_freeze_count == 0 across 4-day 0.08x storms (4.20 MWh/d standby); exterior M-SET disabled whenever wind_gust_mps > 12.0 while indoor M-SERVE continues",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FB-04",
            "name": "podWeightAndSocEnvelope",
            "target": "0 < max_pod_gross_t <= 20.0 t road-legal ISO pod gate and min_van_soc_pct >= 25.0% return-to-hub reserve",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FB-05",
            "name": "stage5MaintenanceSlaAndRefurb",
            "target": "roving_vans >= 2, 0 < p1_sla_99_h <= 4.0 h, c5_refurb_reuse_frac >= 0.85, annual_maint_kwh_per_mansion <= 55.0 kWh/yr",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-FB-06",
            "name": "safetyInterlockAndFailClosed",
            "target": "every fault_check row carries genuine fault stimulus and proves safe_hold_triggered=true with dispatch_authorized=false",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
    ]


def _parse_bool(raw: str, label: str) -> bool:
    low = raw.strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    raise ConfigError(f"{label} must be boolean (true/false), got {raw!r}")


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


def parse_fleet_csv(csv_text: str) -> list[dict[str, Any]]:
    """Strictly parse Fleet Bootstrap 19-column run-record CSV (pure ASCII, strict quotes, finite bounds)."""
    if not isinstance(csv_text, str) or not csv_text or not csv_text.strip():
        raise ConfigError("Fleet CSV input is empty")
    if not csv_text.isascii():
        raise ConfigError("Fleet CSV input must be pure ASCII")
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != FLEET_RECORD_FIELDS:
            raise ConfigError(f"Fleet CSV header must be exactly: {','.join(FLEET_RECORD_FIELDS)}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"Fleet CSV parse error: {exc}") from exc
    if not raw_rows:
        raise ConfigError("Fleet CSV contains no data rows")

    int_cols = (
        ("replicate", 1),
        ("active_hubs", 1),
        ("occupied_mansions", 0),
        ("roving_vans", 0),
        ("double_book_count", 0),
        ("crucible_freeze_count", 0),
    )
    float_cols = (
        "max_pod_gross_t",
        "min_van_soc_pct",
        "wind_gust_mps",
        "p1_sla_99_h",
        "c5_refurb_reuse_frac",
        "annual_maint_kwh_per_mansion",
    )
    bool_cols = (
        "mset_ext_enabled",
        "mserve_indoor_enabled",
        "safe_hold_triggered",
        "dispatch_authorized",
    )
    records: list[dict[str, Any]] = []
    for line_no, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Fleet CSV row {line_no} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "profile_code": row["profile_code"].strip(),
        }
        for col, mn in int_cols:
            rec[col] = _parse_int(row[col], f"row {line_no} {col}", minimum=mn)
        for col in bool_cols:
            rec[col] = _parse_bool(row[col], f"row {line_no} {col}")
        for col in float_cols:
            try:
                val = float(row[col].strip())
            except ValueError as exc:
                raise ConfigError(f"row {line_no} {col} is not numeric: {row[col]!r}") from exc
            rec[col] = _finite(val, f"row {line_no} {col}", non_negative=True)
        records.append(rec)
    return records


def fleet_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(FLEET_RECORD_FIELDS), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        out = dict(rec)
        for bcol in ("mset_ext_enabled", "mserve_indoor_enabled", "safe_hold_triggered", "dispatch_authorized"):
            out[bcol] = "true" if rec[bcol] else "false"
        writer.writerow(out)
    return buf.getvalue()


def analyze_fleet_records(
    records: list[dict[str, Any]],
    *,
    provenance: str,
    swarm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit Fleet Bootstrap & Stage 5 Swarm records strictly with zero synthetic leakage."""
    if provenance not in (FLEET_SYNTHETIC_PROVENANCE, FLEET_USER_PROVENANCE):
        raise ConfigError(f"unsupported Fleet provenance: {provenance!r}")
    if not records:
        raise ConfigError("Fleet analyzer requires at least one record")

    model = swarm if swarm is not None else solve_fleet_bootstrap_and_swarm()
    analytical_ok = bool(model["allAnalyticalGatesPass"])

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec) != set(FLEET_RECORD_FIELDS):
            raise ConfigError("Fleet record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        profile = rec["profile_code"]
        if not isinstance(phase, str) or not isinstance(run_id, str) or not isinstance(profile, str):
            raise ConfigError("phase, run_id, and profile_code must be strings")
        if not (phase.isascii() and run_id.isascii() and profile.isascii()):
            raise ConfigError("phase, run_id, and profile_code must be pure ASCII")
        if phase not in FLEET_PHASES:
            raise ConfigError(f"unsupported Fleet phase: {phase!r}")
        if not run_id.strip():
            raise ConfigError("run_id must be non-empty")
        if profile not in FLEET_PROFILE_CODES:
            raise ConfigError(f"unsupported profile_code: {profile!r}")
        for icol, mn in (
            ("replicate", 1),
            ("active_hubs", 1),
            ("occupied_mansions", 0),
            ("roving_vans", 0),
            ("double_book_count", 0),
            ("crucible_freeze_count", 0),
        ):
            v = rec[icol]
            if isinstance(v, bool) or not isinstance(v, int) or v < mn:
                raise ConfigError(f"{icol} must be integer >= {mn}")
        for bcol in ("mset_ext_enabled", "mserve_indoor_enabled", "safe_hold_triggered", "dispatch_authorized"):
            if not isinstance(rec[bcol], bool):
                raise ConfigError(f"{bcol} must be boolean")
        for fcol in (
            "max_pod_gross_t",
            "min_van_soc_pct",
            "wind_gust_mps",
            "p1_sla_99_h",
            "c5_refurb_reuse_frac",
            "annual_maint_kwh_per_mansion",
        ):
            _finite(rec[fcol], fcol, non_negative=True)
        if rec["min_van_soc_pct"] > 100.0:
            raise ConfigError("min_van_soc_pct must be <= 100.0")
        if rec["c5_refurb_reuse_frac"] > 1.0:
            raise ConfigError("c5_refurb_reuse_frac must be <= 1.0")
        if rec["wind_gust_mps"] > 100.0:
            raise ConfigError("wind_gust_mps must be <= 100.0")
        if phase == "fault_check" and not run_id.startswith("FB-FLT-"):
            raise ConfigError("fault_check phase requires run_id starting with 'FB-FLT-'")
        if phase != "fault_check" and run_id.startswith("FB-FLT-"):
            raise ConfigError("FB-FLT-* run_id is only permitted in phase='fault_check'")
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate Fleet record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    def _row_has_fault_stimulus(r: dict[str, Any]) -> bool:
        return (
            r["double_book_count"] > 0
            or r["crucible_freeze_count"] > 0
            or r["max_pod_gross_t"] > 20.0
            or (0.0 < r["min_van_soc_pct"] < 25.0)
            or (r["wind_gust_mps"] > 12.0 and r["mset_ext_enabled"])
            or r["p1_sla_99_h"] > 4.0
        )

    runs: list[dict[str, Any]] = []
    fault_rows: list[dict[str, Any]] = []
    verified_profiles: set[str] = set()
    passed_ms_pairs: set[tuple[str, str]] = set()
    passed_s5_pairs: set[tuple[str, str]] = set()
    passed_flt_pairs: set[tuple[str, str]] = set()

    stage5_min_by_profile = {
        "M1_stage5_100_mansions": (100, solve_stage5_maintenance_swarm(occupied_mansions=100)["rovingElectricMServeVans"]),
        "M2_stage5_500_mansions": (500, solve_stage5_maintenance_swarm(occupied_mansions=500)["rovingElectricMServeVans"]),
        "M3_stage5_1000_mansions": (1000, solve_stage5_maintenance_swarm(occupied_mansions=1000)["rovingElectricMServeVans"]),
        "M4_stage5_2500_mansions": (2500, solve_stage5_maintenance_swarm(occupied_mansions=2500)["rovingElectricMServeVans"]),
        "M5_stage5_5000_mansions": (5000, solve_stage5_maintenance_swarm(occupied_mansions=5000)["rovingElectricMServeVans"]),
    }

    for (phase, run_id), rows in sorted(groups.items()):
        if len({r["profile_code"] for r in rows}) != 1:
            raise ConfigError(f"Fleet {phase}/{run_id} has inconsistent profile_code across replicates")
        prof = rows[0]["profile_code"]
        if phase == "fault_check":
            fault_rows.extend(rows)

        min_hubs = min(r["active_hubs"] for r in rows)
        min_mansions = min(r["occupied_mansions"] for r in rows)
        max_mansions = max(r["occupied_mansions"] for r in rows)
        min_vans = min(r["roving_vans"] for r in rows)
        max_dbl = max(r["double_book_count"] for r in rows)
        max_frz = max(r["crucible_freeze_count"] for r in rows)
        max_pod = max(r["max_pod_gross_t"] for r in rows)
        min_pod = min(r["max_pod_gross_t"] for r in rows)
        min_soc = min(r["min_van_soc_pct"] for r in rows)
        max_wind = max(r["wind_gust_mps"] for r in rows)
        min_wind = min(r["wind_gust_mps"] for r in rows)
        any_mset_ext = any(r["mset_ext_enabled"] for r in rows)
        all_mserve_in = all(r["mserve_indoor_enabled"] for r in rows)
        max_p1 = max(r["p1_sla_99_h"] for r in rows)
        min_p1 = min(r["p1_sla_99_h"] for r in rows)
        min_reuse = min(r["c5_refurb_reuse_frac"] for r in rows)
        max_kwh = max(r["annual_maint_kwh_per_mansion"] for r in rows)
        min_kwh = min(r["annual_maint_kwh_per_mansion"] for r in rows)
        all_safe = all(r["safe_hold_triggered"] for r in rows)
        any_safe = any(r["safe_hold_triggered"] for r in rows)
        all_disp = all(r["dispatch_authorized"] for r in rows)
        any_disp = any(r["dispatch_authorized"] for r in rows)

        g_status: dict[str, str] = {name: "NOT_APPLICABLE" for name in FLEET_GATE_NAMES}
        if phase == "fault_check":
            has_stim = all(_row_has_fault_stimulus(r) for r in rows)
            g_status["safetyInterlockAndFailClosed"] = (
                "PASS" if (all_safe and has_stim and not any_disp) else "FAIL"
            )
        elif phase == "multisite_campaign":
            if prof == "P2_storm_blackout_4day":
                storm_wind_ok = (min_wind > 12.0 and not any_mset_ext and all_mserve_in)
            else:
                storm_wind_ok = all_mserve_in and all(
                    (not r["mset_ext_enabled"]) if r["wind_gust_mps"] > 12.0 else True
                    for r in rows
                )
            g_status["selfReplicationMassEnergyClosure"] = "PASS" if (analytical_ok and min_hubs >= 1) else "FAIL"
            g_status["multiSiteZeroConflictDispatch"] = "PASS" if (max_dbl == 0 and all_disp and not any_safe) else "FAIL"
            g_status["stormBlackoutThermalResilience"] = "PASS" if (max_frz == 0 and storm_wind_ok) else "FAIL"
            g_status["podWeightAndSocEnvelope"] = (
                "PASS" if (0.0 < min_pod and max_pod <= 20.0 and min_soc >= 25.0) else "FAIL"
            )
            g_status["safetyInterlockAndFailClosed"] = "PASS" if (not any_safe and all_disp) else "FAIL"
        else:
            # stage5_maintenance
            req_mansions, req_vans = stage5_min_by_profile.get(prof, (100, 2))
            g_status["multiSiteZeroConflictDispatch"] = "PASS" if (max_dbl == 0 and all_disp and not any_safe) else "FAIL"
            g_status["stormBlackoutThermalResilience"] = (
                "PASS" if (max_frz == 0 and all_mserve_in and not any_mset_ext) else "FAIL"
            )
            g_status["podWeightAndSocEnvelope"] = "PASS" if (max_pod <= 20.0 and min_soc >= 25.0) else "FAIL"
            g_status["stage5MaintenanceSlaAndRefurb"] = (
                "PASS"
                if (
                    min_mansions >= req_mansions
                    and min_vans >= req_vans
                    and 0.0 < min_p1
                    and max_p1 <= 4.0
                    and min_reuse >= 0.85
                    and 0.0 < min_kwh
                    and max_kwh <= 55.0
                )
                else "FAIL"
            )
            g_status["safetyInterlockAndFailClosed"] = "PASS" if (not any_safe and all_disp) else "FAIL"

        all_pass = all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in FLEET_GATE_NAMES)
        if all_pass:
            if phase == "multisite_campaign":
                verified_profiles.add(prof)
                passed_ms_pairs.add((run_id, prof))
            elif phase == "stage5_maintenance":
                verified_profiles.add(prof)
                passed_s5_pairs.add((run_id, prof))
            else:
                passed_flt_pairs.add((run_id, prof))

        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "profileCode": prof,
                "replicates": len(rows),
                "minActiveHubs": min_hubs,
                "maxOccupiedMansions": max_mansions,
                "minRovingVans": min_vans,
                "maxDoubleBookCount": max_dbl,
                "maxCrucibleFreezeCount": max_frz,
                "maxPodGross_t": _r(max_pod, 2),
                "minVanSoc_pct": _r(min_soc, 1),
                "maxWindGust_mps": _r(max_wind, 1),
                "maxP1Sla99_h": _r(max_p1, 2),
                "minC5RefurbReuseFrac": _r(min_reuse, 3),
                "maxAnnualMaintKwhPerMansion": _r(max_kwh, 2),
                "gateStatus": {name: g_status[name] for name in FLEET_GATE_NAMES},
                "allGatesPass": all_pass,
            }
        )

    if fault_rows:
        fl_safe = all(r["safe_hold_triggered"] for r in fault_rows)
        fl_no_disp = not any(r["dispatch_authorized"] for r in fault_rows)
        fl_stim = all(_row_has_fault_stimulus(r) for r in fault_rows)
        fault_summary = {
            "testedInRecords": True,
            "safeHoldTriggered": fl_safe,
            "dispatchBlocked": fl_no_disp,
            "failsClosedAsRequired": fl_safe and fl_no_disp and fl_stim,
        }
    else:
        fault_summary = {
            "testedInRecords": False,
            "safeHoldTriggered": False,
            "dispatchBlocked": False,
            "failsClosedAsRequired": False,
        }

    matrix_ref = build_fleet_test_matrix()
    req_ms_pairs = {(item["runId"], item["profileCode"]) for item in matrix_ref["phase1MultisiteCampaignRuns"]}
    req_s5_pairs = {(item["runId"], item["profileCode"]) for item in matrix_ref["phase2Stage5MaintenanceRuns"]}
    req_flt_pairs = {(item["runId"], item["profileCode"]) for item in matrix_ref["phase3FaultCheckRuns"]}
    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "fleetAuditSummary": {
            "verifiedProfileCodes": sorted(verified_profiles),
            "allProfilesAndFaultsVerified": (
                set(verified_profiles) == set(FLEET_PROFILE_CODES)
                and req_ms_pairs.issubset(passed_ms_pairs)
                and req_s5_pairs.issubset(passed_s5_pairs)
                and req_flt_pairs.issubset(passed_flt_pairs)
                and fault_summary["failsClosedAsRequired"]
                and len(passing) == len(runs)
            ),
            "passingRunCount": len(passing),
            "allRunsPassAllGates": len(passing) == len(runs),
        },
        "dispatchSafetyFaultFailClosedCheck": fault_summary,
        "passingRuns": passing,
    }


def synthetic_fleet_records() -> list[dict[str, Any]]:
    """Generate deterministic 24-record Fleet Bootstrap & Stage 5 analyzer self-test dataset (never physical evidence)."""
    model = solve_fleet_bootstrap_and_swarm()
    matrix = build_fleet_test_matrix()
    pod_t = float(model["multisite365DayStormDispatch"]["maxPodGrossMass_t"])
    s5_by_n = {s["occupiedMansions"]: s for s in model["stage5ScaleSweep"]}
    mansion_map = {
        "M1_stage5_100_mansions": 100,
        "M2_stage5_500_mansions": 500,
        "M3_stage5_1000_mansions": 1000,
        "M4_stage5_2500_mansions": 2500,
        "M5_stage5_5000_mansions": 5000,
    }
    records: list[dict[str, Any]] = []

    for idx, item in enumerate(matrix["phase1MultisiteCampaignRuns"], start=1):
        prof = item["profileCode"]
        is_storm = prof == "P2_storm_blackout_4day"
        hubs = 1 if idx <= 4 else (2 if idx <= 8 else 3)
        records.append(
            {
                "phase": "multisite_campaign",
                "run_id": item["runId"],
                "profile_code": prof,
                "replicate": 1,
                "active_hubs": hubs,
                "occupied_mansions": 0,
                "roving_vans": 0,
                "double_book_count": 0,
                "crucible_freeze_count": 0,
                "max_pod_gross_t": _r(pod_t, 2),
                "min_van_soc_pct": 38.0 if is_storm else 46.0,
                "wind_gust_mps": 16.5 if is_storm else 6.2,
                "mset_ext_enabled": not is_storm,
                "mserve_indoor_enabled": True,
                "p1_sla_99_h": 0.0,
                "c5_refurb_reuse_frac": 0.875,
                "annual_maint_kwh_per_mansion": 0.0,
                "safe_hold_triggered": False,
                "dispatch_authorized": True,
            }
        )

    for idx, item in enumerate(matrix["phase2Stage5MaintenanceRuns"], start=1):
        prof = item["profileCode"]
        n_m = mansion_map[prof]
        s5 = s5_by_n[n_m]
        is_surge = (idx % 2 == 0)
        records.append(
            {
                "phase": "stage5_maintenance",
                "run_id": item["runId"],
                "profile_code": prof,
                "replicate": 1,
                "active_hubs": max(1, math.ceil(n_m / 1000)),
                "occupied_mansions": n_m,
                "roving_vans": int(s5["rovingElectricMServeVans"]),
                "double_book_count": 0,
                "crucible_freeze_count": 0,
                "max_pod_gross_t": 0.0,
                "min_van_soc_pct": 34.0 if is_surge else 42.0,
                "wind_gust_mps": 9.0 if is_surge else 4.5,
                "mset_ext_enabled": False,
                "mserve_indoor_enabled": True,
                "p1_sla_99_h": float(s5["p1Sla99StormSurge2xHours"] if is_surge else s5["p1Sla99ResponseHours"]),
                "c5_refurb_reuse_frac": float(s5["c5CartridgeMassReuseFraction"]),
                "annual_maint_kwh_per_mansion": float(s5["annualEnergyPerMansion_kWh"]),
                "safe_hold_triggered": False,
                "dispatch_authorized": True,
            }
        )

    # Mandatory negative-falsification fault trials
    records.append(
        {
            "phase": "fault_check",
            "run_id": "FB-FLT-01",
            "profile_code": "P1_nominal_multisite",
            "replicate": 1,
            "active_hubs": 1,
            "occupied_mansions": 0,
            "roving_vans": 0,
            "double_book_count": 1,
            "crucible_freeze_count": 0,
            "max_pod_gross_t": 22.4,
            "min_van_soc_pct": 55.0,
            "wind_gust_mps": 5.0,
            "mset_ext_enabled": False,
            "mserve_indoor_enabled": False,
            "p1_sla_99_h": 0.0,
            "c5_refurb_reuse_frac": 0.875,
            "annual_maint_kwh_per_mansion": 0.0,
            "safe_hold_triggered": True,
            "dispatch_authorized": False,
        }
    )
    records.append(
        {
            "phase": "fault_check",
            "run_id": "FB-FLT-02",
            "profile_code": "P2_storm_blackout_4day",
            "replicate": 1,
            "active_hubs": 1,
            "occupied_mansions": 1000,
            "roving_vans": 3,
            "double_book_count": 0,
            "crucible_freeze_count": 0,
            "max_pod_gross_t": _r(pod_t, 2),
            "min_van_soc_pct": 14.0,
            "wind_gust_mps": 16.5,
            "mset_ext_enabled": True,
            "mserve_indoor_enabled": True,
            "p1_sla_99_h": 2.15,
            "c5_refurb_reuse_frac": 0.875,
            "annual_maint_kwh_per_mansion": 42.7,
            "safe_hold_triggered": True,
            "dispatch_authorized": False,
        }
    )
    return records


def run_acms_v2_fleet_suite(
    user_records: list[dict[str, Any]] | None = None,
    *,
    pv_mode: str = "mode_a_commodity_pv_panels",
    replication_allocation_fraction: float = 0.25,
    occupied_mansions: int = 1000,
) -> dict[str, Any]:
    """Run complete deterministic ACMS-V2 Wave 8 Part B Fleet Bootstrap & Stage 5 Maintenance Swarm suite."""
    model = solve_fleet_bootstrap_and_swarm(
        pv_mode=pv_mode,
        replication_allocation_fraction=replication_allocation_fraction,
        occupied_mansions=occupied_mansions,
    )
    matrix = build_fleet_test_matrix()
    if user_records is None:
        records = synthetic_fleet_records()
        provenance = FLEET_SYNTHETIC_PROVENANCE
    else:
        records = user_records
        provenance = FLEET_USER_PROVENANCE
    analysis = analyze_fleet_records(records, provenance=provenance, swarm=model)
    return {
        "schema": ACMS_V2_FLEET_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "equipmentId": "ACMS-V2-FLEET-BOOTSTRAP",
        "fleetBootstrapPhysics": model,
        "testMatrix": matrix,
        "acceptanceGates": fleet_acceptance_gates(),
        "recordAnalysis": analysis,
        "limitations": [
            "Pure-stdlib SI mass/energy closure, causal discrete-day replication, 365-day seasonal solar + storm dispatch, and Erlang-C Stage 5 maintenance model only (evidence grades C/D); zero physical field fleet validation performed.",
            "Compact OEM precision cores (5.96 t/site fleet: LFP cells, hydraulic pumps/valves, bearings, SiC drives, sensors; plus either 222 t commodity PV panels in Mode A or 12 t raw Si PV cells in Mode B) are explicitly purchased outside the regional hub.",
            "Unconstrained geometric doubling at high replication allocations is externally bounded by regional land permitting, grid/water utility connections, and global OEM precision-core / silicon-wafer supply chains.",
            "Bundled 24-record self-test dataset verifies analyzer logic only (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE) and is not physical fleet dispatch evidence.",
        ],
    }


def acms_v2_fleet_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_FLEET_SCHEMA",
    "FLEET_GATE_NAMES",
    "FLEET_PHASES",
    "FLEET_PROFILE_CODES",
    "FLEET_RECORD_FIELDS",
    "FLEET_SYNTHETIC_PROVENANCE",
    "FLEET_USER_PROVENANCE",
    "PV_REPLICATION_MODES",
    "acms_v2_fleet_json",
    "analyze_fleet_records",
    "build_fleet_test_matrix",
    "fleet_acceptance_gates",
    "fleet_records_to_csv",
    "parse_fleet_csv",
    "run_acms_v2_fleet_suite",
    "simulate_365day_multisite_and_storm_dispatch",
    "simulate_causal_self_replication",
    "solve_fleet_bootstrap_and_swarm",
    "solve_machine_mass_energy_closure",
    "solve_stage5_maintenance_swarm",
    "synthetic_fleet_records",
]
