<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-HYD-001A - hydraulic concept power, force, and thermal screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Scope:** steady-state concept hydraulic power balance, unambiguous delivered pump flow, cylinder force/speed envelope, and separated electric-motor vs hydraulic-oil thermal screen only. **No lift-arm structural FEA is performed**, and all physical pressure, relief, hose, cleanliness, and cooling parameters remain `TBD`.

## Purpose and trace

AN-HYD-001A is linked to [LC-004](../mechanical/load-case-register.csv) only as a partial unreviewed hydraulic screen (explicitly without lift-arm structural FEA). LC-004 remains `TBD`. No hydraulic design input (`DI-HYD-002`, `DI-HYD-003`, `DI-THM-001`), requirement, or hazard is closed.

Verified canonical trace IDs (20 total): `LC-004`, `DI-HYD-P001`, `DI-HYD-001`, `DI-HYD-002`, `DI-HYD-003`, `DI-THM-001`, `SR-005`, `SR-006`, `SR-014`, `SR-015`, `SR-025`, `HZ-003`, `HZ-010`, `HZ-011`, `HZ-019`, `IF-HV-003`, `IF-HYD-001`, `IF-HYD-002`, `IF-HYD-003`, `IF-THM-001`.

Every numeric input in [`examples/analysis/synthetic-hyd001.json`](../../../examples/analysis/synthetic-hyd001.json) is agent-authored, hypothetical, strictly SI (`W`, `Pa`, `m`, `m^3`, `kg/m^3`, `J/(kg*K)`, `degC`, `s`, `1`), not extracted from OpenSCAD, and not owner-supplied.

## Equations and heat separation

1. Electric pump-motor/inverter stage (heat separated from hydraulic oil):
   $P_{\text{shaft}} = \eta_m P_{\text{elec}}$,
   $Q_{\text{motor}} = (1 - \eta_m) P_{\text{elec}}$.
2. Hydraulic pump stage (volumetric efficiency applied exactly once, no double-counting):
   $\eta_{\text{pump}} = \eta_v \eta_{\text{mech}}$,
   $P_{\text{hyd,out}} = \eta_{\text{pump}} P_{\text{shaft}}$,
   $Q_{\text{delivered}} = P_{\text{hyd,out}} / p_{\text{op}}$,
   $Q_{\text{theoretical}} = Q_{\text{delivered}} / \eta_v$,
   $Q_{\text{slip}} = Q_{\text{theoretical}} - Q_{\text{delivered}}$.
   Pump heat into hydraulic oil: $Q_{\text{pump,mech}} = (1 - \eta_{\text{mech}}) P_{\text{shaft}}$, $Q_{\text{pump,vol}} = p_{\text{op}} Q_{\text{slip}} = (1 - \eta_v) \eta_{\text{mech}} P_{\text{shaft}}$, summing to $Q_{\text{pump}} = P_{\text{shaft}} - P_{\text{hyd,out}}$.
3. Valve/line throttling stage:
   $p_{\text{cyl,op}} = p_{\text{op}} - \Delta p_{\text{circuit}}$,
   $P_{\text{cyl,useful}} = p_{\text{cyl,op}} Q_{\text{delivered}}$,
   $Q_{\text{circuit}} = \Delta p_{\text{circuit}} Q_{\text{delivered}}$.
   Total peak hydraulic oil heat load: $Q_{\text{oil,peak}} = Q_{\text{pump}} + Q_{\text{circuit}} = P_{\text{shaft}} - P_{\text{cyl,useful}}$, giving exact power closure $P_{\text{elec}} = Q_{\text{motor}} + Q_{\text{oil,peak}} + P_{\text{cyl,useful}}$.
