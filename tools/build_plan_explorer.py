# SPDX-License-Identifier: Apache-2.0
"""Refresh the inline data and script digest in the offline project planner."""

import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from open_construction_equipment.acms_io import atomic_write_bytes, safe_inline_json
from open_construction_equipment.build_plan import PROJECTS, build_plan
from open_construction_equipment.build_screens import SITE_CASES, site_screen
from open_construction_equipment.config import load_json
from open_construction_equipment.concrete_flow import concrete_flow
from open_construction_equipment.earthwork_costs import cost_basis, read_cost_case
from open_construction_equipment.earthwork_mission import mission_replay
from open_construction_equipment.earthworks import LOOSE_DENSITIES, SKIP_M3, _BUCKET_CM3
from open_construction_equipment.excavator_cycle import excavator_cycle
from open_construction_equipment.excavator_load import loaded_arm, pass_loads
from open_construction_equipment.float_out import float_out
from open_construction_equipment.frame_shop import frame_shop
from open_construction_equipment.ground_monitor import ground_monitor
from open_construction_equipment.quay_outfit import quay_outfit
from open_construction_equipment.shipyard import block_plan, planned_steel_lots
from open_construction_equipment.steel_flow import steel_flow

PAGE = ROOT / "docs/build-plan.html"
MARKER = '<script type="application/json" id="plans">'


def _kit(kit: dict) -> dict:
    return {
        "summary": kit["summary"], "tools": kit["tools"], "parts": kit["parts"], "materials": kit["materials"],
        "selections": [{k: v for k, v in row.items() if k != "parts_per_unit"} for row in kit["selections"]],
    }


def _fleet_preview(nominal: dict, faulted: dict) -> dict:
    fields = ("state", "elapsed_s", "confirmedTrips", "balance_m3", "limitingResources",
              "heldBeforeTransfer", "receiptLossObserved", "installedNominal_kWh")
    previews = {}
    for key, profile in nominal.items():
        runs = {}
        for excavator, complete in profile["configurations"].items():
            missing = faulted[key]["configurations"][excavator]
            runs[excavator] = {
                "normal": {field: complete[field] for field in fields},
                "fault": {field: missing[field] for field in fields},
            }
        previews[key] = {"minimum": profile["fewestHaulersForEnergy"],
                         "tripBudget": profile["tripBudgetPerUnit"], "runs": runs}
    return previews


def _mission_cases() -> dict:
    directory = ROOT / "examples/earthworks"
    nominal = load_json(directory / "synthetic-native-mission.json")
    return {
        "matched": ("Matched records", nominal),
        "missing": ("Destination receipt missing", {**nominal, "case": "SIM-DESTINATION-HOLD", "faults": [
            {"transfer": 5, "event": "destination", "kind": "missing"},
        ]}),
        "return": ("Empty return unconfirmed", load_json(directory / "synthetic-return-hold.json")),
        "protective": ("Excavator protective stop", load_json(directory / "synthetic-protective-hold.json")),
        "catalog": ("Catalog excavator energy", {**nominal, "case": "SIM-CATALOG-ENERGY",
                                                  "excavatorEnergyCase": "OCE-EXC-01"}),
    }


def _mission_previews(study: dict, cases: dict) -> dict:
    output = {}
    fields = ("state", "elapsed_s", "startedTrips", "confirmedTrips", "returnedTrips", "balance_cm3",
              "reservationAtHold", "energyCases")
    for key, (_, document) in cases.items():
        output[key] = {}
        for mode, missing in (("normal", None), ("fault", None if key == "missing" else 5)):
            run = mission_replay(study["replay"]["ledger"], document, study["excavatorEnergy"]["cases"],
                                 study["fleetEnergy"]["haulerProfiles"], [], missing=missing, native=True)
            hold = run["hold"]
            record = {field: run[field] for field in fields}
            record["hold"] = ({k: hold[k] for k in ("event", "transfer", "reasons")} if hold else None)
            record["trace"] = run["trace"][-8:]
            output[key][mode] = record
    return output


def _temporary_cases(directory: Path) -> dict:
    base = ROOT / "examples/earthworks/synthetic-temporary-works.json"
    shared = load_json(base)
    shared["standby"]["source"] = shared["duty"]["source"]
    support = load_json(base)
    support["stages"][1]["support"] = None
    cases = {"standby": ("Staged dig · independent standby", base)}
    for key, title, doc in (("shared-feed", "Staged dig · shared power lost", shared),
                            ("shoring-hold", "Staged dig · missing support inspection", support)):
        path = directory / f"{key}.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        cases[key] = title, path
    return cases


