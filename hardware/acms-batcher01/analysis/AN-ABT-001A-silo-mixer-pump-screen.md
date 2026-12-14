<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ABT-001A - ACMS-BATCHER-01 silo Janssen pressure, 4-post buckling, concrete pump hydraulics, and 45 kW skid screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope and equations

All inputs are unvalidated synthetic concept assumptions in strict SI units (`kg`, `m`, `N`, `Pa`, `m/s`, `W`, `s`, `h`) aligned with `hardware/acms-batcher01/design-inputs.json` (`DI-ABT-*`) and `hardware/acms-batcher01/mechanical/load-case-register.csv` (`LC-ABT-001`..`LC-ABT-006`).

1. **Binder silo volume reconciliation and Janssen lateral wall pressure (`LC-ABT-001`, `DI-ABT-SILO-001`):**
   - Conceptual on-skid cylindrical + conical day-bin envelope (`silo_diameter_mm = 1700`, $R = 0.85\ \text{m}$, $h_{\text{cyl}} = 1.85\ \text{m}$, $h_{\text{cone}} = 0.80\ \text{m}$, outlet radius $r_{\text{out}} = 0.16\ \text{m}$, bulk dry cementitious binder density $\rho_b = 1300\ \text{kg/m}^3$):
     $$V_{\text{cyl}} = \pi R^2 h_{\text{cyl}} = 4.20\ \text{m}^3, \quad V_{\text{cone}} = \frac{\pi h_{\text{cone}}}{3}\left(R^2 + R r_{\text{out}} + r_{\text{out}}^2\right) = 0.74\ \text{m}^3$$
     $$V_{\text{skid}} = 4.94\ \text{m}^3 \implies m_{\text{day-bin}} = \rho_b V_{\text{skid}} = 6422\ \text{kg}\ (\approx 6.4\ \text{t})$$
   - **Key screening finding:** Storing the full `30,000 kg` (`30 t`) `DD04-MC-11` binder inventory requires $V_{30\text{t}} = 30000 / 1300 = 23.08\ \text{m}^3$. The compact `3.6 m` transportable skid height accommodates an integral `~6.4 t` day-bin shell; full `30 t` site capacity requires either a bolted on-site vertical cylinder extension or an adjacent nurse silo feeding the skid boot (`DI-ABT-STR-001` TBD closure).
   - Janssen horizontal wall pressure with hydraulic radius $R_h = D/4 = 0.425\ \text{m}$, lateral pressure ratio $K_j = 0.45$, wall friction $\mu_w = 0.40$, characteristic depth $z_0 = R_h / (K_j \mu_w) = 2.36\ \text{m}$:
     $$p_{h,\max} = \frac{\rho_b g R_h}{\mu_w} = 13.55\ \text{kPa}, \quad p_h(h_{\text{cyl}}) = p_{h,\max}\left(1 - e^{-h_{\text{cyl}}/z_0}\right) = 7.36\ \text{kPa}$$
     $$\sigma_{\text{hoop,asym}} = \frac{p_{h,\max} R}{t_{\text{shell}}} = 1.92\ \text{MPa}\ \text{for}\ t_{\text{shell}} = 6\ \text{mm}$$

2. **Four-post HSS silo column AISC E3 inelastic & Euler buckling screen (`LC-ABT-002`):**
   - Bounding the structural support columns to the full `30 t` binder target plus `2500 kg` silo shell deadweight ($m_{\text{silo,full}} = 32500\ \text{kg}$), dynamic filling factor $k_{\text{dyn}} = 1.25$, eccentric load factor $k_{\text{ecc}} = 1.15$:
     $$P_{\text{col,stat}} = \frac{m_{\text{silo,full}} g}{4} = 79.71\ \text{kN}, \quad P_{\text{col,gov}} = P_{\text{col,stat}} k_{\text{dyn}} k_{\text{ecc}} = 114.6\ \text{kN}$$
   - Four `HSS 160 x 160 x 9.5 mm` columns ($H_s = 1.42\ \text{m}$, $A_s = 57.19\ \text{cm}^2$, $r_s = 61.6\ \text{mm}$, $E = 200\ \text{GPa}$, $F_y = 317\ \text{MPa}$):
     - Braced (`K = 1.0`): $KL/r = 23.1$, $F_{\text{cr}} = 305.9\ \text{MPa}$, $P_{\text{cr}} = 1749.2\ \text{kN}$ ($\text{SF} = 15.3$).
     - Unbraced sway (`K = 2.0`): $KL/r = 46.1$, $F_{\text{cr}} = 274.7\ \text{MPa}$, $P_{\text{cr}} = 1571.3\ \text{kN}$ ($\text{SF} = 13.7$).

