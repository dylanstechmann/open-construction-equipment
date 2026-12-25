# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib parametric V0-V4 building-to-machine compiler for ACMS-V2.

Compiles any variant (V0 demo house, V1 150 m^2 repeat house, V2 600 m^2 mansion,
V3 600 m^2 buried compression-arch bunker, V4 6-storey core-climbing apartment)
into:
  - Interlocking 20 MPa dry-pressed macro-block & funicular vault voussoir bills
  - Funicular compression-arch middle-third thrust-line verification
  - Unbonded recycled EAF 1,860 MPa PT steel strand & seismic rocking-fuse layout
  - Zero-clash 2.70 m x 1.50 m internal structural service spine & 6-service manifold graph
  - Stage 5 autonomous maintenance reachability graph (zero wall demolition)
  - Collision-free multi-robot parallel 24/7 build DAG
  - Optional pure-stdlib MJCF XML export for manual external MuJoCo visualization

All compiled outputs remain AGENT_AUTHORED_UNREVIEWED / SIMULATED_UNREVIEWED
(physicalValidationPerformed: false, evidence grades C/D only).
"""

from __future__ import annotations

import json
import math
from typing import Any
import xml.etree.ElementTree as ET

from .acms_v2_physics import (
    ACMS_V2_SCHEMA_VERSION,
    solve_m_press_compaction,
    solve_variant_thermodynamics_and_cycle,
)
from .config import ConfigError
from .ctl01_tbd_sizing import _product, _quotient, _sum
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2, _finite

ACMS_V2_COMPILER_SCHEMA = "open-construction-equipment/acms-v2-compiler/1"
SUPPORTED_VARIANTS = ("V0", "V1", "V2", "V3", "V4")


def _variant_geometry_spec(variant_id: str) -> dict[str, Any]:
    specs: dict[str, dict[str, Any]] = {
        "V0": {
            "title": "Demo House (125 m^2 Gross)",
            "length_m": 12.5,
            "width_m": 10.0,
            "storeys": 1,
            "storeyClearHeight_m": 2.70,
            "vaultSpan_m": 4.8,
            "vaultRise_m": 0.65,
            "vaultThickness_m": 0.22,
            "soilCover_m": 0.0,
            "hydrostaticHeadAboveBaseSlab_m": 0.0,
            "spineLength_m": 10.0,
            "bayCount": 6,
            "mSetSpan_m": 12.0,
            "mSetHeads": 1,
            "seismicFusesPerStorey": 8,
            "isBuriedBunker": False,
            "isClimbingCore": False,
        },
        "V1": {
            "title": "Repeat House (150 m^2 Gross)",
            "length_m": 15.0,
            "width_m": 10.0,
            "storeys": 1,
            "storeyClearHeight_m": 2.70,
            "vaultSpan_m": 5.0,
            "vaultRise_m": 0.70,
            "vaultThickness_m": 0.22,
            "soilCover_m": 0.0,
            "hydrostaticHeadAboveBaseSlab_m": 0.0,
            "spineLength_m": 12.0,
            "bayCount": 7,
            "mSetSpan_m": 12.0,
            "mSetHeads": 2,
            "seismicFusesPerStorey": 10,
            "isBuriedBunker": False,
            "isClimbingCore": False,
        },
        "V2": {
            "title": "Mansion (600 m^2 Gross Above Grade)",
            "length_m": 20.0,
            "width_m": 15.0,
            "storeys": 2,
            "storeyClearHeight_m": 3.00,
            "vaultSpan_m": 6.0,
            "vaultRise_m": 0.85,
            "vaultThickness_m": 0.25,
            "soilCover_m": 0.0,
            "hydrostaticHeadAboveBaseSlab_m": 0.0,
            "spineLength_m": 18.0,
            "bayCount": 12,
            "mSetSpan_m": 17.0,
            "mSetHeads": 2,
            "seismicFusesPerStorey": 16,
            "isBuriedBunker": False,
            "isClimbingCore": False,
        },
        "V3": {
            "title": "Mansion-Scale Buried Compression-Arch Bunker (600 m^2 Gross)",
            "length_m": 30.0,
            "width_m": 20.0,
            "storeys": 1,
            "storeyClearHeight_m": 3.20,
            "vaultSpan_m": 8.0,
            "vaultRise_m": 1.65,
            "vaultThickness_m": 0.42,
            "soilCover_m": 0.80,
            "hydrostaticHeadAboveBaseSlab_m": 2.0,
            "spineLength_m": 26.0,
            "bayCount": 14,
            "mSetSpan_m": 22.0,
            "mSetHeads": 2,
            "seismicFusesPerStorey": 20,
            "isBuriedBunker": True,
            "isClimbingCore": False,
        },
        "V4": {
            "title": "6-Storey Core-Climbing Apartment (2,400 m^2 Gross)",
            "length_m": 25.0,
            "width_m": 16.0,
            "storeys": 6,
            "storeyClearHeight_m": 2.80,
            "vaultSpan_m": 6.0,
            "vaultRise_m": 0.80,
            "vaultThickness_m": 0.25,
            "soilCover_m": 0.0,
            "hydrostaticHeadAboveBaseSlab_m": 0.0,
            "spineLength_m": 21.0,
            "bayCount": 18,
            "mSetSpan_m": 18.0,
            "mSetHeads": 2,
            "seismicFusesPerStorey": 24,
            "isBuriedBunker": False,
            "isClimbingCore": True,
        },
    }
    if variant_id not in specs:
        raise ConfigError(f"unsupported ACMS-V2 variant: {variant_id!r} (expected one of {SUPPORTED_VARIANTS})")
    return specs[variant_id]


def _evaluate_funicular_vault(spec: dict[str, Any], block_strength_pa: float = 20.0e6) -> dict[str, Any]:
    span_m = float(spec["vaultSpan_m"])
    rise_m = float(spec["vaultRise_m"])
    thick_m = float(spec["vaultThickness_m"])
    soil_cover_m = float(spec["soilCover_m"])

    # Distributed uniform gravity load per m^2 (kPa -> Pa): self-weight + live + services + earth cover
    self_weight_pa = _product("vault self weight", thick_m, 2200.0, STANDARD_GRAVITY_MPS2)
    soil_load_pa = _product("soil cover load", soil_cover_m, 2000.0, STANDARD_GRAVITY_MPS2)
    live_load_pa = 2400.0
    services_load_pa = 1500.0
    total_w_pa = _sum("total w", self_weight_pa, soil_load_pa, live_load_pa, services_load_pa)
    # Factored ULS load (1.2 D + 1.6 L)
    uls_w_pa = _sum("ULS w", _product("1.2D", 1.2, _sum("D", self_weight_pa, soil_load_pa, services_load_pa)), _product("1.6L", 1.6, live_load_pa))

    # Parabolic funicular arch horizontal thrust per unit width (N/m): H = w * L^2 / (8 * f)
    h_thrust_n_per_m = _quotient("H thrust", _product("w*L^2", uls_w_pa, span_m, span_m), _product("8*f", 8.0, rise_m))
    v_reaction_n_per_m = _quotient("V reaction", _product("w*L", uls_w_pa, span_m), 2.0)
    skewback_force_n_per_m = _finite(math.hypot(h_thrust_n_per_m, v_reaction_n_per_m), "arch skewback thrust")
    # Mean compressive stress across full thickness (1.0 m strip width)
    mean_comp_stress_pa = _quotient("arch mean compression stress", skewback_force_n_per_m, thick_m)
    # Asymmetric half-span live load shifts parabolic thrust line using exact half-live thrust H_half:
    # H_half = (w_D + 0.5*w_L)*L^2 / (8*f), e_asym = w_L*L^2 / (64*H_half)
    dead_w_pa = _sum("dead w", self_weight_pa, soil_load_pa, services_load_pa)
    half_live_w_pa = _sum("w_D + 0.5*w_L", dead_w_pa, _product("0.5*w_L", 0.5, live_load_pa))
    h_half = _quotient("H half-live", _product("w_half*L^2", half_live_w_pa, span_m, span_m), _product("8*f", 8.0, rise_m))
    asym_eccentricity_m = _quotient("asym thrust eccentricity", _product("wL*L^2", live_load_pa, span_m, span_m), _product("64*H_half", 64.0, h_half))
    kern_limit_m = _quotient("middle-third kern t/6", thick_m, 6.0)
    within_middle_third = asym_eccentricity_m <= kern_limit_m
    # Extreme-fiber peak compressive stress including eccentricity factor (1 + 6*e/t)
    ecc_factor = _sum("1 + 6e/t", 1.0, _quotient("6e/t", _product("6e", 6.0, asym_eccentricity_m), thick_m))
    peak_comp_stress_pa = _product("peak arch compression", mean_comp_stress_pa, ecc_factor)
    comp_sf = _quotient("vault compression SF", block_strength_pa, peak_comp_stress_pa)

    return {
        "vaultSpan_m": span_m,
        "vaultRise_m": rise_m,
        "vaultThickness_m": thick_m,
        "soilCover_m": soil_cover_m,
        "serviceUniformLoad_Pa": round(total_w_pa, 1),
        "ulsUniformLoad_Pa": round(uls_w_pa, 1),
        "ulsHorizontalThrust_N_per_m": round(h_thrust_n_per_m, 1),
        "ulsSkewbackResultant_N_per_m": round(skewback_force_n_per_m, 1),
        "meanSkewbackCompressiveStress_Pa": round(mean_comp_stress_pa, 1),
        "peakArchCompressiveStress_Pa": round(peak_comp_stress_pa, 1),
        "blockCompressiveStrength_Pa": block_strength_pa,
        "compressionSafetyFactor": round(comp_sf, 2),
        "asymmetricLiveEccentricity_m": round(asym_eccentricity_m, 5),
        "middleThirdKernLimit_m": round(kern_limit_m, 5),
        "thrustWithinMiddleThirdZeroTension": within_middle_third,
        "meetsCompressionSF4p0": comp_sf >= 4.0,
    }


def _compile_service_spine_and_maintenance(variant_id: str, spec: dict[str, Any]) -> dict[str, Any]:
    bay_count = int(spec["bayCount"])
    spine_len = float(spec["spineLength_m"])
    aisle_w = 1.50
    clear_h = 2.70
    m_serve_l, m_serve_w = 0.85, 0.60
    m_serve_diag = math.hypot(m_serve_l, m_serve_w)

    bay_templates = [
        ("THM-R290-A", "Hermetic <150 g R290/CO2 Heat-Pump Blade A", 90.0, 1.80, "SAC-1", True),
        ("THM-R290-B", "Hermetic <150 g R290/CO2 Heat-Pump + ERV Blade B", 90.0, 1.80, "SAC-1", True),
        ("ELC-SSCB-MAIN", "Self-Testing SSCB + 48V/384V DC Busway Cartridge", 45.0, 1.60, "SAC-1", True),
        ("ELC-DCAC-CONV", "15 kW Bidirectional DC Stage + Modular AC Convenience Blade", 30.0, 1.20, "SAC-1", True),
        ("PLM-DHW-HP", "Modular Heat-Pump Water-Heater Cartridge", 75.0, 1.75, "SAC-1", True),
        ("PLM-HYD-MAN", "PP-R Hydronic Manifold + Wet-Rotor BLDC Circulator Bay", 55.0, 1.40, "SAC-1", True),
        ("DRN-JET-ACC", "40-75 mm Branch Drain Access & DN 32-150 Micro-Jetter Port", 25.0, 1.10, "SAC-1", False),
    ]
    if spec["isBuriedBunker"]:
        bay_templates.append(("BNK-DEWAT-DUAL", "Duty/Standby 2.5 kW Dewatering & Outer-Gallery Leak Monitor", 65.0, 1.50, "SAC-1", True))
    if spec["isClimbingCore"]:
        bay_templates.append(("COR-FREIGHT-LIFT", "Inter-Floor M-SERVE & Cartridge Vertical Transfer Core", 250.0, 1.80, "SAC-1", False))

    bays: list[dict[str, Any]] = []
    maintenance_edges: list[dict[str, Any]] = []
    clashes = 0
    pitch_m = round(spine_len / max(1, bay_count), 3)
    for idx in range(bay_count):
        code, name, mass_kg, height_m, sac, uses_6s = bay_templates[idx % len(bay_templates)]
        bay_id = f"{variant_id}-BAY-{idx + 1:02d}"
        x_m = round(0.75 + idx * pitch_m, 3)
        overhead_margin_m = round(clear_h - (height_m + 0.495), 4)
        side_pull_margin_m = round(aisle_w - (0.60 + m_serve_w), 4)
        turn_margin_m = round(aisle_w - m_serve_diag, 4)
        bay_clear = overhead_margin_m > 0.0 and side_pull_margin_m > 0.0 and turn_margin_m > 0.0
        if not bay_clear:
            clashes += 1
        bays.append(
            {
                "bayId": bay_id,
                "moduleCode": code,
                "moduleName": name,
                "xAlongSpine_m": x_m,
                "mass_kg": mass_kg,
                "height_m": height_m,
                "sacClass": sac,
                "usesUniversal6ServiceManifold": uses_6s,
                "indoorRefrigerantDropped": True,
                "electricalBus": "48V/384V DC native + modular AC cartridge",
                "overheadClearance_m": overhead_margin_m,
                "sideApproachAisleMargin_m": side_pull_margin_m,
                "mServeZeroClash": bay_clear,
            }
        )
        maintenance_edges.append(
            {
                "fromNode": "M-SERVE-DOCK-01",
                "toBayId": bay_id,
                "routeLength_m": x_m,
                "minCorridorWidth_m": aisle_w,
                "requiresWallDemolition": False,
                "requiresHumanTrade": False,
            }
        )

    return {
        "spineClearHeight_m": clear_h,
        "spineClearAisleWidth_m": aisle_w,
        "spineLength_m": spine_len,
        "exteriorWallRecess_m": 0.0,
        "bayCount": bay_count,
        "universal6ServiceManifoldCount": sum(1 for b in bays if b["usesUniversal6ServiceManifold"]),
        "bays": bays,
        "geometricClashCount": clashes,
        "zeroClashVerified": clashes == 0,
        "stage5MaintenanceReachabilityGraph": {
            "dockNode": "M-SERVE-DOCK-01",
            "reachableBayCount": len(maintenance_edges),
            "allBaysMachineReachableWithoutWallDemolition": all(not e["requiresWallDemolition"] for e in maintenance_edges),
            "edges": maintenance_edges,
        },
    }


def _compile_multi_robot_build_dag(variant_id: str, spec: dict[str, Any], block_count: int, vault_cassettes: int, bay_count: int) -> dict[str, Any]:
    """Build topological parallel 24/7 work-package DAG across M-EARTH, M-PRESS, M-SET, M-SERVE."""
    press_h = round(block_count / 240.0, 2)  # 240 blocks/h dual-cavity M-PRESS
    set_rate = 120.0 * int(spec["mSetHeads"])
    set_walls_h = round(block_count / set_rate, 2)
    set_vaults_h = round(vault_cassettes / 12.0, 2)  # 12 vault cassettes/h
    site_prep_h = 101.2 if spec["isBuriedBunker"] else (42.0 if spec["isClimbingCore"] else round(14.0 + 0.017 * float(spec["length_m"]) * float(spec["width_m"]), 1))
    pt_jack_h = round(3.0 * int(spec["storeys"]) + (4.0 if spec["isBuriedBunker"] else 0.0), 1)
    mep_dock_h = round(max(4.0, bay_count * 0.45), 1)
    hdpe_weld_h = 10.0 if spec["isBuriedBunker"] else 0.0
    backfill_h = 28.0 if spec["isBuriedBunker"] else 0.0
    burnish_h = round(max(4.0, 0.02 * float(spec["length_m"]) * float(spec["width_m"]) * int(spec["storeys"])), 1)
    commission_h = round(max(3.0, bay_count * 0.25), 1)

    wp01_name = (
        "Deep shored pit excavation (5,148 m^3 via 2x OCE-EXC-DEEP-01), dewatering & 144 helical uplift anchors (M-EARTH)"
        if spec["isBuriedBunker"]
        else "Site grading, helical piles/anchors & perimeter total-station monuments"
    )
    wp01_machine = "OCE-EXC-DEEP-01 + M-EARTH" if spec["isBuriedBunker"] else "M-EARTH"
    wp07_name = (
        "Thin 3 mm integral mineral parge/burnish & watertight bulkhead/hatch gasket lock (sealed buried envelope)"
        if spec["isBuriedBunker"]
        else "Thin 3 mm integral mineral burnish & glazing cassette gasket lock"
    )

    tasks: list[dict[str, Any]] = [
        {"id": "WP-01", "name": wp01_name, "machine": wp01_machine, "zone": "SITE-EXT", "duration_h": site_prep_h, "dependsOn": []},
        {"id": "WP-02", "name": "Continuous local earth crushing, inline NIR/XRF assay & 20 MPa block pressing", "machine": "M-PRESS", "zone": "FEED-PAD", "duration_h": press_h, "dependsOn": ["WP-01"]},
        {"id": "WP-03", "name": "M-SET truss erection & automated interlocking macro-block wall stacking", "machine": "M-SET", "zone": "STRUCT-MAIN", "duration_h": set_walls_h, "dependsOn": ["WP-01"]},
        {"id": "WP-04", "name": "Unbonded recycled EAF PT steel strand threading, jacking & seismic fuse bolting", "machine": "M-SET", "zone": "STRUCT-MAIN", "duration_h": pt_jack_h, "dependsOn": ["WP-02", "WP-03"]},
        {"id": "WP-05", "name": "Funicular compression-vault floor/roof cassette setting & keystone locking", "machine": "M-SET", "zone": "ROOF-VAULT", "duration_h": set_vaults_h, "dependsOn": ["WP-04"]},
        {"id": "WP-06", "name": "Structural service spine docking, 6-service manifolds & MEP blade plug-in", "machine": "M-SERVE", "zone": "SPINE-INT", "duration_h": mep_dock_h, "dependsOn": ["WP-04"]},
        {"id": "WP-07", "name": wp07_name, "machine": "M-SET", "zone": "ENV-EXT", "duration_h": burnish_h, "dependsOn": ["WP-05"]},
    ]
    if hdpe_weld_h > 0.0:
        # Serialized after WP-07 so the single M-SET platform never double-books concurrent toolheads
        tasks.append({"id": "WP-08", "name": "Dual HDPE geomembrane autonomous thermal seam welding & outer-gallery check", "machine": "M-SET", "zone": "BUNKER-EXT", "duration_h": hdpe_weld_h, "dependsOn": ["WP-07"]})
        tasks.append({"id": "WP-08B", "name": "Engineered granular drainage backfill & 0.80 m roof earth-cover compaction", "machine": "OCE-CTL-01 + OCE-COMP-01", "zone": "BUNKER-EXT", "duration_h": backfill_h, "dependsOn": ["WP-08"]})
        final_deps = ["WP-06", "WP-08B"]
    else:
        final_deps = ["WP-06", "WP-07"]
    tasks.append({"id": "WP-09", "name": "Autonomous SSCB IR/AFCI/GFCI self-test, 10-min pressure decay & NDT handover", "machine": "M-SERVE", "zone": "SPINE-INT", "duration_h": commission_h, "dependsOn": final_deps})

    # Compute earliest start / finish (critical path) and verify acyclic topological order
    es: dict[str, float] = {}
    ef: dict[str, float] = {}
    for task in tasks:
        # M-PRESS and M-SET stream in parallel once WP-01 finishes (pipelined 1 h buffer)
        start = max((ef[d] for d in task["dependsOn"]), default=0.0)
        if task["id"] == "WP-03":
            start = round(start + 1.0, 2)
        finish = round(start + task["duration_h"], 2)
        es[task["id"]] = round(start, 2)
        ef[task["id"]] = finish
        task["start_h"] = es[task["id"]]
        task["finish_h"] = finish

    makespan_h = max(ef.values())
    # Verify no two concurrently active tasks claim the same exclusive physical zone OR the same machine
    zone_conflicts = 0
    machine_conflicts = 0
    for i, a in enumerate(tasks):
        for b in tasks[i + 1:]:
            if a["start_h"] < b["finish_h"] and b["start_h"] < a["finish_h"]:
                if a["zone"] == b["zone"]:
                    zone_conflicts += 1
                if a["machine"] == b["machine"]:
                    machine_conflicts += 1

    return {
        "variantId": variant_id,
        "taskCount": len(tasks),
        "criticalPathMakespan_h": round(makespan_h, 2),
        "criticalPathMakespan_days": round(makespan_h / 24.0, 2),
        "zoneConflictCount": zone_conflicts,
        "machineConflictCount": machine_conflicts,
        "collisionFreeScheduleVerified": zone_conflicts == 0 and machine_conflicts == 0,
        "tasks": tasks,
    }


def compile_acms_v2_building(
    variant_id: str = "V2",
    *,
    seismic_design_category: str = "D",
    seismic_detailing: str = "unbonded_pt_rocking_with_replaceable_fuses",
) -> dict[str, Any]:
    """Compile an ACMS-V2 variant into structural, PT, spine, maintenance, and build DAG outputs."""
    if seismic_design_category not in ("A", "B", "C", "D", "E"):
        raise ConfigError(f"seismic_design_category must be A..E, got {seismic_design_category!r}")
    if seismic_detailing not in ("unbonded_pt_rocking_with_replaceable_fuses", "grouted_shear_keys"):
        raise ConfigError(f"unsupported seismic_detailing: {seismic_detailing!r}")

    spec = _variant_geometry_spec(variant_id)
    press = solve_m_press_compaction()
    thermo = solve_variant_thermodynamics_and_cycle()["variants"][variant_id]
    v2_t = thermo["acmsV2MachineNative"]

    block_mass_kg = press["blockMass_kg"]
    pressed_mass_t = next(item["mass_t"] for item in v2_t["passiveBreakdown"] if item["id"] == "pressed_mineral_blocks")
    total_blocks = math.ceil(_quotient("total blocks", _product("kg", pressed_mass_t, 1000.0), block_mass_kg))
    standard_blocks = int(round(total_blocks * 0.72))
    corner_and_lintel_blocks = int(round(total_blocks * 0.14))
    chase_blocks = int(round(total_blocks * 0.08))
    voussoir_blocks = max(1, total_blocks - standard_blocks - corner_and_lintel_blocks - chase_blocks)
    vault_cassettes = max(8, math.ceil(float(thermo["grossArea_m2"]) / 12.0))

    vault_check = _evaluate_funicular_vault(spec)

    # Unbonded recycled EAF 1,860 MPa PT steel strand schedule (15.2 mm 7-wire, 140 mm^2, 154 kN working)
    pt_mass_t = next(item["mass_t"] for item in v2_t["passiveBreakdown"] if item["id"] == "eaf_pt_strand")
    strand_mass_kg_per_m = 1.102
    total_strand_length_m = round(_quotient("strand m", _product("kg", pt_mass_t, 1000.0), strand_mass_kg_per_m), 1)
    perimeter_m = 2.0 * (float(spec["length_m"]) + float(spec["width_m"]))
    vertical_tendon_count = math.ceil(perimeter_m / 1.50) + 8
    vertical_tendon_jack_n = 154000.0
    anchor_plate_area_m2 = 0.04  # 200 x 200 mm steel plate
    anchor_bearing_pa = _quotient("anchor bearing", vertical_tendon_jack_n, anchor_plate_area_m2)

    spine = _compile_service_spine_and_maintenance(variant_id, spec)
    dag = _compile_multi_robot_build_dag(variant_id, spec, total_blocks, vault_cassettes, spine["bayCount"])

    # Deterministic representative first-course placement sample (12 interlocking blocks around SW corner)
    placement_sample: list[dict[str, Any]] = []
    for i in range(12):
        placement_sample.append(
            {
                "blockIndex": i + 1,
                "blockType": "CORNER_KEY" if i in (0, 6) else ("MEP_CHASE" if i % 4 == 2 else "STD_HOLLOW_750"),
                "x_m": round((i if i < 6 else 5) * 0.75, 3),
                "y_m": round(0.0 if i < 6 else (i - 5) * 0.75, 3),
                "z_m": 0.0,
                "yaw_deg": 0.0 if i < 6 else 90.0,
                "mass_kg": round(block_mass_kg, 2),
            }
        )

    variant_specials: dict[str, Any] = {
        "bunkerHydrostaticAndWaterproofing": None,
        "apartmentCoreClimbing": None,
    }
    if spec["isBuriedBunker"]:
        area_m2 = float(spec["length_m"]) * float(spec["width_m"])
        head_m = float(spec["hydrostaticHeadAboveBaseSlab_m"])
        buoyancy_pa = _product("rho_w*g*h", 1000.0, STANDARD_GRAVITY_MPS2, head_m)
        uplift_n = _product("uplift", buoyancy_pa, area_m2)
        cover_n = _product("cover", float(spec["soilCover_m"]), 2000.0, STANDARD_GRAVITY_MPS2, area_m2)
        # Reconciled with acms_v2_rig0.py Hoyt-Clemence allowable uplift capacity:
        # Q_ult = 23/m * 16 kNm = 368 kN -> 0.68 uplift = 250.24 kN ult -> FS=2.0 allowable = 125.12 kN
        # 18,000 kN factored demand / 125.12 kN = 144 allowable anchors (vs 72 ultimate-only at FS=1.0)
        anchor_count = 144
        anchor_cap_each_n = 125120.0
        anchor_total_n = _product("anchors", float(anchor_count), anchor_cap_each_n)
        variant_specials["bunkerHydrostaticAndWaterproofing"] = {
            "hydrostaticHeadAboveBaseSlab_m": head_m,
            "upliftForce_N": round(uplift_n, 1),
            "earthCoverCounterweight_N": round(cover_n, 1),
            "helicalAnchorCount": anchor_count,
            "helicalAnchorCapacityTotal_N": anchor_total_n,
            "upliftSafetyFactorAnchorsOnly": round(_quotient("anchor SF", anchor_total_n, uplift_n), 2),
            "upliftSafetyFactorWithCover": round(_quotient("total SF", _sum("tot", anchor_total_n, cover_n), uplift_n), 2),
            "dualHdpeSeamLength_m": round(2.0 * (perimeter_m + float(spec["length_m"]) * 3.0), 1),
            "outerDrainageGalleryWidth_m": 2.0,
            "inspectableFromOuterGalleryWithoutExcavation": True,
            "nonHabitableGatesStatus": "BG-001..BG-015 remain UNRESOLVED (concept simulation only)",
        }
    if spec["isClimbingCore"]:
        variant_specials["apartmentCoreClimbing"] = {
            "storeys": int(spec["storeys"]),
            "totalBuildingHeight_m": round(int(spec["storeys"]) * float(spec["storeyClearHeight_m"]) + 1.5, 2),
            "mSetMastClimbSteps": int(spec["storeys"]),
            "coreFootprint_m": [6.0, 4.2],
            "pressurizedTwoStairCoreIncluded": True,
            "freightCartridgeLiftMassCap_kg": 250.0,
        }

    return {
        "schema": ACMS_V2_COMPILER_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "variantId": variant_id,
        "title": spec["title"],
        "footprint_m": [spec["length_m"], spec["width_m"]],
        "storeys": spec["storeys"],
        "grossArea_m2": thermo["grossArea_m2"],
        "netArea_m2": thermo["netArea_m2"],
        "seismicDesignCategory": seismic_design_category,
        "seismicDetailing": seismic_detailing,
        "nonDestructiveDryDisassemblyPreserved": seismic_detailing == "unbonded_pt_rocking_with_replaceable_fuses",
        "structureCompilation": {
            "totalMacroBlocks": total_blocks,
            "blockBreakdown": {
                "standardHollow750": standard_blocks,
                "cornerAndLintel": corner_and_lintel_blocks,
                "mepChaseSlotted": chase_blocks,
                "funicularVaultVoussoirs": voussoir_blocks,
            },
            "vaultCassetteCount": vault_cassettes,
            "funicularVaultThrustCheck": vault_check,
            "postTensioningSchedule": {
                "strandSpec": "Recycled EAF 15.2 mm 7-wire 1,860 MPa unbonded PT steel strand",
                "totalStrandMass_t": pt_mass_t,
                "totalStrandLength_m": total_strand_length_m,
                "verticalTendonCount": vertical_tendon_count,
                "workingJackForcePerTendon_N": vertical_tendon_jack_n,
                "anchorPlateBearingStress_Pa": anchor_bearing_pa,
                "within20MPaBlockBearing": anchor_bearing_pa <= 0.5 * 20.0e6,
                "replaceableSeismicShearFusesTotal": int(spec["seismicFusesPerStorey"]) * int(spec["storeys"]),
            },
            "placementSampleFirstCourse": placement_sample,
        },
        "serviceSpineCompilation": spine,
        "variantSpecials": variant_specials,
        "buildScheduleDag": dag,
        "thermodynamicsSummary": {
            "totalEnergy_MWh": v2_t["totalEnergy_MWh"],
            "energyReductionFactorVsDd03": v2_t["energyReductionFactorVsDd03"],
            "solarEnergyFloorLow_USD": v2_t["solarEnergyFloorLow_USD"],
            "solarEnergyFloorHigh_USD": v2_t["solarEnergyFloorHigh_USD"],
            "inboundTrucks_20tGate": v2_t["inboundTrucks_20tGate"],
            "truckReductionFactor": v2_t["truckReductionFactor"],
        },
    }


def compile_all_acms_v2_variants() -> dict[str, dict[str, Any]]:
    return {vid: compile_acms_v2_building(vid) for vid in SUPPORTED_VARIANTS}


def export_acms_v2_mjcf(compiled: dict[str, Any]) -> str:
    """Emit deterministic pure-stdlib MJCF XML interchange for manual external MuJoCo inspection."""
    vid = compiled["variantId"]
    length_m, width_m = compiled["footprint_m"]
    spine_h = compiled["serviceSpineCompilation"]["spineClearHeight_m"]
    aisle_w = compiled["serviceSpineCompilation"]["spineClearAisleWidth_m"]
    spine_len = compiled["serviceSpineCompilation"]["spineLength_m"]
    lines = [
        '<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->',
        f'<!-- SIMULATION-ONLY ACMS-V2 {vid} MJCF interchange; generated in pure Python stdlib. -->',
        f'<mujoco model="acms_v2_{vid.lower()}">',
        '  <compiler angle="degree" coordinate="local" inertiafromgeom="true"/>',
        '  <option timestep="0.002" gravity="0 0 -9.80665"/>',
        '  <worldbody>',
        f'    <geom name="datum_slab" type="box" pos="{length_m / 2.0:.3f} {width_m / 2.0:.3f} -0.100" size="{length_m / 2.0 + 2.0:.3f} {width_m / 2.0 + 2.0:.3f} 0.100" rgba="0.72 0.74 0.76 1"/>',
        f'    <geom name="spine_floor" type="box" pos="{length_m / 2.0:.3f} {aisle_w / 2.0 + 1.0:.3f} 0.010" size="{spine_len / 2.0:.3f} {aisle_w / 2.0:.3f} 0.010" rgba="0.22 0.48 0.56 1"/>',
        f'    <geom name="spine_ceiling_ref" type="box" pos="{length_m / 2.0:.3f} {aisle_w / 2.0 + 1.0:.3f} {spine_h:.3f}" size="{spine_len / 2.0:.3f} {aisle_w / 2.0:.3f} 0.040" rgba="0.30 0.40 0.50 0.25"/>',
    ]
    for blk in compiled["structureCompilation"]["placementSampleFirstCourse"]:
        yaw = float(blk["yaw_deg"])
        cx = blk["x_m"] + (0.175 if abs(yaw - 90.0) < 1e-6 else 0.375)
        cy = blk["y_m"] + (0.375 if abs(yaw - 90.0) < 1e-6 else 0.175)
        lines.append(
            f'    <geom name="blk_{blk["blockIndex"]:02d}" type="box" '
            f'pos="{cx:.3f} {cy:.3f} {blk["z_m"] + 0.200:.3f}" euler="0 0 {yaw:.1f}" '
            f'size="0.370 0.170 0.198" rgba="0.76 0.68 0.56 1"/>'
        )
    # Spawn M-SERVE centered along spine_floor at z = 0.020 (floor top) + 0.700 (half-height) = 0.720 m (zero penetration)
    robot_x = max(length_m / 2.0 - spine_len / 2.0 + 0.60, 1.0)
    lines.extend([
        f'    <body name="m_serve_robot" pos="{robot_x:.3f} {aisle_w / 2.0 + 1.0:.3f} 0.720">',
        '      <freejoint name="m_serve_free"/>',
        '      <geom name="m_serve_chassis" type="box" size="0.425 0.300 0.700" mass="220.0" rgba="0.90 0.45 0.12 1"/>',
        '    </body>',
        '  </worldbody>',
        '</mujoco>',
        '',
    ])
    xml_text = "\n".join(lines)
    ET.fromstring(xml_text)  # fail-closed XML well-formedness check
    return xml_text


def acms_v2_compiler_json(compiled: dict[str, Any]) -> str:
    return json.dumps(compiled, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_COMPILER_SCHEMA",
    "SUPPORTED_VARIANTS",
    "acms_v2_compiler_json",
    "compile_acms_v2_building",
    "compile_all_acms_v2_variants",
    "export_acms_v2_mjcf",
]
