// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-MPG-01 PARAMETRIC CONCEPT SUB-ASSEMBLY VISUALIZATION LIBRARY ONLY.
// NOT fabrication CAD, NOT structurally validated, NOT a lifting-device certification,
// and NOT a construction drawing. Visualization envelope synced to AN-MPG-003A..011A only.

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

// 5. Rear-plane diagonal HSS X-bracing & corner gusset plates per bay
//    (AN-MPG-006A 31x/63x drift reduction & AN-MPG-009A concrete anchor breakout control).
module rear_diagonal_bracing_bay(x_left, x_right, y_plane, z_bot, z_top) {
    dx = x_right - x_left;
    dz = z_top - z_bot;
    diag_len = sqrt(dx * dx + dz * dz);
    ang_deg = atan2(dz, dx);
    // Twin X-bracing HSS struts offset slightly along Y inside the column face thickness
    color("SteelBlue") {
        // Ascending diagonal (x_left, z_bot) -> (x_right, z_top)
        translate([x_left, y_plane - brace_tube_size * 0.25, z_bot])
            rotate([0, -ang_deg, 0])
                translate([0, -brace_tube_size / 2, -brace_tube_size / 2])
                    cube([diag_len, brace_tube_size, brace_tube_size]);
        // Descending diagonal (x_left, z_top) -> (x_right, z_bot)
        translate([x_left, y_plane + brace_tube_size * 0.25, z_top])
            rotate([0, ang_deg, 0])
                translate([0, -brace_tube_size / 2, -brace_tube_size / 2])
                    cube([diag_len, brace_tube_size, brace_tube_size]);
    }
    // Four corner steel gusset plates tying diagonal braces into column/girder nodes
    color("SlateGray") {
        for (gx = [x_left, x_right - 140]) {
            for (gz = [z_bot, z_top - 140]) {
                translate([gx, y_plane - 8, gz])
                    cube([140, 16, 140]);
            }
        }
    }
}

// 6. Bolted 90 mm vehicle pallet tire chock stops (2x M12 Class 8.8 anchors per stop;
//    AN-MPG-007A proves 50 mm fails SUV crash retention while 90 mm retains all tire classes).
module wheel_chock_stop_assembly(cx = 0, z_deck = 0) {
    z_top = z_deck + pallet_thick;
    for (sx = [-1, 1]) {
        tx = cx + sx * 760;
        for (sy = [-1, 1]) {
            ty = sy * 1850;
            // Profiled 90 mm steel tire chock stop block
            color("DarkOrange") {
                translate([tx - chock_width_mm / 2, ty - chock_length_mm / 2, z_top])
                    cube([chock_width_mm, chock_length_mm, chock_height_mm * 0.45]);
                translate([tx - chock_width_mm / 2, ty - chock_length_mm * 0.30, z_top + chock_height_mm * 0.45])
                    cube([chock_width_mm, chock_length_mm * 0.60, chock_height_mm * 0.55]);
            }
            // Twin M12 Class 8.8 hold-down bolt heads
            color("RoyalBlue") {
                for (bx = [-1, 1]) {
                    translate([tx + bx * (chock_width_mm * 0.35), ty, z_top + chock_height_mm * 0.45])
                        cylinder(d = 20, h = 10, $fn = 6);
                }
            }
        }
    }
}

// 7. 0.90 m vertical anti-jam guide-shoe carriage with upper/lower cam-roller blocks
//    (AN-MPG-007A proves H_shoe = 0.90 m keeps drawer-jam index B = 0.807 < 1.0 even at mu = 0.30).
module guide_shoe_carriage_assembly(x = 0, y = 0, z = 0, mirror_x = 1) {
    translate([x, y, z])
    scale([mirror_x, 1, 1]) {
        // 900 mm vertical steel guide carriage spine
        color("DarkSlateGray")
            translate([-guide_shoe_w / 2, -guide_shoe_d / 2, -guide_shoe_h * 0.25])
                cube([guide_shoe_w, guide_shoe_d, guide_shoe_h]);
        // Upper and lower eccentric cam-roller / UHMWPE guide shoe blocks separated by guide_shoe_h
        for (sz = [-guide_shoe_h * 0.25 + 60, guide_shoe_h * 0.75 - 60]) {
            color("Goldenrod")
                translate([guide_shoe_w / 2 - 12, -guide_shoe_d * 0.40, sz - 45])
                    cube([36, guide_shoe_d * 0.80, 90]);
            color("Silver")
                translate([guide_shoe_w / 2 + 12, 0, sz])
                    rotate([90, 0, 0])
                        cylinder(d = 68, h = 52, center = true);
        }
        // 4 mm per-side nominal guide clearance visual band
        color("Gold")
            translate([guide_shoe_w / 2 + 24, -18, -guide_shoe_h * 0.25 + 120])
                cube([guide_shoe_clearance_mm, 36, guide_shoe_h - 240]);
    }
}

