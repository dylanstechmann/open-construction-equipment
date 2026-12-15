// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-MANIFOLD-6S CONCEPT ENVELOPE ONLY (0.40 x 0.30 x 0.14 m Universal 6-Service Blind-Mate Manifold).
// NOT fabrication CAD, NOT structurally validated, NOT a certified pressure coupling,
// and NOT an electrical connector release. Visualization envelope only.
// Closes ENG-C08: drops indoor F-REF and unifies F-PWR (first-make PE), F-DATA, F-SUP, F-RET, F-CON, F-AIR.

include <parameters.scad>

$fn = visual_detail;

fixed_face_z = fixed_plate_z0_mm + plate_thick_mm;
mate_z_gap = mate_gap_frac * mate_stroke_mm;
cam_swing_deg = cam_lock_frac * 85;
bulkhead_z0 = overall_height_mm - bulkhead_thick_mm;

module rear_fixed_bulkhead_and_stubs() {
    // Grounded rear spine-mounting perimeter frame resting cleanly at z = 0.0.
    color("DarkSlateGray") {
        difference() {
            translate([-165, -115, 0])
                cube([330, 230, 10]);
            translate([-135, -85, -2])
                cube([270, 170, 14]);
        }
        // Four corner M10 spine mounting standoffs uniting z = 0 frame cleanly into fixed plate (z = 36..54).
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * 145 - 18, sy * 95 - 18, 8])
                    cube([36, 36, fixed_plate_z0_mm - 6]);
            }
        }
    }
    // Rear service distribution stubs projecting cleanly from back of fixed plate (z = 4..38).
    color("DimGray")
        translate([-85 - 32, 55 - 20, 4])
            cube([64, 40, fixed_plate_z0_mm - 2]); // F-PWR rear busbar block
    color("RoyalBlue")
        translate([-5 - 24, 58 - 15, 6])
            cube([48, 30, fixed_plate_z0_mm - 4]); // F-DATA rear shielded hood
    color("DodgerBlue")
        translate([-90, -22, 4])
            cylinder(d = 32, h = fixed_plate_z0_mm - 2); // F-SUP rear pipe stub
    color("DarkOrange")
        translate([-12, -22, 4])
            cylinder(d = 32, h = fixed_plate_z0_mm - 2); // F-RET rear pipe stub
    color("Teal")
        translate([-52, -82, 4])
            cylinder(d = 24, h = fixed_plate_z0_mm - 2); // F-CON rear condensate stub
    color("LightSteelBlue")
        translate([78, 16, 2])
            difference() {
                cylinder(d = air_flange_od_mm - 10, h = fixed_plate_z0_mm);
                translate([0, 0, -2])
                    cylinder(d = air_bore_id_mm, h = fixed_plate_z0_mm + 4);
            } // F-AIR rear DN80 duct collar
    color("SlateGray")
        translate([78 - 32, -76 - 16, 6])
            cube([64, 32, fixed_plate_z0_mm - 4]); // Diagnostic valve manifold back-block
}

module fixed_mating_plate_and_cones() {
    // Exact 400 x 300 x 18 mm fixed spine-side blind-mate plate (defines exact X and Y envelope).
    color("SlateGray")
        translate([-overall_length_mm / 2, -overall_width_mm / 2, fixed_plate_z0_mm])
            cube([overall_length_mm, overall_width_mm, plate_thick_mm]);

    // Hydrophobic gravity-segregation drip baffle separating upper F-PWR/F-DATA (+Y) from lower wet ports (-Y).
    color("DimGray")
        translate([-125, 16, fixed_face_z - 2])
            cube([152, 8, 14]);

    // Bottom drained 120 mL drip-cup tray below F-CON plus optical/capacitive leak sensor pod.
    color("SteelBlue") {
        translate([-115, -146, fixed_plate_z0_mm - 12])
            cube([140, 20, 44]);
        translate([-115, -146, fixed_plate_z0_mm - 12])
            cube([140, 8, 52]);
    }
    color("ForestGreen")
        translate([2, -142, fixed_face_z - 2])
            cube([20, 14, 18]);

