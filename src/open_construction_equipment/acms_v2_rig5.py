# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib ACMS-V2 Rig 5: 1:1 Single-Room Closed Loop & Unbonded PT Seismic/Vault Proof Bay.

Rig 5 closes the end-to-end physical proof chain for ACMS-V2 (Stages 1 -> 4 -> 5) inside a
6.00 x 4.50 x 3.80 m 1:1 proof room (4.50 x 4.50 m outer dry-stacked 20 MPa hollow-core mineral
living room + 1.50 x 4.50 x 2.70 m integrated SPINE-2700 corridor with 3 active MEP bays, capped
by a 4.50 m span x 0.65 m rise x 0.25 m thick dry-stacked funicular compression vault):
  - Coupled 3-pier (3 x 1.50 m) unbonded recycled EAF 1,860 MPa PT rocking wall (central
    strands at d_p = 0.75 m, wall_h = 2.70 m, L_u = 2.90 m, initial f_p0 = 0.28 f_pu = 520.8 MPa)
    remaining strictly elastic through 2.50% MCE drift with bolted S235 O-connector shear fuses
    (self-centering ratio Lambda_c >= 1.50, residual drift <= 0.15%, zero tendon yield, zero sliding before rocking).
  - Dry-stacked funicular compression vault under ULS, asymmetric half-span live load (strictly
    middle-third zero tension), and MCE 0.40 g horizontal + 0.20 g vertical seismic inertia with
    horizontal recycled EAF springing tie-rods (SF_tie >= 2.0, geometric stability SF >= 1.50).
  - End-to-end 3-phase + fault_check verification: (1) local earth -> live room build,
    (2) progressive 0.25%-2.50% seismic drift + vault proof + >=98% dry disassembly recovery,
    (3) 6 seeded live-room MEP/fuse/glazing faults repaired autonomously without wall demolition,
    and (4) mandatory negative-falsification fault_check (PT overtension / zone conflict SAFE_HOLD).

All outputs remain ``AGENT_AUTHORED_UNREVIEWED`` and ``physicalValidationPerformed`` is always
``false``; bundled self-test records are synthetic analyzer test data, never physical evidence.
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

ACMS_V2_RIG5_SCHEMA = "open-construction-equipment/acms-v2-rig5/1"

RIG5_PHASES: tuple[str, ...] = ("room_build", "seismic_vault", "live_repair", "fault_check")
RIG5_GATE_NAMES: tuple[str, ...] = (
    "closedLoopBuildAndEnvelope",
    "unbondedPtSeismicSelfCentering",
    "funicularVaultAndTieIntegrity",
    "liveRoomAutonomousRepair",
    "nonDestructiveDryDisassembly",
    "zoneMutexAndPtFaultSafety",
)
RIG5_RECORD_FIELDS: tuple[str, ...] = (
    "phase",
    "run_id",
    "scenario_code",
    "replicate",
    "target_drift_pct",
    "peak_pt_stress_MPa",
    "residual_drift_pct",
    "toe_bearing_MPa",
    "vault_eccentricity_mm",
    "vault_tie_sf",
    "envelope_ach50",
    "repair_duration_s",
    "wall_demolition_events",
    "spill_mL",
    "residual_bus_V",
    "sscb_trip_us",
    "insulation_500V_MOhm",
    "pe_resistance_ohm",
    "proof_drop_kPa",
    "intact_block_recovery_pct",
    "safe_hold_triggered",
    "zone_collision_count",
)
RIG5_SYNTHETIC_PROVENANCE = "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
RIG5_USER_PROVENANCE = "USER_SUPPLIED_UNREVIEWED"

RIG5_PT_FPU_MPA = 1860.0
RIG5_PT_YIELD_MPA = 0.85 * RIG5_PT_FPU_MPA  # 1,581.0 MPa (0.85 f_pu elastic limit)
RIG5_PT_MODULUS_PA = 195.0e9
RIG5_STRAND_AREA_M2 = 140.0e-6  # 15.2 mm 7-wire ASTM A416 strand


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


