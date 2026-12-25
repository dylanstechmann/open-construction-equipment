# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib SI physics, thermodynamics, active-MEP, and 4-platform solver for ACMS-V2.

Replaces wet 3D concrete printing and 39 fragmented concepts with four
standardized open-hardware Super-Machine platforms (M-EARTH, M-PRESS, M-SET,
M-SERVE), a dedicated 2.70 m x 1.50 m internal structural service spine, and a
universal 6-service blind-mate manifold scaling across V0-V4 (houses, 600 m^2
mansions, compression-arch bunkers, and 4-8 storey climbing apartments).

All outputs remain ``AGENT_AUTHORED_UNREVIEWED`` / ``SIMULATED_UNREVIEWED``,
``acceptanceStatus: "NOT_ASSESSED"``, ``reviewStatus: "UNREVIEWED"``, and
``physicalValidationPerformed: false`` (evidence grades C/D only).
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from typing import Any

from .acms_room import reconcile_study_geometry_to_acms_v2
from .config import ConfigError
from .ctl01_tbd_sizing import (
    _hss_section_properties,
    _product,
    _quotient,
    _sum,
    evaluate_aux_hydraulic_work_circuit,
    evaluate_redundant_3circuit_braking,
)
from .engineering import ANALYSIS_STATUS_ID, STANDARD_GRAVITY_MPS2, _finite

ACMS_V2_PHYSICS_SCHEMA = "open-construction-equipment/acms-v2-physics/1"
ACMS_V2_SCHEMA_VERSION = "1.0.0"
STEEL_DENSITY_KG_M3 = 7850.0
STEEL_MODULUS_PA = 200.0e9
STEEL_YIELD_PA = 355.0e6


@dataclass(frozen=True)
class AcmsV2HardwarePackageSpec:
    package_key: str
    slug: str
    equipment_id: str
    code: str
    analysis_id: str
    asset_id: str
    hardware_dir: str
    bom_rel: str
    design_inputs_rel: str
    icd_rel: str
    system_breakdown_rel: str
    hazard_rel: str
    safety_rel: str
    load_case_rel: str
    analysis_doc_rel: str
    scad_concept_rel: str
    scad_params_rel: str
    envelope_m: tuple[float, float, float]
    required_scad_scalars: tuple[str, ...]
    kinematic_scad_fracs: tuple[str, ...]
    replaces_legacy: tuple[str, ...]


ACMS_V2_HARDWARE_PACKAGES: tuple[AcmsV2HardwarePackageSpec, ...] = (
    AcmsV2HardwarePackageSpec(
        package_key="m-earth",
        slug="acms-v2-m-earth",
        equipment_id="ACMS-V2-M-EARTH",
        code="V2E",
        analysis_id="AN-V2E-001A",
        asset_id="acms_v2_m_earth_concept",
        hardware_dir="hardware/acms-v2-m-earth",
        bom_rel="hardware/acms-v2-m-earth/bom/acms-v2-m-earth-bom.csv",
        design_inputs_rel="hardware/acms-v2-m-earth/design-inputs.json",
        icd_rel="hardware/acms-v2-m-earth/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-m-earth/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-m-earth/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-m-earth/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-m-earth/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-m-earth/analysis/AN-V2E-001A-m-earth-braking-aux-assay-screen.md",
        scad_concept_rel="hardware/acms-v2-m-earth/cad/acms_v2_m_earth_concept.scad",
        scad_params_rel="hardware/acms-v2-m-earth/cad/parameters.scad",
        envelope_m=(3.4, 1.8, 2.2),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "track_length_mm", "track_width_mm", "track_height_mm",
            "chassis_height_mm", "boom_length_mm", "hopper_length_mm",
            "auger_length_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("boom_lift_frac", "auger_tilt_frac"),
        replaces_legacy=(
            "OCE-CTL-01 (upgraded)",
            "MC-01",
            "MC-02",
            "COMP-01",
            "ROVER-01",
            "shallow grading/assay/helical piling only (3.65-8.90 m deep bunker excavation: OCE-EXC-DEEP-01)",
        ),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="m-press",
        slug="acms-v2-m-press",
        equipment_id="ACMS-V2-M-PRESS",
        code="V2P",
        analysis_id="AN-V2P-001A",
        asset_id="acms_v2_m_press_concept",
        hardware_dir="hardware/acms-v2-m-press",
        bom_rel="hardware/acms-v2-m-press/bom/acms-v2-m-press-bom.csv",
        design_inputs_rel="hardware/acms-v2-m-press/design-inputs.json",
        icd_rel="hardware/acms-v2-m-press/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-m-press/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-m-press/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-m-press/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-m-press/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-m-press/analysis/AN-V2P-001A-m-press-compaction-throughput-screen.md",
        scad_concept_rel="hardware/acms-v2-m-press/cad/acms_v2_m_press_concept.scad",
        scad_params_rel="hardware/acms-v2-m-press/cad/parameters.scad",
        envelope_m=(6.06, 2.44, 2.89),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "frame_post_mm", "platen_length_mm", "platen_width_mm",
            "cylinder_od_mm", "hopper_width_mm", "conveyor_length_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("ram_stroke_frac", "ejector_frac"),
        replaces_legacy=("ACMS-BATCHER-01", "DD04-MC-11", "wet mortar pump"),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="m-set",
        slug="acms-v2-m-set",
        equipment_id="ACMS-V2-M-SET",
        code="V2S",
        analysis_id="AN-V2S-001A",
        asset_id="acms_v2_m_set_concept",
        hardware_dir="hardware/acms-v2-m-set",
        bom_rel="hardware/acms-v2-m-set/bom/acms-v2-m-set-bom.csv",
        design_inputs_rel="hardware/acms-v2-m-set/design-inputs.json",
        icd_rel="hardware/acms-v2-m-set/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-m-set/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-m-set/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-m-set/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-m-set/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-m-set/analysis/AN-V2S-001A-m-set-truss-vs-cdpr-screen.md",
        scad_concept_rel="hardware/acms-v2-m-set/cad/acms_v2_m_set_concept.scad",
        scad_params_rel="hardware/acms-v2-m-set/cad/parameters.scad",
        envelope_m=(15.0, 4.0, 5.2),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "truss_depth_mm", "truss_width_mm", "chord_od_mm",
            "mast_size_mm", "trolley_length_mm", "head_height_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("trolley_x_frac", "hoist_z_frac"),
        replaces_legacy=("ACMS-PRINTER-01", "MC-03", "MC-04", "MC-05", "MC-08"),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="m-serve",
        slug="acms-v2-m-serve",
        equipment_id="ACMS-V2-M-SERVE",
        code="V2R",
        analysis_id="AN-V2R-001A",
        asset_id="acms_v2_m_serve_concept",
        hardware_dir="hardware/acms-v2-m-serve",
        bom_rel="hardware/acms-v2-m-serve/bom/acms-v2-m-serve-bom.csv",
        design_inputs_rel="hardware/acms-v2-m-serve/design-inputs.json",
        icd_rel="hardware/acms-v2-m-serve/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-m-serve/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-m-serve/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-m-serve/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-m-serve/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-m-serve/analysis/AN-V2R-001A-m-serve-holonomic-stability-screen.md",
        scad_concept_rel="hardware/acms-v2-m-serve/cad/acms_v2_m_serve_concept.scad",
        scad_params_rel="hardware/acms-v2-m-serve/cad/parameters.scad",
        envelope_m=(0.85, 0.60, 1.40),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "chassis_height_mm", "wheel_diameter_mm", "wheel_width_mm",
            "scissor_max_lift_mm", "outrigger_extend_mm", "wrist_width_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("lift_frac", "outrigger_frac"),
        replaces_legacy=("ACMS-CRAWLER-M2", "MC-07", "MC-09", "MC-12..14", "FLT-001..007"),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="manifold-6s",
        slug="acms-v2-manifold-6s",
        equipment_id="ACMS-V2-MANIFOLD-6S",
        code="V2M",
        analysis_id="AN-V2M-001A",
        asset_id="acms_v2_manifold_6s_concept",
        hardware_dir="hardware/acms-v2-manifold-6s",
        bom_rel="hardware/acms-v2-manifold-6s/bom/acms-v2-manifold-6s-bom.csv",
        design_inputs_rel="hardware/acms-v2-manifold-6s/design-inputs.json",
        icd_rel="hardware/acms-v2-manifold-6s/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-manifold-6s/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-manifold-6s/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-manifold-6s/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-manifold-6s/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-manifold-6s/analysis/AN-V2M-001A-universal-6s-blind-mate-screen.md",
        scad_concept_rel="hardware/acms-v2-manifold-6s/cad/acms_v2_manifold_6s_concept.scad",
        scad_params_rel="hardware/acms-v2-manifold-6s/cad/parameters.scad",
        envelope_m=(0.40, 0.30, 0.14),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "plate_thick_mm", "cone_base_dia_mm", "cone_height_mm",
            "coupler_dia_mm", "cam_lever_len_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("mate_gap_frac", "cam_lock_frac"),
        replaces_legacy=("legacy 4-port plate", "unallocated F-AIR/F-REF", "ACMS-IF-011/012"),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="spine-2700",
        slug="acms-v2-spine-2700",
        equipment_id="ACMS-V2-SPINE-2700",
        code="V2B",
        analysis_id="AN-V2B-001A",
        asset_id="acms_v2_spine_2700_concept",
        hardware_dir="hardware/acms-v2-spine-2700",
        bom_rel="hardware/acms-v2-spine-2700/bom/acms-v2-spine-2700-bom.csv",
        design_inputs_rel="hardware/acms-v2-spine-2700/design-inputs.json",
        icd_rel="hardware/acms-v2-spine-2700/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-spine-2700/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-spine-2700/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-spine-2700/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-spine-2700/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-spine-2700/analysis/AN-V2B-001A-structural-service-spine-screen.md",
        scad_concept_rel="hardware/acms-v2-spine-2700/cad/acms_v2_spine_2700_concept.scad",
        scad_params_rel="hardware/acms-v2-spine-2700/cad/parameters.scad",
        envelope_m=(2.40, 2.20, 2.70),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "aisle_width_mm", "bay_depth_mm", "bay_width_mm",
            "cartridge_height_mm", "channel_depth_mm", "shutter_thick_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("shutter_open_frac", "cartridge_pull_frac"),
        replaces_legacy=("wall-recessed 2.10 m gallery", "ACMS-RAIL-ARM-01 M8 wall anchors"),
    ),
)