// 8. Isolated foundation cutaway: 25 mm baseplate + 4x M24 anchors embedded h_ef = 150 mm into a
//    200 mm industrial concrete slab showing overlapping 1.5*h_ef (225 mm) ACI 318-19 breakout cones (AN-MPG-009A).
module foundation_anchor_cone_assembly(x = 0, y = 0, has_cylinder_pedestal = false) {
    half_anchor = anchor_spacing_mm / 2;
    cone_r = 1.5 * anchor_embedment_mm;
    translate([x, y, 0]) {
        column_baseplate_anchor_assembly(0, 0, has_cylinder_pedestal);
        // Stub HSS column foot for reference above baseplate
        color("SlateGray")
            translate([-column_size / 2, -column_size / 2, baseplate_thick])
                cube([column_size, column_size, 360]);
        // Embedded 4x M24 Class 8.8 anchor shanks inside slab (z = -anchor_embedment_mm..0)
        color("RoyalBlue") {
            for (sx = [-1, 1]) {
                for (sy = [-1, 1]) {
                    translate([sx * half_anchor, sy * half_anchor, -anchor_embedment_mm])
                        cylinder(d = anchor_bolt_d, h = anchor_embedment_mm);
                    // Anchor undercut / epoxy head disk at embedment base
                    translate([sx * half_anchor, sy * half_anchor, -anchor_embedment_mm])
                        cylinder(d = anchor_bolt_d * 2.1, h = 14);
                }
            }
        }
        // Translucent overlapping ACI 318-19 Ch. 17 1.5*h_ef breakout frustums on tension anchor pair
        color([0.92, 0.45, 0.08, 0.32]) {
            for (sx = [-1, 1]) {
                translate([sx * half_anchor, -half_anchor, -anchor_embedment_mm])
                    cylinder(r1 = anchor_bolt_d, r2 = cone_r, h = anchor_embedment_mm);
            }
        }
        // Translucent 200 mm industrial concrete slab cutaway block (z = -slab_thickness_mm..0)
        color([0.75, 0.78, 0.82, 0.35])
            translate([-480, -480, -slab_thickness_mm])
                cube([960, 960, slab_thickness_mm]);
    }
}

// 9. Paired telescoping maintenance service prop: HSS 80x80x6.3 outer sleeve, HSS 60x60x6.3
//    inner extension post, 20 mm AISI 4140 positive-lock height pin, and 200x200x16 mm
//    base/head contact plates with elastomer saddle pad (AN-MPG-010A; passes 2.0x proof load).
module service_prop_assembly(x = 0, y = 0, height_mm = 2050) {
    plate_t = 16;
    outer_h = min(1150, height_mm * 0.56);
    inner_h = max(300, height_mm - 2 * plate_t - outer_h + 260);
    pin_z = plate_t + outer_h - 110;
    translate([x, y, 0]) {
        // 200 x 200 x 16 mm floor contact baseplate
        color("SlateGray")
            translate([-service_prop_plate_w / 2, -service_prop_plate_w / 2, 0])
                cube([service_prop_plate_w, service_prop_plate_w, plate_t]);
        // HSS 80x80x6.3 outer telescoping steel sleeve (high-visibility safety orange)
        color("DarkOrange")
            translate([-service_prop_outer_w / 2, -service_prop_outer_w / 2, plate_t])
                cube([service_prop_outer_w, service_prop_outer_w, outer_h]);
        // Collared locking reinforcement ring around pin bore
        color("DimGray")
            translate([-(service_prop_outer_w + 16) / 2, -(service_prop_outer_w + 16) / 2, pin_z - 32])
                cube([service_prop_outer_w + 16, service_prop_outer_w + 16, 64]);
        // 20 mm AISI 4140 positive-lock double-shear pin + safety keeper handle
        color("Silver")
            translate([0, -(service_prop_outer_w / 2 + 28), pin_z])
                rotate([-90, 0, 0])
                    cylinder(d = service_prop_pin_d, h = service_prop_outer_w + 56);
        color("Gold")
            translate([-12, -(service_prop_outer_w / 2 + 34), pin_z - 16])
                cube([24, 12, 32]);
        // HSS 60x60x6.3 inner telescoping steel extension tube
        color("SteelBlue")
            translate([-service_prop_inner_w / 2, -service_prop_inner_w / 2, height_mm - plate_t - inner_h])
                cube([service_prop_inner_w, service_prop_inner_w, inner_h]);
        // 200 x 200 x 16 mm top pallet-saddle head plate + 12 mm anti-slip elastomer pad
        color("SlateGray")
            translate([-service_prop_plate_w / 2, -service_prop_plate_w / 2, height_mm - plate_t])
                cube([service_prop_plate_w, service_prop_plate_w, plate_t]);
        color("Black")
            translate([-(service_prop_plate_w - 20) / 2, -(service_prop_plate_w - 20) / 2, height_mm])
                cube([service_prop_plate_w - 20, service_prop_plate_w - 20, 12]);
    }
}

