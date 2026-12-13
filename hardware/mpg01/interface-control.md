<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# OCE-MPG-01 preliminary interface control document

All interfaces are conceptual and controlled by `IF-MPG-*` entries matching `hardware/mpg01/system-breakdown.csv`. Numeric targets are initial AI-authored values with owner review pending, not owner-supplied requirements; unresolved values are TBD. This is not a structural drawing, hydraulic circuit release, wiring schematic, or lifting-device certification.

| ID | Boundary | Provider -> consumer | Concept content | Verification required / status |
|---|---|---|---|---|
| IF-MPG-MEC-001 | Gantry columns <-> slab foundation | Foundation <-> `SYS-MPG-STR` | Baseplate bearing loads, anchor bolt tension/shear, leveling grout, plumb tolerance | Slab punching shear, anchor pullout, seismic/wind overturning, PE review TBD |
| IF-MPG-MEC-002 | Gantry columns <-> pallets / drop latches | `SYS-MPG-STR` <-> `SYS-MPG-PAL` & `SYS-MPG-LATCH` | Vertical guide rail alignment, latch rack slot pitch, pawl shear reaction, deflection limits | Pawl impact/shear FEA, guide clearance tolerance stack, positive engagement switch check TBD |
| IF-MPG-MEC-003 | Floor shuttle tracks <-> sliding pallets | `SYS-MPG-SHUT` <-> `SYS-MPG-PAL` | UHMWPE slide-shoe bearing loads, ANSI-80 roller-chain tow dog attachment, lateral end-stops | Friction wear testing, chain tensioner preload, hard-stop shock load verification TBD |
| IF-MPG-HYD-001 | 10 kW HPU <-> lift cylinders & manifolds | `SYS-MPG-HPU` <-> `SYS-MPG-LIFT` | Pressure/return supply, flow-divider sync lines, pilot-operated counterbalance load-holding ports, drip containment | Operating/relief pressure sizing, hose-burst descent test, thermal oil duty, ISO cleanliness TBD |
| IF-MPG-ELC-001 | Mains/breaker panel <-> HPU & motor power | Site supply <-> `SYS-MPG-HPU` | Three-phase/single-phase motor power, lockable disconnect, thermal overload, ground bonding | Electrical schematic, short-circuit coordination, grounding/bonding verification TBD |
| IF-MPG-ELC-002 | VFD/sequencing control <-> shuttle motors & sensors | `SYS-MPG-CTL` <-> `SYS-MPG-SHUT` | Soft-start VFD travel commands, braking resistor/holding brake signals, 24 V limit/proximity sensor power | Motor/VFD wiring diagram, over-travel hardware limit cut-out, EMC separation TBD |
| IF-MPG-DAT-001 | Position/latch sensors <-> sequencing controller | Sensors <-> `SYS-MPG-CTL` | Bay occupancy, home/upper/lower travel limits, positive latch-engaged switches, fault diagnostics | Signal validity matrix, debouncing, stuck-sensor detection, read-only research telemetry TBD |
| IF-MPG-SAF-001 | Hardwired safety chain <-> lift & latch actuators | `SYS-MPG-SAF` <-> `SYS-MPG-LIFT` & `SYS-MPG-LATCH` | Independent safety-relay inhibit removing HPU/valve/latch-release energy on E-stop or curtain breach | Hardwired schematic, safe-state verification, single-fault exclusion, performance level TBD |
| IF-MPG-SAF-002 | Light curtains / E-stops / zone sensors <-> safety relay | Protective devices <-> `SYS-MPG-SAF` | Monitored dual-channel E-stop buttons, entry photo-eye envelope curtains, manual reset permissive | Optical beam spacing, over-envelope detection tests, tamper/defeat resistance TBD |

## Coordinate and change conventions

Local showroom and CAD visualization coordinates use right-handed Z-up metres/millimetres (`+X` lateral across bays, `+Y` vehicle drive-in depth, `+Z` vertical lift height). No physical datum, anchor spacing, hydraulic port size, or electrical pinout may be inferred from conceptual OpenSCAD or showroom geometry.
