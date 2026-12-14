<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-CTL-01 <-> ACMS-01 Engineering Alignment, Safety Gate & Pinch Coordination Analysis

**Status:** AI-authored concept-only engineering simulation and verification report (evidence grades **C cited** and **D asserted** only; no **A measured** or **B tested** record exists). Every numeric output below is a `target`, `assumption`, `TBD`, `arithmetic pin`, or `simulated` result. **All 12 ACMS gates remain `unsigned`.** `BUNKER-01` remains **non-habitable**. Overall corpus compliance verdict remains **DOES NOT SERVE**. No physical machine, bench rig, or build authorization exists.

**Interactive offline viewer:** [acms-engineering.html](acms-engineering.html) (generated deterministically from the same local Python modules via `PYTHONPATH=src python3 -m open_construction_equipment acms-engineering`, zero external resources, strict offline SHA-256 CSP).

## 1. Scope, provenance & epistemic boundaries

This analysis advances the mechanical, robotics, protective-safety, and multi-machine coordination engineering of ACMS-01 ([projects/acms01/](../projects/acms01/README.md)) directly against the live Open Construction Equipment (`OCE-CTL-01`) baseline:

- **Direct runtime inputs (parsed at runtime):**
  - [design-inputs.json](../hardware/ctl01/design-inputs.json): 24 parameters — 8 `target`, 6 `assumption`, and **10 `TBD`** (`DI-STR-001`, `DI-STR-002`, `DI-HYD-002`, `DI-HYD-003`, `DI-FST-001`, `DI-THM-001`, `DI-BRK-001`, `DI-ENV-001`, `DI-MFG-001`, `DI-SRV-001`). No `TBD` parameter is upgraded to a validated value.
  - [interface-control.md](../hardware/ctl01/interface-control.md): 22 conceptual `IF-*` boundaries across 8 domains (`IF-MEC-001..007`, `IF-HV-001..004`, `IF-LV-001..002`, `IF-SAF-001..002`, `IF-DAT-001..002`, `IF-HYD-001..003`, `IF-THM-001`, `IF-SRV-001`).
  - [ADR-0002-independent-safety-and-simulation.md](decisions/ADR-0002-independent-safety-and-simulation.md): live OCE safety-chain & simulation boundary architecture decision explicitly cross-checked for `DI-SAF-001` and `DI-SOF-001`.
  - [interface-register.csv](../projects/acms01/system/interface-register.csv) (61 rows) and [gate-decision-register.csv](../projects/acms01/system/gate-decision-register.csv) (12 ACMS gates, all `unsigned`).
  - Six pin-checked corpus Markdown files verified on every run by `verify_corpus_pins_live()` (13 structured clauses, reporting `matched_pins`/`total_pins` and `missing_clauses` on drift): [architecture-v1.md](../projects/acms01/system/architecture-v1.md), [p0-demonstration-plan.md](../projects/acms01/system/p0-demonstration-plan.md), [02-building-product-architecture.md](../projects/acms01/deep-dives/02-building-product-architecture.md), [04-construction-machine-suite-and-site-process.md](../projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md), [05-systems-integration-and-commissioning.md](../projects/acms01/deep-dives/05-systems-integration-and-commissioning.md), and [06-autonomous-maintenance-and-repair.md](../projects/acms01/deep-dives/06-autonomous-maintenance-and-repair.md).
- **Normative design references:**
  - [autonomy.md](autonomy.md), [terminology.md](terminology.md), [safety.py](../src/open_construction_equipment/safety.py), and [command_gate.hpp](../firmware/ctl01/command_gate.hpp): `SF1` supervisory gate specification (4 states, 17 reason codes) and OCE safe-state definitions implemented in [acms_safety_gate.py](../src/open_construction_equipment/acms_safety_gate.py).
  - [safety-case-v0.md](../projects/acms01/system/safety-case-v0.md) and [cyber-acceptance-matrix.md](../projects/acms01/system/cyber-acceptance-matrix.md): ACMS hazard (`H-03`..`H-09`), risk-reduction (`RR-02`, `RR-04`), and cyber acceptance (`CY-02`, `CY-10`, `CY-17`, `CY-23`) requirements mapped to the `T4` and `T10` test suites.