    // Four hardened tapered alignment cones (36 mm base -> 14 mm tip, +/-10 mm capture -> +/-0.2 mm lock).
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            cx = sx * cone_x_offset_mm;
            cy = sy * cone_y_offset_mm;
            color("Silver") {
                translate([cx, cy, fixed_face_z - 2])
                    cylinder(d = cone_base_dia_mm, h = 10);
                translate([cx, cy, fixed_face_z + 6])
                    cylinder(d1 = cone_base_dia_mm, d2 = cone_tip_dia_mm, h = cone_height_mm - 10);
            }
        }
    }
}

module six_service_fixed_couplers() {
    // 1. F-PWR (upper-left dry zone): recessed IP2X shroud, twin power blades, +6 mm first-make PE ground pin, recessed pilot.
    px = -85;
    py = 55;
    color("DarkSlateGray")
        translate([px, py, fixed_face_z - 2])
            difference() {
                translate([-35, -22, 0])
                    cube([70, 44, 24]);
                translate([-29, -16, 6])
                    cube([58, 32, 20]);
            }
    // Twin copper high-current power blades (48 V / 384 V DC or AC modular power).
    color("DarkOrange") {
        for (dx = [-18, 18]) {
            translate([px + dx - 5, py - 8, fixed_face_z - 2])
                cube([10, 16, 20]);
        }
    }
    // Extra-long First-Make / Last-Break PE Ground Pin (+6 mm lead ahead of power blades).
    color("LimeGreen")
        translate([px, py + 4, fixed_face_z - 2])
            cylinder(d = 9, h = 28);
    // Recessed Last-Make / First-Break SSCB Interlock Pilot Pin.
    color("Gold")
        translate([px, py - 9, fixed_face_z - 2])
            cylinder(d = 6, h = 15);

    // 2. F-DATA (upper-center dry zone): geometrically D-keyed isolated LV telemetry/interlock connector.
    dx = -5;
    dy = 58;
    color("RoyalBlue") {
        translate([dx - 26, dy - 17, fixed_face_z - 2])
            cube([52, 34, 22]);
        // Asymmetric geometric keying ribs preventing mis-mate per DD05-KEY-001.
        translate([dx - 18, dy + 15, fixed_face_z - 2])
            cube([14, 5, 22]);
        translate([dx - 31, dy - 6, fixed_face_z - 2])
            cube([6, 12, 22]);
    }
    color("Gold")
        translate([dx - 16, dy - 8, fixed_face_z + 18])
            cube([32, 16, 4]);

    // 3. F-SUP (lower-left wet zone): DN20 flat-face dry-break supply coupler with 2-lug geometric key (0 / 180 deg).
    sx = -90;
    sy = -22;
    color("DodgerBlue") {
        translate([sx, sy, fixed_face_z - 2])
            cylinder(d = coupler_dia_mm, h = 24);
        for (a = [0, 180]) {
            translate([sx, sy, fixed_face_z + 6])
                rotate([0, 0, a])
                    translate([coupler_dia_mm / 2 - 3, -4, 0])
                        cube([8, 8, 14]);
        }
    }
    color("Silver")
        translate([sx, sy, fixed_face_z + 20])
            cylinder(d = 22, h = 4);

    // 4. F-RET (lower-center wet zone): DN20 flat-face dry-break return coupler with incompatible 3-lug geometric key (0/120/240 deg).
    rx = -12;
    ry = -22;
    color("DarkOrange") {
        translate([rx, ry, fixed_face_z - 2])
            cylinder(d = coupler_dia_mm, h = 24);
        for (a = [0, 120, 240]) {
            translate([rx, ry, fixed_face_z + 6])
                rotate([0, 0, a])
                    translate([coupler_dia_mm / 2 - 3, -4, 0])
                        cube([8, 8, 14]);
        }
    }
    color("Silver")
        translate([rx, ry, fixed_face_z + 20])
            cylinder(d = 22, h = 4);

