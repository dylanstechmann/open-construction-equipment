// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-MPG-01 PARAMETRIC CONCEPT SUB-ASSEMBLY VISUALIZATION LIBRARY ONLY.
// NOT fabrication CAD, NOT structurally validated, NOT a lifting-device certification,
// and NOT a construction drawing. Visualization envelope synced to AN-MPG-003A..005A only.

// 1. Mechanical anti-drop latch pawl, clevis ears, 30 mm pivot pin, return spring,
//    24 V DC bellcrank release solenoid, and positive-opening NC switch housing (AN-MPG-003A).
module drop_latch_pawl_assembly(x = 0, y = 0, z = 0, mirror_x = 1) {
    translate([x, y, z])
    scale([mirror_x, 1, 1]) {
        // Twin 12 mm steel clevis mounting ears bolted/welded to inner column face
        color("SlateGray") {
            for (sy = [-1, 1]) {
                translate([-55, sy * 32 - 6, -70])
                    cube([110, 12, 140]);
            }
            // Back mounting flange plate
            translate([-55, -48, -80])
                cube([14, 96, 160]);
        }
        // 30 mm alloy pivot pin (shear-rated in AN-MPG-003A)
        color("Silver")
            translate([-10, -48, -10])
                rotate([-90, 0, 0])
                    cylinder(d = pawl_pin_d, h = 96);
        // Profiled 25 x 40 mm drop-latch arrest pawl (80 mm pallet overlap, 15 mm nominal air gap)
        color("Crimson") {
            translate([-22, -20, -20])
                cube([pawl_overlap_mm + 20, 40, pawl_body_h]);
            // Top chamfered striker tooth tip
            translate([pawl_overlap_mm - 26, -18, 12])
                cube([24, 36, pawl_air_gap_mm]);
        }
        // Helical fail-safe spring-engaged return coil stack (visual coil rings)
        color("DarkOrange") {
            for (k = [0 : 4]) {
                translate([-28, 0, -56 + k * 8])
                    cylinder(d = 28, h = 4);
            }
        }
        // 24 V DC bellcrank release solenoid body (energize-to-retract only)
        color("SteelBlue")
            translate([-40, -24, 38])
                cube([56, 48, 52]);
        // Positive-opening NC limit-switch housing confirming locked pawl engagement (IF-MPG-SAF-001)
        color("Gold")
            translate([-40, 38, -58])
                cube([34, 24, 42]);
    }
}

// 2. Rod-top 2:1 chain-over-sheave clevis yoke, 35 mm alloy pin, keeper plates,
//    grooved chain sheave wheel, and dual vertical BL634 leaf-chain runs (AN-MPG-001A/003A).
module reeving_sheave_clevis_assembly(x = 0, y = 0, z = 0) {
    translate([x, y, z]) {
        // Lower rod-thread collar joining 55 mm chrome piston rod to clevis yoke
        color("DarkSlateGray")
            translate([0, 0, -18])
                cylinder(d = 84, h = 28);
        // Twin clevis cheek plates straddling the grooved chain sheave
        color("DarkSlateGray") {
            for (sy = [-1, 1]) {
                translate([-70, sy * 42 - 9, 10])
                    cube([140, 18, 150]);
            }
            // Clevis base saddle bridging cheek plates
            translate([-70, -51, 8])
                cube([140, 102, 18]);
        }
        // 35 mm double-shear alloy sheave axle pin + outer keeper plates
        color("Silver")
            translate([0, -64, 96])
                rotate([-90, 0, 0])
                    cylinder(d = sheave_pin_d, h = 128);
        color("OrangeRed") {
            for (sy = [-1, 1]) {
                translate([-18, sy * 54 - 4, 78])
                    cube([36, 8, 36]);
            }
        }
        // Grooved 2:1 chain sheave wheel with flanged rims
        color("Goldenrod") {
            translate([0, -26, 96])
                rotate([-90, 0, 0])
                    cylinder(d = sheave_wheel_d, h = 10);
            translate([0, -16, 96])
                rotate([-90, 0, 0])
                    cylinder(d = sheave_wheel_d - 28, h = 32);
            translate([0, 16, 96])
                rotate([-90, 0, 0])
                    cylinder(d = sheave_wheel_d, h = 10);
        }
    }
}

