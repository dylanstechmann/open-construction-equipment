<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ACR-001A - ACMS-CARRIER-01 4-axle flatbed, twin-spine bending, 15% grade traction/braking, LFP endurance, and hydraulic/twist-lock screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope, mass reconciliation, and SI equations

All inputs are synthetic and strictly SI (`kg`, `m`, `N`, `Pa`, `m/s`, `W`, `s`, `h`, `A`) aligned with `hardware/acms-carrier01/design-inputs.json` (`DI-ACR-*`), `hardware/catalog/equipment-database.json` (`ACMS-CARRIER-01`), `projects/acms01/deep-dives/04-construction-machine-suite-and-site-process.md` (`DD04-MC-06`), and `ENG-C02` / `ACMS-IF-036` (`src/open_construction_equipment/acms_safety_gate.py`).

- **Mass basis reconciliation:** The 14 shared parts in `hardware/catalog/equipment-database.json` sum to $m_{\text{cat}} = 3{,}627.0\ \text{kg}$ (excluding unmodeled bogie steering frames, tires/rims, spring-brake actuators, HV busbars, and cabling). Adding a $2{,}373.0\ \text{kg}$ undercarriage/hardware allowance gives a conservative conceptual tare $m_{\text{tare}} = 6{,}000.0\ \text{kg}$ and loaded gross screening mass $m_{\text{gross}} = m_{\text{tare}} + m_{\text{pay}} = 14{,}000.0\ \text{kg}$ at $m_{\text{pay}} = 8{,}000.0\ \text{kg}$ (`DI-ACR-PAY-001`), matching `DD04-MC-06` in `acms_safety_gate.py`. Lower-bound catalog-sum gross mass ($m_{\text{gross,low}} = 11{,}627.0\ \text{kg}$) is noted alongside for traction sensitivity. Standard gravity $g = 9.80665\ \text{m/s}^2$.

### 1. Four-axle load distribution with CG eccentricity (`LC-ACR-001`)

Four steerable bogie axles sit at longitudinal coordinates $x_i \in \{-5.4,\ -2.0,\ +2.0,\ +5.4\}\ \text{m}$ ($\sum_{j=1}^{4} x_j^2 = 66.32\ \text{m}^2$, outer wheelbase $10.8\ \text{m}$, inner bay $4.0\ \text{m}$) with wheel centerline track $T_w = 2.16\ \text{m}$ ($y = \pm 1.08\ \text{m}$). For total gross weight $W_{\text{gross}} = m_{\text{gross}} g = 137.29\ \text{kN}$ and payload CG eccentricities $e_{x,\text{pay}} = 0.60\ \text{m}$, $e_{y,\text{pay}} = 0.15\ \text{m}$ (yielding system eccentricities $e_x = (m_{\text{pay}}/m_{\text{gross}}) e_{x,\text{pay}} = 0.3429\ \text{m}$ and $e_y = 0.0857\ \text{m}$):

$$R_i = \frac{W_{\text{gross}}}{N_{\text{ax}}} + \frac{W_{\text{gross}}\, e_x\, x_i}{\sum_{j=1}^{N_{\text{ax}}} x_j^2}, \qquad R_{i,L/R} = \frac{R_i}{2}\left(1 \pm \frac{2 e_y}{T_w}\right)$$

- **Axle vertical reactions:** Axle 1 ($-5.4\ \text{m}$): $30.49\ \text{kN}$ ($3{,}109\ \text{kg}$ eq); Axle 2 ($-2.0\ \text{m}$): $32.90\ \text{kN}$ ($3{,}355\ \text{kg}$ eq); Axle 3 ($+2.0\ \text{m}$): $35.74\ \text{kN}$ ($3{,}645\ \text{kg}$ eq); Axle 4 ($+5.4\ \text{m}$): $38.16\ \text{kN}$ ($3{,}891\ \text{kg}$ eq).
- **Peak single-wheel vertical load:** $R_{\max,\text{wheel}} = 20.59\ \text{kN}$ ($2{,}100\ \text{kg}$ eq, minimum wheel $14.04\ \text{kN}$), setting preliminary heavy-industrial tire/hub load-index screening floor before dynamic impact factor $k_{\text{dyn}}$.
- **Static cross-slope rollover screen ($\beta = \arctan(0.05) = 2.86^\circ$):**
  $$\text{SF}_{\text{roll}} = \frac{(T_w / 2 - e_y)\cos\beta}{h_{\text{cg}}\sin\beta}$$
  With tare CG $h_{\text{cg,tare}} = 0.62\ \text{m}$: an $8\ \text{t}$ flat cassette ($h_{\text{cg,pay}} = 1.45\ \text{m} \implies h_{\text{cg}} = 1.094\ \text{m}$) gives $\text{SF}_{\text{roll}} = 18.17$; a tall $5.2\ \text{t}$ SAC-2 utility pod ($2.9\ \text{m}$ tall on $1.1\ \text{m}$ deck, $h_{\text{cg,pay}} = 2.55\ \text{m} \implies h_{\text{cg}} = 1.516\ \text{m}$) gives $\text{SF}_{\text{roll}} = 13.33$ statically (dynamic wind gusts and cornering remain TBD).

