// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG1-MANIFOLD-BENCH CONCEPT ENVELOPE ONLY (1200 x 900 x 1100 mm Blind-Mate Endurance Bench).
// Welded HSS 80x80x6 mm frame, fixed MANIFOLD-6S spine bulkhead, 4-axis misalignment stage,
// Z ball-screw drive, overhead cam-lever actuator, 0.01 g gravimetric spill balance,
// 900 kPa proof-pressure cabinet, and 500 V DC hipot / SSCB verification bay.
// NOT fabrication CAD, NOT structurally validated, NOT a pressure or electrical safety release.

include <parameters.scad>

$fn = visual_detail;

mate_gap_x = mate_z_frac * z_stroke_mm;
manifold_center_z = 680;
cam_swing_deg = cam_lock_frac * 85;

module welded_hss_test_frame() {
    // Exact 1200 x 900 x 1100 mm HSS 80x80x6 mm perimeter bench frame resting at z = 0..1100.
    color("DarkSlateGray") {
        // Four corner uprights
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * (overall_length_mm / 2 - tube_size_mm / 2) - tube_size_mm / 2,
                           sy * (overall_width_mm / 2 - tube_size_mm / 2) - tube_size_mm / 2,
                           0])
                    cube([tube_size_mm, tube_size_mm, overall_height_mm]);
            }
        }
        // Bottom, mid-deck, and top longitudinal X rails
        for (sy = [-1, 1]) {
            for (rz = [0, table_top_z_mm - tube_size_mm, overall_height_mm - tube_size_mm]) {
                translate([-overall_length_mm / 2,
                           sy * (overall_width_mm / 2 - tube_size_mm / 2) - tube_size_mm / 2,
                           rz])
                    cube([overall_length_mm, tube_size_mm, tube_size_mm]);
            }
        }
        // Bottom, mid-deck, and top cross Y rails
        for (sx = [-1, 1]) {
            for (rz = [0, table_top_z_mm - tube_size_mm, overall_height_mm - tube_size_mm]) {
                translate([sx * (overall_length_mm / 2 - tube_size_mm / 2) - tube_size_mm / 2,
                           -overall_width_mm / 2,
                           rz])
                    cube([tube_size_mm, overall_width_mm, tube_size_mm]);
            }
        }
    }
    // Steel instrumentation bench deck spanning inside frame at z = table_top_z_mm - 20..table_top_z_mm
    color("SlateGray")
        translate([-overall_length_mm / 2 + 40, -overall_width_mm / 2 + 40, table_top_z_mm - 20])
            cube([overall_length_mm - 80, overall_width_mm - 80, 20]);
}

module fixed_bulkhead_and_manifold_6s() {
    // Twin vertical HSS 80x80x6 mm reaction stanchions + top cross-rail backing the fixed MANIFOLD-6S bulkhead.
    color("SteelBlue") {
        for (sy = [-1, 1]) {
            translate([bulkhead_x_mm - 40, sy * 230 - 40, table_top_z_mm - 10])
                cube([80, 80, overall_height_mm - table_top_z_mm - 30]);
        }
        // Top cross-rail uniting bulkhead reaction stanchions with outer HSS frame top rails
        translate([bulkhead_x_mm - 40, -overall_width_mm / 2 + 10, overall_height_mm - tube_size_mm])
            cube([tube_size_mm, overall_width_mm - 20, tube_size_mm]);
        // Rigid spine bulkhead reaction plate (460 x 360 x 24 mm)
        translate([bulkhead_x_mm - 12, -230, manifold_center_z - 180])
            cube([24, 460, 360]);
    }

    // Fixed 400 x 300 x 18 mm MANIFOLD-6S spine plate + 4 cones (8 mm root dowel + 22 mm taper matching MANIFOLD-6S CAD)
    color("Silver") {
        translate([bulkhead_x_mm + 12, -manifold_len_mm / 2, manifold_center_z - manifold_wid_mm / 2])
            cube([manifold_thick_mm, manifold_len_mm, manifold_wid_mm]);
        for (sy = [-1, 1]) {
            for (sz = [-1, 1]) {
                translate([bulkhead_x_mm + 12 + manifold_thick_mm - 2, sy * 154, manifold_center_z + sz * 94])
                    rotate([0, 90, 0])
                        cylinder(d = cone_base_dia_mm, h = 10);
                translate([bulkhead_x_mm + 12 + manifold_thick_mm + 6, sy * 154, manifold_center_z + sz * 94])
                    rotate([0, 90, 0])
                        cylinder(d1 = cone_base_dia_mm, d2 = cone_tip_dia_mm, h = cone_height_mm - 10);
            }
        }
    }