- **Standalone execution (stdlib only, offline, deterministic, source-checkout-only):**
  - `PYTHONPATH=src python3 -m open_construction_equipment acms-engineering` (regenerates `docs/acms-engineering.html` and prints summary)
  - `PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --json` (canonical sorted JSON trace)
  - `PYTHONPATH=src python3 -m open_construction_equipment acms-engineering --check` (byte-checks [acms-engineering.html](acms-engineering.html))

---

## 2. Pillar 1 — OCE-CTL-01 <-> ACMS-01 Interface Audit & 10 Contradictions

### 2.1 Interface coverage audit (3 / 22 mapped; 19 unmapped)

Automated cross-checking of all 22 live OCE `IF-*` IDs against all 61 rows of [interface-register.csv](../projects/acms01/system/interface-register.csv) shows only **3 of 22 (13.64%)** appear in the ACMS register (`IF-MEC-003`, `IF-MEC-004`, `IF-SRV-001`), all compressed into the `evidence_artifact` field of a single row (`ACMS-IF-030`).

**`ACMS-IF-030` verified defects:**
1. `safety_security` is set to `none` despite governing a 500 kg mechanical coupler (`IF-MEC-003`/`IF-MEC-004`), carrier stability (`DI-ROC-001`), and zero-energy service isolation (`IF-SRV-001`).
2. `verification` is `payload-check-none` — a non-verification placeholder.
3. `from_actor=ctl-01`, `to_actor=survey-truth`, `medium=metrology` overloads a metrology row with mechanical payload, coupler, and service boundaries while leaving **19 OCE boundaries unmapped**, including:
   - Mechanical / structural & load holding: `IF-MEC-001`, `IF-MEC-002`, `IF-MEC-005`, `IF-MEC-006`, `IF-MEC-007` (positive mechanical arm support independent of hydraulics).
   - High-voltage & charging: `IF-HV-001..004` (96 V LFP pack/BMS, traction inverters, pump inverter, external charger interlock).
   - Low-voltage & manual controls: `IF-LV-001..002`.
   - Independent protective chain: `IF-SAF-001..002` (e-stop/interlocks -> drives/contactors/valves).
   - Data & supervisory boundary: `IF-DAT-001..002` (sensor validity and sim-only command channel).
   - Electro-hydraulics & thermal: `IF-HYD-001..003` (lift/tilt only, zero auxiliary circuit) and `IF-THM-001`.

### 2.2 Ten programmatically verified engineering contradictions (`ENG-C01`..`ENG-C10`)

Every contradiction below is evaluated programmatically in [acms_alignment.py](../src/open_construction_equipment/acms_alignment.py) and tested in [test_acms_oce_engineering.py](../tests/test_acms_oce_engineering.py):

