// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG2-MPRESS-DIE CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a die-strength or press rating.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 320;           // Outer split-wedge containment bolster X envelope (mm)
overall_width_mm = 320;            // Outer split-wedge containment bolster Y envelope (mm)
overall_height_mm = 480;           // Total assembled Rig 2B bench die stack Z height at home (mm)

bolster_base_h_mm = 30;            // Grounded base plate thickness resting at z = 0 (mm)
spacer_h_mm = 60;                  // Lower ejector spacer rail height above base plate (mm)
die_body_h_mm = 300;               // Die bore & split-wedge housing height (z = 90..390 mm)
cavity_side_mm = 150;              // Nominal square coupon cavity width/depth (mm)
wear_plate_thick_mm = 25;          // Movable hardened AR400/H13 wear wall thickness (mm)
wedge_base_thick_mm = 28;          // 5-deg self-locking steel wedge mean thickness (mm)
outer_wall_thick_mm = 32;          // Outer bolted containment bolster cheek thickness (mm)
core_pin_dia_mm = 100.1;           // Mode B central tapered hollow-core mandrel mean diameter (35% void)
min_earth_web_mm = 24.6;           // Minimum uniform compacted-earth perimeter web around central core pin (mm)
shear_key_h_mm = 15;               // Trapezoidal interlocking shear-key relief height (mm)
upper_punch_h_mm = 90;             // Upper punch head stack above die top (z = 390..480 mm at home)
mount_hole_pitch_mm = 240;         // Bolster tie-down bolt hole pitch (mm)

// Kinematic & mode preview parameters (0.0 = home inside exact 320x320x480 mm envelope).
ram_stroke_frac = 0.0;             // Upper compaction punch stroke preview [0.0..1.0] (45 mm travel)
wedge_release_frac = 0.0;          // Post-unload 5-deg wedge retraction preview [0.0..1.0] (4 mm axial -> 0.35 mm relief)
hollow_core_mode = 1;              // 1 = Mode B 35% central hollow-core pin installed (24.6 mm web), 0 = Mode A solid coupon
visual_detail = 24;                // Cylinder facet count ($fn)
