// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG4-MSERVE-SPINE CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a UL 263 fire-shutter or UL 489I release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 3600;          // 3-bay spine mock-up + 1.20 m turn vestibule X length (mm)
overall_width_mm = 2200;           // 1.50 m clear robot aisle + 0.70 m structural equipment bay Y width (mm)
overall_height_mm = 2700;          // Clear SPINE-2700 ceiling height datum Z (mm)

aisle_width_mm = 1500;             // Clear robot maintenance aisle Y width (mm)
bay_depth_mm = 700;                // Rear structural MEP cartridge bay Y depth (mm)
bay_pitch_mm = 760;                // Center-to-center modular bay pitch along X (mm; 3 bays + 60 mm columns = exact 1200 mm turn vestibule)
turn_vestibule_mm = 1200;          // Integrated zero-radius turn vestibule clear X width (mm)
mserve_length_mm = 850;            // M-SERVE holonomic chassis length along aisle X (mm)
mserve_width_mm = 600;             // M-SERVE holonomic chassis width facing bay Y (mm; 420 mm wheel track)
mserve_height_mm = 1400;           // M-SERVE stowed chassis + rear mast backstop height (mm)
outrigger_extend_mm = 600;         // Deployable twin front outrigger reach ahead of front axle into bay plinth (mm)
cartridge_height_mm = 1500;        // Representative modular MEP blade height inside bay (mm)

// Kinematic preview parameters (0.0 = stowed home inside exact 3600x2200x2700 mm envelope).
outrigger_frac = 0.0;              // Deployable front outrigger preview [0.0=stowed, 1.0=600 mm deployed]
cartridge_pull_frac = 0.0;         // Bay 2 cartridge side-approach pull preview [0.0=docked, 1.0=710 mm onto cradle]
visual_detail = 20;                // Cylinder facet count ($fn)
