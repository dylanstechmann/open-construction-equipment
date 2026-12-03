<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Synthetic `settlement-007` Phase 4.2 13-Week Workshop Campaign Energy/Thermal & Honest 2-Tier BOM Rollup (`oce workshop-campaign-bom-v1`)

> **SIMULATION ONLY — SYNTHETIC HOBBY/LEARNING PROTOTYPE.** This document and the generated `settlement-007` Phase 4.2 artifact ([`examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json`](../examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json)) are AI-assisted, agent-run personal hobby and learning exercises. All OCE hardware platforms, workshop schedules, 13-week electrical/thermal trajectories, `deep-space-ship` zero-g workshop allowances, and Tier-2 `CAP-INC-01/02/03/05` (`10` concept parts) remain strictly **`R0` concept only** (`physical_fabrication_completed=false`, `synthetic_illustrative_only=true`). Tier-1 `follow-me-drone-agent` printable CAD parts (`4` parts) remain unprinted **`R2` PrusaSlicer estimates** (`r3_printed=false`, `r4_tested=false`, `r5_released=false`, `measured=false`, `print_authorized=false`, none is a flight part), and Tier-2 `R0` `CAP-INC` parts enforce `part_mass_kg: null`, `mass_status: "unquantified_r0_concept_only"`, `print_authorized: false`, and `sterile_fluid_path: false` with zero invented masses. **`BG-001`–`BG-015` remain UNRESOLVED** (`constructionAuthorized=false`, `constructionBlocked=true`, `nonHabitable=true`, `fabricationRelease=false`, `physical_operation_authorized=false`, `physicalValidationPerformed=false`), lifecycle gates **`G0`–`G7`** remain **`not_met`**, `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**. Owner review pending (not owner-supplied requirements).

## Overview and provenance

Phase 4.2 derives `open-construction-equipment`'s `settlement-007` deterministic 13-week (`P1–P2` pre-campaign + `W1..W11` campaign, `91` days) workshop electricity, first-law thermal rejection, `+8%` closed-habitat HVAC/power coupling rollup, and honest 2-tier BOM directly from vendored Hub Phase-3 `settlement-007` allocation CSVs and local OCE fixtures:

- **Vendored canonical scenario:** [`examples/settlement-007/scenario.json`](../examples/settlement-007/scenario.json) (`16908` bytes, SHA-256 `c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475`).
- **Vendored Hub Phase-3 `settlement-007` allocation CSVs (byte-identical from `habitat-resource-sandbox`):**
  - [`examples/settlement-007/hub/task-assignments.csv`](../examples/settlement-007/hub/task-assignments.csv) (`76029` bytes, SHA-256 `5fa9b9a2e5742fa30bb544210781dc1e2b7f69f85fa29c2963b8ca28fedc3b74`).
  - [`examples/settlement-007/hub/site-summary.csv`](../examples/settlement-007/hub/site-summary.csv) (`2203` bytes, SHA-256 `1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34`).
  - [`examples/settlement-007/hub/counterfactual-cap-inc.csv`](../examples/settlement-007/hub/counterfactual-cap-inc.csv) (`11704` bytes, SHA-256 `bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f`).
  - [`examples/settlement-007/hub/energy-thermal-overlay.csv`](../examples/settlement-007/hub/energy-thermal-overlay.csv) (`7085` bytes, SHA-256 `678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3`).
- **Pinned cross-repo read-only reference digests (portable repo-relative labels):**
  - `habitat-resource-sandbox/examples/settlement-007/allocation/allocation.json` (`1728183` bytes, SHA-256 `976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f`).
  - `habitat-resource-sandbox/examples/settlement-007/allocation/energy-thermal-overlay.csv` (`7085` bytes, SHA-256 `678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3`).
  - `follow-me-drone-agent/examples/settlement-007/r3-spc-batch-and-lip-trade.json` (`437141` bytes, SHA-256 `7e3c591198a2129f7ab61553abcf9dc34d2f08fc310c6ef0395b30575b533c12`).
  - `follow-me-drone-agent/fabrication/readiness.json` (`17884` bytes, SHA-256 `a2236f6a29098979b5ff26821ad4c0e4786116e09ecec57a19e41122d44460de`).
  - `follow-me-drone-agent/examples/settlement-005/spares-fab-coupling-v2.json` (`39723` bytes, SHA-256 `86b1d10caa1b3d91f9a72b886e94db34b03c4b8bec3fc3ad296bf32bd3f6a18e`).
  - `humanoid-robotics/examples/settlement-003/capability-roadmap.json` (`51697` bytes, SHA-256 `ab1434ba09064fe0dbc0df20cedf1034f9dba9afd232d2c0e269aa2d592ebae4`).
- **Emitted campaign energy & BOM rollup:** [`examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json`](../examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json) (`353870` bytes, SHA-256 `4b2221b61e673bebd2f29013f2be60845dbfebfa30656db1bb9b64c164360832`), conforming to `open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1` (`schema_version: 1.0.0`).
- **Emitter module & test suite:** [`src/open_construction_equipment/workshop_campaign_bom_v1.py`](../src/open_construction_equipment/workshop_campaign_bom_v1.py) and [`tests/test_workshop_campaign_bom_v1.py`](../tests/test_workshop_campaign_bom_v1.py).
- **Frozen Phase-2 contribution preserved byte-exact:** [`examples/settlement-007/operations-contribution.json`](../examples/settlement-007/operations-contribution.json) (`12745` bytes, SHA-256 `5bcb5791207367aaf151ea15a8ef72f1a685d26785a655018c4363a63f0821d9`) is completely untouched.

## Commands

Reproduce the committed artifact byte-for-byte from a source checkout and run offline self-checks:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment workshop-campaign-bom-v1 \
  --scenario examples/settlement-007/scenario.json \
  --task-assignments examples/settlement-007/hub/task-assignments.csv \
  --site-summary examples/settlement-007/hub/site-summary.csv \
  --counterfactual-cap-inc examples/settlement-007/hub/counterfactual-cap-inc.csv \
  --energy-thermal-overlay examples/settlement-007/hub/energy-thermal-overlay.csv \
  --out examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json

PYTHONPATH=src python3 -B -m open_construction_equipment.workshop_campaign_bom_v1 check
```

