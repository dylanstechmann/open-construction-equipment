<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-003: Mechanical drop-latch pawl, return-spring, and limit-switch inspection

## Applicability and safety links
Covers all 12 mechanical anti-drop safety dog assemblies (`BOM-MPG-LAT-001`, `SVC-MPG-003`; `SR-MPG-002`, `LC-MPG-007`, `FMEA-MPG-03`).

## Prerequisite
Complete `PR-MPG-002` (four-source LOTO + verified zero energy + rated mechanical service props installed).

## Inspection steps
1. Inspect each `4140`-class alloy pawl nose (`25 x 40 mm` concept section), column rack slot edges, twin `12 mm` clevis ears, and `30 mm` pivot pin + retainers (`TRQ-MPG-004`) for burrs, galling, cracking, or permanent set (`> 0.10 mm` permanent set after arrest requires immediate quarantine/replacement).
2. Inspect helical return springs (`2800 N/m`, `140 N` concept preload) for broken coils, corrosion, or relaxation; verify pawl returns cleanly to full `80 mm` overlap stop at `0 W` electrical power.
3. Verify cold-weather lubricant condition (`LUB-MPG-004`): remove thickened/contaminated grease and apply only the released thin low-temperature synthetic film; never pack heavy grease that could push lock time past the `55.31 ms` gravity free-drop window (`AN-MPG-003A` / `AN-MPG-004A`).
4. Verify redundant positive normally-closed engaged/retracted confirmation limit switches (`BOM-MPG-SEN-001`) actuate cleanly at full engagement without mechanical binding or loose brackets.
5. After any `drop_latch_arrest_event`, escalate immediately for qualified NDT/dimensional inspection of pawls, pins, clevis welds, and column rack slots (`PR-MPG-007`) before return to service (`PR-MPG-008`).

## Stop conditions and evidence
Any sluggish return, cracked spring, permanent deformation, or switch discrepancy prohibits operation until repaired and signed off under `PR-MPG-008`.
