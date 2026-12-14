<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ABT-001A — ACMS-BATCHER-01 silo column, empty-silo wind, pump power & Bingham hose drop screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-BATCHER-01` (`DD04-MC-11`, `hardware/acms-batcher01/`).<br>
**Synthetic input:** [`examples/analysis/synthetic-acms-batcher01.json`](../../../examples/analysis/synthetic-acms-batcher01.json).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Four-post silo column axial stress, Euler buckling, and baseplate bearing** ($W_{\text{gross}} = (m_{\text{binder}} + m_{\text{tare}}) g$, $P_{\text{col}} = W_{\text{gross}} / N_{\text{col}}$):
   $$\sigma_{\text{col}} = \frac{P_{\text{col}}}{A_{\text{col}}}, \qquad P_{\text{cr,Euler}} = \frac{\pi^2 E I_{\min}}{H_{\text{col}}^2}, \qquad \mathrm{SF}_{\text{Euler}} = \frac{P_{\text{cr,Euler}}}{P_{\text{col}}}, \qquad p_{\text{bear}} = \frac{P_{\text{col}}}{A_{\text{bp}}}.$$
2. **Empty-silo wind overturning** ($F_{\text{wind}} = \tfrac{1}{2} \rho_{\text{air}} v_{\text{gust}}^2 A_{\text{silo}} C_d$):
   $$M_{\text{wind}} = F_{\text{wind}} z_{\text{cg,wind}}, \qquad M_{\text{empty}} = m_{\text{tare}} g b_{\text{half}}, \qquad \mathrm{SF}_{\text{wind,empty}} = \frac{M_{\text{empty}}}{M_{\text{wind}}}.$$
3. **Pump electrical demand and first-order Buckingham-Reiner Bingham plastic hose drop** ($Q = Q_{\text{h}} / 3600$, $v = Q / (\pi R^2)$):
   $$P_{\text{pump,elec}} = \frac{Q P_{\text{disch}}}{\eta_{\text{pump}}}, \qquad P_{\text{conn}} = P_{\text{pump,elec}} + P_{\text{mixer}} + P_{\text{auger}}, \qquad \Delta P_{\text{hose}} = \left(\frac{8 \mu_p v}{R^2} + \frac{8}{3}\frac{\tau_y}{R}\right) L_{\text{hose}}.$$

## Worked synthetic inputs and exact CLI results

Inputs (`examples/analysis/synthetic-acms-batcher01.json`):

- Silo columns & skid: binder capacity $30{,}000\ \mathrm{kg}$, skid + silo tare $6500\ \mathrm{kg}$ ($36.5\ \mathrm{t}$ filled gross), $N_{\text{col}} = 4$ square `HSS 160 x 160 x 9.5 mm` columns, clear height $H_{\text{col}} = 1.42\ \mathrm{m}$ (aligned with `silo_col_h = 1420 mm` in `cad/acms_batcher01_concept.scad`, derived from `silo_flange_z_mm` and `skid_height_mm` in `cad/parameters.scad`), $F_y = 355\ \mathrm{MPa}$, $E = 200\ \mathrm{GPa}$, baseplates $0.1225\ \mathrm{m}^2$ each ($350 \times 350\ \mathrm{mm}$), concrete bearing limit $12.0\ \mathrm{MPa}$.
- Wind overturning: $A_{\text{silo}} = 6.8\ \mathrm{m}^2$, $z_{\text{cg,wind}} = 2.1\ \mathrm{m}$, $v_{\text{gust}} = 28.0\ \mathrm{m/s}$, $\rho_{\text{air}} = 1.225\ \mathrm{kg/m}^3$, $C_d = 1.0$, skid half-width $b_{\text{half}} = 1.1\ \mathrm{m}$.
- Process & pump: $Q_{\text{h}} = 20.0\ \mathrm{m}^3/\mathrm{h}$, discharge pressure $4.5\ \mathrm{MPa}$, $\eta_{\text{pump}} = 0.78$, mixer $11.0\ \mathrm{kW}$, auger & controls $5.5\ \mathrm{kW}$, connected load budget $45.0\ \mathrm{kW}$, delivery hose ID $65\ \mathrm{mm}$ ($R = 0.0325\ \mathrm{m}$), length $25.0\ \mathrm{m}$, mortar plastic viscosity $\mu_p = 25.0\ \mathrm{Pa\cdot s}$, yield stress $\tau_y = 350.0\ \mathrm{Pa}$.

Exact CLI outputs:

- **Silo & columns:** filled gross mass $= 36{,}500\ \mathrm{kg}$, $P_{\text{col}} = 89{,}485.68\ \mathrm{N}$, $\sigma_{\text{col}} = 15.65\ \mathrm{MPa}$ ($4.41\%$ yield utilization), $P_{\text{cr,Euler}} = 21.22\ \mathrm{MN}$ ($\mathrm{SF}_{\text{Euler}} = 237.12$), $p_{\text{bear}} = 730.50\ \mathrm{kPa}$ (`withinConcreteBearingLimit: true` vs. $12\ \mathrm{MPa}$).
- **Empty-silo wind stability:** $F_{\text{wind}} = 3265.36\ \mathrm{N}$, $M_{\text{wind}} = 6857.26\ \mathrm{N\cdot m}$, $M_{\text{empty}} = 70{,}117.55\ \mathrm{N\cdot m}$, $\mathrm{SF}_{\text{wind,empty}} = 10.23$ (`anchorUpliftRequiredOnEmptySilo: false`, uplift $= 0.0\ \mathrm{N}$).
- **Pump power & Bingham hose drop (two budget exceedances surfaced honestly):**
  - $Q = 5.556 \times 10^{-3}\ \mathrm{m}^3/\mathrm{s}$, $P_{\text{pump,hyd}} = 25.00\ \mathrm{kW}$, $P_{\text{pump,elec}} = 32.05\ \mathrm{kW}$, estimated connected load $= 48.55\ \mathrm{kW}$ (`withinConnectedLoadBudget: false` vs. $45.0\ \mathrm{kW}$ target).
  - Mortar mean velocity $= 1.674\ \mathrm{m/s}$, first-order Buckingham-Reiner hose drop $= 8.643\ \mathrm{MPa}$ (`pressureDropWithinPumpDischarge: false` vs. $4.5\ \mathrm{MPa}$ discharge pressure — flagging that larger hose ID, shorter run, lower flow, or lower-viscosity mortar is required).
- **Headline readout:** `Filled gross 36.5 t; col Euler SF 237.1; empty wind SF 10.23; load 48.6 kW`.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine batcher01 --json
```

## Exclusions

- Silo hopper wall Janssen pressure distribution, seismic base shear, and soil bearing tests.
- Mortar thixotropy, pump S-valve pulsation transients, and washout slurry neutralization chemistry.
- Pressure-vessel or ASME/CE equipment certification and physical testing.
