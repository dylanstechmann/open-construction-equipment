# SPDX-License-Identifier: Apache-2.0
"""Offline strict CSV/JSON integrity and cross-reference checks."""

from __future__ import annotations

from collections import deque
import csv
import hashlib
import io
import math
import os
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from .acms_hardware import (
    ACMS_HARDWARE_PACKAGES,
    ACMS_HW_SCHEMA_INPUT,
    ACMS_HW_SCHEMA_RESULT,
    acms_hardware_result_json,
    build_acms_hardware_suite_envelope,
    calculate_acms_hardware_analysis,
    load_acms_hardware_input,
)
from .acms_io import confined_file_cache, resolve_confined_file
from .acms_v2_physics import (
    ACMS_V2_HARDWARE_PACKAGES,
    ACMS_V2_RIG_BENCH_PACKAGES,
)
from .acms_v2_rig1 import (
    RIG1_RECORD_FIELDS,
    RIG1_SYNTHETIC_PROVENANCE,
    rig1_records_to_csv,
    run_acms_v2_rig1_suite,
    synthetic_rig1_records,
)
from .acms_v2_rig1_drawings import render_rig1_drawings
from .acms_v2_rig0 import (
    RIG0_RECORD_FIELDS,
    RIG0_SYNTHETIC_PROVENANCE,
    rig0_records_to_csv,
    run_acms_v2_rig0_suite,
    synthetic_rig0_records,
)
from .acms_v2_rig0_drawings import render_rig0_drawings
from .acms_v2_rig2 import (
    RECORD_FIELDS,
    SYNTHETIC_PROVENANCE,
    rig2_records_to_csv,
    run_acms_v2_rig2_suite,
    synthetic_rig2_records,
)
from .acms_v2_rig2_drawings import render_rig2_drawings
from .acms_v2_rig3 import (
    RIG3_RECORD_FIELDS,
    RIG3_SYNTHETIC_PROVENANCE,
    rig3_records_to_csv,
    run_acms_v2_rig3_suite,
    synthetic_rig3_records,
)
from .acms_v2_rig3_drawings import render_rig3_drawings
from .acms_v2_rig4 import (
    RIG4_RECORD_FIELDS,
    RIG4_SYNTHETIC_PROVENANCE,
    rig4_records_to_csv,
    run_acms_v2_rig4_suite,
    synthetic_rig4_records,
)
from .acms_v2_rig4_drawings import render_rig4_drawings
from .acms_v2_rig5 import (
    RIG5_RECORD_FIELDS,
    RIG5_SYNTHETIC_PROVENANCE,
    rig5_records_to_csv,
    run_acms_v2_rig5_suite,
    synthetic_rig5_records,
)
from .acms_v2_rig5_drawings import render_rig5_drawings
from .acms_v2_feedstock_cells import (
    CELL_RECORD_FIELDS,
    CELL_SYNTHETIC_PROVENANCE,
    cells_records_to_csv,
    run_acms_v2_cells_suite,
    synthetic_cells_records,
)
from .acms_v2_feedstock_drawings import render_cells_drawings
from .acms_v2_fleet_bootstrap import (
    FLEET_RECORD_FIELDS,
    FLEET_SYNTHETIC_PROVENANCE,
    fleet_records_to_csv,
    run_acms_v2_fleet_suite,
    synthetic_fleet_records,
)
from .acms_v2_fleet_drawings import render_fleet_drawings
from .acms_v2_studio import (
    ACMS_V2_HTML_REL,
    build_acms_v2_suite_bundle,
    render_acms_v2_studio_html,
)
from .agriculture_support import agriculture_support_json, export_agriculture_support
from .bom import read_bom
from .ctl01_tbd_sizing import (
    CTL01_TBD_CASE_SPECS,
    calculate_brake_architecture_sizing,
    calculate_chassis_structure_weld_screen,
    calculate_cooling_package_envelope,
    calculate_hydraulic_relief_hose_sizing,
    load_brk001_input,
    load_hyd002_input,
    load_str001_input,
    load_thm001_input,
)
from .bunker import (
    BunkerPlanInput, component_manifest_export, component_manifest_json, construction_energy_json,
    construction_resource_export, construction_resource_json, gate_evidence_ledger_export,
    gate_evidence_ledger_json, load_bunker_input, load_bunker_registers,
    load_bunker_site, load_multilevel_bunker_input, multilevel_construction_resource_export,
    multilevel_construction_resource_json, plan_bunker,
)
from .cad_blender import (
    CadExportResult,
    ExportArtifact,
    cad_export_result_json,
    export_wavefront,
    generate_blender_python,
    generate_freecad_python,
    generate_mujoco_mjcf,
    generate_openscad,
    load_cad_scene,
    mesh_box,
)
from .cap_inc_fab_plan_v2 import (
    PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256,
    build_cap_inc_fab_plan_v2,
)
from .config import ConfigError, load_json, load_mission_config, load_simulation_config, parse_json_text
from .economics import compare_pathways, economics_result_json, load_economics_input
from .equipment_catalog import (
    CATALOG_DATABASE_REL,
    SHOWROOM_ARTIFACT_SPECS,
    _build_all_showroom_payloads,
    _collect_showroom_instances,
    _primitive_aabb,
    build_equipment_catalog_report,
    catalog_report_json,
    load_equipment_database,
    parse_kit_spec,
    plan_equipment_kit,
    resolve_application_part_usages,
)
from .mpg_mechanics import (
    MPG_INPUT_REL,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
    mpg_mechanics_result_json,
)
from .mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    generate_mpg_mujoco_xml,
    load_mpg_sim_input,
    mpg_sim_result_json,
    mpg_sim_svg,
    run_mpg_simulation,
)
from .mpg_detail import (
    MPG_DRAWING_FILES,
    calculate_mpg_detail,
    mpg_detail_result_json,
    render_mpg_drawings,
)
from .mpg_bench import (
    MPG_BENCH_DRAWING_FILE,
    MPG_BENCH_RECORDS_REL,
    MPG_BENCH_SYNTHETIC_PROVENANCE,
    calculate_mpg_bench,
    load_mpg_bench_records,
    mpg_bench_result_json,
    render_mpg_bench_drawing,
)
from .mpg_electrical import (
    MPG_ELECTRICAL_DRAWING_FILE,
    MPG_ELECTRICAL_INPUT_REL,
    calculate_mpg_electrical,
    load_mpg_electrical_input,
    mpg_electrical_result_json,
    render_mpg_electrical_drawing,
)
from .mpg_frame import (
    MPG_FRAME_DRAWING_FILE,
    calculate_mpg_frame,
    mpg_frame_result_json,
    render_mpg_frame_drawing,
)
from .mpg_lift_sync import (
    MPG_LIFT_SYNC_DRAWING_FILE,
    calculate_mpg_lift_sync,
    mpg_lift_sync_result_json,
    render_mpg_lift_sync_drawing,
)
from .mpg_safety_case import (
    MPG_SAFETY_CASE_DRAWING_FILE,
    calculate_mpg_safety_case,
    mpg_safety_case_result_json,
    render_mpg_safety_case_drawing,
)
from .mpg_foundation import (
    MPG_FOUNDATION_DRAWING_FILE,
    calculate_mpg_foundation,
    mpg_foundation_result_json,
    render_mpg_foundation_drawing,
)
from .mpg_erection_climate import (
    MPG_ERECTION_CLIMATE_DRAWING_FILE,
    calculate_mpg_erection_climate,
    mpg_erection_climate_result_json,
    render_mpg_erection_climate_drawing,
)
from .mpg_dynamics_fatigue import (
    MPG_DYNAMICS_FATIGUE_DRAWING_FILE,
    calculate_mpg_dynamics_fatigue,
    mpg_dynamics_fatigue_result_json,
    render_mpg_dynamics_fatigue_drawing,
)
from .mpg_hydraulics_acoustics import (
    MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE,
    calculate_mpg_hydraulics_acoustics,
    mpg_hydraulics_acoustics_result_json,
    render_mpg_hydraulics_acoustics_drawing,
)
from .mpg_space_frame import (
    MPG_SPACE_FRAME_DRAWING_FILE,
    calculate_mpg_space_frame,
    mpg_space_frame_result_json,
    render_mpg_space_frame_drawing,
)
from .mpg_dispatch_queue import (
    MPG_DISPATCH_QUEUE_DRAWING_FILE,
    calculate_mpg_dispatch_queue,
    mpg_dispatch_queue_result_json,
    render_mpg_dispatch_queue_drawing,
)
from .mpg_fire_corrosion_carbon import (
    MPG_FIRE_CORROSION_CARBON_DRAWING_FILE,
    calculate_mpg_fire_corrosion_carbon,
    mpg_fire_corrosion_carbon_result_json,
    render_mpg_fire_corrosion_carbon_drawing,
)
from .mpg_vehicle_ergonomics import (
    MPG_VEHICLE_ERGONOMICS_DRAWING_FILE,
    calculate_mpg_vehicle_ergonomics,
    mpg_vehicle_ergonomics_result_json,
    render_mpg_vehicle_ergonomics_drawing,
)
from .mpg_power_blackout_ev import (
    MPG_POWER_BLACKOUT_EV_DRAWING_FILE,
    calculate_mpg_power_blackout_ev,
    mpg_power_blackout_ev_result_json,
    render_mpg_power_blackout_ev_drawing,
)
from .mpg_interlock_v2 import (
    MPG_INTERLOCK_V2_DRAWING_FILE,
    calculate_mpg_interlock_v2,
    mpg_interlock_v2_result_json,
    render_mpg_interlock_v2_drawing,
)
from .mpg_interlock_reliability import (
    MPG_INTERLOCK_RELIABILITY_DRAWING_FILE,
    calculate_mpg_interlock_reliability,
    mpg_interlock_reliability_result_json,
    render_mpg_interlock_reliability_drawing,
)
from .engineering import LongitudinalAnalysisInput, calculate_static_longitudinal, load_analysis_input
from .engineering_cases import (
    analysis_result_json,
    calculate_cross_slope_fault,
    calculate_electrical_thermal_screen,
    calculate_forward_braking,
    calculate_hydraulic_screen,
    load_electrical_thermal_input,
    load_hydraulic_input,
    load_lc002_input,
    load_lc003_input,
)
from .explorer import (
    EXPLORER_BUNDLE_REL,
    EXPLORER_HTML_REL,
    EXPLORER_NOJEKYLL_REL,
    PORTFOLIO_SUMMARY_REL,
    check_committed_explorer_artifacts,
)
from .fab_schedule import (
    PINNED_SCENARIO_V2_SHA256,
    build_fabrication_bay_schedule,
    load_settlement_scenario_v2,
    validate_fabrication_bay_schedule,
)
from .fabrication_readiness import (
    build_fabrication_readiness,
    canonical_readiness_bytes,
    validate_fabrication_readiness,
)
from .geohazard_rural import (
    adapt_to_existing_site,
    geohazard_result_json,
    load_geohazard_document,
    parse_geohazard_input,
    screen_candidate_parcels,
)
from .maintenance import evaluate_maintenance, load_service_history, load_service_plan
from .operations_handoff import (
    DEFAULT_OPERATING_CYCLE_DAYS,
    build_operating_cycles,
    build_operating_handoff,
    canonical_component_manifest_sha256,
    export_robot_interfaces,
    load_operating_handoff_input,
    operating_cycles_json,
    operating_handoff_json,
    robot_interfaces_json,
)
from .physics import EvidenceStatus, evaluate_physics, load_physics_input, physics_result_json
from .powertrain import compare_powertrains, load_powertrain_input, powertrain_result_json
from .resources import default_data_root, is_source_repository
from .settlement import (
    PINNED_SCENARIO_SHA256,
    build_settlement_contribution,
    canonical_json_bytes,
    load_settlement_scenario,
)
from .settlement_003 import (
    PINNED_SCENARIO_V3_SHA256,
    build_settlement_003_contribution,
)
from .settlement_004 import (
    PINNED_SCENARIO_V4_SHA256,
    build_settlement_004_contribution,
)
from .settlement_004_contract import (
    OperationsError as OperationsV4Error,
    canonical_json_bytes as canonical_settlement_004_bytes,
    load_scenario as load_settlement_scenario_v4,
)
from .settlement_005 import (
    PINNED_SCENARIO_V5_SHA256,
    build_settlement_005_contribution,
)
from .settlement_005_contract import (
    ContractError as OperationsV5Error,
    canonical_json_bytes as canonical_settlement_005_bytes,
    load_scenario as load_settlement_scenario_v5,
    sha256_bytes as sha256_settlement_005_bytes,
)
from .settlement_006 import (
    PINNED_SCENARIO_V6_SHA256,
    build_settlement_006_contribution,
)
from .settlement_006_contract import (
    ContractError as OperationsV6Error,
    canonical_json_bytes as canonical_settlement_006_bytes,
    load_scenario as load_settlement_scenario_v6,
    sha256_bytes as sha256_settlement_006_bytes,
)
from .settlement_007 import (
    PINNED_SCENARIO_V7_SHA256,
    build_settlement_007_contribution,
)
from .settlement_007_contract import (
    ContractError as OperationsV7Error,
    canonical_json_bytes as canonical_settlement_007_bytes,
    load_scenario as load_settlement_scenario_v7,
    sha256_bytes as sha256_settlement_007_bytes,
)
from .workshop_campaign_bom_v1 import (
    PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256,
    PINNED_PHASE3_S7_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256,
    build_workshop_campaign_bom_v1,
)
from .workshop_gantt_v1 import (
    PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S6_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256,
    build_workshop_gantt_v1,
)
from .settlement_multisite import (
    build_settlement_multisite,
)
from .settlement_operations import (
    OperationsError,
    canonical_json_bytes as canonical_operations_bytes,
    load_scenario as load_settlement_scenario_v3,
)

IGNORED_PARTS = {".git", ".venv", "venv", "builds", "__pycache__"}
_PROVENANCE_TOP_LEVEL = frozenset({"AGENTS.md", "CHANGELOG.md", "LICENSE", "NOTICE.md", "README.md"})
_PROVENANCE_DIRS = frozenset({"configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects"})
_PROVENANCE_SUFFIXES = frozenset({".csv", ".html", ".json", ".md", ".scad"})
_OWNER_ATTRIBUTION = re.compile(
    r"\bowner(?:[- ](?:provided|supplied|authored|approved)|\s+concept\s+target)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:not|never|without|no|false)\b[^.;\n]*$", re.IGNORECASE)


def repository_root() -> Path:
    return default_data_root()


def _scan_tree(root: Path, *, include_provenance: bool) -> tuple[list[Path], list[Path], list[Path]]:
    """Single-pass pruned directory scan excluding ignored trees."""

    json_files: list[Path] = []
    csv_files: list[Path] = []
    provenance_files: list[Path] = []

    def walk(directory: Path, in_provenance_dir: bool, is_root: bool) -> None:
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if name in IGNORED_PARTS:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    child_prov = in_provenance_dir or (is_root and name in _PROVENANCE_DIRS)
                    walk(Path(entry.path), child_prov, False)
                elif entry.is_file(follow_symlinks=True):
                    if name.endswith(".json"):
                        json_files.append(Path(entry.path))
                    elif name.endswith(".csv"):
                        csv_files.append(Path(entry.path))
                    if include_provenance:
                        if is_root and name in _PROVENANCE_TOP_LEVEL:
                            provenance_files.append(Path(entry.path))
                        elif in_provenance_dir:
                            _, extension = os.path.splitext(name)
                            if extension.lower() in _PROVENANCE_SUFFIXES:
                                provenance_files.append(Path(entry.path))

    walk(root, False, True)
    json_files.sort()
    csv_files.sort()
    provenance_files.sort()
    return json_files, csv_files, provenance_files


def _files(root: Path, suffix: str) -> list[Path]:
    matched: list[Path] = []

    def walk(directory: Path) -> None:
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if name in IGNORED_PARTS:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    walk(Path(entry.path))
                elif entry.is_file(follow_symlinks=True) and name.endswith(suffix):
                    matched.append(Path(entry.path))

    walk(root)
    matched.sort()
    return matched


def _service_ids(root: Path) -> set[str]:
    path = root / "maintenance/ctl01/service-schedule.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["service_id"] for row in csv.DictReader(handle, strict=True)}


def _available_hardware_trace_ids(root: Path) -> tuple[set[str], dict[str, dict[str, str]]]:
    """Read the five canonical hardware/ctl01 source registers once."""

    def csv_ids(relative: str, column: str) -> set[str]:
        with (root / relative).open(newline="", encoding="utf-8") as handle:
            return {row[column] for row in csv.DictReader(handle, strict=True)}

    with (root / "hardware/ctl01/mechanical/load-case-register.csv").open(newline="", encoding="utf-8") as handle:
        load_cases = {row["load_case_id"]: row for row in csv.DictReader(handle, strict=True)}
    design_inputs = load_json(root / "hardware/ctl01/design-inputs.json")
    design_ids = {item["id"] for item in design_inputs["parameters"]}
    interface_text = (root / "hardware/ctl01/interface-control.md").read_text(encoding="utf-8")
    interface_ids = set(re.findall(r"\|\s*(IF-[A-Z]+-\d{3})\s*\|", interface_text))
    available = (
        set(load_cases)
        | design_ids
        | csv_ids("hardware/ctl01/safety/safety-requirements.csv", "requirement_id")
        | csv_ids("hardware/ctl01/safety/hazard-register.csv", "hazard_id")
        | interface_ids
    )
    return available, load_cases


def validate_analysis_source_traces(root: Path, model: LongitudinalAnalysisInput) -> None:
    """Resolve every AN-LC-001A trace ID to the checked-out source registers."""

    available, load_cases = _available_hardware_trace_ids(root)
    missing = set(model.trace_ids) - available
    if missing:
        raise ConfigError(f"analysis trace IDs missing from source registers: {', '.join(sorted(missing))}")
    lc001 = load_cases["LC-001"]
    if model.analysis_id not in lc001["evidence_reference"] or "partial unreviewed" not in lc001["evidence_reference"]:
        raise ConfigError("LC-001 must reference AN-LC-001A only as partial unreviewed analysis")
    if lc001["status"] != "TBD":
        raise ConfigError("LC-001 overall status must remain TBD")


def validate_extended_analysis_source_traces(root: Path, models: dict[str, Any]) -> None:
    """Resolve every Phase 2 analysis trace ID and verify LC-002/LC-003/LC-004 TBD linkage."""

    available, load_cases = _available_hardware_trace_ids(root)
    for case_name, model in models.items():
        missing = set(model.trace_ids) - available
        if missing:
            raise ConfigError(
                f"{case_name} analysis trace IDs missing from source registers: {', '.join(sorted(missing))}"
            )
    expected_lc_links = (
        ("lc002", "LC-002", "AN-LC-002A", ("partial unreviewed",)),
        ("lc003", "LC-003", "AN-LC-003A", ("partial unreviewed",)),
        ("hydraulic", "LC-004", "AN-HYD-001A", ("partial unreviewed", "no lift-arm structural FEA")),
    )
    for case_name, lc_id, analysis_id, required_phrases in expected_lc_links:
        if case_name not in models:
            continue
        row = load_cases[lc_id]
        if row["status"] != "TBD":
            raise ConfigError(f"{lc_id} overall status must remain TBD")
        ref = row["evidence_reference"]
        if analysis_id not in ref or any(phrase not in ref for phrase in required_phrases):
            raise ConfigError(f"{lc_id} must reference {analysis_id} only as partial unreviewed analysis")


def validate_bunker_cad_geometry(root: Path, model: BunkerPlanInput) -> None:
    """Source-only check: the example SI geometry must equal canonical CAD mm values."""
    cad_path = root / "projects/bunker01/cad/parameters.scad"
    text = cad_path.read_text(encoding="utf-8")
    assignments = {
        match.group(1): float(match.group(2))
        for match in re.finditer(r"(?m)^([a-z][a-z0-9_]*)\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*;", text)
    }
    fields = {
        "internal_length": "internal_length_m",
        "internal_width": "internal_width_m",
        "internal_height": "internal_height_m",
        "wall_thickness": "wall_thickness_m",
        "floor_thickness": "floor_thickness_m",
        "roof_thickness": "roof_thickness_m",
        "working_space": "working_space_m",
        "drainage_layer": "drainage_layer_m",
        "roof_cover": "roof_cover_m",
    }
    for cad_name, attribute in fields.items():
        if cad_name not in assignments:
            raise ConfigError(f"CAD parameter {cad_name} is missing")
        cad_m = assignments[cad_name] / 1000.0
        example_m = getattr(model.geometry, attribute)
        if not math.isclose(cad_m, example_m, rel_tol=0.0, abs_tol=1e-12):
            raise ConfigError(f"bunker example {attribute}={example_m} does not match CAD {cad_name}={cad_m} m")


def _validate_design_inputs(value: dict[str, Any]) -> None:
    parameters = value.get("parameters")
    if not isinstance(parameters, list):
        raise ValueError("design-inputs parameters must be an array")
    for index, parameter in enumerate(parameters):
        if not isinstance(parameter, dict):
            raise ValueError(f"design-inputs parameter {index} must be an object")
        number = parameter.get("value")
        if isinstance(number, (int, float)) and not isinstance(number, bool):
            try:
                finite = math.isfinite(float(number))
            except (OverflowError, ValueError):
                finite = False
            if not finite:
                raise ValueError(f"design-inputs parameter {parameter.get('id', index)} value must be finite")


def _false_owner_attribution(text: str) -> bool:
    low = text.lower()
    idx = low.find("owner")
    if idx < 0:
        return False
    pos = idx
    n = len(low)
    while pos >= 0:
        line_start = low.rfind("\n", 0, pos) + 1
        line_end = low.find("\n", pos)
        if line_end < 0:
            line_end = n
        line = text[line_start:line_end]
        for match in _OWNER_ATTRIBUTION.finditer(line):
            # BUNKER-01 gate/handover records require future owner approval; they do
            # not attribute the current synthetic assumptions to the owner.
            required_future_approval = (
                match.group(0).lower() == "owner-approved"
                and ("UNRESOLVED" in line.upper() or "requirements and legal basis" in line.lower())
            )
            if not required_future_approval and not _NEGATION.search(line[:match.start()]):
                return True
        pos = low.find("owner", line_end)
    return False


def _provenance_files(root: Path) -> list[Path]:
    _, _, provenance_files = _scan_tree(root, include_provenance=True)
    return provenance_files


def _validate_cad_scene_in_memory(scene: Any) -> tuple[str, ...]:
    """Generate every CAD representation without creating output or importing tools."""

    for body in scene.bodies:
        mesh_box(body)
    obj, mtl = export_wavefront(scene)
    blender = generate_blender_python(scene)
    mjcf = generate_mujoco_mjcf(scene)
    openscad = generate_openscad(scene)
    freecad = generate_freecad_python(scene)
    if "mtllib scene.mtl\n" not in obj:
        raise ConfigError("generated OBJ must reference scene.mtl")
    ET.fromstring(mjcf)
    compile(blender, "blender_scene.py", "exec")
    compile(freecad, "scene_freecad.py", "exec")
    for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
        if openscad.count(opening) != openscad.count(closing):
            raise ConfigError("generated OpenSCAD delimiters are unbalanced")
    return obj, mtl, blender, mjcf, openscad, freecad


def _cad_export_result_in_memory(scene: Any, generated: tuple[str, ...]) -> CadExportResult:
    """Build the exact CadExportResult envelope from already-generated artifact text."""

    obj, mtl, blender, mjcf, openscad, freecad = generated
    specs = (
        ("scene.obj", "model/obj", obj),
        ("scene.mtl", "model/mtl", mtl),
        ("blender_scene.py", "text/x-python", blender),
        ("ctl01_bunker_physics.xml", "application/xml", mjcf),
        ("scene.scad", "text/plain", openscad),
        ("scene_freecad.py", "text/x-python", freecad),
    )
    artifacts = tuple(
        ExportArtifact(
            filename,
            media_type,
            hashlib.sha256(payload := text.encode("utf-8")).hexdigest(),
            len(payload),
        )
        for filename, media_type, text in specs
    )
    return CadExportResult(scene.scene_id, EvidenceStatus.SIMULATED_UNREVIEWED, artifacts)


def _assert_no_open_schema_objects(node: Any, path: str) -> None:
    """Verify every object node in a strict schema declares properties and additionalProperties=false."""
    if not isinstance(node, dict):
        return
    if node.get("type") == "object":
        if node.get("additionalProperties") is not False or "properties" not in node:
            raise ConfigError(f"{path} contains an unconstrained object schema node")
    for key, val in node.items():
        if isinstance(val, dict):
            _assert_no_open_schema_objects(val, f"{path}.{key}")
        elif isinstance(val, list):
            for idx, item in enumerate(val):
                _assert_no_open_schema_objects(item, f"{path}.{key}[{idx}]")


