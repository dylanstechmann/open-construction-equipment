<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-008A: Formal Fault-Tree Analysis, Exhaustive Interlock Model Checking & Cross-Register Safety-Case Closure (OCE-MPG-01)

> **CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`, `NOT_CERTIFIED_PL_SIL_TBD`) — NOT A CERTIFIED SAFETY CASE OR AUTHORIZATION TO BUILD/OPERATE.**
> This note documents the AI-assisted deterministic safety-architecture verification and live traceability audit implemented in `src/open_construction_equipment/mpg_safety_case.py` (`oce mpg-safety-case`, source checkout required). All `12` hazards remain open/unassessed, all `14` safety requirements remain proposed/unverified, all `20` manufacturing QC gates remain unreleased templates, and `safetyCaseReleaseAuthorized` is `false`.

## 1. Purpose and Traceability

`AN-MPG-008A` addresses two explicit analytical verification items in `hardware/mpg01/` plus full corpus-wide closure across the OCE-MPG-01 lifecycle registers:

1. **Boolean Fault-Tree Minimal Cut-Set (MCS) Enumeration (`DI-MPG-SAF-001`):** models four catastrophic top events (`TE-1..TE-4`), computes exact minimal cut sets via MOCUS-style distributive expansion and subsumption minimization, and proves logical equivalence against the unexpanded fault tree across every $2^n$ truth-table assignment.
2. **Exhaustive Bounded State-Space Model Checking (`HZ-MPG-003`):** executes the live `MpgInterlockSupervisor` host reference model (`src/open_construction_equipment/mpg_sim.py`, mirrored in `firmware/mpg01/interlock_gate.hpp`) across all `64` protective fault masks (`2^6`), `4` supervisor states, `8` legal/illegal puzzle geometries, oil thermal hysteresis (`65/60 C`), sequential HPU power capping, invalid telemetry, manual reset/arm discipline, and vehicle envelope boundaries (`INV-01..INV-07`).
3. **Live Cross-Register Traceability & Blocker Audit:** parses live source registers from `hardware/mpg01/`, `maintenance/mpg01/`, and `manufacturing/mpg01/` plus live `AN-MPG-001A`..`AN-MPG-007A` `traceIds` and `AN-MPG-003A` Component FMEA (`FMEA-MPG-01..10`) to prove zero broken references while verifying zero premature closures.

## 2. Fault-Tree Summary (`TE-1`..`TE-4`)

- **`TE-1` — Unintended Elevated Pallet Drop or Under-Pallet Crush (`HZ-MPG-001/005/007/010`):**
  - `10` basic events ($2^{10} = 1,024$ truth-table combinations checked, `0` mismatches), **`13` minimal cut sets (`0` order-1, `4` order-2, `9` order-3), minimum order = `2`**.
  - Surfaces that a 2:1 vertical lift-chain fracture bypasses the cylinder port-mounted counterbalance valve completely, relying on the passive mechanical drop latch (3 order-2 cut sets), while maintenance entry without rated mechanical props + stored energy release is an order-2 procedural/energy cut set (`SR-MPG-013`). Hydraulic hose/seal/rod faults achieve order-3 defense-in-depth (hydraulic failure + CBV failure + passive pawl failure).
- **`TE-2` — Horizontal Shuttle Pinch or Crush with Person in Bay (`HZ-MPG-002/009/010/012`):**
  - `6` basic events ($2^6 = 64$ truth-table combinations checked), **`3` minimal cut sets (`0` order-1, `1` order-2, `2` order-3), minimum order = `2`**.
  - Surfaces that a leftover maintenance safety-bypass jumper combined with a person in the bay forms an order-2 cut set (`SR-MPG-013`, `SVC-MPG-014`).
- **`TE-3` — Vehicle-to-Vehicle Collision (`HZ-MPG-003/012`):**
  - `4` basic events ($2^4 = 16$ truth-table combinations checked), **`4` minimal cut sets (`0` order-1, `4` order-2), minimum order = `2`**.
  - Demonstrates structurally that ordinary PLC or research software faults cannot alone cause a vertical/horizontal vehicle collision without a concurrent failure of the independent hardwired occupancy/mutual-exclusion barrier (`SR-MPG-003`, `SR-MPG-007`).
- **`TE-4` — Structural Gantry Sway Collapse, Weld Fracture, or Anchor Pullout (`HZ-MPG-004/008/011`):**
  - `5` basic events ($2^5 = 32$ truth-table combinations checked), **`4` minimal cut sets (`3` order-1, `1` order-2), minimum order = `1`**.
  - Honestly surfaces **3 structural/manufacturing single-point vulnerabilities** (`BE_OMITTED_DIAGONAL_BRACING`, `BE_CRITICAL_WELD_OR_STEEL_GRADE_DEFECT`, `BE_ANCHOR_OR_SLAB_PUNCHING_FAILURE`) that software cannot mitigate and that require signed PE structural design (`SR-MPG-008`), qualified WPS/PQR + NDT hold points (`SR-MPG-009`, `QC-MPG-004..006`), and foundation/torque witness closure (`QC-MPG-010`).

## 3. Exhaustive Interlock Invariants (`INV-01`..`INV-07`)

- **`INV-01`:** All `63` non-zero protective fault masks across all `4` states and `8` move classes fail closed to `FAULT_LATCHED` (`permitted = False`) with exact cause preservation.
- **`INV-02`:** Zero automatic restart after any latched fault clears, and no direct `arm()` bypass out of `FAULT_LATCHED`.
- **`INV-03`:** `reset()` rejects all `63` active-fault masks (`RESET_CAUSE_ACTIVE`) and nonzero command (`RESET_REQUIRES_ZERO`); clean reset lands in `DISABLED` (never directly `ARMED`).
- **`INV-04`:** `arm()` rejects nonzero command (`ARM_REQUIRES_ZERO`); `DISABLED` blocks motion; clean `ARMED` permits valid moves.
- **`INV-05`:** Hardwired mutual exclusion blocks all illegal grid/occupancy/active-vertical-bay/out-of-bounds moves across all states and fault masks (`MUTUAL_EXCLUSION_BLOCK`).
- **`INV-06`:** Oil thermal hysteresis (`65 C` inhibit / `60 C` resume), sequential HPU power cap (`HPU_POWER_CAP_DEFER`), and fail-closed non-finite/negative/bool telemetry (`LIMIT_SWITCH_FAULT`).
- **`INV-07`:** Vehicle envelope inclusive bounds `(2200 kg, 4.90 x 2.05 x 1.85 m)` pass while all over-limit, zero, negative, `NaN`, `Inf`, and `bool` inputs fail closed (`VEHICLE_OVER_ENVELOPE`).

## 4. Reproduction

Requires a full OCE source checkout (fails closed with exit `2` in an installed wheel because `manufacturing/mpg01/` and `hardware/mpg01/safety/` are not packaged into wheels):

```sh
PYTHONPATH=src python3 -m open_construction_equipment mpg-safety-case \
  --output-dir builds/analysis/mpg-safety-case
```

Outputs written atomically to `builds/analysis/mpg-safety-case/`:
- `result.json` (validated against `schemas/mpg-safety-case-result.schema.json`)
- `DWG-MPG-08-fault-tree-and-safety-traceability.svg` (pure-ASCII 3-panel drawing)

## 5. Explicit Non-Certification Boundaries

- Software model checking verifies the host Python `MpgInterlockSupervisor` reference logic only; it is not an ISO 13849 PL or IEC 61508 SIL certification.
- Live register traceability proves internal documentation consistency only; `HZ-MPG-011` is explicitly disclosed as manufacturing PFMEA/QC-governed rather than an operational DFMEA row.
- Passing `oce mpg-safety-case` never authorizes fabrication, wiring, energization, load testing, or operation.
