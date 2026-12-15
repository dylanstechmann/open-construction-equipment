// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-MANIFOLD-6S CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT pressure-coupling sizing, NOT an electrical connector drawing.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 400;           // Universal 6-service manifold plate length along X (matches DI-V2M-ENV-L001 = 0.40 m)
overall_width_mm = 300;            // Universal 6-service manifold plate width/height along Y (matches DI-V2M-ENV-W001 = 0.30 m)
overall_height_mm = 140;           // Mated fixed + floating stack depth along Z (matches DI-V2M-ENV-H001 = 0.14 m)

plate_thick_mm = 18;               // Secondary-recycled 6061-T6 mating plate thickness (mm)
fixed_plate_z0_mm = 36;            // Fixed spine-side plate lower face Z datum above rear bulkhead base (mm)
float_plate_z0_mm = 84;            // Floating cartridge-side plate lower face Z datum when mated (mm)
float_plate_len_mm = 368;          // Floating mating plate length along X inside cam side arms (mm)
float_plate_wid_mm = 248;          // Floating mating plate width along Y inside cam bail handle (mm)
bulkhead_len_mm = 340;             // Rear cartridge bulkhead carrier frame length along X (mm)
bulkhead_wid_mm = 230;             // Rear cartridge bulkhead carrier frame width along Y (mm)
bulkhead_thick_mm = 18;            // Rear cartridge bulkhead carrier frame thickness (top flush at 140 mm)

cone_base_dia_mm = 36;             // Tapered alignment cone root dowel diameter (mm)
cone_tip_dia_mm = 14;              // Tapered alignment cone lead-in tip diameter (11 mm radial capture >= 10 mm)
cone_height_mm = 32;               // Tapered alignment cone overall height from fixed plate embed to tip (mm)
cone_x_offset_mm = 154;            // Alignment cone center X half-spacing (mm)
cone_y_offset_mm = 94;             // Alignment cone center Y half-spacing (mm)
receiver_od_mm = 48;               // Floating hardened cone-receiver bushing outer diameter (mm)
receiver_id_mm = 38;               // Floating hardened cone-receiver bushing mouth clearance bore (mm)

coupler_dia_mm = 42;               // F-SUP / F-RET DN20 flat-face dry-break coupler outer body diameter (mm)
con_coupler_dia_mm = 34;           // F-CON DN16 low-datum condensate dry-break coupler diameter (mm)
air_flange_od_mm = 96;             // F-AIR DN80 ventilation compression flange outer diameter (mm)
air_bore_id_mm = 74;               // F-AIR DN80 clear internal air duct bore diameter (mm)
isolator_dia_mm = 34;              // 6-DOF elastomeric compliance mount puck outer diameter (mm)
isolator_x_offset_mm = 132;        // Compliance isolator center X half-spacing (mm)
isolator_y_offset_mm = 86;         // Compliance isolator center Y half-spacing (mm)

cam_lever_len_mm = 170;            // Dual-eccentric cam-lever arm length for <= 120 N handle actuation (mm)
cam_pivot_y_mm = -35;              // Cam-lever pivot shaft Y coordinate on side clevises (mm)
cam_pivot_z_mm = 86;               // Cam-lever pivot shaft Z coordinate (mm)
cam_arm_x_mm = 193;                // Side cam-lever arm center X half-spacing inside 400 mm envelope (mm)
cam_disc_dia_mm = 38;              // Eccentric cam cheek disc diameter (mm)
mate_stroke_mm = 48;               // Kinematic preview axial separation stroke along +Z (mm)

// Kinematic preview fractions (0.0 = mated & locked inside 400x300x140 mm home, 1.0 = unmated & unlatched).
mate_gap_frac = 0.0;               // Axial mating separation preview [0.0..1.0]
cam_lock_frac = 0.0;               // Dual-eccentric cam-lever release swing preview [0.0..1.0]
visual_detail = 24;                // Cylinder facet count ($fn)