def _validate_against_local_schema(
    value: Any,
    schema: dict[str, Any],
    defs: dict[str, Any],
    path: str,
) -> None:
    """Pure-stdlib recursive Draft 2020-12 subset validator for strict ACMS-V2 schemas."""
    if "$ref" in schema:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            raise ConfigError(f"{path}: unsupported schema $ref {ref!r}")
        target = defs.get(ref.removeprefix("#/$defs/"))
        if not isinstance(target, dict):
            raise ConfigError(f"{path}: unresolved schema $ref {ref!r}")
        _validate_against_local_schema(value, target, defs, path)
        return
    if "oneOf" in schema:
        matches = 0
        for branch in schema["oneOf"]:
            try:
                _validate_against_local_schema(value, branch, defs, path)
                matches += 1
            except ConfigError:
                pass
        if matches != 1:
            raise ConfigError(f"{path}: expected exactly 1 oneOf match, got {matches}")
        return
    if "const" in schema and (value != schema["const"] or type(value) is not type(schema["const"])):
        if not (isinstance(value, (int, float)) and not isinstance(value, bool) and isinstance(schema["const"], (int, float)) and not isinstance(schema["const"], bool) and value == schema["const"]):
            raise ConfigError(f"{path}: expected const {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise ConfigError(f"{path}: value {value!r} not in enum {schema['enum']!r}")
    expected_type = schema.get("type")
    if expected_type is not None:
        allowed = expected_type if isinstance(expected_type, list) else [expected_type]
        type_ok = False
        for t in allowed:
            if t == "null" and value is None:
                type_ok = True
            elif t == "boolean" and isinstance(value, bool):
                type_ok = True
            elif t == "integer" and isinstance(value, int) and not isinstance(value, bool):
                type_ok = True
            elif t == "number" and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)):
                type_ok = True
            elif t == "string" and isinstance(value, str):
                type_ok = True
            elif t == "array" and isinstance(value, list):
                type_ok = True
            elif t == "object" and isinstance(value, dict):
                type_ok = True
        if not type_ok:
            raise ConfigError(f"{path}: expected type {expected_type!r}, got {type(value).__name__}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            raise ConfigError(f"{path}: {value} < minimum {schema['minimum']}")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            raise ConfigError(f"{path}: {value} <= exclusiveMinimum {schema['exclusiveMinimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise ConfigError(f"{path}: {value} > maximum {schema['maximum']}")
        if "exclusiveMaximum" in schema and value >= schema["exclusiveMaximum"]:
            raise ConfigError(f"{path}: {value} >= exclusiveMaximum {schema['exclusiveMaximum']}")
    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        raise ConfigError(f"{path}: string shorter than minLength {schema['minLength']}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            raise ConfigError(f"{path}: list len {len(value)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise ConfigError(f"{path}: list len {len(value)} > maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(value):
                _validate_against_local_schema(item, item_schema, defs, f"{path}[{idx}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        req = schema.get("required", ())
        for key in req:
            if key not in value:
                raise ConfigError(f"{path}: missing required key {key!r}")
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(props)
            if extra:
                raise ConfigError(f"{path}: unexpected additional keys {sorted(extra)}")
        for key, item in value.items():
            if key in props:
                _validate_against_local_schema(item, props[key], defs, f"{path}.{key}")


def _validate_rig1_committed_artifacts(root: Path) -> None:
    """Committed Rig 1 drawings, synthetic example CSV, and template header must match deterministic generators."""
    for name, expected in render_rig1_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig1-manifold-bench/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 1 drawing drifted from generator: hardware/acms-v2-rig1-manifold-bench/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig1/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig1_records_to_csv(synthetic_rig1_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig1/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig1-manifold-bench/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RIG1_RECORD_FIELDS):
        raise ConfigError("Rig 1 run-record template header drifted from RIG1_RECORD_FIELDS")


def _validate_rig2_committed_artifacts(root: Path) -> None:
    """Committed Rig 2 drawings and the synthetic example CSV must equal their deterministic generators."""
    for name, expected in render_rig2_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig2-mpress-die/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 2 drawing drifted from generator: hardware/acms-v2-rig2-mpress-die/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig2/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig2_records_to_csv(synthetic_rig2_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig2/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig2-mpress-die/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RECORD_FIELDS):
        raise ConfigError("Rig 2 run-record template header drifted from RECORD_FIELDS")


def _validate_rig3_committed_artifacts(root: Path) -> None:
    """Committed Rig 3 drawings, synthetic example CSV, and template header must match deterministic generators."""
    for name, expected in render_rig3_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig3-mset-truss/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 3 drawing drifted from generator: hardware/acms-v2-rig3-mset-truss/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig3/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig3_records_to_csv(synthetic_rig3_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig3/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig3-mset-truss/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RIG3_RECORD_FIELDS):
        raise ConfigError("Rig 3 run-record template header drifted from RIG3_RECORD_FIELDS")


def _validate_rig4_committed_artifacts(root: Path) -> None:
    """Committed Rig 4 drawings, synthetic example CSV, and template header must match deterministic generators."""
    for name, expected in render_rig4_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig4-mserve-spine/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 4 drawing drifted from generator: hardware/acms-v2-rig4-mserve-spine/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig4/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig4_records_to_csv(synthetic_rig4_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig4/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig4-mserve-spine/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RIG4_RECORD_FIELDS):
        raise ConfigError("Rig 4 run-record template header drifted from RIG4_RECORD_FIELDS")


def _validate_rig5_committed_artifacts(root: Path) -> None:
    """Committed Rig 5 drawings, synthetic example CSV, and template header must match deterministic generators."""
    for name, expected in render_rig5_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig5-closed-loop-room/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 5 drawing drifted from generator: hardware/acms-v2-rig5-closed-loop-room/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig5/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig5_records_to_csv(synthetic_rig5_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig5/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig5-closed-loop-room/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RIG5_RECORD_FIELDS):
        raise ConfigError("Rig 5 run-record template header drifted from RIG5_RECORD_FIELDS")


def _validate_cells_committed_artifacts(root: Path) -> None:
    """Committed Stage 1-3 feedstock-cells drawings, synthetic example CSV, and template header must match generators."""
    for name, expected in render_cells_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-feedstock-cells/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Feedstock cells drawing drifted from generator: hardware/acms-v2-feedstock-cells/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-cells/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = cells_records_to_csv(synthetic_cells_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-cells/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-feedstock-cells/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(CELL_RECORD_FIELDS):
        raise ConfigError("Feedstock cells run-record template header drifted from CELL_RECORD_FIELDS")


def _validate_rig0_committed_artifacts(root: Path) -> None:
    """Committed Rig 0 drawings, synthetic example CSV, and template header must match deterministic generators."""
    for name, expected in render_rig0_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-rig0-mearth-site/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Rig 0 drawing drifted from generator: hardware/acms-v2-rig0-mearth-site/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-rig0/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = rig0_records_to_csv(synthetic_rig0_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-rig0/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-rig0-mearth-site/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(RIG0_RECORD_FIELDS):
        raise ConfigError("Rig 0 run-record template header drifted from RIG0_RECORD_FIELDS")


def _validate_fleet_committed_artifacts(root: Path) -> None:
    """Committed Fleet Bootstrap drawings, synthetic example CSV, and template header must match generators."""
    for name, expected in render_fleet_drawings().items():
        path = resolve_confined_file(root, f"hardware/acms-v2-fleet-bootstrap/drawings/{name}", missing_ok=False)
        if path is None or path.read_bytes() != expected.encode("ascii"):
            raise ConfigError(f"Fleet Bootstrap drawing drifted from generator: hardware/acms-v2-fleet-bootstrap/drawings/{name}")
    example = resolve_confined_file(root, "examples/acms-v2-fleet/synthetic-self-test-records.csv", missing_ok=False)
    expected_csv = fleet_records_to_csv(synthetic_fleet_records()).encode("ascii")
    if example is None or example.read_bytes() != expected_csv:
        raise ConfigError("examples/acms-v2-fleet/synthetic-self-test-records.csv drifted from generator")
    template = resolve_confined_file(root, "hardware/acms-v2-fleet-bootstrap/protocol/run-record-template.csv", missing_ok=False)
    if template is None or template.read_text(encoding="ascii").strip() != ",".join(FLEET_RECORD_FIELDS):
        raise ConfigError("Fleet Bootstrap run-record template header drifted from FLEET_RECORD_FIELDS")


def _validate_new_schema_envelopes(
    root: Path,
    json_cache: dict[Path, dict[str, Any]] | None = None,
    v050_outputs: dict[str, dict[str, Any] | None] | None = None,
) -> None:
    def read_cached_json(path: Path) -> dict[str, Any]:
        if json_cache is not None and path in json_cache:
            return json_cache[path]
        return load_json(path)

    pairs = (
        ("physics-input.schema.json", "examples/physics/synthetic-physics.json"),
        ("cad-scene.schema.json", "examples/cad/synthetic-scene.json"),
        ("powertrain-input.schema.json", "examples/powertrain/synthetic-microgrid.json"),
        ("economics-input.schema.json", "examples/economics/synthetic-pathways.json"),
        ("operating-handoff-input.schema.json", "examples/operations/synthetic-operating-handoff.json"),
        ("analysis-lc002-input.schema.json", "examples/analysis/synthetic-lc002.json"),
        ("analysis-lc003-input.schema.json", "examples/analysis/synthetic-lc003.json"),
        ("analysis-hyd001-input.schema.json", "examples/analysis/synthetic-hyd001.json"),
        ("analysis-elc001-input.schema.json", "examples/analysis/synthetic-elc001.json"),
        ("analysis-brk001-input.schema.json", "examples/analysis/synthetic-brk001.json"),
        ("analysis-str001-input.schema.json", "examples/analysis/synthetic-str001.json"),
        ("analysis-hyd002-input.schema.json", "examples/analysis/synthetic-hyd002.json"),
        ("analysis-thm001-input.schema.json", "examples/analysis/synthetic-thm001.json"),
        *(("acms-hardware-analysis-input.schema.json", spec.input_rel) for spec in ACMS_HARDWARE_PACKAGES),
        ("portfolio-summary.schema.json", "docs/data/portfolio-summary.json"),
        ("equipment-database.schema.json", CATALOG_DATABASE_REL),
        ("mpg-mechanics-input.schema.json", MPG_INPUT_REL),
        ("mpg-electrical-input.schema.json", MPG_ELECTRICAL_INPUT_REL),
        ("mpg-sim-input.schema.json", MPG_SIM_DINING_RUSH_REL),
        ("mpg-sim-input.schema.json", MPG_SIM_TOWER_4L2B_REL),
    )
    for schema_name, example_name in pairs:
        schema = read_cached_json(root / "schemas" / schema_name)
        example = read_cached_json(root / example_name)
        if schema.get("additionalProperties") is not False:
            raise ConfigError(f"{schema_name} must reject additional properties")
        if set(schema.get("required", ())) != set(example) or set(schema.get("properties", ())) != set(example):
            raise ConfigError(f"{schema_name} top-level envelope does not match {example_name}")
    exp_schema = read_cached_json(root / "schemas/explorer-bundle.schema.json")
    exp_doc = read_cached_json(root / "docs/data/explorer-bundle.json")
    if exp_schema.get("additionalProperties") is not False:
        raise ConfigError("explorer-bundle.schema.json must reject additional properties")
    exp_props = set(exp_schema.get("properties", ()))
    exp_required = set(exp_schema.get("required", ()))
    if not set(exp_doc).issubset(exp_props) or not exp_required.issubset(exp_doc):
        raise ConfigError("explorer-bundle.schema.json top-level envelope does not match docs/data/explorer-bundle.json")
    if exp_doc.get("schema_version") == "1.1.0" and not (exp_required | {"acms01_summary"}).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.1.0 envelope must populate all required properties including acms01_summary"
        )
    if exp_doc.get("schema_version") == "1.2.0" and not (exp_required | {"acms01_summary", "mpg01_sim_and_detail"}).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.2.0 envelope must populate all required properties including acms01_summary and mpg01_sim_and_detail"
        )
    if exp_doc.get("schema_version") == "1.3.0" and not (
        exp_required | {"acms01_summary", "mpg01_sim_and_detail", "mpg01_lifecycle_and_safety"}
    ).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.3.0 envelope must populate all required properties including acms01_summary, mpg01_sim_and_detail, and mpg01_lifecycle_and_safety"
        )
    if exp_doc.get("schema_version") == "1.4.0" and not (
        exp_required
        | {"acms01_summary", "mpg01_sim_and_detail", "mpg01_lifecycle_and_safety", "mpg01_frame_and_recovery"}
    ).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.4.0 envelope must populate all required properties including acms01_summary, mpg01_sim_and_detail, mpg01_lifecycle_and_safety, and mpg01_frame_and_recovery"
        )
    if exp_doc.get("schema_version") == "1.5.0" and not (
        exp_required
        | {
            "acms01_summary",
            "mpg01_sim_and_detail",
            "mpg01_lifecycle_and_safety",
            "mpg01_frame_and_recovery",
            "mpg01_sync_safety_foundation",
        }
    ).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.5.0 envelope must populate all required properties including acms01_summary, mpg01_sim_and_detail, mpg01_lifecycle_and_safety, mpg01_frame_and_recovery, and mpg01_sync_safety_foundation"
        )
    if exp_doc.get("schema_version") == "1.6.0" and not (
        exp_required
        | {
            "acms01_summary",
            "mpg01_sim_and_detail",
            "mpg01_lifecycle_and_safety",
            "mpg01_frame_and_recovery",
            "mpg01_sync_safety_foundation",
            "mpg01_climate_dynamics_fatigue",
        }
    ).issubset(exp_doc):
        raise ConfigError(
            "explorer-bundle.schema.json 1.6.0 envelope must populate all required properties including acms01_summary, mpg01_sim_and_detail, mpg01_lifecycle_and_safety, mpg01_frame_and_recovery, mpg01_sync_safety_foundation, and mpg01_climate_dynamics_fatigue"
        )
    if exp_doc.get("schema_version") == "1.7.0" and set(exp_doc) != exp_props:
        raise ConfigError(
            "explorer-bundle.schema.json 1.7.0 envelope must populate all declared properties including acms01_summary, mpg01_sim_and_detail, mpg01_lifecycle_and_safety, mpg01_frame_and_recovery, mpg01_sync_safety_foundation, mpg01_climate_dynamics_fatigue, and mpg01_hydraulics_space_frame"
        )
    subset_input_pairs = (
        ("simulation-config.schema.json", "configs/ctl01.simulation.json"),
        ("mission.schema.json", "examples/missions/synthetic-yard.json"),
        ("service-interval-plan.schema.json", "maintenance/ctl01/service-intervals.json"),
        ("service-history.schema.json", "examples/maintenance/synthetic-service-history.json"),
        ("mpg-service-interval-plan.schema.json", "maintenance/mpg01/service-intervals.json"),
        ("mpg-service-history.schema.json", "examples/maintenance/synthetic-mpg01-service-history.json"),
        ("mpg-bench-input.schema.json", MPG_BENCH_RECORDS_REL),
    )
    for schema_name, example_name in subset_input_pairs:
        schema = read_cached_json(root / "schemas" / schema_name)
        example = read_cached_json(root / example_name)
        if schema.get("additionalProperties") is not False:
            raise ConfigError(f"{schema_name} must reject additional properties")
        if (not set(example).issubset(schema.get("properties", {}))
                or not set(schema.get("required", ())).issubset(example)):
            raise ConfigError(f"{schema_name} top-level envelope does not match {example_name}")
    schema = read_cached_json(root / "schemas/geohazard-rural.schema.json")
    if schema.get("additionalProperties") is not False:
        raise ConfigError("geohazard-rural.schema.json must reject additional properties")
    for example_name in ("examples/geohazard/synthetic-screen.json", "examples/geohazard/synthetic-adapt.json"):
        example = read_cached_json(root / example_name)
        if not set(example).issubset(schema.get("properties", {})) or not set(schema.get("required", ())).issubset(example):
            raise ConfigError(f"geohazard-rural.schema.json top-level envelope does not match {example_name}")
    outputs = v050_outputs or {}
    exact_output_schemas = (
        ("physics-result.schema.json", "physics"),
        ("cad-export-result.schema.json", "cad-export"),
        ("powertrain-result.schema.json", "powertrain"),
        ("economics-result.schema.json", "economics"),
        ("analysis-lc002-result.schema.json", "analysis-lc002"),
        ("analysis-lc003-result.schema.json", "analysis-lc003"),
        ("analysis-hyd001-result.schema.json", "analysis-hydraulic"),
        ("analysis-elc001-result.schema.json", "analysis-electrical-thermal"),
        ("analysis-brk001-result.schema.json", "analysis-brk001"),
        ("analysis-str001-result.schema.json", "analysis-str001"),
        ("analysis-hyd002-result.schema.json", "analysis-hyd002"),
        ("analysis-thm001-result.schema.json", "analysis-thm001"),
        ("mpg-mechanics-result.schema.json", "mpg-mechanics"),
        ("mpg-sim-result.schema.json", "mpg-sim-dining-rush"),
        ("mpg-sim-result.schema.json", "mpg-sim-tower-4l2b"),
        ("mpg-detail-result.schema.json", "mpg-detail"),
        ("mpg-bench-result.schema.json", "mpg-bench"),
        ("mpg-electrical-result.schema.json", "mpg-electrical"),
        ("mpg-frame-result.schema.json", "mpg-frame"),
        ("mpg-lift-sync-result.schema.json", "mpg-lift-sync"),
        ("mpg-safety-case-result.schema.json", "mpg-safety-case"),
        ("mpg-foundation-result.schema.json", "mpg-foundation"),
        ("mpg-erection-climate-result.schema.json", "mpg-erection-climate"),
        ("mpg-dynamics-fatigue-result.schema.json", "mpg-dynamics-fatigue"),
        ("mpg-hydraulics-acoustics-result.schema.json", "mpg-hydraulics-acoustics"),
        ("mpg-space-frame-result.schema.json", "mpg-space-frame"),
        ("mpg-dispatch-queue-result.schema.json", "mpg-dispatch-queue"),
        ("mpg-fire-corrosion-carbon-result.schema.json", "mpg-fire-corrosion-carbon"),
        ("mpg-vehicle-ergonomics-result.schema.json", "mpg-vehicle-ergonomics"),
        ("mpg-power-blackout-ev-result.schema.json", "mpg-power-blackout-ev"),
        ("mpg-interlock-v2-result.schema.json", "mpg-interlock-v2"),
        ("mpg-interlock-reliability-result.schema.json", "mpg-interlock-reliability"),
        ("showroom-export-result.schema.json", "showroom-export"),
        ("kirimoto-cam-manifest.schema.json", "kirimoto-cam-manifest"),
    )
    for schema_name, output_key in exact_output_schemas:
        out_schema = read_cached_json(root / "schemas" / schema_name)
        if out_schema.get("additionalProperties") is not False:
            raise ConfigError(f"{schema_name} must reject additional properties")
        payload = outputs.get(output_key)
        if payload is not None and (
            set(out_schema.get("required", ())) != set(payload)
            or set(out_schema.get("properties", ())) != set(payload)
        ):
            raise ConfigError(f"{schema_name} top-level envelope does not match {output_key} output")
    acms_hw_res_schema = read_cached_json(root / "schemas/acms-hardware-analysis-result.schema.json")
    acms_hw_defs = acms_hw_res_schema.get("$defs", {})
    single_def = acms_hw_defs.get("singleMachineResult", {})
    suite_def = acms_hw_defs.get("suiteResult", {})
    if single_def.get("additionalProperties") is not False or suite_def.get("additionalProperties") is not False:
        raise ConfigError("acms-hardware-analysis-result.schema.json variants must reject additional properties")
    for spec in ACMS_HARDWARE_PACKAGES:
        payload = outputs.get(f"acms-hw-{spec.machine_key}")
        if payload is not None and (
            set(single_def.get("required", ())) != set(payload)
            or set(single_def.get("properties", ())) != set(payload)
        ):
            raise ConfigError(
                f"acms-hardware-analysis-result.schema.json singleMachineResult envelope does not match acms-hw-{spec.machine_key}"
            )
    suite_payload = outputs.get("acms-hw-suite")
    if suite_payload is not None and (
        set(suite_def.get("required", ())) != set(suite_payload)
        or set(suite_def.get("properties", ())) != set(suite_payload)
    ):
        raise ConfigError("acms-hardware-analysis-result.schema.json suiteResult envelope does not match acms-hw-suite")
    v2_res_schema = read_cached_json(root / "schemas/acms-v2-analysis-result.schema.json")
    if v2_res_schema.get("additionalProperties") is not False:
        raise ConfigError("acms-v2-analysis-result.schema.json must reject additional properties")
    v2_defs = v2_res_schema.get("$defs", {})
    if len(v2_res_schema.get("oneOf", ())) != 3:
        raise ConfigError("acms-v2-analysis-result.schema.json must declare a 3-variant oneOf discriminator")
    _assert_no_open_schema_objects(v2_res_schema, "acms-v2-analysis-result.schema.json")
    for output_key, def_name in (
        ("acms-v2-physics", "physicsResult"),
        ("acms-v2-dynamics", "dynamicsResult"),
        ("acms-v2-suite", "suiteResult"),
    ):
        variant_def = v2_defs.get(def_name, {})
        if variant_def.get("additionalProperties") is not False:
            raise ConfigError(f"acms-v2-analysis-result.schema.json $defs.{def_name} must reject additional properties")
        payload = outputs.get(output_key)
        if payload is not None:
            if set(variant_def.get("required", ())) != set(payload) or set(variant_def.get("properties", ())) != set(payload):
                raise ConfigError(f"acms-v2-analysis-result.schema.json $defs.{def_name} envelope does not match {output_key}")
            _validate_against_local_schema(payload, variant_def, v2_defs, f"{output_key}")
    v2_comp_schema = read_cached_json(root / "schemas/acms-v2-compiler-output.schema.json")
    if v2_comp_schema.get("additionalProperties") is not False:
        raise ConfigError("acms-v2-compiler-output.schema.json must reject additional properties")
    _assert_no_open_schema_objects(v2_comp_schema, "acms-v2-compiler-output.schema.json")
    for vid in ("V0", "V1", "V2", "V3", "V4"):
        payload = outputs.get(f"acms-v2-compile-{vid}")
        if payload is not None:
            if set(v2_comp_schema.get("required", ())) != set(payload) or set(v2_comp_schema.get("properties", ())) != set(payload):
                raise ConfigError(f"acms-v2-compiler-output.schema.json top-level envelope does not match {vid}")
            _validate_against_local_schema(payload, v2_comp_schema, v2_comp_schema.get("$defs", {}), f"acms-v2-compile-{vid}")
    rig1_schema = read_cached_json(root / "schemas/acms-v2-rig1-result.schema.json")
    if rig1_schema.get("additionalProperties") is not False:
        raise ConfigError("acms-v2-rig1-result.schema.json must reject additional properties")
    _assert_no_open_schema_objects(rig1_schema, "acms-v2-rig1-result.schema.json")
    rig1_payload = outputs.get("acms-v2-rig1")
    if rig1_payload is not None:
        if set(rig1_schema.get("required", ())) != set(rig1_payload) or set(rig1_schema.get("properties", ())) != set(rig1_payload):
            raise ConfigError("acms-v2-rig1-result.schema.json top-level envelope does not match acms-v2-rig1")
        _validate_against_local_schema(rig1_payload, rig1_schema, rig1_schema.get("$defs", {}), "acms-v2-rig1")
    rig2_schema = read_cached_json(root / "schemas/acms-v2-rig2-result.schema.json")
    if rig2_schema.get("additionalProperties") is not False:
        raise ConfigError("acms-v2-rig2-result.schema.json must reject additional properties")
    _assert_no_open_schema_objects(rig2_schema, "acms-v2-rig2-result.schema.json")
    rig2_payload = outputs.get("acms-v2-rig2")
    if rig2_payload is not None:
        if set(rig2_schema.get("required", ())) != set(rig2_payload) or set(rig2_schema.get("properties", ())) != set(rig2_payload):
            raise ConfigError("acms-v2-rig2-result.schema.json top-level envelope does not match acms-v2-rig2")
        _validate_against_local_schema(rig2_payload, rig2_schema, rig2_schema.get("$defs", {}), "acms-v2-rig2")
    for rig_key, schema_file in (
        ("acms-v2-rig0", "schemas/acms-v2-rig0-result.schema.json"),
        ("acms-v2-rig3", "schemas/acms-v2-rig3-result.schema.json"),
        ("acms-v2-rig4", "schemas/acms-v2-rig4-result.schema.json"),
        ("acms-v2-rig5", "schemas/acms-v2-rig5-result.schema.json"),
        ("acms-v2-cells", "schemas/acms-v2-cells-result.schema.json"),
        ("acms-v2-fleet", "schemas/acms-v2-fleet-result.schema.json"),
        ("bunker-mining", "schemas/bunker-mining-result.schema.json"),
    ):
        rig_schema = read_cached_json(root / schema_file)
        if rig_schema.get("additionalProperties") is not False:
            raise ConfigError(f"{schema_file} must reject additional properties")
        _assert_no_open_schema_objects(rig_schema, schema_file)
        rig_payload = outputs.get(rig_key)
        if rig_payload is not None:
            if set(rig_schema.get("required", ())) != set(rig_payload) or set(rig_schema.get("properties", ())) != set(rig_payload):
                raise ConfigError(f"{schema_file} top-level envelope does not match {rig_key}")
            _validate_against_local_schema(rig_payload, rig_schema, rig_schema.get("$defs", {}), rig_key)
    for mpg_sim_schema_name in (
        "mpg-sim-input.schema.json",
        "mpg-sim-result.schema.json",
        "mpg-detail-result.schema.json",
        "mpg-bench-input.schema.json",
        "mpg-bench-result.schema.json",
        "mpg-electrical-result.schema.json",
        "mpg-frame-result.schema.json",
        "mpg-lift-sync-result.schema.json",
        "mpg-safety-case-result.schema.json",
        "mpg-foundation-result.schema.json",
        "mpg-erection-climate-result.schema.json",
        "mpg-dynamics-fatigue-result.schema.json",
        "mpg-hydraulics-acoustics-result.schema.json",
        "mpg-space-frame-result.schema.json",
        "mpg-dispatch-queue-result.schema.json",
        "mpg-fire-corrosion-carbon-result.schema.json",
        "mpg-vehicle-ergonomics-result.schema.json",
        "mpg-power-blackout-ev-result.schema.json",
        "mpg-interlock-v2-result.schema.json",
        "mpg-interlock-reliability-result.schema.json",
        "mpg-service-interval-plan.schema.json",
        "mpg-service-history.schema.json",
    ):
        _assert_no_open_schema_objects(read_cached_json(root / "schemas" / mpg_sim_schema_name), mpg_sim_schema_name)
    for local_schema_name, local_payload_obj, local_label in (
        ("mpg-bench-input.schema.json", read_cached_json(root / MPG_BENCH_RECORDS_REL), "mpg-bench-input"),
        ("mpg-bench-result.schema.json", outputs.get("mpg-bench"), "mpg-bench-result"),
        ("mpg-frame-result.schema.json", outputs.get("mpg-frame"), "mpg-frame-result"),
        ("mpg-lift-sync-result.schema.json", outputs.get("mpg-lift-sync"), "mpg-lift-sync-result"),
        ("mpg-safety-case-result.schema.json", outputs.get("mpg-safety-case"), "mpg-safety-case-result"),
        ("mpg-foundation-result.schema.json", outputs.get("mpg-foundation"), "mpg-foundation-result"),
        ("mpg-erection-climate-result.schema.json", outputs.get("mpg-erection-climate"), "mpg-erection-climate-result"),
        ("mpg-dynamics-fatigue-result.schema.json", outputs.get("mpg-dynamics-fatigue"), "mpg-dynamics-fatigue-result"),
        ("mpg-hydraulics-acoustics-result.schema.json", outputs.get("mpg-hydraulics-acoustics"), "mpg-hydraulics-acoustics-result"),
        ("mpg-space-frame-result.schema.json", outputs.get("mpg-space-frame"), "mpg-space-frame-result"),
        ("mpg-dispatch-queue-result.schema.json", outputs.get("mpg-dispatch-queue"), "mpg-dispatch-queue-result"),
        ("mpg-fire-corrosion-carbon-result.schema.json", outputs.get("mpg-fire-corrosion-carbon"), "mpg-fire-corrosion-carbon-result"),
        ("mpg-vehicle-ergonomics-result.schema.json", outputs.get("mpg-vehicle-ergonomics"), "mpg-vehicle-ergonomics-result"),
        ("mpg-power-blackout-ev-result.schema.json", outputs.get("mpg-power-blackout-ev"), "mpg-power-blackout-ev-result"),
        ("mpg-interlock-v2-result.schema.json", outputs.get("mpg-interlock-v2"), "mpg-interlock-v2-result"),
        ("mpg-interlock-reliability-result.schema.json", outputs.get("mpg-interlock-reliability"), "mpg-interlock-reliability-result"),
        ("mpg-service-interval-plan.schema.json", read_cached_json(root / "maintenance/mpg01/service-intervals.json"), "mpg-service-plan"),
        ("mpg-service-history.schema.json", read_cached_json(root / "examples/maintenance/synthetic-mpg01-service-history.json"), "mpg-service-history"),
    ):
        if local_payload_obj is not None:
            local_schema = read_cached_json(root / "schemas" / local_schema_name)
            _validate_against_local_schema(local_payload_obj, local_schema, local_schema.get("$defs", {}), local_label)
    cat_out_schema = read_cached_json(root / "schemas/equipment-catalog-report.schema.json")
    if cat_out_schema.get("additionalProperties") is not False:
        raise ConfigError("equipment-catalog-report.schema.json must reject additional properties")
    for output_key in ("equipment-catalog", "equipment-catalog-kit"):
        payload = outputs.get(output_key)
        if payload is not None and (
            not set(payload).issubset(cat_out_schema.get("properties", {}))
            or not set(cat_out_schema.get("required", ())).issubset(payload)
        ):
            raise ConfigError(f"equipment-catalog-report.schema.json top-level envelope does not match {output_key} output")
    geo_out_schema = read_cached_json(root / "schemas/geohazard-result.schema.json")
    if geo_out_schema.get("additionalProperties") is not False:
        raise ConfigError("geohazard-result.schema.json must reject additional properties")
    for output_key in ("geohazard-screen", "geohazard-adapt"):
        payload = outputs.get(output_key)
        if payload is not None and (
            not set(payload).issubset(geo_out_schema.get("properties", {}))
            or not set(geo_out_schema.get("required", ())).issubset(payload)
        ):
            raise ConfigError(f"geohazard-result.schema.json top-level envelope does not match {output_key} output")


def _validate_mpg01_registers(root: Path, mpg_model: Any) -> set[str]:
    """Source-only check: verify hardware/mpg01/ registers, IF-MPG-* definitions, cross-links, and AN-MPG-001A traces."""
    design_inputs = load_json(root / "hardware/mpg01/design-inputs.json")
    _validate_design_inputs(design_inputs)
    design_ids = {item["id"] for item in design_inputs["parameters"]}
    ic_text = (root / "hardware/mpg01/interface-control.md").read_text(encoding="utf-8")
    defined_if_ids = set(re.findall(r"\|\s*(IF-MPG-[A-Z]+-\d{3})\s*\|", ic_text))
    if len(defined_if_ids) < 9:
        raise ConfigError(
            f"hardware/mpg01/interface-control.md expected at least 9 IF-MPG-* definitions, found {len(defined_if_ids)}"
        )

    with (root / "hardware/mpg01/system-breakdown.csv").open(newline="", encoding="utf-8") as handle:
        sb_rows = list(csv.DictReader(handle, strict=True))
    referenced_if_ids: set[str] = set()
    for row in sb_rows:
        if "key_interfaces" not in row:
            raise ConfigError("hardware/mpg01/system-breakdown.csv missing key_interfaces column")
        referenced_if_ids.update(re.findall(r"IF-MPG-[A-Z]+-\d{3}", row["key_interfaces"]))
    if not referenced_if_ids:
        raise ConfigError("hardware/mpg01/system-breakdown.csv references zero IF-MPG-* IDs")
    missing_if = referenced_if_ids - defined_if_ids
    if missing_if:
        raise ConfigError(f"hardware/mpg01/interface-control.md missing IF-MPG IDs: {', '.join(sorted(missing_if))}")

    def read_csv_rows(rel: str) -> list[dict[str, str]]:
        with (root / rel).open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, strict=True))
        if not rows:
            raise ConfigError(f"{rel} must contain at least one row")
        return rows

    hazard_rows = read_csv_rows("hardware/mpg01/safety/hazard-register.csv")
    safety_rows = read_csv_rows("hardware/mpg01/safety/safety-requirements.csv")
    lc_rows = read_csv_rows("hardware/mpg01/mechanical/load-case-register.csv")

    hazard_ids = {r["hazard_id"] for r in hazard_rows}
    safety_ids = {r["requirement_id"] for r in safety_rows}
    lc_ids = {r["load_case_id"] for r in lc_rows}

    for hrow in hazard_rows:
        for req_id in re.findall(r"SR-MPG-\d{3}", hrow.get("linked_requirements", "")):
            if req_id not in safety_ids:
                raise ConfigError(f"hazard-register.csv {hrow['hazard_id']} references unknown requirement: {req_id}")
    for srow in safety_rows:
        for hz_id in re.findall(r"HZ-MPG-\d{3}", srow.get("linked_hazards", "")):
            if hz_id not in hazard_ids:
                raise ConfigError(f"safety-requirements.csv {srow['requirement_id']} references unknown hazard: {hz_id}")

    available = design_ids | defined_if_ids | hazard_ids | safety_ids | lc_ids
    missing_traces = set(mpg_model.trace_ids) - available
    if missing_traces:
        raise ConfigError(f"AN-MPG-001A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_traces))}")
    return available


def _validate_ctl01_tbd_sizing_traces(root: Path, tbd_models: dict[str, Any]) -> None:
    """Source-only check: verify AN-BRK/STR/HYD2/THM-001A traces, Markdown docs, and LC TBD statuses."""
    available, load_cases = _available_hardware_trace_ids(root)
    for case_name, model in tbd_models.items():
        missing = set(model.trace_ids) - available
        if missing:
            raise ConfigError(f"{case_name} TBD sizing trace IDs missing from hardware/ctl01/ registers: {', '.join(sorted(missing))}")
        doc_path = resolve_confined_file(root, CTL01_TBD_CASE_SPECS[case_name]["doc_rel"], missing_ok=False)
        if doc_path is None or not doc_path.is_file():
            raise ConfigError(f"{case_name} analysis Markdown spec missing: {CTL01_TBD_CASE_SPECS[case_name]['doc_rel']}")
        for lc_id in model.trace_ids:
            if lc_id.startswith("LC-"):
                row = load_cases.get(lc_id)
                if row is None or row["status"] != "TBD":
                    raise ConfigError(f"{lc_id} overall status must remain TBD")


def _validate_acms_hardware_packages(
    root: Path,
    acms_models: dict[str, Any],
    equipment_catalog_db: dict[str, Any] | None,
) -> None:
    """Source-only check: verify all 5 hardware/acms-*/ packages, registers, BOM coverage, and AN-*-001A traces."""
    catalog_by_id = (
        {entry["equipment_id"]: entry for entry in equipment_catalog_db.get("equipment", ())}
        if equipment_catalog_db is not None
        else {}
    )
    for spec in ACMS_HARDWARE_PACKAGES:
        di_path = resolve_confined_file(root, spec.design_inputs_rel, missing_ok=False)
        assert di_path is not None
        di = load_json(di_path)
        _validate_design_inputs(di)
        if di.get("platform") != spec.equipment_id:
            raise ConfigError(f"{spec.design_inputs_rel} platform must be {spec.equipment_id}")
        if di.get("evidenceRecords") != []:
            raise ConfigError(f"{spec.design_inputs_rel} evidenceRecords must remain empty in Phase 0")
        design_ids = {item["id"] for item in di["parameters"]}

        icd_path = resolve_confined_file(root, spec.icd_rel, missing_ok=False)
        assert icd_path is not None
        ic_text = icd_path.read_text(encoding="utf-8")
        defined_if_ids = set(re.findall(rf"\|\s*(IF-{spec.code}-[A-Z]+-\d{{3}})\s*\|", ic_text))
        if len(defined_if_ids) < spec.min_interfaces:
            raise ConfigError(
                f"{spec.icd_rel} expected at least {spec.min_interfaces} IF-{spec.code}-* definitions, found {len(defined_if_ids)}"
            )

        sb_path = resolve_confined_file(root, spec.system_breakdown_rel, missing_ok=False)
        assert sb_path is not None
        with sb_path.open(newline="", encoding="utf-8") as handle:
            sb_rows = list(csv.DictReader(handle, strict=True))
        referenced_if_ids: set[str] = set()
        for row in sb_rows:
            if "key_interfaces" not in row:
                raise ConfigError(f"{spec.system_breakdown_rel} missing key_interfaces column")
            referenced_if_ids.update(re.findall(rf"IF-{spec.code}-[A-Z]+-\d{{3}}", row["key_interfaces"]))
        if not referenced_if_ids:
            raise ConfigError(f"{spec.system_breakdown_rel} references zero IF-{spec.code}-* IDs")
        missing_if = referenced_if_ids - defined_if_ids
        if missing_if:
            raise ConfigError(f"{spec.icd_rel} missing IF-{spec.code} IDs: {', '.join(sorted(missing_if))}")

        def _read_rows(rel: str) -> list[dict[str, str]]:
            confined = resolve_confined_file(root, rel, missing_ok=False)
            assert confined is not None
            with confined.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle, strict=True))
            if not rows:
                raise ConfigError(f"{rel} must contain at least one row")
            return rows

        hz_rows = _read_rows(spec.hazard_rel)
        sr_rows = _read_rows(spec.safety_rel)
        lc_rows = _read_rows(spec.load_case_rel)
        hz_ids = {r["hazard_id"] for r in hz_rows}
        sr_ids = {r["requirement_id"] for r in sr_rows}
        lc_ids = {r["load_case_id"] for r in lc_rows}
        for row in lc_rows:
            if row.get("status") != "TBD":
                raise ConfigError(f"{spec.load_case_rel} {row.get('load_case_id')} status must remain TBD")
        for hrow in hz_rows:
            for req_id in re.findall(rf"SR-{spec.code}-\d{{3}}", hrow.get("linked_requirements", "")):
                if req_id not in sr_ids:
                    raise ConfigError(f"{spec.hazard_rel} {hrow['hazard_id']} references unknown requirement: {req_id}")
        for srow in sr_rows:
            for hz_id in re.findall(rf"HZ-{spec.code}-\d{{3}}", srow.get("linked_hazards", "")):
                if hz_id not in hz_ids:
                    raise ConfigError(f"{spec.safety_rel} {srow['requirement_id']} references unknown hazard: {hz_id}")

        an_doc_path = resolve_confined_file(root, spec.analysis_doc_rel, missing_ok=False)
        if an_doc_path is None or not an_doc_path.is_file():
            raise ConfigError(f"missing ACMS hardware analysis spec: {spec.analysis_doc_rel}")
        model = acms_models.get(spec.machine_key)
        if model is None:
            raise ConfigError(f"missing loaded ACMS hardware analysis model for {spec.machine_key}")
        available = design_ids | defined_if_ids | hz_ids | sr_ids | lc_ids
        missing_traces = set(model.trace_ids) - available
        if missing_traces:
            raise ConfigError(
                f"{spec.analysis_id} traceIds missing from {spec.hardware_dir}/ registers: {', '.join(sorted(missing_traces))}"
            )

        bom_path = resolve_confined_file(root, spec.bom_rel, missing_ok=False)
        assert bom_path is not None
        bom_rows = read_bom(bom_path)
        if equipment_catalog_db is not None:
            cat_entry = catalog_by_id.get(spec.equipment_id)
            if cat_entry is None:
                raise ConfigError(f"equipment-database.json missing Tier A ACMS entry: {spec.equipment_id}")
            part_usages = cat_entry.get("part_usages", ())
            if len(bom_rows) < len(part_usages):
                raise ConfigError(
                    f"{spec.bom_rel} item count {len(bom_rows)} < catalog part_usages count {len(part_usages)}"
                )
            cat_subs = {p["subsystem"] for p in part_usages}
            bom_subs = {r["subsystem"] for r in bom_rows}
            if not cat_subs.issubset(bom_subs):
                raise ConfigError(
                    f"{spec.bom_rel} missing catalog subsystems: {', '.join(sorted(cat_subs - bom_subs))}"
                )


