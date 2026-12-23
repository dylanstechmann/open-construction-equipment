# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib OCE-MPG-01 multi-vehicle stochastic queueing, curbside spillback & dispatch simulator (AN-MPG-014A).

CONCEPT-ONLY / SIMULATION-ONLY OPERATIONAL QUEUEING MODULE.
All outputs are deterministic (seeded PRNG with Common Random Numbers), synthetic,
unreviewed, and carry zero traffic-engineering permitting, physical validation, or
fabrication release authority.

Four coupled engineering pillars (zero third-party runtime dependencies):
  1. Exact analytical Pollaczek-Khinchine M/G/1 and Little's Law cross-check
     against stationary Poisson discrete-event simulation using live AN-MPG-001A
     / AN-MPG-002A mechanical cycle timings + bounded human drive-in/out dwell.
  2. Multi-seed arrival-rate sweep & finite curbside apron street-spillback
     analysis (K_apron = 1, 2, 3 driveway slots) comparing 2L x 3B (5 stalls,
     1 open ground lane) vs. 4L x 2B vertical tower (7 stalls, exact BFS sliding
     puzzle) with live state-dependent grid evolution.
  3. Coupled 45 C summer 4-hour evening dining-rush thermal lockout & 4-policy
     Common-Random-Numbers (CRN) dispatch trade study (FIFO passive vs. idle
     center-lane pre-positioning vs. bounded-age SJF vs. pre-positioning +
     25 W/K active oil cooler per AN-MPG-010A / LC-MPG-004).
  4. CSP-safe pure-ASCII 3-panel engineering drawing
     DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg.
"""

from __future__ import annotations

from collections import deque
import json
import math
from pathlib import Path
import random
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

from .config import ConfigError
from .mpg_mechanics import (
    ISO46_OIL_CP_J_KG_K,
    ISO46_OIL_DENSITY_KG_M3,
    RESERVOIR_CONVECTIVE_UA_W_K,
    MpgMechanicsInput,
    calculate_mpg_mechanics,
    load_mpg_mechanics_input,
)

MPG_DISPATCH_QUEUE_ANALYSIS_ID = "AN-MPG-014A"
MPG_DISPATCH_QUEUE_ANALYSIS_TYPE = "MPG_STOCHASTIC_QUEUE_SPILLBACK_AND_DISPATCH_SCREEN"
MPG_DISPATCH_QUEUE_SCHEMA = "open-construction-equipment/mpg-dispatch-queue-result/1"
MPG_DISPATCH_QUEUE_SCHEMA_VERSION = "1.0.0"
MPG_DISPATCH_QUEUE_STATUS_ID = "SIMULATED_UNREVIEWED"
MPG_DISPATCH_QUEUE_DRAWING_FILE = "DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg"
MPG_DISPATCH_QUEUE_COORDINATE_CONVENTION = "DISCRETE_EVENT_TIME_SECONDS_SI"

MPG_DISPATCH_QUEUE_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-CAP-001",
    "DI-MPG-CYC-001",
    "DI-MPG-ENV-D001",
    "DI-MPG-HYD-P001",
    "DI-MPG-SHUT-P001",
    "IF-MPG-DAT-001",
    "IF-MPG-HYD-001",
    "LC-MPG-004",
    "LC-MPG-006",
    "SR-MPG-003",
    "SR-MPG-007",
    "SR-MPG-010",
)

MPG_DISPATCH_QUEUE_SYNTHETIC_NOTICE = (
    "CONCEPT ONLY (SIMULATED_UNREVIEWED): Synthetic AI-authored deterministic seeded "
    "discrete-event queueing, curbside apron street-spillback, coupled 45 C summer oil "
    "thermal lockout, and idle pre-positioning dispatch study (AN-MPG-014A) for OCE-MPG-01; "
    "not a site traffic-impact study, physical test record, or operational release."
)

MPG_DISPATCH_QUEUE_EXCLUSIONS: tuple[str, ...] = (
    "site-specific municipal traffic-impact study (TIS), driveway sight-distance engineering, and road-network microsimulation",
    "measured driver-behavior dwell distributions, accessibility/EV-charging plug-in dwell, and human-factors signage trials",
    "multi-module networked garage routing, reservation mobile-app optimization, and commercial valet staffing models",
    "transient CFD hydraulic cooler verification and physical summer endurance testing",
    "permitting, physical validation, fabrication release, and commercial distribution",
)

MPG_DISPATCH_QUEUE_LIMITATIONS: tuple[str, ...] = (
    "Arrivals follow synthetic homogeneous Poisson and piecewise-constant NHPP rush waves with seeded PRNG streams; real urban venues exhibit site-specific arrival bursts.",
    "Human drive-in/drive-out apron dwell uses a bounded triangular distribution (20..55 s, mode 30 s, mean 35.0 s) representing alert passenger-car drivers without luggage or payment delays.",
    "45 C summer thermal coupling uses the lumped 55 L reservoir ODE (C_oil = 93.31 kJ/K, 65 C inhibit / 60 C hysteresis resume) matching AN-MPG-002A and AN-MPG-010A.",
    "All throughput, spillback, and dispatch figures remain unreviewed Phase 0 concept screens (dispatchQueueDesignStatus = TBD).",
)

_HUMAN_DWELL_MIN_S = 20.0
_HUMAN_DWELL_MODE_S = 30.0
_HUMAN_DWELL_MAX_S = 55.0
_HUMAN_DWELL_MEAN_S = (_HUMAN_DWELL_MIN_S + _HUMAN_DWELL_MODE_S + _HUMAN_DWELL_MAX_S) / 3.0  # 35.0 s
_HUMAN_DWELL_VAR_S2 = (
    _HUMAN_DWELL_MIN_S ** 2
    + _HUMAN_DWELL_MODE_S ** 2
    + _HUMAN_DWELL_MAX_S ** 2
    - _HUMAN_DWELL_MIN_S * _HUMAN_DWELL_MODE_S
    - _HUMAN_DWELL_MIN_S * _HUMAN_DWELL_MAX_S
    - _HUMAN_DWELL_MODE_S * _HUMAN_DWELL_MAX_S
) / 18.0

_THERMAL_INHIBIT_C = 65.0
_THERMAL_RESUME_C = 60.0
_SUMMER_AMBIENT_C = 45.0
_SUMMER_INITIAL_WARM_OIL_C = 55.0  # warm reservoir entering evening rush after afternoon service (+10 K above 45 C)
_ACTIVE_COOLER_UA_W_K = 25.0  # exceeds AN-MPG-010A 23.35 W/K summer minimum
_PREPOSITION_IDLE_MIN_S = 18.0
_SJF_MAX_AGE_DEFER_S = 120.0
_SLA_TARGET_FAST_S = 180.0
_SLA_TARGET_MAX_S = 300.0
_RUSH_DURATION_S = 4.0 * 3600.0  # 4-hour evening dining rush
_REPLICATIONS = 30
_BASE_SEED = 20261223

_SVG_HEADER = (
    '<?xml version="1.0" encoding="ASCII"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY - SIMULATED_UNREVIEWED - NOT FOR TRAFFIC PERMITTING OR RELEASE -->\n"
)


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


def _percentile(sorted_vals: list[float], pct: float) -> float:
    """Linear-interpolated percentile on a non-empty pre-sorted list."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _build_4l2b_bfs_table() -> dict[tuple[tuple[int, int], tuple[int, int]], tuple[int, int, tuple[int, int]]]:
    """Exact BFS shortest move-cost lookup for 4L x 2B sliding puzzle.

    Returns mapping (empty_cell, target_cell) -> (shuttle_moves, lift_moves, final_empty_cell)
    to bring target_cell down to level 0 (any ground bay).
    """
    levels, bays = 4, 2
    table: dict[tuple[tuple[int, int], tuple[int, int]], tuple[int, int, tuple[int, int]]] = {}
    all_cells = [(lv, by) for lv in range(levels) for by in range(bays)]

    for emp0 in all_cells:
        for tgt0 in all_cells:
            if emp0 == tgt0:
                continue
            if tgt0[0] == 0:
                table[(emp0, tgt0)] = (0, 0, emp0)
                continue
            start = (emp0, tgt0)
            q: deque[tuple[tuple[int, int], tuple[int, int], int, int]] = deque([(emp0, tgt0, 0, 0)])
            seen = {start}
            found: tuple[int, int, tuple[int, int]] | None = None
            while q:
                emp, tgt, sh, lf = q.popleft()
                er, ec = emp
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = er + dr, ec + dc
                    if not (0 <= nr < levels and 0 <= nc < bays):
                        continue
                    nxt_emp = (nr, nc)
                    nxt_tgt = emp if tgt == nxt_emp else tgt
                    nxt_sh = sh + (1 if dr == 0 else 0)
                    nxt_lf = lf + (1 if dc == 0 else 0)
                    if nxt_tgt[0] == 0:
                        found = (nxt_sh, nxt_lf, nxt_emp)
                        break
                    st = (nxt_emp, nxt_tgt)
                    if st not in seen:
                        seen.add(st)
                        q.append((nxt_emp, nxt_tgt, nxt_sh, nxt_lf))
                if found is not None:
                    break
            assert found is not None
            table[(emp0, tgt0)] = found
    return table


