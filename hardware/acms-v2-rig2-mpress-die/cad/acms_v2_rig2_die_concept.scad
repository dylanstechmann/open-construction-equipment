// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG2-MPRESS-DIE CONCEPT ENVELOPE ONLY (320 x 320 x 480 mm Rig 2B Bench Die).
// Split 5-deg self-locking wedge-backed adjustable walls + 40 kN post-unload wall-release cylinders
// + removable Mode B 35% central tapered hollow-core mandrel (24.6 mm uniform web) & shear-key punch.
// NOT fabrication CAD, NOT structurally validated, NOT a press or containment rating.

include <parameters.scad>

$fn = visual_detail;

die_z0 = bolster_base_h_mm + spacer_h_mm;
die_z1 = die_z0 + die_body_h_mm;
punch_travel_mm = ram_stroke_frac * 45;
wedge_retract_z_mm = wedge_release_frac * 4.0;
wall_relief_y_mm = wedge_retract_z_mm * tan(5);

module bolster_base_and_ejector_spacers() {
    // Exact 320 x 320 mm grounded base plate resting cleanly at z = 0.
    color("DarkSlateGray")
        translate([-overall_length_mm / 2, -overall_width_mm / 2, 0])
            cube([overall_length_mm, overall_width_mm, bolster_base_h_mm]);

    // Twin lower bolster spacer rails providing lower pusher/ejector daylight beneath die body.
    color("SlateGray") {
        for (sx = [-1, 1]) {
            translate([sx * (overall_length_mm / 2 - 38) - 38, -overall_width_mm / 2 + 10, bolster_base_h_mm - 2])
                cube([76, overall_width_mm - 20, spacer_h_mm + 4]);
        }
    }

    // Central lower pusher pedestal + hardened pusher block seated cleanly inside bore bottom (top z = die_z0 + 24).
    color("Silver") {
        translate([-cavity_side_mm / 2 + 1, -cavity_side_mm / 2 + 1, bolster_base_h_mm - 2])
            cube([cavity_side_mm - 2, cavity_side_mm - 2, spacer_h_mm + 26]);
    }

    // Twin 40 kN (D50 bore @ 20 MPa) post-unload wedge-release hydraulic pull cylinders inside X/Y footprint.
    color("Crimson") {
        for (sy = [-1, 1]) {
            translate([0, sy * (cavity_side_mm / 2 + wear_plate_thick_mm + wedge_base_thick_mm / 2), bolster_base_h_mm - 2])
                cylinder(d = 54, h = spacer_h_mm + 8);
        }
    }
}

module containment_bolster_and_split_wedges() {
    // Fixed +/-X end cheek blocks uniting outer containment ring at exact 320 x 320 mm envelope.
    color("SteelBlue") {
        for (sx = [-1, 1]) {
            translate([sx * (cavity_side_mm / 2 + (overall_length_mm / 2 - cavity_side_mm / 2) / 2) - (overall_length_mm / 2 - cavity_side_mm / 2) / 2,
                       -overall_width_mm / 2, die_z0])
                cube([overall_length_mm / 2 - cavity_side_mm / 2, overall_width_mm, die_body_h_mm]);
        }
        // Fixed +/-Y outer reaction plates backing the 5-deg tapered steel wedges.
        for (sy = [-1, 1]) {
            translate([-overall_length_mm / 2,
                       sy * (overall_width_mm / 2 - outer_wall_thick_mm / 2) - outer_wall_thick_mm / 2,
                       die_z0])
                cube([overall_length_mm, outer_wall_thick_mm, die_body_h_mm]);
        }
    }