### 2. Twin-spine 14 m HSS bending and $L/400$ sag (`LC-ACR-002`)

Twin longitudinal A500 Grade C HSS spine beams ($n_{\text{beam}} = 2$, $h = 280\ \text{mm}$, $b = 180\ \text{mm}$, assumed wall $t = 12.7\ \text{mm}$, $F_y = 345\ \text{MPa}$, $E = 200\ \text{GPa}$):

$$A = b h - (b - 2t)(h - 2t) = 110.39\ \text{cm}^2, \qquad I_x = \frac{b h^3 - (b - 2t)(h - 2t)^3}{12} = 11{,}666.0\ \text{cm}^4, \qquad S_x = \frac{2 I_x}{h} = 833.3\ \text{cm}^3$$

Combined twin-spine stiffness: $I_{\text{tot}} = 2 I_x = 23{,}332.1\ \text{cm}^4$, $S_{\text{tot}} = 2 S_x = 1{,}666.6\ \text{cm}^3$. With dynamic factor $k_{\text{dyn}} = 1.25$ on $8{,}000\ \text{kg}$ payload plus $2{,}100\ \text{kg}$ deck/spine structure over $L_{\text{deck}} = 14.0\ \text{m}$, uniform distributed load $w = k_{\text{dyn}}(m_{\text{pay}} + m_{\text{struct}}) g / L_{\text{deck}} = 8.843\ \text{kN/m}$:

$$M_{\text{ss,UDL}} = \frac{w L^2}{8}, \qquad \sigma_b = \frac{M_{\max}}{S_{\text{tot}}}, \qquad \delta_{\text{ss,UDL}} = \frac{5 w L^4}{384 E I_{\text{tot}}}$$

- **Normal 4-axle mid-span ($L_{\text{mid}} = 4.0\ \text{m}$, axles 2–3, conservative simply-supported UDL):** $M = 17.69\ \text{kN}\cdot\text{m}$, $\sigma_b = 10.61\ \text{MPa}$ ($3.1\%$ of $F_y$), $\delta = 0.63\ \text{mm} \ll L_{\text{mid}}/400 = 10.0\ \text{mm}$.
- **Mid-span $5.2\ \text{t}$ utility pod (point-conservative $P = k_{\text{dyn}} m_{\text{pod}} g = 63.74\ \text{kN}$ at center of $4.0\ \text{m}$ span + self-weight):** $M = 67.42\ \text{kN}\cdot\text{m}$, $\sigma_b = 40.45\ \text{MPa}$ ($11.7\%$ of $F_y$), $\delta = 1.95\ \text{mm} \ll 10.0\ \text{mm}$.
- **End cantilever overhang ($L_{\text{oh}} = 1.6\ \text{m}$ beyond outer axles $\pm 5.4\ \text{m}$ to $\pm 7.0\ \text{m}$):** $M = w L_{\text{oh}}^2 / 2 = 11.32\ \text{kN}\cdot\text{m}$, $\sigma_b = 6.79\ \text{MPa}$ ($2.0\%$ of $F_y$), $\delta = w L_{\text{oh}}^4 / (8 E I_{\text{tot}}) = 0.16\ \text{mm} \ll L_{\text{oh}}/200 = 8.0\ \text{mm}$.
- **Fault / uneven-pad dip-bridging sensitivity:**
  - *Single inner axle unloaded ($L_{\text{bridge}} = 7.4\ \text{m}$):* $M = 60.53\ \text{kN}\cdot\text{m}$, $\sigma_b = 36.32\ \text{MPa}$ ($10.5\%$ of $F_y$), $\delta = 7.40\ \text{mm} \le L/400 = 18.50\ \text{mm}$.
  - *Both inner axles unloaded over site trough ($L_{\text{out}} = 10.8\ \text{m}$):* $M = 128.94\ \text{kN}\cdot\text{m}$, $\sigma_b = 77.37\ \text{MPa}$ ($22.4\%$ of $F_y$), but **$\delta = 33.57\ \text{mm} > L_{\text{out}}/400 = 27.0\ \text{mm}$**. This demonstrates that equalized bogie suspension compliance and site pad crown limits are mandatory design constraints (`DI-ACR-STR-001` TBD).

