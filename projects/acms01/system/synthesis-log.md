<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 synthesis log

**Status:** AI-authored integration record, concept-only, 2026-12-11. Companion to [architecture-v0.md](architecture-v0.md); v1 supersedes v0. Inputs DD01-DD09 were independent and mutually unseen. This log records decisions, provenance, and weakest joints. Nothing validated.

## 0. Errata 2026-12-11

- The register range is **ACMS-IF-001..058 with letter suffixes and 61 rows**, each with a mandatory verification gate and evidence artifact. C-19 said ACMS-IF-001..045 and the first correction said 50 rows; both undercounted, and the actor-boundary split rows ACMS-IF-053..058 raised the final count to 61.
- C-21 uses the **1.30 m** M2 diagonal against the 1.35 m pinch, a 50 mm total margin.
- For P-1, **DD10 is historical/superseded by T2** (gallery passage) **and T3** (metrology); **DD11 is historical/superseded for the P-1 evidence burden by T4** (fault evidence) **and T10** (coordination and recovery evidence), with the T-test range costed in [p0-demonstration-plan.md](p0-demonstration-plan.md) and p0-budget.csv, while full compliance pricing stays later; **DD13 is historical/superseded by T1** (coupler endurance). DD12 and DD14 remain later-phase work.
- The old closing line that no gate above ACMS-G0 can be attempted honestly until DD10, DD11 and DD13 report is therefore historical. **P-1 is not currently prohibited by it.**

## 1. Conflict dispositions

Twenty-one conflicts; none averaged. Each row gives the decision and overturning gate. C-16..C-21 are v1-era and listed in section 1a.

| ID | Conflict | Disposition | Gate |
|---|---|---|---|
| C-01 | Gallery 1.80/1.20 m (DD02) vs 900 mm (DD06-ACC-001) | 1.80 m primary, 1.35 m pinch, 900 mm robot-only terminal. Superseded by C-21. | ACMS-G4 |
| C-02 | 40 kg module (DD05) vs 250 kg cartridge (DD02) | Different limits: 40 kg insertion, 250 kg cell, hoist above 40 kg; battery becomes four 55 kg modules; superseded: eleven 20 kg modules (v1 s6). | ACMS-G3 |
| C-03 | 100-150 year life (DD03) vs 30 (DD06) | 100-year fabric, 30-year plant, 12-15 year refit; DD08 30 years is a slice. | ACMS-G2 |
| C-04 | 120 m2 single (DD02) vs 150 m2 two-storey (DD03) vs 150 m2 single (DD04/DD08) | V0 107 net/125 gross; V1 132 net/150 gross. | ACMS-G2 |
| C-05 | 8-15 USD/m2-year (DD06) vs about 37 (DD08) | 37 routine: 8-15 service, 13.5 residual, balance spares; major repairs separate. | ACMS-G7 |
| C-06 | 3.0 x 4.5 m cassette (DD04) vs 1.2 x 7.2 m (DD02) | DD02 panel adopted; 5.2 t crane limit kept as check; superseded by 1.2 x 2.4 m plank split (v1 s6). | ACMS-G2 |
| C-07 | 260 mm printed cavity (DD04) vs 0.30 m wall (DD03) | 300 mm nominal, 260 mm shell, robot cage, pumped infill. Superseded by C-16. | ACMS-G2 |
| C-08 | 95% autonomy (DD06) vs 85% (DD08) | 85% is cost-bearing; 95% is the in-envelope target. | ACMS-G7 |
| C-09 | Three mansion storeys (DD03) vs two | Two storeys. | ACMS-G2 |
| C-10 | Bunker 600-1,000 m2 (DD02) vs 600 (DD08) | 600 m2. | ACMS-G0 |
| C-11 | Manual hookup (DD04) vs robotic coupling (DD05) | Robotic target; manual only as P0 fallback. | ACMS-G4 |
| C-12 | Pose 20 mm (DD09) vs 12 mm seal (DD04) | Navigation is 20 mm; contact closes to 5 mm; not additive. | ACMS-G3/ACMS-G5 |
| C-13 | Gas excluded (DD05) vs "other systems" (brief) | Out of baseline; OD-06. | ACMS-G0 |
| C-14 | Screw piles (DD04) vs raft and BUNKER footing | Screw V0-V2 on benign soil; raft V3 and bad soils. | ACMS-G3 |
| C-15 | 6 t utility pod (DD04) vs 40-250 kg modules (DD05/DD02) | Pod is a set-once shell; plant stays cartridge-scale. | ACMS-G4 |

Three further reconciliations sit in architecture section 5: the DD05 plenum is a branch route from the DD02 gallery; DD05 5 kWh modules assemble the 220 kg cell; DD02 M2 and DD06-FLT are separate registers joined at the access envelope.

## 1a. v1 revision, 2026-12-11

v1 supersedes v0. Six conflicts between the records and v1 were recorded and closed; the rows stay as history.

