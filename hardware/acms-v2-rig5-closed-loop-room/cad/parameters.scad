// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG5-CLOSED-LOOP-ROOM CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a seismic or occupancy building permit release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 6000;          // Proof-room + integrated SPINE-2700 X envelope (mm)
overall_width_mm = 4500;           // 3x coupled 1500 mm dry-stack piers Y envelope (mm)
overall_height_mm = 3800;          // 200 slab + 2700 wall + 650 vault rise + 250 voussoir = 3800 mm exact

slab_thick_mm = 200;               // Reinforced foundation datum slab thickness (mm)
wall_thick_mm = 350;               // Dry-pressed interlocking hollow-core macro-block thickness (mm)
wall_height_mm = 2700;             // Dry-stacked wall height from slab top to vault springing (mm); L_u=2900 mm
pier_count = 3;                    // Coupled rocking piers along 4500 mm Y wall length
fuse_gap_mm = 16;                  // Controlled vertical joint between coupled piers bridged by S235 O-fuses (mm)
vault_span_mm = 4500;              // Outer wall-to-wall funicular compression vault X span (mm)
vault_rise_mm = 650;               // Parabolic compression vault rise (mm) -> 3350 mm clear crown height
vault_thick_mm = 250;              // Dry-stacked vault voussoir radial thickness (mm)
spine_aisle_mm = 1500;             // Integrated east SPINE-2700 clear corridor width (mm)
glazing_w_mm = 1200;               // Dry-gasket glazing cassette width (Head #5) (mm)
glazing_h_mm = 2100;               // Dry-gasket glazing cassette height (Head #5) (mm)

// Kinematic preview parameters (0.0 = home inside exact 6000x4500x3800 mm envelope).
vault_centering_frac = 0.0;        // Reusable folding steel vault centering drop [0.0=locked against intrados, 1.0=200 mm dropped]
fuse_swap_frac = 0.0;              // Bolted S235 O-connector seismic fuse extraction preview [0.0=bolted, 1.0=120 mm pulled]
visual_detail = 20;                // Cylinder facet count ($fn)
