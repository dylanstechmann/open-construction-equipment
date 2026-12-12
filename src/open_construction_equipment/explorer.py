# SPDX-License-Identifier: Apache-2.0
"""Deterministic offline static explorer and acyclic portfolio summary receipt.

Generates four committed, source-checkout-only artifacts under `docs/`:
  1. `docs/data/explorer-bundle.json` (pure ASCII consolidated synthetic data)
  2. `docs/index.html` (zero-CDN offline HTML explorer with accessible tabs and
     clearly labeled CLIENT_PREVIEW_UNREVIEWED interactive sensitivity sliders)
  3. `docs/.nojekyll` (empty marker for GitHub Pages static serving)
  4. `docs/data/portfolio-summary.json` (compact, acyclic SHA-256 receipt)

Source-checkout-only: wheel installations intentionally omit `.scad` sources,
`schemas/`, `pyproject.toml`, and `docs/`, so explorer/receipt commands fail
closed with exit 2 outside a full source checkout.
"""

from __future__ import annotations

import csv as _csv
import datetime as _datetime
import hashlib as _hashlib
import json
from pathlib import Path
import re
import tomllib
from typing import Any

from .bunker import (
    load_bunker_input,
    load_bunker_registers,
    load_bunker_site,
    plan_bunker,
)
from .config import ConfigError
from .economics import compare_pathways, economics_result_json, load_economics_input
from .engineering import calculate_static_longitudinal, load_analysis_input
from .engineering_cases import (
    ANALYSIS_CASE_SPECS,
    calculate_cross_slope_fault,
    calculate_electrical_thermal_screen,
    calculate_forward_braking,
    calculate_hydraulic_screen,
    load_electrical_thermal_input,
    load_hydraulic_input,
    load_lc002_input,
    load_lc003_input,
)
from .fabrication_readiness import build_fabrication_readiness
from .physics import evaluate_physics, load_physics_input, physics_result_json
from .powertrain import compare_powertrains, load_powertrain_input, powertrain_result_json
from .resources import is_source_repository
from .workshop_campaign_bom_v1 import build_workshop_campaign_bom_v1

EXPLORER_BUNDLE_SCHEMA = "open-construction-equipment/explorer-bundle/1"
PORTFOLIO_SUMMARY_SCHEMA = "open-construction-equipment/portfolio-summary/1"
SCHEMA_VERSION = "1.0.0"
STATUS_ID = "SIMULATED_UNREVIEWED"

EXPLORER_BUNDLE_REL = "docs/data/explorer-bundle.json"
EXPLORER_HTML_REL = "docs/index.html"
EXPLORER_NOJEKYLL_REL = "docs/.nojekyll"
PORTFOLIO_SUMMARY_REL = "docs/data/portfolio-summary.json"

_HOST_PATH_RE = re.compile(
    r"(?:/home/[A-Za-z0-9._-]+|/workspace/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\|file://)",
    re.IGNORECASE,
)
_EXTERNAL_URL_RE = re.compile(
    r"(?:https?://|//cdn\.|<script\b[^>]*\bsrc=|<link\b[^>]*\bhref=|@import\s+url)",
    re.IGNORECASE,
)
_REQUIRED_SOURCE_FILES = (
    "pyproject.toml",
    "hardware/ctl01/cad/ctl01_concept.scad",
    "hardware/ctl01/cad/parameters.scad",
    "projects/bunker01/cad/bunker01_concept.scad",
    "projects/bunker01/cad/parameters.scad",
    "examples/fabrication-readiness/readiness.json",
    "docs/validation-and-release.md",
)
_PINNED_REPO_ARTIFACTS = (
    "examples/fabrication-readiness/readiness.json",
    "examples/settlement-001/contribution.json",
    "examples/settlement-002/contribution.json",
    "examples/settlement-003/operations-contribution.json",
    "examples/settlement-004/operations-contribution.json",
    "examples/settlement-005/operations-contribution.json",
    "examples/settlement-006/operations-contribution.json",
    "examples/settlement-007/operations-contribution.json",
    "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json",
)


def require_source_checkout(root: Path) -> None:
    """Fail closed when invoked from a wheel install without source-only files."""

    if not is_source_repository(root):
        raise ConfigError(
            "explorer and portfolio-summary commands require a full source checkout "
            "(with pyproject.toml, schemas/, docs/, and tracked .scad sources); unavailable in a wheel install"
        )
    missing = [rel for rel in _REQUIRED_SOURCE_FILES if not (root / rel).is_file()]
    if not (root / "schemas").is_dir():
        missing.append("schemas/")
    if missing:
        raise ConfigError(
            f"explorer and portfolio-summary require source checkout files: {', '.join(missing)}"
        )


def canonical_ascii_json_bytes(document: dict[str, Any]) -> bytes:
    """Encode pure-ASCII canonical JSON with sorted keys and LF newline."""

    text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("serialized explorer/receipt JSON must remain pure ASCII")
    return text.encode("ascii")


def canonical_ascii_json(document: dict[str, Any]) -> str:
    return canonical_ascii_json_bytes(document).decode("ascii")


def _sha256_bytes(payload: bytes) -> str:
    return _hashlib.sha256(payload).hexdigest()


def _assert_clean_text(text: str, label: str, *, forbid_external_urls: bool = False) -> None:
    if not text.isascii():
        raise ConfigError(f"{label} must remain pure ASCII")
    if _HOST_PATH_RE.search(text) is not None:
        raise ConfigError(f"{label} contains a prohibited host-specific path")
    if forbid_external_urls and _EXTERNAL_URL_RE.search(text) is not None:
        raise ConfigError(f"{label} contains a prohibited external URL or resource reference")


def _load_or_reuse_domain_data(root: Path, precomputed: dict[str, Any] | None) -> dict[str, Any]:
    cache = precomputed or {}

    analyses: dict[str, dict[str, Any]] = {}
    cached_analyses = cache.get("analyses") or {}
    loaders = (
        ("lc001", "examples/analysis/synthetic-lc001.json", load_analysis_input, calculate_static_longitudinal),
        ("lc002", "examples/analysis/synthetic-lc002.json", load_lc002_input, calculate_forward_braking),
        ("lc003", "examples/analysis/synthetic-lc003.json", load_lc003_input, calculate_cross_slope_fault),
        ("hydraulic", "examples/analysis/synthetic-hyd001.json", load_hydraulic_input, calculate_hydraulic_screen),
        ("electrical-thermal", "examples/analysis/synthetic-elc001.json", load_electrical_thermal_input, calculate_electrical_thermal_screen),
    )
    for case_key, rel_path, loader, evaluator in loaders:
        if case_key in cached_analyses and cached_analyses[case_key] is not None:
            analyses[case_key] = cached_analyses[case_key]
        else:
            analyses[case_key] = evaluator(loader(root / rel_path))

    physics = cache.get("physics")
    if physics is None:
        physics = json.loads(physics_result_json(evaluate_physics(load_physics_input(root / "examples/physics/synthetic-physics.json"))))

    powertrain = cache.get("powertrain")
    if powertrain is None:
        powertrain = json.loads(powertrain_result_json(compare_powertrains(load_powertrain_input(root / "examples/powertrain/synthetic-microgrid.json"))))

    economics = cache.get("economics")
    if economics is None:
        economics = json.loads(economics_result_json(compare_pathways(load_economics_input(root / "examples/economics/synthetic-pathways.json"))))

    bunker_result = cache.get("bunker_result")
    bunker_registers = cache.get("bunker_registers")
    if bunker_result is None or bunker_registers is None:
        bunker_model = load_bunker_input(root / "examples/bunker/synthetic-bunker01.json")
        bunker_registers = load_bunker_registers(
            root / "projects/bunker01/construction/work-breakdown.csv",
            root / "projects/bunker01/construction/quality-gates.csv",
            root / "projects/bunker01/construction/fleet-register.csv",
        )
        bunker_site = load_bunker_site(root / "projects/bunker01/site-inputs.json")
        bunker_result = plan_bunker(bunker_model, bunker_registers, bunker_site)

    readiness = cache.get("readiness")
    if readiness is None:
        readiness = build_fabrication_readiness(root)

    wcb = cache.get("workshop_campaign_bom")
    if wcb is None:
        wcb = build_workshop_campaign_bom_v1(
            root,
            scenario_path=root / "examples/settlement-007/scenario.json",
            task_assignments_path=root / "examples/settlement-007/hub/task-assignments.csv",
            site_summary_path=root / "examples/settlement-007/hub/site-summary.csv",
            counterfactual_path=root / "examples/settlement-007/hub/counterfactual-cap-inc.csv",
            energy_thermal_overlay_path=root / "examples/settlement-007/hub/energy-thermal-overlay.csv",
        )

    return {
        "analyses": analyses,
        "physics": physics,
        "powertrain": powertrain,
        "economics": economics,
        "bunker_result": bunker_result,
        "bunker_registers": bunker_registers,
        "readiness": readiness,
        "workshop_campaign_bom": wcb,
    }


def _repo_metadata(root: Path) -> dict[str, Any]:
    with (root / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)
    deps = project.get("project", {}).get("dependencies", [])
    version = str(project.get("project", {}).get("version", "0.5.0"))
    scad_in_src = list((root / "src").rglob("*.scad")) if (root / "src").is_dir() else []
    data_files = project.get("tool", {}).get("setuptools", {}).get("data-files", {})
    scad_in_wheel = 0
    for patterns in data_files.values():
        for pattern in patterns:
            for matched in root.glob(pattern):
                if matched.is_file() and matched.suffix.lower() == ".scad":
                    scad_in_wheel += 1
    tracked_scad = sorted((root / "hardware/ctl01/cad").glob("*.scad")) + sorted(
        (root / "projects/bunker01/cad").glob("*.scad")
    )
    schema_files = sorted((root / "schemas").glob("*.schema.json"))
    strict_schemas = 0
    for sp in schema_files:
        try:
            schema = json.loads(sp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"schema {sp.relative_to(root)} is not valid JSON: {exc}") from exc
        if isinstance(schema, dict) and schema.get("additionalProperties") is False:
            strict_schemas += 1
    return {
        "package_version": version,
        "runtime_dependencies_count": len(deps),
        "scad_in_src_or_wheel": len(scad_in_src) + scad_in_wheel,
        "tracked_openscad_source_count": len(tracked_scad),
        "schema_count_total": len(schema_files),
        "schema_count_strict": strict_schemas,
    }


def _curated_bunker_gates(bunker_registers: Any) -> list[dict[str, Any]]:
    """Return curated BG-001..BG-015 rows without raw requiredEvidence attribution traps."""

    rows: list[dict[str, Any]] = []
    for gate in bunker_registers.gates:
        if gate.status != "UNRESOLVED":
            raise ConfigError(f"BUNKER-01 gate {gate.gate_id} must remain UNRESOLVED")
        rows.append({
            "gate_id": gate.gate_id,
            "name": gate.name,
            "related_work_packages": list(gate.related_work_packages),
            "acceptance_authority": gate.acceptance_authority,
            "status": "UNRESOLVED",
            "acceptance_performed": False,
            "construction_authorized": False,
        })
    return rows


