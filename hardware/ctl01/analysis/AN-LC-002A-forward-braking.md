<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-LC-002A - forward braking and dynamic longitudinal load transfer

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Scope:** deterministic two-dimensional rigid-body forward braking kinematics, adhesion utilization screening, and longitudinal normal-load transfer only. This is not a brake certification, stopping-distance compliance claim, stability rating, or fabrication release.

## Purpose and trace

AN-LC-002A is a narrow software-checked concept calculation linked as partial unreviewed evidence to [LC-002](../mechanical/load-case-register.csv). LC-002 remains `TBD`. No safety requirement or hazard is closed.

Verified canonical trace IDs (14 total): `LC-002`, `DI-MASS-001`, `DI-ROC-001`, `DI-SPD-001`, `DI-BRK-001`, `SR-003`, `SR-006`, `HZ-002`, `HZ-005`, `IF-MEC-001`, `IF-MEC-002`, `IF-MEC-003`, `IF-MEC-004`, `IF-HV-002`.

Every numeric input in [`examples/analysis/synthetic-lc002.json`](../../../examples/analysis/synthetic-lc002.json) is agent-authored, hypothetical, in strict SI units (`kg`, `m`, `m/s`, `m/s^2`, `s`, `rad`, `1`), not extracted from OpenSCAD, and not owner-supplied. Speed inputs are strictly in `m/s` with no silent `km/h` conversion.

## Equations and sign conventions

Axes are positive `+x` forward and `+z` upward normal to the rigid planar support line (`rearX_m < frontX_m`, span $L = f - r$). Grade angle $\theta$ is positive nose-uphill and negative nose-downhill, with standard gravity $g = 9.80665\ \mathrm{m/s^2}$.

1. Total mass and combined CG:
   $M = \sum m_i$, $x_{CG} = \frac{\sum m_i x_i}{M}$, $z_{CG} = \frac{\sum m_i z_i}{M}$.
2. Total normal force and static support reactions on grade $\theta$:
   $N = M g \cos\theta$,
   $R_{f,\text{static}} = \frac{N(x_{CG}-r) - M g \sin\theta \cdot z_{CG}}{L}$,
   $R_{r,\text{static}} = \frac{N(f-x_{CG}) + M g \sin\theta \cdot z_{CG}}{L}$.
3. Dynamic load transfer and reactions at supplied deceleration $a > 0$:
   $\Delta N = \frac{M a z_{CG}}{L}$,
   $R_{f,\text{dyn}} = R_{f,\text{static}} + \Delta N$,
   $R_{r,\text{dyn}} = R_{r,\text{static}} - \Delta N$,
   $M_{\text{front,dyn}} = R_{r,\text{dyn}} L$.
4. Adhesion screen (computed separately from supplied deceleration without clamping):
   $F_{\text{brake,req}} = M(a - g\sin\theta)$,
   $F_{\mu,\max} = \mu N$,
   $\eta_{\mu} = F_{\text{brake,req}} / F_{\mu,\max}$,
   $a_{\mu,\max} = g(\mu \cos\theta + \sin\theta)$.
5. Separate kinematic stopping distances:
   At supplied deceleration $a$: $d_{\text{react}} = v_0 t_{\text{react}}$, $d_{\text{brake,sup}} = \frac{v_0^2}{2 a}$, $d_{\text{total,sup}} = d_{\text{react}} + d_{\text{brake,sup}}$.
   At adhesion bound $a_{\mu,\max}$ (when $a_{\mu,\max} > 0$, else `null` with `reason`):
   $d_{\text{brake},\mu} = \frac{v_0^2}{2 a_{\mu,\max}}$, $d_{\text{total},\mu} = d_{\text{react}} + d_{\text{brake},\mu}$.
6. Zero-rear-reaction deceleration bound ($R_{r,\text{dyn}} = 0$):
   $a_{\text{zero-rear}} = g\left(\frac{(f - x_{CG})\cos\theta}{z_{CG}} + \sin\theta\right)$ (reported when positive, else `null` with `reason`).

## Worked synthetic example

With $M = 2020\ \mathrm{kg}$, $x_{CG} = 0.144059\ \mathrm{m}$, $z_{CG} = 0.719802\ \mathrm{m}$, $r = -0.90\ \mathrm{m}$, $f = 0.80\ \mathrm{m}$ ($L = 1.70\ \mathrm{m}$), $\theta = 0\ \mathrm{rad}$, $v_0 = 1.6\ \mathrm{m/s}$, $a = 2.0\ \mathrm{m/s^2}$, $t_{\text{react}} = 0.5\ \mathrm{s}$, $\mu = 0.55$:

- Static reactions: $R_{f,\text{static}} = 12166.01\ \mathrm{N}$, $R_{r,\text{static}} = 7643.42\ \mathrm{N}$ (identical to AN-LC-001A).
- Dynamic load transfer: $\Delta N = 1710.59\ \mathrm{N}$; dynamic reactions: $R_{f,\text{dyn}} = 13876.60\ \mathrm{N}$, $R_{r,\text{dyn}} = 5932.83\ \mathrm{N}$.
- Adhesion screen: $F_{\text{brake,req}} = 4040.0\ \mathrm{N}$, $F_{\mu,\max} = 10895.19\ \mathrm{N}$, `adhesionUtilization` $= 0.3708$, $a_{\mu,\max} = 5.3937\ \mathrm{m/s^2}$.
- Supplied-deceleration stopping distance: $d_{\text{react}} = 0.80\ \mathrm{m}$, $d_{\text{brake,sup}} = 0.64\ \mathrm{m}$, $d_{\text{total,sup}} = 1.44\ \mathrm{m}$ ($t_{\text{total}} = 1.30\ \mathrm{s}$).
- Adhesion-bound stopping distance: $d_{\text{brake},\mu} = 0.2373\ \mathrm{m}$, $d_{\text{total},\mu} = 1.0373\ \mathrm{m}$.
- Zero-rear-reaction deceleration bound: $a_{\text{zero-rear}} = 8.9366\ \mathrm{m/s^2}$.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc002 --json
```

## Exclusions and limitations

Excludes cross-slope lateral load transfer, suspension compliance, track-ground contact distribution, brake actuation lag, brake thermal fade, regenerative power limits, dynamic bounce, structural strength/fatigue, rated operating capacity, and physical validation. All brake architecture decisions (`DI-BRK-001`) and `LC-002` acceptance criteria remain `TBD`.
