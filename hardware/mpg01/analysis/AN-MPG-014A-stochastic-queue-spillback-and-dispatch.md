<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-014A — Multi-Vehicle Stochastic Arrival/Queueing, Street Spillback & Coupled Thermal-Dispatch Screening

**Status:** `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` / `UNREVIEWED` (`physicalValidationPerformed: false`, `fabricationRelease: false`, `dispatchQueueDesignStatus: "TBD"`).
**Scope:** Personal hobby and learning AI-assisted discrete-event operational queueing analysis for **OCE-MPG-01** (`DI-MPG-CAP-001`, `DI-MPG-CYC-001`, `DI-MPG-ENV-D001`, `DI-MPG-HYD-P001`, `DI-MPG-SHUT-P001`, `IF-MPG-DAT-001`, `IF-MPG-HYD-001`, `LC-MPG-004`, `LC-MPG-006`, `SR-MPG-003`, `SR-MPG-007`, `SR-MPG-010`). This note is **not** a municipal traffic-impact study (TIS), driveway permit submittal, measured human-factors trial, or operational release.

---

## 1. Motivation & Live Kinematic/Thermal Coupling

Single-request cycle checks (`AN-MPG-001A` `53.01 s` worst-case mechanical retrieval) and short scripted sequences (`AN-MPG-002A` `14` deterministic dining-rush requests) do not capture stochastic arrival bunching, realistic driver drive-in/drive-out dwell, finite urban driveway queue depth (`DI-MPG-ENV-D001`), or multi-hour `45 C` summer hydraulic oil lockouts (`LC-MPG-004`, `SR-MPG-010`).

`src/open_construction_equipment/mpg_dispatch_queue.py` runs a pure-stdlib deterministic seeded discrete-event simulator (`random.Random`, Common Random Numbers across policies, `30` four-hour replications per regime) coupled live to `AN-MPG-001A` (`examples/analysis/synthetic-mpg001.json`):

- **Live kinematic timings:** `t_interlock = 12.0 s`, single-bay UHMWPE chain shuttle `t_shuttle = 16.89 s`, single-tier `2:1` hydraulic lift/lower `t_lift = 24.118 s`, bounded triangular human drive-in/drive-out apron dwell `(20, 30, 55) s` (exact mean `35.0 s`).
- **Live hydraulic thermal basis (`AN-MPG-001A` / `AN-MPG-002A` / `AN-MPG-010A`):** `55 L` ISO VG 46 reservoir thermal capacity `C_oil = 93,307.5 J/K`, passive tank convection `UA = 13.5 W/K`, active air-blast oil cooler `UA = 25.0 W/K` (exceeding `AN-MPG-010A` `23.35 W/K`), loaded lift heat `12.731 kJ`, loaded lowering heat `50.311 kJ`, empty-pallet mass ratio `380 / 2,580 = 0.1473`, hardwired `65.0 C` inhibit / `60.0 C` hysteresis resume (`SR-MPG-010`).

---

## 2. Pillar 1 — Analytical Pollaczek-Khinchine `M/G/1` & Little's Law Mathematical Cross-Check

Before introducing state-dependent puzzle evolution and thermal lockouts, the discrete-event engine is verified on a stationary `M/G/1` queue with live `2L x 3B` service-time moments at target utilization $\rho = 0.55$ ($\lambda = 23.308\text{ veh/hr}$):

$$W_q = \frac{\lambda E[S^2]}{2(1 - \rho)}, \qquad L_q = \lambda W_q$$

- **Exact analytical values:** $E[S] = 84.949\text{ s}$, $E[S^2] = 8,323.6\text{ s}^2$, $W_q = 59.879\text{ s}$, total wait $W = 144.828\text{ s}$, $L_q = 0.3877\text{ veh}$.
- **Seeded DES (`30,000` measured customers after warm-up):** $\hat{E}[S] = 84.877\text{ s}$ (`0.085%` error), $\hat{W}_q = 56.253\text{ s}$ (`6.06%` statistical error), Little's Law ratio $L_q / (\lambda W_q) = 1.000000$, `parityVerified = true`.

