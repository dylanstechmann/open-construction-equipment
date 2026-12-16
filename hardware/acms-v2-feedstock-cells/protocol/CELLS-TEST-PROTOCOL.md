<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# CELLS-TEST-PROTOCOL - ACMS-V2 Stage 1-3 Solar Feedstock Cells Commissioning & Quality Protocol

**Status:** `AGENT_AUTHORED_UNREVIEWED` - concept commissioning protocol only; requires NFPA 86 furnace, HAZOP, and ASTM A416 metallurgy qualification prior to energized pilot operation.

## 1. Pre-Run Safety Checks
1. Verify hardwired wet-scrap moisture detector (`<= 0.10%` cutoff) and induction coil coolant flow interlocks (`>= 20 L/min`) on Cells `C2` & `C3`.
2. Verify Cell `C1` `900 C` kiln over-temp relay, drum zero-speed switch, and `2.5 kPa` baghouse rupture vent; Cell `C4` `35 MPa` extruder rupture disc; Cell `C5` `150 g` R290 mass limiter and `10%` LEL forced purge exhaust.

## 2. Phase 1 - Taguchi L9(3^4) Solar & Process Envelope Matrix (`phase = cell_l9`, `FC-L9-01..09`, 18 Records)
Execute `9` runs (`2` replicates each = `18` records) across `C1`, `C2`, and `C3` sweeping `solar_bus_kw (2500, 4000, 5000)`, `temp_offset (-15, 0, +15 C)`, and `scrap_moisture_pct (0.02, 0.05, 0.08)` verifying thermal energy ceilings, moisture safety, and dimensional tolerances (`<= 0.50 mm`).

## 3. Phase 2 - Five-Cell Full-Batch Qualification (`phase = cell_batch`, `FC-BAT-01..07`, 7 Records) & Fault Check (`FC-FLT-01`, 1 Record)
- `FC-BAT-01..07`: Verify all 5 cells (`C1` LC3 calciner, `C2` `1,860 MPa` nominal + `1,450 MPa` chemistry derate fallback, `C3` secondary Al + cullet triple glazing, `C4` PP-R/HDPE + dry EPDM, `C5` active-MEP `<150 g` R290 + burn-in).
- `FC-FLT-01` (`phase = fault_check`): Seed `0.45%` wet scrap on Cell `C3` confirming hard fail-closed `SAFE_HOLD` (`burn_in_pass = false`, `26` total audited records).

## 4. Data Ingestion & Gate Audit
Record all runs into the 18-column CSV template (`protocol/run-record-template.csv`, including `extruder_pressure_MPa` per `SR-V2FC-005`) and audit offline via:
```bash
oce acms-v2 --cells --cells-data path/to/cells-runs.csv --json
```
All six assumed targets (`G-FC-01..06`) remain `ASSUMED_TARGET_UNREVIEWED` until reviewed and physically validated.
