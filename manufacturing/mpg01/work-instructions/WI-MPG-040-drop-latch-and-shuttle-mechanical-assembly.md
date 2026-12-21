<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Unit applicability and effective date: TBD | Approvals: none.

Physical use requires released mechanical drawings, verified hardware lots, and signed quality gates. Spring return preloads, chain tensions, and bolt torques are `TBD` until released. Stored spring and chain energy requires physical control (`SR-MPG-011`, `SR-MPG-012`).

# WI-MPG-040: Drop-latch, pallet, shuttle and chain mechanical assembly

## Scope and mandatory prerequisites (`OP-MPG-060..070`, `OP-MPG-090`, `QC-MPG-008..009`, `QC-MPG-011..012`, `SR-MPG-002`, `SR-MPG-006`, `SR-MPG-012`)

Covers pallet wheel-stops and dry UHMWPE slide shoes (`BOM-MPG-PAL-001`, `BOM-MPG-SHT-003`), all 12 mechanical anti-drop latches and positive-opening NC switches (`BOM-MPG-LAT-001`, `BOM-MPG-SEN-001`), ANSI #80 shuttle chain loops, tensioners, dual end-of-travel switches, bolted elastomer mechanical hard stops (`BOM-MPG-SHT-001..003`, `BOM-MPG-FST-001`), and fixed chain/sprocket guards.

## Controlled sequence

1. Inspect and assemble wheel-tray pallets with wheel chocks and dry, non-lubricated UHMWPE slide shoes (`QC-MPG-008`, matching `maintenance/mpg01/lubrication-register.csv`).
2. Assemble serialized drop-latch pawls, pivot pins, return springs, and positive-opening NC limit switches onto gantry columns; verify unobstructed gravity/spring engagement, free-drop clearance, and positive switch actuation (`QC-MPG-009`).
3. Install floor shuttle tracks, UHMWPE wear rails, dual end-of-travel limit switches, and bolted mechanical hard stops with witnessed anchor torque (`QC-MPG-012`).
4. Install ANSI #80 shuttle and 2:1 lift chains (`BOM-MPG-LFT-001`, `BOM-MPG-SHT-001`), record baseline 10-pitch gauge spans with calibrated gauge (`TL-MPG-007`), adjust tensioners to released preload, and verify slack-chain NC switch actuation (`QC-MPG-011`).
5. Install and verify all fixed sheet/mesh nip-point guards before any drive energization (`QC-MPG-018`).

## Hold points and records

**H1:** Pallet flatness and dry UHMWPE guide assembly accepted (`QC-MPG-008`). **H2:** All 12 drop-latch clearances, spring returns, and switches verified (`QC-MPG-009`). **H3:** Chain 10-pitch baseline, hard-stop torque, slack switches, and fixed guards accepted (`QC-MPG-011`, `QC-MPG-012`).