def _round_opt(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _analysis_summary_rows(analyses: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    lc1 = analyses["lc001"]
    lc2 = analyses["lc002"]
    lc3 = analyses["lc003"]
    hyd = analyses["hydraulic"]
    elc = analyses["electrical-thermal"]

    return [
        {
            "case": "lc001",
            "analysis_id": lc1["analysisId"],
            "analysis_type": lc1["analysisType"],
            "title": "Static longitudinal load-moment equilibrium",
            "acceptance_status": lc1["acceptanceStatus"],
            "review_status": lc1["reviewStatus"],
            "physical_validation_performed": lc1["physicalValidationPerformed"],
            "input_sha256": lc1["inputSha256"],
            "trace_ids": list(lc1["traceIds"]),
            "key_metrics": {
                "total_mass_kg": round(lc1["results"]["totalMass_kg"], 6),
                "combined_cg_x_m": round(lc1["results"]["combinedCgX_m"], 6),
                "front_reaction_N": round(lc1["results"]["supportReactions_N"]["front"], 3),
                "rear_reaction_N": round(lc1["results"]["supportReactions_N"]["rear"], 3),
                "min_static_moment_margin_Nm": round(lc1["results"]["staticMomentMargins_Nm"]["minimum"], 3),
                "zero_margin_payload_boundary_kg": _round_opt(
                    lc1["results"]["forwardZeroStaticMarginPayloadBoundary"]["payloadMass_kg"], 3
                ),
            },
            "exclusions": list(lc1["exclusions"]),
        },
        {
            "case": "lc002",
            "analysis_id": lc2["analysisId"],
            "analysis_type": lc2["analysisType"],
            "title": "Forward braking and dynamic longitudinal load transfer",
            "acceptance_status": lc2["acceptanceStatus"],
            "review_status": lc2["reviewStatus"],
            "physical_validation_performed": lc2["physicalValidationPerformed"],
            "input_sha256": lc2["inputSha256"],
            "trace_ids": list(lc2["traceIds"]),
            "key_metrics": {
                "supplied_stopping_distance_m": round(lc2["results"]["kinematicsAtSuppliedDeceleration"]["totalStoppingDistance_m"], 4),
                "adhesion_bound_stopping_distance_m": _round_opt(
                    lc2["results"]["kinematicsAtAdhesionBound"]["totalStoppingDistance_m"], 4
                ),
                "adhesion_utilization": round(lc2["results"]["brakingAndAdhesion"]["adhesionUtilization"], 4),
                "dynamic_load_transfer_N": round(lc2["results"]["dynamicLoadTransfer_N"], 3),
                "dynamic_rear_reaction_N": round(lc2["results"]["dynamicSupportReactions_N"]["rear"], 3),
                "zero_rear_decel_bound_mps2": _round_opt(
                    lc2["results"]["zeroRearReactionDecelerationBound"]["deceleration_mps2"], 4
                ),
            },
            "exclusions": list(lc2["exclusions"]),
        },
        {
            "case": "lc003",
            "analysis_id": lc3["analysisId"],
            "analysis_type": lc3["analysisType"],
            "title": "Cross-slope and single-drive asymmetric traction fault",
            "acceptance_status": lc3["acceptanceStatus"],
            "review_status": lc3["reviewStatus"],
            "physical_validation_performed": lc3["physicalValidationPerformed"],
            "input_sha256": lc3["inputSha256"],
            "trace_ids": list(lc3["traceIds"]),
            "key_metrics": {
                "min_combined_tip_margin_Nm": round(lc3["results"]["tipMomentMargins_Nm"]["minimumCombined"], 3),
                "lateral_sliding_utilization": round(lc3["results"]["slopeForces_N"]["lateralSlidingUtilization"], 4),
                "faulted_track_mode": lc3["results"]["asymmetricTractionFault"]["faultedTrackMode"],
                "asymmetric_yaw_moment_Nm": round(lc3["results"]["asymmetricTractionFault"]["asymmetricYawMoment_Nm"], 3),
                "lever_arm_y_m": round(lc3["results"]["asymmetricTractionFault"]["leverArmY_m"], 4),
                "scrub_resistance_excluded": lc3["results"]["asymmetricTractionFault"]["scrubResistanceExcluded"],
            },
            "exclusions": list(lc3["exclusions"]),
        },
        {
            "case": "hydraulic",
            "analysis_id": hyd["analysisId"],
            "analysis_type": hyd["analysisType"],
            "title": "Hydraulic concept power, cylinder force, and thermal screen",
            "acceptance_status": hyd["acceptanceStatus"],
            "review_status": hyd["reviewStatus"],
            "physical_validation_performed": hyd["physicalValidationPerformed"],
            "input_sha256": hyd["inputSha256"],
            "trace_ids": list(hyd["traceIds"]),
            "key_metrics": {
                "delivered_pump_flow_m3_s": round(hyd["results"]["powerAndFlow"]["deliveredPumpFlow_m3_s"], 7),
                "useful_cylinder_power_W": round(hyd["results"]["powerAndFlow"]["usefulCylinderPower_W"], 3),
                "electric_motor_heat_peak_W": round(hyd["results"]["thermalSeparation"]["electricMotorHeatLossPeak_W"], 3),
                "hydraulic_oil_heat_peak_W": round(hyd["results"]["thermalSeparation"]["hydraulicOilHeatLoadPeak_W"], 3),
                "operating_extend_force_N": round(hyd["results"]["cylinderEnvelope"]["operatingExtendForce_N"], 2),
                "relief_stall_extend_force_N": round(hyd["results"]["cylinderEnvelope"]["reliefStallExtendForce_N"], 2),
            },
            "exclusions": list(hyd["exclusions"]),
        },
        {
            "case": "electrical-thermal",
            "analysis_id": elc["analysisId"],
            "analysis_type": elc["analysisType"],
            "title": "96 V / 30 kWh LFP electrical-thermal screen",
            "acceptance_status": elc["acceptanceStatus"],
            "review_status": elc["reviewStatus"],
            "physical_validation_performed": elc["physicalValidationPerformed"],
            "input_sha256": elc["inputSha256"],
            "trace_ids": list(elc["traceIds"]),
            "key_metrics": {
                "continuous_current_A": round(elc["results"]["continuousLoad"]["packCurrent_A"], 3),
                "continuous_c_rate_per_h": round(elc["results"]["continuousLoad"]["cRate_per_h"], 4),
                "continuous_joule_heat_W": round(elc["results"]["continuousLoad"]["jouleHeat_W"], 3),
                "adiabatic_30min_rise_K": round(elc["results"]["continuousThermalScreen"]["adiabaticTemperatureRise_K"], 3),
                "exact_precharge_resistor_energy_J": round(elc["results"]["precharge"]["exactResistorEnergy_J"], 5),
                "bleed_discharge_time_s": round(elc["results"]["bleedDischarge"]["dischargeTime_s"], 4),
                "protection_settings_status": elc["results"]["protectionSettingsStatus"],
            },
            "exclusions": list(elc["exclusions"]),
        },
    ]


_ACMS_GATE_STATUSES = frozenset({"unsigned", "signed", "superseded", "withdrawn"})
_ACMS_GATE_IDS = (
    "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3", "ACMS-G4A",
    "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5", "ACMS-G6", "ACMS-G7",
)
_ACMS_GATE_ID_SET = frozenset(_ACMS_GATE_IDS)
_ACMS_ACCEPTANCE_PREFIX = "projects/acms01/system/gate-acceptances/"
_ACMS_ACCEPTANCE_PATH_RE = re.compile(
    r"projects/acms01/system/gate-acceptances/[a-z0-9-]+\.md"
)
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_ACMS_MATRIX_STATUSES = {"MET": "met", "PARTLY": "partly", "NOT MET": "not_met"}
_ACMS_MATRIX_EXPECTED = {"met": 2, "partly": 18, "not_met": 8}


def _acms_csv(
    root: Path,
    rel: str,
    required_headers: tuple[str, ...],
    required_cells: tuple[str, ...] | None = None,
) -> tuple[list[dict[str, str]], list[str]]:
    """Load an ACMS CSV and fail closed on missing headers or blank required cells."""

    path = root / rel
    if not path.is_file():
        raise ConfigError(f"ACMS-01 required file is missing: {rel}")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = _csv.DictReader(handle)
        headers = list(reader.fieldnames or [])
        missing = [name for name in required_headers if name not in headers]
        if missing:
            raise ConfigError(f"{rel} is missing required header(s): {', '.join(missing)}")
        rows: list[dict[str, str]] = []
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                raise ConfigError(f"{rel} row {line_number} has more fields than the header")
            for name in required_cells or required_headers:
                if row.get(name) is None or row[name].strip() == "":
                    raise ConfigError(f"{rel} row {line_number} is missing {name}")
            rows.append(row)
    return rows, headers


def _acms_acceptance_path(
    root: Path,
    gate_id: str,
    signed_date: str,
    evidence: str,
    line_number: int,
) -> tuple[Path, str]:
    """Resolve the completed gate-acceptance path and declared SHA-256 for a signed gate."""

    paths = _ACMS_ACCEPTANCE_PATH_RE.findall(evidence)
    scrubbed = _ACMS_ACCEPTANCE_PATH_RE.sub(" ", evidence)
    digests = [
        token
        for token in re.split(r"[;\s]+", scrubbed)
        if _SHA256_HEX_RE.fullmatch(token) is not None
    ]
    if len(paths) != 1:
        raise ConfigError(
            f"ACMS-01 gate register row {line_number} must name exactly one completed "
            f"gate-acceptance path for signed gate {gate_id}"
        )
    if len(digests) != 1:
        raise ConfigError(
            f"ACMS-01 gate register row {line_number} must name exactly one 64-hex SHA-256 "
            f"for signed gate {gate_id}"
        )
    rel = paths[0]
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to((root / _ACMS_ACCEPTANCE_PREFIX).resolve()):
        raise ConfigError(f"ACMS-01 gate {gate_id} acceptance path escapes its root: {rel}")
    gate_slug = gate_id.removeprefix("ACMS-").lower()
    name = rel[len(_ACMS_ACCEPTANCE_PREFIX):]
    expected_name = re.compile(
        rf"{re.escape(gate_slug)}-{re.escape(signed_date)}-[a-z0-9]{{2,4}}\.md"
    )
    if expected_name.fullmatch(name) is None:
        raise ConfigError(
            f"ACMS-01 gate {gate_id} acceptance path must be "
            f"{_ACMS_ACCEPTANCE_PREFIX}{gate_slug}-{signed_date}-<initials>.md: {rel}"
        )
    if not candidate.is_file():
        raise ConfigError(f"ACMS-01 gate {gate_id} acceptance file is missing: {rel}")
    return candidate, digests[0]


def _acms_validate_signed_gate(root: Path, row: dict[str, str], line_number: int) -> None:
    """Enforce the documented signature, date, acceptance-path and digest contract."""

    gate_id = row["gate"].strip()
    signed_by = [name.strip() for name in row["signed_by"].split(";") if name.strip()]
    signed_date = row["signed_date"].strip()
    if not signed_by or not signed_date:
        raise ConfigError(f"ACMS-01 gate {gate_id} is signed but needs signed_by and signed_date")
    required = [name.strip() for name in row["required_signers"].split(";") if name.strip()]
    if not required:
        raise ConfigError(f"ACMS-01 gate {gate_id} is signed but names no required_signers")
    missing = [name for name in required if name not in signed_by]
    if missing:
        raise ConfigError(
            f"ACMS-01 gate {gate_id} is signed but missing required signer(s): "
            + ", ".join(missing)
        )
    if _ISO_DATE_RE.fullmatch(signed_date) is None:
        raise ConfigError(
            f"ACMS-01 gate {gate_id} signed_date is not ISO YYYY-MM-DD: {signed_date!r}"
        )
    try:
        _datetime.date.fromisoformat(signed_date)
    except ValueError as exc:
        raise ConfigError(
            f"ACMS-01 gate {gate_id} signed_date is not a valid date: {signed_date!r}"
        ) from exc
    acceptance, declared = _acms_acceptance_path(
        root, gate_id, signed_date, row["evidence"], line_number
    )
    actual = _hashlib.sha256(acceptance.read_bytes()).hexdigest()
    if actual != declared:
        raise ConfigError(
            f"ACMS-01 gate {gate_id} acceptance SHA-256 mismatch: declared {declared}, actual {actual}"
        )


def _acms_concept_summary(root: Path) -> dict[str, Any]:
    """Read the concept-only ACMS-01 corpus into a compact, host-path-free summary."""

    acms = root / "projects/acms01"
    brief = acms / "BRIEF.md"
    pin = acms / "BRIEF.sha256"
    if not brief.is_file() or not pin.is_file():
        raise ConfigError("ACMS-01 brief or pin is missing")
    digest = _hashlib.sha256(brief.read_bytes()).hexdigest()
    try:
        fields = pin.read_text(encoding="ascii").split()
    except UnicodeDecodeError as exc:
        raise ConfigError("ACMS-01 BRIEF.sha256 is not ASCII") from exc
    if fields != [digest, "BRIEF.md"]:
        raise ConfigError("ACMS-01 BRIEF.sha256 is not in digest  BRIEF.md form or is stale")

    gates, _ = _acms_csv(
        acms,
        "system/gate-decision-register.csv",
        ("gate", "decision", "status", "evidence", "required_signers", "signed_by", "signed_date"),
        ("gate", "decision", "status", "evidence", "required_signers"),
    )
    if len(gates) != len(_ACMS_GATE_IDS):
        raise ConfigError(f"ACMS-01 gate register must hold 12 gates, found {len(gates)}")
    gate_counts = dict.fromkeys(_ACMS_GATE_STATUSES, 0)
    seen_gates: set[str] = set()
    for line_number, row in enumerate(gates, start=2):
        gate_id = row["gate"].strip()
        status = row["status"].strip()
        if gate_id in seen_gates:
            raise ConfigError(f"ACMS-01 gate register row {line_number} repeats gate {gate_id}")
        seen_gates.add(gate_id)
        if status not in _ACMS_GATE_STATUSES:
            raise ConfigError(
                f"ACMS-01 gate {gate_id} has unknown status {status!r}; "
                f"expected one of {', '.join(sorted(_ACMS_GATE_STATUSES))}"
            )
        if status == "signed":
            _acms_validate_signed_gate(root, row, line_number)
        elif status == "unsigned" and (row["signed_by"].strip() or row["signed_date"].strip()):
            raise ConfigError(
                f"ACMS-01 gate {gate_id} is unsigned but carries signed_by/signed_date"
            )
        gate_counts[status] += 1
    missing_gates = sorted(_ACMS_GATE_ID_SET - seen_gates)
    unexpected_gates = sorted(seen_gates - _ACMS_GATE_ID_SET)
    if missing_gates or unexpected_gates:
        detail: list[str] = []
        if missing_gates:
            detail.append("missing " + ", ".join(missing_gates))
        if unexpected_gates:
            detail.append("unexpected " + ", ".join(unexpected_gates))
        raise ConfigError("ACMS-01 gate register gate IDs drifted: " + "; ".join(detail))
    if sum(gate_counts.values()) != len(gates):
        raise ConfigError("ACMS-01 gate register status accounting does not sum to gate_count")

    register, register_headers = _acms_csv(
        acms,
        "system/interface-register.csv",
        ("interface_id", "verification_gate"),
    )
    if len(register) != 61:
        raise ConfigError(f"ACMS-01 interface register must hold 61 gated rows, found {len(register)}")

    matrix_path = acms / "system/reference-compliance-matrix.md"
    if not matrix_path.is_file():
        raise ConfigError("ACMS-01 reference compliance matrix is missing")
    matrix = matrix_path.read_text(encoding="utf-8")
    verdicts = re.findall(r"^\*\*Overall verdict: (.+?)\.\*\*", matrix, re.M)
    if len(verdicts) != 1:
        raise ConfigError("ACMS-01 matrix must hold exactly one '**Overall verdict: ...**' line")
    verdict = verdicts[0].strip()
    if not verdict or re.fullmatch(r"[A-Z0-9 ,./&()+-]+", verdict) is None:
        raise ConfigError(f"ACMS-01 matrix overall verdict is malformed: {verdict!r}")

    counts = dict.fromkeys(_ACMS_MATRIX_STATUSES.values(), 0)
    matrix_rows = 0
    saw_header = False
    for line_number, line in enumerate(matrix.splitlines(), start=1):
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0].startswith("Brief requirement"):
            saw_header = True
            continue
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        if len(cells) != 5:
            raise ConfigError(f"ACMS-01 matrix row {line_number} must hold 5 cells, found {len(cells)}")
        status = cells[2]
        count_key = _ACMS_MATRIX_STATUSES.get(status)
        if count_key is None:
            raise ConfigError(f"ACMS-01 matrix row {line_number} has unknown status {status!r}")
        counts[count_key] += 1
        matrix_rows += 1
    if not saw_header:
        raise ConfigError("ACMS-01 matrix header row is missing or renamed")
    if counts != _ACMS_MATRIX_EXPECTED or matrix_rows != sum(counts.values()):
        raise ConfigError(f"ACMS-01 matrix counts drifted: {counts} across {matrix_rows} rows")
    summaries = re.findall(
        r"^\*\*Summary:\*\* (\d+) MET, (\d+) PARTLY, (\d+) NOT MET of (\d+) rows\.",
        matrix,
        re.M,
    )
    if len(summaries) != 1:
        raise ConfigError("ACMS-01 matrix summary line is missing or renamed")
    summary = tuple(int(value) for value in summaries[0])
    if summary != (counts["met"], counts["partly"], counts["not_met"], matrix_rows):
        raise ConfigError(f"ACMS-01 matrix summary disagrees with its rows: {summary}")

    ledger_rows, _ = _acms_csv(
        acms,
        "system/cost-ledger.csv",
        ("column", "line", "amount_30y"),
    )
    ledger = {(row["column"], row["line"]): row for row in ledger_rows}
    expected_ledger = {
        ("owner", "total"),
        ("owner", "phase"),
        ("owner", "floor"),
        ("owner", "percent_of_conventional"),
        ("owner", "multiple_over_floor"),
        ("owner", "hard_multiple_over_floor_memo"),
        ("owner", "m1_miss_points"),
    }
    missing_ledger = sorted(expected_ledger - set(ledger))
    if missing_ledger:
        raise ConfigError(
            "ACMS-01 cost ledger is missing owner cells: "
            + ", ".join(f"{column}.{line}" for column, line in missing_ledger)
        )

    def ledger_amount(column: str, line: str) -> str:
        return ledger[(column, line)]["amount_30y"].strip()

    try:
        owner_total = int(ledger_amount("owner", "total"))
        phase_amount = int(ledger_amount("owner", "phase"))
        floor_amount = int(ledger_amount("owner", "floor"))
    except ValueError as exc:
        raise ConfigError("ACMS-01 cost ledger total/phase/floor cells must be integers") from exc
    if floor_amount == 0:
        raise ConfigError("ACMS-01 cost ledger floor cell must be non-zero")

    return {
        "project_id": "ACMS-01",
        "status": verdict,
        "concept_only": True,
        "construction_authorized": False,
        "occupancy_authorized": False,
        "physical_autonomy_authorized": False,
        "bunker_habitable": False,
        "brief_sha256": digest,
        "brief_pin_form": "digest  BRIEF.md",
        "gate_count": len(gates),
        "gates_signed": gate_counts["signed"],
        "gates_unsigned": gate_counts["unsigned"],
        "gates_passed": gate_counts["signed"],
        "gates_superseded": gate_counts["superseded"],
        "gates_withdrawn": gate_counts["withdrawn"],
        "register_rows": len(register),
        "register_fields": len(register_headers),
        "matrix": counts,
        "owner_all_in_30y_usd": owner_total,
        "owner_percent_of_conventional_30y": ledger_amount("owner", "percent_of_conventional"),
        "owner_multiple_over_floor_30y": ledger_amount("owner", "multiple_over_floor"),
        "construction_multiple": f"{phase_amount / floor_amount:.2f}",
        "hard_multiple_over_floor": ledger_amount("owner", "hard_multiple_over_floor_memo"),
        "m1_miss_points": ledger_amount("owner", "m1_miss_points"),
        "links": {
            "brief": "projects/acms01/BRIEF.md",
            "project": "projects/acms01/README.md",
            "architecture": "projects/acms01/system/architecture-v1.md",
            "final": "projects/acms01/goal-checks/FINAL.md",
            "gates": "projects/acms01/system/gate-decision-register.csv",
            "resolution": "projects/acms01/system/review-resolution.md",
            "matrix": "projects/acms01/system/reference-compliance-matrix.md",
            "crosswalk": "docs/validation-and-release.md",
            "safety_case": "projects/acms01/system/safety-case-v0.md",
            "cost_ledger": "projects/acms01/system/cost-ledger.csv",
            "evidence_schema": "projects/acms01/system/evidence-schema.md",
            "data_policy": "projects/acms01/system/data-policy.md",
            "cyber_matrix": "projects/acms01/system/cyber-acceptance-matrix.md",
        },
    }


def build_explorer_bundle(
    root: str | Path,
    *,
    precomputed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the pure-ASCII, host-path-free explorer bundle JSON document."""

    repo_root = Path(root)
    require_source_checkout(repo_root)
    data = _load_or_reuse_domain_data(repo_root, precomputed)
    meta = _repo_metadata(repo_root)

    analyses = data["analyses"]
    physics = data["physics"]
    powertrain = data["powertrain"]
    economics = data["economics"]
    bunker = data["bunker_result"]
    readiness = data["readiness"]
    wcb = data["workshop_campaign_bom"]

    # Extract affine cost coefficients per pathway from zero-hour / evaluated lines for
    # clearly labeled CLIENT_PREVIEW_UNREVIEWED interactive slider previews.
    econ_affine: dict[str, dict[str, float]] = {}
    for row in economics["pathwayCosts"]:
        p = row["pathway"]
        if p not in econ_affine:
            fixed = sum(line["fixedCost"] for line in row["lines"])
            variable = sum(line["variableCostPer_h"] for line in row["lines"])
            econ_affine[p] = {"fixed_cost": round(fixed, 6), "variable_cost_per_h": round(variable, 6)}

    lc1_in = analyses["lc001"]["normalizedInput"]["inputs"]
    lc2_in = analyses["lc002"]["normalizedInput"]["inputs"]
    elc_in = analyses["electrical-thermal"]["normalizedInput"]["inputs"]

    bunker_energy = bunker["constructionEnergy"]
    unknown_pkg_count = sum(1 for row in bunker_energy["workPackages"] if row["estimateStatus"] == "UNKNOWN")
    unknown_fleet_count = sum(1 for row in bunker_energy["fleet"] if row["estimateStatus"] == "UNKNOWN")

    t1 = wcb["honest_two_tier_bom"]["tier_1_quantified_r2_drone_filament_bom"]
    t2 = wcb["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"]

    bundle: dict[str, Any] = {
        "schema": EXPLORER_BUNDLE_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "repository": "open-construction-equipment",
        "package_version": meta["package_version"],
        "status": STATUS_ID,
        "simulation_only": True,
        "synthetic": True,
        "physical_validation_performed": False,
        "construction_authorized": False,
        "fabrication_release": False,
        "operational_release": False,
        "notice": (
            "CONCEPT ONLY (SIMULATED_UNREVIEWED): AI-assisted personal hobby and learning project "
            "with synthetic, unreviewed engineering arithmetic. Not measured, not owner-supplied, "
            "and not authorized for fabrication, construction, or physical equipment operation."
        ),
        "repository_invariants": {
            "runtime_dependencies_count": meta["runtime_dependencies_count"],
            "scad_in_src_or_wheel": meta["scad_in_src_or_wheel"],
            "tracked_openscad_source_count": meta["tracked_openscad_source_count"],
            "schema_count_total": meta["schema_count_total"],
            "schema_count_strict": meta["schema_count_strict"],
            "external_cdn_dependencies": 0,
        },
        "analyses": _analysis_summary_rows(analyses),
        "physics": {
            "analysis_id": physics["analysisId"],
            "status": physics["status"],
            "physical_validation_performed": physics["physicalValidationPerformed"],
            "construction_authorized": physics["constructionAuthorized"],
            "operational_release": physics["operationalRelease"],
            "unresolved_human_gate_ids": list(physics["unresolvedHumanGateIds"]),
            "terramechanics": {
                "contact_pressure_kPa": round(physics["terramechanics"]["contactPressure_kPa"], 4),
                "sinkage_m": round(physics["terramechanics"]["sinkage_m"], 5),
                "net_tractive_margin_N": round(physics["terramechanics"]["netTractiveMargin_N"], 3),
                "sinkage_flag": physics["terramechanics"]["sinkageFlag"],
            },
            "bearing": {
                "applied_pressure_kPa": round(physics["bearing"]["appliedPressure_kPa"], 4),
                "allowable_pressure_kPa": round(physics["bearing"]["allowablePressure_kPa"], 4),
                "factor_of_safety": round(physics["bearing"]["factorOfSafety"], 4),
                "threshold_flag": physics["bearing"]["thresholdFlag"],
            },
            "slope": {
                "factor_of_safety": round(physics["slope"]["factorOfSafety"], 4),
                "threshold_flag": physics["slope"]["thresholdFlag"],
            },
            "buoyancy": {
                "uplift_N": round(physics["buoyancy"]["uplift_N"], 3),
                "resisting_N": round(physics["buoyancy"]["resisting_N"], 3),
                "factor_of_safety": (
                    round(physics["buoyancy"]["factorOfSafety"], 4)
                    if physics["buoyancy"]["factorOfSafety"] is not None
                    else None
                ),
                "additional_resisting_mass_kg": round(physics["buoyancy"]["additionalResistingMass_kg"], 3),
                "threshold_flag": physics["buoyancy"]["thresholdFlag"],
            },
            "curing": {
                "nurse_saul_maturity_C_h": round(physics["curing"]["nurseSaulMaturity_C_h"], 3),
                "arrhenius_equivalent_age_h": round(physics["curing"]["arrheniusEquivalentAge_h"], 4),
                "target_equivalent_age_h": round(physics["curing"]["targetEquivalentAge_h"], 4),
                "target_reached": physics["curing"]["targetReached"],
            },
            "weather": {
                "combined_available_fraction": round(physics["weather"]["combinedAvailableFraction"], 4),
                "stop_conditions": list(physics["weather"]["stopConditions"]),
            },
        },
        "powertrain": {
            "analysis_id": powertrain["analysisId"],
            "status": powertrain["status"],
            "hydrogen_niche": powertrain["hydrogenNiche"],
            "daily_battery_preferred": powertrain["dailyBatteryPreferred"],
            "physical_validation_performed": powertrain["physicalValidationPerformed"],
            "operational_release": powertrain["operationalRelease"],
            "unresolved_human_gate_ids": list(powertrain["unresolvedHumanGateIds"]),
            "system_capex_by_path": [
                {
                    "path": row["path"],
                    "amount": round(row["amount"], 2),
                    "currency": row["currency"],
                    "component_count": len(row["componentKeys"]),
                }
                for row in powertrain["systemCapexByPath"]
            ],
            "task_summaries": [
                {
                    "task_id": row["taskId"],
                    "path": row["path"],
                    "required_energy_kWh": round(row["requiredElectricalEnergy_kWh"], 4),
                    "served_energy_kWh": round(row["servedEnergy_kWh"], 4),
                    "unserved_energy_kWh": round(row["unservedEnergy_kWh"], 4),
                    "solar_collected_kWh": round(row["solarCollected_kWh"], 4),
                    "solar_curtailed_kWh": round(row["solarCurtailed_kWh"], 4),
                    "conversion_loss_heat_kWh": round(row["conversionLossHeat_kWh"], 4),
                    "operating_cost": round(row["operatingCost"], 2),
                    "findings": list(row["findings"]),
                }
                for row in powertrain["taskResults"]
            ],
        },
        "economics": {
            "analysis_id": economics["analysisId"],
            "status": economics["status"],
            "currency": economics["currency"],
            "quotes_obtained": economics["quotesObtained"],
            "procurement_authorized": economics["procurementAuthorized"],
            "physical_validation_performed": economics["physicalValidationPerformed"],
            "pathway_costs": [
                {
                    "pathway": row["pathway"],
                    "operating_hours": round(row["operatingHours"], 2),
                    "total_cost": round(row["totalCost"], 2),
                    "fabrication_cost": round(row["fabricationCost"], 2),
                    "rental_cost": round(row["rentalCost"], 2),
                    "energy_cost": round(row["energyCost"], 2),
                    "wear_maintenance_cost": round(row["wearMaintenanceCost"], 2),
                }
                for row in economics["pathwayCosts"]
            ],
            "break_even": [
                {
                    "left_path": row["leftPath"],
                    "right_path": row["rightPath"],
                    "operating_hours": round(row["operatingHours"], 3) if row["operatingHours"] is not None else None,
                    "lower_cost_path_below": row["lowerCostPathBelow"],
                    "lower_cost_path_above": row["lowerCostPathAbove"],
                    "is_exact_tie_everywhere": row["isExactTieEverywhere"],
                    "reason": row["reason"],
                }
                for row in economics["breakEven"]
            ],
            "affine_coefficients": econ_affine,
        },
        "bunker": {
            "project_id": bunker["projectId"],
            "readiness_status": bunker["readinessStatus"],
            "site_known": bunker["siteKnown"],
            "construction_authorized": bunker["constructionAuthorized"],
            "physical_validation_performed": bunker["physicalValidationPerformed"],
            "quantities": {
                "excavation_volume_m3": round(bunker["quantities"]["geometry"]["excavationVolume_m3"], 6),
                "gross_concrete_m3": round(bunker["quantities"]["concrete"]["grossVolume_m3"], 6),
                "adjusted_concrete_m3": round(bunker["quantities"]["concrete"]["theoreticalAdjustedVolume_m3"], 6),
                "backfill_volume_m3": round(bunker["quantities"]["earthworks"]["nominalCompactedBackfillVolume_m3"], 6),
                "waterproofing_adjusted_m2": round(bunker["quantities"]["waterproofing"]["wasteAdjustedArea_m2"], 6),
            },
            "schedule_summary": {
                "work_package_count": len(bunker["schedule"]["packages"]),
                "synthetic_duration_h": round(bunker["schedule"]["syntheticDurationHours"], 3),
                "critical_path_count": len(bunker["schedule"]["criticalPathPackageIds"]),
                "critical_path_ids": list(bunker["schedule"]["criticalPathPackageIds"]),
                "modeled_construction_energy_kWh": round(bunker_energy["modeledOnlySubtotal_kWh"], 3),
                "unknown_work_package_energy_count": unknown_pkg_count,
                "unknown_fleet_energy_count": unknown_fleet_count,
            },
            "human_gates": _curated_bunker_gates(data["bunker_registers"]),
        },
        "acms": _acms_concept_summary(repo_root),
        "readiness": {
            "status": readiness["status"],
            "highest_concept_readiness_level": readiness["highest_concept_readiness_level"],
            "fabrication_release": readiness["fabrication_release"],
            "construction_blocked": readiness["construction_blocked"],
            "non_habitable": readiness["non_habitable"],
            "assets": [
                {
                    "asset_id": asset_id,
                    "readiness_level": asset["readiness_level"],
                    "printability": asset["printability"],
                    "slicing_applicable": asset["slicing_applicable"],
                    "mesh_verified": asset.get("mesh_verified", False),
                }
                for asset_id, asset in sorted(readiness["assets"].items())
            ],
            "lifecycle_gates": [
                {
                    "gate_id": gate["gate_id"],
                    "name": gate["name"],
                    "status": gate["status"],
                    "human_signoff_present": gate["human_signoff_present"],
                    "allowed_next_activity": gate["allowed_next_activity"],
                }
                for _, gate in sorted(readiness["lifecycle_gates"].items())
            ],
        },
        "campaign_bom_s007": {
            "scenario_id": wcb["scenario_id"],
            "readiness": wcb["readiness"],
            "physical_fabrication_completed": wcb["physical_fabrication_completed"],
            "synthetic_illustrative_only": wcb["synthetic_illustrative_only"],
            "bunker_gates_status": wcb["bunker_gates_status"],
            "phase3_fab_bay_hours_per_week": wcb["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"][
                "total_allocated_fab_bay_hours_per_week"
            ],
            "zero_humanoid_displacement": wcb["phase3_hub_reconciliation"]["counterfactual_invariance"][
                "zero_fabrication_bay_to_humanoid_displacement"
            ],
            "site_count": wcb["portfolio_summary"]["site_count"],
            "active_fab_bay_site_count": wcb["portfolio_summary"]["active_fab_bay_site_count"],
            "tier_1_r2_drone_filament": {
                "r3_printed": t1["r3_printed"],
                "per_atmospheric_site_13wk_gross_grams": wcb["portfolio_summary"][
                    "tier_1_r2_per_atmospheric_site_13wk_gross_grams"
                ],
                "spools_1kg_to_stock_per_site": wcb["portfolio_summary"][
                    "tier_1_r2_per_atmospheric_site_1kg_spools_to_stock"
                ],
            },
            "tier_2_r0_cap_inc_concept": {
                "active_part_count": wcb["portfolio_summary"]["tier_2_r0_active_cap_inc_part_count"],
                "tier_2_total_mass_kg": t2["tier_2_total_mass_kg"],
                "combined_tier1_plus_tier2_mass_kg": wcb["honest_two_tier_bom"]["tier_boundary_policy"][
                    "combined_tier1_plus_tier2_mass_kg"
                ],
            },
        },
        "preview_defaults": {
            "label": "CLIENT_PREVIEW_UNREVIEWED",
            "lc001": {
                "machine_mass_kg": lc1_in["machine"]["mass_kg"]["value"],
                "machine_cg_x_m": lc1_in["machine"]["cgX_m"]["value"],
                "attachment_mass_kg": lc1_in["attachment"]["mass_kg"]["value"],
                "attachment_cg_x_m": lc1_in["attachment"]["cgX_m"]["value"],
                "payload_mass_kg": lc1_in["payload"]["mass_kg"]["value"],
                "payload_cg_x_m": lc1_in["payload"]["cgX_m"]["value"],
                "rear_x_m": lc1_in["supports"]["rearX_m"]["value"],
                "front_x_m": lc1_in["supports"]["frontX_m"]["value"],
            },
            "lc002": {
                "total_mass_kg": round(analyses["lc002"]["results"]["totalMass_kg"], 6),
                "cg_x_m": round(analyses["lc002"]["results"]["combinedCgX_m"], 6),
                "cg_z_m": round(analyses["lc002"]["results"]["combinedCgZ_m"], 6),
                "rear_x_m": lc2_in["supports"]["rearX_m"]["value"],
                "front_x_m": lc2_in["supports"]["frontX_m"]["value"],
                "initial_speed_mps": lc2_in["braking"]["initialSpeed_mps"]["value"],
                "supplied_decel_mps2": lc2_in["braking"]["suppliedDeceleration_mps2"]["value"],
                "reaction_time_s": lc2_in["braking"]["reactionTime_s"]["value"],
                "adhesion_coefficient": lc2_in["braking"]["adhesionCoefficient"]["value"],
                "grade_angle_rad": lc2_in["braking"]["gradeAngle_rad"]["value"],
            },
            "elc001": {
                "v_oc_v": elc_in["pack"]["openCircuitVoltage_V"]["value"],
                "nominal_energy_j": elc_in["pack"]["nominalEnergy_J"]["value"],
                "r_int_ohm": elc_in["pack"]["internalResistance_Ohm"]["value"],
                "thermal_mass_j_k": elc_in["pack"]["packThermalMass_J_K"]["value"],
                "ambient_c": elc_in["pack"]["ambientTemperature_C"]["value"],
                "continuous_power_w": elc_in["load"]["continuousLoadPower_W"]["value"],
                "duration_s": elc_in["load"]["continuousDuration_s"]["value"],
            },
            "economics": {
                "default_hours": 600.0,
                "currency": economics["currency"],
                "affine": econ_affine,
            },
        },
    }
    text = canonical_ascii_json(bundle)
    _assert_clean_text(text, EXPLORER_BUNDLE_REL)
    return bundle


def render_explorer_html(bundle: dict[str, Any], bundle_json_text: str | None = None) -> str:
    """Render deterministic, zero-CDN offline HTML with accessible WAI-ARIA tabs."""

    json_text = bundle_json_text if bundle_json_text is not None else canonical_ascii_json(bundle)
    _assert_clean_text(json_text, EXPLORER_BUNDLE_REL)
    # Defense-in-depth against </script> and HTML comment-open breakout while preserving exact JSON semantics.
    safe_embedded_json = json_text.rstrip("\n").replace("</", "<\\/").replace("<!--", "\\u003c!--")

    inv = bundle["repository_invariants"]
    pkg_ver = bundle["package_version"]

    html = f"""<!DOCTYPE html>
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OCE-CTL-01, BUNKER-01 &amp; ACMS-01 Offline Concept Explorer (SIMULATED_UNREVIEWED)</title>
  <style>
    :root {{
      --bg: #f6f7f9;
      --surface: #ffffff;
      --surface-alt: #eef1f5;
      --text: #151c24;
      --muted: #4b5866;
      --border: #cfd7e0;
      --accent: #0f5da8;
      --accent-soft: #e6f0fa;
      --warn-bg: #fff3cd;
      --warn-border: #b8860b;
      --warn-text: #4d3800;
      --danger-bg: #fdecea;
      --danger-border: #b42318;
      --danger-text: #6e150e;
      --preview-bg: #efe8ff;
      --preview-border: #6941c6;
      --preview-text: #341c70;
      --chart-diy: #0f5da8;
      --chart-rental: #b42318;
      --chart-hybrid: #067647;
      --radius: 8px;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --sans: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #0f141a;
        --surface: #171f28;
        --surface-alt: #1f2a36;
        --text: #e9eef4;
        --muted: #a6b4c3;
        --border: #314050;
        --accent: #68b0ff;
        --accent-soft: #1a2d42;
        --warn-bg: #352908;
        --warn-border: #d9a01b;
        --warn-text: #fde7a2;
        --danger-bg: #3b1414;
        --danger-border: #ef6461;
        --danger-text: #ffd2cf;
        --preview-bg: #261b40;
        --preview-border: #b692f6;
        --preview-text: #e9d7fe;
        --chart-diy: #68b0ff;
        --chart-rental: #ff7a70;
        --chart-hybrid: #52d69b;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .skip-link {{
      position: absolute;
      left: -9999px;
      top: 0;
      background: var(--accent);
      color: #ffffff;
      padding: 0.6rem 1rem;
      z-index: 1000;
      font-weight: 600;
      text-decoration: none;
    }}
    .skip-link:focus {{
      left: 0.75rem;
      top: 0.75rem;
    }}
    :where(a, button, input, [tabindex="0"]):focus-visible {{
      outline: 3px solid var(--accent);
      outline-offset: 2px;
    }}
    header {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 1rem 1.25rem 0;
    }}
    .shell {{
      max-width: 1180px;
      margin: 0 auto;
    }}
    .banner {{
      background: var(--danger-bg);
      color: var(--danger-text);
      border: 2px solid var(--danger-border);
      border-radius: var(--radius);
      padding: 0.75rem 1rem;
      margin-bottom: 1rem;
      font-size: 0.94rem;
    }}
    .banner strong {{ font-weight: 700; }}
    .title-row {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.75rem;
      margin-bottom: 0.75rem;
    }}
    h1 {{
      margin: 0;
      font-size: 1.45rem;
      line-height: 1.25;
    }}
    h2 {{
      margin: 0 0 0.75rem;
      font-size: 1.2rem;
    }}
    h3 {{
      margin: 1rem 0 0.5rem;
      font-size: 1.02rem;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 0.92rem;
      margin: 0 0 0.9rem;
    }}
    .badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}
    .badge {{
      display: inline-block;
      padding: 0.2rem 0.55rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      font-family: var(--mono);
      font-size: 0.78rem;
      font-weight: 600;
    }}
    .badge-warn {{
      background: var(--warn-bg);
      border-color: var(--warn-border);
      color: var(--warn-text);
    }}
    .badge-preview {{
      background: var(--preview-bg);
      border-color: var(--preview-border);
      color: var(--preview-text);
    }}
    .tablist {{
      display: flex;
      flex-wrap: nowrap;
      overflow-x: auto;
      gap: 0.25rem;
      border-top: 1px solid var(--border);
      padding-top: 0.35rem;
      scroll-snap-type: inline proximity;
    }}
    .tablist [role="tab"] {{
      position: relative;
      flex: none;
      appearance: none;
      background: transparent;
      color: var(--muted);
      border: 0;
      min-block-size: 44px;
      padding: 0.65rem 0.95rem;
      font: inherit;
      font-size: 0.92rem;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      scroll-snap-align: start;
    }}
    .tablist [role="tab"]:hover {{
      color: var(--text);
      background: var(--surface-alt);
    }}
    .tablist [role="tab"][aria-selected="true"] {{
      color: var(--accent);
    }}
    .tablist [role="tab"][aria-selected="true"]::after {{
      content: "";
      position: absolute;
      inset: auto 0 0;
      border-block-end: 3px solid var(--accent);
    }}
    main {{
      padding: 1.25rem;
    }}
    .panel-inner {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.25rem;
    }}
    .panel-inner:empty {{
      display: none;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 0.75rem;
      margin-bottom: 1.25rem;
    }}
    .kpi {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.75rem 0.9rem;
    }}
    .kpi-label {{
      font-size: 0.78rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}
    .kpi-value {{
      font-family: var(--mono);
      font-size: 1.15rem;
      font-weight: 700;
      margin-top: 0.2rem;
    }}
    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 0.9rem;
      margin-bottom: 1rem;
    }}
    .card {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.9rem 1rem;
    }}
    .table-wrap {{
      overflow-x: auto;
      margin: 0.75rem 0 1.15rem;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.89rem;
    }}
    caption {{
      text-align: left;
      font-weight: 700;
      margin-bottom: 0.45rem;
      color: var(--text);
    }}
    th, td {{
      text-align: left;
      padding: 0.5rem 0.65rem;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}
    th {{
      background: var(--surface-alt);
      font-weight: 700;
    }}
    .mono {{
      font-family: var(--mono);
      font-size: 0.84rem;
    }}
    .preview-callout {{
      background: var(--preview-bg);
      color: var(--preview-text);
      border: 2px solid var(--preview-border);
      border-radius: var(--radius);
      padding: 0.85rem 1rem;
      margin-bottom: 1rem;
    }}
    .slider-group {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.9rem 1rem;
      margin-bottom: 0.85rem;
    }}
    .slider-row {{
      display: grid;
      grid-template-columns: minmax(180px, 1fr) minmax(180px, 2fr) auto;
      gap: 0.75rem;
      align-items: center;
      margin: 0.5rem 0;
    }}
    @media (max-width: 720px) {{
      .slider-row {{ grid-template-columns: 1fr; }}
    }}
    input[type="range"] {{
      width: 100%;
      min-block-size: 32px;
      accent-color: var(--accent);
    }}
    .btn {{
      appearance: none;
      background: var(--accent);
      color: #ffffff;
      border: 1px solid var(--accent);
      border-radius: 6px;
      min-block-size: 40px;
      padding: 0.45rem 0.95rem;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
    }}
    .btn:hover {{
      filter: brightness(1.08);
    }}
    .chart-box {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.75rem;
      margin: 0.75rem 0 1rem;
      overflow-x: auto;
    }}
    .sr-only {{
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }}
    footer {{
      max-width: 1180px;
      margin: 0 auto 2rem;
      padding: 0 1.25rem;
      color: var(--muted);
      font-size: 0.84rem;
    }}
    @media (prefers-reduced-motion: reduce) {{
      * {{ scroll-behavior: auto !important; transition: none !important; }}
    }}
  </style>
