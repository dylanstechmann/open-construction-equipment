<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# AN-V2R4-001A - ACMS-V2 Rig 4 M-SERVE Holonomic Prototype & 2.70x1.50 m Spine Mock-Bay Screen

**Status:** `AGENT_AUTHORED_UNREVIEWED` / `SIMULATED_UNREVIEWED` (`physicalValidationPerformed: false`, evidence grades C/D only).

## 1. Zero-Clash Spine Clearances & M12 Anchor Margin
Computed deterministically by `solve_rig4_bench_mechanics()` in `src/open_construction_equipment/acms_v2_rig4.py`:
- `M-SERVE` (`0.85 x 0.60 x 1.40 m`, `220 kg`, plan diagonal `1.04043 m`) clears the exact `1.20 m` zero-radius turn vestibule by **`+79.8 mm/side`** (`>= 50 mm`), the `1.50 m` aisle straight by `+450 mm/side`, and side-approach extraction (`0.60 + 0.60 = 1.20 m`) by **`+300 mm`** (`>= 250 mm`).
- `2.70 m` clear ceiling height gives **`+405 mm`** overhead above `1.80 m` modular blades + `0.495 m` lift/rail stack.
- Through-bolted `4x M12 Gr 8.8` steel spine channels carry `250 kg` cantilevered cartridge (`2,942 N` demand vs `29,000 N` bolt capacity -> **`SF = 9.857 >= 4.0`**).

## 2. True Side-Approach Deployable Outrigger Support Polygon & Dynamic Arrest Stability
- Operating in true side-approach orientation (`0.60 m` face toward bay, `0.42 m` wheel track `y = -0.21..+0.21 m`, `y_base_cg = -0.08 m`), extending twin `0.60 m` front outriggers under the bay plinth places support tips at `y_out = +0.81 m`, enclosing the `250 kg` cartridge CG (`y_cart = +0.56 m`, `0.25 m` *inside* the support polygon!).
- Under worst-case top-bay extraction (`bay_height = 1.55 m`, combined CG height `1.0819 m`), `2.5 m/s^2` emergency rail-arrest impulse on a `1.0 deg` downhill slope: restoring moment `2,532.7 N*m` vs overturning `1,358.3 N*m` -> **`SF_tip = 1.865 >= 1.50`**.
- Peak floor reaction `3,457.1 N` across `2x 100x100 mm` pads (`0.020 m^2`) -> **`0.1729 MPa <= 0.50 MPa`** floor bearing ceiling.

## 3. DN 40-75 Micro-Jetter Darcy-Weisbach Momentum vs Capstan Drag & T10 Tow Recovery
- **Micro-Jetter:** `ID 4.8 mm / OD 8.5 mm` hose (`R_min = 35 mm` vs `60 mm` `1.5D` swept `DN 40` elbow -> `1.714x` bend clearance). At `12.0 MPa` pump pressure (`<= 18.0 MPa` PP-R safe ceiling) and `10.0 L/min`, `12 m` Blasius Darcy-Weisbach friction drops `2.311 MPa` to **`9.689 MPa`** effective nozzle pressure (`C_d = 0.88`, `4x 25 deg` rear 80% + `1x 0 deg` front 20%): jet velocity `122.5 m/s`, net rear thrust **`10.72 N`** vs `12 m` + `2x 90 deg` Euler-Eytelwein capstan + pressurized elbow bend drag (`5.553 N`) -> **`SF_prop = 1.930 >= 1.50`**.
- **T10 Stranded-Robot Tow Recovery:** Worst-case `470 kg` disabled `M-SERVE #1` + `250 kg` cartridge up `1.0 deg` slope (`c_rr = 0.04`, `1.5x` turn breakaway, outriggers STOWED): `397.2 N` towed drag vs `1,278.2 N` rescue net drawbar pull (after subtracting rescue robot's own rolling & grade resistance at `mu = 0.65`) -> **`SF_traction = 3.218 >= 2.0`**, total recovery **`260.0 s <= 600.0 s`** (`45 s` remote LOTO + `60 s` hitch/brake-pin + `120 s` `18 m` tow + `35 s` `1.20 m` turn).

## 4. C++17 Fail-Closed Interlock Verification
`rig4_spine_maintenance.hpp` passes `48` strict C++17 host checks enforcing entry-guard + permissive-gated wheel-vs-outrigger mutual exclusion, stowed-carriage travel interlock, dual `>= 300 N` preload before `> 50 kg` extension, prove-dead `<= 1.0 V` before shutter/unmate, mandatory post-swap IR/PE/SSCB/proof commissioning and shutter-closed confirmation before SSCB re-close, `drain_hose_couple` / `drain_depressurize_uncouple` `<= 18 MPa` jetter interlocks, and `t10_hitch_and_release` `<= 600 s` T10 tow watchdog.
