// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-RAIL-ARM-01 (DD06-FLT-005) CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT an anchor or hoist specification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 3200;      // Modular overhead gallery rail span length (DI-ARA-ENV-L001)
overall_width_mm = 1200;       // Overall overhead rail frame transverse width (DI-ARA-ENV-W001)
overall_height_mm = 2100;      // Gallery ceiling datum envelope (ENG-C04 clash; DI-ARA-ENV-H001)

stanchion_size_mm = 110;       // Square HSS stanchion column section width (mm)
baseplate_size_mm = 210;       // Floor anchor baseplate footprint width (mm)
baseplate_thick_mm = 20;       // Floor anchor baseplate thickness (mm)
anchor_pitch_mm = 1000;        // ACC-014 M8 wall anchor longitudinal pitch along back wall (DI-ARA-ANC-P001)
anchor_plate_w_mm = 180;       // M8 wall-anchor plate longitudinal width (mm)
anchor_plate_h_mm = 320;       // M8 wall-anchor plate vertical height (mm; 280 mm vertical bolt spacing matching synthetic-acms-rail-arm01.json)

rail_beam_h_mm = 140;          // Twin overhead longitudinal HSS rail beam depth (mm)
rail_beam_w_mm = 90;           // Twin overhead longitudinal HSS rail beam width (mm)
uhmwpe_strip_h_mm = 20;        // Recessed sacrificial UHMWPE wear strip thickness (flush in rail/trolley stack = 320 mm)

trolley_length_mm = 800;       // Translating twin-beam overhead trolley longitudinal length (mm)
trolley_travel_mm = 1200;      // Preview trolley longitudinal travel stroke along overhead rails (mm)
trolley_frame_h_mm = 180;      // Translating overhead trolley carriage structural height (mm)

arm_mast_length_mm = 840;      // Vertical articulated/telescoping service arm mast length (mm)
arm_mast_w_mm = 180;           // Vertical service arm mast section width (mm)
arm_reach_mm = 1100;           // Articulated service arm horizontal reach target (DI-ARA-RCH-001)
wrist_width_mm = 240;          // Tool-magazine quick-change wrist coupler plate width (mm)
wrist_height_mm = 180;         // Tool-magazine quick-change wrist coupler height (mm)

visual_detail = 24;            // Cylinder facet count ($fn)

// Kinematic preview fractions (0.0 = west home & stowed vertical arm, 1.0 = east travel & full reach).
trolley_x_frac = 0.0;          // Trolley travel position fraction along rail span [0.0..1.0]
arm_extend_frac = 0.0;         // Articulated/telescoping service arm horizontal extension fraction [0.0..1.0]
