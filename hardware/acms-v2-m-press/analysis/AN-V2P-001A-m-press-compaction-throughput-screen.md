<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-V2P-001A — ACMS-V2-M-PRESS dual-cavity 20 MPa macro-block compaction, energy & throughput screen

**Status:** `AGENT_AUTHORED_UNREVIEWED`.<br>
**Acceptance:** `NOT_ASSESSED` | **Review:** `UNREVIEWED` | **Physical validation performed:** `false`.<br>
**Equipment / Package:** `ACMS-V2-M-PRESS` (`V2P`, `hardware/acms-v2-m-press/`).<br>
**Deterministic solver:** `solve_m_press_compaction()` in [`src/open_construction_equipment/acms_v2_physics.py`](../../../src/open_construction_equipment/acms_v2_physics.py).

All inputs are hypothetical, agent-authored SI values; they are not CAD-derived, not measured, and not owner-supplied. This screen documents the analytical closure of `ACMS-BATCHER-01` pumping/washout exceedances (`DI-ABT-BINGHAM-HOSE-EXCEEDED`, `DI-ABT-POWER-EXCEEDED`) and supply contradictions `SUP-C01..03` within the ACMS-V2 Super-Machine architecture.

## Governing equations

1. **Interlocking hollow-core macro-block solid volume, mass, and net compaction area** ($L_b = 0.75\ \mathrm{m}$, $W_b = 0.35\ \mathrm{m}$, $H_b = 0.40\ \mathrm{m}$, void fraction $\phi = 0.35$):
   $$V_{\text{solid}} = L_b W_b H_b (1 - \phi), \qquad m_b = V_{\text{solid}} \rho_{\text{press}}, \qquad A_{\text{net}} = L_b W_b (1 - \phi).$$
2. **20 MPa hyper-compaction ram force per cavity and specific compaction energy** (triangular loose-fill ramp $0 \to F_{\text{cav}}$ over compaction stroke $s$ at overall electro-hydraulic efficiency $\eta_{\text{hyd}}$):
   $$F_{\text{cav}} = P_{\text{comp}} A_{\text{net}}, \qquad E_b = \frac{\tfrac{1}{2} F_{\text{cav}} s}{\eta_{\text{hyd}}}, \qquad e_{\text{comp}} = \frac{E_b / 3.6 \times 10^6}{m_b / 1000}.$$
3. **Dual-cavity throughput and 600 m$^2$ mansion campaign duration** ($N_{\text{cav}} = 2$, cycle time $t_{\text{cyc}} = 30.0\ \mathrm{s}$, mansion pressed block target $M_{\text{mansion}} = 420.0\ \mathrm{t}$):
   $$R_b = N_{\text{cav}} \frac{3600}{t_{\text{cyc}}}, \qquad \dot{M} = \frac{R_b m_b}{1000}, \qquad N_{\text{mansion}} = \left\lceil \frac{1000 M_{\text{mansion}}}{m_b} \right\rceil, \qquad T_{\text{mansion}} = \frac{N_{\text{mansion}}}{R_b}.$$

## Worked synthetic inputs and exact solver outputs

### 1. Interlocking hollow-core macro-block specification

- Block outer dimensions: **`750 x 350 x 400 mm`** ($0.75 \times 0.35 \times 0.40\ \mathrm{m}$, gross volume $V_{\text{gross}} = 0.1050\ \mathrm{m}^3$).
- Vertical hollow-core void fraction: **$\phi = 0.35$ (`35%`)** for vertical post-tensioning strand ducts (`1,860 MPa` recycled EAF PT steel) and cellular mineral insulation infill; solid fraction $1 - \phi = 0.65$.
- Solid volume: $V_{\text{solid}} = 0.06825\ \mathrm{m}^3$.
- Pressed dry density: $\rho_{\text{press}} = 2200.0\ \mathrm{kg/m}^3$.
- Single block mass: **$m_b = 150.15\ \mathrm{kg}$**.
- Hardened steel die tolerance target: **$\pm 0.3\ \mathrm{mm}$ (`0.0003 m`)** supporting dry-stack interlocking courses with a `3 mm` integral lime/silicate burnish.

