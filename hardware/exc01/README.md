<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-EXC-01 · Excavator capability study

**R0 fleet placeholder · AI-assisted hobby study · all decisions open.** This study compares two existing synthetic records. It does not select an excavator, a method of excavation, a power system or a protective system. The [fleet register](../../projects/bunker01/construction/fleet-register.csv) still records BF-002 as missing. No physical digging, entry, fabrication, energization or autonomy is authorized.

## The first two design conflicts

| Question | Demand | Candidate | Finding |
|---|---|---|---|
| Can the tool reach the modeled bottom? | BUNKER-01 geometric depth 3.65 m | APP-EXC-UTILITY-DIG nominal depth about 2.5 m | **1.15 m short** even before horizontal reach, support and clearance constraints |
| Does one nominal charge cover the modeled work? | BW-008 allocates 80 kWh to BF-002 | One PART-BAT-LFP-PACK, 30 kWh nominal | **At least 50 kWh missing** under idealized accounting |
| Can one hauler charge cover its modeled share? | BF-003 has 36 kWh across its work | One OCE-HAUL-01 with the same nominal pack | **At least 6 kWh missing** before losses and reserve |

Reproduce with `oce build-plan --project bunker --json`. Inspect `details.excavation`, `details.power.byEquipment` and `equipment.OCE-EXC-01.affectedIfAbsent`. The inputs are the [catalog](../catalog/equipment-database.json), [synthetic geometry and selected energy assumptions](../../examples/bunker/synthetic-bunker01.json) and [work register](../../projects/bunker01/construction/work-breakdown.csv). The 80 kWh figure is a planning allowance, with no measured duty cycle. The pack comparison uses the catalog part once per listed unit. It does not establish usable capacity, swap feasibility, charger sizing or endurance.

**Research priority** — keep the mini-excavator as a comparison and request a purpose-designed excavation carrier or an external specialist alternative with a documented working envelope. An extra 1.15 m of nominal depth is not a boom-length specification. A changed linkage changes loads, stability, useful force and energy demand. The loader, its trencher attachment and the [M-EARTH grading and assay concept](../acms-v2-m-earth/README.md) lack a demonstrated BW-008 solution.

## Excavator and hauler comparison