</head>
<body>
  <a href="#main-heading" class="skip-link">Skip to main content</a>
  <header>
    <div class="shell">
      <div class="banner" role="note" aria-label="Safety and epistemic boundary">
        <strong>SIMULATED_UNREVIEWED &mdash; CONCEPT ONLY:</strong>
        AI-assisted personal hobby and learning project. Every number below is synthetic and unreviewed
        (<span class="mono">physical_validation_performed=false</span>,
        <span class="mono">construction_authorized=false</span>,
        <span class="mono">fabrication_release=false</span>,
        <span class="mono">operational_release=false</span>).
        All lifecycle gates (<span class="mono">G0&ndash;G7</span>) remain <span class="mono">not_met</span>
        and all BUNKER-01 human gates (<span class="mono">BG-001&ndash;BG-015</span>) remain <span class="mono">UNRESOLVED</span>.
      </div>
      <div class="title-row">
        <div>
          <h1 id="main-heading" tabindex="-1">open-construction-equipment &mdash; Offline Concept Explorer</h1>
          <p class="subtitle">
            Deterministic zero-CDN static snapshot for OCE-CTL-01, BUNKER-01 and the ACMS-01 concept corpus
            (package <span class="mono">v{pkg_ver}</span>, <span class="mono">dependencies=[]</span>,
            <span class="mono">{inv["scad_in_src_or_wheel"]}</span> .scad in src/wheel).
          </p>
        </div>
        <div class="badges" aria-label="Status badges">
          <span class="badge badge-warn">SIMULATED_UNREVIEWED</span>
          <span class="badge">CONCEPT ONLY (R0/R1 CAP)</span>
          <span class="badge">BG-001..015 UNRESOLVED</span>
          <span class="badge badge-warn">ACMS-01 {bundle["acms"]["status"]}</span>
        </div>
      </div>
      <div class="tablist" role="tablist" aria-label="Explorer sections">
        <button type="button" role="tab" id="tab-overview" aria-controls="panel-overview" aria-selected="true" tabindex="0">Overview &amp; Readiness</button>
        <button type="button" role="tab" id="tab-analyses" aria-controls="panel-analyses" aria-selected="false" tabindex="-1">OCE-CTL-01 Analyses (5)</button>
        <button type="button" role="tab" id="tab-physics-powertrain" aria-controls="panel-physics-powertrain" aria-selected="false" tabindex="-1">Physics &amp; Powertrain</button>
        <button type="button" role="tab" id="tab-economics" aria-controls="panel-economics" aria-selected="false" tabindex="-1">Economics &amp; Break-Even</button>
        <button type="button" role="tab" id="tab-bunker" aria-controls="panel-bunker" aria-selected="false" tabindex="-1">BUNKER-01 &amp; Gates</button>
        <button type="button" role="tab" id="tab-campaign" aria-controls="panel-campaign" aria-selected="false" tabindex="-1">13-Week Campaign BOM</button>
        <button type="button" role="tab" id="tab-acms" aria-controls="panel-acms" aria-selected="false" tabindex="-1">ACMS-01 Concept Corpus</button>
        <button type="button" role="tab" id="tab-preview" aria-controls="panel-preview" aria-selected="false" tabindex="-1">Interactive Preview</button>
      </div>
    </div>
  </header>

  <main>
    <div class="shell">
      <noscript>
        <div class="panel-inner">
          <h2>JavaScript Disabled &mdash; Static Boundary Summary</h2>
          <p>
            This offline explorer embeds the complete canonical JSON bundle inside
            <span class="mono">&lt;script id="oce-explorer-data" type="application/json"&gt;</span>
            (also saved at <span class="mono">docs/data/explorer-bundle.json</span>).
            Enable JavaScript locally to browse tables, inline SVG charts, and clearly labeled
            <span class="mono">CLIENT_PREVIEW_UNREVIEWED</span> sensitivity sliders.
          </p>
        </div>
      </noscript>

      <div id="panel-overview" role="tabpanel" aria-labelledby="tab-overview" tabindex="0">
        <div class="panel-inner" id="content-overview"></div>
      </div>
      <div id="panel-analyses" role="tabpanel" aria-labelledby="tab-analyses" hidden>
        <div class="panel-inner" id="content-analyses"></div>
      </div>
      <div id="panel-physics-powertrain" role="tabpanel" aria-labelledby="tab-physics-powertrain" hidden>
        <div class="panel-inner" id="content-physics-powertrain"></div>
      </div>
      <div id="panel-economics" role="tabpanel" aria-labelledby="tab-economics" hidden>
        <div class="panel-inner" id="content-economics"></div>
      </div>
      <div id="panel-bunker" role="tabpanel" aria-labelledby="tab-bunker" hidden>
        <div class="panel-inner" id="content-bunker"></div>
      </div>
      <div id="panel-campaign" role="tabpanel" aria-labelledby="tab-campaign" hidden>
        <div class="panel-inner" id="content-campaign"></div>
      </div>
      <div id="panel-acms" role="tabpanel" aria-labelledby="tab-acms" hidden>
        <div class="panel-inner" id="content-acms"></div>
      </div>
      <div id="panel-preview" role="tabpanel" aria-labelledby="tab-preview" hidden>
        <div class="panel-inner" id="content-preview"></div>
      </div>
    </div>
  </main>

  <footer>
    <p>
      License: <span class="mono">CC-BY-SA-4.0</span> (documentation/explorer artifact);
      Python host tooling is <span class="mono">Apache-2.0</span>; conceptual hardware registers/CAD are <span class="mono">CERN-OHL-S-2.0</span>.
      Zero external network requests, zero CDN assets, zero host-specific filesystem paths.
      Reproduce via <span class="mono">PYTHONPATH=src python3 -B -m open_construction_equipment build-explorer --check</span>.
    </p>
  </footer>

  <template id="oce-svg-ns"><svg></svg></template>
  <script id="oce-explorer-data" type="application/json">
{safe_embedded_json}
  </script>
  <script>
    (function () {{
      "use strict";

      var dataEl = document.getElementById("oce-explorer-data");
      if (!dataEl) {{
        return;
      }}
      var BUNDLE = JSON.parse(dataEl.textContent);
      var GRAVITY = 9.80665;

      function el(tag, attrs, children) {{
        var node = document.createElement(tag);
        if (attrs) {{
          Object.keys(attrs).forEach(function (key) {{
            if (key === "className") {{
              node.className = attrs[key];
            }} else if (key === "textContent") {{
              node.textContent = attrs[key];
            }} else {{
              node.setAttribute(key, String(attrs[key]));
            }}
          }});
        }}
        if (children) {{
          children.forEach(function (child) {{
            if (typeof child === "string") {{
              node.appendChild(document.createTextNode(child));
            }} else if (child) {{
              node.appendChild(child);
            }}
          }});
        }}
        return node;
      }}

      var SVG_NS = (function () {{
        var tmpl = document.getElementById("oce-svg-ns");
        return tmpl && tmpl.content && tmpl.content.firstElementChild
          ? tmpl.content.firstElementChild.namespaceURI
          : null;
      }})();

      function svgEl(tag, attrs, children) {{
        var node = SVG_NS ? document.createElementNS(SVG_NS, tag) : document.createElement(tag);
        if (attrs) {{
          Object.keys(attrs).forEach(function (key) {{
            node.setAttribute(key, String(attrs[key]));
          }});
        }}
        if (children) {{
          children.forEach(function (child) {{
            if (typeof child === "string") {{
              node.appendChild(document.createTextNode(child));
            }} else if (child) {{
              node.appendChild(child);
            }}
          }});
        }}
        return node;
      }}

      function makeTable(captionText, headers, rows) {{
        var wrap = el("div", {{ className: "table-wrap" }});
        var table = el("table");
        table.appendChild(el("caption", {{ textContent: captionText }}));
        var thead = el("thead");
        var headTr = el("tr");
        headers.forEach(function (h) {{
          headTr.appendChild(el("th", {{ scope: "col", textContent: h }}));
        }});
        thead.appendChild(headTr);
        table.appendChild(thead);
        var tbody = el("tbody");
        rows.forEach(function (row) {{
          var tr = el("tr");
          row.forEach(function (cell, idx) {{
            var cellTag = idx === 0 ? "th" : "td";
            var attrs = idx === 0 ? {{ scope: "row" }} : {{}};
            if (typeof cell === "object" && cell !== null && cell.node) {{
              tr.appendChild(el(cellTag, attrs, [cell.node]));
            }} else if (typeof cell === "object" && cell !== null && cell.mono) {{
              attrs.className = "mono";
              attrs.textContent = String(cell.text);
            }} else {{
              attrs.textContent = String(cell);
            }}
            if (!(typeof cell === "object" && cell !== null && cell.node)) {{
              tr.appendChild(el(cellTag, attrs));
            }}
          }});
          tbody.appendChild(tr);
        }});
        table.appendChild(tbody);
        wrap.appendChild(table);
        return wrap;
      }}

      function fmt(val, digits) {{
        if (val === null || val === undefined) {{
          return "null";
        }}
        if (typeof val === "number") {{
          return Number.isFinite(val) ? val.toFixed(digits === undefined ? 3 : digits) : "NaN";
        }}
        return String(val);
      }}

      function setupTabs() {{
        var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
        var panelMap = {{
          "tab-overview": document.getElementById("panel-overview"),
          "tab-analyses": document.getElementById("panel-analyses"),
          "tab-physics-powertrain": document.getElementById("panel-physics-powertrain"),
          "tab-economics": document.getElementById("panel-economics"),
          "tab-bunker": document.getElementById("panel-bunker"),
          "tab-campaign": document.getElementById("panel-campaign"),
          "tab-acms": document.getElementById("panel-acms"),
          "tab-preview": document.getElementById("panel-preview")
        }};

        function activateTab(selectedTab, moveFocus) {{
          tabs.forEach(function (tab) {{
            var active = tab === selectedTab;
            tab.setAttribute("aria-selected", active ? "true" : "false");
            tab.setAttribute("tabindex", active ? "0" : "-1");
            var panel = panelMap[tab.id];
            if (panel) {{
              panel.hidden = !active;
              if (active) {{
                panel.setAttribute("tabindex", "0");
              }} else {{
                panel.removeAttribute("tabindex");
              }}
            }}
          }});
          if (selectedTab.scrollIntoView) {{
            selectedTab.scrollIntoView({{ block: "nearest", inline: "nearest" }});
          }}
          if (moveFocus) {{
            selectedTab.focus();
          }}
        }}

        tabs.forEach(function (tab, idx) {{
          tab.addEventListener("click", function () {{
            activateTab(tab, false);
          }});
          tab.addEventListener("keydown", function (event) {{
            var nextIdx = idx;
            if (event.key === "ArrowRight") {{
              nextIdx = (idx + 1) % tabs.length;
            }} else if (event.key === "ArrowLeft") {{
              nextIdx = (idx - 1 + tabs.length) % tabs.length;
            }} else if (event.key === "Home") {{
              nextIdx = 0;
            }} else if (event.key === "End") {{
              nextIdx = tabs.length - 1;
            }} else {{
              return;
            }}
            event.preventDefault();
            activateTab(tabs[nextIdx], true);
          }});
        }});
      }}

      function renderOverview() {{
        var root = document.getElementById("content-overview");
        root.appendChild(el("h2", {{ textContent: "Repository Status & Concept Readiness Overview" }}));
        root.appendChild(el("p", {{ textContent: BUNDLE.notice }}));
        var inv = BUNDLE.repository_invariants;
        var kpis = [
          ["Concept Readiness Cap", BUNDLE.readiness.highest_concept_readiness_level + " (R0/R1 only)"],
          ["OCE-CTL-01 Analyses", String(BUNDLE.analyses.length) + " UNREVIEWED"],
          ["Lifecycle Gates (G0-G7)", "0 / " + BUNDLE.readiness.lifecycle_gates.length + " met"],
          ["BUNKER-01 Gates (BG)", "0 / " + BUNDLE.bunker.human_gates.length + " resolved"],
          ["ACMS-01 verdict", BUNDLE.acms.status + " (" + BUNDLE.acms.gates_passed + " signed / " + BUNDLE.acms.gate_count + " gates)"],
          ["Runtime Dependencies", String(inv.runtime_dependencies_count) + " (pure stdlib)"],
          [".scad in src/ or wheel", String(inv.scad_in_src_or_wheel) + " (4 tracked CAD)"],
          ["Strict Draft 2020-12 Schemas", inv.schema_count_strict + " / " + inv.schema_count_total]
        ];
        var grid = el("div", {{ className: "kpi-grid" }});
        kpis.forEach(function (pair) {{
          grid.appendChild(el("div", {{ className: "kpi" }}, [
            el("div", {{ className: "kpi-label", textContent: pair[0] }}),
            el("div", {{ className: "kpi-value", textContent: pair[1] }})
          ]));
        }});
        root.appendChild(grid);

        root.appendChild(makeTable(
          "Audited Concept Assets (examples/fabrication-readiness/readiness.json)",
          ["Asset ID", "Readiness", "Printability", "Slicing Applicable", "Mesh Verified"],
          BUNDLE.readiness.assets.map(function (a) {{
            return [
              {{ mono: true, text: a.asset_id }},
              {{ mono: true, text: a.readiness_level }},
              a.printability,
              String(a.slicing_applicable),
              String(a.mesh_verified)
            ];
          }})
        ));

        root.appendChild(makeTable(
          "Lifecycle Gates G0 through G7 (all unmet)",
          ["Gate", "Stage", "Status", "Human Signoff", "Allowed Next Activity"],
          BUNDLE.readiness.lifecycle_gates.map(function (g) {{
            return [
              {{ mono: true, text: g.gate_id }},
              g.name,
              {{ mono: true, text: g.status }},
              String(g.human_signoff_present),
              g.allowed_next_activity
            ];
          }})
        ));
      }}

      function renderAnalyses() {{
        var root = document.getElementById("content-analyses");
        root.appendChild(el("h2", {{ textContent: "OCE-CTL-01 Synthetic Concept Analyses (All UNREVIEWED / NOT_ASSESSED)" }}));
        root.appendChild(makeTable(
          "Summary of all five deterministic SI engineering calculations",
          ["Analysis ID", "CLI --case", "Title", "Acceptance", "Review", "Trace IDs", "Input SHA-256 (prefix)"],
          BUNDLE.analyses.map(function (a) {{
            return [
              {{ mono: true, text: a.analysis_id }},
              {{ mono: true, text: a.case }},
              a.title,
              {{ mono: true, text: a.acceptance_status }},
              {{ mono: true, text: a.review_status }},
              String(a.trace_ids.length),
              {{ mono: true, text: a.input_sha256.slice(0, 16) + "..." }}
            ];
          }})
        ));
        var cards = el("div", {{ className: "cards-grid" }});
        BUNDLE.analyses.forEach(function (a) {{
          var metricList = el("ul");
          Object.keys(a.key_metrics).forEach(function (k) {{
            metricList.appendChild(el("li", {{}}, [
              el("span", {{ className: "mono", textContent: k + ": " }}),
              document.createTextNode(String(a.key_metrics[k]))
            ]));
          }});
          cards.appendChild(el("div", {{ className: "card" }}, [
            el("h3", {{ textContent: a.analysis_id + " (" + a.case + ")" }}),
            el("p", {{ className: "subtitle", textContent: a.title }}),
            metricList,
            el("p", {{ className: "mono", textContent: "Exclusions (" + a.exclusions.length + "): " + a.exclusions.slice(0, 3).join("; ") + "..." }})
          ]));
        }});
        root.appendChild(cards);
      }}

      function renderPhysicsPowertrain() {{
        var root = document.getElementById("content-physics-powertrain");
        var ph = BUNDLE.physics;
        root.appendChild(el("h2", {{ textContent: "Multi-Physics Screening (" + ph.analysis_id + ") & Powertrain (" + BUNDLE.powertrain.analysis_id + ")" }}));
        root.appendChild(makeTable(
          "Multi-Physics Screening Summary (unresolved gates: " + ph.unresolved_human_gate_ids.join(", ") + ")",
          ["Domain", "Key Metric", "Secondary Metric", "Flag / Status"],
          [
            ["Terramechanics", "Contact " + ph.terramechanics.contact_pressure_kPa + " kPa; sinkage " + ph.terramechanics.sinkage_m + " m", "Net tractive margin " + ph.terramechanics.net_tractive_margin_N + " N", {{ mono: true, text: ph.terramechanics.sinkage_flag }}],
            ["Bearing", "Applied " + ph.bearing.applied_pressure_kPa + " kPa vs allowable " + ph.bearing.allowable_pressure_kPa + " kPa", "FoS " + ph.bearing.factor_of_safety, {{ mono: true, text: ph.bearing.threshold_flag }}],
            ["Slope", "Modeled FoS " + ph.slope.factor_of_safety, "Unreviewed infinite-slope screen", {{ mono: true, text: ph.slope.threshold_flag }}],
            ["Buoyancy", "Uplift " + ph.buoyancy.uplift_N + " N vs resisting " + ph.buoyancy.resisting_N + " N", "FoS " + fmt(ph.buoyancy.factor_of_safety, 4) + "; add mass " + ph.buoyancy.additional_resisting_mass_kg + " kg", {{ mono: true, text: ph.buoyancy.threshold_flag }}],
            ["Concrete Curing", "Nurse-Saul " + ph.curing.nurse_saul_maturity_C_h + " C-h", "Arrhenius " + ph.curing.arrhenius_equivalent_age_h + " h (target " + ph.curing.target_equivalent_age_h + " h)", {{ mono: true, text: ph.curing.target_reached ? "TARGET_REACHED_SYNTHETIC" : "BELOW_TARGET" }}],
            ["Weather Derating", "Combined fraction " + ph.weather.combined_available_fraction, "Stop conditions: " + (ph.weather.stop_conditions.length ? ph.weather.stop_conditions.join(", ") : "none"), {{ mono: true, text: ph.status }}]
          ]
        ));

        var pt = BUNDLE.powertrain;
        var capexList = pt.system_capex_by_path;
        var maxCapex = capexList.reduce(function (m, r) {{ return Math.max(m, r.amount); }}, 1);
        var svgW = 680;
        var svgH = 210;
        var chart = svgEl("svg", {{
          role: "img",
          "aria-label": "Synthetic system CAPEX comparison across five powertrain pathways",
          viewBox: "0 0 " + svgW + " " + svgH,
          width: "100%",
          style: "max-width: 680px; display: block;"
        }}, [
          svgEl("title", {{}}, ["Synthetic unquoted system CAPEX by powertrain pathway (USD)"])
        ]);
        capexList.forEach(function (item, idx) {{
          var y = 20 + idx * 36;
          var barW = Math.max(4, Math.round((item.amount / maxCapex) * 390));
          chart.appendChild(svgEl("text", {{ x: 6, y: y + 17, fill: "currentColor", "font-size": 12, "font-family": "monospace" }}, [item.path]));
          chart.appendChild(svgEl("rect", {{ x: 165, y: y + 3, width: barW, height: 20, rx: 3, fill: "var(--chart-diy)" }}));
          chart.appendChild(svgEl("text", {{ x: 173 + barW, y: y + 17, fill: "currentColor", "font-size": 12, "font-family": "monospace" }}, [item.currency + " " + item.amount.toFixed(0)]));
        }});
        root.appendChild(el("div", {{ className: "chart-box" }}, [chart]));

        root.appendChild(makeTable(
          "Powertrain System CAPEX by Path (unresolved EN-* gates: " + pt.unresolved_human_gate_ids.join(", ") + ")",
          ["Path", "Unquoted Synthetic CAPEX", "Currency", "Component Keys"],
          capexList.map(function (r) {{
            return [{{ mono: true, text: r.path }}, fmt(r.amount, 2), r.currency, String(r.component_count)];
          }})
        ));
      }}

      function renderEconomics() {{
        var root = document.getElementById("content-economics");
        var ec = BUNDLE.economics;
        root.appendChild(el("h2", {{ textContent: "Fabrication & Acquisition Pathway Economics (" + ec.analysis_id + ")" }}));
        root.appendChild(el("p", {{
          textContent: "Unquoted synthetic assumptions only (quotesObtained=" + ec.quotes_obtained +
            ", procurementAuthorized=" + ec.procurement_authorized + ")."
        }}));

        var hoursSet = [];
        ec.pathway_costs.forEach(function (r) {{
          if (hoursSet.indexOf(r.operating_hours) === -1) {{ hoursSet.push(r.operating_hours); }}
        }});
        hoursSet.sort(function (a, b) {{ return a - b; }});
        var maxH = Math.max.apply(null, hoursSet.concat([1]));
        var maxCost = ec.pathway_costs.reduce(function (m, r) {{ return Math.max(m, r.total_cost); }}, 1);

        var svg = svgEl("svg", {{
          role: "img",
          "aria-label": "Synthetic total cost vs operating hours for DIY, rental, and hybrid pathways",
          viewBox: "0 0 680 240",
          width: "100%",
          style: "max-width: 680px; display: block;"
        }}, [
          svgEl("title", {{}}, ["Synthetic pathway cost curves across modeled operating hours (USD)"])
        ]);
        svg.appendChild(svgEl("line", {{ x1: 84, y1: 195, x2: 640, y2: 195, stroke: "currentColor", "stroke-width": 1.2 }}));
        svg.appendChild(svgEl("line", {{ x1: 84, y1: 20, x2: 84, y2: 195, stroke: "currentColor", "stroke-width": 1.2 }}));
        svg.appendChild(svgEl("text", {{ x: 78, y: 26, "text-anchor": "end", fill: "currentColor", "font-size": 11, "font-family": "monospace" }}, [ec.currency + " " + Math.round(maxCost)]));
        svg.appendChild(svgEl("text", {{ x: 78, y: 195, "text-anchor": "end", fill: "currentColor", "font-size": 11, "font-family": "monospace" }}, [ec.currency + " 0"]));
        svg.appendChild(svgEl("text", {{ x: 640, y: 210, "text-anchor": "end", fill: "currentColor", "font-size": 11, "font-family": "monospace" }}, [Math.round(maxH) + " h"]));
        var colors = {{ diy: "var(--chart-diy)", rental: "var(--chart-rental)", hybrid: "var(--chart-hybrid)" }};
        ["diy", "rental", "hybrid"].forEach(function (pathName, idx) {{
          var pts = ec.pathway_costs
            .filter(function (r) {{ return r.pathway === pathName; }})
            .sort(function (a, b) {{ return a.operating_hours - b.operating_hours; }})
            .map(function (r) {{
              var x = 84 + (r.operating_hours / maxH) * 548;
              var y = 195 - (r.total_cost / maxCost) * 165;
              return x.toFixed(1) + "," + y.toFixed(1);
            }});
          svg.appendChild(svgEl("polyline", {{
            fill: "none",
            stroke: colors[pathName],
            "stroke-width": 2.5,
            points: pts.join(" ")
          }}));
          svg.appendChild(svgEl("rect", {{ x: 84 + idx * 115, y: 214, width: 14, height: 10, fill: colors[pathName] }}));
          svg.appendChild(svgEl("text", {{ x: 103 + idx * 115, y: 223, fill: "currentColor", "font-size": 12, "font-family": "monospace" }}, [pathName.toUpperCase()]));
        }});
        root.appendChild(el("div", {{ className: "chart-box" }}, [svg]));

        root.appendChild(makeTable(
          "Pairwise Affine Break-Even Crossings",
          ["Left Path", "Right Path", "Crossing Hours", "Lower Below", "Lower Above", "Exact Tie"],
          ec.break_even.map(function (b) {{
            return [
              {{ mono: true, text: b.left_path }},
              {{ mono: true, text: b.right_path }},
              {{ mono: true, text: fmt(b.operating_hours, 2) }},
              {{ mono: true, text: fmt(b.lower_cost_path_below) }},
              {{ mono: true, text: fmt(b.lower_cost_path_above) }},
              String(b.is_exact_tie_everywhere)
            ];
          }})
        ));

        root.appendChild(makeTable(
          "Synthetic Pathway Costs by Operating Hours (" + ec.currency + ")",
          ["Pathway", "Hours", "Total Cost", "Fabrication", "Rental", "Wear/Maint", "Energy"],
          ec.pathway_costs.map(function (r) {{
            return [
              {{ mono: true, text: r.pathway }},
              fmt(r.operating_hours, 1),
              {{ mono: true, text: fmt(r.total_cost, 2) }},
              fmt(r.fabrication_cost, 2),
              fmt(r.rental_cost, 2),
              fmt(r.wear_maintenance_cost, 2),
              fmt(r.energy_cost, 2)
            ];
          }})
        ));
      }}

      function renderBunker() {{
        var root = document.getElementById("content-bunker");
        var bk = BUNDLE.bunker;
        root.appendChild(el("h2", {{ textContent: "BUNKER-01 Concept Quantities & Unresolved Human Gates" }}));
        root.appendChild(el("p", {{
          textContent: "Readiness: " + bk.readiness_status + " | siteKnown=" + bk.site_known +
            " | constructionAuthorized=" + bk.construction_authorized +
            " | Modeled construction energy: " + bk.schedule_summary.modeled_construction_energy_kWh +
            " kWh (" + bk.schedule_summary.unknown_work_package_energy_count + " work-package and " +
            bk.schedule_summary.unknown_fleet_energy_count + " fleet unknowns)."
        }}));

        root.appendChild(makeTable(
          "BUNKER-01 Synthetic Quantities & Schedule Summary",
          ["Metric", "Value", "Boundary Note"],
          [
            ["Excavation volume", {{ mono: true, text: bk.quantities.excavation_volume_m3 + " m^3" }}, "Geometric envelope only; no soil/shoring design"],
            ["Gross concrete volume", {{ mono: true, text: bk.quantities.gross_concrete_m3 + " m^3" }}, "Order quantity = false; no rebar/opening deductions"],
            ["Waste-adjusted concrete", {{ mono: true, text: bk.quantities.adjusted_concrete_m3 + " m^3" }}, "Theoretical 5% factor only"],
            ["Compacted backfill", {{ mono: true, text: bk.quantities.backfill_volume_m3 + " m^3" }}, "Not a geotechnical compaction specification"],
            ["Waterproofing area (adj.)", {{ mono: true, text: bk.quantities.waterproofing_adjusted_m2 + " m^2" }}, "Exterior shell estimate"],
            ["Work packages / duration", {{ mono: true, text: bk.schedule_summary.work_package_count + " pkgs / " + bk.schedule_summary.synthetic_duration_h + " h" }}, "Critical path: " + bk.schedule_summary.critical_path_ids.join(", ")]
          ]
        ));

        root.appendChild(makeTable(
          "Curated BUNKER-01 Human Gates (BG-001 through BG-015 -- all UNRESOLVED)",
          ["Gate ID", "Gate Name", "Work Packages", "Acceptance Authority", "Status"],
          bk.human_gates.map(function (g) {{
            return [
              {{ mono: true, text: g.gate_id }},
              g.name,
              {{ mono: true, text: g.related_work_packages.join(", ") }},
              g.acceptance_authority,
              {{ mono: true, text: g.status }}
            ];
          }})
        ));
      }}

      function renderCampaign() {{
        var root = document.getElementById("content-campaign");
        var cp = BUNDLE.campaign_bom_s007;
        root.appendChild(el("h2", {{ textContent: "13-Week Workshop Campaign BOM Rollup (" + cp.scenario_id + ")" }}));
        root.appendChild(makeTable(
          "Honest Two-Tier BOM & Phase-3 Invariant Summary (readiness=" + cp.readiness + ")",
          ["Parameter", "Value", "Boundary"],
          [
            ["Scenario / Readiness", {{ mono: true, text: cp.scenario_id + " / " + cp.readiness }}, "physical_fabrication_completed=" + cp.physical_fabrication_completed],
            ["Phase-3 fab_bay hours/week", {{ mono: true, text: cp.phase3_fab_bay_hours_per_week + " h/wk" }}, "zero_humanoid_displacement=" + cp.zero_humanoid_displacement],
            ["Sites evaluated", {{ mono: true, text: cp.active_fab_bay_site_count + " active / " + cp.site_count + " total" }}, "Comparative alternatives never summed across sites"],
            ["Tier-1 R2 drone filament (13 wk)", {{ mono: true, text: cp.tier_1_r2_drone_filament.per_atmospheric_site_13wk_gross_grams + " g/site (" + cp.tier_1_r2_drone_filament.spools_1kg_to_stock_per_site + " x 1 kg spools)" }}, "r3_printed=" + cp.tier_1_r2_drone_filament.r3_printed],
            ["Tier-2 R0 CAP-INC parts", {{ mono: true, text: cp.tier_2_r0_cap_inc_concept.active_part_count + " parts; total mass = " + fmt(cp.tier_2_r0_cap_inc_concept.tier_2_total_mass_kg) }}, "combined_tier1_plus_tier2_mass_kg=" + fmt(cp.tier_2_r0_cap_inc_concept.combined_tier1_plus_tier2_mass_kg)],
            ["BUNKER-01 gates", {{ mono: true, text: cp.bunker_gates_status }}, "synthetic_illustrative_only=" + cp.synthetic_illustrative_only]
          ]
        ));
      }}

      function renderAcms() {{
        var root = document.getElementById("content-acms");
        var a = BUNDLE.acms;
        root.appendChild(el("h2", {{ textContent: "ACMS-01 Concept-Only System Corpus" }}));
        root.appendChild(el("p", {{
          textContent: "Verdict: " + a.status + " | concept-only | constructionAuthorized=" +
            a.construction_authorized + " | occupancyAuthorized=" + a.occupancy_authorized +
            " | physicalAutonomyAuthorized=" + a.physical_autonomy_authorized +
            " | bunkerHabitable=" + a.bunker_habitable + "."
        }}));
        root.appendChild(makeTable(
          "Brief Test and Gate State",
          ["Metric", "Current", "Boundary"],
          [
            ["Brief matrix", a.matrix.met + " MET / " + a.matrix.partly + " PARTLY / " + a.matrix.not_met + " NOT MET", a.status],
            ["ACMS gates", a.gates_passed + " signed / " + a.gates_unsigned + " unsigned / " + a.gates_superseded + " superseded / " + a.gates_withdrawn + " withdrawn of " + a.gate_count, "Only signed is a current pass; project gates, not repository G0-G7"],
            ["Interface register", a.register_rows + " rows / " + a.register_fields + " fields", "Every row gated with evidence artifact"],
            ["Owner 30-year all-in", a.owner_percent_of_conventional_30y + " percent; " + a.owner_multiple_over_floor_30y + "x floor", "M1 misses by " + a.m1_miss_points + " points"],
            ["Construction / hard multiple", a.construction_multiple + "x / " + a.hard_multiple_over_floor + "x floor", "K01 target 4.0x, falling"],
            ["BRIEF pin", a.brief_pin_form, a.brief_sha256.slice(0, 16) + "..."]
          ]
        ));
        root.appendChild(makeTable(
          "Corpus entry points (source-checkout paths, not published Pages pages)",
          ["Artifact", "Repository path"],
          Object.keys(a.links).sort().map(function (key) {{
            return [key, {{ mono: true, text: a.links[key] }}];
          }})
        ));
        root.appendChild(el("p", {{
          textContent: "Paths are relative to the repository source-checkout root. GitHub Pages serves docs/ as the site root, " +
            "so these paths are copyable source paths, not clickable published pages; open them from a checkout."
        }}));
        root.appendChild(el("p", {{
          textContent: a.gates_passed + " of " + a.gate_count + " ACMS gates are current signed passes; unsigned, superseded and withdrawn rows " +
            "are non-current. A superseded gate becomes current only after a fresh signed reacceptance on the same row. " +
            "V3-V4 remain TBD research scope. Automated document tests are not physical tests; no human has reviewed current v1."
        }}));
      }}

      function renderPreview() {{
        var root = document.getElementById("content-preview");
        var pd = BUNDLE.preview_defaults;
        root.appendChild(el("h2", {{ textContent: "Interactive Sensitivity Sliders (" + pd.label + ")" }}));
        root.appendChild(el("div", {{ className: "preview-callout" }}, [
          el("span", {{ className: "badge badge-preview", textContent: pd.label }}),
          document.createTextNode(
            " Browser-local exploratory preview only. Moving sliders runs simplified client-side arithmetic in memory; " +
            "pinned repository JSON outputs are unchanged and no preview result is reviewed or validated."
          )
        ]));

        var liveStatus = el("p", {{ id: "preview-live", "aria-live": "polite", className: "mono" }});
        var resetBtn = el("button", {{ type: "button", className: "btn", textContent: "Reset all sliders to pinned baseline" }});
        root.appendChild(el("div", {{ style: "margin-bottom: 0.9rem;" }}, [resetBtn, liveStatus]));

        function makeSlider(id, labelText, min, max, step, value, unit) {{
          var input = el("input", {{ id: id, type: "range", min: min, max: max, step: step, value: value }});
          var valOut = el("span", {{ className: "mono", textContent: value + " " + unit }});
          var row = el("div", {{ className: "slider-row" }}, [
            el("label", {{ "for": id, textContent: labelText }}),
            input,
            valOut
          ]);
          return {{ input: input, valOut: valOut, row: row, unit: unit, baseline: value }};
        }}

        // 1. LC-001 payload sensitivity
        var sPayload = makeSlider("sl-lc001-payload", "AN-LC-001A payload mass (kg)", 0, 1500, 10, pd.lc001.payload_mass_kg, "kg");
        var outLc1 = el("p", {{ className: "mono" }});
        root.appendChild(el("div", {{ className: "slider-group" }}, [
          el("h3", {{ textContent: "AN-LC-001A Static Longitudinal Preview [CLIENT_PREVIEW_UNREVIEWED]" }}),
          sPayload.row,
          outLc1
        ]));

        // 2. LC-002 speed & deceleration sensitivity
        var sSpeed = makeSlider("sl-lc002-speed", "AN-LC-002A initial speed (m/s)", 0, 3.0, 0.1, pd.lc002.initial_speed_mps, "m/s");
        var sDecel = makeSlider("sl-lc002-decel", "AN-LC-002A supplied deceleration (m/s^2)", 0.5, 6.0, 0.1, pd.lc002.supplied_decel_mps2, "m/s^2");
        var outLc2 = el("p", {{ className: "mono" }});
        root.appendChild(el("div", {{ className: "slider-group" }}, [
          el("h3", {{ textContent: "AN-LC-002A Forward Braking Preview [CLIENT_PREVIEW_UNREVIEWED]" }}),
          sSpeed.row,
          sDecel.row,
          outLc2
        ]));

        // 3. ELC-001 continuous load sensitivity
        var sPower = makeSlider("sl-elc-power", "AN-ELC-001A continuous DC load (W)", 0, 40000, 500, pd.elc001.continuous_power_w, "W");
        var outElc = el("p", {{ className: "mono" }});
        root.appendChild(el("div", {{ className: "slider-group" }}, [
          el("h3", {{ textContent: "AN-ELC-001A 96 V LFP Lower-Root Current & I2R Preview [CLIENT_PREVIEW_UNREVIEWED]" }}),
          sPower.row,
          outElc
        ]));

        // 4. Economics operating hours sensitivity
        var sHours = makeSlider("sl-econ-hours", "AN-ECON-001 operating hours (h)", 0, 1500, 25, pd.economics.default_hours, "h");
        var outEcon = el("p", {{ className: "mono" }});
        root.appendChild(el("div", {{ className: "slider-group" }}, [
          el("h3", {{ textContent: "AN-ECON-001 Affine Pathway Cost Preview [CLIENT_PREVIEW_UNREVIEWED]" }}),
          sHours.row,
          outEcon
        ]));

        function updatePreview() {{
          var mp = Number(sPayload.input.value);
          sPayload.valOut.textContent = mp.toFixed(0) + " " + sPayload.unit;
          var c1 = pd.lc001;
          var mTot = c1.machine_mass_kg + c1.attachment_mass_kg + mp;
          var cgX = (c1.machine_mass_kg * c1.machine_cg_x_m + c1.attachment_mass_kg * c1.attachment_cg_x_m + mp * c1.payload_cg_x_m) / mTot;
          var span = c1.front_x_m - c1.rear_x_m;
          var frontMargin = mTot * GRAVITY * (c1.front_x_m - cgX);
          var rRear = frontMargin / span;
          var rFront = (mTot * GRAVITY * (cgX - c1.rear_x_m)) / span;
          outLc1.textContent = "[CLIENT_PREVIEW_UNREVIEWED] totalMass=" + mTot.toFixed(1) + " kg | cgX=" + cgX.toFixed(4) +
            " m | R_front=" + rFront.toFixed(1) + " N | R_rear=" + rRear.toFixed(1) + " N | frontMargin=" + frontMargin.toFixed(1) + " N*m";

          var v0 = Number(sSpeed.input.value);
          var decel = Number(sDecel.input.value);
          sSpeed.valOut.textContent = v0.toFixed(1) + " " + sSpeed.unit;
          sDecel.valOut.textContent = decel.toFixed(1) + " " + sDecel.unit;
          var c2 = pd.lc002;
          var theta = c2.grade_angle_rad || 0;
          var cosT = Math.cos(theta);
          var sinT = Math.sin(theta);
          var normalTotal = c2.total_mass_kg * GRAVITY * cosT;
          var gradeParallel = c2.total_mass_kg * GRAVITY * sinT;
          var dSup = v0 * c2.reaction_time_s + (v0 * v0) / (2 * decel);
          var reqBrake = c2.total_mass_kg * decel - gradeParallel;
          var maxAdhForce = c2.adhesion_coefficient * normalTotal;
          var adhUtil = reqBrake / maxAdhForce;
          var span2 = c2.front_x_m - c2.rear_x_m;
          var rRearStatic = (normalTotal * (c2.front_x_m - c2.cg_x_m) + gradeParallel * c2.cg_z_m) / span2;
          var dN = (c2.total_mass_kg * decel * c2.cg_z_m) / span2;
          outLc2.textContent = "[CLIENT_PREVIEW_UNREVIEWED] d_stop(supplied)=" + dSup.toFixed(3) + " m | adhesionUtil=" +
            adhUtil.toFixed(3) + (adhUtil > 1 ? " (>1 EXCEEDS ADHESION)" : "") + " | dN=" + dN.toFixed(1) +
            " N | R_rear_dyn=" + (rRearStatic - dN).toFixed(1) + " N";

          var pW = Number(sPower.input.value);
          sPower.valOut.textContent = pW.toFixed(0) + " " + sPower.unit;
          var e1 = pd.elc001;
          var disc = e1.v_oc_v * e1.v_oc_v - 4 * e1.r_int_ohm * pW;
          if (disc < 0) {{
            outElc.textContent = "[CLIENT_PREVIEW_UNREVIEWED] Load exceeds resistive power-transfer ceiling (V_oc^2 / 4R).";
          }} else {{
            var curr = (2 * pW) / (e1.v_oc_v + Math.sqrt(disc));
            var vTerm = e1.v_oc_v - curr * e1.r_int_ohm;
            var qJoule = curr * curr * e1.r_int_ohm;
            var cRate = (3600 * curr * e1.v_oc_v) / e1.nominal_energy_j;
            var dT = (qJoule * e1.duration_s) / e1.thermal_mass_j_k;
            outElc.textContent = "[CLIENT_PREVIEW_UNREVIEWED] I=" + curr.toFixed(2) + " A | V_term=" + vTerm.toFixed(2) +
              " V | C-rate=" + cRate.toFixed(3) + " /h | I2R=" + qJoule.toFixed(1) + " W | dT_30m=" + dT.toFixed(2) + " K";
          }}

          var hrs = Number(sHours.input.value);
          sHours.valOut.textContent = hrs.toFixed(0) + " " + sHours.unit;
          var aff = pd.economics.affine;
          var cur = pd.economics.currency;
          var cDiy = aff.diy.fixed_cost + aff.diy.variable_cost_per_h * hrs;
          var cRent = aff.rental.fixed_cost + aff.rental.variable_cost_per_h * hrs;
          var cHyb = aff.hybrid.fixed_cost + aff.hybrid.variable_cost_per_h * hrs;
          outEcon.textContent = "[CLIENT_PREVIEW_UNREVIEWED] " + cur + " at " + hrs.toFixed(0) + " h: DIY=" +
            cDiy.toFixed(0) + " | RENTAL=" + cRent.toFixed(0) + " | HYBRID=" + cHyb.toFixed(0);
        }}

        [sPayload, sSpeed, sDecel, sPower, sHours].forEach(function (s) {{
          s.input.addEventListener("input", function () {{
            liveStatus.textContent = "";
            updatePreview();
          }});
        }});
        resetBtn.addEventListener("click", function () {{
          [sPayload, sSpeed, sDecel, sPower, sHours].forEach(function (s) {{
            s.input.value = String(s.baseline);
          }});
          updatePreview();
          liveStatus.textContent = "Reset all CLIENT_PREVIEW_UNREVIEWED sliders to pinned repository baseline.";
        }});
        updatePreview();
      }}

      setupTabs();
      renderOverview();
      renderAnalyses();
      renderPhysicsPowertrain();
      renderEconomics();
      renderBunker();
      renderCampaign();
      renderAcms();
      renderPreview();
    }})();
  </script>
