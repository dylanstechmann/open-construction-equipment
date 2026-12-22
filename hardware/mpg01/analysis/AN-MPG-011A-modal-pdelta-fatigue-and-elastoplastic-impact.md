<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-011A: 2D Modal & P-Delta Dynamics, AISC 360 Appendix 3 Structural Fatigue, and Nonlinear Elastoplastic LC-MPG-007 Drop-Latch Impact (OCE-MPG-01)

> **CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`) — NOT FOR STRUCTURAL, SEISMIC, OR FATIGUE RELEASE.**
> This note documents AI-assisted personal hobby and engineering-research arithmetic implemented in `src/open_construction_equipment/mpg_dynamics_fatigue.py` (`oce mpg-dynamics-fatigue`). `DI-MPG-STR-001`, `DI-MPG-HYD-002`, `LC-MPG-001..008`, `TRQ-MPG-001..010`, and `dynamicsAndFatigueDesignStatus` remain `TBD`, `physicalValidationPerformed` is `false`, `fabricationRelease` is `false`, and no PE structural, seismic, or fatigue review has been performed.

## 1. Purpose and Live Coupling

`AN-MPG-011A` closes three explicit dynamic and cyclic-life verification gaps called out across `hardware/mpg01/design-inputs.json`, `load-case-register.csv`, and `AN-MPG-001A`/`003A`/`006A`/`007A` exclusions, synchronized live to `examples/analysis/synthetic-mpg001.json`, `examples/mpg01/synthetic-{dining-rush,tower-4l2b}.json`, `AN-MPG-001A`, `AN-MPG-006A`, and `AN-MPG-007A`:

1. **2D Modal Eigenvalues, ASCE 7-22 Spectral Seismic, HPU Motor Resonance & Second-Order P-Delta ($\mathbf{K}_G$) (`LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `DI-MPG-STR-001`):** condenses `AN-MPG-006A`'s exact 2D Euler-Bernoulli stiffness matrices onto lateral story masses via Guyan condensation, solves all lateral natural frequencies via pure-stdlib Jacobi rotations (`max eigen-residual <= 4.3e-12`, `100.0%` modal effective mass closure), evaluates a synthetic ASCE 7-22 Site Class D elastic design spectrum (`S_DS = 0.60 g`, `S_D1 = 0.30 g`) and `50/60 Hz` 4-pole HPU motor resonance proximity, and assembles consistent 2D beam-column geometric stiffness $\mathbf{K}_G$ for direct second-order P-Delta drift amplification and elastic sway buckling load factors $\lambda_{cr}$.
2. **Structural Steel Weld, Bolt & Clevis Pin Cyclic S-N Fatigue (`AISC 360-16 Appendix 3`, `DI-MPG-STR-001`, `SR-MPG-008`, `SR-MPG-009`):** extends `AN-MPG-004A` (roller chains) across `9` primary steel weld/bolt details over a `20-year` horizon (`146,000` bay cycles / `438,000` shared 3-bay cycles), plus a Modified Goodman infinite-life screen on the `35 mm` 4140 reeving sheave pin and a two-block Palmgren-Miner cumulative damage check on the ground shuttle track / hard-stop weld.
3. **Nonlinear Elastoplastic `LC-MPG-007` Drop-Latch Impact Dynamics & Conformal Hertzian Pin Contact (`LC-MPG-007`, `SR-MPG-002`, `HZ-MPG-001`, `SVC-MPG-003`):** upgrades static linear-elastic arrest screening with a bilinear kinematic-hardening time-history integrator (`dt = 50 us`, `5%` structural damping) modeling the `25 x 40 mm` 4140 pawl cantilever plastic hinge (`Fp = 128.57 kN` at `35 mm` lever arm), rebound height, peak shock deceleration (`g`), and conformal Hertzian contact pressure (`30.0 mm` pin in `30.2 mm` twin `12 mm` clevis ears).

## 2. Governing SI Equations & Live Screening Summary

### 2.1 2D Modal Eigenvalues, ASCE 7 Spectrum & Consistent $\mathbf{K}_G$ P-Delta

$$\mathbf{K}_{\text{red}} = \mathbf{K}_{mm} - \mathbf{K}_{ms}\mathbf{K}_{ss}^{-1}\mathbf{K}_{sm}, \qquad \mathbf{K}_{\text{red}}\boldsymbol{\phi}_k = \omega_k^2 \mathbf{M}\boldsymbol{\phi}_k, \qquad (\mathbf{K}_{ff} + \mathbf{K}_G)\mathbf{u}_{\text{2nd}} = \mathbf{F}_f$$

