<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-004: Hydraulic HPU, counterbalance valve, filtration, thermal switch, and containment service

## Applicability and safety links
Covers `10 kW` HPU (`BOM-MPG-HYD-001`), 2:1 reeved cylinders (`BOM-MPG-HYD-002`), port-mounted CBVs (`BOM-MPG-HYD-003`), hoses/sleeves (`BOM-MPG-HYD-004`), and `60.5 L` secondary drip pan (`SVC-MPG-004`..`SVC-MPG-007`; `SR-MPG-001`, `SR-MPG-010`, `IF-MPG-HYD-001`).

## Prerequisite
Complete `PR-MPG-002` (four-source LOTO, rated service props engaged, and verified `0 MPa` zero trapped pressure) prior to any hose, filter, valve, or reservoir opening. Never search for hydraulic pinhole leaks with hands or fingers.

## Inspection and service steps
1. **Hoses & `60.5 L` secondary containment (`SVC-MPG-005`):** Inspect steel tubes, flexible hoses (`>= 25 MPa` working / `>= 100 MPa` burst concept rating), burst sleeves, fittings (`TRQ-MPG-006`), and the `60.5 L` (`110%`) steel drip pan for weeping, abrasion, blistering, or kinks. Never tighten a pressurized fitting.
2. **ISO 46 oil sample, `10 um` filter & `65 C / 60 C` thermal switch (`SVC-MPG-006`):** Draw clean oil sample per OEM port procedure; inspect `10 um` (`beta_10 >= 200`) return filter bypass indicator and replace element cleanly; verify thermal-inhibit switch triggers at `65.0 C` and clears at `60.0 C` (`SR-MPG-010`, `AN-MPG-002A`) with calibrated reference probe.
3. **Oil replacement (`SVC-MPG-007`):** Replace ISO VG 46 oil (`LUB-MPG-001`) at `1,500` HPU running hours or `3 years` (`1,095 days`) calendar oxidation cap, whichever occurs first, recording oil lot ID and lawful disposal receipt.
4. **CBV static zero-creep verification (`SVC-MPG-004`):** Under released controlled test procedure with perimeter cleared and props staged, verify port-mounted counterbalance valves hold load with `<= 0.50 mm/h` creep and cracking pressure within `+/- 5%` of released setting (`6.21 MPa` concept target, `AN-MPG-003A` / `AN-MPG-004A`).
5. **50/50 rotary gear flow divider sync:** Confirm bottom-stroke re-sync relieves accumulated pallet elevation skew (`<= 41.0 mm` concept bound; `<= 20.5 mm` cylinder rod sync skew).

## Stop conditions and evidence
Any active hose seep, CBV drift `> 0.50 mm/h`, failed thermal switch, or uncontained oil spill halts service pending qualified hydraulic repair and `PR-MPG-008` signoff.
