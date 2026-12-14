# SPDX-License-Identifier: Apache-2.0
"""Unified OCE-aligned engineering simulation runner and offline HTML generator.

Combines Pillar 1 (``acms_alignment``), Pillar 2 (``acms_safety_gate``), and Pillar 3
(``acms_pinch_coordination``) into one deterministic JSON payload and one
self-contained, offline, zero-external-dependency interactive HTML studio
(``docs/acms-engineering.html``).

Standard library only, deterministic, offline only.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

from .acms_alignment import VERDICT, run_pillar1_analysis
from .acms_corpus import (
    ConfigError,
    CorpusError,
    discover_root,
    load_gates,
)
from .acms_hardware import (
    ACMS_HARDWARE_PACKAGES,
    calculate_acms_hardware_analysis,
    has_screen_budget_exceedance,
    load_acms_hardware_input,
)
from .acms_io import (
    atomic_write_bytes,
    docs_href,
    escape_ascii_html,
    html_mismatch_detail,
    resolve_confined_file,
    safe_inline_json,
    validate_html_out_path,
)
from .acms_pinch_coordination import run_pillar3_analysis
from .acms_safety_gate import run_pillar2_analysis
from .bom import summarize_bom
from .config import load_json
from .ctl01_tbd_sizing import CTL01_TBD_CASE_SPECS, run_ctl01_tbd_sizing_case
from .equipment_catalog import (
    CATALOG_DATABASE_REL,
    build_equipment_catalog_report,
    load_equipment_database,
)

HTML_REL = "docs/acms-engineering.html"
COMPANION_DOC_REL = "docs/acms-oce-engineering.md"

_SAFE_MODE_TITLES = {
    "torque_off_only": "Torque-off only (no brake)",
    "hydraulic_deenergize_only": "Hydraulic de-energize only",
    "independent_sf0_spring_brake_and_mechanical_hold": "Independent SF0 spring brake & mechanical hold",
}


_MPG01_DESIGN_INPUTS_REL = "hardware/mpg01/design-inputs.json"
_MPG01_ICD_REL = "hardware/mpg01/interface-control.md"
_MPG01_SYSTEM_REL = "hardware/mpg01/system-breakdown.csv"
_MPG01_HAZARD_REL = "hardware/mpg01/safety/hazard-register.csv"
_MPG01_SAFETY_REL = "hardware/mpg01/safety/safety-requirements.csv"
_MPG01_LOADCASE_REL = "hardware/mpg01/mechanical/load-case-register.csv"
_MPG01_IF_RE = re.compile(r"\|\s*(IF-MPG-[A-Z]+-\d{3})\s*\|")


def _load_mpg01_summary(root: Path) -> dict[str, object]:
    missing_files: list[str] = []
    di_path = resolve_confined_file(root, _MPG01_DESIGN_INPUTS_REL, missing_ok=True)
    if di_path is None:
        missing_files.append(_MPG01_DESIGN_INPUTS_REL)
        for rel in (
            _MPG01_ICD_REL,
            _MPG01_SYSTEM_REL,
            _MPG01_HAZARD_REL,
            _MPG01_SAFETY_REL,
            _MPG01_LOADCASE_REL,
        ):
            if resolve_confined_file(root, rel, missing_ok=True) is None:
                missing_files.append(rel)
        return {
            "source_dir": "hardware/mpg01",
            "available": False,
            "missing_files": missing_files,
            "platform": "OCE-MPG-01",
            "parameter_count": 0,
            "status_counts": {"target": 0, "assumption": 0, "TBD": 0},
            "interface_count": 0,
            "interface_ids": [],
            "subsystem_count": 0,
            "hazard_count": 0,
            "safety_requirement_count": 0,
            "load_case_count": 0,
            "targets": {},
        }
    di_raw = json.loads(di_path.read_text(encoding="utf-8"))
    params = list(di_raw.get("parameters", []))
    status_counts = {"target": 0, "assumption": 0, "TBD": 0}
    targets: dict[str, object] = {}
    for item in params:
        st = str(item.get("status", ""))
        if st in status_counts:
            status_counts[st] += 1
        pid = str(item.get("id", ""))
        if pid in {
            "DI-MPG-ENV-L001",
            "DI-MPG-ENV-D001",
            "DI-MPG-ENV-H001",
            "DI-MPG-CAP-001",
            "DI-MPG-PAY-001",
            "DI-MPG-HYD-P001",
            "DI-MPG-SHUT-P001",
            "DI-MPG-CYC-001",
        }:
            targets[pid] = {
                "value": item.get("value"),
                "unit": item.get("unit"),
                "status": st,
            }

    icd_path = resolve_confined_file(root, _MPG01_ICD_REL, missing_ok=True)
    interface_ids: list[str] = []
    if icd_path is not None:
        interface_ids = sorted(set(_MPG01_IF_RE.findall(icd_path.read_text(encoding="utf-8"))))
    else:
        missing_files.append(_MPG01_ICD_REL)

    def _csv_count(rel: str) -> int:
        p = resolve_confined_file(root, rel, missing_ok=True)
        if p is None:
            missing_files.append(rel)
            return 0
        with p.open(newline="", encoding="utf-8") as handle:
            return sum(1 for _ in csv.DictReader(handle, strict=True))

    return {
        "source_dir": "hardware/mpg01",
        "available": True,
        "missing_files": missing_files,
        "platform": str(di_raw.get("platform", "OCE-MPG-01")),
        "release_status": str(di_raw.get("releaseStatus", "concept-only-not-ready-to-build-or-operate")),
        "parameter_count": len(params),
        "status_counts": status_counts,
        "interface_count": len(interface_ids),
        "interface_ids": interface_ids,
        "subsystem_count": _csv_count(_MPG01_SYSTEM_REL),
        "hazard_count": _csv_count(_MPG01_HAZARD_REL),
        "safety_requirement_count": _csv_count(_MPG01_SAFETY_REL),
        "load_case_count": _csv_count(_MPG01_LOADCASE_REL),
        "targets": targets,
    }


def _load_catalog_summary(root: Path) -> dict[str, object]:
    db_path = resolve_confined_file(root, CATALOG_DATABASE_REL, missing_ok=True)
    if db_path is None:
        return {
            "catalog_path": CATALOG_DATABASE_REL,
            "available": False,
            "equipment_count": 0,
            "applications_total": 0,
            "equipment_ids": [],
            "material_count": 0,
            "shared_part_count": 0,
            "interchangeable_parts_count": 0,
            "tooling_count": 0,
            "modeled_concepts": 0,
            "attachment_concepts": 0,
            "fleet_placeholders": 0,
            "acms_equipment": [],
        }
    db = load_equipment_database(db_path)
    report = build_equipment_catalog_report(db)
    counts = report.get("counts", {})
    equipment_ids = [str(eq["equipment_id"]) for eq in db.get("equipment", [])]
    acms_equipment: list[dict[str, object]] = []
    for eq_sum in report.get("equipment_summaries", []):
        eid = str(eq_sum.get("equipment_id", ""))
        if not eid.startswith("ACMS-"):
            continue
        dims = dict(eq_sum.get("dimensions_m", {}))
        acms_equipment.append({
            "equipment_id": eid,
            "name": str(eq_sum.get("name", "")),
            "category": str(eq_sum.get("category", "")),
            "modeling_status": str(eq_sum.get("modeling_status", "")),
            "readiness": str(eq_sum.get("readiness", "R0")),
            "dimensions_m": {
                "length_m": float(dims.get("length_m", 0.0)),
                "width_m": float(dims.get("width_m", 0.0)),
                "height_m": float(dims.get("height_m", 0.0)),
            },
            "total_part_mass_kg": float(eq_sum.get("total_part_mass_kg", 0.0)),
            "shared_part_count": int(eq_sum.get("shared_part_count", 0)),
            "unique_part_count": int(eq_sum.get("unique_part_count", 0)),
            "interchangeability_ratio": float(eq_sum.get("interchangeability_ratio", 0.0)),
            "part_ids": [str(p["part_id"]) for p in eq_sum.get("parts", [])],
        })
    return {
        "catalog_path": CATALOG_DATABASE_REL,
        "available": True,
        "equipment_count": int(counts.get("equipment_total", len(equipment_ids))),
        "applications_total": int(counts.get("applications_total", 0)),
        "equipment_ids": equipment_ids,
        "material_count": int(counts.get("materials_total", len(db.get("materials", [])))),
        "shared_part_count": int(counts.get("shared_parts_total", len(db.get("shared_parts", [])))),
        "interchangeable_parts_count": int(counts.get("interchangeable_parts_used_by_multiple_equipment", 0)),
        "tooling_count": int(counts.get("tooling_total", len(db.get("tooling_catalog", [])))),
        "modeled_concepts": int(counts.get("modeled_concepts", 0)),
        "attachment_concepts": int(counts.get("attachment_concepts", 0)),
        "fleet_placeholders": int(counts.get("fleet_placeholders", 0)),
        "acms_equipment": acms_equipment,
    }


def _load_tier_a_hardware_packages(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for spec in ACMS_HARDWARE_PACKAGES:
        in_path = resolve_confined_file(root, spec.input_rel, missing_ok=True)
        di_path = resolve_confined_file(root, spec.design_inputs_rel, missing_ok=True)
        icd_path = resolve_confined_file(root, spec.icd_rel, missing_ok=True)
        bom_path = resolve_confined_file(root, spec.bom_rel, missing_ok=True)
        hz_path = resolve_confined_file(root, spec.hazard_rel, missing_ok=True)
        sr_path = resolve_confined_file(root, spec.safety_rel, missing_ok=True)
        lc_path = resolve_confined_file(root, spec.load_case_rel, missing_ok=True)
        if None in (in_path, di_path, icd_path, bom_path, hz_path, sr_path, lc_path):
            continue
        assert in_path is not None and di_path is not None and icd_path is not None
        assert bom_path is not None and hz_path is not None and sr_path is not None and lc_path is not None
        di_raw = load_json(di_path)
        if not isinstance(di_raw, dict):
            raise ConfigError(f"{spec.design_inputs_rel} must be a JSON object")
        raw_params = di_raw.get("parameters", [])
        if not isinstance(raw_params, list) or any(not isinstance(item, dict) for item in raw_params):
            raise ConfigError(f"{spec.design_inputs_rel} parameters must be a list of objects")
        params = list(raw_params)
        tbd_count = sum(1 for item in params if item.get("status") == "TBD")
        ic_text = icd_path.read_text(encoding="utf-8")
        if_count = len(set(re.findall(rf"\|\s*(IF-{spec.code}-[A-Z]+-\d{{3}})\s*\|", ic_text)))

        def _csv_count(path: Path) -> int:
            try:
                with path.open(newline="", encoding="utf-8") as fh:
                    return sum(1 for _ in csv.DictReader(fh, strict=True))
            except csv.Error as exc:
                raise ConfigError(f"malformed CSV {path}: {exc}") from exc

        bom_sum = summarize_bom(bom_path)
        an = calculate_acms_hardware_analysis(
            load_acms_hardware_input(in_path, expected_machine=spec.machine_key)
        )
        rows.append({
            "equipment_id": spec.equipment_id,
            "machine_key": spec.machine_key,
            "hardware_dir": spec.hardware_dir,
            "concept_scad": spec.scad_concept_rel,
            "bom_item_count": int(bom_sum["itemCount"]),
            "design_input_count": len(params),
            "tbd_input_count": tbd_count,
            "interface_count": if_count,
            "hazard_count": _csv_count(hz_path),
            "safety_req_count": _csv_count(sr_path),
            "load_case_count": _csv_count(lc_path),
            "analysis_id": spec.analysis_id,
            "headline_metric": str(an["results"]["headlineMetric"]),
            "surfaced_contradictions": list(an["surfacedContradictions"]),
            "screen_budget_exceeded": has_screen_budget_exceedance(an),
        })
    return rows


def _load_ctl01_tbd_sizing_summary(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for case, spec in CTL01_TBD_CASE_SPECS.items():
        in_path = resolve_confined_file(root, spec["default_input"], missing_ok=True)
        if in_path is None:
            continue
        doc = run_ctl01_tbd_sizing_case(case, in_path)
        cand = doc["results"]["proposedUnreviewedCandidate"]
        rows.append({
            "case": case,
            "analysis_id": spec["analysis_id"],
            "target_design_inputs": spec["target_design_inputs"],
            "candidate_status": str(cand["candidateDesignInputStatus"]),
            "architecture_summary": str(cand["architectureSummary"]),
            "doc_rel": spec["doc_rel"],
        })
    return rows


def build_engineering_bundle(root: str | Path | None = None) -> dict[str, object]:
    """Run all three engineering pillars deterministically from the OCE repository root."""
    resolved = discover_root(root)
    gates, gate_counts = load_gates(resolved)
    p1 = run_pillar1_analysis(resolved)
    p2 = run_pillar2_analysis(oce_inputs=p1["oce_design_inputs"])
    p3 = run_pillar3_analysis()
    adr0002 = p1["adr0002_clause_alignment"]
    mpg01_summary = _load_mpg01_summary(resolved)
    catalog_summary = _load_catalog_summary(resolved)
    ctl01_tbd_sizing = _load_ctl01_tbd_sizing_summary(resolved)
    tier_a_hardware_packages = _load_tier_a_hardware_packages(resolved)
    return {
        "schema_version": "1.0.0",
        "project": "Open Construction Equipment <-> ACMS-01 (OCE-CTL-01)",
        "verdict": VERDICT,
        "gates_signed": gate_counts.get("signed", 0),
        "gates_unsigned": gate_counts.get("unsigned", 0),
        "gates_total": len(gates),
        "bunker_habitable": False,
        "evidence_grades_present": ["C cited", "D asserted"],
        "epistemic_notice": (
            "Concept-only, AI-assisted, unvalidated, offline engineering simulation. Every "
            "value is target, assumption, TBD, arithmetic pin, or simulated. "
            "No physical measurement, build release, or gate signature exists. "
            "Checks execute directly against live hardware/ctl01/, hardware/mpg01/, "
            "hardware/acms-*/, docs/decisions/ADR-0002, safety.py, and hardware/catalog/equipment-database.json. "
            "Overall compliance verdict remains DOES NOT SERVE."
        ),
        "adr0002_alignment": adr0002,
        "mpg01_summary": mpg01_summary,
        "catalog_summary": catalog_summary,
        "ctl01_tbd_sizing": ctl01_tbd_sizing,
        "tier_a_hardware_packages": tier_a_hardware_packages,
        "pillar_1": p1,
        "pillar_2": p2,
        "pillar_3": p3,
    }


def bundle_to_json(bundle: dict[str, object]) -> str:
    """Serialize engineering bundle canonically (PYTHONHASHSEED-invariant)."""
    return json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _esc(text: object) -> str:
    return escape_ascii_html(text)


def _safe_inline_json(bundle: dict[str, object]) -> str:
    return safe_inline_json(bundle)


def _trim_bundle_for_html(bundle: dict[str, object]) -> dict[str, object]:
    """Retain strictly the fields consumed by the inline HTML JavaScript widgets."""
    p1 = bundle["pillar_1"]
    p2 = bundle["pillar_2"]
    p3 = bundle["pillar_3"]
    sens = p1["tbd_parametric_sensitivity"]
    stopping = p2["fleet_stopping_and_safe_state"]
    t4_suite = p2["t4_fault_injection_suite"]
    geom = p3["geometry"]

    trimmed_t4: list[dict[str, object]] = []
    for sc in t4_suite["scenarios"]:
        entry: dict[str, object] = {
            "id": sc["id"],
            "title": sc["title"],
            "fail_closed_verified": sc["fail_closed_verified"],
            "acms_refs": list(sc["acms_refs"]),
        }
        notes = sc.get("physics_or_cyber_notes")
        if isinstance(notes, dict) and notes.get("mitigation") is not None:
            entry["physics_or_cyber_notes"] = {"mitigation": notes["mitigation"]}
        if "trace" in sc:
            entry["trace"] = [
                {
                    "label": st["label"],
                    "output": st["output"],
                }
                for st in sc["trace"]
            ]
        if "attack_cases" in sc:
            entry["attack_cases"] = [
                {
                    "case": ac["case"],
                    "accepted": ac["accepted"],
                    "command_linear_mps": ac["command_linear_mps"],
                    "command_yaw_rps": ac["command_yaw_rps"],
                    "rejection_reasons": list(ac["rejection_reasons"]),
                }
                for ac in sc["attack_cases"]
            ]
        trimmed_t4.append(entry)

    trimmed_p3_scenarios: list[dict[str, object]] = []
    for sc in p3["scenarios"]:
        trimmed_frames = [
            {
                "t_s": fr["t_s"],
                "pinch_owner": fr["pinch_owner"],
                "dual_stop_latched": fr["dual_stop_latched"],
                "separation_m": fr["separation_m"],
                "min_wall_clearance_mm": fr.get("min_wall_clearance_mm"),
                "contact_force_n": fr["contact_force_n"],
                "event": fr["event"],
                "machines": [
                    {
                        "machine_id": m["machine_id"],
                        "x_m": m["x_m"],
                        "y_m": m["y_m"],
                        "heading_deg": m["heading_deg"],
                        "node_id": m["node_id"],
                        "speed_mps": m["speed_mps"],
                        "lease_remaining_s": m["lease_remaining_s"],
                        "sf0_latched": m["sf0_latched"],
                        "arm_secured": m["arm_secured"],
                        "loto_zero_energy_verified": m["loto_zero_energy_verified"],
                    }
                    for m in fr["machines"]
                ],
            }
            for fr in sc["frames"]
        ]
        trimmed_p3_scenarios.append(
            {
                "id": sc["id"],
                "title": sc["title"],
                "invariants": {
                    "min_wall_clearance_mm": sc["invariants"]["min_wall_clearance_mm"],
                },
                "frames": trimmed_frames,
            }
        )

    return {
        "schema_version": bundle["schema_version"],
        "verdict": bundle["verdict"],
        "gates_signed": bundle["gates_signed"],
        "gates_total": bundle["gates_total"],
        "bunker_habitable": bundle["bunker_habitable"],
        "pillar_1": {
            "tbd_parametric_sensitivity": {
                "thresholds": dict(sens["thresholds"]),
                "braking_deceleration_sweep": [
                    {
                        "brake_decel_mps2": r["brake_decel_mps2"],
                        "odd_speed_cap_15pct_mps": r["odd_speed_cap_15pct_mps"],
                    }
                    for r in sens["braking_deceleration_sweep"]
                ],
                "downhill_tipping_stability_sweep": [
                    {
                        "track_contact_length_m": r["track_contact_length_m"],
                        "veh_cg_height_m": r["veh_cg_height_m"],
                        "load_overhang_m": r["load_overhang_m"],
                        "static_tipping_factor": r["static_tipping_factor"],
                        "dynamic_braking_tipping_factor_at_3mps2": r["dynamic_braking_tipping_factor_at_3mps2"],
                        "meets_2x_iso_roc_margin": r["meets_2x_iso_roc_margin"],
                        "meets_iso_ctl_35pct_margin": r["meets_iso_ctl_35pct_margin"],
                    }
                    for r in sens["downhill_tipping_stability_sweep"]
                ],
                "hydraulic_pressure_flow_sweep": [
                    {
                        "relief_pressure_mpa": r["relief_pressure_mpa"],
                        "max_flow_lpm": r["max_flow_lpm"],
                    }
                    for r in sens["hydraulic_pressure_flow_sweep"]
                ],
                "thermal_endurance_sweep": [
                    {
                        "duty_fraction_of_40kw": r["duty_fraction_of_40kw"],
                        "estimated_runtime_h": r["estimated_runtime_h"],
                    }
                    for r in sens["thermal_endurance_sweep"]
                ],
            },
        },
        "pillar_2": {
            "fleet_stopping_and_safe_state": {
                "usable_clearance_m": stopping["usable_clearance_m"],
                "max_response_s": stopping["max_response_s"],
                "fleet_profiles": [
                    {
                        "id": prof["id"],
                        "label": prof["label"],
                        "speed_mps": prof["speed_mps"],
                        "in_t4_matrix": prof["in_t4_matrix"],
                    }
                    for prof in stopping["fleet_profiles"]
                ],
            },
            "t4_fault_injection_suite": {
                "scenarios": trimmed_t4,
            },
        },
        "pillar_3": {
            "geometry": {
                "m2_length_m": geom["m2_length_m"],
                "m2_width_m": geom["m2_width_m"],
                "m2_exact_diagonal_m": geom["m2_exact_diagonal_m"],
                "pinch_centerline_y_m": geom["pinch_centerline_y_m"],
                "corridor_layout": geom["corridor_layout"],
            },
            "network": {
                "nodes": [
                    {
                        "node_id": n["node_id"],
                        "x_m": n["x_m"],
                        "y_m": n["y_m"],
                        "clear_width_m": n["clear_width_m"],
                        "turn_permitted": n["turn_permitted"],
                    }
                    for n in p3["network"]["nodes"]
                ],
            },
            "scenarios": trimmed_p3_scenarios,
        },
    }


STYLE = """
:root {
  --paper: #f6f3ea;
  --surface: #fffdf8;
  --wash: #ece7d8;
  --ink: #1f241e;
  --muted: #565d53;
  --rule: #c9c3b2;
  --accent: #9b3a24;
  --accent-bg: #f6e7e2;
  --green: #245a3d;
  --green-bg: #e4f1e8;
  --amber: #7d560f;
  --amber-bg: #f8eed9;
  --slate: #244b6d;
  --slate-bg: #e3ecf4;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  --serif: Georgia, "Times New Roman", Times, serif;
  --sans: "Segoe UI", system-ui, -apple-system, Helvetica, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); font-size: 100%; }
