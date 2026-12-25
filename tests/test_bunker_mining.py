# SPDX-License-Identifier: Apache-2.0
"""Comprehensive unit, edge-case, regression, schema, SVG, HTML & CLI tests for Wave 32 Bunker & Mining."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.acms_v2_compiler import compile_acms_v2_building
from open_construction_equipment.acms_v2_physics import (
    ACMS_V2_PACKAGES_BY_KEY,
    run_acms_v2_physics_suite,
)
from open_construction_equipment.acms_v2_rig0 import run_acms_v2_rig0_suite
from open_construction_equipment.bunker_mining_drawings import (
    BUNKER_MINING_DRAWING_FILES,
    render_all_bunker_mining_drawings,
)
from open_construction_equipment.bunker_mining_economics import (
    MATERIAL_PRICE_REGISTER,
    STRATA_IDS,
)
from open_construction_equipment.bunker_mining_studio import (
    BUNKER_MINING_HTML_REL,
    BUNKER_MINING_SCHEMA,
    build_bunker_mining_bundle,
    render_bunker_mining_studio_html,
    serialize_bunker_mining_json,
)
from open_construction_equipment.bunker_multiscale import (
    SCALE_IDS,
    model_dispersed_rural_logistics_and_tax,
    reject_private_location_data,
    size_bunker_scale,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.equipment_catalog import (
    CATALOG_DATABASE_REL,
    build_equipment_catalog_report,
    load_equipment_database,
)
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

REPO_ROOT = repository_root()


class BunkerMiningWave32Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = build_bunker_mining_bundle(root=REPO_ROOT)
        cls.schema = json.loads((REPO_ROOT / "schemas/bunker-mining-result.schema.json").read_text(encoding="utf-8"))

    def test_strict_schema_and_epistemic_boundaries(self) -> None:
        _assert_no_open_schema_objects(self.schema, "schemas/bunker-mining-result.schema.json")
        _validate_against_local_schema(
            self.bundle, self.schema, self.schema.get("$defs", {}), "bunker-mining-all"
        )
        filtered = build_bunker_mining_bundle(
            root=REPO_ROOT,
            scale_filter="MEDIUM_100M2",
            strata_filter="STRATA_LIMESTONE_BENCH",
            excavation_mode="shored",
            site_count=5,
            inter_site_spacing_km=150.0,
        )
        _validate_against_local_schema(
            filtered, self.schema, self.schema.get("$defs", {}), "bunker-mining-filtered"
        )
        self.assertEqual(self.bundle["schema"], BUNKER_MINING_SCHEMA)
        self.assertEqual(self.bundle["status"], "SIMULATED_UNREVIEWED")
        self.assertIs(self.bundle["physicalValidationPerformed"], False)
        self.assertIs(self.bundle["constructionAuthorized"], False)
        self.assertIs(self.bundle["fabricationRelease"], False)
        self.assertIs(self.bundle["quotesObtained"], False)
        self.assertIs(self.bundle["procurementAuthorized"], False)
        self.assertIs(self.bundle["occupancyAuthorized"], False)
        self.assertIs(self.bundle["locationDataRetained"], False)
        self.assertTrue(self.bundle["bunker01PreservationBoundary"]["legacyBunker01Unmodified"])
        self.assertTrue(self.bundle["bunker01PreservationBoundary"]["legacyBunker01NonHabitable"])
        self.assertEqual(self.bundle["bunker01PreservationBoundary"]["legacyHumanGatesUnresolved"], 15)

    def test_multiscale_bunker_sizing_and_habitable_code_gates(self) -> None:
        scales = self.bundle["bunkerScales"]
        self.assertEqual(tuple(scales.keys()), SCALE_IDS)

        mini = scales["MINI_12M2"]
        self.assertTrue(mini["bunker01BaselineGeometryMatch"])
        self.assertAlmostEqual(mini["geometry"]["internalLength_m"], 4.0, places=3)
        self.assertAlmostEqual(mini["geometry"]["internalWidth_m"], 3.0, places=3)
        self.assertAlmostEqual(mini["geometry"]["storeyClearHeight_m"], 2.4, places=3)
        self.assertAlmostEqual(mini["geometry"]["excavationDepth_m"], 3.65, places=3)
        self.assertIs(mini["habitableCodeGateStudy"]["applicable"], False)
        self.assertEqual(mini["habitableCodeGateStudy"]["occupancyClass"], "NON_HABITABLE_UTILITY_ONLY")
        self.assertIs(mini["habitableCodeGateStudy"]["occupancyAuthorized"], False)

        # Benched excavation always removes more soil than shored vertical-wall excavation.
        for sid in SCALE_IDS:
            benched = size_bunker_scale(sid, excavation_mode="benched")
            shored = size_bunker_scale(sid, excavation_mode="shored")
            self.assertGreater(
                benched["earthworks"]["bankExcavationVolume_m3"],
                shored["earthworks"]["bankExcavationVolume_m3"],
            )
            self.assertGreater(shored["earthworks"]["shoringWallFaceArea_m2"], 0.0)
            self.assertEqual(benched["earthworks"]["shoringWallFaceArea_m2"], 0.0)
            self.assertAlmostEqual(
                benched["structuralAndEnvelopeQuantities"]["helicalAnchorAllowableCapacityEach_kN"],
                125.12,
                places=2,
            )
            self.assertGreaterEqual(
                benched["structuralAndEnvelopeQuantities"]["upliftSafetyFactorAnchorsOnly"],
                1.5,
            )

        # Medium & mansion carry code-gated habitable study with unresolved CO/AHJ gates.
        for sid in ("MEDIUM_100M2", "MANSION_600M2_1L", "MANSION_600M2_2L"):
            hab = scales[sid]["habitableCodeGateStudy"]
            self.assertIs(hab["applicable"], True)
            self.assertEqual(hab["occupancyClass"], "CODE_GATED_HABITABLE_STUDY_ONLY")
            self.assertIs(hab["occupancyAuthorized"], False)
            self.assertIs(hab["certificateOfOccupancyObtained"], False)
            self.assertIs(hab["ahjApprovalObtained"], False)
            self.assertGreaterEqual(hab["dualRemoteEgress"]["exitCountRequired"], 2)
            self.assertTrue(hab["dualRemoteEgress"]["smokeReliefShaftIncluded"])
            self.assertTrue(hab["emergencyPowerAndWaterSanitation"]["indoorCombustionProhibited"])
            self.assertGreaterEqual(len(hab["requiredCodeGates"]), 5)

        self.assertTrue(scales["MANSION_600M2_1L"]["geometry"]["triggersSwpppOneAcre"])
        self.assertFalse(mini["geometry"]["triggersSwpppOneAcre"])

    def test_equipment_gap_closures_quarry_and_underground_fleet(self) -> None:
        em = self.bundle["equipmentAndMaintenance"]
        self.assertEqual(em["catalogEquipmentTotal"], 27)
        self.assertEqual(em["catalogApplicationsTotal"], 38)
        gc = em["gapClosures"]
        self.assertTrue(gc["oceExc01DepthGapClosed"]["closed"])
        self.assertAlmostEqual(gc["oceExc01DepthGapClosed"]["resolvedMaxDepth_m"], 4.85, places=2)
        self.assertTrue(gc["oceExc01EnergyGapClosed"]["closed"])
        self.assertGreater(gc["oceExc01EnergyGapClosed"]["resolvedUsable_kWh"], 80.0)
        self.assertTrue(gc["haulAndCompactorSpecGapsResolved"]["oceHaul01Present"])
        self.assertTrue(gc["haulAndCompactorSpecGapsResolved"]["oceComp01Present"])
        self.assertTrue(gc["mEarthVsExc01DeepPitContradictionResolved"]["resolved"])

        # M-EARTH source specs & docs must NOT claim to replace/supersede EXC-01; deep pits belong to OCE-EXC-DEEP-01.
        m_earth_spec = ACMS_V2_PACKAGES_BY_KEY["m-earth"]
        self.assertNotIn("EXC-01", m_earth_spec.replaces_legacy)
        replaces_joined = " ".join(m_earth_spec.replaces_legacy)
        self.assertIn("OCE-EXC-DEEP-01", replaces_joined)
        self.assertIn("3.65-8.90 m", replaces_joined)
        for rel_doc in (
            "hardware/acms-v2-m-earth/README.md",
            "hardware/acms-v2-m-earth/analysis/AN-V2E-001A-m-earth-braking-aux-assay-screen.md",
        ):
            doc_text = (REPO_ROOT / rel_doc).read_text(encoding="utf-8")
            self.assertNotIn("`EXC-01`", doc_text, f"{rel_doc} still claims M-EARTH replaces EXC-01")
            self.assertIn("OCE-EXC-DEEP-01", doc_text)
            self.assertIn("3.65-8.90 m", doc_text)

        # Surface quarry flowsheet & underground mining round cycle
        qf = em["surfaceQuarryFlowsheet"]
        self.assertEqual(qf["bottleneckThroughputCrushed_t_per_h"], 35.0)
        self.assertEqual(qf["bottleneckThroughputAlluvialScreenOnly_t_per_h"], 60.0)
        self.assertEqual(len(qf["stages"]), 6)

        um = em["undergroundMiningCycle"]
        self.assertEqual(um["headingCrossSection_m"], [3.5, 3.5])
        self.assertAlmostEqual(
            sum(um["cycleBreakdown_h"].values()), um["totalRoundCycle_h"], places=2
        )

    def test_defect_6a_wear_schedule_battery_inflation_fixed(self) -> None:
        db = load_equipment_database(REPO_ROOT / CATALOG_DATABASE_REL)
        rep = build_equipment_catalog_report(db)
        by_id = {row["equipment_id"]: row for row in rep["equipment_summaries"]}

        # Non-garage battery machines must NOT inherit 7,300 garage lift cycles/yr.
        for eid in ("OCE-CTL-01", "OCE-EXC-01", "OCE-EXC-DEEP-01", "OCE-HAUL-01", "ACMS-CARRIER-01"):
            ws = by_id[eid]["preventive_wear_schedule"]
            self.assertNotEqual(ws["duty_profile_id"], "GARAGE_PUZZLE_LIFT")
            self.assertLessEqual(ws["assumed_battery_charge_cycles_per_year"], 500)
            bat = next(w for w in ws["wear_items"] if w["part_id"] == "PART-BAT-LFP-PACK")
            self.assertLessEqual(
                bat["replacements_10yr"], 2 * bat["installed_quantity"], f"{eid} LFP 10-yr replacements inflated"
            )
            self.assertGreaterEqual(bat["replacements_10yr"], bat["installed_quantity"])

        # OCE-MPG-01 retains exact 7,300 garage lift cycles/yr baseline.
        mpg_ws = by_id["OCE-MPG-01"]["preventive_wear_schedule"]
        self.assertEqual(mpg_ws["assumed_annual_cycles"], 7300)

    def test_defect_6b_acms_v2_v3_buried_bunker_reconciled(self) -> None:
        phys = run_acms_v2_physics_suite()
        v3_comp = compile_acms_v2_building("V3")
        rig0 = run_acms_v2_rig0_suite()

        v3_mn = phys["variantThermodynamics"]["variants"]["V3"]["acmsV2MachineNative"]
        v2_mn = phys["variantThermodynamics"]["variants"]["V2"]["acmsV2MachineNative"]
        passive_by_id = {row["id"]: row["mass_t"] for row in v3_mn["passiveBreakdown"]}
        passive_labels = {row["id"]: row["label"] for row in v3_mn["passiveBreakdown"]}
        v2_passive_labels = {row["id"]: row["label"] for row in v2_mn["passiveBreakdown"]}
        # Zero windows/glazing in V3 buried bunker passive, active, and DAG items
        self.assertNotIn("recycled_cullet_glazing", passive_by_id)
        self.assertIn("bulkhead/hatch frames", passive_labels["recycled_al_extrusions"].lower())
        self.assertIn("window frames", v2_passive_labels["recycled_al_extrusions"].lower())
        for row in v3_mn["passiveBreakdown"] + v3_mn["activeMepBreakdown"]:
            for forbidden in ("window", "glazing"):
                self.assertNotIn(forbidden, row["id"].lower(), f"V3 item id {row['id']!r} leaked {forbidden!r}")
                self.assertNotIn(forbidden, row["label"].lower(), f"V3 item label {row['label']!r} leaked {forbidden!r}")
        for task in v3_comp["buildScheduleDag"]["tasks"]:
            for forbidden in ("window", "glazing"):
                self.assertNotIn(forbidden, task["name"].lower(), f"V3 DAG task {task['id']} leaked {forbidden!r}")
        self.assertGreater(passive_by_id["dual_hdpe_geomembrane"], 0.0)
        self.assertGreater(passive_by_id["helical_uplift_anchors"], 0.0)
        self.assertGreater(passive_by_id["outer_drainage_gallery_blocks"], 0.0)
        # Reconciled 144 allowable helical uplift anchors across compiler & Rig 0
        self.assertEqual(
            v3_comp["variantSpecials"]["bunkerHydrostaticAndWaterproofing"]["helicalAnchorCount"], 144
        )
        self.assertEqual(rig0["benchMechanics"]["helicalPileAndPlateBearing"]["v3Bunker18MNAnchorCount"], 144)
        # Reconciled build duration (no 82.59 vs 84.0 h drift)
        self.assertAlmostEqual(
            v3_mn["autonomousBuildDuration_h"],
            v3_comp["buildScheduleDag"]["criticalPathMakespan_h"],
            places=2,
        )
        self.assertAlmostEqual(v3_comp["buildScheduleDag"]["criticalPathMakespan_h"], 181.79, places=2)
        wp07 = next(wp for wp in v3_comp["buildScheduleDag"]["tasks"] if wp["id"] == "WP-07")
        self.assertIn("sealed buried envelope", wp07["name"].lower())
        self.assertIn("bulkhead/hatch", wp07["name"].lower())

    def test_material_prices_and_tco_crossover_monotonicity(self) -> None:
        mpr = self.bundle["materialPriceRegister"]
        self.assertEqual(mpr["itemCount"], len(MATERIAL_PRICE_REGISTER))
        self.assertGreaterEqual(mpr["itemCount"], 21)
        for item in mpr["items"]:
            self.assertLessEqual(item["low_USD"], item["mid_USD"])
            self.assertLessEqual(item["mid_USD"], item["high_USD"])

        # Material cost scales monotonically with floor area (mini < medium < mansion)
        rollups = mpr["scaleCostRollups"]
        self.assertLess(rollups["MINI_12M2"]["totals"]["mid_USD"], rollups["MEDIUM_100M2"]["totals"]["mid_USD"])
        self.assertLess(rollups["MEDIUM_100M2"]["totals"]["mid_USD"], rollups["MANSION_600M2_1L"]["totals"]["mid_USD"])

        # TCO: single mini build prefers rent; multi-site mansion builds favor DIY open hardware
        comps = {c["scaleId"]: c for c in self.bundle["tcoAnalysis"]["scaleComparisons"]}
        mini_1 = next(r for r in comps["MINI_12M2"]["campaigns"] if r["siteCount"] == 1)
        self.assertEqual(mini_1["lowestCostPathway"], "RENT_COMMERCIAL")
        mansion_5 = next(r for r in comps["MANSION_600M2_1L"]["campaigns"] if r["siteCount"] == 5)
        self.assertEqual(mansion_5["lowestCostPathway"], "DIY_OPEN_HARDWARE")

    def test_spoil_mass_conservation_haul_nrv_and_honest_strata(self) -> None:
        spoil = self.bundle["spoilEconomics"]
        self.assertIs(spoil["mineralAssayPerformed"], False)
        self.assertEqual(len(spoil["lawfulSaleChannels"]), 6)
        self.assertGreaterEqual(len(spoil["complianceGates"]), 6)

        matrix = spoil["matrixByScaleAndStrata"]
        self.assertEqual(len(matrix), len(SCALE_IDS))
        for sid, strata_map in matrix.items():
            self.assertEqual(len(strata_map), len(STRATA_IDS))
            for stid, combo in strata_map.items():
                vm = combo["volumesAndMasses"]
                self.assertTrue(vm["massConserved"], f"Mass not conserved for {sid}/{stid}")
                self.assertLessEqual(vm["massConservationError_t"], 1e-4)
                total_t = vm["internalOnSiteReuse_t"] + vm["offSiteSellable_t"] + vm["disposalTippingWaste_t"]
                self.assertAlmostEqual(total_t, vm["inSituWetMass_t"], places=1)
                total_pct = vm["internalOnSiteReuse_pct"] + vm["offSiteSellable_pct"] + vm["disposalTippingWaste_pct"]
                self.assertAlmostEqual(total_pct, 100.0, places=1)

                # Haul distance NRV monotonically non-increasing from 0 to 100 km
                curve = combo["haulDistanceNrvCurve"]
                self.assertEqual(curve[0]["haulDistance_km"], 0.0)
                self.assertEqual(curve[-1]["haulDistance_km"], 100.0)
                for prev, nxt in zip(curve, curve[1:]):
                    self.assertGreaterEqual(prev["offSiteSellableNrvMid_USD"], nxt["offSiteSellableNrvMid_USD"])

            # Karst/peat exclusion must have 0 sellable mass and positive tipping fees
            karst = strata_map["STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION"]
            self.assertEqual(karst["volumesAndMasses"]["offSiteSellable_t"], 0.0)
            self.assertGreater(karst["economicsSummary_USD"]["disposalTippingFees_USD"], 0.0)
            self.assertIsNone(karst["economicsSummary_USD"]["offSiteSaleBreakevenHaulDistance_km"])

            # Mineralized belt honesty note must explicitly disclaim ordinary parcel ore odds
            min_note = strata_map["STRATA_MINERALIZED_BELT_HONEST"]["honestMineralIncidenceNote"].lower()
            self.assertIn("99.9%", min_note)

    def test_dispersed_logistics_tax_honesty_and_fail_closed_edge_inputs(self) -> None:
        lg = self.bundle["dispersedRuralLogisticsAndTax"]
        self.assertIs(lg["locationDataRetained"], False)
        tax = lg["unincorporatedPropertyTaxSensitivity"]
        self.assertIs(tax["concealmentOrTaxEvasionGuidanceIncluded"], False)
        self.assertIs(tax["taxAdviceProvided"], False)
        self.assertIs(tax["ahjConfirmationRequired"], True)
        self.assertIn("county", tax["legalRealitySummary"].lower())
        self.assertIn("municipal", tax["legalRealitySummary"].lower())

        # Solar trailer energy closure
        st = lg["mobileSolarChargingTrailer"]
        self.assertLess(st["winterSolarCoverageFraction"], st["summerSolarCoverageFraction"])
        self.assertAlmostEqual(
            st["winterDailySolarHarvest_kWh"] + st["winterDailyGridOrGensetMakeup_kWh"],
            st["dailyActiveFleetDemand_kWh"],
            places=2,
        )

        # Bridge screening flags heavy >= 10 t machines over 20 t rural bridge limit
        bridge_by_id = {row["equipmentId"]: row for row in lg["bridgeAndAxleScreening"]}
        self.assertTrue(bridge_by_id["OCE-CTL-01"]["passesPostedRuralBridgeLimit"])
        self.assertFalse(bridge_by_id["OCE-EXC-DEEP-01"]["passesPostedRuralBridgeLimit"])
        self.assertFalse(bridge_by_id["OCE-CRUSH-JAW-01"]["passesPostedRuralBridgeLimit"])
        self.assertFalse(bridge_by_id["OCE-CRUSH-JAW-01"]["withinFederal36p3tLimit"])
        self.assertIn("36.3 t", bridge_by_id["OCE-CRUSH-JAW-01"]["mitigationIfOverBridgeLimit"])

        # Privacy / location rejection fail-closed tests
        for bad_payload in (
            {"latitude": 44.123, "longitude": -114.567},
            {"parcel_id": "APN-123-456-789"},
            {"street_address": "123 Rural Rd"},
            {"notes": "Coordinates 45.1234, -110.5678 near creek"},
            {"notes": "APN 042-119-08 in unincorporated county"},
        ):
            with self.assertRaises(ConfigError):
                reject_private_location_data(bad_payload)
        # Clean generic inputs AND full serialized bunker-mining output payload pass privacy audit
        reject_private_location_data({"siteCount": 3, "interSiteSpacing_km": 100.0})
        reject_private_location_data(self.bundle, "bunkerMiningResult")
        reject_private_location_data(serialize_bunker_mining_json(self.bundle), "bunkerMiningJson")
        reject_private_location_data(render_bunker_mining_studio_html(self.bundle), "bunkerMiningStudioHtml")

        # Full output payload serialization and HTML rendering must fail closed on injected private location tokens
        def _poison_bundle(mutator) -> dict:
            poisoned = copy.deepcopy(self.bundle)
            mutator(poisoned)
            return poisoned

        poison_cases = (
            lambda d: d.update({"latitude": 44.1234}),
            lambda d: d.update({"locationDataRetained": True}),
            lambda d: d.update({"notice": "Site at 45.1234, -110.5678 near creek"}),
            lambda d: d["bunker01PreservationBoundary"].update({"statement": "Located at 123 Rural Rd"}),
            lambda d: d["dispersedRuralLogisticsAndTax"]["unincorporatedPropertyTaxSensitivity"].update(
                {"legalRealitySummary": "Applies to APN 042-119-08 in county"}
            ),
        )
        for mutate in poison_cases:
            poisoned = _poison_bundle(mutate)
            with self.assertRaises(ConfigError):
                serialize_bunker_mining_json(poisoned)
            with self.assertRaises(ConfigError):
                render_all_bunker_mining_drawings(poisoned)
            with self.assertRaises(ConfigError):
                render_bunker_mining_studio_html(poisoned)

        # Invalid numeric & filter edge cases fail closed
        scales = self.bundle["bunkerScales"]
        with self.assertRaises(ConfigError):
            size_bunker_scale("UNKNOWN_SCALE")
        with self.assertRaises(ConfigError):
            size_bunker_scale("MINI_12M2", excavation_mode="explosive")
        with self.assertRaises(ConfigError):
            model_dispersed_rural_logistics_and_tax(scales, site_count=0)
        with self.assertRaises(ConfigError):
            model_dispersed_rural_logistics_and_tax(scales, site_count=25)
        with self.assertRaises(ConfigError):
            model_dispersed_rural_logistics_and_tax(scales, inter_site_spacing_km=float("nan"))
        with self.assertRaises(ConfigError):
            model_dispersed_rural_logistics_and_tax(scales, inter_site_spacing_km=-10.0)
        with self.assertRaises(ConfigError):
            model_dispersed_rural_logistics_and_tax(scales, winter_psh=6.0, summer_psh=4.0)
        with self.assertRaises(ConfigError):
            build_bunker_mining_bundle(root=REPO_ROOT, scale_filter="BAD")
        with self.assertRaises(ConfigError):
            build_bunker_mining_bundle(root=REPO_ROOT, strata_filter="BAD")

    def test_drawings_studio_html_csp_and_determinism(self) -> None:
        svgs = render_all_bunker_mining_drawings(self.bundle)
        self.assertEqual(tuple(svgs.keys()), BUNKER_MINING_DRAWING_FILES)
        for name, svg in svgs.items():
            self.assertTrue(svg.isascii(), f"{name} is not pure ASCII")
            ET.fromstring(svg)
            self.assertNotIn("NaN", svg)
            self.assertNotIn("Infinity", svg)
            self.assertNotIn("undefined", svg)

        # Filtered drawings (including karst exclusion with None break-even) also render cleanly
        filt_bundle = build_bunker_mining_bundle(
            root=REPO_ROOT, scale_filter="MINI_12M2", strata_filter="STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION"
        )
        filt_svgs = render_all_bunker_mining_drawings(filt_bundle)
        self.assertEqual(len(filt_svgs), 6)
        for svg in filt_svgs.values():
            ET.fromstring(svg)

        # Verify DWG-BM-01..06 have zero text overlaps, zero OOB text, and catalog-synced dimensions
        for name, svg in svgs.items():
            root_el = ET.fromstring(svg)
            sw = float(root_el.attrib["width"])
            sh = float(root_el.attrib["height"])
            boxes: list[tuple[str, float, float, float, float]] = []
            for elem in root_el.iter():
                if elem.tag.split("}")[-1] != "text":
                    continue
                txt = elem.text or ""
                tx = float(elem.attrib.get("x", 0))
                ty = float(elem.attrib.get("y", 0))
                fs = float(elem.attrib.get("font-size", 10))
                anc = elem.attrib.get("text-anchor", "start")
                tw = len(txt) * fs * 0.60
                x0 = tx - tw / 2 if anc == "middle" else (tx - tw if anc == "end" else tx)
                x1 = x0 + tw
                y0 = ty - fs * 0.85
                y1 = ty + fs * 0.25
                self.assertGreaterEqual(x0, 8.0, f"{name} text clips left border: {txt!r}")
                self.assertLessEqual(x1, sw - 8.0, f"{name} text clips right border: {txt!r}")
                self.assertGreaterEqual(y0, 8.0, f"{name} text clips top border: {txt!r}")
                self.assertLessEqual(y1, sh - 8.0, f"{name} text clips bottom border: {txt!r}")
                for prev_txt, px0, py0, px1, py1 in boxes:
                    overlaps = x0 < px1 and px0 < x1 and y0 < py1 and py0 < y1
                    self.assertFalse(overlaps, f"{name} overlapping labels: {prev_txt!r} vs {txt!r}")
                boxes.append((txt, x0, y0, x1, y1))
        self.assertIn("3.65-8.90m CUT", svgs["DWG-BM-02-bunker-sections-and-shoring.svg"])
        self.assertIn("1.65m H", svgs["DWG-BM-03-earthmoving-fleet-orthographics.svg"])
        self.assertIn("1.35m H", svgs["DWG-BM-03-earthmoving-fleet-orthographics.svg"])

        # Committed docs/bunker-mining-studio.html matches deterministic bytes & strict CSP
        html_path = REPO_ROOT / BUNKER_MINING_HTML_REL
        self.assertTrue(html_path.is_file())
        committed = html_path.read_bytes()
        expected = render_bunker_mining_studio_html(self.bundle).encode("ascii")
        self.assertEqual(committed, expected)

        html_text = committed.decode("ascii")
        self.assertIn("@media print", html_text)
        self.assertIn("<noscript>", html_text)
        # All 5 panels must remain un-hidden in static HTML so <noscript> users see all 6 SVGs & tables
        self.assertNotRegex(html_text, r'<section class="panel"[^>]*\bhidden\b')
        # All static table cells must HTML-escape '<' (no raw '<=' inside <td>)
        self.assertNotRegex(html_text, r"<td[^>]*>[^<]*<=[^<]*</td>")
        self.assertNotIn("../", html_text)
        scrubbed = html_text.replace("http://www.w3.org/2000/svg", "")
        self.assertNotRegex(scrubbed, r"https?://|//cdn\.")
        csp_m = re.search(r"script-src 'sha256-([A-Za-z0-9+/=]+)'", html_text)
        self.assertIsNotNone(csp_m)
        scripts = re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", html_text, re.S)
        expected_sha = base64.b64encode(hashlib.sha256(scripts[-1].encode("ascii")).digest()).decode("ascii")
        self.assertEqual(csp_m.group(1), expected_sha)

        # ACMS-V2 studio interactive Rig 0 JS must also use reconciled 144 allowable V3 anchors (FS=2.0)
        acms_v2_html = (REPO_ROOT / "docs/acms-v2-machines.html").read_text(encoding="ascii")
        self.assertIn("Math.ceil(18000.0 / (0.5 * 0.68 * qUlt))", acms_v2_html)

        # Exercise interactive JS controls across all tabs, scales, strata (incl. karst null BE haul), and sliders
        import shutil
        node_exe = shutil.which("node")
        if node_exe is not None:
            harness = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const dataMatch = html.match(/<script id="bm-data" type="application\/json">([\s\S]*?)<\/script>/);
const scriptMatches = [...html.matchAll(/<script(?:\s+[^>]*)?>([\s\S]*?)<\/script>/g)];
const appJs = scriptMatches[scriptMatches.length - 1][1];
const nodesById = {}, allNodes = [];
function makeNode(tag, attrs = {}) {
  const n = {
    tagName: tag.toUpperCase(), attrs: { ...attrs }, children: [], listeners: {}, _text: "",
    hidden: attrs.hidden !== undefined, value: attrs.value || "",
    get textContent() { return this.children.length ? this.children.map(c => c.textContent).join(" ") : this._text; },
    set textContent(v) { this.children = []; this._text = String(v); },
    get firstChild() { return this.children[0] || null; },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); return c; },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "value") this.value = String(v); },
    getAttribute(k) { return this.attrs[k] ?? null; },
    addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
    dispatch(ev) { (this.listeners[ev] || []).forEach(fn => fn({ target: this })); },
  };
  if (attrs.id) nodesById[attrs.id] = n;
  allNodes.push(n);
  return n;
}
for (const m of html.matchAll(/<(button|section|div|select|input|span|p|tbody)\b([^>]*)>/g)) {
  const attrs = {};
  for (const am of m[2].matchAll(/([a-zA-Z0-9_-]+)(?:="([^"]*)")?/g)) attrs[am[1]] = am[2] !== undefined ? am[2] : "";
  if (attrs.id || attrs.role) makeNode(m[1], attrs);
}
for (const sm of html.matchAll(/<select\b[^>]*id="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)) {
  const sel = nodesById[sm[1]];
  sel.options = [...sm[2].matchAll(/<option\b([^>]*)>/g)].map(om => {
    const vm = om[1].match(/value="([^"]*)"/);
    return { value: vm ? vm[1] : "", selected: /\bselected\b/.test(om[1]) };
  });
  const def = sel.options.find(o => o.selected) || sel.options[0];
  sel.value = def ? def.value : "";
}
makeNode("script", { id: "bm-data" })._text = dataMatch[1];
global.document = {
  getElementById: id => nodesById[id] || null,
  querySelectorAll: sel => sel === '[role="tab"]' ? allNodes.filter(n => n.attrs.role === "tab") : [],
  createElement: tag => makeNode(tag),
};
eval(appJs);
const issues = [];
function check(ctx, id) {
  const t = nodesById[id].textContent;
  for (const bad of ["NaN", "undefined", "Infinity", " null ", "null km", "@ null"]) {
    if (t.includes(bad)) issues.push(`${ctx} #${id} has ${bad}`);
  }
}
for (const btn of allNodes.filter(n => n.attrs.role === "tab")) btn.dispatch("click");
for (const o of nodesById["bm-scale-select"].options) {
  nodesById["bm-scale-select"].value = o.value; nodesById["bm-scale-select"].dispatch("change");
  check("t1:" + o.value, "bm-scale-kpis"); check("t1:" + o.value, "bm-habitable-readout");
}
for (const b of ["low", "mid", "high"]) {
  nodesById["bm-price-band"].value = b;
  for (const o of nodesById["bm-tco-scale"].options) {
    nodesById["bm-tco-scale"].value = o.value;
    for (const n of [1, 3, 10]) {
      nodesById["bm-tco-sites"].value = String(n); nodesById["bm-tco-sites"].dispatch("input");
      check(`t3:${b}:${o.value}:${n}`, "bm-tco-readout");
    }
  }
}
for (const s of nodesById["bm-spoil-scale"].options) {
  nodesById["bm-spoil-scale"].value = s.value;
  for (const st of nodesById["bm-spoil-strata"].options) {
    nodesById["bm-spoil-strata"].value = st.value;
    for (const h of [0, 25, 100]) {
      nodesById["bm-spoil-haul"].value = String(h); nodesById["bm-spoil-haul"].dispatch("input");
      check(`t4:${s.value}:${st.value}:${h}`, "bm-spoil-readout");
    }
  }
}
for (const s of nodesById["bm-tax-scale"].options) {
  nodesById["bm-tax-scale"].value = s.value;
  for (const n of [1, 5, 10]) {
    nodesById["bm-disp-sites"].value = String(n);
    for (const km of [25, 100, 500]) {
      nodesById["bm-disp-km"].value = String(km); nodesById["bm-disp-km"].dispatch("input");
      check(`t5:${s.value}:${n}:${km}`, "bm-disp-readout");
    }
  }
}
if (issues.length) { console.error(issues.join("\n")); process.exit(1); }
"""
            res = subprocess.run([node_exe, "-e", harness, str(html_path)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, f"Interactive studio DOM harness failed:\n{res.stderr}")

            # Filtered studio bundles (single scale + single strata) must also execute cleanly without JS TypeErrors
            filt_html_bundle = build_bunker_mining_bundle(
                root=REPO_ROOT, scale_filter="MINI_12M2", strata_filter="STRATA_GRANITE_BASALT"
            )
            filt_html = render_bunker_mining_studio_html(filt_html_bundle)
            with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="ascii", delete=False) as tf:
                tf.write(filt_html)
                filt_html_path = Path(tf.name)
            try:
                res_filt = subprocess.run(
                    [node_exe, "-e", harness, str(filt_html_path)], capture_output=True, text=True, check=False
                )
                self.assertEqual(
                    res_filt.returncode, 0, f"Filtered interactive studio DOM harness failed:\n{res_filt.stderr}"
                )
            finally:
                filt_html_path.unlink(missing_ok=True)

        # Cross-PYTHONHASHSEED determinism
        outputs = []
        for seed in ("0", "42"):
            env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src"), "PYTHONHASHSEED": seed}
            res = subprocess.run(
                [sys.executable, "-B", "-c", "from open_construction_equipment.bunker_mining_studio import build_bunker_mining_bundle, serialize_bunker_mining_json; print(serialize_bunker_mining_json(build_bunker_mining_bundle()), end='')"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=True,
            )
            outputs.append(res.stdout)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], serialize_bunker_mining_json(self.bundle))

    def test_cli_bunker_mining_and_legacy_bunker01_preservation(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src")}
        with tempfile.TemporaryDirectory(prefix="oce-w32-cli-") as td:
            out_dir = Path(td) / "bm"
            res = subprocess.run(
                [
                    sys.executable, "-B", "-m", "open_construction_equipment",
                    "bunker-mining", "--scale", "MANSION_600M2_1L", "--strata", "STRATA_LIMESTONE_BENCH",
                    "--excavation-mode", "shored", "--sites", "4", "--spacing-km", "125",
                    "--output-dir", str(out_dir), "--json",
                ],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            doc = json.loads(res.stdout)
            self.assertEqual(list(doc["bunkerScales"].keys()), ["MANSION_600M2_1L"])
            self.assertEqual(doc["activeFilters"]["excavationMode"], "shored")
            self.assertEqual(doc["activeFilters"]["siteCount"], 4)
            self.assertTrue((out_dir / "result.json").is_file())
            for fname in BUNKER_MINING_DRAWING_FILES:
                self.assertTrue((out_dir / fname).is_file())

            # --check succeeds in source checkout
            chk = subprocess.run(
                [sys.executable, "-B", "-m", "open_construction_equipment", "bunker-mining", "--check", "--json"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(chk.returncode, 0, chk.stderr)

            # Invalid flag combinations fail closed with exit 2
            for bad_args in (
                ["bunker-mining", "--studio", "--check"],
                ["bunker-mining", "--studio", "--output-dir", str(out_dir)],
                ["bunker-mining", "--check", "--scale", "MINI_12M2"],
                ["bunker-mining", "--out", str(Path(td) / "x.html")],
                ["bunker-mining", "--sites", "0"],
            ):
                bad = subprocess.run(
                    [sys.executable, "-B", "-m", "open_construction_equipment", *bad_args],
                    cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(bad.returncode, 2, f"{bad_args} should exit 2, got {bad.returncode}")

            # Verify default legacy oce bunker 5-artifact contract remains intact & non-habitable
            b01_dir = Path(td) / "b01"
            b01 = subprocess.run(
                [sys.executable, "-B", "-m", "open_construction_equipment", "bunker", "--output-dir", str(b01_dir), "--json"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(b01.returncode, 0, b01.stderr)
            b01_doc = json.loads(b01.stdout)
            self.assertEqual(b01_doc["projectId"], "BUNKER-01")
            self.assertEqual(b01_doc["energy"]["modeledOnlyElectricEnergy_kWh"], 246)
            self.assertEqual(len(b01_doc["unresolvedGateIds"]), 15)
            for fname in (
                "result.json", "schedule.svg", "construction-energy.json",
                "component-manifest.json", "construction-resources.json",
            ):
                self.assertTrue((b01_dir / fname).is_file())


if __name__ == "__main__":
    unittest.main()
