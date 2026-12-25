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

import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import tomllib
from typing import Any
import xml.etree.ElementTree as ET

from .acms_alignment import run_pillar1_analysis
from .acms_corpus import load_gates, load_interfaces, load_matrix
from .acms_hardware import ACMS_HARDWARE_PACKAGES
from .acms_v2_physics import ACMS_V2_HARDWARE_PACKAGES, ACMS_V2_RIG_BENCH_PACKAGES
from .acms_io import check_anchored_parent_symlinks
from .acms_supply_equipment import build_supply_equipment_bundle
from .ctl01_tbd_sizing import CTL01_TBD_CASE_SPECS, run_all_ctl01_tbd_sizing_cases
from .bunker import (
    load_bunker_input,
    load_bunker_registers,
    load_bunker_site,
    plan_bunker,
)
from .config import ConfigError, load_json
from .economics import compare_pathways, economics_result_json, load_economics_input
from .equipment_catalog import (
    CATALOG_DATABASE_REL,
    SHOWROOM_ARTIFACT_FILENAMES,
    build_equipment_catalog_report,
    load_equipment_database,
)
from .mpg_mechanics import (
    MPG_INPUT_REL,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)
from .mpg_detail import (
    MPG_DRAWING_FILES,
    calculate_mpg_detail,
    render_mpg_drawings,
)
from .mpg_bench import (
    MPG_BENCH_DRAWING_FILE,
    MPG_BENCH_RECORDS_REL,
    calculate_mpg_bench,
    governing_chain_life,
    load_mpg_bench_records,
    render_mpg_bench_drawing,
)
from .mpg_electrical import (
    MPG_ELECTRICAL_DRAWING_FILE,
    MPG_ELECTRICAL_INPUT_REL,
    calculate_mpg_electrical,
    load_mpg_electrical_input,
    render_mpg_electrical_drawing,
)
from .mpg_frame import (
    MPG_FRAME_DRAWING_FILE,
    calculate_mpg_frame,
    render_mpg_frame_drawing,
)
from .mpg_lift_sync import (
    MPG_LIFT_SYNC_DRAWING_FILE,
    calculate_mpg_lift_sync,
    render_mpg_lift_sync_drawing,
)
from .mpg_safety_case import (
    MPG_SAFETY_CASE_DRAWING_FILE,
    calculate_mpg_safety_case,
    render_mpg_safety_case_drawing,
)
from .mpg_foundation import (
    MPG_FOUNDATION_DRAWING_FILE,
    calculate_mpg_foundation,
    render_mpg_foundation_drawing,
)
from .mpg_erection_climate import (
    MPG_ERECTION_CLIMATE_DRAWING_FILE,
    calculate_mpg_erection_climate,
    render_mpg_erection_climate_drawing,
)
from .mpg_dynamics_fatigue import (
    MPG_DYNAMICS_FATIGUE_DRAWING_FILE,
    calculate_mpg_dynamics_fatigue,
    render_mpg_dynamics_fatigue_drawing,
)
from .mpg_hydraulics_acoustics import (
    MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE,
    calculate_mpg_hydraulics_acoustics,
    render_mpg_hydraulics_acoustics_drawing,
)
from .mpg_space_frame import (
    MPG_SPACE_FRAME_DRAWING_FILE,
    calculate_mpg_space_frame,
    render_mpg_space_frame_drawing,
)
from .mpg_dispatch_queue import (
    MPG_DISPATCH_QUEUE_DRAWING_FILE,
    calculate_mpg_dispatch_queue,
    render_mpg_dispatch_queue_drawing,
)
from .mpg_fire_corrosion_carbon import (
    MPG_FIRE_CORROSION_CARBON_DRAWING_FILE,
    calculate_mpg_fire_corrosion_carbon,
    render_mpg_fire_corrosion_carbon_drawing,
)
from .mpg_vehicle_ergonomics import (
    MPG_VEHICLE_ERGONOMICS_DRAWING_FILE,
    calculate_mpg_vehicle_ergonomics,
    render_mpg_vehicle_ergonomics_drawing,
)
from .mpg_power_blackout_ev import (
    MPG_POWER_BLACKOUT_EV_DRAWING_FILE,
    calculate_mpg_power_blackout_ev,
    render_mpg_power_blackout_ev_drawing,
)
from .mpg_interlock_v2 import (
    MPG_INTERLOCK_V2_DRAWING_FILE,
    calculate_mpg_interlock_v2,
    render_mpg_interlock_v2_drawing,
)
from .mpg_sim import (
    FaultKind,
    InterlockReason,
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    REASON_TRACE_MAP,
    load_mpg_sim_input,
    run_mpg_simulation,
)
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
EXPLORER_BUNDLE_SCHEMA_VERSION = "1.10.0"
PORTFOLIO_SUMMARY_SCHEMA_VERSION = "1.0.0"
SCHEMA_VERSION = EXPLORER_BUNDLE_SCHEMA_VERSION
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
    "hardware/mpg01/cad/mpg01_concept.scad",
    "hardware/mpg01/cad/parameters.scad",
    "hardware/mpg01/cad/subassemblies.scad",
    *(rel for spec in ACMS_HARDWARE_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    *(rel for spec in ACMS_V2_HARDWARE_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    *(rel for spec in ACMS_V2_RIG_BENCH_PACKAGES for rel in (spec.scad_concept_rel, spec.scad_params_rel)),
    "projects/bunker01/cad/bunker01_concept.scad",
    "projects/bunker01/cad/parameters.scad",
    "projects/acms01/BRIEF.md",
    "projects/acms01/cad/service-bay-section.scad",
    "projects/acms01/cad/room-assembly.scad",
    "hardware/catalog/equipment-database.json",
    "examples/analysis/synthetic-mpg001.json",
    "examples/analysis/synthetic-mpg005-electrical.json",
    "examples/mpg01/synthetic-dining-rush.json",
    "examples/mpg01/synthetic-tower-4l2b.json",
    "examples/mpg01/synthetic-bench-runs.json",
    "maintenance/mpg01/service-intervals.json",
    "manufacturing/mpg01/quality-control-plan.csv",
    "examples/fabrication-readiness/readiness.json",
)
_PINNED_REPO_ARTIFACTS = (
    "hardware/catalog/equipment-database.json",
    "examples/analysis/synthetic-mpg001.json",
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
    return hashlib.sha256(payload).hexdigest()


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

    eq_db = cache.get("equipment_database")
    if eq_db is None:
        eq_db = load_equipment_database(root / CATALOG_DATABASE_REL)
    eq_report = cache.get("equipment_catalog_report")
    if eq_report is None:
        eq_report = build_equipment_catalog_report(eq_db)
    mpg_mech = cache.get("mpg_mechanics")
    mpg_mech_model = cache.get("mpg_mechanics_model")
    if mpg_mech is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_mech = calculate_mpg_mechanics(mpg_mech_model)
    mpg_detail = cache.get("mpg_detail")
    if mpg_detail is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_detail = calculate_mpg_detail(mpg_mech_model)
    mpg_sim_runs = cache.get("mpg_sim_runs")
    if mpg_sim_runs is None:
        mpg_sim_runs = {}
        for skey, srel in (
            ("dining-rush", MPG_SIM_DINING_RUSH_REL),
            ("tower-4l2b", MPG_SIM_TOWER_4L2B_REL),
        ):
            smodel = load_mpg_sim_input(root / srel)
            mpg_sim_runs[skey] = (smodel, run_mpg_simulation(smodel))
    mpg01_sim_and_detail = cache.get("mpg01_sim_and_detail")
    if mpg01_sim_and_detail is None:
        mpg01_sim_and_detail = _build_mpg01_sim_and_detail(
            mpg_sim_runs=mpg_sim_runs,
            mpg_detail=mpg_detail,
        )
    mpg_bench = cache.get("mpg_bench")
    if mpg_bench is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        bench_records = load_mpg_bench_records(root / MPG_BENCH_RECORDS_REL)
        mpg_bench = calculate_mpg_bench(mpg_mech_model, bench_records)
    mpg_electrical = cache.get("mpg_electrical")
    if mpg_electrical is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_electrical = calculate_mpg_electrical(mpg_mech_model, elec_model)
    mpg01_lifecycle_and_safety = cache.get("mpg01_lifecycle_and_safety")
    if mpg01_lifecycle_and_safety is None:
        mpg01_lifecycle_and_safety = _build_mpg01_lifecycle_and_safety(
            root=root,
            mpg_bench=mpg_bench,
            mpg_electrical=mpg_electrical,
        )
    mpg_frame = cache.get("mpg_frame")
    if mpg_frame is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_frame = calculate_mpg_frame(
            mpg_mech_model,
            mpg_sim_runs["dining-rush"][0],
            mpg_sim_runs["tower-4l2b"][0],
        )
    mpg01_frame_and_recovery = cache.get("mpg01_frame_and_recovery")
    if mpg01_frame_and_recovery is None:
        mpg01_frame_and_recovery = _build_mpg01_frame_and_recovery(mpg_frame=mpg_frame)
    mpg_lift_sync = cache.get("mpg_lift_sync")
    if mpg_lift_sync is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_lift_sync = calculate_mpg_lift_sync(mpg_mech_model)
    mpg_safety_case = cache.get("mpg_safety_case")
    if mpg_safety_case is None:
        mpg_safety_case = calculate_mpg_safety_case(root)
    mpg_foundation = cache.get("mpg_foundation")
    if mpg_foundation is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_foundation = calculate_mpg_foundation(
            mpg_mech_model,
            mpg_sim_runs["dining-rush"][0],
            mpg_sim_runs["tower-4l2b"][0],
        )
    mpg01_sync_safety_foundation = cache.get("mpg01_sync_safety_foundation")
    if mpg01_sync_safety_foundation is None:
        mpg01_sync_safety_foundation = _build_mpg01_sync_safety_foundation(
            mpg_lift_sync=mpg_lift_sync,
            mpg_safety_case=mpg_safety_case,
            mpg_foundation=mpg_foundation,
        )
    mpg_erection_climate = cache.get("mpg_erection_climate")
    if mpg_erection_climate is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_erection_climate = calculate_mpg_erection_climate(mpg_mech_model)
    mpg_dynamics_fatigue = cache.get("mpg_dynamics_fatigue")
    if mpg_dynamics_fatigue is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_dynamics_fatigue = calculate_mpg_dynamics_fatigue(
            mpg_mech_model,
            mpg_sim_runs["dining-rush"][0],
            mpg_sim_runs["tower-4l2b"][0],
        )
    mpg01_climate_dynamics_fatigue = cache.get("mpg01_climate_dynamics_fatigue")
    if mpg01_climate_dynamics_fatigue is None:
        mpg01_climate_dynamics_fatigue = _build_mpg01_climate_dynamics_fatigue(
            mpg_erection_climate=mpg_erection_climate,
            mpg_dynamics_fatigue=mpg_dynamics_fatigue,
        )
    mpg_hydraulics_acoustics = cache.get("mpg_hydraulics_acoustics")
    if mpg_hydraulics_acoustics is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_hydraulics_acoustics = calculate_mpg_hydraulics_acoustics(
            mpg_mech_model,
            mechanics_result=mpg_mech,
            detail_result=mpg_detail,
        )
    mpg_space_frame = cache.get("mpg_space_frame")
    if mpg_space_frame is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_space_frame = calculate_mpg_space_frame(mpg_mech_model)
    mpg01_hydraulics_space_frame = cache.get("mpg01_hydraulics_space_frame")
    if mpg01_hydraulics_space_frame is None:
        mpg01_hydraulics_space_frame = _build_mpg01_hydraulics_space_frame(
            mpg_hydraulics_acoustics=mpg_hydraulics_acoustics,
            mpg_space_frame=mpg_space_frame,
        )
    mpg_dispatch_queue = cache.get("mpg_dispatch_queue")
    if mpg_dispatch_queue is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_dispatch_queue = calculate_mpg_dispatch_queue(
            mpg_mech_model,
            mechanics_result=mpg_mech,
        )
    mpg_fire_corrosion_carbon = cache.get("mpg_fire_corrosion_carbon")
    if mpg_fire_corrosion_carbon is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_fire_corrosion_carbon = calculate_mpg_fire_corrosion_carbon(
            mpg_mech_model,
            mechanics_result=mpg_mech,
            space_frame_result=mpg_space_frame,
        )
    mpg01_dispatch_fire_carbon = cache.get("mpg01_dispatch_fire_carbon")
    if mpg01_dispatch_fire_carbon is None:
        mpg01_dispatch_fire_carbon = _build_mpg01_dispatch_fire_carbon(
            mpg_dispatch_queue=mpg_dispatch_queue,
            mpg_fire_corrosion_carbon=mpg_fire_corrosion_carbon,
        )
    mpg_vehicle_ergonomics = cache.get("mpg_vehicle_ergonomics")
    if mpg_vehicle_ergonomics is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_vehicle_ergonomics = calculate_mpg_vehicle_ergonomics(
            mpg_mech_model,
            mechanics_result=mpg_mech,
        )
    mpg_power_blackout_ev = cache.get("mpg_power_blackout_ev")
    if mpg_power_blackout_ev is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_power_blackout_ev = calculate_mpg_power_blackout_ev(
            mpg_mech_model,
            mpg_elec_model,
            mechanics_result=mpg_mech,
            electrical_result=mpg_electrical,
        )
    mpg01_ergonomics_power_ev = cache.get("mpg01_ergonomics_power_ev")
    if mpg01_ergonomics_power_ev is None:
        mpg01_ergonomics_power_ev = _build_mpg01_ergonomics_power_ev(
            mpg_vehicle_ergonomics=mpg_vehicle_ergonomics,
            mpg_power_blackout_ev=mpg_power_blackout_ev,
        )
    mpg_interlock_v2 = cache.get("mpg_interlock_v2")
    if mpg_interlock_v2 is None:
        if mpg_mech_model is None:
            mpg_mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
        mpg_elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
        mpg_interlock_v2 = calculate_mpg_interlock_v2(
            mpg_mech_model,
            mpg_elec_model,
            mechanics_result=mpg_mech,
            electrical_result=mpg_electrical,
            lift_sync_result=mpg_lift_sync,
            erection_climate_result=mpg_erection_climate,
        )
    mpg01_interlock_v2 = cache.get("mpg01_interlock_v2")
    if mpg01_interlock_v2 is None:
        mpg01_interlock_v2 = _build_mpg01_interlock_v2(
            mpg_interlock_v2=mpg_interlock_v2,
        )
    acms01_summary = cache.get("acms01_summary")
    if acms01_summary is None:
        acms01_summary = _build_acms01_summary(
            root,
            equipment_database=eq_db,
            equipment_catalog_report=eq_report,
            bunker_fleet=bunker_registers.fleet,
            supply_bundle=cache.get("acms_supply_bundle"),
            ctl01_tbd_sizing=cache.get("ctl01_tbd_sizing"),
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
        "equipment_database": eq_db,
        "equipment_catalog_report": eq_report,
        "mpg_mechanics": mpg_mech,
        "mpg_detail": mpg_detail,
        "mpg_bench": mpg_bench,
        "mpg_electrical": mpg_electrical,
        "mpg_frame": mpg_frame,
        "mpg_lift_sync": mpg_lift_sync,
        "mpg_safety_case": mpg_safety_case,
        "mpg_foundation": mpg_foundation,
        "mpg_erection_climate": mpg_erection_climate,
        "mpg_dynamics_fatigue": mpg_dynamics_fatigue,
        "mpg_hydraulics_acoustics": mpg_hydraulics_acoustics,
        "mpg_space_frame": mpg_space_frame,
        "mpg_dispatch_queue": mpg_dispatch_queue,
        "mpg_fire_corrosion_carbon": mpg_fire_corrosion_carbon,
        "mpg_vehicle_ergonomics": mpg_vehicle_ergonomics,
        "mpg_power_blackout_ev": mpg_power_blackout_ev,
        "mpg_interlock_v2": mpg_interlock_v2,
        "mpg_sim_runs": mpg_sim_runs,
        "mpg01_sim_and_detail": mpg01_sim_and_detail,
        "mpg01_lifecycle_and_safety": mpg01_lifecycle_and_safety,
        "mpg01_frame_and_recovery": mpg01_frame_and_recovery,
        "mpg01_sync_safety_foundation": mpg01_sync_safety_foundation,
        "mpg01_climate_dynamics_fatigue": mpg01_climate_dynamics_fatigue,
        "mpg01_hydraulics_space_frame": mpg01_hydraulics_space_frame,
        "mpg01_dispatch_fire_carbon": mpg01_dispatch_fire_carbon,
        "mpg01_ergonomics_power_ev": mpg01_ergonomics_power_ev,
        "mpg01_interlock_v2": mpg01_interlock_v2,
        "acms01_summary": acms01_summary,
        "repo_metadata": cache.get("repo_metadata"),
    }


def _parse_mpg_svg_elements(svg_text: str) -> list[dict[str, Any]]:
    """Parse flat pure-ASCII SVG primitives from render_mpg_drawings(standalone=False) into strict JSON dicts."""

    allowed_tags = {"title", "rect", "line", "polyline", "polygon", "circle", "text"}
    allowed_attrs = {
        "x",
        "y",
        "width",
        "height",
        "rx",
        "cx",
        "cy",
        "r",
        "x1",
        "y1",
        "x2",
        "y2",
        "points",
        "fill",
        "stroke",
        "stroke-width",
        "stroke-dasharray",
        "font-size",
        "font-weight",
        "text-anchor",
    }
    root_el = ET.fromstring(svg_text)
    elements: list[dict[str, Any]] = []
    for child in root_el:
        tag = child.tag.split("}")[-1]
        if tag not in allowed_tags:
            raise ConfigError(f"unexpected SVG primitive tag in MPG-01 drawing: {tag}")
        attrs = []
        for k, v in sorted(child.attrib.items()):
            if k not in allowed_attrs:
                raise ConfigError(f"unexpected SVG attribute {k!r} on <{tag}> in MPG-01 drawing")
            attrs.append({"name": str(k), "value": str(v)})
        elements.append(
            {
                "tag": tag,
                "attrs": attrs,
                "text": (child.text or ""),
            }
        )
    return elements


def _build_mpg_puzzle_steps(scenario: Any, sim_res: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministically reconstruct compact step-by-step puzzle grid states from AN-MPG-002A simulation output."""

    cfg = scenario.config
    grid: list[list[str | None]] = [[None for _ in range(cfg.bays)] for _ in range(cfg.levels)]
    pallet_vehicles: dict[str, str | None] = {}
    for slot in scenario.initial_slots:
        grid[slot.level][slot.bay] = slot.pallet_id
        pallet_vehicles[slot.pallet_id] = slot.vehicle.vehicle_id if slot.vehicle is not None else None

    req_by_id = {req.request_id: req for req in scenario.requests}
    trace_pts = sim_res["thermalTrace"]

    def _thermal_at(t_val: float) -> tuple[float, float]:
        best_oil = float(trace_pts[0]["oilTemp_C"])
        best_hpu = float(trace_pts[0]["hpuPower_W"])
        for pt in trace_pts:
            if float(pt["time_s"]) <= t_val + 1e-6:
                best_oil = float(pt["oilTemp_C"])
                best_hpu = float(pt["hpuPower_W"])
            else:
                break
        return round(best_oil, 3), round(best_hpu, 2)

    def _snapshot() -> list[list[dict[str, str | None]]]:
        return [
            [
                {
                    "pallet_id": pid,
                    "vehicle_id": pallet_vehicles[pid] if pid is not None else None,
                }
                for pid in row
            ]
            for row in grid
        ]

    steps: list[dict[str, Any]] = [
        {
            "step_index": 0,
            "time_s": 0.0,
            "request_id": "INIT",
            "event_type": "INITIAL_STATE",
            "pallet_id": None,
            "active_lift_bay": None,
            "from_cell": None,
            "to_cell": None,
            "oil_temp_c": round(float(cfg.initial_oil_temp_c), 3),
            "hpu_power_w": 0.0,
            "latches_engaged": True,
            "note": (
                f"Initial parked state ({cfg.levels}L x {cfg.bays}B, "
                f"{cfg.levels * cfg.bays - 1} vehicles, open transfer at L0 B0)."
            ),
            "grid": _snapshot(),
        }
    ]

    key_event_types = {
        "LIFT_UP",
        "LIFT_DOWN",
        "SHUTTLE_LEFT",
        "SHUTTLE_RIGHT",
        "DRIVER_EXCHANGE",
        "FAULT_LATCHED",
        "FAULT_INHIBIT",
        "OIL_THERMAL_COOL_HOLD",
    }
    for ev in sim_res["timelineEvents"]:
        etype = str(ev["eventType"])
        if etype not in key_event_types:
            continue
        req_id = str(ev["requestId"])
        pid = ev.get("palletId")
        t_end = round(float(ev["end_s"]), 3)
        oil_c, hpu_w = _thermal_at(t_end)
        from_cell = list(ev["fromCell"]) if "fromCell" in ev and ev["fromCell"] is not None else None
        to_cell = list(ev["toCell"]) if "toCell" in ev and ev["toCell"] is not None else None
        active_lift_bay: int | None = None
        latches_engaged = True
        note = ""

        if etype in ("LIFT_UP", "LIFT_DOWN", "SHUTTLE_LEFT", "SHUTTLE_RIGHT"):
            assert from_cell is not None and to_cell is not None and pid is not None
            sr, sc = int(from_cell[0]), int(from_cell[1])
            dr, dc = int(to_cell[0]), int(to_cell[1])
            if grid[sr][sc] != pid or grid[dr][dc] is not None:
                raise ConfigError(f"puzzle step replay mismatch at {req_id} {etype} {pid}")
            grid[dr][dc] = pid
            grid[sr][sc] = None
            if etype in ("LIFT_UP", "LIFT_DOWN"):
                active_lift_bay = dc
                latches_engaged = False
                hpu_w = round(float(ev.get("power_W", hpu_w)), 2)
                note = f"{req_id}: {etype} {pid} L{sr}B{sc} -> L{dr}B{dc} (Bay {dc} latch retracted during vertical travel)."
            else:
                note = f"{req_id}: {etype} {pid} L{sr}B{sc} -> L{dr}B{dc} (upper drop-latches locked)."
        elif etype == "DRIVER_EXCHANGE":
            assert pid is not None
            req = req_by_id[req_id]
            if req.action == "retrieve":
                old_veh = pallet_vehicles[pid]
                pallet_vehicles[pid] = None
                note = f"{req_id}: Driver retrieves {old_veh or req.vehicle_id} from ground pallet {pid} at L0 B{ev['bay']}."
            else:
                pallet_vehicles[pid] = req.vehicle_id
                note = f"{req_id}: Driver parks {req.vehicle_id} onto ground pallet {pid} at L0 B{ev['bay']}."
        elif etype in ("FAULT_LATCHED", "FAULT_INHIBIT"):
            reasons = ", ".join(str(r) for r in ev.get("reasons", []))
            note = f"{req_id}: {etype} ({reasons}) - motion halted, drop-latches locked."
        else:
            note = f"{req_id}: OIL_THERMAL_COOL_HOLD - passive cooling until {cfg.oil_temp_resume_c:.1f} C."

        steps.append(
            {
                "step_index": len(steps),
                "time_s": t_end,
                "request_id": req_id,
                "event_type": etype,
                "pallet_id": str(pid) if pid is not None else None,
                "active_lift_bay": active_lift_bay,
                "from_cell": [int(from_cell[0]), int(from_cell[1])] if from_cell is not None else None,
                "to_cell": [int(to_cell[0]), int(to_cell[1])] if to_cell is not None else None,
                "oil_temp_c": oil_c,
                "hpu_power_w": hpu_w,
                "latches_engaged": latches_engaged,
                "note": note,
                "grid": _snapshot(),
            }
        )

    # Verify exact agreement with simulator's finalSlots invariant.
    expected_final = {
        (int(s["level"]), int(s["bay"])): (str(s["palletId"]), s["vehicleId"])
        for s in sim_res["finalSlots"]
    }
    actual_final = {
        (lvl, bay): (grid[lvl][bay], pallet_vehicles[grid[lvl][bay]])
        for lvl in range(cfg.levels)
        for bay in range(cfg.bays)
        if grid[lvl][bay] is not None
    }
    if actual_final != expected_final:
        raise ConfigError(f"replayed puzzle grid final state diverged from AN-MPG-002A finalSlots for {scenario.scenario_id}")
    return steps


def _build_mpg01_sim_and_detail(
    *,
    mpg_sim_runs: dict[str, tuple[Any, dict[str, Any]]],
    mpg_detail: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free MPG-01 AN-MPG-002A simulation & AN-MPG-003A detail/drawing bundle."""

    scenario_labels = {
        "dining-rush": "2L x 3B Hydraulic Dining Rush (5 cars, 55 L oil, 10 kW HPU)",
        "tower-4l2b": "4L x 2B All-Chain Vertical Tower (7 cars, 0 L oil)",
    }
    scenarios_out: list[dict[str, Any]] = []
    for skey in ("dining-rush", "tower-4l2b"):
        smodel, sres = mpg_sim_runs[skey]
        cfg = smodel.config
        gs = sres["gridSummary"]
        pt = sres["powerAndThermal"]
        tb = pt["reservoirThermalBalance"]
        si = sres["safetyInterlockSummary"]
        scenarios_out.append(
            {
                "key": skey,
                "label": scenario_labels[skey],
                "scenario_id": str(sres["scenarioId"]),
                "application_id": str(sres["applicationId"]),
                "input_sha256": str(sres["inputSha256"]),
                "levels": int(gs["levels"]),
                "bays": int(gs["bays"]),
                "capacity_vehicles": int(gs["capacityVehicles"]),
                "horizontal_slide_levels": [int(v) for v in gs["horizontalSlideLevels"]],
                "drive_architecture": str(gs["driveArchitecture"]),
                "oil_temp_inhibit_c": round(float(cfg.oil_temp_inhibit_c), 2),
                "oil_temp_resume_c": round(float(cfg.oil_temp_resume_c), 2),
                "ambient_temp_c": round(float(cfg.ambient_temp_c), 2),
                "grid_summary": {
                    "total_requests": int(gs["totalRequests"]),
                    "completed_requests": int(gs["completedRequests"]),
                    "halted_or_rejected_requests": int(gs["haltedOrRejectedRequests"]),
                    "total_moves": int(gs["totalMoves"]),
                    "shuttle_moves": int(gs["shuttleMoves"]),
                    "lift_up_moves": int(gs["liftUpMoves"]),
                    "lift_down_moves": int(gs["liftDownMoves"]),
                    "total_simulated_duration_s": round(float(gs["totalSimulatedDuration_s"]), 3),
                    "mean_mechanical_retrieval_s": round(float(gs["meanMechanicalRetrieval_s"]), 2),
                    "p95_mechanical_retrieval_s": round(float(gs["p95MechanicalRetrieval_s"]), 2),
                    "max_mechanical_retrieval_s": round(float(gs["maxMechanicalRetrieval_s"]), 2),
                },
                "power_and_thermal": {
                    "hpu_nominal_rating_w": round(float(pt["hpuNominalRating_W"]), 2),
                    "peak_active_hpu_power_w": round(float(pt["peakActiveHpuPower_W"]), 2),
                    "peak_shuttle_power_w": round(float(pt["peakShuttlePower_W"]), 2),
                    "uninterlocked_all_bays_peak_power_w": round(float(pt["uninterlockedAllBaysPeakPower_W"]), 2),
                    "hpu_within_nominal_rating": bool(pt["hpuWithinNominalRating"]),
                    "sequential_bay_interlock_verified": bool(pt["sequentialBayInterlockVerified"]),
                    "total_electrical_energy_wh": round(float(pt["totalElectricalEnergy_Wh"]), 3),
                    "hydraulic_oil_lift_heat_kj": round(float(pt["hydraulicOilLiftHeat_kJ"]), 3),
                    "hydraulic_oil_lowering_heat_kj": round(float(pt["hydraulicOilLoweringHeat_kJ"]), 3),
                    "thermal_inhibit_count": int(pt["thermalInhibitCount"]),
                    "total_thermal_cooling_wait_s": round(float(pt["totalThermalCoolingWait_s"]), 2),
                    "initial_oil_temp_c": round(float(tb["initialOilTemp_C"]), 3),
                    "peak_oil_temp_c": round(float(tb["peakOilTemp_C"]), 3),
                    "final_oil_temp_c": round(float(tb["finalOilTemp_C"]), 3),
                    "energy_balance_closure_error_j": float(tb["energyBalanceClosureError_J"]),
                },
                "safety_summary": {
                    "final_supervisor_state": str(si["finalSupervisorState"]),
                    "mutual_exclusion_violations": int(si["mutualExclusionViolations"]),
                    "double_occupancy_violations": int(si["doubleOccupancyViolations"]),
                    "faults_injected_count": int(si["faultsInjectedCount"]),
                    "all_faults_safe_latched_or_inhibited": bool(si["allFaultsSafeLatchedOrInhibited"]),
                    "all_auto_restarts_blocked": bool(si["allAutoRestartsBlocked"]),
                    "all_non_zero_resets_blocked": bool(si["allNonZeroResetsBlocked"]),
                },
                "fault_responses": [
                    {
                        "fault_id": str(fr["faultId"]),
                        "fault_type": str(fr["faultType"]),
                        "request_id": str(fr["requestId"]),
                        "detected_at_s": round(float(fr["detectedAt_s"]), 3),
                        "safe_state_entered": str(fr["safeStateEntered"]),
                        "reasons": [str(r) for r in fr["reasons"]],
                        "motion_halted": bool(fr["motionHalted"]),
                        "auto_restart_blocked": bool(fr["autoRestartAttemptBlocked"]),
                        "non_zero_reset_blocked": bool(fr["nonZeroResetBlocked"]),
                        "arrest_drop_height_m": round(float(fr["arrestDropHeight_m"]), 4),
                        "note": str(fr["note"]),
                    }
                    for fr in sres["faultResponses"]
                ],
                "puzzle_steps": _build_mpg_puzzle_steps(smodel, sres),
                "thermal_points": [
                    {
                        "t": round(float(pt_row["time_s"]), 3),
                        "oil_c": round(float(pt_row["oilTemp_C"]), 3),
                        "hpu_w": round(float(pt_row["hpuPower_W"]), 2),
                    }
                    for pt_row in sres["thermalTrace"]
                ],
            }
        )

    fault_specs = (
        (
            FaultKind.HOSE_BURST.value,
            "Hydraulic Hose Burst / Pressure Loss",
            InterlockReason.HYDRAULIC_PRESSURE_DROP.value,
            "FAULT_LATCHED",
            True,
            15.0,
            "Port-mounted CBV locks; passive spring drop-latch engages within 15 mm free drop; hardwired safety relay latches FAULT_LATCHED.",
        ),
        (
            FaultKind.LATCH_STUCK.value,
            "Anti-Drop Latch Pawl Stuck / Failed to Confirm",
            InterlockReason.LATCH_FAULT.value,
            "FAULT_LATCHED",
            True,
            0.0,
            "Dual NC/NO pawl limit switch disagreement opens safety relay loop; vertical and shuttle commands blocked until manual inspection/reset.",
        ),
        (
            FaultKind.LIMIT_SWITCH_STUCK.value,
            "End-of-Travel Limit Switch Stuck",
            InterlockReason.LIMIT_SWITCH_FAULT.value,
            "FAULT_LATCHED",
            True,
            0.0,
            "Contradictory travel-end sensor feedback triggers FAULT_LATCHED via hardwired relay chain (SR-MPG-006 / SR-MPG-007).",
        ),
        (
            FaultKind.LIGHT_CURTAIN_BREACH.value,
            "Entry Optical Light Curtain Breach",
            InterlockReason.LIGHT_CURTAIN_BREACH.value,
            "FAULT_LATCHED",
            True,
            0.0,
            "Hardwired light-curtain OSSD opens safety contactors immediately; remains FAULT_LATCHED after person exits until zero-command manual reset.",
        ),
        (
            FaultKind.ESTOP_PRESS.value,
            "Hardwired Emergency Stop (E-Stop) Pressed",
            InterlockReason.ESTOP_TRIPPED.value,
            "FAULT_LATCHED",
            True,
            0.0,
            "Dual-channel mushroom E-Stop removes actuator coil power independent of PLC/software; passive spring pawls remain engaged.",
        ),
        (
            FaultKind.VEHICLE_OVER_ENVELOPE.value,
            "Vehicle Over-Height / Over-Weight Entry Envelope",
            InterlockReason.VEHICLE_OVER_ENVELOPE.value,
            "INHIBITED",
            False,
            0.0,
            "Optical envelope curtain + load-cell gauge rejects oversize vehicle prior to any pallet motion; clears when vehicle backs out.",
        ),
        (
            FaultKind.ILLEGAL_DROP_COMMAND.value,
            "Illegal Lower onto Occupied Ground Bay (Mutual Exclusion)",
            InterlockReason.MUTUAL_EXCLUSION_BLOCK.value,
            "FAULT_LATCHED",
            True,
            0.0,
            "Hardwired bay mutual-exclusion interlock rejects vertical descent above occupied ground slot and latches FAULT_LATCHED (zero crush).",
        ),
    )
    fault_catalog: list[dict[str, Any]] = []
    for ftype, label, reason_key, safe_state, req_reset, drop_mm, note in fault_specs:
        trace = REASON_TRACE_MAP[reason_key]
        fault_catalog.append(
            {
                "fault_type": ftype,
                "label": label,
                "reason": reason_key,
                "safe_state": safe_state,
                "requires_manual_reset": req_reset,
                "arrest_drop_mm": drop_mm,
                "requirements": list(trace["requirements"]),
                "hazards": list(trace["hazards"]),
                "interfaces": list(trace["interfaces"]),
                "response_note": note,
            }
        )

    inline_drawings_svg = render_mpg_drawings(mpg_detail, standalone=False)
    drawing_meta = (
        ("DWG-MPG-01", MPG_DRAWING_FILES[0], "DWG-MPG-01 LC-MPG-007 Mechanical Anti-Drop Latch Pawl Detail"),
        ("DWG-MPG-02", MPG_DRAWING_FILES[1], "DWG-MPG-02 2:1 Hydraulic Manifold, CBV Load-Hold & Safety Circuit"),
        ("DWG-MPG-03", MPG_DRAWING_FILES[2], "DWG-MPG-03 Column Baseplate Connection & 4L x 2B Tower Bracing"),
    )
    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title in drawing_meta:
        svg_str = inline_drawings_svg[fname]
        _assert_clean_text(svg_str, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_str)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_str),
            }
        )

    return {
        "sim_analysis_id": "AN-MPG-002A",
        "detail_analysis_id": "AN-MPG-003A",
        "platform": "OCE-MPG-01",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "scenarios": scenarios_out,
        "fault_catalog": fault_catalog,
        "detail": {
            "mechanics_input_sha256": str(mpg_detail["mechanicsInputSha256"]),
            "structural_connections": mpg_detail["structuralConnections"],
            "drop_latch_detail": mpg_detail["dropLatchDetail"],
            "hydraulic_manifold": mpg_detail["hydraulicManifold"],
            "component_fmea": mpg_detail["componentFmea"],
            "drawings": drawings_out,
        },
    }


def _build_mpg01_lifecycle_and_safety(
    *,
    root: Path,
    mpg_bench: dict[str, Any],
    mpg_electrical: dict[str, Any],
) -> dict[str, Any]:
    """Build compact Explorer v1.3.0 payload for Wave 10 (AN-MPG-004A/firmware/maintenance) & Wave 11 (AN-MPG-005A/manufacturing)."""
    cf = mpg_bench["chainFatigueAndWear"]
    vert = cf["verticalLiftChain"]
    shut = cf["horizontalShuttleChain"]
    spr = cf["sprocketAndChordalAction"]
    gauge = cf["wearGaugeAndSlackSwitch"]
    _, vert_life_yr = governing_chain_life(vert)
    ra = mpg_bench["recordAnalysis"]
    gates_out = []
    for gname, ginfo in ra["gateDiagnostics"].items():
        failed_cnt = sum(1 for c in ginfo["checks"] if not c["passed"])
        gates_out.append(
            {
                "gate_name": gname,
                "status": str(ra["gateStatus"][gname]),
                "runs_supplied": int(ginfo["runsSupplied"]),
                "runs_required": int(ginfo["runsRequired"]),
                "failed_checks_count": int(failed_cnt),
            }
        )

    maint_plan = load_json(root / "maintenance/mpg01/service-intervals.json")
    maint_procs = sorted((root / "maintenance/mpg01/procedures").glob("PR-MPG-*.md"))
    with (root / "manufacturing/mpg01/process-plan.csv").open(newline="", encoding="utf-8") as handle:
        mfg_ops = list(csv.DictReader(handle, strict=True))
    with (root / "manufacturing/mpg01/quality-control-plan.csv").open(newline="", encoding="utf-8") as handle:
        mfg_qcs = list(csv.DictReader(handle, strict=True))
    with (root / "manufacturing/mpg01/tooling-register.csv").open(newline="", encoding="utf-8") as handle:
        mfg_tools = list(csv.DictReader(handle, strict=True))
    mfg_wis = sorted((root / "manufacturing/mpg01/work-instructions").glob("WI-MPG-*.md"))
    hold_points = sum(1 for row in mfg_qcs if "H" in row.get("gate", ""))

    dwg4_svg = render_mpg_bench_drawing(mpg_bench, standalone=False).replace(' xmlns="http://www.w3.org/2000/svg"', "", 1)
    dwg5_svg = render_mpg_electrical_drawing(mpg_electrical, standalone=False)
    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_str in (
        (
            "DWG-MPG-04",
            MPG_BENCH_DRAWING_FILE,
            "DWG-MPG-04 LC-MPG-007 / IF-MPG-HYD-001 Proof Bench & ANSI #80 Chain Gauge",
            dwg4_svg,
        ),
        (
            "DWG-MPG-05",
            MPG_ELECTRICAL_DRAWING_FILE,
            "DWG-MPG-05 Electrical Power, Hardwired Safety Chain & ISO 13855 Curtain Zone",
            dwg5_svg,
        ),
    ):
        _assert_clean_text(svg_str, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_str)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_str),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "bench_analysis_id": "AN-MPG-004A",
        "electrical_analysis_id": "AN-MPG-005A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "protection_settings_status": "TBD",
        "chain_and_bench": {
            "data_provenance": str(ra["dataProvenance"]),
            "records_sha256": str(ra["recordsSha256"]),
            "runs_supplied": int(ra["runsSupplied"]),
            "runs_required": int(ra["runsRequired"]),
            "all_gates_pass": bool(ra["allGatesPass"]),
            "vertical_chain_governing_mode": str(vert["governingRetirementMode"]),
            "vertical_chain_governing_life_yr": round(float(vert_life_yr), 2),
            "vertical_chain_fatigue_to_wear_ratio": round(float(vert["fatigueToWearLifeRatio"]), 2),
            "shuttle_tight_side_tension_N": round(float(shut["tightSidePeakTension_N"]), 2),
            "shuttle_catenary_sag_mm": round(float(shut["catenarySag_mm"]), 2),
            "shuttle_max_sag_mm": round(float(shut["maxAllowableCatenarySag_mm"]), 2),
            "sprocket_chordal_variation_pct": round(float(spr["nominalChordalSpeedVariation_pct"]), 3),
            "wear_gauge_nominal_mm": round(float(gauge["nominalTenPitchLength_mm"]), 2),
            "wear_gauge_warn_mm": round(float(gauge["warningTenPitchLength_mm"]), 2),
            "wear_gauge_nogo_mm": round(float(gauge["retireTenPitchLength_mm"]), 2),
            "gates": gates_out,
        },
        "electrical_and_safety": {
            "electrical_input_sha256": str(mpg_electrical["electricalInputSha256"]),
            "mains_and_power": mpg_electrical["mainsAndPowerDistribution"],
            "vfd_and_hard_stop": mpg_electrical["vfdBrakingAndHardStop"],
            "light_curtain": mpg_electrical["lightCurtainAndEnvelopeSafety"],
            "safety_chain": mpg_electrical["hardwiredSafetyChain"],
            "sensor_matrix": mpg_electrical["sensorValidityMatrix"],
        },
        "firmware_parity": {
            "directory": "firmware/mpg01",
            "header_file": "firmware/mpg01/interlock_gate.hpp",
            "namespace_symbol": "oce::mpg01::InterlockGate",
            "safety_rated": False,
            "canonical_fault_reasons_count": len(InterlockReason),
        },
        "maintenance": {
            "directory": "maintenance/mpg01",
            "interval_status": str(maint_plan["intervalStatus"]),
            "service_intervals_count": len(maint_plan["items"]),
            "procedures_count": len(maint_procs),
        },
        "manufacturing": {
            "directory": "manufacturing/mpg01",
            "template_status": "unreleased_template",
            "fabrication_release": False,
            "operations_count": len(mfg_ops),
            "qc_gates_count": len(mfg_qcs),
            "hold_points_count": int(hold_points),
            "tooling_capabilities_count": len(mfg_tools),
            "work_instructions_count": len(mfg_wis),
        },
        "drawings": drawings_out,
    }


def _build_mpg01_frame_and_recovery(*, mpg_frame: dict[str, Any]) -> dict[str, Any]:
    """Build compact AN-MPG-006A 2D portal frame stiffness, degraded recovery & sub-assembly CAD block."""
    ps = mpg_frame["portalFrameSummary"]
    case_order = (
        "twoLevelUnbracedSway",
        "twoLevelBraced",
        "fourLevelTowerUnbracedSway",
        "fourLevelTowerBraced",
    )
    cases_out: list[dict[str, Any]] = []
    for ckey in case_order:
        c = mpg_frame["portalFrameCases"][ckey]
        bp = c["baseplateReactionEnvelope"]
        eq = c["equilibriumCheck"]
        cases_out.append(
            {
                "case_id": str(c["caseId"]),
                "configuration_label": str(c["configurationLabel"]),
                "bracing_mode": str(c["bracingMode"]),
                "column_section": str(c["columnSectionLabel"]),
                "brace_section": str(c["braceSectionLabel"]),
                "total_height_m": round(float(c["totalHeight_m"]), 3),
                "governing_lateral_source": str(c["governingLateralSource"]),
                "applied_lateral_kn": round(float(c["appliedTotalLateralPerPlane_N"]) / 1000.0, 2),
                "max_drift_mm": round(float(c["maxLateralDrift_mm"]), 4),
                "drift_denominator": round(float(c["driftDenominator"]), 1),
                "meets_h400": bool(c["meetsHOver400DriftScreen"]),
                "max_column_moment_knm": round(float(c["maxColumnBendingMoment_Nm"]) / 1000.0, 2),
                "max_brace_axial_kn": round(float(c["maxBraceAxialForce_N"]) / 1000.0, 2),
                "aisc_ir": round(float(c["governingAiscInteractionRatio"]), 4),
                "aisc_equation": str(c["governingAiscEquation"]),
                "governing_member_id": str(c["governingMemberId"]),
                "baseplate_comp_kn": round(float(bp["maxVerticalCompression_N"]) / 1000.0, 2),
                "baseplate_uplift_kn": round(float(bp["maxVerticalUplift_N"]) / 1000.0, 2),
                "baseplate_shear_kn": round(float(bp["maxHorizontalShear_N"]) / 1000.0, 2),
                "max_residual_n": float(eq["maxFreeDofResidual_N"]),
                "equilibrium_verified": bool(eq["equilibriumVerified"]),
            }
        )

    rec = mpg_frame["degradedSingleBayRecovery"]
    sc_labels = {
        "diningRush2L3B": "2L x 3B Compact Gantry (5 cars, 3 bays)",
        "tower4L2B": "4L x 2B Vertical Tower (7 cars, 2 bays)",
    }
    rec_scenarios: list[dict[str, Any]] = []
    for skey in ("diningRush2L3B", "tower4L2B"):
        sc = rec["scenarios"][skey]
        rec_scenarios.append(
            {
                "key": skey,
                "label": sc_labels[skey],
                "scenario_id": str(sc["scenarioId"]),
                "levels": int(sc["levels"]),
                "bays": int(sc["bays"]),
                "total_parked_vehicles": int(sc["totalParkedVehicles"]),
                "worst_case_fault_bay": int(sc["worstCaseFaultBay"]),
                "worst_case_fault_mode": str(sc["worstCaseFaultMode"]),
                "worst_case_evacuable": int(sc["worstCaseEvacuableVehicles"]),
                "worst_case_trapped": int(sc["worstCaseTrappedVehicles"]),
                "worst_case_evacuation_rate_pct": round(float(sc["worstCaseEvacuationRate_pct"]), 2),
                "cases": [
                    {
                        "fault_bay": int(fc["faultBay"]),
                        "fault_mode": str(fc["faultMode"]),
                        "evacuable_count": int(fc["evacuableCount"]),
                        "trapped_count": int(fc["trappedCount"]),
                        "evacuation_rate_pct": round(float(fc["evacuationRate_pct"]), 2),
                        "evacuable_vehicle_ids": [str(v) for v in fc["evacuableVehicleIds"]],
                        "trapped_vehicle_ids": [str(v) for v in fc["trappedVehicleIds"]],
                        "max_recovery_moves": int(fc["maxRecoveryMoves"]),
                        "max_recovery_time_s": round(float(fc["maxRecoveryTime_s"]), 2),
                        "requires_manual_recovery": bool(fc["requiresManualRecoveryProcedure"]),
                    }
                    for fc in sc["cases"]
                ],
            }
        )

    dwg6_svg = render_mpg_frame_drawing(mpg_frame, standalone=False)
    _assert_clean_text(dwg6_svg, MPG_FRAME_DRAWING_FILE, forbid_external_urls=True)
    root_svg = ET.fromstring(dwg6_svg)
    drawings_out = [
        {
            "drawing_id": "DWG-MPG-06",
            "filename": MPG_FRAME_DRAWING_FILE,
            "title": "DWG-MPG-06 2D Portal Frame Stiffness, Drift & Degraded Single-Bay Recovery",
            "width": int(root_svg.attrib["width"]),
            "height": int(root_svg.attrib["height"]),
            "elements": _parse_mpg_svg_elements(dwg6_svg),
        }
    ]

    return {
        "platform": "OCE-MPG-01",
        "analysis_id": "AN-MPG-006A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "structural_design_status": "TBD",
        "mechanics_input_sha256": str(mpg_frame["mechanicsInputSha256"]),
        "portal_frame_summary": {
            "solver_method": str(ps["solverMethod"]),
            "all_equilibrium_residuals_verified": bool(ps["allEquilibriumResidualsVerified"]),
            "max_equilibrium_residual_n": float(ps["maxEquilibriumResidualAcrossCases_N"]),
            "two_level_drift_reduction_factor": round(float(ps["twoLevelDriftReductionFactor"]), 2),
            "four_level_tower_drift_reduction_factor": round(float(ps["fourLevelTowerDriftReductionFactor"]), 2),
        },
        "portal_frame_cases": cases_out,
        "degraded_recovery": {
            "fault_modes": [str(m) for m in rec["faultModes"]],
            "recovery_procedure_ref": str(rec["recoveryProcedureRef"]),
            "scenarios": rec_scenarios,
        },
        "cad_subassemblies": {
            "source_files": [
                "hardware/mpg01/cad/parameters.scad",
                "hardware/mpg01/cad/mpg01_concept.scad",
                "hardware/mpg01/cad/subassemblies.scad",
            ],
            "license": "CERN-OHL-S-2.0",
            "readiness_level": "R0",
            "render_modes": [
                "full",
                "drop_latch",
                "sheave_clevis",
                "baseplate",
                "hard_stop",
                "guide_shoe",
                "foundation",
                "service_prop",
                "hpu_isolator",
                "hpu_shroud",
                "c_box_bracing",
                "hpu_oil_cooler",
                "fire_cladding",
                "entry_ramp_bumper",
                "pv_canopy",
                "lfp_bess_ev",
                "interlock_v2_sensors",
            ],
            "modules": [
                "drop_latch_pawl_assembly",
                "reeving_sheave_clevis_assembly",
                "column_baseplate_anchor_assembly",
                "shuttle_hard_stop_and_curtain_assembly",
                "rear_diagonal_bracing_bay",
                "wheel_chock_stop_assembly",
                "guide_shoe_carriage_assembly",
                "foundation_anchor_cone_assembly",
                "service_prop_assembly",
                "slotted_guide_rail_bracket_assembly",
                "hpu_isolator_pad_assembly",
                "hpu_acoustic_shroud_assembly",
                "roof_diaphragm_bracing_bay",
                "side_wall_diagonal_bracing_bay",
                "hpu_oil_cooler_assembly",
                "fire_cladding_column_assembly",
                "entry_ramp_and_rear_bumper_assembly",
                "rooftop_pv_canopy_assembly",
                "lfp_bess_and_ev_dock_assembly",
                "interlock_v2_sensor_kit_assembly",
            ],
            "showroom_grounded_safety_primitives_count": 30,
        },
        "drawings": drawings_out,
    }


def _build_mpg01_sync_safety_foundation(
    *,
    mpg_lift_sync: dict[str, Any],
    mpg_safety_case: dict[str, Any],
    mpg_foundation: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-007A/008A/009A lift-sync, safety-case & foundation block + DWG-MPG-07..09."""
    pg = mpg_lift_sync["palletGrillageScreen"]
    pg_sum = pg["summary"]
    pg_xchk = pg["anMpg001aSymmetricCrossCheck"]
    ls = mpg_lift_sync["dualCylinderSyncAndBinding"]
    gb = ls["guideShoeBindingScreen"]
    hb = ls["hoseBurstTransientScreen"]
    wc = mpg_lift_sync["wheelChockRetentionScreen"]
    wc_sum = wc["summary"]
    wc_dem = wc["demandAccelerations_g"]

    grillage_cases_out: list[dict[str, Any]] = []
    for cid in (
        "BASELINE_SYMMETRIC",
        "FRONT_HEAVY_ICE_OFFSET",
        "REAR_HEAVY_EV_OFFSET",
        "EXTREME_CURB_HUG_MISPARK",
    ):
        c = pg["cases"][cid]
        grillage_cases_out.append(
            {
                "case_id": cid,
                "label": str(c["label"]),
                "heavy_side": str(c["heavySide"]),
                "heavy_side_share_pct": round(float(c["heavySideLoadShare_pct"]), 3),
                "side_eccentricity_factor": round(float(c["effectiveSideEccentricityFactor"]), 4),
                "exceeds_scalar_115": bool(c["exceedsAnMpg001aScalar115"]),
                "max_stress_mpa": round(float(c["governingStringerBendingStress_MPa"]), 2),
                "yield_sf": round(float(c["governingStringerYieldSafetyRatio"]), 3),
                "max_deflection_mm": round(float(c["governingStringerMaxDeflection_mm"]), 3),
                "meets_l360": bool(c["meetsLOver360Screen"]),
            }
        )

    sync_scenarios_out: list[dict[str, Any]] = []
    for sid in (
        "NOMINAL_SYMMETRIC_20C",
        "ECCENTRIC_EV_HOT_65C",
        "EXTREME_MISPARK_WORN_DIVIDER_5PCT",
    ):
        sc = ls["syncScenarios"][sid]
        trip_t = sc["skewTripTime_s"]
        sync_scenarios_out.append(
            {
                "scenario_id": sid,
                "oil_temp_c": round(float(sc["oilTemp_C"]), 1),
                "viscosity_cst": round(float(sc["oilKinematicViscosity_cSt"]), 2),
                "divider_error_pct": round(float(sc["dividerNominalError_pct"]), 2),
                "unprotected_skew_mm": round(float(sc["unprotectedEndOfStrokeSkew_mm"]), 3),
                "skew_trip_time_s": None if trip_t is None else round(float(trip_t), 2),
                "protected_skew_mm": round(float(sc["protectedMaxSkew_mm"]), 3),
                "relief_activated_unprotected": bool(sc["reliefValveActivatedIfUnprotected"]),
            }
        )

    fta = mpg_safety_case["faultTreeAnalysis"]
    fta_sum = fta["summary"]
    mc = mpg_safety_case["interlockStateMachineModelCheck"]
    cov = mpg_safety_case["crossRegisterTraceability"]["coverageSummary"]
    blk = mpg_safety_case["crossRegisterTraceability"]["openPhysicalReleaseBlockers"]

    top_events_out: list[dict[str, Any]] = []
    for te_id in ("TE-1", "TE-2", "TE-3", "TE-4"):
        te = fta["topEvents"][te_id]
        cbo = te["cutSetCountsByOrder"]
        top_events_out.append(
            {
                "top_event_id": te_id,
                "title": str(te["title"]),
                "basic_event_count": int(te["basicEventCount"]),
                "minimal_cut_set_count": int(te["minimalCutSetCount"]),
                "minimum_cut_set_order": int(te["minimumCutSetOrder"]),
                "order1_count": int(cbo["order1"]),
                "order2_count": int(cbo["order2"]),
                "order3_count": int(cbo["order3"]),
                "truth_table_rows": int(te["truthTableVerification"]["truthTableCombinationsChecked"]),
                "has_order1_single_point": bool(te["hasSinglePointOrder1Failure"]),
                "order1_events": [str(ev) for ev in te["order1SinglePointEvents"]],
                "minimal_cut_sets": [[str(be) for be in mcs] for mcs in te["minimalCutSets"]],
            }
        )

    invariants_out = [
        {
            "invariant_id": str(inv["invariantId"]),
            "title": str(inv["title"]).replace("NaN/Inf", "non-finite"),
            "transitions_checked": int(inv["transitionsChecked"]),
            "counterexamples_count": int(inv["counterexamplesCount"]),
            "passed": bool(inv["passed"]),
        }
        for inv in mc["invariants"]
    ]

    fs = mpg_foundation["foundationSummary"]
    lc_order = (
        "twoLevelBraced",
        "twoLevelUnbracedSway",
        "fourLevelTowerBraced",
        "fourLevelTowerUnbracedSway",
        "fourLevelBracedEmptyWindUplift",
    )
    foundation_cases_out: list[dict[str, Any]] = []
    for lkey in lc_order:
        lc_obj = mpg_foundation["loadCases"][lkey]
        bp = lc_obj["baseplateEquilibrium"]
        foundation_cases_out.append(
            {
                "key": lkey,
                "case_id": str(lc_obj["caseId"]),
                "label": str(lc_obj["label"]),
                "regime": str(bp["regime"]),
                "applied_compression_kn": round(float(bp["appliedCompression_N"]) / 1000.0, 2),
                "applied_shear_kn": round(float(bp["appliedShear_N"]) / 1000.0, 2),
                "applied_moment_knm": round(float(bp["appliedMoment_Nm"]) / 1000.0, 2),
                "tension_pair_kn": round(float(bp["tensionSideAnchorPairForce_N"]) / 1000.0, 2),
                "bearing_y_mm": round(float(bp["bearingZoneLengthY_mm"]), 2),
                "required_plate_mm": round(float(bp["governingRequiredPlateThickness_mm"]), 2),
                "meets_25mm_plate": bool(bp["meetsPlateThicknessScreen"]),
                "punching_matrix": [
                    {
                        "slab_mm": int(round(float(pr["slabThickness_mm"]))),
                        "location": str(pr["location"]),
                        "effective_d_mm": round(float(pr["effectiveDepthD_mm"]), 1),
                        "axial_cap_kn": round(float(pr["pureAxialPunchingCapacity_N"]) / 1000.0, 1),
                        "punching_dcr": round(float(pr["punchingStressDcr"]), 4),
                        "passes": bool(pr["meetsPunchingShearScreen"]),
                    }
                    for pr in lc_obj["punchingShearMatrix"]
                ],
                "anchor_matrix": [
                    {
                        "slab_mm": int(round(float(ar["slabThickness_mm"]))),
                        "location": str(ar["location"]),
                        "hef_mm": round(float(ar["embedmentHef_mm"]), 1),
                        "cone_eff": round(float(ar["coneOverlapEfficiency"]), 4),
                        "concrete_cap_kn": round(float(ar["concreteBreakoutCapacityPhiNcbg_N"]) / 1000.0, 2),
                        "steel_cap_kn": round(float(ar["steelTensionCapacityPhiNsa_N"]) / 1000.0, 2),
                        "governing_shear_mode": str(ar["governingShearMode"]),
                        "aci_ir": round(float(ar["aci318Interaction17_8"]), 4),
                        "passes": bool(ar["meetsAci318AnchorScreen"]),
                    }
                    for ar in lc_obj["anchorBreakoutMatrix"]
                ],
            }
        )

    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_text in (
        (
            "DWG-MPG-07",
            MPG_LIFT_SYNC_DRAWING_FILE,
            "DWG-MPG-07 Eccentric Pallet Grillage, Dual-Cylinder Lift Sync ODE and Wheel-Chock Screen",
            render_mpg_lift_sync_drawing(mpg_lift_sync, standalone=False),
        ),
        (
            "DWG-MPG-08",
            MPG_SAFETY_CASE_DRAWING_FILE,
            "DWG-MPG-08 Boolean Fault-Tree Minimal Cut Sets, Interlock Model Check and Traceability",
            render_mpg_safety_case_drawing(mpg_safety_case, standalone=False),
        ),
        (
            "DWG-MPG-09",
            MPG_FOUNDATION_DRAWING_FILE,
            "DWG-MPG-09 ACI 318 Slab Punching Shear, Anchor Breakout Cones and Baseplate Screen",
            render_mpg_foundation_drawing(mpg_foundation, standalone=False),
        ),
    ):
        _assert_clean_text(svg_text, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_text)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_text),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "lift_sync_analysis_id": "AN-MPG-007A",
        "safety_case_analysis_id": "AN-MPG-008A",
        "foundation_analysis_id": "AN-MPG-009A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "safety_case_release_authorized": False,
        "commercial_distribution_in_scope": False,
        "hydraulic_sync_design_status": "TBD",
        "pallet_structural_status": "TBD",
        "foundation_design_status": "TBD",
        "functional_safety_certification_status": "NOT_CERTIFIED_PL_SIL_TBD",
        "lift_sync_and_grillage": {
            "l_over_360_limit_mm": round(float(pg["lOver360DeflectionLimit_mm"]), 3),
            "clear_guide_span_m": round(float(ls["clearGuideSpan_m"]), 3),
            "recommended_shoe_spacing_m": round(float(ls["recommendedShoeSpacing_m"]), 3),
            "hardwired_skew_trip_mm": round(float(ls["hardwiredSkewTripSetpoint_mm"]), 1),
            "an_mpg_001a_moment_rel_error": float(pg_xchk["momentRelativeError"]),
            "an_mpg_001a_deflection_rel_error": float(pg_xchk["deflectionRelativeError"]),
            "governing_side_case": str(pg_sum["governingSideEccentricityCase"]),
            "governing_side_factor": round(float(pg_sum["governingSideEccentricityFactor"]), 4),
            "any_case_exceeds_scalar_115": bool(pg_sum["anyCaseExceedsScalar115"]),
            "governing_deflection_mm": round(float(pg_sum["governingStringerDeflection_mm"]), 3),
            "recommended_shoe_seized_binding_index": round(float(gb["recommendedHeightSeizedRollerBindingIndex"]), 4),
            "recommended_shoe_non_locking_seized": bool(gb["recommendedHeightNonLockingUnderSeizedRoller"]),
            "short_300mm_seized_self_locks": bool(gb["short300mmCarriageSeizedRollerSelfLocks"]),
            "hose_burst_worst_skew_mm": round(float(hb["worstCaseTransientSkew_mm"]), 3),
            "hose_burst_worst_tilt_deg": round(float(hb["worstCaseTransientTilt_deg"]), 4),
            "hose_burst_pawl_overlap_margin_mm": round(float(hb["remainingPawlOverlapMargin_mm"]), 3),
            "chock_50mm_fails_suv_crash": bool(wc_sum["lowProfile50mmFailsSuvRunawayCrash"]),
            "chock_90mm_retains_all_crash": bool(wc_sum["cadMatched90mmRetainsAllTiresUnderCrash"]),
            "chock_90mm_suv_crash_sf": round(float(wc_sum["cadMatched90mmSuvCrashSafetyRatio"]), 3),
            "chock_90mm_suv_seismic_sf": round(float(wc_sum["cadMatched90mmSuvSeismicSafetyRatio"]), 3),
            "seismic_demand_g": round(float(wc_dem["seismicLcMpg008_g"]), 4),
            "runaway_crash_demand_g": round(float(wc_dem["runawayHardStopCrashAnMpg005a_g"]), 4),
            "grillage_cases": grillage_cases_out,
            "sync_scenarios": sync_scenarios_out,
        },
        "safety_case": {
            "top_events_evaluated": int(fta_sum["topEventsEvaluated"]),
            "total_minimal_cut_sets": int(fta_sum["totalMinimalCutSets"]),
            "total_truth_table_rows": int(fta_sum["totalTruthTableCombinationsVerified"]),
            "all_truth_tables_verified": bool(fta_sum["allTopEventsTruthTableVerified"]),
            "interlocked_min_cut_order": int(fta_sum["hardwareInterlockTopEventsMinCutSetOrder"]),
            "structural_order1_single_points": int(fta_sum["structuralSinglePointOrder1CutSetsSurfacedInTe4"]),
            "model_check_transitions": int(mc["totalTransitionsChecked"]),
            "model_check_fault_masks": int(mc["faultMaskCombinationsExplored"]),
            "model_check_invariants_passed": int(mc["invariantsPassed"]),
            "model_check_invariants_total": int(mc["invariantsEvaluated"]),
            "model_check_counterexamples": int(mc["counterexamplesFound"]),
            "broken_cross_references": int(cov["brokenCrossReferencesCount"]),
            "hazards_total": int(cov["hazardsTotal"]),
            "hazards_open": int(blk["openUnassessedHazardsCount"]),
            "safety_requirements_total": int(cov["safetyRequirementsTotal"]),
            "safety_requirements_unverified": int(blk["proposedUnverifiedSafetyRequirementsCount"]),
            "load_cases_total": int(cov["loadCasesTotal"]),
            "load_cases_tbd": int(blk["tbdLoadCasesCount"]),
            "qc_gates_total": int(cov["qcGatesTotal"]),
            "qc_gates_unreleased": int(blk["unreleasedQcGatesCount"]),
            "physical_evidence_records": int(blk["physicalEvidenceRecordsCount"]),
            "design_inputs_tbd_ids": [str(did) for did in cov["designInputsTbdIds"]],
            "top_events": top_events_out,
            "invariants": invariants_out,
        },
        "foundation": {
            "concrete_fc_mpa": round(float(fs["concreteStrengthFc_MPa"]), 1),
            "baseplate_spec": str(fs["baseplateSpec"]),
            "anchor_pattern_spec": str(fs["anchorPatternSpec"]),
            "max_force_residual_n": float(fs["maxBaseplateForceResidual_N"]),
            "max_moment_residual_nm": float(fs["maxBaseplateMomentResidual_Nm"]),
            "all_baseplate_residuals_verified": bool(fs["allBaseplateEquilibriumResidualsVerified"]),
            "all_pass_25mm_plate": bool(fs["allCasesPass25mmBaseplateThickness"]),
            "concrete_always_governs_over_steel": bool(fs["concreteBreakoutAlwaysGovernsOverM24Steel"]),
            "interior_200mm_cone_eff_2bolt": round(float(fs["interior200mmConeOverlapEfficiency2Bolt"]), 4),
            "braced_2l_4l_pass_200mm_interior": bool(fs["braced2LAnd4LPassOn200mmInteriorSlab"]),
            "unbraced_4l_fails_200_250_breakout": bool(fs["unbraced4LFails200mmAnd250mmAnchorBreakout"]),
            "braced_4l_200mm_punching_dcr": round(float(fs["braced4LInterior200mmPunchingDcr"]), 4),
            "braced_4l_200mm_uplift_ir": round(float(fs["braced4LInterior200mmUpliftAnchorIr"]), 4),
            "unbraced_4l_200mm_anchor_ir": round(float(fs["unbraced4LInterior200mmAnchorIr"]), 4),
            "load_cases": foundation_cases_out,
        },
        "drawings": drawings_out,
    }


def _build_mpg01_climate_dynamics_fatigue(
    *,
    mpg_erection_climate: dict[str, Any],
    mpg_dynamics_fatigue: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-010A/011A climate, tolerance, modal, fatigue & impact block + DWG-MPG-10..11."""

    ec_sum = mpg_erection_climate["summary"]
    tol = mpg_erection_climate["erectionToleranceStackUp"]
    dl_tol = tol["dropLatchToleranceStack"]
    clim = mpg_erection_climate["allSeasonClimateEnvelope"]
    hyd_c = clim["hydraulicColdStartAndViscosity"]
    sum_c = clim["summerAmbientThermalCeiling"]
    pawl_c = clim["coldGreaseDropLatchPawlOde"]
    sp_c = mpg_erection_climate["servicePropsAndErectionRigging"]["ratedMechanicalServiceProps"]

    df_sum = mpg_dynamics_fatigue["summary"]
    mpd = mpg_dynamics_fatigue["modalAndPDeltaDynamics"]
    sb = mpd["spectrumBasis"]
    fat = mpg_dynamics_fatigue["structuralFatigueAisc360"]
    imp = mpg_dynamics_fatigue["elastoplasticDropLatchImpact"]

    modal_order = (
        "twoLevelUnbracedSway",
        "twoLevelBraced",
        "fourLevelTowerUnbracedSway",
        "fourLevelTowerBraced",
    )
    modal_cases_out: list[dict[str, Any]] = []
    for mkey in modal_order:
        mc = mpd["portalCases"][mkey]
        modal_cases_out.append(
            {
                "key": mkey,
                "case_id": str(mc["caseId"]),
                "label": str(mc["label"]),
                "bracing_mode": str(mc["bracingMode"]),
                "f1_hz": round(float(mc["mode1Frequency_Hz"]), 3),
                "t1_s": round(float(mc["mode1Period_s"]), 4),
                "eff_mass_1_pct": round(float(mc["mode1EffectiveMassPct"]), 2),
                "sa_g": round(float(mc["asce7ElasticSaMode1_g"]), 3),
                "srss_base_shear_kn": round(float(mc["asce7ElasticBaseShearSrss_kN"]), 2),
                "reduced_base_shear_kn": round(float(mc["asce7ReducedBaseShearR3_kN"]), 2),
                "ratio_50hz": round(float(mc["ratioTo50HzHpuMotor"]), 3),
                "ratio_60hz": round(float(mc["ratioTo60HzHpuMotor"]), 3),
                "requires_hpu_isolators": bool(mc["requiresHpuVibrationIsolators"]),
                "on_asce7_plateau": bool(mc["onAsce7SpectralPlateau"]),
                "drift_1st_mm": round(float(mc["firstOrderSeismicDrift_mm"]), 4),
                "drift_2nd_mm": round(float(mc["secondOrderPDeltaDrift_mm"]), 4),
                "b2_amp": round(float(mc["pDeltaDriftAmplification"]), 5),
                "lambda_cr": round(float(mc["elasticBucklingLoadFactorLambdaCr"]), 2),
            }
        )

    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_text in (
        (
            "DWG-MPG-10",
            MPG_ERECTION_CLIMATE_DRAWING_FILE,
            "DWG-MPG-10 Erection Tolerance Stack-Up, All-Season Climate Envelope & Service Props",
            render_mpg_erection_climate_drawing(mpg_erection_climate, standalone=False),
        ),
        (
            "DWG-MPG-11",
            MPG_DYNAMICS_FATIGUE_DRAWING_FILE,
            "DWG-MPG-11 2D Modal/P-Delta Dynamics, AISC 360 Fatigue & Elastoplastic Impact",
            render_mpg_dynamics_fatigue_drawing(mpg_dynamics_fatigue, standalone=False),
        ),
    ):
        _assert_clean_text(svg_text, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_text)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_text),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "erection_climate_analysis_id": "AN-MPG-010A",
        "dynamics_fatigue_analysis_id": "AN-MPG-011A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "erection_and_climate_design_status": "TBD",
        "dynamics_and_fatigue_design_status": "TBD",
        "erection_and_climate": {
            "unadjusted_aisc303_binds_guides": bool(ec_sum["unadjustedAisc303BindsGuides"]),
            "shimmed_slotted_rail_maintains_clearance": bool(ec_sum["shimmedSlottedRailMaintainsClearance"]),
            "required_guide_rail_slot_mm": round(float(ec_sum["requiredGuideRailSlotAdjustment_mm"]), 2),
            "min_shimmed_wc_clearance_mm": round(float(ec_sum["minShimmedWorstCaseClearance_mm"]), 2),
            "wc_drop_latch_overlap_mm": round(float(dl_tol["worstCaseMinOverlap_mm"]), 2),
            "wc_drop_latch_air_gap_mm": round(float(ec_sum["worstCaseDropLatchAirGap_mm"]), 2),
            "wc_drop_latch_pawl_sf": round(float(ec_sum["worstCaseDropLatchPawlShearSf"]), 3),
            "wc_drop_latch_pin_sf": round(float(dl_tol["worstCasePinShearSafetyRatio"]), 3),
            "iso_vg46_cold_start_floor_c": round(float(ec_sum["isoVg46ColdStartFloor_C"]), 2),
            "hvlp_vg32_cold_start_floor_c": round(float(ec_sum["hvlpVg32ColdStartFloor_C"]), 2),
            "iso_vg46_cavitates_at_minus10c": bool(ec_sum["isoVg46CavitatesAtMinus10C"]),
            "heater_1500w_warmup_min": _round_opt(
                None
                if ec_sum["heater1500wWarmupMinus20ToPlus10_min"] is None
                else float(ec_sum["heater1500wWarmupMinus20ToPlus10_min"]),
                2,
            ),
            "summer_45c_20cph_trips_65c": bool(ec_sum["summer45C20CphTrips65CInhibit"]),
            "required_summer_cooler_ua_w_k": round(float(ec_sum["requiredSummerCoolerUa20Cph_W_K"]), 2),
            "passive_max_cph_at_45c": int(sum_c["passiveMaxCyclesPerHourAt45CBelowInhibit"]),
            "pawl_gravity_free_drop_ms": round(float(pawl_c["gravityFreeDropTime_ms"]), 2),
            "pawl_zero_drag_rk4_parity_err_ms": round(float(ec_sum["pawlZeroDragRk4ParityError_ms"]), 6),
            "critical_pawl_breakaway_stiction_n": round(float(ec_sum["criticalPawlBreakawayStiction_N"]), 2),
            "nlgi2_fails_cold_drop_window": bool(ec_sum["nlgi2MineralFailsDropWindowAtMinus10AndMinus20C"]),
            "dry_ptfe_passes_minus20c_drop_window": bool(ec_sum["dryPtfeOrPaoPassesDropWindowAtMinus20C"]),
            "service_props_pass_2x_proof": bool(ec_sum["servicePropsPassAllCasesIncluding2xProof"]),
            "service_prop_2x_proof_ir": round(float(ec_sum["serviceProp2xProofH1Ir"]), 4),
            "heaviest_pick_id": str(ec_sum["heaviestErectionPickId"]),
            "heaviest_pick_mass_kg": round(float(ec_sum["heaviestErectionPickDryMass_kg"]), 1),
            "all_unbolted_columns_tip_20mps_gust": bool(ec_sum["allUnboltedStandingColumnsTipOverIn20mpsGust"]),
            "guide_rail_cases": [
                {
                    "case_id": str(gc["caseId"]),
                    "label": str(gc["label"]),
                    "required_slot_mm": round(float(gc["requiredSlotAdjustment_mm"]), 2),
                    "wc_clearance_mm": round(float(gc["minWorstCaseClearance_mm"]), 2),
                    "rss_clearance_mm": round(float(gc["minRssClearance_mm"]), 3),
                    "binds_wc": bool(gc["bindsUnderWorstCase"]),
                    "passes": bool(gc["maintainsPositiveRunningClearance"]),
                }
                for gc in tol["guideRailClearanceCases"]
            ],
            "fluid_profiles": [
                {
                    "fluid_id": str(fl["fluidId"]),
                    "label": str(fl["label"]),
                    "nu40_cst": round(float(fl["nu40_cSt"]), 2),
                    "nu100_cst": round(float(fl["nu100_cSt"]), 2),
                    "cold_start_floor_c": round(float(fl["coldStart860cStFloor_C"]), 2),
                    "hot_13cst_ceiling_c": round(float(fl["hot13cStCeiling_C"]), 2),
                    "safe_minus10c": bool(fl["safeAtMinus10C"]),
                    "safe_minus20c": bool(fl["safeAtMinus20C"]),
                    "sweep": [
                        {
                            "temp_c": round(float(pt["temp_C"]), 1),
                            "viscosity_cst": round(float(pt["kinematicViscosity_cSt"]), 2),
                            "suction_drop_kpa": round(float(pt["suctionPressureDrop_kPa"]), 3),
                            "cavitates": bool(pt["cavitatesOrExceedsViscosityLimit"]),
                        }
                        for pt in fl["sweep"]
                    ],
                }
                for fl in hyd_c["fluids"]
            ],
            "pawl_lubricant_cases": [
                {
                    "case_id": str(lc["caseId"]),
                    "label": str(lc["label"]),
                    "ambient_temp_c": round(float(lc["ambientTemp_C"]), 1),
                    "viscous_damping_n_s_m": round(float(lc["viscousDamping_N_s_m"]), 2),
                    "coulomb_stiction_n": round(float(lc["coulombStiction_N"]), 2),
                    "capture_ms": round(float(lc["edgeCaptureTime_ms"]), 2),
                    "full_lock_ms": round(float(lc["fullLockTime_ms"]), 2),
                    "arrest_margin_ms": round(float(lc["arrestMargin_ms"]), 2),
                    "locks_before_drop": bool(lc["locksBeforeGravityDrop"]),
                }
                for lc in pawl_c["lubricantCases"]
            ],
            "summer_duty_sweep": [
                {
                    "cycles_per_hour": int(sd["cyclesPerHour"]),
                    "oil_heat_w": round(float(sd["continuousOilHeat_W"]), 2),
                    "steady_temp_25c": round(float(sd["steadyTempAt25C_C"]), 2),
                    "steady_temp_45c": round(float(sd["steadyTempAt45C_C"]), 2),
                    "trips_inhibit_45c": bool(sd["tripsInhibitAt45C"]),
                    "req_cooler_ua_w_k": round(float(sd["requiredCoolerUaFor60CAt45C_W_K"]), 2),
                }
                for sd in sum_c["dutySweep"]
            ],
            "service_prop_cases": [
                {
                    "case_id": str(pc["caseId"]),
                    "label": str(pc["label"]),
                    "total_mass_kg": round(float(pc["totalSupportedMass_kg"]), 1),
                    "axial_load_per_prop_kn": round(float(pc["axialLoadPerProp_kN"]), 3),
                    "moment_nm": round(float(pc["amplifiedMoment_Nm"]), 2),
                    "aisc_h1_ir": round(float(pc["aiscH1InteractionRatio"]), 4),
                    "pin_shear_dcr": round(float(pc["pinDoubleShearDcr"]), 4),
                    "passes": bool(pc["passesAllPropChecks"]),
                }
                for pc in sp_c["loadCases"]
            ],
        },
        "dynamics_and_fatigue": {
            "all_modal_residuals_verified": bool(df_sum["allModalEigenResidualsVerified"]),
            "all_modal_mass_complete": bool(df_sum["allModalMassSumsComplete"]),
            "two_level_braced_freq_gain": round(float(df_sum["twoLevelBracedFrequencyGainRatio"]), 3),
            "four_level_braced_freq_gain": round(float(df_sum["fourLevelBracedFrequencyGainRatio"]), 3),
            "two_level_braced_near_60hz_hpu": bool(df_sum["twoLevelBracedNear60HzHpuResonance"]),
            "four_level_braced_separated_hpu": bool(df_sum["fourLevelBracedSeparatedFromHpuMotors"]),
            "unbraced_4l_on_asce7_plateau": bool(df_sum["unbraced4LOnAsce7SpectralPlateau"]),
            "two_level_braced_buckling_gain": round(float(df_sum["twoLevelBracedBucklingFactorGain"]), 2),
            "four_level_braced_buckling_gain": round(float(df_sum["fourLevelBracedBucklingFactorGain"]), 2),
            "four_level_unbraced_base_weld_fails": bool(df_sum["fourLevelUnbracedBaseWeldFails20YrFatigue"]),
            "four_level_braced_base_weld_infinite": bool(df_sum["fourLevelBracedBaseWeldInfiniteLife"]),
            "header_bolts_pretensioned_infinite": bool(df_sum["headerBoltsPretensionedCatDInfiniteLife"]),
            "sheave_pin_goodman_sf": round(float(df_sum["sheavePinGoodmanFactorOfSafety"]), 3),
            "shuttle_track_miner_damage": round(float(fat["shuttleTrackTwoBlockMiner"]["totalPalmgrenMinerDamage"]), 6),
            "zero_damp_15mm_parity_err_pct": round(float(df_sum["zeroDampElastic15mmParityErrorPct"]), 4),
            "two_pawl_15_19p7_remain_elastic": bool(df_sum["twoPawl15mmAnd19p7mmRemainElastic"]),
            "jammed_1pawl_15mm_yields": bool(df_sum["jammed1Pawl15mmYieldsPlastically"]),
            "severe_50mm_1pawl_plastic_set_mm": round(float(df_sum["severe50mm1PawlPlasticSet_mm"]), 3),
            "hpu_50hz_forcing_hz": round(float(sb["hpu50Hz4PoleForcing_Hz"]), 2),
            "hpu_60hz_forcing_hz": round(float(sb["hpu60Hz4PoleForcing_Hz"]), 2),
            "modal_cases": modal_cases_out,
            "fatigue_details": [
                {
                    "detail_id": str(fd["detailId"]),
                    "label": str(fd["label"]),
                    "category": str(fd["aiscCategory"]),
                    "design_cycles": int(fd["designCycles20Yr"]),
                    "stress_range_mpa": round(float(fd["stressRange_MPa"]), 3),
                    "caftl_mpa": round(float(fd["caftlThreshold_MPa"]), 2),
                    "damage_20yr": round(float(fd["palmgrenMinerDamage20Yr"]), 6),
                    "infinite_life": bool(fd["infiniteLife"]),
                    "passes_20yr": bool(fd["passes20YrFatigueScreen"]),
                }
                for fd in fat["aiscSteelDetails"]
            ],
            "impact_cases": [
                {
                    "case_id": str(ic["caseId"]),
                    "label": str(ic["label"]),
                    "active_pawls": int(ic["activePawls"]),
                    "drop_height_mm": round(float(ic["dropHeight_mm"]), 2),
                    "peak_total_kn": round(float(ic["peakTotalEccentricLoad_kN"]), 2),
                    "peak_per_pawl_kn": round(float(ic["peakPerPawlLoad_kN"]), 2),
                    "shock_daf": round(float(ic["columnShockDaf"]), 3),
                    "peak_disp_mm": round(float(ic["peakDeflection_mm"]), 3),
                    "plastic_set_mm": round(float(ic["permanentPlasticSet_mm"]), 3),
                    "yielded": bool(ic["yieldedPlastically"]),
                    "rebound_mm": round(float(ic["reboundHeight_mm"]), 2),
                    "hertz_mpa": round(float(ic["hertzianPinContactPressure_MPa"]), 2),
                    "mandatory_ndt": bool(ic["mandatoryPostArrestNdtAndReplacement"]),
                }
                for ic in imp["cases"]
            ],
        },
        "drawings": drawings_out,
    }


def _build_mpg01_hydraulics_space_frame(
    *,
    mpg_hydraulics_acoustics: dict[str, Any],
    mpg_space_frame: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-012A/013A hydraulics/acoustics & 3D space-frame block + DWG-MPG-12..13."""

    ha_sum = mpg_hydraulics_acoustics["summary"]
    ht = mpg_hydraulics_acoustics["hydraulicTransients"]
    whip = mpg_hydraulics_acoustics["hoseWhipAndInjection"]
    sp = whip["spillAndLotoBlowdown"]
    ac = mpg_hydraulics_acoustics["acousticsAndEnclosure"]

    sf_sum = mpg_space_frame["summary"]
    par = mpg_space_frame["parity2dTo3dCheck"]
    sf_models_raw = list(mpg_space_frame["twoLevel3BayModels"]) + list(mpg_space_frame["fourLevel2BayModels"])

    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_text in (
        (
            "DWG-MPG-12",
            MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE,
            "DWG-MPG-12 Hydraulic Water-Hammer Transients, Hose-Burst Whip/Injection & Acoustics",
            render_mpg_hydraulics_acoustics_drawing(mpg_hydraulics_acoustics, standalone=False),
        ),
        (
            "DWG-MPG-13",
            MPG_SPACE_FRAME_DRAWING_FILE,
            "DWG-MPG-13 3D 6-DOF Space Frame, Asymmetric Plan Torsion & Biaxial AISC H1 Screen",
            render_mpg_space_frame_drawing(mpg_space_frame, standalone=False),
        ),
    ):
        _assert_clean_text(svg_text, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_text)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_text),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "hydraulics_acoustics_analysis_id": "AN-MPG-012A",
        "space_frame_analysis_id": "AN-MPG-013A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "hydraulics_and_acoustics_design_status": "TBD",
        "space_frame_design_status": "TBD",
        "hydraulics_and_acoustics": {
            "hose_wave_speed_bled_mps": round(float(ha_sum["hoseWaveSpeedBled_mps"]), 2),
            "branch_reflection_period_ms": round(float(ha_sum["branchReflectionPeriod_ms"]), 2),
            "branch_joukowsky_surge_mpa": round(float(ha_sum["branchJoukowskySurge_MPa"]), 3),
            "estop_15ms_peak_mpa": round(float(ha_sum["estopSlam15msPeakPressure_MPa"]), 3),
            "soft_close_150ms_peak_mpa": round(float(ha_sum["softClose150msPeakPressure_MPa"]), 3),
            "soft_close_surge_reduction_pct": round(float(ha_sum["softCloseReducesSurge_pct"]), 2),
            "all_transients_within_25mpa_hose": bool(ha_sum["allTransientsWithin25MPaHoseRating"]),
            "zero_rebound_cavitation": bool(ha_sum["zeroReboundCavitationAcrossCases"]),
            "air_10pct_bulk_modulus_drop_pct": round(float(ha_sum["air10PctBulkModulusDrop_pct"]), 2),
            "all_pressures_exceed_skin_injection": bool(ha_sum["allPressuresExceedSkinInjectionThreshold"]),
            "max_skin_injection_ratio": round(float(ha_sum["maxFluidInjectionThresholdRatio"]), 2),
            "max_dn16_whip_thrust_n": round(float(ha_sum["maxDn16HoseWhipThrust_N"]), 1),
            "whip_tether_min_sf": round(float(ha_sum["whipTetherMinSafetyRatio"]), 3),
            "pre_isolation_spill_l": round(float(sp["preIsolationSpillVolume_L"]), 3),
            "drip_pan_volume_l": round(float(sp["secondaryDripPanVolume_L"]), 1),
            "spill_contained_in_drip_pan": bool(ha_sum["preIsolationSpillContainedInDripPan"]),
            "loto_trapped_energy_j": round(float(ha_sum["lotoTrappedElasticEnergy_J"]), 2),
            "loto_zero_pressure_bleed_ml": round(float(sp["lotoZeroPressureBleedVolume_mL"]), 2),
            "open_rigid_fails_daytime_7p5m": bool(ha_sum["openRigidFailsDaytime60dBAAt7p5m"]),
            "open_rigid_fails_nighttime_15m": bool(ha_sum["openRigidFailsNighttime50dBAAt15m"]),
            "shroud_50mm_insertion_loss_dba": round(float(ha_sum["shroud50mmInsertionLoss_dBA"]), 2),
            "shroud_50mm_passes_nighttime_7p5m": bool(ha_sum["shroud50mmPassesNighttime50dBAAt7p5m"]),
            "shroud_50mm_passes_nighttime_15m": bool(ha_sum["shroud50mmPassesNighttime50dBAAt15m"]),
            "required_shroud_louver_area_m2": round(float(ha_sum["requiredShroudLouverFreeArea_m2"]), 4),
            "transient_cases": [
                {
                    "case_id": str(tc["caseId"]),
                    "label": str(tc["label"]),
                    "valve_close_ms": round(float(tc["valveCloseTime_ms"]), 1),
                    "free_air_pct": round(float(tc["freeAirFractionAtm_pct"]), 1),
                    "peak_port_mpa": round(float(tc["peakPortPressure_MPa"]), 3),
                    "min_cyl_mpa": round(float(tc["minReboundPressure_MPa"]), 3),
                    "relief_activated": bool(tc["reliefValveActivated"]),
                    "cavitated": bool(tc["cavitatedOnRebound"]),
                    "pallet_decel_g": round(float(tc["palletPeakDeceleration_g"]), 3),
                    "pallet_overshoot_mm": round(float(tc["palletStopOvershoot_mm"]), 2),
                    "hose_working_sf": round(float(tc["hoseWorkingPressureSafetyRatio"]), 2),
                }
                for tc in ht["transientCases"]
            ],
            "whip_cases": [
                {
                    "state_id": str(wc["stateId"]),
                    "pressure_mpa": round(float(wc["pressure_MPa"]), 3),
                    "injection_ratio": round(float(wc["fluidInjectionThresholdRatio"]), 2),
                    "pinhole_jet_mps": round(float(wc["pinhole1mmJetVelocity_mps"]), 1),
                    "dn16_whip_thrust_n": round(float(wc["fullBoreDn16WhipThrust_N"]), 1),
                    "tether_sf": round(float(wc["whipCheckTetherSafetyRatio"]), 3),
                }
                for wc in whip["pressureStateCases"]
            ],
            "acoustic_configs": [
                {
                    "config_id": str(cfg["configId"]),
                    "label": str(cfg["label"]),
                    "source_lwa_dba": round(float(cfg["hpuSoundPower_dBA"]), 2),
                    "insertion_loss_dba": round(float(cfg["insertionLossVsOpenRigid_dBA"]), 2),
                    "spl_1m_dba": round(float(cfg["operator1m_dBA"]), 2),
                    "spl_7p5m_dba": round(float(cfg["lotLine7p5m_dBA"]), 2),
                    "spl_15m_dba": round(float(cfg["residence15m_dBA"]), 2),
                    "spl_30m_dba": round(float(cfg["street30m_dBA"]), 2),
                    "passes_day_60_7p5m": bool(cfg["meetsDaytime60dBAAt7p5m"]),
                    "passes_night_50_7p5m": bool(cfg["meetsNighttime50dBAAt7p5m"]),
                    "passes_night_50_15m": bool(cfg["meetsNighttime50dBAAt15m"]),
                    "passes_cooling_vent": bool(cfg["meetsSummerCoolingVentilation"]),
                }
                for cfg in ac["mitigationConfigurations"]
            ],
        },
        "space_frame_3d": {
            "models_evaluated": int(sf_sum["modelsEvaluated"]),
            "all_equilibrium_verified": bool(sf_sum["allEquilibriumResidualsVerified"]),
            "max_equilibrium_residual_n": float(sf_sum["maxEquilibriumResidualAcrossModels_N"]),
            "parity_2d_to_3d_verified": bool(sf_sum["parity2dTo3dVerified"]),
            "parity_2d_drift_mm": round(float(par["anMpg006aDrift2d_mm"]), 4),
            "parity_3d_drift_mm": round(float(par["symmetric3dDrift_mm"]), 4),
            "parity_relative_error": float(par["relativeDriftError"]),
            "rear_only_2l_dmax_davg": round(float(sf_sum["rearOnly2l3bDeltaMaxOverDeltaAvg"]), 4),
            "rear_only_4l_dmax_davg": round(float(sf_sum["rearOnly4l2bDeltaMaxOverDeltaAvg"]), 4),
            "cbox_2l_dmax_davg": round(float(sf_sum["cBox2l3bDeltaMaxOverDeltaAvg"]), 4),
            "cbox_4l_dmax_davg": round(float(sf_sum["cBox4l2bDeltaMaxOverDeltaAvg"]), 4),
            "cbox_2l_twist_reduction": round(float(sf_sum["cBox2l3bRoofTwistReductionFactor"]), 2),
            "cbox_4l_twist_reduction": round(float(sf_sum["cBox4l2bRoofTwistReductionFactor"]), 2),
            "cbox_2l_y_drift_reduction": round(float(sf_sum["cBox2l3bYDriftReductionFactor"]), 2),
            "cbox_4l_y_drift_reduction": round(float(sf_sum["cBox4l2bYDriftReductionFactor"]), 2),
            "cbox_2l_front_moment_reduction": round(float(sf_sum["cBox2l3bFrontBaseMomentReductionFactor"]), 2),
            "cbox_4l_front_moment_reduction": round(float(sf_sum["cBox4l2bFrontBaseMomentReductionFactor"]), 2),
            "cbox_2l_passes_h400_and_aisc": bool(sf_sum["cBox2l3bPassesHOver400AndAisc"]),
            "cbox_4l_passes_h400_and_aisc": bool(sf_sum["cBox4l2bPassesHOver400AndAisc"]),
            "cbox_2l_added_steel_kg": round(float(sf_sum["cBox2l3bAddedBracingSteel_kg"]), 1),
            "cbox_4l_added_steel_kg": round(float(sf_sum["cBox4l2bAddedBracingSteel_kg"]), 1),
            "models": [
                {
                    "config_id": str(m["configId"]),
                    "config_label": str(m["configLabel"]),
                    "topology_id": str(m["topologyId"]),
                    "levels": int(m["levels"]),
                    "bays": int(m["bays"]),
                    "free_dofs": int(m["freeDofCount"]),
                    "steel_mass_kg": round(float(m["totalSteelMass_kg"]), 1),
                    "front_x_mm": round(float(m["torsionalIrregularity"]["frontRoofDriftX_mm"]), 4),
                    "rear_x_mm": round(float(m["torsionalIrregularity"]["rearRoofDriftX_mm"]), 4),
                    "dmax_davg": round(float(m["torsionalIrregularity"]["deltaMaxOverDeltaAvg"]), 4),
                    "asce7_class": str(m["torsionalIrregularity"]["asce7Table12_3_1Class"]),
                    "ax_amp": round(float(m["torsionalIrregularity"]["torsionalAmplificationAx"]), 4),
                    "twist_mrad": round(float(m["torsionalIrregularity"]["roofPlanTwist_mrad"]), 4),
                    "max_drift_x_mm": round(float(m["biaxialDriftEnvelope"]["maxRoofDriftX_mm"]), 4),
                    "max_drift_y_mm": round(float(m["biaxialDriftEnvelope"]["maxRoofDriftY_mm"]), 4),
                    "drift_denom_y": round(float(m["biaxialDriftEnvelope"]["driftDenominatorY"]), 1),
                    "meets_h400_both": bool(m["biaxialDriftEnvelope"]["meetsHOver400BothAxes"]),
                    "front_col_ir": round(float(m["biaxialAiscColumnScreen"]["frontGoverningIR"]), 4),
                    "rear_col_ir": round(float(m["biaxialAiscColumnScreen"]["rearGoverningIR"]), 4),
                    "brace_ir": round(float(m["biaxialAiscColumnScreen"]["governingBraceIR"]), 4),
                    "meets_aisc": bool(m["biaxialAiscColumnScreen"]["meetsBiaxialAiscScreen"]),
                    "front_base_m_knm": round(float(m["baseplate3dReactions"]["frontMaxResultantMoment_Nm"]) / 1000.0, 2),
                    "rear_base_uplift_kn": round(float(m["baseplate3dReactions"]["rearMaxUplift_N"]) / 1000.0, 2),
                    "rear_base_comp_kn": round(float(m["baseplate3dReactions"]["rearMaxCompression_N"]) / 1000.0, 2),
                }
                for m in sf_models_raw
            ],
        },
        "drawings": drawings_out,
    }


def _build_mpg01_dispatch_fire_carbon(
    *,
    mpg_dispatch_queue: dict[str, Any],
    mpg_fire_corrosion_carbon: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-014A/015A queueing & fire/corrosion/carbon block + DWG-MPG-14..15."""

    dq_sum = mpg_dispatch_queue["summary"]
    mg1 = mpg_dispatch_queue["mg1ParityCheck"]
    sr = mpg_dispatch_queue["summerRushPolicyComparison"]
    pols = sr["policies"]
    p_fifo = pols[0]
    p_cool = pols[3]

    fcc_sum = mpg_fire_corrosion_carbon["summary"]
    fr = mpg_fire_corrosion_carbon["fireResistanceScreen"]
    corr = mpg_fire_corrosion_carbon["corrosion20yrScreen"]
    emb = mpg_fire_corrosion_carbon["embodiedCarbonInventory"]
    cat_by_id = {c["corrosivityClass"]: c for c in corr["categories"]}

    fire_rows: list[dict[str, Any]] = []
    for mem in fr["members"]:
        for sc in mem["scenarios"]:
            for pr in sc["protections"]:
                r30 = bool(pr["survivesR30Prescriptive550C"]) if mem["memberId"] == "COLUMN_2L_HSS180" else bool(pr["survivesR30Structural"])
                r60 = bool(pr["survivesR60Prescriptive550C"]) if mem["memberId"] == "COLUMN_2L_HSS180" else bool(pr["survivesR60Structural"])
                fire_rows.append(
                    {
                        "member_id": str(mem["memberId"]),
                        "member_label": str(mem["label"]),
                        "am_over_v": round(float(mem["sectionFactorAmOverV_1_m"]), 2),
                        "theta_cr_c": round(float(mem["criticalStructuralTemp_C"]), 2),
                        "fire_id": str(sc["fireId"]),
                        "fire_label": str(sc["fireLabel"]),
                        "protection_id": str(pr["protectionId"]),
                        "protection_label": str(pr["protectionLabel"]),
                        "peak_temp_c": round(float(pr["peakSteelTemp_C"]), 2),
                        "time_550c_min": None if pr["timeToPrescriptive550C_min"] is None else round(float(pr["timeToPrescriptive550C_min"]), 2),
                        "time_fail_min": None if pr["timeToStructuralFailure_min"] is None else round(float(pr["timeToStructuralFailure_min"]), 2),
                        "r30_pass": r30,
                        "r60_pass": r60,
                    }
                )

    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_text in (
        (
            "DWG-MPG-14",
            MPG_DISPATCH_QUEUE_DRAWING_FILE,
            "DWG-MPG-14 Stochastic Queueing, Street Spillback & 45 C Thermal-Dispatch Trade Study",
            render_mpg_dispatch_queue_drawing(mpg_dispatch_queue, standalone=False),
        ),
        (
            "DWG-MPG-15",
            MPG_FIRE_CORROSION_CARBON_DRAWING_FILE,
            "DWG-MPG-15 EN 1993-1-2 Fire Resistance, 20-Yr Road-Salt Corrosion & Embodied Carbon",
            render_mpg_fire_corrosion_carbon_drawing(mpg_fire_corrosion_carbon, standalone=False),
        ),
    ):
        _assert_clean_text(svg_text, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_text)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_text),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "dispatch_queue_analysis_id": "AN-MPG-014A",
        "fire_corrosion_carbon_analysis_id": "AN-MPG-015A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "dispatch_queue_design_status": "TBD",
        "fire_corrosion_carbon_design_status": "TBD",
        "dispatch_queue": {
            "mg1_parity_verified": bool(dq_sum["mg1PollaczekKhinchineParityVerified"]),
            "mg1_wq_analytical_s": round(float(mg1["analyticalPollaczekKhinchineWq_s"]), 3),
            "mg1_wq_sim_s": round(float(mg1["simulatedMeanQueueWaitWq_s"]), 3),
            "mg1_wq_rel_error": float(mg1["relativePollaczekKhinchineWqError"]),
            "littles_law_ratio": float(dq_sum["littlesLawRatio"]),
            "two_level_rate_p95_180_vph": round(float(dq_sum["twoLevelSustainableRateP95Under180s_veh_per_hr"]), 1),
            "two_level_rate_p95_300_vph": round(float(dq_sum["twoLevelSustainableRateP95Under300s_veh_per_hr"]), 1),
            "four_level_rate_p95_300_vph": round(float(dq_sum["fourLevelSustainableRateP95Under300s_veh_per_hr"]), 1),
            "summer_passive_fifo_lockouts": int(p_fifo["totalThermalInhibitsAcrossReps"]),
            "summer_passive_fifo_p95_s": round(float(dq_sum["summer45cPassiveFifoP95Wait_s"]), 2),
            "summer_passive_fifo_max_oil_c": round(float(dq_sum["summer45cPassiveFifoMaxOilTemp_C"]), 2),
            "summer_active_cooler_lockouts": int(p_cool["totalThermalInhibitsAcrossReps"]),
            "summer_active_cooler_p95_s": round(float(dq_sum["summer45cActiveCoolerPreposP95Wait_s"]), 2),
            "summer_active_cooler_max_oil_c": round(float(dq_sum["summer45cActiveCoolerPreposMaxOilTemp_C"]), 2),
            "summer_active_cooler_p95_reduction_pct": round(float(dq_sum["summer45cActiveCoolerPreposP95Reduction_pct"]), 2),
            "sweep_2l": [
                {
                    "rate_vph": round(float(r["arrivalRate_veh_per_hr"]), 1),
                    "rho": round(float(r["utilizationRho"]), 4),
                    "mean_wait_s": round(float(r["meanTotalCustomerWait_s"]), 2),
                    "p50_wait_s": round(float(r["p50CustomerWait_s"]), 2),
                    "p95_wait_s": round(float(r["p95CustomerWait_s"]), 2),
                    "spill_k1_pct": round(float(r["spillbackProbApron1_pct"]), 2),
                    "spill_k2_pct": round(float(r["spillbackProbApron2_pct"]), 2),
                    "spill_k3_pct": round(float(r["spillbackProbApron3_pct"]), 2),
                    "meets_180": bool(r["meetsP95Under180sSla"]),
                    "meets_300": bool(r["meetsP95Under300sSla"]),
                }
                for r in mpg_dispatch_queue["arrivalRateSweep2L3B"]
            ],
            "sweep_4l": [
                {
                    "rate_vph": round(float(r["arrivalRate_veh_per_hr"]), 1),
                    "rho": round(float(r["utilizationRho"]), 4),
                    "mean_wait_s": round(float(r["meanTotalCustomerWait_s"]), 2),
                    "p50_wait_s": round(float(r["p50CustomerWait_s"]), 2),
                    "p95_wait_s": round(float(r["p95CustomerWait_s"]), 2),
                    "spill_k1_pct": round(float(r["spillbackProbApron1_pct"]), 2),
                    "spill_k2_pct": round(float(r["spillbackProbApron2_pct"]), 2),
                    "spill_k3_pct": round(float(r["spillbackProbApron3_pct"]), 2),
                    "meets_300": bool(r["meetsP95Under300sSla"]),
                }
                for r in mpg_dispatch_queue["arrivalRateSweep4L2B"]
            ],
            "summer_policies": [
                {
                    "policy_id": str(p["policyId"]),
                    "label": str(p["label"]),
                    "cooler_ua_w_k": round(float(p["coolerUa_W_K"]), 1),
                    "mean_mech_s": round(float(p["meanMechanicalService_s"]), 2),
                    "mean_wait_s": round(float(p["meanTotalCustomerWait_s"]), 2),
                    "p95_wait_s": round(float(p["p95CustomerWait_s"]), 2),
                    "max_oil_c": round(float(p["maxPeakOilTemp_C"]), 2),
                    "lockouts": int(p["totalThermalInhibitsAcrossReps"]),
                    "mean_cool_pause_s": round(float(p["meanCoolingPausePerRush_s"]), 1),
                    "spill_k1_pct": round(float(p["spillbackProbApron1_pct"]), 2),
                    "spill_k3_pct": round(float(p["spillbackProbApron3_pct"]), 2),
                }
                for p in pols
            ],
        },
        "fire_corrosion_carbon": {
            "rk4_parity_verified": bool(fcc_sum["rk4ConvectiveAnalyticalParityVerified"]),
            "rk4_max_error_k": float(fcc_sum["rk4MaxAnalyticalError_K"]),
            "bare_pallet_ev_min": round(float(fcc_sum["barePalletEvRunawayCollapse_min"]), 2),
            "bare_pallet_iso_min": round(float(fcc_sum["barePalletIso834Collapse_min"]), 2),
            "bare_pallet_ice_min": round(float(fcc_sum["barePalletIceCarCollapse_min"]), 2),
            "bare_4l_iso_min": round(float(fcc_sum["bare4lColumnIso834Collapse_min"]), 2),
            "bare_4l_ev_min": round(float(fcc_sum["bare4lColumnEvRunawayCollapse_min"]), 2),
            "intumescent_4l_iso_min": round(float(fcc_sum["intumescent1p5mm4lColumnIso834Collapse_min"]), 2),
            "board_25mm_r60_both_columns": bool(fcc_sum["board25mmAchievesR60BothColumns"]),
            "hdg_85um_c4_yr": round(float(cat_by_id["C4"]["hdg85umZincDepletionLife_yr"]), 2),
            "hdg_85um_c5_yr": round(float(fcc_sum["hdg85umLifeInC5_yr"]), 2),
            "bare_c5_2l_wall_loss_pct": round(float(fcc_sum["bareC5Splash20yr2lWallLoss_pct"]), 2),
            "rc_deck_co2_per_stall_kg": round(float(emb["benchmarks"]["conventionalRcParkingDeck_kgCO2e_per_stall"]), 1),
            "surface_asphalt_co2_per_stall_kg": round(float(emb["benchmarks"]["conventionalSurfaceAsphaltLot_kgCO2e_per_stall"]), 1),
            "fire_matrix": fire_rows,
            "corrosion_classes": [
                {
                    "class_id": str(c["corrosivityClass"]),
                    "label": str(c["label"]),
                    "bare_gen_mm": round(float(c["bareGeneral20yrWallLoss_mm"]), 3),
                    "bare_splash_mm": round(float(c["bareSplashZone20yrWallLoss_mm"]), 3),
                    "col2_wall_loss_pct": round(float(c["memberImpacts"][0]["bareSplash20yrWallLoss_pct"]), 2),
                    "col4_wall_loss_pct": round(float(c["memberImpacts"][1]["bareSplash20yrWallLoss_pct"]), 2),
                    "col2_cap_loss_pct": round(float(c["memberImpacts"][0]["aiscCapacityLoss_pct"]), 2),
                    "hdg_85um_yr": round(float(c["hdg85umZincDepletionLife_yr"]), 2),
                    "epoxy_repaints": int(c["epoxy240umRepaintsIn20yr"]),
                    "duplex_required": bool(c["requiresDuplexHdgPlusEpoxyFor20yr"]),
                }
                for c in corr["categories"]
            ],
            "carbon_configs": [
                {
                    "config_id": str(cfg["configId"]),
                    "label": str(cfg["label"]),
                    "stalls": int(cfg["netStalls"]),
                    "total_steel_kg": round(float(cfg["totalSteelMass_kg"]), 1),
                    "slab_m3": round(float(cfg["slabConcreteVolume_m3"]), 2),
                    "land_m2_per_stall": round(float(cfg["landAreaPerStall_m2"]), 2),
                    "land_density_gain": round(float(cfg["landDensityGainVsSurfaceLot"]), 2),
                    "eaf_co2_per_stall_kg": round(float(cfg["eafCarbonPerStall_kgCO2e"]), 1),
                    "bof_co2_per_stall_kg": round(float(cfg["bofCarbonPerStall_kgCO2e"]), 1),
                    "eaf_savings_vs_rc_pct": round(float(cfg["eafSavingsVsRcParkingDeck_pct"]), 2),
                    "bof_savings_vs_rc_pct": round(float(cfg["bofSavingsVsRcParkingDeck_pct"]), 2),
                }
                for cfg in emb["configurations"]
            ],
        },
        "drawings": drawings_out,
    }


def _build_mpg01_ergonomics_power_ev(
    *,
    mpg_vehicle_ergonomics: dict[str, Any],
    mpg_power_blackout_ev: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-016A/017A vehicle ergonomics & blackout/LFP/PV/EVSE block + DWG-MPG-16..17."""

    ve_sum = mpg_vehicle_ergonomics["summary"]
    pbe_sum = mpg_power_blackout_ev["summary"]
    pv_scr = mpg_power_blackout_ev["rooftopPvAndStandbyScreen"]

    ack_by_pv = {
        (str(p["portalId"]), str(v["vehicleId"])): v
        for p in mpg_vehicle_ergonomics["ackermannSweptPathScreen"]["portals"]
        for v in p["vehicles"]
    }
    portal_matrix: list[dict[str, Any]] = []
    for p in mpg_vehicle_ergonomics["portalAndDoorEgressScreen"]["portals"]:
        pid = str(p["portalId"])
        plabel = str(p["label"])
        clear_mm = round(float(p["clearPortalWidth_mm"]), 1)
        for ev in p["evaluations"]:
            vid = str(ev["vehicleId"])
            ack = ack_by_pv[(pid, vid)]
            portal_matrix.append(
                {
                    "portal_id": pid,
                    "portal_label": plabel,
                    "clear_portal_mm": clear_mm,
                    "vehicle_id": vid,
                    "left_unfolded_mm": round(float(ev["centeredLeftUnfoldedClearance_mm"]), 1),
                    "right_unfolded_mm": round(float(ev["centeredRightUnfoldedClearance_mm"]), 1),
                    "left_folded_mm": round(float(ev["centeredLeftFoldedClearance_mm"]), 1),
                    "clears_unfolded": bool(ev["clearsUnfoldedCentered"]),
                    "bay0_fwd_door_gap_mm": round(float(ev["bay0ForwardDriverDoorGap_mm"]), 1),
                    "bay0_rev_door_gap_mm": round(float(ev["bay0ReverseInteriorDoorGap_mm"]), 1),
                    "fwd_aisle_m": round(float(ack["forwardMinAisleBuffered_m"]), 3),
                    "rev_aisle_m": round(float(ack["reverseMinAisleBuffered_m"]), 3),
                    "rev_aisle_saving_m": round(float(ack["aisleReductionByReversing_m"]), 3),
                    "rev_fits_6p5m": bool(ack["reverseFits6p5mAisle"]),
                }
            )

    ramp_matrix: list[dict[str, Any]] = []
    for r in mpg_vehicle_ergonomics["entryRampAndBreakoverScreen"]["ramps"]:
        for ev in r["evaluations"]:
            ramp_matrix.append(
                {
                    "ramp_id": str(r["rampId"]),
                    "ramp_label": str(r["label"]),
                    "ramp_length_m": round(float(r["rampLength_m"]), 2),
                    "max_grade_pct": round(float(r["maxGrade_pct"]), 2),
                    "vehicle_id": str(ev["vehicleId"]),
                    "front_clearance_mm": round(float(ev["minFrontOverhangClearance_mm"]), 2),
                    "underbody_clearance_mm": round(float(ev["minUnderbodyBreakoverClearance_mm"]), 2),
                    "roof_clearance_mm": round(float(ev["minLowerDeckRoofClearance_mm"]), 2),
                    "front_clears": bool(ev["frontClears"]),
                    "underbody_clears": bool(ev["underbodyClears"]),
                    "ev_battery_puncture_risk": bool(ev["evBatteryPunctureRiskFlag"]),
                }
            )

    chock_matrix: list[dict[str, Any]] = []
    for vs in mpg_vehicle_ergonomics["curbImpactAndChockClimbScreen"]["vehicleClimbSummaries"]:
        for sc in vs["impactSpeedCases"]:
            chock_matrix.append(
                {
                    "vehicle_id": str(vs["vehicleId"]),
                    "climb_threshold_mps": round(float(vs["climbThreshold_mps"]), 3),
                    "climb_threshold_kph": round(float(vs["climbThreshold_kph"]), 2),
                    "speed_mps": round(float(sc["speed_mps"]), 2),
                    "speed_kph": round(float(sc["speed_kph"]), 2),
                    "climbs_chock": bool(sc["climbsOver90mmChock"]),
                    "impact_force_kn": round(float(sc["chockImpactPeakForce_kN"]), 2),
                    "m12_sf": round(float(sc["m12PairShearSafetyFactor"]), 2),
                    "residual_energy_kj": round(float(sc["residualPostClimbEnergy_kJ"]), 3),
                    "rear_bumper_force_kn": round(float(sc["rearBumperPeakForce_kN"]), 2),
                    "rear_bumper_decel_g": round(float(sc["rearBumperDecel_g"]), 2),
                }
            )

    evac_tiers: list[dict[str, Any]] = []
    for cfg in mpg_power_blackout_ev["blackoutEvacuationScreen"]["configurations"]:
        for tier in cfg["backupTiers"]:
            evac_tiers.append(
                {
                    "config_id": str(cfg["configId"]),
                    "config_label": str(cfg["label"]),
                    "capacity_vehicles": int(cfg["capacityVehicles"]),
                    "bfs_moves": int(cfg["bfsMoves"]["totalMoves"]),
                    "evac_dc_kwh": round(float(cfg["totalEvacDcEnergy_kWh"]), 4),
                    "total_evac_min": round(float(cfg["totalEvacTimeWithDriverExits_min"]), 2),
                    "backup_tier_id": str(tier["backupTierId"]),
                    "backup_label": str(tier["label"]),
                    "usable_kwh": round(float(tier["usableBackupEnergy_kWh"]), 2),
                    "rescued": int(tier["vehiclesRescued"]),
                    "trapped": int(tier["vehiclesTrapped"]),
                    "evacuates_100pct": bool(tier["evacuates100Pct"]),
                    "full_evacs": int(tier["fullEvacuationsSupported"]),
                    "standby_sleep_h": round(float(tier["postEvacStandbySleep60W_h"]), 1),
                }
            )

    drawings_out: list[dict[str, Any]] = []
    for dwg_id, fname, title, svg_text in (
        (
            "DWG-MPG-16",
            MPG_VEHICLE_ERGONOMICS_DRAWING_FILE,
            "DWG-MPG-16 Vehicle Portal Pinch, Ackermann Swept Path, EV Ramp Breakover & Chock Climb",
            render_mpg_vehicle_ergonomics_drawing(mpg_vehicle_ergonomics, standalone=False),
        ),
        (
            "DWG-MPG-17",
            MPG_POWER_BLACKOUT_EV_DRAWING_FILE,
            "DWG-MPG-17 Grid-Blackout Evacuation, Shared 96 V LFP Peak-Shaving, Rooftop PV & EV Charging",
            render_mpg_power_blackout_ev_drawing(mpg_power_blackout_ev, standalone=False),
        ),
    ):
        _assert_clean_text(svg_text, fname, forbid_external_urls=True)
        root_svg = ET.fromstring(svg_text)
        drawings_out.append(
            {
                "drawing_id": dwg_id,
                "filename": fname,
                "title": title,
                "width": int(root_svg.attrib["width"]),
                "height": int(root_svg.attrib["height"]),
                "elements": _parse_mpg_svg_elements(svg_text),
            }
        )

    return {
        "platform": "OCE-MPG-01",
        "vehicle_ergonomics_analysis_id": "AN-MPG-016A",
        "power_blackout_ev_analysis_id": "AN-MPG-017A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "vehicle_ergonomics_design_status": "TBD",
        "power_blackout_ev_design_status": "TBD",
        "vehicle_ergonomics": {
            "ramp_parity_verified": bool(ve_sum["rampAnalyticalParityVerified"]),
            "ramp_max_error_m": float(ve_sum["rampMaxAnalyticalError_m"]),
            "ackermann_parity_verified": bool(ve_sum["ackermannRadiusParityVerified"]),
            "ackermann_max_error_m": float(ve_sum["ackermannMaxRadiusError_m"]),
            "baseline_2l_mirror_pinch_count": int(ve_sum["baseline2LUnfoldedMirrorPinchCount"]),
            "baseline_2l_max_suv_left_mirror_mm": round(float(ve_sum["baseline2LMaxSuvLeftCylMirrorClearance_mm"]), 1),
            "mitigated_2800_all_clear_unfolded": bool(ve_sum["mitigated2800AllVehiclesClearUnfoldedMirrors"]),
            "bay0_fwd_max_suv_door_gap_mm": round(float(ve_sum["bay0ForwardMaxSuvDoorGap_mm"]), 1),
            "bay0_rev_max_suv_door_gap_mm": round(float(ve_sum["bay0ReverseMaxSuvDoorGap_mm"]), 1),
            "stub_ramp_0p60m_ev_battery_mm": round(float(ve_sum["stubRamp0p60mEvBatteryClearance_mm"]), 2),
            "dual_transition_2p00m_ev_underbody_mm": round(float(ve_sum["dualTransition2p00mEvMinUnderbody_mm"]), 2),
            "standard_ramp_1p50m_passes_all": bool(ve_sum["standardRamp1p50mPassesAllVehicles"]),
            "baseline_2l_fwd_max_suv_aisle_m": round(float(ve_sum["baseline2LForwardMaxSuvAisle_m"]), 3),
            "baseline_2l_rev_max_suv_aisle_m": round(float(ve_sum["baseline2LReverseMaxSuvAisle_m"]), 3),
            "mitigated_2800_rev_max_suv_aisle_m": round(float(ve_sum["mitigated2800ReverseMaxSuvAisle_m"]), 3),
            "max_suv_chock_climb_mps": round(float(ve_sum["maxSuvChock90mmClimbThreshold_mps"]), 3),
            "max_suv_chock_climb_kph": round(float(ve_sum["maxSuvChock90mmClimbThreshold_kph"]), 2),
            "chock_pair_m12_capacity_kn": round(float(ve_sum["chockPairM12ShearCapacity_kN"]), 3),
            "sub_climb_1p2mps_max_suv_m12_sf": round(float(ve_sum["subClimb1p2mpsMaxSuvM12SafetyFactor"]), 2),
            "pedal_error_4mps_max_suv_residual_kj": round(float(ve_sum["pedalError4mpsMaxSuvResidualEnergy_kJ"]), 3),
            "rear_bumper_recommended": bool(ve_sum["rearStructuralBumperRecommended"]),
            "vehicles": [
                {
                    "vehicle_id": str(v["vehicleId"]),
                    "label": str(v["label"]),
                    "length_m": round(float(v["length_m"]), 2),
                    "body_width_m": round(float(v["bodyWidth_m"]), 2),
                    "mirror_width_m": round(float(v["mirrorWidth_m"]), 2),
                    "height_m": round(float(v["height_m"]), 2),
                    "wheelbase_m": round(float(v["wheelbase_m"]), 2),
                    "ground_clearance_m": round(float(v["groundClearance_m"]), 3),
                    "mass_kg": round(float(v["mass_kg"]), 1),
                    "has_hv_battery": bool(v["hasUnderbodyHvBattery"]),
                }
                for v in mpg_vehicle_ergonomics["vehicleArchetypes"]
            ],
            "portal_matrix": portal_matrix,
            "ramp_matrix": ramp_matrix,
            "chock_matrix": chock_matrix,
        },
        "power_blackout_ev": {
            "evac_parity_verified": bool(pbe_sum["evacuationEnergyParityVerified"]),
            "lfp_parity_verified": bool(pbe_sum["lfpQuadraticParityVerified"]),
            "lfp_max_power_residual_w": float(pbe_sum["lfpMaxPowerResidual_W"]),
            "two_level_evac_moves": int(pbe_sum["twoLevelEvacTotalMoves"]),
            "four_level_evac_moves": int(pbe_sum["fourLevelEvacTotalMoves"]),
            "two_level_manual_rescued": int(pbe_sum["twoLevelManualRescuedOfFive"]),
            "four_level_manual_rescued": int(pbe_sum["fourLevelManualRescuedOfSeven"]),
            "two_level_evac_dc_kwh": round(float(pbe_sum["twoLevelEvacDcEnergy_kWh"]), 4),
            "four_level_evac_dc_kwh": round(float(pbe_sum["fourLevelEvacDcEnergy_kWh"]), 4),
            "shared_lfp_evacs_2l": int(pbe_sum["sharedLfp30kWhEvacuations2L"]),
            "shared_lfp_evacs_4l": int(pbe_sum["sharedLfp30kWhEvacuations4L"]),
            "residential_230v_dol_drop_pct": round(float(pbe_sum["residential230vDolVoltageDrop_pct"]), 3),
            "residential_230v_16a_lfp_drop_pct": round(float(pbe_sum["residential230v16aWithLfpVoltageDrop_pct"]), 3),
            "lfp_seq_peak_current_a": round(float(pbe_sum["lfpSequentialPeakCurrent_A"]), 2),
            "lfp_seq_peak_c_rate": round(float(pbe_sum["lfpSequentialPeakCRate"]), 4),
            "rooftop_pv_kwp": round(float(pbe_sum["rooftopPvNameplate_kWp"]), 2),
            "pv_column_load_increase_pct": round(float(pbe_sum["pvInteriorColumnLoadIncrease_pct"]), 2),
            "aux_standby_share_always_on_pct": round(float(pv_scr["auxStandbyShareAlwaysOn_pct"]), 2),
            "sleep_mode_savings_pct": round(float(pbe_sum["sleepModeEnergySavings_pct"]), 2),
            "temperate_daily_ev_surplus_sleep_kwh": round(float(pbe_sum["temperate4p5PshDailyEvSurplusSleep_kWh"]), 2),
            "dynamic_32a_overnight_per_stall_kwh": round(float(pbe_sum["dynamic32aOvernightPerStall_kWh"]), 2),
            "dynamic_63a_overnight_per_stall_kwh": round(float(pbe_sum["dynamic63aOvernightPerStall_kWh"]), 2),
            "evac_tiers": evac_tiers,
            "feeder_scenarios": [
                {
                    "scenario_id": str(f["scenarioId"]),
                    "label": str(f["label"]),
                    "voltage_v": round(float(f["supplyVoltage_V"]), 1),
                    "phases": int(f["phases"]),
                    "peak_current_a": round(float(f["peakGridCurrent_A"]), 2),
                    "steady_current_a": round(float(f["steadyGridCurrent_A"]), 2),
                    "voltage_drop_pct": round(float(f["feederVoltageDrop_pct"]), 3),
                    "within_5pct": bool(f["withinFivePctVoltageDrop"]),
                    "fits_16a": bool(f["fitsResidential16ACircuit"]),
                }
                for f in mpg_power_blackout_ev["feederAndBessPeakShavingScreen"]["feederScenarios"]
            ],
            "pv_climates": [
                {
                    "climate_id": str(c["climateId"]),
                    "label": str(c["label"]),
                    "psh_h_day": round(float(c["peakSunHours_h_day"]), 1),
                    "daily_pv_kwh": round(float(c["dailyPvYield_kWh"]), 2),
                    "annual_pv_kwh": round(float(c["annualPvYield_kWh"]), 1),
                    "self_suff_always_on": round(float(c["selfSufficiencyRatioAlwaysOn"]), 3),
                    "self_suff_sleep": round(float(c["selfSufficiencyRatioSleepMode"]), 3),
                    "ev_surplus_always_on_kwh": round(float(c["dailyEvSurplusAlwaysOn_kWh"]), 2),
                    "ev_surplus_sleep_kwh": round(float(c["dailyEvSurplusSleepMode_kWh"]), 2),
                    "daily_ev_range_sleep_km": round(float(c["dailySolarEvRangeSleepMode_km"]), 1),
                    "net_positive": bool(c["netPositiveGarageOperation"]),
                }
                for c in pv_scr["climates"]
            ],
            "evse_cases": [
                {
                    "case_id": str(c["caseId"]),
                    "label": str(c["label"]),
                    "breaker_a": round(float(c["feederBreaker_A"]), 1),
                    "dynamic_curtailment": bool(c["dynamicCurtailmentEnabled"]),
                    "peak_power_kw": round(float(c["peakTotalPower_kW"]), 2),
                    "peak_current_a": round(float(c["peakFeederCurrent_A"]), 2),
                    "utilization_pct": round(float(c["feederUtilization_pct"]), 2),
                    "within_rating": bool(c["withinFeederRating"]),
                    "per_stall_avg_kw": round(float(c["perStallAvgPower_kW"]), 2),
                    "overnight_kwh": round(float(c["overnightEnergyPerStall_kWh"]), 2),
                    "overnight_range_km": round(float(c["overnightRangePerStall_km"]), 1),
                }
                for c in mpg_power_blackout_ev["movingPalletEvChargingScreen"]["feederLoadCases"]
            ],
        },
        "drawings": drawings_out,
    }


def _build_mpg01_interlock_v2(
    *,
    mpg_interlock_v2: dict[str, Any],
) -> dict[str, Any]:
    """Build compact, trace-free AN-MPG-018A Interlock v2 dual-channel HIL & model-check block + DWG-MPG-18."""

    s = mpg_interlock_v2["summary"]
    ts = mpg_interlock_v2["thresholdSync"]
    sa = ts["syntheticAssumptions"]
    mc = mpg_interlock_v2["modelCheck"]

    invariants_out: list[dict[str, Any]] = []
    for gen, items in (
        ("v1", mc["v1InvariantsRerunOnV2"]),
        ("v2", mc["v2Invariants"]),
    ):
        for inv in items:
            invariants_out.append(
                {
                    "invariant_id": str(inv["invariantId"]),
                    "generation": gen,
                    "title": str(inv["title"]).replace("NaN/Inf", "non-finite"),
                    "linked_requirements": [str(r) for r in inv["linkedRequirements"]],
                    "transitions_checked": int(inv["transitionsChecked"]),
                    "counterexamples_count": int(inv["counterexamplesCount"]),
                    "passed": bool(inv["passed"]),
                }
            )

    hil_out: list[dict[str, Any]] = []
    for sc in mpg_interlock_v2["hilScenarios"]:
        first_trip = sc["firstTripStep"]
        hil_out.append(
            {
                "scenario_id": str(sc["scenarioId"]),
                "title": str(sc["title"]),
                "config_preset": str(sc["configPreset"]),
                "steps_count": int(sc["stepsCount"]),
                "elapsed_ms": round(float(sc["elapsed_ms"]), 3),
                "first_trip_step": None if first_trip is None else int(first_trip),
                "final_state": str(sc["finalState"]),
                "final_permitted": bool(sc["finalPermitted"]),
                "final_reasons": [str(r) for r in sc["finalReasons"]],
                "max_arrest_drop_m": round(float(sc["maxArrestDrop_m"]), 6),
                "final_cooler_fan_command": bool(sc["finalCoolerFanCommand"]),
                "final_fan_stall_derate": bool(sc["finalFanStallDerate"]),
                "matches_expected": bool(sc["matchesExpected"]),
                "step_trace": [
                    {
                        "step": int(st["step"]),
                        "op": str(st["op"]),
                        "elapsed_ms": round(float(st["elapsed_ms"]), 3),
                        "state": str(st["state"]),
                        "permitted": bool(st["permitted"]),
                        "reasons": [str(r) for r in st["reasons"]],
                        "cooler_fan_command": bool(st["coolerFanCommand"]),
                        "fan_stall_derate": bool(st["fanStallDerate"]),
                    }
                    for st in sc["stepTrace"]
                ],
            }
        )

    svg_text = render_mpg_interlock_v2_drawing(mpg_interlock_v2, standalone=False)
    _assert_clean_text(svg_text, MPG_INTERLOCK_V2_DRAWING_FILE, forbid_external_urls=True)
    root_svg = ET.fromstring(svg_text)
    drawings_out = [
        {
            "drawing_id": "DWG-MPG-18",
            "filename": MPG_INTERLOCK_V2_DRAWING_FILE,
            "title": "DWG-MPG-18 Interlock v2 Dual-Channel 1oo2 HIL Fault Injection & 14-Invariant Model Check",
            "width": int(root_svg.attrib["width"]),
            "height": int(root_svg.attrib["height"]),
            "elements": _parse_mpg_svg_elements(svg_text),
        }
    ]

    return {
        "platform": "OCE-MPG-01",
        "analysis_id": "AN-MPG-018A",
        "status": STATUS_ID,
        "acceptance_status": "NOT_ASSESSED",
        "review_status": "UNREVIEWED",
        "physical_validation_performed": False,
        "fabrication_release": False,
        "commercial_distribution_in_scope": False,
        "safety_rated": False,
        "certification_status": "NOT_CERTIFIED_PL_SIL_TBD",
        "v2_setpoint_status": "TBD",
        "summary": {
            "all_thresholds_match_upstream": bool(s["allThresholdsMatchUpstream"]),
            "upstream_parameters_verified": int(s["upstreamParametersVerified"]),
            "total_invariants_passed": int(s["totalInvariantsPassed"]),
            "total_invariants_count": int(s["totalInvariantsCount"]),
            "total_transitions_checked": int(s["totalTransitionsChecked"]),
            "total_counterexamples_found": int(s["totalCounterexamplesFound"]),
            "hil_scenarios_passed": int(s["hilScenariosPassed"]),
            "hil_scenarios_total": int(s["hilScenariosTotal"]),
            "total_reason_codes_count": int(s["totalReasonCodesCount"]),
            "v2_added_reason_codes_count": int(s["v2AddedReasonCodesCount"]),
        },
        "synthetic_assumptions": {
            "oil_cold_resume_hysteresis_k": round(float(sa["oil_cold_resume_hysteresis_k"]), 3),
            "cooler_fan_on_c": round(float(sa["cooler_fan_on_c"]), 3),
            "cooler_fan_off_c": round(float(sa["cooler_fan_off_c"]), 3),
            "cooler_fan_stall_ms": round(float(sa["cooler_fan_stall_ms"]), 3),
            "derated_inhibit_c": round(float(sa["derated_inhibit_c"]), 3),
            "derated_resume_c": round(float(sa["derated_resume_c"]), 3),
        },
        "threshold_checks": [
            {
                "parameter": str(c["parameter"]),
                "v2_constant": round(float(c["v2Constant"]), 6),
                "upstream_value": round(float(c["upstreamValue"]), 6),
                "upstream_source": str(c["upstreamSource"]),
                "matched": bool(c["matched"]),
            }
            for c in ts["checks"]
        ],
        "invariants": invariants_out,
        "hil_scenarios": hil_out,
        "drawings": drawings_out,
    }


def _build_acms01_summary(
    root: Path,
    *,
    equipment_database: dict[str, Any] | None = None,
    equipment_catalog_report: dict[str, Any] | None = None,
    bunker_fleet: Any = None,
    supply_bundle: dict[str, Any] | None = None,
    ctl01_tbd_sizing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build compact, trace-free ACMS-01 system, supply & fleet summary."""

    gates, gate_counts = load_gates(root)
    _, matrix_counts, _ = load_matrix(root)
    interfaces = load_interfaces(root)
    p1 = run_pillar1_analysis(root)
    if supply_bundle is None:
        supply_bundle = build_supply_equipment_bundle(
            root,
            equipment_database=equipment_database,
            equipment_catalog_report=equipment_catalog_report,
            bunker_fleet=bunker_fleet,
        )

    ia = p1["interface_coverage_audit"]
    pin_check = p1["corpus_pin_verification"]
    adr0002 = p1["adr0002_clause_alignment"]
    c_sum = p1["contradiction_summary"]
    eng_contras = [
        {
            "id": str(item["id"]),
            "severity": str(item["severity"]),
            "status": str(item["status"]),
            "title": str(item["title"]),
        }
        for item in p1["contradictions"]
    ]
    v1 = supply_bundle["visual_1_materials_usgs"]
    v2 = supply_bundle["visual_2_pit_to_site"]
    v4 = supply_bundle["visual_4_equipment_matrix"]
    v5 = supply_bundle["visual_5_bootstrap_graph"]
    sup_contras = [
        {
            "id": str(item["id"]),
            "severity": str(item["severity"]),
            "title": str(item["title"]),
            "delta_summary": str(item["delta_summary"]),
            "epistemic_label": str(item["epistemic_label"]),
        }
        for item in v2["contradictions"]
    ]
    tier_counts = dict(v4["tier_counts"])
    tbd_all = ctl01_tbd_sizing if ctl01_tbd_sizing is not None else run_all_ctl01_tbd_sizing_cases(root)
    ctl01_tbd_rows = [
        {
            "case": case,
            "analysis_id": spec["analysis_id"],
            "target_design_inputs": spec["target_design_inputs"],
            "candidate_status": str(tbd_all[case]["results"]["proposedUnreviewedCandidate"]["candidateDesignInputStatus"]),
            "summary": str(tbd_all[case]["results"]["proposedUnreviewedCandidate"]["architectureSummary"]),
        }
        for case, spec in CTL01_TBD_CASE_SPECS.items()
    ]
    tier_a_pkg_rows = [
        {
            "equipment_id": str(hw["equipment_id"]),
            "hardware_package_dir": str(hw["hardware_package_dir"]),
            "concept_scad_path": str(hw["concept_scad_path"]),
            "bom_item_count": int(hw["bom_item_count"]),
            "analysis_id": str(hw["analysis_id"]),
            "headline_metric": str(hw["headline_metric"]),
            "surfaced_contradictions": list(hw["surfaced_contradictions"]),
            "screen_budget_exceeded": bool(hw.get("screen_budget_exceeded", False)),
        }
        for hw in v5.get("tier_a_hardware_packages", [])
    ]
    return {
        "verdict": str(supply_bundle["verdict"]),
        "bunker_habitable": False,
        "evidence_grades_present": ["C cited", "D asserted"],
        "gates_signed": int(gate_counts.get("signed", 0)),
        "gates_unsigned": int(gate_counts.get("unsigned", 0)),
        "gates_total": len(gates),
        "matrix_rows_total": sum(int(v) for v in matrix_counts.values()),
        "matrix_counts": {
            "MET": int(matrix_counts.get("MET", 0)),
            "PARTLY": int(matrix_counts.get("PARTLY", 0)),
            "NOT MET": int(matrix_counts.get("NOT MET", 0)),
        },
        "interface_register_rows": len(interfaces),
        "oce_interfaces_total": int(ia["oce_interface_count"]),
        "oce_interfaces_mapped": int(ia["mapped_count"]),
        "oce_interfaces_unmapped": int(ia["unmapped_count"]),
        "corpus_pins_matched": int(pin_check["matched_pins"]),
        "corpus_pins_total": int(pin_check["total_pins"]),
        "adr0002_all_clauses_aligned": bool(adr0002["all_clauses_aligned"]),
        "engineering_contradictions_count": len(eng_contras),
        "engineering_contradictions_failed": int(c_sum["failed"]),
        "engineering_contradictions": eng_contras,
        "supply_contradictions_count": len(sup_contras),
        "supply_contradictions": sup_contras,
        "dd03_materials_count": int(v1["material_count"]),
        "mineral_provinces_count": int(v1["province_count"]),
        "equipment_classes_count": int(v4["equipment_class_count"]),
        "p1_verification_rigs_count": int(v4["p1_rig_count"]),
        "tier_counts": {
            "Tier A": int(tier_counts.get("Tier A", 0)),
            "Tier B": int(tier_counts.get("Tier B", 0)),
            "Tier C": int(tier_counts.get("Tier C", 0)),
            "P-1 Rig": int(tier_counts.get("P-1 Rig", 0)),
        },
        "live_catalog_equipment_count": int(v5["live_equipment_count"]),
        "live_shop_tools_count": int(v5["tooling_count"]),
        "live_shared_parts_count": int(v5["shared_part_count"]),
        "usgs_archetype_banner": str(supply_bundle["usgs_archetype_banner"]),
        "ctl01_tbd_sizing_analyses": ctl01_tbd_rows,
        "tier_a_hardware_packages": tier_a_pkg_rows,
        "studio_links": [
            {
                "id": "supply",
                "title": "ACMS-01 Supply, Materials & Equipment Studio",
                "href": "acms-supply-equipment.html",
                "cli": "oce acms-supply",
                "summary": (
                    "Visuals 1-6: 17 DD03 materials, USGS regional archetypes, pit-to-site mass/energy "
                    "flows, SUP-C01..C03, metric site layout, 39+10 equipment matrix, live 17 tools + 26 "
                    "shared parts bootstrap graph, and 2D envelope comparator."
                ),
            },
            {
                "id": "engineering",
                "title": "ACMS-01 <-> OCE-CTL-01 Engineering Studio",
                "href": "acms-engineering.html",
                "cli": "oce acms-engineering",
                "summary": (
                    "Pillars 1-3: live OCE IF-* coverage audit, ENG-C01..C10 contradictions, TBD sweeps, "
                    "SF1/SF0 safety gate parity, T4 downhill stopping physics, and P-1 T10 1.35 m pinch "
                    "coordination replay."
                ),
            },
            {
                "id": "workcell",
                "title": "ACMS-01 Workcell & Corpus Studio",
                "href": "acms-workcell.html",
                "cli": "oce acms-workcell",
                "summary": (
                    "Study 1-2 interactive replays (9 service-bay and 5 room-assembly scenarios), "
                    "12-gate register, 28-row compliance matrix, 30/60-year cost floor ledger, and "
                    "61-row interface register."
                ),
            },
            {
                "id": "acms-v2-machines",
                "title": "ACMS-V2 Machine-First Engineering Studio",
                "href": "acms-v2-machines.html",
                "cli": "oce acms-v2 --studio",
                "summary": (
                    "4 Super-Machine platforms (M-EARTH, M-PRESS, M-SET open-web truss, M-SERVE), "
                    "V2 Mansion / V3 Compression-Arch Bunker / V4 Climbing Apartment compiler, "
                    "energy & active-MEP teardown, 11/11 contradiction closures, and 6-DOF compliant dynamics."
                ),
            },
        ],
    }


def _repo_metadata(root: Path) -> dict[str, Any]:
    from .acms_io import resolve_confined_file

    pyproject_path = resolve_confined_file(root, "pyproject.toml", missing_ok=False)
    assert pyproject_path is not None
    with pyproject_path.open("rb") as handle:
        project = tomllib.load(handle)
    deps = project.get("project", {}).get("dependencies", [])
    version = str(project.get("project", {}).get("version", "0.5.0"))
    scad_in_src = list((root / "src").rglob("*.scad")) if (root / "src").is_dir() else []
    data_files = project.get("tool", {}).get("setuptools", {}).get("data-files", {})
    scad_in_wheel = 0
    for patterns in data_files.values():
        for pattern in patterns:
            if any(ch in pattern for ch in "*?["):
                for matched in root.glob(pattern):
                    if matched.is_file() and matched.suffix.lower() == ".scad":
                        scad_in_wheel += 1
            elif pattern.lower().endswith(".scad") and (root / pattern).is_file():
                scad_in_wheel += 1
    tracked_scad_candidates = (
        sorted((root / "hardware/ctl01/cad").glob("*.scad"))
        + sorted((root / "hardware/mpg01/cad").glob("*.scad"))
        + [
            path
            for spec in (*ACMS_HARDWARE_PACKAGES, *ACMS_V2_HARDWARE_PACKAGES, *ACMS_V2_RIG_BENCH_PACKAGES)
            for path in sorted((root / spec.hardware_dir / "cad").glob("*.scad"))
        ]
        + sorted((root / "hardware/oce-exc-deep01/cad").glob("*.scad"))
        + sorted((root / "hardware/oce-quarry-plant01/cad").glob("*.scad"))
        + sorted((root / "hardware/oce-mine-underground01/cad").glob("*.scad"))
        + sorted((root / "hardware/bunker-multiscale/cad").glob("*.scad"))
        + sorted((root / "projects/bunker01/cad").glob("*.scad"))
        + sorted((root / "projects/acms01/cad").glob("*.scad"))
    )
    tracked_scad = [
        resolve_confined_file(root, p.relative_to(root).as_posix(), missing_ok=False)
        for p in tracked_scad_candidates
    ]
    schema_files = sorted((root / "schemas").glob("*.schema.json"))
    strict_schemas = 0
    for sp in schema_files:
        confined_sp = resolve_confined_file(root, sp.relative_to(root).as_posix(), missing_ok=False)
        assert confined_sp is not None
        doc = load_json(confined_sp)
        if doc.get("additionalProperties") is False:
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


def build_explorer_bundle(
    root: str | Path,
    *,
    precomputed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the pure-ASCII, host-path-free explorer bundle JSON document."""

    repo_root = Path(root)
    require_source_checkout(repo_root)
    data = _load_or_reuse_domain_data(repo_root, precomputed)
    meta = data.get("repo_metadata") or _repo_metadata(repo_root)

    analyses = data["analyses"]
    physics = data["physics"]
    powertrain = data["powertrain"]
    economics = data["economics"]
    bunker = data["bunker_result"]
    readiness = data["readiness"]
    wcb = data["workshop_campaign_bom"]
    eq_db = data["equipment_database"]
    eq_report = data["equipment_catalog_report"]
    mpg_mech = data["mpg_mechanics"]
    acms01_summary = data["acms01_summary"]

    showroom_geometries = {
        eq["equipment_id"]: {
            "default": eq["showroom_primitives"],
            "variants": eq.get("variant_overrides", {}),
        }
        for eq in eq_db["equipment"]
    }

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
    mpg_in = mpg_mech["normalizedInput"]

    bunker_energy = bunker["constructionEnergy"]
    unknown_pkg_count = sum(1 for row in bunker_energy["workPackages"] if row["estimateStatus"] == "UNKNOWN")
    unknown_fleet_count = sum(1 for row in bunker_energy["fleet"] if row["estimateStatus"] == "UNKNOWN")

    t1 = wcb["honest_two_tier_bom"]["tier_1_quantified_r2_drone_filament_bom"]
    t2 = wcb["honest_two_tier_bom"]["tier_2_unquantified_r0_cap_inc_concept_bom"]

    bundle: dict[str, Any] = {
        "schema": EXPLORER_BUNDLE_SCHEMA,
        "schema_version": EXPLORER_BUNDLE_SCHEMA_VERSION,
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
        "equipment_catalog": {
            "status": eq_report["status"],
            "currency": eq_report["currency"],
            "quotes_obtained": eq_report["quotes_obtained"],
            "commercial_distribution_in_scope": eq_report["commercial_distribution_in_scope"],
            "research_scope_boundary": eq_report["research_scope_boundary"],
            "counts": eq_report["counts"],
            "tooling_catalog": eq_report["tooling_catalog"],
            "equipment_summaries": eq_report["equipment_summaries"],
            "interchangeability_matrix": eq_report["interchangeability_matrix"],
            "engineering_planners": eq_report["engineering_planners"],
            "showroom_layout": eq_report["showroom_layout"],
        },
        "showroom_geometries": showroom_geometries,
        "mpg_mechanics": {
            "analysis_id": mpg_mech["analysisId"],
            "platform": mpg_mech["platform"],
            "acceptance_status": mpg_mech["acceptanceStatus"],
            "review_status": mpg_mech["reviewStatus"],
            "physical_validation_performed": mpg_mech["physicalValidationPerformed"],
            "commercial_distribution_in_scope": mpg_mech["commercialDistributionInScope"],
            "input_sha256": mpg_mech["inputSha256"],
            "results": mpg_mech["results"],
        },
        "acms01_summary": acms01_summary,
        "mpg01_sim_and_detail": data["mpg01_sim_and_detail"],
        "mpg01_lifecycle_and_safety": data["mpg01_lifecycle_and_safety"],
        "mpg01_frame_and_recovery": data["mpg01_frame_and_recovery"],
        "mpg01_sync_safety_foundation": data["mpg01_sync_safety_foundation"],
        "mpg01_climate_dynamics_fatigue": data["mpg01_climate_dynamics_fatigue"],
        "mpg01_hydraulics_space_frame": data["mpg01_hydraulics_space_frame"],
        "mpg01_dispatch_fire_carbon": data["mpg01_dispatch_fire_carbon"],
        "mpg01_ergonomics_power_ev": data["mpg01_ergonomics_power_ev"],
        "mpg01_interlock_v2": data["mpg01_interlock_v2"],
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
            "mpg001": {
                "vehicle_mass_kg": mpg_in["maxVehicleMass_kg"],
                "pallet_mass_kg": mpg_in["palletSteelMass_kg"],
                "dynamic_factor": mpg_in["dynamicLiftFactor"],
                "eccentric_factor": mpg_in["eccentricLoadFactor"],
                "lift_speed_mps": mpg_in["liftVelocity_mps"],
                "lift_stroke_m": mpg_in["liftStroke_m"],
                "reeving_ratio": mpg_in["reevingRatio"],
                "reeving_sheave_eff": mpg_in["reevingSheaveEfficiency"],
                "cylinder_bore_mm": round(mpg_in["cylinderBore_m"] * 1000.0, 3),
                "cylinder_rod_mm": round(mpg_in["cylinderRodDiameter_m"] * 1000.0, 3),
                "cylinder_dead_length_m": mpg_in["cylinderDeadLength_m"],
                "cylinder_count": mpg_in["cylinderCountPerBay"],
                "motor_eff": mpg_in["electricMotorEfficiency"],
                "hyd_circuit_eff": mpg_in["hydraulicCircuitEfficiency"],
                "chain_eff": mpg_in["sprocketAndGuideEfficiency"],
                "chain_gearmotor_eff": mpg_in["gearMotorEfficiency"],
                "chain_strand_count": mpg_in["hoistChainsPerBay"],
                "steel_modulus_pa": mpg_in["steelYoungsModulus_Pa"],
                "uhmwpe_mu": mpg_in["uhmwpeFrictionCoeff"],
                "shuttle_pitch_m": mpg_in["bayShiftDistance_m"],
                "shuttle_speed_mps": mpg_in["shuttleVelocity_mps"],
                "shuttle_accel_mps2": mpg_in["shuttleAcceleration_mps2"],
                "shuttle_eff": mpg_in["shuttleDriveEfficiency"],
                "column_outer_mm": round(mpg_in["columnOuterWidth_m"] * 1000.0, 2),
                "column_wall_mm": round(mpg_in["columnWallThickness_m"] * 1000.0, 2),
                "column_height_m": mpg_in["columnUnbracedHeight_m"],
                "tower_outer_mm": round(mpg_in["towerOuterWidth_m"] * 1000.0, 2),
                "tower_wall_mm": round(mpg_in["towerWallThickness_m"] * 1000.0, 2),
                "tower_height_m": mpg_in["towerHeight_m"],
                "base_shop_hours_h": mpg_in["baseSingleUnitShopHours_h"],
                "daily_cycles_per_bay": mpg_in["cyclesPerDay"],
                "shared_hpu_bay_count": mpg_in["activeLiftingBaysSharingHpu"],
                "hpu_motor_ceiling_w": mpg_in["hpuNominalRating_W"],
                "column_yield_pa": mpg_in["steelYieldStrength_Pa"],
                "wire_rope_eff": mpg_in["winchDrumEfficiency"],
                "wire_rope_gear_eff": mpg_in["winchGearMotorEfficiency"],
                "wire_rope_count": mpg_in["wireRopesPerBay"],
                "screw_lead_m": mpg_in["screwLead_m"],
                "screw_mean_d_m": mpg_in["screwMeanDiameter_m"],
                "screw_mu": mpg_in["screwThreadFrictionCoeff"],
                "screw_gear_eff": mpg_in["screwGearMotorEfficiency"],
                "screw_count": mpg_in["screwJacksPerBay"],
                "seal_life_km": mpg_in["sealReplacementStroke_km"],
                "fluid_life_h": mpg_in["fluidChangeInterval_h"],
                "fluid_calendar_cap_yr": mpg_in["fluidCalendarOxidationCap_yr"],
            },
        },
    }
    compact_text = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    _assert_clean_text(compact_text, EXPLORER_BUNDLE_REL)
    return bundle


def _showroom_css() -> str:
    return """    .sr-toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      align-items: end;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.8rem 0.9rem;
      margin-bottom: 0.9rem;
    }
    .sr-field {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      min-inline-size: min(165px, 100%);
      min-width: 0;
      max-width: 100%;
      flex: 1 1 180px;
    }
    .sr-field label {
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .sr-select, .sr-qty {
      min-block-size: 38px;
      padding: 0.35rem 0.55rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.88rem;
      min-width: 0;
      max-width: 100%;
    }
    .sr-qty {
      width: 4.5rem;
      min-inline-size: 68px;
      font-family: var(--mono);
    }
    .sr-mode-group, .sr-cam-bar, .sr-chip-bar, .sr-export-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      align-items: center;
    }
    .sr-btn-sec {
      appearance: none;
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      min-block-size: 36px;
      padding: 0.35rem 0.7rem;
      font: inherit;
      font-size: 0.84rem;
      font-weight: 600;
      cursor: pointer;
      max-width: 100%;
      overflow-wrap: break-word;
    }
    .sr-btn-sec:hover {
      background: var(--accent-soft);
      border-color: var(--accent);
    }
    .sr-btn-sec[aria-pressed="true"] {
      background: var(--accent);
      color: var(--accent-contrast);
      border-color: var(--accent);
    }
    .sr-stage-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.85fr) minmax(280px, 1fr);
      gap: 0.95rem;
      align-items: start;
      margin-bottom: 1rem;
    }
    .sr-stage-grid > * {
      min-width: 0;
    }
    @media (max-width: 920px) {
      .sr-stage-grid { grid-template-columns: minmax(0, 1fr); }
    }
    .sr-figure {
      margin: 0;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.65rem;
    }
    .sr-viewport {
      position: relative;
      width: 100%;
      aspect-ratio: 16 / 9;
      border-radius: 6px;
      overflow: hidden;
      border: 1px solid var(--border);
      background: #0d1520;
    }
    .sr-canvas {
      display: block;
      width: 100%;
      height: 100%;
      cursor: grab;
      touch-action: none;
    }
    .sr-canvas:active {
      cursor: grabbing;
    }
    .sr-canvas-hud {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
    }
    .sr-figcaption {
      margin-top: 0.45rem;
      font-size: 0.82rem;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.4rem;
    }
    .sr-inspector {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.85rem 0.95rem;
      font-size: 0.88rem;
      min-width: 0;
      overflow-wrap: anywhere;
      container-type: inline-size;
    }
    .sr-inspector h3 {
      margin-top: 0;
    }
    .sr-inspector .card,
    .sr-inspector .table-wrap {
      min-width: 0;
      max-width: 100%;
    }
    .sr-inspector .table-wrap {
      overflow-x: auto;
      max-block-size: none;
      container-type: inline-size;
    }
    .sr-inspector pre,
    .sr-inspector code,
    .sr-inspector .sr-code,
    .sr-inspector table {
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .sr-inspector .table-wrap table {
      font-size: 0.78rem;
      overflow-wrap: normal;
    }
    .sr-inspector .table-wrap caption {
      padding: 0.4rem 0.5rem 0.25rem;
      margin-bottom: 0;
    }
    .sr-inspector .table-wrap th,
    .sr-inspector .table-wrap td {
      padding: 0.35rem 0.45rem;
    }
    .sr-inspector .table-wrap thead th,
    .sr-inspector .table-wrap td {
      white-space: nowrap;
    }
    .sr-inspector .table-wrap tbody th {
      min-inline-size: 135px;
      overflow-wrap: break-word;
    }
    @container (max-width: 540px) {
      .sr-inspector .table-wrap table,
      .sr-inspector .table-wrap tbody,
      .sr-inspector .table-wrap tr,
      .sr-inspector .table-wrap th,
      .sr-inspector .table-wrap td {
        display: block;
        width: 100%;
        min-inline-size: 0;
        white-space: normal;
        overflow-wrap: anywhere;
      }
      .sr-inspector .table-wrap caption {
        display: block;
      }
      .sr-inspector .table-wrap thead {
        display: none;
      }
      .sr-inspector .table-wrap tbody tr {
        border-top: 1px solid var(--border);
        padding: 0.35rem 0.5rem;
      }
      .sr-inspector .table-wrap tbody th {
        border: 0;
        padding: 0.1rem 0 0.25rem;
        background: transparent;
        font-family: var(--sans);
        font-size: 0.8rem;
        line-height: 1.3;
      }
      .sr-inspector .table-wrap tbody td {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: baseline;
        gap: 0.15rem 0.5rem;
        border: 0;
        padding: 0.12rem 0;
      }
      .sr-inspector .table-wrap tbody td::before {
        content: attr(data-label);
        font-family: var(--sans);
        font-weight: 600;
        color: var(--muted);
        flex: 0 0 auto;
      }
    }
    .sr-kv {
      display: grid;
      grid-template-columns: minmax(0, auto) minmax(0, 1fr);
      gap: 0.25rem 0.65rem;
      margin: 0.5rem 0 0.75rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    @container (max-width: 270px) {
      .sr-kv {
        grid-template-columns: minmax(0, 1fr);
      }
      .sr-kv dt {
        margin-top: 0.2rem;
      }
    }
    .sr-kv dt {
      color: var(--muted);
      font-weight: 600;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .sr-kv dd {
      margin: 0;
      font-family: var(--mono);
      font-size: 0.82rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .sr-code {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.55rem 0.7rem;
      font-family: var(--mono);
      font-size: 0.78rem;
      min-width: 0;
      max-width: 100%;
      overflow-x: auto;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
    .sr-kit-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(290px, 100%), 1fr));
      gap: 0.5rem;
      margin: 0.65rem 0 0.85rem;
    }
    .sr-kit-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      align-content: start;
      gap: 0.4rem;
      padding: 0.45rem 0.6rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.84rem;
      min-width: 0;
    }
    .sr-kit-name {
      flex: 1 1 100%;
      min-width: 0;
      line-height: 1.3;
      overflow-wrap: anywhere;
    }
    .sr-kit-variant {
      flex: 1 1 100%;
      min-block-size: 32px;
      font-size: 0.78rem;
    }
    .table-wrap {
      overflow: auto;
      max-block-size: min(520px, 75vh);
      margin: 0.75rem 0 1.15rem;
      border: 1px solid var(--border);
      border-radius: 6px;
      overflow-wrap: normal;
    }
    .table-wrap td.mono {
      overflow-wrap: anywhere;
    }
    thead th {
      position: sticky;
      inset-block-start: 0;
      z-index: 1;
    }
"""


def _showroom_and_catalog_js() -> str:
    return r"""      var SHOWROOM_STATE = {
        mode: "collective",
        equipmentId: "OCE-MPG-01",
        applicationId: "APP-MPG-COMPACT-2L3B",
        highlightPartId: "",
        explodeFrac: 0.0,
        cycleFrac: 0.0,
        showWireframe: false,
        showClearance: false,
        showVehicles: true,
        showDimensions: false,
        animating: false,
        animHandle: null,
        animLastTs: null,
        selectedHit: null,
        rendererBackend: "2D-Fallback",
        cam: { yaw: 0.68, pitch: 0.46, dist: 27.0, target: [0, 0, 1.5] }
      };
      var SHOWROOM_API = null;
      var TAB_ACTIVATOR = null;

      function srgbToLinear(c) {
        return c <= 0.04045 ? (c / 12.92) : Math.pow((c + 0.055) / 1.055, 2.4);
      }

      function bytesToBase64(u8) {
        var chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        var out = "";
        var i = 0;
        var len = u8.length;
        while (i < len) {
          var b0 = u8[i++];
          var has1 = i < len;
          var b1 = has1 ? u8[i++] : 0;
          var has2 = i < len;
          var b2 = has2 ? u8[i++] : 0;
          var triple = (b0 << 16) | (b1 << 8) | b2;
          out += chars[(triple >> 18) & 63];
          out += chars[(triple >> 12) & 63];
          out += has1 ? chars[(triple >> 6) & 63] : "=";
          out += has2 ? chars[triple & 63] : "=";
        }
        return out;
      }

      function hexToRgb(hex) {
        var clean = String(hex || "#64748b").replace("#", "");
        if (clean.length === 3) {
          clean = clean[0] + clean[0] + clean[1] + clean[1] + clean[2] + clean[2];
        }
        var r = parseInt(clean.slice(0, 2), 16);
        var g = parseInt(clean.slice(2, 4), 16);
        var b = parseInt(clean.slice(4, 6), 16);
        return [
          Number.isNaN(r) ? 100 : r,
          Number.isNaN(g) ? 116 : g,
          Number.isNaN(b) ? 139 : b
        ];
      }

      function shadeColor(rgb, factor, alpha) {
        var r = Math.max(0, Math.min(255, Math.round(rgb[0] * factor)));
        var g = Math.max(0, Math.min(255, Math.round(rgb[1] * factor)));
        var b = Math.max(0, Math.min(255, Math.round(rgb[2] * factor)));
        return alpha !== undefined && alpha < 0.999
          ? "rgba(" + r + "," + g + "," + b + "," + alpha.toFixed(2) + ")"
          : "rgb(" + r + "," + g + "," + b + ")";
      }

      function mat3Mul(a, b) {
        var out = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
        for (var i = 0; i < 3; i++) {
          for (var j = 0; j < 3; j++) {
            out[i][j] = a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j];
          }
        }
        return out;
      }

      function mat3Vec(m, v) {
        return [
          m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
          m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
          m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]
        ];
      }

      function mat3TransposeVec(m, v) {
        return [
          m[0][0] * v[0] + m[1][0] * v[1] + m[2][0] * v[2],
          m[0][1] * v[0] + m[1][1] * v[1] + m[2][1] * v[2],
          m[0][2] * v[0] + m[1][2] * v[1] + m[2][2] * v[2]
        ];
      }

      function orientationMatrixZUp(axis, rotDeg) {
        var r = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
        if (axis === "x") {
          r = [[0, 0, 1], [0, 1, 0], [-1, 0, 0]];
        } else if (axis === "y") {
          r = [[1, 0, 0], [0, 0, -1], [0, 1, 0]];
        }
        var d = rotDeg || [0, 0, 0];
        var rx = (d[0] || 0) * Math.PI / 180.0;
        var ry = (d[1] || 0) * Math.PI / 180.0;
        var rz = (d[2] || 0) * Math.PI / 180.0;
        if (Math.abs(rx) > 1e-9 || Math.abs(ry) > 1e-9 || Math.abs(rz) > 1e-9) {
          var cx = Math.cos(rx), sx = Math.sin(rx);
          var cy = Math.cos(ry), sy = Math.sin(ry);
          var cz = Math.cos(rz), sz = Math.sin(rz);
          var mx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]];
          var my = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]];
          var mz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]];
          r = mat3Mul(mat3Mul(mz, mat3Mul(my, mx)), r);
        }
        return r;
      }

      function defaultMotionDeltaZUp(pr) {
        if (pr.motion_delta_m) { return pr.motion_delta_m; }
        if (pr.motion_role === "shuttle") { return [-2.6, 0, 0]; }
        if (pr.motion_role === "lift") { return [0, 0, -2.05]; }
        if (pr.motion_role === "arm") { return [0, 0, 0.25]; }
        return [0, 0, 0];
      }

      function motionPhaseJs(role, cyc) {
        var c = Math.max(0.0, Math.min(1.0, cyc || 0.0));
        if (role === "shuttle") {
          if (c <= 0.25) { return c / 0.25; }
          if (c <= 0.75) { return 1.0; }
          return (1.0 - c) / 0.25;
        }
        if (role === "lift") {
          if (c <= 0.25) { return 0.0; }
          if (c <= 0.50) { return (c - 0.25) / 0.25; }
          if (c <= 0.75) { return (0.75 - c) / 0.25; }
          return 0.0;
        }
        if (role === "arm") {
          return Math.sin(c * Math.PI);
        }
        return 0.0;
      }

      function computePrimitiveWorld(inst, pr, explode, meanZ, cyc) {
        var lx = pr.center_m[0], ly = pr.center_m[1], lz = pr.center_m[2];
        var md = defaultMotionDeltaZUp(pr);
        var role = pr.motion_role || "static";
        if (role === "shuttle" || role === "lift" || role === "arm") {
          var ph = motionPhaseJs(role, cyc);
          lx += ph * md[0];
          ly += ph * md[1];
          lz += ph * md[2];
        }
        if (explode > 0.001) {
          lx += lx * explode * 0.42;
          ly += ly * explode * 0.42;
          lz += (lz - meanZ) * explode * 0.52 + explode * 0.35;
        }
        var rot = orientationMatrixZUp(pr.axis || "z", pr.rot_deg || [0, 0, 0]);
        if (role === "wheel" && cyc > 1e-6) {
          var ang = cyc * 2.0 * Math.PI;
          var ca = Math.cos(ang), sa = Math.sin(ang);
          rot = mat3Mul(rot, [[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]]);
        }
        var s = pr.size_m;
        return {
          center: [inst.origin[0] + lx, inst.origin[1] + ly, inst.origin[2] + lz],
          rot: rot,
          dims: [s[0], s[1], s[2]]
        };
      }

      function clipPolyNear(camPts, zNear) {
        if (!camPts || camPts.length < 3) { return []; }
        var out = [];
        var prev = camPts[camPts.length - 1];
        var prevIn = prev[2] >= zNear;
        for (var i = 0; i < camPts.length; i++) {
          var curr = camPts[i];
          var currIn = curr[2] >= zNear;
          if (currIn !== prevIn) {
            var denom = curr[2] - prev[2];
            var t = Math.abs(denom) > 1e-9 ? (zNear - prev[2]) / denom : 0.5;
            out.push([
              prev[0] + t * (curr[0] - prev[0]),
              prev[1] + t * (curr[1] - prev[1]),
              zNear
            ]);
          }
          if (currIn) { out.push(curr); }
          prev = curr;
          prevIn = currIn;
        }
        return out;
      }

      function rayObbIntersect(rayOrig, rayDir, center, rot, dims) {
        var rel = [rayOrig[0] - center[0], rayOrig[1] - center[1], rayOrig[2] - center[2]];
        var lo = mat3TransposeVec(rot, rel);
        var ld = mat3TransposeVec(rot, rayDir);
        var tMin = 0.05;
        var tMax = 1e9;
        for (var k = 0; k < 3; k++) {
          var h = dims[k] * 0.5;
          if (Math.abs(ld[k]) < 1e-8) {
            if (lo[k] < -h || lo[k] > h) { return null; }
          } else {
            var invD = 1.0 / ld[k];
            var t1 = (-h - lo[k]) * invD;
            var t2 = (h - lo[k]) * invD;
            if (t1 > t2) { var tmp = t1; t1 = t2; t2 = tmp; }
            if (t1 > tMin) { tMin = t1; }
            if (t2 < tMax) { tMax = t2; }
            if (tMin > tMax) { return null; }
          }
        }
        return tMin > 0.05 ? tMin : null;
      }

      function buildUnitBoxMeshData() {
        var faces = [
          { n: [0, 0, 1], v: [[-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, 0.5], [-0.5, 0.5, 0.5]] },
          { n: [0, 0, -1], v: [[-0.5, -0.5, -0.5], [-0.5, 0.5, -0.5], [0.5, 0.5, -0.5], [0.5, -0.5, -0.5]] },
          { n: [0, -1, 0], v: [[-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [0.5, -0.5, 0.5], [-0.5, -0.5, 0.5]] },
          { n: [0, 1, 0], v: [[0.5, 0.5, -0.5], [-0.5, 0.5, -0.5], [-0.5, 0.5, 0.5], [0.5, 0.5, 0.5]] },
          { n: [1, 0, 0], v: [[0.5, -0.5, -0.5], [0.5, 0.5, -0.5], [0.5, 0.5, 0.5], [0.5, -0.5, 0.5]] },
          { n: [-1, 0, 0], v: [[-0.5, 0.5, -0.5], [-0.5, -0.5, -0.5], [-0.5, -0.5, 0.5], [-0.5, 0.5, 0.5]] }
        ];
        var arr = [];
        faces.forEach(function (f) {
          [0, 1, 2, 0, 2, 3].forEach(function (k) {
            arr.push(f.v[k][0], f.v[k][1], f.v[k][2], f.n[0], f.n[1], f.n[2]);
          });
        });
        return new Float32Array(arr);
      }

      function buildUnitCylinderMeshData(seg) {
        var arr = [];
        for (var i = 0; i < seg; i++) {
          var a0 = (2.0 * Math.PI * i) / seg;
          var a1 = (2.0 * Math.PI * ((i + 1) % seg)) / seg;
          var c0 = Math.cos(a0), s0 = Math.sin(a0);
          var c1 = Math.cos(a1), s1 = Math.sin(a1);
          arr.push(0, 0, 0.5, 0, 0, 1, 0.5 * c0, 0.5 * s0, 0.5, 0, 0, 1, 0.5 * c1, 0.5 * s1, 0.5, 0, 0, 1);
          arr.push(0, 0, -0.5, 0, 0, -1, 0.5 * c1, 0.5 * s1, -0.5, 0, 0, -1, 0.5 * c0, 0.5 * s0, -0.5, 0, 0, -1);
          arr.push(0.5 * c0, 0.5 * s0, -0.5, c0, s0, 0, 0.5 * c1, 0.5 * s1, -0.5, c1, s1, 0, 0.5 * c1, 0.5 * s1, 0.5, c1, s1, 0);
          arr.push(0.5 * c0, 0.5 * s0, -0.5, c0, s0, 0, 0.5 * c1, 0.5 * s1, 0.5, c1, s1, 0, 0.5 * c0, 0.5 * s0, 0.5, c0, s0, 0);
        }
        return new Float32Array(arr);
      }

      function buildUnitWireBoxData() {
        var p = [
          [-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [0.5, 0.5, -0.5], [-0.5, 0.5, -0.5],
          [-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, 0.5], [-0.5, 0.5, 0.5]
        ];
        var edges = [
          [0, 1], [1, 2], [2, 3], [3, 0],
          [4, 5], [5, 6], [6, 7], [7, 4],
          [0, 4], [1, 5], [2, 6], [3, 7]
        ];
        var arr = [];
        edges.forEach(function (e) {
          arr.push(p[e[0]][0], p[e[0]][1], p[e[0]][2], 0, 0, 1);
          arr.push(p[e[1]][0], p[e[1]][1], p[e[1]][2], 0, 0, 1);
        });
        return new Float32Array(arr);
      }

      function createWebGLRenderer(canvas) {
        if (!canvas || !canvas.getContext || typeof Float32Array === "undefined") {
          return null;
        }
        var gl = null;
        var backend = "";
        try {
          gl = canvas.getContext("webgl2", { antialias: true, alpha: false });
          if (gl) { backend = "WebGL2"; }
        } catch (_e1) { gl = null; }
        if (!gl) {
          try {
            gl = canvas.getContext("webgl", { antialias: true, alpha: false });
            if (gl) { backend = "WebGL"; }
          } catch (_e2) { gl = null; }
        }
        if (!gl || !gl.createShader || !gl.createProgram) {
          return null;
        }
        var vsSrc = [
          "attribute vec3 aPos;",
          "attribute vec3 aNorm;",
          "uniform mat4 uVP;",
          "uniform mat4 uModel;",
          "uniform mat3 uNormMat;",
          "varying vec3 vNorm;",
          "varying vec3 vWorldPos;",
          "void main() {",
          "  vec4 wp = uModel * vec4(aPos, 1.0);",
          "  vWorldPos = wp.xyz;",
          "  gl_Position = uVP * wp;",
          "  vNorm = normalize(uNormMat * aNorm);",
          "}"
        ].join("\n");
        var fsSrc = [
          "precision mediump float;",
          "uniform vec4 uColor;",
          "uniform float uUnlit;",
          "uniform vec3 uEye;",
          "uniform float uSpec;",
          "varying vec3 vNorm;",
          "varying vec3 vWorldPos;",
          "void main() {",
          "  if (uUnlit > 0.5) {",
          "    gl_FragColor = uColor;",
          "    return;",
          "  }",
          "  vec3 n = normalize(vNorm);",
          "  vec3 keyDir = normalize(vec3(0.52, -0.44, 0.73));",
          "  vec3 fillDir = normalize(vec3(-0.60, 0.50, 0.45));",
          "  vec3 viewDir = normalize(uEye - vWorldPos);",
          "  vec3 halfVec = normalize(keyDir + viewDir);",
          "  float ndl = max(dot(n, keyDir), 0.0);",
          "  float fill = max(dot(n, fillDir), 0.0);",
          "  float spec = pow(max(dot(n, halfVec), 0.0), 28.0) * uSpec;",
          "  float hemi = 0.40 + 0.14 * (n.z * 0.5 + 0.5) + 0.48 * ndl + 0.16 * fill;",
          "  vec3 lit = uColor.rgb * hemi + vec3(spec);",
          "  gl_FragColor = vec4(clamp(lit, 0.0, 1.0), uColor.a);",
          "}"
        ].join("\n");

        function compile(type, src) {
          var sh = gl.createShader(type);
          if (!sh) { return null; }
          gl.shaderSource(sh, src);
          gl.compileShader(sh);
          if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) { return null; }
          return sh;
        }
        var vs = compile(gl.VERTEX_SHADER, vsSrc);
        var fs = compile(gl.FRAGMENT_SHADER, fsSrc);
        if (!vs || !fs) { return null; }
        var prog = gl.createProgram();
        gl.attachShader(prog, vs);
        gl.attachShader(prog, fs);
        gl.linkProgram(prog);
        if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { return null; }

        function makeVbo(data) {
          var buf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, buf);
          gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
          return { buf: buf, count: Math.floor(data.length / 6) };
        }
        var boxVbo = makeVbo(buildUnitBoxMeshData());
        var cylVbo = makeVbo(buildUnitCylinderMeshData(20));
        var wireVbo = makeVbo(buildUnitWireBoxData());
        var dynBuf = gl.createBuffer();

        var aPos = gl.getAttribLocation(prog, "aPos");
        var aNorm = gl.getAttribLocation(prog, "aNorm");
        var uVP = gl.getUniformLocation(prog, "uVP");
        var uModel = gl.getUniformLocation(prog, "uModel");
        var uNormMat = gl.getUniformLocation(prog, "uNormMat");
        var uColor = gl.getUniformLocation(prog, "uColor");
        var uUnlit = gl.getUniformLocation(prog, "uUnlit");
        var uEye = gl.getUniformLocation(prog, "uEye");
        var uSpec = gl.getUniformLocation(prog, "uSpec");

        function buildVPMatrix(eye, rgt, cup, fwd, cssW, cssH, fovScale) {
          var zNear = 0.25, zFar = 320.0;
          var sx = (2.0 * fovScale) / cssW;
          var sy = (2.0 * fovScale) / cssH;
          var cyOff = -0.08;
          var a = (zFar + zNear) / (zFar - zNear);
          var b = (-2.0 * zFar * zNear) / (zFar - zNear);
          var ex = -(rgt[0] * eye[0] + rgt[1] * eye[1] + rgt[2] * eye[2]);
          var ey = -(cup[0] * eye[0] + cup[1] * eye[1] + cup[2] * eye[2]);
          var ez = -(fwd[0] * eye[0] + fwd[1] * eye[1] + fwd[2] * eye[2]);
          return new Float32Array([
            sx * rgt[0], sy * cup[0] + cyOff * fwd[0], a * fwd[0], fwd[0],
            sx * rgt[1], sy * cup[1] + cyOff * fwd[1], a * fwd[1], fwd[1],
            sx * rgt[2], sy * cup[2] + cyOff * fwd[2], a * fwd[2], fwd[2],
            sx * ex, sy * ey + cyOff * ez, a * ez + b, ez
          ]);
        }

        function bindVbo(vbo) {
          gl.bindBuffer(gl.ARRAY_BUFFER, vbo.buf);
          gl.enableVertexAttribArray(aPos);
          gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 24, 0);
          gl.enableVertexAttribArray(aNorm);
          gl.vertexAttribPointer(aNorm, 3, gl.FLOAT, false, 24, 12);
        }

        function setModelTransform(center, rot, dims) {
          var sx = dims[0], sy = dims[1], sz = dims[2];
          var isx = sx > 1e-6 ? 1.0 / sx : 1.0;
          var isy = sy > 1e-6 ? 1.0 / sy : 1.0;
          var isz = sz > 1e-6 ? 1.0 / sz : 1.0;
          var m = new Float32Array([
            rot[0][0] * sx, rot[1][0] * sx, rot[2][0] * sx, 0,
            rot[0][1] * sy, rot[1][1] * sy, rot[2][1] * sy, 0,
            rot[0][2] * sz, rot[1][2] * sz, rot[2][2] * sz, 0,
            center[0], center[1], center[2], 1
          ]);
          var nm = new Float32Array([
            rot[0][0] * isx, rot[1][0] * isx, rot[2][0] * isx,
            rot[0][1] * isy, rot[1][1] * isy, rot[2][1] * isy,
            rot[0][2] * isz, rot[1][2] * isz, rot[2][2] * isz
          ]);
          gl.uniformMatrix4fv(uModel, false, m);
          gl.uniformMatrix3fv(uNormMat, false, nm);
        }

        return {
          backend: backend,
          render: function (scene) {
            var cssW = scene.cssW, cssH = scene.cssH, dpr = scene.dpr;
            var pxW = Math.round(cssW * dpr), pxH = Math.round(cssH * dpr);
            if (canvas.width !== pxW || canvas.height !== pxH) {
              canvas.width = pxW;
              canvas.height = pxH;
            }
            gl.viewport(0, 0, pxW, pxH);
            gl.clearColor(0.055, 0.086, 0.135, 1.0);
            gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
            gl.useProgram(prog);
            gl.enable(gl.DEPTH_TEST);
            gl.depthFunc(gl.LEQUAL);
            var vp = buildVPMatrix(scene.eye, scene.rgt, scene.cup, scene.fwd, cssW, cssH, scene.fovScale);
            gl.uniformMatrix4fv(uVP, false, vp);
            if (gl.uniform3f && uEye) {
              gl.uniform3f(uEye, scene.eye[0], scene.eye[1], scene.eye[2]);
            }
            if (uSpec) { gl.uniform1f(uSpec, 0.18); }

            var idModel = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
            var idNorm = new Float32Array([1,0,0, 0,1,0, 0,0,1]);
            gl.uniformMatrix4fv(uModel, false, idModel);
            gl.uniformMatrix3fv(uNormMat, false, idNorm);
            gl.uniform1f(uUnlit, 1.0);
            var gridVerts = [];
            var gh = scene.gridHalf, gs = scene.gridStep;
            for (var g = -gh; g <= gh; g += gs) {
              gridVerts.push(g, -gh, -0.001, 0, 0, 1, g, gh, -0.001, 0, 0, 1);
              gridVerts.push(-gh, g, -0.001, 0, 0, 1, gh, g, -0.001, 0, 0, 1);
            }
            gl.bindBuffer(gl.ARRAY_BUFFER, dynBuf);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(gridVerts), gl.DYNAMIC_DRAW);
            gl.enableVertexAttribArray(aPos);
            gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 24, 0);
            gl.enableVertexAttribArray(aNorm);
            gl.vertexAttribPointer(aNorm, 3, gl.FLOAT, false, 24, 12);
            gl.uniform4f(uColor, 0.58, 0.64, 0.72, 0.25);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
            gl.depthMask(false);
            gl.drawArrays(gl.LINES, 0, Math.floor(gridVerts.length / 6));

            bindVbo(boxVbo);
            scene.pads.forEach(function (pad) {
              setModelTransform([pad.cx, pad.cy, -0.010], [[1,0,0],[0,1,0],[0,0,1]], [pad.fx, pad.fy, 0.014]);
              gl.uniform1f(uUnlit, 1.0);
              if (pad.partGlow) {
                gl.uniform4f(uColor, 0.98, 0.80, 0.08, 0.34);
              } else if (pad.isMpg) {
                gl.uniform4f(uColor, 0.22, 0.74, 0.97, 0.18);
              } else {
                gl.uniform4f(uColor, 0.58, 0.64, 0.72, 0.10);
              }
              gl.drawArrays(gl.TRIANGLES, 0, boxVbo.count);
            });

            gl.disable(gl.BLEND);
            gl.depthMask(true);
            gl.uniform1f(uUnlit, 0.0);
            if (gl.CULL_FACE && gl.cullFace) {
              gl.enable(gl.CULL_FACE);
              gl.cullFace(gl.BACK);
            }
            var translucent = [];
            scene.drawList.forEach(function (item) {
              if (item.alpha < 0.95) {
                translucent.push(item);
                return;
              }
              var vbo = item.shape === "cylinder" ? cylVbo : boxVbo;
              bindVbo(vbo);
              setModelTransform(item.center, item.rot, item.dims);
              if (uSpec) { gl.uniform1f(uSpec, item.spec || 0.22); }
              gl.uniform4f(uColor, item.rgb[0] / 255.0, item.rgb[1] / 255.0, item.rgb[2] / 255.0, 1.0);
              gl.drawArrays(gl.TRIANGLES, 0, vbo.count);
            });
            if (gl.CULL_FACE) { gl.disable(gl.CULL_FACE); }

            if (scene.showWireframe || scene.selectedDraw || scene.clearanceBoxes.length > 0 || (scene.dimensionBoxes && scene.dimensionBoxes.length > 0)) {
              bindVbo(wireVbo);
              gl.uniform1f(uUnlit, 1.0);
              if (scene.showWireframe) {
                gl.uniform4f(uColor, 0.85, 0.92, 1.0, 0.48);
                gl.enable(gl.BLEND);
                scene.drawList.forEach(function (item) {
                  setModelTransform(item.center, item.rot, [item.dims[0] + 0.008, item.dims[1] + 0.008, item.dims[2] + 0.008]);
                  gl.drawArrays(gl.LINES, 0, wireVbo.count);
                });
                gl.disable(gl.BLEND);
              }
              if (scene.clearanceBoxes.length > 0) {
                gl.enable(gl.BLEND);
                gl.uniform4f(uColor, 0.22, 0.86, 0.65, 0.75);
                scene.clearanceBoxes.forEach(function (cb) {
                  setModelTransform(cb.center, [[1,0,0],[0,1,0],[0,0,1]], cb.dims);
                  gl.drawArrays(gl.LINES, 0, wireVbo.count);
                });
                gl.disable(gl.BLEND);
              }
              if (scene.dimensionBoxes && scene.dimensionBoxes.length > 0) {
                gl.enable(gl.BLEND);
                gl.uniform4f(uColor, 0.96, 0.62, 0.04, 0.88);
                scene.dimensionBoxes.forEach(function (db) {
                  setModelTransform(db.center, [[1,0,0],[0,1,0],[0,0,1]], db.dims);
                  gl.drawArrays(gl.LINES, 0, wireVbo.count);
                });
                gl.disable(gl.BLEND);
              }
              if (scene.selectedDraw) {
                var sd = scene.selectedDraw;
                gl.uniform4f(uColor, 0.22, 0.95, 1.0, 1.0);
                setModelTransform(sd.center, sd.rot, [sd.dims[0] + 0.04, sd.dims[1] + 0.04, sd.dims[2] + 0.04]);
                gl.drawArrays(gl.LINES, 0, wireVbo.count);
              }
            }

            if (translucent.length > 0) {
              translucent.sort(function (a, b) { return b.camDepth - a.camDepth; });
              gl.enable(gl.BLEND);
              gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
              gl.depthMask(false);
              gl.uniform1f(uUnlit, 0.0);
              translucent.forEach(function (item) {
                var vbo = item.shape === "cylinder" ? cylVbo : boxVbo;
                bindVbo(vbo);
                setModelTransform(item.center, item.rot, item.dims);
                if (uSpec) { gl.uniform1f(uSpec, 0.35); }
                gl.uniform4f(uColor, item.rgb[0] / 255.0, item.rgb[1] / 255.0, item.rgb[2] / 255.0, item.alpha);
                gl.drawArrays(gl.TRIANGLES, 0, vbo.count);
              });
              gl.depthMask(true);
              gl.disable(gl.BLEND);
            }
          }
        };
      }

      function buildOrientedBoxFaces(center, rot, dims) {
        var hx = dims[0] * 0.5, hy = dims[1] * 0.5, hz = dims[2] * 0.5;
        var localV = [
          [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
          [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]
        ];
        var v = localV.map(function (lv) {
          var rv = mat3Vec(rot, lv);
          return [center[0] + rv[0], center[1] + rv[1], center[2] + rv[2]];
        });
        var defs = [
          { idx: [4, 5, 6, 7], n: [0, 0, 1] },
          { idx: [0, 3, 2, 1], n: [0, 0, -1] },
          { idx: [0, 1, 5, 4], n: [0, -1, 0] },
          { idx: [2, 3, 7, 6], n: [0, 1, 0] },
          { idx: [1, 2, 6, 5], n: [1, 0, 0] },
          { idx: [3, 0, 4, 7], n: [-1, 0, 0] }
        ];
        return defs.map(function (d) {
          return {
            pts: d.idx.map(function (k) { return v[k]; }),
            n: mat3Vec(rot, d.n)
          };
        });
      }

      function buildOrientedCylinderFaces(center, rot, dims, segOpt) {
        var seg = segOpt || 12;
        var rx = dims[0] * 0.5, ry = dims[1] * 0.5, hz = dims[2] * 0.5;
        var topRing = [], botRing = [];
        for (var i = 0; i < seg; i++) {
          var a = (2 * Math.PI * i) / seg;
          var lx = rx * Math.cos(a), ly = ry * Math.sin(a);
          var rb = mat3Vec(rot, [lx, ly, -hz]);
          var rt = mat3Vec(rot, [lx, ly, hz]);
          botRing.push([center[0] + rb[0], center[1] + rb[1], center[2] + rb[2]]);
          topRing.push([center[0] + rt[0], center[1] + rt[1], center[2] + rt[2]]);
        }
        var faces = [
          { pts: topRing, n: mat3Vec(rot, [0, 0, 1]) },
          { pts: botRing.slice().reverse(), n: mat3Vec(rot, [0, 0, -1]) }
        ];
        for (var k = 0; k < seg; k++) {
          var nk = (k + 1) % seg;
          var midA = (2 * Math.PI * (k + 0.5)) / seg;
          faces.push({
            pts: [botRing[k], botRing[nk], topRing[nk], topRing[k]],
            n: mat3Vec(rot, [Math.cos(midA), Math.sin(midA), 0])
          });
        }
        return faces;
      }

      function generateClientObj(drawList) {
        var lines = ["# CONCEPT ONLY (SIMULATED_UNREVIEWED): Client-generated Wavefront OBJ (Z-up metres)"];
        var vOffset = 1;
        drawList.forEach(function (item) {
          lines.push("o " + item.meta.equipmentId + "_" + item.meta.id);
          var faces = item.shape === "cylinder"
            ? buildOrientedCylinderFaces(item.center, item.rot, item.dims)
            : buildOrientedBoxFaces(item.center, item.rot, item.dims);
          faces.forEach(function (f) {
            var base = vOffset;
            for (var i = 0; i < f.pts.length; i++) {
              var p = f.pts[i];
              lines.push("v " + p[0].toFixed(4) + " " + p[1].toFixed(4) + " " + p[2].toFixed(4));
              vOffset += 1;
            }
            for (var t = 1; t < f.pts.length - 1; t++) {
              lines.push("f " + base + " " + (base + t) + " " + (base + t + 1));
            }
          });
        });
        return lines.join("\n") + "\n";
      }

      function generateClientStl(drawList) {
        // Car-free millimetre-scale 20-segment ASCII STL ready for Kiri:Moto / slicers.
        var lines = ["solid oce_showroom_concept_only_mm"];
        drawList.forEach(function (item) {
          if (item.meta && item.meta.subsystem === "ReferenceEnvelope") { return; }
          var faces = item.shape === "cylinder"
            ? buildOrientedCylinderFaces(item.center, item.rot, item.dims, 20)
            : buildOrientedBoxFaces(item.center, item.rot, item.dims);
          faces.forEach(function (f) {
            for (var t = 1; t < f.pts.length - 1; t++) {
              var a = f.pts[0], b = f.pts[t], c = f.pts[t + 1];
              var ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
              var vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
              var nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
              var nlen = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1.0;
              nx /= nlen; ny /= nlen; nz /= nlen;
              lines.push("  facet normal " + nx.toFixed(6) + " " + ny.toFixed(6) + " " + nz.toFixed(6));
              lines.push("    outer loop");
              lines.push("      vertex " + (a[0] * 1000).toFixed(3) + " " + (a[1] * 1000).toFixed(3) + " " + (a[2] * 1000).toFixed(3));
              lines.push("      vertex " + (b[0] * 1000).toFixed(3) + " " + (b[1] * 1000).toFixed(3) + " " + (b[2] * 1000).toFixed(3));
              lines.push("      vertex " + (c[0] * 1000).toFixed(3) + " " + (c[1] * 1000).toFixed(3) + " " + (c[2] * 1000).toFixed(3));
              lines.push("    endloop");
              lines.push("  endfacet");
            }
          });
        });
        lines.push("endsolid oce_showroom_concept_only_mm");
        return lines.join("\n") + "\n";
      }

      function generateClientScad(drawList) {
        var lines = [
          "// CONCEPT ONLY (SIMULATED_UNREVIEWED): Client-generated OpenSCAD visualization envelope (mm)",
          "module oce_showroom_view() {"
        ];
        drawList.forEach(function (item) {
          var c = item.center, d = item.dims, r = item.rot;
          var cx = (c[0] * 1000).toFixed(1), cy = (c[1] * 1000).toFixed(1), cz = (c[2] * 1000).toFixed(1);
          var sx = (d[0] * 1000).toFixed(1), sy = (d[1] * 1000).toFixed(1), sz = (d[2] * 1000).toFixed(1);
          var m = "[[" + r[0][0].toFixed(5) + "," + r[0][1].toFixed(5) + "," + r[0][2].toFixed(5) + "," + cx + "]," +
                  "[" + r[1][0].toFixed(5) + "," + r[1][1].toFixed(5) + "," + r[1][2].toFixed(5) + "," + cy + "]," +
                  "[" + r[2][0].toFixed(5) + "," + r[2][1].toFixed(5) + "," + r[2][2].toFixed(5) + "," + cz + "]," +
                  "[0,0,0,1]]";
          var rgb = hexToRgb(item.colorHex);
          var colStr = "[" + (rgb[0] / 255).toFixed(4) + "," + (rgb[1] / 255).toFixed(4) + "," + (rgb[2] / 255).toFixed(4) + "," + (item.alpha || 1.0).toFixed(2) + "]";
          var prim;
          if (item.shape === "cylinder") {
            var cyl = "cylinder(h=" + sz + ", r=" + (d[0] * 500).toFixed(1) + ", center=true, $fn=20);";
            prim = (Math.abs(d[0] - d[1]) > 1e-4 && d[0] > 1e-6)
              ? "scale([1.0," + (d[1] / d[0]).toFixed(4) + ",1.0]) " + cyl
              : cyl;
          } else {
            prim = "cube([" + sx + "," + sy + "," + sz + "], center=true);";
          }
          lines.push("  color(" + colStr + ") multmatrix(" + m + ") " + prim);
        });
        lines.push("}");
        lines.push("oce_showroom_view();");
        return lines.join("\n") + "\n";
      }

      function generateClientGltf(drawList) {
        // Multi-material hierarchical linear-PBR glTF 2.0 (clean natural colors, pure-JS base64).
        var materials = [];
        var matKeyToIdx = Object.create(null);
        function getMatIdx(colorHex, translucent) {
          var key = String(colorHex || "#64748b") + "|" + (translucent ? "tr" : "op");
          if (matKeyToIdx[key] === undefined) {
            var rgb = hexToRgb(colorHex);
            var mat = {
              name: "mat_" + String(colorHex || "#64748b").replace("#", "") + (translucent ? "_tr" : "_op"),
              pbrMetallicRoughness: {
                baseColorFactor: [
                  Number(srgbToLinear(rgb[0] / 255.0).toFixed(5)),
                  Number(srgbToLinear(rgb[1] / 255.0).toFixed(5)),
                  Number(srgbToLinear(rgb[2] / 255.0).toFixed(5)),
                  translucent ? 0.45 : 1.0
                ],
                metallicFactor: translucent ? 0.15 : 0.25,
                roughnessFactor: translucent ? 0.35 : 0.60
              }
            };
            if (translucent) {
              mat.alphaMode = "BLEND";
              mat.doubleSided = true;
            }
            matKeyToIdx[key] = materials.length;
            materials.push(mat);
          }
          return matKeyToIdx[key];
        }

        // Group primitives by (equipmentId, materialIdx) for clean hierarchical equipment nodes & colored meshes.
        var eqGroups = Object.create(null);
        var eqOrder = [];
        drawList.forEach(function (item) {
          var eid = (item.meta && item.meta.equipmentId) ? item.meta.equipmentId : "OCE_SHOWROOM";
          if (!eqGroups[eid]) { eqGroups[eid] = Object.create(null); eqOrder.push(eid); }
          var translucent = !!(item.meta && item.meta.subsystem === "ReferenceEnvelope");
          var mIdx = getMatIdx(item.colorHex, translucent);
          if (!eqGroups[eid][mIdx]) { eqGroups[eid][mIdx] = { pos: [], norm: [] }; }
          var bucket = eqGroups[eid][mIdx];
          var faces = item.shape === "cylinder"
            ? buildOrientedCylinderFaces(item.center, item.rot, item.dims, 20)
            : buildOrientedBoxFaces(item.center, item.rot, item.dims);
          faces.forEach(function (f) {
            for (var t = 1; t < f.pts.length - 1; t++) {
              var a = f.pts[0], b = f.pts[t], c = f.pts[t + 1];
              var ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
              var vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
              var nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
              var nlen = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1.0;
              var gnx = nx / nlen, gny = nz / nlen, gnz = -ny / nlen;
              [a, b, c].forEach(function (p) {
                bucket.pos.push(p[0], p[2], -p[1]);
                bucket.norm.push(gnx, gny, gnz);
              });
            }
          });
        });

        var floatChunks = [];
        var totalFloats = 0;
        var bufferViews = [];
        var accessors = [];
        var meshes = [];
        var nodes = [{ name: "OCE_Showroom_Active_View", children: [] }];

        function pushVec3Accessor(arr, withBounds) {
          var byteOffset = totalFloats * 4;
          var byteLength = arr.length * 4;
          var bvIdx = bufferViews.length;
          bufferViews.push({ buffer: 0, byteOffset: byteOffset, byteLength: byteLength, target: 34962 });
          var count = Math.floor(arr.length / 3);
          var acc = { bufferView: bvIdx, componentType: 5126, count: count, type: "VEC3" };
          if (withBounds) {
            if (count > 0) {
              var f32 = Math.fround || function (x) { return x; };
              var minP = [f32(arr[0]), f32(arr[1]), f32(arr[2])];
              var maxP = [minP[0], minP[1], minP[2]];
              for (var vi = 1; vi < count; vi++) {
                for (var cIdx = 0; cIdx < 3; cIdx++) {
                  var val = f32(arr[vi * 3 + cIdx]);
                  if (val < minP[cIdx]) { minP[cIdx] = val; }
                  if (val > maxP[cIdx]) { maxP[cIdx] = val; }
                }
              }
              acc.min = minP;
              acc.max = maxP;
            } else {
              acc.min = [0, 0, 0];
              acc.max = [0, 0, 0];
            }
          }
          var accIdx = accessors.length;
          accessors.push(acc);
          floatChunks.push(arr);
          totalFloats += arr.length;
          return accIdx;
        }

        eqOrder.forEach(function (eid) {
          var eqChildren = [];
          var eqNodeIdx = nodes.length;
          nodes.push({ name: eid, children: eqChildren, extras: { equipment_id: eid } });
          nodes[0].children.push(eqNodeIdx);
          Object.keys(eqGroups[eid]).forEach(function (mKey) {
            var mIdx = Number(mKey);
            var bucket = eqGroups[eid][mKey];
            if (bucket.pos.length === 0) { return; }
            var pAcc = pushVec3Accessor(bucket.pos, true);
            var nAcc = pushVec3Accessor(bucket.norm, false);
            var meshIdx = meshes.length;
            meshes.push({
              name: eid + "_mat" + mIdx,
              primitives: [{ attributes: { POSITION: pAcc, NORMAL: nAcc }, material: mIdx, mode: 4 }]
            });
            var childIdx = nodes.length;
            nodes.push({ name: eid + "_mesh_" + mIdx, mesh: meshIdx });
            eqChildren.push(childIdx);
          });
        });

        var totalBytes = totalFloats * 4;
        var b64 = "";
        if (typeof Float32Array !== "undefined" && typeof Uint8Array !== "undefined") {
          var combined = new Float32Array(totalFloats);
          var cursor = 0;
          floatChunks.forEach(function (chunk) {
            for (var i = 0; i < chunk.length; i++) { combined[cursor++] = chunk[i]; }
          });
          b64 = bytesToBase64(new Uint8Array(combined.buffer));
        }
        var doc = {
          asset: { version: "2.0", generator: "open-construction-equipment offline browser preview (SIMULATED_UNREVIEWED)" },
          scene: 0,
          scenes: [{ nodes: [0] }],
          nodes: nodes,
          meshes: meshes,
          materials: materials,
          buffers: [{ byteLength: totalBytes, uri: "data:application/octet-stream;base64," + b64 }],
          bufferViews: bufferViews,
          accessors: accessors
        };
        return JSON.stringify(doc, null, 2) + "\n";
      }

      function triggerLocalDownload(filename, text, mime) {
        if (typeof Blob === "undefined" || typeof URL === "undefined" || !URL.createObjectURL) {
          return false;
        }
        var blob = new Blob([text], { type: mime || "text/plain;charset=utf-8" });
        var url = URL.createObjectURL(blob);
        var a = el("a", { href: url, download: filename });
        if (document.body && document.body.appendChild) {
          document.body.appendChild(a);
          if (a.click) { a.click(); }
          if (document.body.removeChild) { document.body.removeChild(a); }
        }
        if (URL.revokeObjectURL) { URL.revokeObjectURL(url); }
        return true;
      }

      function renderShowroom() {
        var root = document.getElementById("content-showroom");
        var cat = BUNDLE.equipment_catalog;
        var geoms = BUNDLE.showroom_geometries;
        if (!root || !cat || !geoms) {
          return;
        }
        var eqById = Object.create(null);
        var eqPartSet = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) {
          eqById[eq.equipment_id] = eq;
          var pset = Object.create(null);
          eq.parts.forEach(function (pt) { pset[pt.part_id] = true; });
          eqPartSet[eq.equipment_id] = pset;
        });
        var placementById = Object.create(null);
        cat.showroom_layout.placements.forEach(function (p) {
          placementById[p.equipment_id] = p;
        });
        var sharedPartById = Object.create(null);
        cat.interchangeability_matrix.shared_parts_index.forEach(function (p) {
          sharedPartById[p.part_id] = p;
        });
        var allPartById = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) {
          eq.parts.forEach(function (pt) {
            if (!allPartById[pt.part_id]) { allPartById[pt.part_id] = pt; }
          });
        });

        root.appendChild(el("h2", { textContent: "Interactive 3D Equipment Showroom (Zero-CDN WebGL + 2D Fallback)" }));
        root.appendChild(el("p", {
          textContent: "Explore all " + cat.counts.equipment_total + " open-source equipment entries to true metric scale (Z-up metres), " +
            "switch OCE-MPG-01, OCE-CTL-01 & BUNKER-01 architectural/drive variants live, highlight interchangeable parts shared across machines, download clean rest-pose OBJ/mm-STL/linear-PBR glTF/SCAD " +
            "directly in-browser, or export the full 15-artifact Godot 4 / glTF 2.0 / Blender 4.x / FreeCAD / Kiri:Moto CAM+SVG+DXF bundle via oce showroom-export."
        }));

        var toolbar = el("div", { className: "sr-toolbar" });
        var modeWrap = el("div", { className: "sr-field" });
        modeWrap.appendChild(el("label", { textContent: "Showroom View Mode" }));
        var modeGrp = el("div", { className: "sr-mode-group" });
        var btnCollective = el("button", {
          type: "button", id: "sr-mode-collective", className: "sr-btn-sec",
          "aria-pressed": "true", textContent: "Collective (" + cat.counts.equipment_total + ")"
        });
        var btnIndiv = el("button", {
          type: "button", id: "sr-mode-individual", className: "sr-btn-sec",
          "aria-pressed": "false", textContent: "Individual"
        });
        modeGrp.appendChild(btnCollective);
        modeGrp.appendChild(btnIndiv);
        modeWrap.appendChild(modeGrp);
        toolbar.appendChild(modeWrap);

        var eqField = el("div", { className: "sr-field" });
        eqField.appendChild(el("label", { "for": "sr-equipment", textContent: "Equipment Focus" }));
        var eqSelect = el("select", { id: "sr-equipment", className: "sr-select" });
        cat.equipment_summaries.forEach(function (eq) {
          var opt = el("option", { value: eq.equipment_id, textContent: eq.equipment_id + " -- " + eq.name });
          if (eq.equipment_id === SHOWROOM_STATE.equipmentId) {
            opt.setAttribute("selected", "selected");
          }
          eqSelect.appendChild(opt);
        });
        eqSelect.value = SHOWROOM_STATE.equipmentId;
        eqField.appendChild(eqSelect);
        toolbar.appendChild(eqField);

        var appField = el("div", { className: "sr-field" });
        appField.appendChild(el("label", { "for": "sr-application", textContent: "Application / Drive Variant" }));
        var appSelect = el("select", { id: "sr-application", className: "sr-select" });
        appField.appendChild(appSelect);
        toolbar.appendChild(appField);

        var partField = el("div", { className: "sr-field" });
        partField.appendChild(el("label", { "for": "sr-shared-part", textContent: "Highlight Shared Part Across Fleet" }));
        var partSelect = el("select", { id: "sr-shared-part", className: "sr-select" });
        partSelect.appendChild(el("option", { value: "", textContent: "None (show natural colors)" }));
        cat.interchangeability_matrix.shared_parts_index.forEach(function (sp) {
          partSelect.appendChild(el("option", {
            value: sp.part_id,
            textContent: sp.part_id + " (" + sp.equipment_count + " eq) -- " + sp.name
          }));
        });
        partField.appendChild(partSelect);
        toolbar.appendChild(partField);
        root.appendChild(toolbar);

        var chipBar = el("div", { className: "sr-chip-bar", style: "margin-bottom: 0.75rem;" });
        chipBar.appendChild(el("span", { className: "mono", textContent: "Quick focus: " }));
        ["OCE-MPG-01", "OCE-CTL-01", "BUNKER-01", "OCE-ATT-BUCKET", "OCE-ATT-TRENCHER", "OCE-COMP-01", "OCE-ROVER-01"].forEach(function (qid) {
          if (!eqById[qid]) { return; }
          var b = el("button", { type: "button", className: "sr-btn-sec", textContent: qid });
          b.addEventListener("click", function () { focusEquipment(qid); });
          chipBar.appendChild(b);
        });
        root.appendChild(chipBar);

        var stage = el("div", { className: "sr-stage-grid" });
        var fig = el("figure", { className: "sr-figure" });
        var viewport = el("div", { className: "sr-viewport" });
        var canvas = el("canvas", {
          id: "showroom-canvas",
          className: "sr-canvas",
          width: "960",
          height: "540",
          tabindex: "0",
          role: "img",
          "aria-label": "Interactive 3D open-source equipment showroom. Drag to orbit, Shift-drag or right-drag to pan, wheel or +/- to zoom, click to pick part."
        });
        var hudCanvas = el("canvas", {
          id: "showroom-hud",
          className: "sr-canvas-hud",
          width: "960",
          height: "540",
          "aria-hidden": "true"
        });
        viewport.appendChild(canvas);
        viewport.appendChild(hudCanvas);
        fig.appendChild(viewport);

        var webglRenderer = createWebGLRenderer(canvas);
        SHOWROOM_STATE.rendererBackend = webglRenderer ? webglRenderer.backend : "2D-Fallback";

        var camBar = el("div", { className: "sr-cam-bar", style: "margin-top: 0.6rem;" });
        function addCamBtn(label, fn, idOpt) {
          var attrs = { type: "button", className: "sr-btn-sec", textContent: label };
          if (idOpt) { attrs.id = idOpt; }
          var b = el("button", attrs);
          b.addEventListener("click", fn);
          camBar.appendChild(b);
          return b;
        }
        addCamBtn("Isometric", function () { setCameraPreset("iso"); });
        addCamBtn("Front", function () { setCameraPreset("front"); });
        addCamBtn("Side", function () { setCameraPreset("side"); });
        addCamBtn("Top", function () { setCameraPreset("top"); });
        addCamBtn("Zoom +", function () { zoomBy(0.82); });
        addCamBtn("Zoom -", function () { zoomBy(1.22); });
        addCamBtn("Reset View", function () { fitCamera(); drawScene(); });
        var wireBtn = addCamBtn("Wireframe", function () {
          SHOWROOM_STATE.showWireframe = !SHOWROOM_STATE.showWireframe;
          wireBtn.setAttribute("aria-pressed", SHOWROOM_STATE.showWireframe ? "true" : "false");
          drawScene();
        }, "sr-toggle-wireframe");
        wireBtn.setAttribute("aria-pressed", "false");
        var clrBtn = addCamBtn("Clearance Cages", function () {
          SHOWROOM_STATE.showClearance = !SHOWROOM_STATE.showClearance;
          clrBtn.setAttribute("aria-pressed", SHOWROOM_STATE.showClearance ? "true" : "false");
          drawScene();
        }, "sr-toggle-clearance");
        clrBtn.setAttribute("aria-pressed", "false");
        var vehBtn = addCamBtn("Vehicles", function () {
          SHOWROOM_STATE.showVehicles = !SHOWROOM_STATE.showVehicles;
          vehBtn.setAttribute("aria-pressed", SHOWROOM_STATE.showVehicles ? "true" : "false");
          drawScene();
        }, "sr-toggle-vehicles");
        vehBtn.setAttribute("aria-pressed", "true");
        var dimBtn = addCamBtn("Dimensions", function () {
          SHOWROOM_STATE.showDimensions = !SHOWROOM_STATE.showDimensions;
          dimBtn.setAttribute("aria-pressed", SHOWROOM_STATE.showDimensions ? "true" : "false");
          drawScene();
        }, "sr-toggle-dimensions");
        dimBtn.setAttribute("aria-pressed", "false");
        var animBtn = addCamBtn("Play Lift/Shuttle Cycle", function () { toggleAnimation(); }, "sr-anim-btn");
        fig.appendChild(camBar);

        var slExplode = el("input", { id: "sr-explode", type: "range", min: "0", max: "100", step: "5", value: "0" });
        var slExplodeOut = el("span", { className: "mono", textContent: "0%" });
        var slCycle = el("input", { id: "sr-cycle", type: "range", min: "0", max: "100", step: "2", value: "0" });
        var slCycleOut = el("span", { className: "mono", textContent: "0%" });
        fig.appendChild(el("div", { className: "slider-row" }, [
          el("label", { "for": "sr-explode", textContent: "Exploded View Separation" }),
          slExplode,
          slExplodeOut
        ]));
        fig.appendChild(el("div", { className: "slider-row" }, [
          el("label", { "for": "sr-cycle", textContent: "Kinematic Cycle (MPG-01 Shuttle/Lift & Arms)" }),
          slCycle,
          slCycleOut
        ]));

        var caption = el("figcaption", { className: "sr-figcaption" });
        var liveHint = el("span", { id: "sr-live-status", "aria-live": "polite" });
        caption.appendChild(liveHint);
        caption.appendChild(el("span", { className: "mono", textContent: "Drag: orbit | Shift/Right-drag: pan | Wheel/+/-: zoom | Click: pick/clear" }));
        fig.appendChild(caption);
        stage.appendChild(fig);

        var inspector = el("aside", { id: "sr-inspector", className: "sr-inspector", "aria-label": "Selected equipment engineering details" });
        stage.appendChild(inspector);
        root.appendChild(stage);

        var lastDrawList = [];
        var lastCamBasis = null;

        function populateApplications(eqId) {
          var eq = eqById[eqId];
          appSelect.innerHTML = "";
          if (!eq) { return; }
          var foundCurrent = false;
          eq.application_evaluations.forEach(function (app) {
            var opt = el("option", { value: app.application_id, textContent: app.name });
            if (app.application_id === SHOWROOM_STATE.applicationId) {
              opt.setAttribute("selected", "selected");
              foundCurrent = true;
            }
            appSelect.appendChild(opt);
          });
          if (!foundCurrent && eq.application_evaluations.length > 0) {
            SHOWROOM_STATE.applicationId = eq.application_evaluations[0].application_id;
          }
          appSelect.value = SHOWROOM_STATE.applicationId;
        }

        function currentApplication(eq) {
          if (!eq) { return null; }
          for (var i = 0; i < eq.application_evaluations.length; i++) {
            if (eq.application_evaluations[i].application_id === SHOWROOM_STATE.applicationId) {
              return eq.application_evaluations[i];
            }
          }
          return eq.application_evaluations[0] || null;
        }

        function getActivePrimitives(eqId, appObj) {
          var g = geoms[eqId];
          if (!g) { return []; }
          if (appObj && appObj.geometry_variant_id && appObj.geometry_variant_id !== "default" && g.variants && g.variants[appObj.geometry_variant_id]) {
            return g.variants[appObj.geometry_variant_id];
          }
          return g.default || [];
        }

        function primitiveRotatedHalfExtents(pr) {
          var r = orientationMatrixZUp(pr.axis || "z", pr.rot_deg || [0, 0, 0]);
          var hx = pr.size_m[0] * 0.5, hy = pr.size_m[1] * 0.5, hz = pr.size_m[2] * 0.5;
          return [
            Math.abs(r[0][0]) * hx + Math.abs(r[0][1]) * hy + Math.abs(r[0][2]) * hz,
            Math.abs(r[1][0]) * hx + Math.abs(r[1][1]) * hy + Math.abs(r[1][2]) * hz,
            Math.abs(r[2][0]) * hx + Math.abs(r[2][1]) * hy + Math.abs(r[2][2]) * hz
          ];
        }

        function buildSceneItems() {
          var items = [];
          if (SHOWROOM_STATE.mode === "collective") {
            cat.equipment_summaries.forEach(function (eq) {
              var p = placementById[eq.equipment_id];
              var origin = p ? p.placement_m : [0, 0, 0];
              var padCenter = (p && p.pad_center_m) ? p.pad_center_m : origin;
              var app = (eq.equipment_id === SHOWROOM_STATE.equipmentId)
                ? currentApplication(eq)
                : (eq.application_evaluations[0] || null);
              var activeParts = Object.create(null);
              if (app && app.resolved_part_quantities) {
                Object.keys(app.resolved_part_quantities).forEach(function (k) {
                  if (app.resolved_part_quantities[k] > 0) { activeParts[k] = true; }
                });
              } else if (eqPartSet[eq.equipment_id]) {
                activeParts = eqPartSet[eq.equipment_id];
              }
              items.push({
                equipmentId: eq.equipment_id,
                name: eq.name,
                origin: origin,
                padCenter: padCenter,
                footprintX: p ? p.footprint_x_m : eq.dimensions_m.length_m,
                footprintY: p ? p.footprint_y_m : eq.dimensions_m.width_m,
                heightZ: p ? p.height_z_m : eq.dimensions_m.height_m,
                clearanceM: eq.clearance_area_m2 || (eq.dimensions_m.length_m * eq.dimensions_m.width_m),
                activePartSet: activeParts,
                primitives: getActivePrimitives(eq.equipment_id, app)
              });
            });
          } else {
            var eq = eqById[SHOWROOM_STATE.equipmentId];
            var app = currentApplication(eq);
            if (eq) {
              var prims = getActivePrimitives(eq.equipment_id, app);
              var px0 = 1e9, px1 = -1e9, py0 = 1e9, py1 = -1e9, pz1 = 0.5;
              prims.forEach(function (pr) {
                var ex = primitiveRotatedHalfExtents(pr);
                if (pr.center_m[0] - ex[0] < px0) { px0 = pr.center_m[0] - ex[0]; }
                if (pr.center_m[0] + ex[0] > px1) { px1 = pr.center_m[0] + ex[0]; }
                if (pr.center_m[1] - ex[1] < py0) { py0 = pr.center_m[1] - ex[1]; }
                if (pr.center_m[1] + ex[1] > py1) { py1 = pr.center_m[1] + ex[1]; }
                if (pr.center_m[2] + ex[2] > pz1) { pz1 = pr.center_m[2] + ex[2]; }
              });
              if (px0 > px1) { px0 = -1; px1 = 1; py0 = -1; py1 = 1; }
              var isDefaultVar = !app || app.geometry_variant_id === "default";
              var fx = isDefaultVar ? Math.max(px1 - px0, eq.dimensions_m.length_m) : Math.max(px1 - px0, 1.0);
              var fy = isDefaultVar ? Math.max(py1 - py0, eq.dimensions_m.width_m) : Math.max(py1 - py0, 1.0);
              var activeParts = Object.create(null);
              if (app && app.resolved_part_quantities) {
                Object.keys(app.resolved_part_quantities).forEach(function (k) {
                  if (app.resolved_part_quantities[k] > 0) { activeParts[k] = true; }
                });
              } else if (eqPartSet[eq.equipment_id]) {
                activeParts = eqPartSet[eq.equipment_id];
              }
              items.push({
                equipmentId: eq.equipment_id,
                name: eq.name,
                origin: [0, 0, 0],
                padCenter: [(px0 + px1) * 0.5, (py0 + py1) * 0.5, 0],
                footprintX: fx,
                footprintY: fy,
                heightZ: app ? Math.max(pz1, app.height_m) : Math.max(pz1, eq.dimensions_m.height_m),
                clearanceM: app ? Math.max(fx * fy, app.footprint_m2 * 1.2) : (eq.clearance_area_m2 || (fx * fy)),
                activePartSet: activeParts,
                primitives: prims
              });
            }
          }
          return items;
        }

        function getActiveBounds() {
          var items = buildSceneItems();
          var minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9, minZ = 1e9, maxZ = -1e9;
          items.forEach(function (inst) {
            inst.primitives.forEach(function (pr) {
              var wx = inst.origin[0] + pr.center_m[0];
              var wy = inst.origin[1] + pr.center_m[1];
              var wz = inst.origin[2] + pr.center_m[2];
              var ex = primitiveRotatedHalfExtents(pr);
              if (wx - ex[0] < minX) { minX = wx - ex[0]; }
              if (wx + ex[0] > maxX) { maxX = wx + ex[0]; }
              if (wy - ex[1] < minY) { minY = wy - ex[1]; }
              if (wy + ex[1] > maxY) { maxY = wy + ex[1]; }
              if (wz - ex[2] < minZ) { minZ = wz - ex[2]; }
              if (wz + ex[2] > maxZ) { maxZ = wz + ex[2]; }
            });
          });
          if (minX > maxX) { minX = -2; maxX = 2; minY = -2; maxY = 2; minZ = 0.0; maxZ = 0.5; }
          var cx = (minX + maxX) * 0.5, cy = (minY + maxY) * 0.5, cz = (minZ + maxZ) * 0.5;
          var dx = maxX - minX, dy = maxY - minY, dz = maxZ - minZ;
          var radius = Math.max(0.8, 0.5 * Math.sqrt(dx * dx + dy * dy + dz * dz));
          return { cx: cx, cy: cy, cz: cz, dx: dx, dy: dy, dz: dz, radius: radius };
        }

        function clampDist(d) {
          var b = getActiveBounds();
          var minD = Math.max(1.2, b.radius * 0.55);
          var maxD = Math.max(40.0, b.radius * 6.5);
          return Math.max(minD, Math.min(maxD, d));
        }

        function zoomBy(factor) {
          SHOWROOM_STATE.cam.dist = clampDist(SHOWROOM_STATE.cam.dist * factor);
          drawScene();
        }

        function fitCamera() {
          var b = getActiveBounds();
          if (SHOWROOM_STATE.mode === "collective") {
            SHOWROOM_STATE.cam = {
              yaw: 0.65,
              pitch: 0.50,
              dist: clampDist(b.radius * 2.25),
              target: [b.cx, b.cy, Math.max(1.1, b.cz * 0.7)]
            };
          } else {
            SHOWROOM_STATE.cam = {
              yaw: 0.72,
              pitch: 0.36,
              dist: clampDist(Math.max(b.radius * 2.75, b.dz * 2.3)),
              target: [b.cx, b.cy, b.cz * 0.92]
            };
          }
        }

        function setCameraPreset(name) {
          var b = getActiveBounds();
          var d = clampDist(SHOWROOM_STATE.cam.dist);
          var t = SHOWROOM_STATE.cam.target;
          if (name === "iso") {
            SHOWROOM_STATE.cam = { yaw: 0.72, pitch: 0.44, dist: d, target: t };
          } else if (name === "front") {
            SHOWROOM_STATE.cam = { yaw: 0.0, pitch: 0.14, dist: d, target: t };
          } else if (name === "side") {
            SHOWROOM_STATE.cam = { yaw: 1.57, pitch: 0.16, dist: d, target: t };
          } else if (name === "top") {
            SHOWROOM_STATE.cam = { yaw: 0.0, pitch: 1.46, dist: clampDist(Math.max(b.radius * 2.2, d)), target: [b.cx, b.cy, b.cz] };
          }
          drawScene();
        }

        function updateInspector() {
          inspector.innerHTML = "";
          var eq = eqById[SHOWROOM_STATE.equipmentId];
          var app = currentApplication(eq);
          var hl = SHOWROOM_STATE.highlightPartId;
          if (SHOWROOM_STATE.mode === "collective") {
            inspector.appendChild(el("h3", { textContent: "Collective Showroom (" + cat.counts.equipment_total + " Equipment)" }));
            inspector.appendChild(el("p", {
              textContent: "All open-source equipment arranged on a calibrated metric yard (" +
                fmt(cat.showroom_layout.floor_span_x_m, 1) + " m x " + fmt(cat.showroom_layout.floor_span_y_m, 1) +
                " m, renderer=" + SHOWROOM_STATE.rendererBackend + "). Click any unit in the 3D scene or pick an equipment entry above to inspect individually."
            }));
            var dlC = el("dl", { className: "sr-kv" });
            [
              ["Renderer Backend", SHOWROOM_STATE.rendererBackend + " (zero-CDN)"],
              ["Modeled concepts", String(cat.counts.modeled_concepts) + " (OCE-MPG-01, OCE-CTL-01, BUNKER-01 + 5 ACMS)"],
              ["CTL-01 attachments", String(cat.counts.attachment_concepts) + " implements"],
              ["Fleet placeholders", String(cat.counts.fleet_placeholders) + " slots (BF-002/003/004/006)"],
              ["Shared parts (>=2 eq)", String(cat.counts.interchangeable_parts_used_by_multiple_equipment) + " / " + cat.counts.shared_parts_total],
              ["Materials / Tooling", String(cat.counts.materials_total) + " classes / " + String(cat.counts.tooling_total || 0) + " tools"],
              ["Commercial scope", "Excluded (research & theoretical creation)"]
            ].forEach(function (pair) {
              dlC.appendChild(el("dt", { textContent: pair[0] }));
              dlC.appendChild(el("dd", { textContent: pair[1] }));
            });
            inspector.appendChild(dlC);
          } else if (eq && app) {
            inspector.appendChild(el("h3", { textContent: eq.equipment_id + ": " + eq.name }));
            inspector.appendChild(el("p", { textContent: eq.summary }));
            var dlI = el("dl", { className: "sr-kv" });
            [
              ["Readiness / Status", eq.readiness + " / " + eq.modeling_status],
              ["Active Application", app.name],
              ["Drive Variant", app.drive_variant],
              ["Capacity", app.capacity_label],
              ["Footprint / Height", fmt(app.footprint_m2, 2) + " m2 | H=" + fmt(app.height_m, 2) + " m"],
              ["Cycle Time", fmt(app.cycle_time_s, 2) + " s (" + app.throughput_note + ")"],
              ["Variant BOM Split", "Hyd parts=" + String(app.hydraulic_part_count) + " | Shuttle parts=" + String(app.shuttle_part_count)],
              ["Synthetic Mass", fmt(app.scaled_mass_kg, 0) + " kg (unvalidated)"],
              ["Synthetic Cost", fmt(app.scaled_synthetic_cost_usd, 0) + " " + cat.currency],
              ["Fab / Assembly", fmt(app.scaled_fab_hours, 1) + " h fab | " + fmt(app.scaled_assembly_hours, 1) + " h asm"],
              ["Shop / Crew", fmt(eq.min_shop_area_m2, 0) + " m2 min | crew=" + eq.recommended_crew],
              ["Shared Part Ratio", fmt(eq.interchangeability_ratio * 100, 1) + "% (" + eq.shared_part_count + " shared / " + (eq.shared_part_count + eq.unique_part_count) + " parts)"]
            ].forEach(function (pair) {
              dlI.appendChild(el("dt", { textContent: pair[0] }));
              dlI.appendChild(el("dd", { textContent: pair[1] }));
            });
            inspector.appendChild(dlI);
            inspector.appendChild(el("p", { textContent: "Space/time note: " + app.space_time_notes }));

            if (eq.application_evaluations.length > 1) {
              var cmpBox = el("div", { className: "card", style: "margin: 0.6rem 0;" });
              cmpBox.appendChild(el("strong", { textContent: "Live Variant Comparison (" + eq.equipment_id + ")" }));
              var cmpRows = eq.application_evaluations.map(function (v) {
                var activeMark = v.application_id === app.application_id ? " [ACTIVE]" : "";
                return [
                  { mono: true, text: v.name + activeMark },
                  { mono: true, text: fmt(v.footprint_m2, 1) + " m2 / H=" + fmt(v.height_m, 1) + " m" },
                  { mono: true, text: fmt(v.cycle_time_s, 2) + " s" },
                  { mono: true, text: "Hyd:" + v.hydraulic_part_count + " Sht:" + v.shuttle_part_count },
                  { mono: true, text: fmt(v.scaled_synthetic_cost_usd, 0) }
                ];
              });
              cmpBox.appendChild(makeTable(
                eq.equipment_id + " Side-by-Side Variants",
                ["Variant", "Footprint / H", "Cycle", "Drive Parts", "Cost"],
                cmpRows
              ));
              var swBar = el("div", { className: "sr-chip-bar" });
              eq.application_evaluations.forEach(function (v) {
                var swBtn = el("button", {
                  type: "button",
                  className: "sr-btn-sec",
                  "aria-pressed": v.application_id === app.application_id ? "true" : "false",
                  textContent: v.application_id.replace(/^APP-[A-Z0-9]+-/, "")
                });
                swBtn.addEventListener("click", function () {
                  SHOWROOM_STATE.applicationId = v.application_id;
                  appSelect.value = v.application_id;
                  fitCamera();
                  updateInspector();
                  drawScene();
                });
                swBar.appendChild(swBtn);
              });
              cmpBox.appendChild(swBar);
              inspector.appendChild(cmpBox);
            }
          }

          if (hl && sharedPartById[hl]) {
            var sp = sharedPartById[hl];
            var boxHl = el("div", { className: "card", style: "margin: 0.65rem 0;" });
            boxHl.appendChild(el("strong", { textContent: "Highlighted Shared Part: " + sp.part_id }));
            boxHl.appendChild(el("p", {
              style: "margin: 0.3rem 0;",
              textContent: sp.name + " | Material: " + sp.material_id + " | Used by (" + sp.equipment_count + "): " + sp.used_by_equipment.join(", ")
            }));
            boxHl.appendChild(el("p", { style: "margin: 0;", textContent: "Wear/maintenance: " + sp.wear_and_maintenance_notes }));
            inspector.appendChild(boxHl);
          } else if (hl && allPartById[hl]) {
            var up = allPartById[hl];
            var boxUp = el("div", { className: "card", style: "margin: 0.65rem 0;" });
            boxUp.appendChild(el("strong", { textContent: "Highlighted Catalog Part: " + up.part_id }));
            boxUp.appendChild(el("p", {
              style: "margin: 0.3rem 0;",
              textContent: up.name + " | Material: " + up.material_id + " | Subsystem: " + up.subsystem + " | Equipment-specific part"
            }));
            var clrUp = el("button", { type: "button", className: "sr-btn-sec", textContent: "Clear Highlight" });
            clrUp.addEventListener("click", function () {
              SHOWROOM_STATE.highlightPartId = "";
              partSelect.value = "";
              updateInspector();
              drawScene();
            });
            boxUp.appendChild(clrUp);
            inspector.appendChild(boxUp);
          }

          if (SHOWROOM_STATE.selectedHit) {
            var hit = SHOWROOM_STATE.selectedHit;
            var hitBox = el("div", { className: "card", style: "margin: 0.65rem 0;" });
            hitBox.appendChild(el("strong", { textContent: "Picked 3D Part: " + hit.equipmentId + " / " + hit.label }));
            var detailLine = "Subsystem: " + hit.subsystem + (hit.partId ? (" | Part: " + hit.partId) : " | Reference envelope");
            if (hit.partId && sharedPartById[hit.partId]) {
              detailLine += " | Shared across: " + sharedPartById[hit.partId].used_by_equipment.join(", ");
            }
            hitBox.appendChild(el("p", { style: "margin: 0.3rem 0;", textContent: detailLine }));
            var actRow = el("div", { className: "sr-mode-group" });
            if (SHOWROOM_STATE.mode === "collective") {
              var inspectBtn = el("button", { type: "button", className: "sr-btn-sec", textContent: "Zoom into " + hit.equipmentId });
              inspectBtn.addEventListener("click", function () { focusEquipment(hit.equipmentId); });
              actRow.appendChild(inspectBtn);
            }
            if (hit.partId && sharedPartById[hit.partId]) {
              var hlBtn = el("button", { type: "button", className: "sr-btn-sec", textContent: "Highlight " + hit.partId });
              hlBtn.addEventListener("click", function () {
                SHOWROOM_STATE.highlightPartId = hit.partId;
                partSelect.value = hit.partId;
                updateInspector();
                drawScene();
              });
              actRow.appendChild(hlBtn);
            }
            var clrHit = el("button", { type: "button", className: "sr-btn-sec", textContent: "Clear Selection" });
            clrHit.addEventListener("click", function () {
              SHOWROOM_STATE.selectedHit = null;
              updateInspector();
              drawScene();
            });
            actRow.appendChild(clrHit);
            hitBox.appendChild(actRow);
            inspector.appendChild(hitBox);
          }

          inspector.appendChild(el("p", { style: "margin: 0.6rem 0 0.3rem; font-weight: 700;", textContent: "In-Browser Local Download (Active View):" }));
          var dlBar = el("div", { className: "sr-export-bar", style: "margin-bottom: 0.6rem;" });
          var baseSlug = SHOWROOM_STATE.mode === "collective"
            ? "oce_showroom_collective"
            : ("oce_" + SHOWROOM_STATE.equipmentId.toLowerCase());
          [
            ["OBJ", baseSlug + ".obj", "model/obj", "obj"],
            ["STL", baseSlug + ".stl", "model/stl", "stl"],
            ["glTF", baseSlug + ".gltf", "model/gltf+json", "gltf"],
            ["SCAD", baseSlug + ".scad", "text/plain", "scad"]
          ].forEach(function (spec) {
            var b = el("button", { type: "button", className: "sr-btn-sec", id: "sr-dl-" + spec[3], textContent: "Download " + spec[0] });
            b.addEventListener("click", function () {
              var txt = exportActiveViewText(spec[3]);
              triggerLocalDownload(spec[1], txt, spec[2]);
            });
            dlBar.appendChild(b);
          });
          inspector.appendChild(dlBar);

          var exportCmd = SHOWROOM_STATE.mode === "collective"
            ? "PYTHONPATH=src python3 -m open_construction_equipment showroom-export --output-dir builds/showroom"
            : "PYTHONPATH=src python3 -m open_construction_equipment showroom-export --equipment " +
              SHOWROOM_STATE.equipmentId + " --application " + SHOWROOM_STATE.applicationId + " --output-dir builds/showroom";
          inspector.appendChild(el("p", { style: "margin: 0.5rem 0 0.25rem; font-weight: 700;", textContent: "Full 15-Artifact CLI Bundle (glTF 2.0, car-free STL + Kiri:Moto CAM/SVG/DXF, Godot 4, OBJ, SCAD, Blender, FreeCAD):" }));
          inspector.appendChild(el("div", { className: "sr-code", textContent: exportCmd }));

          liveHint.textContent = SHOWROOM_STATE.mode === "collective"
            ? "Collective showroom (" + SHOWROOM_STATE.rendererBackend + "): " + cat.counts.equipment_total + " open-source equipment units."
            : "Individual view (" + SHOWROOM_STATE.rendererBackend + "): " + (eq ? eq.equipment_id : "") + (app ? (" -- " + app.name) : "") + ".";
        }

        function buildDrawListAndScene(cssW, cssH) {
          var cam = SHOWROOM_STATE.cam;
          var cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
          var cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
          var tx = cam.target[0], ty = cam.target[1], tz = cam.target[2];
          var eye = [tx + cam.dist * cp * sy, ty - cam.dist * cp * cy, tz + cam.dist * sp];
          var fwd = [tx - eye[0], ty - eye[1], tz - eye[2]];
          var flen = Math.sqrt(fwd[0] * fwd[0] + fwd[1] * fwd[1] + fwd[2] * fwd[2]) || 1;
          fwd = [fwd[0] / flen, fwd[1] / flen, fwd[2] / flen];
          var rgt = [fwd[1], -fwd[0], 0];
          var rlen = Math.sqrt(rgt[0] * rgt[0] + rgt[1] * rgt[1]) || 1;
          rgt = [rgt[0] / rlen, rgt[1] / rlen, 0];
          var cup = [
            rgt[1] * fwd[2] - rgt[2] * fwd[1],
            rgt[2] * fwd[0] - rgt[0] * fwd[2],
            rgt[0] * fwd[1] - rgt[1] * fwd[0]
          ];
          var fovScale = cssH * 1.15;
          lastCamBasis = { eye: eye, fwd: fwd, rgt: rgt, cup: cup, fovScale: fovScale, cssW: cssW, cssH: cssH };

          function project(pt) {
            var vx = pt[0] - eye[0], vy = pt[1] - eye[1], vz = pt[2] - eye[2];
            var cz = vx * fwd[0] + vy * fwd[1] + vz * fwd[2];
            if (cz < 0.25) { return null; }
            var cx2 = vx * rgt[0] + vy * rgt[1] + vz * rgt[2];
            var cy2 = vx * cup[0] + vy * cup[1] + vz * cup[2];
            return { x: cssW * 0.5 + (cx2 / cz) * fovScale, y: cssH * 0.54 - (cy2 / cz) * fovScale, z: cz };
          }

          var items = buildSceneItems();
          var hlPart = SHOWROOM_STATE.highlightPartId;
          var explode = SHOWROOM_STATE.explodeFrac;
          var cyc = SHOWROOM_STATE.cycleFrac;
          var drawList = [];
          var pads = [];
          var clearanceBoxes = [];
          var dimensionBoxes = [];
          var labelAnchors = [];
          var selectedDraw = null;

          function specForSubsystem(sub, shape) {
            if (shape === "cylinder") { return 0.36; }
            if (sub === "Hydraulics" || sub === "LiftActuation" || sub === "Safety" || sub === "VerticalHoist") { return 0.34; }
            if (sub === "Structure" || sub === "Pallets" || sub === "Frame" || sub === "Chassis") { return 0.24; }
            return 0.12;
          }

          items.forEach(function (inst) {
            var usesHl = !!(hlPart && inst.activePartSet && inst.activePartSet[hlPart]);
            pads.push({
              equipmentId: inst.equipmentId,
              cx: inst.padCenter[0],
              cy: inst.padCenter[1],
              fx: inst.footprintX,
              fy: inst.footprintY,
              isMpg: inst.equipmentId === "OCE-MPG-01",
              partGlow: usesHl
            });
            if (SHOWROOM_STATE.showClearance) {
              var extraScale = Math.sqrt(Math.max(1.0, inst.clearanceM / Math.max(0.1, inst.footprintX * inst.footprintY)));
              var czH = Math.max(inst.heightZ + 0.35, 1.5);
              clearanceBoxes.push({
                center: [inst.padCenter[0], inst.padCenter[1], czH * 0.5],
                dims: [inst.footprintX * extraScale, inst.footprintY * extraScale, czH]
              });
            }

            var meanZ = 1.0;
            if (inst.primitives.length > 0) {
              var sz = 0;
              inst.primitives.forEach(function (pr) { sz += pr.center_m[2]; });
              meanZ = sz / inst.primitives.length;
            }
            var maxZ = 1.2;
            var dMinX = 1e9, dMaxX = -1e9, dMinY = 1e9, dMaxY = -1e9, dMinZ = 0.0, dMaxZ = 0.2;
            inst.primitives.forEach(function (pr) {
              if (!SHOWROOM_STATE.showVehicles && pr.subsystem === "ReferenceEnvelope") {
                return;
              }
              var tr = computePrimitiveWorld(inst, pr, explode, meanZ, cyc);
              var ex = primitiveRotatedHalfExtents(pr);
              if (tr.center[0] - ex[0] < dMinX) { dMinX = tr.center[0] - ex[0]; }
              if (tr.center[0] + ex[0] > dMaxX) { dMaxX = tr.center[0] + ex[0]; }
              if (tr.center[1] - ex[1] < dMinY) { dMinY = tr.center[1] - ex[1]; }
              if (tr.center[1] + ex[1] > dMaxY) { dMaxY = tr.center[1] + ex[1]; }
              if (tr.center[2] + ex[2] > dMaxZ) { dMaxZ = tr.center[2] + ex[2]; }
              var topZ = tr.center[2] + ex[2];
              if (topZ > maxZ) { maxZ = topZ; }

              var rgb = hexToRgb(pr.color_hex);
              var alpha = pr.subsystem === "ReferenceEnvelope" ? 0.55 : 1.0;
              var isMatch = !!(hlPart && pr.part_id === hlPart);
              var isDim = !!(hlPart && !isMatch);
              if (isMatch) {
                rgb = [250, 204, 21];
                alpha = 1.0;
              } else if (isDim) {
                rgb = usesHl ? [100, 116, 139] : [58, 72, 92];
                alpha = usesHl ? 0.48 : 0.25;
              }
              var vx = tr.center[0] - eye[0], vy = tr.center[1] - eye[1], vz = tr.center[2] - eye[2];
              var camDepth = vx * fwd[0] + vy * fwd[1] + vz * fwd[2];
              var entry = {
                shape: pr.shape,
                center: tr.center,
                rot: tr.rot,
                dims: tr.dims,
                rgb: rgb,
                colorHex: pr.color_hex || "#64748b",
                alpha: alpha,
                spec: specForSubsystem(pr.subsystem, pr.shape),
                isMatch: isMatch,
                isDim: isDim,
                camDepth: camDepth,
                meta: { equipmentId: inst.equipmentId, id: pr.id, label: pr.label, partId: pr.part_id, subsystem: pr.subsystem }
              };
              if (SHOWROOM_STATE.selectedHit &&
                  SHOWROOM_STATE.selectedHit.equipmentId === inst.equipmentId &&
                  SHOWROOM_STATE.selectedHit.id === pr.id) {
                selectedDraw = entry;
              }
              drawList.push(entry);
            });
            if (SHOWROOM_STATE.showDimensions && dMaxX > dMinX) {
              var bx = dMaxX - dMinX, by = dMaxY - dMinY, bz = dMaxZ - dMinZ;
              var dimProj = project([(dMinX + dMaxX) * 0.5, (dMinY + dMaxY) * 0.5, dMaxZ + 0.22]);
              dimensionBoxes.push({
                equipmentId: inst.equipmentId,
                center: [(dMinX + dMaxX) * 0.5, (dMinY + dMaxY) * 0.5, (dMinZ + dMaxZ) * 0.5],
                dims: [bx + 0.04, by + 0.04, bz + 0.04],
                dx: bx, dy: by, dz: bz,
                anchor: dimProj
              });
            }

            var topAnchor = project([inst.padCenter[0], inst.padCenter[1], maxZ + 0.45]);
            if (topAnchor) {
              labelAnchors.push({ x: topAnchor.x, y: topAnchor.y, id: inst.equipmentId, partGlow: usesHl });
            }
          });

          lastDrawList = drawList;
          var activeBounds = getActiveBounds();
          var collectiveHalf = Math.max(
            16,
            Math.ceil((Math.max(activeBounds.dx, activeBounds.dy) * 0.65) / 2) * 2
          );
          var individualHalf = Math.max(6, Math.ceil(Math.max(activeBounds.dx, activeBounds.dy) * 0.6));
          return {
            cssW: cssW, cssH: cssH, eye: eye, fwd: fwd, rgt: rgt, cup: cup, fovScale: fovScale, project: project,
            gridHalf: SHOWROOM_STATE.mode === "collective" ? collectiveHalf : individualHalf,
            gridStep: SHOWROOM_STATE.mode === "collective" ? 2 : 1,
            pads: pads, drawList: drawList, clearanceBoxes: clearanceBoxes, dimensionBoxes: dimensionBoxes,
            selectedDraw: selectedDraw, labelAnchors: labelAnchors, showWireframe: SHOWROOM_STATE.showWireframe
          };
        }

        function buildCleanExportDrawList() {
          // Always export clean rest pose (explode=0, cyc=0) with natural un-dimmed colors.
          var items = buildSceneItems();
          var cleanList = [];
          items.forEach(function (inst) {
            inst.primitives.forEach(function (pr) {
              if (!SHOWROOM_STATE.showVehicles && pr.subsystem === "ReferenceEnvelope") { return; }
              var tr = computePrimitiveWorld(inst, pr, 0.0, 1.0, 0.0);
              var natAlpha = pr.subsystem === "ReferenceEnvelope" ? 0.45 : 1.0;
              cleanList.push({
                shape: pr.shape,
                center: tr.center,
                rot: tr.rot,
                dims: tr.dims,
                rgb: hexToRgb(pr.color_hex),
                colorHex: pr.color_hex || "#64748b",
                alpha: natAlpha,
                meta: { equipmentId: inst.equipmentId, id: pr.id, label: pr.label, partId: pr.part_id, subsystem: pr.subsystem }
              });
            });
          });
          return cleanList;
        }

        function exportActiveViewText(format) {
          var cleanList = buildCleanExportDrawList();
          if (format === "obj") { return generateClientObj(cleanList); }
          if (format === "stl") { return generateClientStl(cleanList); }
          if (format === "gltf") { return generateClientGltf(cleanList); }
          return generateClientScad(cleanList);
        }

        function drawHudOverlay(hudCtx, scene, clearFirst) {
          if (!hudCtx) { return; }
          var cssW = scene.cssW, cssH = scene.cssH, dpr = scene.dpr;
          if (clearFirst) {
            var pxW = Math.round(cssW * dpr), pxH = Math.round(cssH * dpr);
            if (hudCanvas.width !== pxW || hudCanvas.height !== pxH) {
              hudCanvas.width = pxW;
              hudCanvas.height = pxH;
            }
            hudCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
            hudCtx.clearRect(0, 0, cssW, cssH);
          }
          var compactHud = cssW < 520;
          var ultraCompact = cssW < 360;
          var gx = compactHud ? 32 : 46, gy = cssH - (compactHud ? 30 : 42), glen = compactHud ? 18 : 26;
          var safeRectTop = compactHud ? 24 : 30;
          var obstacles = [
            { x0: 0, y0: gy - glen - 16, x1: gx + glen + 16, y1: cssH }
          ];
          var labelDraws = [];
          var dimDraws = [];

          function pillRectAt(cx, cy, w, h) {
            return { x0: cx - w * 0.5, y0: cy - h * 0.72, x1: cx + w * 0.5, y1: cy + h * 0.28 };
          }
          function overlapPenalty(cx, cy, w, h) {
            var x0 = cx - w * 0.5 - 2, x1 = cx + w * 0.5 + 2;
            var y0 = cy - h * 0.72 - 1.5, y1 = cy + h * 0.28 + 1.5;
            var pen = 0;
            for (var oi = 0; oi < obstacles.length; oi++) {
              var ob = obstacles[oi];
              var ox = Math.min(x1, ob.x1) - Math.max(x0, ob.x0);
              if (ox > 0) {
                var oy = Math.min(y1, ob.y1) - Math.max(y0, ob.y0);
                if (oy > 0) { pen += ox * oy; }
              }
            }
            return pen;
          }
          function placeHudPill(ax, ay, w, h, preferDy) {
            var minX = w * 0.5 + 4;
            var maxX = Math.max(minX, cssW - w * 0.5 - 4);
            var minY = safeRectTop + h * 0.72;
            var maxY = Math.max(minY, cssH - 4 - h * 0.28);
            var tx = Math.max(minX, Math.min(maxX, ax));
            var ty = Math.max(minY, Math.min(maxY, ay + preferDy));
            if (overlapPenalty(tx, ty, w, h) === 0) {
              obstacles.push(pillRectAt(tx, ty, w, h));
              return { x: tx, y: ty };
            }
            var bestFree = null;
            var bestFreeD2 = Infinity;
            var bestAny = { x: tx, y: ty };
            var bestAnyPen = overlapPenalty(tx, ty, w, h);
            var bestAnyD2 = 0;
            function evalCand(cx, cy) {
              var qx = Math.max(minX, Math.min(maxX, cx));
              var qy = Math.max(minY, Math.min(maxY, cy));
              var dx = qx - tx, dy = qy - ty;
              var d2 = dx * dx + dy * dy;
              var pen = overlapPenalty(qx, qy, w, h);
              if (pen === 0) {
                if (d2 < bestFreeD2) {
                  bestFreeD2 = d2;
                  bestFree = { x: qx, y: qy };
                }
              } else if (pen < bestAnyPen - 1e-3 || (Math.abs(pen - bestAnyPen) <= 1e-3 && d2 < bestAnyD2)) {
                bestAnyPen = pen;
                bestAnyD2 = d2;
                bestAny = { x: qx, y: qy };
              }
            }
            var dyStep = h + 3;
            var dxFracs = [0, -0.35, 0.35, -0.7, 0.7, -1.05, 1.05, -1.45, 1.45, -1.9, 1.9, -2.4, 2.4];
            for (var sy = 0; sy <= 7; sy++) {
              var yDirs = sy === 0 ? [0] : [-1, 1];
              for (var di = 0; di < yDirs.length; di++) {
                var candY = ty + yDirs[di] * sy * dyStep;
                if (candY < minY - dyStep || candY > maxY + dyStep) { continue; }
                for (var xi = 0; xi < dxFracs.length; xi++) {
                  evalCand(tx + dxFracs[xi] * w, candY);
                }
              }
            }
            if (!bestFree) {
              var scanYStep = Math.max(5, Math.floor(dyStep * 0.35));
              var scanXStep = Math.max(8, Math.floor(w * 0.22));
              for (var gy2 = minY; gy2 <= maxY + 0.5; gy2 += scanYStep) {
                var cy2 = Math.min(maxY, gy2);
                for (var gx2 = minX; gx2 <= maxX + 0.5; gx2 += scanXStep) {
                  evalCand(Math.min(maxX, gx2), cy2);
                }
              }
            }
            var chosen = bestFree || bestAny;
            obstacles.push(pillRectAt(chosen.x, chosen.y, w, h));
            return chosen;
          }

          var focusedDimId = (SHOWROOM_STATE.selectedHit && SHOWROOM_STATE.selectedHit.equipmentId) || SHOWROOM_STATE.equipmentId;
          var narrowDense = !compactHud && cssW < 760 && SHOWROOM_STATE.mode === "collective" && scene.labelAnchors && scene.labelAnchors.length > 20;
          var lblFontPx = ultraCompact ? 8.5 : (compactHud ? 9.5 : (narrowDense ? 8.5 : 11));
          var pillH = ultraCompact ? 12 : (compactHud ? 14 : (narrowDense ? 12 : 16));
          var dimFontPx = ultraCompact ? 8.5 : (compactHud ? 9.5 : (narrowDense ? 8 : 11));
          var dimPillH = ultraCompact ? 12 : (compactHud ? 14 : (narrowDense ? 11 : 16));

          if (SHOWROOM_STATE.mode === "collective") {
            hudCtx.font = "600 " + lblFontPx + "px ui-monospace, Menlo, Consolas, monospace";
            hudCtx.textAlign = "center";
            var sortedLbls = scene.labelAnchors.slice().sort(function (a, b) {
              if (compactHud) {
                var af = a.id === focusedDimId ? 0 : 1;
                var bf = b.id === focusedDimId ? 0 : 1;
                if (af !== bf) { return af - bf; }
              }
              return (a.y - b.y) || (a.x - b.x);
            });
            sortedLbls.forEach(function (lbl) {
              var shortId = (compactHud || narrowDense) ? lbl.id.replace("OCE-ATT-", "ATT-").replace("OCE-", "").replace("ACMS-", "A-") : lbl.id;
              var text = lbl.partGlow ? (shortId + (compactHud || narrowDense ? "*" : " [MATCH]")) : shortId;
              var w = hudCtx.measureText(text).width + (ultraCompact || narrowDense ? 5 : (compactHud ? 8 : 10));
              var pos = placeHudPill(lbl.x, lbl.y, w, pillH, 0);
              labelDraws.push({
                ax: lbl.x, ay: lbl.y, px: pos.x, py: pos.y, w: w, h: pillH,
                text: text, partGlow: lbl.partGlow, id: lbl.id
              });
            });
          }
          if (SHOWROOM_STATE.showDimensions && scene.dimensionBoxes && scene.dimensionBoxes.length > 0) {
            hudCtx.font = "700 " + dimFontPx + "px ui-monospace, Menlo, Consolas, monospace";
            hudCtx.textAlign = "center";
            var dimItems = scene.dimensionBoxes.filter(function (db) {
              if (!db.anchor) { return false; }
              if (compactHud && SHOWROOM_STATE.mode === "collective") {
                return db.equipmentId === focusedDimId;
              }
              return true;
            });
            dimItems.sort(function (a, b) { return (a.anchor.y - b.anchor.y) || (a.anchor.x - b.anchor.x); });
            dimItems.forEach(function (db) {
              var txt = fmt(db.dx, 2) + "x" + fmt(db.dy, 2) + "x" + fmt(db.dz, 2) + " m";
              var w = hudCtx.measureText(txt).width + (ultraCompact || narrowDense ? 5 : (compactHud ? 8 : 10));
              var pos = placeHudPill(db.anchor.x, db.anchor.y, w, dimPillH, -14);
              dimDraws.push({
                ax: db.anchor.x, ay: db.anchor.y, px: pos.x, py: pos.y, w: w, h: dimPillH,
                text: txt
              });
            });
          }

          // Pass 1: draw all leader lines underneath pills so lines never cut across pill text.
          labelDraws.forEach(function (d) {
            if (Math.abs(d.py - d.ay) > 4 || Math.abs(d.px - d.ax) > 4) {
              hudCtx.strokeStyle = d.partGlow ? "rgba(250,204,21,0.85)" : "rgba(148,163,184,0.58)";
              hudCtx.lineWidth = 1;
              hudCtx.beginPath();
              hudCtx.moveTo(d.ax, d.ay);
              hudCtx.lineTo(d.px, d.py - d.h * 0.22);
              hudCtx.stroke();
            }
          });
          dimDraws.forEach(function (d) {
            if (Math.abs(d.py - d.ay) > 4 || Math.abs(d.px - d.ax) > 4) {
              hudCtx.strokeStyle = "rgba(245,158,11,0.72)";
              hudCtx.lineWidth = 1;
              hudCtx.beginPath();
              hudCtx.moveTo(d.ax, d.ay);
              hudCtx.lineTo(d.px, d.py - d.h * 0.22);
              hudCtx.stroke();
            }
          });

          // Pass 2: draw all pill backgrounds and text cleanly on top of leader lines.
          if (labelDraws.length > 0) {
            hudCtx.font = "600 " + lblFontPx + "px ui-monospace, Menlo, Consolas, monospace";
            hudCtx.textAlign = "center";
            labelDraws.forEach(function (d) {
              hudCtx.fillStyle = d.partGlow
                ? "rgba(202,138,4,0.95)"
                : (d.id === "OCE-MPG-01" ? "rgba(15,93,168,0.92)" : "rgba(15,23,42,0.82)");
              hudCtx.fillRect(d.px - d.w * 0.5, d.py - d.h * 0.72, d.w, d.h);
              hudCtx.fillStyle = "#f8fafc";
              hudCtx.fillText(d.text, d.px, d.py + (ultraCompact ? 1 : 2));
            });
          }
          if (dimDraws.length > 0) {
            hudCtx.font = "700 " + dimFontPx + "px ui-monospace, Menlo, Consolas, monospace";
            hudCtx.textAlign = "center";
            dimDraws.forEach(function (d) {
              hudCtx.fillStyle = "rgba(180,83,9,0.92)";
              hudCtx.fillRect(d.px - d.w * 0.5, d.py - d.h * 0.72, d.w, d.h);
              hudCtx.fillStyle = "#fef3c7";
              hudCtx.fillText(d.text, d.px, d.py + 1);
            });
          }
          [
            { v: [1, 0, 0], c: "#ef4444", t: "X" },
            { v: [0, 1, 0], c: "#22c55e", t: "Y" },
            { v: [0, 0, 1], c: "#38bdf8", t: "Z" }
          ].forEach(function (ax) {
            var sx = ax.v[0] * scene.rgt[0] + ax.v[1] * scene.rgt[1] + ax.v[2] * scene.rgt[2];
            var sy2 = ax.v[0] * scene.cup[0] + ax.v[1] * scene.cup[1] + ax.v[2] * scene.cup[2];
            hudCtx.strokeStyle = ax.c;
            hudCtx.lineWidth = 2;
            hudCtx.beginPath();
            hudCtx.moveTo(gx, gy);
            hudCtx.lineTo(gx + sx * glen, gy - sy2 * glen);
            hudCtx.stroke();
            hudCtx.fillStyle = ax.c;
            hudCtx.font = "700 " + (compactHud ? 10 : 11) + "px ui-monospace, Menlo, Consolas, monospace";
            hudCtx.textAlign = "center";
            hudCtx.fillText(ax.t, gx + sx * (glen + 9), gy - sy2 * (glen + 9) + 3);
          });
          hudCtx.fillStyle = "rgba(226,232,240,0.92)";
          hudCtx.font = "600 " + (compactHud ? 11 : 12) + "px ui-monospace, Menlo, Consolas, monospace";
          hudCtx.textAlign = "left";
          var hdrText = compactHud
            ? (SHOWROOM_STATE.mode === "collective"
                ? ("SHOWROOM (" + cat.counts.equipment_total + " EQ) | " + SHOWROOM_STATE.rendererBackend)
                : (SHOWROOM_STATE.equipmentId + " | " + SHOWROOM_STATE.rendererBackend))
            : ((SHOWROOM_STATE.mode === "collective"
                ? ("COLLECTIVE SHOWROOM (" + cat.counts.equipment_total + " EQ)")
                : (SHOWROOM_STATE.equipmentId + " / " + SHOWROOM_STATE.applicationId)) +
              " | " + SHOWROOM_STATE.rendererBackend + " | Z-UP METRES | SIMULATED_UNREVIEWED");
          hudCtx.fillText(hdrText, compactHud ? 8 : 14, compactHud ? 17 : 22);
        }

        function drawScene2DFallback(ctx, scene) {
          var cssW = scene.cssW, cssH = scene.cssH, dpr = scene.dpr;
          var pxW = Math.round(cssW * dpr), pxH = Math.round(cssH * dpr);
          if (canvas.width !== pxW || canvas.height !== pxH) {
            canvas.width = pxW;
            canvas.height = pxH;
          }
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          var bgGrad = ctx.createLinearGradient(0, 0, 0, cssH);
          bgGrad.addColorStop(0, "#0b1320");
          bgGrad.addColorStop(1, "#162234");
          ctx.fillStyle = bgGrad;
          ctx.fillRect(0, 0, cssW, cssH);

          function toCam(pt) {
            var vx = pt[0] - scene.eye[0], vy = pt[1] - scene.eye[1], vz = pt[2] - scene.eye[2];
            return [
              vx * scene.rgt[0] + vy * scene.rgt[1] + vz * scene.rgt[2],
              vx * scene.cup[0] + vy * scene.cup[1] + vz * scene.cup[2],
              vx * scene.fwd[0] + vy * scene.fwd[1] + vz * scene.fwd[2]
            ];
          }
          function projCam(cp) {
            return { x: cssW * 0.5 + (cp[0] / cp[2]) * scene.fovScale, y: cssH * 0.54 - (cp[1] / cp[2]) * scene.fovScale, z: cp[2] };
          }
          function drawClippedLine(p0, p1) {
            var c0 = toCam(p0), c1 = toCam(p1), zN = 0.25;
            if (c0[2] < zN && c1[2] < zN) { return; }
            if (c0[2] < zN) {
              var t0 = (zN - c0[2]) / (c1[2] - c0[2]);
              c0 = [c0[0] + t0 * (c1[0] - c0[0]), c0[1] + t0 * (c1[1] - c0[1]), zN];
            } else if (c1[2] < zN) {
              var t1 = (zN - c1[2]) / (c0[2] - c1[2]);
              c1 = [c1[0] + t1 * (c0[0] - c1[0]), c1[1] + t1 * (c0[1] - c1[1]), zN];
            }
            var s0 = projCam(c0), s1 = projCam(c1);
            ctx.beginPath(); ctx.moveTo(s0.x, s0.y); ctx.lineTo(s1.x, s1.y); ctx.stroke();
          }

          ctx.lineWidth = 1;
          for (var g = -scene.gridHalf; g <= scene.gridHalf; g += scene.gridStep) {
            var major = (g % (scene.gridStep * 2) === 0);
            ctx.strokeStyle = major ? "rgba(148,163,184,0.28)" : "rgba(148,163,184,0.12)";
            drawClippedLine([g, -scene.gridHalf, 0], [g, scene.gridHalf, 0]);
            drawClippedLine([-scene.gridHalf, g, 0], [scene.gridHalf, g, 0]);
          }

          scene.pads.forEach(function (pad) {
            var fx = pad.fx * 0.5, fy = pad.fy * 0.5;
            var worldQuad = [
              [pad.cx - fx, pad.cy - fy, 0.01], [pad.cx + fx, pad.cy - fy, 0.01],
              [pad.cx + fx, pad.cy + fy, 0.01], [pad.cx - fx, pad.cy + fy, 0.01]
            ];
            var clipped = clipPolyNear(worldQuad.map(toCam), 0.25);
            if (clipped.length < 3) { return; }
            ctx.fillStyle = pad.partGlow ? "rgba(250,204,21,0.28)" : (pad.isMpg ? "rgba(56,189,248,0.14)" : "rgba(148,163,184,0.08)");
            ctx.strokeStyle = pad.partGlow ? "rgba(250,204,21,0.92)" : (pad.isMpg ? "rgba(56,189,248,0.55)" : "rgba(148,163,184,0.28)");
            ctx.lineWidth = pad.partGlow ? 2.0 : 1.0;
            ctx.beginPath();
            clipped.forEach(function (cp, idx) {
              var sp = projCam(cp);
              if (idx === 0) { ctx.moveTo(sp.x, sp.y); } else { ctx.lineTo(sp.x, sp.y); }
            });
            ctx.closePath(); ctx.fill(); ctx.stroke();
          });

          var lightDir = [0.52, -0.44, 0.73];
          var polys = [];
          scene.drawList.forEach(function (item) {
            var isSelected = (scene.selectedDraw === item);
            var faces = item.shape === "cylinder"
              ? buildOrientedCylinderFaces(item.center, item.rot, item.dims)
              : buildOrientedBoxFaces(item.center, item.rot, item.dims);
            faces.forEach(function (f) {
              var fc = [0, 0, 0];
              for (var i = 0; i < f.pts.length; i++) {
                fc[0] += f.pts[i][0]; fc[1] += f.pts[i][1]; fc[2] += f.pts[i][2];
              }
              fc[0] /= f.pts.length; fc[1] /= f.pts.length; fc[2] /= f.pts.length;
              var toEye = [scene.eye[0] - fc[0], scene.eye[1] - fc[1], scene.eye[2] - fc[2]];
              if (toEye[0] * f.n[0] + toEye[1] * f.n[1] + toEye[2] * f.n[2] <= 0) { return; }
              var clipped = clipPolyNear(f.pts.map(toCam), 0.25);
              if (clipped.length < 3) { return; }
              var projPts = [], depthSum = 0;
              for (var j = 0; j < clipped.length; j++) {
                var pp = projCam(clipped[j]);
                projPts.push(pp);
                depthSum += pp.z;
              }
              var ndl = Math.max(0, f.n[0] * lightDir[0] + f.n[1] * lightDir[1] + f.n[2] * lightDir[2]);
              var hemi = 0.44 + 0.14 * (f.n[2] * 0.5 + 0.5) + 0.52 * ndl;
              polys.push({
                pts: projPts,
                depth: depthSum / projPts.length,
                fill: shadeColor(item.rgb, hemi, item.alpha),
                stroke: isSelected
                  ? "#38f2ff"
                  : (item.isMatch ? "#fef08a" : (scene.showWireframe ? "rgba(226,232,240,0.72)" : (item.isDim ? "rgba(148,163,184,0.16)" : "rgba(15,23,42,0.52)"))),
                lineWidth: isSelected ? 2.4 : (item.isMatch ? 1.8 : 0.9)
              });
            });
          });

          polys.sort(function (a, b) { return b.depth - a.depth; });
          polys.forEach(function (poly) {
            ctx.fillStyle = poly.fill;
            ctx.strokeStyle = poly.stroke;
            ctx.lineWidth = poly.lineWidth;
            ctx.beginPath();
            poly.pts.forEach(function (pt, idx) {
              if (idx === 0) { ctx.moveTo(pt.x, pt.y); } else { ctx.lineTo(pt.x, pt.y); }
            });
            ctx.closePath(); ctx.fill(); ctx.stroke();
          });

          if (scene.clearanceBoxes.length > 0) {
            ctx.strokeStyle = "rgba(56,220,165,0.75)";
            ctx.lineWidth = 1.2;
            scene.clearanceBoxes.forEach(function (cb) {
              var hx = cb.dims[0] * 0.5, hy = cb.dims[1] * 0.5, hz = cb.dims[2] * 0.5;
              var cx = cb.center[0], cy = cb.center[1], cz = cb.center[2];
              var p = [
                [cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz], [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
                [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz], [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz]
              ];
              [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]].forEach(function (e) {
                drawClippedLine(p[e[0]], p[e[1]]);
              });
            });
          }

          drawHudOverlay(ctx, scene, false);
        }

        function getViewportCssSize() {
          var w = 0;
          if (viewport && viewport.clientWidth && viewport.clientWidth > 60) { w = viewport.clientWidth; }
          else if (canvas && canvas.getBoundingClientRect) {
            var r = canvas.getBoundingClientRect();
            if (r && r.width && r.width > 60) { w = r.width; }
          }
          if (!w || !Number.isFinite(w)) { w = 960; }
          var cssW = Math.max(320, Math.min(1920, Math.round(w)));
          var cssH = Math.max(200, Math.round((cssW * 9) / 16));
          return { cssW: cssW, cssH: cssH };
        }

        function drawScene() {
          var dpr = (typeof window !== "undefined" && window.devicePixelRatio) ? Math.min(2, window.devicePixelRatio) : 1;
          var sz = getViewportCssSize();
          var scene = buildDrawListAndScene(sz.cssW, sz.cssH);
          scene.dpr = dpr;
          if (webglRenderer) {
            webglRenderer.render(scene);
            var hudCtx = hudCanvas.getContext ? hudCanvas.getContext("2d") : null;
            drawHudOverlay(hudCtx, scene, true);
          } else {
            var ctx2d = canvas.getContext ? canvas.getContext("2d") : null;
            if (ctx2d) { drawScene2DFallback(ctx2d, scene); }
          }
        }

        function pickAtCanvasXY(px, py, allowCarPriority) {
          if (!lastCamBasis) {
            var sz0 = getViewportCssSize();
            buildDrawListAndScene(sz0.cssW, sz0.cssH);
          }
          if (!lastCamBasis) { return null; }
          var b = lastCamBasis;
          var nx = (px - b.cssW * 0.5) / b.fovScale;
          var ny = (b.cssH * 0.54 - py) / b.fovScale;
          var dir = [
            b.fwd[0] + nx * b.rgt[0] + ny * b.cup[0],
            b.fwd[1] + nx * b.rgt[1] + ny * b.cup[1],
            b.fwd[2] + nx * b.rgt[2] + ny * b.cup[2]
          ];
          var dlen = Math.sqrt(dir[0] * dir[0] + dir[1] * dir[1] + dir[2] * dir[2]) || 1;
          dir = [dir[0] / dlen, dir[1] / dlen, dir[2] / dlen];
          // Car-bypass picking: prioritize solid engineering parts over translucent ReferenceEnvelope cars.
          var bestSolidT = 1e9, bestSolidMeta = null;
          var bestCarT = 1e9, bestCarMeta = null;
          for (var i = 0; i < lastDrawList.length; i++) {
            var item = lastDrawList[i];
            var t = rayObbIntersect(b.eye, dir, item.center, item.rot, item.dims);
            if (t !== null) {
              var isCar = item.meta && item.meta.subsystem === "ReferenceEnvelope";
              if (isCar) {
                if (t < bestCarT) { bestCarT = t; bestCarMeta = item.meta; }
              } else {
                if (t < bestSolidT) { bestSolidT = t; bestSolidMeta = item.meta; }
              }
            }
          }
          if (allowCarPriority && bestCarMeta && bestCarT < bestSolidT) {
            return bestCarMeta;
          }
          return bestSolidMeta || bestCarMeta;
        }

        function setMode(nextMode) {
          SHOWROOM_STATE.mode = nextMode;
          btnCollective.setAttribute("aria-pressed", nextMode === "collective" ? "true" : "false");
          btnIndiv.setAttribute("aria-pressed", nextMode === "individual" ? "true" : "false");
          SHOWROOM_STATE.selectedHit = null;
          fitCamera();
          updateInspector();
          drawScene();
        }

        function focusEquipment(eqId, appIdOpt) {
          if (!eqById[eqId]) { return; }
          SHOWROOM_STATE.equipmentId = eqId;
          eqSelect.value = eqId;
          if (appIdOpt) { SHOWROOM_STATE.applicationId = appIdOpt; }
          populateApplications(eqId);
          setMode("individual");
        }

        function stopAnimation() {
          SHOWROOM_STATE.animating = false;
          SHOWROOM_STATE.animLastTs = null;
          if (SHOWROOM_STATE.animHandle !== null && typeof window !== "undefined" && window.cancelAnimationFrame) {
            window.cancelAnimationFrame(SHOWROOM_STATE.animHandle);
          }
          SHOWROOM_STATE.animHandle = null;
          animBtn.textContent = "Play Lift/Shuttle Cycle";
        }

        function toggleAnimation() {
          if (SHOWROOM_STATE.animating) { stopAnimation(); return; }
          var reduce = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
          if (reduce) {
            SHOWROOM_STATE.cycleFrac = SHOWROOM_STATE.cycleFrac > 0.25 ? 0.0 : 0.5;
            slCycle.value = String(Math.round(SHOWROOM_STATE.cycleFrac * 100));
            slCycleOut.textContent = slCycle.value + "%";
            drawScene();
            return;
          }
          SHOWROOM_STATE.animating = true;
          SHOWROOM_STATE.animLastTs = (typeof performance !== "undefined" && performance.now) ? performance.now() : null;
          animBtn.textContent = "Pause Cycle";
          function step(ts) {
            if (!SHOWROOM_STATE.animating) { return; }
            var now = (typeof ts === "number" && Number.isFinite(ts)) ? ts : ((typeof performance !== "undefined" && performance.now) ? performance.now() : null);
            var deltaFrac = 0.008;
            if (now !== null && SHOWROOM_STATE.animLastTs !== null) {
              var dtS = Math.max(0.0, Math.min(0.1, (now - SHOWROOM_STATE.animLastTs) / 1000.0));
              deltaFrac = dtS / 10.0;
            }
            SHOWROOM_STATE.animLastTs = now;
            SHOWROOM_STATE.cycleFrac = (SHOWROOM_STATE.cycleFrac + deltaFrac) % 1.0;
            var pct = Math.round(SHOWROOM_STATE.cycleFrac * 100);
            slCycle.value = String(pct);
            slCycleOut.textContent = pct + "%";
            drawScene();
            if (typeof window !== "undefined" && window.requestAnimationFrame) {
              SHOWROOM_STATE.animHandle = window.requestAnimationFrame(step);
            }
          }
          step(SHOWROOM_STATE.animLastTs);
        }

        if (typeof document.addEventListener === "function") {
          document.addEventListener("visibilitychange", function () {
            if (document.hidden) { stopAnimation(); }
          });
        }
        if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
          window.addEventListener("resize", function () { drawScene(); });
        }
        canvas.addEventListener("webglcontextlost", function (ev) {
          if (ev && ev.preventDefault) { ev.preventDefault(); }
          stopAnimation();
          webglRenderer = null;
          SHOWROOM_STATE.rendererBackend = "2D-Fallback";
        });
        canvas.addEventListener("webglcontextrestored", function () {
          webglRenderer = createWebGLRenderer(canvas);
          SHOWROOM_STATE.rendererBackend = webglRenderer ? webglRenderer.backend : "2D-Fallback";
          drawScene();
        });

        btnCollective.addEventListener("click", function () { setMode("collective"); });
        btnIndiv.addEventListener("click", function () { setMode("individual"); });
        eqSelect.addEventListener("change", function () {
          SHOWROOM_STATE.equipmentId = eqSelect.value;
          populateApplications(eqSelect.value);
          if (SHOWROOM_STATE.mode !== "individual") { setMode("individual"); }
          else { fitCamera(); updateInspector(); drawScene(); }
        });
        appSelect.addEventListener("change", function () {
          SHOWROOM_STATE.applicationId = appSelect.value;
          if (SHOWROOM_STATE.mode !== "individual") { setMode("individual"); }
          else { fitCamera(); updateInspector(); drawScene(); }
        });
        partSelect.addEventListener("change", function () {
          SHOWROOM_STATE.highlightPartId = partSelect.value;
          updateInspector();
          drawScene();
        });
        slExplode.addEventListener("input", function () {
          SHOWROOM_STATE.explodeFrac = Number(slExplode.value) / 100.0;
          slExplodeOut.textContent = slExplode.value + "%";
          drawScene();
        });
        slCycle.addEventListener("input", function () {
          stopAnimation();
          SHOWROOM_STATE.cycleFrac = Number(slCycle.value) / 100.0;
          slCycleOut.textContent = slCycle.value + "%";
          drawScene();
        });

        var dragging = false, panning = false, moved = false, wasMultiTouch = false, lastX = 0, lastY = 0;
        var activePointers = Object.create(null);
        var lastPinchDist = 0, lastPinchMidX = 0, lastPinchMidY = 0;
        function activePointerIds() { return Object.keys(activePointers); }
        canvas.addEventListener("contextmenu", function (ev) { if (ev.preventDefault) { ev.preventDefault(); } });
        canvas.addEventListener("pointerdown", function (ev) {
          var pid = ev.pointerId !== undefined ? String(ev.pointerId) : "mouse";
          activePointers[pid] = { x: ev.clientX || 0, y: ev.clientY || 0 };
          var ids = activePointerIds();
          if (ids.length >= 2) {
            wasMultiTouch = true;
            moved = true;
            var p0 = activePointers[ids[0]], p1 = activePointers[ids[1]];
            lastPinchDist = Math.hypot(p1.x - p0.x, p1.y - p0.y) || 1;
            lastPinchMidX = (p0.x + p1.x) * 0.5;
            lastPinchMidY = (p0.y + p1.y) * 0.5;
          } else {
            wasMultiTouch = false;
            dragging = true;
            panning = !!(ev.shiftKey || ev.button === 2 || ((ev.buttons || 0) & 2));
            moved = false;
            lastX = ev.clientX || 0;
            lastY = ev.clientY || 0;
          }
          if (canvas.setPointerCapture && ev.pointerId !== undefined) {
            canvas.setPointerCapture(ev.pointerId);
          }
        });
        canvas.addEventListener("pointermove", function (ev) {
          var pid = ev.pointerId !== undefined ? String(ev.pointerId) : "mouse";
          if (activePointers[pid]) {
            activePointers[pid] = { x: ev.clientX || 0, y: ev.clientY || 0 };
          }
          var ids = activePointerIds();
          if (ids.length >= 2) {
            var p0 = activePointers[ids[0]], p1 = activePointers[ids[1]];
            var curDist = Math.hypot(p1.x - p0.x, p1.y - p0.y) || 1;
            var midX = (p0.x + p1.x) * 0.5, midY = (p0.y + p1.y) * 0.5;
            if (lastPinchDist > 1) {
              SHOWROOM_STATE.cam.dist = clampDist(SHOWROOM_STATE.cam.dist * (lastPinchDist / curDist));
            }
            if (lastCamBasis) {
              var pdx = midX - lastPinchMidX, pdy = midY - lastPinchMidY;
              var ps = SHOWROOM_STATE.cam.dist * 0.0018;
              SHOWROOM_STATE.cam.target = [
                SHOWROOM_STATE.cam.target[0] - pdx * ps * lastCamBasis.rgt[0] + pdy * ps * lastCamBasis.cup[0],
                SHOWROOM_STATE.cam.target[1] - pdx * ps * lastCamBasis.rgt[1] + pdy * ps * lastCamBasis.cup[1],
                Math.max(0.0, SHOWROOM_STATE.cam.target[2] - pdx * ps * lastCamBasis.rgt[2] + pdy * ps * lastCamBasis.cup[2])
              ];
            }
            lastPinchDist = curDist;
            lastPinchMidX = midX;
            lastPinchMidY = midY;
            drawScene();
            return;
          }
          if (!dragging) { return; }
          var dx = (ev.clientX || 0) - lastX, dy = (ev.clientY || 0) - lastY;
          if (Math.abs(dx) + Math.abs(dy) > 3) { moved = true; }
          lastX = ev.clientX || 0;
          lastY = ev.clientY || 0;
          if (panning && lastCamBasis) {
            var pScale = SHOWROOM_STATE.cam.dist * 0.0018;
            SHOWROOM_STATE.cam.target = [
              SHOWROOM_STATE.cam.target[0] - dx * pScale * lastCamBasis.rgt[0] + dy * pScale * lastCamBasis.cup[0],
              SHOWROOM_STATE.cam.target[1] - dx * pScale * lastCamBasis.rgt[1] + dy * pScale * lastCamBasis.cup[1],
              Math.max(0.0, SHOWROOM_STATE.cam.target[2] - dx * pScale * lastCamBasis.rgt[2] + dy * pScale * lastCamBasis.cup[2])
            ];
          } else {
            SHOWROOM_STATE.cam.yaw -= dx * 0.008;
            SHOWROOM_STATE.cam.pitch = Math.max(0.06, Math.min(1.50, SHOWROOM_STATE.cam.pitch + dy * 0.008));
          }
          drawScene();
        });
        function clearPointerState(ev) {
          var pid = ev && ev.pointerId !== undefined ? String(ev.pointerId) : "mouse";
          delete activePointers[pid];
          if (activePointerIds().length < 2) { lastPinchDist = 0; }
          if (activePointerIds().length === 0) {
            dragging = false;
            panning = false;
          }
        }
        canvas.addEventListener("pointercancel", function (ev) {
          clearPointerState(ev);
          wasMultiTouch = false;
          moved = true;
        });
        canvas.addEventListener("pointerup", function (ev) {
          var wasDragging = dragging;
          var wasPan = panning;
          var isPrimary = (ev.button === undefined || ev.button === 0);
          clearPointerState(ev);
          if (!wasDragging) { return; }
          if (!moved && !wasPan && !wasMultiTouch && isPrimary && canvas.getBoundingClientRect) {
            var rect = canvas.getBoundingClientRect();
            var szP = lastCamBasis ? { cssW: lastCamBasis.cssW, cssH: lastCamBasis.cssH } : getViewportCssSize();
            var px = ((ev.clientX || 0) - rect.left) * (szP.cssW / (rect.width || szP.cssW));
            var py = ((ev.clientY || 0) - rect.top) * (szP.cssH / (rect.height || szP.cssH));
            SHOWROOM_STATE.selectedHit = pickAtCanvasXY(px, py, !!ev.altKey);
            updateInspector();
            drawScene();
          }
        });
        canvas.addEventListener("wheel", function (ev) {
          if (ev.preventDefault) { ev.preventDefault(); }
          zoomBy((ev.deltaY || 0) > 0 ? 1.12 : 0.89);
        }, { passive: false });
        canvas.addEventListener("keydown", function (ev) {
          if (ev.key === "ArrowLeft" || ev.key === "a") { SHOWROOM_STATE.cam.yaw += 0.14; }
          else if (ev.key === "ArrowRight" || ev.key === "d") { SHOWROOM_STATE.cam.yaw -= 0.14; }
          else if (ev.key === "ArrowUp" || ev.key === "w") { SHOWROOM_STATE.cam.pitch = Math.min(1.50, SHOWROOM_STATE.cam.pitch + 0.1); }
          else if (ev.key === "ArrowDown" || ev.key === "s") { SHOWROOM_STATE.cam.pitch = Math.max(0.06, SHOWROOM_STATE.cam.pitch - 0.1); }
          else if (ev.key === "+" || ev.key === "=") { SHOWROOM_STATE.cam.dist = clampDist(SHOWROOM_STATE.cam.dist * 0.86); }
          else if (ev.key === "-" || ev.key === "_") { SHOWROOM_STATE.cam.dist = clampDist(SHOWROOM_STATE.cam.dist * 1.15); }
          else { return; }
          if (ev.preventDefault) { ev.preventDefault(); }
          drawScene();
        });

        SHOWROOM_API = {
          focusEquipment: focusEquipment,
          focusEquipmentVariant: function (eqId, appId) { focusEquipment(eqId, appId); },
          highlightPart: function (partId) {
            SHOWROOM_STATE.highlightPartId = partId;
            partSelect.value = sharedPartById[partId] ? partId : "";
            setMode("collective");
          },
          stopAnimation: stopAnimation,
          redraw: drawScene,
          exportText: exportActiveViewText,
          getState: function () { return SHOWROOM_STATE; }
        };

        populateApplications(SHOWROOM_STATE.equipmentId);
        fitCamera();
        updateInspector();
        drawScene();
      }

      function renderCatalog() {
        var root = document.getElementById("content-catalog");
        var cat = BUNDLE.equipment_catalog;
        if (!root || !cat) {
          return;
        }
        var eqById = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) { eqById[eq.equipment_id] = eq; });
        var toolsById = Object.create(null);
        (cat.tooling_catalog || []).forEach(function (t) { toolsById[t.tooling_id] = t; });
        var matsById = Object.create(null);
        (cat.interchangeability_matrix.material_rollup || []).forEach(function (m) { matsById[m.material_id] = m; });
        var partById = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) {
          eq.parts.forEach(function (pt) {
            if (!partById[pt.part_id]) { partById[pt.part_id] = pt; }
          });
        });

        root.appendChild(el("h2", { textContent: "Equipment Catalog, Interchangeable Parts, Materials, Fleet Kit Planner & Space/Time DB" }));
        root.appendChild(el("p", {
          textContent: "Engineering & theoretical-creation focus: " + cat.research_scope_boundary.focus +
            " Currency=" + cat.currency + " (quotes_obtained=" + cat.quotes_obtained +
            ", commercial_distribution_in_scope=" + cat.commercial_distribution_in_scope + ")."
        }));

        var c = cat.counts;
        var grid = el("div", { className: "kpi-grid" });
        [
          ["Catalog Equipment", String(c.equipment_total) + " total"],
          ["Modeled Concepts", String(c.modeled_concepts) + " (MPG-01, CTL-01, BUNKER-01 + 5 ACMS)"],
          ["CTL-01 Attachments", String(c.attachment_concepts) + " implements"],
          ["Fleet Placeholders", String(c.fleet_placeholders) + " R0 slots"],
          ["Shared Materials", String(c.materials_total) + " classes"],
          ["Multi-Equipment Parts", String(c.interchangeable_parts_used_by_multiple_equipment) + " / " + c.shared_parts_total],
          ["Canonical Tooling", String(c.tooling_total || (cat.tooling_catalog || []).length) + " shop tools"],
          ["Application Profiles", String(c.applications_total) + " configs"]
        ].forEach(function (pair) {
          grid.appendChild(el("div", { className: "kpi" }, [
            el("div", { className: "kpi-label", textContent: pair[0] }),
            el("div", { className: "kpi-value", textContent: pair[1] })
          ]));
        });
        root.appendChild(grid);

        // Comparative SVG Chart 1: OCE-MPG-01 Architectural Variants Space/Time & Cost
        var mpgEq = eqById["OCE-MPG-01"];
        if (mpgEq && mpgEq.application_evaluations.length > 0) {
          var vApps = mpgEq.application_evaluations;
          var maxFp = vApps.reduce(function (m, a) { return Math.max(m, a.footprint_m2); }, 1);
          var maxCyc = vApps.reduce(function (m, a) { return Math.max(m, a.cycle_time_s); }, 1);
          var vSvg = svgEl("svg", {
            id: "oce-mpg-variants-svg",
            role: "img",
            "aria-label": "OCE-MPG-01 variant comparison of footprint area and retrieval cycle time",
            viewBox: "0 0 680 185",
            width: "100%",
            style: "max-width: 680px; display: block;"
          }, [
            svgEl("title", {}, ["OCE-MPG-01 Variant Comparison: Footprint (m2) and Retrieval Cycle Time (s)"])
          ]);
          vApps.forEach(function (app, idx) {
            var y = 16 + idx * 40;
            var wFp = Math.max(6, Math.round((app.footprint_m2 / maxFp) * 190));
            var wCyc = Math.max(6, Math.round((app.cycle_time_s / maxCyc) * 190));
            vSvg.appendChild(svgEl("text", { x: 6, y: y + 14, fill: "currentColor", "font-size": 11, "font-family": "monospace" }, [app.application_id.replace("APP-MPG-", "")]));
            vSvg.appendChild(svgEl("rect", { x: 155, y: y + 2, width: wFp, height: 11, rx: 2, fill: "var(--chart-diy)" }));
            vSvg.appendChild(svgEl("text", { x: 161 + wFp, y: y + 11, fill: "currentColor", "font-size": 10, "font-family": "monospace" }, [fmt(app.footprint_m2, 1) + " m2 | H=" + fmt(app.height_m, 1) + " m"]));
            vSvg.appendChild(svgEl("rect", { x: 155, y: y + 16, width: wCyc, height: 11, rx: 2, fill: "var(--chart-hybrid)" }));
            vSvg.appendChild(svgEl("text", { x: 161 + wCyc, y: y + 25, fill: "currentColor", "font-size": 10, "font-family": "monospace" }, [fmt(app.cycle_time_s, 1) + " s | $" + fmt(app.scaled_synthetic_cost_usd, 0)]));
          });
          root.appendChild(el("div", { className: "chart-box" }, [
            el("p", { className: "mono", style: "margin: 0 0 0.35rem;", textContent: "OCE-MPG-01 Variants: Footprint & Height (blue) vs. Retrieval Cycle Time & Synthetic Cost (green)" }),
            vSvg
          ]));
        }

        // Comparative SVG Chart 2: Modeled Concepts & Fleet Equipment Mass & Shared-Part Ratio
        var topMassEqs = cat.equipment_summaries.filter(function (eq) {
          return eq.modeling_status !== "attachment_concept";
        });
        var maxMass = topMassEqs.reduce(function (m, eq) { return Math.max(m, eq.total_part_mass_kg); }, 1);
        var mSvgH = 24 + topMassEqs.length * 28;
        var mSvg = svgEl("svg", {
          id: "oce-fleet-mass-svg",
          role: "img",
          "aria-label": "Modeled concepts and fleet equipment synthetic mass and shared part interchangeability",
          viewBox: "0 0 680 " + mSvgH,
          width: "100%",
          style: "max-width: 680px; display: block;"
        }, [
          svgEl("title", {}, ["Modeled and Fleet Equipment Mass (kg) and Shared-Part Ratio (%)"])
        ]);
        topMassEqs.forEach(function (eq, idx) {
          var y = 14 + idx * 28;
          var wM = Math.max(4, Math.round((eq.total_part_mass_kg / maxMass) * 320));
          mSvg.appendChild(svgEl("text", { x: 6, y: y + 14, fill: "currentColor", "font-size": 11, "font-family": "monospace" }, [eq.equipment_id]));
          mSvg.appendChild(svgEl("rect", { x: 135, y: y + 3, width: wM, height: 15, rx: 3, fill: eq.equipment_id === "OCE-MPG-01" ? "var(--chart-hybrid)" : "var(--chart-diy)" }));
          mSvg.appendChild(svgEl("text", { x: 143 + wM, y: y + 14, fill: "currentColor", "font-size": 11, "font-family": "monospace" }, [
            fmt(eq.total_part_mass_kg, 0) + " kg | " + fmt(eq.interchangeability_ratio * 100, 0) + "% shared"
          ]));
        });
        root.appendChild(el("div", { className: "chart-box" }, [
          el("p", { className: "mono", style: "margin: 0 0 0.35rem;", textContent: "Modeled Concepts & Fleet Equipment: Synthetic Mass (kg) & Multi-Equipment Shared-Part Ratio" }),
          mSvg
        ]));

        // Interactive Multi-Equipment Fleet / Kit Consolidation Planner
        var kitCard = el("div", { id: "cat-kit-planner", className: "card", style: "margin-bottom: 1.15rem;" });
        kitCard.appendChild(el("h3", { style: "margin-top: 0;", textContent: "Multi-Equipment Fleet / Kit Consolidation Planner (Interchangeable BOM Rollup)" }));
        kitCard.appendChild(el("p", {
          textContent: "Select multiple equipment entries and quantities to compute consolidated shared-part SKU savings, unified shop tooling, multi-material tonnage, and combined fabrication hours."
        }));
        var kitPresets = el("div", { className: "sr-chip-bar", style: "margin-bottom: 0.65rem;" });
        var kitState = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) {
          kitState[eq.equipment_id] = {
            qty: (eq.equipment_id === "OCE-MPG-01" || eq.equipment_id === "OCE-CTL-01") ? 1 : 0,
            appId: eq.application_evaluations[0] ? eq.application_evaluations[0].application_id : ""
          };
        });
        var extraKitRows = [];
        var kitControlsHost = el("div", { className: "sr-kit-grid" });
        var kitExtraHost = el("div", { id: "cat-kit-extra-bar", className: "sr-toolbar", style: "margin-bottom: 0.65rem;" });
        var kitExtraListHost = el("div", { id: "cat-kit-extra-list", style: "margin-bottom: 0.65rem;" });
        var kitResultsHost = el("div", { id: "cat-kit-results" });

        function applyKitPreset(presetMap, extrasOpt) {
          cat.equipment_summaries.forEach(function (eq) {
            var spec = presetMap[eq.equipment_id];
            kitState[eq.equipment_id].qty = spec ? spec.qty : 0;
            if (spec && spec.appId) { kitState[eq.equipment_id].appId = spec.appId; }
          });
          extraKitRows = extrasOpt ? extrasOpt.slice() : [];
          syncKitInputs();
          renderExtraKitRows();
          renderKitResults();
        }
        [
          ["Garage + Loader Yard", { "OCE-MPG-01": { qty: 1, appId: "APP-MPG-COMPACT-2L3B" }, "OCE-CTL-01": { qty: 1 }, "OCE-ATT-BUCKET": { qty: 1 }, "OCE-ATT-FORKS": { qty: 1 } }],
          ["All-Chain Garage + Fleet", { "OCE-MPG-01": { qty: 1, appId: "APP-MPG-ALL-CHAIN-2L3B" }, "OCE-CTL-01": { qty: 1 }, "OCE-ROVER-01": { qty: 2 } }],
          ["Dual-Variant MPG Site", { "OCE-MPG-01": { qty: 1, appId: "APP-MPG-COMPACT-2L3B" }, "OCE-CTL-01": { qty: 1 } }, [{ eqId: "OCE-MPG-01", appId: "APP-MPG-STACKER-2CAR", qty: 1 }]],
          ["Full 3-Concept Pack", { "OCE-MPG-01": { qty: 1, appId: "APP-MPG-COMPACT-2L3B" }, "OCE-CTL-01": { qty: 1 }, "BUNKER-01": { qty: 1 } }],
          ["Clear Kit", {}]
        ].forEach(function (pDef) {
          var pb = el("button", { type: "button", className: "sr-btn-sec", textContent: pDef[0] });
          pb.addEventListener("click", function () { applyKitPreset(pDef[1], pDef[2]); });
          kitPresets.appendChild(pb);
        });
        kitCard.appendChild(kitPresets);

        // Multi-variant extra row builder (allows adding a second variant of the same equipment in one kit)
        var multiVarEqs = cat.equipment_summaries.filter(function (eq) { return eq.application_evaluations.length > 1; });
        var extraEqSel = el("select", { id: "kit-extra-eq", className: "sr-select", "aria-label": "Equipment for additional variant row" });
        var extraAppSel = el("select", { id: "kit-extra-app", className: "sr-select", "aria-label": "Application variant for additional row" });
        var extraQtyIn = el("input", { id: "kit-extra-qty", type: "number", min: "1", max: "20", value: "1", className: "sr-qty", "aria-label": "Quantity for additional variant row" });
        var extraAddBtn = el("button", { id: "kit-extra-add", type: "button", className: "sr-btn-sec", textContent: "+ Add Variant Row" });
        function populateExtraApps() {
          extraAppSel.innerHTML = "";
          var eq = eqById[extraEqSel.value];
          if (!eq) { return; }
          eq.application_evaluations.forEach(function (a) {
            extraAppSel.appendChild(el("option", { value: a.application_id, textContent: a.application_id.replace(/^APP-[A-Z0-9]+-/, "") }));
          });
          if (eq.application_evaluations.length > 1) {
            extraAppSel.value = eq.application_evaluations[1].application_id;
          }
        }
        multiVarEqs.forEach(function (eq) {
          extraEqSel.appendChild(el("option", { value: eq.equipment_id, textContent: eq.equipment_id }));
        });
        extraEqSel.addEventListener("change", populateExtraApps);
        populateExtraApps();
        extraAddBtn.addEventListener("click", function () {
          var eid = extraEqSel.value, aid = extraAppSel.value;
          var q = Math.max(1, Math.min(20, parseInt(extraQtyIn.value, 10) || 1));
          if (!eid || !aid) { return; }
          extraKitRows.push({ eqId: eid, appId: aid, qty: q });
          renderExtraKitRows();
          renderKitResults();
        });
        kitExtraHost.appendChild(el("div", { className: "sr-field" }, [el("label", { "for": "kit-extra-eq", textContent: "Add Second Variant (Equipment)" }), extraEqSel]));
        kitExtraHost.appendChild(el("div", { className: "sr-field" }, [el("label", { "for": "kit-extra-app", textContent: "Second Variant Profile" }), extraAppSel]));
        kitExtraHost.appendChild(el("div", { className: "sr-field" }, [el("label", { "for": "kit-extra-qty", textContent: "Qty" }), extraQtyIn]));
        kitExtraHost.appendChild(extraAddBtn);

        function renderExtraKitRows() {
          kitExtraListHost.innerHTML = "";
          if (extraKitRows.length === 0) { return; }
          var bar = el("div", { className: "sr-chip-bar" });
          bar.appendChild(el("span", { className: "mono", textContent: "Extra variant rows: " }));
          extraKitRows.forEach(function (er, idx) {
            var rm = el("button", {
              type: "button",
              className: "sr-btn-sec",
              textContent: er.eqId + ":" + er.appId.replace(/^APP-[A-Z0-9]+-/, "") + "*" + er.qty + " [x]"
            });
            rm.addEventListener("click", function () {
              extraKitRows.splice(idx, 1);
              renderExtraKitRows();
              renderKitResults();
            });
            bar.appendChild(rm);
          });
          kitExtraListHost.appendChild(bar);
        }

        var kitInputRefs = Object.create(null);
        cat.equipment_summaries.forEach(function (eq) {
          var row = el("div", { className: "sr-kit-row" });
          var qtyIn = el("input", {
            id: "kit-qty-" + eq.equipment_id,
            type: "number",
            min: "0",
            max: "20",
            value: String(kitState[eq.equipment_id].qty),
            className: "sr-qty",
            "aria-label": "Quantity for " + eq.equipment_id
          });
          qtyIn.addEventListener("input", function () {
            var v = Math.max(0, Math.min(20, parseInt(qtyIn.value, 10) || 0));
            kitState[eq.equipment_id].qty = v;
            renderKitResults();
          });
          row.appendChild(qtyIn);
          row.appendChild(el("span", { className: "mono", style: "font-weight:700;", textContent: eq.equipment_id }));
          row.appendChild(el("span", { className: "sr-kit-name", textContent: eq.name }));
          var appSel = null;
          if (eq.application_evaluations.length > 1) {
            appSel = el("select", { className: "sr-select sr-kit-variant", "aria-label": "Variant for " + eq.equipment_id });
            eq.application_evaluations.forEach(function (a) {
              appSel.appendChild(el("option", { value: a.application_id, textContent: a.application_id.replace(/^APP-[A-Z0-9]+-/, "") }));
            });
            appSel.value = kitState[eq.equipment_id].appId;
            appSel.addEventListener("change", function () {
              kitState[eq.equipment_id].appId = appSel.value;
              renderKitResults();
            });
            row.appendChild(appSel);
          }
          kitInputRefs[eq.equipment_id] = { qtyIn: qtyIn, appSel: appSel };
          kitControlsHost.appendChild(row);
        });
        kitCard.appendChild(kitControlsHost);
        kitCard.appendChild(kitExtraHost);
        kitCard.appendChild(kitExtraListHost);
        kitCard.appendChild(kitResultsHost);
        root.appendChild(kitCard);

        function syncKitInputs() {
          Object.keys(kitInputRefs).forEach(function (eid) {
            kitInputRefs[eid].qtyIn.value = String(kitState[eid].qty);
            if (kitInputRefs[eid].appSel) { kitInputRefs[eid].appSel.value = kitState[eid].appId; }
          });
        }

        function computeJsCutList(matTotals) {
          var specs = [
            ["MAT-STEEL-HSS-A500", "6.0 m HSS structural tube stick (8% offcut/kerf)", 305.16, 8.0],
            ["MAT-STEEL-A36", "1.5 x 3.0 m x 10 mm A36 plate sheet (12% skeleton)", 353.25, 12.0],
            ["MAT-STEEL-AR400", "1.5 x 3.0 m x 10 mm AR400 wear sheet (12% skeleton)", 353.25, 12.0],
            ["MAT-UHMWPE-GUIDE", "1.2 x 2.4 m x 25 mm UHMWPE polymer sheet (10% scrap)", 67.32, 10.0]
          ];
          var items = [];
          specs.forEach(function (sp) {
            var net = matTotals[sp[0]] || 0;
            if (net <= 1e-4) { return; }
            var gross = net / (1.0 - sp[3] / 100.0);
            var units = Math.max(1, Math.ceil(gross / sp[2]));
            items.push({ id: sp[0], fmt: sp[1], net: net, scrap: sp[3], gross: gross, units: units });
          });
          return items;
        }

        function computeJsAssemblyDag(fabH, asmH) {
          var st = [
            ["DAG-S1-FAB", "Shop cut, weld & subassembly fabrication", fabH, 0.85],
            ["DAG-S2-FRAME", "Base anchoring & primary structural framing", asmH * 0.30, 0.70],
            ["DAG-S3-MECH", "Wear guides, tracks & mechanical actuation", asmH * 0.35, 0.75],
            ["DAG-S4-PWR", "Hydraulics/powertrain, controls & safety interlocks", asmH * 0.20, 0.65],
            ["DAG-S5-COMM", "Integration, load-path check & cold commissioning", asmH * 0.15, 0.45]
          ];
          function sd(eff, pEff, n) { return n <= 1 ? eff : eff / (1.0 + (n - 1) * pEff); }
          var crews = [1, 2, 3, 4].map(function (n) {
            var s1 = sd(st[0][2], st[0][3], n);
            var s2 = sd(st[1][2], st[1][3], n);
            var s34 = n === 1
              ? (st[2][2] + st[3][2])
              : Math.max(sd(st[2][2], st[2][3], Math.max(1, Math.floor((n + 1) / 2))), sd(st[3][2], st[3][3], Math.max(1, n - Math.floor((n + 1) / 2))));
            var s5 = sd(st[4][2], st[4][3], n);
            var cp = s1 + s2 + s34 + s5;
            return { crew: n, cpH: cp, days: cp / 8.0 };
          });
          return { stages: st, crews: crews };
        }

        function renderKitResults() {
          kitResultsHost.innerHTML = "";
          // Coalesce duplicate (equipment_id, application_id) selections cleanly.
          var mergedMap = Object.create(null);
          var mergedKeys = [];
          function addSelection(eq, appId, q) {
            if (!eq || q <= 0) { return; }
            var app = eq.application_evaluations[0] || null;
            for (var i = 0; i < eq.application_evaluations.length; i++) {
              if (eq.application_evaluations[i].application_id === appId) { app = eq.application_evaluations[i]; break; }
            }
            var aid = app ? app.application_id : "";
            var key = eq.equipment_id + "::" + aid;
            if (!mergedMap[key]) {
              mergedMap[key] = { eq: eq, app: app, qty: 0 };
              mergedKeys.push(key);
            }
            mergedMap[key].qty += q;
          }
          cat.equipment_summaries.forEach(function (eq) {
            var st = kitState[eq.equipment_id];
            if (st && st.qty > 0) { addSelection(eq, st.appId, st.qty); }
          });
          extraKitRows.forEach(function (er) {
            addSelection(eqById[er.eqId], er.appId, er.qty);
          });
          var selected = mergedKeys.map(function (k) { return mergedMap[k]; });
          if (selected.length === 0) {
            kitResultsHost.appendChild(el("p", { className: "mono", textContent: "Select at least one equipment unit above to compute consolidated kit metrics." }));
            return;
          }
          var totalUnits = 0, sumSkus = 0, totalMass = 0, totalCost = 0, totalFab = 0, totalAsm = 0, totalFp = 0, maxShop = 0, maxCrew = 0;
          var partTotals = Object.create(null);
          var partSources = Object.create(null);
          var partMeta = Object.create(null);
          var matTotals = Object.create(null);
          var toolSet = Object.create(null);
          var cliSpecs = [];

          // Populate base part metadata (unit mass, unit cost, lead time, substitutability, service_interval_cycles)
          cat.equipment_summaries.forEach(function (eq) {
            eq.parts.forEach(function (pt) {
              if (!partMeta[pt.part_id]) {
                partMeta[pt.part_id] = {
                  name: pt.name,
                  unitMass: pt.quantity > 0 ? (pt.line_mass_kg / pt.quantity) : 0,
                  unitCost: pt.quantity > 0 ? (pt.line_synthetic_cost_usd / pt.quantity) : 0,
                  leadDays: pt.lead_time_days || 7,
                  subst: pt.substitutability || "adaptable_with_fab",
                  svcCyc: pt.service_interval_cycles
                };
              }
            });
            eq.application_evaluations.forEach(function (a) {
              (a.resolved_parts || []).forEach(function (rp) {
                if (!partMeta[rp.part_id]) {
                  partMeta[rp.part_id] = {
                    name: rp.name,
                    unitMass: rp.quantity > 0 ? (rp.line_mass_kg / rp.quantity) : 0,
                    unitCost: rp.quantity > 0 ? (rp.line_synthetic_cost_usd / rp.quantity) : 0,
                    leadDays: rp.lead_time_days || 7,
                    subst: rp.substitutability || "adaptable_with_fab",
                    svcCyc: null
                  };
                }
              });
            });
          });
          (cat.interchangeability_matrix.shared_parts_index || []).forEach(function (sp) {
            partMeta[sp.part_id] = {
              name: sp.name,
              unitMass: sp.unit_mass_kg,
              unitCost: sp.synthetic_unit_cost_usd,
              leadDays: sp.lead_time_days,
              subst: sp.substitutability,
              svcCyc: sp.service_interval_cycles
            };
          });

          selected.forEach(function (sel) {
            var eq = sel.eq, app = sel.app, q = sel.qty;
            var srcLabel = eq.equipment_id + (app && eq.application_evaluations.length > 1 ? (":" + app.application_id.replace(/^APP-[A-Z0-9]+-/, "")) : "");
            totalUnits += q;
            totalMass += (app ? app.scaled_mass_kg : eq.total_part_mass_kg) * q;
            totalCost += (app ? app.scaled_synthetic_cost_usd : eq.total_synthetic_part_cost_usd) * q;
            totalFab += (app ? app.scaled_fab_hours : eq.total_fab_hours) * q;
            totalAsm += (app ? app.scaled_assembly_hours : eq.total_assembly_hours) * q;
            totalFp += (app ? app.footprint_m2 : eq.footprint_m2) * q;
            if (eq.min_shop_area_m2 > maxShop) { maxShop = eq.min_shop_area_m2; }
            if (eq.recommended_crew > maxCrew) { maxCrew = eq.recommended_crew; }
            eq.shop_tooling.forEach(function (t) { toolSet[t] = true; });
            var matMap = (app && app.material_breakdown_kg) ? app.material_breakdown_kg : (eq.material_breakdown_kg || {});
            Object.keys(matMap).forEach(function (mid) {
              matTotals[mid] = (matTotals[mid] || 0) + matMap[mid] * q;
            });
            var resolved = (app && app.resolved_part_quantities) ? app.resolved_part_quantities : null;
            if (resolved) {
              var pKeys = Object.keys(resolved);
              sumSkus += pKeys.length;
              pKeys.forEach(function (pid) {
                partTotals[pid] = (partTotals[pid] || 0) + resolved[pid] * q;
                if (!partSources[pid]) { partSources[pid] = []; }
                if (partSources[pid].indexOf(srcLabel) === -1) { partSources[pid].push(srcLabel); }
              });
            } else {
              sumSkus += eq.parts.length;
              eq.parts.forEach(function (pt) {
                partTotals[pt.part_id] = (partTotals[pt.part_id] || 0) + pt.quantity * q;
                if (!partSources[pt.part_id]) { partSources[pt.part_id] = []; }
                if (partSources[pt.part_id].indexOf(srcLabel) === -1) { partSources[pt.part_id].push(srcLabel); }
              });
            }
            var spec = eq.equipment_id + (eq.application_evaluations.length > 1 && app ? (":" + app.application_id) : "") + (q > 1 ? ("*" + q) : "");
            cliSpecs.push(spec);
          });

          var uniquePids = Object.keys(partTotals).sort(function (a, b) {
            return (partSources[b].length - partSources[a].length) || (partTotals[b] - partTotals[a]) || (a < b ? -1 : 1);
          });
          var savedSkus = Math.max(0, sumSkus - uniquePids.length);
          var savingsPct = sumSkus > 0 ? (savedSkus / sumSkus) * 100.0 : 0.0;
          var toolIds = Object.keys(toolSet).sort();
          var toolPowers = toolIds.map(function (tid) { return toolsById[tid] ? toolsById[tid].power_kw : 0; }).sort(function (a, b) { return b - a; });
          var connectedKw = toolPowers.reduce(function (acc, kw) { return acc + kw; }, 0);
          var peakConcurrentKw = toolPowers.slice(0, 3).reduce(function (acc, kw) { return acc + kw; }, 0);
          var maxLeadDays = uniquePids.reduce(function (m, pid) {
            var ld = partMeta[pid] ? partMeta[pid].leadDays : 0;
            return Math.max(m, ld);
          }, 0);

          var kGrid = el("div", { className: "kpi-grid" });
          [
            ["Selected Units", String(selected.length) + " configs / " + totalUnits + " units"],
            ["SKU Reuse Reduction", "-" + fmt(savingsPct, 1) + "% (" + uniquePids.length + " vs " + sumSkus + " SKUs)"],
            ["Consolidated Mass", fmt(totalMass, 0) + " kg (" + fmt(totalMass / 1000, 2) + " t)"],
            ["Synthetic Kit Cost", fmt(totalCost, 0), cat.currency],
            ["Combined Shop Hours", fmt(totalFab + totalAsm, 1) + " h (" + fmt(totalFab, 0) + " fab + " + fmt(totalAsm, 0) + " asm)"],
            ["Footprint / Shop", fmt(totalFp, 1) + " m2 | min " + fmt(maxShop, 0) + " m2 (crew " + maxCrew + ")"],
            ["Max Part Lead Time", String(maxLeadDays) + " days"],
            ["Shop Power (Peak / Conn.)", fmt(peakConcurrentKw, 1) + " / " + fmt(connectedKw, 1) + " kW (" + toolIds.length + " tools)"]
          ].forEach(function (entry) {
            var valNode = entry[2]
              ? el("div", { className: "kpi-value" }, [
                  entry[1],
                  " ",
                  el("span", { className: "kpi-unit", textContent: entry[2] })
                ])
              : el("div", { className: "kpi-value", textContent: entry[1] });
            kGrid.appendChild(el("div", { className: "kpi" }, [
              el("div", { className: "kpi-label", textContent: entry[0] }),
              valNode
            ]));
          });
          kitResultsHost.appendChild(kGrid);

          // Full untruncated Consolidated Kit BOM (all unique SKUs)
          var bomWrap = el("div", { className: "table-wrap", tabindex: "0", role: "region", "aria-labelledby": "cap-kit-bom" });
          var bomTbl = el("table");
          bomTbl.appendChild(el("caption", { id: "cap-kit-bom", textContent: "Consolidated Multi-Equipment Kit BOM (All " + uniquePids.length + " SKUs, Shared Parts First)" }));
          var thead = el("thead");
          var htr = el("tr");
          ["Part ID", "Part Name", "Qty", "Lead (d)", "Substitutability", "Line Mass (kg)", "Synthetic Cost", "Shared In Kit By", "3D Highlight"].forEach(function (h) {
            htr.appendChild(el("th", { scope: "col", textContent: h }));
          });
          thead.appendChild(htr);
          bomTbl.appendChild(thead);
          var tbody = el("tbody");
          uniquePids.forEach(function (pid) {
            var tr = el("tr");
            var pm = partMeta[pid] || { name: pid, unitMass: 0, unitCost: 0, leadDays: 0, subst: "" };
            var qty = partTotals[pid];
            tr.appendChild(el("th", { scope: "row", className: "mono", textContent: pid }));
            tr.appendChild(el("td", { textContent: pm.name }));
            tr.appendChild(el("td", { className: "mono", textContent: String(qty) }));
            tr.appendChild(el("td", { className: "mono", textContent: String(pm.leadDays) }));
            tr.appendChild(el("td", { className: "mono", textContent: pm.subst }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(pm.unitMass * qty, 1) }));
            tr.appendChild(el("td", { className: "mono", textContent: "$" + fmt(pm.unitCost * qty, 0) }));
            tr.appendChild(el("td", { className: "mono", textContent: partSources[pid].join(", ") }));
            var tdBtn = el("td");
            var bHl = el("button", { type: "button", className: "sr-btn-sec", textContent: "Highlight in 3D" });
            bHl.addEventListener("click", function () {
              if (TAB_ACTIVATOR) { TAB_ACTIVATOR("tab-showroom"); }
              if (SHOWROOM_API) { SHOWROOM_API.highlightPart(pid); }
            });
            tdBtn.appendChild(bHl);
            tr.appendChild(tdBtn);
            tbody.appendChild(tr);
          });
          bomTbl.appendChild(tbody);
          bomWrap.appendChild(bomTbl);
          kitResultsHost.appendChild(bomWrap);

          var matIds = Object.keys(matTotals).sort(function (a, b) { return matTotals[b] - matTotals[a]; });
          if (matIds.length > 0) {
            kitResultsHost.appendChild(makeTable(
              "Consolidated Multi-Material Raw Tonnage (Selected Kit)",
              ["Material ID", "Material Class", "Mass (kg)", "Mass (t)", "Synthetic Raw Value"],
              matIds.map(function (mid) {
                var mInfo = matsById[mid];
                var kg = matTotals[mid];
                var val = mInfo ? (kg * mInfo.synthetic_cost_usd_per_kg) : 0;
                return [
                  { mono: true, text: mid },
                  mInfo ? mInfo.name : mid,
                  { mono: true, text: fmt(kg, 1) },
                  { mono: true, text: fmt(kg / 1000.0, 3) },
                  { mono: true, text: "$" + fmt(val, 0) }
                ];
              })
            ));
          }

          // Engineering Planner 1: Fabrication Cut-List & Raw Stock Nesting
          var cutItems = computeJsCutList(matTotals);
          if (cutItems.length > 0) {
            kitResultsHost.appendChild(makeTable(
              "Fabrication Cut-List & Raw Stock Nesting Estimator (Standard Sticks & Plate Sheets)",
              ["Material ID", "Standard Raw Stock Format", "Net Mass (kg)", "Scrap / Kerf", "Gross Stock (kg)", "Stock Units Required"],
              cutItems.map(function (ci) {
                return [
                  { mono: true, text: ci.id },
                  ci.fmt,
                  { mono: true, text: fmt(ci.net, 1) },
                  { mono: true, text: fmt(ci.scrap, 0) + "%" },
                  { mono: true, text: fmt(ci.gross, 1) },
                  { mono: true, text: String(ci.units) + " sticks/sheets" }
                ];
              })
            ));
          }

          // Engineering Planner 2: 5-Stage Assembly Precedence DAG & Crew-Parallel Critical Path
          var dag = computeJsAssemblyDag(totalFab, totalAsm);
          kitResultsHost.appendChild(makeTable(
            "Assembly Dependency DAG & Crew-Parallel Critical Path (8 h/day Shop Schedule)",
            ["Crew Size", "Critical Path (h)", "Calendar Duration (8h days)", "Parallel Stage Split (S3 Mech || S4 Power/Hyd)"],
            dag.crews.map(function (cr) {
              return [
                { mono: true, text: String(cr.crew) + " crew" },
                { mono: true, text: fmt(cr.cpH, 1) + " h" },
                { mono: true, text: fmt(cr.days, 2) + " days" },
                cr.crew === 1 ? "Sequential (1 person)" : "Parallel S3 + S4 branches"
              ];
            })
          ));

          // Engineering Planner 3: 1/5/10-Year Preventive Wear-Part Replacement Schedule (per-equipment duty profiles)
          var wearAgg = {};
          selected.forEach(function (sel) {
            var eq = sel.eq, app = sel.app, q = sel.qty;
            var pws = eq.preventive_wear_schedule || {};
            var mechCyc = pws.assumed_annual_cycles || 2400;
            var battCyc = pws.assumed_battery_charge_cycles_per_year || 300;
            var resolved = (app && app.resolved_part_quantities) ? app.resolved_part_quantities : null;
            var pairs = resolved
              ? Object.keys(resolved).map(function (pid) { return [pid, resolved[pid]]; })
              : eq.parts.map(function (pt) { return [pt.part_id, pt.quantity]; });
            pairs.forEach(function (pair) {
              var pid = pair[0], unitQ = pair[1] * q;
              var pm = partMeta[pid];
              if (!pm || !pm.svcCyc || unitQ <= 0) { return; }
              var effYr = pid === "PART-BAT-LFP-PACK"
                ? Math.min(pm.svcCyc / battCyc, 10.0)
                : (pid === "PART-HYD-HOSE-KIT" ? Math.min(pm.svcCyc / mechCyc, 3.0) : (pm.svcCyc / mechCyc));
              var r1 = Math.floor(1.0 / effYr) * unitQ;
              var r5 = Math.floor(5.0 / effYr) * unitQ;
              var r10 = Math.floor(10.0 / effYr) * unitQ;
              if (!wearAgg[pid]) {
                wearAgg[pid] = { pid: pid, name: pm.name, unitCost: pm.unitCost, qty: 0, wYr: 0, r1: 0, r5: 0, r10: 0 };
              }
              wearAgg[pid].qty += unitQ;
              wearAgg[pid].wYr += effYr * unitQ;
              wearAgg[pid].r1 += r1;
              wearAgg[pid].r5 += r5;
              wearAgg[pid].r10 += r10;
            });
          });
          var wearRows = Object.keys(wearAgg).map(function (pid) {
            var a = wearAgg[pid];
            var effYr = a.wYr / Math.max(1, a.qty);
            var capTag = pid === "PART-HYD-HOSE-KIT" ? " (3y cap)" : (pid === "PART-BAT-LFP-PACK" ? " (10y LFP cap)" : "");
            return {
              effYr: effYr,
              row: [
                { mono: true, text: pid },
                a.name,
                { mono: true, text: String(a.qty) },
                { mono: true, text: fmt(effYr, 2) + " yr" + capTag },
                { mono: true, text: String(a.r1) + " / " + String(a.r5) + " / " + String(a.r10) },
                { mono: true, text: "$" + fmt(a.r10 * a.unitCost, 0) }
              ]
            };
          });
          wearRows.sort(function (a, b) { return a.effYr - b.effYr; });
          if (wearRows.length > 0) {
            kitResultsHost.appendChild(makeTable(
              "1 / 5 / 10-Year Preventive Wear-Part Replacement Schedule (Per-Equipment Duty & LFP Charge-Cycle Profiles)",
              ["Part ID", "Wear Component", "Installed Qty", "Effective Interval", "1y / 5y / 10y Units", "10-Yr Synthetic Cost"],
              wearRows.map(function (w) { return w.row; })
            ));
          }

          if (toolIds.length > 0) {
            kitResultsHost.appendChild(makeTable(
              "Unified Shop Tooling Requirements (Selected Kit)",
              ["Tooling ID", "Tool Name", "Category", "Footprint (m2)", "Power (kW)"],
              toolIds.map(function (tid) {
                var tInfo = toolsById[tid];
                return [
                  { mono: true, text: tid },
                  tInfo ? tInfo.name : tid,
                  tInfo ? tInfo.category : "",
                  { mono: true, text: tInfo ? fmt(tInfo.footprint_m2, 1) : "0.0" },
                  { mono: true, text: tInfo ? fmt(tInfo.power_kw, 1) : "0.0" }
                ];
              })
            ));
          }

          kitResultsHost.appendChild(el("div", {
            className: "sr-code",
            textContent: "PYTHONPATH=src python3 -m open_construction_equipment catalog --kit " + cliSpecs.join(" ") + " --output-dir builds/kit"
          }));
        }
        renderKitResults();

        // Equipment catalog filter + table with 3D jump action
        var filterWrap = el("div", { className: "sr-toolbar" });
        var statusField = el("div", { className: "sr-field" });
        statusField.appendChild(el("label", { "for": "cat-status-filter", textContent: "Filter Equipment Group" }));
        var statusSel = el("select", { id: "cat-status-filter", className: "sr-select" }, [
          el("option", { value: "all", textContent: "All equipment (" + c.equipment_total + ")" }),
          el("option", { value: "modeled_concept", textContent: "Modeled concepts (" + c.modeled_concepts + ")" }),
          el("option", { value: "attachment_concept", textContent: "CTL-01 attachments (" + c.attachment_concepts + ")" }),
          el("option", { value: "fleet_placeholder", textContent: "Fleet placeholders (" + c.fleet_placeholders + ")" })
        ]);
        statusField.appendChild(statusSel);
        filterWrap.appendChild(statusField);
        root.appendChild(filterWrap);

        var eqTableHost = el("div", { id: "cat-eq-table-host" });
        root.appendChild(eqTableHost);

        // Per-equipment & per-variant BOM, shop tooling & fabrication/assembly drilldown
        var drillBar = el("div", { className: "sr-toolbar" });
        var drillField = el("div", { className: "sr-field" });
        drillField.appendChild(el("label", { "for": "cat-drilldown-eq", textContent: "Inspect Equipment BOM, Tooling & Assembly Sequence" }));
        var drillSel = el("select", { id: "cat-drilldown-eq", className: "sr-select" });
        cat.equipment_summaries.forEach(function (eq) {
          var o = el("option", { value: eq.equipment_id, textContent: eq.equipment_id + " -- " + eq.name });
          if (eq.equipment_id === "OCE-MPG-01") { o.setAttribute("selected", "selected"); }
          drillSel.appendChild(o);
        });
        drillSel.value = "OCE-MPG-01";
        drillField.appendChild(drillSel);
        drillBar.appendChild(drillField);

        var drillAppField = el("div", { className: "sr-field" });
        drillAppField.appendChild(el("label", { "for": "cat-drilldown-app", textContent: "Application Variant BOM" }));
        var drillAppSel = el("select", { id: "cat-drilldown-app", className: "sr-select" });
        drillAppField.appendChild(drillAppSel);
        drillBar.appendChild(drillAppField);
        root.appendChild(drillBar);

        var drillHost = el("div", { id: "cat-drilldown-panel", className: "card", style: "margin-bottom: 1.15rem;" });
        root.appendChild(drillHost);

        function populateDrillApps() {
          var eq = eqById[drillSel.value || "OCE-MPG-01"];
          drillAppSel.innerHTML = "";
          if (!eq) { return; }
          eq.application_evaluations.forEach(function (a, idx) {
            var opt = el("option", { value: a.application_id, textContent: a.name });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            drillAppSel.appendChild(opt);
          });
          if (eq.application_evaluations.length > 0) {
            drillAppSel.value = eq.application_evaluations[0].application_id;
          }
        }

        function renderDrilldown() {
          drillHost.innerHTML = "";
          var targetId = drillSel.value || "OCE-MPG-01";
          var eq = eqById[targetId];
          if (!eq) { return; }
          var selApp = eq.application_evaluations[0] || null;
          for (var ai = 0; ai < eq.application_evaluations.length; ai++) {
            if (eq.application_evaluations[ai].application_id === drillAppSel.value) {
              selApp = eq.application_evaluations[ai];
              break;
            }
          }
          var baseByPid = Object.create(null);
          eq.parts.forEach(function (pt) { baseByPid[pt.part_id] = pt; });
          drillHost.appendChild(el("h3", {
            textContent: eq.equipment_id + (selApp ? (" [" + selApp.application_id.replace(/^APP-[A-Z0-9]+-/, "") + "]") : "") + " -- Line-Item BOM, Tooling & Assembly Sequence"
          }));
          var toolLabels = eq.shop_tooling.map(function (tid) {
            return toolsById[tid] ? (tid + " (" + toolsById[tid].name + ")") : tid;
          });
          drillHost.appendChild(el("p", {
            textContent: "CAD workflow: " + eq.cad_workflow + " | Min shop area: " + fmt(eq.min_shop_area_m2, 0) +
              " m2 | Recommended crew: " + eq.recommended_crew + " | Shop tooling: " + toolLabels.join(", ")
          }));
          var resolvedList = (selApp && selApp.resolved_parts && selApp.resolved_parts.length > 0) ? selApp.resolved_parts : null;
          var partRows = resolvedList
            ? resolvedList.map(function (rp) {
                var bp = baseByPid[rp.part_id];
                var sharedTxt = bp
                  ? (bp.shared_with_equipment_ids.length > 0 ? bp.shared_with_equipment_ids.join(", ") : "Unique to " + eq.equipment_id)
                  : "Variant catalog part";
                return [
                  { mono: true, text: rp.part_id },
                  rp.name + " [" + rp.subsystem + "] (" + rp.role + ")",
                  { mono: true, text: String(rp.quantity) },
                  { mono: true, text: fmt(rp.line_mass_kg, 1) + " kg" },
                  { mono: true, text: "$" + fmt(rp.line_synthetic_cost_usd, 0) },
                  { mono: true, text: String(rp.lead_time_days) + " d / " + rp.substitutability },
                  sharedTxt
                ];
              })
            : eq.parts.map(function (pt) {
                return [
                  { mono: true, text: pt.part_id },
                  pt.name + " [" + pt.subsystem + "] (" + pt.role + ")",
                  { mono: true, text: String(pt.quantity) },
                  { mono: true, text: fmt(pt.line_mass_kg, 1) + " kg" },
                  { mono: true, text: "$" + fmt(pt.line_synthetic_cost_usd, 0) },
                  { mono: true, text: String(pt.lead_time_days) + " d / " + pt.substitutability },
                  pt.shared_with_equipment_ids.length > 0 ? pt.shared_with_equipment_ids.join(", ") : "Unique to " + eq.equipment_id
                ];
              });
          drillHost.appendChild(makeTable(
            eq.equipment_id + " Variant-Resolved Parts & Shared-Part Cross-Links",
            ["Part ID", "Part, Subsystem & Role", "Qty", "Mass", "Synthetic Cost", "Lead / Substitutability", "Also Used By"],
            partRows
          ));
          drillHost.appendChild(el("h4", { style: "margin: 0.5rem 0 0.35rem;", textContent: "Fabrication & Assembly Sequence" }));
          var ol = el("ol");
          eq.assembly_steps.forEach(function (step) { ol.appendChild(el("li", { textContent: step })); });
          drillHost.appendChild(ol);
        }
        drillSel.addEventListener("change", function () { populateDrillApps(); renderDrilldown(); });
        drillAppSel.addEventListener("change", renderDrilldown);
        populateDrillApps();

        function renderEquipmentTable() {
          eqTableHost.innerHTML = "";
          var filterVal = statusSel.value || "all";
          var rows = cat.equipment_summaries.filter(function (eq) {
            return filterVal === "all" || eq.modeling_status === filterVal;
          });
          var wrap = el("div", { className: "table-wrap", tabindex: "0", role: "region", "aria-labelledby": "cap-eq-master" });
          var tbl = el("table");
          tbl.appendChild(el("caption", { id: "cap-eq-master", textContent: "Specific Open-Source Equipment Registry (SI Units, Unquoted Synthetic Estimates)" }));
          var thead = el("thead");
          var hr = el("tr");
          ["ID", "Equipment & Actuation", "Status", "Envelope LxWxH (m)", "Footprint (m2)", "Mass (kg)", "Synthetic Cost", "Fab + Asm (h)", "Shared Parts", "3D Action"].forEach(function (h) {
            hr.appendChild(el("th", { scope: "col", textContent: h }));
          });
          thead.appendChild(hr);
          tbl.appendChild(thead);
          var tbody = el("tbody");
          rows.forEach(function (eq) {
            var tr = el("tr");
            tr.appendChild(el("th", { scope: "row", className: "mono", textContent: eq.equipment_id }));
            tr.appendChild(el("td", { textContent: eq.name + " [" + eq.actuation_family + "]" }));
            tr.appendChild(el("td", { className: "mono", textContent: eq.readiness + " / " + eq.modeling_status }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.dimensions_m.length_m, 2) + "x" + fmt(eq.dimensions_m.width_m, 2) + "x" + fmt(eq.dimensions_m.height_m, 2) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.footprint_m2, 2) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.total_part_mass_kg, 0) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.total_synthetic_part_cost_usd, 0) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.total_fab_hours, 1) + " + " + fmt(eq.total_assembly_hours, 1) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(eq.interchangeability_ratio * 100, 0) + "% (" + eq.shared_part_count + ")" }));
            var tdAct = el("td");
            var btnWrap = el("div", { className: "sr-mode-group" });
            var btn3d = el("button", { type: "button", className: "sr-btn-sec", textContent: "Inspect 3D" });
            btn3d.addEventListener("click", function () {
              if (TAB_ACTIVATOR) { TAB_ACTIVATOR("tab-showroom"); }
              if (SHOWROOM_API) { SHOWROOM_API.focusEquipment(eq.equipment_id); }
            });
            var btnBom = el("button", { type: "button", className: "sr-btn-sec", textContent: "BOM & Steps" });
            btnBom.addEventListener("click", function () {
              drillSel.value = eq.equipment_id;
              populateDrillApps();
              renderDrilldown();
            });
            btnWrap.appendChild(btn3d);
            btnWrap.appendChild(btnBom);
            tdAct.appendChild(btnWrap);
            tr.appendChild(tdAct);
            tbody.appendChild(tr);
          });
          tbl.appendChild(tbody);
          wrap.appendChild(tbl);
          eqTableHost.appendChild(wrap);
        }
        statusSel.addEventListener("change", renderEquipmentTable);
        renderEquipmentTable();
        renderDrilldown();

        // Application & Space/Time Matrix with direct "Inspect Variant in 3D" button per row
        var appWrap = el("div", { className: "table-wrap", tabindex: "0", role: "region", "aria-labelledby": "cap-app-matrix" });
        var appTbl = el("table");
        appTbl.appendChild(el("caption", { id: "cap-app-matrix", textContent: "Application Profiles: Space, Cycle Time, Variant Drive BOM, Mass, Cost & 3D Variant Launch" }));
        var appThead = el("thead");
        var appHr = el("tr");
        ["Equipment", "Application & Drive", "Space", "Cycle Time", "Hyd / Sht Parts", "Mass / Cost", "Fab + Asm", "3D Variant"].forEach(function (h) {
          appHr.appendChild(el("th", { scope: "col", textContent: h }));
        });
        appThead.appendChild(appHr);
        appTbl.appendChild(appThead);
        var appTbody = el("tbody");
        cat.equipment_summaries.forEach(function (eq) {
          eq.application_evaluations.forEach(function (app) {
            var tr = el("tr");
            tr.appendChild(el("th", { scope: "row", className: "mono", textContent: eq.equipment_id }));
            tr.appendChild(el("td", { textContent: app.name + " (" + app.drive_variant + ")" }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(app.footprint_m2, 2) + " m2 | H=" + fmt(app.height_m, 2) + " m" }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(app.cycle_time_s, 2) + " s" }));
            tr.appendChild(el("td", { className: "mono", textContent: "Hyd:" + app.hydraulic_part_count + " / Sht:" + app.shuttle_part_count }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(app.scaled_mass_kg, 0) + " kg | $" + fmt(app.scaled_synthetic_cost_usd, 0) }));
            tr.appendChild(el("td", { className: "mono", textContent: fmt(app.scaled_fab_hours, 1) + " + " + fmt(app.scaled_assembly_hours, 1) + " h" }));
            var tdBtn = el("td");
            var bVar = el("button", { type: "button", className: "sr-btn-sec", textContent: "Inspect Variant in 3D" });
            bVar.addEventListener("click", function () {
              if (TAB_ACTIVATOR) { TAB_ACTIVATOR("tab-showroom"); }
              if (SHOWROOM_API) { SHOWROOM_API.focusEquipmentVariant(eq.equipment_id, app.application_id); }
            });
            tdBtn.appendChild(bVar);
            tr.appendChild(tdBtn);
            appTbody.appendChild(tr);
          });
        });
        appTbl.appendChild(appTbody);
        appWrap.appendChild(appTbl);
        root.appendChild(appWrap);

        // Interchangeable Shared Parts Matrix with direct "Highlight in 3D" button per row
        var spWrap = el("div", { className: "table-wrap", tabindex: "0", role: "region", "aria-labelledby": "cap-shared-parts" });
        var spTbl = el("table");
        spTbl.appendChild(el("caption", { id: "cap-shared-parts", textContent: "Interchangeable Parts & Supply-Chain Index (Parts Shared by >= 2 Equipment Entries)" }));
        var spThead = el("thead");
        var spHr = el("tr");
        ["Part ID", "Part / Subassembly", "Material", "Supply Chain & Lead", "Shared Across Equipment", "Unit Mass / Cost", "3D Action"].forEach(function (h) {
          spHr.appendChild(el("th", { scope: "col", textContent: h }));
        });
        spThead.appendChild(spHr);
        spTbl.appendChild(spThead);
        var spTbody = el("tbody");
        cat.interchangeability_matrix.shared_parts_index.forEach(function (sp) {
          var tr = el("tr");
          tr.appendChild(el("th", { scope: "row", className: "mono", textContent: sp.part_id }));
          tr.appendChild(el("td", { textContent: sp.name }));
          tr.appendChild(el("td", { className: "mono", textContent: sp.material_id }));
          tr.appendChild(el("td", { className: "mono", textContent: sp.supply_chain_tier + " (" + sp.make_buy + ", " + sp.lead_time_days + "d, " + sp.substitutability + ")" }));
          tr.appendChild(el("td", { className: "mono", textContent: String(sp.equipment_count) + " eq: " + sp.used_by_equipment.join(", ") }));
          tr.appendChild(el("td", { className: "mono", textContent: fmt(sp.unit_mass_kg, 1) + " kg | $" + fmt(sp.synthetic_unit_cost_usd, 0) }));
          var tdBtn = el("td");
          var bHl = el("button", { type: "button", className: "sr-btn-sec", textContent: "Highlight in 3D" });
          bHl.addEventListener("click", function () {
            if (TAB_ACTIVATOR) { TAB_ACTIVATOR("tab-showroom"); }
            if (SHOWROOM_API) { SHOWROOM_API.highlightPart(sp.part_id); }
          });
          tdBtn.appendChild(bHl);
          tr.appendChild(tdBtn);
          spTbody.appendChild(tr);
        });
        spTbl.appendChild(spTbody);
        spWrap.appendChild(spTbl);
        root.appendChild(spWrap);

        // Pairwise Equipment Overlap
        var ovRows = cat.interchangeability_matrix.equipment_overlap_pairs.slice(0, 18).map(function (pair) {
          return [
            { mono: true, text: pair.left_equipment_id + " <-> " + pair.right_equipment_id },
            { mono: true, text: String(pair.shared_part_count) },
            { mono: true, text: fmt(pair.jaccard_similarity * 100, 1) + "%" },
            { mono: true, text: pair.shared_part_ids.join(", ") }
          ];
        });
        root.appendChild(makeTable(
          "Top Equipment-Pair Shared-Part Overlap (Interchangeability Matrix)",
          ["Equipment Pair", "Shared Count", "Jaccard Overlap", "Interchangeable Part IDs"],
          ovRows
        ));

        // Materials & Fabrication Library (Multi-material mass-fraction rollup)
        var matRows = cat.interchangeability_matrix.material_rollup.map(function (m) {
          return [
            { mono: true, text: m.material_id },
            m.name,
            { mono: true, text: fmt(m.density_kg_m3, 0) + " kg/m3" },
            { mono: true, text: "$" + fmt(m.synthetic_cost_usd_per_kg, 2) + " /kg" },
            { mono: true, text: fmt(m.total_catalog_mass_kg, 1) + " kg (" + m.used_by_equipment_count + " eq)" },
            m.fabrication_processes.join(", "),
            m.interchangeability_notes
          ];
        });
        root.appendChild(makeTable(
          "Shared Materials, Fabrication Processes & Multi-Material Raw Mass Rollup",
          ["Material ID", "Material Class", "Density", "Synthetic Rate", "Catalog Mass", "Fabrication Processes", "Interchangeability Notes"],
          matRows
        ));

        // AN-MPG-001A v2 Engineering Closure Screen (5-Way Lift Actuation, AISC Columns, LC-MPG-007/008 & HPU/UHMWPE)
        var mpg = BUNDLE.mpg_mechanics;
        var mp = BUNDLE.preview_defaults && BUNDLE.preview_defaults.mpg001 ? BUNDLE.preview_defaults.mpg001 : null;
        if (mpg && mpg.results) {
          var mr = mpg.results;
          var h21 = mr.hydraulicLift;
          var h11 = mr.directActingHydraulicComparison;
          var chn = mr.chainHoistComparison;
          var wnc = mr.wireRopeWinchComparison;
          var scr = mr.trapezoidalScrewJackComparison;
          var dynLbl = mp ? fmt(mp.dynamic_factor, 2) : "1.25";
          var eccLbl = mp ? fmt(mp.eccentric_factor, 2) : "1.15";
          var cylN = mp ? String(mp.cylinder_count) : "2";
          var chnN = mp ? String(mp.chain_strand_count) : "2";
          var baseShopLbl = mp && mp.base_shop_hours_h ? fmt(mp.base_shop_hours_h, 0) : "372";
          var h21Sz = cylN + "x " + fmt(h21.cylinderBore_m * 1000, 0) + "/" + fmt(h21.cylinderRodDiameter_m * 1000, 0) + " mm (L_ret=" + fmt(h21.retractedPinToPinLength_m, 2) + " m, no pit)";
          var h11Sz = cylN + "x " + fmt(h11.cylinderBore_m * 1000, 0) + "/" + fmt(h11.cylinderRodDiameter_m * 1000, 0) + " mm (L_ret=" + fmt(h11.retractedPinToPinLength_m, 2) + " m, " + (h11.fitsSingleTierWithoutPit ? "no pit" : "NEEDS PIT") + ")";
          root.appendChild(el("h3", { textContent: "AN-MPG-001A v2: OCE-MPG-01 5-Way Actuation, AISC Column Buckling, LC-MPG-007/008 & HPU Screen (" + mpg.acceptance_status + ")" }));
          root.appendChild(makeTable(
            "OCE-MPG-01 5-Way Vertical Lift Actuation Trade-Off (Dynamic " + dynLbl + "x, Eccentric " + eccLbl + "x)",
            ["Subsystem / Metric", "2:1 Reeved Hydraulic", "1:1 Direct-Acting Hyd", "All-Chain ANSI-80", "Wire-Rope Winch", "Trapezoidal Screw-Jack"],
            [
              ["Sizing & Pit Fit", { mono: true, text: h21Sz }, { mono: true, text: h11Sz }, { mono: true, text: chnN + "x ANSI-80 strands (dry)" }, { mono: true, text: "2x 12 mm 6x19 IWRC (D/d=" + fmt(wnc.drumToRopeDiameterRatio, 0) + ")" }, { mono: true, text: "2x Tr50x8 (self-lock=" + scr.selfLocking + ")" }],
              ["Operating / Eccentric Stress", { mono: true, text: fmt(h21.requiredOperatingPressure_MPa, 2) + " / " + fmt(h21.eccentricPeakPressure_MPa, 2) + " MPa" }, { mono: true, text: fmt(h11.requiredOperatingPressure_MPa, 2) + " / " + fmt(h11.eccentricPeakPressure_MPa, 2) + " MPa" }, { mono: true, text: "T_ecc=" + fmt(chn.perChainDynamicTension_N / 1000, 2) + " kN" }, { mono: true, text: "T_ecc=" + fmt(wnc.perRopeEccentricTension_N / 1000, 2) + " kN" }, { mono: true, text: "T_scw=" + fmt(scr.torquePerScrew_Nm, 1) + " Nm" }],
              ["Buckling / Tensile SF", { mono: true, text: "Rod=" + fmt(h21.rodEulerBucklingRatio, 2) + "x | Chain=" + fmt(h21.reevingChainAndSheaveScreen.chainUtsSafetyRatio, 2) + "x" }, { mono: true, text: "Rod=" + fmt(h11.rodEulerBucklingRatio, 2) + "x" }, { mono: true, text: "Chain UTS=" + fmt(chn.ultimateTensileSafetyRatio, 2) + "x" }, { mono: true, text: "Rope UTS=" + fmt(wnc.ropeUtsSafetyRatio, 2) + "x" }, { mono: true, text: "Screw Euler=" + fmt(scr.screwEulerBucklingRatio, 2) + "x" }],
              ["Electric Motor Power", { mono: true, text: fmt(h21.motorElectricalInputPower_W, 1) + " W" }, { mono: true, text: fmt(h11.motorElectricalInputPower_W, 1) + " W" }, { mono: true, text: fmt(chn.motorElectricalInputPower_W, 1) + " W" }, { mono: true, text: fmt(wnc.motorElectricalInputPower_W, 1) + " W" }, { mono: true, text: fmt(scr.motorElectricalInputPower_W, 1) + " W" }],
              ["Fluid & Thermal Cycle", { mono: true, text: fmt(h21.pressurizedHydraulicFluid_L, 1) + " L | Oil=" + fmt(h21.oilHeatRejectedFullCycle_kJ, 1) + " kJ" }, { mono: true, text: fmt(h11.pressurizedHydraulicFluid_L, 1) + " L | Oil=" + fmt(h11.oilHeatRejectedFullCycle_kJ, 1) + " kJ" }, { mono: true, text: "0.0 L | Mot=" + fmt(chn.electricMotorAndGearboxHeatLift_kJ, 1) + " kJ" }, { mono: true, text: "0.0 L | Drv=" + fmt(wnc.driveHeatRejectedLift_kJ, 1) + " kJ" }, { mono: true, text: "0.0 L | Thd=" + fmt(scr.threadFrictionHeatLift_kJ, 1) + " kJ" }],
              ["Wear / Service Interval", { mono: true, text: "Seals ~" + fmt(h21.wearAndMaintenanceModel.estimatedSealInterval_yr, 1) + " y | Fluid=" + fmt(h21.wearAndMaintenanceModel.estimatedFluidServiceInterval_yr, 1) + " y" }, { mono: true, text: "Seals ~" + fmt(h11.wearAndMaintenanceModel.estimatedSealInterval_yr, 1) + " y" }, { mono: true, text: "Chain ~" + fmt(chn.wearAndMaintenanceModel.estimatedChainReplacementInterval_yr, 1) + " y" }, { mono: true, text: "Rope ~" + fmt(wnc.estimatedRopeReplacementInterval_yr, 1) + " y" }, { mono: true, text: "Bronze nut wear gauging" }]
            ]
          ));

          var colG = mr.gantryColumnScreen;
          if (colG && colG.interiorTwoBayColumnScreen && colG.tower4LevelColumnScreen) {
            var baseColSpec = mp
              ? (fmt(mp.column_outer_mm, 0) + "x" + fmt(mp.column_wall_mm, 1) + " mm | H=" + fmt(mp.column_height_m, 2) + " m")
              : "180x9.5 mm | H=4.40 m";
            var twrColSpec = mp
              ? (fmt(mp.tower_outer_mm, 0) + "x" + fmt(mp.tower_wall_mm, 1) + " mm | H=" + fmt(mp.tower_height_m, 2) + " m")
              : "220x12.7 mm | H=8.40 m";
            var colCases = [
              ["2-Level Exterior Single-Bay Column (Braced)", baseColSpec, colG],
              ["2-Level Interior 2-Bay Shared Column (Braced)", baseColSpec, colG.interiorTwoBayColumnScreen],
              ["2-Level Interior 2-Bay Column (Unbraced Sway)", baseColSpec, colG.swayK2Sensitivity],
              ["4-Level Tower Interior Column (Braced)", twrColSpec, colG.tower4LevelColumnScreen.bracedK1],
              ["4-Level Tower Interior Column (Unbraced Sway)", twrColSpec, colG.tower4LevelColumnScreen.unbracedSwayK2]
            ];
            root.appendChild(makeTable(
              "Multi-Variant HSS Column Buckling Screen (AISC E3 Inelastic vs. Elastic Euler & Yield)",
              ["Variant / Column Role", "HSS Section & Height", "Effective K", "Axial Load (N)", "Slenderness KL/r", "AISC E3 Ratio", "Euler Ratio", "Yield Ratio"],
              colCases.map(function (entry) {
                var col = entry[2];
                return [
                  entry[0],
                  { mono: true, text: entry[1] },
                  { mono: true, text: "K=" + fmt(col.effectiveLengthFactorK, 1) },
                  { mono: true, text: fmt(col.designAxialLoad_N, 1) },
                  { mono: true, text: fmt(col.slendernessRatio, 1) },
                  { mono: true, text: fmt(col.aiscBucklingScreenRatio, 2) + "x" },
                  { mono: true, text: fmt(col.eulerBucklingScreenRatio, 2) + "x" },
                  { mono: true, text: fmt(col.grossYieldScreenRatio, 2) + "x" }
                ];
              })
            ));
          }

          // Structural, Safety & Thermal Closure Table (LC-MPG-007, LC-MPG-008, L/360 Beams, 3-Bay HPU, UHMWPE PV)
          var ltc = mr.dropLatchArrestScreen;
          var fnd = mr.foundationAndOverturningScreen;
          var bm = mr.beamAndDeckScreen;
          var uhm = mr.uhmwpeTribologyScreen;
          var shpu = h21.sharedHpuMultiBayScreen;
          var rcs = h21.reevingChainAndSheaveScreen;
          root.appendChild(makeTable(
            "AN-MPG-001A v2 Structural, Safety (LC-MPG-007/008), Beam L/360, 3-Bay HPU & UHMWPE PV Closure",
            ["Check / Load Case", "Governing Load / Demand", "Capacity / Limit", "Screen Ratio / Flag"],
            [
              ["LC-MPG-007 Drop-Latch Arrest (15 mm drop)", { mono: true, text: fmt(ltc.eccentricArrestLoad_N / 1000, 1) + " kN (IF=" + fmt(ltc.dynamicImpactFactor, 2) + "x, 2 pawls)" }, { mono: true, text: fmt(ltc.pawlShearStress_MPa, 1) + " vs " + fmt(ltc.pawlShearYield_MPa, 1) + " MPa shear" }, { mono: true, text: "SF=" + fmt(ltc.pawlShearSafetyRatio, 2) + "x" }],
              ["LC-MPG-008 Slab Bearing (2L / 4L Tower)", { mono: true, text: fmt(fnd.twoLevelInteriorBearingPressure_MPa, 3) + " / " + fmt(fnd.fourLevelTowerInteriorBearingPressure_MPa, 3) + " MPa" }, { mono: true, text: fmt(fnd.concreteAllowableBearing_MPa, 1) + " MPa concrete" }, { mono: true, text: "SF=" + fmt(fnd.twoLevelBearingSafetyRatio, 1) + "x / " + fmt(fnd.fourLevelTowerBearingSafetyRatio, 1) + "x" }],
              ["LC-MPG-008 Empty-Frame Wind Anchors (4L)", { mono: true, text: "M_ot=" + fmt(fnd.fourLevelTowerOverturning.loadedOverturningMoment_Nm / 1000, 1) + " kNm | T_anc=" + fmt(fnd.fourLevelTowerOverturning.emptyWindNetAnchorTensionPerWindwardColumn_N, 1) + " N/col" }, { mono: true, text: "Empty wind OTM SF=" + fmt(fnd.fourLevelTowerOverturning.emptyFrameWindOverturningSafetyRatio, 2) + "x" }, { mono: true, text: fnd.fourLevelTowerOverturning.requiresTensionAnchorsForEmptyWind ? "TENSION ANCHORS REQ" : "GRAVITY STABLE" }],
              ["Pallet Deck Stringers (4.9 m span)", { mono: true, text: fmt(bm.palletDeckStringers.bendingStress_MPa, 1) + " MPa | d=" + fmt(bm.palletDeckStringers.midspanDeflection_mm, 2) + " mm" }, { mono: true, text: "L/360=" + fmt(bm.palletDeckStringers.lOver360Limit_mm, 2) + " mm" }, { mono: true, text: "SF=" + fmt(bm.palletDeckStringers.bendingYieldSafetyRatio, 2) + "x | L/" + fmt(bm.palletDeckStringers.deflectionSpanRatio, 0) + (bm.palletDeckStringers.meetsLOver360Screen ? " PASS" : " STIFFEN") }],
              ["Overhead Header Beam (2.6 m span)", { mono: true, text: fmt(bm.overheadHeaderBeam.bendingStress_MPa, 1) + " MPa | d=" + fmt(bm.overheadHeaderBeam.midspanDeflection_mm, 2) + " mm" }, { mono: true, text: "L/360=" + fmt(bm.overheadHeaderBeam.lOver360Limit_mm, 2) + " mm" }, { mono: true, text: "SF=" + fmt(bm.overheadHeaderBeam.bendingYieldSafetyRatio, 2) + "x | PASS" }],
              ["2:1 Sheave Pin Double Shear & Lift Chain", { mono: true, text: "Pin=" + fmt(rcs.sheavePinShearStress_MPa, 1) + " MPa | Chain=" + fmt(rcs.perStrandEccentricTension_N / 1000, 2) + " kN" }, { mono: true, text: "Life ~" + fmt(rcs.estimatedLiftChainInterval_yr, 2) + " yr" }, { mono: true, text: "Pin SF=" + fmt(rcs.sheavePinShearSafetyRatio, 1) + "x | UTS=" + fmt(rcs.chainUtsSafetyRatio, 2) + "x" }],
              ["Shared 3-Bay HPU Power & 55 L Thermal", { mono: true, text: "3-bay sim=" + fmt(shpu.simultaneousAllBaysElectricalPower_W / 1000, 2) + " kW | Q=" + fmt(shpu.simultaneousAllBaysFlow_L_min, 1) + " L/min" }, { mono: true, text: "10 kW cap | dT_ss=" + fmt(shpu.reservoirSteadyStateTempRise_K, 1) + " K" }, { mono: true, text: shpu.requiresSequentialBayInterlock ? "SEQ-INTERLOCK REQ" : "OK" }],
              ["UHMWPE Guide Pad Contact & Dry PV", { mono: true, text: "p=" + fmt(uhm.padContactPressure_MPa, 3) + " MPa | PV=" + fmt(uhm.pvProduct_MPa_mps, 4) + " MPa*m/s" }, { mono: true, text: "Allowable=" + fmt(uhm.allowableDryPv_MPa_mps, 2) + " MPa*m/s" }, { mono: true, text: "PV Margin=" + fmt(uhm.pvSafetyMarginRatio, 2) + "x" }]
            ]
          ));

          root.appendChild(makeTable(
            "Horizontal Shuttle Friction & Non-Regenerative Energy Screen (UHMWPE Guides vs. Bare Steel)",
            ["Guide Interface", "Friction Coeff", "Motion Profile", "Sliding Force (N)", "Peak Motor Power (W)", "Shift Time (s)", "Non-Regen Energy (Wh)"],
            [
              ["UHMWPE Polymer Guides", { mono: true, text: fmt(mr.horizontalShuttle.uhmwpePolymerGuides.frictionCoefficient, 2) }, { mono: true, text: mr.horizontalShuttle.uhmwpePolymerGuides.kinematicProfile }, { mono: true, text: fmt(mr.horizontalShuttle.uhmwpePolymerGuides.slidingFrictionForce_N, 1) }, { mono: true, text: fmt(mr.horizontalShuttle.uhmwpePolymerGuides.peakMotorElectricalPower_W, 1) }, { mono: true, text: fmt(mr.horizontalShuttle.uhmwpePolymerGuides.singleBayShiftTime_s, 2) }, { mono: true, text: fmt(mr.horizontalShuttle.uhmwpePolymerGuides.energyPerBayShift_Wh, 3) }],
              ["Bare Steel Comparison", { mono: true, text: fmt(mr.horizontalShuttle.bareSteelComparison.frictionCoefficient, 2) }, { mono: true, text: mr.horizontalShuttle.bareSteelComparison.kinematicProfile }, { mono: true, text: fmt(mr.horizontalShuttle.bareSteelComparison.slidingFrictionForce_N, 1) }, { mono: true, text: fmt(mr.horizontalShuttle.bareSteelComparison.peakMotorElectricalPower_W, 1) }, { mono: true, text: fmt(mr.horizontalShuttle.bareSteelComparison.singleBayShiftTime_s, 2) }, { mono: true, text: fmt(mr.horizontalShuttle.bareSteelComparison.energyPerBayShift_Wh, 3) }]
            ]
          ));
          root.appendChild(makeTable(
            "Shop-Floor Batch Fabrication Jig Amortization (Synced to " + baseShopLbl + " h Catalog Baseline; Pure Engineering Hours)",
            ["Batch Size", "Amortized Jig Setup / Unit (h)", "Repeatability Factor", "Fab + Assembly / Unit (h)", "Total Shop Hours / Unit (h)", "Reduction vs 1-Unit Prototype"],
            mr.batchFabricationAmortization.map(function (b) {
              return [
                { mono: true, text: String(b.batchUnits) + " units" },
                { mono: true, text: fmt(b.amortizedJigSetupPerUnit_h, 2) },
                { mono: true, text: fmt(b.repeatabilityFactor, 4) },
                { mono: true, text: fmt(b.shopFabAndAssemblyPerUnit_h, 2) },
                { mono: true, text: fmt(b.totalShopHoursPerUnit_h, 2) },
                { mono: true, text: "-" + fmt(b.hoursReductionVsPrototype_pct, 1) + "%" }
              ];
            })
          ));
        }
      }
"""


def _print_and_studio_css() -> str:
    return """    .acms-studio-link {
      display: inline-block;
      margin-top: 0.45rem;
      padding: 0.42rem 0.85rem;
      border-radius: 6px;
      border: 1px solid var(--accent);
      background: var(--accent);
      color: var(--accent-contrast);
      font-weight: 600;
      font-size: 0.86rem;
      text-decoration: none;
    }
    .acms-studio-link:hover {
      filter: brightness(1.08);
    }
    .card h4 {
      margin: 0 0 0.45rem;
      font-size: 0.98rem;
      line-height: 1.3;
    }
    #content-acms tbody th.mono {
      white-space: nowrap;
    }
    @media (min-width: 720px) {
      .tablist {
        flex-wrap: wrap;
        overflow-x: visible;
      }
    }
    @media print {
      :root {
        color-scheme: light;
        --bg: #fff;
        --surface: #fff;
        --surface-alt: #f5f5f5;
        --text: #000;
        --muted: #333;
        --border: #888;
        --accent: #000;
        --accent-contrast: #fff;
        --accent-soft: #f0f0f0;
        --danger-bg: #fff;
        --danger-text: #000;
        --danger-border: #000;
        --warn-bg: #fff;
        --warn-text: #000;
        --warn-border: #666;
        --preview-bg: #fff;
        --preview-text: #000;
        --preview-border: #666;
        --chart-diy: #0f5da8;
        --chart-rental: #b42318;
        --chart-hybrid: #067647;
      }
      .skip-link, .tablist, .sr-toolbar, .sr-chip-bar, .sr-cam-bar, .sr-export-bar, .sr-figure .slider-row, .slider-group, .btn, script, noscript {
        display: none !important;
      }
      [role="tabpanel"], [role="tabpanel"][hidden] {
        display: block !important;
        content-visibility: visible !important;
      }
      body { background: #fff; color: #000; font-size: 10pt; }
      header { border-bottom: 1px solid #888; padding: 0.5rem 0; }
      .shell { max-width: none; }
      .panel-inner { border: 1px solid #888; }
      .table-wrap { max-block-size: none; overflow: visible; }
      .table-wrap th, .table-wrap td { overflow-wrap: anywhere; }
      #content-acms tbody th.mono, #content-mpg-sim tbody th.mono, #content-mpg-sim td.mono:last-child { white-space: normal; }
      thead th { position: static; }
      a { color: inherit; text-decoration: none; }
      .acms-studio-link {
        background: transparent;
        color: #000;
        border: 1px solid #000;
      }
    }
"""


def _mpg_sim_css() -> str:
    return """    .mpg-toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      align-items: end;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.75rem 0.9rem;
      margin-bottom: 0.9rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .mpg-field {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      min-width: 0;
      max-width: 100%;
      flex: 1 1 220px;
    }
    .mpg-field label {
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .mpg-select {
      min-block-size: 38px;
      padding: 0.35rem 0.55rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.88rem;
      min-width: 0;
      max-width: 100%;
    }
    .mpg-btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      align-items: center;
      margin: 0.45rem 0;
      min-width: 0;
    }
    .mpg-btn {
      appearance: none;
      min-block-size: 36px;
      padding: 0.38rem 0.78rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-size: 0.84rem;
      font-weight: 600;
      cursor: pointer;
    }
    .mpg-btn:hover {
      background: var(--accent-soft);
      border-color: var(--accent);
    }
    .mpg-btn[aria-pressed="true"], .mpg-btn-primary {
      background: var(--accent);
      color: var(--accent-contrast);
      border-color: var(--accent);
    }
    .mpg-btn-danger {
      background: var(--danger-bg);
      color: var(--danger-text);
      border-color: var(--danger-border);
    }
    .mpg-stage-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr));
      gap: 0.9rem;
      margin-bottom: 1rem;
      min-width: 0;
    }
    .mpg-stage-grid > * {
      min-width: 0;
    }
    .mpg-svg-wrap {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.65rem;
      min-width: 0;
      max-width: 100%;
      overflow-x: auto;
      overflow-wrap: anywhere;
    }
    .mpg-svg-wrap svg {
      display: block;
      width: 100%;
      height: auto;
      max-width: 100%;
    }
    .mpg-state-pill {
      display: inline-block;
      padding: 0.22rem 0.6rem;
      border-radius: 999px;
      font-family: var(--mono);
      font-size: 0.8rem;
      font-weight: 700;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      margin-right: 0.45rem;
    }
    .mpg-state-armed {
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
    }
    .mpg-state-fault {
      background: var(--danger-bg);
      border-color: var(--danger-border);
      color: var(--danger-text);
    }
    .mpg-state-inhibit {
      background: var(--warn-bg);
      border-color: var(--warn-border);
      color: var(--warn-text);
    }
    .mpg-log-box {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.55rem 0.75rem;
      font-family: var(--mono);
      font-size: 0.8rem;
      line-height: 1.45;
      margin-top: 0.5rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    #content-mpg-sim tbody th.mono, #content-mpg-sim td.mono:last-child {
      white-space: nowrap;
    }
"""


def _mpg_sim_and_detail_tab_js() -> str:
    return r"""      var MPG_SIM_API = null;

      function renderMpgSim() {
        var root = document.getElementById("content-mpg-sim");
        var data = BUNDLE.mpg01_sim_and_detail;
        if (!root || !data || !data.scenarios || !data.scenarios.length) {
          return;
        }
        var detail = data.detail;
        var scenariosByKey = {};
        data.scenarios.forEach(function (sc) {
          scenariosByKey[sc.key] = sc;
        });

        root.appendChild(el("h2", { textContent: "OCE-MPG-01 Puzzle Sequencing, Frame Stiffness, Safety Chain, Proof Bench & Detail (AN-MPG-002A..006A)" }));
        root.appendChild(el("div", { className: "banner", role: "note" }, [
          el("strong", { textContent: "SIMULATED_UNREVIEWED | CONCEPT ONLY: " }),
          document.createTextNode(
            "Deterministic puzzle-grid sequencing (AN-MPG-002A), bolted/welded connections, drop-latch timing, " +
            "hydraulic manifold & FMEA (AN-MPG-003A), ANSI #80 chain fatigue & 37-run proof bench (AN-MPG-004A), " +
            "electrical/VFD/ISO 13855 safety chain & 24-sensor validity (AN-MPG-005A), 2D portal frame stiffness " +
            "& degraded single-bay failure recovery BFS (AN-MPG-006A), and unreleased maintenance/manufacturing " +
            "templates. Zero physical validation, zero PE sign-off, zero PL/SIL certification, and zero fabrication release."
          )
        ]));

        // Scenario toolbar & step controls
        var toolbar = el("div", { className: "mpg-toolbar" });
        var scField = el("div", { className: "mpg-field" });
        scField.appendChild(el("label", { for: "mpg-sim-scenario", textContent: "AN-MPG-002A Scenario" }));
        var scSelect = el("select", { id: "mpg-sim-scenario", className: "mpg-select" });
        data.scenarios.forEach(function (sc) {
          scSelect.appendChild(el("option", { value: sc.key, textContent: sc.label }));
        });
        scField.appendChild(scSelect);
        toolbar.appendChild(scField);

        var btnRow = el("div", { className: "mpg-btn-row" });
        var btnPrev = el("button", { type: "button", id: "mpg-sim-prev", className: "mpg-btn", textContent: "Prev Step" });
        var btnPlay = el("button", { type: "button", id: "mpg-sim-play", className: "mpg-btn", "aria-pressed": "false", textContent: "Play" });
        var btnNext = el("button", { type: "button", id: "mpg-sim-next", className: "mpg-btn", textContent: "Next Step" });
        var btnReset = el("button", { type: "button", id: "mpg-sim-reset", className: "mpg-btn", textContent: "Reset Step 0" });
        btnRow.appendChild(btnPrev);
        btnRow.appendChild(btnPlay);
        btnRow.appendChild(btnNext);
        btnRow.appendChild(btnReset);
        toolbar.appendChild(btnRow);
        root.appendChild(toolbar);

        // Step slider row
        var stepSliderWrap = el("div", { className: "slider-group" });
        var stepRow = el("div", { className: "slider-row" });
        stepRow.appendChild(el("label", { for: "mpg-sim-step", textContent: "Puzzle Timeline Step" }));
        var stepSlider = el("input", { type: "range", id: "mpg-sim-step", min: "0", max: "1", step: "1", value: "0" });
        var stepValOut = el("span", { id: "mpg-sim-step-val", className: "mono", textContent: "Step 0 / 0" });
        stepRow.appendChild(stepSlider);
        stepRow.appendChild(stepValOut);
        stepSliderWrap.appendChild(stepRow);
        var stepLive = el("p", { id: "mpg-sim-live", className: "mono", "aria-live": "polite", textContent: "" });
        stepSliderWrap.appendChild(stepLive);
        root.appendChild(stepSliderWrap);

        // Dynamic scenario KPI grid
        var kpiGrid = el("div", { id: "mpg-sim-kpis", className: "kpi-grid" });
        root.appendChild(kpiGrid);

        // Side-by-side 2D Puzzle-Grid SVG & Thermal/HPU Chart SVG
        var stageGrid = el("div", { className: "mpg-stage-grid" });
        var puzzleWrap = el("div", { className: "mpg-svg-wrap" });
        puzzleWrap.appendChild(el("h3", { textContent: "1. Live 2D Puzzle-Grid Elevation & Drop-Latch Pawls" }));
        var puzzleSvg = svgEl("svg", {
          id: "oce-mpg-puzzle-svg",
          viewBox: "0 0 600 340",
          width: "600",
          height: "340",
          role: "img",
          "aria-label": "OCE-MPG-01 2D puzzle parking grid elevation and drop-latch pawls"
        });
        puzzleWrap.appendChild(puzzleSvg);
        stageGrid.appendChild(puzzleWrap);

        var thermalWrap = el("div", { className: "mpg-svg-wrap" });
        thermalWrap.appendChild(el("h3", { textContent: "2. Oil Thermal Duty T_oil(t) & HPU Power Cap" }));
        var thermalSvg = svgEl("svg", {
          id: "oce-mpg-thermal-svg",
          viewBox: "0 0 600 340",
          width: "600",
          height: "340",
          role: "img",
          "aria-label": "OCE-MPG-01 hydraulic oil thermal duty and HPU electrical power timeline"
        });
        thermalWrap.appendChild(thermalSvg);
        stageGrid.appendChild(thermalWrap);
        root.appendChild(stageGrid);

        var activeScenarioKey = data.scenarios[0].key;
        var activeStepIdx = 0;
        var playTimer = null;

        function stopPlay() {
          if (playTimer !== null && typeof clearInterval === "function") {
            clearInterval(playTimer);
          }
          playTimer = null;
          btnPlay.setAttribute("aria-pressed", "false");
          btnPlay.textContent = "Play";
        }
        MPG_SIM_API = { stopPlay: stopPlay };

        function renderScenarioKpis(sc) {
          kpiGrid.textContent = "";
          var gs = sc.grid_summary;
          var pt = sc.power_and_thermal;
          var si = sc.safety_summary;
          var dl = detail.drop_latch_detail;
          var lowerPct = (pt.hydraulic_oil_lift_heat_kj + pt.hydraulic_oil_lowering_heat_kj) > 0
            ? (100.0 * pt.hydraulic_oil_lowering_heat_kj / (pt.hydraulic_oil_lift_heat_kj + pt.hydraulic_oil_lowering_heat_kj))
            : 0.0;
          var items = [
            ["Grid & Capacity", String(sc.levels) + "L x " + sc.bays + "B (" + sc.capacity_vehicles + " cars)", sc.drive_architecture],
            ["Requests & Moves", String(gs.completed_requests) + "/" + gs.total_requests + " OK | " + gs.total_moves + " moves", "Mean mech " + fmt(gs.mean_mechanical_retrieval_s, 1) + " s (p95 " + fmt(gs.p95_mechanical_retrieval_s, 1) + " s)"],
            ["Peak HPU vs Ceiling", fmt(pt.peak_active_hpu_power_w / 1000.0, 2) + " / " + fmt(pt.hpu_nominal_rating_w / 1000.0, 1) + " kW", "All-bay un-interlocked: " + fmt(pt.uninterlocked_all_bays_peak_power_w / 1000.0, 2) + " kW"],
            ["Peak Oil / Lowering PE", fmt(pt.peak_oil_temp_c, 2) + " C (inhibit " + fmt(sc.oil_temp_inhibit_c, 0) + " C)", sc.drive_architecture === "hyd_2to1" ? ("Lowering PE: " + fmt(pt.hydraulic_oil_lowering_heat_kj, 1) + " kJ (" + fmt(lowerPct, 1) + "%)") : "0 L hydraulic fluid (all-chain)"],
            ["Interlock Invariants", String(si.mutual_exclusion_violations) + " excl / " + si.double_occupancy_violations + " dbl-occ", "State: " + si.final_supervisor_state + " | Faults: " + si.faults_injected_count],
            ["LC-MPG-007 Pawl Timing", fmt(dl.fullStrokeLockTime_ms, 1) + " ms < " + fmt(dl.gravityFreeDropTime_ms, 1) + " ms", "Capture " + fmt(dl.edgeCaptureEngagementTime_ms, 1) + " ms | Shear SF " + fmt(dl.pawlShearSafetyRatio, 2) + "x"]
          ];
          items.forEach(function (row) {
            kpiGrid.appendChild(el("div", { className: "kpi" }, [
              el("div", { className: "kpi-label", textContent: row[0] }),
              el("div", { className: "kpi-value", textContent: row[1] }),
              el("span", { className: "kpi-unit", textContent: row[2] })
            ]));
          });
        }

        function drawPuzzleSvg(sc, step) {
          puzzleSvg.textContent = "";
          puzzleSvg.appendChild(svgEl("title", {}, ["OCE-MPG-01 Puzzle Grid Step " + step.step_index + " (" + sc.scenario_id + ")"]));
          puzzleSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 600, height: 340, fill: "#f8fafc", stroke: "#cbd5e1", "stroke-width": 1 }));
          puzzleSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 600, height: 32, fill: "#0f172a" }));
          puzzleSvg.appendChild(svgEl("text", {
            x: 12, y: 20, fill: "#f8fafc", "font-family": "monospace", "font-size": 11, "font-weight": "bold"
          }, [sc.levels + "L x " + sc.bays + "B (" + sc.drive_architecture + ") | Step " + step.step_index + "/" + (sc.puzzle_steps.length - 1) + " | t=" + fmt(step.time_s, 1) + "s | " + step.event_type]));

          var marginL = 62;
          var marginR = 26;
          var topY = 50;
          var botY = 286;
          var gridW = 600 - marginL - marginR;
          var gridH = botY - topY;
          var colW = gridW / sc.bays;
          var rowH = gridH / sc.levels;

          // Steel header beam and ground concrete slab
          puzzleSvg.appendChild(svgEl("rect", { x: marginL - 6, y: topY - 10, width: gridW + 12, height: 10, fill: "#1d4ed8", stroke: "#0f172a", "stroke-width": 1 }));
          puzzleSvg.appendChild(svgEl("rect", { x: marginL - 14, y: botY, width: gridW + 28, height: 12, fill: "#94a3b8", stroke: "#334155", "stroke-width": 1 }));

          // Vertical HSS columns
          for (var c = 0; c <= sc.bays; c++) {
            var cx = marginL + c * colW;
            puzzleSvg.appendChild(svgEl("rect", { x: (cx - 4).toFixed(1), y: topY, width: 8, height: gridH, fill: "#475569", stroke: "#0f172a", "stroke-width": 1 }));
          }

          // Bay labels along bottom
          for (var b = 0; b < sc.bays; b++) {
            var bxCenter = marginL + (b + 0.5) * colW;
            puzzleSvg.appendChild(svgEl("text", {
              x: bxCenter.toFixed(1), y: botY + 25, "text-anchor": "middle", fill: "#334155", "font-family": "monospace", "font-size": 10, "font-weight": "bold"
            }, ["Bay " + b]));
          }

          // Cells (level 0 is bottom, level levels-1 is top)
          for (var lvl = 0; lvl < sc.levels; lvl++) {
            var yTop = botY - (lvl + 1) * rowH;
            var yBot = botY - lvl * rowH;
            puzzleSvg.appendChild(svgEl("text", {
              x: marginL - 10, y: (yTop + rowH * 0.55).toFixed(1), "text-anchor": "end", fill: "#334155", "font-family": "monospace", "font-size": 10, "font-weight": "bold"
            }, ["L" + lvl]));

            for (var bay = 0; bay < sc.bays; bay++) {
              var cell = step.grid[lvl][bay];
              var x0 = marginL + bay * colW + 8;
              var wCell = colW - 16;
              var yCellTop = yTop + 6;
              var hCell = rowH - 12;
              var isTarget = step.to_cell && step.to_cell[0] === lvl && step.to_cell[1] === bay;

              if (cell.pallet_id === null) {
                puzzleSvg.appendChild(svgEl("rect", {
                  x: x0.toFixed(1), y: yCellTop.toFixed(1), width: wCell.toFixed(1), height: hCell.toFixed(1),
                  rx: 4, fill: "#fef3c7", stroke: "#b45309", "stroke-dasharray": "5,3", "stroke-width": 1.5
                }));
                puzzleSvg.appendChild(svgEl("text", {
                  x: (x0 + wCell * 0.5).toFixed(1), y: (yCellTop + hCell * 0.55).toFixed(1),
                  "text-anchor": "middle", fill: "#92400e", "font-family": "monospace", "font-size": 10, "font-weight": "bold"
                }, ["OPEN TRANSFER"]));
              } else {
                // Pallet deck beam
                var deckY = yBot - 14;
                puzzleSvg.appendChild(svgEl("rect", {
                  x: (x0 + 2).toFixed(1), y: deckY.toFixed(1), width: (wCell - 4).toFixed(1), height: 8,
                  rx: 2, fill: isTarget ? "#ea580c" : "#0f766e", stroke: "#0f172a", "stroke-width": 1
                }));
                if (cell.vehicle_id) {
                  var vehH = Math.max(20, Math.min(34, hCell - 20));
                  var vehY = deckY - vehH - 3;
                  puzzleSvg.appendChild(svgEl("rect", {
                    x: (x0 + 10).toFixed(1), y: vehY.toFixed(1), width: (wCell - 20).toFixed(1), height: vehH.toFixed(1),
                    rx: 5, fill: isTarget ? "#f59e0b" : "#1d4ed8", stroke: "#0f172a", "stroke-width": 1.5
                  }));
                  puzzleSvg.appendChild(svgEl("text", {
                    x: (x0 + wCell * 0.5).toFixed(1), y: (vehY + vehH * 0.48).toFixed(1),
                    "text-anchor": "middle", fill: "#ffffff", "font-family": "monospace", "font-size": 10, "font-weight": "bold"
                  }, [cell.vehicle_id]));
                  puzzleSvg.appendChild(svgEl("text", {
                    x: (x0 + wCell * 0.5).toFixed(1), y: (vehY + vehH * 0.85).toFixed(1),
                    "text-anchor": "middle", fill: "#e2e8f0", "font-family": "monospace", "font-size": 8
                  }, [cell.pallet_id]));
                } else {
                  puzzleSvg.appendChild(svgEl("rect", {
                    x: (x0 + 10).toFixed(1), y: (yCellTop + 6).toFixed(1), width: (wCell - 20).toFixed(1), height: Math.max(16, hCell - 22).toFixed(1),
                    rx: 4, fill: "#e2e8f0", stroke: "#64748b", "stroke-dasharray": "4,3", "stroke-width": 1.2
                  }));
                  puzzleSvg.appendChild(svgEl("text", {
                    x: (x0 + wCell * 0.5).toFixed(1), y: (yCellTop + hCell * 0.5).toFixed(1),
                    "text-anchor": "middle", fill: "#334155", "font-family": "monospace", "font-size": 9, "font-weight": "bold"
                  }, ["EMPTY (" + cell.pallet_id + ")"]));
                }
                // Upper-level mechanical drop-latch pawls (LC-MPG-007)
                if (lvl >= 1) {
                  var retracted = (!step.latches_engaged && step.active_lift_bay === bay);
                  var pFill = retracted ? "none" : "#dc2626";
                  var pStroke = retracted ? "#b45309" : "#7f1d1d";
                  var pDash = retracted ? "3,2" : "";
                  var leftAttrs = { x: (x0 - 3).toFixed(1), y: (deckY + 6).toFixed(1), width: 12, height: 6, fill: pFill, stroke: pStroke, "stroke-width": 1.2 };
                  var rightAttrs = { x: (x0 + wCell - 9).toFixed(1), y: (deckY + 6).toFixed(1), width: 12, height: 6, fill: pFill, stroke: pStroke, "stroke-width": 1.2 };
                  if (pDash) {
                    leftAttrs["stroke-dasharray"] = pDash;
                    rightAttrs["stroke-dasharray"] = pDash;
                  }
                  puzzleSvg.appendChild(svgEl("rect", leftAttrs));
                  puzzleSvg.appendChild(svgEl("rect", rightAttrs));
                }
              }
            }
          }

          // Active move arrow overlay from_cell -> to_cell
          if (step.from_cell && step.to_cell) {
            var fx = marginL + (step.from_cell[1] + 0.5) * colW;
            var fy = botY - (step.from_cell[0] + 0.5) * rowH;
            var tx = marginL + (step.to_cell[1] + 0.5) * colW;
            var ty = botY - (step.to_cell[0] + 0.5) * rowH;
            puzzleSvg.appendChild(svgEl("line", {
              x1: fx.toFixed(1), y1: fy.toFixed(1), x2: tx.toFixed(1), y2: ty.toFixed(1),
              stroke: "#ea580c", "stroke-width": 3, "stroke-dasharray": "6,3"
            }));
            puzzleSvg.appendChild(svgEl("circle", { cx: tx.toFixed(1), cy: ty.toFixed(1), r: 5, fill: "#ea580c", stroke: "#ffffff", "stroke-width": 1.5 }));
          }

          // Bottom legend strip
          puzzleSvg.appendChild(svgEl("rect", { x: 10, y: 316, width: 12, height: 8, fill: "#dc2626" }));
          puzzleSvg.appendChild(svgEl("text", { x: 26, y: 324, fill: "#334155", "font-family": "monospace", "font-size": 9 }, ["Locked Pawl (0 W)"]));
          puzzleSvg.appendChild(svgEl("rect", { x: 146, y: 316, width: 12, height: 8, fill: "none", stroke: "#b45309", "stroke-dasharray": "3,2" }));
          puzzleSvg.appendChild(svgEl("text", { x: 162, y: 324, fill: "#334155", "font-family": "monospace", "font-size": 9 }, ["Retracted (Lift)"]));
          puzzleSvg.appendChild(svgEl("rect", { x: 278, y: 316, width: 12, height: 8, fill: "#f59e0b" }));
          puzzleSvg.appendChild(svgEl("text", { x: 294, y: 324, fill: "#334155", "font-family": "monospace", "font-size": 9 }, ["Active Pallet"]));
          puzzleSvg.appendChild(svgEl("rect", { x: 394, y: 316, width: 12, height: 8, fill: "#fef3c7", stroke: "#b45309", "stroke-dasharray": "3,2" }));
          puzzleSvg.appendChild(svgEl("text", { x: 410, y: 324, fill: "#334155", "font-family": "monospace", "font-size": 9 }, ["Open Transfer Cell"]));
        }

        function drawThermalSvg(sc, step) {
          thermalSvg.textContent = "";
          var pts = sc.thermal_points;
          var pt = sc.power_and_thermal;
          var tMax = Math.max(60.0, sc.grid_summary.total_simulated_duration_s);
          var mL = 56, mR = 20;
          var plotW = 600 - mL - mR;
          var tx = function (tVal) { return mL + (Math.max(0, Math.min(tMax, tVal)) / tMax) * plotW; };

          thermalSvg.appendChild(svgEl("title", {}, ["OCE-MPG-01 Oil Thermal Duty and HPU Power (" + sc.scenario_id + ")"]));
          thermalSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 600, height: 340, fill: "#f8fafc", stroke: "#cbd5e1", "stroke-width": 1 }));
          thermalSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 600, height: 32, fill: "#0f172a" }));
          thermalSvg.appendChild(svgEl("text", {
            x: 12, y: 20, fill: "#f8fafc", "font-family": "monospace", "font-size": 11, "font-weight": "bold"
          }, ["T_oil(t) & HPU Power | Now: " + fmt(step.oil_temp_c, 2) + " C, " + fmt(step.hpu_power_w / 1000.0, 2) + " kW @ t=" + fmt(step.time_s, 1) + "s"]));

          // Top panel: Oil Temperature (y = 50..182, temp 28..70 C)
          var tTop = 50, tBot = 182;
          var tempMin = 28.0, tempMax = 70.0;
          var ty = function (cVal) { return tBot - ((Math.max(tempMin, Math.min(tempMax, cVal)) - tempMin) / (tempMax - tempMin)) * (tBot - tTop); };
          thermalSvg.appendChild(svgEl("rect", { x: mL, y: tTop, width: plotW, height: tBot - tTop, fill: "#ffffff", stroke: "#cbd5e1" }));
          [32, 45, 55, 65].forEach(function (tickC) {
            var yPos = ty(tickC);
            thermalSvg.appendChild(svgEl("line", { x1: mL, y1: yPos.toFixed(1), x2: mL + plotW, y2: yPos.toFixed(1), stroke: tickC === 65 ? "#dc2626" : "#e2e8f0", "stroke-dasharray": tickC === 65 ? "5,3" : "", "stroke-width": tickC === 65 ? 1.5 : 1 }));
            thermalSvg.appendChild(svgEl("text", { x: mL - 6, y: (yPos + 3).toFixed(1), "text-anchor": "end", fill: tickC === 65 ? "#dc2626" : "#475569", "font-family": "monospace", "font-size": 9 }, [tickC + " C"]));
          });
          thermalSvg.appendChild(svgEl("text", { x: mL + 6, y: (ty(65) - 4).toFixed(1), fill: "#dc2626", "font-family": "monospace", "font-size": 9, "font-weight": "bold" }, ["65 C OIL INHIBIT THRESHOLD (SR-MPG-010)"]));
          if (sc.drive_architecture === "chain_hoist") {
            thermalSvg.appendChild(svgEl("text", { x: mL + plotW * 0.5, y: 118, "text-anchor": "middle", fill: "#0f5da8", "font-family": "monospace", "font-size": 11, "font-weight": "bold" }, ["0 L HYDRAULIC FLUID (ALL-CHAIN TOWER - AMBIENT 32.0 C)"]));
          }
          var polyPts = pts.map(function (p) { return tx(p.t).toFixed(1) + "," + ty(p.oil_c).toFixed(1); }).join(" ");
          thermalSvg.appendChild(svgEl("polyline", { points: polyPts, fill: "none", stroke: "#d97706", "stroke-width": 2.2 }));

          // Bottom panel: Electrical HPU/Lift Power (y = 208..304, 0..12 kW)
          var pTop = 208, pBot = 304, pMaxKw = 12.0;
          var py = function (kw) { return pBot - (Math.max(0, Math.min(pMaxKw, kw)) / pMaxKw) * (pBot - pTop); };
          thermalSvg.appendChild(svgEl("rect", { x: mL, y: pTop, width: plotW, height: pBot - pTop, fill: "#ffffff", stroke: "#cbd5e1" }));
          [0, 5, 10].forEach(function (tickKw) {
            var yPos = py(tickKw);
            thermalSvg.appendChild(svgEl("line", { x1: mL, y1: yPos.toFixed(1), x2: mL + plotW, y2: yPos.toFixed(1), stroke: tickKw === 10 ? "#15803d" : "#e2e8f0", "stroke-dasharray": tickKw === 10 ? "5,3" : "", "stroke-width": tickKw === 10 ? 1.5 : 1 }));
            thermalSvg.appendChild(svgEl("text", { x: mL - 6, y: (yPos + 3).toFixed(1), "text-anchor": "end", fill: tickKw === 10 ? "#15803d" : "#475569", "font-family": "monospace", "font-size": 9 }, [tickKw + " kW"]));
          });
          thermalSvg.appendChild(svgEl("text", { x: mL + 6, y: (py(10) + 11).toFixed(1), fill: "#15803d", "font-family": "monospace", "font-size": 9, "font-weight": "bold" }, ["10.0 kW HPU CEILING (1-BAY SEQUENTIAL INTERLOCK)"]));
          if (pt.uninterlocked_all_bays_peak_power_w > pt.hpu_nominal_rating_w) {
            var yUn = py(pt.uninterlocked_all_bays_peak_power_w / 1000.0);
            thermalSvg.appendChild(svgEl("line", { x1: mL, y1: yUn.toFixed(1), x2: mL + plotW, y2: yUn.toFixed(1), stroke: "#dc2626", "stroke-dasharray": "3,3", "stroke-width": 1.2 }));
            thermalSvg.appendChild(svgEl("text", { x: mL + plotW - 6, y: (yUn - 3).toFixed(1), "text-anchor": "end", fill: "#dc2626", "font-family": "monospace", "font-size": 8, "font-weight": "bold" }, [fmt(pt.uninterlocked_all_bays_peak_power_w / 1000.0, 2) + " kW 3-BAY UN-INTERLOCKED"]));
          }
          for (var i = 0; i < pts.length; i++) {
            var kw = pts[i].hpu_w / 1000.0;
            if (kw > 0.2) {
              var xBar = tx(pts[i].t);
              var yBar = py(kw);
              thermalSvg.appendChild(svgEl("rect", {
                x: (xBar - 2).toFixed(1), y: yBar.toFixed(1), width: 4, height: Math.max(1, pBot - yBar).toFixed(1),
                fill: "#0f5da8"
              }));
            }
          }

          // Time axis ticks
          for (var k = 0; k <= 4; k++) {
            var tv = (tMax * k) / 4.0;
            var xv = tx(tv);
            thermalSvg.appendChild(svgEl("text", { x: xv.toFixed(1), y: 319, "text-anchor": "middle", fill: "#475569", "font-family": "monospace", "font-size": 9 }, [Math.round(tv) + "s"]));
          }

          // Synced step playhead line across both subplots
          var curX = tx(step.time_s);
          thermalSvg.appendChild(svgEl("line", { x1: curX.toFixed(1), y1: tTop, x2: curX.toFixed(1), y2: pBot, stroke: "#6941c6", "stroke-width": 2, "stroke-dasharray": "4,2" }));
          thermalSvg.appendChild(svgEl("circle", { cx: curX.toFixed(1), cy: ty(step.oil_temp_c).toFixed(1), r: 4.5, fill: "#6941c6", stroke: "#ffffff", "stroke-width": 1.5 }));
          thermalSvg.appendChild(svgEl("text", { x: 12, y: 334, fill: "#475569", "font-family": "monospace", "font-size": 9 }, [
            "Closure err: " + pt.energy_balance_closure_error_j.toExponential(1) + " J | Lift heat: " + fmt(pt.hydraulic_oil_lift_heat_kj, 1) + " kJ | Lowering PE heat: " + fmt(pt.hydraulic_oil_lowering_heat_kj, 1) + " kJ"
          ]));
        }

        function syncStepView() {
          var sc = scenariosByKey[activeScenarioKey] || data.scenarios[0];
          var maxStep = sc.puzzle_steps.length - 1;
          if (activeStepIdx < 0) { activeStepIdx = 0; }
          if (activeStepIdx > maxStep) { activeStepIdx = maxStep; }
          stepSlider.setAttribute("max", String(maxStep));
          stepSlider.value = String(activeStepIdx);
          stepValOut.textContent = "Step " + activeStepIdx + " / " + maxStep;
          var step = sc.puzzle_steps[activeStepIdx];
          stepLive.textContent = "[t=" + fmt(step.time_s, 1) + "s | " + step.event_type + "] " + step.note +
            " (T_oil=" + fmt(step.oil_temp_c, 2) + " C, HPU=" + fmt(step.hpu_power_w, 0) + " W, Pawls=" + (step.latches_engaged ? "ENGAGED" : "RETRACTED_BAY_" + step.active_lift_bay) + ")";
          drawPuzzleSvg(sc, step);
          drawThermalSvg(sc, step);
        }

        function loadScenario(skey) {
          stopPlay();
          activeScenarioKey = scenariosByKey[skey] ? skey : data.scenarios[0].key;
          scSelect.value = activeScenarioKey;
          activeStepIdx = 0;
          renderScenarioKpis(scenariosByKey[activeScenarioKey]);
          syncStepView();
        }

        scSelect.addEventListener("change", function () {
          loadScenario(scSelect.value);
        });
        stepSlider.addEventListener("input", function () {
          stopPlay();
          activeStepIdx = parseInt(stepSlider.value, 10) || 0;
          syncStepView();
        });
        btnPrev.addEventListener("click", function () {
          stopPlay();
          activeStepIdx = Math.max(0, activeStepIdx - 1);
          syncStepView();
        });
        btnNext.addEventListener("click", function () {
          stopPlay();
          var sc = scenariosByKey[activeScenarioKey];
          activeStepIdx = Math.min(sc.puzzle_steps.length - 1, activeStepIdx + 1);
          syncStepView();
        });
        btnReset.addEventListener("click", function () {
          stopPlay();
          activeStepIdx = 0;
          syncStepView();
        });
        btnPlay.addEventListener("click", function () {
          if (playTimer !== null) {
            stopPlay();
            return;
          }
          var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
          var sc = scenariosByKey[activeScenarioKey];
          if (activeStepIdx >= sc.puzzle_steps.length - 1) {
            activeStepIdx = 0;
            syncStepView();
          }
          if (typeof setInterval !== "function") {
            activeStepIdx = Math.min(sc.puzzle_steps.length - 1, activeStepIdx + 1);
            syncStepView();
            return;
          }
          btnPlay.setAttribute("aria-pressed", "true");
          btnPlay.textContent = "Pause";
          playTimer = setInterval(function () {
            var curSc = scenariosByKey[activeScenarioKey];
            if (activeStepIdx >= curSc.puzzle_steps.length - 1) {
              stopPlay();
              return;
            }
            activeStepIdx += 1;
            syncStepView();
          }, reducedMotion ? 1600 : 750);
        });

        // Section 3: 7-Fault Hardwired Safety-Interlock Sandbox (CLIENT_PREVIEW_UNREVIEWED)
        root.appendChild(el("h3", { textContent: "3. 7-Fault Hardwired Safety-Interlock Sandbox (CLIENT_PREVIEW_UNREVIEWED)" }));
        root.appendChild(el("div", { className: "preview-callout", role: "note" }, [
          el("strong", { textContent: "CLIENT_PREVIEW_UNREVIEWED INTERLOCK SANDBOX: " }),
          document.createTextNode(
            "Mirrors the AN-MPG-002A MpgSafetySupervisor state machine across all 7 fault classes (SR-MPG-001..012, IF-MPG-SAF-002). " +
            "Proves zero auto-restart on physical fault clearance and rejection of non-zero-command manual reset attempts."
          )
        ]));

        var faultsByType = {};
        data.fault_catalog.forEach(function (f) {
          faultsByType[f.fault_type] = f;
        });

        var faultBox = el("div", { className: "card" });
        var faultBar = el("div", { className: "mpg-toolbar" });
        var fField = el("div", { className: "mpg-field" });
        fField.appendChild(el("label", { for: "mpg-fault-select", textContent: "Fault Mode to Inject (7 Modes)" }));
        var fSelect = el("select", { id: "mpg-fault-select", className: "mpg-select" });
        data.fault_catalog.forEach(function (f) {
          fSelect.appendChild(el("option", { value: f.fault_type, textContent: f.label + " (" + f.safe_state + ")" }));
        });
        fField.appendChild(fSelect);
        faultBar.appendChild(fField);

        var fBtns = el("div", { className: "mpg-btn-row" });
        var btnInject = el("button", { type: "button", id: "mpg-fault-inject", className: "mpg-btn mpg-btn-danger", textContent: "Inject Fault" });
        var btnClear = el("button", { type: "button", id: "mpg-fault-clear", className: "mpg-btn", textContent: "Clear Physical Condition" });
        var btnBadReset = el("button", { type: "button", id: "mpg-fault-bad-reset", className: "mpg-btn", textContent: "Attempt Reset w/ Active Cmd" });
        var btnResetArm = el("button", { type: "button", id: "mpg-fault-reset", className: "mpg-btn mpg-btn-primary", textContent: "Zero-Cmd Manual Reset & Re-Arm" });
        fBtns.appendChild(btnInject);
        fBtns.appendChild(btnClear);
        fBtns.appendChild(btnBadReset);
        fBtns.appendChild(btnResetArm);
        faultBar.appendChild(fBtns);
        faultBox.appendChild(faultBar);

        var faultStateOut = el("p", { id: "mpg-fault-state-out", "aria-live": "polite" });
        var faultTraceOut = el("p", { id: "mpg-fault-trace-out", className: "mono" });
        var faultLogBox = el("div", { id: "mpg-fault-log", className: "mpg-log-box" });
        faultBox.appendChild(faultStateOut);
        faultBox.appendChild(faultTraceOut);
        faultBox.appendChild(faultLogBox);
        root.appendChild(faultBox);

        var supState = "ARMED";
        var supCauseActive = false;
        var supActiveFault = null;
        var supLog = ["[INIT] Supervisor state: ARMED (hardwired safety loop closed, all upper drop-latches verified)."];

        function renderFaultSandbox() {
          faultStateOut.textContent = "";
          var pillClass = supState === "ARMED"
            ? "mpg-state-pill mpg-state-armed"
            : (supState === "INHIBITED" ? "mpg-state-pill mpg-state-inhibit" : "mpg-state-pill mpg-state-fault");
          faultStateOut.appendChild(el("span", { className: pillClass, textContent: supState }));
          var detailTxt = "Physical cause active: " + (supCauseActive ? "YES" : "NO") +
            " | Motion permitted: " + (supState === "ARMED" ? "YES" : "NO (HALTED)") +
            " | Drop-latches: ENGAGED (0 W fail-safe)";
          faultStateOut.appendChild(document.createTextNode(detailTxt));

          if (supActiveFault) {
            faultTraceOut.textContent =
              "Active Fault: " + supActiveFault.fault_type + " (" + supActiveFault.reason + ") | " +
              "Requirements: " + supActiveFault.requirements.join(", ") + " | " +
              "Hazards: " + supActiveFault.hazards.join(", ") + " | " +
              "Interfaces: " + supActiveFault.interfaces.join(", ") +
              (supActiveFault.arrest_drop_mm > 0 ? (" | Max Arrest Drop: " + fmt(supActiveFault.arrest_drop_mm, 1) + " mm") : "");
          } else {
            var previewFault = faultsByType[fSelect.value] || data.fault_catalog[0];
            faultTraceOut.textContent =
              "Selected Preview: " + previewFault.fault_type + " -> " + previewFault.safe_state + " (" + previewFault.reason + ") | " +
              "Requirements: " + previewFault.requirements.join(", ") + " | Hazards: " + previewFault.hazards.join(", ");
          }

          faultLogBox.textContent = "";
          supLog.slice(-6).forEach(function (entry) {
            faultLogBox.appendChild(el("div", { textContent: entry }));
          });
        }

        fSelect.addEventListener("change", renderFaultSandbox);
        btnInject.addEventListener("click", function () {
          var f = faultsByType[fSelect.value] || data.fault_catalog[0];
          supActiveFault = f;
          supCauseActive = true;
          supState = f.safe_state;
          supLog.push("[INJECT] " + f.fault_type + " -> " + supState + " (" + f.reason + "): " + f.response_note);
          renderFaultSandbox();
        });
        btnClear.addEventListener("click", function () {
          if (!supActiveFault) {
            supLog.push("[CLEAR] No active fault to clear; supervisor remains " + supState + ".");
          } else {
            supCauseActive = false;
            if (supActiveFault.requires_manual_reset) {
              supLog.push("[CLEAR] Physical condition cleared, AUTO-RESTART BLOCKED: supervisor remains FAULT_LATCHED pending zero-command manual reset (SR-MPG-007).");
            } else {
              supState = "ARMED";
              supLog.push("[CLEAR] Over-envelope vehicle exited entry bay (non-latching INHIBITED cleared) -> ARMED.");
              supActiveFault = null;
            }
          }
          renderFaultSandbox();
        });
        btnBadReset.addEventListener("click", function () {
          if (supState === "FAULT_LATCHED") {
            supLog.push("[RESET REJECTED] RESET_REQUIRES_ZERO: operator motion command active; manual reset denied, supervisor remains FAULT_LATCHED.");
          } else {
            supLog.push("[RESET CHECK] Supervisor is " + supState + " (not FAULT_LATCHED); active motion command reset test applies in FAULT_LATCHED.");
          }
          renderFaultSandbox();
        });
        btnResetArm.addEventListener("click", function () {
          if (supState === "ARMED") {
            supLog.push("[RESET] Supervisor already ARMED.");
          } else if (supCauseActive) {
            supLog.push("[RESET REJECTED] RESET_CAUSE_ACTIVE: physical fault condition is still asserted; clear physical condition before manual reset.");
          } else {
            supState = "ARMED";
            supActiveFault = null;
            supLog.push("[RESET -> RE-ARM] Physical cause clear + zero command verified -> SAFE_STOP -> ARMED (RESET_COMPLETE).");
          }
          renderFaultSandbox();
        });
        renderFaultSandbox();

        // Section 4: AN-MPG-003A..017A Engineering Drawings & Component FMEA
        var lifecycle = BUNDLE.mpg01_lifecycle_and_safety || null;
        var frameRec = BUNDLE.mpg01_frame_and_recovery || null;
        var ssf = BUNDLE.mpg01_sync_safety_foundation || null;
        var cdf = BUNDLE.mpg01_climate_dynamics_fatigue || null;
        var hsf = BUNDLE.mpg01_hydraulics_space_frame || null;
        var dfc = BUNDLE.mpg01_dispatch_fire_carbon || null;
        var epe = BUNDLE.mpg01_ergonomics_power_ev || null;
        var iv2 = BUNDLE.mpg01_interlock_v2 || null;
        var allDrawings = detail.drawings
          .concat(lifecycle && lifecycle.drawings ? lifecycle.drawings : [])
          .concat(frameRec && frameRec.drawings ? frameRec.drawings : [])
          .concat(ssf && ssf.drawings ? ssf.drawings : [])
          .concat(cdf && cdf.drawings ? cdf.drawings : [])
          .concat(hsf && hsf.drawings ? hsf.drawings : [])
          .concat(dfc && dfc.drawings ? dfc.drawings : [])
          .concat(epe && epe.drawings ? epe.drawings : [])
          .concat(iv2 && iv2.drawings ? iv2.drawings : []);
        root.appendChild(el("h3", { textContent: "4. OCE-MPG-01 Engineering Drawings (DWG-MPG-01..18) & Component FMEA" }));
        var dwgWrap = el("div", { className: "mpg-svg-wrap" });
        var dwgBtnRow = el("div", { className: "mpg-btn-row" });
        var dwgBtns = [];
        allDrawings.forEach(function (dwg, idx) {
          var b = el("button", {
            type: "button",
            id: "mpg-dwg-btn-" + idx,
            className: "mpg-btn",
            "aria-pressed": idx === 0 ? "true" : "false",
            textContent: dwg.drawing_id + ": " + dwg.filename.replace(/^DWG-MPG-\d+-|\.svg$/g, "").replace(/-/g, " ")
          });
          dwgBtns.push(b);
          dwgBtnRow.appendChild(b);
        });
        dwgWrap.appendChild(dwgBtnRow);
        var dwgSvg = svgEl("svg", {
          id: "oce-mpg-detail-dwg-svg",
          viewBox: "0 0 700 428",
          width: "700",
          height: "428",
          role: "img",
          "aria-label": allDrawings[0].title,
          "font-family": "monospace",
          "font-size": "11"
        });
        dwgWrap.appendChild(dwgSvg);
        var dwgCaption = el("p", { id: "mpg-dwg-caption", className: "mono", textContent: "" });
        dwgWrap.appendChild(dwgCaption);
        root.appendChild(dwgWrap);

        function showDrawing(idx) {
          var dwg = allDrawings[idx] || allDrawings[0];
          dwgBtns.forEach(function (b, bIdx) {
            b.setAttribute("aria-pressed", bIdx === idx ? "true" : "false");
          });
          dwgSvg.setAttribute("viewBox", "0 0 " + dwg.width + " " + dwg.height);
          dwgSvg.setAttribute("width", String(dwg.width));
          dwgSvg.setAttribute("height", String(dwg.height));
          dwgSvg.setAttribute("aria-label", dwg.title);
          dwgSvg.textContent = "";
          dwg.elements.forEach(function (elem) {
            var a = {};
            (elem.attrs || []).forEach(function (kv) {
              a[kv.name] = kv.value;
            });
            dwgSvg.appendChild(svgEl(elem.tag, a, elem.text ? [elem.text] : []));
          });
          var srcCliMap = {
            "DWG-MPG-04": "oce mpg-bench",
            "DWG-MPG-05": "oce mpg-electrical",
            "DWG-MPG-06": "oce mpg-frame",
            "DWG-MPG-07": "oce mpg-lift-sync",
            "DWG-MPG-08": "oce mpg-safety-case",
            "DWG-MPG-09": "oce mpg-foundation",
            "DWG-MPG-10": "oce mpg-erection-climate",
            "DWG-MPG-11": "oce mpg-dynamics-fatigue",
            "DWG-MPG-12": "oce mpg-hydraulics-acoustics",
            "DWG-MPG-13": "oce mpg-space-frame",
            "DWG-MPG-14": "oce mpg-dispatch-queue",
            "DWG-MPG-15": "oce mpg-fire-corrosion-carbon",
            "DWG-MPG-16": "oce mpg-vehicle-ergonomics",
            "DWG-MPG-17": "oce mpg-power-blackout-ev",
            "DWG-MPG-18": "oce mpg-interlock-v2"
          };
          var srcCli = srcCliMap[dwg.drawing_id] || "oce mpg-detail";
          dwgCaption.textContent = "Source file: " + dwg.filename + " (generated deterministically by " + srcCli + "; CONCEPT ONLY - NOT FOR FABRICATION)";
        }
        dwgBtns.forEach(function (b, idx) {
          b.addEventListener("click", function () {
            showDrawing(idx);
          });
        });
        showDrawing(0);

        // Connection & Pawl Timing summary table
        var scConn = detail.structural_connections;
        var dl = detail.drop_latch_detail;
        var hm = detail.hydraulic_manifold;
        root.appendChild(makeTable(
          "AN-MPG-003A Bolted/Welded Connection & LC-MPG-007 Drop-Latch Pawl Timing Screen (UNREVIEWED SI)",
          ["Subsystem / Check", "Specification", "2L x 3B Governing", "4L x 2B Tower / Arrest", "Screen Margin"],
          [
            [
              "Column Base Fillet Weld",
              scConn.columnBaseFilletWeld.electrodeClass + " " + fmt(scConn.columnBaseFilletWeld.weldLeg_mm, 1) + " mm all-around",
              fmt(scConn.columnBaseFilletWeld.twoLevelWeldStress_MPa, 2) + " MPa",
              fmt(scConn.columnBaseFilletWeld.fourLevelTowerWeldStress_MPa, 2) + " MPa",
              { mono: true, text: fmt(scConn.columnBaseFilletWeld.twoLevelWeldSafetyRatio, 1) + "x / " + fmt(scConn.columnBaseFilletWeld.fourLevelTowerWeldSafetyRatio, 1) + "x" }
            ],
            [
              "Baseplate Cantilever Bending",
              fmt(scConn.baseplateBending.plateWidth_mm, 0) + "x" + fmt(scConn.baseplateBending.plateWidth_mm, 0) + "x" + fmt(scConn.baseplateBending.plateThickness_mm, 0) + " mm A36",
              fmt(scConn.baseplateBending.twoLevelBendingStress_MPa, 2) + " MPa",
              fmt(scConn.baseplateBending.fourLevelBendingStress_MPa, 2) + " MPa",
              { mono: true, text: fmt(scConn.baseplateBending.twoLevelBendingSafetyRatio, 1) + "x / " + fmt(scConn.baseplateBending.fourLevelBendingSafetyRatio, 1) + "x" }
            ],
            [
              "Anchor Bolt Interaction",
              scConn.anchorBoltInteraction.boltSpec,
              "Quad = " + fmt(scConn.anchorBoltInteraction.twoLevelQuadraticInteraction, 4),
              "Quad = " + fmt(scConn.anchorBoltInteraction.fourLevelQuadraticInteraction, 4),
              { mono: true, text: scConn.anchorBoltInteraction.withinUnitInteractionScreen ? "<= 1.0 PASS (SCREEN)" : "EXCEEDED" }
            ],
            [
              "Header End-Plate Bolts",
              scConn.headerEndPlateBolts.boltSpec,
              fmt(scConn.headerEndPlateBolts.governingEndReaction_N / 1000.0, 2) + " kN reaction",
              fmt(scConn.headerEndPlateBolts.totalNominalShearCapacity_N / 1000.0, 1) + " kN cap",
              { mono: true, text: fmt(scConn.headerEndPlateBolts.shearSafetyRatio, 1) + "x shear SF" }
            ],
            [
              "LC-MPG-007 Pawl Shear & Pin",
              dl.pawlMaterial + " (" + dl.pawlShearSection_mm + " mm), D" + fmt(dl.pivotPinDiameter_mm, 0) + " pin",
              fmt(dl.perPawlEccentricArrestLoad_N / 1000.0, 2) + " kN/pawl",
              "Clevis Brg SF " + fmt(dl.clevisBearingSafetyRatio, 2) + "x",
              { mono: true, text: "Pawl " + fmt(dl.pawlShearSafetyRatio, 2) + "x / Pin " + fmt(dl.pivotPinShearSafetyRatio, 2) + "x" }
            ],
            [
              "Passive Spring Engagement Timing",
              fmt(dl.returnSpringStiffness_N_m, 0) + " N/m, " + fmt(dl.returnSpringPreload_N, 0) + " N preload (0 W fail-safe)",
              "Capture " + fmt(dl.edgeCaptureEngagementTime_ms, 1) + " ms / Lock " + fmt(dl.fullStrokeLockTime_ms, 1) + " ms",
              "15 mm Drop " + fmt(dl.gravityFreeDropTime_ms, 1) + " ms",
              { mono: true, text: dl.springLocksBeforeGravityDrop ? "LOCKS BEFORE DROP" : "TOO SLOW" }
            ]
          ]
        ));

        // Hydraulic Manifold & Containment table
        root.appendChild(makeTable(
          "IF-MPG-HYD-001 Hydraulic Manifold, Counterbalance Valve & Secondary Containment Screen",
          ["Parameter", "Value", "Design / Safety Link"],
          [
            ["Operating Pressure (Sym / Ecc)", { mono: true, text: fmt(hm.operatingPressureSymmetric_MPa, 2) + " / " + fmt(hm.operatingPressureEccentric_MPa, 2) + " MPa" }, "100/55 mm 2:1 reeved twin cylinders (1 bay active)"],
            ["Primary Relief / Hose Working & Burst", { mono: true, text: fmt(hm.primaryReliefSetting_MPa, 2) + " / " + fmt(hm.hoseMinWorkingPressureRating_MPa, 0) + " / " + fmt(hm.hoseMinBurstPressureRating_MPa, 0) + " MPa" }, "SR-MPG-001 (>= 4x burst margin)"],
            ["Port-Mounted Counterbalance Valve (CBV)", { mono: true, text: fmt(hm.counterbalanceCrackingSetting_MPa, 2) + " MPa (" + fmt(hm.counterbalancePilotRatio, 0) + ":1 pilot)" }, "Hose-burst descent <= " + fmt(hm.hoseBurstBoundedDescentVelocity_mps, 3) + " m/s"],
            ["50/50 Rotary Gear Flow Divider", { mono: true, text: hm.flowDividerType + " (+/-" + fmt(hm.flowDividerSyncError_pct, 1) + "%)" }, "Max pallet skew <= " + fmt(hm.maxPalletElevationSkew_mm, 1) + " mm; bottom re-sync"],
            ["Reservoir, Drip Pan, Filter & Inhibit", { mono: true, text: fmt(hm.reservoirVolume_L, 0) + " L tank / >= " + fmt(hm.secondaryDripPanMinimumVolume_L, 1) + " L pan (110%)" }, hm.returnFilterRating + " | " + fmt(hm.oilTempInhibitThreshold_C, 0) + " C inhibit (SR-MPG-010)"]
          ]
        ));

        // 10-Item Component FMEA table
        root.appendChild(makeTable(
          "AN-MPG-003A Component FMEA (10 Items; All OPEN_UNASSESSED Pending Qualified Review)",
          ["FMEA ID", "Component", "Failure Mode", "Hardwired Barrier & Safe State", "Trace IDs", "Status"],
          detail.component_fmea.map(function (item) {
            return [
              { mono: true, text: item.fmeaId },
              item.component,
              item.failureMode,
              item.hardwiredProtectiveBarrier + " -> " + item.safeState,
              { mono: true, text: item.linkedHazards.concat(item.linkedRequirements).join(", ") },
              { mono: true, text: item.reviewStatus }
            ];
          })
        ));

        if (lifecycle) {
          var cb = lifecycle.chain_and_bench;
          var es = lifecycle.electrical_and_safety;
          var mains = es.mains_and_power;
          var vfd = es.vfd_and_hard_stop;
          var lc = es.light_curtain;
          var sChain = es.safety_chain;
          var sMat = es.sensor_matrix;

          root.appendChild(el("h3", { textContent: "5. AN-MPG-004A Chain Fatigue & Proof Bench + AN-MPG-005A Electrical / ISO 13855 Safety Chain" }));
          root.appendChild(makeTable(
            "AN-MPG-004A ANSI #80 Chain Fatigue & 7-Gate Proof-Bench Self-Test (" + cb.data_provenance + ")",
            ["Check / Gate", "Metric / Coverage", "Result / Boundary"],
            [
              ["Vertical 2:1 Lift Chain", cb.vertical_chain_governing_mode + " (" + fmt(cb.vertical_chain_governing_life_yr, 2) + " yr)", "Fatigue/Wear ratio " + fmt(cb.vertical_chain_fatigue_to_wear_ratio, 1) + "x | Chordal " + fmt(cb.sprocket_chordal_variation_pct, 3) + "%"],
              ["Shuttle Loop & 10-Pitch Gauge", "Tight " + fmt(cb.shuttle_tight_side_tension_N, 1) + " N | Sag " + fmt(cb.shuttle_catenary_sag_mm, 2) + " / " + fmt(cb.shuttle_max_sag_mm, 2) + " mm", "Gauge: " + fmt(cb.wear_gauge_nominal_mm, 2) + " / " + fmt(cb.wear_gauge_warn_mm, 2) + " / " + fmt(cb.wear_gauge_nogo_mm, 2) + " mm (NO-GO 2.0%)"]
            ].concat(cb.gates.map(function (g) {
              return [
                { mono: true, text: g.gate_name },
                { mono: true, text: String(g.runs_supplied) + " / " + String(g.runs_required) + " runs (" + String(g.failed_checks_count) + " fails)" },
                { mono: true, text: g.status + " (SELF-TEST ONLY)" }
              ];
            }))
          ));

          root.appendChild(makeTable(
            "AN-MPG-005A Electrical Feeder, VFD Hard-Stop, ISO 13855 Curtain & Dual-Channel Safety Chain (protectionSettingsStatus=TBD)",
            ["Subsystem / Interface", "Computed Screening Value", "Safety / Release Boundary"],
            [
              ["Mains Feeder & Drop (IF-MPG-ELC-001)", { mono: true, text: fmt(mains.sequentialInterlockPeakCurrent_A, 2) + " A seq peak | dV HPU " + fmt(mains.hpuTotalVoltageDrop_pct, 2) + "% / Shuttle " + fmt(mains.shuttleTotalVoltageDrop_pct, 2) + "%" }, "DOL " + fmt(mains.hpuDolInrushCurrent_A, 1) + " A vs Soft-Start " + fmt(mains.hpuSoftStartInrushCurrent_A, 1) + " A | PE <= " + fmt(mains.peBondMaxResistanceTarget_Ohm, 2) + " Ohm"],
              ["24 V DC PSU & VFD LOTO Bleed", { mono: true, text: fmt(mains.auxControlBusCurrent_A, 2) + " A / " + fmt(mains.auxPsuRating_A, 0) + " A (" + fmt(mains.auxPsuHeadroom_pct, 1) + "% spare)" }, "DC-bus bleed to " + fmt(mains.vfdSafeTouchVoltage_V, 0) + " V: " + fmt(mains.vfdDcBusBleedNominalTime_s, 1) + " s nom / " + fmt(mains.vfdDcBusBleedChopperTime_s, 1) + " s peak"],
              ["VFD Braking, Holding Brake & Hard Stop", { mono: true, text: "Runaway F_peak " + fmt(vfd.hardStopPeakArrestForce_N / 1000.0, 2) + " kN | Anchor SF " + fmt(vfd.hardStopAnchorShearSafetyRatio, 1) + "x" }, "Holding brake " + fmt(vfd.holdingBrakeStaticTorque_Nm, 0) + " Nm (slope SF " + fmt(vfd.holdingBrakeSlopeSafetyRatio, 1) + "x) | R_brk " + fmt(vfd.brakingResistor_Ohm, 0) + " Ohm"],
              ["ISO 13855 Light-Curtain Setback", { mono: true, text: "S=" + fmt(lc.governingRequiredSetback_mm, 1) + " mm vs Apron " + fmt(lc.entryApronSetback_mm, 1) + " mm (margin " + (lc.setbackMargin_mm >= 0 ? "+" : "") + fmt(lc.setbackMargin_mm, 1) + " mm)" }, lc.intrusionRegime + " (d=" + fmt(lc.curtainBeamResolution_mm, 0) + " mm, C=" + fmt(lc.intrusionDistanceC_mm, 0) + " mm) | T_stop " + fmt(lc.shuttleStopTimeBudget_ms, 1) + " / " + fmt(lc.liftStopTimeBudget_ms, 1) + " ms"],
              ["Hardwired Dual-Channel Safety Relay", { mono: true, text: "2-ch + KM1/KM2 EDM | MTTFd " + fmt(sChain.singleChannelMttfdCapped_yr, 0) + " yr cap | DC " + fmt(sChain.diagnosticCoverageAvg_pct, 0) + "% | CCF " + String(sChain.commonCauseFailureScore) }, sChain.certificationStatus + " | PLC galvanic read-only barrier"]
            ]
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED ISO 13855 Light-Curtain Setback & Hard-Stop preview
          var isoBox = el("div", { className: "slider-group" });
          isoBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive ISO 13855 Light-Curtain Setback & Runaway Hard-Stop Sensitivity" }));
          var isoRow1 = el("div", { className: "slider-row" });
          isoRow1.appendChild(el("label", { for: "mpg-iso-beam-res", textContent: "Curtain Beam Resolution d (mm)" }));
          var beamSel = el("select", { id: "mpg-iso-beam-res", className: "mpg-select" });
          [
            ["14", "14 mm (finger detection, C = 0 mm)"],
            ["30", "30 mm (hand detection, C = 128 mm - baseline)"],
            ["40", "40 mm (hand limit, C = 208 mm)"],
            ["70", "70 mm (coarse arm reach-through, C = 850 mm)"]
          ].forEach(function (opt) {
            var o = el("option", { value: opt[0], textContent: opt[1] });
            if (opt[0] === "30") { o.setAttribute("selected", "selected"); }
            beamSel.appendChild(o);
          });
          beamSel.value = "30";
          isoRow1.appendChild(beamSel);
          isoBox.appendChild(isoRow1);

          var isoRow2 = el("div", { className: "slider-row" });
          isoRow2.appendChild(el("label", { for: "mpg-iso-apron", textContent: "Entry Apron Setback (mm)" }));
          var apronSlider = el("input", { type: "range", id: "mpg-iso-apron", min: "200", max: "1200", step: "10", value: String(Math.round(lc.entryApronSetback_mm)) });
          var apronVal = el("span", { id: "mpg-iso-apron-val", className: "mono", textContent: fmt(lc.entryApronSetback_mm, 0) + " mm" });
          isoRow2.appendChild(apronSlider);
          isoRow2.appendChild(apronVal);
          isoBox.appendChild(isoRow2);

          var isoOut = el("p", { id: "mpg-iso-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          isoBox.appendChild(isoOut);
          root.appendChild(isoBox);

          function updateIsoPreview() {
            var dMm = Number(beamSel.value || "30");
            var apron = Number(apronSlider.value || lc.entryApronSetback_mm);
            var cVal = dMm <= 14 ? 0.0 : (dMm <= 40 ? 8.0 * (dMm - 14.0) : 850.0);
            var regime = dMm <= 14 ? "FINGER_LE_14MM" : (dMm <= 40 ? "HAND_14_TO_40MM" : "ARM_GT_40MM");
            var tGov = Math.max(lc.shuttleStopTimeBudget_ms, lc.liftStopTimeBudget_ms);
            var sReq = lc.approachSpeedK_mm_s * (tGov / 1000.0) + cVal;
            var margin = apron - sReq;
            apronVal.textContent = fmt(apron, 0) + " mm";
            isoOut.textContent =
              "ISO 13855 CLIENT_PREVIEW_UNREVIEWED: d=" + fmt(dMm, 0) + " mm (" + regime + ", C=" + fmt(cVal, 0) + " mm) | " +
              "S_req=" + fmt(sReq, 1) + " mm vs Apron " + fmt(apron, 0) + " mm -> Margin " +
              (margin >= 0 ? "+" : "") + fmt(margin, 1) + " mm (" + (margin >= 0 ? "WITHIN SCREEN" : "EXCEEDS APRON - INCREASE SETBACK OR FINER BEAM") + ")";
          }
          beamSel.addEventListener("change", updateIsoPreview);
          apronSlider.addEventListener("input", updateIsoPreview);
          updateIsoPreview();

          root.appendChild(makeTable(
            "IF-MPG-DAT-001 Sensor Validity & Discordance Matrix (" + sMat.bomSensorItemId + ": " + String(sMat.bomSensorTotalCount) + " Sensors + " + sMat.safetyKitItemId + ")",
            ["Group", "BOM / Qty", "Sensor Role", "Debounce & Discordance Rule", "Latched Fault"],
            sMat.groups.map(function (grp) {
              return [
                { mono: true, text: grp.groupId },
                { mono: true, text: grp.bomItemId + " (" + String(grp.countInBomSen001) + ")" },
                grp.sensorRole,
                fmt(grp.debounce_ms, 0) + " ms | " + grp.discordanceRule,
                { mono: true, text: grp.latchedInterlockReason }
              ];
            })
          ));

          var fw = lifecycle.firmware_parity;
          var mt = lifecycle.maintenance;
          var mf = lifecycle.manufacturing;
          var pillarRows = [
            ["C++17 Safety-Interlock Parity", { mono: true, text: fw.header_file }, fw.namespace_symbol + " (" + String(fw.canonical_fault_reasons_count) + " canonical InterlockReason codes)", { mono: true, text: "NON-SAFETY HOST REFERENCE" }],
            ["Proposed Maintenance Package", { mono: true, text: mt.directory }, String(mt.service_intervals_count) + " intervals (SVC-MPG-001..014) + " + String(mt.procedures_count) + " procedures (PR-MPG-001..008)", { mono: true, text: mt.interval_status }],
            ["Unreleased Manufacturing & Erection", { mono: true, text: mf.directory }, String(mf.operations_count) + " ops (OP-MPG-000..150), " + String(mf.qc_gates_count) + " QC gates (" + String(mf.hold_points_count) + " H-gates), " + String(mf.work_instructions_count) + " work instructions", { mono: true, text: mf.template_status + " (release=false)" }]
          ];
          if (frameRec && frameRec.cad_subassemblies) {
            var cadSub = frameRec.cad_subassemblies;
            pillarRows.push([
              "Parametric Sub-Assembly CAD",
              { mono: true, text: cadSub.source_files.join(", ") },
              String(cadSub.modules.length) + " modules (" + cadSub.render_modes.join("/") + ") + " + String(cadSub.showroom_grounded_safety_primitives_count) + " grounded 3D showroom safety primitives",
              { mono: true, text: cadSub.readiness_level + " (" + cadSub.license + ", NOT fab CAD)" }
            ]);
          }
          root.appendChild(makeTable(
            "OCE-MPG-01 Lifecycle Pillars (Firmware Host Reference, Maintenance, Unreleased Manufacturing & Sub-Assembly CAD)",
            ["Pillar", "Directory / Artifact", "Scope", "Release Status"],
            pillarRows
          ));
        }

        if (frameRec) {
          var pfs = frameRec.portal_frame_summary;
          root.appendChild(el("h3", { textContent: "6. AN-MPG-006A 2D Portal Frame Stiffness (DI-MPG-STR-001) & Degraded Single-Bay Recovery (DI-MPG-CAP-001)" }));
          root.appendChild(makeTable(
            "AN-MPG-006A 2D Euler-Bernoulli Direct-Stiffness Portal Frame Screen (2L drift " + fmt(pfs.two_level_drift_reduction_factor, 1) + "x / 4L drift " + fmt(pfs.four_level_tower_drift_reduction_factor, 1) + "x stiffer braced; max residual " + pfs.max_equilibrium_residual_n.toExponential(2) + " N)",
            ["Portal Case", "Section / Bracing", "Lateral Load", "Max Drift", "M_col (kNm)", "AISC H1 IR", "Baseplate Comp / Shear", "Residual (N)"],
            frameRec.portal_frame_cases.map(function (pc) {
              return [
                { mono: true, text: pc.case_id },
                pc.column_section + " / " + pc.brace_section,
                pc.governing_lateral_source + " (" + fmt(pc.applied_lateral_kn, 2) + " kN)",
                { mono: true, text: fmt(pc.max_drift_mm, 2) + " mm (H/" + fmt(pc.drift_denominator, 0) + ")" },
                { mono: true, text: fmt(pc.max_column_moment_knm, 2) },
                { mono: true, text: fmt(pc.aisc_ir, 4) + " (" + pc.aisc_equation + ")" },
                { mono: true, text: fmt(pc.baseplate_comp_kn, 1) + " / " + fmt(pc.baseplate_shear_kn, 1) + " kN" },
                { mono: true, text: pc.max_residual_n.toExponential(2) }
              ];
            })
          ));

          var dr = frameRec.degraded_recovery;
          root.appendChild(makeTable(
            "DI-MPG-CAP-001 Degraded Single-Bay Failure Recovery Summary (Exact BFS; Trapped Vehicles Require " + dr.recovery_procedure_ref + ")",
            ["Scenario", "Grid", "Parked", "Worst Single-Point Bay / Mode", "Worst Evacuable", "Worst Trapped", "Evac Rate"],
            dr.scenarios.map(function (sc) {
              return [
                sc.label,
                { mono: true, text: String(sc.levels) + "L x " + String(sc.bays) + "B" },
                { mono: true, text: String(sc.total_parked_vehicles) },
                { mono: true, text: "Bay " + String(sc.worst_case_fault_bay) + " " + sc.worst_case_fault_mode },
                { mono: true, text: String(sc.worst_case_evacuable) + "/" + String(sc.total_parked_vehicles) },
                { mono: true, text: String(sc.worst_case_trapped) },
                { mono: true, text: fmt(sc.worst_case_evacuation_rate_pct, 1) + "%" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED Degraded Single-Bay Fault Selector
          var degBox = el("div", { className: "slider-group" });
          degBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive DI-MPG-CAP-001 Degraded Single-Bay Fault Recovery Selector" }));
          var degScRow = el("div", { className: "slider-row" });
          degScRow.appendChild(el("label", { for: "mpg-deg-scenario", textContent: "Garage Configuration" }));
          var degScSel = el("select", { id: "mpg-deg-scenario", className: "mpg-select" });
          dr.scenarios.forEach(function (sc, idx) {
            var opt = el("option", { value: sc.key, textContent: sc.label });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            degScSel.appendChild(opt);
          });
          degScSel.value = dr.scenarios[0].key;
          degScRow.appendChild(degScSel);
          degBox.appendChild(degScRow);

          var degModeRow = el("div", { className: "slider-row" });
          degModeRow.appendChild(el("label", { for: "mpg-deg-mode", textContent: "Injected Single-Bay Fault Mode" }));
          var degModeSel = el("select", { id: "mpg-deg-mode", className: "mpg-select" });
          dr.fault_modes.forEach(function (fm, idx) {
            var opt = el("option", { value: fm, textContent: fm });
            if (idx === 1) { opt.setAttribute("selected", "selected"); }
            degModeSel.appendChild(opt);
          });
          degModeSel.value = dr.fault_modes[1] || dr.fault_modes[0];
          degModeRow.appendChild(degModeSel);
          degBox.appendChild(degModeRow);

          var degBayRow = el("div", { className: "slider-row" });
          degBayRow.appendChild(el("label", { for: "mpg-deg-bay", textContent: "Faulted Bay Index" }));
          var degBaySel = el("select", { id: "mpg-deg-bay", className: "mpg-select" });
          degBayRow.appendChild(degBaySel);
          degBox.appendChild(degBayRow);

          var degOut = el("p", { id: "mpg-deg-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          degBox.appendChild(degOut);
          root.appendChild(degBox);

          var drByKey = {};
          dr.scenarios.forEach(function (sc) { drByKey[sc.key] = sc; });

          function populateDegBays() {
            var sc = drByKey[degScSel.value] || dr.scenarios[0];
            degBaySel.textContent = "";
            for (var b = 0; b < sc.bays; b++) {
              var opt = el("option", { value: String(b), textContent: "Bay " + String(b) });
              if (b === (sc.bays >= 3 ? 1 : 0)) { opt.setAttribute("selected", "selected"); }
              degBaySel.appendChild(opt);
            }
            degBaySel.value = String(sc.bays >= 3 ? 1 : 0);
          }

          function updateDegPreview() {
            var sc = drByKey[degScSel.value] || dr.scenarios[0];
            var bayNum = Number(degBaySel.value || "0");
            var fMode = degModeSel.value || dr.fault_modes[0];
            var match = null;
            for (var i = 0; i < sc.cases.length; i++) {
              if (sc.cases[i].fault_bay === bayNum && sc.cases[i].fault_mode === fMode) {
                match = sc.cases[i];
                break;
              }
            }
            if (!match) {
              degOut.textContent = "DEGRADED RECOVERY CLIENT_PREVIEW_UNREVIEWED: No matching fault case.";
              return;
            }
            var trapList = match.trapped_vehicle_ids.length ? match.trapped_vehicle_ids.join(", ") : "NONE";
            var evacList = match.evacuable_vehicle_ids.length ? match.evacuable_vehicle_ids.join(", ") : "NONE";
            var manNote = match.requires_manual_recovery
              ? ("MANUAL RECOVERY REQUIRED (" + dr.recovery_procedure_ref + ")")
              : "ALL VEHICLES EVACUABLE";
            degOut.textContent =
              "DEGRADED RECOVERY CLIENT_PREVIEW_UNREVIEWED: " + sc.scenario_id + " | Bay " + String(bayNum) + " " + fMode +
              " -> Evacuable " + String(match.evacuable_count) + "/" + String(sc.total_parked_vehicles) +
              " (" + fmt(match.evacuation_rate_pct, 1) + "%: " + evacList + ") | Trapped: " + trapList +
              " | Max " + String(match.max_recovery_moves) + " moves (" + fmt(match.max_recovery_time_s, 1) + " s) | " + manNote;
          }

          degScSel.addEventListener("change", function () {
            populateDegBays();
            updateDegPreview();
          });
          degModeSel.addEventListener("change", updateDegPreview);
          degBaySel.addEventListener("change", updateDegPreview);
          populateDegBays();
          updateDegPreview();
        }

        if (ssf) {
          var lsg = ssf.lift_sync_and_grillage;
          var scase = ssf.safety_case;
          var fnd = ssf.foundation;

          // Section 7: AN-MPG-007A Eccentric Pallet Grillage, Dual-Cylinder Lift Sync & Wheel-Chock Retention
          root.appendChild(el("h3", { textContent: "7. AN-MPG-007A Eccentric Pallet Grillage, Lift-Sync ODE & Wheel-Chock Retention" }));
          root.appendChild(makeTable(
            "AN-MPG-007A 4-Wheel Eccentric Pallet Grillage Screen (L/360 = " + fmt(lsg.l_over_360_limit_mm, 2) + " mm; AN-MPG-001A exact cross-check err " + lsg.an_mpg_001a_moment_rel_error.toExponential(1) + ")",
            ["Load Case", "Heavy Side", "Side Factor", "Stress (MPa)", "Yield SF", "Deflection (mm)", "L/360 Screen"],
            lsg.grillage_cases.map(function (gc) {
              return [
                gc.label,
                { mono: true, text: gc.heavy_side.toUpperCase() + " (" + fmt(gc.heavy_side_share_pct, 2) + "%)" },
                { mono: true, text: fmt(gc.side_eccentricity_factor, 4) + "x" + (gc.exceeds_scalar_115 ? " (>1.15x)" : "") },
                { mono: true, text: fmt(gc.max_stress_mpa, 2) },
                { mono: true, text: fmt(gc.yield_sf, 2) + "x" },
                { mono: true, text: fmt(gc.max_deflection_mm, 2) },
                { mono: true, text: gc.meets_l360 ? "PASS" : "EXCEEDS L/360" }
              ];
            })
          ));

          root.appendChild(makeTable(
            "AN-MPG-007A Dual-Cylinder Lift Sync RK4 ODE & Hose-Burst Transient (Trip " + fmt(lsg.hardwired_skew_trip_mm, 0) + " mm; Hose-Burst Margin " + fmt(lsg.hose_burst_pawl_overlap_margin_mm, 1) + " mm)",
            ["Sync Scenario", "Oil Temp / Visc", "Divider Err", "Unprotected Skew", "Trip Time", "Protected Skew", "Relief Unprot"],
            lsg.sync_scenarios.map(function (ss) {
              return [
                { mono: true, text: ss.scenario_id },
                { mono: true, text: fmt(ss.oil_temp_c, 0) + " C / " + fmt(ss.viscosity_cst, 1) + " cSt" },
                { mono: true, text: fmt(ss.divider_error_pct, 1) + "%" },
                { mono: true, text: fmt(ss.unprotected_skew_mm, 2) + " mm" },
                { mono: true, text: ss.skew_trip_time_s === null ? "NONE" : (fmt(ss.skew_trip_time_s, 2) + " s") },
                { mono: true, text: fmt(ss.protected_skew_mm, 2) + " mm" },
                { mono: true, text: ss.relief_activated_unprotected ? "CRACKED 5.97 MPa" : "NO" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED Drawer-Jam & Wheel-Chock Sensitivity Widget
          var jamBox = el("div", { className: "slider-group" });
          jamBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-007A Drawer-Jam (B = mu*W/H) & SUV Wheel-Chock Sensitivity" }));

          var hRow = el("div", { className: "slider-row" });
          hRow.appendChild(el("label", { "for": "mpg-jam-hshoe", textContent: "Guide-Shoe Spacing H_shoe (m)" }));
          var hSlider = el("input", { type: "range", id: "mpg-jam-hshoe", min: "0.30", max: "1.20", step: "0.05", value: fmt(lsg.recommended_shoe_spacing_m, 2), "aria-valuetext": fmt(lsg.recommended_shoe_spacing_m, 2) + " m" });
          var hValSpan = el("span", { id: "mpg-jam-hshoe-val", className: "mono", textContent: fmt(lsg.recommended_shoe_spacing_m, 2) + " m" });
          hRow.appendChild(hSlider);
          hRow.appendChild(hValSpan);
          jamBox.appendChild(hRow);

          var muRow = el("div", { className: "slider-row" });
          muRow.appendChild(el("label", { "for": "mpg-jam-mu", textContent: "Guide Friction Coeff mu" }));
          var muSlider = el("input", { type: "range", id: "mpg-jam-mu", min: "0.05", max: "0.35", step: "0.05", value: "0.30", "aria-valuetext": "0.30" });
          var muValSpan = el("span", { id: "mpg-jam-mu-val", className: "mono", textContent: "0.30" });
          muRow.appendChild(muSlider);
          muRow.appendChild(muValSpan);
          jamBox.appendChild(muRow);

          var chRow = el("div", { className: "slider-row" });
          chRow.appendChild(el("label", { "for": "mpg-chock-h", textContent: "Wheel-Chock Height h (mm)" }));
          var chSlider = el("input", { type: "range", id: "mpg-chock-h", min: "40", max: "120", step: "10", value: "90", "aria-valuetext": "90 mm" });
          var chValSpan = el("span", { id: "mpg-chock-h-val", className: "mono", textContent: "90 mm" });
          chRow.appendChild(chSlider);
          chRow.appendChild(chValSpan);
          jamBox.appendChild(chRow);

          var jamOut = el("p", { id: "mpg-jam-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          jamBox.appendChild(jamOut);
          root.appendChild(jamBox);

          function updateJamAndChockPreview() {
            var hShoe = Number(hSlider.value || lsg.recommended_shoe_spacing_m);
            var muVal = Number(muSlider.value || 0.30);
            var hChockMm = Number(chSlider.value || 90);
            var bindIdx = (muVal * lsg.clear_guide_span_m) / Math.max(0.05, hShoe);
            var jamVerdict = bindIdx >= 1.0 ? "SELF-LOCK JAM (B >= 1.0)" : "NON-LOCKING OK (B < 1.0)";
            var rSuv = 0.38;
            var hChockM = hChockMm / 1000.0;
            var tiltRad = (lsg.hose_burst_worst_tilt_deg * Math.PI) / 180.0;
            var beta = Math.atan2(Math.sqrt(Math.max(0.0, 2.0 * rSuv * hChockM - hChockM * hChockM)), Math.max(1e-6, rSuv - hChockM));
            var climbG = Math.tan(Math.max(0.0, beta - tiltRad));
            var crashSf = climbG / lsg.runaway_crash_demand_g;
            var chockVerdict = crashSf >= 1.0 ? "RETAINS SUV CRASH" : "FAILS SUV 1.5x CRASH";
            hValSpan.textContent = fmt(hShoe, 2) + " m";
            muValSpan.textContent = fmt(muVal, 2);
            chValSpan.textContent = fmt(hChockMm, 0) + " mm";
            hSlider.setAttribute("aria-valuetext", fmt(hShoe, 2) + " m");
            muSlider.setAttribute("aria-valuetext", fmt(muVal, 2));
            chSlider.setAttribute("aria-valuetext", fmt(hChockMm, 0) + " mm");
            jamOut.textContent =
              "LIFT-SYNC/CHOCK CLIENT_PREVIEW_UNREVIEWED: H_shoe=" + fmt(hShoe, 2) + " m, mu=" + fmt(muVal, 2) +
              " -> B=" + fmt(bindIdx, 3) + " (" + jamVerdict + ") | Chock h=" + fmt(hChockMm, 0) + " mm (SUV R=380 mm, tilt " +
              fmt(lsg.hose_burst_worst_tilt_deg, 2) + " deg) -> climb=" + fmt(climbG, 3) + " g, crash SF=" + fmt(crashSf, 2) + "x (" + chockVerdict + ")";
          }
          hSlider.addEventListener("input", updateJamAndChockPreview);
          muSlider.addEventListener("input", updateJamAndChockPreview);
          chSlider.addEventListener("input", updateJamAndChockPreview);
          updateJamAndChockPreview();

          // Section 8: AN-MPG-008A Formal Boolean FTA, Interlock Model Check & Traceability Closure
          root.appendChild(el("h3", { textContent: "8. AN-MPG-008A Boolean Fault-Tree MCS, Exhaustive Interlock Model Check & Traceability" }));
          root.appendChild(makeTable(
            "AN-MPG-008A Fault-Tree MOCUS + Exact 2^n Proof (" + String(scase.total_minimal_cut_sets) + " MCS across " + String(scase.total_truth_table_rows) + " rows; 0 mismatches; " + String(scase.model_check_transitions) + " live transitions, 0 counterexamples)",
            ["Top Event", "Hazardous Consequence", "Basic Events", "MCS (Ord 1 / 2 / 3)", "Min Order", "Single-Point Disclosure"],
            scase.top_events.map(function (te) {
              return [
                { mono: true, text: te.top_event_id },
                te.title,
                { mono: true, text: String(te.basic_event_count) + " (2^n=" + String(te.truth_table_rows) + ")" },
                { mono: true, text: String(te.minimal_cut_set_count) + " (" + String(te.order1_count) + "/" + String(te.order2_count) + "/" + String(te.order3_count) + ")" },
                { mono: true, text: "Order " + String(te.minimum_cut_set_order) },
                { mono: true, text: te.has_order1_single_point ? ("ORDER-1: " + te.order1_events.join(", ")) : "ZERO SINGLE POINTS (DEFENSE-IN-DEPTH)" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED Fault-Tree Cut-Set Inspector
          var ftaBox = el("div", { className: "slider-group" });
          ftaBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-008A Boolean Fault-Tree Minimal Cut-Set Inspector" }));
          var ftaRow = el("div", { className: "slider-row" });
          ftaRow.appendChild(el("label", { "for": "mpg-fta-te", textContent: "Fault-Tree Top Event" }));
          var ftaSel = el("select", { id: "mpg-fta-te", className: "mpg-select" });
          scase.top_events.forEach(function (te, idx) {
            var opt = el("option", { value: te.top_event_id, textContent: te.top_event_id + " - " + te.title });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            ftaSel.appendChild(opt);
          });
          ftaSel.value = scase.top_events[0].top_event_id;
          ftaRow.appendChild(ftaSel);
          ftaBox.appendChild(ftaRow);
          var ftaOut = el("p", { id: "mpg-fta-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          ftaBox.appendChild(ftaOut);
          root.appendChild(ftaBox);

          var teById = {};
          scase.top_events.forEach(function (te) { teById[te.top_event_id] = te; });
          function updateFtaInspector() {
            var te = teById[ftaSel.value] || scase.top_events[0];
            var mcsPreview = te.minimal_cut_sets.slice(0, 6).map(function (c) { return "{" + c.join(" AND ") + "}"; }).join("; ");
            var moreStr = te.minimal_cut_sets.length > 6 ? (" ... (+" + String(te.minimal_cut_sets.length - 6) + " more)") : "";
            var spNote = te.has_order1_single_point
              ? ("WARNING: " + String(te.order1_count) + " structural/manufacturing ORDER-1 single points -> PE + QC mandatory")
              : ("Interlocked min cut order = " + String(te.minimum_cut_set_order) + " (0 single points)");
            ftaOut.textContent =
              "FTA CLIENT_PREVIEW_UNREVIEWED: " + te.top_event_id + " (" + String(te.minimal_cut_set_count) + " MCS, " +
              String(te.truth_table_rows) + " exact truth-table rows verified) | " + spNote + " | Cut sets: " + mcsPreview + moreStr;
          }
          ftaSel.addEventListener("change", updateFtaInspector);
          updateFtaInspector();

          root.appendChild(makeTable(
            "AN-MPG-008A Live Cross-Register Closure & Open Physical Release Blockers (" + ssf.functional_safety_certification_status + "; Broken Refs = " + String(scase.broken_cross_references) + ")",
            ["Verification Pillar", "Verified Coverage / Closure", "Open Physical Release Blocker"],
            [
              ["Interlock State-Machine Model Check", { mono: true, text: String(scase.model_check_invariants_passed) + "/" + String(scase.model_check_invariants_total) + " invariants (" + String(scase.model_check_transitions) + " transitions, " + String(scase.model_check_counterexamples) + " CE)" }, "Host Python/C++17 reference only; physical PL/SIL certification TBD"],
              ["Hazards & Safety Requirements", { mono: true, text: String(scase.hazards_total) + " HZ / " + String(scase.safety_requirements_total) + " SR (0 broken refs)" }, String(scase.hazards_open) + " open hazards; " + String(scase.safety_requirements_unverified) + " unverified SRs"],
              ["Load Cases, QC Gates & Design Inputs", { mono: true, text: String(scase.load_cases_total) + " LC / " + String(scase.qc_gates_total) + " QC gates" }, String(scase.load_cases_tbd) + " TBD load cases; " + String(scase.qc_gates_unreleased) + " unreleased QC gates; TBD: " + scase.design_inputs_tbd_ids.join(", ")],
              ["Physical Evidence & Release Gate", { mono: true, text: "evidenceRecords = " + String(scase.physical_evidence_records) }, "safetyCaseReleaseAuthorized = false; fabricationRelease = false"]
            ]
          ));

          // Section 9: AN-MPG-009A ACI 318-19 Slab Punching Shear, Ch. 17 Anchor Breakout Cones & AISC DG1 Baseplate
          root.appendChild(el("h3", { textContent: "9. AN-MPG-009A ACI 318-19 Slab Punching Shear, Concrete Anchor Breakout Cones & Baseplate" }));
          root.appendChild(makeTable(
            "AN-MPG-009A AISC Design Guide 1 Eccentric Baseplate Equilibrium (" + fnd.baseplate_spec + "; max F residual " + fnd.max_force_residual_n.toExponential(2) + " N; f'c = " + fmt(fnd.concrete_fc_mpa, 0) + " MPa)",
            ["Foundation Case", "Equilibrium Regime", "P / V / M Demand", "Tension Pair T_u", "Bearing Y (mm)", "t_req (mm)", "25 mm Plate"],
            fnd.load_cases.map(function (flc) {
              return [
                flc.label,
                { mono: true, text: flc.regime },
                { mono: true, text: fmt(flc.applied_compression_kn, 1) + " kN / " + fmt(flc.applied_shear_kn, 1) + " kN / " + fmt(flc.applied_moment_knm, 2) + " kNm" },
                { mono: true, text: fmt(flc.tension_pair_kn, 2) + " kN" },
                { mono: true, text: fmt(flc.bearing_y_mm, 1) },
                { mono: true, text: fmt(flc.required_plate_mm, 2) },
                { mono: true, text: flc.meets_25mm_plate ? "PASS" : "FAIL" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED ACI 318 Slab & Anchor Breakout Explorer
          var fndBox = el("div", { className: "slider-group" });
          fndBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-009A ACI 318-19 Slab Punching & Ch. 17 Anchor Breakout Explorer" }));

          var fndCaseRow = el("div", { className: "slider-row" });
          fndCaseRow.appendChild(el("label", { "for": "mpg-fnd-case", textContent: "Frame / Baseplate Load Case" }));
          var fndCaseSel = el("select", { id: "mpg-fnd-case", className: "mpg-select" });
          fnd.load_cases.forEach(function (flc, idx) {
            var opt = el("option", { value: flc.key, textContent: flc.label });
            if (flc.key === "fourLevelTowerBraced") { opt.setAttribute("selected", "selected"); }
            fndCaseSel.appendChild(opt);
          });
          fndCaseSel.value = "fourLevelTowerBraced";
          fndCaseRow.appendChild(fndCaseSel);
          fndBox.appendChild(fndCaseRow);

          var fndSlabRow = el("div", { className: "slider-row" });
          fndSlabRow.appendChild(el("label", { "for": "mpg-fnd-slab", textContent: "Concrete Slab Thickness h_slab (mm)" }));
          var fndSlabSel = el("select", { id: "mpg-fnd-slab", className: "mpg-select" });
          [
            ["100", "100 mm (thin residential - punching only; insufficient for M24 embedment)"],
            ["150", "150 mm (light commercial - h_ef = 100 mm)"],
            ["200", "200 mm (industrial baseline - h_ef = 150 mm)"],
            ["250", "250 mm (heavy industrial - h_ef = 180 mm)"]
          ].forEach(function (opt) {
            var o = el("option", { value: opt[0], textContent: opt[1] });
            if (opt[0] === "200") { o.setAttribute("selected", "selected"); }
            fndSlabSel.appendChild(o);
          });
          fndSlabSel.value = "200";
          fndSlabRow.appendChild(fndSlabSel);
          fndBox.appendChild(fndSlabRow);

          var fndLocRow = el("div", { className: "slider-row" });
          fndLocRow.appendChild(el("label", { "for": "mpg-fnd-loc", textContent: "Column Perimeter Location" }));
          var fndLocSel = el("select", { id: "mpg-fnd-loc", className: "mpg-select" });
          [
            ["interior", "Interior Column (4-sided punching, no edge cone truncation)"],
            ["edge", "Edge Column (3-sided punching, c_a1 = 150 mm edge cracking)"]
          ].forEach(function (opt) {
            var o = el("option", { value: opt[0], textContent: opt[1] });
            if (opt[0] === "interior") { o.setAttribute("selected", "selected"); }
            fndLocSel.appendChild(o);
          });
          fndLocSel.value = "interior";
          fndLocRow.appendChild(fndLocSel);
          fndBox.appendChild(fndLocRow);

          var fndOut = el("p", { id: "mpg-fnd-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          fndBox.appendChild(fndOut);
          root.appendChild(fndBox);

          var fndByKey = {};
          fnd.load_cases.forEach(function (flc) { fndByKey[flc.key] = flc; });
          function updateFoundationExplorer() {
            var flc = fndByKey[fndCaseSel.value] || fnd.load_cases[0];
            var hSlab = Number(fndSlabSel.value || "200");
            var loc = fndLocSel.value || "interior";
            var pMatch = null;
            for (var i = 0; i < flc.punching_matrix.length; i++) {
              if (flc.punching_matrix[i].slab_mm === hSlab && flc.punching_matrix[i].location === loc) {
                pMatch = flc.punching_matrix[i];
                break;
              }
            }
            var aMatch = null;
            for (var j = 0; j < flc.anchor_matrix.length; j++) {
              if (flc.anchor_matrix[j].slab_mm === hSlab && flc.anchor_matrix[j].location === loc) {
                aMatch = flc.anchor_matrix[j];
                break;
              }
            }
            var pStr = pMatch
              ? ("Punching DCR=" + fmt(pMatch.punching_dcr, 3) + " (" + (pMatch.passes ? "PASS" : "FAIL") + ", phi*Vc=" + fmt(pMatch.axial_cap_kn, 1) + " kN)")
              : "Punching N/A";
            var aStr = aMatch
              ? ("Ch.17 Anchor h_ef=" + fmt(aMatch.hef_mm, 0) + " mm, coneEff=" + fmt(aMatch.cone_eff * 100.0, 1) + "%, phi*Ncbg=" +
                fmt(aMatch.concrete_cap_kn, 1) + " kN vs steel " + fmt(aMatch.steel_cap_kn, 1) + " kN (" + aMatch.governing_shear_mode +
                ") -> Eq.17.8.3 IR=" + fmt(aMatch.aci_ir, 3) + " (" + (aMatch.passes ? "PASS" : "FAIL") + ")")
              : "Ch.17 Anchor N/A (100 mm slab too thin for M24 embedment)";
            fndOut.textContent =
              "FOUNDATION CLIENT_PREVIEW_UNREVIEWED: " + flc.case_id + " | " + String(hSlab) + " mm " + loc +
              " | " + pStr + " | " + aStr;
          }
          fndCaseSel.addEventListener("change", updateFoundationExplorer);
          fndSlabSel.addEventListener("change", updateFoundationExplorer);
          fndLocSel.addEventListener("change", updateFoundationExplorer);
          updateFoundationExplorer();
        }

        if (cdf) {
          var ecData = cdf.erection_and_climate;
          var dfData = cdf.dynamics_and_fatigue;

          // Section 10: AN-MPG-010A Erection Tolerance Stack-Up, All-Season Climate Envelope & Service Props
          root.appendChild(el("h3", { textContent: "10. AN-MPG-010A Erection Tolerance Stack-Up, All-Season Climate Envelope & Service Props" }));
          root.appendChild(makeTable(
            "AN-MPG-010A 3D Guide-Rail Tolerance Stack-Up & LC-MPG-007 Drop-Latch Worst-Case Screen (WC Overlap " + fmt(ecData.wc_drop_latch_overlap_mm, 1) + " mm; WC Air Gap " + fmt(ecData.wc_drop_latch_air_gap_mm, 1) + " mm; Pawl SF " + fmt(ecData.wc_drop_latch_pawl_sf, 2) + "x)",
            ["Tolerance Case", "Required Slot (+/-mm)", "Worst-Case Clear (mm)", "RSS Clear (mm)", "Guide Binding", "Screen Status"],
            ecData.guide_rail_cases.map(function (gc) {
              return [
                gc.label,
                { mono: true, text: "+/-" + fmt(gc.required_slot_mm, 1) + " mm" },
                { mono: true, text: (gc.wc_clearance_mm >= 0 ? "+" : "") + fmt(gc.wc_clearance_mm, 2) },
                { mono: true, text: (gc.rss_clearance_mm >= 0 ? "+" : "") + fmt(gc.rss_clearance_mm, 2) },
                { mono: true, text: gc.binds_wc ? "BINDS SOLID" : "CLEAR" },
                { mono: true, text: gc.passes ? "PASS" : "FAIL - REQUIRES SLOTTED RAIL" }
              ];
            })
          ));

          root.appendChild(makeTable(
            "AN-MPG-010A Paired Telescoping HSS 80/60 Service Props (L = 2.05 m, 20 mm 4140 Lock Pin; Heaviest Rigging Pick " + ecData.heaviest_pick_id + " " + fmt(ecData.heaviest_pick_mass_kg, 0) + " kg; Unbolted Columns Tip in 20 m/s Gust)",
            ["Service-Prop Load Case", "Supported Mass", "Axial / Prop", "P-Delta Moment", "AISC H1 IR", "Pin Shear DCR", "Screen"],
            ecData.service_prop_cases.map(function (pc) {
              return [
                pc.label,
                { mono: true, text: fmt(pc.total_mass_kg, 0) + " kg" },
                { mono: true, text: fmt(pc.axial_load_per_prop_kn, 2) + " kN" },
                { mono: true, text: fmt(pc.moment_nm, 1) + " Nm" },
                { mono: true, text: fmt(pc.aisc_h1_ir, 4) },
                { mono: true, text: fmt(pc.pin_shear_dcr, 4) },
                { mono: true, text: pc.passes ? "PASS" : "FAIL" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED All-Season Climate, Hydraulic Oil & Cold-Grease Pawl Explorer
          var climBox = el("div", { className: "slider-group" });
          climBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-010A All-Season Ambient Temp, Hydraulic Oil & Cold-Grease Pawl Explorer" }));

          var climTempRow = el("div", { className: "slider-row" });
          climTempRow.appendChild(el("label", { "for": "mpg-clim-temp", textContent: "Ambient Temperature (C)" }));
          var climTempSlider = el("input", { type: "range", id: "mpg-clim-temp", min: "-20", max: "45", step: "5", value: "-10", "aria-valuetext": "-10 C" });
          var climTempVal = el("span", { id: "mpg-clim-temp-val", className: "mono", textContent: "-10 C" });
          climTempRow.appendChild(climTempSlider);
          climTempRow.appendChild(climTempVal);
          climBox.appendChild(climTempRow);

          var climFluidRow = el("div", { className: "slider-row" });
          climFluidRow.appendChild(el("label", { "for": "mpg-clim-fluid", textContent: "Hydraulic Fluid Grade" }));
          var climFluidSel = el("select", { id: "mpg-clim-fluid", className: "mpg-select" });
          ecData.fluid_profiles.forEach(function (fl, idx) {
            var opt = el("option", { value: fl.fluid_id, textContent: fl.label + " (floor " + fmt(fl.cold_start_floor_c, 1) + " C)" });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            climFluidSel.appendChild(opt);
          });
          climFluidSel.value = ecData.fluid_profiles[0].fluid_id;
          climFluidRow.appendChild(climFluidSel);
          climBox.appendChild(climFluidRow);

          var climGreaseRow = el("div", { className: "slider-row" });
          climGreaseRow.appendChild(el("label", { "for": "mpg-clim-grease", textContent: "Drop-Latch Pawl Lubricant" }));
          var climGreaseSel = el("select", { id: "mpg-clim-grease", className: "mpg-select" });
          [
            ["NLGI2_MINERAL", "NLGI-2 Mineral Grease (thickens below 0 C)"],
            ["DRY_PTFE_PAO", "Dry PTFE / -40 C Synthetic PAO Film (recommended)"]
          ].forEach(function (item, idx) {
            var opt = el("option", { value: item[0], textContent: item[1] });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            climGreaseSel.appendChild(opt);
          });
          climGreaseSel.value = "NLGI2_MINERAL";
          climGreaseRow.appendChild(climGreaseSel);
          climBox.appendChild(climGreaseRow);

          var climOut = el("p", { id: "mpg-clim-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          climBox.appendChild(climOut);
          root.appendChild(climBox);

          var fluidById = {};
          ecData.fluid_profiles.forEach(function (fl) { fluidById[fl.fluid_id] = fl; });

          function interpFluidSweep(sweep, tVal) {
            if (!sweep.length) { return { viscosity_cst: 46.0, suction_drop_kpa: 5.0 }; }
            if (tVal <= sweep[0].temp_c) { return sweep[0]; }
            if (tVal >= sweep[sweep.length - 1].temp_c) { return sweep[sweep.length - 1]; }
            for (var i = 0; i < sweep.length - 1; i++) {
              var a = sweep[i];
              var b = sweep[i + 1];
              if (tVal >= a.temp_c && tVal <= b.temp_c) {
                var frac = (tVal - a.temp_c) / Math.max(1e-6, b.temp_c - a.temp_c);
                var visc = Math.exp(Math.log(Math.max(1e-3, a.viscosity_cst)) * (1.0 - frac) + Math.log(Math.max(1e-3, b.viscosity_cst)) * frac);
                var dp = a.suction_drop_kpa + (b.suction_drop_kpa - a.suction_drop_kpa) * frac;
                return { viscosity_cst: visc, suction_drop_kpa: dp };
              }
            }
            return sweep[0];
          }

          function lookupPawlCase(greaseKey, tVal) {
            var candidates = ecData.pawl_lubricant_cases.filter(function (pc) {
              return greaseKey === "DRY_PTFE_PAO"
                ? pc.case_id.indexOf("DRY_PTFE") >= 0
                : pc.case_id.indexOf("NLGI2") >= 0;
            });
            if (!candidates.length) { return ecData.pawl_lubricant_cases[0]; }
            var best = candidates[0];
            var bestDist = Math.abs(tVal - best.ambient_temp_c);
            for (var i = 1; i < candidates.length; i++) {
              var d = Math.abs(tVal - candidates[i].ambient_temp_c);
              if (d < bestDist) { best = candidates[i]; bestDist = d; }
            }
            return best;
          }

          function updateClimatePreview() {
            var tC = Number(climTempSlider.value || "-10");
            var fl = fluidById[climFluidSel.value] || ecData.fluid_profiles[0];
            var greaseKey = climGreaseSel.value || "NLGI2_MINERAL";
            if (climTempSlider.style && typeof climTempSlider.style.setProperty === "function") {
              climTempSlider.style.setProperty("--attr-min", climTempSlider.min || "-20");
              climTempSlider.style.setProperty("--attr-max", climTempSlider.max || "45");
              climTempSlider.style.setProperty("--control-value", String(tC));
            }
            climTempSlider.setAttribute("aria-valuetext", fmt(tC, 0) + " C");
            climTempVal.textContent = fmt(tC, 0) + " C";
            var pt = interpFluidSweep(fl.sweep, tC);
            var cavitates = (tC < fl.cold_start_floor_c) || (pt.viscosity_cst > 860.0) || (pt.suction_drop_kpa > 20.0);
            var pumpNote = cavitates
              ? ("CAVITATION / VISC RISK (>860 cSt or <" + fmt(fl.cold_start_floor_c, 1) + " C floor -> 1.5 kW tank preheat " + fmt(ecData.heater_1500w_warmup_min, 1) + " min)")
              : "PUMP STARTUP OK";
            var pawl = lookupPawlCase(greaseKey, tC);
            var pawlNote = pawl.locks_before_drop
              ? ("LOCKS IN " + fmt(pawl.full_lock_ms, 2) + " ms <= " + fmt(ecData.pawl_gravity_free_drop_ms, 2) + " ms PASS")
              : ("MISSES DROP WINDOW (" + fmt(pawl.full_lock_ms, 2) + " ms > " + fmt(ecData.pawl_gravity_free_drop_ms, 2) + " ms FAIL)");
            var summerNote = tC >= 40
              ? (" | Hot-ambient 20 cyc/hr trips 65 C inhibit (needs UA >= " + fmt(ecData.required_summer_cooler_ua_w_k, 1) + " W/K cooler or <= " + String(ecData.passive_max_cph_at_45c) + " cyc/hr)")
              : "";
            climOut.textContent =
              "CLIMATE CLIENT_PREVIEW_UNREVIEWED: T=" + fmt(tC, 0) + " C | " + fl.fluid_id +
              " ~" + fmt(pt.viscosity_cst, 1) + " cSt (dP " + fmt(pt.suction_drop_kpa, 2) + " kPa) -> " + pumpNote +
              " | Pawl (" + pawl.case_id + "): " + pawlNote + summerNote;
          }
          climTempSlider.addEventListener("input", updateClimatePreview);
          climFluidSel.addEventListener("change", updateClimatePreview);
          climGreaseSel.addEventListener("change", updateClimatePreview);
          updateClimatePreview();

          // Section 11: AN-MPG-011A 2D Modal / P-Delta Dynamics, AISC 360 Fatigue & Elastoplastic Impact
          root.appendChild(el("h3", { textContent: "11. AN-MPG-011A 2D Modal / P-Delta Dynamics, AISC 360 Fatigue & Elastoplastic Arrest" }));
          root.appendChild(makeTable(
            "AN-MPG-011A Guyan-Condensed 2D Modal & Consistent K_G P-Delta Screen (2L Braced " + fmt(dfData.two_level_braced_freq_gain, 2) + "x / 4L Braced " + fmt(dfData.four_level_braced_freq_gain, 2) + "x f1 Gain; 100.0% Modal Mass Closure)",
            ["Portal Frame Case", "f1 (Hz) / T1 (s)", "Eff Mass 1", "ASCE 7 Sa / SRSS V", "HPU 60 Hz Ratio", "P-Delta B2 / lambda_cr", "Isolator / Plateau Flag"],
            dfData.modal_cases.map(function (mc) {
              var flags = [];
              if (mc.requires_hpu_isolators) { flags.push("HPU ISOLATORS REQ"); }
              if (mc.on_asce7_plateau) { flags.push("0.60g PLATEAU"); }
              if (!flags.length) { flags.push("SEPARATED OK"); }
              return [
                mc.label,
                { mono: true, text: fmt(mc.f1_hz, 2) + " Hz / " + fmt(mc.t1_s, 3) + " s" },
                { mono: true, text: fmt(mc.eff_mass_1_pct, 1) + "%" },
                { mono: true, text: fmt(mc.sa_g, 3) + " g / " + fmt(mc.srss_base_shear_kn, 1) + " kN" },
                { mono: true, text: fmt(mc.ratio_60hz, 2) + "x" },
                { mono: true, text: fmt(mc.b2_amp, 4) + " / " + fmt(mc.lambda_cr, 1) },
                { mono: true, text: flags.join(" | ") }
              ];
            })
          ));

          root.appendChild(makeTable(
            "AN-MPG-011A AISC 360 App. 3 20-Year Cyclic Fatigue (35 mm Sheave Pin Goodman SF " + fmt(dfData.sheave_pin_goodman_sf, 2) + "x; Shuttle Track Two-Block Miner D = " + fmt(dfData.shuttle_track_miner_damage, 6) + ")",
            ["Steel Detail", "AISC Cat", "20-Yr Cycles", "Stress Range", "CAFTL", "Miner D", "20-Yr Screen"],
            dfData.fatigue_details.map(function (fd) {
              return [
                fd.label,
                { mono: true, text: fd.category },
                { mono: true, text: String(fd.design_cycles) },
                { mono: true, text: fmt(fd.stress_range_mpa, 2) + " MPa" },
                { mono: true, text: fmt(fd.caftl_mpa, 1) + " MPa" },
                { mono: true, text: fmt(fd.damage_20yr, 4) },
                { mono: true, text: fd.infinite_life ? "INFINITE LIFE" : (fd.passes_20yr ? "PASS" : "FAIL (D > 1.0)") }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED Modal/Fatigue & Elastoplastic Arrest Regime Explorer
          var dynBox = el("div", { className: "slider-group" });
          dynBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-011A Modal/Fatigue Bracing & Elastoplastic LC-MPG-007 Arrest Explorer" }));

          var dynFrameRow = el("div", { className: "slider-row" });
          dynFrameRow.appendChild(el("label", { "for": "mpg-dyn-frame", textContent: "Frame Bracing Case" }));
          var dynFrameSel = el("select", { id: "mpg-dyn-frame", className: "mpg-select" });
          dfData.modal_cases.forEach(function (mc) {
            var opt = el("option", { value: mc.key, textContent: mc.label });
            if (mc.key === "twoLevelBraced") { opt.setAttribute("selected", "selected"); }
            dynFrameSel.appendChild(opt);
          });
          dynFrameSel.value = "twoLevelBraced";
          dynFrameRow.appendChild(dynFrameSel);
          dynBox.appendChild(dynFrameRow);

          var dynImpRow = el("div", { className: "slider-row" });
          dynImpRow.appendChild(el("label", { "for": "mpg-dyn-impact", textContent: "LC-MPG-007 Arrest Regime" }));
          var dynImpSel = el("select", { id: "mpg-dyn-impact", className: "mpg-select" });
          dfData.impact_cases.forEach(function (ic, idx) {
            var opt = el("option", { value: ic.case_id, textContent: ic.label });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            dynImpSel.appendChild(opt);
          });
          dynImpSel.value = dfData.impact_cases[0].case_id;
          dynImpRow.appendChild(dynImpSel);
          dynBox.appendChild(dynImpRow);

          var dynOut = el("p", { id: "mpg-dyn-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          dynBox.appendChild(dynOut);
          root.appendChild(dynBox);

          var modalByKey = {};
          dfData.modal_cases.forEach(function (mc) { modalByKey[mc.key] = mc; });
          var impactById = {};
          dfData.impact_cases.forEach(function (ic) { impactById[ic.case_id] = ic; });

          function updateDynamicsPreview() {
            var mc = modalByKey[dynFrameSel.value] || dfData.modal_cases[0];
            var ic = impactById[dynImpSel.value] || dfData.impact_cases[0];
            var isoFlag = mc.requires_hpu_isolators
              ? ("HPU ISOLATORS MANDATORY (ratio " + fmt(mc.ratio_60hz, 2) + "x to 60 Hz motor)")
              : "Motor forcing separated OK";
            var fatFlag = (mc.key === "fourLevelTowerUnbracedSway" && dfData.four_level_unbraced_base_weld_fails)
              ? "4L unbraced Cat E' base weld FAILS 20-yr fatigue"
              : (mc.bracing_mode === "diagonally_braced" ? "Braced base weld INFINITE LIFE" : "Unbraced sway drift amplified");
            var impRegime = ic.yielded
              ? ("PLASTIC YIELD: set=" + fmt(ic.plastic_set_mm, 3) + " mm")
              : "ELASTIC ARREST: set=0.000 mm";
            dynOut.textContent =
              "DYNAMICS/IMPACT CLIENT_PREVIEW_UNREVIEWED: " + mc.case_id + " f1=" + fmt(mc.f1_hz, 2) + " Hz (lambda_cr=" +
              fmt(mc.lambda_cr, 1) + ", " + isoFlag + "; " + fatFlag + ") | " + ic.case_id + " (" + String(ic.active_pawls) +
              "-pawl, " + fmt(ic.drop_height_mm, 1) + " mm): F_pawl=" + fmt(ic.peak_per_pawl_kn, 1) + " kN, " + impRegime +
              ", rebound=" + fmt(ic.rebound_mm, 2) + " mm, Hertz=" + fmt(ic.hertz_mpa, 1) + " MPa (SVC-MPG-003/014 NDT mandatory)";
          }
          dynFrameSel.addEventListener("change", updateDynamicsPreview);
          dynImpSel.addEventListener("change", updateDynamicsPreview);
          updateDynamicsPreview();
        }

        if (hsf && hsf.hydraulics_and_acoustics && hsf.space_frame_3d) {
          var haData = hsf.hydraulics_and_acoustics;
          var sfData = hsf.space_frame_3d;

          // Section 12: AN-MPG-012A Hydraulic Water-Hammer Transients, Hose-Burst Whip & ISO 9613-2 Acoustics
          root.appendChild(el("h3", { textContent: "12. AN-MPG-012A Hydraulic Water-Hammer, Hose-Burst Whip & Acoustic Shroud Screen" }));
          root.appendChild(makeTable(
            "AN-MPG-012A Coupled Fluid-Structure Water-Hammer Transients (c_hose = " + fmt(haData.hose_wave_speed_bled_mps, 1) +
            " m/s, Tr = " + fmt(haData.branch_reflection_period_ms, 2) + " ms, Soft-Close -" + fmt(haData.soft_close_surge_reduction_pct, 1) +
            "% Surge, 10% Air -" + fmt(haData.air_10pct_bulk_modulus_drop_pct, 1) + "% K_eff)",
            ["Closure Case", "Close / Air", "Peak Port P", "Min Cyl P", "Relief / Cav", "Decel / Overshoot", "Hose 25 MPa SF"],
            haData.transient_cases.map(function (tc) {
              return [
                tc.label,
                { mono: true, text: fmt(tc.valve_close_ms, 0) + " ms / " + fmt(tc.free_air_pct, 0) + "%" },
                { mono: true, text: fmt(tc.peak_port_mpa, 3) + " MPa" },
                { mono: true, text: fmt(tc.min_cyl_mpa, 3) + " MPa" },
                { mono: true, text: (tc.relief_activated ? "CRACKED" : "CLOSED") + " / " + (tc.cavitated ? "CAV" : "NO CAV") },
                { mono: true, text: fmt(tc.pallet_decel_g, 3) + " g / " + fmt(tc.pallet_overshoot_mm, 2) + " mm" },
                { mono: true, text: fmt(tc.hose_working_sf, 2) + "x" }
              ];
            })
          ));

          root.appendChild(makeTable(
            "AN-MPG-012A Hose-Burst Skin Injection (> 0.69 MPa: ALL States Exceed " + fmt(haData.max_skin_injection_ratio, 1) +
            "x) & ISO 9613-2 Acoustic Mitigation (LOTO Bleed " + fmt(haData.loto_trapped_energy_j, 1) + " J / " + fmt(haData.loto_zero_pressure_bleed_ml, 1) + " mL)",
            ["Acoustic Configuration", "Source LwA", "IL vs Open", "1.0 m", "7.5 m (Day 60)", "15.0 m (Night 50)", "Vent Screen"],
            haData.acoustic_configs.map(function (cfg) {
              return [
                cfg.label,
                { mono: true, text: fmt(cfg.source_lwa_dba, 1) + " dBA" },
                { mono: true, text: "-" + fmt(cfg.insertion_loss_dba, 1) + " dBA" },
                { mono: true, text: fmt(cfg.spl_1m_dba, 1) + " dBA" },
                { mono: true, text: fmt(cfg.spl_7p5m_dba, 1) + " (" + (cfg.passes_day_60_7p5m ? "PASS" : "FAIL") + ")" },
                { mono: true, text: fmt(cfg.spl_15m_dba, 1) + " (" + (cfg.passes_night_50_15m ? "PASS" : "FAIL") + ")" },
                { mono: true, text: cfg.passes_cooling_vent ? "PASS (>=0.168 m2)" : "FAIL" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED Water-Hammer & Acoustic Distance Explorer
          var haBox = el("div", { className: "slider-group" });
          haBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-012A Valve-Closure & ISO 9613-2 Property-Line SPL Explorer" }));

          var haCaseRow = el("div", { className: "slider-row" });
          haCaseRow.appendChild(el("label", { "for": "mpg-ha-case", textContent: "Hydraulic Closure Regime" }));
          var haCaseSel = el("select", { id: "mpg-ha-case", className: "mpg-select" });
          haData.transient_cases.forEach(function (tc, idx) {
            var opt = el("option", { value: tc.case_id, textContent: tc.label });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            haCaseSel.appendChild(opt);
          });
          haCaseSel.value = haData.transient_cases[0].case_id;
          haCaseRow.appendChild(haCaseSel);
          haBox.appendChild(haCaseRow);

          var haAcRow = el("div", { className: "slider-row" });
          haAcRow.appendChild(el("label", { "for": "mpg-ha-acoustic", textContent: "HPU Acoustic Enclosure" }));
          var haAcSel = el("select", { id: "mpg-ha-acoustic", className: "mpg-select" });
          haData.acoustic_configs.forEach(function (cfg, idx) {
            var opt = el("option", { value: cfg.config_id, textContent: cfg.label });
            if (idx === 1) { opt.setAttribute("selected", "selected"); }
            haAcSel.appendChild(opt);
          });
          haAcSel.value = haData.acoustic_configs[1].config_id;
          haAcRow.appendChild(haAcSel);
          haBox.appendChild(haAcRow);

          var haDistRow = el("div", { className: "slider-row" });
          haDistRow.appendChild(el("label", { "for": "mpg-ha-dist", textContent: "Receiver Distance r (m)" }));
          var haDistSlider = el("input", { id: "mpg-ha-dist", type: "range", min: "1", max: "30", step: "0.5", value: "7.5", "aria-valuetext": "7.5 m" });
          var haDistVal = el("span", { id: "mpg-ha-dist-val", className: "mono", textContent: "7.5 m" });
          haDistRow.appendChild(haDistSlider);
          haDistRow.appendChild(haDistVal);
          haBox.appendChild(haDistRow);

          var haOut = el("p", { id: "mpg-ha-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          haBox.appendChild(haOut);
          root.appendChild(haBox);

          var haCaseMap = {};
          haData.transient_cases.forEach(function (tc) { haCaseMap[tc.case_id] = tc; });
          var haAcMap = {};
          haData.acoustic_configs.forEach(function (cfg) { haAcMap[cfg.config_id] = cfg; });

          function updateHydraulicsAcousticsPreview() {
            var tc = haCaseMap[haCaseSel.value] || haData.transient_cases[0];
            var cfg = haAcMap[haAcSel.value] || haData.acoustic_configs[1];
            var dist = Math.max(1.0, parseFloat(haDistSlider.value) || 7.5);
            haDistVal.textContent = fmt(dist, 1) + " m";
            haDistSlider.setAttribute("aria-valuetext", fmt(dist, 1) + " m");
            if (haDistSlider.style && typeof haDistSlider.style.setProperty === "function") {
              haDistSlider.style.setProperty("--attr-min", "1");
              haDistSlider.style.setProperty("--attr-max", "30");
              haDistSlider.style.setProperty("--control-value", String(dist));
            }
            var splEst = cfg.source_lwa_dba - 20.0 * (Math.log(dist) / Math.LN10) - 8.0 - 0.004 * dist;
            var dayOk = splEst <= 60.0 ? "PASS <=60 day" : "FAIL >60 day";
            var nightOk = splEst <= 50.0 ? "PASS <=50 night" : "FAIL >50 night";
            haOut.textContent =
              "HYDRAULICS/ACOUSTICS CLIENT_PREVIEW_UNREVIEWED: " + tc.case_id + " P_pk=" + fmt(tc.peak_port_mpa, 3) +
              " MPa (" + (tc.relief_activated ? "relief cracks" : "relief closed") + ", overshoot=" + fmt(tc.pallet_overshoot_mm, 2) +
              " mm, hose SF=" + fmt(tc.hose_working_sf, 2) + "x) | " + cfg.config_id + " @ " + fmt(dist, 1) + " m: ~" +
              fmt(splEst, 1) + " dBA (" + dayOk + "; " + nightOk + "; min louver " + fmt(haData.required_shroud_louver_area_m2, 3) +
              " m2; skin-inj up to " + fmt(haData.max_skin_injection_ratio, 1) + "x -> burst sleeve mandatory)";
          }
          haCaseSel.addEventListener("change", updateHydraulicsAcousticsPreview);
          haAcSel.addEventListener("change", updateHydraulicsAcousticsPreview);
          haDistSlider.addEventListener("input", updateHydraulicsAcousticsPreview);
          updateHydraulicsAcousticsPreview();

          // Section 13: AN-MPG-013A 3D 6-DOF Space Frame, Asymmetric Plan Torsion & Biaxial ASCE 7 / AISC H1
          root.appendChild(el("h3", { textContent: "13. AN-MPG-013A 3D 6-DOF Space Frame, Asymmetric Plan Torsion & Biaxial AISC H1" }));
          root.appendChild(makeTable(
            "AN-MPG-013A Open-Front 3D Space-Frame Trade Study (2D/3D Parity: " + fmt(sfData.parity_2d_drift_mm, 4) +
            " vs " + fmt(sfData.parity_3d_drift_mm, 4) + " mm; Residuals <= " + sfData.max_equilibrium_residual_n.toExponential(2) + " N)",
            ["3D Model (100% Open Front)", "DOFs / Steel", "Dmax/Davg (Ax)", "Twist", "Max X / Y Drift", "H/400", "Front/Rear IR", "Front M_res / Rear Uplift"],
            sfData.models.map(function (m) {
              return [
                m.config_label,
                { mono: true, text: String(m.free_dofs) + " / " + fmt(m.steel_mass_kg, 0) + " kg" },
                { mono: true, text: fmt(m.dmax_davg, 3) + " (" + fmt(m.ax_amp, 2) + ")" },
                { mono: true, text: fmt(m.twist_mrad, 3) + " mrad" },
                { mono: true, text: fmt(m.max_drift_x_mm, 2) + " / " + fmt(m.max_drift_y_mm, 2) + " mm" },
                { mono: true, text: m.meets_h400_both ? "PASS" : "FAIL (Y-SWAY)" },
                { mono: true, text: fmt(m.front_col_ir, 3) + " / " + fmt(m.rear_col_ir, 3) },
                { mono: true, text: fmt(m.front_base_m_knm, 2) + " kNm / " + fmt(m.rear_base_uplift_kn, 2) + " kN" }
              ];
            })
          ));

          // Interactive CLIENT_PREVIEW_UNREVIEWED 3D Bracing Topology Inspector
          var sfBox = el("div", { className: "slider-group" });
          sfBox.appendChild(el("p", { className: "mono", style: "margin: 0 0 0.45rem; font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-013A 3D Open-Front Bracing Topology & Baseplate Uplift Inspector" }));

          var sfHeightRow = el("div", { className: "slider-row" });
          sfHeightRow.appendChild(el("label", { "for": "mpg-sf-height", textContent: "Gantry Configuration" }));
          var sfHeightSel = el("select", { id: "mpg-sf-height", className: "mpg-select" });
          [
            { v: "2L3B", t: "2L x 3B Compact Gantry (HSS 180x9.5, H = 4.4 m)" },
            { v: "4L2B", t: "4L x 2B Vertical Tower (HSS 220x12.7, H = 8.4 m)" }
          ].forEach(function (optInfo, idx) {
            var opt = el("option", { value: optInfo.v, textContent: optInfo.t });
            if (idx === 1) { opt.setAttribute("selected", "selected"); }
            sfHeightSel.appendChild(opt);
          });
          sfHeightSel.value = "4L2B";
          sfHeightRow.appendChild(sfHeightSel);
          sfBox.appendChild(sfHeightRow);

          var sfTopoRow = el("div", { className: "slider-row" });
          sfTopoRow.appendChild(el("label", { "for": "mpg-sf-topo", textContent: "Open-Front Bracing Topology" }));
          var sfTopoSel = el("select", { id: "mpg-sf-topo", className: "mpg-select" });
          [
            { v: "REAR_ONLY_OPEN_ROOF", t: "Rear X-Bracing Only (Open Roof & Open Sides)" },
            { v: "REAR_PLUS_ROOF_DIAPHRAGM", t: "Rear + Overhead Roof Diaphragm (Open Sides)" },
            { v: "C_BOX_REAR_ROOF_AND_OUTER_SIDES", t: "3D C-Box: Rear + Roof + Outer Side Walls (100% Open Front)" }
          ].forEach(function (optInfo, idx) {
            var opt = el("option", { value: optInfo.v, textContent: optInfo.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            sfTopoSel.appendChild(opt);
          });
          sfTopoSel.value = "C_BOX_REAR_ROOF_AND_OUTER_SIDES";
          sfTopoRow.appendChild(sfTopoSel);
          sfBox.appendChild(sfTopoRow);

          var sfOut = el("p", { id: "mpg-sf-preview-out", className: "mono", "aria-live": "polite", textContent: "" });
          sfBox.appendChild(sfOut);
          root.appendChild(sfBox);

          var sfModelMap = {};
          sfData.models.forEach(function (m) { sfModelMap[m.config_id] = m; });

          function updateSpaceFramePreview() {
            var key = sfHeightSel.value + "_" + sfTopoSel.value;
            var m = sfModelMap[key] || sfData.models[0];
            var upliftNote = m.rear_base_uplift_kn > 0.0
              ? ("REAR CORNER ANCHOR UPLIFT = " + fmt(m.rear_base_uplift_kn, 2) + " kN (LC-MPG-008 tension check req)")
              : "Zero net anchor uplift";
            sfOut.textContent =
              "3D SPACE-FRAME CLIENT_PREVIEW_UNREVIEWED: " + m.config_id + " (100% open front, " + String(m.free_dofs) +
              " free DOFs): Dmax/Davg=" + fmt(m.dmax_davg, 3) + " (" + m.asce7_class + ", Ax=" + fmt(m.ax_amp, 2) +
              "), twist=" + fmt(m.twist_mrad, 3) + " mrad, Y-drift=" + fmt(m.max_drift_y_mm, 2) + " mm (H/" +
              fmt(m.drift_denom_y, 0) + ", " + (m.meets_h400_both ? "PASS H/400" : "FAIL H/400") +
              "), front AISC IR=" + fmt(m.front_col_ir, 3) + ", front base M_res=" + fmt(m.front_base_m_knm, 2) +
              " kNm | " + upliftNote;
          }
          sfHeightSel.addEventListener("change", updateSpaceFramePreview);
          sfTopoSel.addEventListener("change", updateSpaceFramePreview);
          updateSpaceFramePreview();
        }

        // Section 14 & 15: AN-MPG-014A Queueing/Spillback/Thermal-Dispatch & AN-MPG-015A Fire/Corrosion/Carbon
        if (dfc && dfc.dispatch_queue && dfc.fire_corrosion_carbon) {
          var dqData = dfc.dispatch_queue;
          var fccData = dfc.fire_corrosion_carbon;

          // Section 14: AN-MPG-014A Multi-Vehicle Stochastic Queueing, Street Spillback & 45 C Thermal Dispatch
          root.appendChild(el("h3", { textContent: "14. AN-MPG-014A Multi-Vehicle Queueing, Curbside Spillback & 45 C Thermal Dispatch" }));
          root.appendChild(makeTable(
            "AN-MPG-014A 45 C Summer Evening Valet Rush 4-Policy CRN Trade Study (M/G/1 Parity: Wq " +
            fmt(dqData.mg1_wq_sim_s, 1) + " vs " + fmt(dqData.mg1_wq_analytical_s, 1) + " s; L/lW=" + fmt(dqData.littles_law_ratio, 4) + ")",
            ["45 C Dispatch & Cooler Policy", "Cooler UA", "Max Oil", "Lockouts (30 Reps)", "Mean Pause", "Mean Wait", "p95 Wait", "K=1 / K=3 Spillback"],
            dqData.summer_policies.map(function (p) {
              return [
                p.label,
                { mono: true, text: fmt(p.cooler_ua_w_k, 1) + " W/K" },
                { mono: true, text: fmt(p.max_oil_c, 2) + " C" },
                { mono: true, text: String(p.lockouts) + (p.lockouts === 0 ? " (ZERO)" : " (TRIP)") },
                { mono: true, text: fmt(p.mean_cool_pause_s, 0) + " s" },
                { mono: true, text: fmt(p.mean_wait_s, 1) + " s" },
                { mono: true, text: fmt(p.p95_wait_s, 1) + " s" },
                { mono: true, text: fmt(p.spill_k1_pct, 1) + "% / " + fmt(p.spill_k3_pct, 1) + "%" }
              ];
            })
          ));

          // Accessible CLIENT_PREVIEW_UNREVIEWED Rush-Hour Queue, Apron & 45 C Cooler Explorer
          var dqFieldset = el("fieldset", { className: "slider-group" });
          dqFieldset.appendChild(el("legend", { className: "mono", style: "font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-014A Arrival Rate, Curbside Apron & 45 C Cooler Explorer" }));

          var dqRateRow = el("div", { className: "slider-row" });
          dqRateRow.appendChild(el("label", { "for": "mpg-dq-rate", textContent: "2L x 3B Arrival Rate (veh/hr)" }));
          var dqRateSel = el("select", { id: "mpg-dq-rate", className: "mpg-select" });
          dqData.sweep_2l.forEach(function (pt, idx) {
            var opt = el("option", {
              value: String(idx),
              textContent: fmt(pt.rate_vph, 0) + " veh/hr (rho=" + fmt(pt.rho, 2) + ", p95=" + fmt(pt.p95_wait_s, 0) + " s)"
            });
            if (idx === 3) { opt.setAttribute("selected", "selected"); }
            dqRateSel.appendChild(opt);
          });
          dqRateSel.value = "3";
          dqRateRow.appendChild(dqRateSel);
          dqFieldset.appendChild(dqRateRow);

          var dqApronRow = el("div", { className: "slider-row" });
          dqApronRow.appendChild(el("label", { "for": "mpg-dq-apron", textContent: "Curbside Driveway Apron Depth (K slots)" }));
          var dqApronSel = el("select", { id: "mpg-dq-apron", className: "mpg-select" });
          [
            { v: "1", t: "K = 1 car driveway apron (tight urban curb)" },
            { v: "2", t: "K = 2 car driveway apron (moderate setback)" },
            { v: "3", t: "K = 3 car driveway apron (deep staging lane)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            dqApronSel.appendChild(opt);
          });
          dqApronSel.value = "3";
          dqApronRow.appendChild(dqApronSel);
          dqFieldset.appendChild(dqApronRow);

          var dqPolRow = el("div", { className: "slider-row" });
          dqPolRow.appendChild(el("label", { "for": "mpg-dq-policy", textContent: "45 C Summer Valet Dispatch & Cooler Policy" }));
          var dqPolSel = el("select", { id: "mpg-dq-policy", className: "mpg-select" });
          dqData.summer_policies.forEach(function (p, idx) {
            var opt = el("option", { value: String(idx), textContent: p.label });
            if (idx === 3) { opt.setAttribute("selected", "selected"); }
            dqPolSel.appendChild(opt);
          });
          dqPolSel.value = "3";
          dqPolRow.appendChild(dqPolSel);
          dqFieldset.appendChild(dqPolRow);

          var dqOut = el("p", { id: "mpg-dq-preview-out", className: "mono", role: "status", "aria-live": "polite", textContent: "" });
          dqFieldset.appendChild(dqOut);
          root.appendChild(dqFieldset);

          function updateDispatchQueuePreview() {
            var pt = dqData.sweep_2l[Number(dqRateSel.value)] || dqData.sweep_2l[0];
            var kDepth = dqApronSel.value;
            var spillVal = kDepth === "1" ? pt.spill_k1_pct : (kDepth === "2" ? pt.spill_k2_pct : pt.spill_k3_pct);
            var pol = dqData.summer_policies[Number(dqPolSel.value)] || dqData.summer_policies[0];
            var slaStr = pt.meets_180 ? "PASS 180s & 300s SLA" : (pt.meets_300 ? "PASS 300s SLA (exceeds 180s)" : "FAIL 300s SLA");
            var spillStr = spillVal <= 5.0 ? "PASS <=5% street spillback" : "EXCEEDS 5% street spillback";
            dqOut.textContent =
              "QUEUE CLIENT_PREVIEW_UNREVIEWED: 2L @ " + fmt(pt.rate_vph, 0) + " veh/hr -> p50=" + fmt(pt.p50_wait_s, 1) +
              " s, p95=" + fmt(pt.p95_wait_s, 1) + " s (" + slaStr + "), K=" + kDepth + " spillback=" + fmt(spillVal, 2) +
              "% (" + spillStr + ") | 45 C Policy [" + pol.policy_id + "]: maxOil=" + fmt(pol.max_oil_c, 2) +
              " C, lockouts=" + String(pol.lockouts) + ", p95=" + fmt(pol.p95_wait_s, 1) + " s (vs Passive FIFO " +
              fmt(dqData.summer_passive_fifo_p95_s, 1) + " s; 4L Tower sustainable @ 300s=" + fmt(dqData.four_level_rate_p95_300_vph, 0) + " veh/hr)";
          }
          dqRateSel.addEventListener("change", updateDispatchQueuePreview);
          dqApronSel.addEventListener("change", updateDispatchQueuePreview);
          dqPolSel.addEventListener("change", updateDispatchQueuePreview);
          updateDispatchQueuePreview();

          // Section 15: AN-MPG-015A Structural Fire Resistance, 20-Yr Road-Salt Corrosion & Embodied Carbon
          root.appendChild(el("h3", { textContent: "15. AN-MPG-015A Structural Fire Resistance (EN 1993-1-2), ISO 9223 Corrosion & Embodied Carbon" }));
          root.appendChild(makeTable(
            "AN-MPG-015A 20-Year ISO 9223 Atmospheric/Road-Salt Corrosion & ISO 1461 85 um HDG Zinc Life (RK4 err <= " +
            fccData.rk4_max_error_k.toExponential(1) + " K)",
            ["ISO 9223 Class", "Bare 20-Yr Gen / 2x Splash", "2L HSS 180 Wall / Cap Loss", "4L HSS 220 Wall Loss", "240 um Epoxy Repaints", "85 um HDG Zinc Life", "Duplex Required?"],
            fccData.corrosion_classes.map(function (c) {
              return [
                c.label,
                { mono: true, text: fmt(c.bare_gen_mm, 3) + " / " + fmt(c.bare_splash_mm, 3) + " mm" },
                { mono: true, text: fmt(c.col2_wall_loss_pct, 2) + "% / " + fmt(c.col2_cap_loss_pct, 2) + "%" },
                { mono: true, text: fmt(c.col4_wall_loss_pct, 2) + "%" },
                { mono: true, text: String(c.epoxy_repaints) },
                { mono: true, text: fmt(c.hdg_85um_yr, 2) + " yr" },
                { mono: true, text: c.duplex_required ? "YES (HDG + Epoxy)" : "NO (HDG >= 20 yr)" }
              ];
            })
          ));

          // Accessible CLIENT_PREVIEW_UNREVIEWED Fire, Corrosion & Embodied Carbon Inspector
          var fccFieldset = el("fieldset", { className: "slider-group" });
          fccFieldset.appendChild(el("legend", { className: "mono", style: "font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-015A Fire Protection, Corrosion & Embodied-Carbon Explorer" }));

          var fccMemRow = el("div", { className: "slider-row" });
          fccMemRow.appendChild(el("label", { "for": "mpg-fcc-member", textContent: "Structural Member" }));
          var fccMemSel = el("select", { id: "mpg-fcc-member", className: "mpg-select" });
          [
            { v: "PALLET_DECK_STRINGER", t: "Upper Pallet Deck Stringer (6 mm, A/V=167 m^-1)" },
            { v: "COLUMN_4L_HSS220", t: "4L x 2B Column HSS 220x12.7 (A/V=84 m^-1)" },
            { v: "COLUMN_2L_HSS180", t: "2L x 3B Column HSS 180x9.5 (A/V=111 m^-1)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 1) { opt.setAttribute("selected", "selected"); }
            fccMemSel.appendChild(opt);
          });
          fccMemSel.value = "COLUMN_4L_HSS220";
          fccMemRow.appendChild(fccMemSel);
          fccFieldset.appendChild(fccMemRow);

          var fccFireRow = el("div", { className: "slider-row" });
          fccFireRow.appendChild(el("label", { "for": "mpg-fcc-fire", textContent: "Fire Exposure Curve" }));
          var fccFireSel = el("select", { id: "mpg-fcc-fire", className: "mpg-select" });
          [
            { v: "ISO_834_STANDARD", t: "ISO 834 Standard Cellulosic Fire" },
            { v: "ICE_CAR_LOCALIZED_4p5MW", t: "Localized ICE Passenger-Car Fire (4.5 MW)" },
            { v: "EV_THERMAL_RUNAWAY_8p0MW", t: "EV Lithium-Ion Thermal Runaway (8.0 MW Jet Spike)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            fccFireSel.appendChild(opt);
          });
          fccFireSel.value = "EV_THERMAL_RUNAWAY_8p0MW";
          fccFireRow.appendChild(fccFireSel);
          fccFieldset.appendChild(fccFireRow);

          var fccProtRow = el("div", { className: "slider-row" });
          fccProtRow.appendChild(el("label", { "for": "mpg-fcc-prot", textContent: "Passive Fire Protection Tier" }));
          var fccProtSel = el("select", { id: "mpg-fcc-prot", className: "mpg-select" });
          [
            { v: "BARE_UNPROTECTED", t: "Unprotected Bare Steel" },
            { v: "INTUMESCENT_1p5MM", t: "1.5 mm Intumescent Coating" },
            { v: "CALCIUM_SILICATE_25MM", t: "25 mm Calcium-Silicate Board (R60+)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            fccProtSel.appendChild(opt);
          });
          fccProtSel.value = "CALCIUM_SILICATE_25MM";
          fccProtRow.appendChild(fccProtSel);
          fccFieldset.appendChild(fccProtRow);

          var fccCorrRow = el("div", { className: "slider-row" });
          fccCorrRow.appendChild(el("label", { "for": "mpg-fcc-corr", textContent: "Site ISO 9223 Corrosion & Steel Sourcing" }));
          var fccCorrSel = el("select", { id: "mpg-fcc-corr", className: "mpg-select" });
          [
            { v: "C2|EAF", t: "ISO C2 (Indoor/Rural) + EAF Recycled Steel" },
            { v: "C4|EAF", t: "ISO C4 (Road-Salt Splash) + EAF Recycled Steel" },
            { v: "C5|EAF", t: "ISO C5 (Heavy Brine/Marine) + EAF Recycled Steel" },
            { v: "C5|BOF", t: "ISO C5 (Heavy Brine/Marine) + BOF Primary Steel" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            fccCorrSel.appendChild(opt);
          });
          fccCorrSel.value = "C5|EAF";
          fccCorrRow.appendChild(fccCorrSel);
          fccFieldset.appendChild(fccCorrRow);

          var fccOut = el("p", { id: "mpg-fcc-preview-out", className: "mono", role: "status", "aria-live": "polite", textContent: "" });
          fccFieldset.appendChild(fccOut);
          root.appendChild(fccFieldset);

          var fireLookup = {};
          fccData.fire_matrix.forEach(function (r) {
            fireLookup[r.member_id + "|" + r.fire_id + "|" + r.protection_id] = r;
          });
          var corrLookup = {};
          fccData.corrosion_classes.forEach(function (c) { corrLookup[c.class_id] = c; });

          function updateFireCorrosionCarbonPreview() {
            var fk = fccMemSel.value + "|" + fccFireSel.value + "|" + fccProtSel.value;
            var frRow = fireLookup[fk] || fccData.fire_matrix[0];
            var csParts = fccCorrSel.value.split("|");
            var cRow = corrLookup[csParts[0]] || fccData.corrosion_classes[3];
            var isEaf = csParts[1] === "EAF";
            var cfg = fccMemSel.value === "COLUMN_4L_HSS220" ? fccData.carbon_configs[1] : fccData.carbon_configs[0];
            var co2Val = isEaf ? cfg.eaf_co2_per_stall_kg : cfg.bof_co2_per_stall_kg;
            var savPct = isEaf ? cfg.eaf_savings_vs_rc_pct : cfg.bof_savings_vs_rc_pct;
            var failStr = frRow.time_fail_min === null
              ? ("no collapse (550C @ " + (frRow.time_550c_min === null ? ">90m" : fmt(frRow.time_550c_min, 1) + "m") + ")")
              : ("collapse @ " + fmt(frRow.time_fail_min, 1) + " min");
            var ratingStr = frRow.r60_pass ? "PASS R60+" : (frRow.r30_pass ? "PASS R30 / FAIL R60" : "FAIL R30");
            fccOut.textContent =
              "FIRE/CORROSION/CARBON CLIENT_PREVIEW_UNREVIEWED: " + frRow.member_id + " / " + frRow.fire_id + " / " +
              frRow.protection_id + " -> peak=" + fmt(frRow.peak_temp_c, 1) + " C, " + failStr + " (" + ratingStr +
              ") | " + cRow.class_id + " 85 um HDG=" + fmt(cRow.hdg_85um_yr, 1) + " yr (" +
              (cRow.duplex_required ? "DUPLEX HDG+EPOXY REQ" : "PASS 20 yr") + ") | " + cfg.label + " " +
              csParts[1] + "=" + fmt(co2Val, 0) + " kg CO2e/stall (-" + fmt(savPct, 1) + "% vs " +
              fmt(fccData.rc_deck_co2_per_stall_kg, 0) + " RC deck, " + fmt(cfg.land_density_gain, 2) + "x surface land)";
          }
          fccMemSel.addEventListener("change", updateFireCorrosionCarbonPreview);
          fccFireSel.addEventListener("change", updateFireCorrosionCarbonPreview);
          fccProtSel.addEventListener("change", updateFireCorrosionCarbonPreview);
          fccCorrSel.addEventListener("change", updateFireCorrosionCarbonPreview);
          updateFireCorrosionCarbonPreview();
        }

        // Section 16 & 17: AN-MPG-016A Vehicle Ergonomics/Swept-Path/Ramp/Chock & AN-MPG-017A Blackout/LFP/PV/EVSE
        if (epe && epe.vehicle_ergonomics && epe.power_blackout_ev) {
          var veData = epe.vehicle_ergonomics;
          var pbeData = epe.power_blackout_ev;

          // Section 16: AN-MPG-016A Vehicle Portal Pinch, Door Egress, Ackermann Swept Path, Ramp Breakover & Chock Climb
          root.appendChild(el("h3", { textContent: "16. AN-MPG-016A Vehicle Portal Pinch, Ackermann Swept Path, EV Ramp Breakover & Chock Climb" }));
          root.appendChild(makeTable(
            "AN-MPG-016A Vehicle Archetypes & Baseline 2.6 m Portal / 90 mm Chock Climb Screen (Ramp err <= " +
            veData.ramp_max_error_m.toExponential(1) + " m; Ackermann err <= " + veData.ackermann_max_error_m.toExponential(1) + " m)",
            ["Vehicle Archetype", "L x Body / Mirror x H (m)", "Wheelbase / GC", "2.6 m Left Mirror", "Bay 0 Door Fwd / Rev", "2.6 m Fwd / Rev Aisle", "90 mm Chock Climb"],
            veData.vehicles.map(function (v) {
              var pm = veData.portal_matrix.filter(function (r) {
                return r.portal_id === "BASELINE_2600_BARE_2L_FRONT_CYL" && r.vehicle_id === v.vehicle_id;
              })[0];
              var cm = veData.chock_matrix.filter(function (r) {
                return r.vehicle_id === v.vehicle_id && r.speed_mps === 1.2;
              })[0];
              return [
                v.label,
                { mono: true, text: fmt(v.length_m, 2) + " x " + fmt(v.body_width_m, 2) + "/" + fmt(v.mirror_width_m, 2) + " x " + fmt(v.height_m, 2) },
                { mono: true, text: fmt(v.wheelbase_m, 2) + " m / " + fmt(v.ground_clearance_m * 1000, 0) + " mm" },
                { mono: true, text: fmt(pm.left_unfolded_mm, 1) + " mm" + (pm.clears_unfolded ? " (OK)" : " (PINCH)") },
                { mono: true, text: fmt(pm.bay0_fwd_door_gap_mm, 0) + " / " + fmt(pm.bay0_rev_door_gap_mm, 0) + " mm" },
                { mono: true, text: fmt(pm.fwd_aisle_m, 2) + " / " + fmt(pm.rev_aisle_m, 2) + " m" },
                { mono: true, text: fmt(cm.climb_threshold_mps, 2) + " m/s (" + fmt(cm.climb_threshold_kph, 2) + " km/h)" }
              ];
            })
          ));

          var veFieldset = el("fieldset", { className: "slider-group" });
          veFieldset.appendChild(el("legend", { className: "mono", style: "font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-016A Portal, Swept-Path, EV Ramp & Chock-Climb Explorer" }));

          var veVehRow = el("div", { className: "slider-row" });
          veVehRow.appendChild(el("label", { "for": "mpg-ve-vehicle", textContent: "Vehicle Archetype" }));
          var veVehSel = el("select", { id: "mpg-ve-vehicle", className: "mpg-select" });
          veData.vehicles.forEach(function (v, idx) {
            var opt = el("option", { value: v.vehicle_id, textContent: v.label + " (" + fmt(v.mass_kg, 0) + " kg)" });
            if (idx === 3) { opt.setAttribute("selected", "selected"); }
            veVehSel.appendChild(opt);
          });
          veVehSel.value = "MAX_ENVELOPE_SUV";
          veVehRow.appendChild(veVehSel);
          veFieldset.appendChild(veVehRow);

          var vePortalRow = el("div", { className: "slider-row" });
          vePortalRow.appendChild(el("label", { "for": "mpg-ve-portal", textContent: "Portal Pitch & Hydraulic Cylinder Layout" }));
          var vePortalSel = el("select", { id: "mpg-ve-portal", className: "mpg-select" });
          [
            { v: "BASELINE_2600_BARE_2L_FRONT_CYL", t: "Baseline 2,600 mm Pitch - Bare 2L Front Cylinder" },
            { v: "FIRECLAD_2600_4L_FRONT_CYL", t: "Fire-Clad 2,600 mm Pitch - 4L Front Cylinder" },
            { v: "MITIGATED_2800_REAR_CYL_FIRECLAD", t: "Mitigated 2,800 mm Pitch - Rear Cylinder + Fire-Clad" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            vePortalSel.appendChild(opt);
          });
          vePortalSel.value = "BASELINE_2600_BARE_2L_FRONT_CYL";
          vePortalRow.appendChild(vePortalSel);
          veFieldset.appendChild(vePortalRow);

          var veRampRow = el("div", { className: "slider-row" });
          veRampRow.appendChild(el("label", { "for": "mpg-ve-ramp", textContent: "180 mm Lower-Pallet Entry Ramp Profile" }));
          var veRampSel = el("select", { id: "mpg-ve-ramp", className: "mpg-select" });
          [
            { v: "STUB_RAMP_0p60M", t: "0.60 m Stub Ramp (30.0% grade)" },
            { v: "SHORT_RAMP_1p00M", t: "1.00 m Short Ramp (18.0% grade)" },
            { v: "STANDARD_RAMP_1p50M", t: "1.50 m Standard Ramp (12.0% grade)" },
            { v: "DUAL_TRANSITION_RAMP_2p00M", t: "2.00 m Dual-Transition Ramp (12.0% max)" },
            { v: "RECESSED_SLAB_PIT_180MM", t: "180 mm Recessed Slab Pit (0% flush)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            veRampSel.appendChild(opt);
          });
          veRampSel.value = "STANDARD_RAMP_1p50M";
          veRampRow.appendChild(veRampSel);
          veFieldset.appendChild(veRampRow);

          var veSpeedRow = el("div", { className: "slider-row" });
          veSpeedRow.appendChild(el("label", { "for": "mpg-ve-speed", textContent: "Wheel-Chock Impact / Pedal-Error Speed" }));
          var veSpeedSel = el("select", { id: "mpg-ve-speed", className: "mpg-select" });
          [
            { v: "0.8", t: "0.80 m/s (2.88 km/h - gentle stall creep)" },
            { v: "1.2", t: "1.20 m/s (4.32 km/h - firm curb tap)" },
            { v: "2.5", t: "2.50 m/s (9.00 km/h - brisk entry mistake)" },
            { v: "4.0", t: "4.00 m/s (14.40 km/h - pedal-misapplication surge)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 3) { opt.setAttribute("selected", "selected"); }
            veSpeedSel.appendChild(opt);
          });
          veSpeedSel.value = "4.0";
          veSpeedRow.appendChild(veSpeedSel);
          veFieldset.appendChild(veSpeedRow);

          var veOut = el("p", { id: "mpg-ve-preview-out", className: "mono", role: "status", "aria-live": "polite", textContent: "" });
          veFieldset.appendChild(veOut);
          root.appendChild(veFieldset);

          var portalLookup = {};
          veData.portal_matrix.forEach(function (r) { portalLookup[r.portal_id + "|" + r.vehicle_id] = r; });
          var rampLookup = {};
          veData.ramp_matrix.forEach(function (r) { rampLookup[r.ramp_id + "|" + r.vehicle_id] = r; });
          var chockLookup = {};
          veData.chock_matrix.forEach(function (r) { chockLookup[r.vehicle_id + "|" + Number(r.speed_mps).toFixed(1)] = r; });

          function updateVehicleErgonomicsPreview() {
            var vid = veVehSel.value;
            var pm = portalLookup[vePortalSel.value + "|" + vid] || veData.portal_matrix[0];
            var rm = rampLookup[veRampSel.value + "|" + vid] || veData.ramp_matrix[0];
            var cm = chockLookup[vid + "|" + Number(veSpeedSel.value).toFixed(1)] || veData.chock_matrix[0];
            var mirrorStr = pm.clears_unfolded ? "CLEAR" : "MIRROR PINCH";
            var rampStr = rm.ev_battery_puncture_risk
              ? "EV BATTERY SCRAPE RISK"
              : ((rm.front_clears && rm.underbody_clears) ? "PASS" : "SCRAPE");
            var chockStr = cm.climbs_chock
              ? ("CLIMBS CHOCK (residual=" + fmt(cm.residual_energy_kj, 2) + " kJ -> rear bumper " + fmt(cm.rear_bumper_force_kn, 1) + " kN / " + fmt(cm.rear_bumper_decel_g, 2) + " g)")
              : ("ARRESTED (F=" + fmt(cm.impact_force_kn, 1) + " kN, M12 SF=" + fmt(cm.m12_sf, 2) + "x)");
            veOut.textContent =
              "ERGONOMICS CLIENT_PREVIEW_UNREVIEWED: " + vid + " @ " + pm.portal_id + " (clear=" + fmt(pm.clear_portal_mm, 0) +
              " mm) -> L-mirror=" + fmt(pm.left_unfolded_mm, 1) + " mm (" + mirrorStr + "), Bay0 door Fwd/Rev=" +
              fmt(pm.bay0_fwd_door_gap_mm, 0) + "/" + fmt(pm.bay0_rev_door_gap_mm, 0) + " mm, Aisle Fwd/Rev=" +
              fmt(pm.fwd_aisle_m, 2) + "/" + fmt(pm.rev_aisle_m, 2) + " m (-" + fmt(pm.rev_aisle_saving_m, 2) +
              " m) | Ramp " + rm.ramp_id + ": front=" + fmt(rm.front_clearance_mm, 1) + " mm, underbody=" +
              fmt(rm.underbody_clearance_mm, 1) + " mm (" + rampStr + ") | Chock @ " + fmt(cm.speed_mps, 1) +
              " m/s (climb=" + fmt(cm.climb_threshold_mps, 2) + " m/s): " + chockStr;
          }
          veVehSel.addEventListener("change", updateVehicleErgonomicsPreview);
          vePortalSel.addEventListener("change", updateVehicleErgonomicsPreview);
          veRampSel.addEventListener("change", updateVehicleErgonomicsPreview);
          veSpeedSel.addEventListener("change", updateVehicleErgonomicsPreview);
          updateVehicleErgonomicsPreview();

          // Section 17: AN-MPG-017A Grid-Blackout Evacuation, Shared 96 V LFP Peak-Shaving, Rooftop PV & Moving-Pallet EV Charging
          root.appendChild(el("h3", { textContent: "17. AN-MPG-017A Grid-Blackout Evacuation, Shared 96 V LFP Peak-Shaving, Rooftop PV & EV Charging" }));
          root.appendChild(makeTable(
            "AN-MPG-017A Feeder Voltage Drop & Shared OCE-CTL-01 96 V / 30 kWh LFP BESS Peak-Shaving (LFP quad err <= " +
            pbeData.lfp_max_power_residual_w.toExponential(1) + " W; PV=" + fmt(pbeData.rooftop_pv_kwp, 1) + " kWp, sleep savings=" +
            fmt(pbeData.sleep_mode_savings_pct, 1) + "%)",
            ["Feeder / BESS Topology", "Supply", "Peak / Steady Current", "Voltage Drop", "<=5% Drop?", "Fits 16 A Residential?"],
            pbeData.feeder_scenarios.map(function (f) {
              return [
                f.label,
                { mono: true, text: fmt(f.voltage_v, 0) + " V " + String(f.phases) + "-ph" },
                { mono: true, text: fmt(f.peak_current_a, 1) + " / " + fmt(f.steady_current_a, 1) + " A" },
                { mono: true, text: fmt(f.voltage_drop_pct, 2) + "%" },
                { mono: true, text: f.within_5pct ? "PASS" : "FAIL (>5%)" },
                { mono: true, text: f.fits_16a ? "YES (16 A OK)" : "NO" }
              ];
            })
          ));

          var pbeFieldset = el("fieldset", { className: "slider-group" });
          pbeFieldset.appendChild(el("legend", { className: "mono", style: "font-weight: bold;", textContent: "CLIENT_PREVIEW_UNREVIEWED: Interactive AN-MPG-017A Blackout, LFP Feeder, Rooftop PV & EVSE Explorer" }));

          var pbeCfgRow = el("div", { className: "slider-row" });
          pbeCfgRow.appendChild(el("label", { "for": "mpg-pbe-config", textContent: "Garage Architecture (Blackout BFS)" }));
          var pbeCfgSel = el("select", { id: "mpg-pbe-config", className: "mpg-select" });
          [
            { v: "TWO_LEVEL_3B_HYDRAULIC", t: "2L x 3B Hydraulic (5 cars, 7 BFS moves, 0.0465 kWh DC)" },
            { v: "FOUR_LEVEL_2B_ALL_CHAIN", t: "4L x 2B All-Chain Tower (7 cars, 36 BFS moves, 0.2058 kWh DC)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            pbeCfgSel.appendChild(opt);
          });
          pbeCfgSel.value = "TWO_LEVEL_3B_HYDRAULIC";
          pbeCfgRow.appendChild(pbeCfgSel);
          pbeFieldset.appendChild(pbeCfgRow);

          var pbeBkRow = el("div", { className: "slider-row" });
          pbeBkRow.appendChild(el("label", { "for": "mpg-pbe-backup", textContent: "Grid-Blackout Rescue Tier" }));
          var pbeBkSel = el("select", { id: "mpg-pbe-backup", className: "mpg-select" });
          [
            { v: "MANUAL_GRAVITY_BYPASS_ONLY", t: "Manual Gravity-Bypass Only (0 kWh - strands upper cars)" },
            { v: "SMALL_2KWH_UPS_EVAC_ONLY", t: "Compact 2.0 kWh / 6 kW UPS (100% single-bay rescue)" },
            { v: "SHARED_OCE_CTL01_LFP_30KWH_BESS", t: "Shared OCE-CTL-01 96 V / 30 kWh LFP Pack (PART-BAT-LFP-PACK)" }
          ].forEach(function (o, idx) {
            var opt = el("option", { value: o.v, textContent: o.t });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            pbeBkSel.appendChild(opt);
          });
          pbeBkSel.value = "SHARED_OCE_CTL01_LFP_30KWH_BESS";
          pbeBkRow.appendChild(pbeBkSel);
          pbeFieldset.appendChild(pbeBkRow);

          var pbeFeedRow = el("div", { className: "slider-row" });
          pbeFeedRow.appendChild(el("label", { "for": "mpg-pbe-feeder", textContent: "Site Utility Feeder & Peak-Shaving Mode" }));
          var pbeFeedSel = el("select", { id: "mpg-pbe-feeder", className: "mpg-select" });
          pbeData.feeder_scenarios.forEach(function (f, idx) {
            var opt = el("option", { value: f.scenario_id, textContent: f.label });
            if (idx === 3) { opt.setAttribute("selected", "selected"); }
            pbeFeedSel.appendChild(opt);
          });
          pbeFeedSel.value = "RESIDENTIAL_230V_1PH_16A_WITH_LFP_BESS";
          pbeFeedRow.appendChild(pbeFeedSel);
          pbeFieldset.appendChild(pbeFeedRow);

          var pbeClimRow = el("div", { className: "slider-row" });
          pbeClimRow.appendChild(el("label", { "for": "mpg-pbe-climate", textContent: "Rooftop 7.20 kWp PV Solar Climate" }));
          var pbeClimSel = el("select", { id: "mpg-pbe-climate", className: "mpg-select" });
          pbeData.pv_climates.forEach(function (c, idx) {
            var opt = el("option", { value: c.climate_id, textContent: c.label + " (" + fmt(c.psh_h_day, 1) + " PSH/day)" });
            if (idx === 1) { opt.setAttribute("selected", "selected"); }
            pbeClimSel.appendChild(opt);
          });
          pbeClimSel.value = "TEMPERATE_4p5_PSH";
          pbeClimRow.appendChild(pbeClimSel);
          pbeFieldset.appendChild(pbeClimRow);

          var pbeEvseRow = el("div", { className: "slider-row" });
          pbeEvseRow.appendChild(el("label", { "for": "mpg-pbe-evse", textContent: "5-Stall Moving-Pallet EVSE Load Case" }));
          var pbeEvseSel = el("select", { id: "mpg-pbe-evse", className: "mpg-select" });
          pbeData.evse_cases.forEach(function (c, idx) {
            var opt = el("option", { value: c.case_id, textContent: c.label });
            if (idx === 2) { opt.setAttribute("selected", "selected"); }
            pbeEvseSel.appendChild(opt);
          });
          pbeEvseSel.value = "DYNAMIC_IEC61851_ON_400V_32A";
          pbeEvseRow.appendChild(pbeEvseSel);
          pbeFieldset.appendChild(pbeEvseRow);

          var pbeOut = el("p", { id: "mpg-pbe-preview-out", className: "mono", role: "status", "aria-live": "polite", textContent: "" });
          pbeFieldset.appendChild(pbeOut);
          root.appendChild(pbeFieldset);

          var evacLookup = {};
          pbeData.evac_tiers.forEach(function (r) { evacLookup[r.config_id + "|" + r.backup_tier_id] = r; });
          var feederLookup = {};
          pbeData.feeder_scenarios.forEach(function (f) { feederLookup[f.scenario_id] = f; });
          var climLookup = {};
          pbeData.pv_climates.forEach(function (c) { climLookup[c.climate_id] = c; });
          var evseLookup = {};
          pbeData.evse_cases.forEach(function (c) { evseLookup[c.case_id] = c; });

          function updatePowerBlackoutEvPreview() {
            var ev = evacLookup[pbeCfgSel.value + "|" + pbeBkSel.value] || pbeData.evac_tiers[0];
            var fd = feederLookup[pbeFeedSel.value] || pbeData.feeder_scenarios[0];
            var cl = climLookup[pbeClimSel.value] || pbeData.pv_climates[1];
            var ec = evseLookup[pbeEvseSel.value] || pbeData.evse_cases[2];
            var evacStr = ev.evacuates_100pct
              ? (String(ev.rescued) + "/" + String(ev.capacity_vehicles) + " rescued (" + String(ev.full_evacs) + "x full evacs, " + fmt(ev.standby_sleep_h, 0) + " h sleep)")
              : (String(ev.rescued) + "/" + String(ev.capacity_vehicles) + " rescued - " + String(ev.trapped) + " TRAPPED");
            pbeOut.textContent =
              "POWER/EV CLIENT_PREVIEW_UNREVIEWED: " + ev.config_id + " (" + String(ev.bfs_moves) + " BFS moves, " +
              fmt(ev.evac_dc_kwh, 4) + " kWh DC) [" + ev.backup_tier_id + "] -> " + evacStr +
              " | Feeder " + fd.scenario_id + ": drop=" + fmt(fd.voltage_drop_pct, 2) + "% (" +
              (fd.within_5pct ? "PASS <=5%" : "FAIL >5%") + ") | PV " + cl.climate_id + ": yield=" +
              fmt(cl.daily_pv_kwh, 1) + " kWh/d, sleep EV surplus=" + fmt(cl.ev_surplus_sleep_kwh, 1) +
              " kWh/d (" + fmt(cl.daily_ev_range_sleep_km, 0) + " km/d) | EVSE " + ec.case_id + ": util=" +
              fmt(ec.utilization_pct, 1) + "% (" + (ec.within_rating ? "PASS" : "OVERLOAD") + ", " +
              fmt(ec.overnight_kwh, 1) + " kWh/stall = " + fmt(ec.overnight_range_km, 0) + " km)";
          }
          pbeCfgSel.addEventListener("change", updatePowerBlackoutEvPreview);
          pbeBkSel.addEventListener("change", updatePowerBlackoutEvPreview);
          pbeFeedSel.addEventListener("change", updatePowerBlackoutEvPreview);
          pbeClimSel.addEventListener("change", updatePowerBlackoutEvPreview);
          pbeEvseSel.addEventListener("change", updatePowerBlackoutEvPreview);
          updatePowerBlackoutEvPreview();
        }

        if (iv2) {
          var iv2Sum = iv2.summary;
          root.appendChild(el("h3", { textContent: "18. Interlock v2 Dual-Channel HIL Trace Replayer & Model Check (AN-MPG-018A)" }));
          var iv2Badges = el("p", { className: "mono" }, [
            el("span", { className: "badge badge-warn", textContent: iv2.status }),
            el("span", { textContent: " " }),
            el("span", { className: "badge badge-warn", textContent: iv2.certification_status }),
            el("span", { textContent: " " }),
            el("span", { className: "badge", textContent: "v2 setpoints " + iv2.v2_setpoint_status }),
            el("span", { textContent: " " }),
            el("span", {
              className: "badge badge-preview",
              textContent:
                String(iv2Sum.total_invariants_passed) + "/" + String(iv2Sum.total_invariants_count) +
                " invariants - " + String(iv2Sum.total_transitions_checked) + " transitions - " +
                String(iv2Sum.total_counterexamples_found) + " counterexamples - " +
                String(iv2Sum.hil_scenarios_passed) + "/" + String(iv2Sum.hil_scenarios_total) + " HIL"
            })
          ]);
          root.appendChild(iv2Badges);

          root.appendChild(makeTable(
            "AN-MPG-018A Upstream Threshold Sync (" + String(iv2Sum.upstream_parameters_verified) +
            " live parameters verified; v2 setpoints " + iv2.v2_setpoint_status + ")",
            ["Parameter", "v2 Constant", "Upstream Value", "Upstream Source", "Match"],
            iv2.threshold_checks.map(function (tc) {
              return [
                { mono: true, text: tc.parameter },
                { mono: true, text: fmt(tc.v2_constant, 3) },
                { mono: true, text: fmt(tc.upstream_value, 3) },
                tc.upstream_source,
                { mono: true, text: tc.matched ? "MATCH" : "DRIFT" }
              ];
            })
          ));

          root.appendChild(makeTable(
            "AN-MPG-018A Formal Model-Check Invariants (" + String(iv2Sum.total_invariants_passed) + "/" +
            String(iv2Sum.total_invariants_count) + " passed, " + String(iv2Sum.total_transitions_checked) +
            " transitions, " + String(iv2Sum.total_counterexamples_found) + " counterexamples)",
            ["ID", "Gen", "Title", "Transitions", "CE", "Pass"],
            iv2.invariants.map(function (inv) {
              return [
                { mono: true, text: inv.invariant_id },
                { mono: true, text: inv.generation },
                inv.title,
                { mono: true, text: String(inv.transitions_checked) },
                { mono: true, text: String(inv.counterexamples_count) },
                { mono: true, text: inv.passed ? "PASS" : "FAIL" }
              ];
            })
          ));

          var iv2Fieldset = el("fieldset", { className: "slider-group" });
          iv2Fieldset.appendChild(el("legend", {
            className: "mono",
            style: "font-weight: bold;",
            textContent: "CLIENT_PREVIEW_UNREVIEWED: Committed AN-MPG-018A HIL Scenario Trace Replayer (read-only playback; not a live supervisor)"
          }));

          var iv2ScRow = el("div", { className: "slider-row" });
          iv2ScRow.appendChild(el("label", { "for": "mpg-iv2-scenario", textContent: "HIL Fault-Injection Scenario (13 committed traces)" }));
          var iv2ScSel = el("select", { id: "mpg-iv2-scenario", className: "mpg-select" });
          iv2.hil_scenarios.forEach(function (sc, idx) {
            var opt = el("option", { value: sc.scenario_id, textContent: sc.scenario_id + " - " + sc.title });
            if (idx === 0) { opt.setAttribute("selected", "selected"); }
            iv2ScSel.appendChild(opt);
          });
          iv2ScSel.value = iv2.hil_scenarios[0].scenario_id;
          iv2ScRow.appendChild(iv2ScSel);
          iv2Fieldset.appendChild(iv2ScRow);

          var iv2StepRow = el("div", { className: "slider-row" });
          iv2StepRow.appendChild(el("label", { "for": "mpg-iv2-step", textContent: "Trace Step Index" }));
          var initLastStep = Math.max(0, iv2.hil_scenarios[0].steps_count - 1);
          var iv2StepSlider = el("input", {
            type: "range",
            id: "mpg-iv2-step",
            min: "0",
            max: String(initLastStep),
            step: "1",
            value: String(initLastStep),
            "aria-valuetext": "step " + String(initLastStep) + " of " + String(initLastStep)
          });
          var iv2StepOut = el("output", {
            id: "mpg-iv2-step-out",
            "for": "mpg-iv2-step",
            className: "mono",
            textContent: "step " + String(initLastStep) + " / " + String(initLastStep)
          });
          iv2StepRow.appendChild(iv2StepSlider);
          iv2StepRow.appendChild(iv2StepOut);
          iv2Fieldset.appendChild(iv2StepRow);

          var iv2Out = el("p", {
            id: "mpg-iv2-preview-out",
            className: "mono",
            role: "status",
            "aria-live": "polite",
            textContent: ""
          });
          iv2Fieldset.appendChild(iv2Out);
          root.appendChild(iv2Fieldset);

          var iv2ScLookup = {};
          iv2.hil_scenarios.forEach(function (sc) { iv2ScLookup[sc.scenario_id] = sc; });

          function renderIv2StepPreview() {
            var sc = iv2ScLookup[iv2ScSel.value] || iv2.hil_scenarios[0];
            var maxIdx = Math.max(0, sc.step_trace.length - 1);
            var stepIdx = parseInt(String(iv2StepSlider.value), 10);
            if (isNaN(stepIdx) || stepIdx < 0) { stepIdx = 0; }
            if (stepIdx > maxIdx) { stepIdx = maxIdx; }
            var st = sc.step_trace[stepIdx] || sc.step_trace[0];
            iv2StepSlider.setAttribute("aria-valuetext", "step " + String(stepIdx) + " of " + String(maxIdx));
            iv2StepOut.textContent = "step " + String(stepIdx) + " / " + String(maxIdx);
            var tripText = sc.first_trip_step === null ? "none" : String(sc.first_trip_step);
            iv2Out.textContent =
              sc.scenario_id + " step " + String(stepIdx) + "/" + String(maxIdx) +
              " op=" + st.op + " t=" + fmt(st.elapsed_ms, 1) + " ms state=" + st.state +
              " permitted=" + (st.permitted ? "yes" : "no") +
              " reasons=" + (st.reasons || []).join(",") +
              " fan=" + (st.cooler_fan_command ? "on" : "off") +
              " derate=" + (st.fan_stall_derate ? "yes" : "no") +
              " | first trip step=" + tripText + " final=" + sc.final_state +
              " matches expected=" + (sc.matches_expected ? "yes" : "no") +
              " | CLIENT_PREVIEW_UNREVIEWED - replays committed AN-MPG-018A trace; not a live supervisor";
          }
          iv2ScSel.addEventListener("change", function () {
            var sc = iv2ScLookup[iv2ScSel.value] || iv2.hil_scenarios[0];
            var maxIdx = Math.max(0, sc.step_trace.length - 1);
            iv2StepSlider.setAttribute("max", String(maxIdx));
            iv2StepSlider.max = String(maxIdx);
            iv2StepSlider.value = String(maxIdx);
            renderIv2StepPreview();
          });
          iv2StepSlider.addEventListener("input", renderIv2StepPreview);
          iv2StepSlider.addEventListener("change", renderIv2StepPreview);
          renderIv2StepPreview();
        }

        loadScenario(activeScenarioKey);
      }
"""


def _acms_tab_js() -> str:
    return r"""      function renderAcms() {
        var root = document.getElementById("content-acms");
        var acms = BUNDLE.acms01_summary;
        if (!root || !acms) {
          return;
        }
        root.appendChild(el("h2", { textContent: "ACMS-01 System, Supply & Fleet (Concept-Only Integration)" }));
        root.appendChild(el("div", { className: "banner", role: "note" }, [
          el("strong", { textContent: acms.verdict + " | " + acms.gates_signed + "/" + acms.gates_total + " ACMS GATES SIGNED: " }),
          document.createTextNode(
            "AI-assisted research baseline (evidence grades C cited / D asserted only; BUNKER-01 non-habitable; " +
            acms.usgs_archetype_banner + "). Compliance matrix: " +
            acms.matrix_counts["MET"] + " MET / " + acms.matrix_counts["PARTLY"] + " PARTLY / " +
            acms.matrix_counts["NOT MET"] + " NOT MET (" + acms.matrix_rows_total + " rows). Corpus pins: " +
            acms.corpus_pins_matched + "/" + acms.corpus_pins_total +
            "; ADR-0002 aligned: " + (acms.adr0002_all_clauses_aligned ? "true" : "DRIFT") + "."
          )
        ]));

        var kpis = [
          ["ACMS Compliance Verdict", acms.verdict + " (" + acms.matrix_counts["MET"] + " MET / " + acms.matrix_counts["PARTLY"] + " PARTLY / " + acms.matrix_counts["NOT MET"] + " NOT MET)"],
          ["ACMS Gates Signed", String(acms.gates_signed) + " / " + acms.gates_total + " (" + acms.gates_unsigned + " unsigned)"],
          ["Engineering Contradictions", String(acms.engineering_contradictions_failed) + " failed / " + acms.engineering_contradictions_count + " (ENG-C01..C10)"],
          ["Supply Contradictions", String(acms.supply_contradictions_count) + " (SUP-C01..C03)"],
          ["DD03 Building Materials", String(acms.dd03_materials_count) + " classes (" + acms.mineral_provinces_count + " US provinces)"],
          ["Equipment + P-1 Rigs", String(acms.equipment_classes_count) + " + " + acms.p1_verification_rigs_count + " (" + acms.tier_counts["Tier A"] + "A/" + acms.tier_counts["Tier B"] + "B/" + acms.tier_counts["Tier C"] + "C)"],
          ["Live OCE Catalog Bootstrap", String(acms.live_catalog_equipment_count) + " eq / " + acms.live_shop_tools_count + " tools / " + acms.live_shared_parts_count + " parts"],
          ["OCE <-> ACMS Interfaces", String(acms.oce_interfaces_mapped) + " / " + acms.oce_interfaces_total + " mapped (" + acms.interface_register_rows + " register rows)"]
        ];
        var grid = el("div", { className: "kpi-grid" });
        kpis.forEach(function (pair) {
          grid.appendChild(el("div", { className: "kpi" }, [
            el("div", { className: "kpi-label", textContent: pair[0] }),
            el("div", { className: "kpi-value", textContent: pair[1] })
          ]));
        });
        root.appendChild(grid);

        root.appendChild(el("h3", { textContent: "Offline Sibling ACMS-01 Studios (Self-Contained HTML under docs/)" }));
        var linkGrid = el("div", { className: "cards-grid" });
        (acms.studio_links || []).forEach(function (s) {
          linkGrid.appendChild(el("div", { className: "card" }, [
            el("h4", { textContent: s.title }),
            el("p", { textContent: s.summary }),
            el("p", { className: "mono", textContent: "CLI: " + s.cli }),
            el("a", { href: s.href, className: "acms-studio-link", textContent: "Open " + s.href })
          ]));
        });
        root.appendChild(linkGrid);

        root.appendChild(makeTable(
          "Verified Supply-Chain Contradictions (SUP-C01 through SUP-C03)",
          ["ID", "Severity", "Contradiction", "Delta Summary", "Epistemic Label"],
          (acms.supply_contradictions || []).map(function (c) {
            return [
              { mono: true, text: c.id },
              { mono: true, text: c.severity },
              c.title,
              c.delta_summary,
              { mono: true, text: c.epistemic_label }
            ];
          })
        ));

        root.appendChild(makeTable(
          "Verified Engineering Contradictions (ENG-C01 through ENG-C10)",
          ["ID", "Severity", "Status", "Engineering Contradiction Summary"],
          (acms.engineering_contradictions || []).map(function (c) {
            return [
              { mono: true, text: c.id },
              { mono: true, text: c.severity },
              { mono: true, text: c.status },
              c.title
            ];
          })
        ));

        if (acms.tier_a_hardware_packages && acms.tier_a_hardware_packages.length) {
          root.appendChild(makeTable(
            "Live 12-File Tier A ACMS Hardware Packages under hardware/acms-*/ (R0 Concept-Only OpenSCAD CAD + UNREVIEWED SI Screens)",
            ["Equipment ID", "Package Dir", "OpenSCAD CAD", "BOM Items", "Analysis ID", "SI Readout", "Screen / Clashes"],
            acms.tier_a_hardware_packages.map(function (p) {
              var clashLabel = (p.surfaced_contradictions && p.surfaced_contradictions.length)
                ? p.surfaced_contradictions.join(", ")
                : (p.screen_budget_exceeded ? "Budget exceeded (R0)" : "No gallery clash (R0)");
              return [
                { mono: true, text: p.equipment_id },
                { mono: true, text: p.hardware_package_dir },
                { mono: true, text: p.concept_scad_path },
                { mono: true, text: String(p.bom_item_count) },
                { mono: true, text: p.analysis_id },
                p.headline_metric,
                { mono: true, text: clashLabel }
              ];
            })
          ));
        }

        if (acms.ctl01_tbd_sizing_analyses && acms.ctl01_tbd_sizing_analyses.length) {
          root.appendChild(makeTable(
            "OCE-CTL-01 Analytical TBD Sizing Screens (6 of 10 TBD Rows Screened; Physical Release Remains TBD)",
            ["Analysis ID", "Case", "Target DI", "Release Status", "Proposed Unreviewed Candidate"],
            acms.ctl01_tbd_sizing_analyses.map(function (t) {
              return [
                { mono: true, text: t.analysis_id },
                { mono: true, text: t.case },
                { mono: true, text: String(t.target_design_inputs || "").split(",").join(", ") },
                { mono: true, text: "TBD (UNRELEASED)" },
                t.summary
              ];
            })
          ));
        }
      }
"""


def render_explorer_html(bundle: dict[str, Any], bundle_json_text: str | None = None) -> str:
    """Render deterministic, zero-CDN offline HTML with accessible WAI-ARIA tabs."""

    # Compact canonical inline JSON reduces HTML size substantially while parsing identically to explorer-bundle.json.
    compact_json = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    _assert_clean_text(compact_json, EXPLORER_BUNDLE_REL)
    # Defense-in-depth against </script> and HTML comment-open breakout while preserving exact JSON semantics.
    safe_embedded_json = compact_json.replace("</", "<\\/").replace("<!--", "\\u003c!--")

    inv = bundle["repository_invariants"]
    pkg_ver = bundle["package_version"]
    showroom_css = _showroom_css()
    mpg_sim_css = _mpg_sim_css()
    print_and_studio_css = _print_and_studio_css()
    showroom_js = _showroom_and_catalog_js()
    mpg_sim_js = _mpg_sim_and_detail_tab_js()
    acms_js = _acms_tab_js()

    script_placeholder = "__OCE_CSP_POLICY__"
    html_prefix = f"""<!DOCTYPE html>
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{script_placeholder}">
  <meta name="color-scheme" content="light dark">
  <title>OCE 3D Showroom, Equipment DB, CTL-01, MPG-01, BUNKER-01 &amp; ACMS-01 Explorer (SIMULATED_UNREVIEWED)</title>
  <style>
    :root {{
      color-scheme: light dark;
      --bg: #f6f7f9;
      --surface: #ffffff;
      --surface-alt: #eef1f5;
      --text: #151c24;
      --muted: #4b5866;
      --border: #cfd7e0;
      --accent: #0f5da8;
      --accent-contrast: #ffffff;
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
        --accent-contrast: #0b141e;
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
      color: var(--accent-contrast);
      padding: 0.6rem 1rem;
      z-index: 1000;
      font-weight: 600;
      text-decoration: none;
    }}
    .skip-link:focus {{
      left: 0.75rem;
      top: 0.75rem;
    }}
    :where(a, button, input, select, [tabindex="0"]):focus-visible {{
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
      min-width: 0;
      overflow-wrap: anywhere;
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
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .panel-inner:empty {{
      display: none;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(195px, 100%), 1fr));
      gap: 0.75rem;
      margin-bottom: 1.25rem;
    }}
    .kpi {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.75rem 0.9rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .kpi-label {{
      font-size: 0.78rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .kpi-value {{
      font-family: var(--mono);
      font-size: 1.15rem;
      font-weight: 700;
      margin-top: 0.2rem;
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .kpi-unit {{
      display: block;
      font-family: var(--mono);
      font-size: 0.7rem;
      font-weight: 600;
      color: var(--muted);
      margin-top: 0.15rem;
      line-height: 1.25;
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
      gap: 0.9rem;
      margin-bottom: 1rem;
    }}
    .card {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.9rem 1rem;
      min-width: 0;
      overflow-wrap: anywhere;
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
      min-width: 0;
      overflow-wrap: anywhere;
    }}
    .slider-row {{
      display: grid;
      grid-template-columns: minmax(180px, 1fr) minmax(180px, 2fr) auto;
      gap: 0.75rem;
      align-items: center;
      margin: 0.5rem 0;
      min-width: 0;
    }}
    .slider-row > * {{
      min-width: 0;
    }}
    @media (max-width: 720px) {{
      .slider-row {{ grid-template-columns: minmax(0, 1fr); }}
    }}
    input[type="range"] {{
      width: 100%;
      margin: 0;
      min-block-size: 32px;
      accent-color: var(--accent);
    }}
    input[type="range"]:focus-visible {{
      outline: 2px solid var(--accent);
      outline-offset: 3px;
    }}
    .btn {{
      appearance: none;
      background: var(--accent);
      color: var(--accent-contrast);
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
      overflow-wrap: anywhere;
    }}
    @media (prefers-reduced-motion: reduce) {{
      * {{ scroll-behavior: auto !important; transition: none !important; }}
    }}
{showroom_css}
{mpg_sim_css}
{print_and_studio_css}
  </style>
  <noscript><style>.tablist{{display:none!important;}}</style></noscript>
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
            Deterministic zero-CDN 3D Showroom, Shared Parts/Materials DB &amp; Concept Explorer for OCE-MPG-01, OCE-CTL-01, BUNKER-01 &amp; ACMS-01
            (package <span class="mono">v{pkg_ver}</span>, <span class="mono">dependencies=[]</span>,
            <span class="mono">{inv["scad_in_src_or_wheel"]}</span> .scad in src/wheel,
            <span class="mono">{inv["tracked_openscad_source_count"]}</span> tracked CAD).
            <a href="build-plan.html">Material to mansion &amp; shipbuilding planner</a>
          </p>
        </div>
        <div class="badges" aria-label="Status badges">
          <span class="badge badge-warn">SIMULATED_UNREVIEWED</span>
          <span class="badge">CONCEPT ONLY (R0/R1 CAP)</span>
          <span class="badge">BG-001..015 UNRESOLVED</span>
        </div>
      </div>
      <div class="tablist" role="tablist" aria-label="Explorer sections">
        <button type="button" role="tab" id="tab-overview" aria-controls="panel-overview" aria-selected="true" tabindex="0">Overview &amp; Readiness</button>
        <button type="button" role="tab" id="tab-showroom" aria-controls="panel-showroom" aria-selected="false" tabindex="-1">3D Showroom</button>
        <button type="button" role="tab" id="tab-catalog" aria-controls="panel-catalog" aria-selected="false" tabindex="-1">Equipment &amp; Parts DB</button>
        <button type="button" role="tab" id="tab-analyses" aria-controls="panel-analyses" aria-selected="false" tabindex="-1">OCE-CTL-01 Analyses (9)</button>
        <button type="button" role="tab" id="tab-physics-powertrain" aria-controls="panel-physics-powertrain" aria-selected="false" tabindex="-1">Physics &amp; Powertrain</button>
        <button type="button" role="tab" id="tab-economics" aria-controls="panel-economics" aria-selected="false" tabindex="-1">Economics &amp; Break-Even</button>
        <button type="button" role="tab" id="tab-bunker" aria-controls="panel-bunker" aria-selected="false" tabindex="-1">BUNKER-01 &amp; Gates</button>
        <button type="button" role="tab" id="tab-campaign" aria-controls="panel-campaign" aria-selected="false" tabindex="-1">13-Week Campaign BOM</button>
        <button type="button" role="tab" id="tab-preview" aria-controls="panel-preview" aria-selected="false" tabindex="-1">Interactive Preview</button>
        <button type="button" role="tab" id="tab-mpg-sim" aria-controls="panel-mpg-sim" aria-selected="false" tabindex="-1">MPG-01 Puzzle, Safety &amp; Detail</button>
        <button type="button" role="tab" id="tab-acms" aria-controls="panel-acms" aria-selected="false" tabindex="-1">ACMS-01 System, Supply &amp; Fleet</button>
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
            Companion offline studios:
            <a href="acms-supply-equipment.html">acms-supply-equipment.html</a>,
            <a href="acms-engineering.html">acms-engineering.html</a>,
            <a href="acms-workcell.html">acms-workcell.html</a>,
            <a href="acms-v2-machines.html">acms-v2-machines.html</a>, and
            <a href="bunker-mining-studio.html">bunker-mining-studio.html</a>.
          </p>
        </div>
      </noscript>

      <div id="panel-overview" role="tabpanel" aria-labelledby="tab-overview" tabindex="0">
        <div class="panel-inner" id="content-overview"></div>
      </div>
      <div id="panel-showroom" role="tabpanel" aria-labelledby="tab-showroom" hidden>
        <div class="panel-inner" id="content-showroom"></div>
      </div>
      <div id="panel-catalog" role="tabpanel" aria-labelledby="tab-catalog" hidden>
        <div class="panel-inner" id="content-catalog"></div>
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
      <div id="panel-preview" role="tabpanel" aria-labelledby="tab-preview" hidden>
        <div class="panel-inner" id="content-preview"></div>
      </div>
      <div id="panel-mpg-sim" role="tabpanel" aria-labelledby="tab-mpg-sim" hidden>
        <div class="panel-inner" id="content-mpg-sim"></div>
      </div>
      <div id="panel-acms" role="tabpanel" aria-labelledby="tab-acms" hidden>
        <div class="panel-inner" id="content-acms"></div>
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
  """
    script_inner = f"""    (function () {{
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

      var TABLE_CAP_SEQ = 0;
      function makeTable(captionText, headers, rows) {{
        TABLE_CAP_SEQ += 1;
        var capId = "oce-tbl-cap-" + TABLE_CAP_SEQ;
        var wrap = el("div", {{ className: "table-wrap", tabindex: "0", role: "region", "aria-labelledby": capId }});
        var table = el("table");
        table.appendChild(el("caption", {{ id: capId, textContent: captionText }}));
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
            var attrs = idx === 0 ? {{ scope: "row" }} : {{ "data-label": headers[idx] || "" }};
            if (typeof cell === "object" && cell !== null && cell.mono) {{
              attrs.className = "mono";
              attrs.textContent = String(cell.text);
            }} else {{
              attrs.textContent = String(cell);
            }}
            tr.appendChild(el(cellTag, attrs));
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
          "tab-showroom": document.getElementById("panel-showroom"),
          "tab-catalog": document.getElementById("panel-catalog"),
          "tab-analyses": document.getElementById("panel-analyses"),
          "tab-physics-powertrain": document.getElementById("panel-physics-powertrain"),
          "tab-economics": document.getElementById("panel-economics"),
          "tab-bunker": document.getElementById("panel-bunker"),
          "tab-campaign": document.getElementById("panel-campaign"),
          "tab-preview": document.getElementById("panel-preview"),
          "tab-mpg-sim": document.getElementById("panel-mpg-sim"),
          "tab-acms": document.getElementById("panel-acms")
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
          if (SHOWROOM_API) {{
            if (selectedTab.id === "tab-showroom") {{
              SHOWROOM_API.redraw();
            }} else if (SHOWROOM_API.stopAnimation) {{
              SHOWROOM_API.stopAnimation();
            }}
          }}
          if (MPG_SIM_API && selectedTab.id !== "tab-mpg-sim") {{
            MPG_SIM_API.stopPlay();
          }}
          if (selectedTab.scrollIntoView) {{
            selectedTab.scrollIntoView({{ block: "nearest", inline: "nearest" }});
          }}
          if (moveFocus) {{
            selectedTab.focus();
          }}
        }}
        TAB_ACTIVATOR = function (tabId) {{
          var target = document.getElementById(tabId);
          if (target) {{
            activateTab(target, false);
          }}
        }};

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
        var tbdCount = (BUNDLE.acms01_summary && BUNDLE.acms01_summary.ctl01_tbd_sizing_analyses)
          ? BUNDLE.acms01_summary.ctl01_tbd_sizing_analyses.length : 0;
        var acmsHwCount = (BUNDLE.acms01_summary && BUNDLE.acms01_summary.tier_a_hardware_packages)
          ? BUNDLE.acms01_summary.tier_a_hardware_packages.length : 0;
        var ctlTotal = BUNDLE.analyses.length + tbdCount;
        var totalAnalyses = ctlTotal + 1 + acmsHwCount;
        var kpis = [
          ["Concept Readiness Cap", BUNDLE.readiness.highest_concept_readiness_level + " (R0/R1 only)"],
          ["Synthetic Analyses", String(totalAnalyses) + " UNREVIEWED (" + ctlTotal + " CTL + 1 MPG + " + acmsHwCount + " ACMS)"],
          ["Lifecycle Gates (G0-G7)", "0 / " + BUNDLE.readiness.lifecycle_gates.length + " met"],
          ["BUNKER-01 Gates (BG)", "0 / " + BUNDLE.bunker.human_gates.length + " resolved"],
          ["Runtime Dependencies", String(inv.runtime_dependencies_count) + " (pure stdlib)"],
          [".scad in src/ or wheel", String(inv.scad_in_src_or_wheel) + " (" + inv.tracked_openscad_source_count + " tracked CAD)"],
          ["Catalog Equipment", String(BUNDLE.equipment_catalog.counts.equipment_total) + " (incl. OCE-MPG-01)"],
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
          "Summary of five baseline OCE-CTL-01 deterministic SI engineering calculations",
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
        if (BUNDLE.acms01_summary && BUNDLE.acms01_summary.ctl01_tbd_sizing_analyses && BUNDLE.acms01_summary.ctl01_tbd_sizing_analyses.length) {{
          root.appendChild(makeTable(
            "Four OCE-CTL-01 analytical TBD sizing screens (6 of 10 TBD design-input rows screened; physical release remains TBD)",
            ["Analysis ID", "CLI --case", "Target DI", "Release Status", "Proposed Unreviewed Candidate"],
            BUNDLE.acms01_summary.ctl01_tbd_sizing_analyses.map(function (t) {{
              return [
                {{ mono: true, text: t.analysis_id }},
                {{ mono: true, text: t.case }},
                {{ mono: true, text: String(t.target_design_inputs || "").split(",").join(", ") }},
                {{ mono: true, text: "TBD (UNRELEASED)" }},
                t.summary
              ];
            }})
          ));
        }}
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
          id: "oce-powertrain-svg",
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
          id: "oce-economics-svg",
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

        // 5. AN-MPG-001A Miniature Parking Garage 5-way actuation, AISC column & HPU duty preview
        var m0 = pd.mpg001;
        var sMpgArch = el("select", {{ id: "sl-mpg-arch", className: "sr-select" }}, [
          el("option", {{ value: "hyd_2to1", textContent: "2:1 Reeved Hydraulic (Baseline)" }}),
          el("option", {{ value: "hyd_1to1", textContent: "1:1 Direct-Acting Hydraulic (Pit Check)" }}),
          el("option", {{ value: "chain", textContent: "All-Chain ANSI-80 Hoist (Dry)" }}),
          el("option", {{ value: "winch", textContent: "Wire-Rope Drum Winch (Dry)" }}),
          el("option", {{ value: "screw", textContent: "Trapezoidal Screw-Jack (Self-Locking)" }})
        ]);
        sMpgArch.value = "hyd_2to1";
        var sMpgArchRow = el("div", {{ className: "slider-row" }}, [
          el("label", {{ "for": "sl-mpg-arch", textContent: "AN-MPG-001A vertical lift architecture" }}),
          sMpgArch,
          el("span", {{ className: "mono", textContent: "5-way trade" }})
        ]);
        var sMpgMass = makeSlider("sl-mpg-mass", "AN-MPG-001A vehicle payload mass (kg)", 800, 3200, 50, m0.vehicle_mass_kg, "kg");
        var sMpgSpeed = makeSlider("sl-mpg-speed", "AN-MPG-001A vertical lift speed (m/s)", 0.04, 0.20, 0.005, m0.lift_speed_mps, "m/s");
        var sMpgBore = makeSlider("sl-mpg-bore", "AN-MPG-001A cylinder bore diameter (mm)", 60, 140, 2, m0.cylinder_bore_mm, "mm");
        var sMpgRod = makeSlider("sl-mpg-rod", "AN-MPG-001A cylinder rod diameter (mm, <= bore-15)", 35, 95, 1, m0.cylinder_rod_mm, "mm");
        var sMpgCycles = makeSlider("sl-mpg-cycles", "AN-MPG-001A daily lift cycles per bay", 5, 60, 1, m0.daily_cycles_per_bay || 20, "cyc/d");
        var sMpgMu = makeSlider("sl-mpg-mu", "AN-MPG-001A horizontal guide friction coeff", 0.06, 0.30, 0.01, m0.uhmwpe_mu, "mu");
        var outMpg = el("p", {{ className: "mono" }});
        root.appendChild(el("div", {{ className: "slider-group" }}, [
          el("h3", {{ textContent: "AN-MPG-001A 5-Way Actuation, AISC Column & 3-Bay HPU Preview [CLIENT_PREVIEW_UNREVIEWED]" }}),
          sMpgArchRow,
          sMpgMass.row,
          sMpgSpeed.row,
          sMpgBore.row,
          sMpgRod.row,
          sMpgCycles.row,
          sMpgMu.row,
          outMpg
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

          var arch = sMpgArch.value || "hyd_2to1";
          var vm = Number(sMpgMass.input.value);
          var vl = Number(sMpgSpeed.input.value);
          var bdMm = Number(sMpgBore.input.value);
          var rawRodMm = Number(sMpgRod.input.value);
          var maxRodMm = Math.max(35, bdMm - 15);
          var rodMm = Math.min(rawRodMm, maxRodMm);
          if (rodMm !== rawRodMm) {{ sMpgRod.input.value = String(rodMm); }}
          var cycDay = Number(sMpgCycles.input.value);
          var muVal = Number(sMpgMu.input.value);
          sMpgMass.valOut.textContent = vm.toFixed(0) + " " + sMpgMass.unit;
          sMpgSpeed.valOut.textContent = vl.toFixed(3) + " " + sMpgSpeed.unit;
          sMpgBore.valOut.textContent = bdMm.toFixed(0) + " " + sMpgBore.unit;
          sMpgRod.valOut.textContent = rodMm.toFixed(0) + " " + sMpgRod.unit + (rodMm < rawRodMm ? " (clamped)" : "");
          sMpgCycles.valOut.textContent = cycDay.toFixed(0) + " " + sMpgCycles.unit;
          sMpgMu.valOut.textContent = muVal.toFixed(2) + " " + sMpgMu.unit;

          var totM = vm + m0.pallet_mass_kg;
          var fLift = totM * GRAVITY * m0.dynamic_factor;
          var eccF = m0.eccentric_factor || 1.15;
          var reev = arch === "hyd_1to1" ? 1.0 : (m0.reeving_ratio || 2.0);
          var sheaveEff = arch === "hyd_1to1" ? 1.0 : (m0.reeving_sheave_eff || 0.97);
          var bdM = bdMm / 1000.0;
          var rodM = rodMm / 1000.0;
          var aCap = m0.cylinder_count * Math.PI * bdM * bdM * 0.25;
          var cylForceTot = (fLift * reev) / sheaveEff;
          var pSymMpa = (cylForceTot / aCap) / 1e6;
          var pEccMpa = pSymMpa * eccF;
          var cylSpeed = vl / reev;
          var qLpm = aCap * cylSpeed * 60000.0;
          var iRod = (Math.PI * Math.pow(rodM, 4)) / 64.0;
          var cylStroke = m0.lift_stroke_m / reev;
          var lRet = cylStroke + (m0.cylinder_dead_length_m || 0.30);
          var lExt = 2.0 * cylStroke + (m0.cylinder_dead_length_m || 0.30);
          var eSteel = m0.steel_modulus_pa || 2.0e11;
          var pCr = (Math.PI * Math.PI * eSteel * iRod) / (lExt * lExt);
          var fCylEcc = (cylForceTot / m0.cylinder_count) * eccF;
          var rodSf = pCr / fCylEcc;
          var hydOutW = cylForceTot * cylSpeed;
          var hydShaftW = hydOutW / (m0.hyd_circuit_eff || 0.84);
          var pHydKw = hydShaftW / ((m0.motor_eff || 0.88) * 1000.0);
          var baysShared = m0.shared_hpu_bay_count || 3;
          var hpuCeilKw = (m0.hpu_motor_ceiling_w || 10000.0) / 1000.0;
          var sim3BayKw = pHydKw * baysShared;
          var interlockTxt = sim3BayKw > hpuCeilKw ? "SEQ-INTERLOCK REQ" : "OK";
          var tLiftS = m0.lift_stroke_m / vl;
          var oilHeatLiftKj = (hydShaftW - hydOutW) * tLiftS / 1000.0;
          var lowerPeKj = (totM * GRAVITY * m0.lift_stroke_m) / 1000.0;
          var oilHeatLowerKj = lowerPeKj * sheaveEff;
          var oilHeatTotKj = oilHeatLiftKj + oilHeatLowerKj;
          var sealYr = ((m0.seal_life_km || 150.0) * 1000.0 / (2.0 * cylStroke)) / Math.max(1.0, cycDay * 365.0);
          var hpuHrYr = (tLiftS * cycDay * 365.0 * baysShared) / 3600.0;
          var fluidYr = Math.min(m0.fluid_calendar_cap_yr || 3.0, (m0.fluid_life_h || 1500.0) / Math.max(1e-6, hpuHrYr));

          // AISC E3 inelastic column screen (2-level exterior column)
          var bOut = (m0.column_outer_mm || 180.0) / 1000.0;
          var tWall = (m0.column_wall_mm || 9.5) / 1000.0;
          var bIn = Math.max(0.01, bOut - 2.0 * tWall);
          var aCol = bOut * bOut - bIn * bIn;
          var iCol = (Math.pow(bOut, 4) - Math.pow(bIn, 4)) / 12.0;
          var rGyr = Math.sqrt(iCol / aCol);
          var klr = (m0.column_height_m || 4.4) / rGyr;
          var fyCol = m0.column_yield_pa || 3.17e8;
          var feCol = (Math.PI * Math.PI * eSteel) / (klr * klr);
          var fcrCol = (klr <= 4.71 * Math.sqrt(eSteel / fyCol)) ? (Math.pow(0.658, fyCol / feCol) * fyCol) : (0.877 * feCol);
          var aiscSf = (fcrCol * aCol) / ((fLift * eccF) / 4.0 + aCol * (m0.column_height_m || 4.4) * 7850.0 * GRAVITY);

          // Alternative lift architectures
          var pChnKw = (fLift * vl) / (m0.chain_eff * m0.chain_gearmotor_eff * 1000.0);
          var tChnKn = ((fLift / (m0.chain_strand_count || 2.0)) * eccF / m0.chain_eff) / 1000.0;
          var pWinchKw = (fLift * vl) / ((m0.wire_rope_eff || 0.94) * (m0.wire_rope_gear_eff || 0.86) * 1000.0);
          var leadM = m0.screw_lead_m || 0.008;
          var dmM = m0.screw_mean_d_m || 0.046;
          var lam = Math.atan(leadM / (Math.PI * dmM));
          var phiEff = Math.atan((m0.screw_mu || 0.14) / Math.cos(14.5 * Math.PI / 180.0));
          var screwEff = Math.tan(lam) / Math.tan(lam + phiEff);
          var pScrewKw = (fLift * vl) / (screwEff * (m0.screw_gear_eff || 0.85) * 1000.0);

          var fFric = muVal * totM * GRAVITY;
          var vS = m0.shuttle_speed_mps, aS = m0.shuttle_accel_mps2, dBay = m0.shuttle_pitch_m || 2.60;
          var vPeak = Math.min(vS, Math.sqrt(dBay * aS));
          var dAcc = (vPeak * vPeak) / (2.0 * aS);
          var dCruise = Math.max(0.0, dBay - 2.0 * dAcc);
          var wPos = (fFric + totM * aS) * dAcc + fFric * dCruise + Math.max(0.0, fFric - totM * aS) * dAcc;
          var pShtW = ((fFric + totM * aS) * vPeak) / m0.shuttle_eff;

          if (arch === "hyd_2to1" || arch === "hyd_1to1") {{
            var tag = arch === "hyd_1to1"
              ? ("1:1 Direct (L_ret=" + lRet.toFixed(2) + " m " + (lRet <= 2.08 ? "FITS" : "NEEDS PIT") + ")")
              : "2:1 Reeved";
            outMpg.textContent = "[CLIENT_PREVIEW_UNREVIEWED] " + tag + " P_sym=" + pSymMpa.toFixed(2) + " / P_ecc=" + pEccMpa.toFixed(2) +
              " MPa (rodSF=" + rodSf.toFixed(2) + "x, AISC_col=" + aiscSf.toFixed(1) + "x) | Q=" + qLpm.toFixed(1) +
              " L/min | Hyd=" + pHydKw.toFixed(2) + " kW (3-bay=" + sim3BayKw.toFixed(1) + " kW " + interlockTxt + ") vs Chain=" + pChnKw.toFixed(2) +
              " kW | OilHeat=" + oilHeatTotKj.toFixed(1) + " kJ | Seal=" + sealYr.toFixed(1) + "y Fluid=" + fluidYr.toFixed(1) +
              "y | Shuttle=" + pShtW.toFixed(0) + " W (" + ((wPos / m0.shuttle_eff) / 3600.0).toFixed(2) + " Wh)";
          }} else if (arch === "chain") {{
            outMpg.textContent = "[CLIENT_PREVIEW_UNREVIEWED] All-Chain ANSI-80 (0 L fluid): Motor=" + pChnKw.toFixed(2) +
              " kW (T_ecc=" + tChnKn.toFixed(1) + " kN) vs 2:1 Hyd=" + pHydKw.toFixed(2) + " kW | AISC_col=" + aiscSf.toFixed(1) +
              "x | LowerPE=" + lowerPeKj.toFixed(1) + " kJ | Shuttle=" + pShtW.toFixed(0) + " W (" + ((wPos / m0.shuttle_eff) / 3600.0).toFixed(2) + " Wh)";
          }} else if (arch === "winch") {{
            var tRopeKn = ((fLift / (m0.wire_rope_count || 2.0)) * eccF / (m0.wire_rope_eff || 0.94)) / 1000.0;
            outMpg.textContent = "[CLIENT_PREVIEW_UNREVIEWED] Wire-Rope Winch (0 L fluid): Motor=" + pWinchKw.toFixed(2) +
              " kW (T_ecc=" + tRopeKn.toFixed(1) + " kN) vs 2:1 Hyd=" + pHydKw.toFixed(2) + " kW | AISC_col=" + aiscSf.toFixed(1) +
              "x | LowerPE=" + lowerPeKj.toFixed(1) + " kJ | Shuttle=" + pShtW.toFixed(0) + " W";
          }} else {{
            outMpg.textContent = "[CLIENT_PREVIEW_UNREVIEWED] Trapezoidal Screw-Jack (self-locking=" + (phiEff > lam) +
              ", eta=" + (screwEff * 100).toFixed(1) + "%): Motor=" + pScrewKw.toFixed(2) + " kW vs 2:1 Hyd=" + pHydKw.toFixed(2) +
              " kW | AISC_col=" + aiscSf.toFixed(1) + "x | ThreadHeat=" + ((fLift * m0.lift_stroke_m * (1.0 / screwEff - 1.0)) / 1000.0).toFixed(1) + " kJ";
          }}
        }}

        [sPayload, sSpeed, sDecel, sPower, sHours, sMpgMass, sMpgSpeed, sMpgBore, sMpgRod, sMpgCycles, sMpgMu].forEach(function (s) {{
          s.input.addEventListener("input", function () {{
            liveStatus.textContent = "";
            updatePreview();
          }});
        }});
        sMpgArch.addEventListener("change", function () {{
          liveStatus.textContent = "";
          updatePreview();
        }});
        resetBtn.addEventListener("click", function () {{
          sMpgArch.value = "hyd_2to1";
          [sPayload, sSpeed, sDecel, sPower, sHours, sMpgMass, sMpgSpeed, sMpgBore, sMpgRod, sMpgCycles, sMpgMu].forEach(function (s) {{
            s.input.value = String(s.baseline);
          }});
          updatePreview();
          liveStatus.textContent = "Reset all CLIENT_PREVIEW_UNREVIEWED sliders to pinned repository baseline.";
        }});
        updatePreview();
      }}

{showroom_js}
{mpg_sim_js}
{acms_js}
      setupTabs();
      renderOverview();
      renderShowroom();
      renderCatalog();
      renderAnalyses();
      renderPhysicsPowertrain();
      renderEconomics();
      renderBunker();
      renderCampaign();
      renderPreview();
      renderMpgSim();
      renderAcms();
    }})();"""

    script_body = "\n" + script_inner + "\n  "
    script_sha256 = base64.b64encode(hashlib.sha256(script_body.encode("ascii")).digest()).decode("ascii")
    csp_policy = (
        "default-src 'none'; "
        "img-src 'self' data:; "
        "style-src 'unsafe-inline'; "
        f"script-src 'sha256-{script_sha256}'; "
        "base-uri 'none'; "
        "form-action 'none'"
    )

    html = html_prefix.replace(script_placeholder, csp_policy, 1) + f"<script>{script_body}</script>\n</body>\n</html>\n"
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
    meta = data.get("repo_metadata") or _repo_metadata(repo_root)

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
    eq_report = data["equipment_catalog_report"]
    mpg_mech = data["mpg_mechanics"]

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
        "schema_version": PORTFOLIO_SUMMARY_SCHEMA_VERSION,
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
        "mpg01_and_catalog_summary": {
            "mpg_analysis_id": mpg_mech["analysisId"],
            "acceptance_status": mpg_mech["acceptanceStatus"],
            "review_status": mpg_mech["reviewStatus"],
            "input_sha256": mpg_mech["inputSha256"],
            "trace_id_count": len(mpg_mech["traceIds"]),
            "equipment_total": eq_report["counts"]["equipment_total"],
            "shared_parts_total": eq_report["counts"]["shared_parts_total"],
            "applications_total": eq_report["counts"]["applications_total"],
            "showroom_export_artifact_count": len(SHOWROOM_ARTIFACT_FILENAMES),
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
    data["repo_metadata"] = _repo_metadata(repo_root)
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


def _guard_no_symlinks(path: Path) -> None:
    check_anchored_parent_symlinks(path)


def write_explorer_artifacts(
    artifacts: dict[str, bytes],
    output_root: str | Path,
) -> list[Path]:
    """Write all explorer artifacts atomically beneath `output_root` (defaulting to `docs/`)."""

    base = Path(output_root)
    _guard_no_symlinks(base)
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
        _guard_no_symlinks(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".oce-exp-", suffix=".tmp", dir=target.parent)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(artifacts[key])
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, target)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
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
