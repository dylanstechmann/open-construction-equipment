// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-RAIL-ARM-01 (DD06-FLT-005) CONCEPT ENVELOPE ONLY.
// NOT fabrication CAD, NOT structurally validated, NOT an anchor embedment design,
// and NOT an overhead lifting certification. Visualization envelope only.
// Preserves surfaced R0 corpus blockers ENG-C04 and ACC-014 unmodified.

include <parameters.scad>

$fn = visual_detail;

rail_z0 = overall_height_mm - rail_beam_h_mm;
stanchion_x_half = overall_length_mm / 2 - baseplate_size_mm / 2;
stanchion_y_half = overall_width_mm / 2 - baseplate_size_mm / 2;
wall_y = overall_width_mm / 2;
rail_y_half = stanchion_y_half;
// Recessed UHMWPE wear strip sits flush inside the rail/trolley interface so structural stack = rail_beam_h_mm (140) + trolley_frame_h_mm (180) = 320 mm (exact ENG-C04 parity).
trolley_top_z = rail_z0;
trolley_bot_z = trolley_top_z - trolley_frame_h_mm;

module wall_anchor_plate(ax, az, standoff_z0 = undef) {
    // ACC-014 M8 wall-anchor plate seated flush at gallery back-wall datum (y = +wall_y).
    plate_t = 22;
    sz0 = is_undef(standoff_z0) ? (az - 55) : standoff_z0;
    color("SlateGray")
        translate([ax - anchor_plate_w_mm / 2, wall_y - plate_t, az - anchor_plate_h_mm / 2])
            cube([anchor_plate_w_mm, plate_t, anchor_plate_h_mm]);
    // Four M8 anchor bolt heads at 120 mm horizontal x 280 mm vertical bolt pattern (matches synthetic-acms-rail-arm01.json).
    color("Goldenrod") {
        for (bx = [-60, 60]) {
            for (bz = [-140, 140]) {
                translate([ax + bx, wall_y - plate_t - 18, az + bz])
                    rotate([-90, 0, 0])
                        cylinder(d = 22, h = 20);
            }
        }
    }
    // Standoff bracket tying back-wall anchor plate cleanly to rear overhead rail / stanchion face (clear of trolley & keeper lugs).
    standoff_y = wall_y - plate_t - (rail_y_half + rail_beam_w_mm / 2);
    if (standoff_y > 0) {
        color("DimGray")
            translate([ax - 45, rail_y_half + rail_beam_w_mm / 2 - 4, sz0])
                cube([90, standoff_y + 8, 110]);
    }
}

module stanchions_and_wall_anchors() {
    // Four HSS gallery stanchions on floor anchor baseplates (z = 0..rail_z0).
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            cx = sx * stanchion_x_half;
            cy = sy * stanchion_y_half;
            color("SlateGray") {
                translate([cx - baseplate_size_mm / 2, cy - baseplate_size_mm / 2, 0])
                    cube([baseplate_size_mm, baseplate_size_mm, baseplate_thick_mm]);
                translate([cx - stanchion_size_mm / 2, cy - stanchion_size_mm / 2, baseplate_thick_mm])
                    cube([stanchion_size_mm, stanchion_size_mm, rail_z0 - baseplate_thick_mm]);
            }
        }
    }

    // Continuous back-wall steel ledger bar + 4 ACC-014 M8 anchor plates at exact 1,000 mm pitch.
    ledger_z = rail_z0 + rail_beam_h_mm / 2;
    color("SteelBlue")
        translate([-overall_length_mm / 2, wall_y - 24, ledger_z - 55])
            cube([overall_length_mm, 24, 110]);

    for (i = [0 : 3]) {
        ax = -1.5 * anchor_pitch_mm + i * anchor_pitch_mm;
        // Upper standoff seated at rail_z0 + 10 (z = 1970..2080), strictly above translating end-trucks (z_max = 1960).
        wall_anchor_plate(ax, overall_height_mm - anchor_plate_h_mm / 2, rail_z0 + 10);
    }
    // Mid-height wall brace plates at outer stanchions (z = 1,050 mm).
    for (sx = [-1, 1]) {
        wall_anchor_plate(sx * stanchion_x_half, 1050);
    }
}