| ID | Severity | Contradiction | Quantitative Margin (`target`/`TBD`/`simulated`) |
|---|---|---|---|
| `ENG-C01` | CRITICAL | `ACMS-IF-030` scope/safety defect & 19 unmapped OCE `IF-*` boundaries; `DD04-MC-02` vs. `OCE-CTL-01` | 3/22 mapped (-19); 3 `ACMS-IF-030` defects; `MC-02` exceeds `DI-ROC-001` by +400 kg (900 vs. 500 kg) and `DI-BAT-E001` by +15 kWh (45 vs. 30 kWh); `DI-HYD-001` has no auxiliary hydraulic circuit |
| `ENG-C02` | CRITICAL | `T4` `PLr d` stop-matrix speed omissions & 15% downhill slope braking | 3 site vehicles faster than 1.20 m/s omitted (`OCE-CTL-01` manual 1.67 m/s, `MC-06` 2.22 m/s, tractor 4.17 m/s); at 15% downhill, 1.20 m stop needs 2.80 m/s² (`mu=0.289`) for CTL-01 manual, 3.98 m/s² (`mu=0.410`) for `MC-06`, and 12.54 m/s² (`mu=1.293`, infeasible) for site tractors |
| `ENG-C03` | HIGH | Crawler mass/payload mismatch vs. modules & cartridges | `DD06-FLT-002` 8 kg arm vs. 20 kg module (-12 kg) and 35–70 kg cartridges (-27 to -62 kg); `M2` 80 kg mass vs. 180 kg AHU/ERV (-100 kg) and 250 kg bay cap (-170 kg) |
| `ENG-C04` | HIGH | 2,100 mm gallery clear height vs. 2,100 mm cartridges + bay opening + hoist | `DD02-CT-02`/`CT-06` 2,100 mm tall (0 mm clearance); cell + 25 mm opening = 2,125 mm (-25 mm); plus 150–350 mm overhead hoist stack = -175 to -375 mm deficit |
| `ENG-C05` | HIGH | Indoor S4A/S4B construction robot geometric clashes | `MC-07` diagonal 1.836 m > 1.80 m gallery (-36 mm); `MC-08` height 2.10 m vs. 2.10 m ceiling (0 mm); `MC-09` width 1.30 m > 1.20 m service door (-100 mm) and diagonal 2.729 m |
| `ENG-C06` | CRITICAL | 600 mm bay recessed 250 mm into 312 mm exterior wall & axial pull-out | 250 mm recess cuts 100% of the 250 mm printed structural concrete shell (0 mm concrete left, only 62 mm cavity + skin); axial pull-out 600 + 1,100 mm = 1,700 mm fails 1,350 mm pinch (-350 mm) and 1,450 mm net aisle (-250 mm) |
| `ENG-C07` | HIGH | `ACC-006` 1.2 m turn vs. `M2` 1.304 m diagonal & 1.80 m turn node | `M2` diagonal 1.3038 m exceeds 1.20 m turn circle (-104 mm) and `ACC-006` is -600 mm below v1's 1.80 m turn-node rule; even as centerline radius `R_c=1.20 m`, an orthogonal 0.90 m inner corner sits at `1.0607 m` while `M2` sweeps `R_in=0.85 m` (fails, margin `-0.211 m` / `-0.2107 m`; `R_out=1.645 m`) |
| `ENG-C08` | MEDIUM | Coupler family/port-count mismatch | 7 families named in v1 s8 (`F-PWR`, `F-DATA`, `F-SUP`, `F-RET`, `F-CON`, `F-AIR`, `F-REF`) vs. 6 tested in `T1` (-1 family) vs. 4 keyed + condensate plate (-2 unallocated: `F-AIR`, `F-REF`) |
| `ENG-C09` | HIGH | Pipe crawler vs. drain manifold, unspecified `MC-12..14`, battery module split | `DD06-FLT-006` (DN 100–400) cannot enter `DD05-MOD-006` (40–75 mm, -25 to -60 mm); `MC-12..MC-14` lack envelopes (`TBD`); `DD05-MOD-012` 55 kg contradicts v1's 11 × 20 kg pack (-35 kg) |
| `ENG-C10` | HIGH | Cross-fleet power/voltage mismatch & site buffer deficit | `OCE-CTL-01` 96 V / 30 kWh LFP vs. 48 V / 10 A (480 W) maintenance docks (2:1 voltage mismatch; 62.5 h ideal recharge); `ACMS-IF-020` 300 kWh floor vs. v1 s11 480 kWh dual-bank buffer (-180 kWh total; -60 kWh below 360 kWh 4 h essential reserve) |

### 2.3 Bounded parametric sensitivity over `TBD` OCE parameters

Because `DI-BRK-001`, `DI-STR-001`, `DI-HYD-002`, and `DI-THM-001` remain `TBD`, [acms_alignment.py](../src/open_construction_equipment/acms_alignment.py) evaluates bounded sweeps rather than inventing single specs:

- **Braking (`DI-BRK-001`, 1.5–4.5 m/s² on 15% downhill, 100 ms response, 1.20 m clearance):** At `a_brake = 2.0 m/s²`, `OCE-CTL-01` manual (`1.67 m/s`) needs `2.71 m` (ODD speed cap drops to `1.09 m/s`); at `2.5 m/s²` it still needs `1.50 m` (cap `1.48 m/s`); `>= 2.80 m/s²` is required for `1.67 m/s` to clear `1.20 m`.
- **Longitudinal tipping (`DI-STR-001` / `DI-ROC-001`, 2,200 kg + 500 kg ROC on 15% downhill):** Swept across track contact length `1.10–1.50 m`, vehicle CG height `0.55–0.85 m`, and load overhang `0.50–0.90 m`: static tipping factors span `1.97–4.91x` (`9/27` cases fall below the `2.86x` ISO 14397-1 35% tracked-loader starting point). Coupled with emergency braking at `3.0 m/s²`, forward inertial pitch reduces dynamic tipping factors to `1.21–3.43x` (`3/27` cases drop below `1.5x`).
- **Hydraulics (`DI-HYD-002` bounded by `DI-HYD-P001` 10 kW, `eta=0.85` assumed):** Relief pressures `16–25 MPa` cap flow to `31.88–20.40 L/min`, with zero auxiliary hydraulic port for rotary/auger tools (`DI-HYD-001`).
- **Thermal / endurance (`DI-THM-001` & 30 kWh LFP, 85% usable SoC, 88% efficiency):** Mean duty fractions of `20%–75%` of `40 kW` installed motors yield `2.80–0.75 h` runtime per charge (`3.57–13.37` charges per 10 h shift) and `1.09–4.09 kW` continuous waste heat.

