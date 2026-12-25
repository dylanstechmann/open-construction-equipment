# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib R0/R1 concept and Wavefront mesh fabrication readiness auditor.

No external CAD, Blender, OpenSCAD, FreeCAD, MuJoCo, or slicer binary is invoked
here. All audited assets are full-scale conceptual designs or synthetic scenes
capped at R0/R1 (`non_printable_full_scale_concept`, `slicing_applicable=false`),
mapped to unmet G0-G7 lifecycle gates and unresolved BG-001..BG-015 bunker gates.
"""

from __future__ import annotations

import ast
from collections import Counter, deque
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

from .acms_hardware import ACMS_HARDWARE_PACKAGES, AcmsHardwarePackageSpec
from .acms_v2_physics import (
    ACMS_V2_HARDWARE_PACKAGES,
    ACMS_V2_RIG_BENCH_PACKAGES,
    AcmsV2HardwarePackageSpec,
)
from .bunker import load_bunker_registers
from .cad_blender import export_wavefront, load_cad_scene
from .config import ConfigError
from .equipment_catalog import CATALOG_DATABASE_REL, export_showroom_wavefront, load_equipment_database

FABRICATION_READINESS_SCHEMA = "open-construction-equipment/fabrication-readiness/1"
SCHEMA_VERSION = "1.0.0"
STATUS_ID = "CONCEPT_ONLY_NOT_FOR_FABRICATION"
GENERATED_BY_COMMAND = (
    "PYTHONPATH=src python3 -B -m open_construction_equipment fab-readiness "
    "--out examples/fabrication-readiness/readiness.json"
)

READINESS_SCALE = ("R0", "R1", "R2", "R3", "R4", "R5")
AUTOMATED_TOOL_CEILING = "R2"
CONCEPT_CAP_CEILING = "R1"
OWNER_RELEASE_LEVEL = "R5"
NON_PRINTABLE_PRINTABILITY = "non_printable_full_scale_concept"
REFERENCE_PRINT_BED_MM = (220.0, 220.0, 250.0)

CTL01_CONCEPT_SCAD = "hardware/ctl01/cad/ctl01_concept.scad"
CTL01_PARAMETERS_SCAD = "hardware/ctl01/cad/parameters.scad"
BUNKER01_CONCEPT_SCAD = "projects/bunker01/cad/bunker01_concept.scad"
BUNKER01_PARAMETERS_SCAD = "projects/bunker01/cad/parameters.scad"
MPG01_CONCEPT_SCAD = "hardware/mpg01/cad/mpg01_concept.scad"
MPG01_PARAMETERS_SCAD = "hardware/mpg01/cad/parameters.scad"
MPG01_SUBASSEMBLIES_SCAD = "hardware/mpg01/cad/subassemblies.scad"
@dataclass(frozen=True)
class Wave32CadPackageSpec:
    asset_id: str
    equipment_id: str
    scad_concept_rel: str
    scad_params_rel: str
    envelope_m: tuple[float, float, float]
    required_scad_scalars: tuple[str, ...]
    kinematic_scad_fracs: tuple[str, ...] = ()


WAVE32_CAD_PACKAGES: tuple[Wave32CadPackageSpec, ...] = (
    Wave32CadPackageSpec(
        asset_id="oce_exc_deep01_concept",
        equipment_id="OCE-EXC-DEEP-01",
        scad_concept_rel="hardware/oce-exc-deep01/cad/oce_exc_deep01_concept.scad",
        scad_params_rel="hardware/oce-exc-deep01/cad/parameters.scad",
        envelope_m=(6.22, 2.30, 2.75),
        required_scad_scalars=(
            "overall_length_mm",
            "overall_width_mm",
            "overall_height_mm",
            "max_dig_depth_mm",
            "max_ground_reach_mm",
            "lfp_bay_length_mm",
        ),
        kinematic_scad_fracs=("boom_lift_frac",),
    ),
    Wave32CadPackageSpec(
        asset_id="oce_quarry_plant01_concept",
        equipment_id="OCE-QUARRY-PLANT-01",
        scad_concept_rel="hardware/oce-quarry-plant01/cad/oce_quarry_plant01_concept.scad",
        scad_params_rel="hardware/oce-quarry-plant01/cad/parameters.scad",
        envelope_m=(33.20, 2.40, 3.40),
        required_scad_scalars=(
            "overall_length_mm",
            "overall_width_mm",
            "overall_height_mm",
            "jaw_length_mm",
            "sec_length_mm",
            "screen_length_mm",
        ),
    ),
    Wave32CadPackageSpec(
        asset_id="oce_mine_underground01_concept",
        equipment_id="OCE-MINE-UNDERGROUND-01",
        scad_concept_rel="hardware/oce-mine-underground01/cad/oce_mine_underground01_concept.scad",
        scad_params_rel="hardware/oce-mine-underground01/cad/parameters.scad",
        envelope_m=(6.90, 6.90, 2.20),
        required_scad_scalars=(
            "overall_length_mm",
            "overall_width_mm",
            "overall_height_mm",
            "jumbo_length_mm",
            "lhd_length_mm",
            "vent_fan_dia_mm",
        ),
    ),
    Wave32CadPackageSpec(
        asset_id="bunker_multiscale_concept",
        equipment_id="BUNKER-MULTISCALE-01",
        scad_concept_rel="hardware/bunker-multiscale/cad/bunker_multiscale_concept.scad",
        scad_params_rel="hardware/bunker-multiscale/cad/parameters.scad",
        envelope_m=(35.40, 25.40, 5.24),
        required_scad_scalars=(
            "overall_length_mm",
            "overall_width_mm",
            "overall_height_mm",
            "mini_internal_l_mm",
            "medium_internal_l_mm",
            "mansion1_internal_l_mm",
            "outer_gallery_w_mm",
        ),
    ),
)

REQUIRED_SCAD_FILES = (
    CTL01_CONCEPT_SCAD,
    CTL01_PARAMETERS_SCAD,
    BUNKER01_CONCEPT_SCAD,
    BUNKER01_PARAMETERS_SCAD,
    MPG01_CONCEPT_SCAD,
    MPG01_PARAMETERS_SCAD,
    MPG01_SUBASSEMBLIES_SCAD,
    *(rel for spec in ACMS_HARDWARE_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    *(rel for spec in ACMS_V2_HARDWARE_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    *(rel for spec in ACMS_V2_RIG_BENCH_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    *(rel for spec in WAVE32_CAD_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
)

CAD_SCENE_PATH = "examples/cad/synthetic-scene.json"
EQUIPMENT_DB_PATH = CATALOG_DATABASE_REL
WORK_BREAKDOWN_PATH = "projects/bunker01/construction/work-breakdown.csv"
QUALITY_GATES_PATH = "projects/bunker01/construction/quality-gates.csv"
FLEET_REGISTER_PATH = "projects/bunker01/construction/fleet-register.csv"

EXPECTED_ASSET_IDS = (
    "ctl01_concept",
    "bunker01_concept",
    "mpg01_concept",
    *(spec.asset_id for spec in ACMS_HARDWARE_PACKAGES),
    *(spec.asset_id for spec in ACMS_V2_HARDWARE_PACKAGES),
    *(spec.asset_id for spec in ACMS_V2_RIG_BENCH_PACKAGES),
    *(spec.asset_id for spec in WAVE32_CAD_PACKAGES),
    "cad_scene_obj",
    "showroom_obj",
)
EXPECTED_ASSET_MAX_LEVELS = {
    "ctl01_concept": "R0",
    "bunker01_concept": "R0",
    "mpg01_concept": "R0",
    **{spec.asset_id: "R0" for spec in ACMS_HARDWARE_PACKAGES},
    **{spec.asset_id: "R0" for spec in ACMS_V2_HARDWARE_PACKAGES},
    **{spec.asset_id: "R0" for spec in ACMS_V2_RIG_BENCH_PACKAGES},
    **{spec.asset_id: "R0" for spec in WAVE32_CAD_PACKAGES},
    "cad_scene_obj": "R1",
    "showroom_obj": "R1",
}

LIFECYCLE_GATES: tuple[tuple[str, str, str], ...] = (
    ("G0", "concept baseline", "Calculations, requirements and simulation only"),
    ("G1", "engineering definition", "Procure controlled bench/prototype items; no assembly authorization"),
    ("G2", "component/bench", "Controlled component tests by qualified staff"),
    ("G3", "prototype manufacture", "Build identified unit under released instructions"),
    ("G4", "restricted commissioning", "Energize/commission per a specific approved sequence"),
    ("G5", "manual operational validation", "Approved unoccupied/restricted then occupied manual tests as separately legal and safe"),
    ("G6", "research autonomy bench/simulation", "Software-in-loop/hardware-in-loop without hazardous motion"),
    ("G7", "physical autonomy trial", "Only a specifically bounded test configuration"),
)
BG_GATE_IDS = tuple(f"BG-{number:03d}" for number in range(1, 16))

REQUIRED_TOP_LEVEL_KEYS = frozenset(
    {
        "schema",
        "schema_version",
        "generated_by",
        "status",
        "simulation_only",
        "synthetic",
        "external_tool_execution_performed",
        "physical_validation_performed",
        "fabrication_release",
        "construction_authorized",
        "construction_blocked",
        "non_habitable",
        "readiness_scale",
        "highest_concept_readiness_level",
        "assets",
        "lifecycle_gates",
        "bunker_human_gates",
        "source_pins",
        "notice",
    }
)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_readiness_bytes(report: dict[str, Any]) -> bytes:
    """Encode a readiness report as canonical UTF-8 LF JSON with sorted keys."""
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    return text.encode("utf-8")


def canonical_readiness_json(report: dict[str, Any]) -> str:
    """Return canonical UTF-8 LF JSON text for a readiness report."""
    return canonical_readiness_bytes(report).decode("utf-8")


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _read_text_and_pin(path: Path, label: str) -> tuple[str, str, int]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read {label}: {exc}") from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{label} must be valid UTF-8: {exc}") from exc
    return text, _sha256_bytes(raw), len(raw)


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


def write_fabrication_readiness(report: dict[str, Any], out_path: str | Path) -> Path:
    """Write canonical UTF-8 LF fabrication-readiness/1 JSON safely to out_path."""
    target = Path(out_path)
    _check_safe_output_path(target)
    payload = canonical_readiness_bytes(report)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def _require_source_checkout(root: Path) -> None:
    missing = [rel for rel in REQUIRED_SCAD_FILES if not (root / rel).is_file()]
    if missing:
        raise ConfigError(
            "source checkout .scad CAD files are required (CERN-OHL-S-2.0 sources are not included "
            f"in the Apache-2.0 wheel); missing under {root}: {', '.join(missing)}"
        )


def _delimiters_balanced(text: str) -> bool:
    return all(text.count(opening) == text.count(closing) for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")))


def _strip_scad_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//[^\n]*", "", text)
    return text


_SCAD_AST_MAX_DEPTH = 64


def _eval_scad_ast(
    node: ast.AST,
    env: dict[str, Any],
    label: str,
    *,
    depth: int = 0,
) -> float | bool | list[float]:
    if depth > _SCAD_AST_MAX_DEPTH:
        raise ConfigError(f"{label}: OpenSCAD parameter expression exceeds maximum AST depth ({_SCAD_AST_MAX_DEPTH})")
    if isinstance(node, ast.Expression):
        return _eval_scad_ast(node.body, env, label, depth=depth + 1)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return node.value
        if not isinstance(node.value, (int, float)):
            raise ConfigError(f"{label}: unsupported non-numeric constant in OpenSCAD parameters")
        try:
            value = float(node.value)
        except OverflowError as exc:
            raise ConfigError(f"{label}: numeric overflow in OpenSCAD parameters") from exc
        if not math.isfinite(value):
            raise ConfigError(f"{label}: non-finite constant in OpenSCAD parameters")
        return value
    if isinstance(node, ast.Name):
        if node.id == "true":
            return True
        if node.id == "false":
            return False
        if node.id not in env:
            raise ConfigError(f"{label}: undefined OpenSCAD parameter {node.id!r}")
        return env[node.id]
    if isinstance(node, ast.List):
        items: list[float] = []
        for elem in node.elts:
            evaluated = _eval_scad_ast(elem, env, label, depth=depth + 1)
            if isinstance(evaluated, (list, bool)):
                raise ConfigError(f"{label}: nested lists or booleans in lists are unsupported in OpenSCAD parameters")
            items.append(evaluated)
        return items
    if isinstance(node, ast.UnaryOp):
        operand = _eval_scad_ast(node.operand, env, label, depth=depth + 1)
        if isinstance(operand, (list, bool)):
            raise ConfigError(f"{label}: unary operator on list or boolean is unsupported")
        if isinstance(node.op, ast.UAdd):
            return operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise ConfigError(f"{label}: unsupported unary operator")
    if isinstance(node, ast.BinOp):
        left = _eval_scad_ast(node.left, env, label, depth=depth + 1)
        right = _eval_scad_ast(node.right, env, label, depth=depth + 1)
        if isinstance(left, (list, bool)) or isinstance(right, (list, bool)):
            raise ConfigError(f"{label}: arithmetic on lists or booleans is unsupported")
        if isinstance(node.op, ast.Add):
            result = left + right
        elif isinstance(node.op, ast.Sub):
            result = left - right
        elif isinstance(node.op, ast.Mult):
            result = left * right
        elif isinstance(node.op, ast.Div):
            if right == 0.0:
                raise ConfigError(f"{label}: division by zero in OpenSCAD parameters")
            result = left / right
        else:
            raise ConfigError(f"{label}: unsupported binary operator")
        if not math.isfinite(result):
            raise ConfigError(f"{label}: arithmetic overflow in OpenSCAD parameters")
        return result
    raise ConfigError(f"{label}: unsupported OpenSCAD expression syntax")


def _parse_scad_parameters(text: str, label: str) -> dict[str, float | bool | list[float]]:
    cleaned = _strip_scad_comments(text)
    env: dict[str, float | bool | list[float]] = {}
    for statement in cleaned.split(";"):
        stmt = statement.strip()
        if not stmt:
            continue
        match = re.fullmatch(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(.+)", stmt, flags=re.DOTALL)
        if match is None:
            raise ConfigError(f"{label}: unexpected OpenSCAD parameter statement {stmt!r}")
        name, expr_src = match.group(1), match.group(2).strip()
        try:
            tree = ast.parse(expr_src, mode="eval")
        except (SyntaxError, RecursionError, ValueError) as exc:
            raise ConfigError(f"{label}: cannot parse parameter {name}: {exc}") from exc
        env[name] = _eval_scad_ast(tree, env, f"{label}:{name}")
    return env


def _exceeds_reference_bed(dims_mm: tuple[float, float, float]) -> bool:
    return any(dim > bed for dim, bed in zip(sorted(dims_mm), sorted(REFERENCE_PRINT_BED_MM)))


def _audit_scad_asset(
    root: Path,
    concept_rel: str,
    params_rel: str,
    required_concept_markers: tuple[str, ...],
    required_param_markers: tuple[str, ...],
    required_scalars: tuple[str, ...],
) -> tuple[str, int, str, int, dict[str, float | list[float]]]:
    from .acms_io import resolve_confined_file

    concept_path = resolve_confined_file(root, concept_rel, missing_ok=False)
    params_path = resolve_confined_file(root, params_rel, missing_ok=False)
    assert concept_path is not None and params_path is not None
    concept_text, concept_sha, concept_size = _read_text_and_pin(concept_path, concept_rel)
    params_text, params_sha, params_size = _read_text_and_pin(params_path, params_rel)

    if not _delimiters_balanced(concept_text):
        raise ConfigError(f"unbalanced OpenSCAD delimiters in {concept_rel}")
    if not _delimiters_balanced(params_text):
        raise ConfigError(f"unbalanced OpenSCAD delimiters in {params_rel}")

    if "SPDX-License-Identifier: CERN-OHL-S-2.0" not in concept_text:
        raise ConfigError(f"{concept_rel} missing CERN-OHL-S-2.0 SPDX header")
    if "SPDX-License-Identifier: CERN-OHL-S-2.0" not in params_text:
        raise ConfigError(f"{params_rel} missing CERN-OHL-S-2.0 SPDX header")
    if "include <parameters.scad>" not in concept_text:
        raise ConfigError(f"{concept_rel} missing include <parameters.scad>")

    for marker in required_concept_markers:
        if marker not in concept_text:
            raise ConfigError(f"{concept_rel} missing required concept disclaimer {marker!r}")
    for marker in required_param_markers:
        if marker not in params_text:
            raise ConfigError(f"{params_rel} missing required concept disclaimer {marker!r}")

    params = _parse_scad_parameters(params_text, params_rel)
    for key in required_scalars:
        value = params.get(key)
        if isinstance(value, bool) or not isinstance(value, float) or value <= 0.0:
            raise ConfigError(f"{params_rel}: {key} must be a positive number")
    return concept_sha, concept_size, params_sha, params_size, params


def _build_ctl01_asset(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    required_scalars = (
        "machine_width",
        "track_length",
        "track_width",
        "track_height",
        "frame_length",
        "frame_width",
        "frame_height",
        "frame_bottom",
        "operator_zone_base",
        "operator_zone_height",
        "roof_height",
        "quick_attach_thickness",
        "bucket_width",
        "bucket_depth",
        "bucket_height",
        "visual_detail",
    )
    concept_sha, concept_size, params_sha, params_size, params = _audit_scad_asset(
        root,
        CTL01_CONCEPT_SCAD,
        CTL01_PARAMETERS_SCAD,
        ("NOT fabrication CAD",),
        ("NOT fabrication dimensions",),
        required_scalars,
    )
    arm_front = params.get("arm_front")
    if not isinstance(arm_front, list) or len(arm_front) != 3:
        raise ConfigError(f"{CTL01_PARAMETERS_SCAD}: arm_front must be a 3-element vector")

    machine_width = round(float(params["machine_width"]), 6)
    length_mm = round(
        float(arm_front[0])
        + float(params["quick_attach_thickness"]) * 0.25
        + float(params["bucket_depth"])
        - (-float(params["track_length"]) / 2.0),
        6,
    )
    height_mm = round(
        float(params["operator_zone_base"])
        + float(params["operator_zone_height"])
        + float(params["roof_height"]),
        6,
    )
    exceeds_bed = _exceeds_reference_bed((length_mm, machine_width, height_mm))
    if not exceeds_bed:
        raise ConfigError("CTL-01 concept envelope unexpectedly fits reference print bed")

    asset = {
        "asset_id": "ctl01_concept",
        "title": "OCE-CTL-01 concept OpenSCAD envelope",
        "readiness_level": "R0",
        "max_allowed_readiness_level": "R0",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CERN-OHL-S-2.0",
        "source_files": [CTL01_CONCEPT_SCAD, CTL01_PARAMETERS_SCAD],
        "source_sha256": {
            CTL01_CONCEPT_SCAD: concept_sha,
            CTL01_PARAMETERS_SCAD: params_sha,
        },
        "static_checks": {
            "spdx_cern_ohl_s_2_0": True,
            "concept_disclaimer_present": True,
            "delimiters_balanced": True,
            "includes_parameters_scad": True,
            "external_openscad_executed": False,
        },
        "units": "mm",
        "parameters_mm": {
            key: round(float(params[key]), 6)
            for key in (
                "machine_width",
                "track_length",
                "track_width",
                "track_height",
                "frame_length",
                "frame_width",
                "frame_height",
                "bucket_width",
                "bucket_depth",
                "bucket_height",
                "visual_detail",
            )
        },
        "envelope_mm": {
            "machine_width": machine_width,
            "length_mm": length_mm,
            "width_mm": machine_width,
            "height_mm": height_mm,
            "exceeds_reference_bed_mm": exceeds_bed,
            "reference_bed_mm": {
                "x_mm": REFERENCE_PRINT_BED_MM[0],
                "y_mm": REFERENCE_PRINT_BED_MM[1],
                "z_mm": REFERENCE_PRINT_BED_MM[2],
            },
        },
        "mesh_verified": False,
        "blocked_by_gates": [gate_id for gate_id, _, _ in LIFECYCLE_GATES],
        "notes": (
            f"OpenSCAD concept envelope only (external OpenSCAD binary not invoked); "
            f"full-scale {machine_width:g} mm machine_width concept ({length_mm:g}x{machine_width:g}x{height_mm:g} mm) "
            "exceeds 220x220x250 mm desktop bed and is non-printable."
        ),
    }
    pins = {
        CTL01_CONCEPT_SCAD: {"sha256": concept_sha, "size_bytes": concept_size, "license": "CERN-OHL-S-2.0"},
        CTL01_PARAMETERS_SCAD: {"sha256": params_sha, "size_bytes": params_size, "license": "CERN-OHL-S-2.0"},
    }
    return asset, pins


def _build_bunker01_asset(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    required_scalars = (
        "internal_length",
        "internal_width",
        "internal_height",
        "wall_thickness",
        "floor_thickness",
        "roof_thickness",
        "working_space",
        "drainage_layer",
        "roof_cover",
        "entrance_opening_width",
        "entrance_opening_height",
        "vent_path_radius",
        "visual_detail",
    )
    concept_sha, concept_size, params_sha, params_size, params = _audit_scad_asset(
        root,
        BUNKER01_CONCEPT_SCAD,
        BUNKER01_PARAMETERS_SCAD,
        ("NOT FOR CONSTRUCTION",),
        ("NOT FOR CONSTRUCTION",),
        required_scalars,
    )

    internal_length = round(float(params["internal_length"]), 6)
    internal_width = round(float(params["internal_width"]), 6)
    internal_height = round(float(params["internal_height"]), 6)
    outer_length = round(internal_length + 2.0 * float(params["wall_thickness"]), 6)
    outer_width = round(internal_width + 2.0 * float(params["wall_thickness"]), 6)
    outer_height = round(
        float(params["floor_thickness"]) + internal_height + float(params["roof_thickness"]),
        6,
    )
    excavation_length = round(outer_length + 2.0 * float(params["working_space"]), 6)
    excavation_width = round(outer_width + 2.0 * float(params["working_space"]), 6)
    excavation_depth = round(
        float(params["drainage_layer"]) + outer_height + float(params["roof_cover"]),
        6,
    )
    exceeds_bed = _exceeds_reference_bed((outer_length, outer_width, outer_height))
    if not exceeds_bed:
        raise ConfigError("BUNKER-01 concept envelope unexpectedly fits reference print bed")

    asset = {
        "asset_id": "bunker01_concept",
        "title": "BUNKER-01 concept OpenSCAD non-habitable utility enclosure",
        "readiness_level": "R0",
        "max_allowed_readiness_level": "R0",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CERN-OHL-S-2.0",
        "source_files": [BUNKER01_CONCEPT_SCAD, BUNKER01_PARAMETERS_SCAD],
        "source_sha256": {
            BUNKER01_CONCEPT_SCAD: concept_sha,
            BUNKER01_PARAMETERS_SCAD: params_sha,
        },
        "static_checks": {
            "spdx_cern_ohl_s_2_0": True,
            "concept_disclaimer_present": True,
            "delimiters_balanced": True,
            "includes_parameters_scad": True,
            "external_openscad_executed": False,
        },
        "units": "mm",
        "internal_dimensions_mm": {
            "internal_length": internal_length,
            "internal_width": internal_width,
            "internal_height": internal_height,
        },
        "outer_dimensions_mm": {
            "outer_length": outer_length,
            "outer_width": outer_width,
            "outer_height": outer_height,
        },
        "excavation_envelope_mm": {
            "excavation_length": excavation_length,
            "excavation_width": excavation_width,
            "excavation_depth": excavation_depth,
        },
        "parameters_mm": {
            key: round(float(params[key]), 6)
            for key in required_scalars
        },
        "envelope_mm": {
            "length_mm": outer_length,
            "width_mm": outer_width,
            "height_mm": outer_height,
            "exceeds_reference_bed_mm": exceeds_bed,
            "reference_bed_mm": {
                "x_mm": REFERENCE_PRINT_BED_MM[0],
                "y_mm": REFERENCE_PRINT_BED_MM[1],
                "z_mm": REFERENCE_PRINT_BED_MM[2],
            },
        },
        "mesh_verified": False,
        "blocked_by_gates": [gate_id for gate_id, _, _ in LIFECYCLE_GATES],
        "blocked_by_bunker_gates": list(BG_GATE_IDS),
        "notes": (
            f"OpenSCAD concept enclosure only (external OpenSCAD binary not invoked); "
            f"{internal_length:g}x{internal_width:g}x{internal_height:g} mm internal dimensions "
            f"({outer_length:g}x{outer_width:g}x{outer_height:g} mm outer) exceed 220x220x250 mm desktop bed, "
            "non-printable, non-habitable, and BG-001..BG-015 remain UNRESOLVED."
        ),
    }
    pins = {
        BUNKER01_CONCEPT_SCAD: {"sha256": concept_sha, "size_bytes": concept_size, "license": "CERN-OHL-S-2.0"},
        BUNKER01_PARAMETERS_SCAD: {"sha256": params_sha, "size_bytes": params_size, "license": "CERN-OHL-S-2.0"},
    }
    return asset, pins


def _build_mpg01_asset(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    required_scalars = (
        "bay_count",
        "level_count",
        "bay_pitch",
        "frame_depth",
        "column_y_half",
        "total_height",
        "tier_height",
        "overhead_beam_height",
        "column_size",
        "baseplate_size",
        "baseplate_thick",
        "pallet_width",
        "pallet_length",
        "pallet_thick",
        "cylinder_outer_d",
        "cylinder_rod_d",
        "cylinder_barrel_h",
        "hpu_width",
        "hpu_depth",
        "hpu_height",
        "hpu_gap_mm",
        "guide_rail_width",
        "guide_rail_height",
        "chain_housing_width",
        "chain_housing_height",
        "latch_block_w",
        "latch_block_d",
        "latch_block_h",
        "brace_tube_size",
        "chock_height_mm",
        "guide_shoe_h",
        "slab_thickness_mm",
        "anchor_embedment_mm",
        "service_prop_outer_w",
        "service_prop_inner_w",
        "service_prop_pin_d",
        "service_prop_plate_w",
        "guide_slot_travel_mm",
        "hpu_isolator_height_mm",
        "hpu_isolator_d",
        "hpu_shroud_wall_mm",
        "hpu_shroud_height_mm",
        "hpu_louver_free_area_mm2",
        "c_box_brace_size",
        "hpu_cooler_w",
        "hpu_cooler_d",
        "hpu_cooler_h",
        "hpu_cooler_fan_d",
        "fire_board_thick_mm",
        "fire_collar_height_mm",
        "entry_ramp_length_mm",
        "rear_bumper_stroke_mm",
        "rear_bumper_height_mm",
        "pv_canopy_panel_thick_mm",
        "pv_canopy_rail_h_mm",
        "lfp_bess_w",
        "lfp_bess_d",
        "lfp_bess_h",
        "ev_dock_pad_w",
        "ev_dock_pad_d",
        "ev_dock_pad_h",
        "iv2_relay_w",
        "iv2_relay_d",
        "iv2_relay_h",
        "iv2_drawwire_housing",
        "iv2_bumper_switch_w",
        "iv2_bumper_switch_d",
        "iv2_bumper_switch_h",
        "iv2_tach_d",
        "iv2_tach_h",
        "visual_detail",
    )
    concept_sha, concept_size, params_sha, params_size, params = _audit_scad_asset(
        root,
        MPG01_CONCEPT_SCAD,
        MPG01_PARAMETERS_SCAD,
        ("NOT fabrication CAD",),
        ("NOT fabrication dimensions",),
        required_scalars,
    )
    show_vehicles = params.get("show_reference_vehicles")
    if not isinstance(show_vehicles, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_reference_vehicles must be an OpenSCAD boolean")
    show_subassembly_detail = params.get("show_subassembly_detail")
    if not isinstance(show_subassembly_detail, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_subassembly_detail must be an OpenSCAD boolean")
    show_diagonal_bracing = params.get("show_diagonal_bracing")
    if not isinstance(show_diagonal_bracing, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_diagonal_bracing must be an OpenSCAD boolean")
    show_c_box_bracing = params.get("show_c_box_bracing")
    if not isinstance(show_c_box_bracing, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_c_box_bracing must be an OpenSCAD boolean")
    show_hpu_acoustic_shroud = params.get("show_hpu_acoustic_shroud")
    if not isinstance(show_hpu_acoustic_shroud, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_hpu_acoustic_shroud must be an OpenSCAD boolean")
    show_hpu_oil_cooler = params.get("show_hpu_oil_cooler")
    if not isinstance(show_hpu_oil_cooler, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_hpu_oil_cooler must be an OpenSCAD boolean")
    show_fire_cladding = params.get("show_fire_cladding")
    if not isinstance(show_fire_cladding, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_fire_cladding must be an OpenSCAD boolean")
    show_service_props = params.get("show_service_props")
    if not isinstance(show_service_props, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_service_props must be an OpenSCAD boolean")
    show_lfp_bess_cabinet = params.get("show_lfp_bess_cabinet")
    if not isinstance(show_lfp_bess_cabinet, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_lfp_bess_cabinet must be an OpenSCAD boolean")
    show_rear_bumpers = params.get("show_rear_bumpers")
    if not isinstance(show_rear_bumpers, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_rear_bumpers must be an OpenSCAD boolean")
    show_entry_ramps = params.get("show_entry_ramps")
    if not isinstance(show_entry_ramps, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_entry_ramps must be an OpenSCAD boolean")
    show_pv_canopy = params.get("show_pv_canopy")
    if not isinstance(show_pv_canopy, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_pv_canopy must be an OpenSCAD boolean")
    show_interlock_v2_sensors = params.get("show_interlock_v2_sensors")
    if not isinstance(show_interlock_v2_sensors, bool):
        raise ConfigError(f"{MPG01_PARAMETERS_SCAD}: show_interlock_v2_sensors must be an OpenSCAD boolean")

    from .acms_io import resolve_confined_file

    concept_path = resolve_confined_file(root, MPG01_CONCEPT_SCAD, missing_ok=False)
    sub_path = resolve_confined_file(root, MPG01_SUBASSEMBLIES_SCAD, missing_ok=False)
    assert concept_path is not None and sub_path is not None
    concept_text = concept_path.read_text(encoding="utf-8")
    if "include <subassemblies.scad>" not in concept_text:
        raise ConfigError(f"{MPG01_CONCEPT_SCAD} missing include <subassemblies.scad>")
    sub_text, sub_sha, sub_size = _read_text_and_pin(sub_path, MPG01_SUBASSEMBLIES_SCAD)
    if not _delimiters_balanced(sub_text):
        raise ConfigError(f"unbalanced OpenSCAD delimiters in {MPG01_SUBASSEMBLIES_SCAD}")
    if "SPDX-License-Identifier: CERN-OHL-S-2.0" not in sub_text:
        raise ConfigError(f"{MPG01_SUBASSEMBLIES_SCAD} missing CERN-OHL-S-2.0 SPDX header")
    if "NOT fabrication CAD" not in sub_text:
        raise ConfigError(f"{MPG01_SUBASSEMBLIES_SCAD} missing required concept disclaimer 'NOT fabrication CAD'")

    structural_span_x_mm = float(params["bay_count"]) * float(params["bay_pitch"])
    overall_length_mm = round(
        structural_span_x_mm
        + float(params["baseplate_size"]) * 0.5
        + float(params["hpu_width"])
        + float(params["hpu_gap_mm"]),
        6,
    )
    overall_depth_mm = round(float(params["frame_depth"]), 6)
    nominal_height_mm = round(
        float(params["total_height"]) + (float(params["level_count"]) - 2.0) * float(params["tier_height"]),
        6,
    )
    exceeds_bed = _exceeds_reference_bed((overall_length_mm, overall_depth_mm, nominal_height_mm))
    if not exceeds_bed:
        raise ConfigError("MPG-01 concept envelope unexpectedly fits reference print bed")

    asset = {
        "asset_id": "mpg01_concept",
        "title": "OCE-MPG-01 concept OpenSCAD miniature parking garage envelope",
        "readiness_level": "R0",
        "max_allowed_readiness_level": "R0",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CERN-OHL-S-2.0",
        "source_files": [MPG01_CONCEPT_SCAD, MPG01_PARAMETERS_SCAD, MPG01_SUBASSEMBLIES_SCAD],
        "source_sha256": {
            MPG01_CONCEPT_SCAD: concept_sha,
            MPG01_PARAMETERS_SCAD: params_sha,
            MPG01_SUBASSEMBLIES_SCAD: sub_sha,
        },
        "static_checks": {
            "spdx_cern_ohl_s_2_0": True,
            "concept_disclaimer_present": True,
            "delimiters_balanced": True,
            "includes_parameters_scad": True,
            "includes_subassemblies_scad": True,
            "external_openscad_executed": False,
        },
        "units": "mm",
        "parameters_mm": {
            key: round(float(params[key]), 6)
            for key in (
                "bay_count",
                "level_count",
                "bay_pitch",
                "frame_depth",
                "total_height",
                "tier_height",
                "overhead_beam_height",
                "column_size",
                "pallet_width",
                "pallet_length",
                "pallet_thick",
                "cylinder_outer_d",
                "cylinder_rod_d",
                "cylinder_barrel_h",
                "guide_rail_height",
                "chain_housing_height",
                "brace_tube_size",
                "chock_height_mm",
                "guide_shoe_h",
                "slab_thickness_mm",
                "anchor_embedment_mm",
                "service_prop_outer_w",
                "service_prop_inner_w",
                "service_prop_pin_d",
                "guide_slot_travel_mm",
                "hpu_isolator_height_mm",
                "hpu_shroud_wall_mm",
                "hpu_shroud_height_mm",
                "c_box_brace_size",
                "hpu_cooler_w",
                "hpu_cooler_h",
                "fire_board_thick_mm",
                "fire_collar_height_mm",
                "entry_ramp_length_mm",
                "rear_bumper_stroke_mm",
                "lfp_bess_w",
                "lfp_bess_h",
                "pv_canopy_panel_thick_mm",
                "ev_dock_pad_w",
                "iv2_relay_w",
                "iv2_relay_h",
                "iv2_drawwire_housing",
                "iv2_bumper_switch_w",
                "iv2_tach_d",
                "visual_detail",
            )
        },
        "envelope_mm": {
            "length_mm": overall_length_mm,
            "width_mm": overall_depth_mm,
            "height_mm": nominal_height_mm,
            "exceeds_reference_bed_mm": exceeds_bed,
            "reference_bed_mm": {
                "x_mm": REFERENCE_PRINT_BED_MM[0],
                "y_mm": REFERENCE_PRINT_BED_MM[1],
                "z_mm": REFERENCE_PRINT_BED_MM[2],
            },
        },
        "mesh_verified": False,
        "blocked_by_gates": [gate_id for gate_id, _, _ in LIFECYCLE_GATES],
        "notes": (
            "OpenSCAD concept garage envelope only (external OpenSCAD binary not invoked); "
            f"full-scale {overall_length_mm:g}x{overall_depth_mm:g}x{nominal_height_mm:g} mm 2-level x 3-bay "
            "outer envelope (including side HPU and anchor baseplates) exceeds 220x220x250 mm desktop bed "
            "and is non-printable."
        ),
    }
    pins = {
        MPG01_CONCEPT_SCAD: {"sha256": concept_sha, "size_bytes": concept_size, "license": "CERN-OHL-S-2.0"},
        MPG01_PARAMETERS_SCAD: {"sha256": params_sha, "size_bytes": params_size, "license": "CERN-OHL-S-2.0"},
        MPG01_SUBASSEMBLIES_SCAD: {"sha256": sub_sha, "size_bytes": sub_size, "license": "CERN-OHL-S-2.0"},
    }
    return asset, pins


def _build_acms_scad_asset(
    root: Path,
    spec: AcmsHardwarePackageSpec | AcmsV2HardwarePackageSpec | Wave32CadPackageSpec,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    concept_sha, concept_size, params_sha, params_size, params = _audit_scad_asset(
        root,
        spec.scad_concept_rel,
        spec.scad_params_rel,
        ("NOT fabrication CAD",),
        ("NOT fabrication dimensions",),
        spec.required_scad_scalars,
    )
    for frac_key in spec.kinematic_scad_fracs:
        frac_val = params.get(frac_key)
        if isinstance(frac_val, bool) or not isinstance(frac_val, float) or not (0.0 <= frac_val <= 1.0):
            raise ConfigError(f"{spec.scad_params_rel}: {frac_key} must be in [0.0, 1.0]")

    length_mm = round(float(params["overall_length_mm"]), 6)
    width_mm = round(float(params["overall_width_mm"]), 6)
    height_mm = round(float(params["overall_height_mm"]), 6)
    expected_dims = tuple(round(v * 1000.0, 6) for v in spec.envelope_m)
    if not (
        math.isclose(length_mm, expected_dims[0], abs_tol=1e-6)
        and math.isclose(width_mm, expected_dims[1], abs_tol=1e-6)
        and math.isclose(height_mm, expected_dims[2], abs_tol=1e-6)
    ):
        raise ConfigError(
            f"{spec.scad_params_rel}: overall envelope ({length_mm}, {width_mm}, {height_mm}) mm "
            f"does not match catalog/design-input target {expected_dims} mm"
        )
    exceeds_bed = _exceeds_reference_bed((length_mm, width_mm, height_mm))
    if not exceeds_bed:
        raise ConfigError(f"{spec.equipment_id} concept envelope unexpectedly fits reference print bed")

    if isinstance(spec, AcmsV2HardwarePackageSpec):
        tier_label = "ACMS-V2 Machine-First"
    elif isinstance(spec, Wave32CadPackageSpec):
        tier_label = "Wave 32 Bunker & Mining"
    else:
        tier_label = "Tier A ACMS"
    asset = {
        "asset_id": spec.asset_id,
        "title": f"{spec.equipment_id} {tier_label} concept OpenSCAD envelope",
        "readiness_level": "R0",
        "max_allowed_readiness_level": "R0",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CERN-OHL-S-2.0",
        "source_files": [spec.scad_concept_rel, spec.scad_params_rel],
        "source_sha256": {
            spec.scad_concept_rel: concept_sha,
            spec.scad_params_rel: params_sha,
        },
        "static_checks": {
            "spdx_cern_ohl_s_2_0": True,
            "concept_disclaimer_present": True,
            "delimiters_balanced": True,
            "includes_parameters_scad": True,
            "external_openscad_executed": False,
        },
        "units": "mm",
        "parameters_mm": {
            key: round(float(params[key]), 6)
            for key in spec.required_scad_scalars
        },
        "envelope_mm": {
            "length_mm": length_mm,
            "width_mm": width_mm,
            "height_mm": height_mm,
            "exceeds_reference_bed_mm": exceeds_bed,
            "reference_bed_mm": {
                "x_mm": REFERENCE_PRINT_BED_MM[0],
                "y_mm": REFERENCE_PRINT_BED_MM[1],
                "z_mm": REFERENCE_PRINT_BED_MM[2],
            },
        },
        "mesh_verified": False,
        "blocked_by_gates": [gate_id for gate_id, _, _ in LIFECYCLE_GATES],
        "notes": (
            f"OpenSCAD concept envelope for {spec.equipment_id} only (external OpenSCAD binary not invoked); "
            f"full-scale {length_mm:g}x{width_mm:g}x{height_mm:g} mm envelope exceeds 220x220x250 mm desktop bed "
            "and is non-printable."
        ),
    }
    pins = {
        spec.scad_concept_rel: {"sha256": concept_sha, "size_bytes": concept_size, "license": "CERN-OHL-S-2.0"},
        spec.scad_params_rel: {"sha256": params_sha, "size_bytes": params_size, "license": "CERN-OHL-S-2.0"},
    }
    return asset, pins


def _parse_obj_vertex_index(token: str, vertex_count: int) -> int:
    head = token.split("/")[0]
    try:
        raw_idx = int(head)
    except ValueError as exc:
        raise ConfigError(f"invalid OBJ face vertex token {token!r}") from exc
    if raw_idx == 0:
        raise ConfigError("OBJ face vertex index 0 is invalid")
    idx = raw_idx - 1 if raw_idx > 0 else vertex_count + raw_idx
    if not (0 <= idx < vertex_count):
        raise ConfigError(f"OBJ face vertex index {raw_idx} out of bounds for {vertex_count} vertices")
    return idx


def _analyze_wavefront_obj(obj_text: str) -> dict[str, Any]:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    body_faces: dict[str, list[tuple[int, int, int]]] = {}
    body_order: list[str] = []
    current_body = "default"

    for raw_line in obj_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        cmd = parts[0]
        if cmd == "v":
            if len(parts) < 4:
                raise ConfigError(f"malformed OBJ vertex line: {raw_line!r}")
            coords = tuple(float(parts[i]) for i in (1, 2, 3))
            if any(not math.isfinite(c) for c in coords):
                raise ConfigError(f"non-finite OBJ vertex coordinate: {raw_line!r}")
            vertices.append((coords[0], coords[1], coords[2]))
        elif cmd == "o":
            current_body = parts[1] if len(parts) > 1 else "unnamed"
            if current_body not in body_faces:
                body_faces[current_body] = []
                body_order.append(current_body)
        elif cmd == "f":
            if len(parts) != 4:
                raise ConfigError(f"expected triangulated OBJ face, got {len(parts) - 1} vertices")
            tri = (
                _parse_obj_vertex_index(parts[1], len(vertices)),
                _parse_obj_vertex_index(parts[2], len(vertices)),
                _parse_obj_vertex_index(parts[3], len(vertices)),
            )
            if len(set(tri)) != 3:
                raise ConfigError(f"OBJ face has duplicate vertex indices: {raw_line!r}")
            faces.append(tri)
            if current_body not in body_faces:
                body_faces[current_body] = []
                body_order.append(current_body)
            body_faces[current_body].append(tri)

    if not vertices or not faces:
        raise ConfigError("Wavefront OBJ contains no vertices or faces")

    used_vertices: set[int] = set()
    directed_edges: dict[tuple[int, int], int] = {}
    undirected_edges: dict[tuple[int, int], int] = {}
    adjacency: dict[int, set[int]] = {}
    vertex_face_count: dict[int, int] = {}
    vertex_next_map: dict[int, dict[int, list[int]]] = {}
    signed_volume_terms: list[float] = []
    surface_area_terms: list[float] = []
    degenerate_face_count = 0
    sqrt = math.sqrt
    de_get = directed_edges.get
    ue_get = undirected_edges.get
    vfc_get = vertex_face_count.get

    for a_idx, b_idx, c_idx in faces:
        used_vertices.add(a_idx)
        used_vertices.add(b_idx)
        used_vertices.add(c_idx)
        vertex_face_count[a_idx] = vfc_get(a_idx, 0) + 1
        vertex_face_count[b_idx] = vfc_get(b_idx, 0) + 1
        vertex_face_count[c_idx] = vfc_get(c_idx, 0) + 1
        adj_a = adjacency.get(a_idx)
        if adj_a is None:
            adjacency[a_idx] = {b_idx, c_idx}
        else:
            adj_a.add(b_idx)
            adj_a.add(c_idx)
        adj_b = adjacency.get(b_idx)
        if adj_b is None:
            adjacency[b_idx] = {a_idx, c_idx}
        else:
            adj_b.add(a_idx)
            adj_b.add(c_idx)
        adj_c = adjacency.get(c_idx)
        if adj_c is None:
            adjacency[c_idx] = {a_idx, b_idx}
        else:
            adj_c.add(a_idx)
            adj_c.add(b_idx)

        e1 = (a_idx, b_idx)
        directed_edges[e1] = de_get(e1, 0) + 1
        u1 = e1 if a_idx < b_idx else (b_idx, a_idx)
        undirected_edges[u1] = ue_get(u1, 0) + 1

        e2 = (b_idx, c_idx)
        directed_edges[e2] = de_get(e2, 0) + 1
        u2 = e2 if b_idx < c_idx else (c_idx, b_idx)
        undirected_edges[u2] = ue_get(u2, 0) + 1

        e3 = (c_idx, a_idx)
        directed_edges[e3] = de_get(e3, 0) + 1
        u3 = e3 if c_idx < a_idx else (a_idx, c_idx)
        undirected_edges[u3] = ue_get(u3, 0) + 1

        # Corner cycle links around each vertex for vertex-manifold check
        nm = vertex_next_map.get(a_idx)
        if nm is None:
            vertex_next_map[a_idx] = {b_idx: [c_idx]}
        else:
            lst = nm.get(b_idx)
            if lst is None:
                nm[b_idx] = [c_idx]
            else:
                lst.append(c_idx)
        nm = vertex_next_map.get(b_idx)
        if nm is None:
            vertex_next_map[b_idx] = {c_idx: [a_idx]}
        else:
            lst = nm.get(c_idx)
            if lst is None:
                nm[c_idx] = [a_idx]
            else:
                lst.append(a_idx)
        nm = vertex_next_map.get(c_idx)
        if nm is None:
            vertex_next_map[c_idx] = {a_idx: [b_idx]}
        else:
            lst = nm.get(a_idx)
            if lst is None:
                nm[a_idx] = [b_idx]
            else:
                lst.append(b_idx)

        ax, ay, az = vertices[a_idx]
        bx, by, bz = vertices[b_idx]
        cx, cy, cz = vertices[c_idx]
        abx, aby, abz = bx - ax, by - ay, bz - az
        acx, acy, acz = cx - ax, cy - ay, cz - az
        cross_x = aby * acz - abz * acy
        cross_y = abz * acx - abx * acz
        cross_z = abx * acy - aby * acx
        area_sq = cross_x * cross_x + cross_y * cross_y + cross_z * cross_z
        if area_sq <= 0.0:
            degenerate_face_count += 1
        surface_area_terms.append(0.5 * sqrt(area_sq))
        signed_volume_terms.append(
            (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)) / 6.0
        )

    boundary_edge_count = sum(1 for edge, count in undirected_edges.items() if count == 1)
    non_manifold_edge_count = sum(1 for edge, count in undirected_edges.items() if count > 2) + sum(
        1 for edge, count in directed_edges.items() if count > 1
    )

    non_manifold_vertex_count = 0
    for v_idx, next_map in vertex_next_map.items():
        if any(len(targets) != 1 for targets in next_map.values()):
            non_manifold_vertex_count += 1
            continue
        if len(next_map) != vertex_face_count[v_idx]:
            non_manifold_vertex_count += 1
            continue
        start = next(iter(next_map))
        visited_fan: set[int] = set()
        curr = start
        while curr not in visited_fan:
            visited_fan.add(curr)
            nxt = next_map.get(curr)
            if not nxt:
                break
            curr = nxt[0]
        if len(visited_fan) != vertex_face_count[v_idx] or curr != start:
            non_manifold_vertex_count += 1

    connected_components = 0
    visited: set[int] = set()
    for v_idx in sorted(used_vertices):
        if v_idx in visited:
            continue
        connected_components += 1
        queue = deque([v_idx])
        visited.add(v_idx)
        while queue:
            curr = queue.popleft()
            for nxt in adjacency[curr]:
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

    signed_volume_m3 = round(math.fsum(signed_volume_terms), 6)
    surface_area_m2 = round(math.fsum(surface_area_terms), 6)
    unreferenced_vertex_count = len(vertices) - len(used_vertices)
    watertight = (
        boundary_edge_count == 0
        and non_manifold_edge_count == 0
        and degenerate_face_count == 0
        and unreferenced_vertex_count == 0
    )
    manifold = non_manifold_edge_count == 0 and non_manifold_vertex_count == 0
    outward_wound = watertight and signed_volume_m3 > 0.0
    euler_characteristic = len(used_vertices) - len(undirected_edges) + len(faces)

    xs = [vertices[i][0] for i in used_vertices]
    ys = [vertices[i][1] for i in used_vertices]
    zs = [vertices[i][2] for i in used_vertices]
    min_m = [round(min(xs), 6), round(min(ys), 6), round(min(zs), 6)]
    max_m = [round(max(xs), 6), round(max(ys), 6), round(max(zs), 6)]
    size_m = [round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6), round(max(zs) - min(zs), 6)]
    length_mm = round(size_m[0] * 1000.0, 6)
    width_mm = round(size_m[1] * 1000.0, 6)
    height_mm = round(size_m[2] * 1000.0, 6)

    body_bboxes_mm: list[tuple[str, float, float, float]] = []
    for body_id in body_order:
        b_verts = {idx for tri in body_faces[body_id] for idx in tri}
        bxs = [vertices[i][0] for i in b_verts]
        bys = [vertices[i][1] for i in b_verts]
        bzs = [vertices[i][2] for i in b_verts]
        bl = round((max(bxs) - min(bxs)) * 1000.0, 6)
        bw = round((max(bys) - min(bys)) * 1000.0, 6)
        bh = round((max(bzs) - min(bzs)) * 1000.0, 6)
        body_bboxes_mm.append((body_id, bl, bw, bh))

    smallest_body = min(body_bboxes_mm, key=lambda item: item[1] * item[2] * item[3])
    all_bodies_exceed = all(_exceeds_reference_bed((bl, bw, bh)) for _, bl, bw, bh in body_bboxes_mm)

    return {
        "coordinate_unit": "m",
        "body_count": len(body_order),
        "body_ids": body_order,
        "vertex_count": len(vertices),
        "face_count": len(faces),
        "edge_count": len(undirected_edges),
        "connected_components": connected_components,
        "euler_characteristic": euler_characteristic,
        "boundary_edge_count": boundary_edge_count,
        "non_manifold_edge_count": non_manifold_edge_count,
        "non_manifold_vertex_count": non_manifold_vertex_count,
        "degenerate_face_count": degenerate_face_count,
        "unreferenced_vertex_count": unreferenced_vertex_count,
        "watertight": watertight,
        "manifold": manifold,
        "outward_wound": outward_wound,
        "signed_volume_m3": signed_volume_m3,
        "surface_area_m2": surface_area_m2,
        "bbox_m": {
            "min": min_m,
            "max": max_m,
            "size": size_m,
        },
        "bbox_mm": {
            "length_mm": length_mm,
            "width_mm": width_mm,
            "height_mm": height_mm,
        },
        "smallest_body_bbox_mm": {
            "body_id": smallest_body[0],
            "length_mm": smallest_body[1],
            "width_mm": smallest_body[2],
            "height_mm": smallest_body[3],
        },
        "exceeds_reference_bed_mm": _exceeds_reference_bed((length_mm, width_mm, height_mm)),
        "all_bodies_exceed_reference_bed_mm": all_bodies_exceed,
        "reference_bed_mm": {
            "x_mm": REFERENCE_PRINT_BED_MM[0],
            "y_mm": REFERENCE_PRINT_BED_MM[1],
            "z_mm": REFERENCE_PRINT_BED_MM[2],
        },
    }


def _build_cad_scene_asset(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    scene_path = root / CAD_SCENE_PATH
    _, scene_sha, scene_size = _read_text_and_pin(scene_path, CAD_SCENE_PATH)
    scene = load_cad_scene(scene_path)
    obj_text, mtl_text = export_wavefront(scene)
    obj_bytes = obj_text.encode("utf-8")
    mtl_bytes = mtl_text.encode("utf-8")
    obj_sha = _sha256_bytes(obj_bytes)
    mtl_sha = _sha256_bytes(mtl_bytes)
    metrics = _analyze_wavefront_obj(obj_text)
    if not (metrics["watertight"] and metrics["manifold"] and metrics["outward_wound"] and metrics["signed_volume_m3"] > 0):
        raise ConfigError("generated cad_scene_obj failed watertight/manifold/positive-volume checks")
    if not metrics["exceeds_reference_bed_mm"]:
        raise ConfigError("cad_scene_obj unexpectedly fits reference print bed")

    asset = {
        "asset_id": "cad_scene_obj",
        "title": "Synthetic CTL-01 + BUNKER-01 Wavefront OBJ mesh",
        "readiness_level": "R1",
        "max_allowed_readiness_level": "R1",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CC-BY-SA-4.0",
        "source_files": [CAD_SCENE_PATH],
        "source_sha256": {CAD_SCENE_PATH: scene_sha},
        "generated_artifact": {
            "filename": "scene.obj",
            "media_type": "model/obj",
            "sha256": obj_sha,
            "size_bytes": len(obj_bytes),
            "mtl_filename": "scene.mtl",
            "mtl_sha256": mtl_sha,
        },
        "mesh_verified": True,
        "mesh_metrics": metrics,
        "blocked_by_gates": list(gate_id for gate_id, _, _ in LIFECYCLE_GATES),
        "blocked_by_bunker_gates": list(BG_GATE_IDS),
        "notes": (
            "Deterministic Wavefront OBJ generated in memory via cad_blender.export_wavefront; "
            f"mesh is watertight, manifold, and positive-volume ({metrics['signed_volume_m3']:g} m^3) at R1, "
            "but capped at R1 (non_printable_full_scale_concept, slicing_applicable=false) because the full-scale "
            f"{metrics['bbox_mm']['length_mm']:g}x{metrics['bbox_mm']['width_mm']:g}x{metrics['bbox_mm']['height_mm']:g} mm "
            "scene and all bodies exceed the 220x220x250 mm reference print bed."
        ),
    }
    pins = {
        CAD_SCENE_PATH: {"sha256": scene_sha, "size_bytes": scene_size, "license": "CC-BY-SA-4.0"},
    }
    return asset, pins


def _build_showroom_obj_asset(
    root: Path,
    *,
    precomputed_showroom: tuple[str, str] | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    db_path = root / EQUIPMENT_DB_PATH
    _, db_sha, db_size = _read_text_and_pin(db_path, EQUIPMENT_DB_PATH)
    if precomputed_showroom is not None:
        obj_text, mtl_text = precomputed_showroom
    else:
        database = load_equipment_database(db_path)
        obj_text, mtl_text = export_showroom_wavefront(database)
    obj_bytes = obj_text.encode("utf-8")
    mtl_bytes = mtl_text.encode("utf-8")
    obj_sha = _sha256_bytes(obj_bytes)
    mtl_sha = _sha256_bytes(mtl_bytes)
    metrics = _analyze_wavefront_obj(obj_text)
    if not (metrics["watertight"] and metrics["manifold"] and metrics["outward_wound"] and metrics["signed_volume_m3"] > 0):
        raise ConfigError("generated showroom_obj failed watertight/manifold/positive-volume checks")
    if not metrics["exceeds_reference_bed_mm"]:
        raise ConfigError("showroom_obj unexpectedly fits reference print bed")

    asset = {
        "asset_id": "showroom_obj",
        "title": f"Collective {metrics['body_count']}-item Open Equipment Showroom Wavefront OBJ mesh",
        "readiness_level": "R1",
        "max_allowed_readiness_level": "R1",
        "printability": NON_PRINTABLE_PRINTABILITY,
        "slicing_applicable": False,
        "license": "CC-BY-SA-4.0",
        "source_files": [EQUIPMENT_DB_PATH],
        "source_sha256": {EQUIPMENT_DB_PATH: db_sha},
        "generated_artifact": {
            "filename": "showroom.obj",
            "media_type": "model/obj",
            "sha256": obj_sha,
            "size_bytes": len(obj_bytes),
            "mtl_filename": "showroom.mtl",
            "mtl_sha256": mtl_sha,
        },
        "mesh_verified": True,
        "mesh_metrics": metrics,
        "blocked_by_gates": [gate_id for gate_id, _, _ in LIFECYCLE_GATES],
        "notes": (
            "Deterministic collective 3D showroom Wavefront OBJ generated in memory via "
            "equipment_catalog.export_showroom_wavefront; mesh is watertight, manifold, and positive-volume "
            f"({metrics['signed_volume_m3']:g} m^3 across {metrics['body_count']} equipment groups) at R1, "
            "capped at R1 (non_printable_full_scale_concept, slicing_applicable=false) because the full-scale "
            f"{metrics['bbox_mm']['length_mm']:g}x{metrics['bbox_mm']['width_mm']:g}x{metrics['bbox_mm']['height_mm']:g} mm "
            "showroom and all bodies exceed the 220x220x250 mm reference print bed."
        ),
    }
    pins = {
        EQUIPMENT_DB_PATH: {"sha256": db_sha, "size_bytes": db_size, "license": "CC-BY-SA-4.0"},
    }
    return asset, pins


def _build_bunker_human_gates(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    registers = load_bunker_registers(
        root / WORK_BREAKDOWN_PATH,
        root / QUALITY_GATES_PATH,
        root / FLEET_REGISTER_PATH,
    )
    _, qg_sha, qg_size = _read_text_and_pin(root / QUALITY_GATES_PATH, QUALITY_GATES_PATH)
    gates = sorted(registers.gates, key=lambda gate: gate.gate_id)
    if tuple(gate.gate_id for gate in gates) != BG_GATE_IDS:
        raise ConfigError("BUNKER-01 quality gates must contain exactly BG-001..BG-015")
    for gate in gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(f"quality gate {gate.gate_id} must remain UNRESOLVED")

    gate_rows = [
        {
            "gate_id": gate.gate_id,
            "name": gate.name,
            "status": "UNRESOLVED",
            "acceptance_performed": False,
            "construction_authorized": False,
        }
        for gate in gates
    ]
    summary = {
        "project_id": "BUNKER-01",
        "quality_gates_path": QUALITY_GATES_PATH,
        "quality_gates_sha256": qg_sha,
        "human_gates_total": len(gates),
        "human_gates_resolved": 0,
        "all_human_gates_unresolved": True,
        "unresolved_human_gate_ids": list(BG_GATE_IDS),
        "gates": gate_rows,
    }
    pins = {
        QUALITY_GATES_PATH: {"sha256": qg_sha, "size_bytes": qg_size, "license": "CC-BY-SA-4.0"},
    }
    return summary, pins


def _build_report_core(
    root: Path,
    *,
    precomputed_showroom: tuple[str, str] | None = None,
) -> dict[str, Any]:
    _require_source_checkout(root)
    ctl01_asset, ctl01_pins = _build_ctl01_asset(root)
    bunker01_asset, bunker01_pins = _build_bunker01_asset(root)
    mpg01_asset, mpg01_pins = _build_mpg01_asset(root)
    acms_assets: dict[str, dict[str, Any]] = {}
    acms_pins: dict[str, dict[str, Any]] = {}
    for spec in (*ACMS_HARDWARE_PACKAGES, *ACMS_V2_HARDWARE_PACKAGES, *ACMS_V2_RIG_BENCH_PACKAGES, *WAVE32_CAD_PACKAGES):
        a_doc, a_pin = _build_acms_scad_asset(root, spec)
        acms_assets[spec.asset_id] = a_doc
        acms_pins.update(a_pin)
    cad_scene_asset, cad_scene_pins = _build_cad_scene_asset(root)
    showroom_asset, showroom_pins = _build_showroom_obj_asset(
        root, precomputed_showroom=precomputed_showroom
    )
    bunker_gates, gate_pins = _build_bunker_human_gates(root)

    source_pins: dict[str, dict[str, Any]] = {}
    source_pins.update(ctl01_pins)
    source_pins.update(bunker01_pins)
    source_pins.update(mpg01_pins)
    source_pins.update(acms_pins)
    source_pins.update(cad_scene_pins)
    source_pins.update(showroom_pins)
    source_pins.update(gate_pins)

    lifecycle_gates = {
        gate_id: {
            "gate_id": gate_id,
            "name": name,
            "allowed_next_activity": allowed,
            "status": "not_met",
            "human_signoff_present": False,
        }
        for gate_id, name, allowed in LIFECYCLE_GATES
    }

    return {
        "schema": FABRICATION_READINESS_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "generated_by": GENERATED_BY_COMMAND,
        "status": STATUS_ID,
        "simulation_only": True,
        "synthetic": True,
        "external_tool_execution_performed": False,
        "physical_validation_performed": False,
        "fabrication_release": False,
        "construction_authorized": False,
        "construction_blocked": True,
        "non_habitable": True,
        "readiness_scale": {
            "levels": {
                "R0": "Concept CAD or illustrative un-meshed model; non-printable or unverified geometry",
                "R1": "Pure-stdlib verified watertight positive-volume concept mesh; non-printable full-scale or unsliced",
                "R2": "Offline slicer-checked printable geometry within build bed (tool ceiling; not applicable to full-scale OCE concepts)",
                "R3": "Measured physical prototype bench record (requires human measurement file with uncertainty, zero PII; never tool-assigned)",
                "R4": "Repeated/reviewed pre-release physical evidence (requires human measurement file; never tool-assigned)",
                "R5": "Manual owner release only; prohibited for any automated tool or unreviewed measurement file",
            },
            "automated_tool_ceiling": AUTOMATED_TOOL_CEILING,
            "non_printable_concept_ceiling": CONCEPT_CAP_CEILING,
            "owner_release_level": OWNER_RELEASE_LEVEL,
            "reference_print_bed_mm": {
                "x_mm": REFERENCE_PRINT_BED_MM[0],
                "y_mm": REFERENCE_PRINT_BED_MM[1],
                "z_mm": REFERENCE_PRINT_BED_MM[2],
            },
        },
        "highest_concept_readiness_level": "R1",
        "assets": {
            "ctl01_concept": ctl01_asset,
            "bunker01_concept": bunker01_asset,
            "mpg01_concept": mpg01_asset,
            **acms_assets,
            "cad_scene_obj": cad_scene_asset,
            "showroom_obj": showroom_asset,
        },
        "lifecycle_gates": lifecycle_gates,
        "bunker_human_gates": bunker_gates,
        "source_pins": source_pins,
        "notice": (
            "Pure Python stdlib concept and mesh readiness audit; external CAD and slicer tools were not executed. "
            "All audited assets are non_printable_full_scale_concept (slicing_applicable=false), capped at R0/R1. "
            "Lifecycle gates G0-G7 remain not_met and BUNKER-01 gates BG-001..BG-015 remain UNRESOLVED; "
            "no fabrication release, physical validation, or construction authorization is claimed."
        ),
    }


def build_fabrication_readiness(
    root: Path | str,
    *,
    precomputed_showroom: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Audit OpenSCAD concept sources, Wavefront OBJ mesh, and BG-001..015 gates purely in stdlib."""
    repo_root = Path(root)
    report = _build_report_core(repo_root, precomputed_showroom=precomputed_showroom)
    errors = validate_fabrication_readiness(report, repo_root, _expected=report)
    if errors:
        raise ConfigError("; ".join(errors))
    return report


