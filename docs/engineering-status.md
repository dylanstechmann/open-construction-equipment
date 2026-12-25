<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-CTL-01 engineering status

**Baseline date:** 2026-11-15<br>
**Lifecycle:** Phase 0 — concept.<br>
**Physical release:** none. No prototype has been built, reviewed, or tested by this project.

## Evidence summary

| Area | Available now | Not established |
|---|---|---|
| Mission | Learning reference for open, maintainable electric compact track loader development | Production requirements, legal operating domain, user acceptance |
| Performance | Approximate numeric targets in `hardware/ctl01/design-inputs.json`; `AN-LC-001A`/`AN-LC-002A`/`AN-LC-003A`, `AN-HYD-001A`/`AN-HYD-002A`, `AN-ELC-001A`, `AN-BRK-001A`, `AN-STR-001A`, and `AN-THM-001A` provide partial unreviewed synthetic concept arithmetic (all 10 physical release rows remain `TBD`) | Capacity, stability, gradeability, endurance, braking distance, speed control, lifting performance |
| Mechanical | System decomposition, conceptual interfaces, non-fabrication envelope model, partial unreviewed `AN-LC-001A`/`AN-LC-002A`/`AN-LC-003A`, `AN-BRK-001A`, and `AN-STR-001A` synthetic static/braking/cross-slope/chassis-weld-bolt arithmetic | Detailed geometry, stress/fatigue life, section sizes, material/weld releases, ROPS/FOPS performance |
| Electrical | 96 V nominal LFP target, dual-drive/pump concept, independent protective-chain intent, partial unreviewed `AN-ELC-001A` and `AN-THM-001A` synthetic electrical-thermal and cooling/cold-soak screens (protection and cooling settings remain `TBD`) | Complete schematics, fault analysis, battery safety evidence, EMC, insulation coordination, charger integration |
| Hydraulic | Electro-hydraulic lift/tilt target, preliminary function/hose registers, partial unreviewed `AN-HYD-001A` and `AN-HYD-002A` synthetic power/force/relief/hose/counterbalance screens (no lift-arm structural FEA; physical release remains `TBD`) | Pressure/flow, component sizing, load holding, hose specification, thermal balance, validated flushing criteria |
| Controls/safety | Manual supervisory concept, independent safety-chain intent, seed I/O/hazards, non-certified Python/C++ host gate references | Safety requirements specification, PL/SIL allocation, circuit design, independent diagnostics, validated physical stopping and reset behavior |
| Manufacturing | Controlled process templates and evidence requirements | Supplier/PPI approvals, released drawings, qualified WPS/PQR, actual inspections or conformance records |
| Maintenance | Proposed intervals and safe-work planning | OEM/regulatory schedules, service limits, validated procedures, released torque/lubricant values |
| Autonomy | Simulation-first ADR plus host-only deterministic A*, pure pursuit, supervisory and unicycle-reference implementation | External perception, validated dynamics, real-time integration, fail-safe physical autonomy and field validation |
| Standards | Candidate applicability register | Current-edition purchase/review, jurisdiction analysis, conformity assessment/certification |

## Status vocabulary for registers

- `target`: desired value or behavior with no verification implied.
- `assumption`: provisional input; the consequence of being wrong must be examined.
- `TBD`: unresolved and must not be inferred or substituted during manufacture/service.
- `calculated`: reproducible engineering analysis exists; still not physical proof.
- `simulated`: executable model result with recorded model/version and limitations.
- `measured`: physical result tied to calibrated equipment, conditions, and raw evidence.
- `inspected`: a named competent person physically examined a specific item/unit.
- `reviewed`: identified qualified reviewer signed a specific version and scope.
- `released`: responsible owner authorized a defined configuration for an explicitly limited next activity; never a blanket safety statement.

These terms do not form an automatic ladder. Calculation does not imply measurement; measurement does not imply review; review of one component does not release the machine.

## Immediate engineering prerequisites

1. Establish operational design domain, intended attachments, foreseeable misuse, applicable jurisdiction, and current standards editions.
2. Complete risk assessment and a requirements specification with traceable safe states and acceptance criteria.
3. Resolve stability/load paths, protective structure strategy, structural/fatigue analysis, attachment interface engineering, and support/lifting points.
4. Resolve battery/charging safety, isolation/contactors, drive/braking behavior, hydraulics/load holding, thermal management, and service isolation.
5. Only then produce detailed drawings and controlled prototype plans for signed review. Keep all `TBD` physical settings unresolved in this phase.

No error found by later review should be hidden; update the affected target, hazard, requirement, and decision records together.

## Phase 2 host software evidence