4. Concept cylinder force and speed envelope ($n$ cylinders, bore $D$, rod $d$, stroke $s$):
   $A_{\text{cap,tot}} = n \frac{\pi}{4} D^2$, $A_{\text{rod,tot}} = n \frac{\pi}{4}(D^2 - d^2)$,
   $F_{\text{ext,op}} = p_{\text{cyl,op}} A_{\text{cap,tot}}$, $F_{\text{ext,stall}} = p_{\text{relief}} A_{\text{cap,tot}}$,
   $v_{\text{ext}} = Q_{\text{delivered}} / A_{\text{cap,tot}}$, $t_{\text{ext}} = s / v_{\text{ext}}$ (and analogously for retract).
5. Lumped oil thermal screen over duty factor $d_{\text{duty}}$ and duration $\Delta t$:
   $Q_{\text{oil,avg}} = d_{\text{duty}} Q_{\text{oil,peak}}$, $C_{\text{oil}} = \rho V c_p$,
   $\Delta T_{\text{adiabatic}} = \frac{Q_{\text{oil,avg}} \Delta t}{C_{\text{oil}}}$,
   $\Delta T_{\text{net}} = \frac{\max(0, Q_{\text{oil,avg}} - Q_{\text{cooler}})\Delta t}{C_{\text{oil}}}$.

## Worked synthetic example

With $P_{\text{elec}} = 10000\ \mathrm{W}$, $\eta_m = 0.88$, $\eta_v = 0.92$, $\eta_{\text{mech}} = 0.90$, $p_{\text{op}} = 18\ \mathrm{MPa}$, $p_{\text{relief}} = 21\ \mathrm{MPa}$, $\Delta p_{\text{circuit}} = 1.5\ \mathrm{MPa}$, $n = 2$ cylinders ($D = 63\ \mathrm{mm}$, $d = 35\ \mathrm{mm}$, $s = 0.60\ \mathrm{m}$), $d_{\text{duty}} = 0.50$, $V = 0.045\ \mathrm{m^3}$, $\rho = 860\ \mathrm{kg/m^3}$, $c_p = 2000\ \mathrm{J/(kg\cdot K)}$, $Q_{\text{cooler}} = 2000\ \mathrm{W}$, $\Delta t = 1800\ \mathrm{s}$:

- $P_{\text{shaft}} = 8800.0\ \mathrm{W}$; separate electric motor heat $Q_{\text{motor}} = 1200.0\ \mathrm{W}$ peak ($600.0\ \mathrm{W}$ duty-averaged).
- $\eta_{\text{pump}} = 0.828$; $P_{\text{hyd,out}} = 7286.4\ \mathrm{W}$; $Q_{\text{delivered}} = 4.048\times 10^{-4}\ \mathrm{m^3/s}$ ($Q_{\text{theoretical}} = 4.400\times 10^{-4}\ \mathrm{m^3/s}$).
- Useful cylinder power $6679.2\ \mathrm{W}$; peak hydraulic oil heat load $2120.8\ \mathrm{W}$ ($880.0 + 633.6 + 607.2\ \mathrm{W}$; $1060.4\ \mathrm{W}$ duty-averaged; $8800.0\ \mathrm{W}$ under full relief stall); `powerClosureResidual_W = 0.0`.
- Paired cylinder extend force: $102.87\ \mathrm{kN}$ operating, $130.92\ \mathrm{kN}$ relief stall; extend stroke time $9.24\ \mathrm{s}$, retract stroke time $6.39\ \mathrm{s}$.
- Oil thermal capacitance $77400\ \mathrm{J/K}$; adiabatic 30 min rise $24.66\ \mathrm{K}$; net heat balance $-939.6\ \mathrm{W}$ with $2000\ \mathrm{W}$ assumed cooler.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hydraulic --json
```

## Exclusions and limitations

Excludes lift-arm structural FEA, pin bearing stress, cylinder rod buckling, valve spool metering, load-holding failure dynamics, hose burst/impulse ratings, cavitation/NPSH, viscosity-temperature variation, and physical validation. `LC-004`, `DI-HYD-002`, `DI-HYD-003`, and `DI-THM-001` remain `TBD`.
