// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-FLEET-BOOTSTRAP CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT a land-use or yard permit release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 16000;      // Regional fleet dispatch & Stage 5 service yard X envelope (mm)
overall_width_mm = 12200;       // Pod dock lanes, charging canopy & roving M-SERVE van bays Y envelope (mm)
overall_height_mm = 3400;       // Base slab + solar canopy / gantry dispatch portal Z envelope (mm)

yard_slab_thick_mm = 250;       // Reinforced yard concrete apron thickness (mm)
iso20_length_mm = 6058;         // Standard 20-ft ISO delivery pod length (mm)
iso20_width_mm = 2438;          // Standard 20-ft ISO delivery pod width (mm)
iso20_height_mm = 2591;         // Standard 20-ft ISO delivery pod height (mm)

van_length_mm = 5200;           // Roving Stage 5 electric M-SERVE service van length (mm)
van_width_mm = 2100;            // Roving Stage 5 electric M-SERVE service van width (mm)
van_height_mm = 2250;           // Roving Stage 5 electric M-SERVE service van height (mm)

c5_refurb_w_mm = 2600;          // Cell C5 cartridge wash/re-seal/burn-in dock width (mm)
c5_refurb_l_mm = 4200;          // Cell C5 refurbishment dock length (mm)
c5_refurb_h_mm = 2900;          // Cell C5 refurbishment dock height (mm)

// Kinematic preview parameters (0.0 = home inside exact 16000x12200x3400 mm envelope).
pod_dock_frac = 0.0;            // ISO pod hauler dock slide stroke [0.0=docked, 1.0=900 mm advanced along lane]
van_dispatch_frac = 0.0;        // Stage 5 roving M-SERVE van bay pull-out [0.0=charging, 1.0=1100 mm deployed]
visual_detail = 18;             // Cylinder facet count ($fn)
