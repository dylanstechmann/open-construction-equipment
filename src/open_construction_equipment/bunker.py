# SPDX-License-Identifier: Apache-2.0
"""Synthetic BUNKER-01 quantity, dependency-schedule and energy accounting.

This is deterministic host-side arithmetic for a civilian non-habitable utility
 enclosure concept. It is not structural/excavation design, a procurement or
 borrow/haul decision, a permit package, or authorization for any physical work.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import hashlib
import heapq
import html
import json
import math
from pathlib import Path
import re
import textwrap
from typing import Any, Iterable

from .config import ConfigError, _keys, _mapping, _number, _string, load_json

PROJECT_ID = "BUNKER-01"
READINESS_STATUS_ID = "BLOCKED_UNRESOLVED_HUMAN_GATES"
ALLOWED_AUTONOMY_CLASSES = (
    "future_supervised_autonomy",
    "human_gate",
    "simulation_candidate",
    "specialist",
)
_WORK_HEADER = [
    "id", "name", "dependencies", "durationHours", "autonomyClass", "fleetRole",
    "requiredGateIds", "evidenceStatus",
]
_GATE_HEADER = [
    "gateId", "name", "relatedWorkPackages", "requiredEvidence", "acceptanceAuthority",
    "status", "decisionDate", "reviewer", "signature", "evidenceReference",
]
_FLEET_HEADER = [
    "fleetId", "role", "platformOrSystem", "intendedFutureWorkPackages", "availability",
    "currentCapability", "capabilityGaps", "energyModelLinkage", "humanControlAndEvidenceRequired",
]
_ID_PATTERNS = {
    "work package": re.compile(r"BW-\d{3}\Z"),
    "quality gate": re.compile(r"BG-\d{3}\Z"),
    "fleet": re.compile(r"BF-\d{3}\Z"),
}
_CONSTRUCTION_ENERGY_SOURCE_IDS = {
    "plan": "BUNKER-01-SYNTHETIC-PLAN",
    "work": "BUNKER-01-WORK-BREAKDOWN",
    "fleet": "BUNKER-01-FLEET-REGISTER",
}
_SOURCE_REVISION_METHOD = (
    "SHA-256 over UTF-8 canonical JSON (sorted keys, compact separators) of parsed source content; "
    "an integrity fingerprint, not a release or review status"
)
_SOURCE_REVISION_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\Z")
_SINGLE_LEVEL_PLAN_PATH = "examples/bunker/synthetic-bunker01.json"
_MULTILEVEL_PLAN_PATH = "examples/bunker/synthetic-bunker01-multilevel.json"
_ALLOWED_PLAN_PATHS = {_SINGLE_LEVEL_PLAN_PATH, _MULTILEVEL_PLAN_PATH}
GATE_EVIDENCE_LEDGER_SCHEMA = "open-construction-equipment/bunker-gate-evidence-ledger/1"
GATE_EVIDENCE_LEDGER_EXPORT_ID = "BUNKER-01-GATE-EVIDENCE-LEDGER"
_GATE_LEDGER_CANONICAL_PATH = "projects/bunker01/construction/quality-gates.csv"
_SHA256_HEX_PATTERN = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class Provenance:
    source_type: str
    statement: str
    ai_authored: bool
    owner_supplied: bool
    site_supplied: bool
    physical_validation_performed: bool


@dataclass(frozen=True)
class Geometry:
    internal_length_m: float
    internal_width_m: float
    internal_height_m: float
    wall_thickness_m: float
    floor_thickness_m: float
    roof_thickness_m: float
    working_space_m: float
    drainage_layer_m: float
    roof_cover_m: float
    provenance: Provenance


@dataclass(frozen=True)
class SoilModel:
    loose_bulking_factor: float
    compacted_to_in_situ_ratio: float
    provenance: Provenance


@dataclass(frozen=True)
class WasteModel:
    concrete_waste_fraction: float
    waterproofing_waste_fraction: float
    provenance: Provenance


@dataclass(frozen=True)
class EnergyAssumption:
    package_id: str
    fleet_id: str
    electric_energy_kwh: float
    basis: str
    provenance: Provenance


@dataclass(frozen=True)
class BunkerPlanInput:
    synthetic_notice: str
    provenance: Provenance
    geometry: Geometry
    soil: SoilModel
    waste: WasteModel
    energy_assumptions: tuple[EnergyAssumption, ...]


@dataclass(frozen=True)
class WorkPackage:
    package_id: str
    name: str
    dependencies: tuple[str, ...]
    duration_hours: float
    autonomy_class: str
    fleet_role: str
    required_gate_ids: tuple[str, ...]
    evidence_status: str


@dataclass(frozen=True)
class QualityGate:
    gate_id: str
    name: str
    related_work_packages: tuple[str, ...]
    required_evidence: str
    acceptance_authority: str
    status: str


@dataclass(frozen=True)
class FleetEntry:
    fleet_id: str
    role: str
    platform_or_system: str
    intended_work_packages: tuple[str, ...]
    availability: str
    current_capability: str
    capability_gaps: str
    energy_model_linkage: str
    human_control_and_evidence_required: str


@dataclass(frozen=True)
class BunkerRegisters:
    packages: tuple[WorkPackage, ...]
    gates: tuple[QualityGate, ...]
    fleet: tuple[FleetEntry, ...]


@dataclass(frozen=True)
class SiteStatus:
    site_known: bool
    construction_authorized: bool
    physical_validation_performed: bool
    status: str


@dataclass(frozen=True)
class LiftShaft:
    internal_length_m: float
    internal_width_m: float
    wall_thickness_m: float
    provenance: Provenance


@dataclass(frozen=True)
class EgressStair:
    clear_width_m: float
    horizontal_run_per_flight_m: float
    waist_thickness_m: float
    landing_area_m2: float
    landing_thickness_m: float
    provenance: Provenance


@dataclass(frozen=True)
class VerticalTransport:
    electric_energy_per_level_kwh: float | None
    basis: str
    provenance: Provenance


@dataclass(frozen=True)
class MultilevelModel:
    level_count: int
    lift_shaft: LiftShaft
    egress_stair: EgressStair
    vertical_transport: VerticalTransport
    provenance: Provenance


@dataclass(frozen=True)
class MultilevelBunkerInput:
    base: BunkerPlanInput
    multilevel: MultilevelModel


def _xml_string(value: Any, name: str) -> str:
    result = _string({"value": value}, "value", name)
    for character in result:
        codepoint = ord(character)
        if not (codepoint in (0x09, 0x0A, 0x0D) or 0x20 <= codepoint <= 0xD7FF
                or 0xE000 <= codepoint <= 0xFFFD or 0x10000 <= codepoint <= 0x10FFFF):
            raise ConfigError(f"{name} contains an XML-illegal control character or unpaired surrogate")
    return result


def _provenance(value: Any, name: str) -> Provenance:
    data = _mapping(value, name)
    required = {
        "sourceType", "statement", "aiAuthored", "ownerSupplied", "siteSupplied",
        "physicalValidationPerformed",
    }
    _keys(data, required, set(), name)
    if data["sourceType"] != "SYNTHETIC_AGENT_AUTHORED":
        raise ConfigError(f"{name}.sourceType must be SYNTHETIC_AGENT_AUTHORED")
    if data["aiAuthored"] is not True:
        raise ConfigError(f"{name}.aiAuthored must be true")
    for key in ("ownerSupplied", "siteSupplied", "physicalValidationPerformed"):
        if data[key] is not False:
            raise ConfigError(f"{name}.{key} must be false")
    return Provenance("SYNTHETIC_AGENT_AUTHORED", _xml_string(data["statement"], name), True, False, False, False)


def _provenance_json(value: Provenance) -> dict[str, Any]:
    return {
        "sourceType": value.source_type,
        "statement": value.statement,
        "aiAuthored": value.ai_authored,
        "ownerSupplied": value.owner_supplied,
        "siteSupplied": value.site_supplied,
        "physicalValidationPerformed": value.physical_validation_performed,
    }


def parse_bunker_input(data: dict[str, Any]) -> BunkerPlanInput:
    """Strictly parse one synthetic SI input; authorization cannot be enabled."""
    required = {
        "spdxLicenseIdentifier", "schemaVersion", "projectId", "planStatus", "unitSystem",
        "siteKnown", "constructionAuthorized", "physicalValidationPerformed", "syntheticNotice",
        "provenance", "geometry", "soilModel", "wasteModel", "energyAssumptions",
    }
    _keys(data, required, set(), "bunker plan")
    constants = {
        "spdxLicenseIdentifier": "CC-BY-SA-4.0",
        "schemaVersion": "1.0.0",
        "projectId": PROJECT_ID,
        "planStatus": "SYNTHETIC_UNREVIEWED",
        "unitSystem": "SI",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"bunker plan.{key} must be {expected}")
    for key in ("siteKnown", "constructionAuthorized", "physicalValidationPerformed"):
        if data[key] is not False:
            raise ConfigError(f"bunker plan.{key} must be false; no input can authorize physical work")

    raw_geometry = _mapping(data["geometry"], "geometry")
    geometry_fields = {
        "internalLength_m", "internalWidth_m", "internalHeight_m", "wallThickness_m",
        "floorThickness_m", "roofThickness_m", "workingSpace_m", "drainageLayer_m", "roofCover_m",
    }
    _keys(raw_geometry, geometry_fields | {"provenance"}, set(), "geometry")
    positive = ("internalLength_m", "internalWidth_m", "internalHeight_m", "wallThickness_m",
                "floorThickness_m", "roofThickness_m")
    nonnegative = ("workingSpace_m", "drainageLayer_m", "roofCover_m")
    values = {
        key: _number(raw_geometry, key, "geometry", 0, strict_low=key in positive)
        for key in geometry_fields
    }
    geometry = Geometry(
        values["internalLength_m"], values["internalWidth_m"], values["internalHeight_m"],
        values["wallThickness_m"], values["floorThickness_m"], values["roofThickness_m"],
        values["workingSpace_m"], values["drainageLayer_m"], values["roofCover_m"],
        _provenance(raw_geometry["provenance"], "geometry.provenance"),
    )

    raw_soil = _mapping(data["soilModel"], "soilModel")
    _keys(raw_soil, {"looseBulkingFactor", "compactedToInSituRatio", "provenance"}, set(), "soilModel")
    soil = SoilModel(
        _number(raw_soil, "looseBulkingFactor", "soilModel", 0, strict_low=True),
        _number(raw_soil, "compactedToInSituRatio", "soilModel", 0, strict_low=True),
        _provenance(raw_soil["provenance"], "soilModel.provenance"),
    )
    raw_waste = _mapping(data["wasteModel"], "wasteModel")
    _keys(raw_waste, {"concreteWasteFraction", "waterproofingWasteFraction", "provenance"}, set(), "wasteModel")
    waste = WasteModel(
        _number(raw_waste, "concreteWasteFraction", "wasteModel", 0),
        _number(raw_waste, "waterproofingWasteFraction", "wasteModel", 0),
        _provenance(raw_waste["provenance"], "wasteModel.provenance"),
    )

    raw_energy = data["energyAssumptions"]
    if not isinstance(raw_energy, list):
        raise ConfigError("energyAssumptions must be an array")
    assumptions: list[EnergyAssumption] = []
    pairs: set[tuple[str, str]] = set()
    for index, item in enumerate(raw_energy):
        name = f"energyAssumptions[{index}]"
        entry = _mapping(item, name)
        _keys(entry, {"packageId", "fleetId", "electricEnergy_kWh", "basis", "provenance"}, set(), name)
        package_id = _identifier(entry, "packageId", "work package", name)
        fleet_id = _identifier(entry, "fleetId", "fleet", name)
        pair = (package_id, fleet_id)
        if pair in pairs:
            raise ConfigError(f"duplicate energy assumption for {package_id}/{fleet_id}")
        pairs.add(pair)
        assumptions.append(EnergyAssumption(
            package_id,
            fleet_id,
            _number(entry, "electricEnergy_kWh", name, 0, strict_low=True),
            _xml_string(entry["basis"], f"{name}.basis"),
            _provenance(entry["provenance"], f"{name}.provenance"),
        ))
    return BunkerPlanInput(
        _xml_string(data["syntheticNotice"], "bunker plan.syntheticNotice"),
        _provenance(data["provenance"], "bunker plan.provenance"),
        geometry,
        soil,
        waste,
        tuple(assumptions),
    )


def load_bunker_input(path: str | Path) -> BunkerPlanInput:
    return parse_bunker_input(load_json(path))


_BASE_PLAN_FIELDS = {
    "spdxLicenseIdentifier", "schemaVersion", "projectId", "planStatus", "unitSystem",
    "siteKnown", "constructionAuthorized", "physicalValidationPerformed", "syntheticNotice",
    "provenance", "geometry", "soilModel", "wasteModel", "energyAssumptions",
}


def _positive_integer(value: Any, name: str, low: int, high: int) -> int:
    if type(value) is not int:
        raise ConfigError(f"{name} must be a JSON integer")
    if value < low or value > high:
        raise ConfigError(f"{name} must be between {low} and {high}")
    return value


def _parse_multilevel_model(value: Any, geometry: Geometry) -> MultilevelModel:
    data = _mapping(value, "multilevel")
    _keys(data, {"levelCount", "liftShaft", "egressStair", "verticalTransport", "provenance"}, set(), "multilevel")
    level_count = _positive_integer(data["levelCount"], "multilevel.levelCount", 2, 100)

    raw_shaft = _mapping(data["liftShaft"], "multilevel.liftShaft")
    _keys(raw_shaft, {"internalLength_m", "internalWidth_m", "wallThickness_m", "provenance"}, set(),
          "multilevel.liftShaft")
    shaft = LiftShaft(
        _number(raw_shaft, "internalLength_m", "multilevel.liftShaft", 0, strict_low=True),
        _number(raw_shaft, "internalWidth_m", "multilevel.liftShaft", 0, strict_low=True),
        _number(raw_shaft, "wallThickness_m", "multilevel.liftShaft", 0, strict_low=True),
        _provenance(raw_shaft["provenance"], "multilevel.liftShaft.provenance"),
    )
    shaft_external_length = _sum(
        (shaft.internal_length_m, _product(2, shaft.wall_thickness_m, "shaft wall thickness")),
        "shaft external length",
    )
    shaft_external_width = _sum(
        (shaft.internal_width_m, _product(2, shaft.wall_thickness_m, "shaft wall thickness")),
        "shaft external width",
    )
    if (shaft_external_length > geometry.internal_length_m
            or shaft_external_width > geometry.internal_width_m):
        raise ConfigError("multilevel lift shaft external footprint must fit inside the enclosure internal footprint")

    raw_stair = _mapping(data["egressStair"], "multilevel.egressStair")
    _keys(raw_stair, {"clearWidth_m", "horizontalRunPerFlight_m", "waistThickness_m",
                      "landingArea_m2", "landingThickness_m", "provenance"}, set(),
          "multilevel.egressStair")
    stair = EgressStair(
        _number(raw_stair, "clearWidth_m", "multilevel.egressStair", 0, strict_low=True),
        _number(raw_stair, "horizontalRunPerFlight_m", "multilevel.egressStair", 0, strict_low=True),
        _number(raw_stair, "waistThickness_m", "multilevel.egressStair", 0, strict_low=True),
        _number(raw_stair, "landingArea_m2", "multilevel.egressStair", 0, strict_low=True),
        _number(raw_stair, "landingThickness_m", "multilevel.egressStair", 0, strict_low=True),
        _provenance(raw_stair["provenance"], "multilevel.egressStair.provenance"),
    )
    if (stair.horizontal_run_per_flight_m > geometry.internal_length_m
            or stair.clear_width_m > geometry.internal_width_m):
        raise ConfigError("multilevel egress stair must fit inside the enclosure internal envelope")

    raw_transport = _mapping(data["verticalTransport"], "multilevel.verticalTransport")
    _keys(raw_transport, {"electricEnergyPerLevel_kWh", "basis", "provenance"}, set(),
          "multilevel.verticalTransport")
    raw_energy = raw_transport["electricEnergyPerLevel_kWh"]
    energy = None if raw_energy is None else _number(
        raw_transport, "electricEnergyPerLevel_kWh", "multilevel.verticalTransport", 0, strict_low=True,
    )
    transport = VerticalTransport(
        energy,
        _xml_string(raw_transport["basis"], "multilevel.verticalTransport.basis"),
        _provenance(raw_transport["provenance"], "multilevel.verticalTransport.provenance"),
    )
    return MultilevelModel(
        level_count,
        shaft,
        stair,
        transport,
        _provenance(data["provenance"], "multilevel.provenance"),
    )


def parse_multilevel_bunker_input(data: dict[str, Any]) -> MultilevelBunkerInput:
    """Strictly parse one synthetic multi-level input; no input can authorize work."""
    data = _mapping(data, "multilevel bunker plan")
    _keys(data, _BASE_PLAN_FIELDS | {"multilevel"}, set(), "multilevel bunker plan")
    base = parse_bunker_input({key: data[key] for key in _BASE_PLAN_FIELDS})
    return MultilevelBunkerInput(base, _parse_multilevel_model(data["multilevel"], base.geometry))


def load_multilevel_bunker_input(path: str | Path) -> MultilevelBunkerInput:
    return parse_multilevel_bunker_input(load_json(path))


def _identifier(data: dict[str, Any], key: str, kind: str, name: str) -> str:
    value = _string(data, key, name)
    if not _ID_PATTERNS[kind].fullmatch(value):
        raise ConfigError(f"{name}.{key} is not a valid {kind} ID")
    return value


def _csv_rows(path: str | Path, expected_header: list[str]) -> list[dict[str, str]]:
    source = Path(path)
    try:
        with source.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames != expected_header:
                raise ConfigError(f"{source} CSV header does not match the canonical register")
            rows = list(reader)
            for line, row in enumerate(rows, 2):
                if None in row or any(value is None for value in row.values()):
                    raise ConfigError(f"{source} row {line} has the wrong column count")
    except (OSError, csv.Error) as exc:
        raise ConfigError(f"cannot load {source}: {exc}") from exc
    if not rows:
        raise ConfigError(f"{source} must contain register rows")
    return rows


def _csv_string(row: dict[str, str], key: str, context: str, *, blank: bool = False) -> str:
    value = row.get(key)
    if value is None or (not blank and not value.strip()) or (blank and value is None):
        raise ConfigError(f"{context}.{key} must be a non-empty string" if not blank else f"{context}.{key} is missing")
    result = value.strip()
    return _xml_string(result, context) if result else result


def _ids(value: str, kind: str, context: str, *, blank: bool = False) -> tuple[str, ...]:
    if not value and blank:
        return ()
    parts = value.split(";")
    if any(not part.strip() for part in parts):
        raise ConfigError(f"{context} contains an empty ID")
    result: list[str] = []
    for part in parts:
        item = part.strip()
        if not _ID_PATTERNS[kind].fullmatch(item):
            raise ConfigError(f"{context} contains invalid {kind} ID {item}")
        if item in result:
            raise ConfigError(f"{context} contains duplicate ID {item}")
        result.append(item)
    return tuple(result)


def load_work_breakdown(path: str | Path) -> tuple[WorkPackage, ...]:
    packages: list[WorkPackage] = []
    seen: set[str] = set()
    for index, row in enumerate(_csv_rows(path, _WORK_HEADER), 2):
        context = f"work-breakdown row {index}"
        package_id = _identifier(row, "id", "work package", context)
        if package_id in seen:
            raise ConfigError(f"duplicate work package ID {package_id}")
        seen.add(package_id)
        raw_duration = _csv_string(row, "durationHours", context)
        try:
            duration = _number({"value": float(raw_duration)}, "value", context, 0)
        except (ValueError, OverflowError) as exc:
            if isinstance(exc, ConfigError):
                raise
            raise ConfigError(f"{context}.durationHours must be a finite nonnegative number") from exc
        autonomy = _csv_string(row, "autonomyClass", context)
        if autonomy not in ALLOWED_AUTONOMY_CLASSES:
            raise ConfigError(f"{package_id} has unsupported autonomyClass {autonomy}")
        evidence = _csv_string(row, "evidenceStatus", context)
        if evidence not in {"CONCEPT_ONLY", "TBD"}:
            raise ConfigError(f"{package_id} evidenceStatus must remain CONCEPT_ONLY or TBD")
        packages.append(WorkPackage(
            package_id,
            _csv_string(row, "name", context),
            _ids(_csv_string(row, "dependencies", context, blank=True), "work package", f"{package_id}.dependencies", blank=True),
            duration,
            autonomy,
            _csv_string(row, "fleetRole", context),
            _ids(_csv_string(row, "requiredGateIds", context, blank=True), "quality gate", f"{package_id}.requiredGateIds", blank=True),
            evidence,
        ))
    by_id = {package.package_id: package for package in packages}
    for package in packages:
        for dependency in package.dependencies:
            if dependency not in by_id:
                raise ConfigError(f"{package.package_id} references missing dependency {dependency}")
            if dependency == package.package_id:
                raise ConfigError(f"{package.package_id} cannot depend on itself")
    _topological_order(by_id)
    return tuple(packages)


def load_quality_gates(path: str | Path) -> tuple[QualityGate, ...]:
    gates: list[QualityGate] = []
    seen: set[str] = set()
    for index, row in enumerate(_csv_rows(path, _GATE_HEADER), 2):
        context = f"quality-gates row {index}"
        gate_id = _identifier(row, "gateId", "quality gate", context)
        if gate_id in seen:
            raise ConfigError(f"duplicate quality gate ID {gate_id}")
        seen.add(gate_id)
        if _csv_string(row, "status", context) != "UNRESOLVED":
            raise ConfigError(f"{gate_id} status must remain UNRESOLVED")
        for key in ("decisionDate", "reviewer", "signature", "evidenceReference"):
            if _csv_string(row, key, context, blank=True):
                raise ConfigError(f"{gate_id}.{key} must be blank while the gate is unresolved")
        gates.append(QualityGate(
            gate_id,
            _csv_string(row, "name", context),
            _ids(_csv_string(row, "relatedWorkPackages", context), "work package", f"{gate_id}.relatedWorkPackages"),
            _csv_string(row, "requiredEvidence", context),
            _csv_string(row, "acceptanceAuthority", context),
            "UNRESOLVED",
        ))
    return tuple(gates)


def load_fleet_register(path: str | Path) -> tuple[FleetEntry, ...]:
    fleet: list[FleetEntry] = []
    seen: set[str] = set()
    for index, row in enumerate(_csv_rows(path, _FLEET_HEADER), 2):
        context = f"fleet-register row {index}"
        fleet_id = _identifier(row, "fleetId", "fleet", context)
        if fleet_id in seen:
            raise ConfigError(f"duplicate fleet ID {fleet_id}")
        seen.add(fleet_id)
        availability = _csv_string(row, "availability", context)
        if availability not in {"concept", "missing", "external_specialist_required"}:
            raise ConfigError(f"{fleet_id} has unsafe or unsupported availability {availability}")
        fleet.append(FleetEntry(
            fleet_id,
            _csv_string(row, "role", context),
            _csv_string(row, "platformOrSystem", context),
            _ids(_csv_string(row, "intendedFutureWorkPackages", context), "work package", f"{fleet_id}.intendedFutureWorkPackages"),
            availability,
            _csv_string(row, "currentCapability", context),
            _csv_string(row, "capabilityGaps", context),
            _csv_string(row, "energyModelLinkage", context),
            _csv_string(row, "humanControlAndEvidenceRequired", context),
        ))
    return tuple(fleet)


def load_bunker_registers(
    work_breakdown: str | Path,
    quality_gates: str | Path,
    fleet_register: str | Path,
) -> BunkerRegisters:
    packages = load_work_breakdown(work_breakdown)
    gates = load_quality_gates(quality_gates)
    fleet = load_fleet_register(fleet_register)
    package_ids = {package.package_id for package in packages}
    gate_ids = {gate.gate_id for gate in gates}
    for package in packages:
        missing = set(package.required_gate_ids) - gate_ids
        if missing:
            raise ConfigError(f"{package.package_id} references missing gates: {', '.join(sorted(missing))}")
    for gate in gates:
        missing = set(gate.related_work_packages) - package_ids
        if missing:
            raise ConfigError(f"{gate.gate_id} references missing related packages: {', '.join(sorted(missing))}")
    for entry in fleet:
        missing = set(entry.intended_work_packages) - package_ids
        if missing:
            raise ConfigError(f"{entry.fleet_id} references missing intended packages: {', '.join(sorted(missing))}")
    _combined_topological_order(_combined_dependencies(
        {package.package_id: package for package in packages},
        {gate.gate_id: gate for gate in gates},
    ))
    return BunkerRegisters(packages, gates, fleet)


def load_bunker_site(path: str | Path) -> SiteStatus:
    data = load_json(path)
    required_top = {
        "spdxLicenseIdentifier", "schemaVersion", "projectId", "status", "siteKnown",
        "constructionAuthorized", "physicalValidationPerformed", "locationPrivacy", "provenance",
        "requiredInputs",
    }
    _keys(data, required_top, set(), "site inputs")
    constants = {
        "spdxLicenseIdentifier": "CC-BY-SA-4.0",
        "schemaVersion": "1.0.0",
        "projectId": PROJECT_ID,
        "status": "CONCEPT_UNREVIEWED",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"site inputs.{key} must be {expected}")
    for key in ("siteKnown", "constructionAuthorized", "physicalValidationPerformed"):
        if data[key] is not False:
            raise ConfigError(f"site inputs.{key} must be false")
    _string(data, "locationPrivacy", "site inputs")
    _string(data, "provenance", "site inputs")
    required = _mapping(data["requiredInputs"], "site inputs.requiredInputs")
    if not required:
        raise ConfigError("site inputs.requiredInputs must not be empty")
    for key, raw in required.items():
        if not isinstance(key, str) or not key.strip():
            raise ConfigError("site input IDs must be non-empty strings")
        name = f"site inputs.requiredInputs.{key}"
        item = _mapping(raw, name)
        _keys(item, {"value", "status", "reason", "evidenceReference"}, set(), name)
        if item["value"] is not None or item["status"] != "TBD" or item["evidenceReference"] is not None:
            raise ConfigError(f"site input {key} must remain null/TBD with no evidence reference")
        _string(item, "reason", name)
    return SiteStatus(False, False, False, "CONCEPT_UNREVIEWED")


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ConfigError(f"bunker calculation produced non-finite {name}")
    return 0.0 if value == 0 else value


def _sum(values: Iterable[float], name: str) -> float:
    try:
        return _finite(math.fsum(values), name)
    except OverflowError as exc:
        raise ConfigError(f"bunker calculation produced non-finite {name}") from exc


def _product(left: float, right: float, name: str) -> float:
    try:
        result = _finite(left * right, name)
    except OverflowError as exc:
        raise ConfigError(f"bunker calculation produced non-finite {name}") from exc
    if left != 0 and right != 0 and result == 0:
        raise ConfigError(f"bunker calculation underflowed nonzero {name} to zero")
    return result


def _divide(numerator: float, denominator: float, name: str) -> float:
    if denominator <= 0 or not math.isfinite(denominator):
        raise ConfigError(f"bunker calculation has invalid denominator for {name}")
    try:
        result = _finite(numerator / denominator, name)
    except (OverflowError, ZeroDivisionError) as exc:
        raise ConfigError(f"bunker calculation produced non-finite {name}") from exc
    if numerator != 0 and result == 0:
        raise ConfigError(f"bunker calculation underflowed nonzero {name} to zero")
    return result


def calculate_quantities(model: BunkerPlanInput) -> dict[str, Any]:
    """Apply the documented gross geometric conventions with checked arithmetic."""
    g = model.geometry
    external_length = _sum((g.internal_length_m, _product(2, g.wall_thickness_m, "wall thickness")), "external length")
    external_width = _sum((g.internal_width_m, _product(2, g.wall_thickness_m, "wall thickness")), "external width")
    structure_height = _sum((g.floor_thickness_m, g.internal_height_m, g.roof_thickness_m), "structure height")
    excavation_length = _sum((external_length, _product(2, g.working_space_m, "working space")), "excavation length")
    excavation_width = _sum((external_width, _product(2, g.working_space_m, "working space")), "excavation width")
    excavation_depth = _sum((g.drainage_layer_m, structure_height, g.roof_cover_m), "excavation depth")
    external_footprint = _product(external_length, external_width, "external footprint")
    excavation_footprint = _product(excavation_length, excavation_width, "excavation footprint")
    excavation_volume = _product(excavation_footprint, excavation_depth, "excavation volume")
    floor = _product(external_footprint, g.floor_thickness_m, "floor concrete")
    roof = _product(external_footprint, g.roof_thickness_m, "roof concrete")
    external_shell = _product(external_footprint, g.internal_height_m, "external wall shell")
    clear_internal = _product(_product(g.internal_length_m, g.internal_width_m, "internal footprint"), g.internal_height_m, "clear internal volume")
    walls = _finite(external_shell - clear_internal, "wall-shell concrete")
    if walls <= 0:
        raise ConfigError("positive wall geometry collapsed to non-positive wall-shell concrete")
    gross_concrete = _sum((floor, roof, walls), "gross concrete")
    drainage = _product(excavation_footprint, g.drainage_layer_m, "drainage gross volume")
    displacement = _product(external_footprint, structure_height, "enclosure displacement")
    backfill = _finite(excavation_volume - displacement - drainage, "nominal backfill")
    if backfill < 0:
        raise ConfigError("impossible geometry: nominal backfill is negative")
    if backfill == 0 and (g.working_space_m > 0 or g.roof_cover_m > 0):
        raise ConfigError("positive backfill geometry collapsed to zero through floating-point cancellation")
    loose_spoil = _product(excavation_volume, model.soil.loose_bulking_factor, "loose excavated spoil")
    required_in_situ = _divide(backfill, model.soil.compacted_to_in_situ_ratio, "in-situ equivalent backfill")
    excess_in_situ = _finite(excavation_volume - required_in_situ, "excess in-situ soil")
    excess_loose = _product(max(0.0, excess_in_situ), model.soil.loose_bulking_factor, "excess loose haul-off")
    mathematical_deficit = _finite(max(0.0, -excess_in_situ), "mathematical in-situ deficit")
    vertical_sides = _product(_product(2, _sum((external_length, external_width), "external perimeter"), "external perimeter"), structure_height, "vertical waterproofing")
    waterproof_net = _sum((external_footprint, vertical_sides), "net waterproofing")
    waterproof_adjusted = _product(waterproof_net, _sum((1, model.waste.waterproofing_waste_fraction), "waterproofing waste multiplier"), "adjusted waterproofing")
    concrete_adjusted = _product(gross_concrete, _sum((1, model.waste.concrete_waste_fraction), "concrete waste multiplier"), "adjusted concrete")
    return {
        "geometry": {
            "externalLength_m": external_length,
            "externalWidth_m": external_width,
            "totalStructureHeight_m": structure_height,
            "externalFootprint_m2": external_footprint,
            "excavationLength_m": excavation_length,
            "excavationWidth_m": excavation_width,
            "excavationDepth_m": excavation_depth,
            "excavationFootprint_m2": excavation_footprint,
            "excavationVolume_m3": excavation_volume,
            "enclosureDisplacement_m3": displacement,
        },
        "concrete": {
            "floorVolume_m3": floor,
            "roofVolume_m3": roof,
            "wallShellVolume_m3": walls,
            "grossVolume_m3": gross_concrete,
            "theoreticalAdjustedVolume_m3": concrete_adjusted,
            "orderQuantity": False,
            "convention": "Gross floor + roof + external wall shell less clear internal wall volume; no opening deductions or reinforcement estimate.",
        },
        "earthworks": {
            "drainageLayerGrossVolume_m3": drainage,
            "nominalCompactedBackfillVolume_m3": backfill,
            "looseExcavatedSpoilVolume_m3": loose_spoil,
            "inSituEquivalentRequiredForBackfill_m3": required_in_situ,
            "excessInSituVolume_m3": excess_in_situ,
            "excessLooseHaulOffVolume_m3": excess_loose,
            "mathematicalInSituDeficitVolume_m3": mathematical_deficit,
            "borrowOrHaulDecisionMade": False,
            "convention": "Backfill = excavation - enclosure displacement - gross drainage. This geometric nominal is not a compaction specification; a negative excess is only a mathematical deficit, not a borrow decision.",
        },
        "waterproofing": {
            "netArea_m2": waterproof_net,
            "wasteAdjustedArea_m2": waterproof_adjusted,
            "convention": "Roof footprint plus all external vertical sides over total structure height; underside excluded and openings not deducted.",
        },
    }


def calculate_multilevel_quantities(
    model: BunkerPlanInput, multilevel: MultilevelModel,
) -> dict[str, Any]:
    """Stack the declared single-level geometry and add declared circulation volumes."""
    g = model.geometry
    count = multilevel.level_count
    shaft = multilevel.lift_shaft
    stair = multilevel.egress_stair

    external_length = _sum((g.internal_length_m, _product(2, g.wall_thickness_m, "wall thickness")), "external length")
    external_width = _sum((g.internal_width_m, _product(2, g.wall_thickness_m, "wall thickness")), "external width")
    external_footprint = _product(external_length, external_width, "external footprint")
    level_module_height = _sum((g.floor_thickness_m, g.internal_height_m), "level module height")
    stacked_height = _sum([level_module_height] * count, "stacked level height")
    total_height = _sum((stacked_height, g.roof_thickness_m), "total structure height")

    floor_volume = _product(external_footprint, g.floor_thickness_m, "level floor slab")
    roof_volume = _product(external_footprint, g.roof_thickness_m, "top roof slab")
    external_shell = _product(external_footprint, g.internal_height_m, "external wall shell")
    clear_internal = _product(
        _product(g.internal_length_m, g.internal_width_m, "internal footprint"),
        g.internal_height_m,
        "clear internal volume",
    )
    wall_shell = _finite(external_shell - clear_internal, "wall-shell concrete")
    if wall_shell <= 0:
        raise ConfigError("positive wall geometry collapsed to non-positive wall-shell concrete")

    shaft_external_length = _sum(
        (shaft.internal_length_m, _product(2, shaft.wall_thickness_m, "shaft wall thickness")),
        "shaft external length",
    )
    shaft_external_width = _sum(
        (shaft.internal_width_m, _product(2, shaft.wall_thickness_m, "shaft wall thickness")),
        "shaft external width",
    )
    shaft_external_footprint = _product(shaft_external_length, shaft_external_width, "shaft external footprint")
    shaft_internal_footprint = _product(shaft.internal_length_m, shaft.internal_width_m, "shaft internal footprint")
    shaft_cross_section = _finite(
        shaft_external_footprint - shaft_internal_footprint, "shaft wall cross-section",
    )
    if shaft_cross_section <= 0:
        raise ConfigError("positive lift-shaft geometry collapsed to non-positive wall area")
    shaft_wall_per_level = _product(shaft_cross_section, level_module_height, "lift-shaft wall per level")

    flight_plan_area = _product(stair.clear_width_m, stair.horizontal_run_per_flight_m, "egress stair flight plan area")
    flight_per_level = _product(flight_plan_area, stair.waist_thickness_m, "egress stair flight concrete")
    landing_per_level = _product(stair.landing_area_m2, stair.landing_thickness_m, "egress stair landing concrete")

    floor_total = _sum([floor_volume] * count, "stacked floor slabs")
    wall_total = _sum([wall_shell] * count, "stacked wall shells")
    shaft_total = _sum([shaft_wall_per_level] * count, "stacked lift-shaft walls")
    flight_total = _sum([flight_per_level] * count, "stacked egress stair flights")
    landing_total = _sum([landing_per_level] * count, "stacked egress stair landings")
    circulation_total = _sum((shaft_total, flight_total, landing_total), "circulation concrete")
    gross_concrete = _sum((floor_total, roof_volume, wall_total, circulation_total), "gross concrete")
    concrete_adjusted = _product(
        gross_concrete,
        _sum((1, model.waste.concrete_waste_fraction), "concrete waste multiplier"),
        "adjusted concrete",
    )

    levels: list[dict[str, Any]] = []
    for level_index in range(1, count + 1):
        level_roof = roof_volume if level_index == count else 0.0
        level_concrete = _sum(
            (floor_volume, wall_shell, shaft_wall_per_level, flight_per_level, landing_per_level, level_roof),
            f"level {level_index} concrete",
        )
        levels.append({
            "levelIndex": level_index,
            "floorSlabVolume_m3": floor_volume,
            "wallShellVolume_m3": wall_shell,
            "liftShaftWallVolume_m3": shaft_wall_per_level,
            "egressStairFlightVolume_m3": flight_per_level,
            "egressStairLandingVolume_m3": landing_per_level,
            "roofVolume_m3": level_roof,
            "levelConcreteVolume_m3": level_concrete,
        })

    excavation_length = _sum((external_length, _product(2, g.working_space_m, "working space")), "excavation length")
    excavation_width = _sum((external_width, _product(2, g.working_space_m, "working space")), "excavation width")
    excavation_depth = _sum((g.drainage_layer_m, total_height, g.roof_cover_m), "excavation depth")
    excavation_footprint = _product(excavation_length, excavation_width, "excavation footprint")
    excavation_volume = _product(excavation_footprint, excavation_depth, "excavation volume")
    drainage = _product(excavation_footprint, g.drainage_layer_m, "drainage gross volume")
    displacement = _product(external_footprint, total_height, "enclosure displacement")
    backfill = _finite(excavation_volume - displacement - drainage, "nominal backfill")
    if backfill < 0:
        raise ConfigError("impossible geometry: nominal backfill is negative")
    if backfill == 0 and (g.working_space_m > 0 or g.roof_cover_m > 0):
        raise ConfigError("positive backfill geometry collapsed to zero through floating-point cancellation")
    loose_spoil = _product(excavation_volume, model.soil.loose_bulking_factor, "loose excavated spoil")
    required_in_situ = _divide(backfill, model.soil.compacted_to_in_situ_ratio, "in-situ equivalent backfill")
    excess_in_situ = _finite(excavation_volume - required_in_situ, "excess in-situ soil")
    excess_loose = _product(max(0.0, excess_in_situ), model.soil.loose_bulking_factor, "excess loose haul-off")
    mathematical_deficit = _finite(max(0.0, -excess_in_situ), "mathematical in-situ deficit")
    vertical_sides = _product(
        _product(2, _sum((external_length, external_width), "external perimeter"), "external perimeter"),
        total_height,
        "vertical waterproofing",
    )
    waterproof_net = _sum((external_footprint, vertical_sides), "net waterproofing")
    waterproof_adjusted = _product(
        waterproof_net,
        _sum((1, model.waste.waterproofing_waste_fraction), "waterproofing waste multiplier"),
        "adjusted waterproofing",
    )

    return {
        "geometry": {
            "externalLength_m": external_length,
            "externalWidth_m": external_width,
            "totalStructureHeight_m": total_height,
            "externalFootprint_m2": external_footprint,
            "excavationLength_m": excavation_length,
            "excavationWidth_m": excavation_width,
            "excavationDepth_m": excavation_depth,
            "excavationFootprint_m2": excavation_footprint,
            "excavationVolume_m3": excavation_volume,
            "enclosureDisplacement_m3": displacement,
        },
        "concrete": {
            "floorVolume_m3": floor_total,
            "roofVolume_m3": roof_volume,
            "wallShellVolume_m3": wall_total,
            "liftShaftWallVolume_m3": shaft_total,
            "egressStairFlightVolume_m3": flight_total,
            "egressStairLandingVolume_m3": landing_total,
            "circulationConcreteVolume_m3": circulation_total,
            "grossVolume_m3": gross_concrete,
            "theoreticalAdjustedVolume_m3": concrete_adjusted,
            "orderQuantity": False,
            "convention": (
                "N stacked floor slabs + one top roof + N external wall shells + N lift-shaft wall "
                "segments + N egress-stair flights + N landings. No opening deductions, reinforcement "
                "estimate, stair incline correction, or circulation layout design."
            ),
        },
        "earthworks": {
            "drainageLayerGrossVolume_m3": drainage,
            "nominalCompactedBackfillVolume_m3": backfill,
            "looseExcavatedSpoilVolume_m3": loose_spoil,
            "inSituEquivalentRequiredForBackfill_m3": required_in_situ,
            "excessInSituVolume_m3": excess_in_situ,
            "excessLooseHaulOffVolume_m3": excess_loose,
            "mathematicalInSituDeficitVolume_m3": mathematical_deficit,
            "borrowOrHaulDecisionMade": False,
            "convention": (
                "One excavation prism over the stacked external envelope. Backfill = excavation - "
                "enclosure displacement - gross drainage; circulation is assumed inside the enclosure "
                "footprint. Not a compaction specification and not a borrow/haul decision."
            ),
        },
        "waterproofing": {
            "netArea_m2": waterproof_net,
            "wasteAdjustedArea_m2": waterproof_adjusted,
            "convention": (
                "Top roof footprint plus all external vertical sides over total stacked structure height; "
                "underside, internal circulation, openings and joints are not deducted or designed."
            ),
        },
        "multilevel": {
            "levelCount": count,
            "levelModuleHeight_m": level_module_height,
            "totalStructureHeight_m": total_height,
            "levels": levels,
            "liftShaft": {
                "internalLength_m": shaft.internal_length_m,
                "internalWidth_m": shaft.internal_width_m,
                "wallThickness_m": shaft.wall_thickness_m,
                "externalLength_m": shaft_external_length,
                "externalWidth_m": shaft_external_width,
                "wallCrossSectionArea_m2": shaft_cross_section,
                "servedLevelCount": count,
                "wallVolume_m3": shaft_total,
            },
            "egressStair": {
                "flightCount": count,
                "clearWidth_m": stair.clear_width_m,
                "horizontalRunPerFlight_m": stair.horizontal_run_per_flight_m,
                "waistThickness_m": stair.waist_thickness_m,
                "flightPlanArea_m2": flight_plan_area,
                "flightVolume_m3": flight_total,
                "landingCount": count,
                "landingArea_m2": stair.landing_area_m2,
                "landingThickness_m": stair.landing_thickness_m,
                "landingVolume_m3": landing_total,
            },
            "totals": {
                "floorSlabVolume_m3": floor_total,
                "wallShellVolume_m3": wall_total,
                "roofVolume_m3": roof_volume,
                "liftShaftWallVolume_m3": shaft_total,
                "egressStairFlightVolume_m3": flight_total,
                "egressStairLandingVolume_m3": landing_total,
                "circulationConcreteVolume_m3": circulation_total,
                "grossConcreteVolume_m3": gross_concrete,
            },
        },
    }


def _topological_order(packages: dict[str, WorkPackage]) -> tuple[WorkPackage, ...]:
    dependents: dict[str, list[str]] = {package_id: [] for package_id in packages}
    indegree: dict[str, int] = {}
    for package_id, package in packages.items():
        indegree[package_id] = len(package.dependencies)
        for dependency in package.dependencies:
            if dependency not in packages:
                raise ConfigError(f"{package_id} references missing dependency {dependency}")
            dependents[dependency].append(package_id)
    ready = [package_id for package_id, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered: list[WorkPackage] = []
    while ready:
        package_id = heapq.heappop(ready)
        ordered.append(packages[package_id])
        for dependent in sorted(dependents[package_id]):
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(ready, dependent)
    if len(ordered) != len(packages):
        cyclic = sorted(package_id for package_id, degree in indegree.items() if degree > 0)
        raise ConfigError(f"work-breakdown dependency cycle detected involving: {', '.join(cyclic)}")
    return tuple(ordered)


def _package_node(package_id: str) -> str:
    return f"package:{package_id}"


def _gate_node(gate_id: str) -> str:
    return f"gate:{gate_id}"


def _combined_dependencies(
    packages: dict[str, WorkPackage], gates: dict[str, QualityGate]
) -> dict[str, tuple[str, ...]]:
    dependencies: dict[str, tuple[str, ...]] = {}
    for package_id, package in packages.items():
        missing = set(package.required_gate_ids) - gates.keys()
        if missing:
            raise ConfigError(f"{package_id} references missing gates: {', '.join(sorted(missing))}")
        dependencies[_package_node(package_id)] = tuple(
            [_package_node(dependency) for dependency in package.dependencies]
            + [_gate_node(gate_id) for gate_id in package.required_gate_ids]
        )
    for gate_id, gate in gates.items():
        missing = set(gate.related_work_packages) - packages.keys()
        if missing:
            raise ConfigError(f"{gate_id} references missing related packages: {', '.join(sorted(missing))}")
        dependencies[_gate_node(gate_id)] = tuple(
            _package_node(package_id) for package_id in gate.related_work_packages
        )
    return dependencies


def _combined_topological_order(dependencies: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    successors: dict[str, list[str]] = {node: [] for node in dependencies}
    indegree: dict[str, int] = {}
    for node, predecessors in dependencies.items():
        indegree[node] = len(predecessors)
        for predecessor in predecessors:
            if predecessor not in dependencies:
                raise ConfigError(f"{node} references missing package/gate node {predecessor}")
            successors[predecessor].append(node)
    ready = [node for node, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered: list[str] = []
    while ready:
        node = heapq.heappop(ready)
        ordered.append(node)
        for successor in sorted(successors[node]):
            indegree[successor] -= 1
            if indegree[successor] == 0:
                heapq.heappush(ready, successor)
    if len(ordered) != len(dependencies):
        cyclic = sorted(node for node, degree in indegree.items() if degree > 0)
        raise ConfigError(f"package/gate dependency cycle detected involving: {', '.join(cyclic)}")
    return tuple(ordered)


def _time_equal(left: float, right: float) -> bool:
    """Compare CPM times exactly or within one representable float step."""
    if left == right:
        return True
    return abs(left - right) <= max(math.ulp(left), math.ulp(right))


def calculate_schedule(registers: BunkerRegisters) -> dict[str, Any]:
    packages = {package.package_id: package for package in registers.packages}
    gates = {gate.gate_id: gate for gate in registers.gates}
    package_order = _topological_order(packages)
    dependencies = _combined_dependencies(packages, gates)
    combined_order = _combined_topological_order(dependencies)
    durations = {
        node: (packages[node.removeprefix("package:")].duration_hours if node.startswith("package:") else 0.0)
        for node in dependencies
    }
    starts: dict[str, float] = {}
    finishes: dict[str, float] = {}
    for node in combined_order:
        start = max((finishes[dependency] for dependency in dependencies[node]), default=0.0)
        finish = _sum((start, durations[node]), f"{node} earliest finish")
        starts[node], finishes[node] = start, finish

    gate_milestones = [
        {
            "gateId": gate.gate_id,
            "name": gate.name,
            "relatedWorkPackages": list(gate.related_work_packages),
            "hypotheticalEvidenceCompleteHour": finishes[_gate_node(gate.gate_id)],
            "status": "UNRESOLVED",
            "gateAcceptancePerformed": False,
        }
        for gate in sorted(gates.values(), key=lambda item: item.gate_id)
    ]
    rows: list[dict[str, Any]] = []
    for package in package_order:
        node = _package_node(package.package_id)
        rows.append({
            "packageId": package.package_id,
            "name": package.name,
            "dependencies": list(package.dependencies),
            "durationHours": package.duration_hours,
            "autonomyClass": package.autonomy_class,
            "requiredGateIds": list(package.required_gate_ids),
            "requiredGateEvidenceCompleteHours": {
                gate_id: finishes[_gate_node(gate_id)] for gate_id in package.required_gate_ids
            },
            "earliestStartHour": starts[node],
            "earliestFinishHour": finishes[node],
        })
    duration = max(finishes.values(), default=0.0)
    successors: dict[str, list[str]] = {node: [] for node in dependencies}
    for node, predecessors in dependencies.items():
        for predecessor in predecessors:
            successors[predecessor].append(node)
    latest_start: dict[str, float] = {}
    for node in reversed(combined_order):
        latest_finish = min((latest_start[successor] for successor in successors[node]), default=duration)
        latest_start[node] = _finite(latest_finish - durations[node], f"{node} latest start")
    critical_nodes = {
        node for node in dependencies if _time_equal(latest_start[node], starts[node])
    }

    def terminal_package(node: str) -> bool:
        if not node.startswith("package:"):
            return False
        for successor in successors[node]:
            if successor.startswith("package:") or successors[successor]:
                return False
        return True

    terminals = sorted(node for node in critical_nodes if terminal_package(node))
    combined_path: list[str] = []
    if terminals:
        current = terminals[0]
        combined_path.append(current)
        while dependencies[current]:
            candidates = sorted(
                (
                    dependency for dependency in dependencies[current]
                    if dependency in critical_nodes and _time_equal(finishes[dependency], starts[current])
                ),
                key=lambda node: (not node.startswith("package:"), node),
            )
            if not candidates:
                raise ConfigError(f"cannot derive a consistent critical path at {current}")
            current = candidates[0]
            combined_path.append(current)
        combined_path.reverse()
    critical_packages = sorted(
        node.removeprefix("package:") for node in critical_nodes if node.startswith("package:")
    )
    path = [node.removeprefix("package:") for node in combined_path if node.startswith("package:")]
    counts = {name: 0 for name in ALLOWED_AUTONOMY_CLASSES}
    for package in packages.values():
        counts[package.autonomy_class] += 1
    return {
        "topologicalOrder": [package.package_id for package in package_order],
        "packages": rows,
        "gateEvidenceMilestones": gate_milestones,
        "syntheticDurationHours": duration,
        "criticalPathPackageIds": path,
        "allZeroSlackPackageIds": critical_packages,
        "autonomyClassCounts": counts,
        "convention": "Earliest-start CPM with unlimited parallel branches and zero-duration hypothetical gate-evidence nodes. Package starts satisfy ordinary and gate-evidence predecessors. No gate acceptance occurred; actual starts remain blocked. Hours are relative synthetic durations, never dates.",
    }


def calculate_energy(model: BunkerPlanInput, registers: BunkerRegisters) -> dict[str, Any]:
    packages = {package.package_id: package for package in registers.packages}
    fleet = {entry.fleet_id: entry for entry in registers.fleet}
    assumptions: list[dict[str, Any]] = []
    package_totals: dict[str, float] = {}
    fleet_totals: dict[str, float] = {}
    for assumption in model.energy_assumptions:
        if assumption.package_id not in packages:
            raise ConfigError(f"energy assumption references missing package {assumption.package_id}")
        if assumption.fleet_id not in fleet:
            raise ConfigError(f"energy assumption references missing fleet {assumption.fleet_id}")
        if assumption.package_id not in fleet[assumption.fleet_id].intended_work_packages:
            raise ConfigError(f"{assumption.fleet_id} is not registered for intended package {assumption.package_id}")
        package_totals[assumption.package_id] = _sum(
            (package_totals.get(assumption.package_id, 0.0), assumption.electric_energy_kwh),
            f"{assumption.package_id} modeled energy",
        )
        fleet_totals[assumption.fleet_id] = _sum(
            (fleet_totals.get(assumption.fleet_id, 0.0), assumption.electric_energy_kwh),
            f"{assumption.fleet_id} modeled energy",
        )
        assumptions.append({
            "packageId": assumption.package_id,
            "fleetId": assumption.fleet_id,
            "electricEnergy_kWh": assumption.electric_energy_kwh,
            "basis": assumption.basis,
            "provenance": _provenance_json(assumption.provenance),
        })
    modeled_packages = set(package_totals)
    modeled_fleet = set(fleet_totals)
    return {
        "assumptions": assumptions,
        "modeledOnlyElectricEnergy_kWh": _sum(package_totals.values(), "modeled energy total"),
        "byPackage": [
            {"packageId": package_id, "electricEnergy_kWh": package_totals.get(package_id)}
            for package_id in sorted(packages)
        ],
        "byFleet": [
            {"fleetId": fleet_id, "electricEnergy_kWh": fleet_totals[fleet_id]}
            for fleet_id in sorted(fleet_totals)
        ],
        "modeledPackageIds": sorted(modeled_packages),
        "unmodeledPackageIds": sorted(set(packages) - modeled_packages),
        "modeledFleetIds": sorted(modeled_fleet),
        "unmodeledFleetIds": sorted(set(fleet) - modeled_fleet),
        "projectEnergyEstimateAvailable": False,
        "coverageNotice": "Unmodeled packages and fleets have no energy estimate (null), not zero energy. The sum covers listed assumptions only and is not total project energy.",
        "exclusions": [
            "total project energy", "peak power", "charger sizing", "charging schedule", "cost", "tariffs",
            "calendar dates", "percent autonomous readiness", "unmodeled task or fleet energy inference",
        ],
    }


def _source_revision(value: Any) -> str:
    """Fingerprint parsed source content without depending on checkout paths or Git."""
    try:
        encoded = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ConfigError(f"cannot fingerprint construction-energy source: {exc}") from exc
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def _construction_energy_export(
    model: BunkerPlanInput, registers: BunkerRegisters, energy: dict[str, Any],
    plan_path: str = "examples/bunker/synthetic-bunker01.json",
) -> dict[str, Any]:
    if plan_path not in _ALLOWED_PLAN_PATHS:
        raise ConfigError(f"unsupported construction-energy plan source path {plan_path}")
    source_revisions = {
        "plan": _source_revision(asdict(model)),
        "work": _source_revision([asdict(package) for package in registers.packages]),
        "fleet": _source_revision([asdict(entry) for entry in registers.fleet]),
    }
    canonical_paths = {
        "plan": (plan_path, "ENERGY_ASSUMPTIONS"),
        "work": ("projects/bunker01/construction/work-breakdown.csv", "WORK_PACKAGE_REGISTER"),
        "fleet": ("projects/bunker01/construction/fleet-register.csv", "FLEET_REGISTER"),
    }
    sources = [
        {
            "sourceId": _CONSTRUCTION_ENERGY_SOURCE_IDS[key],
            "canonicalPath": canonical_paths[key][0],
            "role": canonical_paths[key][1],
            "revision": source_revisions[key],
        }
        for key in ("plan", "work", "fleet")
    ]
    package_energy = {row["packageId"]: row["electricEnergy_kWh"] for row in energy["byPackage"]}
    fleet_energy = {row["fleetId"]: row["electricEnergy_kWh"] for row in energy["byFleet"]}
    work_packages = [
        {
            "sourceId": _CONSTRUCTION_ENERGY_SOURCE_IDS["work"],
            "packageId": package.package_id,
            "estimateStatus": "MODELED_SYNTHETIC" if package_energy[package.package_id] is not None else "UNKNOWN",
            "electricEnergy_kWh": package_energy[package.package_id],
        }
        for package in sorted(registers.packages, key=lambda item: item.package_id)
    ]
    fleet = [
        {
            "sourceId": _CONSTRUCTION_ENERGY_SOURCE_IDS["fleet"],
            "fleetId": entry.fleet_id,
            "estimateStatus": "MODELED_SYNTHETIC" if entry.fleet_id in fleet_energy else "UNKNOWN",
            "electricEnergy_kWh": fleet_energy.get(entry.fleet_id),
        }
        for entry in sorted(registers.fleet, key=lambda item: item.fleet_id)
    ]
    result = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-ENERGY",
        "exportType": "SYNTHETIC_CONSTRUCTION_ENERGY_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "unitSystem": "SI",
        "energyUnit": "kWh",
        "energyScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "habitatDailyOperatingDemandIncluded": False,
        "provenance": _provenance_json(model.provenance),
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "sources": sources,
        "assumptions": [
            {"sourceId": _CONSTRUCTION_ENERGY_SOURCE_IDS["plan"], **assumption}
            for assumption in energy["assumptions"]
        ],
        "modeledOnlySubtotal_kWh": energy["modeledOnlyElectricEnergy_kWh"],
        "modeledAssumptionCount": len(energy["assumptions"]),
        "workPackages": work_packages,
        "fleet": fleet,
        "modeledWorkPackageIds": energy["modeledPackageIds"],
        "unknownWorkPackageIds": energy["unmodeledPackageIds"],
        "unknownWorkPackageCount": len(energy["unmodeledPackageIds"]),
        "modeledFleetIds": energy["modeledFleetIds"],
        "unknownFleetIds": energy["unmodeledFleetIds"],
        "unknownFleetCount": len(energy["unmodeledFleetIds"]),
        "projectEnergyEstimateAvailable": False,
        "notice": (
            "One-time synthetic construction energy only. Null marks unknown energy, not zero. "
            "The modeled subtotal is not total project energy and includes no habitat daily operating demand."
        ),
    }
    validate_construction_energy_export(result)
    return result


def construction_energy_export(
    model: BunkerPlanInput, registers: BunkerRegisters,
    plan_path: str = "examples/bunker/synthetic-bunker01.json",
) -> dict[str, Any]:
    """Export modeled one-time construction energy and every explicit unknown."""
    return _construction_energy_export(model, registers, calculate_energy(model, registers), plan_path)


def _export_id_list(value: Any, kind: str, name: str) -> list[str]:
    if not isinstance(value, list):
        raise ConfigError(f"{name} must be an array")
    result = [_identifier({"value": item}, "value", kind, name) for item in value]
    if len(set(result)) != len(result):
        raise ConfigError(f"{name} contains duplicate IDs")
    return result


def compare_schedule_dependencies(result: dict[str, Any], packages: tuple[WorkPackage, ...]) -> dict[str, Any]:
    """Compare package IDs and direct prerequisites with the local work breakdown."""
    if result.get("schemaVersion") != "1.0.0" or result.get("projectId") != PROJECT_ID:
        raise ConfigError("expected a version 1.0.0 BUNKER-01 result")
    if (result.get("syntheticPlanningOnly") is not True
            or result.get("constructionAuthorized") is not False
            or result.get("physicalValidationPerformed") is not False):
        raise ConfigError("expected a synthetic, unauthorized planning result")
    rows = _mapping(result.get("schedule"), "schedule").get("packages")
    if not isinstance(rows, list) or not rows:
        raise ConfigError("schedule.packages must be a nonempty array")
    supplied = {}
    for entry in rows:
        row = _mapping(entry, "schedule package")
        package_id = _identifier(row, "packageId", "work package", "schedule package")
        if package_id in supplied:
            raise ConfigError(f"duplicate schedule package {package_id}")
        supplied[package_id] = sorted(_export_id_list(
            row.get("dependencies"), "work package", f"{package_id}.dependencies",
        ))

    reference = {p.package_id: sorted(p.dependencies) for p in packages}
    differences = []
    for key in sorted(reference.keys() & supplied.keys()):
        required = set(reference[key])
        present = set(supplied[key])
        if present != required:
            differences.append({
                "packageId": key,
                "missingPrerequisites": sorted(required - present),
                "extraPrerequisites": sorted(present - required),
            })
    return {
        "schemaVersion": "1.0.0",
        "comparisonScope": "work package IDs and direct prerequisites",
        "referenceGraphSha256": _source_revision(reference).removeprefix("sha256:"),
        "suppliedGraphSha256": _source_revision(supplied).removeprefix("sha256:"),
        "referencePackageCount": len(reference),
        "suppliedPackageCount": len(supplied),
        "missingPackageIds": sorted(reference.keys() - supplied.keys()),
        "extraPackageIds": sorted(supplied.keys() - reference.keys()),
        "sharedPackageDifferences": differences,
        "graphMatches": supplied == reference,
    }


def validate_construction_energy_export(
    export: dict[str, Any], plan_path: str | None = None,
) -> None:
    """Fail closed on malformed coverage, provenance, totals or zeroed unknowns."""
    if plan_path is not None and plan_path not in _ALLOWED_PLAN_PATHS:
        raise ConfigError(f"unsupported construction-energy plan source path {plan_path}")
    data = _mapping(export, "construction energy export")
    required = {
        "schemaVersion", "exportId", "exportType", "projectId", "status", "unitSystem", "energyUnit",
        "energyScope", "constructionAuthorized", "physicalValidationPerformed",
        "habitatDailyOperatingDemandIncluded", "provenance", "sourceRevisionMethod", "sources",
        "assumptions", "modeledOnlySubtotal_kWh", "modeledAssumptionCount", "workPackages", "fleet",
        "modeledWorkPackageIds", "unknownWorkPackageIds", "unknownWorkPackageCount", "modeledFleetIds",
        "unknownFleetIds", "unknownFleetCount", "projectEnergyEstimateAvailable", "notice",
    }
    _keys(data, required, set(), "construction energy export")
    constants = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-ENERGY",
        "exportType": "SYNTHETIC_CONSTRUCTION_ENERGY_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "unitSystem": "SI",
        "energyUnit": "kWh",
        "energyScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"construction energy export.{key} must be {expected}")
    for key in (
        "constructionAuthorized", "physicalValidationPerformed", "habitatDailyOperatingDemandIncluded",
        "projectEnergyEstimateAvailable",
    ):
        if data[key] is not False:
            raise ConfigError(f"construction energy export.{key} must be false")
    _provenance(data["provenance"], "construction energy export.provenance")
    notice = _xml_string(data["notice"], "construction energy export.notice")
    if "not zero" not in notice or "daily operating demand" not in notice:
        raise ConfigError("construction energy export notice must retain unknown and operating-demand boundaries")

    sources = data["sources"]
    if not isinstance(sources, list) or len(sources) != 3:
        raise ConfigError("construction energy export.sources must contain three source records")
    for index, key in enumerate(("plan", "work", "fleet")):
        name = f"construction energy export.sources[{index}]"
        source = _mapping(sources[index], name)
        _keys(source, {"sourceId", "canonicalPath", "role", "revision"}, set(), name)
        expected_paths = {
            "work": ("projects/bunker01/construction/work-breakdown.csv", "WORK_PACKAGE_REGISTER"),
            "fleet": ("projects/bunker01/construction/fleet-register.csv", "FLEET_REGISTER"),
        }
        if key == "plan":
            if plan_path is not None and source["canonicalPath"] != plan_path:
                raise ConfigError(f"{name}.canonicalPath must be {plan_path} for this export variant")
            expected_path = source["canonicalPath"] if plan_path is None else plan_path
            if expected_path not in _ALLOWED_PLAN_PATHS:
                raise ConfigError(f"{name}.canonicalPath is not an allowed synthetic plan source")
            expected_role = "ENERGY_ASSUMPTIONS"
        else:
            expected_path, expected_role = expected_paths[key]
        if (source["sourceId"] != _CONSTRUCTION_ENERGY_SOURCE_IDS[key]
                or source["canonicalPath"] != expected_path or source["role"] != expected_role):
            raise ConfigError(f"{name} does not match its stable source identity")
        revision = _string(source, "revision", name)
        if not _SOURCE_REVISION_PATTERN.fullmatch(revision):
            raise ConfigError(f"{name}.revision must be a SHA-256 content fingerprint")

    assumptions = data["assumptions"]
    if not isinstance(assumptions, list):
        raise ConfigError("construction energy export.assumptions must be an array")
    package_totals: dict[str, float] = {}
    fleet_totals: dict[str, float] = {}
    pairs: set[tuple[str, str]] = set()
    for index, item in enumerate(assumptions):
        name = f"construction energy export.assumptions[{index}]"
        row = _mapping(item, name)
        _keys(row, {"sourceId", "packageId", "fleetId", "electricEnergy_kWh", "basis", "provenance"}, set(), name)
        if row["sourceId"] != _CONSTRUCTION_ENERGY_SOURCE_IDS["plan"]:
            raise ConfigError(f"{name}.sourceId must reference the synthetic plan")
        package_id = _identifier(row, "packageId", "work package", name)
        fleet_id = _identifier(row, "fleetId", "fleet", name)
        if (package_id, fleet_id) in pairs:
            raise ConfigError(f"duplicate construction energy assumption for {package_id}/{fleet_id}")
        pairs.add((package_id, fleet_id))
        value = _number(row, "electricEnergy_kWh", name, 0, strict_low=True)
        _xml_string(row["basis"], f"{name}.basis")
        _provenance(row["provenance"], f"{name}.provenance")
        package_totals[package_id] = _sum(
            (package_totals.get(package_id, 0.0), value), f"{package_id} export modeled energy",
        )
        fleet_totals[fleet_id] = _sum(
            (fleet_totals.get(fleet_id, 0.0), value), f"{fleet_id} export modeled energy",
        )

    def rows_by_id(field: str, id_key: str, kind: str, source_key: str) -> dict[str, dict[str, Any]]:
        rows = data[field]
        if not isinstance(rows, list):
            raise ConfigError(f"construction energy export.{field} must be an array")
        result: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(rows):
            name = f"construction energy export.{field}[{index}]"
            row = _mapping(item, name)
            _keys(row, {"sourceId", id_key, "estimateStatus", "electricEnergy_kWh"}, set(), name)
            if row["sourceId"] != _CONSTRUCTION_ENERGY_SOURCE_IDS[source_key]:
                raise ConfigError(f"{name}.sourceId does not match its register")
            row_id = _identifier(row, id_key, kind, name)
            if row_id in result:
                raise ConfigError(f"duplicate construction energy {kind} ID {row_id}")
            status = row["estimateStatus"]
            if not isinstance(status, str) or status not in {"MODELED_SYNTHETIC", "UNKNOWN"}:
                raise ConfigError(f"{name}.estimateStatus is unsupported")
            if status == "UNKNOWN":
                if row["electricEnergy_kWh"] is not None:
                    raise ConfigError(f"{name} unknown energy must be null, not zero or a modeled value")
            else:
                _number(row, "electricEnergy_kWh", name, 0, strict_low=True)
            result[row_id] = row
        return result

    package_rows = rows_by_id("workPackages", "packageId", "work package", "work")
    fleet_rows = rows_by_id("fleet", "fleetId", "fleet", "fleet")
    modeled_packages = sorted(row_id for row_id, row in package_rows.items() if row["estimateStatus"] == "MODELED_SYNTHETIC")
    unknown_packages = sorted(row_id for row_id, row in package_rows.items() if row["estimateStatus"] == "UNKNOWN")
    modeled_fleet = sorted(row_id for row_id, row in fleet_rows.items() if row["estimateStatus"] == "MODELED_SYNTHETIC")
    unknown_fleet = sorted(row_id for row_id, row in fleet_rows.items() if row["estimateStatus"] == "UNKNOWN")
    if modeled_packages != sorted(package_totals) or modeled_fleet != sorted(fleet_totals):
        raise ConfigError("construction energy modeled rows do not match assumption coverage")
    for row_id, total in package_totals.items():
        if package_rows[row_id]["electricEnergy_kWh"] != total:
            raise ConfigError(f"construction energy package subtotal mismatch for {row_id}")
    for row_id, total in fleet_totals.items():
        if fleet_rows[row_id]["electricEnergy_kWh"] != total:
            raise ConfigError(f"construction energy fleet subtotal mismatch for {row_id}")
    subtotal = _number(data, "modeledOnlySubtotal_kWh", "construction energy export", 0)
    expected_subtotal = _sum(package_totals.values(), "construction energy export modeled subtotal")
    # The producer totals the package view. Fleet rows were checked against their
    # own assumptions above. Re-summing those rounded groups can differ by an ulp.
    if subtotal != expected_subtotal:
        raise ConfigError("construction energy modeled subtotal does not match assumptions")

    expected_lists = {
        "modeledWorkPackageIds": (modeled_packages, "work package"),
        "unknownWorkPackageIds": (unknown_packages, "work package"),
        "modeledFleetIds": (modeled_fleet, "fleet"),
        "unknownFleetIds": (unknown_fleet, "fleet"),
    }
    for key, (expected, kind) in expected_lists.items():
        actual = _export_id_list(data[key], kind, f"construction energy export.{key}")
        if actual != expected:
            raise ConfigError(f"construction energy export.{key} does not match row coverage")
    for key, expected in (
        ("modeledAssumptionCount", len(assumptions)),
        ("unknownWorkPackageCount", len(unknown_packages)),
        ("unknownFleetCount", len(unknown_fleet)),
    ):
        if type(data[key]) is not int or data[key] != expected:
            raise ConfigError(f"construction energy export.{key} does not match row coverage")


def construction_energy_json(export: dict[str, Any]) -> str:
    validate_construction_energy_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _component_manifest_export(
    model: BunkerPlanInput, registers: BunkerRegisters, energy: dict[str, Any],
) -> dict[str, Any]:
    package_energy = {row["packageId"]: row["electricEnergy_kWh"] for row in energy["byPackage"]}
    fleet_energy = {row["fleetId"]: row["electricEnergy_kWh"] for row in energy["byFleet"]}
    components: list[dict[str, Any]] = []
    for package in sorted(registers.packages, key=lambda item: item.package_id):
        value = package_energy[package.package_id]
        components.append({
            "componentId": package.package_id,
            "kind": "work_package",
            "name": package.name,
            "revision": "r0",
            "electricEnergy_kWh": value,
            "energyUnknown": value is None,
            "provenance": _provenance_json(model.provenance),
        })
    for entry in sorted(registers.fleet, key=lambda item: item.fleet_id):
        value = fleet_energy.get(entry.fleet_id)
        components.append({
            "componentId": entry.fleet_id,
            "kind": "fleet_entry",
            "name": entry.platform_or_system,
            "revision": "r0",
            "electricEnergy_kWh": value,
            "energyUnknown": value is None,
            "provenance": _provenance_json(model.provenance),
        })
    source_revisions = {
        "plan": _source_revision(asdict(model)),
        "work": _source_revision([asdict(package) for package in registers.packages]),
        "fleet": _source_revision([asdict(entry) for entry in registers.fleet]),
    }
    canonical_paths = {
        "plan": ("examples/bunker/synthetic-bunker01.json", "ENERGY_ASSUMPTIONS"),
        "work": ("projects/bunker01/construction/work-breakdown.csv", "WORK_PACKAGE_REGISTER"),
        "fleet": ("projects/bunker01/construction/fleet-register.csv", "FLEET_REGISTER"),
    }
    result = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-COMPONENT-MANIFEST",
        "exportType": "SYNTHETIC_COMPONENT_MANIFEST_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "sourceId": "BUNKER-01-SYNTHETIC-PLAN",
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "habitatDailyOperatingDemandIncluded": False,
        "sparesStudyInput": True,
        "provenance": _provenance_json(model.provenance),
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "sources": [
            {
                "sourceId": _CONSTRUCTION_ENERGY_SOURCE_IDS[key],
                "canonicalPath": canonical_paths[key][0],
                "role": canonical_paths[key][1],
                "revision": source_revisions[key],
            }
            for key in ("plan", "work", "fleet")
        ],
        "components": components,
        "unknownEnergyIds": sorted(
            item["componentId"] for item in components if item["energyUnknown"]
        ),
        "counts": {
            "components": len(components),
            "workPackages": len(registers.packages),
            "fleetEntries": len(registers.fleet),
            "unknownEnergy": sum(1 for item in components if item["energyUnknown"]),
        },
        "notice": (
            "Synthetic component identity for a future spares study. electricEnergy_kWh is the "
            "one-time construction value and null means unknown, not zero. The register supplies "
            "no failure rates, repair times or spares quantities, and this manifest authorizes "
            "no physical work."
        ),
    }
    validate_component_manifest_export(result)
    return result


def component_manifest_export(model: BunkerPlanInput, registers: BunkerRegisters) -> dict[str, Any]:
    """Export component identity and every explicit unknown for a future spares study."""
    return _component_manifest_export(model, registers, calculate_energy(model, registers))


def validate_component_manifest_export(export: dict[str, Any]) -> None:
    """Fail closed on malformed identity, provenance, coverage or zeroed unknowns."""
    data = _mapping(export, "component manifest export")
    required = {
        "schemaVersion", "exportId", "exportType", "projectId", "status", "sourceId",
        "constructionAuthorized", "physicalValidationPerformed", "habitatDailyOperatingDemandIncluded",
        "sparesStudyInput", "provenance", "sourceRevisionMethod", "sources", "components",
        "unknownEnergyIds", "counts", "notice",
    }
    _keys(data, required, set(), "component manifest export")
    constants = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-COMPONENT-MANIFEST",
        "exportType": "SYNTHETIC_COMPONENT_MANIFEST_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "sourceId": "BUNKER-01-SYNTHETIC-PLAN",
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"component manifest export.{key} must be {expected}")
    for key in ("constructionAuthorized", "physicalValidationPerformed",
                "habitatDailyOperatingDemandIncluded"):
        if data[key] is not False:
            raise ConfigError(f"component manifest export.{key} must be false")
    if data["sparesStudyInput"] is not True:
        raise ConfigError("component manifest export.sparesStudyInput must be true")
    _provenance(data["provenance"], "component manifest export.provenance")
    notice = _xml_string(data["notice"], "component manifest export.notice")
    if "not zero" not in notice or "no failure rates" not in notice:
        raise ConfigError("component manifest export notice must retain unknown and spares boundaries")

    sources = data["sources"]
    if not isinstance(sources, list) or len(sources) != 3:
        raise ConfigError("component manifest export.sources must contain three source records")
    expected_paths = {
        "plan": ("examples/bunker/synthetic-bunker01.json", "ENERGY_ASSUMPTIONS"),
        "work": ("projects/bunker01/construction/work-breakdown.csv", "WORK_PACKAGE_REGISTER"),
        "fleet": ("projects/bunker01/construction/fleet-register.csv", "FLEET_REGISTER"),
    }
    for index, key in enumerate(("plan", "work", "fleet")):
        name = f"component manifest export.sources[{index}]"
        source = _mapping(sources[index], name)
        _keys(source, {"sourceId", "canonicalPath", "role", "revision"}, set(), name)
        expected_path, expected_role = expected_paths[key]
        if (source["sourceId"] != _CONSTRUCTION_ENERGY_SOURCE_IDS[key]
                or source["canonicalPath"] != expected_path or source["role"] != expected_role):
            raise ConfigError(f"{name} does not match its stable source identity")
        revision = _string(source, "revision", name)
        if not _SOURCE_REVISION_PATTERN.fullmatch(revision):
            raise ConfigError(f"{name}.revision must be a SHA-256 content fingerprint")

    components = data["components"]
    if not isinstance(components, list) or not components:
        raise ConfigError("component manifest export.components must be a nonempty array")
    ids: set[str] = set()
    unknown_ids: set[str] = set()
    package_count = fleet_count = 0
    for index, item in enumerate(components):
        name = f"component manifest export.components[{index}]"
        row = _mapping(item, name)
        _keys(row, {"componentId", "kind", "name", "revision", "electricEnergy_kWh",
                     "energyUnknown", "provenance"}, set(), name)
        if row["kind"] == "work_package":
            pattern_kind = "work package"
            package_count += 1
        elif row["kind"] == "fleet_entry":
            pattern_kind = "fleet"
            fleet_count += 1
        else:
            raise ConfigError(f"{name}.kind is unsupported")
        component_id = _identifier(row, "componentId", pattern_kind, name)
        if component_id in ids:
            raise ConfigError(f"duplicate component ID {component_id}")
        ids.add(component_id)
        _string(row, "name", name)
        revision = _string(row, "revision", name)
        if not re.fullmatch(r"r[0-9]+", revision):
            raise ConfigError(f"{name}.revision must be a simple r<number> revision label")
        if row["energyUnknown"] is True:
            if row["electricEnergy_kWh"] is not None:
                raise ConfigError(f"{name} unknown energy must be null, not zero or a modeled value")
            unknown_ids.add(component_id)
        elif row["energyUnknown"] is False:
            _number(row, "electricEnergy_kWh", name, 0, strict_low=True)
        else:
            raise ConfigError(f"{name}.energyUnknown must be a JSON boolean")
        _provenance(row["provenance"], f"{name}.provenance")

    declared_unknown = data["unknownEnergyIds"]
    if not isinstance(declared_unknown, list):
        raise ConfigError("component manifest export.unknownEnergyIds must be an array")
    checked: list[str] = []
    for index, item in enumerate(declared_unknown):
        if not isinstance(item, str):
            raise ConfigError(f"component manifest export.unknownEnergyIds[{index}] must be a string")
        if not (_ID_PATTERNS["work package"].fullmatch(item)
                or _ID_PATTERNS["fleet"].fullmatch(item)):
            raise ConfigError(f"component manifest export.unknownEnergyIds[{index}] has an unsupported ID")
        checked.append(item)
    if len(set(checked)) != len(checked) or checked != sorted(checked):
        raise ConfigError("component manifest export.unknownEnergyIds must be unique and sorted")
    if checked != sorted(unknown_ids):
        raise ConfigError("component manifest export.unknownEnergyIds does not match component coverage")

    counts = _mapping(data["counts"], "component manifest export.counts")
    _keys(counts, {"components", "workPackages", "fleetEntries", "unknownEnergy"}, set(),
          "component manifest export.counts")
    for key, expected in (("components", len(components)), ("workPackages", package_count),
                         ("fleetEntries", fleet_count), ("unknownEnergy", len(unknown_ids))):
        if type(counts[key]) is not int or counts[key] != expected:
            raise ConfigError(f"component manifest export.counts.{key} does not match components")


def component_manifest_json(export: dict[str, Any]) -> str:
    validate_component_manifest_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"



def _quantity_inputs_json(model: BunkerPlanInput) -> dict[str, Any]:
    """Retain only the existing synthetic quantity inputs and their provenance."""
    geometry = model.geometry
    return {
        "geometry": {
            "internalLength_m": geometry.internal_length_m,
            "internalWidth_m": geometry.internal_width_m,
            "internalHeight_m": geometry.internal_height_m,
            "wallThickness_m": geometry.wall_thickness_m,
            "floorThickness_m": geometry.floor_thickness_m,
            "roofThickness_m": geometry.roof_thickness_m,
            "workingSpace_m": geometry.working_space_m,
            "drainageLayer_m": geometry.drainage_layer_m,
            "roofCover_m": geometry.roof_cover_m,
            "provenance": _provenance_json(geometry.provenance),
        },
        "soilModel": {
            "looseBulkingFactor": model.soil.loose_bulking_factor,
            "compactedToInSituRatio": model.soil.compacted_to_in_situ_ratio,
            "provenance": _provenance_json(model.soil.provenance),
        },
        "wasteModel": {
            "concreteWasteFraction": model.waste.concrete_waste_fraction,
            "waterproofingWasteFraction": model.waste.waterproofing_waste_fraction,
            "provenance": _provenance_json(model.waste.provenance),
        },
    }


def construction_resource_export(
    model: BunkerPlanInput, registers: BunkerRegisters,
) -> dict[str, Any]:
    """Bind exact construction quantities and energy to one parsed-plan revision."""
    if not registers.gates or any(gate.status != "UNRESOLVED" for gate in registers.gates):
        raise ConfigError("every BUNKER-01 human gate must remain unresolved")
    quantities = calculate_quantities(model)
    energy = construction_energy_export(model, registers)
    sources = [dict(source) for source in energy["sources"]]
    plan_revision = sources[0]["revision"]
    result = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-RESOURCES",
        "exportType": "SYNTHETIC_CONSTRUCTION_RESOURCE_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "resourceScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "unitSystem": "SI",
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "habitatDailyOperatingDemandIncluded": False,
        "readinessStatus": READINESS_STATUS_ID,
        "unresolvedGateIds": sorted(gate.gate_id for gate in registers.gates),
        "provenance": _provenance_json(model.provenance),
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "planRevision": plan_revision,
        "sources": sources,
        "quantityInputs": _quantity_inputs_json(model),
        "quantities": quantities,
        "constructionEnergy": energy,
        "notice": (
            "Synthetic one-time construction quantities and energy only. Unknown energy remains null, "
            "not zero. No site/location, water, price, maintenance, or habitat operating-load values "
            "are included; habitat daily operating demand is excluded. Construction remains blocked "
            "and no physical work is authorized."
        ),
    }
    validate_construction_resource_export(result)
    return result


def validate_construction_resource_export(export: dict[str, Any]) -> None:
    """Recompute quantities and reconcile the nested energy export and plan binding."""
    data = _mapping(export, "construction resource export")
    required = {
        "schemaVersion", "exportId", "exportType", "projectId", "status", "resourceScope",
        "unitSystem", "constructionAuthorized", "physicalValidationPerformed",
        "habitatDailyOperatingDemandIncluded", "readinessStatus", "unresolvedGateIds",
        "provenance", "sourceRevisionMethod", "planRevision", "sources", "quantityInputs",
        "quantities", "constructionEnergy", "notice",
    }
    _keys(data, required, set(), "construction resource export")
    constants = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-RESOURCES",
        "exportType": "SYNTHETIC_CONSTRUCTION_RESOURCE_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "resourceScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "unitSystem": "SI",
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "readinessStatus": READINESS_STATUS_ID,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"construction resource export.{key} must be {expected}")
    for key in (
        "constructionAuthorized", "physicalValidationPerformed", "habitatDailyOperatingDemandIncluded",
    ):
        if data[key] is not False:
            raise ConfigError(f"construction resource export.{key} must be false")
    provenance = _provenance(data["provenance"], "construction resource export.provenance")
    notice = _xml_string(data["notice"], "construction resource export.notice")
    if ("one-time construction" not in notice or "not zero" not in notice
            or "daily operating demand" not in notice or "Construction remains blocked" not in notice):
        raise ConfigError("construction resource export notice must retain scope and blocking boundaries")
    gate_ids = _export_id_list(
        data["unresolvedGateIds"], "quality gate", "construction resource export.unresolvedGateIds",
    )
    if not gate_ids or gate_ids != sorted(gate_ids):
        raise ConfigError("construction resource export.unresolvedGateIds must be nonempty and sorted")
    plan_revision = _string(data, "planRevision", "construction resource export")
    if not _SOURCE_REVISION_PATTERN.fullmatch(plan_revision):
        raise ConfigError("construction resource export.planRevision must be a SHA-256 content fingerprint")

    energy = _mapping(data["constructionEnergy"], "construction resource export.constructionEnergy")
    validate_construction_energy_export(energy, _SINGLE_LEVEL_PLAN_PATH)
    if data["sources"] != energy["sources"]:
        raise ConfigError("construction resource export sources must exactly match constructionEnergy sources")
    if energy["sources"][0]["revision"] != plan_revision:
        raise ConfigError("construction resource export planRevision does not bind constructionEnergy")
    if energy["provenance"] != data["provenance"]:
        raise ConfigError("construction resource export provenance does not match constructionEnergy")

    quantity_inputs = _mapping(data["quantityInputs"], "construction resource export.quantityInputs")
    _keys(quantity_inputs, {"geometry", "soilModel", "wasteModel"}, set(),
          "construction resource export.quantityInputs")
    # Reuse the strict canonical input loader without admitting any new input domain.
    quantity_model = parse_bunker_input({
        "spdxLicenseIdentifier": "CC-BY-SA-4.0",
        "schemaVersion": "1.0.0",
        "projectId": PROJECT_ID,
        "planStatus": "SYNTHETIC_UNREVIEWED",
        "unitSystem": "SI",
        "siteKnown": False,
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "syntheticNotice": notice,
        "provenance": data["provenance"],
        "geometry": quantity_inputs["geometry"],
        "soilModel": quantity_inputs["soilModel"],
        "wasteModel": quantity_inputs["wasteModel"],
        "energyAssumptions": [],
    })
    if quantity_model.provenance != provenance:
        raise ConfigError("construction resource export quantity provenance mismatch")
    expected_quantities = calculate_quantities(quantity_model)
    if _source_revision(data["quantities"]) != _source_revision(expected_quantities):
        raise ConfigError("construction resource export quantities do not match recomputed inputs")


def construction_resource_json(export: dict[str, Any]) -> str:
    validate_construction_resource_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _vertical_transport_export(multilevel: MultilevelModel) -> dict[str, Any]:
    transport = multilevel.vertical_transport
    if transport.electric_energy_per_level_kwh is None:
        per_level = None
        total = None
        status = "UNKNOWN"
    else:
        per_level = transport.electric_energy_per_level_kwh
        total = _product(per_level, float(multilevel.level_count), "vertical transport total")
        status = "MODELED_SYNTHETIC"
    return {
        "energyScope": "VERTICAL_TRANSPORT_ONLY",
        "energyUnit": "kWh",
        "liftServedLevels": multilevel.level_count,
        "modeledElectricEnergyPerLevel_kWh": per_level,
        "modeledOnlyTotal_kWh": total,
        "estimateStatus": status,
        "includedInConstructionEnergySubtotal": False,
        "basis": transport.basis,
        "provenance": _provenance_json(transport.provenance),
        "notice": (
            "Separate synthetic vertical-transport allowance only. Null means unknown, not zero; "
            "this value is excluded from the constructionEnergy package/fleet subtotal and is not "
            "total project energy."
        ),
    }


def _multilevel_quantity_inputs_json(
    model: BunkerPlanInput, multilevel: MultilevelModel,
) -> dict[str, Any]:
    base = _quantity_inputs_json(model)
    shaft = multilevel.lift_shaft
    stair = multilevel.egress_stair
    transport = multilevel.vertical_transport
    return {
        "geometry": base["geometry"],
        "soilModel": base["soilModel"],
        "wasteModel": base["wasteModel"],
        "multilevel": {
            "levelCount": multilevel.level_count,
            "liftShaft": {
                "internalLength_m": shaft.internal_length_m,
                "internalWidth_m": shaft.internal_width_m,
                "wallThickness_m": shaft.wall_thickness_m,
                "provenance": _provenance_json(shaft.provenance),
            },
            "egressStair": {
                "clearWidth_m": stair.clear_width_m,
                "horizontalRunPerFlight_m": stair.horizontal_run_per_flight_m,
                "waistThickness_m": stair.waist_thickness_m,
                "landingArea_m2": stair.landing_area_m2,
                "landingThickness_m": stair.landing_thickness_m,
                "provenance": _provenance_json(stair.provenance),
            },
            "verticalTransport": {
                "electricEnergyPerLevel_kWh": transport.electric_energy_per_level_kwh,
                "basis": transport.basis,
                "provenance": _provenance_json(transport.provenance),
            },
            "provenance": _provenance_json(multilevel.provenance),
        },
    }


def multilevel_construction_resource_export(
    model: BunkerPlanInput, multilevel: MultilevelModel, registers: BunkerRegisters,
) -> dict[str, Any]:
    """Export synthetic stacked-level quantities and a separate vertical-transport bound."""
    if not registers.gates or any(gate.status != "UNRESOLVED" for gate in registers.gates):
        raise ConfigError("every BUNKER-01 human gate must remain unresolved")
    quantities = calculate_multilevel_quantities(model, multilevel)
    energy = construction_energy_export(
        model, registers, plan_path="examples/bunker/synthetic-bunker01-multilevel.json",
    )
    sources = [dict(source) for source in energy["sources"]]
    sources.append({
        "sourceId": "BUNKER-01-MULTILEVEL-DECLARATION",
        "canonicalPath": "examples/bunker/synthetic-bunker01-multilevel.json",
        "role": "MULTILEVEL_DECLARATION",
        "revision": _source_revision(asdict(multilevel)),
    })
    plan_revision = sources[0]["revision"]
    result = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL",
        "exportType": "SYNTHETIC_MULTILEVEL_CONSTRUCTION_RESOURCE_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "resourceScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "unitSystem": "SI",
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "habitatDailyOperatingDemandIncluded": False,
        "habitable": False,
        "nonHabitable": True,
        "constructionBlocked": True,
        "readinessStatus": READINESS_STATUS_ID,
        "levelCount": multilevel.level_count,
        "unresolvedGateIds": sorted(gate.gate_id for gate in registers.gates),
        "provenance": _provenance_json(model.provenance),
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "planRevision": plan_revision,
        "sources": sources,
        "quantityInputs": _multilevel_quantity_inputs_json(model, multilevel),
        "quantities": quantities,
        "constructionEnergy": energy,
        "verticalTransportEnergy": _vertical_transport_export(multilevel),
        "notice": (
            "Synthetic multi-level construction quantities and a separate vertical-transport allowance only. "
            "Unknown energy remains null, not zero. The concept is non-habitable. Construction remains blocked; "
            "no site/location, water, price, maintenance, or habitat operating-load values are included; "
            "habitat daily operating demand is excluded and no physical work is authorized."
        ),
    }
    validate_multilevel_construction_resource_export(result)
    return result


def validate_multilevel_construction_resource_export(export: dict[str, Any]) -> None:
    """Recompute stacked quantities, circulation and vertical transport; fail closed."""
    data = _mapping(export, "multilevel construction resource export")
    required = {
        "schemaVersion", "exportId", "exportType", "projectId", "status", "resourceScope",
        "unitSystem", "constructionAuthorized", "physicalValidationPerformed",
        "habitatDailyOperatingDemandIncluded", "habitable", "nonHabitable", "constructionBlocked",
        "readinessStatus", "levelCount", "unresolvedGateIds", "provenance", "sourceRevisionMethod",
        "planRevision",
        "sources", "quantityInputs", "quantities", "constructionEnergy", "verticalTransportEnergy",
        "notice",
    }
    _keys(data, required, set(), "multilevel construction resource export")
    constants = {
        "schemaVersion": "1.0.0",
        "exportId": "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL",
        "exportType": "SYNTHETIC_MULTILEVEL_CONSTRUCTION_RESOURCE_EXPORT",
        "projectId": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "resourceScope": "ONE_TIME_CONSTRUCTION_ONLY",
        "unitSystem": "SI",
        "sourceRevisionMethod": _SOURCE_REVISION_METHOD,
        "readinessStatus": READINESS_STATUS_ID,
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"multilevel construction resource export.{key} must be {expected}")
    for key in (
        "constructionAuthorized", "physicalValidationPerformed", "habitatDailyOperatingDemandIncluded",
        "habitable",
    ):
        if data[key] is not False:
            raise ConfigError(f"multilevel construction resource export.{key} must be false")
    if data["nonHabitable"] is not True:
        raise ConfigError("multilevel construction resource export.nonHabitable must be true")
    if data["constructionBlocked"] is not True:
        raise ConfigError("multilevel construction resource export.constructionBlocked must be true")
    level_count = _positive_integer(
        data["levelCount"], "multilevel construction resource export.levelCount", 2, 100,
    )
    provenance = _provenance(data["provenance"], "multilevel construction resource export.provenance")
    notice = _xml_string(data["notice"], "multilevel construction resource export.notice")
    if ("multi-level" not in notice or "not zero" not in notice or "non-habitable" not in notice
            or "daily operating demand" not in notice or "Construction remains blocked" not in notice):
        raise ConfigError("multilevel construction resource export notice must retain scope and blocking boundaries")
    gate_ids = _export_id_list(
        data["unresolvedGateIds"], "quality gate",
        "multilevel construction resource export.unresolvedGateIds",
    )
    if not gate_ids or gate_ids != sorted(gate_ids):
        raise ConfigError("multilevel construction resource export.unresolvedGateIds must be nonempty and sorted")
    plan_revision = _string(data, "planRevision", "multilevel construction resource export")
    if not _SOURCE_REVISION_PATTERN.fullmatch(plan_revision):
        raise ConfigError("multilevel construction resource export.planRevision must be a SHA-256 content fingerprint")

    energy = _mapping(
        data["constructionEnergy"], "multilevel construction resource export.constructionEnergy",
    )
    validate_construction_energy_export(energy, _MULTILEVEL_PLAN_PATH)
    sources = data["sources"]
    if not isinstance(sources, list) or len(sources) != 4:
        raise ConfigError("multilevel construction resource export.sources must contain four source records")
    for index in range(3):
        if sources[index] != energy["sources"][index]:
            raise ConfigError("multilevel construction resource export sources must begin with the energy sources")
    declaration = _mapping(sources[3], "multilevel construction resource export.sources[3]")
    _keys(declaration, {"sourceId", "canonicalPath", "role", "revision"}, set(),
          "multilevel construction resource export.sources[3]")
    if (declaration["sourceId"] != "BUNKER-01-MULTILEVEL-DECLARATION"
            or declaration["canonicalPath"] != "examples/bunker/synthetic-bunker01-multilevel.json"
            or declaration["role"] != "MULTILEVEL_DECLARATION"):
        raise ConfigError("multilevel construction resource export.sources[3] does not match its stable identity")
    revision = _string(declaration, "revision", "multilevel construction resource export.sources[3]")
    if not _SOURCE_REVISION_PATTERN.fullmatch(revision):
        raise ConfigError("multilevel construction resource export.sources[3].revision must be a SHA-256 fingerprint")
    if energy["sources"][0]["revision"] != plan_revision:
        raise ConfigError("multilevel construction resource export planRevision does not bind constructionEnergy")
    if energy["provenance"] != data["provenance"]:
        raise ConfigError("multilevel construction resource export provenance does not match constructionEnergy")

    quantity_inputs = _mapping(
        data["quantityInputs"], "multilevel construction resource export.quantityInputs",
    )
    _keys(quantity_inputs, {"geometry", "soilModel", "wasteModel", "multilevel"}, set(),
          "multilevel construction resource export.quantityInputs")
    quantity_model = parse_bunker_input({
        "spdxLicenseIdentifier": "CC-BY-SA-4.0",
        "schemaVersion": "1.0.0",
        "projectId": PROJECT_ID,
        "planStatus": "SYNTHETIC_UNREVIEWED",
        "unitSystem": "SI",
        "siteKnown": False,
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "syntheticNotice": notice,
        "provenance": data["provenance"],
        "geometry": quantity_inputs["geometry"],
        "soilModel": quantity_inputs["soilModel"],
        "wasteModel": quantity_inputs["wasteModel"],
        "energyAssumptions": [],
    })
    if quantity_model.provenance != provenance:
        raise ConfigError("multilevel construction resource export quantity provenance mismatch")
    multilevel = _parse_multilevel_model(quantity_inputs["multilevel"], quantity_model.geometry)
    if multilevel.level_count != level_count:
        raise ConfigError("multilevel construction resource export levelCount does not match quantity inputs")
    if revision != _source_revision(asdict(multilevel)):
        raise ConfigError("multilevel construction resource export declaration revision does not match inputs")
    expected_quantities = calculate_multilevel_quantities(quantity_model, multilevel)
    if _source_revision(data["quantities"]) != _source_revision(expected_quantities):
        raise ConfigError("multilevel construction resource export quantities do not match recomputed inputs")
    expected_transport = _vertical_transport_export(multilevel)
    if _source_revision(data["verticalTransportEnergy"]) != _source_revision(expected_transport):
        raise ConfigError("multilevel construction resource export vertical transport does not match inputs")


def multilevel_construction_resource_json(export: dict[str, Any]) -> str:
    validate_multilevel_construction_resource_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _sha256_file_hex(path: str | Path) -> str:
    source = Path(path)
    try:
        payload = source.read_bytes()
    except OSError as exc:
        raise ConfigError(f"cannot read {source} for SHA-256 pin: {exc}") from exc
    return hashlib.sha256(payload).hexdigest()


def gate_evidence_ledger_export(
    registers: BunkerRegisters,
    quality_gates_path: str | Path,
) -> dict[str, Any]:
    """Project quality-gates.csv into a read-only ledger; every gate stays UNRESOLVED.

    The ledger restates each gate's required evidence, related work packages and
    acceptance authority, adds explicit acceptance_performed:false and
    construction_authorized:false rows, and pins the source CSV by SHA-256. It
    asserts no evidence completion or gate acceptance. A gate that claims
    resolution, or a related work package absent from the register, fails closed.
    """
    gates = sorted(registers.gates, key=lambda gate: gate.gate_id)
    if not gates:
        raise ConfigError("gate-evidence ledger requires at least one BG-* human gate")
    for gate in gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(
                f"quality gate {gate.gate_id} must remain UNRESOLVED; the gate-evidence ledger "
                "refuses to record a claimed resolution"
            )
    package_ids = {package.package_id for package in registers.packages}
    for gate in gates:
        missing = set(gate.related_work_packages) - package_ids
        if missing:
            raise ConfigError(
                f"{gate.gate_id} references work packages absent from the work-breakdown register: "
                f"{', '.join(sorted(missing))}"
            )
    gate_rows = [
        {
            "gate_id": gate.gate_id,
            "name": gate.name,
            "required_evidence": gate.required_evidence,
            "acceptance_authority": gate.acceptance_authority,
            "related_work_package_ids": list(gate.related_work_packages),
            "status": "UNRESOLVED",
            "acceptance_performed": False,
            "construction_authorized": False,
            "decision_date": None,
            "reviewer": None,
            "signature": None,
            "evidence_reference": None,
        }
        for gate in gates
    ]
    result = {
        "schema": GATE_EVIDENCE_LEDGER_SCHEMA,
        "schema_version": "1.0.0",
        "export_id": GATE_EVIDENCE_LEDGER_EXPORT_ID,
        "project_id": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
        "source_csv_pin": {
            "canonical_path": _GATE_LEDGER_CANONICAL_PATH,
            "sha256": _sha256_file_hex(quality_gates_path),
            "row_count": len(gates),
        },
        "construction_authorized": False,
        "physical_validation_performed": False,
        "acceptance_performed": False,
        "human_gates_total": len(gates),
        "human_gates_resolved": 0,
        "all_human_gates_unresolved": True,
        "unresolved_human_gate_ids": [gate.gate_id for gate in gates],
        "gates": gate_rows,
        "notice": (
            "Read-only synthetic gate-evidence ledger projection of quality-gates.csv. Every BG-* gate "
            "remains UNRESOLVED with acceptance_performed=false and construction_authorized=false. "
            "No evidence completion, human acceptance, physical validation, or construction is asserted."
        ),
    }
    validate_gate_evidence_ledger_export(result)
    return result


def validate_gate_evidence_ledger_export(export: dict[str, Any]) -> None:
    """Fail closed on a tampered ledger or any claimed gate resolution."""
    data = _mapping(export, "gate evidence ledger export")
    required = {
        "schema",
        "schema_version",
        "export_id",
        "project_id",
        "status",
        "source_csv_pin",
        "construction_authorized",
        "physical_validation_performed",
        "acceptance_performed",
        "human_gates_total",
        "human_gates_resolved",
        "all_human_gates_unresolved",
        "unresolved_human_gate_ids",
        "gates",
        "notice",
    }
    _keys(data, required, set(), "gate evidence ledger export")
    constants = {
        "schema": GATE_EVIDENCE_LEDGER_SCHEMA,
        "schema_version": "1.0.0",
        "export_id": GATE_EVIDENCE_LEDGER_EXPORT_ID,
        "project_id": PROJECT_ID,
        "status": "SYNTHETIC_UNREVIEWED",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"gate evidence ledger export.{key} must be {expected}")
    for key in ("construction_authorized", "physical_validation_performed", "acceptance_performed"):
        if data[key] is not False:
            raise ConfigError(f"gate evidence ledger export.{key} must be false")
    if data["human_gates_resolved"] != 0 or data["all_human_gates_unresolved"] is not True:
        raise ConfigError("gate evidence ledger export must keep all human gates unresolved")
    pin = _mapping(data["source_csv_pin"], "gate evidence ledger export.source_csv_pin")
    _keys(pin, {"canonical_path", "sha256", "row_count"}, set(), "gate evidence ledger export.source_csv_pin")
    if pin["canonical_path"] != _GATE_LEDGER_CANONICAL_PATH:
        raise ConfigError(f"source_csv_pin.canonical_path must be {_GATE_LEDGER_CANONICAL_PATH}")
    digest = _string(pin, "sha256", "source_csv_pin")
    if not _SHA256_HEX_PATTERN.fullmatch(digest):
        raise ConfigError("source_csv_pin.sha256 must be a 64-char lowercase hex digest")
    if type(pin["row_count"]) is not int or pin["row_count"] <= 0:
        raise ConfigError("source_csv_pin.row_count must be a positive integer")
    rows = data["gates"]
    if not isinstance(rows, list) or not rows:
        raise ConfigError("gate evidence ledger export.gates must be a non-empty array")
    if data["human_gates_total"] != len(rows):
        raise ConfigError("gate evidence ledger export.human_gates_total does not match its rows")
    expected_ids = [f"BG-{number:03d}" for number in range(1, 16)]
    if len(rows) != len(expected_ids) or data["unresolved_human_gate_ids"] != expected_ids:
        raise ConfigError("gate evidence ledger export must list BG-001 through BG-015 as unresolved")
    for index, item in enumerate(rows):
        name = f"gate evidence ledger export.gates[{index}]"
        row = _mapping(item, name)
        _keys(
            row,
            {
                "gate_id",
                "name",
                "required_evidence",
                "acceptance_authority",
                "related_work_package_ids",
                "status",
                "acceptance_performed",
                "construction_authorized",
                "decision_date",
                "reviewer",
                "signature",
                "evidence_reference",
            },
            set(),
            name,
        )
        if row["gate_id"] != expected_ids[index]:
            raise ConfigError(f"{name}.gate_id must be {expected_ids[index]}")
        if row["status"] != "UNRESOLVED":
            raise ConfigError(f"{name} must remain UNRESOLVED")
        if row["acceptance_performed"] is not False or row["construction_authorized"] is not False:
            raise ConfigError(f"{name} must keep acceptance_performed=false and construction_authorized=false")
        for key in ("decision_date", "reviewer", "signature", "evidence_reference"):
            if row[key] is not None:
                raise ConfigError(f"{name}.{key} must remain null while the gate is unresolved")
        _xml_string(row["name"], f"{name}.name")
        _xml_string(row["required_evidence"], f"{name}.required_evidence")
        _xml_string(row["acceptance_authority"], f"{name}.acceptance_authority")
        related = row["related_work_package_ids"]
        if not isinstance(related, list) or not related:
            raise ConfigError(f"{name}.related_work_package_ids must be a non-empty array")
        for package_id in related:
            if not isinstance(package_id, str) or not _ID_PATTERNS["work package"].fullmatch(package_id):
                raise ConfigError(f"{name}.related_work_package_ids contains invalid ID {package_id!r}")
        if len(set(related)) != len(related):
            raise ConfigError(f"{name}.related_work_package_ids contains duplicate IDs")
    _xml_string(data["notice"], "gate evidence ledger export.notice")


def gate_evidence_ledger_json(export: dict[str, Any]) -> str:
    validate_gate_evidence_ledger_export(export)
    return json.dumps(export, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _evidence_handoff(registers: BunkerRegisters) -> dict[str, Any]:
    """Reference canonical IDs without turning synthetic evidence into acceptance."""
    return {
        "schemaVersion": "1.0.0",
        "exportType": "SYNTHETIC_EVIDENCE_HANDOFF",
        "status": "SYNTHETIC_UNREVIEWED",
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "humanAcceptancePerformed": False,
        "canonicalRegisters": {
            "workBreakdown": "projects/bunker01/construction/work-breakdown.csv",
            "qualityGates": "projects/bunker01/construction/quality-gates.csv",
        },
        "workPackages": [
            {
                "packageId": package.package_id,
                "requiredGateIds": list(package.required_gate_ids),
                "evidenceStatus": package.evidence_status,
            }
            for package in registers.packages
        ],
        "qualityGates": [
            {"gateId": gate.gate_id, "status": gate.status}
            for gate in registers.gates
        ],
        "notice": "Canonical CSV registers remain authoritative. Synthetic evidence references are separate from human acceptance; no evidence completion or gate acceptance is asserted.",
    }


def plan_bunker(model: BunkerPlanInput, registers: BunkerRegisters, site: SiteStatus) -> dict[str, Any]:
    """Return a blocked synthetic plan regardless of any input authorization flag."""
    if site.site_known or site.construction_authorized or site.physical_validation_performed:
        raise ConfigError("BUNKER-01 site status cannot authorize or claim physical validation")
    unresolved = tuple(sorted(gate.gate_id for gate in registers.gates if gate.status == "UNRESOLVED"))
    if len(unresolved) != len(registers.gates) or not unresolved:
        raise ConfigError("every BUNKER-01 human gate must remain unresolved")
    schedule = calculate_schedule(registers)
    energy = calculate_energy(model, registers)
    construction_energy = _construction_energy_export(model, registers, energy)
    package_energy = {row["packageId"]: row["electricEnergy_kWh"] for row in energy["byPackage"]}
    for package in schedule["packages"]:
        package["modeledElectricEnergy_kWh"] = package_energy[package["packageId"]]
    return {
        "schemaVersion": "1.0.0",
        "projectId": PROJECT_ID,
        "scope": "CIVILIAN_NON_HABITABLE_UTILITY_ENCLOSURE",
        "siteKnown": False,
        "constructionAuthorized": False,
        "physicalValidationPerformed": False,
        "readinessStatus": READINESS_STATUS_ID,
        "unresolvedGateIds": list(unresolved),
        "syntheticPlanningOnly": True,
        "planningNotice": "Schedule and energy are synthetic planning only. No construction, excavation, entry, occupancy, procurement, physical autonomy, or real-machine control is authorized.",
        "syntheticNotice": model.synthetic_notice,
        "provenance": _provenance_json(model.provenance),
        "evidenceHandoff": _evidence_handoff(registers),
        "quantityConventions": {
            "units": "SI: metres, square metres, cubic metres, hours and kWh",
            "concrete": "Gross geometric volumes only; no entrance, vent or other opening deductions and no reinforcement estimate. Waste-adjusted concrete is theoretical, never an order quantity.",
            "backfill": "Geometric nominal compacted volume = excavation - enclosure displacement - gross drainage; not a compaction specification.",
            "soil": "Loose spoil = excavation * loose bulking. In-situ required = nominal backfill / compacted-to-in-situ ratio. Signed excess = excavation - required; loose excess = max(0, excess) * bulking. Negative excess is a mathematical deficit only; no borrow/haul decision is made.",
            "waterproofing": "Roof footprint + full external vertical sides over total structure height; underside excluded and openings not deducted.",
        },
        "quantities": calculate_quantities(model),
        "schedule": schedule,
        "energy": energy,
        "constructionEnergy": construction_energy,
        "exclusions": [
            "structural or reinforcement design", "excavation protective-system or work plan", "safe shelter or occupancy approval",
            "procurement or order quantities", "permit package", "real site data or prices", "supplier selection",
            "physical readiness or autonomous construction capability demonstration", "real-machine control",
        ],
    }


def bunker_result_json(result: dict[str, Any]) -> str:
    if "constructionEnergy" in result:
        validate_construction_energy_export(result["constructionEnergy"])
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def _svg_number(value: float) -> str:
    if isinstance(value, bool) or not math.isfinite(value):
        raise ConfigError("SVG coordinate must be finite")
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text or "0"


def _svg_hour(value: float) -> str:
    if isinstance(value, bool) or not math.isfinite(value):
        raise ConfigError("SVG hour must be finite")
    return format(value, ".12g")


def schedule_svg(result: dict[str, Any]) -> str:
    """Render a deterministic, self-contained relative-hour Gantt/dependency view."""
    schedule = result["schedule"]
    packages = schedule["packages"]
    duration = schedule["syntheticDurationHours"]
    name_wrap = 44
    labels = {
        package["packageId"]: (
            f'{package["packageId"]} | {package["autonomyClass"]} | '
            f'{_svg_hour(package["durationHours"])} h'
        )
        for package in packages
    }
    wrapped_names = {
        package["packageId"]: textwrap.wrap(
            package["name"], width=name_wrap, break_long_words=True, break_on_hyphens=False
        ) or [""]
        for package in packages
    }
    label_column_width = max((len(label) for label in labels.values()), default=40) * 8 + 30
    name_x = 25 + label_column_width
    name_column_width = name_wrap * 7 + 25
    left = name_x + name_column_width + 30
    timeline_width = 1000
    width = max(1600, left + timeline_width + 130)
    top = 190
    row_heights = {
        package["packageId"]: max(36, len(wrapped_names[package["packageId"]]) * 13 + 16)
        for package in packages
    }
    height = top + sum(row_heights.values()) + 70
    scale = timeline_width / duration if duration > 0 else 0.0

    def x(hour: float) -> float:
        return left + hour * scale

    positions: dict[str, tuple[float, WorkPackage | dict[str, Any]]] = {}
    y = float(top)
    for package in packages:
        row_height = row_heights[package["packageId"]]
        positions[package["packageId"]] = (y + row_height / 2, package)
        y += row_height
    gate_milestones = {gate["gateId"]: gate for gate in schedule["gateEvidenceMilestones"]}
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">BUNKER-01 synthetic schedule — construction blocked</title>',
        '<desc id="desc">Relative-hour package and hypothetical gate-evidence dependencies. No gate acceptance occurred. All gates are unresolved and all actual starts remain blocked. No dates, locations, physical readiness, or authorization.</desc>',
        '<style>text{font-family:monospace;fill:#16202a}.title{font-size:25px;font-weight:bold;fill:#9b1c1c}.sub{font-size:15px}.label{font-size:12px}.small{font-size:10px}.bar{stroke:#16202a;stroke-width:1}.dep{stroke:#6b7280;stroke-width:1;fill:none}.gatedep{stroke:#9333ea;stroke-width:1;stroke-dasharray:4 3;fill:none}.grid{stroke:#d1d5db;stroke-width:1}</style>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<rect data-role="banner" x="15" y="15" width="{width - 30}" height="96" fill="#fee2e2" stroke="#9b1c1c" stroke-width="3"/>',
        '<text class="title" x="35" y="45">SYNTHETIC PLAN — CONSTRUCTION BLOCKED</text>',
        '<text class="sub" x="35" y="70">BUNKER-01 | ALL HUMAN GATES UNRESOLVED | NO PHYSICAL VALIDATION | NO DATES OR LOCATIONS</text>',
        '<text class="sub" x="35" y="94">Gate evidence is hypothetical timing only; acceptance not performed; every actual start remains blocked.</text>',
        '<text class="sub" x="25" y="140">Work package / autonomy class / duration h</text>',
        f'<text class="sub" x="{name_x}" y="140">Wrapped package name</text>',
        f'<text data-role="timeline-heading" class="sub" x="{left}" y="140">Earliest relative hours</text>',
        f'<text class="small" x="{left}" y="157">Unlimited parallel branches; synthetic only</text>',
    ]
    tick_count = 5
    for index in range(tick_count + 1):
        hour = duration * (index / tick_count)
        xpos = x(hour)
        lines.append(f'<line data-role="timeline-grid" class="grid" x1="{_svg_number(xpos)}" y1="174" x2="{_svg_number(xpos)}" y2="{height - 45}"/>')
        lines.append(f'<text class="small" x="{_svg_number(xpos)}" y="168" text-anchor="middle">{html.escape(_svg_hour(hour))}</text>')
    for package in packages:
        center, _ = positions[package["packageId"]]
        for dependency in package["dependencies"]:
            if dependency not in positions:
                continue
            dependency_y, predecessor = positions[dependency]
            start_x = x(package["earliestStartHour"])
            end_x = x(predecessor["earliestFinishHour"])
            lines.append(
                f'<path class="dep" d="M {_svg_number(end_x)} {_svg_number(dependency_y)} L {_svg_number(start_x)} {_svg_number(dependency_y)} L {_svg_number(start_x)} {_svg_number(center)}"/>'
            )
        for gate_id in package["requiredGateIds"]:
            gate = gate_milestones[gate_id]
            producer_id = gate["relatedWorkPackages"][-1]
            producer_y = positions[producer_id][0]
            gate_x = x(gate["hypotheticalEvidenceCompleteHour"])
            start_x = x(package["earliestStartHour"])
            lines.append(
                f'<path class="gatedep" d="M {_svg_number(gate_x)} {_svg_number(producer_y)} L {_svg_number(start_x)} {_svg_number(producer_y)} L {_svg_number(start_x)} {_svg_number(center)}"/>'
            )
    colors = {
        "human_gate": "#dc2626",
        "specialist": "#60a5fa",
        "future_supervised_autonomy": "#f59e0b",
        "simulation_candidate": "#34d399",
    }
    for package in packages:
        package_id = package["packageId"]
        center, _ = positions[package_id]
        start = x(package["earliestStartHour"])
        finish = x(package["earliestFinishHour"])
        escaped_id = html.escape(package_id, quote=True)
        color = colors[package["autonomyClass"]]
        lines.append(
            f'<text data-role="package-label" data-package-id="{escaped_id}" class="label" x="25" '
            f'y="{_svg_number(center + 4)}">{html.escape(labels[package_id], quote=True)}</text>'
        )
        name_lines = wrapped_names[package_id]
        first_baseline = center - (len(name_lines) - 1) * 6 + 4
        spans = "".join(
            f'<tspan x="{name_x}" y="{_svg_number(first_baseline + index * 13)}">{html.escape(name_line, quote=True)}</tspan>'
            for index, name_line in enumerate(name_lines)
        )
        lines.append(f'<text data-role="package-name" data-package-id="{escaped_id}" class="small">{spans}</text>')
        if package["durationHours"] == 0:
            points = f"{_svg_number(start)},{_svg_number(center - 8)} {_svg_number(start + 8)},{_svg_number(center)} {_svg_number(start)},{_svg_number(center + 8)} {_svg_number(start - 8)},{_svg_number(center)}"
            lines.append(f'<polygon points="{points}" fill="{color}" stroke="#16202a"/>')
        else:
            lines.append(f'<rect class="bar" x="{_svg_number(start)}" y="{_svg_number(center - 9)}" width="{_svg_number(max(1.0, finish - start))}" height="18" fill="{color}"/>')
        lines.append(f'<text class="small" x="{_svg_number(finish + 10)}" y="{_svg_number(center + 4)}">{_svg_hour(package["earliestStartHour"])}–{_svg_hour(package["earliestFinishHour"])}</text>')
    critical_count = len(schedule["criticalPathPackageIds"])
    lines.append(f'<text class="sub" x="25" y="{height - 20}">Synthetic duration: {html.escape(_svg_hour(duration))} h | Critical path: {critical_count} packages (see result.json) | NOT AN EXECUTABLE CONSTRUCTION SCHEDULE</text>')
    lines.append('</svg>')
    return "\n".join(lines) + "\n"


def write_bunker_outputs(result: dict[str, Any], output_dir: str | Path) -> tuple[Path, Path]:
    destination = Path(output_dir)
    result_path = destination / "result.json"
    svg_path = destination / "schedule.svg"
    energy_path = destination / "construction-energy.json"
    result_text = bunker_result_json(result)
    energy_text = construction_energy_json(result["constructionEnergy"])
    svg_text = schedule_svg(result)
    destination.mkdir(parents=True, exist_ok=True)
    result_path.write_text(result_text, encoding="utf-8", newline="\n")
    svg_path.write_text(svg_text, encoding="utf-8", newline="\n")
    energy_path.write_text(energy_text, encoding="utf-8", newline="\n")
    return result_path, svg_path
