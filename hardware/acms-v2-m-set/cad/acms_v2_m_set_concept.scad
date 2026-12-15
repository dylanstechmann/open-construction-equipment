// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-SET (V2S) CONCEPT ENVELOPE ONLY (15.0 x 4.0 x 5.2 m Open-Web Triangular Truss Gantry).
// NOT fabrication CAD, NOT structurally validated, NOT a crane certification,
// and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

trolley_x = (trolley_x_frac - 0.5) * trolley_travel_mm;
head_bottom_z = head_home_bottom_z_mm - hoist_z_frac * hoist_stroke_mm;
portal_beam_top_z = truss_bot_chord_z_mm - chord_od_mm / 2 + 18;
portal_beam_bot_z = portal_beam_top_z - portal_beam_h_mm;
bay_len_mm = (truss_length_mm - 200) / truss_bay_count;

// Helper: tubular steel strut connecting two 3D node points inside chord centerlines.
module tubular_strut(p1, p2, dia) {
    dx = p2[0] - p1[0];
    dy = p2[1] - p1[1];
    dz = p2[2] - p1[2];
    len = sqrt(dx * dx + dy * dy + dz * dz);
    tilt = acos(dz / len);
    azim = atan2(dy, dx);
    translate(p1)
        rotate([0, tilt, azim])
            cylinder(d = dia, h = len);
}

module climbing_mast_tower(mx, my, sx) {
    // Anchored corner mast baseplate reaching exact X=+/-7500 and Y=+/-2000 bounds at z=0.
    color("DarkSlateGray") {
        translate([mx - baseplate_size_mm / 2, my - baseplate_size_mm / 2, 0])
            cube([baseplate_size_mm, baseplate_size_mm, baseplate_thick_mm]);
        for (bx = [-1, 1]) {
            for (by = [-1, 1]) {
                translate([mx + bx * (baseplate_size_mm / 2 - 75), my + by * (baseplate_size_mm / 2 - 75), baseplate_thick_mm - 2])
                    cylinder(d = 46, h = 42);
            }
        }
        // Welded base stiffener gussets tying mast column to baseplate.
        translate([mx - mast_size_mm / 2 - 120, my - 24, baseplate_thick_mm - 2])
            cube([mast_size_mm + 240, 48, 280]);
        translate([mx - 24, my - mast_size_mm / 2 - 120, baseplate_thick_mm - 2])
            cube([48, mast_size_mm + 240, 280]);
    }

    // Main square V4 climbing mast tower column rising up to exact top cap at z = 5200 mm.
    color("SlateGray")
        translate([mx - mast_size_mm / 2, my - mast_size_mm / 2, baseplate_thick_mm - 4])
            cube([mast_size_mm, mast_size_mm, overall_height_mm - baseplate_thick_mm - 32]);

    // Top mast guide cap plate establishing exact overall_height_mm = 5200 mm independent of $fn.
    color("DarkSlateGray")
        translate([mx - mast_size_mm / 2 - 20, my - mast_size_mm / 2 - 20, overall_height_mm - 40])
            cube([mast_size_mm + 40, mast_size_mm + 40, 40]);

    // V4 climbing rack teeth strips along inner X face of mast column.
    rack_x = mx - sx * (mast_size_mm / 2 + 12);
    color("DimGray") {
        for (rz = [480 : 320 : portal_beam_bot_z - 200]) {
            translate([rack_x - 20, my - 55, rz])
                cube([40, 110, 80]);
        }
    }

    // Hydraulic jack-screw V4 climbing collar sleeve + twin climbing jack cylinders + mechanical pawl box.
    collar_z0 = 1650;
    color("DarkOrange")
        translate([mx - mast_size_mm / 2 - 65, my - mast_size_mm / 2 - 65, collar_z0])
            cube([mast_size_mm + 130, mast_size_mm + 130, climbing_collar_h_mm]);
    color("Silver") {
        for (jy = [-1, 1]) {
            translate([mx - sx * (mast_size_mm / 2 + 30), my + jy * (mast_size_mm / 2 + 30), collar_z0 - 180])
                cylinder(d = 68, h = climbing_collar_h_mm + 360);
        }
    }
    color("Crimson")
        translate([mx - sx * (mast_size_mm / 2 + 80) - 35, my - 70, collar_z0 + 180])
            cube([70, 140, 200]);
}

