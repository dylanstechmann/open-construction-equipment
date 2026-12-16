<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG5-CLOSED-LOOP-ROOM Interface Control Document (Concept Only)

| Interface ID | From -> To | Domain | Specification / Boundary (Concept Unreviewed) |
|---|---|---|---|
| IF-V2R5-STR-001 | Coupled 3-Pier Wall -> Foundation Slab | Structural | 3x 1.50 m dry-stack piers with stainless toe-confinement shoes (`<= 14.0 MPa`), steel shear dowels (`SF_slide = 2.35`), and base PT anchor pockets |
| IF-V2R5-STR-002 | Unbonded EAF PT Tendons -> Pier Top Anchor Caps | Structural | 2x 15.2 mm 1,860 MPa strands/pier (`H_wall = 2.70 m`, `L_u = 2.90 m`, `0.28 f_pu = 520.8 MPa` -> `72.91 kN`/strand, recessed `200x200 mm` plate bearing `1.82 MPa`) |
| IF-V2R5-STR-003 | Adjacent Coupled Piers -> Bolted S235 O-Fuses | Structural | Replaceable bolted mild-steel O-connector fuses across `16 mm` joints (`60 kNm`/pier yield @ `0.35%` drift, `1`-at-a-time autonomous swap) |
| IF-V2R5-VLT-001 | 4.50 m Funicular Vault -> Pier Springing & Ties | Structural | Dry-stacked `0.25 m` voussoirs (`0.65 m` rise) + recycled EAF springing tie-rods @ `1.50 m` spacing (`SF_tie = 2.07`) + folding steel centering interface |
| IF-V2R5-ENV-001 | South Wall Opening -> Dry-Gasket Glazing Cassette | Envelope | `1.20 x 2.10 m` `Head #5` recycled-Al triple-glazed frame with dual-lip dry EPDM gasket (`<= 0.60 ACH50`, zero wet caulk) |
| IF-V2R5-MEP-001 | Integrated East SPINE-2700 -> Room Living Space | MEP / Fluid | 3x `MANIFOLD-6S` bays (`THM-R290`, `ELC-SSCB`, `PLM-HYD/DN40`) on `1.50 m` aisle with `0 mm` exterior wall recess and prove-dead `<= 1.0 V` LOTO |
| IF-V2R5-DAT-001 | Rig 5 Sequencer -> CSV Logger / CLI Analyzer | Data | Non-safety-rated `rig5_room_closed_loop.hpp` outputting 22-column CSV parsed by `oce acms-v2 --rig5 --rig5-data` |
| IF-V2R5-SAF-001 | Zone Curtains / PT Relief / Bay LOTO -> Safety Relay | Safety | Independent hardwired `M-SET`/`M-SERVE` zone mutex, `0.75 f_pu` hydraulic relief, and vault-centering lock per ADR-0002 |
