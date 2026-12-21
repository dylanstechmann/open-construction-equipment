<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Approvals: none.

# OCE-MPG-01 make-buy and technical-sourcing plan (unreleased template)

Maps all 16 generic concept items in `hardware/mpg01/bom/mpg01-bom.csv` to future qualified fabrication or supplier-review paths. No supplier is approved, no vendor part number is selected, and no purchase order is authorized.

## Structural and mechanical make items

- `BOM-MPG-STR-001` (gantry columns) & `BOM-MPG-STR-002` (overhead beams/bracing): make at qualified structural steel fabricator under PE-signed drawings, traceable mill heat certs, qualified WPS/PQR, and weld NDT (`SR-MPG-008`, `SR-MPG-009`).
- `BOM-MPG-PAL-001` (wheel-tray vehicle pallets): make with verified deck flatness, wheel-stop retention, drip-tray welds, and UHMWPE slide-shoe mounting interfaces (`HZ-MPG-008`, `SR-MPG-009`).
- `BOM-MPG-LAT-001` (mechanical drop-latch pawls): make-or-buy precision alloy-steel pawls, clevis ears, pivot pins, and return springs with metallurgy/heat-treat certs and proof-bench verification (`LC-MPG-007`, `SR-MPG-002`).
- `BOM-MPG-SHT-003` (UHMWPE wear rails & floor tracks): make-or-buy sacrificial polymer strips and bolted steel guide channels with verified dry-running clearance (`IF-MPG-MEC-003`).

## Hydraulic, chain, electrical, and safety buy/integrate items

- `BOM-MPG-HYD-001` (10 kW HPU), `BOM-MPG-HYD-002` (2:1 lift cylinders), `BOM-MPG-HYD-003` (CBV load-holding manifolds), `BOM-MPG-HYD-004` (guarded hose kits): buy/integrate from qualified hydraulic suppliers with pressure/burst certs, buckling curves, ISO cleanliness proof, and 110% drip-pan verification (`IF-MPG-HYD-001`, `SR-MPG-001`, `SR-MPG-010`).
- `BOM-MPG-LFT-001` (2:1 sheaves/pins/lift chains) & `BOM-MPG-SHT-001` (ANSI #80 shuttle chain kits): buy certified chain/sheave lots with breaking-load/fatigue documentation and matched sprockets (`DI-MPG-CHN-001`, `SR-MPG-012`).
- `BOM-MPG-SHT-002` (2.2 kW geared shuttle motors + VFDs), `BOM-MPG-CTL-001` (non-safety sequencing controller): buy/integrate with motor/VFD/braking-resistor datasheets and galvanic isolation from hardwired safety chain (`IF-MPG-ELC-002`, `SR-MPG-006`, `SR-MPG-007`).
- `BOM-MPG-SEN-001` (24 limit/proximity/latch/slack sensors) & `BOM-MPG-SAF-001` (hardwired safety relay, dual-channel E-stop, OSSD light curtains): buy certified functional-safety components with published B10d/PFHd data and positive-opening contacts (`IF-MPG-SAF-001`, `IF-MPG-SAF-002`, `SR-MPG-004`, `SR-MPG-005`).
- `BOM-MPG-FST-001` (structural bolts and slab anchors): buy traceable property-class fasteners and qualified concrete anchors with lot certificates (`IF-MPG-MEC-001`, `SR-MPG-008`, `SR-MPG-014`).

## Release gate

Every buy/make item requires released procurement drawings, incoming acceptance (`incoming-inspection.md`), and a signed G3 manufacturing authorization before kitting (`OP-MPG-000`).
