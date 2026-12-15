// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-PRESS CONCEPT ENVELOPE ONLY (6.06 x 2.44 x 2.89 m ISO 20-ft HC Dual-Cavity 20 MPa Macro-Block Press).
// NOT fabrication CAD, NOT structurally validated, NOT an ASME accumulator dossier,
// NOT an ISO 16092 press certification, and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

half_l = overall_length_mm / 2;
half_w = overall_width_mm / 2;
ram_drop_mm = ram_stroke_frac * ram_travel_mm;
eject_lift_mm = ejector_frac * ejector_travel_mm;

module macro_block(cx, cy, z0) {
    // 750 x 350 x 400 mm interlocking hollow-core pressed mineral block (35% void vertical cores + top shear keys).
    color("Peru") {
        difference() {
            union() {
                translate([cx - block_length_mm / 2, cy - block_width_mm / 2, z0])
                    cube([block_length_mm, block_width_mm, block_height_mm - 26]);
                // Raised interlocking longitudinal tongue/shear keys on top bearing webs.
                for (kx = [-235, 0, 235]) {
                    translate([cx + kx - 52, cy - 125, z0 + block_height_mm - 32])
                        cube([104, 250, 32]);
                }
            }
            // Two vertical hollow cores (PT strand & cellular mineral insulation cavities).
            for (vx = [-155, 155]) {
                translate([cx + vx - 95, cy - 95, z0 - 6])
                    cube([190, 190, block_height_mm + 16]);
            }
        }
    }
}

module iso_container_frame() {
    // Eight ISO 1CC corner castings defining exact 6060 x 2440 x 2890 mm outer bounding box.
    color("DarkSlateGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                cx = (sx < 0) ? -half_l : (half_l - corner_cast_l_mm);
                cy = (sy < 0) ? -half_w : (half_w - corner_cast_w_mm);
                translate([cx, cy, 0])
                    cube([corner_cast_l_mm, corner_cast_w_mm, corner_cast_h_mm]);
                translate([cx, cy, overall_height_mm - corner_cast_h_mm])
                    cube([corner_cast_l_mm, corner_cast_w_mm, corner_cast_h_mm]);
            }
        }
        // Lower longitudinal perimeter skid rails & transverse end sills.
        for (sy = [-1, 1]) {
            ry = (sy < 0) ? -half_w : (half_w - frame_post_mm);
            translate([-half_l + corner_cast_l_mm - 10, ry, 0])
                cube([overall_length_mm - 2 * corner_cast_l_mm + 20, frame_post_mm, skid_height_mm]);
        }
        for (sx = [-1, 1]) {
            ex = (sx < 0) ? -half_l : (half_l - frame_post_mm);
            translate([ex, -half_w + corner_cast_w_mm - 10, 0])
                cube([frame_post_mm, overall_width_mm - 2 * corner_cast_w_mm + 20, skid_height_mm]);
        }
        // Six intermediate heavy skid cross-beams supporting bolster, hopper, and HPU.
        for (bx = [-2250, -1420, -680, 0, 680, 1650]) {
            translate([bx - 80, -half_w + frame_post_mm - 10, 15])
                cube([160, overall_width_mm - 2 * frame_post_mm + 20, skid_height_mm - 25]);
        }
    }
    // Welded steel skid floor deck plate cleanly embedded into perimeter skid rails.
    color("SlateGray")
        translate([-half_l + 60, -half_w + 60, skid_height_mm - 42])
            cube([overall_length_mm - 120, overall_width_mm - 120, 42]);

    // Four vertical 200 mm ISO corner posts & upper perimeter header frame reaching exact z = 2890 mm.
    color("SteelBlue") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                px = (sx < 0) ? -half_l : (half_l - frame_post_mm);
                py = (sy < 0) ? -half_w : (half_w - frame_post_mm);
                translate([px, py, corner_cast_h_mm - 10])
                    cube([frame_post_mm, frame_post_mm, overall_height_mm - 2 * corner_cast_h_mm + 20]);
            }
        }
        // Top longitudinal roof header rails.
        for (sy = [-1, 1]) {
            ry = (sy < 0) ? -half_w : (half_w - frame_post_mm);
            translate([-half_l + corner_cast_l_mm - 10, ry, overall_height_mm - roof_rail_h_mm])
                cube([overall_length_mm - 2 * corner_cast_l_mm + 20, frame_post_mm, roof_rail_h_mm]);
        }
        // Top transverse end header beams & two intermediate roof tie-beams (clear of twin press cylinders).
        for (sx = [-1, 1]) {
            ex = (sx < 0) ? -half_l : (half_l - frame_post_mm);
            translate([ex, -half_w + corner_cast_w_mm - 10, overall_height_mm - roof_rail_h_mm])
                cube([frame_post_mm, overall_width_mm - 2 * corner_cast_w_mm + 20, roof_rail_h_mm]);
        }
        for (tx = [-1150, 1150]) {
            translate([tx - 70, -half_w + frame_post_mm - 10, overall_height_mm - roof_rail_h_mm + 10])
                cube([140, overall_width_mm - 2 * frame_post_mm + 20, roof_rail_h_mm - 20]);
        }
    }
}