### 2. 20 MPa compaction force & specific energy

- Net compaction bearing area per cavity: $A_{\text{net}} = 0.75 \times 0.35 \times 0.65 = 0.170625\ \mathrm{m}^2$.
- Compaction pressure: **$P_{\text{comp}} = 20.0\ \mathrm{MPa}$** ($20{,}000{,}000\ \mathrm{Pa}$).
- Peak press force per cavity: **$F_{\text{cav}} = 3{,}412{,}500\ \mathrm{N}$ (`3.4125 MN`)** (closed-loop 4-column tie-rod frame reacts **$6.825\ \mathrm{MN}$** across dual cavities internally).
- Compaction stroke: $s = 0.12\ \mathrm{m}$, overall electro-hydraulic efficiency: $\eta_{\text{hyd}} = 0.75$.
- Compaction electrical energy per block: $E_b = \frac{0.5 \times 3{,}412{,}500 \times 0.12}{0.75} = \mathbf{273{,}000\ \mathrm{J}}$ (`0.07583 kWh/block`).
- Specific compaction energy: **$e_{\text{comp}} = 0.5051\ \mathrm{kWh/t}$ ($\approx 0.51\ \mathrm{kWh/t}$)** (`~18.20 kW` average compaction power at `240 blk/h`, smoothed over the ramp peak by 3 nitrogen piston accumulators).

### 3. Dual-cavity throughput & V2 mansion campaign rollup

| Parameter | Exact solver value | Notes |
|---|---:|---|
| Die cavities ($N_{\text{cav}}$) | `2` | Dual side-by-side cavities in central 4-column H-frame |
| Full press cycle time ($t_{\text{cyc}}$) | `30.0 s` | Fill, compress, dwell, decompress, eject, shuttle |
| Production rate ($R_b$) | **`240.0 blocks/h`** | `120 cycles/h x 2 cavities` |
| Mass throughput ($\dot{M}$) | **`36.04 t/h`** (`36.036 t/h`) | `240 x 150.15 kg / 1000` |
| V2 600 m$^2$ mansion mass target | `420.0 t` | In-situ site mineral earth + ~7% LC3/lime-pozzolan |
| Mansion macro-block count | **`2,798 blocks`** | `ceil(420,000 / 150.15)` |
| Mansion pressing duration | **`11.66 h`** (`11.658 h`) | `2,798 / 240` continuous pressing hours |

### 4. Elimination of wet-printing exceedances (`ACMS-BATCHER-01` & `SUP-C01..03`)

- **Wet mortar hose delivery pressure drop:** **`0.0 MPa`** (`0.0 Pa`, eliminating legacy `ACMS-BATCHER-01` `8.643 MPa` Buckingham-Reiner Bingham plastic exceedance).
- **Alkaline concrete washout sludge:** **`0.0 m^3`** (eliminating the legacy `2.0 m^3` enclosed alkaline settling bay and disposal stream).
- **Inter-layer lift cure hold:** **`0.0 h`** (immediate green dry-stack handling upon `20 MPa` compaction).
- **Inbound haulage reduction (`V2` 600 m$^2$ mansion):** Pressing `420.0 t` of local site-sourced mineral earth (`84.28%` of `498.34 t` total mansion mass) cuts inbound `20 t` gate-limited trucks (`18 t` net payload) from `43` (`DD03` baseline) to `5` (**`8.60x` truck reduction**, `eliminatesBatcher01Exceedances: true`).

## Reproduction

```sh
PYTHONPATH=src python3 -c "import json; from open_construction_equipment.acms_v2_physics import solve_m_press_compaction; print(json.dumps(solve_m_press_compaction(), indent=2))"
```

## Exclusions

- 3D nonlinear FEA of tie-rod thread-root fatigue, crown/bolster bending under eccentric fill, and hardened die-wall hoop stress.
- Soil mineralogy compaction curves, moisture sensitivity tolerances, freeze-thaw/carbonation durability, and physical Rig 2 single-cavity coupon compression testing (`>=15-20 MPa`, `Q20`).
- ASME Section VIII nitrogen accumulator certification, decompression hydraulic shock transients, and ISO 16092-3 press safeguarding qualification.
