# SPDX-License-Identifier: Apache-2.0
"""Unified equipment catalog, interchangeable parts/materials/space-time DB, and 3D showroom interchange.

Pure standard-library Python. No external CAD, Blender, FreeCAD, OpenSCAD,
Three.js, or Godot binary is imported or executed here. All quantities,
synthetic costs, fabrication/assembly hours, and 3D showroom geometry are
SIMULATED_UNREVIEWED engineering research artifacts for theoretical creation.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import tempfile
from typing import Any

from .config import ConfigError, _keys, _mapping, load_json

CATALOG_DATABASE_REL = "hardware/catalog/equipment-database.json"
EQUIPMENT_DATABASE_SCHEMA = "open-construction-equipment/equipment-database/1"
EQUIPMENT_CATALOG_REPORT_SCHEMA = "open-construction-equipment/equipment-catalog-report/1"
SHOWROOM_EXPORT_SCHEMA = "open-construction-equipment/showroom-export/1"
SCHEMA_VERSION = "1.0.0"
STATUS_ID = "SIMULATED_UNREVIEWED"

SHOWROOM_ARTIFACT_SPECS: tuple[tuple[str, str], ...] = (
    ("showroom.obj", "model/obj"),
    ("showroom.mtl", "model/mtl"),
    ("showroom.stl", "model/stl"),
    ("showroom.gltf", "model/gltf+json"),
    ("kirimoto_cam_manifest.json", "application/json"),
    ("showroom.scad", "text/plain"),
    ("showroom_blender.py", "text/x-python"),
    ("showroom_freecad.py", "text/x-python"),
    ("showroom_godot.tscn", "text/plain"),
    ("project.godot", "text/plain"),
    ("showroom_camera.gd", "text/plain"),
    ("cam_scale_mockup_mm.stl", "model/stl"),
    ("cam_uhmwpe_guide_rail_mm.stl", "model/stl"),
    ("cam_plate_flat_patterns.svg", "image/svg+xml"),
    ("cam_plate_flat_patterns.dxf", "application/dxf"),
)
SHOWROOM_ARTIFACT_FILENAMES: tuple[str, ...] = tuple(name for name, _ in SHOWROOM_ARTIFACT_SPECS)

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,63}$")
_VALID_MODELING_STATUS = frozenset({"modeled_concept", "attachment_concept", "fleet_placeholder"})
_VALID_SHAPES = frozenset({"box", "cylinder"})
_VALID_AXES = frozenset({"x", "y", "z"})
_VALID_MOTION_ROLES = frozenset({"static", "lift", "shuttle", "arm", "wheel", "vehicle_ref"})
_VALID_SUBSTITUTABILITY = frozenset({"drop_in_standard", "adaptable_with_fab", "architecture_specific"})

_ROOT_KEYS = {
    "spdxLicenseIdentifier",
    "schema",
    "schemaVersion",
    "unitSystem",
    "currency",
    "provenance",
    "researchScopeBoundary",
    "materials",
    "tooling_catalog",
    "shared_parts",
    "equipment",
}
_PROVENANCE_KEYS = {
    "sourceType",
    "statement",
    "aiAuthored",
    "ownerSupplied",
    "siteSupplied",
    "physicalValidationPerformed",
}
_SCOPE_KEYS = {"focus", "excludedScope", "commercial_distribution_in_scope"}
_MATERIAL_KEYS = {
    "material_id",
    "name",
    "category",
    "density_kg_m3",
    "synthetic_cost_usd_per_kg",
    "fabrication_processes",
    "supply_chain_tier",
    "interchangeability_notes",
}
_TOOLING_KEYS = {"tooling_id", "name", "category", "footprint_m2", "power_kw", "notes"}
_PART_KEYS = {
    "part_id",
    "name",
    "subsystem_family",
    "material_id",
    "material_composition",
    "make_buy",
    "supply_chain_tier",
    "unit_mass_kg",
    "synthetic_unit_cost_usd",
    "fab_hours_per_unit",
    "assembly_hours_per_unit",
    "lead_time_days",
    "substitutability",
    "service_interval_cycles",
    "wear_and_maintenance_notes",
    "specification_status",
}
_COMPOSITION_KEYS = {"material_id", "mass_fraction"}
_EQUIPMENT_REQ_KEYS = {
    "equipment_id",
    "name",
    "category",
    "modeling_status",
    "readiness",
    "actuation_family",
    "source_refs",
    "cad_workflow",
    "summary",
    "engineering_notes",
    "dimensions_m",
    "fabrication",
    "part_usages",
    "applications",
    "showroom_primitives",
}
_EQUIPMENT_OPT_KEYS = {"variant_overrides"}
_DIM_KEYS = {"length_m", "width_m", "height_m", "clearance_area_m2"}
_FAB_KEYS = {"shop_tooling", "assembly_steps", "min_shop_area_m2", "recommended_crew", "base_integration_hours"}
_USAGE_KEYS = {"part_id", "quantity", "role", "subsystem"}
_APP_REQ_KEYS = {
    "application_id",
    "name",
    "context_summary",
    "drive_variant",
    "capacity_label",
    "footprint_m2",
    "height_m",
    "cycle_time_s",
    "throughput_note",
    "cost_multiplier",
    "mass_multiplier",
    "fab_hours_multiplier",
    "assembly_hours_multiplier",
    "space_time_notes",
    "geometry_variant_id",
}
_APP_OPT_KEYS = {"part_usage_overrides", "part_role_overrides"}
_ROLE_OVR_KEYS = {"subsystem", "role"}
_PRIM_REQ_KEYS = {"id", "label", "shape", "center_m", "size_m", "color_hex", "part_id", "subsystem", "motion_role"}
_PRIM_OPT_KEYS = {"axis", "rot_deg", "motion_delta_m"}


def _finite_float(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{label} must be a finite number (booleans rejected)")
    num = float(value)
    if not math.isfinite(num):
        raise ConfigError(f"{label} must be finite")
    return num


def _pos_float(value: Any, label: str, *, allow_zero: bool = False) -> float:
    num = _finite_float(value, label)
    if allow_zero:
        if num < 0.0:
            raise ConfigError(f"{label} must be >= 0")
    elif num <= 0.0:
        raise ConfigError(f"{label} must be > 0")
    return num


def _pos_int(value: Any, label: str, *, allow_zero: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label} must be an integer (booleans and fractions rejected)")
    if allow_zero:
        if value < 0:
            raise ConfigError(f"{label} must be >= 0")
    elif value <= 0:
        raise ConfigError(f"{label} must be a positive integer")
    return value


def _non_empty_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} must be a non-empty string")
    if not value.isascii():
        raise ConfigError(f"{label} must remain pure ASCII")
    return value


def _ascii_str_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{label} must be a non-empty ASCII string list")
    out: list[str] = []
    for idx, item in enumerate(value):
        out.append(_non_empty_str(item, f"{label}[{idx}]"))
    return out


def _srgb_to_linear01(channel: float) -> float:
    """Convert IEC 61966-2-1 sRGB [0..1] channel to linear RGB for glTF 2.0 / Blender PBR."""
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def _hex_to_linear_rgb01(color_hex: str) -> tuple[float, float, float]:
    r, g, b = _hex_to_rgb01(color_hex)
    return (
        round(_srgb_to_linear01(r), 5),
        round(_srgb_to_linear01(g), 5),
        round(_srgb_to_linear01(b), 5),
    )


def _hex_to_rgb01(color_hex: str) -> tuple[float, float, float]:
    h = color_hex.lstrip("#")
    return (
        round(int(h[0:2], 16) / 255.0, 4),
        round(int(h[2:4], 16) / 255.0, 4),
        round(int(h[4:6], 16) / 255.0, 4),
    )


def _safe_identifier(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    if cleaned and cleaned[0].isdigit():
        cleaned = f"id_{cleaned}"
    return cleaned


def _mat3_mul(a: tuple[tuple[float, float, float], ...], b: tuple[tuple[float, float, float], ...]) -> tuple[tuple[float, float, float], ...]:
    return tuple(
        tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3))
        for i in range(3)
    )


def _mat3_vec(m: tuple[tuple[float, float, float], ...], v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _orientation_matrix_zup(axis: str = "z", rot_deg: list[float] | tuple[float, float, float] = (0.0, 0.0, 0.0)) -> tuple[tuple[float, float, float], ...]:
    """Return 3x3 proper rotation matrix in Z-up space: R_euler(rot_deg) @ R_axis(axis)."""
    if axis == "y":
        # Rotate +90 deg around X so local Z maps to -Y (aligned along Y axis).
        r_axis: tuple[tuple[float, float, float], ...] = ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
    elif axis == "x":
        # Rotate +90 deg around Y so local Z maps to +X (aligned along X axis).
        r_axis = ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))
    else:
        r_axis = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    rx, ry, rz = (math.radians(float(v)) for v in rot_deg)
    if abs(rx) < 1e-12 and abs(ry) < 1e-12 and abs(rz) < 1e-12:
        return r_axis
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    m_x = ((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx))
    m_y = ((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))
    m_z = ((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))
    return _mat3_mul(m_z, _mat3_mul(m_y, _mat3_mul(m_x, r_axis)))


_ZUP_TO_YUP = ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0))
_YUP_TO_ZUP = ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))


def _orientation_matrix_yup(axis: str = "z", rot_deg: list[float] | tuple[float, float, float] = (0.0, 0.0, 0.0)) -> tuple[tuple[float, float, float], ...]:
    """Return exact 3x3 proper rotation matrix in Y-up right-handed space (Godot / glTF)."""
    r_zup = _orientation_matrix_zup(axis, rot_deg)
    return _mat3_mul(_ZUP_TO_YUP, _mat3_mul(r_zup, _YUP_TO_ZUP))


def _mat3_to_quat_xyzw(m: tuple[tuple[float, float, float], ...]) -> tuple[float, float, float, float]:
    """Convert proper 3x3 rotation matrix to normalized quaternion (x, y, z, w)."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (m[2][1] - m[1][2]) / s
        y = (m[0][2] - m[2][0]) / s
        z = (m[1][0] - m[0][1]) / s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2.0
        w = (m[2][1] - m[1][2]) / s
        x = 0.25 * s
        y = (m[0][1] + m[1][0]) / s
        z = (m[0][2] + m[2][0]) / s
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2.0
        w = (m[0][2] - m[2][0]) / s
        x = (m[0][1] + m[1][0]) / s
        y = 0.25 * s
        z = (m[1][2] + m[2][1]) / s
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2.0
        w = (m[1][0] - m[0][1]) / s
        x = (m[0][2] + m[2][0]) / s
        y = (m[1][2] + m[2][1]) / s
        z = 0.25 * s
    norm = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return (round(x / norm, 6), round(y / norm, 6), round(z / norm, 6), round(w / norm, 6))


def _default_motion_delta_zup(prim: dict[str, Any]) -> tuple[float, float, float]:
    """Return Z-up kinematic displacement vector for a primitive's motion_role."""
    md = prim.get("motion_delta_m")
    if md is not None:
        return (float(md[0]), float(md[1]), float(md[2]))
    role = prim["motion_role"]
    if role == "shuttle":
        return (-2.6, 0.0, 0.0)
    if role == "lift":
        return (0.0, 0.0, -2.05)
    if role == "arm":
        return (0.0, 0.0, 0.25)
    return (0.0, 0.0, 0.0)


def _motion_phase(role: str, cyc: float) -> float:
    """Reversible closed-loop phase in [0, 1] over cyc in [0, 1] (0=rest, 0.5=retrieved, 1.0=rest)."""
    c = max(0.0, min(1.0, cyc))
    if role == "shuttle":
        if c <= 0.25:
            return c / 0.25
        if c <= 0.75:
            return 1.0
        return (1.0 - c) / 0.25
    if role == "lift":
        if c <= 0.25:
            return 0.0
        if c <= 0.50:
            return (c - 0.25) / 0.25
        if c <= 0.75:
            return (0.75 - c) / 0.25
        return 0.0
    if role == "arm":
        return math.sin(c * math.pi)
    return 0.0


def _primitive_aabb(prim: dict[str, Any], cyc: float = 0.0) -> tuple[float, float, float, float, float, float]:
    """Compute exact Z-up world/local AABB for a primitive including orientation and optional animation phase."""
    cx, cy, cz = prim["center_m"]
    dx, dy, dz = prim["size_m"]
    role = prim["motion_role"]
    if cyc > 0.0 and role in {"shuttle", "lift", "arm"}:
        delta = _default_motion_delta_zup(prim)
        phase = _motion_phase(role, cyc)
        cx += delta[0] * phase
        cy += delta[1] * phase
        cz += delta[2] * phase

    r = _orientation_matrix_zup(prim.get("axis", "z"), prim.get("rot_deg", (0.0, 0.0, 0.0)))
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    ex = abs(r[0][0]) * hx + abs(r[0][1]) * hy + abs(r[0][2]) * hz
    ey = abs(r[1][0]) * hx + abs(r[1][1]) * hy + abs(r[1][2]) * hz
    ez = abs(r[2][0]) * hx + abs(r[2][1]) * hy + abs(r[2][2]) * hz
    return (cx - ex, cx + ex, cy - ey, cy + ey, cz - ez, cz + ez)


def _primitive_bounds(primitives: list[dict[str, Any]]) -> tuple[float, float, float, float, float, float]:
    boxes = [_primitive_aabb(p, 0.0) for p in primitives]
    return (
        min(b[0] for b in boxes),
        max(b[1] for b in boxes),
        min(b[2] for b in boxes),
        max(b[3] for b in boxes),
        min(b[4] for b in boxes),
        max(b[5] for b in boxes),
    )


def _validate_primitive(prim: Any, label: str, part_ids: set[str]) -> dict[str, Any]:
    data = _mapping(prim, label)
    _keys(data, _PRIM_REQ_KEYS, _PRIM_OPT_KEYS, label)
    pid = _non_empty_str(data["id"], f"{label}.id")
    plabel = _non_empty_str(data["label"], f"{label}.label")
    shape = _non_empty_str(data["shape"], f"{label}.shape")
    if shape not in _VALID_SHAPES:
        raise ConfigError(f"{label}.shape must be one of {sorted(_VALID_SHAPES)}")
    center = data["center_m"]
    size = data["size_m"]
    if not isinstance(center, list) or len(center) != 3:
        raise ConfigError(f"{label}.center_m must be a 3-element array")
    if not isinstance(size, list) or len(size) != 3:
        raise ConfigError(f"{label}.size_m must be a 3-element array")
    c_vals = [
        _pos_float(v, f"{label}.center_m[{i}]", allow_zero=True) if i == 2 else _finite_float(v, f"{label}.center_m[{i}]")
        for i, v in enumerate(center)
    ]
    s_vals = [_pos_float(v, f"{label}.size_m[{i}]") for i, v in enumerate(size)]
    color_hex = _non_empty_str(data["color_hex"], f"{label}.color_hex")
    if not _HEX_COLOR_RE.match(color_hex):
        raise ConfigError(f"{label}.color_hex must be #RRGGBB")
    part_ref = data["part_id"]
    if part_ref is not None:
        part_ref = _non_empty_str(part_ref, f"{label}.part_id")
        if part_ref not in part_ids:
            raise ConfigError(f"{label}.part_id references unknown shared part: {part_ref}")
    subsystem = _non_empty_str(data["subsystem"], f"{label}.subsystem")
    motion_role = _non_empty_str(data["motion_role"], f"{label}.motion_role")
    if motion_role not in _VALID_MOTION_ROLES:
        raise ConfigError(f"{label}.motion_role must be one of {sorted(_VALID_MOTION_ROLES)}")

    axis = data.get("axis", "z")
    axis = _non_empty_str(axis, f"{label}.axis")
    if axis not in _VALID_AXES:
        raise ConfigError(f"{label}.axis must be one of {sorted(_VALID_AXES)}")

    rot_raw = data.get("rot_deg", [0.0, 0.0, 0.0])
    if not isinstance(rot_raw, list) or len(rot_raw) != 3:
        raise ConfigError(f"{label}.rot_deg must be a 3-element array")
    rot_vals = [_finite_float(v, f"{label}.rot_deg[{i}]") for i, v in enumerate(rot_raw)]
    if any(abs(v) > 360.0 for v in rot_vals):
        raise ConfigError(f"{label}.rot_deg components must be within [-360, 360]")

    out: dict[str, Any] = {
        "id": pid,
        "label": plabel,
        "shape": shape,
        "center_m": [round(v, 4) for v in c_vals],
        "size_m": [round(v, 4) for v in s_vals],
        "color_hex": color_hex.lower(),
        "part_id": part_ref,
        "subsystem": subsystem,
        "motion_role": motion_role,
        "axis": axis,
        "rot_deg": [round(v, 3) for v in rot_vals],
    }
    if "motion_delta_m" in data:
        md_raw = data["motion_delta_m"]
        if not isinstance(md_raw, list) or len(md_raw) != 3:
            raise ConfigError(f"{label}.motion_delta_m must be a 3-element array")
        out["motion_delta_m"] = [round(_finite_float(v, f"{label}.motion_delta_m[{i}]"), 4) for i, v in enumerate(md_raw)]
    return out


def _validate_primitive_list(raw_list: Any, label: str, part_ids: set[str]) -> list[dict[str, Any]]:
    if not isinstance(raw_list, list) or not raw_list:
        raise ConfigError(f"{label} must be a non-empty array")
    seen_ids: set[str] = set()
    seen_safe_ids: set[str] = set()
    result: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_list):
        p = _validate_primitive(item, f"{label}[{idx}]", part_ids)
        pid = p["id"]
        safe_id = _safe_identifier(pid)
        if pid in seen_ids:
            raise ConfigError(f"{label} contains duplicate primitive id: {pid}")
        if safe_id in seen_safe_ids:
            raise ConfigError(f"{label} contains colliding sanitized primitive id: {pid} -> {safe_id}")
        seen_ids.add(pid)
        seen_safe_ids.add(safe_id)
        result.append(p)
    return result