def _temporary_previews(options: dict, cases: dict, cost_inputs: dict) -> dict:
    mission = ROOT / "examples/earthworks/synthetic-native-mission.json"
    previews = {}
    for key, (_, path) in cases.items():
        previews[key] = {}
        for name, missing in (("normal", None), ("fault", 5)):
            run = build_plan(**options, mission_case=mission, temporary_case=path,
                             missing_receipt=missing)["details"]["earthworks"]
            mission_run = run["mission"]
            fields = ("state", "elapsed_s", "startedTrips", "confirmedTrips", "returnedTrips", "balance_cm3",
                      "reservationAtHold", "energyCases")
            preview = {field: mission_run[field] for field in fields}
            preview["balanceByLot_cm3"] = mission_run["balanceByLot_cm3"]
            hold = mission_run["hold"]
            preview["hold"] = ({k: hold[k] for k in ("event", "transfer", "reasons", "stage") if k in hold} if hold else None)
            preview["trace"] = mission_run["trace"][-8:]
            preview["temporaryWorks"] = {k: v for k, v in run["temporaryWorks"].items() if k != "hold"}
            inputs, energy = run["inputs"], run["excavatorEnergy"]
            if inputs["haulers"] in cost_inputs["haulerCounts"]:
                preview["costBasis"] = cost_basis(
                    cost_inputs, inputs["haulers"], mission_run, run["temporaryWorks"],
                    (inputs["excavatorAllowance_kWh"], inputs["haulerAllowance_kWh"]),
                    (energy["chargeEfficiency"], energy["dischargeEfficiency"]))
            previews[key][name] = preview
    return previews


def _load_cases() -> dict:
    baseline = load_json(ROOT / "examples/earthworks/synthetic-arm-load.json")
    hydraulic = deepcopy(baseline)
    hydraulic["cylinders"]["boom"]["differentialAllowance_MPa"] = 22.0
    overlap = deepcopy(baseline)
    overlap["tracks"]["center_m"] = [0.0, 0.0]
    return {"reference": ("Static reference", baseline), "pressure": ("Lower boom pressure allowance", hydraulic),
            "support": ("Tracks over cut", overlap)}


def _load_previews(study: dict, cycles: dict, cases: dict) -> dict:
    payload = pass_loads(study["replay"]["ledger"], _BUCKET_CM3, study["inputs"]["looseDensity_kg_m3"])
    output = {}
    for key, cycle in cycles.items():
        output[key] = {}
        for name, (_, document) in cases.items():
            check = loaded_arm(cycle["result"], document, payload)
            fields = ("state", "reasons", "trackFootprints", "tracksOverCut", "bearingAllowance_kPa",
                      "pressureAllowances_MPa")
            preview = {k: check[k] for k in fields}
            worst = check["worstSamples"]
            preview["ground"] = {k: worst[k] for k in ("TRACK_CONTACT", "TRACK_PRESSURE_LIMIT") if k in worst}
            preview["peakCylinder_MPa"] = {
                p: {direction: check["pressureAllowances_MPa"][p] - worst[p.upper() + "_" + direction.upper() + "_PRESSURE"]["margin"]
                    for direction in ("extend", "retract")
                    if p.upper() + "_" + direction.upper() + "_PRESSURE" in worst}
                for p in check["pressureAllowances_MPa"]
            }
            output[key][name] = preview
    return {"payload": payload, "cycles": output}


