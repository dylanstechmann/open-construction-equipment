# SPDX-License-Identifier: Apache-2.0
"""ACMS-01 Supply Chain, Material Logistics & Equipment-to-Build Studio (Offline).

Builds a deterministic, concept-only supply-chain and equipment-bootstrap bundle
grounded in ``projects/acms01/`` (DD03, DD04, DD06, architecture-v1, P-1 plan),
``projects/bunker01/construction/fleet-register.csv``, ``hardware/ctl01/``,
``hardware/catalog/equipment-database.json``, ``safety.py``, and
``firmware/ctl01/command_gate.hpp``.

Renders ``docs/acms-supply-equipment.html`` with six interactive offline
visualizations (Visuals 1-6), zero external URLs/CDNs, pure ASCII, and an exact
SHA-256-pinned Content-Security-Policy header.

Every numeric claim remains labeled (``target``, ``assumption``, ``TBD``,
``arithmetic pin``, ``simulated``, or ``cited``), evidence grades stay C/D only,
all 12 ACMS gates remain ``unsigned``, ``BUNKER-01`` stays non-habitable, and
overall compliance verdict remains ``DOES NOT SERVE``.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

from .acms_alignment import ACMS_MACHINE_CATALOG, BUILDING_GEOMETRY, CARTRIDGE_CATALOG
from .acms_corpus import (
    ConfigError,
    CorpusError,
    discover_root,
    load_gates,
)
from .acms_hardware import (
    ACMS_HARDWARE_PACKAGES,
    calculate_acms_hardware_analysis,
    has_screen_budget_exceedance,
    load_acms_hardware_input,
)
from .acms_io import (
    atomic_write_bytes,
    docs_href,
    escape_ascii_html,
    html_mismatch_detail,
    resolve_confined_file,
    safe_inline_json,
    validate_html_out_path,
)
from .bom import summarize_bom
from .bunker import FleetEntry, load_fleet_register
from .equipment_catalog import (
    CATALOG_DATABASE_REL,
    build_equipment_catalog_report,
    load_equipment_database,
)

SUPPLY_HTML_REL = "docs/acms-supply-equipment.html"
HTML_REL = SUPPLY_HTML_REL
VERDICT = "DOES NOT SERVE"

BUNKER_FLEET_REL = "projects/bunker01/construction/fleet-register.csv"
SAFETY_PY_REL = "src/open_construction_equipment/safety.py"
COMMAND_GATE_HPP_REL = "firmware/ctl01/command_gate.hpp"

USGS_BANNER = "PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION"

# Visual 1: Coordinate-free US geological/industrial provinces (USGS MCS 2025 context).
# Pairwise-disjoint schematic slots (>=12 px gaps) in 0 0 860 448; primary_materials
# is derived programmatically from DD03_MATERIALS[*]["province_ids"] below.
_US_MINERAL_PROVINCE_SPECS: tuple[dict[str, object], ...] = (
    {
        "id": "PROV-MIDWEST-LIME",
        "name": "Midwest Limestone, Cement & Rail Hub",
        "region": "Upper/Central Midwest archetype",
        "usgs_context": "84 Mt US cement output, 99 US plants, 22% import reliance (USGS MCS 2025)",
        "svg_x": 352,
        "svg_y": 110,
        "svg_w": 160,
        "svg_h": 100,
        "color": "#d8ceb8",
    },
    {
        "id": "PROV-SILICA-SAND",
        "name": "Upper Midwest & Texas Silica / Spec Sand",
        "region": "Great Lakes / Central Plains archetype",
        "usgs_context": "890 Mt US construction sand & gravel; washed ASR-tested spec sand is #2 bottleneck",
        "svg_x": 186,
        "svg_y": 60,
        "svg_w": 150,
        "svg_h": 92,
        "color": "#efe2b8",
    },
    {
        "id": "PROV-KAOLIN-SE",
        "name": "Georgia / South Carolina & Midwest Kaolin",
        "region": "Southeastern Coastal Plain archetype",
        "usgs_context": "Abundant US kaolinitic clay enabling 800 degC flash-calcined LC3 binder",
        "svg_x": 544,
        "svg_y": 220,
        "svg_w": 140,
        "svg_h": 96,
        "color": "#e5d1c5",
    },
    {
        "id": "PROV-EAF-STEEL",
        "name": "Great Lakes / Midwest / South EAF Steel Belt",
        "region": "Industrial scrap-melt corridor",
        "usgs_context": "81 Mt US raw steel, 72% electric arc furnace (EAF) scrap route (USGS MCS 2025)",
        "svg_x": 528,
        "svg_y": 72,
        "svg_w": 150,
        "svg_h": 96,
        "color": "#cdd9e4",
    },
    {
        "id": "PROV-CU-PORPHYRY",
        "name": "AZ / UT / NM / MT Copper Porphyry Belt",
        "region": "Interior West / Basin & Range archetype",
        "usgs_context": "1.1 Mt US recoverable copper; SX-EW & refining capacity is #3 bottleneck",
        "svg_x": 36,
        "svg_y": 184,
        "svg_w": 134,
        "svg_h": 110,
        "color": "#e8c8b7",
    },
    {
        "id": "PROV-GYPSUM",
        "name": "IA / TX / Midwest Natural & FGD Gypsum",
        "region": "Midcontinent gypsum belt",
        "usgs_context": "High US supply of natural & FGD gypsum for 5% kiln grind + board",
        "svg_x": 186,
        "svg_y": 166,
        "svg_w": 150,
        "svg_h": 96,
        "color": "#e3e8da",
    },
    {
        "id": "PROV-GULF-POLY",
        "name": "Gulf Coast Petrochemical Polymer Corridor",
        "region": "Gulf Coast industrial archetype",
        "usgs_context": "Resin polymerization & extrusion for PEX-a, PP-R, PVC, foam, sealants",
        "svg_x": 352,
        "svg_y": 276,
        "svg_w": 178,
        "svg_h": 82,
        "color": "#f1dfcb",
    },
    {
        "id": "PROV-TIMBER-PNW-SE",
        "name": "Pacific NW & Southeast Engineered Timber",
        "region": "Forest-product corridor archetype",
        "usgs_context": "Kiln-dried laminated CLT/glulam timber; biogenic reusable interior/floor stock",
        "svg_x": 36,
        "svg_y": 60,
        "svg_w": 134,
        "svg_h": 110,
        "color": "#cfe3d2",
    },
    {
        "id": "PROV-AL-IMPORT",
        "name": "Coastal Bauxite / Alumina Import Corridors",
        "region": "Deepwater port & smelter corridors",
        "usgs_context": "0.67 Mt US primary Al, 47% import reliance (USGS MCS 2025); 95% scrap-recyclable",
        "svg_x": 696,
        "svg_y": 72,
        "svg_w": 128,
        "svg_h": 132,
        "color": "#d6dfe8",
    },
)

SCALE_BOTTLENECKS: tuple[dict[str, object], ...] = (
    {
        "rank": 1,
        "id": "BN-01",
        "title": "Clinker Kiln Capacity",
        "metric": "~1.6 Mt/yr clinker at 100k homes/yr (~2% US capacity); 1-2 new kiln lines needed",
        "lead_time": "Multi-year permitting & build lead",
        "epistemic_label": "arithmetic pin / cited",
    },
    {
        "rank": 2,
        "id": "BN-02",
        "title": "Washed, ASR-Tested Specification Sand",
        "metric": "~15.8 Mt/yr aggregate at 100k/yr; local reactive stone & manufactured sand energy",
        "lead_time": "Regional petrography & wash-plant capex",
        "epistemic_label": "assumption / TBD",
    },
    {
        "rank": 3,
        "id": "BN-03",
        "title": "Copper Refining & Wire/Tube Drawing",
        "metric": "~15 kt/yr copper at 100k/yr vs 1.1 Mt US mine output; tight at 10k/yr regionally",
        "lead_time": "Smelter/SX-EW & drawing bottlenecks",
        "epistemic_label": "cited / arithmetic pin",
    },
    {
        "rank": 4,
        "id": "BN-04",
        "title": "Mainline Rail Path Capacity",
        "metric": "0.9-1.1 unit trains/day (10k/yr) to 8.6-11.0 unit trains/day (100k/yr), 1,500 m sidings",
        "lead_time": "Class I siding slots & dispatch priority",
        "epistemic_label": "arithmetic pin / TBD",
    },
    {
        "rank": 5,
        "id": "BN-05",
        "title": "Certified Plant & Machine Technicians",
        "metric": "Kiln refractory, potline chemistry, WPS/PQR weld qual, geotech/mix sign-off, recovery",
        "lead_time": "Human qualification & retention",
        "epistemic_label": "assumption",
    },
)

# All 17 DD03 Building Materials (DD03 s4.1)
DD03_MATERIALS: tuple[dict[str, object], ...] = (
    {
        "id": "DD03-ST-01",
        "name": "Blended concrete, 45-60 MPa",
        "group": "Structure",
        "province_id": "PROV-MIDWEST-LIME",
        "province_ids": ["PROV-MIDWEST-LIME", "PROV-SILICA-SAND", "PROV-KAOLIN-SE"],
        "us_output": "84 Mt/yr cement; 890 Mt/yr sand & gravel (USGS MCS 2025)",
        "import_reliance": "22% cement imports; aggregate local",
        "energy_gj_t": "0.7-1.2",
        "energy_mid_gj_t": 0.95,
        "automation_1_5": 3,
        "bottleneck_rank": 1,
        "house_mass_t": "176-235 t concrete (24-32 t binder)",
        "recycle_or_sub": "Down-cycled to graded aggregate; substitute steel frame",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-ST-02",
        "name": "Rebar, ASTM A615 Gr. 60 or B500",
        "group": "Structure",
        "province_id": "PROV-EAF-STEEL",
        "us_output": "81 Mt/yr raw steel (72% EAF scrap, USGS MCS 2025)",
        "import_reliance": "High scrap domestic base (70% recycled assumption)",
        "energy_gj_t": "8-15",
        "energy_mid_gj_t": 11.5,
        "automation_1_5": 3,
        "bottleneck_rank": 5,
        "house_mass_t": "9-16 t",
        "recycle_or_sub": "90%+ recycled; substitute basalt or steel fiber",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-ST-03",
        "name": "Structural steel, ASTM A992",
        "group": "Structure",
        "province_id": "PROV-EAF-STEEL",
        "us_output": "81 Mt/yr raw steel (72% EAF)",
        "import_reliance": "Low-moderate; domestic EAF mills",
        "energy_gj_t": "15-25",
        "energy_mid_gj_t": 20.0,
        "automation_1_5": 2,
        "bottleneck_rank": 4,
        "house_mass_t": "3-6 t",
        "recycle_or_sub": "90%+ recycled; substitute glulam/CLT",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-ST-04",
        "name": "Aluminum 6063-T6",
        "group": "Structure",
        "province_id": "PROV-AL-IMPORT",
        "us_output": "0.67 Mt/yr primary US output (USGS MCS 2025)",
        "import_reliance": "47% net import reliance (bauxite/alumina)",
        "energy_gj_t": "55-170",
        "energy_mid_gj_t": 112.5,
        "automation_1_5": 2,
        "bottleneck_rank": 3,
        "house_mass_t": "0.4-0.9 t",
        "recycle_or_sub": "95% recycled at 5% energy; substitute PVC or steel",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-EN-01",
        "name": "Mineral wool, rock or slag",
        "group": "Envelope",
        "province_id": "PROV-EAF-STEEL",
        "us_output": "High US supply (basalt & EAF/blast slag)",
        "import_reliance": "Low; regional melt-fiberize lines",
        "energy_gj_t": "15-25",
        "energy_mid_gj_t": 20.0,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "3.5-6.5 t",
        "recycle_or_sub": "Re-meltable; substitute cellulose or foam",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-EN-02",
        "name": "PIR or XPS foam",
        "group": "Envelope",
        "province_id": "PROV-GULF-POLY",
        "us_output": "Moderate petrochemical polymer supply",
        "import_reliance": "Low; Gulf Coast feedstock",
        "energy_gj_t": "70-95",
        "energy_mid_gj_t": 82.5,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "0.5-1.2 t",
        "recycle_or_sub": "Energy recovery only; substitute mineral wool",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-EN-03",
        "name": "Soda-lime flat glass, coated",
        "group": "Envelope",
        "province_id": "PROV-SILICA-SAND",
        "us_output": "Very high US silica sand base",
        "import_reliance": "Low; domestic float glass lines",
        "energy_gj_t": "15-25",
        "energy_mid_gj_t": 20.0,
        "automation_1_5": 3,
        "bottleneck_rank": 2,
        "house_mass_t": "2.0-3.5 t",
        "recycle_or_sub": "Recyclable cullet; substitute polycarbonate",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-EN-04",
        "name": "Fiber cement board",
        "group": "Envelope",
        "province_id": "PROV-MIDWEST-LIME",
        "us_output": "Very high (cement, cellulose, silica sand)",
        "import_reliance": "Low; Hatschek autoclave regional plants",
        "energy_gj_t": "5-8",
        "energy_mid_gj_t": 6.5,
        "automation_1_5": 2,
        "bottleneck_rank": 1,
        "house_mass_t": "5-8 t (incl. 12 mm wall skin)",
        "recycle_or_sub": "Down-cycled fill; substitute brick or metal panel",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-UT-01",
        "name": "Copper tube and conductor",
        "group": "Utilities",
        "province_id": "PROV-CU-PORPHYRY",
        "us_output": "1.1 Mt/yr recoverable US copper (USGS MCS 2025)",
        "import_reliance": "Moderate; refining & drawing tight at scale",
        "energy_gj_t": "45-70",
        "energy_mid_gj_t": 57.5,
        "automation_1_5": 2,
        "bottleneck_rank": 3,
        "house_mass_t": "0.10-0.20 t (100-200 kg)",
        "recycle_or_sub": "100% recyclable (40% assumed scrap); sub PEX or Al",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "DD03-UT-03",
        "name": "PEX-a and PP-R pipe",
        "group": "Utilities",
        "province_id": "PROV-GULF-POLY",
        "us_output": "High US polymer extrusion output",
        "import_reliance": "Low",
        "energy_gj_t": "65-85",
        "energy_mid_gj_t": 75.0,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "0.15-0.30 t (150-300 kg)",
        "recycle_or_sub": "PP-R recyclable, PEX mostly not; sub copper",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-UT-04",
        "name": "PVC and PP drainage",
        "group": "Utilities",
        "province_id": "PROV-GULF-POLY",
        "us_output": "High US chlor-alkali / petrochemical pipe supply",
        "import_reliance": "Low",
        "energy_gj_t": "50-65",
        "energy_mid_gj_t": 57.5,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "0.25-0.45 t (250-450 kg)",
        "recycle_or_sub": "PVC difficult, PP easy; substitute cast iron",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-UT-05",
        "name": "Galvanized steel duct",
        "group": "Utilities",
        "province_id": "PROV-EAF-STEEL",
        "us_output": "High US coated coil / roll-form supply",
        "import_reliance": "Low-moderate",
        "energy_gj_t": "22-30",
        "energy_mid_gj_t": 26.0,
        "automation_1_5": 3,
        "bottleneck_rank": 4,
        "house_mass_t": "0.10-0.20 t (100-200 kg)",
        "recycle_or_sub": "Recyclable; substitute fiberglass duct board",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-IN-01",
        "name": "Gypsum board and plaster",
        "group": "Interiors",
        "province_id": "PROV-GYPSUM",
        "us_output": "Very high natural & FGD gypsum supply",
        "import_reliance": "Low",
        "energy_gj_t": "3-5",
        "energy_mid_gj_t": 4.0,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "8-14 t",
        "recycle_or_sub": "Recyclable; substitute fiber cement",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-IN-02",
        "name": "Porcelain and stone",
        "group": "Interiors",
        "province_id": "PROV-KAOLIN-SE",
        "us_output": "High US kaolin/feldspar/quarry stone supply",
        "import_reliance": "Moderate for finished tile; domestic raw clay",
        "energy_gj_t": "6-12",
        "energy_mid_gj_t": 9.0,
        "automation_1_5": 3,
        "bottleneck_rank": 5,
        "house_mass_t": "3-6 t",
        "recycle_or_sub": "Down-cycled; substitute sheet goods",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-IN-03",
        "name": "Engineered timber, CLT",
        "group": "Interiors",
        "province_id": "PROV-TIMBER-PNW-SE",
        "us_output": "Moderate forest-belt CLT / glulam capacity",
        "import_reliance": "Low-moderate (North American softwood)",
        "energy_gj_t": "2-6",
        "energy_mid_gj_t": 4.0,
        "automation_1_5": 2,
        "bottleneck_rank": 4,
        "house_mass_t": "Included in F1 joinery/floor cassettes",
        "recycle_or_sub": "Reusable, biogenic; substitute steel",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-SE-01",
        "name": "Silicone and MS-polymer sealant",
        "group": "Sealants & Coatings",
        "province_id": "PROV-GULF-POLY",
        "us_output": "Moderate specialty chemical synthesis",
        "import_reliance": "Moderate",
        "energy_gj_t": "80-120",
        "energy_mid_gj_t": 100.0,
        "automation_1_5": 3,
        "bottleneck_rank": 5,
        "house_mass_t": "0.15-0.35 t (joint share)",
        "recycle_or_sub": "Not recyclable; substitute dry EPDM gaskets",
        "epistemic_label": "assumption",
    },
    {
        "id": "DD03-SE-02",
        "name": "Silicate and acrylic coatings",
        "group": "Sealants & Coatings",
        "province_id": "PROV-GULF-POLY",
        "us_output": "High silicate & acrylic resin supply",
        "import_reliance": "Low",
        "energy_gj_t": "5-60",
        "energy_mid_gj_t": 32.5,
        "automation_1_5": 2,
        "bottleneck_rank": 5,
        "house_mass_t": "0.15-0.35 t (coating share)",
        "recycle_or_sub": "Low recyclability; substitute integral pigment",
        "epistemic_label": "assumption",
    },
)

# Normalize province_ids on all 17 DD03 materials and derive province primary_materials programmatically
# so Visual 1 map highlights, province counts, and filtered table rows stay 100% consistent.
DD03_MATERIALS = tuple(
    {
        **m,
        "province_ids": list(m["province_ids"]) if "province_ids" in m else [str(m["province_id"])],
    }
    for m in DD03_MATERIALS
)

US_MINERAL_PROVINCES: tuple[dict[str, object], ...] = tuple(
    {
        **p,
        "primary_materials": [
            str(m["id"])
            for m in DD03_MATERIALS
            if str(p["id"]) in m["province_ids"]
        ],
    }
    for p in _US_MINERAL_PROVINCE_SPECS
)

# Visual 2: Build scales, binder systems, and pit-to-site chain stages
BUILD_SCALES: tuple[dict[str, object], ...] = (
    {
        "id": "V0",
        "label": "V0 Demo House (107 net / 125 gross m2)",
        "mode": "unit",
        "homes_per_day": 1.0,
        "concrete_t_per_home": 175.0,
        "total_mass_t_per_home": 230.0,
        "binder_t_per_home": 23.3,
        "aggregate_t_per_home": 131.3,
        "water_m3_per_home": 21.0,
        "energy_mwh_per_home": 203.0,
        "epistemic_label": "arithmetic pin / assumption",
    },
    {
        "id": "V1",
        "label": "V1 Repeat House (132 net / 150 gross m2)",
        "mode": "unit",
        "homes_per_day": 1.0,
        "concrete_t_per_home": 210.0,
        "total_mass_t_per_home": 275.0,
        "binder_t_per_home": 29.5,
        "aggregate_t_per_home": 157.5,
        "water_m3_per_home": 25.0,
        "energy_mwh_per_home": 243.0,
        "epistemic_label": "arithmetic pin / assumption",
    },
    {
        "id": "V2",
        "label": "V2 Mansion (536+200 net / 600 gross m2)",
        "mode": "unit",
        "homes_per_day": 1.0,
        "concrete_t_per_home": 576.0,
        "total_mass_t_per_home": 800.0,
        "binder_t_per_home": 78.5,
        "aggregate_t_per_home": 432.0,
        "water_m3_per_home": 100.0,
        "energy_mwh_per_home": 972.0,
        "epistemic_label": "arithmetic pin / assumption",
    },
    {
        "id": "10K_YR",
        "label": "10,000 homes/yr District (40 homes/day, 250 d/yr)",
        "mode": "program",
        "homes_per_day": 40.0,
        "concrete_t_per_home": 210.0,
        "total_mass_t_per_home": 275.0,
        "binder_t_per_home": 29.5,
        "aggregate_t_per_home": 157.5,
        "water_m3_per_home": 25.0,
        "energy_mwh_per_home": 243.0,
        "epistemic_label": "arithmetic pin (DD03 s5)",
    },
    {
        "id": "100K_YR",
        "label": "100,000 homes/yr National (400 homes/day, 250 d/yr)",
        "mode": "program",
        "homes_per_day": 400.0,
        "concrete_t_per_home": 210.0,
        "total_mass_t_per_home": 275.0,
        "binder_t_per_home": 29.5,
        "aggregate_t_per_home": 157.5,
        "water_m3_per_home": 25.0,
        "energy_mwh_per_home": 243.0,
        "epistemic_label": "arithmetic pin (DD03 s5)",
    },
)

# DD03 s5 pins 27.0 MW kiln thermal load (270 MW at 100k/yr) to 650 t/day blended
# clinker (55% of 1,180 t/day cement), NOT pure 95% OPC. Anchor kiln_thermal_factor=1.00
# to OPC_SLAG (55% clinker) so OPC (0.95/0.55 ~= 1.73), LC3 (50% clinker + 800 degC
# clay calciner ~= 1.07), and GEOPOLYMER (~= 0.43) scale without double-discounting.
BINDER_SYSTEMS: tuple[dict[str, object], ...] = (
    {
        "id": "OPC",
        "label": "Pure OPC (Reference)",
        "clinker_fraction": 0.95,
        "gwp_t_per_t_binder": 0.90,
        "strength_28d_mpa": "45-60 MPa at 0.45 w/b",
        "kiln_thermal_factor": 1.73,
        "verdict": "Baseline; too carbon-heavy to scale (99 US plants, 22% imports)",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "OPC_SLAG",
        "label": "OPC + 30-50% Slag / Fly Ash",
        "clinker_fraction": 0.55,
        "gwp_t_per_t_binder": 0.55,
        "strength_28d_mpa": "35-50 MPa, slower early gain",
        "kiln_thermal_factor": 1.00,
        "verdict": "Preferred where slag is local; fly ash declining as coal retires",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "LC3",
        "label": "LC3 (Calcined Clay Limestone, 50% Clinker)",
        "clinker_fraction": 0.50,
        "gwp_t_per_t_binder": 0.425,
        "strength_28d_mpa": "40-45 MPa",
        "kiln_thermal_factor": 1.07,
        "verdict": "Best abundance-to-carbon compromise (Scrivener et al., 2018); 800 degC calciner",
        "epistemic_label": "cited / target",
    },
    {
        "id": "GEOPOLYMER",
        "label": "Geopolymer (Alkali-Activated)",
        "clinker_fraction": 0.05,
        "gwp_t_per_t_binder": 0.30,
        "strength_28d_mpa": "40-70 MPa (heat cure often needed)",
        "kiln_thermal_factor": 0.43,
        "verdict": "Pilot only, not baseline; shrinkage, efflorescence, sodium silicate constrained",
        "epistemic_label": "cited / assumption",
    },
)

SUPPLY_CONTRADICTIONS: tuple[dict[str, object], ...] = (
    {
        "id": "SUP-C01",
        "severity": "HIGH",
        "title": "20 t v1/DD04 site truck limit vs. 25 t DD03 assumption (+64% exact / +62% rounded truckloads)",
        "dd03_basis": "Exact 8,400 / 25 = 336 trucks/day at 10k/yr (3,360/day at 100k/yr); DD03 rounds to ~340/day (3,400/day)",
        "v1_dd04_basis": "550 trucks/day at 10k/yr (5,500/day at 100k/yr) using full 275 t house mass / 20 t site limit",
        "delta_summary": "+64% exact (336 -> 550 trucks/day at 10k/yr; +62% vs. DD03 rounded ~340/day)",
        "acms_refs": ["DD03 s5", "DD04 s4.9", "DD04-IF-08", "architecture-v1 s4"],
        "epistemic_label": "arithmetic pin",
        "resolution": "Either raise site stabilized gate axle/gross limit to 25 t for bulk container trucks or size site gate scheduling for 550+ moves/day at 10k/yr.",
    },
    {
        "id": "SUP-C02",
        "severity": "MEDIUM",
        "title": "Unit train demand: 1.1 vs. 0.9 trains/day (275 t full house vs. 210 t concrete)",
        "dd03_basis": "0.84 -> 0.9 unit trains/day at 10k/yr (8.4 -> 8.6 at 100k/yr) on 210 t concrete midpoint only",
        "v1_dd04_basis": "1.10 unit trains/day at 10k/yr (11.0 at 100k/yr) on full 275 t house mass (10,000 t 100-car unit train)",
        "delta_summary": "+22% to +31% rail tonnage when steel, cassettes, finishes & MEP pods ride the hub",
        "acms_refs": ["DD03 s4.3", "DD03 s5", "ACMS-IF-003..006"],
        "epistemic_label": "arithmetic pin",
        "resolution": "Size S2 1,500 m siding dwell and Class I rail path slots on full 275 t/house kit mass (1.1 trains/day per 10k/yr), not concrete-only mass.",
    },
    {
        "id": "SUP-C03",
        "severity": "MEDIUM",
        "title": "420 t '2-day site buffer' equals ~1.5x an entire 150 m2 house mass (235-315 t)",
        "dd03_basis": "DD03 s5: ~420 t buffer (~40 container moves) for a 2-day site staging buffer",
        "v1_dd04_basis": "150 m2 V1 house total mass is 235-315 t (midpoint 275 t); 420 t / 275 t = 1.53x full house",
        "delta_summary": "~1.5x full house mass staged on a 0.4 ha pad; 40 container moves exceed typical 30 x 12 m buffer capacity",
        "acms_refs": ["DD03 s4.3", "DD03 s5", "DD04 s4.4", "K13"],
        "epistemic_label": "arithmetic pin",
        "resolution": "Clarify whether 420 t is a multi-pad cluster buffer or a 1.5-house overrun; align K13 buffer starvation telemetry with 30 x 12 m covered pad limits.",
    },
)

PIT_TO_SITE_STAGES: tuple[dict[str, object], ...] = (
    {
        "stage": "S1",
        "name": "Mines, Quarries & Processing Plants",
        "distance": "<= 80 km to hub",
        "assets": "Autonomous drills, 40 t battery haulers, 2 km conveyor, crushers, 800 degC calciner, 1,450 degC kiln, EAF/SX-EW/polymer",
        "buffers": "3-day cement stock, 5-day aggregate stock, second kiln containment",
        "gate": "ACMS-G1",
    },
    {
        "stage": "S2",
        "name": "Regional Bulk Storage & Kitting Hub",
        "distance": "<= 8 km to mainline rail",
        "assets": "Six 1,200 t silos (7,200 t), 10,000 t dehumidified barn (35-45% RH), 2,000-slot AS/RS, 1,500 m siding, spreaders",
        "buffers": "FIFO lot-to-kit trace, 72 h min S2->S3 cure hold",
        "gate": "ACMS-G1",
    },
    {
        "stage": "S3",
        "name": "Unit Train & Autonomous Last-Mile Haul",
        "distance": "Mainline rail + <= 120 km last-mile",
        "assets": "100-car unit trains (10,000 t), container corner castings, 20 t/25 t autonomous tractors, 30 min booked gate slot",
        "buffers": "Surge truck plan for rail dwell; reverse-haul empty leg eliminated",
        "gate": "ACMS-G1 / ACMS-G3",
    },
    {
        "stage": "S4",
        "name": "Near-Site Prefab Hall & Build Site Buffer",
        "distance": "<= 45 min prefab shuttle -> build cell",
        "assets": "Prefab panel/pod hall, 30 x 12 m covered buffer, MC-11 edge batcher (30 t silo, 2 m3 washout), 18 x 14 m cell, MC-10 microgrid",
        "buffers": "420 t (~40 moves, SUP-C03) / 480-1,720 kWh dual-bank energy buffer",
        "gate": "ACMS-G3..G4C",
    },
    {
        "stage": "S5",
        "name": "Cluster Depot, Store, Refurb & Reverse Haul",
        "distance": "Per 5,000 m2 cluster / 50,000 m2 region",
        "assets": "Cluster depot (>=20 m2), cluster store (120 m2, 10% cassette spares + N+1 robot), central refurb shop (600 m2), 20 L waste dock",
        "buffers": "12-mo wear spares, 99% fill target, element passports to S1 melt/fill",
        "gate": "ACMS-G7",
    },
)

# Visual 4: 39 Equipment/Plant/Facility Classes (11 Tier A + 17 Tier B + 11 Tier C) + 10 P-1 Verification Rigs
EQUIPMENT_MATRIX_CLASSES: tuple[dict[str, object], ...] = (
    # --- Tier A: 11 OCE Workshop-Buildable Heavy / Modular Classes ---
    {
        "id": "EQ-A01",
        "name": "Earthmoving & Utility Carrier (OCE-CTL-01 / DD04-MC-02)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "OCE-CTL-01",
        "bunker_bf": ["BF-001"],
        "contradictions": ["ENG-C01", "ENG-C02", "ENG-C05", "ENG-C10"],
        "spec_summary": "3.4 x 1.5 x 1.95 m (CTL-01, 500 kg ROC, 96V/30kWh) vs DD04-MC-02 (900 kg, 45kWh)",
        "epistemic_label": "target / assumption",
    },
    {
        "id": "EQ-A02",
        "name": "Electric Mini-Excavator Concept (OCE-EXC-01)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "OCE-EXC-01",
        "bunker_bf": ["BF-002"],
        "contradictions": ["ENG-C02"],
        "spec_summary": "4.2 x 1.65 x 2.35 m; utility trenching & cut-and-cover excavation slot",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-A03",
        "name": "Electric Site Hauler Concept (OCE-HAUL-01)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "OCE-HAUL-01",
        "bunker_bf": ["BF-003"],
        "contradictions": ["ENG-C02", "SUP-C01"],
        "spec_summary": "3.1 x 1.55 x 1.65 m; site spoil & bulk aggregate shuttle",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-A04",
        "name": "Electric Backfill Compactor Concept (OCE-COMP-01)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "OCE-COMP-01",
        "bunker_bf": ["BF-004"],
        "contradictions": [],
        "spec_summary": "2.1 x 1.15 x 1.35 m; pad & trench compaction (V3 cover)",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-A05",
        "name": "Electric Survey Positioning Rover (OCE-ROVER-01)",
        "tier": "Tier A",
        "stage": "S4A / S4B",
        "oce_catalog_id": "OCE-ROVER-01",
        "bunker_bf": ["BF-006"],
        "contradictions": [],
        "spec_summary": "1.1 x 0.85 x 1.45 m (1.39 m diag); datum/as-built ground proxy",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-A06",
        "name": "CTL-01 Quick-Attach Implement Suite (7 Attachments)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "OCE-ATT-BUCKET",
        "oce_catalog_group": [
            "OCE-ATT-BUCKET", "OCE-ATT-FORKS", "OCE-ATT-AUGER", "OCE-ATT-GRAPPLE",
            "OCE-ATT-BOXBLADE", "OCE-ATT-TRENCHER", "OCE-ATT-MULCHER",
        ],
        "bunker_bf": ["BF-001"],
        "contradictions": ["ENG-C01"],
        "spec_summary": "Bucket, Forks, Auger, Grapple, Boxblade, Trencher, Mulcher (needs aux hyd circuit)",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-A07",
        "name": "Portal 3D Concrete Printer Gantry (ACMS-PRINTER-01 / DD04-MC-03)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "ACMS-PRINTER-01",
        "bunker_bf": ["BF-005"],
        "contradictions": ["ENG-C02", "ENG-C06"],
        "spec_summary": "6.0 x 3.0 x 4.0 m compact cell (or 24x50x10 m); 30 kW, +/-3 mm, 1.2 m/s",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-A08",
        "name": "Edge Batcher / Mixer / Pump Skid (ACMS-BATCHER-01 / DD04-MC-11)",
        "tier": "Tier A",
        "stage": "S4A",
        "oce_catalog_id": "ACMS-BATCHER-01",
        "bunker_bf": ["BF-005"],
        "contradictions": ["SUP-C03"],
        "spec_summary": "4.2 x 2.2 x 3.6 m; 30 t silo, 3 m3 water, 2 m3 washout, 45 kW, 20 m3/h",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-A09",
        "name": "Autonomous Cassette / Module Carrier (ACMS-CARRIER-01 / DD04-MC-06)",
        "tier": "Tier A",
        "stage": "S3 / S4A",
        "oce_catalog_id": "ACMS-CARRIER-01",
        "bunker_bf": ["BF-003"],
        "contradictions": ["ENG-C02", "SUP-C01"],
        "spec_summary": "14.0 x 2.5 x 1.1 m; 8 t payload, 8 km/h (2.22 m/s), +/-15 mm dock",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-A10",
        "name": "Resident M2 Gallery Mobile Manipulator (ACMS-CRAWLER-M2 / DD06-FLT-002)",
        "tier": "Tier A",
        "stage": "S5",
        "oce_catalog_id": "ACMS-CRAWLER-M2",
        "bunker_bf": ["BF-006"],
        "contradictions": ["ENG-C03", "ENG-C06", "ENG-C07", "ENG-C10"],
        "spec_summary": "1.10 x 0.70 x 1.45 m (1.304 m diag); 80-150 kg, 8 kg arm vs 20 kg module gap",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-A11",
        "name": "Gallery Overhead Rail Arm (ACMS-RAIL-ARM-01 / DD06-FLT-005)",
        "tier": "Tier A",
        "stage": "S5",
        "oce_catalog_id": "ACMS-RAIL-ARM-01",
        "bunker_bf": [],
        "contradictions": ["ENG-C03", "ENG-C04"],
        "spec_summary": "3.2 x 1.2 x 2.1 m; 100 kg capacity, 1.1 m reach, M8 rail anchors 150 kg",
        "epistemic_label": "target",
    },
    # --- Tier B: 17 Precision Robotics / Mechatronics & Building Modules ---
    {
        "id": "EQ-B01",
        "name": "Survey & Inspection Drone (DD04-MC-01)",
        "tier": "Tier B",
        "stage": "S4A",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-006"],
        "contradictions": [],
        "spec_summary": "0.9 x 0.9 x 0.35 m; 25 kg, 3 kg payload, 5 mm GSD @ 25 m, 0.6 kWh",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B02",
        "name": "Rebar & Mesh Cage Layer Robot (DD04-MC-04)",
        "tier": "Tier B",
        "stage": "S4A",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "4.2 x 2.1 x 2.8 m; 3.2 m reach, 60 kg payload, +/-5 mm, 20 kWh",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B03",
        "name": "Cassette & Pod Crane (DD04-MC-05)",
        "tier": "Tier B",
        "stage": "S4A",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C02"],
        "spec_summary": "12.0 x 3.0 x 4.0 m; 22 m reach, 6.5 t @ 14 m, +/-8 mm, 60 kWh, slew interlock",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B04",
        "name": "Blind-Mate Connector Robot (DD04-MC-07)",
        "tier": "Tier B",
        "stage": "S4A / S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C05", "ENG-C08"],
        "spec_summary": "1.6 x 0.9 x 1.9 m (1.836 m diag > 1.80 m turn); 50 kg, +/-1 mm, 12 kWh",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B05",
        "name": "Interior & Envelope Finishing Robot (DD04-MC-08)",
        "tier": "Tier B",
        "stage": "S4A / S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C05"],
        "spec_summary": "1.4 x 0.9 x 2.1 m (0 mm ceiling margin at 2.10 m); 30 kg, +/-0.5 mm, 8 kWh",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B06",
        "name": "MEP Commissioning & Decay Test Cart (DD04-MC-09)",
        "tier": "Tier B",
        "stage": "S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C05"],
        "spec_summary": "2.4 x 1.3 x 1.8 m (1.30 m > 1.20 m door; 2.729 m diag); 250 kg, 6 kWh",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B07",
        "name": "Dual-Bank Site Microgrid Power Unit (DD04-MC-10)",
        "tier": "Tier B",
        "stage": "S4A / S4B",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-007"],
        "contradictions": ["ENG-C10"],
        "spec_summary": "6.0 x 2.4 x 2.6 m; 150-500 kW gen + 480-1,720 kWh LFP (4h reserve + 2h shave)",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B08",
        "name": "S4B Fit-Out Cart (MC-12)",
        "tier": "Tier B",
        "stage": "S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C09"],
        "spec_summary": "Joinery, door cassettes & F1/F2 finish delivery; dimensions/mass TBD",
        "epistemic_label": "TBD",
    },
    {
        "id": "EQ-B09",
        "name": "S4B Builder & Final Cleaning Robot (MC-13)",
        "tier": "Tier B",
        "stage": "S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C09"],
        "spec_summary": "CLEAN-1 / CLEAN-2 autonomous wet/vacuum cleaning; dimensions/mass TBD",
        "epistemic_label": "TBD",
    },
    {
        "id": "EQ-B10",
        "name": "S4B Snag & Quality Imaging Cart (MC-14)",
        "tier": "Tier B",
        "stage": "S4B",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C09"],
        "spec_summary": "Pre-CO snag scan & F1/F2 surface verification; dimensions/mass TBD",
        "epistemic_label": "TBD",
    },
    {
        "id": "EQ-B11",
        "name": "Fixed Multi-Modality Sensor Node (DD06-FLT-001)",
        "tier": "Tier B",
        "stage": "S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "1 per 2 cassettes; thermal/acoustic/vibration/flow/pressure/gas/moisture/vision",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B12",
        "name": "Wall & Ceiling Rail/Vacuum Climber (DD06-FLT-003)",
        "tier": "Tier B",
        "stage": "S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "1 per 5,000 m2; 20 kg payload, M8 rail/anchor support (150 kg pull)",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B13",
        "name": "Facade & Roof Tethered Inspection Drone (DD06-FLT-004)",
        "tier": "Tier B",
        "stage": "S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "1 per 10,000 m2; 15 min flight / tethered dock, thermal/sealant survey",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B14",
        "name": "Drain & Vent Pipe Crawler (DD06-FLT-006)",
        "tier": "Tier B",
        "stage": "S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C09"],
        "spec_summary": "DN 100-400, 150 m tether; mismatches 40-75 mm branch drain manifolds (-25..-60 mm)",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B15",
        "name": "6-Slot Robotic Tool Magazine & HEPA Extractor (DD06-FLT-007)",
        "tier": "Tier B",
        "stage": "S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "30 s tool change; brush, spray, vacuum, torque, cutter, imaging + 20 L waste dock",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B16",
        "name": "1,250 kg SAC-1 Roof Hatch Hoist & Bay Gantry",
        "tier": "Tier B",
        "stage": "S4A / S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C03", "ENG-C04"],
        "spec_summary": "Handles 0.85 t planks (68% rating) through 1.3x2.5 m hatch & 250 kg plant cells",
        "epistemic_label": "target",
    },
    {
        "id": "EQ-B17",
        "name": "PLr d / PLr c Safety Perception & Interlock Architecture (SF0/SF1)",
        "tier": "Tier B",
        "stage": "S4A / S5",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-008"],
        "contradictions": ["ENG-C01", "ENG-C02"],
        "spec_summary": "<=100 ms stop in 1.35 m zone (1.20 m usable); CY-23 signed envelope + hardwired E-stop",
        "epistemic_label": "target / TBD",
    },
    # --- Tier C: 11 Heavy Mining / Continuous Process / Rail Partner Classes ---
    {
        "id": "EQ-C01",
        "name": "Autonomous Quarry Face Mapper & Drill Rig (DD03-STEP-01)",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "Partner heavy mining class; unmanned bench mapping & blast-hole drilling",
        "epistemic_label": "assumption / partner",
    },
    {
        "id": "EQ-C02",
        "name": "40 t Battery Quarry Hauler & 2 km Overland Conveyor",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "Quarry-to-crusher haulage <= 80 km to regional hub",
        "epistemic_label": "assumption / partner",
    },
    {
        "id": "EQ-C03",
        "name": "Aggregate Crushing, Washing & ASR Spec-Sand Classifier",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "75% of concrete mass; produces washed ASR-tested specification sand (#2 bottleneck)",
        "epistemic_label": "assumption / TBD",
    },
    {
        "id": "EQ-C04",
        "name": "800 degC Clay Flash-Calciner & 1,450 degC Cement Kiln (XRF/XRD)",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "27-270 MW thermal load; 50% clinker LC3 target (#1 scale bottleneck)",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "EQ-C05",
        "name": "EAF Scrap Steel Melt Shop & Automated Rebar Roll/Bend Line",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "70% recycled feedstock; produces pre-bent cages & A992 structural steel",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "EQ-C06",
        "name": "Copper SX-EW Refinery, Aluminum Extruder & Polymer Pelletizer",
        "tier": "Tier C",
        "stage": "S1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "Cu tube/bus (#3 bottleneck), 6063-T6 profiles (47% Al import reliance), PEX/PVC/PP",
        "epistemic_label": "cited / assumption",
    },
    {
        "id": "EQ-C07",
        "name": "Regional Hub Bulk Silos (6 x 1,200 t) & Dehumidified Barn (10,000 t)",
        "tier": "Tier C",
        "stage": "S2",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["SUP-C02", "SUP-C03"],
        "spec_summary": "35-45% RH slab-heated aggregate barn, dust-vented silos, 3-5 day buffers",
        "epistemic_label": "assumption",
    },
    {
        "id": "EQ-C08",
        "name": "Hub 2,000-Slot AS/RS & Container Corner-Casting Spreader Yard",
        "tier": "Tier C",
        "stage": "S2",
        "oce_catalog_id": "OCE-MPG-01",
        "bunker_bf": [],
        "contradictions": ["SUP-C02"],
        "spec_summary": "OCE-MPG-01 shuttle/lift architecture scaled for 20 ft ISO kit containers & spreaders",
        "epistemic_label": "target / concept",
    },
    {
        "id": "EQ-C09",
        "name": "100-Car Unit Train Consist & 1,500 m Mainline Rail Siding",
        "tier": "Tier C",
        "stage": "S3",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["SUP-C02"],
        "spec_summary": "25 t axle load, 10,000 t payload; 0.9-1.1 trains/day (10k/yr) (#4 bottleneck)",
        "epistemic_label": "assumption / TBD",
    },
    {
        "id": "EQ-C10",
        "name": "Autonomous Last-Mile Heavy Tractor (<= 120 km Corridor)",
        "tier": "Tier C",
        "stage": "S3 / S4A",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C02", "SUP-C01"],
        "spec_summary": "20 t v1/DD04 limit vs 25 t DD03 assumption; 15 km/h site speed, 30 min gate slot",
        "epistemic_label": "assumption",
    },
    {
        "id": "EQ-C11",
        "name": "Near-Site Prefab Panel/Pod Factory (<= 45 min) & 600 m2 Central Refurb Shop",
        "tier": "Tier C",
        "stage": "S4 / S5",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["SUP-C03"],
        "spec_summary": "40,000 m2 factory @ 100k/yr context + 600 m2 per 50,000 m2 closed-shell refurb shop",
        "epistemic_label": "target / assumption",
    },
)

P1_VERIFICATION_RIGS: tuple[dict[str, object], ...] = (
    {
        "id": "P1-T1",
        "name": "T1 Coupler Endurance Bench (6 Keyed Families, 1,000 Cycles Each)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C08"],
        "spec_summary": "3 m steel bench, 0.35 MPa, <=120 N, <=20 mL leak; USD 90k-150k (ACMS-G2)",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T2",
        "name": "T2 Mock Gallery Bay (1.35 m Pinch, 250 kg Gantry, 20,000 Shutter Cycles)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C03", "ENG-C04", "ENG-C06"],
        "spec_summary": "6x1.8x2.1 m frame, 100 M2 passages <=5 N, p95 <=15 min; USD 160k-260k (ACMS-G2)",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T3",
        "name": "T3 Metrology Pad & 8-Pillar Laser Tracker Trial (50 Cassette Joints)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-006"],
        "contradictions": [],
        "spec_summary": "12x18 m pad, 20 mm nav -> 5 mm joint closure, 100% refusal >12 mm; USD 60k-95k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T4",
        "name": "T4 Seeded-Fault Trial & PLr d Downhill Stop Matrix",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-008"],
        "contradictions": ["ENG-C02"],
        "spec_summary": "200 faults (>=0.9 recall, <=10% FP), <=100 ms stop in 1.20 m clear; USD 70k-110k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T5",
        "name": "T5 Structural 312 mm Wall Coupon (3 x 3 m, 1.5x Pump Pressure)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-005"],
        "contradictions": ["ENG-C06"],
        "spec_summary": "250 mm printed shell + 50 mm cavity + 12 mm skin, 0.58 t/m2 +/-5%; USD 110k-180k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T6",
        "name": "T6 Fire Furnace Rig (60-Min Shutter & 90-Min 11x20 kg Battery Enclosure)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": ["ENG-C09"],
        "spec_summary": "3x3 m furnace after 20k cycles, outward vent & A2L detector; USD 90k-140k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T7",
        "name": "T7 Rear-Stab Panel Cartridge Type-Test & AIC Withstand Rig",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-007"],
        "contradictions": [],
        "spec_summary": "IEC 61439-2 / UL 67 temp-rise, 10 kA (V0-V3) / 25 kA (V4) AIC; USD 45k-75k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T8",
        "name": "T8 Plank, 1.3 x 2.5 m Hatch & 1,250 kg Hoist Rig (100 Seat Cycles)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": [],
        "contradictions": [],
        "spec_summary": "0.85 t plank <=30 deg entry, 5 mm seat, 24 kg/m2 + 250 kg load; USD 80k-120k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T9",
        "name": "T9 Batch, Pump & Washout Trial (30 t Silo Mock, 45 kW, 2 m3 Washout)",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-005"],
        "contradictions": [],
        "spec_summary": "600 mm lifts @ 1.5x 0.35 MPa, pH 6.5-8.5, zero segregation >25 mm; USD 70k-110k",
        "epistemic_label": "target",
    },
    {
        "id": "P1-T10",
        "name": "T10 Two-Machine Closed-Zone Coordination & Pinch Recovery Rig",
        "tier": "P-1 Rig",
        "stage": "P-1",
        "oce_catalog_id": None,
        "bunker_bf": ["BF-008"],
        "contradictions": ["ENG-C07"],
        "spec_summary": "1.35 m pinch, 2 s lease expiry, <=30 s deadlock, <=10 min recovery; USD 120k-200k",
        "epistemic_label": "target",
    },
)

# Visual 5: Bootstrap targets from OCE-CTL-01 & OCE-MPG-01 shop tooling + shared parts.
# The 5 live catalog targets (ACMS-PRINTER-01, ACMS-BATCHER-01, ACMS-CARRIER-01,
# ACMS-CRAWLER-M2, ACMS-RAIL-ARM-01) derive tool_ids and part_ids EXCLUSIVELY from
# hardware/catalog/equipment-database.json; static tools/parts apply only to the 4
# non-catalog concept targets below and are validated against live catalog IDs.
BOOTSTRAP_TARGETS: tuple[dict[str, object], ...] = (
    {
        "target_id": "ACMS-PRINTER-01",
        "label": "ACMS-PRINTER-01 (MC-03 Gantry)",
        "source_precedents": ["OCE-CTL-01", "OCE-MPG-01"],
    },
    {
        "target_id": "ACMS-BATCHER-01",
        "label": "ACMS-BATCHER-01 (MC-11 Batcher)",
        "source_precedents": ["OCE-CTL-01", "OCE-MPG-01"],
    },
    {
        "target_id": "ACMS-CARRIER-01",
        "label": "ACMS-CARRIER-01 (MC-06 Carrier)",
        "source_precedents": ["OCE-CTL-01"],
    },
    {
        "target_id": "ACMS-CRAWLER-M2",
        "label": "ACMS-CRAWLER-M2 (M2 / FLT-002)",
        "source_precedents": ["OCE-CTL-01", "OCE-MPG-01"],
    },
    {
        "target_id": "ACMS-RAIL-ARM-01",
        "label": "ACMS-RAIL-ARM-01 (FLT-005 Rail Arm)",
        "source_precedents": ["OCE-MPG-01"],
    },
    {
        "target_id": "DD04-MC-10",
        "label": "MC-10 Dual-Bank Site Microgrid",
        "source_precedents": ["OCE-CTL-01", "BUNKER-01"],
        "tools": [
            "TOOL-PLASMA-LASER", "TOOL-PRESS-BRAKE", "TOOL-MIG-TIG-300A",
            "TOOL-HV-INSULATION", "TOOL-ELECTRONICS-BENCH", "TOOL-CONCRETE-FORMWORK",
        ],
        "parts": [
            "PART-STEEL-HSS-COL", "PART-STEEL-CHASSIS-DECK", "PART-ELC-INV-96V",
            "PART-BAT-LFP-PACK", "PART-CTL-PLC-OPEN", "PART-SAF-ESTOP-CHAIN",
            "PART-FASTENER-STRUCT-KIT", "PART-RC-SHELL-SEG",
        ],
    },
    {
        "target_id": "S2-ASRS-SPREADER",
        "label": "S2 Hub AS/RS & Container Spreader",
        "source_precedents": ["OCE-MPG-01"],
        "tools": [
            "TOOL-BANDSAW", "TOOL-PLASMA-LASER", "TOOL-MIG-TIG-300A", "TOOL-MAG-DRILL",
            "TOOL-GANTRY-HOIST", "TOOL-SLEW-PRESS", "TOOL-CONCRETE-FORMWORK",
        ],
        "parts": [
            "PART-STEEL-HSS-COL", "PART-STEEL-CHASSIS-DECK", "PART-CHAIN-80-DRIVE",
            "PART-GUIDE-UHMWPE-RAIL", "PART-LATCH-MECH-DROP", "PART-ELC-MOTOR-15KW",
            "PART-ELC-MOTOR-2KW", "PART-SHEAVE-2TO1-KIT", "PART-CW-STEEL-BALLAST",
            "PART-CTL-PLC-OPEN", "PART-SEN-LIMIT-PROX", "PART-SAF-ESTOP-CHAIN", "PART-FASTENER-STRUCT-KIT",
        ],
    },
    {
        "target_id": "SAC1-HOIST-1250",
        "label": "1,250 kg SAC-1 Roof Hatch Hoist",
        "source_precedents": ["OCE-MPG-01", "BUNKER-01"],
        "tools": [
            "TOOL-BANDSAW", "TOOL-MIG-TIG-300A", "TOOL-MAG-DRILL",
            "TOOL-LINE-BORE-MILL", "TOOL-GANTRY-HOIST", "TOOL-DYNAMIC-BALANCER",
        ],
        "parts": [
            "PART-STEEL-HSS-COL", "PART-CHAIN-80-DRIVE", "PART-LATCH-MECH-DROP",
            "PART-ELC-MOTOR-5KW", "PART-SHEAVE-2TO1-KIT", "PART-CW-STEEL-BALLAST",
            "PART-SEN-LIMIT-PROX", "PART-SAF-ESTOP-CHAIN", "PART-FASTENER-STRUCT-KIT",
        ],
    },
    {
        "target_id": "P1-RIGS-T1-T10",
        "label": "P-1 Verification Rigs (T1-T10)",
        "source_precedents": ["OCE-CTL-01", "OCE-MPG-01", "BUNKER-01"],
        "tools": [
            "TOOL-BANDSAW", "TOOL-PLASMA-LASER", "TOOL-PRESS-BRAKE", "TOOL-MIG-TIG-300A",
            "TOOL-MAG-DRILL", "TOOL-LINE-BORE-MILL", "TOOL-CNC-ROUTER-MILL", "TOOL-HYD-FLUSH-CRIMP",
            "TOOL-HV-INSULATION", "TOOL-3D-PRINTER", "TOOL-ELECTRONICS-BENCH",
            "TOOL-CONCRETE-FORMWORK", "TOOL-EXCAVATION-SHORING",
        ],
        "parts": [
            "PART-STEEL-HSS-COL", "PART-STEEL-CHASSIS-DECK", "PART-STEEL-SHELL-LIGHT",
            "PART-STEEL-WEAR-EDGE", "PART-QA-COUPLER-PLATE", "PART-HYD-PUMP-10KW",
            "PART-HYD-CYL-HEAVY", "PART-HYD-VALVE-HOLD", "PART-HYD-HOSE-KIT",
            "PART-HYD-MOTOR-AUX", "PART-GUIDE-UHMWPE-RAIL", "PART-LATCH-MECH-DROP",
            "PART-ELC-INV-96V", "PART-BAT-LFP-PACK", "PART-TRACK-MODULE",
            "PART-CTL-PLC-OPEN", "PART-SEN-LIMIT-PROX", "PART-SAF-ESTOP-CHAIN",
            "PART-FASTENER-STRUCT-KIT", "PART-RC-SHELL-SEG",
        ],
    },
)

# Visual 6: True-scale 2D metric envelope & turning-circle comparator derived from
# shared acms_alignment.ACMS_MACHINE_CATALOG, CARTRIDGE_CATALOG, and BUILDING_GEOMETRY.
_ACMS_MACHINES_BY_ID = {str(m["id"]): m for m in ACMS_MACHINE_CATALOG}
_ACMS_CARTRIDGES_BY_ID = {str(c["id"]): c for c in CARTRIDGE_CATALOG}


def _env_entry(
    *,
    entry_id: str,
    label: str,
    scope: str,
    length_m: float,
    width_m: float,
    height_m: float,
    indoor_target: bool,
    contradiction_refs: list[str],
    note: str,
    color: str,
) -> dict[str, object]:
    return {
        "id": entry_id,
        "label": label,
        "scope": scope,
        "length_m": round(float(length_m), 4),
        "width_m": round(float(width_m), 4),
        "height_m": round(float(height_m), 4),
        "diagonal_m": round(math.hypot(float(length_m), float(width_m)), 4),
        "indoor_target": indoor_target,
        "contradiction_refs": contradiction_refs,
        "note": note,
        "color": color,
    }


ENVELOPE_MACHINES: tuple[dict[str, object], ...] = (
    _env_entry(
        entry_id="ACMS-CRAWLER-M2",
        label="ACMS-CRAWLER-M2 (M2 / FLT-002)",
        scope="Indoor S5",
        length_m=float(_ACMS_MACHINES_BY_ID["M2"]["length_m"]),
        width_m=float(_ACMS_MACHINES_BY_ID["M2"]["width_m"]),
        height_m=1.45,
        indoor_target=True,
        contradiction_refs=["ENG-C03", "ENG-C06", "ENG-C07"],
        note="Fits 1.20 m door & 1.35 m pinch straight; 1.304 m diag fails 1.20 m ACC-006 turn, fits 1.80 m turn node.",
        color="#245a3d",
    ),
    _env_entry(
        entry_id="OCE-ROVER-01",
        label="OCE-ROVER-01 (Survey Proxy)",
        scope="Indoor / Site",
        length_m=1.10,
        width_m=0.85,
        height_m=1.45,
        indoor_target=True,
        contradiction_refs=[],
        note="Fits 1.20 m door, 1.35 m pinch, 1.80 m turn node (1.390 m diag) & 2.10 m ceiling.",
        color="#244b6d",
    ),
    _env_entry(
        entry_id="DD04-MC-07",
        label="DD04-MC-07 (Connector Robot)",
        scope="Indoor S4A/S4B",
        length_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-07"]["length_m"]),
        width_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-07"]["width_m"]),
        height_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-07"]["height_m"]),
        indoor_target=True,
        contradiction_refs=["ENG-C05"],
        note="1.836 m diagonal exceeds 1.80 m gallery turn node (-0.036 m).",
        color="#7d560f",
    ),
    _env_entry(
        entry_id="DD04-MC-08",
        label="DD04-MC-08 (Finishing Robot)",
        scope="Indoor S4A/S4B",
        length_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-08"]["length_m"]),
        width_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-08"]["width_m"]),
        height_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-08"]["height_m"]),
        indoor_target=True,
        contradiction_refs=["ENG-C05"],
        note="2.10 m height leaves 0 mm margin under 2.10 m gallery ceiling.",
        color="#9b3a24",
    ),
    _env_entry(
        entry_id="DD04-MC-09",
        label="DD04-MC-09 (Commissioning Cart)",
        scope="Indoor S4B",
        length_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-09"]["length_m"]),
        width_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-09"]["width_m"]),
        height_m=float(_ACMS_MACHINES_BY_ID["DD04-MC-09"]["height_m"]),
        indoor_target=True,
        contradiction_refs=["ENG-C05"],
        note="1.30 m width fails 1.20 m service door (-0.10 m); 2.729 m diag fails 1.80 m turn.",
        color="#9b3a24",
    ),
    _env_entry(
        entry_id="OCE-CTL-01",
        label="OCE-CTL-01 (Exterior Carrier)",
        scope="Exterior S4A",
        length_m=3.40,
        width_m=1.50,
        height_m=1.95,
        indoor_target=False,
        contradiction_refs=["ENG-C01", "ENG-C02"],
        note="1.50 m width exceeds 1.20 m door & 1.35 m pinch; exterior pre-enclosure only.",
        color="#565d53",
    ),
    _env_entry(
        entry_id="ACMS-RAIL-ARM-01",
        label="ACMS-RAIL-ARM-01 (Overhead Rail)",
        scope="Gallery S5",
        length_m=3.20,
        width_m=1.20,
        height_m=round(float(BUILDING_GEOMETRY["gallery_clear_height_mm"]) / 1000.0, 4),
        indoor_target=True,
        contradiction_refs=["ENG-C04"],
        note="Anchored overhead rail bay (2.10 m stanchion frame); clashes with 2.10 m CT-02/06.",
        color="#6a4c93",
    ),
    _env_entry(
        entry_id="DD02-CT-02-06",
        label="DD02-CT-02 / CT-06 (Tall Cartridges)",
        scope="Gallery Bay",
        length_m=round(float(_ACMS_CARTRIDGES_BY_ID["DD02-CT-02"]["width_mm"]) / 1000.0, 4),
        width_m=round(float(_ACMS_CARTRIDGES_BY_ID["DD02-CT-02"]["depth_mm"]) / 1000.0, 4),
        height_m=round(float(_ACMS_CARTRIDGES_BY_ID["DD02-CT-02"]["height_mm"]) / 1000.0, 4),
        indoor_target=True,
        contradiction_refs=["ENG-C04", "ENG-C06"],
        note="2.10 m height -> 2,125 mm bay opening + 150-350 mm hoist stack clashes 2.10 m ceiling.",
        color="#9b3a24",
    ),
)

BUILDING_THRESHOLDS: dict[str, float] = {
    "service_door_width_m": round(float(BUILDING_GEOMETRY["service_door_width_mm"]) / 1000.0, 4),
    "service_door_height_m": round(float(BUILDING_GEOMETRY["service_door_height_mm"]) / 1000.0, 4),
    "gallery_pinch_width_m": round(float(BUILDING_GEOMETRY["gallery_pinch_width_mm"]) / 1000.0, 4),
    "gallery_primary_turn_m": round(float(BUILDING_GEOMETRY["gallery_primary_width_mm"]) / 1000.0, 4),
    "gallery_terminal_width_m": round(float(BUILDING_GEOMETRY["gallery_terminal_width_mm"]) / 1000.0, 4),
    "gallery_ceiling_height_m": round(float(BUILDING_GEOMETRY["gallery_clear_height_mm"]) / 1000.0, 4),
    "acc006_legacy_turn_m": round(float(BUILDING_GEOMETRY["acc006_turn_spec_mm"]) / 1000.0, 4),
}


def _resolve_confined_file(resolved_root: Path, rel_path: str) -> Path:
    path = resolve_confined_file(resolved_root, rel_path, missing_ok=False)
    assert path is not None
    return path


def _normalize_bunker_fleet(entries: tuple[FleetEntry, ...] | list[dict[str, str]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in entries:
        if isinstance(item, FleetEntry):
            rows.append({
                "fleetId": item.fleet_id,
                "role": item.role,
                "platformOrSystem": item.platform_or_system,
                "availability": item.availability,
                "intendedFutureWorkPackages": ";".join(item.intended_work_packages),
            })
        else:
            rows.append({
                "fleetId": str(item.get("fleetId", "")).strip(),
                "role": str(item.get("role", "")).strip(),
                "platformOrSystem": str(item.get("platformOrSystem", "")).strip(),
                "availability": str(item.get("availability", "")).strip(),
                "intendedFutureWorkPackages": str(item.get("intendedFutureWorkPackages", "")).strip(),
            })
    return rows


def _load_bunker_fleet(resolved: Path) -> list[dict[str, str]]:
    path = _resolve_confined_file(resolved, BUNKER_FLEET_REL)
    return _normalize_bunker_fleet(load_fleet_register(path))


def _build_supply_flow_matrix() -> list[dict[str, object]]:
    """Precompute deterministic pit-to-site throughput matrix across build scales & binders."""
    rows: list[dict[str, object]] = []
    for scale in BUILD_SCALES:
        hpd = float(scale["homes_per_day"])
        conc_t_day = round(hpd * float(scale["concrete_t_per_home"]), 1)
        total_t_day = round(hpd * float(scale["total_mass_t_per_home"]), 1)
        agg_t_day = round(hpd * float(scale["aggregate_t_per_home"]), 1)
        water_m3_day = round(hpd * float(scale["water_m3_per_home"]), 1)
        trucks_dd03_25t = round(conc_t_day / 25.0, 1)
        trucks_v1_20t = round(total_t_day / 20.0, 1)
        trains_concrete = round(conc_t_day / 10000.0, 2)
        trains_full = round(total_t_day / 10000.0, 2)
        for binder in BINDER_SYSTEMS:
            binder_t_day = round(hpd * float(scale["binder_t_per_home"]), 1)
            clinker_t_day = round(binder_t_day * float(binder["clinker_fraction"]), 1)
            binder_co2_t_day = round(binder_t_day * float(binder["gwp_t_per_t_binder"]), 1)
            # DD03 s5 pins 27.0 MW (270 MW at 100k/yr) to 1,180 t/day blended binder
            # (650 t/day clinker = 55% OPC_SLAG, kiln_thermal_factor=1.00).
            kiln_mw = round(
                27.0 * (binder_t_day / 1180.0) * float(binder["kiln_thermal_factor"]),
                1 if scale["mode"] == "program" else 2,
            )
            elec_mw = round(6.0 * (conc_t_day / 8400.0), 2)
            rows.append({
                "scale_id": scale["id"],
                "scale_mode": scale["mode"],
                "binder_id": binder["id"],
                "homes_per_day": hpd,
                "total_mass_t_per_home": float(scale["total_mass_t_per_home"]),
                "concrete_t_day": conc_t_day,
                "total_mass_t_day": total_t_day,
                "binder_t_day": binder_t_day,
                "clinker_t_day": clinker_t_day,
                "aggregate_t_day": agg_t_day,
                "water_m3_day": water_m3_day,
                "binder_co2_t_day": binder_co2_t_day,
                "kiln_thermal_mw": kiln_mw,
                "plant_elec_mw": elec_mw,
                "trucks_dd03_25t_concrete": trucks_dd03_25t,
                "trucks_v1_20t_full": trucks_v1_20t,
                "trains_concrete_10kt": trains_concrete,
                "trains_full_10kt": trains_full,
            })
    return rows


def _build_live_bootstrap_graph(
    resolved: Path,
    *,
    equipment_database: dict[str, Any] | None = None,
    equipment_catalog_report: dict[str, Any] | None = None,
) -> dict[str, object]:
    """Build Visual 5 live from hardware/catalog/equipment-database.json."""
    if equipment_database is None:
        db_path = _resolve_confined_file(resolved, CATALOG_DATABASE_REL)
        db = load_equipment_database(db_path)
    else:
        db = equipment_database
    report = build_equipment_catalog_report(db) if equipment_catalog_report is None else equipment_catalog_report
    counts = report.get("counts", {})

    tools_raw = list(db.get("tooling_catalog", []))
    parts_raw = list(db.get("shared_parts", []))
    eq_raw = list(db.get("equipment", []))
    eq_by_id = {str(e["equipment_id"]): e for e in eq_raw}
    live_tool_ids = {str(t["tooling_id"]) for t in tools_raw}
    live_part_ids = {str(p["part_id"]) for p in parts_raw}

    # Verify safety.py & command_gate.hpp live presence through confined file helper
    safety_present = resolve_confined_file(resolved, SAFETY_PY_REL, missing_ok=True) is not None
    cmd_gate_present = resolve_confined_file(resolved, COMMAND_GATE_HPP_REL, missing_ok=True) is not None

    # Live tool counts & totals
    total_tool_footprint_m2 = round(sum(float(t.get("footprint_m2", 0.0)) for t in tools_raw), 2)
    total_tool_power_kw = round(sum(float(t.get("power_kw", 0.0)) for t in tools_raw), 2)

    tools_list = [
        {
            "tooling_id": str(t["tooling_id"]),
            "name": str(t["name"]),
            "category": str(t["category"]),
            "footprint_m2": float(t["footprint_m2"]),
            "power_kw": float(t["power_kw"]),
        }
        for t in tools_raw
    ]

    # Count how many catalog equipment items use each shared part and each tool
    part_live_users: dict[str, list[str]] = {str(p["part_id"]): [] for p in parts_raw}
    tool_live_users: dict[str, list[str]] = {str(t["tooling_id"]): [] for t in tools_raw}
    for eq in eq_raw:
        eid = str(eq["equipment_id"])
        for u in eq.get("part_usages", []):
            pid = str(u["part_id"])
            if int(u.get("quantity", 0)) > 0 and pid in part_live_users and eid not in part_live_users[pid]:
                part_live_users[pid].append(eid)
        for tid in eq.get("fabrication", {}).get("shop_tooling", []):
            t_str = str(tid)
            if t_str in tool_live_users and eid not in tool_live_users[t_str]:
                tool_live_users[t_str].append(eid)

    parts_list = [
        {
            "part_id": str(p["part_id"]),
            "name": str(p["name"]),
            "subsystem_family": str(p["subsystem_family"]),
            "material_id": str(p["material_id"]),
            "make_buy": str(p["make_buy"]),
            "unit_mass_kg": float(p["unit_mass_kg"]),
            "live_catalog_users": part_live_users.get(str(p["part_id"]), []),
        }
        for p in parts_raw
    ]

    # Map targets dynamically: when live_eq exists in equipment-database.json, derive
    # tool_ids and part_ids EXCLUSIVELY from the live catalog (zero phantom edges).
    targets_out: list[dict[str, object]] = []
    covered_tools_raw: set[str] = set()
    covered_parts_raw: set[str] = set()
    for tgt in BOOTSTRAP_TARGETS:
        tid = str(tgt["target_id"])
        live_eq = eq_by_id.get(tid)
        if live_eq is not None:
            merged_tools = sorted({str(x) for x in live_eq.get("fabrication", {}).get("shop_tooling", [])})
            merged_parts = sorted({
                str(u["part_id"])
                for u in live_eq.get("part_usages", [])
                if int(u.get("quantity", 0)) > 0
            })
            catalog_status = str(live_eq.get("modeling_status", "modeled_concept"))
            in_live_catalog = True
        else:
            merged_tools = sorted({str(x) for x in tgt.get("tools", ())})
            merged_parts = sorted({str(x) for x in tgt.get("parts", ())})
            catalog_status = "net-new (pending catalog)" if tid.startswith("ACMS-") else "concept_target"
            in_live_catalog = False
        covered_tools_raw.update(merged_tools)
        covered_parts_raw.update(merged_parts)
        targets_out.append({
            "target_id": tid,
            "label": str(tgt["label"]),
            "source_precedents": list(tgt["source_precedents"]),
            "in_live_catalog": in_live_catalog,
            "catalog_status": catalog_status,
            "tool_ids": merged_tools,
            "part_ids": merged_parts,
            "tool_count": len(merged_tools),
            "part_count": len(merged_parts),
        })

    covered_tools = covered_tools_raw & live_tool_ids
    covered_parts = covered_parts_raw & live_part_ids
    uncovered_tool_ids = sorted(live_tool_ids - covered_tools)
    unknown_tool_ids = sorted(covered_tools_raw - live_tool_ids)
    uncovered_part_ids = sorted(live_part_ids - covered_parts)
    unknown_part_ids = sorted(covered_parts_raw - live_part_ids)

    for t in tools_list:
        t["live_catalog_users"] = tool_live_users.get(t["tooling_id"], [])
        t["bootstrapped_targets"] = [x["target_id"] for x in targets_out if t["tooling_id"] in x["tool_ids"]]
    for p in parts_list:
        p["bootstrapped_targets"] = [x["target_id"] for x in targets_out if p["part_id"] in x["part_ids"]]

    return {
        "catalog_path": CATALOG_DATABASE_REL,
        "live_equipment_count": int(counts.get("equipment_total", len(eq_raw))),
        "live_equipment_ids": [str(e["equipment_id"]) for e in eq_raw],
        "live_equipment_status": {str(e["equipment_id"]): str(e["modeling_status"]) for e in eq_raw},
        "live_applications_count": int(counts.get("applications_total", sum(len(e.get("applications", [])) for e in eq_raw))),
        "tooling_count": len(tools_list),
        "shared_part_count": len(parts_list),
        "covered_tool_count": len(covered_tools),
        "covered_part_count": len(covered_parts),
        "uncovered_tool_ids": uncovered_tool_ids,
        "unknown_tool_ids": unknown_tool_ids,
        "uncovered_part_ids": uncovered_part_ids,
        "unknown_part_ids": unknown_part_ids,
        "total_shop_footprint_m2": total_tool_footprint_m2,
        "total_shop_power_kw": total_tool_power_kw,
        "safety_py_present": safety_present,
        "command_gate_hpp_present": cmd_gate_present,
        "software_safety_artifacts": [
            {
                "id": "OCE-SF1-PY",
                "path": SAFETY_PY_REL,
                "present": safety_present,
                "role": "4-state / 17-reason SafetySupervisor supervisory gate parity",
            },
            {
                "id": "OCE-CTL01-HPP",
                "path": COMMAND_GATE_HPP_REL,
                "present": cmd_gate_present,
                "role": "C++17 host CommandGate simulation-only reference",
            },
        ],
        "tools": tools_list,
        "shared_parts": parts_list,
        "targets": targets_out,
    }


def _build_tier_a_hardware_summaries(root: Path) -> dict[str, dict[str, object]]:
    out: dict[str, dict[str, object]] = {}
    for spec in ACMS_HARDWARE_PACKAGES:
        in_path = resolve_confined_file(root, spec.input_rel, missing_ok=True)
        bom_path = resolve_confined_file(root, spec.bom_rel, missing_ok=True)
        if in_path is None or bom_path is None:
            continue
        bom_sum = summarize_bom(bom_path)
        an = calculate_acms_hardware_analysis(
            load_acms_hardware_input(in_path, expected_machine=spec.machine_key)
        )
        out[spec.equipment_id] = {
            "equipment_id": spec.equipment_id,
            "machine_key": spec.machine_key,
            "hardware_package_dir": spec.hardware_dir,
            "concept_scad_path": spec.scad_concept_rel,
            "bom_item_count": int(bom_sum["itemCount"]),
            "analysis_id": spec.analysis_id,
            "headline_metric": str(an["results"]["headlineMetric"]),
            "surfaced_contradictions": list(an["surfacedContradictions"]),
            "screen_budget_exceeded": has_screen_budget_exceedance(an),
        }
    return out


def _build_equipment_matrix(
    bootstrap: dict[str, object],
    bunker_fleet: list[dict[str, str]],
    tier_a_hw: dict[str, dict[str, object]],
) -> dict[str, object]:
    """Combine 39 equipment/plant classes + 10 P-1 rigs with live catalog & BUNKER-01 overlap."""
    live_status_by_id = dict(bootstrap.get("live_equipment_status", {}))
    bf_by_id = {row["fleetId"]: row for row in bunker_fleet}

    all_rows: list[dict[str, object]] = []
    for item in [*EQUIPMENT_MATRIX_CLASSES, *P1_VERIFICATION_RIGS]:
        cat_id = item.get("oce_catalog_id")
        group = item.get("oce_catalog_group")
        hw_info = tier_a_hw.get(str(cat_id)) if cat_id else None
        if cat_id and str(cat_id) in live_status_by_id:
            raw_status = live_status_by_id[str(cat_id)]
            status = f"{raw_status} ({len(group)} SKUs)" if group else raw_status
        elif cat_id and str(cat_id).startswith("ACMS-"):
            status = "net-new (ACMS catalog target)"
        else:
            status = "net-new"

        bf_notes = [
            f"{bf} ({bf_by_id[bf]['availability']})" if bf in bf_by_id else bf
            for bf in item["bunker_bf"]
        ]
        row_obj: dict[str, object] = {
            **item,
            "oce_catalog_status": status,
            "in_live_oce_catalog": bool(cat_id and str(cat_id) in live_status_by_id),
            "bunker_overlap_labels": bf_notes,
        }
        if hw_info is not None:
            row_obj["hardware_package_dir"] = hw_info["hardware_package_dir"]
            row_obj["concept_scad_path"] = hw_info["concept_scad_path"]
            row_obj["bom_item_count"] = hw_info["bom_item_count"]
            row_obj["analysis_id"] = hw_info["analysis_id"]
            row_obj["headline_metric"] = hw_info["headline_metric"]
            row_obj["surfaced_contradictions"] = hw_info["surfaced_contradictions"]
        all_rows.append(row_obj)

    tier_counts = {
        "Tier A": sum(1 for r in EQUIPMENT_MATRIX_CLASSES if r["tier"] == "Tier A"),
        "Tier B": sum(1 for r in EQUIPMENT_MATRIX_CLASSES if r["tier"] == "Tier B"),
        "Tier C": sum(1 for r in EQUIPMENT_MATRIX_CLASSES if r["tier"] == "Tier C"),
        "P-1 Rig": len(P1_VERIFICATION_RIGS),
    }
    return {
        "equipment_class_count": len(EQUIPMENT_MATRIX_CLASSES),
        "p1_rig_count": len(P1_VERIFICATION_RIGS),
        "total_rows": len(all_rows),
        "tier_counts": tier_counts,
        "rows": all_rows,
    }


def build_supply_equipment_bundle(
    root: str | Path | None = None,
    *,
    equipment_database: dict[str, Any] | None = None,
    equipment_catalog_report: dict[str, Any] | None = None,
    bunker_fleet: tuple[FleetEntry, ...] | list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Compute the complete deterministic ACMS-01 Supply & Equipment Studio bundle."""
    resolved = discover_root(root)
    gates, gate_counts = load_gates(resolved)
    fleet_rows = _load_bunker_fleet(resolved) if bunker_fleet is None else _normalize_bunker_fleet(bunker_fleet)
    bootstrap = _build_live_bootstrap_graph(
        resolved,
        equipment_database=equipment_database,
        equipment_catalog_report=equipment_catalog_report,
    )
    tier_a_hw = _build_tier_a_hardware_summaries(resolved)
    bootstrap["tier_a_hardware_packages"] = [
        tier_a_hw[s.equipment_id]
        for s in ACMS_HARDWARE_PACKAGES
        if s.equipment_id in tier_a_hw
    ]
    matrix = _build_equipment_matrix(bootstrap, fleet_rows, tier_a_hw)
    flow_matrix = _build_supply_flow_matrix()

    return {
        "schema": "open-construction-equipment/acms-supply-equipment/1",
        "schema_version": "1.0.0",
        "project": "ACMS-01 Supply Chain, Materials & Equipment-to-Build Studio",
        "verdict": VERDICT,
        "gates_signed": int(gate_counts.get("signed", 0)),
        "gates_unsigned": int(gate_counts.get("unsigned", 0)),
        "gates_total": len(gates),
        "bunker_habitable": False,
        "evidence_grades_present": ["C cited", "D asserted"],
        "usgs_archetype_banner": USGS_BANNER,
        "epistemic_notice": (
            "AI-authored concept-only simulation (SIMULATED_UNREVIEWED, readiness R0). "
            "Every numeric figure is labeled target, assumption, TBD, arithmetic pin, simulated, "
            "or cited (evidence grades C cited / D asserted only). Zero private coordinates, "
            "addresses, APNs, parcel IDs, or geohashes; regional map is PUBLIC USGS REGIONAL "
            "ARCHETYPE - NOT A SITE SELECTION. All 12 ACMS gates remain unsigned, BUNKER-01 "
            "remains non-habitable, and compliance verdict remains DOES NOT SERVE."
        ),
        "visual_1_materials_usgs": {
            "banner": USGS_BANNER,
            "material_count": len(DD03_MATERIALS),
            "province_count": len(US_MINERAL_PROVINCES),
            "provinces": [dict(p) for p in US_MINERAL_PROVINCES],
            "materials": [dict(m) for m in DD03_MATERIALS],
            "bottlenecks": [dict(b) for b in SCALE_BOTTLENECKS],
        },
        "visual_2_pit_to_site": {
            "stages": [dict(s) for s in PIT_TO_SITE_STAGES],
            "scales": [dict(s) for s in BUILD_SCALES],
            "binders": [dict(b) for b in BINDER_SYSTEMS],
            "contradictions": [dict(c) for c in SUPPLY_CONTRADICTIONS],
            "flow_matrix": flow_matrix,
        },
        "visual_3_site_layout": {
            "build_cell_m": [18.0, 14.0],
            "exclusion_ring_m": 3.0,
            "fence_height_m": 2.4,
            "survey_pillars": 8,
            "survey_grid_m": 30.0,
            "material_buffer_m": [30.0, 12.0],
            "cassette_rack_m": [20.0, 6.0],
            "module_staging_m": [3.0, 12.0],
            "charging_bays": 6,
            "maintenance_bay_m": [8.0, 6.0],
            "mc10_buffer_kwh_range": [480, 1720],
            "mc11_silo_t": 30,
            "mc11_washout_m3": 2,
            "delivery_gate_limit_t": 20,
            "s5_cluster_depot_m2": 20,
            "s5_cluster_store_m2": 120,
            "s5_refurb_shop_m2": 600,
        },
        "visual_4_equipment_matrix": matrix,
        "visual_5_bootstrap_graph": bootstrap,
        "visual_6_envelope_comparator": {
            "thresholds": dict(BUILDING_THRESHOLDS),
            "machines": [dict(m) for m in ENVELOPE_MACHINES],
        },
    }


