# SPDX-License-Identifier: Apache-2.0
"""AI-authored material and equipment hypotheses, never work instructions.

A step's title names the transformation, its predecessors supply materials or
design evidence. The first equipment ID is the primary resource. All are needed.
"""

from __future__ import annotations

from dataclasses import dataclass

from .bunker import BunkerRegisters
from .config import ConfigError

PROJECTS = {
    "bunker": "BUNKER-01 utility enclosure",
    "mansion": "Multistory mansion",
    "yacht": "Steel superyacht",
    "cruise": "Passenger cruise ship",
}

# The second column records what must be established, not a capability claim.
# Keep industrial supplier equipment separate from the OCE machine catalog.
EQUIPMENT = {
    "DESIGN": ("Design and simulation workstation", "Controlled drawings, design loads and revision history"),
    "MINE": ("Mine shovel and haul truck", "Extraction rights, haul stability and exclusion controls"),
    "ORE": ("Crusher, screen and concentrator", "Ore assay, recovery and tailings disposition"),
    "SCRAP": ("Scrap sorter, shear and analyzer", "Chemistry, contaminants and traceable feed lots"),
    "IRON": ("Ironmaking plant", "Reduction route, reductant source and emissions controls"),
    "MILL": ("Steel furnace, caster and rolling mill", "Grade, heat identity, tests and product form"),
    "FREIGHT": ("Freight consist and unloading crane", "Route, lifting study and chain of custody"),
    "QUARRY": ("Quarry loader, crusher and screens", "Source approval, grading, moisture and fines"),
    "CEMENT": ("Raw mill, cement kiln and finish mill", "Binder chemistry, process energy and lot tests"),
    "REBAR": ("Bar cutting and bending cell", "Bar schedule, material certificates and bend inspection"),
    "KIT": ("Parts carousel and label station", "Kit identity, guarded controls and inventory reconciliation"),
    "HUM-01": ("Humanoid interface concept", "Guarded fixed console, dexterity, mode arbitration and recovery"),
    "LOCATE": ("Utility locating instruments", "Official utility-owner records and positive identification"),
    "GROUND": ("Geophysical array, bore rig and soil lab", "Void investigation, sampling, bearing and settlement report"),
    "GEO-SCAN": ("Geophysical survey instruments", "Method sensitivity, coverage, anomalous zones and independent confirmation"),
    "GEO-RIG": ("Bore and core rig with sample logging", "Tool and access selection, stratigraphy and local verification"),
    "GEO-LAB": ("Soil and rock testing laboratory", "Sample identity, quality, test selection and traceable results"),
    "GEO-WATER": ("Observation wells, piezometers and loggers", "Monitored horizon, independent reference and seasonal groundwater"),
    "WATER": ("Piezometers and water control plant", "Seasonal groundwater, impacts of pumping and discharge review"),
    "MONITOR": ("Survey levels and movement sensors", "Independent baseline, differential settlement and stop criteria"),
    "SHORE": ("Support installation plant and shoring", "Engineered temporary works, access, rescue and inspections"),
    "DEWATER": ("Duty and standby dewatering pumps", "Tested flow at site head, intake, discharge capacity and inspection"),
    "PUMP-POWER": ("Dewatering supply and standby power", "Failure-domain separation, transfer response and wet-site electrical review"),
    "WATER-QC": ("Water-level, flow and groundwater instruments", "Stage reference, calibration, discharge evidence and monitoring"),
    "FILL-SCREEN": ("Stockpile loader, screen and moisture conditioner", "Segregation, contaminant disposition, dry mass yield and conditioned delivery"),
    "FILL-SPREADER": ("Fill placement and lift survey equipment", "Protected access, surcharge sequencing and verified layer geometry"),
    "FILL-LAB": ("Soil laboratory and field moisture and dry-density tests", "Material-specific reference and independent acceptance of each lift"),
    "POWER": ("Power distribution and charging plant", "Isolation, storage fire review and fault protection"),
    "GUARD": ("Exclusion monitoring and protective system", "Independent stop, manual priority and fault recovery"),
    "FORM": ("Form and falsework handling system", "Temporary load paths, bracing and formwork inspection"),
    "PUMP": ("Specialist concrete placement pump", "Concrete compatibility, placement, containment and protection"),
    "MIXER-TRUCK": ("Mixer trucks and washout provision", "Load identity, payload, access, dispatch, return and disposition"),
    "MIX-WATER": ("Water source, treatment and receiving equipment", "Source identity, water quality and backflow review"),
    "CONCRETE-QA": ("Batch and placement testing equipment", "Calibrated tests, load-to-placement traceability and cure review"),
    "LIFT": ("Site crane and rigging", "Support reactions, load chart, rigging and lift review"),
    "SEAL": ("Membrane applicator and leak test set", "Drainage, joint continuity and acceptance tests"),
    "SERVICES": ("Service module fabrication bench", "Purchased actuators, cable, pipe, ventilation and fire interfaces"),
    "TEST": ("Commissioning instruments", "Calibration, test witnesses, emergency provisions and closeout"),
    "FRAME": ("Frame jig and connection tooling", "Member traceability, connection design and alignment"),
    "FRAME-SAW": ("Profile saw with powered feed and length stop", "Stock mass, section and infeed envelopes, guarded transfer"),
    "FRAME-DRILL": ("Section drill with clamping and part marking", "Part envelope, hole program, datums and fixture verification"),
    "MEMBER-QC": ("Member gauges, marking reader and kit racks", "Drawing revision, steel heat and dimensional inspection records"),
    "FRAME-BRACE": ("Temporary bracing and connection access kit", "Engineered erection sequence, connection checks and load paths"),
    "GLASS": ("Glazing line and panel lifter", "Facade anchors, weather seals and fall protection"),
    "DOCK": ("Building dock, sill and support blocks", "Dock geometry, support reactions and foundation review"),
    "DOCK-FLOOD": ("Dock flooding and dewatering systems", "Gate and pump availability, flow, isolation and water levels"),
    "BALLAST": ("Ballast pumps, valves and tank sounding", "Tank fills, liquid density, segregation and free-surface assessment"),
    "DRAFT-SURVEY": ("Draft, heel and clearance survey instruments", "Calibration, datum, sill depth and independent observations"),
    "PLATE": ("Plate crane, nesting cutter and forming press", "Plate traceability, contours and forming records"),
    "PLATE-INFEED": ("Plate rack, sheet crane and datum alignment", "Sheet identity, safe handling, alignment and table support"),
    "PLATE-QC": ("Plate marking and dimensional inspection station", "Heat and blank identity, calibrated contour checks and quarantine"),
    "MODULE-KIT": ("Accommodation kitting and dimensional station", "Identified panel, fixture and service stock with slot-specific fit"),
    "DECK-CARRIER": ("Low-profile module carrier and landing frame", "Gross load, aperture, turning zone, deck support and clear receipt"),
    "FIRE-QC": ("Connection and fire boundary inspection tools", "Matched penetrations, interfaces and independent acceptance"),
    "PANEL": ("Panel line, fixtures and welding robots", "Fit-up, qualified joining process and distortion control"),
    "NDT": ("Weld inspection and tank test equipment", "Inspection coverage, defect disposition and watertightness"),
    "BLOCK": ("Block assembly jig and transporter", "Block mass, center of gravity, ground reactions and route"),
    "YARD-TRANSPORT": ("Block transporter and route survey", "Loaded mass, support points, route clearance and bearing"),
    "GANTRY": ("Shipyard erection gantry", "Lift points, capacity at span, wind and block alignment"),
    "OUTFIT": ("Quayside crane and outfitting platforms", "Access, logistics, fire boundaries and weight register"),
    "DRIVE": ("Propulsion alignment and test equipment", "Shafting, steering, power and machinery survey"),
    "CABIN": ("Cabin module production line", "Passenger loads, fire zones, evacuation paths and accessible fit"),
    "JOINERY": ("Interior CNC router and joinery fixtures", "Custom fit, interior mass and material fire properties"),
    "COAT": ("Enclosed surface treatment and coating cell", "Exposure controls, corrosion system and coating inspection"),
    "TUG": ("Tugs and harbor support craft", "Harbor authority, stability, weather and emergency tow plan"),
    "TRIAL": ("Instrumented trials and lifesaving test suite", "Flag, class and independent trials acceptance"),
}

