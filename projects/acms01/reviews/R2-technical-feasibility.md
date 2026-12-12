<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# R2 technical and regulatory feasibility review

> **HISTORICAL ORIGINAL - an AI review of the then-current corpus.** Findings stay as written; current dispositions are owned only by [review-resolution.md](../system/review-resolution.md).

## Status

AI-authored, concept-only, unreviewed. Read: brief, architecture, gap audit, register, DD01-DD09, bunker01, docs. No other review seen.

## Findings

**R2-01 BLOCKER — architecture-v0.md:85, DD02:88,116, DD04:31.** A 5.2 t cassette cannot pass the 1.2 x 2.2 m hatch or 1,000 kg hoist (caps 250/40 kg). No interior path: SAC-1 is false and renewal needs a crane. Change: set-once, a 5.2 t bay and spreader, or split <=1 t.

**R2-02 BLOCKER — architecture-v0.md:73,85; DD08:24.** V3's 9.0 m grid, 0.30 m roof and 0.8 m cover give 23 kPa (~237 kNm/m): 300 mm is congested and needs beams. Buoyancy at a 2 m table (~20 kPa) exceeds 14.4 kPa cover; no uplift case. Failure: thin roof and flotation. Change: depth against cover, water table, anchors, dewatering.

**R2-03 BLOCKER — architecture-v0.md:39; DD04:134; DD02:101; DD09:31.** Q2 demands <=12 mm RSS; the chain is 32 worst, 13.7 RSS, 18 residual, closed by a 20 mm gasket. The cassette joint is 6 mm with a 4-9 mm gasket; navigation is 20 mm 1 sigma. Three incompatible gaps; local closing unproven and uncosted. Change: one joint schedule, Q2 restated, named metrology.

**R2-04 BLOCKER — architecture-v0.md:64,95; DD02:84,112.** The 60-minute MSL compartment is crossed by 600 x 1800-2100 mm open bays. No rated bay closure or battery-cartridge rating exists. Failure: each bay is a hole in the boundary; gallery fire and smoke enter rooms. Change: rated shutter and latch per bay and battery enclosure, or drop the compartment claim.

**R2-05 BLOCKER — architecture-v0.md:137,166; DD07:60; bunker01/safety.md:19-22.** A 600 m2 V3 inherits a 12 m2 legal analysis, and P4 stops only at backfill, after most spend. No second egress, smoke relief, ventilation, discharge or dewatering exists. Failure: permit and entry unresolved on the cost-compliant case. Change: rerun DD07 for 600 m2, two egress points, smoke, discharge, dewatering.

**R2-06 BLOCKER — DD04:34; interface-register.csv:21; DD05:32.** A 100 kVA feed and 300 kWh buffer must carry a 400 A mansion service (96-144 kVA) plus 30 kW printer, crane charging and six bays. No combined load or handover is stated. Failure: transformer undersized; the house service starves the build. Change: load schedule, peak shave, separate service, utility row.

**R2-07 MAJOR — architecture-v0.md:64,79,99; DD02:72.** The 12% MSL cap fails at V0: a 1.8 m by 10-12 m spine is 15-18% of 120 m2 before the 20 m2 depot. A 600 mm cell cannot recess into a 300 mm wall, so bay fronts eat the claimed 900 mm clear; fleet capital of 261 USD/house (DD08:102) is also implausible. Change: thicker bay wall or counted projection, and a fleet floor.

**R2-08 MAJOR — DD04:109; architecture-v0.md:85.** A 24 m x 10 m gantry on 0.3 m kerbs to +/-3 mm has no rail foundation, pile load or settlement case, and stops at 10 m/s. Rail settlement consumes print tolerance. Change: rail beam and pile design, track survey, height-dependent wind limit.

**R2-09 MAJOR — architecture-v0.md:85; DD03:27; DD04:30.** The wall is alternately 300 mm "nominal cavity" and a 260 mm shell; C-03 says 300 overstates mass 15%. Cover, leaf/cavity split, shear ties and infill pressure into green printed leaves are unstated. Failure: no section, two masses, uncertain composite action. Change: section, cover, ties, lift height, pump limit, one mass.

**R2-10 MAJOR — architecture-v0.md:127; DD08:27; DD04:55.** Cost uses 100 machine-hours per house; DD04's own table is 206 sequential hours, plus an unlisted pump. Failure: capital and utilization understated about 2x. Change: reconcile and reprice; add pump and cleanup.

**R2-11 MAJOR — DD06:45; DD09:97; architecture-v0.md:111.** Person-in-zone stop and occupied-maintenance mode rely on ordinary sensing and UWB; only e-stop and overspeed are SF0. Human detection sits in the sole protective path unrated. Change: classify it, set PLr/MPL for occupied work, or require barriers wherever humans share space.

**R2-12 MAJOR — architecture-v0.md:153; DD05:50.** G4 tests insulation, GFCI/AFCI and pressure only. The 200/400 A rear-stab panel cartridge has no temperature-rise, short-circuit withstand or AIC coordination test. Failure: unverified assembly energized. Change: IEC 61439 / UL 67 verification and fault-rating evidence in G4.

**R2-13 MAJOR — architecture-v0.md:47,80; DD05:59; DD02:128.** Q10's 32 dB Rw between dwellings is below normal apartment practice (~45-50 DnT,w). The 220 kg battery splits into 55 kg modules, above the 40 kg cap and 2.10 m, with no bay hoist. Change: DnT,w with a tested wall; 20 kg modules or a bay gantry.

**R2-14 MAJOR — architecture-v0.md:74,165; DD02:66.** V4 puts 4-8 storeys on a 6.0 x 9.0 core; no unit plan, second stair, pressurization or accessible units exist. A 60 A all-electric unit is marginal with gas unresolved. Failure: V4 cannot be approved. Change: two-stair pressurized core, Type A/B units, 100-125 A if gas is out.

**R2-15 MAJOR — architecture-v0.md:117,199; DD04:142-145.** Benign greenfield, 12% weather loss, an uncovered cell and a 1 mm/h rain stop, while Florida is the legal fiction. Failure: climate loss unestimated. Change: seasonal loss per climate, shelter option, urban and poor-soil exclusions.

**R2-16 MINOR — interface-register.csv:9,13,15,20; gap-audit-v0.md:108,110,112.** Rows omit AHJ, surveyor, EOR, fire, water, sewer, grid and commissioning; I008's sigma is instrument-only, I014 one-way despite export, I019 mixes cover and sump. Renumbering drops C-11 power, C-13 CTL-01 500/30 versus MC-02 900/45 kWh, C-15 wall arithmetic. Change: add and split rows; CTL-01 is a survey carrier only.

**R2-17 MINOR — architecture-v0.md:28,41; DD05:150; DD06:77.** "No site sealant" coexists with 5-8 year sealant renewal and gasket fatigue; the 100-year fabric rests on an untested joint. The 20 mL criterion covers couplers only; a five-minute hold is insensitive. Change: name sealed versus gasketed joints, access, method and sensitivity.

## Clean areas

- DD03 throughput, buffers and bottlenecks close, bounded by USGS data.
- EP0/EP1/EP2 epochs, the UTM scale argument and stale-map hold are sound.
- S0 versus S1-S3 tiering and the expiring lease are the right shape.
- DD07's signer ladder and the explicit G0-G7 stop criteria deny a robot signatory.

## Verdict

**REVISE.** Six blockers: cassette handling, bunker structure/uplift, tolerance contradiction, an open fire compartment, a void V3 legal basis, an undersized feed. Joint, section and load schedules must be single-valued.
