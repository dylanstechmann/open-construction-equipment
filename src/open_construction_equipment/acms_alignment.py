# SPDX-License-Identifier: Apache-2.0
"""OCE-CTL-01 <-> ACMS-01 equipment capability, interface & contradiction checks.

Reads the live OCE-CTL-01 concept inputs under ``hardware/ctl01/``, live
``docs/decisions/ADR-0002-independent-safety-and-simulation.md``, and the
ACMS-01 interface register under ``projects/acms01/system/interface-register.csv``
directly at runtime, preserving every ``target``, ``assumption``, and ``TBD``
epistemic label. No ``TBD`` value is upgraded to a validated specification.

Concept-only, unvalidated, simulated analysis (evidence grade C cited / D
asserted). Never signs or passes any ACMS gate and preserves ``DOES NOT SERVE``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
from types import MappingProxyType

from .acms_corpus import (
    Interface,
    discover_root,
    load_gates,
    load_interfaces,
)
from .acms_io import resolve_confined_file
from .acms_safety_gate import GRAVITY_MPS2, compute_stopping_envelope

VERDICT = "DOES NOT SERVE"
EVIDENCE_BOUNDARY = (
    "concept-only; simulated/calculated from live OCE targets and ACMS "
    "corpus pins; evidence grade C cited / D asserted only; all 12 ACMS gates "
    "remain unsigned; BUNKER-01 remains non-habitable; DOES NOT SERVE"
)

OCE_DESIGN_INPUTS_REL = "hardware/ctl01/design-inputs.json"
OCE_ICD_REL = "hardware/ctl01/interface-control.md"
OCE_ADR0002_REL = "docs/decisions/ADR-0002-independent-safety-and-simulation.md"
ACMS_GATE_REGISTER_REL = "projects/acms01/system/gate-decision-register.csv"
ACMS_REGISTER_REL = "projects/acms01/system/interface-register.csv"
ACMS_ARCH_V1_REL = "projects/acms01/system/architecture-v1.md"
ACMS_P0_PLAN_REL = "projects/acms01/system/p0-demonstration-plan.md"
ACMS_DD02_REL = "projects/acms01/deep-dives/02-building-product-architecture.md"
ACMS_DD04_REL = "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md"
ACMS_DD05_REL = "projects/acms01/deep-dives/05-systems-integration-and-commissioning.md"
ACMS_DD06_REL = "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md"

OCE_IF_RE = re.compile(r"\bIF-(?:MEC|HV|LV|SAF|DAT|HYD|THM|SRV)-\d{3}\b", re.IGNORECASE)
OCE_DI_RE = re.compile(r"\bDI-[A-Z]+-[A-Z0-9]+\b", re.IGNORECASE)

# Cross-stage normative building geometry pins (projects/acms01/system/architecture-v1.md s6, s8, s9; DD02 s4.3-4.4)
BUILDING_GEOMETRY = {
    "wall_total_mm": 312.0,
    "wall_printed_shell_mm": 250.0,
    "wall_cover_each_face_mm": 25.0,
    "wall_cavity_mm": 50.0,
    "wall_skin_mm": 12.0,
    "cartridge_depth_mm": 600.0,
    "cartridge_wall_recess_mm": 250.0,
    "cartridge_gallery_projection_mm": 350.0,
    "gallery_primary_width_mm": 1800.0,
    "gallery_two_sided_bay_width_mm": 2150.0,
    "gallery_pinch_width_mm": 1350.0,
    "gallery_terminal_width_mm": 900.0,
    "gallery_clear_height_mm": 2100.0,
    "service_door_width_mm": 1200.0,
    "service_door_height_mm": 2200.0,
    "bay_opening_clearance_add_mm": 25.0,
    "acc006_marked_route_width_mm": 900.0,
    "acc006_turn_spec_mm": 1200.0,
    "bay_mass_cap_kg": 250.0,
    "coupler_plate_width_mm": 300.0,
    "coupler_plate_height_mm": 400.0,
    "coupler_plate_keyed_ports": 4,
    "coupler_plate_condensate_ports": 1,
    "coupler_families_v1": (
        "F-PWR",
        "F-DATA",
        "F-SUP",
        "F-RET",
        "F-CON",
        "F-AIR",
        "F-REF",
    ),
    "coupler_families_t1_tested": 6,
    "drain_manifold_min_mm": 40.0,
    "drain_manifold_max_mm": 75.0,
    "maint_dock_voltage_v": 48.0,
    "maint_dock_current_a": 10.0,
    "site_buffer_if020_min_kwh": 300.0,
    "site_buffer_v1_v0_total_kwh": 480.0,
    "site_buffer_v1_v0_reserve_kwh": 360.0,
    "site_buffer_v1_v0_shave_kwh": 120.0,
    "site_buffer_v1_v2_total_kwh": 960.0,
    "site_buffer_v1_v4_total_kwh": 1720.0,
    "t4_detection_zone_m": 1.35,
    "t4_stop_margin_m": 0.15,
    "t4_usable_clearance_m": 1.20,
    "t4_max_response_s": 0.10,
    "odd_max_grade_fraction": 0.15,
}

# Utility cartridges (projects/acms01/deep-dives/02-building-product-architecture.md s4.4; system/architecture-v1.md s8)
CARTRIDGE_CATALOG = (
    {"id": "DD02-CT-01", "name": "Electrical panel", "width_mm": 600, "height_mm": 1800, "depth_mm": 600, "mass_kg": 35.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
    {"id": "DD02-CT-02", "name": "AHU / ERV", "width_mm": 900, "height_mm": 2100, "depth_mm": 600, "mass_kg": 180.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
    {"id": "DD02-CT-03", "name": "Water manifold", "width_mm": 600, "height_mm": 1800, "depth_mm": 600, "mass_kg": 40.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
    {"id": "DD02-CT-04", "name": "Filter bank", "width_mm": 300, "height_mm": 1800, "depth_mm": 600, "mass_kg": 5.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
    {"id": "DD02-CT-05", "name": "Pump pair, duty/standby", "width_mm": 600, "height_mm": 1800, "depth_mm": 600, "mass_kg": 45.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
    {"id": "DD02-CT-06", "name": "Battery buffer (11 x 20 kg v1 vs 55 kg DD05-MOD-012)", "width_mm": 900, "height_mm": 2100, "depth_mm": 600, "mass_kg": 220.0, "status": "target", "source": "projects/acms01/system/architecture-v1.md#8"},
    {"id": "DD02-CT-07", "name": "Dehumidifier (bunker)", "width_mm": 600, "height_mm": 1800, "depth_mm": 600, "mass_kg": 70.0, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.4"},
)

# ACMS Stages 3-5 machine classes (DD04 s4.2, s4.9; architecture-v1 s4, s6, s8; DD06 s4.1; DD02 s4.13)
ACMS_MACHINE_CATALOG = (
    {"id": "DD04-MC-01", "stage": "S4A", "role": "Survey drone", "length_m": 0.90, "width_m": 0.90, "height_m": 0.35, "mass_kg": 25.0, "payload_kg": 3.0, "speed_mps": 15.0, "energy_spec": "0.6 kWh", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-02", "stage": "S4A", "role": "Earthmoving base (CTL-01 candidate)", "length_m": 3.40, "width_m": 1.90, "height_m": 2.60, "mass_kg": None, "payload_kg": 900.0, "speed_mps": 4.0 / 3.6, "energy_spec": "45 kWh (DD04) vs 30 kWh (DI-BAT-E001)", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-03", "stage": "S4A", "role": "Gantry/crawler printer", "length_m": 6.00, "width_m": 3.00, "height_m": 4.00, "mass_kg": None, "payload_kg": None, "speed_mps": 1.20, "energy_spec": "30 kW", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-04", "stage": "S4A", "role": "Rebar/mesh layer", "length_m": 4.20, "width_m": 2.10, "height_m": 2.80, "mass_kg": None, "payload_kg": 60.0, "speed_mps": 3.0 / 3.6, "energy_spec": "20 kWh", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-05", "stage": "S4A", "role": "Cassette crane", "length_m": 12.00, "width_m": 3.00, "height_m": 4.00, "mass_kg": None, "payload_kg": 6500.0, "speed_mps": 3.0 / 3.6, "energy_spec": "60 kWh", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-06", "stage": "S4A", "role": "Module carrier", "length_m": 14.00, "width_m": 2.50, "height_m": 1.10, "mass_kg": None, "payload_kg": 8000.0, "speed_mps": 8.0 / 3.6, "energy_spec": "40 kWh", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-07", "stage": "S4A/S4B", "role": "Connector robot", "length_m": 1.60, "width_m": 0.90, "height_m": 1.90, "mass_kg": None, "payload_kg": 50.0, "speed_mps": 2.0 / 3.6, "energy_spec": "12 kWh", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-08", "stage": "S4A/S4B", "role": "Finishing robot", "length_m": 1.40, "width_m": 0.90, "height_m": 2.10, "mass_kg": None, "payload_kg": 30.0, "speed_mps": 2.0 / 3.6, "energy_spec": "8 kWh", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-09", "stage": "S4B", "role": "Commissioning cart", "length_m": 2.40, "width_m": 1.30, "height_m": 1.80, "mass_kg": None, "payload_kg": 250.0, "speed_mps": 1.0 / 3.6, "energy_spec": "6 kWh", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-10", "stage": "S4A", "role": "Site power unit", "length_m": 6.00, "width_m": 2.40, "height_m": 2.60, "mass_kg": None, "payload_kg": None, "speed_mps": 0.0, "energy_spec": "120 kVA (DD04) vs 150-500 kW (v1 s11)", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.2"},
    {"id": "DD04-MC-11", "stage": "S4A", "role": "Batcher/mixer/pump", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": 0.0, "energy_spec": "45 kW, 30 t silo, 20 m3/h", "indoor_required": False, "status": "target", "source": "projects/acms01/system/architecture-v1.md#8"},
    {"id": "MC-12", "stage": "S4B", "role": "Fit-out cart", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": None, "energy_spec": "TBD", "indoor_required": True, "status": "TBD", "source": "projects/acms01/system/architecture-v1.md#4"},
    {"id": "MC-13", "stage": "S4B", "role": "Cleaning robot", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": None, "energy_spec": "TBD", "indoor_required": True, "status": "TBD", "source": "projects/acms01/system/architecture-v1.md#4"},
    {"id": "MC-14", "stage": "S4B", "role": "Snag imaging", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": None, "energy_spec": "TBD", "indoor_required": True, "status": "TBD", "source": "projects/acms01/system/architecture-v1.md#4"},
    {"id": "SITE-TRACTOR", "stage": "S3/S4A", "role": "Autonomous delivery tractor", "length_m": None, "width_m": None, "height_m": None, "mass_kg": 20000.0, "payload_kg": 20000.0, "speed_mps": 15.0 / 3.6, "energy_spec": "TBD", "indoor_required": False, "status": "assumption", "source": "projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md#4.9"},
    {"id": "M2", "stage": "S5", "role": "Resident gallery mobile manipulator", "length_m": 1.10, "width_m": 0.70, "height_m": None, "mass_kg": 80.0, "payload_kg": None, "speed_mps": 0.60, "energy_spec": "48 V dock", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/02-building-product-architecture.md#4.13"},
    {"id": "DD06-FLT-001", "stage": "S5", "role": "Fixed sensor node", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": 0.0, "energy_spec": "LV bus", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-002", "stage": "S5", "role": "Floor crawler", "length_m": None, "width_m": None, "height_m": None, "mass_kg": 150.0, "payload_kg": 8.0, "speed_mps": 0.60, "energy_spec": "48 V dock; 6 h", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-003", "stage": "S5", "role": "Wall/ceiling climber", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": 20.0, "speed_mps": None, "energy_spec": "48 V dock / rail", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-004", "stage": "S5", "role": "Facade/roof drone", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": None, "energy_spec": "tethered/docked; 15 min", "indoor_required": False, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-005", "stage": "S5", "role": "Rail arm", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": 100.0, "speed_mps": None, "energy_spec": "rail power; 1.1 m reach", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-006", "stage": "S5", "role": "Pipe crawler (DN 100-400)", "length_m": None, "width_m": 0.10, "height_m": 0.10, "mass_kg": None, "payload_kg": None, "speed_mps": None, "energy_spec": "150 m tether; DN 100-400", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
    {"id": "DD06-FLT-007", "stage": "S5", "role": "Tool magazine (6 tools)", "length_m": None, "width_m": None, "height_m": None, "mass_kg": None, "payload_kg": None, "speed_mps": 0.0, "energy_spec": "30 s tool change", "indoor_required": True, "status": "target", "source": "projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md#4.1"},
)

OCE_DOMAIN_GAP_HINT = {
    "IF-MEC-001": "Undercarriage shock/braking load path missing from ACMS build-cell ground/pad interface.",
    "IF-MEC-002": "Lift-arm pivot fatigue/load envelope unmapped to ACMS material-handling cycle.",
    "IF-MEC-005": "Battery enclosure lifting/thermal-separation mount unmapped to ACMS site fire/depot handling.",
    "IF-MEC-006": "Operator protective zone (ROPS/FOPS) unmapped to ACMS manual fallback / recovery procedures.",
    "IF-MEC-007": "Positive mechanical support for raised arms unmapped to ACMS LOTO/service safety checks (ACMS-IF-043).",
    "IF-HV-001": "96 V LFP pack/BMS isolation and precharge unmapped to ACMS electrical/safety-event telemetry.",
    "IF-HV-002": "Dual 15 kW traction drive enable/inhibit and braking unmapped to ACMS SF0 stop matrix (ACMS-IF-036).",
    "IF-HV-003": "10 kW hydraulic pump inverter inhibit unmapped to ACMS stuck-valve/hydraulic fault containment.",
    "IF-HV-004": "96 V external charger interlock/connector missing from ACMS site-charging/depot register rows.",
    "IF-LV-001": "HV->LV DC/DC and backup safety-load supply unmapped to ACMS control-power ride-through.",
    "IF-LV-002": "Manual controls neutral/presence/freshness unmapped to ACMS remote/manual recovery ladder (T10).",
    "IF-SAF-001": "Independent hardwired safety chain / manual reset missing dedicated ACMS register row (only generic SF0 prose).",
    "IF-SAF-002": "Safety chain -> drives/contactors/valves safe-state actuation missing dedicated ACMS register row.",
    "IF-DAT-001": "Timestamped sensor acquisition/validity matrix unmapped to ACMS-IF-048/051/057 time & evidence contracts.",
    "IF-DAT-002": "Ordinary control <-> research/supervisory software boundary unmapped to ACMS-IF-016 signed command envelope.",
    "IF-HYD-001": "Pump group -> valve assembly pressure/flow/filtration unmapped; no auxiliary port for rotary implements.",
    "IF-HYD-002": "Lift cylinder load-holding / hose-burst safe descent unmapped to ACMS T4 machine-level valve test.",
    "IF-HYD-003": "Tilt cylinder curl/dump load retention unmapped to ACMS kit/pallet shuttle handling.",
    "IF-THM-001": "Battery/drive/hydraulic thermal duty envelope unmapped to ACMS hot-humid/cold ODD shift scheduling.",
}


@dataclass(frozen=True)
class OceDesignParameter:
    param_id: str
    name: str
    value: float | int | str | None
    unit: str | None
    qualifier: str | None
    status: str
    source: str
    verification_required: str

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.param_id,
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "qualifier": self.qualifier,
            "status": self.status,
            "source": self.source,
            "verification_required": self.verification_required,
        }


@dataclass(frozen=True)
class OceDesignInputs:
    source_path: str
    platform: str
    schema_version: str
    release_status: str
    as_of: str
    spdx_license: str
    status_definitions: dict[str, str]
    prohibited_inferences: tuple[str, ...]
    parameter_count: int
    status_counts: dict[str, int]
    adr0002_references: tuple[str, ...]
    parameters: tuple[OceDesignParameter, ...]
    by_id: Mapping[str, OceDesignParameter] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "by_id",
            MappingProxyType({p.param_id: p for p in self.parameters}),
        )

    def as_dict(self) -> dict[str, object]:
        """Pure JSON-serializable dictionary (no private '_' keys)."""
        return {
            "source_path": self.source_path,
            "platform": self.platform,
            "schema_version": self.schema_version,
            "release_status": self.release_status,
            "as_of": self.as_of,
            "spdx_license": self.spdx_license,
            "status_definitions": dict(self.status_definitions),
            "prohibited_inferences": list(self.prohibited_inferences),
            "parameter_count": self.parameter_count,
            "status_counts": dict(self.status_counts),
            "adr0002_references": list(self.adr0002_references),
            "parameters": [p.as_dict() for p in self.parameters],
        }


def _resolve_confined_file(resolved_root: Path, rel_path: str) -> Path:
    """Resolve rel_path strictly inside resolved_root, rejecting symlinks and escapes."""
    resolved = resolve_confined_file(resolved_root, rel_path, missing_ok=False)
    assert resolved is not None
    return resolved


def _read_confined_text(resolved_root: Path, rel_path: str) -> str:
    return _resolve_confined_file(resolved_root, rel_path).read_text(encoding="utf-8")


def _opt_float(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"expected numeric value or None, got {type(value).__name__}")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"expected finite number, got {value!r}")
    return fval


def _req_int(value: object, label: str = "value") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"expected int {label}, got {type(value).__name__}")
    return value


def _req_str_tuple(value: object, label: str = "value") -> tuple[str, ...]:
    if not isinstance(value, (tuple, list)):
        raise TypeError(f"expected sequence for {label}, got {type(value).__name__}")
    return tuple(str(x) for x in value)


def _resolve_design_inputs_by_id(
    design_inputs: OceDesignInputs | Mapping[str, object],
) -> Mapping[str, OceDesignParameter]:
    """Resolve parameter lookup map from OceDesignInputs, legacy _by_id dict, or plain JSON dict."""
    if isinstance(design_inputs, OceDesignInputs):
        return design_inputs.by_id
    if not isinstance(design_inputs, Mapping):
        raise TypeError(
            "design_inputs must be OceDesignInputs or a mapping containing '_by_id' or 'parameters'"
        )
    legacy_by_id = design_inputs.get("_by_id")
    if isinstance(legacy_by_id, Mapping):
        resolved_legacy: dict[str, OceDesignParameter] = {}
        for key, entry in legacy_by_id.items():
            if not isinstance(entry, OceDesignParameter):
                raise TypeError(f"legacy '_by_id' entry for {key!r} must be OceDesignParameter")
            resolved_legacy[str(key)] = entry
        return MappingProxyType(resolved_legacy)
    raw_params = design_inputs.get("parameters")
    if not isinstance(raw_params, (list, tuple)):
        raise TypeError("design_inputs mapping must contain '_by_id' or a 'parameters' sequence")
    reconstructed: dict[str, OceDesignParameter] = {}
    for item in raw_params:
        if isinstance(item, OceDesignParameter):
            reconstructed[item.param_id] = item
        elif isinstance(item, Mapping):
            pid_raw = item.get("id") or item.get("param_id")
            if not isinstance(pid_raw, str) or not pid_raw:
                raise ValueError("parameter entry missing non-empty 'id'")
            raw_val = item.get("value")
            if raw_val is not None and (
                isinstance(raw_val, bool) or not isinstance(raw_val, (int, float, str))
            ):
                raise TypeError(f"parameter {pid_raw} has unsupported value type {type(raw_val).__name__}")
            val: float | int | str | None = raw_val
            unit_raw = item.get("unit")
            qual_raw = item.get("qualifier")
            reconstructed[pid_raw] = OceDesignParameter(
                param_id=pid_raw,
                name=str(item["name"]),
                value=val,
                unit=str(unit_raw) if unit_raw is not None else None,
                qualifier=str(qual_raw) if qual_raw is not None else None,
                status=str(item["status"]),
                source=str(item["source"]),
                verification_required=str(
                    item.get("verification_required", item.get("verificationRequired", ""))
                ),
            )
        else:
            raise TypeError(f"unsupported parameter entry type: {type(item).__name__}")
    return MappingProxyType(reconstructed)


def _require_param_float(by_id: Mapping[str, OceDesignParameter], param_id: str) -> float:
    """Extract a strict finite float from an OCE design parameter."""
    if param_id not in by_id:
        raise KeyError(f"missing required OCE parameter: {param_id}")
    val = by_id[param_id].value
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise TypeError(f"OCE parameter {param_id} must be numeric, got {type(val).__name__}")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"OCE parameter {param_id} must be finite, got {val!r}")
    return fval


@dataclass(frozen=True)
class OceInterfaceBoundary:
    interface_id: str
    domain: str
    boundary: str
    provider_consumer: str
    concept_content: str
    verification_status: str

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.interface_id,
            "domain": self.domain,
            "boundary": self.boundary,
            "provider_consumer": self.provider_consumer,
            "concept_content": self.concept_content,
            "verification_status": self.verification_status,
        }


def load_oce_design_inputs(root: str | Path | None = None) -> OceDesignInputs:
    """Load live OCE-CTL-01 design-inputs.json preserving every status tag."""
    resolved = discover_root(root)
    raw = json.loads(_read_confined_text(resolved, OCE_DESIGN_INPUTS_REL))
    if not isinstance(raw, dict) or not isinstance(raw.get("parameters"), list):
        raise ValueError("design-inputs.json must be a JSON object with a 'parameters' list")
    params: list[OceDesignParameter] = []
    seen_ids: set[str] = set()
    status_counts = {"target": 0, "assumption": 0, "TBD": 0}
    adr0002_refs: list[str] = []
    for item in raw["parameters"]:
        if not isinstance(item, dict):
            raise ValueError("design-inputs.json parameter entry must be an object")
        pid = item.get("id")
        if not isinstance(pid, str) or not pid:
            raise ValueError("design-inputs.json parameter missing valid 'id'")
        if pid in seen_ids:
            raise ValueError(f"duplicate OCE design-input id: {pid!r}")
        seen_ids.add(pid)
        status = item["status"]
        if status not in status_counts:
            raise ValueError(f"unexpected OCE design-input status: {status!r}")
        raw_val = item["value"]
        if status == "TBD" and raw_val is not None:
            raise ValueError(f"TBD parameter {pid} unexpectedly has non-null value")
        if isinstance(raw_val, bool) or (
            raw_val is not None and not isinstance(raw_val, (int, float, str))
        ):
            raise ValueError(f"OCE parameter {pid} has invalid value type: {raw_val!r}")
        if isinstance(raw_val, (int, float)) and not math.isfinite(float(raw_val)):
            raise ValueError(f"OCE parameter {pid} must be finite, got {raw_val!r}")
        status_counts[status] += 1
        if "ADR-0002" in str(item.get("source", "")):
            adr0002_refs.append(pid)
        params.append(
            OceDesignParameter(
                param_id=pid,
                name=str(item["name"]),
                value=raw_val,
                unit=str(item["unit"]) if item["unit"] is not None else None,
                qualifier=str(item["qualifier"]) if item["qualifier"] is not None else None,
                status=status,
                source=str(item["source"]),
                verification_required=str(item["verificationRequired"]),
            )
        )
    return OceDesignInputs(
        source_path=OCE_DESIGN_INPUTS_REL,
        platform=str(raw["platform"]),
        schema_version=str(raw["schemaVersion"]),
        release_status=str(raw["releaseStatus"]),
        as_of=str(raw["asOf"]),
        spdx_license=str(raw["spdxLicenseIdentifier"]),
        status_definitions={str(k): str(v) for k, v in dict(raw["statusDefinitions"]).items()},
        prohibited_inferences=tuple(str(x) for x in raw["prohibitedInferences"]),
        parameter_count=len(params),
        status_counts=status_counts,
        adr0002_references=tuple(sorted(adr0002_refs)),
        parameters=tuple(params),
    )


def verify_adr0002_alignment(
    root: str | Path | None = None,
    design_inputs: OceDesignInputs | Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Explicitly verify live ADR-0002 clause alignment for DI-SAF-001 and DI-SOF-001."""
    resolved = discover_root(root)
    di = design_inputs if design_inputs is not None else load_oce_design_inputs(resolved)
    by_id = _resolve_design_inputs_by_id(di)
    adr_text = _read_confined_text(resolved, OCE_ADR0002_REL)
    adr_lower = adr_text.lower()

    di_saf = by_id.get("DI-SAF-001")
    di_sof = by_id.get("DI-SOF-001")
    clauses = [
        {
            "id": "DI-SAF-001",
            "param_cites_adr0002": di_saf is not None and "ADR-0002" in di_saf.source,
            "clause_independent_protective_chain": "independent protective/e-stop chain" in adr_lower
            and "not depend on autonomy computers" in adr_lower,
            "clause_no_auto_restart": "no automatic restart after protective reset" in adr_lower,
            "clause_deenergization_hazard_note": "de-energization alone may cause rolling or load dropping" in adr_lower,
        },
        {
            "id": "DI-SOF-001",
            "param_cites_adr0002": di_sof is not None and "ADR-0002" in di_sof.source,
            "clause_simulation_only_autonomy": "simulation-only" in adr_lower
            and "physical autonomy requires the later g7 gate" in adr_lower,
            "clause_commands_cannot_override_interlocks": "commands cannot override interlocks or safety actions" in adr_lower,
        },
    ]
    all_aligned = all(
        all(bool(v) for k, v in item.items() if k != "id")
        for item in clauses
    )
    return {
        "source": OCE_ADR0002_REL,
        "referenced_design_inputs": sorted(
            [pid for pid in ("DI-SAF-001", "DI-SOF-001") if pid in by_id and "ADR-0002" in by_id[pid].source]
        ),
        "all_clauses_aligned": all_aligned,
        "clauses": clauses,
    }


