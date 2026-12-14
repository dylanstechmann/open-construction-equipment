<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-APR-001A - ACMS-PRINTER-01 portal gantry deflection, chain drive, wind overturning, and extrusion power screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope and equations

All inputs are unvalidated synthetic concept assumptions in strict SI units (`kg`, `m`, `N`, `Pa`, `m/s`, `W`, `s`, `h`) aligned with `hardware/acms-printer01/design-inputs.json` (`DI-APR-*`) and `hardware/acms-printer01/mechanical/load-case-register.csv` (`LC-APR-001`..`LC-APR-006`).

1. **X-rail and twin bridge beam bending & deflection vs. `+/-3.0 mm` repeatability budget (`LC-APR-001`, `DI-APR-ACC-001`):**
   - Conceptual overhead X-rail section: rectangular HSS $h = 0.220\ \text{m}$, $b = 0.160\ \text{m}$, $t = 0.0095\ \text{m}$ ($A_{\text{rail}} = 68.59\ \text{cm}^2$, $I_x = 4655.6\ \text{cm}^4$, $S_x = 423.2\ \text{cm}^3$, $w_{\text{rail}} = \rho_s A_{\text{rail}} g = 528.2\ \text{N/m}$, $E = 200\ \text{GPa}$, $F_y = 317\ \text{MPa}$) over span $L_x = 5.60\ \text{m}$.
   - Moving X-bridge + Z-mast + rotary extruder + filled concrete umbilical mass $m_{\text{move}} = 850\ \text{kg}$, dynamic factor $k_{\text{dyn}} = 1.25$, eccentric Z-mast load bias $k_{\text{ecc}} = 1.30$ ($65\% / 35\%$ rail split):
     $$P_{\text{rail,gov}} = \tfrac{1}{2} m_{\text{move}} g \, k_{\text{dyn}} k_{\text{ecc}} = 6.775\ \text{kN}$$
     $$M_{\max} = \frac{P_{\text{rail,gov}} L_x}{4} + \frac{w_{\text{rail}} L_x^2}{8} = 11.56\ \text{kN}\cdot\text{m}, \quad \sigma_b = \frac{M_{\max}}{S_x} = 27.30\ \text{MPa}\ (\text{SF}_y = 11.6)$$
     $$\delta_{\text{rail,nom}} = \frac{(P_{\text{rail,nom}} k_{\text{ecc}}) L_x^3}{48 E I_x} + \frac{5 w_{\text{rail}} L_x^4}{384 E I_x} = 2.856\ \text{mm}, \quad \delta_{\text{rail,gov}} = 3.389\ \text{mm}$$
   - Twin transverse bridge beams ($2 \times \text{HSS}\ 180 \times 120 \times 8.0\ \text{mm}$, span $L_y = 2.82\ \text{m}$, Z-mast/head load $m_z = 320\ \text{kg}$): $\sigma_b = 7.75\ \text{MPa}$, $\delta_{\text{bridge,nom}} = 0.254\ \text{mm}$.
   - **Key screening finding:** Although bending stress is low (`27.3 MPa`), simply supported `220 x 160 mm` X-rail + bridge combined static deflection (`3.110 mm`) already exceeds the `+/-3.0 mm` repeatability budget (`DI-APR-ACC-001`) before accounting for thermal drift ($\Delta L = \alpha L \Delta T = 1.94\ \text{mm}$ over `5-32 C`, `LC-APR-006`) or `2.0 mm` rail-kerb settlement (`ACMS-IF-035`). Moment-resisting knee braces, intermediate stanchions, deeper X-rails, or closed-loop laser-tracker Z-compensation (`ACMS-IF-008`/`009`) remain mandatory `DI-APR-STR-001` closures.

2. **Portal corner column AISC E3 inelastic & Euler buckling screen (`LC-APR-002`):**
   - Four `HSS 180 x 180 x 9.5 mm` corner columns ($H_c = 3.70\ \text{m}$, $A_c = 64.79\ \text{cm}^2$, $r_c = 69.7\ \text{mm}$):
     $$F_e = \frac{\pi^2 E}{(K H_c / r_c)^2}, \quad F_{\text{cr}} = 0.658^{F_y / F_e} F_y \quad \text{for}\ \frac{K H_c}{r_c} \le 4.71\sqrt{\frac{E}{F_y}}$$
   - Braced (`K = 1.0`): $KL/r = 53.1$, $F_{\text{cr}} = 262.3\ \text{MPa}$, $P_{\text{cr}} = 1699.6\ \text{kN}$. Unbraced sway (`K = 2.0`): $KL/r = 106.1$, $F_{\text{cr}} = 148.6\ \text{MPa}$, $P_{\text{cr}} = 963.1\ \text{kN}$.

