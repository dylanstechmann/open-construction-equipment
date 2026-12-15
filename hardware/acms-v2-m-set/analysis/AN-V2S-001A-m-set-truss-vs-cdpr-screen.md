<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2S-001A — ACMS-V2-M-SET open-web triangular truss vs. legacy HSS & 4-cable CDPR physics screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-M-SET` (`V2S`, `hardware/acms-v2-m-set/`, replaces `ACMS-PRINTER-01`, `MC-03`, `MC-04`, `MC-05`, `MC-08`).<br>
**Canonical solver:** `solve_m_set_truss_vs_cdpr()` in [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Circular hollow section (CHS) chord and open-web triangular truss properties** (3 identical chords: 2 bottom chords at $y = -h/3$, 1 top chord at $y = +2h/3$ so centroid is at $y = 0$, lacing mass factor $f_{\text{lace}} = 1.35$):
   $$A_c = \frac{\pi}{4}\left(d_o^2 - d_i^2\right), \qquad I_c = \frac{\pi}{64}\left(d_o^4 - d_i^4\right), \qquad m_{\text{truss}} = 3 f_{\text{lace}} \rho_s A_c,$$
   $$I_x = 3 I_c + 2 A_c \left(\frac{h}{3}\right)^2 + A_c \left(\frac{2h}{3}\right)^2 = 3 I_c + \frac{2}{3} A_c h^2.$$
2. **Simply supported live/dead midspan deflection, fundamental modal frequency, and top-chord compression** ($W_{\text{live}} = (m_{\text{pay}} / N_{\text{truss}}) g$, $W_{\text{dead}} = m_{\text{truss}} L g$):
   $$\delta_{\text{live}} = \frac{W_{\text{live}} L^3}{48 E I_x}, \qquad \delta_{\text{dead}} = \frac{5 W_{\text{dead}} L^3}{384 E I_x}, \qquad k_{\text{mid}} = \frac{48 E I_x}{L^3},$$
   $$f_n = \frac{1}{2\pi}\sqrt{\frac{k_{\text{mid}}}{m_{\text{pay}}/N_{\text{truss}} + 0.486 m_{\text{truss}} L}}, \qquad F_{\text{top}} = \frac{1}{h}\left(\frac{W_{\text{live}} L}{4} + \frac{W_{\text{dead}} L}{8}\right), \qquad \eta_y = \frac{F_{\text{top}}}{A_c F_y}.$$
3. **4-cable CDPR counterfactual vertical stiffness, static sag, and natural frequency** (4 symmetric cables from corner towers across $24 \times 18 \times 10\ \mathrm{m}$ to center, horizontal radius $r = \sqrt{12^2 + 9^2} = 15.0\ \mathrm{m}$, vertical drop $z_{\text{drop}}$ below tower tops, $L_c = \sqrt{r^2 + z_{\text{drop}}^2}$, $\sin\alpha = z_{\text{drop}} / L_c$, $\cos\alpha = r / L_c$):
   $$T_c = \frac{m_{\text{pay}} g}{4 \sin\alpha}, \qquad K_z = \frac{4 E_{\text{eff}} A_{\text{eff}}}{L_c}\sin^2\alpha + \frac{4 T_c}{L_c}\cos^2\alpha, \qquad \delta_{\text{sag}} = \frac{m_{\text{pay}} g}{K_z}, \qquad f_{n,\text{CDPR}} = \frac{1}{2\pi}\sqrt{\frac{K_z}{m_{\text{pay}}}}.$$

## Worked synthetic inputs and exact solver results

Material constants (`acms_v2_physics.py`): structural steel $\rho_s = 7850\ \mathrm{kg/m}^3$, $E = 200\ \mathrm{GPa}$, $F_y = 355\ \mathrm{MPa}$, $g = 9.80665\ \mathrm{m/s}^2$.

### 1. Legacy `ACMS-PRINTER-01` baseline vs. M-SET `3x CHS 88.9 x 5.0 mm` triangular truss

- **Legacy `ACMS-PRINTER-01` rail (`HSS 220 x 160 x 8.0 mm`):** $I_x = 4.0097 \times 10^{-5}\ \mathrm{m}^4$, linear mass $45.72\ \mathrm{kg/m}$, 6 m midspan live deflection under $575\ \mathrm{kg}$ rail load $\delta_{\text{live}} = 3.164\ \mathrm{mm}$ — exceeds $\pm 3.0\ \mathrm{mm}$ repeatability budget (`exceedsRepeatability3mm: true`).
- **M-SET triangular truss chord (`3x CHS 88.9 x 5.0 mm` + 35% tubular lacing):** $d_o = 88.9\ \mathrm{mm}$, $d_i = 78.9\ \mathrm{mm}$, $A_c = 1.3179 \times 10^{-3}\ \mathrm{m}^2$, $I_c = 1.1644 \times 10^{-6}\ \mathrm{m}^4$, chord mass $10.346\ \mathrm{kg/m}$ each, total truss linear mass $m_{\text{truss}} = 41.899\ \mathrm{kg/m}$ (**`41.9 kg/m`**, **`-8.35%`** lighter than legacy HSS).

| Case | Depth $h$ (m) | Span $L$ (m) | Payload / Trusses | $I_x$ ($\mathrm{m}^4$) | Stiffness vs. HSS | Live $\delta_{\text{live}}$ (mm) | Dead $\delta_{\text{dead}}$ (mm) | $L / \delta_{\text{live}}$ | $f_n$ (Hz) | Top Chord $F_{\text{top}}$ (kN) | Yield Util. | Closed-Loop Z-Servo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 m parity vs. `ACMS-PRINTER-01` | `1.0` | `6.0` | `575 kg` / 1 truss | `8.821e-4` | `22.00x` | `0.144` (`0.14`) | `0.039` | `41,715` | `37.74` | `10.31` | `2.20%` | `<= 0.5 mm` |
| 15 m house twin-truss (baseline) | `1.0` | `15.0` | `2,000 kg` / 2 trusses | `8.821e-4` | `22.00x` | `3.909` (`3.91`) | `1.535` | `3,838` | `6.98` | `48.33` | `10.33%` | `<= 0.5 mm` |
| 15 m single-truss conservative check | `1.0` | `15.0` | `2,000 kg` / 1 truss | `8.821e-4` | `22.00x` | `7.817` (`7.82`) | `1.535` | `1,919` | `5.25` | `85.11` | `18.19%` | `<= 0.5 mm` |
| 22 m mansion twin-truss | `1.6` | `22.0` | `2,500 kg` / 2 trusses | `2.253e-3` | `56.18x` (`56.2x`) | `6.036` (`6.04`) | `2.782` | `3,645` | `5.50` | `57.67` | `12.33%` | `<= 0.5 mm` |

- **Active metrology compensation (`SYS-V2S-MET`):** Dual robotic total stations / laser trackers tracking trolley and head retroreflector prisms drive the Z-servo actuator continuously to cancel elastic truss deflection (`3.91 mm` at `15 m`, `6.04 mm` at `22 m`) down to a **`<= 0.5 mm`** (`0.0005 m`) closed-loop residual (`meetsClosedLoopSubMm: true`), paired with AprilTag/F-T final docking (`Rig 3` target: `+/- 20 mm -> +/- 0.2 mm` across 50 trials).

### 2. Four quick-change robotic heads and V3/V4 structural versatility

The rigid overhead truss bridge supports a standardized fail-safe electro-mechanical quick-changer serving four heads while eliminating wet 3D mortar hoses entirely:

1. **Head 1 — Dry-Stack Interlocking Block & Voussoir Setter:** vacuum + mechanical clamp gripper handling `150-200 kg` M-PRESS `+/- 0.3 mm` hollow-core blocks and funicular vault voussoirs with 6-axis F-T seating confirmation.
2. **Head 2 — Heavy Structural Cassette / Slab Spreader:** `2.0-2.5 t` multi-point twist-lock spreader beam placing floor/roof cassettes, glazing units, and `2.70 m` `ACMS-V2-SPINE-2700` service-spine bays.
3. **Head 3 — Recycled EAF `1,860 MPa` Post-Tensioning (PT) Strand Threader & Jack:** threads vertical/horizontal tendons and applies downward reaction forces directly against the rigid truss bridge (`canReactDownwardForce: true`), enabling ductile, demountable tension reinforcement at `~3.61x` lower embodied energy (`4.4x` lower steel mass) than conventional ASTM A615 rebar.
4. **Head 4 — Thin 3 mm Mineral-Burnish, Dry-Gasket & Laser-QA Head:** applies integral lime/silicate burnish over die-smooth pressed faces, seats dry EPDM compression gaskets, and runs automated 3D laser-scan verification.

- **V4 Core-Climbing Masts & V3 Excavation Bridging:** Four corner climbing masts with hydraulic jack-screw collars and mechanical anti-drop pawls self-climb the rising structural core across 4-8 storeys (`V4` 6-storey reference, `2,400 m^2`, `canClimbMultiStoreyV4: true`) and span directly across `V3` buried bunker excavations (`bridgesBunkerExcavationV3: true`) with zero cable-to-wall interference (`zeroCableWallCollision: true`).

### 3. Explicit 4-cable CDPR physics falsification counterfactual

Evaluated across a `24.0 x 18.0 x 10.0 m` site footprint with `2,000 kg` payload (`W = 19.613 kN`) suspended on `4 x 12 mm` wire ropes ($A_{\text{eff}} = 60\ \mathrm{mm}^2$, $E_{\text{eff}} = 100\ \mathrm{GPa}$, corner-to-center horizontal radius $r = 15.0\ \mathrm{m}$):

| Drop below tower tops $z_{\text{drop}}$ (m) | Construction phase | Cable length $L_c$ (m) | $\sin\alpha$ | Cable tension $T_c$ (kN/cable) | Vertical stiffness $K_z$ (kN/m) | Linearized static sag $\delta_{\text{sag}}$ (mm) | Natural freq. $f_{n,\text{CDPR}}$ (Hz) |
|---|---|---|---|---|---|---|---|
| `5.0` | Mid-wall elevation | `15.811` | `0.3162` | `15.51` | `155.32` | `126.3` | `1.403` |
| `3.0` | Upper-wall elevation | `15.297` | `0.1961` | `25.00` | `66.63` | `294.4` | `0.919` |
| `1.5` | Roof-cassette elevation | `15.075` | `0.0995` | `49.28` | `28.71` | `683.2` | `0.603` |

**Why the 4-cable CDPR is explicitly falsified (`rejectedByPhysics: true`):**

- **Catastrophic upper-envelope compliance & inward corner pull:** At roof-cassette height ($z_{\text{drop}} = 1.5\ \mathrm{m}$), shallow cable angle ($\sin\alpha = 0.0995$) drives ~`49.3 kN` inward pull per tower corner, collapses vertical stiffness to `28.71 kN/m` (`683 mm` linearized static sag; `> 1.0 m` nonlinearly with `~0.45-0.60 Hz` pendulum/vertical sway — `175x` worse than M-SET's `3.91 mm` @ 15 m).
- **Fatal wall collisions (`wallCollisionFatal: true`):** Diagonal tension cables from perimeter towers physically slash across rising interior and exterior walls as height increases.
- **Zero downward force reaction (`canReactDownwardForce: false`):** Cables cannot carry compression, making block seating pressure and PT jack downward reaction physically impossible without dead ballast.
- **No V4 multi-storey climbing (`canClimbMultiStorey: false`):** Perimeter guyed towers cannot self-climb a 6-storey urban apartment core.

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_set_truss_vs_cdpr; print(json.dumps(solve_m_set_truss_vs_cdpr(), indent=2))"
```

## Exclusions

- 3D nonlinear tubular K-joint weld fatigue, local chord buckling, and bolted splice slip FEA.
- Multi-storey V4 mast climbing skew dynamics, wind vortex shedding on open-web trusses, and seismic tie-in design.
- Physical bench validation of Rig 3 dual total-station/AprilTag closing and signed PE crane certification.