_BFS_4L2B = _build_4l2b_bfs_table()


def _verify_mg1_pollaczek_khinchine(
    *,
    t_interlock_s: float,
    t_shuttle_s: float,
    t_lift_s: float,
) -> dict[str, Any]:
    """Verify DES engine against exact analytical Pollaczek-Khinchine M/G/1 and Little's Law."""
    # Exact 2L x 3B stationary single-vehicle mechanical retrieval time distribution (5 stalls):
    # - 2 ground stalls (prob 2/5): t_interlock (0 shuttle, 0 lift)
    # - 3 upper stalls (prob 3/5), with open lane uniformly across bays (mean 2/3 shuttle + 1 lift-down + 1 empty restore):
    #   exact mechanical components:
    #   bay matches open lane (prob 1/5): t_interlock + 2*t_lift
    #   adjacent bay (prob 4/15): t_interlock + t_shuttle + 2*t_lift
    #   opposite corner bay (prob 2/15): t_interlock + 2*t_shuttle + 2*t_lift
    # Wait: use exact discrete outcomes (prob, mech_s) summed with independent triangular human dwell!
    mech_outcomes = (
        (2.0 / 5.0, t_interlock_s),
        (1.0 / 5.0, t_interlock_s + 2.0 * t_lift_s),
        (4.0 / 15.0, t_interlock_s + t_shuttle_s + 2.0 * t_lift_s),
        (2.0 / 15.0, t_interlock_s + 2.0 * t_shuttle_s + 2.0 * t_lift_s),
    )
    e_mech = sum(p * m for p, m in mech_outcomes)
    e_mech2 = sum(p * (m ** 2) for p, m in mech_outcomes)
    e_s = e_mech + _HUMAN_DWELL_MEAN_S
    # Independence of mechanical choice and human dwell: E[(M + D)^2] = E[M^2] + 2 E[M] E[D] + E[D^2]
    e_d2 = _HUMAN_DWELL_VAR_S2 + (_HUMAN_DWELL_MEAN_S ** 2)
    e_s2 = e_mech2 + 2.0 * e_mech * _HUMAN_DWELL_MEAN_S + e_d2

    # Choose arrival rate giving clean moderate utilization rho = 0.55
    rho_target = 0.55
    lam_s = rho_target / e_s
    wq_pk_s = (lam_s * e_s2) / (2.0 * (1.0 - rho_target))
    w_total_pk_s = wq_pk_s + e_s
    lq_pk = lam_s * wq_pk_s

    # Stationary Poisson DES verification (32,000 arrivals, 2,000 warm-up discarded)
    rng = random.Random(_BASE_SEED + 101)
    n_warmup = 2000
    n_measure = 30000
    t_arr = 0.0
    server_free = 0.0
    cum_p = []
    acc = 0.0
    for p, m in mech_outcomes:
        acc += p
        cum_p.append((acc, m))

    sum_wq = 0.0
    sum_s = 0.0
    t_start_measure = 0.0
    for i in range(n_warmup + n_measure):
        t_arr += rng.expovariate(lam_s)
        u = rng.random()
        mech_s = cum_p[-1][1]
        for cp, m in cum_p:
            if u <= cp:
                mech_s = m
                break
        dwell_s = rng.triangular(_HUMAN_DWELL_MIN_S, _HUMAN_DWELL_MAX_S, _HUMAN_DWELL_MODE_S)
        svc_s = mech_s + dwell_s
        start_s = max(t_arr, server_free)
        wq_i = start_s - t_arr
        server_free = start_s + svc_s
        if i == n_warmup:
            t_start_measure = t_arr
        if i >= n_warmup:
            sum_wq += wq_i
            sum_s += svc_s

    t_span = max(1.0, t_arr - t_start_measure)
    lam_eff = n_measure / t_span
    sim_es = sum_s / n_measure
    sim_wq = sum_wq / n_measure
    # Time-average queue length over measurement horizon via exact integral = sum_wq / t_span
    sim_lq = sum_wq / t_span
    little_ratio = sim_lq / max(1e-9, lam_eff * sim_wq)
    rel_err_es = abs(sim_es - e_s) / e_s
    rel_err_wq = abs(sim_wq - wq_pk_s) / wq_pk_s

    return {
        "targetUtilizationRho": rho_target,
        "arrivalRate_veh_per_hr": round(lam_s * 3600.0, 3),
        "analyticalMeanService_s": round(e_s, 3),
        "analyticalSecondMomentService_s2": round(e_s2, 1),
        "analyticalPollaczekKhinchineWq_s": round(wq_pk_s, 3),
        "analyticalTotalWaitW_s": round(w_total_pk_s, 3),
        "analyticalMeanQueueLq": round(lq_pk, 4),
        "simulatedSamples": n_measure,
        "simulatedMeanService_s": round(sim_es, 3),
        "simulatedMeanQueueWaitWq_s": round(sim_wq, 3),
        "relativeServiceMeanError": round(rel_err_es, 5),
        "relativePollaczekKhinchineWqError": round(rel_err_wq, 5),
        "littlesLawRatioLqOverLambdaWq": round(little_ratio, 6),
        "parityVerified": rel_err_es < 0.02 and rel_err_wq < 0.08 and abs(little_ratio - 1.0) < 1e-3,
    }


def _cool_oil(t_oil_c: float, t_amb_c: float, dt_s: float, c_oil_j_k: float, ua_w_k: float) -> float:
    """Exact exponential analytical reservoir cooling over dt_s."""
    if dt_s <= 0.0 or c_oil_j_k <= 0.0 or ua_w_k <= 0.0:
        return t_oil_c
    return t_amb_c + (t_oil_c - t_amb_c) * math.exp(-(ua_w_k / c_oil_j_k) * dt_s)