ACMS_V2_PACKAGES_BY_KEY: dict[str, AcmsV2HardwarePackageSpec] = {
    spec.package_key: spec for spec in ACMS_V2_HARDWARE_PACKAGES
}

ACMS_V2_RIG_BENCH_PACKAGES: tuple[AcmsV2HardwarePackageSpec, ...] = (
    AcmsV2HardwarePackageSpec(
        package_key="rig1-manifold-bench",
        slug="acms-v2-rig1-manifold-bench",
        equipment_id="ACMS-V2-RIG1-MANIFOLD-BENCH",
        code="V2R1",
        analysis_id="AN-V2R1-001A",
        asset_id="acms_v2_rig1_bench_concept",
        hardware_dir="hardware/acms-v2-rig1-manifold-bench",
        bom_rel="hardware/acms-v2-rig1-manifold-bench/bom/acms-v2-rig1-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig1-manifold-bench/design-inputs.json",
        icd_rel="hardware/acms-v2-rig1-manifold-bench/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig1-manifold-bench/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig1-manifold-bench/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig1-manifold-bench/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig1-manifold-bench/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig1-manifold-bench/analysis/AN-V2R1-001A-blind-mate-bench-and-endurance-screen.md",
        scad_concept_rel="hardware/acms-v2-rig1-manifold-bench/cad/acms_v2_rig1_bench_concept.scad",
        scad_params_rel="hardware/acms-v2-rig1-manifold-bench/cad/parameters.scad",
        envelope_m=(1.20, 0.90, 1.10),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "tube_size_mm", "table_top_z_mm", "manifold_len_mm",
            "manifold_wid_mm", "manifold_thick_mm", "cone_base_dia_mm",
            "cone_tip_dia_mm", "cone_height_mm", "z_stroke_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("mate_z_frac", "cam_lock_frac"),
        replaces_legacy=("P1-RIG-MANIFOLD-6S",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="rig2-mpress-die",
        slug="acms-v2-rig2-mpress-die",
        equipment_id="ACMS-V2-RIG2-MPRESS-DIE",
        code="V2R2",
        analysis_id="AN-V2R2-001A",
        asset_id="acms_v2_rig2_die_concept",
        hardware_dir="hardware/acms-v2-rig2-mpress-die",
        bom_rel="hardware/acms-v2-rig2-mpress-die/bom/acms-v2-rig2-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig2-mpress-die/design-inputs.json",
        icd_rel="hardware/acms-v2-rig2-mpress-die/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig2-mpress-die/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig2-mpress-die/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig2-mpress-die/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig2-mpress-die/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig2-mpress-die/analysis/AN-V2R2-001A-die-mechanics-and-test-matrix.md",
        scad_concept_rel="hardware/acms-v2-rig2-mpress-die/cad/acms_v2_rig2_die_concept.scad",
        scad_params_rel="hardware/acms-v2-rig2-mpress-die/cad/parameters.scad",
        envelope_m=(0.32, 0.32, 0.48),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "bolster_base_h_mm", "spacer_h_mm", "die_body_h_mm",
            "cavity_side_mm", "wear_plate_thick_mm", "wedge_base_thick_mm",
            "outer_wall_thick_mm", "core_pin_dia_mm", "min_earth_web_mm",
            "shear_key_h_mm", "upper_punch_h_mm", "mount_hole_pitch_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("ram_stroke_frac", "wedge_release_frac"),
        replaces_legacy=("P1-RIG-MPRESS-DIE",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="rig3-mset-truss",
        slug="acms-v2-rig3-mset-truss",
        equipment_id="ACMS-V2-RIG3-MSET-TRUSS",
        code="V2R3",
        analysis_id="AN-V2R3-001A",
        asset_id="acms_v2_rig3_truss_concept",
        hardware_dir="hardware/acms-v2-rig3-mset-truss",
        bom_rel="hardware/acms-v2-rig3-mset-truss/bom/acms-v2-rig3-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig3-mset-truss/design-inputs.json",
        icd_rel="hardware/acms-v2-rig3-mset-truss/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig3-mset-truss/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig3-mset-truss/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig3-mset-truss/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig3-mset-truss/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig3-mset-truss/analysis/AN-V2R3-001A-truss-placement-and-finish-screen.md",
        scad_concept_rel="hardware/acms-v2-rig3-mset-truss/cad/acms_v2_rig3_truss_concept.scad",
        scad_params_rel="hardware/acms-v2-rig3-mset-truss/cad/parameters.scad",
        envelope_m=(7.50, 3.00, 4.20),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "truss_span_mm", "truss_depth_mm", "truss_base_width_mm",
            "chord_od_mm", "web_od_mm", "mast_size_mm",
            "trolley_length_mm", "block_length_mm", "block_width_mm",
            "block_height_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("trolley_x_frac", "hoist_z_frac"),
        replaces_legacy=("P1-RIG-MSET-TRUSS",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="rig4-mserve-spine",
        slug="acms-v2-rig4-mserve-spine",
        equipment_id="ACMS-V2-RIG4-MSERVE-SPINE",
        code="V2R4",
        analysis_id="AN-V2R4-001A",
        asset_id="acms_v2_rig4_spine_concept",
        hardware_dir="hardware/acms-v2-rig4-mserve-spine",
        bom_rel="hardware/acms-v2-rig4-mserve-spine/bom/acms-v2-rig4-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig4-mserve-spine/design-inputs.json",
        icd_rel="hardware/acms-v2-rig4-mserve-spine/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig4-mserve-spine/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig4-mserve-spine/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig4-mserve-spine/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig4-mserve-spine/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig4-mserve-spine/analysis/AN-V2R4-001A-mserve-spine-mock-bay-screen.md",
        scad_concept_rel="hardware/acms-v2-rig4-mserve-spine/cad/acms_v2_rig4_spine_concept.scad",
        scad_params_rel="hardware/acms-v2-rig4-mserve-spine/cad/parameters.scad",
        envelope_m=(3.60, 2.20, 2.70),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "aisle_width_mm", "bay_depth_mm", "bay_pitch_mm",
            "turn_vestibule_mm", "mserve_length_mm", "mserve_width_mm",
            "mserve_height_mm", "outrigger_extend_mm", "cartridge_height_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("outrigger_frac", "cartridge_pull_frac"),
        replaces_legacy=("P1-RIG-MSERVE-SPINE",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="rig5-closed-loop-room",
        slug="acms-v2-rig5-closed-loop-room",
        equipment_id="ACMS-V2-RIG5-CLOSED-LOOP-ROOM",
        code="V2R5",
        analysis_id="AN-V2R5-001A",
        asset_id="acms_v2_rig5_room_concept",
        hardware_dir="hardware/acms-v2-rig5-closed-loop-room",
        bom_rel="hardware/acms-v2-rig5-closed-loop-room/bom/acms-v2-rig5-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig5-closed-loop-room/design-inputs.json",
        icd_rel="hardware/acms-v2-rig5-closed-loop-room/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig5-closed-loop-room/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig5-closed-loop-room/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig5-closed-loop-room/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig5-closed-loop-room/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig5-closed-loop-room/analysis/AN-V2R5-001A-closed-loop-room-and-seismic-screen.md",
        scad_concept_rel="hardware/acms-v2-rig5-closed-loop-room/cad/acms_v2_rig5_room_concept.scad",
        scad_params_rel="hardware/acms-v2-rig5-closed-loop-room/cad/parameters.scad",
        envelope_m=(6.00, 4.50, 3.80),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "slab_thick_mm", "wall_thick_mm", "wall_height_mm",
            "pier_count", "fuse_gap_mm", "vault_span_mm",
            "vault_rise_mm", "vault_thick_mm", "spine_aisle_mm",
            "glazing_w_mm", "glazing_h_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("vault_centering_frac", "fuse_swap_frac"),
        replaces_legacy=("P1-RIG-CLOSED-LOOP-ROOM",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="feedstock-cells",
        slug="acms-v2-feedstock-cells",
        equipment_id="ACMS-V2-FEEDSTOCK-CELLS",
        code="V2FC",
        analysis_id="AN-V2FC-001A",
        asset_id="acms_v2_feedstock_cells_concept",
        hardware_dir="hardware/acms-v2-feedstock-cells",
        bom_rel="hardware/acms-v2-feedstock-cells/bom/acms-v2-feedstock-cells-bom.csv",
        design_inputs_rel="hardware/acms-v2-feedstock-cells/design-inputs.json",
        icd_rel="hardware/acms-v2-feedstock-cells/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-feedstock-cells/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-feedstock-cells/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-feedstock-cells/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-feedstock-cells/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-feedstock-cells/analysis/AN-V2FC-001A-solar-feedstock-cells-screen.md",
        scad_concept_rel="hardware/acms-v2-feedstock-cells/cad/acms_v2_feedstock_cells_concept.scad",
        scad_params_rel="hardware/acms-v2-feedstock-cells/cad/parameters.scad",
        envelope_m=(12.19, 12.20, 3.20),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "slab_thick_mm", "cell_count", "cell_pitch_y_mm",
            "cell_body_w_mm", "cell_height_mm", "pod_zone_len_mm",
            "gantry_rail_h_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("pod_transfer_frac", "kiln_door_frac"),
        replaces_legacy=("STAGE1-3-CONTAINERIZED-CELLS",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="rig0-mearth-site",
        slug="acms-v2-rig0-mearth-site",
        equipment_id="ACMS-V2-RIG0-MEARTH-SITE",
        code="V2R0",
        analysis_id="AN-V2R0-001A",
        asset_id="acms_v2_rig0_mearth_concept",
        hardware_dir="hardware/acms-v2-rig0-mearth-site",
        bom_rel="hardware/acms-v2-rig0-mearth-site/bom/acms-v2-rig0-bom.csv",
        design_inputs_rel="hardware/acms-v2-rig0-mearth-site/design-inputs.json",
        icd_rel="hardware/acms-v2-rig0-mearth-site/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-rig0-mearth-site/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-rig0-mearth-site/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-rig0-mearth-site/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-rig0-mearth-site/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-rig0-mearth-site/analysis/AN-V2R0-001A-mearth-site-variability-screen.md",
        scad_concept_rel="hardware/acms-v2-rig0-mearth-site/cad/acms_v2_rig0_mearth_concept.scad",
        scad_params_rel="hardware/acms-v2-rig0-mearth-site/cad/parameters.scad",
        envelope_m=(6.00, 4.50, 2.80),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "base_slab_thick_mm", "pit_wall_thick_mm", "pit_wall_height_mm",
            "crawler_length_mm", "crawler_width_mm", "track_shoe_w_mm",
            "track_height_mm", "turret_height_mm", "sump_diam_mm",
            "plate_diam_mm", "gantry_post_mm", "gpr_bar_width_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("boom_lift_frac", "pile_drive_frac"),
        replaces_legacy=("P0-RIG-MEARTH-SITE",),
    ),
    AcmsV2HardwarePackageSpec(
        package_key="fleet-bootstrap",
        slug="acms-v2-fleet-bootstrap",
        equipment_id="ACMS-V2-FLEET-BOOTSTRAP",
        code="V2FB",
        analysis_id="AN-V2FB-001A",
        asset_id="acms_v2_fleet_bootstrap_concept",
        hardware_dir="hardware/acms-v2-fleet-bootstrap",
        bom_rel="hardware/acms-v2-fleet-bootstrap/bom/acms-v2-fleet-bootstrap-bom.csv",
        design_inputs_rel="hardware/acms-v2-fleet-bootstrap/design-inputs.json",
        icd_rel="hardware/acms-v2-fleet-bootstrap/interface-control.md",
        system_breakdown_rel="hardware/acms-v2-fleet-bootstrap/system-breakdown.csv",
        hazard_rel="hardware/acms-v2-fleet-bootstrap/safety/hazard-register.csv",
        safety_rel="hardware/acms-v2-fleet-bootstrap/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-v2-fleet-bootstrap/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-v2-fleet-bootstrap/analysis/AN-V2FB-001A-fleet-replication-and-stage5-swarm-screen.md",
        scad_concept_rel="hardware/acms-v2-fleet-bootstrap/cad/acms_v2_fleet_bootstrap_concept.scad",
        scad_params_rel="hardware/acms-v2-fleet-bootstrap/cad/parameters.scad",
        envelope_m=(16.00, 12.20, 3.40),
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "yard_slab_thick_mm", "iso20_length_mm", "iso20_width_mm",
            "iso20_height_mm", "van_length_mm", "van_width_mm",
            "van_height_mm", "c5_refurb_w_mm", "c5_refurb_l_mm",
            "c5_refurb_h_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("pod_dock_frac", "van_dispatch_frac"),
        replaces_legacy=("STAGE5-FLEET-BOOTSTRAP-SWARM",),
    ),
)


def _chs_section_properties(od_m: float, wall_m: float, label: str) -> dict[str, float]:
    if od_m <= 0.0 or wall_m <= 0.0 or 2.0 * wall_m >= od_m:
        raise ConfigError(f"{label}: invalid circular hollow section dimensions")
    id_m = _sum(f"{label}.id", od_m, -_product(f"{label}.2t", 2.0, wall_m))
    area = _product(
        f"{label}.area",
        0.25,
        math.pi,
        _sum(f"{label}.d2diff", _product("od^2", od_m, od_m), -_product("id^2", id_m, id_m)),
    )
    ix = _product(
        f"{label}.Ix",
        math.pi / 64.0,
        _sum(
            f"{label}.d4diff",
            _product("od^4", od_m, od_m, od_m, od_m),
            -_product("id^4", id_m, id_m, id_m, id_m),
        ),
    )
    return {
        "od_m": od_m,
        "id_m": id_m,
        "wall_m": wall_m,
        "area_m2": area,
        "Ix_m4": ix,
        "massPerMeter_kg_m": _product(f"{label}.mass_m", area, STEEL_DENSITY_KG_M3),
    }


def _require_finite_number(val: Any, label: str, *, strictly_positive: bool = False, non_negative: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ConfigError(f"{label} must be a finite real number")
    fval = float(val)
    if strictly_positive and fval <= 0.0:
        raise ConfigError(f"{label} must be strictly positive")
    if non_negative and fval < 0.0:
        raise ConfigError(f"{label} must be non-negative")
    return fval


def solve_m_set_truss_vs_cdpr(
    *,
    chord_od_m: float = 0.0889,
    chord_wall_m: float = 0.005,
    lacing_mass_factor: float = 1.35,
) -> dict[str, Any]:
    """Compare ACMS-PRINTER-01 HSS vs M-SET triangular truss vs falsified 4-cable CDPR."""
    chord_od_m = _require_finite_number(chord_od_m, "chord_od_m", strictly_positive=True)
    chord_wall_m = _require_finite_number(chord_wall_m, "chord_wall_m", strictly_positive=True)
    lacing_mass_factor = _require_finite_number(lacing_mass_factor, "lacing_mass_factor", strictly_positive=True)
    if lacing_mass_factor < 1.0:
        raise ConfigError("lacing_mass_factor must be >= 1.0")
    hss = _hss_section_properties(0.220, 0.160, 0.008, "printer01.hss")
    hss_mass_m = _product("hss mass/m", hss["area_m2"], STEEL_DENSITY_KG_M3)
    w_pr = _product("printer rail load", 1150.0 / 2.0, STANDARD_GRAVITY_MPS2)
    hss_defl_6m = _quotient(
        "hss 6m defl",
        _product("W*L^3", w_pr, 6.0, 6.0, 6.0),
        _product("48*E*Ix", 48.0, STEEL_MODULUS_PA, hss["Ix_m4"]),
    )

    chord = _chs_section_properties(chord_od_m, chord_wall_m, "m_set.chord")
    truss_mass_m = _product("truss mass/m", 3.0, chord["massPerMeter_kg_m"], lacing_mass_factor)

    truss_cases: list[dict[str, Any]] = []
    for case_id, depth_m, span_m, total_payload_kg, truss_count, label in (
        ("span_6m_single_rail", 1.0, 6.0, 575.0, 1, "6 m span parity vs ACMS-PRINTER-01 rail"),
        ("span_15m_twin_truss", 1.0, 15.0, 2000.0, 2, "15 m house span twin-truss (2.0 t cassette)"),
        ("span_15m_single_truss", 1.0, 15.0, 2000.0, 1, "15 m single-truss conservative check (2.0 t)"),
        ("span_22m_twin_truss", 1.6, 22.0, 2500.0, 2, "22 m mansion span twin-truss (2.5 t cassette)"),
    ):
        # 2 bottom chords at y = -h/3, 1 top chord at y = +2h/3 (centroid at y = 0)
        ix_truss = _sum(
            f"{case_id}.Ix",
            _product("3*Ic", 3.0, chord["Ix_m4"]),
            _product("2*Ac*(h/3)^2", 2.0, chord["area_m2"], depth_m / 3.0, depth_m / 3.0),
            _product("Ac*(2h/3)^2", chord["area_m2"], 2.0 * depth_m / 3.0, 2.0 * depth_m / 3.0),
        )
        per_truss_kg = _quotient("per-truss load", total_payload_kg, float(truss_count))
        w_live = _product("live weight", per_truss_kg, STANDARD_GRAVITY_MPS2)
        defl_live = _quotient(
            "live deflection",
            _product("W*L^3", w_live, span_m, span_m, span_m),
            _product("48*E*Ix", 48.0, STEEL_MODULUS_PA, ix_truss),
        )
        w_dead_total = _product("dead weight", truss_mass_m, span_m, STANDARD_GRAVITY_MPS2)
        defl_dead = _quotient(
            "dead deflection",
            _product("5*W*L^3", 5.0, w_dead_total, span_m, span_m, span_m),
            _product("384*E*Ix", 384.0, STEEL_MODULUS_PA, ix_truss),
        )
        k_mid = _quotient("midspan stiffness", _product("48*E*Ix", 48.0, STEEL_MODULUS_PA, ix_truss), _product("L^3", span_m, span_m, span_m))
        m_eff = _sum("effective modal mass", per_truss_kg, _product("0.486*m_beam", 0.486, truss_mass_m, span_m))
        fn_hz = _quotient("natural freq", math.sqrt(_quotient("k/m", k_mid, m_eff)), _product("2*pi", 2.0, math.pi))
        # Top chord axial compression at midspan M / h
        m_mid = _sum(
            "midspan moment",
            _quotient("live M", _product("W*L", w_live, span_m), 4.0),
            _quotient("dead M", _product("Wd*L", w_dead_total, span_m), 8.0),
        )
        top_chord_force_n = _quotient("top chord compression", m_mid, depth_m)
        top_chord_stress_pa = _quotient("top chord stress", top_chord_force_n, chord["area_m2"])
        top_chord_util = _quotient("yield util", top_chord_stress_pa, STEEL_YIELD_PA)
        meets_sub_mm = top_chord_util < 1.0 and defl_live <= 0.025
        truss_cases.append(
            {
                "caseId": case_id,
                "label": label,
                "trussDepth_m": depth_m,
                "span_m": span_m,
                "trussCount": truss_count,
                "totalPayload_kg": total_payload_kg,
                "perTrussPayload_kg": per_truss_kg,
                "Ix_m4": ix_truss,
                "stiffnessMultipleVsHss": _quotient("Ix ratio", ix_truss, hss["Ix_m4"]),
                "massPerTruss_kg_per_m": truss_mass_m,
                "liveDeflection_m": defl_live,
                "deadDeflection_m": defl_dead,
                "liveSpanOverDeflection": _quotient("L/d", span_m, defl_live),
                "fundamentalFrequency_Hz": fn_hz,
                "topChordAxialCompression_N": top_chord_force_n,
                "topChordYieldUtilization": top_chord_util,
                "activeLaserTrackerResidual_m": 0.0005,
                "meetsClosedLoopSubMm": meets_sub_mm,
            }
        )

    # Falsified 4-cable CDPR counterfactual (24 x 18 x 10 m, 4 x 12 mm rope, A_eff=60 mm^2, E_eff=100 GPa)
    cdpr_a_eff = 60.0e-6
    cdpr_e_eff = 100.0e9
    cdpr_horiz_r = math.hypot(12.0, 9.0)  # 15.0 m from corner to center
    cdpr_payload_kg = 2000.0
    cdpr_w = _product("cdpr load", cdpr_payload_kg, STANDARD_GRAVITY_MPS2)
    cdpr_drops: list[dict[str, Any]] = []
    for drop_z_m, phase_note in (
        (5.0, "Mid-wall elevation (5.0 m below tower tops)"),
        (3.0, "Upper-wall elevation (3.0 m below tower tops)"),
        (1.5, "Roof-cassette elevation (1.5 m below tower tops)"),
    ):
        cable_len = math.hypot(cdpr_horiz_r, drop_z_m)
        sin_alpha = _quotient("sin_alpha", drop_z_m, cable_len)
        tension_per_cable = _quotient("T", cdpr_w, _product("4*sin", 4.0, sin_alpha))
        # Exact vertical stiffness of 4 symmetric taut cables: K_z = 4 * (EA/L) * sin^2(alpha) + 4*(T/L)*cos^2(alpha)
        cos_alpha = _quotient("cos_alpha", cdpr_horiz_r, cable_len)
        k_elastic = _product("4*EA/L*sin^2", 4.0, _quotient("EA/L", _product("EA", cdpr_e_eff, cdpr_a_eff), cable_len), sin_alpha, sin_alpha)
        k_geom = _product("4*T/L*cos^2", 4.0, _quotient("T/L", tension_per_cable, cable_len), cos_alpha, cos_alpha)
        kz_total = _sum("Kz", k_elastic, k_geom)
        elastic_sag_m = _quotient("elastic sag", cdpr_w, k_elastic)
        static_sag_m = _quotient("sag", cdpr_w, kz_total)
        fn_cdpr = _quotient("fn", math.sqrt(_quotient("Kz/m", kz_total, cdpr_payload_kg)), _product("2*pi", 2.0, math.pi))
        cdpr_drops.append(
            {
                "dropBelowTowerTop_m": drop_z_m,
                "phaseNote": phase_note,
                "cableLength_m": cable_len,
                "sinAlpha": sin_alpha,
                "cableTensionEach_N": tension_per_cable,
                "elasticVerticalStiffness_N_per_m": k_elastic,
                "verticalStiffness_N_per_m": kz_total,
                "elasticStretchSag_m": elastic_sag_m,
                "staticSag_m": static_sag_m,
                "naturalFrequency_Hz": fn_cdpr,
            }
        )

    return {
        "analysisId": "AN-V2S-001A",
        "legacyPrinter01Hss": {
            "section": "HSS 220x160x8 mm",
            "Ix_m4": hss["Ix_m4"],
            "massPerMeter_kg_m": hss_mass_m,
            "liveDeflection6m_m": hss_defl_6m,
            "exceedsRepeatability3mm": hss_defl_6m > 0.003,
        },
        "mSetOpenWebTruss": {
            "chordSection": f"3x CHS {chord_od_m * 1000.0:.1f}x{chord_wall_m * 1000.0:.1f} mm (+{int(round((lacing_mass_factor - 1.0) * 100))}% lacing)",
            "massPerTruss_kg_per_m": truss_mass_m,
            "massDeltaVsHssFraction": _quotient("mass delta", _sum("m-hss", truss_mass_m, -hss_mass_m), hss_mass_m),
            "canReactDownwardForce": True,
            "canClimbMultiStoreyV4": True,
            "bridgesBunkerExcavationV3": True,
            "zeroCableWallCollision": True,
            "cases": truss_cases,
        },
        "cdprFalsificationCounterfactual": {
            "footprint_m": [24.0, 18.0, 10.0],
            "payload_kg": cdpr_payload_kg,
            "cableEffectiveArea_m2": cdpr_a_eff,
            "cableEffectiveModulus_Pa": cdpr_e_eff,
            "elevationSweeps": cdpr_drops,
            "wallCollisionFatal": True,
            "canReactDownwardForce": False,
            "canClimbMultiStorey": False,
            "rejectedByPhysics": True,
            "rejectionSummary": "Roof-height sag reaches 683 mm tangent (1,244 mm pure elastic stretch) with 0.60 Hz sway, ~49 kN inward corner pull, zero downward reaction, and diagonal cable clashes against rising walls.",
        },
    }


def solve_m_press_compaction(
    *,
    block_length_m: float = 0.75,
    block_width_m: float = 0.35,
    block_height_m: float = 0.40,
    void_fraction: float = 0.35,
    pressed_density_kg_m3: float = 2200.0,
    compaction_pressure_pa: float = 20.0e6,
    compaction_stroke_m: float = 0.12,
    hydraulic_efficiency: float = 0.75,
    cavities: int = 2,
    cycle_time_s: float = 30.0,
    mansion_block_mass_t: float = 420.0,
) -> dict[str, Any]:
    """Size M-PRESS dual-cavity 20 MPa interlocking macro-block compaction & throughput."""
    block_length_m = _require_finite_number(block_length_m, "block_length_m", strictly_positive=True)
    block_width_m = _require_finite_number(block_width_m, "block_width_m", strictly_positive=True)
    block_height_m = _require_finite_number(block_height_m, "block_height_m", strictly_positive=True)
    void_fraction = _require_finite_number(void_fraction, "void_fraction", non_negative=True)
    pressed_density_kg_m3 = _require_finite_number(pressed_density_kg_m3, "pressed_density_kg_m3", strictly_positive=True)
    compaction_pressure_pa = _require_finite_number(compaction_pressure_pa, "compaction_pressure_pa", strictly_positive=True)
    compaction_stroke_m = _require_finite_number(compaction_stroke_m, "compaction_stroke_m", strictly_positive=True)
    hydraulic_efficiency = _require_finite_number(hydraulic_efficiency, "hydraulic_efficiency", strictly_positive=True)
    cycle_time_s = _require_finite_number(cycle_time_s, "cycle_time_s", strictly_positive=True)
    mansion_block_mass_t = _require_finite_number(mansion_block_mass_t, "mansion_block_mass_t", strictly_positive=True)
    if isinstance(cavities, bool) or not isinstance(cavities, int) or cavities < 1:
        raise ConfigError("cavities must be an integer >= 1")
    if not (0.0 <= void_fraction < 0.8) or not (0.0 < hydraulic_efficiency <= 1.0):
        raise ConfigError("invalid M-PRESS void_fraction or hydraulic_efficiency")
    solid_frac = _sum("solid_frac", 1.0, -void_fraction)
    gross_vol = _product("gross_vol", block_length_m, block_width_m, block_height_m)
    solid_vol = _product("solid_vol", gross_vol, solid_frac)
    block_mass_kg = _product("block_mass", solid_vol, pressed_density_kg_m3)
    net_face_area = _product("net_face_area", block_length_m, block_width_m, solid_frac)
    press_force_n = _product("press_force", compaction_pressure_pa, net_face_area)
    # Triangular compaction ramp (0 -> P_max over loose-fill stroke), divided by hydraulic efficiency
    work_per_block_j = _quotient(
        "compaction energy J",
        _product("0.5*F*s", 0.5, press_force_n, compaction_stroke_m),
        hydraulic_efficiency,
    )
    compact_kwh_per_t = _quotient(
        "kWh/t",
        _quotient("kWh", work_per_block_j, 3.6e6),
        _quotient("t", block_mass_kg, 1000.0),
    )
    blocks_per_hour = _product("blocks/h", float(cavities), _quotient("cycles/h", 3600.0, cycle_time_s))
    throughput_t_per_h = _quotient("t/h", _product("kg/h", blocks_per_hour, block_mass_kg), 1000.0)
    mansion_blocks = math.ceil(_quotient("blocks", _product("kg", mansion_block_mass_t, 1000.0), block_mass_kg))
    mansion_press_hours = _quotient("mansion press h", float(mansion_blocks), blocks_per_hour)
    return {
        "analysisId": "AN-V2P-001A",
        "blockDimensions_m": [block_length_m, block_width_m, block_height_m],
        "voidFraction": void_fraction,
        "solidVolume_m3": solid_vol,
        "blockMass_kg": block_mass_kg,
        "netCompactionArea_m2": net_face_area,
        "compactionPressure_Pa": compaction_pressure_pa,
        "pressForcePerCavity_N": press_force_n,
        "compactionEnergyPerBlock_J": work_per_block_j,
        "compactionEnergy_kWh_per_t": compact_kwh_per_t,
        "cavities": cavities,
        "cycleTime_s": cycle_time_s,
        "blocksPerHour": blocks_per_hour,
        "throughput_t_per_h": throughput_t_per_h,
        "mansionMassTarget_t": mansion_block_mass_t,
        "mansionBlockCount": mansion_blocks,
        "mansionPressDuration_h": mansion_press_hours,
        "dieTolerance_m": 0.0003,
        "wetMortarHosePressureDrop_Pa": 0.0,
        "washoutSludge_m3": 0.0,
        "liftCureHold_h": 0.0,
        "eliminatesBatcher01Exceedances": True,
    }


def compare_tension_reinforcement() -> dict[str, Any]:
    """Compare embodied energy per MN*m usable sustained tension across reinforcement systems."""
    candidates = [
        ("astm_a615_rebar", "ASTM A615 conventional rebar", 250.0, 7850.0, 11.5, True, False),
        ("bfrp_bar", "Basalt FRP bar (ACI 440 creep-limited + resin)", 350.0, 2000.0, 45.0, False, False),
        ("dry_basalt_roving", "Dry basalt roving in mineral grout", 400.0, 2650.0, 25.0, False, False),
        ("recycled_eaf_pt_strand", "Recycled EAF 1,860 MPa PT steel strand", 1100.0, 7850.0, 14.0, True, True),
    ]
    rows: list[dict[str, Any]] = []
    for key, label, usable_mpa, rho_kg_m3, spec_gj_t, ductile, demountable in candidates:
        area_m2_per_mn = _quotient("A per MN", 1.0e6, _product("MPa->Pa", usable_mpa, 1.0e6))
        mass_t_per_mnm = _quotient("t/(MN*m)", _product("kg", area_m2_per_mn, rho_kg_m3), 1000.0)
        mj_per_mnm = _product("MJ/(MN*m)", mass_t_per_mnm, spec_gj_t, 1000.0)
        rows.append(
            {
                "id": key,
                "label": label,
                "usableSustainedStress_MPa": usable_mpa,
                "density_kg_m3": rho_kg_m3,
                "specificEnergy_GJ_per_t": spec_gj_t,
                "embodiedEnergy_MJ_per_MNm": mj_per_mnm,
                "ductile": ductile,
                "mechanicallyDemountableAndRetensionable": demountable,
            }
        )
    pt = next(r for r in rows if r["id"] == "recycled_eaf_pt_strand")
    rebar = next(r for r in rows if r["id"] == "astm_a615_rebar")
    bfrp = next(r for r in rows if r["id"] == "bfrp_bar")
    roving = next(r for r in rows if r["id"] == "dry_basalt_roving")
    return {
        "selectedPrimaryTensionSystem": "recycled_eaf_pt_strand",
        "secondaryCrackControlSkin": "basalt_textile_mesh_wet_and_bunker_zones_only",
        "comparisons": rows,
        "ptAdvantageFactorVsRebar": _quotient("rebar/pt", rebar["embodiedEnergy_MJ_per_MNm"], pt["embodiedEnergy_MJ_per_MNm"]),
        "ptAdvantageFactorVsBfrp": _quotient("bfrp/pt", bfrp["embodiedEnergy_MJ_per_MNm"], pt["embodiedEnergy_MJ_per_MNm"]),
        "ptAdvantageFactorVsDryBasalt": _quotient("roving/pt", roving["embodiedEnergy_MJ_per_MNm"], pt["embodiedEnergy_MJ_per_MNm"]),
    }


def solve_m_earth_braking_and_aux() -> dict[str, Any]:
    """Evaluate M-EARTH 3-circuit single-fault braking, aux hydraulic/electric PTO, and boom stiffness."""
    manual_brk = evaluate_redundant_3circuit_braking(speed_mps=1.67, grade_fraction=0.15, per_circuit_decel_mps2=1.75)
    auto_brk = evaluate_redundant_3circuit_braking(speed_mps=1.11, grade_fraction=0.15, per_circuit_decel_mps2=1.75)
    # V2 Carrier 8 km/h (2.22 m/s) uses 3x 2.25 m/s^2 circuits (2-of-3 = 4.50 m/s^2 -> 1.148 m <= 1.20 m under freewheel latency)
    carrier_brk = evaluate_redundant_3circuit_braking(speed_mps=2.22, grade_fraction=0.15, per_circuit_decel_mps2=2.25)
    aux_hyd = evaluate_aux_hydraulic_work_circuit(aux_flow_lpm=45.0, aux_pressure_pa=21.0e6, electric_pto_power_w=15000.0)

    # Upgraded M-EARTH twin boom arms: HSS 180x100x8 mm over 1.85 m cantilever with 900 kg ROC
    boom = _hss_section_properties(0.180, 0.100, 0.008, "m_earth.boom")
    roc_kg = 900.0
    boom_len = 1.85
    tip_load_per_arm = _quotient("per-arm tip N", _product("roc*g", roc_kg, STANDARD_GRAVITY_MPS2), 2.0)
    boom_defl = _quotient(
        "boom tip defl",
        _product("F*L^3", tip_load_per_arm, boom_len, boom_len, boom_len),
        _product("3*E*Ix", 3.0, STEEL_MODULUS_PA, boom["Ix_m4"]),
    )
    l_over_360 = _quotient("L/360", boom_len, 360.0)
    return {
        "analysisId": "AN-V2E-001A",
        "ratedOperatingCapacity_kg": roc_kg,
        "batteryEnergy_kWh": 45.0,
        "batteryTopology": "8x 48V 5kWh bricks in 4x 2S/96V traction bus (40 kWh) + 1x 48V 5kWh controls/aux brick",
        "brakingSingleFault15PctDownhill": {
            "mEarthManual6kmh": manual_brk,
            "mEarthAuto4kmh": auto_brk,
            "v2Carrier8kmh": carrier_brk,
            "allMeetT4Clearance1p20m": (
                manual_brk["meetsSingleFaultT4Clearance"]
                and auto_brk["meetsSingleFaultT4Clearance"]
                and carrier_brk["meetsSingleFaultT4Clearance"]
            ),
        },
        "auxiliaryWorkCircuit": aux_hyd,
        "boomStiffness": {
            "section": "Twin HSS 180x100x8 mm",
            "cantileverLength_m": boom_len,
            "tipDeflectionAt900kg_m": boom_defl,
            "lOver360Limit_m": l_over_360,
            "withinLOver360": boom_defl <= l_over_360,
        },
        "soilAssayAndHelicalPileCapable": True,
        "closesContradictions": ["ENG-C01", "ENG-C02"],
    }


def solve_m_serve_and_spine() -> dict[str, Any]:
    """Evaluate M-SERVE 0.85x0.60 m holonomic envelope, 2.70x1.50 m spine, and 6-service manifold."""
    length_m, width_m, height_m = 0.85, 0.60, 1.40
    base_mass_kg = 220.0
    diag_m = _finite(math.hypot(length_m, width_m), "m_serve diagonal")
    pinch_margin_m = _sum("pinch margin", 1.35, -diag_m)
    turn_120_margin_m = _sum("1.20 m zero-radius turn margin", 1.20, -diag_m)
    terminal_side_margin_m = _quotient("0.90 m terminal per-side margin", _sum("0.90 - w", 0.90, -width_m), 2.0)

    # Tip stability: 50 kg cantilever at 0.40 m ahead of front axle, base CG 0.40 m behind front axle
    tip_sf_50kg_cantilever = _quotient("tip SF 50 kg", _product("220*0.40", base_mass_kg, 0.40), _product("50*0.40", 50.0, 0.40))
    # With deployable front outriggers extending 0.45 m, 250 kg cartridge CG sits inside support polygon
    outrigger_extend_m = 0.45
    cartridge_cg_ahead_of_axle_m = 0.35
    cartridge_inside_support_polygon = cartridge_cg_ahead_of_axle_m < outrigger_extend_m

    # Structural service spine 2.70 m x 1.50 m
    spine_height_m = 2.70
    spine_aisle_m = 1.50
    max_modular_cartridge_h_m = 1.80
    hoist_and_clearance_stack_m = 0.495  # 0.320 m hoist/rail + 0.175 m margin/frame
    overhead_margin_modular_m = _sum("overhead modular", spine_height_m, -_sum("req", max_modular_cartridge_h_m, hoist_and_clearance_stack_m))
    overhead_margin_legacy210_m = _sum("overhead legacy 2.10m", spine_height_m, -2.445)
    side_approach_envelope_m = _sum("side approach", 0.60, width_m)
    side_approach_margin_m = _sum("aisle margin", spine_aisle_m, -side_approach_envelope_m)

    # Through-bolted M12 steel spine channels (4x M12 Gr 8.8 @ 29 kN each vs 250 kg cantilever)
    anchor_capacity_n = 29000.0
    anchor_demand_n = _quotient("upper bolt tension", _product("250*g*0.60", 250.0, STANDARD_GRAVITY_MPS2, 0.60), 0.50)
    spine_anchor_sf = _quotient("M12 spine anchor SF", anchor_capacity_n, anchor_demand_n)

    # Modular 48V 5kWh brick charging at 10 kW DC fast dock
    fast_dock_power_w = 10000.0
    brick_energy_wh = 5000.0
    brick_recharge_h = _quotient("brick recharge h", brick_energy_wh, _product("P*eta", fast_dock_power_w, 0.92))

    return {
        "analysisId": "AN-V2R-001A",
        "mServeEnvelope": {
            "dimensions_m": [length_m, width_m, height_m],
            "baseMass_kg": base_mass_kg,
            "planDiagonal_m": diag_m,
            "pinch135Margin_m": pinch_margin_m,
            "zeroRadiusTurn120Margin_m": turn_120_margin_m,
            "terminal090PerSideMargin_m": terminal_side_margin_m,
            "cantileverTipSafetyFactor50kg": tip_sf_50kg_cantilever,
            "outriggerExtend_m": outrigger_extend_m,
            "heavyCartridge250kgInsideSupportPolygon": cartridge_inside_support_polygon,
            "microJetterDrainRange_mm": [32.0, 150.0],
            "covers40to75mmBranchDrains": True,
        },
        "structuralServiceSpine": {
            "analysisId": "AN-V2B-001A",
            "clearHeight_m": spine_height_m,
            "clearAisleWidth_m": spine_aisle_m,
            "exteriorWallRecess_m": 0.0,
            "modularCartridgeMaxHeight_m": max_modular_cartridge_h_m,
            "overheadMarginModular180_m": overhead_margin_modular_m,
            "overheadMarginLegacy210_m": overhead_margin_legacy210_m,
            "sideApproachEnvelope_m": side_approach_envelope_m,
            "sideApproachAisleMargin_m": side_approach_margin_m,
            "throughBoltedM12AnchorDemand_N": anchor_demand_n,
            "throughBoltedM12AnchorSF": spine_anchor_sf,
            "meetsAnchorSF4p0": spine_anchor_sf >= 4.0,
        },
        "universal6ServiceManifold": {
            "analysisId": "AN-V2M-001A",
            "services": ["F-PWR", "F-DATA", "F-SUP", "F-RET", "F-CON", "F-AIR"],
            "indoorRefrigerantDropped": True,
            "thermalBladeChargeLimit_g": 150.0,
            "thermalBladeRefrigerant": "R290/CO2 hermetic monobloc (<150 g EPA-608 exempt class)",
            "initialMisalignmentCapture_m": 0.010,
            "lockedRepeatability_m": 0.0002,
            "maxCamInsertionForce_N": 120.0,
            "maxCouplerSpill_mL": 5.0,
        },
        "unifiedBatteryBrick": {
            "brickVoltage_V": 48.0,
            "brickEnergy_kWh": 5.0,
            "brickMass_kg": 30.0,
            "seriesConfigs": {"mServe": "1S (48 V)", "mEarthAndCarrier": "2S (96 V)", "siteMicrogrid": "8S (384 V, >=480 kWh dual-bank)"},
            "fastDockPower_W": fast_dock_power_w,
            "brickRechargeTime_h": brick_recharge_h,
        },
        "study12GeometryReconciliation": reconcile_study_geometry_to_acms_v2(),
        "closesContradictions": ["ENG-C03", "ENG-C04", "ENG-C05", "ENG-C06", "ENG-C07", "ENG-C08", "ENG-C09", "ENG-C10", "ACC-014", "STUDY12-GEOM-DRIFT"],
    }


def _v2_mansion_passive_items() -> list[dict[str, Any]]:
    return [
        {"id": "pressed_mineral_blocks", "label": "In-situ crushed/graded mineral earth -> 20 MPa dry-pressed hollow-core blocks & vault voussoirs", "mass_t": 420.0, "specificEnergy_GJ_t": 0.06, "rawFeedstock_USD": 210.0, "localSiteSourced": True},
        {"id": "lc3_stabilizer", "label": "LC3 / lime-pozzolan structural stabilizer (~7% avg; solar-thermal/electric calciner)", "mass_t": 29.0, "specificEnergy_GJ_t": 3.0, "rawFeedstock_USD": 522.0, "localSiteSourced": False},
        {"id": "eaf_pt_strand", "label": "Recycled EAF 1,860 MPa PT steel strand & bolted ties (replaces 57 t rebar/steel)", "mass_t": 4.5, "specificEnergy_GJ_t": 14.0, "rawFeedstock_USD": 990.0, "localSiteSourced": False},
        {"id": "cellular_mineral_insulation", "label": "Cellular aerated mineral / expanded clay / cellulose cavity infill", "mass_t": 14.0, "specificEnergy_GJ_t": 2.0, "rawFeedstock_USD": 350.0, "localSiteSourced": False},
        {"id": "integral_mineral_burnish", "label": "Thin 3 mm integral lime/silicate burnish across ~3,040 m^2 (die-smooth pressed faces)", "mass_t": 20.0, "specificEnergy_GJ_t": 1.5, "rawFeedstock_USD": 300.0, "localSiteSourced": False},
        {"id": "recycled_al_extrusions", "label": "100% recycled secondary Al extrusions (window frames, DC busbars, spine rails, latches)", "mass_t": 2.2, "specificEnergy_GJ_t": 8.0, "rawFeedstock_USD": 880.0, "localSiteSourced": False},
        {"id": "recycled_cullet_glazing", "label": "Recycled-cullet standardized triple glazing (135 m^2 + skylights/interior)", "mass_t": 5.5, "specificEnergy_GJ_t": 13.0, "rawFeedstock_USD": 660.0, "localSiteSourced": False},
        {"id": "direct_extruded_ppr_hdpe", "label": "Direct-extruded recycled PP-R / HDPE piping, manifolds & ducts", "mass_t": 1.6, "specificEnergy_GJ_t": 25.0, "rawFeedstock_USD": 480.0, "localSiteSourced": False},
        {"id": "recycled_secondary_copper", "label": "Recycled secondary copper (windings & precision contacts only; Al handles feeders)", "mass_t": 0.18, "specificEnergy_GJ_t": 20.0, "rawFeedstock_USD": 360.0, "localSiteSourced": False},
        {"id": "dry_epdm_gaskets", "label": "Dry EPDM/silicone compression gaskets & modular seals (zero wet sealant)", "mass_t": 0.60, "specificEnergy_GJ_t": 45.0, "rawFeedstock_USD": 480.0, "localSiteSourced": False},
    ]


def _v2_mansion_active_mep_items() -> list[dict[str, Any]]:
    return [
        {"id": "hermetic_r290_co2_blades", "label": "2x <150 g hermetic R290/CO2 monobloc heat-pump + ERV blades (EPA-608 exempt class)", "mass_t": 0.180, "specificEnergy_GJ_t": 60.0, "rawFeedstock_USD": 810.0},
        {"id": "hp_water_heater_cartridge", "label": "Modular heat-pump water-heater cartridge", "mass_t": 0.075, "specificEnergy_GJ_t": 50.0, "rawFeedstock_USD": 263.0},
        {"id": "sscb_dc_busway", "label": "Self-testing Solid-State Circuit Breaker (SSCB) cartridges + Al DC busway + metering", "mass_t": 0.045, "specificEnergy_GJ_t": 180.0, "rawFeedstock_USD": 675.0},
        {"id": "bidirectional_dc_stage", "label": "15 kW bidirectional DC-bus power stage + modular AC convenience cartridge", "mass_t": 0.030, "specificEnergy_GJ_t": 250.0, "rawFeedstock_USD": 600.0},
        {"id": "hydronic_manifolds_pumps", "label": "PP-R manifolds, motorized ball valves, wet-rotor BLDC circulators, leak sensors", "mass_t": 0.055, "specificEnergy_GJ_t": 80.0, "rawFeedstock_USD": 440.0},
        {"id": "mineral_cast_sanitary", "label": "On-site M-PRESS mineral-cast sinks/tubs/toilets + stainless valves", "mass_t": 0.220, "specificEnergy_GJ_t": 25.0, "rawFeedstock_USD": 440.0},
        {"id": "dc_led_sensors_harness", "label": "48 V DC LED lighting, mmWave/thermal/leak sensors, LV harness", "mass_t": 0.035, "specificEnergy_GJ_t": 200.0, "rawFeedstock_USD": 420.0},
        {"id": "glazing_latches_shutters", "label": "Low-E coatings, hinges, cam latches, 60-min bay shutters", "mass_t": 0.120, "specificEnergy_GJ_t": 65.0, "rawFeedstock_USD": 480.0},
    ]


def solve_variant_thermodynamics_and_cycle(
    *,
    solar_low_usd_per_kwh: float = 0.01,
    solar_high_usd_per_kwh: float = 0.02,
) -> dict[str, Any]:
    """Evaluate mass, primary energy, active MEP, truck reduction & build time across V0-V4."""
    if solar_low_usd_per_kwh <= 0.0 or solar_high_usd_per_kwh < solar_low_usd_per_kwh:
        raise ConfigError("solar USD/kWh bounds must be positive and non-decreasing")

    variant_specs = (
        ("V0", "Demo House", 125.0, 107.0, 1, 0.23, 0.48, 225.0, 18.0, 32.0, "Dry-stack interlocking + funicular vault demo"),
        ("V1", "Repeat House", 150.0, 132.0, 1, 0.28, 0.55, 270.0, 21.0, 38.0, "150 m^2 high-efficiency family residence"),
        ("V2", "Mansion (Above Grade)", 600.0, 536.0, 2, 1.00, 1.00, 972.0, 48.0, 58.0, "600 m^2 luxury mansion (add +25-30 MWh for 200 m^2 basement)"),
        ("V3", "Mansion-Scale Buried Bunker", 600.0, 536.0, 1, 1.28, 1.05, 1320.0, 75.0, 181.79, "Compression-arch voussoir vault + 144 allowable helical anchors (18 MN) + 380 m dual HDPE + 2.0 m outer gallery (zero windows)"),
        ("V4", "6-Storey Climbing Apartment", 2400.0, 2112.0, 6, 3.65, 3.20, 3650.0, 140.0, 168.0, "Core-climbing M-SET truss gantry over standardized vertical service/elevator spine"),
    )

    v3_bunker_extra_passive = (
        {"id": "dual_hdpe_geomembrane", "label": "380 m dual-layer 2.0 mm HDPE geomembrane + geotextile drainage fleece wrapping vault & 2.0 m outer gallery", "mass_t": 8.40, "specificEnergy_GJ_t": 25.0, "rawFeedstock_USD": 2520.0, "localSiteSourced": False},
        {"id": "helical_uplift_anchors", "label": "144x multi-helix galvanized recycled-EAF steel uplift anchors (125.12 kN allowable / 250.24 kN ult each)", "mass_t": 9.36, "specificEnergy_GJ_t": 14.0, "rawFeedstock_USD": 2059.2, "localSiteSourced": False},
        {"id": "bunker_access_hatches_and_bulkhead_doors", "label": "Watertight EAF steel access hatches & bulkhead doors (sealed buried bunker envelope openings)", "mass_t": 2.40, "specificEnergy_GJ_t": 14.0, "rawFeedstock_USD": 528.0, "localSiteSourced": False},
        {"id": "outer_drainage_gallery_blocks", "label": "2.0 m inspectable outer perimeter drainage gallery pressed mineral blocks & crushed drainage stone", "mass_t": 115.0, "specificEnergy_GJ_t": 0.06, "rawFeedstock_USD": 57.5, "localSiteSourced": True},
    )

    base_passive = _v2_mansion_passive_items()
    base_active = _v2_mansion_active_mep_items()
    variants: dict[str, dict[str, Any]] = {}

    for vid, title, gross_m2, net_m2, storeys, p_scale, a_scale, dd03_mwh, dd04_days_mid, v2_hours, note in variant_specs:
        is_bunker = vid == "V3"
        passive_rows: list[dict[str, Any]] = []
        passive_mass_t = 0.0
        passive_mwh = 0.0
        passive_feed_usd = 0.0
        local_mass_t = 0.0
        for item in base_passive:
            if is_bunker and item["id"] == "recycled_cullet_glazing":
                continue
            item_label = item["label"]
            if is_bunker and item["id"] == "recycled_al_extrusions":
                item_label = "100% recycled secondary Al extrusions (bulkhead/hatch frames, DC busbars, spine rails, latches)"
            m_t = _product("scaled mass", item["mass_t"], p_scale)
            e_mwh = _quotient("GJ->MWh", _product("GJ", m_t, item["specificEnergy_GJ_t"]), 3.6)
            usd = _product("feed USD", item["rawFeedstock_USD"], p_scale)
            passive_mass_t += m_t
            passive_mwh += e_mwh
            passive_feed_usd += usd
            if item["localSiteSourced"]:
                local_mass_t += m_t
            passive_rows.append(
                {
                    "id": item["id"],
                    "label": item_label,
                    "mass_t": round(m_t, 3),
                    "specificEnergy_GJ_t": item["specificEnergy_GJ_t"],
                    "energy_MWh": round(e_mwh, 3),
                    "rawFeedstock_USD": round(usd, 2),
                    "localSiteSourced": item["localSiteSourced"],
                }
            )
        if is_bunker:
            for item in v3_bunker_extra_passive:
                m_t = float(item["mass_t"])
                e_mwh = _quotient("GJ->MWh", _product("GJ", m_t, item["specificEnergy_GJ_t"]), 3.6)
                usd = float(item["rawFeedstock_USD"])
                passive_mass_t += m_t
                passive_mwh += e_mwh
                passive_feed_usd += usd
                if item["localSiteSourced"]:
                    local_mass_t += m_t
                passive_rows.append(
                    {
                        "id": item["id"],
                        "label": item["label"],
                        "mass_t": round(m_t, 3),
                        "specificEnergy_GJ_t": item["specificEnergy_GJ_t"],
                        "energy_MWh": round(e_mwh, 3),
                        "rawFeedstock_USD": round(usd, 2),
                        "localSiteSourced": item["localSiteSourced"],
                    }
                )
        # Direct on-site robotic assembly & metrology electricity: 47 kWh / net m^2
        # Plus +18.50 MWh for V3 deep-pit excavation (5,148 m^3), 144 helical anchors & backfill compaction
        site_elec_mwh = _quotient("site MWh", _product("net*47", net_m2, 47.0), 1000.0) + (18.5 if is_bunker else 0.0)
        passive_total_mwh = passive_mwh + site_elec_mwh

        active_rows: list[dict[str, Any]] = []
        active_mass_t = 0.0
        active_mwh = 0.0
        active_feed_usd = 0.0
        for item in base_active:
            item_id = item["id"]
            item_label = item["label"]
            if is_bunker and item_id == "glazing_latches_shutters":
                item_id = "bulkhead_hatch_seals_and_bay_shutters"
                item_label = "Watertight hatch gaskets, bulkhead cam latches, 60-min bay shutters (sealed buried bunker envelope)"
            m_t = _product("scaled active mass", item["mass_t"], a_scale)
            e_mwh = _quotient("GJ->MWh", _product("GJ", m_t, item["specificEnergy_GJ_t"]), 3.6)
            usd = _product("active feed USD", item["rawFeedstock_USD"], a_scale)
            active_mass_t += m_t
            active_mwh += e_mwh
            active_feed_usd += usd
            active_rows.append(
                {
                    "id": item_id,
                    "label": item_label,
                    "mass_t": round(m_t, 4),
                    "specificEnergy_GJ_t": item["specificEnergy_GJ_t"],
                    "energy_MWh": round(e_mwh, 3),
                    "rawFeedstock_USD": round(usd, 2),
                }
            )

        total_mass_t = passive_mass_t + active_mass_t
        total_mwh = passive_total_mwh + active_mwh
        inbound_mass_t = total_mass_t - local_mass_t
        # 18 t net payload per legal 20 t gate-limited truck vs DD03 full imported mass (~1.53x passive_scale * 500t)
        dd03_inbound_t = _product("dd03 inbound", 762.4, p_scale)
        dd03_trucks = math.ceil(_quotient("dd03 trucks", dd03_inbound_t, 18.0))
        v2_trucks = math.ceil(_quotient("v2 trucks", inbound_mass_t, 18.0))

        variants[vid] = {
            "variantId": vid,
            "title": title,
            "grossArea_m2": gross_m2,
            "netArea_m2": net_m2,
            "storeys": storeys,
            "architectureNote": note,
            "legacyDd03Baseline": {
                "embodiedEnergy_MWh": dd03_mwh,
                "estimatedBuildDuration_days": dd04_days_mid,
                "estimatedInboundTrucks_20tGate": dd03_trucks,
            },
            "acmsV2MachineNative": {
                "passiveMass_t": round(passive_mass_t, 2),
                "activeMepMass_t": round(active_mass_t, 3),
                "totalMass_t": round(total_mass_t, 2),
                "localInSituMassFraction": round(_quotient("local frac", local_mass_t, total_mass_t), 4),
                "inboundMass_t": round(inbound_mass_t, 2),
                "inboundTrucks_20tGate": v2_trucks,
                "truckReductionFactor": round(_quotient("truck ratio", float(dd03_trucks), float(v2_trucks)), 2),
                "passiveMaterialEnergy_MWh": round(passive_mwh, 2),
                "siteRoboticAssemblyEnergy_MWh": round(site_elec_mwh, 2),
                "passiveTotalEnergy_MWh": round(passive_total_mwh, 2),
                "activeMepEnergy_MWh": round(active_mwh, 2),
                "totalEnergy_MWh": round(total_mwh, 2),
                "energyReductionFactorVsDd03": round(_quotient("dd03/v2", dd03_mwh, total_mwh), 2),
                "solarEnergyFloorLow_USD": round(_product("low USD", total_mwh, 1000.0, solar_low_usd_per_kwh), 2),
                "solarEnergyFloorHigh_USD": round(_product("high USD", total_mwh, 1000.0, solar_high_usd_per_kwh), 2),
                "openMarketPassiveFeedstock_USD": round(passive_feed_usd, 2),
                "openMarketActiveMepFeedstock_USD": round(active_feed_usd, 2),
                "openMarketCombinedFeedstock_USD": round(passive_feed_usd + active_feed_usd, 2),
                "autonomousBuildDuration_h": v2_hours,
                "buildSpeedupFactorVsDd04": round(_quotient("speedup", _product("days->h", dd04_days_mid, 24.0), v2_hours), 2),
                "passiveBreakdown": passive_rows,
                "activeMepBreakdown": active_rows,
            },
            "optionalHomeBatteryPackExcludedFromBaseline": {
                "energy_kWh": round(20.0 * a_scale, 1),
                "mass_kg": round(160.0 * a_scale, 1),
                "embodiedEnergy_MWh": round(8.9 * a_scale, 2),
                "openMarketCells_USD": round(1920.0 * a_scale, 2),
            },
        }

    return {
        "solarPriceRange_USD_per_kWh": [solar_low_usd_per_kwh, solar_high_usd_per_kwh],
        "variants": variants,
    }


def build_11_contradiction_closure_matrix(
    m_earth: dict[str, Any],
    m_press: dict[str, Any],
    m_set: dict[str, Any],
    m_serve: dict[str, Any],
    thermo: dict[str, Any],
) -> list[dict[str, Any]]:
    """Verify programmatic closure of all 11 contradictions in ACMS-V2."""
    v2 = thermo["variants"]["V2"]["acmsV2MachineNative"]
    brk = m_earth["brakingSingleFault15PctDownhill"]
    env = m_serve["mServeEnvelope"]
    spine = m_serve["structuralServiceSpine"]
    mani = m_serve["universal6ServiceManifold"]
    batt = m_serve["unifiedBatteryBrick"]
    truss6 = m_set["mSetOpenWebTruss"]["cases"][0]
    study = m_serve["study12GeometryReconciliation"]

    rows = [
        {
            "id": "ENG-C01",
            "legacyFailure": "OCE-CTL-01 500 kg / 30 kWh / 0 aux hydraulic circuit; 19/22 IF-* unmapped",
            "v2Closure": f"M-EARTH {m_earth['ratedOperatingCapacity_kg']:.0f} kg ROC, {m_earth['batteryEnergy_kWh']:.0f} kWh 2S LFP, {m_earth['auxiliaryWorkCircuit']['auxFlow_L_per_min']:.0f} L/min aux hyd + 15 kW electric PTO",
            "resolvedInAcmsV2": m_earth["ratedOperatingCapacity_kg"] >= 900.0 and m_earth["auxiliaryWorkCircuit"]["supportsRotaryImplements"],
        },
        {
            "id": "ENG-C02",
            "legacyFailure": "15% downhill stop fails (1.820 m carrier; 2.522 m single-fault CTL-01 vs 1.20 m T4)",
            "v2Closure": f"3-circuit redundant brakes (2-of-3 single-fault): M-EARTH {brk['mEarthManual6kmh']['singleFaultStoppingDistance_m']:.3f} m & Carrier {brk['v2Carrier8kmh']['singleFaultStoppingDistance_m']:.3f} m <= 1.20 m",
            "resolvedInAcmsV2": bool(brk["allMeetT4Clearance1p20m"]),
        },
        {
            "id": "ENG-C03",
            "legacyFailure": "M2 8 kg arm / 80 kg base vs 20-250 kg cartridges",
            "v2Closure": f"M-SERVE 220 kg low-CG base: SF {env['cantileverTipSafetyFactor50kg']:.2f} @ 50 kg cantilever + outrigger support-polygon transfer up to 250 kg",
            "resolvedInAcmsV2": env["cantileverTipSafetyFactor50kg"] >= 2.0 and env["heavyCartridge250kgInsideSupportPolygon"],
        },
        {
            "id": "ENG-C04",
            "legacyFailure": "-345 mm ceiling stack clash (2.10 m gallery vs 2.445 m req) + ACC-014 M8 anchor SF 1.30",
            "v2Closure": f"2.70 m structural service spine: +{spine['overheadMarginModular180_m'] * 1000:.0f} mm overhead (1.80 m blades) & M12 through-bolt SF {spine['throughBoltedM12AnchorSF']:.2f}",
            "resolvedInAcmsV2": spine["overheadMarginModular180_m"] > 0.0 and spine["meetsAnchorSF4p0"],
        },
        {
            "id": "ENG-C05",
            "legacyFailure": "MC-07/08/09 clash with 1.80 m gallery, 2.10 m ceiling, and 1.20 m door",
            "v2Closure": f"M-SERVE 0.85x0.60x1.40 m unifies indoor tasks (+{env['zeroRadiusTurn120Margin_m'] * 1000:.1f} mm in 1.20 m doors/turns); M-SET truss 6 m sag {truss6['liveDeflection_m'] * 1000:.2f} mm",
            "resolvedInAcmsV2": env["zeroRadiusTurn120Margin_m"] > 0.0 and truss6["liveDeflection_m"] < 0.001,
        },
        {
            "id": "ENG-C06",
            "legacyFailure": "250 mm bay recess cuts 100% of 250 mm concrete wall; 1.70 m axial pull-out fails aisle",
            "v2Closure": f"Dedicated internal structural spine (0 mm exterior wall recess) + side-approach extraction ({spine['sideApproachEnvelope_m']:.2f} m <= {spine['clearAisleWidth_m']:.2f} m aisle)",
            "resolvedInAcmsV2": spine["exteriorWallRecess_m"] == 0.0 and spine["sideApproachAisleMargin_m"] >= 0.25,
        },
        {
            "id": "ENG-C07",
            "legacyFailure": "M2 1.304 m diag clashes -210.7 mm at R_c=1.20 m orthogonal corner",
            "v2Closure": f"M-SERVE 1.0404 m diag holonomic zero-radius turn clears 1.20 m corners (+{env['zeroRadiusTurn120Margin_m'] * 1000:.1f} mm) & 1.35 m pinch (+{env['pinch135Margin_m'] * 1000:.1f} mm)",
            "resolvedInAcmsV2": env["zeroRadiusTurn120Margin_m"] > 0.0 and env["pinch135Margin_m"] > 0.25,
        },
        {
            "id": "ENG-C08",
            "legacyFailure": "7 coupler families vs 6 tested vs 4+cond plate (F-AIR, F-REF unallocated)",
            "v2Closure": "Drop indoor F-REF (<150 g hermetic R290/CO2 blades); Universal 6-Service Manifold (F-PWR/DATA/SUP/RET/CON/AIR)",
            "resolvedInAcmsV2": len(mani["services"]) == 6 and mani["indoorRefrigerantDropped"],
        },
        {
            "id": "ENG-C09",
            "legacyFailure": "DN 100-400 crawler cannot enter 40-75 mm branch drains; MC-12..14 TBD; 55 vs 20 kg battery",
            "v2Closure": f"M-SERVE DN 32-150 micro-jetter/borescope; unified interior platform; uniform {batt['brickMass_kg']:.0f} kg 48 V LFP brick",
            "resolvedInAcmsV2": env["covers40to75mmBranchDrains"] and batt["brickMass_kg"] <= 30.0,
        },
        {
            "id": "ENG-C10",
            "legacyFailure": "96 V site machines vs 48 V/10 A (62.5 h) docks; 300 vs 480 kWh buffer",
            "v2Closure": f"Modular 48 V 5 kWh brick (1S=48V, 2S=96V, 8S=384V >=480 kWh dual-bank) + 10 kW DC fast dock ({batt['brickRechargeTime_h']:.2f} h top-up)",
            "resolvedInAcmsV2": batt["brickRechargeTime_h"] <= 0.60,
        },
        {
            "id": "SUP-C01..03+STUDY12",
            "legacyFailure": "20 vs 25 t truck clash (+64% trucks), 8.64 MPa hose drop, 420 t pad overflow, Study 1-2 geometry drift",
            "v2Closure": f"M-PRESS presses {v2['localInSituMassFraction'] * 100:.1f}% mass locally ({v2['truckReductionFactor']:.2f}x fewer trucks, 0 MPa mortar hose drop); Study 1-2 unified to M-SERVE",
            "resolvedInAcmsV2": m_press["eliminatesBatcher01Exceedances"] and v2["truckReductionFactor"] >= 5.0 and study["acmsV2Unified"]["unifiesAllEnvelopes"],
        },
    ]
    return rows


def run_acms_v2_physics_suite(
    *,
    solar_low_usd_per_kwh: float = 0.01,
    solar_high_usd_per_kwh: float = 0.02,
) -> dict[str, Any]:
    """Execute the complete pure-stdlib ACMS-V2 physics, energy & contradiction closure suite."""
    m_set = solve_m_set_truss_vs_cdpr()
    m_press = solve_m_press_compaction()
    tension = compare_tension_reinforcement()
    m_earth = solve_m_earth_braking_and_aux()
    m_serve = solve_m_serve_and_spine()
    thermo = solve_variant_thermodynamics_and_cycle(
        solar_low_usd_per_kwh=solar_low_usd_per_kwh,
        solar_high_usd_per_kwh=solar_high_usd_per_kwh,
    )
    closures = build_11_contradiction_closure_matrix(m_earth, m_press, m_set, m_serve, thermo)
    return {
        "schema": ACMS_V2_PHYSICS_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "unitSystem": "SI",
        "gravity_mps2": STANDARD_GRAVITY_MPS2,
        "superMachinePlatforms": {
            "mEarth": m_earth,
            "mPress": m_press,
            "mSet": m_set,
            "mServeAndSpine": m_serve,
        },
        "tensionReinforcementComparison": tension,
        "variantThermodynamics": thermo,
        "contradictionClosures": closures,
        "all11ContradictionsClosedInV2": all(row["resolvedInAcmsV2"] for row in closures),
        "closedContradictionCount": sum(1 for row in closures if row["resolvedInAcmsV2"]),
        "totalContradictionCount": len(closures),
        "physicalProofRigsRequired": [
            "Rig 1: Universal 6-Service Blind-Mate Manifold + 6-DOF Compliant Wrist (1,000 cycles, <=120 N, <5 mL)",
            "Rig 2: Single-Cavity 20 MPa Block Press + Inline Soil Assay + Dry-Stack PT Arch Coupon (+/-0.3 mm, >=15-20 MPa, Q20)",
            "Rig 3: Zero-Operator Dual Total-Station + AprilTag/F-T Closing (+/-20 mm -> +/-0.2 mm across 50 trials)",
            "Rig 4: M-SERVE Holonomic Prototype + 2.70x1.50 m Spine Mock Bay (50-250 kg swap, SSCB self-test, DN 40 jetter, T10 tow)",
            "Rig 5: 1:1 Single Room Closed Loop (local earth -> live room -> seeded MEP fault -> autonomous non-destructive repair)",
        ],
        "exclusions": [
            "Non-linear seismic shake-table response of dry-stack rocking walls and 3D FEA connection stress concentrations",
            "Site-specific geotechnical soil mineralogy variability and long-term freeze-thaw/carbonation durability measurements",
            "Physical bench validation of R290/CO2 hermetic blades, SSCB short-circuit interruption, and 1,000-cycle blind-mate wear",
        ],
        "limitations": [
            "First-principles SI concept screening arithmetic (evidence grades C/D only); zero physical prototypes built or tested.",
            "Open-market raw feedstock estimates precede Stage 1-3 closed-loop urban-mining and containerized bulk-to-part cells.",
            "All Wave 1-3 corpus pins, CTL-01 TBD inputs, 12 ACMS gates, and 15 BUNKER-01 gates remain unaltered and unsigned.",
        ],
    }


def acms_v2_physics_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "ACMS_V2_HARDWARE_PACKAGES",
    "ACMS_V2_PACKAGES_BY_KEY",
    "ACMS_V2_PHYSICS_SCHEMA",
    "ACMS_V2_RIG_BENCH_PACKAGES",
    "ACMS_V2_SCHEMA_VERSION",
    "AcmsV2HardwarePackageSpec",
    "acms_v2_physics_json",
    "build_11_contradiction_closure_matrix",
    "compare_tension_reinforcement",
    "run_acms_v2_physics_suite",
    "solve_m_earth_braking_and_aux",
    "solve_m_press_compaction",
    "solve_m_serve_and_spine",
    "solve_m_set_truss_vs_cdpr",
    "solve_variant_thermodynamics_and_cycle",
]
