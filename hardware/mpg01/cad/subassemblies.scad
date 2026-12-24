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

// 12. 50 mm mineral-wool baffled acoustic HPU shroud with ventilated front/rear louvers
//     (AN-MPG-012A: -17.08 dBA insertion loss passing 50 dBA nighttime @ 7.5-15 m, >= 0.168 m^2
//     cooling louver free area with 0.22 m^2 provided; fits strictly within 720 x 960 mm HPU pad).
module hpu_acoustic_shroud_assembly(cx = 0, cy = 0, w = 720, d = 960, h = 1520, z_base = 40) {
    t = hpu_shroud_wall_mm;
    translate([cx, cy, z_base]) {
        // Translucent 50 mm acoustic steel + mineral-wool side walls & top cover lid
        color([0.32, 0.42, 0.48, 0.42]) {
            // Left and right longitudinal walls
            translate([-w / 2, -d / 2, 0])
                cube([t, d, h - t]);
            translate([w / 2 - t, -d / 2, 0])
                cube([t, d, h - t]);
            // Front (-Y) and rear (+Y) walls flanking the louver openings
            translate([-w / 2 + t, -d / 2, 0])
                cube([w - 2 * t, t, 320]);
            translate([-w / 2 + t, -d / 2, 920])
                cube([w - 2 * t, t, h - t - 920]);
            translate([-w / 2 + t, d / 2 - t, 0])
                cube([w - 2 * t, t, 320]);
            translate([-w / 2 + t, d / 2 - t, 920])
                cube([w - 2 * t, t, h - t - 920]);
            // Top insulated weather cap lid
            translate([-w / 2, -d / 2, h - t])
                cube([w, d, t]);
        }
        // Solid baffled intake/exhaust cooling louver slats on front (-Y) and rear (+Y) openings
        // (5 angled acoustic slats per face; 0.22 m^2 combined louver free area)
        color("DarkSlateGray") {
            for (sy = [-1, 1]) {
                y_face = sy * (d / 2 - t * 0.5);
                for (k = [0 : 4]) {
                    z_slat = 360 + k * 115;
                    translate([-w / 2 + t + 8, y_face - t * 0.45, z_slat])
                        cube([w - 2 * t - 16, t * 0.90, 26]);
                }
            }
        }
        // Top acoustic inspection hatch rim & lifting eyes
        color("SlateGray")
            translate([-(w - 140) / 2, -(d - 160) / 2, h])
                cube([w - 140, d - 160, 18]);
    }
}

// 13. Overhead horizontal roof-plane HSS 80x80x6.3 X-bracing diaphragm per bay
//     (AN-MPG-013A: ties open front header to braced rear wall clear above all vehicles/lifts;
//     back-to-back vertical offset places twin diagonals cleanly on opposite faces of the gusset plane).
module roof_diaphragm_bracing_bay(x_left, x_right, y_front, y_rear, z_roof) {
    inset = 50;
    dx = (x_right - x_left) - 2 * inset;
    dy = (y_rear - y_front) - 2 * inset;
    diag_len = sqrt(dx * dx + dy * dy);
    ang_deg = atan2(dy, dx);
    z_off = c_box_brace_size * 0.5 + 10;
    color("SteelBlue") {
        // First horizontal roof diagonal (lower gusset face)
        translate([x_left + inset, y_front + inset, z_roof - z_off])
            rotate([0, 0, ang_deg])
                translate([0, -c_box_brace_size / 2, -c_box_brace_size / 2])
                    cube([diag_len, c_box_brace_size, c_box_brace_size]);
        // Second horizontal roof diagonal (upper gusset face, clear of first diagonal)
        translate([x_left + inset, y_rear - inset, z_roof + z_off])
            rotate([0, 0, -ang_deg])
                translate([0, -c_box_brace_size / 2, -c_box_brace_size / 2])
                    cube([diag_len, c_box_brace_size, c_box_brace_size]);
    }
    // Four horizontal corner gusset plates inside roof header plane (z = z_roof +- 8 mm)
    color("SlateGray") {
        for (gx = [x_left, x_right - 140]) {
            for (gy = [y_front, y_rear - 140]) {
                translate([gx, gy, z_roof - 8])
                    cube([140, 140, 16]);
            }
        }
    }
}