module climbing_mast_substructure() {
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            climbing_mast_tower(sx * mast_x_half_mm, sy * mast_y_half_mm, sx);
        }
        // Heavy West and East transverse end-portal cross-beams supporting both open-web trusses.
        mx = sx * mast_x_half_mm;
        color("SteelBlue")
            translate([mx - portal_beam_w_mm / 2, -(mast_y_half_mm + mast_size_mm / 2 - 8), portal_beam_bot_z])
                cube([portal_beam_w_mm, 2 * (mast_y_half_mm + mast_size_mm / 2 - 8), portal_beam_h_mm]);

        // Lower transverse climbing tie-brace linking North/South climbing collars.
        color("SteelBlue")
            translate([mx - 90, -(mast_y_half_mm - mast_size_mm / 2 + 20), 1840])
                cube([180, 2 * (mast_y_half_mm - mast_size_mm / 2 + 20), 180]);
    }
}

module single_triangular_truss(cy) {
    half_w = truss_width_mm / 2;
    x_start = -truss_length_mm / 2;
    bay_x0 = -(truss_bay_count * bay_len_mm) / 2;

    // Three continuous CHS 88.9x5.0 mm longitudinal steel chords (2 bottom, 1 top).
    color("SteelBlue") {
        for (sy = [-1, 1]) {
            translate([x_start, cy + sy * half_w, truss_bot_chord_z_mm])
                rotate([0, 90, 0])
                    cylinder(d = chord_od_mm, h = truss_length_mm);
        }
        translate([x_start, cy, truss_top_chord_z_mm])
            rotate([0, 90, 0])
                cylinder(d = chord_od_mm, h = truss_length_mm);
    }

    // Open-web tubular Warren diagonal lacing (gapped K-joint +/-45 mm stagger prevents node coincidences)
    // plus bottom horizontal cross-battens at every bay station.
    color("LightSteelBlue") {
        for (i = [0 : truss_bay_count - 1]) {
            x0 = bay_x0 + i * bay_len_mm;
            x1 = x0 + bay_len_mm;
            xm = (x0 + x1) / 2;
            for (sy = [-1, 1]) {
                by = cy + sy * half_w;
                tubular_strut([x0 + 45, by, truss_bot_chord_z_mm], [xm - 45, cy, truss_top_chord_z_mm], lacing_od_mm);
                tubular_strut([xm + 45, cy, truss_top_chord_z_mm], [x1 - 45, by, truss_bot_chord_z_mm], lacing_od_mm);
            }
            tubular_strut([x0, cy - half_w, truss_bot_chord_z_mm], [x0, cy + half_w, truss_bot_chord_z_mm], lacing_od_mm);
        }
        // Final East bottom cross-batten closing last bay.
        tubular_strut([bay_x0 + truss_bay_count * bay_len_mm, cy - half_w, truss_bot_chord_z_mm],
                      [bay_x0 + truss_bay_count * bay_len_mm, cy + half_w, truss_bot_chord_z_mm], lacing_od_mm);
    }

    // Modular 3.0 m bolted flange splice collars at 4 intermediate stations along each chord.
    color("DarkOrange") {
        for (si = [2, 4, 6, 8]) {
            sx_pos = bay_x0 + si * bay_len_mm;
            for (sy = [-1, 1]) {
                translate([sx_pos - 22, cy + sy * half_w, truss_bot_chord_z_mm])
                    rotate([0, 90, 0])
                        cylinder(d = chord_od_mm + 52, h = 44);
            }
            translate([sx_pos - 22, cy, truss_top_chord_z_mm])
                rotate([0, 90, 0])
                    cylinder(d = chord_od_mm + 52, h = 44);
        }
    }

