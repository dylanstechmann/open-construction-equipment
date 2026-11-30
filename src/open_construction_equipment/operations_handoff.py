# SPDX-License-Identifier: Apache-2.0
"""Opt-in synthetic operating-equipment handoff and robot-interface exports.

Produces two bounded, non-operational interchange artifacts without mutating
BUNKER-01 one-time construction-energy ledgers or source registers:
1. `open-construction-equipment/operating-handoff/1` for synthetic recurring
   outdoor dry-yard / agricultural / utility-support OCE-CTL-01 (BF-001)
   duty cycles with an explicitly separate operating energy ledger.
2. `open-construction-equipment/robot-interfaces/1` summarizing
   `robot-interface-register.csv`, `work-breakdown.csv`, and `quality-gates.csv`
   with explicit extraction of the humanoid-concept work packages and
   verification that every linked BG-* human gate remains UNRESOLVED.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any, Sequence

from .bunker import (
    BunkerPlanInput,
    BunkerRegisters,
    PROJECT_ID,
    Provenance,
    QualityGate,
    WorkPackage,
    _provenance,
    _provenance_json,
    _xml_string,
    component_manifest_export,
    component_manifest_json,
    load_bunker_input,
    load_bunker_registers,
    load_quality_gates,
    load_work_breakdown,
    validate_component_manifest_export,
)
from .config import ConfigError, _keys, _mapping, _number, _string, load_json
from .geohazard_rural import reject_private_location_data

OPERATING_HANDOFF_SCHEMA = "open-construction-equipment/operating-handoff/1"
OPERATING_CYCLES_SCHEMA = "open-construction-equipment/operating-cycles/1"
ROBOT_INTERFACES_SCHEMA = "open-construction-equipment/robot-interfaces/1"
PLATFORM_ID = "OCE-CTL-01"
COMPONENT_ID = "BF-001"
SCHEMA_VERSION = "1.0.0"
DEFAULT_OPERATING_CYCLE_DAYS = 7
MAX_OPERATING_CYCLE_DAYS = 30

_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_ANONYMOUS_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{1,63}\Z")
_TASK_ID_RE = re.compile(r"[a-z][a-z0-9_]{1,63}\Z")
_RI_ID_RE = re.compile(r"RI-\d{3}\Z")
_BW_ID_RE = re.compile(r"BW-\d{3}\Z")
_BG_ID_RE = re.compile(r"BG-\d{3}\Z")

_ROBOT_REGISTER_HEADER = [
    "task_id",
    "work_package",
    "role_class",
    "autonomy_class",
    "evidence_status",
    "human_gate",
    "notes",
]
_ALLOWED_ROLE_CLASSES = (
    "human",
    "wheeled-concept",
    "tracked-concept",
    "humanoid-concept",
)
_ALLOWED_RI_AUTONOMY_CLASSES = (
    "manual",
    "teleop-concept",
    "supervised-sim-concept",
)
_ALLOWED_RI_EVIDENCE_STATUSES = ("concept", "TBD")
_ALLOWED_CYCLE_DOMAINS = (
    "dry_yard",
    "agriculture_support",
    "utility_corridor",
)
_ALLOWED_CADENCE_UNITS = ("day", "week")


@dataclass(frozen=True)
class ChargingWindowAssumption:
    window_label: str
    charger_input_kw: float
    charging_efficiency: float
    window_duration_h: float
    preferred_source: str
    basis: str


@dataclass(frozen=True)
class OperatingTaskCycleInput:
    cycle_id: str
    domain: str
    title: str
    modeled_average_power_kw: float
    cycle_duration_h: float
    cycles_per_period: float
    cadence_unit: str
    basis: str
    assumption_label: str
    work_package_id: str | None = None


@dataclass(frozen=True)
class OperatingHandoffInput:
    spdx_license_identifier: str
    schema_version: str
    handoff_id: str
    platform_id: str
    component_id: str
    project_id: str
    unit_system: str
    anonymous_site_label: str
    site_known: bool
    construction_authorized: bool
    physical_operation_authorized: bool
    physical_validation_performed: bool
    one_time_construction_energy_included: bool
    synthetic_notice: str
    provenance: Provenance
    charging_window: ChargingWindowAssumption
    task_cycles: tuple[OperatingTaskCycleInput, ...]


@dataclass(frozen=True)
class RobotInterfaceRow:
    task_id: str
    work_package_id: str
    role_class: str
    autonomy_class: str
    evidence_status: str
    human_gate_ids: tuple[str, ...]
    notes: str


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ConfigError(f"operations handoff produced non-finite {name}")
    return 0.0 if value == 0 else value


def _round_energy(value: float, name: str) -> float:
    rounded = round(_finite(value, name), 6)
    return 0.0 if rounded == 0 else rounded


def _product(left: float, right: float, name: str) -> float:
    try:
        result = _finite(left * right, name)
    except OverflowError as exc:
        raise ConfigError(f"operations handoff produced non-finite {name}") from exc
    if left != 0 and right != 0 and result == 0:
        raise ConfigError(f"operations handoff underflowed nonzero {name} to zero")
    return result


def _divide(numerator: float, denominator: float, name: str) -> float:
    if denominator <= 0 or not math.isfinite(denominator):
        raise ConfigError(f"operations handoff has invalid denominator for {name}")
    try:
        result = _finite(numerator / denominator, name)
    except (OverflowError, ZeroDivisionError) as exc:
        raise ConfigError(f"operations handoff produced non-finite {name}") from exc
    if numerator != 0 and result == 0:
        raise ConfigError(f"operations handoff underflowed nonzero {name} to zero")
    return result


def _sum(values: Sequence[float], name: str) -> float:
    try:
        return _finite(math.fsum(values), name)
    except OverflowError as exc:
        raise ConfigError(f"operations handoff produced non-finite {name}") from exc


def sha256_file_hex(path: str | Path) -> str:
    source = Path(path)
    try:
        payload = source.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read {source} for SHA-256 pin: {exc}") from exc
    return hashlib.sha256(payload).hexdigest()


def canonical_component_manifest_sha256(
    bunker_input: str | Path,
    work_breakdown: str | Path,
    quality_gates: str | Path,
    fleet_register: str | Path,
) -> str:
    """Compute the exact SHA-256 hex digest of canonical component-manifest.json bytes."""
    model: BunkerPlanInput = load_bunker_input(bunker_input)
    registers: BunkerRegisters = load_bunker_registers(
        work_breakdown, quality_gates, fleet_register,
    )
    manifest_bytes = component_manifest_json(
        component_manifest_export(model, registers)
    ).encode("utf-8")
    return hashlib.sha256(manifest_bytes).hexdigest()


def component_manifest_sha256_from_file(manifest_path: str | Path) -> str:
    """Validate a supplied component-manifest.json file and return its exact byte SHA-256."""
    source = Path(manifest_path)
    data = load_json(source)
    validate_component_manifest_export(data)
    return sha256_file_hex(source)


def validate_work_package_linkage(
    model: OperatingHandoffInput,
    work_breakdown: str | Path | None,
) -> None:
    """Fail closed when a declared task-cycle work package cannot be resolved in the register.

    A task cycle may optionally declare `workPackageId` (a BW-### identity from the canonical
    BUNKER-01 work-breakdown register). The linkage is an identity cross-reference only: it
    adds no one-time construction energy to the recurring operating ledger and never mutates
    the component-manifest pin. A declared package that is absent from the register, or a
    declared package that cannot be checked because no register was supplied, rejects the
    whole build instead of emitting a partial ledger or a silent zero-energy row.
    """
    declared = [
        (cycle.cycle_id, cycle.work_package_id)
        for cycle in model.task_cycles
        if cycle.work_package_id is not None
    ]
    if not declared:
        return
    if work_breakdown is None:
        cycle_id, package_id = declared[0]
        raise ConfigError(
            f"task cycle {cycle_id} declares workPackageId {package_id}, but no work-breakdown "
            "register was supplied to resolve it; refusing to emit a recurring operating ledger "
            "with an unverifiable work-package linkage"
        )
    packages: tuple[WorkPackage, ...] = load_work_breakdown(work_breakdown)
    known_ids = {package.package_id for package in packages}
    for cycle_id, package_id in declared:
        if package_id not in known_ids:
            raise ConfigError(
                f"task cycle {cycle_id} references work package {package_id} absent from the "
                f"work-breakdown register ({len(packages)} known packages); refusing to emit a "
                "partial recurring operating ledger"
            )


def parse_operating_handoff_input(data: dict[str, Any]) -> OperatingHandoffInput:
    """Strictly parse a synthetic recurring outdoor operating duty-cycle input."""
    reject_private_location_data(data, "operatingHandoffInput")
    root = _mapping(data, "operating handoff input")
    required = {
        "spdxLicenseIdentifier",
        "schemaVersion",
        "handoffId",
        "platformId",
        "componentId",
        "projectId",
        "unitSystem",
        "anonymousSiteLabel",
        "siteKnown",
        "constructionAuthorized",
        "physicalOperationAuthorized",
        "physicalValidationPerformed",
        "oneTimeConstructionEnergyIncluded",
        "syntheticNotice",
        "provenance",
        "chargingWindow",
        "taskCycles",
    }
    _keys(root, required, set(), "operating handoff input")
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
            raise ConfigError(f"operating handoff input.{key} must be {expected}")
    for key in (
        "siteKnown",
        "constructionAuthorized",
        "physicalOperationAuthorized",
        "physicalValidationPerformed",
        "oneTimeConstructionEnergyIncluded",
    ):
        if root[key] is not False:
            raise ConfigError(
                f"operating handoff input.{key} must be false; no input can authorize physical work or mix construction energy"
            )
    handoff_id = _xml_string(root["handoffId"], "operating handoff input.handoffId")
    anonymous_label = _string(root, "anonymousSiteLabel", "operating handoff input")
    if not _ANONYMOUS_LABEL_RE.fullmatch(anonymous_label):
        raise ConfigError(
            "operating handoff input.anonymousSiteLabel must match [A-Za-z0-9][A-Za-z0-9._-]{1,63}"
        )
    reject_private_location_data(anonymous_label, "operatingHandoffInput.anonymousSiteLabel")

    raw_window = _mapping(root["chargingWindow"], "operating handoff input.chargingWindow")
    _keys(
        raw_window,
        {
            "windowLabel",
            "chargerInput_kW",
            "chargingEfficiency",
            "windowDuration_h",
            "preferredSource",
            "basis",
        },
        set(),
        "operating handoff input.chargingWindow",
    )
    window = ChargingWindowAssumption(
        window_label=_xml_string(raw_window["windowLabel"], "chargingWindow.windowLabel"),
        charger_input_kw=_number(raw_window, "chargerInput_kW", "chargingWindow", 0, strict_low=True),
        charging_efficiency=_number(raw_window, "chargingEfficiency", "chargingWindow", 0, 1.0, strict_low=True),
        window_duration_h=_number(raw_window, "windowDuration_h", "chargingWindow", 0, 24.0, strict_low=True),
        preferred_source=_xml_string(raw_window["preferredSource"], "chargingWindow.preferredSource"),
        basis=_xml_string(raw_window["basis"], "chargingWindow.basis"),
    )

    raw_cycles = root["taskCycles"]
    if not isinstance(raw_cycles, list) or not raw_cycles:
        raise ConfigError("operating handoff input.taskCycles must be a non-empty array")
    cycles: list[OperatingTaskCycleInput] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(raw_cycles):
        name = f"operating handoff input.taskCycles[{index}]"
        entry = _mapping(item, name)
        _keys(
            entry,
            {
                "cycleId",
                "domain",
                "title",
                "modeledAveragePower_kW",
                "cycleDuration_h",
                "cyclesPerPeriod",
                "cadenceUnit",
                "basis",
                "assumptionLabel",
            },
            {"workPackageId"},
            name,
        )
        cycle_id = _string(entry, "cycleId", name)
        if not _TASK_ID_RE.fullmatch(cycle_id):
            raise ConfigError(f"{name}.cycleId must be snake_case identifier")
        if cycle_id in seen_ids:
            raise ConfigError(f"duplicate operating task cycle ID {cycle_id}")
        seen_ids.add(cycle_id)
        domain = _string(entry, "domain", name)
        if domain not in _ALLOWED_CYCLE_DOMAINS:
            raise ConfigError(f"{name}.domain must be one of {', '.join(_ALLOWED_CYCLE_DOMAINS)}")
        cadence_unit = _string(entry, "cadenceUnit", name)
        if cadence_unit not in _ALLOWED_CADENCE_UNITS:
            raise ConfigError(f"{name}.cadenceUnit must be one of {', '.join(_ALLOWED_CADENCE_UNITS)}")
        assumption_label = _string(entry, "assumptionLabel", name)
        if assumption_label != "synthetic_assumption":
            raise ConfigError(f"{name}.assumptionLabel must be synthetic_assumption")
        raw_work_package_id = entry.get("workPackageId")
        work_package_id: str | None = None
        if raw_work_package_id is not None:
            if not isinstance(raw_work_package_id, str) or not _BW_ID_RE.fullmatch(raw_work_package_id):
                raise ConfigError(
                    f"{name}.workPackageId must be a BW-### work-package identifier "
                    "(for example BW-007) from the canonical work-breakdown register"
                )
            work_package_id = raw_work_package_id
        cycles.append(
            OperatingTaskCycleInput(
                cycle_id=cycle_id,
                domain=domain,
                title=_xml_string(entry["title"], f"{name}.title"),
                modeled_average_power_kw=_number(entry, "modeledAveragePower_kW", name, 0, strict_low=True),
                cycle_duration_h=_number(entry, "cycleDuration_h", name, 0, 24.0, strict_low=True),
                cycles_per_period=_number(entry, "cyclesPerPeriod", name, 0, strict_low=True),
                cadence_unit=cadence_unit,
                basis=_xml_string(entry["basis"], f"{name}.basis"),
                assumption_label=assumption_label,
                work_package_id=work_package_id,
            )
        )

    return OperatingHandoffInput(
        spdx_license_identifier="CC-BY-SA-4.0",
        schema_version=SCHEMA_VERSION,
        handoff_id=handoff_id,
        platform_id=PLATFORM_ID,
        component_id=COMPONENT_ID,
        project_id=PROJECT_ID,
        unit_system="SI",
        anonymous_site_label=anonymous_label,
        site_known=False,
        construction_authorized=False,
        physical_operation_authorized=False,
        physical_validation_performed=False,
        one_time_construction_energy_included=False,
        synthetic_notice=_xml_string(root["syntheticNotice"], "operating handoff input.syntheticNotice"),
        provenance=_provenance(root["provenance"], "operating handoff input.provenance"),
        charging_window=window,
        task_cycles=tuple(cycles),
    )


def load_operating_handoff_input(path: str | Path) -> OperatingHandoffInput:
    return parse_operating_handoff_input(load_json(path))


def build_operating_handoff(
    model: OperatingHandoffInput,
    *,
    component_manifest_sha256: str,
    manifest_source: str = "canonical_bunker_manifest",
    work_breakdown: str | Path | None = None,
    expected_component_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Compute a deterministic recurring outdoor operating-equipment handoff payload."""
    if not isinstance(component_manifest_sha256, str) or not _SHA256_RE.fullmatch(component_manifest_sha256):
        raise ConfigError("component_manifest_sha256 must be a 64-character lowercase hex SHA-256 digest")
    if expected_component_manifest_sha256 is not None:
        if (not isinstance(expected_component_manifest_sha256, str)
                or not _SHA256_RE.fullmatch(expected_component_manifest_sha256)):
            raise ConfigError(
                "expected_component_manifest_sha256 must be a 64-character lowercase hex SHA-256 digest"
            )
        if expected_component_manifest_sha256 != component_manifest_sha256:
            raise ConfigError(
                "component-manifest pin mismatch: the supplied manifest sha256 "
                f"{component_manifest_sha256} does not match the canonical component-manifest sha256 "
                f"{expected_component_manifest_sha256} for the supplied BUNKER-01 register revision; "
                "refusing to pin a stale or mismatched manifest"
            )
    validate_work_package_linkage(model, work_breakdown)
    reject_private_location_data(model, "operatingHandoffInput")

    cycles_out: list[dict[str, Any]] = []
    daily_deliverables: list[float] = []
    weekly_deliverables: list[float] = []
    daily_durations: list[float] = []
    weekly_durations: list[float] = []

    for cycle in model.task_cycles:
        energy_per_cycle = _round_energy(
            _product(cycle.modeled_average_power_kw, cycle.cycle_duration_h, f"{cycle.cycle_id} cycle energy"),
            f"{cycle.cycle_id} cycle energy",
        )
        if cycle.cadence_unit == "day":
            daily_cycles = cycle.cycles_per_period
            weekly_cycles = _product(cycle.cycles_per_period, 7.0, f"{cycle.cycle_id} weekly cycles")
        else:
            daily_cycles = _divide(cycle.cycles_per_period, 7.0, f"{cycle.cycle_id} daily cycles")
            weekly_cycles = cycle.cycles_per_period
        daily_energy = _round_energy(
            _product(energy_per_cycle, daily_cycles, f"{cycle.cycle_id} daily energy"),
            f"{cycle.cycle_id} daily energy",
        )
        weekly_energy = _round_energy(
            _product(energy_per_cycle, weekly_cycles, f"{cycle.cycle_id} weekly energy"),
            f"{cycle.cycle_id} weekly energy",
        )
        daily_duration = _round_energy(
            _product(cycle.cycle_duration_h, daily_cycles, f"{cycle.cycle_id} daily duration"),
            f"{cycle.cycle_id} daily duration",
        )
        weekly_duration = _round_energy(
            _product(cycle.cycle_duration_h, weekly_cycles, f"{cycle.cycle_id} weekly duration"),
            f"{cycle.cycle_id} weekly duration",
        )
        daily_deliverables.append(daily_energy)
        weekly_deliverables.append(weekly_energy)
        daily_durations.append(daily_duration)
        weekly_durations.append(weekly_duration)
        cycles_out.append({
            "cycle_id": cycle.cycle_id,
            "domain": cycle.domain,
            "title": cycle.title,
            "data_classification": "synthetic_assumption",
            "measured_loader_performance": False,
            "modeled_average_power_kw": cycle.modeled_average_power_kw,
            "cycle_duration_h": cycle.cycle_duration_h,
            "modeled_energy_per_cycle_kwh": energy_per_cycle,
            "cycles_per_period": cycle.cycles_per_period,
            "cadence_unit": cycle.cadence_unit,
            "modeled_daily_operating_hours": daily_duration,
            "modeled_weekly_operating_hours": weekly_duration,
            "modeled_daily_energy_kwh": daily_energy,
            "modeled_weekly_energy_kwh": weekly_energy,
            "basis": cycle.basis,
        })

    total_daily_delivered_kwh = _round_energy(
        _sum(daily_deliverables, "total daily operating energy"),
        "total daily operating energy",
    )
    total_weekly_delivered_kwh = _round_energy(
        _sum(weekly_deliverables, "total weekly operating energy"),
        "total weekly operating energy",
    )
    total_daily_hours = _round_energy(
        _sum(daily_durations, "total daily operating hours"),
        "total daily operating hours",
    )
    total_weekly_hours = _round_energy(
        _sum(weekly_durations, "total weekly operating hours"),
        "total weekly operating hours",
    )

    window = model.charging_window
    daily_charger_input_kwh = _round_energy(
        _divide(total_daily_delivered_kwh, window.charging_efficiency, "daily charger input energy"),
        "daily charger input energy",
    )
    weekly_charger_input_kwh = _round_energy(
        _divide(total_weekly_delivered_kwh, window.charging_efficiency, "weekly charger input energy"),
        "weekly charger input energy",
    )
    window_max_input_kwh = _round_energy(
        _product(window.charger_input_kw, window.window_duration_h, "charging window energy capacity"),
        "charging window energy capacity",
    )
    window_max_delivered_kwh = _round_energy(
        _product(window_max_input_kwh, window.charging_efficiency, "charging window delivered capacity"),
        "charging window delivered capacity",
    )
    daily_window_utilization = _round_energy(
        _divide(daily_charger_input_kwh, window_max_input_kwh, "daily charging window utilization"),
        "daily charging window utilization",
    )

    result = {
        "schema": OPERATING_HANDOFF_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "export_id": model.handoff_id,
        "status": "SYNTHETIC_UNREVIEWED",
        "unit_system": "SI",
        "platform_id": model.platform_id,
        "component_id": model.component_id,
        "project_id": model.project_id,
        "component_manifest_pin": {
            "export_id": "BUNKER-01-COMPONENT-MANIFEST",
            "sha256": component_manifest_sha256,
            "source": manifest_source,
        },
        "privacy_boundary": {
            "anonymous_site_label": model.anonymous_site_label,
            "site_known": False,
            "site_identity_retained": False,
            "fail_closed_privacy_enforced": True,
        },
        "authorization_boundaries": {
            "construction_authorized": False,
            "physical_operation_authorized": False,
            "physical_validation_performed": False,
            "one_time_construction_energy_included": False,
        },
        "construction_authorized": False,
        "physical_operation_authorized": False,
        "physical_validation_performed": False,
        "one_time_construction_energy_included": False,
        "operating_energy_ledger": {
            "ledger_scope": "RECURRING_OUTDOOR_OPERATING_ONLY",
            "energy_unit": "kWh",
            "data_classification": "synthetic_assumption",
            "measured_loader_performance": False,
            "one_time_construction_energy_included": False,
            "construction_energy_ledger_mutated": False,
            "modeled_daily_operating_hours": total_daily_hours,
            "modeled_weekly_operating_hours": total_weekly_hours,
            "modeled_daily_delivered_kwh": total_daily_delivered_kwh,
            "modeled_weekly_delivered_kwh": total_weekly_delivered_kwh,
            "modeled_daily_charger_input_kwh": daily_charger_input_kwh,
            "modeled_weekly_charger_input_kwh": weekly_charger_input_kwh,
            "separation_notice": (
                "Recurring outdoor operating duty-cycle ledger strictly separated from "
                "one-time BUNKER-01 construction energy (construction-energy.json). "
                "All power, duration, and kWh figures are synthetic_assumption estimates, "
                "never measured OCE-CTL-01 loader performance."
            ),
        },
        "charging_window_assumptions": {
            "window_label": window.window_label,
            "data_classification": "synthetic_assumption",
            "charger_input_kw": window.charger_input_kw,
            "charging_efficiency": window.charging_efficiency,
            "window_duration_h": window.window_duration_h,
            "preferred_source": window.preferred_source,
            "window_max_input_kwh": window_max_input_kwh,
            "window_max_delivered_kwh": window_max_delivered_kwh,
            "daily_window_utilization_fraction": daily_window_utilization,
            "fits_single_daily_window": daily_charger_input_kwh <= window_max_input_kwh + 1e-9,
            "basis": window.basis,
        },
        "task_cycles": cycles_out,
        "provenance": _provenance_json(model.provenance),
        "notice": (
            "Synthetic, non-operational recurring outdoor operating-equipment handoff only. "
            "All task-cycle values are synthetic_assumption estimates, never measured loader performance. "
            "One-time BUNKER-01 construction energy is excluded and unmutated; "
            "construction_authorized and physical_operation_authorized remain false."
        ),
    }
    validate_operating_handoff_export(result)
    return result


