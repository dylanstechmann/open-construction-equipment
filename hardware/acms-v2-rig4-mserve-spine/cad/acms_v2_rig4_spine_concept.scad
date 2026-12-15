// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG4-MSERVE-SPINE CONCEPT ENVELOPE ONLY (3600 x 2200 x 2700 mm 3-Bay Spine Mock-Up + M-SERVE).
// Full-scale 1.50 m aisle + exact 1.20 m clear zero-radius turn vestibule, 3 modular MEP bays (760 mm pitch)
// with 4x M12 rails, 60-min motorized fire shutters, MANIFOLD-6S docks, DN 40-75 acrylic drain loop, and M-SERVE
// 0.85x0.60x1.40 m holonomic test mule in true side-approach (0.60 m face toward bay, 0.42 m wheel track,
// 0.60 m deployable outriggers extending under bay plinth, and recessed rear T10 mechanical tow hitch).
// NOT fabrication CAD, NOT structurally validated, NOT a fire-rating or electrical safety release.

include <parameters.scad>

$fn = visual_detail;

col_w = 60;
floor_z = 40;
aisle_y_min = -overall_width_mm / 2;               // -1100 mm
bay_front_y = aisle_y_min + aisle_width_mm;        // +400 mm
bay_back_y = bay_front_y + bay_depth_mm;           // +1100 mm
bay_zone_start_x = -overall_length_mm / 2;         // -1800 mm
bay_zone_end_x = bay_zone_start_x + 3 * bay_pitch_mm + col_w;  // +540 mm
right_end_col_x = bay_zone_end_x + turn_vestibule_mm;          // +1740 mm (exact 1200 mm clear vestibule)
vestibule_cx = bay_zone_end_x + turn_vestibule_mm / 2;         // +1140 mm
bay1_x = bay_zone_start_x + col_w / 2 + 0.5 * bay_pitch_mm;    // -1390 mm
bay2_x = bay_zone_start_x + col_w / 2 + 1.5 * bay_pitch_mm;    // -630 mm
bay3_x = bay_zone_start_x + col_w / 2 + 2.5 * bay_pitch_mm;    // +130 mm
cart_depth_mm = bay_depth_mm - 200;                            // 500 mm cartridge depth
out_ext = outrigger_frac * outrigger_extend_mm;
cart_pull = cartridge_pull_frac * 710;                         // 0 = docked (+710 CG), 1.0 = centered on cradle (0 CG)

module spine_structural_shell() {
    // Concrete/steel test floor slab (exact 3600 x 2200 mm footprint, z = 0..40)
    color("SlateGray")
        translate([-overall_length_mm / 2, -overall_width_mm / 2, 0])
            cube([overall_length_mm, overall_width_mm, floor_z]);

    // Structural HSS 60x60 corner & bay divider uprights rising cleanly to z = 2700 mm
    color("DarkSlateGray") {
        for (i = [0 : 3]) {
            translate([bay_zone_start_x + i * bay_pitch_mm, bay_back_y - col_w, floor_z - 8])
                cube([col_w, col_w, overall_height_mm - floor_z + 8]);
        }
        translate([right_end_col_x, bay_back_y - col_w, floor_z - 8])
            cube([col_w, col_w, overall_height_mm - floor_z + 8]);
        // Front aisle perimeter columns defining exact 3600 x 2200 x 2700 envelope & 1200 mm clear vestibule
        for (px = [bay_zone_start_x, bay_zone_end_x - col_w, right_end_col_x]) {
            translate([px, aisle_y_min, floor_z - 8])
                cube([col_w, col_w, overall_height_mm - floor_z + 8]);
        }
        // Top longitudinal portal beams (inset slightly in Z/Y where meeting columns to avoid coplanar artifacts)
        for (py = [aisle_y_min + 4, bay_front_y, bay_back_y - col_w + 4]) {
            translate([-overall_length_mm / 2 + 4, py, overall_height_mm - col_w + 4])
                cube([overall_length_mm - 8, col_w - 8, col_w - 8]);
        }
        // Top cross tie-beams inset cleanly inside longitudinal rails
        for (px = [bay_zone_start_x + 6, bay_zone_end_x - col_w + 6, right_end_col_x + 6]) {
            translate([px, aisle_y_min + 8, overall_height_mm - col_w + 8])
                cube([col_w - 12, overall_width_mm - 16, col_w - 16]);
        }
        // Rear bay backing shear wall spanning bays 1-3 cleanly into end columns
        translate([bay_zone_start_x + 4, bay_back_y - 40, floor_z - 8])
            cube([3 * bay_pitch_mm + col_w - 8, 36, overall_height_mm - floor_z - 24]);
        // Overhead 60-min fire-shutter header box spanning bays 1-3 above z = 2360 mm
        translate([bay_zone_start_x + col_w - 8, bay_front_y - 4, 2360])
            cube([3 * bay_pitch_mm - col_w + 16, 84, 280]);
    }
}