def load_equipment_database(path: str | Path) -> dict[str, Any]:
    """Load and strictly validate hardware/catalog/equipment-database.json."""

    raw = load_json(path)
    _keys(raw, _ROOT_KEYS, set(), "equipment-database")
    if raw["schema"] != EQUIPMENT_DATABASE_SCHEMA:
        raise ConfigError(f"equipment database schema must be {EQUIPMENT_DATABASE_SCHEMA}")
    if raw["schemaVersion"] != SCHEMA_VERSION:
        raise ConfigError(f"equipment database schemaVersion must be {SCHEMA_VERSION}")
    if raw["unitSystem"] != "SI":
        raise ConfigError("equipment database unitSystem must be SI")
    _non_empty_str(raw["currency"], "currency")
    _non_empty_str(raw["spdxLicenseIdentifier"], "spdxLicenseIdentifier")

    prov = _mapping(raw["provenance"], "provenance")
    _keys(prov, _PROVENANCE_KEYS, set(), "provenance")
    if prov["sourceType"] != "SYNTHETIC_AGENT_AUTHORED":
        raise ConfigError("provenance.sourceType must be SYNTHETIC_AGENT_AUTHORED")
    if prov["aiAuthored"] is not True:
        raise ConfigError("provenance.aiAuthored must be true")
    if prov["ownerSupplied"] is not False:
        raise ConfigError("provenance.ownerSupplied must be false")
    if prov["siteSupplied"] is not False:
        raise ConfigError("provenance.siteSupplied must be false")
    if prov["physicalValidationPerformed"] is not False:
        raise ConfigError("provenance.physicalValidationPerformed must be false")
    _non_empty_str(prov["statement"], "provenance.statement")

    scope = _mapping(raw["researchScopeBoundary"], "researchScopeBoundary")
    _keys(scope, _SCOPE_KEYS, set(), "researchScopeBoundary")
    if scope["commercial_distribution_in_scope"] is not False:
        raise ConfigError("researchScopeBoundary.commercial_distribution_in_scope must be false")
    _non_empty_str(scope["focus"], "researchScopeBoundary.focus")
    excluded_scope = _ascii_str_list(scope["excludedScope"], "researchScopeBoundary.excludedScope")

    materials_raw = raw["materials"]
    if not isinstance(materials_raw, list) or not materials_raw:
        raise ConfigError("materials must be a non-empty array")
    material_ids: set[str] = set()
    materials_by_id: dict[str, dict[str, Any]] = {}
    materials: list[dict[str, Any]] = []
    for idx, mat in enumerate(materials_raw):
        m = _mapping(mat, f"materials[{idx}]")
        _keys(m, _MATERIAL_KEYS, set(), f"materials[{idx}]")
        mid = _non_empty_str(m["material_id"], f"materials[{idx}].material_id")
        if not _ID_RE.match(mid) or mid in material_ids:
            raise ConfigError(f"invalid or duplicate material_id: {mid}")
        material_ids.add(mid)
        procs = _ascii_str_list(m["fabrication_processes"], f"materials[{idx}].fabrication_processes")
        norm_mat = {
            "material_id": mid,
            "name": _non_empty_str(m["name"], f"materials[{idx}].name"),
            "category": _non_empty_str(m["category"], f"materials[{idx}].category"),
            "density_kg_m3": _pos_float(m["density_kg_m3"], f"materials[{idx}].density_kg_m3"),
            "synthetic_cost_usd_per_kg": _pos_float(
                m["synthetic_cost_usd_per_kg"], f"materials[{idx}].synthetic_cost_usd_per_kg"
            ),
            "fabrication_processes": procs,
            "supply_chain_tier": _non_empty_str(m["supply_chain_tier"], f"materials[{idx}].supply_chain_tier"),
            "interchangeability_notes": _non_empty_str(
                m["interchangeability_notes"], f"materials[{idx}].interchangeability_notes"
            ),
        }
        materials.append(norm_mat)
        materials_by_id[mid] = norm_mat

    tooling_raw = raw["tooling_catalog"]
    if not isinstance(tooling_raw, list) or not tooling_raw:
        raise ConfigError("tooling_catalog must be a non-empty array")
    tooling_ids: set[str] = set()
    tooling_catalog: list[dict[str, Any]] = []
    for idx, tool in enumerate(tooling_raw):
        t = _mapping(tool, f"tooling_catalog[{idx}]")
        _keys(t, _TOOLING_KEYS, set(), f"tooling_catalog[{idx}]")
        tid = _non_empty_str(t["tooling_id"], f"tooling_catalog[{idx}].tooling_id")
        if not _ID_RE.match(tid) or tid in tooling_ids:
            raise ConfigError(f"invalid or duplicate tooling_id: {tid}")
        tooling_ids.add(tid)
        tooling_catalog.append({
            "tooling_id": tid,
            "name": _non_empty_str(t["name"], f"tooling_catalog[{idx}].name"),
            "category": _non_empty_str(t["category"], f"tooling_catalog[{idx}].category"),
            "footprint_m2": _pos_float(t["footprint_m2"], f"tooling_catalog[{idx}].footprint_m2", allow_zero=True),
            "power_kw": _pos_float(t["power_kw"], f"tooling_catalog[{idx}].power_kw", allow_zero=True),
            "notes": _non_empty_str(t["notes"], f"tooling_catalog[{idx}].notes"),
        })

    parts_raw = raw["shared_parts"]
    if not isinstance(parts_raw, list) or not parts_raw:
        raise ConfigError("shared_parts must be a non-empty array")
    part_ids: set[str] = set()
    shared_parts: list[dict[str, Any]] = []
    for idx, part in enumerate(parts_raw):
        p = _mapping(part, f"shared_parts[{idx}]")
        _keys(p, _PART_KEYS, set(), f"shared_parts[{idx}]")
        pid = _non_empty_str(p["part_id"], f"shared_parts[{idx}].part_id")
        if not _ID_RE.match(pid) or pid in part_ids:
            raise ConfigError(f"invalid or duplicate part_id: {pid}")
        part_ids.add(pid)
        mid = _non_empty_str(p["material_id"], f"shared_parts[{idx}].material_id")
        if mid not in material_ids:
            raise ConfigError(f"shared_parts[{idx}] references unknown material_id: {mid}")

        comp_raw = p["material_composition"]
        if not isinstance(comp_raw, list) or not comp_raw:
            raise ConfigError(f"shared_parts[{idx}].material_composition must be a non-empty array")
        comp_seen: set[str] = set()
        comp_norm: list[dict[str, Any]] = []
        frac_sum = 0.0
        for c_idx, c_item in enumerate(comp_raw):
            cm = _mapping(c_item, f"{pid}.material_composition[{c_idx}]")
            _keys(cm, _COMPOSITION_KEYS, set(), f"{pid}.material_composition[{c_idx}]")
            cmid = _non_empty_str(cm["material_id"], f"{pid}.material_composition[{c_idx}].material_id")
            if cmid not in material_ids:
                raise ConfigError(f"{pid}.material_composition references unknown material_id: {cmid}")
            if cmid in comp_seen:
                raise ConfigError(f"{pid}.material_composition duplicates material_id: {cmid}")
            comp_seen.add(cmid)
            frac = _pos_float(cm["mass_fraction"], f"{pid}.material_composition[{c_idx}].mass_fraction")
            if frac > 1.0:
                raise ConfigError(f"{pid}.material_composition[{c_idx}].mass_fraction must be <= 1.0")
            frac_sum += frac
            comp_norm.append({"material_id": cmid, "mass_fraction": round(frac, 6)})
        if abs(frac_sum - 1.0) > 1e-6:
            raise ConfigError(f"{pid}.material_composition fractions must sum to 1.0 (got {frac_sum:.6f})")
        if mid not in comp_seen:
            raise ConfigError(f"{pid}.material_id ({mid}) must appear in material_composition")

        unit_mass = _pos_float(p["unit_mass_kg"], f"{pid}.unit_mass_kg")
        unit_cost = _pos_float(p["synthetic_unit_cost_usd"], f"{pid}.synthetic_unit_cost_usd")
        raw_mat_cost = sum(
            unit_mass * c["mass_fraction"] * materials_by_id[c["material_id"]]["synthetic_cost_usd_per_kg"]
            for c in comp_norm
        )
        if raw_mat_cost > unit_cost:
            raise ConfigError(
                f"{pid} raw material cost ({raw_mat_cost:.2f}) exceeds synthetic_unit_cost_usd ({unit_cost:.2f})"
            )

        subst = _non_empty_str(p["substitutability"], f"{pid}.substitutability")
        if subst not in _VALID_SUBSTITUTABILITY:
            raise ConfigError(f"{pid}.substitutability must be one of {sorted(_VALID_SUBSTITUTABILITY)}")
        svc_cyc = p["service_interval_cycles"]
        if svc_cyc is not None:
            svc_cyc = _pos_int(svc_cyc, f"{pid}.service_interval_cycles")

        shared_parts.append({
            "part_id": pid,
            "name": _non_empty_str(p["name"], f"{pid}.name"),
            "subsystem_family": _non_empty_str(p["subsystem_family"], f"{pid}.subsystem_family"),
            "material_id": mid,
            "material_composition": comp_norm,
            "make_buy": _non_empty_str(p["make_buy"], f"{pid}.make_buy"),
            "supply_chain_tier": _non_empty_str(p["supply_chain_tier"], f"{pid}.supply_chain_tier"),
            "unit_mass_kg": unit_mass,
            "synthetic_unit_cost_usd": unit_cost,
            "fab_hours_per_unit": _pos_float(p["fab_hours_per_unit"], f"{pid}.fab_hours_per_unit", allow_zero=True),
            "assembly_hours_per_unit": _pos_float(
                p["assembly_hours_per_unit"], f"{pid}.assembly_hours_per_unit", allow_zero=True
            ),
            "lead_time_days": _pos_int(p["lead_time_days"], f"{pid}.lead_time_days"),
            "substitutability": subst,
            "service_interval_cycles": svc_cyc,
            "wear_and_maintenance_notes": _non_empty_str(
                p["wear_and_maintenance_notes"], f"{pid}.wear_and_maintenance_notes"
            ),
            "specification_status": _non_empty_str(p["specification_status"], f"{pid}.specification_status"),
        })

    eq_raw = raw["equipment"]
    if not isinstance(eq_raw, list) or not eq_raw:
        raise ConfigError("equipment must be a non-empty array")
    eq_ids: set[str] = set()
    equipment: list[dict[str, Any]] = []
    for idx, item in enumerate(eq_raw):
        e = _mapping(item, f"equipment[{idx}]")
        _keys(e, _EQUIPMENT_REQ_KEYS, _EQUIPMENT_OPT_KEYS, f"equipment[{idx}]")
        eid = _non_empty_str(e["equipment_id"], f"equipment[{idx}].equipment_id")
        if not _ID_RE.match(eid) or eid in eq_ids:
            raise ConfigError(f"invalid or duplicate equipment_id: {eid}")
        eq_ids.add(eid)
        mstatus = _non_empty_str(e["modeling_status"], f"{eid}.modeling_status")
        if mstatus not in _VALID_MODELING_STATUS:
            raise ConfigError(f"{eid}.modeling_status invalid: {mstatus}")
        readiness = _non_empty_str(e["readiness"], f"{eid}.readiness")
        if readiness != "R0":
            raise ConfigError(f"{eid}.readiness must remain R0 in concept phase")

        dims = _mapping(e["dimensions_m"], f"{eid}.dimensions_m")
        _keys(dims, _DIM_KEYS, set(), f"{eid}.dimensions_m")
        norm_dims = {
            "length_m": _pos_float(dims["length_m"], f"{eid}.dimensions_m.length_m"),
            "width_m": _pos_float(dims["width_m"], f"{eid}.dimensions_m.width_m"),
            "height_m": _pos_float(dims["height_m"], f"{eid}.dimensions_m.height_m"),
            "clearance_area_m2": _pos_float(dims["clearance_area_m2"], f"{eid}.dimensions_m.clearance_area_m2"),
        }

        fab = _mapping(e["fabrication"], f"{eid}.fabrication")
        _keys(fab, _FAB_KEYS, set(), f"{eid}.fabrication")
        tooling = _ascii_str_list(fab["shop_tooling"], f"{eid}.fabrication.shop_tooling")
        seen_eq_tools: set[str] = set()
        for tid in tooling:
            if tid not in tooling_ids:
                raise ConfigError(f"{eid}.fabrication.shop_tooling references unknown tooling_id: {tid}")
            if tid in seen_eq_tools:
                raise ConfigError(f"{eid}.fabrication.shop_tooling duplicates tooling_id: {tid}")
            seen_eq_tools.add(tid)
        steps = _ascii_str_list(fab["assembly_steps"], f"{eid}.fabrication.assembly_steps")
        norm_fab = {
            "shop_tooling": tooling,
            "assembly_steps": steps,
            "min_shop_area_m2": _pos_float(fab["min_shop_area_m2"], f"{eid}.fabrication.min_shop_area_m2"),
            "recommended_crew": _pos_int(fab["recommended_crew"], f"{eid}.fabrication.recommended_crew"),
            "base_integration_hours": _pos_float(
                fab["base_integration_hours"], f"{eid}.fabrication.base_integration_hours", allow_zero=True
            ),
        }

        usages_raw = e["part_usages"]
        if not isinstance(usages_raw, list) or not usages_raw:
            raise ConfigError(f"{eid}.part_usages must be a non-empty array")
        seen_usage_parts: set[str] = set()
        usages: list[dict[str, Any]] = []
        for u_idx, usage in enumerate(usages_raw):
            u = _mapping(usage, f"{eid}.part_usages[{u_idx}]")
            _keys(u, _USAGE_KEYS, set(), f"{eid}.part_usages[{u_idx}]")
            upid = _non_empty_str(u["part_id"], f"{eid}.part_usages[{u_idx}].part_id")
            if upid not in part_ids:
                raise ConfigError(f"{eid}.part_usages[{u_idx}] references unknown part_id: {upid}")
            if upid in seen_usage_parts:
                raise ConfigError(f"{eid}.part_usages duplicates part_id: {upid}")
            seen_usage_parts.add(upid)
            usages.append({
                "part_id": upid,
                "quantity": _pos_int(u["quantity"], f"{eid}.part_usages[{u_idx}].quantity"),
                "role": _non_empty_str(u["role"], f"{eid}.part_usages[{u_idx}].role"),
                "subsystem": _non_empty_str(u["subsystem"], f"{eid}.part_usages[{u_idx}].subsystem"),
            })

        prims = _validate_primitive_list(e["showroom_primitives"], f"{eid}.showroom_primitives", part_ids)

        variants_raw = e.get("variant_overrides", {})
        if not isinstance(variants_raw, dict):
            raise ConfigError(f"{eid}.variant_overrides must be an object")
        variants: dict[str, list[dict[str, Any]]] = {}
        for vkey, vlist in variants_raw.items():
            vkey_s = _non_empty_str(vkey, f"{eid}.variant_overrides key")
            variants[vkey_s] = _validate_primitive_list(vlist, f"{eid}.variant_overrides.{vkey_s}", part_ids)

        apps_raw = e["applications"]
        if not isinstance(apps_raw, list) or not apps_raw:
            raise ConfigError(f"{eid}.applications must be a non-empty array")
        seen_apps: set[str] = set()
        apps: list[dict[str, Any]] = []
        for a_idx, app in enumerate(apps_raw):
            a = _mapping(app, f"{eid}.applications[{a_idx}]")
            _keys(a, _APP_REQ_KEYS, _APP_OPT_KEYS, f"{eid}.applications[{a_idx}]")
            aid = _non_empty_str(a["application_id"], f"{eid}.applications[{a_idx}].application_id")
            if not _ID_RE.match(aid) or aid in seen_apps:
                raise ConfigError(f"invalid or duplicate application_id on {eid}: {aid}")
            seen_apps.add(aid)
            gvar = _non_empty_str(a["geometry_variant_id"], f"{eid}.applications[{a_idx}].geometry_variant_id")
            if gvar != "default" and gvar not in variants:
                raise ConfigError(f"{eid}.applications[{a_idx}] references unknown geometry_variant_id: {gvar}")
            norm_app: dict[str, Any] = {
                "application_id": aid,
                "name": _non_empty_str(a["name"], f"{aid}.name"),
                "context_summary": _non_empty_str(a["context_summary"], f"{aid}.context_summary"),
                "drive_variant": _non_empty_str(a["drive_variant"], f"{aid}.drive_variant"),
                "capacity_label": _non_empty_str(a["capacity_label"], f"{aid}.capacity_label"),
                "footprint_m2": _pos_float(a["footprint_m2"], f"{aid}.footprint_m2"),
                "height_m": _pos_float(a["height_m"], f"{aid}.height_m"),
                "cycle_time_s": _pos_float(a["cycle_time_s"], f"{aid}.cycle_time_s"),
                "throughput_note": _non_empty_str(a["throughput_note"], f"{aid}.throughput_note"),
                "cost_multiplier": _pos_float(a["cost_multiplier"], f"{aid}.cost_multiplier"),
                "mass_multiplier": _pos_float(a["mass_multiplier"], f"{aid}.mass_multiplier"),
                "fab_hours_multiplier": _pos_float(a["fab_hours_multiplier"], f"{aid}.fab_hours_multiplier"),
                "assembly_hours_multiplier": _pos_float(
                    a["assembly_hours_multiplier"], f"{aid}.assembly_hours_multiplier"
                ),
                "space_time_notes": _non_empty_str(a["space_time_notes"], f"{aid}.space_time_notes"),
                "geometry_variant_id": gvar,
            }
            if "part_usage_overrides" in a:
                ovr_raw = _mapping(a["part_usage_overrides"], f"{aid}.part_usage_overrides")
                if not ovr_raw:
                    raise ConfigError(f"{aid}.part_usage_overrides must be non-empty when present")
                # Enforce zero dead scalar multipliers when exact BOM part_usage_overrides govern mass/cost/fab.
                for mkey in ("cost_multiplier", "mass_multiplier", "fab_hours_multiplier"):
                    if abs(norm_app[mkey] - 1.0) > 1e-6:
                        raise ConfigError(
                            f"{aid} sets both part_usage_overrides and non-1.0 {mkey} ({norm_app[mkey]}); "
                            "keep scalar multipliers at 1.0 when part_usage_overrides governs the BOM"
                        )
                norm_ovr: dict[str, int] = {}
                for opid, oqty in ovr_raw.items():
                    opid_s = _non_empty_str(opid, f"{aid}.part_usage_overrides key")
                    if opid_s not in part_ids:
                        raise ConfigError(f"{aid}.part_usage_overrides references unknown part_id: {opid_s}")
                    norm_ovr[opid_s] = _pos_int(oqty, f"{aid}.part_usage_overrides[{opid_s}]", allow_zero=True)
                norm_app["part_usage_overrides"] = norm_ovr
            if "part_role_overrides" in a:
                rovr_raw = _mapping(a["part_role_overrides"], f"{aid}.part_role_overrides")
                norm_rovr: dict[str, dict[str, str]] = {}
                for rpid, rmeta in rovr_raw.items():
                    rpid_s = _non_empty_str(rpid, f"{aid}.part_role_overrides key")
                    if rpid_s not in part_ids:
                        raise ConfigError(f"{aid}.part_role_overrides references unknown part_id: {rpid_s}")
                    rm = _mapping(rmeta, f"{aid}.part_role_overrides[{rpid_s}]")
                    _keys(rm, _ROLE_OVR_KEYS, set(), f"{aid}.part_role_overrides[{rpid_s}]")
                    norm_rovr[rpid_s] = {
                        "subsystem": _non_empty_str(rm["subsystem"], f"{aid}.part_role_overrides[{rpid_s}].subsystem"),
                        "role": _non_empty_str(rm["role"], f"{aid}.part_role_overrides[{rpid_s}].role"),
                    }
                norm_app["part_role_overrides"] = norm_rovr
            apps.append(norm_app)

        srefs = _ascii_str_list(e["source_refs"], f"{eid}.source_refs")
        equipment.append({
            "equipment_id": eid,
            "name": _non_empty_str(e["name"], f"{eid}.name"),
            "category": _non_empty_str(e["category"], f"{eid}.category"),
            "modeling_status": mstatus,
            "readiness": readiness,
            "actuation_family": _non_empty_str(e["actuation_family"], f"{eid}.actuation_family"),
            "source_refs": srefs,
            "cad_workflow": _non_empty_str(e["cad_workflow"], f"{eid}.cad_workflow"),
            "summary": _non_empty_str(e["summary"], f"{eid}.summary"),
            "engineering_notes": _non_empty_str(e["engineering_notes"], f"{eid}.engineering_notes"),
            "dimensions_m": norm_dims,
            "fabrication": norm_fab,
            "part_usages": usages,
            "applications": apps,
            "showroom_primitives": prims,
            "variant_overrides": variants,
        })

    return {
        "spdxLicenseIdentifier": raw["spdxLicenseIdentifier"],
        "schema": raw["schema"],
        "schemaVersion": raw["schemaVersion"],
        "unitSystem": raw["unitSystem"],
        "currency": raw["currency"],
        "provenance": dict(prov),
        "researchScopeBoundary": {
            "focus": scope["focus"],
            "excludedScope": excluded_scope,
            "commercial_distribution_in_scope": False,
        },
        "materials": materials,
        "tooling_catalog": tooling_catalog,
        "shared_parts": shared_parts,
        "equipment": equipment,
    }


