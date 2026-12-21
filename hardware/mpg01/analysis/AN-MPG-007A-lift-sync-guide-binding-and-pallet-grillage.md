<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-007A: Dual-Cylinder Lift Synchronization, Guide-Shoe Binding & Eccentric 4-Wheel Pallet Grillage Screen (OCE-MPG-01)

> **CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`) — NOT FOR FABRICATION, STRUCTURAL RELEASE, OR CERTIFICATION.**
> This note documents AI-assisted personal hobby and engineering research arithmetic implemented in `src/open_construction_equipment/mpg_lift_sync.py` (`oce mpg-lift-sync`). `DI-MPG-HYD-002` and `DI-MPG-STR-001` remain `TBD`, `DI-MPG-PAY-001` remains an unvalidated `target`, `physicalValidationPerformed` is `false`, `fabricationRelease` is `false`, and no PE structural or hydraulic review has been performed.

## 1. Purpose and Traceability

`AN-MPG-007A` deepens `AN-MPG-001A` and `AN-MPG-003A` by modeling three coupled mechanical and hydraulic phenomena explicitly flagged as verification gaps in `hardware/mpg01/`:

- **4-wheel eccentric vehicle pallet grillage (`DI-MPG-PAY-001`, `IF-MPG-MEC-002`, `HZ-MPG-008`):** replaces the symmetric lumped-load assumption with exact 4-wheel static equilibrium and closed-form Euler-Bernoulli stringer bending/deflection across realistic ICE, EV, and curb-hug mispark offsets, plus transverse cross-rib screening.
- **Coupled dual-cylinder hydraulic lift synchronization & guide-shoe binding (`HZ-MPG-005`, `DI-MPG-HYD-002`, `IF-MPG-HYD-001`, `FMEA-MPG-04`):** integrates paired 2:1 reeved cylinder skew via fixed-step RK4 with rotary gear flow-divider slip, ISO VG 46 viscosity scaling (`20 C` to `65 C`), oil bulk-modulus compressibility, coupled post-clearance guide drag, single-side hose-burst CBV transient arrest, and the geometric self-locking drawer-jam criterion.
- **Bolted wheel-chock roll-over retention (`HZ-MPG-008`, `IF-MPG-MEC-003`, `SR-MPG-005`):** evaluates rigid-wheel climb thresholds across compact, sedan/EV, and SUV tire radii on skewed decks against shuttle braking, `LC-MPG-008` seismic (`0.25 g`), and `AN-MPG-005A` `1.5x` runaway hard-stop crash deceleration (`~0.592 g`), plus `2x M12 Class 8.8` bolt shear.

All canonical vehicle mass (`2200 kg`), pallet steel mass (`380 kg`), dynamic factor (`1.25`), scalar eccentric factor (`1.15`), pallet span (`4.90 m`), stringer inertia/modulus (`1.6e-5 m^4`, `1.78e-4 m^3`), 2:1 cylinder geometry (`100/55 mm`, `1.025 m` cylinder stroke -> `2.05 m` lift stroke, `0.085 m/s`), and latch air gap (`15 mm`) are loaded live from `examples/analysis/synthetic-mpg001.json` and synchronized with `hardware/mpg01/cad/parameters.scad`.

## 2. Governing SI Equations

### 2.1 Exact 4-Wheel Transverse Distribution & Simply-Supported Stringer Superposition

For a vehicle of mass $m_v$ with front axle fraction $f_F$, wheelbase $L_{wb}$, track width $T_w$, lateral offset $\Delta x$, and longitudinal offset $\Delta y$ on a pallet of span $L = 4.90\text{ m}$ and side-stringer center spacing $W_s = 2.145\text{ m}$:

- Axle coordinates along the span: $y_R = L/2 + \Delta y - L_{wb}/2$ and $y_F = L/2 + \Delta y + L_{wb}/2$.
- Transverse tire coordinates: $x_L = \Delta x - T_w/2$ and $x_R = \Delta x + T_w/2$.
- Each tire load transfers to the right (`+W_s/2`) and left (`-W_s/2`) curb-integrated stringers via $\text{frac}_R(x) = \frac{1}{2} + x/W_s$ and $\text{frac}_L(x) = \frac{1}{2} - x/W_s$, satisfying exact transverse force and moment balance.
- Each side stringer ($I_{\text{side}} = I_{\text{total}}/2 = 8.0 \times 10^{-6}\text{ m}^4$, $S_{\text{side}} = S_{\text{total}}/2 = 8.9 \times 10^{-5}\text{ m}^3$) is solved exactly under two dynamic point loads $(P_1 \text{ at } a_1, P_2 \text{ at } a_2)$ plus uniform steel self-weight $w_{\text{self}} = \frac{m_{\text{pal}} g k_d}{2 L}$:
  - For a point load $P$ at $a$ ($b = L - a$), exact downward deflection is $\delta(y) = \frac{P b y}{6 E I L}(L^2 - b^2 - y^2)$ for $y \le a$ and symmetrically $\frac{P a (L-y)}{6 E I L}(L^2 - a^2 - (L-y)^2)$ for $y \ge a$; uniform load adds $\frac{w y}{24 E I}(L^3 - 2 L y^2 + y^3)$.
  - Global maximum deflection $\delta_{\max}$ is located to machine precision via 64-iteration bisection on $\delta'(y) = 0$.
- Cross-checking the symmetric lumped case against `AN-MPG-001A`'s closed-form formula $\delta_{\text{mid}} = \frac{P a (3L^2 - 4a^2)}{24 E I}$ achieves `< 1e-11` relative error.

### 2.2 Dual-Cylinder Hydraulic Synchronization ODE & Drawer-Jam Criterion

1. **ISO VG 46 viscosity & laminar bypass leakage:**
   - $\nu(T_C) = 46.0 \exp\!\left(3450 \left(\frac{1}{T_C + 273.15} - \frac{1}{313.15}\right)\right)\text{ cSt}$.
   - Inter-port rotor bypass slip scales inversely with kinematic viscosity: $Q_{\text{slip}} = C_{\text{leak,ref}} (\nu_{\text{ref}} / \nu(T)) (P_{\text{heavy}} - P_{\text{light}})$.
2. **Fluid bulk-modulus elastic differential compression:**
   - $\Delta z_{\text{bulk},i} = r_{\text{reeve}} \frac{P_i}{\beta_{\text{eff}}} \frac{A_b z_{c,i} + V_{\text{hose}}}{A_b}$ with $\beta_{\text{eff}} = 1.2\text{ GPa}$, $V_{\text{hose}} = 1.5\text{ L}$.
3. **Passive clearance & coupled guide-shoe drag:**
   - Across clear bay width $W_{\text{guide}} = 2.42\text{ m}$ and shoe vertical spacing $H_{\text{shoe}} = 0.90\text{ m}$ with $c = 3.0\text{ mm}$ radial clearance per side, free skew before shoe contact is $\Delta z_{\text{free}} = 2 c W_{\text{guide}} / H_{\text{shoe}} = 16.13\text{ mm}$. Beyond $\Delta z_{\text{free}}$, lateral racking reaction loads the shoes and induces vertical friction drag $F_{\text{drag}} = 2 \mu_{\text{guide}} N_{\text{shoe}}$ feeding back into $\Delta P$.
4. **Geometric self-locking / drawer-jam boundary:**
   - Unconditional single-sided mechanical wedging occurs when the binding index satisfies $B = \frac{\mu_{\text{guide}} W_{\text{guide}}}{H_{\text{shoe}}} \ge 1.0$, defining critical minimum shoe height $H_{\text{shoe,crit}} = \mu_{\text{guide}} W_{\text{guide}}$. At $H_{\text{shoe}} = 0.90\text{ m}$, even a seized roller sliding dry on steel ($\mu = 0.30$) yields $B = 0.807 < 1.0$ (non-locking), whereas a short $0.30\text{ m}$ carriage self-locks ($B = 2.420$).
5. **Single-side hose-burst transient:**
   - Combines conservative $40\text{ ms}$ CBV seating free drop ($\frac{1}{2} g t_{\text{cbv}}^2$), opposite-cylinder `AN-MPG-005A` `89 ms` lift stop overtravel, and `15 mm` bounded $0.028\text{ m/s}$ descent onto the `LC-MPG-007` drop-latch pawls, checking remaining overlap against the `80 mm` pawl nose.

### 2.3 Vehicle Wheel-Chock Roll-Over Retention

For a neutral-parked free wheel of radius $R$ resting against a rigid stop of height $h$ on a deck tilted downhill by $\alpha$:

- Contact angle $\beta = \arccos(1 - h / R)$ with $\tan\beta = \sqrt{2 R h - h^2} / (R - h)$.
- Incipient global-horizontal roll-over acceleration (seismic): $a_{\text{horiz,crit}} / g = \tan(\beta - \alpha)$.
- Incipient deck-parallel roll-over acceleration (shuttle braking / runaway hard-stop crash): $a_{\text{deck,crit}} / g = \cos\alpha \tan\beta - \sin\alpha$.
- Peak crash deceleration $a_{\text{crash}}$ is synced directly to `AN-MPG-005A`'s `1.5x` runaway kinetic energy over the `25 mm` elastomer buffer (`70%` efficiency) plus `2.2 kW` shuttle motor stall thrust (`~14.97 kN / 2580 kg = 0.592 g`).

## 3. Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment mpg-lift-sync \
  --output-dir builds/analysis/mpg-lift-sync
```

Outputs written atomically to `builds/analysis/mpg-lift-sync/`:
- `result.json` (validated against `schemas/mpg-lift-sync-result.schema.json`)
- `DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg` (pure-ASCII 3-panel drawing)

## 4. Explicit Limitations and Exclusions

- All inputs and thresholds are synthetic concept baselines pending owner and qualified PE review.
- Deck grillage excludes 3D plate buckling, welded-corner torsional rigidity, and fatigue life.
- Hydraulic sync ODE excludes valve-spool inertial dynamics, air entrainment hysteresis, and supplier bench flow-divider leakage curves.
- Wheel-chock retention treats the tire and stop as rigid bodies without tire sidewall flattening or wet/icy slip mechanics.
- Passing this deterministic software screen never authorizes fabrication, energization, lifting, or certification.