---

## 3. Pillar 2 — `2L x 3B` vs. `4L x 2B` Capacity Sweep & Finite Curbside Street Spillback (`DI-MPG-ENV-D001`)

Evaluating `30` four-hour homogeneous Poisson replications at `25 C` baseline across all stalls with live state-dependent puzzle rearrangement (exact `5`-pallet conservation on `2L x 3B`, exact BFS shortest-move table on `4L x 2B`):

### `2L x 3B` Baseline (`5` Stalls, `1` Open Ground Lane)

| Arrival Rate $\lambda$ (veh/hr) | Util $\rho$ | Mean Mech (s) | Mean Wait (s) | `p50` Wait (s) | `p95` Wait (s) | `p99` Wait (s) | `K=1` Spillback | `K=2` Spillback | `K=3` Spillback | `p95 <= 180s` | `p95 <= 300s` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `6.0` | `0.138` | `34.4` | `76.2` | `74.5` | `125.8` | `174.6` | `0.71%` | `0.00%` | `0.00%` | PASS | PASS |
| `10.0` | `0.240` | `35.8` | `84.2` | `79.0` | **`166.0`** | `237.3` | `2.59%` | `0.42%` | `0.08%` | **PASS** | PASS |
| `14.0` | `0.324` | `35.4` | `94.4` | `83.0` | `196.5` | `266.2` | **`7.53%`** | `1.10%` | `0.06%` | FAIL | PASS |
| `18.0` | `0.440` | `35.4` | `106.5` | `88.2` | **`230.6`** | `328.8` | `14.08%` | `3.08%` | `0.91%` | FAIL | **PASS** |
| `22.0` | `0.549` | `35.7` | `133.4` | `98.4` | `321.8` | `532.3` | `24.10%` | `10.45%` | `3.86%` | FAIL | FAIL |
| `26.0` | `0.611` | `35.2` | `140.6` | `109.8` | `329.3` | `448.8` | **`29.85%`** | `12.23%` | **`4.32%`** | FAIL | FAIL |

### `4L x 2B` Vertical Tower (`7` Stalls, Exact BFS Sliding Puzzle)

| Arrival Rate $\lambda$ (veh/hr) | Util $\rho$ | Mean Mech (s) | Mean Wait (s) | `p50` Wait (s) | `p95` Wait (s) | `p99` Wait (s) | `K=1` Spillback | `K=2` Spillback | `K=3` Spillback | `p95 <= 300s` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `3.0` | `0.128` | `109.9` | `158.6` | `108.2` | **`344.2`** | `476.3` | `0.26%` | `0.00%` | `0.00%` | **FAIL** |
| `5.0` | `0.196` | `104.6` | `161.6` | `117.3` | `365.3` | `515.8` | `1.81%` | `0.16%` | `0.00%` | FAIL |
| `7.0` | `0.272` | `106.1` | `188.5` | `124.3` | `505.2` | `691.6` | `7.45%` | `1.80%` | `0.96%` | FAIL |
| `9.0` | `0.327` | `93.3` | `180.0` | `124.6` | `450.1` | `618.1` | `9.17%` | `2.09%` | `0.54%` | FAIL |
| `11.0` | `0.418` | `96.3` | `225.7` | `176.7` | `625.5` | `882.1` | `19.11%` | `8.36%` | `3.71%` | FAIL |

**Key Capacity & Curbside Design Findings:**
1. **True sustainable throughput (`2L x 3B`):** Including `35 s` mean human apron dwell and stochastic arrival clustering, `2L x 3B` sustains **`10.0 veh/hr`** at `p95 <= 180 s` and **`18.0 veh/hr`** at `p95 <= 300 s`.
2. **Vertical tower throughput penalty (`4L x 2B`):** Even at `3.0 veh/hr` ($\rho = 0.128$), deep multi-move vertical shuffles push `4L x 2B` to `p95 = 344.2 s` (`0.0 veh/hr` meets `p95 <= 300 s`), confirming `4L x 2B` fits low-turnover residential/long-term storage rather than high-turnover commercial valet.
3. **Curbside driveway apron sizing (`DI-MPG-ENV-D001`):** A single-car apron (`K = 1`) exceeds `5%` street spillback by `14 veh/hr` (`7.53%`) and reaches `29.85%` at `26 veh/hr`. Expanding the staging apron to `K = 3` spaces cuts `26 veh/hr` street spillback **`6.9x`** (`29.85% -> 4.32%`).