// 14. Outer end-wall (x = +-total_width/2) HSS 80x80x6.3 Y-tie strut & diagonal X-bracing
//     (AN-MPG-013A: closes 3D C-box cutting roof twist 8.1x/6.9x & Y-drift 16.9x/23.7x while
//     preserving 100% unobstructed front drive-in access at y = -column_y_half).
module side_wall_diagonal_bracing_bay(x_plane, y_front, y_rear, z_bot, z_top) {
    dy_full = y_rear - y_front;
    z_mid = 0.5 * (z_bot + z_top);
    // Horizontal mid-height Y-tie compression strut spanning cleanly between front and rear outer columns
    color("SteelBlue")
        translate([x_plane - 60, y_front, z_mid - 60])
            cube([120, dy_full, 120]);
    // Lower and upper tier back-to-back X-bracing diagonals strictly within the 180 mm column thickness
    inset_y = 60;
    inset_z = 50;
    x_off = c_box_brace_size * 0.5 + 8;
    for (tier = [[z_bot, z_mid - 60], [z_mid + 60, z_top]]) {
        zb = tier[0] + inset_z;
        zt = tier[1] - inset_z;
        dy = dy_full - 2 * inset_y;
        dz = zt - zb;
        diag_len = sqrt(dy * dy + dz * dz);
        ang_deg = atan2(dz, dy);
        color("SteelBlue") {
            // Ascending diagonal on inner face of central gusset plane
            translate([x_plane - x_off, y_front + inset_y, zb])
                rotate([ang_deg, 0, 0])
                    translate([-c_box_brace_size / 2, 0, -c_box_brace_size / 2])
                        cube([c_box_brace_size, diag_len, c_box_brace_size]);
            // Descending diagonal on outer face of central gusset plane (clear of ascending diagonal)
            translate([x_plane + x_off, y_front + inset_y, zt])
                rotate([-ang_deg, 0, 0])
                    translate([-c_box_brace_size / 2, 0, -c_box_brace_size / 2])
                        cube([c_box_brace_size, diag_len, c_box_brace_size]);
        }
    }
    // Corner gusset plates at outer side-wall column nodes (x = x_plane +- 8 mm)
    color("SlateGray") {
        for (gy = [y_front, y_rear - 140]) {
            for (gz = [z_bot, z_top - 140]) {
                translate([x_plane - 8, gy, gz])
                    cube([16, 140, 140]);
            }
        }
    }
}

// 15. Roof-mounted 25.0 W/K air-blast hydraulic oil cooler + axial fan cowl seated atop the
//     50 mm HPU acoustic shroud (AN-MPG-010A / AN-MPG-014A: caps 45 C summer oil at 58.98 C
//     with 0 thermal lockouts and cuts p95 rush wait 57.3%; strictly within 720 x 960 mm HPU pad).
module hpu_oil_cooler_assembly(cx = 0, cy = 0, z_base = 1578) {
    core_h = hpu_cooler_h - 60;
    fan_h = 60;
    translate([cx, cy, z_base]) {
        // Finned aluminum heat-exchanger core enclosure
        color("SlateGray")
            translate([-hpu_cooler_w / 2, -hpu_cooler_d / 2, 0])
                cube([hpu_cooler_w, hpu_cooler_d, core_h]);
        // Recessed cooling-fin visual strips on front (-Y) and rear (+Y) core faces
        color("DarkSlateGray") {
            for (sy = [-1, 1]) {
                y_face = sy * (hpu_cooler_d / 2 + 1);
                for (k = [0 : 4]) {
                    translate([-hpu_cooler_w * 0.42, y_face - 2, 18 + k * 32])
                        cube([hpu_cooler_w * 0.84, 4, 14]);
                }
            }
        }
        // Supply & return hydraulic oil manifold bosses on +X side facing gantry cylinders
        color("Goldenrod") {
            for (sy = [-1, 1]) {
                translate([hpu_cooler_w / 2, sy * 120, core_h * 0.5])
                    rotate([0, 90, 0])
                        cylinder(d = 42, h = 44);
            }
        }
        // Top axial cooling fan cowl & crossed protective guard ribs
        color("DimGray")
            translate([0, 0, core_h])
                cylinder(d = hpu_cooler_fan_d, h = fan_h);
        color("Silver") {
            translate([-hpu_cooler_fan_d * 0.46, -6, core_h + fan_h])
                cube([hpu_cooler_fan_d * 0.92, 12, 8]);
            translate([-6, -hpu_cooler_fan_d * 0.46, core_h + fan_h])
                cube([12, hpu_cooler_fan_d * 0.92, 8]);
        }
    }
}

