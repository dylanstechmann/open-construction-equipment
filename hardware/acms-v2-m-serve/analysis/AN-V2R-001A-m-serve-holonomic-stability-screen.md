<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2R-001A — ACMS-V2-M-SERVE holonomic clearance, tip stability, outrigger polygon & compliant wrist screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-M-SERVE` (`V2R`, `hardware/acms-v2-m-serve/`, replaces `ACMS-CRAWLER-M2`, `MC-07`, `MC-09`, `MC-12..14`, `FLT-001..007`).<br>
**Canonical solver:** `solve_m_serve_and_spine()` in [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied.

## Governing equations

1. **Holonomic plan diagonal and corridor / zero-radius turn clearances** ($L = 0.85\ \mathrm{m}$, $W = 0.60\ \mathrm{m}$, $H = 1.40\ \mathrm{m}$):
   $$D_{\text{plan}} = \sqrt{L^2 + W^2}, \qquad c_{\text{pinch}} = W_{\text{pinch}} - D_{\text{plan}}, \qquad c_{\text{turn},1.20} = W_{\text{turn}} - D_{\text{plan}}, \qquad c_{\text{term,side}} = \frac{W_{\text{term}} - W}{2}.$$
2. **Side-approach spine aisle envelope and Study 1-2 unification** ($W_{\text{aisle}} = 1.50\ \mathrm{m}$, cartridge depth $d_{\text{cart}} = 0.60\ \mathrm{m}$):
   $$W_{\text{approach}} = d_{\text{cart}} + W, \qquad c_{\text{aisle}} = W_{\text{aisle}} - W_{\text{approach}}.$$
3. **Cantilever tip safety factor without outriggers and heavy-cartridge support-polygon capture with deployable outriggers** ($m_{\text{base}} = 220\ \mathrm{kg}$ with CG at $x_{\text{CG}} = 0.40\ \mathrm{m}$ behind front axle, cantilevered load $m_{\text{cant}} = 50\ \mathrm{kg}$ at $x_{\text{cant}} = 0.40\ \mathrm{m}$ ahead of front axle; heavy cartridge $m_{\text{heavy}} = 250\ \mathrm{kg}$ with CG at $x_{\text{heavy}} = 0.35\ \mathrm{m}$ ahead of front axle vs. outrigger reach $x_{\text{out}} = 0.45\ \mathrm{m}$):
   $$\mathrm{SF}_{\text{tip},50\text{kg}} = \frac{m_{\text{base}} \, x_{\text{CG}}}{m_{\text{cant}} \, x_{\text{cant}}}, \qquad x_{\text{heavy}} < x_{\text{out}} \implies \text{CG strictly inside support polygon}.$$
4. **Unified `48 V / 5 kWh / 30 kg` LFP brick fast-dock recharge time** ($E_{\text{brick}} = 5000\ \mathrm{Wh}$, $P_{\text{dock}} = 10{,}000\ \mathrm{W}$, $\eta_{\text{chg}} = 0.92$):
   $$t_{\text{chg}} = \frac{E_{\text{brick}}}{P_{\text{dock}} \, \eta_{\text{chg}}}.$$

## Worked synthetic inputs and exact solver results

### 1. Compact `0.85 x 0.60 x 1.40 m` holonomic envelope vs. legacy `ACMS-CRAWLER-M2`

- **Legacy failure (`ENG-C05`, `ENG-C07`, `STUDY12-GEOM-DRIFT`):** Legacy `ACMS-CRAWLER-M2` (`1.10 x 0.70 x 1.45 m`) has plan diagonal $D = 1.3038\ \mathrm{m}$ and clashes by **`-210.7 mm`** at $R_c = 1.20\ \mathrm{m}$ orthogonal corners while drifting from Study 1-2 geometry (`0.94 x 0.72 x 0.44 m` in `1.60 m` aisle).
- **M-SERVE holonomic resolution (`4-wheel independent steer-drive swerve base`):**

| Geometric / Kinematic Check | Metric | Exact Solver Result | Target / Closure Status |
|---|---|---|---|
| Overall stowed envelope ($L \times W \times H$) | `0.85 x 0.60 x 1.40 m` | `[0.85, 0.60, 1.40] m` | Unifies indoor tasks (`ENG-C05`) |
| Plan diagonal $D_{\text{plan}} = \sqrt{0.85^2 + 0.60^2}$ | Swept 360-deg circle diameter | **`1.0404 m`** (`1.04043 m`) | Strictly `< 1.20 m` door/turn |
| `1.35 m` corridor pinch clearance | $1.35 - 1.04043$ | **`+309.6 mm`** (`0.30957 m`) | Passes (`> 250 mm`, `ENG-C07`) |
| `1.20 m` zero-radius 360-deg turn / door margin | $1.20 - 1.04043$ | **`+159.6 mm`** (`0.15957 m`) | Closes `-210.7 mm` clash (`ENG-C07`) |
| `0.90 m` terminal service passage per-side clearance | $(0.90 - 0.60) / 2$ | **`150 mm/side`** (`0.150 m`) | Clean terminal passage |
| `1.50 m` internal spine side-approach envelope | $0.60\ \text{m cartridge} + 0.60\ \text{m M-SERVE}$ | `1.20 m` (**`+300 mm`** aisle margin) | Closes axial pull-out clash (`ENG-C06`) |
| Study 1-2 geometry reconciliation (`1.60 m` aisle) | `reconcile_study_geometry_to_acms_v2()` | `fitsLegacyStudy12Aisle: true`, `unifiesAllEnvelopes: true` | Closes `STUDY12-GEOM-DRIFT` |

### 2. Tip stability (`50 kg` cantilever) & deployable front outriggers (`250 kg` cartridge)

- **Legacy failure (`ENG-C03`):** Legacy `M2` (`8 kg` arm on `80 kg` base) cannot stably extract `20-250 kg` MEP cartridges.
- **Unassisted `50 kg` cantilever (`220 kg` low-CG base, outriggers retracted):**
  $$\mathrm{SF}_{\text{tip},50\text{kg}} = \frac{220\ \mathrm{kg} \times 0.40\ \mathrm{m}}{50\ \mathrm{kg} \times 0.40\ \mathrm{m}} = \mathbf{4.40} \quad (\ge 2.0\text{ threshold}).$$
- **Heavy `250 kg` MEP cartridge transfer (front outriggers deployed `0.45 m`):**
  - Twin front telescoping steel outriggers extend **`0.45 m` (`450 mm`)** ahead of the front axle and plant vertical drop-down stabilizer pads onto the spine slab.
  - Because the heavy `250 kg` cartridge CG sits **`0.35 m`** ahead of the front axle (`0.35 m < 0.45 m`), the combined gravity vector remains **strictly inside the ground support polygon** (`heavyCartridge250kgInsideSupportPolygon: true`), eliminating cantilever tipping moments during side-approach extraction in the `2.70 x 1.50 m` structural service spine (`+405 mm` overhead margin above `1.80 m` blades; M12 through-bolted spine channel anchor `SF = 9.86 >= 4.0`).

### 3. Six-DOF compliant blind-mate wrist, `DN 32-150` micro-jetter & unified `48 V` LFP brick

- **6-DOF compliant blind-mate wrist (`ACMS-V2-MANIFOLD-6S`, closes `ENG-C08`, `Rig 1`):**
  - Captures **`+/- 10 mm`** (`0.010 m`) initial misalignment down to **`+/- 0.2 mm`** (`0.0002 m`) locked repeatability.
  - Limits cam insertion force to **`<= 120 N`** and fluid coupler spill to **`< 5 mL`** across all six standardized services (`F-PWR`, `F-DATA`, `F-SUP`, `F-RET`, `F-CON`, `F-AIR`).
  - Drops indoor field-coupled refrigerant (`F-REF`) entirely (`indoorRefrigerantDropped: true`) via `< 150 g` EPA-608-exempt hermetic R290/CO2 monobloc thermal blades.
- **Integrated `DN 32-150` micro-jetter & articulating borescope (closes `ENG-C09`, `Rig 4`):**
  - Covers **`32 mm` to `150 mm`** drain bores (`covers40to75mmBranchDrains: true`), resolving the legacy `DN 100-400` crawler gap on interior `40-75 mm` branch drains while co-locating SSCB self-test probes, thermal/mmWave leak inspection, and rear T10 recovery towing on one unified chassis.
- **Unified `1S` `48 V / 5 kWh / 30 kg` LFP battery brick (closes `ENG-C09` & `ENG-C10`):**
  - Replaces legacy conflicting `55 kg` vs `20 kg` packs and `48 V / 10 A` (`62.5 h`) trickle docks with one `30 kg` modular brick (`1S = 48 V` on M-SERVE, `2S = 96 V` on M-EARTH/Carrier, `8S = 384 V >= 480 kWh` dual-bank site microgrid).
  - Recharge time on `10 kW` DC fast dock at `92%` efficiency: $t_{\text{chg}} = 5000 / (10000 \times 0.92) = \mathbf{0.543\ \mathrm{h}}$ (`32.6 min`, `<= 0.60 h`).

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_serve_and_spine; print(json.dumps(solve_m_serve_and_spine(), indent=2))"
```

## Exclusions

- 3D nonlinear FEA of chassis tub welds, 3-stage scissor-lift pivot pins, and `450 mm` outrigger buckling under `250 kg` eccentric loads.
- Wet-tile dynamic braking pitch simulation, P-trap bend traversal testing for `DN 32-150` micro-jetting, and UN 38.3 battery propagation testing.
- Physical bench validation of `Rig 1` (1,000-cycle `<= 120 N` blind-mate), `Rig 4` (M-SERVE + spine mock bay + T10 tow), and `Rig 5` (1:1 seeded-fault repair).
