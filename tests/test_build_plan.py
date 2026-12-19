# SPDX-License-Identifier: Apache-2.0
"""Regressions for blocked land and shipyard equipment studies."""

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.build_plan import PROJECTS, build_plan
from open_construction_equipment.build_screens import foundation_screen, yard_screen
from open_construction_equipment.config import ConfigError
from open_construction_equipment.earthwork_costs import price_runs
from tools import build_plan_explorer


def tasks(plan):
    return {r["key"]: r for r in plan["tasks"]}


class BuildPlanTests(unittest.TestCase):
    def test_offline_page_data_and_script_hash_match(self):
        raw = build_plan_explorer.PAGE.read_bytes()
        self.assertEqual(raw, build_plan_explorer.refreshed())
        text = raw.decode("utf-8")
        self.assertNotIn("https://", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("innerHTML", text)
        self.assertNotIn("<script src", text)
        bundle = json.loads(text.split(build_plan_explorer.MARKER)[1].split("</script>")[0])
        self.assertEqual(set(bundle["projects"]), set(PROJECTS))
        self.assertIn("SCRAP", bundle["projects"]["mansion"]["variants"]["scrap"]["fleet"])
        fleets = bundle["earthworks"]
        self.assertEqual(len(fleets["scenarios"]), 4)
        self.assertEqual(len(fleets["kits"]), 6)
        comparison = fleets["scenarios"]["heaped-2090"]
        p = build_plan(earthworks="heaped", density=2090, haulers=3, missing_receipt=5)
        w = p["details"]["earthworks"]
        self.assertEqual(comparison["comparison"], w["uninterruptedComparison"])
        self.assertEqual(comparison["previews"]["3"]["balance"], w["replay"]["balance_m3"])
        self.assertEqual(fleets["range"], w["workingRange"])
        for key, battery in w["excavatorEnergy"]["cases"].items():
            self.assertEqual(comparison["previews"]["3"]["oneCharge"][key]["fault"], battery["oneChargeReplay"])
        fleet = w["fleetEnergy"]["haulerProfiles"]["DW15e"]
        ui_fleet = comparison["previews"]["3"]["fleetEnergy"]["DW15e"]
        self.assertEqual(ui_fleet["minimum"], fleet["fewestHaulersForEnergy"])
        for name, run in ui_fleet["runs"].items():
            reference = fleet["configurations"][name]
            self.assertEqual(run["fault"], {key: reference[key] for key in run["fault"]})
        return_case = build_plan_explorer.ROOT / "examples/earthworks/synthetic-return-hold.json"
        for receipt, preview in ((None, "normal"), (5, "fault")):
            mission_plan = build_plan(earthworks="heaped", density=2090, haulers=3, missing_receipt=receipt,
                                      mission_case=return_case)["details"]["earthworks"]["mission"]
            card = comparison["previews"]["3"]["missions"]["return"][preview]
            self.assertEqual(card["hold"]["event"], mission_plan["hold"]["event"])
            self.assertEqual(card["trace"], mission_plan["trace"][-8:])
            self.assertEqual(card["balance_cm3"], mission_plan["balance_cm3"])
        self.assertEqual(fleets["kits"]["3"]["kit"]["summary"], p["kit"]["summary"])
        self.assertIn("BW-016", fleets["affected"])
        cycle_case = build_plan_explorer.ROOT / "examples/earthworks/synthetic-extended-arm-cycle.json"
        cycle = build_plan(arm_cycle_case=cycle_case)["details"]["excavatorCycle"]
        self.assertEqual(bundle["excavatorCycles"]["extended"]["result"], json.loads(json.dumps(cycle)))
        earthwork_examples = build_plan_explorer.ROOT / "examples/earthworks"
        static = build_plan(earthworks="heaped", density=2090, haulers=3,
                            arm_cycle_case=earthwork_examples / "synthetic-arm-cycle.json",
                            arm_load_case=earthwork_examples / "synthetic-arm-load.json")["details"]["excavatorLoad"]
        embedded = comparison["armLoad"]
        self.assertEqual(embedded["payload"], static["payload"])
        reference = embedded["cycles"]["retracted"]["reference"]
        self.assertEqual(reference["state"], static["state"])
        self.assertEqual(reference["reasons"], static["reasons"])
        self.assertEqual(reference["ground"]["TRACK_CONTACT"]["margin"],
                         static["worstSamples"]["TRACK_CONTACT"]["margin"])
        yard = build_plan_explorer.ROOT / "examples/shipyard"
        dock = build_plan("cruise", blocks=yard / "synthetic-cruise-blocks.json",
                          dock_handling_case=yard / "synthetic-cruise-handling.json")["details"]["blockPlan"]
        self.assertEqual(bundle["yardCases"]["cruise"]["handling"]["result"], json.loads(json.dumps(dock)))
        hold = bundle["yardCases"]["cruise"]["handling-release"]["result"]["dockHandling"]["custody"]
        self.assertEqual((hold["seatedBlocks"], hold["releasedBlocks"], hold["berthReservedFor"]), (2, 1, "B2"))
        floating = build_plan("cruise", blocks=yard / "synthetic-cruise-blocks.json",
                              dock_handling_case=yard / "synthetic-cruise-handling.json",
                              float_case=yard / "synthetic-cruise-float-out.json")["details"]["floatOut"]
        self.assertEqual(bundle["floatCases"]["cruise"]["reference"]["yards"]["handling"],
                         json.loads(json.dumps(floating)))
        plate = build_plan("cruise", blocks=yard / "synthetic-cruise-blocks.json",
                           steel_case=yard.parent / "supply/synthetic-steel-flow.json",
                           plate_case=yard / "synthetic-cruise-plate-shop.json",
                           dock_handling_case=yard / "synthetic-cruise-handling.json",
                           float_case=yard / "synthetic-cruise-float-out.json")["details"]
        entry = bundle["yardCases"]["cruise"]["plates"]
        index = entry["receipts"]["matched"]["ore"]
        self.assertEqual(entry["receiptRuns"][index], json.loads(json.dumps(plate["blockPlan"])))
        launch = bundle["floatCases"]["cruise"]["reference"]["linkedYards"]["plates"][index]
        self.assertEqual(launch, json.loads(json.dumps(plate["floatOut"])))
        fitted = build_plan("cruise", blocks=yard / "synthetic-cruise-blocks.json",
                            dock_handling_case=yard / "synthetic-cruise-handling.json",
                            float_case=yard / "synthetic-cruise-float-out.json",
                            outfit_case=yard / "synthetic-cruise-quay-outfit.json")["details"]["quayOutfit"]
        self.assertEqual(bundle["quayOutfitCases"]["cruise"]["reference"]["confirmed"],
                         json.loads(json.dumps(fitted)))
        yacht_ukc = bundle["quayOutfitCases"]["yacht"]["underkeel"]["confirmed"]["baseline"]["hold"]
        self.assertEqual(yacht_ukc["module"], "U4")
        self.assertIn("WAYPOINT-1_QUAY_UNDER_KEEL_BELOW_INPUT", yacht_ukc["reasons"])
        self.assertEqual(
            bundle["quayOutfitCases"]["cruise"]["crane-clear"]["confirmed"]["baseline"]["quayCraneReservedFor"],
            "U2",
        )
        self.assertIsNone(
            bundle["quayOutfitCases"]["cruise"]["seated"]["confirmed"]["baseline"]["vesselCondition"],
        )
        examples = build_plan_explorer.ROOT / "examples"
        frame = build_plan("mansion", site_case="A", foundation=examples / "mansion/synthetic-foundation.json",
                           ground_case=examples / "mansion/synthetic-ground-matched.json",
                           steel_case=examples / "supply/synthetic-steel-flow.json",
                           concrete_case=examples / "concrete/synthetic-mansion.json",
                           frame_case=examples / "mansion/synthetic-frame-shop.json")["details"]["frameShop"]
        self.assertEqual(bundle["frameCases"]["matched"]["routes"]["matched"]["ore"], json.loads(json.dumps(frame)))
        temporary = build_plan(earthworks="heaped", density=2090, haulers=3,
                               mission_case=examples / "earthworks/synthetic-native-mission.json",
                               temporary_case=examples / "earthworks/synthetic-temporary-works.json",
                               earthwork_cost_case=examples / "earthworks/synthetic-earthwork-costs.json")
        staged = comparison["previews"]["3"]["missions"]["standby"]["normal"]
        temporary_run = temporary["details"]["earthworks"]["temporaryWorks"]
        self.assertEqual(staged["temporaryWorks"], {k: v for k, v in temporary_run.items() if k != "hold"})
        self.assertEqual(staged["confirmedTrips"], temporary["details"]["earthworks"]["mission"]["confirmedTrips"])
        costs = temporary["details"]["earthworks"]["costStudy"]
        for row in costs["candidates"]:
            preview = comparison["previews"][str(row["haulers"])]["missions"]["standby"]["normal"]
            self.assertEqual(price_runs(preview["costBasis"], costs["repeats"]), row)
        fill = build_plan(earthworks="levelled", density=1400, haulers=3,
                          mission_case=examples / "earthworks/synthetic-native-mission.json",
                          temporary_case=examples / "earthworks/synthetic-temporary-works.json",
                          concrete_case=examples / "concrete/synthetic-bunker.json",
                          backfill_case=examples / "earthworks/synthetic-backfill.json")["details"]["backfill"]
        self.assertEqual(bundle["backfillCases"]["matched"]["runs"]["levelled-1400"], fill)
        if shutil.which("node"):
            subprocess.run(["node", "--check"], input=text.split("<script>")[1].split("</script>")[0],
                           text=True, check=True, timeout=10)

    def test_quay_outfit_browser_logic_matches_python_on_outages_and_ukc_precision(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        text = build_plan_explorer.PAGE.read_text(encoding="utf-8")
        bundle_json = text.split(build_plan_explorer.MARKER)[1].split("</script>")[0]
        script = text.split("<script>")[1].split("</script>")[0]
        probe = r"""
const fs = require('fs');
const vm = require('vm');
const bundleJson = fs.readFileSync(0, 'utf8');
class Elem {
  constructor(tag) {
    this.tag = tag; this.children = []; this.attrs = {}; this.dataset = {};
    this.style = {}; this.className = ''; this.textContent = ''; this.value = '';
    this.hidden = false; this.open = false; this.selectedIndex = 0; this.scrollTop = 0;
    this.offsetTop = 0; this.classList = { toggle() {} };
  }
  appendChild(c) { this.children.push(c); return c; }
  replaceChildren(...cs) { this.children = [...cs]; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  toggleAttribute(k, f) { if (k === 'hidden') this.hidden = Boolean(f); }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  getContext() { return null; }
  focus() {}
  get rows() { return this.children; }
  get firstChild() { return this.children[0]; }
}
const els = {};
const getEl = id => {
  if (!els[id]) {
    els[id] = new Elem('div');
    if (id === 'plans') els[id].textContent = bundleJson;
    if (id === 'steel') els[id].value = 'ore';
    if (id === 'control') els[id].value = 'native';
    if (id === 'repeat') els[id].value = '1';
    if (id === 'steel-flow-case' || id === 'concrete-case') els[id].value = 'matched';
    if (id === 'mixers') els[id].value = '3';
  }
  return els[id];
};
const ctx = {
  document: {
    getElementById: getEl,
    createElement: tag => new Elem(tag),
    querySelectorAll: () => [],
  },
  Option: function(label, value) { const o = new Elem('option'); o.textContent = label; o.value = value; return o; },
  location: { hash: '#quay-outfit' },
  Math, Object, Array, Set, Number, String, Boolean, JSON,
};
vm.createContext(ctx);
vm.runInContext(process.env.PAGE_SCRIPT, ctx);
const tableText = node => {
  const out = [];
  const walk = n => {
    if (n.textContent) out.push(n.textContent);
    for (const c of n.children || []) walk(c);
  };
  walk(node);
  return out;
};
getEl('missing').value = 'DECK-CARRIER';
ctx.render(false);
const deckCellNote = getEl('outfit-cell-note').textContent;
const deckCustody = tableText(getEl('outfit-custody'));
getEl('missing').value = 'TRIAL';
ctx.render(false);
const trialCellNote = getEl('outfit-cell-note').textContent;
getEl('missing').value = '';
getEl('outfit-case').value = 'underkeel';
ctx.render(false);
const ukcScreens = tableText(getEl('outfit-screens'));
process.stdout.write(JSON.stringify({ deckCellNote, deckCustody, trialCellNote, ukcScreens }));
"""
        proc = subprocess.run(
            [node, "-e", probe], input=bundle_json, text=True, capture_output=True, timeout=15,
            env={**os.environ, "PAGE_SCRIPT": script},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertIn("unresolved while held", out["deckCellNote"])
        self.assertIn("70,329.33 t", out["deckCustody"])
        self.assertIn("unresolved while held", out["trialCellNote"])
        self.assertIn("0.7998", out["ukcScreens"])

    def test_complete_routes_are_blocked_and_have_no_orphan_inputs(self):
        for project in PROJECTS:
            for source in ("ore", "scrap"):
                with self.subTest(project=project, source=source):
                    p = build_plan(project, steel=source)
                    seen = set()
                    for key, row in tasks(p).items():
                        self.assertTrue(set(row["needs"]) <= seen)
                        seen.add(key)
                        self.assertFalse(row["physicalStartAllowed"])
                        self.assertEqual(row["reviewStatus"], "UNRESOLVED")
                        if row["primaryOperatorConcept"] == "machine":
                            self.assertTrue(row["feedbackConcept"]["holdForReview"])
                            self.assertFalse(row["feedbackConcept"]["automaticRestart"])
                        self.assertTrue(row["review"])
                        for mid in row["machines"]:
                            self.assertIn(key, p["equipment"][mid]["tasks"])
                    self.assertEqual(len(seen), len(p["tasks"]))
                    self.assertEqual(len(seen), sum(p["operatorCounts"].values()))
                    self.assertEqual("MINE" in seen, source == "ore")
                    self.assertEqual("SCRAP" in seen, source == "scrap")
                    self.assertEqual(tasks(p)["STEEL"]["needs"], ("IRON" if source == "ore" else "SCRAP",))
                    for flag in ("constructionAuthorized", "physicalAutonomyAuthorized", "physicalValidationPerformed",
                                 "launchAuthorized", "manufacturingRelease", "procurementAuthorized", "siteKnown"):
                        self.assertIs(p[flag], False)
                    self.assertIsNone(p["kit"]["projectCost_usd"])
                    self.assertIsNone(p["kit"]["automationSavings_usd"])
                    self.assertTrue(p["kit"]["unpricedEquipment"])
                    json.dumps(p, allow_nan=False)

    def test_bunker_links_and_actual_placeholder_gap(self):
        p = build_plan()
        rows, data = tasks(p), p["details"]
        self.assertEqual(len(data["humanGates"]), 15)
        self.assertTrue(all(g["status"] == "UNRESOLVED" for g in data["humanGates"]))
        self.assertEqual(sum(k.startswith("BW-") for k in rows), 22)
        self.assertEqual(data["fleet"]["OCE-EXC-01"]["availability"], "missing")
        self.assertNotIn("OCE-CTL-01", rows["BW-008"]["machines"])
        for key, primary in [("BW-008", "OCE-EXC-01"), ("BW-009", "OCE-HAUL-01"), ("BW-016", "OCE-COMP-01")]:
            self.assertEqual(rows[key]["machines"][0], primary)
        self.assertIn("SHORE", rows["BW-008"]["machines"])
        self.assertIn("BG-006", rows["BW-008"]["gates"])
        self.assertIn("BATCH", rows["BW-014"]["needs"])
        self.assertIn("BARS", rows["BW-011"]["needs"])
        self.assertIn("EXCAVATOR_DEPTH_SHORTFALL", rows["BW-022"]["includingUpstreamGaps"])
        dig = data["excavation"]
        self.assertEqual(dig["depthShortfall_m"], 1.15)
        self.assertEqual(dig["quantities"]["looseSpoil_m3"], 136.875)
        self.assertIsNone(dig["allLooseSpoilPayloadOnlyMinimumTrips"])
        self.assertFalse(dig["reachVerified"])
        self.assertEqual(build_plan(density=1500)["details"]["excavation"]["allLooseSpoilPayloadOnlyMinimumTrips"], 137)

    def test_humanoid_never_inherits_specialist_or_excavation_role(self):
        auto = build_plan()
        legacy = build_plan(control="legacy")
        fallback = build_plan(control="legacy", without=("HUM-01",))
        manual = build_plan(control="manual")
        self.assertEqual(auto["humanoid"]["status"], "idle")
        self.assertEqual(tasks(legacy)["KITS"]["primaryOperatorConcept"], "humanoid")
        self.assertIn("HUM-01", legacy["kit"]["unpricedEquipment"])
        self.assertEqual(tasks(fallback)["KITS"]["primaryOperatorConcept"], "specialist")
        self.assertEqual(tasks(legacy)["BW-008"]["primaryOperatorConcept"], "machine")
        self.assertTrue(tasks(legacy)["BW-015"]["robot_support"])
        self.assertEqual(tasks(legacy)["BW-015"]["primaryOperatorConcept"], "specialist")
        self.assertEqual(manual["operatorCounts"]["specialist"], len(manual["tasks"]))

    def test_nominal_energy_is_partial_and_shared_only_within_machine_type(self):
        base = build_plan()
        two = build_plan(haulers=2)
        energy = base["details"]["power"]["byEquipment"]
        self.assertEqual(energy["OCE-EXC-01"]["minimumAdditionalEnergy_kWh"], 50)
        self.assertEqual(energy["OCE-HAUL-01"]["minimumAdditionalEnergy_kWh"], 6)
        self.assertIsNone(energy["OCE-COMP-01"]["minimumAdditionalEnergy_kWh"])
        self.assertIsNone(energy["OCE-ROVER-01"]["modeledDemand_kWh"])
        self.assertEqual(two["details"]["power"]["byEquipment"]["OCE-HAUL-01"]["minimumAdditionalEnergy_kWh"], 0)
        self.assertIn("OCE-EXC-01_SINGLE_CHARGE_DEFICIT", tasks(two)["BW-008"]["directGaps"])
        self.assertEqual(base["details"]["excavation"]["quantities"]["grossConcreteMassProxy_kg"], 42390)

    def test_outages_propagate_only_on_dependent_branches(self):
        p = build_plan("cruise", without=("GANTRY", "CABIN"))
        rows = tasks(p)
        self.assertEqual(rows["TRIALS"]["includingUpstreamGaps"],
                         ["CABIN", "DOCK_AND_BLOCK_LIFT_CAPACITY_UNKNOWN", "GANTRY", "STABILITY_AND_WATERTIGHTNESS_UNKNOWN"])
        self.assertNotIn("CABIN", rows["FLOAT"]["includingUpstreamGaps"])
        self.assertIn("TRIALS", p["equipment"]["GANTRY"]["affectedIfAbsent"])
        self.assertNotIn("PANEL", p["equipment"]["GANTRY"]["affectedIfAbsent"])
        self.assertIn("JOINERY", tasks(build_plan("yacht")))
        self.assertNotIn("JOINERY", rows)
        self.assertFalse({"OCE-EXC-01", "OCE-COMP-01"} & p["equipment"].keys())
        self.assertEqual(rows["QUAY"]["needs"], ("FLOAT",))
        self.assertEqual(rows["TRIALS"]["needs"], ("TESTS",))

    def test_parts_and_tooling_reconcile_for_repeated_builds(self):
        original = build_plan()["kit"]
        more = build_plan(haulers=2, repeats=10)["kit"]
        self.assertGreater(more["summary"]["total_mass_kg"], original["summary"]["total_mass_kg"])
        self.assertEqual(more["syntheticKitAllocationPerBuild_usd"], more["summary"]["total_synthetic_cost_usd"] / 10)
        for part in more["parts"]:
            self.assertEqual(part["total_quantity"], sum(
                s["quantity"] * u["quantity"] for s in more["selections"]
                for u in s["parts_per_unit"] if u["part_id"] == part["part_id"]
            ))
            self.assertTrue(part["make_buy"])
        self.assertEqual(len(more["tools"]), more["summary"]["unified_tooling_count"])
        self.assertEqual(build_plan(without=("OCE-EXC-01",))["kit"], original)

    def test_reference_scale_and_independent_block_equipment_mismatches(self):
        ref = yard_screen("yacht", None)["scaleOnly"]
        case = {"synthetic": True, "netDockLength_m": ref["length_m"], "netDockWidth_m": ref["beam_m"],
                "outfittedBlock_kg": 10, "rigging_kg": 1, "transporterLimit_kg": 10, "gantryLimit_kg": 10}
        yacht = yard_screen("yacht", case)
        self.assertEqual(yacht["exceeded"], ["gantryLimit_kg"])
        self.assertEqual(yacht["differences"]["gantryLimit_kg"], -1)
        equal = yard_screen("yacht", {**case, "gantryLimit_kg": 11})
        self.assertEqual(equal["review"], "REVIEW_REQUIRED")
        self.assertFalse(equal["liftVerified"] or equal["dockVerified"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "yard.json"
            path.write_text(json.dumps({**case, "transporterLimit_kg": 9}), encoding="utf-8")
            rows = tasks(build_plan("cruise", yard=path))
        self.assertEqual(rows["DOCK"]["directGaps"], ["netDockLength_m", "netDockWidth_m"])
        self.assertEqual(rows["BLOCK"]["directGaps"], ["transporterLimit_kg"])
        self.assertEqual(rows["HULL"]["directGaps"], ["gantryLimit_kg"])
        self.assertIn("gantryLimit_kg", rows["TRIALS"]["includingUpstreamGaps"])
        for bad in ({"rigging_kg": True}, {"dockAddress": "x"}, {"synthetic": False}):
            with self.assertRaises(ConfigError):
                yard_screen("yacht", {**case, **bad})

    def test_independent_ground_flags_and_storey_dependencies(self):
        p = build_plan("mansion", site_case="B", storeys=5)
        self.assertEqual(p["details"]["site"]["risks"]["KARST_BEDROCK"], "HIGH")
        self.assertIn("SITE_ENGINEERING_REVIEW", tasks(p)["CHECK-5"]["includingUpstreamGaps"])
        self.assertIn("CHECK-4", tasks(p)["LEVEL-5"]["needs"])
        self.assertEqual(tasks(p)["SKIN"]["needs"], ("CHECK-5",))
        low = build_plan("mansion", site_case="A")
        self.assertFalse(low["details"]["site"]["voidsExcluded"])
        self.assertIn("FOUNDATION_UNKNOWN", tasks(low)["FOUND"]["includingUpstreamGaps"])
        hard = build_plan("mansion", site_case="C")
        self.assertIn("SITE_REJECT_ON_MODELED_CONSTRAINT", tasks(hard)["HANDOVER"]["includingUpstreamGaps"])

    def test_pressure_and_movement_inputs_are_independent_and_strict(self):
        # Dimensionless-in-spirit arithmetic fixtures, no engineering selections.
        case = {"synthetic": True, "baseLoad_kN": 1, "contactArea_m2": 2, "pressureLimit_kPa": 1,
                "settlementLimit_mm": 2, "differenceLimit_mm": 1, "levels": [
                    {"addedLoad_kN": 1, "settlement_mm": 2, "difference_mm": 1},
                    {"addedLoad_kN": 2, "settlement_mm": 3, "difference_mm": 2},
                ]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "loads.json"
            path.write_text(json.dumps(case), encoding="utf-8")
            p = build_plan("mansion", storeys=2, foundation=path)
        levels = p["details"]["foundation"]["levels"]
        self.assertEqual(levels[0]["exceeded"], [])
        self.assertEqual(levels[1]["meanPressure_kPa"], 2)
        self.assertEqual(len(levels[1]["exceeded"]), 3)
        self.assertIn("FOUNDATION_EXCEEDS_INPUT", tasks(p)["FOUND"]["includingUpstreamGaps"])
        self.assertIn("differenceLimit_mm", tasks(p)["CHECK-2"]["directGaps"])
        for edit in ({"synthetic": 1}, {"levels": []}, {"contactArea_m2": 0}, {"pressureLimit_kPa": float("nan")},
                     {"levels": [True, False]}, {"siteLatitude": 0}, {"approved": True}):
            with self.assertRaises(ConfigError):
                foundation_screen({**case, **edit}, 2)

    def test_invalid_or_irrelevant_inputs_rejected(self):
        for options in ({"storeys": 4}, {"project": "mansion", "storeys": 1}, {"project": "cruise", "site_case": "A"},
                        {"density": -1}, {"density": float("inf")}, {"density": False}, {"repeats": 0},
                        {"without": ("TYPO",)}, {"control": "override"}, {"haulers": 0}, {"steel": "unverified"}):
            with self.subTest(options=options), self.assertRaises(ConfigError):
                build_plan(**options)

    def test_cli_json_and_failed_input_do_not_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            args = ["build-plan", "--project", "yacht", "--without", "PANEL", "--output-dir", temp, "--json"]
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(cli.main(args), 0)
            path = Path(temp) / "result.json"
            self.assertIn("PANEL", tasks(json.loads(output.getvalue()))["TRIALS"]["includingUpstreamGaps"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main([*args, "--storeys", "5"]), 2)
            self.assertEqual(path.read_text(encoding="ascii"), output.getvalue())
