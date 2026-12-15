// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG1-MANIFOLD-BENCH CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a pressure or hipot enclosure rating.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 1200;          // Welded HSS 80x80x6 mm test bench frame X length (mm)
overall_width_mm = 900;            // Welded test bench frame Y width (mm)
overall_height_mm = 1100;          // Welded test bench frame Z height (mm)

tube_size_mm = 80;                 // HSS 80x80x6 mm structural frame member width (mm)
table_top_z_mm = 320;              // Lower instrumentation deck top Z datum (mm)
bulkhead_x_mm = -220;              // Fixed spine-side manifold mounting bulkhead X position (mm)
manifold_len_mm = 400;             // MANIFOLD-6S plate width along Y in vertical bench mount (mm)
manifold_wid_mm = 300;             // MANIFOLD-6S plate height along Z in vertical bench mount (mm)
manifold_thick_mm = 18;            // MANIFOLD-6S mating plate thickness (mm)
cone_base_dia_mm = 36;             // Tapered alignment cone root diameter (mm)
cone_tip_dia_mm = 14;              // Tapered alignment cone lead-in tip diameter (mm)
cone_height_mm = 32;               // Tapered alignment cone length (mm)
z_stroke_mm = 48;                  // Axial mating ball-screw approach stroke along X (mm)

// Kinematic preview parameters (0.0 = mated home inside exact 1200x900x1100 mm envelope).
stage_dx_mm = 0.0;                 // Injected lateral Y offset preview [-10..+10 mm]
stage_dy_mm = 0.0;                 // Injected vertical Z offset preview [-10..+10 mm]
mate_z_frac = 0.0;                 // Axial separation preview [0.0=mated, 1.0=48 mm open]
cam_lock_frac = 0.0;               // Cam-lever actuator swing preview [0.0=locked, 1.0=85 deg open]
visual_detail = 24;                // Cylinder facet count ($fn)