    // End bearing saddles seating both bottom chords solidly onto the end-portal cross-beams.
    color("DarkSlateGray") {
        for (ex = [-1, 1]) {
            ex_pos = ex * mast_x_half_mm;
            translate([ex_pos - 140, cy - half_w - 60, portal_beam_top_z - 25])
                cube([280, truss_width_mm + 120, 120]);
            // End vertical shear tie connecting bottom saddle up to top chord.
            tubular_strut([ex_pos, cy - half_w, truss_bot_chord_z_mm], [ex_pos, cy, truss_top_chord_z_mm], 58);
            tubular_strut([ex_pos, cy + half_w, truss_bot_chord_z_mm], [ex_pos, cy, truss_top_chord_z_mm], 58);
        }
    }
}

module twin_truss_bridge() {
    for (sy = [-1, 1]) {
        single_triangular_truss(sy * truss_center_y_mm);
    }
    // Overhead lateral sway cross-ties joining twin truss top chords at quarter-points (clear of trolley slot).
    color("SlateGray") {
        for (tx = [-5800, -2900, 0, 2900, 5800]) {
            translate([tx - 40, -truss_center_y_mm, truss_top_chord_z_mm - 35])
                cube([80, 2 * truss_center_y_mm, 70]);
        }
    }
}

module rolling_trolley_and_setter_head() {
    inner_chord_y = truss_center_y_mm - truss_width_mm / 2;
    outer_chord_y = truss_center_y_mm + truss_width_mm / 2;
    bogie_z_bot = truss_bot_chord_z_mm - 260;

    // Twin rolling bogie side frames straddling both lower rails of each truss + 4 VFD rack-pinion gearmotors.
    for (sy = [-1, 1]) {
        by_in = sy * inner_chord_y;
        by_out = sy * outer_chord_y;
        // Inner V-guide rail runner box wrapping lower inner chord.
        color("DodgerBlue")
            translate([trolley_x - trolley_length_mm / 2, by_in - 95, bogie_z_bot])
                cube([trolley_length_mm, 190, 320]);
        // Outer stabilizer outrigger arm tying to outer bottom chord.
        color("DeepSkyBlue")
            translate([trolley_x - 360, (sy > 0) ? (by_in + 60) : (by_out - 90), bogie_z_bot + 40])
                cube([720, truss_width_mm + 30, 150]);
        color("DodgerBlue")
            translate([trolley_x - 420, by_out - 90, bogie_z_bot + 20])
                cube([840, 180, 290]);
        // Dual VFD electric rack-and-pinion travel gearmotors per side (4 total).
        for (mx = [-1, 1]) {
            color("DarkOrange")
                translate([trolley_x + mx * (trolley_length_mm / 2 - 340), by_in - sy * 155, bogie_z_bot + 100])
                    rotate([90, 0, 0])
                        cylinder(d = 210, h = 240, center = true);
        }
    }

    // Central cross-truss trolley carriage bridge spanning between the two inner bogie beams.
    color("Gold")
        translate([trolley_x - trolley_length_mm / 2 + 120, -inner_chord_y - 60, bogie_z_bot - 40])
            cube([trolley_length_mm - 240, 2 * inner_chord_y + 120, 290]);

    // 2.5 t dual-fall hoist winch drum + crimson fail-safe holding brake drum mounted atop trolley carriage.
    color("Silver")
        translate([trolley_x - 420, 0, bogie_z_bot + 360])
            rotate([90, 0, 0])
                cylinder(d = 380, h = 760, center = true);
    color("Crimson")
        translate([trolley_x - 420, 440, bogie_z_bot + 360])
            rotate([90, 0, 0])
                cylinder(d = 410, h = 150, center = true);

    // Dual laser-tracker 360-deg retroreflector prism masts atop trolley (strictly <= 5100 mm < 5200 mm).
    for (py = [-1, 1]) {
        color("ForestGreen") {
            translate([trolley_x + 520, py * 460, bogie_z_bot + 240])
                cylinder(d = 48, h = 720);
            translate([trolley_x + 520, py * 460, bogie_z_bot + 950])
                cylinder(d = 120, h = 130);
        }
    }

    // Upper fixed Z-servo guide turret barrel below trolley deck.
    turret_bot_z = 3420;
    turret_h = (bogie_z_bot + 360) - turret_bot_z;
    color("DarkSlateGray")
        translate([trolley_x - 320, -320, turret_bot_z])
            cube([640, 640, turret_h]);