# These are cross-references, never assertions that a platform fits a task.
CATALOG = {
    "OCE-EXC-01": ("Electric mini-excavator", "Dig envelope, tool force, slew stability and edge loading"),
    "OCE-HAUL-01": ("Electric site hauler", "Payload, skip volume, grade, bearing and stopping distance"),
    "OCE-COMP-01": ("Backfill compactor", "Lift acceptance, vibration and structural clearance"),
    "OCE-ROVER-01": ("Survey positioning rover", "Surveyor control, occlusion and localization uncertainty"),
    "OCE-CTL-01": ("Compact track loader", "Staging only, attachment retention and load stability"),
    "ACMS-BATCHER-01": ("Batching and mixing skid", "Mix qualification, batch traceability and delivery interface"),
    "ACMS-CARRIER-01": ("Module carrier", "Shop kits only, load restraint and route assessment"),
}

# Each proposed machine interface must specify what it would observe and
# which exception would return the task to human review. No motion outputs.
FEEDBACK = {
    "ORE": ("Feed assay and screen fractions", "Unidentified lot or separator fault"),
    "SCRAP": ("Sorting lane identity and analyzer readings", "Mixed heat or contamination flag"),
    "KIT": ("Carousel index, part ID and order manifest", "Ambiguous control ownership or inventory mismatch"),
    "ACMS-CARRIER-01": ("Kit ID, docking pose and load restraints", "Stale localization or unsecured kit"),
    "QUARRY": ("Stockpile ID, gradation and moisture", "Unverified material or screen fault"),
    "ACMS-BATCHER-01": ("Batch ID, weighed inputs and moisture correction", "Recipe revision or scale mismatch"),
    "REBAR": ("Bar mark, schedule revision and measured geometry", "Bar identity lost or inspection rejected"),
    "OCE-EXC-01": ("Tool pose, dig envelope, ground movement and water", "Reach conflict or loss of edge monitoring"),
    "OCE-HAUL-01": ("Load identity, mass, route occupancy and tip-zone state", "Payload unknown or route blocked"),
    "OCE-COMP-01": ("Lift ID, coverage map and movement sensors", "Unexpected movement or missing lift acceptance"),
    "FRAME-SAW": ("Stock identity, feed position, clamp and guard state", "Stock mismatch, lost datum or protective stop"),
    "PLATE": ("Heat number, nest revision and measured contour", "Lost traceability or contour mismatch"),
    "PANEL": ("Joint fit, procedure identity and inspection record", "Unqualified joint or distortion flag"),
    "COAT": ("Surface condition, ventilation status and coverage map", "Exposure control fault or coating defect"),
    "JOINERY": ("Stock ID, tool identity and measured fit", "Unverified stock or fixture mismatch"),
    "CABIN": ("Module identity, mass and service interfaces", "Fire boundary defect or weight discrepancy"),
}