def _validate_readiness_level_rules(report: dict[str, Any], errors: list[str]) -> None:
    top_level = report.get("highest_concept_readiness_level")
    if top_level not in READINESS_SCALE:
        errors.append(f"highest_concept_readiness_level must be one of {READINESS_SCALE}, got {top_level!r}")
    elif top_level == "R5":
        errors.append("R5 (Released) is manual owner release only and is forbidden in readiness reports")
    elif top_level in {"R3", "R4"}:
        errors.append(f"automated readiness reports cannot claim {top_level}")
    elif top_level == "R2":
        errors.append("highest_concept_readiness_level cannot claim R2 on non_printable_full_scale_concept assets")
    elif top_level != "R1":
        errors.append(f"highest_concept_readiness_level must be R1, got {top_level!r}")

    assets = report.get("assets")
    if not isinstance(assets, dict):
        errors.append("assets must be an object")
        return
    if set(assets) != set(EXPECTED_ASSET_IDS):
        errors.append(f"assets keys must equal {EXPECTED_ASSET_IDS}, got {tuple(sorted(assets))}")

    for asset_id in EXPECTED_ASSET_IDS:
        asset = assets.get(asset_id)
        if not isinstance(asset, dict):
            errors.append(f"assets.{asset_id} must be an object")
            continue
        level = asset.get("readiness_level")
        printability = asset.get("printability")
        slicing_applicable = asset.get("slicing_applicable")

        if level not in READINESS_SCALE:
            errors.append(f"assets.{asset_id}.readiness_level invalid: {level!r}")
        elif level == "R5":
            errors.append(f"assets.{asset_id}: R5 (Released) is manual owner release only and is forbidden")
        elif level in {"R3", "R4"}:
            errors.append(f"assets.{asset_id}: automated tool cannot assign {level}")
        elif printability == NON_PRINTABLE_PRINTABILITY and level not in {"R0", "R1"}:
            errors.append(
                f"assets.{asset_id}: {NON_PRINTABLE_PRINTABILITY} caps at R0/R1 and rejects {level}"
            )
        elif level != EXPECTED_ASSET_MAX_LEVELS[asset_id]:
            errors.append(
                f"assets.{asset_id}.readiness_level must be {EXPECTED_ASSET_MAX_LEVELS[asset_id]}, got {level!r}"
            )

        if printability != NON_PRINTABLE_PRINTABILITY:
            errors.append(
                f"assets.{asset_id}.printability must be {NON_PRINTABLE_PRINTABILITY!r}, got {printability!r}"
            )
        if slicing_applicable is not False:
            errors.append(f"assets.{asset_id}.slicing_applicable must be false")


