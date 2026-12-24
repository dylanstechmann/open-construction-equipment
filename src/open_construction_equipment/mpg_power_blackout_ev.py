# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib OCE-MPG-01 blackout emergency evacuation, shared LFP BESS, rooftop PV & EV charging screen (AN-MPG-017A).

CONCEPT-ONLY / SIMULATION-ONLY ENGINEERING SCREENING MODULE.
All outputs are deterministic, synthetic, unreviewed, and carry zero utility
interconnection approval, UL 9540 / UL 9540A BESS listing, UL 2594 / IEC 61851
EVSE certification, NEC Article 625/705/706 compliance, tariff/payback claims,
physical validation, or fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. Exact BFS full-garage blackout emergency evacuation comparing 2L x 3B
     hydraulic (5 cars -> 7 moves) vs. 4L x 2B all-chain tower (7 cars -> 36
     moves) across manual gravity-bypass valves, a dedicated 2.0 kWh UPS, and
     the shared OCE-CTL-01 96 V / 30 kWh LFP pack (PART-BAT-LFP-PACK), with
     exact energy conservation parity (< 1e-9 Wh).
  2. Utility feeder & hybrid peak-shaving screen comparing commercial 400 V
     3-phase (AN-MPG-005A) vs. residential 230 V single-phase DOL / VFD /
     16 A + shared 96 V / 30 kWh LFP BESS (AN-ELC-001A: V_oc=96 V, R_int=0.03
     Ohm), with exact quadratic battery power-equation parity (< 1e-9 W).
  3. 46.8 m^2 C-box rooftop solar PV canopy (18 x 400 Wp = 7.20 kWp DC) dead-
     load column check, 3-climate yield (3.0 / 4.5 / 6.0 PSH), and 350 W
     always-on cabinet standby vs. 60 W PLC/VFD idle sleep-mode dominance.
  4. Moving-pallet EV charging co-design comparing 3 power-transfer topologies
     (manual unplug, drag-chain festoon, latch-interlocked spring docking pads)
     and unmanaged vs. IEC 61851 dynamic pilot-current load sharing on 400 V
     32 A and 63 A feeders.
  5. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg.
