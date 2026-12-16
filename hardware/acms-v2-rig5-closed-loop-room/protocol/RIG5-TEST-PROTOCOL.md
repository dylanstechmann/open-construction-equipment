<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# RIG5-TEST-PROTOCOL - ACMS-V2 Rig 5 1:1 Closed-Loop Room & Unbonded PT Seismic/Vault Protocol

**Status:** `AGENT_AUTHORED_UNREVIEWED` - concept test protocol only; requires PE structural & functional safety sign-off prior to strong-floor erection, PT jacking, or energized testing.

## 1. Pre-Run Safety Checks
1. Verify hardwired `M-SET` / `M-SERVE` single-owner room-zone mutex light curtains, `0.75 f_pu` (`1,395 MPa`) hydraulic PT jack relief valve calibration, protective strand blast shielding, and `384 V DC` bay LOTO prove-dead (`<= 1.0 V`) relay.
2. Verify strong-floor anchor bolt torque, stainless toe-confinement shoe seating, and folding vault centering load-bearing lock sensors.

## 2. Phase 1 - End-to-End Autonomous Room Build (`phase = room_build`, `R5-BLD-01..06`, 6 Runs)
Execute local earth NIR/XRF assay -> `M-PRESS` pressing (`216` blocks + `54` voussoirs) -> `M-SET` 3-pier `2.70 m` stacking (`<= 0.20 mm`) -> unbonded recycled EAF PT threading & jacking (`L_u = 2.90 m`, `0.28 f_pu = 520.8 MPa = 72.91 kN/strand +/- 2%`) -> `4.50 m` funicular vault & springing tie lock -> `Head #5` dry-gasket glazing & gable seals (`<= 0.60 ACH50`) -> `M-SERVE` 3-bay MEP commissioning (`IR >= 100 MOhm`, `PE <= 0.10 ohm`, `900 kPa` proof decay `<= 1.0 kPa`).

## 3. Phase 2 - Cyclic Seismic Rocking, Vault Proof & Dry Disassembly (`phase = seismic_vault`, `R5-SEI-01..09`, 9 Runs)
- `R5-SEI-01..06`: Progressive cyclic horizontal drift (`0.25%, 0.50%, 1.00%, 1.50%, 2.00%, 2.50%` MCE) verifying elastic PT stress `<= 1,581 MPa`, self-centering residual drift `<= 0.15%`, confined toe shoe bearing `<= 14.0 MPa`, and zero sliding.
- `R5-SEI-07..08`: Half-span asymmetric live proof (`e <= 41.7 mm`) and simulated `0.40 g` horiz / `0.20 g` vertical vault + springing tie proof (`e <= 87.5 mm`, `SF_tie >= 2.0`).
- `R5-SEI-09`: Lock folding vault centering -> de-tension PT strands -> unbolt fuses -> unstack blocks verifying `>= 98.0%` intact recovery with `0` demolition events.

## 4. Phase 3 - Live Seeded Faults (`phase = live_repair`, `R5-REP-01..06`) & Negative Fault Check (`phase = fault_check`, `R5-FLT-01`)
Inject 6 live faults (R290 blade trip, SSCB fault, hydronic weep, `DN 40` drain clog, yielded `S235` seismic fuse, hail-cracked glazing cassette) verifying autonomous non-destructive repair (`<= 300 s`, `0` wall demolition), plus mandatory `R5-FLT-01` negative falsification confirming hard `SAFE_HOLD` on PT overtension / zone conflict (`22` total audited records).

## 5. Data Ingestion & Gate Audit
Record all runs into the 22-column CSV template (`protocol/run-record-template.csv`) and audit offline via:
```bash
oce acms-v2 --rig5 --rig5-data path/to/rig5-runs.csv --json
```
All six assumed targets (`G-R5-01..06`) remain `ASSUMED_TARGET_UNREVIEWED` until reviewed and physically validated.
