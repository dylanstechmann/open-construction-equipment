# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib bunker/mining equipment roster, material price lists, maintenance/TCO & spoil saleability.

All prices, rental rates, commodity realizations, and wear reserves are explicit
USD_SYNTHETIC_UNQUOTED assumptions (referencing public USGS Mineral Commodity Summaries
2025/2026 national average benchmarks where noted), never supplier quotes, appraisals,
mining permits, or procurement/construction authority.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any

from .bunker_multiscale import (
    OCE_EXC_01_MAX_DEPTH_M,
    OCE_EXC_DEEP_01_MAX_DEPTH_M,
    OCE_EXC_DEEP_01_USABLE_KWH,
    SCALE_IDS,
)
from .config import ConfigError
from .equipment_catalog import (
    CATALOG_DATABASE_REL,
    build_equipment_catalog_report,
    load_equipment_database,
)
from .resources import default_data_root

STRATA_IDS: tuple[str, ...] = (
    "STRATA_GLACIAL_ALLUVIAL",
    "STRATA_LIMESTONE_BENCH",
    "STRATA_GRANITE_BASALT",
    "STRATA_MIDWEST_CLAY_LOAM",
    "STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION",
    "STRATA_MINERALIZED_BELT_HONEST",
)
HAUL_DISTANCES_KM: tuple[float, ...] = (0.0, 10.0, 20.0, 35.0, 50.0, 75.0, 100.0)


def _r(val: float, digits: int = 4) -> float:
    return round(float(val), digits) + 0.0


# ---------------------------------------------------------------------------
# 1. Machine-readable Civil, Bunker & Mining Material Price Register (Low/Mid/High)
# ---------------------------------------------------------------------------
MATERIAL_PRICE_REGISTER: tuple[dict[str, Any], ...] = (
    {
        "materialCode": "MAT-CONC-35MPA",
        "category": "ConcreteAndBinders",
        "name": "Ready-mix 35 MPa (5,000 psi) structural concrete delivered (incl. slump/pumpable mix)",
        "unit": "m3",
        "low_USD": 185.0,
        "mid_USD": 235.0,
        "high_USD": 310.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; USGS MCS 2025/2026 cement ~$155-165/t benchmark + regional batch/delivery",
    },
    {
        "materialCode": "MAT-LC3-BINDER",
        "category": "ConcreteAndBinders",
        "name": "LC3 calcined-clay / lime-pozzolan low-carbon structural binder (bulk bag/silo)",
        "unit": "t",
        "low_USD": 125.0,
        "mid_USD": 165.0,
        "high_USD": 220.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; commercial blended cement / pozzolan proxy",
    },
    {
        "materialCode": "MAT-ADMIX-CRYST",
        "category": "ConcreteAndBinders",
        "name": "Integral crystalline waterproofing & high-range superplasticizer admixture dose",
        "unit": "m3_concrete",
        "low_USD": 24.0,
        "mid_USD": 38.0,
        "high_USD": 56.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; below-grade watertight concrete additive proxy",
    },
    {
        "materialCode": "MAT-REBAR-G60",
        "category": "SteelAndReinforcement",
        "name": "ASTM A615 Grade 60 deformed reinforcing bar (cut & bent)",
        "unit": "t",
        "low_USD": 1150.0,
        "mid_USD": 1480.0,
        "high_USD": 1920.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; domestic EAF rebar mill + fabrication proxy",
    },
    {
        "materialCode": "MAT-PT-STRAND-1860",
        "category": "SteelAndReinforcement",
        "name": "Recycled EAF 1,860 MPa unbonded 15.2 mm PT steel strand + wedges & anchor plates",
        "unit": "t",
        "low_USD": 2100.0,
        "mid_USD": 2750.0,
        "high_USD": 3500.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; post-tensioning strand & anchorage kit proxy",
    },
    {
        "materialCode": "MAT-STEEL-STRUCT",
        "category": "SteelAndReinforcement",
        "name": "Structural HSS / wide-flange steel frames, embed plates & spine channels",
        "unit": "t",
        "low_USD": 2400.0,
        "mid_USD": 3150.0,
        "high_USD": 4200.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; fabricated structural steel proxy",
    },
    {
        "materialCode": "MAT-HELICAL-ANCHOR",
        "category": "SteelAndReinforcement",
        "name": "Multi-helix galvanized steel uplift tie-down anchor (125 kN allow, 5 m shaft + brackets)",
        "unit": "each",
        "low_USD": 320.0,
        "mid_USD": 480.0,
        "high_USD": 720.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; commercial helical tie-down material supply proxy",
    },
    {
        "materialCode": "MAT-HDPE-DUAL-2MM",
        "category": "WaterproofingAndDrainage",
        "name": "2.0 mm dual-layer HDPE geomembrane + thermal-weld seam tape",
        "unit": "m2",
        "low_USD": 16.0,
        "mid_USD": 26.0,
        "high_USD": 42.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; heavy below-grade blindside/dual geomembrane proxy",
    },
    {
        "materialCode": "MAT-WATERSTOP-PVC",
        "category": "WaterproofingAndDrainage",
        "name": "Hydrophilic / ribbed PVC dumbbell construction-joint waterstop",
        "unit": "m",
        "low_USD": 12.0,
        "mid_USD": 19.0,
        "high_USD": 30.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; cold-joint watertight strip proxy",
    },
    {
        "materialCode": "MAT-GEOTEXTILE-8OZ",
        "category": "WaterproofingAndDrainage",
        "name": "Non-woven 270 g/m^2 (8 oz) drainage separation & membrane protection geotextile",
        "unit": "m2",
        "low_USD": 2.1,
        "mid_USD": 3.4,
        "high_USD": 5.2,
        "basis": "USD_SYNTHETIC_UNQUOTED; civil filter fabric roll proxy",
    },
    {
        "materialCode": "MAT-AGG-NO57-STONE",
        "category": "WaterproofingAndDrainage",
        "name": "Washed #57 crushed limestone/granite drainage stone (delivered)",
        "unit": "t",
        "low_USD": 22.0,
        "mid_USD": 34.0,
        "high_USD": 52.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; USGS MCS 2025/2026 crushed stone $16-19/t FOB quarry + rural haul",
    },
    {
        "materialCode": "MAT-XPS-INSUL-100MM",
        "category": "InsulationAndClosures",
        "name": "100 mm high-density (275 kPa) extruded polystyrene (XPS) below-grade rigid insulation",
        "unit": "m2",
        "low_USD": 24.0,
        "mid_USD": 34.0,
        "high_USD": 48.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; R-20 continuous below-grade thermal board proxy",
    },
    {
        "materialCode": "MAT-HATCH-WT-STEEL",
        "category": "InsulationAndClosures",
        "name": "Watertight counterbalanced heavy steel escape/access hatch (1.2 x 1.2 m, gasketed)",
        "unit": "each",
        "low_USD": 3800.0,
        "mid_USD": 5600.0,
        "high_USD": 8500.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; marine/utility watertight access hatch (blastRatingVerified: false)",
    },
    {
        "materialCode": "MAT-DOOR-BULKHEAD",
        "category": "InsulationAndClosures",
        "name": "Heavy gasketed steel bulkhead/security door & frame (blast rating NOT certified here)",
        "unit": "each",
        "low_USD": 6500.0,
        "mid_USD": 11500.0,
        "high_USD": 22000.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; heavy fabricated steel door (independent blast test TBD)",
    },
    {
        "materialCode": "MAT-SHORING-FORMWORK",
        "category": "ShoringAndFormwork",
        "name": "Modular concrete wall/slab formwork & trench-box / soldier-pile shoring allowance",
        "unit": "m2_face",
        "low_USD": 48.0,
        "mid_USD": 82.0,
        "high_USD": 145.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; amortized purchase/rental formwork & shoring proxy",
    },
    {
        "materialCode": "MAT-SOLAR-PV-RACK",
        "category": "OffGridPowerAndMep",
        "name": "Ground-mount bifacial solar PV modules, galvanized racking & DC combiner",
        "unit": "kWp",
        "low_USD": 950.0,
        "mid_USD": 1350.0,
        "high_USD": 1950.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; 2025-2026 commercial hardware-only PV proxy",
    },
    {
        "materialCode": "MAT-LFP-BESS-MOD",
        "category": "OffGridPowerAndMep",
        "name": "Modular 96 V / 30 kWh LFP stationary/swappable battery pack with BMS & disconnect",
        "unit": "kWh",
        "low_USD": 190.0,
        "mid_USD": 260.0,
        "high_USD": 380.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; UL 9540A pack-level enclosure allowance (catalog $227/kWh mid-low)",
    },
    {
        "materialCode": "MAT-ERV-DEHUMID-FILT",
        "category": "OffGridPowerAndMep",
        "name": "Below-grade ERV, industrial dehumidifier, MERV-13/HEPA & radon sub-slab fan skid",
        "unit": "skid",
        "low_USD": 6200.0,
        "mid_USD": 10800.0,
        "high_USD": 18500.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; mechanical ventilation & moisture control proxy",
    },
    {
        "materialCode": "MAT-DEWAT-SUMP-DUP",
        "category": "OffGridPowerAndMep",
        "name": "Duplex duty/standby 2.5 kW dewatering sump pumps, battery backup & sewage ejector",
        "unit": "set",
        "low_USD": 3400.0,
        "mid_USD": 5400.0,
        "high_USD": 8800.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; redundant below-grade dewatering & lift station proxy",
    },
    {
        "materialCode": "MAT-MINE-SHOTCRETE",
        "category": "UndergroundMiningGroundSupport",
        "name": "Wet-mix steel/macro-synthetic fiber-reinforced underground shotcrete (40 MPa)",
        "unit": "m3",
        "low_USD": 280.0,
        "mid_USD": 385.0,
        "high_USD": 540.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; accelerator-dosed fiber shotcrete supply proxy",
    },
    {
        "materialCode": "MAT-MINE-ROCKBOLT-KIT",
        "category": "UndergroundMiningGroundSupport",
        "name": "2.4 m friction/resin rock bolts, bearing plates & welded #6 wire ground-control mesh",
        "unit": "m2_arch",
        "low_USD": 38.0,
        "mid_USD": 62.0,
        "high_USD": 96.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; hard-rock adit primary support consumables proxy",
    },
)

