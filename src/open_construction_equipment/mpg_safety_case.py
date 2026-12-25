# SPDX-License-Identifier: Apache-2.0
"""Formal Fault-Tree Analysis (FTA), exhaustive MpgInterlockSupervisor model checking & safety-case traceability for OCE-MPG-01 (AN-MPG-008A).

Pure Python 3.11+ standard-library runtime (zero third-party imports). Source-checkout-only audit
reading live OCE-MPG-01 registers from hardware/mpg01/, maintenance/mpg01/, and manufacturing/mpg01/
(failing closed when source registers are absent, such as inside an installed Apache-2.0 wheel):

  1. Exact Boolean Fault Tree Analysis (FTA) & Minimal Cut-Set (MCS) enumeration across four
     catastrophic top events (TE-1..TE-4) using MOCUS-style distributive expansion, subsumption
     minimization, and independent exact 2^n truth-table equivalence proofs.
  2. Exhaustive bounded state-space model checking of the live MpgInterlockSupervisor reference
     model (mpg_sim.py) across all 64 fault-bit masks, 4 supervisor states, legal/illegal puzzle
     geometries, thermal hysteresis, sequential HPU power capping, invalid telemetry, reset/arm
     discipline, and vehicle envelope boundaries (INV-01..INV-07, zero counterexamples).
  3. Live cross-register traceability closure across HZ-MPG-001..012, SR-MPG-001..014, IF-MPG-*,
     LC-MPG-001..008, BOM-MPG-*, DI-MPG-*, AN-MPG-001A..007A, FMEA-MPG-01..10, SVC-MPG-001..014,
     and QC-MPG-001..020, explicitly verifying zero premature closures and enumerating open
     physical-evidence release blockers.
  4. Pure-ASCII 3-panel engineering drawing DWG-MPG-08-fault-tree-and-safety-traceability.svg.

Every output carries status=SIMULATED_UNREVIEWED, acceptanceStatus=NOT_ASSESSED,
reviewStatus=UNREVIEWED, physicalValidationPerformed=false, fabricationRelease=false,
commercialDistributionInScope=false, functionalSafetyCertificationStatus=NOT_CERTIFIED_PL_SIL_TBD,
and safetyCaseReleaseAuthorized=false.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import hashlib
from html import escape as xml_escape
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

from .acms_io import check_anchored_parent_symlinks
from .config import ConfigError
from .mpg_bench import MPG_BENCH_TRACE_IDS
from .mpg_detail import MPG_DETAIL_TRACE_IDS, calculate_mpg_detail
from .mpg_electrical import MPG_ELECTRICAL_INPUT_REL, load_mpg_electrical_input
from .mpg_frame import MPG_FRAME_TRACE_IDS
from .mpg_lift_sync import MPG_LIFT_SYNC_TRACE_IDS
from .mpg_foundation import MPG_FOUNDATION_TRACE_IDS
from .mpg_erection_climate import MPG_ERECTION_CLIMATE_TRACE_IDS
from .mpg_dynamics_fatigue import MPG_DYNAMICS_FATIGUE_TRACE_IDS
from .mpg_hydraulics_acoustics import MPG_HYDRAULICS_ACOUSTICS_TRACE_IDS
from .mpg_space_frame import MPG_SPACE_FRAME_TRACE_IDS
from .mpg_dispatch_queue import MPG_DISPATCH_QUEUE_TRACE_IDS
from .mpg_fire_corrosion_carbon import MPG_FIRE_CORROSION_CARBON_TRACE_IDS
from .mpg_vehicle_ergonomics import MPG_VEHICLE_ERGONOMICS_TRACE_IDS
from .mpg_power_blackout_ev import MPG_POWER_BLACKOUT_EV_TRACE_IDS
from .mpg_interlock_v2 import MPG_INTERLOCK_V2_TRACE_IDS
from .mpg_interlock_reliability import MPG_INTERLOCK_RELIABILITY_TRACE_IDS
from .mpg_mechanics import MPG_INPUT_REL, load_mpg_mechanics_input
from .mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    InterlockReason,
    MoveKind,
    MpgInterlockSupervisor,
    MpgSimConfig,
    MpgSupervisorState,
    PlannedMove,
    VehicleSpec,
    load_mpg_sim_input,
)

MPG_SAFETY_CASE_ANALYSIS_ID = "AN-MPG-008A"
MPG_SAFETY_CASE_ANALYSIS_TYPE = "MPG_FORMAL_FTA_INTERLOCK_MODEL_CHECK_AND_TRACEABILITY_AUDIT"
MPG_SAFETY_CASE_SCHEMA = "open-construction-equipment/mpg-safety-case-result/1"
MPG_SAFETY_CASE_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_SAFETY_CASE_DRAWING_FILE = "DWG-MPG-08-fault-tree-and-safety-traceability.svg"
MPG_SAFETY_CASE_CERT_STATUS = "NOT_CERTIFIED_PL_SIL_TBD"

_SVG_HEADER = '<?xml version="1.0" encoding="ASCII"?>\n'
_BANNER = "CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT CERTIFIED PL/SIL OR RELEASED FOR BUILD"

_REQUIRED_SOURCE_FILES: tuple[str, ...] = (
    "hardware/mpg01/design-inputs.json",
    "hardware/mpg01/interface-control.md",
    "hardware/mpg01/safety/hazard-register.csv",
    "hardware/mpg01/safety/safety-requirements.csv",
    "hardware/mpg01/mechanical/load-case-register.csv",
    "hardware/mpg01/bom/mpg01-bom.csv",
    "maintenance/mpg01/service-intervals.json",
    "manufacturing/mpg01/quality-control-plan.csv",
    MPG_INPUT_REL,
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    MPG_ELECTRICAL_INPUT_REL,
)

MPG_SAFETY_CASE_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-CAP-001",
    "DI-MPG-PAY-001",
    "DI-MPG-ACT-001",
    "DI-MPG-SAF-001",
    "DI-MPG-STR-001",
    "DI-MPG-HYD-002",
    "DI-MPG-CHN-001",
    "HZ-MPG-001",
    "HZ-MPG-002",
    "HZ-MPG-003",
    "HZ-MPG-004",
    "HZ-MPG-005",
    "HZ-MPG-006",
    "HZ-MPG-007",
    "HZ-MPG-008",
    "HZ-MPG-009",
    "HZ-MPG-010",
    "HZ-MPG-011",
    "HZ-MPG-012",
    "SR-MPG-001",
    "SR-MPG-002",
    "SR-MPG-003",
    "SR-MPG-004",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-007",
    "SR-MPG-008",
    "SR-MPG-009",
    "SR-MPG-010",
    "SR-MPG-011",
    "SR-MPG-012",
    "SR-MPG-013",
    "SR-MPG-014",
    "IF-MPG-MEC-001",
    "IF-MPG-MEC-002",
    "IF-MPG-MEC-003",
    "IF-MPG-HYD-001",
    "IF-MPG-ELC-001",
    "IF-MPG-ELC-002",
    "IF-MPG-DAT-001",
    "IF-MPG-SAF-001",
    "IF-MPG-SAF-002",
    "LC-MPG-001",
    "LC-MPG-002",
    "LC-MPG-003",
    "LC-MPG-004",
    "LC-MPG-005",
    "LC-MPG-006",
    "LC-MPG-007",
    "LC-MPG-008",
)

MPG_SAFETY_CASE_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored Boolean Fault-Tree minimal cut-set "
    "enumeration, exhaustive host state-space model check of MpgInterlockSupervisor, and live cross-register "
    "traceability audit for OCE-MPG-01 (AN-MPG-008A); never a certified ISO 13849 / IEC 61508 safety case, "
    "PE review, physical test record, or authorization to fabricate or operate hardware."
)

MPG_SAFETY_CASE_EXCLUSIONS = (
    "quantitative hardware failure-rate reliability certification (ISO 13849-1 PFHd / IEC 61508 SIL assessment)",
    "physical fault-insertion testing, hardware-in-the-loop safety-relay verification, and EMC/environmental trials",
    "human-factors ergonomics validation, site-specific emergency egress permitting, and AHJ/PE sign-off",
    "verification of physical PLC/MCU wiring or compiler toolchain qualification (model check covers Python host logic only)",
    "fabrication release, operational authorization, and commercial distribution",
)

MPG_SAFETY_CASE_LIMITATIONS = (
    "Boolean Fault-Tree minimal cut sets capture static structural redundancy and shared-cause overlaps without claiming measured component failure rates or certified CCF beta-factors.",
    "Order-1 structural/manufacturing single-point cut sets surfaced in TE-4 (bracing, welds/steel grade, slab anchors) cannot be mitigated by software and require qualified PE design and QC hold-point inspection.",
    "Exhaustive state-space model checking verifies properties of the host Python MpgInterlockSupervisor reference model (mirrored in firmware/mpg01/interlock_gate.hpp) and does not certify physical safety relays.",
    "Full cross-register closure confirms documentation traceability only; all 12 hazards remain Open, all 14 SRs remain proposed unverified, and all 20 QC gates remain unreleased templates.",
)


# ---------------------------------------------------------------------------
# Pillar 1: Exact Boolean Fault Tree AST, MOCUS Minimal Cut Sets & 2^n Proof
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BasicEvent:
    event_id: str
    label: str
    category: str  # "hydraulic", "mechanical", "electrical", "software", "structural", "procedural"
    linked_hazards: tuple[str, ...]
    linked_requirements: tuple[str, ...]
    linked_fmea: tuple[str, ...] = ()


@dataclass(frozen=True)
class FaultGate:
    gate_id: str
    op: str  # "OR" or "AND"
    label: str
    children: tuple[FaultGate | BasicEvent, ...]


@dataclass(frozen=True)
class TopEventSpec:
    top_event_id: str
    title: str
    linked_hazards: tuple[str, ...]
    root: FaultGate


FaultNode = FaultGate | BasicEvent


def collect_basic_events(node: FaultNode) -> dict[str, BasicEvent]:
    """Collect every distinct BasicEvent leaf reachable from a fault-tree node."""
    found: dict[str, BasicEvent] = {}

    def _walk(cur: FaultNode) -> None:
        if isinstance(cur, BasicEvent):
            prev = found.get(cur.event_id)
            if prev is not None and prev != cur:
                raise ConfigError(f"conflicting definitions for basic event {cur.event_id}")
            found[cur.event_id] = cur
            return
        if cur.op not in ("OR", "AND") or not cur.children:
            raise ConfigError(f"invalid fault gate {cur.gate_id}: op={cur.op!r}")
        for child in cur.children:
            _walk(child)

    _walk(node)
    return found


def _minimize_cut_sets(raw_sets: list[frozenset[str]]) -> tuple[frozenset[str], ...]:
    """Remove duplicate and non-minimal (superset) cut sets and return canonical order."""
    unique = sorted(set(raw_sets), key=lambda cs: (len(cs), sorted(cs)))
    minimal: list[frozenset[str]] = []
    for candidate in unique:
        if any(existing.issubset(candidate) for existing in minimal):
            continue
        minimal.append(candidate)
    return tuple(minimal)


def compute_minimal_cut_sets(node: FaultNode) -> tuple[frozenset[str], ...]:
    """Exact bottom-up MOCUS expansion + subsumption minimization of a monotone Boolean fault tree."""
    if isinstance(node, BasicEvent):
        return (frozenset((node.event_id,)),)
    if node.op == "OR":
        combined: list[frozenset[str]] = []
        for child in node.children:
            combined.extend(compute_minimal_cut_sets(child))
        return _minimize_cut_sets(combined)
    if node.op == "AND":
        acc: tuple[frozenset[str], ...] = (frozenset(),)
        for child in node.children:
            child_mcs = compute_minimal_cut_sets(child)
            products = [left | right for left in acc for right in child_mcs]
            acc = _minimize_cut_sets(products)
        return acc
    raise ConfigError(f"unsupported fault gate operator: {node.op!r}")


def evaluate_fault_tree(node: FaultNode, active_events: set[str] | frozenset[str]) -> bool:
    """Evaluate a fault-tree node for a given set of occurred basic events."""
    if isinstance(node, BasicEvent):
        return node.event_id in active_events
    if node.op == "OR":
        return any(evaluate_fault_tree(child, active_events) for child in node.children)
    if node.op == "AND":
        return all(evaluate_fault_tree(child, active_events) for child in node.children)
    raise ConfigError(f"unsupported fault gate operator: {node.op!r}")


def verify_mcs_truth_table(
    node: FaultNode,
    minimal_cut_sets: tuple[frozenset[str], ...],
    *,
    max_exact_vars: int = 14,
) -> dict[str, Any]:
    """Independently verify exact logical equivalence between fault tree and minimized MCS DNF over all 2^n assignments."""
    event_ids = sorted(collect_basic_events(node))
    n_vars = len(event_ids)
    if n_vars > max_exact_vars:
        raise ConfigError(f"fault tree has {n_vars} basic events exceeding exact truth-table cap {max_exact_vars}")
    total_combos = 1 << n_vars
    mismatches = 0
    for mask in range(total_combos):
        active = frozenset(event_ids[idx] for idx in range(n_vars) if (mask >> idx) & 1)
        tree_val = evaluate_fault_tree(node, active)
        dnf_val = any(cs.issubset(active) for cs in minimal_cut_sets)
        if tree_val != dnf_val:
            mismatches += 1
    return {
        "basicEventCount": n_vars,
        "truthTableCombinationsChecked": total_combos,
        "truthTableMismatches": mismatches,
        "truthTableExactMatch": mismatches == 0,
    }


def build_mpg01_fault_trees() -> tuple[TopEventSpec, ...]:
    """Build the four canonical OCE-MPG-01 catastrophic fault trees mapped strictly to hardware/mpg01/ registers."""
    # TE-1 basic events (Unintended elevated pallet drop / under-pallet crush)
    be_hose_burst = BasicEvent(
        "BE_HOSE_BURST",
        "High-pressure hydraulic lift hose or fitting rupture during loaded cycle",
        "hydraulic",
        ("HZ-MPG-001", "HZ-MPG-006"),
        ("SR-MPG-001", "SR-MPG-010"),
        ("FMEA-MPG-01",),
    )
    be_cyl_seal = BasicEvent(
        "BE_CYL_SEAL_BLOWOUT",
        "2:1 hydraulic lift cylinder piston seal blowout causing internal bypass",
        "hydraulic",
        ("HZ-MPG-001", "HZ-MPG-005"),
        ("SR-MPG-001", "SR-MPG-010"),
        ("FMEA-MPG-01",),
    )
    be_lift_chain = BasicEvent(
        "BE_LIFT_CHAIN_FRACTURE",
        "2:1 vertical ANSI #80 lift chain tensile/fatigue fracture (bypasses cylinder CBV)",
        "mechanical",
        ("HZ-MPG-001", "HZ-MPG-007"),
        ("SR-MPG-002", "SR-MPG-012"),
        ("FMEA-MPG-06",),
    )
    be_rod_buckle = BasicEvent(
        "BE_ROD_BUCKLE_SKEW",
        "Extended lift cylinder rod buckling or synchronized-lift skew bind failure",
        "hydraulic",
        ("HZ-MPG-001", "HZ-MPG-005"),
        ("SR-MPG-001", "SR-MPG-008"),
        ("FMEA-MPG-04",),
    )
    be_cbv_fail = BasicEvent(
        "BE_CBV_POPPET_CONTAM",
        "Port-mounted pilot counterbalance valve stuck open by oil contamination",
        "hydraulic",
        ("HZ-MPG-001", "HZ-MPG-005"),
        ("SR-MPG-001", "SR-MPG-010"),
        ("FMEA-MPG-02",),
    )
    be_pawl_bind = BasicEvent(
        "BE_PAWL_SPRING_BIND",
        "Passive mechanical drop-latch pawl binds retracted (cold grease/debris)",
        "mechanical",
        ("HZ-MPG-001",),
        ("SR-MPG-002",),
        ("FMEA-MPG-03",),
    )
    be_pawl_shear = BasicEvent(
        "BE_PAWL_SHEAR_OVERLOAD",
        "Mechanical drop-latch pawl or rack slot shears under LC-MPG-007 arrest impact",
        "mechanical",
        ("HZ-MPG-001",),
        ("SR-MPG-002",),
        ("FMEA-MPG-03",),
    )
    be_latch_solenoid = BasicEvent(
        "BE_LATCH_SOLENOID_UNINTENDED_ENERGIZE",
        "Latch release solenoid held energized during fault (safety relay fail to drop)",
        "electrical",
        ("HZ-MPG-001", "HZ-MPG-009"),
        ("SR-MPG-002", "SR-MPG-004"),
        ("FMEA-MPG-03", "FMEA-MPG-09"),
    )
    be_loto_no_prop = BasicEvent(
        "BE_LOTO_BYPASS_NO_PROP",
        "Technician enters beneath elevated pallet without rated mechanical service props or LOTO",
        "procedural",
        ("HZ-MPG-010",),
        ("SR-MPG-011", "SR-MPG-013"),
        ("FMEA-MPG-03",),
    )
    be_stored_energy = BasicEvent(
        "BE_STORED_ENERGY_RELEASE",
        "Stored hydraulic or gravitational energy releases during maintenance access",
        "hydraulic",
        ("HZ-MPG-010", "HZ-MPG-006"),
        ("SR-MPG-011", "SR-MPG-013"),
        ("FMEA-MPG-01", "FMEA-MPG-02"),
    )

    te1 = TopEventSpec(
        top_event_id="TE-1",
        title="Unintended Drop of Elevated Vehicle Pallet or Under-Pallet Crush",
        linked_hazards=("HZ-MPG-001", "HZ-MPG-005", "HZ-MPG-007", "HZ-MPG-010"),
        root=FaultGate(
            "G1_TOP",
            "OR",
            "Elevated pallet drop during operation or maintenance",
            (
                FaultGate(
                    "G1_ACTIVE_DROP",
                    "AND",
                    "Active suspended load drop past hydraulic and passive mechanical barriers",
                    (
                        FaultGate(
                            "G1A_PRIMARY_LOSS",
                            "OR",
                            "Primary vertical lift support loss",
                            (be_hose_burst, be_cyl_seal, be_lift_chain, be_rod_buckle),
                        ),
                        FaultGate(
                            "G1B_HYD_HOLD_BYPASS_OR_FAIL",
                            "OR",
                            "Hydraulic load-holding barrier failed or bypassed by chain break",
                            (be_cbv_fail, be_lift_chain),
                        ),
                        FaultGate(
                            "G1C_PASSIVE_LATCH_FAIL",
                            "OR",
                            "Passive mechanical drop-latch arrest barrier fails",
                            (be_pawl_bind, be_pawl_shear, be_latch_solenoid),
                        ),
                    ),
                ),
                FaultGate(
                    "G1_MAINT_CRUSH",
                    "AND",
                    "Maintenance under-pallet crush without props/LOTO",
                    (be_loto_no_prop, be_stored_energy),
                ),
            ),
        ),
    )

    # TE-2 basic events (Shuttle pinch/crush with person in bay)
    be_person_in_bay = BasicEvent(
        "BE_PERSON_IN_BAY",
        "Person enters active ground shuttle or vertical transfer bay envelope",
        "procedural",
        ("HZ-MPG-002",),
        ("SR-MPG-005",),
        ("FMEA-MPG-08",),
    )
    be_curtain_fail = BasicEvent(
        "BE_CURTAIN_BLIND_OR_DEFEATED",
        "Entry optical light curtain blinded, misaligned, or defeated",
        "electrical",
        ("HZ-MPG-002",),
        ("SR-MPG-005",),
        ("FMEA-MPG-08",),
    )
    be_estop_not_hit = BasicEvent(
        "BE_ESTOP_NOT_ACTUATED",
        "Dual-channel manual E-stop not actuated before hazardous shuttle pinch",
        "procedural",
        ("HZ-MPG-002", "HZ-MPG-009"),
        ("SR-MPG-004",),
        ("FMEA-MPG-09",),
    )
    be_relay_ccf = BasicEvent(
        "BE_SAFETY_RELAY_KM1_KM2_COMMON_CAUSE",
        "Common-cause failure welding both series contactors KM1 and KM2 or defeating EDM",
        "electrical",
        ("HZ-MPG-002", "HZ-MPG-009"),
        ("SR-MPG-004", "SR-MPG-007"),
        ("FMEA-MPG-09",),
    )
    be_vfd_spurious = BasicEvent(
        "BE_PLC_OR_VFD_SPURIOUS_START",
        "Non-safety PLC/VFD or research software issues spurious shuttle start or runaway",
        "software",
        ("HZ-MPG-002", "HZ-MPG-009", "HZ-MPG-012"),
        ("SR-MPG-006", "SR-MPG-007"),
        ("FMEA-MPG-07", "FMEA-MPG-10"),
    )
    be_maint_jumper = BasicEvent(
        "BE_MAINT_SAFETY_BYPASS_JUMPER_LEFT_IN",
        "Temporary maintenance bypass jumper left across hardwired safety chain",
        "procedural",
        ("HZ-MPG-002", "HZ-MPG-010"),
        ("SR-MPG-013",),
        ("FMEA-MPG-09",),
    )

    te2 = TopEventSpec(
        top_event_id="TE-2",
        title="Horizontal Shuttle Pinch or Crush with Person Inside Bay",
        linked_hazards=("HZ-MPG-002", "HZ-MPG-009", "HZ-MPG-010", "HZ-MPG-012"),
        root=FaultGate(
            "G2_TOP",
            "AND",
            "Person in bay concurrent with uninhibited hazardous shuttle motion",
            (
                be_person_in_bay,
                FaultGate(
                    "G2_UNINHIBITED_MOTION",
                    "OR",
                    "Shuttle motion not inhibited by independent protective chain",
                    (
                        FaultGate(
                            "G2A_CURTAIN_AND_ESTOP",
                            "AND",
                            "Entry light curtain fails and E-stop not actuated",
                            (be_curtain_fail, be_estop_not_hit),
                        ),
                        FaultGate(
                            "G2B_RELAY_CCF_AND_START",
                            "AND",
                            "Dual-contactor CCF concurrent with spurious VFD/PLC start",
                            (be_relay_ccf, be_vfd_spurious),
                        ),
                        be_maint_jumper,
                    ),
                ),
            ),
        ),
    )

    # TE-3 basic events (Vehicle-to-vehicle collision during simultaneous or out-of-order motion)
    be_plc_bug = BasicEvent(
        "BE_PLC_SEQUENCER_BUG",
        "Ordinary puzzle-sequencing PLC logic commands upper descent over occupied ground bay",
        "software",
        ("HZ-MPG-003",),
        ("SR-MPG-003", "SR-MPG-007"),
        ("FMEA-MPG-10",),
    )
    be_research_sw = BasicEvent(
        "BE_RESEARCH_SOFTWARE_FAULT",
        "Non-safety research software or vision occupancy error requests illegal move",
        "software",
        ("HZ-MPG-003", "HZ-MPG-012"),
        ("SR-MPG-007",),
        ("FMEA-MPG-10",),
    )
    be_occ_stuck = BasicEvent(
        "BE_OCCUPANCY_SWITCH_STUCK_CLEAR",
        "Ground transfer bay occupancy proximity switch stuck false-clear without discordance trip",
        "electrical",
        ("HZ-MPG-003",),
        ("SR-MPG-003", "SR-MPG-006"),
        ("FMEA-MPG-07", "FMEA-MPG-10"),
    )
    be_mutex_fail = BasicEvent(
        "BE_HARDWIRED_MUTEX_RELAY_FAIL",
        "Independent hardwired lift-vs-shuttle mutual-exclusion relay fails closed",
        "electrical",
        ("HZ-MPG-003",),
        ("SR-MPG-003", "SR-MPG-007"),
        ("FMEA-MPG-10",),
    )

    te3 = TopEventSpec(
        top_event_id="TE-3",
        title="Vehicle-to-Vehicle Collision (Upper Pallet Descent onto Occupied Ground Bay)",
        linked_hazards=("HZ-MPG-003", "HZ-MPG-012"),
        root=FaultGate(
            "G3_TOP",
            "AND",
            "Illegal move command bypasses independent hardwired mutual exclusion",
            (
                FaultGate(
                    "G3A_COMMAND_ERROR",
                    "OR",
                    "Non-safety sequencing or research software commands conflicting motion",
                    (be_plc_bug, be_research_sw),
                ),
                FaultGate(
                    "G3B_HARDWIRED_BARRIER_FAIL",
                    "OR",
                    "Independent hardwired occupancy/mutual-exclusion barrier fails",
                    (be_occ_stuck, be_mutex_fail),
                ),
            ),
        ),
    )

    # TE-4 basic events (Structural gantry collapse / anchor pullout — honest order-1 single points!)
    be_no_bracing = BasicEvent(
        "BE_OMITTED_DIAGONAL_BRACING",
        "Omitted or improperly bolted diagonal cross-bracing causing sway collapse (AN-MPG-006A)",
        "structural",
        ("HZ-MPG-004",),
        ("SR-MPG-008",),
        ("FMEA-MPG-04",),
    )
    be_weld_defect = BasicEvent(
        "BE_CRITICAL_WELD_OR_STEEL_GRADE_DEFECT",
        "Latent critical column/baseplate weld fracture or unverified steel grade (PFMEA/QC)",
        "structural",
        ("HZ-MPG-004", "HZ-MPG-011"),
        ("SR-MPG-008", "SR-MPG-009", "SR-MPG-014"),
        (),
    )
    be_anchor_slab = BasicEvent(
        "BE_ANCHOR_OR_SLAB_PUNCHING_FAILURE",
        "Baseplate anchor pullout or concrete slab punching-shear failure under overturning (LC-MPG-008)",
        "structural",
        ("HZ-MPG-004",),
        ("SR-MPG-008", "SR-MPG-014"),
        ("FMEA-MPG-08",),
    )
    be_overweight_veh = BasicEvent(
        "BE_OVERWEIGHT_VEHICLE_ENTRY",
        "Vehicle exceeding 2200 kg payload target enters pallet deck (HZ-MPG-008)",
        "procedural",
        ("HZ-MPG-004", "HZ-MPG-008"),
        ("SR-MPG-005", "SR-MPG-008"),
        ("FMEA-MPG-08",),
    )
    be_load_cell_fail = BasicEvent(
        "BE_LOAD_CELL_LOCKOUT_FAIL",
        "Entry gross-weight load-cell lockout fails to inhibit lift permissive",
        "electrical",
        ("HZ-MPG-008",),
        ("SR-MPG-005",),
        ("FMEA-MPG-08",),
    )

    te4 = TopEventSpec(
        top_event_id="TE-4",
        title="Structural Gantry Sway Collapse, Weld Fracture, or Anchor Pullout",
        linked_hazards=("HZ-MPG-004", "HZ-MPG-008", "HZ-MPG-011"),
        root=FaultGate(
            "G4_TOP",
            "OR",
            "Single-point primary structural/fabrication defects or undetected severe overload",
            (
                be_no_bracing,
                be_weld_defect,
                be_anchor_slab,
                FaultGate(
                    "G4D_UNDETECTED_OVERLOAD",
                    "AND",
                    "Overweight vehicle admitted past entry load-cell lockout",
                    (be_overweight_veh, be_load_cell_fail),
                ),
            ),
        ),
    )

    return (te1, te2, te3, te4)


def analyze_fault_trees(
    *,
    valid_hz_ids: set[str],
    valid_sr_ids: set[str],
    valid_fmea_ids: set[str],
) -> dict[str, Any]:
    """Run MOCUS minimal cut-set enumeration & exact 2^n truth-table verification on TE-1..TE-4."""
    specs = build_mpg01_fault_trees()
    top_events_out: dict[str, Any] = {}
    all_tt_verified = True
    total_mcs = 0
    total_order1 = 0
    total_tt_combos = 0
    hw_interlock_min_order = 999

    for spec in specs:
        events = collect_basic_events(spec.root)
        # Verify every register cross-reference inside the fault tree exists live
        for h_id in spec.linked_hazards:
            if h_id not in valid_hz_ids:
                raise ConfigError(f"{spec.top_event_id} references unknown hazard ID {h_id}")
        for ev in events.values():
            for h_id in ev.linked_hazards:
                if h_id not in valid_hz_ids:
                    raise ConfigError(f"{ev.event_id} references unknown hazard ID {h_id}")
            for s_id in ev.linked_requirements:
                if s_id not in valid_sr_ids:
                    raise ConfigError(f"{ev.event_id} references unknown SR ID {s_id}")
            for f_id in ev.linked_fmea:
                if f_id not in valid_fmea_ids:
                    raise ConfigError(f"{ev.event_id} references unknown FMEA ID {f_id}")

        mcs = compute_minimal_cut_sets(spec.root)
        tt = verify_mcs_truth_table(spec.root, mcs)
        all_tt_verified = all_tt_verified and bool(tt["truthTableExactMatch"])
        total_tt_combos += int(tt["truthTableCombinationsChecked"])

        counts_by_order = {
            "order1": sum(1 for cs in mcs if len(cs) == 1),
            "order2": sum(1 for cs in mcs if len(cs) == 2),
            "order3": sum(1 for cs in mcs if len(cs) == 3),
            "order4Plus": sum(1 for cs in mcs if len(cs) >= 4),
        }
        min_order = min(len(cs) for cs in mcs) if mcs else 0
        order1_sets = [sorted(cs)[0] for cs in mcs if len(cs) == 1]
        total_mcs += len(mcs)
        total_order1 += len(order1_sets)
        if spec.top_event_id in ("TE-1", "TE-2", "TE-3"):
            hw_interlock_min_order = min(hw_interlock_min_order, min_order)

        # Structural participation count (number of minimal cut sets containing each basic event)
        part_counts: dict[str, int] = {eid: 0 for eid in sorted(events)}
        for cs in mcs:
            for eid in cs:
                part_counts[eid] += 1
        participation = [
            {
                "eventId": eid,
                "label": events[eid].label,
                "category": events[eid].category,
                "minimalCutSetCount": part_counts[eid],
            }
            for eid in sorted(events)
        ]

        top_events_out[spec.top_event_id] = {
            "topEventId": spec.top_event_id,
            "title": spec.title,
            "linkedHazards": list(spec.linked_hazards),
            "basicEventCount": len(events),
            "minimalCutSetCount": len(mcs),
            "minimumCutSetOrder": min_order,
            "hasSinglePointOrder1Failure": len(order1_sets) > 0,
            "order1SinglePointEvents": order1_sets,
            "cutSetCountsByOrder": counts_by_order,
            "truthTableVerification": tt,
            "minimalCutSets": [sorted(cs) for cs in mcs],
            "basicEventParticipation": participation,
        }

    return {
        "method": "EXACT_BOOLEAN_MOCUS_WITH_2_TO_N_TRUTH_TABLE_EQUIVALENCE_PROOF",
        "summary": {
            "topEventsEvaluated": len(specs),
            "totalMinimalCutSets": total_mcs,
            "totalTruthTableCombinationsVerified": total_tt_combos,
            "allTopEventsTruthTableVerified": all_tt_verified,
            "hardwareInterlockTopEventsMinCutSetOrder": hw_interlock_min_order,
            "zeroSinglePointsInInterlockedTopEventsTe1ToTe3": (
                all(not top_events_out[tid]["hasSinglePointOrder1Failure"] for tid in ("TE-1", "TE-2", "TE-3"))
            ),
            "structuralSinglePointOrder1CutSetsSurfacedInTe4": len(top_events_out["TE-4"]["order1SinglePointEvents"]),
            "totalOrder1SinglePointCutSetsAcrossAllTopEvents": total_order1,
        },
        "topEvents": top_events_out,
    }


# ---------------------------------------------------------------------------
# Pillar 2: Exhaustive Bounded State-Space Model Checking of MpgInterlockSupervisor
# ---------------------------------------------------------------------------

_FAULT_BIT_SPECS: tuple[tuple[str, str], ...] = (
    ("estop_active", InterlockReason.ESTOP_TRIPPED.value),
    ("light_curtain_breached", InterlockReason.LIGHT_CURTAIN_BREACH.value),
    ("latch_fault", InterlockReason.LATCH_FAULT.value),
    ("hydraulic_pressure_drop", InterlockReason.HYDRAULIC_PRESSURE_DROP.value),
    ("limit_switch_fault", InterlockReason.LIMIT_SWITCH_FAULT.value),
    ("slack_chain_fault", InterlockReason.SLACK_CHAIN_FAULT.value),
)


def _fault_kwargs_from_mask(mask: int) -> dict[str, bool]:
    return {field: bool((mask >> idx) & 1) for idx, (field, _) in enumerate(_FAULT_BIT_SPECS)}


def _expected_reasons_from_mask(mask: int) -> set[str]:
    return {reason for idx, (_, reason) in enumerate(_FAULT_BIT_SPECS) if (mask >> idx) & 1}


def _make_supervisor_in_state(
    cfg: MpgSimConfig,
    target_state: MpgSupervisorState,
    *,
    supervisor_cls: type[MpgInterlockSupervisor],
    valid_lift: PlannedMove,
    base_grid: tuple[tuple[str | None, ...], ...],
) -> MpgInterlockSupervisor:
    sup = supervisor_cls(cfg)
    if target_state is MpgSupervisorState.DISABLED:
        return sup
    sup.arm(motion_command_active=False)
    if target_state is MpgSupervisorState.ARMED:
        return sup
    if target_state is MpgSupervisorState.INHIBITED:
        sup.evaluate_move(
            grid=base_grid,
            move=valid_lift,
            oil_temp_c=cfg.oil_temp_inhibit_c + 1.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3500.0,
        )
        return sup
    if target_state is MpgSupervisorState.FAULT_LATCHED:
        sup.evaluate_move(
            grid=base_grid,
            move=valid_lift,
            oil_temp_c=30.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3500.0,
            estop_active=True,
        )
        return sup
    raise ConfigError(f"unsupported target state {target_state}")


def run_interlock_model_check(
    cfg: MpgSimConfig,
    *,
    supervisor_cls: type[MpgInterlockSupervisor] = MpgInterlockSupervisor,
) -> dict[str, Any]:
    """Exhaustively model-check MpgInterlockSupervisor across 7 universal safety invariants (INV-01..INV-07)."""
    # Canonical 2L x 3B grid: (0,0) empty transfer bay, (0,1)&(0,2) occupied, (1,0)&(1,1)&(1,2) occupied
    base_grid: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01", "PAL_02"),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    valid_shuttle = PlannedMove("PAL_01", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 16.89)
    valid_lift_down = PlannedMove("PAL_10", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 36.12)
    illegal_occupied_dest_lift = PlannedMove("PAL_11", MoveKind.LIFT_DOWN, (1, 1), (0, 1), 36.12)
    illegal_occupied_dest_shuttle = PlannedMove("PAL_02", MoveKind.SHUTTLE_LEFT, (0, 2), (0, 1), 16.89)
    illegal_empty_source = PlannedMove("PAL_NONE", MoveKind.SHUTTLE_RIGHT, (0, 0), (0, 1), 16.89)
    illegal_upper_slide = PlannedMove("PAL_11", MoveKind.SHUTTLE_LEFT, (1, 1), (1, 0), 16.89)
    illegal_oob_move = PlannedMove("PAL_10", MoveKind.LIFT_UP, (1, 0), (2, 0), 36.12)

    all_move_cases: tuple[tuple[str, PlannedMove, set[int] | None], ...] = (
        ("valid_shuttle", valid_shuttle, None),
        ("valid_lift_down", valid_lift_down, None),
        ("illegal_occupied_dest_lift", illegal_occupied_dest_lift, None),
        ("illegal_occupied_dest_shuttle", illegal_occupied_dest_shuttle, None),
        ("illegal_empty_source", illegal_empty_source, None),
        ("illegal_upper_slide", illegal_upper_slide, None),
        ("illegal_shuttle_active_vert_bay", valid_shuttle, {0}),
        ("illegal_oob_move", illegal_oob_move, None),
    )

    invariants: list[dict[str, Any]] = []
    total_transitions = 0
    total_counterexamples = 0

    def _record(inv_id: str, title: str, srs: tuple[str, ...], checked: int, counterexamples: list[str]) -> None:
        nonlocal total_transitions, total_counterexamples
        total_transitions += checked
        total_counterexamples += len(counterexamples)
        invariants.append(
            {
                "invariantId": inv_id,
                "title": title,
                "linkedRequirements": list(srs),
                "transitionsChecked": checked,
                "counterexamplesCount": len(counterexamples),
                "passed": len(counterexamples) == 0,
                "sampleCounterexamples": counterexamples[:3],
            }
        )

    # INV-01: Any active protective fault (all 63 non-zero masks x 4 initial states x 8 move cases = 2016 transitions)
    inv1_checked = 0
    inv1_ce: list[str] = []
    for init_state in (
        MpgSupervisorState.DISABLED,
        MpgSupervisorState.ARMED,
        MpgSupervisorState.INHIBITED,
        MpgSupervisorState.FAULT_LATCHED,
    ):
        for mask in range(1, 64):
            fkw = _fault_kwargs_from_mask(mask)
            exp_reasons = _expected_reasons_from_mask(mask)
            for mlabel, mv, act_vb in all_move_cases:
                sup = _make_supervisor_in_state(
                    cfg, init_state, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
                )
                dec = sup.evaluate_move(
                    grid=base_grid,
                    move=mv,
                    oil_temp_c=30.0,
                    active_lift_bays=0,
                    active_hpu_power_w=0.0,
                    requested_move_hpu_power_w=3500.0,
                    active_vertical_bays=act_vb,
                    **fkw,
                )
                inv1_checked += 1
                if dec.permitted or dec.state is not MpgSupervisorState.FAULT_LATCHED or not exp_reasons.issubset(dec.reasons):
                    inv1_ce.append(f"state={init_state.value},mask={mask},move={mlabel}->perm={dec.permitted},st={dec.state.value}")
                if fkw["hydraulic_pressure_drop"] and dec.required_arrest_drop_m <= 0.0:
                    inv1_ce.append(f"hyd_drop_zero_arrest:state={init_state.value},mask={mask}")
    _record(
        "INV-01",
        "Fail-closed FAULT_LATCHED across all 63 non-zero protective fault masks, 4 states & 8 move classes",
        ("SR-MPG-001", "SR-MPG-002", "SR-MPG-004", "SR-MPG-005", "SR-MPG-006", "SR-MPG-012"),
        inv1_checked,
        inv1_ce,
    )

    # INV-02: Zero automatic restart after any latched fault clears (63 masks x 3 actions = 189 transitions)
    inv2_checked = 0
    inv2_ce: list[str] = []
    for mask in range(1, 64):
        sup = _make_supervisor_in_state(
            cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
        )
        sup.evaluate_move(
            grid=base_grid,
            move=valid_shuttle,
            oil_temp_c=30.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=0.0,
            **_fault_kwargs_from_mask(mask),
        )
        for mv in (valid_shuttle, valid_lift_down):
            dec_clr = sup.evaluate_move(
                grid=base_grid,
                move=mv,
                oil_temp_c=30.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3500.0,
            )
            inv2_checked += 1
            if dec_clr.permitted or dec_clr.state is not MpgSupervisorState.FAULT_LATCHED:
                inv2_ce.append(f"auto_restart_move:mask={mask},mv={mv.move_kind.value}->perm={dec_clr.permitted},st={dec_clr.state.value}")
        dec_arm = sup.arm(motion_command_active=False)
        inv2_checked += 1
        if dec_arm.permitted or dec_arm.state is not MpgSupervisorState.FAULT_LATCHED:
            inv2_ce.append(f"arm_from_fault:mask={mask}->perm={dec_arm.permitted},st={dec_arm.state.value}")
    _record(
        "INV-02",
        "Zero automatic restart after fault clears and no direct arm() bypass from FAULT_LATCHED",
        ("SR-MPG-004", "SR-MPG-007"),
        inv2_checked,
        inv2_ce,
    )

    # INV-03: Safe reset discipline across all 64 fault masks x 2 motion_command_active values = 128 + post-reset move = 129
    inv3_checked = 0
    inv3_ce: list[str] = []
    for mask in range(64):
        fkw = _fault_kwargs_from_mask(mask)
        for cmd_active in (False, True):
            sup = _make_supervisor_in_state(
                cfg, MpgSupervisorState.FAULT_LATCHED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
            )
            dec = sup.reset(motion_command_active=cmd_active, **fkw)
            inv3_checked += 1
            if mask != 0:
                if (
                    dec.permitted
                    or dec.state is not MpgSupervisorState.FAULT_LATCHED
                    or InterlockReason.RESET_CAUSE_ACTIVE.value not in dec.reasons
                ):
                    inv3_ce.append(f"reset_active_cause:mask={mask},cmd={cmd_active}->perm={dec.permitted},st={dec.state.value}")
            elif cmd_active:
                if (
                    dec.permitted
                    or dec.state is not MpgSupervisorState.FAULT_LATCHED
                    or InterlockReason.RESET_REQUIRES_ZERO.value not in dec.reasons
                ):
                    inv3_ce.append(f"reset_nonzero_cmd->perm={dec.permitted},st={dec.state.value}")
            else:
                if (
                    not dec.permitted
                    or dec.state is not MpgSupervisorState.DISABLED
                    or InterlockReason.RESET_COMPLETE.value not in dec.reasons
                ):
                    inv3_ce.append(f"clean_reset_failed->perm={dec.permitted},st={dec.state.value}")
                # Post-reset state MUST be DISABLED, blocking motion until explicit arm()
                dec_post = sup.evaluate_move(
                    grid=base_grid,
                    move=valid_shuttle,
                    oil_temp_c=30.0,
                    active_lift_bays=0,
                    active_hpu_power_w=0.0,
                    requested_move_hpu_power_w=0.0,
                )
                inv3_checked += 1
                if dec_post.permitted or dec_post.state is not MpgSupervisorState.DISABLED:
                    inv3_ce.append(f"post_reset_permitted_without_arm->perm={dec_post.permitted},st={dec_post.state.value}")
    _record(
        "INV-03",
        "Manual reset rejected on any active fault or nonzero command; clean reset lands in DISABLED",
        ("SR-MPG-004", "SR-MPG-007"),
        inv3_checked,
        inv3_ce,
    )

    # INV-04: Arm requires zero motion command from DISABLED
    inv4_checked = 0
    inv4_ce: list[str] = []
    sup_arm = supervisor_cls(cfg)
    d_bad = sup_arm.arm(motion_command_active=True)
    inv4_checked += 1
    if d_bad.permitted or d_bad.state is not MpgSupervisorState.DISABLED or InterlockReason.ARM_REQUIRES_ZERO.value not in d_bad.reasons:
        inv4_ce.append(f"arm_with_cmd->perm={d_bad.permitted},st={d_bad.state.value}")
    d_mv_dis = sup_arm.evaluate_move(
        grid=base_grid, move=valid_shuttle, oil_temp_c=30.0, active_lift_bays=0, active_hpu_power_w=0.0, requested_move_hpu_power_w=0.0
    )
    inv4_checked += 1
    if d_mv_dis.permitted or d_mv_dis.state is not MpgSupervisorState.DISABLED:
        inv4_ce.append(f"move_while_disabled->perm={d_mv_dis.permitted}")
    d_ok = sup_arm.arm(motion_command_active=False)
    inv4_checked += 1
    if not d_ok.permitted or d_ok.state is not MpgSupervisorState.ARMED:
        inv4_ce.append(f"clean_arm->perm={d_ok.permitted},st={d_ok.state.value}")
    for mv_ok in (valid_shuttle, valid_lift_down):
        d_go = sup_arm.evaluate_move(
            grid=base_grid, move=mv_ok, oil_temp_c=30.0, active_lift_bays=0, active_hpu_power_w=0.0, requested_move_hpu_power_w=3500.0
        )
        inv4_checked += 1
        if not d_go.permitted or d_go.state is not MpgSupervisorState.ARMED:
            inv4_ce.append(f"valid_move_armed_blocked:{mv_ok.move_kind.value}")
    _record(
        "INV-04",
        "Arm requires zero command; DISABLED blocks motion; clean ARMED permits valid moves",
        ("SR-MPG-004", "SR-MPG-007"),
        inv4_checked,
        inv4_ce,
    )

    # INV-05: Hardwired mutual exclusion blocks all 6 illegal move geometries across all 4 states + occupied-dest across 64 masks
    inv5_checked = 0
    inv5_ce: list[str] = []
    illegal_moves = all_move_cases[2:]
    for init_state in (
        MpgSupervisorState.DISABLED,
        MpgSupervisorState.ARMED,
        MpgSupervisorState.INHIBITED,
        MpgSupervisorState.FAULT_LATCHED,
    ):
        for mlabel, mv, act_vb in illegal_moves:
            sup = _make_supervisor_in_state(
                cfg, init_state, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
            )
            dec = sup.evaluate_move(
                grid=base_grid,
                move=mv,
                oil_temp_c=30.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3500.0,
                active_vertical_bays=act_vb,
            )
            inv5_checked += 1
            if (
                dec.permitted
                or dec.state is not MpgSupervisorState.FAULT_LATCHED
                or InterlockReason.MUTUAL_EXCLUSION_BLOCK.value not in dec.reasons
            ):
                inv5_ce.append(f"mutex_miss:state={init_state.value},move={mlabel}->perm={dec.permitted},reasons={dec.reasons}")
    # Also verify HZ-MPG-003 occupied-dest descent across all 64 fault masks from ARMED
    for mask in range(64):
        sup = _make_supervisor_in_state(
            cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
        )
        dec = sup.evaluate_move(
            grid=base_grid,
            move=illegal_occupied_dest_lift,
            oil_temp_c=30.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3500.0,
            **_fault_kwargs_from_mask(mask),
        )
        inv5_checked += 1
        if (
            dec.permitted
            or dec.state is not MpgSupervisorState.FAULT_LATCHED
            or InterlockReason.MUTUAL_EXCLUSION_BLOCK.value not in dec.reasons
        ):
            inv5_ce.append(f"hz003_mask={mask}->perm={dec.permitted},reasons={dec.reasons}")
    _record(
        "INV-05",
        "Hardwired mutual exclusion blocks all illegal grid/occupancy/active-vertical-bay moves (HZ-MPG-003)",
        ("SR-MPG-003", "SR-MPG-006", "SR-MPG-007"),
        inv5_checked,
        inv5_ce,
    )

    # INV-06: Thermal oil hysteresis (65 C inhibit / 60 C resume), HPU sequential cap, and invalid telemetry fail-closed
    inv6_checked = 0
    inv6_ce: list[str] = []
    sup_th = _make_supervisor_in_state(
        cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
    )
    hyst_seq = (
        (55.0, True, MpgSupervisorState.ARMED, InterlockReason.OK.value),
        (65.0, False, MpgSupervisorState.INHIBITED, InterlockReason.OIL_OVERTEMP_INHIBIT.value),
        (62.5, False, MpgSupervisorState.INHIBITED, InterlockReason.OIL_OVERTEMP_INHIBIT.value),
        (60.0, True, MpgSupervisorState.ARMED, InterlockReason.OK.value),
        (62.5, True, MpgSupervisorState.ARMED, InterlockReason.OK.value),
        (65.0, False, MpgSupervisorState.INHIBITED, InterlockReason.OIL_OVERTEMP_INHIBIT.value),
    )
    for temp_c, exp_perm, exp_st, exp_r in hyst_seq:
        dec = sup_th.evaluate_move(
            grid=base_grid,
            move=valid_lift_down,
            oil_temp_c=temp_c,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3500.0,
        )
        inv6_checked += 1
        if dec.permitted != exp_perm or dec.state is not exp_st or exp_r not in dec.reasons:
            inv6_ce.append(f"hyst_T={temp_c}->perm={dec.permitted},st={dec.state.value},r={dec.reasons}")

    # HPU power cap and concurrent lift bay deferral
    for act_bays, act_w, req_w in ((1, 0.0, 3500.0), (0, 6000.0, 5000.0)):
        sup_hpu = _make_supervisor_in_state(
            cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
        )
        dec = sup_hpu.evaluate_move(
            grid=base_grid,
            move=valid_lift_down,
            oil_temp_c=30.0,
            active_lift_bays=act_bays,
            active_hpu_power_w=act_w,
            requested_move_hpu_power_w=req_w,
        )
        inv6_checked += 1
        if dec.permitted or dec.state is not MpgSupervisorState.INHIBITED or InterlockReason.HPU_POWER_CAP_DEFER.value not in dec.reasons:
            inv6_ce.append(f"hpu_cap:bays={act_bays},w={act_w}+{req_w}->perm={dec.permitted},r={dec.reasons}")

    # Invalid/non-finite/negative/bool telemetry fail-closed to FAULT_LATCHED
    bad_telem_cases: tuple[tuple[Any, Any, Any, Any], ...] = (
        (float("nan"), 0, 0.0, 3500.0),
        (float("inf"), 0, 0.0, 3500.0),
        (True, 0, 0.0, 3500.0),
        (30.0, -1, 0.0, 3500.0),
        (30.0, True, 0.0, 3500.0),
        (30.0, 0, -1.0, 3500.0),
        (30.0, 0, float("nan"), 3500.0),
        (30.0, 0, 0.0, -5.0),
        (30.0, 0, 0.0, float("inf")),
    )
    for t_val, b_val, aw_val, rw_val in bad_telem_cases:
        sup_bt = _make_supervisor_in_state(
            cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
        )
        dec = sup_bt.evaluate_move(
            grid=base_grid,
            move=valid_lift_down,
            oil_temp_c=t_val,
            active_lift_bays=b_val,
            active_hpu_power_w=aw_val,
            requested_move_hpu_power_w=rw_val,
        )
        inv6_checked += 1
        if (
            dec.permitted
            or dec.state is not MpgSupervisorState.FAULT_LATCHED
            or InterlockReason.LIMIT_SWITCH_FAULT.value not in dec.reasons
        ):
            inv6_ce.append(f"bad_telem:({t_val},{b_val},{aw_val},{rw_val})->perm={dec.permitted},st={dec.state.value}")
    _record(
        "INV-06",
        "Thermal oil hysteresis (65/60 C), sequential HPU cap deferral, and fail-closed invalid telemetry",
        ("SR-MPG-003", "SR-MPG-010"),
        inv6_checked,
        inv6_ce,
    )

    # INV-07: Vehicle envelope exact inclusive bounds & fail-closed rejection (11 vectors)
    inv7_checked = 0
    inv7_ce: list[str] = []
    sup_env = _make_supervisor_in_state(
        cfg, MpgSupervisorState.ARMED, supervisor_cls=supervisor_cls, valid_lift=valid_lift_down, base_grid=base_grid
    )
    env_vectors: tuple[tuple[str, VehicleSpec, bool], ...] = (
        ("exact_inclusive_max", VehicleSpec("V_OK", cfg.max_vehicle_mass_kg, cfg.max_vehicle_length_m, cfg.max_vehicle_width_m, cfg.max_vehicle_height_m), True),
        ("over_mass", VehicleSpec("V_M", cfg.max_vehicle_mass_kg + 0.1, 4.5, 1.8, 1.5), False),
        ("over_length", VehicleSpec("V_L", 1800.0, cfg.max_vehicle_length_m + 0.01, 1.8, 1.5), False),
        ("over_width", VehicleSpec("V_W", 1800.0, 4.5, cfg.max_vehicle_width_m + 0.01, 1.5), False),
        ("over_height", VehicleSpec("V_H", 1800.0, 4.5, 1.8, cfg.max_vehicle_height_m + 0.01), False),
        ("zero_mass", VehicleSpec("V_Z", 0.0, 4.5, 1.8, 1.5), False),
        ("neg_length", VehicleSpec("V_N", 1800.0, -4.5, 1.8, 1.5), False),
        ("nan_mass", VehicleSpec("V_NAN", float("nan"), 4.5, 1.8, 1.5), False),
        ("inf_height", VehicleSpec("V_INF", 1800.0, 4.5, 1.8, float("inf")), False),
        ("bool_mass", VehicleSpec("V_BOOL", True, 4.5, 1.8, 1.5), False),  # type: ignore[arg-type]
        ("neg_width", VehicleSpec("V_NW", 1800.0, 4.5, -1.8, 1.5), False),
    )
    for vlabel, vspec, exp_ok in env_vectors:
        dec = sup_env.check_vehicle_envelope(vspec)
        inv7_checked += 1
        if exp_ok:
            if not dec.permitted or InterlockReason.OK.value not in dec.reasons:
                inv7_ce.append(f"env_valid_blocked:{vlabel}")
        else:
            if dec.permitted or dec.state is not MpgSupervisorState.INHIBITED or InterlockReason.VEHICLE_OVER_ENVELOPE.value not in dec.reasons:
                inv7_ce.append(f"env_invalid_permitted:{vlabel}->perm={dec.permitted},st={dec.state.value}")
    _record(
        "INV-07",
        "Vehicle mass/dimension envelope inclusive pass and fail-closed rejection (over-limit/zero/neg/NaN/Inf/bool)",
        ("SR-MPG-005", "SR-MPG-008"),
        inv7_checked,
        inv7_ce,
    )

    return {
        "targetModel": "open_construction_equipment.mpg_sim.MpgInterlockSupervisor (mirrored in firmware/mpg01/interlock_gate.hpp)",
        "faultMaskCombinationsExplored": 64,
        "totalTransitionsChecked": total_transitions,
        "invariantsEvaluated": len(invariants),
        "invariantsPassed": sum(1 for inv in invariants if inv["passed"]),
        "counterexamplesFound": total_counterexamples,
        "allInvariantsVerified": total_counterexamples == 0 and all(inv["passed"] for inv in invariants),
        "invariants": invariants,
    }


# ---------------------------------------------------------------------------
# Pillar 3: Live Cross-Register Safety-Case Traceability & Blocker Audit
# ---------------------------------------------------------------------------

def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_source_checkout(root: Path) -> None:
    missing = [rel for rel in _REQUIRED_SOURCE_FILES if not (root / rel).is_file()]
    if missing:
        raise ConfigError(
            "oce mpg-safety-case requires a full OCE source checkout with tracked hardware/mpg01/ and "
            f"manufacturing/mpg01/ registers; missing: {', '.join(missing[:5])}"
            + (f" (+{len(missing) - 5} more)" if len(missing) > 5 else "")
        )


def audit_cross_register_traceability(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Audit live OCE-MPG-01 registers and return (traceability_report, live_id_sets)."""
    _verify_source_checkout(root)

    di_doc = json.loads((root / "hardware/mpg01/design-inputs.json").read_text(encoding="utf-8"))
    if_md = (root / "hardware/mpg01/interface-control.md").read_text(encoding="utf-8")
    with (root / "hardware/mpg01/safety/hazard-register.csv").open(newline="", encoding="utf-8") as h_f:
        hz_rows = list(csv.DictReader(h_f, strict=True))
    with (root / "hardware/mpg01/safety/safety-requirements.csv").open(newline="", encoding="utf-8") as s_f:
        sr_rows = list(csv.DictReader(s_f, strict=True))
    with (root / "hardware/mpg01/mechanical/load-case-register.csv").open(newline="", encoding="utf-8") as l_f:
        lc_rows = list(csv.DictReader(l_f, strict=True))
    with (root / "hardware/mpg01/bom/mpg01-bom.csv").open(newline="", encoding="utf-8") as b_f:
        bom_rows = list(csv.DictReader(b_f, strict=True))
    svc_doc = json.loads((root / "maintenance/mpg01/service-intervals.json").read_text(encoding="utf-8"))
    svc_items = svc_doc["items"]
    with (root / "manufacturing/mpg01/quality-control-plan.csv").open(newline="", encoding="utf-8") as q_f:
        qc_rows = list(csv.DictReader(q_f, strict=True))

    mech_model = load_mpg_mechanics_input(root / MPG_INPUT_REL)
    dining_model = load_mpg_sim_input(root / MPG_SIM_DINING_RUSH_REL)
    tower_model = load_mpg_sim_input(root / MPG_SIM_TOWER_4L2B_REL)
    elec_model = load_mpg_electrical_input(root / MPG_ELECTRICAL_INPUT_REL)
    detail_res = calculate_mpg_detail(mech_model)
    fmea_rows = detail_res["componentFmea"]

    di_params = di_doc["parameters"]
    di_ids = {p["id"] for p in di_params}
    di_tbd_ids = sorted(p["id"] for p in di_params if p.get("status") == "TBD")
    hz_ids = {r["hazard_id"] for r in hz_rows}
    sr_ids = {r["requirement_id"] for r in sr_rows}
    lc_ids = {r["load_case_id"] for r in lc_rows}
    if_ids = set(re.findall(r"\bIF-MPG-[A-Z0-9-]+\b", if_md))
    bom_ids = {r["item_id"] for r in bom_rows}
    fmea_ids = {f["fmeaId"] for f in fmea_rows}
    qc_ids = {r["qc_id"] for r in qc_rows}
    svc_ids = {item["serviceId"] for item in svc_items}

    # Collect cross-links and verify zero broken references
    broken_refs: list[str] = []
    hz_to_sr: dict[str, set[str]] = {hid: set() for hid in hz_ids}
    sr_to_hz: dict[str, set[str]] = {sid: set() for sid in sr_ids}
    for row in hz_rows:
        hid = row["hazard_id"]
        for sid in (x.strip() for x in row["linked_requirements"].split(";") if x.strip()):
            if sid not in sr_ids:
                broken_refs.append(f"{hid}->unknown_SR:{sid}")
            else:
                hz_to_sr[hid].add(sid)
    for row in sr_rows:
        sid = row["requirement_id"]
        for hid in (x.strip() for x in row["linked_hazards"].split(";") if x.strip()):
            if hid not in hz_ids:
                broken_refs.append(f"{sid}->unknown_HZ:{hid}")
            else:
                sr_to_hz[sid].add(hid)

    sr_to_qc: dict[str, set[str]] = {sid: set() for sid in sr_ids}
    bom_to_qc: dict[str, set[str]] = {bid: set() for bid in bom_ids}
    for row in qc_rows:
        qid = row["qc_id"]
        for sid in (x.strip() for x in row["linked_requirements"].split(";") if x.strip()):
            if sid not in sr_ids:
                broken_refs.append(f"{qid}->unknown_SR:{sid}")
            else:
                sr_to_qc[sid].add(qid)
        for bid in (x.strip() for x in row["linked_bom"].split(";") if x.strip()):
            if bid not in bom_ids:
                broken_refs.append(f"{qid}->unknown_BOM:{bid}")
            else:
                bom_to_qc[bid].add(qid)

    sr_to_svc: dict[str, set[str]] = {sid: set() for sid in sr_ids}
    for item in svc_items:
        svid = item["serviceId"]
        for sid in re.findall(r"\bSR-MPG-\d+\b", item["basis"]):
            if sid not in sr_ids:
                broken_refs.append(f"{svid}->unknown_SR:{sid}")
            else:
                sr_to_svc[sid].add(svid)

    hz_to_fmea: dict[str, set[str]] = {hid: set() for hid in hz_ids}
    for frow in fmea_rows:
        fid = frow["fmeaId"]
        for hid in frow["linkedHazards"]:
            if hid not in hz_ids:
                broken_refs.append(f"{fid}->unknown_HZ:{hid}")
            else:
                hz_to_fmea[hid].add(fid)

    # Analytical coverage across AN-MPG-001A..011A (excluding self AN-MPG-008A)
    analysis_map: dict[str, set[str]] = {
        "AN-MPG-001A": set(mech_model.trace_ids),
        "AN-MPG-002A": set(dining_model.trace_ids) | set(tower_model.trace_ids),
        "AN-MPG-003A": set(MPG_DETAIL_TRACE_IDS),
        "AN-MPG-004A": set(MPG_BENCH_TRACE_IDS),
        "AN-MPG-005A": set(elec_model.trace_ids),
        "AN-MPG-006A": set(MPG_FRAME_TRACE_IDS),
        "AN-MPG-007A": set(MPG_LIFT_SYNC_TRACE_IDS),
        "AN-MPG-009A": set(MPG_FOUNDATION_TRACE_IDS),
        "AN-MPG-010A": set(MPG_ERECTION_CLIMATE_TRACE_IDS),
        "AN-MPG-011A": set(MPG_DYNAMICS_FATIGUE_TRACE_IDS),
        "AN-MPG-012A": set(MPG_HYDRAULICS_ACOUSTICS_TRACE_IDS),
        "AN-MPG-013A": set(MPG_SPACE_FRAME_TRACE_IDS),
        "AN-MPG-014A": set(MPG_DISPATCH_QUEUE_TRACE_IDS),
        "AN-MPG-015A": set(MPG_FIRE_CORROSION_CARBON_TRACE_IDS),
        "AN-MPG-016A": set(MPG_VEHICLE_ERGONOMICS_TRACE_IDS),
        "AN-MPG-017A": set(MPG_POWER_BLACKOUT_EV_TRACE_IDS),
        "AN-MPG-018A": set(MPG_INTERLOCK_V2_TRACE_IDS),
        "AN-MPG-019A": set(MPG_INTERLOCK_RELIABILITY_TRACE_IDS),
    }
    all_an_ids = set().union(*analysis_map.values())

    # Open/unreleased integrity verification (must NEVER report closed/released in Phase 0 concept!)
    open_hz_count = sum(1 for r in hz_rows if r["risk_status"].startswith("Open"))
    unverified_sr_count = sum(1 for r in sr_rows if r["status"] == "proposed unverified")
    tbd_lc_count = sum(1 for r in lc_rows if r["status"] == "TBD")
    open_fmea_count = sum(1 for f in fmea_rows if f["reviewStatus"] == "OPEN_UNASSESSED")
    unreleased_qc_count = sum(1 for r in qc_rows if r["status"] == "unreleased_template")
    unreleased_bom_count = sum(1 for r in bom_rows if r["lifecycle_status"] != "released")

    if (
        open_hz_count != len(hz_rows)
        or unverified_sr_count != len(sr_rows)
        or tbd_lc_count != len(lc_rows)
        or open_fmea_count != len(fmea_rows)
        or unreleased_qc_count != len(qc_rows)
        or unreleased_bom_count != len(bom_rows)
    ):
        raise ConfigError("unexpected closed/verified/released status in Phase 0 OCE-MPG-01 registers")

    # Per-hazard traceability matrix
    hazard_rows_out: list[dict[str, Any]] = []
    for row in sorted(hz_rows, key=lambda r: r["hazard_id"]):
        hid = row["hazard_id"]
        linked_srs = sorted(hz_to_sr[hid])
        linked_qcs = sorted({q for sid in linked_srs for q in sr_to_qc[sid]})
        linked_svcs = sorted({s for sid in linked_srs for s in sr_to_svc[sid]})
        linked_ans = sorted(an_id for an_id, tids in analysis_map.items() if hid in tids)
        linked_fmeas = sorted(hz_to_fmea[hid])
        hazard_rows_out.append(
            {
                "hazardId": hid,
                "system": row["system"],
                "riskStatus": row["risk_status"],
                "linkedRequirements": linked_srs,
                "linkedAnalyses": linked_ans,
                "linkedOperationalFmea": linked_fmeas,
                "pfmeaManufacturingOnlyGap": len(linked_fmeas) == 0,
                "linkedServiceIntervals": linked_svcs,
                "linkedQcGates": linked_qcs,
            }
        )

    source_pins = {rel: _sha256_file(root / rel) for rel in sorted(_REQUIRED_SOURCE_FILES)}

    coverage = {
        "hazardsTotal": len(hz_ids),
        "hazardsLinkedToRequirements": sum(1 for h in hz_ids if hz_to_sr[h]),
        "hazardsCoveredByAnalyses": sum(1 for h in hz_ids if h in all_an_ids),
        "hazardsCoveredByOperationalDfmea": sum(1 for h in hz_ids if hz_to_fmea[h]),
        "hazardsManufacturingPfmeaGovernedOnly": sorted(h for h in hz_ids if not hz_to_fmea[h]),
        "hazardsTransitivelyLinkedToQcGates": sum(1 for hr in hazard_rows_out if hr["linkedQcGates"]),
        "safetyRequirementsTotal": len(sr_ids),
        "safetyRequirementsLinkedToQcGates": sum(1 for s in sr_ids if sr_to_qc[s]),
        "safetyRequirementsLinkedToServiceIntervals": sum(1 for s in sr_ids if sr_to_svc[s]),
        "interfacesTotal": len(if_ids),
        "interfacesCoveredByAnalyses": sum(1 for i in if_ids if i in all_an_ids),
        "loadCasesTotal": len(lc_ids),
        "loadCasesCoveredByAnalyses": sum(1 for l in lc_ids if l in all_an_ids),
        "bomItemsTotal": len(bom_ids),
        "bomItemsLinkedToQcGates": sum(1 for b in bom_ids if bom_to_qc[b]),
        "qcGatesTotal": len(qc_ids),
        "serviceIntervalsTotal": len(svc_ids),
        "operationalFmeaTotal": len(fmea_ids),
        "designInputsTotal": len(di_ids),
        "designInputsTbdIds": di_tbd_ids,
        "brokenCrossReferencesCount": len(broken_refs),
        "brokenCrossReferences": broken_refs,
        "zeroBrokenCrossReferences": len(broken_refs) == 0,
    }

    open_release_blockers = {
        "openUnassessedHazardsCount": open_hz_count,
        "proposedUnverifiedSafetyRequirementsCount": unverified_sr_count,
        "tbdLoadCasesCount": tbd_lc_count,
        "openUnassessedFmeaCount": open_fmea_count,
        "unreleasedQcGatesCount": unreleased_qc_count,
        "tbdDesignInputsCount": len(di_tbd_ids),
        "physicalEvidenceRecordsCount": len(di_doc.get("evidenceRecords", [])),
        "allPhysicalGatesRemainOpen": True,
    }

    traceability_report = {
        "sourceRegisterSha256Pins": source_pins,
        "coverageSummary": coverage,
        "openPhysicalReleaseBlockers": open_release_blockers,
        "hazardTraceabilityMatrix": hazard_rows_out,
    }
    live_sets = {
        "hz_ids": hz_ids,
        "sr_ids": sr_ids,
        "fmea_ids": fmea_ids,
        "dining_cfg": dining_model.config,
    }
    return traceability_report, live_sets


