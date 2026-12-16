<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-FEEDSTOCK-CELLS Interface Control Document (Concept Only)

| Interface ID | From -> To | Domain | Specification / Boundary (Concept Unreviewed) |
|---|---|---|---|
| IF-V2FC-PWR-001 | 5.0 MWp Solar PV + 20 MWh Buffer -> Cells C1..C5 | Electrical | DC/MV hub bus supplying `4.40 MW` peak cell demand with `<20%` SOC load-shedding protecting C2/C3 molten furnace hold |
| IF-V2FC-MIN-001 | Local Quarry / Urban Scrap -> Cells C1..C4 Hoppers | Material | Assayed clay/limestone (`C1`), dry shredded steel/Cu (`C2`), dry `6061/6063` Al & cullet (`C3`), washed PP-R/HDPE/EPDM (`C4`); `<= 0.10%` moisture into molten zones |
| IF-V2FC-MET-001 | Cell C2 OES & Proof Rig -> PT Strand Spooling | Quality | Inline OES chemistry (`0.78-0.85% C` -> `1,860 MPa` `>=1,395 MPa` proof; `0.55-<0.78% C` -> `1,450 MPa` derate `>=1,087.5 MPa` proof; else quarantine) + continuous `0.75 f_pu` tension proof |
| IF-V2FC-MEP-001 | Compact OEM IC Pack + C3/C4 Parts -> Cell C5 | Integration | Combines `~35 kg`/mansion purchased SiC/compressor/sensor pack with cell-made chassis/manifolds, `<150 g` R290 charge & `900 kPa`/`500 V` burn-in |
| IF-V2FC-POD-001 | Cells C1..C5 -> Stage 2/3 20-ft ISO Transport Pods | Logistics | Standardized `18 t`-net (`20 t`-gate) bulk silos and pre-tested cartridge racks (`5` pods/V2 mansion vs `43` legacy DD03 trucks = `8.60x` cut) |
| IF-V2FC-DAT-001 | Cell Interlock -> CSV Logger / CLI Analyzer | Data | Non-safety-rated `feedstock_cell_interlock.hpp` emitting 18-column CSV parsed by `oce acms-v2 --cells --cells-data` |
| IF-V2FC-SAF-001 | Moisture / Coolant / LEL / Over-Temp -> Hardwired Safety | Safety | Independent hardwired steam-explosion, kiln over-temp, coolant-flow, and R290 LEL purge relays strictly independent of sequencer per ADR-0002 |