def bundle_to_json(bundle: dict[str, object]) -> str:
    """Serialize bundle canonically (PYTHONHASHSEED-invariant, pure ASCII)."""
    return json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def _esc(text: object) -> str:
    return escape_ascii_html(text)


def _safe_inline_json(bundle: dict[str, object]) -> str:
    return safe_inline_json(bundle)


def _trim_supply_bundle_for_html(bundle: dict[str, object]) -> dict[str, object]:
    """Retain strictly the fields consumed by the inline HTML JavaScript widgets."""
    v1 = bundle["visual_1_materials_usgs"]
    v2 = bundle["visual_2_pit_to_site"]
    v5 = bundle["visual_5_bootstrap_graph"]
    v6 = bundle["visual_6_envelope_comparator"]
    return {
        "schema": bundle["schema"],
        "schema_version": bundle["schema_version"],
        "verdict": bundle["verdict"],
        "gates_signed": bundle["gates_signed"],
        "gates_unsigned": bundle.get("gates_unsigned", max(0, int(bundle["gates_total"]) - int(bundle["gates_signed"]))),
        "gates_total": bundle["gates_total"],
        "visual_1_materials_usgs": {
            "provinces": [
                {
                    "id": p["id"],
                    "svg_x": p["svg_x"],
                    "svg_y": p["svg_y"],
                    "svg_w": p["svg_w"],
                    "svg_h": p["svg_h"],
                    "color": p["color"],
                    "primary_materials": list(p["primary_materials"]),
                }
                for p in v1["provinces"]
            ],
            "materials": [
                {
                    "id": m["id"],
                    "group": m["group"],
                    "province_id": m["province_id"],
                    "province_ids": list(m.get("province_ids", [m["province_id"]])),
                    "bottleneck_rank": m["bottleneck_rank"],
                }
                for m in v1["materials"]
            ],
        },
        "visual_2_pit_to_site": {
            "scales": [
                {
                    "id": s["id"],
                    "label": s["label"],
                    "mode": s["mode"],
                    "total_mass_t_per_home": s["total_mass_t_per_home"],
                }
                for s in v2["scales"]
            ],
            "flow_matrix": [dict(r) for r in v2["flow_matrix"]],
        },
        "visual_5_bootstrap_graph": {
            "live_equipment_count": v5["live_equipment_count"],
            "tooling_count": v5["tooling_count"],
            "shared_part_count": v5["shared_part_count"],
            "covered_tool_count": v5["covered_tool_count"],
            "covered_part_count": v5["covered_part_count"],
            "uncovered_tool_ids": list(v5.get("uncovered_tool_ids", [])),
            "unknown_tool_ids": list(v5.get("unknown_tool_ids", [])),
            "uncovered_part_ids": list(v5.get("uncovered_part_ids", [])),
            "unknown_part_ids": list(v5.get("unknown_part_ids", [])),
            "total_shop_footprint_m2": v5["total_shop_footprint_m2"],
            "total_shop_power_kw": v5["total_shop_power_kw"],
            "safety_py_present": v5["safety_py_present"],
            "command_gate_hpp_present": v5["command_gate_hpp_present"],
            "targets": [
                {
                    "target_id": t["target_id"],
                    "label": t["label"],
                    "in_live_catalog": t["in_live_catalog"],
                    "catalog_status": t["catalog_status"],
                    "tool_ids": list(t["tool_ids"]),
                    "part_ids": list(t["part_ids"]),
                    "tool_count": t["tool_count"],
                    "part_count": t["part_count"],
                }
                for t in v5["targets"]
            ],
        },
        "visual_6_envelope_comparator": {
            "thresholds": {
                "service_door_width_m": v6["thresholds"]["service_door_width_m"],
                "gallery_pinch_width_m": v6["thresholds"]["gallery_pinch_width_m"],
                "gallery_primary_turn_m": v6["thresholds"]["gallery_primary_turn_m"],
                "gallery_ceiling_height_m": v6["thresholds"]["gallery_ceiling_height_m"],
            },
            "machines": [
                {
                    "id": m["id"],
                    "scope": m["scope"],
                    "width_m": m["width_m"],
                    "height_m": m["height_m"],
                    "diagonal_m": m["diagonal_m"],
                    "indoor_target": m["indoor_target"],
                    "contradiction_refs": list(m["contradiction_refs"]),
                    "color": m["color"],
                }
                for m in v6["machines"]
            ],
        },
    }