module feed_hopper_and_dry_blender() {
    // West zone (-2820..-1120): dry mineral hopper, ~7% LC3 stabilizer bin, dry-damp ribbon blender, shuttle charge-box.
    // Four grounded blender/hopper support legs.
    color("DarkSlateGray") {
        for (lx = [-2660, -1480]) {
            for (sy = [-1, 1]) {
                translate([lx - 55, sy * 540 - 55, skid_height_mm - 8])
                    cube([110, 110, 1080]);
            }
        }
    }
    // Horizontal continuous dry-damp ribbon blender trough & 15 kW electric drive motor.
    color("SlateGray")
        translate([-2680, -440, 620])
            cube([1480, 880, 620]);
    color("DarkOrange")
        translate([-2790, -220, 930])
            rotate([0, 90, 0])
                cylinder(d = 320, h = 280);
    // Volumetric shuttle charge-box duct feeding blended earth into central dual-cavity mold box.
    color("DimGray")
        translate([-1240, -420, 1140])
            cube([440, 840, 320]);

    // Flared raw mineral earth feed hopper (hopper_width_mm = 1650 across Y) topped by crimson safety grate.
    color("Goldenrod") {
        hull() {
            translate([-2540, -430, 1220])
                cube([980, 860, 40]);
            translate([-2760, -hopper_width_mm / 2, 2460])
                cube([hopper_length_mm, hopper_width_mm, 80]);
        }
    }
    color("Crimson") {
        for (gy = [-680, -340, 0, 340, 680]) {
            translate([-2740, gy - 22, 2530])
                cube([hopper_length_mm - 40, 44, 55]);
        }
    }

    // Gravimetric ~7% LC3 / lime-pozzolan stabilizer day-bin silo & screw-dosing chute on North-West deck.
    color("LightSteelBlue") {
        translate([-1390, 610, skid_height_mm - 8])
            cube([460, 460, 720]);
        translate([-1160, 840, 940])
            cylinder(d1 = 220, d2 = 580, h = 440);
        translate([-1160, 840, 1370])
            cylinder(d = 580, h = 1120);
    }
    color("Silver")
        translate([-1160, 840, 1120])
            rotate([72, 0, 20])
                cylinder(d = 150, h = 680);
}

module four_column_compaction_press() {
    // Center zone (-1020..+1020): closed-loop 6.825 MN (2 x 3.4125 MN) 4-column tie-rod press & dual-cavity die.
    bolster_top_z = 600;
    crown_bot_z = 2240;
    crown_top_z = 2580;