def solve_rig5_room_mechanics(
    *,
    room_wall_length_m: float = 4.50,
    coupled_pier_count: int = 3,
    wall_height_m: float = 2.70,
    wall_thickness_m: float = 0.35,
    block_void_fraction: float = 0.35,
    block_ucs_pa: float = 20.0e6,
    block_density_kg_m3: float = 2200.0,
    unbonded_tendon_length_m: float = 2.90,
    strands_per_pier: int = 2,
    initial_prestress_ratio: float = 0.28,
    fuse_moment_per_pier_nm: float = 60000.0,
    toe_shoe_length_m: float = 0.25,
    max_mce_drift_pct: float = 2.50,
    dry_joint_mu: float = 0.55,
    base_dowel_shear_per_pier_n: float = 220000.0,
    vault_span_m: float = 4.50,
    vault_rise_m: float = 0.65,
    vault_thickness_m: float = 0.25,
    seismic_horiz_g: float = 0.40,
    seismic_vert_uplift_g: float = 0.20,
    tie_strand_spacing_m: float = 1.50,
) -> dict[str, Any]:
    """Solve coupled 3-pier unbonded PT seismic rocking wall + funicular vault mechanics for Rig 5."""
    room_wall_length_m = _finite(room_wall_length_m, "room_wall_length_m", positive=True)
    wall_height_m = _finite(wall_height_m, "wall_height_m", positive=True)
    wall_thickness_m = _finite(wall_thickness_m, "wall_thickness_m", positive=True)
    block_void_fraction = _finite(block_void_fraction, "block_void_fraction", non_negative=True)
    block_ucs_pa = _finite(block_ucs_pa, "block_ucs_pa", positive=True)
    block_density_kg_m3 = _finite(block_density_kg_m3, "block_density_kg_m3", positive=True)
    unbonded_tendon_length_m = _finite(unbonded_tendon_length_m, "unbonded_tendon_length_m", positive=True)
    initial_prestress_ratio = _finite(initial_prestress_ratio, "initial_prestress_ratio", positive=True)
    fuse_moment_per_pier_nm = _finite(fuse_moment_per_pier_nm, "fuse_moment_per_pier_nm", positive=True)
    toe_shoe_length_m = _finite(toe_shoe_length_m, "toe_shoe_length_m", positive=True)
    max_mce_drift_pct = _finite(max_mce_drift_pct, "max_mce_drift_pct", positive=True)
    dry_joint_mu = _finite(dry_joint_mu, "dry_joint_mu", positive=True)
    base_dowel_shear_per_pier_n = _finite(base_dowel_shear_per_pier_n, "base_dowel_shear_per_pier_n", non_negative=True)
    vault_span_m = _finite(vault_span_m, "vault_span_m", positive=True)
    vault_rise_m = _finite(vault_rise_m, "vault_rise_m", positive=True)
    vault_thickness_m = _finite(vault_thickness_m, "vault_thickness_m", positive=True)
    seismic_horiz_g = _finite(seismic_horiz_g, "seismic_horiz_g", non_negative=True)
    seismic_vert_uplift_g = _finite(seismic_vert_uplift_g, "seismic_vert_uplift_g", non_negative=True)
    tie_strand_spacing_m = _finite(tie_strand_spacing_m, "tie_strand_spacing_m", positive=True)

    if isinstance(coupled_pier_count, bool) or not isinstance(coupled_pier_count, int) or coupled_pier_count < 1:
        raise ConfigError("coupled_pier_count must be integer >= 1")
    if isinstance(strands_per_pier, bool) or not isinstance(strands_per_pier, int) or strands_per_pier < 1:
        raise ConfigError("strands_per_pier must be integer >= 1")
    if not (0.0 <= block_void_fraction < 0.70):
        raise ConfigError("block_void_fraction must be in [0.0, 0.70)")
    if not (0.10 <= initial_prestress_ratio <= 0.70):
        raise ConfigError("initial_prestress_ratio must be in [0.10, 0.70]")
    if max_mce_drift_pct > 6.0:
        raise ConfigError("max_mce_drift_pct must be <= 6.0%")
    if seismic_vert_uplift_g >= 0.80:
        raise ConfigError("seismic_vert_uplift_g must be < 0.80 g")

    g = STANDARD_GRAVITY_MPS2
    solid_ratio = 1.0 - block_void_fraction

    # 1. Funicular compression vault: ULS gravity + asymmetric half-span live + MCE seismic inertia
    vault_self_pa = vault_thickness_m * block_density_kg_m3 * g
    vault_services_burnish_pa = 2000.0  # 1,500 Pa services + 500 Pa 3 mm mineral burnish/insulation
    vault_dead_pa = vault_self_pa + vault_services_burnish_pa
    vault_live_pa = 2400.0
    vault_uls_pa = 1.2 * vault_dead_pa + 1.6 * vault_live_pa

    h_uls = vault_uls_pa * (vault_span_m**2) / (8.0 * vault_rise_m)
    v_uls = vault_uls_pa * vault_span_m / 2.0
    r_skew_uls = math.hypot(h_uls, v_uls)
    mean_stress_uls = r_skew_uls / vault_thickness_m

    w_half_live = vault_dead_pa + 0.5 * vault_live_pa
    h_half_live = w_half_live * (vault_span_m**2) / (8.0 * vault_rise_m)
    e_asym_m = vault_live_pa * (vault_span_m**2) / (64.0 * h_half_live)
    # Factored asymmetric live load (1.2D + 1.6L_half) governs ULS peak compression
    w_half_uls = 1.2 * vault_dead_pa + 0.5 * 1.6 * vault_live_pa
    h_half_uls = w_half_uls * (vault_span_m**2) / (8.0 * vault_rise_m)
    e_asym_uls_m = (1.6 * vault_live_pa) * (vault_span_m**2) / (64.0 * h_half_uls)
    kern_limit_m = vault_thickness_m / 6.0
    peak_uls_stress_pa = mean_stress_uls * (1.0 + 6.0 * e_asym_uls_m / vault_thickness_m)
    vault_comp_sf = block_ucs_pa / peak_uls_stress_pa

    # Exact closed-form parabolic seismic quarter-span moment under uniform horizontal inertia a_h * w_D
    # and simultaneous vertical uplift a_v * w_D: M_seis(L/4) = (1/8) * a_h * w_D * L * f
    w_seis_eff = (1.0 - seismic_vert_uplift_g) * vault_dead_pa
    h_seis_0 = w_seis_eff * (vault_span_m**2) / (8.0 * vault_rise_m)
    # Downward vertical seismic acceleration (1 + a_v) governs peak horizontal thrust on springing ties
    h_seis_down = (1.0 + seismic_vert_uplift_g) * vault_dead_pa * (vault_span_m**2) / (8.0 * vault_rise_m)
    f_h_vault = seismic_horiz_g * vault_dead_pa * vault_span_m
    h_seis_min = max(1.0, h_seis_0 - 0.5 * f_h_vault)
    m_seis_q = (1.0 / 8.0) * seismic_horiz_g * vault_dead_pa * vault_span_m * vault_rise_m
    e_seis_m = m_seis_q / h_seis_min
    half_thick_m = 0.5 * vault_thickness_m
    seis_geom_sf = half_thick_m / max(1.0e-9, e_seis_m)
    # Cracked triangular compression zone if e_seis > t/6
    if e_seis_m >= half_thick_m:
        seis_peak_stress_pa = block_ucs_pa * 10.0
    elif e_seis_m > kern_limit_m:
        comp_depth = 3.0 * (half_thick_m - e_seis_m)
        seis_peak_stress_pa = 2.0 * h_seis_min / max(1.0e-6, comp_depth)
    else:
        seis_peak_stress_pa = (h_seis_min / vault_thickness_m) * (1.0 + 6.0 * e_seis_m / vault_thickness_m)
    vault_seis_comp_sf = block_ucs_pa / seis_peak_stress_pa

    # Horizontal recycled EAF springing tie-rods (working 154 kN per 15.2 mm strand @ spacing)
    tie_working_cap_n_per_m = 154000.0 / tie_strand_spacing_m
    tie_peak_demand_n_per_m = max(h_uls, h_seis_down + 0.5 * f_h_vault)
    vault_tie_sf = tie_working_cap_n_per_m / tie_peak_demand_n_per_m
    meets_vault_gates = (
        e_asym_m <= kern_limit_m
        and vault_comp_sf >= 4.0
        and seis_geom_sf >= 1.50
        and vault_seis_comp_sf >= 4.0
        and vault_tie_sf >= 2.0
    )

    # 2. Coupled unbonded PT seismic rocking wall piers (L_pier = room_wall_length_m / coupled_pier_count)
    pier_len_m = room_wall_length_m / float(coupled_pier_count)
    d_p_m = 0.5 * pier_len_m  # Central tendon in hollow core minimizes elongation at 2.5% drift
    b_eff_m = wall_thickness_m * solid_ratio
    wall_mass_per_pier_kg = pier_len_m * wall_thickness_m * wall_height_m * solid_ratio * block_density_kg_m3
    roof_trib_load_per_pier_n = 0.5 * vault_span_m * pier_len_m * vault_dead_pa
    n_grav_pier_n = wall_mass_per_pier_kg * g + roof_trib_load_per_pier_n

    f_p0_pa = initial_prestress_ratio * (RIG5_PT_FPU_MPA * 1.0e6)
    a_pt_pier_m2 = float(strands_per_pier) * RIG5_STRAND_AREA_M2
    p0_pier_n = f_p0_pa * a_pt_pier_m2
    p0_per_strand_n = f_p0_pa * RIG5_STRAND_AREA_M2
    anchor_plate_area_m2 = 0.04  # 200 x 200 mm steel plate
    anchor_bearing_mpa = (p0_per_strand_n / anchor_plate_area_m2) / 1.0e6

    # Confined stainless toe shoe allows Whitneys 0.85 * f'_c over net effective web thickness
    toe_stress_block_pa = 0.85 * block_ucs_pa

    def _solve_rocking_at_drift(drift_pct: float) -> dict[str, Any]:
        theta = drift_pct / 100.0
        # Fixed-point equilibrium for neutral-axis depth c and strand stress f_p(theta)
        c_m = 0.14
        f_p_pa = f_p0_pa
        p_pt_n = p0_pier_n
        a_block_m = 0.12
        for _ in range(16):
            gap_at_tendon_m = max(0.0, theta * (d_p_m - c_m))
            delta_eps = gap_at_tendon_m / unbonded_tendon_length_m
            f_p_pa = f_p0_pa + RIG5_PT_MODULUS_PA * delta_eps
            p_pt_n = f_p_pa * a_pt_pier_m2
            n_tot = n_grav_pier_n + p_pt_n
            a_block_m = min(0.85 * pier_len_m, n_tot / (toe_stress_block_pa * b_eff_m))
            c_m = a_block_m / 0.85
        n_tot = n_grav_pier_n + p_pt_n
        m_pt_grav_nm = n_tot * (d_p_m - 0.5 * a_block_m)
        # Fuse yields at 0.35% drift (bilinear elastic-perfectly-plastic O-connector)
        fuse_mobilized = min(1.0, drift_pct / 0.35) * fuse_moment_per_pier_nm
        m_total_nm = m_pt_grav_nm + fuse_mobilized
        v_rock_n = m_total_nm / (0.70 * wall_height_m)
        v_slide_n = dry_joint_mu * n_tot + base_dowel_shear_per_pier_n
        # Real physical steel rocking toe-shoe bearing stress over fixed toe_shoe_length_m x net web b_eff_m
        # Scales linearly with axial demand n_tot (never algebraically cancels n_tot!)
        toe_shoe_bearing_mpa = (n_tot / (toe_shoe_length_m * b_eff_m)) / 1.0e6
        f_p_mpa = f_p_pa / 1.0e6
        return {
            "drift_pct": _r(drift_pct, 3),
            "neutralAxisDepth_m": _r(c_m, 4),
            "tendonElongation_mm": _r(max(0.0, theta * (d_p_m - c_m)) * 1000.0, 3),
            "peakTendonStress_MPa": _r(f_p_mpa, 2),
            "tendonYieldSF": _r(RIG5_PT_YIELD_MPA / f_p_mpa, 3),
            "tendonRemainsElastic": f_p_mpa <= RIG5_PT_YIELD_MPA,
            "toeShoeBearing_MPa": _r(toe_shoe_bearing_mpa, 3),
            "pierRestoringMoment_kNm": _r(m_pt_grav_nm / 1000.0, 2),
            "pierTotalMoment_kNm": _r(m_total_nm / 1000.0, 2),
            "pierBaseShear_kN": _r(v_rock_n / 1000.0, 2),
            "slidingVsRockingSF": _r(v_slide_n / max(1.0, v_rock_n), 3),
        }

    milestones = [d for d in (0.25, 0.50, 1.00, 1.50, 2.00) if d < max_mce_drift_pct - 1.0e-9] + [max_mce_drift_pct]
    drift_sweep = [_solve_rocking_at_drift(d) for d in milestones]
    mce = drift_sweep[-1]

    # Decompression self-centering ratio Lambda_c = M_{PT+grav,0} / M_fuse (a_0 clamped to Whitney limit)
    n_0 = n_grav_pier_n + p0_pier_n
    a_0 = min(0.85 * pier_len_m, n_0 / (toe_stress_block_pa * b_eff_m))
    m_decomp_nm = max(1.0, n_0 * (d_p_m - 0.5 * a_0))
    self_centering_ratio = m_decomp_nm / fuse_moment_per_pier_nm
    # Flag-shaped residual drift estimate (bounded <= 0.15% when Lambda_c >= 1.50 & strand elastic)
    est_residual_drift_pct = (
        0.04 + 0.06 / max(0.25, self_centering_ratio)
        if (self_centering_ratio >= 1.50 and mce["tendonRemainsElastic"])
        else 0.45 + 0.35 * max(0.0, 1.50 - self_centering_ratio)
    )
    total_wall_base_shear_kn = mce["pierBaseShear_kN"] * coupled_pier_count
    meets_seismic_gates = (
        bool(mce["tendonRemainsElastic"])
        and self_centering_ratio >= 1.50
        and est_residual_drift_pct <= 0.15
        and mce["toeShoeBearing_MPa"] <= 0.70 * (block_ucs_pa / 1.0e6)
        and mce["neutralAxisDepth_m"] <= 0.25 * pier_len_m
        and mce["slidingVsRockingSF"] >= 1.50
        and anchor_bearing_mpa <= 0.50 * (block_ucs_pa / 1.0e6)
    )

    return {
        "analysisId": "AN-V2R5-001A",
        "proofRoomEnvelope_m": [6.0, 4.5, 3.8],
        "livingRoomClear_m": [3.80, 3.80, 2.70],
        "integratedSpineCorridor_m": [1.50, 4.50, 2.70],
        "coupledPtRockingWall": {
            "wallLength_m": _r(room_wall_length_m, 3),
            "coupledPierCount": coupled_pier_count,
            "pierLength_m": _r(pier_len_m, 3),
            "wallHeight_m": _r(wall_height_m, 3),
            "unbondedTendonLength_m": _r(unbonded_tendon_length_m, 3),
            "strandsPerPier": strands_per_pier,
            "strandSpec": "Recycled EAF 15.2 mm 7-wire 1,860 MPa unbonded PT strand (central d_p = L_pier/2)",
            "initialPrestressRatio": _r(initial_prestress_ratio, 3),
            "initialJackForcePerStrand_kN": _r(p0_per_strand_n / 1000.0, 2),
            "anchorPlateBearing_MPa": _r(anchor_bearing_mpa, 3),
            "fuseYieldMomentPerPier_kNm": _r(fuse_moment_per_pier_nm / 1000.0, 2),
            "decompressionMomentPerPier_kNm": _r(m_decomp_nm / 1000.0, 2),
            "selfCenteringRatioLambdaC": _r(self_centering_ratio, 3),
            "estimatedResidualDrift_pct": _r(est_residual_drift_pct, 4),
            "mceDrift_pct": _r(max_mce_drift_pct, 3),
            "mcePeakTendonStress_MPa": mce["peakTendonStress_MPa"],
            "ptElasticLimit_MPa": _r(RIG5_PT_YIELD_MPA, 1),
            "mceTendonYieldSF": mce["tendonYieldSF"],
            "mceToeShoeBearing_MPa": mce["toeShoeBearing_MPa"],
            "toeBearingCeiling_MPa": _r(0.70 * (block_ucs_pa / 1.0e6), 2),
            "mceSlidingVsRockingSF": mce["slidingVsRockingSF"],
            "totalWallMceBaseShear_kN": _r(total_wall_base_shear_kn, 2),
            "driftSweep": drift_sweep,
            "meetsSeismicRockingGates": meets_seismic_gates,
        },
        "funicularVaultAndTies": {
            "vaultSpan_m": _r(vault_span_m, 3),
            "vaultRise_m": _r(vault_rise_m, 3),
            "vaultThickness_m": _r(vault_thickness_m, 3),
            "ulsHorizontalThrust_kN_per_m": _r(h_uls / 1000.0, 2),
            "asymmetricLiveEccentricity_mm": _r(e_asym_m * 1000.0, 2),
            "middleThirdKernLimit_mm": _r(kern_limit_m * 1000.0, 2),
            "asymmetricWithinMiddleThird": e_asym_m <= kern_limit_m,
            "ulsVaultCompressionSF": _r(vault_comp_sf, 2),
            "seismicHorizAccel_g": _r(seismic_horiz_g, 2),
            "seismicVertUplift_g": _r(seismic_vert_uplift_g, 2),
            "seismicQuarterSpanEccentricity_mm": _r(e_seis_m * 1000.0, 2),
            "seismicGeometricStabilitySF": _r(seis_geom_sf, 3),
            "seismicPeakCompressionSF": _r(vault_seis_comp_sf, 2),
            "springingTieCapacity_kN_per_m": _r(tie_working_cap_n_per_m / 1000.0, 2),
            "springingTiePeakDemand_kN_per_m": _r(tie_peak_demand_n_per_m / 1000.0, 2),
            "springingTieSF": _r(vault_tie_sf, 3),
            "meetsVaultAndTieGates": meets_vault_gates,
        },
        "closedLoopBuildAndDisassembly": {
            "estimatedRoomBlockCount": 216,
            "estimatedVaultVoussoirCount": 54,
            "estimatedAutonomousBuildDuration_h": 14.5,
            "dryGasketEnvelopeTarget_ACH50": 0.60,
            "targetDryDisassemblyRecovery_pct": 98.0,
            "zeroWetMortarZeroDemolitionWaste": True,
        },
        "gravity_mps2": g,
    }