| ID | Conflict | Disposition | Gate |
|---|---|---|---|
| C-16 | 300 mm wall (v0, P0 coupon) vs 312 mm (v1 s6) | 312 mm: 250 mm shell, 50 mm cavity, 12 mm skin; coupon matches. | ACMS-G2 |
| C-17 | 150 m2 used as net (FINAL, R1-06) vs 132 m2 net / 150 m2 gross (v1 s6) | 132 m2 net is the ledger basis; 150 m2 is gross with 18 m2 MSL. | ACMS-G2 |
| C-18 | Dive and v0 ledger (891,177, 68.1%, 14.9x) vs corrected ledger (1,150,920, 88.01%, 19.21x) | Fleet replacement, refits, major repairs and the utility correction added; v1 values govern. | ACMS-G0 |
| C-19 | Repository ACMS-G0-ACMS-G7 and ACMS-I0xx IDs vs ACMS gates and ACMS-IF IDs | ACMS-G0..ACMS-G7 gate names; ACMS-IF-001..058 with letter suffixes, 61 rows; every row gated. | ACMS-G0 |
| C-20 | V0 120 m2 gross (v0) vs 125 m2 gross (v1) | 107 m2 net plus 18 m2 MSL is 125 m2 gross; 15% cap holds. | ACMS-G2 |
| C-21 | 1.20 m pinch (v0) vs 1.30 m M2 diagonal (v1 s6) | 1.35 m pinch; M2 diagonal 1.30 m, 50 mm total margin; turns only at 1.80 m nodes. | ACMS-G2 |

v1 supersedes all six; v0 stays intact as history.

## 2. ID provenance

DD01 fed 3 (interface-first, utilization, residual hours), 9, 10 and 16; PC-1 stays sequencing only. DD02 fed 3, 5, 6 and 7: reachability, SAC, cartridges, couplers, compartmentation, matrix. DD03 fed 4 (S1-S3), 9, 10 and 15: chain, buffers, carbon, energy. DD04 fed 4 (S4), 5, 13 and 14: machines, metrology, weather, deployment. DD05 fed 6, 8 and 13: modules, coupler families, isolation tiers, rig and LOTO. DD06 fed 4 (S5), 5, 7 and 15: fleet, task families, condition tiers, cost. DD07 fed 11, 13 and 17: gates, evidence, liability, occupancy. DD08 fed 5, 10, 15 and 16: model, floor, sensitivities, three assumptions. DD09 fed 8, 13 and 14: truth epochs, task graph, custody, safety tiers, phases.

Goal-check corrections were carried, not filed. DD01's correction is honoured in 1 and 18. DD02's coupler and fire-stop are downgraded to TBD. DD03's life and carbon are split in 5 and 10. DD04's hybrid and soil envelope are named. DD05's gas is OD-06. DD06's width and cost are resolved. DD07's apartment and insurer gaps are carried to 17. DD08's house miss is stated at 54% and 59%. DD09's SF0 ownership and third-party admission remain open.

## 3. Ten weakest joints, ranked

1. **Coupler qualification.** DD02-AS-04 and DD05-OQ-02 want dry-break, potable approval, 120 N insertion, and 1,000 cycles together. No bench data; a leak invalidates the service layer.
2. **Maintenance cost and autonomy.** 85% autonomy is an assumption; 8-15 versus 37 is a 2.5-4x spread. At 60% autonomy all-in rises to 66%.
3. **Metrology closure.** The 20 mm pose and 12 mm seal are reconciled only by asserted local closing. Dust, shimmer, and wind are untested.
4. **100-year durability.** The 100-year life rests on 30-day data; no exposure-class program exists.
5. **No AHJ standing.** No US code names a machine as builder or inspector (DD07-BLOCK-001). The ladder is a proposal; one 104.11 determination is missing.
6. **Fleet fit.** DD06-FLT-002 width is unstated, so the 1.20 m pinch is a hope until the crawler is drawn.
7. **12% service premium.** DD02's area premium is in the platform but not in DD08's cost model; the cost loop is open (DD02-OQ-04).
8. **Cassette and crane.** The 1.2 x 7.2 m panel is on paper; the 5.2 t lift, seat tolerance, and wind case are untested (DD04-OQ-05).
9. **Insurance.** No filed endorsement covers autonomous plant near people (DD07-BLOCK-010); the owner carries the uninsured tail.
10. **Apartments.** V4 egress, pressurization, and core are untested; V5 has no core. Both are brief.

## 4. Gaps that need a new deep dive

- **DD10 Access and metrology envelope:** reconcile gallery, crawler, climber, and rail-arm envelopes with the tolerance stack in one measured study.
- **DD11 Cost of compliance:** price the evidence chain, inspection sampling, insurance, and logging against the DD08 saving.
- **DD12 Apartment core and egress:** one core, paired lifts, pressurization, and unit isolation for V4-V5.
- **DD13 Coupler qualification:** bench rig, 1,000 cycles, potable and refrigerant variants, approval route.
- **DD14 Long-life material evidence:** exposure classes, freeze-thaw, chloride, sulfate, and patch trials for printed blended concrete.

Unless stated otherwise, DD10, DD11 and DD13 are historical for P-1 only: T2/T3, T4/T10 and T1 carry their P-1 scope. DD12 and DD14 remain later-phase work. No gate above ACMS-G0 is blocked by the three old dives alone.
