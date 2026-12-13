<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 glossary

Concept-only, AI-authored, 2026-12-11. Terms are project shorthand, not published standard definitions.

## Collision rules

- **C1-C14 are claims**, not cleaning standards. They live in the P-1/P0 plan.
- **CLEAN-1 and CLEAN-2 are the cleaning standards** formerly written C1/C2. Current text uses CLEAN-1/CLEAN-2; historical dives may still say C1 and mean the clean.
- **C0-C3 are maintenance condition tiers** (monitor, minor service, component swap, structural/refit).
- **S1-S5 are lifecycle stages**; **P0-S0..P0-S8 are P0 schedule stages**. They never share a bare number.
- **P-1 bench** is the pre-phase bench and proxy programme; **P1 street** is the five-house street phase. Hyphenation is deliberate.

## Terms

| Term | Meaning |
|---|---|
| MSL | Machine service layer: the machine-only gallery, cells and depot routes planned before rooms. |
| SAC-0 | Hand-carried asset, roughly 20 kg or less. |
| SAC-1 | One-arm or hoist asset up to 40 kg insertion and 250 kg cell caps through defined access. |
| SAC-2 | Set-once pod or heavy cell through an exterior bay with spreader and crane. |
| SAC-3 | Crane, human-supervised or above-height lift requiring a designed anchor and exclusion. |
| ACC | Access class row (ACC-001..015) mapping a route or port to a machine purpose and gate. |
| ODD | Operational design domain: the bounded speed, load, surface, weather and detection limits a test must earn. |
| EP0 | Site-local metric frame tied to UTM by a recorded similarity transform. |
| EP1 | Shift epoch carried by a command. |
| EP2 | Task epoch carried by a command; a mismatch holds the machine. |
| SF0 | Safety-rated layer: e-stop, zone limit and overspeed inhibit. |
| SF1 | Ordinary command supervision and freshness. |
| SF2 | Reservation and lease layer. |
| SF3 | Planning layer. |
| E1 | Robot-verified completion record. |
| E2 | E1 plus human review for safety-adjacent or first-of-kind work. |
| PLr c | Required performance level, occupied maintenance stop, ISO 19014-1 starting point. |
| PLr d | Required performance level, build-zone person stop, ISO 13849-1 starting point. |
| CAX | Independent commissioning agent who signs the acceptance data package, never the occupancy certificate. |
| AIC | Available short-circuit current a panel assembly must withstand. |
| LOTO | Lockout/tagout: robot-held key, own meter proof, hashed tag, second cross-check. |
| M1 | Milestone: 50 percent of conventional all-in cost. Not the floor and not yet met. |
| M2 | Crawler machine class used for the 1.35 m pinch envelope. |
| V0-U | The second, unsupervised P0 V0 house and the ACMS-G5 artifact carrier. |
| P-1 bench | Ten pre-phase lines T1-T10 closing claims C1-C12 before P0 concrete. |
| P0 | Two supervised/unsupervised V0 houses, shakedown and occupancy-release evidence. |
| P1 street | Five V1 houses on one street with one crew. |
| P2 | District plant at 1,000 houses/year and the ACMS-G5 autonomy exit. |
| P2M | Mansion variant phase, 600 m2 V2 with basement. |
| P3 | Apartments phase with a two-stair pressurized core. |
| P4 | Bunker phase, 600 m2 V3 and the ACMS-G6 regulatory rerun. |
| CLEAN-1 | Final clean standard required before completion; former C1. |
| CLEAN-2 | Intermediate builder-clean standard; former C2. |
| Claim C1-C14 | Falsifiable P-1/P0 statements; C1-C12 are P-1, C13-C14 are P0. |
| Lifecycle S1-S5 | Material production, bulk storage, transport, structure/fit-out, lifecycle maintenance. |
| P0-S0..P0-S8 | Non-overlapping P0 planning bands, with S7 split into S7a and S7b. |
| Evidence grades A-D | A measured, B tested, C cited, D asserted. No A or B exists. |

## Evidence labels

Canonical labels: `target`, `assumption`, `TBD`, `arithmetic pin`, `simulated`, `measured`, `reviewed`, `released`. See [architecture v1](architecture-v1.md) section 1 and the [project README](../README.md) for the binding rules. A robot record is evidence, never a release.
