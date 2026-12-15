<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2M-001A — ACMS-V2-MANIFOLD-6S universal 6-service blind-mate manifold screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-MANIFOLD-6S` (`V2M`, `hardware/acms-v2-manifold-6s/`).<br>
**Physics solver source:** [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py) (`solve_m_serve_and_spine()["universal6ServiceManifold"]`).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Contradiction closure (`ENG-C08`)

Legacy ACMS-01 documents mixed 7 coupler families against 6 bench-tested families and a 4-port-plus-condensate plate leaving `F-AIR` and `F-REF` unallocated (`ENG-C08`, `ACMS-IF-011/012`). **ACMS-V2-MANIFOLD-6S** resolves `ENG-C08` architecturally and mechanically by:

1. **Permanently dropping indoor `F-REF`:** Field-broken indoor refrigerant couplings are prohibited (`indoorRefrigerantDropped: true`). Thermal blades use factory-sealed `<150 g` R290/CO2 hermetic monoblocs (`EPA-608` exempt class), transferring heat exclusively through hydronic (`F-SUP`/`F-RET`) and ventilation (`F-AIR`) ports.
2. **Unifying all 6 standardized building services on one `400 x 300 x 140 mm` compliant plate:** `F-PWR` (with first-make / last-break PE ground pin and recessed last-make pilot), `F-DATA`, `F-SUP`, `F-RET`, `F-CON`, and `F-AIR`, plus integral `ACMS-IF-013` commissioning diagnostic test ports and a `120 mL` drained drip tray with leak sensor.

## Governing equations

1. **Tapered alignment-cone capture, non-self-locking unmating ($\tan\theta_c / \mu_c > 1$), insertion self-centering ($\cot\theta_c / \mu_c > 1$), and compliance centering** (`+/-10 mm` -> `+/-0.2 mm`):
   $$\Delta r_{\text{cap}} = \frac{D_{\text{base}} - D_{\text{tip}}}{2}, \qquad \theta_c = \arctan\!\left(\frac{\Delta r_{\text{cap}}}{H_{\text{cone}}}\right), \qquad \frac{\tan\theta_c}{\mu_c} > 1 \text{ (unmate)}, \qquad \frac{\cot\theta_c}{\mu_c} > 1 \text{ (insert)},$$
   $$F_{\text{comp}} = k_{xy}\Delta r, \qquad F_{\text{align}} = F_{\text{comp}}\,\frac{\sin\theta_c + \mu_c \cos\theta_c}{\cos\theta_c - \mu_c \sin\theta_c}.$$
2. **Dual-eccentric cam-lever mechanical advantage and actuation force (`<= 120 N` ceiling)**:
   $$\mathrm{IMA} = \frac{L_{\text{lever}}\,\Delta\phi}{s_{\text{cam}}}, \qquad \mathrm{AMA} = \eta_{\text{cam}}\,\mathrm{IMA}, \qquad F_{\text{lever}} = \frac{F_{\text{axial}}}{\mathrm{AMA}}.$$
3. **Combined flat-face dry-break uncoupling spill (`< 5.0 mL` ceiling)**:
   $$V_{\text{port},i} = \frac{\pi}{4} D_i^2 h_{\text{film}} + V_{\text{seat},i}, \qquad V_{\text{spill}} = V_{\text{SUP}} + V_{\text{RET}} + V_{\text{CON}}.$$
4. **1.5x hydrostatic commissioning proof-pressure thrust and plate bending (`ACMS-IF-013`)**:
   $$F_{\text{proof,hyd}} = P_{\text{proof}}\sum_i \frac{\pi}{4}D_i^2, \qquad M_{\max} = \frac{F_{\text{tot}} L_s}{8}, \qquad \sigma_b = \frac{6 M_{\max}}{b t^2}, \qquad \delta_{\text{mid}} = \frac{F_{\text{tot}} L_s^3}{192 E I}.$$

## Worked synthetic inputs and exact SI results

Aligned parameters from `acms_v2_physics.py` and `hardware/acms-v2-manifold-6s/design-inputs.json`:

- **Envelope & service roster:** `0.40 x 0.30 x 0.14 m` (`400 x 300 x 140 mm`); 6 services `["F-PWR", "F-DATA", "F-SUP", "F-RET", "F-CON", "F-AIR"]`; `indoorRefrigerantDropped = true`; `thermalBladeChargeLimit_g = 150.0 g` (`R290/CO2 hermetic monobloc`).
- **Alignment cones & 6-DOF compliance:** 4x cones with $D_{\text{base}} = 36\ \mathrm{mm}$, $D_{\text{tip}} = 14\ \mathrm{mm}$, $H_{\text{cone}} = 32\ \mathrm{mm}$, dry-lubed friction $\mu_c = 0.15$, elastomer lateral stiffness $k_{xy} = 4.0\ \mathrm{N/mm}$ at $\Delta r = 10.0\ \mathrm{mm}$ (`initialMisalignmentCapture_m = 0.010 m`), H7/g6 root dowel repeatability `lockedRepeatability_m = 0.0002 m` (`+/-0.2 mm`):
  - Radial lead-in capture $\Delta r_{\text{cap}} = 11.00\ \mathrm{mm} \ge 10.0\ \mathrm{mm}$; cone half-angle $\theta_c = 18.97^\circ$; $\tan\theta_c / \mu_c = 0.3438 / 0.15 =$ **$2.29\times$ non-self-locking unmating margin** (prevents taper lock on release) and $\cot\theta_c / \mu_c = 2.909 / 0.15 =$ **$19.4\times$ insertion self-centering margin**.
  - Compliance centering force at full 10 mm offset: $F_{\text{comp}} = 40.0\ \mathrm{N}$; axial cone-ramp insertion load $F_{\text{align}} = 20.82\ \mathrm{N}$.
- **Cam-lever actuation force (`<= 120 N`):** Axial load budget: `F-PWR` $140\ \mathrm{N}$, `F-DATA` $45\ \mathrm{N}$, `F-SUP` + `F-RET` $2 \times 190 = 380\ \mathrm{N}$, `F-CON` $95\ \mathrm{N}$, `F-AIR` DN80 dry EPDM ring $113\ \mathrm{N}$, compliance drag $47\ \mathrm{N}$ $\implies F_{\text{axial}} = 820.0\ \mathrm{N}$. With $L_{\text{lever}} = 170\ \mathrm{mm}$, $s_{\text{cam}} = 14\ \mathrm{mm}$, $\Delta\phi = \pi/2\ \mathrm{rad}$, $\eta_{\text{cam}} = 0.72$:
  - $\mathrm{IMA} = 19.074$, $\mathrm{AMA} = 13.733$, nominal tangential handle force **$F_{\text{lever}} = 59.71\ \mathrm{N} \le 120.0\ \mathrm{N}$** ($\mathrm{SF} = 2.01$). Even at $1.8\times$ 1,000-cycle aged-seal friction, $F_{\text{lever,aged}} = 107.48\ \mathrm{N} \le 120.0\ \mathrm{N}$.
- **First-make ground & hot-unmate sequence:** Cone capture ($32\ \mathrm{mm}$) $\to$ `F-PWR` PE ground first-make ($14\ \mathrm{mm}$, $+6\ \mathrm{mm}$ ahead of power blades) $\to$ wet dry-break flush contact ($10\ \mathrm{mm}$) $\to$ `F-PWR` power blades ($8\ \mathrm{mm}$) $\to$ `F-DATA` + interlock pilot last-make ($3\ \mathrm{mm}$). On unmate, pilot breaks first, tripping the spine SSCB in `<100 us` before power blades part (zero-arc break), while PE ground remains bonded last.
- **Dry-break spill (`< 5.0 mL`):** Interfacial film $h_{\text{film}} = 0.40\ \mathrm{mm}$ plus valve-seat dead pocket ($0.45\ \mathrm{mL}$ per DN20 `F-SUP`/`F-RET`, $0.35\ \mathrm{mL}$ per DN16 `F-CON`):
  - $V_{\text{SUP}} = V_{\text{RET}} = 0.576\ \mathrm{mL}$, $V_{\text{CON}} = 0.430\ \mathrm{mL}$ $\implies$ nominal combined spill **$V_{\text{spill}} = 1.582\ \mathrm{mL} < 5.0\ \mathrm{mL}$** ($3.16\times$ margin; worn-seal $2.5\times$ case $= 3.954\ \mathrm{mL} < 5.0\ \mathrm{mL}$), draining into the integral `120 mL` drip tray with leak sensor.
- **1.5x proof-pressure plate bending (`ACMS-IF-013`):** At $P_{\text{proof}} = 1.5 \times 600\ \mathrm{kPa} = 900\ \mathrm{kPa}$ across 2x DN20 and 1x DN16 bores, hydraulic separation thrust $F_{\text{proof,hyd}} = 746.44\ \mathrm{N}$, total plate load $F_{\text{tot}} = 1566.44\ \mathrm{N}$ across $L_s = 320\ \mathrm{mm}$ on 6061-T6 plate ($b = 300\ \mathrm{mm}$, $t = 18\ \mathrm{mm}$, $F_y = 240\ \mathrm{MPa}$, $E = 69\ \mathrm{GPa}$):
  - $M_{\max} = 62.66\ \mathrm{N\cdot m}$, bending stress $\sigma_b = 3.87\ \mathrm{MPa}$ ($1.61\%$ yield utilization), midspan bow $\delta_{\text{mid}} = 0.0266\ \mathrm{mm} \ll 0.20\ \mathrm{mm}$ lock tolerance.

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_serve_and_spine; print(json.dumps(solve_m_serve_and_spine()['universal6ServiceManifold'], indent=2))"
```

## Exclusions and required physical proof (`Rig 1`)

- Excludes elastomer swell/compression-set aging in chlorinated potable water, galvanic corrosion, 3D FEA local port-ligament stress concentrations, and UL/IEC creepage/dielectric qualification.
- Mandatory physical gate before release: **Rig 1** (`1,000` automated blind-mate cycles across `+/-10 mm` initial offsets verifying `<= 120 N` cam force, `< 5 mL` gravimetric spill, `+/-0.2 mm` locked repeatability, `1.5x` pressure proof, and `500 V DC` insulation check).