def _earthworks(cycles: dict, temporary: dict) -> dict:
    """Embed Python results. The preview ends at the fifth receipt in every case."""
    kits, scenarios, common = {}, {}, {}
    missions = _mission_cases()
    mission_doc = missions["matched"][1]
    cost_inputs = read_cost_case(load_json(ROOT / "examples/earthworks/synthetic-earthwork-costs.json"),
                                 mission_doc["revision"],
                                 {"excavator": mission_doc["excavatorEnergyCase"], "hauler": mission_doc["haulerEnergyCase"]})
    load_cases = _load_cases()
    for skip in SKIP_M3:
        for density in LOOSE_DENSITIES.values():
            previews, rows = {}, []
            for count in range(1, 7):
                options = dict(earthworks=skip, density=density, haulers=count)
                plan = build_plan(**options, missing_receipt=5)
                study = plan["details"]["earthworks"]
                nominal = build_plan(**options)["details"]["earthworks"]
                energy = nominal["excavatorEnergy"]
                profiles = nominal["fleetEnergy"]["haulerProfiles"]
                if not common:
                    common = {
                        "excavators": study["excavators"],
                        "haulerPacks": {key: profile["nominalPerUnit_kWh"] for key, profile in profiles.items()},
                        "range": study["workingRange"],
                        "storage": {k: v for k, v in energy.items() if k not in ("cases", "allowancePerPass_kWh")},
                        "packs": {key: {k: row[k] for k in ("nominal_kWh", "delivered_kWh", "deficit_kWh",
                                                            "minimumExtraInput_kWh", "idealExtraInput_s")}
                                  for key, row in energy["cases"].items()},
                        "timing": {k: study["inputs"][k] for k in ("pass_s", "shuttle_s", "bucket_m3", "payload_kg")},
                        "affected": [r["key"] for r in plan["tasks"]
                                     if "MISSING_TRANSFER_RECEIPT" in r["includingUpstreamGaps"]],
                    }
                if count == 1:
                    scenarios[f"{skip}-{density}"] = {
                        "demand": study["demand"], "previews": previews, "comparison": rows,
                        "noWait": study["fewestHaulersWithoutLoaderWait"],
                        "armLoad": _load_previews(nominal, cycles, load_cases),
                    }
                rows.append(next(row for row in study["uninterruptedComparison"] if row["haulers"] == count))
                if count not in kits:
                    kits[count] = {"kit": _kit(plan["kit"]), "power": plan["details"]["power"]}
                replay = study["replay"]
                previews[count] = {
                    "stop": replay["elapsed_s"], "balance": replay["balance_m3"],
                    "confirmed": replay["confirmedTrips"],
                    "oneCharge": {
                        key: {
                            "firstUnfunded": row["firstUnfundedTransfer"],
                            "normal": row["oneChargeReplay"],
                            "fault": study["excavatorEnergy"]["cases"][key]["oneChargeReplay"],
                        } for key, row in energy["cases"].items()
                    },
                    "fleetEnergy": _fleet_preview(profiles, study["fleetEnergy"]["haulerProfiles"]),
                    "missions": {**_mission_previews(nominal, missions),
                                 **_temporary_previews(options, temporary, cost_inputs)},
                    "timeline": [{k: t[k] for k in ("transfer", "hauler", "start_s", "loaded_s", "receiptDue_s")}
                                 for t in replay["ledger"]],
                }
    return {**common, "kits": kits, "scenarios": scenarios, "densities": LOOSE_DENSITIES,
            "skips": SKIP_M3, "missions": {key: name for key, (name, _) in {**missions, **temporary}.items()},
            "loadCases": {key: name for key, (name, _) in load_cases.items()}}


def _ground_cases() -> dict:
    staged = load_json(ROOT / "examples/mansion/synthetic-ground.json")
    later = deepcopy(staged)
    later["levels"][1]["marks"]["P2"]["value"] = 11.6
    anomaly = deepcopy(later)
    anomaly["zones"][1]["geophysics"] = "ANOMALY"
    unstable = deepcopy(later)
    unstable["levels"][1]["reference"]["value"] = 1.8
    incomplete = deepcopy(later)
    del incomplete["levels"][1]["marks"]["P3"]
    cases = (
        ("differential", "Uncertain differential movement", staged),
        ("anomaly", "Unresolved geophysical anomaly", anomaly),
        ("reference", "Reference drift", unstable),
        ("missing", "Missing survey mark", incomplete),
        ("within", "Readings within example limits", later),
    )
    return {key: {"name": name, "result": ground_monitor(case, 3, upstream=[], pressure={"levels": []})}
            for key, name, case in cases}