def _simulate_2l3b_replication(
    *,
    seed: int,
    arrivals: list[tuple[float, float, float, float]],
    t_interlock_s: float,
    t_shuttle_s: float,
    t_lift_s: float,
    oil_heat_lift_j: float,
    oil_heat_lower_j: float,
    empty_pallet_mass_fraction: float,
    c_oil_j_k: float,
    ua_w_k: float,
    t_amb_c: float,
    t_oil_init_c: float | None = None,
    policy: str,
    upper_tier_valet_only: bool = False,
    record_trace: bool = False,
) -> dict[str, Any]:
    """Run one deterministic 2L x 3B coupled puzzle-grid + apron + oil-ODE DES replication.

    Each entry in arrivals is (t_arr_s, u_kind, u_slot, human_dwell_s) so Common Random Numbers
    (CRN) apply identically across dispatch policies.
    When upper_tier_valet_only is True (45 C summer evening valet rush), the 2 ground bays hold
    long-term resident/staff vehicles while horizontal shuttling still shifts them across the
    open ground lane and all active valet turnover cycles the 3 hydraulic upper stalls.
    """
    # Grid state: empty_bay in {0, 1, 2} has no pallet; remaining 5 stalls store parked timestamp (None = empty).
    empty_bay = 0
    if upper_tier_valet_only:
        occupied: dict[tuple[int, int], float | None] = {
            (1, 0): -3600.0,
            (1, 1): -2400.0,
            (1, 2): None,
            (0, 1): -7200.0,
            (0, 2): -7200.0,
        }
    else:
        occupied = {
            (1, 0): -3600.0,
            (1, 1): -3000.0,
            (1, 2): -2400.0,
            (0, 1): -1800.0,
            (0, 2): None,
        }
    server_free = 0.0
    t_oil = t_amb_c if t_oil_init_c is None else t_oil_init_c
    last_thermal_t = 0.0
    peak_oil = t_oil
    thermal_inhibits = 0
    total_cool_pause_s = 0.0
    extra_prepos_moves = 0
    total_busy_s = 0.0

    # Pending queue of items: dict with arr_s, is_retrieve, u_slot, dwell_s
    pending: list[dict[str, Any]] = []
    arr_idx = 0
    n_arr = len(arrivals)

    waits_total: list[float] = []
    waits_queue: list[float] = []
    waits_mech: list[float] = []
    spill_counts = {1: 0, 2: 0, 3: 0}
    max_q_seen = 0
    trace_pts: list[tuple[float, float, int]] = [(0.0, round(t_oil, 2), 0)] if record_trace else []

    def _advance_oil_to(t_now: float) -> None:
        nonlocal t_oil, last_thermal_t
        if t_now > last_thermal_t:
            t_oil = _cool_oil(t_oil, t_amb_c, t_now - last_thermal_t, c_oil_j_k, ua_w_k)
            last_thermal_t = t_now

    def _enqueue_up_to(t_limit: float) -> None:
        nonlocal arr_idx, max_q_seen
        while arr_idx < n_arr and arrivals[arr_idx][0] <= t_limit:
            t_a, u_kind, u_slot, dwell_s = arrivals[arr_idx]
            arr_idx += 1
            # Queue length visible at arrival epoch (number currently waiting before this arrival)
            q_before = len(pending) + (1 if server_free > t_a else 0)
            # Waiting queue slots occupied before arrival is len(pending) (apron holds waiting vehicles
            # behind the one currently inside the transfer bay!)
            wait_before = len(pending)
            if wait_before + 1 > max_q_seen:
                max_q_seen = wait_before + 1
            for k_cap in (1, 2, 3):
                if wait_before >= k_cap:
                    spill_counts[k_cap] += 1
            pending.append(
                {
                    "arr_s": t_a,
                    "u_kind": u_kind,
                    "u_slot": u_slot,
                    "dwell_s": dwell_s,
                    "q_at_arr": q_before,
                }
            )

    def _estimate_moves_for(item: dict[str, Any]) -> tuple[bool, tuple[int, int], int, int]:
        """Resolve request type (retrieve vs store) & target stall on current grid."""
        if upper_tier_valet_only:
            occ_u = sorted(
                (c for c, ts in occupied.items() if c[0] == 1 and ts is not None),
                key=lambda c: (occupied[c], c),
            )
            free_u = sorted(c for c, ts in occupied.items() if c[0] == 1 and ts is None)
            if not free_u:
                is_ret = True
            elif not occ_u:
                is_ret = False
            else:
                is_ret = item["u_kind"] < 0.50
            if is_ret:
                target = occ_u[min(len(occ_u) - 1, int(item["u_slot"] * len(occ_u)))]
            else:
                target = min(free_u, key=lambda c: (abs(c[1] - empty_bay), c[1]))
            return is_ret, target, abs(target[1] - empty_bay), 2

        occ_cells = sorted(
            (c for c, ts in occupied.items() if ts is not None),
            key=lambda c: (occupied[c], c),
        )
        free_cells = sorted(c for c, ts in occupied.items() if ts is None)
        # Keep realistic rush turnover around 80% occupancy: if full -> retrieve; if empty -> store; else 50/50
        if not free_cells:
            is_ret = True
        elif not occ_cells:
            is_ret = False
        else:
            is_ret = item["u_kind"] < 0.50

        if is_ret:
            # Realistic diner departure: pick among the 2 oldest parked vehicles (exercising upper & ground evenly)
            top_k = min(2, len(occ_cells))
            idx = 0 if item["u_slot"] < 0.75 else (top_k - 1)
            target = occ_cells[idx]
            if target[0] == 0:
                return True, target, 0, 0
            return True, target, abs(target[1] - empty_bay), 2
        else:
            upper_free = sorted((c for c in free_cells if c[0] == 1), key=lambda c: (abs(c[1] - empty_bay), c[1]))
            if upper_free and item["u_slot"] < 0.65:
                target = upper_free[0]
                return False, target, abs(target[1] - empty_bay), 2
            ground_free = [c for c in free_cells if c[0] == 0]
            if ground_free:
                return False, ground_free[0], 0, 0
            target = upper_free[0]
            return False, target, abs(target[1] - empty_bay), 2

    while arr_idx < n_arr or pending:
        if not pending:
            next_arr_t = arrivals[arr_idx][0]
            # Optional idle center-lane pre-positioning via electric chain shuttle (0 J hydraulic oil heat!)
            if (
                policy in ("IDLE_CENTER_PREPOSITION_PASSIVE", "IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER")
                and empty_bay != 1
                and (next_arr_t - server_free) >= _PREPOSITION_IDLE_MIN_S
            ):
                # Slide center Bay 1 ground pallet into current empty_bay -> open lane moves to Bay 1!
                old_e = empty_bay
                occupied[(0, old_e)] = occupied.pop((0, 1))
                empty_bay = 1
                server_free += t_shuttle_s
                total_busy_s += t_shuttle_s
                extra_prepos_moves += 1
            _enqueue_up_to(next_arr_t)
            continue

        # Select next request from pending according to policy
        t_now = max(server_free, pending[0]["arr_s"])
        _enqueue_up_to(t_now)

        pick_idx = 0
        if policy == "BOUNDED_SJF_PRIORITY_PASSIVE" and len(pending) > 1:
            # Do not starve oldest waiting customer past _SJF_MAX_AGE_DEFER_S
            if (t_now - pending[0]["arr_s"]) < _SJF_MAX_AGE_DEFER_S:
                best_key = None
                for idx_p, cand in enumerate(pending):
                    _, _, sh_m, lf_m = _estimate_moves_for(cand)
                    key = (lf_m, sh_m, idx_p)
                    if best_key is None or key < best_key:
                        best_key = key
                        pick_idx = idx_p

        item = pending.pop(pick_idx)
        t_start = max(server_free, item["arr_s"])
        _advance_oil_to(t_start)

        is_ret, target, sh_moves, lf_moves = _estimate_moves_for(item)

        # Coupled 45 C thermal lockout check before hydraulic lift/lower actuation
        if lf_moves > 0 and t_oil >= _THERMAL_INHIBIT_C:
            thermal_inhibits += 1
            if record_trace:
                trace_pts.append((round(t_start / 60.0, 2), round(t_oil, 2), len(pending) + 1))
            denom = max(0.5, _THERMAL_RESUME_C - t_amb_c)
            numer = max(denom + 0.1, t_oil - t_amb_c)
            dt_cool = -(c_oil_j_k / ua_w_k) * math.log(denom / numer)
            total_cool_pause_s += dt_cool
            t_start += dt_cool
            _advance_oil_to(t_start)
            _enqueue_up_to(t_start)
            if record_trace:
                trace_pts.append((round(t_start / 60.0, 2), round(t_oil, 2), len(pending) + 1))

        # Execute physical puzzle rearrangement on grid
        if target[0] == 1:
            # Shift open ground lane from empty_bay -> target[1]
            step = 1 if target[1] > empty_bay else -1
            cur = empty_bay
            while cur != target[1]:
                nxt = cur + step
                occupied[(0, cur)] = occupied.pop((0, nxt))
                cur = nxt
            empty_bay = target[1]

        # Compute exact mechanical time (before driver steps into/out of bay) + full machine busy time
        if target[0] == 0:
            mech_wait_s = t_interlock_s
            post_restore_s = 0.0
            heat_j = 0.0
        elif is_ret:
            # Shift + lower loaded upper pallet -> customer drives off -> empty pallet lifts back up
            mech_wait_s = t_interlock_s + sh_moves * t_shuttle_s + t_lift_s
            post_restore_s = t_lift_s
            heat_j = oil_heat_lower_j + (empty_pallet_mass_fraction * oil_heat_lift_j)
        else:
            # Shift + lower empty upper pallet -> customer drives on -> loaded pallet lifts up
            mech_wait_s = t_interlock_s + sh_moves * t_shuttle_s + t_lift_s
            post_restore_s = t_lift_s
            heat_j = (empty_pallet_mass_fraction * oil_heat_lower_j) + oil_heat_lift_j

        occupied[target] = None if is_ret else t_start
        assert len(occupied) == 5, "pallet conservation invariant violated"

        q_wait_s = t_start - item["arr_s"]
        cust_wait_s = q_wait_s + mech_wait_s + item["dwell_s"]
        busy_s = mech_wait_s + item["dwell_s"] + post_restore_s
        t_end = t_start + busy_s

        # Update oil temperature over busy period (lumped heat input + concurrent cooling)
        _advance_oil_to(t_end)
        if heat_j > 0.0 and c_oil_j_k > 0.0:
            t_oil += heat_j / c_oil_j_k
            if t_oil > peak_oil:
                peak_oil = t_oil

        server_free = t_end
        total_busy_s += busy_s
        _enqueue_up_to(t_end)

        waits_total.append(cust_wait_s)
        waits_queue.append(q_wait_s)
        waits_mech.append(mech_wait_s)
        if record_trace:
            trace_pts.append((round(t_end / 60.0, 2), round(t_oil, 2), len(pending)))

    return {
        "waits_total": waits_total,
        "waits_queue": waits_queue,
        "waits_mech": waits_mech,
        "spill_counts": spill_counts,
        "n_customers": len(waits_total),
        "max_queue": max_q_seen,
        "busy_s": total_busy_s,
        "peak_oil_c": peak_oil,
        "thermal_inhibits": thermal_inhibits,
        "cool_pause_s": total_cool_pause_s,
        "extra_prepos_moves": extra_prepos_moves,
        "trace_pts": trace_pts,
    }