    // Telescoping inner Z-servo square column connecting upper turret down to quick-change setter head.
    head_top_z = head_bottom_z + head_height_mm;
    col_top_z = turret_bot_z + 320;
    col_bot_z = head_top_z - 120;
    color("Goldenrod")
        translate([trolley_x - 210, -210, col_bot_z])
            cube([420, 420, col_top_z - col_bot_z]);

    // Quick-change robotic setter head (total height = head_height_mm = 1450 mm from head_bottom_z to head_top_z):
    // 1. Upper quick-changer receiver housing + gold ISO blind-mate lock collar.
    color("SlateGray")
        translate([trolley_x - 270, -270, head_top_z - 360])
            cube([540, 540, 360]);
    color("Gold")
        translate([trolley_x, 0, head_top_z - 520])
            cylinder(d = 460, h = 175);
    // 2. 6-axis F-T compliance ring & rotary yaw wrist housing.
    color("Silver")
        translate([trolley_x, 0, head_top_z - 760])
            cylinder(d = 380, h = 250);
    // 3. Heavy spreader cross-bar supporting Head 1/2 dual-jaw block/cassette gripper.
    spreader_top_z = head_top_z - 750;
    spreader_bot_z = head_bottom_z + 420;
    color("SteelBlue")
        translate([trolley_x - 620, -260, spreader_bot_z])
            cube([1240, 520, spreader_top_z - spreader_bot_z]);
    // 4. Twin vacuum + mechanical dry-stack block / cassette clamping jaws reaching exact head_bottom_z.
    for (jx = [-1, 1]) {
        color("DarkSlateGray")
            translate([trolley_x + jx * 460 - 95, -240, head_bottom_z])
                cube([190, 480, 435]);
        color("DarkOrange")
            translate([trolley_x + jx * 355 - 25, -210, head_bottom_z + 40])
                cube([50, 420, 320]);
    }
    // 5. AprilTag stereo vision camera pods mounted on setter spreader ends.
    color("ForestGreen") {
        for (jx = [-1, 1]) {
            translate([trolley_x + jx * 610 - 55, -100, spreader_bot_z + 40])
                cube([110, 200, 140]);
        }
    }
}

module controls_and_safety_perimeter() {
    // Grounded 384 V DC microgrid power & non-safety-rated PLC cabinet inside West-North bay edge.
    plc_x = -mast_x_half_mm + baseplate_size_mm / 2 + plc_cabinet_w_mm / 2 + 120;
    plc_y = mast_y_half_mm - 20;
    color("DarkSlateGray")
        translate([plc_x - plc_cabinet_w_mm / 2 + 40, plc_y - plc_cabinet_d_mm / 2 + 40, 0])
            cube([plc_cabinet_w_mm - 80, plc_cabinet_d_mm - 80, 260]);
    color("RoyalBlue")
        translate([plc_x - plc_cabinet_w_mm / 2, plc_y - plc_cabinet_d_mm / 2, 250])
            cube([plc_cabinet_w_mm, plc_cabinet_d_mm, plc_cabinet_h_mm]);

    // Four independent hardwired perimeter E-stop & light-curtain safety posts clear of baseplates.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            px = sx * (mast_x_half_mm - baseplate_size_mm / 2 - 220);
            py = sy * (overall_width_mm / 2 - 140);
            color("DimGray")
                translate([px - 90, py - 90, 0])
                    cube([180, 180, 40]);
            color("Crimson")
                translate([px - estop_post_size_mm / 2, py - estop_post_size_mm / 2, 35])
                    cube([estop_post_size_mm, estop_post_size_mm, estop_post_h_mm - 35]);
            color("Gold")
                translate([px, py, estop_post_h_mm - 5])
                    cylinder(d = 95, h = 75);
        }
    }
}

module acms_v2_m_set_concept() {
    climbing_mast_substructure();
    twin_truss_bridge();
    rolling_trolley_and_setter_head();
    controls_and_safety_perimeter();
}

acms_v2_m_set_concept();