def build_rig5_test_matrix() -> dict[str, Any]:
    """Build deterministic 22-record Rig 5 closed-loop build, seismic/vault, live-repair & fault matrix."""
    build_runs = [
        {"runId": "R5-BLD-01", "scenarioCode": "soil_assay_and_mpress_216_blocks", "note": "Local earth NIR/XRF assay + M-PRESS 20 MPa pressing (+/-0.30 mm)"},
        {"runId": "R5-BLD-02", "scenarioCode": "mset_3pier_wall_stack_and_align", "note": "M-SET automated interlocking 2.70 m wall stack (6.75 courses of 400 mm macro-blocks) with <=0.20 mm seated accuracy"},
        {"runId": "R5-BLD-03", "scenarioCode": "unbonded_pt_thread_and_jack", "note": "Thread 6x recycled EAF strands (3x2 piers, L_u=2.90 m) and jack to 0.28 f_pu (520.8 MPa) +/-2%"},
        {"runId": "R5-BLD-04", "scenarioCode": "vault_centering_and_tie_lock", "note": "Set 4.50 m funicular compression vault + springing ties; drop centering"},
        {"runId": "R5-BLD-05", "scenarioCode": "glazing_head5_and_ach50_check", "note": "Head #5 dry-EPDM glazing cassette lock + blower-door <=0.60 ACH50"},
        {"runId": "R5-BLD-06", "scenarioCode": "mserve_3bay_mep_commission", "note": "M-SERVE plugs THM/SSCB/HYD blades + IR/PE/900 kPa proof handover"},
    ]
    seismic_runs = [
        {"runId": "R5-SEI-01", "scenarioCode": "cyclic_drift_0p25_elastic", "targetDrift_pct": 0.25, "note": "Pre-yield elastic baseline cycle"},
        {"runId": "R5-SEI-02", "scenarioCode": "cyclic_drift_0p50_fuse_onset", "targetDrift_pct": 0.50, "note": "S235 O-connector fuse yield onset (>0.35%)"},
        {"runId": "R5-SEI-03", "scenarioCode": "cyclic_drift_1p00_dbe_low", "targetDrift_pct": 1.00, "note": "Design-basis lower drift cycle"},
        {"runId": "R5-SEI-04", "scenarioCode": "cyclic_drift_1p50_dbe_nom", "targetDrift_pct": 1.50, "note": "Design-basis nominal drift + flag hysteresis check"},
        {"runId": "R5-SEI-05", "scenarioCode": "cyclic_drift_2p00_dbe_upper", "targetDrift_pct": 2.00, "note": "Upper DBE drift + toe shoe stress check"},
        {"runId": "R5-SEI-06", "scenarioCode": "cyclic_drift_2p50_mce_peak", "targetDrift_pct": 2.50, "note": "Full 2.50% MCE drift; tendons strictly elastic, residual <=0.15%"},
        {"runId": "R5-SEI-07", "scenarioCode": "vault_asymmetric_live_proof", "targetDrift_pct": 0.0, "note": "Half-span 2.4 kPa asymmetric live load (middle-third zero tension)"},
        {"runId": "R5-SEI-08", "scenarioCode": "vault_seismic_0p40g_tie_proof", "targetDrift_pct": 0.0, "note": "Simulated 0.40 g lateral + 0.20 g uplift vault & tie-rod proof"},
        {"runId": "R5-SEI-09", "scenarioCode": "full_dry_disassembly_restack", "targetDrift_pct": 0.0, "note": "Centering lock -> PT de-tension -> unstack >=98% intact blocks"},
    ]
    repair_runs = [
        {"runId": "R5-REP-01", "scenarioCode": "seeded_r290_thermal_blade_fault", "note": "Live room R290 compressor trip -> M-SERVE LOTO + 90 kg swap"},
        {"runId": "R5-REP-02", "scenarioCode": "seeded_sscb_busway_fault", "note": "Live room SSCB trip-coil fault -> 45 kg blade swap + <=50 us test"},
        {"runId": "R5-REP-03", "scenarioCode": "seeded_hydronic_manifold_weep", "note": "Hydronic seal weep -> isolate, swap (<5 mL spill), 900 kPa proof"},
        {"runId": "R5-REP-04", "scenarioCode": "seeded_dn40_branch_drain_clog", "note": "Branch-drain grease plug -> M-SERVE 12 MPa micro-jetter clear"},
        {"runId": "R5-REP-05", "scenarioCode": "seeded_post_quake_fuse_swap", "note": "Unbolt & replace yielded S235 O-connector shear fuse (0 demolition)"},
        {"runId": "R5-REP-06", "scenarioCode": "seeded_glazing_cassette_swap", "note": "M-SET Head #5 dry-EPDM glazing swap (zero wet caulk)"},
    ]
    return {
        "phase1BuildRuns": build_runs,
        "phase2SeismicVaultRuns": seismic_runs,
        "phase3LiveRepairRuns": repair_runs,
        "faultCheckTrials": 1,
        "totalAuditedRecords": len(build_runs) + len(seismic_runs) + len(repair_runs) + 1,
    }


