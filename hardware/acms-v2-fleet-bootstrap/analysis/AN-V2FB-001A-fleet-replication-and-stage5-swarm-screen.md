# Engineering Calculation Screen Note: AN-V2FB-001A -- Exponential Self-Replication, 365-Day Storm Dispatch & Stage 5 Maintenance Swarm

Status: `AGENT_AUTHORED_UNREVIEWED` | `acceptanceStatus: NOT_ASSESSED` | `physicalValidationPerformed: false` | Evidence grade: `C/D` (analytical screening only; ZERO CapEx/mortgage modeling).

## 1. Machine-Makes-Machine Mass & Energy Closure (Explicit OEM Boundary)

Rather than assuming a containerized hub fabricates silicon semiconductor wafers or precision hydraulic piston pumps from scratch, every machine and regional hub is partitioned cleanly into **hub-made structural/thermal/glass/Al/polymer mass** (Cells `C1..C5`) and **compact purchased OEM precision cores**:

- **1 Site Machine Crew (`40.82 t` total):**
  - `M-EARTH` (`4.20 t`): `3.30 t` hub-made (`15.8 MWh`) + `0.90 t` OEM.
  - `M-PRESS` (`11.80 t`): `10.40 t` hub-made (`49.9 MWh`) + `1.40 t` OEM.
  - `M-SET` (`8.60 t`): `7.10 t` hub-made (`34.1 MWh`) + `1.50 t` OEM.
  - `M-SERVE` (`0.22 t`): `0.14 t` hub-made (`0.8 MWh`) + `0.08 t` OEM.
  - `5x ISO Pods + 2x Electric Pod Haulers` (`16.00 t`): `13.92 t` hub-made (`67.4 MWh`) + `2.08 t` OEM.
  - **Crew Total:** **`34.86 t` (`85.4%`) hub-made (`168.0 MWh`)** + `5.96 t` (`14.6%`) compact OEM.
- **1 Daughter Regional `5.0 MWp` Solar Hub (`467.0 t` non-ballast + `344.0 t` local site mineral ballast & silica sand):**
  - **Mode A (`mode_a_commodity_pv_panels`):** Buys `222.0 t` commodity bifacial PV panels -> `212.5 t` (`45.5%`) hub-made non-ballast; combined hub+fleet kit = `247.36 t` hub-made (`978.0 MWh`), `260.46 t` OEM.
  - **Mode B (`mode_b_c3_laminated_pv`):** Buys `12.0 t` raw Si PV cells laminated in Cell C3 glass/Al -> `422.5 t` (`90.5%`) hub-made non-ballast; combined hub+fleet kit = `457.36 t` hub-made (`1,508.0 MWh`), `50.46 t` OEM.

## 2. Causal 1,095-Day (3-Year) Discrete Integer-Hub Self-Replication

Coupled directly to Wave 7 (`27.5 MWh/day` mean solar, `142.711 MWh/V2`, `41.368 MWh/V1`, Cell `C2` `4.30 t/d`, Cell `C3` `5.04 t/d`) with strict `45-day` site commissioning latency at default `25%` replication allocation (`75%` continuously building housing):

- **Mode A (`C2` steel takt bottleneck `157.1 d + 45 d = 202.1 d` first doubling):**
  - Year 1: `3` active hubs (+1 commissioning), `85` cumulative `V2` mansions (`294` `V1`).
  - Year 2: `22` active hubs (+5 commissioning), `607` cumulative `V2` mansions (`2,096` `V1`).
  - Year 3: `139` active hubs (+35 commissioning), `3,940` cumulative `V2` mansions (`13,593` `V1`), annualized run rate `7,332.4 V2/yr`, requiring `45.1 kt` OEM cores & `865 MWp` PV.
- **Mode B (`C3` glass/Al lamination bottleneck `229.0 d + 45 d = 274.0 d` first doubling):**
  - Year 1: `2` active hubs, `66` cumulative `V2` mansions (`227` `V1`).
  - Year 2: `8` active hubs (+2 commissioning), `301` cumulative `V2` mansions (`1,039` `V1`).
  - Year 3: `31` active hubs (+6 commissioning), `1,212` cumulative `V2` mansions (`4,182` `V1`), annualized run rate `1,635.3 V2/yr`, requiring only `1.82 kt` OEM cores & `180 MWp` raw Si cells.

## 3. 365-Day Seasonal Solar + Two 4-Day Storm Blackouts

- Simulating `0.78x..1.22x` seasonal irradiance plus two 4-day `0.08x` regional blackouts (`16.5 m/s` gusts pausing exterior `M-SET` while indoor `M-SERVE` & Stage 5 charging draw `4.20 MWh/d` storm standby) genuinely discharges the `20.0 MWh` thermal/LFP buffer from `16.0` down to `6.81 MWh` (`>= 2.0 MWh` freeze floor -> **`0` crucible freezes**) with `0.000 MWh` energy conservation residual (`9,837.5 MWh` solar = `9,803.9 MWh` builds + `33.6 MWh` storm standby + `0.0 MWh` curtailed), yielding **`68` `V2` `600 m^2` mansions/yr** per hub with **`0` double-bookings**, `17.92 t <= 20.0 t` road-legal ISO pods, and `30.9%` crew bottleneck utilization (`M-SET` `33.83 h` + `6.0 h` setup vs `5.37 d` mean hub takt).

## 4. Stage 5 Lifelong Autonomous Maintenance Swarm (`100..5,000` Mansions)

- Reference **`1,000` occupied `600 m^2` mansions**: `907` P1 urgent/yr (`2.48/d`) + `3,300` P2 preventive/yr (`9.04/d`) = `13.28 van-h/d` -> **`3` roving electric `M-SERVE` vans** (`36.9%` shift util), preemptive Erlang-C P1 99th-pct response **`2.15 h` nominal / `3.04 h` at 2x storm surge (`<= 4.0 h` SLA)**, `T10` stranded-robot rescue available, and **`87.5% >= 85%`** Cell C5 cartridge mass reuse.
- Recurring energy floor: **`42.7 kWh/mansion/yr`** (`11.2` van + `4.5` `M-SERVE` + `27.0` C5 refurb) = **`USD 0.64/yr` dedicated solar @ 1.5 c/kWh + `~USD 22.00/yr` wear seals/filters/OEM dies** (`0` human trades, `0` wall demolition).
- Source solver: `src/open_construction_equipment/acms_v2_fleet_bootstrap.py` + `firmware/acms_v2/fleet_swarm_coordinator.hpp`.
