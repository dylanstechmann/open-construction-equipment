<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-016A — Vehicle Entry Ergonomics, Ackermann 90-Degree Swept-Path Aisle, 180 mm Entry-Ramp Breakover & Pedal-Error Curb Impact

**CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`, `physicalValidationPerformed: false`, `fabricationRelease: false`, `vehicleErgonomicsDesignStatus: "TBD"`).** This AI-assisted hobby and engineering research note documents deterministic vehicle-garage physical interface screens for **OCE-MPG-01** synchronized with committed `hardware/mpg01/cad/parameters.scad`, `AN-MPG-001A`, `AN-MPG-007A`, `AN-MPG-013A`, and `AN-MPG-015A`. Nothing here constitutes OEM vehicle clearance approval, ADA/building-code egress certification, ASTM F2656 / EN 1991-1-7 crash-barrier listing, or a build release.

## Reproducibility

```bash
oce mpg-vehicle-ergonomics --output-dir builds/analysis/mpg-vehicle-ergonomics --json
```

Outputs pure-ASCII `result.json` (validated against strict Draft 2020-12 `schemas/mpg-vehicle-ergonomics-result.schema.json`) and CSP-safe 3-panel SVG `DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg`.

## 1. Portal Mirror Clearance & Bay 0 C-Box Door-Egress Audit (`DI-MPG-ENV-L001`, `IF-MPG-MEC-002`)

Committed `parameters.scad` places columns on `2,600 mm` bay centers (`180 mm` HSS on `2L`, `220 mm` HSS + `25 mm/face` calcium-silicate fire board on `4L`), the front-left `140 mm` 2:1 hydraulic cylinder at `cyl_x = bay_center - 1,120 mm` (inner barrel face at `-1,050 mm`), and Wave 22 outer C-box `HSS 80` side-wall X-bracing at `-1,260 mm` on Bay 0 (`+1,260 mm` on Bay 2).

| Portal Configuration | Clear Width (mm) | Center Offset (mm) | Compact Hatch (`1.80 / 2.04 m`) Left Unfolded / Bay 0 Fwd Door | Low-Floor EV (`1.88 / 2.11 m`) Left Unfolded / Bay 0 Fwd Door | EV Crossover (`1.92 / 2.15 m`) Left Unfolded / Bay 0 Fwd Door | Max SUV (`2.05 / 2.24 m`) Left Unfolded / Bay 0 Fwd / Rev Door |
|---|---|---|---|---|---|---|
| `BASELINE_2600_BARE_2L_FRONT_CYL` | `2,260.0` | `+80.0` | `+30.0 mm` / `360 mm` (`20.7 deg`) | **`-5.0 mm`** / `320 mm` (`17.2 deg`) | **`-25.0 mm`** / `300 mm` (`16.4 deg`) | **`-70.0 mm`** / **`235 mm`** (`12.1 deg`) / `550 mm` (`29.4 deg`) |
| `FIRECLAD_2600_4L_FRONT_CYL` | `2,215.0` | `+57.5` | `+30.0 mm` / `360 mm` (`20.7 deg`) | **`-5.0 mm`** / `320 mm` (`17.2 deg`) | **`-25.0 mm`** / `300 mm` (`16.4 deg`) | **`-70.0 mm`** / **`235 mm`** (`12.1 deg`) / `550 mm` (`29.4 deg`) |
| `MITIGATED_2800_REAR_CYL_FIRECLAD` | `2,530.0` | `0.0` | `+245.0 mm` / `460 mm` (`26.8 deg`) | `+210.0 mm` / `420 mm` (`22.9 deg`) | `+190.0 mm` / `400 mm` (`22.2 deg`) | `+145.0 mm` / `335 mm` (`17.4 deg`) / `750 mm` (`42.0 deg`) |

**Key findings:**
- **Front-left cylinder mirror pinch:** `3/4` archetypes collide with the `-1,050 mm` front-left cylinder barrel when mirrors are unfolded (`-5.0` to `-70.0 mm`), and even power-folded mirrors on the `2.05 m` SUV leave only `+25.0 mm` (`< +/-50 mm` driver alignment tolerance). Relocating the cylinder to the rear column and widening pitch to `2,800 mm` clears all `4/4` vehicles with unfolded mirrors (`>= +145.0 mm` per side).
- **Bay 0 Wave 22 C-box door trap:** Driving forward into Bay 0 places the LHD driver door directly against the outer C-box side-wall X-bracing, yielding **`235–360 mm` (`12.1–20.7 deg`)** across all four vehicles (`< 500 mm` minimum human squeeze gap). Reversing into Bay 0 shifts the driver door to the Bay 0 / Bay 1 interior aisle (`550–800 mm`, `29.4–51.7 deg`).
- **Curb step-down:** Door sills (`215–310 mm`) clear the `90 mm` pallet side curb vertically (`+125` to `+220 mm`), but stepping from the `90 mm` curb atop the `180 mm` pallet deck down to the concrete slab creates a `270 mm` pedestrian trip hazard unless recessed in a `180 mm` slab pit.

## 2. 180 mm Entry-Ramp Approach, EV HV Battery Breakover & Roof-Pitch Clearance (`DI-MPG-ENV-H001`, `IF-MPG-MEC-003`)

Ground shuttle pallets sit at $H_d = 60 + 120 = 180\text{ mm}$ below the `2,110 mm` upper pallet lip (`1,930 mm` static headroom). For a straight ramp of length $L_r$ and slope $m = H_d / L_r$, closed-form rigid-chassis front-overhang and mid-wheelbase crest breakover clearances are:

$$c_{\text{front}} = h_{\text{front}} - \min(H_d,\; m L_{fo}), \qquad c_{\text{under}} = \begin{cases} h_{gc} - \dfrac{H_d L_{wb}}{4 L_r}, & L_r \ge L_{wb}/2 \\[6pt] h_{gc} - H_d\!\left(1 - \dfrac{L_r}{L_{wb}}\right), & L_r < L_{wb}/2 \end{cases}$$

Cross-checking against `1 mm` longitudinal stepping verifies exact analytical parity (`max error = 2.78e-17 m < 1e-9 m`).

| Ramp Geometry | Grade / Slope | Compact Hatch Front / Underbody (mm) | Low-Floor EV Sedan (`135 mm` GC) Front / Underbody (mm) | EV Crossover Front / Underbody (mm) | Max SUV (`1,850 mm` H) Front / Underbody / Roof (mm) | All Pass? |
|---|---|---|---|---|---|---|
| `STUB_RAMP_0p60M` (`0.60 m`) | `30.0%` (`16.70 deg`) | **`-15.0`** / `+5.8` | **`-30.0`** / **`-7.5` (HV BATT RISK)** | `+5.0` / `+22.4` | `+40.0` / `+56.6` / `+61.7` | **FAIL** |
| `SHORT_RAMP_1p00M` (`1.00 m`) | `18.0%` (`10.20 deg`) | `+12.0` / `+32.9` | **`-8.4`** / `+17.5` | `+23.0` / `+47.3` | `+49.0` / `+81.0` / `+61.7` | **FAIL** |
| `STANDARD_RAMP_1p50M` (`1.50 m`) | `12.0%` (`6.84 deg`) | `+63.0` / `+65.5` | `+44.4` / `+48.6` | `+77.0` / `+78.3` | `+106.0` / `+111.5` / `+61.7` | **PASS** |
| `DUAL_TRANSITION_RAMP_2p00M` (`2.00 m`) | `6%->12%->6%` | `+72.6` / `+79.8` | `+53.6` / `+63.1` | `+86.3` / `+92.9` | `+115.7` / `+126.3` / `+61.7` | **PASS** |
| `RECESSED_SLAB_PIT_180MM` (`0.00 m`) | `0.0%` (`0.00 deg`) | `+165.0` / `+145.0` | `+150.0` / `+135.0` | `+185.0` / `+165.0` | `+220.0` / `+200.0` / `+80.0` | **PASS** |

A `0.60 m` stub ramp punctures/scrapes the low-floor EV HV battery pack (`-7.5 mm`, directly creating the thermal-runaway initiation risk analyzed in `AN-MPG-015A`). At least a `1.50 m` (`12%`) straight ramp or `2.00 m` dual-transition ramp is mandatory when surface-mounted; a `180 mm` recessed slab pit eliminates ramp scraping and the curb step-down entirely.

## 3. Ackermann 90-Degree Forward vs. Reverse-In Swept-Path Driveway Aisle (`DI-MPG-ENV-L001`, `HZ-MPG-002`)

Exact 4-corner non-holonomic polygon sweeps (`50 mm` steel-jamb margin, `300 mm` opposite-wall buffer, `180`-angle fine optimization; circular-radius analytical parity `max error = 1.78e-15 m < 1e-6 m`):

| Portal | Compact Hatch Fwd / Rev (m) | Low-Floor EV Fwd / Rev (m) | EV Crossover Fwd / Rev (m) | Max SUV Fwd / Rev (m) | Max SUV Reverse Savings |
|---|---|---|---|---|---|
| `BASELINE_2600_BARE_2L_FRONT_CYL` (`2,260 mm`) | `7.39` / `4.54` | `8.28` / `5.21` | `8.57` / `5.49` | `8.89` / **`6.28`** | **`-2.62 m` (`-29.4%`)** |
| `FIRECLAD_2600_4L_FRONT_CYL` (`2,215 mm`) | `7.46` / `4.63` | `8.32` / `5.33` | `8.61` / `5.62` | `8.98` / **`7.07`** | `-1.90 m` (`-21.2%`) |
| `MITIGATED_2800_REAR_CYL_FIRECLAD` (`2,530 mm`) | `6.96` / `4.16` | `7.85` / `4.70` | `8.16` / `4.90` | `8.54` / **`5.28`** | **`-3.26 m` (`-38.2%`)** |

Forward single-turn 90-degree entry into a steel-columned `2,260 mm` portal fails a standard `6.5 m` urban driveway for every vehicle (`7.39–8.89 m`). Reversing in cuts required aisle width by **`2.62–3.08 m` (`29–39%`)**, fitting all four vehicles in `<= 6.5 m` on bare `2L` (`4.54–6.28 m`), while `4L` fire cladding tightens the portal `45 mm` and pushes `MAX_ENVELOPE_SUV` to `7.07 m` unless pitch widens to `2,800 mm` with rear-relocated cylinders (`5.28 m`).

## 4. Low-Speed Pedal-Error `90 mm` Wheel-Chock Climb & Rear Structural Bumper (`HZ-MPG-008`, `SR-MPG-005`)

Synchronized with `AN-MPG-007A` (`h_chock = 90 mm`, `2x M12 Class 8.8` AISC J3-2 threads-included shear = `60.70 kN/stop`, `121.39 kN` front axle pair, front axle share `0.52`, tire stiffness `440 kN/m` pair):

$$v_{\text{climb}} = \frac{\sqrt{2 g f_{\text{front}} h_{\text{chock}}}}{1 - h_{\text{chock}} / R_{\text{tire}}}, \qquad v_{\text{res}} = \sqrt{\max\!\left(0,\; (v\cos\beta)^2 - 2 g f_{\text{front}} h_{\text{chock}}\right)}$$

| Vehicle (`M`, `R_tire`) | `90 mm` Climb Onset `v_climb` | `0.8 m/s` Creep Force / M12 SF | `1.2 m/s` Bump Force / M12 SF | `2.5 m/s` Tap Residual Speed / Energy | `4.0 m/s` Pedal Error Residual Speed / Energy / `80 mm` Bumper Peak |
|---|---|---|---|---|---|
| `COMPACT_HATCH` (`1,450 kg`, `315 mm`) | `1.34 m/s` (`4.83 km/h`) | `20.2 kN` / `6.01` | `30.3 kN` / `4.00` | `1.51 m/s` / `1.65 kJ` | `2.69 m/s` / `5.25 kJ` / `101.0 kN` (`7.1 g`) |
| `LOW_FLOOR_EV_SEDAN` (`1,920 kg`, `335 mm`) | `1.31 m/s` (`4.72 km/h`) | `23.3 kN` / `5.22` | `34.9 kN` / `3.48` | `1.56 m/s` / `2.33 kJ` | `2.76 m/s` / `7.33 kJ` / `141.0 kN` (`7.5 g`) |
| `MIDSIZE_EV_CROSSOVER` (`2,100 kg`, `355 mm`) | `1.28 m/s` (`4.62 km/h`) | `24.3 kN` / `4.99` | `36.5 kN` / `3.33` | `1.60 m/s` / `2.69 kJ` | `2.83 m/s` / `8.40 kJ` / `161.5 kN` (`7.8 g`) |
| `MAX_ENVELOPE_SUV` (`2,200 kg`, `380 mm`) | **`1.26 m/s` (`4.52 km/h`)** | `24.9 kN` / `4.88` | `37.3 kN` / **`3.25`** | `1.65 m/s` / `2.99 kJ` | `2.90 m/s` / **`9.24 kJ`** / `177.7 kN` (`8.2 g`) |

Sub-climb parking bumps (`<= 1.2 m/s`) remain comfortably within `4x M12` anchor shear (`SF >= 3.25`), yet driver pedal misapplication above `4.5–4.8 km/h` climbs right over a `90 mm` tire chock (`9.24 kJ` residual energy at `14.4 km/h`), proving the `90 mm` chock is a tactile positioning cue + parked retention stop (`AN-MPG-007A`) rather than a crash barrier and motivating an independent bolted elastomer rear structural bumper (`SR-MPG-005`) shielding the rear columns and rear hydraulic cylinders.

**Exclusions:** Excludes OEM vehicle trim data, dynamic suspension jounce/squat under braking, ADA/ANSI A117.1 stall certification, building-code egress approval, municipal driveway permitting, multi-point driver behavior models, wet/icy ramp slip testing, ASTM F2656 / EN 1991-1-7 crash-barrier testing, and any fabrication or operational release.