| Portal Frame Case | $f_1$ (Hz) | $T_1$ (s) | $M_1^*$ (%) | $f_2$ (Hz) | ASCE 7 $S_a$ (g) | $V_{\text{SRSS}} / V_{R=3}$ (kN) | P-Delta Amp | $\lambda_{cr}$ | HPU Motor Isolation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `2L3B_UNBRACED_SWAY` | `6.783` | `0.1474` | `92.64` | `14.542` | `0.600` (`2.40x`) | `27.00 / 9.00` | `1.00284x` | `350.81` | Separated |
| `2L3B_DIAGONALLY_BRACED` | `33.644` | `0.0297` | `98.42` | `90.098` | `0.347` (`1.39x`) | `18.90 / 6.30` | `1.00011x` | `6,647.05` (`18.95x`) | **Near 60 Hz (`1.14x`) -> Isolators req.** |
| `4L2B_TOWER_UNBRACED_SWAY` | `2.342` | `0.4269` | `77.87` | `7.269` | `0.600` (`2.40x`) | `46.56 / 15.52` | `1.01078x` | `93.21` | Separated |
| `4L2B_TOWER_DIAGONALLY_BRACED` | `16.982` | `0.0589` | `86.80` | `50.171` | `0.452` (`1.81x`) | `46.23 / 15.41` | `1.00019x` | `2,906.16` (`31.18x`) | Separated |

### 2.2 Structural Steel S-N Fatigue (`AISC 360-16 Appendix 3 Table A-3.1`, 20-Year Horizon)

$$F_{SR} = \max\!\left(\left(\frac{329\,C_f}{N}\right)^{1/3},\; F_{TH}\right)\ \text{[MPa]}, \qquad D = \sum_i \frac{n_i}{N_i} \le 1.0$$

- **4L Tower Column Baseplate Fillet Weld (`Cat. E'`, $F_{TH} = 18\text{ MPa}$):** Unbraced sway (`dS = 108.93 MPa`) **FAILS 20-year fatigue** (`99.3k` cycle life, **`D = 1.4708 > 1.0`**), whereas diagonally braced (`dS = 12.08 MPa <= 18 MPa`) achieves **infinite fatigue life (`D = 0.0000`)**.
- **Overhead Header `4x M20 Class 8.8` Splice Bolts (`438,000` shared cycles, `TRQ-MPG-002`):** Snug-tight (`Cat. E`, $F_{TH} = 31\text{ MPa}$) yields finite life (`4.47M` cycles, `D = 0.0979`), whereas **pretensioned slip-critical (`Cat. D`, $F_{TH} = 48\text{ MPa}$) achieves infinite life (`D = 0.0000`)**.
- **Pallet Stringer Rib Toe (`Cat. C`, curb-hug live `99.57 MPa`):** `1.47M` cycle life (`D = 0.0996 <= 1.0`); pallet lifting-lug (`26.27 MPa`) and `2:1` sheave clevis (`15.06 MPa`) welds stay below `31 MPa` (`Cat. E`, infinite life).
- **`35 mm` 4140 Sheave Pin (Modified Goodman):** `Se = 222.7 MPa`, `Sa = Sm = 15.59 MPa` -> **`Goodman SF = 10.661`** (infinite life).
- **Shuttle Track / Hard-Stop Weld (Two-Block Palmgren-Miner, `Cat. E`):** `438,000` normal cycles (`13.35 MPa`, `D = 0`) + `1,000` E-stop events (`54.30 MPa`, `D = 0.000442`) -> `D_total = 0.000442 <= 1.0`.

### 2.3 Nonlinear Elastoplastic `LC-MPG-007` Impact & Conformal Hertzian Pin Contact

Zero-damping linear-elastic integration at `15.0 mm` reproduces `AN-MPG-001A`'s exact closed-form eccentric arrest load (`142.69` vs `142.64 kN`, **`0.0341%`** error).

| Arrest Regime | Active Pawls | Drop (mm) | Peak Per-Pawl Load (kN) | Peak Defl / Plastic Set (mm) | Peak Shock (g) | Rebound (mm) | Hertzian Pin $p_0$ (MPa) | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `NOMINAL_2PAWL_15MM` | `2` | `15.0` | `66.12` | `9.544 / 0.000` | `3.545` | `9.53` | `206.26` | Elastic |
| `WC_TOLERANCE_2PAWL_19P7MM` | `2` | `19.7` | `73.36` | `10.588 / 0.000` | `4.043` | `12.82` | `217.27` | Elastic |
| `JAMMED_1PAWL_15MM` | `1` | `15.0` | `131.12` | `9.547 / 0.219` | `3.506` | `8.91` | `290.47` | **Yields plastically** |
| `SEVERE_DEGRADED_2PAWL_50MM` | `2` | `50.0` | `107.53` | `15.515 / 0.000` | `6.392` | `34.32` | `263.05` | High rebound (keeper lip req.) |
| `SEVERE_DEGRADED_1PAWL_50MM` | `1` | `50.0` | `144.79` | `17.741 / 8.023` | `3.976` | `10.04` | `305.23` | **Heavy plastic set (8.02 mm)** |

## 3. Reproduction

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-dynamics-fatigue \
  --output-dir builds/analysis/mpg-dynamics-fatigue
```

Outputs written atomically to `builds/analysis/mpg-dynamics-fatigue/`:
- `result.json` (validated against `schemas/mpg-dynamics-fatigue-result.schema.json`)
- `DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg` (pure-ASCII, CSP-safe 3-panel drawing)

## 4. Explicit Limitations and Exclusions

- Excludes 3D nonlinear time-history seismic FEA, soil-structure interaction, fracture mechanics crack growth, hot-spot weld SCF FEA, and instrumented drop-tower certification.
- Passing this deterministic software screen never authorizes fabrication, erection, seismic design release, or operation.