def _href(root_relative: str, resolved_root: Path, base: Path) -> str:
    return docs_href(root_relative, resolved_root, base)


STYLE = r"""
:root {
  --paper: #f6f3ea;
  --surface: #fffdf8;
  --wash: #ece7d8;
  --ink: #1f241e;
  --muted: #565d53;
  --rule: #c9c3b2;
  --accent: #9b3a24;
  --accent-bg: #f6e7e2;
  --green: #245a3d;
  --green-bg: #e4f1e8;
  --amber: #7d560f;
  --amber-bg: #f8eed9;
  --slate: #244b6d;
  --slate-bg: #e3ecf4;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  --serif: Georgia, "Times New Roman", Times, serif;
  --sans: "Segoe UI", system-ui, -apple-system, Helvetica, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); font-size: 100%; }
body { margin: 0; font: 1rem/1.55 var(--sans); -webkit-text-size-adjust: 100%; }
a:focus-visible, button:focus-visible, select:focus-visible, input:focus-visible, summary:focus-visible, [tabindex="0"]:focus-visible {
  outline: 2px solid var(--slate);
  outline-offset: 2px;
}
.skip { position: absolute; left: -9999px; top: 0; background: var(--ink); color: var(--paper); padding: .5rem .75rem; z-index: 20; }
.skip:focus { left: .5rem; top: .5rem; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 1.5rem 1.25rem 3rem; }
.mast { border-bottom: 3px double var(--ink); padding-bottom: 1.1rem; }
.eyebrow { margin: 0 0 .5rem; font: 700 .74rem/1.2 var(--sans); letter-spacing: .14em; text-transform: uppercase; color: var(--accent); }
h1 { margin: 0; font: 400 clamp(1.8rem, 4.2vw, 2.85rem)/1.08 var(--serif); letter-spacing: -.02em; }
.dek { margin: .7rem 0 0; max-width: 78ch; color: var(--muted); font-size: .96rem; }
.meta-links { display: flex; flex-wrap: wrap; gap: .5rem 1.15rem; margin-top: .95rem; font: 650 .84rem/1.4 var(--sans); }
.meta-links a { color: var(--slate); text-underline-offset: .14em; }
.banner {
  margin: 1.15rem 0;
  padding: .85rem 1.05rem;
  border: 1px solid var(--accent);
  border-left: 5px solid var(--accent);
  background: var(--accent-bg);
  font-size: .9rem;
}
.archetype-banner {
  margin: .75rem 0;
  padding: .65rem .95rem;
  border: 1px solid var(--slate);
  border-left: 5px solid var(--slate);
  background: var(--slate-bg);
  font: 700 .84rem/1.4 var(--mono);
  color: var(--slate);
}
.kpi-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(160px, 100%), 1fr));
  gap: .7rem;
  margin: 1.1rem 0;
}
.kpi {
  background: var(--surface);
  border: 1px solid var(--rule);
  padding: .75rem .85rem;
  min-width: 0;
  max-width: 100%;
}
.kpi .val { display: block; font: 700 1.45rem/1.1 var(--serif); }
.kpi .val.bad { color: var(--accent); }
.kpi .val.ok { color: var(--green); }
.kpi .val.warn { color: var(--amber); }
.kpi .lbl { display: block; margin-top: .25rem; font: .76rem/1.3 var(--sans); color: var(--muted); }
.tablist {
  display: flex;
  flex-wrap: wrap;
  gap: .4rem;
  margin: 1.35rem 0 0;
  border-bottom: 2px solid var(--ink);
  padding-bottom: .45rem;
}
.tablist button {
  min-height: 2.5rem;
  padding: .45rem .85rem;
  border: 1px solid var(--rule);
  background: var(--wash);
  color: var(--ink);
  font: 650 .84rem/1.25 var(--sans);
  cursor: pointer;
}
.tablist button[aria-selected="true"] {
  background: var(--ink);
  color: var(--paper);
  border-color: var(--ink);
}
[role="tabpanel"][hidden] { display: none; }
.panel-body { padding-top: 1.15rem; min-width: 0; max-width: 100%; }
h2 { margin: 0 0 .65rem; font: 400 1.55rem/1.2 var(--serif); border-bottom: 1px solid var(--rule); padding-bottom: .3rem; }
h3 { margin: 1.35rem 0 .5rem; font: 700 1.02rem/1.3 var(--sans); }
.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: .6rem .95rem;
  margin: .75rem 0;
  padding: .7rem .85rem;
  background: var(--wash);
  border: 1px solid var(--rule);
  font-size: .86rem;
  max-width: 100%;
}
.controls label {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: .35rem;
  max-width: 100%;
  min-width: 0;
}
.controls select, .controls button {
  min-height: 2.25rem;
  padding: .3rem .65rem;
  border: 1px solid var(--muted);
  background: var(--surface);
  color: var(--ink);
  font: 600 .83rem/1.2 var(--sans);
  cursor: pointer;
  max-width: 100%;
  min-width: 0;
}
.controls button[aria-pressed="true"] { background: var(--slate); color: #fff; border-color: var(--slate); }
.viz-box {
  background: var(--surface);
  border: 1px solid var(--rule);
  padding: .85rem;
  margin: .75rem 0 1rem;
  min-width: 0;
  max-width: 100%;
}
.viz-box svg { display: block; width: 100%; height: auto; }
.mono, code { font-family: var(--mono); font-size: .82rem; overflow-wrap: anywhere; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(260px, 100%), 1fr)); gap: .8rem; margin: .8rem 0; }
.card { background: var(--surface); border: 1px solid var(--rule); padding: .8rem .95rem; min-width: 0; max-width: 100%; }
.card h4 { margin: 0 0 .35rem; font: 700 .92rem/1.3 var(--sans); }
.table-wrapper { width: 100%; overflow-x: auto; border: 1px solid var(--rule); margin: .75rem 0 1.25rem; }
table { width: 100%; border-collapse: collapse; background: var(--surface); font-size: .82rem; }
caption { caption-side: top; text-align: left; padding: .5rem .65rem; background: var(--wash); color: var(--muted); font-size: .78rem; border-bottom: 1px solid var(--rule); }
th, td { padding: .45rem .6rem; border-bottom: 1px solid var(--rule); text-align: left; vertical-align: top; }
thead th { background: var(--wash); font-size: .72rem; text-transform: uppercase; letter-spacing: .04em; }
tbody tr:nth-child(even) { background: #f8f5ec; }
tbody tr.v5-row-match { background: var(--green-bg); }
tbody tr.empty-row td { text-align: center; padding: .9rem; color: var(--muted); font-style: italic; }
.pill { display: inline-block; padding: .08rem .42rem; border-radius: 999px; border: 1px solid currentColor; font: 700 .68rem/1.4 var(--mono); text-transform: uppercase; white-space: nowrap; }
.pill-ok { color: var(--green); background: var(--green-bg); }
.pill-warn { color: var(--amber); background: var(--amber-bg); }
.pill-crit, .pill-fail { color: var(--accent); background: var(--accent-bg); }
.pill-info { color: var(--slate); background: var(--slate-bg); }
.note { padding: .65rem .85rem; border-left: 4px solid var(--amber); background: var(--amber-bg); font-size: .86rem; }
footer { margin-top: 2rem; padding-top: .9rem; border-top: 1px solid var(--rule); font-size: .78rem; color: var(--muted); }
@media (max-width: 640px) {
  .wrap { padding: 1rem .75rem 2rem; }
  .controls { padding: .55rem .6rem; }
}
@media print {
  .skip, .tablist, .controls, script, noscript { display: none !important; }
  [role="tabpanel"], [role="tabpanel"][hidden] {
    display: block !important;
    content-visibility: visible !important;
  }
  .table-wrapper { overflow: visible; }
  body { background: #fff; font-size: 9.5pt; }
  a { color: inherit; text-decoration: none; }
}
"""