// 10. Field-shimmed slotted vertical guide-rail mounting bracket (+-14 mm horizontal slot travel,
//     28 mm total adjustment, steel shim pack, and M16 lock bolts; AN-MPG-010A proves unadjusted
//     AISC 303 H/500 binds guides while slotted brackets preserve +2.20 mm worst-case clearance).
module slotted_guide_rail_bracket_assembly(x = 0, y = 0, z = 0, mirror_x = 1) {
    slot_plate_w = 96 + guide_slot_travel_mm;
    translate([x, y, z])
    scale([mirror_x, 1, 1]) {
        // Back column-flange weld/bolt backing plate
        color("SlateGray")
            translate([-16, -65, -75])
                cube([16, 130, 150]);
        // Upper and lower slotted horizontal adjustment ears (28 mm total horizontal travel)
        color("SteelBlue") {
            for (sz = [-48, 32]) {
                translate([0, -52, sz])
                    cube([slot_plate_w, 104, 16]);
            }
        }
        // Highlighted +-14 mm field-adjustment shim pack & slot visual band
        color("Gold")
            translate([24, -46, -32])
                cube([guide_slot_travel_mm, 92, 64]);
        // Twin M16 Class 8.8 clamping bolts + heavy washers locking adjusted rail position
        color("RoyalBlue") {
            for (sy = [-26, 26]) {
                translate([38, sy, -64])
                    cylinder(d = 26, h = 128, $fn = 6);
            }
        }
        // Vertical C-channel guide rail clamp nose facing pallet guide shoe
        color("DarkSlateGray")
            translate([slot_plate_w - 14, -48, -68])
                cube([24, 96, 136]);
    }
}

// 11. Four-corner bonded elastomeric vibration isolation pads under the 10 kW HPU skid
//     (40 mm pad height, D90 mm bonded elastomer mounts; AN-MPG-011A flags 2L braced f1 = 33.64 Hz
//     within 14% of 60 Hz 4-pole motor 29.5 Hz forcing, requiring elastomeric decoupling).
module hpu_isolator_pad_assembly(cx = 0, cy = 0, w = 720, d = 960) {
    ox = w * 0.36;
    oy = d * 0.38;
    plate_t = 6;
    elastomer_h = max(12, hpu_isolator_height_mm - 2 * plate_t);
    translate([cx, cy, 0]) {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                px = sx * ox;
                py = sy * oy;
                // Lower galvanized steel anchor plate resting on slab (z = 0..plate_t)
                color("Silver")
                    translate([px, py, 0])
                        cylinder(d = hpu_isolator_d + 22, h = plate_t);
                // Bonded neoprene elastomer vibration isolation body
                color("DimGray")
                    translate([px, py, plate_t])
                        cylinder(d = hpu_isolator_d, h = elastomer_h);
                // Upper skid-mating steel bonding plate (top at z = hpu_isolator_height_mm)
                color("Silver")
                    translate([px, py, plate_t + elastomer_h])
                        cylinder(d = hpu_isolator_d + 14, h = plate_t);
                // Center M12 stud head / leveling collar
                color("Gold")
                    translate([px, py, hpu_isolator_height_mm])
                        cylinder(d = 20, h = 8, $fn = 6);
            }
        }
    }
}
