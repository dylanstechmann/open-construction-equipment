// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-MPG-01 CONCEPT ENVELOPE ONLY (Parametric Multi-Level x Multi-Bay Miniature Automated Parking Garage).
// NOT fabrication CAD, NOT structurally validated, NOT a lifting-device certification,
// and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>
include <subassemblies.scad>

// Inspection render mode override via OpenSCAD -D:
//   "full" (complete gantry), "drop_latch", "sheave_clevis", "baseplate", "hard_stop",
//   "guide_shoe", "foundation", "service_prop", "hpu_isolator", "hpu_shroud", "c_box_bracing",
//   "hpu_oil_cooler", "fire_cladding", "entry_ramp_bumper", "pv_canopy", "lfp_bess_ev",
//   "interlock_v2_sensors"
render_mode = "full";

$fn = visual_detail;

total_width = bay_count * bay_pitch;
effective_height = total_height + (level_count - 2) * tier_height;
column_clear_height = effective_height - overhead_beam_height;
lift_stroke_mm = tier_height - guide_rail_height;

module gantry_column(x, y, has_cylinder_pedestal = false) {
    if (show_subassembly_detail) {
        column_baseplate_anchor_assembly(x, y, has_cylinder_pedestal);
    } else {
        color("SlateGray") {
            // Widen baseplate on cylinder-bearing columns (+130 mm in +X) so the 2:1 hydraulic cylinder
            // barrel sits 100% supported on the 25 mm anchor plate with zero overhang.
            plate_w = has_cylinder_pedestal ? (baseplate_size + 130) : baseplate_size;
            translate([x - baseplate_size / 2, y - baseplate_size / 2, 0])
                cube([plate_w, baseplate_size, baseplate_thick]);
        }
    }
    color("SlateGray") {
        translate([x - column_size / 2, y - column_size / 2, baseplate_thick])
            cube([column_size, column_size, column_clear_height - baseplate_thick]);
    }
    if (show_subassembly_detail && show_fire_cladding) {
        fire_cladding_column_assembly(x, y, column_size, column_clear_height - baseplate_thick, baseplate_thick);
    }
}

module drop_latch_set(bay_center_x, z_tier) {
    // Four-corner mechanical anti-drop latch pawls mounted flush on the inner column faces of each
    // elevated stall, clear of the pallet travel envelope (pallet edge at +-1100 mm; column face at +-1210 mm).
    for (sx = [-1, 1]) {
        lx = bay_center_x + sx * 1155;
        for (cy = [-column_y_half, column_y_half]) {
            if (show_subassembly_detail) {
                drop_latch_pawl_assembly(lx, cy, z_tier, -sx);
            } else {
                color("Crimson")
                    translate([lx - (latch_block_w - 10) / 2, cy - latch_block_d / 2, z_tier - latch_block_h / 2])
                        cube([latch_block_w - 10, latch_block_d, latch_block_h]);
            }
        }
    }
}

