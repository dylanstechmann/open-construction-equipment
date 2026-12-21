<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Approvals: none.

# OCE-MPG-01 incoming inspection and kitting plan (unreleased template)

No structural steel, mechanical safety hardware, hydraulic component, roller chain, or safety-chain device may enter controlled kitting without verified identity, documentation, and physical receiving inspection (`OP-MPG-010`, `QC-MPG-002`, `SR-MPG-014`).

## Mandatory receiving checks

1. **Structural steel (`BOM-MPG-STR-001`, `BOM-MPG-STR-002`, `BOM-MPG-PAL-001`):** Match heat numbers stamped on HSS columns, plates, and beams to mill test reports (chemistry, yield/tensile strength). Quarantine unmarked stock.
2. **Alloy latch components & fasteners (`BOM-MPG-LAT-001`, `BOM-MPG-FST-001`):** Verify material/heat-treat certs for pawls and pivot pins, fastener property-class head markings, and slab-anchor lot traceability. Never mix fastener lots.
3. **Roller chains & sheaves (`BOM-MPG-LFT-001`, `BOM-MPG-SHT-001`):** Verify ANSI #80 / leaf-chain lot certificates, visual link/pin integrity, nominal 10-pitch baseline measurement (`PR-MPG-005`), and sheave groove geometry.
4. **Hydraulic assemblies (`BOM-MPG-HYD-001..004`):** Confirm factory port caps are intact (reject uncapped/contaminated ports), pressure/burst ratings match released circuit drawings, and relief/CBV serial numbers are logged.
5. **Electrical, VFD, sensors & hardwired safety devices (`BOM-MPG-SHT-002`, `BOM-MPG-CTL-001`, `BOM-MPG-SEN-001`, `BOM-MPG-SAF-001`):** Verify exact safety-relay, contactor, OSSD light-curtain, and positive-opening limit-switch model/revision against released safety schematics; inspect enclosures and terminals for shipping damage.

## Quarantine rule

Any missing certificate, damaged port cap, unreadable heat number, or substitution triggers immediate hold and NCR routing (`nonconformance.md`). Informal shop substitutions are prohibited.