    // 5. F-CON (lowest wet datum directly over drip tray): DN16 condensate dry-break coupler.
    cx = -52;
    cy = -82;
    color("Teal")
        translate([cx, cy, fixed_face_z - 2])
            cylinder(d = con_coupler_dia_mm, h = 22);
    color("Silver")
        translate([cx, cy, fixed_face_z + 18])
            cylinder(d = 16, h = 4);

    // 6. F-AIR (+X ventilation zone): DN80 compression flange with captive dry EPDM compression gasket ring (zero wet sealant).
    ax = 78;
    ay = 16;
    color("LightSteelBlue")
        translate([ax, ay, fixed_face_z - 2])
            difference() {
                cylinder(d = air_flange_od_mm, h = 20);
                translate([0, 0, -2])
                    cylinder(d = air_bore_id_mm, h = 24);
            }
    color("DimGray")
        translate([ax, ay, fixed_face_z + 16])
            difference() {
                cylinder(d = air_flange_od_mm - 4, h = 8);
                translate([0, 0, -2])
                    cylinder(d = air_bore_id_mm + 2, h = 12);
            }

    // Commissioning Diagnostic Test-Port Block (ACMS-IF-013: 1.5x pressure tap, 500 V DC insulation socket, bleed/air tap).
    tx = 78;
    ty = -76;
    color("DarkSlateGray")
        translate([tx - 36, ty - 18, fixed_face_z - 2])
            cube([72, 36, 18]);
    color("Crimson")
        translate([tx - 22, ty, fixed_face_z + 14])
            cylinder(d = 14, h = 8); // 1.5x hydrostatic/pneumatic test tap
    color("Gold")
        translate([tx, ty, fixed_face_z + 14])
            cylinder(d = 14, h = 8); // 500 V DC insulation test socket
    color("ForestGreen")
        translate([tx + 22, ty, fixed_face_z + 14])
            cylinder(d = 14, h = 8); // Differential air / bleed diagnostic port
}

module floating_compliant_plate_assembly() {
    translate([0, 0, mate_z_gap]) {
        // Floating cartridge-side mating plate (368 x 248 x 18 mm, clear of side cam arms and cross-bail).
        color("SteelBlue")
            translate([-float_plate_len_mm / 2, -float_plate_wid_mm / 2, float_plate_z0_mm])
                cube([float_plate_len_mm, float_plate_wid_mm, plate_thick_mm]);

        // Four hardened chamfered cone-receiver bushing collars encircling the fixed alignment cones.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                color("Goldenrod")
                    translate([sx * cone_x_offset_mm, sy * cone_y_offset_mm, float_plate_z0_mm - 14])
                        difference() {
                            cylinder(d = receiver_od_mm, h = 16);
                            translate([0, 0, -2])
                                cylinder(d = receiver_id_mm, h = 20);
                        }
            }
        }

        // Side cam-latch engagement strike pins projecting outward from floating plate into eccentric cam hooks.
        color("Silver") {
            for (sx = [-1, 1]) {
                translate([sx * (float_plate_len_mm / 2 - 4), cam_pivot_y_mm, float_plate_z0_mm + plate_thick_mm / 2])
                    rotate([0, sx * 90, 0])
                        cylinder(d = 12, h = 12);
            }
        }

        // Cartridge-side female coupler manifolds connecting floating plate cleanly into rear cartridge bulkhead.
        color("DarkOrange")
            translate([-85 - 26, 55 - 16, float_plate_z0_mm + plate_thick_mm - 2])
                cube([52, 32, bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4]); // F-PWR cartridge feed
        color("RoyalBlue")
            translate([-5 - 20, 58 - 12, float_plate_z0_mm + plate_thick_mm - 2])
                cube([40, 24, bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4]); // F-DATA cartridge feed
        color("DodgerBlue")
            translate([-90, -22, float_plate_z0_mm + plate_thick_mm - 2])
                cylinder(d = 34, h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4); // F-SUP feed
        color("DarkOrange")
            translate([-12, -22, float_plate_z0_mm + plate_thick_mm - 2])
                cylinder(d = 34, h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4); // F-RET feed
        color("Teal")
            translate([-52, -82, float_plate_z0_mm + plate_thick_mm - 2])
                cylinder(d = 26, h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4); // F-CON drain
        color("LightSteelBlue")
            translate([78, 16, float_plate_z0_mm + plate_thick_mm - 2])
                difference() {
                    cylinder(d = air_flange_od_mm - 8, h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 4);
                    translate([0, 0, -2])
                        cylinder(d = air_bore_id_mm, h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm) + 8);
                } // F-AIR cartridge duct port

        // Four 6-DOF vulcanized elastomeric compliance isolator mounts suspending floating plate from bulkhead.
        iso_h = bulkhead_z0 - (float_plate_z0_mm + plate_thick_mm);
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                ix = sx * isolator_x_offset_mm;
                iy = sy * isolator_y_offset_mm;
                color("DimGray")
                    translate([ix, iy, float_plate_z0_mm + plate_thick_mm - 2])
                        cylinder(d = isolator_dia_mm, h = iso_h + 4);
                color("Silver") {
                    translate([ix, iy, float_plate_z0_mm + plate_thick_mm - 1])
                        cylinder(d = isolator_dia_mm + 6, h = 5);
                    translate([ix, iy, bulkhead_z0 - 4])
                        cylinder(d = isolator_dia_mm + 6, h = 5);
                }
            }
        }

        // Cartridge rear bulkhead mounting carrier frame (top face flush at exact z = 140.0 mm when mated).
        color("SlateGray")
            translate([-bulkhead_len_mm / 2, -bulkhead_wid_mm / 2, bulkhead_z0])
                cube([bulkhead_len_mm, bulkhead_wid_mm, bulkhead_thick_mm]);
    }
}