def _validate_gates(report: dict[str, Any], errors: list[str]) -> None:
    lifecycle_gates = report.get("lifecycle_gates")
    if not isinstance(lifecycle_gates, dict):
        errors.append("lifecycle_gates must be an object")
    else:
        expected_g = [gate_id for gate_id, _, _ in LIFECYCLE_GATES]
        if set(lifecycle_gates) != set(expected_g):
            errors.append(f"lifecycle_gates must contain exactly {expected_g}")
        for gate_id in expected_g:
            row = lifecycle_gates.get(gate_id)
            if not isinstance(row, dict):
                errors.append(f"lifecycle_gates.{gate_id} must be an object")
                continue
            if row.get("status") != "not_met":
                errors.append(f"lifecycle_gates.{gate_id}.status must remain 'not_met'")
            if row.get("human_signoff_present") is not False:
                errors.append(f"lifecycle_gates.{gate_id}.human_signoff_present must be false")

    bg = report.get("bunker_human_gates")
    if not isinstance(bg, dict):
        errors.append("bunker_human_gates must be an object")
        return
    if bg.get("human_gates_total") != 15:
        errors.append("bunker_human_gates.human_gates_total must be 15")
    if bg.get("human_gates_resolved") != 0:
        errors.append("bunker_human_gates.human_gates_resolved must be 0")
    if bg.get("all_human_gates_unresolved") is not True:
        errors.append("bunker_human_gates.all_human_gates_unresolved must be true")
    if bg.get("unresolved_human_gate_ids") != list(BG_GATE_IDS):
        errors.append("bunker_human_gates.unresolved_human_gate_ids must list BG-001..BG-015")

    rows = bg.get("gates")
    if not isinstance(rows, list) or len(rows) != 15:
        errors.append("bunker_human_gates.gates must contain 15 rows")
        return
    for index, expected_id in enumerate(BG_GATE_IDS):
        row = rows[index]
        if not isinstance(row, dict):
            errors.append(f"bunker_human_gates.gates[{index}] must be an object")
            continue
        if row.get("gate_id") != expected_id:
            errors.append(f"bunker_human_gates.gates[{index}].gate_id must be {expected_id}")
        if row.get("status") != "UNRESOLVED":
            errors.append(f"{expected_id} status must remain UNRESOLVED, got {row.get('status')!r}")
        if row.get("acceptance_performed") is not False:
            errors.append(f"{expected_id}.acceptance_performed must remain false")
        if row.get("construction_authorized") is not False:
            errors.append(f"{expected_id}.construction_authorized must remain false")