// 3. Column baseplate (300 x 300 x 25 mm + optional 130 mm cylinder pedestal),
//    4x M24 corner anchor bolts/nuts/washers, 8 mm circumferential fillet-weld collar,
//    and triangular HSS gusset stiffeners (AN-MPG-003A / LC-MPG-008).
module column_baseplate_anchor_assembly(x = 0, y = 0, has_cylinder_pedestal = false) {
    plate_w = has_cylinder_pedestal ? (baseplate_size + 130) : baseplate_size;
    half_anchor = anchor_spacing_mm / 2;
    translate([x, y, 0]) {
        // 25 mm A36 steel baseplate
        color("SlateGray")
            translate([-baseplate_size / 2, -baseplate_size / 2, 0])
                cube([plate_w, baseplate_size, baseplate_thick]);
        // 8 mm circumferential E70XX fillet-weld collar visual marker around HSS column foot
        color("FireBrick")
            translate([-column_size / 2 - 8, -column_size / 2 - 8, baseplate_thick])
                cube([column_size + 16, column_size + 16, 10]);
        // Four side vertical gusset stiffeners inside the baseplate footprint
        color("SteelBlue") {
            for (sx = [-1, 1]) {
                translate([sx * (column_size / 2 + 20) - 20, -6, baseplate_thick])
                    cube([40, 12, 85]);
            }
            for (sy = [-1, 1]) {
                translate([-6, sy * (column_size / 2 + 20) - 20, baseplate_thick])
                    cube([12, 40, 85]);
            }
        }
        // 4x M24 Class 8.8 corner anchor bolts, heavy washers, and hex nuts
        color("RoyalBlue") {
            for (sx = [-1, 1]) {
                for (sy = [-1, 1]) {
                    ax = sx * half_anchor;
                    ay = sy * half_anchor;
                    // Washer
                    translate([ax, ay, baseplate_thick])
                        cylinder(d = anchor_bolt_d * 2.0, h = 5);
                    // Hex nut (6-sided cylinder)
                    translate([ax, ay, baseplate_thick + 5])
                        cylinder(d = anchor_bolt_d * 1.65, h = 22, $fn = 6);
                    // Threaded anchor stud tip
                    translate([ax, ay, baseplate_thick + 27])
                        cylinder(d = anchor_bolt_d, h = 18);
                }
            }
        }
    }
}

// 4. Floor shuttle rail bolted keeper strips, 25 mm elastomer runaway hard-stop buffers
//    (4x M16 anchored brackets), dual end-of-travel switch flags, and front entry 1.85 m
//    optical light-curtain transmitter/receiver safety posts (AN-MPG-005A / SR-MPG-005/006).
module shuttle_hard_stop_and_curtain_assembly(track_len = 7600, total_width_mm = 7800, y_front = -2600) {
    half_track = track_len / 2;
    stop_x = half_track - hard_stop_buffer_w / 2;
    for (ry = [-1900, 1900]) {
        // Bolted UHMWPE keeper clips along floor rail
        color("DimGray") {
            for (kx = [-half_track + 400 : 1200 : half_track - 400]) {
                translate([kx - 30, ry - guide_rail_width / 2 - 14, 0])
                    cube([60, 14, 24]);
                translate([kx - 30, ry + guide_rail_width / 2, 0])
                    cube([60, 14, 24]);
            }
        }
        // Left and right bolted steel hard-stop brackets + 25 mm elastomer runaway bumper pads
        for (sx = [-1, 1]) {
            bx = sx * stop_x;
            color("DarkSlateGray")
                translate([bx - hard_stop_buffer_w / 2, ry - hard_stop_buffer_d / 2, 0])
                    cube([hard_stop_buffer_w, hard_stop_buffer_d, hard_stop_buffer_h]);
            // Elastomer face pad (25 mm stroke) facing inward toward sliding pallets
            color("OrangeRed")
                translate([bx - sx * (hard_stop_buffer_w / 2 + 25) - (sx < 0 ? 0 : 0), ry - 48, 28])
                    cube([25, 96, 84]);
            // Dual end-of-travel limit switch flag bracket
            color("Gold")
                translate([bx - sx * 50 - 12, ry + (ry > 0 ? 52 : -76), 10])
                    cube([24, 24, 48]);
        }
    }
    // Front entry ISO 13855 optical light-curtain transmitter & receiver posts (1.85 m tall,
    // placed at x = +-3820 mm, y = -2700 mm inside overall 8930 x 5500 x 4400 mm gantry envelope).
    post_x = (total_width_mm / 2) - 80;
    post_y = y_front - 100;
    for (sx = [-1, 1]) {
        px = sx * post_x;
        // Protective steel stanchion housing
        color("Gold")
            translate([px - curtain_post_size / 2, post_y - curtain_post_size / 2, 0])
                cube([curtain_post_size, curtain_post_size, curtain_post_h]);
        // Optical emitter/receiver dark window strip facing across entry apron
        color("Black")
            translate([px - sx * (curtain_post_size / 2 + 4) - 6, post_y - 16, 120])
                cube([12, 32, curtain_post_h - 240]);
    }
}