@dataclass(frozen=True)
class Step:
    key: str
    phase: str
    title: str
    needs: tuple[str, ...]
    machines: tuple[str, ...]
    review: str
    interface: str = "specialist"
    gates: tuple[str, ...] = ()
    robot_support: str | None = None


def step(key: str, phase: str, title: str, needs: str, machines: str, review: str,
         interface: str = "specialist") -> Step:
    return Step(key, phase, title, tuple(needs.split()), tuple(machines.split()), review, interface)


def supply(design: str, marine: bool, steel_source: str) -> list[Step]:
    """One steel route per scenario. Bought-in systems retain a supplier boundary."""
    if steel_source == "ore":
        rows = [
            step("MINE", "Source", "Iron ore from a licensed mine", design, "MINE", "Mine operator and environmental authority"),
            step("ORE", "Source", "Concentrate from run-of-mine ore", "MINE", "ORE", "Metallurgist and tailings reviewer", "native"),
            step("IRON", "Source", "Iron from concentrate and purchased reductant", "ORE", "IRON", "Ironworks process authority"),
        ]
    else:
        rows = [step("SCRAP", "Source", "Sorted steel from a recycler", design, "SCRAP",
                     "Metallurgist and recycler", "native")]
    product = "marine plate and profiles" if marine else "reinforcing bar and sections"
    rows.extend([
        step("STEEL", "Source", f"Cast and roll {product}", rows[-1].key, "MILL", "Steel mill quality lead"),
        step("DELIVER", "Source", "Traceable steel lots at the fabrication shop", "STEEL", "FREIGHT",
             "Carrier and receiving inspector"),
        step("SYSTEMS", "Fabricate", "Cable, pipe, power, ventilation and fire packages from specialist suppliers",
             design, "SERVICES", "Electrical, mechanical and fire leads"),
        step("KITS", "Fabricate", "Sort and label service kits at a guarded station", "SYSTEMS", "KIT",
             "Shop integrator and inventory inspector", "dual"),
        step("STAGE", "Fabricate", "Transfer service kits within the shop", "KITS", "ACMS-CARRIER-01",
             "Material handling supervisor", "native"),
    ])
    if not marine:
        rows.extend([
            step("STONE", "Source", "Graded sand and aggregate from a quarry", design, "QUARRY",
                 "Materials laboratory", "native"),
            step("BINDER", "Source", "Cement from quarried limestone, clay and selected additions", design,
                 "QUARRY CEMENT", "Cement plant quality lead"),
            step("MIX-WATER", "Source", "Mix water source and receiving check", design, "MIX-WATER",
                 "Batching water quality lead"),
            step("BATCH", "Fabricate", "Concrete supply from binder, aggregate and tested water",
                 "STONE BINDER MIX-WATER", "ACMS-BATCHER-01", "Mix designer and concrete laboratory", "native"),
            step("BARS", "Fabricate", "Reinforcement sets from rolled bar", "DELIVER", "REBAR",
                 "Reinforcement inspector", "native"),
        ])
    return rows