def calculate_mpg_safety_case(root: str | Path) -> dict[str, Any]:
    """Compute complete AN-MPG-008A formal FTA, interlock model-check & cross-register safety-case audit."""
    repo_root = Path(root)
    traceability, live_sets = audit_cross_register_traceability(repo_root)
    fta = analyze_fault_trees(
        valid_hz_ids=live_sets["hz_ids"],
        valid_sr_ids=live_sets["sr_ids"],
        valid_fmea_ids=live_sets["fmea_ids"],
    )
    model_check = run_interlock_model_check(live_sets["dining_cfg"])

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_SAFETY_CASE_SCHEMA,
        "schemaVersion": "1.0.0",
        "platform": "OCE-MPG-01",
        "analysisId": MPG_SAFETY_CASE_ANALYSIS_ID,
        "analysisType": MPG_SAFETY_CASE_ANALYSIS_TYPE,
        "status": MPG_SAFETY_CASE_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "functionalSafetyCertificationStatus": MPG_SAFETY_CASE_CERT_STATUS,
        "safetyCaseReleaseAuthorized": False,
        "unitSystem": "SI",
        "traceIds": list(MPG_SAFETY_CASE_TRACE_IDS),
        "syntheticNotice": MPG_SAFETY_CASE_SYNTHETIC_NOTICE,
        "faultTreeAnalysis": fta,
        "interlockStateMachineModelCheck": model_check,
        "crossRegisterTraceability": traceability,
        "drawingFiles": [MPG_SAFETY_CASE_DRAWING_FILE],
        "exclusions": list(MPG_SAFETY_CASE_EXCLUSIONS),
        "limitations": list(MPG_SAFETY_CASE_LIMITATIONS),
    }


