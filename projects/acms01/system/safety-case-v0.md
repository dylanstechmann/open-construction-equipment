<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 safety case v0

**Status:** AI-authored concept-only draft, v0, 2026-12-11, branch `agy/acms01-wave1`. **Unsigned and unvalidated.** No PLr or MPL is achieved; every rating below is a target. No machine, rig, house, or test exists. The evidence labels of [architecture v1](architecture-v1.md) section 1 apply unchanged.

**Purpose:** name the hazards, the barrier-first design rule, the performance levels the evidence must earn, the ODD, the residual risks, the security and privacy interfaces, and the signers before P-1 spend. This file is the artifact ACMS-G0 issues and later revisions update at ACMS-G2, ACMS-G4B, and ACMS-G5A. It is not a construction, occupancy, or physical-autonomy authorization.

## 1. Scope

Inside: ACMS-01 P-1 bench and proxy tests ([p0-demonstration-plan.md](p0-demonstration-plan.md) T1-T10), the P0 supervised V0 house and the V0-U unsupervised house, build-zone people, the resident fleet, occupied maintenance after handover, and the site energy and dewatering plant that supports them. Outside: public-road transport, land and entitlement, the utility supply itself, and BUNKER-01 habitability.

V0 is the only variant with physical intent in this revision. V1-V4 stay paper. V3-V4 acceptance is bounded as TBD research scope, not released scope.

## 2. Machine and build hazards

| ID | Hazard | Exposure | Primary barrier | Protective measure | Evidence owner |
|---|---|---|---|---|---|
| H-01 | Pinch or crush between crawler, cassette, and 1.35 m gallery wall | Build and maintenance | Physical barrier and zone exclusion; 1.35 m pinch with 50 mm margin over the 1.30 m M2 diagonal | PLr d person stop in build zones; PLr c or barrier in occupied mode | Safety engineer |
| H-02 | Dropped plank, pod, or tool from hoist, crane, or gantry | Build | Exclusion under the load; SAC-2 rigging and lift director | Load path, 68 percent hoist utilization, brake test at P0 | Lift director |
| H-03 | Uncommanded motion or runaway drive or encoder, including a compromised planner | Build and maintenance | Zone fence and physical stop | Signed command envelope, lease and sequence rejection before motion, PLr d stop, independent brake, encoder plausibility, seeded runaway faults at T4 | Controls lead |
| H-04 | Brake or holding-brake failure on slope or at height | Build and maintenance | Chock or prop before entry under a raised load | Machine-level brake test at T4; holding brake on the gantry | Safety engineer |
| H-05 | Stuck-open valve, water release, or lost pressure | Build and maintenance | Tray, sump, and shutout | Valve-level test at T4; leak and freeze faults in the T4 matrix | MEP engineer |
| H-06 | Fire in battery, dust, or print plant; smoke spread through a cartridge bay | Build and occupied | 60-minute shutter and latch per bay; 90-minute battery enclosure venting outward | A2L detector, damper interface, T6 furnace test, fire final | Fire marshal |
| H-07 | Electrical contact, arc flash, or backfeed | Build and occupied | Locked enclosure and LOTO prove-dead | AIC fixed before energization, 500 V DC insulation resistance, panel type test | Electrician |
| H-08 | Person entry into a live build cell | Build | Physical barrier first; tag absence is never proof | PLr d person stop; 1.35 m detection zone; speed cap | Safety engineer |
| H-09 | Stranded crawler in the pinch, arm extended | Build and maintenance | Remote stop and bay refuge | T10 recovery ladder: remote, manual, tow; arm secured; no-entry criterion | Fleet controller |
| H-10 | Generator failure, fuel exhaustion, or failed transfer during outage | Build and occupied | Separate 4 h essential reserve bank; three-tier shed | Essential load at or below 80 percent of site-derated capacity, loaded auto-start, transfer, and shed test at ACMS-G4A; 8 h low-fuel alarm | Controls lead |
| H-11 | Sump overflow or dewatering loss before backfill | V3 and wet sites | High-level alarm and standby pump | Pumps on the essential circuit, auto-restart, battery-backed alarm; test before backfill at ACMS-G6 | EOR |
| H-12 | Two machines in one closed zone, lane conflict, or deadlock | Build | Zone reservation and physical separation | T10 two-machine coordination, lease expiry, simultaneous stop, deadlock timeout | Fleet controller |

## 3. Barrier-first doctrine

1. A physical barrier is the primary protection wherever a person can be in the reach of a machine. The barrier is planned with the zone, not added after the task.
2. In build zones the person stop is **PLr d** (ISO 13849-1 starting point) with a tested response and stop distance; barriers remain in place even when the stop is fitted.
3. In occupied maintenance the stop is **PLr c / MPL c** (ISO 19014-1 starting point) with local sensing and human-confirmed resume; where PLr c cannot be shown, a barrier is mandatory.
4. UWB alone is not rated. A tag absence is never proof of an empty zone.
5. No automated restart while a zone is occupied; resume is confirmed and logged.
6. A failed safety function latches and blocks dispatch; it never degrades silently to supervision.

## 4. ODD fields

All values are limits to be proven, not achieved values. The ODD is unsigned until the T4 matrix and the P0 brake and egress test produce measured records.

