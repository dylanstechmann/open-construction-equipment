// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-FEEDSTOCK-CELLS CONCEPT ENVELOPE ONLY (12190 x 12200 x 3200 mm 5-Cell Solar Micro-Factory Yard).
// Five standardized ISO 40-ft bays (12190 x 2440 mm pitch, each integrating a 9270 mm insulated process cell shell +
// 2520 mm East Stage-2 bulk pod dock) with overhead pod-transfer gantry rail (bridge z = 3042..3192 mm clearing
// C1/C3 recessed roof cyclone/scrubber hatches z = 2880..2990 mm by >= 52 mm across the full kinematic sweep).
// NOT fabrication CAD, NOT structurally validated, NOT an industrial kiln/furnace safety release.

include <parameters.scad>

$fn = visual_detail;

half_x = overall_length_mm / 2;    // 6095 mm
half_y = overall_width_mm / 2;     // 6100 mm
cell_len = overall_length_mm - pod_zone_len_mm - 120;  // 9270 mm process shell + East Stage-2 pod dock inside 12190 mm bay
bridge_x = -4600 + pod_transfer_frac * 9000;
hatch_slide = kiln_door_frac * 600;

module yard_pad_and_gantry() {
    // Reinforced concrete hub yard slab (exact 12190 x 12200 mm footprint, z = 0..150 mm)
    color("SlateGray")
        translate([-half_x, -half_y, 0])
            cube([overall_length_mm, overall_width_mm, slab_thick_mm]);

    // Perimeter gantry stanchions & top rails defining exact 12190 x 12200 x 3200 mm envelope
    col_w = 120;
    rail_z = overall_height_mm - gantry_rail_h_mm;  // 3030 mm
    color("DarkSlateGray") {
        for (sx = [-1, 1]) {
            px = sx < 0 ? -half_x : (half_x - col_w);
            for (sy = [-1, 1]) {
                py = sy < 0 ? -half_y : (half_y - col_w);
                translate([px, py, slab_thick_mm - 10])
                    cube([col_w, col_w, overall_height_mm - slab_thick_mm + 10]);
            }
        }
        // Longitudinal X overhead gantry rails along North & South yard edges (inset 6 mm cleanly)
        for (sy = [-1, 1]) {
            py = sy < 0 ? (-half_y + 8) : (half_y - col_w + 8);
            translate([-half_x + 8, py, rail_z + 4])
                cube([overall_length_mm - 16, col_w - 16, gantry_rail_h_mm - 8]);
        }
        // Travelling overhead pod-transfer cross bridge at bridge_x (z = 3042..3192 mm, >= 52 mm clear over all hatches!)
        translate([bridge_x - 160, -half_y + 16, rail_z + 12])
            cube([320, overall_width_mm - 32, gantry_rail_h_mm - 20]);
    }
}

module five_iso_process_cells() {
    cell_colors = ["SandyBrown", "FireBrick", "SteelBlue", "MediumSeaGreen", "SlateBlue"];
    roof_z = slab_thick_mm - 10 + cell_height_mm;  // 2890 mm exact
    for (i = [0 : cell_count - 1]) {
        yc = -half_y + (i + 0.5) * cell_pitch_y_mm;
        // Main insulated ISO process cell shell (overlapping 10 mm into yard slab, z = 140..2890 mm)
        color(cell_colors[i])
            translate([-half_x + 140, yc - cell_body_w_mm / 2, slab_thick_mm - 10])
                cube([cell_len, cell_body_w_mm, cell_height_mm]);
        // Stage 2 bulk storage pod / finished cartridge cassette dock at East end of each 12190 mm bay
        color("LightSteelBlue")
            translate([-half_x + 140 + cell_len + 120, yc - cell_body_w_mm / 2 + 120, slab_thick_mm - 10])
                cube([pod_zone_len_mm - 280, cell_body_w_mm - 240, 2400]);
        // Recessed top cyclone/exhaust scrubber flange on C1 & C3 (z = 2880..2990 mm -> 52 mm vertical clearance below bridge!)
        if (i == 0 || i == 2) {
            color("Goldenrod")
                translate([-half_x + 1800 + hatch_slide, yc - 400, roof_z - 10])
                    cube([900, 800, scrubber_h_mm]);
        }
    }
}

module acms_v2_feedstock_cells_assembly() {
    yard_pad_and_gantry();
    five_iso_process_cells();
}

acms_v2_feedstock_cells_assembly();