_PRICE_BY_CODE = {item["materialCode"]: item for item in MATERIAL_PRICE_REGISTER}


# ---------------------------------------------------------------------------
# 2. Fleet Operating-Hour Maintenance, Wear Parts & Buy-vs-Rent-vs-DIY Parameters
# ---------------------------------------------------------------------------
FLEET_MAINTENANCE_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "equipmentId": "OCE-CTL-01",
        "fleetGroup": "Earthmoving",
        "commercialBuy_USD": 78000.0,
        "commercialRentDay_USD": 420.0,
        "commercialRentWeek_USD": 1450.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["AR400 bucket edge (500 op-h)", "Rubber tracks & rollers (1,500 op-h)", "Hydraulic hoses/filters (3 yr / 1,000 op-h)", "30 kWh LFP pack (3,500 FEC / 10 yr)"],
        "wearAndMaint_USD_per_oph": 9.8,
        "energy_USD_per_oph": 2.4,
        "annualFixedService_USD": 850.0,
    },
    {
        "equipmentId": "OCE-EXC-DEEP-01",
        "fleetGroup": "Earthmoving",
        "commercialBuy_USD": 185000.0,
        "commercialRentDay_USD": 860.0,
        "commercialRentWeek_USD": 2950.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["Rock bucket teeth/shrouds (350 op-h)", "Breaker chisel & bushings (400 op-h)", "Track chains/pads (2,500 op-h)", "Hydraulic hoses (3 yr cap)", "4x 30 kWh LFP packs (3,500 FEC / 10 yr)"],
        "wearAndMaint_USD_per_oph": 19.5,
        "energy_USD_per_oph": 5.4,
        "annualFixedService_USD": 1650.0,
    },
    {
        "equipmentId": "OCE-HAUL-01",
        "fleetGroup": "Earthmoving",
        "commercialBuy_USD": 68000.0,
        "commercialRentDay_USD": 360.0,
        "commercialRentWeek_USD": 1220.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["Track/tire wear set (1,600 op-h)", "Dump-bed wear liner (2,000 op-h)", "Brake pads & hoses (1,000 op-h)", "1-2x 30 kWh LFP packs (10 yr)"],
        "wearAndMaint_USD_per_oph": 8.4,
        "energy_USD_per_oph": 2.8,
        "annualFixedService_USD": 720.0,
    },
    {
        "equipmentId": "OCE-COMP-01",
        "fleetGroup": "Earthmoving",
        "commercialBuy_USD": 48000.0,
        "commercialRentDay_USD": 290.0,
        "commercialRentWeek_USD": 980.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000],
        "wearParts": ["Eccentric exciter bearings (1,500 op-h)", "Drum rubber isolators (1,200 op-h)", "Scraper bars (400 op-h)", "30 kWh LFP pack (10 yr)"],
        "wearAndMaint_USD_per_oph": 6.2,
        "energy_USD_per_oph": 1.6,
        "annualFixedService_USD": 540.0,
    },
    {
        "equipmentId": "ACMS-BATCHER-01",
        "fleetGroup": "ConcreteAndMasonry",
        "commercialBuy_USD": 125000.0,
        "commercialRentDay_USD": 740.0,
        "commercialRentWeek_USD": 2600.0,
        "serviceIntervalSchedule_oph": [10, 100, 250, 500, 1000],
        "wearParts": ["Mixer paddles & drum liners (400 op-h)", "Pump S-valve/wear ring & hoses (300 op-h)", "Washout seals (100 op-h)"],
        "wearAndMaint_USD_per_oph": 24.0,
        "energy_USD_per_oph": 4.2,
        "annualFixedService_USD": 1400.0,
    },
    {
        "equipmentId": "OCE-QUARRY-DRILL-01",
        "fleetGroup": "SurfaceQuarryProcessing",
        "commercialBuy_USD": 165000.0,
        "commercialRentDay_USD": 920.0,
        "commercialRentWeek_USD": 3250.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000],
        "wearParts": ["Carbide button bits (120 m drilled)", "Drill rods & shank adapters (600 m)", "Hydraulic splitter feather wedges (400 splits)", "Dust-collector filters (250 op-h)", "3x 30 kWh LFP packs (10 yr)"],
        "wearAndMaint_USD_per_oph": 31.5,
        "energy_USD_per_oph": 4.8,
        "annualFixedService_USD": 1850.0,
    },
    {
        "equipmentId": "OCE-CRUSH-JAW-01",
        "fleetGroup": "SurfaceQuarryProcessing",
        "commercialBuy_USD": 265000.0,
        "commercialRentDay_USD": 1450.0,
        "commercialRentWeek_USD": 5200.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["Mn18Cr2 fixed & swing jaw dies (600-1,200 op-h limestone / 250-450 op-h granite)", "Cheek plates & toggle seat (1,000 op-h)", "Discharge belt & idlers (1,500 op-h)", "Eccentric spherical bearings (4,000 op-h)"],
        "wearAndMaint_USD_per_oph": 42.0,
        "energy_USD_per_oph": 7.5,
        "annualFixedService_USD": 2800.0,
    },
    {
        "equipmentId": "OCE-CRUSH-SEC-01",
        "fleetGroup": "SurfaceQuarryProcessing",
        "commercialBuy_USD": 245000.0,
        "commercialRentDay_USD": 1350.0,
        "commercialRentWeek_USD": 4800.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["Cone mantle & concave bowl liner OR VSI carbide rotor tips (300-700 op-h)", "Lube oil & filter (500 op-h)", "V-belts & drive bushings (1,200 op-h)"],
        "wearAndMaint_USD_per_oph": 39.0,
        "energy_USD_per_oph": 7.8,
        "annualFixedService_USD": 2600.0,
    },
    {
        "equipmentId": "OCE-SCREEN-WASH-01",
        "fleetGroup": "SurfaceQuarryProcessing",
        "commercialBuy_USD": 175000.0,
        "commercialRentDay_USD": 960.0,
        "commercialRentWeek_USD": 3400.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000],
        "wearParts": ["3-deck woven wire / PU screen panels (400-900 op-h)", "Dewatering screw urethane flights (1,000 op-h)", "Slurry pump impeller & seals (600 op-h)", "Isolation springs (2,000 op-h)"],
        "wearAndMaint_USD_per_oph": 22.5,
        "energy_USD_per_oph": 4.6,
        "annualFixedService_USD": 1600.0,
    },
    {
        "equipmentId": "OCE-STACK-CONV-01",
        "fleetGroup": "SurfaceQuarryProcessing",
        "commercialBuy_USD": 62000.0,
        "commercialRentDay_USD": 340.0,
        "commercialRentWeek_USD": 1150.0,
        "serviceIntervalSchedule_oph": [100, 500, 1000, 2000],
        "wearParts": ["Chevron conveyor belt & splices (2,500 op-h)", "Troughing idlers & scraper blades (1,000 op-h)", "UHMWPE impact slider bars (1,500 op-h)"],
        "wearAndMaint_USD_per_oph": 6.8,
        "energy_USD_per_oph": 1.8,
        "annualFixedService_USD": 650.0,
    },
    {
        "equipmentId": "OCE-MINE-JUMBO-01",
        "fleetGroup": "UndergroundMining",
        "commercialBuy_USD": 385000.0,
        "commercialRentDay_USD": 2100.0,
        "commercialRentWeek_USD": 7600.0,
        "serviceIntervalSchedule_oph": [25, 100, 250, 500, 1000],
        "wearParts": ["Percussion drifter seals & chuck (250 op-h)", "Carbide bits & 3.2 m drill steels (per 100-500 m)", "Feed-beam UHMWPE slide liners & chain (800 op-h)", "5-gas sensor cells (12 mo calibration/swap)", "3x 30 kWh LFP packs (10 yr)"],
        "wearAndMaint_USD_per_oph": 48.0,
        "energy_USD_per_oph": 6.4,
        "annualFixedService_USD": 3900.0,
    },
    {
        "equipmentId": "OCE-MINE-LHD-01",
        "fleetGroup": "UndergroundMining",
        "commercialBuy_USD": 320000.0,
        "commercialRentDay_USD": 1750.0,
        "commercialRentWeek_USD": 6200.0,
        "serviceIntervalSchedule_oph": [50, 250, 500, 1000, 2000],
        "wearParts": ["Heavy underground L5 mine tires (1,200 op-h)", "AR400 bucket lip & floor wear plates (600 op-h)", "Center articulation pins & bushings (2,000 op-h)", "SAHR wet-disc brakes (2,500 op-h)", "3x 30 kWh LFP packs (10 yr)"],
        "wearAndMaint_USD_per_oph": 36.5,
        "energy_USD_per_oph": 7.2,
        "annualFixedService_USD": 3100.0,
    },
)


