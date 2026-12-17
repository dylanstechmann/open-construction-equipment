// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-FLEET-BOOTSTRAP CONCEPT ENVELOPE ONLY (16000 x 12200 x 3400 mm Fleet & Stage 5 Dispatch Yard).
// Exact envelope: 16000 mm X x 12200 mm Y x 3400 mm Z at pod_dock_frac=0.0, van_dispatch_frac=0.0.
// Represents the regional 5.0 MWp hub dispatch apron: 20 t weigh-bridge pod loading bay with 20-ft ISO
// delivery pods, daughter-hub kit staging gantry reaching z=3400 mm exact, 3x Stage 5 roving electric
// M-SERVE van charging & cartridge-swap bays (sized for 1,000 occupied mansions), and Cell C5 refurb dock.
// NOT fabrication CAD, NOT structurally validated, NOT a site or civil engineering release.

include <parameters.scad>

$fn = visual_detail;

x_min = -overall_length_mm / 2;   // -8000 mm
x_max = overall_length_mm / 2;    // +8000 mm
y_min = -overall_width_mm / 2;    // -6100 mm
y_max = overall_width_mm / 2;     // +6100 mm

pod_dx = pod_dock_frac * 900;
van_dx = van_dispatch_frac * 1100;

module yard_apron_and_c5_refurb_dock() {
    // Exact 16000 x 12200 x 250 mm yard concrete apron (z = 0..250)
    color("SlateGray")
        translate([x_min, y_min, 0])
            cube([overall_length_mm, overall_width_mm, yard_slab_thick_mm]);

    // Embedded 20 t weigh-scale bridge pad on north pod lane (z = 240..330)
    color("DimGray")
        translate([-7200, 1200, yard_slab_thick_mm - 10])
            cube([7400, 3200, 90]);

    // West-side Cell C5 automated cartridge refurbishment & burn-in dock (x = -7600..-3400, y = -5600..-3000)
    color("SteelBlue")
        translate([-7600, -5600, yard_slab_thick_mm - 10])
            cube([c5_refurb_l_mm, c5_refurb_w_mm, c5_refurb_h_mm + 10]);

    // Thermal sand & LFP peak charge kiosk behind C5 dock (x = -7600..-3400, y = -2600..-1100)
    color("DarkOrange")
        translate([-7600, -2600, yard_slab_thick_mm - 10])
            cube([4200, 1500, 2100]);

    // Structural pod-weigh & solar-canopy portal gantry spanning north lane (exact z = 3400 mm!)
    // X = +1200..+1550 (leaving >= 1200 mm clear of docked & advanced ISO pod max X = -242!)
    color("DarkSlateBlue") {
        // North & South portal columns anchored into apron (z = 240..3400 exact)
        translate([1200, 5200, yard_slab_thick_mm - 10])
            cube([350, 350, overall_height_mm - yard_slab_thick_mm + 10]);
        translate([1200, 450, yard_slab_thick_mm - 10])
            cube([350, 350, overall_height_mm - yard_slab_thick_mm + 10]);
        // Overhead dispatch & weigh-gate beam reaching exact overall_height_mm = 3400 mm
        translate([1200, 450, overall_height_mm - 320])
            cube([350, 5100, 320]);
    }
}

module iso_pod_and_hauler_lane() {
    // 20-ft ISO delivery pod on low-deck electric pod hauler (north lane y = 1581..4019, x = -7200..-1142 + pod_dx)
    // Max X at pod_dock_frac=1.0 is -1142 + 900 = -242 mm (1442 mm clear of portal gantry at x=+1200!)
    color("DarkSlateGray")
        translate([-7200 + pod_dx, 1650, yard_slab_thick_mm - 10])
            cube([iso20_length_mm, 2300, 340]);

    color("Goldenrod")
        translate([-7200 + pod_dx, 1581, yard_slab_thick_mm + 310])
            cube([iso20_length_mm, iso20_width_mm, iso20_height_mm]);
}

module stage5_roving_mserve_van_bays() {
    // 3x Stage 5 roving electric M-SERVE maintenance vans (sized for 1,000 occupied mansions):
    // Van 1 (South-West bay, x=-1200..+4000 + van_dx, y=-5600..-3500)
    // Van 2 (Mid-South bay, x=-1200..+4000 + van_dx, y=-3000..-900)
    // Van 3 (East fast-charge bay beyond weigh portal: x=+2200..+7400, y=+1800..+3900)
    // All stay inside [-8000,+8000] x [-6100,+6100] and clear of C5 dock, pedestals & portal across [0,1].
    color("Teal") {
        // Van 1 (mobile with van_dx)
        translate([-1200 + van_dx, -5600, yard_slab_thick_mm - 10])
            cube([van_length_mm, van_width_mm, van_height_mm + 10]);
        // Van 2 (mobile with van_dx)
        translate([-1200 + van_dx, -3000, yard_slab_thick_mm - 10])
            cube([van_length_mm, van_width_mm, van_height_mm + 10]);
    }
    // Van 3 (parked at east fast-charge bay beyond weigh portal: x = +2200..+7400, y = +1800..+3900)
    color("ForestGreen")
        translate([2200, 1800, yard_slab_thick_mm - 10])
            cube([van_length_mm, van_width_mm, van_height_mm + 10]);

    // Charging pedestals behind vans 1 & 2 (x = -1900..-1400, clear of van x_min = -1200!)
    color("Crimson") {
        translate([-1900, -4750, yard_slab_thick_mm - 10])
            cube([420, 420, 1500]);
        translate([-1900, -2150, yard_slab_thick_mm - 10])
            cube([420, 420, 1500]);
    }
}

module acms_v2_fleet_bootstrap_assembly() {
    union() {
        yard_apron_and_c5_refurb_dock();
        iso_pod_and_hauler_lane();
        stage5_roving_mserve_van_bays();
    }
}

acms_v2_fleet_bootstrap_assembly();