body {
  margin: 0;
  font: 1rem/1.55 var(--sans);
  -webkit-text-size-adjust: 100%;
}
a:focus-visible,
button:focus-visible,
select:focus-visible,
input:focus-visible,
summary:focus-visible,
[tabindex="0"]:focus-visible {
  outline: 2px solid var(--slate);
  outline-offset: 2px;
}
.skip {
  position: absolute;
  left: -9999px;
  top: 0;
  background: var(--ink);
  color: var(--paper);
  padding: 0.5rem 0.75rem;
  z-index: 20;
}
.skip:focus { left: 0.5rem; top: 0.5rem; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 0 1.25rem; }
header.mast { padding-top: 2.2rem; padding-bottom: 1.25rem; border-bottom: 3px double var(--ink); }
.eyebrow {
  margin: 0 0 0.6rem;
  font: 700 0.75rem/1.2 var(--mono);
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--accent);
}
h1 {
  margin: 0;
  font: 400 clamp(1.75rem, 4vw, 2.9rem)/1.08 var(--serif);
  letter-spacing: -0.02em;
}
.dek { max-width: 78ch; margin: 0.85rem 0 0; color: var(--muted); font-size: 1rem; }
.meta-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  margin-top: 1rem;
  font: 0.82rem/1.4 var(--mono);
}
.meta-links a { color: var(--slate); text-decoration: underline; }
.banner {
  margin: 1.25rem 0;
  padding: 0.9rem 1.15rem;
  border-inline-start: 4px solid var(--accent);
  border-block: 1px solid var(--accent);
  background: var(--accent-bg);
  font-size: 0.92rem;
}
.banner strong { color: var(--accent); }
.kpi-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(170px, 100%), 1fr));
  gap: 0.75rem;
  margin: 1.25rem 0 1.6rem;
}
.kpi {
  background: var(--surface);
  border: 1px solid var(--rule);
  padding: 0.8rem 0.95rem;
  min-width: 0;
  max-width: 100%;
}
.kpi .val { display: block; font: 400 1.65rem/1.1 var(--serif); }
.kpi .lbl { display: block; margin-top: 0.25rem; font: 0.76rem/1.3 var(--mono); color: var(--muted); }
.bad { color: var(--accent); }
.ok { color: var(--green); }
.warn { color: var(--amber); }

/* Accessible single-row scrollable tablist */
.tablist {
  display: flex;
  overflow-x: auto;
  gap: 0.25rem;
  border-bottom: 1px solid var(--rule);
  scroll-snap-type: inline proximity;
  margin-top: 1.5rem;
}
.tablist button[role="tab"] {
  position: relative;
  flex: none;
  scroll-snap-align: start;
  appearance: none;
  background: transparent;
  border: 0;
  padding: 0.75rem 1.05rem;
  font: 600 0.92rem/1.2 var(--sans);
  color: var(--muted);
  cursor: pointer;
}
.tablist button[role="tab"]:hover { color: var(--ink); }
.tablist button[role="tab"][aria-selected="true"] {
  color: var(--accent);
}
.tablist button[role="tab"][aria-selected="true"]::after {
  content: "";
  position: absolute;
  inset: auto 0 0;
  border-block-end: 3px solid var(--accent);
}
/* No padding/margin/border on [role="tabpanel"] itself (hidden=until-found rule) */
.panel-body { padding: 1.4rem 0 2.4rem; min-width: 0; max-width: 100%; }

h2 {
  margin: 0 0 0.75rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid var(--rule);
  font: 400 1.45rem/1.2 var(--serif);
}
h3 { margin: 1.5rem 0 0.55rem; font: 700 0.98rem/1.3 var(--sans); }
p { max-width: 84ch; }
.pill {
  display: inline-block;
  padding: 0.12rem 0.48rem;
  font: 700 0.72rem/1.3 var(--mono);
  border: 1px solid currentColor;
  text-transform: uppercase;
}
.pill-crit, .pill-fail { color: var(--accent); background: var(--accent-bg); }
.pill-high, .pill-warn { color: var(--amber); background: var(--amber-bg); }
.pill-ok { color: var(--green); background: var(--green-bg); }
.pill-info { color: var(--slate); background: var(--slate-bg); }

