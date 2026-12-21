<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-007: Gantry structural steel, critical welds, baseplate anchors, and bolt-torque witness audit

## Applicability and safety links
Covers HSS gantry columns (`BOM-MPG-STR-001`), overhead tie beams and lateral cross-bracing (`BOM-MPG-STR-002`), steel pallets (`BOM-MPG-PAL-001`), and structural anchor/splice fasteners (`BOM-MPG-FST-001`) (`SVC-MPG-012`; `SR-MPG-008`, `SR-MPG-009`, `SR-MPG-014`, `AN-MPG-003A`).

## Prerequisite
Complete `PR-MPG-002` (four-source LOTO; unload structure where specified by the signed structural PE inspection plan).

## Inspection steps
1. **Column plumb & baseplate/anchor audit (`TRQ-MPG-001`, `IF-MPG-MEC-001`):** Inspect concrete slab around all baseplates (`300 x 300 x 25 mm` concept) for cracking, spalling, or grout crushing; inspect `4x M24` Class 8.8 anchor bolt witness marks for rotation, corrosion, or elongation. Never blanket re-torque anchors outside the released structural joint plan (`LUB-MPG-007`).
2. **Header end-plate & diagonal bracing splices (`TRQ-MPG-002`, `TRQ-MPG-003`):** Inspect `4x M20` Class 8.8 header end-plate bolts and cross-bracing gussets (`K = 1.0` braced portal assumption) for witness-mark slip, missing lock hardware, or corrosion.
3. **Critical welds & post-arrest NDT (`SR-MPG-009`):** Visually inspect circumferential column-base fillet welds (`8 mm` `E70XX` concept), drop-latch clevis welds, sheave brackets, and pallet wheel-tray stringers for cracks or coating flaking. After any `drop_latch_arrest_event` or `seismic_or_impact_event`, require qualified NDT inspection per approved WPS/PQR before reuse.
4. **Torque-log traceability (`SR-MPG-014`):** Record calibrated torque wrench serial ID, calibration due date, measured witness/torque results, and joint IDs (`TRQ-MPG-001`..`010`) into `boltTorqueLogIds`.

## Stop conditions and evidence
Any weld crack, baseplate uplift/spalling, loose structural anchor, or missing mill-cert/WPS traceability locks out the gantry until a qualified structural engineer issues a written disposition and `PR-MPG-008` is completed.