# Additional material predecessors and specialist systems augment the register.
# BF assignments (including protection and power) are read from the fleet CSV.
_BUNKER_LINKS = {
    "BW-001": ("Design", "", "DESIGN"),
    "BW-002": ("Design", "", ""),
    "BW-003": ("Design", "", "GROUND WATER"),
    "BW-004": ("Design", "", "LOCATE"),
    "BW-005": ("Design", "", ""),
    "BW-006": ("Design", "", "DESIGN"),
    "BW-007": ("Site", "", ""),
    "BW-008": ("Site", "", "SHORE WATER MONITOR DEWATER PUMP-POWER WATER-QC"),
    "BW-009": ("Site", "", ""),
    "BW-010": ("Site", "STONE", "WATER"),
    "BW-011": ("Assemble", "BARS", "FORM LIFT"),
    "BW-012": ("Assemble", "STAGE", "SERVICES"),
    "BW-013": ("Assemble", "", "LIFT"),
    "BW-014": ("Assemble", "BATCH", "MIXER-TRUCK CONCRETE-QA"),
    "BW-015": ("Assemble", "", "SEAL WATER"),
    "BW-016": ("Assemble", "BW-009", "MONITOR FILL-SCREEN FILL-SPREADER FILL-LAB"),
    "BW-017": ("Fit out", "STAGE", "SERVICES"),
    "BW-018": ("Fit out", "STAGE", "TEST"),
    "BW-019": ("Fit out", "STAGE", "SERVICES"),
    "BW-020": ("Review", "", "TEST"),
    "BW-021": ("Review", "", ""),
    "BW-022": ("Review", "", ""),
}
FLEET = {
    "BF-001": "OCE-CTL-01", "BF-002": "OCE-EXC-01", "BF-003": "OCE-HAUL-01",
    "BF-004": "OCE-COMP-01", "BF-005": "PUMP", "BF-006": "OCE-ROVER-01",
    "BF-007": "POWER", "BF-008": "GUARD",
}


