<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2R2-001A -- Rig 2 bench coupon die mechanics, springback budget and L9 test matrix

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Deterministic solver:** `solve_rig2_die_mechanics()` and `run_acms_v2_rig2_suite()` in [`src/open_construction_equipment/acms_v2_rig2.py`](../../../src/open_construction_equipment/acms_v2_rig2.py).

All inputs are hypothetical, agent-authored SI values. They are not measured, not CAD-derived and not reviewed.

## Governing equations

1. **Fill, force and ideal work** (cavity side $a$, compacted height $h$, fill ratio $r$, pressure $P$):
   $$d_{\text{fill}} = r h, \qquad F = P a^2, \qquad s = (r - 1) h, \qquad W = \tfrac{1}{2} F s.$$
2. **Wall strip bending and deflection** (clamped strip of span $a$, wall thickness $t$, lateral pressure $p = K_0 P$):
   $$\sigma_b = \frac{p a^2}{2 t^2}, \qquad \delta = \frac{p a^4}{32 E t^3}.$$
   A thick-wall Lame check on the equivalent circle $r_i = a / \sqrt{\pi}$ with a corner factor $K_t = 2$ is also evaluated; the larger stress governs.
3. **Ejection** (friction $\mu$, residual lateral fraction $f_{\text{res}}$, contact area $4 a h$):
   $$F_{\text{eject}} = \mu f_{\text{res}} K_0 P \, (4 a h), \qquad \sigma_{\text{eject}} = F_{\text{eject}} / a^2.$$
4. **Heckel compaction** (relative density $D$): $-\ln(1 - D) = K P + A$, fitted from run data by least squares; $1/K$ is the yield pressure.
5. **Dimension window:** full-scale tolerance $0.3/750 = 0.04\%$; the three-sigma scatter of pressed side length must stay below that fraction.

## Solver outputs

| Quantity | Value |
|---|---|
| Cavity / compacted height / fill depth / press stroke | `150 mm` / `150 mm` / `195 mm` / `45 mm` |
| Coupon mass at `2200 kg/m^3` | `7.425 kg` |
| Press force at `20 MPa` | `450 kN` |
| Ideal compaction energy | `10.1 kJ`, `0.3788 kWh/t` (full-scale parity `0.379`) |
| Die: outer / bore depth / mass | `230 mm` / `300 mm` / `71.6 kg` |
| Wall stress, design $K_0 = 0.6$ | `84.4 MPa` (`28%` of `300 MPa`), deflection `0.0148 mm` |
| Wall stress, hydrostatic bound $K_0 = 1.0$ | `140.6 MPa` (`47%`), deflection `0.0247 mm` |
| Lower pusher / die-ring dry ejection bearing | `20.0 MPa` / `2.66 MPa` (gross outer-footprint ref `8.5 MPa`) |
| Ejection force, lubricated / dry (fixed wall) | `38.9 kN` (`8.6%`) / `81.0 kN` (`18%`) |
| Ejection stress, lubricated / dry (fixed wall) | `1.73 MPa` / `3.60 MPa` |
| Compensated cavity / pressed height | `149.626 mm` / `149.254 mm` |
| Dimension window, bench equivalent | `+/-0.06 mm` |
| Assumed three-sigma scatter (fixed monobloc) | `0.225 mm`, `3.75x` over the window (`OPEN`) |

### Rig 2B split 5-deg wedge-backed adjustable wall, wall-release ejection & Mode B 35% hollow-core (`AN-V2R2-001B`)

| Quantity | Value |
|---|---|
| Outer bolted containment bolster / movable wear wall | `320 x 320 x 300 mm` / `25 mm` hardened AR400/H13 |
| Wedge angle / bronze-steel friction / self-locking factor | `5.0 deg` (`tan = 0.0875`) / `0.14` / **`SF_lock = 1.600`** (`zero backdrive @ 20 MPa`) |
| Unloaded axial wedge trim / cavity width trim range | `+/-15.0 mm` / **`+/-2.625 mm` (`+/-1.75%`)**, `0.0875 um` theoretical step |
| Post-unload wall release (`4.0 mm` retract -> `0.35 mm/wall` relief, two-face `mu=0.14/0.14`) | `15.54 kN` steady pull (`23.31 kN` 1.5x breakaway vs `40.0 kN` D50 cylinder, `SF = 1.72`) |
| Wall-released dry ejection force / axial stress | **`12.15 kN` (`85%` cut vs `81.0 kN`)** / `0.54 MPa` |
| 60-cycle moisture-drift EWMA sim (`0.249%` fixed -> NIR+EWMA) | **`0.03313%`** (`0.248 mm` equiv on `750 mm` block `<= 0.30 mm`, `7.53x` cut, `CLOSED_IN_SIM`) |
| Mode B 35% central hollow-core mandrel (`1x D=100.1 mm`, `0.25 deg` draft, `24.6 mm` uniform web) | `0.014625 m^2` net area, `292.5 kN` @ `20 MPa`, `20.38 kN` breakaway (`0.013 mm` clearance @ `3 mm` pull) |
| Mode B interlocking shear-key punch relief | `15 mm` trapezoidal ridge, `22 deg` self-centering chamfer |

### Press classes

| Class | Rated force | Utilization at 20 MPa | at 25 MPa | Max pressure at 90% rating |
|---|---:|---:|---:|---:|
| 50 t shop press | `490.3 kN` | `91.8%` | `114.7%` | `19.6 MPa` |
| 100 t shop press | `980.7 kN` | `45.9%` | `57.4%` | `39.2 MPa` |

The `100 t` class is the baseline because the `50 t` class has no margin at the target pressure.

## L9 test matrix

Three assumed soil classes (`sand_dominant` OMC `9%`, `silt_clay_loam` `13%`, `gravelly_laterite` `14%`) each run the standard `L9(3^4)` orthogonal array over four factors, with five replicates per run: `27` runs and `135` coupons.

| Factor | Level 1 | Level 2 | Level 3 |
|---|---:|---:|---:|
| Moisture vs OMC (% points) | `-2` | `0` | `+2` |
| Stabilizer (% by dry mass) | `0` | `4` | `8` |
| Pressure (MPa) | `12` | `16` | `20` |
| Dwell (s) | `0` | `5` | `15` |

## Acceptance gates (all assumed, unreviewed)

| Gate | Criterion |
|---|---|
| `G-R2-01` density | mean relative density `>= 0.79` of assumed true density (95% of the `0.83` target) |
| `G-R2-02` strength | 5% characteristic 28-day compressive strength `>= 15 MPa` (EN 1990 Annex D factor, unknown variance, `n = 5` gives `k_n = 2.33`) |
| `G-R2-03` dimensions | three-sigma side-length scatter `<= 0.04%` |
| `G-R2-04` ejection | green strength / ejection stress `>= 1.5` |
| `G-R2-05` energy | ideal compaction work `<= 0.40 kWh/t` |

## Analyzer self-test

`oce acms-v2 --rig2` analyzes `135` bundled synthetic records generated from an assumed Heckel and strength model. Their purpose is to exercise the code path: the Heckel fit recovers the generating constants (`r^2 > 0.99`), and the dimension gate fails exactly where the synthetic scatter grows with moisture offset. One of `27` synthetic runs passes all gates. That result says nothing about real soil.

## Exclusions

- Die and 5-deg wedge cyclic fatigue life, labyrinth dust-wiper long-term wear, steel procurement, heat treatment, and press-frame or pressure-vessel certification.
- Multi-cavity fill uniformity, blender dosing accuracy and full-scale `6.825 MN` frame effects.
