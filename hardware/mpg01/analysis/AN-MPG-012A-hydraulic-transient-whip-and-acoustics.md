<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-012A — Hydraulic Water-Hammer Transients, Entrained-Air Stiffness, Hose-Burst Whip/Injection & Acoustic Enclosure Screening

**Status:** `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` / `UNREVIEWED` (`physicalValidationPerformed: false`, `fabricationRelease: false`, `hydraulicsAndAcousticsDesignStatus: "TBD"`).
**Scope:** Personal hobby and learning AI-assisted engineering analysis for **OCE-MPG-01** (`IF-MPG-HYD-001`, `HZ-MPG-001`, `HZ-MPG-005`, `HZ-MPG-006`, `HZ-MPG-010`, `SR-MPG-001`, `SR-MPG-010`, `SR-MPG-011`, `LC-MPG-003`, `LC-MPG-004`, `LC-MPG-007`). This note is **not** a pressure-vessel qualification, hydraulic circuit release, hose manufacturer datasheet, OSHA noise survey, or municipal acoustic permit.

---

## 1. Coupled Inputs from `AN-MPG-001A` and `AN-MPG-003A`

All baseline pressures, flows, volumes, and heat loads are derived live from `examples/analysis/synthetic-mpg001.json` via `calculate_mpg_mechanics()` and `calculate_mpg_detail()`:

- **Lifted mass & 2:1 reeving:** `m = 2,580 kg` (`2,200 kg` vehicle + `380 kg` pallet), twin `100/55 mm` cylinders (`A_cyl = 78.54 cm^2`, `stroke = 1.025 m`), eccentric reflected inertia per cylinder `m_eq = 4 * (0.5 * 1.15 * 2,580) = 5,934 kg`.
- **Flow & lines:** Single-bay lift flow `40.06 L/min` (`20.03 L/min` per branch), `DN19` header (`v = 2.355 m/s`, `L = 4.5 m`), `DN16` SAE 100R2AT branch (`v = 1.660 m/s`, `L = 6.5 m`).
- **Circuit pressures:** `4.151 MPa` symmetric, `4.774 MPa` eccentric (`1.15x`), `5.970 MPa` primary relief, `6.210 MPa` port CBV cracking, `25.0 MPa` hose working / `100.0 MPa` burst (`4.0x`).
- **Containment & HPU heat:** `55.0 L` tank, `60.5 L` (`110%`) secondary drip pan, `10 kW` HPU motor (`~1,410 W` shroud thermal load combining `12%` motor loss + `210.14 W` continuous oil heat).

---

## 2. Pillar 1 — Effective Bulk Modulus, Joukowsky Surge & RK4 Closure Transients

Series fluid-structure bulk modulus combines mineral oil ($K_{\text{oil}} = 1.60\text{ GPa}$), 2-wire braided hose compliance ($K_{\text{hose}} = 0.65\text{ GPa}$), steel cylinder barrel compliance ($K_{\text{cyl}} = 18.0\text{ GPa}$), and polytropically compressed entrained air ($\gamma = 1.4$, $\alpha(P) = \alpha_0 (P_{\text{atm}}/P)^{1/\gamma}$):

$$\frac{1}{K_{\text{eff}}(P, \alpha_0)} = \frac{1 - \alpha(P)}{K_{\text{oil}}} + \frac{\alpha(P)}{\gamma P} + \frac{f_{\text{hose}}}{K_{\text{hose}}} + \frac{1 - f_{\text{hose}}}{K_{\text{cyl}}}$$

| Free Air $\alpha_0$ (1 atm) | Local Air @ `4.77 MPa` | $K_{\text{eff}}$ (MPa) | Hose Wave $c$ (m/s) | Branch $\Delta P_J$ (MPa) | Bounce $f_{\text{hyd}}$ (Hz) | Oil Sag (mm) |
|---:|---:|---:|---:|---:|---:|---:|
| `0.0%` | `0.000%` | `957.8` | `728.9` | `1.053` | `7.38` | `4.57` |
| `2.0%` | `0.128%` | `810.3` | `698.8` | `1.009` | `6.78` | `5.40` |
| `5.0%` | `0.319%` | `658.2` | `660.0` | `0.953` | `6.11` | `6.65` |
| `10.0%` | `0.638%` | `501.3` | `607.5` | `0.877` | `5.34` | `8.73` |

- **Rapid vs. slow closure (`Tr = 17.84 ms`):**
  - `ESTOP_SLAM_SHUT_15MS_AIR_0PCT` (`t_close = 15 ms < Tr`): peaks at **`6.437 MPa`** (`t = 34.0 ms`, cracks `5.97 MPa` relief valve, `0.316 g` pallet decel, `2.28 mm` overshoot, `3.88x` below `25.0 MPa` hose rating, `0` rebound cavitation).
  - `ESTOP_SLAM_SHUT_15MS_AIR_10PCT`: unbled `10%` free air cuts $K_{\text{eff}}$ by **`47.66%`**, softens the column, and increases stopping overshoot (`2.28 -> 2.90 mm`) and settling delay (`34.0 -> 43.2 ms`), reinforcing `PR-MPG-004` bleeding before lifting vehicles.
  - `SOFT_CLOSE_150MS_AIR_0PCT` (`t_close = 150 ms = 8.4 Tr`): peaks at **`5.352 MPa`** (**`65.24%` pressure-surge reduction**, relief stays closed, gentle `0.133 g` decel).
  - `HOSE_BURST_CBV_CHECK_25MS`: port-CBV check closure peaks at **`6.279 MPa`** (`3.98x` below `25.0 MPa` rating).

