<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-002A - OCE-MPG-01 puzzle-grid sequencing, hardwired safety-interlock, thermal duty & MuJoCo MJCF simulation

**Status:** agent-authored, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Fabrication release:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## 1. Scope and synchronization with AN-MPG-001A

This note documents the deterministic host-only simulator [`src/open_construction_equipment/mpg_sim.py`](../../../src/open_construction_equipment/mpg_sim.py), paired with strict Draft 2020-12 schemas (`schemas/mpg-sim-input.schema.json`, `schemas/mpg-sim-result.schema.json`) and two synthetic scenarios:

- [`examples/mpg01/synthetic-dining-rush.json`](../../../examples/mpg01/synthetic-dining-rush.json) (`APP-MPG-COMPACT-2L3B`, `2L x 3B`, 5-vehicle capacity, canonical 2:1 chain-over-sheave reeved hydraulic lift `hyd_2to1`, `55 L` ISO VG 46 reservoir, `10 kW` shared HPU, `maxConcurrentLiftBays = 1`).
- [`examples/mpg01/synthetic-tower-4l2b.json`](../../../examples/mpg01/synthetic-tower-4l2b.json) (`APP-MPG-TOWER-4L2B`, `4L x 2B`, 7-vehicle capacity, all-chain electric hoist `chain_hoist`, `0.0 L` hydraulic fluid).

All mechanical, kinematic, hydraulic, chain, shuttle, and thermal parameters are synchronized with `AN-MPG-001A` (`examples/analysis/synthetic-mpg001.json`) and `hardware/mpg01/cad/parameters.scad`:

- Pallet steel mass `380 kg`, max vehicle payload `2200 kg`, dynamic lift factor `1.15`, lift stroke `2.05 m` at `0.085 m/s` (`24.12 s`), bay pitch `2.60 m`, shuttle `0.16 m/s` / `0.25 m/s^2` (`16.89 s`, UHMWPE `mu = 0.12`), latch release/engage overhead `12.0 s` (`6.0 s` + `6.0 s`), yielding `53.01 s` for a 1-shuttle + 1-lower retrieval (`DI-MPG-CYC-001`).
- Hydraulic efficiencies: 2:1 reeving sheave `0.97`, hydraulic circuit `0.84`, electric motor `0.88`. Chain efficiencies: sprocket/guide `0.94`, gearmotor `0.82`. Shuttle drive efficiency `0.78`.
- Bulk ISO VG 46 oil thermal capacity: $C_{\text{oil}} = V_{\text{oil}} \rho c_p = 0.055 \times 870 \times 1950 = 93\,307.5\ \text{J/K}$, natural convective conductance $UA = 13.5\ \text{W/K}$, thermal time constant $\tau = C_{\text{oil}} / UA = 6911.67\ \text{s}$.

## 2. Optimal puzzle-grid state-space planner

Each `L x B` puzzle grid holds `L * B - 1` pallets and at least `1` empty transfer cell:

- **Horizontal shuttle (`SHUTTLE_LEFT`, `SHUTTLE_RIGHT`):** permitted only on levels listed in `horizontalSlideLevels` (`[0]` for `2L x 3B`, `[0, 1, 2, 3]` for `4L x 2B`) into an adjacent empty cell on the same level.
- **Vertical lift/lower (`LIFT_UP`, `LIFT_DOWN`):** permitted only into an empty cell directly above or below in the same bay.
- **Exact shortest-path search:** `plan_puzzle_retrieval()` solves exact Dijkstra search over `(move_count, cumulative_duration_s)` on the reduced `(empty_cells, target_cell)` state graph, breaking ties deterministically and replaying onto the full grid to guarantee zero double-occupancy and minimum cycle count for every `retrieve` and `store` request.

## 3. Independent safety-interlock supervisor & traceability

`MpgInterlockSupervisor` models an independent hardwired protective gate separate from sequencing software (`SR-MPG-007`). It enforces latching safe stops with **zero automatic restart** and **reset-requires-zero-command** across:

| Interlock / Fault Condition | Linked Safety Requirements | Linked Hazards | Linked Interfaces | Safe-State Response |
| :--- | :--- | :--- | :--- | :--- |
| `ESTOP_TRIPPED` (`estop_press`) | `SR-MPG-004`, `SR-MPG-007` | `HZ-MPG-002`, `HZ-MPG-009`, `HZ-MPG-012` | `IF-MPG-SAF-002`, `IF-MPG-ELC-001` | Immediate power removal, `FAULT_LATCHED`, manual zero-command reset required |
| `HYDRAULIC_PRESSURE_DROP` (`hose_burst`) | `SR-MPG-001`, `SR-MPG-002`, `SR-MPG-010` | `HZ-MPG-001`, `HZ-MPG-005`, `HZ-MPG-006` | `IF-MPG-HYD-001`, `IF-MPG-SAF-001`, `IF-MPG-SAF-002` | Counterbalance limit + mechanical pawl arrest (`0.015 m` `LC-MPG-007`), `FAULT_LATCHED` |
| `LATCH_FAULT` (`latch_stuck`) | `SR-MPG-002`, `SR-MPG-007` | `HZ-MPG-001`, `HZ-MPG-007`, `HZ-MPG-010` | `IF-MPG-SAF-001`, `IF-MPG-SAF-002` | Motion inhibited and `FAULT_LATCHED` |
| `MUTUAL_EXCLUSION_BLOCK` (`illegal_drop_command`) | `SR-MPG-003`, `SR-MPG-007` | `HZ-MPG-001`, `HZ-MPG-003`, `HZ-MPG-012` | `IF-MPG-SAF-002`, `IF-MPG-DAT-001` | Blocks any upper descent over occupied bay or concurrent shuttle/lift conflict; `FAULT_LATCHED` |
| `LIGHT_CURTAIN_BREACH` (`light_curtain_breach`) | `SR-MPG-005`, `SR-MPG-007` | `HZ-MPG-002`, `HZ-MPG-008` | `IF-MPG-SAF-002` | Immediate halt and `FAULT_LATCHED` until zone clear + manual reset |
| `VEHICLE_OVER_ENVELOPE` (`vehicle_over_envelope`) | `SR-MPG-005`, `SR-MPG-008` | `HZ-MPG-008`, `HZ-MPG-004` | `IF-MPG-SAF-002`, `IF-MPG-MEC-001` | Rejects overweight/oversize vehicle at entry gauge with zero pallet motion |
| `LIMIT_SWITCH_FAULT` (`limit_switch_stuck`) | `SR-MPG-006`, `SR-MPG-007` | `HZ-MPG-002`, `HZ-MPG-003` | `IF-MPG-MEC-003`, `IF-MPG-SAF-002` | Halts horizontal shuttle and latches `FAULT_LATCHED` |
| `OIL_OVERTEMP_INHIBIT` | `SR-MPG-010` | `HZ-MPG-006` | `IF-MPG-HYD-001`, `IF-MPG-SAF-002` | Inhibits new vertical hydraulic lifts at `65 C` until cooled to `60 C` hysteresis threshold |
| `HPU_POWER_CAP_DEFER` | `SR-MPG-003`, `SR-MPG-010` | `HZ-MPG-006` | `IF-MPG-ELC-001`, `IF-MPG-HYD-001` | Enforces sequential `maxConcurrentLiftBays = 1` so HPU stays below `10 kW` (`3.34 kW` vs. `10.35 kW` simultaneous) |

## 4. Exact thermal reservoir ODE & scenario results

Over each active or idle interval $\Delta t$ with bulk oil heat rate $P_{\text{heat}}$ (combining lift pump/circuit loss on `LIFT_UP` and vehicle lowering potential energy $m g h \eta_{\text{sheave}}$ throttled across the counterbalance valve on `LIFT_DOWN`), the exact closed-form ODE solution is:

$$T_{\text{oil}}(t + \Delta t) = T_{\text{eq}} + \bigl(T_{\text{oil}}(t) - T_{\text{eq}}\bigr) e^{-\Delta t / \tau}, \qquad T_{\text{eq}} = T_{\text{amb}} + \frac{P_{\text{heat}}}{UA}$$

Energy balance closure $Q_{\text{in}} = C_{\text{oil}}(T_{\text{end}} - T_{\text{init}}) + Q_{\text{cooled}}$ closes to `< 1e-6 J`.

| Metric (Synthetic Unreviewed Run) | `mpg01_dining_rush_2l3b` (`2L x 3B`, `hyd_2to1`) | `mpg01_tower_4l2b_chain` (`4L x 2B`, `chain_hoist`) |
| :--- | ---: | ---: |
| Completed / total requests | `13 / 14` (`1` overweight rejected) | `6 / 6` |
| Optimal puzzle moves (shuttle / up / down) | `17` (`8` / `4` / `5`) | `44` (`15` / `14` / `15`) |
| Mean / max mechanical duration (`s`) | `35.40` / `106.02` | `216.79` / `409.51` |
| Peak active lift power (`W`) vs. `10 kW` cap | `3342.29` (`10347.72` un-interlocked) | `3146.42` (`6417.20` un-interlocked) |
| Total electrical energy (`Wh`) | `90.562` | `312.182` |
| Hydraulic oil heat: lift / lowering PE (`kJ`) | `33.095` / `236.151` (`87.7%` lowering PE) | `0.000` / `0.000` (`0 L` oil) |
| Peak / final oil temp from `32.0 C` ambient (`C`) | `34.435` / `34.084` (`+2.435 K`) | `32.000` / `32.000` |
| Oil thermal energy closure error (`J`) | `1e-9` | `0.0` |
| Mutual-exclusion / double-occupancy violations | `0` / `0` | `0` / `0` |

## 5. MuJoCo 3.x MJCF physics model (`mpg01_puzzle_physics.xml`)

`generate_mpg_mujoco_xml()` emits a pure-stdlib deterministic MuJoCo 3.x MJCF XML (`implicitfast`, `timestep="0.002"`, elliptic friction cone, explicit `contype`/`conaffinity` collision bitmasks, UHMWPE floor guide rails at `z = 0.060 m`, actuated horizontal shuttle & vertical lift prismatic joints, coupled left/right spring-return mechanical drop-latch pawls positioned `15 mm` below parked upper pallet undersides, `<touch>` arrest sensors, and `iso`/`front`/`side`/`top` cameras).

## 6. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment.mpg_sim \
  --input examples/mpg01/synthetic-dining-rush.json \
  --output-dir /tmp/mpg01-sim-out --json
```

## 7. Exclusions

Excludes safety-rated PLC/relay certification, hydraulic valve-spool transients and hose-whip mechanics, nonlinear 3D drop-latch impact FEA and instrumented physical drop testing (`LC-MPG-007`), building-code compliance, and commercial distribution.
