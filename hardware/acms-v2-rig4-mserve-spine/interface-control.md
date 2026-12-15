<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-RIG4-MSERVE-SPINE Interface Control Document (Concept Only)

| Interface ID | From -> To | Domain | Specification / Boundary (Concept Unreviewed) |
|---|---|---|---|
| IF-V2R4-MEC-001 | M-SERVE Outriggers -> Spine Concrete Slab | Mechanical | Twin 0.60 m extending beams under bay plinth (`y_out=+0.81 m`) with 100x100 mm preload pads (`>= 300 N`/pad lock gate, `<= 0.50 MPa` bearing) |
| IF-V2R4-MEC-002 | Spine Structural Channels -> Modular Cartridges | Mechanical | Through-bolted `4x M12 Gr 8.8` steel rails (`SF >= 4.0` @ 250 kg cantilever) + motorized `60-min` fire shutters |
| IF-V2R4-MEC-003 | M-SERVE 6-DOF Wrist -> MANIFOLD-6S Dock | Mechanical / Fluid | Blind-mate 6-service dock (`<= 120 N` cam force, `< 5.0 mL` spill, `900 kPa` proof hold `<= 1.0 kPa` decay) |
| IF-V2R4-ELC-001 | Bay 48V/384V DC SSCB Bus -> Prove-Dead & Commissioning Rig | Electrical | Prove-dead `<= 1.0 V` prior to unmate; post-swap `<= 50 us` SSCB trip, `IR >= 100 MOhm @ 500 V`, `PE <= 0.10 ohm` |
| IF-V2R4-HYD-001 | M-SERVE Micro-Jetter Reel -> DN 40/50/75 Drain Port | Fluid / Plumbing | `ID 4.8 mm / OD 8.5 mm` hose (`R_min 35 mm`), `12.0 MPa` pump (`9.69 MPa` Darcy nozzle, `18.0 MPa` mechanical relief), `10 L/min` + borescope feed |
| IF-V2R4-TOW-001 | Rescue Robot / Winch -> Stranded M-SERVE Rear Hitch | Mechanical | Recessed rear tow bar + manual/actuated spring-brake release pin (`<= 600 s` T10 extraction @ `470 kg`, outriggers stowed) |
| IF-V2R4-DAT-001 | Rig 4 Sequencer -> CSV Logger / CLI Analyzer | Data | Non-safety-rated `rig4_spine_maintenance.hpp` outputting 22-column CSV parsed by `oce acms-v2 --rig4 --rig4-data` |
| IF-V2R4-SAF-001 | Bumpers / Outrigger Switches / E-Stop -> Hardwired Safety Relay | Safety | Independent wheel-vs-outrigger mutual exclusion, SSCB LOTO interlock, and STO per ADR-0002 |
