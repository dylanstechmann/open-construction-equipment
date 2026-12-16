<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG5-CLOSED-LOOP-ROOM - 1:1 Single-Room Closed Loop & Unbonded PT Seismic/Vault Proof Bay

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `concept-only-not-ready-to-build-or-operate` (Readiness `R0`/`R1` only; zero physical hardware built or tested).

## Purpose
Rig 5 is the full-scale 1:1 proof room (`6.00 x 4.50 x 3.80 m` overall; `3.80 x 3.80 m` clear floor with `2.70 m` wall springing / `3.35 m` vault crown + `1.50 x 4.50 x 2.70 m` integrated `SPINE-2700` corridor with 3 active MEP bays, capped by a `4.50 m` span dry-stacked funicular compression vault) closing the entire Stage 1 -> Stage 4 -> Stage 5 loop:
1. Local earth -> `M-PRESS` (`20 MPa` interlocking blocks) -> `M-SET` 3-pier wall stacking + dry-gasket glazing (`Head #5`, `<= 0.60 ACH50`) + `4.50 m` funicular vault -> `M-SERVE` 3-bay MEP commissioning.
2. Coupled 3-pier (`3 x 1.50 m`, `2.70 m` wall height) unbonded recycled EAF `1,860 MPa` PT rocking walls (`2x 15.2 mm` central strands/pier at `d_p = 0.75 m`, `L_u = 2.90 m` spanning `0.20 m` slab + `2.70 m` wall with zero subterranean pit, `0.28 f_pu = 520.8 MPa` initial prestress) with bolted `S235` O-connector fuses (`60 kNm/pier`) surviving `2.50%` MCE drift strictly elastically (`1,538.4 MPa <= 1,581 MPa`, self-centering `Lambda_c = 2.305 >= 1.50`, residual drift `<= 0.15%`, `0.25 m` steel toe-shoe bearing `8.36 MPa <= 14.0 MPa`, sliding/rocking `SF = 2.349 >= 1.50`).
3. Funicular compression vault under ULS (`SF = 51.6` with factored asymmetric `1.2D+1.6L_half`), service asymmetric half-span live load (`e = 22.7 mm <= 41.7 mm` middle-third zero tension), and simultaneous MCE `0.40 g` horiz + `0.20 g` vertical seismic inertia (`SF_geom = 1.893`, tie-rod `SF = 2.074 >= 2.0`).
4. Six live-room seeded faults (R290 thermal blade, SSCB blade, hydronic manifold, `DN 40` drain clog, post-quake yielded steel fuse, dry-gasket glazing cassette) repaired autonomously without wall demolition, plus full dry disassembly (`>= 98%` intact block recovery).

## Package Index
- `design-inputs.json`, `interface-control.md`, `system-breakdown.csv`, `bom/acms-v2-rig5-bom.csv`
- `mechanical/load-case-register.csv`, `safety/hazard-register.csv`, `safety/safety-requirements.csv`
- `analysis/AN-V2R5-001A-closed-loop-room-and-seismic-screen.md`
- `cad/` - 2-manifold OpenSCAD assembly (`acms_v2_rig5_room_concept.scad`, `parameters.scad`)
- `drawings/` - deterministic SVGs (`DWG-R5-01..03.svg`)
- `protocol/` - `RIG5-TEST-PROTOCOL.md` & 22-column `run-record-template.csv`.