After wheel installation, `oce workshop-campaign-bom-v1` and `oce validate` (`workshopCampaignBomV1Checked: 1`) execute the same offline emitter and verification checks against installed package data under `share/open-construction-equipment`.

## 1. Hub Phase-3 Least-Displacement Invariant (`80.652354` h/wk)

`workshop_campaign_bom_v1.py` parses all `283` task-assignment rows, `9` site-summary rows, `40` counterfactual rows, and `10` energy-thermal-overlay rows directly from the vendored `examples/settlement-007/hub/` CSVs:

- **Stationary-first `fabrication_bay` invariant:** **`80.652354` h/wk** (`23.652354` h/wk `additive_fabrication` + `57` h/wk `machine_maintenance`) across all `9` sites and all `4` counterfactual scenarios under `prefer_non_humanoid_stationary_first`, with **`0` h/wk `fabrication_bay -> humanoid` displacement** and **`0` h/wk crew delta** vs legacy `standard` (saving `65 / 0 / 6 / 102` kWh/wk Pocket Pal charging across `baseline_r0` / `same_fleet` / `targeted_fleet_relief` / `full_fleet_relief`).
- **Life-support slot preservation:** `WO-LS-001` remains restored at its full `5.25` h/wk across all `6` enclosed sites following retirement of `open-perfusion-rig` (`0.82` h/wk `syringe_carriage`).

## 2. 13-Week (`P1–P2` + `W1..W11`) Cumulative Energy, Thermal Rejection & `+8%` Coupling Ledger

> Comparative alternative sites are evaluated individually per site and are never summed as concurrent multi-planet deployments.

For each site, weekly electricity (`kWh`) is derived from station-exact average power in `examples/settlement-002/fab-schedule.json` (and the `1.2 / 0.6` kW declared zero-g slots for `deep-space-ship`), first-law waste heat is conservatively bounded at `100%` of electricity (`kWh_th = kWh_e`), and enclosed pressurized habitats apply Hub's `+8%` thermal-rejection electrical coupling (`0.08 kWh_e/kWh_th`). Ambient-ventilated `earth-surface-rural-florida` applies `0%` chiller coupling (`22.865292` kWh activity / `41.132` kWh schedule-envelope `+8%` enclosed-bay reference reported transparently) and keeps `0` kWh inside the `15:00–19:00` storm window (`14:10` last slot end). Because both **pooled `BAY-FAB-01`** (`3–4` wk makespan) and **dedicated work-order slots** (`6–11` wk makespan) complete the exact same `CAP-INC` hours inside `W1..W11`, their 13-week cumulative electricity and coupled energy are **identically conserved** at every site (differing only in peak weekly load and ramp trajectory).