### 3. 8 km/h and 15% ODD grade traction, downhill stopping (`ENG-C02`), and spring-brake hold (`LC-ACR-003`)

Target travel speed $v = 8.0 / 3.6 = 2.2222\ \text{m/s}$ (`DI-ACR-SPD-001`), ODD maximum grade $G = 0.15$ ($\theta = \arctan(0.15) = 8.531^\circ$, $\sin\theta = 0.14834$, $\cos\theta = 0.98894$, $g\sin\theta = 1.4547\ \text{m/s}^2$), compacted site rolling resistance $C_{rr} = 0.025$, drivetrain efficiency $\eta_{\text{drv}} = 0.85$, wheel radius $r_w = 0.29\ \text{m}$ (`wheel_diameter_mm = 580`), installed nominal traction shaft power $P_{\text{inst}} = 4 \times 15\ \text{kW} = 60.0\ \text{kW}$.

- **Tractive effort and climb power:**
  $$F_{\text{trac}} = m_{\text{gross}} g (\sin\theta + C_{rr}\cos\theta), \qquad P_{\text{mech}} = F_{\text{trac}} v, \qquad P_{\text{elec}} = \frac{P_{\text{mech}}}{\eta_{\text{drv}}}$$
  - *Flat pad ($0\%$ grade, $14\ \text{t}$):* $F_{\text{flat}} = 3.43\ \text{kN}$, $P_{\text{mech}} = 7.63\ \text{kW}$, $P_{\text{elec}} = 8.97\ \text{kW}$.
  - *15% uphill climb ($14\ \text{t}$):* $F_{\text{grade}} = 23.76\ \text{kN}$ ($\mu_{\text{req}} = 0.175$), per-axle torque $T_{\text{axle}} = (F_{\text{grade}}/4) r_w = 1{,}722.6\ \text{N}\cdot\text{m}$, $P_{\text{mech}} = 52.80\ \text{kW}$ ($\le 60\ \text{kW}$ motor shaft rating; $43.85\ \text{kW}$ at $11.63\ \text{t}$ catalog-sum bound), $P_{\text{elec}} = 62.12\ \text{kW}$ DC bus input (limiting continuous DC-bus-capped climb at $60\ \text{kW}$ input to $2.15\ \text{m/s} = 7.73\ \text{km/h}$).
- **15% downhill stopping envelope (`ENG-C02` / `ACMS-IF-036` P-1 T4):**
  With usable clearance $d_{\text{clear}} = 1.20\ \text{m}$ ($1.35\ \text{m}$ zone $- 0.15\ \text{m}$ margin) and safety-chain response time $t_r = 0.10\ \text{s}$:
  $$d_{\text{stop}} = v t_r + \frac{v^2}{2(a_{\text{brk}} - g\sin\theta)}, \qquad a_{\text{brk,req}} = \frac{v^2}{2(d_{\text{clear}} - v t_r)} + g\sin\theta, \qquad \mu_{\text{req}} = \frac{a_{\text{brk,req}}}{g\cos\theta}$$
  - Stopping from $2.2222\ \text{m/s}$ inside $1.20\ \text{m}$ consumes $d_r = 0.222\ \text{m}$ reaction distance and leaves $d_b = 0.978\ \text{m}$ braking distance, requiring **$a_{\text{brk,req}} = 3.980\ \text{m/s}^2$** (**$\mu_{\text{req}} = 0.410$**), which **exceeds** the $3.0\ \text{m/s}^2$ reference brake limit and typical wet compacted-site friction ($\mu \approx 0.25\text{--}0.35$).
  - At $a_{\text{brk}} = 3.0\ \text{m/s}^2$ ($a_{\text{net}} = 1.545\ \text{m/s}^2$), $d_{\text{stop}} = 1.820\ \text{m} > 1.20\ \text{m}$, requiring a grade speed cap $v_{\text{cap}} = -a_{\text{net}} t_r + \sqrt{(a_{\text{net}} t_r)^2 + 2 a_{\text{net}} d_{\text{clear}}} = 1.777\ \text{m/s}$ ($6.40\ \text{km/h}$).
  - On wet site gravel ($\mu = 0.30 \implies a_{\text{brk}} = 2.909\ \text{m/s}^2$, $a_{\text{net}} = 1.455\ \text{m/s}^2$), $d_{\text{stop}} = 1.920\ \text{m}$ and $v_{\text{cap}} = 1.729\ \text{m/s}$ ($6.22\ \text{km/h}$), confirming `ENG-C02` mandates speed caps and expanded detection clearance (`DI-ACR-BRK-001` TBD).