def load_oce_interfaces(root: str | Path | None = None) -> tuple[OceInterfaceBoundary, ...]:
    """Parse all 22 IF-* rows from live hardware/ctl01/interface-control.md."""
    resolved = discover_root(root)
    boundaries: list[OceInterfaceBoundary] = []
    for line in _read_confined_text(resolved, OCE_ICD_REL).splitlines():
        if not line.startswith("| IF-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5:
            raise ValueError(f"malformed OCE ICD row: {line!r}")
        if_id = cells[0]
        domain = if_id.split("-")[1]
        boundaries.append(
            OceInterfaceBoundary(
                interface_id=if_id,
                domain=domain,
                boundary=cells[1],
                provider_consumer=cells[2],
                concept_content=cells[3],
                verification_status=cells[4],
            )
        )
    return tuple(boundaries)


def _interface_to_dict(iface: Interface) -> dict[str, str]:
    return {
        "interface_id": iface.interface_id,
        "from_actor": iface.from_actor,
        "to_actor": iface.to_actor,
        "medium": iface.medium,
        "direction": iface.direction,
        "key_parameter": iface.key_parameter,
        "authority": iface.authority,
        "owner": iface.owner,
        "verification": iface.verification,
        "safety_security": iface.safety_security,
        "status": iface.status,
        "verification_gate": "/".join(iface.verification_gate),
        "evidence_artifact": iface.evidence_artifact,
    }


def load_acms_register_rows(root: str | Path | None = None) -> list[dict[str, str]]:
    """Read projects/acms01/system/interface-register.csv via acms_corpus.load_interfaces()."""
    resolved = discover_root(root)
    _resolve_confined_file(resolved, ACMS_REGISTER_REL)
    return [_interface_to_dict(iface) for iface in load_interfaces(resolved)]


def verify_corpus_pins_live(root: str | Path | None = None) -> dict[str, object]:
    """Cross-verify structured geometry/fleet pins directly against live corpus Markdown files."""
    resolved = discover_root(root)
    v1_text = _read_confined_text(resolved, ACMS_ARCH_V1_REL)
    p0_text = _read_confined_text(resolved, ACMS_P0_PLAN_REL)
    dd02_text = _read_confined_text(resolved, ACMS_DD02_REL)
    dd04_text = _read_confined_text(resolved, ACMS_DD04_REL)
    dd05_text = _read_confined_text(resolved, ACMS_DD05_REL)
    dd06_text = _read_confined_text(resolved, ACMS_DD06_REL)

    def _has_row(text: str, prefix: str, required_substrings: tuple[str, ...]) -> bool:
        return any(
            all(sub in line for sub in required_substrings)
            for line in text.splitlines()
            if line.startswith(prefix)
        )

    checks = [
        ("v1_wall_312_recess_250_proj_350", ACMS_ARCH_V1_REL,
         all(tok in v1_text for tok in ("312 mm", "250 mm printed shell", "recesses 250 mm", "projects 350 mm"))),
        ("v1_gallery_180_pinch_135_terminal_900", ACMS_ARCH_V1_REL,
         all(tok in v1_text for tok in ("Primary clear width is 1.80 m", "pinch is 1.35 m", "900 mm"))),
        ("v1_coupler_7_families_4_keyed_plate", ACMS_ARCH_V1_REL,
         all(tok in v1_text for tok in ("300 x 400 mm plate with four keyed ports plus condensate", "F-PWR", "F-DATA", "F-SUP", "F-RET", "F-CON", "F-AIR", "F-REF"))),
        ("v1_acc006_900mm_1_2m_turn", ACMS_ARCH_V1_REL,
         _has_row(v1_text, "| ACC-006 |", ("900 mm", "1.2 m turn"))),
        ("v1_v0_buffer_480kwh_360_reserve", ACMS_ARCH_V1_REL,
         _has_row(v1_text, "| V0 |", ("360", "120", "480"))),
        ("v1_s4b_mc12_mc13_mc14_present", ACMS_ARCH_V1_REL,
         all(tok in v1_text for tok in ("MC-12", "MC-13", "MC-14"))),
        ("p0_t1_six_coupler_families", ACMS_P0_PLAN_REL,
         "six keyed coupler families" in p0_text and "6,000 total" in p0_text),
        ("p0_t4_stop_matrix_speeds_and_1_20m", ACMS_P0_PLAN_REL,
         all(tok in p0_text for tok in ("0.3 and 0.6 m/s", "0.83 m/s", "1.2 m/s", "1.20 m usable clearance"))),
        ("dd02_service_door_and_bay_plus_25mm", ACMS_DD02_REL,
         "1.20 x 2.20 m service door" in dd02_text and "cell size plus 25 mm" in dd02_text),
        ("dd02_ct02_ct06_2100mm_and_m2_700x1100_80kg", ACMS_DD02_REL,
         _has_row(dd02_text, "| DD02-CT-02 |", ("900 x 2100", "180 kg"))
         and _has_row(dd02_text, "| DD02-CT-06 |", ("900 x 2100", "220 kg"))
         and "700 x 1,100 mm, 80 kg" in dd02_text),
        ("dd04_mc02_mc06_mc07_mc08_mc09_envelopes", ACMS_DD04_REL,
         _has_row(dd04_text, "| DD04-MC-02 |", ("900 kg", "4 km/h", "45 kWh"))
         and _has_row(dd04_text, "| DD04-MC-06 |", ("8 t", "8 km/h"))
         and _has_row(dd04_text, "| DD04-MC-07 |", ("1.6 x 0.9 x 1.9",))
         and _has_row(dd04_text, "| DD04-MC-08 |", ("1.4 x 0.9 x 2.1",))
         and _has_row(dd04_text, "| DD04-MC-09 |", ("2.4 x 1.3 x 1.8",))
         and "15 km/h, 20 t maximum" in dd04_text),
        ("dd05_drain_40_75mm_and_battery_55kg", ACMS_DD05_REL,
         _has_row(dd05_text, "| `DD05-MOD-006` |", ("40 mm", "75 mm"))
         and _has_row(dd05_text, "| `DD05-MOD-012` |", ("55 kg",))),
        ("dd06_flt002_8kg_flt006_dn100_400_dock_48v_10a", ACMS_DD06_REL,
         _has_row(dd06_text, "| DD06-FLT-002 |", ("150 kg", "8 kg arm"))
         and _has_row(dd06_text, "| DD06-FLT-006 |", ("DN 100-400",))
         and _has_row(dd06_text, "| DD06-ACC-004 |", ("48 V 10 A",))),
    ]
    rows = [{"pin": name, "source": src, "matched": ok} for name, src, ok in checks]
    missing_clauses = [str(r["pin"]) for r in rows if not r["matched"]]
    return {
        "total_pins": len(rows),
        "matched_pins": sum(1 for r in rows if r["matched"]),
        "all_matched": not missing_clauses,
        "missing_clauses": missing_clauses,
        "checks": rows,
    }


def audit_oce_acms_interfaces(root: str | Path | None = None) -> dict[str, object]:
    """Audit coverage of all 22 live OCE IF-* interfaces in ACMS-01."""
    resolved = discover_root(root)
    oce_ifaces = load_oce_interfaces(resolved)
    acms_rows = load_acms_register_rows(resolved)
    acms_by_id = {row["interface_id"]: row for row in acms_rows}

    acms_by_oce_if: dict[str, list[str]] = {iface.interface_id: [] for iface in oce_ifaces}
    unknown_oce_refs: set[str] = set()
    acms_oce_rows: list[dict[str, object]] = []
    for row in acms_rows:
        blob = " ".join(
            [
                row["from_actor"],
                row["to_actor"],
                row["key_parameter"],
                row["authority"],
                row["verification"],
                row["evidence_artifact"],
            ]
        )
        matched_ifs = sorted({m.upper() for m in OCE_IF_RE.findall(blob)})
        matched_dis = sorted({m.upper() for m in OCE_DI_RE.findall(blob)})
        if matched_ifs or matched_dis or "ctl-01" in blob.lower() or "ctl01" in blob.lower():
            acms_oce_rows.append(
                {
                    "acms_interface_id": row["interface_id"],
                    "from_actor": row["from_actor"],
                    "to_actor": row["to_actor"],
                    "medium": row["medium"],
                    "key_parameter": row["key_parameter"],
                    "authority": row["authority"],
                    "owner": row["owner"],
                    "verification": row["verification"],
                    "safety_security": row["safety_security"],
                    "status": row["status"],
                    "verification_gate": row["verification_gate"],
                    "evidence_artifact": row["evidence_artifact"],
                    "referenced_oce_if_ids": matched_ifs,
                    "referenced_oce_di_ids": matched_dis,
                }
            )
        for if_id in matched_ifs:
            if if_id in acms_by_oce_if:
                acms_by_oce_if[if_id].append(row["interface_id"])
            else:
                unknown_oce_refs.add(if_id)

    if030 = acms_by_id.get("ACMS-IF-030")
    if030_defects: list[str] = []
    if if030 is None:
        if030_defects.append(
            "ACMS-IF-030 row is missing from ACMS-01 interface-register.csv."
        )
    else:
        if if030["safety_security"] == "none":
            if030_defects.append(
                "safety_security is 'none' despite referencing mechanical coupler (IF-MEC-003/004), 500 kg ROC stability (DI-ROC-001), and zero-energy service port (IF-SRV-001)."
            )
        if if030["verification"] == "payload-check-none":
            if030_defects.append(
                "verification is 'payload-check-none' - a placeholder non-verification for mechanical payload, retention, and service isolation."
            )
        if if030["medium"] == "metrology" and if030["to_actor"] == "survey-truth":
            if030_defects.append(
                "Overloads a metrology interface (ctl-01 -> survey-truth) with carrier structural payload/coupler/service boundaries instead of dedicated material-handling, HV-charging, and safety-chain rows."
            )

    coverage_rows: list[dict[str, object]] = []
    mapped_ids: list[str] = []
    unmapped_ids: list[str] = []
    for iface in oce_ifaces:
        acms_links = sorted(set(acms_by_oce_if[iface.interface_id]))
        mapped = bool(acms_links)
        if mapped:
            mapped_ids.append(iface.interface_id)
        else:
            unmapped_ids.append(iface.interface_id)

        defective_acms_ids: list[str] = []
        row_defect_reasons: list[str] = []
        for acms_id in acms_links:
            acms_row = acms_by_id[acms_id]
            reasons: list[str] = []
            if acms_row["safety_security"] == "none":
                reasons.append("safety_security=none")
            if acms_row["verification"] == "payload-check-none":
                reasons.append("verification=payload-check-none")
            if (
                acms_id == "ACMS-IF-030"
                and acms_row["medium"] == "metrology"
                and acms_row["to_actor"] == "survey-truth"
            ):
                reasons.append("overloaded metrology row")
            if reasons:
                defective_acms_ids.append(acms_id)
                row_defect_reasons.append(f"{acms_id} ({', '.join(reasons)})")

        if not mapped:
            mapping_status = "unmapped"
            gap_note = OCE_DOMAIN_GAP_HINT.get(
                iface.interface_id,
                "Unmapped in ACMS-01 interface-register.csv.",
            )
        elif defective_acms_ids:
            mapping_status = "mapped_defective"
            gap_note = (
                f"Referenced inside {', '.join(acms_links)} evidence_artifact with defects: "
                + "; ".join(row_defect_reasons)
                + "."
            )
        else:
            mapping_status = "mapped"
            gap_note = f"Mapped in {', '.join(acms_links)} with safety/verification controls assigned."

        coverage_rows.append(
            {
                **iface.as_dict(),
                "mapped_in_acms": mapped,
                "mapping_status": mapping_status,
                "acms_interface_ids": acms_links,
                "defective_acms_ids": defective_acms_ids,
                "gap_note": gap_note,
            }
        )

    missing_acms_rows = [
        {
            "proposed_scope": "ctl-01 <-> build-cell / staging-yard kit shuttle & attachment retention",
            "missing_oce_interfaces": ["IF-MEC-001", "IF-MEC-002", "IF-MEC-003", "IF-MEC-004", "IF-HYD-001", "IF-HYD-002", "IF-HYD-003"],
            "required_safety_security": "safety",
        },
        {
            "proposed_scope": "ctl-01 <-> site 96 V HV charger & pack thermal/isolation interlock",
            "missing_oce_interfaces": ["IF-MEC-005", "IF-HV-001", "IF-HV-004", "IF-THM-001"],
            "required_safety_security": "both",
        },
        {
            "proposed_scope": "ctl-01 independent protective safety chain (SF0) <-> site e-stop / interlocks & zero-energy service support",
            "missing_oce_interfaces": ["IF-MEC-006", "IF-MEC-007", "IF-HV-002", "IF-HV-003", "IF-LV-001", "IF-LV-002", "IF-SAF-001", "IF-SAF-002", "IF-SRV-001"],
            "required_safety_security": "both",
        },
        {
            "proposed_scope": "ctl-01 sensors & VCU <-> ACMS signed command/telemetry boundary (sim-only until ADR-0002 / G7)",
            "missing_oce_interfaces": ["IF-DAT-001", "IF-DAT-002"],
            "required_safety_security": "both",
        },
    ]

    return {
        "epistemic_label": "target / assumption / TBD (evidence grade C cited / D asserted)",
        "oce_icd_source": OCE_ICD_REL,
        "acms_register_source": ACMS_REGISTER_REL,
        "acms_register_row_count": len(acms_rows),
        "oce_interface_count": len(oce_ifaces),
        "mapped_count": len(mapped_ids),
        "unmapped_count": len(unmapped_ids),
        "coverage_percent": round(100.0 * len(mapped_ids) / len(oce_ifaces), 2) if oce_ifaces else 0.0,
        "mapped_oce_interfaces": mapped_ids,
        "unmapped_oce_interfaces": unmapped_ids,
        "unknown_oce_interface_refs": sorted(unknown_oce_refs),
        "acms_rows_referencing_oce": acms_oce_rows,
        "acms_if_030_audit": {
            "row": if030,
            "defect_count": len(if030_defects),
            "defects": if030_defects,
        },
        "missing_acms_register_scopes": missing_acms_rows,
        "coverage_matrix": coverage_rows,
    }


def evaluate_machine_compatibility(
    design_inputs: OceDesignInputs | Mapping[str, object],
    interface_audit: Mapping[str, object] | None = None,
) -> list[dict[str, object]]:
    """Evaluate OCE-CTL-01 and ACMS S4-S5 machines against building geometry and power."""
    by_id = _resolve_design_inputs_by_id(design_inputs)
    ctl_width_m = _require_param_float(by_id, "DI-ENV-W001")
    ctl_mass_kg = _require_param_float(by_id, "DI-MASS-001")
    ctl_roc_kg = _require_param_float(by_id, "DI-ROC-001")
    ctl_speed_manual_mps = _require_param_float(by_id, "DI-SPD-001") / 3.6
    ctl_batt_v = _require_param_float(by_id, "DI-BAT-V001")
    ctl_batt_kwh = _require_param_float(by_id, "DI-BAT-E001")

    g = BUILDING_GEOMETRY
    door_w_m = float(g["service_door_width_mm"]) / 1000.0
    pinch_w_m = float(g["gallery_pinch_width_mm"]) / 1000.0
    primary_w_m = float(g["gallery_primary_width_mm"]) / 1000.0
    ceil_h_m = float(g["gallery_clear_height_mm"]) / 1000.0
    dock_v = float(g["maint_dock_voltage_v"])
    drain_max_mm = float(g["drain_manifold_max_mm"])
    drain_min_mm = float(g["drain_manifold_min_mm"])

    ctl_door_margin = round(door_w_m - ctl_width_m, 4)
    ctl_pinch_margin = round(pinch_w_m - ctl_width_m, 4)
    ctl_flags: list[str] = []
    if ctl_door_margin < 0.0:
        ctl_flags.append(f"EXCEEDS_SERVICE_DOOR({ctl_door_margin:+.3f}m)")
    if ctl_pinch_margin < 0.0:
        ctl_flags.append(f"EXCEEDS_1.35M_PINCH({ctl_pinch_margin:+.3f}m)")
    hyd_param = by_id.get("DI-HYD-001")
    hyd_blob = (
        ""
        if hyd_param is None
        else f"{hyd_param.name} {hyd_param.value} {hyd_param.qualifier or ''}".lower()
    )
    if hyd_param is None or "no auxiliary" in hyd_blob or "two-function" in hyd_blob:
        ctl_flags.append("NO_AUX_HYDRAULIC_CIRCUIT(DI-HYD-001)")
    if abs(ctl_batt_v - dock_v) > 1e-6:
        ctl_flags.append(f"VOLTAGE_{ctl_batt_v:.0f}V_INCOMPATIBLE_WITH_{dock_v:.0f}V_DOCK")
    if interface_audit is not None:
        unmapped_if = int(interface_audit.get("unmapped_count", 0))
        total_if = int(interface_audit.get("oce_interface_count", 0))
        if unmapped_if > 0:
            ctl_flags.append(f"UNMAPPED_{unmapped_if}_OF_{total_if}_OCE_INTERFACES")
    results: list[dict[str, object]] = [
        {
            "id": "OCE-CTL-01",
            "stage": "S4A (utility carrier)",
            "role": "Battery-electric compact track loader (concept reference)",
            "epistemic_status": "target / assumption (unvalidated; DI-STR-001/BRK-001/HYD-002 TBD)",
            "width_m": ctl_width_m,
            "length_m": None,
            "height_m": None,
            "diagonal_m": None,
            "mass_kg": ctl_mass_kg,
            "payload_kg": ctl_roc_kg,
            "speed_mps": round(ctl_speed_manual_mps, 4),
            "sim_speed_mps": 0.80,
            "voltage_v": ctl_batt_v,
            "energy_kwh": ctl_batt_kwh,
            "energy_spec": f"{ctl_batt_v:.0f} V / {ctl_batt_kwh:.0f} kWh LFP (2x15 kW traction + 10 kW hyd)",
            "indoor_required": False,
            "door_clearance_margin_m": ctl_door_margin,
            "pinch_clearance_margin_m": ctl_pinch_margin,
            "primary_turn_margin_m": None,
            "ceiling_clearance_margin_m": None,
            "compatibility_flags": ctl_flags,
            "source": OCE_DESIGN_INPUTS_REL,
            "notes": (
                f"Width {ctl_width_m:.2f} m vs {door_w_m:.2f} m service door ({ctl_door_margin:+.2f} m) and "
                f"{pinch_w_m:.2f} m pinch ({ctl_pinch_margin:+.2f} m); strictly exterior/pre-enclosure. "
                f"Two-function lift/tilt hydraulics (DI-HYD-001) has no auxiliary circuit; "
                f"{ctl_batt_v:.0f} V / {ctl_batt_kwh:.0f} kWh LFP vs {dock_v:.0f} V 10 A maintenance docks."
            ),
        }
    ]

    for machine in ACMS_MACHINE_CATALOG:
        length_m = _opt_float(machine["length_m"])
        width_m = _opt_float(machine["width_m"])
        height_m = _opt_float(machine["height_m"])
        speed_mps = _opt_float(machine["speed_mps"])
        payload_kg = _opt_float(machine["payload_kg"])
        diag_m = round(math.hypot(length_m, width_m), 4) if (length_m is not None and width_m is not None) else None
        door_margin = round(door_w_m - width_m, 4) if width_m is not None else None
        pinch_margin = round(pinch_w_m - width_m, 4) if width_m is not None else None
        turn_margin = round(primary_w_m - diag_m, 4) if diag_m is not None else None
        ceil_margin = round(ceil_h_m - height_m, 4) if height_m is not None else None
        flags: list[str] = []
        if machine["indoor_required"]:
            if length_m is None and width_m is None and height_m is None and machine["status"] == "TBD":
                flags.append("ENVELOPE_UNSPECIFIED_TBD")
            if door_margin is not None and door_margin < 0:
                flags.append(f"EXCEEDS_SERVICE_DOOR({door_margin:+.3f}m)")
            if turn_margin is not None and turn_margin < 0:
                flags.append(f"EXCEEDS_1.80M_TURN_NODE({turn_margin:+.3f}m)")
            if ceil_margin is not None and ceil_margin <= 0:
                flags.append(f"ZERO_OR_NEGATIVE_CEILING_MARGIN({ceil_margin:+.3f}m)")
        if machine["id"] == "DD04-MC-02" and payload_kg is not None:
            roc_delta = payload_kg - ctl_roc_kg
            energy_delta = 45.0 - ctl_batt_kwh
            if roc_delta > 0.0 or energy_delta > 0.0:
                flags.append(f"EXCEEDS_CTL01_ROC_AND_ENERGY({roc_delta:+.0f}kg,{energy_delta:+.0f}kWh)")
        if machine["id"] == "DD06-FLT-002" and payload_kg is not None and payload_kg < 20.0:
            flags.append(f"ARM_{payload_kg:.0f}KG_BELOW_20KG_MODULE({payload_kg - 20.0:+.0f}kg)")
        if machine["id"] == "DD06-FLT-006" and width_m is not None:
            dia_mm = width_m * 1000.0
            if dia_mm > drain_max_mm:
                flags.append(
                    f"DN{dia_mm:.0f}_EXCEEDS_{drain_min_mm:.0f}_{drain_max_mm:.0f}MM_DRAIN_MANIFOLD"
                    f"({drain_max_mm - dia_mm:+.0f}mm_to_{drain_min_mm - dia_mm:+.0f}mm)"
                )
        results.append(
            {
                "id": machine["id"],
                "stage": machine["stage"],
                "role": machine["role"],
                "epistemic_status": machine["status"],
                "width_m": width_m,
                "length_m": length_m,
                "height_m": height_m,
                "diagonal_m": diag_m,
                "mass_kg": machine["mass_kg"],
                "payload_kg": machine["payload_kg"],
                "speed_mps": round(speed_mps, 4) if speed_mps is not None else None,
                "energy_spec": machine["energy_spec"],
                "indoor_required": machine["indoor_required"],
                "door_clearance_margin_m": door_margin,
                "pinch_clearance_margin_m": pinch_margin,
                "primary_turn_margin_m": turn_margin,
                "ceiling_clearance_margin_m": ceil_margin,
                "compatibility_flags": flags,
                "source": machine["source"],
            }
        )
    return results


def detect_engineering_contradictions(
    root: str | Path | None = None,
    design_inputs: OceDesignInputs | Mapping[str, object] | None = None,
    interface_audit: dict[str, object] | None = None,
) -> list[dict[str, object]]:
    """Programmatically verify all 10 internal OCE <-> ACMS engineering contradictions."""
    resolved = discover_root(root)
    di = design_inputs if design_inputs is not None else load_oce_design_inputs(resolved)
    ia = interface_audit if interface_audit is not None else audit_oce_acms_interfaces(resolved)
    by_id = _resolve_design_inputs_by_id(di)
    g = BUILDING_GEOMETRY
    machines_by_id = {str(m["id"]): m for m in ACMS_MACHINE_CATALOG}
    cartridges_by_id = {str(c["id"]): c for c in CARTRIDGE_CATALOG}

    if030_audit = ia["acms_if_030_audit"]
    ctl_roc_kg = _require_param_float(by_id, "DI-ROC-001")
    ctl_batt_kwh = _require_param_float(by_id, "DI-BAT-E001")
    mc02_roc_kg = float(machines_by_id["DD04-MC-02"]["payload_kg"])
    mc02_energy_kwh = 45.0
    mc02_roc_excess_kg = mc02_roc_kg - ctl_roc_kg
    mc02_energy_excess_kwh = mc02_energy_kwh - ctl_batt_kwh
    c01 = {
        "id": "ENG-C01",
        "title": "OCE-CTL-01 ACMS-IF-030 scope/safety defect and 19 unmapped OCE IF-* interfaces",
        "severity": "CRITICAL",
        "status": "FAIL" if (int(ia["unmapped_count"]) > 0 or int(if030_audit["defect_count"]) > 0) else "PASS",
        "epistemic_label": "target / assumption / TBD (evidence grade C cited / D asserted)",
        "oce_refs": ["IF-MEC-001..007", "IF-HV-001..004", "IF-LV-001..002", "IF-SAF-001..002", "IF-DAT-001..002", "IF-HYD-001..003", "IF-THM-001", "IF-SRV-001", "DI-ROC-001", "DI-BAT-E001", "DI-HYD-001"],
        "acms_refs": ["ACMS-IF-030", "DD04-MC-02"],
        "quantitative_checks": [
            {"metric": "OCE IF-* mapped in ACMS interface-register.csv", "actual": ia["mapped_count"], "limit": ia["oce_interface_count"], "margin": int(ia["mapped_count"]) - int(ia["oce_interface_count"]), "unit": "interfaces", "pass": int(ia["unmapped_count"]) == 0},
            {"metric": "ACMS-IF-030 safety/verification defects", "actual": if030_audit["defect_count"], "limit": 0, "margin": -int(if030_audit["defect_count"]), "unit": "defects", "pass": int(if030_audit["defect_count"]) == 0},
            {"metric": "DD04-MC-02 payload vs DI-ROC-001", "actual": mc02_roc_kg, "limit": ctl_roc_kg, "margin": -mc02_roc_excess_kg, "unit": "kg", "pass": mc02_roc_excess_kg <= 0},
            {"metric": "DD04-MC-02 energy vs DI-BAT-E001", "actual": mc02_energy_kwh, "limit": ctl_batt_kwh, "margin": -mc02_energy_excess_kwh, "unit": "kWh", "pass": mc02_energy_excess_kwh <= 0},
        ],
        "summary": (
            f"Only {ia['mapped_count']} of {ia['oce_interface_count']} live OCE IF-* boundaries "
            f"({', '.join(ia['mapped_oce_interfaces'])}) appear in ACMS-01's 61-row register, all "
            "crammed into metrology row ACMS-IF-030 with safety_security='none' and "
            "verification='payload-check-none'. 19 OCE interfaces (including IF-SAF-001/002, IF-HV-001..004, "
            "IF-MEC-007, IF-HYD-001..003) are unmapped, and DD04-MC-02 exceeds CTL-01 targets by +400 kg ROC "
            "and +15 kWh while DI-HYD-001 omits any auxiliary hydraulic circuit."
        ),
        "engineering_resolution": (
            "Split ACMS-IF-030 into dedicated safety-classified rows covering kit-shuttle mechanics (IF-MEC-003/004), "
            "96 V HV charging (IF-HV-004), independent safety-chain interlocks (IF-SAF-001/002), and zero-energy "
            "service/load-holding (IF-SRV-001, IF-MEC-007); rescale MC-02 to 500 kg / 30 kWh or adopt a second carrier class."
        ),
    }

    ctl_manual_mps = _require_param_float(by_id, "DI-SPD-001") / 3.6
    mc02_speed_mps = float(machines_by_id["DD04-MC-02"]["speed_mps"])
    mc06_speed_mps = float(machines_by_id["DD04-MC-06"]["speed_mps"])
    tractor_speed_mps = float(machines_by_id["SITE-TRACTOR"]["speed_mps"])
    omitted_speeds = [
        ("OCE-CTL-01 (sim)", 0.80),
        ("DD04-MC-02 (4 km/h)", mc02_speed_mps),
        ("OCE-CTL-01 (manual 6 km/h)", ctl_manual_mps),
        ("DD04-MC-06 (8 km/h)", mc06_speed_mps),
        ("Site delivery tractor (15 km/h)", tractor_speed_mps),
    ]
    t4_max_tested_mps = 1.20
    grade = float(g["odd_max_grade_fraction"])
    t_resp = float(g["t4_max_response_s"])
    d_clear = float(g["t4_usable_clearance_m"])
    omitted_above_t4 = sum(1 for _, v in omitted_speeds if v > t4_max_tested_mps)
    c02_checks: list[dict[str, object]] = [
        {
            "metric": "Omitted faster site speeds above T4 max (1.20 m/s)",
            "actual": omitted_above_t4,
            "limit": 0,
            "margin": -omitted_above_t4,
            "unit": "vehicle speeds",
            "pass": omitted_above_t4 == 0,
        }
    ]
    req_by_label: dict[str, tuple[float | None, float | None]] = {}
    for label, v_mps in omitted_speeds:
        stop_env = compute_stopping_envelope(
            speed_mps=v_mps,
            response_s=t_resp,
            brake_decel_mps2=3.0,
            grade_fraction=grade,
            usable_clearance_m=d_clear,
            max_response_s=t_resp,
        )
        req_a_val = _opt_float(stop_env["required_brake_decel_mps2"])
        req_mu_val = _opt_float(stop_env["required_friction_mu"])
        req_by_label[label] = (req_a_val, req_mu_val)
        achievable = req_a_val is not None and req_mu_val is not None
        if not achievable:
            c02_checks.append(
                {
                    "metric": f"{label} @ 15% downhill req. decel (for 1.20 m stop)",
                    "actual": None,
                    "limit": 3.0,
                    "margin": None,
                    "unit": "m/s^2 (reaction distance >= usable clearance)",
                    "pass": achievable,
                }
            )
        else:
            assert req_a_val is not None and req_mu_val is not None
            c02_checks.append(
                {
                    "metric": f"{label} @ 15% downhill req. decel (for 1.20 m stop)",
                    "actual": round(req_a_val, 3),
                    "limit": 3.0,
                    "margin": round(3.0 - req_a_val, 3),
                    "unit": "m/s^2 (vs 3.0 ref; mu_req=" + f"{req_mu_val:.3f})",
                    "pass": req_a_val <= 3.0 and req_mu_val <= 0.6,
                }
            )
    ctl_req_a, ctl_req_mu = req_by_label["OCE-CTL-01 (manual 6 km/h)"]
    mc06_req_a, mc06_req_mu = req_by_label["DD04-MC-06 (8 km/h)"]
    tr_req_a, tr_req_mu = req_by_label["Site delivery tractor (15 km/h)"]
    g_sin_15 = GRAVITY_MPS2 * (grade / math.hypot(1.0, grade))

    def _fmt_req(req_a: float | None, req_mu: float | None) -> str:
        if req_a is None or req_mu is None:
            return "unachievable (reaction >= clearance)"
        return f"{req_a:.2f} m/s^2 (mu={req_mu:.3f})"

    c02 = {
        "id": "ENG-C02",
        "title": "T4 PLr d stop-matrix speed omissions and 15% downhill slope braking infeasibility",
        "severity": "CRITICAL",
        "status": "FAIL" if any(not chk["pass"] for chk in c02_checks) else "PASS",
        "epistemic_label": "target / assumption / TBD (DI-BRK-001 TBD; simulated physics)",
        "oce_refs": ["DI-SPD-001", "DI-MASS-001", "DI-BRK-001", "IF-HV-002", "IF-SAF-001", "IF-SAF-002"],
        "acms_refs": ["ACMS-IF-036", "P-1 T4", "DD04-MC-02", "DD04-MC-06", "H-04", "H-08"],
        "quantitative_checks": c02_checks,
        "summary": (
            "P-1 T4 tests stopping only at 0.3, 0.6, 0.83, and 1.2 m/s inside 1.20 m usable clearance "
            "(1.35 m zone - 0.15 m margin, <=100 ms response), omitting OCE-CTL-01 (0.8 m/s sim, "
            f"{ctl_manual_mps:.2f} m/s manual), MC-02 (1.11 m/s), MC-06 (2.22 m/s, 8 t), and site tractors "
            f"(4.17 m/s, 20 t). On the 15% ODD downhill grade (g*sin(theta) = {g_sin_15:.3f} m/s^2), "
            f"stopping inside 1.20 m requires {_fmt_req(ctl_req_a, ctl_req_mu)} for CTL-01 manual, "
            f"{_fmt_req(mc06_req_a, mc06_req_mu)} for MC-06, and {_fmt_req(tr_req_a, tr_req_mu)} "
            "(physically infeasible on soil/wet concrete) for tractors."
        ),
        "engineering_resolution": (
            "Enforce grade-dependent ODD speed caps derived from measured braking deceleration (DI-BRK-001), "
            "expand detection zones for wheeled/tracked site carriers, and verify independent spring-applied "
            "braking plus mechanical holding rather than torque-off."
        ),
    }

    flt002_arm_kg = float(machines_by_id["DD06-FLT-002"]["payload_kg"])
    m2_mass_kg = float(machines_by_id["M2"]["mass_kg"])
    routine_module_kg = 20.0
    heavy_cartridge_min_kg = min(
        float(c["mass_kg"]) for c in CARTRIDGE_CATALOG if float(c["mass_kg"]) >= 35.0
    )
    ct02_mass_kg = float(cartridges_by_id["DD02-CT-02"]["mass_kg"])
    bay_cap_kg = float(g["bay_mass_cap_kg"])
    c03 = {
        "id": "ENG-C03",
        "title": "Maintenance crawler mass/arm-payload mismatch vs. modules and cartridges",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target (evidence grade C cited / D asserted)",
        "oce_refs": ["DI-ROC-001"],
        "acms_refs": ["DD06-FLT-002", "M2", "DD02-CT-01..07", "DD05 AS-02", "ACMS-IF-011"],
        "quantitative_checks": [
            {"metric": "DD06-FLT-002 arm (8 kg) vs routine module (20 kg)", "actual": flt002_arm_kg, "limit": routine_module_kg, "margin": flt002_arm_kg - routine_module_kg, "unit": "kg", "pass": flt002_arm_kg >= routine_module_kg},
            {"metric": "DD06-FLT-002 arm (8 kg) vs typical cartridges (35-70 kg)", "actual": flt002_arm_kg, "limit": heavy_cartridge_min_kg, "margin": flt002_arm_kg - heavy_cartridge_min_kg, "unit": "kg", "pass": flt002_arm_kg >= heavy_cartridge_min_kg},
            {"metric": "M2 body mass (80 kg) vs AHU/ERV cartridge (180 kg)", "actual": m2_mass_kg, "limit": ct02_mass_kg, "margin": m2_mass_kg - ct02_mass_kg, "unit": "kg", "pass": m2_mass_kg >= ct02_mass_kg},
            {"metric": "M2 body mass (80 kg) vs ACMS-IF-011 bay cap (250 kg)", "actual": m2_mass_kg, "limit": bay_cap_kg, "margin": m2_mass_kg - bay_cap_kg, "unit": "kg", "pass": m2_mass_kg >= bay_cap_kg},
        ],
        "summary": (
            "DD06-FLT-002 specifies a 150 kg crawler with only an 8 kg manipulator arm, while DD02 M2 is "
            "specified as an 80 kg mobile manipulator without an independent lift rating. Neither can handle "
            "20 kg routine modules (-12 kg shortfall on FLT-002), 35-70 kg cartridges (CT-01/03/05/07), "
            "180 kg AHU/ERV (CT-02), or the 250 kg bay cap without an integrated overhead hoist/gantry or rail anchor."
        ),
        "engineering_resolution": (
            "Unify M2 and DD06-FLT-002 into one manipulator mass/payload spec (>=25 kg arm at full reach for SAC-0/1 "
            "modules), mandate bay-integrated 250 kg lift assist for all cartridges >20 kg, and prove tipping stability."
        ),
    }

    tallest_cartridge_mm = max(float(c["height_mm"]) for c in CARTRIDGE_CATALOG)
    gallery_clear_h_mm = float(g["gallery_clear_height_mm"])
    bay_opening_h_mm = tallest_cartridge_mm + float(g["bay_opening_clearance_add_mm"])
    hoist_stack_low_mm = 150.0
    hoist_stack_high_mm = 350.0
    c04 = {
        "id": "ENG-C04",
        "title": "2,100 mm gallery height vs. 2,100 mm cartridges, 2,125 mm bay opening, and hoist clearance",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target / assumption (parametric hoist stack 150-350 mm)",
        "oce_refs": ["IF-MEC-007"],
        "acms_refs": ["ACMS-IF-015", "DD02-CT-02", "DD02-CT-06", "DD06-ACC-001", "P-1 T2"],
        "quantitative_checks": [
            {"metric": "Tallest cartridge (DD02-CT-02/CT-06) vs gallery clear height", "actual": tallest_cartridge_mm, "limit": gallery_clear_h_mm, "margin": gallery_clear_h_mm - tallest_cartridge_mm, "unit": "mm", "pass": tallest_cartridge_mm < gallery_clear_h_mm},
            {"metric": "Bay opening (cell + 25 mm) vs gallery clear height", "actual": bay_opening_h_mm, "limit": gallery_clear_h_mm, "margin": gallery_clear_h_mm - bay_opening_h_mm, "unit": "mm", "pass": bay_opening_h_mm <= gallery_clear_h_mm},
            {"metric": "Bay opening + min overhead hoist stack (150 mm) vs gallery height", "actual": bay_opening_h_mm + hoist_stack_low_mm, "limit": gallery_clear_h_mm, "margin": gallery_clear_h_mm - (bay_opening_h_mm + hoist_stack_low_mm), "unit": "mm", "pass": (bay_opening_h_mm + hoist_stack_low_mm) <= gallery_clear_h_mm},
            {"metric": "Bay opening + max overhead hoist stack (350 mm) vs gallery height", "actual": bay_opening_h_mm + hoist_stack_high_mm, "limit": gallery_clear_h_mm, "margin": gallery_clear_h_mm - (bay_opening_h_mm + hoist_stack_high_mm), "unit": "mm", "pass": (bay_opening_h_mm + hoist_stack_high_mm) <= gallery_clear_h_mm},
        ],
        "summary": (
            "ACMS-IF-015 sets gallery clear height to 2,100 mm, while DD02-CT-02 (AHU/ERV, 180 kg) and "
            "DD02-CT-06 (battery buffer, 220 kg) are 2,100 mm tall with bay openings of cell+25 mm = 2,125 mm "
            "(-25 mm deficit before any lift hardware). Adding a 150-350 mm overhead bay gantry/hoist stack "
            "produces a -175 to -375 mm headroom deficit."
        ),
        "engineering_resolution": (
            "Either cap all full-height cartridges at 1,800 mm (leaving 300 mm clear for rail/hoist and opening margin) "
            "or raise gallery structural clear height to >=2,500 mm (matching 2,700 mm habitable ceiling datum)."
        ),
    }

    mc07 = machines_by_id["DD04-MC-07"]
    mc08 = machines_by_id["DD04-MC-08"]
    mc09 = machines_by_id["DD04-MC-09"]
    primary_w_m = float(g["gallery_primary_width_mm"]) / 1000.0
    gallery_h_m = gallery_clear_h_mm / 1000.0
    door_w_m = float(g["service_door_width_mm"]) / 1000.0
    mc07_diag_m = math.hypot(float(mc07["length_m"]), float(mc07["width_m"]))
    mc08_h_m = float(mc08["height_m"])
    mc09_w_m = float(mc09["width_m"])
    mc09_diag_m = math.hypot(float(mc09["length_m"]), mc09_w_m)
    c05 = {
        "id": "ENG-C05",
        "title": "Indoor construction robot geometric clashes (MC-07, MC-08, MC-09 vs. gallery and door)",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target (evidence grade C cited / D asserted)",
        "oce_refs": ["DI-ENV-W001"],
        "acms_refs": ["DD04-MC-07", "DD04-MC-08", "DD04-MC-09", "ACMS-IF-015", "DD02 s4.3"],
        "quantitative_checks": [
            {"metric": "MC-07 plan diagonal (1.60 x 0.90 m) vs 1.80 m gallery turn width", "actual": round(mc07_diag_m, 4), "limit": primary_w_m, "margin": round(primary_w_m - mc07_diag_m, 4), "unit": "m", "pass": mc07_diag_m < primary_w_m},
            {"metric": "MC-08 height (2.10 m) vs 2.10 m gallery ceiling", "actual": mc08_h_m, "limit": gallery_h_m, "margin": round(gallery_h_m - mc08_h_m, 4), "unit": "m", "pass": mc08_h_m < gallery_h_m},
            {"metric": "MC-09 width (1.30 m) vs 1.20 m service door", "actual": mc09_w_m, "limit": door_w_m, "margin": round(door_w_m - mc09_w_m, 4), "unit": "m", "pass": mc09_w_m < door_w_m},
            {"metric": "MC-09 plan diagonal (2.40 x 1.30 m) vs 1.80 m gallery turn width", "actual": round(mc09_diag_m, 4), "limit": primary_w_m, "margin": round(primary_w_m - mc09_diag_m, 4), "unit": "m", "pass": mc09_diag_m < primary_w_m},
        ],
        "summary": (
            "Indoor S4A/S4B machines violate permanent building envelopes: MC-07's 1.836 m diagonal exceeds "
            "the 1.80 m gallery (-36 mm); MC-08's 2.10 m height has 0 mm headroom under the 2.10 m gallery "
            "ceiling; and MC-09's 1.30 m width cannot fit through the 1.20 m service door (-100 mm) and has "
            "a 2.729 m diagonal."
        ),
        "engineering_resolution": (
            "Redesign MC-07/MC-08/MC-09 within a common <=0.90 m wide x <=1.85 m high x <=1.50 m long "
            "chassis envelope (diagonal <=1.75 m) or widen service doors to >=1.50 m and galleries before fit-out."
        ),
    }

    cartridge_depth_mm = max(float(c["depth_mm"]) for c in CARTRIDGE_CATALOG)
    m2_length_m = float(machines_by_id["M2"]["length_m"])
    m2_width_m = float(machines_by_id["M2"]["width_m"])
    remaining_concrete_shell_mm = float(g["wall_printed_shell_mm"]) - float(g["cartridge_wall_recess_mm"])
    remaining_nonstructural_backing_mm = float(g["wall_total_mm"]) - float(g["cartridge_wall_recess_mm"])
    axial_pullout_m2_length_mm = cartridge_depth_mm + m2_length_m * 1000.0
    side_load_manip_allowance_mm = 150.0
    axial_pullout_m2_width_mm = cartridge_depth_mm + m2_width_m * 1000.0 + side_load_manip_allowance_mm
    net_aisle_if_proj_inside_1800_mm = float(g["gallery_primary_width_mm"]) - float(g["cartridge_gallery_projection_mm"])
    pinch_w_mm = float(g["gallery_pinch_width_mm"])
    c06_checks = [
        {"metric": "Remaining printed structural concrete behind 250 mm recess", "actual": remaining_concrete_shell_mm, "limit": 100.0, "margin": remaining_concrete_shell_mm - 100.0, "unit": "mm (0 mm of 250 mm shell left)", "pass": remaining_concrete_shell_mm >= 100.0},
        {"metric": "Remaining total wall thickness behind recess (cavity + 12 mm skin only)", "actual": remaining_nonstructural_backing_mm, "limit": 250.0, "margin": remaining_nonstructural_backing_mm - 250.0, "unit": "mm", "pass": remaining_nonstructural_backing_mm >= 250.0},
        {"metric": "Axial pull-out (600 mm cartridge + 1,100 mm M2 length) vs 1,350 mm pinch", "actual": axial_pullout_m2_length_mm, "limit": pinch_w_mm, "margin": pinch_w_mm - axial_pullout_m2_length_mm, "unit": "mm", "pass": axial_pullout_m2_length_mm <= pinch_w_mm},
        {"metric": "Axial pull-out (600 mm + 1,100 mm M2 length) vs 1,450 mm net aisle (1,800 - 350 proj)", "actual": axial_pullout_m2_length_mm, "limit": net_aisle_if_proj_inside_1800_mm, "margin": net_aisle_if_proj_inside_1800_mm - axial_pullout_m2_length_mm, "unit": "mm", "pass": axial_pullout_m2_length_mm <= net_aisle_if_proj_inside_1800_mm},
        {"metric": "Side-load axial pull-out (600 mm + 700 mm M2 + 150 mm gripper/wall margin) vs 1,350 mm pinch", "actual": axial_pullout_m2_width_mm, "limit": pinch_w_mm, "margin": pinch_w_mm - axial_pullout_m2_width_mm, "unit": "mm", "pass": axial_pullout_m2_width_mm <= pinch_w_mm},
    ]
    c06 = {
        "id": "ENG-C06",
        "title": "600 mm cartridge bay consumes entire 250 mm structural wall shell and fails axial pull-out in pinch/gallery",
        "severity": "CRITICAL",
        "status": "FAIL" if any(not chk["pass"] for chk in c06_checks) else "PASS",
        "epistemic_label": "target (evidence grade C cited / D asserted)",
        "oce_refs": [],
        "acms_refs": ["architecture-v1 s6", "architecture-v1 s8", "DD05 s4.3", "P-1 T2", "P-1 T5"],
        "quantitative_checks": c06_checks,
        "summary": (
            "Recessing a 600 mm cartridge bay 250 mm into a 312 mm exterior wall (250 mm structural printed "
            "shell + 50 mm cavity + 12 mm fibre-cement skin) cuts away 100% (250/250 mm) of the structural "
            "concrete shell and two-layer rebar cage, leaving only 62 mm of non-structural cavity/skin backing. "
            "Additionally, straight axial extraction (600 mm) plus M2's 1,100 mm length requires 1,700 mm, "
            "failing the 1,350 mm pinch (-350 mm) and any 1,450 mm net aisle (1,800 mm minus 350 mm projection, -250 mm)."
        ),
        "engineering_resolution": (
            "Mount cartridge bays exclusively on interior MSL spine walls (zero exterior structural shell penetration) "
            "or thicken exterior wall pilasters by >=250 mm; require >=2.15 m clear extraction zone in front of every "
            "600 mm bay or specify side-transfer M2 carriages."
        ),
    }

    m2_diag_m = math.hypot(m2_length_m, m2_width_m)
    acc006_turn_m = float(g["acc006_turn_spec_mm"]) / 1000.0
    acc006_route_m = float(g["acc006_marked_route_width_mm"]) / 1000.0
    rc = acc006_turn_m
    r_out = math.hypot(rc + m2_width_m / 2.0, m2_length_m / 2.0)
    r_in = rc - m2_width_m / 2.0
    swept_width_m = r_out - r_in
    inner_corner_radius_m = (rc - acc006_route_m / 2.0) * math.sqrt(2.0)
    inner_corner_limit_m = round(inner_corner_radius_m, 4)
    c07 = {
        "id": "ENG-C07",
        "title": "ACC-006 1.2 m turn specification contradicts M2 1.304 m diagonal and 1.80 m turn-node rule",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target (evidence grade C cited / D asserted)",
        "oce_refs": [],
        "acms_refs": ["ACC-006", "architecture-v1 s6", "architecture-v1 s9", "M2"],
        "quantitative_checks": [
            {"metric": "M2 diagonal (1.10 x 0.70 m) vs ACC-006 1.20 m turn circle", "actual": round(m2_diag_m, 4), "limit": acc006_turn_m, "margin": round(acc006_turn_m - m2_diag_m, 4), "unit": "m", "pass": m2_diag_m <= acc006_turn_m},
            {"metric": "ACC-006 1.20 m turn vs v1 normative 1.80 m turn node", "actual": acc006_turn_m, "limit": primary_w_m, "margin": round(acc006_turn_m - primary_w_m, 4), "unit": "m", "pass": acc006_turn_m >= primary_w_m},
            {"metric": "ACC-006 0.90 m route vs M2 straight width (0.70 m) + pinch std (1.35 m)", "actual": acc006_route_m, "limit": pinch_w_mm / 1000.0, "margin": round(acc006_route_m - pinch_w_mm / 1000.0, 4), "unit": "m", "pass": acc006_route_m >= pinch_w_mm / 1000.0},
            {
                "metric": "Swept inner arc radius R_in at R_c=1.20 m vs orthogonal 0.90 m inner corner",
                "actual": round(r_in, 4),
                "limit": inner_corner_limit_m,
                "margin": round(r_in - inner_corner_limit_m, 4),
                "unit": f"m (R_out={r_out:.3f} m; swept track width {swept_width_m:.3f} m)",
                "pass": r_in >= inner_corner_radius_m,
            },
        ],
        "summary": (
            "Architecture v1 s9 ACC-006 retains DD06's 'Marked route 900 mm, 1.2 m turn', directly contradicting "
            "v1 s6's rule that M2 (1.10 x 0.70 m, exact diagonal 1.3038 m) turns only at 1.80 m nodes and "
            "travels straight through 1.35 m pinches. As a turning envelope, 1.20 m is -104 mm smaller than M2's "
            "diagonal (-600 mm below 1.80 m). Even if read as a 1.20 m centerline radius, an orthogonal 900 mm "
            f"corridor places its inner corner at {inner_corner_limit_m:.4f} m while M2's inner wheel sweeps "
            f"R_in = {r_in:.2f} m (margin {r_in - inner_corner_limit_m:+.4f} m, R_out = {r_out:.3f} m)."
        ),
        "engineering_resolution": (
            "Update ACC-006 to enforce >=1.80 m turn nodes (matching v1 s6), 1.35 m straight-only pinch clearance, "
            "and 0.90 m strictly as dead-end straight-in/straight-out terminal alcoves."
        ),
    }

    coupler_families_v1 = _req_str_tuple(g["coupler_families_v1"], "coupler_families_v1")
    v1_families = len(coupler_families_v1)
    t1_families = _req_int(g["coupler_families_t1_tested"], "coupler_families_t1_tested")
    plate_keyed = _req_int(g["coupler_plate_keyed_ports"], "coupler_plate_keyed_ports")
    plate_condensate = _req_int(g["coupler_plate_condensate_ports"], "coupler_plate_condensate_ports")
    plate_total = plate_keyed + plate_condensate
    c08 = {
        "id": "ENG-C08",
        "title": "Coupler family count mismatch (7 named in v1 vs. 6 tested in T1 vs. 4 keyed + condensate plate)",
        "severity": "MEDIUM",
        "status": "FAIL",
        "epistemic_label": "target (evidence grade C cited / D asserted)",
        "oce_refs": [],
        "acms_refs": ["architecture-v1 s8", "DD02 s4.4", "P-1 T1", "ACMS-IF-012"],
        "quantitative_checks": [
            {"metric": "T1 tested coupler families vs v1 named families (7)", "actual": t1_families, "limit": v1_families, "margin": t1_families - v1_families, "unit": "families", "pass": t1_families >= v1_families},
            {"metric": "300 x 400 mm plate keyed ports (4) vs v1 families (7)", "actual": plate_keyed, "limit": v1_families, "margin": plate_keyed - v1_families, "unit": "ports", "pass": plate_keyed >= v1_families},
            {"metric": "Plate total incl. condensate (5) vs v1 families (7)", "actual": plate_total, "limit": v1_families, "margin": plate_total - v1_families, "unit": "ports (F-AIR, F-REF unallocated)", "pass": plate_total >= v1_families},
        ],
        "summary": (
            f"Architecture v1 s8 names {v1_families} coupler families ({', '.join(coupler_families_v1)}), "
            f"but P-1 T1 endurance tests only {t1_families} families (6,000 cycles = 6 x 1,000), and the standard "
            f"300 x 400 mm coupler plate exposes only {plate_keyed} keyed ports plus {plate_condensate} "
            "condensate port (5 total), leaving F-AIR and F-REF unallocated on the standard plate."
        ),
        "engineering_resolution": (
            "Define per-cartridge-class plate variants (standard hydronic/electrical 4+1 plate vs. HVAC/air F-AIR "
            "and outdoor monobloc F-REF plates) and expand P-1 T1 to all 7 families (7,000 cycles) or explicitly "
            "exclude F-REF from blind-mate robot coupling."
        ),
    }

    flt006_min_mm = float(machines_by_id["DD06-FLT-006"]["width_m"]) * 1000.0
    drain_max_mm = float(g["drain_manifold_max_mm"])
    drain_min_mm = float(g["drain_manifold_min_mm"])
    tbd_s4b_count = sum(1 for m in ACMS_MACHINE_CATALOG if m["stage"] == "S4B" and m["status"] == "TBD")
    c09 = {
        "id": "ENG-C09",
        "title": "Pipe crawler DN 100-400 vs. 40-75 mm drain manifold, unspecified MC-12..14 envelopes, and 55 kg vs. 11x20 kg battery discrepancy",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target / TBD (evidence grade C cited / D asserted)",
        "oce_refs": [],
        "acms_refs": ["DD06-FLT-006", "DD05-MOD-006", "MC-12", "MC-13", "MC-14", "DD05-MOD-012", "architecture-v1 s4/s6/s8"],
        "quantitative_checks": [
            {"metric": "Pipe crawler min diameter (100 mm) vs drain manifold max (75 mm)", "actual": flt006_min_mm, "limit": drain_max_mm, "margin": drain_max_mm - flt006_min_mm, "unit": "mm", "pass": flt006_min_mm <= drain_max_mm},
            {"metric": "Pipe crawler min diameter (100 mm) vs drain dry-break (40 mm)", "actual": flt006_min_mm, "limit": drain_min_mm, "margin": drain_min_mm - flt006_min_mm, "unit": "mm", "pass": flt006_min_mm <= drain_min_mm},
            {"metric": "S4B machine classes lacking dimensional envelopes (MC-12..MC-14)", "actual": tbd_s4b_count, "limit": 0, "margin": -tbd_s4b_count, "unit": "machine classes", "pass": tbd_s4b_count == 0},
            {"metric": "DD05-MOD-012 battery module (55 kg) vs v1 20 kg module limit", "actual": 55.0, "limit": routine_module_kg, "margin": routine_module_kg - 55.0, "unit": "kg", "pass": 55.0 <= routine_module_kg},
        ],
        "summary": (
            "Three cross-stage hardware inconsistencies remain unresolved: (1) DD06-FLT-006 pipe crawler "
            "(DN 100-400) cannot enter the 40-75 mm DD05-MOD-006 drain manifold (-25 to -60 mm); (2) v1 s4 "
            "introduces MC-12, MC-13, and MC-14 for Stage S4B fit-out with zero envelope, mass, or speed specs; "
            "and (3) DD05-MOD-012 lists a 55 kg battery module contradicting v1's 11 x 20 kg modular pack (-35 kg excess)."
        ),
        "engineering_resolution": (
            "Add a DN 40-75 micro-jetting/borescope end-effector to the M2 tool magazine for branch drains; publish "
            "normative envelopes for MC-12..14 within the 1.20 m door / 1.80 m turn-node budget; and retire the 55 kg "
            "DD05-MOD-012 mass in favor of the 11 x 20 kg v1 pack."
        ),
    }

    ctl_v = _require_param_float(by_id, "DI-BAT-V001")
    ctl_kwh = _require_param_float(by_id, "DI-BAT-E001")
    dock_v = float(g["maint_dock_voltage_v"])
    dock_a = float(g["maint_dock_current_a"])
    dock_kw = (dock_v * dock_a) / 1000.0
    ctl_charge_hours_ideal = ctl_kwh / dock_kw
    if020_min_kwh = float(g["site_buffer_if020_min_kwh"])
    v1_v0_total_kwh = float(g["site_buffer_v1_v0_total_kwh"])
    v1_v0_reserve_kwh = float(g["site_buffer_v1_v0_reserve_kwh"])
    buffer_deficit_kwh = if020_min_kwh - v1_v0_total_kwh
    reserve_deficit_kwh = if020_min_kwh - v1_v0_reserve_kwh
    c10 = {
        "id": "ENG-C10",
        "title": "Cross-fleet power/voltage mismatch (96 V / 30 kWh CTL-01 vs. 48 V 10 A docks) and 300 kWh vs. 480 kWh site buffer",
        "severity": "HIGH",
        "status": "FAIL",
        "epistemic_label": "target / assumption (evidence grade C cited / D asserted)",
        "oce_refs": ["DI-BAT-V001", "DI-BAT-E001", "IF-HV-004", "IF-LV-001"],
        "acms_refs": ["ACC-004", "DD06-IF-008", "ACMS-IF-020", "architecture-v1 s11"],
        "quantitative_checks": [
            {"metric": "Maintenance dock voltage (48 V) vs CTL-01 nominal pack (96 V)", "actual": dock_v, "limit": ctl_v, "margin": dock_v - ctl_v, "unit": "V (2:1 voltage mismatch)", "pass": dock_v >= ctl_v},
            {"metric": "Ideal recharge time of 30 kWh CTL-01 on 480 W (48 V x 10 A) dock", "actual": round(ctl_charge_hours_ideal, 2), "limit": 4.0, "margin": round(4.0 - ctl_charge_hours_ideal, 2), "unit": "hours", "pass": ctl_charge_hours_ideal <= 4.0},
            {"metric": "ACMS-IF-020 min buffer (300 kWh) vs v1 s11 V0/V1/V3 total (480 kWh)", "actual": if020_min_kwh, "limit": v1_v0_total_kwh, "margin": buffer_deficit_kwh, "unit": "kWh", "pass": buffer_deficit_kwh >= 0.0},
            {"metric": "ACMS-IF-020 min buffer (300 kWh) vs v1 s11 4 h essential reserve (360 kWh)", "actual": if020_min_kwh, "limit": v1_v0_reserve_kwh, "margin": reserve_deficit_kwh, "unit": "kWh", "pass": reserve_deficit_kwh >= 0.0},
        ],
        "summary": (
            f"OCE-CTL-01 uses a {ctl_v:.0f} V / {ctl_kwh:.0f} kWh LFP traction pack (IF-HV-004), incompatible "
            f"with ACMS's {dock_v:.0f} V / {dock_a:.0f} A ({dock_kw:.2f} kW) maintenance docks (ACC-004), which "
            f"would take {ctl_charge_hours_ideal:.1f} h even at 100% conversion efficiency. Meanwhile, ACMS-IF-020 "
            "pins a 300 kWh site buffer minimum, falling -180 kWh short of architecture-v1 s11's 480 kWh dual-bank "
            "requirement (and -60 kWh short of the 360 kWh essential-only 4 h reserve)."
        ),
        "engineering_resolution": (
            "Separate site HV charging bays (96 V DC / >=10-15 kW fast charger with IF-HV-004 BMS interlocks) "
            "from indoor 48 V maintenance docks, and update ACMS-IF-020 to >=480 kWh (V0/V1/V3), 960 kWh (V2), "
            "1,720 kWh (V4) matching architecture-v1 s11."
        ),
    }

    all_contradictions = [c01, c02, c03, c04, c05, c06, c07, c08, c09, c10]
    for item in all_contradictions:
        item["status"] = "FAIL" if any(not chk["pass"] for chk in item["quantitative_checks"]) else "PASS"
    return all_contradictions


def compute_tbd_parametric_sensitivity(
    design_inputs: OceDesignInputs | Mapping[str, object],
) -> dict[str, object]:
    """Bounded parametric sensitivity sweeps for TBD OCE-CTL-01 parameters."""
    by_id = _resolve_design_inputs_by_id(design_inputs)
    m_veh_kg = _require_param_float(by_id, "DI-MASS-001")
    m_roc_kg = _require_param_float(by_id, "DI-ROC-001")
    v_manual_mps = _require_param_float(by_id, "DI-SPD-001") / 3.6
    p_trac_total_kw = 2.0 * _require_param_float(by_id, "DI-TRAC-P001")
    p_hyd_kw = _require_param_float(by_id, "DI-HYD-P001")
    e_batt_kwh = _require_param_float(by_id, "DI-BAT-E001")

    grade = float(BUILDING_GEOMETRY["odd_max_grade_fraction"])
    sin_t = grade / math.hypot(1.0, grade)
    cos_t = 1.0 / math.hypot(1.0, grade)
    d_clear = float(BUILDING_GEOMETRY["t4_usable_clearance_m"])
    t_resp = float(BUILDING_GEOMETRY["t4_max_response_s"])

    braking_sweep: list[dict[str, object]] = []
    for a_brake in (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5):
        env_15 = compute_stopping_envelope(
            speed_mps=v_manual_mps,
            response_s=t_resp,
            brake_decel_mps2=a_brake,
            grade_fraction=grade,
            usable_clearance_m=d_clear,
            max_response_s=t_resp,
        )
        env_0 = compute_stopping_envelope(
            speed_mps=v_manual_mps,
            response_s=t_resp,
            brake_decel_mps2=a_brake,
            grade_fraction=0.0,
            usable_clearance_m=d_clear,
            max_response_s=t_resp,
        )
        d_stop_15_raw = _opt_float(env_15["stopping_distance_m"])
        d_stop_0_raw = _opt_float(env_0["stopping_distance_m"])
        d_stop_manual_15 = round(d_stop_15_raw, 4) if d_stop_15_raw is not None else None
        d_stop_manual_0 = round(d_stop_0_raw, 4) if d_stop_0_raw is not None else None
        v_cap_15 = round(float(env_15["odd_speed_cap_mps"]), 4)
        v_cap_0 = round(float(env_0["odd_speed_cap_mps"]), 4)
        a_net_15 = round(float(env_15["net_decel_mps2"]), 4)
        mu_req_15 = round(a_brake / (GRAVITY_MPS2 * cos_t), 4)
        braking_sweep.append(
            {
                "brake_decel_mps2": a_brake,
                "param_status": "TBD (DI-BRK-001 parametric)",
                "mu_required_on_15pct": mu_req_15,
                "net_decel_15pct_mps2": a_net_15,
                "ctl01_manual_stop_0pct_m": d_stop_manual_0,
                "ctl01_manual_stop_15pct_m": d_stop_manual_15,
                "ctl01_manual_within_1_20m_on_15pct": d_stop_manual_15 is not None and d_stop_manual_15 <= d_clear,
                "odd_speed_cap_0pct_mps": v_cap_0,
                "odd_speed_cap_15pct_mps": v_cap_15,
            }
        )

    z_load_m = 1.10
    a_brake_dyn = 3.0
    iso_ctl_35pct_sf = 1.0 / 0.35
    stability_sweep: list[dict[str, object]] = []
    for track_len_m in (1.10, 1.30, 1.50):
        x_cg_m = 0.55 * track_len_m
        for z_cg_m in (0.55, 0.70, 0.85):
            for overhang_m in (0.50, 0.70, 0.90):
                m_restore = m_veh_kg * GRAVITY_MPS2 * (x_cg_m * cos_t - z_cg_m * sin_t)
                m_tip = m_roc_kg * GRAVITY_MPS2 * (overhang_m * cos_t + z_load_m * sin_t)
                tipping_sf: float | None = round(m_restore / m_tip, 3) if m_tip > 0.0 else None
                m_restore_dyn = m_veh_kg * (GRAVITY_MPS2 * x_cg_m * cos_t - a_brake_dyn * z_cg_m)
                m_tip_dyn = m_roc_kg * (GRAVITY_MPS2 * overhang_m * cos_t + a_brake_dyn * z_load_m)
                dyn_sf: float | None = round(m_restore_dyn / m_tip_dyn, 3) if m_tip_dyn > 0.0 else None
                stability_sweep.append(
                    {
                        "track_contact_length_m": track_len_m,
                        "veh_cg_height_m": z_cg_m,
                        "load_overhang_m": overhang_m,
                        "load_carry_height_m": z_load_m,
                        "grade_fraction": grade,
                        "restoring_moment_knm": round(m_restore / 1000.0, 3),
                        "tipping_moment_knm": round(m_tip / 1000.0, 3),
                        "static_tipping_factor": tipping_sf,
                        "dynamic_braking_tipping_factor_at_3mps2": dyn_sf,
                        "meets_2x_iso_roc_margin": tipping_sf is not None and tipping_sf >= 2.0,
                        "meets_iso_ctl_35pct_margin": tipping_sf is not None and tipping_sf >= iso_ctl_35pct_sf,
                        "meets_dynamic_braking_stability": dyn_sf is not None and dyn_sf >= 1.5,
                        "param_status": "TBD (DI-STR-001/DI-ROC-001 parametric)",
                    }
                )

    hyd_eff = 0.85
    hydraulic_sweep: list[dict[str, object]] = []
    for pressure_mpa in (16.0, 18.0, 20.0, 22.0, 25.0):
        max_flow_lpm = round((hyd_eff * p_hyd_kw * 60.0) / pressure_mpa, 2)
        bore_m = 0.063
        dual_area_m2 = 2.0 * math.pi * (bore_m / 2.0) ** 2
        gross_force_kn = round((pressure_mpa * 1e6 * dual_area_m2) / 1000.0, 2)
        hydraulic_sweep.append(
            {
                "relief_pressure_mpa": pressure_mpa,
                "pump_power_cap_kw": p_hyd_kw,
                "assumed_pump_efficiency": hyd_eff,
                "max_flow_lpm": max_flow_lpm,
                "illustrative_dual_63mm_cyl_force_kn": gross_force_kn,
                "auxiliary_circuit_available": False,
                "param_status": "TBD (DI-HYD-002 parametric)",
            }
        )

    installed_kw = p_trac_total_kw + p_hyd_kw
    usable_soc = 0.85
    drivetrain_eff = 0.88
    thermal_sweep: list[dict[str, object]] = []
    for duty_fraction in (0.20, 0.35, 0.50, 0.65, 0.75):
        mech_kw = installed_kw * duty_fraction
        elec_draw_kw = mech_kw / drivetrain_eff
        heat_loss_kw = elec_draw_kw - mech_kw
        if elec_draw_kw <= 0.0:
            runtime_h: float | None = None
            charges_per_shift: float | None = None
        else:
            runtime_raw = (e_batt_kwh * usable_soc) / elec_draw_kw
            runtime_h = round(runtime_raw, 2)
            charges_per_shift = round(10.0 / runtime_raw, 2) if runtime_raw > 0.0 else None
        thermal_sweep.append(
            {
                "duty_fraction_of_40kw": duty_fraction,
                "mean_electrical_draw_kw": round(elec_draw_kw, 2),
                "waste_heat_rejection_kw": round(heat_loss_kw, 2),
                "usable_energy_kwh_85pct_soc": round(e_batt_kwh * usable_soc, 2),
                "estimated_runtime_h": runtime_h,
                "charges_per_10h_shift": charges_per_shift,
                "param_status": "TBD (DI-THM-001 parametric)",
            }
        )

    return {
        "epistemic_label": "TBD parametric sensitivity / simulated (never a validated design specification)",
        "thresholds": {
            "t4_max_speed_mps": 1.20,
            "ctl01_manual_speed_mps": round(v_manual_mps, 4),
            "static_tipping_min_sf": 2.0,
            "iso_ctl_35pct_sf": round(iso_ctl_35pct_sf, 4),
            "dynamic_braking_min_sf": 1.5,
            "thermal_block_h": 1.0,
            "thermal_target_h": 2.0,
        },
        "braking_deceleration_sweep": braking_sweep,
        "downhill_tipping_stability_sweep": stability_sweep,
        "hydraulic_pressure_flow_sweep": hydraulic_sweep,
        "thermal_endurance_sweep": thermal_sweep,
    }


def run_pillar1_analysis(root: str | Path | None = None) -> dict[str, object]:
    """Execute complete Pillar 1 OCE-CTL-01 <-> ACMS-01 engineering audit."""
    resolved = discover_root(root)
    _resolve_confined_file(resolved, ACMS_GATE_REGISTER_REL)
    gates, gate_counts = load_gates(resolved)
    di = load_oce_design_inputs(resolved)
    adr0002_check = verify_adr0002_alignment(resolved, di)
    ia = audit_oce_acms_interfaces(resolved)
    pin_check = verify_corpus_pins_live(resolved)
    compat = evaluate_machine_compatibility(di, ia)
    contradictions = detect_engineering_contradictions(resolved, di, ia)
    sensitivity = compute_tbd_parametric_sensitivity(di)

    return {
        "pillar": "pillar_1_oce_acms_alignment",
        "verdict": VERDICT,
        "evidence_boundary": EVIDENCE_BOUNDARY,
        "gates_signed": gate_counts.get("signed", 0),
        "gates_total": len(gates),
        "oce_design_inputs": di.as_dict(),
        "adr0002_clause_alignment": adr0002_check,
        "interface_coverage_audit": ia,
        "corpus_pin_verification": pin_check,
        "machine_compatibility": compat,
        "contradictions": contradictions,
        "contradiction_summary": {
            "total": len(contradictions),
            "failed": sum(1 for item in contradictions if item["status"] != "PASS"),
            "critical": sum(1 for item in contradictions if item["severity"] == "CRITICAL"),
            "high": sum(1 for item in contradictions if item["severity"] == "HIGH"),
            "medium": sum(1 for item in contradictions if item["severity"] == "MEDIUM"),
        },
        "tbd_parametric_sensitivity": sensitivity,
    }