def _shipyard_cases(project: str, supply_cases: dict) -> dict:
    base = load_json(ROOT / f"examples/shipyard/synthetic-{project}-blocks.json")
    expanded = deepcopy(base)
    expanded["bays"]["PANEL"] += 1
    revised = deepcopy(base)
    revised["blocks"][1]["revision"] += 1
    crane = deepcopy(base)
    crane["handling"]["gantry_kg"] = 5700 if project == "yacht" else 5800
    seam = deepcopy(base)
    seam["seams"][-1]["tightnessEvidence"] = None
    stock = deepcopy(base)
    stock["lots"][2]["arrival_min"] = None
    cases = (
        ("baseline", "One bay per stage", base),
        ("expanded", "Two panel bays", expanded),
        ("revision", "Block B2 revised after inspection", revised),
        ("crane", "Smaller gantry comparison", crane),
        ("seam", "Missing tightness record", seam),
        ("stock", "Outfit lot unavailable", stock),
    )
    options = {key: {"name": label, "result": block_plan(document, {})} for key, label, document in cases}
    handling = load_json(ROOT / f"examples/shipyard/synthetic-{project}-handling.json")
    hoist = deepcopy(handling)
    hoist["equipment"]["gantry"]["hoistLimits_kg"][1] = 3750
    end = deepcopy(handling)
    end["equipment"]["gantry"]["endLimits_kg"][1] = 7000 if project == "yacht" else 7200
    arrival = deepcopy(handling)
    arrival["blocks"][1]["receipts"]["DOCK_ARRIVAL"] = None
    cleared = deepcopy(handling)
    cleared["blocks"][1]["receipts"]["UNLOADED_CLEAR"] = None
    for key, label, config in (
        ("handling", "Dock handoff with two hoists", handling),
        ("handling-hoist", "Hoist B limit", hoist),
        ("handling-end", "Bridge end limit", end),
        ("handling-arrival", "Missing dock arrival", arrival),
        ("handling-release", "Block seated, gantry clearance missing", cleared),
    ):
        options[key] = {"name": label, "result": block_plan(base, {}, dock_case=config, project=project)}
    plate = load_json(ROOT / f"examples/shipyard/synthetic-{project}-plate-shop.json")
    inspection, infeed = deepcopy(plate), deepcopy(plate)
    inspection["blanks"][4]["inspection"]["result"] = "REJECTED"
    infeed["equipment"]["maxWidth_mm"] = 2400
    for key, label, config in (("plates", "Plate shop and matched inspections", plate),
                               ("plate-hold", "Plate shop and rejected block B2 blank", inspection),
                               ("plate-infeed", "Plate shop with narrower infeed", infeed)):
        matrix, layouts, by_arrival = {}, [], {}
        for steel_case, values in supply_cases.items():
            matrix[steel_case] = {}
            for route, run in values["routes"].items():
                arrivals = {lot: row["usableArrival_min"] for lot, row in run["orders"].items()}
                signature = tuple(sorted(arrivals.items()))
                if signature not in by_arrival:
                    by_arrival[signature] = len(layouts)
                    layouts.append(block_plan(base, {}, steel_arrivals=arrivals, dock_case=handling,
                                              project=project, plate_case=config))
                matrix[steel_case][route] = by_arrival[signature]
        options[key] = {"name": label, "receiptRuns": layouts, "receipts": matrix}
    return options


def _float_cases(project: str, yards: dict) -> dict:
    source = ROOT / f"examples/shipyard/synthetic-{project}-float-out.json"
    baseline = load_json(source)
    slack = deepcopy(baseline)
    slack["tanks"] = slack["tanks"][:1]
    slack["tanks"][0]["size_m"][1] *= 2
    sill = deepcopy(baseline)
    sill["dock"]["sillDepth_m"] = 4.34 if project == "yacht" else 7.23
    afloat = deepcopy(baseline)
    afloat["records"]["AFLOAT"] = None
    quay = deepcopy(baseline)
    quay["records"]["QUAY"] = None
    def forecast(doc: dict, result: dict) -> dict:
        return float_out(doc, result, project, unavailable=set(), quay_unavailable=set())

    return {key: {"name": name, "yards": {yard: forecast(doc, entry["result"])
                                        for yard, entry in yards.items() if "result" in entry},
                  "linkedYards": {yard: [forecast(doc, result) for result in entry["receiptRuns"]]
                                  for yard, entry in yards.items() if "receiptRuns" in entry}}
            for key, name, doc in (("reference", "Matched float-out records", baseline),
                                   ("slack", "One wide slack tank", slack),
                                   ("sill", "Shallower exit sill", sill),
                                   ("afloat", "Missing afloat receipt", afloat),
                                   ("quay", "Missing quay receipt", quay))}