# ---------------------------------------------------------------------------
# 3. Excavated Ground ("Spoil") Stratigraphy, Commodity Grades & Lawful Sale Channels
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class StrataProfile:
    strata_id: str
    title: str
    insitu_wet_density_t_m3: float
    moisture_fraction: float
    swell_factor: float
    # Fractions of total in-situ bank mass MUST sum strictly to 1.0000:
    topsoil_frac: float
    select_structural_fill_frac: float
    sand_gravel_frac: float
    crushed_stone_bedrock_frac: float
    decorative_boulders_frac: float
    mineral_specimen_or_ore_frac: float
    unsellable_waste_frac: float
    requires_rock_breaking_crushing: bool
    processing_opex_usd_per_t: float
    tipping_fee_usd_per_t: float
    avoided_import_reuse_usd_per_t: float
    geohazard_exclusion_note: str
    ore_incidence_honest_note: str


STRATA_PROFILES: dict[str, StrataProfile] = {
    "STRATA_GLACIAL_ALLUVIAL": StrataProfile(
        strata_id="STRATA_GLACIAL_ALLUVIAL",
        title="Glacial / Alluvial Sand & Gravel Terrace (High Sellability)",
        insitu_wet_density_t_m3=1.95,
        moisture_fraction=0.08,
        swell_factor=1.18,
        topsoil_frac=0.08,
        select_structural_fill_frac=0.14,
        sand_gravel_frac=0.66,
        crushed_stone_bedrock_frac=0.00,
        decorative_boulders_frac=0.04,
        mineral_specimen_or_ore_frac=0.00,
        unsellable_waste_frac=0.08,
        requires_rock_breaking_crushing=False,
        processing_opex_usd_per_t=3.80,
        tipping_fee_usd_per_t=22.0,
        avoided_import_reuse_usd_per_t=26.0,
        geohazard_exclusion_note="High permeability requires dewatering check if water table is shallow; zero expansive clay.",
        ore_incidence_honest_note="Ordinary alluvial parcel: 0.0% economic metallic ore assumed; value comes from screened sand, gravel & topsoil.",
    ),
    "STRATA_LIMESTONE_BENCH": StrataProfile(
        strata_id="STRATA_LIMESTONE_BENCH",
        title="Competent Limestone / Dolomite Bedrock under Loam (High Aggregate Yield if Crushed)",
        insitu_wet_density_t_m3=2.35,
        moisture_fraction=0.04,
        swell_factor=1.45,
        topsoil_frac=0.07,
        select_structural_fill_frac=0.16,
        sand_gravel_frac=0.00,
        crushed_stone_bedrock_frac=0.65,
        decorative_boulders_frac=0.04,
        mineral_specimen_or_ore_frac=0.00,
        unsellable_waste_frac=0.08,
        requires_rock_breaking_crushing=True,
        processing_opex_usd_per_t=9.50,
        tipping_fee_usd_per_t=24.0,
        avoided_import_reuse_usd_per_t=32.0,
        geohazard_exclusion_note="Verify absence of karst dissolution voids before excavation; non-explosive drill/splitter + mobile jaw/VSI unlocks #57 stone & roadbase.",
        ore_incidence_honest_note="Sedimentary carbonate bench: 0.0% economic metallic ore; industrial crushed limestone aggregate is the primary marketable output.",
    ),
    "STRATA_GRANITE_BASALT": StrataProfile(
        strata_id="STRATA_GRANITE_BASALT",
        title="Hard Granite / Basalt Igneous Bedrock (High Excavation Cost, Premium Aggregate)",
        insitu_wet_density_t_m3=2.55,
        moisture_fraction=0.02,
        swell_factor=1.55,
        topsoil_frac=0.05,
        select_structural_fill_frac=0.10,
        sand_gravel_frac=0.00,
        crushed_stone_bedrock_frac=0.70,
        decorative_boulders_frac=0.08,
        mineral_specimen_or_ore_frac=0.00,
        unsellable_waste_frac=0.07,
        requires_rock_breaking_crushing=True,
        processing_opex_usd_per_t=13.50,
        tipping_fee_usd_per_t=26.0,
        avoided_import_reuse_usd_per_t=36.0,
        geohazard_exclusion_note="High UCS (150-240 MPa) drives high drill-bit & jaw-liner wear; produces premium rail ballast, #57 drainage stone & armor boulders. Test for ASR.",
        ore_incidence_honest_note="Barren crystalline bedrock: 0.0% economic metallic ore; value is strictly premium crushed aggregate & landscape stone.",
    ),
    "STRATA_MIDWEST_CLAY_LOAM": StrataProfile(
        strata_id="STRATA_MIDWEST_CLAY_LOAM",
        title="Midwest Silty Clay & Glacial Loam (Typical Ordinary Rural Parcel)",
        insitu_wet_density_t_m3=1.88,
        moisture_fraction=0.14,
        swell_factor=1.25,
        topsoil_frac=0.14,
        select_structural_fill_frac=0.56,
        sand_gravel_frac=0.06,
        crushed_stone_bedrock_frac=0.00,
        decorative_boulders_frac=0.02,
        mineral_specimen_or_ore_frac=0.00,
        unsellable_waste_frac=0.22,
        requires_rock_breaking_crushing=False,
        processing_opex_usd_per_t=2.80,
        tipping_fee_usd_per_t=24.0,
        avoided_import_reuse_usd_per_t=18.0,
        geohazard_exclusion_note="Representative ordinary parcel: no bedrock aggregate; primary economic value is on-site backfill/berm reuse + local screened topsoil & clean fill.",
        ore_incidence_honest_note="Ordinary parcel (<0.1% regional probability of economic ore): 0.0% metallic ore value.",
    ),
    "STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION": StrataProfile(
        strata_id="STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION",
        title="Karst / High-PI Expansive CH Clay / Organic Peat (Geohazard Exclusion & Tipping Burden)",
        insitu_wet_density_t_m3=1.62,
        moisture_fraction=0.26,
        swell_factor=1.30,
        topsoil_frac=0.08,
        select_structural_fill_frac=0.10,
        sand_gravel_frac=0.00,
        crushed_stone_bedrock_frac=0.00,
        decorative_boulders_frac=0.00,
        mineral_specimen_or_ore_frac=0.00,
        unsellable_waste_frac=0.82,
        requires_rock_breaking_crushing=False,
        processing_opex_usd_per_t=2.00,
        tipping_fee_usd_per_t=36.0,
        avoided_import_reuse_usd_per_t=14.0,
        geohazard_exclusion_note="DISQUALIFIED FOR STRUCTURAL BACKFILL: organic peat (>2% TOC) and CH expansive clay (PI>35) must be stripped and disposed at tipping fees ($18-45/t); engineered granular backfill must be imported.",
        ore_incidence_honest_note="Zero ore value; net negative spoil balance (disposal liability) must be budgeted up front.",
    ),
    "STRATA_MINERALIZED_BELT_HONEST": StrataProfile(
        strata_id="STRATA_MINERALIZED_BELT_HONEST",
        title="Historic Mineralized Vein / Placer Belt (Honest Low-Probability Assay-Gated Case)",
        insitu_wet_density_t_m3=2.45,
        moisture_fraction=0.04,
        swell_factor=1.48,
        topsoil_frac=0.05,
        select_structural_fill_frac=0.12,
        sand_gravel_frac=0.08,
        crushed_stone_bedrock_frac=0.58,
        decorative_boulders_frac=0.04,
        mineral_specimen_or_ore_frac=0.03,
        unsellable_waste_frac=0.10,
        requires_rock_breaking_crushing=True,
        processing_opex_usd_per_t=14.50,
        tipping_fee_usd_per_t=32.0,
        avoided_import_reuse_usd_per_t=30.0,
        geohazard_exclusion_note="CRITICAL: sulfide-bearing waste rock can cause acid rock drainage (ARD) & heavy-metal leachate; clean-fill testing mandatory before any reuse or sale.",
        ore_incidence_honest_note=(
            "HONEST INCIDENCE BOUND: >99.9% of ordinary rural U.S. parcels contain NO economic metallic ore. "
            "Even inside a mapped mineralized belt, only ~1-5% of excavated vein/placer mass may warrant "
            "independent accredited fire-assay/ICP-MS testing, and legal sale requires fee-simple (unsevered) "
            "mineral rights + state mining/reclamation permits. Default modeled value treats specimen/vein rock "
            "conservatively at $65/t raw unmilled bulk specimen proxy (NOT speculative precious-metal yield)."
        ),
    ),
}