def mpg_safety_case_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-008A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_safety_case_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render deterministic pure-ASCII 3-panel drawing DWG-MPG-08 using Explorer-whitelisted SVG tags."""
    fta = result["faultTreeAnalysis"]
    mc = result["interlockStateMachineModelCheck"]
    tr = result["crossRegisterTraceability"]
    cov = tr["coverageSummary"]
    blk = tr["openPhysicalReleaseBlockers"]

    w_svg, h_svg = 1260, 560
    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER)
    parts.append(
        f'<svg{ns} viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" '
        f'role="img" font-family="monospace" '
        f'aria-label="DWG-MPG-08 OCE-MPG-01 Fault Tree, Interlock Model Check and Safety-Case Traceability">'
    )

    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="{h_svg}" fill="#f8fafc"/>')
    parts.append(f'<rect x="0" y="0" width="{w_svg}" height="46" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-08 | OCE-MPG-01 FAULT-TREE MINIMAL CUT SETS, INTERLOCK MODEL CHECK &amp; TRACEABILITY (AN-MPG-008A)'
        "</text>"
    )
    parts.append(f'<text x="16" y="36" font-size="10" fill="#cbd5e1">{xml_escape(_BANNER)}</text>')

    # ---------------- PANEL A: Fault-Tree Minimal Cut-Set Architecture (TE-1..TE-4) ----------------
    ax, ay, aw, ah = 14, 58, 404, 486
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL A: BOOLEAN FAULT-TREE MINIMAL CUT SETS (DI-MPG-SAF-001)</text>')

    fs = fta["summary"]
    parts.append(
        f'<text x="{ax + 14}" y="{ay + 42}" font-size="9.5" fill="#334155">'
        f'MOCUS + Exact 2^n Proof: {fs["totalMinimalCutSets"]} MCS | '
        f'{fs["totalTruthTableCombinationsVerified"]} truth-table rows (0 err)'
        "</text>"
    )

    te_cards = (
        ("TE-1", "Elevated Pallet Drop / Crush", "#15803d", "#f0fdf4"),
        ("TE-2", "Shuttle Pinch (Person in Bay)", "#15803d", "#f0fdf4"),
        ("TE-3", "Upper/Lower Vehicle Collision", "#15803d", "#f0fdf4"),
        ("TE-4", "Gantry Sway / Weld / Anchor Collapse", "#b91c1c", "#fef2f2"),
    )
    for idx, (tid, short_t, accent, bg) in enumerate(te_cards):
        te = fta["topEvents"][tid]
        cy = ay + 54 + idx * 94
        parts.append(f'<rect x="{ax + 12}" y="{cy}" width="{aw - 24}" height="84" rx="5" fill="{bg}" stroke="{accent}" stroke-width="1.3"/>')
        # Order badge
        min_ord = te["minimumCutSetOrder"]
        parts.append(f'<rect x="{ax + 20}" y="{cy + 8}" width="72" height="22" rx="4" fill="{accent}"/>')
        parts.append(f'<text x="{ax + 56}" y="{cy + 23}" text-anchor="middle" font-size="10" font-weight="bold" fill="#ffffff">{tid} MIN={min_ord}</text>')
        parts.append(f'<text x="{ax + 100}" y="{cy + 22}" font-size="10" font-weight="bold" fill="#0f172a">{xml_escape(short_t)}</text>')
        cbo = te["cutSetCountsByOrder"]
        ord_line = (
            f"Order-1: {cbo['order1']} | Order-2: {cbo['order2']} | "
            f"Order-3: {cbo['order3']} | 2^{te['basicEventCount']}="
            f"{te['truthTableVerification']['truthTableCombinationsChecked']} OK"
        )
        parts.append(f'<text x="{ax + 20}" y="{cy + 46}" font-size="9.5" fill="#334155">{ord_line}</text>')
        if te["hasSinglePointOrder1Failure"]:
            note_s = "ORDER-1 SINGLE POINTS: Bracing, Critical Weld/Steel, Anchor/Slab"
            col_s = "#b91c1c"
        elif tid == "TE-1":
            note_s = "Order-2: Chain break + Pawl (bypasses CBV); LOTO bypass + energy"
            col_s = "#b45309"
        elif tid == "TE-2":
            note_s = "Order-2: Person in bay + Maint bypass jumper left in safety chain"
            col_s = "#b45309"
        else:
            note_s = "Order-2: Software bug NEVER sufficient alone (SR-MPG-003/007)"
            col_s = "#15803d"
        parts.append(f'<text x="{ax + 20}" y="{cy + 68}" font-size="8.5" font-weight="bold" fill="{col_s}">{xml_escape(note_s)}</text>')

    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 32}" font-size="9" font-weight="bold" fill="#15803d">'
        f'TE-1..TE-3 interlocked hazards: ZERO single-point failures (min order = {fs["hardwareInterlockTopEventsMinCutSetOrder"]})'
        "</text>"
    )
    parts.append(
        f'<text x="{ax + 14}" y="{ay + ah - 14}" font-size="9" font-weight="bold" fill="#b91c1c">'
        f'TE-4 surfaces {fs["structuralSinglePointOrder1CutSetsSurfacedInTe4"]} honest structural order-1 single points -> PE + QC mandatory'
        "</text>"
    )

    # ---------------- PANEL B: Exhaustive MpgInterlockSupervisor Model Check ----------------
    bx, by, bw_p, bh_p = 428, 58, 404, 486
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="{bh_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL B: INTERLOCK STATE-MACHINE MODEL CHECK (HZ-MPG-003)</text>')

    # State machine diagram (top half of Panel B)
    sx0, sy0 = bx + 18, by + 44
    # 4 state boxes
    states_viz = (
        ("DISABLED", sx0 + 10, sy0 + 18, 108, 36, "#e2e8f0", "#475569"),
        ("ARMED", sx0 + 236, sy0 + 18, 108, 36, "#dcfce7", "#15803d"),
        ("INHIBITED", sx0 + 236, sy0 + 106, 108, 36, "#fef3c7", "#b45309"),
        ("FAULT_LATCHED", sx0 + 10, sy0 + 106, 118, 36, "#fee2e2", "#b91c1c"),
    )
    for st_name, rx, ry, rw, rh, fill_c, str_c in states_viz:
        parts.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="5" fill="{fill_c}" stroke="{str_c}" stroke-width="1.6"/>')
        parts.append(f'<text x="{rx + rw * 0.5:.1f}" y="{ry + 22}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="{str_c}">{st_name}</text>')

    # Transition lines + annotations
    # DISABLED -> ARMED (arm zero-cmd)
    parts.append(f'<line x1="{sx0 + 118}" y1="{sy0 + 36}" x2="{sx0 + 236}" y2="{sy0 + 36}" stroke="#15803d" stroke-width="1.5"/>')
    parts.append(f'<text x="{sx0 + 177}" y="{sy0 + 30}" text-anchor="middle" font-size="8.5" fill="#475569">arm(cmd=0)</text>')
    # ARMED <-> INHIBITED (oil 65/60 C, HPU cap, over-env)
    parts.append(f'<line x1="{sx0 + 290}" y1="{sy0 + 54}" x2="{sx0 + 290}" y2="{sy0 + 106}" stroke="#b45309" stroke-width="1.5"/>')
    parts.append(f'<text x="{sx0 + 295}" y="{sy0 + 82}" font-size="8.5" fill="#475569">65/60C / HPU</text>')
    # ARMED / INHIBITED -> FAULT_LATCHED (any fault mask or mutex)
    parts.append(f'<line x1="{sx0 + 236}" y1="{sy0 + 54}" x2="{sx0 + 128}" y2="{sy0 + 106}" stroke="#b91c1c" stroke-width="1.5"/>')
    parts.append(f'<text x="{sx0 + 188}" y="{sy0 + 78}" text-anchor="middle" font-size="8" font-weight="bold" fill="#b91c1c">63 Faults / Mutex</text>')
    # FAULT_LATCHED -> DISABLED (manual reset zero-cmd, zero active faults)
    parts.append(f'<line x1="{sx0 + 64}" y1="{sy0 + 106}" x2="{sx0 + 64}" y2="{sy0 + 54}" stroke="#0284c7" stroke-width="1.6" stroke-dasharray="4,2"/>')
    parts.append(f'<text x="{sx0 + 70}" y="{sy0 + 82}" font-size="8" font-weight="bold" fill="#0284c7">reset(0,0)</text>')
    parts.append(f'<text x="{sx0 + 10}" y="{sy0 + 158}" font-size="8.5" fill="#475569">Zero auto-restart: FAULT_LATCHED NEVER transitions directly to ARMED</text>')

    # Invariants scorecard (bottom half of Panel B)
    iy0 = by + 224
    parts.append(
        f'<text x="{bx + 14}" y="{iy0}" font-size="11" font-weight="bold" fill="#0f172a">'
        f'Exhaustive Invariant Scorecard ({mc["totalTransitionsChecked"]} live transitions, {mc["counterexamplesFound"]} CE)'
        "</text>"
    )
    for idx, inv in enumerate(mc["invariants"]):
        ry = iy0 + 14 + idx * 34
        badge_col = "#15803d" if inv["passed"] else "#b91c1c"
        badge_txt = "PASS" if inv["passed"] else "FAIL"
        parts.append(f'<rect x="{bx + 14}" y="{ry}" width="{bw_p - 28}" height="28" rx="4" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.9"/>')
        parts.append(f'<rect x="{bx + 18}" y="{ry + 5}" width="42" height="18" rx="3" fill="{badge_col}"/>')
        parts.append(f'<text x="{bx + 39}" y="{ry + 17}" text-anchor="middle" font-size="8.5" font-weight="bold" fill="#ffffff">{badge_txt}</text>')
        parts.append(f'<text x="{bx + 66}" y="{ry + 13}" font-size="8.8" font-weight="bold" fill="#0f172a">{inv["invariantId"]} ({inv["transitionsChecked"]} tr)</text>')
        short_desc = inv["title"][:56] + ("..." if len(inv["title"]) > 56 else "")
        parts.append(f'<text x="{bx + 66}" y="{ry + 24}" font-size="8.5" fill="#475569">{xml_escape(short_desc)}</text>')

    parts.append(
        f'<text x="{bx + 14}" y="{by + bh_p - 14}" font-size="8.8" font-weight="bold" fill="#b45309">'
        'Host Python model verified (mirrored C++17); physical PL/SIL certification TBD'
        "</text>"
    )

    # ---------------- PANEL C: Live Cross-Register Safety-Case Closure & Open Blockers ----------------
    cx, cy, cw_p, ch_p = 842, 58, 404, 486
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="{ch_p}" rx="6" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw_p}" height="24" rx="6" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#ffffff">PANEL C: CROSS-REGISTER TRACEABILITY &amp; RELEASE BLOCKERS</text>')

    bars = (
        ("HZ -> SR & Analyses", cov["hazardsCoveredByAnalyses"], cov["hazardsTotal"], "#15803d"),
        ("HZ -> Operational DFMEA", cov["hazardsCoveredByOperationalDfmea"], cov["hazardsTotal"], "#d97706"),
        ("HZ -> QC Gates (trans.)", cov["hazardsTransitivelyLinkedToQcGates"], cov["hazardsTotal"], "#15803d"),
        ("SR -> QC Gates", cov["safetyRequirementsLinkedToQcGates"], cov["safetyRequirementsTotal"], "#15803d"),
        ("SR -> Service Intervals", cov["safetyRequirementsLinkedToServiceIntervals"], cov["safetyRequirementsTotal"], "#15803d"),
        ("IF-MPG -> Analyses", cov["interfacesCoveredByAnalyses"], cov["interfacesTotal"], "#0284c7"),
        ("LC-MPG -> Analyses", cov["loadCasesCoveredByAnalyses"], cov["loadCasesTotal"], "#0284c7"),
        ("BOM-MPG -> QC Gates", cov["bomItemsLinkedToQcGates"], cov["bomItemsTotal"], "#15803d"),
    )
    parts.append(f'<text x="{cx + 14}" y="{cy + 42}" font-size="11" font-weight="bold" fill="#0f172a">Live Register Traceability Closure (Broken Refs: {cov["brokenCrossReferencesCount"]})</text>')
    bx_bar0, bw_bar_max = cx + 178, 152.0
    for idx, (blbl, num, den, col) in enumerate(bars):
        ry = cy + 54 + idx * 27
        frac = (num / den) if den > 0 else 0.0
        parts.append(f'<text x="{cx + 14}" y="{ry + 13}" font-size="9.5" fill="#334155">{xml_escape(blbl)}</text>')
        parts.append(f'<rect x="{bx_bar0}" y="{ry + 2}" width="{bw_bar_max:.1f}" height="14" rx="2" fill="#e2e8f0"/>')
        parts.append(f'<rect x="{bx_bar0}" y="{ry + 2}" width="{bw_bar_max * frac:.1f}" height="14" rx="2" fill="{col}"/>')
        parts.append(f'<text x="{bx_bar0 + bw_bar_max + 8:.1f}" y="{ry + 13}" font-size="8.5" fill="#475569">{num}/{den} ({100.0 * frac:.0f}%)</text>')

    parts.append(
        f'<text x="{cx + 14}" y="{cy + 282}" font-size="8.8" font-weight="bold" fill="#b45309">'
        f'DFMEA gap disclosure: {", ".join(cov["hazardsManufacturingPfmeaGovernedOnly"])} is manufacturing PFMEA/QC + TE-4'
        "</text>"
    )

    # Open Physical Release Blockers Box (bottom of Panel C)
    oy = cy + 298
    parts.append(f'<rect x="{cx + 12}" y="{oy}" width="{cw_p - 24}" height="174" rx="5" fill="#fef2f2" stroke="#dc2626" stroke-width="1.4"/>')
    parts.append(f'<text x="{cx + 22}" y="{oy + 20}" font-size="10.5" font-weight="bold" fill="#b91c1c">OPEN PHYSICAL-EVIDENCE RELEASE BLOCKERS (PHASE 0)</text>')
    blocker_lines = (
        f'- Hazards Open Unassessed: {blk["openUnassessedHazardsCount"]} / {cov["hazardsTotal"]} (0 closed)',
        f'- Safety Requirements Unverified: {blk["proposedUnverifiedSafetyRequirementsCount"]} / {cov["safetyRequirementsTotal"]} (0 verified)',
        f'- Load Cases TBD (PE signoff): {blk["tbdLoadCasesCount"]} / {cov["loadCasesTotal"]} (0 stamped)',
        f'- Operational FMEA Open: {blk["openUnassessedFmeaCount"]} / {cov["operationalFmeaTotal"]} (0 mitigated)',
        f'- Manufacturing QC Gates Unreleased: {blk["unreleasedQcGatesCount"]} / {cov["qcGatesTotal"]} (0 signed)',
        f'- Design Inputs TBD: {", ".join(cov["designInputsTbdIds"])}',
        f'- Physical Evidence Records: {blk["physicalEvidenceRecordsCount"]} | Safety Case Release: FALSE',
        '- PL/SIL Status: NOT_CERTIFIED_PL_SIL_TBD (No build/operation)',
    )
    for idx, line in enumerate(blocker_lines):
        parts.append(f'<text x="{cx + 22}" y="{oy + 40 + idx * 17}" font-size="8.8" fill="#334155">{xml_escape(line)}</text>')

    parts.append("</svg>")
    out = "\n".join(parts) + "\n"
    if not out.isascii():
        raise ConfigError("DWG-MPG-08 output must remain strictly pure ASCII")
    return out


def export_mpg_safety_case(root: str | Path, output_dir: str | Path) -> tuple[dict[str, Any], Path, Path]:
    """Run AN-MPG-008A and atomically emit result.json + DWG-MPG-08 SVG after rejecting symlinks."""
    dest = Path(output_dir)
    check_anchored_parent_symlinks(dest)

    result = calculate_mpg_safety_case(root)
    result_text = mpg_safety_case_result_json(result)
    svg_text = render_mpg_safety_case_drawing(result, standalone=True)
    payloads = (
        ("result.json", result_text.encode("ascii")),
        (MPG_SAFETY_CASE_DRAWING_FILE, svg_text.encode("ascii")),
    )
    if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
        raise OSError(f"output destination is a symlink or not a directory: {dest}")
    for fname, _ in payloads:
        target = dest / fname
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise OSError(f"output artifact destination is a symlink or not a regular file: {target}")
    dest.mkdir(parents=True, exist_ok=True)

    staged: list[tuple[Path, Path]] = []
    try:
        for fname, raw_bytes in payloads:
            fd, tmp_name = tempfile.mkstemp(prefix=".oce-mpg-safety-case-", suffix=".tmp", dir=dest)
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw_bytes)
                    handle.flush()
                    os.fsync(handle.fileno())
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
            staged.append((tmp_path, dest / fname))
        for tmp_path, final_path in staged:
            os.replace(tmp_path, final_path)
    finally:
        for tmp_path, _ in staged:
            tmp_path.unlink(missing_ok=True)

    return result, dest / "result.json", dest / MPG_SAFETY_CASE_DRAWING_FILE


def main(argv: list[str] | None = None) -> int:
    from .cli import main as cli_main

    return cli_main(["mpg-safety-case", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    raise SystemExit(main())