SCRIPT = r"""
(function () {
  'use strict';

  function parseBundle() {
    var el = document.getElementById('acms-supply-bundle');
    if (!el) return null;
    try {
      return JSON.parse(el.textContent || '{}');
    } catch (_err) {
      return null;
    }
  }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function svgEl(tag, attrs, text) {
    var el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        el.setAttribute(k, String(attrs[k]));
      });
    }
    if (text !== undefined && text !== null) {
      el.textContent = String(text);
    }
    return el;
  }

  function initTabs() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));
    if (!tabs.length) return;

    function activate(targetTab) {
      var ctrl = targetTab.getAttribute('aria-controls');
      tabs.forEach(function (t) {
        var sel = t === targetTab;
        t.setAttribute('aria-selected', sel ? 'true' : 'false');
        t.setAttribute('tabindex', sel ? '0' : '-1');
      });
      panels.forEach(function (p) {
        if (p.id === ctrl) {
          p.removeAttribute('hidden');
        } else {
          p.setAttribute('hidden', 'until-found');
        }
      });
    }

    tabs.forEach(function (tab, idx) {
      tab.addEventListener('click', function () { activate(tab); });
      tab.addEventListener('keydown', function (ev) {
        var nextIdx = -1;
        if (ev.key === 'ArrowRight') nextIdx = (idx + 1) % tabs.length;
        else if (ev.key === 'ArrowLeft') nextIdx = (idx - 1 + tabs.length) % tabs.length;
        else if (ev.key === 'Home') nextIdx = 0;
        else if (ev.key === 'End') nextIdx = tabs.length - 1;
        if (nextIdx >= 0) {
          if (ev.preventDefault) ev.preventDefault();
          activate(tabs[nextIdx]);
          if (typeof tabs[nextIdx].focus === 'function') tabs[nextIdx].focus();
        }
      });
    });

    panels.forEach(function (panel, idx) {
      panel.addEventListener('beforematch', function () {
        if (tabs[idx]) activate(tabs[idx]);
      });
    });
  }

  /* VISUAL 1: Coordinate-Free US Mineral-Belt & Freight-Corridor Archetype Map */
  function initVisual1(bundle) {
    var svg = document.getElementById('v1-map-svg');
    var groupSel = document.getElementById('v1-group-filter');
    var bnSel = document.getElementById('v1-bottleneck-filter');
    var resetBtn = document.getElementById('v1-reset-filters');
    var readout = document.getElementById('v1-readout');
    var tableBody = document.getElementById('v1-mat-tbody');
    var emptyRow = document.getElementById('v1-empty-row');
    if (!svg || !groupSel || !bnSel) return;

    var v1 = bundle.visual_1_materials_usgs;
    var provinces = v1.provinces;
    var materials = v1.materials;

    function render() {
      var grp = groupSel.value || 'all';
      var bn = bnSel.value || 'all';
      var activeMats = materials.filter(function (m) {
        var okG = grp === 'all' || m.group === grp;
        var okB = bn === 'all' || String(m.bottleneck_rank) === bn;
        return okG && okB;
      });
      var provMatchCounts = {};
      activeMats.forEach(function (m) {
        var pids = Array.isArray(m.province_ids) && m.province_ids.length ? m.province_ids : [m.province_id];
        pids.forEach(function (pid) {
          provMatchCounts[pid] = (provMatchCounts[pid] || 0) + 1;
        });
      });

      if (tableBody) {
        var rows = Array.prototype.slice.call(tableBody.querySelectorAll('tr[data-group]'));
        rows.forEach(function (tr) {
          var rg = tr.getAttribute('data-group');
          var rb = tr.getAttribute('data-bn');
          var show = (grp === 'all' || rg === grp) && (bn === 'all' || rb === bn);
          tr.style.display = show ? '' : 'none';
        });
      }
      if (emptyRow) {
        emptyRow.hidden = activeMats.length > 0;
        emptyRow.style.display = activeMats.length > 0 ? 'none' : '';
      }
      if (resetBtn) {
        resetBtn.hidden = grp === 'all' && bn === 'all';
      }

      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 860 450');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 860, height: 450, fill: '#fffdf8' }));
      svg.appendChild(svgEl('rect', { x: 10, y: 8, width: 840, height: 24, fill: '#e3ecf4', stroke: '#244b6d', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', {
        x: 430, y: 24, 'text-anchor': 'middle', 'font-size': 11,
        'font-family': 'monospace', 'font-weight': 'bold', fill: '#244b6d'
      }, 'PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION (ZERO COORDINATES / PARCELS)'));

      // Stylized US regional outline polygon (non-coordinate schematic)
      svg.appendChild(svgEl('polygon', {
        points: '28,50 280,46 560,50 832,56 832,226 700,330 560,368 340,368 180,315 28,302',
        fill: '#f6f3ea', stroke: '#c9c3b2', 'stroke-width': 2
      }));

      // Freight rail corridors (schematic connections to Midwest hub center 432, 160)
      var hubX = 432, hubY = 160;
      var corridors = [
        [103, 115],
        [103, 239],
        [261, 106],
        [261, 214],
        [441, 317],
        [603, 120],
        [614, 268],
        [760, 138]
      ];
      corridors.forEach(function (c) {
        svg.appendChild(svgEl('line', {
          x1: c[0], y1: c[1], x2: hubX, y2: hubY,
          stroke: '#8b8370', 'stroke-width': 1.5, 'stroke-dasharray': '5 3'
        }));
      });

      // Draw each pairwise-disjoint province block with consistent matched/total counts
      provinces.forEach(function (p) {
        var matched = provMatchCounts[p.id] || 0;
        var total = p.primary_materials.length;
        var hit = matched > 0;
        svg.appendChild(svgEl('rect', {
          x: p.svg_x, y: p.svg_y, width: p.svg_w, height: p.svg_h, rx: 6,
          fill: p.color, 'fill-opacity': hit ? '0.94' : '0.25',
          stroke: hit ? '#1f241e' : '#b8b1a0', 'stroke-width': hit ? 1.8 : 1
        }));
        var cx = p.svg_x + p.svg_w / 2;
        var cy = p.svg_y + p.svg_h / 2 - 4;
        var shortTitle = p.id.replace('PROV-', '');
        svg.appendChild(svgEl('text', {
          x: cx, y: cy, 'text-anchor': 'middle', 'font-size': 10,
          'font-family': 'monospace', 'font-weight': 'bold',
          fill: hit ? '#1f241e' : '#565d53'
        }, shortTitle));
        var noun = total === 1 ? 'DD03 mat' : 'DD03 mats';
        svg.appendChild(svgEl('text', {
          x: cx, y: cy + 14, 'text-anchor': 'middle', 'font-size': 8.5,
          'font-family': 'monospace', fill: hit ? '#244b6d' : '#565d53'
        }, matched + '/' + total + ' ' + noun));
      });

      // Bottom legend strip (y=382..444) including dashed freight corridor legend
      svg.appendChild(svgEl('line', { x1: 14, y1: 378, x2: 846, y2: 378, stroke: '#c9c3b2', 'stroke-width': 1 }));
      svg.appendChild(svgEl('line', { x1: 18, y1: 394, x2: 48, y2: 394, stroke: '#8b8370', 'stroke-width': 1.8, 'stroke-dasharray': '5 3' }));
      svg.appendChild(svgEl('text', { x: 56, y: 398, 'font-size': 9.5, 'font-family': 'monospace', fill: '#565d53' }, 'Dashed line = schematic freight corridor to Midwest hub (archetype only) | Counts = matched/total DD03 materials'));
      svg.appendChild(svgEl('text', { x: 18, y: 416, 'font-size': 9.5, 'font-family': 'monospace', fill: '#1f241e' }, 'USGS MCS 2025 US Output: Cement 84 Mt | Sand/Gravel 890 Mt | Raw Steel 81 Mt (72% EAF) | Cu 1.1 Mt | Al 0.67 Mt (47% imp)'));
      svg.appendChild(svgEl('text', { x: 18, y: 434, 'font-size': 9.5, 'font-family': 'monospace', fill: '#9b3a24' }, 'Ranked Bottlenecks: #1 Clinker kilns | #2 Washed ASR sand | #3 Copper refining | #4 Mainline rail | #5 Certified technicians'));

      if (readout) {
        readout.textContent = 'Showing ' + activeMats.length + ' of ' + materials.length +
          ' DD03 materials (group=' + grp + ', bottleneck=' + (bn === 'all' ? 'all' : '#' + bn) + ').';
      }
    }

    groupSel.addEventListener('change', render);
    bnSel.addEventListener('change', render);
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        groupSel.value = 'all';
        bnSel.value = 'all';
        render();
      });
    }
    render();
  }

  /* VISUAL 2: Pit-to-Site Topology, Mass/Energy Flow & SUP-C01..C03 Simulator */
  function initVisual2(bundle) {
    var svg = document.getElementById('v2-flow-svg');
    var scaleSel = document.getElementById('v2-scale-select');
    var binderSel = document.getElementById('v2-binder-select');
    var truckSel = document.getElementById('v2-truck-select');
    var readout = document.getElementById('v2-readout');
    if (!svg || !scaleSel || !binderSel || !truckSel) return;

    var v2 = bundle.visual_2_pit_to_site;
    var flowMatrix = v2.flow_matrix;
    var scalesById = {};
    (v2.scales || []).forEach(function (s) { scalesById[s.id] = s; });

    function render() {
      var sid = scaleSel.value;
      var bid = binderSel.value;
      var truckCap = parseFloat(truckSel.value || '25');
      var row = flowMatrix.find(function (r) { return r.scale_id === sid && r.binder_id === bid; }) || flowMatrix[0];
      var activeScale = scalesById[sid] || {};
      var houseMassT = row.total_mass_t_per_home || activeScale.total_mass_t_per_home || 275;

      var loadsConcrete = Math.round((row.concrete_t_day / truckCap) * 10) / 10;
      var loadsFull = Math.round((row.total_mass_t_day / truckCap) * 10) / 10;
      var trainsConcrete = row.trains_concrete_10kt;
      var trainsFull = row.trains_full_10kt;
      var truckGapPct = Math.round(((row.trucks_v1_20t_full - row.trucks_dd03_25t_concrete) / row.trucks_dd03_25t_concrete) * 100);
      var dd03RoundedNote = sid === '10K_YR'
        ? ' (+62% vs DD03 ~340 rounded)'
        : (sid === '100K_YR' ? ' (+62% vs DD03 ~3,400 rounded)' : '');

      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 860 364');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 860, height: 364, fill: '#fffdf8' }));
      svg.appendChild(svgEl('text', {
        x: 20, y: 24, 'font-size': 11, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e'
      }, 'PIT-TO-SITE TOPOLOGY & MASS FLOW (' + sid + ' | BINDER: ' + bid + ' | CAP: ' + truckCap + ' t/truck)'));

      var boxes = [
        { id: 'S1', x: 16, y: 48, w: 146, h: 175, fill: '#e8c8b7', title: 'S1 Pit/Plant <=80km', l1: 'Agg: ' + row.aggregate_t_day + ' t/d', l2: 'Clink: ' + row.clinker_t_day + ' t/d', l3: 'Kiln: ' + row.kiln_thermal_mw + ' MWth' },
        { id: 'S2', x: 184, y: 48, w: 152, h: 175, fill: '#d8ceb8', title: 'S2 Regional Hub', l1: '6x1,200 t silos', l2: '10,000 t barn', l3: '2,000 AS/RS | 1.5km' },
        { id: 'S3', x: 358, y: 48, w: 170, h: 175, fill: '#cdd9e4', title: 'S3 Rail & Haul', l1: trainsFull + '/' + trainsConcrete + ' trains/d', l2: loadsFull + ' full trucks/d', l3: loadsConcrete + ' conc trucks/d' },
        { id: 'S4', x: 550, y: 48, w: 144, h: 175, fill: '#f8eed9', title: 'S4 Prefab & Site', l1: 'Hall <=45 min', l2: '420 t/pad (V1)', l3: 'Water: ' + row.water_m3_day + ' m3/d' },
        { id: 'S5', x: 716, y: 48, w: 128, h: 175, fill: '#cfe3d2', title: 'S5 Lifecycle', l1: 'Depot 20 m2', l2: 'Store 120 m2', l3: 'Refurb 600 m2' }
      ];

      boxes.forEach(function (b, idx) {
        svg.appendChild(svgEl('rect', {
          x: b.x, y: b.y, width: b.w, height: b.h, rx: 6,
          fill: b.fill, stroke: '#1f241e', 'stroke-width': 1.4
        }));
        svg.appendChild(svgEl('text', {
          x: b.x + 8, y: b.y + 22, 'font-size': 10, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e'
        }, b.title));
        svg.appendChild(svgEl('text', {
          x: b.x + 8, y: b.y + 52, 'font-size': 9, 'font-family': 'monospace', fill: '#1f241e'
        }, b.l1));
        svg.appendChild(svgEl('text', {
          x: b.x + 8, y: b.y + 76, 'font-size': 9, 'font-family': 'monospace', fill: '#1f241e'
        }, b.l2));
        svg.appendChild(svgEl('text', {
          x: b.x + 8, y: b.y + 100, 'font-size': 9, 'font-family': 'monospace', fill: '#1f241e'
        }, b.l3));
        if (idx < boxes.length - 1) {
          var ax1 = b.x + b.w + 2, ax2 = boxes[idx + 1].x - 4, ay = b.y + b.h / 2;
          svg.appendChild(svgEl('line', { x1: ax1, y1: ay, x2: ax2, y2: ay, stroke: '#1f241e', 'stroke-width': 2 }));
          svg.appendChild(svgEl('polygon', {
            points: ax2 + ',' + ay + ' ' + (ax2 - 6) + ',' + (ay - 4) + ' ' + (ax2 - 6) + ',' + (ay + 4),
            fill: '#1f241e'
          }));
        }
      });

      // Reverse haul arc S5 -> S1/S2
      svg.appendChild(svgEl('path', {
        d: 'M 780 223 L 780 248 L 260 248 L 260 225',
        fill: 'none', stroke: '#245a3d', 'stroke-width': 1.8, 'stroke-dasharray': '5 3'
      }));
      svg.appendChild(svgEl('text', {
        x: 520, y: 243, 'text-anchor': 'middle', 'font-size': 9.5,
        'font-family': 'monospace', fill: '#245a3d', 'font-weight': 'bold'
      }, 'REVERSE HAUL: sealed 20 L waste & scrap metals to S2/S1'));

      // Contradiction callout strip (y=266..350)
      svg.appendChild(svgEl('rect', {
        x: 16, y: 266, width: 828, height: 84, rx: 4,
        fill: '#f6e7e2', stroke: '#9b3a24', 'stroke-width': 1.4
      }));
      svg.appendChild(svgEl('text', {
        x: 26, y: 286, 'font-size': 9, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#9b3a24'
      }, 'SUP-C01: 20 t cap on ' + houseMassT + ' t house = ' + row.trucks_v1_20t_full + ' trucks/d vs ' + row.trucks_dd03_25t_concrete + ' exact (25 t conc) => +' + truckGapPct + '%' + dd03RoundedNote));
      svg.appendChild(svgEl('text', {
        x: 26, y: 307, 'font-size': 9.2, 'font-family': 'monospace', fill: '#1f241e'
      }, 'SUP-C02: Unit trains/day (10,000 t) = ' + trainsFull + ' trains/d (full house) vs ' + trainsConcrete + ' trains/d (concrete) | CO2: ' + row.binder_co2_t_day + ' t/d'));
      svg.appendChild(svgEl('text', {
        x: 26, y: 328, 'font-size': 9.2, 'font-family': 'monospace', fill: '#1f241e'
      }, 'SUP-C03: 420 t/pad (V1) 2-day site buffer (~40 containers) = ~1.5x entire V1 house mass (235-315 t)'));

      if (readout) {
        readout.textContent = sid + ' | ' + binderSel.options[binderSel.selectedIndex].text +
          ': concrete=' + row.concrete_t_day + ' t/d, full_mass=' + row.total_mass_t_day +
          ' t/d (' + houseMassT + ' t/house), binder_CO2=' + row.binder_co2_t_day + ' t/d, kiln=' + row.kiln_thermal_mw +
          ' MWth, plant_elec=' + row.plant_elec_mw + ' MW, full_trucks@' + truckCap + 't=' + loadsFull + ' trucks/d.';
      }
    }

    scaleSel.addEventListener('change', render);
    binderSel.addEventListener('change', render);
    truckSel.addEventListener('change', render);
    render();
  }

  /* VISUAL 3: True-Scale 2D Metric Build-Site (80 x 50 m = 0.40 ha), Batcher & S5 Lifecycle Ring */
  function initVisual3() {
    var svg = document.getElementById('v3-site-svg');
    var layerSel = document.getElementById('v3-layer-select');
    var readout = document.getElementById('v3-readout');
    if (!svg || !layerSel) return;

    function render() {
      var layer = layerSel.value || 'all';
      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 920 480');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 920, height: 480, fill: '#fffdf8' }));
      svg.appendChild(svgEl('text', {
        x: 16, y: 22, 'font-size': 10.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e'
      }, 'TRUE-SCALE 2D METRIC BUILD-SITE, BATCHER & S5 RING (80 x 50 m = 0.40 ha PAD | 30 m PILLAR GRID)'));

      // True-scale 80 x 50 m = 4,000 m2 (0.40 ha) site pad (scale: 1 m = 7.5 px; origin 26, 46)
      var ox = 26, oy = 46, sc = 7.5;
      function sx(m) { return ox + m * sc; }
      function sy(m) { return oy + m * sc; }

      svg.appendChild(svgEl('rect', {
        x: sx(0), y: sy(0), width: 80 * sc, height: 50 * sc,
        fill: '#f6f3ea', stroke: '#1f241e', 'stroke-width': 2
      }));
      // Public road + 20 t handshake gate strip at top (80 x 4 m)
      svg.appendChild(svgEl('rect', {
        x: sx(0), y: sy(0), width: 80 * sc, height: 4 * sc,
        fill: '#ece7d8', stroke: '#565d53', 'stroke-width': 1
      }));
      svg.appendChild(svgEl('text', { x: sx(1.5), y: sy(2.6), 'font-size': 9.2, 'font-family': 'monospace', fill: '#1f241e' }, 'PUBLIC ROAD | 20 t GATE HANDSHAKE | WHEEL WASH | GUARD CABIN (80 m x 50 m PAD)'));

      // Covered material buffer 30 x 12 m (exact true scale: x=3..33, y=5.5..17.5)
      svg.appendChild(svgEl('rect', {
        x: sx(3), y: sy(5.5), width: 30 * sc, height: 12 * sc,
        fill: '#efe2b8', stroke: '#7d560f', 'stroke-width': 1.5
      }));
      svg.appendChild(svgEl('text', { x: sx(18), y: sy(10.8), 'text-anchor': 'middle', 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'COVERED BUFFER 30 x 12 m'));
      svg.appendChild(svgEl('text', { x: sx(18), y: sy(13.4), 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#7d560f' }, '420 t/pad (V1) / ~40 moves (SUP-C03)'));

      // Waste segregation 4 bays (x=48..74, y=5.5..13.5 => 26 x 8 m)
      svg.appendChild(svgEl('rect', {
        x: sx(48), y: sy(5.5), width: 26 * sc, height: 8 * sc,
        fill: '#e3e8da', stroke: '#565d53', 'stroke-width': 1.3
      }));
      svg.appendChild(svgEl('text', { x: sx(61), y: sy(10.2), 'text-anchor': 'middle', 'font-size': 9, 'font-family': 'monospace', fill: '#1f241e' }, 'WASTE SEGREGATION (4 BAYS)'));

      // MC-10 Power unit + 6 charging bays + 8x6 m maintenance bay
      if (layer === 'all' || layer === 'power') {
        svg.appendChild(svgEl('rect', {
          x: sx(3), y: sy(20), width: 12 * sc, height: 5 * sc,
          fill: '#cdd9e4', stroke: '#244b6d', 'stroke-width': 1.5
        }));
        svg.appendChild(svgEl('text', { x: sx(9), y: sy(23.1), 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#244b6d' }, '6 CHARGE BAYS'));

        svg.appendChild(svgEl('rect', {
          x: sx(3), y: sy(27), width: 8 * sc, height: 6 * sc,
          fill: '#e3ecf4', stroke: '#244b6d', 'stroke-width': 1.5
        }));
        svg.appendChild(svgEl('text', { x: sx(7), y: sy(30.6), 'text-anchor': 'middle', 'font-size': 8, 'font-family': 'monospace', fill: '#1f241e' }, 'MAINT 8x6m'));

        svg.appendChild(svgEl('rect', {
          x: sx(3), y: sy(35), width: 12 * sc, height: 6 * sc,
          fill: '#d6dfe8', stroke: '#244b6d', 'stroke-width': 1.5
        }));
        svg.appendChild(svgEl('text', { x: sx(9), y: sy(37.6), 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#244b6d' }, 'MC-10 GRID'));
        svg.appendChild(svgEl('text', { x: sx(9), y: sy(39.8), 'text-anchor': 'middle', 'font-size': 8, 'font-family': 'monospace', fill: '#244b6d' }, '480-1720 kWh'));
      }

      // Build cell 18 x 14 m + 3 m exclusion ring (24 x 20 m) + MC-11 + 8 unobstructed pillars
      if (layer === 'all' || layer === 'build') {
        svg.appendChild(svgEl('rect', {
          x: sx(22), y: sy(22), width: 24 * sc, height: 20 * sc,
          fill: '#f6e7e2', stroke: '#9b3a24', 'stroke-width': 1.5, 'stroke-dasharray': '5 3'
        }));
        svg.appendChild(svgEl('rect', {
          x: sx(25), y: sy(25), width: 18 * sc, height: 14 * sc,
          fill: '#fffdf8', stroke: '#1f241e', 'stroke-width': 2
        }));
        svg.appendChild(svgEl('text', { x: sx(34), y: sy(30.6), 'text-anchor': 'middle', 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'BUILD CELL 18 x 14 m'));
        svg.appendChild(svgEl('text', { x: sx(34), y: sy(33.2), 'text-anchor': 'middle', 'font-size': 7.5, 'font-family': 'monospace', fill: '#9b3a24' }, '3m Excl Ring | 2.4m Fence'));
        svg.appendChild(svgEl('text', { x: sx(34), y: sy(35.8), 'text-anchor': 'middle', 'font-size': 8.2, 'font-family': 'monospace', fill: '#244b6d' }, 'Crane Slew Interlock Zone'));

        // MC-11 Batcher + 30 t silo + 2 m3 washout at build cell edge (10 x 8 m)
        svg.appendChild(svgEl('rect', {
          x: sx(48), y: sy(22), width: 10 * sc, height: 8 * sc,
          fill: '#f1dfcb', stroke: '#7d560f', 'stroke-width': 1.5
        }));
        svg.appendChild(svgEl('text', { x: sx(53), y: sy(25.4), 'text-anchor': 'middle', 'font-size': 8.2, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'MC-11'));
        svg.appendChild(svgEl('text', { x: sx(53), y: sy(27.8), 'text-anchor': 'middle', 'font-size': 7.5, 'font-family': 'monospace', fill: '#7d560f' }, '30t | 2m3'));

        // 8 unobstructed survey pillars on 30 m X-grid / 30 m Y-span outside all structures
        var pillars = [
          [18, 18.5], [48, 18.5], [78, 18.5], [78, 33.5],
          [78, 48.5], [48, 48.5], [18, 48.5], [18, 33.5]
        ];
        pillars.forEach(function (pt, idx) {
          svg.appendChild(svgEl('circle', { cx: sx(pt[0]), cy: sy(pt[1]), r: 4, fill: '#9b3a24', stroke: '#fffdf8', 'stroke-width': 1 }));
          if (idx === 0) {
            svg.appendChild(svgEl('text', { x: sx(pt[0]) + 7, y: sy(pt[1]) + 3, 'font-size': 8.5, 'font-family': 'monospace', fill: '#9b3a24', 'font-weight': 'bold' }, 'P1..P8 (30 m grid, unobstructed)'));
          }
        });
      }

      // Module staging 12 x 3 m (exact true scale: x=61..73, y=22..25)
      svg.appendChild(svgEl('rect', {
        x: sx(61), y: sy(22), width: 12 * sc, height: 3 * sc,
        fill: '#e4f1e8', stroke: '#245a3d', 'stroke-width': 1.3
      }));
      svg.appendChild(svgEl('text', { x: sx(67), y: sy(24.1), 'text-anchor': 'middle', 'font-size': 8, 'font-family': 'monospace', fill: '#245a3d' }, 'MOD 12x3 m'));

      // Cassette rack 20 x 6 m (EXACT true scale: x=54..74, y=34..40)
      svg.appendChild(svgEl('rect', {
        x: sx(54), y: sy(34), width: 20 * sc, height: 6 * sc,
        fill: '#cfe3d2', stroke: '#245a3d', 'stroke-width': 1.3
      }));
      svg.appendChild(svgEl('text', { x: sx(64), y: sy(37.6), 'text-anchor': 'middle', 'font-size': 8.8, 'font-family': 'monospace', fill: '#1f241e' }, 'CASSETTE RACK 20 x 6 m'));

      // Right-hand S5 Lifecycle Ring panel (x=648..904)
      svg.appendChild(svgEl('rect', { x: 648, y: 46, width: 256, height: 375, rx: 6, fill: '#f6f3ea', stroke: '#245a3d', 'stroke-width': 1.8 }));
      svg.appendChild(svgEl('text', { x: 776, y: 70, 'text-anchor': 'middle', 'font-size': 10.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#245a3d' }, 'S5 LIFECYCLE RING'));

      svg.appendChild(svgEl('rect', { x: 672, y: 88, width: 208, height: 64, rx: 4, fill: '#fffdf8', stroke: '#245a3d', 'stroke-width': 1.2 }));
      svg.appendChild(svgEl('text', { x: 776, y: 112, 'text-anchor': 'middle', 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'Cluster Depot: 20 m2'));
      svg.appendChild(svgEl('text', { x: 776, y: 130, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, '2 bays, charge, per 5k m2'));

      svg.appendChild(svgEl('rect', { x: 672, y: 172, width: 208, height: 74, rx: 4, fill: '#e4f1e8', stroke: '#245a3d', 'stroke-width': 1.2 }));
      svg.appendChild(svgEl('text', { x: 776, y: 198, 'text-anchor': 'middle', 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'Cluster Store: 120 m2'));
      svg.appendChild(svgEl('text', { x: 776, y: 217, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, '10% spares + N+1 robot'));
      svg.appendChild(svgEl('text', { x: 776, y: 234, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, 'ACC-011 / 1.35 m approach'));

      svg.appendChild(svgEl('rect', { x: 672, y: 266, width: 208, height: 96, rx: 4, fill: '#cfe3d2', stroke: '#245a3d', 'stroke-width': 1.2 }));
      svg.appendChild(svgEl('text', { x: 776, y: 294, 'text-anchor': 'middle', 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, 'Central Refurb: 600 m2'));
      svg.appendChild(svgEl('text', { x: 776, y: 314, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, 'Per 50,000 m2 region'));
      svg.appendChild(svgEl('text', { x: 776, y: 332, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, 'Closed-shell open & 20L'));
      svg.appendChild(svgEl('text', { x: 776, y: 350, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, 'waste dock (ACC-012/013)'));

      // Bottom scale bar (75 px = 10 m exact at sc=7.5 px/m)
      svg.appendChild(svgEl('line', { x1: 26, y1: 448, x2: 101, y2: 448, stroke: '#1f241e', 'stroke-width': 2 }));
      svg.appendChild(svgEl('text', { x: 112, y: 452, 'font-size': 9.5, 'font-family': 'monospace', fill: '#1f241e' }, '10 m metric scale bar (7.5 px/m on 80 x 50 m = 0.40 ha pad); S5 cards schematic'));

      if (readout) {
        if (layer === 'build') {
          readout.textContent = 'Focus layer: build cell (18 x 14 m + 3 m exclusion ring), 8 unobstructed survey pillars on 30 m grid, and MC-11 edge batcher (30 t silo / 2 m3 washout).';
        } else if (layer === 'power') {
          readout.textContent = 'Focus layer: MC-10 dual-bank microgrid (480-1,720 kWh), 6 charging bays, and 8 x 6 m maintenance bay on 80 x 50 m (0.40 ha) pad.';
        } else {
          readout.textContent = 'Focus layer: all site zones on 80 x 50 m (0.40 ha) pad (30 x 12 m buffer, 18 x 14 m build cell, MC-10/MC-11, 20 x 6 m cassette rack, 12 x 3 m module staging) plus S5 lifecycle ring.';
        }
      }
    }

    layerSel.addEventListener('change', render);
    render();
  }

  /* VISUAL 4: Stage S1-S5 + P-1 Equipment-to-Build Matrix Filter */
  function initVisual4() {
    var tierSel = document.getElementById('v4-tier-filter');
    var stageSel = document.getElementById('v4-stage-filter');
    var resetBtn = document.getElementById('v4-reset-filters');
    var tbody = document.getElementById('v4-matrix-tbody');
    var emptyRow = document.getElementById('v4-empty-row');
    var countEl = document.getElementById('v4-count');
    if (!tierSel || !stageSel || !tbody) return;

    function filter() {
      var tVal = tierSel.value || 'all';
      var sVal = stageSel.value || 'all';
      var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-tier]'));
      var shown = 0;
      rows.forEach(function (tr) {
        var rt = tr.getAttribute('data-tier') || '';
        var rs = tr.getAttribute('data-stage') || '';
        var okT = tVal === 'all' || rt === tVal;
        var okS = sVal === 'all' || rs.indexOf(sVal) !== -1;
        tr.style.display = (okT && okS) ? '' : 'none';
        if (okT && okS) shown += 1;
      });
      if (emptyRow) {
        emptyRow.hidden = shown > 0;
        emptyRow.style.display = shown > 0 ? 'none' : '';
      }
      if (resetBtn) {
        resetBtn.hidden = tVal === 'all' && sVal === 'all';
      }
      if (countEl) {
        countEl.textContent = 'Showing ' + shown + ' of ' + rows.length + ' rows (tier=' + tVal + ', stage=' + sVal + ').';
      }
    }

    tierSel.addEventListener('change', filter);
    stageSel.addEventListener('change', filter);
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        tierSel.value = 'all';
        stageSel.value = 'all';
        filter();
      });
    }
    filter();
  }

  /* VISUAL 5: Live OCE Shared-Part & Shop-Tooling Bootstrap Graph */
  function initVisual5(bundle) {
    var svg = document.getElementById('v5-graph-svg');
    var focusSel = document.getElementById('v5-target-select');
    var readout = document.getElementById('v5-readout');
    var toolsBody = document.getElementById('v5-tools-tbody');
    var partsBody = document.getElementById('v5-parts-tbody');
    var hwBody = document.getElementById('v5-hw-tbody');
    var hwEmpty = document.getElementById('v5-hw-empty-row');
    if (!svg || !focusSel) return;

    var v5 = bundle.visual_5_bootstrap_graph;
    var targets = v5.targets;

    function filterSupportTable(tbody, selId, emptyRow) {
      if (!tbody) return;
      var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-targets]'));
      var visible = 0;
      rows.forEach(function (tr) {
        var raw = tr.getAttribute('data-targets') || '';
        var list = raw ? raw.split(',') : [];
        var match = selId === 'all' || list.indexOf(selId) !== -1;
        tr.style.display = match ? '' : 'none';
        if (match) visible += 1;
        if (tr.classList) {
          if (selId !== 'all' && match) tr.classList.add('v5-row-match');
          else tr.classList.remove('v5-row-match');
        }
      });
      if (emptyRow) {
        var isEmpty = rows.length > 0 && visible === 0;
        emptyRow.hidden = !isEmpty;
        emptyRow.style.display = isEmpty ? '' : 'none';
      }
    }

    function render() {
      var selId = focusSel.value || 'all';
      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 880 444');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 880, height: 444, fill: '#fffdf8' }));
      svg.appendChild(svgEl('text', {
        x: 16, y: 22, 'font-size': 10.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e'
      }, 'LIVE OCE BOOTSTRAP GRAPH (' + v5.live_equipment_count + ' CATALOG ITEMS | ' + v5.tooling_count + ' TOOLS | ' + v5.shared_part_count + ' SHARED PARTS)'));

      // Left column: Source anchors
      var sources = [
        { id: 'SRC-TOOLS', y: 46, h: 92, title: v5.tooling_count + ' Shop Tools', sub: v5.total_shop_footprint_m2 + ' m2 | ' + v5.total_shop_power_kw + ' kW', fill: '#efe2b8' },
        { id: 'SRC-PARTS', y: 156, h: 102, title: v5.shared_part_count + ' Shared Parts', sub: 'OCE-CTL-01 + MPG-01', fill: '#cdd9e4' },
        { id: 'SRC-SW', y: 276, h: 86, title: 'SF1 / Host Safety', sub: 'safety.py [' + (v5.safety_py_present ? 'OK' : 'MISS') + '] | hpp [' + (v5.command_gate_hpp_present ? 'OK' : 'MISS') + ']', fill: '#e4f1e8' }
      ];
      sources.forEach(function (s) {
        svg.appendChild(svgEl('rect', { x: 20, y: s.y, width: 220, height: s.h, rx: 5, fill: s.fill, stroke: '#1f241e', 'stroke-width': 1.5 }));
        svg.appendChild(svgEl('text', { x: 32, y: s.y + 34, 'font-size': 10.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, s.title));
        svg.appendChild(svgEl('text', { x: 32, y: s.y + 56, 'font-size': 8.5, 'font-family': 'monospace', fill: '#565d53' }, s.sub));
      });

      // Right column: 9 ACMS Tier A / Facility / Rig Bootstrap Targets with [CAT]/[TGT] markers
      var startY = 40, rowH = 36;
      var activeTarget = null;
      targets.forEach(function (t, idx) {
        var ty = startY + idx * rowH;
        var isHit = selId === 'all' || selId === t.target_id;
        if (selId === t.target_id) activeTarget = t;
        var strokeC = isHit ? (t.in_live_catalog ? '#245a3d' : '#244b6d') : '#c9c3b2';
        var fillC = isHit ? (t.in_live_catalog ? '#e4f1e8' : '#e3ecf4') : '#f6f3ea';
        var tag = t.in_live_catalog ? '[CAT] ' : '[TGT] ';

        if (isHit) {
          svg.appendChild(svgEl('line', { x1: 240, y1: 92, x2: 430, y2: ty + 14, stroke: '#7d560f', 'stroke-width': 1.2, 'stroke-opacity': '0.7' }));
          svg.appendChild(svgEl('line', { x1: 240, y1: 207, x2: 430, y2: ty + 14, stroke: '#244b6d', 'stroke-width': 1.4, 'stroke-opacity': '0.8' }));
          svg.appendChild(svgEl('line', { x1: 240, y1: 319, x2: 430, y2: ty + 14, stroke: '#245a3d', 'stroke-width': 1.1, 'stroke-dasharray': '3 3', 'stroke-opacity': '0.7' }));
        }

        svg.appendChild(svgEl('rect', { x: 430, y: ty, width: 434, height: 28, rx: 4, fill: fillC, stroke: strokeC, 'stroke-width': isHit ? 1.5 : 1 }));
        svg.appendChild(svgEl('text', {
          x: 440, y: ty + 18, 'font-size': 9.2, 'font-family': 'monospace',
          'font-weight': isHit ? 'bold' : 'normal', fill: isHit ? '#1f241e' : '#565d53'
        }, tag + t.label + ' [' + t.tool_count + 'T / ' + t.part_count + 'P]'));
      });

      // Legend & conditional coverage summary strip
      var fullCov = v5.covered_tool_count === v5.tooling_count &&
        v5.covered_part_count === v5.shared_part_count &&
        !(v5.unknown_tool_ids && v5.unknown_tool_ids.length) &&
        !(v5.unknown_part_ids && v5.unknown_part_ids.length);
      var covColor = fullCov ? '#245a3d' : '#7d560f';
      var uncovAll = (v5.uncovered_tool_ids || []).concat(v5.uncovered_part_ids || []);
      var unkAll = (v5.unknown_tool_ids || []).concat(v5.unknown_part_ids || []);
      var gapBits = [];
      if (uncovAll.length) gapBits.push('uncovered: ' + uncovAll.join(', '));
      if (unkAll.length) gapBits.push('unknown: ' + unkAll.join(', '));
      var covNote = fullCov
        ? 'Coverage: ' + v5.covered_tool_count + '/' + v5.tooling_count + ' shop tools & ' + v5.covered_part_count + '/' + v5.shared_part_count + ' shared parts mapped cleanly.'
        : 'Coverage gap: ' + v5.covered_tool_count + '/' + v5.tooling_count + ' tools, ' + v5.covered_part_count + '/' + v5.shared_part_count + ' parts (' +
          (gapBits.join('; ') || 'mismatch') + ').';

      svg.appendChild(svgEl('line', { x1: 16, y1: 382, x2: 864, y2: 382, stroke: '#c9c3b2', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', {
        x: 20, y: 402, 'font-size': 9.2, 'font-family': 'monospace', fill: '#565d53'
      }, 'Legend: Green / [CAT] = live in equipment-database.json | Blue / [TGT] = concept target | T = tools, P = parts'));
      svg.appendChild(svgEl('text', {
        x: 20, y: 422, 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: covColor
      }, covNote));

      filterSupportTable(toolsBody, selId);
      filterSupportTable(partsBody, selId);
      filterSupportTable(hwBody, selId, hwEmpty);

      if (readout) {
        if (activeTarget) {
          readout.textContent = activeTarget.target_id + ' (' + activeTarget.catalog_status + '): ' +
            activeTarget.tool_count + ' tools [' + activeTarget.tool_ids.join(', ') + '] | ' +
            activeTarget.part_count + ' shared parts [' + activeTarget.part_ids.join(', ') + '].';
        } else {
          readout.textContent = 'All ' + targets.length + ' ACMS targets shown: ' + v5.covered_tool_count + '/' +
            v5.tooling_count + ' shop tools (' + v5.total_shop_footprint_m2 + ' m2, ' + v5.total_shop_power_kw +
            ' kW) and ' + v5.covered_part_count + '/' + v5.shared_part_count + ' shared SKUs.';
        }
      }
    }

    focusSel.addEventListener('change', render);
    render();
  }

  /* VISUAL 6: True-Scale 2D Metric Envelope & Turning-Circle Comparator */
  function initVisual6(bundle) {
    var svg = document.getElementById('v6-env-svg');
    var scopeSel = document.getElementById('v6-scope-filter');
    var readout = document.getElementById('v6-readout');
    var tbody = document.getElementById('v6-env-tbody');
    if (!svg || !scopeSel) return;

    var v6 = bundle.visual_6_envelope_comparator;
    var th = v6.thresholds;
    var machines = v6.machines;

    function render() {
      var scope = scopeSel.value || 'all';
      var list = machines.filter(function (m) {
        if (scope === 'indoor') return m.indoor_target;
        if (scope === 'clash') return m.contradiction_refs && m.contradiction_refs.length > 0;
        return true;
      });

      if (tbody) {
        var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-indoor]'));
        rows.forEach(function (tr) {
          var isIndoor = tr.getAttribute('data-indoor') === 'true';
          var isClash = tr.getAttribute('data-clash') === 'true';
          var show = scope === 'all' || (scope === 'indoor' && isIndoor) || (scope === 'clash' && isClash);
          tr.style.display = show ? '' : 'none';
        });
      }

      clearNode(svg);
      svg.setAttribute('viewBox', '0 0 900 444');
      svg.appendChild(svgEl('rect', { x: 0, y: 0, width: 900, height: 444, fill: '#fffdf8' }));
      svg.appendChild(svgEl('text', {
        x: 16, y: 22, 'font-size': 10.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e'
      }, 'TRUE-SCALE 2D METRIC ENVELOPE & TURNING-CIRCLE COMPARATOR (ENG-C04..C07)'));

      // Left chart: Width & Diagonal vs 1.20m door, 1.35m pinch, 1.80m turn node (x=220..560)
      var px0 = 220, pxScale = 86;
      svg.appendChild(svgEl('text', { x: px0, y: 46, 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#244b6d' }, 'PLAN WIDTH & DIAGONAL (m)'));

      var pThresholds = [
        { val: th.service_door_width_m, lbl: 'Door 1.20', col: '#9b3a24', ly: 62 },
        { val: th.gallery_pinch_width_m, lbl: 'Pinch 1.35', col: '#7d560f', ly: 76 },
        { val: th.gallery_primary_turn_m, lbl: 'Turn 1.80', col: '#245a3d', ly: 62 }
      ];
      pThresholds.forEach(function (t) {
        var tx = px0 + t.val * pxScale;
        svg.appendChild(svgEl('line', { x1: tx, y1: 82, x2: tx, y2: 374, stroke: t.col, 'stroke-width': 1.4, 'stroke-dasharray': '4 2' }));
        svg.appendChild(svgEl('text', { x: tx, y: t.ly, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: t.col }, t.lbl));
      });

      // Right chart: Height vs 2.10m ceiling (x=630..870)
      var hx0 = 630, hxScale = 90;
      svg.appendChild(svgEl('text', { x: hx0, y: 46, 'font-size': 9.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#244b6d' }, 'ELEVATION HEIGHT (m)'));
      var ceilX = hx0 + th.gallery_ceiling_height_m * hxScale;
      svg.appendChild(svgEl('line', { x1: ceilX, y1: 82, x2: ceilX, y2: 374, stroke: '#9b3a24', 'stroke-width': 1.6, 'stroke-dasharray': '4 2' }));
      svg.appendChild(svgEl('text', { x: ceilX, y: 66, 'text-anchor': 'middle', 'font-size': 8.5, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#9b3a24' }, 'Ceil 2.10m'));

      var yStart = 96, rowStep = 34;
      list.forEach(function (m, idx) {
        var y = yStart + idx * rowStep;
        var hasClash = m.contradiction_refs && m.contradiction_refs.length > 0;
        var badgeTxt = hasClash ? 'CLASH' : 'OK';
        var badgeBg = hasClash ? '#f6e7e2' : '#e4f1e8';
        var badgeFg = hasClash ? '#9b3a24' : '#245a3d';

        svg.appendChild(svgEl('text', { x: 14, y: y + 12, 'font-size': 9.2, 'font-family': 'monospace', 'font-weight': 'bold', fill: '#1f241e' }, m.id));
        svg.appendChild(svgEl('text', { x: 14, y: y + 24, 'font-size': 8, 'font-family': 'monospace', fill: '#565d53' }, m.scope));
        svg.appendChild(svgEl('rect', { x: 164, y: y + 4, width: 46, height: 14, rx: 3, fill: badgeBg, stroke: badgeFg, 'stroke-width': 1 }));
        svg.appendChild(svgEl('text', { x: 187, y: y + 14, 'text-anchor': 'middle', 'font-size': 8, 'font-family': 'monospace', 'font-weight': 'bold', fill: badgeFg }, badgeTxt));

        // Width bar (solid) + Diagonal bar (outline) + opaque halo behind value text
        var diagW = Math.min(m.diagonal_m, 3.85) * pxScale;
        var widW = m.width_m * pxScale;
        svg.appendChild(svgEl('rect', { x: px0, y: y + 4, width: diagW, height: 14, fill: '#ece7d8', stroke: m.color, 'stroke-width': 1 }));
        svg.appendChild(svgEl('rect', { x: px0, y: y + 4, width: widW, height: 14, fill: m.color, 'fill-opacity': '0.85' }));
        var planTxt = 'W=' + m.width_m.toFixed(2) + ' d=' + m.diagonal_m.toFixed(2);
        var planLblX = Math.min(px0 + diagW + 6, hx0 - 94);
        svg.appendChild(svgEl('rect', { x: planLblX - 3, y: y + 4, width: planTxt.length * 5.6 + 6, height: 14, rx: 2, fill: '#fffdf8' }));
        svg.appendChild(svgEl('text', { x: planLblX, y: y + 14.5, 'font-size': 8.5, 'font-family': 'monospace', fill: '#1f241e' }, planTxt));

        // Height bar + opaque halo behind height text
        var hW = m.height_m * hxScale;
        var ceilClash = m.height_m >= th.gallery_ceiling_height_m;
        svg.appendChild(svgEl('rect', { x: hx0, y: y + 4, width: hW, height: 14, fill: ceilClash ? '#9b3a24' : '#244b6d', 'fill-opacity': '0.85' }));
        var hTxt = m.height_m.toFixed(2) + 'm';
        svg.appendChild(svgEl('rect', { x: hx0 + hW + 3, y: y + 4, width: hTxt.length * 5.8 + 6, height: 14, rx: 2, fill: '#fffdf8' }));
        svg.appendChild(svgEl('text', { x: hx0 + hW + 6, y: y + 14.5, 'font-size': 8.5, 'font-family': 'monospace', 'font-weight': ceilClash ? 'bold' : 'normal', fill: ceilClash ? '#9b3a24' : '#1f241e' }, hTxt));
      });

      // Legend & footer strip
      svg.appendChild(svgEl('line', { x1: 14, y1: 386, x2: 886, y2: 386, stroke: '#c9c3b2', 'stroke-width': 1 }));
      svg.appendChild(svgEl('text', {
        x: 16, y: 406, 'font-size': 8.8, 'font-family': 'monospace', fill: '#1f241e'
      }, 'Legend: Solid bar = plan width | Light bar = plan diagonal | Red height = >=2.10 m ceiling clash | Blue height = <2.10 m | CLASH/OK = ENG-C04..C07'));
      svg.appendChild(svgEl('text', {
        x: 16, y: 426, 'font-size': 8.8, 'font-family': 'monospace', fill: '#9b3a24'
      }, 'MC-12, MC-13, MC-14 (S4B) remain TBD envelopes (ENG-C09) and are omitted from true-scale bars until dimensioned.'));

      if (readout) {
        readout.textContent = 'Showing ' + list.length + ' of ' + machines.length +
          ' modeled envelopes (scope=' + scope + ').';
      }
    }

    scopeSel.addEventListener('change', render);
    render();
  }

  function main() {
    var bundle = parseBundle();
    if (!bundle) return;
    initTabs();
    initVisual1(bundle);
    initVisual2(bundle);
    initVisual3();
    initVisual4();
    initVisual5(bundle);
    initVisual6(bundle);
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', main);
    } else {
      main();
    }
  }
})();
"""