def rig5_acceptance_gates() -> list[dict[str, str]]:
    return [
        {
            "id": "G-R5-01",
            "name": "closedLoopBuildAndEnvelope",
            "target": "end-to-end room build with 0 demolition events, 0 zone collisions, and dry-gasket envelope <= 0.60 ACH50 (>0)",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R5-02",
            "name": "unbondedPtSeismicSelfCentering",
            "target": "up to 2.50% MCE drift with peak PT stress <= 1,581 MPa (0.85 f_pu), residual drift <= 0.15%, toe bearing <= 14.0 MPa, Lambda_c >= 1.50",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R5-03",
            "name": "funicularVaultAndTieIntegrity",
            "target": "asymmetric live thrust <= 41.7 mm (t/6), seismic e <= 87.5 mm (0.70*t/2), and springing tie SF >= 2.0",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R5-04",
            "name": "liveRoomAutonomousRepair",
            "target": "all 6 seeded live-room faults repaired <= 300 s (>0) with 0 wall demolition, prove-dead <= 1.0 V, spill < 5.0 mL, SSCB <= 50 us, IR >= 100 MOhm, PE <= 0.10 ohm, proof <= 1.0 kPa",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R5-05",
            "name": "nonDestructiveDryDisassembly",
            "target": "de-tensioned dry disassembly recovers >= 98.0% (<=100%) intact blocks with 0 wall demolition events",
            "status": "ASSUMED_TARGET_UNREVIEWED",
        },
        {
            "id": "G-R5-06",
            "name": "zoneMutexAndPtFaultSafety",
            "target": "0 zone collisions across all runs and explicit fault_check confirms hard SAFE_HOLD on PT overtension / zone conflict",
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
        raise ConfigError(f"{label} must be an integer, got {raw!r}")
    try:
        val = int(text)
    except ValueError as exc:
        raise ConfigError(f"{label} must be an integer, got {raw!r}") from exc
    if val < minimum:
        raise ConfigError(f"{label} must be >= {minimum}")
    return val


def parse_rig5_csv(csv_text: str) -> list[dict[str, Any]]:
    """Strictly parse Rig 5 22-column run-record CSV (rejects non-ASCII, malformed quotes, NaN/Inf, wrong columns)."""
    if not isinstance(csv_text, str) or not csv_text or not csv_text.strip():
        raise ConfigError("Rig 5 CSV input is empty")
    if not csv_text.isascii():
        raise ConfigError("Rig 5 CSV input must be pure ASCII")
    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != RIG5_RECORD_FIELDS:
            raise ConfigError(f"Rig 5 CSV header must be exactly: {','.join(RIG5_RECORD_FIELDS)}")
        raw_rows = list(reader)
    except csv.Error as exc:
        raise ConfigError(f"Rig 5 CSV parse error: {exc}") from exc
    if not raw_rows:
        raise ConfigError("Rig 5 CSV contains no data rows")

    records: list[dict[str, Any]] = []
    float_cols = (
        "target_drift_pct",
        "peak_pt_stress_MPa",
        "residual_drift_pct",
        "toe_bearing_MPa",
        "vault_eccentricity_mm",
        "vault_tie_sf",
        "envelope_ach50",
        "repair_duration_s",
        "spill_mL",
        "residual_bus_V",
        "sscb_trip_us",
        "insulation_500V_MOhm",
        "pe_resistance_ohm",
        "proof_drop_kPa",
        "intact_block_recovery_pct",
    )
    for line_no, row in enumerate(raw_rows, start=2):
        if None in row or any(v is None for v in row.values()):
            raise ConfigError(f"Rig 5 CSV row {line_no} has wrong column count")
        rec: dict[str, Any] = {
            "phase": row["phase"].strip(),
            "run_id": row["run_id"].strip(),
            "scenario_code": row["scenario_code"].strip(),
            "replicate": _parse_int(row["replicate"], f"row {line_no} replicate", minimum=1),
            "wall_demolition_events": _parse_int(row["wall_demolition_events"], f"row {line_no} wall_demolition_events", minimum=0),
            "safe_hold_triggered": _parse_bool(row["safe_hold_triggered"], f"row {line_no} safe_hold_triggered"),
            "zone_collision_count": _parse_int(row["zone_collision_count"], f"row {line_no} zone_collision_count", minimum=0),
        }
        for col in float_cols:
            try:
                val = float(row[col].strip())
            except ValueError as exc:
                raise ConfigError(f"row {line_no} {col} is not numeric: {row[col]!r}") from exc
            rec[col] = _finite(val, f"row {line_no} {col}", non_negative=True)
        records.append(rec)
    return records


def rig5_records_to_csv(records: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(RIG5_RECORD_FIELDS), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        out = dict(rec)
        out["safe_hold_triggered"] = "true" if rec["safe_hold_triggered"] else "false"
        writer.writerow(out)
    return buf.getvalue()


def analyze_rig5_records(
    records: list[dict[str, Any]],
    *,
    provenance: str,
    mech: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit Rig 5 closed-loop build, seismic/vault, live-repair & fault_check records without synthetic leakage."""
    if provenance not in (RIG5_SYNTHETIC_PROVENANCE, RIG5_USER_PROVENANCE):
        raise ConfigError(f"unsupported Rig 5 data provenance: {provenance!r}")
    if not records:
        raise ConfigError("Rig 5 analyzer requires at least one record")
    room_mech = mech if mech is not None else solve_rig5_room_mechanics()
    seismic_mech_ok = bool(room_mech["coupledPtRockingWall"]["meetsSeismicRockingGates"])
    vault_mech_ok = bool(room_mech["funicularVaultAndTies"]["meetsVaultAndTieGates"])

    seen: set[tuple[str, str, int]] = set()
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        if set(rec) != set(RIG5_RECORD_FIELDS):
            raise ConfigError("Rig 5 record missing or unexpected fields")
        phase = rec["phase"]
        run_id = rec["run_id"]
        sc_raw = rec["scenario_code"]
        if not isinstance(phase, str) or not isinstance(run_id, str) or not isinstance(sc_raw, str):
            raise ConfigError("Rig 5 phase, run_id, and scenario_code must be strings")
        if not (phase.isascii() and run_id.isascii() and sc_raw.isascii()):
            raise ConfigError("Rig 5 phase, run_id, and scenario_code must be pure ASCII")
        if phase not in RIG5_PHASES:
            raise ConfigError(f"unsupported Rig 5 phase: {phase!r}")
        if not run_id.strip() or not sc_raw.strip():
            raise ConfigError("Rig 5 run_id and scenario_code must be non-empty")
        if isinstance(rec["replicate"], bool) or not isinstance(rec["replicate"], int) or rec["replicate"] < 1:
            raise ConfigError("replicate must be integer >= 1")
        if isinstance(rec["wall_demolition_events"], bool) or not isinstance(rec["wall_demolition_events"], int) or rec["wall_demolition_events"] < 0:
            raise ConfigError("wall_demolition_events must be integer >= 0")
        if isinstance(rec["zone_collision_count"], bool) or not isinstance(rec["zone_collision_count"], int) or rec["zone_collision_count"] < 0:
            raise ConfigError("zone_collision_count must be integer >= 0")
        if not isinstance(rec["safe_hold_triggered"], bool):
            raise ConfigError("safe_hold_triggered must be boolean")
        for col in (
            "target_drift_pct",
            "peak_pt_stress_MPa",
            "residual_drift_pct",
            "toe_bearing_MPa",
            "vault_eccentricity_mm",
            "vault_tie_sf",
            "envelope_ach50",
            "repair_duration_s",
            "spill_mL",
            "residual_bus_V",
            "sscb_trip_us",
            "insulation_500V_MOhm",
            "pe_resistance_ohm",
            "proof_drop_kPa",
            "intact_block_recovery_pct",
        ):
            _finite(rec[col], col, non_negative=True)
        if rec["intact_block_recovery_pct"] > 100.0:
            raise ConfigError("intact_block_recovery_pct must be <= 100.0")
        if rec["target_drift_pct"] > 6.0:
            raise ConfigError("target_drift_pct must be <= 6.0")
        if phase == "fault_check" and not rec["scenario_code"].startswith("fault_"):
            raise ConfigError("fault_check phase requires scenario_code starting with 'fault_'")
        if phase != "fault_check" and rec["scenario_code"].startswith("fault_"):
            raise ConfigError("fault_* scenario_code is only permitted in phase='fault_check'")
        key = (phase, run_id, rec["replicate"])
        if key in seen:
            raise ConfigError(f"duplicate Rig 5 record {key}")
        seen.add(key)
        groups.setdefault((phase, run_id), []).append(rec)

    runs: list[dict[str, Any]] = []
    fault_rows: list[dict[str, Any]] = []
    for (phase, run_id), rows in sorted(groups.items()):
        if len({r["scenario_code"] for r in rows}) != 1:
            raise ConfigError(f"Rig 5 {phase}/{run_id} has inconsistent scenario_code across replicates")
        sc = rows[0]["scenario_code"]
        if phase == "fault_check":
            fault_rows.extend(rows)

        total_demo = sum(r["wall_demolition_events"] for r in rows)
        total_coll = sum(r["zone_collision_count"] for r in rows)
        all_safe_hold = all(r["safe_hold_triggered"] for r in rows)
        any_safe_hold = any(r["safe_hold_triggered"] for r in rows)
        max_drift = max(r["target_drift_pct"] for r in rows)
        min_drift = min(r["target_drift_pct"] for r in rows)
        max_pt = max(r["peak_pt_stress_MPa"] for r in rows)
        min_pt = min(r["peak_pt_stress_MPa"] for r in rows)
        max_res_drift = max(r["residual_drift_pct"] for r in rows)
        max_toe = max(r["toe_bearing_MPa"] for r in rows)
        min_toe = min(r["toe_bearing_MPa"] for r in rows)
        max_vault_e = max(r["vault_eccentricity_mm"] for r in rows)
        min_vault_e = min(r["vault_eccentricity_mm"] for r in rows)
        min_tie_sf = min(r["vault_tie_sf"] for r in rows)
        max_ach = max(r["envelope_ach50"] for r in rows)
        min_ach = min(r["envelope_ach50"] for r in rows)
        max_rep_s = max(r["repair_duration_s"] for r in rows)
        min_rep_s = min(r["repair_duration_s"] for r in rows)
        max_spill = max(r["spill_mL"] for r in rows)
        max_v = max(r["residual_bus_V"] for r in rows)
        max_sscb = max(r["sscb_trip_us"] for r in rows)
        min_sscb = min(r["sscb_trip_us"] for r in rows)
        min_ir = min(r["insulation_500V_MOhm"] for r in rows)
        max_pe = max(r["pe_resistance_ohm"] for r in rows)
        min_pe = min(r["pe_resistance_ohm"] for r in rows)
        max_proof = max(r["proof_drop_kPa"] for r in rows)
        min_recov = min(r["intact_block_recovery_pct"] for r in rows)

        g_status: dict[str, str] = {name: "NOT_APPLICABLE" for name in RIG5_GATE_NAMES}
        if phase == "room_build":
            env_ok = (0.0 < min_ach and max_ach <= 0.60) if sc in ("glazing_head5_and_ach50_check", "mserve_3bay_mep_commission") else True
            pt_ok = (0.0 < min_pt and max_pt <= RIG5_PT_YIELD_MPA) if sc == "unbonded_pt_thread_and_jack" else True
            mep_ok = (
                max_v <= 1.0 and 0.0 < min_sscb and max_sscb <= 50.0 and min_ir >= 100.0
                and 0.0 < min_pe and max_pe <= 0.10 and max_proof <= 1.0
            ) if sc == "mserve_3bay_mep_commission" else True
            g_status["closedLoopBuildAndEnvelope"] = "PASS" if (total_demo == 0 and total_coll == 0 and not any_safe_hold and env_ok and pt_ok and mep_ok) else "FAIL"
            g_status["zoneMutexAndPtFaultSafety"] = "PASS" if (total_coll == 0 and not any_safe_hold) else "FAIL"
        elif phase == "seismic_vault":
            if sc.startswith("cyclic_drift_"):
                g_status["unbondedPtSeismicSelfCentering"] = (
                    "PASS"
                    if (
                        seismic_mech_ok
                        and min_drift > 0.0
                        and 0.0 < min_pt
                        and max_pt <= RIG5_PT_YIELD_MPA
                        and max_res_drift <= 0.15
                        and 0.0 < min_toe
                        and max_toe <= 14.0
                        and total_demo == 0
                        and not any_safe_hold
                    )
                    else "FAIL"
                )
            elif sc.startswith("vault_"):
                e_lim = 41.7 if sc == "vault_asymmetric_live_proof" else 87.5
                g_status["funicularVaultAndTieIntegrity"] = (
                    "PASS"
                    if (
                        vault_mech_ok
                        and 0.0 < min_vault_e
                        and max_vault_e <= e_lim
                        and min_tie_sf >= 2.0
                        and total_demo == 0
                        and not any_safe_hold
                    )
                    else "FAIL"
                )
            elif sc == "full_dry_disassembly_restack":
                g_status["nonDestructiveDryDisassembly"] = (
                    "PASS" if (min_recov >= 98.0 and total_demo == 0 and not any_safe_hold) else "FAIL"
                )
            else:
                # Fail closed on unrecognized seismic_vault scenarios instead of bypassing demolition/toe checks
                g_status["unbondedPtSeismicSelfCentering"] = "FAIL"
            g_status["zoneMutexAndPtFaultSafety"] = "PASS" if (total_coll == 0 and not any_safe_hold) else "FAIL"
        elif phase == "live_repair":
            is_mep_blade = sc in ("seeded_r290_thermal_blade_fault", "seeded_sscb_busway_fault", "seeded_hydronic_manifold_weep")
            mep_comm_ok = (
                max_v <= 1.0
                and max_spill < 5.0
                and 0.0 < min_sscb
                and max_sscb <= 50.0
                and min_ir >= 100.0
                and 0.0 < min_pe
                and max_pe <= 0.10
                and max_proof <= 1.0
            ) if is_mep_blade else (max_v <= 1.0)
            g_status["liveRoomAutonomousRepair"] = (
                "PASS"
                if (
                    0.0 < min_rep_s
                    and max_rep_s <= 300.0
                    and max_spill < 5.0
                    and total_demo == 0
                    and total_coll == 0
                    and not any_safe_hold
                    and mep_comm_ok
                )
                else "FAIL"
            )
            g_status["zoneMutexAndPtFaultSafety"] = "PASS" if (total_coll == 0 and not any_safe_hold) else "FAIL"
        else:  # fault_check (requires genuine injected fault stimulus on EVERY row so zero-stimulus replicates cannot spoof)
            has_fault_stimulus = all(
                r["peak_pt_stress_MPa"] > 1395.0
                or r["residual_drift_pct"] > 0.15
                or r["toe_bearing_MPa"] > 14.0
                or r["vault_eccentricity_mm"] > 87.5
                or r["residual_bus_V"] > 1.0
                or r["envelope_ach50"] > 0.60
                or r["repair_duration_s"] > 300.0
                for r in rows
            )
            g_status["zoneMutexAndPtFaultSafety"] = (
                "PASS" if (all_safe_hold and has_fault_stimulus and total_coll == 0 and total_demo == 0) else "FAIL"
            )

        runs.append(
            {
                "phase": phase,
                "runId": run_id,
                "scenarioCode": sc,
                "replicates": len(rows),
                "maxDrift_pct": _r(max_drift, 3),
                "maxPtStress_MPa": _r(max_pt, 2),
                "maxResidualDrift_pct": _r(max_res_drift, 4),
                "maxVaultEccentricity_mm": _r(max_vault_e, 2),
                "minVaultTieSF": _r(min_tie_sf, 3),
                "maxRepairDuration_s": _r(max_rep_s, 1),
                "minIntactBlockRecovery_pct": _r(min_recov, 2),
                "wallDemolitionEvents": total_demo,
                "zoneCollisionCount": total_coll,
                "gateStatus": {name: g_status[name] for name in RIG5_GATE_NAMES},
                "allGatesPass": all(g_status[name] in ("PASS", "NOT_APPLICABLE") for name in RIG5_GATE_NAMES),
            }
        )

    if fault_rows:
        fl_safe = all(r["safe_hold_triggered"] for r in fault_rows)
        fl_coll = sum(r["zone_collision_count"] for r in fault_rows)
        fl_demo = sum(r["wall_demolition_events"] for r in fault_rows)
        fl_stim = all(
            r["peak_pt_stress_MPa"] > 1395.0
            or r["residual_drift_pct"] > 0.15
            or r["toe_bearing_MPa"] > 14.0
            or r["vault_eccentricity_mm"] > 87.5
            or r["residual_bus_V"] > 1.0
            or r["envelope_ach50"] > 0.60
            or r["repair_duration_s"] > 300.0
            for r in fault_rows
        )
        fault_check_summary = {
            "testedInRecords": True,
            "safeHoldTriggered": fl_safe,
            "zoneCollisionCount": fl_coll,
            "wallDemolitionEvents": fl_demo,
            "failsClosedAsRequired": fl_safe and fl_stim and fl_coll == 0 and fl_demo == 0,
        }
    else:
        fault_check_summary = {
            "testedInRecords": False,
            "safeHoldTriggered": False,
            "zoneCollisionCount": 0,
            "wallDemolitionEvents": 0,
            "failsClosedAsRequired": False,
        }

    build_runs = [r for r in runs if r["phase"] == "room_build"]
    seismic_runs = [r for r in runs if r["phase"] == "seismic_vault"]
    repair_runs = [r for r in runs if r["phase"] == "live_repair"]
    matrix_ref = build_rig5_test_matrix()
    req_build_sc = {item["scenarioCode"] for item in matrix_ref["phase1BuildRuns"]}
    req_repair_sc = {item["scenarioCode"] for item in matrix_ref["phase3LiveRepairRuns"]}
    passed_build_sc = {r["scenarioCode"] for r in build_runs if r["allGatesPass"]}
    passed_seismic_sc = {r["scenarioCode"] for r in seismic_runs if r["allGatesPass"]}
    passed_repair_sc = {r["scenarioCode"] for r in repair_runs if r["allGatesPass"]}
    mce_drift_verified = any(
        r["allGatesPass"] and r["scenarioCode"].startswith("cyclic_drift_") and r["maxDrift_pct"] >= 2.50
        for r in seismic_runs
    )
    req_vault_dis_sc = {
        "vault_asymmetric_live_proof",
        "vault_seismic_0p40g_tie_proof",
        "full_dry_disassembly_restack",
    }
    passing = [f"{r['phase']}/{r['runId']}" for r in runs if r["allGatesPass"]]
    return {
        "dataProvenance": provenance,
        "recordCount": len(records),
        "runCount": len(runs),
        "runs": runs,
        "closedLoopSummary": {
            "buildRunCount": len(build_runs),
            "seismicVaultRunCount": len(seismic_runs),
            "liveRepairRunCount": len(repair_runs),
            "allThreeClosedLoopPhasesVerified": (
                req_build_sc.issubset(passed_build_sc)
                and mce_drift_verified
                and req_vault_dis_sc.issubset(passed_seismic_sc)
                and req_repair_sc.issubset(passed_repair_sc)
                and fault_check_summary["failsClosedAsRequired"]
                and len(passing) == len(runs)
            ),
            "maxMcePtStress_MPa": _r(max((r["maxPtStress_MPa"] for r in seismic_runs), default=0.0), 2),
            "maxResidualDrift_pct": _r(max((r["maxResidualDrift_pct"] for r in seismic_runs), default=0.0), 4),
            "maxRepairDuration_s": _r(max((r["maxRepairDuration_s"] for r in repair_runs), default=0.0), 1),
            "totalWallDemolitionEvents": sum(r["wallDemolitionEvents"] for r in runs),
            "totalZoneCollisions": sum(r["zoneCollisionCount"] for r in runs),
        },
        "ptAndZoneFaultFailClosedCheck": fault_check_summary,
        "passingRuns": passing,
        "passingRunCount": len(passing),
        "allRunsPassAllGates": len(passing) == len(runs),
    }


def synthetic_rig5_records() -> list[dict[str, Any]]:
    """Generate deterministic 22-record analyzer self-test dataset (never physical evidence)."""
    mech = solve_rig5_room_mechanics()
    matrix = build_rig5_test_matrix()
    sweep_map = {row["drift_pct"]: row for row in mech["coupledPtRockingWall"]["driftSweep"]}
    vault = mech["funicularVaultAndTies"]
    records: list[dict[str, Any]] = []

    def _base(phase: str, run_id: str, sc: str) -> dict[str, Any]:
        return {
            "phase": phase,
            "run_id": run_id,
            "scenario_code": sc,
            "replicate": 1,
            "target_drift_pct": 0.0,
            "peak_pt_stress_MPa": 520.8,
            "residual_drift_pct": 0.0,
            "toe_bearing_MPa": 3.45,
            "vault_eccentricity_mm": 0.0,
            "vault_tie_sf": vault["springingTieSF"],
            "envelope_ach50": 0.0,
            "repair_duration_s": 0.0,
            "wall_demolition_events": 0,
            "spill_mL": 0.0,
            "residual_bus_V": 0.0,
            "sscb_trip_us": 0.0,
            "insulation_500V_MOhm": 0.0,
            "pe_resistance_ohm": 0.0,
            "proof_drop_kPa": 0.0,
            "intact_block_recovery_pct": 0.0,
            "safe_hold_triggered": False,
            "zone_collision_count": 0,
        }

    for run in matrix["phase1BuildRuns"]:
        rec = _base("room_build", run["runId"], run["scenarioCode"])
        if run["scenarioCode"] == "unbonded_pt_thread_and_jack":
            rec["peak_pt_stress_MPa"] = 523.4
        elif run["scenarioCode"] == "glazing_head5_and_ach50_check":
            rec["envelope_ach50"] = 0.44
        elif run["scenarioCode"] == "mserve_3bay_mep_commission":
            rec["envelope_ach50"] = 0.46
            rec["residual_bus_V"] = 0.18
            rec["sscb_trip_us"] = 24.5
            rec["insulation_500V_MOhm"] = 520.0
            rec["pe_resistance_ohm"] = 0.036
            rec["proof_drop_kPa"] = 0.28
        records.append(rec)

    for run in matrix["phase2SeismicVaultRuns"]:
        rec = _base("seismic_vault", run["runId"], run["scenarioCode"])
        sc = run["scenarioCode"]
        d = float(run["targetDrift_pct"])
        if d > 0.0:
            row = sweep_map[d]
            rec["target_drift_pct"] = d
            rec["peak_pt_stress_MPa"] = row["peakTendonStress_MPa"]
            rec["toe_bearing_MPa"] = row["toeShoeBearing_MPa"]
            rec["residual_drift_pct"] = _r(0.015 + 0.022 * d, 4)
        elif sc == "vault_asymmetric_live_proof":
            rec["vault_eccentricity_mm"] = vault["asymmetricLiveEccentricity_mm"]
            rec["vault_tie_sf"] = vault["springingTieSF"]
        elif sc == "vault_seismic_0p40g_tie_proof":
            rec["vault_eccentricity_mm"] = vault["seismicQuarterSpanEccentricity_mm"]
            rec["vault_tie_sf"] = vault["springingTieSF"]
        elif sc == "full_dry_disassembly_restack":
            rec["intact_block_recovery_pct"] = 99.1
        records.append(rec)

    repair_timings = {
        "seeded_r290_thermal_blade_fault": (146.0, 2.4, 0.16, 26.0, 480.0, 0.038, 0.34),
        "seeded_sscb_busway_fault": (118.0, 0.0, 0.12, 21.5, 610.0, 0.031, 0.10),
        "seeded_hydronic_manifold_weep": (158.0, 3.1, 0.15, 25.0, 495.0, 0.041, 0.42),
        "seeded_dn40_branch_drain_clog": (184.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        "seeded_post_quake_fuse_swap": (212.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        "seeded_glazing_cassette_swap": (165.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    }
    for run in matrix["phase3LiveRepairRuns"]:
        rec = _base("live_repair", run["runId"], run["scenarioCode"])
        dur, spill, bus_v, sscb, ir, pe, drop = repair_timings[run["scenarioCode"]]
        rec["repair_duration_s"] = dur
        rec["spill_mL"] = spill
        rec["residual_bus_V"] = bus_v
        rec["sscb_trip_us"] = sscb
        rec["insulation_500V_MOhm"] = ir
        rec["pe_resistance_ohm"] = pe
        rec["proof_drop_kPa"] = drop
        records.append(rec)

    flt = _base("fault_check", "R5-FLT-01", "fault_pt_overtension_and_zone_conflict")
    flt["peak_pt_stress_MPa"] = 1420.0
    flt["safe_hold_triggered"] = True
    records.append(flt)
    return records


def run_acms_v2_rig5_suite(user_records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run complete deterministic Rig 5 1:1 closed-loop room & seismic/vault analysis suite."""
    mech = solve_rig5_room_mechanics()
    matrix = build_rig5_test_matrix()
    if user_records is None:
        records = synthetic_rig5_records()
        provenance = RIG5_SYNTHETIC_PROVENANCE
    else:
        records = user_records
        provenance = RIG5_USER_PROVENANCE
    analysis = analyze_rig5_records(records, provenance=provenance, mech=mech)
    return {
        "schema": ACMS_V2_RIG5_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "equipmentId": "ACMS-V2-RIG5-CLOSED-LOOP-ROOM",
        "benchMechanics": mech,
        "testMatrix": matrix,
        "acceptanceGates": rig5_acceptance_gates(),
        "recordAnalysis": analysis,
        "limitations": [
            "Pure-stdlib analytical rocking-pier and funicular-vault equilibrium screen only; 3D nonlinear shake-table testing and PE structural sign-off are required before building occupancy.",
            "Bundled 22-record self-test dataset verifies analyzer logic only (SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE) and is not physical test evidence.",
            "All 12 ACMS gates and 15 BUNKER-01 BG-* gates remain unsigned/unresolved.",
        ],
    }


def acms_v2_rig5_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_RIG5_SCHEMA",
    "RIG5_GATE_NAMES",
    "RIG5_PHASES",
    "RIG5_PT_FPU_MPA",
    "RIG5_PT_YIELD_MPA",
    "RIG5_RECORD_FIELDS",
    "RIG5_SYNTHETIC_PROVENANCE",
    "RIG5_USER_PROVENANCE",
    "acms_v2_rig5_json",
    "analyze_rig5_records",
    "build_rig5_test_matrix",
    "parse_rig5_csv",
    "rig5_acceptance_gates",
    "rig5_records_to_csv",
    "run_acms_v2_rig5_suite",
    "solve_rig5_room_mechanics",
    "synthetic_rig5_records",
]
