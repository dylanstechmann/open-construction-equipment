<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ELC-001A - 96 V / 30 kWh LFP electrical-thermal screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Scope:** lumped constant-resistance DC pack current (lower stable physical quadratic root), C-rate, adiabatic $I^2 R$ heat screen, exact finite-fraction RC precharge resistor energy, and guarded passive DC-bus bleed discharge time only. **All physical protection settings, fuses, contactors, BMS thresholds, and thermal limits remain `TBD`.**

## Purpose and trace

AN-ELC-001A provides a deterministic concept electrical-thermal screen tracing to the canonical 96 V / 30 kWh LFP architecture registers. It does not claim mechanical battery-mount shock/vibration analysis (`LC-009` remains unlinked and `TBD`) and closes no electrical safety requirement or hazard.

Verified canonical trace IDs (20 total): `DI-BAT-V001`, `DI-BAT-E001`, `DI-BAT-C001`, `DI-TRAC-P001`, `DI-HYD-P001`, `DI-THM-001`, `SR-010`, `SR-011`, `SR-012`, `SR-013`, `SR-025`, `HZ-007`, `HZ-008`, `HZ-009`, `HZ-019`, `IF-HV-001`, `IF-HV-002`, `IF-HV-003`, `IF-HV-004`, `IF-THM-001`.

Every numeric input in [`examples/analysis/synthetic-elc001.json`](../../../examples/analysis/synthetic-elc001.json) is agent-authored, hypothetical, strictly SI (`V`, `J`, `Ohm`, `J/K`, `degC`, `W`, `s`, `F`, `1`), not measured, and not owner-supplied.

## Equations and numerical conventions

1. Pack current under resistive drop ($P = (V_{oc} - I R_{\text{int}}) I$):
   Maximum resistive power transfer limit $P_{\max} = \frac{V_{oc}^2}{4 R_{\text{int}}}$. For $0 \le P \le P_{\max}$, the lower stable physical quadratic root ($V_{\text{term}} \ge V_{oc}/2$) is computed via the cancellation-free form:
   $$I = \frac{2 P}{V_{oc} + \sqrt{V_{oc}^2 - 4 R_{\text{int}} P}},$$
   with $V_{\text{term}} = V_{oc} - I R_{\text{int}}$, $Q_{\text{Joule}} = I^2 R_{\text{int}}$, and $\mathrm{C\text{-}rate} = \frac{3600 I V_{oc}}{E_{\text{nom}}}$.
2. Adiabatic continuous $I^2 R$ thermal screen:
   $\Delta T_{\text{adiabatic}} = \frac{I_{\text{cont}}^2 R_{\text{int}} t_{\text{cont}}}{C_{\text{th}}}$.
3. Exact finite-fraction RC precharge screen ($0 < f < 1$, $\tau_{\text{pre}} = R_{\text{pre}} C_{\text{bus}}$):
   $t_{\text{pre}} = -\tau_{\text{pre}} \ln(1 - f)$,
   $E_{R,\text{pre}} = \frac{1}{2} C_{\text{bus}} V_{oc}^2 f (2 - f)$,
   $E_{C,\text{pre}} = \frac{1}{2} C_{\text{bus}} (f V_{oc})^2$,
   $E_{\text{source}} = C_{\text{bus}} V_{oc}^2 f = E_{R,\text{pre}} + E_{C,\text{pre}}$.
4. Passive DC-bus bleed discharge time ($\tau_{\text{bleed}} = R_{\text{bleed}} C_{\text{bus}}$):
   - If $V_{\text{safe}} \ge V_{\text{init}}$: $t_{\text{bleed}} = 0.0\ \mathrm{s}$ and $E_{\text{bleed}} = 0.0\ \mathrm{J}$ (guarded).
   - If $V_{\text{safe}} < V_{\text{init}}$: $t_{\text{bleed}} = \tau_{\text{bleed}} \ln(V_{\text{init}} / V_{\text{safe}})$ and $E_{\text{bleed}} = \frac{1}{2} C_{\text{bus}} (V_{\text{init}}^2 - V_{\text{safe}}^2)$.

## Worked synthetic example

With $V_{oc} = 96.0\ \mathrm{V}$, $E_{\text{nom}} = 1.08\times 10^8\ \mathrm{J}$ ($30\ \mathrm{kWh}$, $312.5\ \mathrm{Ah}$), $R_{\text{int}} = 0.030\ \Omega$, $C_{\text{th}} = 240000\ \mathrm{J/K}$, $T_{\text{amb}} = 35.0\ ^\circ\mathrm{C}$, $P_{\text{cont}} = 18000\ \mathrm{W}$, $P_{\text{peak}} = 32000\ \mathrm{W}$, $t_{\text{cont}} = 1800\ \mathrm{s}$, $C_{\text{bus}} = 8\ \mathrm{mF}$, $R_{\text{pre}} = 25\ \Omega$, $f = 0.95$, $R_{\text{bleed}} = 2000\ \Omega$, $V_{\text{init}} = 108.0\ \mathrm{V}$, $V_{\text{safe}} = 60.0\ \mathrm{V}$:

- $P_{\max} = 76800.0\ \mathrm{W}$.
- Continuous load: $I_{\text{cont}} = 200.0\ \mathrm{A}$, $V_{\text{term}} = 90.0\ \mathrm{V}$, $Q_{\text{Joule}} = 1200.0\ \mathrm{W}$, C-rate $= 0.64\ \mathrm{h^{-1}}$, efficiency $= 0.9375$.
- Peak load: $I_{\text{peak}} = 377.98\ \mathrm{A}$, $V_{\text{term}} = 84.66\ \mathrm{V}$, $Q_{\text{Joule}} = 4286.06\ \mathrm{W}$, C-rate $= 1.2095\ \mathrm{h^{-1}}$.
- Adiabatic 30 min continuous temperature rise: $\Delta T = 9.0\ \mathrm{K}$ (projected $44.0\ ^\circ\mathrm{C}$).
- Exact finite-fraction precharge: $\tau_{\text{pre}} = 0.20\ \mathrm{s}$, $t_{\text{pre}} = 0.5991\ \mathrm{s}$, $E_{R,\text{pre}} = 36.77184\ \mathrm{J}$, $E_{C,\text{pre}} = 33.26976\ \mathrm{J}$, $E_{\text{source}} = 70.0416\ \mathrm{J}$, peak inrush $3.84\ \mathrm{A}$.
- Passive bleed discharge: $\tau_{\text{bleed}} = 16.0\ \mathrm{s}$, $t_{\text{bleed}} = 9.4046\ \mathrm{s}$, $E_{\text{bleed}} = 32.256\ \mathrm{J}$.
- `protectionSettingsStatus`: `"TBD"`.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case electrical-thermal --json
```

## Exclusions and limitations

Excludes cell-to-cell imbalance, SOC/temperature-dependent OCV and impedance, short-circuit fault current, fuse $I^2 t$ coordination, contactor arc/weld behavior, insulation/creepage/clearance, HVIL timing, BMS firmware, thermal runaway propagation, and physical validation. All physical protection settings remain `TBD`.