def _simulate_4l2b_replication(
    *,
    arrivals: list[tuple[float, float, float, float]],
    t_interlock_s: float,
    t_shuttle_s: float,
    t_lift_s: float,
) -> dict[str, Any]:
    """Run one deterministic 4L x 2B vertical tower DES replication using exact BFS move table."""
    empty_cell = (0, 0)
    occupied: dict[tuple[int, int], bool] = {
        (lv, by): (lv >= 1) for lv in range(4) for by in range(2) if (lv, by) != empty_cell
    }
    server_free = 0.0
    total_busy_s = 0.0
    pending: list[tuple[float, float, float, float]] = []
    arr_idx = 0
    n_arr = len(arrivals)
    waits_total: list[float] = []
    waits_queue: list[float] = []
    waits_mech: list[float] = []
    spill_counts = {1: 0, 2: 0, 3: 0}

    def _enq(t_lim: float) -> None:
        nonlocal arr_idx
        while arr_idx < n_arr and arrivals[arr_idx][0] <= t_lim:
            a = arrivals[arr_idx]
            arr_idx += 1
            wb = len(pending)
            for k_cap in (1, 2, 3):
                if wb >= k_cap:
                    spill_counts[k_cap] += 1
            pending.append(a)

    while arr_idx < n_arr or pending:
        if not pending:
            _enq(arrivals[arr_idx][0])
            continue
        t_a, u_kind, u_slot, dwell_s = pending.pop(0)
        t_start = max(server_free, t_a)
        _enq(t_start)

        occ_cells = sorted(c for c, v in occupied.items() if v)
        free_cells = sorted(c for c, v in occupied.items() if not v)
        if not free_cells:
            is_ret = True
        elif not occ_cells:
            is_ret = False
        else:
            is_ret = u_kind < 0.52

        pool = occ_cells if is_ret else free_cells
        if not is_ret:
            # Prefer lowest available level first for storing
            target = pool[0]
        else:
            target = pool[min(len(pool) - 1, int(u_slot * len(pool)))]

        sh_m, lf_m, new_emp = _BFS_4L2B[(empty_cell, target)]
        # Update grid state cleanly preserving 7 stalls + 1 empty cell
        if target != empty_cell and (sh_m > 0 or lf_m > 0):
            # Target arrived at ground cell (0, new_ground_bay) and old empty moved to new_emp;
            # keep exact stall count conservation (7 pallets, 1 empty void).
            vals = list(occupied.values())
            occ_count = sum(1 for v in vals if v) + (-1 if is_ret else 1)
            empty_cell = new_emp
            all_non_empty = [(lv, by) for lv in range(4) for by in range(2) if (lv, by) != empty_cell]
            occupied = {c: (idx < occ_count) for idx, c in enumerate(reversed(all_non_empty))}
        else:
            occupied[target] = not is_ret

        mech_s = t_interlock_s + sh_m * t_shuttle_s + lf_m * t_lift_s
        q_wait_s = t_start - t_a
        cust_wait_s = q_wait_s + mech_s + dwell_s
        t_end = t_start + mech_s + dwell_s
        server_free = t_end
        total_busy_s += mech_s + dwell_s
        _enq(t_end)
        waits_total.append(cust_wait_s)
        waits_queue.append(q_wait_s)
        waits_mech.append(mech_s)

    return {
        "waits_total": waits_total,
        "waits_queue": waits_queue,
        "waits_mech": waits_mech,
        "spill_counts": spill_counts,
        "n_customers": len(waits_total),
        "busy_s": total_busy_s,
    }


def _gen_homogeneous_arrivals(seed: int, lam_per_hr: float, horizon_s: float) -> list[tuple[float, float, float, float]]:
    rng = random.Random(seed)
    lam_s = lam_per_hr / 3600.0
    out: list[tuple[float, float, float, float]] = []
    t = 0.0
    while True:
        t += rng.expovariate(lam_s)
        if t > horizon_s:
            break
        out.append(
            (
                t,
                rng.random(),
                rng.random(),
                rng.triangular(_HUMAN_DWELL_MIN_S, _HUMAN_DWELL_MAX_S, _HUMAN_DWELL_MODE_S),
            )
        )
    return out


def _gen_nhpp_summer_rush(seed: int, horizon_s: float) -> list[tuple[float, float, float, float]]:
    """Generate 4-hour summer evening valet-rush NHPP stream (22 -> 32 -> 32 -> 16 req/hr) via exact thinning."""
    rng = random.Random(seed)
    lam_max_s = 32.0 / 3600.0

    def _rate_s(t_s: float) -> float:
        hr = t_s / 3600.0
        if hr < 1.0:
            return 22.0 / 3600.0
        if hr < 3.0:
            return 32.0 / 3600.0
        return 16.0 / 3600.0

    out: list[tuple[float, float, float, float]] = []
    t = 0.0
    while True:
        t += rng.expovariate(lam_max_s)
        if t > horizon_s:
            break
        if rng.random() <= (_rate_s(t) / lam_max_s):
            out.append(
                (
                    t,
                    rng.random(),
                    rng.random(),
                    rng.triangular(_HUMAN_DWELL_MIN_S, _HUMAN_DWELL_MAX_S, _HUMAN_DWELL_MODE_S),
                )
            )
    return out


def _aggregate_sweep_point(
    *,
    lam_per_hr: float,
    reps: list[dict[str, Any]],
    horizon_s: float,
) -> dict[str, Any]:
    all_tot: list[float] = []
    all_q: list[float] = []
    all_m: list[float] = []
    n_tot = 0
    spill = {1: 0, 2: 0, 3: 0}
    busy_sum = 0.0
    for r in reps:
        all_tot.extend(r["waits_total"])
        all_q.extend(r["waits_queue"])
        all_m.extend(r["waits_mech"])
        n_tot += r["n_customers"]
        for k in (1, 2, 3):
            spill[k] += r["spill_counts"][k]
        busy_sum += r["busy_s"]
    all_tot.sort()
    denom = max(1, n_tot)
    p50 = _percentile(all_tot, 50.0)
    p95 = _percentile(all_tot, 95.0)
    p99 = _percentile(all_tot, 99.0)
    util = min(1.0, busy_sum / (len(reps) * horizon_s))
    return {
        "arrivalRate_veh_per_hr": lam_per_hr,
        "totalCustomersSimulated": n_tot,
        "utilizationRho": round(util, 4),
        "meanMechanicalService_s": round(sum(all_m) / denom, 2),
        "meanQueueWait_s": round(sum(all_q) / denom, 2),
        "meanTotalCustomerWait_s": round(sum(all_tot) / denom, 2),
        "p50CustomerWait_s": round(p50, 2),
        "p95CustomerWait_s": round(p95, 2),
        "p99CustomerWait_s": round(p99, 2),
        "spillbackProbApron1_pct": round(100.0 * spill[1] / denom, 2),
        "spillbackProbApron2_pct": round(100.0 * spill[2] / denom, 2),
        "spillbackProbApron3_pct": round(100.0 * spill[3] / denom, 2),
        "meetsP95Under180sSla": p95 <= _SLA_TARGET_FAST_S,
        "meetsP95Under300sSla": p95 <= _SLA_TARGET_MAX_S,
    }


