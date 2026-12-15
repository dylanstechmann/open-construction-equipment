// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-SPINE-2700 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural building sizing, NOT a fire-assembly listing.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 2400;          // Modular two-bay structural service spine length along X (DI-V2B-ENV-L001 = 2.40 m)
overall_width_mm = 2200;           // Total transverse spine width along Y: 100 steel + 600 bay + 1500 aisle (DI-V2B-ENV-W001)
overall_height_mm = 2700;          // Full clear floor-to-ceiling spine height along Z (DI-V2B-ENV-H001 = 2.70 m; ENG-C04 closed)

aisle_width_mm = 1500;             // Unobstructed column-free clear floor aisle width (DI-V2B-AIS-001 = 1.50 m; +300 mm margin)
bay_depth_mm = 600;                // Internal MEP cartridge bay depth with 0 mm exterior wall recess (DI-V2B-BAY-001 = 0.60 m)
bay_width_mm = 1000;               // Nominal single modular MEP bay clear width along X (mm)
cartridge_height_mm = 1800;        // Maximum modular MEP blade cartridge height (DI-V2B-BLD-001 = 1.80 m; +405 mm overhead)
channel_depth_mm = 100;            // Rear through-bolted structural steel spine channel / HSS depth (mm)
shutter_thick_mm = 60;             // 60-minute fire-rated insulated hinged bay shutter panel thickness (mm)

floor_deck_thick_mm = 40;          // Structural floor datum deck slab thickness at z = 0..40 (mm)
roof_beam_h_mm = 120;              // Top cantilevered structural ceiling portal beam depth (flush at z = 2700 mm)
jamb_col_w_mm = 80;                // Front bay-divider vertical steel jamb column width (mm)
bay_x_center_mm = 580;             // Bay 1 (-X) and Bay 2 (+X) center X offset inside 2400 mm module (mm)
blade_width_mm = 600;              // Modular thermal/ERV and switchgear blade width along X (mm)
blade_depth_mm = 460;              // Modular blade housing depth inside 600 mm bay leaving rear manifold & front shutter room (mm)
cartridge_pull_stroke_mm = 620;    // Preview side-approach extraction stroke along -Y into 1500 mm clear aisle (mm)
manifold_w_mm = 400;               // Rear ACMS-V2-MANIFOLD-6S docking plate width along X (mm)
manifold_h_mm = 300;               // Rear ACMS-V2-MANIFOLD-6S docking plate height along Z (mm)

aisle_front_y_mm = -overall_width_mm / 2;
bay_front_y_mm = aisle_front_y_mm + aisle_width_mm;
bay_back_y_mm = bay_front_y_mm + bay_depth_mm;
spine_back_y_mm = overall_width_mm / 2;
roof_beam_z0_mm = overall_height_mm - roof_beam_h_mm;

// Kinematic preview fractions (0.0 = fire shutters closed & blade seated inside 2400x2200x2700 mm, 1.0 = open & pulled).
shutter_open_frac = 0.0;           // 60-min fire-rated hinged bay shutter opening preview [0.0..1.0]
cartridge_pull_frac = 0.0;         // Bay 1 1.80 m thermal blade extraction preview into 1.50 m aisle [0.0..1.0]
visual_detail = 24;                // Cylinder facet count ($fn)