module gantry_frame() {
    y_positions = [-column_y_half, column_y_half];
    tie_clear_len = 2 * column_y_half - column_size;
    for (i = [0 : bay_count]) {
        cx = -total_width / 2 + i * bay_pitch;
        has_cyl = (i < bay_count);
        for (cy = y_positions) {
            gantry_column(cx, cy, has_cyl);
        }
        // Front-to-rear tie beam spanning cleanly between inner header faces (zero overlap/Z-fighting).
        color("SteelBlue")
            translate([cx - column_size / 2, -tie_clear_len / 2, column_clear_height])
                cube([column_size, tie_clear_len, overhead_beam_height]);
    }
    // Longitudinal overhead header beams seated cleanly atop column tops (z = column_clear_height..effective_height).
    color("SteelBlue") {
        for (cy = y_positions) {
            translate([-total_width / 2 - column_size / 2, cy - column_size / 2, column_clear_height])
                cube([total_width + column_size, column_size, overhead_beam_height]);
        }
        // Rear-plane horizontal sway girders stiffening lateral portal frame between each column bay.
        sway_z = column_clear_height - 640;
        for (b = [0 : bay_count - 1]) {
            x_left = -total_width / 2 + b * bay_pitch + column_size / 2;
            translate([x_left, column_y_half - 60, sway_z])
                cube([bay_pitch - column_size, 120, 120]);
        }
    }
    if (show_diagonal_bracing) {
        sway_z = column_clear_height - 640;
        for (b = [0 : bay_count - 1]) {
            x_left = -total_width / 2 + b * bay_pitch + column_size / 2;
            x_right = -total_width / 2 + (b + 1) * bay_pitch - column_size / 2;
            rear_diagonal_bracing_bay(x_left, x_right, column_y_half, baseplate_thick + 80, sway_z);
        }
    }
    if (show_c_box_bracing) {
        y_front_in = -column_y_half + column_size / 2;
        y_rear_in = column_y_half - column_size / 2;
        z_roof = column_clear_height + overhead_beam_height * 0.5;
        for (b = [0 : bay_count - 1]) {
            x_left = -total_width / 2 + b * bay_pitch + column_size / 2;
            x_right = -total_width / 2 + (b + 1) * bay_pitch - column_size / 2;
            roof_diaphragm_bracing_bay(x_left, x_right, y_front_in, y_rear_in, z_roof);
        }
        for (cx_outer = [-total_width / 2, total_width / 2]) {
            side_wall_diagonal_bracing_bay(cx_outer, y_front_in, y_rear_in, baseplate_thick + 80, column_clear_height - 40);
        }
    }
}

module floor_shuttle_tracks() {
    // UHMWPE polymer wear rails (height = 60 mm) and recessed roller-chain channel (height = 55 mm)
    // leaving 5 mm clearance under sliding ground pallets.
    track_len = total_width - column_size - 20;
    for (ry = [-1900, 1900]) {
        color("DarkOrange")
            translate([-track_len / 2, ry - guide_rail_width / 2, 0])
                cube([track_len, guide_rail_width, guide_rail_height]);
    }
    color("DimGray")
        translate([-track_len / 2, -chain_housing_width / 2, 0])
            cube([track_len, chain_housing_width, chain_housing_height]);
    if (show_subassembly_detail) {
        shuttle_hard_stop_and_curtain_assembly(track_len, total_width, -column_y_half);
    }
}

module hydraulic_lift_pair(bay_center_x, lift_z) {
    // Paired 2:1 chain-over-sheave reeved vertical hydraulic cylinders seated atop the widened
    // column baseplate (z = baseplate_thick) in the front/rear column planes (y = +-column_y_half),
    // with rod-top 2:1 clevis sheave housings and vertical BL634 leaf-chain runs.
    cyl_x = bay_center_x - 1120;
    rod_ext = max(120, (lift_z - guide_rail_height) * 0.5);
    sheave_z = baseplate_thick + cylinder_barrel_h + rod_ext;
    for (cy = [-column_y_half, column_y_half]) {
        color("Goldenrod")
            translate([cyl_x, cy, baseplate_thick])
                cylinder(d = cylinder_outer_d, h = cylinder_barrel_h);
        color("Silver")
            translate([cyl_x, cy, baseplate_thick + cylinder_barrel_h])
                cylinder(d = cylinder_rod_d, h = rod_ext);
        // 2:1 clevis sheave housing mounted atop the piston rod.
        if (show_subassembly_detail) {
            reeving_sheave_clevis_assembly(cyl_x, cy, sheave_z);
        } else {
            color("DarkSlateGray")
                translate([cyl_x - 75, cy - 60, sheave_z])
                    cube([150, 120, 160]);
        }
        // Vertical lift-chain span linking cylinder dead-end, sheave crown, and pallet suspension point.
        color("DimGray")
            translate([cyl_x + 40, cy - 22, lift_z])
                cube([36, 44, max(80, column_clear_height - lift_z)]);
    }
}