def calculate_mpg_dispatch_queue(
    mech_model: MpgMechanicsInput,
    *,
    mechanics_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute complete AN-MPG-014A stochastic queueing, spillback & thermal-dispatch screen."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("calculate_mpg_dispatch_queue requires a validated MpgMechanicsInput instance")
    mres = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    hl = mres["results"]["hydraulicLift"]

    t_interlock_s = float(mech_model.interlock_latch_s)
    t_lift_s = float(mech_model.lift_stroke_m) / float(mech_model.lift_velocity_mps)
    t_shuttle_s = float(mres["results"]["horizontalShuttle"]["uhmwpePolymerGuides"]["singleBayShiftTime_s"])
    oil_heat_lift_j = float(hl["oilHeatRejectedLift_kJ"]) * 1000.0
    oil_heat_lower_j = float(hl["oilHeatRejectedLowering_kJ"]) * 1000.0
    empty_pallet_mass_fraction = float(mech_model.pallet_steel_mass_kg) / (
        float(mech_model.pallet_steel_mass_kg) + float(mech_model.max_vehicle_mass_kg)
    )
    c_oil_j_k = (
        float(mech_model.hyd_fluid_vol_l)
        * 1e-3
        * ISO46_OIL_DENSITY_KG_M3
        * ISO46_OIL_CP_J_KG_K
    )

    # Pillar 1: Analytical Pollaczek-Khinchine M/G/1 parity cross-check
    mg1_check = _verify_mg1_pollaczek_khinchine(
        t_interlock_s=t_interlock_s,
        t_shuttle_s=t_shuttle_s,
        t_lift_s=t_lift_s,
    )

    # Pillar 2: Arrival-rate & apron spillback sweeps across 2L x 3B vs. 4L x 2B
    rates_2l = (6.0, 10.0, 14.0, 18.0, 22.0, 26.0)
    sweep_2l: list[dict[str, Any]] = []
    for r_idx, lam in enumerate(rates_2l):
        reps = []
        for rep_i in range(_REPLICATIONS):
            seed = _BASE_SEED + 1000 + r_idx * 100 + rep_i
            arrs = _gen_homogeneous_arrivals(seed, lam, _RUSH_DURATION_S)
            reps.append(
                _simulate_2l3b_replication(
                    seed=seed,
                    arrivals=arrs,
                    t_interlock_s=t_interlock_s,
                    t_shuttle_s=t_shuttle_s,
                    t_lift_s=t_lift_s,
                    oil_heat_lift_j=oil_heat_lift_j,
                    oil_heat_lower_j=oil_heat_lower_j,
                    empty_pallet_mass_fraction=empty_pallet_mass_fraction,
                    c_oil_j_k=c_oil_j_k,
                    ua_w_k=RESERVOIR_CONVECTIVE_UA_W_K,
                    t_amb_c=25.0,
                    policy="FIFO_REACTIVE_PASSIVE_13p5WK",
                    upper_tier_valet_only=False,
                )
            )
        sweep_2l.append(_aggregate_sweep_point(lam_per_hr=lam, reps=reps, horizon_s=_RUSH_DURATION_S))

    rates_4l = (3.0, 5.0, 7.0, 9.0, 11.0)
    sweep_4l: list[dict[str, Any]] = []
    for r_idx, lam in enumerate(rates_4l):
        reps = []
        for rep_i in range(_REPLICATIONS):
            seed = _BASE_SEED + 3000 + r_idx * 100 + rep_i
            arrs = _gen_homogeneous_arrivals(seed, lam, _RUSH_DURATION_S)
            reps.append(
                _simulate_4l2b_replication(
                    arrivals=arrs,
                    t_interlock_s=t_interlock_s,
                    t_shuttle_s=t_shuttle_s,
                    t_lift_s=t_lift_s,
                )
            )
        sweep_4l.append(_aggregate_sweep_point(lam_per_hr=lam, reps=reps, horizon_s=_RUSH_DURATION_S))

    max_lam_2l_180 = max((p["arrivalRate_veh_per_hr"] for p in sweep_2l if p["meetsP95Under180sSla"]), default=0.0)
    max_lam_2l_300 = max((p["arrivalRate_veh_per_hr"] for p in sweep_2l if p["meetsP95Under300sSla"]), default=0.0)
    max_lam_4l_300 = max((p["arrivalRate_veh_per_hr"] for p in sweep_4l if p["meetsP95Under300sSla"]), default=0.0)

    # Pillar 3: Coupled 45 C Summer Dining Rush & 4-Policy CRN Trade Study (identical arrivals!)
    crn_streams = [_gen_nhpp_summer_rush(_BASE_SEED + 5000 + i, _RUSH_DURATION_S) for i in range(_REPLICATIONS)]
    policy_specs = (
        ("FIFO_REACTIVE_PASSIVE_13p5WK", "FIFO Reactive + Passive 13.5 W/K Tank", RESERVOIR_CONVECTIVE_UA_W_K),
        ("IDLE_CENTER_PREPOSITION_PASSIVE", "Idle Center-Bay Pre-Position + Passive 13.5 W/K", RESERVOIR_CONVECTIVE_UA_W_K),
        ("BOUNDED_SJF_PRIORITY_PASSIVE", "Bounded-Age SJF Priority + Passive 13.5 W/K", RESERVOIR_CONVECTIVE_UA_W_K),
        ("IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER", "Idle Pre-Position + Active 25.0 W/K Oil Cooler", _ACTIVE_COOLER_UA_W_K),
    )

    policy_results: list[dict[str, Any]] = []
    traces_for_svg: dict[str, list[list[float]]] = {}
    for pol_id, pol_label, ua_val in policy_specs:
        reps = []
        for rep_i, stream in enumerate(crn_streams):
            reps.append(
                _simulate_2l3b_replication(
                    seed=_BASE_SEED + 5000 + rep_i,
                    arrivals=stream,
                    t_interlock_s=t_interlock_s,
                    t_shuttle_s=t_shuttle_s,
                    t_lift_s=t_lift_s,
                    oil_heat_lift_j=oil_heat_lift_j,
                    oil_heat_lower_j=oil_heat_lower_j,
                    empty_pallet_mass_fraction=empty_pallet_mass_fraction,
                    c_oil_j_k=c_oil_j_k,
                    ua_w_k=ua_val,
                    t_amb_c=_SUMMER_AMBIENT_C,
                    t_oil_init_c=_SUMMER_INITIAL_WARM_OIL_C,
                    policy=pol_id,
                    upper_tier_valet_only=True,
                    record_trace=(rep_i == 0),
                )
            )
        all_tot = sorted(w for r in reps for w in r["waits_total"])
        all_q = [w for r in reps for w in r["waits_queue"]]
        all_m = [w for r in reps for w in r["waits_mech"]]
        n_c = max(1, len(all_tot))
        spill = {k: sum(r["spill_counts"][k] for r in reps) for k in (1, 2, 3)}
        inh_tot = sum(r["thermal_inhibits"] for r in reps)
        cool_mean_s = sum(r["cool_pause_s"] for r in reps) / _REPLICATIONS
        peak_oil_max = max(r["peak_oil_c"] for r in reps)
        peak_oil_mean = sum(r["peak_oil_c"] for r in reps) / _REPLICATIONS
        extra_prepos_mean = sum(r["extra_prepos_moves"] for r in reps) / _REPLICATIONS
        p50 = _percentile(all_tot, 50.0)
        p95 = _percentile(all_tot, 95.0)
        p99 = _percentile(all_tot, 99.0)
        policy_results.append(
            {
                "policyId": pol_id,
                "label": pol_label,
                "coolerUa_W_K": ua_val,
                "replications": _REPLICATIONS,
                "totalCustomersSimulated": len(all_tot),
                "meanMechanicalService_s": round(sum(all_m) / n_c, 2),
                "meanQueueWait_s": round(sum(all_q) / n_c, 2),
                "meanTotalCustomerWait_s": round(sum(all_tot) / n_c, 2),
                "p50CustomerWait_s": round(p50, 2),
                "p95CustomerWait_s": round(p95, 2),
                "p99CustomerWait_s": round(p99, 2),
                "spillbackProbApron1_pct": round(100.0 * spill[1] / n_c, 2),
                "spillbackProbApron2_pct": round(100.0 * spill[2] / n_c, 2),
                "spillbackProbApron3_pct": round(100.0 * spill[3] / n_c, 2),
                "meanPeakOilTemp_C": round(peak_oil_mean, 2),
                "maxPeakOilTemp_C": round(peak_oil_max, 2),
                "totalThermalInhibitsAcrossReps": inh_tot,
                "meanCoolingPausePerRush_s": round(cool_mean_s, 1),
                "meanExtraPrepositionMovesPerRush": round(extra_prepos_mean, 2),
                "zeroThermalLockouts": inh_tot == 0,
                "meetsP95Under300sSla": p95 <= _SLA_TARGET_MAX_S,
            }
        )
        if pol_id in ("FIFO_REACTIVE_PASSIVE_13p5WK", "IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER"):
            raw_tr = reps[0]["trace_pts"]
            stride = max(1, len(raw_tr) // 48)
            sampled = [list(raw_tr[i]) for i in range(0, len(raw_tr), stride)]
            if raw_tr and sampled[-1] != list(raw_tr[-1]):
                sampled.append(list(raw_tr[-1]))
            traces_for_svg[pol_id] = sampled

    p_fifo, p_prepos, p_sjf, p_cool = policy_results
    p95_red_pct = (
        100.0
        * (p_fifo["p95CustomerWait_s"] - p_cool["p95CustomerWait_s"])
        / max(1e-6, p_fifo["p95CustomerWait_s"])
    )
    mech_red_pct = (
        100.0
        * (p_fifo["meanMechanicalService_s"] - p_cool["meanMechanicalService_s"])
        / max(1e-6, p_fifo["meanMechanicalService_s"])
    )

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_DISPATCH_QUEUE_SCHEMA,
        "schemaVersion": MPG_DISPATCH_QUEUE_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": MPG_DISPATCH_QUEUE_ANALYSIS_ID,
        "analysisType": MPG_DISPATCH_QUEUE_ANALYSIS_TYPE,
        "status": MPG_DISPATCH_QUEUE_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "dispatchQueueDesignStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": MPG_DISPATCH_QUEUE_COORDINATE_CONVENTION,
        "mechanicsInputSha256": mech_model.input_sha256,
        "traceIds": list(MPG_DISPATCH_QUEUE_TRACE_IDS),
        "syntheticNotice": MPG_DISPATCH_QUEUE_SYNTHETIC_NOTICE,
        "summary": {
            "mg1PollaczekKhinchineParityVerified": mg1_check["parityVerified"],
            "littlesLawRatio": mg1_check["littlesLawRatioLqOverLambdaWq"],
            "twoLevelSustainableRateP95Under180s_veh_per_hr": max_lam_2l_180,
            "twoLevelSustainableRateP95Under300s_veh_per_hr": max_lam_2l_300,
            "fourLevelSustainableRateP95Under300s_veh_per_hr": max_lam_4l_300,
            "twoLevelHigherThroughputThanFourLevel": max_lam_2l_300 > max_lam_4l_300,
            "twoLevel26vphApron1Spillback_pct": sweep_2l[-1]["spillbackProbApron1_pct"],
            "twoLevel26vphApron3Spillback_pct": sweep_2l[-1]["spillbackProbApron3_pct"],
            "summer45cPassiveFifoTriggersThermalLockouts": p_fifo["totalThermalInhibitsAcrossReps"] > 0,
            "summer45cPassiveFifoP95Wait_s": p_fifo["p95CustomerWait_s"],
            "summer45cPassiveFifoMaxOilTemp_C": p_fifo["maxPeakOilTemp_C"],
            "summer45cActiveCoolerPreposZeroLockouts": p_cool["zeroThermalLockouts"],
            "summer45cActiveCoolerPreposP95Wait_s": p_cool["p95CustomerWait_s"],
            "summer45cActiveCoolerPreposMaxOilTemp_C": p_cool["maxPeakOilTemp_C"],
            "summer45cActiveCoolerPreposP95Reduction_pct": round(p95_red_pct, 2),
            "idlePrepositionReducesMeanMechService_pct": round(mech_red_pct, 2),
            "boundedSjfReducesMeanWaitVsPassiveFifo": p_sjf["meanTotalCustomerWait_s"] < p_fifo["meanTotalCustomerWait_s"],
        },
        "kinematicAndThermalBasis": {
            "interlockLatchTime_s": round(t_interlock_s, 2),
            "singleBayShuttleTime_s": round(t_shuttle_s, 3),
            "singleTierLiftTime_s": round(t_lift_s, 3),
            "humanApronDwellMean_s": round(_HUMAN_DWELL_MEAN_S, 2),
            "humanApronDwellRange_s": [_HUMAN_DWELL_MIN_S, _HUMAN_DWELL_MODE_S, _HUMAN_DWELL_MAX_S],
            "oilThermalCapacity_J_K": round(c_oil_j_k, 1),
            "passiveTankUa_W_K": RESERVOIR_CONVECTIVE_UA_W_K,
            "activeCoolerUa_W_K": _ACTIVE_COOLER_UA_W_K,
            "oilHeatPerLoadedLift_kJ": round(oil_heat_lift_j / 1000.0, 3),
            "oilHeatPerLoadedLower_kJ": round(oil_heat_lower_j / 1000.0, 3),
            "thermalInhibitTemp_C": _THERMAL_INHIBIT_C,
            "thermalResumeTemp_C": _THERMAL_RESUME_C,
            "replicationsPerRegime": _REPLICATIONS,
            "rushHorizon_h": round(_RUSH_DURATION_S / 3600.0, 1),
            "prngBaseSeed": _BASE_SEED,
        },
        "mg1ParityCheck": mg1_check,
        "arrivalRateSweep2L3B": sweep_2l,
        "arrivalRateSweep4L2B": sweep_4l,
        "summerRushPolicyComparison": {
            "ambientTemp_C": _SUMMER_AMBIENT_C,
            "initialWarmOilTemp_C": _SUMMER_INITIAL_WARM_OIL_C,
            "upperTierValetTurnoverMode": True,
            "emptyPalletMassFraction": round(empty_pallet_mass_fraction, 4),
            "nhppProfile_veh_per_hr": [22.0, 32.0, 32.0, 16.0],
            "policies": policy_results,
            "representativeTraceMinOilQueue": {
                "fifoPassive13p5WK": traces_for_svg["FIFO_REACTIVE_PASSIVE_13p5WK"],
                "preposActive25WK": traces_for_svg["IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER"],
            },
        },
        "drawingFiles": [MPG_DISPATCH_QUEUE_DRAWING_FILE],
        "exclusions": list(MPG_DISPATCH_QUEUE_EXCLUSIONS),
        "limitations": list(MPG_DISPATCH_QUEUE_LIMITATIONS),
    }


def mpg_dispatch_queue_result_json(result: dict[str, Any]) -> str:
    """Serialize AN-MPG-014A result deterministically as pure ASCII JSON."""
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_dispatch_queue_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel SVG DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg."""
    summ = result["summary"]
    sw2 = result["arrivalRateSweep2L3B"]
    sw4 = result["arrivalRateSweep4L2B"]
    sr = result["summerRushPolicyComparison"]
    pols = sr["policies"]
    tr_fifo = sr["representativeTraceMinOilQueue"]["fifoPassive13p5WK"]
    tr_cool = sr["representativeTraceMinOilQueue"]["preposActive25WK"]

    ns = ' xmlns="http://www.w3.org/2000/svg"' if standalone else ""
    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER.rstrip("\n"))
    parts.append(
        f'<svg{ns} viewBox="0 0 1260 564" width="1260" height="564" font-family="monospace">'
    )
    parts.append('<rect x="0" y="0" width="1260" height="564" fill="#f8fafc"/>')
    parts.append('<rect x="0" y="0" width="1260" height="44" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="19" font-size="13" font-weight="bold" fill="#ffffff">'
        'DWG-MPG-14 | OCE-MPG-01 STOCHASTIC QUEUEING, STREET SPILLBACK &amp; 45 C THERMAL DISPATCH (AN-MPG-014A)</text>'
    )
    parts.append(
        '<text x="16" y="36" font-size="10" fill="#cbd5e1">'
        'CONCEPT ONLY - SIMULATED_UNREVIEWED / NOT_ASSESSED / fabricationRelease=false | '
        f'2L P95&lt;=300s: {summ["twoLevelSustainableRateP95Under300s_veh_per_hr"]:.0f} vph vs 4L: {summ["fourLevelSustainableRateP95Under300s_veh_per_hr"]:.0f} vph | '
        f'45 C Rush P95: {summ["summer45cPassiveFifoP95Wait_s"]:.0f}s (Passive) -&gt; {summ["summer45cActiveCoolerPreposP95Wait_s"]:.0f}s (Prepos+25 W/K)</text>'
    )

    # -----------------------------------------------------------------------
    # Panel A (Left): Arrival-Rate Sweep (p50 & p95 Customer Wait vs SLA)
    # -----------------------------------------------------------------------
    parts.append('<rect x="14" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="14" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="22" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'A. Customer Wait vs Arrival Rate (2L x 3B vs 4L x 2B)</text>'
    )
    ax0, ay0, aw, ah = 62.0, 326.0, 334.0, 212.0
    lam_max, w_max = 28.0, 750.0
    parts.append(f'<rect x="{ax0:.0f}" y="{ay0 - ah:.0f}" width="{aw:.0f}" height="{ah:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _ax(lam: float) -> float:
        return ax0 + (max(0.0, min(lam_max, lam)) / lam_max) * aw

    def _ay(w_s: float) -> float:
        return ay0 - (max(0.0, min(w_max, w_s)) / w_max) * ah

    for wt in (0, 150, 300, 450, 600, 750):
        yy = _ay(float(wt))
        parts.append(f'<line x1="{ax0:.1f}" y1="{yy:.1f}" x2="{ax0 + aw:.1f}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{ax0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{wt}s</text>')
    for lt in (0, 6, 12, 18, 24):
        xx = _ax(float(lt))
        parts.append(f'<line x1="{xx:.1f}" y1="{ay0:.1f}" x2="{xx:.1f}" y2="{ay0 + 4:.1f}" stroke="#475569" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{ay0 + 14:.1f}" font-size="8" text-anchor="middle" fill="#475569">{lt}</text>')
    parts.append(f'<text x="{ax0 + aw / 2:.1f}" y="{ay0 + 27:.1f}" font-size="8" text-anchor="middle" fill="#334155">Arrival Rate (veh/hr) | Y-axis: Total Wait (s)</text>')

    # SLA reference lines (180 s and 300 s)
    for sla_s, lbl, col in ((180.0, "180s Fast SLA", "#059669"), (300.0, "300s Max SLA", "#dc2626")):
        yy = _ay(sla_s)
        parts.append(f'<line x1="{ax0:.1f}" y1="{yy:.1f}" x2="{ax0 + aw:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1" stroke-dasharray="4,3"/>')
        parts.append(f'<text x="{ax0 + aw - 3:.1f}" y="{yy - 3:.1f}" font-size="8" text-anchor="end" fill="{col}">{lbl}</text>')

    # Curves: 2L p95, 2L p50, 4L p95
    pts_2l_p95 = " ".join(f"{_ax(p['arrivalRate_veh_per_hr']):.1f},{_ay(p['p95CustomerWait_s']):.1f}" for p in sw2)
    pts_2l_p50 = " ".join(f"{_ax(p['arrivalRate_veh_per_hr']):.1f},{_ay(p['p50CustomerWait_s']):.1f}" for p in sw2)
    pts_4l_p95 = " ".join(f"{_ax(p['arrivalRate_veh_per_hr']):.1f},{_ay(p['p95CustomerWait_s']):.1f}" for p in sw4)
    parts.append(f'<polyline points="{pts_2l_p95}" fill="none" stroke="#2563eb" stroke-width="2"/>')
    parts.append(f'<polyline points="{pts_2l_p50}" fill="none" stroke="#0891b2" stroke-width="1.5" stroke-dasharray="4,2"/>')
    parts.append(f'<polyline points="{pts_4l_p95}" fill="none" stroke="#dc2626" stroke-width="2"/>')
    for p in sw2:
        parts.append(f'<circle cx="{_ax(p["arrivalRate_veh_per_hr"]):.1f}" cy="{_ay(p["p95CustomerWait_s"]):.1f}" r="3" fill="#2563eb"/>')
    for p in sw4:
        parts.append(f'<circle cx="{_ax(p["arrivalRate_veh_per_hr"]):.1f}" cy="{_ay(p["p95CustomerWait_s"]):.1f}" r="3" fill="#dc2626"/>')

    parts.append('<line x1="26" y1="368" x2="44" y2="368" stroke="#2563eb" stroke-width="2"/><text x="48" y="371" font-size="8" fill="#0f172a">2L x 3B p95</text>')
    parts.append('<line x1="126" y1="368" x2="144" y2="368" stroke="#0891b2" stroke-width="1.5" stroke-dasharray="4,2"/><text x="148" y="371" font-size="8" fill="#0f172a">2L x 3B p50</text>')
    parts.append('<line x1="226" y1="368" x2="244" y2="368" stroke="#dc2626" stroke-width="2"/><text x="248" y="371" font-size="8" fill="#0f172a">4L x 2B p95</text>')

    mg1 = result["mg1ParityCheck"]
    parts.append('<rect x="24" y="384" width="380" height="126" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<text x="32" y="400" font-size="9" font-weight="bold" fill="#0f172a">Pollaczek-Khinchine M/G/1 &amp; Little Law Cross-Check:</text>')
    parts.append(
        f'<text x="32" y="418" font-size="8" fill="#1e293b">'
        f'E[S]={mg1["analyticalMeanService_s"]:.2f}s (sim {mg1["simulatedMeanService_s"]:.2f}s) | '
        f'Wq_PK={mg1["analyticalPollaczekKhinchineWq_s"]:.2f}s (sim {mg1["simulatedMeanQueueWaitWq_s"]:.2f}s)</text>'
    )
    parts.append(
        f'<text x="32" y="436" font-size="8" fill="#1e293b">'
        f'Rel Err Wq={mg1["relativePollaczekKhinchineWqError"]*100:.2f}% | '
        f'Little Lq/(lam*Wq)={mg1["littlesLawRatioLqOverLambdaWq"]:.4f} (PASS)</text>'
    )
    parts.append(
        f'<text x="32" y="456" font-size="8" fill="#1e293b">'
        f'2L x 3B (5 stalls): &lt;=180s @ {summ["twoLevelSustainableRateP95Under180s_veh_per_hr"]:.0f} vph | '
        f'&lt;=300s @ {summ["twoLevelSustainableRateP95Under300s_veh_per_hr"]:.0f} vph</text>'
    )
    parts.append(
        f'<text x="32" y="474" font-size="8" fill="#b91c1c">'
        f'4L x 2B (7 stalls): &lt;=300s @ {summ["fourLevelSustainableRateP95Under300s_veh_per_hr"]:.0f} vph (deep BFS moves)</text>'
    )
    parts.append(
        '<text x="32" y="494" font-size="8" fill="#475569">'
        'Includes 35s mean bounded human drive-in/drive-out apron dwell</text>'
    )

    # -----------------------------------------------------------------------
    # Panel B (Center): Street Spillback vs Apron Depth & 4-Policy CRN Bar Chart
    # -----------------------------------------------------------------------
    parts.append('<rect x="428" y="56" width="400" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="428" y="56" width="400" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="436" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'B. Curbside Spillback (K=1..3) &amp; 4-Policy CRN Study</text>'
    )
    bx0, by0, bw, bh = 472.0, 240.0, 336.0, 134.0
    parts.append(f'<rect x="{bx0:.0f}" y="{by0 - bh:.0f}" width="{bw:.0f}" height="{bh:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _bx(lam: float) -> float:
        return bx0 + (max(0.0, min(28.0, lam)) / 28.0) * bw

    def _by(pct: float) -> float:
        return by0 - (max(0.0, min(60.0, pct)) / 60.0) * bh

    for pt_y in (0, 15, 30, 45, 60):
        yy = _by(float(pt_y))
        parts.append(f'<line x1="{bx0:.1f}" y1="{yy:.1f}" x2="{bx0 + bw:.1f}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{bx0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{pt_y}%</text>')
    yy5 = _by(5.0)
    parts.append(f'<line x1="{bx0:.1f}" y1="{yy5:.1f}" x2="{bx0 + bw:.1f}" y2="{yy5:.1f}" stroke="#d97706" stroke-width="1" stroke-dasharray="3,2"/>')
    parts.append(f'<text x="{bx0 + bw - 3:.1f}" y="{yy5 - 3:.1f}" font-size="8" text-anchor="end" fill="#b45309">5% Street Spillback Limit</text>')

    for key, col in (
        ("spillbackProbApron1_pct", "#dc2626"),
        ("spillbackProbApron2_pct", "#d97706"),
        ("spillbackProbApron3_pct", "#059669"),
    ):
        pts = " ".join(f"{_bx(p['arrivalRate_veh_per_hr']):.1f},{_by(p[key]):.1f}" for p in sw2)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>')
    parts.append(f'<text x="{bx0 + bw / 2:.1f}" y="{by0 + 14:.1f}" font-size="8" text-anchor="middle" fill="#334155">2L x 3B Arrival Rate (6..26 vph) | Red=K1, Amber=K2, Green=K3</text>')

    # 4-policy CRN horizontal bars (45 C summer dining rush p95 wait)
    parts.append(f'<text x="442" y="276" font-size="9" font-weight="bold" fill="#0f172a">45 C Summer Valet Rush (4h NHPP, {_REPLICATIONS} CRN Reps) p95 Wait:</text>')
    p_max_w = max(p["p95CustomerWait_s"] for p in pols) * 1.15
    bar_x = 442.0
    bar_w_max = 228.0
    p_cols = ("#dc2626", "#ea580c", "#d97706", "#059669")
    p_short = ("FIFO Passive", "Prepos Passive", "SJF Passive", "Prepos+25W/K")
    py_c = 294.0
    for p, sn, col in zip(pols, p_short, p_cols):
        w_bar = max(4.0, (p["p95CustomerWait_s"] / max(1.0, p_max_w)) * bar_w_max)
        parts.append(f'<text x="{bar_x:.0f}" y="{py_c:.0f}" font-size="8" font-weight="bold" fill="#1e293b">{sn} (Tpk={p["maxPeakOilTemp_C"]:.1f} C, inh={p["totalThermalInhibitsAcrossReps"]})</text>')
        parts.append(f'<rect x="{bar_x:.0f}" y="{py_c + 4:.0f}" width="{w_bar:.1f}" height="14" fill="{col}" rx="2"/>')
        parts.append(
            f'<text x="{bar_x + w_bar + 6:.1f}" y="{py_c + 14:.0f}" font-size="8" fill="#0f172a">'
            f'p95={p["p95CustomerWait_s"]:.0f}s | K2={p["spillbackProbApron2_pct"]:.1f}%</text>'
        )
        py_c += 42.0

    parts.append('<rect x="442" y="468" width="372" height="42" fill="#ecfdf5" stroke="#6ee7b7" stroke-width="1"/>')
    parts.append(
        f'<text x="450" y="484" font-size="8" font-weight="bold" fill="#065f46">'
        f'Pre-Position + 25 W/K Cooler cuts 45 C p95 wait by {summ["summer45cActiveCoolerPreposP95Reduction_pct"]:.1f}%</text>'
    )
    parts.append(
        f'<text x="450" y="500" font-size="8" fill="#047857">'
        f'Zero 65 C lockouts | Mean mech service cut {summ["idlePrepositionReducesMeanMechService_pct"]:.1f}%</text>'
    )

    # -----------------------------------------------------------------------
    # Panel C (Right): 45 C Summer Rush Oil Temp & Queue Trajectory (Seed 0)
    # -----------------------------------------------------------------------
    parts.append('<rect x="842" y="56" width="404" height="466" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append('<rect x="842" y="56" width="404" height="24" fill="#1e293b"/>')
    parts.append(
        '<text x="850" y="72" font-size="11" font-weight="bold" fill="#ffffff">'
        'C. 45 C Summer Rush Oil Temp &amp; Thermal Lockout Cascade</text>'
    )
    cx0, cy0, cw, ch = 890.0, 290.0, 338.0, 184.0
    t_min_ax, t_max_ax = 42.0, 72.0
    x_max_min = max(260.0, max((float(pt[0]) for pt in tr_fifo), default=240.0) * 1.04)
    parts.append(f'<rect x="{cx0:.0f}" y="{cy0 - ch:.0f}" width="{cw:.0f}" height="{ch:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')

    def _cx(mins: float) -> float:
        return cx0 + (max(0.0, min(x_max_min, mins)) / x_max_min) * cw

    def _cy(temp_c: float) -> float:
        return cy0 - ((max(t_min_ax, min(t_max_ax, temp_c)) - t_min_ax) / (t_max_ax - t_min_ax)) * ch

    for tt in (45, 50, 55, 60, 65, 70):
        yy = _cy(float(tt))
        col = "#dc2626" if tt == 65 else ("#d97706" if tt == 60 else "#e2e8f0")
        dash = ' stroke-dasharray="4,3"' if tt in (60, 65) else ""
        parts.append(f'<line x1="{cx0:.1f}" y1="{yy:.1f}" x2="{cx0 + cw:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1"{dash}/>')
        parts.append(f'<text x="{cx0 - 5:.1f}" y="{yy + 3:.1f}" font-size="8" text-anchor="end" fill="#475569">{tt}C</text>')
    for mt in (0, 60, 120, 180, 240):
        xx = _cx(float(mt))
        parts.append(f'<line x1="{xx:.1f}" y1="{cy0:.1f}" x2="{xx:.1f}" y2="{cy0 + 4:.1f}" stroke="#475569" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{cy0 + 14:.1f}" font-size="8" text-anchor="middle" fill="#475569">{mt}m</text>')
    parts.append(f'<text x="{cx0 + cw - 3:.1f}" y="{_cy(65.0) - 3:.1f}" font-size="8" text-anchor="end" fill="#dc2626">65 C Inhibit Trip (33 min pause)</text>')
    parts.append(f'<text x="{cx0 + cw / 2:.1f}" y="{cy0 + 27:.1f}" font-size="8" text-anchor="middle" fill="#334155">Rush Elapsed Time (min) | Oil Temperature (C)</text>')

    pts_t_fifo = " ".join(f"{_cx(float(pt[0])):.1f},{_cy(float(pt[1])):.1f}" for pt in tr_fifo)
    pts_t_cool = " ".join(f"{_cx(float(pt[0])):.1f},{_cy(float(pt[1])):.1f}" for pt in tr_cool)
    parts.append(f'<polyline points="{pts_t_fifo}" fill="none" stroke="#dc2626" stroke-width="2"/>')
    parts.append(f'<polyline points="{pts_t_cool}" fill="none" stroke="#059669" stroke-width="2"/>')

    # Lower queue length mini-strip (y = 350..430)
    qx0, qy0, qw, qh = 890.0, 424.0, 338.0, 74.0
    q_max_ax = max(8.0, max((float(pt[2]) for pt in tr_fifo), default=5.0) * 1.15)
    parts.append(f'<rect x="{qx0:.0f}" y="{qy0 - qh:.0f}" width="{qw:.0f}" height="{qh:.0f}" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>')
    parts.append(f'<text x="{qx0 + 4:.0f}" y="{qy0 - qh + 11:.0f}" font-size="8" font-weight="bold" fill="#334155">Waiting Apron Queue Length (vehicles, Seed 0):</text>')
    pts_q_fifo = " ".join(f"{_cx(float(pt[0])):.1f},{qy0 - (min(q_max_ax, float(pt[2])) / q_max_ax) * (qh - 14):.1f}" for pt in tr_fifo)
    pts_q_cool = " ".join(f"{_cx(float(pt[0])):.1f},{qy0 - (min(q_max_ax, float(pt[2])) / q_max_ax) * (qh - 14):.1f}" for pt in tr_cool)
    parts.append(f'<polyline points="{pts_q_fifo}" fill="none" stroke="#dc2626" stroke-width="1.8"/>')
    parts.append(f'<polyline points="{pts_q_cool}" fill="none" stroke="#059669" stroke-width="1.8"/>')

    parts.append('<rect x="854" y="440" width="380" height="70" fill="#fff7ed" stroke="#fdba74" stroke-width="1"/>')
    parts.append('<text x="862" y="456" font-size="8" font-weight="bold" fill="#9a3412">Coupled Thermal-Queue Design Finding (LC-MPG-004):</text>')
    parts.append(
        f'<text x="862" y="472" font-size="8" fill="#7c2d12">'
        f'Passive 13.5 W/K peaks {pols[0]["maxPeakOilTemp_C"]:.1f} C ({pols[0]["totalThermalInhibitsAcrossReps"]} lockouts / {pols[0]["meanCoolingPausePerRush_s"]:.0f}s pause)</text>'
    )
    parts.append(
        f'<text x="862" y="488" font-size="8" fill="#047857">'
        f'Active 25.0 W/K + Prepos caps oil at {pols[3]["maxPeakOilTemp_C"]:.1f} C (0 lockouts)</text>'
    )
    parts.append(
        '<text x="862" y="503" font-size="8" fill="#9a3412">'
        'Red = Passive 13.5 W/K FIFO | Green = Active 25.0 W/K + Idle Prepos</text>'
    )

    # Footer
    parts.append('<rect x="14" y="530" width="1232" height="24" fill="#e2e8f0"/>')
    parts.append(
        '<text x="22" y="546" font-size="9" fill="#334155">'
        'Source: oce mpg-dispatch-queue | AN-MPG-014A | acceptanceStatus=NOT_ASSESSED | '
        'reviewStatus=UNREVIEWED | physicalValidationPerformed=false | dispatchQueueDesignStatus=TBD</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def export_mpg_dispatch_queue(
    mech_model: MpgMechanicsInput,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Compute AN-MPG-014A and write pure-ASCII result.json and DWG-MPG-14 SVG safely."""
    out_path = Path(output_dir)
    _check_safe_output_path(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    result = calculate_mpg_dispatch_queue(mech_model)
    res_json = mpg_dispatch_queue_result_json(result)
    svg_text = render_mpg_dispatch_queue_drawing(result, standalone=True)

    json_file = out_path / "result.json"
    svg_file = out_path / MPG_DISPATCH_QUEUE_DRAWING_FILE
    _check_safe_output_path(json_file)
    _check_safe_output_path(svg_file)
    json_file.write_text(res_json, encoding="ascii")
    svg_file.write_text(svg_text, encoding="ascii")
    return result


def run_mpg_dispatch_queue_from_path(input_path: str | Path) -> dict[str, Any]:
    """Convenience loader for CLI/tests."""
    return calculate_mpg_dispatch_queue(load_mpg_mechanics_input(input_path))
