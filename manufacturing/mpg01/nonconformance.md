<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**CONTROL TEMPLATE:** OCE-MPG-01 | Revision 0.0-concept | Status **UNRELEASED — DO NOT EXECUTE** | Approvals: none.

# OCE-MPG-01 nonconformance and containment procedure (unreleased template)

Defines mandatory stop, quarantine, engineering disposition, and re-inspection rules when any fabrication, erection, hydraulic, electrical, or safety-chain check fails acceptance (`SR-MPG-009`, `SR-MPG-014`).

## Containment and escalation

1. **Immediate stop and physical segregation:** Tag nonconforming columns, pallets, latches, chains, hydraulic parts, or electrical panels and move to physical quarantine (or apply LOTO hold tags on erected gantry assemblies).
2. **Prohibited field workarounds:** Never grind or weld over structural defects without an engineering repair WPS, never elongate anchor/bolt holes on site, never substitute unverified fastener grades or hydraulic hoses, and never jumper/bypass a safety-chain sensor or interlock to continue testing (`SR-MPG-007`, `SR-MPG-013`).
3. **Engineering disposition:** Only the named responsible engineer (and qualified structural/functional-safety engineer for load-path or safety-chain items) may disposition `rework_per_approved_instruction`, `use_as_is_with_signed_reanalysis`, or `scrap`.
4. **Re-inspection and genealogy closure:** Every reworked item repeats full `QC-MPG-*` inspection and NDT/test gates, and the signed NCR closes in the unit genealogy dossier (`traceability.md`) before advancing past the hold point.