module modular_bays_and_drain_loop() {
    // Bay 1: Hermetic R290/CO2 thermal blade resting on twin steel stanchions
    color("SteelBlue") {
        for (sx = [-290, 246]) {
            translate([bay1_x + sx, bay_front_y + 60, floor_z - 8])
                cube([44, bay_depth_mm - 120, 796]);
        }
    }
    color("SandyBrown")
        translate([bay1_x - 280, bay_front_y + 60, 820])
            cube([560, cart_depth_mm, cartridge_height_mm]);

    // Bay 2: Active swappable 250 kg SSCB/thermal cartridge + MANIFOLD-6S dock plate
    // Twin side stanchions at bay2_x +/- 300 leave clear center plinth lane for 600 mm M-SERVE outriggers
    color("DodgerBlue")
        translate([bay2_x - 200, bay_back_y - 84, 1180])
            cube([400, 50, 300]);
    color("SteelBlue") {
        for (sx = [-324, 280]) {
            translate([bay2_x + sx, bay_front_y + 60, floor_z - 8])
                cube([44, bay_depth_mm - 120, 796]);
        }
    }
    color("SkyBlue")
        translate([bay2_x - 280, bay_front_y + 60 - cart_pull, 820])
            cube([560, cart_depth_mm, cartridge_height_mm]);

    // Bay 3: Hydronic test rack + transparent DN 40/50/75 acrylic swept-elbow branch-drain loop
    color("MediumSeaGreen")
        translate([bay3_x - 280, bay_front_y + 90, floor_z - 8])
            cube([560, bay_depth_mm - 200, 968]);
    color("Cyan") {
        // Horizontal upper & lower DN 40/50 acrylic legs + oversized elbow spheres + vertical return
        translate([bay3_x - 240, bay_front_y + 60, 1240])
            rotate([0, 90, 0])
                cylinder(d = 56, h = 480);
        translate([bay3_x - 240, bay_front_y + 60, 1020])
            rotate([0, 90, 0])
                cylinder(d = 56, h = 480);
        translate([bay3_x + 240, bay_front_y + 60, 1020])
            cylinder(d = 56, h = 220);
        translate([bay3_x + 240, bay_front_y + 60, 1240]) sphere(d = 68);
        translate([bay3_x + 240, bay_front_y + 60, 1020]) sphere(d = 68);
        // Support standoffs tying drain loop rigidly to Bay 3 rack
        for (rx = [-170, 130]) {
            translate([bay3_x + rx, bay_front_y + 40, 960])
                cube([36, 110, 310]);
        }
    }

    // Turn vestibule floor reference ring (1040 mm diagonal centered inside exact 1200 mm clear vestibule)
    color("ForestGreen")
        translate([vestibule_cx, aisle_y_min + aisle_width_mm / 2, floor_z - 6])
            cylinder(d = 1040, h = 12);
}

module m_serve_holonomic_mule() {
    // True side-approach alignment facing Bay 2 (+Y): 0.60 m face toward bay, 100 mm clear of bay front (ry = 0)
    rx = bay2_x;
    ry = 0;

    // 4x swerve wheel pods (0.42 m side-approach wheel track at y = +/-210 mm, overlapping 4 mm into floor & chassis)
    color("DimGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([rx + sx * 310, ry + sy * 210, 116])
                    rotate([0, 90, 0])
                        cylinder(d = 160, h = 72, center = true);
            }
        }
    }
    // 220 kg low-CG holonomic chassis (850 mm along aisle X x 600 mm facing bay Y)
    color("Orange")
        translate([rx - mserve_length_mm / 2, ry - mserve_width_mm / 2, 124])
            cube([mserve_length_mm, mserve_width_mm, 416]);

    // Scissor lift + cradle deck (z = 724..824 aligning cleanly with z = 820 Bay 2 blade) + rear mast backstop up to floor_z + mserve_height_mm
    color("Silver") {
        translate([rx - 300, ry - 210, 528])
            cube([600, 420, 208]);
        translate([rx - 320, ry - 260, 724])
            cube([640, 520, 100]);
        // Vertical rear mast backstop strictly behind pulled cartridge envelope (y = -296..-254, top z = 1440)
        translate([rx - 220, ry - mserve_width_mm / 2 + 4, 528])
            cube([440, 42, floor_z + mserve_height_mm - 528]);
    }

    // Deployable twin front outrigger beams extending +600 mm ahead of front axle (y_out = +810 mm under Bay 2 plinth)
    color("Crimson") {
        for (sx = [-1, 1]) {
            translate([rx + sx * 210 - 28, ry + 110, 180])
                cube([56, 150 + out_ext, 64]);
            pad_z = 110 - outrigger_frac * 74;  // 110 mm stowed -> 36 mm (4 mm embed on z = 40 floor when deployed)
            translate([rx + sx * 210 - 50, ry + 160 + out_ext, pad_z])
                cube([100, 100, 188 - pad_z + 30]);
        }
    }

    // Recessed rear T10 mechanical tow bar & spring-brake release pocket flush inside 600 mm stowed Y envelope
    color("DarkRed")
        translate([rx - 90, ry - mserve_width_mm / 2, 220])
            cube([180, 110, 80]);
}

module acms_v2_rig4_spine_assembly() {
    spine_structural_shell();
    modular_bays_and_drain_loop();
    m_serve_holonomic_mule();
}

acms_v2_rig4_spine_assembly();
