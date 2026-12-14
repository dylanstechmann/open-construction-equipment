<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ACR-001A — ACMS-CARRIER-01 twin-spine chassis, uphill mobility, stopping & twist-lock screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-CARRIER-01` (`DD04-MC-06`, `hardware/acms-carrier01/`).<br>
**Synthetic input:** [`examples/analysis/synthetic-acms-carrier01.json`](../../../examples/analysis/synthetic-acms-carrier01.json).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Axle load distribution and twin-spine midspan bending/sag** ($W_{\text{gross}} = (m_{\text{pay}} + m_{\text{tare}}) g$, effective inter-bogie span $L_{\text{eff}} = 0.5 L_{\text{deck}}$, uniform line load $w = W_{\text{gross}} / (N_{\text{spine}} L_{\text{eff}})$):
   $$F_{\text{axle,avg}} = \frac{W_{\text{gross}}}{N_{\text{axle}}}, \qquad F_{\text{axle,peak}} = F_{\text{axle,avg}} (1 + e_{\text{cg}}), \qquad M_{\text{spine}} = \frac{w L_{\text{eff}}^2}{8}, \qquad \delta_{\text{spine}} = \frac{5 w L_{\text{eff}}^4}{384 E I_x}.$$
2. **Uphill traction power, downhill stopping distance, and battery cycle endurance** ($\theta = \arctan(g_f)$):
   $$F_{\text{up}} = W_{\text{gross}}(\sin\theta + C_{rr}\cos\theta), \qquad P_{\text{up,elec}} = \frac{F_{\text{up}} v_{\max}}{\eta_{\text{dt}}}, \qquad a_{\text{down}} = a_{\text{brk}} - g\sin\theta, \qquad d_{\text{stop}} = v_{\max} t_{\text{resp}} + \frac{v_{\max}^2}{2 a_{\text{down}}}, \qquad N_{\text{cyc}} = \frac{E_{\text{bat}} f_{\text{use}}}{P_{\text{cyc}} t_{\text{cyc}}}.$$
3. **Deck leveling cylinder pressure and twist-lock lateral shear safety factor**:
   $$P_{\text{lvl}} = \frac{W_{\text{gross}}}{N_{\text{cyl}} \tfrac{\pi}{4} D_{\text{bore}}^2}, \qquad F_{\text{lat}} = m_{\text{pay}} a_{\text{lat}} g, \qquad \tau_{\text{lock}} = \frac{F_{\text{lat}}}{N_{\text{lock}} A_{\text{lock}}}, \qquad \mathrm{SF}_{\text{lock}} = \frac{\tau_{\text{allow}}}{\tau_{\text{lock}}}.$$

## Worked synthetic inputs and exact CLI results

Inputs (`examples/analysis/synthetic-acms-carrier01.json`):

- Chassis: payload $8000\ \mathrm{kg}$, tare $5200\ \mathrm{kg}$ ($13.2\ \mathrm{t}$ gross), $N_{\text{axle}} = 4$, CG offset ratio $e_{\text{cg}} = 0.15$, deck span $L_{\text{deck}} = 14.0\ \mathrm{m}$ ($L_{\text{eff}} = 7.0\ \mathrm{m}$), $N_{\text{spine}} = 2$ `HSS 280 x 180 x 12.7 mm` beams ($F_y = 355\ \mathrm{MPa}$, $E = 200\ \mathrm{GPa}$).
- Mobility & battery: $v_{\max} = 2.2222\ \mathrm{m/s}$ ($8.0\ \mathrm{km/h}$), max grade $15\%$, $C_{rr} = 0.03$, $\eta_{\text{dt}} = 0.86$, installed traction power $60.0\ \mathrm{kW}$, $a_{\text{brk}} = 3.0\ \mathrm{m/s}^2$, $t_{\text{resp}} = 0.10\ \mathrm{s}$, battery $216\ \mathrm{MJ}$ ($60\ \mathrm{kWh}$), usable fraction $0.80$, cycle power $14.0\ \mathrm{kW}$ over $240\ \mathrm{s}$.
- Deck locks & leveling: $4$ cylinders ($80\ \mathrm{mm}$ bore), $4$ twist-locks ($900\ \mathrm{mm}^2$ shear area each, $\tau_{\text{allow}} = 180\ \mathrm{MPa}$), lateral restraint $0.80\,g$.

Exact CLI outputs:

- **Chassis & axles:** gross mass $= 13{,}200\ \mathrm{kg}$, $F_{\text{axle,avg}} = 32.36\ \mathrm{kN}$, $F_{\text{axle,peak}} = 37.22\ \mathrm{kN}$; spine bending stress $= 67.96\ \mathrm{MPa}$ ($19.14\%$ yield utilization), midspan sag $= 12.39\ \mathrm{mm}$ vs. $L_{\text{eff}}/400 = 17.50\ \mathrm{mm}$ (`withinLOver400: true`).
- **Mobility & energy:** $F_{\text{up}} = 23.04\ \mathrm{kN}$, $P_{\text{up,elec}} = 59.54\ \mathrm{kW}$ (`withinTractionMotorPower: true` vs. $60.0\ \mathrm{kW}$), downhill net deceleration $= 1.545\ \mathrm{m/s}^2$, downhill stopping distance $= 1.820\ \mathrm{m}$, estimated $51.43$ cycles/charge.
- **Deck leveling & locks:** $P_{\text{lvl}} = 6.438\ \mathrm{MPa}$, $F_{\text{lat}} = 62.76\ \mathrm{kN}$, $\tau_{\text{lock}} = 17.43\ \mathrm{MPa}$, twist-lock shear $\mathrm{SF} = 10.32$.
- **Headline readout:** `Gross 13.2 t; spine util 0.19; uphill 59.5 kW; twist-lock SF 10.32`.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine carrier01 --json
```

## Exclusions

- 4-axle Ackermann/all-wheel steering tire-scrub kinematics and suspension load equalization.
- Crane-pick dynamic snag loads, deck splice-plate bolt fatigue, and soil rutting terramechanics.
- ISO 3691-4 autonomous carrier certification and physical brake/load tests.
