<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ARA-001A — ACMS-RAIL-ARM-01 overhead rail bending, M8 anchor pullout, catch-line & ceiling stack screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-RAIL-ARM-01` (`DD06-FLT-005`, `hardware/acms-rail-arm01/`).<br>
**Synthetic input:** [`examples/analysis/synthetic-acms-rail-arm01.json`](../../../examples/analysis/synthetic-acms-rail-arm01.json).<br>
**Surfaced ACMS corpus contradictions:** `ENG-C04`, `ACC-014` (faithfully preserved without modifying `projects/acms01/`).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Twin overhead rail simply supported bending and midspan deflection** ($W_{\text{tot}} = (m_{\text{pay}} + m_{\text{tare}}) g$, $W_{\text{rail}} = W_{\text{tot}} / N_{\text{rail}}$):
   $$M_{\text{rail}} = \frac{W_{\text{rail}} L}{4}, \qquad \sigma_b = \frac{M_{\text{rail}}}{S_x}, \qquad \delta_{\text{rail}} = \frac{W_{\text{rail}} L^3}{48 E I_x}.$$
2. **`ACC-014` M8 printed-wall anchor tension and passive catch-line dynamic drop arrest** ($M_{\text{cant}} = m_{\text{pay}} g\, r_{\text{arm}}$, split across 2 adjacent stanchion anchor plates of vertical bolt span $d_{\text{bolt}}$):
   $$T_{\text{M8,upper}} = \frac{M_{\text{cant}} / 2}{d_{\text{bolt}}}, \qquad \mathrm{SF}_{\text{M8}} = \frac{T_{\text{cap,M8}}}{T_{\text{M8,upper}}}, \qquad \mathrm{DAF} = 1 + \sqrt{1 + \frac{2 k_{\text{line}} h_{\text{drop}}}{W_{\text{tot}}}}, \qquad F_{\text{arrest}} = W_{\text{tot}}\,\mathrm{DAF}.$$
3. **`ENG-C04` gallery vertical ceiling stack clearance**:
   $$H_{\text{req}} = H_{\text{cartridge}} + H_{\text{rail+trolley}} + c_{\text{bay}}, \qquad \Delta H = H_{\text{gallery}} - H_{\text{req}}.$$

## Worked synthetic inputs and exact CLI results

Inputs (`examples/analysis/synthetic-acms-rail-arm01.json`):

- Rail structure: $N_{\text{rail}} = 2$ `HSS 140 x 90 x 6.3 mm` beams ($L = 3.20\ \mathrm{m}$, $F_y = 355\ \mathrm{MPa}$, $E = 200\ \mathrm{GPa}$, $I_x = 7.2427 \times 10^{-6}\ \mathrm{m}^4$, $S_x = 1.0347 \times 10^{-4}\ \mathrm{m}^3$), payload $m_{\text{pay}} = 100\ \mathrm{kg}$, trolley + arm tare $m_{\text{tare}} = 95\ \mathrm{kg}$, cantilever reach $r_{\text{arm}} = 1.10\ \mathrm{m}$.
- Anchors & catch-line: anchor pitch $1.0\ \mathrm{m}$ ($4$ stanchions along $3.20\ \mathrm{m}$), vertical M8 anchor span $d_{\text{bolt}} = 0.28\ \mathrm{m}$ (aligned with `anchor_plate_h_mm = 320`, `bz = [-140, 140]` in `cad/acms_rail_arm01_concept.scad`), printed cavity-wall M8 pullout assumption $2500\ \mathrm{N}$, catch-line slack drop $h_{\text{drop}} = 25\ \mathrm{mm}$, catch-line stiffness $k_{\text{line}} = 180\ \mathrm{kN/m}$.
- Ceiling stack: gallery clear height $2.10\ \mathrm{m}$, tall cartridge height $2.10\ \mathrm{m}$, recessed rail + trolley structural stack $0.32\ \mathrm{m}$ (`140 mm` rail + `180 mm` trolley with recessed UHMWPE wear strip in `cad/acms_rail_arm01_concept.scad`), bay opening clearance $25\ \mathrm{mm}$.

Exact CLI outputs:

- **Rail bending:** $W_{\text{tot}} = 1912.30\ \mathrm{N}$, $M_{\text{rail}} = 764.92\ \mathrm{N\cdot m}$, $\sigma_b = 7.39\ \mathrm{MPa}$ ($2.08\%$ yield utilization), $\delta_{\text{rail}} = 0.451\ \mathrm{mm}$ vs. $L/360 = 8.89\ \mathrm{mm}$ (`withinLOver360: true`).
- **Wall anchors & catch-line (`ACC-014` surfaced):** $M_{\text{cant}} = 1078.73\ \mathrm{N\cdot m}$, $T_{\text{M8,upper}} = 1926.31\ \mathrm{N}$, $\mathrm{SF}_{\text{M8}} = 1.30$ (`meetsAnchorPulloutSF2p0: false` vs. $2.0$ target — surfaces `ACC-014` printed cavity-wall pullout risk); catch-line $\mathrm{DAF} = 3.39$, peak arrest load $F_{\text{arrest}} = 6480.40\ \mathrm{N}$.
- **Ceiling stack (`ENG-C04` surfaced):** $H_{\text{req}} = 2.445\ \mathrm{m}$ vs. $2.100\ \mathrm{m}$ gallery ceiling $\Rightarrow \Delta H = -345\ \mathrm{mm}$ (`ceilingStackClash: true`, surfaces `ENG-C04`).
- **Headline readout:** `Rail util 0.02; M8 anchor tension 1926 N (SF 1.30); ceiling stack margin -345 mm (CLASH ENG-C04)`.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine rail-arm01 --json
```

## Exclusions

- Dynamic arm-slewing torsion on twin overhead rails and stanchion buckling.
- Printed-mortar interlayer tensile anisotropy, epoxy chemical anchor creep, and pullout proof tests (`ACC-014`).
- Corpus redesign resolving `ENG-C04` gallery ceiling height (tracked separately from R0 baseline).