- **Static spring-applied parking hold on 15% grade ($\text{SF}_{\text{hold}} = 2.0$):**
  $$F_{\text{hold}} = \text{SF}_{\text{hold}}\, m_{\text{gross}} g \sin\theta = 40.73\ \text{kN}, \qquad T_{\text{hold,axle}} = \frac{F_{\text{hold}}}{4}\, r_w = 2{,}953.1\ \text{N}\cdot\text{m/axle}$$
  Minimum tire-ground static friction to prevent downhill slide while braked is $\mu_{\text{hold,min}} = \tan\theta = 0.150$ (wheel chocks required on ice/wet clay).

### 4. 40–60 kWh LFP endurance and 96 V DC bus current (`LC-ACR-004`)

Comparing the `40 kWh` `DD04-MC-06` floor ($32.0\ \text{kWh}$ usable at $80\%$ DoD) against the `60 kWh` installed dual-pack configuration (`2x 30 kWh` shared `PART-BAT-LFP-PACK`, $48.0\ \text{kWh}$ usable at $80\%$ DoD, nominal bus $V_{\text{bus}} = 96\ \text{V}$). Reference catalog shuttle cycle (`240 s`, $150\ \text{m}$ loaded outbound at $14\ \text{t}$ + $150\ \text{m}$ empty return at $6\ \text{t}$, $20\ \text{s}$ HPU leveling burst at $6.5\ \text{kW}$ average electrical draw, $0.8\ \text{kW}$ continuous controls/sensing hotel load, conservative zero regeneration):

$$E_{\text{cyc}} = \frac{F_{\text{out}} d_{\text{leg}} + F_{\text{ret}} d_{\text{leg}}}{\eta_{\text{drv}}} + P_{\text{HPU}} t_{\text{HPU}} + P_{\text{hotel}} t_{\text{cyc}}, \qquad t_{\text{endurance}} = \frac{E_{\text{usable}}}{E_{\text{cyc}} / t_{\text{cyc}}}$$

- **Flat site shuttle ($0\%$ grade):** $E_{\text{cyc}} = 329.8\ \text{Wh/cycle}$ ($4.95\ \text{kW}$ cycle average) $\implies$ **`6.47 h` (`97` cycles)** on `40 kWh` floor vs. **`9.70 h` (`145` cycles)** on `60 kWh` dual packs (covering nearly a full 10 h shift without midday swap).
- **3% average outbound ramp ($300\ \text{m}$ round trip, zero regen credited):** $E_{\text{cyc}} = 459.4\ \text{Wh/cycle}$ ($6.89\ \text{kW}$ cycle average) $\implies$ **`4.64 h` (`69` cycles)** on `40 kWh` floor vs. **`6.97 h` (`104` cycles)** on `60 kWh` dual packs.
- **Peak 15% grade DC bus current:** $I_{\text{peak}} = P_{\text{elec}} / V_{\text{bus}} = 62{,}120 / 96 = 647.1\ \text{A}$ ($1.55\text{C}$ on `40 kWh` vs. $1.04\text{C}$ on `60 kWh`, i.e., $323.5\ \text{A}$ per `30 kWh` pack), underscoring heavy busbar/contactor thermal sizing at `96 V`.