def _quay_outfit_cases(project: str, float_cases: dict) -> dict:
    baseline = load_json(ROOT / f"examples/shipyard/synthetic-{project}-quay-outfit.json")
    floating = load_json(ROOT / f"examples/shipyard/synthetic-{project}-float-out.json")
    confirmed = float_cases["reference"]["yards"]["handling"]
    unconfirmed = float_cases["quay"]["yards"]["handling"]
    turn = deepcopy(baseline)
    turn["routes"][1]["waypoints"][1]["turnSquare_mm"] = 4300 if project == "yacht" else 5900
    underkeel = deepcopy(baseline)
    underkeel["limits"]["quayDepth_m"] = 4.44 if project == "yacht" else 7.555
    crane_clear = deepcopy(baseline)
    crane_clear["modules"][1]["records"]["CRANE_CLEAR"] = None
    seated = deepcopy(baseline)
    seated["modules"][1]["records"]["SEATED"] = None
    def run(doc: dict, afloat: dict) -> dict:
        return quay_outfit(doc, afloat, floating, project,
                           factory_missing=set(), fit_missing=set(), test_missing=set())

    return {
        key: {"name": name, "confirmed": run(doc, confirmed), "unconfirmed": run(doc, unconfirmed)}
        for key, name, doc in (
            ("reference", "Matched quay outfitting records", baseline),
            ("turn", "Corridor turn tighter than diagonal", turn),
            ("underkeel", "Shallower outfitting quay", underkeel),
            ("crane-clear", "Module landed, crane release unconfirmed", crane_clear),
            ("seated", "Deck seating unconfirmed", seated),
        )
    }


def _steel_cases(project: str) -> dict:
    document = load_json(ROOT / "examples/supply/synthetic-steel-flow.json")
    vessel = project in ("yacht", "cruise")
    blocks = load_json(ROOT / f"examples/shipyard/synthetic-{project}-blocks.json") if vessel else None
    orders = planned_steel_lots(blocks) if vessel else None
    cases = {}
    for key in ("matched", "missing", "limited"):
        case = deepcopy(document)
        if key == "missing":
            case["products"]["PROFILE" if vessel else "REBAR"]["receipt"] = "MISSING"
        elif key == "limited":
            case["products"]["PLATE" if vessel else "REBAR"]["freightLimit_kg"] //= 20
        supply = steel_flow(case, project, "ore", ship_orders=orders, without=set())
        yard = {}
        if vessel:
            for route, forecast in supply["routes"].items():
                arrivals = {lot: row["usableArrival_min"] for lot, row in forecast["orders"].items()}
                result = block_plan(blocks, {}, steel_arrivals=arrivals)["baseline"]
                stages = {e["stage"] for e in result["ledger"] if "start_min" in e}
                yard[route] = {"erected": result["erectedBlocks"], "completion_min": result["completion_min"],
                               "latestWork_min": result["latestWork_min"], "stagesRun": sorted(stages)}
        cases[key] = {"routes": supply["routes"], "yard": yard}
    return cases


def _concrete_cases(project: str, geometry: dict | None) -> dict:
    baseline = load_json(ROOT / f"examples/concrete/synthetic-{project}.json")
    cases = {}
    for key, field, fault in (("matched", None, None), ("arrival", "arrivalReceipt", "MISSING"),
                              ("placement", "placementReceipt", "MISSING"),
                              ("quality", "qualityReceipt", "REJECTED"), ("binder", "receipt", "MISSING")):
        case = deepcopy(baseline)
        if key == "binder":
            case["stock"][2][field] = fault
        elif field:
            case["loads"][1][field] = fault
        variants = {}
        for count in range(1, 5):
            case["yard"]["mixers"] = count
            replay = concrete_flow(case, project, geometry, [])
            variants[count] = replay
        cases[key] = variants
    return cases


def _frame_cases(steel_cases: dict) -> dict:
    baseline = load_json(ROOT / "examples/mansion/synthetic-frame-shop.json")
    quarantine, short = deepcopy(baseline), deepcopy(baseline)
    quarantine["members"][7]["inspection"] = None
    short["shop"]["maxStockLength_mm"] = 6000
    return {
        key: {"name": label, "routes": {
            steel_case: {route: frame_shop(document, 3, profile_receipt=line["orders"].get("PROFILE"),
                                          shop_reasons=[], site_reasons=[], reviews={})
                         for route, line in case["routes"].items()}
            for steel_case, case in steel_cases.items()
        }}
        for key, label, document in (("matched", "Matched shop records", baseline),
                                     ("inspection", "Storey 2 inspection missing", quarantine),
                                     ("infeed", "Shorter saw infeed", short))
    }


