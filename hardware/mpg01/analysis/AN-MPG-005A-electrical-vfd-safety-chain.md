<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-005A - OCE-MPG-01 electrical power, VFD braking/hard-stop, ISO 13855 light-curtain & hardwired safety-chain screen

**Status:** agent-authored, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Fabrication release:** **false**.<br>
**Protection settings status:** **TBD**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## 1. Scope and equations

`src/open_construction_equipment/mpg_electrical.py` (`oce mpg-electrical`) reads `examples/analysis/synthetic-mpg001.json` and `examples/analysis/synthetic-mpg005-electrical.json`, deriving live vehicle/pallet mass (`2,580 kg`), HPU rating (`10 kW`, motor efficiency `0.88`), 1-bay lift time (`24.12 s`), horizontal shuttle kinematics (`0.16 m/s`, `0.25 m/s^2`, `16.89 s`, drive efficiency `0.78`), sprocket pitch radius (`0.082 m`), daily duty (`20 cycles/day`), and passive drop-latch full lock time (`41.25 ms`) directly from `AN-MPG-001A` and `AN-MPG-003A`. Together with `AN-MPG-001A`..`004A`, this closes conceptual engineering coverage across all nine `IF-MPG-*` interfaces (`IF-MPG-ELC-001`, `IF-MPG-ELC-002`, `IF-MPG-DAT-001`, `IF-MPG-SAF-001`, and `IF-MPG-SAF-002`):

1. **Mains feeder, branch voltage drop & VFD DC-bus LOTO bleed (`IF-MPG-ELC-001`, `HZ-MPG-009`, `SR-MPG-011`):**
   - `400 V` three-phase `50 Hz` screening supply with `10 mm^2` (`30 m`) feeder, `4 mm^2` (`10 m`) HPU branch, and `2.5 mm^2` (`15 m`) shuttle branches ($\rho_{\text{Cu},75^\circ\text{C}} = 2.15 \times 10^{-8}\ \Omega\cdot\text{m}$).
   - Enforcing sequential bay interlock (`SR-MPG-010`, `SR-MPG-003`), coincident peak load (`10 kW` HPU nameplate + `1x 2.2 kW` shuttle + `350 W` `24 V DC` auxiliary control bus) stays below connected nameplate total (`14.21 kW` vs. `16.71 kW` electrical input) and well under the `5.0%` combined resistive voltage-drop screening envelope.
   - Compares DOL (`6.0x`) vs. soft-start (`1.8x`) HPU inrush current, sizes `24 V DC` SELV PSU headroom (`14.58 A / 20 A`), sets a conceptual `<= 0.10 Ohm` PE bond target, and computes analytic VFD DC-bus bleed discharge time to `50 V`:
     $$t_{\text{bleed}} = R_{\text{bleed}} C_{\text{bus}} \ln\!\left(\frac{V_{\text{dc},0}}{V_{\text{safe}}}\right)$$
     yielding `88.02 s` from nominal `565 V DC` and `96.82 s` from chopper peak `720 V DC` (guarded to `0.0 s` when $V_{\text{safe}} \ge V_{\text{dc},0}$), reinforcing the zero-voltage meter verification required in `maintenance/mpg01/procedures/PR-MPG-002`.
2. **Shuttle VFD braking resistor, holding brake & mechanical hard-stop crash screen (`IF-MPG-ELC-002`, `HZ-MPG-002`, `SR-MPG-006`):**
   - Evaluates nominal (`0.16 m/s`, `33.02 J`) and `1.5x` VFD runaway (`0.24 m/s`, `74.30 J`) pallet kinetic energy, UHMWPE friction deceleration (`1.177 m/s^2`) vs. contaminated low-friction fault (`mu = 0.03`, `0.294 m/s^2`), `68 Ohm / 400 W` dynamic braking resistor thermal duty, and `450 N*m` sprocket-shaft static holding brake ratios (`12.43x` on `1.0 deg` floor slope tolerance; `1.49x` vs. peak shuttle drive torque).
   - Screens VFD runaway impact into the `25 mm` elastomer end-stop buffer plus stall thrust ($F_{\text{peak}} = E_{\text{runaway}} / (\eta_{\text{buf}} s_{\text{buf}}) + F_{\text{stall}} \approx 14.97\ \text{kN}$) against `4x M16` Class 8.8 shear anchors (`SF = 15.10x`).
3. **ISO 13855 light-curtain setback & vehicle optical envelope gate (`IF-MPG-SAF-002`, `HZ-MPG-002`, `HZ-MPG-008`, `SR-MPG-005`):**
   - Piecewise intrusion distance $C(d)$: $0\ \text{mm}$ ($d \le 14\ \text{mm}$), $8(d - 14)\ \text{mm}$ ($14 < d \le 40\ \text{mm}$), and $850\ \text{mm}$ ($d > 40\ \text{mm}$ arm reach-through).
   - Stopping-time budgets $T_{\text{stop}} = t_{\text{curtain}} + t_{\text{relay}} + t_{\text{contactor}} + t_{\text{brake/valve}}$ give `99.0 ms` (shuttle) and `89.0 ms` (lift). At $d = 30\ \text{mm}$ ($C = 128\ \text{mm}$) and $K = 1600\ \text{mm/s}$, governing required setback $S_{\text{shuttle}} = 286.4\ \text{mm}$ leaves `+133.6 mm` margin inside the `420.0 mm` entry apron (whereas a coarse `70 mm` beam jumps to $C = 850\ \text{mm}$ and fails the apron screen).
   - Mirrors canonical `4.90 x 2.05 x 1.85 m` optical envelope limits and `2,178.0 kg` conservative gross-mass load-cell trip (`-1.0%` band below `2,200 kg` target) synced to `firmware/mpg01/interlock_gate.hpp`.
4. **Hardwired dual-channel safety-relay chain (`IF-MPG-SAF-001`, `SR-MPG-004`, `SR-MPG-007`):**
   - Models dual-channel positively-guided safety relays, series contactors `KM1`/`KM2` with EDM feedback, manual zero-command reset (zero auto-restart), and read-only galvanic isolation from non-safety sequencing software.
   - Reports B10d-derived single-channel `MTTFd` (capped at `100 yr`), `DC_avg = 90%`, and `CCF = 70` strictly as `CONCEPT_SCREEN_NOT_CERTIFIED_PL_SIL`.
5. **24-sensor validity, debounce & discordance matrix (`IF-MPG-DAT-001`, `BOM-MPG-SEN-001`, `BOM-MPG-SAF-001`):**
   - Accounts for all `24` BOM sensors (`12` positive drop-latch NC switches + `6` vertical lift end switches + `4` shuttle end switches + `2` zero-debounce slack-chain switches) plus `BOM-MPG-SAF-001` safety-kit devices, pairing `20 ms` mechanical debounce and `1.5x` motion-duration watchdogs (`36.18 s` lift, `25.34 s` shuttle) with canonical `InterlockReason` fault codes.
6. **Deterministic pure-ASCII SVG drawing (`CERN-OHL-S-2.0`):**
   - `DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg`

## 2. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-electrical \
  --output-dir builds/analysis/mpg-electrical --json
```

## 3. Exclusions

Excludes certified NEC / IEC 60204-1 / NFPA 79 panel short-circuit, arc-flash, and selective-coordination engineering; IEC 61508 / ISO 13849 functional-safety PL/SIL certification; physical timed ISO 13855 stopping-distance verification; EMC/RFI compliance; and commercial distribution. All electrical protection settings remain `TBD`.