module hydraulic_power_unit() {
    // Grounded 10 kW conceptual electro-hydraulic power pack seated on elastomeric vibration
    // isolators (AN-MPG-011A) inside optional 50 mm baffled acoustic shroud (AN-MPG-012A),
    // plus hardwired safety cabinet beside Bay 0.
    x0 = -total_width / 2 - hpu_width - hpu_gap_mm;
    z_hpu = show_subassembly_detail ? hpu_isolator_height_mm : 0;
    shroud_active = show_subassembly_detail && show_hpu_acoustic_shroud;
    inner_inset = shroud_active ? (hpu_shroud_wall_mm + 10) : 0;
    pack_w = hpu_width - 2 * inner_inset;
    pack_d = hpu_depth - 2 * inner_inset;
    if (show_subassembly_detail) {
        hpu_isolator_pad_assembly(x0 + hpu_width * 0.5, -1600, hpu_width, hpu_depth);
    }
    color("ForestGreen")
        translate([x0 + inner_inset, -1600 - pack_d / 2, z_hpu])
            cube([pack_w, pack_d, hpu_height]);
    color("Black")
        translate([x0 + hpu_width * 0.5, -1600, z_hpu + hpu_height])
            cylinder(d = 320, h = 360);
    if (shroud_active) {
        hpu_acoustic_shroud_assembly(x0 + hpu_width * 0.5, -1600, hpu_width, hpu_depth, hpu_shroud_height_mm, z_hpu);
        if (show_hpu_oil_cooler) {
            hpu_oil_cooler_assembly(x0 + hpu_width * 0.5, -1600, z_hpu + hpu_shroud_height_mm + 18);
        }
    }
    color("Crimson")
        translate([x0 + 120, 1550 - 340, 0])
            cube([480, 680, 1200]);
    if (show_subassembly_detail && show_lfp_bess_cabinet) {
        // Shared OCE-CTL-01 96 V / 30 kWh LFP BESS enclosure seated cleanly on utility pad between HPU & E-stop cabinet.
        lfp_bess_and_ev_dock_assembly(x0 + hpu_width * 0.5, 50, 0, false);
    }
}

module vehicle_pallet(cx, z_level, show_car = true, elevated = false) {
    color("LightSteelBlue") {
        translate([cx - pallet_width / 2, -pallet_length / 2, z_level])
            cube([pallet_width, pallet_length, pallet_thick]);
        // Left and right wheel-tray side curbs.
        translate([cx - pallet_width / 2, -pallet_length / 2, z_level + pallet_thick])
            cube([wheel_guard_thick, pallet_length, wheel_guard_height]);
        translate([cx + pallet_width / 2 - wheel_guard_thick, -pallet_length / 2, z_level + pallet_thick])
            cube([wheel_guard_thick, pallet_length, wheel_guard_height]);
        if (elevated) {
            // Front/rear suspension ear brackets tying the elevated deck to the lift-chain lines.
            for (sy = [-1, 1]) {
                y0 = (sy < 0) ? -column_y_half : pallet_length / 2;
                translate([cx - pallet_width / 2, y0, z_level])
                    cube([120, column_y_half - pallet_length / 2, pallet_thick]);
            }
        }
    }
    if (show_subassembly_detail) {
        wheel_chock_stop_assembly(cx, z_level);
        if (elevated) {
            for (sx = [-1, 1]) {
                guide_shoe_carriage_assembly(cx + sx * (pallet_width / 2 + 20), 0, z_level, sx);
                slotted_guide_rail_bracket_assembly(cx + sx * (bay_pitch / 2 - column_size / 2), 0, z_level + 180, -sx);
            }
        }
    }
    if (show_car && show_reference_vehicles) {
        // Simplified grounded 2-box passenger vehicle clearance envelope (visual reference only).
        color([0.22, 0.48, 0.72, 0.45]) {
            translate([cx - 890, -2150, z_level + pallet_thick])
                cube([1780, 4300, 720]);
            translate([cx - 750, -1100, z_level + pallet_thick + 720])
                cube([1500, 2200, 560]);
        }
    }
}

module mpg01_concept() {
    gantry_frame();
    floor_shuttle_tracks();
    hydraulic_power_unit();

