// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG3-MSET-TRUSS CONCEPT ENVELOPE ONLY (7500 x 3000 x 4200 mm M-SET Proof Bay).
// 6.0 m open-web triangular truss (3x CHS 88.9x5.0 mm + Warren lacing + midspan bolted splice),
// twin HSS 160x160 stub climbing masts with mechanical pawls, travelling 200 Hz active-Z trolley,
// non-spalling green-block gripper holding a 35% hollow-core block, and dual total-station monuments.
// NOT fabrication CAD, NOT structurally validated, NOT a crane or lifting safety release.

include <parameters.scad>

$fn = visual_detail;

bottom_chord_z = 3080;
top_chord_z = bottom_chord_z + truss_depth_mm;
half_base_y = truss_base_width_mm / 2;
mast_x = truss_span_mm / 2 + mast_size_mm / 2;  // 3080 mm center -> inner face at +/-3000 mm
trolley_x = -2000 + trolley_x_frac * 4000;
hoist_drop_mm = hoist_z_frac * 900;

module strut_between(p1, p2, d) {
    hull() {
        translate(p1) sphere(d = d);
        translate(p2) sphere(d = d);
    }
}

module twin_stub_climbing_masts() {
    // Ground baseplates defining exact 7500 x 3000 mm footprint + twin 4200 mm stub climbing portals
    color("DarkSlateGray") {
        // Left & right structural baseplates (x = -3750..-2900 and +2900..+3750, y = -1500..+1500, z = 0..36)
        for (sx = [-1, 1]) {
            translate([sx < 0 ? -overall_length_mm / 2 : (overall_length_mm / 2 - 850), -overall_width_mm / 2, 0])
                cube([850, overall_width_mm, 36]);
        }
        // Twin longitudinal floor tie-rails + central masonry test datum slab uniting baseplates
        for (sy = [-1, 1]) {
            translate([-overall_length_mm / 2 + 100, sy * 950 - 70, 0])
                cube([overall_length_mm - 200, 140, 36]);
        }
        translate([-2150, -1020, 0])
            cube([4300, 2040, 36]);
        // Four vertical HSS 160x160 stub climbing columns rising cleanly from z = 30 to z = 4200 mm
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * mast_x - mast_size_mm / 2, sy * half_base_y - mast_size_mm / 2, 30])
                    cube([mast_size_mm, mast_size_mm, overall_height_mm - 30]);
                // Diagonal gusset knees bracing each mast to wide Y baseplate
                strut_between([sx * mast_x, sy * (overall_width_mm / 2 - 140), 36],
                              [sx * mast_x, sy * half_base_y, 1300], 70);
            }
            // Portal cross-beams at truss saddle (z = 2990..3150) and mast cap (z = 4040..4200)
            translate([sx * mast_x - mast_size_mm / 2, -half_base_y - mast_size_mm / 2, bottom_chord_z - mast_size_mm])
                cube([mast_size_mm, truss_base_width_mm + mast_size_mm, mast_size_mm]);
            translate([sx * mast_x - mast_size_mm / 2, -half_base_y - mast_size_mm / 2, overall_height_mm - mast_size_mm])
                cube([mast_size_mm, truss_base_width_mm + mast_size_mm, mast_size_mm]);
        }
    }
    // Red positive mechanical climbing pawl collars at z = 2850..3010
    color("Crimson") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * mast_x - mast_size_mm / 2 - 24, sy * half_base_y - mast_size_mm / 2 - 24, bottom_chord_z - 260])
                    cube([mast_size_mm + 48, mast_size_mm + 48, 120]);
            }
        }
    }
}

module open_web_triangular_truss() {
    // 3x CHS 88.9 mm chords spanning x = -mast_x..+mast_x
    color("RoyalBlue") {
        for (sy = [-1, 1]) {
            translate([-mast_x, sy * half_base_y, bottom_chord_z])
                rotate([0, 90, 0])
                    cylinder(d = chord_od_mm, h = 2 * mast_x);
        }
        translate([-mast_x, 0, top_chord_z])
            rotate([0, 90, 0])
                cylinder(d = chord_od_mm, h = 2 * mast_x);
    }