</body>
</html>
"""
    _assert_clean_text(html, EXPLORER_HTML_REL, forbid_external_urls=True)
    return html


def build_portfolio_summary(
    root: str | Path,
    *,
    explorer_bundle_bytes: bytes | None = None,
    explorer_html_bytes: bytes | None = None,
    nojekyll_bytes: bytes | None = None,
    precomputed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the compact, acyclic portfolio summary receipt (`docs/data/portfolio-summary.json`)."""

    repo_root = Path(root)
    require_source_checkout(repo_root)
    data = _load_or_reuse_domain_data(repo_root, precomputed)
    meta = _repo_metadata(repo_root)

    if explorer_bundle_bytes is None or explorer_html_bytes is None:
        bundle = build_explorer_bundle(repo_root, precomputed=data)
        bundle_bytes = canonical_ascii_json_bytes(bundle)
        html_bytes = render_explorer_html(bundle, bundle_bytes.decode("ascii")).encode("ascii")
    else:
        bundle_bytes = explorer_bundle_bytes
        html_bytes = explorer_html_bytes
    nj_bytes = b"" if nojekyll_bytes is None else nojekyll_bytes

    analyses = data["analyses"]
    readiness = data["readiness"]
    wcb = data["workshop_campaign_bom"]

    artifact_pins: dict[str, dict[str, Any]] = {
        EXPLORER_BUNDLE_REL: {
            "sha256": _sha256_bytes(bundle_bytes),
            "size_bytes": len(bundle_bytes),
        },
        EXPLORER_HTML_REL: {
            "sha256": _sha256_bytes(html_bytes),
            "size_bytes": len(html_bytes),
        },
        EXPLORER_NOJEKYLL_REL: {
            "sha256": _sha256_bytes(nj_bytes),
            "size_bytes": len(nj_bytes),
        },
    }
    for rel in _PINNED_REPO_ARTIFACTS:
        path = repo_root / rel
        if not path.is_file():
            raise ConfigError(f"missing canonical artifact required for portfolio summary pin: {rel}")
        raw = path.read_bytes()
        artifact_pins[rel] = {
            "sha256": _sha256_bytes(raw),
            "size_bytes": len(raw),
        }

    receipt: dict[str, Any] = {
        "schema": PORTFOLIO_SUMMARY_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "repository": "open-construction-equipment",
        "package_version": meta["package_version"],
        "status": STATUS_ID,
        "simulation_only": True,
        "synthetic": True,
        "physical_validation_performed": False,
        "construction_authorized": False,
        "fabrication_release": False,
        "operational_release": False,
        "runtime_dependencies_count": meta["runtime_dependencies_count"],
        "scad_in_src_or_wheel": meta["scad_in_src_or_wheel"],
        "tracked_openscad_source_count": meta["tracked_openscad_source_count"],
        "schema_inventory": {
            "total": meta["schema_count_total"],
            "strict_additional_properties_false": meta["schema_count_strict"],
        },
        "analysis_cases": [
            {
                "case": case_name,
                "analysis_id": analyses[case_name]["analysisId"],
                "acceptance_status": analyses[case_name]["acceptanceStatus"],
                "review_status": analyses[case_name]["reviewStatus"],
                "trace_id_count": len(analyses[case_name]["traceIds"]),
                "input_sha256": analyses[case_name]["inputSha256"],
            }
            for case_name in ANALYSIS_CASE_SPECS
        ],
        "readiness_summary": {
            "highest_concept_readiness_level": readiness["highest_concept_readiness_level"],
            "lifecycle_gates_met": sum(
                1 for gate in readiness["lifecycle_gates"].values() if gate["status"] != "not_met"
            ),
            "lifecycle_gates_total": len(readiness["lifecycle_gates"]),
            "bunker_human_gates_resolved": readiness["bunker_human_gates"]["human_gates_resolved"],
            "bunker_human_gates_total": readiness["bunker_human_gates"]["human_gates_total"],
        },
        "settlement_007_summary": {
            "readiness": wcb["readiness"],
            "phase3_fab_bay_hours_per_week": wcb["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"][
                "total_allocated_fab_bay_hours_per_week"
            ],
            "tier_1_r3_printed": wcb["honest_two_tier_bom"]["tier_1_quantified_r2_drone_filament_bom"]["r3_printed"],
            "tier_2_total_mass_kg": wcb["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"][
                "tier_2_total_mass_kg"
            ],
        },
        "artifact_pins": artifact_pins,
        "acyclic_pin_policy": (
            "Strictly acyclic DAG: portfolio-summary.json pins explorer-bundle.json, index.html, .nojekyll, "
            "and canonical source artifacts; neither explorer artifact references portfolio-summary.json's hash."
        ),
        "notice": (
            "SIMULATED_UNREVIEWED concept-only portfolio summary receipt for a personal AI-assisted hobby/learning "
            "project; zero wall-clock timestamps, zero commit SHAs, zero host paths, and zero release authority."
        ),
    }

    receipt_bytes = canonical_ascii_json_bytes(receipt)
    receipt_text = receipt_bytes.decode("ascii")
    _assert_clean_text(receipt_text, PORTFOLIO_SUMMARY_REL)
    receipt_sha = _sha256_bytes(receipt_bytes)
    if receipt_sha.encode("ascii") in bundle_bytes or receipt_sha.encode("ascii") in html_bytes:
        raise ConfigError("acyclic pin invariant violated: explorer artifacts must not reference portfolio-summary hash")
    return receipt


