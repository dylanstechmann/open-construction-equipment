<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-006A — OCE-MPG-01 2D Portal Frame Stiffness & Degraded Single-Bay Recovery Screen

- **Platform:** `OCE-MPG-01`
- **Analysis ID:** `AN-MPG-006A`
- **Status:** `SIMULATED_UNREVIEWED` (`acceptanceStatus: NOT_ASSESSED`, `reviewStatus: UNREVIEWED`, `physicalValidationPerformed: false`, `fabricationRelease: false`, `commercialDistributionInScope: false`, `structuralDesignStatus: TBD`)
- **Provenance:** AI-authored deterministic pure-Python standard-library concept calculation (`src/open_construction_equipment/mpg_frame.py`). Owner review pending; not PE-reviewed, not certified, and never permission to fabricate or erect hardware.
- **Trace IDs:** `DI-MPG-CAP-001`, `DI-MPG-ENV-H001`, `DI-MPG-ENV-L001`, `DI-MPG-PAY-001`, `DI-MPG-SAF-001`, `DI-MPG-STR-001`, `HZ-MPG-001`, `HZ-MPG-003`, `IF-MPG-MEC-001`, `IF-MPG-MEC-003`, `LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `SR-MPG-003`, `SR-MPG-007`

## 1. Purpose & Scope

`AN-MPG-001A` (`mpg_mechanics.py`) and `AN-MPG-003A` (`mpg_detail.py`) evaluated individual HSS column Euler/AISC E3 buckling and bolted/welded connection screens, leaving two structural and operational questions open:

1. **Coupled 2D Portal-Frame Stiffness & Combined Axial-Bending Interaction (`LC-MPG-001`, `LC-MPG-002`, `LC-MPG-008`, `DI-MPG-STR-001`):** How do lateral sway drift ($\Delta / H$), column base bending moments, and AISC 360 H1-1a / H1-1b axial-flexural interaction ratios compare between **unbraced sway frames** and **rear-plane diagonally braced frames** for both the `2L x 3B` compact gantry (`HSS 180x180x9.5`, $H = 4.4\ \text{m}$) and the `4L x 2B` vertical tower (`HSS 220x220x12.7`, $H = 8.4\ \text{m}$)?
2. **Degraded Single-Bay Failure Recovery (`DI-MPG-CAP-001`):** Under a single-point mechanical failure in one bay (`LIFT_LOCKOUT`, `SHUTTLE_JAM`, or `COMBINED_BAY_IMMOBILIZED`), which parked vehicles can still be evacuated to ground level `0` using fault-legal puzzle moves, and which vehicles are topologically trapped requiring manual technician recovery (`PR-MPG-002`)?

## 2. Formulation & Verification

### 2.1 Pure-Stdlib 2D Euler-Bernoulli Direct-Stiffness Solver

- Each node carries 3 plane-frame DOFs $[u_x,\ u_z,\ \theta_y]$ in local X-Z metres / radians (Z-up, CCW rotation positive).
- Columns and beams use the exact $6 \times 6$ local Euler-Bernoulli beam-column stiffness matrix ($EA/L$, $12EI/L^3$, $6EI/L^2$, $4EI/L$, $2EI/L$); rear-plane diagonal braces (`HSS 80x80x6.3`) use axial-only truss elements.
- Free DOFs $\mathbf{K}_{ff} \mathbf{u}_f = \mathbf{F}_f$ are solved with pure-Python Gaussian elimination using scaled partial pivoting.
- Every solved case verifies free-DOF equilibrium residual $\|\mathbf{K}_{ff}\mathbf{u}_f - \mathbf{F}_f\|_\infty < 10^{-7}\ \text{N}$ and global static equilibrium closure ($|\sum F_x| < 10^{-6}\ \text{N}$, $|\sum F_z| < 10^{-6}\ \text{N}$, $|\sum M_y| < 10^{-5}\ \text{N}\cdot\text{m}$).
- Member axial-bending interaction screens use AISC 360 Eq. H1-1a ($P_r/P_c + \frac{8}{9} M_r/M_c$ for $P_r/P_c \ge 0.2$) and Eq. H1-1b ($P_r/(2 P_c) + M_r/M_c$ for $P_r/P_c < 0.2$), with conservative elastic flexural screen capacity $M_c = \phi_b S F_y$ ($\phi_b = 0.90$) and AISC E3 compressive capacity $P_c = \phi_c P_n$ ($\phi_c = 0.90$).

### 2.2 Portal Frame Screening Summary (Live from `synthetic-mpg001.json`)

| Portal Case | Section / Bracing | Governing Lateral / Plane | Max Drift (mm) | Drift Ratio | Max Column Moment (kNm) | Governing AISC H1 IR | Max Baseplate Comp / Shear (kN) | Free-DOF Residual (N) |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| `2L3B_UNBRACED_SWAY` | `HSS 180x180x9.5` / `NONE` | `wind` (`20.59 kN`) | `3.29` | `H/1336` | `12.32` | `0.1300` (`H1-1b`, `COL_S0_C0`) | `17.26 / 8.39` | `2.36e-10` |
| `2L3B_DIAGONALLY_BRACED` | `HSS 180x180x9.5` / `HSS 80x80x6.3` | `wind` (`20.59 kN`) | `0.11` | `H/40410` | `0.44` | `0.0291` (`H1-1b`, `BRC_S0_B0_B`) | `27.38 / 5.61` | `1.96e-11` |
| `4L2B_TOWER_UNBRACED_SWAY` | `HSS 220x220x12.7` / `NONE` | `wind` (`26.21 kN`) | `15.41` | `H/545` | `37.04` | `0.2193` (`H1-1b`, `COL_S0_C0`) | `44.97 / 14.55` | `5.65e-09` |
| `4L2B_TOWER_DIAGONALLY_BRACED` | `HSS 220x220x12.7` / `HSS 80x80x6.3` | `seismic` (`29.33 kN`) | `0.29` | `H/29198` | `1.68` | `0.0525` (`H1-1b`, `BRC_S0_B1_B`) | `64.45 / 13.25` | `1.26e-10` |

**Key Structural Takeaways:**
- Rear-plane diagonal bracing cuts lateral sway drift by **`30.25x`** on `2L x 3B` (`3.29 mm -> 0.11 mm`) and **`53.56x`** on `4L x 2B` (`15.41 mm -> 0.29 mm`).
- Equally important for foundation/baseplate detailing (`LC-MPG-008`), bracing cuts column base bending moments by **`27.7x`** on `2L x 3B` (`12.32 -> 0.44 kNm`) and **`22.0x`** on `4L x 2B` (`37.04 -> 1.68 kNm`), transferring lateral shear into axial brace tension/compression (`6.76 kN` / `12.20 kN`) instead of bending anchor baseplates.

## 3. Degraded Single-Bay Failure Recovery (`DI-MPG-CAP-001`)

Using exact Dijkstra/BFS shortest-move search over `(empty_cells, target_cell)` with full-grid replay safety verification (zero double-occupancy, mutual-exclusion, or fault-rule violations, preserving steel pallet occupancy after ground vehicle drive-off):

- **`2L x 3B` Compact Gantry (`5` parked vehicles, open cell `(0,0)`):**
  - `LIFT_LOCKOUT` in any bay: `4/5` (`80.0%`) evacuable; only the upper stall above the faulted lift is trapped.
  - `SHUTTLE_JAM` in Bay 0 or Center Bay 1: drops to **`3/5` (`60.0%`)** evacuable because the jammed bay partitions Bay 2 from the open transfer lane, trapping `VEH_104` and `VEH_105`.
  - Worst single-point failure: **Bay 0 `COMBINED_BAY_IMMOBILIZED`** -> **`2/5` (`40.0%`)** evacuable (`VEH_103`, `VEH_104`, `VEH_105` trapped -> `PR-MPG-002`).
- **`4L x 2B` Vertical Tower (`7` parked vehicles, open cell `(0,0)`):**
  - Any single-bay `LIFT_LOCKOUT` eliminates every vertical transfer cycle in the 2-column grid, leaving only **`2/7` (`28.6%`)** evacuable.
  - Any ground-level `SHUTTLE_JAM` turns open cell `(0,0)` into a degree-1 dead-end leaf, likewise leaving only **`2/7` (`28.6%`)** evacuable.
  - Worst single-point failure: **Bay 0 `COMBINED_BAY_IMMOBILIZED`** -> **`1/7` (`14.3%`)** evacuable (6 upper vehicles trapped -> `PR-MPG-002`).

## 4. Reproduction Command

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment mpg-frame \
  --output-dir builds/analysis/mpg-frame
```

Emits `builds/analysis/mpg-frame/result.json` and `builds/analysis/mpg-frame/DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg`.

## 5. Exclusions & Open Gates

- `DI-MPG-STR-001` remains strictly **`TBD`** in `hardware/mpg01/design-inputs.json`.
- Excludes 3D nonlinear P-Delta FEA, torsional/out-of-plane buckling, connection semi-rigidity, local HSS compactness checks, site-specific wind/seismic code spectra, geotechnical slab punching-shear FEA, and physical evacuation trials.
