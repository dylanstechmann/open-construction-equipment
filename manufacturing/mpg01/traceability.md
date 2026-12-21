<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Approvals: none.

# OCE-MPG-01 serialized unit genealogy and traceability (unreleased template)

Implements the future documentation structure required by `SR-MPG-014` (`HZ-MPG-011`) and referenced at handover by `maintenance/mpg01/procedures/PR-MPG-008-return-to-service-and-genealogy-signoff.md`. No serialized garage unit has been built or released.

## Unit dossier contents (required prior to erection/commissioning)

1. **Configuration baseline:** Unit serial ID, architectural variant (`2L x 3B`, `2-car`, `4L x 2B`, `all-chain`), released drawing/BOM revision index, and signed G3 work authorization (`OP-MPG-000`, `QC-MPG-001`).
2. **Structural & weld genealogy:** Mill heat numbers for all 8 columns, headers, baseplates, and 5 pallets; welder IDs, WPS/PQR IDs, consumable lots, weld map, and raw NDT reports (`OP-MPG-030`, `OP-MPG-040`, `QC-MPG-004..006`).
3. **Erection, slab & torque records:** Qualified foundation/slab sign-off, anchor lot numbers, actual plumb/level survey measurements, and calibrated-tool torque witness logs for every `TRQ-MPG-001..010` joint (`OP-MPG-080`, `QC-MPG-009`, `QC-MPG-010`).
4. **Safety-critical assembly serials:** Serialized records for all 12 drop-latch pawls/springs (`BOM-MPG-LAT-001`), 6 lift cylinders (`BOM-MPG-HYD-002`), 3 CBV manifolds (`BOM-MPG-HYD-003`), lift/shuttle chain lots (`BOM-MPG-LFT-001`, `BOM-MPG-SHT-001`), safety relay, series contactors `KM1`/`KM2`, and OSSD light curtains (`BOM-MPG-SAF-001`).
5. **Proof-test, electrical & software identity:** Hydraulic flush particle counts, pressure/CBV proof curves, PE bonding and insulation readings, timed E-stop/light-curtain stopping records, `AN-MPG-004A` proof-bench evidence reference, non-safety controller configuration hash, and all closed NCR dispositions (`OP-MPG-100..150`, `QC-MPG-011..020`).

## Evidence integrity rule

Records must be captured contemporaneously with instrument calibration IDs and named signatures. Reconstructed records, unsigned travelers, or agent-authored entries do not satisfy `SR-MPG-014`.
