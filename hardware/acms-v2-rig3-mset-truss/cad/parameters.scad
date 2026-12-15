// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG3-MSET-TRUSS CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT an ASME B30 / EN 13001 crane release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 7500;          // Proof-bay overall X envelope including mast baseplates & monuments (mm)
overall_width_mm = 3000;           // Proof-bay overall Y envelope across outrigger baseplates (mm)
overall_height_mm = 4200;          // Proof-bay overall Z height to top of twin stub masts (mm)

truss_span_mm = 6000;              // Clear open-web triangular truss bay span between mast faces (mm)
truss_depth_mm = 1000;             // Triangular truss vertical chord-to-chord depth (mm)
truss_base_width_mm = 1000;        // Bottom dual-chord Y spacing (mm)
chord_od_mm = 88.9;                // 3x CHS 88.9 x 5.0 mm S355 steel chord outer diameter (mm)
web_od_mm = 48.3;                  // CHS 48.3 x 3.2 mm Warren diagonal bracing OD (mm)
mast_size_mm = 160;                // HSS 160 x 160 x 8 mm stub climbing mast column width (mm)
trolley_length_mm = 920;           // Travelling setter trolley X frame length (mm)
block_length_mm = 750;             // Full-scale dry-pressed interlocking macro-block X length (mm)
block_width_mm = 350;              // Macro-block Y thickness (mm)
block_height_mm = 400;             // Macro-block Z height (mm)

// Kinematic preview parameters (trolley_x_frac = 0.5, hoist_z_frac = 0.0 -> centered home inside 7500x3000x4200 mm).
trolley_x_frac = 0.5;              // Trolley travel preview along 6 m bay [0.0=left, 0.5=midspan, 1.0=right]
hoist_z_frac = 0.0;                // Active Z-servo extension preview [0.0=retracted, 1.0=900 mm lowered]
visual_detail = 20;                // Cylinder/sphere facet count ($fn)