The `oce` host CLI includes the [equipment planner](build-plan.md) (`build-plan`) and the ACMS-V2 studies (`acms-v2`). Most commands have installed-wheel modes (`60` total subcommands: `52` wheel-runnable, `8` source-only). The eight source-only commands `fab-readiness`, `mpg-safety-case`, `build-explorer`, `portfolio-summary`, `acms-check`, `acms-engineering`, `acms-workcell`, and `acms-supply` require a source checkout and fail closed with exit `2` in a wheel. The CLI also covers core commands (`validate`, `simulate`, `analyze`, `bunker`, `compare-bunker-schedule`, `maintenance`, `bom`), v0.5.0 trade-study/interchange commands (`physics`, `export-cad`, `powertrain`, dual-mode `site`, `economics`), unified equipment catalog (`19` equipment items: `14` OCE + `5` Tier A ACMS concept machines, `25` application profiles, `17` shop tools, `26` shared parts), `OCE-MPG-01` & Tier A ACMS hardware analysis / 3D showroom & CAM interchange (`catalog` with `--kit` and 3 engineering planners, `mpg-analyze` / `analyze --case mpg001`, `mpg-sim`, `mpg-detail`, `mpg-bench`, `mpg-electrical`, `mpg-frame`, `mpg-lift-sync`, `mpg-foundation`, `mpg-erection-climate`, `mpg-dynamics-fatigue`, `mpg-hydraulics-acoustics`, `mpg-space-frame`, `mpg-dispatch-queue`, `mpg-fire-corrosion-carbon`, `mpg-vehicle-ergonomics`, `mpg-power-blackout-ev`, `mpg-interlock-v2`, `mpg-interlock-reliability`, source-only `mpg-safety-case`, `acms-hardware`, 15-artifact `showroom-export` + 4 real CAM/flat-pattern files), recurring operations/readiness exports (`operating-handoff`, `robot-interfaces`, `operating-cycles`, `agriculture-support`, `fab-readiness`), deterministic `settlement-001`–`settlement-007` emitters/schedules/rollups (`settlement`, `fab-schedule`, `settlement-multisite`, `implement-matrix`, `emit-settlement-003`, `cap-inc-fab-plan`, `emit-settlement-004`, `emit-settlement-005`, `cap-inc-fab-plan-v2`, `emit-settlement-006`, `workshop-gantt-v1`, `emit-settlement-007`, `workshop-campaign-bom-v1`), source-only offline explorer/receipt commands (`build-explorer` `v1.10.0` with `DWG-MPG-01..18` and `AN-MPG-001A..018A`, `portfolio-summary` `v1.0.0`), and ACMS-01 corpus/studio commands (`acms-check`, `acms-engineering`, `acms-workcell`, `acms-supply`). The default synthetic yard produces deterministic JSON/SVG under ignored `builds/`; unit, integration, CLI and strict C++17 host checks (`firmware/ctl01/`, `firmware/acms_v2/`, `firmware/mpg01/`) run through `python3 tools/check_all.py`. All nine `OCE-CTL-01` `oce analyze --case` slices (`AN-LC-001A` default `lc001`, `AN-LC-002A` `lc002`, `AN-LC-003A` `lc003`, `AN-HYD-001A` `hydraulic`, `AN-ELC-001A` `electrical-thermal`, plus analytical TBD sizing screens `AN-BRK-001A` `brk001`, `AN-STR-001A` `str001`, `AN-HYD-002A` `hyd002`, `AN-THM-001A` `thm001`), `OCE-MPG-01` (`AN-MPG-001A`..`AN-MPG-019A`, `maintenance/mpg01/`, and unreleased `manufacturing/mpg01/` templates), and `oce acms-hardware` (`AN-APR/ABT/ACR/AM2/ARA-001A`) emit byte-identical deterministic analysis JSON with acceptance `NOT_ASSESSED`, review `UNREVIEWED`, and `physicalValidationPerformed: false`; none is a stability rating, ROC calculation, structural verification, PL/SIL certification, or protection specification. All 10 `TBD` physical-release rows in `hardware/ctl01/design-inputs.json` remain `TBD` (`DI-STR-002`, `DI-ENV-001`, `DI-MFG-001`, `DI-SRV-001`, and `DI-FST-001` torques remain standards/test-gated). These are agent-run software consistency results, not physical validation or signed owner review. The simulator is a documented kinematic approximation, and the service intervals remain proposed non-OEM values.

See `simulation.md`, `autonomy.md`, `engineering-calculations.md`, `maintenance-tooling.md`, `firmware.md`, and `repository-validation.md` for exact boundaries and commands. No ROS 2, hardware I/O, target image, controller flashing or deployment integration is present.

## BUNKER-01 documentation/design baseline — unreleased