    // Elevated lifting pallets across levels [1 .. level_count - 1] and bays [0 .. bay_count - 1].
    // Level 1 Bay 1 (center bay) is the preview descending pallet once Ground Bay 1 shifts left into Bay 0.
    for (lvl = [1 : level_count - 1]) {
        z_tier = guide_rail_height + lvl * lift_stroke_mm;
        for (b = [0 : bay_count - 1]) {
            cx = -total_width / 2 + (b + 0.5) * bay_pitch;
            z_upper = (lvl == 1 && b == 1)
                ? (z_tier * (1.0 - lift_elevation_frac) + guide_rail_height * lift_elevation_frac)
                : z_tier;
            if (lvl == 1) {
                hydraulic_lift_pair(cx, z_upper);
            }
            drop_latch_set(cx, z_tier);
            vehicle_pallet(cx, z_upper, true, true);
        }
    }

    // Ground-level sliding pallets (bays 1 .. bay_count - 1; bay 0 is the open vertical transfer lane).
    // Ground Bay 1 (b == 1) slides left by bay_pitch into empty Bay 0 before Upper Bay 1 descends.
    for (b = [1 : bay_count - 1]) {
        shift_x = (b == 1) ? (-shuttle_shift_frac * bay_pitch) : 0;
        cx = -total_width / 2 + (b + 0.5) * bay_pitch + shift_x;
        vehicle_pallet(cx, guide_rail_height, true, false);
    }

    // Optional paired telescoping HSS 80/60 maintenance service props under Bay 1 upper pallet (AN-MPG-010A).
    if (show_service_props) {
        bay1_cx = -total_width / 2 + 1.5 * bay_pitch;
        for (sy = [-1, 1]) {
            service_prop_assembly(bay1_cx, sy * 1650, tier_height - 12);
        }
    }

    // Bolted rear elastomer structural bumpers & optional 1,500 mm (12%) approach ramps (AN-MPG-016A).
    if (show_subassembly_detail && (show_rear_bumpers || show_entry_ramps)) {
        for (b = [0 : bay_count - 1]) {
            cx = -total_width / 2 + (b + 0.5) * bay_pitch;
            entry_ramp_and_rear_bumper_assembly(
                cx,
                -pallet_length / 2,
                column_y_half - column_size / 2,
                bay_pitch - column_size,
                show_entry_ramps,
                show_rear_bumpers
            );
        }
    }

    // Optional 46.8 m^2 (7.20 kWp) rooftop solar PV canopy atop C-box overhead headers (AN-MPG-017A).
    if (show_subassembly_detail && show_pv_canopy) {
        rooftop_pv_canopy_assembly(total_width, frame_depth, effective_height);
    }

    // Interlock v2 dual-channel 1oo2 sensor kit (AN-MPG-018A): relay atop interlock cabinet,
    // hydraulic cylinder-base draw-wire skew transducers, rear-bumper impact switches, and fan tach.
    if (show_subassembly_detail && show_interlock_v2_sensors) {
        iv2_x0 = -total_width / 2 - hpu_width - hpu_gap_mm;
        iv2_z_hpu = hpu_isolator_height_mm;
        iv2_dw_y = column_y_half + baseplate_size / 2 - iv2_drawwire_housing / 2;
        iv2_drawwire_pts = [
            for (b = [0 : bay_count - 1])
                for (sy = [-1, 1])
                    [(-total_width / 2 + (b + 0.5) * bay_pitch) - 1120 + 60, sy * iv2_dw_y, baseplate_thick]
        ];
        iv2_bumper_pts = show_rear_bumpers
            ? [
                for (b = [0 : bay_count - 1])
                    [
                        -total_width / 2 + (b + 0.5) * bay_pitch,
                        column_y_half - column_size / 2 + iv2_bumper_switch_d / 2,
                        420 + rear_bumper_height_mm / 2
                    ]
              ]
            : [];
        iv2_tach_c = (show_hpu_acoustic_shroud && show_hpu_oil_cooler)
            ? [
                iv2_x0 + hpu_width * 0.5 + hpu_cooler_fan_d * 0.5 + iv2_tach_d * 0.5 + 5,
                -1600,
                iv2_z_hpu + hpu_shroud_height_mm + 18 + (hpu_cooler_h - 60)
              ]
            : undef;
        interlock_v2_sensor_kit_assembly(
            relay_c = [iv2_x0 + 360, 1550, 1200],
            drawwire_pts = iv2_drawwire_pts,
            bumper_switch_pts = iv2_bumper_pts,
            tach_c = iv2_tach_c
        );
    }
}