SCRIPT_BODY = "\n" + SCRIPT + "\n"
SCRIPT_CSP_HASH = base64.b64encode(hashlib.sha256(SCRIPT_BODY.encode("utf-8")).digest()).decode("ascii")
CSP_POLICY = (
    "default-src 'none'; "
    "img-src 'self' data:; "
    "style-src 'unsafe-inline'; "
    f"script-src 'sha256-{SCRIPT_CSP_HASH}'; "
    "base-uri 'none'; "
    "form-action 'none'"
)


def render_supply_equipment_html(
    bundle: dict[str, object],
    root: str | Path | None = None,
    out: str | Path | None = None,
) -> str:
    """Render the standalone offline interactive Supply & Equipment Studio HTML."""
    resolved_root = discover_root(root)
    if out is None:
        base = (resolved_root / SUPPLY_HTML_REL).parent.resolve()
    else:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = resolved_root / out_path
        base = out_path.parent.resolve()

    v1 = bundle["visual_1_materials_usgs"]
    v2 = bundle["visual_2_pit_to_site"]
    v3 = bundle["visual_3_site_layout"]
    v4 = bundle["visual_4_equipment_matrix"]
    v5 = bundle["visual_5_bootstrap_graph"]
    v6 = bundle["visual_6_envelope_comparator"]

    gates_signed = int(bundle["gates_signed"])
    gates_total = int(bundle["gates_total"])
    gates_unsigned = int(bundle.get("gates_unsigned", max(0, gates_total - gates_signed)))

    index_href = _esc(_href("docs/index.html", resolved_root, base))
    eng_href = _esc(_href("docs/acms-engineering.html", resolved_root, base))
    workcell_href = _esc(_href("docs/acms-workcell.html", resolved_root, base))
    comp_href = _esc(_href("docs/acms-oce-engineering.md", resolved_root, base))
    status_href = _esc(_href("docs/engineering-status.md", resolved_root, base))
    crosswalk_href = _esc(_href("docs/validation-and-release.md", resolved_root, base))

    # Visual 1 material rows
    mat_rows_html: list[str] = []
    for m in v1["materials"]:
        prov_list = m.get("province_ids") or [m["province_id"]]
        mat_rows_html.append(
            f'<tr data-group="{_esc(m["group"])}" data-bn="{_esc(m["bottleneck_rank"])}">'
            f'<th scope="row" class="mono">{_esc(m["id"])}</th>'
            f'<td>{_esc(m["name"])}</td>'
            f'<td>{_esc(m["group"])}</td>'
            f'<td class="mono">{_esc(", ".join(str(pid) for pid in prov_list))}</td>'
            f'<td>{_esc(m["us_output"])}</td>'
            f'<td>{_esc(m["import_reliance"])}</td>'
            f'<td class="mono">{_esc(m["energy_gj_t"])} GJ/t</td>'
            f'<td class="mono">{_esc(m["automation_1_5"])}/5</td>'
            f'<td class="mono">#{_esc(m["bottleneck_rank"])}</td>'
            f'<td><span class="pill pill-info">{_esc(m["epistemic_label"])}</span></td>'
            '</tr>'
        )
    mat_rows_html.append(
        '<tr id="v1-empty-row" class="empty-row" hidden style="display:none">'
        '<td colspan="10">No DD03 materials match the selected Material Group and Scale Bottleneck filters. Use "Reset filters" to view all 17 materials.</td>'
        '</tr>'
    )

    bn_cards_html: list[str] = []
    for b in v1["bottlenecks"]:
        bn_cards_html.append(
            '<div class="card">'
            f'<h4>#{_esc(b["rank"])} {_esc(b["title"])} <span class="pill pill-warn">{_esc(b["epistemic_label"])}</span></h4>'
            f'<p>{_esc(b["metric"])}</p>'
            f'<p class="mono">{_esc(b["lead_time"])}</p>'
            '</div>'
        )

    # Visual 2 stage & contradiction rows
    stage_rows_html = "".join(
        "<tr>"
        f'<th scope="row" class="mono">{_esc(s["stage"])}</th>'
        f'<td><strong>{_esc(s["name"])}</strong></td>'
        f'<td class="mono">{_esc(s["distance"])}</td>'
        f'<td>{_esc(s["assets"])}</td>'
        f'<td>{_esc(s["buffers"])}</td>'
        f'<td class="mono">{_esc(s["gate"])}</td>'
        "</tr>"
        for s in v2["stages"]
    )
    sup_c_rows_html = "".join(
        "<tr>"
        f'<th scope="row" class="mono">{_esc(c["id"])}</th>'
        f'<td><span class="pill {"pill-crit" if str(c["severity"]).upper() == "HIGH" else ("pill-warn" if str(c["severity"]).upper() == "MEDIUM" else "pill-info")}">{_esc(c["severity"])}</span></td>'
        f'<td><strong>{_esc(c["title"])}</strong><br>{_esc(c["delta_summary"])}</td>'
        f'<td class="mono">{_esc(c["dd03_basis"])} vs. {_esc(c["v1_dd04_basis"])}</td>'
        f'<td>{_esc(c["resolution"])}</td>'
        "</tr>"
        for c in v2["contradictions"]
    )

    # Visual 3 static fallback summary rows (metric zones & S5 ring)
    v3_static_rows = (
        ("Build Pad Envelope", "80 x 50 m (0.40 ha / 4,000 m^2)", "20 t gate handshake, wheel wash, guard cabin"),
        ("Build Cell & Exclusion", f'{v3["build_cell_m"][0]:g} x {v3["build_cell_m"][1]:g} m cell + {v3["exclusion_ring_m"]:g} m ring', f'{v3["fence_height_m"]:g} m perimeter fence; crane slew interlock zone'),
        ("Survey Pillar Grid", f'{v3["survey_pillars"]} pillars on {v3["survey_grid_m"]:g} m grid', "Unobstructed perimeter outside buffer, exclusion ring & rack"),
        ("Covered Material Buffer", f'{v3["material_buffer_m"][0]:g} x {v3["material_buffer_m"][1]:g} m', "420 t/pad (V1) / ~40 container moves (SUP-C03)"),
        ("Cassette Rack & Staging", f'{v3["cassette_rack_m"][0]:g} x {v3["cassette_rack_m"][1]:g} m rack; {v3["module_staging_m"][1]:g} x {v3["module_staging_m"][0]:g} m staging', "Prefab wall/floor cassettes & utility pods"),
        ("MC-11 Edge Batcher", f'{v3["mc11_silo_t"]} t silo; {v3["mc11_washout_m3"]} m^3 washout', "45 kW, 20 m^3/h pump at build cell edge"),
        ("MC-10 Microgrid & Fleet Bays", f'{v3["mc10_buffer_kwh_range"][0]}-{v3["mc10_buffer_kwh_range"][1]} kWh; {v3["charging_bays"]} charge bays; {v3["maintenance_bay_m"][0]:g} x {v3["maintenance_bay_m"][1]:g} m maint', "Dual-bank 4h reserve + 2h peak shave; 4-bay waste segregation"),
        ("S5 Lifecycle Ring", f'Depot {v3["s5_cluster_depot_m2"]} m^2 | Store {v3["s5_cluster_store_m2"]} m^2 | Refurb {v3["s5_refurb_shop_m2"]} m^2', "Per 5,000 m^2 cluster & 50,000 m^2 region; ACC-011/012/013"),
    )
    v3_rows_html = "".join(
        f'<tr><th scope="row">{_esc(zone)}</th><td class="mono">{_esc(dim)}</td><td>{_esc(note)}</td></tr>'
        for zone, dim, note in v3_static_rows
    )

    scale_opts = "".join(
        f'<option value="{_esc(s["id"])}"{" selected" if s["id"] == "10K_YR" else ""}>{_esc(s["label"])}</option>'
        for s in v2["scales"]
    )
    binder_opts = "".join(
        f'<option value="{_esc(b["id"])}"{" selected" if b["id"] == "LC3" else ""}>{_esc(b["label"])}</option>'
        for b in v2["binders"]
    )

    # Visual 4 matrix rows
    v4_rows_html: list[str] = []
    for r in v4["rows"]:
        st = str(r["oce_catalog_status"])
        st_cls = "pill-ok" if st.startswith(("modeled_concept", "attachment_concept")) else ("pill-warn" if "placeholder" in st else "pill-info")
        bf_txt = ", ".join(r["bunker_overlap_labels"]) if r["bunker_overlap_labels"] else "-"
        c_txt = ", ".join(r["contradictions"]) if r["contradictions"] else "-"
        v4_rows_html.append(
            f'<tr data-tier="{_esc(r["tier"])}" data-stage="{_esc(r["stage"])}">'
            f'<th scope="row" class="mono">{_esc(r["id"])}</th>'
            f'<td><span class="pill pill-info">{_esc(r["tier"])}</span></td>'
            f'<td class="mono">{_esc(r["stage"])}</td>'
            f'<td><strong>{_esc(r["name"])}</strong><br><span class="mono">{_esc(r["spec_summary"])}</span></td>'
            f'<td><span class="pill {st_cls}">{_esc(st)}</span>'
            + (
                f'<br><span class="mono">{_esc(r["hardware_package_dir"])} ({_esc(r["bom_item_count"])} BOM, OpenSCAD)</span>'
                if r.get("hardware_package_dir")
                else ""
            )
            + '</td>'
            f'<td class="mono">{_esc(bf_txt)}</td>'
            f'<td class="mono">{_esc(c_txt)}</td>'
            f'<td><span class="pill pill-warn">{_esc(r["epistemic_label"])}</span></td>'
            '</tr>'
        )
    v4_rows_html.append(
        '<tr id="v4-empty-row" class="empty-row" hidden style="display:none">'
        '<td colspan="8">No equipment classes or P-1 rigs match the selected Tier and Stage filters. Use "Reset filters" to view all 49 rows.</td>'
        '</tr>'
    )

    # Visual 5 options, safety badges, & tool/part tables
    safety_badge = (
        '<span class="pill pill-ok">PRESENT</span>'
        if v5.get("safety_py_present")
        else '<span class="pill pill-fail">MISSING</span>'
    )
    cmd_gate_badge = (
        '<span class="pill pill-ok">PRESENT</span>'
        if v5.get("command_gate_hpp_present")
        else '<span class="pill pill-fail">MISSING</span>'
    )
    v5_opts = '<option value="all">All 9 ACMS Tier A / Facility / P-1 Targets</option>' + "".join(
        f'<option value="{_esc(t["target_id"])}">{_esc(t["label"])}</option>'
        for t in v5["targets"]
    )
    tool_rows_html = "".join(
        f'<tr data-targets="{_esc(",".join(t["bootstrapped_targets"]))}">'
        f'<th scope="row" class="mono">{_esc(t["tooling_id"])}</th>'
        f'<td>{_esc(t["name"])}</td>'
        f'<td>{_esc(t["category"])}</td>'
        f'<td class="mono">{_esc(t["footprint_m2"])} m2</td>'
        f'<td class="mono">{_esc(t["power_kw"])} kW</td>'
        f'<td class="mono">{_esc(", ".join(t["bootstrapped_targets"]))}</td>'
        "</tr>"
        for t in v5["tools"]
    )
    part_rows_html = "".join(
        f'<tr data-targets="{_esc(",".join(p["bootstrapped_targets"]))}">'
        f'<th scope="row" class="mono">{_esc(p["part_id"])}</th>'
        f'<td>{_esc(p["name"])}</td>'
        f'<td>{_esc(p["subsystem_family"])}</td>'
        f'<td class="mono">{_esc(p["material_id"])}</td>'
        f'<td class="mono">{_esc(p["unit_mass_kg"])} kg</td>'
        f'<td class="mono">{_esc(", ".join(p["bootstrapped_targets"]))}</td>'
        "</tr>"
        for p in v5["shared_parts"]
    )

    tier_a_hw_rows: list[str] = []
    for hw in v5.get("tier_a_hardware_packages", []):
        clashes = hw.get("surfaced_contradictions") or []
        if clashes:
            clash_cell = f'<span class="pill pill-crit">{_esc(", ".join(clashes))}</span>'
        elif hw.get("screen_budget_exceeded"):
            clash_cell = '<span class="pill pill-warn">Screen budget exceeded (R0)</span>'
        else:
            clash_cell = '<span class="pill pill-info">No gallery clash (R0 unreviewed)</span>'
        tier_a_hw_rows.append(
            f'<tr data-targets="{_esc(hw["equipment_id"])}">'
            f'<th scope="row" class="mono">{_esc(hw["equipment_id"])}</th>'
            f'<td class="mono">{_esc(hw["hardware_package_dir"])}</td>'
            f'<td class="mono">{_esc(hw["concept_scad_path"])}</td>'
            f'<td class="mono">{_esc(hw["bom_item_count"])}</td>'
            f'<td class="mono">{_esc(hw["analysis_id"])}</td>'
            f'<td>{_esc(hw["headline_metric"])}</td>'
            f"<td>{clash_cell}</td>"
            "</tr>"
        )
    if not tier_a_hw_rows:
        tier_a_hw_rows.append(
            '<tr><td colspan="7" class="mono">Optional Tier A synthetic analysis inputs omitted in minimal scoped checkout.</td></tr>'
        )
    else:
        tier_a_hw_rows.append(
            '<tr id="v5-hw-empty-row" class="empty-row" hidden style="display:none">'
            '<td colspan="7">Selected target does not yet have a 12-file hardware/acms-*/ package (R0 concept target / rig). Select one of the 5 Tier A ACMS machines or "All 9" to view packages.</td>'
            "</tr>"
        )
    tier_a_hw_rows_html = "".join(tier_a_hw_rows)

    # Visual 6 machine envelope rows
    v6_rows_html = "".join(
        f'<tr data-indoor="{"true" if m["indoor_target"] else "false"}" data-clash="{"true" if m["contradiction_refs"] else "false"}">'
        f'<th scope="row" class="mono">{_esc(m["id"])}</th>'
        f'<td>{_esc(m["scope"])}</td>'
        f'<td class="mono">{_esc(m["length_m"])} x {_esc(m["width_m"])} x {_esc(m["height_m"])} m</td>'
        f'<td class="mono">{_esc(m["diagonal_m"])} m</td>'
        f'<td class="mono">{_esc(", ".join(m["contradiction_refs"]) if m["contradiction_refs"] else "-")}</td>'
        f'<td>{_esc(m["note"])}</td>'
        "</tr>"
        for m in v6["machines"]
    )

    inline_json = _safe_inline_json(_trim_supply_bundle_for_html(bundle))
    rendered = f"""<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
<title>ACMS-01 Supply Chain, Materials &amp; Equipment Studio - Open Construction Equipment</title>
<style>{STYLE}</style>
<noscript><style>[role="tabpanel"][hidden]{{display:block!important;content-visibility:visible!important;}}.tablist,.controls,.js-only-viz{{display:none!important;}}</style></noscript>
</head>
<body>
<a class="skip" href="#main-content">Skip to main content</a>
<div class="wrap">
<header class="mast">
  <p class="eyebrow">Open Construction Equipment | ACMS-01 Supply &amp; Equipment Studio - AI-Assisted Offline Simulation</p>
  <h1>Materials, Pit-to-Site Logistics &amp; Equipment-to-Build Matrix</h1>
  <p class="dek">
    AI-authored, concept-only offline studio covering all 17 <code>DD03</code> building materials,
    USGS MCS 2025 US regional provinces, pit-to-site mass/energy flows, metric build-site layout,
    39 equipment/plant classes + 10 <code>P-1</code> verification rigs, live OCE catalog bootstrap
    (17 shop tools + 26 shared parts), and 2D metric envelope clearances.
  </p>
  <nav class="meta-links" aria-label="Companion studios and docs">
    <a href="{index_href}">OCE Explorer Showroom</a>
    <a href="{eng_href}">ACMS-01 Engineering Studio</a>
    <a href="{workcell_href}">ACMS-01 Workcell Studio</a>
    <a href="{comp_href}">Companion Engineering Report</a>
    <a href="{status_href}">Engineering Status</a>
    <a href="{crosswalk_href}">Gate Crosswalk</a>
  </nav>
</header>

<main id="main-content">
  <div class="banner" role="note">
    <strong>SIMULATED_UNREVIEWED | Readiness R0 | AI-authored concept simulation (agent-run analysis, not owner approval).</strong>
    Compliance verdict remains <strong>{_esc(bundle["verdict"])}</strong> ({_esc(gates_signed)}/{_esc(gates_total)} ACMS gates signed; {_esc(gates_unsigned)}/{_esc(gates_total)} <strong>unsigned</strong>).
    <code>BUNKER-01</code> stays <strong>non-habitable</strong>. Evidence grades: <strong>C cited</strong> &amp; <strong>D asserted</strong> only;
    every numeric figure is <code>target</code>, <code>assumption</code>, <code>TBD</code>, <code>arithmetic pin</code>, <code>simulated</code>, or <code>cited</code>.
  </div>
  <div class="archetype-banner" role="note">{_esc(v1["banner"])}</div>

  <noscript>
    <p class="note">JavaScript is disabled. Interactive SVG charts and filters are hidden; all audited tables for Visuals 1-6 remain readable below.</p>
  </noscript>

  <section class="kpi-strip" aria-label="Supply and equipment headline metrics">
    <div class="kpi"><span class="val">{_esc(v1["material_count"])}</span><span class="lbl">DD03 building materials (9 US provinces)</span></div>
    <div class="kpi"><span class="val bad">{_esc(len(v2["contradictions"]))}</span><span class="lbl">Verified supply contradictions (SUP-C01..C03)</span></div>
    <div class="kpi"><span class="val">{_esc(v4["equipment_class_count"])} + {_esc(v4["p1_rig_count"])}</span><span class="lbl">Equipment classes (11A/17B/11C) + P-1 rigs</span></div>
    <div class="kpi"><span class="val ok">{_esc(v5["tooling_count"])} / {_esc(v5["shared_part_count"])}</span><span class="lbl">Live OCE shop tools / shared parts</span></div>
    <div class="kpi"><span class="val">{_esc(v5["live_equipment_count"])}</span><span class="lbl">Live catalog entries in equipment-database.json</span></div>
    <div class="kpi"><span class="val bad">{_esc(bundle["verdict"])}</span><span class="lbl">Verdict ({_esc(gates_signed)}/{_esc(gates_total)} gates signed)</span></div>
  </section>

  <div class="tablist" role="tablist" aria-label="Supply and equipment visuals">
    <button type="button" role="tab" id="tab-v1" aria-controls="panel-v1" aria-selected="true" tabindex="0">1. Mineral Belt &amp; Materials</button>
    <button type="button" role="tab" id="tab-v2" aria-controls="panel-v2" aria-selected="false" tabindex="-1">2. Pit-to-Site &amp; SUP-C01..C03</button>
    <button type="button" role="tab" id="tab-v3" aria-controls="panel-v3" aria-selected="false" tabindex="-1">3. Metric Site &amp; S5 Ring</button>
    <button type="button" role="tab" id="tab-v4" aria-controls="panel-v4" aria-selected="false" tabindex="-1">4. 39+10 Equipment Matrix</button>
    <button type="button" role="tab" id="tab-v5" aria-controls="panel-v5" aria-selected="false" tabindex="-1">5. OCE Bootstrap Graph</button>
    <button type="button" role="tab" id="tab-v6" aria-controls="panel-v6" aria-selected="false" tabindex="-1">6. 2D Envelope Comparator</button>
  </div>

  <!-- VISUAL 1 -->
  <section role="tabpanel" id="panel-v1" aria-labelledby="tab-v1">
    <div class="panel-body">
      <h2>Visual 1 - Coordinate-Free US Mineral-Belt &amp; Freight-Corridor Archetype Map</h2>
      <p>All 17 <code>DD03</code> building materials grounded in USGS Mineral Commodity Summaries 2025 US output context. Zero private coordinates, addresses, APNs, or geohashes.</p>
      <div class="controls">
        <label for="v1-group-filter">Material Group:
          <select id="v1-group-filter">
            <option value="all">All 17 Materials</option>
            <option value="Structure">Structure (ST-01..04)</option>
            <option value="Envelope">Envelope (EN-01..04)</option>
            <option value="Utilities">Utilities (UT-01,03,04,05)</option>
            <option value="Interiors">Interiors (IN-01..03)</option>
            <option value="Sealants &amp; Coatings">Sealants &amp; Coatings (SE-01..02)</option>
          </select>
        </label>
        <label for="v1-bottleneck-filter">Scale Bottleneck:
          <select id="v1-bottleneck-filter">
            <option value="all">All Ranked Bottlenecks (#1-#5)</option>
            <option value="1">#1 Clinker kilns</option>
            <option value="2">#2 Washed ASR spec sand</option>
            <option value="3">#3 Copper refining</option>
            <option value="4">#4 Mainline rail</option>
            <option value="5">#5 Certified plant/machine technicians</option>
          </select>
        </label>
        <button type="button" id="v1-reset-filters" hidden>Reset filters</button>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="v1-map-svg" role="img" aria-label="Coordinate-free US regional mineral-belt and freight-corridor archetype map"></svg>
        <p id="v1-readout" class="mono" aria-live="polite"></p>
      </div>
      <h3>Ranked Scale Bottlenecks (#1-#5)</h3>
      <div class="grid-2">{"".join(bn_cards_html)}</div>
      <div tabindex="0" role="region" aria-labelledby="cap-v1" class="table-wrapper">
        <table>
          <caption id="cap-v1">All 17 DD03 building materials with US output, import reliance, primary energy, and automation readiness</caption>
          <thead><tr><th scope="col">ID</th><th scope="col">Material</th><th scope="col">Group</th><th scope="col">Province(s)</th><th scope="col">US Output Context</th><th scope="col">Import Reliance</th><th scope="col">Energy</th><th scope="col">Auto</th><th scope="col">Bottleneck</th><th scope="col">Label</th></tr></thead>
          <tbody id="v1-mat-tbody">{"".join(mat_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- VISUAL 2 -->
  <section role="tabpanel" id="panel-v2" aria-labelledby="tab-v2" hidden="until-found">
    <div class="panel-body">
      <h2>Visual 2 - Pit-to-Site Topology, Mass/Energy Flow &amp; Supply Contradictions</h2>
      <p>Interactive flow from <code>S1</code> (&lt;=80 km) through <code>S2</code> hub, <code>S3</code> 100-car unit train &amp; last-mile (&lt;=120 km), <code>S4</code> prefab hall (&lt;=45 min) &amp; site buffer, to <code>S5</code> lifecycle depot/store/refurb &amp; reverse haul.</p>
      <div class="controls">
        <label for="v2-scale-select">Build Scale: <select id="v2-scale-select">{scale_opts}</select></label>
        <label for="v2-binder-select">Binder System: <select id="v2-binder-select">{binder_opts}</select></label>
        <label for="v2-truck-select">Site Truck Limit:
          <select id="v2-truck-select">
            <option value="25">DD03 Assumption (25 t)</option>
            <option value="20" selected>v1 / DD04 Site Cap (20 t)</option>
          </select>
        </label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="v2-flow-svg" role="img" aria-label="Pit-to-site S1 through S5 mass and energy flow diagram"></svg>
        <p id="v2-readout" class="mono" aria-live="polite"></p>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-supc" class="table-wrapper">
        <table>
          <caption id="cap-supc">Verified supply-chain contradictions (SUP-C01 through SUP-C03)</caption>
          <thead><tr><th scope="col">ID</th><th scope="col">Severity</th><th scope="col">Contradiction &amp; Delta</th><th scope="col">DD03 vs. v1/DD04 Basis</th><th scope="col">Candidate Resolution</th></tr></thead>
          <tbody>{sup_c_rows_html}</tbody>
        </table>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-stages" class="table-wrapper">
        <table>
          <caption id="cap-stages">Five-stage pit-to-site and reverse-haul topology (DD03 &amp; architecture-v1)</caption>
          <thead><tr><th scope="col">Stage</th><th scope="col">Name</th><th scope="col">Distance</th><th scope="col">Key Assets</th><th scope="col">Buffers &amp; Controls</th><th scope="col">Gate</th></tr></thead>
          <tbody>{stage_rows_html}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- VISUAL 3 -->
  <section role="tabpanel" id="panel-v3" aria-labelledby="tab-v3" hidden="until-found">
    <div class="panel-body">
      <h2>Visual 3 - True-Scale 2D Metric Build-Site, Batcher &amp; S5 Lifecycle Ring</h2>
      <p>Replaces DD04&apos;s ASCII sketch with a true-scale <code>80 x 50 m = 0.40 ha</code> metric layout: <code>18 x 14 m</code> build cell, <code>3 m</code> exclusion ring, <code>2.4 m</code> fence, 8 unobstructed survey pillars on <code>30 m</code> grid, crane slew interlock, <code>MC-11</code> batcher (<code>30 t</code> silo / <code>2 m^3</code> washout), <code>MC-10</code> dual-bank <code>480-1,720 kWh</code> microgrid + 6 charging bays, <code>30 x 12 m</code> covered buffer, <code>20 x 6 m</code> cassette rack, <code>12 x 3 m</code> module staging, and <code>S5</code> depot/store/refurb ring.</p>
      <div class="controls">
        <label for="v3-layer-select">Focus Layer:
          <select id="v3-layer-select">
            <option value="all">All Site Zones + S5 Lifecycle Ring</option>
            <option value="build">Build Cell, Pillars &amp; MC-11 Batcher</option>
            <option value="power">MC-10 Dual-Bank Microgrid &amp; Charging Bays</option>
          </select>
        </label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="v3-site-svg" role="img" aria-label="True-scale 2D metric build-site layout and S5 lifecycle ring"></svg>
        <p id="v3-readout" class="mono" aria-live="polite"></p>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-v3" class="table-wrapper">
        <table>
          <caption id="cap-v3">Metric build-site zones (80 x 50 m = 0.40 ha pad) and S5 lifecycle ring summary</caption>
          <thead><tr><th scope="col">Zone / Facility</th><th scope="col">Metric Envelope / Capacity</th><th scope="col">Operational Constraint</th></tr></thead>
          <tbody>{v3_rows_html}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- VISUAL 4 -->
  <section role="tabpanel" id="panel-v4" aria-labelledby="tab-v4" hidden="until-found">
    <div class="panel-body">
      <h2>Visual 4 - Stage S1-S5 + P-1 Equipment-to-Build Matrix (39 Classes + 10 P-1 Rigs)</h2>
      <p>Filterable capability &amp; gap matrix across Tier A (<code>11</code> OCE workshop-buildable classes), Tier B (<code>17</code> precision robotics/modules), Tier C (<code>11</code> heavy mining/process/rail partner classes), and <code>10</code> <code>P-1</code> verification rigs (<code>T1-T10</code>).</p>
      <div class="controls">
        <label for="v4-tier-filter">Tier:
          <select id="v4-tier-filter">
            <option value="all">All Tiers (39 Classes + 10 P-1 Rigs = 49)</option>
            <option value="Tier A">Tier A (11 OCE Workshop-Buildable)</option>
            <option value="Tier B">Tier B (17 Precision Robotics &amp; Modules)</option>
            <option value="Tier C">Tier C (11 Heavy Mining / Process / Rail)</option>
            <option value="P-1 Rig">P-1 Verification Rigs (10 Rigs)</option>
          </select>
        </label>
        <label for="v4-stage-filter">Stage:
          <select id="v4-stage-filter">
            <option value="all">All Stages</option>
            <option value="S1">S1 Material Production</option>
            <option value="S2">S2 Regional Hub</option>
            <option value="S3">S3 Rail &amp; Haul</option>
            <option value="S4">S4 Build &amp; Fit-Out</option>
            <option value="S5">S5 Maintenance</option>
            <option value="P-1">P-1 Rigs</option>
          </select>
        </label>
        <button type="button" id="v4-reset-filters" hidden>Reset filters</button>
      </div>
      <p id="v4-count" class="mono" aria-live="polite">Showing {_esc(v4["total_rows"])} of {_esc(v4["total_rows"])} rows.</p>
      <div tabindex="0" role="region" aria-labelledby="cap-v4" class="table-wrapper">
        <table>
          <caption id="cap-v4">Complete 39 equipment/plant/facility classes + 10 P-1 rigs linked to OCE catalog, BUNKER-01 BF-001..008, and ENG/SUP contradictions</caption>
          <thead><tr><th scope="col">ID</th><th scope="col">Tier</th><th scope="col">Stage</th><th scope="col">Equipment / Facility Class &amp; Spec</th><th scope="col">OCE Catalog Status</th><th scope="col">BUNKER-01 BF</th><th scope="col">Contradictions</th><th scope="col">Label</th></tr></thead>
          <tbody id="v4-matrix-tbody">{"".join(v4_rows_html)}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- VISUAL 5 -->
  <section role="tabpanel" id="panel-v5" aria-labelledby="tab-v5" hidden="until-found">
    <div class="panel-body">
      <h2>Visual 5 - Live OCE Shared-Part &amp; Shop-Tooling Bootstrap Graph</h2>
      <p>Driven live from <code>hardware/catalog/equipment-database.json</code> ({_esc(v5["live_equipment_count"])} equipment entries, {_esc(v5["tooling_count"])} shop tools totaling {_esc(v5["total_shop_footprint_m2"])} m^2 and {_esc(v5["total_shop_power_kw"])} kW, {_esc(v5["shared_part_count"])} shared SKUs) plus live confined checks: <code>safety.py</code> {safety_badge} and <code>command_gate.hpp</code> {cmd_gate_badge}.</p>
      <div class="controls">
        <label for="v5-target-select">Highlight Target: <select id="v5-target-select">{v5_opts}</select></label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="v5-graph-svg" role="img" aria-label="Live OCE shop tooling and shared parts bootstrap graph"></svg>
        <p id="v5-readout" class="mono" aria-live="polite"></p>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-tools" class="table-wrapper">
        <table>
          <caption id="cap-tools">All {_esc(v5["tooling_count"])} OCE shop tools from hardware/catalog/equipment-database.json</caption>
          <thead><tr><th scope="col">Tool ID</th><th scope="col">Name</th><th scope="col">Category</th><th scope="col">Footprint</th><th scope="col">Power</th><th scope="col">ACMS Targets Bootstrapped</th></tr></thead>
          <tbody id="v5-tools-tbody">{tool_rows_html}</tbody>
        </table>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-parts" class="table-wrapper">
        <table>
          <caption id="cap-parts">All {_esc(v5["shared_part_count"])} shared parts from hardware/catalog/equipment-database.json</caption>
          <thead><tr><th scope="col">Part ID</th><th scope="col">Name</th><th scope="col">Subsystem</th><th scope="col">Material</th><th scope="col">Unit Mass</th><th scope="col">ACMS Targets Bootstrapped</th></tr></thead>
          <tbody id="v5-parts-tbody">{part_rows_html}</tbody>
        </table>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-v5-hw" class="table-wrapper">
        <table>
          <caption id="cap-v5-hw">Live 12-file Tier A ACMS hardware packages under hardware/acms-*/ (R0 concept-only OpenSCAD CAD + UNREVIEWED SI screens)</caption>
          <thead><tr><th scope="col">Equipment ID</th><th scope="col">Package Dir</th><th scope="col">OpenSCAD CAD</th><th scope="col">BOM Items</th><th scope="col">Analysis ID</th><th scope="col">SI Headline Readout</th><th scope="col">Surfaced Clashes</th></tr></thead>
          <tbody id="v5-hw-tbody">{tier_a_hw_rows_html}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- VISUAL 6 -->
  <section role="tabpanel" id="panel-v6" aria-labelledby="tab-v6" hidden="until-found">
    <div class="panel-body">
      <h2>Visual 6 - True-Scale 2D Metric Envelope &amp; Turning-Circle Comparator</h2>
      <p>Plots machine <code>L x W x H</code> envelopes and turning diagonals directly against <code>1.20 m</code> service door, <code>1.35 m</code> pinch, <code>1.80 m</code> turn node, and <code>2.10 m</code> gallery ceiling (<code>ENG-C04..C07</code>).</p>
      <div class="controls">
        <label for="v6-scope-filter">Machine Scope:
          <select id="v6-scope-filter">
            <option value="all">All Modeled Machines &amp; Cartridges</option>
            <option value="indoor">Indoor / Gallery Candidates Only</option>
            <option value="clash">Envelope Clashes Only (ENG-C04..C07)</option>
          </select>
        </label>
      </div>
      <div class="viz-box js-only-viz">
        <svg id="v6-env-svg" role="img" aria-label="True-scale 2D metric envelope and turning-circle comparator"></svg>
        <p id="v6-readout" class="mono" aria-live="polite">Showing {_esc(len(v6["machines"]))} of {_esc(len(v6["machines"]))} modeled envelopes (scope=all).</p>
      </div>
      <div tabindex="0" role="region" aria-labelledby="cap-v6" class="table-wrapper">
        <table>
          <caption id="cap-v6">Machine and cartridge metric envelopes vs. normative building clearances</caption>
          <thead><tr><th scope="col">ID</th><th scope="col">Scope</th><th scope="col">L x W x H</th><th scope="col">Plan Diagonal</th><th scope="col">Contradictions</th><th scope="col">Clearance Note</th></tr></thead>
          <tbody id="v6-env-tbody">{v6_rows_html}</tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<footer>
  Generated deterministically offline by <code>PYTHONPATH=src python3 -m open_construction_equipment acms-supply</code>.
  License: CC-BY-SA-4.0 / Apache-2.0 / CERN-OHL-S-2.0 (repository <code>LICENSE</code>, <code>NOTICE.md</code>, <code>LICENSES/</code>).
  AI-assisted concept-only simulation (not owner approval or physical validation) - verdict remains <strong>{_esc(bundle["verdict"])}</strong>.
</footer>
</div>
<script type="application/json" id="acms-supply-bundle">
{inline_json}
</script>
<script>{SCRIPT_BODY}</script>
</body>
</html>
"""
    if not rendered.isascii():
        raise ValueError("rendered acms-supply-equipment HTML must be pure ASCII")
    return rendered


