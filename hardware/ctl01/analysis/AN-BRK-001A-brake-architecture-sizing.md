<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-BRK-001A — OCE-CTL-01 spring-applied service, parking & emergency brake sizing screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Target design input:** `DI-BRK-001` (`hardware/ctl01/design-inputs.json` physical release row remains `TBD` until qualified/owner sign-off).

## Purpose and trace

AN-BRK-001A closes the analytical engineering sizing gap for `DI-BRK-001` by computing spring-applied fail-safe motor-shaft brake holding and emergency stopping performance on a 15% ODD slope with regenerative braking strictly excluded from static holding (`SR-003`), gearbox mechanical efficiency applied conservatively against available brake torque, and single-brake fault retention reported explicitly.

Verified canonical trace IDs (14): `LC-002`, `LC-003`, `DI-BRK-001`, `DI-MASS-001`, `DI-ROC-001`, `DI-SPD-001`, `SR-002`, `SR-003`, `SR-004`, `HZ-001`, `HZ-002`, `IF-MEC-001`, `IF-HV-002`, `IF-SAF-002`.

All inputs in [`examples/analysis/synthetic-brk001.json`](../../../examples/analysis/synthetic-brk001.json) are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. Downhill grade force and normal load at grade fraction $g_f$ ($\theta = \arctan(g_f)$):
   $$F_{\text{grade}} = m g \sin\theta, \qquad F_N = m g \cos\theta, \qquad F_{\text{adh,max}} = \mu F_N.$$
2. Conservative brake-to-ground static holding force across $N$ motor-shaft brakes (gear ratio $G$, efficiency $\eta_g$, sprocket pitch radius $r_s$), bounded by track-ground adhesion ($F_{\text{adh,max}}$ for all $N$ braked tracks and $\frac{N-1}{N} F_{\text{adh,max}}$ under a single-brake fault):
   $$F_{\text{hold},1} = \frac{T_{\text{stat}} G \eta_g}{r_s}, \qquad \mathrm{SF}_{\text{dual}} = \frac{\min(N F_{\text{hold},1}, F_{\text{adh,max}})}{F_{\text{grade}}}, \qquad \mathrm{SF}_{\text{single-fault}} = \frac{\min((N-1) F_{\text{hold},1}, \frac{N-1}{N} F_{\text{adh,max}})}{F_{\text{grade}}}.$$
3. Downhill mechanical emergency stop (regen excluded, bounded by $F_{\text{adh,max}}$ for dual braking and $\frac{N-1}{N} F_{\text{adh,max}}$ for single-brake fault):
   $$a_{\text{down}} = \frac{\min(N F_{\text{dyn},1}, F_{\text{adh,max}}) - F_{\text{grade}}}{m}, \qquad d_{\text{stop}} = v_0 t_{\text{resp}} + \frac{v_0^2}{2 a_{\text{down}}} \quad (a_{\text{down}} > 0).$$
4. Single-stop energy and adiabatic rotor/disc thermal rise:
   $$E_{\text{stop}} = \tfrac{1}{2} m v_0^2 + F_{\text{grade}} d_{\text{brk}}, \qquad \Delta T_{\text{pad}} = \frac{E_{\text{stop}}}{C_{\text{th}}}.$$

## Worked synthetic example

With $m = 2700\ \mathrm{kg}$, $v_0 = 1.6667\ \mathrm{m/s}$, $g_f = 0.15$, $r_s = 0.165\ \mathrm{m}$, $G = 18$, $\eta_g = 0.92$, $N = 2$ brakes at $65\ \mathrm{N\cdot m}$ static / $55\ \mathrm{N\cdot m}$ dynamic each, $t_{\text{resp}} = 0.10\ \mathrm{s}$, $\mu = 0.65$, and $C_{\text{th}} = 8400\ \mathrm{J/K}$:

- $F_{\text{grade}} = 3927.75\ \mathrm{N}$; required total motor-shaft holding torque $= 39.14\ \mathrm{N\cdot m}$.
- Dual static holding safety factor $= 3.32$ ($\ge 1.5$); single-brake fault static holding safety factor $= 1.66$ ($\ge 1.0$).
- Dual downhill emergency stopping distance $= 0.694\ \mathrm{m}$ ($a_{\text{down}} = 2.634\ \mathrm{m/s}^2$), clearing the $1.20\ \mathrm{m}$ T4 usable zone by $+0.506\ \mathrm{m}$.
- Single-brake fault downhill stop decelerates safely at $0.590\ \mathrm{m/s}^2$ over $2.522\ \mathrm{m}$ (exceeds single-fault T4 clearance; flagged honestly without clamping).
- Single-stop energy $= 5821.2\ \mathrm{J}$ ($\Delta T_{\text{pad}} = 0.693\ \mathrm{K}$).
- `candidateDesignInputStatus`: `PROPOSED_UNREVIEWED_CANDIDATE_TBD_UNRELEASED`.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case brk001 --json
```

## Exclusions

Excludes regenerative braking credit for holding, wet pad contamination fade, thermal soak across repeated stops, brake actuation release dispersion, soil shear deformation, ISO 10265 / ISO 3450 certification, and physical tests.