---

## 3. Pillar 2 — Hose-Burst Whip Thrust, Skin-Injection Hazard & LOTO Blowdown

Evaluating pinhole (`1.0 mm`, $C_d = 0.65$) and full-bore `DN16` separation ($C_d = 0.80$, $F_{\text{whip}} = 2 C_d A P$) against the OSHA/ISO 4413 **`0.69 MPa` (`100 psi`)** skin-penetration threshold and a `4.8 mm` 7×19 stainless whip-check tether (`MBL = 15.6 kN`, dynamic factor `2.5x`):

| Circuit State | Pressure (MPa) | Skin-Inj. Ratio | 1 mm Jet (m/s) | DN16 Whip Thrust (N) | Tether Dyn. SF |
|---|---:|---:|---:|---:|---:|
| `SYMMETRIC_OPERATING` | `4.151` | `6.02x` | `63.5` | `1,335` | `4.67x` |
| `ECCENTRIC_OPERATING` | `4.774` | `6.92x` | `68.1` | `1,536` | `4.06x` |
| `PRIMARY_RELIEF_CRACK` | `5.970` | `8.65x` | `76.2` | `1,921` | `3.25x` |
| `CBV_LOCKED_HOLD` | `6.210` | `9.00x` | `77.7` | `1,998` | `3.12x` |

- **Mandatory barriers (`HZ-MPG-006`, `SR-MPG-010`, `SR-MPG-011`):** Every live circuit state exceeds the human fluid-injection threshold (`6.0x–9.0x`), requiring MSHA-rated ISO 3457 burst sleeving, positive whip-check tethers at every high-pressure hose end, and verified `0.0 MPa` manual bleed (`63.1 mL` / `240.4 J` trapped elastic energy at `6.21 MPa`) before breaking fittings. Pre-isolation fault spill (`1.66 L`) occupies `2.75%` of the `60.5 L` 110% drip pan.

---

## 4. Pillar 3 — ISO 3744 / ISO 9613-2 Octave Acoustics & Shroud Ventilation

Using 8 octave bands (`63 Hz .. 8 kHz`), IEC 61672 A-weighting, and ISO 9613-2 hemispherical free-field propagation over hard ground ($L_p(r) = L_W - 20\log_{10}(r) - 8 - \alpha_{\text{atm}}(f) r$):

| Configuration | HPU $L_{WA}$ (dBA) | IL vs. Open | `1.0 m` (dBA) | `7.5 m` (dBA) | `15.0 m` (dBA) | Night `50 dBA` @ `15 m` |
|---|---:|---:|---:|---:|---:|---|
| `OPEN_RIGID_MOUNT` (`+6 dB` frame coupling) | `87.82` | `0.0` | `79.81` | `62.27` (FAIL day) | `56.20` | **FAIL** |
| `ISOLATORS_PLUS_50MM_HPU_SHROUD` (Wave 19 pads) | `70.74` | `-17.08` | `62.74` | `45.21` | `39.16` | **PASS** |
| `FULL_LOUVERED_ACOUSTIC_CANOPY` | `67.13` | `-20.69` | `59.12` | `41.59` | `35.54` | **PASS** |

- **Thermal ventilation constraint:** Dissipating `1,410 W` inside a `50 mm` acoustic HPU shroud at `45 C` ambient with `<= 5 K` air rise requires `0.252 m^3/s` airflow (`>= 0.1682 m^2` louver free area at `1.5 m/s` low-noise face velocity; `0.22 m^2` provided in the baffled shroud passes).
- Sequential bay interlocking (`AN-MPG-003A`) prevents simultaneous `10 kW` HPU and `2.2 kW` shuttle operation (`76.5 dBA` shuttle $L_{WA}$); impulsive `LC-MPG-007` pawl engagement click registers `~84 dBA` fast / `~86 dBC` peak at `1 m`.

---

## 5. Reproduction & Explicit Exclusions

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-hydraulics-acoustics \
  --output-dir builds/analysis/mpg-hydraulics-acoustics --json
```

Generates `result.json` (validated against `schemas/mpg-hydraulics-acoustics-result.schema.json`) and pure-ASCII CSP-safe `DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg`.

**Exclusions:** 1D lumped cylinder + pipe Joukowsky superposition excludes distributed Method-of-Characteristics network reflections and valve-spool CFD cavitation; steady orifice whip-thrust excludes nonlinear flexible-hose whip dynamics FEA; free-field hemispherical ISO 9613-2 acoustics excludes indoor parking-structure reverberation modes and certified ISO 3744 testing.