def _backfill_cases(directory: Path) -> dict:
    examples = ROOT / "examples/earthworks"
    nominal = load_json(examples / "synthetic-backfill.json")
    density, barrier, width, borrow = (deepcopy(nominal) for _ in range(4))
    density["lifts"][2]["tests"][1]["wetDensity_kg_m3"] -= 150
    barrier["barrier"]["drainage"] = "REJECTED"
    width["selected"]["SIDE"] = "M2"
    borrow["borrow"]["receipt"] = None
    cases = {}
    for key, name, document in (("matched", "Matched lift tests", nominal),
                                 ("density", "Low density in third lift", density),
                                 ("drainage", "Unresolved drainage record", barrier),
                                 ("wide", "Wide machine on side strips", width),
                                 ("borrow", "Supplemental fill unconfirmed", borrow)):
        file = directory / f"fill-{key}.json"
        file.write_text(json.dumps(document), encoding="utf-8")
        options = dict(haulers=3, mission_case=examples / "synthetic-native-mission.json",
                       temporary_case=examples / "synthetic-temporary-works.json",
                       concrete_case=ROOT / "examples/concrete/synthetic-bunker.json", backfill_case=file)
        runs = {f"{skip}-{density}": build_plan(earthworks=skip, density=density, **options)["details"]["backfill"]
                for skip in SKIP_M3 for density in LOOSE_DENSITIES.values()}
        cases[key] = {"name": name, "runs": runs}
    return cases


def _cycle_cases(geometry: dict) -> dict:
    source = ROOT / "examples/earthworks"
    retracted = load_json(source / "synthetic-arm-cycle.json")
    short = deepcopy(retracted)
    short["arm"]["lengths_m"] = [3., 2., .55]
    raised = deepcopy(retracted)
    raised["receiver"]["rim_m"] = 3.25
    return {
        key: {"name": name, "result": excavator_cycle(geometry, case)}
        for key, name, case in (
            ("retracted", "Retracted lift", retracted),
            ("extended", "Extended lift", load_json(source / "synthetic-extended-arm-cycle.json")),
            ("short", "Shorter linkage", short),
            ("raised-rim", "Raised receiver rim", raised),
        )
    }


def bundle() -> dict:
    plans = {}
    for key in PROJECTS:
        variants = {}
        baseline = build_plan(key)
        for source, plan in (("ore", baseline), ("scrap", build_plan(key, steel="scrap"))):
            variants[source] = {
                "tasks": [{k: row[k] for k in ("key", "title", "phase", "needs", "machines", "review", "gates",
                                                "operatorByControl", "feedbackConcept", "robot_support")}
                          for row in plan["tasks"]],
                "fleet": plan["equipment"],
            }
        scale = baseline["details"].get("yard", {}).get("scaleOnly", {})
        plans[key] = {
            "variants": variants,
            "kit": _kit(baseline["kit"]),
            "excavation": baseline["details"].get("excavation"),
            "power": baseline["details"].get("power"),
            "scale": {k: v for k, v in scale.items() if k != "source"},
        }
    cycles = _cycle_cases(plans["bunker"]["excavation"])
    steel = {project: _steel_cases(project) for project in PROJECTS}
    yards = {project: _shipyard_cases(project, steel[project]) for project in ("yacht", "cruise")}
    floats = {project: _float_cases(project, cases) for project, cases in yards.items()}
    with TemporaryDirectory() as directory:
        earthworks = _earthworks(cycles, _temporary_cases(Path(directory)))
        backfill = _backfill_cases(Path(directory))
    return {"projects": plans, "sites": {case: site_screen(ROOT, case) for case in SITE_CASES},
            "earthworks": earthworks, "backfillCases": backfill, "groundCases": _ground_cases(),
            "excavatorCycles": cycles,
            "yardCases": yards, "floatCases": floats,
            "quayOutfitCases": {project: _quay_outfit_cases(project, cases) for project, cases in floats.items()},
            "steelCases": steel, "frameCases": _frame_cases(steel["mansion"]),
            "concreteCases": {key: _concrete_cases(key, (plans[key]["excavation"] or {}).get("quantities"))
                              for key in ("bunker", "mansion")}}


def refreshed() -> bytes:
    raw = PAGE.read_text(encoding="utf-8")
    if raw.count(MARKER) != 1:
        raise ValueError("expected a single project data block")
    before, after = raw.split(MARKER)
    _, tail = after.split("</script>", 1)
    script, = re.findall(r"<script>(.*?)</script>", tail, re.S)
    digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
    before, count = re.subn(r"script-src 'sha256-[^']+'", f"script-src 'sha256-{digest}'", before)
    if count != 1:
        raise ValueError("expected a single script hash in the content security policy")
    return (before + MARKER + safe_inline_json(bundle()) + "</script>" + tail).encode("utf-8")


if __name__ == "__main__":
    atomic_write_bytes(PAGE, refreshed(), root=ROOT)