// 16. 25 mm calcium-silicate R60+ passive fire-board column encasement with C5 road-salt
//     splash-zone bottom drainage collar (AN-MPG-015A: keeps 2L HSS 180 and 4L HSS 220 columns
//     below 550 C through 90 min ISO 834 & EV thermal runaway; non-overlapping butt-jointed panels).
module fire_cladding_column_assembly(cx = 0, cy = 0, col_w = 180, col_h = 4155, z_base = 25) {
    tb = fire_board_thick_mm;
    out_w = col_w + 2 * tb;
    collar_h = min(fire_collar_height_mm, col_h * 0.4);
    board_h = max(120, col_h - collar_h);
    translate([cx, cy, z_base]) {
        // Bottom 200 mm C5 road-salt splash-zone galvanized/epoxy drainage skirt around column base
        color("DarkSlateGray") {
            // Front & rear collar plates (full outer width)
            for (sy = [-1, 1]) {
                y0 = (sy < 0) ? (-out_w / 2 - 4) : (out_w / 2);
                translate([-out_w / 2 - 4, y0, 0])
                    cube([out_w + 8, 4, collar_h]);
            }
            // Left & right collar plates (between front & rear plates, zero overlap)
            for (sx = [-1, 1]) {
                x0 = (sx < 0) ? (-out_w / 2 - 4) : (out_w / 2);
                translate([x0, -out_w / 2, 0])
                    cube([4, out_w, collar_h]);
            }
        }
        // 4-sided 25 mm calcium-silicate fire-board encasement (butt-jointed, zero self-overlap)
        color([0.92, 0.90, 0.84, 0.78]) {
            // Front (-Y) and rear (+Y) full-width panels
            translate([-out_w / 2, -out_w / 2, 0])
                cube([out_w, tb, col_h]);
            translate([-out_w / 2, col_w / 2, 0])
                cube([out_w, tb, col_h]);
            // Left (-X) and right (+X) infill panels strictly between front & rear boards
            translate([-out_w / 2, -col_w / 2, 0])
                cube([tb, col_w, col_h]);
            translate([col_w / 2, -col_w / 2, 0])
                cube([tb, col_w, col_h]);
        }
        // Corner galvanized steel retaining straps spaced above splash collar
        color("Silver") {
            for (sz = [collar_h + 100, collar_h + board_h * 0.5, col_h - 80]) {
                if (sz < col_h - 20) {
                    for (sy = [-1, 1]) {
                        y_s = (sy < 0) ? (-out_w / 2 - 3) : (out_w / 2);
                        translate([-out_w / 2, y_s, sz])
                            cube([out_w, 3, 28]);
                    }
                    for (sx = [-1, 1]) {
                        x_s = (sx < 0) ? (-out_w / 2 - 3) : (out_w / 2);
                        translate([x_s, -out_w / 2, sz])
                            cube([3, out_w, 28]);
                    }
                }
            }
        }
    }
}