# FOB Yard / Pit Commodity Realization Prices (USD_SYNTHETIC_UNQUOTED, USGS 2025/2026 national averages anchor)
COMMODITY_FOB_PRICES_USD_PER_T: dict[str, dict[str, Any]] = {
    "screened_topsoil": {
        "name": "Screened Loam Topsoil",
        "low_USD_t": 14.0,
        "mid_USD_t": 22.0,
        "high_USD_t": 34.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; regional landscape wholesale bulk FOB yard",
    },
    "select_structural_fill": {
        "name": "Clean Structural / Select Fill Dirt",
        "low_USD_t": 4.0,
        "mid_USD_t": 8.0,
        "high_USD_t": 14.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; direct contractor clean-fill bulk load",
    },
    "washed_sand_gravel": {
        "name": "Washed Construction Sand & Bank-Run Gravel",
        "low_USD_t": 12.0,
        "mid_USD_t": 18.0,
        "high_USD_t": 28.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; USGS MCS 2025/2026 construction sand & gravel ~$12-14/t plant FOB",
    },
    "crushed_stone_aggregate": {
        "name": "Crushed Stone (#57 Drainage / Roadbase Aggregate)",
        "low_USD_t": 16.0,
        "mid_USD_t": 22.0,
        "high_USD_t": 34.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; USGS MCS 2025/2026 crushed stone ~$16-19/t quarry FOB",
    },
    "decorative_boulders": {
        "name": "Landscape Boulders & Rip-Rap Armor Stone",
        "low_USD_t": 28.0,
        "mid_USD_t": 48.0,
        "high_USD_t": 85.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; wholesale stone yard FOB pickup",
    },
    "mineral_specimen_unmilled": {
        "name": "Assay-Gated Mineral Specimen / Bulk Toll-Mill Candidate (Mineralized Belt Only)",
        "low_USD_t": 0.0,
        "mid_USD_t": 65.0,
        "high_USD_t": 180.0,
        "basis": "USD_SYNTHETIC_UNQUOTED; zero assumed on ordinary parcels; requires accredited fire-assay/ICP-MS & mineral title",
    },
}

LAWFUL_SALE_CHANNELS: tuple[dict[str, Any], ...] = (
    {
        "channelId": "CH-01",
        "name": "On-Site Reuse ('Internal Sale' Avoided Import Cost)",
        "targetGrades": ["select_structural_fill", "crushed_stone_aggregate", "washed_sand_gravel", "screened_topsoil"],
        "minLot_t": 10.0,
        "netRealizationPctOfRetail": 100.0,
        "freightExposure": "ZERO_OFFSITE_HAUL",
        "qualificationGates": ["Geotechnical Proctor compaction check", "Organic/sulfate screening (TOC <= 2%)"],
        "notes": "Almost always the highest-NRV channel on mini/medium bunkers because it avoids BOTH outbound freight/tipping AND inbound aggregate delivery.",
    },
    {
        "channelId": "CH-02",
        "name": "Direct Local Contractor & Rural Road-Crew Bulk Loads",
        "targetGrades": ["select_structural_fill", "crushed_stone_aggregate", "washed_sand_gravel"],
        "minLot_t": 100.0,
        "netRealizationPctOfRetail": 68.0,
        "freightExposure": "SHORT_HAUL_0_30KM",
        "qualificationGates": ["Clean-fill testing", "Truck-scale weight tickets", "Driveway/county road weight approval"],
        "notes": "Tandem/tri-axle 15-22 t dump loads sold FOB pit or delivered within 25 km; strongest liquidity for medium/mansion cuts.",
    },
    {
        "channelId": "CH-03",
        "name": "Landscape Supply, Stone & Topsoil Yards",
        "targetGrades": ["screened_topsoil", "decorative_boulders", "washed_sand_gravel"],
        "minLot_t": 40.0,
        "netRealizationPctOfRetail": 55.0,
        "freightExposure": "SHORT_TO_MED_0_45KM",
        "qualificationGates": ["12-19 mm trommel screening", "Zero root/debris/weed-seed contamination"],
        "notes": "Wholesale yards buy at 45-65% of retail yard price; high value/tonne for clean screened loam and large landscape boulders.",
    },
    {
        "channelId": "CH-04",
        "name": "Online Dirt-Exchange & Rural Excavation Classifieds",
        "targetGrades": ["select_structural_fill", "screened_topsoil"],
        "minLot_t": 15.0,
        "netRealizationPctOfRetail": 40.0,
        "freightExposure": "BUYER_PICKS_UP_OR_LOCAL_15KM",
        "qualificationGates": ["Clean-fill declaration", "Safe public-road loading staging"],
        "notes": "Practical channel for small mini-bunker excess (50-250 t) where commercial quarries will not mobilize; often $0/t free-haul avoids $22-36/t tipping.",
    },
    {
        "channelId": "CH-05",
        "name": "Ready-Mix Concrete & Asphalt Plants (Spec Aggregate Gate)",
        "targetGrades": ["washed_sand_gravel", "crushed_stone_aggregate"],
        "minLot_t": 2000.0,
        "netRealizationPctOfRetail": 72.0,
        "freightExposure": "PLANT_PROXIMITY_0_40KM",
        "qualificationGates": [
            "ASTM C33 / C136 sieve gradation certification",
            "ASTM C131 LA abrasion & ASTM C88 soundness",
            "ASTM C1260 / C1293 Alkali-Silica Reaction (ASR) reactivity pass",
            "State DOT approved quarry/source listing",
        ],
        "notes": "Viable ONLY on mansion/multi-site bedrock or alluvial cuts >2,000 t; small uncertified single cuts are routinely rejected by ready-mix QC labs.",
    },
    {
        "channelId": "CH-06",
        "name": "Accredited Custom Assay, Mineral-Specimen Dealers & Licensed Toll Milling",
        "targetGrades": ["mineral_specimen_unmilled"],
        "minLot_t": 5.0,
        "netRealizationPctOfRetail": 50.0,
        "freightExposure": "HIGH_VALUE_REGIONAL_SHIP",
        "qualificationGates": [
            "Title search confirming unsevered fee-simple mineral rights",
            "Accredited ISO 17025 lab fire-assay / ICP-MS certificate",
            "State mining/reclamation & water-quality permit before commercial extraction",
        ],
        "notes": "Applies to <0.1% of ordinary parcels; never finance a bunker build assuming metallic ore revenue.",
    },
)

