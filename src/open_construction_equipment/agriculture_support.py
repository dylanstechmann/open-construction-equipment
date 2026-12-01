# SPDX-License-Identifier: Apache-2.0
"""Opt-in synthetic agriculture-support role-class task-window export.

Maps the shared OCE role-class vocabulary (`human`, `wheeled-concept`,
`tracked-concept`, `humanoid-concept` - the same strings used by the sibling
rural-florida-agriculture yard-schedule `role_class` field and by
`projects/bunker01/construction/robot-interface-register.csv`) to synthetic
farm task windows.

The export is an identity/vocabulary cross-reference only: it joins no farm
energy ledger, allocates no curtailed solar, adds no one-time construction
energy, and leaves every BG-* human gate unresolved. It is never a farm
schedule, equipment capability claim, agronomic result, or authorization for
physical work.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .bunker import (
    PROJECT_ID,
    Provenance,
    _provenance,
    _provenance_json,
    _xml_string,
    load_quality_gates,
)
from .config import ConfigError, _keys, _mapping, _string, load_json
from .geohazard_rural import reject_private_location_data

AGRICULTURE_SUPPORT_SCHEMA = "open-construction-equipment/agriculture-support/1"
SCHEMA_VERSION = "1.0.0"
PLATFORM_ID = "OCE-CTL-01"
COMPONENT_ID = "BF-001"
MINUTES_PER_DAY = 1440

_ALLOWED_ROLE_CLASSES = (
    "human",
    "wheeled-concept",
    "tracked-concept",
    "humanoid-concept",
)
_ALLOWED_TASK_FAMILIES = (
    "equipment_staging",
    "material_handoff",
    "survey_walkdown",
    "standby_contrast",
)
_FARM_YARD_SCHEDULE_ROLE_CLASSES = ("tracked-concept", "humanoid-concept")
_TASKS_CANONICAL_PATH = "examples/operations/synthetic-agriculture-support-tasks.json"
_QUALITY_GATES_CANONICAL_PATH = "projects/bunker01/construction/quality-gates.csv"
_GATE_IDS = tuple(f"BG-{number:03d}" for number in range(1, 16))
_WINDOW_ID_RE = re.compile(r"[a-z][a-z0-9_]{1,63}\Z")
_EXPORT_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,63}\Z")
_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class FarmTaskWindow:
    window_id: str
    role_class: str
    task_family: str
    start_minute: int
    end_minute: int
    basis: str


@dataclass(frozen=True)
class AgricultureSupportInput:
    tasks_id: str
    synthetic_notice: str
    provenance: Provenance
    task_windows: tuple[FarmTaskWindow, ...]


def _sha256_file_hex(path: str | Path) -> str:
    source = Path(path)
    try:
        payload = source.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read {source} for SHA-256 pin: {exc}") from exc
    return hashlib.sha256(payload).hexdigest()


def parse_agriculture_support_input(data: dict[str, Any]) -> AgricultureSupportInput:
    """Strictly parse synthetic farm task windows with the shared role-class vocabulary."""
    reject_private_location_data(data, "agricultureSupportInput")
    root = _mapping(data, "agriculture support input")
    required = {
        "spdxLicenseIdentifier",
        "schemaVersion",
        "tasksId",
        "platformId",
        "componentId",
        "projectId",
        "unitSystem",
        "simulationOnly",
        "physicalOperationAuthorized",
        "agronomicClaimAllowed",
        "constructionAuthorized",
        "physicalValidationPerformed",
        "oneTimeConstructionEnergyIncluded",
        "farmEnergyLedgerJoined",
        "syntheticNotice",
        "provenance",
        "taskWindows",
    }
    _keys(root, required, set(), "agriculture support input")
    constants = {
        "spdxLicenseIdentifier": "CC-BY-SA-4.0",
        "schemaVersion": SCHEMA_VERSION,
        "platformId": PLATFORM_ID,
        "componentId": COMPONENT_ID,
        "projectId": PROJECT_ID,
        "unitSystem": "SI",
    }
    for key, expected in constants.items():
        if root[key] != expected:
            raise ConfigError(f"agriculture support input.{key} must be {expected}")
    if root["simulationOnly"] is not True:
        raise ConfigError("agriculture support input.simulationOnly must be true")
    for key in (
        "physicalOperationAuthorized",
        "agronomicClaimAllowed",
        "constructionAuthorized",
        "physicalValidationPerformed",
        "oneTimeConstructionEnergyIncluded",
        "farmEnergyLedgerJoined",
    ):
        if root[key] is not False:
            raise ConfigError(
                f"agriculture support input.{key} must be false; no input can authorize physical work, "
                "claim agronomic outcomes, join farm energy, or add construction energy"
            )
    tasks_id = _string(root, "tasksId", "agriculture support input")
    if not _EXPORT_ID_RE.fullmatch(tasks_id):
        raise ConfigError("agriculture support input.tasksId has invalid format")

    raw_windows = root["taskWindows"]
    if not isinstance(raw_windows, list) or not raw_windows:
        raise ConfigError("agriculture support input.taskWindows must be a non-empty array")
    windows: list[FarmTaskWindow] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(raw_windows):
        name = f"agriculture support input.taskWindows[{index}]"
        entry = _mapping(item, name)
        _keys(
            entry,
            {"windowId", "roleClass", "taskFamily", "startMinute", "endMinute", "basis"},
            set(),
            name,
        )
        window_id = _string(entry, "windowId", name)
        if not _WINDOW_ID_RE.fullmatch(window_id):
            raise ConfigError(f"{name}.windowId must be a snake_case identifier")
        if window_id in seen_ids:
            raise ConfigError(f"duplicate agriculture support windowId {window_id}")
        seen_ids.add(window_id)
        role_class = _string(entry, "roleClass", name)
        if role_class not in _ALLOWED_ROLE_CLASSES:
            raise ConfigError(f"{name}.roleClass must be one of {', '.join(_ALLOWED_ROLE_CLASSES)}")
        task_family = _string(entry, "taskFamily", name)
        if task_family not in _ALLOWED_TASK_FAMILIES:
            raise ConfigError(f"{name}.taskFamily must be one of {', '.join(_ALLOWED_TASK_FAMILIES)}")
        start = entry["startMinute"]
        end = entry["endMinute"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= MINUTES_PER_DAY:
            raise ConfigError(f"{name} needs integer 0 <= startMinute < endMinute <= {MINUTES_PER_DAY}")
        windows.append(
            FarmTaskWindow(
                window_id=window_id,
                role_class=role_class,
                task_family=task_family,
                start_minute=start,
                end_minute=end,
                basis=_xml_string(entry["basis"], f"{name}.basis"),
            )
        )
    return AgricultureSupportInput(
        tasks_id=tasks_id,
        synthetic_notice=_xml_string(root["syntheticNotice"], "agriculture support input.syntheticNotice"),
        provenance=_provenance(root["provenance"], "agriculture support input.provenance"),
        task_windows=tuple(windows),
    )


def load_agriculture_support_input(path: str | Path) -> AgricultureSupportInput:
    return parse_agriculture_support_input(load_json(path))


def _window_entry(window: FarmTaskWindow) -> dict[str, Any]:
    return {
        "window_id": window.window_id,
        "role_class": window.role_class,
        "task_family": window.task_family,
        "start_minute": window.start_minute,
        "end_minute": window.end_minute,
        "window_minutes": window.end_minute - window.start_minute,
        "data_classification": "synthetic_assumption",
        "basis": window.basis,
    }


def export_agriculture_support(
    tasks_path: str | Path,
    quality_gates_path: str | Path,
) -> dict[str, Any]:
    """Map the OCE role-class vocabulary to synthetic farm task windows.

    The tasks document and the canonical quality-gates register are pinned by
    exact byte SHA-256. No farm energy ledger is read or joined, no curtailed
    solar is allocated, and no one-time construction energy is added. Every
    BG-* human gate must remain UNRESOLVED or the export fails closed.
    """
    tasks_source = Path(tasks_path)
    gates_source = Path(quality_gates_path)
    model = parse_agriculture_support_input(load_json(tasks_source))
    gates = load_quality_gates(gates_source)
    if len(gates) != len(_GATE_IDS) or sorted(gate.gate_id for gate in gates) != list(_GATE_IDS):
        raise ConfigError("agriculture support requires the canonical 15 BG-* human gates")
    for gate in gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(
                f"quality gate {gate.gate_id} must remain UNRESOLVED for the agriculture-support export"
            )

    grouped: dict[str, list[dict[str, Any]]] = {role: [] for role in _ALLOWED_ROLE_CLASSES}
    for window in model.task_windows:
        grouped[window.role_class].append(_window_entry(window))
    total_minutes = sum(window.end_minute - window.start_minute for window in model.task_windows)

    result = {
        "schema": AGRICULTURE_SUPPORT_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "export_id": model.tasks_id,
        "project_id": PROJECT_ID,
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "simulation_only": True,
        "physical_operation_authorized": False,
        "agronomic_claim_allowed": False,
        "construction_authorized": False,
        "physical_validation_performed": False,
        "one_time_construction_energy_included": False,
        "data_classification": "synthetic_assumption",
        "farm_energy_ledger": {
            "joined": False,
            "farm_energy_values_imported": False,
            "curtailed_solar_allocation_performed": False,
            "separation_notice": (
                "No farm energy ledger is read, joined, allocated, or summed. Farm energy and "
                "curtailed-solar accounting remain entirely in the sibling rural-florida-agriculture "
                "project; this export carries role-class task windows only."
            ),
        },
        "construction_energy_separation": {
            "one_time_construction_energy_added": False,
            "construction_energy_ledger_mutated": False,
            "separation_notice": (
                "One-time BUNKER-01 construction energy (construction-energy.json) is neither read nor "
                "added, and the construction ledger is unmutated. No construction is authorized."
            ),
        },
        "source_pins": {
            "agriculture_support_tasks": {
                "canonical_path": _TASKS_CANONICAL_PATH,
                "sha256": _sha256_file_hex(tasks_source),
                "row_count": len(model.task_windows),
            },
            "quality_gates": {
                "canonical_path": _QUALITY_GATES_CANONICAL_PATH,
                "sha256": _sha256_file_hex(gates_source),
                "row_count": len(gates),
            },
        },
        "human_gate_rollup": {
            "human_gates_total": len(gates),
            "human_gates_resolved": 0,
            "all_human_gates_unresolved": True,
            "acceptance_performed": False,
            "unresolved_human_gate_ids": sorted(gate.gate_id for gate in gates),
        },
        "role_class_vocabulary": {
            "vocabulary_id": "oce-role-class/1",
            "classes": list(_ALLOWED_ROLE_CLASSES),
            "farm_yard_schedule_role_classes_observed": list(_FARM_YARD_SCHEDULE_ROLE_CLASSES),
            "notice": (
                "Shared role-class string vocabulary only: the sibling rural-florida-agriculture yard "
                "schedule tags tracked-concept and humanoid-concept tasks with the same strings. No farm "
                "data, energy, capability, or agronomic claim is imported or made."
            ),
        },
        "role_class_counts": {role: len(grouped[role]) for role in _ALLOWED_ROLE_CLASSES},
        "role_class_task_windows": grouped,
        "task_windows_total": len(model.task_windows),
        "task_window_minutes_total": total_minutes,
        "provenance": _provenance_json(model.provenance),
        "notice": (
            "Synthetic, non-operational agriculture-support role-class task-window mapping only. "
            "simulation_only=true; physical_operation_authorized=false; agronomic_claim_allowed=false. "
            "No farm energy ledger join, no construction energy added, and all 15 BG-* human gates remain "
            "UNRESOLVED."
        ),
    }
    validate_agriculture_support_export(result)
    return result


def validate_agriculture_support_export(export: dict[str, Any]) -> None:
    """Fail closed on malformed exports, privacy leaks, or authorization/vocabulary drift."""
    reject_private_location_data(export, "agricultureSupportExport")
    data = _mapping(export, "agriculture support export")
    required = {
        "schema",
        "schema_version",
        "export_id",
        "project_id",
        "platform_id",
        "component_id",
        "status",
        "simulation_only",
        "physical_operation_authorized",
        "agronomic_claim_allowed",
        "construction_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
        "data_classification",
        "farm_energy_ledger",
        "construction_energy_separation",
        "source_pins",
        "human_gate_rollup",
        "role_class_vocabulary",
        "role_class_counts",
        "role_class_task_windows",
        "task_windows_total",
        "task_window_minutes_total",
        "provenance",
        "notice",
    }
    _keys(data, required, set(), "agriculture support export")
    constants = {
        "schema": AGRICULTURE_SUPPORT_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "project_id": PROJECT_ID,
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "data_classification": "synthetic_assumption",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"agriculture support export.{key} must be {expected}")
    if data["simulation_only"] is not True:
        raise ConfigError("agriculture support export.simulation_only must be true")
    for key in (
        "physical_operation_authorized",
        "agronomic_claim_allowed",
        "construction_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
    ):
        if data[key] is not False:
            raise ConfigError(f"agriculture support export.{key} must be false")
    export_id = _string(data, "export_id", "agriculture support export")
    if not _EXPORT_ID_RE.fullmatch(export_id):
        raise ConfigError("agriculture support export.export_id has invalid format")

    farm = _mapping(data["farm_energy_ledger"], "agriculture support export.farm_energy_ledger")
    _keys(
        farm,
        {"joined", "farm_energy_values_imported", "curtailed_solar_allocation_performed", "separation_notice"},
        set(),
        "agriculture support export.farm_energy_ledger",
    )
    for key in ("joined", "farm_energy_values_imported", "curtailed_solar_allocation_performed"):
        if farm[key] is not False:
            raise ConfigError(f"farm_energy_ledger.{key} must be false; no farm energy ledger join is permitted")
    _xml_string(farm["separation_notice"], "farm_energy_ledger.separation_notice")

    construction = _mapping(
        data["construction_energy_separation"], "agriculture support export.construction_energy_separation",
    )
    _keys(
        construction,
        {"one_time_construction_energy_added", "construction_energy_ledger_mutated", "separation_notice"},
        set(),
        "agriculture support export.construction_energy_separation",
    )
    for key in ("one_time_construction_energy_added", "construction_energy_ledger_mutated"):
        if construction[key] is not False:
            raise ConfigError(f"construction_energy_separation.{key} must be false")
    _xml_string(construction["separation_notice"], "construction_energy_separation.separation_notice")

    pins = _mapping(data["source_pins"], "agriculture support export.source_pins")
    _keys(
        pins, {"agriculture_support_tasks", "quality_gates"}, set(), "agriculture support export.source_pins",
    )
    expected_paths = {
        "agriculture_support_tasks": _TASKS_CANONICAL_PATH,
        "quality_gates": _QUALITY_GATES_CANONICAL_PATH,
    }
    for key, canonical_path in expected_paths.items():
        pin = _mapping(pins[key], f"source_pins.{key}")
        _keys(pin, {"canonical_path", "sha256", "row_count"}, set(), f"source_pins.{key}")
        if pin["canonical_path"] != canonical_path:
            raise ConfigError(f"source_pins.{key}.canonical_path must be {canonical_path}")
        digest = _string(pin, "sha256", f"source_pins.{key}")
        if not _SHA256_RE.fullmatch(digest):
            raise ConfigError(f"source_pins.{key}.sha256 must be a 64-char hex digest")
        if type(pin["row_count"]) is not int or pin["row_count"] <= 0:
            raise ConfigError(f"source_pins.{key}.row_count must be a positive integer")

    rollup = _mapping(data["human_gate_rollup"], "agriculture support export.human_gate_rollup")
    _keys(
        rollup,
        {
            "human_gates_total",
            "human_gates_resolved",
            "all_human_gates_unresolved",
            "acceptance_performed",
            "unresolved_human_gate_ids",
        },
        set(),
        "agriculture support export.human_gate_rollup",
    )
    if rollup["human_gates_total"] != len(_GATE_IDS) or rollup["human_gates_resolved"] != 0:
        raise ConfigError("human_gate_rollup must keep all 15 BG-* human gates unresolved")
    if rollup["all_human_gates_unresolved"] is not True or rollup["acceptance_performed"] is not False:
        raise ConfigError("human_gate_rollup must keep acceptance_performed=false and all gates unresolved")
    if rollup["unresolved_human_gate_ids"] != list(_GATE_IDS):
        raise ConfigError("human_gate_rollup.unresolved_human_gate_ids must list BG-001 through BG-015")

    vocabulary = _mapping(data["role_class_vocabulary"], "agriculture support export.role_class_vocabulary")
    _keys(
        vocabulary,
        {"vocabulary_id", "classes", "farm_yard_schedule_role_classes_observed", "notice"},
        set(),
        "agriculture support export.role_class_vocabulary",
    )
    if vocabulary["vocabulary_id"] != "oce-role-class/1":
        raise ConfigError("role_class_vocabulary.vocabulary_id must be oce-role-class/1")
    if vocabulary["classes"] != list(_ALLOWED_ROLE_CLASSES):
        raise ConfigError("role_class_vocabulary.classes must list the four OCE role classes in canonical order")
    if vocabulary["farm_yard_schedule_role_classes_observed"] != list(_FARM_YARD_SCHEDULE_ROLE_CLASSES):
        raise ConfigError("role_class_vocabulary.farm_yard_schedule_role_classes_observed is invalid")
    _xml_string(vocabulary["notice"], "role_class_vocabulary.notice")

    counts = _mapping(data["role_class_counts"], "agriculture support export.role_class_counts")
    _keys(counts, set(_ALLOWED_ROLE_CLASSES), set(), "agriculture support export.role_class_counts")
    grouped = _mapping(data["role_class_task_windows"], "agriculture support export.role_class_task_windows")
    _keys(grouped, set(_ALLOWED_ROLE_CLASSES), set(), "agriculture support export.role_class_task_windows")

    seen_windows: set[str] = set()
    total_windows = 0
    total_minutes = 0
    for role in _ALLOWED_ROLE_CLASSES:
        rows = grouped[role]
        if not isinstance(rows, list):
            raise ConfigError(f"role_class_task_windows.{role} must be an array")
        if counts[role] != len(rows):
            raise ConfigError(f"role_class_counts.{role} does not match role_class_task_windows.{role}")
        for item in rows:
            name = f"role_class_task_windows.{role}[]"
            entry = _mapping(item, name)
            _keys(
                entry,
                {
                    "window_id",
                    "role_class",
                    "task_family",
                    "start_minute",
                    "end_minute",
                    "window_minutes",
                    "data_classification",
                    "basis",
                },
                set(),
                name,
            )
            if entry["role_class"] != role:
                raise ConfigError(f"{name}.role_class does not match its role group")
            window_id = _string(entry, "window_id", name)
            if not _WINDOW_ID_RE.fullmatch(window_id) or window_id in seen_windows:
                raise ConfigError(f"{name}.window_id is invalid or duplicate")
            seen_windows.add(window_id)
            if entry["task_family"] not in _ALLOWED_TASK_FAMILIES:
                raise ConfigError(f"{name}.task_family is not an allowed synthetic task family")
            start, end, minutes = entry["start_minute"], entry["end_minute"], entry["window_minutes"]
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= MINUTES_PER_DAY:
                raise ConfigError(f"{name} needs integer 0 <= start_minute < end_minute <= {MINUTES_PER_DAY}")
            if type(minutes) is not int or minutes != end - start:
                raise ConfigError(f"{name}.window_minutes does not match its window bounds")
            if entry["data_classification"] != "synthetic_assumption":
                raise ConfigError(f"{name}.data_classification must be synthetic_assumption")
            _xml_string(entry["basis"], f"{name}.basis")
            total_windows += 1
            total_minutes += minutes
    if data["task_windows_total"] != total_windows:
        raise ConfigError("task_windows_total does not match the grouped role-class task windows")
    if data["task_window_minutes_total"] != total_minutes:
        raise ConfigError("task_window_minutes_total does not match the grouped task windows")
    _provenance(data["provenance"], "agriculture support export.provenance")
    _xml_string(data["notice"], "agriculture support export.notice")


def agriculture_support_json(export: dict[str, Any]) -> str:
    validate_agriculture_support_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def write_agriculture_support_result(export: dict[str, Any], output_dir: str | Path) -> Path:
    text = agriculture_support_json(export)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "result.json"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path