module dual_eccentric_cam_lever_latch() {
    // Fixed side clevis towers anchored to outer fixed plate margins (|x| <= 198 < 200).
    for (sx = [-1, 1]) {
        color("DarkSlateGray")
            translate([sx * cam_arm_x_mm - 5, cam_pivot_y_mm - 16, fixed_face_z - 2])
                cube([10, 32, cam_pivot_z_mm - fixed_face_z + 14]);
    }
    // Dual-channel over-center cam-lock hardware safety switch pod on +X clevis.
    color("Crimson")
        translate([cam_arm_x_mm - 14, cam_pivot_y_mm - 28, fixed_face_z - 2])
            cube([16, 14, 24]);

    // Pivoting dual-eccentric cam discs, 170 mm side lever arms, and ergonomic U-bail handle.
    translate([0, cam_pivot_y_mm, cam_pivot_z_mm])
        rotate([cam_swing_deg, 0, 0]) {
            for (sx = [-1, 1]) {
                // Eccentric cam cheek disc.
                color("OrangeRed")
                    translate([sx * (cam_arm_x_mm - 6), 0, 0])
                        rotate([0, 90, 0])
                            cylinder(d = cam_disc_dia_mm, h = 12, center = true);
                // Cam-lever side arm (exact cam_lever_len_mm = 170 mm along +Y to y = +135).
                color("Crimson")
                    translate([sx * cam_arm_x_mm - 4, -8, -8])
                        cube([8, cam_lever_len_mm + 8, 16]);
            }
            // Ergonomic U-bail cross-bar handle spanning outside floating plate (+Y = 135, radius 9 -> y_max = 144 < 150).
            color("DarkOrange")
                translate([0, cam_lever_len_mm, 0])
                    rotate([0, 90, 0])
                        cylinder(d = 18, h = 2 * cam_arm_x_mm + 8, center = true);
        }
}

module acms_v2_manifold_6s_concept() {
    rear_fixed_bulkhead_and_stubs();
    fixed_mating_plate_and_cones();
    six_service_fixed_couplers();
    floating_compliant_plate_assembly();
    dual_eccentric_cam_lever_latch();
}

acms_v2_manifold_6s_concept();