    // CHS 48.3 mm Warren diagonal lacing across 6 panels (x = -3000..+3000, 1000 mm pitch) + bottom cross-ties
    color("SlateGray") {
        for (i = [0 : 5]) {
            x0 = -truss_span_mm / 2 + i * 1000;
            xm = x0 + 500;
            x1 = x0 + 1000;
            for (sy = [-1, 1]) {
                strut_between([x0, sy * half_base_y, bottom_chord_z], [xm, 0, top_chord_z], web_od_mm);
                strut_between([xm, 0, top_chord_z], [x1, sy * half_base_y, bottom_chord_z], web_od_mm);
            }
            strut_between([x0, -half_base_y, bottom_chord_z], [x0, half_base_y, bottom_chord_z], web_od_mm);
        }
        strut_between([truss_span_mm / 2, -half_base_y, bottom_chord_z],
                      [truss_span_mm / 2, half_base_y, bottom_chord_z], web_od_mm);
    }

    // Midspan 4x M20 Gr 10.9 bolted flange splices at x = 0:
    // bottom chords use top-offset bolted gusset flanges (z >= bottom_chord_z - 12) so trolley rollers clear x = 0 at any travel frac
    color("Goldenrod") {
        for (sy = [-1, 1]) {
            translate([-24, sy * half_base_y - 78, bottom_chord_z - 12])
                cube([48, 156, 124]);
        }
        translate([-24, 0, top_chord_z])
            rotate([0, 90, 0])
                cylinder(d = chord_od_mm + 96, h = 48);
    }
}

module trolley_and_green_block_gripper() {
    // Trolley chassis suspended cleanly below bottom chords (z = 2830..3000) via 4 wheel-bogie hangers at x = +/-360
    color("DeepSkyBlue") {
        translate([trolley_x - trolley_length_mm / 2, -half_base_y - 70, bottom_chord_z - 250])
            cube([trolley_length_mm, truss_base_width_mm + 140, 170]);
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([trolley_x + sx * 360 - 45, sy * half_base_y - 52, bottom_chord_z - 88])
                    cube([90, 104, 48]);
            }
        }
    }
    // Telescoping 200 Hz active Z-servo mast
    mast_len = 830 + hoist_drop_mm;
    head_z = bottom_chord_z - 250 - mast_len;
    color("Silver") {
        translate([trolley_x - 110, -110, head_z])
            cube([220, 220, mast_len + 40]);
    }
    // Quick-change non-spalling green-block gripper (Head #1) + side PU pinch jaws (2 mm embedded to avoid coplanar artifacts)
    color("Teal") {
        translate([trolley_x - block_length_mm / 2 - 70, -block_width_mm / 2 - 40, head_z - 62])
            cube([block_length_mm + 140, block_width_mm + 80, 100]);
        for (sx = [-1, 1]) {
            translate([trolley_x + sx * (block_length_mm / 2 + 23) - 25, -150, head_z - 390])
                cube([50, 300, 336]);
        }
    }
    // Core-bore red mechanical backup lock inserted into 35% hollow core
    color("Crimson") {
        translate([trolley_x, 0, head_z - 350])
            cylinder(d = 120, h = 296);
    }
    // Suspended 750 x 350 x 400 mm dry-pressed earth macro-block (central hollow core represented cleanly)
    color("BurlyWood") {
        difference() {
            translate([trolley_x - block_length_mm / 2, -block_width_mm / 2, head_z - 460])
                cube([block_length_mm, block_width_mm, block_height_mm]);
            translate([trolley_x, 0, head_z - 470])
                cylinder(d = 190, h = block_height_mm + 20);
        }
    }
}

module datum_course_and_dual_trackers() {
    // Reference lower masonry test course resting on floor slab tie rails
    color("Peru") {
        for (i = [-2 : 2]) {
            translate([i * (block_length_mm + 4) - block_length_mm / 2, -block_width_mm / 2, 30])
                cube([block_length_mm, block_width_mm, block_height_mm]);
        }
    }
    // Dual robotic total-station monuments (TS-A & TS-B) mounted rigidly on diagonal baseplate corners
    for (pt = [[-3550, -1250], [3550, 1250]]) {
        color("ForestGreen") {
            translate([pt[0], pt[1], 30])
                cylinder(d1 = 220, d2 = 120, h = 1320);
            translate([pt[0] - 80, pt[1] - 80, 1340])
                cube([160, 160, 180]);
        }
    }
}

module acms_v2_rig3_truss_assembly() {
    twin_stub_climbing_masts();
    open_web_triangular_truss();
    trolley_and_green_block_gripper();
    datum_course_and_dual_trackers();
}

acms_v2_rig3_truss_assembly();