def build_all_explorer_artifacts(
    root: str | Path,
    *,
    precomputed: dict[str, Any] | None = None,
) -> dict[str, bytes]:
    """Build all four deterministic Phase 3 artifacts in a single pass."""

    repo_root = Path(root)
    require_source_checkout(repo_root)
    data = _load_or_reuse_domain_data(repo_root, precomputed)
    bundle = build_explorer_bundle(repo_root, precomputed=data)
    bundle_bytes = canonical_ascii_json_bytes(bundle)
    html_bytes = render_explorer_html(bundle, bundle_bytes.decode("ascii")).encode("ascii")
    nojekyll_bytes = b""
    receipt = build_portfolio_summary(
        repo_root,
        explorer_bundle_bytes=bundle_bytes,
        explorer_html_bytes=html_bytes,
        nojekyll_bytes=nojekyll_bytes,
        precomputed=data,
    )
    receipt_bytes = canonical_ascii_json_bytes(receipt)
    return {
        EXPLORER_BUNDLE_REL: bundle_bytes,
        EXPLORER_HTML_REL: html_bytes,
        EXPLORER_NOJEKYLL_REL: nojekyll_bytes,
        PORTFOLIO_SUMMARY_REL: receipt_bytes,
    }


def write_explorer_artifacts(
    artifacts: dict[str, bytes],
    output_root: str | Path,
) -> list[Path]:
    """Write all explorer artifacts beneath `output_root` (defaulting to `docs/`)."""

    base = Path(output_root)
    written: list[Path] = []
    rel_map = {
        EXPLORER_BUNDLE_REL: Path("data/explorer-bundle.json"),
        EXPLORER_HTML_REL: Path("index.html"),
        EXPLORER_NOJEKYLL_REL: Path(".nojekyll"),
        PORTFOLIO_SUMMARY_REL: Path("data/portfolio-summary.json"),
    }
    for key, sub_rel in rel_map.items():
        if key not in artifacts:
            continue
        target = base / sub_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(artifacts[key])
        written.append(target)
    return written