3. **ANSI-80 X-bridge drive chain tension, acceleration power, and `ACMS-IF-036` stop distance (`LC-APR-003`, `DI-APR-SPD-001`):**
   - Target velocity $v_x = 1.2\ \text{m/s}$, acceleration $a_x = 1.0\ \text{m/s}^2$, UHMWPE friction $\mu = 0.12$ (dusty concept screen), drivetrain efficiency $\eta_{\text{drv}} = 0.80$, chain skew factor $k_{\text{skew}} = 1.25$:
     $$F_x = m_{\text{move}} (\mu g + a_x) = 1000.6 + 850.0 = 1850.6\ \text{N}$$
     $$T_{\text{chain,acc}} = \frac{F_x}{2} k_{\text{skew}} = 1156.6\ \text{N} \quad (\text{SF}_{\text{UTS}} = 55.8\ \text{vs.\ } 64.5\ \text{kN ANSI \#80 UTS})$$
     $$P_{\text{mech}} = F_x v_x = 2.221\ \text{kW}, \quad P_{\text{elec}} = \frac{P_{\text{mech}}}{\eta_{\text{drv}}} = 2.776\ \text{kW} \quad (\text{vs.\ } 11.0\ \text{kW dual } 5.5\ \text{kW VFDs})$$
   - E-stop screen at $t_{\text{react}} = 0.10\ \text{s}$ (`ACMS-IF-036`) and $a_{\text{stop}} = 2.0\ \text{m/s}^2$: $d_{\text{stop}} = v_x t_{\text{react}} + v_x^2 / (2 a_{\text{stop}}) = 0.120 + 0.360 = 0.480\ \text{m} \le 1.20\ \text{m}$ usable clearance (`1.35 m` detection zone minus `0.15 m` margin); physical T4 verification remains TBD.

4. **15 m/s parked wind overturning & baseplate stability screen (`LC-APR-004`, `DI-APR-WND-001`):**
   - Air density $\rho_{\text{air}} = 1.225\ \text{kg/m}^3$, drag coefficient $C_d = 1.6$, broadside projected area $A_w = 5.2\ \text{m}^2$, center of pressure $z_{\text{cp}} = 2.65\ \text{m}$, dry portal mass $m_{\text{frame}} = 3200\ \text{kg}$, column transverse center-to-center spacing $W_{\text{col}} = 2.60\ \text{m}$:
     $$q_w = \tfrac{1}{2} \rho_{\text{air}} v_w^2, \quad F_w = q_w C_d A_w, \quad M_{\text{ot}} = F_w z_{\text{cp}}, \quad M_{\text{stab}} = m_{\text{frame}} g \frac{W_{\text{col}}}{2} = 40.81\ \text{kN}\cdot\text{m}$$
   - At `10 m/s` (`DD04-WX-01` operational print-hold limit): $q_w = 61.3\ \text{Pa}$, $F_w = 509.6\ \text{N}$, $M_{\text{ot}} = 1.35\ \text{kN}\cdot\text{m}$ ($\text{FS}_{\text{ot}} = 30.2$).
   - At `15 m/s` parked gust screen: $q_w = 137.8\ \text{Pa}$, $F_w = 1146.6\ \text{N}$, $M_{\text{ot}} = 3.04\ \text{kN}\cdot\text{m}$ ($\text{FS}_{\text{ot}} = 13.4$, unanchored static gravity margin; storm gusts and anchor pullout require PE wind code check).

5. **5 m^2/h dual-bead volumetric flow & 30 kW peak electrical budget (`LC-APR-005`, `DI-APR-RATE-001`, `DI-APR-PWR-001`):**
   - Target wall rate $R_A = 5.0\ \text{m}^2/\text{h}$ with dual `60 mm` extruded wythe shells ($t_{\text{bead,net}} = 0.120\ \text{m}$, layer height $h_{\text{layer}} = 0.025\ \text{m}$, bead area $A_{\text{bead}} = 1.50 \times 10^{-3}\ \text{m}^2$, mortar density $\rho_{\text{conc}} = 2150\ \text{kg/m}^3$):
     $$Q_{\text{conc}} = R_A t_{\text{bead,net}} = 0.60\ \text{m}^3/\text{h} = 0.167\ \text{L/s}, \quad \dot{m} = \rho_{\text{conc}} Q_{\text{conc}} = 0.358\ \text{kg/s}$$
     $$v_{\text{nozzle}} = \frac{Q_{\text{conc}}}{A_{\text{bead}}} = 0.111\ \text{m/s} \ll 1.2\ \text{m/s}\ \text{max travel}$$
   - Even at full `250 mm` gross shell volume ($Q_{\max} = 1.25\ \text{m}^3/\text{h}$), demand remains `< 7%` of `ACMS-BATCHER-01`'s `20 m^3/h` pump ceiling. Extruder hydraulic/auger power at $\Delta p = 1.5\ \text{MPa}$ ($\eta = 0.65$) is `0.39 kW` (`0.80 kW` at full shell), and peak connected motor/aux sum (`11.0 kW` dual X-drives + `2.2 kW` Z-drive + `5.0 kW` extruder envelope + `3.0 kW` controls/aux = `21.2 kW`) stays below the `30 kW` target (`DI-APR-PWR-001`).

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine printer01 --json
```

## Exclusions

Excludes 3D nonlinear P-Delta and dynamic modal FEA, chain backlash and harmonic print-ripple simulation, cementitious rheology thixotropy and layer-buckling analysis, ASCE 7 / Eurocode 1 gust-effect wind design, geotechnical kerb-foundation FEA, ISO 13849-1 PFHd validation, and physical testing.
