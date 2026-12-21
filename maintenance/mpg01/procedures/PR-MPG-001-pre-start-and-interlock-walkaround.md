<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

This is not an OEM manual or authorization to inspect or operate a parking gantry. Stop for any defect, active fault, or `TBD` value. Never defeat any E-stop, light curtain, drop-latch switch, slack-chain switch, or guard.

# PR-MPG-001: Pre-start walkaround, envelope gauge, and safety-interlock check

## Applicability and safety links
Proposed daily / before-each-use check for a future released `OCE-MPG-01` unit (`SVC-MPG-001`, `SVC-MPG-002`, `SVC-MPG-011`; `SR-MPG-003`, `SR-MPG-004`, `SR-MPG-005`).

## Steps (from safe perimeter outside moving bays)
1. Confirm unit ID, current service-due status (`oce maintenance --platform mpg01`), and absence of active LOTO locks or defect tags. Never remove another person's lock/tag.
2. Visually inspect gantry columns, baseplates, fixed chain mesh guards (`SR-MPG-012`), entry gates, warning labels, hydraulic hose sleeves, and the `60.5 L` secondary drip pan for oil, debris, corrosion, or deformation. Never reach into a bay or under a suspended pallet.
3. Verify entry light curtains and optical/mass vehicle envelope gauges (`2200 kg`, `4.90 x 2.05 x 1.85 m` concept limits) are unobstructed, clean, and functional using approved test rods/blocks per released manual.
4. Confirm control console shows `DISABLED` with zero active motion command after power-up (zero automatic restart).
5. Execute the released operator test sequence for dual-channel E-stop (`ESTOP_TRIPPED`), light-curtain intrusion (`LIGHT_CURTAIN_BREACH`), deliberate zero-command manual reset (`DISABLED`), and clean arm (`ARMED`).

## Stop conditions and evidence
Any oil in drip pan, damaged guard, failed E-stop/curtain trip, automatic restart on release, or uncertain sensor indication is an immediate **STOP / TAG OUT** condition requiring `PR-MPG-002` and `PR-MPG-008`.