def _aabb_overlap_3d(a: tuple[float, float, float, float, float, float], b: tuple[float, float, float, float, float, float], eps: float = 1e-4) -> bool:
    return (
        min(a[1], b[1]) - max(a[0], b[0]) > eps
        and min(a[3], b[3]) - max(a[2], b[2]) > eps
        and min(a[5], b[5]) - max(a[4], b[4]) > eps
    )


def _aabb_gap_3d(a: tuple[float, float, float, float, float, float], b: tuple[float, float, float, float, float, float]) -> float:
    dx = max(0.0, a[0] - b[1], b[0] - a[1])
    dy = max(0.0, a[2] - b[3], b[2] - a[3])
    dz = max(0.0, a[4] - b[5], b[4] - a[5])
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _check_ground_rooted_bfs(
    prims: list[dict[str, Any]],
    aabbs: list[tuple[float, float, float, float, float, float]],
    *,
    tol_m: float,
    label: str,
) -> None:
    roots = [idx for idx, box in enumerate(aabbs) if box[4] <= tol_m]
    if not roots:
        raise ConfigError(f"showroom geometry {label} has no grounded root primitive within {tol_m:.3f} m")
    root_set = set(roots)
    unvisited = [idx for idx in range(len(prims)) if idx not in root_set]
    queue: deque[int] = deque(roots)
    tol_sq = tol_m * tol_m
    while queue and unvisited:
        ax0, ax1, ay0, ay1, az0, az1 = aabbs[queue.popleft()]
        still_unvisited: list[int] = []
        for nxt in unvisited:
            bx0, bx1, by0, by1, bz0, bz1 = aabbs[nxt]
            dx = ax0 - bx1 if ax0 > bx1 else (bx0 - ax1 if bx0 > ax1 else 0.0)
            if dx > tol_m:
                still_unvisited.append(nxt)
                continue
            dy = ay0 - by1 if ay0 > by1 else (by0 - ay1 if by0 > ay1 else 0.0)
            if dy > tol_m:
                still_unvisited.append(nxt)
                continue
            dz = az0 - bz1 if az0 > bz1 else (bz0 - az1 if bz0 > az1 else 0.0)
            if dz > tol_m or (dx * dx + dy * dy + dz * dz) > tol_sq:
                still_unvisited.append(nxt)
            else:
                queue.append(nxt)
        unvisited = still_unvisited
    if unvisited:
        disconnected = sorted(prims[idx]["id"] for idx in unvisited)
        raise ConfigError(
            f"disconnected 3D subassembly in {label} (tol={tol_m:.3f} m): {', '.join(disconnected)}"
        )


def _validate_showroom_in_memory(
    db: dict[str, Any], report: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], tuple[str, str]]:
    """Verify ground-rooted 3D connectivity, zero static/animated overlaps, 100% variant BOM coverage, and export syntax."""
    parts_by_id = {p["part_id"]: p for p in db["shared_parts"]}
    prim_parts_by_eq: dict[str, set[str]] = {}
    anim_samples = (0.0, 0.1, 0.225, 0.25, 0.4, 0.45, 0.5, 0.725, 0.75, 0.9, 1.0)
    for eq in db["equipment"]:
        eid = eq["equipment_id"]
        prim_parts_by_eq[eid] = {p["part_id"] for p in eq["showroom_primitives"] if p.get("part_id")}
        base_usages = {u["part_id"] for u in eq["part_usages"] if u["quantity"] > 0}
        missing_base = sorted(base_usages - prim_parts_by_eq[eid])
        if missing_base:
            raise ConfigError(f"{eid}/default 3D geometry missing BOM part_ids: {', '.join(missing_base)}")

        variants: list[tuple[str, list[dict[str, Any]]]] = [("default", eq["showroom_primitives"])]
        for vname, vprims in eq.get("variant_overrides", {}).items():
            variants.append((vname, vprims))
        for vname, prims in variants:
            aabbs = [_primitive_aabb(pr, 0.0) for pr in prims]
            min_z = min(b[4] for b in aabbs)
            if abs(min_z) > 1e-4:
                raise ConfigError(f"showroom geometry {eid}/{vname} not grounded (min_z={min_z:.4f})")
            for idx in range(len(prims)):
                for jdx in range(idx + 1, len(prims)):
                    if _aabb_overlap_3d(aabbs[idx], aabbs[jdx]):
                        raise ConfigError(
                            f"static 3D overlap in {eid}/{vname}: {prims[idx]['id']} vs {prims[jdx]['id']}"
                        )
            _check_ground_rooted_bfs(prims, aabbs, tol_m=0.003, label=f"{eid}/{vname} (static)")
            if vname == "default":
                dx = max(b[1] for b in aabbs) - min(b[0] for b in aabbs)
                dy = max(b[3] for b in aabbs) - min(b[2] for b in aabbs)
                dz = max(b[5] for b in aabbs)
                dims = eq["dimensions_m"]
                if (
                    abs(dx - dims["length_m"]) > 0.55
                    or abs(dy - dims["width_m"]) > 0.55
                    or abs(dz - dims["height_m"]) > 0.55
                ):
                    raise ConfigError(
                        f"3D envelope mismatch on {eid}: 3D=({dx:.2f},{dy:.2f},{dz:.2f}) "
                        f"vs declared=({dims['length_m']:.2f},{dims['width_m']:.2f},{dims['height_m']:.2f})"
                    )
            moving_indices = [idx for idx, pr in enumerate(prims) if pr["motion_role"] != "static"]
            if moving_indices:
                moving_set = set(moving_indices)
                for cyc in anim_samples:
                    if cyc == 0.0:
                        continue  # Identical to static cyc=0.0 check above (tol_m=0.003 <= 0.008)
                    anim_aabbs = list(aabbs)
                    for m_idx in moving_indices:
                        anim_aabbs[m_idx] = _primitive_aabb(prims[m_idx], cyc)
                    for m_idx in moving_indices:
                        mb = anim_aabbs[m_idx]
                        for other in range(len(prims)):
                            if other == m_idx or (other in moving_set and other < m_idx):
                                continue
                            if _aabb_overlap_3d(mb, anim_aabbs[other]):
                                a_idx, b_idx = (m_idx, other) if m_idx < other else (other, m_idx)
                                raise ConfigError(
                                    f"animated 3D overlap in {eid}/{vname} at cyc={cyc:.3f}: "
                                    f"{prims[a_idx]['id']} vs {prims[b_idx]['id']}"
                                )
                    _check_ground_rooted_bfs(
                        prims, anim_aabbs, tol_m=0.008, label=f"{eid}/{vname} (cyc={cyc:.3f})"
                    )

        for app in eq["applications"]:
            gv = app.get("geometry_variant_id")
            vprims = eq["variant_overrides"][gv] if (gv and gv != "default") else eq["showroom_primitives"]
            vpart_ids = {p["part_id"] for p in vprims if p.get("part_id")}
            resolved = resolve_application_part_usages(eq, app["application_id"], parts_by_id)
            req_pids = {u["part_id"] for u in resolved if u["quantity"] > 0}
            missing_var = sorted(req_pids - vpart_ids)
            if missing_var:
                raise ConfigError(
                    f"{eid}/{app['application_id']} ({gv or 'default'}) 3D geometry missing resolved BOM part_ids: "
                    f"{', '.join(missing_var)}"
                )
            vz_max = max(_primitive_aabb(p, 0.0)[5] for p in vprims)
            if abs(vz_max - app["height_m"]) > 0.35:
                raise ConfigError(
                    f"{eid}/{app['application_id']} height_m={app['height_m']:.2f} disagrees with 3D z_max={vz_max:.2f}"
                )

    for sp in report["interchangeability_matrix"]["shared_parts_index"]:
        pid = sp["part_id"]
        for user_eid in sp["used_by_equipment"]:
            if pid not in prim_parts_by_eq.get(user_eid, set()):
                raise ConfigError(
                    f"multi-equipment shared part {pid} missing 3D visual coverage on {user_eid}"
                )

    mode, instances, layout = _collect_showroom_instances(db)
    payloads = _build_all_showroom_payloads(instances, layout, mode, None, None)
    obj_text = payloads["showroom.obj"]
    stl_text = payloads["showroom.stl"]
    gltf_text = payloads["showroom.gltf"]
    kirimoto_text = payloads["kirimoto_cam_manifest.json"]
    scad_text = payloads["showroom.scad"]
    blender_text = payloads["showroom_blender.py"]
    freecad_text = payloads["showroom_freecad.py"]
    godot_tscn = payloads["showroom_godot.tscn"]
    mockup_stl = payloads["cam_scale_mockup_mm.stl"]
    uhmwpe_stl = payloads["cam_uhmwpe_guide_rail_mm.stl"]
    plates_svg = payloads["cam_plate_flat_patterns.svg"]
    plates_dxf = payloads["cam_plate_flat_patterns.dxf"]

    if "mtllib showroom.mtl\n" not in obj_text:
        raise ConfigError("showroom OBJ must reference showroom.mtl")
    if not (stl_text.startswith("solid OCE_3D_Showroom\n") and stl_text.rstrip().endswith("endsolid OCE_3D_Showroom")):
        raise ConfigError("showroom STL envelope markers missing")
    if not (mockup_stl.startswith("solid OCE_CAM_Scale_Mockup_mm\n") and mockup_stl.rstrip().endswith("endsolid OCE_CAM_Scale_Mockup_mm")):
        raise ConfigError("CAM scale mockup STL envelope markers missing")
    if not (uhmwpe_stl.startswith("solid OCE_CAM_UHMWPE_Guide_Rail_mm\n") and uhmwpe_stl.rstrip().endswith("endsolid OCE_CAM_UHMWPE_Guide_Rail_mm")):
        raise ConfigError("CAM UHMWPE guide rail STL envelope markers missing")
    ET.fromstring(plates_svg)
    if "http://" in plates_svg or "https://" in plates_svg:
        raise ConfigError("CAM plate flat patterns SVG must contain zero external URLs")
    if not (plates_dxf.startswith("999\n") and plates_dxf.rstrip().endswith("EOF") and "ENTITIES" in plates_dxf):
        raise ConfigError("CAM plate flat patterns DXF envelope markers missing")
    gltf_doc = parse_json_text(gltf_text, "showroom.gltf")
    if gltf_doc.get("asset", {}).get("version") != "2.0" or not gltf_doc.get("animations"):
        raise ConfigError("showroom glTF 2.0 asset version or animation missing")
    kirimoto_doc = parse_json_text(kirimoto_text, "kirimoto_cam_manifest.json")
    compile(blender_text, "showroom_blender.py", "exec")
    compile(freecad_text, "showroom_freecad.py", "exec")
    for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
        if scad_text.count(opening) != scad_text.count(closing):
            raise ConfigError("showroom OpenSCAD delimiters unbalanced")
    if "WorldEnvironment" not in godot_tscn or "ProceduralSkyMaterial" not in godot_tscn:
        raise ConfigError("showroom Godot 4 scene missing WorldEnvironment/ProceduralSkyMaterial")

    artifacts = [
        {
            "filename": fname,
            "media_type": mtype,
            "size_bytes": len(raw := payloads[fname].encode("ascii")),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        for fname, mtype in SHOWROOM_ARTIFACT_SPECS
    ]
    return (
        {
            "schema": "open-construction-equipment/showroom-export/1",
            "schema_version": "1.0.0",
            "status": "SIMULATED_UNREVIEWED",
            "mode": mode,
            "equipment_id": None,
            "application_id": None,
            "included_equipment_ids": [inst["equipment_id"] for inst in instances],
            "primitive_count": sum(len(inst["primitives"]) for inst in instances),
            "external_tool_execution_performed": False,
            "simulation_only": True,
            "physical_validation_performed": False,
            "fabrication_release": False,
            "artifacts": artifacts,
            "notice": "CONCEPT ONLY (SIMULATED_UNREVIEWED): In-memory validation envelope.",
        },
        kirimoto_doc,
        (obj_text, payloads["showroom.mtl"]),
    )


def _validate_acms_v2_hardware_packages(root: Path) -> None:
    """Source-only check: verify all 6 hardware/acms-v2-*/ packages, registers, BOMs, and analysis docs."""
    for spec in ACMS_V2_HARDWARE_PACKAGES:
        di_path = resolve_confined_file(root, spec.design_inputs_rel, missing_ok=False)
        assert di_path is not None
        di = load_json(di_path)
        _validate_design_inputs(di)
        if di.get("platform") != spec.equipment_id:
            raise ConfigError(f"{spec.design_inputs_rel} platform must be {spec.equipment_id}")
        if di.get("evidenceRecords") != []:
            raise ConfigError(f"{spec.design_inputs_rel} evidenceRecords must remain empty in Phase 0")

        icd_path = resolve_confined_file(root, spec.icd_rel, missing_ok=False)
        assert icd_path is not None
        ic_text = icd_path.read_text(encoding="utf-8")
        defined_if_ids = set(re.findall(rf"\|\s*(IF-{spec.code}-[A-Z]+-\d{{3}})\s*\|", ic_text))
        if len(defined_if_ids) < 9:
            raise ConfigError(
                f"{spec.icd_rel} expected at least 9 IF-{spec.code}-* definitions, found {len(defined_if_ids)}"
            )

        sb_path = resolve_confined_file(root, spec.system_breakdown_rel, missing_ok=False)
        assert sb_path is not None
        with sb_path.open(newline="", encoding="utf-8") as handle:
            sb_rows = list(csv.DictReader(handle, strict=True))
        referenced_if_ids: set[str] = set()
        for row in sb_rows:
            if "key_interfaces" not in row:
                raise ConfigError(f"{spec.system_breakdown_rel} missing key_interfaces column")
            referenced_if_ids.update(re.findall(rf"IF-{spec.code}-[A-Z]+-\d{{3}}", row["key_interfaces"]))
        if not referenced_if_ids or (referenced_if_ids - defined_if_ids):
            raise ConfigError(f"{spec.icd_rel} interface mismatch with {spec.system_breakdown_rel}")

        def _read_v2_rows(rel: str) -> list[dict[str, str]]:
            confined = resolve_confined_file(root, rel, missing_ok=False)
            assert confined is not None
            with confined.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle, strict=True))
            if not rows:
                raise ConfigError(f"{rel} must contain at least one row")
            return rows

        hz_rows = _read_v2_rows(spec.hazard_rel)
        sr_rows = _read_v2_rows(spec.safety_rel)
        lc_rows = _read_v2_rows(spec.load_case_rel)
        hz_ids = {r["hazard_id"] for r in hz_rows}
        sr_ids = {r["requirement_id"] for r in sr_rows}
        for row in lc_rows:
            if row.get("status") != "TBD":
                raise ConfigError(f"{spec.load_case_rel} {row.get('load_case_id')} status must remain TBD")
        for hrow in hz_rows:
            for req_id in re.findall(rf"SR-{spec.code}-\d{{3}}", hrow.get("linked_requirements", "")):
                if req_id not in sr_ids:
                    raise ConfigError(f"{spec.hazard_rel} {hrow['hazard_id']} references unknown requirement: {req_id}")
        for srow in sr_rows:
            for hz_id in re.findall(rf"HZ-{spec.code}-\d{{3}}", srow.get("linked_hazards", "")):
                if hz_id not in hz_ids:
                    raise ConfigError(f"{spec.safety_rel} {srow['requirement_id']} references unknown hazard: {hz_id}")

        an_doc_path = resolve_confined_file(root, spec.analysis_doc_rel, missing_ok=False)
        assert an_doc_path is not None
        if spec.analysis_id not in an_doc_path.read_text(encoding="utf-8"):
            raise ConfigError(f"{spec.analysis_doc_rel} missing analysis ID {spec.analysis_id}")
        bom_path = resolve_confined_file(root, spec.bom_rel, missing_ok=False)
        assert bom_path is not None
        if len(read_bom(bom_path)) < 11:
            raise ConfigError(f"{spec.bom_rel} must contain at least 11 items")