| Field | Limit or rule | Evidence status |
|---|---|---|
| Speed | T4 matrix at 0.3 and 0.6 m/s proxy, 0.83 m/s crane, and 1.2 m/s printer at the worst ODD load and surface. Any failure caps the ODD speed below the failed test point or blocks release | TBD; no measured stop distance exists |
| Load | Worst ODD load per class: 0.85 t plank, 5.2 t set-once pod, 250 kg cell; the matrix runs at the worst load in the class | TBD |
| Surface | Benign greenfield pad and slab; slope at or below 15 percent, water table at or below 1.5 m, rock deeper than 1 m, fill at or below 3 m; excluded sites need a site case | Assumption; P0 site survey |
| Weather | Wind at or below 10 m/s at 10 m hook height, 8 at 14 m, 6 at 20 m, jib anemometer; shelter required in hot-humid and cold | Target; weather log |
| Detection | 1.35 m detection zone with a named 0.15 m margin; measured response at or below 100 ms and measured stop distance inside the zone | TBD; T4 and ACMS-IF-036 |

Stop release rule: measured response at or below 100 ms **and** measured stop distance inside the 1.35 m detection zone with the 0.15 m margin, leaving 1.20 m usable clearance. A failure at a speed point caps the ODD below that point or blocks release. No achieved value is claimed.

## 5. Residual risks

| ID | Residual risk | Severity | Disposition |
|---|---|---|---|
| RR-01 | PLr d and PLr c are calculated targets, not validated categories | High | Calculate category, MTTFd, DCavg, and proof-test interval at ACMS-G2; validate at ACMS-G4B and ACMS-G5A |
| RR-02 | Brake and valve faults may be detectable only at machine level, not through the proxy | High | At least one machine-level brake and valve test at T4 |
| RR-03 | Recovery of a stranded crawler may need a human in the pinch | High | T10 ladder and no-entry criterion; remote first, tow last |
| RR-04 | Detection can be blinded by dust, steam, or glare | Medium | Two modalities on safety-adjacent functions, plausibility monitor, barrier fallback |
| RR-05 | Wind and weather can exceed the ODD after start | Medium | Anemometer interlock, weather hold, shelter |
| RR-06 | Fuel or transfer can fail during an outage | Medium | Separate essential reserve, 8 h alarm, loaded test, three-tier shed |
| RR-07 | Dewatering can fail before backfill | High | Essential circuit, auto-restart, high-level alarm, battery backup, G6 test |
| RR-08 | Two-machine coordination can deadlock or collide | High | T10 before V0-U; timeout and lease expiry; simultaneous stop |
| RR-09 | A resident device or cloud outage can reach the motion path | Medium | Local-first control, VLAN isolation, no cloud in the motion path |
| RR-10 | Test evidence can be thin or unrepresentative | High | Family-balanced seeded faults, independent reviewer, signed records |

## 6. Security and privacy interfaces

- Presence sensing for safety is thermal and mmWave; cameras are not required in habitable rooms (ACMS-IF-036/037).
- Build OT, each dwelling, resident VLAN, guest VLAN, fleet, update server, and cloud are separate trust boundaries segmented in both directions (ACMS-IF-038).
- Motion commands are signed envelopes bound to device identity and lease; local SF0 and permissives never depend on the planner (ACMS-IF-016/038).
- Firmware updates are signed, anti-downgrade, and flash only at a task terminal with the zone latched, brake or energy safe state proven and a watchdog live (ACMS-IF-039).
- Telemetry is classed, retained, owned by the owner, streamed to WORM and exported or deleted by class (ACMS-IF-040, ACMS-IF-046, ACMS-IF-049/050).
- The privacy notice, DPA, subprocessors, contacts and archive availability precede the first capture (ACMS-IF-041); incident response has a named on-call (ACMS-IF-044).
- Trusted time and evidence service are their own boundaries (ACMS-IF-048/049).
- Signing keys and encryption keys have separate custody; the HSM signing identity uses a two-person ceremony and 12-month rotation (ACMS-IF-045).

## 7. Required signers

Safety engineer (owner of this case), building official, engineer of record, fire marshal, owner, and security lead sign the residual risk. The privacy lead signs the occupied privacy recheck at ACMS-G5A. The controls lead owns dispatch health and calibration fail-closed behavior (ACMS-IF-016). No robot signs.

## 8. Evidence status and links

- P-1 T4 seeded-fault and stop matrix, T10 two-machine coordination and recovery: [p0-demonstration-plan.md](p0-demonstration-plan.md) sections 2 and 3.
- P0 brake and egress test, shakedown, occupancy release: [p0-demonstration-plan.md](p0-demonstration-plan.md) sections 4, 7 and 8.
- Gate ladder and unsigned status: [gate-decision-register.csv](gate-decision-register.csv); architecture v1 section 16. ACMS-G3 precedes the first release-zone entry; the ACMS-G5A audits run during P0-S8 and sign at exit.
- Person-stop and occupied-presence interfaces: [interface-register.csv](interface-register.csv) ACMS-IF-036 and ACMS-IF-037.
- Architecture rules: [architecture-v1.md](architecture-v1.md) sections 10, 11 and 14.

Evidence grade is D asserted throughout. There is no A measured and no B tested record. A later revision may not claim a gate or a PLr until the named record exists and a named human signs it.
