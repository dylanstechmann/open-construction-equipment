# SPDX-License-Identifier: Apache-2.0
"""Offline strict CSV/JSON integrity and cross-reference checks."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from .agriculture_support import agriculture_support_json, export_agriculture_support
from .bom import read_bom
from .bunker import (
    BunkerPlanInput, component_manifest_export, construction_energy_json,
    construction_resource_export, construction_resource_json, gate_evidence_ledger_export,
    gate_evidence_ledger_json, load_bunker_input, load_bunker_registers,
    load_bunker_site, load_multilevel_bunker_input, multilevel_construction_resource_export,
    multilevel_construction_resource_json, plan_bunker,
)
from .cad_blender import (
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
    validate_cap_inc_fab_plan_v2,
)
from .config import ConfigError, load_json, load_mission_config, load_simulation_config
from .economics import compare_pathways, economics_result_json, load_economics_input
from .engineering import LongitudinalAnalysisInput, load_analysis_input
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
from .maintenance import load_service_history, load_service_plan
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
from .physics import evaluate_physics, load_physics_input, physics_result_json
from .powertrain import compare_powertrains, load_powertrain_input, powertrain_result_json
from .resources import default_data_root, is_source_repository
from .settlement import (
    PINNED_SCENARIO_SHA256,
    build_settlement_contribution,
    canonical_json_bytes,
    load_settlement_scenario,
    validate_settlement_contribution,
)
from .settlement_003 import (
    PINNED_SCENARIO_V3_SHA256,
    build_implement_matrix,
    build_settlement_003_contribution,
    validate_implement_matrix,
)
from .settlement_004 import (
    PINNED_SCENARIO_V4_SHA256,
    build_cap_inc_fab_plan,
    build_settlement_004_contribution,
    validate_cap_inc_fab_plan,
)
from .settlement_004_contract import (
    OperationsError as OperationsV4Error,
    canonical_json_bytes as canonical_settlement_004_bytes,
    load_scenario as load_settlement_scenario_v4,
    validate_contribution as validate_operations_contribution_v4,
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
    validate_contribution as validate_operations_contribution_v5,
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
    validate_contribution as validate_operations_contribution_v6,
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
    validate_contribution as validate_operations_contribution_v7,
)
from .workshop_campaign_bom_v1 import (
    PINNED_PHASE3_S7_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S7_ENERGY_THERMAL_OVERLAY_SHA256,
    PINNED_PHASE3_S7_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S7_TASK_ASSIGNMENTS_SHA256,
    build_workshop_campaign_bom_v1,
    validate_workshop_campaign_bom_v1,
)
from .workshop_gantt_v1 import (
    PINNED_PHASE3_S6_COUNTERFACTUAL_SHA256,
    PINNED_PHASE3_S6_SITE_SUMMARY_SHA256,
    PINNED_PHASE3_S6_TASK_ASSIGNMENTS_SHA256,
    build_workshop_gantt_v1,
    validate_workshop_gantt_v1,
)
from .settlement_multisite import (
    build_settlement_multisite,
    validate_settlement_contribution_v2,
)
from .settlement_operations import (
    OperationsError,
    canonical_json_bytes as canonical_operations_bytes,
    load_scenario as load_settlement_scenario_v3,
    validate_contribution as validate_operations_contribution,
)

IGNORED_PARTS = {".git", ".venv", "venv", "builds", "__pycache__"}
_OWNER_ATTRIBUTION = re.compile(
    r"\bowner(?:[- ](?:provided|supplied|authored|approved)|\s+concept\s+target)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:not|never|without|no|false)\b[^.;\n]*$", re.IGNORECASE)


def repository_root() -> Path:
    return default_data_root()


def _files(root: Path, suffix: str) -> list[Path]:
    return sorted(path for path in root.rglob(f"*{suffix}") if not IGNORED_PARTS.intersection(path.relative_to(root).parts))


def _service_ids(root: Path) -> set[str]:
    path = root / "maintenance/ctl01/service-schedule.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["service_id"] for row in csv.DictReader(handle, strict=True)}


def validate_analysis_source_traces(root: Path, model: LongitudinalAnalysisInput) -> None:
    """Resolve every AN-LC-001A trace ID to the checked-out source registers."""

    def csv_ids(relative: str, column: str) -> set[str]:
        with (root / relative).open(newline="", encoding="utf-8") as handle:
            return {row[column] for row in csv.DictReader(handle, strict=True)}

    design_inputs = load_json(root / "hardware/ctl01/design-inputs.json")
    design_ids = {item["id"] for item in design_inputs["parameters"]}
    interface_text = (root / "hardware/ctl01/interface-control.md").read_text(encoding="utf-8")
    interface_ids = set(re.findall(r"\|\s*(IF-[A-Z]+-\d{3})\s*\|", interface_text))
    available = (
        csv_ids("hardware/ctl01/mechanical/load-case-register.csv", "load_case_id")
        | design_ids
        | csv_ids("hardware/ctl01/safety/safety-requirements.csv", "requirement_id")
        | csv_ids("hardware/ctl01/safety/hazard-register.csv", "hazard_id")
        | interface_ids
    )
    missing = set(model.trace_ids) - available
    if missing:
        raise ConfigError(f"analysis trace IDs missing from source registers: {', '.join(sorted(missing))}")
    with (root / "hardware/ctl01/mechanical/load-case-register.csv").open(newline="", encoding="utf-8") as handle:
        load_cases = {row["load_case_id"]: row for row in csv.DictReader(handle, strict=True)}
    lc001 = load_cases["LC-001"]
    if model.analysis_id not in lc001["evidence_reference"] or "partial unreviewed" not in lc001["evidence_reference"]:
        raise ConfigError("LC-001 must reference AN-LC-001A only as partial unreviewed analysis")
    if lc001["status"] != "TBD":
        raise ConfigError("LC-001 overall status must remain TBD")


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
    for line in text.splitlines():
        for match in _OWNER_ATTRIBUTION.finditer(line):
            # BUNKER-01 gate/handover records require future owner approval; they do
            # not attribute the current synthetic assumptions to the owner.
            required_future_approval = (
                match.group(0).lower() == "owner-approved"
                and ("UNRESOLVED" in line.upper() or "requirements and legal basis" in line.lower())
            )
            if not required_future_approval and not _NEGATION.search(line[:match.start()]):
                return True
    return False


def _provenance_files(root: Path) -> list[Path]:
    files = [root / name for name in ("AGENTS.md", "CHANGELOG.md", "LICENSE", "NOTICE.md", "README.md")]
    for directory in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects"):
        base = root / directory
        if base.is_dir():
            files.extend(path for path in base.rglob("*")
                         if path.is_file() and path.suffix.lower() in {".csv", ".json", ".md", ".scad"})
    return sorted(path for path in files if path.is_file())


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


def _validate_new_schema_envelopes(root: Path) -> None:
    pairs = (
        ("physics-input.schema.json", "examples/physics/synthetic-physics.json"),
        ("cad-scene.schema.json", "examples/cad/synthetic-scene.json"),
        ("powertrain-input.schema.json", "examples/powertrain/synthetic-microgrid.json"),
        ("economics-input.schema.json", "examples/economics/synthetic-pathways.json"),
        ("operating-handoff-input.schema.json", "examples/operations/synthetic-operating-handoff.json"),
    )
    for schema_name, example_name in pairs:
        schema = load_json(root / "schemas" / schema_name)
        example = load_json(root / example_name)
        if schema.get("additionalProperties") is not False:
            raise ConfigError(f"{schema_name} must reject additional properties")
        if set(schema.get("required", ())) != set(example) or set(schema.get("properties", ())) != set(example):
            raise ConfigError(f"{schema_name} top-level envelope does not match {example_name}")
    schema = load_json(root / "schemas/geohazard-rural.schema.json")
    if schema.get("additionalProperties") is not False:
        raise ConfigError("geohazard-rural.schema.json must reject additional properties")
    for example_name in ("examples/geohazard/synthetic-screen.json", "examples/geohazard/synthetic-adapt.json"):
        example = load_json(root / example_name)
        if not set(example).issubset(schema.get("properties", {})) or not set(schema.get("required", ())).issubset(example):
            raise ConfigError(f"geohazard-rural.schema.json top-level envelope does not match {example_name}")


def _validate_tracked_openscad(root: Path) -> None:
    sources = sorted((root / "hardware/ctl01/cad").glob("*.scad")) + sorted(
        (root / "projects/bunker01/cad").glob("*.scad")
    )
    if len(sources) != 4:
        raise ConfigError(f"expected four tracked OpenSCAD sources, found {len(sources)}")
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
            if text.count(opening) != text.count(closing):
                raise ConfigError(f"unbalanced OpenSCAD delimiters: {source.relative_to(root)}")


def validate_repository(root: str | Path | None = None) -> dict[str, Any]:
    explicit_root = root is not None
    root = Path(root) if explicit_root else default_data_root()
    full_repository = explicit_root or is_source_repository(root)
    errors: list[str] = []
    json_files, csv_files = _files(root, ".json"), _files(root, ".csv")
    for path in json_files:
        try:
            value = load_json(path)
            if path == root / "hardware/ctl01/design-inputs.json":
                _validate_design_inputs(value)
        except (ConfigError, ValueError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")
    for path in csv_files:
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                reader = csv.reader(handle, strict=True)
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
    try:
        load_simulation_config(root / "configs/ctl01.simulation.json")
        load_mission_config(root / "examples/missions/synthetic-yard.json")
    except ConfigError as exc:
        errors.append(f"simulation inputs: {exc}")
    analysis_model = None
    try:
        analysis_model = load_analysis_input(root / "examples/analysis/synthetic-lc001.json")
    except (ConfigError, OSError) as exc:
        errors.append(f"analysis input: {exc}")
    if full_repository and analysis_model is not None:
        try:
            validate_analysis_source_traces(root, analysis_model)
        except (ConfigError, OSError, csv.Error, KeyError) as exc:
            errors.append(f"analysis source traces: {exc}")
    bunker_model = None
    bunker_registers = None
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
        if full_repository:
            exports = {
                "bunker-construction-energy": bunker_result["constructionEnergy"],
                "bunker-component-manifest": component_manifest_export(bunker_model, bunker_registers),
                "bunker-construction-resource": construction_resources,
            }
            for name, export in exports.items():
                schema = load_json(root / "schemas" / f"{name}.schema.json")
                if schema.get("additionalProperties") is not False:
                    raise ConfigError(f"{name} schema must reject additional properties")
                if name == "bunker-construction-resource":
                    if (not set(schema.get("required", ())).issubset(export)
                            or not set(export).issubset(schema.get("properties", ()))):
                        raise ConfigError(f"{name} schema does not match the strict export envelope")
                elif (set(schema.get("required", ())) != set(export)
                      or set(schema.get("properties", ())) != set(export)):
                    raise ConfigError(f"{name} schema does not match the strict export envelope")
            resource_schema = load_json(root / "schemas/bunker-construction-resource.schema.json")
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
            ledger_schema = load_json(root / "schemas/bunker-gate-evidence-ledger.schema.json")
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
    try:
        physics_result = evaluate_physics(load_physics_input(root / "examples/physics/synthetic-physics.json"))
        physics_result_json(physics_result)
        if (physics_result.physical_validation_performed or physics_result.construction_authorized
                or physics_result.operational_release or not physics_result.unresolved_human_gate_ids):
            raise ConfigError("physics unresolved-gate/no-authorization invariant failed")
        physics_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"physics input/evaluator: {exc}")
    cad_scenes_checked = 0
    try:
        cad_scene = load_cad_scene(root / "examples/cad/synthetic-scene.json")
        generated = _validate_cad_scene_in_memory(cad_scene)
        if full_repository and generated != _validate_cad_scene_in_memory(cad_scene):
            raise ConfigError("in-memory CAD generation is not deterministic")
        cad_scenes_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError, ET.ParseError, SyntaxError) as exc:
        errors.append(f"CAD scene/generators: {exc}")
    powertrain_inputs_checked = 0
    try:
        powertrain_result = compare_powertrains(load_powertrain_input(root / "examples/powertrain/synthetic-microgrid.json"))
        powertrain_result_json(powertrain_result)
        if (powertrain_result.physical_validation_performed or powertrain_result.operational_release
                or not powertrain_result.unresolved_human_gate_ids):
            raise ConfigError("powertrain unresolved-gate/no-authorization invariant failed")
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
        geohazard_adapt_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"geohazard adapt input/evaluator: {exc}")
    economics_inputs_checked = 0
    try:
        economics_result = compare_pathways(load_economics_input(root / "examples/economics/synthetic-pathways.json"))
        economics_result_json(economics_result)
        if (economics_result.quotes_obtained or economics_result.procurement_authorized
                or economics_result.physical_validation_performed):
            raise ConfigError("economics quote/procurement/no-authorization invariant failed")
        economics_inputs_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"economics input/evaluator: {exc}")
    operating_handoff_checked = 0
    robot_interfaces_checked = 0
    try:
        oh_input = load_operating_handoff_input(root / "examples/operations/synthetic-operating-handoff.json")
        manifest_sha = canonical_component_manifest_sha256(
            root / "examples/bunker/synthetic-bunker01.json",
            root / "projects/bunker01/construction/work-breakdown.csv",
            root / "projects/bunker01/construction/quality-gates.csv",
            root / "projects/bunker01/construction/fleet-register.csv",
        )
        oh_export = build_operating_handoff(oh_input, component_manifest_sha256=manifest_sha)
        operating_handoff_json(oh_export)
        if (oh_export["construction_authorized"] or oh_export["physical_operation_authorized"]
                or oh_export["physical_validation_performed"]
                or oh_export["one_time_construction_energy_included"]
                or oh_export["privacy_boundary"]["site_identity_retained"]):
            raise ConfigError("operating handoff authorization/separation/privacy invariant failed")
        if full_repository:
            oh_schema = load_json(root / "schemas/operating-handoff.schema.json")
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
            ri_schema = load_json(root / "schemas/robot-interfaces.schema.json")
            if (ri_schema.get("additionalProperties") is not False
                    or set(ri_schema.get("required", ())) != set(ri_export)
                    or set(ri_schema.get("properties", ())) != set(ri_export)):
                raise ConfigError("robot-interfaces schema does not match the strict export envelope")
        robot_interfaces_checked = 1
    except (ConfigError, OSError, ValueError, csv.Error, KeyError) as exc:
        errors.append(f"robot interfaces export: {exc}")
    operating_cycles_checked = 0
    try:
        cycles_input = load_operating_handoff_input(root / "examples/operations/synthetic-operating-handoff.json")
        cycles_manifest_sha = canonical_component_manifest_sha256(
            root / "examples/bunker/synthetic-bunker01.json",
            root / "projects/bunker01/construction/work-breakdown.csv",
            root / "projects/bunker01/construction/quality-gates.csv",
            root / "projects/bunker01/construction/fleet-register.csv",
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
            oc_schema = load_json(root / "schemas/operating-cycles.schema.json")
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
            agriculture_schema = load_json(root / "schemas/agriculture-support.schema.json")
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
        scenario_obj, scenario_sha = load_settlement_scenario(scenario_path)
        if scenario_sha != PINNED_SCENARIO_SHA256:
            raise ConfigError(
                f"vendored settlement-001 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_SHA256}, got {scenario_sha}"
            )
        settlement_rollup, settlement_contrib = build_settlement_contribution(root, scenario_path=scenario_path)
        contrib_errors = validate_settlement_contribution(settlement_contrib, scenario_obj, scenario_sha)
        if contrib_errors:
            raise ConfigError("; ".join(contrib_errors))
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
        scenario_v2_obj, scenario_v2_sha = load_settlement_scenario_v2(scenario_v2_path)
        if scenario_v2_sha != PINNED_SCENARIO_V2_SHA256:
            raise ConfigError(
                f"vendored settlement-002 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V2_SHA256}, got {scenario_v2_sha}"
            )
        fab_sched = build_fabrication_bay_schedule(root, scenario_path=scenario_v2_path)
        fab_errors = validate_fabrication_bay_schedule(fab_sched, scenario_v2_obj, scenario_v2_sha)
        if fab_errors:
            raise ConfigError("; ".join(fab_errors))
        if fab_sched_path.read_bytes() != canonical_json_bytes(fab_sched):
            raise ConfigError("examples/settlement-002/fab-schedule.json does not match deterministic scheduler bytes")
        fab_schedule_checked = 1
        ms_rollup, ms_fab, ms_contrib = build_settlement_multisite(root, scenario_path=scenario_v2_path)
        ms_errors = validate_settlement_contribution_v2(ms_contrib, scenario_v2_obj, scenario_v2_sha)
        if ms_errors:
            raise ConfigError("; ".join(ms_errors))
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
        if canonical_json_bytes(ms_fab) != fab_sched_path.read_bytes():
            raise ConfigError("settlement-multisite fab-schedule output drifted from examples/settlement-002/fab-schedule.json")
        if contrib_v2_path.read_bytes() != canonical_json_bytes(ms_contrib):
            raise ConfigError("examples/settlement-002/contribution.json does not match deterministic emitter bytes")
        settlement_multisite_checked = 1
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-002 multisite/fab-schedule: {exc}")
    implement_matrix_checked = 0
    settlement_operations_checked = 0
    try:
        scenario_v3_path = root / "examples/settlement-003/scenario.json"
        implement_matrix_path = root / "examples/settlement-003/implement-matrix.json"
        ops_contrib_path = root / "examples/settlement-003/operations-contribution.json"
        scenario_v3_obj, scenario_v3_sha = load_settlement_scenario_v3(scenario_v3_path)
        if scenario_v3_sha != PINNED_SCENARIO_V3_SHA256:
            raise ConfigError(
                f"vendored settlement-003 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V3_SHA256}, got {scenario_v3_sha}"
            )
        implement_matrix_doc = build_implement_matrix(root, scenario_path=scenario_v3_path)
        matrix_errors = validate_implement_matrix(
            implement_matrix_doc, scenario_v3_obj, scenario_v3_sha, repo_root=root,
        )
        if matrix_errors:
            raise ConfigError("; ".join(matrix_errors))
        if implement_matrix_path.read_bytes() != canonical_operations_bytes(implement_matrix_doc):
            raise ConfigError("examples/settlement-003/implement-matrix.json does not match deterministic emitter bytes")
        implement_matrix_checked = 1
        s3_matrix, s3_contrib = build_settlement_003_contribution(root, scenario_path=scenario_v3_path)
        s3_errors = validate_operations_contribution(s3_contrib, scenario_v3_obj, scenario_v3_sha, repo_root=root)
        if s3_errors:
            raise ConfigError("; ".join(s3_errors))
        if canonical_operations_bytes(s3_matrix) != implement_matrix_path.read_bytes():
            raise ConfigError("emit-settlement-003 implement-matrix output drifted from examples/settlement-003/implement-matrix.json")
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
        scenario_v4_obj, scenario_v4_sha = load_settlement_scenario_v4(scenario_v4_path)
        if scenario_v4_sha != PINNED_SCENARIO_V4_SHA256:
            raise ConfigError(
                f"vendored settlement-004 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V4_SHA256}, got {scenario_v4_sha}"
            )
        cap_inc_plan_doc = build_cap_inc_fab_plan(root, scenario_path=scenario_v4_path)
        plan_errors = validate_cap_inc_fab_plan(cap_inc_plan_doc, scenario_v4_obj, scenario_v4_sha)
        if plan_errors:
            raise ConfigError("; ".join(plan_errors))
        if cap_inc_plan_path.read_bytes() != canonical_settlement_004_bytes(cap_inc_plan_doc):
            raise ConfigError("examples/settlement-004/cap-inc-fab-plan.json does not match deterministic emitter bytes")
        cap_inc_fab_plan_checked = 1
        s4_plan, s4_contrib = build_settlement_004_contribution(root, scenario_path=scenario_v4_path)
        s4_errors = validate_operations_contribution_v4(s4_contrib, scenario_v4_obj, scenario_v4_sha, repo_root=root)
        if s4_errors:
            raise ConfigError("; ".join(s4_errors))
        if canonical_settlement_004_bytes(s4_plan) != cap_inc_plan_path.read_bytes():
            raise ConfigError("emit-settlement-004 cap-inc-fab-plan output drifted from examples/settlement-004/cap-inc-fab-plan.json")
        if ops_v4_contrib_path.read_bytes() != canonical_settlement_004_bytes(s4_contrib):
            raise ConfigError("examples/settlement-004/operations-contribution.json does not match deterministic emitter bytes")
        settlement_004_checked = 1
    except (ConfigError, OperationsV4Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-004 operations/cap-inc-fab-plan: {exc}")
    settlement_005_checked = 0
    try:
        scenario_v5_path = root / "examples/settlement-005/scenario.json"
        ops_v5_contrib_path = root / "examples/settlement-005/operations-contribution.json"
        scenario_v5_obj, scenario_v5_sha = load_settlement_scenario_v5(scenario_v5_path)
        if scenario_v5_sha != PINNED_SCENARIO_V5_SHA256:
            raise ConfigError(
                f"vendored settlement-005 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V5_SHA256}, got {scenario_v5_sha}"
            )
        s5_contrib = build_settlement_005_contribution(root, scenario_path=scenario_v5_path)
        s5_errors = validate_operations_contribution_v5(
            s5_contrib, scenario_v5_obj, scenario_v5_sha, repo_root=root, raise_on_error=False
        )
        if s5_errors:
            raise ConfigError("; ".join(s5_errors))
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
        scenario_v5_obj, scenario_v5_sha = load_settlement_scenario_v5(scenario_v5_path)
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
        v2_errors = validate_cap_inc_fab_plan_v2(cap_inc_v2_doc, scenario_v5_obj, scenario_v5_sha)
        if v2_errors:
            raise ConfigError("; ".join(v2_errors))
        if cap_inc_v2_path.read_bytes() != canonical_settlement_005_bytes(cap_inc_v2_doc):
            raise ConfigError(
                "examples/settlement-005/cap-inc-fab-plan-v2.json does not match deterministic emitter bytes"
            )
        cap_inc_fab_plan_v2_checked = 1
    except (ConfigError, OperationsV5Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-005 cap-inc-fab-plan-v2: {exc}")
    settlement_006_checked = 0
    try:
        scenario_v6_path = root / "examples/settlement-006/scenario.json"
        ops_v6_contrib_path = root / "examples/settlement-006/operations-contribution.json"
        scenario_v6_obj, scenario_v6_sha = load_settlement_scenario_v6(scenario_v6_path)
        if scenario_v6_sha != PINNED_SCENARIO_V6_SHA256:
            raise ConfigError(
                f"vendored settlement-006 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V6_SHA256}, got {scenario_v6_sha}"
            )
        s6_contrib = build_settlement_006_contribution(root, scenario_path=scenario_v6_path)
        s6_errors = validate_operations_contribution_v6(
            s6_contrib, scenario_v6_obj, scenario_v6_sha, repo_root=root, raise_on_error=False
        )
        if s6_errors:
            raise ConfigError("; ".join(s6_errors))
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
        scenario_v6_obj, scenario_v6_sha = load_settlement_scenario_v6(scenario_v6_path)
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
        gantt_errors = validate_workshop_gantt_v1(gantt_v1_doc, scenario_v6_obj, scenario_v6_sha)
        if gantt_errors:
            raise ConfigError("; ".join(gantt_errors))
        if gantt_v1_path.read_bytes() != canonical_settlement_006_bytes(gantt_v1_doc):
            raise ConfigError(
                "examples/settlement-006/workshop-gantt-and-power-profile.json does not match deterministic emitter bytes"
            )
        workshop_gantt_v1_checked = 1
    except (ConfigError, OperationsV6Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-006 workshop-gantt-v1: {exc}")
    settlement_007_checked = 0
    try:
        scenario_v7_path = root / "examples/settlement-007/scenario.json"
        ops_v7_contrib_path = root / "examples/settlement-007/operations-contribution.json"
        scenario_v7_obj, scenario_v7_sha = load_settlement_scenario_v7(scenario_v7_path)
        if scenario_v7_sha != PINNED_SCENARIO_V7_SHA256:
            raise ConfigError(
                f"vendored settlement-007 scenario SHA-256 mismatch: expected {PINNED_SCENARIO_V7_SHA256}, got {scenario_v7_sha}"
            )
        s7_contrib = build_settlement_007_contribution(root, scenario_path=scenario_v7_path)
        s7_errors = validate_operations_contribution_v7(
            s7_contrib, scenario_v7_obj, scenario_v7_sha, repo_root=root, raise_on_error=False
        )
        if s7_errors:
            raise ConfigError("; ".join(s7_errors))
        if ops_v7_contrib_path.read_bytes() != canonical_settlement_007_bytes(s7_contrib):
            raise ConfigError("examples/settlement-007/operations-contribution.json does not match deterministic emitter bytes")
        settlement_007_checked = 1
    except (ConfigError, OperationsV7Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-007 operations contribution: {exc}")
    workshop_campaign_bom_v1_checked = 0
    try:
        scenario_v7_path = root / "examples/settlement-007/scenario.json"
        ta_v7_path = root / "examples/settlement-007/hub/task-assignments.csv"
        ss_v7_path = root / "examples/settlement-007/hub/site-summary.csv"
        cf_v7_path = root / "examples/settlement-007/hub/counterfactual-cap-inc.csv"
        ov_v7_path = root / "examples/settlement-007/hub/energy-thermal-overlay.csv"
        wcb_v1_path = root / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json"
        scenario_v7_obj, scenario_v7_sha = load_settlement_scenario_v7(scenario_v7_path)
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
        wcb_errors = validate_workshop_campaign_bom_v1(wcb_v1_doc, scenario_v7_obj, scenario_v7_sha)
        if wcb_errors:
            raise ConfigError("; ".join(wcb_errors))
        if wcb_v1_path.read_bytes() != canonical_settlement_007_bytes(wcb_v1_doc):
            raise ConfigError(
                "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json does not match deterministic emitter bytes"
            )
        workshop_campaign_bom_v1_checked = 1
    except (ConfigError, OperationsV7Error, OSError, ValueError, OverflowError) as exc:
        errors.append(f"settlement-007 workshop-campaign-bom-v1: {exc}")
    fabrication_readiness_checked = 0
    if full_repository:
        try:
            _validate_new_schema_envelopes(root)
            _validate_tracked_openscad(root)
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"new schemas/examples/tracked OpenSCAD: {exc}")
        try:
            readiness_path = root / "examples/fabrication-readiness/readiness.json"
            expected_readiness = build_fabrication_readiness(root)
            if not readiness_path.is_file():
                raise ConfigError("examples/fabrication-readiness/readiness.json is missing")
            committed_readiness = load_json(readiness_path)
            readiness_errors = validate_fabrication_readiness(committed_readiness, root)
            if readiness_errors:
                raise ConfigError("; ".join(readiness_errors))
            if readiness_path.read_bytes() != canonical_readiness_bytes(expected_readiness):
                raise ConfigError(
                    "examples/fabrication-readiness/readiness.json does not match deterministic readiness output"
                )
            fabrication_readiness_checked = 1
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"fabrication readiness: {exc}")
    try:
        read_bom(root / "hardware/ctl01/bom/ctl01-bom.csv")
    except ConfigError as exc:
        errors.append(f"BOM: {exc}")
    if full_repository:
        for path in _provenance_files(root):
            try:
                if _false_owner_attribution(path.read_text(encoding="utf-8")):
                    errors.append(f"{path.relative_to(root)}: false owner-supplied/provided attribution remains")
            except OSError as exc:
                errors.append(f"{path.relative_to(root)}: {exc}")
        license_path = root / "LICENSE"
        try:
            if re.search(r"no\s+software\s+package\s+is\s+included", license_path.read_text(encoding="utf-8"), re.IGNORECASE):
                errors.append("LICENSE: stale no-software-package statement remains")
        except OSError as exc:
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
        "analysisInputsChecked": 1 if analysis_model is not None else 0,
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
        "fabricationReadinessChecked": fabrication_readiness_checked,
        "analysisTraceIdsChecked": len(analysis_model.trace_ids) if analysis_model is not None else 0,
        "bunkerInputsChecked": 1 if bunker_model is not None else 0,
        "bunkerWorkPackagesChecked": len(bunker_registers.packages) if bunker_registers is not None else 0,
        "bunkerGatesChecked": len(bunker_registers.gates) if bunker_registers is not None else 0,
        "bunkerFleetEntriesChecked": len(bunker_registers.fleet) if bunker_registers is not None else 0,
        "bunkerCadGeometryChecked": bool(full_repository and bunker_model is not None),
        "errors": errors,
        "physicalValidationPerformed": False,
    }
