<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-APR-001A — ACMS-PRINTER-01 portal gantry rail deflection, chain drive, wind & extrusion screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-PRINTER-01` (`DD04-MC-03`, `hardware/acms-printer01/`).<br>
**Synthetic input:** [`examples/analysis/synthetic-acms-printer01.json`](../../../examples/analysis/synthetic-acms-printer01.json).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Overhead X-rail simply supported bending and midspan deflection** (twin hollow rectangular HSS rails, $W_{\text{rail}} = m_{\text{move}} g / 2$):
   $$M_{\text{mid}} = \frac{W_{\text{rail}} L}{4}, \qquad \sigma_b = \frac{M_{\text{mid}}}{S_x}, \qquad \delta_{\text{mid}} = \frac{W_{\text{rail}} L^3}{48 E I_x}.$$
2. **X-bridge ANSI-80 roller-chain drive and wind overturning** ($F_{\text{drive}} = \mu m_{\text{move}} g + m_{\text{move}} a$, $F_{\text{wind}} = \tfrac{1}{2} \rho_{\text{air}} v_{\text{gust}}^2 A_{\text{wind}} C_d$):
   $$F_{\text{chain}} = \frac{F_{\text{drive}}}{N_{\text{chain}}}, \qquad P_{\text{drive}} = F_{\text{drive}} v_{\max}, \qquad \mathrm{SF}_{\text{wind}} = \frac{m_{\text{tot}} g (B / 2)}{F_{\text{wind}} (H / 2)}.$$
3. **Mortar bead extrusion throughput and electrical power budget** ($Q = R_{\text{wall}} t_{\text{shell}} / 3600$):
   $$\dot{m} = 3600 Q \rho_{\text{mortar}}, \qquad P_{\text{ext,elec}} = \frac{Q P_{\text{ext}}}{\eta_{\text{ext}}}, \qquad P_{\text{tot}} = P_{\text{drive}} + P_{\text{ext,elec}} + P_{\text{aux}}.$$

## Worked synthetic inputs and exact CLI results

Inputs (`examples/analysis/synthetic-acms-printer01.json`):

- Twin X-rails: `HSS 220 x 160 x 8.0 mm` (`L = 6.0 m`, $F_y = 355\ \mathrm{MPa}$, $E = 200\ \mathrm{GPa}$, $I_x = 4.0097 \times 10^{-5}\ \mathrm{m}^4$, $S_x = 3.6452 \times 10^{-4}\ \mathrm{m}^3$), moving bridge + printhead mass $m_{\text{move}} = 1150\ \mathrm{kg}$, total gantry mass $m_{\text{tot}} = 4800\ \mathrm{kg}$, base width $B = 3.0\ \mathrm{m}$, rail height $H = 4.0\ \mathrm{m}$, repeatability budget $\pm 3.0\ \mathrm{mm}$.
- Drive & wind: $\mu = 0.12$, $a = 0.8\ \mathrm{m/s}^2$, $v_{\max} = 1.2\ \mathrm{m/s}$, $N_{\text{chain}} = 2$ (rated working load $14{,}500\ \mathrm{N}$ each), $v_{\text{gust}} = 15.0\ \mathrm{m/s}$, $\rho_{\text{air}} = 1.225\ \mathrm{kg/m}^3$, $A_{\text{wind}} = 11.5\ \mathrm{m}^2$, $C_d = 1.6$.
- Extrusion: wall rate $5.0\ \mathrm{m}^2/\mathrm{h}$, printed shell thickness $0.25\ \mathrm{m}$, mortar density $2200\ \mathrm{kg/m}^3$, extrusion pressure $2.5\ \mathrm{MPa}$, $\eta_{\text{ext}} = 0.65$, auxiliary controls $3500\ \mathrm{W}$, peak budget $30{,}000\ \mathrm{W}$.

Exact CLI outputs:

- **Rail bending & deflection:** $W_{\text{rail}} = 5638.82\ \mathrm{N}$, $M_{\text{mid}} = 8458.24\ \mathrm{N\cdot m}$, $\sigma_b = 23.20\ \mathrm{MPa}$ ($6.54\%$ yield utilization), $\delta_{\text{mid}} = 3.164\ \mathrm{mm}$ vs. $\pm 3.0\ \mathrm{mm}$ repeatability budget (`deflectionExceedsRepeatabilityBudget: true` — flags that deeper rail section or end-fixity stiffening is required to hit $\pm 3.0\ \mathrm{mm}$ statically).
- **Bridge drive & wind:** $F_{\text{drive}} = 2273.32\ \mathrm{N}$, $F_{\text{chain}} = 1136.66\ \mathrm{N}$ ($\mathrm{SF}_{\text{chain}} = 12.76$), $P_{\text{drive}} = 2727.98\ \mathrm{W}$; $F_{\text{wind}} = 2535.75\ \mathrm{N}$, $\mathrm{SF}_{\text{wind}} = 13.92$ ($\ge 1.5$).
- **Extrusion & power:** $Q = 3.472 \times 10^{-4}\ \mathrm{m}^3/\mathrm{s}$ ($20.83\ \mathrm{L/min}$, $2750.0\ \mathrm{kg/h}$), $P_{\text{ext,elec}} = 1335.47\ \mathrm{W}$, estimated total $P_{\text{tot}} = 7563.45\ \mathrm{W}$ (`withinPeakPowerBudget: true` vs. $30\ \mathrm{kW}$).
- **Headline readout:** `X-rail midspan deflection 3.16 mm vs +/-3.0 mm budget; wind SF 13.92`.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine printer01 --json
```

## Exclusions

- 3D frame sway stiffness, foundation anchor pullout, and thermal rail expansion.
- Nozzle bead rheology, interlayer cold-joint bonding, and print-path vibration dynamics.
- Wind tunnel vortex shedding and physical structural PE review.
