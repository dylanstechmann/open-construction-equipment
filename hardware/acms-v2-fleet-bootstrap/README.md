# ACMS-V2-FLEET-BOOTSTRAP -- Exponential Self-Replication & Stage 5 Maintenance Swarm

Status: `concept-only-not-ready-to-build-or-operate` (`AGENT_AUTHORED_UNREVIEWED`, `acceptanceStatus: NOT_ASSESSED`, `physicalValidationPerformed: false`).

## Purpose

Proves from strict SI mass, energy, takt, and queueing physics (ZERO mortgage, CapEx amortization, or financing modeling) how **1 Seed 5.0 MWp Solar Hub + 1 Site Machine Crew** scales autonomously across three coupled engineering layers:

1. **Machine-Makes-Machine Self-Replication (`Mode A` vs `Mode B`):**
   - **Site Machine Crew (`40.82 t`):** `M-EARTH` (`4.2 t`), `M-PRESS` (`11.8 t`), `M-SET` (`8.6 t`), `M-SERVE` (`0.22 t`), plus `5x` ISO Pods & `2x` Electric Pod Haulers (`16.0 t`) = **`85.4%` hub-made (`34.86 t / 168.0 MWh`)** + `14.6%` compact purchased OEM precision cores (`5.96 t`).
   - **Daughter Regional `5.0 MWp` Solar Hub (`467.0 t` non-ballast + `344.0 t` site-local mineral ballast/silica sand):**
     - `mode_a_commodity_pv_panels`: purchases `222.0 t` complete commodity PV panels (`45.5%` hub-made non-ballast, `978.0 MWh` combined hub+fleet kit). At `25%` replication allocation (`75%` housing) with real Cell C2/C3 takt + `45-day` commissioning latency: **Year 1 = `3` hubs (`85` V2 mansions)**, **Year 3 = `139` hubs (`3,940` cumulative V2 mansions)**.
     - `mode_b_c3_laminated_pv`: purchases `12.0 t` raw Si PV cells laminated in Cell C3 glass/Al (`90.5%` hub-made non-ballast, `1,508.0 MWh` kit). At `25%` allocation: **Year 1 = `2` hubs (`66` V2)**, **Year 3 = `31` hubs (`1,212` V2)**.
2. **365-Day Seasonal Solar & 4-Day Storm-Blackout Multi-Site Dispatch:**
   - Feeds `68` `V2` `600 m^2` mansions/yr per hub across seasonal irradiance (`0.78x..1.22x`) and two 4-day `0.08x` regional blackouts (`4.20 MWh/d` storm standby discharging buffer from `16.0 -> 6.81 MWh >= 2.0 MWh` floor; `16.5 m/s` gusts pausing exterior `M-SET` while indoor `M-SERVE` continues) with **`0` crucible freezes** and **`0` machine double-bookings**, enforcing `<= 20.0 t` road-legal ISO pods (`17.92 t` gross) and `>= 25%` LFP SoC reserves.
3. **Stage 5 Autonomous Lifelong Maintenance Swarm (`100..5,000`, Reference `1,000` Occupied Mansions):**
   - `3` roving electric `M-SERVE` vans per `1,000` occupied `600 m^2` mansions (`36.9%` shift utilization, preemptive Erlang-C P1 99th-pct response **`2.15 h` nominal / `3.04 h` at 2x storm surge `<= 4.0 h` SLA**, `T10` stranded-robot rescue included).
   - Closed-loop Hub Cell `C5` cartridge refurbishment (`87.5% >= 85%` mass reused) holding lifelong maintenance to **`42.7 kWh/mansion/yr`** (`USD 0.64/yr` dedicated solar electricity + `~USD 22/yr` wear seals/filters/OEM dies), **`0` human trade hours**, and **`0` wall demolition**.

## CLI Usage

```bash
oce acms-v2 --fleet --json
oce acms-v2 --fleet --fleet-data examples/acms-v2-fleet/synthetic-self-test-records.csv --json
```