def bunker_route(registers: BunkerRegisters, robot_rows: dict, steel_source: str) -> list[Step]:
    if set(_BUNKER_LINKS) != {p.package_id for p in registers.packages} or set(FLEET) != {
        f.fleet_id for f in registers.fleet
    }:
        raise ConfigError("BUNKER-01 work or fleet register has changed, review build-plan links")
    evidence = {g.gate_id: g.related_work_packages for g in registers.gates}
    steps = []
    for p in registers.packages:
        key = p.package_id
        phase, supplies, tools = _BUNKER_LINKS[key]
        mapped = [FLEET[f.fleet_id] for f in registers.fleet if key in f.intended_work_packages]
        primary = {"BW-008": "OCE-EXC-01", "BW-009": "OCE-HAUL-01", "BW-016": "OCE-COMP-01"}.get(key)
        if primary:
            if primary not in mapped or p.autonomy_class != "future_supervised_autonomy":
                raise ConfigError(f"{key} no longer maps to a supervised machine concept")
            mapped.remove(primary)
            mapped.insert(0, primary)
        gate_work = [work for gate in p.required_gate_ids for work in evidence[gate]]
        needs = tuple(dict.fromkeys([*p.dependencies, *gate_work, *supplies.split()]))
        steps.append(Step(key, phase, p.name, needs, tuple(mapped + tools.split()), p.fleet_role,
                          "native" if primary else "specialist", p.required_gate_ids, robot_rows.get(key)))
        if key == "BW-006":
            steps.extend(supply(key, False, steel_source))
    return steps


def mansion_route(storeys: int, steel_source: str) -> list[Step]:
    rows = [
        step("BRIEF", "Design", "Use, storey loads and permit scope", "", "DESIGN", "Owner, architect and authority"),
        step("SURVEY", "Design", "Utility conflicts and survey control", "BRIEF", "LOCATE OCE-ROVER-01",
             "Utility owners and surveyor"),
        step("GEOPHYS", "Design", "Surface mapping and geophysical anomaly survey", "SURVEY",
             "GEO-SCAN", "Surveyor and engineering geophysicist"),
        step("BORINGS", "Design", "Subsurface confirmation, core records and lab results", "GEOPHYS",
             "GEO-RIG GEO-LAB", "Geotechnical investigation and laboratory leads"),
        step("WATER-BASE", "Design", "Groundwater horizons and initial observation records", "BORINGS",
             "GEO-WATER", "Hydrogeologist"),
        step("GROUND", "Design", "Karst, voids, groundwater, bearing and settlement investigation",
             "GEOPHYS BORINGS WATER-BASE", "GROUND WATER MONITOR", "Geotechnical engineer and hydrogeologist"),
        step("DESIGN", "Design", "Foundation options, load paths, temporary works and service model",
             "GROUND", "DESIGN", "Geotechnical, structural and fire engineers"),
        *supply("DESIGN", False, steel_source),
        step("SITE", "Site", "Temporary works, power and site logistics", "DESIGN", "POWER GUARD OCE-CTL-01",
             "Site, electrical and protection leads"),
        step("CUT", "Site", "Foundation excavation and spoil handling", "SITE",
             "OCE-EXC-01 OCE-HAUL-01 SHORE WATER", "Excavation and temporary works specialists", "native"),
        step("BASE", "Site", "Foundation preparation and subbase", "CUT STONE", "OCE-COMP-01 MONITOR",
             "Geotechnical inspector", "native"),
        step("FOUND", "Assemble", "Foundation, reinforcement, placement and cure", "BASE BARS BATCH",
             "FORM LIFT PUMP MIXER-TRUCK CONCRETE-QA MONITOR", "Foundation engineer and concrete inspector"),
        step("MON-BASE", "Review", "Pre-storey monitoring baseline and reference check", "FOUND WATER-BASE",
             "MONITOR GEO-WATER OCE-ROVER-01", "Surveyor, geotechnical and structural engineers"),
        step("FRAME", "Fabricate", "Saw, drill, mark and inspect storey steel kits", "DELIVER",
             "FRAME-SAW FRAME-DRILL MEMBER-QC FRAME",
             "Structural fabricator", "native"),
    ]
    previous = "MON-BASE"
    for level in range(1, storeys + 1):
        frame, check = f"LEVEL-{level}", f"CHECK-{level}"
        rows.extend([
            step(frame, "Assemble", f"Storey {level} frame and floor package", f"{previous} FRAME",
                 "LIFT FRAME FRAME-BRACE GUARD", "Lift director and structural inspector"),
            step(check, "Review", f"Storey {level} settlement, movement and connection review", frame,
                 "MONITOR GEO-WATER OCE-ROVER-01", "Surveyor, geotechnical and structural engineers"),
        ])
        previous = check
    rows.extend([
        step("SKIN", "Fit out", "Roof, seals and supplier glazing panels", previous, "GLASS SEAL LIFT",
             "Envelope and lifting specialists"),
        step("FIT", "Fit out", "Service modules, interior finishes and life safety", "SKIN STAGE",
             "SERVICES", "Licensed trades and fire engineer"),
        step("HANDOVER", "Review", "Systems tests, as-built survey and occupancy review", "FIT",
             "TEST MONITOR", "Commissioning leads and building authority"),
    ])
    return rows


