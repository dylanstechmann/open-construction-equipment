<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-013A — 3D 6-DOF Space Frame, Asymmetric Rear-Bracing Plan Torsion & Biaxial ASCE 7 / AISC 360 Screening

**Status:** `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` / `UNREVIEWED` (`physicalValidationPerformed: false`, `fabricationRelease: false`, `spaceFrameDesignStatus: "TBD"`).
**Scope:** Personal hobby and learning AI-assisted 3D structural screening analysis for **OCE-MPG-01** (`DI-MPG-ENV-H001`, `DI-MPG-ENV-L001`, `DI-MPG-PAY-001`, `DI-MPG-STR-001`, `HZ-MPG-004`, `IF-MPG-MEC-001`, `IF-MPG-MEC-003`, `LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `SR-MPG-008`). This note is **not** a PE-stamped structural calculation, ASCE 7 seismic permit submittal, AISC connection design, or fabrication release.

---

## 1. Motivation & 3D 6-DOF Direct-Stiffness Formulation

Previous planar screening (`AN-MPG-006A`, `AN-MPG-009A`, `AN-MPG-011A`) evaluated two identical parallel 2D portal planes. In the actual open-front puzzle parking garage (`hardware/mpg01/cad/parameters.scad`), **only the rear column plane (`y = +2.60 m`) can carry vertical diagonal X-bracing**, whereas the **front drive-in plane (`y = -2.60 m`, centerline depth `L_y = 5.20 m`) must stay 100% unobstructed below the overhead roof header (`z = H`)** for vehicle access.

`src/open_construction_equipment/mpg_space_frame.py` assembles a pure-stdlib 3D 6-DOF/node (`u_x, u_y, u_z, r_x, r_y, r_z`) Euler-Bernoulli + Bredt closed-tube St. Venant torsion (`J = (b - t)^3 t`, `G = E / (2(1 + 0.30))`) direct-stiffness system with orthonormal `3 x 3` block direction-cosine transformations (`K_e = T^T k_e T`), reusable scaled-partial-pivoting Doolittle LU factorization, and verified 6-component global static closure:

- **Grid & sections (live from `examples/analysis/synthetic-mpg001.json`):**
  - `2L x 3B`: `H = 4.40 m`, `L_x = 7.80 m`, `L_y = 5.20 m`, `24` nodes (`96` free DOFs), `HSS 180x180x9.5` columns/headers/ties, `HSS 80x80x6.3` pin-ended X-braces.
  - `4L x 2B`: `H = 8.40 m`, `L_x = 5.20 m`, `L_y = 5.20 m`, `30` nodes (`144` free DOFs), `HSS 220x220x12.7` columns/headers/ties, `HSS 80x80x6.3` pin-ended X-braces.
- **2D-to-3D mathematical cross-check against `AN-MPG-006A`:**
  - Symmetric front+rear braced `2L x 3B` 3D space frame under identical `AN-MPG-006A` planar `(Fx, Fz)` loads reproduces `AN-MPG-006A` (`2L3B_DIAGONALLY_BRACED`) roof drift **`0.1089 mm` vs. `0.1089 mm`** (`relativeDriftError = 1.472e-4` from 4-decimal rounding in `AN-MPG-006A`; parasitic `max |u_y| = 2.502e-17 mm`, `max |r_z| = 8.916e-18 mrad`, `maxFreeDofResidual = 2.910e-11 N`).
- **Equilibrium verification across all 6 models:** `maxFreeDofResidual <= 3.311e-9 N`, `maxGlobalForceClosure <= 4.765e-9 N`, `maxGlobalMomentClosure <= 4.231e-8 Nm`.

---

## 2. Pillar 1 — Asymmetric Open-Front Bracing Topology Trade Study (ASCE 7 Table 12.3-1)

All three topologies preserve **100% open front drive-in access (`y = -2.60 m`)** and are evaluated under pure X-axis governing lateral load plus **`+5%` ASCE 7 accidental eccentricity** shifted toward the flexible front plane:

| Height / Topology | Front `u_x` (mm) | Rear `u_x` (mm) | $\Delta_{\max}/\Delta_{\text{avg}}$ | ASCE 7 Table 12.3-1 | $A_x$ | Plan Twist (mrad) | Added Steel (kg) |
|---|---:|---:|---:|---|---:|---:|---:|
| `2L x 3B` `REAR_ONLY_OPEN_ROOF` | `2.171` | `0.096` | **`1.9157`** | Extreme (`> 1.40`) | `2.55` | `0.3993` | `0.0` (baseline `4,436 kg`) |
| `2L x 3B` `REAR_PLUS_ROOF_DIAPHRAGM` | `1.914` | `0.116` | **`1.8856`** | Extreme (`> 1.40`) | `2.47` | `0.3459` | `+508.6` |
| `2L x 3B` `C_BOX_REAR_ROOF_AND_OUTER_SIDES` | **`0.434`** | `0.179` | **`1.4158`** | Extreme (`> 1.40`) | `1.39` | **`0.0492`** | `+1,696.1` |
| `4L x 2B` `REAR_ONLY_OPEN_ROOF` | `12.193` | `0.421` | **`1.9333`** | Extreme (`> 1.40`) | `2.60` | `2.2641` | `0.0` (baseline `8,385 kg`) |
| `4L x 2B` `REAR_PLUS_ROOF_DIAPHRAGM` | `11.872` | `0.444` | **`1.9278`** | Extreme (`> 1.40`) | `2.58` | `2.1978` | `+339.0` |
| `4L x 2B` `C_BOX_REAR_ROOF_AND_OUTER_SIDES` | **`2.485`** | `0.769` | **`1.5273`** | Extreme (`> 1.40`) | `1.62` | **`0.3300`** | `+4,226.4` |

**Key 3D Structural Findings:**
1. **Why rear-only bracing severely twists the open front:** Concentrating lateral stiffness at `y = +2.60 m` pushes $\Delta_{\max}/\Delta_{\text{avg}}$ to `1.916` (`2L`) and `1.933` (`4L`), near the theoretical rigid-hinge ceiling (`2.00`), swinging the unbraced front elevation `22.7x`–`29.0x` further than the rear elevation.
2. **Why roof X-bracing alone is insufficient:** Adding horizontal roof X-bracing (`REAR_PLUS_ROOF_DIAPHRAGM`) without outer side-wall bracing barely improves $\Delta_{\max}/\Delta_{\text{avg}}$ (`1.886` / `1.928`), because the roof diaphragm rotates nearly rigidly in plan without transverse side walls at `x = 0` and `x = L_x` to carry the resisting Y-axis couple.
3. **What closing the 3D C-box achieves — and its honest code limit:** Adding outer end-wall X-bracing (`C_BOX_REAR_ROOF_AND_OUTER_SIDES`, keeping the front face 100% clear) slashes plan roof twist by **`8.12x` (`2L`) / `6.86x` (`4L`)** and front X-drift by **`5.00x` (`2L`) / `4.91x` (`4L`)**, cutting ASCE 7 torsional amplification $A_x$ from `2.55 -> 1.39` (`2L`) and `2.60 -> 1.62` (`4L`). However, because the front plane stays 100% open while uniform `HSS 80x80x6.3` diagonals make the `2.6 m` rear bays stiffer than the `5.2 m` roof/side spans, $\Delta_{\max}/\Delta_{\text{avg}}$ remains `1.416` (`2L`) and `1.527` (`4L`) — explicitly flagging that formal PE seismic design must either apply ASCE 7 torsional amplification $A_x$ or increase side-wall/roof diaphragm stiffness relative to the rear wall to reach `< 1.20`.

---

## 3. Pillars 2 & 3 — Biaxial ASCE 7 (`100/30` + `5%` Ecc), AISC 360-16 H1 & 3D Baseplate Vectors

Evaluating four orthogonal biaxial combinations (`LC_100X_30Y_POS/NEG`, `LC_30X_100Y_POS/NEG`) with conservative biaxial AISC 360-16 Eq. H1-1a / H1-1b ($\phi_c = \phi_b = 0.90$, sway $K = 2.0$ on unbraced axes):

| Height / Topology | Max `X` Drift (mm) | Max `Y` Drift (mm) | `H/400` Both Axes | Front Col IR | Rear Col IR | Brace IR | Front Base $M_{\text{res}}$ (kNm) | Rear Max Uplift (kN) |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `2L` `REAR_ONLY_OPEN_ROOF` | `2.22` | `4.36` (`H/1,008`) | PASS | `0.1531` | `0.0820` | `0.0293` | `11.71` | `0.00` |
| `2L` `REAR_PLUS_ROOF_DIAPHRAGM` | `2.00` | `4.57` (`H/963`) | PASS | `0.1519` | `0.0857` | `0.0322` | `11.47` | `0.00` |
| `2L` `C_BOX_REAR_ROOF_AND_OUTER_SIDES` | **`0.44`** | **`0.26`** (`H/17,068`) | **PASS** | **`0.0679`** | `0.0189` | `0.0946` | **`5.32`** (`-2.2x`) | **`3.38`** |
| `4L` `REAR_ONLY_OPEN_ROOF` | `12.48` | **`22.73`** (`H/370`) | **FAIL** | `0.2856` | `0.2449` | `0.0602` | `34.59` | `0.00` |
| `4L` `REAR_PLUS_ROOF_DIAPHRAGM` | `12.20` | **`23.48`** (`H/358`) | **FAIL** | `0.2898` | `0.2505` | `0.0619` | `35.15` | `0.00` |
| `4L` `C_BOX_REAR_ROOF_AND_OUTER_SIDES` | **`2.52`** | **`0.96`** (`H/8,761`) | **PASS** | **`0.0982`** | `0.0484` | `0.2148` | **`14.39`** (`-2.4x`) | **`36.32`** |

- **Out-of-plane Y-sway & foundation anchor uplift (`LC-MPG-008`, `IF-MPG-MEC-001`):**
  - On `4L x 2B`, both `REAR_ONLY` (`22.73 mm`) and `REAR_PLUS_ROOF` (`23.48 mm`) **fail `H/400 = 21.0 mm`** in unbraced Y-axis sway; closing the 3D C-box cuts Y-drift by **`16.93x` (`2L`) and `23.71x` (`4L`)** and front baseplate moment by **`2.20x` (`2L`) and `2.40x` (`4L`)**.
  - Crucially, bracing the rear + outer side walls concentrates biaxial overturning into the **rear corner columns**, introducing **`3.38 kN` (`2L`) and `36.32 kN` (`4L`) net anchor bolt uplift tension** (`rearMaxUplift_N`) alongside `137.2 kN` max corner compression (`4L`), directly informing `LC-MPG-008` concrete anchor tension verification.

---

## 4. Reproduction & Explicit Exclusions

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-space-frame \
  --output-dir builds/analysis/mpg-space-frame --json
```

Generates `result.json` (validated against `schemas/mpg-space-frame-result.schema.json`) and pure-ASCII CSP-safe `DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg`.

**Exclusions:** First-order linear-elastic 3D frame analysis excludes second-order P-Delta/P-delta geometric nonlinearity, Vlasov warping torsion, semi-rigid bolted joint flexibility, local HSS wall buckling, cyclic seismic weld fatigue, dynamic response-spectrum/time-history FEA, baseplate prying FEA, and PE structural certification.