def _validate_acms_v2_rig_packages(root: Path) -> None:
    """Source-only check: verify Rig 1 & Rig 2B 12-file proof-bench packages, registers, BOMs, and analysis docs."""
    for spec in ACMS_V2_RIG_BENCH_PACKAGES:
        di_path = resolve_confined_file(root, spec.design_inputs_rel, missing_ok=False)
        assert di_path is not None
        di = load_json(di_path)
        _validate_design_inputs(di)
        if di.get("platform") != spec.equipment_id:
            raise ConfigError(f"{spec.design_inputs_rel} platform must be {spec.equipment_id}")
        if di.get("evidenceRecords") != []:
            raise ConfigError(f"{spec.design_inputs_rel} evidenceRecords must remain empty in Phase 0")

        icd_path = resolve_confined_file(root, spec.icd_rel, missing_ok=False)
        assert icd_path is not None
        ic_text = icd_path.read_text(encoding="utf-8")
        defined_if_ids = set(re.findall(rf"\|\s*(IF-{spec.code}-[A-Z]+-\d{{3}})\s*\|", ic_text))
        if len(defined_if_ids) < 7:
            raise ConfigError(
                f"{spec.icd_rel} expected at least 7 IF-{spec.code}-* definitions, found {len(defined_if_ids)}"
            )

        sb_path = resolve_confined_file(root, spec.system_breakdown_rel, missing_ok=False)
        assert sb_path is not None
        with sb_path.open(newline="", encoding="utf-8") as handle:
            sb_rows = list(csv.DictReader(handle, strict=True))
        referenced_if_ids: set[str] = set()
        for row in sb_rows:
            if "key_interfaces" not in row:
                raise ConfigError(f"{spec.system_breakdown_rel} missing key_interfaces column")
            referenced_if_ids.update(re.findall(rf"IF-{spec.code}-[A-Z]+-\d{{3}}", row["key_interfaces"]))
        if not referenced_if_ids or (referenced_if_ids - defined_if_ids):
            raise ConfigError(f"{spec.icd_rel} interface mismatch with {spec.system_breakdown_rel}")

        def _read_rig_rows(rel: str) -> list[dict[str, str]]:
            confined = resolve_confined_file(root, rel, missing_ok=False)
            assert confined is not None
            with confined.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle, strict=True))
            if not rows:
                raise ConfigError(f"{rel} must contain at least one row")
            return rows

        hz_rows = _read_rig_rows(spec.hazard_rel)
        sr_rows = _read_rig_rows(spec.safety_rel)
        lc_rows = _read_rig_rows(spec.load_case_rel)
        hz_ids = {r["hazard_id"] for r in hz_rows}
        sr_ids = {r["requirement_id"] for r in sr_rows}
        for row in lc_rows:
            if row.get("status") != "TBD":
                raise ConfigError(f"{spec.load_case_rel} {row.get('load_case_id')} status must remain TBD")
        for hrow in hz_rows:
            for req_id in re.findall(rf"SR-{spec.code}-\d{{3}}", hrow.get("linked_requirements", "")):
                if req_id not in sr_ids:
                    raise ConfigError(f"{spec.hazard_rel} {hrow['hazard_id']} references unknown requirement: {req_id}")
        for srow in sr_rows:
            for hz_id in re.findall(rf"HZ-{spec.code}-\d{{3}}", srow.get("linked_hazards", "")):
                if hz_id not in hz_ids:
                    raise ConfigError(f"{spec.safety_rel} {srow['requirement_id']} references unknown hazard: {hz_id}")

        an_doc_path = resolve_confined_file(root, spec.analysis_doc_rel, missing_ok=False)
        assert an_doc_path is not None
        if spec.analysis_id not in an_doc_path.read_text(encoding="utf-8"):
            raise ConfigError(f"{spec.analysis_doc_rel} missing analysis ID {spec.analysis_id}")
        bom_path = resolve_confined_file(root, spec.bom_rel, missing_ok=False)
        assert bom_path is not None
        if len(read_bom(bom_path)) < 11:
            raise ConfigError(f"{spec.bom_rel} must contain at least 11 items")


_TRACKED_OPENSCAD_DIRS = (
    "hardware/ctl01/cad",
    "hardware/mpg01/cad",
    *(f"{spec.hardware_dir}/cad" for spec in ACMS_HARDWARE_PACKAGES),
    *(f"{spec.hardware_dir}/cad" for spec in ACMS_V2_HARDWARE_PACKAGES),
    *(f"{spec.hardware_dir}/cad" for spec in ACMS_V2_RIG_BENCH_PACKAGES),
    "hardware/oce-exc-deep01/cad",
    "hardware/oce-quarry-plant01/cad",
    "hardware/oce-mine-underground01/cad",
    "hardware/bunker-multiscale/cad",
    "projects/bunker01/cad",
    "projects/acms01/cad",
)


def _validate_tracked_openscad(root: Path) -> None:
    sources = [
        path
        for folder in _TRACKED_OPENSCAD_DIRS
        for path in sorted((root / folder).glob("*.scad"))
    ]
    if len(sources) != 55:
        raise ConfigError(f"expected 55 tracked OpenSCAD sources, found {len(sources)}")
    for source in sources:
        rel_str = source.relative_to(root).as_posix()
        confined = resolve_confined_file(root, rel_str, missing_ok=False)
        assert confined is not None
        text = confined.read_text(encoding="utf-8")
        for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
            if text.count(opening) != text.count(closing):
                raise ConfigError(f"unbalanced OpenSCAD delimiters: {rel_str}")


def validate_repository(root: str | Path | None = None) -> dict[str, Any]:
    with confined_file_cache():
        return _validate_repository_impl(root)


