<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-001A - OCE-MPG-01 structural, 5-way actuation trade study, drop-latch/foundation, shuttle tribology, space-time, and batch-fab screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope and equations

Every input in [`examples/analysis/synthetic-mpg001.json`](../../../examples/analysis/synthetic-mpg001.json) is synthetic and strictly SI (`kg`, `m`, `N`, `Pa`, `m/s`, `W`, `s`, `h`).

1. **Lifted load:** $m_{\text{lift}} = m_{\text{veh}} + m_{\text{pallet}}$, $W = m_{\text{lift}} g$, $F_{\text{lift}} = W \cdot k_{\text{dyn}}$, and eccentric governing load $F_{\text{ecc}} = F_{\text{lift}} \cdot k_{\text{ecc}}$.
2. **Multi-variant HSS square column AISC E3 inelastic & Euler buckling screen:** $A = b^2 - (b - 2t)^2$, $I = (b^4 - (b - 2t)^4)/12$, $r = \sqrt{I/A}$, $W_{\text{col}} = A H \rho g$, $P_{\text{cr,Euler}} = \pi^2 E I / (K H)^2$, and AISC E3 flexural buckling $F_{\text{cr}} = 0.658^{F_y / F_e} F_y$ for $KL/r \le 4.71\sqrt{E/F_y}$ (else $0.877 F_e$), eliminating the elastic Euler overstatement (`2.04x` on 2-level braced columns and `1.23x` on 4-level tower braced columns). Evaluated for exterior single-bay (`K=1.0`), interior shared 2-bay (`K=1.0`), unbraced sway (`K=2.0`), and 4-level tower (`220 x 12.7 mm`, `H=8.4 m`, `K=1.0` and `K=2.0`).
3. **5-Way Vertical Actuation Trade Study:**
   - **Canonical 2:1 chain-over-sheave reeved hydraulic baseline** (`100/55 mm` bore/rod, stroke $1.025\ \text{m}$, retracted length $1.325\ \text{m} \le 2.08\ \text{m}$ single-tier height without a foundation pit, extended length $2.35\ \text{m}$): includes 2:1 reeving lift-chain tension/UTS, double-shear `35 mm` clevis sheave-pin stress, lowering sheave friction heat, separated motor vs. oil heat (lift + lowering PE $51.87\ \text{kJ}$), 3-bay shared HPU run-hours (`146.7 h/yr`), 3.0-yr calendar oil oxidation cap, simultaneous 3-bay demand vs. `10 kW` HPU ceiling (requiring sequential bay interlock), and passive `55 L` tank steady-state convective temperature rise.
   - **1:1 upsized direct-acting hydraulic comparison** (`90/65 mm`, retracted length $2.35\ \text{m} > 2.08\ \text{m}$ showing foundation-pit requirement, extended length $4.40\ \text{m}$).
   - **All-chain ANSI-80 vertical hoist comparison:** eccentric per-chain tension, sprocket torque, motor electrical input power, motor/gearbox lift heat rejection, `0 L` pressurized fluid, and `2.0%` pitch-elongation replacement interval.
   - **Wire-rope winch comparison:** grooved drum (`D/d = 20`, `12 mm` `6x19 IWRC` ropes), UTS safety factor, drum torque, bend-fatigue cycle life, `0 L` fluid.
   - **Trapezoidal screw-jack comparison:** `Tr50x8` self-locking leadscrew (`\phi_v > \lambda`), thread efficiency, high electrical power & thread friction heat, leadscrew Euler buckling, `0 L` fluid.
4. **Structural beam/deck (`L/360`), UHMWPE tribology (`PV`), `LC-MPG-007` drop-latch arrest & `LC-MPG-008` slab/overturning screens:**
   - Paired curb-integrated pallet side stringers (`4.90 m` span, 2-axle wheelbase `2.70 m`) and overhead `HSS 180x180x9.5 mm` header beam (`2.60 m` span) bending stress & `L/360` deflection ratios.
   - UHMWPE wear-pad contact pressure & `PV` margin plus `1.5x` multi-bay center-pallet wear duty (`3` upper bays served by `2` ground shuttles).
   - **`LC-MPG-007` drop-latch arrest:** spring-mass dynamic impact amplification over `15 mm` free drop onto `1.2e7 N/m` stop arrested by `2` eccentric alloy pawls (`25 x 40 mm` shear section each).
   - **`LC-MPG-008` slab bearing & overturning:** `300 x 300 mm` baseplate concrete bearing stress (`2`-level & `4`-level tower), `0.25g` seismic & `1.2 kPa` wind overturning ratios (loaded and empty-frame worst-case), and corner anchor-bolt uplift tension demand.
5. **Horizontal shuttle exact kinematics, space-time matrix & shop-floor batch amortization:** Trapezoidal/triangular profiles, exact non-regenerative $W_{\text{pos}}$, analytical 4-level tower retrieval timing (`2.0` mean tiers, `1.5` mean shifts -> `90.92 s`), land-density multipliers, and `1/10/100`-unit shop-floor jig amortization synchronized with `OCE-MPG-01` catalog hours.

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment mpg-analyze --json
PYTHONPATH=src python3 -m open_construction_equipment analyze --case mpg001 --json
```

## Exclusions

Excludes 3D nonlinear P-Delta frame FEA, local flange/web buckling, soil geotechnical bearing/punching-shear FEA, dynamic hose-burst valve transients, cyclic chain/rope S-N fatigue testing, building-code compliance, commercial distribution, and physical testing.