/* Responsive tables with sticky headers, sticky first column, and container queries */
.table-wrapper {
  overflow: auto;
  max-inline-size: 100%;
  max-block-size: min(520px, 75vh);
  border: 1px solid var(--rule);
  background: var(--surface);
  container-type: inline-size;
  margin: 0.75rem 0 1.35rem;
}
table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 0.86rem;
}
caption {
  text-align: left;
  padding: 0.55rem 0.75rem;
  font: 700 0.8rem/1.3 var(--mono);
  background: var(--wash);
  border-bottom: 1px solid var(--rule);
}
thead {
  position: sticky;
  inset-block-start: 0;
  z-index: 2;
}
thead th {
  background: var(--wash);
  border-bottom: 2px solid var(--ink);
  padding: 0.5rem 0.65rem;
  text-align: left;
  font: 700 0.78rem/1.25 var(--mono);
  white-space: nowrap;
}
thead th:first-child {
  position: sticky;
  inset-inline-start: 0;
  z-index: 3;
}
tbody th, tbody td {
  padding: 0.48rem 0.65rem;
  border-bottom: 1px solid var(--rule);
  vertical-align: top;
}
tbody th {
  position: sticky;
  inset-inline-start: 0;
  background: var(--surface);
  z-index: 1;
  text-align: left;
  font: 700 0.8rem/1.3 var(--mono);
  white-space: nowrap;
}
tbody tr:nth-child(even) td, tbody tr:nth-child(even) th { background: #faf7ef; }
@container (width < 580px) {
  thead th, tbody th, tbody td { font-size: 0.78rem; padding: 0.4rem 0.5rem; }
  thead th:first-child, tbody th { position: static; white-space: normal; }
}

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem 1rem;
  align-items: center;
  padding: 0.75rem 0.95rem;
  background: var(--wash);
  border: 1px solid var(--rule);
  margin: 0.75rem 0 1rem;
  font: 0.84rem/1.3 var(--mono);
  max-width: 100%;
}
.controls button, .controls select, .controls input {
  font: 600 0.82rem/1.2 var(--mono);
  padding: 0.35rem 0.7rem;
  border: 1px solid var(--ink);
  background: var(--surface);
  color: var(--ink);
  cursor: pointer;
  max-width: 100%;
  min-width: 0;
}
.controls input[type="range"] { padding: 0; border: 0; background: transparent; }
.controls button[disabled] { opacity: 0.45; cursor: not-allowed; }
.controls button[aria-pressed="true"] {
  background: var(--ink);
  color: var(--paper);
}
.controls label {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  max-width: 100%;
  min-width: 0;
}
.viz-box {
  background: var(--surface);
  border: 1px solid var(--rule);
  padding: 0.85rem;
  margin: 0.75rem 0 1.25rem;
  min-width: 0;
  max-width: 100%;
}
.viz-box svg { display: block; width: 100%; height: auto; }
.grid-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
  gap: 1rem;
  margin: 0.75rem 0 1.25rem;
  min-width: 0;
  max-width: 100%;
}
.card {
  background: var(--surface);
  border: 1px solid var(--rule);
  padding: 0.9rem 1rem;
  min-width: 0;
  max-width: 100%;
}
.card h3, .card h4 {
  margin: 0 0 0.45rem;
  font: 700 0.94rem/1.35 var(--sans);
  overflow-wrap: anywhere;
}
details.data-details {
  margin: 0.75rem 0 1.25rem;
  border: 1px solid var(--rule);
  background: var(--surface);
  padding: 0.55rem 0.9rem;
}
details.data-details summary {
  cursor: pointer;
  font: 700 0.86rem/1.4 var(--mono);
  padding: 0.25rem 0;
}
.mono, code { font-family: var(--mono); font-size: 0.84rem; overflow-wrap: anywhere; }
.note {
  padding: 0.75rem 0.9rem;
  border-inline-start: 3px solid var(--slate);
  background: var(--slate-bg);
  font-size: 0.88rem;
  margin: 0.85rem 0;
}
footer {
  margin-top: 2rem;
  padding: 1.25rem 0 2.2rem;
  border-top: 2px solid var(--ink);
  font: 0.8rem/1.5 var(--mono);
  color: var(--muted);
}
footer a { color: var(--slate); }
@media print {
  .skip, .tablist, .controls, script, noscript { display: none !important; }
  [role="tabpanel"], [role="tabpanel"][hidden] {
    display: block !important;
    content-visibility: visible !important;
  }
  body { background: #fff; color: #000; font-size: 10pt; }
  .wrap { max-width: none; padding: 0; }
  .table-wrapper { max-block-size: none; overflow: visible; container-type: normal; border: 1px solid #888; }
  thead { position: static; }
  thead th, tbody th { white-space: normal; }
  thead th:first-child, tbody th { position: static; }
  details.data-details { break-inside: avoid; }
  a { color: inherit; text-decoration: none; }
}
"""


SCRIPT = r"""
(function () {
  'use strict';

  function parseBundle() {
    var el = document.getElementById('oce-engineering-bundle');
    if (!el) return null;
    return JSON.parse(el.textContent);
  }

  function svgEl(tag, attrs, text) {
    var ns = 'http://www.w3.org/2000/svg';
    var node = document.createElementNS(ns, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        node.setAttribute(k, String(attrs[k]));
      });
    }
    if (text !== undefined) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function prefersReducedMotion() {
    return typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  // Pure stopping physics helper mirrored from safety_gate.py for interactive slider
  function computeStop(v, tResp, aBrake, gradeFrac, dClear, maxResp) {
    var g = 9.80665;
    var hyp = Math.hypot(1.0, gradeFrac);
    var sinT = gradeFrac / hyp;
    var cosT = 1.0 / hyp;
    var gSin = g * sinT;
    var netA = aBrake - gSin;
    var react = v * tResp;
    var stop = netA <= 0 ? null : react + (v * v) / (2.0 * netA);
    var vCap = netA <= 0 ? 0.0 : (-netA * tResp + Math.sqrt((netA * tResp) * (netA * tResp) + 2.0 * netA * dClear));
    var rem = dClear - react;
    var reqA = rem <= 0 ? null : (v * v) / (2.0 * rem) + gSin;
    var reqMu = reqA === null ? null : reqA / (g * cosT);
    var respExceeded = tResp > maxResp + 1e-6;
    return {
      netA: netA,
      stop: stop,
      vCap: vCap,
      reqA: reqA,
      reqMu: reqMu,
      respExceeded: respExceeded,
      pass: stop !== null && !respExceeded && stop <= dClear
    };
  }

  function initTabs(onTabSwitch) {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));
    if (!tabs.length) return;

    function selectTab(target, focusIt) {
      var activeId = target.getAttribute('aria-controls') || '';
      tabs.forEach(function (tab, idx) {
        var active = tab === target;
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
        tab.setAttribute('tabindex', active ? '0' : '-1');
        var panel = panels[idx];
        if (panel) {
          if (active) {
            panel.removeAttribute('hidden');
          } else {
            panel.setAttribute('hidden', 'until-found');
          }
        }
      });
      if (typeof onTabSwitch === 'function') onTabSwitch(activeId);
      if (focusIt) target.focus();
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener('click', function () { selectTab(tab, false); });
      tab.addEventListener('keydown', function (ev) {
        var next = null;
        if (ev.key === 'ArrowRight') next = tabs[(idx + 1) % tabs.length];
        else if (ev.key === 'ArrowLeft') next = tabs[(idx - 1 + tabs.length) % tabs.length];
        else if (ev.key === 'Home') next = tabs[0];
        else if (ev.key === 'End') next = tabs[tabs.length - 1];
        if (next) {
          ev.preventDefault();
          selectTab(next, true);
        }
      });
    });

    panels.forEach(function (panel, idx) {
      panel.addEventListener('beforematch', function () {
        if (tabs[idx]) selectTab(tabs[idx], false);
      });
    });
  }

  function initInterfaceFilter() {
    var btns = Array.prototype.slice.call(document.querySelectorAll('[data-if-filter]'));
    var rows = Array.prototype.slice.call(document.querySelectorAll('#oce-if-table tbody tr'));
    var countEl = document.getElementById('oce-if-count');

    function updateCount(visibleCount, mode) {
      if (countEl) {
        countEl.textContent = 'Showing ' + visibleCount + ' of ' + rows.length + ' OCE IF-* rows (filter: ' + mode + ')';
      }
    }

    btns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var mode = btn.getAttribute('data-if-filter');
        btns.forEach(function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
        var shown = 0;
        rows.forEach(function (tr) {
          var mapped = tr.getAttribute('data-mapped') === 'true';
          var show = mode === 'all' || (mode === 'mapped' && mapped) || (mode === 'unmapped' && !mapped);
          tr.style.display = show ? '' : 'none';
          if (show) shown += 1;
        });
        updateCount(shown, mode);
      });
    });
    updateCount(rows.length, 'all');
  }

  function initSensitivityChart(bundle) {
    var sel = document.getElementById('tbd-sweep-select');
    var host = document.getElementById('tbd-sweep-svg');
    var note = document.getElementById('tbd-sweep-note');
    if (!sel || !host) return;
    var sens = bundle.pillar_1.tbd_parametric_sensitivity;
    var th = sens.thresholds;

    function buildStabilitySlice(zCgTarget) {
      var slice = sens.downhill_tipping_stability_sweep.filter(function (r) {
        return Math.abs(r.veh_cg_height_m - zCgTarget) < 1e-6;
      });
      var allDyn = sens.downhill_tipping_stability_sweep.map(function (r) { return r.dynamic_braking_tipping_factor_at_3mps2; });
      var sliceDyn = slice.map(function (r) { return r.dynamic_braking_tipping_factor_at_3mps2; });
      var sliceStat = slice.map(function (r) { return r.static_tipping_factor; });
      var minS = Math.min.apply(null, sliceStat);
      var maxS = Math.max.apply(null, sliceStat);
      var minD = Math.min.apply(null, sliceDyn);
      var maxD = Math.max.apply(null, sliceDyn);
      var allMinD = Math.min.apply(null, allDyn);
      var allMaxD = Math.max.apply(null, allDyn);
      var items = slice.map(function (r) {
        var color = r.static_tipping_factor >= th.iso_ctl_35pct_sf
          ? '#245a3d'
          : (r.static_tipping_factor >= th.static_tipping_min_sf ? '#7d560f' : '#9b3a24');
        return {
          x1: 'L=' + r.track_contact_length_m + 'm',
          x2: 'd=' + r.load_overhang_m + 'm',
          y: r.static_tipping_factor,
          color: color
        };
      });
      return {
        items: items,
        xLabel: 'Track contact L & 500 kg ROC overhang d @ z_cg=' + zCgTarget.toFixed(2) + ' m, 15% downhill',
        yLabel: 'Static tipping factor',
        refLines: [
          { y: th.static_tipping_min_sf, text: 'Min static: ' + th.static_tipping_min_sf.toFixed(1) + 'x', color: '#9b3a24', dash: '6 4' },
          { y: th.iso_ctl_35pct_sf, text: 'ISO CTL 35%: ' + th.iso_ctl_35pct_sf.toFixed(2) + 'x', color: '#244b6d', dash: '4 3' }
        ],
        caption: 'Simulated longitudinal stability sensitivity (DI-STR-001 / DI-ROC-001 TBD) at z_cg = ' +
          zCgTarget.toFixed(2) + ' m on 15% downhill: static tipping factor spans ' + minS.toFixed(2) +
          'x-' + maxS.toFixed(2) + 'x (green >= ' + th.iso_ctl_35pct_sf.toFixed(2) + 'x ISO CTL 35%, amber >= ' +
          th.static_tipping_min_sf.toFixed(1) + 'x min, red < ' + th.static_tipping_min_sf.toFixed(1) +
          'x). Under 3.0 m/s^2 emergency braking, dynamic pitch drops tipping factors to ' +
          minD.toFixed(2) + 'x-' + maxD.toFixed(2) + 'x (27-case dynamic range: ' +
          allMinD.toFixed(2) + 'x-' + allMaxD.toFixed(2) + 'x).'
      };
    }

    function render(kind) {
      clearNode(host);
      var W = 820, H = 305, padL = 72, padR = 24, padT = 46, padB = 60;
      var plotW = W - padL - padR, plotH = H - padT - padB;
      host.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
      host.appendChild(svgEl('rect', { x: 0, y: 0, width: W, height: H, fill: '#fffdf8' }));
      host.appendChild(svgEl('line', { x1: padL, y1: padT, x2: padL, y2: H - padB, stroke: '#1f241e', 'stroke-width': 1.2 }));
      host.appendChild(svgEl('line', { x1: padL, y1: H - padB, x2: W - padR, y2: H - padB, stroke: '#1f241e', 'stroke-width': 1.2 }));

      var items = [], xLabel = '', yLabel = '', refLines = [], caption = '';
      if (kind === 'braking') {
        items = sens.braking_deceleration_sweep.map(function (r) {
          var y = r.odd_speed_cap_15pct_mps;
          var color = y >= th.ctl01_manual_speed_mps ? '#245a3d' : (y >= th.t4_max_speed_mps ? '#7d560f' : '#9b3a24');
          return { x1: r.brake_decel_mps2 + ' m/s^2', x2: '', y: y, color: color };
        });
        xLabel = 'Assumed braking deceleration a_brake (DI-BRK-001 TBD)';
        yLabel = 'ODD v_max on 15% grade (m/s)';
        refLines = [
          { y: th.t4_max_speed_mps, text: 'T4 max: ' + th.t4_max_speed_mps.toFixed(2) + ' m/s', color: '#7d560f', dash: '4 3' },
          { y: th.ctl01_manual_speed_mps, text: 'CTL-01 manual: ' + th.ctl01_manual_speed_mps.toFixed(2) + ' m/s', color: '#9b3a24', dash: '6 4' }
        ];
        caption = 'Simulated parametric sensitivity over DI-BRK-001 (TBD): maximum ODD speed on 15% downhill grade to stop inside ' +
          bundle.pillar_2.fleet_stopping_and_safe_state.usable_clearance_m.toFixed(2) + ' m at ' +
          Math.round(bundle.pillar_2.fleet_stopping_and_safe_state.max_response_s * 1000) +
          ' ms response. Green >= ' + th.ctl01_manual_speed_mps.toFixed(2) + ' m/s (CTL-01 manual), amber >= ' +
          th.t4_max_speed_mps.toFixed(2) + ' m/s (T4 max), red < ' + th.t4_max_speed_mps.toFixed(2) + ' m/s.';
      } else if (kind === 'stability' || kind === 'stability-z085') {
        var zTarget = kind === 'stability-z085' ? 0.85 : 0.70;
        var st = buildStabilitySlice(zTarget);
        items = st.items;
        xLabel = st.xLabel;
        yLabel = st.yLabel;
        refLines = st.refLines;
        caption = st.caption;
      } else if (kind === 'hydraulic') {
        items = sens.hydraulic_pressure_flow_sweep.map(function (r) {
          return { x1: r.relief_pressure_mpa + ' MPa', x2: '', y: r.max_flow_lpm, color: '#244b6d' };
        });
        xLabel = 'Hydraulic relief pressure (DI-HYD-002 TBD)';
        yLabel = 'Max flow at 10 kW (L/min)';
        caption = 'Simulated hydraulic envelope bounded by DI-HYD-P001 (10 kW target, eta=0.85 assumed). DI-HYD-001 has no auxiliary hydraulic circuit for rotary implements.';
      } else {
        items = sens.thermal_endurance_sweep.map(function (r) {
          var y = r.estimated_runtime_h;
          var color = y >= th.thermal_target_h ? '#245a3d' : (y >= th.thermal_block_h ? '#7d560f' : '#9b3a24');
          return { x1: Math.round(r.duty_fraction_of_40kw * 100) + '% duty', x2: '', y: y, color: color };
        });
        xLabel = 'Mean duty fraction of 40 kW installed power (DI-THM-001 TBD)';
        yLabel = 'Runtime per 30 kWh pack (h)';
        refLines = [
          { y: th.thermal_block_h, text: th.thermal_block_h.toFixed(1) + ' h continuous block', color: '#9b3a24', dash: '6 4' },
          { y: th.thermal_target_h, text: th.thermal_target_h.toFixed(1) + ' h target', color: '#244b6d', dash: '4 3' }
        ];
        var minH = Math.min.apply(null, items.map(function (it) { return it.y; }));
        var maxH = Math.max.apply(null, items.map(function (it) { return it.y; }));
        caption = 'Simulated runtime for 30 kWh LFP (85% usable SoC, 88% efficiency): ' +
          minH.toFixed(2) + ' h-' + maxH.toFixed(2) + ' h per charge (' +
          (10.0 / maxH).toFixed(1) + ' to ' + (10.0 / minH).toFixed(1) + ' charges per 10 h shift).';
      }

      var maxData = items.reduce(function (acc, it) { return Math.max(acc, it.y); }, 0);
      var maxRef = refLines.reduce(function (acc, rl) { return Math.max(acc, rl.y); }, 0);
      var rawMax = Math.max(1.0, maxData, maxRef);
      var maxY = Math.ceil(rawMax * 1.18 * 10) / 10;

      var step = plotW / items.length;
      items.forEach(function (it, idx) {
        var bw = Math.max(18, step * 0.56);
        var bx = padL + idx * step + (step - bw) / 2;
        var bh = Math.min(plotH, (it.y / maxY) * plotH);
        var by = H - padB - bh;
        host.appendChild(svgEl('rect', {
          x: bx.toFixed(1),
          y: by.toFixed(1),
          width: bw.toFixed(1),
          height: bh.toFixed(1),
          fill: it.color
        }));
        host.appendChild(svgEl('text', {
          x: (bx + bw / 2).toFixed(1),
          y: (by - 6).toFixed(1),
          'text-anchor': 'middle',
          'font-size': 10,
          'font-family': 'monospace',
          fill: '#1f241e'
        }, it.y.toFixed(2)));
        host.appendChild(svgEl('text', {
          x: (bx + bw / 2).toFixed(1),
          y: (H - padB + 16).toFixed(1),
          'text-anchor': 'middle',
          'font-size': 10,
          'font-family': 'monospace',
          fill: '#565d53'
        }, it.x1));
        if (it.x2) {
          host.appendChild(svgEl('text', {
            x: (bx + bw / 2).toFixed(1),
            y: (H - padB + 30).toFixed(1),
            'text-anchor': 'middle',
            'font-size': 10,
            'font-family': 'monospace',
            fill: '#565d53'
          }, it.x2));
        }
      });

      refLines.forEach(function (rl, idx) {
        var ry = H - padB - (rl.y / maxY) * plotH;
        host.appendChild(svgEl('line', {
          x1: padL, y1: ry.toFixed(1), x2: W - padR, y2: ry.toFixed(1),
          stroke: rl.color, 'stroke-width': 1.5, 'stroke-dasharray': rl.dash
        }));
        host.appendChild(svgEl('text', {
          x: W - padR, y: 16 + idx * 16, 'text-anchor': 'end',
          'font-size': 10, 'font-family': 'monospace', fill: rl.color, 'font-weight': 'bold'
        }, '--- ' + rl.text));
      });

      host.appendChild(svgEl('text', {
        x: padL + plotW / 2, y: H - 8, 'text-anchor': 'middle',
        'font-size': 11, 'font-family': 'monospace', fill: '#1f241e'
      }, xLabel));
      host.appendChild(svgEl('text', {
        x: 16, y: padT + plotH / 2, 'text-anchor': 'middle',
        transform: 'rotate(-90 16 ' + (padT + plotH / 2) + ')',
        'font-size': 11, 'font-family': 'monospace', fill: '#1f241e'
      }, yLabel));

      host.setAttribute('aria-label', 'Parametric sensitivity chart: ' + xLabel + ' vs ' + yLabel);
      if (note) note.textContent = caption;
    }

    sel.addEventListener('change', function () { render(sel.value); });
    render(sel.value);
  }

  function initStoppingViz(bundle) {
    var decelEl = document.getElementById('slider-decel');
    var gradeEl = document.getElementById('slider-grade');
    var respEl = document.getElementById('slider-resp');
    var decelOut = document.getElementById('out-decel');
    var gradeOut = document.getElementById('out-grade');
    var respOut = document.getElementById('out-resp');
    var outVal = document.getElementById('stopping-readout');
    var svg = document.getElementById('stopping-svg');
    if (!decelEl || !svg) return;
    var stopping = bundle.pillar_2.fleet_stopping_and_safe_state;
    var profiles = stopping.fleet_profiles;
    var dClear = stopping.usable_clearance_m;
    var maxResp = stopping.max_response_s;

    function draw() {
      var aBrake = parseFloat(decelEl.value);
      var gradePct = parseFloat(gradeEl.value);
      var respMs = parseFloat(respEl.value);
      var gradeFrac = gradePct / 100.0;
      var respS = respMs / 1000.0;

      if (decelOut) decelOut.textContent = aBrake.toFixed(1) + ' m/s^2';
      if (gradeOut) gradeOut.textContent = gradePct.toFixed(0) + '%';
      if (respOut) respOut.textContent = respMs.toFixed(0) + ' ms';
      decelEl.setAttribute('aria-valuetext', aBrake.toFixed(1) + ' meters per second squared');
      gradeEl.setAttribute('aria-valuetext', gradePct.toFixed(0) + ' percent downhill');
      respEl.setAttribute('aria-valuetext', respMs.toFixed(0) + ' milliseconds');

      var sample = computeStop(1.0, respS, aBrake, gradeFrac, dClear, maxResp);
      var maxRespMs = Math.round(maxResp * 1000);
      var statusTail;
      if (sample.netA <= 0) {
        statusTail = 'RUNAWAY (a_brake <= g*sin(theta)) - RELEASE BLOCKED (v_max=0.00 m/s)';
      } else if (sample.respExceeded) {
        statusTail = 'RESPONSE > ' + maxRespMs + ' ms LIMIT - RELEASE BLOCKED (kinematic v_max=' + sample.vCap.toFixed(2) + ' m/s)';
      } else {
        statusTail = 'Derived ODD speed cap v_max=' + sample.vCap.toFixed(2) + ' m/s (' + (sample.vCap * 3.6).toFixed(1) + ' km/h)';
      }
      outVal.textContent =
        'a_brake=' + aBrake.toFixed(1) + ' m/s^2 (TBD) | grade=' + gradePct.toFixed(0) +
        '% downhill | t_resp=' + respMs.toFixed(0) + ' ms | ' + statusTail;

      clearNode(svg);
      var W = 960, rowH = 30, padL = 365, padR = 135, padT = 34, padB = 36;
      var H = padT + profiles.length * rowH + padB;
      var maxDist = Math.max(4.0, dClear * 3.0);
      var plotW = W - padL - padR;
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: W, height: H, fill: '#fffdf8' }));

      var ticks = [0, 0.6, dClear, 2.0, 3.0, maxDist];
      ticks.forEach(function (d) {
        var gx = padL + (d / maxDist) * plotW;
        var isLimit = Math.abs(d - dClear) < 0.001;
        svg.appendChild(svgEl('line', {
          x1: gx.toFixed(1), y1: padT, x2: gx.toFixed(1), y2: H - padB,
          stroke: isLimit ? '#9b3a24' : '#ded8c8',
          'stroke-width': isLimit ? 2 : 1,
          'stroke-dasharray': isLimit ? '5 3' : ''
        }));
        svg.appendChild(svgEl('text', {
          x: gx.toFixed(1), y: H - padB + 16, 'text-anchor': 'middle',
          'font-size': 10, 'font-family': 'monospace',
          fill: isLimit ? '#9b3a24' : '#565d53'
        }, d.toFixed(1) + 'm'));
      });
      svg.appendChild(svgEl('text', {
        x: (padL + (dClear / maxDist) * plotW).toFixed(1), y: 18, 'text-anchor': 'middle',
        'font-size': 11, 'font-family': 'monospace', fill: '#9b3a24', 'font-weight': 'bold'
      }, dClear.toFixed(2) + ' m usable clearance limit'));

      var passCount = 0;
      profiles.forEach(function (p, i) {
        var res = computeStop(p.speed_mps, respS, aBrake, gradeFrac, dClear, maxResp);
        if (res.pass) passCount += 1;
        var cy = padT + i * rowH + 6;
        var barH = 18;
        var rowLabel = p.label + (p.in_t4_matrix ? '' : ' [omitted]') + ' (' + p.speed_mps.toFixed(2) + ' m/s)';
        svg.appendChild(svgEl('text', {
          x: padL - 8, y: cy + 13, 'text-anchor': 'end',
          'font-size': 10, 'font-family': 'monospace',
          fill: p.in_t4_matrix ? '#1f241e' : '#9b3a24'
        }, rowLabel));
        var distVal = res.stop === null ? maxDist : Math.min(maxDist, res.stop);
        var bw = (distVal / maxDist) * plotW;
        svg.appendChild(svgEl('rect', {
          x: padL, y: cy, width: Math.max(2, bw).toFixed(1), height: barH,
          fill: res.pass ? '#245a3d' : '#9b3a24'
        }));
        var overTag = res.respExceeded ? ' (>' + maxRespMs + 'ms)' : '';
        var txt = (res.stop === null ? 'RUNAWAY' : res.stop.toFixed(2) + ' m' + (res.stop > maxDist ? '+' : '')) + overTag;
        var haloW = Math.max(40, txt.length * 6.4 + 6);
        svg.appendChild(svgEl('rect', {
          x: (padL + bw + 3).toFixed(1), y: cy + 2,
          width: haloW.toFixed(1), height: 14, rx: 2,
          fill: '#fffdf8'
        }));
        svg.appendChild(svgEl('text', {
          x: (padL + bw + 6).toFixed(1), y: cy + 13,
          'font-size': 10, 'font-family': 'monospace',
          fill: res.pass ? '#245a3d' : '#9b3a24', 'font-weight': 'bold'
        }, txt));
      });
      svg.setAttribute(
        'aria-label',
        'Fleet stopping distance chart at a_brake=' + aBrake.toFixed(1) + ' m/s2, grade=' +
        gradePct.toFixed(0) + '%, response=' + respMs.toFixed(0) + ' ms: ' + passCount +
        ' of ' + profiles.length + ' profiles clear ' + dClear.toFixed(2) + ' m'
      );
    }

    decelEl.addEventListener('input', draw);
    gradeEl.addEventListener('input', draw);
    respEl.addEventListener('input', draw);
    draw();
  }

  function initT4Inspector(bundle) {
    var sel = document.getElementById('t4-scenario-select');
    var out = document.getElementById('t4-trace-detail');
    if (!sel || !out) return;
    var scenarios = bundle.pillar_2.t4_fault_injection_suite.scenarios;

    function show(id) {
      var sc = scenarios.find(function (s) { return s.id === id; }) || scenarios[0];
      clearNode(out);
      var h = document.createElement('p');
      h.className = 'mono';
      h.textContent = sc.id + ' - ' + sc.title + ' | Fail-closed: ' + (sc.fail_closed_verified ? 'VERIFIED' : 'FAIL') + ' | Refs: ' + sc.acms_refs.join(', ');
      out.appendChild(h);

      if (sc.physics_or_cyber_notes && sc.physics_or_cyber_notes.mitigation) {
        var mit = document.createElement('p');
        mit.className = 'mono';
        mit.textContent = 'Mitigation: ' + sc.physics_or_cyber_notes.mitigation;
        out.appendChild(mit);
      }

      var list = document.createElement('ol');
      list.className = 'mono';
      if (sc.trace) {
        sc.trace.forEach(function (st) {
          var li = document.createElement('li');
          li.textContent = st.label + ' => state=' + st.output.state +
            ' | out=(' + st.output.linear_mps + ' m/s, ' + st.output.yaw_rps + ' rad/s)' +
            ' | reasons=[' + st.output.reasons.join(', ') + ']';
          list.appendChild(li);
        });
      } else if (sc.attack_cases) {
        sc.attack_cases.forEach(function (ac) {
          var li = document.createElement('li');
          li.textContent = ac.case + ' => accepted=' + ac.accepted +
            ' | out=(' + ac.command_linear_mps + ' m/s, ' + ac.command_yaw_rps + ' rad/s)' +
            ' | rejected=[' + ac.rejection_reasons.join(', ') + ']';
          list.appendChild(li);
        });
      }
      out.appendChild(list);
    }

    sel.addEventListener('change', function () { show(sel.value); });
    show(sel.value);
  }

  function initT10Replay(bundle) {
    var scSel = document.getElementById('t10-scenario-select');
    var slider = document.getElementById('t10-frame-slider');
    var frameOut = document.getElementById('t10-frame-output');
    var btnPrev = document.getElementById('t10-prev');
    var btnPlay = document.getElementById('t10-play');
    var btnNext = document.getElementById('t10-next');
    var svg = document.getElementById('t10-svg');
    var hud = document.getElementById('t10-hud');
    if (!scSel || !svg) return;

    var scenarios = bundle.pillar_3.scenarios;
    var nodes = bundle.pillar_3.network.nodes;
    var geom = bundle.pillar_3.geometry;
    var layout = geom.corridor_layout;
    var m2L = geom.m2_length_m;
    var m2W = geom.m2_width_m;
    var m2R = geom.m2_exact_diagonal_m / 2.0;

    var current = scenarios[0];
    var frameIdx = 0;
    var timer = null;

    var sx = 50, sy = 50, ox = 30, oy = 335;
    function px(xm) { return ox + xm * sx; }
    function py(ym) { return oy - ym * sy; }

    var labelPos = {
      REFUGE_BAY: { x: 1.5, y: 5.78, anchor: 'middle' },
      PASSING_BAY: { x: 4.0, y: 5.78, anchor: 'middle' },
      NORTH_BAY: { x: 1.5, y: 1.12, anchor: 'middle' },
      PINCH_NORTH: { x: 4.0, y: 1.12, anchor: 'middle' },
      PINCH_MID: { x: 7.0, y: 1.12, anchor: 'middle' },
      PINCH_SOUTH: { x: 10.0, y: 1.12, anchor: 'middle' },
      SOUTH_BAY: { x: 12.5, y: 3.62, anchor: 'middle' },
      TERMINAL_ALCOVE: { x: 11.80, y: 0.68, anchor: 'end' }
    };

    function drawFrame() {
      var frame = current.frames[frameIdx] || current.frames[0];
      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 780 400');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 780, height: 400, fill: '#fffdf8' }));

      var pri = layout.primary;
      var ref = layout.refuge_bay;
      var pas = layout.passing_bay;
      var term = layout.terminal_alcove;
      var pin = layout.pinch_obstruction;

      // Gallery floor fills (no interior borders across open bay junctions)
      svg.appendChild(svgEl('rect', {
        x: px(pri.x_min_m), y: py(pri.y_max_m),
        width: (pri.x_max_m - pri.x_min_m) * sx,
        height: (pri.y_max_m - pri.y_min_m) * sy,
        fill: '#ece7d8', stroke: 'none'
      }));
      svg.appendChild(svgEl('rect', {
        x: px(ref.x_min_m), y: py(ref.y_max_m),
        width: (ref.x_max_m - ref.x_min_m) * sx,
        height: (ref.y_max_m - pri.y_max_m) * sy,
        fill: '#e4f1e8', stroke: 'none'
      }));
      svg.appendChild(svgEl('rect', {
        x: px(pas.x_min_m), y: py(pas.y_max_m),
        width: (pas.x_max_m - pas.x_min_m) * sx,
        height: (pas.y_max_m - pri.y_max_m) * sy,
        fill: '#e3ecf4', stroke: 'none'
      }));
      svg.appendChild(svgEl('rect', {
        x: px(term.x_min_m), y: py(term.y_max_m),
        width: (term.x_max_m - term.x_min_m) * sx,
        height: (term.y_max_m - term.y_min_m) * sy,
        fill: '#f8eed9', stroke: 'none'
      }));

      // Continuous exterior walkable gallery wall outline (open junctions!)
      var boundaryPts = [
        [pri.x_min_m, pri.y_min_m],
        [term.x_min_m, pri.y_min_m],
        [term.x_min_m, term.y_min_m],
        [term.x_max_m, term.y_min_m],
        [term.x_max_m, pri.y_min_m],
        [pri.x_max_m, pri.y_min_m],
        [pri.x_max_m, pri.y_max_m],
        [pin.x_max_m, pri.y_max_m],
        [pin.x_max_m, pin.y_min_m],
        [pin.x_min_m, pin.y_min_m],
        [pin.x_min_m, pri.y_max_m],
        [pas.x_max_m, pri.y_max_m],
        [pas.x_max_m, pas.y_max_m],
        [pas.x_min_m, pas.y_max_m],
        [pas.x_min_m, pri.y_max_m],
        [ref.x_max_m, pri.y_max_m],
        [ref.x_max_m, ref.y_max_m],
        [ref.x_min_m, ref.y_max_m]
      ].map(function (pt) {
        return px(pt[0]).toFixed(1) + ',' + py(pt[1]).toFixed(1);
      }).join(' ');
      svg.appendChild(svgEl('polygon', {
        points: boundaryPts,
        fill: 'none', stroke: '#565d53', 'stroke-width': 1.8
      }));

      // 1.35 m PINCH CORRIDOR one-sided projection & centerline
      svg.appendChild(svgEl('rect', {
        x: px(pin.x_min_m), y: py(pin.y_max_m),
        width: (pin.x_max_m - pin.x_min_m) * sx,
        height: (pin.y_max_m - pin.y_min_m) * sy,
        fill: '#f6e7e2', stroke: '#9b3a24', 'stroke-width': 1.5, 'stroke-dasharray': '4 2'
      }));
      svg.appendChild(svgEl('line', {
        x1: px(pin.x_min_m), y1: py(layout.pinch_centerline_y_m),
        x2: px(pin.x_max_m), y2: py(layout.pinch_centerline_y_m),
        stroke: '#9b3a24', 'stroke-width': 1, 'stroke-dasharray': '4 3', 'stroke-opacity': '0.6'
      }));
      svg.appendChild(svgEl('text', {
        x: px((pin.x_min_m + pin.x_max_m) / 2), y: py(3.58), 'text-anchor': 'middle',
        'font-size': 8.5, 'font-family': 'monospace', fill: '#9b3a24', 'font-weight': 'bold'
      }, '1.35 m pinch (NO TURNS)'));

      // Node labels & 1.80 m turn node markers (non-overlapping dedicated slots)
      nodes.forEach(function (n) {
        if (n.turn_permitted) {
          svg.appendChild(svgEl('circle', {
            cx: px(n.x_m), cy: py(n.y_m), r: (0.90 * sx).toFixed(1),
            fill: 'none', stroke: '#b5afa0', 'stroke-dasharray': '3 3', 'stroke-width': 1
          }));
        }
        var lp = labelPos[n.node_id] || { x: n.x_m, y: n.y_m + 0.6, anchor: 'middle' };
        svg.appendChild(svgEl('text', {
          x: px(lp.x), y: py(lp.y),
          'text-anchor': lp.anchor, 'font-size': 9.5, 'font-family': 'monospace', fill: '#565d53'
        }, n.node_id + ' (' + n.clear_width_m.toFixed(2) + 'm)'));
      });

      // Draw both M2 robots to true metric scale from bundle geometry
      var colors = ['#244b6d', '#7d560f'];
      frame.machines.forEach(function (m, idx) {
        var cx = px(m.x_m), cy = py(m.y_m);
        var g = svgEl('g', { transform: 'translate(' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ')' });
        g.appendChild(svgEl('circle', {
          cx: 0, cy: 0, r: (m2R * sx).toFixed(1),
          fill: 'none', stroke: m.sf0_latched ? '#9b3a24' : colors[idx],
          'stroke-dasharray': '2 2', 'stroke-width': m.sf0_latched ? 2 : 1
        }));
        var rot = svgEl('g', { transform: 'rotate(' + (-m.heading_deg).toFixed(1) + ')' });
        rot.appendChild(svgEl('rect', {
          x: (-m2L * 0.5 * sx).toFixed(1), y: (-m2W * 0.5 * sy).toFixed(1),
          width: (m2L * sx).toFixed(1), height: (m2W * sy).toFixed(1),
          rx: 4, fill: m.sf0_latched ? '#9b3a24' : colors[idx], 'fill-opacity': '0.88',
          stroke: '#1f241e', 'stroke-width': 1.5
        }));
        rot.appendChild(svgEl('polygon', {
          points: (m2L * 0.5 * sx) + ',0 ' + (m2L * 0.32 * sx) + ',-7 ' + (m2L * 0.32 * sx) + ',7',
          fill: '#fffdf8'
        }));
        g.appendChild(rot);
        g.appendChild(svgEl('text', {
          x: 0, y: 4, 'text-anchor': 'middle', 'font-size': 10,
          'font-family': 'monospace', 'font-weight': 'bold', fill: '#fffdf8'
        }, m.machine_id));
        svg.appendChild(g);
      });

      // Clear bottom legend strip (y=350..395, disjoint from corridor & node labels)
      svg.appendChild(svgEl('line', { x1: 24, y1: 350, x2: 756, y2: 350, stroke: '#c9c3b2', 'stroke-width': 1 }));
      svg.appendChild(svgEl('rect', { x: 30, y: 367, width: 12, height: 12, fill: '#244b6d', stroke: '#1f241e', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', { x: 48, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'M2-A'));
      svg.appendChild(svgEl('rect', { x: 105, y: 367, width: 12, height: 12, fill: '#7d560f', stroke: '#1f241e', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', { x: 123, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'M2-B'));
      svg.appendChild(svgEl('rect', { x: 180, y: 367, width: 12, height: 12, fill: '#9b3a24', stroke: '#1f241e', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', { x: 198, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'SF0 latched'));
      svg.appendChild(svgEl('circle', { cx: 300, cy: 373, r: 6, fill: 'none', stroke: '#8d8674', 'stroke-dasharray': '2 2', 'stroke-width': 1.2 }));
      svg.appendChild(svgEl('text', { x: 314, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'Turn node (>=1.80m)'));
      svg.appendChild(svgEl('rect', { x: 462, y: 367, width: 12, height: 12, fill: '#f6e7e2', stroke: '#9b3a24', 'stroke-dasharray': '3 2', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', { x: 480, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'Pinch (1.35m, no turns)'));
      svg.appendChild(svgEl('line', { x1: 642, y1: 373, x2: 658, y2: 373, stroke: '#9b3a24', 'stroke-dasharray': '4 2', 'stroke-width': 1.5 }));
      svg.appendChild(svgEl('text', { x: 664, y: 377, 'font-size': 10, 'font-family': 'monospace', fill: '#1f241e' }, 'Pinch axis'));

      slider.max = String(current.frames.length - 1);
      slider.value = String(frameIdx);
      slider.setAttribute('aria-valuetext', 'Frame ' + (frameIdx + 1) + ' of ' + current.frames.length + ', t=' + frame.t_s + ' seconds');
      if (frameOut) frameOut.textContent = (frameIdx + 1) + '/' + current.frames.length + ' (' + frame.t_s + ' s)';
      if (btnPrev) btnPrev.disabled = frameIdx <= 0;
      if (btnNext) btnNext.disabled = frameIdx >= current.frames.length - 1;

      var frameWall = frame.min_wall_clearance_mm !== null && frame.min_wall_clearance_mm !== undefined
        ? frame.min_wall_clearance_mm
        : current.invariants.min_wall_clearance_mm;
      var mText = frame.machines.map(function (m) {
        return m.machine_id + '@' + m.node_id + ' (v=' + m.speed_mps + ' m/s, lease=' +
          m.lease_remaining_s + 's, SF0=' + (m.sf0_latched ? 'LATCHED' : 'ok') +
          ', arm=' + (m.arm_secured ? 'secured' : 'EXTENDED') +
          (m.loto_zero_energy_verified ? ', LOTO=PROVED_DEAD' : '') + ')';
      }).join(' || ');
      hud.textContent = 't=' + frame.t_s + ' s | Frame ' + (frameIdx + 1) + '/' + current.frames.length +
        ' | Pinch owner=' + (frame.pinch_owner || 'none') +
        ' | Dual SF0=' + (frame.dual_stop_latched ? 'LATCHED' : 'clear') +
        ' | Sep=' + frame.separation_m + ' m | Frame min wall=' + frameWall + ' mm (scenario min=' + current.invariants.min_wall_clearance_mm + ' mm)' +
        ' | Contact=' + frame.contact_force_n + ' N | ' +
        frame.event + ' || ' + mText;
      svg.setAttribute(
        'aria-label',
        current.id + ' plan view at t=' + frame.t_s + ' s (frame ' + (frameIdx + 1) + ' of ' +
        current.frames.length + '): ' + frame.event
      );
    }

    function stopTimer() {
      if (timer !== null) {
        clearInterval(timer);
        timer = null;
      }
      if (btnPlay) {
        btnPlay.textContent = 'Play';
        btnPlay.setAttribute('aria-pressed', 'false');
      }
      hud.setAttribute('aria-live', 'polite');
    }

    scSel.addEventListener('change', function () {
      stopTimer();
      current = scenarios.find(function (s) { return s.id === scSel.value; }) || scenarios[0];
      frameIdx = 0;
      drawFrame();
    });
    slider.addEventListener('input', function () {
      stopTimer();
      frameIdx = parseInt(slider.value, 10) || 0;
      drawFrame();
    });
    btnPrev.addEventListener('click', function () {
      stopTimer();
      frameIdx = Math.max(0, frameIdx - 1);
      drawFrame();
    });
    btnNext.addEventListener('click', function () {
      stopTimer();
      frameIdx = Math.min(current.frames.length - 1, frameIdx + 1);
      drawFrame();
    });
    btnPlay.addEventListener('click', function () {
      if (timer !== null) {
        stopTimer();
        return;
      }
      if (prefersReducedMotion()) {
        stopTimer();
        frameIdx = frameIdx >= current.frames.length - 1 ? 0 : frameIdx + 1;
        drawFrame();
        return;
      }
      if (frameIdx >= current.frames.length - 1) {
        frameIdx = 0;
        drawFrame();
      }
      hud.setAttribute('aria-live', 'off');
      btnPlay.textContent = 'Pause';
      btnPlay.setAttribute('aria-pressed', 'true');
      timer = setInterval(function () {
        if (frameIdx >= current.frames.length - 1) {
          stopTimer();
          return;
        }
        frameIdx += 1;
        drawFrame();
        if (frameIdx >= current.frames.length - 1) {
          stopTimer();
        }
      }, 950);
    });

    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', function () {
        if (document.hidden) stopTimer();
      });
    }
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('pagehide', stopTimer);
    }

    drawFrame();
    return stopTimer;
  }

  function main() {
    var bundle = parseBundle();
    if (!bundle) return;
    initInterfaceFilter();
    initSensitivityChart(bundle);
    initStoppingViz(bundle);
    initT4Inspector(bundle);
    var stopReplay = initT10Replay(bundle);
    initTabs(function (activePanelId) {
      if (activePanelId !== 'panel-p3' && typeof stopReplay === 'function') {
        stopReplay();
      }
    });
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', main);
    } else {
      main();
    }
  }
})();
"""

SCRIPT_BODY = "\n" + SCRIPT + "\n"
SCRIPT_CSP_HASH = base64.b64encode(hashlib.sha256(SCRIPT_BODY.encode("utf-8")).digest()).decode("ascii")
CSP_POLICY = (
    "default-src 'none'; "
    "img-src 'self' data:; "
    "style-src 'unsafe-inline'; "
    f"script-src 'sha256-{SCRIPT_CSP_HASH}'; "
    "base-uri 'none'; "
    "form-action 'none'"
)


def _href(root_relative: str, resolved_root: Path, base: Path) -> str:
    return docs_href(root_relative, resolved_root, base)


def render_engineering_html(
    bundle: dict[str, object],
    root: str | Path | None = None,
    out: str | Path | None = None,
) -> str:
    """Render the complete standalone offline interactive HTML visualization."""
    resolved_root = discover_root(root)
    if out is None:
        base = (resolved_root / HTML_REL).parent.resolve()
    else:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = resolved_root / out_path
        base = out_path.parent.resolve()

    p1 = bundle["pillar_1"]
    p2 = bundle["pillar_2"]
    p3 = bundle["pillar_3"]
    ia = p1["interface_coverage_audit"]
    di = p1["oce_design_inputs"]
    c_sum = p1["contradiction_summary"]
    pin_check = p1["corpus_pin_verification"]
    stopping = p2["fleet_stopping_and_safe_state"]
    t4 = p2["t4_fault_injection_suite"]
    geom = p3["geometry"]

    # Dynamic headline KPI counts & CSS classes
    unmapped_count = int(ia["unmapped_count"])
    oce_if_count = int(ia["oce_interface_count"])
    c_failed = int(c_sum["failed"])
    c_total = int(c_sum["total"])
    tbd_count = int(di["status_counts"]["TBD"])
    param_count = int(di["parameter_count"])
    t4_passed = sum(1 for sc in t4["scenarios"] if sc.get("fail_closed_verified"))
    t4_total = int(t4["scenario_count"])
    p3_passed = sum(1 for sc in p3["scenarios"] if sc.get("pass"))
    p3_total = int(p3["scenario_count"])
    gates_signed = int(bundle["gates_signed"])
    gates_total = int(bundle["gates_total"])
    gates_unsigned = int(bundle.get("gates_unsigned", max(0, gates_total - gates_signed)))
    if gates_signed:
        gate_banner_html = (
            f"{_esc(gates_signed)} of {_esc(gates_total)} ACMS gates signed; "
            f"{_esc(gates_unsigned)} <strong>unsigned</strong>."
        )
    else:
        gate_banner_html = (
            f"All {_esc(gates_total)} ACMS gates are <strong>unsigned</strong> "
            f"({_esc(gates_signed)} / {_esc(gates_total)} signed)."
        )

    # Static fallback summary for Section 1.3 (TBD parametric sweeps)
    sens = p1["tbd_parametric_sensitivity"]
    sens_brk = sens["braking_deceleration_sweep"]
    sens_stab = sens["downhill_tipping_stability_sweep"]
    sens_hyd = sens["hydraulic_pressure_flow_sweep"]
    sens_thm = sens["thermal_endurance_sweep"]
    brk_v_min = min(float(r["odd_speed_cap_15pct_mps"]) for r in sens_brk)
    brk_v_max = max(float(r["odd_speed_cap_15pct_mps"]) for r in sens_brk)
    stab_s_min = min(float(r["static_tipping_factor"]) for r in sens_stab)
    stab_s_max = max(float(r["static_tipping_factor"]) for r in sens_stab)
    stab_d_min = min(float(r["dynamic_braking_tipping_factor_at_3mps2"]) for r in sens_stab)
    stab_d_max = max(float(r["dynamic_braking_tipping_factor_at_3mps2"]) for r in sens_stab)
    hyd_f_min = min(float(r["max_flow_lpm"]) for r in sens_hyd)
    hyd_f_max = max(float(r["max_flow_lpm"]) for r in sens_hyd)
    thm_h_min = min(float(r["estimated_runtime_h"]) for r in sens_thm)
    thm_h_max = max(float(r["estimated_runtime_h"]) for r in sens_thm)
    sens_th = sens["thresholds"]
    t4_max_mps = float(sens_th["t4_max_speed_mps"])
    ctl_manual_mps = float(sens_th["ctl01_manual_speed_mps"])
    static_min_sf = float(sens_th["static_tipping_min_sf"])
    iso_ctl_sf = float(sens_th["iso_ctl_35pct_sf"])
    thm_block_h = float(sens_th["thermal_block_h"])
    thm_target_h = float(sens_th["thermal_target_h"])
    sens_summary_rows_html = (
        "<tr>"
        '<th scope="row">DI-BRK-001 (TBD)</th>'
        f"<td>Braking decel {sens_brk[0]['brake_decel_mps2']} - {sens_brk[-1]['brake_decel_mps2']} m/s^2 (15% grade, 100 ms)</td>"
        f'<td class="mono">ODD v_max: {brk_v_min:.2f} - {brk_v_max:.2f} m/s</td>'
        f"<td>{t4_max_mps:.2f} m/s T4 ceiling; {ctl_manual_mps:.2f} m/s CTL-01 manual target</td>"
        "</tr>"
        "<tr>"
        '<th scope="row">DI-STR-001 / DI-ROC-001 (TBD)</th>'
        f"<td>27-case 15% downhill stability sweep (L, z_cg, overhang d)</td>"
        f'<td class="mono">Static SF: {stab_s_min:.2f}x - {stab_s_max:.2f}x; Dyn @ 3 m/s^2: {stab_d_min:.2f}x - {stab_d_max:.2f}x</td>'
        f"<td>&gt;= {static_min_sf:.2f}x min static; &gt;= {iso_ctl_sf:.2f}x ISO CTL 35%</td>"
        "</tr>"
        "<tr>"
        '<th scope="row">DI-HYD-002 (TBD)</th>'
        f"<td>Relief pressure {sens_hyd[0]['relief_pressure_mpa']} - {sens_hyd[-1]['relief_pressure_mpa']} MPa @ 10 kW</td>"
        f'<td class="mono">Max flow: {hyd_f_min:.2f} - {hyd_f_max:.2f} L/min</td>'
        "<td>No auxiliary hydraulic circuit (DI-HYD-001)</td>"
        "</tr>"
        "<tr>"
        '<th scope="row">DI-THM-001 (TBD)</th>'
        f"<td>Duty {int(round(float(sens_thm[0]['duty_fraction_of_40kw']) * 100))}% - {int(round(float(sens_thm[-1]['duty_fraction_of_40kw']) * 100))}% of 40 kW on 30 kWh pack</td>"
        f'<td class="mono">Runtime: {thm_h_min:.2f} - {thm_h_max:.2f} h/charge</td>'
        f"<td>{thm_block_h:.1f} h block min; {thm_target_h:.1f} h target per charge</td>"
        "</tr>"
    )

    unmapped_cls = "bad" if unmapped_count > 0 else "ok"
    contra_cls = "bad" if c_failed > 0 else "ok"
    tbd_cls = "warn" if tbd_count > 0 else "ok"
    t4_cls = "ok" if t4_total > 0 and t4_passed == t4_total else "bad"
    p3_cls = "ok" if p3_total > 0 and p3_passed == p3_total else "bad"
    verdict_cls = "ok" if gates_signed == gates_total and str(bundle["verdict"]) != VERDICT else "bad"

    # Corpus pin verification status
    pins_matched = int(pin_check["matched_pins"])
    pins_total = int(pin_check["total_pins"])
    pins_all_ok = bool(pin_check["all_matched"])
    missing_clauses = [str(x) for x in pin_check.get("missing_clauses", [])]
    pin_pill = (
        f'<span class="pill pill-ok">{_esc(pins_matched)}/{_esc(pins_total)} matched</span>'
        if pins_all_ok and not missing_clauses
        else f'<span class="pill pill-fail">{_esc(pins_matched)}/{_esc(pins_total)} DRIFT</span>'
    )
    missing_clauses_txt = (
        f' Missing clauses: <code>{_esc(", ".join(missing_clauses))}</code>.'
        if missing_clauses
        else ""
    )

    # Pillar 1: 22-row OCE IF-* coverage rows
    if_rows_html: list[str] = []
    for row in ia["coverage_matrix"]:
        mapped = bool(row["mapped_in_acms"])
        status = str(row.get("mapping_status", "mapped" if mapped else "unmapped"))
        if status == "mapped_defective":
            pill = '<span class="pill pill-warn">Mapped (defective)</span>'
        elif status == "mapped":
            pill = '<span class="pill pill-ok">Mapped</span>'
        else:
            pill = '<span class="pill pill-fail">Unmapped</span>'
        acms_ids = row.get("acms_interface_ids") or []
        acms_txt = ", ".join(str(x) for x in acms_ids) if acms_ids else "None"
        if_rows_html.append(
            f'<tr data-mapped="{"true" if mapped else "false"}">'
            f'<th scope="row">{_esc(row["id"])}</th>'
            f'<td>{_esc(row["domain"])}</td>'
            f'<td>{_esc(row["boundary"])}</td>'
            f'<td>{pill}</td>'
            f'<td class="mono">{_esc(acms_txt)}</td>'
            f'<td>{_esc(row["gap_note"])}</td>'
            f'</tr>'
        )

    # Pillar 1: 10 engineering contradictions rows
    contra_rows_html: list[str] = []
    for item in p1["contradictions"]:
        sev = str(item["severity"])
        pcls = "pill-crit" if sev == "CRITICAL" else ("pill-high" if sev == "HIGH" else "pill-info")
        checks_txt = "; ".join(
            f'{c["metric"]}: actual={c["actual"]}, limit={c["limit"]}, margin={c["margin"]} {c["unit"]}'
            for c in item["quantitative_checks"]
        )
        contra_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(item["id"])}</th>'
            f'<td><span class="pill {pcls}">{_esc(sev)}</span></td>'
            f'<td><strong>{_esc(item["title"])}</strong><br>{_esc(item["summary"])}</td>'
            f'<td class="mono">{_esc(checks_txt)}</td>'
            f'<td>{_esc(item["engineering_resolution"])}</td>'
            "</tr>"
        )

    # Pillar 1: ACMS-IF-030 defects list
    if030_defects_html = "".join(
        f"<li>{_esc(msg)}</li>" for msg in ia["acms_if_030_audit"]["defects"]
    )

    # Pillar 1: Collapsible OCE Design Inputs table (24 rows)
    di_rows_html: list[str] = []
    for param in di["parameters"]:
        st_lbl = str(param["status"])
        st_cls = "pill-warn" if st_lbl == "TBD" else ("pill-info" if st_lbl == "assumption" else "pill-ok")
        val_txt = "TBD (null)" if param["value"] is None else str(param["value"])
        unit_txt = "-" if param["unit"] is None else str(param["unit"])
        qual_txt = "-" if param["qualifier"] is None else str(param["qualifier"])
        di_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(param["id"])}</th>'
            f'<td>{_esc(param["name"])}</td>'
            f'<td class="mono">{_esc(val_txt)}</td>'
            f'<td class="mono">{_esc(unit_txt)}</td>'
            f'<td>{_esc(qual_txt)}</td>'
            f'<td><span class="pill {st_cls}">{_esc(st_lbl)}</span></td>'
            f'<td class="mono">{_esc(param["source"])}</td>'
            f'<td>{_esc(param["verification_required"])}</td>'
            "</tr>"
        )

    # Pillar 1: Collapsible Machine Compatibility table (24 rows)
    mc_rows_html: list[str] = []
    for mc in p1["machine_compatibility"]:
        dims = []
        if mc.get("length_m") is not None:
            dims.append(f'L={mc["length_m"]:.2f}m')
        if mc.get("width_m") is not None:
            dims.append(f'W={mc["width_m"]:.2f}m')
        if mc.get("height_m") is not None:
            dims.append(f'H={mc["height_m"]:.2f}m')
        if mc.get("diagonal_m") is not None:
            dims.append(f'diag={mc["diagonal_m"]:.3f}m')
        dims_txt = ", ".join(dims) if dims else "TBD / unspec"

        mp_bits = []
        if mc.get("mass_kg") is not None:
            mp_bits.append(f'{mc["mass_kg"]:g} kg')
        if mc.get("payload_kg") is not None:
            mp_bits.append(f'payload {mc["payload_kg"]:g} kg')
        mp_txt = "; ".join(mp_bits) if mp_bits else "TBD"

        spd_txt = "-" if mc.get("speed_mps") is None else f'{mc["speed_mps"]:.3f} m/s'
        margins = []
        for mk, ml in (
            ("door_clearance_margin_m", "door"),
            ("pinch_clearance_margin_m", "pinch"),
            ("primary_turn_margin_m", "turn"),
            ("ceiling_clearance_margin_m", "ceil"),
        ):
            if mc.get(mk) is not None:
                margins.append(f'{ml}={mc[mk]:+.3f}m')
        margins_txt = ", ".join(margins) if margins else "N/A"
        flags = mc.get("compatibility_flags") or []
        flags_txt = "; ".join(str(f) for f in flags) if flags else "None"
        mc_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(mc["id"])}</th>'
            f'<td>{_esc(mc["stage"])}</td>'
            f'<td>{_esc(mc["role"])}</td>'
            f'<td>{_esc(mc["epistemic_status"])}</td>'
            f'<td class="mono">{_esc(dims_txt)}</td>'
            f'<td class="mono">{_esc(mp_txt)}</td>'
            f'<td class="mono">{_esc(spd_txt)}</td>'
            f'<td class="mono">{_esc(margins_txt)}</td>'
            f'<td class="mono">{_esc(flags_txt)}</td>'
            "</tr>"
        )

    # Section 1.6: OCE-CTL-01 Analytical TBD Sizing Screens & 5 Tier A ACMS Hardware Packages
    tbd_sizing_rows_html: list[str] = []
    for item in bundle.get("ctl01_tbd_sizing", []):
        tbd_sizing_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(item["analysis_id"])}</th>'
            f'<td class="mono">{_esc(item["case"])}</td>'
            f'<td class="mono">{_esc(item["target_design_inputs"])}</td>'
            '<td><span class="pill pill-warn">TBD (UNRELEASED)</span></td>'
            f'<td>{_esc(item["architecture_summary"])}</td>'
            f'<td class="mono">{_esc(item["doc_rel"])}</td>'
            "</tr>"
        )
    if not tbd_sizing_rows_html:
        tbd_sizing_rows_html.append(
            '<tr><td colspan="6" class="mono">Optional synthetic TBD sizing inputs omitted in minimal scoped checkout.</td></tr>'
        )
    tier_a_pkg_rows_html: list[str] = []
    for pkg in bundle.get("tier_a_hardware_packages", []):
        contras = pkg.get("surfaced_contradictions") or []
        if contras:
            contra_html = f'<span class="pill pill-fail">{_esc(", ".join(contras))}</span>'
        elif pkg.get("screen_budget_exceeded"):
            contra_html = '<span class="pill pill-warn">Screen budget exceeded (R0)</span>'
        else:
            contra_html = '<span class="pill pill-info">No gallery clash (R0 unreviewed)</span>'
        tier_a_pkg_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(pkg["equipment_id"])}</th>'
            f'<td class="mono">{_esc(pkg["hardware_dir"])}</td>'
            f'<td class="mono">{_esc(pkg["concept_scad"])}</td>'
            f'<td class="mono">{_esc(pkg["bom_item_count"])} BOM / {_esc(pkg["interface_count"])} IF / {_esc(pkg["hazard_count"])} HZ / {_esc(pkg["safety_req_count"])} SR / {_esc(pkg["load_case_count"])} LC</td>'
            f'<td class="mono">{_esc(pkg["analysis_id"])}</td>'
            f'<td>{_esc(pkg["headline_metric"])}</td>'
            f'<td>{contra_html}</td>'
            "</tr>"
        )
    if not tier_a_pkg_rows_html:
        tier_a_pkg_rows_html.append(
            '<tr><td colspan="7" class="mono">Optional Tier A hardware packages omitted in minimal scoped checkout.</td></tr>'
        )

    # Pillar 2: Fleet stopping table (15% @ a=3.0 m/s^2 reference)
    stop_rows_html: list[str] = []
    for prof in stopping["fleet_profiles"]:
        d15 = prof["down15_a3_0"]
        in_t4 = '<span class="pill pill-ok">In T4</span>' if prof["in_t4_matrix"] else '<span class="pill pill-fail">Omitted</span>'
        if d15["passes_release_rule"]:
            if prof["id"] == "OCE-CTL-01-MANUAL":
                status_pill = '<span class="pill pill-warn">Pass (TBD ref)</span>'
            else:
                status_pill = '<span class="pill pill-ok">Pass</span>'
        else:
            status_pill = '<span class="pill pill-fail">Cap / Fail</span>'
        stop_dist_txt = "RUNAWAY" if d15["stopping_distance_m"] is None else f'{d15["stopping_distance_m"]:.3f} m'
        req_a_txt = "INF" if d15["required_brake_decel_mps2"] is None else f'{d15["required_brake_decel_mps2"]:.2f} m/s^2'
        req_mu_txt = "INF" if d15["required_friction_mu"] is None else f'{d15["required_friction_mu"]:.3f}'
        speed_txt = f"{float(prof['speed_mps']):.3f} m/s"
        odd_cap_txt = f"{float(d15['odd_speed_cap_mps']):.2f} m/s"
        stop_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(prof["id"])}</th>'
            f'<td>{_esc(prof["label"])}</td>'
            f'<td>{in_t4}</td>'
            f'<td class="mono">{_esc(speed_txt)}</td>'
            f'<td class="mono">{_esc(stop_dist_txt)}</td>'
            f'<td class="mono">{_esc(req_a_txt)} (mu={_esc(req_mu_txt)})</td>'
            f'<td class="mono">{_esc(odd_cap_txt)}</td>'
            f'<td>{status_pill}</td>'
            "</tr>"
        )

    # Pillar 2: Safe-state mechanics cards (readable titles)
    safe_cards_html: list[str] = []
    for mode in stopping["safe_state_mechanics"]["modes"]:
        ok_flag = bool(mode["safe_state_achieved"])
        badge = '<span class="pill pill-ok">Safe-state target</span>' if ok_flag else '<span class="pill pill-crit">Not a safe state</span>'
        raw_mode = str(mode["mode"])
        readable_title = _SAFE_MODE_TITLES.get(raw_mode, raw_mode.replace("_", " ").capitalize())
        safe_cards_html.append(
            '<div class="card">'
            f'<h4>{_esc(readable_title)} {badge}</h4>'
            f'<p>{_esc(mode["finding"])}</p>'
            "</div>"
        )

    # Pillar 2: T4 fault-injection rows + selector options
    t4_rows_html: list[str] = []
    t4_opts_html: list[str] = []
    for sc in t4["scenarios"]:
        t4_opts_html.append(f'<option value="{_esc(sc["id"])}">{_esc(sc["id"])}: {_esc(sc["title"])}</option>')
        fc_pill = '<span class="pill pill-ok">Fail-closed</span>' if sc["fail_closed_verified"] else '<span class="pill pill-crit">Fail</span>'
        t4_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(sc["id"])}</th>'
            f'<td>{_esc(sc["title"])}</td>'
            f'<td class="mono">{_esc(", ".join(sc["acms_refs"]))}</td>'
            f'<td class="mono">{_esc(", ".join(sc["oce_refs"]))}</td>'
            f'<td>{fc_pill}</td>'
            "</tr>"
        )

    # Pillar 3: T10 scenarios table + selector options
    t10_rows_html: list[str] = []
    t10_opts_html: list[str] = []
    for sc in p3["scenarios"]:
        t10_opts_html.append(f'<option value="{_esc(sc["id"])}">{_esc(sc["id"])}: {_esc(sc["title"])}</option>')
        inv = sc["invariants"]
        pass_pill = '<span class="pill pill-ok">Sim Pass</span>' if sc["pass"] else '<span class="pill pill-crit">Sim Fail</span>'
        metric_bits = []
        if "handover_latency_s" in sc:
            metric_bits.append(f'handover={sc["handover_latency_s"]} s (<=2 s)')
        if "dual_stop_latched" in sc:
            metric_bits.append(f'dual_SF0={sc["dual_stop_latched"]}')
        if "resolution_time_s" in sc:
            metric_bits.append(f'deadlock={sc["resolution_time_s"]} s (<=30 s)')
        if "recovery" in sc:
            r = sc["recovery"]
            metric_bits.append(
                f'stage={r["final_stage"]}, t={r["elapsed_s"]} s (<=600 s), '
                f'unprotected_entries={r["unprotected_human_entries"]}, blocked_unsafe={r["blocked_unsafe_entries"]}'
            )
        turn_txt = "0" if inv["zero_pinch_or_terminal_turns_ok"] else "VIOLATION"
        inv_txt = (
            f'obb_sep={inv["min_obb_edge_clearance_m"]} m; '
            f'wall_clear={inv["min_wall_clearance_mm"]} mm; '
            f'max_v={inv["max_implied_speed_mps"]} m/s; '
            f'contact={inv["max_contact_force_n"]} N; '
            f'pinch_turns={turn_txt}; '
            f'dual_hold={inv["dual_stop_hold_ok"]}; '
            f'violations={len(inv.get("violations", []))}'
        )
        t10_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(sc["id"])}</th>'
            f'<td>{_esc(sc["title"])}</td>'
            f'<td class="mono">{_esc("; ".join(metric_bits))}</td>'
            f'<td class="mono">{_esc(inv_txt)}</td>'
            f'<td>{pass_pill}</td>'
            "</tr>"
        )

    trimmed_bundle = _trim_bundle_for_html(bundle)
    first_t10_max = max(0, len(p3["scenarios"][0]["frames"]) - 1) if p3["scenarios"] else 0
    adr0002 = bundle.get("adr0002_alignment", {})
    adr_ok = bool(adr0002.get("all_clauses_aligned") or adr0002.get("all_clauses_present"))
    adr_failed_clauses = [
        f"{item.get('id', '?')}:{key}"
        for item in adr0002.get("clauses", [])
        if isinstance(item, dict)
        for key, val in item.items()
        if key != "id" and not val
    ]
    adr_pill = (
        '<span class="pill pill-ok">ADR-0002 verified</span>'
        if adr_ok
        else '<span class="pill pill-fail">ADR-0002 drift</span>'
    )
    adr_detail_html = (
        "(<code>DI-SAF-001</code> &amp; <code>DI-SOF-001</code> verified against "
        "<code>docs/decisions/ADR-0002-independent-safety-and-simulation.md</code>)"
        if adr_ok
        else f'(failed ADR-0002 clauses: <code>{_esc(", ".join(adr_failed_clauses) or "unverified")}</code>)'
    )
    mpg01_summary = bundle.get("mpg01_summary", {})
    mpg_avail = bool(mpg01_summary.get("available"))
    mpg_params = int(mpg01_summary.get("parameter_count", 0))
    mpg_sc = dict(mpg01_summary.get("status_counts", {}))
    mpg_if_count = int(mpg01_summary.get("interface_count", 0))
    mpg_sub_count = int(mpg01_summary.get("subsystem_count", 0))
    mpg_hz_count = int(mpg01_summary.get("hazard_count", 0))
    mpg_sr_count = int(mpg01_summary.get("safety_requirement_count", 0))
    mpg_lc_count = int(mpg01_summary.get("load_case_count", 0))

    catalog_summary = bundle.get("catalog_summary", {})
    catalog_avail = bool(catalog_summary.get("available"))
    catalog_count = int(catalog_summary.get("equipment_count", 0))
    catalog_apps = int(catalog_summary.get("applications_total", 0))
    catalog_parts = int(catalog_summary.get("shared_part_count", 0))
    catalog_shared = int(catalog_summary.get("interchangeable_parts_count", 0))
    catalog_tools = int(catalog_summary.get("tooling_count", 0))

    acms_cat_rows_html: list[str] = []
    for eq in catalog_summary.get("acms_equipment", []):
        dims = dict(eq.get("dimensions_m", {}))
        dim_txt = f'{float(dims.get("length_m", 0.0)):.2f} x {float(dims.get("width_m", 0.0)):.2f} x {float(dims.get("height_m", 0.0)):.2f} m'
        mass_txt = f'{float(eq.get("total_part_mass_kg", 0.0)):.1f} kg'
        share_txt = f'{int(eq.get("shared_part_count", 0))} shared / {int(eq.get("unique_part_count", 0))} unique'
        parts_txt = ", ".join(str(pid) for pid in eq.get("part_ids", []))
        acms_cat_rows_html.append(
            "<tr>"
            f'<th scope="row">{_esc(eq["equipment_id"])}</th>'
            f'<td>{_esc(eq["name"])}</td>'
            f'<td class="mono">{_esc(eq["category"])}</td>'
            f'<td><span class="pill pill-info">{_esc(eq["modeling_status"])} ({_esc(eq["readiness"])})</span></td>'
            f'<td class="mono">{_esc(dim_txt)}</td>'
            f'<td class="mono">{_esc(mass_txt)}</td>'
            f'<td class="mono">{_esc(share_txt)}</td>'
            f'<td class="mono">{_esc(parts_txt)}</td>'
            "</tr>"
        )
    if not acms_cat_rows_html:
        acms_cat_rows_html.append(
            '<tr><td colspan="8">Catalog database not present in this scoped checkout.</td></tr>'
        )
    mpg_status_line = (
        f'<code>hardware/mpg01/</code> wired: {_esc(mpg_params)} DI-MPG-* inputs '
        f'({_esc(mpg_sc.get("target", 0))} target, {_esc(mpg_sc.get("assumption", 0))} assumption, '
        f'{_esc(mpg_sc.get("TBD", 0))} TBD), {_esc(mpg_if_count)} IF-MPG-* interfaces, '
        f'{_esc(mpg_sub_count)} subsystems, {_esc(mpg_hz_count)} hazards, '
        f'{_esc(mpg_sr_count)} safety requirements, {_esc(mpg_lc_count)} load cases.'
        if mpg_avail
        else "<code>hardware/mpg01/</code> not present in this scoped checkout."
    )
    cat_status_line = (
        f'<code>hardware/catalog/equipment-database.json</code> wired: {_esc(catalog_count)} equipment types, '
        f'{_esc(catalog_apps)} applications, {_esc(catalog_parts)} shared parts '
        f'({_esc(catalog_shared)} multi-equipment), {_esc(catalog_tools)} shop tools.'
        if catalog_avail
        else "<code>hardware/catalog/equipment-database.json</code> not present in this scoped checkout."
    )

    index_href = _esc(_href("docs/index.html", resolved_root, base))
    supply_href = _esc(_href("docs/acms-supply-equipment.html", resolved_root, base))
    workcell_href = _esc(_href("docs/acms-workcell.html", resolved_root, base))
    companion_href = _esc(_href(COMPANION_DOC_REL, resolved_root, base))
    adr0002_href = _esc(_href("docs/decisions/ADR-0002-independent-safety-and-simulation.md", resolved_root, base))
    crosswalk_href = _esc(_href("docs/validation-and-release.md", resolved_root, base))
    autonomy_href = _esc(_href("docs/autonomy.md", resolved_root, base))
    terminology_href = _esc(_href("docs/terminology.md", resolved_root, base))
    status_href = _esc(_href("docs/engineering-status.md", resolved_root, base))
    refs_href = _esc(_href("docs/references.md", resolved_root, base))

    usable_clear_txt = f"{float(stopping['usable_clearance_m']):.2f}"
    detect_zone_txt = f"{float(stopping['detection_zone_m']):.2f}"
    margin_txt = f"{float(stopping['margin_m']):.2f}"
    m2_len_txt = f"{float(geom['m2_length_m']):.2f}"
    m2_wid_txt = f"{float(geom['m2_width_m']):.2f}"
    m2_diag_txt = f"{float(geom['m2_exact_diagonal_m']):.4f}"
    m2_round_diag_txt = f"{float(geom['m2_v1_rounded_diagonal_m']):.2f}"
    pinch_diag_margin_txt = f"{float(geom['pinch_diagonal_margin_exact_mm']):.1f}"
    pinch_w_txt = f"{float(geom['pinch_corridor_width_m']):.2f}"
    pinch_lat_txt = f"{float(geom['pinch_straight_lateral_margin_per_side_mm']):.0f}"
    primary_w_txt = f"{float(geom['primary_gallery_width_m']):.2f}"

    return f"""<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
<title>ACMS-01 &lt;-&gt; OCE-CTL-01 Engineering Simulation &amp; Verification</title>
<style>{STYLE}</style>
<noscript><style>[role="tabpanel"][hidden]{{display:block!important;content-visibility:visible!important;}}.tablist,.controls,.js-only-viz{{display:none!important;}}</style></noscript>
</head>
<body>
<a class="skip" href="#main-content">Skip to main content</a>
<div class="wrap">
<header class="mast">
  <p class="eyebrow">Open Construction Equipment | ACMS-01 &lt;-&gt; OCE-CTL-01 Engineering Studio - AI-Assisted Concept-Only Offline Simulation</p>
  <h1>Equipment Alignment, Safety Gate &amp; 1.35 m Pinch Coordination</h1>
  <p class="dek">
    AI-assisted, deterministic offline simulation grounded directly in live Open Construction Equipment
    files (<code>hardware/ctl01/</code>, <code>hardware/mpg01/</code>,
    <code>docs/decisions/ADR-0002-independent-safety-and-simulation.md</code>,
    <code>safety.py</code>, and <code>hardware/catalog/equipment-database.json</code> with {_esc(catalog_count)}
    equipment types, {_esc(catalog_apps)} applications, {_esc(catalog_parts)} shared parts, and
    {_esc(catalog_tools)} shop tools) and the ACMS-01 corpus under
    <code>projects/acms01/</code>. All numeric outputs remain <code>target</code>, <code>assumption</code>,
    <code>TBD</code>, or <code>simulated</code> (evidence grades C cited / D asserted only; agent-run analysis,
    not owner approval or physical test).
  </p>
  <nav class="meta-links" aria-label="Companion studios and docs">
    <a href="{index_href}">OCE Explorer Showroom (Studio 1)</a>
    <a href="{workcell_href}">ACMS-01 Workcell Studio (Studio 2)</a>
    <a href="{supply_href}">ACMS-01 Supply &amp; Equipment Studio (Studio 4)</a>
    <a href="{companion_href}">Companion Engineering Report</a>
    <a href="{adr0002_href}">OCE ADR-0002</a>
    <a href="{crosswalk_href}">Gate Crosswalk</a>
    <a href="{autonomy_href}">OCE Autonomy &amp; SF1</a>
    <a href="{terminology_href}">Terminology</a>
    <a href="{status_href}">Engineering Status</a>
    <a href="{refs_href}">References</a>
  </nav>
</header>

<main id="main-content">
  <div class="banner" role="note">
    <strong>Concept-only | AI-authored research simulation. Compliance Verdict: {_esc(bundle["verdict"])}.</strong>
    {gate_banner_html}
    <code>BUNKER-01</code> remains <strong>non-habitable</strong>. Live OCE boundary check: {adr_pill}
    {adr_detail_html}.
    Corpus pin check: {pin_pill}.{missing_clauses_txt}
    A green simulation is not physical validation or release authority.
  </div>

  <noscript>
    <p class="note">JavaScript is disabled. Interactive SVG charts and trace/replay controls are hidden; all audited tables, contradictions, stopping matrices, and T4/T10 verification summaries remain visible below.</p>
  </noscript>

  <section aria-label="Headline engineering metrics" class="kpi-strip">
    <div class="kpi"><span class="val {unmapped_cls}">{_esc(unmapped_count)} / {_esc(oce_if_count)}</span><span class="lbl">Unmapped OCE IF-* interfaces</span></div>
    <div class="kpi"><span class="val {contra_cls}">{_esc(c_failed)} / {_esc(c_total)}</span><span class="lbl">Verified engineering contradictions</span></div>
    <div class="kpi"><span class="val {tbd_cls}">{_esc(tbd_count)} / {_esc(param_count)}</span><span class="lbl">OCE design inputs still TBD</span></div>
    <div class="kpi"><span class="val {t4_cls}">{_esc(t4_passed)} / {_esc(t4_total)}</span><span class="lbl">T4 fault cases fail-closed (sim)</span></div>
    <div class="kpi"><span class="val {p3_cls}">{_esc(p3_passed)} / {_esc(p3_total)}</span><span class="lbl">T10 pinch/recovery cases (sim)</span></div>
    <div class="kpi"><span class="val {verdict_cls}">{_esc(bundle["verdict"])}</span><span class="lbl">Corpus verdict ({_esc(gates_signed)}/{_esc(gates_total)} gates)</span></div>
  </section>

  <div class="tablist" role="tablist" aria-label="Engineering pillars">
    <button type="button" role="tab" id="tab-p1" aria-controls="panel-p1" aria-selected="true" tabindex="0">1. OCE &lt;-&gt; ACMS Audit &amp; 10 Contradictions</button>
    <button type="button" role="tab" id="tab-p2" aria-controls="panel-p2" aria-selected="false" tabindex="-1">2. SF1/SF0 Gate, CY-23 &amp; T4 Stopping Physics</button>
    <button type="button" role="tab" id="tab-p3" aria-controls="panel-p3" aria-selected="false" tabindex="-1">3. P-1 T10 Pinch Coordination &amp; Recovery</button>
  </div>

  <!-- TAB 1: PILLAR 1 -->
  <div role="tabpanel" id="panel-p1" aria-labelledby="tab-p1">
    <div class="panel-body">
      <h2>Pillar 1 - OCE-CTL-01 &lt;-&gt; ACMS-01 Interface Audit &amp; 10 Contradictions</h2>
      <p>
        Direct runtime audit of <code>hardware/ctl01/design-inputs.json</code>
        ({_esc(di["status_counts"]["target"])} target, {_esc(di["status_counts"]["assumption"])} assumption,
        {_esc(di["status_counts"]["TBD"])} TBD) and <code>interface-control.md</code> ({_esc(ia["oce_interface_count"])}
        interfaces) against <code>projects/acms01/system/interface-register.csv</code> ({_esc(ia["acms_register_row_count"])} rows).
        Live corpus pin check: {pin_pill}.{missing_clauses_txt}
      </p>

      <div class="card">
        <h3>ACMS-IF-030 Scope &amp; Safety Defect ({_esc(ia["acms_if_030_audit"]["defect_count"])} findings)</h3>
        <ul>{if030_defects_html}</ul>
      </div>

      <h3>1.1 Full 22-Interface OCE &lt;-&gt; ACMS Coverage Matrix</h3>
      <div class="controls" aria-label="Interface filter controls">
        <span>Filter OCE IF-* rows:</span>
        <button type="button" data-if-filter="all" aria-pressed="true">All ({_esc(ia["oce_interface_count"])})</button>
        <button type="button" data-if-filter="unmapped" aria-pressed="false">Unmapped ({_esc(ia["unmapped_count"])})</button>
        <button type="button" data-if-filter="mapped" aria-pressed="false">Mapped ({_esc(ia["mapped_count"])})</button>
      </div>
      <p id="oce-if-count" class="mono" aria-live="polite">Showing {_esc(ia["oce_interface_count"])} of {_esc(ia["oce_interface_count"])} OCE IF-* rows (filter: all)</p>
      <div tabindex="0" role="region" aria-labelledby="cap-oce-if" class="table-wrapper">
        <table id="oce-if-table">
          <caption id="cap-oce-if">Live hardware/ctl01/interface-control.md IF-* boundaries mapped against projects/acms01/system/interface-register.csv</caption>
          <thead>
            <tr><th scope="col">OCE ID</th><th scope="col">Domain</th><th scope="col">Boundary</th><th scope="col">Coverage</th><th scope="col">ACMS Row</th><th scope="col">Gap / Audit Note</th></tr>
          </thead>
          <tbody>{"".join(if_rows_html)}</tbody>
        </table>
      </div>

      <h3>1.2 All 10 Programmatically Verified Internal Engineering Contradictions</h3>
      <div tabindex="0" role="region" aria-labelledby="cap-contradictions" class="table-wrapper">
        <table>
          <caption id="cap-contradictions">Quantitative cross-stage engineering contradictions (ENG-C01 through ENG-C10)</caption>
          <thead>
            <tr><th scope="col">ID</th><th scope="col">Severity</th><th scope="col">Contradiction &amp; Quantitative Summary</th><th scope="col">Verified Checks &amp; Margins</th><th scope="col">Candidate Resolution</th></tr>
          </thead>
          <tbody>{"".join(contra_rows_html)}</tbody>
        </table>
      </div>

      <h3>1.3 Parametric Sensitivity Over TBD OCE-CTL-01 Parameters</h3>
      <div class="controls">
        <label for="tbd-sweep-select">TBD parameter sweep:
          <select id="tbd-sweep-select">
            <option value="braking">DI-BRK-001 (TBD): Braking decel vs. 15% ODD speed cap</option>
            <option value="stability">DI-STR-001 / DI-ROC-001 (TBD): 15% downhill tipping factor (z_cg = 0.70 m)</option>
            <option value="stability-z085">DI-STR-001 / DI-ROC-001 (TBD): 15% downhill tipping factor (z_cg = 0.85 m)</option>
            <option value="hydraulic">DI-HYD-002 (TBD): 10 kW pump pressure vs. flow</option>
            <option value="thermal">DI-THM-001 (TBD): 30 kWh LFP duty cycle &amp; shift runtime</option>
          </select>
        </label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="tbd-sweep-svg" role="img" aria-label="Parametric sensitivity chart for TBD OCE parameters"></svg>
        <p id="tbd-sweep-note" class="mono" aria-live="polite"></p>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-tbd-sens" class="table-wrapper">
        <table>
          <caption id="cap-tbd-sens">Static parametric sensitivity ranges over TBD OCE-CTL-01 design inputs (simulated)</caption>
          <thead>
            <tr><th scope="col">TBD Input</th><th scope="col">Sweep Domain</th><th scope="col">Simulated Range</th><th scope="col">Reference Threshold</th></tr>
          </thead>
          <tbody>{sens_summary_rows_html}</tbody>
        </table>
      </div>

      <h3>1.4 Audited OCE Design Inputs &amp; Machine Compatibility Tables</h3>
      <details class="data-details">
        <summary>Inspect all {_esc(param_count)} OCE-CTL-01 Design Inputs ({_esc(di["status_counts"]["target"])} target, {_esc(di["status_counts"]["assumption"])} assumption, {_esc(tbd_count)} TBD)</summary>
        <div tabindex="0" role="region" aria-labelledby="cap-oce-di" class="table-wrapper">
          <table>
            <caption id="cap-oce-di">Live hardware/ctl01/design-inputs.json</caption>
            <thead>
              <tr><th scope="col">ID</th><th scope="col">Parameter</th><th scope="col">Value</th><th scope="col">Unit</th><th scope="col">Qualifier</th><th scope="col">Status</th><th scope="col">Source</th><th scope="col">Verification Required</th></tr>
            </thead>
            <tbody>{"".join(di_rows_html)}</tbody>
          </table>
        </div>
      </details>

      <details class="data-details">
        <summary>Inspect all {_esc(len(p1["machine_compatibility"]))} ACMS &amp; OCE Machine Compatibility Evaluations</summary>
        <div tabindex="0" role="region" aria-labelledby="cap-machine-compat" class="table-wrapper">
          <table>
            <caption id="cap-machine-compat">Machine compatibility against service door (1.20 m), pinch (1.35 m), turn node (1.80 m), and ceiling (2.10 m)</caption>
            <thead>
              <tr><th scope="col">ID</th><th scope="col">Stage</th><th scope="col">Role</th><th scope="col">Epistemic Status</th><th scope="col">Dimensions</th><th scope="col">Mass / Payload</th><th scope="col">Speed</th><th scope="col">Clearance Margins</th><th scope="col">Compatibility Flags</th></tr>
            </thead>
            <tbody>{"".join(mc_rows_html)}</tbody>
          </table>
        </div>
      </details>

      <h3>1.5 Live OCE-MPG-01 &amp; 19-Machine Catalog Hardware Integration</h3>
      <div class="card">
        <p>{mpg_status_line}</p>
        <p>{cat_status_line}</p>
      </div>
      <details class="data-details">
        <summary>Inspect Tier A ACMS Concept Machines Wired into hardware/catalog/equipment-database.json ({_esc(len(catalog_summary.get("acms_equipment", [])))} ACMS / {_esc(catalog_count)} total)</summary>
        <div tabindex="0" role="region" aria-labelledby="cap-acms-cat" class="table-wrapper">
          <table>
            <caption id="cap-acms-cat">Live Tier A ACMS concept machines in hardware/catalog/equipment-database.json</caption>
            <thead>
              <tr><th scope="col">Equipment ID</th><th scope="col">Name</th><th scope="col">Category</th><th scope="col">Status</th><th scope="col">Dimensions</th><th scope="col">BOM Mass</th><th scope="col">Reuse</th><th scope="col">Shared Part SKUs</th></tr>
            </thead>
            <tbody>{"".join(acms_cat_rows_html)}</tbody>
          </table>
        </div>
      </details>

      <h3>1.6 OCE-CTL-01 Analytical TBD Sizing Screens &amp; 5 Tier A ACMS Hardware Packages</h3>
      <p>
        All <code>{_esc(di["status_counts"].get("TBD", 0))}</code> physical-release rows in <code>hardware/ctl01/design-inputs.json</code> remain <code>TBD</code>
        per Phase 0 governance; the four deterministic SI sizing screens below (<code>oce analyze --case brk001|str001|hyd002|thm001</code>)
        provide <code>AGENT_AUTHORED_UNREVIEWED</code> analytical candidates for 6 of those rows
        (<code>DI-BRK-001</code>, <code>DI-STR-001</code>, <code>DI-FST-001</code> [grades only; WPS/torques TBD],
        <code>DI-HYD-002</code>, <code>DI-HYD-003</code>, <code>DI-THM-001</code>), while
        <code>DI-STR-002</code>, <code>DI-ENV-001</code>, <code>DI-MFG-001</code>, and <code>DI-SRV-001</code> remain standards/test-gated.
        All five Tier A ACMS concept machines have complete 12-file <code>hardware/acms-*/</code> packages, parametric OpenSCAD CAD, and <code>oce acms-hardware</code> SI analyzers.
      </p>
      <div tabindex="0" role="region" aria-labelledby="cap-ctl01-tbd-sizing" class="table-wrapper">
        <table>
          <caption id="cap-ctl01-tbd-sizing">OCE-CTL-01 analytical TBD sizing screens (physical release rows remain TBD)</caption>
          <thead>
            <tr><th scope="col">Analysis ID</th><th scope="col">CLI Case</th><th scope="col">Target DI</th><th scope="col">Release Status</th><th scope="col">Proposed Unreviewed Candidate Summary</th><th scope="col">Spec Doc</th></tr>
          </thead>
          <tbody>{"".join(tbd_sizing_rows_html)}</tbody>
        </table>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-tier-a-hw" class="table-wrapper">
        <table>
          <caption id="cap-tier-a-hw">Live 12-file Tier A ACMS hardware packages under hardware/acms-*/ (R0 concept CAD + SI analyzers)</caption>
          <thead>
            <tr><th scope="col">Equipment ID</th><th scope="col">Package Dir</th><th scope="col">Parametric OpenSCAD</th><th scope="col">Registers</th><th scope="col">Analysis</th><th scope="col">SI Headline Readout</th><th scope="col">Surfaced Clashes</th></tr>
          </thead>
          <tbody>{"".join(tier_a_pkg_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- TAB 2: PILLAR 2 -->
  <div role="tabpanel" id="panel-p2" aria-labelledby="tab-p2" hidden="until-found">
    <div class="panel-body">
      <h2>Pillar 2 - OCE Safety Gate (SF1/SF0), Signed Envelopes &amp; Downhill Stopping Physics</h2>
      <p>
        Exact 4-state (<code>disabled</code>, <code>armed</code>, <code>stopped</code>, <code>fault</code>) /
        17-reason-code supervisory gate contract from <code>docs/autonomy.md</code>,
        controller-side signed command verification (<code>ACMS-IF-016</code> / <code>CY-17</code> / <code>CY-23</code>),
        and downhill stopping physics <code>d_stop = v*t_resp + v^2 / (2*(a_brake - g*sin(theta)))</code>
        against the <code>{_esc(usable_clear_txt)} m</code> usable clearance rule
        (<code>{_esc(detect_zone_txt)} m</code> zone minus
        <code>{_esc(margin_txt)} m</code> margin).
      </p>

      <h3>2.1 Interactive Fleet Downhill Stopping-Distance &amp; ODD Speed-Cap Explorer</h3>
      <div class="controls">
        <label for="slider-decel">a_brake (m/s^2): <input id="slider-decel" type="range" min="1.0" max="4.5" step="0.1" value="3.0"><output id="out-decel" for="slider-decel">3.0 m/s^2</output></label>
        <label for="slider-grade">Downhill grade (%): <input id="slider-grade" type="range" min="0" max="15" step="1" value="15"><output id="out-grade" for="slider-grade">15%</output></label>
        <label for="slider-resp">Response (ms): <input id="slider-resp" type="range" min="50" max="150" step="10" value="100"><output id="out-resp" for="slider-resp">100 ms</output></label>
      </div>
      <div class="viz-box js-only-viz">
        <p id="stopping-readout" class="mono" aria-live="polite"></p>
        <svg id="stopping-svg" role="img" aria-label="Fleet stopping distance chart against usable clearance"></svg>
      </div>

      <div tabindex="0" role="region" aria-labelledby="cap-stopping" class="table-wrapper">
        <table>
          <caption id="cap-stopping">Baseline fleet stopping evaluation at 15% downhill grade, a_brake = 3.0 m/s^2 (TBD ref), t_resp = 100 ms</caption>
          <thead>
            <tr><th scope="col">ID</th><th scope="col">Vehicle / Profile</th><th scope="col">T4 Coverage</th><th scope="col">Speed</th><th scope="col">Stop Dist (15%)</th><th scope="col">Req Decel / mu</th><th scope="col">ODD v_max</th><th scope="col">Status</th></tr>
          </thead>
          <tbody>{"".join(stop_rows_html)}</tbody>
        </table>
      </div>

      <h3>2.2 Safe-State Mechanics (Torque-Off vs. Independent Protective Braking &amp; Load Hold)</h3>
      <div class="grid-2">{"".join(safe_cards_html)}</div>

      <h3>2.3 Deterministic P-1 T4 Fault-Injection Suite ({_esc(t4_total)} Scenarios)</h3>
      <div class="controls">
        <label for="t4-scenario-select">Inspect T4 trace:
          <select id="t4-scenario-select">{"".join(t4_opts_html)}</select>
        </label>
      </div>
      <div id="t4-trace-detail" class="viz-box js-only-viz" aria-live="polite"></div>
      <div tabindex="0" role="region" aria-labelledby="cap-t4" class="table-wrapper">
        <table>
          <caption id="cap-t4">Deterministic P-1 T4 machine-level and compromised-planner fault-injection results (simulated)</caption>
          <thead>
            <tr><th scope="col">ID</th><th scope="col">Fault Scenario</th><th scope="col">ACMS Refs</th><th scope="col">OCE Refs</th><th scope="col">Verdict</th></tr>
          </thead>
          <tbody>{"".join(t4_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- TAB 3: PILLAR 3 -->
  <div role="tabpanel" id="panel-p3" aria-labelledby="tab-p3" hidden="until-found">
    <div class="panel-body">
      <h2>Pillar 3 - P-1 T10 Two-Machine Coordination &amp; 1.35 m Pinch Recovery Replay</h2>
      <p>
        Normative gallery geometry from <code>projects/acms01/system/architecture-v1.md</code> s6/s9:
        <code>M2</code> footprint <code>{_esc(m2_len_txt)} x {_esc(m2_wid_txt)} m</code>
        (exact diagonal <code>{_esc(m2_diag_txt)} m</code> vs. rounded <code>{_esc(m2_round_diag_txt)} m</code>,
        leaving <code>{_esc(pinch_diag_margin_txt)} mm</code> exact diagonal clearance in the
        <code>{_esc(pinch_w_txt)} m</code> pinch and <code>{_esc(pinch_lat_txt)} mm/side</code>
        straight travel). Turns are strictly permitted only at <code>&gt;= {_esc(primary_w_txt)} m</code> turn nodes.
      </p>

      <h3>3.1 Interactive 2D Metric Plan-View Replay (True-Scale M2 Footprints)</h3>
      <div class="controls">
        <label for="t10-scenario-select">Scenario:
          <select id="t10-scenario-select">{"".join(t10_opts_html)}</select>
        </label>
        <button type="button" id="t10-prev" disabled>Prev</button>
        <button type="button" id="t10-play" aria-pressed="false">Play</button>
        <button type="button" id="t10-next">Next</button>
        <label for="t10-frame-slider">Frame: <input id="t10-frame-slider" type="range" min="0" max="{_esc(first_t10_max)}" value="0"><output id="t10-frame-output" for="t10-frame-slider">1/{_esc(first_t10_max + 1)}</output></label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="t10-svg" role="img" aria-label="True-scale 2D plan view of P-1 T10 gallery, 1.35 m pinch corridor, and two M2 crawlers"></svg>
        <p id="t10-hud" class="mono" aria-live="polite"></p>
      </div>

      <div tabindex="0" role="region" aria-labelledby="cap-t10" class="table-wrapper">
        <table>
          <caption id="cap-t10">P-1 T10 two-machine coordination, lease/stop-latch, deadlock (&lt;=30 s), and recovery (&lt;=10 min) results (simulated)</caption>
          <thead>
            <tr><th scope="col">ID</th><th scope="col">Scenario</th><th scope="col">Timing &amp; Recovery Metrics</th><th scope="col">Geometric &amp; Contact Invariants</th><th scope="col">Sim Status</th></tr>
          </thead>
          <tbody>{"".join(t10_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </div>
</main>

<footer>
  Generated deterministically offline by <code>PYTHONPATH=src python3 -m open_construction_equipment acms-engineering</code>.
  License: CC-BY-SA-4.0 / Apache-2.0 / CERN-OHL-S-2.0 (repository files <code>LICENSE</code>, <code>NOTICE.md</code>, and <code>LICENSES/</code>).
  Live OCE inputs: <code>hardware/ctl01/</code>, <code>hardware/mpg01/</code>, <code>docs/decisions/ADR-0002-independent-safety-and-simulation.md</code>, and <code>hardware/catalog/equipment-database.json</code> ({_esc(catalog_count)} equipment types, {_esc(catalog_apps)} applications, {_esc(catalog_parts)} shared parts).
  Companion report: <a href="{companion_href}">acms-oce-engineering.md</a>.
  AI-assisted concept-only simulation (agent-run analysis, not owner approval or physical validation) - verdict remains <strong>{_esc(bundle["verdict"])}</strong>.
</footer>
</div>
<script type="application/json" id="oce-engineering-bundle">
{_safe_inline_json(trimmed_bundle)}
</script>
<script>{SCRIPT_BODY}</script>
</body>
</html>
"""


def engineering_html_path(root: str | Path | None = None, out: str | Path | None = None) -> Path:
    resolved = discover_root(root)
    if out is None:
        return resolved / HTML_REL
    raw_path = Path(out)
    return raw_path if raw_path.is_absolute() else resolved / raw_path


def write_engineering_html(
    root: str | Path | None = None,
    out: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> tuple[Path, int, dict[str, object]]:
    resolved = discover_root(root)
    out_path = engineering_html_path(resolved, out)
    raw_out = None if out is None else str(out)
    path_err = validate_html_out_path(
        out_path,
        root=resolved,
        raw_out=raw_out,
        confine_relative_to_root=out is not None and not Path(out).is_absolute(),
    )
    if path_err is not None:
        raise ValueError(path_err)
    data = build_engineering_bundle(resolved) if bundle is None else bundle
    rendered_text = render_engineering_html(data, root=resolved, out=out_path)
    if not rendered_text.isascii():
        raise ValueError("rendered acms-engineering HTML must be pure ASCII")
    payload = rendered_text.encode("ascii")
    written = atomic_write_bytes(out_path, payload, root=resolved, prefix=".oce-acms-eng-")
    return written, len(payload), data


def check_engineering_html(
    root: str | Path | None = None,
    out: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> tuple[bool, Path, str]:
    resolved = discover_root(root)
    out_path = engineering_html_path(resolved, out)
    raw_out = None if out is None else str(out)
    path_err = validate_html_out_path(
        out_path,
        root=resolved,
        raw_out=raw_out,
        confine_relative_to_root=out is not None and not Path(out).is_absolute(),
    )
    if path_err is not None:
        return False, out_path, path_err
    try:
        out_path.lstat()
    except FileNotFoundError:
        return False, out_path, f"missing HTML output: {out_path}"
    except OSError as exc:
        return False, out_path, f"cannot stat HTML output: {out_path}: {exc}"
    try:
        actual = out_path.read_bytes()
    except OSError as exc:
        return False, out_path, f"cannot read HTML output: {out_path}: {exc}"
    data = build_engineering_bundle(resolved) if bundle is None else bundle
    rendered_text = render_engineering_html(data, root=resolved, out=out_path)
    if not rendered_text.isascii():
        return False, out_path, "rendered acms-engineering HTML is not pure ASCII"
    rendered = rendered_text.encode("ascii")
    if actual != rendered:
        return False, out_path, html_mismatch_detail(out_path, actual, rendered)
    return True, out_path, f"html output is byte-identical: {out_path}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run OCE-CTL-01 <-> ACMS-01 engineering verification & offline HTML generator.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Exit codes:\n"
            "  0  Success (or --check/--check-html byte-identical)\n"
            "  1  --check/--check-html missing or byte mismatch\n"
            "  2  Usage, corpus config, or output path validation error\n\n"
            "Examples:\n"
            "  PYTHONPATH=src python3 -m open_construction_equipment acms-engineering\n"
            "  PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --check\n"
            "  PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --json"
        ),
    )
    parser.add_argument("--root", default=None, help="Optional corpus root path.")
    parser.add_argument("--json", action="store_true", help="Print canonical JSON engineering bundle.")
    parser.add_argument("--write-html", action="store_true", help="Write docs/acms-engineering.html.")
    parser.add_argument(
        "--check-html",
        "--check",
        dest="check_html",
        action="store_true",
        help="Verify docs/acms-engineering.html byte identity.",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Override HTML output path (requires --write-html or --check-html).",
    )
    args = parser.parse_args(argv)

    if args.out is not None and not (args.write_html or args.check_html):
        print("ERROR: --out requires --write-html or --check-html", file=sys.stderr)
        return 2

    try:
        root = discover_root(args.root)
        if args.out is not None:
            raw_path = Path(args.out)
            out_path = raw_path if raw_path.is_absolute() else Path.cwd() / raw_path
        else:
            out_path = root / HTML_REL

        if args.write_html or args.check_html:
            path_err = validate_html_out_path(out_path, root=root)
            if path_err is not None:
                print(f"ERROR: {path_err}", file=sys.stderr)
                return 2
        if args.check_html and not args.write_html:
            try:
                out_path.lstat()
            except FileNotFoundError:
                print(
                    f"ERROR: missing HTML output: {out_path}\n"
                    "Regenerate with: PYTHONPATH=src python3 -m open_construction_equipment acms-engineering",
                    file=sys.stderr,
                )
                return 1

        bundle = build_engineering_bundle(root)
        p1 = bundle["pillar_1"]
        pin_check = p1["corpus_pin_verification"]
        if not pin_check["all_matched"] or pin_check.get("missing_clauses"):
            print(
                "WARNING: corpus pin verification drift "
                f"({pin_check['matched_pins']}/{pin_check['total_pins']}); "
                f"missing_clauses={pin_check.get('missing_clauses', [])}",
                file=sys.stderr,
            )
        adr_check = bundle.get("adr0002_alignment", {})
        if not adr_check.get("all_clauses_aligned"):
            print("WARNING: ADR-0002 clause alignment drift detected", file=sys.stderr)

        rendered: bytes | None = None
        if args.write_html or args.check_html:
            rendered_text = render_engineering_html(bundle, root=root, out=out_path)
            if not rendered_text.isascii():
                raise ValueError("rendered acms-engineering HTML must be pure ASCII")
            rendered = rendered_text.encode("ascii")

        if args.write_html:
            assert rendered is not None
            out_path = atomic_write_bytes(out_path, rendered, root=root, prefix=".oce-acms-eng-")
            if not args.json:
                print(f"wrote {len(rendered)} bytes to {out_path}")

        if args.check_html:
            assert rendered is not None
            actual = out_path.read_bytes()
            if actual != rendered:
                print(
                    f"ERROR: {html_mismatch_detail(out_path, actual, rendered)}.\n"
                    "Regenerate with: PYTHONPATH=src python3 -m open_construction_equipment acms-engineering",
                    file=sys.stderr,
                )
                return 1
            if not args.json:
                print(f"html output is byte-identical: {out_path}")

        if args.json:
            sys.stdout.write(bundle_to_json(bundle))

        if not (args.json or args.write_html or args.check_html):
            p2 = bundle["pillar_2"]
            p3 = bundle["pillar_3"]
            t4_suite = p2["t4_fault_injection_suite"]
            t4_passed = sum(1 for sc in t4_suite["scenarios"] if sc.get("fail_closed_verified"))
            t10_passed = sum(1 for sc in p3["scenarios"] if sc.get("pass"))
            print(f"verdict: {bundle['verdict']} ({bundle['gates_signed']}/{bundle['gates_total']} gates signed)")
            print(
                "pillar 1: OCE IF-* mapped="
                f"{p1['interface_coverage_audit']['mapped_count']}/"
                f"{p1['interface_coverage_audit']['oce_interface_count']} "
                f"({p1['interface_coverage_audit']['unmapped_count']} unmapped); "
                f"contradictions={p1['contradiction_summary']['failed']}/{p1['contradiction_summary']['total']}; "
                f"corpus_pins={pin_check['matched_pins']}/{pin_check['total_pins']}"
            )
            print(
                "pillar 2: SF1 states="
                f"{p2['sf1_contract']['state_count']}, reasons={p2['sf1_contract']['reason_code_count']}; "
                f"T4 fault scenarios fail-closed={t4_suite['all_fail_closed']} "
                f"({t4_passed}/{t4_suite['scenario_count']} scenarios)"
            )
            print(
                "pillar 3: T10 scenarios passed="
                f"{p3['all_scenarios_passed']} ({t10_passed}/{p3['scenario_count']} scenarios); "
                f"M2 exact diagonal={p3['geometry']['m2_exact_diagonal_m']:.4f} m"
            )
    except (ConfigError, CorpusError, OSError, ValueError, OverflowError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