def check_committed_explorer_artifacts(
    root: str | Path,
    *,
    precomputed: dict[str, Any] | None = None,
) -> tuple[dict[str, bytes], list[str]]:
    """Compare committed docs/ explorer and receipt files byte-for-byte."""

    repo_root = Path(root)
    expected = build_all_explorer_artifacts(repo_root, precomputed=precomputed)
    mismatches: list[str] = []
    for rel, expected_bytes in expected.items():
        path = repo_root / rel
        if not path.is_file():
            mismatches.append(f"{rel} is missing")
        elif path.read_bytes() != expected_bytes:
            mismatches.append(f"{rel} does not match deterministic generator bytes")
    return expected, mismatches


__all__ = [
    "EXPLORER_BUNDLE_REL",
    "EXPLORER_BUNDLE_SCHEMA",
    "EXPLORER_HTML_REL",
    "EXPLORER_NOJEKYLL_REL",
    "PORTFOLIO_SUMMARY_REL",
    "PORTFOLIO_SUMMARY_SCHEMA",
    "build_all_explorer_artifacts",
    "build_explorer_bundle",
    "build_portfolio_summary",
    "canonical_ascii_json",
    "canonical_ascii_json_bytes",
    "check_committed_explorer_artifacts",
    "render_explorer_html",
    "require_source_checkout",
    "write_explorer_artifacts",
]
