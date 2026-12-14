<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-HYD-002A — OCE-CTL-01 hydraulic pressure/relief hierarchy, load-holding & hose sizing screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Target design inputs:** `DI-HYD-002` and `DI-HYD-003` (`hardware/ctl01/design-inputs.json` physical release rows remain `TBD`).

## Purpose and trace

AN-HYD-002A complements `AN-HYD-001A` by sizing pump displacement, enforcing the strict pressure/relief hierarchy ($P_{\text{op}} < P_{\text{crack}} < P_{\text{full}} \le P_{\text{hose,wp}}$) and $4{:}1$ hose burst margin, screening suction/pressure/return line velocities and Darcy-Weisbach pressure drops for ISO VG 46 oil, and checking pilot-operated counterbalance load holding plus orifice-bounded hose-burst descent (`SR-005`).

Verified canonical trace IDs (18): `LC-004`, `DI-HYD-001`, `DI-HYD-002`, `DI-HYD-003`, `DI-HYD-P001`, `DI-ROC-001`, `SR-005`, `SR-006`, `SR-011`, `SR-014`, `SR-015`, `HZ-003`, `HZ-010`, `HZ-011`, `IF-HV-003`, `IF-HYD-001`, `IF-HYD-002`, `IF-HYD-003`.

All inputs in [`examples/analysis/synthetic-hyd002.json`](../../../examples/analysis/synthetic-hyd002.json) are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. Pump delivery and geometric displacement at $10\ \mathrm{kW}$ motor envelope (enforcing $\eta_{\text{tot}} \le \eta_v$):
   $$Q = \frac{P_{\text{motor}} \eta_{\text{tot}}}{P_{\text{op}}}, \qquad V_g = \frac{Q}{n \eta_v}.$$
2. Line velocity, Reynolds number, and Darcy-Weisbach drop (laminar $64/\mathrm{Re}$ for $\mathrm{Re} < 2300$, Blasius $0.3164\,\mathrm{Re}^{-0.25}$ otherwise):
   $$v = \frac{4Q}{\pi d^2}, \qquad \mathrm{Re} = \frac{v d}{\nu}, \qquad \Delta P = f \frac{L}{d} \frac{\rho v^2}{2}.$$
3. Counterbalance setting and orifice-bounded hose-burst descent velocity:
   $$P_{\text{cb}} = r_{\text{cb}} P_{\text{load,max}}, \qquad Q_{\text{fault}} = C_d A_o \sqrt{\frac{2 P_{\text{load,max}}}{\rho}}, \qquad v_{\text{desc}} = \frac{Q_{\text{fault}}}{N_{\text{cyl}} \frac{\pi}{4} D_{\text{bore}}^2}.$$

## Worked synthetic example

With $P_{\text{motor}} = 10\ \mathrm{kW}$, $n = 30\ \mathrm{rev/s}$, $\eta_{\text{tot}} = 0.85$, $\eta_v = 0.93$, $P_{\text{op}} = 21\ \mathrm{MPa}$, $P_{\text{crack}} = 23\ \mathrm{MPa}$, $P_{\text{full}} = 25\ \mathrm{MPa}$, $P_{\text{hose,wp}} = 28\ \mathrm{MPa}$, $P_{\text{burst}} = 112\ \mathrm{MPa}$, twin $63/36\ \mathrm{mm}$ cylinders, and ISO VG 46 oil ($\rho = 870\ \mathrm{kg/m}^3$, $\nu = 46\ \mathrm{cSt}$):

- Pump sizing: $Q = 24.29\ \mathrm{L/min}$ ($4.048 \times 10^{-4}\ \mathrm{m}^3/\mathrm{s}$), $V_g = 14.51\ \mathrm{cm}^3/\mathrm{rev}$.
- Hose burst safety factor: $4.48\times$ vs full-flow relief ($4.00\times$ vs working pressure).
- Line velocities (all within $1.2 / 5.0 / 2.5\ \mathrm{m/s}$ guidelines): suction $0.825\ \mathrm{m/s}$, pressure $3.195\ \mathrm{m/s}$, return $1.428\ \mathrm{m/s}$; total line drop $= 114.6\ \mathrm{kPa}$.
- Counterbalance setting $= 21.45\ \mathrm{MPa}$ ($1.55\ \mathrm{MPa}$ below relief crack); bounded orifice descent speed $= 0.242\ \mathrm{m/s}$.
- Cleanliness candidate: `ISO 4406 18/16/13` (unreviewed candidate; `DI-HYD-003` remains `TBD`).

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case hyd002 --json
```

## Exclusions

Excludes water-hammer transients, relief overshoot, cold-start pump NPSH cavitation, impulse hose fatigue, fitting qualification, particle-counter flush sign-off, and physical proof-pressure tests.
