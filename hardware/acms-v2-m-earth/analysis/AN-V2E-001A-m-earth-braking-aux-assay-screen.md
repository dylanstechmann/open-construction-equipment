<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2E-001A — ACMS-V2-M-EARTH 3-circuit downhill braking, aux hydraulic/electric PTO, boom stiffness & soil-assay screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-M-EARTH` (`V2E`, `hardware/acms-v2-m-earth/`).<br>
**Deterministic solver:** `solve_m_earth_braking_and_aux()` in [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied. This screen documents the analytical closure of corpus contradictions `ENG-C01` and `ENG-C02` within the ACMS-V2 Super-Machine architecture.

## Governing equations

1. **N-circuit redundant spring-applied braking with single-fault ($N - 1$) survival on downhill grade $G$** ($\theta = \arctan G$, $g = 9.80665\ \mathrm{m/s}^2$, adhesion cap $a_{\text{adh}} = \mu g \cos\theta$, downhill freewheel acceleration during protective latency $t_r$ before clamp engagement):
   $$a_{\text{nom}} = \min(N a_c,\ a_{\text{adh}}), \qquad a_{\text{sf}} = \min((N - 1) a_c,\ a_{\text{adh}}), \qquad v_1 = v + (g \sin\theta)\,t_r,$$
   $$a_{\text{net,sf}} = a_{\text{sf}} - g \sin\theta, \qquad d_{\text{stop,sf}} = v t_r + \frac{1}{2}(g \sin\theta) t_r^2 + \frac{v_1^2}{2 a_{\text{net,sf}}}, \qquad \mu_{\text{req,sf}} = \frac{a_{\text{sf}}}{g \cos\theta}.$$
2. **Auxiliary high-flow hydraulic work circuit and 15 kW electric PTO sizing** ($Q = Q_{\text{L/min}} / 60{,}000$):
   $$P_{\text{hyd}} = Q P_{\text{aux}}, \qquad P_{\text{elec}} = \frac{P_{\text{hyd}}}{\eta_{\text{aux}}}, \qquad P_{\text{PTO}} = 15{,}000\ \mathrm{W}.$$
3. **Twin HSS 180x100x8 mm cantilevered boom tip deflection and static root bending** ($F_{\text{arm}} = m_{\text{ROC}} g / 2$):
   $$\delta_{\text{tip}} = \frac{F_{\text{arm}} L^3}{3 E I_x} \le \frac{L}{360}, \qquad M_{\text{root}} = F_{\text{arm}} L, \qquad \sigma_b = \frac{M_{\text{root}}}{S_x}.$$

## Worked synthetic inputs and exact solver outputs

### 1. Platform capacity and modular 2S LFP battery topology (closing `ENG-C01`)

- Upgraded rated operating capacity: $m_{\text{ROC}} = 900.0\ \mathrm{kg}$ (vs. $500.0\ \mathrm{kg}$ on legacy `OCE-CTL-01`).
- Modular energy bay: `8x 48 V 5 kWh` bricks wired `2S/96 V` traction (`40 kWh`) + `1x 48 V 5 kWh` controls/aux brick = **$45.0\ \mathrm{kWh}$** nominal energy (vs. $30.0\ \mathrm{kWh}$ legacy; each `30 kg` brick top-up charges at a `10 kW` DC fast dock in `0.543 h` at `92%` charger efficiency). Detailed string-balancing / DC-DC bus isolation remains a Phase 1 electrical engineering TBD.
- Replaces legacy `OCE-CTL-01` (upgraded), `MC-01`, `MC-02`, `COMP-01`, and `ROVER-01` for shallow site grading, inline soil assay/crushing, and helical-pile installation; does **not** replace deep excavators (`3.65-8.90 m` deep bunker excavation is handled by `OCE-EXC-DEEP-01`, consistent with `hardware/exc01/README.md`).

### 2. Three-circuit single-fault braking on a 15% downhill grade (closing `ENG-C02`)

Inputs: $G = 0.15$ ($\theta = 0.148890\ \mathrm{rad}$, $g \sin\theta = 1.454723\ \mathrm{m/s}^2$, $g \cos\theta = 9.698153\ \mathrm{m/s}^2$), $N = 3$ independent spring-applied circuits (zero regenerative braking credit), protective response latency $t_r = 0.10\ \mathrm{s}$, track-ground adhesion $\mu = 0.65$ ($a_{\text{adh}} = 6.3038\ \mathrm{m/s}^2$), T4 usable clearance $d_{\text{T4}} = 1.20\ \mathrm{m}$ inside the $1.35\ \mathrm{m}$ detection zone.

| Operating case | Speed $v$ (m/s) | $v_1$ at clamp (m/s) | $a_c$ (m/s$^2$) | $a_{\text{nom}}$ (m/s$^2$) | $a_{\text{sf}}$ (m/s$^2$) | $a_{\text{net,sf}}$ (m/s$^2$) | $d_{\text{stop,nom}}$ (m) | $d_{\text{stop,sf}}$ (m) | $\mu_{\text{req,sf}}$ | Meets $\le 1.20\ \mathrm{m}$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| M-EARTH manual (6 km/h) | `1.67` | `1.8155` | `1.75` | `5.25` | `3.50` | `2.0453` | `0.609` | **`0.980`** (`0.9800`) | `0.3609` | `true` |
| M-EARTH autonomous (4 km/h) | `1.11` | `1.2555` | `1.75` | `5.25` | `3.50` | `2.0453` | `0.326` | **`0.504`** (`0.5036`) | `0.3609` | `true` |
| Shared V2 carrier ref (8 km/h) | `2.22` | `2.3655` | `2.25` | `6.30` | `4.50` | `3.0453` | `0.806` | **`1.148`** (`1.1480`) | `0.4640` | `true` |

- **Contradiction closure (`ENG-C02`):** Eliminates legacy `OCE-CTL-01` single-fault $2.522\ \mathrm{m}$ and legacy `ACMS-CARRIER-01` $1.820\ \mathrm{m}$ downhill T4 overruns (`allMeetT4Clearance1p20m: true`).

### 3. Auxiliary hydraulic work circuit, 15 kW electric PTO & soil-assay / helical-pile implements

- Auxiliary hydraulic flow: $Q_{\text{aux}} = 45.0\ \mathrm{L/min} = 7.50 \times 10^{-4}\ \mathrm{m}^3/\mathrm{s}$ at relief $P_{\text{aux}} = 21.0\ \mathrm{MPa}$ ($21{,}000{,}000\ \mathrm{Pa}$), overall pump-motor efficiency $\eta_{\text{aux}} = 0.85$:
  - Hydraulic work power: $P_{\text{hyd}} = 15{,}750.0\ \mathrm{W}$ (`15.75 kW`).
  - Electrical input power: $P_{\text{elec}} = 18{,}529.41\ \mathrm{W}$ (`18.53 kW`).
- Auxiliary electric PTO: **$P_{\text{PTO}} = 15{,}000.0\ \mathrm{W}$ (`15.0 kW`)** (`supportsRotaryImplements: true`).
- **Integrated mission implements (`soilAssayAndHelicalPileCapable: true`):**
  - Front quick-attach **helical pile driver / rotary earth auger** installing foundation piers (including `V3` buried-bunker `18 MN` aggregate tie-down anchor sites).
  - Rear-mounted **`0.96 m` jaw/hammer soil-assay crusher hopper** with inline **NIR** (moisture and clay mineralogy) and shuttered **XRF** (elemental oxide) screening to grade local excavated mineral earth directly for `ACMS-V2-M-PRESS` `20 MPa` dry compaction.

### 4. Twin HSS 180x100x8 mm cantilevered boom stiffness

- Section: twin rectangular `HSS 180 x 100 x 8.0 mm` ($A = 4.224 \times 10^{-3}\ \mathrm{m}^2$, $I_x = 1.772339 \times 10^{-5}\ \mathrm{m}^4$, $S_x = 1.969266 \times 10^{-4}\ \mathrm{m}^3$, $E = 200\ \mathrm{GPa}$, $F_y = 355\ \mathrm{MPa}$), cantilever length $L = 1.85\ \mathrm{m}$.
- Per-arm tip load at `900 kg` ROC: $F_{\text{arm}} = (900.0 \times 9.80665) / 2 = 4412.99\ \mathrm{N}$.
- Static cantilever tip deflection: **$\delta_{\text{tip}} = 0.002628\ \mathrm{m}$ (`2.628 mm`)** vs. serviceability limit **$L / 360 = 0.005139\ \mathrm{m}$ (`5.139 mm`)** (`withinLOver360: true`, `51.1%` of limit).
- Static root bending moment & stress: $M_{\text{root}} = 8164.04\ \mathrm{N\cdot m}$, $\sigma_b = 41.46\ \mathrm{MPa}$ (`11.68%` of `355 MPa` yield before dynamic digging shock, eccentric piling torsion, or pin-boss stress concentration factors).

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_earth_braking_and_aux; print(json.dumps(solve_m_earth_braking_and_aux(), indent=2))"
```

## Exclusions

- Brake wet-mud fade, thermal soak across repeated emergency stops, and physical `ISO 10265` / `ISO 3450` dynamometer qualification.
- 3D nonlinear FEA of boom pin bosses, weld S-N fatigue, helical-pile refusal shock torsion, and `ISO 14397-1` physical tipping tests.
- Coupled hot-ambient cooling CFD, BMS cell-level thermal runaway testing, and XRF radiation leakage/licensing surveys.