---

## 4. Pillar 3 — Coupled `45 C` Summer Evening Valet Rush & 4-Policy CRN Trade Study (`LC-MPG-004`, `SR-MPG-010`)

To test thermal-queue coupling without violating physical heat conservation, Pillar 3 simulates a `4-hour` evening valet rush (`22 -> 32 -> 32 -> 16` req/hr NHPP, `30` CRN-paired replications = `3,023` customer requests per policy) at **`45 C` summer ambient** entering warm-soaked at `55 C` oil after daytime service, with the `2` ground bays occupied by long-term resident/staff vehicles while all active valet turnover cycles the `3` hydraulic upper stalls:

| Dispatch & Cooling Policy (`30` CRN Reps) | Cooler `UA` (W/K) | Max Oil (C) | Lockouts (`>= 65 C`) | Mean Pause / Rush (s) | Mean Mech (s) | Mean Wait (s) | `p95` Wait (s) | `K=1` / `K=3` Spillback | Idle Prepos / Rush |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `FIFO_REACTIVE_PASSIVE_13p5WK` | `13.5` | **`65.25`** | **`14`** | `949.1` | `46.26` | `532.09` | **`2,309.40`** | `62.09%` / `38.21%` | `0.00` |
| `IDLE_CENTER_PREPOSITION_PASSIVE` | `13.5` | `65.25` | `14` | `946.6` | `46.02` | `531.42` | `2,322.43` | `62.02%` / `38.31%` | `10.40` |
| `BOUNDED_SJF_PRIORITY_PASSIVE` | `13.5` | `65.23` | `13` | `878.6` | `45.97` | `520.99` | `2,294.23` | `61.23%` / `36.92%` | `0.00` |
| `IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER` | **`25.0`** | **`58.98`** | **`0`** | **`0.0`** | `46.06` | **`350.25`** | **`986.76`** (`-57.3%`) | **`57.82%` / `33.58%`** | `11.97` |

**Key Coupled Thermal-Dispatch Finding:**
- **Software dispatch alone cannot defeat an under-cooled hydraulic reservoir:** Under passive `13.5 W/K` tank convection at `45 C` ambient, both idle center-lane pre-positioning (`0 J` electric shuttle, `-0.43%` mean mechanical service) and bounded-age SJF (`<= 120 s` deferral cap, `-11.1 s` mean wait) still suffer `13`–`14` hardwired `65 C` thermal lockouts (`~15–16 min` mean cooling blackout per rush), leaving `p95` wait at **`~38 min` (`2,294`–`2,322 s`)**.
- **Active `25.0 W/K` cooling + idle pre-positioning eliminates the thermal lockout cascade:** Keeping reservoir temperature capped at **`58.98 C`** (`6.0 C` margin below `SR-MPG-010` trip) removes all `14` cooling blackouts, cutting mean wait by **`34.2%`** (`532.1 -> 350.3 s`) and **`p95` wait by `57.27%`** (`2,309.4 -> 986.8 s`).

---

## 5. Reproduction & Explicit Exclusions

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-dispatch-queue \
  --output-dir builds/analysis/mpg-dispatch-queue --json
```

Generates `result.json` (validated against `schemas/mpg-dispatch-queue-result.schema.json`) and pure-ASCII CSP-safe `DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg`.

**Exclusions:** Synthetic Poisson/NHPP arrivals exclude site-specific municipal traffic-impact studies (TIS), road-network microsimulation, measured driver dwell/luggage/EV-plug-in trials, multi-module garage fleet routing, commercial valet staffing models, transient CFD oil-cooler verification, and operational/permitting release.