3. **Concrete pump hydraulics (`20 m^3/h`) & `45 kW` connected electrical load budget (`LC-ABT-004`, `LC-ABT-005`, `DI-ABT-PMP-Q001`, `DI-ABT-PWR-001`):**
   - Peak volumetric output $Q_{\text{pump}} = 20.0\ \text{m}^3/\text{h} = 5.556 \times 10^{-3}\ \text{m}^3/\text{s}$ (supplying `ACMS-PRINTER-01`'s `0.60-1.25 m^3/h` demand with substantial turndown or multi-cell headroom).
   - At conceptual line pressure $\Delta p = 2.0\ \text{MPa}$ and overall pump efficiency $\eta_{\text{pump}} = 0.75$:
     $$P_{\text{hyd}} = \Delta p \, Q_{\text{pump}} = 11.11\ \text{kW}, \quad P_{\text{elec,pump}} = \frac{P_{\text{hyd}}}{\eta_{\text{pump}}} = 14.81\ \text{kW}$$
     $$\Delta p_{\max,15\text{kW}} = \frac{15000\,\eta_{\text{pump}}}{Q_{\text{pump}}} = 2.02\ \text{MPa}\ \text{at full}\ 20\ \text{m}^3/\text{h}$$
   - Connected nameplate rollup (`15.0 kW` mixer + `15.0 kW` pump + `5.5 kW` binder auger + `10.0 kW` S-valve HPU = `45.5 kW`) sits `0.5 kW` above the `45.0 kW` service target (`DI-ABT-PWR-001`), confirming that staggered VFD soft-start and continuous duty-factor controls are required.

4. **Skid pad bearing, water/washout mass balance, and empty-skid wind overturning (`LC-ABT-003`, `LC-ABT-006`):**
   - Bounding loaded mass: `30,000 kg` binder + `3,000 kg` process water (`3.0 m^3`) + `2,400 kg` washout slurry (`2.0 m^3` at `1200 kg/m^3`) + `4,500 kg` dry skid/machinery = `39,900 kg`.
   - Average bearing over `4.2 x 2.2 = 9.24 m^2` footprint: $q_{\text{pad,avg}} = m_{\text{full}} g / A_{\text{skid}} = 42.36\ \text{kPa}$ (local concentrated bearing beneath silo columns requires slab punching/bearing FEA).
   - Empty skid (`4500 kg`) under `15 m/s` gust ($C_d = 1.2$, $A_w = 6.5\ \text{m}^2$, $z_{\text{cp}} = 2.2\ \text{m}$, width `2.2 m`): $M_{\text{ot}} = 2.37\ \text{kN}\cdot\text{m}$ vs. $M_{\text{stab}} = 48.56\ \text{kN}\cdot\text{m}$ ($\text{FS}_{\text{ot}} = 20.5$; tall full-`30 t` silo extensions require dedicated wind/seismic overturning analysis).

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine batcher01 --json
```

## Exclusions

Excludes EN 1991-4 / ACI 313 eccentric discharge patch loads, finite-element silo shell buckling, concrete non-Newtonian Herschel-Bulkley pipe friction and pulsation transients, HPU transient oil-cooling loops, geotechnical pad punching-shear FEA, washout settling chemistry, and physical testing.