module overhead_rails_and_guides() {
    // Twin overhead longitudinal HSS rail beams flush with 2,100 mm gallery ceiling datum.
    for (sy = [-1, 1]) {
        ry = sy * rail_y_half;
        color("SteelBlue")
            translate([-overall_length_mm / 2, ry - rail_beam_w_mm / 2, rail_z0])
                cube([overall_length_mm, rail_beam_w_mm, rail_beam_h_mm]);
        // Sacrificial UHMWPE linear wear guide strips recessed flush at the rail/trolley plane.
        color("DarkOrange")
            translate([-overall_length_mm / 2 + stanchion_size_mm, ry - 36, rail_z0 - uhmwpe_strip_h_mm / 2])
                cube([overall_length_mm - 2 * stanchion_size_mm, 72, uhmwpe_strip_h_mm]);
    }

    // End and intermediate top cross tie-beams flush with rail upper web (z >= rail_z0 + 40, strictly above all translating trolley parts).
    tie_clear_y = 2 * rail_y_half - rail_beam_w_mm;
    color("SteelBlue") {
        for (tx = [-stanchion_x_half, -anchor_pitch_mm / 2, anchor_pitch_mm / 2, stanchion_x_half]) {
            translate([tx - 55, -tie_clear_y / 2 - 4, rail_z0 + 40])
                cube([110, tie_clear_y + 8, rail_beam_h_mm - 40]);
        }
    }

    // Bolted mechanical rail hard stops and West/East end-stop proximity sensors.
    for (sx = [-1, 1]) {
        stop_x = sx * (stanchion_x_half - stanchion_size_mm / 2 - 45);
        color("Crimson") {
            for (sy = [-1, 1]) {
                translate([stop_x - 25, sy * rail_y_half - 40, trolley_top_z - 90])
                    cube([50, 80, 90]);
            }
        }
        color("ForestGreen")
            translate([stop_x - 30, -80, rail_z0 - 24])
                cube([60, 160, 36]);
    }

    // Overhead ANSI-80 linear drive chain channel along front (-Y) rail outer web (strictly clear of inner keeper lugs and rear wall anchors).
    color("DimGray")
        translate([-stanchion_x_half + 70, -rail_y_half - rail_beam_w_mm / 2 - 44, rail_z0 + 4])
            cube([2 * stanchion_x_half - 140, 48, 60]);

    // Passive overhead steel catch-line drop-arrest rail & anchor lugs routed between end-truck top (z = rail_z0) and tie-beam underside (z = rail_z0 + 40).
    color("DarkRed") {
        translate([-stanchion_x_half + 60, rail_y_half - rail_beam_w_mm / 2 - 76, rail_z0 + 18])
            rotate([0, 90, 0])
                cylinder(d = 18, h = 2 * stanchion_x_half - 120);
        for (sx = [-1, 1]) {
            translate([sx * (stanchion_x_half - 60) - 24, rail_y_half - rail_beam_w_mm / 2 - 96, rail_z0 + 2])
                cube([48, 100, 42]);
        }
    }
}

module translating_trolley_and_service_arm() {
    tx = (trolley_x_frac - 0.5) * trolley_travel_mm;
    end_truck_w = 2 * rail_y_half + rail_beam_w_mm + 24;
    end_truck_x_off = trolley_length_mm / 2 - 55;

    // Translating twin end-trucks and longitudinal bridge beams riding under UHMWPE guides.
    for (sx = [-1, 1]) {
        color("DeepSkyBlue")
            translate([tx + sx * end_truck_x_off - 55, -end_truck_w / 2, trolley_bot_z])
                cube([110, end_truck_w, trolley_frame_h_mm]);
        // Anti-derailment keeper lugs riding 5 mm inside the INNER rail webs (strictly clear of rear wall standoffs, front chain channel, catch-line, and upper tie-beams).
        color("Crimson") {
            for (sy = [-1, 1]) {
                lug_y = sy * (rail_y_half - rail_beam_w_mm / 2 - 14) - 9;
                translate([tx + sx * end_truck_x_off - 35, lug_y, rail_z0 - 40])
                    cube([70, 18, 72]);
            }
        }
    }
    color("SkyBlue") {
        for (sy = [-1, 1]) {
            translate([tx - end_truck_x_off + 55, sy * 210 - 60, trolley_bot_z + 15])
                cube([trolley_length_mm - 220, 120, trolley_frame_h_mm - 30]);
        }
    }

    // ANSI-80 drive sprocket housing engaging front (-Y) outer chain channel and underslung 2.2 kW geared electric trolley travel motor.
    color("DarkOrange")
        translate([tx - end_truck_x_off - 65, -rail_y_half - rail_beam_w_mm / 2 - 56, trolley_top_z - 90])
            cube([130, 52, 120]);
    color("ForestGreen")
        translate([tx - end_truck_x_off, -390, trolley_bot_z - 75])
            rotate([90, 0, 0])
                cylinder(d = 175, h = 210, center = true);

