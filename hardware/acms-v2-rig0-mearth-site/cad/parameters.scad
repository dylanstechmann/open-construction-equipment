// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG0-MEARTH-SITE CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a geotechnical or site permit release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 6000;       // Multi-soil proof pit + M-EARTH ramp/bay X envelope (mm)
overall_width_mm = 4500;        // Multi-soil proof pit + dewatering sump + plate-load reaction bay Y envelope (mm)
overall_height_mm = 2800;       // Base pit wall + reaction gantry / raised boom mast Z envelope (mm)

base_slab_thick_mm = 200;       // Reinforced concrete containment floor thickness (mm)
pit_wall_thick_mm = 250;        // Perimeter retaining curb thickness (mm)
pit_wall_height_mm = 900;       // Multi-soil test cell containment wall height above slab (mm)

// M-EARTH compact electric crawler envelope (1800 mm outer track stance, 340 mm shoes -> 730 mm half-track)
crawler_length_mm = 2850;       // Tracked undercarriage X length (mm)
crawler_width_mm = 1800;        // Outer track stance Y width (mm)
track_shoe_w_mm = 340;          // Individual track shoe width (mm)
track_height_mm = 520;          // Track frame height (mm)
turret_height_mm = 680;         // Upper battery/PTO/NIR-XRF hopper turret height (mm)

// Subsystems inside 6000x4500x2800 mm proof bay
sump_diam_mm = 600;             // Dupuit-Thiem radial dewatering sump well diameter (mm)
plate_diam_mm = 300;            // 300 mm hydraulic plate-load bearing test disk diameter (mm)
gantry_post_mm = 180;           // Reaction gantry upright square tube width (mm)
gpr_bar_width_mm = 1600;        // Subsurface GPR/EM utility scan array width (mm)

// Kinematic preview parameters (0.0 = home inside exact 6000x4500x2800 mm envelope).
boom_lift_frac = 0.0;           // Articulated boom & rotary head lift [0.0=home, 1.0=+320 mm raised]
pile_drive_frac = 0.0;          // Helical screw-pile drive stroke [0.0=indexed in soil, 1.0=-350 mm driven]
visual_detail = 20;             // Cylinder facet count ($fn)