SPOIL_COMPLIANCE_GATES: tuple[dict[str, str], ...] = (
    {
        "gateId": "SP-G01",
        "topic": "Mineral Rights & Severed-Estate Title Verification",
        "requirement": "Confirm recorded title conveys both surface and mineral estates; selling severed subsurface rock/minerals without mineral-owner consent constitutes unlawful conversion.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "SP-G02",
        "topic": "Clean-Fill Environmental Screening (Phase I ESA / Soil Metals & Hydrocarbons)",
        "requirement": "Test excavated soil for TPH, VOCs, arsenic/lead, and acid-generating sulfides before off-site clean-fill transfer or buyer acceptance.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "SP-G03",
        "topic": "State Surface-Mining / Incidental-Excavation Permit Threshold",
        "requirement": "Many U.S. states exempt incidental building-foundation excavation from quarry permits ONLY up to statutory acreage/tonnage caps (commonly 1-5 acres or 1,000-10,000 t); commercial resale above cap triggers full surface-mining & reclamation bonding.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "SP-G04",
        "topic": "Stormwater SWPPP & Fugitive Silica Dust Compliance",
        "requirement": "EPA/State NPDES SWPPP for >= 1 acre (4,047 m^2) disturbance plus OSHA 29 CFR 1926.1153 wet dust suppression on rock drills/crushers.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "SP-G05",
        "topic": "DOT Axle Weight, Rural Bridge Limits & Driveway Haul Permit",
        "requirement": "Verify tandem/tri-axle dump gross weight (<= 24-36 t) against county bridge postings and obtain driveway/road-maintenance bond where required.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
    {
        "gateId": "SP-G06",
        "topic": "ASTM C33 / DOT Gradation & Alkali-Silica Reaction (ASR) Lab Gate",
        "requirement": "Required before selling crushed stone or washed sand to structural concrete or DOT highway buyers.",
        "status": "AHJ_CONFIRMATION_REQUIRED",
    },
)


def evaluate_equipment_roster_and_closures(
    root: Path | None = None,
    *,
    catalog_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Pull live catalog data and verify OCE-EXC-DEEP-01, HAUL/COMP, M-EARTH, quarry & underground rosters."""
    if catalog_report is not None:
        cat_report = catalog_report
    else:
        base_root = default_data_root() if root is None else Path(root)
        db = load_equipment_database(base_root / CATALOG_DATABASE_REL)
        cat_report = build_equipment_catalog_report(db)
    by_id = {row["equipment_id"]: row for row in cat_report["equipment_summaries"]}
    maint_by_id = {row["equipmentId"]: row for row in FLEET_MAINTENANCE_PROFILES}

    target_roster_ids = (
        "OCE-CTL-01",
        "OCE-EXC-01",
        "OCE-EXC-DEEP-01",
        "OCE-HAUL-01",
        "OCE-COMP-01",
        "OCE-ROVER-01",
        "ACMS-BATCHER-01",
        "OCE-QUARRY-DRILL-01",
        "OCE-CRUSH-JAW-01",
        "OCE-CRUSH-SEC-01",
        "OCE-SCREEN-WASH-01",
        "OCE-STACK-CONV-01",
        "OCE-MINE-JUMBO-01",
        "OCE-MINE-LHD-01",
    )
    roster_rows: list[dict[str, Any]] = []
    for eid in target_roster_ids:
        if eid not in by_id:
            raise ConfigError(f"required Wave 32 equipment missing from catalog: {eid}")
        eq = by_id[eid]
        ws = eq["preventive_wear_schedule"]
        bat_item = next((w for w in ws["wear_items"] if w["part_id"] == "PART-BAT-LFP-PACK"), None)
        mp = maint_by_id.get(eid)
        roster_rows.append({
            "equipmentId": eid,
            "name": eq["name"],
            "category": eq["category"],
            "modelingStatus": eq["modeling_status"],
            "readiness": eq["readiness"],
            "dimensions_m": dict(eq["dimensions_m"]),
            "diyCatalogMass_kg": eq["total_part_mass_kg"],
            "diySyntheticPartCost_USD": eq["total_synthetic_part_cost_usd"],
            "diyShopHoursTotal": _r(eq["total_fab_hours"] + eq["total_assembly_hours"], 2),
            "dutyProfileId": ws.get("duty_profile_id", "GENERAL"),
            "assumedAnnualMechanicalCycles": ws["assumed_annual_cycles"],
            "assumedBatteryChargeCyclesPerYear": ws.get("assumed_battery_charge_cycles_per_year", 300),
            "catalog10YrWearCost_USD": ws["horizons"]["10_yr"]["synthetic_replacement_cost_usd"],
            "lfpBattery10YrReplacements": bat_item["replacements_10yr"] if bat_item else 0,
            "applicationIds": [a["application_id"] for a in eq["application_evaluations"]],
            "commercialBuyProxy_USD": mp["commercialBuy_USD"] if mp else None,
            "commercialRentWeekProxy_USD": mp["commercialRentWeek_USD"] if mp else None,
            "wearAndMaint_USD_per_oph": mp["wearAndMaint_USD_per_oph"] if mp else None,
            "energy_USD_per_oph": mp["energy_USD_per_oph"] if mp else None,
        })

    # Verify gap closures explicitly
    exc_deep = by_id["OCE-EXC-DEEP-01"]
    haul_apps = {a["application_id"] for a in by_id["OCE-HAUL-01"]["application_evaluations"]}
    comp_apps = {a["application_id"] for a in by_id["OCE-COMP-01"]["application_evaluations"]}

    gap_closures = {
        "oceExc01DepthGapClosed": {
            "legacyMachine": "OCE-EXC-01",
            "legacyMaxDepth_m": OCE_EXC_01_MAX_DEPTH_M,
            "bunker01RequiredDepth_m": 3.65,
            "legacyShortfall_m": 1.15,
            "resolvedMachine": "OCE-EXC-DEEP-01",
            "resolvedMaxDepth_m": OCE_EXC_DEEP_01_MAX_DEPTH_M,
            "depthMarginOverBunker01_m": _r(OCE_EXC_DEEP_01_MAX_DEPTH_M - 3.65, 2),
            "closed": OCE_EXC_DEEP_01_MAX_DEPTH_M >= 3.65,
        },
        "oceExc01EnergyGapClosed": {
            "legacyUsable_kWh": 23.04,
            "bw008Allowance_kWh": 80.0,
            "legacyShortfall_kWh": 56.96,
            "resolvedNominal_kWh": 120.0,
            "resolvedUsable_kWh": OCE_EXC_DEEP_01_USABLE_KWH,
            "energyMarginOverBw008_kWh": _r(OCE_EXC_DEEP_01_USABLE_KWH - 80.0, 2),
            "closed": OCE_EXC_DEEP_01_USABLE_KWH >= 80.0,
        },
        "haulAndCompactorSpecGapsResolved": {
            "oceHaul01ResolvedProfile": "APP-HAUL-SPOIL-SPEC",
            "oceHaul01Present": "APP-HAUL-SPOIL-SPEC" in haul_apps,
            "oceComp01ResolvedProfile": "APP-COMP-BACKFILL-SPEC",
            "oceComp01Present": "APP-COMP-BACKFILL-SPEC" in comp_apps,
            "legacyPlaceholdersPreservedForBackwardCompatibility": True,
        },
        "mEarthVsExc01DeepPitContradictionResolved": {
            "contradiction": "ACMS-V2-M-EARTH (1.85 m compact loader boom) cannot excavate 3.65-8.90 m deep bunker pits; legacy OCE-EXC-01 fell 1.15 m short.",
            "resolution": (
                "Clear role partition: M-EARTH performs pad grading, shallow assay/crushing, and 16 kNm helical "
                "pile/anchor installation; OCE-EXC-DEEP-01 (4.85 m depth / 7.20 m reach / 120 kWh) excavates deep "
                "cut-and-cover bunker pits and hydraulic rock breaking; OCE-MINE-JUMBO-01 + OCE-MINE-LHD-01 handle "
                "underground hard-rock adits."
            ),
            "resolved": exc_deep["modeling_status"] == "modeled_concept",
        },
    }

    # Surface quarry pit-to-stockpile process flowsheet
    quarry_flowsheet = {
        "trainName": "OCE Modular Electric Surface Quarry & Spoil Processing Line",
        "stages": [
            {"stage": 1, "equipmentId": "OCE-QUARRY-DRILL-01", "role": "Bench drill (45-76 mm x 6 m) & non-explosive 350 t hydraulic rock splitter", "throughput_t_per_h": 38.0, "connectedPower_kW": 20.0},
            {"stage": 2, "equipmentId": "OCE-EXC-DEEP-01", "role": "Pit loading & hydraulic secondary breaker for oversize boulders (>350 mm)", "throughput_t_per_h": 65.0, "connectedPower_kW": 30.0},
            {"stage": 3, "equipmentId": "OCE-CRUSH-JAW-01", "role": "Primary 600x400 mm electric jaw crusher (<=350 mm -> 40-100 mm)", "throughput_t_per_h": 45.0, "connectedPower_kW": 56.0},
            {"stage": 4, "equipmentId": "OCE-CRUSH-SEC-01", "role": "Secondary cone/VSI aggregate & manufactured sand shaper (40-100 mm -> 0-20 mm)", "throughput_t_per_h": 35.0, "connectedPower_kW": 55.0},
            {"stage": 5, "equipmentId": "OCE-SCREEN-WASH-01", "role": "3-deck vibrating screener / trommel + closed-loop sand washer (85% water recycle)", "throughput_t_per_h": 60.0, "connectedPower_kW": 30.0},
            {"stage": 6, "equipmentId": "OCE-STACK-CONV-01", "role": "15 m radial stacker conveyor building segregated conical stockpiles", "throughput_t_per_h": 120.0, "connectedPower_kW": 11.0},
        ],
        "bottleneckThroughputCrushed_t_per_h": 35.0,
        "bottleneckThroughputAlluvialScreenOnly_t_per_h": 60.0,
        "totalConnectedElectricalPower_kW": 202.0,
        "closedLoopWaterRecycleFraction": 0.85,
        "makeupWaterWetWash_L_per_t": 150.0,
        "silicaDustControlStandardPointer": "OSHA 29 CFR 1926.1153 Table 1 wet suppression + enclosed cabs / PPE (compliance unverified)",
    }

    # Compact underground hard-rock adit/tunneling cycle model
    heading_w_m, heading_h_m, pull_m = 3.5, 3.5, 3.0
    round_bank_m3 = heading_w_m * heading_h_m * pull_m
    round_mass_t = round_bank_m3 * 2.55  # Competent granite/basalt
    underground_mining_cycle = {
        "headingCrossSection_m": [heading_w_m, heading_h_m],
        "advancePullPerRound_m": pull_m,
        "excavatedBankPerRound_m3": _r(round_bank_m3, 2),
        "excavatedRockMassPerRound_t": _r(round_mass_t, 2),
        "equipmentSet": ["OCE-MINE-JUMBO-01 (drill/bolter/shotcrete)", "OCE-MINE-LHD-01 (3.5 t electric LHD)", "600 mm aux mine vent fan + 5-gas/Rn monitors"],
        "cycleBreakdown_h": {
            "faceDrillingAndChargingOrSplitting_h": 2.2,
            "ventilationClearanceAndGasCheck_h": 0.5,
            "lhdMuckingAt3p5tPerBucket_h": _r((round_mass_t / 3.5) * (160.0 / 3600.0), 2),
            "scalingRockBoltingAndMesh_h": 1.8,
            "wetFiberShotcreteLining75mm_h": 1.0,
        },
        "totalRoundCycle_h": _r(2.2 + 0.5 + (round_mass_t / 3.5) * (160.0 / 3600.0) + 1.8 + 1.0, 2),
        "auxVentilationAirflow_m3_per_s": 12.0,
        "rockBoltPattern_m": [1.2, 1.2],
        "shotcreteThickness_mm": 75.0,
        "monitoredAtmosphereGases": ["O2 (19.5-23.5%)", "CO (<25 ppm)", "NO2 (<3 ppm)", "CH4 (<1.0% LEL alarm)", "H2S (<10 ppm)", "Radon progeny"],
        "regulatoryPointer": "MSHA 30 CFR Part 57 / state underground mine & geotechnical ground-control sign-off mandatory (zero authorization here)",
    }

    return {
        "catalogEquipmentTotal": cat_report["counts"]["equipment_total"],
        "catalogApplicationsTotal": cat_report["counts"]["applications_total"],
        "roster": roster_rows,
        "gapClosures": gap_closures,
        "surfaceQuarryFlowsheet": quarry_flowsheet,
        "undergroundMiningCycle": underground_mining_cycle,
        "maintenanceSchedules": list(FLEET_MAINTENANCE_PROFILES),
    }


def compute_scale_material_costs(scale_doc: dict[str, Any]) -> dict[str, Any]:
    """Compute low/mid/high civil, structural, waterproofing, shoring & MEP material cost rollups for one bunker scale."""
    g = scale_doc["geometry"]
    e = scale_doc["earthworks"]
    s = scale_doc["structuralAndEnvelopeQuantities"]
    hab = scale_doc["habitableCodeGateStudy"]

    area_m2 = float(g["internalFloorArea_m2"])
    # Quantity mapping to MATERIAL_PRICE_REGISTER
    line_specs: list[tuple[str, float]] = [
        ("MAT-CONC-35MPA", float(s["concreteGrossWithWaste_m3"])),
        ("MAT-ADMIX-CRYST", float(s["concreteGrossWithWaste_m3"])),
        ("MAT-REBAR-G60", float(s["rebarConventional_t"])),
        ("MAT-STEEL-STRUCT", float(s["structuralSteelAndEmbeds_t"])),
        ("MAT-HELICAL-ANCHOR", float(s["helicalUpliftAnchorCount"])),
        ("MAT-HDPE-DUAL-2MM", float(s["waterproofingGrossWithWaste_m2"])),
        ("MAT-WATERSTOP-PVC", float(s["waterstopLength_m"])),
        ("MAT-GEOTEXTILE-8OZ", float(s["geotextileFleece_m2"])),
        ("MAT-AGG-NO57-STONE", float(e["drainageStoneVolume_m3"]) * 1.60),  # ~1.6 t/m^3 loose #57 stone
        ("MAT-XPS-INSUL-100MM", float(s["xpsRigidInsulation_m2"])),
        ("MAT-HATCH-WT-STEEL", float(s["accessHatchesCount"])),
        ("MAT-DOOR-BULKHEAD", float(s["blastOrHeavyBulkheadDoorsCount"])),
        ("MAT-SHORING-FORMWORK", float(e["shoringWallFaceArea_m2"]) + float(s["waterproofingNet_m2"]) * 0.65),
        ("MAT-DEWAT-SUMP-DUP", 1.0 if area_m2 <= 150.0 else 2.0),
    ]
    if hab.get("applicable"):
        pwr = hab["emergencyPowerAndWaterSanitation"]
        bess_kwh = float(pwr["lfpBackup72hNominal_kWh"])
        pv_kwp = round(max(6.0, float(pwr["criticalLoadAverage_kW"]) * 3.5), 1)
        line_specs.extend([
            ("MAT-SOLAR-PV-RACK", pv_kwp),
            ("MAT-LFP-BESS-MOD", bess_kwh),
            ("MAT-ERV-DEHUMID-FILT", 1.0 if area_m2 <= 150.0 else 2.0),
        ])
    else:
        # Non-habitable mini utility enclosure: small 2.4 kWp solar + 15 kWh LFP utility backup only
        line_specs.extend([
            ("MAT-SOLAR-PV-RACK", 2.4),
            ("MAT-LFP-BESS-MOD", 15.0),
        ])

    lines: list[dict[str, Any]] = []
    tot_low, tot_mid, tot_high = 0.0, 0.0, 0.0
    for code, qty in line_specs:
        if qty <= 0.0:
            continue
        p = _PRICE_BY_CODE[code]
        lo = qty * float(p["low_USD"])
        md = qty * float(p["mid_USD"])
        hi = qty * float(p["high_USD"])
        tot_low += lo
        tot_mid += md
        tot_high += hi
        lines.append({
            "materialCode": code,
            "name": p["name"],
            "unit": p["unit"],
            "quantity": _r(qty, 2),
            "low_USD": _r(lo, 2),
            "mid_USD": _r(md, 2),
            "high_USD": _r(hi, 2),
        })

    return {
        "scaleId": scale_doc["scaleId"],
        "internalFloorArea_m2": area_m2,
        "currency": "USD_SYNTHETIC_UNQUOTED",
        "quotesObtained": False,
        "totals": {
            "low_USD": _r(tot_low, 2),
            "mid_USD": _r(tot_mid, 2),
            "high_USD": _r(tot_high, 2),
            "midPerM2_USD": _r(tot_mid / area_m2, 2),
        },
        "lines": lines,
    }


def compute_buy_rent_diy_tco(
    scales_by_id: dict[str, dict[str, Any]],
    roster_doc: dict[str, Any],
    *,
    site_counts: tuple[int, ...] = (1, 3, 5, 10),
    shop_labor_usd_per_h: float = 45.0,
) -> dict[str, Any]:
    """Compare Commercial Buy vs. Commercial Rent vs. DIY Open-Hardware Build TCO across scales & multi-site campaigns."""
    roster_by_id = {r["equipmentId"]: r for r in roster_doc["roster"]}
    maint_by_id = {m["equipmentId"]: m for m in FLEET_MAINTENANCE_PROFILES}

    # Core earthmoving + concrete fleet for bunker construction
    earth_fleet = ("OCE-EXC-DEEP-01", "OCE-CTL-01", "OCE-HAUL-01", "OCE-COMP-01")
    quarry_fleet = ("OCE-QUARRY-DRILL-01", "OCE-CRUSH-JAW-01", "OCE-CRUSH-SEC-01", "OCE-SCREEN-WASH-01", "OCE-STACK-CONV-01")

    def _fleet_capex(ids: tuple[str, ...]) -> tuple[float, float, float]:
        comm_buy = sum(float(maint_by_id[eid]["commercialBuy_USD"]) for eid in ids)
        diy_parts = sum(float(roster_by_id[eid]["diySyntheticPartCost_USD"]) for eid in ids)
        diy_hours = sum(float(roster_by_id[eid]["diyShopHoursTotal"]) for eid in ids)
        # DIY build includes parts + shop labor + 18% fasteners/shipping/tooling amortization
        diy_total = diy_parts * 1.18 + diy_hours * shop_labor_usd_per_h
        hourly_om = sum(float(maint_by_id[eid]["wearAndMaint_USD_per_oph"]) + float(maint_by_id[eid]["energy_USD_per_oph"]) for eid in ids)
        return comm_buy, diy_total, hourly_om

    earth_buy_usd, earth_diy_usd, earth_om_h = _fleet_capex(earth_fleet)
    quarry_buy_usd, quarry_diy_usd, quarry_om_h = _fleet_capex(quarry_fleet)
    earth_rent_week = sum(float(maint_by_id[eid]["commercialRentWeek_USD"]) for eid in earth_fleet)
    quarry_rent_week = sum(float(maint_by_id[eid]["commercialRentWeek_USD"]) for eid in quarry_fleet)

    # Operating hours per bunker build by scale (earthmoving + backfill + site prep)
    scale_oph = {
        "MINI_12M2": 32.0,
        "MEDIUM_100M2": 110.0,
        "MANSION_600M2_1L": 340.0,
        "MANSION_600M2_2L": 460.0,
    }

    comparisons: list[dict[str, Any]] = []
    for sid in SCALE_IDS:
        if sid not in scales_by_id:
            continue
        oph_per_site = scale_oph[sid]
        weeks_per_site = max(1, math.ceil(oph_per_site / 40.0))
        include_quarry = sid in ("MANSION_600M2_1L", "MANSION_600M2_2L")
        cap_buy = earth_buy_usd + (quarry_buy_usd if include_quarry else 0.0)
        cap_diy = earth_diy_usd + (quarry_diy_usd if include_quarry else 0.0)
        rent_wk = earth_rent_week + (quarry_rent_week if include_quarry else 0.0)
        om_h = earth_om_h + (quarry_om_h * 0.55 if include_quarry else 0.0)

        campaign_rows: list[dict[str, Any]] = []
        for n in site_counts:
            total_oph = oph_per_site * n
            # Commercial buy: capex + 35% residual salvage credit at end of multi-site campaign + O&M + mob
            buy_net_usd = cap_buy * 0.65 + total_oph * om_h + n * 2400.0
            # Commercial rent: weekly rental + delivery/pickup + fuel/energy & minor wear
            rent_total_usd = n * (weeks_per_site * rent_wk + 2200.0) + total_oph * (om_h * 0.35)
            # DIY open-hardware build: DIY capex + shop tooling startup ($24k) + 25% residual salvage + O&M + mob
            diy_net_usd = (cap_diy + 24000.0) * 0.75 + total_oph * om_h + n * 2400.0
            lowest = min(
                (("RENT_COMMERCIAL", rent_total_usd), ("BUY_COMMERCIAL", buy_net_usd), ("DIY_OPEN_HARDWARE", diy_net_usd)),
                key=lambda x: x[1],
            )[0]
            campaign_rows.append({
                "siteCount": n,
                "totalFleetOperatingHours": _r(total_oph, 1),
                "buyCommercialNetTco_USD": _r(buy_net_usd, 2),
                "rentCommercialTotal_USD": _r(rent_total_usd, 2),
                "diyOpenHardwareNetTco_USD": _r(diy_net_usd, 2),
                "lowestCostPathway": lowest,
            })

        # Exact break-even number of builds where DIY_OPEN_HARDWARE beats RENT_COMMERCIAL
        rent_per_build = weeks_per_site * rent_wk + 2200.0 + oph_per_site * (om_h * 0.35)
        diy_var_per_build = oph_per_site * om_h + 2400.0
        diy_fixed = (cap_diy + 24000.0) * 0.75
        buy_fixed = cap_buy * 0.65
        diy_vs_rent_be = (
            _r(diy_fixed / (rent_per_build - diy_var_per_build), 2)
            if rent_per_build > diy_var_per_build
            else None
        )
        buy_vs_rent_be = (
            _r(buy_fixed / (rent_per_build - diy_var_per_build), 2)
            if rent_per_build > diy_var_per_build
            else None
        )
        comparisons.append({
            "scaleId": sid,
            "fleetScope": "Earthmoving + Mobile Surface Quarry Train" if include_quarry else "Earthmoving Core (EXC-DEEP, CTL, HAUL, COMP)",
            "operatingHoursPerBuild": oph_per_site,
            "weeksPerBuild": weeks_per_site,
            "commercialFleetCapex_USD": _r(cap_buy, 2),
            "diyOpenHardwareCapexInclTooling_USD": _r(cap_diy + 24000.0, 2),
            "diyVsRentBreakevenBuilds": diy_vs_rent_be,
            "buyVsRentBreakevenBuilds": buy_vs_rent_be,
            "campaigns": campaign_rows,
        })

    return {
        "currency": "USD_SYNTHETIC_UNQUOTED",
        "quotesObtained": False,
        "procurementAuthorized": False,
        "shopLaborRate_USD_per_h": shop_labor_usd_per_h,
        "earthmovingCoreSummary": {
            "commercialCapex_USD": _r(earth_buy_usd, 2),
            "diyOpenHardwareCapex_USD": _r(earth_diy_usd, 2),
            "weeklyRental_USD": _r(earth_rent_week, 2),
            "combinedOmAndEnergy_USD_per_h": _r(earth_om_h, 2),
        },
        "surfaceQuarryTrainSummary": {
            "commercialCapex_USD": _r(quarry_buy_usd, 2),
            "diyOpenHardwareCapex_USD": _r(quarry_diy_usd, 2),
            "weeklyRental_USD": _r(quarry_rent_week, 2),
            "combinedOmAndEnergy_USD_per_h": _r(quarry_om_h, 2),
        },
        "scaleComparisons": comparisons,
    }


def evaluate_spoil_saleability(
    scale_doc: dict[str, Any],
    strata_id: str,
    *,
    freight_usd_per_t_km: float = 0.24,
    loading_usd_per_t: float = 2.25,
) -> dict[str, Any]:
    """Compute exact mass-conserving excavated spoil breakdown, sellable %, and 0-100 km NRV curve."""
    if strata_id not in STRATA_PROFILES:
        raise ConfigError(f"unknown strata_id {strata_id!r}; expected one of {STRATA_IDS}")
    if freight_usd_per_t_km < 0.0 or loading_usd_per_t < 0.0:
        raise ConfigError("freight and loading rates must be non-negative")

    sp = STRATA_PROFILES[strata_id]
    frac_sum = (
        sp.topsoil_frac
        + sp.select_structural_fill_frac
        + sp.sand_gravel_frac
        + sp.crushed_stone_bedrock_frac
        + sp.decorative_boulders_frac
        + sp.mineral_specimen_or_ore_frac
        + sp.unsellable_waste_frac
    )
    if abs(frac_sum - 1.0) > 1e-9:
        raise ConfigError(f"strata {strata_id} fractions do not sum to 1.0: {frac_sum}")

    e = scale_doc["earthworks"]
    bank_m3 = float(e["bankExcavationVolume_m3"])
    loose_m3 = bank_m3 * sp.swell_factor
    wet_mass_t = bank_m3 * sp.insitu_wet_density_t_m3
    dry_mass_t = wet_mass_t * (1.0 - sp.moisture_fraction)

    # Gross masses by material fraction
    gross_by_grade = {
        "screened_topsoil": wet_mass_t * sp.topsoil_frac,
        "select_structural_fill": wet_mass_t * sp.select_structural_fill_frac,
        "washed_sand_gravel": wet_mass_t * sp.sand_gravel_frac,
        "crushed_stone_aggregate": wet_mass_t * sp.crushed_stone_bedrock_frac,
        "decorative_boulders": wet_mass_t * sp.decorative_boulders_frac,
        "mineral_specimen_unmilled": wet_mass_t * sp.mineral_specimen_or_ore_frac,
    }
    unsellable_waste_t = wet_mass_t * sp.unsellable_waste_frac

    # On-site internal reuse ("internal sale" avoided import cost):
    # Backfill demand (bank m^3 * insitu wet density) + drainage stone (if crushed stone / gravel present)
    # Note: organic peat/expansive clay (unsellable_waste_t) CANNOT be used as structural backfill!
    backfill_need_t = float(e["backfillBankEquivalent_m3"]) * sp.insitu_wet_density_t_m3
    drainage_need_t = float(e["drainageStoneVolume_m3"]) * 1.60
    reuse_alloc: dict[str, float] = {k: 0.0 for k in gross_by_grade}

    # Priority 1: Use crushed stone or gravel to satisfy on-site #57 drainage stone demand
    rem_drain = drainage_need_t
    for grade in ("crushed_stone_aggregate", "washed_sand_gravel"):
        take = min(rem_drain, gross_by_grade[grade])
        reuse_alloc[grade] += take
        rem_drain -= take

    # Priority 2: Use select structural fill, then topsoil (for final vegetated cover), then sand/gravel/crushed stone for backfill
    rem_fill = backfill_need_t
    for grade in ("select_structural_fill", "screened_topsoil", "washed_sand_gravel", "crushed_stone_aggregate"):
        avail = gross_by_grade[grade] - reuse_alloc[grade]
        take = min(rem_fill, avail)
        reuse_alloc[grade] += take
        rem_fill -= take

    internal_reuse_t = sum(reuse_alloc.values())
    imported_backfill_deficit_t = rem_fill + rem_drain

    # Remaining qualified fractions above on-site reuse are candidates for off-site sale
    sellable_by_grade: list[dict[str, Any]] = []
    sellable_total_t = 0.0
    gross_sellable_fob_low_usd = 0.0
    gross_sellable_fob_mid_usd = 0.0
    gross_sellable_fob_high_usd = 0.0
    for grade, gross_t in gross_by_grade.items():
        rem_t = max(0.0, gross_t - reuse_alloc[grade])
        sellable_total_t += rem_t
        pr = COMMODITY_FOB_PRICES_USD_PER_T[grade]
        val_low = rem_t * float(pr["low_USD_t"])
        val_mid = rem_t * float(pr["mid_USD_t"])
        val_high = rem_t * float(pr["high_USD_t"])
        gross_sellable_fob_low_usd += val_low
        gross_sellable_fob_mid_usd += val_mid
        gross_sellable_fob_high_usd += val_high
        sellable_by_grade.append({
            "gradeId": grade,
            "name": pr["name"],
            "grossExcavated_t": _r(gross_t, 2),
            "onSiteReused_t": _r(reuse_alloc[grade], 2),
            "offSiteSellable_t": _r(rem_t, 2),
            "offSiteSellablePctOfTotal": _r((rem_t / wet_mass_t) * 100.0 if wet_mass_t > 0 else 0.0, 2),
            "fobMidPrice_USD_per_t": pr["mid_USD_t"],
            "grossFobMidValue_USD": _r(val_mid, 2),
        })

    # Exact mass balance verification
    mass_closure_err_t = abs((internal_reuse_t + sellable_total_t + unsellable_waste_t) - wet_mass_t)
    internal_reuse_pct = (internal_reuse_t / wet_mass_t) * 100.0 if wet_mass_t > 0 else 0.0
    sellable_pct = (sellable_total_t / wet_mass_t) * 100.0 if wet_mass_t > 0 else 0.0
    disposal_pct = (unsellable_waste_t / wet_mass_t) * 100.0 if wet_mass_t > 0 else 0.0

    # Processing opex applies to excavated rock/screened fractions; internal reuse avoids delivered import cost!
    internal_avoided_cost_usd = internal_reuse_t * (sp.avoided_import_reuse_usd_per_t - sp.processing_opex_usd_per_t * 0.6)
    disposal_tipping_cost_usd = unsellable_waste_t * (sp.tipping_fee_usd_per_t + loading_usd_per_t)
    # 0-100 km haul-distance Net Realizable Value (NRV) curve for off-site sellable spoil + total combined net
    haul_curve: list[dict[str, Any]] = []
    breakeven_haul_km: float | None = None
    weighted_fob_mid_per_t = (gross_sellable_fob_mid_usd / sellable_total_t) if sellable_total_t > 0 else 0.0
    unit_proc_and_load = sp.processing_opex_usd_per_t + loading_usd_per_t
    if sellable_total_t > 0 and freight_usd_per_t_km > 0:
        margin_at_0 = weighted_fob_mid_per_t - unit_proc_and_load
        if margin_at_0 > 0.0:
            breakeven_haul_km = _r(margin_at_0 / freight_usd_per_t_km, 1)

    for dist_km in HAUL_DISTANCES_KM:
        freight_cost_usd = sellable_total_t * dist_km * freight_usd_per_t_km
        proc_load_usd = sellable_total_t * unit_proc_and_load
        offsite_nrv_low = gross_sellable_fob_low_usd - proc_load_usd - freight_cost_usd
        offsite_nrv_mid = gross_sellable_fob_mid_usd - proc_load_usd - freight_cost_usd
        offsite_nrv_high = gross_sellable_fob_high_usd - proc_load_usd - freight_cost_usd
        # Tipping haul assumed ~20 km average local landfill/clean-fill dump
        tip_haul_usd = unsellable_waste_t * 20.0 * freight_usd_per_t_km
        combined_net_mid_usd = internal_avoided_cost_usd + offsite_nrv_mid - disposal_tipping_cost_usd - tip_haul_usd
        haul_curve.append({
            "haulDistance_km": dist_km,
            "offSiteSellableNrvLow_USD": _r(offsite_nrv_low, 2),
            "offSiteSellableNrvMid_USD": _r(offsite_nrv_mid, 2),
            "offSiteSellableNrvHigh_USD": _r(offsite_nrv_high, 2),
            "offSiteNrvMidPerSellableTonne_USD": _r(offsite_nrv_mid / sellable_total_t if sellable_total_t > 0 else 0.0, 2),
            "combinedNetIncludingInternalReuseAndDisposal_USD": _r(combined_net_mid_usd, 2),
            "offSiteSaleEconomicallyPositive": offsite_nrv_mid > 0.0,
        })

    return {
        "scaleId": scale_doc["scaleId"],
        "strataId": sp.strata_id,
        "strataTitle": sp.title,
        "requiresRockBreakingAndCrushing": sp.requires_rock_breaking_crushing,
        "volumesAndMasses": {
            "inSituBankVolume_m3": _r(bank_m3, 2),
            "swellFactor": sp.swell_factor,
            "looseExcavatedVolume_m3": _r(loose_m3, 2),
            "inSituWetMass_t": _r(wet_mass_t, 2),
            "inSituDryMass_t": _r(dry_mass_t, 2),
            "internalOnSiteReuse_t": _r(internal_reuse_t, 2),
            "internalOnSiteReuse_pct": _r(internal_reuse_pct, 2),
            "offSiteSellable_t": _r(sellable_total_t, 2),
            "offSiteSellable_pct": _r(sellable_pct, 2),
            "disposalTippingWaste_t": _r(unsellable_waste_t, 2),
            "disposalTippingWaste_pct": _r(disposal_pct, 2),
            "importedBackfillDeficit_t": _r(imported_backfill_deficit_t, 2),
            "massConservationError_t": _r(mass_closure_err_t, 6),
            "massConserved": mass_closure_err_t < 1e-6,
        },
        "economicsSummary_USD": {
            "internalReuseAvoidedImportValue_USD": _r(internal_avoided_cost_usd, 2),
            "offSiteGrossFobLow_USD": _r(gross_sellable_fob_low_usd, 2),
            "offSiteGrossFobMid_USD": _r(gross_sellable_fob_mid_usd, 2),
            "offSiteGrossFobHigh_USD": _r(gross_sellable_fob_high_usd, 2),
            "disposalTippingFees_USD": _r(disposal_tipping_cost_usd, 2),
            "weightedFobMid_USD_per_t": _r(weighted_fob_mid_per_t, 2),
            "processingAndLoading_USD_per_t": _r(unit_proc_and_load, 2),
            "offSiteSaleBreakevenHaulDistance_km": breakeven_haul_km,
        },
        "sellableCommodityBreakdown": sellable_by_grade,
        "haulDistanceNrvCurve": haul_curve,
        "geohazardAndExclusionNote": sp.geohazard_exclusion_note,
        "honestMineralIncidenceNote": sp.ore_incidence_honest_note,
    }


def evaluate_all_spoil_combinations(
    scales_by_id: dict[str, dict[str, Any]],
    *,
    strata_ids: tuple[str, ...] = STRATA_IDS,
) -> dict[str, Any]:
    """Evaluate excavated spoil saleability across all requested (scale x strata) combinations."""
    matrix: dict[str, dict[str, Any]] = {}
    for sid, sdoc in scales_by_id.items():
        matrix[sid] = {
            stid: evaluate_spoil_saleability(sdoc, stid)
            for stid in strata_ids
        }
    return {
        "currency": "USD_SYNTHETIC_UNQUOTED",
        "quotesObtained": False,
        "mineralAssayPerformed": False,
        "commodityFobReferencePrices": COMMODITY_FOB_PRICES_USD_PER_T,
        "haulDistancesEvaluated_km": list(HAUL_DISTANCES_KM),
        "matrixByScaleAndStrata": matrix,
        "lawfulSaleChannels": list(LAWFUL_SALE_CHANNELS),
        "complianceGates": list(SPOIL_COMPLIANCE_GATES),
    }


__all__ = [
    "COMMODITY_FOB_PRICES_USD_PER_T",
    "FLEET_MAINTENANCE_PROFILES",
    "HAUL_DISTANCES_KM",
    "LAWFUL_SALE_CHANNELS",
    "MATERIAL_PRICE_REGISTER",
    "SPOIL_COMPLIANCE_GATES",
    "STRATA_IDS",
    "STRATA_PROFILES",
    "compute_buy_rent_diy_tco",
    "compute_scale_material_costs",
    "evaluate_all_spoil_combinations",
    "evaluate_equipment_roster_and_closures",
    "evaluate_spoil_saleability",
]