def validate_operating_handoff_export(export: dict[str, Any]) -> None:
    """Fail closed on malformed operating handoff exports, privacy leaks, or authorization drift."""
    reject_private_location_data(export, "operatingHandoffExport")
    data = _mapping(export, "operating handoff export")
    required = {
        "schema",
        "schema_version",
        "export_id",
        "status",
        "unit_system",
        "platform_id",
        "component_id",
        "project_id",
        "component_manifest_pin",
        "privacy_boundary",
        "authorization_boundaries",
        "construction_authorized",
        "physical_operation_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
        "operating_energy_ledger",
        "charging_window_assumptions",
        "task_cycles",
        "provenance",
        "notice",
    }
    _keys(data, required, set(), "operating handoff export")
    constants = {
        "schema": OPERATING_HANDOFF_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "status": "SYNTHETIC_UNREVIEWED",
        "unit_system": "SI",
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "project_id": PROJECT_ID,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"operating handoff export.{key} must be {expected}")
    for key in (
        "construction_authorized",
        "physical_operation_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
    ):
        if data[key] is not False:
            raise ConfigError(f"operating handoff export.{key} must be false")

    auth = _mapping(data["authorization_boundaries"], "operating handoff export.authorization_boundaries")
    _keys(
        auth,
        {
            "construction_authorized",
            "physical_operation_authorized",
            "physical_validation_performed",
            "one_time_construction_energy_included",
        },
        set(),
        "operating handoff export.authorization_boundaries",
    )
    for key in auth:
        if auth[key] is not False:
            raise ConfigError(f"operating handoff export.authorization_boundaries.{key} must be false")

    pin = _mapping(data["component_manifest_pin"], "operating handoff export.component_manifest_pin")
    _keys(pin, {"export_id", "sha256", "source"}, set(), "operating handoff export.component_manifest_pin")
    if pin["export_id"] != "BUNKER-01-COMPONENT-MANIFEST":
        raise ConfigError("component_manifest_pin.export_id must be BUNKER-01-COMPONENT-MANIFEST")
    digest = _string(pin, "sha256", "component_manifest_pin")
    if not _SHA256_RE.fullmatch(digest):
        raise ConfigError("component_manifest_pin.sha256 must be a 64-char hex digest")
    _string(pin, "source", "component_manifest_pin")

    privacy = _mapping(data["privacy_boundary"], "operating handoff export.privacy_boundary")
    _keys(
        privacy,
        {
            "anonymous_site_label",
            "site_known",
            "site_identity_retained",
            "fail_closed_privacy_enforced",
        },
        set(),
        "operating handoff export.privacy_boundary",
    )
    label = _string(privacy, "anonymous_site_label", "privacy_boundary")
    if not _ANONYMOUS_LABEL_RE.fullmatch(label):
        raise ConfigError("privacy_boundary.anonymous_site_label has invalid format")
    if privacy["site_known"] is not False or privacy["site_identity_retained"] is not False:
        raise ConfigError("privacy_boundary site_known and site_identity_retained must be false")
    if privacy["fail_closed_privacy_enforced"] is not True:
        raise ConfigError("privacy_boundary.fail_closed_privacy_enforced must be true")

    ledger = _mapping(data["operating_energy_ledger"], "operating handoff export.operating_energy_ledger")
    _keys(
        ledger,
        {
            "ledger_scope",
            "energy_unit",
            "data_classification",
            "measured_loader_performance",
            "one_time_construction_energy_included",
            "construction_energy_ledger_mutated",
            "modeled_daily_operating_hours",
            "modeled_weekly_operating_hours",
            "modeled_daily_delivered_kwh",
            "modeled_weekly_delivered_kwh",
            "modeled_daily_charger_input_kwh",
            "modeled_weekly_charger_input_kwh",
            "separation_notice",
        },
        set(),
        "operating handoff export.operating_energy_ledger",
    )
    if (
        ledger["ledger_scope"] != "RECURRING_OUTDOOR_OPERATING_ONLY"
        or ledger["energy_unit"] != "kWh"
        or ledger["data_classification"] != "synthetic_assumption"
        or ledger["measured_loader_performance"] is not False
        or ledger["one_time_construction_energy_included"] is not False
        or ledger["construction_energy_ledger_mutated"] is not False
    ):
        raise ConfigError("operating_energy_ledger scope/classification invariants failed")
    _string(ledger, "separation_notice", "operating_energy_ledger")

    window = _mapping(data["charging_window_assumptions"], "operating handoff export.charging_window_assumptions")
    _keys(
        window,
        {
            "window_label",
            "data_classification",
            "charger_input_kw",
            "charging_efficiency",
            "window_duration_h",
            "preferred_source",
            "window_max_input_kwh",
            "window_max_delivered_kwh",
            "daily_window_utilization_fraction",
            "fits_single_daily_window",
            "basis",
        },
        set(),
        "operating handoff export.charging_window_assumptions",
    )
    if window["data_classification"] != "synthetic_assumption":
        raise ConfigError("charging_window_assumptions.data_classification must be synthetic_assumption")
    charger_kw = _number(window, "charger_input_kw", "charging_window_assumptions", 0, strict_low=True)
    eff = _number(window, "charging_efficiency", "charging_window_assumptions", 0, 1.0, strict_low=True)
    dur_h = _number(window, "window_duration_h", "charging_window_assumptions", 0, 24.0, strict_low=True)
    if not isinstance(window["fits_single_daily_window"], bool):
        raise ConfigError("charging_window_assumptions.fits_single_daily_window must be a boolean")

    raw_cycles = data["task_cycles"]
    if not isinstance(raw_cycles, list) or not raw_cycles:
        raise ConfigError("operating handoff export.task_cycles must be a non-empty array")
    seen: set[str] = set()
    sum_daily_kwh = 0.0
    sum_weekly_kwh = 0.0
    sum_daily_h = 0.0
    sum_weekly_h = 0.0
    for index, item in enumerate(raw_cycles):
        name = f"operating handoff export.task_cycles[{index}]"
        row = _mapping(item, name)
        _keys(
            row,
            {
                "cycle_id",
                "domain",
                "title",
                "data_classification",
                "measured_loader_performance",
                "modeled_average_power_kw",
                "cycle_duration_h",
                "modeled_energy_per_cycle_kwh",
                "cycles_per_period",
                "cadence_unit",
                "modeled_daily_operating_hours",
                "modeled_weekly_operating_hours",
                "modeled_daily_energy_kwh",
                "modeled_weekly_energy_kwh",
                "basis",
            },
            set(),
            name,
        )
        cid = _string(row, "cycle_id", name)
        if cid in seen or not _TASK_ID_RE.fullmatch(cid):
            raise ConfigError(f"{name}.cycle_id is invalid or duplicate")
        seen.add(cid)
        if row["data_classification"] != "synthetic_assumption" or row["measured_loader_performance"] is not False:
            raise ConfigError(f"{name} must remain synthetic_assumption with measured_loader_performance=false")
        power = _number(row, "modeled_average_power_kw", name, 0, strict_low=True)
        duration = _number(row, "cycle_duration_h", name, 0, 24.0, strict_low=True)
        per_cycle = _number(row, "modeled_energy_per_cycle_kwh", name, 0, strict_low=True)
        expected_per_cycle = _round_energy(_product(power, duration, f"{cid} cycle energy"), f"{cid} cycle energy")
        if not math.isclose(per_cycle, expected_per_cycle, rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.modeled_energy_per_cycle_kwh does not match power * duration")
        sum_daily_kwh = _sum((sum_daily_kwh, _number(row, "modeled_daily_energy_kwh", name, 0, strict_low=True)), "daily kwh")
        sum_weekly_kwh = _sum((sum_weekly_kwh, _number(row, "modeled_weekly_energy_kwh", name, 0, strict_low=True)), "weekly kwh")
        sum_daily_h = _sum((sum_daily_h, _number(row, "modeled_daily_operating_hours", name, 0, strict_low=True)), "daily h")
        sum_weekly_h = _sum((sum_weekly_h, _number(row, "modeled_weekly_operating_hours", name, 0, strict_low=True)), "weekly h")

    if not math.isclose(ledger["modeled_daily_delivered_kwh"], _round_energy(sum_daily_kwh, "daily"), rel_tol=0, abs_tol=1e-6):
        raise ConfigError("operating_energy_ledger.modeled_daily_delivered_kwh does not reconcile")
    if not math.isclose(ledger["modeled_weekly_delivered_kwh"], _round_energy(sum_weekly_kwh, "weekly"), rel_tol=0, abs_tol=1e-6):
        raise ConfigError("operating_energy_ledger.modeled_weekly_delivered_kwh does not reconcile")
    if not math.isclose(ledger["modeled_daily_operating_hours"], _round_energy(sum_daily_h, "daily h"), rel_tol=0, abs_tol=1e-6):
        raise ConfigError("operating_energy_ledger.modeled_daily_operating_hours does not reconcile")
    if not math.isclose(ledger["modeled_weekly_operating_hours"], _round_energy(sum_weekly_h, "weekly h"), rel_tol=0, abs_tol=1e-6):
        raise ConfigError("operating_energy_ledger.modeled_weekly_operating_hours does not reconcile")
    expected_daily_input = _round_energy(_divide(ledger["modeled_daily_delivered_kwh"], eff, "daily input"), "daily input")
    if not math.isclose(ledger["modeled_daily_charger_input_kwh"], expected_daily_input, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("operating_energy_ledger.modeled_daily_charger_input_kwh does not reconcile")
    expected_window_cap = _round_energy(_product(charger_kw, dur_h, "window cap"), "window cap")
    if not math.isclose(window["window_max_input_kwh"], expected_window_cap, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("charging_window_assumptions.window_max_input_kwh does not reconcile")

    _provenance(data["provenance"], "operating handoff export.provenance")
    _xml_string(data["notice"], "operating handoff export.notice")


def operating_handoff_json(export: dict[str, Any]) -> str:
    validate_operating_handoff_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def write_operating_handoff_result(export: dict[str, Any], output_dir: str | Path) -> Path:
    text = operating_handoff_json(export)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "result.json"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def build_operating_cycles(
    model: OperatingHandoffInput,
    *,
    days: int,
    component_manifest_sha256: str,
    quality_gates: str | Path,
    manifest_source: str = "canonical_bunker_manifest",
    work_breakdown: str | Path | None = None,
    expected_component_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Repeat the synthetic operating-handoff day cycle over a bounded multi-day recurring ledger."""
    if type(days) is not int or not 1 <= days <= MAX_OPERATING_CYCLE_DAYS:
        raise ConfigError(
            f"operating cycles days must be an integer between 1 and {MAX_OPERATING_CYCLE_DAYS}"
        )
    handoff = build_operating_handoff(
        model,
        component_manifest_sha256=component_manifest_sha256,
        manifest_source=manifest_source,
        work_breakdown=work_breakdown,
        expected_component_manifest_sha256=expected_component_manifest_sha256,
    )
    gates: tuple[QualityGate, ...] = load_quality_gates(quality_gates)
    if not gates:
        raise ConfigError("operating cycles requires at least one BG-* human gate")
    for gate in gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(
                f"quality gate {gate.gate_id} must remain UNRESOLVED for the operating-cycles ledger"
            )

    ledger = handoff["operating_energy_ledger"]
    daily_hours = ledger["modeled_daily_operating_hours"]
    daily_delivered = ledger["modeled_daily_delivered_kwh"]
    daily_charger_input = ledger["modeled_daily_charger_input_kwh"]

    daily_rows: list[dict[str, Any]] = []
    for day_index in range(1, days + 1):
        daily_rows.append({
            "day_index": day_index,
            "modeled_delivered_kwh": daily_delivered,
            "modeled_operating_hours": daily_hours,
            "modeled_charger_input_kwh": daily_charger_input,
            "cumulative_delivered_kwh": _round_energy(
                _product(daily_delivered, float(day_index), "day cumulative delivered energy"),
                "day cumulative delivered energy",
            ),
            "cumulative_charger_input_kwh": _round_energy(
                _product(daily_charger_input, float(day_index), "day cumulative charger input energy"),
                "day cumulative charger input energy",
            ),
        })

    package_rows: list[dict[str, Any]] = []
    for cycle in handoff["task_cycles"]:
        package_rows.append({
            "cycle_id": cycle["cycle_id"],
            "domain": cycle["domain"],
            "cadence_unit": cycle["cadence_unit"],
            "modeled_daily_energy_kwh": cycle["modeled_daily_energy_kwh"],
            "modeled_daily_operating_hours": cycle["modeled_daily_operating_hours"],
            "modeled_cumulative_energy_kwh": _round_energy(
                _product(
                    cycle["modeled_daily_energy_kwh"], float(days),
                    f"{cycle['cycle_id']} cumulative energy",
                ),
                f"{cycle['cycle_id']} cumulative energy",
            ),
            "modeled_cumulative_operating_hours": _round_energy(
                _product(
                    cycle["modeled_daily_operating_hours"], float(days),
                    f"{cycle['cycle_id']} cumulative hours",
                ),
                f"{cycle['cycle_id']} cumulative hours",
            ),
        })

    gate_ids = sorted(gate.gate_id for gate in gates)
    result = {
        "schema": OPERATING_CYCLES_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "export_id": f"{model.handoff_id}-CYCLES",
        "status": "SYNTHETIC_UNREVIEWED",
        "unit_system": "SI",
        "platform_id": model.platform_id,
        "component_id": model.component_id,
        "project_id": model.project_id,
        "days": days,
        "component_manifest_pin": handoff["component_manifest_pin"],
        "privacy_boundary": handoff["privacy_boundary"],
        "authorization_boundaries": handoff["authorization_boundaries"],
        "construction_authorized": False,
        "physical_operation_authorized": False,
        "physical_validation_performed": False,
        "one_time_construction_energy_included": False,
        "cumulative_operating_energy": {
            "ledger_scope": "RECURRING_OUTDOOR_OPERATING_ONLY",
            "energy_unit": "kWh",
            "data_classification": "synthetic_assumption",
            "measured_loader_performance": False,
            "one_time_construction_energy_included": False,
            "construction_energy_ledger_mutated": False,
            "day_count": days,
            "modeled_cumulative_operating_hours": _round_energy(
                _product(daily_hours, float(days), "cumulative operating hours"),
                "cumulative operating hours",
            ),
            "modeled_cumulative_delivered_kwh": _round_energy(
                _product(daily_delivered, float(days), "cumulative delivered energy"),
                "cumulative delivered energy",
            ),
            "modeled_cumulative_charger_input_kwh": _round_energy(
                _product(daily_charger_input, float(days), "cumulative charger input energy"),
                "cumulative charger input energy",
            ),
            "separation_notice": (
                "Multi-day recurring outdoor operating duty-cycle ledger strictly separated from "
                "one-time BUNKER-01 construction energy (construction-energy.json). "
                "All power, duration, and kWh figures are synthetic_assumption estimates, "
                "never measured OCE-CTL-01 loader performance."
            ),
        },
        "charging_window_assumptions": handoff["charging_window_assumptions"],
        "daily_operating_ledger": daily_rows,
        "work_package_recurring_totals": package_rows,
        "human_gate_rollup": {
            "human_gates_total": len(gates),
            "human_gates_resolved": 0,
            "all_human_gates_unresolved": True,
            "unresolved_human_gate_ids": gate_ids,
            "days_reviewed": days,
            "rollup_notice": (
                f"All {len(gates)} BG-* human gates remain UNRESOLVED across all {days} modeled "
                "recurring operating days; this synthetic ledger resolves no gate and authorizes "
                "no physical work."
            ),
        },
        "provenance": handoff["provenance"],
        "notice": (
            "Synthetic, non-operational multi-day recurring outdoor operating ledger only. "
            f"The single-day OCE-CTL-01 operating-handoff duty cycle repeats over {days} bounded days. "
            "All values are synthetic_assumption estimates, never measured loader performance. "
            "One-time BUNKER-01 construction energy is excluded and unmutated; "
            "all BG-* human gates remain UNRESOLVED; construction_authorized and "
            "physical_operation_authorized remain false."
        ),
    }
    validate_operating_cycles_export(result)
    return result


def validate_operating_cycles_export(export: dict[str, Any]) -> None:
    """Fail closed on malformed operating-cycles exports, privacy leaks, or authorization drift."""
    reject_private_location_data(export, "operatingCyclesExport")
    data = _mapping(export, "operating cycles export")
    required = {
        "schema",
        "schema_version",
        "export_id",
        "status",
        "unit_system",
        "platform_id",
        "component_id",
        "project_id",
        "days",
        "component_manifest_pin",
        "privacy_boundary",
        "authorization_boundaries",
        "construction_authorized",
        "physical_operation_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
        "cumulative_operating_energy",
        "charging_window_assumptions",
        "daily_operating_ledger",
        "work_package_recurring_totals",
        "human_gate_rollup",
        "provenance",
        "notice",
    }
    _keys(data, required, set(), "operating cycles export")
    constants = {
        "schema": OPERATING_CYCLES_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "status": "SYNTHETIC_UNREVIEWED",
        "unit_system": "SI",
        "platform_id": PLATFORM_ID,
        "component_id": COMPONENT_ID,
        "project_id": PROJECT_ID,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"operating cycles export.{key} must be {expected}")
    for key in (
        "construction_authorized",
        "physical_operation_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
    ):
        if data[key] is not False:
            raise ConfigError(f"operating cycles export.{key} must be false")
    _string(data, "export_id", "operating cycles export")
    days = data["days"]
    if type(days) is not int or not 1 <= days <= MAX_OPERATING_CYCLE_DAYS:
        raise ConfigError(
            f"operating cycles export.days must be an integer between 1 and {MAX_OPERATING_CYCLE_DAYS}"
        )

    pin = _mapping(data["component_manifest_pin"], "operating cycles export.component_manifest_pin")
    _keys(pin, {"export_id", "sha256", "source"}, set(), "operating cycles export.component_manifest_pin")
    if pin["export_id"] != "BUNKER-01-COMPONENT-MANIFEST":
        raise ConfigError("component_manifest_pin.export_id must be BUNKER-01-COMPONENT-MANIFEST")
    digest = _string(pin, "sha256", "component_manifest_pin")
    if not _SHA256_RE.fullmatch(digest):
        raise ConfigError("component_manifest_pin.sha256 must be a 64-char hex digest")
    _string(pin, "source", "component_manifest_pin")

    privacy = _mapping(data["privacy_boundary"], "operating cycles export.privacy_boundary")
    _keys(
        privacy,
        {"anonymous_site_label", "site_known", "site_identity_retained", "fail_closed_privacy_enforced"},
        set(),
        "operating cycles export.privacy_boundary",
    )
    label = _string(privacy, "anonymous_site_label", "privacy_boundary")
    if not _ANONYMOUS_LABEL_RE.fullmatch(label):
        raise ConfigError("privacy_boundary.anonymous_site_label has invalid format")
    if privacy["site_known"] is not False or privacy["site_identity_retained"] is not False:
        raise ConfigError("privacy_boundary site_known and site_identity_retained must be false")
    if privacy["fail_closed_privacy_enforced"] is not True:
        raise ConfigError("privacy_boundary.fail_closed_privacy_enforced must be true")

    auth = _mapping(data["authorization_boundaries"], "operating cycles export.authorization_boundaries")
    _keys(
        auth,
        {
            "construction_authorized",
            "physical_operation_authorized",
            "physical_validation_performed",
            "one_time_construction_energy_included",
        },
        set(),
        "operating cycles export.authorization_boundaries",
    )
    for key in auth:
        if auth[key] is not False:
            raise ConfigError(f"operating cycles export.authorization_boundaries.{key} must be false")

    cumulative = _mapping(data["cumulative_operating_energy"], "operating cycles export.cumulative_operating_energy")
    _keys(
        cumulative,
        {
            "ledger_scope",
            "energy_unit",
            "data_classification",
            "measured_loader_performance",
            "one_time_construction_energy_included",
            "construction_energy_ledger_mutated",
            "day_count",
            "modeled_cumulative_operating_hours",
            "modeled_cumulative_delivered_kwh",
            "modeled_cumulative_charger_input_kwh",
            "separation_notice",
        },
        set(),
        "operating cycles export.cumulative_operating_energy",
    )
    if (
        cumulative["ledger_scope"] != "RECURRING_OUTDOOR_OPERATING_ONLY"
        or cumulative["energy_unit"] != "kWh"
        or cumulative["data_classification"] != "synthetic_assumption"
        or cumulative["measured_loader_performance"] is not False
        or cumulative["one_time_construction_energy_included"] is not False
        or cumulative["construction_energy_ledger_mutated"] is not False
    ):
        raise ConfigError("cumulative_operating_energy scope/classification invariants failed")
    if type(cumulative["day_count"]) is not int or cumulative["day_count"] != days:
        raise ConfigError("cumulative_operating_energy.day_count must equal the export days")
    cum_hours = _number(cumulative, "modeled_cumulative_operating_hours", "cumulative_operating_energy", 0, strict_low=True)
    cum_delivered = _number(cumulative, "modeled_cumulative_delivered_kwh", "cumulative_operating_energy", 0, strict_low=True)
    cum_charger_input = _number(
        cumulative, "modeled_cumulative_charger_input_kwh", "cumulative_operating_energy", 0, strict_low=True,
    )
    _string(cumulative, "separation_notice", "cumulative_operating_energy")

    window = _mapping(data["charging_window_assumptions"], "operating cycles export.charging_window_assumptions")
    _keys(
        window,
        {
            "window_label",
            "data_classification",
            "charger_input_kw",
            "charging_efficiency",
            "window_duration_h",
            "preferred_source",
            "window_max_input_kwh",
            "window_max_delivered_kwh",
            "daily_window_utilization_fraction",
            "fits_single_daily_window",
            "basis",
        },
        set(),
        "operating cycles export.charging_window_assumptions",
    )
    if window["data_classification"] != "synthetic_assumption":
        raise ConfigError("charging_window_assumptions.data_classification must be synthetic_assumption")
    charger_kw = _number(window, "charger_input_kw", "charging_window_assumptions", 0, strict_low=True)
    eff = _number(window, "charging_efficiency", "charging_window_assumptions", 0, 1.0, strict_low=True)
    dur_h = _number(window, "window_duration_h", "charging_window_assumptions", 0, 24.0, strict_low=True)
    if not isinstance(window["fits_single_daily_window"], bool):
        raise ConfigError("charging_window_assumptions.fits_single_daily_window must be a boolean")
    expected_window_cap = _round_energy(_product(charger_kw, dur_h, "window cap"), "window cap")
    if not math.isclose(window["window_max_input_kwh"], expected_window_cap, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("charging_window_assumptions.window_max_input_kwh does not reconcile")

    raw_daily = data["daily_operating_ledger"]
    if not isinstance(raw_daily, list) or len(raw_daily) != days:
        raise ConfigError("operating cycles export.daily_operating_ledger must contain exactly one row per day")
    daily_kwh: list[float] = []
    daily_hours: list[float] = []
    daily_inputs: list[float] = []
    running_delivered = 0.0
    running_input = 0.0
    for index, item in enumerate(raw_daily):
        name = f"operating cycles export.daily_operating_ledger[{index}]"
        row = _mapping(item, name)
        _keys(
            row,
            {
                "day_index",
                "modeled_delivered_kwh",
                "modeled_operating_hours",
                "modeled_charger_input_kwh",
                "cumulative_delivered_kwh",
                "cumulative_charger_input_kwh",
            },
            set(),
            name,
        )
        if row["day_index"] != index + 1:
            raise ConfigError(f"{name}.day_index must be {index + 1}")
        delivered = _number(row, "modeled_delivered_kwh", name, 0, strict_low=True)
        hours = _number(row, "modeled_operating_hours", name, 0, strict_low=True)
        charger_input = _number(row, "modeled_charger_input_kwh", name, 0, strict_low=True)
        row_cumulative = _number(row, "cumulative_delivered_kwh", name, 0, strict_low=True)
        row_cumulative_input = _number(row, "cumulative_charger_input_kwh", name, 0, strict_low=True)
        running_delivered = _sum((running_delivered, delivered), "running delivered energy")
        running_input = _sum((running_input, charger_input), "running charger input energy")
        if not math.isclose(row_cumulative, _round_energy(running_delivered, "running delivered"), rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.cumulative_delivered_kwh does not reconcile")
        if not math.isclose(row_cumulative_input, _round_energy(running_input, "running charger input"), rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.cumulative_charger_input_kwh does not reconcile")
        expected_day_input = _round_energy(_divide(delivered, eff, "daily charger input"), "daily charger input")
        if not math.isclose(charger_input, expected_day_input, rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.modeled_charger_input_kwh does not reconcile with charging efficiency")
        daily_kwh.append(delivered)
        daily_hours.append(hours)
        daily_inputs.append(charger_input)

    total_delivered = _round_energy(_sum(daily_kwh, "daily delivered energy"), "daily delivered energy")
    total_hours = _round_energy(_sum(daily_hours, "daily operating hours"), "daily operating hours")
    total_input = _round_energy(_sum(daily_inputs, "daily charger input energy"), "daily charger input energy")
    if not math.isclose(cum_delivered, total_delivered, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("cumulative_operating_energy.modeled_cumulative_delivered_kwh does not reconcile with the daily ledger")
    if not math.isclose(cum_hours, total_hours, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("cumulative_operating_energy.modeled_cumulative_operating_hours does not reconcile with the daily ledger")
    if not math.isclose(cum_charger_input, total_input, rel_tol=0, abs_tol=1e-6):
        raise ConfigError("cumulative_operating_energy.modeled_cumulative_charger_input_kwh does not reconcile with the daily ledger")

    raw_packages = data["work_package_recurring_totals"]
    if not isinstance(raw_packages, list) or not raw_packages:
        raise ConfigError("operating cycles export.work_package_recurring_totals must be a non-empty array")
    seen: set[str] = set()
    sum_package_daily = 0.0
    sum_package_cumulative = 0.0
    sum_package_daily_h = 0.0
    sum_package_cumulative_h = 0.0
    for index, item in enumerate(raw_packages):
        name = f"operating cycles export.work_package_recurring_totals[{index}]"
        row = _mapping(item, name)
        _keys(
            row,
            {
                "cycle_id",
                "domain",
                "cadence_unit",
                "modeled_daily_energy_kwh",
                "modeled_daily_operating_hours",
                "modeled_cumulative_energy_kwh",
                "modeled_cumulative_operating_hours",
            },
            set(),
            name,
        )
        cid = _string(row, "cycle_id", name)
        if cid in seen or not _TASK_ID_RE.fullmatch(cid):
            raise ConfigError(f"{name}.cycle_id is invalid or duplicate")
        seen.add(cid)
        if row["domain"] not in _ALLOWED_CYCLE_DOMAINS:
            raise ConfigError(f"{name}.domain must be one of {', '.join(_ALLOWED_CYCLE_DOMAINS)}")
        if row["cadence_unit"] not in _ALLOWED_CADENCE_UNITS:
            raise ConfigError(f"{name}.cadence_unit must be one of {', '.join(_ALLOWED_CADENCE_UNITS)}")
        daily_energy = _number(row, "modeled_daily_energy_kwh", name, 0, strict_low=True)
        daily_cycle_hours = _number(row, "modeled_daily_operating_hours", name, 0, strict_low=True)
        cumulative_energy = _number(row, "modeled_cumulative_energy_kwh", name, 0, strict_low=True)
        cumulative_cycle_hours = _number(row, "modeled_cumulative_operating_hours", name, 0, strict_low=True)
        expected_energy = _round_energy(_product(daily_energy, float(days), "cumulative"), "cumulative")
        if not math.isclose(cumulative_energy, expected_energy, rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.modeled_cumulative_energy_kwh must equal daily energy times days")
        expected_hours = _round_energy(_product(daily_cycle_hours, float(days), "cumulative"), "cumulative")
        if not math.isclose(cumulative_cycle_hours, expected_hours, rel_tol=0, abs_tol=1e-6):
            raise ConfigError(f"{name}.modeled_cumulative_operating_hours must equal daily hours times days")
        sum_package_daily = _sum((sum_package_daily, daily_energy), "package daily energy")
        sum_package_cumulative = _sum((sum_package_cumulative, cumulative_energy), "package cumulative energy")
        sum_package_daily_h = _sum((sum_package_daily_h, daily_cycle_hours), "package daily hours")
        sum_package_cumulative_h = _sum((sum_package_cumulative_h, cumulative_cycle_hours), "package cumulative hours")

    package_daily_total = _round_energy(sum_package_daily, "package daily energy")
    package_daily_hours_total = _round_energy(sum_package_daily_h, "package daily hours")
    expected_cumulative_delivered = _round_energy(
        _product(package_daily_total, float(days), "expected cumulative energy"), "expected cumulative energy",
    )
    if not math.isclose(cum_delivered, expected_cumulative_delivered, rel_tol=0, abs_tol=1e-4):
        raise ConfigError("work_package_recurring_totals daily energy does not reconcile with the cumulative ledger")
    expected_cumulative_hours = _round_energy(
        _product(package_daily_hours_total, float(days), "expected cumulative hours"), "expected cumulative hours",
    )
    if not math.isclose(cum_hours, expected_cumulative_hours, rel_tol=0, abs_tol=1e-4):
        raise ConfigError("work_package_recurring_totals daily hours do not reconcile with the cumulative ledger")
    if not math.isclose(cum_delivered, _round_energy(sum_package_cumulative, "package cumulative energy"), rel_tol=0, abs_tol=1e-4):
        raise ConfigError("work_package_recurring_totals cumulative energy does not reconcile with the cumulative ledger")
    if not math.isclose(cum_hours, _round_energy(sum_package_cumulative_h, "package cumulative hours"), rel_tol=0, abs_tol=1e-4):
        raise ConfigError("work_package_recurring_totals cumulative hours do not reconcile with the cumulative ledger")

    rollup = _mapping(data["human_gate_rollup"], "operating cycles export.human_gate_rollup")
    _keys(
        rollup,
        {
            "human_gates_total",
            "human_gates_resolved",
            "all_human_gates_unresolved",
            "unresolved_human_gate_ids",
            "days_reviewed",
            "rollup_notice",
        },
        set(),
        "operating cycles export.human_gate_rollup",
    )
    if rollup["human_gates_resolved"] != 0 or rollup["all_human_gates_unresolved"] is not True:
        raise ConfigError("human_gate_rollup must keep all human gates unresolved")
    if type(rollup["days_reviewed"]) is not int or rollup["days_reviewed"] != days:
        raise ConfigError("human_gate_rollup.days_reviewed must equal the export days")
    total_gates = rollup["human_gates_total"]
    if type(total_gates) is not int or total_gates <= 0:
        raise ConfigError("human_gate_rollup.human_gates_total must be a positive integer")
    gate_ids = rollup["unresolved_human_gate_ids"]
    if (not isinstance(gate_ids, list) or len(gate_ids) != total_gates
            or gate_ids != sorted(gate_ids) or len(set(gate_ids)) != len(gate_ids)
            or any(not isinstance(gid, str) or not _BG_ID_RE.fullmatch(gid) for gid in gate_ids)):
        raise ConfigError("human_gate_rollup.unresolved_human_gate_ids must be sorted unique BG-* IDs")
    _string(rollup, "rollup_notice", "human_gate_rollup")

    _provenance(data["provenance"], "operating cycles export.provenance")
    _xml_string(data["notice"], "operating cycles export.notice")


def operating_cycles_json(export: dict[str, Any]) -> str:
    validate_operating_cycles_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def write_operating_cycles_result(export: dict[str, Any], output_dir: str | Path) -> Path:
    text = operating_cycles_json(export)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "result.json"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path

def load_robot_interface_register(path: str | Path) -> tuple[RobotInterfaceRow, ...]:
    """Strictly parse projects/bunker01/construction/robot-interface-register.csv."""
    source = Path(path)
    try:
        with source.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames != _ROBOT_REGISTER_HEADER:
                raise ConfigError(f"{source} CSV header does not match canonical robot-interface-register")
            raw_rows = list(reader)
            for line, row in enumerate(raw_rows, 2):
                if None in row or any(value is None for value in row.values()):
                    raise ConfigError(f"{source} row {line} has wrong column count")
    except (OSError, csv.Error) as exc:
        raise ConfigError(f"cannot load {source}: {exc}") from exc
    if not raw_rows:
        raise ConfigError(f"{source} must contain register rows")

    rows: list[RobotInterfaceRow] = []
    seen_tasks: set[str] = set()
    seen_packages: set[str] = set()
    for line, row in enumerate(raw_rows, 2):
        context = f"robot-interface-register row {line}"
        task_id = row["task_id"].strip()
        if not _RI_ID_RE.fullmatch(task_id):
            raise ConfigError(f"{context}.task_id is invalid: {task_id!r}")
        if task_id in seen_tasks:
            raise ConfigError(f"duplicate robot-interface task_id {task_id}")
        seen_tasks.add(task_id)

        wp_id = row["work_package"].strip()
        if not _BW_ID_RE.fullmatch(wp_id):
            raise ConfigError(f"{context}.work_package is invalid: {wp_id!r}")
        if wp_id in seen_packages:
            raise ConfigError(f"duplicate robot-interface work_package {wp_id}")
        seen_packages.add(wp_id)

        role_class = row["role_class"].strip()
        if role_class not in _ALLOWED_ROLE_CLASSES:
            raise ConfigError(f"{task_id} has unsupported role_class {role_class!r}")
        autonomy_class = row["autonomy_class"].strip()
        if autonomy_class not in _ALLOWED_RI_AUTONOMY_CLASSES:
            raise ConfigError(f"{task_id} has unsupported autonomy_class {autonomy_class!r}")
        evidence_status = row["evidence_status"].strip()
        if evidence_status not in _ALLOWED_RI_EVIDENCE_STATUSES:
            raise ConfigError(f"{task_id} evidence_status must remain concept or TBD")

        raw_gates = row["human_gate"].strip()
        gate_ids: list[str] = []
        if raw_gates:
            for item in raw_gates.split(";"):
                gid = item.strip()
                if not _BG_ID_RE.fullmatch(gid):
                    raise ConfigError(f"{task_id} contains invalid human_gate ID {gid!r}")
                if gid in gate_ids:
                    raise ConfigError(f"{task_id} contains duplicate human_gate ID {gid}")
                gate_ids.append(gid)
        notes = _xml_string(row["notes"].strip(), f"{context}.notes")
        reject_private_location_data(notes, f"{context}.notes")
        rows.append(
            RobotInterfaceRow(
                task_id=task_id,
                work_package_id=wp_id,
                role_class=role_class,
                autonomy_class=autonomy_class,
                evidence_status=evidence_status,
                human_gate_ids=tuple(gate_ids),
                notes=notes,
            )
        )
    return tuple(rows)


def export_robot_interfaces(
    robot_interface_register: str | Path,
    work_breakdown: str | Path,
    quality_gates: str | Path,
) -> dict[str, Any]:
    """Export structured robot & humanoid work-package interfaces with CSV SHA-256 pins."""
    ri_path = Path(robot_interface_register)
    wb_path = Path(work_breakdown)
    qg_path = Path(quality_gates)

    ri_rows = load_robot_interface_register(ri_path)
    packages: tuple[WorkPackage, ...] = load_work_breakdown(wb_path)
    gates: tuple[QualityGate, ...] = load_quality_gates(qg_path)

    package_by_id = {pkg.package_id: pkg for pkg in packages}
    gate_by_id = {gate.gate_id: gate for gate in gates}

    if {row.work_package_id for row in ri_rows} != set(package_by_id):
        raise ConfigError("robot-interface-register work packages do not match work-breakdown.csv")

    for gate in gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(f"quality gate {gate.gate_id} must remain UNRESOLVED")

    grouped: dict[str, list[dict[str, Any]]] = {role: [] for role in _ALLOWED_ROLE_CLASSES}
    all_entries: list[dict[str, Any]] = []
    humanoid_entries: list[dict[str, Any]] = []

    for row in sorted(ri_rows, key=lambda item: item.task_id):
        pkg = package_by_id[row.work_package_id]
        if row.human_gate_ids != pkg.required_gate_ids:
            raise ConfigError(
                f"{row.task_id}/{row.work_package_id} human_gate list does not match work-breakdown requiredGateIds"
            )
        linked_gates = []
        for gid in row.human_gate_ids:
            if gid not in gate_by_id:
                raise ConfigError(f"{row.task_id} references missing quality gate {gid}")
            gate = gate_by_id[gid]
            if gate.status != "UNRESOLVED":
                raise ConfigError(f"{row.task_id} linked gate {gid} must remain UNRESOLVED")
            linked_gates.append({
                "gate_id": gate.gate_id,
                "name": gate.name,
                "status": gate.status,
                "acceptance_authority": gate.acceptance_authority,
            })

        entry = {
            "task_id": row.task_id,
            "work_package_id": row.work_package_id,
            "work_package_title": pkg.name,
            "prerequisite_work_package_ids": list(pkg.dependencies),
            "role_class": row.role_class,
            "autonomy_class": row.autonomy_class,
            "work_breakdown_autonomy_class": pkg.autonomy_class,
            "evidence_status": row.evidence_status,
            "work_breakdown_evidence_status": pkg.evidence_status,
            "duration_hours_synthetic": pkg.duration_hours,
            "human_gate_ids": list(row.human_gate_ids),
            "linked_human_gates": linked_gates,
            "all_linked_gates_unresolved": all(g["status"] == "UNRESOLVED" for g in linked_gates),
            "notes": row.notes,
        }
        grouped[row.role_class].append(entry)
        all_entries.append(entry)
        if row.role_class == "humanoid-concept":
            humanoid_entries.append(entry)

    result = {
        "schema": ROBOT_INTERFACES_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "export_id": "BUNKER-01-ROBOT-INTERFACES",
        "project_id": PROJECT_ID,
        "platform_id": PLATFORM_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "source_csv_pins": {
            "robot_interface_register": {
                "canonical_path": "projects/bunker01/construction/robot-interface-register.csv",
                "sha256": sha256_file_hex(ri_path),
                "row_count": len(ri_rows),
            },
            "work_breakdown": {
                "canonical_path": "projects/bunker01/construction/work-breakdown.csv",
                "sha256": sha256_file_hex(wb_path),
                "row_count": len(packages),
            },
            "quality_gates": {
                "canonical_path": "projects/bunker01/construction/quality-gates.csv",
                "sha256": sha256_file_hex(qg_path),
                "row_count": len(gates),
            },
        },
        "manufacturing_release": False,
        "construction_authorized": False,
        "physical_validation_performed": False,
        "human_gates_total": len(gates),
        "human_gates_resolved": 0,
        "all_human_gates_unresolved": True,
        "unresolved_human_gate_ids": sorted(gate.gate_id for gate in gates),
        "role_class_counts": {role: len(grouped[role]) for role in _ALLOWED_ROLE_CLASSES},
        "by_role_class": grouped,
        "humanoid_work_packages": humanoid_entries,
        "work_packages_total": len(all_entries),
        "notice": (
            "Synthetic BUNKER-01 robot and humanoid work-package interface summary only. "
            "All humanoid-concept entries remain digital concepts with evidence_status='concept' "
            "and all linked BG-* human gates remain UNRESOLVED. "
            "No manufacturing release, physical capability, autonomy, or construction authorization is claimed."
        ),
    }
    validate_robot_interfaces_export(result)
    return result


def validate_robot_interfaces_export(export: dict[str, Any]) -> None:
    """Fail closed on malformed robot-interfaces export or tampered gate/authorization flags."""
    reject_private_location_data(export, "robotInterfacesExport")
    data = _mapping(export, "robot interfaces export")
    required = {
        "schema",
        "schema_version",
        "export_id",
        "project_id",
        "platform_id",
        "status",
        "source_csv_pins",
        "manufacturing_release",
        "construction_authorized",
        "physical_validation_performed",
        "human_gates_total",
        "human_gates_resolved",
        "all_human_gates_unresolved",
        "unresolved_human_gate_ids",
        "role_class_counts",
        "by_role_class",
        "humanoid_work_packages",
        "work_packages_total",
        "notice",
    }
    _keys(data, required, set(), "robot interfaces export")
    constants = {
        "schema": ROBOT_INTERFACES_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "export_id": "BUNKER-01-ROBOT-INTERFACES",
        "project_id": PROJECT_ID,
        "platform_id": PLATFORM_ID,
        "status": "SYNTHETIC_UNREVIEWED",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"robot interfaces export.{key} must be {expected}")
    for key in ("manufacturing_release", "construction_authorized", "physical_validation_performed"):
        if data[key] is not False:
            raise ConfigError(f"robot interfaces export.{key} must be false")
    if data["human_gates_resolved"] != 0 or data["all_human_gates_unresolved"] is not True:
        raise ConfigError("robot interfaces export must keep all human gates unresolved")

    pins = _mapping(data["source_csv_pins"], "robot interfaces export.source_csv_pins")
    _keys(
        pins,
        {"robot_interface_register", "work_breakdown", "quality_gates"},
        set(),
        "robot interfaces export.source_csv_pins",
    )
    for key in ("robot_interface_register", "work_breakdown", "quality_gates"):
        item = _mapping(pins[key], f"source_csv_pins.{key}")
        _keys(item, {"canonical_path", "sha256", "row_count"}, set(), f"source_csv_pins.{key}")
        _string(item, "canonical_path", f"source_csv_pins.{key}")
        digest = _string(item, "sha256", f"source_csv_pins.{key}")
        if not _SHA256_RE.fullmatch(digest):
            raise ConfigError(f"source_csv_pins.{key}.sha256 must be a 64-char hex digest")
        if type(item["row_count"]) is not int or item["row_count"] <= 0:
            raise ConfigError(f"source_csv_pins.{key}.row_count must be a positive integer")

    by_role = _mapping(data["by_role_class"], "robot interfaces export.by_role_class")
    _keys(by_role, set(_ALLOWED_ROLE_CLASSES), set(), "robot interfaces export.by_role_class")
    counts = _mapping(data["role_class_counts"], "robot interfaces export.role_class_counts")
    _keys(counts, set(_ALLOWED_ROLE_CLASSES), set(), "robot interfaces export.role_class_counts")

    total = 0
    for role in _ALLOWED_ROLE_CLASSES:
        rows = by_role[role]
        if not isinstance(rows, list):
            raise ConfigError(f"by_role_class.{role} must be an array")
        if counts[role] != len(rows):
            raise ConfigError(f"role_class_counts.{role} does not match by_role_class.{role}")
        total += len(rows)
        for row in rows:
            entry = _mapping(row, f"by_role_class.{role}[]")
            if entry.get("role_class") != role:
                raise ConfigError(f"entry {entry.get('task_id')} has mismatched role_class")
            if entry.get("evidence_status") not in _ALLOWED_RI_EVIDENCE_STATUSES:
                raise ConfigError(f"entry {entry.get('task_id')} has invalid evidence_status")
            if entry.get("all_linked_gates_unresolved") is not True:
                raise ConfigError(f"entry {entry.get('task_id')} must have all linked gates unresolved")
            for gate in entry.get("linked_human_gates", ()):
                if gate.get("status") != "UNRESOLVED":
                    raise ConfigError(f"entry {entry.get('task_id')} linked gate must be UNRESOLVED")

    if data["work_packages_total"] != total:
        raise ConfigError("work_packages_total does not match grouped role_class counts")

    humanoids = data["humanoid_work_packages"]
    if not isinstance(humanoids, list) or humanoids != by_role["humanoid-concept"]:
        raise ConfigError("humanoid_work_packages must exactly match by_role_class['humanoid-concept']")
    for row in humanoids:
        if row["evidence_status"] != "concept":
            raise ConfigError(f"humanoid entry {row['task_id']} evidence_status must be 'concept'")
    _xml_string(data["notice"], "robot interfaces export.notice")


def robot_interfaces_json(export: dict[str, Any]) -> str:
    validate_robot_interfaces_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def write_robot_interfaces_result(export: dict[str, Any], output_dir: str | Path) -> Path:
    text = robot_interfaces_json(export)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "result.json"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path
