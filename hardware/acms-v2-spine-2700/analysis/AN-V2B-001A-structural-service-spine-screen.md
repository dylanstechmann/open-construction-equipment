<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2B-001A — ACMS-V2-SPINE-2700 modular structural service spine screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-SPINE-2700` (`V2B`, `hardware/acms-v2-spine-2700/`).<br>
**Physics solver source:** [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py) (`solve_m_serve_and_spine()["structuralServiceSpine"]`).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Contradiction closures (`ENG-C04`, `ENG-C06`, `ACC-014`, `STUDY12-GEOM-DRIFT`)

Legacy ACMS-01 concepts suffered four interacting geometric and structural blockers: (i) a `-345 mm` ceiling stack clash (`2.10 m` gallery vs. `2.445 m` required stack, `ENG-C04`), (ii) `250 mm` bay recesses cutting `100%` through a `250 mm` concrete exterior wall paired with a `1.70 m` axial cartridge pull-out failing the aisle (`ENG-C06`), (iii) M8 anchors in printed mortar failing at `SF = 1.30 < 2.0` (`ACC-014`), and (iv) Study 1–2 geometry drift (`STUDY12-GEOM-DRIFT`). **ACMS-V2-SPINE-2700** eliminates all four simultaneously using a dedicated `2.40 x 2.20 x 2.70 m` internal steel C-frame service spine module.

## Governing equations

1. **Overhead hoist/cartridge clearance stack (`ENG-C04` closure)**:
   $$\Delta H_{\text{mod}} = H_{\text{spine}} - \left(H_{\text{blade,180}} + H_{\text{hoist+margin}}\right), \qquad \Delta H_{\text{leg}} = H_{\text{spine}} - H_{\text{stack,210}}.$$
2. **Transverse width partition and side-approach aisle margin (`ENG-C06` & `STUDY12-GEOM-DRIFT` closure)**:
   $$W_{\text{total}} = t_{\text{channel}} + D_{\text{bay}} + W_{\text{aisle}}, \qquad W_{\text{recess}} = 0,$$
   $$W_{\text{sweep}} = D_{\text{bay}} + W_{\text{M-SERVE}}, \qquad \Delta W_{\text{aisle}} = W_{\text{aisle}} - W_{\text{sweep}}.$$
3. **Through-bolted M12 Grade 8.8 steel channel anchor tension (`ACC-014` closure)**:
   $$T_{\text{demand}} = \frac{m_{\text{blade}}\,g\,L_{\text{cant}}}{h_{\text{bolt}}}, \qquad \mathrm{SF}_{\text{anchor}} = \frac{T_{\text{cap}}}{T_{\text{demand}}}.$$
4. **Spine vertical steel stanchion (`HSS 100 x 100 x 6 mm`) combined stress and Euler buckling screen**:
   $$\sigma_{\text{comb}} = \frac{P_{\text{ax}}}{A} + \frac{M_{\text{cant}}}{S_x}, \qquad P_{\text{Euler}} = \frac{\pi^2 E I_x}{H_{\text{spine}}^2}, \qquad \delta_{\text{rail}} = \frac{W_{\text{blade}} L_{\text{bay}}^3}{48 E I_x}.$$
5. **Integrated `10 kW` DC fast-charge dock for unified `48 V 5 kWh` battery bricks (`ENG-C10` support)**:
   $$t_{\text{charge}} = \frac{E_{\text{brick}}}{P_{\text{dock}}\,\eta_{\text{chg}}}.$$

## Worked synthetic inputs and exact SI results

Aligned parameters matching `src/open_construction_equipment/acms_v2_physics.py` (`g = 9.80665 m/s^2`, $E = 200\ \mathrm{GPa}$, $F_y = 355\ \mathrm{MPa}$):

- **Envelope & transverse partition (`0 mm` exterior recess):** `2.40 x 2.20 x 2.70 m` module (`overall_length_mm = 2400`, `overall_width_mm = 2200`, `overall_height_mm = 2700`). Transverse width $W_{\text{total}} = 0.10\ \mathrm{m}\ (\text{steel spine channel}) + 0.60\ \mathrm{m}\ (\text{internal MEP bay}) + 1.50\ \mathrm{m}\ (\text{clear aisle}) = 2.20\ \mathrm{m}$ with **`exteriorWallRecess_m = 0.0 m`** (`0 mm` exterior wall penetration).
- **Overhead clearance (`ENG-C04` closed):** With $H_{\text{spine}} = 2.70\ \mathrm{m}$, modular blade height $H_{\text{blade,180}} = 1.80\ \mathrm{m}$, and hoist/rail/clearance stack $H_{\text{hoist+margin}} = 0.495\ \mathrm{m}$ ($0.320\ \mathrm{m}$ rail+trolley $+ 0.175\ \mathrm{m}$ margin):
  - Modular `1.80 m` blades: **$\Delta H_{\text{mod}} = +0.405\ \mathrm{m}\ (+405\ \mathrm{mm})$** (`overheadMarginModular180_m = 0.405`).
  - Legacy `2.10 m` tall cartridges ($2.445\ \mathrm{m}$ required stack): **$\Delta H_{\text{leg}} = +0.255\ \mathrm{m}\ (+255\ \mathrm{mm})$** (`overheadMarginLegacy210_m = 0.255`).
- **Side-approach extraction margin (`ENG-C06` & `STUDY12-GEOM-DRIFT` closed):** `M-SERVE` width $0.60\ \mathrm{m}$ + blade depth $0.60\ \mathrm{m}$ gives $W_{\text{sweep}} = 1.20\ \mathrm{m}$ inside the unobstructed $1.50\ \mathrm{m}$ clear aisle $\implies$ **`+300 mm` aisle clearance margin** (`sideApproachEnvelope_m = 1.20`, `sideApproachAisleMargin_m = 0.300`).
- **Through-bolted M12 Gr 8.8 steel channels (`ACC-014` closed):** For $m_{\text{blade}} = 250\ \mathrm{kg}$ cantilevered at $L_{\text{cant}} = 0.60\ \mathrm{m}$ across $h_{\text{bolt}} = 0.50\ \mathrm{m}$ vertical bolt pitch vs. $T_{\text{cap}} = 29{,}000\ \mathrm{N}$:
  - Upper bolt tension demand: **$T_{\text{demand}} = 2941.995\ \mathrm{N}$**.
  - Anchor safety factor: **$\mathrm{SF}_{\text{anchor}} = 9.857 \approx 9.86 \ge 4.0$** (`meetsAnchorSF4p0: true`), eliminating legacy `SF = 1.30` M8 wall anchors.
- **Steel stanchion structural screen (`HSS 100 x 100 x 6 mm`):** $A = 22.56\ \mathrm{cm}^2$, $I_x = 333.59\ \mathrm{cm}^4$, $S_x = 66.72\ \mathrm{cm}^3$. Under $P_{\text{ax}} = (250 + 400)\,g = 6374.3\ \mathrm{N}$ ($\sigma_{\text{ax}} = 2.83\ \mathrm{MPa}$) and $M_{\text{cant}} = 250\,g\,(0.60) = 1471.0\ \mathrm{N\cdot m}$ ($\sigma_b = 22.05\ \mathrm{MPa}$):
  - Combined stress $\sigma_{\text{comb}} = 24.87\ \mathrm{MPa}$ ($7.01\%$ of $355\ \mathrm{MPa}$ yield); Euler buckling $P_{\text{Euler}} = 903.3\ \mathrm{kN}$ ($\mathrm{SF}_{\text{Euler}} = 141.7$); `1.0 m` rail midspan deflection $\delta_{\text{rail}} = 0.077\ \mathrm{mm}$.
- **Fire compartmentation, active MEP slots & `10 kW` fast dock:** `60 mm` insulated 60-minute hinged bay shutters with intumescent seals + motorized combination fire/smoke damper on `F-AIR` (`ACMS-IF-023`); overhead `48 V / 384 V` Al DC busway strictly `>= 200 mm` above PP-R hydronics; `2%` sloped floor spill trench; Bay 1 `<150 g` R290/CO2 hermetic monobloc thermal+ERV blade slot (`EPA-608` exempt class); Bay 2 self-testing **SSCB** switchgear cartridge + hydronic/water-heater slot + `10 kW` fast-charge dock replenishing a `48 V 5 kWh` (`30 kg`) brick at $\eta = 0.92$ in **$t_{\text{charge}} = 0.543\ \mathrm{h}$** (`brickRechargeTime_h = 0.5435 h <= 0.60 h`).

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_serve_and_spine; print(json.dumps(solve_m_serve_and_spine()['structuralServiceSpine'], indent=2))"
```

## Exclusions and required physical proof (`Rig 4`)

- Excludes 3D seismic response-spectrum FEA for 6-storey V4 spine stacking, accredited 60-minute fire-furnace testing, UL 555S damper listing, UL 489I SSCB short-circuit testing, and UL 60335-2-40 A3 refrigerant compliance.
- Mandatory physical gate before release: **Rig 4** (`2.70 x 1.50 m` full-scale mock bay validating `50–250 kg` `M-SERVE` side-approach swaps, M12 channel static proof load, SSCB self-test, DN 40 drain jetting, and T10 recovery tow).