def supply_equipment_html_path(root: str | Path | None = None, out_path: str | Path | None = None) -> Path:
    resolved = discover_root(root)
    if out_path is None:
        return resolved / SUPPLY_HTML_REL
    raw = Path(out_path)
    return raw if raw.is_absolute() else resolved / raw


def write_supply_equipment_studio(
    root: str | Path | None = None,
    out_path: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> tuple[Path, int, dict[str, object]]:
    resolved = discover_root(root)
    target = supply_equipment_html_path(resolved, out_path)
    raw_out = None if out_path is None else str(out_path)
    path_err = validate_html_out_path(
        target,
        root=resolved,
        raw_out=raw_out,
        confine_relative_to_root=out_path is not None and not Path(out_path).is_absolute(),
    )
    if path_err is not None:
        raise ValueError(path_err)
    data = build_supply_equipment_bundle(resolved) if bundle is None else bundle
    rendered_text = render_supply_equipment_html(data, root=resolved, out=target)
    if not rendered_text.isascii():
        raise ValueError("rendered acms-supply-equipment HTML must be pure ASCII")
    payload = rendered_text.encode("ascii")
    written = atomic_write_bytes(target, payload, root=resolved, prefix=".oce-acms-sup-")
    return written, len(payload), data


def check_supply_equipment_studio(
    root: str | Path | None = None,
    out_path: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> tuple[bool, Path, str]:
    resolved = discover_root(root)
    target = supply_equipment_html_path(resolved, out_path)
    raw_out = None if out_path is None else str(out_path)
    path_err = validate_html_out_path(
        target,
        root=resolved,
        raw_out=raw_out,
        confine_relative_to_root=out_path is not None and not Path(out_path).is_absolute(),
    )
    if path_err is not None:
        return False, target, path_err
    try:
        target.lstat()
    except FileNotFoundError:
        return False, target, f"missing HTML output: {target}"
    except OSError as exc:
        return False, target, f"cannot stat HTML output: {target}: {exc}"
    try:
        actual = target.read_bytes()
    except OSError as exc:
        return False, target, f"cannot read HTML output: {target}: {exc}"
    data = build_supply_equipment_bundle(resolved) if bundle is None else bundle
    rendered_text = render_supply_equipment_html(data, root=resolved, out=target)
    if not rendered_text.isascii():
        return False, target, "rendered acms-supply-equipment HTML is not pure ASCII"
    rendered = rendered_text.encode("ascii")
    if actual != rendered:
        return False, target, html_mismatch_detail(target, actual, rendered)
    return True, target, f"html output is byte-identical: {target}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or check ACMS-01 Supply & Equipment Studio (docs/acms-supply-equipment.html).",
    )
    parser.add_argument("--root", default=None, help="Optional repository root path.")
    parser.add_argument("--json", action="store_true", help="Print canonical JSON bundle.")
    parser.add_argument("--write-html", action="store_true", help="Write docs/acms-supply-equipment.html.")
    parser.add_argument("--check", "--check-html", dest="check_html", action="store_true", help="Verify HTML byte identity.")
    parser.add_argument("--out", default=None, help="Override HTML output path.")
    args = parser.parse_args(argv)

    try:
        resolved = discover_root(args.root)
        if args.out is not None:
            raw_out = Path(args.out)
            target = raw_out if raw_out.is_absolute() else Path.cwd() / raw_out
        else:
            target = resolved / SUPPLY_HTML_REL

        wants_write = args.write_html or (not args.check_html and (args.out is not None or not args.json))
        wants_html = wants_write or args.check_html
        if wants_html:
            path_err = validate_html_out_path(target, root=resolved)
            if path_err is not None:
                print(f"ERROR: {path_err}", file=sys.stderr)
                return 2
        if args.check_html and not wants_write:
            try:
                target.lstat()
            except FileNotFoundError:
                print(f"ERROR: missing HTML output: {target}", file=sys.stderr)
                return 1

        bundle = build_supply_equipment_bundle(resolved)

        rendered: bytes | None = None
        if wants_html:
            rendered_text = render_supply_equipment_html(bundle, root=resolved, out=target)
            if not rendered_text.isascii():
                raise ValueError("rendered acms-supply-equipment HTML must be pure ASCII")
            rendered = rendered_text.encode("ascii")

        if wants_write:
            assert rendered is not None
            target = atomic_write_bytes(target, rendered, root=resolved, prefix=".oce-acms-sup-")
            if not args.json:
                print(f"wrote {len(rendered)} bytes to {target}")

        if args.check_html:
            assert rendered is not None
            actual = target.read_bytes()
            if actual != rendered:
                print(f"ERROR: {html_mismatch_detail(target, actual, rendered)}", file=sys.stderr)
                return 1
            if not args.json:
                print(f"html output is byte-identical: {target}")

        if args.json:
            sys.stdout.write(bundle_to_json(bundle))
    except (ConfigError, CorpusError, OSError, ValueError, OverflowError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
