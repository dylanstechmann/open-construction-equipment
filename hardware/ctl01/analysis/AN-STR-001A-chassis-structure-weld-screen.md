<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-STR-001A — OCE-CTL-01 chassis HSS, twin lift-arm boom, fillet weld & bolted joint screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Target design inputs:** `DI-STR-001` and `DI-FST-001` (`hardware/ctl01/design-inputs.json` physical release rows remain `TBD`; `DI-STR-002` ROPS/FOPS remains standards-gated `TBD`).

## Purpose and trace

AN-STR-001A provides a first-order analytical structural sizing screen for twin HSS chassis rails, twin HSS lift-arm booms, perimeter fillet-weld throats (`SR-020` WPS/PQR still `TBD`), and Class 10.9 M16 undercarriage mounting bolt groups (`DI-FST-001` calibrated torques still `TBD`).

Verified canonical trace IDs (19): `LC-001`, `LC-004`, `LC-009`, `LC-010`, `DI-STR-001`, `DI-FST-001`, `DI-MASS-001`, `DI-ROC-001`, `SR-006`, `SR-019`, `SR-020`, `SR-026`, `HZ-003`, `HZ-005`, `HZ-014`, `HZ-020`, `IF-MEC-001`, `IF-MEC-002`, `IF-MEC-005`.

All inputs in [`examples/analysis/synthetic-str001.json`](../../../examples/analysis/synthetic-str001.json) are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. Hollow rectangular HSS section properties ($h_i = h - 2t$, $b_i = b - 2t$):
   $$A = bh - b_i h_i, \qquad I_x = \frac{bh^3 - b_i h_i^3}{12}, \qquad S_x = \frac{2 I_x}{h}, \qquad A_w = 2 t h_i.$$
2. Combined bending and average web shear von Mises stress, with fixed-free cantilever effective length factor $K = 2.0$ for boom Euler buckling:
   $$\sigma_{\text{vm}} = \sqrt{\sigma_b^2 + 3 \tau^2}, \qquad \delta_{\text{tip}} = \frac{F_{\text{arm}} L^3}{3 E I_x}, \qquad P_{\text{cr,Euler}} = \frac{\pi^2 E I_{\min}}{(2 L)^2}.$$
3. Fillet weld throat shear screen ($t_e = \tfrac{\sqrt{2}}{2} a$, allowable $0.30 F_{\text{EXX}}$) and slip-critical bolt preload screen:
   $$\tau_w = \frac{\sqrt{F_{\text{arm}}^2 + P_{\text{ax}}^2}}{t_e L_w}, \qquad F_{\text{slip}} = N_b \mu_s (f_p S_p A_t).$$

## Worked synthetic example

With S355 steel ($f_y = 355\ \mathrm{MPa}$, $E = 200\ \mathrm{GPa}$), twin `HSS 150x100x6.3 mm` chassis rails ($1.65\ \mathrm{m}$ span, $2.0\times$ dynamic gross load), twin `HSS 140x80x6.3 mm` cantilever booms ($1.85\ \mathrm{m}$ reach, $18.5\ \mathrm{kN}$ stall tip force), $6\ \mathrm{mm}$ E70 fillet welds ($360\ \mathrm{mm}$ perimeter), and $8\times$/side Class 10.9 M16 bolts:

- Chassis rails: $\sigma_{\text{vm}} = 89.71\ \mathrm{MPa}$ ($25.3\%$ yield utilization).
- Lift boom: $\sigma_{\text{vm}} = 179.62\ \mathrm{MPa}$ ($50.6\%$ yield utilization), cantilever ($K = 2.0$) Euler buckling critical load $= 392.6\ \mathrm{kN}$ ($\mathrm{SF} = 21.22$), and cantilever tip deflection $= 14.61\ \mathrm{mm}$ ($2.84\times$ the $L/360 = 5.14\ \mathrm{mm}$ stiffness screen — showing that full-stall stiffness, not yield stress, governs section depth or mid-boom cylinder bracing).
- Fillet weld screen: $\tau_w = 13.54\ \mathrm{MPa}$ ($9.4\%$ of $144\ \mathrm{MPa}$ allowable; `wpsPqrStatus: "TBD"`).
- Bolted undercarriage screen: $729.7\ \mathrm{kN}$ per-side clamp force, $218.9\ \mathrm{kN}$ slip capacity vs $17.21\ \mathrm{kN}$ peak traction shear ($12.7\times$ slip factor; `fastenerTorqueStatus: "TBD"`).

## Exact reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment analyze --case str001 --json
```

## Exclusions

Excludes 3D solid/shell FEA, pin-boss stress concentrations, cyclic weld S-N fatigue, WPS/PQR qualification (`SR-020`), calibrated torque-tension tests, ROPS/FOPS evaluation (`DI-STR-002`), and physical proof tests.