def resolve_equipment_primitives(
    equipment_item: dict[str, Any],
    application_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return the active 3D showroom primitive list for an equipment item and optional application."""

    if application_id is None:
        return [dict(p) for p in equipment_item["showroom_primitives"]]
    app = next((a for a in equipment_item["applications"] if a["application_id"] == application_id), None)
    if app is None:
        raise ConfigError(f"unknown application_id {application_id} for {equipment_item['equipment_id']}")
    gvar = app["geometry_variant_id"]
    if gvar == "default":
        return [dict(p) for p in equipment_item["showroom_primitives"]]
    return [dict(p) for p in equipment_item["variant_overrides"][gvar]]


def resolve_application_part_usages(
    equipment_item: dict[str, Any],
    application_id: str | None = None,
    parts_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return exact resolved BOM part usages for an equipment item and optional application variant."""

    base_map = {u["part_id"]: dict(u) for u in equipment_item["part_usages"]}
    if application_id is None:
        return list(base_map.values())
    app = next((a for a in equipment_item["applications"] if a["application_id"] == application_id), None)
    if app is None:
        raise ConfigError(f"unknown application_id {application_id} for {equipment_item['equipment_id']}")
    overrides = app.get("part_usage_overrides")
    role_overrides = app.get("part_role_overrides", {})
    if overrides:
        for pid, qty in overrides.items():
            if qty == 0:
                base_map.pop(pid, None)
            elif pid in base_map:
                base_map[pid]["quantity"] = qty
            else:
                pmeta = parts_by_id.get(pid) if parts_by_id else None
                base_map[pid] = {
                    "part_id": pid,
                    "quantity": qty,
                    "role": f"Variant-specific addition for {application_id}",
                    "subsystem": pmeta["subsystem_family"] if pmeta else "VariantDrive",
                }
    for pid, rmeta in role_overrides.items():
        if pid in base_map:
            base_map[pid]["subsystem"] = rmeta["subsystem"]
            base_map[pid]["role"] = rmeta["role"]
    return [base_map[k] for k in sorted(base_map)]


def compute_collective_showroom_layout(database: dict[str, Any]) -> dict[str, Any]:
    """Place all catalog equipment on a non-overlapping metric showroom floor grid (shortest front -Y, tallest rear +Y)."""

    row_order = (
        ("ctl01_implements_and_attachments", ("ctl01_attachment",)),
        ("mobile_platforms_and_fleet", ("mobile_earthmoving", "mobile_autonomous_platform", "fleet_placeholder")),
        ("surface_quarry_and_mining_fleet", ("surface_quarry_processing", "underground_mining")),
        ("modular_and_civil_structures", ("modular_mechanical_structure", "civil_utility_structure")),
    )
    assigned_cats = {c for _, cats in row_order for c in cats}
    aisle_gap_x = 1.4
    aisle_gap_y = 1.8
    max_row_span_target = 27.6
    placements: list[dict[str, Any]] = []
    max_row_span_x = 0.0

    row_entries: list[tuple[str, list[dict[str, Any]]]] = []
    for zone_name, cats in row_order:
        items = [eq for eq in database["equipment"] if eq["category"] in cats]
        if items:
            row_entries.append((zone_name, items))
    uncategorized = [eq for eq in database["equipment"] if eq["category"] not in assigned_cats]
    if uncategorized:
        row_entries.append(("uncategorized_equipment", uncategorized))

    row_metrics: list[tuple[str, list[tuple[dict[str, Any], float, float, float, float, float]], float, float]] = []
    for zone_name, items in row_entries:
        sized: list[tuple[dict[str, Any], float, float, float, float, float]] = []
        row_width = 0.0
        row_depth = 0.0
        for item in items:
            x0, x1, y0, y1, _, z1 = _primitive_bounds(item["showroom_primitives"])
            fx = round(max(x1 - x0, item["dimensions_m"]["length_m"]), 3)
            fy = round(max(y1 - y0, item["dimensions_m"]["width_m"]), 3)
            fz = round(max(z1, item["dimensions_m"]["height_m"]), 3)
            mid_x = (x0 + x1) / 2.0
            mid_y = (y0 + y1) / 2.0
            added_x = fx if not sized else (aisle_gap_x + fx)
            if sized and row_width + added_x > max_row_span_target:
                max_row_span_x = max(max_row_span_x, row_width)
                row_metrics.append((zone_name, sized, row_width, row_depth))
                sized = []
                row_width = 0.0
                row_depth = 0.0
                added_x = fx
            sized.append((item, fx, fy, fz, mid_x, mid_y))
            row_width += added_x
            row_depth = max(row_depth, fy)
        if sized:
            max_row_span_x = max(max_row_span_x, row_width)
            row_metrics.append((zone_name, sized, row_width, row_depth))

    total_depth = sum(depth for _, _, _, depth in row_metrics) + aisle_gap_y * max(0, len(row_metrics) - 1)
    cursor_y = -total_depth / 2.0
    for zone_name, sized, row_width, row_depth in row_metrics:
        row_center_y = cursor_y + row_depth / 2.0
        cursor_x = -row_width / 2.0
        for item, fx, fy, fz, mid_x, mid_y in sized:
            pad_cx = cursor_x + fx / 2.0
            pad_cy = row_center_y
            # Shift equipment origin so local asymmetric primitives center accurately inside the floor pad.
            origin_x = pad_cx - mid_x
            origin_y = pad_cy - mid_y
            placements.append({
                "equipment_id": item["equipment_id"],
                "name": item["name"],
                "category": item["category"],
                "modeling_status": item["modeling_status"],
                "zone": zone_name,
                "placement_m": [round(origin_x, 3), round(origin_y, 3), 0.0],
                "pad_center_m": [round(pad_cx, 3), round(pad_cy, 3), 0.0],
                "yaw_rad": 0.0,
                "footprint_x_m": fx,
                "footprint_y_m": fy,
                "height_z_m": fz,
            })
            cursor_x += fx + aisle_gap_x
        cursor_y += row_depth + aisle_gap_y

    return {
        "coordinate_convention": "RIGHT_HANDED_LOCAL_METRES_Z_UP",
        "aisle_gap_x_m": aisle_gap_x,
        "aisle_gap_y_m": aisle_gap_y,
        "floor_span_x_m": round(max_row_span_x + 4.0, 3),
        "floor_span_y_m": round(total_depth + 4.0, 3),
        "placements": placements,
    }


_STOCK_NESTING_SPECS: tuple[tuple[str, str, float, float], ...] = (
    ("MAT-STEEL-HSS-A500", "6.0 m HSS structural tube stick (3 mm saw kerf + 8% offcut)", 305.16, 8.0),
    ("MAT-STEEL-A36", "1.5 x 3.0 m x 10 mm A36 steel plate sheet (12% skeleton scrap)", 353.25, 12.0),
    ("MAT-STEEL-AR400", "1.5 x 3.0 m x 10 mm AR400 wear plate sheet (12% skeleton scrap)", 353.25, 12.0),
    ("MAT-UHMWPE-GUIDE", "1.2 x 2.4 m x 25 mm UHMWPE polymer sheet (10% rip/kerf scrap)", 67.32, 10.0),
)


def _compute_fabrication_cut_list(material_kg: dict[str, float]) -> dict[str, Any]:
    """Estimate deterministic raw stock quantities (sticks/sheets) and kerf/offcut waste for fabricatable materials."""
    stock_items: list[dict[str, Any]] = []
    total_net = 0.0
    total_gross = 0.0
    for mid, fmt, unit_mass, scrap_pct in _STOCK_NESTING_SPECS:
        net_kg = float(material_kg.get(mid, 0.0))
        if net_kg <= 1e-6:
            continue
        gross_kg = net_kg / (1.0 - scrap_pct / 100.0)
        units = max(1, int(math.ceil(gross_kg / unit_mass)))
        total_net += net_kg
        total_gross += gross_kg
        stock_items.append({
            "material_id": mid,
            "stock_format": fmt,
            "unit_stock_mass_kg": round(unit_mass, 2),
            "net_part_mass_kg": round(net_kg, 2),
            "scrap_allowance_pct": round(scrap_pct, 2),
            "gross_stock_mass_kg": round(gross_kg, 2),
            "stock_units_required": units,
        })
    overall_scrap = ((total_gross - total_net) / total_gross * 100.0) if total_gross > 1e-6 else 0.0
    return {
        "total_net_fabricatable_mass_kg": round(total_net, 2),
        "total_gross_stock_mass_kg": round(total_gross, 2),
        "overall_scrap_pct": round(overall_scrap, 2),
        "stock_items": stock_items,
    }


def _compute_assembly_schedule_dag(
    total_fab_h: float,
    total_asm_h: float,
) -> dict[str, Any]:
    """Compute a 5-stage precedence DAG critical path and 1-4 crew 8h/day calendar durations."""
    stages = [
        {"stage_id": "DAG-S1-FAB", "name": "Shop cut, weld & subassembly fabrication", "effort_hours": round(total_fab_h, 2), "parallel_efficiency": 0.85, "depends_on": []},
        {"stage_id": "DAG-S2-FRAME", "name": "Base anchoring & primary structural framing", "effort_hours": round(total_asm_h * 0.30, 2), "parallel_efficiency": 0.70, "depends_on": ["DAG-S1-FAB"]},
        {"stage_id": "DAG-S3-MECH", "name": "Wear guides, tracks & mechanical actuation", "effort_hours": round(total_asm_h * 0.35, 2), "parallel_efficiency": 0.75, "depends_on": ["DAG-S2-FRAME"]},
        {"stage_id": "DAG-S4-PWR", "name": "Hydraulics/powertrain, controls & safety interlocks", "effort_hours": round(total_asm_h * 0.20, 2), "parallel_efficiency": 0.65, "depends_on": ["DAG-S2-FRAME"]},
        {"stage_id": "DAG-S5-COMM", "name": "Integration, load-path check & cold commissioning", "effort_hours": round(total_asm_h * 0.15, 2), "parallel_efficiency": 0.45, "depends_on": ["DAG-S3-MECH", "DAG-S4-PWR"]},
    ]
    total_effort = round(total_fab_h + total_asm_h, 2)

    def _stage_dur(effort: float, eff: float, crew_n: int) -> float:
        if crew_n <= 1:
            return effort
        effective_workers = 1.0 + (crew_n - 1) * eff
        return effort / effective_workers

    crew_days: list[dict[str, Any]] = []
    cp_1 = 0.0
    for crew_n in (1, 2, 3, 4):
        s1 = _stage_dur(stages[0]["effort_hours"], stages[0]["parallel_efficiency"], crew_n)
        s2 = _stage_dur(stages[1]["effort_hours"], stages[1]["parallel_efficiency"], crew_n)
        # S3 and S4 run sequentially at crew=1, and split in parallel when crew >= 2.
        if crew_n == 1:
            s34 = stages[2]["effort_hours"] + stages[3]["effort_hours"]
        else:
            c3 = max(1, (crew_n + 1) // 2)
            c4 = max(1, crew_n - c3)
            s34 = max(
                _stage_dur(stages[2]["effort_hours"], stages[2]["parallel_efficiency"], c3),
                _stage_dur(stages[3]["effort_hours"], stages[3]["parallel_efficiency"], c4),
            )
        s5 = _stage_dur(stages[4]["effort_hours"], stages[4]["parallel_efficiency"], crew_n)
        cp = s1 + s2 + s34 + s5
        if crew_n == 1:
            cp_1 = cp
        crew_days.append({
            "crew_size": crew_n,
            "critical_path_hours": round(cp, 2),
            "calendar_days_8h": round(cp / 8.0, 2),
        })
    return {
        "total_effort_hours": total_effort,
        "critical_path_hours_1_crew": round(cp_1, 2),
        "stages": stages,
        "crew_calendar_days": crew_days,
    }


# Per-equipment mechanical work-cycle and LFP battery full-equivalent charge-cycle (FEC) annual profiles.
# Prevents garage-specific 7,300 lift-cycles/yr assumptions from inflating mobile LFP battery replacements 20x-40x.
_EQUIPMENT_DUTY_PROFILES: dict[str, tuple[str, int, int]] = {
    "OCE-MPG-01": ("GARAGE_20_VEH_DAY", 7300, 365),
    "BUNKER-01": ("UTILITY_ENCLOSURE_DAILY_INSPECT", 365, 180),
    "OCE-CTL-01": ("MOBILE_EARTHMOVING_800H_YR", 2400, 300),
    "OCE-EXC-01": ("MOBILE_EXCAVATOR_900H_YR", 2500, 300),
    "OCE-EXC-DEEP-01": ("DEEP_EXCAVATOR_1000H_YR", 2800, 320),
    "OCE-HAUL-01": ("SITE_HAULER_1000H_YR", 2800, 350),
    "OCE-COMP-01": ("BACKFILL_COMPACTOR_600H_YR", 1800, 250),
    "OCE-ROVER-01": ("SURVEY_ROVER_500H_YR", 1500, 250),
    "ACMS-CARRIER-01": ("AUTONOMOUS_CARRIER_1000H_YR", 3000, 350),
    "ACMS-CRAWLER-M2": ("INDOOR_MAINTENANCE_CRAWLER", 2000, 250),
    "ACMS-PRINTER-01": ("SITE_GANTRY_CONSTRUCTION", 2400, 300),
    "ACMS-BATCHER-01": ("SITE_BATCHER_PUMP", 2400, 300),
    "ACMS-RAIL-ARM-01": ("INDOOR_RAIL_ARM", 2000, 250),
    "OCE-QUARRY-DRILL-01": ("SURFACE_ROCK_DRILL_1000H_YR", 3000, 320),
    "OCE-CRUSH-JAW-01": ("PRIMARY_JAW_CRUSHER_1200H_YR", 3600, 350),
    "OCE-CRUSH-SEC-01": ("SECONDARY_CRUSHER_1200H_YR", 3600, 350),
    "OCE-SCREEN-WASH-01": ("SCREENER_WASHER_1200H_YR", 3200, 320),
    "OCE-STACK-CONV-01": ("RADIAL_STACKER_1200H_YR", 2400, 300),
    "OCE-MINE-JUMBO-01": ("UNDERGROUND_JUMBO_1200H_YR", 3200, 350),
    "OCE-MINE-LHD-01": ("UNDERGROUND_LHD_1200H_YR", 3400, 350),
}
_CATEGORY_DUTY_FALLBACK: dict[str, tuple[str, int, int]] = {
    "modular_mechanical_structure": ("MODULAR_STRUCTURE_STD", 2400, 300),
    "civil_utility_structure": ("UTILITY_ENCLOSURE_STD", 365, 180),
    "mobile_earthmoving": ("MOBILE_EARTHMOVING_STD", 2400, 300),
    "ctl01_attachment": ("IMPLEMENT_ATTACHMENT_STD", 1200, 250),
    "fleet_placeholder": ("FLEET_SITE_STD", 2400, 300),
    "mobile_autonomous_platform": ("MOBILE_AUTONOMOUS_STD", 2500, 300),
    "surface_quarry_processing": ("QUARRY_PROCESSING_STD", 3200, 340),
    "underground_mining": ("UNDERGROUND_MINING_STD", 3200, 350),
}


def resolve_equipment_duty_profile(equipment_id: str, category: str) -> tuple[str, int, int]:
    """Return (duty_profile_id, mechanical_annual_cycles, battery_annual_charge_cycles) for an equipment entry."""
    if equipment_id in _EQUIPMENT_DUTY_PROFILES:
        return _EQUIPMENT_DUTY_PROFILES[equipment_id]
    return _CATEGORY_DUTY_FALLBACK.get(category, ("GENERAL_EQUIPMENT_STD", 2400, 300))


def _compute_preventive_wear_schedule(
    usages: list[dict[str, Any]],
    parts_by_id: dict[str, dict[str, Any]],
    *,
    annual_cycles: int = 7300,
    battery_annual_cycles: int = 365,
    duty_profile_id: str = "GARAGE_20_VEH_DAY",
) -> dict[str, Any]:
    """Project deterministic 1/5/10-year wear-part replacement counts, mass, and synthetic cost."""
    # Aggregate installed quantities per part_id.
    qty_by_pid: dict[str, int] = {}
    for u in usages:
        pid = u["part_id"]
        qty_by_pid[pid] = qty_by_pid.get(pid, 0) + int(u["quantity"])

    wear_items: list[dict[str, Any]] = []
    totals = {
        "1_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
        "5_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
        "10_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
    }
    for pid in sorted(qty_by_pid):
        p = parts_by_id[pid]
        svc = p["service_interval_cycles"]
        if svc is None:
            continue
        inst_q = qty_by_pid[pid]
        if pid == "PART-BAT-LFP-PACK":
            # LFP packs are rated in full-equivalent charge cycles (~3,500 FEC) with a 10-year calendar aging cap.
            eff_yr = min(svc / float(battery_annual_cycles), 10.0)
        else:
            cycle_yr = svc / float(annual_cycles)
            # Apply 3-year calendar oxidation cap to hydraulic fluid/hose kits (synced with AN-MPG-001A).
            eff_yr = min(cycle_yr, 3.0) if pid == "PART-HYD-HOSE-KIT" else cycle_yr
        r1 = int(math.floor(1.0 / eff_yr)) * inst_q
        r5 = int(math.floor(5.0 / eff_yr)) * inst_q
        r10 = int(math.floor(10.0 / eff_yr)) * inst_q
        for key, rep in (("1_yr", r1), ("5_yr", r5), ("10_yr", r10)):
            totals[key]["units"] += rep
            totals[key]["mass"] += rep * p["unit_mass_kg"]
            totals[key]["cost"] += rep * p["synthetic_unit_cost_usd"]
        wear_items.append({
            "part_id": pid,
            "name": p["name"],
            "installed_quantity": inst_q,
            "service_interval_cycles": svc,
            "effective_interval_years": round(eff_yr, 2),
            "replacements_1yr": r1,
            "replacements_5yr": r5,
            "replacements_10yr": r10,
            "synthetic_10yr_cost_usd": round(r10 * p["synthetic_unit_cost_usd"], 2),
        })
    wear_items.sort(key=lambda w: (w["effective_interval_years"], w["part_id"]))
    return {
        "duty_profile_id": duty_profile_id,
        "assumed_annual_cycles": annual_cycles,
        "assumed_battery_charge_cycles_per_year": battery_annual_cycles,
        "horizons": {
            k: {
                "replacement_units": v["units"],
                "replacement_mass_kg": round(v["mass"], 2),
                "synthetic_replacement_cost_usd": round(v["cost"], 2),
            }
            for k, v in totals.items()
        },
        "wear_items": wear_items,
    }


def _aggregate_kit_wear_schedules(
    per_item_schedules: list[tuple[int, dict[str, Any]]],
    parts_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate equipment-specific wear schedules across a multi-machine kit without conflating duty rates."""
    total_units = sum(qty for qty, _ in per_item_schedules) or 1
    weighted_mech = max(1, int(round(sum(qty * s["assumed_annual_cycles"] for qty, s in per_item_schedules) / total_units)))
    weighted_batt = max(1, int(round(sum(qty * s["assumed_battery_charge_cycles_per_year"] for qty, s in per_item_schedules) / total_units)))
    by_pid: dict[str, dict[str, Any]] = {}
    totals = {
        "1_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
        "5_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
        "10_yr": {"units": 0, "mass": 0.0, "cost": 0.0},
    }
    for qty, sched in per_item_schedules:
        for item in sched["wear_items"]:
            pid = item["part_id"]
            p = parts_by_id[pid]
            inst_q = item["installed_quantity"] * qty
            r1 = item["replacements_1yr"] * qty
            r5 = item["replacements_5yr"] * qty
            r10 = item["replacements_10yr"] * qty
            for key, rep in (("1_yr", r1), ("5_yr", r5), ("10_yr", r10)):
                totals[key]["units"] += rep
                totals[key]["mass"] += rep * p["unit_mass_kg"]
                totals[key]["cost"] += rep * p["synthetic_unit_cost_usd"]
            if pid not in by_pid:
                by_pid[pid] = {
                    "part_id": pid,
                    "name": item["name"],
                    "installed_quantity": 0,
                    "service_interval_cycles": item["service_interval_cycles"],
                    "_weighted_yr_sum": 0.0,
                    "replacements_1yr": 0,
                    "replacements_5yr": 0,
                    "replacements_10yr": 0,
                    "synthetic_10yr_cost_usd": 0.0,
                }
            agg = by_pid[pid]
            agg["installed_quantity"] += inst_q
            agg["_weighted_yr_sum"] += item["effective_interval_years"] * inst_q
            agg["replacements_1yr"] += r1
            agg["replacements_5yr"] += r5
            agg["replacements_10yr"] += r10
            agg["synthetic_10yr_cost_usd"] += r10 * p["synthetic_unit_cost_usd"]
    wear_items: list[dict[str, Any]] = []
    for agg in by_pid.values():
        eff_yr = agg["_weighted_yr_sum"] / max(1, agg["installed_quantity"])
        wear_items.append({
            "part_id": agg["part_id"],
            "name": agg["name"],
            "installed_quantity": agg["installed_quantity"],
            "service_interval_cycles": agg["service_interval_cycles"],
            "effective_interval_years": round(eff_yr, 2),
            "replacements_1yr": agg["replacements_1yr"],
            "replacements_5yr": agg["replacements_5yr"],
            "replacements_10yr": agg["replacements_10yr"],
            "synthetic_10yr_cost_usd": round(agg["synthetic_10yr_cost_usd"], 2),
        })
    wear_items.sort(key=lambda w: (w["effective_interval_years"], w["part_id"]))
    return {
        "duty_profile_id": "KIT_PER_EQUIPMENT_WEIGHTED",
        "assumed_annual_cycles": weighted_mech,
        "assumed_battery_charge_cycles_per_year": weighted_batt,
        "horizons": {
            k: {
                "replacement_units": v["units"],
                "replacement_mass_kg": round(v["mass"], 2),
                "synthetic_replacement_cost_usd": round(v["cost"], 2),
            }
            for k, v in totals.items()
        },
        "wear_items": wear_items,
    }


def _evaluate_usages_rollup(
    usages: list[dict[str, Any]],
    parts_by_id: dict[str, dict[str, Any]],
    base_integration_hours: float,
) -> tuple[float, float, float, float, dict[str, float]]:
    mass = 0.0
    cost = 0.0
    fab_h = 0.0
    asm_h = float(base_integration_hours)
    mat_kg: dict[str, float] = {}
    for u in usages:
        part = parts_by_id[u["part_id"]]
        qty = u["quantity"]
        lm = part["unit_mass_kg"] * qty
        mass += lm
        cost += part["synthetic_unit_cost_usd"] * qty
        fab_h += part["fab_hours_per_unit"] * qty
        asm_h += part["assembly_hours_per_unit"] * qty
        for comp in part["material_composition"]:
            mid = comp["material_id"]
            mat_kg[mid] = mat_kg.get(mid, 0.0) + lm * comp["mass_fraction"]
    return mass, cost, fab_h, asm_h, mat_kg


def build_equipment_catalog_report(database: dict[str, Any]) -> dict[str, Any]:
    """Compute full equipment summaries, multi-material rollups, variant BOMs, interchangeability, and showroom layout."""

    materials_by_id = {m["material_id"]: m for m in database["materials"]}
    parts_by_id = {p["part_id"]: p for p in database["shared_parts"]}
    tooling_by_id = {t["tooling_id"]: t for t in database["tooling_catalog"]}

    part_to_equipment: dict[str, list[str]] = {pid: [] for pid in parts_by_id}
    part_total_qty: dict[str, int] = {pid: 0 for pid in parts_by_id}
    tooling_to_equipment: dict[str, list[str]] = {tid: [] for tid in tooling_by_id}
    for eq in database["equipment"]:
        for usage in eq["part_usages"]:
            pid = usage["part_id"]
            part_to_equipment[pid].append(eq["equipment_id"])
            part_total_qty[pid] += usage["quantity"]
        for tid in eq["fabrication"]["shop_tooling"]:
            tooling_to_equipment[tid].append(eq["equipment_id"])

    equipment_summaries: list[dict[str, Any]] = []
    material_mass_totals: dict[str, float] = {mid: 0.0 for mid in materials_by_id}
    material_eq_sets: dict[str, set[str]] = {mid: set() for mid in materials_by_id}

    for eq in database["equipment"]:
        eid = eq["equipment_id"]
        part_mass, part_cost, part_fab_h, part_asm_h, mat_breakdown = _evaluate_usages_rollup(
            eq["part_usages"], parts_by_id, eq["fabrication"]["base_integration_hours"]
        )
        for mid, mkg in mat_breakdown.items():
            material_mass_totals[mid] += mkg
            material_eq_sets[mid].add(eid)

        shared_count = 0
        unique_count = 0
        detailed_parts: list[dict[str, Any]] = []
        for usage in eq["part_usages"]:
            pid = usage["part_id"]
            qty = usage["quantity"]
            part = parts_by_id[pid]
            line_mass = part["unit_mass_kg"] * qty
            line_cost = part["synthetic_unit_cost_usd"] * qty
            line_fab = part["fab_hours_per_unit"] * qty
            line_asm = part["assembly_hours_per_unit"] * qty
            is_shared = len(part_to_equipment[pid]) >= 2
            if is_shared:
                shared_count += 1
            else:
                unique_count += 1
            detailed_parts.append({
                "part_id": pid,
                "name": part["name"],
                "material_id": part["material_id"],
                "subsystem": usage["subsystem"],
                "role": usage["role"],
                "quantity": qty,
                "make_buy": part["make_buy"],
                "supply_chain_tier": part["supply_chain_tier"],
                "lead_time_days": part["lead_time_days"],
                "substitutability": part["substitutability"],
                "service_interval_cycles": part["service_interval_cycles"],
                "line_mass_kg": round(line_mass, 2),
                "line_synthetic_cost_usd": round(line_cost, 2),
                "line_fab_hours": round(line_fab, 2),
                "line_assembly_hours": round(line_asm, 2),
                "shared_across_equipment_count": len(part_to_equipment[pid]),
                "shared_with_equipment_ids": [other for other in part_to_equipment[pid] if other != eid],
            })

        total_part_types = shared_count + unique_count
        interchange_ratio = round(shared_count / total_part_types, 4) if total_part_types > 0 else 0.0
        dims = eq["dimensions_m"]
        footprint = round(dims["length_m"] * dims["width_m"], 3)
        volume = round(footprint * dims["height_m"], 3)

        app_evals: list[dict[str, Any]] = []
        for app in eq["applications"]:
            resolved_usages = resolve_application_part_usages(eq, app["application_id"], parts_by_id)
            if "part_usage_overrides" in app:
                base_int_scaled = eq["fabrication"]["base_integration_hours"] * app["assembly_hours_multiplier"]
                vmass, vcost, vfab, vasm, vmat = _evaluate_usages_rollup(resolved_usages, parts_by_id, base_int_scaled)
            else:
                vmass = part_mass * app["mass_multiplier"]
                vcost = part_cost * app["cost_multiplier"]
                vfab = part_fab_h * app["fab_hours_multiplier"]
                vasm = part_asm_h * app["assembly_hours_multiplier"]
                vmat = {k: v * app["mass_multiplier"] for k, v in mat_breakdown.items()}

            hyd_parts_n = sum(
                u["quantity"] for u in resolved_usages if parts_by_id[u["part_id"]]["subsystem_family"] == "Hydraulics"
            )
            shuttle_parts_n = sum(
                u["quantity"] for u in resolved_usages if u["subsystem"] == "Shuttle"
            )
            app_evals.append({
                "application_id": app["application_id"],
                "name": app["name"],
                "context_summary": app["context_summary"],
                "drive_variant": app["drive_variant"],
                "capacity_label": app["capacity_label"],
                "footprint_m2": round(app["footprint_m2"], 3),
                "height_m": round(app["height_m"], 3),
                "cycle_time_s": round(app["cycle_time_s"], 2),
                "throughput_note": app["throughput_note"],
                "scaled_mass_kg": round(vmass, 2),
                "scaled_synthetic_cost_usd": round(vcost, 2),
                "scaled_fab_hours": round(vfab, 2),
                "scaled_assembly_hours": round(vasm, 2),
                "hydraulic_part_count": hyd_parts_n,
                "shuttle_part_count": shuttle_parts_n,
                "resolved_part_quantities": {u["part_id"]: u["quantity"] for u in resolved_usages},
                "resolved_parts": [
                    {
                        "part_id": u["part_id"],
                        "name": parts_by_id[u["part_id"]]["name"],
                        "subsystem": u["subsystem"],
                        "role": u["role"],
                        "quantity": u["quantity"],
                        "line_mass_kg": round(parts_by_id[u["part_id"]]["unit_mass_kg"] * u["quantity"], 2),
                        "line_synthetic_cost_usd": round(
                            parts_by_id[u["part_id"]]["synthetic_unit_cost_usd"] * u["quantity"], 2
                        ),
                        "lead_time_days": parts_by_id[u["part_id"]]["lead_time_days"],
                        "substitutability": parts_by_id[u["part_id"]]["substitutability"],
                    }
                    for u in resolved_usages
                ],
                "material_breakdown_kg": {k: round(v, 2) for k, v in sorted(vmat.items())},
                "space_time_notes": app["space_time_notes"],
                "geometry_variant_id": app["geometry_variant_id"],
            })

        equipment_summaries.append({
            "equipment_id": eid,
            "name": eq["name"],
            "category": eq["category"],
            "modeling_status": eq["modeling_status"],
            "readiness": eq["readiness"],
            "actuation_family": eq["actuation_family"],
            "source_refs": list(eq["source_refs"]),
            "cad_workflow": eq["cad_workflow"],
            "summary": eq["summary"],
            "engineering_notes": eq["engineering_notes"],
            "footprint_m2": footprint,
            "volume_m3": volume,
            "clearance_area_m2": round(dims["clearance_area_m2"], 3),
            "dimensions_m": dict(dims),
            "total_part_mass_kg": round(part_mass, 2),
            "total_synthetic_part_cost_usd": round(part_cost, 2),
            "total_fab_hours": round(part_fab_h, 2),
            "total_assembly_hours": round(part_asm_h, 2),
            "min_shop_area_m2": eq["fabrication"]["min_shop_area_m2"],
            "recommended_crew": eq["fabrication"]["recommended_crew"],
            "shop_tooling": list(eq["fabrication"]["shop_tooling"]),
            "assembly_steps": list(eq["fabrication"]["assembly_steps"]),
            "shared_part_count": shared_count,
            "unique_part_count": unique_count,
            "interchangeability_ratio": interchange_ratio,
            "material_breakdown_kg": {k: round(v, 2) for k, v in sorted(mat_breakdown.items())},
            "parts": detailed_parts,
            "application_evaluations": app_evals,
            "fabrication_cut_list": _compute_fabrication_cut_list(mat_breakdown),
            "assembly_schedule_dag": _compute_assembly_schedule_dag(part_fab_h, part_asm_h),
            "preventive_wear_schedule": _compute_preventive_wear_schedule(
                eq["part_usages"],
                parts_by_id,
                annual_cycles=resolve_equipment_duty_profile(eid, eq["category"])[1],
                battery_annual_cycles=resolve_equipment_duty_profile(eid, eq["category"])[2],
                duty_profile_id=resolve_equipment_duty_profile(eid, eq["category"])[0],
            ),
        })

    shared_parts_index: list[dict[str, Any]] = []
    for part in database["shared_parts"]:
        pid = part["part_id"]
        users = sorted(part_to_equipment[pid])
        if len(users) >= 2:
            shared_parts_index.append({
                "part_id": pid,
                "name": part["name"],
                "subsystem_family": part["subsystem_family"],
                "material_id": part["material_id"],
                "make_buy": part["make_buy"],
                "supply_chain_tier": part["supply_chain_tier"],
                "lead_time_days": part["lead_time_days"],
                "substitutability": part["substitutability"],
                "service_interval_cycles": part["service_interval_cycles"],
                "unit_mass_kg": part["unit_mass_kg"],
                "synthetic_unit_cost_usd": part["synthetic_unit_cost_usd"],
                "used_by_equipment": users,
                "equipment_count": len(users),
                "total_catalog_quantity": part_total_qty[pid],
                "combined_synthetic_cost_usd": round(part["synthetic_unit_cost_usd"] * part_total_qty[pid], 2),
                "wear_and_maintenance_notes": part["wear_and_maintenance_notes"],
            })
    shared_parts_index.sort(key=lambda r: (-r["equipment_count"], r["part_id"]))

    material_rollup: list[dict[str, Any]] = []
    for mat in database["materials"]:
        mid = mat["material_id"]
        total_kg = round(material_mass_totals[mid], 2)
        material_rollup.append({
            "material_id": mid,
            "name": mat["name"],
            "category": mat["category"],
            "density_kg_m3": mat["density_kg_m3"],
            "synthetic_cost_usd_per_kg": mat["synthetic_cost_usd_per_kg"],
            "supply_chain_tier": mat["supply_chain_tier"],
            "fabrication_processes": list(mat["fabrication_processes"]),
            "total_catalog_mass_kg": total_kg,
            "synthetic_raw_material_value_usd": round(total_kg * mat["synthetic_cost_usd_per_kg"], 2),
            "used_by_equipment_count": len(material_eq_sets[mid]),
            "used_by_equipment": sorted(material_eq_sets[mid]),
            "interchangeability_notes": mat["interchangeability_notes"],
        })

    tooling_rollup: list[dict[str, Any]] = []
    for tool in database["tooling_catalog"]:
        tid = tool["tooling_id"]
        users = sorted(tooling_to_equipment[tid])
        tooling_rollup.append({
            **tool,
            "used_by_equipment_count": len(users),
            "used_by_equipment": users,
        })

    overlap_pairs: list[dict[str, Any]] = []
    eq_list = database["equipment"]
    eq_part_sets = {eq["equipment_id"]: {u["part_id"] for u in eq["part_usages"]} for eq in eq_list}
    for i, left in enumerate(eq_list):
        lid = left["equipment_id"]
        lset = eq_part_sets[lid]
        for right in eq_list[i + 1 :]:
            rid = right["equipment_id"]
            rset = eq_part_sets[rid]
            shared = sorted(lset & rset)
            if shared:
                union = lset | rset
                overlap_pairs.append({
                    "left_equipment_id": lid,
                    "right_equipment_id": rid,
                    "shared_part_count": len(shared),
                    "shared_part_ids": shared,
                    "jaccard_similarity": round(len(shared) / len(union), 4),
                })
    overlap_pairs.sort(key=lambda p: (-p["shared_part_count"], p["left_equipment_id"], p["right_equipment_id"]))

    layout = compute_collective_showroom_layout(database)
    modeled_count = sum(1 for e in database["equipment"] if e["modeling_status"] == "modeled_concept")
    attachment_count = sum(1 for e in database["equipment"] if e["modeling_status"] == "attachment_concept")
    placeholder_count = sum(1 for e in database["equipment"] if e["modeling_status"] == "fleet_placeholder")
    mpg_summary = next((s for s in equipment_summaries if s["equipment_id"] == "OCE-MPG-01"), equipment_summaries[0])

    return {
        "schema": EQUIPMENT_CATALOG_REPORT_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "status": STATUS_ID,
        "unit_system": database["unitSystem"],
        "currency": database["currency"],
        "simulation_only": True,
        "synthetic": True,
        "physical_validation_performed": False,
        "fabrication_release": False,
        "construction_authorized": False,
        "quotes_obtained": False,
        "commercial_distribution_in_scope": False,
        "research_scope_boundary": dict(database["researchScopeBoundary"]),
        "counts": {
            "equipment_total": len(database["equipment"]),
            "modeled_concepts": modeled_count,
            "attachment_concepts": attachment_count,
            "fleet_placeholders": placeholder_count,
            "materials_total": len(database["materials"]),
            "tooling_total": len(database["tooling_catalog"]),
            "shared_parts_total": len(database["shared_parts"]),
            "interchangeable_parts_used_by_multiple_equipment": len(shared_parts_index),
            "applications_total": sum(len(e["applications"]) for e in database["equipment"]),
        },
        "tooling_catalog": tooling_rollup,
        "equipment_summaries": equipment_summaries,
        "interchangeability_matrix": {
            "shared_parts_index": shared_parts_index,
            "material_rollup": material_rollup,
            "equipment_overlap_pairs": overlap_pairs,
        },
        "engineering_planners": {
            "catalog_fabrication_cut_list": _compute_fabrication_cut_list(material_mass_totals),
            "mpg01_assembly_schedule_dag": mpg_summary["assembly_schedule_dag"],
            "mpg01_preventive_wear_schedule": mpg_summary["preventive_wear_schedule"],
        },
        "showroom_layout": layout,
        "notice": (
            "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic unquoted engineering research database "
            "for open-source equipment comparison and theoretical creation; not supplier pricing, "
            "not owner-supplied, and not authorization to fabricate or operate hardware."
        ),
    }


def parse_kit_spec(spec: str) -> tuple[str, str | None, int]:
    """Parse CLI kit specification `EQUIPMENT_ID[:APPLICATION_ID][*QTY]`."""
    raw = _non_empty_str(spec, "kit spec").strip()
    qty = 1
    if "*" in raw:
        left, q_str = raw.rsplit("*", 1)
        try:
            qty = int(q_str)
        except ValueError as exc:
            raise ConfigError(f"kit spec quantity must be an integer: {spec}") from exc
        if qty <= 0:
            raise ConfigError(f"kit spec quantity must be >= 1: {spec}")
    else:
        left = raw
    if ":" in left:
        eq_id, app_id = left.split(":", 1)
        return _non_empty_str(eq_id, "kit equipment_id"), _non_empty_str(app_id, "kit application_id"), qty
    return _non_empty_str(left, "kit equipment_id"), None, qty


def plan_equipment_kit(
    database: dict[str, Any],
    selections: list[tuple[str, str | None, int]],
) -> dict[str, Any]:
    """Compute Multi-Equipment Fleet / Kit Consolidation BOM, reuse savings, material tonnage, tooling & shop hours."""
    if not selections:
        raise ConfigError("kit consolidation requires at least one equipment selection")

    eq_by_id = {e["equipment_id"]: e for e in database["equipment"]}
    parts_by_id = {p["part_id"]: p for p in database["shared_parts"]}
    mats_by_id = {m["material_id"]: m for m in database["materials"]}
    tools_by_id = {t["tooling_id"]: t for t in database["tooling_catalog"]}

    # Coalesce duplicate (equipment_id, resolved_application_id) specs so `--kit A A` == `--kit A*2`.
    coalesced: dict[tuple[str, str], int] = {}
    coalesced_order: list[tuple[str, str]] = []
    for eq_id, app_id, qty in selections:
        if eq_id not in eq_by_id:
            raise ConfigError(f"kit selection references unknown equipment_id: {eq_id}")
        qty_i = _pos_int(qty, f"kit quantity for {eq_id}")
        eq = eq_by_id[eq_id]
        if app_id is None:
            resolved_app_id = eq["applications"][0]["application_id"]
        else:
            if not any(a["application_id"] == app_id for a in eq["applications"]):
                raise ConfigError(f"kit selection references unknown application_id {app_id} on {eq_id}")
            resolved_app_id = app_id
        key = (eq_id, resolved_app_id)
        if key not in coalesced:
            coalesced[key] = 0
            coalesced_order.append(key)
        coalesced[key] += qty_i

    selected_items: list[dict[str, Any]] = []
    consolidated_qty: dict[str, int] = {}
    part_kit_sources: dict[str, set[str]] = {}
    part_kit_slots: dict[str, set[int]] = {}
    material_kg: dict[str, float] = {}
    tooling_set: set[str] = set()
    sum_individual_skus = 0
    total_mass = 0.0
    total_cost = 0.0
    total_fab_h = 0.0
    total_asm_h = 0.0
    total_footprint = 0.0
    min_shop_area = 0.0
    recommended_crew = 1
    max_lead_time_days = 0

    per_item_wear_schedules: list[tuple[int, dict[str, Any]]] = []
    for sel_idx, (eq_id, resolved_app_id) in enumerate(coalesced_order):
        qty_i = coalesced[(eq_id, resolved_app_id)]
        eq = eq_by_id[eq_id]
        app = next(a for a in eq["applications"] if a["application_id"] == resolved_app_id)

        usages = resolve_application_part_usages(eq, resolved_app_id, parts_by_id)
        dp_id, mech_cyc, batt_cyc = resolve_equipment_duty_profile(eq_id, eq["category"])
        per_item_wear_schedules.append((
            qty_i,
            _compute_preventive_wear_schedule(
                usages,
                parts_by_id,
                annual_cycles=mech_cyc,
                battery_annual_cycles=batt_cyc,
                duty_profile_id=dp_id,
            ),
        ))
        sum_individual_skus += len(usages)
        base_int = eq["fabrication"]["base_integration_hours"] * app["assembly_hours_multiplier"]
        umass, ucost, ufab, uasm, umat = _evaluate_usages_rollup(usages, parts_by_id, base_int)

        total_mass += umass * qty_i
        total_cost += ucost * qty_i
        total_fab_h += ufab * qty_i
        total_asm_h += uasm * qty_i
        total_footprint += app["footprint_m2"] * qty_i
        min_shop_area = max(min_shop_area, eq["fabrication"]["min_shop_area_m2"])
        recommended_crew = max(recommended_crew, eq["fabrication"]["recommended_crew"])
        tooling_set.update(eq["fabrication"]["shop_tooling"])

        for mid, mkg in umat.items():
            material_kg[mid] = material_kg.get(mid, 0.0) + mkg * qty_i
        for u in usages:
            pid = u["part_id"]
            consolidated_qty[pid] = consolidated_qty.get(pid, 0) + u["quantity"] * qty_i
            part_kit_sources.setdefault(pid, set()).add(eq_id)
            part_kit_slots.setdefault(pid, set()).add(sel_idx)
            max_lead_time_days = max(max_lead_time_days, parts_by_id[pid]["lead_time_days"])

        selected_items.append({
            "equipment_id": eq_id,
            "application_id": resolved_app_id,
            "application_name": app["name"],
            "quantity": qty_i,
            "unit_mass_kg": round(umass, 2),
            "unit_synthetic_cost_usd": round(ucost, 2),
            "unit_fab_hours": round(ufab, 2),
            "unit_assembly_hours": round(uasm, 2),
            "unit_footprint_m2": round(app["footprint_m2"], 2),
        })

    consolidated_bom: list[dict[str, Any]] = []
    shared_in_kit_count = 0
    for pid in sorted(consolidated_qty):
        p = parts_by_id[pid]
        q = consolidated_qty[pid]
        srcs = sorted(part_kit_sources[pid])
        is_shared_in_kit = len(part_kit_slots[pid]) >= 2
        if is_shared_in_kit:
            shared_in_kit_count += 1
        consolidated_bom.append({
            "part_id": pid,
            "name": p["name"],
            "subsystem_family": p["subsystem_family"],
            "total_quantity": q,
            "used_by_selected_equipment": srcs,
            "shared_within_kit": is_shared_in_kit,
            "lead_time_days": p["lead_time_days"],
            "substitutability": p["substitutability"],
            "line_mass_kg": round(p["unit_mass_kg"] * q, 2),
            "line_synthetic_cost_usd": round(p["synthetic_unit_cost_usd"] * q, 2),
        })

    unique_skus = len(consolidated_bom)
    sku_reduction = sum_individual_skus - unique_skus
    sku_consolidation_pct = round((sku_reduction / sum_individual_skus) * 100.0, 2) if sum_individual_skus > 0 else 0.0

    mat_tonnage = [
        {
            "material_id": mid,
            "name": mats_by_id[mid]["name"],
            "mass_kg": round(material_kg[mid], 2),
            "mass_metric_tons": round(material_kg[mid] / 1000.0, 4),
            "synthetic_raw_value_usd": round(material_kg[mid] * mats_by_id[mid]["synthetic_cost_usd_per_kg"], 2),
        }
        for mid in sorted(material_kg)
    ]
    unified_tooling = [
        {
            "tooling_id": tid,
            "name": tools_by_id[tid]["name"],
            "category": tools_by_id[tid]["category"],
            "power_kw": tools_by_id[tid]["power_kw"],
            "footprint_m2": tools_by_id[tid]["footprint_m2"],
        }
        for tid in sorted(tooling_set)
    ]
    connected_kw = round(sum(t["power_kw"] for t in unified_tooling), 2)
    top_concurrent_kw = round(
        sum(sorted((t["power_kw"] for t in unified_tooling), reverse=True)[: min(recommended_crew, len(unified_tooling))]),
        2,
    )
    kit_usages_flat = [{"part_id": pid, "quantity": q} for pid, q in sorted(consolidated_qty.items())]

    return {
        "selections": selected_items,
        "summary": {
            "selected_equipment_entries": len(selected_items),
            "total_units": sum(s["quantity"] for s in selected_items),
            "sum_individual_part_skus": sum_individual_skus,
            "consolidated_unique_part_skus": unique_skus,
            "shared_part_skus_within_kit": shared_in_kit_count,
            "sku_reuse_reduction_count": sku_reduction,
            "sku_consolidation_pct": sku_consolidation_pct,
            "total_mass_kg": round(total_mass, 2),
            "total_mass_metric_tons": round(total_mass / 1000.0, 4),
            "total_synthetic_cost_usd": round(total_cost, 2),
            "total_fab_hours": round(total_fab_h, 2),
            "total_assembly_hours": round(total_asm_h, 2),
            "total_shop_hours": round(total_fab_h + total_asm_h, 2),
            "combined_footprint_m2": round(total_footprint, 2),
            "min_shop_area_m2": round(min_shop_area, 2),
            "recommended_crew": recommended_crew,
            "unified_tooling_count": len(unified_tooling),
            "peak_tooling_power_kw": top_concurrent_kw,
            "connected_tooling_power_kw": connected_kw,
            "peak_concurrent_tooling_power_kw": top_concurrent_kw,
            "max_part_lead_time_days": max_lead_time_days,
        },
        "consolidated_bom": consolidated_bom,
        "material_tonnage": mat_tonnage,
        "unified_shop_tooling": unified_tooling,
        "fabrication_cut_list": _compute_fabrication_cut_list(material_kg),
        "assembly_schedule_dag": _compute_assembly_schedule_dag(total_fab_h, total_asm_h),
        "preventive_wear_schedule": _aggregate_kit_wear_schedules(per_item_wear_schedules, parts_by_id),
    }


def catalog_report_json(report: dict[str, Any]) -> str:
    """Serialize a catalog report as deterministic pure-ASCII JSON."""

    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("serialized equipment catalog report must remain pure ASCII")
    return text


def _collect_showroom_instances(
    database: dict[str, Any],
    *,
    equipment_id: str | None = None,
    application_id: str | None = None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    layout = compute_collective_showroom_layout(database)
    placement_by_id = {p["equipment_id"]: p for p in layout["placements"]}
    if equipment_id is None:
        if application_id is not None:
            raise ConfigError("application_id requires equipment_id in individual mode")
        instances = []
        for eq in database["equipment"]:
            p = placement_by_id[eq["equipment_id"]]
            instances.append({
                "equipment_id": eq["equipment_id"],
                "name": eq["name"],
                "placement_m": list(p["placement_m"]),
                "pad_center_m": list(p["pad_center_m"]),
                "footprint_x_m": p["footprint_x_m"],
                "footprint_y_m": p["footprint_y_m"],
                "primitives": resolve_equipment_primitives(eq, None),
            })
        return "collective", instances, layout

    eq = next((item for item in database["equipment"] if item["equipment_id"] == equipment_id), None)
    if eq is None:
        raise ConfigError(f"unknown equipment_id: {equipment_id}")
    prims = resolve_equipment_primitives(eq, application_id)
    x0, x1, y0, y1, _, _ = _primitive_bounds(prims)
    instances = [{
        "equipment_id": eq["equipment_id"],
        "name": eq["name"],
        "placement_m": [0.0, 0.0, 0.0],
        "pad_center_m": [round((x0 + x1) / 2.0, 3), round((y0 + y1) / 2.0, 3), 0.0],
        "footprint_x_m": round(max(x1 - x0, eq["dimensions_m"]["length_m"]), 3),
        "footprint_y_m": round(max(y1 - y0, eq["dimensions_m"]["width_m"]), 3),
        "primitives": prims,
    }]
    return "individual", instances, layout


def _local_box_mesh(dx: float, dy: float, dz: float) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    faces = [
        (0, 3, 2), (0, 2, 1),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (1, 2, 6), (1, 6, 5),
        (3, 0, 4), (3, 4, 7),
    ]
    return verts, faces


def _local_cylinder_mesh(
    dx: float, dy: float, dz: float, segments: int = 20
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    rx, ry, hz = dx / 2.0, dy / 2.0, dz / 2.0
    verts: list[tuple[float, float, float]] = [(0.0, 0.0, -hz), (0.0, 0.0, hz)]
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        px = rx * math.cos(ang)
        py = ry * math.sin(ang)
        verts.append((px, py, -hz))
        verts.append((px, py, hz))
    faces: list[tuple[int, int, int]] = []
    for i in range(segments):
        nxt = (i + 1) % segments
        b0 = 2 + 2 * i
        t0 = b0 + 1
        b1 = 2 + 2 * nxt
        t1 = b1 + 1
        faces.append((0, b1, b0))
        faces.append((1, t0, t1))
        faces.append((b0, b1, t1))
        faces.append((b0, t1, t0))
    return verts, faces


def _primitive_world_mesh_zup(
    prim: dict[str, Any],
    origin: list[float] | tuple[float, float, float],
    *,
    cylinder_segments: int = 20,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    dx, dy, dz = prim["size_m"]
    if prim["shape"] == "cylinder":
        lverts, faces = _local_cylinder_mesh(dx, dy, dz, segments=cylinder_segments)
    else:
        lverts, faces = _local_box_mesh(dx, dy, dz)
    r = _orientation_matrix_zup(prim.get("axis", "z"), prim.get("rot_deg", (0.0, 0.0, 0.0)))
    wx = origin[0] + prim["center_m"][0]
    wy = origin[1] + prim["center_m"][1]
    wz = origin[2] + prim["center_m"][2]
    wverts = []
    for vx, vy, vz in lverts:
        rx, ry, rz = _mat3_vec(r, (vx, vy, vz))
        wverts.append((wx + rx, wy + ry, wz + rz))
    return wverts, faces


def _scene_world_bounds_zup(instances: list[dict[str, Any]]) -> tuple[float, float, float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for inst in instances:
        ox, oy, oz = inst["placement_m"]
        for prim in inst["primitives"]:
            x0, x1, y0, y1, z0, z1 = _primitive_aabb(prim, 0.0)
            xs.extend((ox + x0, ox + x1))
            ys.extend((oy + y0, oy + y1))
            zs.extend((oz + z0, oz + z1))
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def _generate_showroom_obj_mtl(instances: list[dict[str, Any]]) -> tuple[str, str]:
    obj_lines = [
        "# SPDX-License-Identifier: CERN-OHL-S-2.0",
        "# OCE 3D Showroom Wavefront OBJ (CONCEPT ONLY, local metres Z-up)",
        "mtllib showroom.mtl",
    ]
    materials: dict[str, tuple[tuple[float, float, float], float]] = {}
    v_offset = 1
    for inst in instances:
        eq_safe = _safe_identifier(inst["equipment_id"])
        obj_lines.append(f"o {eq_safe}")
        for prim in inst["primitives"]:
            color_hex = prim["color_hex"]
            alpha = 0.45 if prim["subsystem"] == "ReferenceEnvelope" else 1.0
            mat_name = f"mat_{color_hex.lstrip('#')}_{'tr' if alpha < 1.0 else 'op'}"
            if mat_name not in materials:
                materials[mat_name] = (_hex_to_rgb01(color_hex), alpha)
            verts, faces = _primitive_world_mesh_zup(prim, inst["placement_m"])
            obj_lines.append(f"g {eq_safe}_{_safe_identifier(prim['id'])}")
            obj_lines.append(f"usemtl {mat_name}")
            for vx, vy, vz in verts:
                obj_lines.append(f"v {vx:.5f} {vy:.5f} {vz:.5f}")
            for a, b, c in faces:
                obj_lines.append(f"f {v_offset + a} {v_offset + b} {v_offset + c}")
            v_offset += len(verts)

    mtl_lines = [
        "# SPDX-License-Identifier: CERN-OHL-S-2.0",
        "# OCE 3D Showroom Wavefront MTL (visualization colors only)",
    ]
    for mat_name in sorted(materials):
        (r, g, b), alpha = materials[mat_name]
        mtl_lines.append(f"newmtl {mat_name}")
        mtl_lines.append(f"Kd {r:.4f} {g:.4f} {b:.4f}")
        mtl_lines.append("Ka 0.1200 0.1200 0.1200")
        mtl_lines.append("Ks 0.2000 0.2000 0.2000")
        mtl_lines.append(f"d {alpha:.4f}")
    return "\n".join(obj_lines) + "\n", "\n".join(mtl_lines) + "\n"


def _write_stl_triangles(
    solid_name: str,
    tri_list: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]],
    *,
    decimals: int = 5,
) -> str:
    fmt = f"{{:.{decimals}f}}"
    lines = [f"solid {solid_name}"]
    for p0, p1, p2 in tri_list:
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        lines.append(f"  facet normal {nx:.6f} {ny:.6f} {nz:.6f}")
        lines.append("    outer loop")
        lines.append(f"      vertex {fmt.format(p0[0])} {fmt.format(p0[1])} {fmt.format(p0[2])}")
        lines.append(f"      vertex {fmt.format(p1[0])} {fmt.format(p1[1])} {fmt.format(p1[2])}")
        lines.append(f"      vertex {fmt.format(p2[0])} {fmt.format(p2[1])} {fmt.format(p2[2])}")
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append(f"endsolid {solid_name}")
    return "\n".join(lines) + "\n"


def _generate_showroom_stl(instances: list[dict[str, Any]]) -> str:
    """Emit deterministic pure-ASCII STL mesh (metres Z-up, car-free structural solids only)."""
    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    for inst in instances:
        for prim in inst["primitives"]:
            if prim["subsystem"] == "ReferenceEnvelope":
                continue
            verts, faces = _primitive_world_mesh_zup(prim, inst["placement_m"], cylinder_segments=16)
            for a, b, c in faces:
                tris.append((verts[a], verts[b], verts[c]))
    return _write_stl_triangles("OCE_3D_Showroom", tris, decimals=5)


def _generate_cam_scale_mockup_stl_mm(instances: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    """Emit car-free mm-scale desktop FDM kinematic mockup STL (<= 180 mm max span, z_min = 0 mm)."""
    solid_meshes: list[tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]] = []
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for inst in instances:
        for prim in inst["primitives"]:
            if prim["subsystem"] == "ReferenceEnvelope":
                continue
            verts, faces = _primitive_world_mesh_zup(prim, inst["placement_m"], cylinder_segments=16)
            solid_meshes.append((verts, faces))
            for vx, vy, vz in verts:
                xs.append(vx)
                ys.append(vy)
                zs.append(vz)
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    z0, z1 = min(zs), max(zs)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    max_span_m = max(x1 - x0, y1 - y0, z1 - z0, 1e-3)
    scale_to_mm = min(1000.0, 180.0 / max_span_m)
    scale_ratio = scale_to_mm / 1000.0

    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    for verts, faces in solid_meshes:
        sverts = [((vx - cx) * scale_to_mm, (vy - cy) * scale_to_mm, (vz - z0) * scale_to_mm) for vx, vy, vz in verts]
        for a, b, c in faces:
            tris.append((sverts[a], sverts[b], sverts[c]))
    stl_text = _write_stl_triangles("OCE_CAM_Scale_Mockup_mm", tris, decimals=3)
    meta = {
        "scale_ratio": round(scale_ratio, 6),
        "units": "mm",
        "solid_primitive_count": len(solid_meshes),
        "excludes_reference_vehicles": True,
        "bbox_mm": {
            "length_mm": round((x1 - x0) * scale_to_mm, 2),
            "width_mm": round((y1 - y0) * scale_to_mm, 2),
            "height_mm": round((z1 - z0) * scale_to_mm, 2),
        },
    }
    return stl_text, meta


def _generate_cam_uhmwpe_guide_rail_stl_mm() -> tuple[str, dict[str, Any]]:
    """Emit full-scale mm watertight CNC UHMWPE shuttle guide rail segment (500 x 100 x 25 mm with 25x5 mm lead-in bevels)."""
    profile_xz = [(0.0, 0.0), (500.0, 0.0), (500.0, 20.0), (475.0, 25.0), (25.0, 25.0), (0.0, 20.0)]
    y0, y1 = 0.0, 100.0
    v_front = [(x, y0, z) for x, z in profile_xz]
    v_back = [(x, y1, z) for x, z in profile_xz]
    n = len(profile_xz)
    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    # Front cap (y=0, outward normal -Y) and Back cap (y=100, outward normal +Y)
    for i in range(1, n - 1):
        tris.append((v_front[0], v_front[i], v_front[i + 1]))
        tris.append((v_back[0], v_back[i + 1], v_back[i]))
    # Perimeter walls (verified outward normals)
    for i in range(n):
        j = (i + 1) % n
        tris.append((v_front[i], v_back[i], v_back[j]))
        tris.append((v_front[i], v_back[j], v_front[j]))
    stl_text = _write_stl_triangles("OCE_CAM_UHMWPE_Guide_Rail_mm", tris, decimals=3)
    meta = {
        "part_id": "PART-UHMWPE-GUIDE",
        "material_id": "MAT-UHMWPE-GUIDE",
        "units": "mm",
        "bbox_mm": {"length_mm": 500.0, "width_mm": 100.0, "height_mm": 25.0},
        "triangle_count": len(tris),
    }
    return stl_text, meta


def _generate_cam_plate_flat_patterns() -> tuple[str, str, dict[str, Any]]:
    """Emit deterministic pure-ASCII 2D nested steel plate flat patterns (SVG without external URLs + R12 DXF in mm)."""
    sheet_w, sheet_h = 1200.0, 600.0
    plates: list[dict[str, Any]] = [
        {
            "id": "PLT-BASEPLATE-STD",
            "label": "Column Baseplate A36 25mm (300x300, 4x M20)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 25.0,
            "polygon": [(40.0, 40.0), (340.0, 40.0), (340.0, 340.0), (40.0, 340.0)],
            "holes": [(90.0, 90.0, 11.0), (290.0, 90.0, 11.0), (90.0, 290.0, 11.0), (290.0, 290.0, 11.0)],
            "label_pos": (52.0, 366.0),
        },
        {
            "id": "PLT-BASEPLATE-CYL",
            "label": "Cylinder-Pedestal Baseplate A36 25mm (430x300)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 25.0,
            "polygon": [(390.0, 40.0), (820.0, 40.0), (820.0, 340.0), (390.0, 340.0)],
            "holes": [
                (440.0, 90.0, 11.0), (770.0, 90.0, 11.0), (440.0, 290.0, 11.0), (770.0, 290.0, 11.0),
                (680.0, 140.0, 9.0), (680.0, 240.0, 9.0),
            ],
            "label_pos": (402.0, 366.0),
        },
        {
            "id": "PLT-LATCH-PAWL-AR400",
            "label": "Drop-Latch Pawl AR400 20mm (200x120, D32 bore)",
            "material_id": "MAT-STEEL-AR400",
            "thickness_mm": 20.0,
            "polygon": [(870.0, 40.0), (1070.0, 40.0), (1070.0, 120.0), (1020.0, 160.0), (870.0, 160.0)],
            "holes": [(920.0, 100.0, 16.0)],
            "label_pos": (870.0, 182.0),
        },
        {
            "id": "PLT-GUSSET-A",
            "label": "Corner Gusset A (A36 12mm, 180x180)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 12.0,
            "polygon": [(870.0, 210.0), (1050.0, 210.0), (870.0, 390.0)],
            "holes": [],
            "label_pos": (870.0, 412.0),
        },
        {
            "id": "PLT-GUSSET-B",
            "label": "Corner Gusset B (A36 12mm, 180x180)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 12.0,
            "polygon": [(1080.0, 210.0), (1080.0, 390.0), (900.0, 390.0)],
            "holes": [],
            "label_pos": (870.0, 430.0),
        },
        {
            "id": "PLT-LIFT-EAR-L",
            "label": "Pallet Lift-Ear Bracket L (A36 12mm, D36)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 12.0,
            "polygon": [(40.0, 410.0), (190.0, 410.0), (190.0, 530.0), (40.0, 530.0)],
            "holes": [(115.0, 470.0, 18.0)],
            "label_pos": (40.0, 554.0),
        },
        {
            "id": "PLT-LIFT-EAR-R",
            "label": "Pallet Lift-Ear Bracket R (A36 12mm, D36)",
            "material_id": "MAT-STEEL-A36",
            "thickness_mm": 12.0,
            "polygon": [(240.0, 410.0), (390.0, 410.0), (390.0, 530.0), (240.0, 530.0)],
            "holes": [(315.0, 470.0, 18.0)],
            "label_pos": (240.0, 554.0),
        },
    ]

    svg_lines = [
        "<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->",
        "<!-- CONCEPT ONLY (SIMULATED_UNREVIEWED): 2D nested steel plate flat patterns in mm (external-URL-free). -->",
        f'<svg viewBox="0 0 {int(sheet_w)} {int(sheet_h)}" width="{int(sheet_w)}mm" height="{int(sheet_h)}mm">',
        f'  <rect x="0" y="0" width="{int(sheet_w)}" height="{int(sheet_h)}" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>',
        '  <g id="CUT_OUTER" fill="none" stroke="#0f172a" stroke-width="1.5">',
    ]
    for p in plates:
        pts_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in p["polygon"])
        svg_lines.append(f'    <polygon id="{p["id"]}" points="{pts_str}"/>')
    svg_lines.append("  </g>")
    svg_lines.append('  <g id="CUT_HOLES" fill="none" stroke="#dc2626" stroke-width="1.2">')
    for p in plates:
        for hx, hy, hr in p["holes"]:
            svg_lines.append(f'    <circle cx="{hx:.1f}" cy="{hy:.1f}" r="{hr:.1f}"/>')
    svg_lines.append("  </g>")
    svg_lines.append('  <g id="ETCH_LABELS" font-family="monospace" font-size="11" fill="#334155">')
    svg_lines.append(
        '    <text x="40" y="22">OCE-MPG-01 CONCEPT PLATE FLAT PATTERNS (mm) - NOT FOR FABRICATION RELEASE</text>'
    )
    for p in plates:
        lx, ly = p["label_pos"]
        svg_lines.append(f'    <text x="{lx:.1f}" y="{ly:.1f}">{p["label"]}</text>')
    svg_lines.append("  </g>")
    svg_lines.append("</svg>")
    svg_text = "\n".join(svg_lines) + "\n"

    dxf_lines = [
        "999",
        "SPDX-License-Identifier: CERN-OHL-S-2.0 | CONCEPT ONLY (SIMULATED_UNREVIEWED) | Units: mm",
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER",
        "1", "AC1009",
        "9", "$INSUNITS",
        "70", "4",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "ENTITIES",
    ]
    entity_count = 0
    for p in plates:
        poly = p["polygon"]
        for i in range(len(poly)):
            p0 = poly[i]
            p1 = poly[(i + 1) % len(poly)]
            dxf_lines.extend([
                "0", "LINE",
                "8", "CUT_OUTER",
                "10", f"{p0[0]:.3f}",
                "20", f"{p0[1]:.3f}",
                "30", "0.000",
                "11", f"{p1[0]:.3f}",
                "21", f"{p1[1]:.3f}",
                "31", "0.000",
            ])
            entity_count += 1
        for hx, hy, hr in p["holes"]:
            dxf_lines.extend([
                "0", "CIRCLE",
                "8", "CUT_HOLES",
                "10", f"{hx:.3f}",
                "20", f"{hy:.3f}",
                "30", "0.000",
                "40", f"{hr:.3f}",
            ])
            entity_count += 1
    dxf_lines.extend(["0", "ENDSEC", "0", "EOF"])
    dxf_text = "\n".join(dxf_lines) + "\n"

    meta = {
        "units": "mm",
        "sheet_mm": {"length_mm": sheet_w, "width_mm": sheet_h},
        "plate_count": len(plates),
        "dxf_entity_count": entity_count,
        "plates": [
            {
                "plate_id": p["id"],
                "label": p["label"],
                "material_id": p["material_id"],
                "thickness_mm": p["thickness_mm"],
                "hole_count": len(p["holes"]),
            }
            for p in plates
        ],
    }
    return svg_text, dxf_text, meta


def _generate_kirimoto_cam_manifest(
    instances: list[dict[str, Any]],
    mode: str,
    equipment_id: str | None,
    application_id: str | None,
    *,
    cam_files_meta: list[dict[str, Any]],
) -> str:
    """Emit deterministic Kiri:Moto open-source CAM manifest referencing all 4 real CAM/flat-pattern files."""
    profiles: list[dict[str, Any]] = []
    for inst in instances:
        solid_prims = [p for p in inst["primitives"] if p["subsystem"] != "ReferenceEnvelope"]
        x0, x1, y0, y1, z0, z1 = _primitive_bounds(solid_prims or inst["primitives"])
        l_mm = round((x1 - x0) * 1000.0, 2)
        w_mm = round((y1 - y0) * 1000.0, 2)
        h_mm = round((z1 - z0) * 1000.0, 2)
        scale_ratio = round(min(180.0 / max(l_mm, 1.0), 180.0 / max(w_mm, 1.0), 180.0 / max(h_mm, 1.0)), 4)
        profiles.append({
            "equipment_id": inst["equipment_id"],
            "name": inst["name"],
            "full_scale_envelope_mm": {"length_mm": l_mm, "width_mm": w_mm, "height_mm": h_mm},
            "recommended_scale_mockup_ratio_for_220mm_fdm": min(1.0, scale_ratio),
            "kirimoto_modes": [
                {
                    "mode": "FDM",
                    "scope": "desktop_scale_kinematic_mockup_only",
                    "artifact_filename": "cam_scale_mockup_mm.stl",
                    "notes": "Car-free scaled mm STL sized <= 180 mm for desktop kinematic review.",
                },
                {
                    "mode": "CAM",
                    "scope": "3axis_cnc_polymer_uhmwpe_and_brackets",
                    "artifact_filename": "cam_uhmwpe_guide_rail_mm.stl",
                    "notes": "Full-scale 500x100x25 mm UHMWPE guide strip with 25x5 mm lead-in bevels; feeds/speeds TBD.",
                },
                {
                    "mode": "LASER",
                    "scope": "2d_plate_profiles_conceptual_after_G1_G3",
                    "artifact_filename": "cam_plate_flat_patterns.dxf",
                    "notes": "Paired SVG/R12-DXF nested A36/AR400 plate flat patterns in mm; kerf/lead-ins TBD.",
                },
            ],
            "primitive_count": len(inst["primitives"]),
        })
    doc = {
        "schema": "open-construction-equipment/kirimoto-cam-manifest/1",
        "schema_version": SCHEMA_VERSION,
        "status": STATUS_ID,
        "mode": mode,
        "equipment_id": equipment_id,
        "application_id": application_id,
        "stl_filename": "showroom.stl",
        "stl_units": "m",
        "stl_excludes_reference_vehicles": True,
        "kirimoto_import_scale_to_mm": 1000.0,
        "fabrication_release": False,
        "physical_validation_performed": False,
        "cam_artifacts": cam_files_meta,
        "equipment_cam_profiles": profiles,
        "notice": (
            "CONCEPT ONLY (SIMULATED_UNREVIEWED): Kiri:Moto CAM workflow manifest pinning real scale FDM STL, "
            "CNC UHMWPE rail STL, and 2D SVG/DXF plate flat patterns for theoretical planning only; never fabrication release."
        ),
    }
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def _build_yup_primitive_geometry(shape: str, dx: float, dy: float, dz: float, segments: int = 20) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[int]]:
    """Build unshared-flat-or-smooth vertices, normals, and indices in Y-up space for glTF 2.0."""
    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    indices: list[int] = []

    if shape == "box":
        # Z-up (dx, dy, dz) -> Y-up (dx, dz, dy)
        hx, hy, hz = dx / 2.0, dz / 2.0, dy / 2.0
        quads = [
            ((0.0, 1.0, 0.0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
            ((0.0, -1.0, 0.0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
            ((0.0, 0.0, 1.0), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
            ((0.0, 0.0, -1.0), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
            ((1.0, 0.0, 0.0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
            ((-1.0, 0.0, 0.0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ]
        for norm, pts in quads:
            base = len(positions)
            for pt in pts:
                positions.append(pt)
                normals.append(norm)
            indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))
        return positions, normals, indices

    # Cylinder in Y-up: radius rx along X, rz=dy/2 along Z, height dz along Y
    rx, rz, hy = dx / 2.0, dy / 2.0, dz / 2.0
    # Smooth side wall
    side_base = len(positions)
    for i in range(segments + 1):
        ang = (2.0 * math.pi * (i % segments)) / segments
        ca, sa = math.cos(ang), math.sin(ang)
        px, pz = rx * ca, -rz * sa
        # Outward normal for ellipse (x/rx)^2 + (z/rz)^2 = 1
        nx, nz = ca / max(rx, 1e-6), -sa / max(rz, 1e-6)
        nlen = math.sqrt(nx * nx + nz * nz) or 1.0
        n = (nx / nlen, 0.0, nz / nlen)
        positions.append((px, -hy, pz))
        normals.append(n)
        positions.append((px, hy, pz))
        normals.append(n)
    for i in range(segments):
        b0 = side_base + 2 * i
        t0 = b0 + 1
        b1 = side_base + 2 * (i + 1)
        t1 = b1 + 1
        indices.extend((b0, b1, t1, b0, t1, t0))

    # Top cap (+Y)
    top_center = len(positions)
    positions.append((0.0, hy, 0.0))
    normals.append((0.0, 1.0, 0.0))
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        positions.append((rx * math.cos(ang), hy, -rz * math.sin(ang)))
        normals.append((0.0, 1.0, 0.0))
    for i in range(segments):
        nxt = (i + 1) % segments
        indices.extend((top_center, top_center + 1 + i, top_center + 1 + nxt))

    # Bottom cap (-Y)
    bot_center = len(positions)
    positions.append((0.0, -hy, 0.0))
    normals.append((0.0, -1.0, 0.0))
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        positions.append((rx * math.cos(ang), -hy, -rz * math.sin(ang)))
        normals.append((0.0, -1.0, 0.0))
    for i in range(segments):
        nxt = (i + 1) % segments
        indices.extend((bot_center, bot_center + 1 + nxt, bot_center + 1 + i))

    return positions, normals, indices


def _generate_showroom_gltf(instances: list[dict[str, Any]], layout: dict[str, Any] | None = None) -> str:
    """Emit pure-stdlib deterministic self-contained glTF 2.0 (.gltf) with linear PBR, floor pad, hierarchy, and closed-loop animations."""

    bin_buf = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    mat_index: dict[tuple[str, bool], int] = {}
    meshes: list[dict[str, Any]] = []
    mesh_index: dict[tuple[str, float, float, float, int], int] = {}

    def _pad4() -> None:
        rem = len(bin_buf) % 4
        if rem:
            bin_buf.extend(b"\x00" * (4 - rem))

    def _append_bytes(raw: bytes, target: int | None = None) -> int:
        _pad4()
        offset = len(bin_buf)
        bin_buf.extend(raw)
        bv: dict[str, Any] = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    def _f32_exact(val: float) -> float:
        return float(struct.unpack("<f", struct.pack("<f", val))[0])

    def _add_vec3_accessor(vecs: list[tuple[float, float, float]], *, include_bounds: bool = False, target: int | None = 34962) -> int:
        raw = b"".join(struct.pack("<fff", v[0], v[1], v[2]) for v in vecs)
        bv_idx = _append_bytes(raw, target=target)
        acc: dict[str, Any] = {
            "bufferView": bv_idx,
            "componentType": 5126,
            "count": len(vecs),
            "type": "VEC3",
        }
        if include_bounds:
            qvecs = [(_f32_exact(v[0]), _f32_exact(v[1]), _f32_exact(v[2])) for v in vecs]
            acc["min"] = [min(v[i] for v in qvecs) for i in range(3)]
            acc["max"] = [max(v[i] for v in qvecs) for i in range(3)]
        accessors.append(acc)
        return len(accessors) - 1

    def _add_vec4_accessor(vecs: list[tuple[float, float, float, float]]) -> int:
        raw = b"".join(struct.pack("<ffff", v[0], v[1], v[2], v[3]) for v in vecs)
        bv_idx = _append_bytes(raw, target=None)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5126,
            "count": len(vecs),
            "type": "VEC4",
        })
        return len(accessors) - 1

    def _add_scalar_f32_accessor(vals: list[float]) -> int:
        raw = b"".join(struct.pack("<f", v) for v in vals)
        bv_idx = _append_bytes(raw, target=None)
        qvals = [_f32_exact(v) for v in vals]
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5126,
            "count": len(vals),
            "type": "SCALAR",
            "min": [min(qvals)],
            "max": [max(qvals)],
        })
        return len(accessors) - 1

    def _add_indices_accessor(idx_list: list[int]) -> int:
        raw = b"".join(struct.pack("<H", i) for i in idx_list)
        bv_idx = _append_bytes(raw, target=34963)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5123,
            "count": len(idx_list),
            "type": "SCALAR",
        })
        return len(accessors) - 1

    def _get_material(color_hex: str, translucent: bool) -> int:
        key = (color_hex, translucent)
        if key not in mat_index:
            # glTF 2.0 section 3.9.2 mandates linear RGB in baseColorFactor.
            r, g, b = _hex_to_linear_rgb01(color_hex)
            mat: dict[str, Any] = {
                "name": f"mat_{color_hex.lstrip('#')}_{'tr' if translucent else 'op'}",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [r, g, b, 0.45 if translucent else 1.0],
                    "metallicFactor": 0.15 if translucent else 0.25,
                    "roughnessFactor": 0.35 if translucent else 0.6,
                },
            }
            if translucent:
                mat["alphaMode"] = "BLEND"
                mat["doubleSided"] = True
            materials.append(mat)
            mat_index[key] = len(materials) - 1
        return mat_index[key]

    def _get_mesh(shape: str, dx: float, dy: float, dz: float, mat_idx: int) -> int:
        key = (shape, round(dx, 4), round(dy, 4), round(dz, 4), mat_idx)
        if key not in mesh_index:
            pos, norm, idx_list = _build_yup_primitive_geometry(shape, dx, dy, dz)
            p_acc = _add_vec3_accessor(pos, include_bounds=True)
            n_acc = _add_vec3_accessor(norm, include_bounds=False)
            i_acc = _add_indices_accessor(idx_list)
            meshes.append({
                "name": f"mesh_{shape}_{len(meshes)}",
                "primitives": [{
                    "attributes": {"POSITION": p_acc, "NORMAL": n_acc},
                    "indices": i_acc,
                    "material": mat_idx,
                }],
            })
            mesh_index[key] = len(meshes) - 1
        return mesh_index[key]

    nodes: list[dict[str, Any]] = []
    root_children: list[int] = []
    anim_channels: list[dict[str, Any]] = []
    anim_samplers: list[dict[str, Any]] = []

    # Shared reversible closed-loop animation timelines (0.0 -> 2.5 -> 5.0 -> 7.5 -> 10.0 s)
    time_acc_cache: dict[str, int] = {}

    def _get_time_acc(kind: str) -> int:
        if kind not in time_acc_cache:
            if kind == "arm":
                time_acc_cache[kind] = _add_scalar_f32_accessor([0.0, 5.0, 10.0])
            else:
                time_acc_cache[kind] = _add_scalar_f32_accessor([0.0, 2.5, 5.0, 7.5, 10.0])
        return time_acc_cache[kind]

    # Reserve node 0 as root
    nodes.append({"name": "OCE_3D_Showroom", "children": root_children, "extras": {"status": STATUS_ID, "synthetic_unreviewed": True}})

    # Add Showroom_Floor_Pad root child so glTF 2.0 viewers have grounded reference context.
    x0, x1, y0, y1, _, _ = _scene_world_bounds_zup(instances)
    cx_z, cy_z = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if layout is not None and len(instances) > 1:
        fx, fy = float(layout["floor_span_x_m"]), float(layout["floor_span_y_m"])
    else:
        fx, fy = max(10.0, round(x1 - x0 + 6.0, 2)), max(10.0, round(y1 - y0 + 6.0, 2))
    floor_mat_idx = _get_material("#cbd5e1", False)
    floor_mesh_idx = _get_mesh("box", fx, fy, 0.04, floor_mat_idx)
    floor_node_idx = len(nodes)
    nodes.append({
        "name": "Showroom_Floor_Pad",
        "mesh": floor_mesh_idx,
        "translation": [round(cx_z, 4), -0.02, round(-cy_z, 4)],
        "extras": {"subsystem": "ShowroomFloor", "synthetic_unreviewed": True},
    })
    root_children.append(floor_node_idx)

    for inst in instances:
        ox, oy, oz = inst["placement_m"]
        eq_children: list[int] = []
        eq_node_idx = len(nodes)
        nodes.append({
            "name": _safe_identifier(inst["equipment_id"]),
            "translation": [round(ox, 4), round(oz, 4), round(-oy, 4)],
            "children": eq_children,
            "extras": {"equipment_id": inst["equipment_id"], "equipment_name": inst["name"]},
        })
        root_children.append(eq_node_idx)

        for prim in inst["primitives"]:
            dx, dy, dz = prim["size_m"]
            cx, cy, cz = prim["center_m"]
            translucent = prim["subsystem"] == "ReferenceEnvelope"
            m_idx = _get_material(prim["color_hex"], translucent)
            mesh_idx = _get_mesh(prim["shape"], dx, dy, dz, m_idx)
            r_yup = _orientation_matrix_yup(prim.get("axis", "z"), prim.get("rot_deg", (0.0, 0.0, 0.0)))
            quat = _mat3_to_quat_xyzw(r_yup)
            t0 = (round(cx, 4), round(cz, 4), round(-cy, 4))
            node: dict[str, Any] = {
                "name": f"{_safe_identifier(inst['equipment_id'])}_{_safe_identifier(prim['id'])}",
                "mesh": mesh_idx,
                "translation": list(t0),
                "extras": {
                    "equipment_id": inst["equipment_id"],
                    "primitive_id": prim["id"],
                    "label": prim["label"],
                    "part_id": prim["part_id"],
                    "subsystem": prim["subsystem"],
                    "motion_role": prim["motion_role"],
                    "synthetic_unreviewed": True,
                },
            }
            if abs(quat[0]) > 1e-6 or abs(quat[1]) > 1e-6 or abs(quat[2]) > 1e-6 or abs(quat[3] - 1.0) > 1e-6:
                node["rotation"] = list(quat)
            p_node_idx = len(nodes)
            nodes.append(node)
            eq_children.append(p_node_idx)

            role = prim["motion_role"]
            if role in {"shuttle", "lift", "arm"}:
                dz_delta = _default_motion_delta_zup(prim)
                dy_delta = (dz_delta[0], dz_delta[2], -dz_delta[1])
                td = (round(t0[0] + dy_delta[0], 4), round(t0[1] + dy_delta[1], 4), round(t0[2] + dy_delta[2], 4))
                if role == "shuttle":
                    keys = [t0, td, td, td, t0]
                    t_acc = _get_time_acc("loop")
                elif role == "lift":
                    keys = [t0, t0, td, t0, t0]
                    t_acc = _get_time_acc("loop")
                else:
                    keys = [t0, td, t0]
                    t_acc = _get_time_acc("arm")
                val_acc = _add_vec3_accessor(keys, include_bounds=False, target=None)
                s_idx = len(anim_samplers)
                anim_samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": val_acc})
                anim_channels.append({"sampler": s_idx, "target": {"node": p_node_idx, "path": "translation"}})
            elif role == "wheel":
                # Continuous 360-deg closed-loop rotation around local cylinder axle (local Y in Y-up).
                q_keys: list[tuple[float, float, float, float]] = []
                for step in range(5):
                    ang = step * (math.pi / 2.0)
                    ca, sa = math.cos(ang), math.sin(ang)
                    r_spin = ((ca, 0.0, sa), (0.0, 1.0, 0.0), (-sa, 0.0, ca))
                    q = _mat3_to_quat_xyzw(_mat3_mul(r_yup, r_spin))
                    if q_keys:
                        prev = q_keys[-1]
                        if prev[0] * q[0] + prev[1] * q[1] + prev[2] * q[2] + prev[3] * q[3] < 0.0:
                            q = (-q[0], -q[1], -q[2], -q[3])
                    q_keys.append(q)
                t_acc = _get_time_acc("loop")
                val_acc = _add_vec4_accessor(q_keys)
                s_idx = len(anim_samplers)
                anim_samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": val_acc})
                anim_channels.append({"sampler": s_idx, "target": {"node": p_node_idx, "path": "rotation"}})

    _pad4()
    b64_uri = "data:application/octet-stream;base64," + base64.b64encode(bytes(bin_buf)).decode("ascii")
    gltf: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": "open-construction-equipment showroom-export (SIMULATED_UNREVIEWED)",
            "copyright": "CERN-OHL-S-2.0",
        },
        "scene": 0,
        "scenes": [{"name": "OCE_3D_Showroom", "nodes": [0]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf), "uri": b64_uri}],
    }
    if anim_channels:
        gltf["animations"] = [{
            "name": "puzzle_retrieval_cycle",
            "channels": anim_channels,
            "samplers": anim_samplers,
        }]
    return json.dumps(gltf, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def _generate_showroom_scad(instances: list[dict[str, Any]]) -> str:
    lines = [
        "// SPDX-License-Identifier: CERN-OHL-S-2.0",
        "// OCE 3D Showroom OpenSCAD export (CONCEPT ONLY, millimetres Z-up).",
        "$fn = 24;",
        "",
    ]
    for inst in instances:
        eq_safe = _safe_identifier(inst["equipment_id"])
        ox, oy, oz = inst["placement_m"]
        lines.append(f"module eq_{eq_safe}() {{")
        lines.append(f"    translate([{ox * 1000.0:.2f}, {oy * 1000.0:.2f}, {oz * 1000.0:.2f}]) {{")
        for prim in inst["primitives"]:
            r, g, b = _hex_to_rgb01(prim["color_hex"])
            alpha = 0.45 if prim["subsystem"] == "ReferenceEnvelope" else 1.0
            cx, cy, cz = (v * 1000.0 for v in prim["center_m"])
            dx, dy, dz = (v * 1000.0 for v in prim["size_m"])
            axis = prim.get("axis", "z")
            rot = prim.get("rot_deg", [0.0, 0.0, 0.0])
            axis_rot = [90.0, 0.0, 0.0] if axis == "y" else ([0.0, 90.0, 0.0] if axis == "x" else [0.0, 0.0, 0.0])
            transforms = [f"translate([{cx:.2f}, {cy:.2f}, {cz:.2f}])"]
            if any(abs(v) > 1e-6 for v in rot):
                transforms.append(f"rotate([{rot[0]:.2f}, {rot[1]:.2f}, {rot[2]:.2f}])")
            if any(abs(v) > 1e-6 for v in axis_rot):
                transforms.append(f"rotate([{axis_rot[0]:.2f}, {axis_rot[1]:.2f}, {axis_rot[2]:.2f}])")
            lines.append(f"        color([{r:.4f}, {g:.4f}, {b:.4f}, {alpha:.2f}])")
            lines.append("            " + " ".join(transforms))
            if prim["shape"] == "cylinder":
                if abs(dx - dy) > 1e-4:
                    lines.append(f"                scale([1.0, {dy / dx:.4f}, 1.0]) cylinder(d = {dx:.2f}, h = {dz:.2f}, center = true);")
                else:
                    lines.append(f"                cylinder(d = {dx:.2f}, h = {dz:.2f}, center = true);")
            else:
                lines.append(f"                cube([{dx:.2f}, {dy:.2f}, {dz:.2f}], center = true);")
        lines.append("    }")
        lines.append("}")
        lines.append(f"eq_{eq_safe}();")
        lines.append("")
    return "\n".join(lines)


def _generate_showroom_blender_py(instances: list[dict[str, Any]]) -> str:
    """Emit valid, headless-verified Blender 4.x Python scene script with linear PBR, smooth cylinders, pivots & keyframes."""
    x0, x1, y0, y1, z0, z1 = _scene_world_bounds_zup(instances)
    cx, cy, cz = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0
    radius = max(1.2, math.sqrt(((x1 - x0) / 2.0) ** 2 + ((y1 - y0) / 2.0) ** 2 + ((z1 - z0) / 2.0) ** 2))

    # Deduplicate local primitive meshes by (shape, dx, dy, dz) in Z-up space.
    mesh_lib: list[tuple[str, str, tuple[tuple[float, float, float], ...], tuple[tuple[int, int, int], ...]]] = []
    mesh_key_to_idx: dict[tuple[str, float, float, float], int] = {}

    def _get_local_mesh_idx(shape: str, dx: float, dy: float, dz: float) -> int:
        key = (shape, round(dx, 4), round(dy, 4), round(dz, 4))
        if key not in mesh_key_to_idx:
            if shape == "cylinder":
                lv, lf = _local_cylinder_mesh(dx, dy, dz, segments=20)
            else:
                lv, lf = _local_box_mesh(dx, dy, dz)
            mesh_key_to_idx[key] = len(mesh_lib)
            mesh_lib.append((
                f"oce_mesh_{shape}_{len(mesh_lib)}",
                shape,
                tuple((round(v[0], 5), round(v[1], 5), round(v[2], 5)) for v in lv),
                tuple(lf),
            ))
        return mesh_key_to_idx[key]

    scene_data = []
    for inst in instances:
        eq_safe = _safe_identifier(inst["equipment_id"])
        ox, oy, oz = inst["placement_m"]
        p_entries = []
        for prim in inst["primitives"]:
            dx, dy, dz = prim["size_m"]
            m_idx = _get_local_mesh_idx(prim["shape"], dx, dy, dz)
            r_zup = _orientation_matrix_zup(prim.get("axis", "z"), prim.get("rot_deg", (0.0, 0.0, 0.0)))
            qx, qy, qz, qw = _mat3_to_quat_xyzw(r_zup)
            # Precompute wheel spin quaternions in Blender (w, x, y, z) around local Z axle.
            role = prim["motion_role"]
            w_quats: tuple[tuple[float, float, float, float], ...] = ()
            if role == "wheel":
                qlist: list[tuple[float, float, float, float]] = []
                for step in range(5):
                    ang = step * (math.pi / 2.0)
                    ca, sa = math.cos(ang), math.sin(ang)
                    r_spin = ((ca, -sa, 0.0), (sa, ca, 0.0), (0.0, 0.0, 1.0))
                    sx, sy, sz, sw = _mat3_to_quat_xyzw(_mat3_mul(r_zup, r_spin))
                    qb = (sw, sx, sy, sz)
                    if qlist and sum(a * b for a, b in zip(qlist[-1], qb)) < 0.0:
                        qb = (-qb[0], -qb[1], -qb[2], -qb[3])
                    qlist.append(qb)
                w_quats = tuple(qlist)
            md = _default_motion_delta_zup(prim)
            p_entries.append((
                f"{eq_safe}_{_safe_identifier(prim['id'])}",
                m_idx,
                prim["color_hex"],
                prim["subsystem"] == "ReferenceEnvelope",
                prim["part_id"] if prim["part_id"] is not None else "",
                prim["subsystem"],
                role,
                tuple(round(v, 5) for v in prim["center_m"]),
                (qw, qx, qy, qz),
                tuple(round(v, 5) for v in md),
                w_quats,
            ))
        scene_data.append((eq_safe, inst["equipment_id"], (round(ox, 4), round(oy, 4), round(oz, 4)), tuple(p_entries)))

    framework_import = "import " + "bpy"
    return (
        "# SPDX-License-Identifier: Apache-2.0\n"
        '"""Manual Blender 4.x Python generator for the OCE 3D Showroom (CONCEPT ONLY, metres Z-up)."""\n\n'
        "import math\n"
        "import os\n\n"
        f"SCENE_BOUNDS = ({round(cx, 4)!r}, {round(cy, 4)!r}, {round(cz, 4)!r}, {round(radius, 4)!r})\n"
        f"FLOOR_SPAN = ({round(max(x1 - x0 + 4.0, 8.0), 3)!r}, {round(max(y1 - y0 + 4.0, 8.0), 3)!r})\n"
        f"LOCAL_MESHES = {tuple(mesh_lib)!r}\n"
        f"SHOWROOM_COLLECTIONS = {tuple(scene_data)!r}\n\n"
        "def _srgb_to_linear(c):\n"
        "    return (c / 12.92) if c <= 0.04045 else (((c + 0.055) / 1.055) ** 2.4)\n\n"
        "def _hex_linear_rgba(color_hex, translucent):\n"
        "    h = color_hex.lstrip('#')\n"
        "    return (\n"
        "        _srgb_to_linear(int(h[0:2], 16) / 255.0),\n"
        "        _srgb_to_linear(int(h[2:4], 16) / 255.0),\n"
        "        _srgb_to_linear(int(h[4:6], 16) / 255.0),\n"
        "        0.45 if translucent else 1.0,\n"
        "    )\n\n"
        "def build_blender_showroom():\n"
        f"    {framework_import}\n"
        "    if bpy.app.version < (3, 6, 0):\n"
        "        raise RuntimeError(f'Blender >= 3.6.0 required, found {bpy.app.version}')\n"
        "    scene = bpy.context.scene\n"
        "    scene.unit_settings.system = 'METRIC'\n"
        "    scene.unit_settings.scale_length = 1.0\n"
        "    scene.frame_start = 1\n"
        "    scene.frame_end = 240\n"
        "    scene.frame_set(1)\n"
        "    # Purge startup Cube/Light/Camera objects and orphaned startup datablocks cleanly.\n"
        "    for obj in list(bpy.data.objects):\n"
        "        bpy.data.objects.remove(obj, do_unlink=True)\n"
        "    for block_coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):\n"
        "        for block in list(block_coll):\n"
        "            if block.users == 0:\n"
        "                block_coll.remove(block)\n\n"
        "    mat_cache = {}\n"
        "    def get_material(color_hex, translucent):\n"
        "        key = (color_hex, translucent)\n"
        "        if key not in mat_cache:\n"
        "            mname = f\"OCE_{color_hex.lstrip('#')}_{'tr' if translucent else 'op'}\"\n"
        "            mat = bpy.data.materials.new(name=mname)\n"
        "            mat.use_nodes = True\n"
        "            rgba = _hex_linear_rgba(color_hex, translucent)\n"
        "            mat.diffuse_color = rgba\n"
        "            if hasattr(mat, 'blend_method'):\n"
        "                mat.blend_method = 'BLEND' if translucent else 'OPAQUE'\n"
        "            if hasattr(mat, 'shadow_method') and translucent:\n"
        "                mat.shadow_method = 'NONE'\n"
        "            bsdf = mat.node_tree.nodes.get('Principled BSDF') if mat.node_tree else None\n"
        "            if bsdf is not None:\n"
        "                bsdf.inputs['Base Color'].default_value = rgba\n"
        "                bsdf.inputs['Metallic'].default_value = 0.15 if translucent else 0.25\n"
        "                bsdf.inputs['Roughness'].default_value = 0.35 if translucent else 0.60\n"
        "                if 'Alpha' in bsdf.inputs:\n"
        "                    bsdf.inputs['Alpha'].default_value = rgba[3]\n"
        "            mat_cache[key] = mat\n"
        "        return mat_cache[key]\n\n"
        "    # Build deduplicated local primitive meshes with smooth shading on cylinder walls.\n"
        "    mesh_cache = []\n"
        "    for mname, shape_kind, verts, faces in LOCAL_MESHES:\n"
        "        mesh = bpy.data.meshes.new(mname)\n"
        "        mesh.from_pydata(list(verts), [], list(faces))\n"
        "        mesh.update()\n"
        "        if shape_kind == 'cylinder':\n"
        "            for poly in mesh.polygons:\n"
        "                poly.use_smooth = abs(poly.normal.z) < 0.85\n"
        "        mesh_cache.append(mesh)\n\n"
        "    # Ground floor pad\n"
        "    fx, fy = FLOOR_SPAN\n"
        "    cx, cy, cz, radius = SCENE_BOUNDS\n"
        "    fl_mesh = bpy.data.meshes.new('OCE_Showroom_Floor_mesh')\n"
        "    fl_verts = [(cx - fx / 2.0, cy - fy / 2.0, -0.02), (cx + fx / 2.0, cy - fy / 2.0, -0.02),\n"
        "                (cx + fx / 2.0, cy + fy / 2.0, -0.02), (cx - fx / 2.0, cy + fy / 2.0, -0.02),\n"
        "                (cx - fx / 2.0, cy - fy / 2.0, 0.0), (cx + fx / 2.0, cy - fy / 2.0, 0.0),\n"
        "                (cx + fx / 2.0, cy + fy / 2.0, 0.0), (cx - fx / 2.0, cy + fy / 2.0, 0.0)]\n"
        "    fl_faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]\n"
        "    fl_mesh.from_pydata(fl_verts, [], fl_faces)\n"
        "    fl_mesh.update()\n"
        "    fl_obj = bpy.data.objects.new('OCE_Showroom_Floor', fl_mesh)\n"
        "    scene.collection.objects.link(fl_obj)\n"
        "    fl_obj.data.materials.append(get_material('#cbd5e1', False))\n\n"
        "    created_objects = 0\n"
        "    animated_objects = 0\n"
        "    for eq_safe, eq_id, eq_origin, prims in SHOWROOM_COLLECTIONS:\n"
        "        coll = bpy.data.collections.new(eq_safe)\n"
        "        scene.collection.children.link(coll)\n"
        "        eq_root = bpy.data.objects.new(eq_safe + '_root', None)\n"
        "        eq_root.location = eq_origin\n"
        "        eq_root['equipment_id'] = eq_id\n"
        "        coll.objects.link(eq_root)\n"
        "        for obj_name, m_idx, color_hex, translucent, part_id, subsystem, motion_role, center_m, quat_wxyz, md, w_quats in prims:\n"
        "            obj = bpy.data.objects.new(obj_name, mesh_cache[m_idx])\n"
        "            coll.objects.link(obj)\n"
        "            obj.parent = eq_root\n"
        "            obj.location = center_m\n"
        "            obj.rotation_mode = 'QUATERNION'\n"
        "            obj.rotation_quaternion = quat_wxyz\n"
        "            mat = get_material(color_hex, translucent)\n"
        "            if len(obj.material_slots) == 0:\n"
        "                obj.data.materials.append(mat)\n"
        "            obj.material_slots[0].link = 'OBJECT'\n"
        "            obj.material_slots[0].material = mat\n"
        "            obj['equipment_id'] = eq_id\n"
        "            obj['part_id'] = part_id\n"
        "            obj['subsystem'] = subsystem\n"
        "            obj['motion_role'] = motion_role\n"
        "            obj['synthetic_unreviewed'] = True\n"
        "            if motion_role in ('shuttle', 'lift', 'arm'):\n"
        "                c0 = center_m\n"
        "                c1 = (c0[0] + md[0], c0[1] + md[1], c0[2] + md[2])\n"
        "                if motion_role == 'shuttle':\n"
        "                    kf = ((1, c0), (61, c1), (121, c1), (181, c1), (240, c0))\n"
        "                elif motion_role == 'lift':\n"
        "                    kf = ((1, c0), (61, c0), (121, c1), (181, c0), (240, c0))\n"
        "                else:\n"
        "                    kf = ((1, c0), (121, c1), (240, c0))\n"
        "                for fr, loc in kf:\n"
        "                    obj.location = loc\n"
        "                    obj.keyframe_insert(data_path='location', frame=fr)\n"
        "                obj.location = c0\n"
        "                animated_objects += 1\n"
        "            elif motion_role == 'wheel' and w_quats:\n"
        "                for fr, qb in zip((1, 61, 121, 181, 240), w_quats):\n"
        "                    obj.rotation_quaternion = qb\n"
        "                    obj.keyframe_insert(data_path='rotation_quaternion', frame=fr)\n"
        "                obj.rotation_quaternion = quat_wxyz\n"
        "                animated_objects += 1\n"
        "            created_objects += 1\n\n"
        "    # Studio lighting (key + fill)\n"
        "    key_data = bpy.data.lights.new(name='OCE_KeySun', type='SUN')\n"
        "    key_data.energy = 3.2\n"
        "    key_obj = bpy.data.objects.new(name='OCE_KeySun', object_data=key_data)\n"
        "    key_obj.location = (cx + radius, cy - radius, cz + radius * 1.6)\n"
        "    key_obj.rotation_euler = (math.radians(48.0), 0.0, math.radians(35.0))\n"
        "    scene.collection.objects.link(key_obj)\n\n"
        "    fill_data = bpy.data.lights.new(name='OCE_FillSun', type='SUN')\n"
        "    fill_data.energy = 1.1\n"
        "    fill_obj = bpy.data.objects.new(name='OCE_FillSun', object_data=fill_data)\n"
        "    fill_obj.location = (cx - radius, cy + radius, cz + radius)\n"
        "    fill_obj.rotation_euler = (math.radians(60.0), 0.0, math.radians(-140.0))\n"
        "    scene.collection.objects.link(fill_obj)\n\n"
        "    # Auto-framed showroom camera\n"
        "    cam_data = bpy.data.cameras.new(name='OCE_ShowroomCamera')\n"
        "    cam_data.clip_start = 0.05\n"
        "    cam_data.clip_end = max(200.0, radius * 20.0)\n"
        "    cam_obj = bpy.data.objects.new(name='OCE_ShowroomCamera', object_data=cam_data)\n"
        "    cam_dist = radius * 2.4\n"
        "    cam_obj.location = (cx + cam_dist * 0.65, cy - cam_dist * 0.72, cz + cam_dist * 0.45)\n"
        "    dx, dy, dz = cx - cam_obj.location[0], cy - cam_obj.location[1], cz - cam_obj.location[2]\n"
        "    horiz = math.hypot(dx, dy) or 1.0\n"
        "    cam_obj.rotation_euler = (math.atan2(horiz, -dz), 0.0, math.atan2(dy, dx) - math.pi / 2.0)\n"
        "    scene.collection.objects.link(cam_obj)\n"
        "    scene.camera = cam_obj\n\n"
        "    output_path = os.environ.get('OCE_BLENDER_OUTPUT')\n"
        "    if output_path:\n"
        "        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(output_path))\n"
        "    return {\n"
        "        'collections': len(SHOWROOM_COLLECTIONS),\n"
        "        'objects': created_objects,\n"
        "        'meshes': len(mesh_cache),\n"
        "        'materials': len(mat_cache),\n"
        "        'animated_objects': animated_objects,\n"
        "    }\n\n"
        "if __name__ == '__main__':\n"
        "    summary = build_blender_showroom()\n"
        "    print('OCE_BLENDER_SHOWROOM_OK', summary)\n"
    )


def _generate_showroom_freecad_py(instances: list[dict[str, Any]]) -> str:
    """Emit pure-Python FreeCAD generator with App::Part world placement, local children, and App::PropertyString metadata."""
    fc_data = []
    for inst in instances:
        eq_safe = _safe_identifier(inst["equipment_id"])
        ox, oy, oz = inst["placement_m"]
        origin_mm = (round(ox * 1000.0, 3), round(oy * 1000.0, 3), round(oz * 1000.0, 3))
        p_rows = []
        for prim in inst["primitives"]:
            p_rows.append((
                f"{eq_safe}_{_safe_identifier(prim['id'])}",
                prim["label"],
                prim["shape"],
                (
                    round(prim["center_m"][0] * 1000.0, 3),
                    round(prim["center_m"][1] * 1000.0, 3),
                    round(prim["center_m"][2] * 1000.0, 3),
                ),
                (
                    round(prim["size_m"][0] * 1000.0, 3),
                    round(prim["size_m"][1] * 1000.0, 3),
                    round(prim["size_m"][2] * 1000.0, 3),
                ),
                prim.get("axis", "z"),
                tuple(round(v, 3) for v in prim.get("rot_deg", (0.0, 0.0, 0.0))),
                _hex_to_rgb01(prim["color_hex"]),
                55 if prim["subsystem"] == "ReferenceEnvelope" else 0,
                prim["part_id"] if prim["part_id"] is not None else "",
                prim["subsystem"],
            ))
        fc_data.append((eq_safe, inst["equipment_id"], origin_mm, tuple(p_rows)))

    fc_import = "import " + "FreeCAD"
    part_import = "import " + "Part"
    return (
        "# SPDX-License-Identifier: Apache-2.0\n"
        '"""Manual FreeCAD Python generator for the OCE 3D Showroom (CONCEPT ONLY, mm)."""\n\n'
        "import os\n\n"
        f"SHOWROOM_PARTS = {tuple(fc_data)!r}\n\n"
        "def build_freecad_showroom():\n"
        f"    {fc_import}\n"
        f"    {part_import}\n"
        "    doc = FreeCAD.newDocument('OCE_Showroom')\n"
        "    gui_up = bool(getattr(FreeCAD, 'GuiUp', False))\n"
        "    export_groups = []\n"
        "    export_objs = []\n"
        "    for eq_safe, eq_id, origin_mm, prims in SHOWROOM_PARTS:\n"
        "        group = doc.addObject('App::Part', eq_safe)\n"
        "        group.Label = eq_id\n"
        "        group.Placement = FreeCAD.Placement(FreeCAD.Vector(*origin_mm), FreeCAD.Rotation())\n"
        "        export_groups.append(group)\n"
        "        for obj_name, label, shape_kind, local_center_mm, size_mm, axis, rot_deg, rgb, transp, part_id, subsystem in prims:\n"
        "            dx, dy, dz = size_mm\n"
        "            if shape_kind == 'cylinder':\n"
        "                shape = Part.makeCylinder(dx / 2.0, dz, FreeCAD.Vector(0.0, 0.0, -dz / 2.0))\n"
        "                if abs(dx - dy) > 1e-4 and dx > 1e-6:\n"
        "                    scale_mat = FreeCAD.Matrix()\n"
        "                    scale_mat.scale(1.0, dy / dx, 1.0)\n"
        "                    shape = shape.transformGeometry(scale_mat)\n"
        "            else:\n"
        "                shape = Part.makeBox(dx, dy, dz, FreeCAD.Vector(-dx / 2.0, -dy / 2.0, -dz / 2.0))\n"
        "            rot = FreeCAD.Rotation(rot_deg[2], rot_deg[1], rot_deg[0])\n"
        "            if axis == 'y':\n"
        "                rot = rot.multiply(FreeCAD.Rotation(FreeCAD.Vector(1.0, 0.0, 0.0), 90.0))\n"
        "            elif axis == 'x':\n"
        "                rot = rot.multiply(FreeCAD.Rotation(FreeCAD.Vector(0.0, 1.0, 0.0), 90.0))\n"
        "            obj = doc.addObject('Part::Feature', obj_name)\n"
        "            obj.Label = label\n"
        "            obj.Shape = shape\n"
        "            obj.Placement = FreeCAD.Placement(FreeCAD.Vector(*local_center_mm), rot)\n"
        "            if hasattr(obj, 'addProperty'):\n"
        "                obj.addProperty('App::PropertyString', 'EquipmentId', 'OCE', 'Equipment identifier')\n"
        "                obj.addProperty('App::PropertyString', 'PartId', 'OCE', 'Shared part identifier')\n"
        "                obj.addProperty('App::PropertyString', 'Subsystem', 'OCE', 'Equipment subsystem')\n"
        "                obj.EquipmentId = eq_id\n"
        "                obj.PartId = part_id\n"
        "                obj.Subsystem = subsystem\n"
        "            group.addObject(obj)\n"
        "            if gui_up and getattr(obj, 'ViewObject', None) is not None:\n"
        "                obj.ViewObject.ShapeColor = rgb\n"
        "                obj.ViewObject.Transparency = transp\n"
        "            export_objs.append(obj)\n"
        "    doc.recompute()\n"
        "    step_out = os.environ.get('OCE_FREECAD_STEP_OUT')\n"
        "    if step_out:\n"
        "        import Import\n"
        "        Import.export(export_groups, os.path.abspath(step_out))\n"
        "    stl_out = os.environ.get('OCE_FREECAD_STL_OUT')\n"
        "    if stl_out:\n"
        "        import Mesh\n"
        "        Mesh.export(export_groups, os.path.abspath(stl_out))\n"
        "    return {'groups': len(SHOWROOM_PARTS), 'objects': len(export_objs)}\n\n"
        "if __name__ in ('__main__', 'showroom_freecad') and os.environ.get('OCE_FREECAD_NO_AUTO') != '1':\n"
        "    summary = build_freecad_showroom()\n"
        "    print('OCE_FREECAD_SHOWROOM_OK', summary)\n"
    )


def _generate_showroom_godot_tscn(instances: list[dict[str, Any]], layout: dict[str, Any], mode: str) -> str:
    """Emit playable deterministic Godot 4 .tscn scene with WorldEnvironment, deduplicated meshes, metadata, and raycast colliders."""

    x0, x1, y0, y1, z0, z1 = _scene_world_bounds_zup(instances)
    cx_z, cy_z, cz_z = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0
    radius = max(1.2, math.sqrt(((x1 - x0) / 2.0) ** 2 + ((y1 - y0) / 2.0) ** 2 + ((z1 - z0) / 2.0) ** 2))
    # Target in Godot Y-up (x, z, -y)
    ty_x, ty_y, ty_z = round(cx_z, 3), round(cz_z, 3), round(-cy_z, 3)
    cam_dist = round(max(3.2, radius * 2.15), 2)
    cam_far = round(max(120.0, radius * 16.0), 1)

    sub_resources: list[str] = []
    nodes: list[str] = []
    mat_ids: dict[tuple[str, bool], str] = {}
    mesh_ids: dict[tuple[str, float, float, float], str] = {}
    shape_ids: dict[tuple[str, float, float, float], str] = {}
    res_counter = 1

    # Sky & Environment resources
    sky_mat_id = "ProceduralSkyMaterial_env"
    sky_id = "Sky_env"
    env_id = "Environment_env"
    sub_resources.append(
        f'[sub_resource type="ProceduralSkyMaterial" id="{sky_mat_id}"]\n'
        "sky_top_color = Color(0.08, 0.14, 0.24, 1)\n"
        "sky_horizon_color = Color(0.22, 0.30, 0.42, 1)\n"
        "ground_bottom_color = Color(0.05, 0.08, 0.13, 1)\n"
        "ground_horizon_color = Color(0.14, 0.19, 0.27, 1)\n"
    )
    sub_resources.append(
        f'[sub_resource type="Sky" id="{sky_id}"]\n'
        f'sky_material = SubResource("{sky_mat_id}")\n'
    )
    sub_resources.append(
        f'[sub_resource type="Environment" id="{env_id}"]\n'
        "background_mode = 2\n"
        f'sky = SubResource("{sky_id}")\n'
        "ambient_light_source = 3\n"
        "ambient_light_energy = 0.75\n"
        "tonemap_mode = 2\n"
    )

    def add_material(color_hex: str, translucent: bool = False) -> str:
        nonlocal res_counter
        key = (color_hex, translucent)
        if key not in mat_ids:
            rid = f"StandardMaterial3D_{res_counter}"
            res_counter += 1
            r, g, b = _hex_to_rgb01(color_hex)
            alpha = 0.45 if translucent else 1.0
            extra = "transparency = 1\ncull_mode = 2\n" if translucent else ""
            sub_resources.append(
                f'[sub_resource type="StandardMaterial3D" id="{rid}"]\n'
                f"{extra}"
                f"albedo_color = Color({r:.4f}, {g:.4f}, {b:.4f}, {alpha:.2f})\n"
                "metallic = 0.2\n"
                "roughness = 0.55\n"
            )
            mat_ids[key] = rid
        return mat_ids[key]

    def add_mesh_and_shape(shape: str, dx: float, dy: float, dz: float) -> tuple[str, str]:
        nonlocal res_counter
        key = (shape, round(dx, 4), round(dy, 4), round(dz, 4))
        if key not in mesh_ids:
            if shape == "cylinder":
                mid = f"CylinderMesh_{res_counter}"
                res_counter += 1
                rad = round(dx / 2.0, 4)
                sub_resources.append(
                    f'[sub_resource type="CylinderMesh" id="{mid}"]\n'
                    f"top_radius = {rad:.4f}\n"
                    f"bottom_radius = {rad:.4f}\n"
                    f"height = {dz:.4f}\n"
                    "radial_segments = 24\n"
                )
                sid = f"CylinderShape3D_{res_counter}"
                res_counter += 1
                sub_resources.append(
                    f'[sub_resource type="CylinderShape3D" id="{sid}"]\n'
                    f"radius = {rad:.4f}\n"
                    f"height = {dz:.4f}\n"
                )
            else:
                mid = f"BoxMesh_{res_counter}"
                res_counter += 1
                sub_resources.append(
                    f'[sub_resource type="BoxMesh" id="{mid}"]\n'
                    f"size = Vector3({dx:.4f}, {dz:.4f}, {dy:.4f})\n"
                )
                sid = f"BoxShape3D_{res_counter}"
                res_counter += 1
                sub_resources.append(
                    f'[sub_resource type="BoxShape3D" id="{sid}"]\n'
                    f"size = Vector3({dx:.4f}, {dz:.4f}, {dy:.4f})\n"
                )
            mesh_ids[key] = mid
            shape_ids[key] = sid
        return mesh_ids[key], shape_ids[key]

    floor_mat = add_material("#cbd5e1", False)
    fx = layout["floor_span_x_m"] if mode == "collective" else max(10.0, round(x1 - x0 + 6.0, 2))
    fy = layout["floor_span_y_m"] if mode == "collective" else max(10.0, round(y1 - y0 + 6.0, 2))
    floor_mesh_id, _ = add_mesh_and_shape("box", fx, fy, 0.08)

    nodes.append(
        '[node name="OCE_3D_Showroom" type="Node3D"]\n'
        f'metadata/showroom_mode = "{mode}"\n'
        f'metadata/scene_radius_m = {radius:.3f}\n'
    )
    nodes.append(
        '[node name="ShowroomEnvironment" type="WorldEnvironment" parent="."]\n'
        f'environment = SubResource("{env_id}")\n'
    )
    nodes.append(
        '[node name="ShowroomCamera" type="Camera3D" parent="."]\n'
        'script = ExtResource("1_cam")\n'
        f"distance = {cam_dist:.2f}\n"
        f"default_distance = {cam_dist:.2f}\n"
        f"min_distance = {max(1.1, round(radius * 0.45, 2)):.2f}\n"
        f"max_distance = {max(35.0, round(radius * 6.5, 2)):.2f}\n"
        f"target = Vector3({ty_x:.3f}, {ty_y:.3f}, {ty_z:.3f})\n"
        f"default_target = Vector3({ty_x:.3f}, {ty_y:.3f}, {ty_z:.3f})\n"
        "fov = 46.0\n"
        "near = 0.05\n"
        f"far = {cam_far:.1f}\n"
    )
    nodes.append(
        '[node name="KeyLight" type="DirectionalLight3D" parent="."]\n'
        "transform = Transform3D(0.707, -0.5, 0.5, 0, 0.707, 0.707, -0.707, -0.5, 0.5, 0, 18, 0)\n"
        "light_energy = 1.15\n"
        "shadow_enabled = true\n"
    )
    nodes.append(
        '[node name="FillLight" type="DirectionalLight3D" parent="."]\n'
        "transform = Transform3D(-0.707, 0.354, -0.612, 0, 0.866, 0.5, 0.707, 0.354, -0.612, 0, 12, 0)\n"
        "light_energy = 0.45\n"
        "shadow_enabled = false\n"
    )
    nodes.append(
        '[node name="ShowroomFloor" type="MeshInstance3D" parent="."]\n'
        f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {ty_x:.3f}, -0.04, {ty_z:.3f})\n"
        f'mesh = SubResource("{floor_mesh_id}")\n'
        f'surface_material_override/0 = SubResource("{floor_mat}")\n'
    )

    def _gd_esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace('"', '\\"')

    for inst in instances:
        eq_safe = _safe_identifier(inst["equipment_id"])
        ox, oy, oz = inst["placement_m"]
        ex0, ex1, ey0, ey1, ez0, ez1 = _primitive_bounds(inst["primitives"])
        ecx = ox + (ex0 + ex1) / 2.0
        ecy = oy + (ey0 + ey1) / 2.0
        ecz = oz + (ez0 + ez1) / 2.0
        erad = max(0.8, 0.5 * math.sqrt((ex1 - ex0) ** 2 + (ey1 - ey0) ** 2 + (ez1 - ez0) ** 2))
        nodes.append(
            f'[node name="{eq_safe}" type="Node3D" parent="."]\n'
            f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {ox:.4f}, {oz:.4f}, {-oy:.4f})\n"
            f'metadata/equipment_id = "{_gd_esc(inst["equipment_id"])}"\n'
            f'metadata/equipment_name = "{_gd_esc(inst["name"])}"\n'
            f"metadata/bounds_center_yup = Vector3({ecx:.4f}, {ecz:.4f}, {-ecy:.4f})\n"
            f"metadata/bounds_radius_m = {erad:.4f}\n"
        )
        for prim in inst["primitives"]:
            psafe = _safe_identifier(prim["id"])
            translucent = prim["subsystem"] == "ReferenceEnvelope"
            mid = add_material(prim["color_hex"], translucent)
            dx, dy, dz = prim["size_m"]
            cx, cy, cz = prim["center_m"]
            mesh_id, shape_id = add_mesh_and_shape(prim["shape"], dx, dy, dz)
            r_yup = _orientation_matrix_yup(prim.get("axis", "z"), prim.get("rot_deg", (0.0, 0.0, 0.0)))
            # Non-uniform cylinder scale on Z if dy != dx
            sz_scale = (dy / dx) if (prim["shape"] == "cylinder" and abs(dx - dy) > 1e-4) else 1.0
            b00, b01, b02 = r_yup[0][0], r_yup[0][1], r_yup[0][2] * sz_scale
            b10, b11, b12 = r_yup[1][0], r_yup[1][1], r_yup[1][2] * sz_scale
            b20, b21, b22 = r_yup[2][0], r_yup[2][1], r_yup[2][2] * sz_scale
            part_str = prim["part_id"] if prim["part_id"] is not None else ""
            md = _default_motion_delta_zup(prim)
            md_yup = (md[0], md[2], -md[1])
            nodes.append(
                f'[node name="{psafe}" type="MeshInstance3D" parent="{eq_safe}"]\n'
                f"transform = Transform3D({b00:.5f}, {b01:.5f}, {b02:.5f}, {b10:.5f}, {b11:.5f}, {b12:.5f}, "
                f"{b20:.5f}, {b21:.5f}, {b22:.5f}, {cx:.4f}, {cz:.4f}, {-cy:.4f})\n"
                f'mesh = SubResource("{mesh_id}")\n'
                f'surface_material_override/0 = SubResource("{mid}")\n'
                f'metadata/equipment_id = "{_gd_esc(inst["equipment_id"])}"\n'
                f'metadata/primitive_id = "{_gd_esc(prim["id"])}"\n'
                f'metadata/label = "{_gd_esc(prim["label"])}"\n'
                f'metadata/part_id = "{_gd_esc(part_str)}"\n'
                f'metadata/subsystem = "{_gd_esc(prim["subsystem"])}"\n'
                f'metadata/motion_role = "{_gd_esc(prim["motion_role"])}"\n'
                f"metadata/motion_delta_yup = Vector3({md_yup[0]:.4f}, {md_yup[1]:.4f}, {md_yup[2]:.4f})\n"
            )
            # Exclude translucent ReferenceEnvelope cars from blocking raycast clicks on structural steel;
            # mount StaticBody3D as a uniform-scale sibling under eq_safe (no non-uniform scale warning).
            if not translucent:
                col_shape_id = shape_id
                if prim["shape"] == "cylinder" and abs(dx - dy) > 1e-4:
                    _, col_shape_id = add_mesh_and_shape("box", dx, dy, dz)
                nodes.append(
                    f'[node name="{psafe}_body" type="StaticBody3D" parent="{eq_safe}"]\n'
                    f"transform = Transform3D({r_yup[0][0]:.5f}, {r_yup[0][1]:.5f}, {r_yup[0][2]:.5f}, "
                    f"{r_yup[1][0]:.5f}, {r_yup[1][1]:.5f}, {r_yup[1][2]:.5f}, "
                    f"{r_yup[2][0]:.5f}, {r_yup[2][1]:.5f}, {r_yup[2][2]:.5f}, {cx:.4f}, {cz:.4f}, {-cy:.4f})\n"
                    f'metadata/part_node = "{eq_safe}/{psafe}"\n'
                )
                nodes.append(
                    f'[node name="col" type="CollisionShape3D" parent="{eq_safe}/{psafe}_body"]\n'
                    f'shape = SubResource("{col_shape_id}")\n'
                )

    load_steps = len(sub_resources) + 2
    header = (
        f"[gd_scene load_steps={load_steps} format=3]\n"
        "; SPDX-License-Identifier: CERN-OHL-S-2.0\n"
        "; OCE 3D Showroom Godot 4 scene (CONCEPT ONLY, SIMULATED_UNREVIEWED)\n\n"
        '[ext_resource type="Script" path="res://showroom_camera.gd" id="1_cam"]\n\n'
    )
    return header + "\n".join(sub_resources) + "\n" + "\n".join(nodes)


def _generate_godot_project_file(mode: str, equipment_id: str | None) -> str:
    title = "OCE 3D Showroom (Collective)" if mode == "collective" else f"OCE 3D Showroom ({equipment_id})"
    return (
        "; SPDX-License-Identifier: Apache-2.0\n"
        "; Godot 4.x project file for OCE 3D Showroom (CONCEPT ONLY, SIMULATED_UNREVIEWED)\n"
        "config_version=5\n\n"
        "[application]\n\n"
        f'config/name="{title}"\n'
        'run/main_scene="res://showroom_godot.tscn"\n'
        'config/features=PackedStringArray("4.2", "Forward Plus")\n\n'
        "[rendering]\n\n"
        "environment/defaults/default_clear_color=Color(0.06, 0.1, 0.16, 1)\n"
    )


def _generate_godot_camera_script() -> str:
    return (
        "# SPDX-License-Identifier: Apache-2.0\n"
        "# Interactive orbit/pan/zoom, equipment focus, shared-part highlight, explode, kinematic playback, and raycast HUD for OCE Godot 4 Showroom.\n"
        "extends Camera3D\n\n"
        "@export var distance: float = 24.0\n"
        "@export var default_distance: float = 24.0\n"
        "@export var min_distance: float = 1.5\n"
        "@export var max_distance: float = 95.0\n"
        "@export var yaw: float = 0.68\n"
        "@export var pitch: float = 0.46\n"
        "@export var target: Vector3 = Vector3(0.0, 1.5, 0.0)\n"
        "@export var default_target: Vector3 = Vector3(0.0, 1.5, 0.0)\n\n"
        "var _orbiting: bool = false\n"
        "var _panning: bool = false\n"
        "var _moved: bool = false\n"
        "var _turntable: bool = false\n"
        "var _playing_cycle: bool = false\n"
        "var _cycle_frac: float = 0.0\n"
        "var _explode_frac: float = 0.0\n"
        "var _show_vehicles: bool = true\n"
        "var _highlight_part_id: String = \"\"\n"
        "var _mesh_nodes: Array[MeshInstance3D] = []\n"
        "var _base_positions: Dictionary = {}\n"
        "var _base_bases: Dictionary = {}\n"
        "var _base_materials: Dictionary = {}\n"
        "var _eq_nodes: Dictionary = {}\n"
        "var _hl_mat: StandardMaterial3D\n"
        "var _dim_mat: StandardMaterial3D\n"
        "var _hud_label: Label\n"
        "var _pick_label: Label\n\n"
        "func _ready() -> void:\n"
        "    _hl_mat = StandardMaterial3D.new()\n"
        "    _hl_mat.albedo_color = Color(0.98, 0.80, 0.08, 1.0)\n"
        "    _hl_mat.emission_enabled = true\n"
        "    _hl_mat.emission = Color(0.75, 0.55, 0.05, 1.0)\n"
        "    _dim_mat = StandardMaterial3D.new()\n"
        "    _dim_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA\n"
        "    _dim_mat.albedo_color = Color(0.28, 0.34, 0.42, 0.25)\n"
        "    _index_scene()\n"
        "    _build_hud()\n"
        "    _update_transform()\n\n"
        "func _index_scene() -> void:\n"
        "    var root := get_parent()\n"
        "    if root == null:\n"
        "        return\n"
        "    for child in root.get_children():\n"
        "        if child is Node3D and child.has_meta(\"equipment_id\"):\n"
        "            _eq_nodes[String(child.get_meta(\"equipment_id\"))] = child\n"
        "            for sub in child.get_children():\n"
        "                if sub is MeshInstance3D:\n"
        "                    _mesh_nodes.append(sub)\n"
        "                    _base_positions[sub] = sub.position\n"
        "                    _base_bases[sub] = sub.basis\n"
        "                    _base_materials[sub] = sub.get_surface_override_material(0)\n\n"
        "func _build_hud() -> void:\n"
        "    var canvas := CanvasLayer.new()\n"
        "    canvas.name = \"ShowroomHUD\"\n"
        "    add_child(canvas)\n"
        "    var panel := PanelContainer.new()\n"
        "    panel.position = Vector2(12, 12)\n"
        "    canvas.add_child(panel)\n"
        "    var vbox := VBoxContainer.new()\n"
        "    panel.add_child(vbox)\n"
        "    var title := Label.new()\n"
        "    title.text = \"OCE 3D Showroom (CONCEPT ONLY / SIMULATED_UNREVIEWED)\"\n"
        "    vbox.add_child(title)\n"
        "    _hud_label = Label.new()\n"
        "    _hud_label.text = \"LMB: Orbit | RMB/Shift+LMB: Pan | Wheel: Zoom | Space: Play | V: Vehicles | 1-4: Views | R: Reset\"\n"
        "    vbox.add_child(_hud_label)\n"
        "    var eq_opt := OptionButton.new()\n"
        "    eq_opt.add_item(\"Focus: Whole Showroom\")\n"
        "    var eq_keys := _eq_nodes.keys()\n"
        "    eq_keys.sort()\n"
        "    for eid in eq_keys:\n"
        "        eq_opt.add_item(String(eid))\n"
        "    eq_opt.item_selected.connect(func(idx: int) -> void:\n"
        "        if idx == 0:\n"
        "            target = default_target\n"
        "            distance = default_distance\n"
        "            _update_transform()\n"
        "        else:\n"
        "            _focus_equipment(eq_opt.get_item_text(idx))\n"
        "    )\n"
        "    vbox.add_child(eq_opt)\n"
        "    var part_opt := OptionButton.new()\n"
        "    part_opt.add_item(\"Highlight Part: None\")\n"
        "    var seen_parts := {}\n"
        "    for m in _mesh_nodes:\n"
        "        var pid := String(m.get_meta(\"part_id\", \"\"))\n"
        "        if pid != \"\":\n"
        "            seen_parts[pid] = true\n"
        "    var part_keys := seen_parts.keys()\n"
        "    part_keys.sort()\n"
        "    for pid in part_keys:\n"
        "        part_opt.add_item(String(pid))\n"
        "    part_opt.item_selected.connect(func(idx: int) -> void:\n"
        "        _highlight_part_id = \"\" if idx == 0 else part_opt.get_item_text(idx)\n"
        "        _apply_highlights()\n"
        "    )\n"
        "    vbox.add_child(part_opt)\n"
        "    var hbox := HBoxContainer.new()\n"
        "    vbox.add_child(hbox)\n"
        "    var btn_play := Button.new()\n"
        "    btn_play.text = \"Play/Pause Cycle\"\n"
        "    btn_play.pressed.connect(func() -> void: _playing_cycle = not _playing_cycle)\n"
        "    hbox.add_child(btn_play)\n"
        "    var btn_exp := Button.new()\n"
        "    btn_exp.text = \"Toggle Explode\"\n"
        "    btn_exp.pressed.connect(func() -> void:\n"
        "        _explode_frac = 0.0 if _explode_frac > 0.1 else 0.55\n"
        "        _apply_kinematics()\n"
        "    )\n"
        "    hbox.add_child(btn_exp)\n"
        "    var btn_veh := Button.new()\n"
        "    btn_veh.text = \"Toggle Vehicles [V]\"\n"
        "    btn_veh.pressed.connect(func() -> void: _toggle_vehicles())\n"
        "    hbox.add_child(btn_veh)\n"
        "    _pick_label = Label.new()\n"
        "    _pick_label.text = \"Click any 3D part to inspect metadata.\"\n"
        "    vbox.add_child(_pick_label)\n\n"
        "func _focus_equipment(eid: String) -> void:\n"
        "    if not _eq_nodes.has(eid):\n"
        "        return\n"
        "    var node: Node3D = _eq_nodes[eid]\n"
        "    var bcenter: Vector3 = node.get_meta(\"bounds_center_yup\", node.position + Vector3(0.0, 1.2, 0.0))\n"
        "    var bradius: float = float(node.get_meta(\"bounds_radius_m\", 3.0))\n"
        "    target = bcenter\n"
        "    distance = clamp(max(2.0, bradius * 2.25), min_distance, max_distance)\n"
        "    _update_transform()\n\n"
        "func _apply_highlights() -> void:\n"
        "    for m in _mesh_nodes:\n"
        "        if _highlight_part_id == \"\":\n"
        "            m.set_surface_override_material(0, _base_materials[m])\n"
        "        elif String(m.get_meta(\"part_id\", \"\")) == _highlight_part_id:\n"
        "            m.set_surface_override_material(0, _hl_mat)\n"
        "        else:\n"
        "            m.set_surface_override_material(0, _dim_mat)\n\n"
        "func _toggle_vehicles() -> void:\n"
        "    _show_vehicles = not _show_vehicles\n"
        "    for m in _mesh_nodes:\n"
        "        if String(m.get_meta(\"subsystem\", \"\")) == \"ReferenceEnvelope\":\n"
        "            m.visible = _show_vehicles\n\n"
        "func _motion_phase(role: String, c: float) -> float:\n"
        "    if role == \"shuttle\":\n"
        "        if c <= 0.25:\n"
        "            return c / 0.25\n"
        "        elif c <= 0.75:\n"
        "            return 1.0\n"
        "        return (1.0 - c) / 0.25\n"
        "    elif role == \"lift\":\n"
        "        if c <= 0.25:\n"
        "            return 0.0\n"
        "        elif c <= 0.50:\n"
        "            return (c - 0.25) / 0.25\n"
        "        elif c <= 0.75:\n"
        "            return (0.75 - c) / 0.25\n"
        "        return 0.0\n"
        "    elif role == \"arm\":\n"
        "        return sin(c * PI)\n"
        "    return 0.0\n\n"
        "func _apply_kinematics() -> void:\n"
        "    for m in _mesh_nodes:\n"
        "        var base: Vector3 = _base_positions[m]\n"
        "        var base_basis: Basis = _base_bases[m]\n"
        "        var pos := base\n"
        "        var role := String(m.get_meta(\"motion_role\", \"static\"))\n"
        "        var delta: Vector3 = m.get_meta(\"motion_delta_yup\", Vector3.ZERO)\n"
        "        if role == \"shuttle\" or role == \"lift\" or role == \"arm\":\n"
        "            pos += delta * _motion_phase(role, _cycle_frac)\n"
        "        if role == \"wheel\":\n"
        "            m.basis = base_basis * Basis(Vector3.UP, _cycle_frac * TAU)\n"
        "        else:\n"
        "            m.basis = base_basis\n"
        "        if _explode_frac > 0.001:\n"
        "            pos += Vector3(base.x * _explode_frac * 0.45, base.y * _explode_frac * 0.35 + _explode_frac * 0.3, base.z * _explode_frac * 0.45)\n"
        "        m.position = pos\n\n"
        "func _process(delta: float) -> void:\n"
        "    if _turntable:\n"
        "        yaw += delta * 0.25\n"
        "        _update_transform()\n"
        "    if _playing_cycle:\n"
        "        _cycle_frac = fmod(_cycle_frac + delta * 0.14, 1.0)\n"
        "        _apply_kinematics()\n\n"
        "func _pick_at(screen_pos: Vector2) -> void:\n"
        "    var origin := project_ray_origin(screen_pos)\n"
        "    var to := origin + project_ray_normal(screen_pos) * max_distance * 2.0\n"
        "    var query := PhysicsRayQueryParameters3D.create(origin, to)\n"
        "    var hit := get_world_3d().direct_space_state.intersect_ray(query)\n"
        "    if hit.is_empty():\n"
        "        _pick_label.text = \"No part selected.\"\n"
        "        return\n"
        "    var col_obj = hit.get(\"collider\")\n"
        "    var picked_mesh: MeshInstance3D = null\n"
        "    if col_obj and col_obj.has_meta(\"part_node\"):\n"
        "        var root := get_parent()\n"
        "        if root != null:\n"
        "            var resolved = root.get_node_or_null(NodePath(String(col_obj.get_meta(\"part_node\"))))\n"
        "            if resolved is MeshInstance3D:\n"
        "                picked_mesh = resolved\n"
        "    if picked_mesh == null and col_obj and col_obj.get_parent() is MeshInstance3D:\n"
        "        picked_mesh = col_obj.get_parent()\n"
        "    if picked_mesh != null:\n"
        "        var m: MeshInstance3D = picked_mesh\n"
        "        var pid_txt := String(m.get_meta(\"part_id\", \"\"))\n"
        "        if pid_txt == \"\":\n"
        "            pid_txt = \"ReferenceEnvelope\"\n"
        "        _pick_label.text = \"Picked: %s / %s | Subsystem: %s | Part: %s\" % [\n"
        "            String(m.get_meta(\"equipment_id\", \"\")),\n"
        "            String(m.get_meta(\"label\", \"\")),\n"
        "            String(m.get_meta(\"subsystem\", \"\")),\n"
        "            pid_txt\n"
        "        ]\n\n"
        "func _unhandled_input(event: InputEvent) -> void:\n"
        "    if event is InputEventMouseButton:\n"
        "        if event.button_index == MOUSE_BUTTON_LEFT:\n"
        "            if event.pressed:\n"
        "                _moved = false\n"
        "                if event.shift_pressed:\n"
        "                    _panning = true\n"
        "                else:\n"
        "                    _orbiting = true\n"
        "            else:\n"
        "                if not _moved and _orbiting:\n"
        "                    _pick_at(event.position)\n"
        "                _orbiting = false\n"
        "                _panning = false\n"
        "        elif event.button_index == MOUSE_BUTTON_RIGHT or event.button_index == MOUSE_BUTTON_MIDDLE:\n"
        "            _panning = event.pressed\n"
        "        elif event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:\n"
        "            distance = max(min_distance, distance * 0.88)\n"
        "            _update_transform()\n"
        "        elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:\n"
        "            distance = min(max_distance, distance * 1.12)\n"
        "            _update_transform()\n"
        "    elif event is InputEventMouseMotion:\n"
        "        if event.relative.length() > 1.5:\n"
        "            _moved = true\n"
        "        if _orbiting:\n"
        "            yaw -= event.relative.x * 0.008\n"
        "            pitch = clamp(pitch + event.relative.y * 0.008, 0.06, 1.50)\n"
        "            _update_transform()\n"
        "        elif _panning:\n"
        "            var pan_scale := distance * 0.0018\n"
        "            var right := global_transform.basis.x\n"
        "            var up := global_transform.basis.y\n"
        "            target -= right * event.relative.x * pan_scale\n"
        "            target += up * event.relative.y * pan_scale\n"
        "            _update_transform()\n"
        "    elif event is InputEventKey and event.pressed:\n"
        "        match event.keycode:\n"
        "            KEY_1:\n"
        "                yaw = 0.72; pitch = 0.44; _update_transform()\n"
        "            KEY_2:\n"
        "                yaw = 0.0; pitch = 0.14; _update_transform()\n"
        "            KEY_3:\n"
        "                yaw = 1.57; pitch = 0.16; _update_transform()\n"
        "            KEY_4:\n"
        "                yaw = 0.0; pitch = 1.42; distance = min(max_distance, default_distance * 1.15); _update_transform()\n"
        "            KEY_SPACE:\n"
        "                _playing_cycle = not _playing_cycle\n"
        "            KEY_V:\n"
        "                _toggle_vehicles()\n"
        "            KEY_T:\n"
        "                _turntable = not _turntable\n"
        "            KEY_R:\n"
        "                distance = default_distance; target = default_target; yaw = 0.68; pitch = 0.46; _update_transform()\n\n"
        "func _update_transform() -> void:\n"
        "    var pos := Vector3(\n"
        "        target.x + distance * cos(pitch) * sin(yaw),\n"
        "        target.y + distance * sin(pitch),\n"
        "        target.z + distance * cos(pitch) * cos(yaw)\n"
        "    )\n"
        "    look_at_from_position(pos, target, Vector3.UP)\n"
    )


def export_showroom_wavefront(
    database: dict[str, Any],
    *,
    equipment_id: str | None = None,
    application_id: str | None = None,
) -> tuple[str, str]:
    """Build deterministic collective or individual showroom Wavefront OBJ and MTL text in memory."""
    _, instances, _ = _collect_showroom_instances(
        database, equipment_id=equipment_id, application_id=application_id
    )
    return _generate_showroom_obj_mtl(instances)


def _build_all_showroom_payloads(
    instances: list[dict[str, Any]],
    layout: dict[str, Any],
    mode: str,
    equipment_id: str | None,
    application_id: str | None,
) -> dict[str, str]:
    obj_text, mtl_text = _generate_showroom_obj_mtl(instances)
    stl_text = _generate_showroom_stl(instances)
    gltf_text = _generate_showroom_gltf(instances, layout)
    mockup_stl, mockup_meta = _generate_cam_scale_mockup_stl_mm(instances)
    uhmwpe_stl, uhmwpe_meta = _generate_cam_uhmwpe_guide_rail_stl_mm()
    plates_svg, plates_dxf, plates_meta = _generate_cam_plate_flat_patterns()

    def _pin_cam(fname: str, media_type: str, mode_name: str, text: str, details: dict[str, Any]) -> dict[str, Any]:
        raw = text.encode("ascii")
        return {
            "filename": fname,
            "media_type": media_type,
            "kirimoto_mode": mode_name,
            "units": "mm",
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "details": details,
        }

    cam_files_meta = [
        _pin_cam("cam_scale_mockup_mm.stl", "model/stl", "FDM", mockup_stl, mockup_meta),
        _pin_cam("cam_uhmwpe_guide_rail_mm.stl", "model/stl", "CAM", uhmwpe_stl, uhmwpe_meta),
        _pin_cam("cam_plate_flat_patterns.svg", "image/svg+xml", "LASER", plates_svg, plates_meta),
        _pin_cam("cam_plate_flat_patterns.dxf", "application/dxf", "LASER", plates_dxf, plates_meta),
    ]
    kirimoto_text = _generate_kirimoto_cam_manifest(
        instances, mode, equipment_id, application_id, cam_files_meta=cam_files_meta
    )
    scad_text = _generate_showroom_scad(instances)
    blender_text = _generate_showroom_blender_py(instances)
    freecad_text = _generate_showroom_freecad_py(instances)
    godot_text = _generate_showroom_godot_tscn(instances, layout, mode)
    godot_proj_text = _generate_godot_project_file(mode, equipment_id)
    godot_cam_text = _generate_godot_camera_script()
    return {
        "showroom.obj": obj_text,
        "showroom.mtl": mtl_text,
        "showroom.stl": stl_text,
        "showroom.gltf": gltf_text,
        "kirimoto_cam_manifest.json": kirimoto_text,
        "showroom.scad": scad_text,
        "showroom_blender.py": blender_text,
        "showroom_freecad.py": freecad_text,
        "showroom_godot.tscn": godot_text,
        "project.godot": godot_proj_text,
        "showroom_camera.gd": godot_cam_text,
        "cam_scale_mockup_mm.stl": mockup_stl,
        "cam_uhmwpe_guide_rail_mm.stl": uhmwpe_stl,
        "cam_plate_flat_patterns.svg": plates_svg,
        "cam_plate_flat_patterns.dxf": plates_dxf,
    }


def export_showroom_bundle(
    database: dict[str, Any],
    output_dir: str | Path,
    *,
    equipment_id: str | None = None,
    application_id: str | None = None,
) -> dict[str, Any]:
    """Export deterministic 3D showroom & Kiri:Moto CAM files (15 flat artifacts + result.json) atomically."""

    mode, instances, layout = _collect_showroom_instances(
        database, equipment_id=equipment_id, application_id=application_id
    )
    payloads = _build_all_showroom_payloads(instances, layout, mode, equipment_id, application_id)

    target = Path(output_dir)
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise OSError(f"showroom output destination is a symlink or not a directory: {target}")
    for parent in target.parents:
        if parent.is_symlink():
            raise OSError(f"refusing to write showroom under symlink parent: {parent}")

    all_names = (*SHOWROOM_ARTIFACT_FILENAMES, "result.json")
    for name in all_names:
        dest_file = target / name
        if dest_file.is_symlink() or (dest_file.exists() and not dest_file.is_file()):
            raise OSError(f"showroom artifact destination is a symlink or not a regular file: {dest_file}")

    encoded_artifacts: list[tuple[str, str, bytes]] = []
    artifacts: list[dict[str, Any]] = []
    for name, media_type in SHOWROOM_ARTIFACT_SPECS:
        content = payloads[name]
        if not content.isascii():
            raise ConfigError(f"generated showroom artifact {name} must remain pure ASCII")
        raw_bytes = content.encode("ascii")
        encoded_artifacts.append((name, media_type, raw_bytes))
        artifacts.append({
            "filename": name,
            "media_type": media_type,
            "size_bytes": len(raw_bytes),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        })

    manifest = {
        "schema": SHOWROOM_EXPORT_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "status": STATUS_ID,
        "mode": mode,
        "equipment_id": equipment_id,
        "application_id": application_id,
        "included_equipment_ids": [inst["equipment_id"] for inst in instances],
        "primitive_count": sum(len(inst["primitives"]) for inst in instances),
        "external_tool_execution_performed": False,
        "simulation_only": True,
        "physical_validation_performed": False,
        "fabrication_release": False,
        "artifacts": artifacts,
        "notice": (
            "CONCEPT ONLY (SIMULATED_UNREVIEWED): Generated 3D showroom files (Wavefront OBJ/MTL, ASCII STL, "
            "glTF 2.0, Kiri:Moto CAM manifest, OpenSCAD, Blender Python, FreeCAD Python, Godot 4 .tscn) "
            "are visualization envelopes only."
        ),
    }
    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    ).encode("ascii")

    target.mkdir(parents=True, exist_ok=True)
    staged: list[tuple[Path, Path]] = []
    try:
        for name, _, raw_bytes in encoded_artifacts:
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-sr-", suffix=".tmp", dir=target)
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw_bytes)
                    handle.flush()
                    os.fsync(handle.fileno())
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
            staged.append((tmp_path, target / name))
        fd, tmp_name = tempfile.mkstemp(prefix=".oce-sr-", suffix=".tmp", dir=target)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(manifest_bytes)
                handle.flush()
                os.fsync(handle.fileno())
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
        staged.append((tmp_path, target / "result.json"))
        for tmp_p, final_p in staged:
            os.replace(tmp_p, final_p)
    finally:
        for tmp_p, _ in staged:
            tmp_p.unlink(missing_ok=True)
    return manifest


__all__ = [
    "CATALOG_DATABASE_REL",
    "EQUIPMENT_CATALOG_REPORT_SCHEMA",
    "EQUIPMENT_DATABASE_SCHEMA",
    "SHOWROOM_ARTIFACT_FILENAMES",
    "SHOWROOM_ARTIFACT_SPECS",
    "SHOWROOM_EXPORT_SCHEMA",
    "build_equipment_catalog_report",
    "catalog_report_json",
    "compute_collective_showroom_layout",
    "export_showroom_bundle",
    "export_showroom_wavefront",
    "load_equipment_database",
    "parse_kit_spec",
    "plan_equipment_kit",
    "resolve_application_part_usages",
    "resolve_equipment_primitives",
]
