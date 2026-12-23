<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-015A — Structural Fire Resistance (EN 1993-1-2 / ISO 834 & EV vs. ICE Car Fire), 20-Year Road-Salt Corrosion & Cradle-to-Gate Embodied Carbon

**Status:** `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` / `UNREVIEWED` (`physicalValidationPerformed: false`, `fabricationRelease: false`, `fireCorrosionCarbonDesignStatus: "TBD"`).
**Scope:** Personal hobby and learning AI-assisted structural-fire, atmospheric-corrosion, and A1–A3 material-inventory screening for **OCE-MPG-01** (`DI-MPG-CAP-001`, `DI-MPG-ENV-D001`, `DI-MPG-ENV-H001`, `DI-MPG-ENV-L001`, `DI-MPG-PAY-001`, `DI-MPG-STR-001`, `HZ-MPG-004`, `HZ-MPG-008`, `IF-MPG-MEC-001`, `LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `SR-MPG-008`, `SR-MPG-009`). This note is **not** a UL/ASTM E119 furnace rating, fire-marshal permit submittal, atmospheric coupon test, verified Environmental Product Declaration (EPD), or fabrication release.

---

## 1. Pillar 1 — EN 1993-1-2 Steel Fire-Heating RK4 ODE & Collapse Screening

`src/open_construction_equipment/mpg_fire_corrosion_carbon.py` couples live `AN-MPG-001A` section geometry and fire-limit demands (`FY = 317 MPa`, `E = 200 GPa`, `rho = 7,850 kg/m^3`) to the EN 1993-1-2 Section 3.4.1.2 piecewise specific heat $c_a(\theta_a)$ (including the `735 C` pearlite-austenite peak), Table 3.1 strength/modulus reduction factors ($k_{y,\theta}, k_{E,\theta}$), and Section 4.2.5 bare/protected heating ODE integrated with RK4 (`dt = 5.0 s`, `0..90 min`):

- **Exact Convective-Limit Analytical Cross-Check:** Pure-convective bare `HSS 180x9.5` ($A_m/V = 111.13\text{ m}^{-1}$, $\theta_g = 800\text{ C}$, $c_a = 600\text{ J/kgK}$, `1,800 s`) yields exact closed-form `530.2329 C` vs. RK4 `530.2329 C` (**`maxAbsoluteError_K < 1e-8 K`**).

| Structural Member | $A_m/V$ ($\text{m}^{-1}$) | $\mu_0$ | $\theta_{cr}$ (C) | Fire Scenario | Bare Collapse / `550 C` (min) | `1.5 mm` Intum. Collapse / `550 C` (min) | `25 mm` Board Peak Temp (C) / `R60` |
|---|---:|---:|---:|---|---|---|---|
| `PALLET_DECK_STRINGER` (`6 mm`) | `166.67` | `0.3083` | `667.4` | `ISO_834_STANDARD` | **`15.33`** / `10.93` (FAIL R30) | `23.85` / `15.79` (FAIL R30) | `478.6` (**PASS R60+**) |
| `PALLET_DECK_STRINGER` (`6 mm`) | `166.67` | `0.3083` | `667.4` | `ICE_CAR_LOCALIZED_4p5MW` | **`24.64`** / `22.44` (FAIL R30) | `31.84` / `25.57` (PASS R30) | `238.5` (**PASS R60+**) |
| `PALLET_DECK_STRINGER` (`6 mm`) | `166.67` | `0.3083` | `667.4` | `EV_THERMAL_RUNAWAY_8p0MW` | **`7.44`** / `6.30` (FAIL R30) | `13.46` / `10.09` (FAIL R30) | `378.2` (**PASS R60+**) |
| `COLUMN_4L_HSS220` (`K=2.0`) | `83.56` | `0.1322` | `698.8` | `ISO_834_STANDARD` | **`24.72`** / `17.07` (FAIL R30) | `40.76` / `25.02` (PASS R30) | `332.2` (**PASS R60+**) |
| `COLUMN_4L_HSS220` (`K=2.0`) | `83.56` | `0.1322` | `698.8` | `EV_THERMAL_RUNAWAY_8p0MW` | **`11.36`** / `9.04` (FAIL R30) | `37.04` / `16.59` (PASS R30) | `269.6` (**PASS R60+**) |
| `COLUMN_2L_HSS180` (`K=2.0`) | `111.13` | `0.0290` | `1071.3` | `ISO_834_STANDARD` | `None` / **`14.49`** (FAIL `550 C` R30) | `None` / `20.59` | `390.9` (**PASS `550 C` R60+**) |

**Key Fire Engineering Findings:**
1. **Elevated pallet stringers are the first-collapse bottleneck:** Carrying a `2,200 kg` upper vehicle directly above a burning ground car (`97.72 MPa` bending stress, $\mu_0 = 0.3083$, $\theta_{cr} = 667.4\text{ C}$), unprotected `6 mm` steel stringers collapse in **`7.44 min`** under an `8.0 MW` EV jet-flame spike (**`3.3x` faster** than a `4.5 MW` ICE fire at `24.64 min`) and **`15.33 min`** under ISO 834 — triggering upper-to-lower stacked vehicle pancake collapse unless protected or paired with active suppression.
2. **Unprotected `4L` columns fail `R30`:** Bare `HSS 220x12.7` columns reach elevated-temperature AISC E3 buckling collapse (`698.8 C`) in **`11.36 min`** (EV) and **`24.72 min`** (ISO 834). Adding `1.5 mm` intumescent coating achieves `R30` (`40.76 min` ISO / `37.04 min` EV), while `25 mm` calcium-silicate board holds all governing members well below `550 C` through `90 min` (`R60+` PASS).

---

## 2. Pillar 2 — 20-Year ISO 9223 Atmospheric & De-Icing Road-Salt Corrosion (`SR-MPG-009`)

Applying ISO 9223 Table 2 upper-bound carbon-steel/zinc rates, ISO 9224 time exponent `0.523`, and a `2.0x` baseplate/tray brine splash-zone multiplier over a `20-year` service horizon:

| ISO 9223 Class | Bare Gen. 20-yr Loss (mm) | Bare `2x` Splash Loss (mm) | `2L` `HSS 180x9.5` Wall / Cap. Loss | `4L` `HSS 220x12.7` Wall / Cap. Loss | `240 um` Epoxy Repaints (20 yr) | `85 um` HDG Zinc Life (yr) | Duplex HDG + Epoxy Needed? |
|---|---:|---:|---|---|---:|---:|---|
| `C2` (Dry Indoor/Rural) | `0.120` | `0.240` | `2.52%` / `2.74%` | `1.89%` / `2.16%` | `0` | `121.43` | No |
| `C3` (Urban) | `0.240` | `0.479` | `5.04%` / `5.46%` | `3.77%` / `4.30%` | `1` | `40.48` | No |
| `C4` (Road-Salt Splash) | `0.383` | `0.767` | `8.07%` / `8.72%` | `6.04%` / `6.87%` | `1` | **`20.24`** | No (borderline) |
| `C5` (Coastal / Heavy Brine) | `0.958` | **`1.916`** | **`20.17%`** / `21.58%` | **`15.09%`** / `16.96%` | `2` | **`10.12`** | **YES (`< 20 yr`)** |

- Bare `HSS 180x9.5` loses **`20.17%`** of wall thickness (`21.58%` AISC E3 capacity) in 20 years under `C5` winter salt brine splash; `85 um` ISO 1461 HDG survives `20+ yr` in `C2..C4` (`20.24 yr` in `C4`), whereas **`C5` exhausts `85 um` zinc in `10.12 yr`**, requiring duplex HDG + epoxy or thicker zinc plus scheduled washdown and sealed HSS column end-caps.

---

## 3. Pillar 3 — Cradle-to-Gate A1–A3 Material Mass & Embodied Carbon (Zero Commercial Pricing)

Coupling live `AN-MPG-013A` C-box structural steel (`6,131.7 kg` `2L`, `12,611.4 kg` `4L`), wheel-tray pallets (`1,900` / `2,660 kg`), mechanical drives, `55 L` oil, UHMWPE rails, and `AN-MPG-009A` `200 mm` reinforced concrete slabs (`9.82` / `6.96 m^3`) with generic ICE v3 A1–A3 screening factors (`EAF = 0.68`, `BOF = 2.32 kg CO2e/kg`, `C28/35 = 324 kg CO2e/m^3`):

| Configuration | Total Steel (kg) | Slab (`200 mm`) | Footprint / Stall (`m^2`) | Land Gain vs. Surface | EAF `kg CO2e / stall` | BOF `kg CO2e / stall` | EAF vs. RC Deck (`9,500`) | BOF vs. RC Deck (`9,500`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `OCE-MPG-01 2L x 3B C-Box` (`5` stalls) | `8,771.7` | `9.82 m^3` | `9.82` | `2.85x` | **`2,008.2`** | `4,885.3` | **`-78.86%`** | `-48.58%` |
| `OCE-MPG-01 4L x 2B C-Box` (`7` stalls) | `16,331.4` | `6.96 m^3` | **`4.97`** | **`5.63x`** | **`2,009.6`** | `5,835.9` | **`-78.85%`** | `-38.57%` |
| `Conventional RC Parking Deck` (benchmark) | — | — | `28.00` | `1.00x` | `9,500.0` | `9,500.0` | `0.00%` | `0.00%` |
| `Conventional Surface Asphalt` (benchmark) | — | — | `28.00` | `1.00x` | `980.0` | `980.0` | `-89.68%` | `-89.68%` |

- **Key Material Trade-Off:** Both `2L` and `4L` built with EAF recycled steel achieve **`~78.9%` lower cradle-to-gate carbon per stall** than a conventional multi-story reinforced-concrete parking deck (`~2,009` vs. `9,500 kg CO2e/stall`) while cutting land footprint **`2.85x` (`2L`) to `5.63x` (`4L`)** vs. surface lots. However, conventional surface asphalt remains `~2.05x` lower in upfront material carbon (`980 kg CO2e/stall`), and BOF primary steel nearly triples `4L` steel carbon (`2,010 -> 5,836 kg CO2e/stall`), making EAF recycled sourcing high-leverage.

---

## 4. Reproduction & Explicit Exclusions

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-fire-corrosion-carbon \
  --output-dir builds/analysis/mpg-fire-corrosion-carbon --json
```

Generates `result.json` (validated against `schemas/mpg-fire-corrosion-carbon-result.schema.json`) and pure-ASCII CSP-safe `DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg`.

**Exclusions:** Excludes UL 263 / ASTM E119 furnace listings, sprinkler/deluge CFD, 3D thermal-bowing fire FEA, toxic battery-fire smoke dispersion, site ISO 9223 coupon surveys, galvanic bolt testing, ISO 14040/14044 supplier EPDs, operational energy (`B6`), end-of-life (`C1–D`), commercial pricing, and release authority.
