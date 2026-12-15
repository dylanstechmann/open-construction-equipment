// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-PRESS CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT press-frame structural sizing, NOT an ASME or ISO 16092 certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 6060;          // ISO 1CC 20-ft HC container overall length along X (matches DI-V2P-ENV-L001 = 6.06 m)
overall_width_mm = 2440;           // ISO 1CC 20-ft HC container overall width along Y (matches DI-V2P-ENV-W001 = 2.44 m)
overall_height_mm = 2890;          // ISO 1CC 20-ft HC container overall height along Z (matches DI-V2P-ENV-H001 = 2.89 m)

frame_post_mm = 200;               // Four ISO structural corner post square width (mm)
skid_height_mm = 240;              // Welded perimeter base skid structural depth along Z (mm)
roof_rail_h_mm = 180;              // Upper ISO longitudinal and end header rail depth along Z (mm)
corner_cast_l_mm = 220;            // ISO corner casting longitudinal length (mm)
corner_cast_w_mm = 220;            // ISO corner casting transverse width (mm)
corner_cast_h_mm = 140;            // ISO corner casting vertical height (mm)

platen_length_mm = 1700;           // Dual-cavity guided upper compaction platen length along X (mm)
platen_width_mm = 900;             // Dual-cavity guided upper compaction platen width along Y (mm)
platen_thick_mm = 190;             // Upper compaction platen visual slab thickness (mm)
cylinder_od_mm = 460;              // Twin 3.4125 MN compaction hydraulic cylinder outer diameter (mm)
cylinder_rod_d_mm = 250;           // Twin compaction cylinder piston rod diameter (mm)
tie_rod_d_mm = 170;                // Four pre-stressed forged tension tie-rod diameter (mm)
tie_rod_x_half_mm = 840;           // Half longitudinal spacing of 4-column tie-rods (mm)
tie_rod_y_half_mm = 540;           // Half transverse spacing of 4-column tie-rods (mm)

block_length_mm = 750;             // Interlocking hollow-core macro-block length (matches AN-V2P-001A = 0.75 m)
block_width_mm = 350;              // Interlocking hollow-core macro-block width (matches AN-V2P-001A = 0.35 m)
block_height_mm = 400;             // Interlocking hollow-core macro-block height (matches AN-V2P-001A = 0.40 m)

hopper_width_mm = 1650;            // West raw mineral earth feed hopper upper width along Y (mm)
hopper_length_mm = 1260;           // West raw mineral earth feed hopper upper length along X (mm)
conveyor_length_mm = 1550;         // East powered outfeed roller conveyor length along X (mm)
conveyor_width_mm = 880;           // East powered outfeed roller conveyor width along Y (mm)
conveyor_deck_z_mm = 940;          // Top of outfeed conveyor transfer rollers above z=0 (mm)

ram_travel_mm = 240;               // Preview upper platen approach + 120 mm compaction stroke (mm)
ejector_travel_mm = 400;           // Preview lower hydraulic ejector stroke lifting blocks from mold box (mm)

// Kinematic preview fractions (0.0 = retracted home matching 6060x2440x2890 mm, 1.0 = full stroke preview).
ram_stroke_frac = 0.0;             // Twin 3.4125 MN compaction ram descent preview (0.0 = retracted top, 1.0 = pressed)
ejector_frac = 0.0;                // Lower hydraulic block ejector lift preview (0.0 = seated in die, 1.0 = ejected)
visual_detail = 24;