// 17. 1,500 mm (12%) steel approach ramp & bolted elastomer rear structural bumper (AN-MPG-016A / SR-MPG-005).
module entry_ramp_and_rear_bumper_assembly(
    bay_center_x,
    y_front_edge,
    y_rear_col_inner,
    bay_clear_w,
    include_ramp = true,
    include_bumper = true
) {
    deck_h = guide_rail_height + pallet_thick;
    ramp_w = pallet_width;
    if (include_ramp) {
        // 12% straight approach wedge rising cleanly from z=0 to z=180 mm pallet deck top
        color("SlateGray")
            translate([bay_center_x - ramp_w / 2, y_front_edge - entry_ramp_length_mm, 0])
                rotate([90, 0, 90])
                    linear_extrude(height = ramp_w)
                        polygon(points = [
                            [0, 0],
                            [entry_ramp_length_mm, 0],
                            [entry_ramp_length_mm, deck_h]
                        ]);
        // Low-profile side tire-alignment curb strips along ramp edges
        color("Goldenrod") {
            for (sx = [-1, 1]) {
                cx_k = (sx < 0) ? (bay_center_x - ramp_w / 2) : (bay_center_x + ramp_w / 2 - 45);
                translate([cx_k, y_front_edge - entry_ramp_length_mm, 0])
                    rotate([90, 0, 90])
                        linear_extrude(height = 45)
                            polygon(points = [
                                [0, 0],
                                [entry_ramp_length_mm, 0],
                                [entry_ramp_length_mm, deck_h + 45],
                                [0, 45]
                            ]);
            }
        }
    }
    if (include_bumper) {
        // Bolted rear steel backing channel + elastomer cushion pads shielding rear columns/cylinders
        bumper_w = bay_clear_w - 60;
        z_bot = 420;
        color("DimGray")
            translate([bay_center_x - bumper_w / 2, y_rear_col_inner - 20, z_bot])
                cube([bumper_w, 20, rear_bumper_height_mm]);
        color("Firebrick")
            for (bx = [-0.32, 0.0, 0.32]) {
                translate([bay_center_x + bx * bumper_w - 180, y_rear_col_inner - 50, z_bot + 10])
                    cube([360, 30, rear_bumper_height_mm - 20]);
            }
    }
}

// 18. 46.8 m^2 (18 x 400 Wp = 7.20 kWp) C-box rooftop solar PV canopy & racking rails (AN-MPG-017A).
module rooftop_pv_canopy_assembly(total_w, frame_d, z_roof_top) {
    rail_len = total_w + 180;
    // Four longitudinal aluminum racking rails seated atop C-box overhead beams
    color("Silver") {
        for (ry = [-2250, -750, 750, 2250]) {
            translate([-rail_len / 2, ry - 22.5, z_roof_top])
                cube([rail_len, 45, pv_canopy_rail_h_mm]);
        }
    }
    // 18 framed monocrystalline solar PV modules (6 columns x 3 rows)
    n_cols = 6;
    n_rows = 3;
    mod_w = 1240;
    mod_d = 1760;
    pitch_x = 1290;
    pitch_y = 1820;
    z_mod = z_roof_top + pv_canopy_rail_h_mm;
    for (ic = [0 : n_cols - 1]) {
        px = -((n_cols - 1) * pitch_x) / 2 + ic * pitch_x;
        for (ir = [0 : n_rows - 1]) {
            py = -((n_rows - 1) * pitch_y) / 2 + ir * pitch_y;
            color("MidnightBlue")
                translate([px - mod_w / 2, py - mod_d / 2, z_mod])
                    cube([mod_w, mod_d, pv_canopy_panel_thick_mm]);
        }
    }
}