def ship_route(cruise: bool, steel_source: str) -> list[Step]:
    interior = "CABIN" if cruise else "JOINERY"
    return [
        step("BRIEF", "Design", "Passenger service and evacuation basis" if cruise else "Yacht service and flag basis",
             "", "DESIGN", "Owner, flag administration and class"),
        step("DESIGN", "Design", "Hull form, subdivision, stability, weight budget and block model",
             "BRIEF", "DESIGN", "Naval architect, marine engineers and class"),
        *supply("DESIGN", True, steel_source),
        step("DOCK", "Site", "Dock, lift envelope and shore services study", "DESIGN", "DOCK POWER GUARD",
             "Yard, dockmaster and lifting engineer"),
        step("PLATE", "Fabricate", "Nest, cut and form identified plate", "DELIVER", "PLATE PLATE-INFEED PLATE-QC",
             "Shipyard plate shop inspector", "native"),
        step("PANEL", "Fabricate", "Join stiffened hull panels and sections", "PLATE", "PANEL",
             "Welding engineer and class surveyor", "native"),
        step("SURVEY", "Review", "Joint inspection and dimensional survey", "PANEL", "NDT",
             "Qualified examiners and class"),
        step("BLOCK", "Fabricate", "Pre-outfitted hull blocks", "SURVEY STAGE", "BLOCK SERVICES",
             "Block integration and weight control leads"),
        step("COAT", "Fabricate", "Surface preparation and protective coatings", "BLOCK", "COAT",
             "Coating inspector and industrial hygienist", "native"),
        step("TRANSFER", "Assemble", "Transfer identified hull blocks to the building dock", "COAT DOCK",
             "YARD-TRANSPORT BLOCK GUARD", "Yard transport lead and dockmaster"),
        step("HULL", "Assemble", "Erect hull blocks in the building dock", "TRANSFER",
             "BLOCK GANTRY DOCK GUARD", "Lift director and dockmaster"),
        step("CLOSE", "Assemble", "Hull closure, joint examination and tank integrity", "HULL",
             "PANEL NDT COAT", "Hull surveyor and class"),
        step("PROP", "Assemble", "Supplier propulsion, steering and power integration", "CLOSE SYSTEMS",
             "DRIVE GANTRY", "Marine machinery surveyor"),
        step(interior, "Fabricate", "Repeat cabin modules and fire divisions from supplier panels" if cruise
             else "Custom interior modules from sourced joinery stock", "DESIGN SYSTEMS", interior + " MODULE-KIT",
             "Accommodation, fire and weight control leads", "native"),
        step("FLOAT", "Review", "Watertightness, intact and damage stability, float-out review", "PROP",
             "DOCK DOCK-FLOOD BALLAST DRAFT-SURVEY TEST", "Naval architect, dockmaster, flag and class"),
        step("QUAY", "Fit out", "Float-out and transfer to outfitting quay", "FLOAT", "DOCK TUG",
             "Harbor authority and dockmaster"),
        step("FIT", "Fit out", "Accommodation, lifesaving and service integration", f"QUAY {interior} STAGE",
             "OUTFIT SERVICES DECK-CARRIER FIRE-QC", "Accommodation and marine systems inspectors"),
        step("TESTS", "Review", "Final weight, stability, fire, evacuation and harbor tests", "FIT",
             "TEST TRIAL", "Flag, class and commissioning leads"),
        step("TRIALS", "Review", "Sea trials and delivery survey", "TESTS", "TRIAL TUG",
             "Master, yard, owner, flag and class"),
    ]