| Site ID | 13-Wk Workshop Hours (`h`) | 13-Wk Activity Elec / Waste Heat (`kWh` / `kWh_th`) | Applied `+8%` Thermal Coupling (`kWh`) | 13-Wk Activity Coupled Elec (`kWh`) | Peak Weekly Elec: Pooled / Dedicated (`kWh/wk`) | 13-Wk Schedule-Envelope Coupled (`kWh`) | Hub 13-Wk Coupled Bus Share (Activity / Envelope) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `deep-space-ship` | `74.1` | `53.82` | `4.3056` | `58.1256` | `4.14` / `4.14` | `206.388` | N/A (transit ledger) |
| `earth-subsurface` | `340.61187` | `351.446093` | `28.115687` | `379.56178` | `39.345` / `39.345` | `555.282` | `0.395538`% / `0.578655`% |
| `earth-surface-rural-florida` | `295.03552` | `285.816149` | `0` (`22.865292` ref) | `285.816149` | `39.345` / `31.785` | `514.15` | N/A (field microgrid) |
| `earth-underwater` | `113.2656` | `135.913893` | `10.873111` | `146.787004` | `27.428571` / `26.708571` | `481.572` | `0.244734`% / `0.802911`% |
| `mars-subsurface` | `120.394124` | `165.888292` | `13.271063` | `179.159355` | `30.563077` / `29.771077` | `691.8912` | `0.19225`% / `0.742445`% |
| `moon-subsurface` | `122.830051` | `172.622515` | `13.809801` | `186.432316` | `30.784286` / `29.992286` | `740.5398` | `0.200018`% / `0.794504`% |
| `orbital-station` | `94.585575` | `81.760992` | `6.540879` | `88.301871` | `20.571429` / `20.031429` | `361.179` | `0.288853`% / `1.18149`% |
| `satellite-platform` | `0` | `0` | `0` | `0` | `0` / `0` | `0` | `0`% / `0`% |
| `sky-island` | `190.24932` | `175.665502` | `14.05324` | `189.718742` | `23.725714` / `23.725714` | `385.2576` | `0.658242`% / `1.336678`% |

- **Bus-share bound:** Across all `6` enclosed habitats with Hub `settlement-002`/`settlement-006`/`settlement-007` bus closure ledgers, the full 13-week workshop + `CAP-INC` campaign represents **`0.19225%`–`0.658242%`** of coupled 91-day habitat bus demand (`0.578655%`–`1.336678%` at full schedule envelope).
- **Deep-space optional additive sensitivity:** If `deep-space-ship` additionally executed the `24` h onboard additive-eligible subset of `CAP-INC` (with `21` h `machining_welding` strictly pre-launch cargo only), incremental load is `28.8` kWh (`+2.304` kWh at `+8%` = `31.104` kWh coupled, raising 13-week coupled total from `58.1256` to `89.2296` kWh).

## 3. Honest 2-Tier BOM Boundary (Zero Invented Masses)

`honest_two_tier_bom` strictly separates quantified `R2` slicer estimates from unquantified `R0` concepts and sets `combined_tier1_plus_tier2_mass_kg: null` so Tier 1 and Tier 2 are never blended.

### Tier 1: Quantified `R2` `follow-me-drone-agent` CAD Parts (`r3_printed: false`, `measured: false`, `is_flight_part: false`)

Tied verbatim to `follow-me-drone-agent/fabrication/readiness.json` (`generic-fdm-220-0.4mm`, PrusaSlicer `2.7.2`), `spares-fab-coupling-v2.json` (`+20%` scrap/purge factor `waste_high = 1.2`, `1 kg` spools), and `examples/settlement-007/r3-spc-batch-and-lip-trade.json`:

| Part ID | Assumed Material | Per-Print Nominal (`g`) | Per-Print w/ `+20%` Scrap (`g`) | Cycle (`wk`) | 13-Wk Amortized Nominal (`g`/site) | 13-Wk Gross w/ `+20%` (`g`/site) | Catalog Discrepancy Flagged |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `flex_test_bars` | `PLA` | `7.47` | `8.964` | `12` | `14.3175` | `17.181` | `false` |
| `fit_gauge` | `PLA` | `4.68` | `5.616` | `12` | `8.97` | `10.764` | `false` |
| `thrust_stand` | `PETG` | `36.16` | `43.392` | `12` | `69.306667` | `83.168` | `true` (`80 g` PLA > solid STL) |
| `tag_enclosure` | `PLA` | `13.33` | `15.996` | `8` | `31.65875` | `37.9905` | `true` (`25 g` PLA > solid STL) |