    // Catch-line sliding arrestor shuttle & mounting bracket linking +Y bridge beam to overhead catch-line (strictly below tie-beam underside z = rail_z0 + 40).
    color("DarkRed") {
        translate([tx - 32, 266, trolley_bot_z + 115])
            cube([64, 94, 40]);
        translate([tx - 32, rail_y_half - rail_beam_w_mm / 2 - 96, trolley_bot_z + 115])
            cube([64, 42, rail_z0 + 34 - (trolley_bot_z + 115)]);
    }

    // Central service-arm azimuth hub and underslung 2.2 kW arm-drive motor (strictly below z = rail_z0 tie-beam clearance).
    color("DimGray")
        translate([tx, 0, trolley_bot_z - 70])
            cylinder(d = 290, h = trolley_frame_h_mm + 65);
    color("ForestGreen")
        translate([tx + 125, 0, trolley_bot_z + 10])
            cylinder(d = 155, h = trolley_frame_h_mm - 20);

    // Vertical articulated/telescoping service arm mast descending below trolley hub.
    mast_top_z = trolley_bot_z - 40;
    mast_bot_z = mast_top_z - arm_mast_length_mm;
    color("Goldenrod")
        translate([tx - arm_mast_w_mm / 2, -arm_mast_w_mm / 2, mast_bot_z])
            cube([arm_mast_w_mm, arm_mast_w_mm, arm_mast_length_mm]);

    // Articulated telescoping reach boom extending along -Y (into gallery/cartridge bay) up to arm_reach_mm.
    reach_stroke = arm_reach_mm - 260;
    ext_y = arm_extend_frac * reach_stroke;
    drop_z = arm_extend_frac * 160;
    elbow_z = mast_bot_z + 110 - drop_z;

    // Vertical drop sleeve extending slightly when arm deploys.
    if (drop_z > 1) {
        color("DarkGoldenrod")
            translate([tx - 70, -70, elbow_z])
                cube([140, 140, mast_bot_z - elbow_z + 80]);
    }

    // Telescoping horizontal reach forearm housing and extending slider beam.
    color("SteelBlue")
        translate([tx - 65, -240 - ext_y, elbow_z - 60])
            cube([130, 260 + ext_y, 120]);
    color("Silver")
        translate([tx - 48, -260 - ext_y, elbow_z - 42])
            cube([96, 120 + ext_y, 84]);

    // Quick-change tool-magazine wrist coupler plate (PART-QA-COUPLER-PLATE) at arm tip.
    wrist_y = -260 - ext_y;
    color("LightSteelBlue")
        translate([tx - wrist_width_mm / 2, wrist_y - 55, elbow_z - wrist_height_mm / 2])
            cube([wrist_width_mm, 55, wrist_height_mm]);
    // Positive mechanical wrist lock pins and tool-magazine nose lugs.
    color("Crimson") {
        for (sx = [-1, 1]) {
            translate([tx + sx * (wrist_width_mm / 2 - 42), wrist_y - 88, elbow_z - 22])
                cube([28, 36, 44]);
        }
    }
    color("DimGray")
        translate([tx, wrist_y - 55, elbow_z])
            rotate([90, 0, 0])
                cylinder(d = 88, h = 42);
}

module controls_and_estop_cabinets() {
    // Mounted cleanly on West-Rear stanchion facing inward into gallery aisle.
    cx = -stanchion_x_half + stanchion_size_mm / 2;
    cy = stanchion_y_half - 120;

    // Open-source SF1 rail-arm PLC & diagnostics node.
    color("RoyalBlue")
        translate([cx, cy - 120, 1140])
            cube([180, 240, 360]);

    // Independent hardwired SF0 catch-line & E-stop safety box with dual E-stop buttons.
    color("Crimson")
        translate([cx, cy - 120, 740])
            cube([180, 240, 320]);
    for (dz = [840, 960]) {
        color("Gold")
            translate([cx + 180, cy, dz])
                rotate([0, 90, 0])
                    cylinder(d = 60, h = 18);
        color("Red")
            translate([cx + 198, cy, dz])
                rotate([0, 90, 0])
                    cylinder(d = 50, h = 24);
    }
}

module acms_rail_arm01_concept() {
    stanchions_and_wall_anchors();
    overhead_rails_and_guides();
    translating_trolley_and_service_arm();
    controls_and_estop_cabinets();
}

acms_rail_arm01_concept();