    // Heavy lower steel bolster bed & upper steel crown head.
    color("SteelBlue") {
        translate([-1010, -710, skid_height_mm - 8])
            cube([2020, 1420, bolster_top_z - skid_height_mm + 8]);
        translate([-1010, -710, crown_bot_z])
            cube([2020, 1420, crown_top_z - crown_bot_z]);
    }
    // Four forged tension tie-rods with heavy top & bottom locknuts reacting 6.825 MN internally.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            tx = sx * tie_rod_x_half_mm;
            ty = sy * tie_rod_y_half_mm;
            color("Silver")
                translate([tx, ty, 170])
                    cylinder(d = tie_rod_d_mm, h = 2560);
            color("DarkSlateGray") {
                translate([tx, ty, crown_top_z - 8])
                    cylinder(d = 265, h = 135, $fn = 6);
                translate([tx, ty, 155])
                    cylinder(d = 265, h = 115, $fn = 6);
            }
        }
    }

    // Twin 3.4125 MN hydraulic compaction cylinders (cylinder_od_mm = 460) seated on upper crown head (z <= 2845).
    for (sx = [-1, 1]) {
        cx = sx * 420;
        color("DarkOrange")
            translate([cx, 0, crown_bot_z - 140])
                cylinder(d = cylinder_od_mm, h = 690);
        color("DimGray")
            translate([cx, 0, crown_bot_z + 540])
                cylinder(d = cylinder_od_mm + 40, h = 65);
    }

    // Moving upper compaction platen (platen_length_mm = 1700 x platen_width_mm = 900) driven by ram_stroke_frac.
    platen_bot_z = 1720 - ram_drop_mm;
    color("DodgerBlue") {
        translate([-platen_length_mm / 2, -platen_width_mm / 2, platen_bot_z])
            cube([platen_length_mm, platen_width_mm, platen_thick_mm]);
        // Four platen corner guide-bushing sleeves hugging the tie-rods.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * tie_rod_x_half_mm, sy * tie_rod_y_half_mm, platen_bot_z - 15])
                    cylinder(d = tie_rod_d_mm + 80, h = platen_thick_mm + 30);
                translate([sx * (tie_rod_x_half_mm - 90) - 90, sy * (platen_width_mm / 2 + 40) - 65, platen_bot_z + 15])
                    cube([180, 130, platen_thick_mm - 30]);
            }
        }
    }
    // Twin chrome piston rods & dual hardened steel compaction tamper punches.
    color("Silver") {
        for (sx = [-1, 1]) {
            cx = sx * 420;
            translate([cx, 0, platen_bot_z + platen_thick_mm - 10])
                cylinder(d = cylinder_rod_d_mm, h = (crown_bot_z - 110) - (platen_bot_z + platen_thick_mm - 10));
            translate([cx - (block_length_mm - 30) / 2, -(block_width_mm - 30) / 2, platen_bot_z - 165])
                cube([block_length_mm - 30, block_width_mm - 30, 175]);
        }
    }
    // Two interlocked crimson mechanical ram anti-drop maintenance safety props stowed alongside press columns.
    color("Crimson") {
        for (sx = [-1, 1]) {
            translate([sx * 720 - 45, 580, bolster_top_z - 8])
                cube([90, 90, 960]);
        }
    }

    // Dual-cavity hardened steel mold box seated on twin bolster support pedestals (leaving center open for ejector).
    die_bot_z = 920;
    die_top_z = 1480;
    color("DarkSlateGray") {
        for (sx = [-1, 1]) {
            translate([sx * 640 - 210, -490, bolster_top_z - 8])
                cube([420, 980, die_bot_z - bolster_top_z + 16]);
        }
    }
    // Mold box outer containment wall with twin open 750 x 350 mm cavities.
    color("SlateGray") {
        difference() {
            translate([-920, -470, die_bot_z])
                cube([1840, 940, die_top_z - die_bot_z]);
            for (sx = [-1, 1]) {
                translate([sx * 420 - (block_length_mm + 12) / 2, -(block_width_mm + 12) / 2, die_bot_z + 30])
                    cube([block_length_mm + 12, block_width_mm + 12, die_top_z - die_bot_z]);
            }
        }
    }
    // Lower hydraulic ejector cylinder & lifting crosshead ejecting twin 150.15 kg blocks by eject_lift_mm.
    color("DarkOrange")
        translate([0, 0, bolster_top_z - 180])
            cylinder(d = 250, h = 520);
    color("Silver") {
        translate([0, 0, bolster_top_z + 320])
            cylinder(d = 140, h = 110 + eject_lift_mm);
        translate([-780, -165, 955 + eject_lift_mm])
            cube([1560, 330, 40]);
    }
    for (sx = [-1, 1]) {
        macro_block(sx * 420, 0, 990 + eject_lift_mm);
    }
}