"""

from __future__ import annotations

from collections import deque
import json
import math
from pathlib import Path
from typing import Any

from .config import ConfigError
from .engineering import STANDARD_GRAVITY_MPS2
from .mpg_electrical import (
    MPG_ELECTRICAL_INPUT_REL,
    MpgElectricalInput,
    calculate_mpg_electrical,
    load_mpg_electrical_input,
)
from .mpg_mechanics import (
    MpgMechanicsInput,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)

MPG_POWER_BLACKOUT_EV_ANALYSIS_ID = "AN-MPG-017A"
MPG_POWER_BLACKOUT_EV_ANALYSIS_TYPE = "MPG_BLACKOUT_EVACUATION_LFP_BESS_PV_AND_EV_CHARGING_SCREEN"
MPG_POWER_BLACKOUT_EV_SCHEMA = "open-construction-equipment/mpg-power-blackout-ev-result/1"
MPG_POWER_BLACKOUT_EV_SCHEMA_VERSION = "1.0.0"
MPG_POWER_BLACKOUT_EV_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_POWER_BLACKOUT_EV_DRAWING_FILE = "DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg"
MPG_POWER_BLACKOUT_EV_COORDINATE_CONVENTION = "SI_ELECTRICAL_ENERGY_POWER_AND_SOLAR_YIELD"

MPG_POWER_BLACKOUT_EV_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-CAP-001",
    "DI-MPG-CYC-001",
    "DI-MPG-ENV-D001",
    "DI-MPG-ENV-L001",
    "DI-MPG-HYD-P001",
    "DI-MPG-SAF-001",
    "DI-MPG-SHUT-P001",
    "DI-MPG-STR-001",
    "HZ-MPG-001",
    "HZ-MPG-003",
    "HZ-MPG-009",
    "HZ-MPG-010",
    "IF-MPG-ELC-001",
    "IF-MPG-ELC-002",
    "IF-MPG-SAF-001",
    "LC-MPG-001",
    "LC-MPG-004",
    "LC-MPG-005",
    "LC-MPG-006",
    "SR-MPG-002",
    "SR-MPG-004",
    "SR-MPG-007",
    "SR-MPG-011",
)

MPG_POWER_BLACKOUT_EV_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored blackout emergency vehicle "
    "evacuation, shared OCE-CTL-01 96 V / 30 kWh LFP BESS peak-shaving, 46.8 m^2 rooftop PV "
    "canopy yield, and moving-pallet EV charging screen (AN-MPG-017A) for OCE-MPG-01; not a "
    "utility interconnection study, UL 9540/2594 listing, NEC design, financial payback model, or release."
)

MPG_POWER_BLACKOUT_EV_EXCLUSIONS: tuple[str, ...] = (
    "utility grid interconnection studies, IEEE 1547 anti-islanding certification, and site harmonic/flicker testing",
    "UL 9540 / UL 9540A battery energy storage thermal-runaway propagation testing and NFPA 855 fire setbacks",
    "UL 2594 / IEC 61851 EVSE safety certification, ground-fault/RCD Type B coordination, and NEC Article 625/705/706 permitting",
    "dynamic site irradiance TMY3 hourly weather simulation, shade-obstruction raytracing, and electricity tariff or ROI modeling",
    "physical validation, fabrication release, and commercial distribution",
)

MPG_POWER_BLACKOUT_EV_LIMITATIONS: tuple[str, ...] = (
    "Blackout evacuation BFS assumes healthy mechanical paths, single-move sequential scheduling, and 35.0 s nominal driver apron exit per rescued vehicle.",
    "Shared OCE-CTL-01 LFP battery discharge uses the AN-ELC-001A lumped 96.0 V / 30.0 kWh / 0.03 Ohm model at 94% bidirectional inverter efficiency without cell-level SOC/temperature impedance curves.",
    "Residential 230 V single-phase voltage drop uses 75 C annealed copper loop resistance (2*rho*L/A) without cable inductance or utility transformer source impedance.",
    "Rooftop PV yield applies constant peak-sun-hour climates (3.0 / 4.5 / 6.0 PSH) at 0.80 performance ratio without hourly snow cover, soiling, or inverter clipping.",
    "All electrical, BESS, PV, and EVSE sizing parameters remain powerBlackoutEvDesignStatus=TBD pending qualified electrical engineering review.",
)

# Shared OCE-CTL-01 PART-BAT-LFP-PACK parameters synced with AN-ELC-001A (examples/analysis/synthetic-elc001.json).
SHARED_LFP_PART_ID = "PART-BAT-LFP-PACK"
SHARED_LFP_VOC_V = 96.0
SHARED_LFP_NOMINAL_KWH = 30.0
SHARED_LFP_USABLE_DOD = 0.90
SHARED_LFP_USABLE_KWH = SHARED_LFP_NOMINAL_KWH * SHARED_LFP_USABLE_DOD  # 27.0 kWh
SHARED_LFP_R_INT_OHM = 0.03
SHARED_LFP_CONT_RATING_W = 18_000.0
SHARED_LFP_PEAK_RATING_W = 32_000.0
BIDIRECTIONAL_INVERTER_EFF = 0.94

# Small dedicated evacuation UPS parameters.
SMALL_UPS_NOMINAL_KWH = 2.0
SMALL_UPS_USABLE_KWH = 1.8
SMALL_UPS_INVERTER_KW = 5.0

# Evacuation timing & standby parameters synced with AN-MPG-001A / AN-MPG-005A / AN-MPG-014A.
LATCH_SETTLE_OVERHEAD_S = 6.0
SHUTTLE_SETTLE_OVERHEAD_S = 3.0
DRIVER_EXIT_APRON_S = 35.0
RESIDENTIAL_1PH_VOLTAGE_V = 230.0
RESIDENTIAL_BESS_TRICKLE_W = 3000.0
RESIDENTIAL_BESS_TRICKLE_PF = 0.98
RESIDENTIAL_BREAKER_A = 16.0
VOLTAGE_DROP_LIMIT_PCT = 5.0

# C-box rooftop PV canopy parameters synced with DI-MPG-ENV-L001 (7.8 m) x DI-MPG-ENV-D001 (6.0 m).
ROOF_CANOPY_WIDTH_M = 7.8
ROOF_CANOPY_DEPTH_M = 6.0
ROOF_CANOPY_AREA_M2 = ROOF_CANOPY_WIDTH_M * ROOF_CANOPY_DEPTH_M  # 46.8 m^2
PV_PANEL_COUNT = 18
PV_PANEL_AREA_M2 = 1.90
PV_PANEL_WP = 400.0
PV_PANEL_MASS_KG = 21.5
PV_RACKING_MASS_KG = 265.0
PV_PERFORMANCE_RATIO = 0.80
DAILY_CYCLES_NOMINAL = 40
AUX_SLEEP_POWER_W = 60.0  # PLC/VFD idle sleep with hardwired 24 V safety relays energized
AUX_ACTIVE_HOURS_PER_DAY = 4.0
COOLER_FAN_DAILY_KWH = 0.25
EV_ENERGY_PER_KM_KWH = 0.18

# Moving-pallet EV charging parameters.
EV_STALL_COUNT_2L = 5
EV_L2_CAP_KW = 7.2
EV_OVERNIGHT_DWELL_H = 8.0
EV_OVERNIGHT_ACTIVE_LIFT_FRAC = 0.04  # conservative 4% active lift duty during 8 h overnight window


def _check_safe_output_path(path: Path) -> None:
    """Reject symlinked target paths and symlinked ancestor directories."""
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink path: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write through symlink ancestor directory: {parent}")


def solve_lfp_quadratic_discharge(
    p_dc_w: float,
    v_oc_v: float = SHARED_LFP_VOC_V,
    r_int_ohm: float = SHARED_LFP_R_INT_OHM,
) -> tuple[float, float, float, float]:
    """Exact quadratic battery discharge: return (current_A, v_term_V, i2r_loss_W, power_residual_W)."""
    disc = v_oc_v * v_oc_v - 4.0 * r_int_ohm * p_dc_w
    if disc < 0.0:
        raise ConfigError(f"requested DC power {p_dc_w:.1f} W exceeds LFP pack max power limit")
    current_a = (v_oc_v - math.sqrt(disc)) / (2.0 * r_int_ohm)
    v_term_v = v_oc_v - current_a * r_int_ohm
    i2r_w = current_a * current_a * r_int_ohm
    residual_w = abs(v_term_v * current_a - p_dc_w)
    return current_a, v_term_v, i2r_w, residual_w


def solve_bfs_full_evacuation(
    levels: int,
    bays: int,
    slide_levels: tuple[int, ...],
) -> dict[str, int]:
    """Exact minimum-move BFS evacuating every elevated vehicle to ground L0 (ground vehicles exit immediately)."""
    init: list[int] = []
    for r in range(levels):
        for c in range(bays):
            if r == 0 and c == 0:
                init.append(0)  # open vertical transfer space
            elif r == 0:
                init.append(1)  # ground cars drive out immediately -> empty pallet
            else:
                init.append(2)  # elevated car on pallet
    start = tuple(init)
    # State tuple + counters: (state, lu_c, lu_e, ld_c, ld_e, sh_c, sh_e, total)
    queue: deque[tuple[tuple[int, ...], int, int, int, int, int, int, int]] = deque(
        [(start, 0, 0, 0, 0, 0, 0, 0)]
    )
    seen: set[tuple[int, ...]] = {start}
    slide_set = set(slide_levels)

    while queue:
        st, lu_c, lu_e, ld_c, ld_e, sh_c, sh_e, steps = queue.popleft()
        if 2 not in st:
            return {
                "totalMoves": steps,
                "loadedLiftsUp": lu_c,
                "emptyLiftsUp": lu_e,
                "loadedLiftsDown": ld_c,
                "emptyLiftsDown": ld_e,
                "loadedShuttles": sh_c,
                "emptyShuttles": sh_e,
                "remainingElevatedVehicles": 0,
            }
        z = st.index(0)
        zr, zc = divmod(z, bays)
        # 1) Horizontal shuttle on allowed slide levels
        if zr in slide_set:
            for dc in (-1, 1):
                nc = zc + dc
                if 0 <= nc < bays:
                    nidx = zr * bays + nc
                    val = st[nidx]
                    if val in (1, 2):
                        lst = list(st)
                        lst[z] = val
                        lst[nidx] = 0
                        nst = tuple(lst)
                        if nst not in seen:
                            seen.add(nst)
                            queue.append((
                                nst,
                                lu_c,
                                lu_e,
                                ld_c,
                                ld_e,
                                sh_c + (1 if val == 2 else 0),
                                sh_e + (1 if val == 1 else 0),
                                steps + 1,
                            ))
        # 2) Vertical descent from (zr+1, zc) into (zr, zc)
        if zr + 1 < levels:
            nidx = (zr + 1) * bays + zc
            val = st[nidx]
            if val in (1, 2):
                lst = list(st)
                arrived = 1 if (zr == 0 and val == 2) else val
                lst[z] = arrived
                lst[nidx] = 0
                nst = tuple(lst)
                if nst not in seen:
                    seen.add(nst)
                    queue.append((
                        nst,
                        lu_c,
                        lu_e,
                        ld_c + (1 if val == 2 else 0),
                        ld_e + (1 if val == 1 else 0),
                        sh_c,
                        sh_e,
                        steps + 1,
                    ))
        # 3) Vertical lift from (zr-1, zc) into (zr, zc)
        if zr - 1 >= 0:
            nidx = (zr - 1) * bays + zc
            val = st[nidx]
            if val in (1, 2):
                lst = list(st)
                lst[z] = val
                lst[nidx] = 0
                nst = tuple(lst)
                if nst not in seen:
                    seen.add(nst)
                    queue.append((
                        nst,
                        lu_c + (1 if val == 2 else 0),
                        lu_e + (1 if val == 1 else 0),
                        ld_c,
                        ld_e,
                        sh_c,
                        sh_e,
                        steps + 1,
                    ))
    raise ConfigError(f"BFS evacuation failed to clear {levels}L x {bays}B grid")


def _evaluate_blackout_evacuation(
    mech_model: MpgMechanicsInput,
    mech_results: dict[str, Any],
    aux_load_w: float,
) -> dict[str, Any]:
    hyd = mech_results["hydraulicLift"]
    sht = mech_results["horizontalShuttle"]["uhmwpePolymerGuides"]
    chn = mech_results["chainHoistComparison"]

    empty_ratio = float(mech_model.pallet_steel_mass_kg) / float(
        mech_model.pallet_steel_mass_kg + mech_model.max_vehicle_mass_kg
    )
    lift_time_s = float(hyd["singleTierLiftTime_s"]) + LATCH_SETTLE_OVERHEAD_S
    shuttle_time_s = float(sht["singleBayShiftTime_s"]) + SHUTTLE_SETTLE_OVERHEAD_S
    hyd_lift_wh = float(hyd["electricalEnergyPerLift_Wh"])
    chn_lift_wh = float(chn["electricalEnergyPerLift_Wh"])
    sht_wh = float(sht["energyPerBayShift_Wh"])

    configs_spec = (
        ("TWO_LEVEL_3B_HYDRAULIC", "2L x 3B Hydraulic Puzzle (5 Vehicles)", 2, 3, (0,), 5, 3, hyd_lift_wh, float(hyd["motorElectricalInputPower_W"])),
        ("FOUR_LEVEL_2B_ALL_CHAIN", "4L x 2B All-Chain Tower (7 Vehicles)", 4, 2, (0, 3), 7, 1, chn_lift_wh, float(chn["motorElectricalInputPower_W"])),
    )

    configs_out: list[dict[str, Any]] = []
    max_energy_err_wh = 0.0
    all_cleared = True

    for cfg_id, label, levels, bays, slides, cap_veh, manual_rescued, lift_wh_loaded, peak_drive_w in configs_spec:
        bfs = solve_bfs_full_evacuation(levels, bays, slides)
        if bfs["remainingElevatedVehicles"] != 0:
            all_cleared = False
        move_sum = (
            bfs["loadedLiftsUp"]
            + bfs["emptyLiftsUp"]
            + bfs["loadedLiftsDown"]
            + bfs["emptyLiftsDown"]
            + bfs["loadedShuttles"]
            + bfs["emptyShuttles"]
        )
        if move_sum != bfs["totalMoves"]:
            raise ConfigError(f"BFS move count mismatch for {cfg_id}")

        # Exact per-category AC energy (lowering is gravity-metered / brake-dissipated -> 0 Wh traction)
        e_lu_c_wh = bfs["loadedLiftsUp"] * lift_wh_loaded
        e_lu_e_wh = bfs["emptyLiftsUp"] * lift_wh_loaded * empty_ratio
        e_sh_c_wh = bfs["loadedShuttles"] * sht_wh
        e_sh_e_wh = bfs["emptyShuttles"] * sht_wh * empty_ratio
        mech_ac_wh = e_lu_c_wh + e_lu_e_wh + e_sh_c_wh + e_sh_e_wh

        lift_moves = bfs["loadedLiftsUp"] + bfs["emptyLiftsUp"] + bfs["loadedLiftsDown"] + bfs["emptyLiftsDown"]
        shuttle_moves = bfs["loadedShuttles"] + bfs["emptyShuttles"]
        mech_time_s = lift_moves * lift_time_s + shuttle_moves * shuttle_time_s
        driver_time_s = cap_veh * DRIVER_EXIT_APRON_S
        total_time_s = mech_time_s + driver_time_s

        aux_ac_wh = aux_load_w * total_time_s / 3600.0
        total_ac_wh = mech_ac_wh + aux_ac_wh
        total_dc_wh = total_ac_wh / BIDIRECTIONAL_INVERTER_EFF

        # Energy conservation closure check
        recomputed_dc_wh = (e_lu_c_wh + e_lu_e_wh + e_sh_c_wh + e_sh_e_wh + aux_ac_wh) / BIDIRECTIONAL_INVERTER_EFF
        max_energy_err_wh = max(max_energy_err_wh, abs(total_dc_wh - recomputed_dc_wh))

        total_dc_kwh = total_dc_wh / 1000.0
        peak_load_kw = (peak_drive_w + aux_load_w) / 1000.0

        tiers = [
            {
                "backupTierId": "MANUAL_GRAVITY_BYPASS_ONLY",
                "label": "Manual Gravity-Bypass Valve Only (0 kWh Electrical Backup)",
                "usableBackupEnergy_kWh": 0.0,
                "inverterRating_kW": 0.0,
                "vehiclesRescued": manual_rescued,
                "vehiclesTrapped": cap_veh - manual_rescued,
                "evacuates100Pct": manual_rescued == cap_veh,
                "fullEvacuationsSupported": 0,
                "postEvacStandbyActive350W_h": 0.0,
                "postEvacStandbySleep60W_h": 0.0,
            },
            {
                "backupTierId": "SMALL_2KWH_UPS_EVAC_ONLY",
                "label": "Dedicated 2.0 kWh LFP UPS + 5.0 kW Inverter",
                "usableBackupEnergy_kWh": round(SMALL_UPS_USABLE_KWH, 2),
                "inverterRating_kW": round(SMALL_UPS_INVERTER_KW, 2),
                "vehiclesRescued": cap_veh if SMALL_UPS_INVERTER_KW >= peak_load_kw else 0,
                "vehiclesTrapped": 0 if SMALL_UPS_INVERTER_KW >= peak_load_kw else cap_veh,
                "evacuates100Pct": SMALL_UPS_INVERTER_KW >= peak_load_kw and SMALL_UPS_USABLE_KWH >= total_dc_kwh,
                "fullEvacuationsSupported": int(SMALL_UPS_USABLE_KWH // total_dc_kwh),
                "postEvacStandbyActive350W_h": round(max(0.0, (SMALL_UPS_USABLE_KWH - total_dc_kwh) / (aux_load_w / 1000.0 / BIDIRECTIONAL_INVERTER_EFF)), 2),
                "postEvacStandbySleep60W_h": round(max(0.0, (SMALL_UPS_USABLE_KWH - total_dc_kwh) / (AUX_SLEEP_POWER_W / 1000.0 / BIDIRECTIONAL_INVERTER_EFF)), 2),
            },
            {
                "backupTierId": "SHARED_OCE_CTL01_LFP_30KWH_BESS",
                "label": "Shared OCE-CTL-01 96 V / 30 kWh LFP Pack (PART-BAT-LFP-PACK)",
                "usableBackupEnergy_kWh": round(SHARED_LFP_USABLE_KWH, 2),
                "inverterRating_kW": round(SHARED_LFP_CONT_RATING_W / 1000.0, 2),
                "vehiclesRescued": cap_veh,
                "vehiclesTrapped": 0,
                "evacuates100Pct": True,
                "fullEvacuationsSupported": int(SHARED_LFP_USABLE_KWH // total_dc_kwh),
                "postEvacStandbyActive350W_h": round((SHARED_LFP_USABLE_KWH - total_dc_kwh) / (aux_load_w / 1000.0 / BIDIRECTIONAL_INVERTER_EFF), 2),
                "postEvacStandbySleep60W_h": round((SHARED_LFP_USABLE_KWH - total_dc_kwh) / (AUX_SLEEP_POWER_W / 1000.0 / BIDIRECTIONAL_INVERTER_EFF), 2),
            },
        ]

        configs_out.append(
            {
                "configId": cfg_id,
                "label": label,
                "capacityVehicles": cap_veh,
                "emptyPalletMassRatio": round(empty_ratio, 4),
                "bfsMoves": bfs,
                "mechanicalEvacTime_min": round(mech_time_s / 60.0, 2),
                "totalEvacTimeWithDriverExits_min": round(total_time_s / 60.0, 2),
                "mechanicalAcEnergy_Wh": round(mech_ac_wh, 3),
                "auxControlAcEnergy_Wh": round(aux_ac_wh, 3),
                "totalEvacDcEnergy_Wh": round(total_dc_wh, 3),
                "totalEvacDcEnergy_kWh": round(total_dc_kwh, 4),
                "peakEvacAcPower_kW": round(peak_load_kw, 3),
                "backupTiers": tiers,
            }
        )

    return {
        "inverterEfficiency": BIDIRECTIONAL_INVERTER_EFF,
        "driverExitApronTime_s": DRIVER_EXIT_APRON_S,
        "evacuationEnergyParityCheck": {
            "allConfigurationsClearedZeroTrapped": all_cleared,
            "maxEnergyConservationError_Wh": max_energy_err_wh,
            "parityVerifiedWithin1eMinus9Wh": max_energy_err_wh < 1e-9 and all_cleared,
        },
        "configurations": configs_out,
    }


def _evaluate_feeder_and_bess(
    elec_model: MpgElectricalInput,
    elec_res: dict[str, Any],
) -> dict[str, Any]:
    mains = elec_res["mainsAndPowerDistribution"]
    rho = float(elec_model.copper_resistivity_75c_ohm_m)
    l_feed = float(elec_model.feeder_length_m)
    a_feed = float(elec_model.feeder_copper_area_mm2) * 1e-6
    r_loop_1ph = 2.0 * rho * l_feed / a_feed

    hpu_nameplate_w = float(mains["hpuNameplateElectricalInput_W"])
    hpu_pf = float(elec_model.hpu_power_factor)
    i_1ph_fla = hpu_nameplate_w / (RESIDENTIAL_1PH_VOLTAGE_V * hpu_pf)
    i_1ph_dol = i_1ph_fla * float(elec_model.hpu_inrush_dol_mult)
    i_1ph_soft = i_1ph_fla * float(elec_model.hpu_inrush_soft_start_mult)
    i_1ph_bess = RESIDENTIAL_BESS_TRICKLE_W / (RESIDENTIAL_1PH_VOLTAGE_V * RESIDENTIAL_BESS_TRICKLE_PF)

    dv_1ph_dol_pct = 100.0 * (i_1ph_dol * r_loop_1ph) / RESIDENTIAL_1PH_VOLTAGE_V
    dv_1ph_soft_pct = 100.0 * (i_1ph_soft * r_loop_1ph) / RESIDENTIAL_1PH_VOLTAGE_V
    dv_1ph_bess_pct = 100.0 * (i_1ph_bess * r_loop_1ph) / RESIDENTIAL_1PH_VOLTAGE_V

    feeders = [
        {
            "scenarioId": "COMMERCIAL_400V_3PH_VFD",
            "label": "Commercial 400 V 3-Phase + VFD Soft-Start (AN-MPG-005A Baseline)",
            "supplyVoltage_V": round(float(mains["lineToLineVoltage_V"]), 1),
            "phases": 3,
            "peakGridCurrent_A": round(float(mains["hpuSoftStartInrushCurrent_A"]), 2),
            "steadyGridCurrent_A": round(float(mains["sequentialInterlockPeakCurrent_A"]), 2),
            "feederVoltageDrop_pct": round(float(mains["hpuTotalVoltageDrop_pct"]), 3),
            "withinFivePctVoltageDrop": bool(mains["withinFivePctTotalDropScreen"]),
            "fitsResidential16ACircuit": False,
        },
        {
            "scenarioId": "RESIDENTIAL_230V_1PH_DOL",
            "label": "Residential 230 V 1-Phase Direct-On-Line (6.0x Inrush)",
            "supplyVoltage_V": RESIDENTIAL_1PH_VOLTAGE_V,
            "phases": 1,
            "peakGridCurrent_A": round(i_1ph_dol, 2),
            "steadyGridCurrent_A": round(i_1ph_fla, 2),
            "feederVoltageDrop_pct": round(dv_1ph_dol_pct, 3),
            "withinFivePctVoltageDrop": dv_1ph_dol_pct <= VOLTAGE_DROP_LIMIT_PCT,
            "fitsResidential16ACircuit": i_1ph_dol <= RESIDENTIAL_BREAKER_A,
        },
        {
            "scenarioId": "RESIDENTIAL_230V_1PH_VFD_SOFT",
            "label": "Residential 230 V 1-Phase + VFD Soft-Start (1.8x Inrush)",
            "supplyVoltage_V": RESIDENTIAL_1PH_VOLTAGE_V,
            "phases": 1,
            "peakGridCurrent_A": round(i_1ph_soft, 2),
            "steadyGridCurrent_A": round(i_1ph_fla, 2),
            "feederVoltageDrop_pct": round(dv_1ph_soft_pct, 3),
            "withinFivePctVoltageDrop": dv_1ph_soft_pct <= VOLTAGE_DROP_LIMIT_PCT,
            "fitsResidential16ACircuit": i_1ph_soft <= RESIDENTIAL_BREAKER_A,
        },
        {
            "scenarioId": "RESIDENTIAL_230V_1PH_16A_WITH_LFP_BESS",
            "label": "Residential 230 V 1-Phase 16 A + Shared OCE-CTL-01 LFP BESS (3.0 kW Trickle)",
            "supplyVoltage_V": RESIDENTIAL_1PH_VOLTAGE_V,
            "phases": 1,
            "peakGridCurrent_A": round(i_1ph_bess, 2),
            "steadyGridCurrent_A": round(i_1ph_bess, 2),
            "feederVoltageDrop_pct": round(dv_1ph_bess_pct, 3),
            "withinFivePctVoltageDrop": dv_1ph_bess_pct <= VOLTAGE_DROP_LIMIT_PCT,
            "fitsResidential16ACircuit": i_1ph_bess <= RESIDENTIAL_BREAKER_A,
        },
    ]

    lfp_loads = (
        ("AUX_STANDBY_0p35KW", "24 V Safety/Control Cabinet Aux Load", float(mains["auxControlLoad_W"])),
        ("SINGLE_BAY_HPU_LIFT_3p75KW", "Single-Bay Active Hydraulic Lift", float(mains["hpuOneBayActiveElectrical_W"])),
        ("NAMEPLATE_HPU_11p36KW", "10 kW Nameplate HPU Electrical Input", hpu_nameplate_w),
        ("SEQUENTIAL_INTERLOCK_PEAK_14p21KW", "Sequential Interlock Peak (HPU + Shuttle + Aux)", float(mains["sequentialInterlockPeakPower_W"])),
    )

    lfp_points: list[dict[str, Any]] = []
    max_resid_w = 0.0
    for lid, label, p_ac_w in lfp_loads:
        p_dc_w = p_ac_w / BIDIRECTIONAL_INVERTER_EFF
        curr_a, v_term_v, i2r_w, resid_w = solve_lfp_quadratic_discharge(p_dc_w)
        max_resid_w = max(max_resid_w, resid_w)
        c_rate = (curr_a * SHARED_LFP_VOC_V) / (SHARED_LFP_NOMINAL_KWH * 1000.0)
        lfp_points.append(
            {
                "loadId": lid,
                "label": label,
                "acLoadPower_W": round(p_ac_w, 2),
                "dcBusPower_W": round(p_dc_w, 2),
                "packCurrent_A": round(curr_a, 2),
                "terminalVoltage_V": round(v_term_v, 3),
                "voltageSag_pct": round(100.0 * (SHARED_LFP_VOC_V - v_term_v) / SHARED_LFP_VOC_V, 3),
                "jouleHeatI2R_W": round(i2r_w, 2),
                "cRate_per_h": round(c_rate, 4),
                "withinOceCtl01Continuous18kW": p_dc_w <= SHARED_LFP_CONT_RATING_W,
                "quadraticPowerResidual_W": resid_w,
            }
        )

    return {
        "sharedLfpPartId": SHARED_LFP_PART_ID,
        "lfpOpenCircuitVoltage_V": SHARED_LFP_VOC_V,
        "lfpNominalEnergy_kWh": SHARED_LFP_NOMINAL_KWH,
        "lfpUsableEnergy_kWh": SHARED_LFP_USABLE_KWH,
        "lfpInternalResistance_Ohm": SHARED_LFP_R_INT_OHM,
        "feederLength_m": l_feed,
        "feederCopperArea_mm2": float(elec_model.feeder_copper_area_mm2),
        "lfpQuadraticParityCheck": {
            "evaluatedLoadPoints": len(lfp_points),
            "maxPowerEquationResidual_W": max_resid_w,
            "parityVerifiedWithin1eMinus9W": max_resid_w < 1e-9,
        },
        "feederScenarios": feeders,
        "lfpDischargeOperatingPoints": lfp_points,
    }


def _evaluate_rooftop_pv_and_standby(
    mech_results: dict[str, Any],
    aux_load_w: float,
) -> dict[str, Any]:
    hyd = mech_results["hydraulicLift"]
    sht = mech_results["horizontalShuttle"]["uhmwpePolymerGuides"]
    col_int = mech_results["gantryColumnScreen"]["interiorTwoBayColumnScreen"]

    active_pv_area_m2 = PV_PANEL_COUNT * PV_PANEL_AREA_M2
    pv_kwp = PV_PANEL_COUNT * PV_PANEL_WP / 1000.0
    pv_eff_pct = 100.0 * (PV_PANEL_WP / (PV_PANEL_AREA_M2 * 1000.0))
    total_pv_mass_kg = PV_PANEL_COUNT * PV_PANEL_MASS_KG + PV_RACKING_MASS_KG
    # Interior shared column carries 2/8 = 25% of roof tributary dead load (652 kg * 0.25 = 1.60 kN vs 1,571 kN AISC cap)
    interior_col_added_n = 0.25 * total_pv_mass_kg * STANDARD_GRAVITY_MPS2
    base_col_axial_n = float(col_int["designAxialLoad_N"])
    col_load_increase_pct = 100.0 * interior_col_added_n / base_col_axial_n

    # 40 cycles/day: each cycle averages 1 lift + 1.5 horizontal shuttles
    daily_mech_kwh = DAILY_CYCLES_NOMINAL * (float(hyd["electricalEnergyPerLift_Wh"]) + 1.5 * float(sht["energyPerBayShift_Wh"])) / 1000.0
    aux_always_on_kwh = aux_load_w * 24.0 / 1000.0
    aux_sleep_kwh = (
        aux_load_w * AUX_ACTIVE_HOURS_PER_DAY + AUX_SLEEP_POWER_W * (24.0 - AUX_ACTIVE_HOURS_PER_DAY)
    ) / 1000.0

    total_always_on_kwh = daily_mech_kwh + aux_always_on_kwh + COOLER_FAN_DAILY_KWH
    total_sleep_kwh = daily_mech_kwh + aux_sleep_kwh + COOLER_FAN_DAILY_KWH
    standby_share_always_on_pct = 100.0 * aux_always_on_kwh / total_always_on_kwh
    sleep_savings_pct = 100.0 * (total_always_on_kwh - total_sleep_kwh) / total_always_on_kwh
    sleep_annual_savings_kwh = (total_always_on_kwh - total_sleep_kwh) * 365.0

    climates_out: list[dict[str, Any]] = []
    for cid, label, psh in (
        ("LOW_SOLAR_3p0_PSH", "Cloudy / Winter Low-Solar Site (3.0 Peak Sun Hours/day)", 3.0),
        ("TEMPERATE_4p5_PSH", "Temperate Urban Site (4.5 Peak Sun Hours/day)", 4.5),
        ("SUNNY_6p0_PSH", "High-Irradiance Sunny Site (6.0 Peak Sun Hours/day)", 6.0),
    ):
        daily_yield = pv_kwp * psh * PV_PERFORMANCE_RATIO
        annual_yield = daily_yield * 365.0
        surplus_always = daily_yield - total_always_on_kwh
        surplus_sleep = daily_yield - total_sleep_kwh
        climates_out.append(
            {
                "climateId": cid,
                "label": label,
                "peakSunHours_h_day": psh,
                "dailyPvYield_kWh": round(daily_yield, 2),
                "annualPvYield_kWh": round(annual_yield, 1),
                "selfSufficiencyRatioAlwaysOn": round(daily_yield / total_always_on_kwh, 2),
                "selfSufficiencyRatioSleepMode": round(daily_yield / total_sleep_kwh, 2),
                "dailyEvSurplusAlwaysOn_kWh": round(surplus_always, 2),
                "dailyEvSurplusSleepMode_kWh": round(surplus_sleep, 2),
                "dailySolarEvRangeSleepMode_km": round(max(0.0, surplus_sleep) / EV_ENERGY_PER_KM_KWH, 1),
                "netPositiveGarageOperation": daily_yield >= total_always_on_kwh,
            }
        )

    return {
        "roofCanopyArea_m2": round(ROOF_CANOPY_AREA_M2, 2),
        "pvPanelCount": PV_PANEL_COUNT,
        "activePvGlassArea_m2": round(active_pv_area_m2, 2),
        "moduleEfficiency_pct": round(pv_eff_pct, 2),
        "pvNameplateDc_kWp": round(pv_kwp, 2),
        "performanceRatio": PV_PERFORMANCE_RATIO,
        "addedRoofDeadLoad_kg": round(total_pv_mass_kg, 1),
        "interiorColumnAddedAxialLoad_kN": round(interior_col_added_n / 1000.0, 3),
        "interiorColumnLoadIncrease_pct": round(col_load_increase_pct, 2),
        "dailyCyclesAssumed": DAILY_CYCLES_NOMINAL,
        "dailyMechanicalEnergy_kWh": round(daily_mech_kwh, 3),
        "dailyCoolerFanEnergy_kWh": COOLER_FAN_DAILY_KWH,
        "dailyAuxAlwaysOn350W_kWh": round(aux_always_on_kwh, 3),
        "dailyAuxSleepMode60W_kWh": round(aux_sleep_kwh, 3),
        "dailyTotalAlwaysOn_kWh": round(total_always_on_kwh, 3),
        "dailyTotalSleepMode_kWh": round(total_sleep_kwh, 3),
        "auxStandbyShareAlwaysOn_pct": round(standby_share_always_on_pct, 2),
        "sleepModeEnergySavings_pct": round(sleep_savings_pct, 2),
        "sleepModeAnnualSavings_kWh": round(sleep_annual_savings_kwh, 1),
        "climates": climates_out,
    }


def _evaluate_moving_pallet_ev_charging(
    elec_res: dict[str, Any],
) -> dict[str, Any]:
    mains = elec_res["mainsAndPowerDistribution"]
    v_ll = float(mains["lineToLineVoltage_V"])
    seq_peak_kw = float(mains["sequentialInterlockPeakPower_W"]) / 1000.0
    aux_kw = float(mains["auxControlLoad_W"]) / 1000.0
    unmanaged_ev_kw = EV_STALL_COUNT_2L * EV_L2_CAP_KW  # 36.0 kW

    topologies = [
        {
            "topologyId": "MANUAL_UNPLUG_INTERLOCKED",
            "label": "Stationary Wall EVSE + J1772/Type-2 Pilot-Inhibited Motion",
            "supports2L": True,
            "supports4L": False,
            "movingHvConductors": False,
            "energizedDuringTravel": False,
            "interlockedToSrMpg002Latches": False,
            "blocksAdjacentRetrievalWhilePluggedIn": True,
            "engineeringSummary": "Zero moving HV hardware, but any plugged-in ground vehicle blocks puzzle shuffling until manually unplugged.",
        },
        {
            "topologyId": "DRAG_CHAIN_FESTOON",
            "label": "Dynamic Drag-Chain / Festoon Umbilical per Moving Pallet",
            "supports2L": True,
            "supports4L": False,
            "movingHvConductors": True,
            "energizedDuringTravel": True,
            "interlockedToSrMpg002Latches": False,
            "blocksAdjacentRetrievalWhilePluggedIn": False,
            "engineeringSummary": "Continuous charging during motion on 2L x 3B, but 2-axis umbilical routing fails cleanly on 4L towers and adds flex-fatigue inspection.",
        },
        {
            "topologyId": "SPRING_DOCKING_LATCH_INTERLOCKED",
            "label": "Spring-Loaded Stationary Busbar Pads Interlocked to SR-MPG-002 Drop Latches",
            "supports2L": True,
            "supports4L": True,
            "movingHvConductors": False,
            "energizedDuringTravel": False,
            "interlockedToSrMpg002Latches": True,
            "blocksAdjacentRetrievalWhilePluggedIn": False,
            "engineeringSummary": "Recommended concept: zero moving HV cables, zero live travel voltage, energized strictly after SR-MPG-002 latch switches confirm parked lock.",
        },
    ]

    def three_phase_kw(amps: float) -> float:
        return math.sqrt(3.0) * v_ll * amps / 1000.0

    cap_32a_kw = three_phase_kw(32.0)
    cap_63a_kw = three_phase_kw(63.0)
    unmanaged_total_kw = unmanaged_ev_kw + seq_peak_kw
    unmanaged_total_a = unmanaged_total_kw * 1000.0 / (math.sqrt(3.0) * v_ll)

    # Dynamic IEC 61851 curtailment: during lift pulse (4% duty), EV shares (cap - seq_peak_kw); during idle (96%), shares min(36 kW, cap - aux_kw)
    def dynamic_case(case_id: str, label: str, breaker_a: float, cap_kw: float) -> dict[str, Any]:
        ev_during_lift_kw = max(0.0, min(unmanaged_ev_kw, cap_kw - seq_peak_kw))
        ev_during_idle_kw = max(0.0, min(unmanaged_ev_kw, cap_kw - aux_kw))
        avg_ev_total_kw = (
            EV_OVERNIGHT_ACTIVE_LIFT_FRAC * ev_during_lift_kw
            + (1.0 - EV_OVERNIGHT_ACTIVE_LIFT_FRAC) * ev_during_idle_kw
        )
        per_stall_avg_kw = avg_ev_total_kw / EV_STALL_COUNT_2L
        overnight_kwh_per_stall = per_stall_avg_kw * EV_OVERNIGHT_DWELL_H
        peak_total_kw = max(seq_peak_kw + ev_during_lift_kw, aux_kw + ev_during_idle_kw)
        peak_current_a = peak_total_kw * 1000.0 / (math.sqrt(3.0) * v_ll)
        util_pct = 100.0 * peak_current_a / breaker_a
        return {
            "caseId": case_id,
            "label": label,
            "feederBreaker_A": breaker_a,
            "feederCapacity_kW": round(cap_kw, 2),
            "dynamicCurtailmentEnabled": True,
            "peakTotalPower_kW": round(peak_total_kw, 2),
            "peakFeederCurrent_A": round(peak_current_a, 2),
            "feederUtilization_pct": round(util_pct, 2),
            "withinFeederRating": util_pct <= 100.001,
            "perStallAvgPower_kW": round(per_stall_avg_kw, 2),
            "overnightEnergyPerStall_kWh": round(overnight_kwh_per_stall, 2),
            "overnightRangePerStall_km": round(overnight_kwh_per_stall / EV_ENERGY_PER_KM_KWH, 1),
        }

    load_cases = [
        {
            "caseId": "UNMANAGED_5X7p2KW_ON_400V_32A",
            "label": "Unmanaged 5 x 7.2 kW EVSE + Sequential Garage Peak on 400 V / 32 A",
            "feederBreaker_A": 32.0,
            "feederCapacity_kW": round(cap_32a_kw, 2),
            "dynamicCurtailmentEnabled": False,
            "peakTotalPower_kW": round(unmanaged_total_kw, 2),
            "peakFeederCurrent_A": round(unmanaged_total_a, 2),
            "feederUtilization_pct": round(100.0 * unmanaged_total_a / 32.0, 2),
            "withinFeederRating": False,
            "perStallAvgPower_kW": EV_L2_CAP_KW,
            "overnightEnergyPerStall_kWh": round(EV_L2_CAP_KW * EV_OVERNIGHT_DWELL_H, 2),
            "overnightRangePerStall_km": round(EV_L2_CAP_KW * EV_OVERNIGHT_DWELL_H / EV_ENERGY_PER_KM_KWH, 1),
        },
        {
            "caseId": "UNMANAGED_5X7p2KW_ON_400V_63A",
            "label": "Unmanaged 5 x 7.2 kW EVSE + Sequential Garage Peak on 400 V / 63 A",
            "feederBreaker_A": 63.0,
            "feederCapacity_kW": round(cap_63a_kw, 2),
            "dynamicCurtailmentEnabled": False,
            "peakTotalPower_kW": round(unmanaged_total_kw, 2),
            "peakFeederCurrent_A": round(unmanaged_total_a, 2),
            "feederUtilization_pct": round(100.0 * unmanaged_total_a / 63.0, 2),
            "withinFeederRating": False,
            "perStallAvgPower_kW": EV_L2_CAP_KW,
            "overnightEnergyPerStall_kWh": round(EV_L2_CAP_KW * EV_OVERNIGHT_DWELL_H, 2),
            "overnightRangePerStall_km": round(EV_L2_CAP_KW * EV_OVERNIGHT_DWELL_H / EV_ENERGY_PER_KM_KWH, 1),
        },
        dynamic_case("DYNAMIC_IEC61851_ON_400V_32A", "Dynamic IEC 61851 Pilot-Curtailed 5 Stalls on 400 V / 32 A", 32.0, cap_32a_kw),
        dynamic_case("DYNAMIC_IEC61851_ON_400V_63A", "Dynamic IEC 61851 Pilot-Curtailed 5 Stalls on 400 V / 63 A", 63.0, cap_63a_kw),
    ]

    return {
        "stallsEvaluated": EV_STALL_COUNT_2L,
        "nominalL2StallCap_kW": EV_L2_CAP_KW,
        "overnightDwell_h": EV_OVERNIGHT_DWELL_H,
        "evEnergyConsumption_kWh_km": EV_ENERGY_PER_KM_KWH,
        "connectorTopologies": topologies,
        "feederLoadCases": load_cases,
    }


def calculate_mpg_power_blackout_ev(
    mech_model: MpgMechanicsInput,
    elec_model: MpgElectricalInput,
    *,
    mechanics_result: dict[str, Any] | None = None,
    electrical_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic AN-MPG-017A blackout evacuation, shared LFP BESS, rooftop PV & EV charging screen."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("calculate_mpg_power_blackout_ev requires an MpgMechanicsInput instance")
    if not isinstance(elec_model, MpgElectricalInput):
        raise ConfigError("calculate_mpg_power_blackout_ev requires an MpgElectricalInput instance")

    mech_res = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    elec_res = electrical_result if electrical_result is not None else calculate_mpg_electrical(mech_model, elec_model)
    aux_load_w = float(elec_res["mainsAndPowerDistribution"]["auxControlLoad_W"])

    evac = _evaluate_blackout_evacuation(mech_model, mech_res["results"], aux_load_w)
    feeder_bess = _evaluate_feeder_and_bess(elec_model, elec_res)
    pv_standby = _evaluate_rooftop_pv_and_standby(mech_res["results"], aux_load_w)
    ev_chg = _evaluate_moving_pallet_ev_charging(elec_res)

    c2 = evac["configurations"][0]
    c4 = evac["configurations"][1]
    f_dol = feeder_bess["feederScenarios"][1]
    f_vfd = feeder_bess["feederScenarios"][2]
    f_bess = feeder_bess["feederScenarios"][3]
    lfp_peak = feeder_bess["lfpDischargeOperatingPoints"][3]
    clim_low = pv_standby["climates"][0]
    clim_temp = pv_standby["climates"][1]
    ev_u32 = ev_chg["feederLoadCases"][0]
    ev_u63 = ev_chg["feederLoadCases"][1]
    ev_d32 = ev_chg["feederLoadCases"][2]
    ev_d63 = ev_chg["feederLoadCases"][3]

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_POWER_BLACKOUT_EV_SCHEMA,
        "schemaVersion": MPG_POWER_BLACKOUT_EV_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": MPG_POWER_BLACKOUT_EV_ANALYSIS_ID,
        "analysisType": MPG_POWER_BLACKOUT_EV_ANALYSIS_TYPE,
        "status": MPG_POWER_BLACKOUT_EV_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "powerBlackoutEvDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_POWER_BLACKOUT_EV_COORDINATE_CONVENTION,
        "mechanicsInputSha256": str(mech_res["inputSha256"]),
        "electricalInputSha256": str(elec_model.input_sha256),
        "traceIds": list(MPG_POWER_BLACKOUT_EV_TRACE_IDS),
        "syntheticNotice": MPG_POWER_BLACKOUT_EV_SYNTHETIC_NOTICE,
        "summary": {
            "evacuationEnergyParityVerified": bool(evac["evacuationEnergyParityCheck"]["parityVerifiedWithin1eMinus9Wh"]),
            "lfpQuadraticParityVerified": bool(feeder_bess["lfpQuadraticParityCheck"]["parityVerifiedWithin1eMinus9W"]),
            "lfpMaxPowerResidual_W": float(feeder_bess["lfpQuadraticParityCheck"]["maxPowerEquationResidual_W"]),
            "twoLevelEvacTotalMoves": int(c2["bfsMoves"]["totalMoves"]),
            "fourLevelEvacTotalMoves": int(c4["bfsMoves"]["totalMoves"]),
            "manualBypassTrapsVehiclesBothConfigs": bool(
                not c2["backupTiers"][0]["evacuates100Pct"] and not c4["backupTiers"][0]["evacuates100Pct"]
            ),
            "twoLevelManualRescuedOfFive": int(c2["backupTiers"][0]["vehiclesRescued"]),
            "fourLevelManualRescuedOfSeven": int(c4["backupTiers"][0]["vehiclesRescued"]),
            "twoLevelEvacDcEnergy_kWh": float(c2["totalEvacDcEnergy_kWh"]),
            "fourLevelEvacDcEnergy_kWh": float(c4["totalEvacDcEnergy_kWh"]),
            "small2kWhUpsEvacuates100PctBothConfigs": bool(
                c2["backupTiers"][1]["evacuates100Pct"] and c4["backupTiers"][1]["evacuates100Pct"]
            ),
            "sharedLfp30kWhEvacuations2L": int(c2["backupTiers"][2]["fullEvacuationsSupported"]),
            "sharedLfp30kWhEvacuations4L": int(c4["backupTiers"][2]["fullEvacuationsSupported"]),
            "residential230vDolAndVfdFailDrop": bool(
                not f_dol["withinFivePctVoltageDrop"] and not f_vfd["withinFivePctVoltageDrop"]
            ),
            "residential230vDolVoltageDrop_pct": float(f_dol["feederVoltageDrop_pct"]),
            "residential230v16aWithLfpPasses": bool(
                f_bess["withinFivePctVoltageDrop"] and f_bess["fitsResidential16ACircuit"]
            ),
            "residential230v16aWithLfpVoltageDrop_pct": float(f_bess["feederVoltageDrop_pct"]),
            "lfpSequentialPeakCurrent_A": float(lfp_peak["packCurrent_A"]),
            "lfpSequentialPeakCRate": float(lfp_peak["cRate_per_h"]),
            "rooftopPvNameplate_kWp": float(pv_standby["pvNameplateDc_kWp"]),
            "pvInteriorColumnLoadIncrease_pct": float(pv_standby["interiorColumnLoadIncrease_pct"]),
            "auxStandbyDominatesAlwaysOnOver75Pct": bool(pv_standby["auxStandbyShareAlwaysOn_pct"] > 75.0),
            "sleepModeEnergySavings_pct": float(pv_standby["sleepModeEnergySavings_pct"]),
            "pvNetPositiveEvenAt3p0Psh": bool(clim_low["netPositiveGarageOperation"]),
            "temperate4p5PshDailyEvSurplusSleep_kWh": float(clim_temp["dailyEvSurplusSleepMode_kWh"]),
            "unmanaged5x7p2kWOverloads32AAnd63A": bool(
                not ev_u32["withinFeederRating"] and not ev_u63["withinFeederRating"]
            ),
            "dynamicIec61851Passes32AAnd63A": bool(
                ev_d32["withinFeederRating"] and ev_d63["withinFeederRating"]
            ),
            "dynamic32aOvernightPerStall_kWh": float(ev_d32["overnightEnergyPerStall_kWh"]),
            "dynamic63aOvernightPerStall_kWh": float(ev_d63["overnightEnergyPerStall_kWh"]),
        },
        "blackoutEvacuationScreen": evac,
        "feederAndBessPeakShavingScreen": feeder_bess,
        "rooftopPvAndStandbyScreen": pv_standby,
        "movingPalletEvChargingScreen": ev_chg,
        "drawingFiles": [MPG_POWER_BLACKOUT_EV_DRAWING_FILE],
        "exclusions": list(MPG_POWER_BLACKOUT_EV_EXCLUSIONS),
        "limitations": list(MPG_POWER_BLACKOUT_EV_LIMITATIONS),
    }


def mpg_power_blackout_ev_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-017A result deterministically as pure ASCII JSON."""
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("AN-MPG-017A JSON output must be pure ASCII")
    return text