    // Overhead rotary cam-lever actuator assembly driving the 170 mm U-bail over-center latch
    color("Crimson") {
        translate([bulkhead_x_mm + 12, -190, manifold_center_z + 150])
            cube([95, 380, 56]);
        translate([bulkhead_x_mm + 58, 0, manifold_center_z + 150])
            rotate([0, cam_swing_deg, 0])
                translate([-14, -200, -14])
                    cube([28, 400, 28]);
    }

    // Drained 120 mL drip tray + 0.01 g gravimetric analytical balance directly under lower wet ports
    color("DodgerBlue")
        translate([bulkhead_x_mm + 16, -90, manifold_center_z - 210])
            cube([110, 180, 24]);
    color("ForestGreen")
        translate([bulkhead_x_mm + 24, -80, table_top_z_mm - 2])
            cube([96, 160, manifold_center_z - 210 - table_top_z_mm + 4]);
}

module misalignment_stage_and_z_drive() {
    // 4-axis programmable misalignment carriage (X/Y/Yaw/Pitch) + floating cartridge plate + Z ball-screw
    stage_x0 = bulkhead_x_mm + 12 + manifold_thick_mm + 42 + mate_gap_x;

    // Floating 368 x 248 x 18 mm cartridge plate + 4 elastomeric isolators + 6-axis F/T load cell
    translate([mate_gap_x, stage_dx_mm, stage_dy_mm]) {
        color("SteelBlue")
            translate([bulkhead_x_mm + 12 + manifold_thick_mm + 24, -184, manifold_center_z - 124])
                cube([manifold_thick_mm, 368, 248]);
        color("DimGray") {
            for (sy = [-1, 1]) {
                for (sz = [-1, 1]) {
                    translate([bulkhead_x_mm + 12 + manifold_thick_mm + 40, sy * 132, manifold_center_z + sz * 86])
                        rotate([0, 90, 0])
                            cylinder(d = 34, h = 44);
                }
            }
        }
        // 6-axis F/T sensor & 4-axis XY/Yaw stage cradle
        color("Goldenrod")
            translate([bulkhead_x_mm + 12 + manifold_thick_mm + 82, -160, manifold_center_z - 140])
                cube([120, 320, 280]);
    }

    // Linear guide rails & central ball-screw Z-axis actuator anchored to +X frame stanchions
    color("DarkOrange") {
        translate([stage_x0 + 160, -24, manifold_center_z - 24])
            cube([overall_length_mm / 2 - tube_size_mm - (stage_x0 + 160) + 10, 48, 48]);
    }
    color("Silver") {
        for (sy = [-1, 1]) {
            translate([bulkhead_x_mm + 60, sy * 200 - 16, table_top_z_mm - 2])
                cube([overall_length_mm / 2 - tube_size_mm - (bulkhead_x_mm + 60) + 10, 32, 36]);
        }
    }
    // Stage pedestal rising from linear rails into 4-axis carriage
    color("SlateGray")
        translate([stage_x0 + 82, -190, table_top_z_mm + 20])
            cube([120, 380, manifold_center_z - 140 - table_top_z_mm - 16]);
    // Z-axis servo motor mounted on +X end upright (inside 1200 mm envelope)
    color("RoyalBlue")
        translate([overall_length_mm / 2 - tube_size_mm - 130, -70, manifold_center_z - 70])
            cube([130, 140, 140]);
}

module proof_hydronics_and_hipot_bay() {
    // Rear-left (-X) bay housing 900 kPa hydronic proof pump, +/-500 Pa F-AIR blower, and 500 V DC hipot/SSCB rack
    color("LightSteelBlue")
        translate([-overall_length_mm / 2 + 90, -340, table_top_z_mm - 2])
            cube([210, 300, 300]); // 900 kPa hydronic proof & bleed manifold
    color("Gold")
        translate([-overall_length_mm / 2 + 90, 40, table_top_z_mm - 2])
            cube([210, 300, 300]); // 500 V DC hipot & <100 us SSCB test cabinet
    // Steel bridge shelf uniting lower cabinets to support the F-AIR blower (zero floating gap)
    color("SlateGray")
        translate([-overall_length_mm / 2 + 90, -200, table_top_z_mm + 296])
            cube([210, 400, 16]);
    color("Teal")
        translate([-overall_length_mm / 2 + 90, -140, table_top_z_mm + 310])
            cube([190, 280, 190]); // +/-500 Pa F-AIR differential leak blower
}

module acms_v2_rig1_bench_concept() {
    welded_hss_test_frame();
    fixed_bulkhead_and_manifold_6s();
    misalignment_stage_and_z_drive();
    proof_hydronics_and_hipot_bay();
}

acms_v2_rig1_bench_concept();
