<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-010A: 3D Erection & Thermal Tolerance Stack-Up, All-Season Climate Envelope (-20 to +45 C), and Rated Under-Pallet Service Props & Crane Rigging (OCE-MPG-01)

> **CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`) — NOT FOR FABRICATION, ERECTION, RIGGING, OR SERVICE RELEASE.**
> This note documents AI-assisted personal hobby and engineering-research arithmetic implemented in `src/open_construction_equipment/mpg_erection_climate.py` (`oce mpg-erection-climate`). `DI-MPG-STR-001`, `DI-MPG-HYD-002`, `TL-MPG-003`, `TL-MPG-006`, and `erectionAndClimateDesignStatus` remain `TBD`, `physicalValidationPerformed` is `false`, `fabricationRelease` is `false`, and no PE structural, hydraulic, rigging, or cold-chamber qualification has been performed.

## 1. Purpose and Live Coupling

`AN-MPG-010A` closes three concrete mechanical, environmental, and maintenance-hardware gaps explicitly called out across `hardware/mpg01/`, `maintenance/mpg01/`, and `manufacturing/mpg01/`, synchronized live to `examples/analysis/synthetic-mpg001.json`, `AN-MPG-001A`, `AN-MPG-003A`, and `AN-MPG-007A`:

1. **3D Fabrication, Erection & Thermal Tolerance Stack-Up (`IF-MPG-MEC-001`, `IF-MPG-MEC-002`, `DI-MPG-ENV-L001`, `WI-MPG-030`, `TL-MPG-003`, `QC-MPG-008..010`):** evaluates Worst-Case (WC), 3-sigma Root-Sum-Square (RSS), and `1.5x` Bender RSS clearance stacks across `-20..+45 C` ($\Delta T = 65\text{ K}$, $\alpha = 11.7 \times 10^{-6}\text{ K}^{-1}$) for pallet guide shoes (`3.0 mm/side`, `6.0 mm` total) and `LC-MPG-007` drop-latch overlap/air-gap sensitivity.
2. **All-Season Ambient Climate Envelope (`-20 C` to `+45 C`; `SVC-MPG-003`, `SR-MPG-002`, `SR-MPG-010`, `LC-MPG-004`):** models ASTM D341 Walther oil viscosity and Hagen-Poiseuille suction-line pump cavitation (`ISO VG 46` vs. `HVLP ISO VG 32`), lumped immersion tank pre-heater warm-up ODE (`-20 -> +10 C`), summer `+45 C` steady-state thermal inhibit exceedance, and a coupled viscous + Coulomb cold-grease drop-latch pawl RK4 ODE cross-checked to `AN-MPG-003A`.
3. **Rated Under-Pallet Mechanical Service Props (`SR-MPG-013`, `HZ-MPG-010`, `PR-MPG-002`, `SVC-MPG-013`, `TE-1`) & ASME B30.9 Erection Crane Rigging (`WI-MPG-030`, `OP-MPG-080`, `TL-MPG-006`):** sizes paired telescoping steel service props (`HSS 80x80x6.3` outer / `HSS 60x60x6.3` inner, `20 mm` 4140 double-shear pin) across empty service, trapped-vehicle recovery, and `2.0x` proof load, plus crane sling-angle tension amplification and freestanding `20 m/s` gust wind tip-over stability.

## 2. Governing SI Equations & Live Screening Summary

### 2.1 3D Guide-Rail & Drop-Latch Tolerance Stack-Up

For bilateral half-tolerances $t_i$, $\text{WC} = \sum |t_i|$, $\text{RSS} = \sqrt{\sum t_i^2}$, and $\text{Bender RSS} = 1.5\,\text{RSS}$; linear steel thermal growth over $\Delta T = 65\text{ K}$ is `1.98 mm` per `2.6 m` bay, `5.93 mm` across the `7.8 m` 3-bay gantry, and `3.35 mm` on `4.4 m` columns.

| Stack-Up Case | Worst-Case (mm) | RSS (mm) | 1.5x Bender (mm) | Min WC Clearance (mm) | Min RSS Clearance (mm) | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `UNADJUSTED_AISC_303_ERECTION` (`H/500 = +/-8.8 mm` plumb) | `16.80` | `9.80` | `14.69` | **`-10.80`** | **`-3.80`** | **BINDS SOLID** |
| `FIELD_SHIMMED_SLOTTED_RAIL` (`+/-14.0 mm` slot, `TL-MPG-003 +/-1.2 mm`) | `3.80` | `2.07` | `3.11` | **`+2.20`** | **`+3.93`** | **POSITIVE CLEARANCE** |

- **Drop-Latch Overlap & Vertical Air-Gap Propagation (`LC-MPG-007`):** Worst-case horizontal nose overlap drops from `80.0 mm` to **`72.8 mm`** (`>= 50.0 mm` min; `43.46 MPa` bearing on `25 mm` pawl width). Worst-case vertical air gap increases from `15.0 mm` to **`19.7 mm`**, raising `LC-MPG-007` eccentric spring-mass arrest load by **`+10.91%`** (`142.6 -> 158.2 kN`) while maintaining `3.283` pawl shear SF and `4.641` pivot-pin double-shear SF (`>= 1.5`).

### 2.2 All-Season Climate Envelope (`-20 C` to `+45 C`)

1. **ASTM D341 Walther Viscosity & Suction Cavitation (`Q = 40.06 L/min`, `38.1 mm` suction ID, `1.50 m` length, `K = 2.5`):**
   $$\log_{10}\log_{10}(\nu + 0.7) = A - B\log_{10}(T_C + 273.15), \quad \Delta P_{\text{suct}} = \frac{128 \mu Q L_s}{\pi D_s^4} + K \frac{\rho v^2}{2}$$
   - **Mineral ISO VG 46 (`46.0 / 6.8 cSt`):** reaches the `860 cSt` cold-start ceiling at **`-4.46 C`** and cavitates at `-10 C` (`1,474 cSt`, `25.2 kPa > 20 kPa`) and `-20 C` (`4,518 cSt`, `76.5 kPa`).
   - **Synthetic HVLP ISO VG 32 (`32.0 / 6.3 cSt`):** lowers the `860 cSt` cold-start floor to **`-16.45 C`** (`503 cSt`, `8.85 kPa` at `-10 C`) while retaining `14.2 cSt >= 13.0 cSt` at the `65 C` thermal inhibit trip.
2. **Immersion Tank Pre-Heater Warm-Up ODE (`-20 -> +10 C`, `55 L` oil + `35 kg` steel tank, `C_th = 103.5 kJ/K`, `UA = 13.5 W/K`, `<= 1.5 W/cm^2` sheath):**
   - `1.0 kW` (`70.8 min`), `1.2 kW` (`56.2 min`), **`1.5 kW` recommended (`42.92 min`, `1000 cm^2` min sheath area; closed-form vs. RK4 error `0.000000 K`)**.
3. **Summer `+45 C` Steady-State Thermal Ceiling (`63.043 kJ/cycle`, `UA = 13.5 W/K`):**
   - At `20 cyc/hr` dining-rush duty (`350.2 W`), `+25 C` ambient settles safely at `50.9 C`, whereas **`+45 C` summer ambient climbs to `70.9 C` -> trips the `65 C` hardwired thermal inhibit (`SR-MPG-010`)**, requiring either an **air-blast cooler (`UA >= 23.35 W/K` to stay `<= 60 C`)** or a passive summer cap (`<= 15 cyc/hr` below `65 C`).
4. **Viscous + Coulomb Cold-Grease Drop-Latch Pawl RK4 ODE (`m = 2.8 kg`, `k = 2800 N/m`, `F_0 = 140 N`, `d = 140 mm`):**
   $$m \ddot{y} + c_{\text{grease}}(T)\dot{y} - F_c(T)\,\text{sgn}(\dot{y}) + k y = -F_0$$
   - Zero-drag RK4 reproduces `AN-MPG-003A`'s exact analytical timing (`30.148 / 41.252 ms`) to **`0.00003 ms`**.
   - Against the `55.31 ms` (`15 mm`) free-drop window: **NLGI-2 mineral grease FAILS at `-10 C` (`55.47 ms`) and `-20 C` (`92.97 ms`)**, whereas **dry PTFE / `-40 C` synthetic PAO locks in `43.08 ms` (`+12.22 ms` margin)**. Bisected critical breakaway stiction ceiling: **`182.33 N`** (for `SVC-MPG-003` / `QC-MPG-009` spring-scale inspection).

### 2.3 Rated Mechanical Service Props (`SR-MPG-013`) & ASME B30.9 Erection Rigging (`WI-MPG-030`)

- **Paired Telescoping Props (`2x` per pallet, `L = 2.05 m`, `HSS 80x80x6.3` outer / `HSS 60x60x6.3` inner, `KL/r = 92.87`, `phi*Pn = 216.22 kN`, `20 mm` 4140 double-shear pin `phi*Vn = 117.34 kN`, `1.5 deg` tilt + `20 mm` accidental offset = `46.83 mm` eccentricity):**
  - Empty pallet (`380 kg`): `P = 2.14 kN/prop`, AISC H1 `IR = 0.0211`.
  - Trapped-vehicle recovery (`2580 kg`): `P = 14.55 kN/prop`, `B1 = 1.0493`, `IR = 0.1477`.
  - **`2.0x` Annual Proof Load (`5160 kg` eq., `TL-MPG-006`):** `P = 29.10 kN/prop`, `B1 = 1.1037`, `IR = 0.3071 <= 1.0`, `pin DCR = 0.248`, `bearing DCR = 0.1425`, `floor bearing = 0.727 MPa << 12.0 MPa`.
- **ASME B30.9 Crane Rigging (`1.25x` hoist dynamic factor, `5:1` sling SF, rigid 4-leg `n_eff = 2` on steel pallets & HPU):**
  - Heaviest pick is the `4L x 2B` `HSS 220` tower column (`724.1 kg`, `T_60 = 5.12 kN`, `WLL >= 8.0 kN`); welded steel pallet (`380.0 kg`, `n_eff = 2`, `T_60 = 2.69 kN`, `WLL >= 4.5 kN`). Horizontal sling angles `< 45 deg` (`30 deg` = `2.0x` tension multiplier) are rejected.
- **Freestanding Column Erection Wind (`WI-MPG-030` Step 3, `20 m/s` gust, `q = 245 Pa`, `Cd = 2.0`):**
  - Both the `2L 4.4 m` column (`M_wind = 0.854 > M_unbolt = 0.367 kNm`) and `4L 8.4 m` tower column (`M_wind = 3.803 > M_unbolt = 1.065 kNm`) **tip over if unbolted**, proving quantitatively that the crane hook must never be released until all `4x M24` anchor nuts are snugged and temporary erection guys are secured.

## 3. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-erection-climate \
  --output-dir builds/analysis/mpg-erection-climate
```

Outputs written atomically to `builds/analysis/mpg-erection-climate/`:
- `result.json` (validated against `schemas/mpg-erection-climate-result.schema.json`)
- `DWG-MPG-10-erection-tolerance-climate-and-service-props.svg` (pure-ASCII, CSP-safe 3-panel drawing)

## 4. Explicit Limitations and Exclusions

- Excludes 3D Monte Carlo GD&T, weld distortion FEA, oil pour-point wax crystallization tests, cold-chamber drop-latch tribology trials, and PE-stamped service-prop or ASME B30.9 rigging release drawings.
- Passing this deterministic software screen never authorizes fabrication, site erection, crane rigging, cold-weather operation, or under-pallet technician entry.