    // Four vertical corner M18 tie-bolts (matching interface-control.md) clamping outer cheeks.
    color("DimGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * (mount_hole_pitch_mm / 2), sy * (mount_hole_pitch_mm / 2), bolster_base_h_mm - 2])
                    cylinder(d = 18, h = spacer_h_mm + die_body_h_mm + 8);
            }
        }
    }

    // Paired true 5-deg self-locking steel wedges & mated movable wear walls inside +/-X cheeks (zero overlap).
    // Taper geometry: over h_w = 290 mm, delta_y = 290 * tan(5 deg) = 25.37 mm.
    h_w = die_body_h_mm - 10;
    dy_taper = h_w * tan(5);
    y_cav = cavity_side_mm / 2;
    y_out = overall_width_mm / 2 - outer_wall_thick_mm; // 128 mm (leaves 53 mm total for wear plate + wedge)
    y_seam_bot = y_cav + wear_plate_thick_mm - dy_taper / 2;
    y_seam_top = y_cav + wear_plate_thick_mm + dy_taper / 2;

    for (sy = [-1, 1]) {
        // 5-deg tapered wedge sliding downward by wedge_retract_z_mm along vertical outer bolster wall y_out.
        color("DarkOrange")
            translate([0, 0, die_z0 + 6 - wedge_retract_z_mm])
                rotate([0, 90, 0])
                    linear_extrude(height = cavity_side_mm - 0.4, center = true)
                        polygon(points = [
                            [0, sy * y_out],
                            [-h_w, sy * y_out],
                            [-h_w, sy * y_seam_top],
                            [0, sy * y_seam_bot]
                        ]);

        // Mated 5-deg movable hardened wear plate sliding outward by exact wall_relief_y_mm (zero interpenetration).
        color("LightSteelBlue")
            translate([0, sy * wall_relief_y_mm, die_z0 + 6])
                rotate([0, 90, 0])
                    linear_extrude(height = cavity_side_mm - 0.4, center = true)
                        polygon(points = [
                            [0, sy * y_cav],
                            [-h_w, sy * y_cav],
                            [-h_w, sy * y_seam_top],
                            [0, sy * y_seam_bot]
                        ]);
    }
}

module mode_b_hollow_core_pin_and_coupon() {
    // Representative 150 mm compacted mineral coupon inside cavity (z = die_z0 + 24 .. die_z0 + 174 = 114..264 mm).
    color("Tan") {
        difference() {
            translate([-cavity_side_mm / 2 + 1.5, -cavity_side_mm / 2 + 1.5, die_z0 + 24])
                cube([cavity_side_mm - 3, cavity_side_mm - 3, 150]);
            if (hollow_core_mode == 1) {
                translate([0, 0, die_z0 + 20])
                    cylinder(d1 = core_pin_dia_mm + 0.8, d2 = core_pin_dia_mm - 0.8, h = 160);
            }
        }
    }

    // Removable Mode B central hardened tapered hollow-core mandrel (D=100.1 mm, 35% void, 24.6 mm uniform web).
    if (hollow_core_mode == 1) {
        color("Gold")
            translate([0, 0, die_z0 + 10])
                cylinder(d1 = core_pin_dia_mm + 0.65, d2 = core_pin_dia_mm - 0.65, h = 180);
    }
}

module upper_punch_with_shear_key() {
    // Guided upper compaction punch: lower face rests at z = 309 mm (195 mm loose fill datum) at ram_stroke_frac = 0
    // and descends 45 mm to z = 264 mm (exact 150 mm compacted coupon top) at ram_stroke_frac = 1.0; top flush at 480 mm.
    punch_face_z = die_z0 + 24 + 195; // 309 mm loose-fill top datum
    translate([0, 0, -punch_travel_mm]) {
        color("Silver") {
            difference() {
                translate([-cavity_side_mm / 2 + 1, -cavity_side_mm / 2 + 1, punch_face_z])
                    cube([cavity_side_mm - 2, cavity_side_mm - 2, die_z1 + 22 - punch_face_z]);
                if (hollow_core_mode == 1) {
                    translate([0, 0, punch_face_z - 2])
                        cylinder(d = core_pin_dia_mm + 2, h = 60);
                }
            }
            // Twin perimeter trapezoidal interlocking shear-key ridges clear of central core-pin bore
            for (sy = [-1, 1]) {
                translate([-cavity_side_mm / 2 + 12, sy * 62 - 6, punch_face_z - shear_key_h_mm])
                    cube([cavity_side_mm - 24, 12, shear_key_h_mm + 2]);
            }
        }
        // Upper ram adapter flange & load-cell interface plate (top at exact z = 480.0 mm at home)
        color("DimGray") {
            translate([-110, -110, die_z1 + 20])
                cube([220, 220, upper_punch_h_mm - 20]);
        }
        // Central calibrated load-cell boss ring inside top flange
        color("Goldenrod")
            translate([0, 0, die_z1 + 16])
                cylinder(d = 120, h = upper_punch_h_mm - 16);
    }
}

module acms_v2_rig2_die_concept() {
    bolster_base_and_ejector_spacers();
    containment_bolster_and_split_wedges();
    mode_b_hollow_core_pin_and_coupon();
    upper_punch_with_shear_key();
}

acms_v2_rig2_die_concept();
