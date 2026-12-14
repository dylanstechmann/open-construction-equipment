<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-AM2-001A — ACMS-CRAWLER-M2 gallery pinch, orthogonal corner clash, tip stability & power screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-CRAWLER-M2` (`DD06-FLT-002`, `hardware/acms-crawler-m2/`).<br>
**Synthetic input:** [`examples/analysis/synthetic-acms-crawler-m2.json`](../../../examples/analysis/synthetic-acms-crawler-m2.json).<br>
**Surfaced ACMS corpus contradictions:** `ENG-C03`, `ENG-C07` (faithfully preserved without modifying `projects/acms01/`).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Plan diagonal, straight pinch clearance, and exact `ENG-C07` orthogonal inner-corner clearance** (synced algebraically with `src/open_construction_equipment/acms_alignment.py`):
   $$D_{\text{plan}} = \sqrt{L^2 + W^2}, \qquad c_{\text{pinch}} = W_{\text{pinch}} - D_{\text{plan}},$$
   $$R_{\text{in}} = R_c - \frac{W}{2}, \qquad R_{\text{out}} = \sqrt{\left(R_c + \frac{W}{2}\right)^2 + \left(\frac{L}{2}\right)^2}, \qquad R_{\text{corner}} = \left(R_c - \frac{W_{\text{corr}}}{2}\right)\sqrt{2}, \qquad c_{\text{corner}} = R_{\text{in}} - R_{\text{corner}}.$$
2. **Static tip-over matrix across the `ENG-C03` corpus mass/payload contradiction** ($m_{\text{base}} \in \{80, 150\}\ \mathrm{kg}$, $m_{\text{arm}} \in \{8, 20\}\ \mathrm{kg}$):
   $$\mathrm{SF}_{\text{tip}}(m_{\text{base}}, m_{\text{arm}}) = \frac{m_{\text{base}}\, x_{\text{cg}}}{m_{\text{arm}}\, r_{\text{arm}}}.$$
3. **SF0 stopping distance and 48 V dock recharge screen**:
   $$d_{\text{stop}} = v_0 t_{\text{resp}} + \frac{v_0^2}{2 a_{\text{brk}}}, \qquad P_{\text{dock}} = V_{\text{dock}} I_{\text{dock}} \eta_{\text{chg}}, \qquad E_{\text{shift}} = P_{\text{shift}} t_{\text{shift}}, \qquad t_{\text{chg}} = \frac{E_{\text{shift}}}{P_{\text{dock}}}.$$

## Worked synthetic inputs and exact CLI results

Inputs (`examples/analysis/synthetic-acms-crawler-m2.json`):

- Geometry: $L = 1.10\ \mathrm{m}$, $W = 0.70\ \mathrm{m}$, $H = 1.45\ \mathrm{m}$, pinch width $1.35\ \mathrm{m}$, marked corridor width $W_{\text{corr}} = 0.90\ \mathrm{m}$, `ACC-006` turning radius $R_c = 1.20\ \mathrm{m}$.
- Stability & `ENG-C03` conflict: DD02 base mass $80\ \mathrm{kg}$ vs. DD06 base mass $150\ \mathrm{kg}$ ($\Delta = 70\ \mathrm{kg}$); DD06 arm payload $8\ \mathrm{kg}$ vs. DD02 climber payload $20\ \mathrm{kg}$ ($\Delta = 12\ \mathrm{kg}$); base CG behind front axle $x_{\text{cg}} = 0.35\ \mathrm{m}$; arm reach ahead of front axle $r_{\text{arm}} = 0.55\ \mathrm{m}$.
- Power & SF0 safety: $v_0 = 0.60\ \mathrm{m/s}$, $t_{\text{resp}} = 0.10\ \mathrm{s}$, $a_{\text{brk}} = 2.5\ \mathrm{m/s}^2$, dock $48\ \mathrm{V} \times 10\ \mathrm{A}$ at $\eta_{\text{chg}} = 0.90$, shift power $180\ \mathrm{W}$ over $21{,}600\ \mathrm{s}$ ($6\ \mathrm{h}$).

Exact CLI outputs:

- **Gallery clearance:** $D_{\text{plan}} = 1.3038\ \mathrm{m}$, straight pinch clearance $= +46.2\ \mathrm{mm}$ (`clearsStraightPinch: true`); $R_{\text{in}} = 0.850\ \mathrm{m}$, $R_{\text{out}} = 1.6447\ \mathrm{m}$, $R_{\text{corner}} = 1.0607\ \mathrm{m}$, orthogonal inner-corner clearance $= -210.7\ \mathrm{mm}$ (`orthogonalCornerClash: true`, surfaces `ENG-C07`).
- **Stability matrix (`ENG-C03` surfaced):**
  - `80 kg` base / `8 kg` arm: $\mathrm{SF}_{\text{tip}} = 6.36$.
  - `80 kg` base / `20 kg` arm: $\mathrm{SF}_{\text{tip}} = 2.55$.
  - `150 kg` base / `8 kg` arm: $\mathrm{SF}_{\text{tip}} = 11.93$.
  - `150 kg` base / `20 kg` arm: $\mathrm{SF}_{\text{tip}} = 4.77$.
- **Power & safety:** $d_{\text{stop}} = 0.132\ \mathrm{m}$, $P_{\text{dock}} = 432.0\ \mathrm{W}$, $E_{\text{shift}} = 3.888\ \mathrm{MJ}$ ($1.08\ \mathrm{kWh}$), recharge duration $= 9000\ \mathrm{s}$ ($2.50\ \mathrm{h}$).
- **Headline readout:** `Diag 1.3038 m (+46.2 mm pinch; -210.7 mm orthogonal corner CLASH); tip SF 2.55 (80kg/20kg)`.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine crawler-m2 --json
```

## Exclusions

- Dynamic manipulator inertia during emergency stop and multi-axis inverse kinematics.
- 48 V LFP cell thermal propagation and gallery floor finish slip resistance.
- Corpus redesign resolving `ENG-C03` or `ENG-C07` (tracked separately from R0 baseline).