// 19. Shared OCE-CTL-01 96 V / 30 kWh LFP BESS enclosure & SR-MPG-002 latch-interlocked EV busbar dock (AN-MPG-017A).
module lfp_bess_and_ev_dock_assembly(cx, cy, z_base = 0, include_ev_dock = true) {
    // Grounded NEMA steel LFP BESS enclosure housing shared PART-BAT-LFP-PACK
    color("Teal")
        translate([cx - lfp_bess_w / 2, cy - lfp_bess_d / 2, z_base])
            cube([lfp_bess_w, lfp_bess_d, lfp_bess_h]);
    // Bidirectional hybrid peak-shaving inverter & DC disconnect cowl atop enclosure
    color("SlateGray")
        translate([cx - 280, cy - 320, z_base + lfp_bess_h])
            cube([560, 640, 280]);
    if (include_ev_dock) {
        // Stationary spring-loaded EV charging busbar docking pad interlocked to SR-MPG-002 latches
        dock_x = cx + lfp_bess_w / 2;
        color("DarkOrange")
            translate([dock_x, cy - ev_dock_pad_d / 2, z_base + 520])
                cube([ev_dock_pad_w, ev_dock_pad_d, ev_dock_pad_h]);
        color("Gold")
            for (dy = [-42, 0, 42]) {
                translate([dock_x + ev_dock_pad_w, cy + dy - 12, z_base + 542])
                    cube([18, 24, 36]);
            }
    }
}

// 20. Interlock v2 dual-channel 1oo2 sensor kit: safety relay module atop interlock cabinet,
//     hydraulic cylinder-base draw-wire skew transducers, rear-bumper impact limit switches,
//     and oil-cooler axial fan inductive tachometer pickup (AN-MPG-018A; NOT_CERTIFIED_PL_SIL_TBD).
module interlock_v2_sensor_kit_assembly(
    relay_c = [0, 0, 0],
    drawwire_pts = [],
    bumper_switch_pts = [],
    tach_c = undef
) {
    // Dual-channel 1oo2 safety relay module + front DIN-rail lip (overlapped union for manifold STL)
    union() {
        color("Gold")
            translate([relay_c[0] - iv2_relay_w / 2, relay_c[1] - iv2_relay_d / 2, relay_c[2]])
                cube([iv2_relay_w, iv2_relay_d, iv2_relay_h]);
        color("DarkSlateGray")
            translate([relay_c[0] - (iv2_relay_w - 40) / 2, relay_c[1] - iv2_relay_d / 2 - 12, relay_c[2] + 10])
                cube([iv2_relay_w - 40, 14, 24]);
    }
    // Hydraulic cylinder-base draw-wire skew transducer housings + top cable-exit collars
    for (pt = drawwire_pts) {
        union() {
            color("DarkOrange")
                translate([pt[0] - iv2_drawwire_housing / 2, pt[1] - iv2_drawwire_housing / 2, pt[2]])
                    cube([iv2_drawwire_housing, iv2_drawwire_housing, iv2_drawwire_housing]);
            color("Silver")
                translate([pt[0], pt[1], pt[2] + iv2_drawwire_housing - 2])
                    cylinder(d = 22, h = 26);
        }
    }
    // Rear-bumper mechanical impact switch housings mounted behind rear structural bumpers
    for (pt = bumper_switch_pts) {
        color("Crimson")
            translate([
                pt[0] - iv2_bumper_switch_w / 2,
                pt[1] - iv2_bumper_switch_d / 2,
                pt[2] - iv2_bumper_switch_h / 2
            ])
                cube([iv2_bumper_switch_w, iv2_bumper_switch_d, iv2_bumper_switch_h]);
    }
    // Cooler-fan inductive tachometer pickup body seated atop oil cooler core beside fan cowl
    if (!is_undef(tach_c)) {
        color("SteelBlue")
            translate([tach_c[0], tach_c[1], tach_c[2]])
                cylinder(d = iv2_tach_d, h = iv2_tach_h);
    }
}