---

## 3. Pillar 2 — OCE Safety Gate (`SF1`/`SF0`), Signed Envelopes (`CY-23`) & `P-1 T4` Physics

### 3.1 Exact `SF1` supervisory gate contract

[acms_safety_gate.py](../src/open_construction_equipment/acms_safety_gate.py) maintains strict parity with [SafetySupervisor](../src/open_construction_equipment/safety.py), [command_gate.hpp](../firmware/ctl01/command_gate.hpp), and [autonomy.md](autonomy.md) (4 states: `disabled`, `armed`, `stopped`, `fault`; 17 reason codes):

- Exact timeout equality (`age == timeout`) is fresh; strictly exceeding (`age > timeout`) latches `STALE_HEARTBEAT` or `STALE_LOCALIZATION`.
- Non-numeric, boolean, `NaN`/`Inf`, or negative freshness ages latch `fault` with `INVALID_TELEMETRY` without triggering stale misclassification; invalid or negative timestamps emit `INVALID_TIME`.
- `HUMAN_PAUSE` and `MANUAL_OVERRIDE` latch `stopped` from non-fault states and **never** downgrade an already-latched `fault` or overwrite its fault causes.
- Cause clearing never auto-resumes motion. Reset requires `stopped` or `fault`, zero command (`RESET_REQUIRES_ZERO` otherwise), and zero active causes (`RESET_CAUSE_ACTIVE` otherwise), transitioning strictly to `disabled` (`RESET_COMPLETE`). Arming requires a separate zero-command request (`ARM_REQUIRES_ZERO` otherwise).
- `GeofenceBox` and general simple/concave `GeofencePolygon` full-footprint containment (`footprint_radius + safety_margin`), circular obstacle clearance, and tilt limit are evaluated independently so invalid tilt telemetry never masks a geofence/obstacle violation (and vice versa).
- Finite command clamping while `armed` emits `COMMAND_SATURATED` without creating or clearing a safety decision.

### 3.2 Controller-side signed command envelope verification (`ACMS-IF-016` / `CY-17` / `CY-23`)

`ControllerCommandVerifier` independently verifies HMAC-SHA256 signature (simulated bench verifier, not certified HSM), controller `device_id`, map `epoch_id` (`DD09-TRUTH-007`), active `lease_id` and expiry on the controller's monotonic clock, strictly monotonic per-controller `sequence`, kinematic/payload envelope bounds, independent machine health status/freshness (`CY-17`), calibration currency (`DD09-HEALTH-001`), and independent local `SF0` / `SF1` state. In scenario `T4-07`, 10 of 10 adversarial/fault cases — including a compromised planner holding the valid signing key while `SF0` inhibit is active — are rejected before motion (`0.0 m/s`).

### 3.3 Downhill stopping distances, ODD speed caps & safe-state mechanics (`P-1 T4`)

Using $d_{\text{stop}} = v\,t_{\text{resp}} + \frac{v^2}{2(a_{\text{brake}} - g\sin\theta)}$ with $g = 9.80665\text{ m/s}^2$, 15% downhill grade ($\sin\theta = 0.14834$, $g\sin\theta = 1.4547\text{ m/s}^2$), $t_{\text{resp}} = 0.10\text{ s}$, and reference $a_{\text{brake}} = 3.0\text{ m/s}^2$ (`DI-BRK-001` `TBD`):