if (render_mode == "drop_latch") {
    drop_latch_pawl_assembly(0, 0, 0, 1);
} else if (render_mode == "sheave_clevis") {
    reeving_sheave_clevis_assembly(0, 0, 0);
} else if (render_mode == "baseplate") {
    column_baseplate_anchor_assembly(0, 0, true);
} else if (render_mode == "hard_stop") {
    floor_shuttle_tracks();
} else if (render_mode == "guide_shoe") {
    guide_shoe_carriage_assembly(0, 0, 0, 1);
    slotted_guide_rail_bracket_assembly(220, 0, 0, -1);
} else if (render_mode == "foundation") {
    foundation_anchor_cone_assembly(0, 0, true);
} else if (render_mode == "service_prop") {
    for (sy = [-1, 1]) {
        service_prop_assembly(0, sy * 1200, lift_stroke_mm);
    }
    // Translucent overhead pallet longitudinal stringer stub for saddle reference
    color([0.65, 0.75, 0.88, 0.45])
        translate([-180, -1600, lift_stroke_mm + 12])
            cube([360, 3200, pallet_thick]);
} else if (render_mode == "hpu_isolator") {
    hpu_isolator_pad_assembly(0, 0, hpu_width, hpu_depth);
    color([0.13, 0.55, 0.13, 0.45])
        translate([-hpu_width / 2, -hpu_depth / 2, hpu_isolator_height_mm])
            cube([hpu_width, hpu_depth, hpu_height]);
} else if (render_mode == "hpu_shroud") {
    hpu_isolator_pad_assembly(0, 0, hpu_width, hpu_depth);
    inner_w = hpu_width - 2 * (hpu_shroud_wall_mm + 10);
    inner_d = hpu_depth - 2 * (hpu_shroud_wall_mm + 10);
    color("ForestGreen")
        translate([-inner_w / 2, -inner_d / 2, hpu_isolator_height_mm])
            cube([inner_w, inner_d, hpu_height]);
    color("Black")
        translate([0, 0, hpu_isolator_height_mm + hpu_height])
            cylinder(d = 320, h = 360);
    hpu_acoustic_shroud_assembly(0, 0, hpu_width, hpu_depth, hpu_shroud_height_mm, hpu_isolator_height_mm);
} else if (render_mode == "c_box_bracing") {
    gantry_frame();
} else if (render_mode == "hpu_oil_cooler") {
    hpu_isolator_pad_assembly(0, 0, hpu_width, hpu_depth);
    hpu_acoustic_shroud_assembly(0, 0, hpu_width, hpu_depth, hpu_shroud_height_mm, hpu_isolator_height_mm);
    hpu_oil_cooler_assembly(0, 0, hpu_isolator_height_mm + hpu_shroud_height_mm + 18);
} else if (render_mode == "fire_cladding") {
    column_baseplate_anchor_assembly(0, 0, false);
    color("SlateGray")
        translate([-column_size / 2, -column_size / 2, baseplate_thick])
            cube([column_size, column_size, 1800]);
    fire_cladding_column_assembly(0, 0, column_size, 1500, baseplate_thick);
} else if (render_mode == "entry_ramp_bumper") {
    entry_ramp_and_rear_bumper_assembly(0, -pallet_length / 2, column_y_half - column_size / 2, bay_pitch - column_size, true, true);
} else if (render_mode == "pv_canopy") {
    rooftop_pv_canopy_assembly(total_width, frame_depth, 0);
} else if (render_mode == "lfp_bess_ev") {
    lfp_bess_and_ev_dock_assembly(0, 0, 0, true);
} else if (render_mode == "interlock_v2_sensors") {
    interlock_v2_sensor_kit_assembly(
        relay_c = [0, 0, 0],
        drawwire_pts = [[-320, -180, 0], [-320, 180, 0]],
        bumper_switch_pts = [[320, 0, iv2_bumper_switch_h / 2]],
        tach_c = [320, 200, 0]
    );
} else {
    mpg01_concept();
}