- **Per atmospheric site (`earth-subsurface`, `earth-surface-rural-florida`, `sky-island`) baseline 13-week (`P1–P2` kit `61.64 g` nominal + `W1..W11` amortized `62.612917 g` nominal):**
  - **PLA:** `54.94625` g nominal + `10.98925` g scrap/purge = **`65.9355` g** gross (`0.065936` spools -> **`1`** `1 kg` spool stocked).
  - **PETG:** `69.306667` g nominal + `13.861333` g scrap/purge = **`83.168` g** gross (`0.083168` spools -> **`1`** `1 kg` spool stocked).
  - **Combined Tier-1 `R2` baseline:** **`124.252917` g** (`0.124253` kg) nominal / **`149.1035` g** (`0.149104` kg) gross -> **`2` spools (`1` PLA + `1` PETG)** per atmospheric site (`0` spools on the `6` non-atmospheric sites; duty-scaled gross: `149.1035` g Earth / `138.369857` g Florida / `111.53575` g Sky Island; 3-site comparative conservation sum: `447.3105` g envelope / `399.009107` g duty-scaled).
- **`settlement-007` `tag_enclosure` lip-thickness trade sensitivity (`2.375` print-equivalents/site over 13 weeks; `auto_applied: false`, `cad_file_modified: false`):**
  - `1.20 mm` baseline (`0.40 mm` width): `+0` g/print -> `65.9355` g PLA gross (`149.1035` g total, `1 + 1` spools).
  - `1.30 mm` min-clearing (`0.42 mm` width): `+0.041405` g/print -> `66.053504` g PLA gross (`149.221504` g total, `1 + 1` spools).
  - `1.35 mm` min-clearing (`0.45 mm` assumed profile): `+0.062014` g/print -> `66.11224` g PLA gross (`149.28024` g total, `1 + 1` spools).
  - `1.40 mm` upper trade bound: `+0.082562` g/print -> `66.170802` g PLA gross (`149.338802` g total, `1 + 1` spools).
- **Unmodeled `R0` drone catalog placeholders strictly excluded from Tier 1:** `frame_printed_petg`, `guard_printed_set`, and `cam_mount_printed` lack CAD/STL/slicer models (`included_in_tier1_quantified_r2_totals: false`). Even as a bounding check at their catalog placeholder masses over `W1..W11` (`+20%` scrap: `99` g PLA + `346.5` g PETG), per-site totals (`164.9355` g PLA, `429.668` g PETG) still remain well under `1000` g (`1` spool each).

### Tier 2: Unprinted `R0` `CAP-INC` Concept Parts (`part_mass_kg: null`, Zero Invented Masses)

All `10` active concept parts across `CAP-INC-01` (`3` parts, `14` h/site), `CAP-INC-03` (`2` parts, `10` h/site), `CAP-INC-02` (`3` parts, `14` h/site, enclosed only), and `CAP-INC-05` (`2` parts, `7` h/site) — totaling `45` h/enclosed site, `31` h rural Florida, `301` h 7-site roadmap (`+45` h optional `deep-space-ship` = `346` h; retired `CAP-INC-04` and `CAP-INC-06` excluded) — lack CAD meshes and slicer estimates. Every Tier-2 entry explicitly records:

- `readiness: "R0"`
- `part_mass_kg: null` (`part_mass_g: null`, `scrap_allowance_kg: null`, `spool_count: null`)
- `mass_status: "unquantified_r0_concept_only"`
- `print_authorized: false`
- `sterile_fluid_path: false`
- `fabrication_release: false`

No mass or spool count is invented for any Tier-2 part, and `tier_2_total_mass_kg` and `combined_tier1_plus_tier2_mass_kg` remain strictly `null`.

## Standing gates, packaging, and untouched baselines

- `BG-001`–`BG-015` remain **UNRESOLVED**; any resolved gate fails the emitter closed.
- Lifecycle gates **`G0`–`G7`** remain **`not_met`** (`physical_fabrication_completed: false`, `fabricationRelease: false`, `physical_operation_authorized: false`, `physicalValidationPerformed: false`).
- `CERN-OHL-S-2.0` `.scad` files remain strictly excluded from `pyproject.toml` `data-files` and `src/` (`0` `.scad` entries).
- Frozen Phase-2 [`examples/settlement-007/operations-contribution.json`](../examples/settlement-007/operations-contribution.json) (`5bcb5791207367aaf151ea15a8ef72f1a685d26785a655018c4363a63f0821d9`), `examples/settlement-007/scenario.json`, `src/open_construction_equipment/settlement_007_contract.py`, and all `settlement-001..006` artifacts remain completely untouched.