| Profile | Speed (m/s) | In T4? | Stop @ 15% (m) | Req. Decel (m/s²) | Req. $\mu$ | ODD $v_{\max}$ (m/s) | 1.20 m Rule |
|---|---:|---|---:|---:|---:|---:|---|
| `T4-PROXY-LOW` | 0.30 | Yes | 0.059 | 1.49 | 0.154 | 1.78 | Pass (sim) |
| `T4-PROXY-HIGH` / `M2` | 0.60 | Yes | 0.176 | 1.61 | 0.166 | 1.78 | Pass (sim) |
| `OCE-CTL-01-SIM` | 0.80 | **No** | 0.287 | 1.74 | 0.179 | 1.78 | Pass (sim) |
| `T4-CRANE` (`MC-05`) | 0.83 | Yes | 0.306 | 1.76 | 0.182 | 1.78 | Pass (sim) |
| `DD04-MC-02` (4 km/h) | 1.11 | **No** | 0.511 | 2.02 | 0.208 | 1.78 | Pass (sim) |
| `T4-PRINTER` (`MC-03`) | 1.20 | Yes | 0.586 | 2.12 | 0.219 | 1.78 | Pass (sim) |
| `OCE-CTL-01-MANUAL` (6 km/h) | 1.67 | **No** | 1.065 | 2.80 | 0.289 | 1.78 | Pass (TBD ref); fails if $a_{\text{brake}} < 2.80$ |
| `DD04-MC-06` (8 km/h, 8 t) | 2.22 | **No** | **1.820** | **3.98** | **0.410** | 1.78 | **Fail / Cap** |
| `SITE-TRACTOR` (15 km/h, 20 t) | 4.17 | **No** | **6.034** | **12.54** | **1.293** | 1.78 | **Infeasible / Cap** |

**Safe-state distinction ([terminology.md](terminology.md)):** Torque-off alone on a 15% slope allows $+1.455\text{ m/s}^2$ downhill freewheel acceleration (`3.928 kN` gravity component on a 2,700 kg loaded CTL-01), crossing `1.20 m` from `0.80 m/s` in **0.85 s** at **2.03 m/s** (`1.28 s` from rest). De-energizing hydraulics alone exposes a raised 500 kg ROC to creep or hose-burst drop. Safe-state attainment requires independent `SF0` spring-applied holding braking (`IF-SAF-001/002`, `DI-BRK-001`, illustrative `>= 2x` static hold = `7.86 kN`), load-holding checks (`IF-HYD-002`), and positive mechanical arm support (`IF-MEC-007`) before service entry.

All 8 deterministic `P-1 T4` fault-injection scenarios (`T4-01` brake failure, `T4-02` drive/encoder runaway, `T4-03` stuck-open hydraulic valve, `T4-04` shutter interlock, `T4-05` BMS thermal fault, `T4-06` sensor blinding, `T4-07` compromised planner `CY-23`, `T4-08` person-in-zone stop) verify fail-closed zeroing and strict reset-to-`disabled` semantics in [acms_safety_gate.py](../src/open_construction_equipment/acms_safety_gate.py).

---

## 4. Pillar 3 — `P-1 T10` Two-Machine Coordination & 1.35 m Pinch Recovery

[acms_pinch_coordination.py](../src/open_construction_equipment/acms_pinch_coordination.py) models the normative gallery network from [architecture-v1.md](../projects/acms01/system/architecture-v1.md) sections 6 and 9:

- **Geometry & swept-OBB verification:** `M2` is `1.10 x 0.70 m`, whose exact diagonal is $\sqrt{1.10^2 + 0.70^2} = 1.30384\text{ m}$ (rather than the rounded `1.30 m` quoted in v1 s6). In the `1.35 m` pinch (`y = 1.50..2.85 m`, centerline `y = 2.175 m` under the one-sided `450 mm` bay+shutter projection), exact diagonal margin is **46.16 mm** (3.84 mm below the nominal 50 mm margin), while straight travel provides **325.0 mm per side**. Turns are enforced strictly at `>= 1.80 m` nodes and prohibited in both the `1.35 m` pinch and the `0.90 m` terminal alcove. Every replay frame transition is continuously verified via sub-decimeter (`<= 0.05 m` / `<= 2 deg`) swept-OBB wall clearance, SAT inter-machine OBB clearance, kinematic speed compliance, and dual-stop hold invariants.
- **Five deterministic `T10` scenarios (`T10-S1..T10-S5`):**
  1. `T10-S1` (Nominal opposing handover): Rejects overlapping pinch request; completes reservation handover in **1.5 s** (`<= 2.0 s`); docks straight into `0.90 m` terminal (`50.0 mm` nose clearance, `100.0 mm/side`); `0.0 N` contact, `1.159 m` min OBB clearance, max speed `0.600 m/s`, zero pinch turns.
  2. `T10-S2` (Lease expiry dual stop): Fresh at exact `2.0 s` boundary; at `2.05 s`, **both** `M2-A` and `M2-B` latch simultaneously (`dual_stop_latched=True`, `sf0_latched_machines=["M2-A", "M2-B"]`, per-machine `sf0_latched=True`, `sf0_reason="LEASE_EXPIRED(M2-A)"`, `holding_brake_engaged=True`, `stop_latency_s=0.10 s`), velocities zeroed, subsequent leases denied, `325.0 mm` pinch wall clearance.
  3. `T10-S3` (Opposing pinch deadlock): Wait-for cycle detected (`1.5 s`); `M2-A` turns in-place at `1.80 m` `PINCH_NORTH` and yields into `PASSING_BAY` without turning in pinch; deadlock resolved in **22.5 s** (`<= 30.0 s` budget), max speed `0.562 m/s`, `181.7 mm` min swept wall clearance.
  4. `T10-S4` (Stranded crawler — Stage 1 Remote Recovery): Dual `SF0` stop latched; unprotected pinch entry attempt **blocked**; remote arm stow + verified dual-stop release to `M2-A` only (`M2-B` stays `SF0`-held); `<= 0.30 m/s` straight reverse to `REFUGE_BAY` in **120.0 s** (`<= 600 s`), **0 unprotected entries**.
  5. `T10-S5` (Stranded crawler — Full Ladder to Stage 3 Tow): Dual `SF0` stop; unprotected entry attempt **blocked**; Stage 1 Remote fails -> Stage 2 Controlled Manual fails -> Stage 3 Tow proceeds only after verified arm-secured lock + `ACMS-IF-043` LOTO prove-dead + stored-energy release + mechanical tow-release; straight tow at `<= 0.15 m/s` to `REFUGE_BAY` in **382.0 s** (`6.37 min <= 10 min`), **0 unprotected entries**.

---

## 5. Open Engineering Questions for the OCE <-> ACMS Roadmap

1. **`ADR-0002` live alignment (`DI-SAF-001` & `DI-SOF-001`):** Both parameters are verified directly against live [ADR-0002-independent-safety-and-simulation.md](decisions/ADR-0002-independent-safety-and-simulation.md), confirming the simulation-only command boundary (`IF-DAT-002`) and independent hardware safety chain (`IF-SAF-001/002`) before any physical build or test.
2. **Resolve `ACMS-IF-030` and the 19 unmapped OCE interfaces:** Replace the overloaded metrology row with explicit safety-classified ACMS register rows for kit-shuttle mechanics, 96 V HV charging (`IF-HV-004`), independent protective braking/inhibit (`IF-SAF-001/002`), and load-holding/service isolation (`IF-MEC-007`, `IF-SRV-001`).
3. **Close `DI-BRK-001` and `DI-STR-001` first in OCE:** Braking deceleration and CG/track-length geometry on a 15% downhill grade directly set both the ACMS ODD speed cap (`ENG-C02`) and the 500 kg ROC stability envelope.
4. **Resolve building vs. fleet envelope contradictions (`ENG-C03..C09`):** Reconcile gallery clear height (`2,100 mm` vs. `2,125 mm` + hoist), exterior-wall structural concrete loss at 250 mm bay recesses, `M2`/`DD06-FLT-002` arm payload (`8 kg` vs. `20–250 kg`), `MC-07/08/09` indoor clearances, and `MC-12..14` missing envelopes before freezing `P-1` mock-bay drawings.
5. **Reconcile energy & charging architectures (`ENG-C10`):** Separate 96 V site fast-charging bays from 48 V indoor maintenance docks and align `ACMS-IF-020` (`300 kWh`) with [architecture-v1.md](../projects/acms01/system/architecture-v1.md) section 11 (`480–1,720 kWh`).