def _validate_repository_impl(root: str | Path | None = None) -> dict[str, Any]:
    explicit_root = root is not None
    root = Path(root) if explicit_root else default_data_root()
    full_repository = explicit_root or is_source_repository(root)
    errors: list[str] = []
    json_files, csv_files, provenance_files = _scan_tree(root, include_provenance=full_repository)
    provenance_set = set(provenance_files) if full_repository else set()
    provenance_attribution: dict[Path, bool] = {}
    parsed_json: dict[Path, dict[str, Any]] = {}

    def cached_json(path: Path) -> dict[str, Any]:
        cached = parsed_json.get(path)
        return cached if cached is not None else load_json(path)

    for path in json_files:
        try:
            raw_text = path.read_text(encoding="utf-8")
            if path in provenance_set:
                provenance_attribution[path] = _false_owner_attribution(raw_text)
            value = parse_json_text(raw_text, path)
            parsed_json[path] = value
            design_input_paths = {
                root / "hardware/ctl01/design-inputs.json",
                root / "hardware/mpg01/design-inputs.json",
                *(root / spec.design_inputs_rel for spec in ACMS_HARDWARE_PACKAGES),
                *(root / spec.design_inputs_rel for spec in ACMS_V2_HARDWARE_PACKAGES),
                *(root / spec.design_inputs_rel for spec in ACMS_V2_RIG_BENCH_PACKAGES),
            }
            if path in design_input_paths:
                _validate_design_inputs(value)
        except (ConfigError, OSError, ValueError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")
    for path in csv_files:
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                raw_text = handle.read()
            if path in provenance_set:
                provenance_attribution[path] = _false_owner_attribution(raw_text)
            reader = csv.reader(io.StringIO(raw_text, newline=""), strict=True)
            header = next(reader)
            if not header or any(not name for name in header) or len(set(header)) != len(header):
                raise ValueError("empty or duplicate CSV headers")
            for line, row in enumerate(reader, 2):
                if len(row) != len(header):
                    raise ValueError(f"row {line} has {len(row)} columns, expected {len(header)}")
        except (OSError, csv.Error, StopIteration, ValueError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")
    try:
        service_ids = _service_ids(root)
        if len(service_ids) != 20:
            raise ValueError(f"expected 20 stable SVC IDs, found {len(service_ids)}")
        load_service_plan(root / "maintenance/ctl01/service-intervals.json", service_ids)
        load_service_history(root / "examples/maintenance/synthetic-service-history.json", service_ids)
        schedule_path = root / "maintenance/ctl01/service-schedule.csv"
        with schedule_path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, strict=True))
        # Filename identities are PR-001 through PR-008, independent of descriptions.
        available_procedures = {match.group(0) for path in (root / "maintenance/ctl01/procedures").glob("*.md")
                                if (match := re.match(r"PR-\d{3}", path.name))}
        for row in rows:
            for procedure in row["linked_procedure"].split(";"):
                if procedure not in available_procedures:
                    raise ValueError(f"{row['service_id']} references missing {procedure}")
    except (OSError, csv.Error, ConfigError, ValueError, KeyError) as exc:
        errors.append(f"maintenance cross-references: {exc}")
    mpg_maintenance_service_ids_checked = 0
    try:
        mpg_schedule_path = root / "maintenance/mpg01/service-schedule.csv"
        with mpg_schedule_path.open(newline="", encoding="utf-8") as handle:
            mpg_rows = list(csv.DictReader(handle, strict=True))
        mpg_service_ids = {row["service_id"] for row in mpg_rows}
        if len(mpg_rows) != 14 or len(mpg_service_ids) != 14 or mpg_service_ids != {f"SVC-MPG-{i:03d}" for i in range(1, 15)}:
            raise ValueError(f"expected 14 stable SVC-MPG-001..014 IDs, found {len(mpg_service_ids)}")
        mpg_plan = load_service_plan(root / "maintenance/mpg01/service-intervals.json", mpg_service_ids)
        mpg_hist = load_service_history(root / "examples/maintenance/synthetic-mpg01-service-history.json", mpg_service_ids)
        mpg_maint_report = evaluate_maintenance(mpg_plan, mpg_hist)
        if mpg_maint_report.get("platform") != "OCE-MPG-01" or mpg_maint_report["summary"]["total"] != 14:
            raise ValueError("OCE-MPG-01 maintenance evaluation summary mismatch")
        available_mpg_procs = {
            match.group(0)
            for path in (root / "maintenance/mpg01/procedures").glob("*.md")
            if (match := re.match(r"PR-MPG-\d{3}", path.name))
        }
        for row in mpg_rows:
            for procedure in row["linked_procedure"].split(";"):
                if procedure not in available_mpg_procs:
                    raise ValueError(f"{row['service_id']} references missing {procedure}")
        if full_repository:
            with (root / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
                mpg_bom_ids = {row["item_id"] for row in csv.DictReader(handle, strict=True)}
            with (root / "maintenance/mpg01/parts-register.csv").open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle, strict=True):
                    for bom_ref in row["linked_bom_item"].split(";"):
                        if bom_ref not in mpg_bom_ids:
                            raise ValueError(f"{row['part_id']} references unknown MPG-01 BOM item {bom_ref}")
            with (root / "maintenance/mpg01/torque-register.csv").open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle, strict=True):
                    if row["linked_bom"] not in mpg_bom_ids:
                        raise ValueError(f"{row['joint_id']} references unknown MPG-01 BOM item {row['linked_bom']}")
            tpl_doc = load_json(root / "maintenance/mpg01/service-record-template.json")
            if (
                tpl_doc.get("templateStatus") != "UNRELEASED_TEMPLATE_NOT_EVIDENCE"
                or tpl_doc.get("record", {}).get("returnToService", {}).get("allowed") is not False
            ):
                raise ValueError("maintenance/mpg01/service-record-template.json release boundary failed")
        mpg_maintenance_service_ids_checked = len(mpg_service_ids)
    except (OSError, csv.Error, ConfigError, ValueError, KeyError) as exc:
        errors.append(f"MPG-01 maintenance cross-references: {exc}")
    try:
        load_simulation_config(root / "configs/ctl01.simulation.json")
        load_mission_config(root / "examples/missions/synthetic-yard.json")
    except ConfigError as exc:
        errors.append(f"simulation inputs: {exc}")
    analysis_model = None
    analysis_lc001_result = None
    try:
        analysis_model = load_analysis_input(root / "examples/analysis/synthetic-lc001.json")
        if full_repository:
            analysis_lc001_result = calculate_static_longitudinal(analysis_model)
    except (ConfigError, OSError) as exc:
        errors.append(f"analysis input: {exc}")
    if full_repository and analysis_model is not None:
        try:
            validate_analysis_source_traces(root, analysis_model)
        except (ConfigError, OSError, csv.Error, KeyError) as exc:
            errors.append(f"analysis source traces: {exc}")
    extended_analysis_models: dict[str, Any] = {}
    extended_analysis_outputs: dict[str, dict[str, Any] | None] = {}
    extended_analysis_checked: dict[str, int] = {
        "lc002": 0,
        "lc003": 0,
        "hydraulic": 0,
        "electrical-thermal": 0,
    }
    extended_specs = (
        ("lc002", "examples/analysis/synthetic-lc002.json", load_lc002_input, calculate_forward_braking),
        ("lc003", "examples/analysis/synthetic-lc003.json", load_lc003_input, calculate_cross_slope_fault),
        ("hydraulic", "examples/analysis/synthetic-hyd001.json", load_hydraulic_input, calculate_hydraulic_screen),
        ("electrical-thermal", "examples/analysis/synthetic-elc001.json", load_electrical_thermal_input, calculate_electrical_thermal_screen),
    )
    for case_key, rel_path, loader, evaluator in extended_specs:
        try:
            ext_model = loader(root / rel_path)
            ext_result = evaluator(ext_model)
            ext_text = analysis_result_json(ext_result)
            if (ext_result["acceptanceStatus"] != "NOT_ASSESSED"
                    or ext_result["reviewStatus"] != "UNREVIEWED"
                    or ext_result["physicalValidationPerformed"] is not False
                    or not ext_text.isascii()):
                raise ConfigError(f"{case_key} unreviewed/ASCII invariant failed")
            extended_analysis_models[case_key] = ext_model
            if full_repository:
                extended_analysis_outputs[f"analysis-{case_key}"] = ext_result
            extended_analysis_checked[case_key] = 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"analysis {case_key} input/evaluator: {exc}")
    if full_repository and extended_analysis_models:
        try:
            validate_extended_analysis_source_traces(root, extended_analysis_models)
        except (ConfigError, OSError, csv.Error, KeyError) as exc:
            errors.append(f"extended analysis source traces: {exc}")
    ctl01_tbd_models: dict[str, Any] = {}
    ctl01_tbd_sizing_checked = 0
    for case_key, rel_path, loader, evaluator in (
        ("brk001", "examples/analysis/synthetic-brk001.json", load_brk001_input, calculate_brake_architecture_sizing),
        ("str001", "examples/analysis/synthetic-str001.json", load_str001_input, calculate_chassis_structure_weld_screen),
        ("hyd002", "examples/analysis/synthetic-hyd002.json", load_hyd002_input, calculate_hydraulic_relief_hose_sizing),
        ("thm001", "examples/analysis/synthetic-thm001.json", load_thm001_input, calculate_cooling_package_envelope),
    ):
        try:
            confined_tbd = resolve_confined_file(root, rel_path, missing_ok=False)
            assert confined_tbd is not None
            tbd_model = loader(confined_tbd)
            tbd_result = evaluator(tbd_model)
            tbd_text = analysis_result_json(tbd_result)
            if (
                tbd_result["acceptanceStatus"] != "NOT_ASSESSED"
                or tbd_result["reviewStatus"] != "UNREVIEWED"
                or tbd_result["physicalValidationPerformed"] is not False
                or not tbd_text.isascii()
            ):
                raise ConfigError(f"{case_key} unreviewed/ASCII invariant failed")
            ctl01_tbd_models[case_key] = tbd_model
            if full_repository:
                extended_analysis_outputs[f"analysis-{case_key}"] = tbd_result
            ctl01_tbd_sizing_checked += 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"CTL-01 TBD sizing {case_key}: {exc}")
    if full_repository and ctl01_tbd_models:
        try:
            _validate_ctl01_tbd_sizing_traces(root, ctl01_tbd_models)
        except (ConfigError, OSError, csv.Error, KeyError) as exc:
            errors.append(f"CTL-01 TBD sizing traces: {exc}")
    acms_hw_models: dict[str, Any] = {}
    acms_hw_results: dict[str, dict[str, Any]] = {}
    acms_hw_analyses_checked = 0
    for spec in ACMS_HARDWARE_PACKAGES:
        try:
            confined_hw = resolve_confined_file(root, spec.input_rel, missing_ok=False)
            assert confined_hw is not None
            hw_model = load_acms_hardware_input(confined_hw, expected_machine=spec.machine_key)
            hw_result = calculate_acms_hardware_analysis(hw_model)
            hw_text = acms_hardware_result_json(hw_result)
            if (
                hw_result["acceptanceStatus"] != "NOT_ASSESSED"
                or hw_result["reviewStatus"] != "UNREVIEWED"
                or hw_result["physicalValidationPerformed"] is not False
                or not hw_text.isascii()
            ):
                raise ConfigError(f"{spec.machine_key} unreviewed/ASCII invariant failed")
            acms_hw_models[spec.machine_key] = hw_model
            acms_hw_results[spec.machine_key] = hw_result
            if full_repository:
                extended_analysis_outputs[f"acms-hw-{spec.machine_key}"] = hw_result
            acms_hw_analyses_checked += 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"ACMS hardware analysis {spec.machine_key}: {exc}")
    if full_repository and len(acms_hw_results) == len(ACMS_HARDWARE_PACKAGES):
        extended_analysis_outputs["acms-hw-suite"] = build_acms_hardware_suite_envelope(acms_hw_results)
    bunker_model = None
    bunker_registers = None
    bunker_result = None
    bunker_manifest = None
    gate_evidence_ledger_checked = 0
    try:
        bunker_model = load_bunker_input(root / "examples/bunker/synthetic-bunker01.json")
        bunker_registers = load_bunker_registers(
            root / "projects/bunker01/construction/work-breakdown.csv",
            root / "projects/bunker01/construction/quality-gates.csv",
            root / "projects/bunker01/construction/fleet-register.csv",
        )
        bunker_site = load_bunker_site(root / "projects/bunker01/site-inputs.json")
        bunker_result = plan_bunker(bunker_model, bunker_registers, bunker_site)
        if (bunker_result["siteKnown"] or bunker_result["constructionAuthorized"]
                or bunker_result["physicalValidationPerformed"] or bunker_result["unresolvedGateIds"] != [
                    f"BG-{number:03d}" for number in range(1, 16)
                ]):
            raise ConfigError("BUNKER-01 unresolved-gate/no-authorization invariant failed")
        construction_energy_json(bunker_result["constructionEnergy"])
        construction_resources = construction_resource_export(bunker_model, bunker_registers)
        construction_resource_json(construction_resources)
        multilevel_input = load_multilevel_bunker_input(
            root / "examples/bunker/synthetic-bunker01-multilevel.json"
        )
        multilevel_export = multilevel_construction_resource_export(
            multilevel_input.base, multilevel_input.multilevel, bunker_registers,
        )
        multilevel_construction_resource_json(multilevel_export)
        if (multilevel_export["constructionAuthorized"]
                or multilevel_export["physicalValidationPerformed"]
                or multilevel_export["habitable"]
                or not multilevel_export["nonHabitable"]
                or not multilevel_export["constructionBlocked"]
                or multilevel_export["levelCount"] != 3
                or multilevel_export["unresolvedGateIds"] != [
                    f"BG-{number:03d}" for number in range(1, 16)
                ]):
            raise ConfigError("BUNKER-01 multilevel no-authorization invariant failed")
        bunker_manifest = component_manifest_export(bunker_model, bunker_registers)
        if full_repository:
            exports = {
                "bunker-construction-energy": bunker_result["constructionEnergy"],
                "bunker-component-manifest": bunker_manifest,
                "bunker-construction-resource": construction_resources,
            }
            resource_schema = None
            for name, export in exports.items():
                schema = cached_json(root / "schemas" / f"{name}.schema.json")
                if schema.get("additionalProperties") is not False:
                    raise ConfigError(f"{name} schema must reject additional properties")
                if name == "bunker-construction-resource":
                    resource_schema = schema
                    if (not set(schema.get("required", ())).issubset(export)
                            or not set(export).issubset(schema.get("properties", ()))):
                        raise ConfigError(f"{name} schema does not match the strict export envelope")
                elif (set(schema.get("required", ())) != set(export)
                      or set(schema.get("properties", ())) != set(export)):
                    raise ConfigError(f"{name} schema does not match the strict export envelope")
            assert resource_schema is not None
            if (resource_schema.get("additionalProperties") is not False
                    or not set(resource_schema.get("required", ())).issubset(multilevel_export)
                    or not set(multilevel_export).issubset(resource_schema.get("properties", ()))):
                raise ConfigError(
                    "bunker-construction-resource schema does not match the multilevel export envelope"
                )
        ledger_export = gate_evidence_ledger_export(
            bunker_registers, root / "projects/bunker01/construction/quality-gates.csv",
        )
        gate_evidence_ledger_json(ledger_export)
        if (ledger_export["construction_authorized"] or ledger_export["physical_validation_performed"]
                or ledger_export["acceptance_performed"] or ledger_export["human_gates_resolved"] != 0
                or not ledger_export["all_human_gates_unresolved"]
                or any(row["status"] != "UNRESOLVED" for row in ledger_export["gates"])):
            raise ConfigError("gate evidence ledger resolution/authorization invariant failed")
        if full_repository:
            ledger_schema = cached_json(root / "schemas/bunker-gate-evidence-ledger.schema.json")
            if (ledger_schema.get("additionalProperties") is not False
                    or set(ledger_schema.get("required", ())) != set(ledger_export)
                    or set(ledger_schema.get("properties", ())) != set(ledger_export)):
                raise ConfigError(
                    "bunker-gate-evidence-ledger schema does not match the strict export envelope"
                )
        gate_evidence_ledger_checked = 1
    except (ConfigError, OSError, ValueError, csv.Error, KeyError) as exc:
        errors.append(f"BUNKER-01 planning inputs/references: {exc}")
    if full_repository and bunker_model is not None:
        try:
            validate_bunker_cad_geometry(root, bunker_model)
        except (ConfigError, OSError, ValueError) as exc:
            errors.append(f"BUNKER-01 CAD geometry: {exc}")
    physics_inputs_checked = 0
    v050_outputs: dict[str, dict[str, Any] | None] = {}
    try:
        physics_result = evaluate_physics(load_physics_input(root / "examples/physics/synthetic-physics.json"))
        physics_text = physics_result_json(physics_result)
        if (physics_result.physical_validation_performed or physics_result.construction_authorized
                or physics_result.operational_release or not physics_result.unresolved_human_gate_ids):
            raise ConfigError("physics unresolved-gate/no-authorization invariant failed")
        if full_repository:
            v050_outputs["physics"] = parse_json_text(physics_text, "physics-result")
        physics_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"physics input/evaluator: {exc}")
    cad_scenes_checked = 0
    try:
        cad_scene = load_cad_scene(root / "examples/cad/synthetic-scene.json")
        generated = _validate_cad_scene_in_memory(cad_scene)
        if full_repository and generated != _validate_cad_scene_in_memory(cad_scene):
            raise ConfigError("in-memory CAD generation is not deterministic")
        cad_export_text = cad_export_result_json(_cad_export_result_in_memory(cad_scene, generated))
        if full_repository:
            v050_outputs["cad-export"] = parse_json_text(cad_export_text, "cad-export-result")
        cad_scenes_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError, SyntaxError) as exc:
        errors.append(f"CAD scene/generators: {exc}")
    powertrain_inputs_checked = 0
    try:
        powertrain_result = compare_powertrains(load_powertrain_input(root / "examples/powertrain/synthetic-microgrid.json"))
        powertrain_text = powertrain_result_json(powertrain_result)
        if (powertrain_result.physical_validation_performed or powertrain_result.operational_release
                or not powertrain_result.unresolved_human_gate_ids):
            raise ConfigError("powertrain unresolved-gate/no-authorization invariant failed")
        if full_repository:
            v050_outputs["powertrain"] = parse_json_text(powertrain_text, "powertrain-result")
        powertrain_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"powertrain input/evaluator: {exc}")
    geohazard_screen_inputs_checked = 0
    try:
        screen_document = load_geohazard_document(root / "examples/geohazard/synthetic-screen.json")
        screen_model = parse_geohazard_input(screen_document)
        screen_result = screen_candidate_parcels(screen_model)
        screen_json = geohazard_result_json(screen_result)
        if (screen_result.purchase_recommendation_made or screen_result.location_data_retained
                or screen_result.physical_validation_performed or "verticesLocal" in screen_json
                or any(gate.status != "UNRESOLVED" for gate in screen_result.human_gates)):
            raise ConfigError("geohazard screen privacy/unresolved-gate invariant failed")
        if full_repository:
            v050_outputs["geohazard-screen"] = parse_json_text(screen_json, "geohazard-screen-result")
        geohazard_screen_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"geohazard screen input/evaluator: {exc}")
    geohazard_adapt_inputs_checked = 0
    try:
        adapt_document = load_geohazard_document(root / "examples/geohazard/synthetic-adapt.json")
        adapt_model = parse_geohazard_input(adapt_document)
        adapt_result = adapt_to_existing_site(adapt_model)
        adapt_json = geohazard_result_json(adapt_result)
        if (adapt_result.construction_authorized or adapt_result.site_engineering_complete
                or adapt_result.location_data_retained or adapt_result.physical_validation_performed
                or "verticesLocal" in adapt_json or any(gate.status != "UNRESOLVED" for gate in adapt_result.human_gates)):
            raise ConfigError("geohazard adapt privacy/unresolved-gate invariant failed")
        if full_repository:
            v050_outputs["geohazard-adapt"] = parse_json_text(adapt_json, "geohazard-adapt-result")
        geohazard_adapt_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"geohazard adapt input/evaluator: {exc}")
    economics_inputs_checked = 0
    try:
        economics_result = compare_pathways(load_economics_input(root / "examples/economics/synthetic-pathways.json"))
        economics_text = economics_result_json(economics_result)
        if (economics_result.quotes_obtained or economics_result.procurement_authorized
                or economics_result.physical_validation_performed):
            raise ConfigError("economics quote/procurement/no-authorization invariant failed")
        if full_repository:
            v050_outputs["economics"] = parse_json_text(economics_text, "economics-result")
        economics_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"economics input/evaluator: {exc}")
    operating_handoff_checked = 0
    robot_interfaces_checked = 0
    oh_input = None
    manifest_sha: str | None = None
    try:
        oh_input = load_operating_handoff_input(root / "examples/operations/synthetic-operating-handoff.json")
        manifest_sha = (
            hashlib.sha256(component_manifest_json(bunker_manifest).encode("utf-8")).hexdigest()
            if bunker_manifest is not None
            else canonical_component_manifest_sha256(
                root / "examples/bunker/synthetic-bunker01.json",
                root / "projects/bunker01/construction/work-breakdown.csv",
                root / "projects/bunker01/construction/quality-gates.csv",
                root / "projects/bunker01/construction/fleet-register.csv",
            )
        )
        oh_export = build_operating_handoff(oh_input, component_manifest_sha256=manifest_sha)
        operating_handoff_json(oh_export)
        if (oh_export["construction_authorized"] or oh_export["physical_operation_authorized"]
                or oh_export["physical_validation_performed"]
                or oh_export["one_time_construction_energy_included"]
                or oh_export["privacy_boundary"]["site_identity_retained"]):
            raise ConfigError("operating handoff authorization/separation/privacy invariant failed")
        if full_repository:
            oh_schema = cached_json(root / "schemas/operating-handoff.schema.json")
            if (oh_schema.get("additionalProperties") is not False
                    or set(oh_schema.get("required", ())) != set(oh_export)
                    or set(oh_schema.get("properties", ())) != set(oh_export)):
                raise ConfigError("operating-handoff schema does not match the strict export envelope")
        operating_handoff_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"operating handoff input/evaluator: {exc}")
    try:
        ri_export = export_robot_interfaces(
            root / "projects/bunker01/construction/robot-interface-register.csv",
            root / "projects/bunker01/construction/work-breakdown.csv",
            root / "projects/bunker01/construction/quality-gates.csv",
        )
        robot_interfaces_json(ri_export)
        if (ri_export["manufacturing_release"] or ri_export["construction_authorized"]
                or ri_export["human_gates_resolved"] != 0
                or not ri_export["all_human_gates_unresolved"]
                or len(ri_export["humanoid_work_packages"]) != 3):
            raise ConfigError("robot interfaces gate/non-release/humanoid invariant failed")
        if full_repository:
            ri_schema = cached_json(root / "schemas/robot-interfaces.schema.json")
            if (ri_schema.get("additionalProperties") is not False
                    or set(ri_schema.get("required", ())) != set(ri_export)
                    or set(ri_schema.get("properties", ())) != set(ri_export)):
                raise ConfigError("robot-interfaces schema does not match the strict export envelope")
        robot_interfaces_checked = 1
    except (ConfigError, OSError, ValueError, csv.Error, KeyError) as exc:
        errors.append(f"robot interfaces export: {exc}")
    operating_cycles_checked = 0
    try:
        cycles_input = (
            oh_input
            if oh_input is not None
            else load_operating_handoff_input(root / "examples/operations/synthetic-operating-handoff.json")
        )
        cycles_manifest_sha = (
            manifest_sha
            if manifest_sha is not None
            else canonical_component_manifest_sha256(
                root / "examples/bunker/synthetic-bunker01.json",
                root / "projects/bunker01/construction/work-breakdown.csv",
                root / "projects/bunker01/construction/quality-gates.csv",
                root / "projects/bunker01/construction/fleet-register.csv",
            )
        )
        cycles_export = build_operating_cycles(
            cycles_input,
            days=DEFAULT_OPERATING_CYCLE_DAYS,
            component_manifest_sha256=cycles_manifest_sha,
            quality_gates=root / "projects/bunker01/construction/quality-gates.csv",
        )
        operating_cycles_json(cycles_export)
        if (cycles_export["construction_authorized"] or cycles_export["physical_operation_authorized"]
                or cycles_export["physical_validation_performed"]
                or cycles_export["one_time_construction_energy_included"]
                or cycles_export["privacy_boundary"]["site_identity_retained"]
                or cycles_export["days"] != DEFAULT_OPERATING_CYCLE_DAYS
                or len(cycles_export["daily_operating_ledger"]) != DEFAULT_OPERATING_CYCLE_DAYS
                or cycles_export["human_gate_rollup"]["human_gates_total"] != 15
                or cycles_export["human_gate_rollup"]["human_gates_resolved"] != 0
                or not cycles_export["human_gate_rollup"]["all_human_gates_unresolved"]):
            raise ConfigError("operating cycles authorization/separation/privacy/gate invariant failed")
        if full_repository:
            oc_schema = cached_json(root / "schemas/operating-cycles.schema.json")
            if (oc_schema.get("additionalProperties") is not False
                    or set(oc_schema.get("required", ())) != set(cycles_export)
                    or set(oc_schema.get("properties", ())) != set(cycles_export)):
                raise ConfigError("operating-cycles schema does not match the strict export envelope")
        operating_cycles_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"operating cycles input/evaluator: {exc}")
    agriculture_support_checked = 0
    try:
        agriculture_export = export_agriculture_support(
            root / "examples/operations/synthetic-agriculture-support-tasks.json",
            root / "projects/bunker01/construction/quality-gates.csv",
        )
        agriculture_support_json(agriculture_export)
        if (agriculture_export["simulation_only"] is not True
                or agriculture_export["physical_operation_authorized"]
                or agriculture_export["agronomic_claim_allowed"]
                or agriculture_export["construction_authorized"]
                or agriculture_export["one_time_construction_energy_included"]
                or agriculture_export["farm_energy_ledger"]["joined"]
                or agriculture_export["farm_energy_ledger"]["curtailed_solar_allocation_performed"]
                or agriculture_export["human_gate_rollup"]["human_gates_resolved"] != 0
                or not agriculture_export["human_gate_rollup"]["all_human_gates_unresolved"]):
            raise ConfigError("agriculture support simulation/gate/separation invariant failed")
        if full_repository:
            agriculture_schema = cached_json(root / "schemas/agriculture-support.schema.json")
            if (agriculture_schema.get("additionalProperties") is not False
                    or set(agriculture_schema.get("required", ())) != set(agriculture_export)
                    or set(agriculture_schema.get("properties", ())) != set(agriculture_export)):
                raise ConfigError("agriculture-support schema does not match the strict export envelope")
        agriculture_support_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"agriculture support export: {exc}")
    settlement_contribution_checked = 0
    try:
        scenario_path = root / "examples/settlement-001/scenario.json"
        contrib_path = root / "examples/settlement-001/contribution.json"
        _, scenario_sha = load_settlement_scenario(scenario_path)
        if scenario_sha != PINNED_SCENARIO_SHA256:
            raise ConfigError(
                f"vendored settlement-001 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_SHA256}, got {scenario_sha}"
            )
        settlement_rollup, settlement_contrib = build_settlement_contribution(root, scenario_path=scenario_path)
        if (settlement_rollup["simulation_only"] is not True
                or settlement_rollup["constructionAuthorized"]
                or not settlement_rollup["constructionBlocked"]
                or not settlement_rollup["nonHabitable"]
                or settlement_rollup["habitable"]
                or settlement_rollup["physical_operation_authorized"]
                or settlement_rollup["physicalValidationPerformed"]
                or settlement_rollup["fabricationRelease"]
                or settlement_rollup["sustainability"] != "not_assessed"
                or settlement_rollup["bunker_construction_gates"]["human_gates_total"] != 15
                or settlement_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
                or not settlement_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]):
            raise ConfigError("settlement rollup gate/non-authorization/sustainability invariant failed")
        if contrib_path.read_bytes() != canonical_json_bytes(settlement_contrib):
            raise ConfigError("examples/settlement-001/contribution.json does not match deterministic emitter bytes")
        settlement_contribution_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement contribution/rollup: {exc}")
    fab_schedule_checked = 0
    settlement_multisite_checked = 0
    try:
        scenario_v2_path = root / "examples/settlement-002/scenario.json"
        fab_sched_path = root / "examples/settlement-002/fab-schedule.json"
        contrib_v2_path = root / "examples/settlement-002/contribution.json"
        _, scenario_v2_sha = load_settlement_scenario_v2(scenario_v2_path)
        if scenario_v2_sha != PINNED_SCENARIO_V2_SHA256:
            raise ConfigError(
                f"vendored settlement-002 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V2_SHA256}, got {scenario_v2_sha}"
            )
        ms_rollup, ms_fab, ms_contrib = build_settlement_multisite(root, scenario_path=scenario_v2_path)
        if fab_sched_path.read_bytes() != canonical_json_bytes(ms_fab):
            raise ConfigError("examples/settlement-002/fab-schedule.json does not match deterministic scheduler bytes")
        fab_schedule_checked = 1
        if (ms_rollup["simulation_only"] is not True
                or ms_rollup["fabricationRelease"]
                or ms_rollup["constructionAuthorized"]
                or not ms_rollup["constructionBlocked"]
                or not ms_rollup["nonHabitable"]
                or ms_rollup["habitable"]
                or ms_rollup["physical_operation_authorized"]
                or ms_rollup["physicalValidationPerformed"]
                or ms_rollup["sustainability"] != "not_assessed"
                or ms_rollup["site_count"] != 7
                or ms_rollup["bunker_construction_gates"]["human_gates_total"] != 15
                or ms_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
                or not ms_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]):
            raise ConfigError("settlement-002 multisite rollup gate/non-authorization/sustainability invariant failed")
        if contrib_v2_path.read_bytes() != canonical_json_bytes(ms_contrib):
            raise ConfigError("examples/settlement-002/contribution.json does not match deterministic emitter bytes")
        settlement_multisite_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-002 multisite/fab-schedule: {exc}")
        if fab_schedule_checked == 0:
            try:
                scenario_v2_obj, scenario_v2_sha = load_settlement_scenario_v2(root / "examples/settlement-002/scenario.json")
                if scenario_v2_sha == PINNED_SCENARIO_V2_SHA256:
                    fab_sched = build_fabrication_bay_schedule(root, scenario_path=root / "examples/settlement-002/scenario.json")
                    if (not validate_fabrication_bay_schedule(fab_sched, scenario_v2_obj, scenario_v2_sha)
                            and (root / "examples/settlement-002/fab-schedule.json").read_bytes() == canonical_json_bytes(fab_sched)):
                        fab_schedule_checked = 1
            except (ConfigError, OSError, ValueError, OverflowError):
                pass
    implement_matrix_checked = 0
    settlement_operations_checked = 0
    try:
        scenario_v3_path = root / "examples/settlement-003/scenario.json"
        implement_matrix_path = root / "examples/settlement-003/implement-matrix.json"
        ops_contrib_path = root / "examples/settlement-003/operations-contribution.json"
        _, scenario_v3_sha = load_settlement_scenario_v3(scenario_v3_path)
        if scenario_v3_sha != PINNED_SCENARIO_V3_SHA256:
            raise ConfigError(
                f"vendored settlement-003 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V3_SHA256}, got {scenario_v3_sha}"
            )
        s3_matrix, s3_contrib = build_settlement_003_contribution(root, scenario_path=scenario_v3_path)
        if implement_matrix_path.read_bytes() != canonical_operations_bytes(s3_matrix):
            raise ConfigError("examples/settlement-003/implement-matrix.json does not match deterministic emitter bytes")
        implement_matrix_checked = 1
        if ops_contrib_path.read_bytes() != canonical_operations_bytes(s3_contrib):
            raise ConfigError("examples/settlement-003/operations-contribution.json does not match deterministic emitter bytes")
        settlement_operations_checked = 1
    except (ConfigError, OperationsError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-003 operations/implement-matrix: {exc}")
    cap_inc_fab_plan_checked = 0
    settlement_004_checked = 0
    try:
        scenario_v4_path = root / "examples/settlement-004/scenario.json"
        cap_inc_plan_path = root / "examples/settlement-004/cap-inc-fab-plan.json"
        ops_v4_contrib_path = root / "examples/settlement-004/operations-contribution.json"
        _, scenario_v4_sha = load_settlement_scenario_v4(scenario_v4_path)
        if scenario_v4_sha != PINNED_SCENARIO_V4_SHA256:
            raise ConfigError(
                f"vendored settlement-004 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V4_SHA256}, got {scenario_v4_sha}"
            )
        s4_plan, s4_contrib = build_settlement_004_contribution(root, scenario_path=scenario_v4_path)
        if cap_inc_plan_path.read_bytes() != canonical_settlement_004_bytes(s4_plan):
            raise ConfigError("examples/settlement-004/cap-inc-fab-plan.json does not match deterministic emitter bytes")
        cap_inc_fab_plan_checked = 1
        if ops_v4_contrib_path.read_bytes() != canonical_settlement_004_bytes(s4_contrib):
            raise ConfigError("examples/settlement-004/operations-contribution.json does not match deterministic emitter bytes")
        settlement_004_checked = 1
    except (ConfigError, OperationsV4Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-004 operations/cap-inc-fab-plan: {exc}")
    settlement_005_checked = 0
    scenario_v5_sha_verified = False
    try:
        scenario_v5_path = root / "examples/settlement-005/scenario.json"
        ops_v5_contrib_path = root / "examples/settlement-005/operations-contribution.json"
        _, scenario_v5_sha = load_settlement_scenario_v5(scenario_v5_path)
        if scenario_v5_sha != PINNED_SCENARIO_V5_SHA256:
            raise ConfigError(
                f"vendored settlement-005 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V5_SHA256}, got {scenario_v5_sha}"
            )
        scenario_v5_sha_verified = True
        s5_contrib = build_settlement_005_contribution(root, scenario_path=scenario_v5_path)
        if ops_v5_contrib_path.read_bytes() != canonical_settlement_005_bytes(s5_contrib):
            raise ConfigError("examples/settlement-005/operations-contribution.json does not match deterministic emitter bytes")
        settlement_005_checked = 1
    except (ConfigError, OperationsV5Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-005 operations contribution: {exc}")
    cap_inc_fab_plan_v2_checked = 0
    try:
        scenario_v5_path = root / "examples/settlement-005/scenario.json"
        task_assignments_v5_path = root / "examples/settlement-005/allocation/task-assignments.csv"
        cap_inc_v2_path = root / "examples/settlement-005/cap-inc-fab-plan-v2.json"
        if not scenario_v5_sha_verified:
            _, scenario_v5_sha = load_settlement_scenario_v5(scenario_v5_path)
            if scenario_v5_sha != PINNED_SCENARIO_V5_SHA256:
                raise ConfigError(
                    f"vendored settlement-005 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V5_SHA256}, got {scenario_v5_sha}"
                )
        csv_sha = sha256_settlement_005_bytes(task_assignments_v5_path.read_bytes())
        if csv_sha != PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256:
            raise ConfigError(
                f"vendored settlement-005 Phase-3 task-assignments.csv SHA-256 mismatch: "
                f"expected {PINNED_PHASE3_TASK_ASSIGNMENTS_SHA256}, got {csv_sha}"
            )
        cap_inc_v2_doc = build_cap_inc_fab_plan_v2(
            root,
            scenario_path=scenario_v5_path,
            task_assignments_path=task_assignments_v5_path,
        )
        if cap_inc_v2_path.read_bytes() != canonical_settlement_005_bytes(cap_inc_v2_doc):
            raise ConfigError(
                "examples/settlement-005/cap-inc-fab-plan-v2.json does not match deterministic emitter bytes"
            )
        cap_inc_fab_plan_v2_checked = 1
    except (ConfigError, OperationsV5Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-005 cap-inc-fab-plan-v2: {exc}")
    settlement_006_checked = 0
    scenario_v6_sha_verified = False
    try:
        scenario_v6_path = root / "examples/settlement-006/scenario.json"
        ops_v6_contrib_path = root / "examples/settlement-006/operations-contribution.json"
        _, scenario_v6_sha = load_settlement_scenario_v6(scenario_v6_path)
        if scenario_v6_sha != PINNED_SCENARIO_V6_SHA256:
            raise ConfigError(
                f"vendored settlement-006 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V6_SHA256}, got {scenario_v6_sha}"
            )
        scenario_v6_sha_verified = True
        s6_contrib = build_settlement_006_contribution(root, scenario_path=scenario_v6_path)
        if ops_v6_contrib_path.read_bytes() != canonical_settlement_006_bytes(s6_contrib):
            raise ConfigError("examples/settlement-006/operations-contribution.json does not match deterministic emitter bytes")
        settlement_006_checked = 1
    except (ConfigError, OperationsV6Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-006 operations contribution: {exc}")
    workshop_gantt_v1_checked = 0
    try:
        scenario_v6_path = root / "examples/settlement-006/scenario.json"
        ta_v6_path = root / "examples/settlement-006/hub/task-assignments.csv"
        ss_v6_path = root / "examples/settlement-006/hub/site-summary.csv"
        cf_v6_path = root / "examples/settlement-006/hub/counterfactual-cap-inc.csv"
        gantt_v1_path = root / "examples/settlement-006/workshop-gantt-and-power-profile.json"
        if not scenario_v6_sha_verified:
            _, scenario_v6_sha = load_settlement_scenario_v6(scenario_v6_path)
            if scenario_v6_sha != PINNED_SCENARIO_V6_SHA256:
                raise ConfigError(
                    f"vendored settlement-006 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V6_SHA256}, got {scenario_v6_sha}"
                )
        for label, csv_path, expected_sha in (
            ("hub/task-assignments.csv", ta_v6_path, PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256),
            ("hub/site-summary.csv", ss_v6_path, PINNED_PHASE3_S6_SITE_SUMMARY_SHA256),
            ("hub/counterfactual-cap-inc.csv", cf_v6_path, PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256),
        ):
            actual_sha = sha256_settlement_006_bytes(csv_path.read_bytes())
            if actual_sha != expected_sha:
                raise ConfigError(
                    f"vendored settlement-006 {label} SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
                )
        gantt_v1_doc = build_workshop_gantt_v1(
            root,
            scenario_path=scenario_v6_path,
            task_assignments_path=ta_v6_path,
            site_summary_path=ss_v6_path,
            counterfactual_path=cf_v6_path,
        )
        if gantt_v1_path.read_bytes() != canonical_settlement_006_bytes(gantt_v1_doc):
            raise ConfigError(
                "examples/settlement-006/workshop-gantt-and-power-profile.json does not match deterministic emitter bytes"
            )
        workshop_gantt_v1_checked = 1
    except (ConfigError, OperationsV6Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-006 workshop-gantt-v1: {exc}")
    settlement_007_checked = 0
    scenario_v7_sha_verified = False
    try:
        scenario_v7_path = root / "examples/settlement-007/scenario.json"
        ops_v7_contrib_path = root / "examples/settlement-007/operations-contribution.json"
        _, scenario_v7_sha = load_settlement_scenario_v7(scenario_v7_path)
        if scenario_v7_sha != PINNED_SCENARIO_V7_SHA256:
            raise ConfigError(
                f"vendored settlement-007 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V7_SHA256}, got {scenario_v7_sha}"
            )
        scenario_v7_sha_verified = True
        s7_contrib = build_settlement_007_contribution(root, scenario_path=scenario_v7_path)
        if ops_v7_contrib_path.read_bytes() != canonical_settlement_007_bytes(s7_contrib):
            raise ConfigError("examples/settlement-007/operations-contribution.json does not match deterministic emitter bytes")
        settlement_007_checked = 1
    except (ConfigError, OperationsV7Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-007 operations contribution: {exc}")
    workshop_campaign_bom_v1_checked = 0
    wcb_v1_doc = None
    try:
        scenario_v7_path = root / "examples/settlement-007/scenario.json"
        ta_v7_path = root / "examples/settlement-007/hub/task-assignments.csv"
        ss_v7_path = root / "examples/settlement-007/hub/site-summary.csv"
        cf_v7_path = root / "examples/settlement-007/hub/counterfactual-cap-inc.csv"
        ov_v7_path = root / "examples/settlement-007/hub/energy-thermal-overlay.csv"
        wcb_v1_path = root / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"
        if not scenario_v7_sha_verified:
            _, scenario_v7_sha = load_settlement_scenario_v7(scenario_v7_path)
            if scenario_v7_sha != PINNED_SCENARIO_V7_SHA256:
                raise ConfigError(
                    f"vendored settlement-007 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V7_SHA256}, got {scenario_v7_sha}"
                )
        for label, csv_path, expected_sha in (
            ("hub/task-assignments.csv", ta_v7_path, PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256),
            ("hub/site-summary.csv", ss_v7_path, PINNED_PHASE3_S7_SITE_SUMMARY_SHA256),
            ("hub/counterfactual-cap-inc.csv", cf_v7_path, PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256),
            ("hub/energy-thermal-overlay.csv", ov_v7_path, PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256),
        ):
            actual_sha = sha256_settlement_007_bytes(csv_path.read_bytes())
            if actual_sha != expected_sha:
                raise ConfigError(
                    f"vendored settlement-007 {label} SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
                )
        wcb_v1_doc = build_workshop_campaign_bom_v1(
            root,
            scenario_path=scenario_v7_path,
            task_assignments_path=ta_v7_path,
            site_summary_path=ss_v7_path,
            counterfactual_path=cf_v7_path,
            energy_thermal_overlay_path=ov_v7_path,
        )
        if wcb_v1_path.read_bytes() != canonical_settlement_007_bytes(wcb_v1_doc):
            raise ConfigError(
                "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json does not match deterministic emitter bytes"
            )
        workshop_campaign_bom_v1_checked = 1
    except (ConfigError, OperationsV7Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-007 workshop-campaign-bom-v1: {exc}")
    equipment_catalog_checked = 0
    equipment_catalog_db = None
    equipment_catalog_report = None
    precomputed_showroom_obj: tuple[str, str] | None = None
    try:
        equipment_catalog_db = load_equipment_database(root / CATALOG_DATABASE_REL)
        equipment_catalog_report = build_equipment_catalog_report(equipment_catalog_db)
        cat_text = catalog_report_json(equipment_catalog_report)
        if full_repository and cat_text != catalog_report_json(build_equipment_catalog_report(equipment_catalog_db)):
            raise ConfigError("equipment catalog report generation is not deterministic")
        if full_repository:
            for eq in equipment_catalog_db["equipment"]:
                for ref in eq["source_refs"]:
                    if not (root / ref).is_file():
                        raise ConfigError(f"equipment catalog {eq['equipment_id']} references missing file: {ref}")
            v050_outputs["equipment-catalog"] = parse_json_text(cat_text, "equipment-catalog-report")
            kit_report = dict(equipment_catalog_report)
            kit_report["kit_consolidation_plan"] = plan_equipment_kit(
                equipment_catalog_db,
                [parse_kit_spec("OCE-MPG-01:APP-MPG-COMPACT-2L3B"), parse_kit_spec("OCE-CTL-01")],
            )
            v050_outputs["equipment-catalog-kit"] = parse_json_text(
                catalog_report_json(kit_report), "equipment-catalog-kit-report"
            )
            sr_envelope, km_manifest, precomputed_showroom_obj = _validate_showroom_in_memory(
                equipment_catalog_db, equipment_catalog_report
            )
            v050_outputs["showroom-export"] = sr_envelope
            v050_outputs["kirimoto-cam-manifest"] = km_manifest
        equipment_catalog_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"equipment catalog: {exc}")
    mpg_mechanics_checked = 0
    mpg_mechanics_result = None
    mpg01_register_ids: set[str] | None = None
    try:
        mpg_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_mechanics_result = calculate_mpg_mechanics(mpg_model)
        mpg_text = mpg_mechanics_result_json(mpg_mechanics_result)
        if full_repository and mpg_text != mpg_mechanics_result_json(calculate_mpg_mechanics(mpg_model)):
            raise ConfigError("AN-MPG-001A calculation is not deterministic")
        if full_repository:
            mpg01_register_ids = _validate_mpg01_registers(root, mpg_model)
            v050_outputs["mpg-mechanics"] = parse_json_text(mpg_text, "mpg-mechanics-result")
        mpg_mechanics_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"MPG-01 mechanics analysis: {exc}")
    mpg_sim_checked = 0
    mpg_sim_runs: dict[str, tuple[Any, dict[str, Any]]] = {}
    for sim_key, bundle_key, sim_rel in (
        ("mpg-sim-dining-rush", "dining-rush", MPG_SIM_DINING_RUSH_REL),
        ("mpg-sim-tower-4l2b", "tower-4l2b", MPG_SIM_TOWER_4L2B_REL),
    ):
        try:
            sim_model = load_mpg_sim_input(root / sim_rel)
            sim_res = run_mpg_simulation(sim_model)
            mpg_sim_runs[bundle_key] = (sim_model, sim_res)
            sim_text = mpg_sim_result_json(sim_res)
            sim_svg = mpg_sim_svg(sim_res)
            sim_xml = generate_mpg_mujoco_xml(sim_model)
            if (
                sim_res["status"] != "SIMULATED_UNREVIEWED"
                or sim_res["acceptanceStatus"] != "NOT_ASSESSED"
                or sim_res["reviewStatus"] != "UNREVIEWED"
                or sim_res["physicalValidationPerformed"] is not False
                or sim_res["fabricationRelease"] is not False
                or sim_res["commercialDistributionInScope"] is not False
                or sim_res["safetyInterlockSummary"]["mutualExclusionViolations"] != 0
                or sim_res["safetyInterlockSummary"]["doubleOccupancyViolations"] != 0
                or sim_res["powerAndThermal"]["reservoirThermalBalance"]["energyBalanceClosureError_J"] >= 1e-6
                or not (sim_text.isascii() and sim_svg.isascii() and sim_xml.isascii())
            ):
                raise ConfigError(f"{sim_key} epistemic, interlock, thermal closure, or ASCII invariant failed")
            ET.fromstring(sim_svg)
            ET.fromstring(sim_xml)
            if full_repository:
                if sim_text != mpg_sim_result_json(run_mpg_simulation(sim_model)):
                    raise ConfigError(f"{sim_key} simulation is not deterministic")
                if mpg01_register_ids is not None:
                    missing_sim = set(sim_model.trace_ids) - mpg01_register_ids
                    if missing_sim:
                        raise ConfigError(
                            f"{sim_key} traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_sim))}"
                        )
                v050_outputs[sim_key] = parse_json_text(sim_text, f"{sim_key}-result")
            mpg_sim_checked += 1
        except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
            errors.append(f"MPG-01 simulation ({sim_key}): {exc}")
    mpg_detail_checked = 0
    mpg_detail_result = None
    try:
        detail_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_detail_result = calculate_mpg_detail(detail_model)
        detail_text = mpg_detail_result_json(mpg_detail_result)
        detail_drawings = render_mpg_drawings(mpg_detail_result, standalone=True)
        if (
            mpg_detail_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_detail_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_detail_result["reviewStatus"] != "UNREVIEWED"
            or mpg_detail_result["physicalValidationPerformed"] is not False
            or mpg_detail_result["fabricationRelease"] is not False
            or mpg_detail_result["commercialDistributionInScope"] is not False
            or not mpg_detail_result["dropLatchDetail"]["springLocksBeforeGravityDrop"]
            or not detail_text.isascii()
            or tuple(detail_drawings) != MPG_DRAWING_FILES
        ):
            raise ConfigError("AN-MPG-003A epistemic, pawl-timing, drawing-set, or ASCII invariant failed")
        for dwg_name, dwg_svg in detail_drawings.items():
            if not dwg_svg.isascii():
                raise ConfigError(f"{dwg_name} must remain pure ASCII")
            ET.fromstring(dwg_svg)
        if full_repository:
            if detail_text != mpg_detail_result_json(calculate_mpg_detail(detail_model)):
                raise ConfigError("AN-MPG-003A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_det = set(mpg_detail_result["traceIds"]) - mpg01_register_ids
                for frow in mpg_detail_result["componentFmea"]:
                    for fkey in ("linkedHazards", "linkedRequirements", "linkedInterfaces"):
                        missing_det |= set(frow[fkey]) - mpg01_register_ids
                if missing_det:
                    raise ConfigError(
                        f"AN-MPG-003A traces/FMEA missing from hardware/mpg01/ registers: {', '.join(sorted(missing_det))}"
                    )
            v050_outputs["mpg-detail"] = parse_json_text(detail_text, "mpg-detail-result")
        mpg_detail_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 detail/FMEA/drawings (AN-MPG-003A): {exc}")
    mpg_bench_checked = 0
    mpg_bench_result = None
    try:
        bench_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        bench_records = load_mpg_bench_records(root / MPG_BENCH_RECORDS_REL)
        mpg_bench_result = calculate_mpg_bench(bench_model, bench_records)
        bench_text = mpg_bench_result_json(mpg_bench_result)
        bench_svg = render_mpg_bench_drawing(mpg_bench_result, standalone=True)
        if (
            mpg_bench_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_bench_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_bench_result["reviewStatus"] != "UNREVIEWED"
            or mpg_bench_result["physicalValidationPerformed"] is not False
            or mpg_bench_result["fabricationRelease"] is not False
            or mpg_bench_result["commercialDistributionInScope"] is not False
            or mpg_bench_result["recordAnalysis"]["dataProvenance"] != MPG_BENCH_SYNTHETIC_PROVENANCE
            or not mpg_bench_result["recordAnalysis"]["allRequiredMatrixRunsPresent"]
            or not mpg_bench_result["recordAnalysis"]["allGatesPass"]
            or mpg_bench_result["drawingFiles"] != [MPG_BENCH_DRAWING_FILE]
            or not bench_text.isascii()
            or not bench_svg.isascii()
        ):
            raise ConfigError("AN-MPG-004A epistemic, gate, drawing, or ASCII invariant failed")
        ET.fromstring(bench_svg)
        if full_repository:
            if bench_text != mpg_bench_result_json(calculate_mpg_bench(bench_model, bench_records)):
                raise ConfigError("AN-MPG-004A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_bench = set(mpg_bench_result["traceIds"]) - mpg01_register_ids
                if missing_bench:
                    raise ConfigError(
                        f"AN-MPG-004A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_bench))}"
                    )
            v050_outputs["mpg-bench"] = parse_json_text(bench_text, "mpg-bench-result")
        mpg_bench_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 chain fatigue & proof bench (AN-MPG-004A): {exc}")
    mpg_electrical_checked = 0
    mpg_electrical_result = None
    try:
        elec_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        elec_input = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_electrical_result = calculate_mpg_electrical(elec_mech_model, elec_input)
        elec_text = mpg_electrical_result_json(mpg_electrical_result)
        elec_svg = render_mpg_electrical_drawing(mpg_electrical_result, standalone=True)
        if (
            mpg_electrical_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_electrical_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_electrical_result["reviewStatus"] != "UNREVIEWED"
            or mpg_electrical_result["physicalValidationPerformed"] is not False
            or mpg_electrical_result["fabricationRelease"] is not False
            or mpg_electrical_result["commercialDistributionInScope"] is not False
            or mpg_electrical_result["protectionSettingsStatus"] != "TBD"
            or not mpg_electrical_result["lightCurtainAndEnvelopeSafety"]["meetsSetbackScreen"]
            or not mpg_electrical_result["vfdBrakingAndHardStop"]["hardStopMeetsMinShearScreen"]
            or mpg_electrical_result["sensorValidityMatrix"]["bomSensorTotalCount"] != 24
            or mpg_electrical_result["drawingFiles"] != [MPG_ELECTRICAL_DRAWING_FILE]
            or not elec_text.isascii()
            or not elec_svg.isascii()
        ):
            raise ConfigError("AN-MPG-005A epistemic, setback, hard-stop, sensor-count, drawing, or ASCII invariant failed")
        ET.fromstring(elec_svg)
        if full_repository:
            if elec_text != mpg_electrical_result_json(calculate_mpg_electrical(elec_mech_model, elec_input)):
                raise ConfigError("AN-MPG-005A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_elec = set(mpg_electrical_result["traceIds"]) - mpg01_register_ids
                for sgrp in mpg_electrical_result["sensorValidityMatrix"]["groups"]:
                    missing_elec |= set(sgrp["linkedRequirements"]) - mpg01_register_ids
                    missing_elec |= set(sgrp["linkedInterfaces"]) - mpg01_register_ids
                if missing_elec:
                    raise ConfigError(
                        f"AN-MPG-005A traces missing from hardware/mpg01/ registers: {', '.join(sorted(missing_elec))}"
                    )
            with (root / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
                mpg_bom_qty = {r["item_id"]: int(r["quantity"]) for r in csv.DictReader(handle, strict=True)}
            if mpg_bom_qty.get("BOM-MPG-SEN-001") != mpg_electrical_result["sensorValidityMatrix"]["bomSensorTotalCount"]:
                raise ConfigError("AN-MPG-005A sensor count disagrees with hardware/mpg01/bom/mpg01-bom.csv BOM-MPG-SEN-001")
            v050_outputs["mpg-electrical"] = parse_json_text(elec_text, "mpg-electrical-result")
        mpg_electrical_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError, csv.Error) as exc:
        errors.append(f"MPG-01 electrical, VFD & safety chain (AN-MPG-005A): {exc}")
    mpg_frame_checked = 0
    mpg_frame_result = None
    try:
        frame_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        frame_dining_model = (
            mpg_sim_runs["dining-rush"][0]
            if "dining-rush" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_DINING_RUSH_REL)
        )
        frame_tower_model = (
            mpg_sim_runs["tower-4l2b"][0]
            if "tower-4l2b" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_TOWER_4L2B_REL)
        )
        mpg_frame_result = calculate_mpg_frame(frame_mech_model, frame_dining_model, frame_tower_model)
        frame_text = mpg_frame_result_json(mpg_frame_result)
        frame_svg = render_mpg_frame_drawing(mpg_frame_result, standalone=True)
        pf_cases = mpg_frame_result["portalFrameCases"]
        dr_sc = mpg_frame_result["degradedSingleBayRecovery"]["scenarios"]
        if (
            mpg_frame_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_frame_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_frame_result["reviewStatus"] != "UNREVIEWED"
            or mpg_frame_result["physicalValidationPerformed"] is not False
            or mpg_frame_result["fabricationRelease"] is not False
            or mpg_frame_result["commercialDistributionInScope"] is not False
            or mpg_frame_result["structuralDesignStatus"] != "TBD"
            or not mpg_frame_result["portalFrameSummary"]["allEquilibriumResidualsVerified"]
            or mpg_frame_result["portalFrameSummary"]["maxEquilibriumResidualAcrossCases_N"] >= 1e-7
            or pf_cases["twoLevelBraced"]["maxLateralDrift_mm"] >= pf_cases["twoLevelUnbracedSway"]["maxLateralDrift_mm"]
            or pf_cases["fourLevelTowerBraced"]["maxLateralDrift_mm"] >= pf_cases["fourLevelTowerUnbracedSway"]["maxLateralDrift_mm"]
            or not dr_sc["diningRush2L3B"]["allRecoverySequencesSafetyVerified"]
            or not dr_sc["tower4L2B"]["allRecoverySequencesSafetyVerified"]
            or mpg_frame_result["drawingFiles"] != [MPG_FRAME_DRAWING_FILE]
            or not frame_text.isascii()
            or not frame_svg.isascii()
        ):
            raise ConfigError("AN-MPG-006A epistemic, equilibrium, drift, recovery, drawing, or ASCII invariant failed")
        ET.fromstring(frame_svg)
        if full_repository:
            if frame_text != mpg_frame_result_json(
                calculate_mpg_frame(frame_mech_model, frame_dining_model, frame_tower_model)
            ):
                raise ConfigError("AN-MPG-006A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_frame = set(mpg_frame_result["traceIds"]) - mpg01_register_ids
                if missing_frame:
                    raise ConfigError(
                        f"AN-MPG-006A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_frame))}"
                    )
            v050_outputs["mpg-frame"] = parse_json_text(frame_text, "mpg-frame-result")
        mpg_frame_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 portal frame & degraded recovery (AN-MPG-006A): {exc}")
    mpg_lift_sync_checked = 0
    mpg_lift_sync_result: dict[str, Any] | None = None
    try:
        ls_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_lift_sync_result = calculate_mpg_lift_sync(ls_mech_model)
        ls_text = mpg_lift_sync_result_json(mpg_lift_sync_result)
        ls_svg = render_mpg_lift_sync_drawing(mpg_lift_sync_result, standalone=True)
        pg_sum = mpg_lift_sync_result["palletGrillageScreen"]["summary"]
        pg_xchk = mpg_lift_sync_result["palletGrillageScreen"]["anMpg001aSymmetricCrossCheck"]
        ls_bind = mpg_lift_sync_result["dualCylinderSyncAndBinding"]["guideShoeBindingScreen"]
        ls_hb = mpg_lift_sync_result["dualCylinderSyncAndBinding"]["hoseBurstTransientScreen"]
        wc_sum = mpg_lift_sync_result["wheelChockRetentionScreen"]["summary"]
        if (
            mpg_lift_sync_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_lift_sync_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_lift_sync_result["reviewStatus"] != "UNREVIEWED"
            or mpg_lift_sync_result["physicalValidationPerformed"] is not False
            or mpg_lift_sync_result["fabricationRelease"] is not False
            or mpg_lift_sync_result["commercialDistributionInScope"] is not False
            or mpg_lift_sync_result["hydraulicSyncDesignStatus"] != "TBD"
            or mpg_lift_sync_result["palletStructuralStatus"] != "TBD"
            or not pg_xchk["exactAnalyticalAgreement"]
            or not pg_sum["allEquilibriumResidualsVerified"]
            or pg_sum["maxForceEquilibriumResidual_N"] >= 1e-7
            or not pg_sum["anyCaseExceedsScalar115"]
            or not ls_bind["recommendedHeightNonLockingUnderSeizedRoller"]
            or not ls_bind["short300mmCarriageSeizedRollerSelfLocks"]
            or not ls_hb["maintainsPositivePawlEngagement"]
            or not wc_sum["lowProfile50mmFailsSuvRunawayCrash"]
            or not wc_sum["cadMatched90mmRetainsAllTiresUnderCrash"]
            or mpg_lift_sync_result["drawingFiles"] != [MPG_LIFT_SYNC_DRAWING_FILE]
            or not ls_text.isascii()
            or not ls_svg.isascii()
        ):
            raise ConfigError("AN-MPG-007A epistemic, grillage, binding, hose-burst, wheel-chock, drawing, or ASCII invariant failed")
        ET.fromstring(ls_svg)
        if full_repository:
            if ls_text != mpg_lift_sync_result_json(calculate_mpg_lift_sync(ls_mech_model)):
                raise ConfigError("AN-MPG-007A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_ls = set(mpg_lift_sync_result["traceIds"]) - mpg01_register_ids
                if missing_ls:
                    raise ConfigError(
                        f"AN-MPG-007A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_ls))}"
                    )
            v050_outputs["mpg-lift-sync"] = parse_json_text(ls_text, "mpg-lift-sync-result")
        mpg_lift_sync_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 lift sync, guide binding & pallet grillage (AN-MPG-007A): {exc}")
    mpg_safety_case_checked = 0
    mpg_sc_result: dict[str, Any] | None = None
    if full_repository:
        try:
            mpg_sc_result = calculate_mpg_safety_case(root)
            sc_text = mpg_safety_case_result_json(mpg_sc_result)
            sc_svg = render_mpg_safety_case_drawing(mpg_sc_result, standalone=True)
            fs_sum = mpg_sc_result["faultTreeAnalysis"]["summary"]
            mc_res = mpg_sc_result["interlockStateMachineModelCheck"]
            tr_cov = mpg_sc_result["crossRegisterTraceability"]["coverageSummary"]
            tr_blk = mpg_sc_result["crossRegisterTraceability"]["openPhysicalReleaseBlockers"]
            if (
                mpg_sc_result["status"] != "SIMULATED_UNREVIEWED"
                or mpg_sc_result["acceptanceStatus"] != "NOT_ASSESSED"
                or mpg_sc_result["reviewStatus"] != "UNREVIEWED"
                or mpg_sc_result["physicalValidationPerformed"] is not False
                or mpg_sc_result["fabricationRelease"] is not False
                or mpg_sc_result["commercialDistributionInScope"] is not False
                or mpg_sc_result["functionalSafetyCertificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
                or mpg_sc_result["safetyCaseReleaseAuthorized"] is not False
                or not fs_sum["allTopEventsTruthTableVerified"]
                or not fs_sum["zeroSinglePointsInInterlockedTopEventsTe1ToTe3"]
                or fs_sum["hardwareInterlockTopEventsMinCutSetOrder"] < 2
                or fs_sum["structuralSinglePointOrder1CutSetsSurfacedInTe4"] != 3
                or not mc_res["allInvariantsVerified"]
                or mc_res["counterexamplesFound"] != 0
                or not tr_cov["zeroBrokenCrossReferences"]
                or not tr_blk["allPhysicalGatesRemainOpen"]
                or mpg_sc_result["drawingFiles"] != [MPG_SAFETY_CASE_DRAWING_FILE]
                or not sc_text.isascii()
                or not sc_svg.isascii()
            ):
                raise ConfigError("AN-MPG-008A epistemic, FTA, model-check, traceability, drawing, or ASCII invariant failed")
            ET.fromstring(sc_svg)
            if sc_text != mpg_safety_case_result_json(calculate_mpg_safety_case(root)):
                raise ConfigError("AN-MPG-008A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_sc = set(mpg_sc_result["traceIds"]) - mpg01_register_ids
                if missing_sc:
                    raise ConfigError(
                        f"AN-MPG-008A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_sc))}"
                    )
            v050_outputs["mpg-safety-case"] = parse_json_text(sc_text, "mpg-safety-case-result")
            mpg_safety_case_checked = 1
        except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError, csv.Error) as exc:
            errors.append(f"MPG-01 formal FTA, interlock model check & safety case (AN-MPG-008A): {exc}")
    mpg_foundation_checked = 0
    mpg_fnd_result: dict[str, Any] | None = None
    try:
        fnd_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        fnd_dining_model = (
            mpg_sim_runs["dining-rush"][0]
            if "dining-rush" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_DINING_RUSH_REL)
        )
        fnd_tower_model = (
            mpg_sim_runs["tower-4l2b"][0]
            if "tower-4l2b" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_TOWER_4L2B_REL)
        )
        mpg_fnd_result = calculate_mpg_foundation(fnd_mech_model, fnd_dining_model, fnd_tower_model)
        fnd_text = mpg_foundation_result_json(mpg_fnd_result)
        fnd_svg = render_mpg_foundation_drawing(mpg_fnd_result, standalone=True)
        f_sum = mpg_fnd_result["foundationSummary"]
        if (
            mpg_fnd_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_fnd_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_fnd_result["reviewStatus"] != "UNREVIEWED"
            or mpg_fnd_result["physicalValidationPerformed"] is not False
            or mpg_fnd_result["fabricationRelease"] is not False
            or mpg_fnd_result["commercialDistributionInScope"] is not False
            or mpg_fnd_result["foundationDesignStatus"] != "TBD"
            or not f_sum["allBaseplateEquilibriumResidualsVerified"]
            or f_sum["maxBaseplateForceResidual_N"] >= 1e-7
            or not f_sum["concreteBreakoutAlwaysGovernsOverM24Steel"]
            or not f_sum["braced2LAnd4LPassOn200mmInteriorSlab"]
            or not f_sum["unbraced4LFails200mmAnd250mmAnchorBreakout"]
            or mpg_fnd_result["drawingFiles"] != [MPG_FOUNDATION_DRAWING_FILE]
            or not fnd_text.isascii()
            or not fnd_svg.isascii()
        ):
            raise ConfigError("AN-MPG-009A epistemic, baseplate, punching, anchor breakout, drawing, or ASCII invariant failed")
        ET.fromstring(fnd_svg)
        if full_repository:
            if fnd_text != mpg_foundation_result_json(
                calculate_mpg_foundation(fnd_mech_model, fnd_dining_model, fnd_tower_model)
            ):
                raise ConfigError("AN-MPG-009A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_fnd = set(mpg_fnd_result["traceIds"]) - mpg01_register_ids
                if missing_fnd:
                    raise ConfigError(
                        f"AN-MPG-009A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_fnd))}"
                    )
            v050_outputs["mpg-foundation"] = parse_json_text(fnd_text, "mpg-foundation-result")
        mpg_foundation_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 ACI 318 slab punching & anchor breakout (AN-MPG-009A): {exc}")
    mpg_erection_climate_checked = 0
    mpg_ec_result: dict[str, Any] | None = None
    try:
        ec_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_ec_result = calculate_mpg_erection_climate(ec_mech_model)
        ec_text = mpg_erection_climate_result_json(mpg_ec_result)
        ec_svg = render_mpg_erection_climate_drawing(mpg_ec_result, standalone=True)
        ec_sum = mpg_ec_result["summary"]
        if (
            mpg_ec_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_ec_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_ec_result["reviewStatus"] != "UNREVIEWED"
            or mpg_ec_result["physicalValidationPerformed"] is not False
            or mpg_ec_result["fabricationRelease"] is not False
            or mpg_ec_result["commercialDistributionInScope"] is not False
            or mpg_ec_result["erectionAndClimateDesignStatus"] != "TBD"
            or not ec_sum["unadjustedAisc303BindsGuides"]
            or not ec_sum["shimmedSlottedRailMaintainsClearance"]
            or not ec_sum["isoVg46CavitatesAtMinus10C"]
            or not ec_sum["summer45C20CphTrips65CInhibit"]
            or ec_sum["pawlZeroDragRk4ParityError_ms"] >= 0.1
            or not ec_sum["nlgi2MineralFailsDropWindowAtMinus10AndMinus20C"]
            or not ec_sum["dryPtfeOrPaoPassesDropWindowAtMinus20C"]
            or not ec_sum["servicePropsPassAllCasesIncluding2xProof"]
            or not ec_sum["allUnboltedStandingColumnsTipOverIn20mpsGust"]
            or mpg_ec_result["drawingFiles"] != [MPG_ERECTION_CLIMATE_DRAWING_FILE]
            or not ec_text.isascii()
            or not ec_svg.isascii()
        ):
            raise ConfigError("AN-MPG-010A epistemic, tolerance, climate, service-prop, drawing, or ASCII invariant failed")
        ET.fromstring(ec_svg)
        if full_repository:
            if ec_text != mpg_erection_climate_result_json(calculate_mpg_erection_climate(ec_mech_model)):
                raise ConfigError("AN-MPG-010A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_ec = set(mpg_ec_result["traceIds"]) - mpg01_register_ids
                if missing_ec:
                    raise ConfigError(
                        f"AN-MPG-010A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_ec))}"
                    )
            v050_outputs["mpg-erection-climate"] = parse_json_text(ec_text, "mpg-erection-climate-result")
        mpg_erection_climate_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 erection tolerance, climate & service props (AN-MPG-010A): {exc}")
    mpg_dynamics_fatigue_checked = 0
    mpg_df_result: dict[str, Any] | None = None
    try:
        df_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        df_dining_model = (
            mpg_sim_runs["dining-rush"][0]
            if "dining-rush" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_DINING_RUSH_REL)
        )
        df_tower_model = (
            mpg_sim_runs["tower-4l2b"][0]
            if "tower-4l2b" in mpg_sim_runs
            else load_mpg_sim_input(root / MPG_SIM_TOWER_4L2B_REL)
        )
        mpg_df_result = calculate_mpg_dynamics_fatigue(
            df_mech_model,
            df_dining_model,
            df_tower_model,
            mech_payload=mpg_mechanics_result,
            lift_sync_res=mpg_lift_sync_result,
            frame_res=mpg_frame_result,
        )
        df_text = mpg_dynamics_fatigue_result_json(mpg_df_result)
        df_svg = render_mpg_dynamics_fatigue_drawing(mpg_df_result, standalone=True)
        df_sum = mpg_df_result["summary"]
        if (
            mpg_df_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_df_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_df_result["reviewStatus"] != "UNREVIEWED"
            or mpg_df_result["physicalValidationPerformed"] is not False
            or mpg_df_result["fabricationRelease"] is not False
            or mpg_df_result["commercialDistributionInScope"] is not False
            or mpg_df_result["dynamicsAndFatigueDesignStatus"] != "TBD"
            or not df_sum["allModalEigenResidualsVerified"]
            or not df_sum["allModalMassSumsComplete"]
            or not df_sum["twoLevelBracedNear60HzHpuResonance"]
            or not df_sum["unbraced4LOnAsce7SpectralPlateau"]
            or not df_sum["fourLevelUnbracedBaseWeldFails20YrFatigue"]
            or not df_sum["fourLevelBracedBaseWeldInfiniteLife"]
            or not df_sum["headerBoltsPretensionedCatDInfiniteLife"]
            or df_sum["zeroDampElastic15mmParityErrorPct"] >= 0.5
            or not df_sum["twoPawl15mmAnd19p7mmRemainElastic"]
            or not df_sum["jammed1Pawl15mmYieldsPlastically"]
            or mpg_df_result["drawingFiles"] != [MPG_DYNAMICS_FATIGUE_DRAWING_FILE]
            or not df_text.isascii()
            or not df_svg.isascii()
        ):
            raise ConfigError("AN-MPG-011A epistemic, modal, P-Delta, fatigue, impact, drawing, or ASCII invariant failed")
        ET.fromstring(df_svg)
        if full_repository:
            if df_text != mpg_dynamics_fatigue_result_json(
                calculate_mpg_dynamics_fatigue(
                    df_mech_model,
                    df_dining_model,
                    df_tower_model,
                    mech_payload=mpg_mechanics_result,
                    lift_sync_res=mpg_lift_sync_result,
                    frame_res=mpg_frame_result,
                )
            ):
                raise ConfigError("AN-MPG-011A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_df = set(mpg_df_result["traceIds"]) - mpg01_register_ids
                if missing_df:
                    raise ConfigError(
                        f"AN-MPG-011A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_df))}"
                    )
            v050_outputs["mpg-dynamics-fatigue"] = parse_json_text(df_text, "mpg-dynamics-fatigue-result")
        mpg_dynamics_fatigue_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 modal/P-Delta dynamics, fatigue & elastoplastic impact (AN-MPG-011A): {exc}")
    mpg_hydraulics_acoustics_checked = 0
    mpg_ha_result: dict[str, Any] | None = None
    try:
        ha_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_ha_result = calculate_mpg_hydraulics_acoustics(
            ha_mech_model,
            mechanics_result=mpg_mechanics_result,
            detail_result=mpg_detail_result,
        )
        ha_text = mpg_hydraulics_acoustics_result_json(mpg_ha_result)
        ha_svg = render_mpg_hydraulics_acoustics_drawing(mpg_ha_result, standalone=True)
        ha_sum = mpg_ha_result["summary"]
        if (
            mpg_ha_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_ha_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_ha_result["reviewStatus"] != "UNREVIEWED"
            or mpg_ha_result["physicalValidationPerformed"] is not False
            or mpg_ha_result["fabricationRelease"] is not False
            or mpg_ha_result["commercialDistributionInScope"] is not False
            or mpg_ha_result["hydraulicsAndAcousticsDesignStatus"] != "TBD"
            or not ha_sum["allTransientsWithin25MPaHoseRating"]
            or not ha_sum["zeroReboundCavitationAcrossCases"]
            or not ha_sum["air10PctIncreasesStopOvershoot"]
            or not ha_sum["allPressuresExceedSkinInjectionThreshold"]
            or not ha_sum["preIsolationSpillContainedInDripPan"]
            or not ha_sum["openRigidFailsDaytime60dBAAt7p5m"]
            or not ha_sum["openRigidFailsNighttime50dBAAt15m"]
            or not ha_sum["shroud50mmPassesNighttime50dBAAt15m"]
            or not ha_sum["canopyPassesNighttime50dBAAt7p5m"]
            or mpg_ha_result["drawingFiles"] != [MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE]
            or not ha_text.isascii()
            or not ha_svg.isascii()
        ):
            raise ConfigError("AN-MPG-012A epistemic, transient, whip/injection, acoustic, drawing, or ASCII invariant failed")
        ET.fromstring(ha_svg)
        if full_repository:
            if ha_text != mpg_hydraulics_acoustics_result_json(
                calculate_mpg_hydraulics_acoustics(
                    ha_mech_model,
                    mechanics_result=mpg_mechanics_result,
                    detail_result=mpg_detail_result,
                )
            ):
                raise ConfigError("AN-MPG-012A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_ha = set(mpg_ha_result["traceIds"]) - mpg01_register_ids
                if missing_ha:
                    raise ConfigError(
                        f"AN-MPG-012A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_ha))}"
                    )
            v050_outputs["mpg-hydraulics-acoustics"] = parse_json_text(ha_text, "mpg-hydraulics-acoustics-result")
        mpg_hydraulics_acoustics_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 hydraulic transients, whip/injection & acoustics (AN-MPG-012A): {exc}")
    mpg_space_frame_checked = 0
    mpg_sf_result: dict[str, Any] | None = None
    try:
        sf_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_sf_result = calculate_mpg_space_frame(sf_mech_model)
        sf_text = mpg_space_frame_result_json(mpg_sf_result)
        sf_svg = render_mpg_space_frame_drawing(mpg_sf_result, standalone=True)
        sf_sum = mpg_sf_result["summary"]
        if (
            mpg_sf_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_sf_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_sf_result["reviewStatus"] != "UNREVIEWED"
            or mpg_sf_result["physicalValidationPerformed"] is not False
            or mpg_sf_result["fabricationRelease"] is not False
            or mpg_sf_result["commercialDistributionInScope"] is not False
            or mpg_sf_result["spaceFrameDesignStatus"] != "TBD"
            or not sf_sum["allEquilibriumResidualsVerified"]
            or not sf_sum["parity2dTo3dVerified"]
            or not sf_sum["rearOnly2l3bTriggersExtremeTorsion"]
            or not sf_sum["rearOnly4l2bTriggersExtremeTorsion"]
            or not sf_sum["cBoxReducesTorsionRatioBothHeights"]
            or not sf_sum["cBox2l3bPassesHOver400AndAisc"]
            or not sf_sum["cBox4l2bPassesHOver400AndAisc"]
            or not sf_sum["rearPlusRoof4l2bStillFailsYDriftHOver400"]
            or mpg_sf_result["drawingFiles"] != [MPG_SPACE_FRAME_DRAWING_FILE]
            or not sf_text.isascii()
            or not sf_svg.isascii()
        ):
            raise ConfigError("AN-MPG-013A epistemic, equilibrium, parity, torsion, biaxial, drawing, or ASCII invariant failed")
        ET.fromstring(sf_svg)
        if full_repository:
            if sf_text != mpg_space_frame_result_json(calculate_mpg_space_frame(sf_mech_model)):
                raise ConfigError("AN-MPG-013A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_sf = set(mpg_sf_result["traceIds"]) - mpg01_register_ids
                if missing_sf:
                    raise ConfigError(
                        f"AN-MPG-013A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_sf))}"
                    )
            v050_outputs["mpg-space-frame"] = parse_json_text(sf_text, "mpg-space-frame-result")
        mpg_space_frame_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 3D space-frame torsion & biaxial AISC screen (AN-MPG-013A): {exc}")
    mpg_dispatch_queue_checked = 0
    mpg_dq_result: dict[str, Any] | None = None
    try:
        dq_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_dq_result = calculate_mpg_dispatch_queue(dq_mech_model, mechanics_result=mpg_mechanics_result)
        dq_text = mpg_dispatch_queue_result_json(mpg_dq_result)
        dq_svg = render_mpg_dispatch_queue_drawing(mpg_dq_result, standalone=True)
        dq_sum = mpg_dq_result["summary"]
        if (
            mpg_dq_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_dq_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_dq_result["reviewStatus"] != "UNREVIEWED"
            or mpg_dq_result["physicalValidationPerformed"] is not False
            or mpg_dq_result["fabricationRelease"] is not False
            or mpg_dq_result["commercialDistributionInScope"] is not False
            or mpg_dq_result["dispatchQueueDesignStatus"] != "TBD"
            or not dq_sum["mg1PollaczekKhinchineParityVerified"]
            or abs(dq_sum["littlesLawRatio"] - 1.0) >= 1e-3
            or not dq_sum["twoLevelHigherThroughputThanFourLevel"]
            or dq_sum["twoLevel26vphApron3Spillback_pct"] >= dq_sum["twoLevel26vphApron1Spillback_pct"]
            or not dq_sum["summer45cPassiveFifoTriggersThermalLockouts"]
            or not dq_sum["summer45cActiveCoolerPreposZeroLockouts"]
            or dq_sum["summer45cActiveCoolerPreposP95Reduction_pct"] <= 20.0
            or not dq_sum["boundedSjfReducesMeanWaitVsPassiveFifo"]
            or mpg_dq_result["drawingFiles"] != [MPG_DISPATCH_QUEUE_DRAWING_FILE]
            or not dq_text.isascii()
            or not dq_svg.isascii()
        ):
            raise ConfigError("AN-MPG-014A epistemic, M/G/1 parity, throughput, spillback, thermal, drawing, or ASCII invariant failed")
        ET.fromstring(dq_svg)
        if full_repository:
            if dq_text != mpg_dispatch_queue_result_json(calculate_mpg_dispatch_queue(dq_mech_model, mechanics_result=mpg_mechanics_result)):
                raise ConfigError("AN-MPG-014A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_dq = set(mpg_dq_result["traceIds"]) - mpg01_register_ids
                if missing_dq:
                    raise ConfigError(
                        f"AN-MPG-014A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_dq))}"
                    )
            v050_outputs["mpg-dispatch-queue"] = parse_json_text(dq_text, "mpg-dispatch-queue-result")
        mpg_dispatch_queue_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 stochastic queueing, spillback & thermal-dispatch screen (AN-MPG-014A): {exc}")
    mpg_fire_corrosion_carbon_checked = 0
    mpg_fcc_result: dict[str, Any] | None = None
    try:
        fcc_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_fcc_result = calculate_mpg_fire_corrosion_carbon(
            fcc_mech_model,
            mechanics_result=mpg_mechanics_result,
            space_frame_result=mpg_sf_result,
        )
        fcc_text = mpg_fire_corrosion_carbon_result_json(mpg_fcc_result)
        fcc_svg = render_mpg_fire_corrosion_carbon_drawing(mpg_fcc_result, standalone=True)
        fcc_sum = mpg_fcc_result["summary"]
        if (
            mpg_fcc_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_fcc_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_fcc_result["reviewStatus"] != "UNREVIEWED"
            or mpg_fcc_result["physicalValidationPerformed"] is not False
            or mpg_fcc_result["fabricationRelease"] is not False
            or mpg_fcc_result["commercialDistributionInScope"] is not False
            or mpg_fcc_result["fireCorrosionCarbonDesignStatus"] != "TBD"
            or not fcc_sum["rk4ConvectiveAnalyticalParityVerified"]
            or not fcc_sum["evRunawayCollapsesBarePalletFasterThanIce"]
            or not fcc_sum["bareSteelFailsR30AllGoverningChecks"]
            or not fcc_sum["board25mmAchievesR60BothColumns"]
            or not fcc_sum["hdg85umSurvives20yrInC4"]
            or not fcc_sum["hdg85umDepletesBefore20yrInC5"]
            or not fcc_sum["eafStrictlyLowerThanBofAndRcDeck"]
            or mpg_fcc_result["drawingFiles"] != [MPG_FIRE_CORROSION_CARBON_DRAWING_FILE]
            or not fcc_text.isascii()
            or not fcc_svg.isascii()
        ):
            raise ConfigError("AN-MPG-015A epistemic, RK4 parity, fire, corrosion, carbon, drawing, or ASCII invariant failed")
        ET.fromstring(fcc_svg)
        if full_repository:
            if fcc_text != mpg_fire_corrosion_carbon_result_json(
                calculate_mpg_fire_corrosion_carbon(
                    fcc_mech_model,
                    mechanics_result=mpg_mechanics_result,
                    space_frame_result=mpg_sf_result,
                )
            ):
                raise ConfigError("AN-MPG-015A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_fcc = set(mpg_fcc_result["traceIds"]) - mpg01_register_ids
                if missing_fcc:
                    raise ConfigError(
                        f"AN-MPG-015A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_fcc))}"
                    )
            v050_outputs["mpg-fire-corrosion-carbon"] = parse_json_text(fcc_text, "mpg-fire-corrosion-carbon-result")
        mpg_fire_corrosion_carbon_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 fire resistance, corrosion & embodied-carbon screen (AN-MPG-015A): {exc}")
    mpg_vehicle_ergonomics_checked = 0
    mpg_ve_result: dict[str, Any] | None = None
    try:
        ve_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_ve_result = calculate_mpg_vehicle_ergonomics(
            ve_mech_model,
            mechanics_result=mpg_mechanics_result,
        )
        ve_text = mpg_vehicle_ergonomics_result_json(mpg_ve_result)
        ve_svg = render_mpg_vehicle_ergonomics_drawing(mpg_ve_result, standalone=True)
        ve_sum = mpg_ve_result["summary"]
        if (
            mpg_ve_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_ve_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_ve_result["reviewStatus"] != "UNREVIEWED"
            or mpg_ve_result["physicalValidationPerformed"] is not False
            or mpg_ve_result["fabricationRelease"] is not False
            or mpg_ve_result["commercialDistributionInScope"] is not False
            or mpg_ve_result["vehicleErgonomicsDesignStatus"] != "TBD"
            or not ve_sum["rampAnalyticalParityVerified"]
            or not ve_sum["ackermannRadiusParityVerified"]
            or ve_sum["baseline2LUnfoldedMirrorPinchCount"] != 3
            or not ve_sum["mitigated2800AllVehiclesClearUnfoldedMirrors"]
            or not ve_sum["bay0ForwardCboxTrapsAllVehiclesUnder500mm"]
            or not ve_sum["stubRamp0p60mScrapesEvBatteryPack"]
            or not ve_sum["standardRamp1p50mPassesAllVehicles"]
            or not ve_sum["reverseStrictlyTighterThanForwardAllCases"]
            or not ve_sum["subClimbAllVehiclesWithinM12ShearCapacity"]
            or not ve_sum["rearStructuralBumperRecommended"]
            or mpg_ve_result["drawingFiles"] != [MPG_VEHICLE_ERGONOMICS_DRAWING_FILE]
            or not ve_text.isascii()
            or not ve_svg.isascii()
        ):
            raise ConfigError("AN-MPG-016A epistemic, parity, portal, ramp, swept-path, chock, drawing, or ASCII invariant failed")
        ET.fromstring(ve_svg)
        if full_repository:
            if ve_text != mpg_vehicle_ergonomics_result_json(
                calculate_mpg_vehicle_ergonomics(
                    ve_mech_model,
                    mechanics_result=mpg_mechanics_result,
                )
            ):
                raise ConfigError("AN-MPG-016A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_ve = set(mpg_ve_result["traceIds"]) - mpg01_register_ids
                if missing_ve:
                    raise ConfigError(
                        f"AN-MPG-016A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_ve))}"
                    )
            v050_outputs["mpg-vehicle-ergonomics"] = parse_json_text(ve_text, "mpg-vehicle-ergonomics-result")
        mpg_vehicle_ergonomics_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 vehicle entry ergonomics, swept-path, ramp & curb-impact screen (AN-MPG-016A): {exc}")
    mpg_power_blackout_ev_checked = 0
    mpg_pbe_result: dict[str, Any] | None = None
    try:
        pbe_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        pbe_elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_pbe_result = calculate_mpg_power_blackout_ev(
            pbe_mech_model,
            pbe_elec_model,
            mechanics_result=mpg_mechanics_result,
            electrical_result=mpg_electrical_result,
        )
        pbe_text = mpg_power_blackout_ev_result_json(mpg_pbe_result)
        pbe_svg = render_mpg_power_blackout_ev_drawing(mpg_pbe_result, standalone=True)
        pbe_sum = mpg_pbe_result["summary"]
        if (
            mpg_pbe_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_pbe_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_pbe_result["reviewStatus"] != "UNREVIEWED"
            or mpg_pbe_result["physicalValidationPerformed"] is not False
            or mpg_pbe_result["fabricationRelease"] is not False
            or mpg_pbe_result["commercialDistributionInScope"] is not False
            or mpg_pbe_result["powerBlackoutEvDesignStatus"] != "TBD"
            or not pbe_sum["evacuationEnergyParityVerified"]
            or not pbe_sum["lfpQuadraticParityVerified"]
            or pbe_sum["twoLevelEvacTotalMoves"] != 7
            or pbe_sum["fourLevelEvacTotalMoves"] != 36
            or not pbe_sum["manualBypassTrapsVehiclesBothConfigs"]
            or not pbe_sum["small2kWhUpsEvacuates100PctBothConfigs"]
            or not pbe_sum["residential230vDolAndVfdFailDrop"]
            or not pbe_sum["residential230v16aWithLfpPasses"]
            or not pbe_sum["auxStandbyDominatesAlwaysOnOver75Pct"]
            or not pbe_sum["pvNetPositiveEvenAt3p0Psh"]
            or not pbe_sum["unmanaged5x7p2kWOverloads32AAnd63A"]
            or not pbe_sum["dynamicIec61851Passes32AAnd63A"]
            or mpg_pbe_result["drawingFiles"] != [MPG_POWER_BLACKOUT_EV_DRAWING_FILE]
            or not pbe_text.isascii()
            or not pbe_svg.isascii()
        ):
            raise ConfigError("AN-MPG-017A epistemic, parity, evacuation, feeder/LFP, PV, EVSE, drawing, or ASCII invariant failed")
        ET.fromstring(pbe_svg)
        if full_repository:
            if pbe_text != mpg_power_blackout_ev_result_json(
                calculate_mpg_power_blackout_ev(
                    pbe_mech_model,
                    pbe_elec_model,
                    mechanics_result=mpg_mechanics_result,
                    electrical_result=mpg_electrical_result,
                )
            ):
                raise ConfigError("AN-MPG-017A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_pbe = set(mpg_pbe_result["traceIds"]) - mpg01_register_ids
                if missing_pbe:
                    raise ConfigError(
                        f"AN-MPG-017A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_pbe))}"
                    )
            v050_outputs["mpg-power-blackout-ev"] = parse_json_text(pbe_text, "mpg-power-blackout-ev-result")
        mpg_power_blackout_ev_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 blackout evacuation, LFP BESS, rooftop PV & EV charging screen (AN-MPG-017A): {exc}")
    mpg_interlock_v2_checked = 0
    mpg_iv2_result: dict[str, Any] | None = None
    try:
        iv2_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        iv2_elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_iv2_result = calculate_mpg_interlock_v2(
            iv2_mech_model,
            iv2_elec_model,
            mechanics_result=mpg_mechanics_result,
            electrical_result=mpg_electrical_result,
            lift_sync_result=mpg_lift_sync_result,
            erection_climate_result=mpg_ec_result,
        )
        iv2_text = mpg_interlock_v2_result_json(mpg_iv2_result)
        iv2_svg = render_mpg_interlock_v2_drawing(mpg_iv2_result, standalone=True)
        iv2_sum = mpg_iv2_result["summary"]
        if (
            mpg_iv2_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_iv2_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_iv2_result["reviewStatus"] != "UNREVIEWED"
            or mpg_iv2_result["physicalValidationPerformed"] is not False
            or mpg_iv2_result["fabricationRelease"] is not False
            or mpg_iv2_result["commercialDistributionInScope"] is not False
            or mpg_iv2_result["safetyRated"] is not False
            or mpg_iv2_result["certificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
            or mpg_iv2_result["v2SetpointStatus"] != "TBD"
            or not iv2_sum["allThresholdsMatchUpstream"]
            or iv2_sum["totalCounterexamplesFound"] != 0
            or iv2_sum["totalInvariantsPassed"] != 14
            or not iv2_sum["allHilScenariosMatched"]
            or iv2_sum["hilScenariosPassed"] != 13
            or mpg_iv2_result["drawingFiles"] != [MPG_INTERLOCK_V2_DRAWING_FILE]
            or not iv2_text.isascii()
            or not iv2_svg.isascii()
        ):
            raise ConfigError("AN-MPG-018A epistemic, threshold-sync, model-check, HIL, drawing, or ASCII invariant failed")
        ET.fromstring(iv2_svg)
        if full_repository:
            if iv2_text != mpg_interlock_v2_result_json(
                calculate_mpg_interlock_v2(
                    iv2_mech_model,
                    iv2_elec_model,
                    mechanics_result=mpg_mechanics_result,
                    electrical_result=mpg_electrical_result,
                    lift_sync_result=mpg_lift_sync_result,
                    erection_climate_result=mpg_ec_result,
                )
            ):
                raise ConfigError("AN-MPG-018A calculation is not deterministic")
            if mpg01_register_ids is not None:
                missing_iv2 = set(mpg_iv2_result["traceIds"]) - mpg01_register_ids
                if missing_iv2:
                    raise ConfigError(
                        f"AN-MPG-018A traceIds missing from hardware/mpg01/ registers: {', '.join(sorted(missing_iv2))}"
                    )
            v050_outputs["mpg-interlock-v2"] = parse_json_text(iv2_text, "mpg-interlock-v2-result")
        mpg_interlock_v2_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 Interlock v2 dual-channel HIL & model check (AN-MPG-018A): {exc}")
    mpg_interlock_reliability_checked = 0
    mpg_ir_result: dict[str, Any] | None = None
    try:
        ir_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        ir_elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_ir_result = calculate_mpg_interlock_reliability(
            ir_mech_model,
            ir_elec_model,
            mechanics_result=mpg_mechanics_result,
            electrical_result=mpg_electrical_result,
            interlock_v2_result=mpg_iv2_result,
            dispatch_queue_result=mpg_dq_result,
            data_root_override=root,
        )
        ir_text = mpg_interlock_reliability_result_json(mpg_ir_result)
        ir_svg = render_mpg_interlock_reliability_drawing(mpg_ir_result, standalone=True)
        ir_sum = mpg_ir_result["summary"]
        if (
            mpg_ir_result["status"] != "SIMULATED_UNREVIEWED"
            or mpg_ir_result["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_ir_result["reviewStatus"] != "UNREVIEWED"
            or mpg_ir_result["physicalValidationPerformed"] is not False
            or mpg_ir_result["fabricationRelease"] is not False
            or mpg_ir_result["commercialDistributionInScope"] is not False
            or mpg_ir_result["safetyRated"] is not False
            or mpg_ir_result["certificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
            or mpg_ir_result["reliabilityDataStatus"] != "TBD"
            or mpg_ir_result["bandLabelNotice"] != "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM"
            or not ir_sum["allUpstreamSyncMatched"]
            or ir_sum["safetyFunctionsEvaluated"] != 8
            or ir_sum["ctmcPureDu1oo1MaxAbsError"] > 1.0e-12
            or ir_sum["ctmcIndependent1oo2MaxAbsError"] > 1.0e-12
            or abs(ir_sum["spuriousRatio1oo2To1oo1"] - 2.0) > 1.0e-6
            or mpg_ir_result["drawingFiles"] != [MPG_INTERLOCK_RELIABILITY_DRAWING_FILE]
            or not ir_text.isascii()
            or not ir_svg.isascii()
        ):
            raise ConfigError("AN-MPG-019A epistemic, sync, parity, ratio, drawing, or ASCII invariant failed")
        ET.fromstring(ir_svg)
        if full_repository:
            if ir_text != mpg_interlock_reliability_result_json(
                calculate_mpg_interlock_reliability(
                    ir_mech_model,
                    ir_elec_model,
                    mechanics_result=mpg_mechanics_result,
                    electrical_result=mpg_electrical_result,
                    interlock_v2_result=mpg_iv2_result,
                    dispatch_queue_result=mpg_dq_result,
                    data_root_override=root,
                )
            ):
                raise ConfigError("AN-MPG-019A calculation is not deterministic")
            if mpg01_register_ids is not None:
                si_doc = cached_json(root / "maintenance/mpg01/service-intervals.json")
                svc_ids = {str(it["serviceId"]) for it in si_doc.get("items", [])}
                with (root / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
                    bom_ids = {row["item_id"] for row in csv.DictReader(handle, strict=True)}
                an_ids = {
                    p.name.split("-", 3)[:3] and "-".join(p.name.split("-")[:3])
                    for p in (root / "hardware/mpg01/analysis").glob("AN-MPG-*.md")
                }
                known_ir_ids = mpg01_register_ids | svc_ids | bom_ids | an_ids
                missing_ir = set(mpg_ir_result["traceIds"]) - known_ir_ids
                if missing_ir:
                    raise ConfigError(
                        f"AN-MPG-019A traceIds missing from OCE-MPG-01 registers/maintenance/BOM: {', '.join(sorted(missing_ir))}"
                    )
            v050_outputs["mpg-interlock-reliability"] = parse_json_text(ir_text, "mpg-interlock-reliability-result")
        mpg_interlock_reliability_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError) as exc:
        errors.append(f"MPG-01 Interlock v2 CTMC reliability & proof-test screen (AN-MPG-019A): {exc}")
    mpg_manufacturing_gates_checked = 0
    if full_repository:
        try:
            with (root / "hardware/mpg01/safety/safety-requirements.csv").open(newline="", encoding="utf-8") as handle:
                mpg_sr_ids = {row["requirement_id"] for row in csv.DictReader(handle, strict=True)}
            with (root / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as handle:
                mpg_bom_ids = {row["item_id"] for row in csv.DictReader(handle, strict=True)}
            with (root / "manufacturing/mpg01/process-plan.csv").open(newline="", encoding="utf-8") as handle:
                mfg_ops = list(csv.DictReader(handle, strict=True))
            expected_ops = {f"OP-MPG-{i * 10:03d}" for i in range(16)}
            actual_ops = {row["operation_id"] for row in mfg_ops}
            if len(mfg_ops) != 16 or actual_ops != expected_ops:
                raise ConfigError(f"manufacturing/mpg01/process-plan.csv expected 16 OP-MPG-000..150 rows, found {len(mfg_ops)}")
            for row in mfg_ops:
                if row.get("status") != "unreleased_template":
                    raise ConfigError(f"manufacturing/mpg01/process-plan.csv {row['operation_id']} status must remain unreleased_template")
            with (root / "manufacturing/mpg01/quality-control-plan.csv").open(newline="", encoding="utf-8") as handle:
                mfg_qcs = list(csv.DictReader(handle, strict=True))
            expected_qcs = {f"QC-MPG-{i:03d}" for i in range(1, 21)}
            actual_qcs = {row["qc_id"] for row in mfg_qcs}
            if len(mfg_qcs) != 20 or actual_qcs != expected_qcs:
                raise ConfigError(f"manufacturing/mpg01/quality-control-plan.csv expected 20 QC-MPG-001..020 rows, found {len(mfg_qcs)}")
            for row in mfg_qcs:
                if row.get("status") != "unreleased_template":
                    raise ConfigError(f"manufacturing/mpg01/quality-control-plan.csv {row['qc_id']} status must remain unreleased_template")
                for req_id in row["linked_requirements"].split(";"):
                    if req_id not in mpg_sr_ids:
                        raise ConfigError(f"manufacturing/mpg01/quality-control-plan.csv {row['qc_id']} references unknown {req_id}")
                for bom_id in row["linked_bom"].split(";"):
                    if bom_id not in mpg_bom_ids:
                        raise ConfigError(f"manufacturing/mpg01/quality-control-plan.csv {row['qc_id']} references unknown {bom_id}")
            with (root / "manufacturing/mpg01/tooling-register.csv").open(newline="", encoding="utf-8") as handle:
                mfg_tools = list(csv.DictReader(handle, strict=True))
            if len(mfg_tools) != 14 or {row["tool_id"] for row in mfg_tools} != {f"TL-MPG-{i:03d}" for i in range(1, 15)}:
                raise ConfigError("manufacturing/mpg01/tooling-register.csv must contain 14 TL-MPG-001..014 entries")
            for row in mfg_tools:
                if not str(row.get("status", "")).startswith("TBD_"):
                    raise ConfigError(f"manufacturing/mpg01/tooling-register.csv {row['tool_id']} status must remain TBD_*")
            wi_prefixes = {
                match.group(0)
                for path in (root / "manufacturing/mpg01/work-instructions").glob("WI-MPG-*.md")
                if (match := re.match(r"WI-MPG-\d{3}", path.name))
            }
            expected_wis = {f"WI-MPG-{i * 10:03d}" for i in range(1, 9)}
            if wi_prefixes != expected_wis:
                raise ConfigError(f"manufacturing/mpg01/work-instructions expected WI-MPG-010..080, found {sorted(wi_prefixes)}")
            mpg_manufacturing_gates_checked = len(mfg_qcs)
        except (ConfigError, OSError, csv.Error, KeyError, ValueError) as exc:
            errors.append(f"MPG-01 unreleased manufacturing controls: {exc}")
    fabrication_readiness_checked = 0
    explorer_artifacts_checked = 0
    portfolio_summary_checked = 0
    acms_corpus_checked = 0
    acms_studios_checked = 0
    acms_v2_suite_checked = 0
    acms_v2_bundle = None
    acms_v2_rigs_precomputed: dict[str, Any] = {}
    try:
        acms_v2_bundle = build_acms_v2_suite_bundle()
        v2_phys = acms_v2_bundle["physics"]
        v2_dyn = acms_v2_bundle["dynamics"]
        v2_compiled = acms_v2_bundle["compiledVariants"]
        v2_rig1 = run_acms_v2_rig1_suite()
        if (
            v2_rig1.get("physicalValidationPerformed") is not False
            or v2_rig1["recordAnalysis"]["dataProvenance"] != RIG1_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 1 epistemic invariant failed")
        v2_rig2 = run_acms_v2_rig2_suite()
        if (
            v2_rig2.get("physicalValidationPerformed") is not False
            or v2_rig2["recordAnalysis"]["dataProvenance"] != SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 2 epistemic invariant failed")
        v2_rig3 = run_acms_v2_rig3_suite()
        if (
            v2_rig3.get("physicalValidationPerformed") is not False
            or v2_rig3["recordAnalysis"]["dataProvenance"] != RIG3_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 3 epistemic invariant failed")
        v2_rig4 = run_acms_v2_rig4_suite()
        if (
            v2_rig4.get("physicalValidationPerformed") is not False
            or v2_rig4["recordAnalysis"]["dataProvenance"] != RIG4_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 4 epistemic invariant failed")
        v2_rig5 = run_acms_v2_rig5_suite()
        if (
            v2_rig5.get("physicalValidationPerformed") is not False
            or v2_rig5["recordAnalysis"]["dataProvenance"] != RIG5_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 5 epistemic invariant failed")
        v2_cells = run_acms_v2_cells_suite()
        if (
            v2_cells.get("physicalValidationPerformed") is not False
            or v2_cells["recordAnalysis"]["dataProvenance"] != CELL_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Feedstock Cells epistemic invariant failed")
        v2_rig0 = run_acms_v2_rig0_suite()
        if (
            v2_rig0.get("physicalValidationPerformed") is not False
            or v2_rig0["recordAnalysis"]["dataProvenance"] != RIG0_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Rig 0 epistemic invariant failed")
        v2_fleet = run_acms_v2_fleet_suite()
        if (
            v2_fleet.get("physicalValidationPerformed") is not False
            or v2_fleet["recordAnalysis"]["dataProvenance"] != FLEET_SYNTHETIC_PROVENANCE
        ):
            raise ConfigError("ACMS-V2 Fleet Bootstrap epistemic invariant failed")
        acms_v2_rigs_precomputed = {
            "rig0": v2_rig0,
            "rig1": v2_rig1,
            "rig2": v2_rig2,
            "rig3": v2_rig3,
            "rig4": v2_rig4,
            "rig5": v2_rig5,
            "cells": v2_cells,
            "fleet": v2_fleet,
        }
        if (
            not v2_phys.get("all11ContradictionsClosedInV2")
            or not v2_dyn.get("allScenariosPassed")
            or v2_phys.get("physicalValidationPerformed") is not False
            or v2_dyn.get("physicalValidationPerformed") is not False
        ):
            raise ConfigError("ACMS-V2 physics/dynamics epistemic or closure invariant failed")
        if full_repository:
            extended_analysis_outputs["acms-v2-physics"] = v2_phys
            extended_analysis_outputs["acms-v2-dynamics"] = v2_dyn
            extended_analysis_outputs["acms-v2-suite"] = acms_v2_bundle
            extended_analysis_outputs["acms-v2-rig0"] = v2_rig0
            extended_analysis_outputs["acms-v2-rig1"] = v2_rig1
            extended_analysis_outputs["acms-v2-rig2"] = v2_rig2
            extended_analysis_outputs["acms-v2-rig3"] = v2_rig3
            extended_analysis_outputs["acms-v2-rig4"] = v2_rig4
            extended_analysis_outputs["acms-v2-rig5"] = v2_rig5
            extended_analysis_outputs["acms-v2-cells"] = v2_cells
            extended_analysis_outputs["acms-v2-fleet"] = v2_fleet
            _validate_rig0_committed_artifacts(root)
            _validate_rig1_committed_artifacts(root)
            _validate_rig2_committed_artifacts(root)
            _validate_rig3_committed_artifacts(root)
            _validate_rig4_committed_artifacts(root)
            _validate_rig5_committed_artifacts(root)
            _validate_cells_committed_artifacts(root)
            _validate_fleet_committed_artifacts(root)
            for vid, cdoc in v2_compiled.items():
                extended_analysis_outputs[f"acms-v2-compile-{vid}"] = cdoc
        acms_v2_suite_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"ACMS-V2 suite: {exc}")
    acms_hardware_packages_checked = 0
    acms_v2_hardware_packages_checked = 0
    acms_v2_rig_packages_checked = 0
    acms_v2_studio_checked = 0
    bunker_mining_suite_checked = 0
    bunker_mining_studio_checked = 0
    bunker_mining_bundle: dict[str, Any] | None = None
    bm_drawings: dict[str, str] | None = None
    try:
        from .bunker_mining_drawings import render_all_bunker_mining_drawings
        from .bunker_mining_studio import (
            BUNKER_MINING_HTML_REL,
            build_bunker_mining_bundle,
            render_bunker_mining_studio_html,
            serialize_bunker_mining_json,
        )

        bunker_mining_bundle = build_bunker_mining_bundle(
            root=root, catalog_report=equipment_catalog_report
        )
        serialize_bunker_mining_json(bunker_mining_bundle)
        bm_drawings = render_all_bunker_mining_drawings(bunker_mining_bundle)
        if len(bm_drawings) != 6:
            raise ConfigError(f"expected 6 bunker-mining drawings, got {len(bm_drawings)}")
        if (
            bunker_mining_bundle.get("physicalValidationPerformed") is not False
            or bunker_mining_bundle.get("constructionAuthorized") is not False
            or bunker_mining_bundle.get("occupancyAuthorized") is not False
            or bunker_mining_bundle.get("quotesObtained") is not False
        ):
            raise ConfigError("bunker-mining bundle violated epistemic safety flags")
        if full_repository:
            extended_analysis_outputs["bunker-mining"] = bunker_mining_bundle
        bunker_mining_suite_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"Bunker & Mining suite: {exc}")
    expected_readiness = None
    if full_repository:
        try:
            _validate_acms_hardware_packages(root, acms_hw_models, equipment_catalog_db)
            acms_hardware_packages_checked = len(ACMS_HARDWARE_PACKAGES)
        except (ConfigError, OSError, csv.Error, KeyError, ValueError) as exc:
            errors.append(f"ACMS hardware packages: {exc}")
        try:
            _validate_acms_v2_hardware_packages(root)
            acms_v2_hardware_packages_checked = len(ACMS_V2_HARDWARE_PACKAGES)
        except (ConfigError, OSError, csv.Error, KeyError, ValueError) as exc:
            errors.append(f"ACMS-V2 hardware packages: {exc}")
        try:
            _validate_acms_v2_rig_packages(root)
            acms_v2_rig_packages_checked = len(ACMS_V2_RIG_BENCH_PACKAGES)
        except (ConfigError, OSError, csv.Error, KeyError, ValueError) as exc:
            errors.append(f"ACMS-V2 proof-rig packages: {exc}")
        try:
            if acms_v2_bundle is not None:
                v2_html_path = resolve_confined_file(root, ACMS_V2_HTML_REL, missing_ok=False)
                assert v2_html_path is not None
                expected_v2_html = render_acms_v2_studio_html(
                    acms_v2_bundle, v2_html_path, precomputed_rigs=acms_v2_rigs_precomputed
                ).encode("ascii")
                if v2_html_path.read_bytes() != expected_v2_html:
                    raise ConfigError(f"{ACMS_V2_HTML_REL} does not match deterministic ACMS-V2 studio output")
                acms_v2_studio_checked = 1
        except (ConfigError, OSError, ValueError) as exc:
            errors.append(f"ACMS-V2 studio: {exc}")
        try:
            if bunker_mining_bundle is not None:
                bm_html_path = resolve_confined_file(root, BUNKER_MINING_HTML_REL, missing_ok=False)
                assert bm_html_path is not None
                expected_bm_html = render_bunker_mining_studio_html(
                    bunker_mining_bundle, drawings=bm_drawings
                ).encode("ascii")
                if bm_html_path.read_bytes() != expected_bm_html:
                    raise ConfigError(f"{BUNKER_MINING_HTML_REL} does not match deterministic bunker-mining studio output")
                bunker_mining_studio_checked = 1
        except (ConfigError, OSError, ValueError) as exc:
            errors.append(f"Bunker & Mining studio: {exc}")
        try:
            _validate_new_schema_envelopes(
                root,
                json_cache=parsed_json,
                v050_outputs={**v050_outputs, **extended_analysis_outputs},
            )
            _validate_tracked_openscad(root)
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"new schemas/examples/tracked OpenSCAD: {exc}")
        try:
            readiness_path = root / "examples/fabrication-readiness/readiness.json"
            expected_readiness = build_fabrication_readiness(
                root, precomputed_showroom=precomputed_showroom_obj
            )
            if not readiness_path.is_file():
                raise ConfigError("examples/fabrication-readiness/readiness.json is missing")
            committed_bytes = readiness_path.read_bytes()
            if committed_bytes != canonical_readiness_bytes(expected_readiness):
                committed_readiness = parse_json_text(committed_bytes.decode("utf-8"), readiness_path)
                readiness_errors = validate_fabrication_readiness(
                    committed_readiness, root, _expected=expected_readiness,
                )
                if readiness_errors:
                    raise ConfigError("; ".join(readiness_errors))
                raise ConfigError(
                    "examples/fabrication-readiness/readiness.json does not match deterministic readiness output"
                )
            fabrication_readiness_checked = 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"fabrication readiness: {exc}")
        shared_sup_bundle = None
        try:
            from .acms_supply_equipment import build_supply_equipment_bundle as _build_sup_bundle
            shared_sup_bundle = _build_sup_bundle(
                root,
                equipment_database=equipment_catalog_db,
                equipment_catalog_report=equipment_catalog_report,
                bunker_fleet=bunker_registers.fleet if bunker_registers is not None else None,
            )
        except (ConfigError, OSError, ValueError, OverflowError):
            shared_sup_bundle = None
        ctl01_tbd_cached = {
            case: extended_analysis_outputs[f"analysis-{case}"]
            for case in ("brk001", "str001", "hyd002", "thm001")
            if f"analysis-{case}" in extended_analysis_outputs
        }
        try:
            precomputed_explorer = {
                "analyses": {
                    "lc001": analysis_lc001_result,
                    "lc002": extended_analysis_outputs.get("analysis-lc002"),
                    "lc003": extended_analysis_outputs.get("analysis-lc003"),
                    "hydraulic": extended_analysis_outputs.get("analysis-hydraulic"),
                    "electrical-thermal": extended_analysis_outputs.get("analysis-electrical-thermal"),
                },
                "physics": v050_outputs.get("physics"),
                "powertrain": v050_outputs.get("powertrain"),
                "economics": v050_outputs.get("economics"),
                "bunker_result": bunker_result,
                "bunker_registers": bunker_registers,
                "readiness": expected_readiness,
                "workshop_campaign_bom": wcb_v1_doc,
                "equipment_database": equipment_catalog_db,
                "equipment_catalog_report": equipment_catalog_report,
                "mpg_mechanics": mpg_mechanics_result,
                "mpg_detail": mpg_detail_result,
                "mpg_bench": mpg_bench_result,
                "mpg_electrical": mpg_electrical_result,
                "mpg_frame": mpg_frame_result,
                "mpg_lift_sync": mpg_lift_sync_result,
                "mpg_safety_case": mpg_sc_result,
                "mpg_foundation": mpg_fnd_result,
                "mpg_erection_climate": mpg_ec_result,
                "mpg_dynamics_fatigue": mpg_df_result,
                "mpg_hydraulics_acoustics": mpg_ha_result,
                "mpg_space_frame": mpg_sf_result,
                "mpg_dispatch_queue": mpg_dq_result,
                "mpg_fire_corrosion_carbon": mpg_fcc_result,
                "mpg_vehicle_ergonomics": mpg_ve_result,
                "mpg_power_blackout_ev": mpg_pbe_result,
                "mpg_interlock_v2": mpg_iv2_result,
                "mpg_sim_runs": mpg_sim_runs if len(mpg_sim_runs) == 2 else None,
                "acms_supply_bundle": shared_sup_bundle,
                "ctl01_tbd_sizing": ctl01_tbd_cached if len(ctl01_tbd_cached) == 4 else None,
            }
            _, explorer_mismatches = check_committed_explorer_artifacts(root, precomputed=precomputed_explorer)
            explorer_only_mismatches = [
                msg for msg in explorer_mismatches
                if any(msg.startswith(rel) for rel in (EXPLORER_BUNDLE_REL, EXPLORER_HTML_REL, EXPLORER_NOJEKYLL_REL))
            ]
            receipt_mismatches = [msg for msg in explorer_mismatches if msg.startswith(PORTFOLIO_SUMMARY_REL)]
            if explorer_only_mismatches:
                errors.append(f"offline explorer artifacts: {'; '.join(explorer_only_mismatches)}")
            else:
                explorer_artifacts_checked = 1
            if receipt_mismatches:
                errors.append(f"portfolio summary receipt: {'; '.join(receipt_mismatches)}")
            else:
                portfolio_summary_checked = 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"offline explorer/portfolio summary: {exc}")
        try:
            from .acms_corpus import _check_corpus_with_loaded
            from .acms_engineering import check_engineering_html
            from .acms_supply_equipment import build_supply_equipment_bundle, check_supply_equipment_studio
            from .acms_workcell_studio import check_workcell_studio

            acms_report, acms_corpus = _check_corpus_with_loaded(root)
            if not acms_report.ok or acms_corpus is None:
                errors.extend(f"acms-01 corpus: {msg}" for msg in acms_report.errors)
            else:
                acms_corpus_checked = 1
                try:
                    ok_w, _, msg_w = check_workcell_studio(acms_corpus)
                    if ok_w:
                        acms_studios_checked += 1
                    else:
                        errors.append(f"acms-01 studio (workcell): {msg_w}")
                except (ConfigError, OSError, ValueError) as exc:
                    errors.append(f"acms-01 studio (workcell): {exc}")
                try:
                    ok_e, _, msg_e = check_engineering_html(root)
                    if ok_e:
                        acms_studios_checked += 1
                    else:
                        errors.append(f"acms-01 studio (engineering): {msg_e}")
                except (ConfigError, OSError, ValueError) as exc:
                    errors.append(f"acms-01 studio (engineering): {exc}")
                try:
                    sup_bundle = (
                        shared_sup_bundle
                        if shared_sup_bundle is not None
                        else build_supply_equipment_bundle(
                            root,
                            equipment_database=equipment_catalog_db,
                            equipment_catalog_report=equipment_catalog_report,
                            bunker_fleet=bunker_registers.fleet if bunker_registers is not None else None,
                        )
                    )
                    ok_s, _, msg_s = check_supply_equipment_studio(root, bundle=sup_bundle)
                    if ok_s:
                        acms_studios_checked += 1
                    else:
                        errors.append(f"acms-01 studio (supply): {msg_s}")
                except (ConfigError, OSError, ValueError) as exc:
                    errors.append(f"acms-01 studio (supply): {exc}")
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"acms-01 corpus: {exc}")
        try:
            portfolio_doc = cached_json(root / PORTFOLIO_SUMMARY_REL)
            readiness_doc = cached_json(root / "examples/fabrication-readiness/readiness.json")
            tracked_scad = sorted(
                path.relative_to(root).as_posix()
                for folder in _TRACKED_OPENSCAD_DIRS
                for path in (root / folder).glob("*.scad")
            )
            if portfolio_doc.get("tracked_openscad_source_count") != len(tracked_scad):
                raise ConfigError(
                    f"portfolio-summary tracked_openscad_source_count={portfolio_doc.get('tracked_openscad_source_count')} "
                    f"!= {len(tracked_scad)} tracked .scad sources"
                )
            readiness_scad = {
                rel
                for rel in readiness_doc.get("source_pins", {})
                if isinstance(rel, str) and rel.endswith(".scad")
            }
            if not readiness_scad or not readiness_scad.issubset(set(tracked_scad)):
                raise ConfigError(
                    "readiness.json OpenSCAD source pins are not a consistent non-empty subset of tracked .scad sources"
                )
        except (ConfigError, OSError, ValueError) as exc:
            errors.append(f"OpenSCAD source consistency: {exc}")
    try:
        read_bom(root / "hardware/ctl01/bom/ctl01-bom.csv")
        read_bom(root / "hardware/mpg01/bom/mpg01-bom.csv")
        for spec in ACMS_HARDWARE_PACKAGES:
            read_bom(root / spec.bom_rel)
        for spec in ACMS_V2_HARDWARE_PACKAGES:
            read_bom(root / spec.bom_rel)
        for spec in ACMS_V2_RIG_BENCH_PACKAGES:
            read_bom(root / spec.bom_rel)
        read_bom(root / "hardware/oce-exc-deep01/bom/oce-exc-deep01-bom.csv")
        read_bom(root / "hardware/oce-quarry-plant01/bom/oce-quarry-plant01-bom.csv")
        read_bom(root / "hardware/oce-mine-underground01/bom/oce-mine-underground01-bom.csv")
    except ConfigError as exc:
        errors.append(f"BOM: {exc}")
    if full_repository:
        for path in provenance_files:
            try:
                flagged = provenance_attribution.get(path)
                if flagged is None:
                    flagged = _false_owner_attribution(path.read_text(encoding="utf-8"))
                if flagged:
                    errors.append(f"{path.relative_to(root)}: false owner-supplied/provided attribution remains")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"{path.relative_to(root)}: {exc}")
        license_path = root / "LICENSE"
        try:
            if re.search(r"no\s+software\s+package\s+is\s+included", license_path.read_text(encoding="utf-8"), re.IGNORECASE):
                errors.append("LICENSE: stale no-software-package statement remains")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"LICENSE: {exc}")
    scope = "source-repository" if full_repository else "package-resources"
    return {
        "status": "passed" if not errors else "failed",
        "validationScope": scope,
        "fullRepositoryValidation": full_repository,
        "root": str(root),
        "jsonFilesChecked": len(json_files),
        "csvFilesChecked": len(csv_files),
        "serviceIdsChecked": 20,
        "mpgMaintenanceServiceIdsChecked": mpg_maintenance_service_ids_checked,
        "analysisInputsChecked": 1 if analysis_model is not None else 0,
        "analysisLc002InputsChecked": extended_analysis_checked["lc002"],
        "analysisLc003InputsChecked": extended_analysis_checked["lc003"],
        "analysisHydraulicInputsChecked": extended_analysis_checked["hydraulic"],
        "analysisElectricalThermalInputsChecked": extended_analysis_checked["electrical-thermal"],
        "physicsInputsChecked": physics_inputs_checked,
        "cadScenesChecked": cad_scenes_checked,
        "powertrainInputsChecked": powertrain_inputs_checked,
        "geohazardScreenInputsChecked": geohazard_screen_inputs_checked,
        "geohazardAdaptInputsChecked": geohazard_adapt_inputs_checked,
        "economicsInputsChecked": economics_inputs_checked,
        "operatingHandoffInputsChecked": operating_handoff_checked,
        "robotInterfacesChecked": robot_interfaces_checked,
        "operatingCyclesChecked": operating_cycles_checked,
        "agricultureSupportChecked": agriculture_support_checked,
        "gateEvidenceLedgerChecked": gate_evidence_ledger_checked,
        "settlementContributionChecked": settlement_contribution_checked,
        "fabScheduleChecked": fab_schedule_checked,
        "settlementMultisiteChecked": settlement_multisite_checked,
        "implementMatrixChecked": implement_matrix_checked,
        "settlementOperationsChecked": settlement_operations_checked,
        "capIncFabPlanChecked": cap_inc_fab_plan_checked,
        "settlement004Checked": settlement_004_checked,
        "settlement005Checked": settlement_005_checked,
        "capIncFabPlanV2Checked": cap_inc_fab_plan_v2_checked,
        "settlement006Checked": settlement_006_checked,
        "workshopGanttV1Checked": workshop_gantt_v1_checked,
        "settlement007Checked": settlement_007_checked,
        "workshopCampaignBomV1Checked": workshop_campaign_bom_v1_checked,
        "equipmentCatalogChecked": equipment_catalog_checked,
        "mpgMechanicsChecked": mpg_mechanics_checked,
        "mpgSimChecked": mpg_sim_checked,
        "mpgDetailChecked": mpg_detail_checked,
        "mpgBenchChecked": mpg_bench_checked,
        "mpgElectricalChecked": mpg_electrical_checked,
        "mpgFrameChecked": mpg_frame_checked,
        "mpgLiftSyncChecked": mpg_lift_sync_checked,
        "mpgSafetyCaseChecked": mpg_safety_case_checked,
        "mpgFoundationChecked": mpg_foundation_checked,
        "mpgErectionClimateChecked": mpg_erection_climate_checked,
        "mpgDynamicsFatigueChecked": mpg_dynamics_fatigue_checked,
        "mpgHydraulicsAcousticsChecked": mpg_hydraulics_acoustics_checked,
        "mpgSpaceFrameChecked": mpg_space_frame_checked,
        "mpgDispatchQueueChecked": mpg_dispatch_queue_checked,
        "mpgFireCorrosionCarbonChecked": mpg_fire_corrosion_carbon_checked,
        "mpgVehicleErgonomicsChecked": mpg_vehicle_ergonomics_checked,
        "mpgPowerBlackoutEvChecked": mpg_power_blackout_ev_checked,
        "mpgInterlockV2Checked": mpg_interlock_v2_checked,
        "mpgInterlockReliabilityChecked": mpg_interlock_reliability_checked,
        "mpgManufacturingGatesChecked": mpg_manufacturing_gates_checked,
        "fabricationReadinessChecked": fabrication_readiness_checked,
        "explorerArtifactsChecked": explorer_artifacts_checked,
        "portfolioSummaryChecked": portfolio_summary_checked,
        "acmsCorpusChecked": acms_corpus_checked,
        "acmsStudiosChecked": acms_studios_checked,
        "ctl01TbdSizingChecked": ctl01_tbd_sizing_checked,
        "acmsHardwareAnalysesChecked": acms_hw_analyses_checked,
        "acmsHardwarePackagesChecked": acms_hardware_packages_checked,
        "acmsV2HardwarePackagesChecked": acms_v2_hardware_packages_checked,
        "acmsV2RigPackagesChecked": acms_v2_rig_packages_checked,
        "acmsV2SuiteChecked": acms_v2_suite_checked,
        "acmsV2StudioChecked": acms_v2_studio_checked,
        "bunkerMiningSuiteChecked": bunker_mining_suite_checked,
        "bunkerMiningStudioChecked": bunker_mining_studio_checked,
        "analysisTraceIdsChecked": len(analysis_model.trace_ids) if analysis_model is not None else 0,
        "extendedAnalysisTraceIdsChecked": sum(len(model.trace_ids) for model in extended_analysis_models.values()),
        "bunkerInputsChecked": 1 if bunker_model is not None else 0,
        "bunkerWorkPackagesChecked": len(bunker_registers.packages) if bunker_registers is not None else 0,
        "bunkerGatesChecked": len(bunker_registers.gates) if bunker_registers is not None else 0,
        "bunkerFleetEntriesChecked": len(bunker_registers.fleet) if bunker_registers is not None else 0,
        "bunkerCadGeometryChecked": bool(full_repository and bunker_model is not None),
        "errors": errors,
        "physicalValidationPerformed": False,
    }