### 5. Four-corner hydraulic leveling and 4x twist-lock shear (`LC-ACR-005`)

- **4-corner hydraulic deck leveling ($100\ \text{mm}$ stroke, $m_{\text{lift}} = 1{,}520\ \text{kg deck} + 8{,}000\ \text{kg payload} = 9{,}520\ \text{kg}$):**
  $$F_{\text{cyl,nom}} = \frac{m_{\text{lift}} g}{4} = 23.34\ \text{kN}, \qquad F_{\text{cyl,peak}} = F_{\text{cyl,nom}}\, k_{\text{ecc}}\, k_{\text{dyn}} = 36.24\ \text{kN}\quad (k_{\text{ecc}}=1.35,\ k_{\text{dyn}}=1.15)$$
  For shared `100/55 mm` conceptual cylinders ($A_{\text{bore}} = 78.54\ \text{cm}^2$, $\eta_{\text{cyl}} = 0.88$): $p_{\text{nom}} = 3.38\ \text{MPa}$, $p_{\text{peak}} = 5.24\ \text{MPa}$ (sensitivity for compact `63 mm` bore: $8.51\ \text{MPa}$ nom / $13.21\ \text{MPa}$ peak). Total four-cylinder lift volume $V_{4\text{cyl}} = 4 A_{\text{bore}} s = 3.14\ \text{L}$. Driven by a fixed-displacement `10 kW` HPU sized for $20\ \text{MPa}$ relief ($\eta_{\text{HPU}} = 0.78 \implies Q = 23.40\ \text{L/min}$), full $100\ \text{mm}$ leveling takes $t_{\text{lift}} = 8.06\ \text{s}$ ($12.4\ \text{mm/s}$). Short extended rod ($L_{\text{eff}} = 0.35\ \text{m}$) Euler buckling capacity $P_{\text{cr,rod}} = \pi^2 E I_{\text{rod}} / L_{\text{eff}}^2 = 7{,}238\ \text{kN}$ ($\text{SF} = 199.7$, non-governing).
- **4x positive mechanical twist-lock shear & uplift (`PART-LATCH-MECH-DROP`):**
  Under conservative $0.50g$ hard-stop/impact longitudinal inertia on $8{,}000\ \text{kg}$ payload ($F_{\text{long}} = 39.23\ \text{kN}$) carried conservatively by only $n_{\text{act}} = 2$ leading alloy-4140 latch pins ($d_{\text{pin}} = 40\ \text{mm}$, $A_{\text{pin}} = 12.57\ \text{cm}^2$, $F_y = 655\ \text{MPa}$, $\tau_y = 0.577 F_y = 377.9\ \text{MPa}$):
  $$\tau_{\text{pin}} = \frac{F_{\text{long}}}{n_{\text{act}} A_{\text{pin}}} = 15.61\ \text{MPa}, \qquad \text{SF}_{\text{shear}} = \frac{\tau_y}{\tau_{\text{pin}}} = 24.21$$
  For a $5.2\ \text{t}$ SAC-2 utility pod ($h_{\text{cg,above-deck}} = 1.45\ \text{m}$, lateral lock spacing $2.10\ \text{m}$, $e_y = 0.15\ \text{m}$) subjected to $0.25g$ lateral gust/cornering impulse, overturning moment $M_{\text{ot}} = 18.49\ \text{kN}\cdot\text{m} < M_{\text{rest}} = 45.90\ \text{kN}\cdot\text{m}$ (locks remain in compression; uplift retention and dynamic prying require nonlinear FEA).
- **Steering kinematics note (`LC-ACR-006`):** Ackermann counter-steering across four axles (`±22°` outer, `±9°` inner preview envelope in `cad/acms_carrier01_concept.scad`) and tire scrub torque under `8 t` load remain `TBD` (`DI-ACR-STEER-001`).

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine carrier01 --json
```

## Exclusions

Excludes 3D shell/solid nonlinear chassis FEA, bolted deck-splice prying and fatigue S-N calculations, dynamic multi-axle steering/suspension multibody simulation (`DI-ACR-STEER-001`), brake thermal-fade and wet-mud friction testing (`DI-ACR-BRK-001`), hydraulic hose-burst pressure transients, battery abuse/thermal-runaway propagation testing, road homologation, commercial distribution, and physical validation.