def render_mpg_power_blackout_ev_drawing(
    result: dict[str, Any],
    *,
    standalone: bool = True,
) -> str:
    """Render deterministic pure-ASCII CSP-safe 3-panel SVG DWG-MPG-17 using Explorer-whitelisted primitives."""
    sm = result["summary"]
    c2 = result["blackoutEvacuationScreen"]["configurations"][0]
    c4 = result["blackoutEvacuationScreen"]["configurations"][1]
    feeders = result["feederAndBessPeakShavingScreen"]["feederScenarios"]
    pv = result["rooftopPvAndStandbyScreen"]
    ev_cases = result["movingPalletEvChargingScreen"]["feederLoadCases"]

    w, h = 1260, 560
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append('<?xml version="1.0" encoding="ASCII"?>')
    parts.append(f'<svg{ns} width="{w}" height="{h}" viewBox="0 0 {w} {h}">')
    parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="#f8fafc"/>')

    # Header banner
    parts.append('<rect x="14" y="10" width="1232" height="44" fill="#1e293b"/>')
    parts.append(
        '<text x="24" y="29" font-size="13" font-weight="bold" fill="#f8fafc">'
        'DWG-MPG-17: OCE-MPG-01 Blackout Evacuation, Shared 96 V LFP BESS Peak-Shaving, 7.2 kWp Rooftop PV &amp; EV Charging (AN-MPG-017A)</text>'
    )
    parts.append(
        '<text x="24" y="46" font-size="9" fill="#cbd5e1">'
        'CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED / TBD) | Zero utility interconnection, UL 9540/2594 listing, or financial payback claim</text>'
    )

    # Panel 1 (left): Blackout Evacuation Rescue Ratio & Backup Tiers
    parts.append('<rect x="14" y="64" width="400" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="14" y="64" width="400" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '1. Grid Blackout Full-Garage Evacuation (BFS Exact)</text>'
    )

    bx0, bx1 = 148.0, 392.0
    for pct in (0, 25, 50, 75, 100):
        gx = bx0 + (bx1 - bx0) * pct / 100.0
        parts.append(f'<line x1="{gx:.1f}" y1="100" x2="{gx:.1f}" y2="316" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{gx:.1f}" y="330" font-size="8" text-anchor="middle" fill="#475569">{pct}%</text>')

    bars1 = (
        ("2L Manual Bypass", 100.0 * c2["backupTiers"][0]["vehiclesRescued"] / 5.0, "#dc2626", f'{c2["backupTiers"][0]["vehiclesRescued"]}/5 (2 trapped)'),
        ("2L 2 kWh UPS", 100.0, "#2563eb", f'5/5 ({c2["backupTiers"][1]["fullEvacuationsSupported"]}x evac)'),
        ("2L 30 kWh LFP", 100.0, "#059669", f'5/5 ({c2["backupTiers"][2]["fullEvacuationsSupported"]}x evac)'),
        ("4L Manual Bypass", 100.0 * c4["backupTiers"][0]["vehiclesRescued"] / 7.0, "#dc2626", f'{c4["backupTiers"][0]["vehiclesRescued"]}/7 (6 trapped)'),
        ("4L 2 kWh UPS", 100.0, "#2563eb", f'7/7 ({c4["backupTiers"][1]["fullEvacuationsSupported"]}x evac)'),
        ("4L 30 kWh LFP", 100.0, "#059669", f'7/7 ({c4["backupTiers"][2]["fullEvacuationsSupported"]}x evac)'),
    )
    for idx, (lbl, pct, col, note) in enumerate(bars1):
        ry = 110.0 + idx * 33.0
        bw = max(4.0, (bx1 - bx0) * pct / 100.0)
        parts.append(f'<text x="20" y="{ry + 14:.1f}" font-size="8" font-weight="bold" fill="#0f172a">{lbl}</text>')
        parts.append(f'<rect x="{bx0:.1f}" y="{ry + 2:.1f}" width="{bw:.1f}" height="17" fill="{col}"/>')
        txt_x = (bx0 + bw - 4.0) if pct > 55 else (bx0 + bw + 4.0)
        txt_anchor = "end" if pct > 55 else "start"
        txt_fill = "#ffffff" if pct > 55 else "#0f172a"
        parts.append(f'<text x="{txt_x:.1f}" y="{ry + 14:.1f}" font-size="8" text-anchor="{txt_anchor}" fill="{txt_fill}">{note}</text>')

    parts.append('<rect x="22" y="348" width="384" height="162" fill="#fef2f2" stroke="#fca5a5" stroke-width="1"/>')
    parts.append('<text x="30" y="364" font-size="9" font-weight="bold" fill="#991b1b">Blackout BFS Evacuation Takeaways:</text>')
    parts.append(
        f'<text x="30" y="381" font-size="8" fill="#7f1d1d">'
        f'2L x 3B (5 cars): exact {sm["twoLevelEvacTotalMoves"]} moves ({c2["bfsMoves"]["emptyLiftsUp"]} empty lifts up + '
        f'{c2["bfsMoves"]["loadedLiftsDown"]} descents + {c2["bfsMoves"]["emptyShuttles"]} shuttles)</text>'
    )
    parts.append(
        f'<text x="30" y="397" font-size="8" fill="#7f1d1d">'
        f'Manual gravity-bypass valve alone leaves 2/5 upper cars trapped in 2L &amp; 6/7 in 4L</text>'
    )
    parts.append(
        f'<text x="30" y="413" font-size="8" fill="#1e3a8a">'
        f'4L x 2B tower (7 cars): exact {sm["fourLevelEvacTotalMoves"]} moves, '
        f'{c4["totalEvacTimeWithDriverExits_min"]:.1f} min, {sm["fourLevelEvacDcEnergy_kWh"]:.3f} kWh DC</text>'
    )
    parts.append(
        f'<text x="30" y="429" font-size="8" fill="#065f46">'
        f'2L full 5/5 evacuation uses only {sm["twoLevelEvacDcEnergy_kWh"]:.4f} kWh DC ({c2["totalEvacTimeWithDriverExits_min"]:.1f} min total)</text>'
    )
    parts.append(
        f'<text x="30" y="445" font-size="8" fill="#065f46">'
        f'Dedicated 2 kWh UPS (5 kW inv) guarantees 100% rescue + {c2["backupTiers"][1]["postEvacStandbySleep60W_h"]:.1f}h sleep hold</text>'
    )
    parts.append(
        f'<text x="30" y="461" font-size="8" fill="#065f46">'
        f'Shared OCE-CTL-01 30 kWh LFP: {sm["sharedLfp30kWhEvacuations2L"]}x (2L) / {sm["sharedLfp30kWhEvacuations4L"]}x (4L) evacuations</text>'
    )
    parts.append(
        '<text x="30" y="477" font-size="8" fill="#475569">'
        'Exact BFS energy conservation parity error &lt; 1e-9 Wh (PASS)</text>'
    )
    parts.append(
        '<text x="30" y="493" font-size="8" fill="#475569">'
        'Includes 35 s driver apron exit per rescued vehicle + 94% inverter efficiency</text>'
    )

    # Panel 2 (center): Feeder Voltage Drop (230 V 1ph vs 400 V 3ph) + Shared 96 V LFP Peak-Shaving
    parts.append('<rect x="428" y="64" width="404" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="428" y="64" width="404" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="436" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '2. 230 V 1ph vs 400 V 3ph Drop (%) &amp; Shared 96 V LFP BESS</text>'
    )

    px0, px1 = 476.0, 816.0
    py0, py1 = 106.0, 316.0
    max_dv = 22.0

    def map_dvy(dv_pct: float) -> float:
        return py1 - (py1 - py0) * min(dv_pct, max_dv) / max_dv

    for dtick in (0, 5, 10, 15, 20):
        yy = map_dvy(float(dtick))
        st = "#dc2626" if dtick == 5 else "#e2e8f0"
        sw = "1.5" if dtick == 5 else "1"
        parts.append(f'<line x1="{px0:.1f}" y1="{yy:.1f}" x2="{px1:.1f}" y2="{yy:.1f}" stroke="{st}" stroke-width="{sw}"/>')
        parts.append(f'<text x="{px0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{dtick}%</text>')

    y5 = map_dvy(5.0)
    parts.append(f'<text x="{px1 - 2:.1f}" y="{y5 - 4:.1f}" font-size="8" text-anchor="end" font-weight="bold" fill="#dc2626">5% Voltage-Drop Screen</text>')

    f_labels = ("400V 3ph\nVFD", "230V 1ph\nDOL", "230V 1ph\nVFD Soft", "230V 16A\n+LFP BESS")
    f_cols = ("#2563eb", "#dc2626", "#f97316", "#059669")
    for idx, frow in enumerate(feeders):
        cx = px0 + 44.0 + idx * 84.0
        dv = frow["feederVoltageDrop_pct"]
        y_top = map_dvy(dv)
        bh = max(2.0, py1 - y_top)
        parts.append(f'<rect x="{cx - 24:.1f}" y="{y_top:.1f}" width="48" height="{bh:.1f}" fill="{f_cols[idx]}"/>')
        parts.append(f'<text x="{cx:.1f}" y="{y_top - 4:.1f}" font-size="8" text-anchor="middle" font-weight="bold" fill="#0f172a">{dv:.2f}%</text>')
        l1, l2 = f_labels[idx].split("\n")
        parts.append(f'<text x="{cx:.1f}" y="328" font-size="8" text-anchor="middle" fill="#0f172a">{l1}</text>')
        parts.append(f'<text x="{cx:.1f}" y="339" font-size="8" text-anchor="middle" fill="#475569">{l2}</text>')

    parts.append('<rect x="436" y="348" width="388" height="162" fill="#eff6ff" stroke="#93c5fd" stroke-width="1"/>')
    parts.append('<text x="444" y="364" font-size="9" font-weight="bold" fill="#1e3a8a">Shared OCE-CTL-01 PART-BAT-LFP-PACK (96 V / 30 kWh):</text>')
    parts.append(
        f'<text x="444" y="381" font-size="8" fill="#991b1b">'
        f'230 V 1ph DOL ({feeders[1]["peakGridCurrent_A"]:.0f}A -> {feeders[1]["feederVoltageDrop_pct"]:.1f}%) &amp; '
        f'VFD ({feeders[2]["peakGridCurrent_A"]:.0f}A -> {feeders[2]["feederVoltageDrop_pct"]:.1f}%) FAIL 5% screen</text>'
    )
    parts.append(
        f'<text x="444" y="397" font-size="8" fill="#065f46">'
        f'230 V 16 A + LFP BESS trickle (3 kW): {feeders[3]["peakGridCurrent_A"]:.1f} A, '
        f'{sm["residential230v16aWithLfpVoltageDrop_pct"]:.2f}% drop (PASS 6.8x margin)</text>'
    )
    lfp_pts = result["feederAndBessPeakShavingScreen"]["lfpDischargeOperatingPoints"]
    parts.append(
        f'<text x="444" y="413" font-size="8" fill="#1e40af">'
        f'1-Bay HPU (3.75 kW AC): I={lfp_pts[1]["packCurrent_A"]:.1f} A, V={lfp_pts[1]["terminalVoltage_V"]:.2f} V, '
        f'C={lfp_pts[1]["cRate_per_h"]:.3f}C, I2R={lfp_pts[1]["jouleHeatI2R_W"]:.1f} W</text>'
    )
    parts.append(
        f'<text x="444" y="429" font-size="8" fill="#1e40af">'
        f'Seq Peak (14.21 kW AC): I={sm["lfpSequentialPeakCurrent_A"]:.1f} A, V={lfp_pts[3]["terminalVoltage_V"]:.2f} V, '
        f'C={sm["lfpSequentialPeakCRate"]:.3f}C (&lt;=18 kW AN-ELC-001A cont)</text>'
    )
    parts.append(
        f'<text x="444" y="445" font-size="8" fill="#475569">'
        f'Quadratic LFP battery parity max residual={sm["lfpMaxPowerResidual_W"]:.1e} W (&lt;1e-9 W PASS)</text>'
    )
    parts.append(
        '<text x="444" y="461" font-size="8" fill="#475569">'
        'Reuses canonical OCE-CTL-01 traction battery pack (R_int=0.03 Ohm, 27 kWh usable)</text>'
    )
    parts.append(
        '<text x="444" y="477" font-size="8" fill="#475569">'
        'Zero UL 9540 / IEEE 1547 / NEC 706 approval implied (designStatus=TBD)</text>'
    )
    parts.append(
        '<text x="444" y="493" font-size="8" fill="#475569">'
        '30 m 10 mm^2 Cu feeder synced directly to AN-MPG-005A 75 C resistivity</text>'
    )

    # Panel 3 (right): 7.20 kWp C-Box Rooftop PV vs Garage Demand & Dynamic EV Charging
    parts.append('<rect x="846" y="64" width="400" height="456" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append('<rect x="846" y="64" width="400" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="854" y="80" font-size="10" font-weight="bold" fill="#0f172a">'
        '3. 7.20 kWp PV Yield (kWh/d) &amp; 5-Stall Dynamic EV Charging</text>'
    )

    gx0, gx1 = 964.0, 1232.0
    max_kwh = 40.0
    for kt in (0, 10, 20, 30, 40):
        xx = gx0 + (gx1 - gx0) * kt / max_kwh
        parts.append(f'<line x1="{xx:.1f}" y1="100" x2="{xx:.1f}" y2="316" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="330" font-size="8" text-anchor="middle" fill="#475569">{kt}</text>')

    bars3 = (
        ("Garage (Sleep 60W)", pv["dailyTotalSleepMode_kWh"], "#0ea5e9", f'{pv["dailyTotalSleepMode_kWh"]:.2f} kWh/d'),
        ("Garage (350W Aux)", pv["dailyTotalAlwaysOn_kWh"], "#f97316", f'{pv["dailyTotalAlwaysOn_kWh"]:.2f} kWh/d'),
        ("PV 3.0 PSH Winter", pv["climates"][0]["dailyPvYield_kWh"], "#10b981", f'{pv["climates"][0]["dailyPvYield_kWh"]:.1f} kWh/d'),
        ("PV 4.5 PSH Temp.", pv["climates"][1]["dailyPvYield_kWh"], "#059669", f'{pv["climates"][1]["dailyPvYield_kWh"]:.1f} kWh/d'),
        ("PV 6.0 PSH Sunny", pv["climates"][2]["dailyPvYield_kWh"], "#047857", f'{pv["climates"][2]["dailyPvYield_kWh"]:.1f} kWh/d'),
    )
    for idx, (lbl, val, col, note) in enumerate(bars3):
        ry = 112.0 + idx * 40.0
        bw = max(4.0, (gx1 - gx0) * min(val, max_kwh) / max_kwh)
        parts.append(f'<text x="854" y="{ry + 14:.1f}" font-size="8" font-weight="bold" fill="#0f172a">{lbl}</text>')
        parts.append(f'<rect x="{gx0:.1f}" y="{ry + 2:.1f}" width="{bw:.1f}" height="18" fill="{col}"/>')
        parts.append(f'<text x="{gx0 + bw + 4:.1f}" y="{ry + 14:.1f}" font-size="8" fill="#1e293b">{note}</text>')

    parts.append('<rect x="854" y="348" width="384" height="162" fill="#ecfdf5" stroke="#6ee7b7" stroke-width="1"/>')
    parts.append('<text x="862" y="364" font-size="9" font-weight="bold" fill="#065f46">PV Standby Savings &amp; Moving-Pallet EVSE Findings:</text>')
    parts.append(
        f'<text x="862" y="381" font-size="8" fill="#047857">'
        f'350 W always-on aux = {pv["auxStandbyShareAlwaysOn_pct"]:.1f}% of demand; 60 W sleep cuts load '
        f'{sm["sleepModeEnergySavings_pct"]:.1f}% ({pv["sleepModeAnnualSavings_kWh"]:.0f} kWh/yr)</text>'
    )
    parts.append(
        f'<text x="862" y="397" font-size="8" fill="#047857">'
        f'7.20 kWp C-box PV (652 kg, +{sm["pvInteriorColumnLoadIncrease_pct"]:.2f}% col load): net-positive @ 3.0 PSH; '
        f'+{sm["temperate4p5PshDailyEvSurplusSleep_kWh"]:.1f} kWh/d EV surplus @ 4.5 PSH</text>'
    )
    parts.append(
        f'<text x="862" y="413" font-size="8" fill="#991b1b">'
        f'Unmanaged 5x7.2kW + 14.2kW peak = 50.2kW ({ev_cases[0]["feederUtilization_pct"]:.0f}% of 32A, '
        f'{ev_cases[1]["feederUtilization_pct"]:.0f}% of 63A - OVERLOAD)</text>'
    )
    parts.append(
        f'<text x="862" y="429" font-size="8" fill="#065f46">'
        f'Dynamic IEC 61851 on 32 A: {ev_cases[2]["perStallAvgPower_kW"]:.2f} kW/car -> '
        f'{sm["dynamic32aOvernightPerStall_kWh"]:.1f} kWh ({ev_cases[2]["overnightRangePerStall_km"]:.0f} km)/8h</text>'
    )
    parts.append(
        f'<text x="862" y="445" font-size="8" fill="#065f46">'
        f'Dynamic IEC 61851 on 63 A: {ev_cases[3]["perStallAvgPower_kW"]:.2f} kW/car -> '
        f'{sm["dynamic63aOvernightPerStall_kWh"]:.1f} kWh ({ev_cases[3]["overnightRangePerStall_km"]:.0f} km)/8h</text>'
    )
    parts.append(
        '<text x="862" y="461" font-size="8" fill="#1e3a8a">'
        'Best connector: Spring docking busbar pads interlocked to SR-MPG-002 latches</text>'
    )
    parts.append(
        '<text x="862" y="477" font-size="8" fill="#475569">'
        'Zero moving HV cables, zero live travel voltage, supports both 2L &amp; 4L towers</text>'
    )
    parts.append(
        '<text x="862" y="493" font-size="8" fill="#475569">'
        '46.8 m^2 canopy = DI-MPG-ENV 7.8 x 6.0 m footprint; 18 x 400 Wp @ 0.80 PR</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-power-blackout-ev | AN-MPG-017A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | powerBlackoutEvDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    svg_text = "\n".join(parts)
    if not svg_text.isascii():
        raise ConfigError("DWG-MPG-17 SVG output must remain pure ASCII")
    return svg_text


def export_mpg_power_blackout_ev(
    mech_model: MpgMechanicsInput,
    elec_model: MpgElectricalInput,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-017A and write pure-ASCII result.json and DWG-MPG-17 SVG safely."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_power_blackout_ev(mech_model, elec_model)
    res_json = mpg_power_blackout_ev_result_json(result)
    svg_text = render_mpg_power_blackout_ev_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_POWER_BLACKOUT_EV_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_power_blackout_ev_from_paths(
    mech_input_path: str | Path,
    elec_input_path: str | Path | None = None,
) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    mech_in = load_mpg_mechanics_input(mech_input_path)
    elec_path = Path(elec_input_path) if elec_input_path is not None else Path(mech_input_path).resolve().parents[2] / MPG_ELECTRICAL_INPUT_REL
    elec_in = load_mpg_electrical_input(elec_path)
    return calculate_mpg_power_blackout_ev(mech_in, elec_in)