`projects/bunker01/` adds a separate Phase 0 reference concept for a civilian **non-habitable** cut-and-cover reinforced-concrete utility enclosure. Its baseline contains requirements, architecture and safety boundaries; a real-site input register whose values are all null/TBD; unresolved human quality gates; synthetic work planning; honest fleet gaps; a conceptual BOM; visualization-only CAD; and maintenance/handover requirements. `oce bunker` now adds deterministic host-only quantity, earliest-start dependency, critical-path, autonomy-class accounting and selected-energy arithmetic using the canonical registers and CAD-matched synthetic example. It writes blocked JSON/SVG with explicit hypothetical gate-evidence timing (`gateAcceptancePerformed:false`), validates source CAD agreement, and runs from source or an installed wheel. See [BUNKER-01 planning](bunker-planning.md).

This is not an autonomous construction capability demonstration, structural design, excavation plan, safe shelter, procurement list, permit package, or physical readiness result. Unmodeled energy is `null`, not zero; the modeled-only subtotal is not project energy. No schedule date, total project energy, peak power, charger sizing, cost, supplier, borrow/haul decision, or percent autonomous readiness is produced.

No real site, permit, structural design, protective system, utility clearance, inspection, construction authorization, physical validation or use approval exists. Current occupancy, habitation, sleeping, storm-shelter/safe-room use, blast/ballistic/CBRN claims and construction from concept artifacts are prohibited. All nine CAD geometry values and all work durations are AI-authored synthetic assumptions, not engineering selections. OCE-CTL-01 cannot currently excavate, compact, pour/pump concrete or perform specialist work. See the [BUNKER-01 baseline](../projects/bunker01/README.md), its [safety boundaries](../projects/bunker01/safety.md), and [site-input status](../projects/bunker01/site-inputs.json).

## ACMS-01 concept status (`projects/acms01/`)

**Verdict:** **`DOES NOT SERVE`** (`2 MET / 18 PARTLY / 8 NOT MET` across the 28-row compliance matrix; `0 / 12` ACMS gates signed; `BUNKER-01` remains **non-habitable**). Every economic, safety, and simulation value in `projects/acms01/` is an unmeasured `target`, `assumption`, `TBD`, `arithmetic pin`, or `simulated` result (evidence grades **C cited** and **D asserted** only).

- **Cost baseline:** Owner 30-year all-in `1,150,920 USD` (`88.01%` of conventional, `19.21x` floor, `4.02x` construction, `3.16x` hard), missing M1 (`50%`) by `38.01` points (`51.88` at 60 years; utility `27.26` / `40.89`).
- **OCE-CTL-01 <-> ACMS-01 alignment (`acms-engineering` / [acms-oce-engineering.md](acms-oce-engineering.md)):** Audits live `hardware/ctl01/`, `ADR-0002` (`DI-SAF-001`, `DI-SOF-001`), `safety.py` (`SF1` parity), and `projects/acms01/system/interface-register.csv` (`61` rows), identifying `3/22` mapped OCE `IF-*` interfaces, `10` engineering contradictions (`ENG-C01`..`ENG-C10`), `8` `P-1 T4` fail-closed fault scenarios, and `5` `P-1 T10` `1.35 m` pinch recovery scenarios.
- **Study 1–2 workcell & room-assembly (`acms-workcell` / [acms-service-bay.md](acms-service-bay.md), [acms-room-assembly.md](acms-room-assembly.md)):** Deterministic `9` service-bay and `5` room-assembly scenarios, GLB/OpenSCAD snapshots, and offline browser studio (`acms-workcell.html`). See [projects/acms01/README.md](../projects/acms01/README.md).
- **Supply chain, materials & equipment-to-build (`acms-supply` / [acms-supply-equipment.html](acms-supply-equipment.html)):** Covers all `17` `DD03` building materials across 9 US USGS regional archetypes (`PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION`), `SUP-C01..C03` supply contradictions, metric build-site layout, `39` equipment/plant classes + `10` `P-1` verification rigs, live `equipment-database.json` bootstrap graph (`17` shop tools + `26` shared parts into `19` cataloged equipment items and `25` application profiles), and 2D metric envelope comparator.
- **Tracked OpenSCAD sources (`47` total):** `hardware/ctl01/cad/*.scad` (2) + `hardware/mpg01/cad/*.scad` (3) + `hardware/acms-{printer01,batcher01,carrier01,crawler-m2,rail-arm01}/cad/*.scad` (10) + `hardware/acms-v2-*/cad/*.scad` (28 across 14 packages) + `projects/bunker01/cad/*.scad` (2) + `projects/acms01/cad/{service-bay-section,room-assembly}.scad` (2), with `0` `.scad` entries packaged in wheels.