module outfeed_hpu_and_controls() {
    // East zone (+1180..+2730): 1.55 m outfeed roller conveyor, laser verifier arch, accumulator HPU & PLC/safety.
    conv_x0 = 1180;
    conv_x1 = conv_x0 + conveyor_length_mm;

    // Outfeed roller conveyor legs & twin steel side channels.
    color("DarkSlateGray") {
        for (lx = [conv_x0 + 90, conv_x1 - 90]) {
            for (sy = [-1, 1]) {
                translate([lx - 45, sy * (conveyor_width_mm / 2 - 45) - 45, skid_height_mm - 8])
                    cube([90, 90, conveyor_deck_z_mm - skid_height_mm - 12]);
            }
        }
        for (sy = [-1, 1]) {
            ry = sy * (conveyor_width_mm / 2 - 35) - 35;
            translate([conv_x0, ry, conveyor_deck_z_mm - 135])
                cube([conveyor_length_mm, 70, 125]);
        }
    }
    // Ten heavy steel transfer rollers & conveyor drive gearmotor.
    color("Silver") {
        for (i = [0 : 9]) {
            rx = conv_x0 + 75 + i * ((conveyor_length_mm - 150) / 9);
            translate([rx, 0, conveyor_deck_z_mm - 45])
                rotate([90, 0, 0])
                    cylinder(d = 90, h = conveyor_width_mm - 90, center = true);
        }
    }
    color("DarkOrange")
        translate([conv_x1 - 240, conveyor_width_mm / 2 - 10, conveyor_deck_z_mm - 85])
            rotate([90, 0, 0])
                cylinder(d = 175, h = 230);

    // Two freshly pressed 750 x 350 x 400 mm hollow-core macro-blocks staged on outfeed conveyor for M-SET pickup.
    macro_block(conv_x0 + 390, 0, conveyor_deck_z_mm - 4);
    macro_block(conv_x0 + 1160, 0, conveyor_deck_z_mm - 4);

    // Inline laser +/-0.3 mm dimensional verifier gantry arch straddling the outfeed conveyor.
    arch_x = conv_x0 + 775;
    color("ForestGreen") {
        for (sy = [-1, 1]) {
            translate([arch_x - 45, sy * (conveyor_width_mm / 2 + 25) - 40, skid_height_mm - 8])
                cube([90, 80, 1580]);
        }
        translate([arch_x - 70, -(conveyor_width_mm / 2 + 65), 1740])
            cube([140, conveyor_width_mm + 130, 120]);
    }

    // Accumulator-assisted high-pressure electro-hydraulic HPU on South-East skid (-1120..-530 in Y).
    color("SteelBlue")
        translate([1240, -1100, skid_height_mm - 8])
            cube([1480, 560, 620]);
    color("DarkOrange") {
        for (mx = [1420, 1820]) {
            translate([mx, -820, 845])
                rotate([0, 90, 0])
                    cylinder(d = 290, h = 340);
        }
    }
    // Three vertical ASME-class nitrogen piston accumulators + oil cooler & red dump-to-tank safety manifold.
    color("Crimson") {
        for (ax = [2260, 2460, 2660]) {
            translate([ax, -820, 845])
                cylinder(d = 195, h = 1120);
        }
        translate([1255, -720, 845])
            cube([155, 190, 310]);
    }
    color("DimGray")
        translate([1320, -1085, 1180])
            cube([740, 260, 540]);

    // Sealed press PLC & ISO 16092 safety relay cabinet on North-East skid (+570..+1100 in Y).
    color("RoyalBlue")
        translate([2020, 580, skid_height_mm - 8])
            cube([720, 520, 1620]);
    // Four corner crimson E-stop & light-curtain safety bollards mounted cleanly inside container posts.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            bx = sx * (half_l - frame_post_mm - 65);
            by = sy * (half_w - frame_post_mm - 65);
            color("Crimson")
                translate([bx - 40, by - 40, skid_height_mm - 8])
                    cube([80, 80, 1260]);
            color("Gold")
                translate([bx, by, 1485])
                    cylinder(d = 85, h = 75);
        }
    }
}

module acms_v2_m_press_concept() {
    iso_container_frame();
    feed_hopper_and_dry_blender();
    four_column_compaction_press();
    outfeed_hpu_and_controls();
}

acms_v2_m_press_concept();
