<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-003A - OCE-MPG-01 structural connections, LC-MPG-007 pawl detail, hydraulic manifold, component FMEA & engineering drawings

**Status:** agent-authored, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Fabrication release:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## 1. Scope and equations

`src/open_construction_equipment/mpg_detail.py` (`oce mpg-detail`) reads `examples/analysis/synthetic-mpg001.json` and derives governing loads directly from `AN-MPG-001A` (`calculate_mpg_mechanics()`) so connection screens, latch timing, hydraulic valve settings, component FMEA, and the three pure-ASCII SVG drawings (`DWG-MPG-01..03*.svg`) stay synchronized:

1. **Bolted & welded structural connections (`LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `SR-MPG-008`, `SR-MPG-009`):**
   - Circumferential `8 mm` `E70XX` fillet weld ($t_e = 0.707\,w$, $F_{nw} = 0.60\,F_{EXX} = 289.2\ \text{MPa}$) around `HSS 180` (`2L x 3B`) and `HSS 220` (`4L x 2B`) column bases carrying combined axial/uplift and lateral shear resultant.
   - Cantilever bending check on the `300 x 300 x 25 mm` A36 baseplate ($F_y = 250\ \text{MPa}$) under interior column concrete bearing pressure.
   - `4x M24` Class 8.8 corner anchor bolts ($A_t = 353\ \text{mm}^2$, $F_u = 800\ \text{MPa}$): quadratic tension-shear interaction $(T/T_n)^2 + (V/V_n)^2 \le 1.0$, plus `4x M20` Class 8.8 overhead header end-plate shear check.
2. **`LC-MPG-007` mechanical anti-drop latch pawl detail & passive spring timing (`SR-MPG-002`, `HZ-MPG-001`):**
   - `4140` alloy pawl (`25 x 40 mm` shear section, `80 mm` pallet overlap, `15 mm` parked free-drop air gap, `140 mm` retract stroke) on a `30 mm` double-shear pivot pin inside twin `12 mm` clevis ears.
   - Exact harmonic spring-return lock time ($m = 2.8\ \text{kg}$, $k = 2800\ \text{N/m}$, $F_0 = 140\ \text{N}$, $\omega = \sqrt{k/m}$):
     $$t_{\text{lock}} = \frac{1}{\omega} \arccos\!\left(\frac{F_0 / k}{d + F_0 / k}\right) = 41.21\ \text{ms} < t_{\text{drop}} = \sqrt{\frac{2 h_{\text{drop}}}{g}} = 55.31\ \text{ms}$$
   - Edge-capture engagement (`30.11 ms`) and full-stroke lock (`41.21 ms`) both complete ahead of the `15 mm` gravity drop window, with `0 W` passive spring hold in the safe state and `36 W` `24 V DC` hold via a `2:1` bellcrank during retraction.
3. **2:1 hydraulic manifold, valve sizing & spill containment (`SR-MPG-001`, `SR-MPG-010`, `IF-MPG-HYD-001`):**
   - Primary relief (`1.25x` eccentric peak pressure), cylinder port-mounted pilot-operated counterbalance load-holding valve (`1.30x` eccentric load pressure, `3:1` pilot ratio, bounded hose-burst descent `<= 0.028 m/s`), `50/50` rotary gear flow divider (`+/-2%` volumetric sync -> `<= 41.0 mm` max un-resynced elevation skew with bottom-stroke re-sync), `10 um` beta>=200 return filtration, `65 C` thermal inhibit switch, and `>= 60.5 L` (`110%`) steel drip pan containment.
4. **Structured 10-item Component FMEA (`FMEA-MPG-01..10`):**
   - Maps mechanical, hydraulic, electrical, sensor, and software failure modes to hardwired protective barriers, detection sensors, safe states, and existing `HZ-MPG-*`, `SR-MPG-*`, and `IF-MPG-*` registers (`reviewStatus: OPEN_UNASSESSED`).
5. **Deterministic pure-ASCII SVG drawings (`CERN-OHL-S-2.0`):**
   - `DWG-MPG-01-drop-latch-pawl-detail.svg`
   - `DWG-MPG-02-hydraulic-manifold-schematic.svg`
   - `DWG-MPG-03-column-baseplate-and-4l2b-tower.svg`

## 2. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-detail \
  --output-dir builds/mpg-detail --json
```

## 3. Exclusions

Excludes signed PE structural/ACI 318 concrete breakout FEA, WPS/PQR welding qualification and NDT inspection, instrumented drop-arrest bench tests (`LC-MPG-007`), transient hydraulic valve-spool CFD, functional-safety PL/SIL certification, and commercial distribution.