The [load and haul study](../../docs/earthworks.md) compares two published electric excavator configurations with the EXC-D01 depth and EXC-D03 energy inputs. It also models part of EXC-D05 and EXC-D06 with a single loading queue and a receipt ledger. Run `oce build-plan --earthworks --haulers 3 --missing-receipt 5` or [open the fleet comparison](../../docs/build-plan.html#earthworks). Inspect the reserved material when a transfer goes unconfirmed. None of these calculations establishes a working envelope or closes a design question.

## Working radius and usable energy

The [interactive reach and energy comparison](../../docs/build-plan.html#excavator) gives minimum far-corner radii of 5.831 m and 6.500 m for the two centered frontage cases, before allowing for any machine offset. The [EXC-D01 and EXC-D03 calculations](../../docs/excavator.md) distinguish those geometric demands from known machine limits. Under the AN-PWR-001 storage sensitivity, the 30 kWh placeholder delivers 23.04 kWh. That leaves a 56.96 kWh gap against the synthetic allowance. Neither the arithmetic nor the chart checker changes the R0 design.

The [arm-cycle fixtures](../../docs/excavator-cycle.md) compare two articulated paths through the modeled cut. The extended lift crosses the far wall between clear endpoints. The retracted example clears the synthetic solids, including the receiving box and the return footprint check. The comparison leaves link sizing, hydraulic force and ground support questions open.

The [static load screen](../../docs/excavator-load.md) applies gravity to the same arm cycle and tests modeled pressure, cylinder stroke and load transfer through two track footprints. The results leave actual hydraulic, structural and ground ratings open.

## What the replacement concept must demonstrate

| Study ID | Required design input | Proposed design or fabrication work | Evidence needed before selection |
|---|---|---|---|
| EXC-D01 | Protected work envelope, surveyed utilities, water, machine support reactions and tool pose | Compare specialist equipment envelopes to a tracked, slewing carrier with articulated boom, stick and bucket | Reviewed reach maps through the entire cycle, including dump clearance, collisions and exclusion limits |
| EXC-D02 | Soil variability, attachments, dynamic loads and recovery cases | Model tool force, pivot reactions, slew braking, chassis stability, structural fatigue and bearing interaction together | Verified load cases, nonlinear analyses where needed, independent review and separately authorized validation |
| EXC-D03 | Energy, peak loads, reserve and thermal limits | Compare charging downtime, a larger storage architecture and an external supply concept with isolation requirements | Duty trace, protection coordination, wet-environment review and supplier evidence for the complete power path |
| EXC-D04 | Material traceability and inspectable structural details | Compare fabricated members and machined interfaces with supplier-qualified tracks, slew components and hydraulic assemblies | Controlled drawings, qualified processes, dimensional and joint inspection plans, traceable component records |
| EXC-D05 | Changing ground, visibility, machinery separation and communications loss | Model the interaction with survey control, temporary works, water monitoring, the hauler queue and an independent protective channel | Hazard analysis, fault scenarios, verified safe states, manual priority and recovery evidence |
| EXC-D06 | Incoming and outgoing load identity | Track excavated volume, material class, destination approval and hauler receipts independently | Reconciled volumes and masses, independent material classification and approved disposal or reuse records |

The BUNKER-01 [safety record](../../projects/bunker01/safety.md) assigns support, access, utility and water decisions to qualified people. The US [OSHA excavation requirements](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651) and [protective systems provisions](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.652) are starting points for jurisdiction review, consulted 2026-12-18. Simulated geometry supplies no safe edge distance or protective design.

## Fabrication and interface gaps

Run `oce catalog --kit OCE-EXC-01 OCE-HAUL-01 OCE-COMP-01 --json` to isolate the three earthwork placeholders. In the [build planner](../../docs/build-plan.md), `kit.selections[].parts_per_unit` preserves each catalog role. `kit.parts` consolidates the whole project kit by identifier. These lists are incomplete and unpriced beyond the existing synthetic entries.

| Catalog reuse hypothesis | Outstanding engineering work |
|---|---|
| PART-TRACK-MODULE, PART-STEEL-CHASSIS-DECK, PART-STEEL-HSS-COL, PART-CW-STEEL-BALLAST | Ground reactions, slew bearing and gear set, track drive and parking restraint, section and fatigue sizing, tail clearance |
| PART-HYD-CYL-HEAVY, PART-HYD-PUMP-10KW, PART-HYD-VALVE-HOLD, PART-HYD-HOSE-KIT | Duty matching, load retention, cylinder geometry, hydraulic protection, contamination and thermal management |
| PART-SHEAVE-2TO1-KIT | The catalog reuses a sheave family at a pivot. Clevis, pin, bushing and bearing suitability are unresolved. No interchangeability credit |
| PART-BAT-LFP-PACK, PART-ELC-MOTOR-5KW | Energy deficit, drive sizing, disconnects, power conversion, charging interface and fault containment |
| PART-CTL-PLC-OPEN, PART-SAF-ESTOP-CHAIN | Independent sensing, operator priority, isolation and protective functions still require separate design |
| Absent as dedicated assemblies | Bucket and wear parts, retention system, swing support, tool-pose instrumentation, protection against falling objects and validated personnel detection |

The proposed autonomy interface uses a revision-controlled work package, an approved-envelope reference and an identified receiving hauler. It would return tool-pose provenance, exception codes and a material receipt. Unknown ground movement, loss of location confidence, conflicting control authority or an unacknowledged handoff must remain visible. The [native handoff replay](../../docs/earthwork-mission.md) checks synthetic excavator and hauler observations against the same ticket. It keeps the loading bay reserved when tool clearance goes unconfirmed. Motion commands, protective implementation and field validation remain open. [ADR-0002](../../docs/decisions/ADR-0002-independent-safety-and-simulation.md) and the [release gates](../../docs/validation-and-release.md) still govern.
