<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-THM-001A — OCE-CTL-01 cooling package & cold-soak ambient envelope screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Target design input:** `DI-THM-001` (`hardware/ctl01/design-inputs.json` physical release row remains `TBD`).

## Purpose and trace

AN-THM-001A establishes a coupled steady-state hot-ambient cooling package conductance (`UA`), cooling air flow, fan parasitic power, 5-minute peak battery burst thermal margin, and `-20 degC -> +5 degC` LFP cold-soak preheat duration screen with `0 degC` lithium-plating charge lockout (`SR-010`, `SR-013`, `SR-025`).

Verified canonical trace IDs (16): `DI-THM-001`, `DI-BAT-V001`, `DI-BAT-E001`, `DI-BAT-C001`, `DI-TRAC-P001`, `DI-HYD-P001`, `SR-010`, `SR-013`, `SR-025`, `HZ-008`, `HZ-019`, `IF-HV-001`, `IF-HV-002`, `IF-HV-003`, `IF-HYD-001`, `IF-THM-001`.

All inputs in [`examples/analysis/synthetic-thm001.json`](../../../examples/analysis/synthetic-thm001.json) are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. Steady-state subsystem cooler conductances using exact log-mean temperature difference (LMTD) against cooling air rising by $\Delta T_{\text{air}} < \min_i(T_{\max,i} - T_{\text{amb,max}})$ and total cooling airflow at $T_{\text{amb,max}}$:
   $$\Delta T_{\text{lm},i} = \frac{\Delta T_{\text{air}}}{\ln\!\left(\frac{T_{\max,i} - T_{\text{amb,max}}}{T_{\max,i} - T_{\text{amb,max}} - \Delta T_{\text{air}}}\right)}, \qquad UA_i = \frac{Q_i}{\Delta T_{\text{lm},i}}, \qquad \dot{m}_{\text{air}} = \frac{\sum Q_i}{c_p \Delta T_{\text{air}}}, \qquad P_{\text{fan,elec}} = \frac{(\dot{m}_{\text{air}}/\rho_{\text{air}}) \Delta P_{\text{fan}}}{\eta_{\text{fan}}}.$$
2. Peak burst adiabatic battery excursion above continuous ceiling:
   $$T_{\text{peak}} = T_{\text{bat,cont}} + \frac{(Q_{\text{bat,peak}} - Q_{\text{bat,cont}}) t_{\text{burst}}}{C_{\text{th,pack}}}.$$
3. Cold-soak pre-charge warmup (lower bound, zero ambient loss):
   $$E_{\text{warm}} = C_{\text{th,pack}} (T_{\text{target}} - T_{\text{amb,min}}), \qquad t_{\text{warm}} = \frac{E_{\text{warm}}}{P_{\text{heater}}}.$$

## Worked synthetic example

With $-20\ ^\circ\mathrm{C}$ to $+40\ ^\circ\mathrm{C}$ ambient envelope, continuous heat loads $1200\ \mathrm{W}$ (battery) $+ 2400\ \mathrm{W}$ (traction drives) $+ 2800\ \mathrm{W}$ (hydraulics) $= 6400\ \mathrm{W}$, ceilings $50 / 65 / 75\ ^\circ\mathrm{C}$, $\Delta T_{\text{air}} = 8\ \mathrm{K}$ (exit air $48\ ^\circ\mathrm{C} < 50\ ^\circ\mathrm{C}$ cell ceiling), $\Delta P_{\text{fan}} = 320\ \mathrm{Pa}$, $\eta_{\text{fan}} = 0.55$, $C_{\text{th,pack}} = 240\ \mathrm{kJ/K}$, and $1500\ \mathrm{W}$ preheat pad:

- Required LMTD cooler conductances: $UA_{\text{bat}} = 241.4\ \mathrm{W/K}$, $UA_{\text{drv}} = 115.7\ \mathrm{W/K}$, $UA_{\text{oil}} = 90.8\ \mathrm{W/K}$.
- Cooling air flow: $0.796\ \mathrm{kg/s}$ ($0.706\ \mathrm{m}^3/\mathrm{s}$); fan electrical parasitic draw $= 410.9\ \mathrm{W}$.
- 5-min peak burst ($4286\ \mathrm{W}$ battery Joule loss): $\Delta T_{\text{burst}} = 3.86\ \mathrm{K} \rightarrow 53.86\ ^\circ\mathrm{C}$ ($+1.14\ \mathrm{K}$ margin below $55\ ^\circ\mathrm{C}$ derate).
- Cold-soak preheat ($-20 \rightarrow +5\ ^\circ\mathrm{C}$): $6.0\ \mathrm{MJ}$ over $4000\ \mathrm{s}$ ($66.7\ \mathrm{min}$), with charge inhibited below $0\ ^\circ\mathrm{C}$.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case thm001 --json
```

## Exclusions

Excludes 3D CFD airflow maldistribution, mud/dust core fouling, solar heating, cell-to-cell thermal gradients, thermal-runaway propagation, altitude derating, and environmental chamber validation.
