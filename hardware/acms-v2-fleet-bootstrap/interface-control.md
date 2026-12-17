<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-FLEET-BOOTSTRAP Interface Control Document (Concept Only)

Status: `concept-only-not-ready-to-build-or-operate` (unreviewed AI-authored concept ICD).

| Interface ID | From | To | Medium / Signal | Concept Requirement |
|---|---|---|---|---|
| IF-V2FB-RES-001 | Regional Hub Scheduler | fleet_swarm_coordinator.hpp | Atomic site reservation token | Enforces single-site exclusive lock per machine (requested_site_id >= 1); rejects double-booking at 0 ticks. |
| IF-V2FB-WGH-001 | Yard 20 t weigh-bridge scale | Pod dispatch gate & safety relay | Load-cell interlock | Blocks electric pod hauler departure whenever pod_gross_mass_t > 20.0 t or <= 0. |
| IF-V2FB-BMS-001 | Pod hauler & roving van LFP BMS | Dispatch & charge controller | CAN-FD SoC + contactor status | Blocks new departure below 25.0% return-to-hub SoC reserve; routes vehicle to fast-charge bay. |
| IF-V2FB-WND-001 | Site mast anemometer | Exterior M-SET & coordinator | 4-20 mA / safety relay | Inhibits exterior M-SET above 12.0 m/s wind gusts with storm recall while indoor M-SERVE continues. |
| IF-V2FB-THM-001 | 20 MWh sand/LFP hub buffer | Cells C2/C3 & dispatch gate | Thermal/LFP reserve telemetry | Halts build/replication power draw below 2.0 MWh reserve to guarantee 0 crucible freezes across 4-day blackouts. |
| IF-V2FB-S5-001 | Occupied-mansion SPINE-2700 telemetry | Roving M-SERVE van swarm & Cell C5 | Encrypted telemetry + swap manifest | Preempts P2 preventive work immediately on P1 urgent safety fault or T10 stranded-robot rescue; logs >= 85% C5 cartridge reuse. |
| IF-V2FB-DAT-001 | Fleet Swarm Coordinator | Campaign CSV Logger / CLI Analyzer | 19-column pure-ASCII run-record CSV | Non-safety-rated fleet_swarm_coordinator.hpp outputs audited via oce acms-v2 --fleet --fleet-data. |
| IF-V2FB-SAF-001 | Hardwired yard E-stop & weigh/wind relays | All yard & fleet actuators | Dual-channel hardwired STO (ADR-0002) | Strictly independent of fleet_swarm_coordinator.hpp; trips all dispatch enables to false on fault. |
