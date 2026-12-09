<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-LC-003A - cross-slope and single-drive asymmetric traction fault

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Scope:** quasi-static combined pitch/cross-slope tip-margin screening paired with static asymmetric yaw-moment arithmetic for a single-drive traction fault (supporting signed faulted track forces, including negative locked-drag braking). **Skid-steer track-ground scrub resistance is explicitly excluded.**

## Purpose and trace

AN-LC-003A is a partial unreviewed concept screen linked to [LC-003](../mechanical/load-case-register.csv). LC-003 remains `TBD`. No safety requirement or hazard is closed.

Verified canonical trace IDs (15 total): `LC-003`, `DI-MASS-001`, `DI-ROC-001`, `DI-ENV-W001`, `DI-TRAC-P001`, `DI-DRV-001`, `SR-002`, `SR-004`, `SR-006`, `HZ-001`, `HZ-002`, `HZ-005`, `IF-MEC-001`, `IF-HV-002`, `IF-SAF-002`.

Every numeric input in [`examples/analysis/synthetic-lc003.json`](../../../examples/analysis/synthetic-lc003.json) is agent-authored, hypothetical, strictly SI, not extracted from OpenSCAD, and not owner-supplied.

## Equations and sign conventions

Right-handed chassis frame: `+x` forward, `+y` left, `+z` upward normal to the rigid support plane (`rearX_m < frontX_m`, lateral track support lines at `y = +h_y` and `y = -h_y` with explicit half-span lever arm $h_y = \text{trackSupportHalfSpanY\_m} > 0$). Longitudinal pitch $\theta$ is positive nose-uphill; cross-slope roll $\phi$ is positive left-uphill.

1. Unit-norm body-frame gravity projection on combined slope $(\theta, \phi)$:
   $N = M g \cos\theta \cos\phi$, $F_{g,x} = M g \sin\theta$ (aft), $F_{g,y} = M g \cos\theta \sin\phi$ (downhill toward $-y$).
2. Ground-plane gravity resultant pierce point $(x_R, y_R)$:
   $x_R = x_{CG} - z_{CG} \frac{\sin\theta}{\cos\theta \cos\phi}$,
   $y_R = y_{CG} - z_{CG} \tan\phi$.
3. Static tip-moment margins about the four support edges:
   $B_f = N(f - x_R)$, $B_r = N(x_R - r)$, $B_l = N(h_y - y_R)$, $B_{\text{right}} = N(h_y + y_R)$.
4. Lateral track normal reactions and slide utilization:
   $R_{\text{left}} = \frac{N(h_y + y_R)}{2 h_y}$, $R_{\text{right}} = \frac{N(h_y - y_R)}{2 h_y}$,
   $\eta_{\text{lat}} = \frac{|F_{g,y}|}{\mu_{\text{lat}} N}$.
5. Asymmetric single-drive fault yaw moment (active track at $+h_y$, signed faulted track at $-h_y$, positive $M_z$ counter-clockwise / left turn):
   $F_{x,\text{net}} = F_{\text{active}} + F_{\text{faulted}}$,
   $\Delta F = F_{\text{active}} - F_{\text{faulted}}$,
   $M_z = h_y (F_{\text{faulted}} - F_{\text{active}})$, $|M_z| = h_y |\Delta F|$.
   Negative $F_{\text{faulted}}$ models locked-drag braking on the faulted track, increasing $|M_z|$ beyond a zero-force freewheel fault.

## Worked synthetic example

With $M = 2020\ \mathrm{kg}$, combined CG $(0.144059, -0.004455, 0.719802)\ \mathrm{m}$, $r = -0.90\ \mathrm{m}$, $f = 0.80\ \mathrm{m}$, $h_y = 0.60\ \mathrm{m}$, $\theta = 5^\circ$ ($0.087266\ \mathrm{rad}$), $\phi = 8^\circ$ ($0.139626\ \mathrm{rad}$), $\mu_{\text{lat}} = 0.55$, $F_{\text{active}} = +4500\ \mathrm{N}$, $F_{\text{faulted}} = -1500\ \mathrm{N}$ (`LOCKED_DRAG_BRAKING`):

- Normal ground force $N = 19542.00\ \mathrm{N}$; lateral downhill gravity $F_{g,y} = 2746.45\ \mathrm{N}$; `lateralSlidingUtilization` $= 0.2555$.
- Ground resultant $(x_R, y_R) = (0.080466, -0.105617)\ \mathrm{m}$ (`withinSupportRectangle: true`).
- Lateral track reactions: left uphill $8051.03\ \mathrm{N}$, right downhill $11490.97\ \mathrm{N}$.
- Minimum combined tip moment margin: $9661.23\ \mathrm{N\cdot m}$ (downhill right edge).
- Asymmetric yaw moment: $M_z = 0.60 \times (-1500 - 4500) = -3600.0\ \mathrm{N\cdot m}$ (clockwise toward the faulted/downhill side), with `scrubResistanceExcluded: true`.

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case lc003 --json
```

## Exclusions and limitations

Explicitly excludes **skid-steer track-ground scrub resistance**, transient yaw/roll inertia, coupled steering trajectory, soil shear/grouser slip, fault-detection latency, protective contactor timing, chassis torsion, ROPS/FOPS evaluation, and physical validation. `LC-003` remains `TBD`.