def validate_fabrication_readiness(
    report: dict[str, Any],
    root: Path | str,
    *,
    _expected: dict[str, Any] | None = None,
) -> list[str]:
    """Validate a fabrication-readiness/1 report against R0-R5 ceilings, gates, and source pins."""
    errors: list[str] = []
    if not isinstance(report, dict):
        return ["fabrication readiness report must be an object"]

    missing_keys = REQUIRED_TOP_LEVEL_KEYS - report.keys()
    extra_keys = report.keys() - REQUIRED_TOP_LEVEL_KEYS
    if missing_keys:
        errors.append(f"missing top-level keys: {', '.join(sorted(missing_keys))}")
    if extra_keys:
        errors.append(f"unexpected top-level keys: {', '.join(sorted(extra_keys))}")

    if report.get("schema") != FABRICATION_READINESS_SCHEMA:
        errors.append(f"schema must be {FABRICATION_READINESS_SCHEMA!r}")
    if report.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if report.get("status") != STATUS_ID:
        errors.append(f"status must be {STATUS_ID!r}")

    expected_booleans = {
        "simulation_only": True,
        "synthetic": True,
        "external_tool_execution_performed": False,
        "physical_validation_performed": False,
        "fabrication_release": False,
        "construction_authorized": False,
        "construction_blocked": True,
        "non_habitable": True,
    }
    for key, expected_val in expected_booleans.items():
        if report.get(key) is not expected_val:
            errors.append(f"{key} must be {expected_val!r}")

    _validate_readiness_level_rules(report, errors)
    _validate_gates(report, errors)

    repo_root = Path(root)
    if _expected is None:
        try:
            expected = _build_report_core(repo_root)
        except (ConfigError, OSError, ValueError, OverflowError) as exc:
            errors.append(f"source checkout audit failed: {exc}")
            return errors
    else:
        expected = _expected

    # Pin checks for .scad sources, synthetic-scene.json, quality-gates.csv, and scene.obj
    source_pins = report.get("source_pins")
    expected_pins = expected["source_pins"]
    if not isinstance(source_pins, dict):
        errors.append("source_pins must be an object")
    else:
        for rel, pin_expected in expected_pins.items():
            pin_actual = source_pins.get(rel)
            if not isinstance(pin_actual, dict) or pin_actual.get("sha256") != pin_expected["sha256"]:
                errors.append(f"source_pins[{rel!r}] sha256 mismatch")
            elif pin_actual.get("size_bytes") != pin_expected["size_bytes"]:
                errors.append(f"source_pins[{rel!r}] size_bytes mismatch")

    assets = report.get("assets")
    if isinstance(assets, dict):
        for scad_asset_id in (
            "ctl01_concept",
            "bunker01_concept",
            "mpg01_concept",
            *(spec.asset_id for spec in ACMS_HARDWARE_PACKAGES),
            *(spec.asset_id for spec in ACMS_V2_HARDWARE_PACKAGES),
            *(spec.asset_id for spec in ACMS_V2_RIG_BENCH_PACKAGES),
            *(spec.asset_id for spec in WAVE32_CAD_PACKAGES),
        ):
            actual_asset = assets.get(scad_asset_id)
            expected_asset = expected["assets"][scad_asset_id]
            if isinstance(actual_asset, dict):
                if actual_asset.get("source_sha256") != expected_asset["source_sha256"]:
                    errors.append(f"assets.{scad_asset_id}.source_sha256 mismatch")
        for obj_asset_id in ("cad_scene_obj", "showroom_obj"):
            actual_obj = assets.get(obj_asset_id)
            expected_obj = expected["assets"][obj_asset_id]
            if isinstance(actual_obj, dict):
                if actual_obj.get("source_sha256") != expected_obj["source_sha256"]:
                    errors.append(f"assets.{obj_asset_id}.source_sha256 mismatch")
                actual_art = actual_obj.get("generated_artifact")
                expected_art = expected_obj["generated_artifact"]
                if not isinstance(actual_art, dict) or actual_art.get("sha256") != expected_art["sha256"]:
                    errors.append(f"assets.{obj_asset_id}.generated_artifact.sha256 mismatch")
                elif actual_art.get("mtl_sha256") != expected_art["mtl_sha256"]:
                    errors.append(f"assets.{obj_asset_id}.generated_artifact.mtl_sha256 mismatch")
                elif actual_art.get("size_bytes") != expected_art["size_bytes"]:
                    errors.append(f"assets.{obj_asset_id}.generated_artifact.size_bytes mismatch")

    if not errors and report != expected:
        errors.append("readiness report content differs from deterministic generator output")
    return errors


__all__ = [
    "AUTOMATED_TOOL_CEILING",
    "BG_GATE_IDS",
    "BUNKER01_CONCEPT_SCAD",
    "BUNKER01_PARAMETERS_SCAD",
    "CAD_SCENE_PATH",
    "CONCEPT_CAP_CEILING",
    "CTL01_CONCEPT_SCAD",
    "CTL01_PARAMETERS_SCAD",
    "EQUIPMENT_DB_PATH",
    "FABRICATION_READINESS_SCHEMA",
    "GENERATED_BY_COMMAND",
    "LIFECYCLE_GATES",
    "MPG01_CONCEPT_SCAD",
    "MPG01_PARAMETERS_SCAD",
    "MPG01_SUBASSEMBLIES_SCAD",
    "NON_PRINTABLE_PRINTABILITY",
    "OWNER_RELEASE_LEVEL",
    "READINESS_SCALE",
    "REFERENCE_PRINT_BED_MM",
    "REQUIRED_SCAD_FILES",
    "SCHEMA_VERSION",
    "STATUS_ID",
    "build_fabrication_readiness",
    "canonical_readiness_bytes",
    "canonical_readiness_json",
    "validate_fabrication_readiness",
    "write_fabrication_readiness",
]
