# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 formal FTA, MpgInterlockSupervisor model check & traceability (AN-MPG-008A)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_safety_case import (
    MPG_SAFETY_CASE_DRAWING_FILE,
    BasicEvent,
    FaultGate,
    calculate_mpg_safety_case,
    compute_minimal_cut_sets,
    export_mpg_safety_case,
    mpg_safety_case_result_json,
    render_mpg_safety_case_drawing,
    run_interlock_model_check,
    verify_mcs_truth_table,
)
from open_construction_equipment.mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    InterlockDecision,
    InterlockReason,
    MpgInterlockSupervisor,
    MpgSupervisorState,
    load_mpg_sim_input,
)

ROOT = Path(__file__).resolve().parents[1]
EXPLORER_SVG_WHITELIST = frozenset({
    "svg", "rect", "line", "polyline", "polygon", "circle", "text",
})


class _BrokenAutoRestartSupervisor(MpgInterlockSupervisor):
    """Deliberately flawed subclass that auto-restarts once faults clear, proving the model checker catches bugs."""

    def evaluate_move(self, **kwargs):
        dec = super().evaluate_move(**kwargs)
        if not dec.permitted and self.state is MpgSupervisorState.FAULT_LATCHED and not any(
            kwargs.get(k, False)
            for k in (
                "estop_active",
                "light_curtain_breached",
                "latch_fault",
                "hydraulic_pressure_drop",
                "limit_switch_fault",
                "slack_chain_fault",
            )
        ):
            self.state = MpgSupervisorState.ARMED
            return InterlockDecision(MpgSupervisorState.ARMED, True, (InterlockReason.OK.value,))
        return dec


class MpgSafetyCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = calculate_mpg_safety_case(ROOT)

    def test_boolean_mocus_engine_idempotency_and_subsumption(self) -> None:
        a = BasicEvent("BE_A", "A", "mechanical", ("HZ-MPG-001",), ("SR-MPG-001",))
        b = BasicEvent("BE_B", "B", "hydraulic", ("HZ-MPG-001",), ("SR-MPG-001",))
        c = BasicEvent("BE_C", "C", "electrical", ("HZ-MPG-001",), ("SR-MPG-001",))
        d = BasicEvent("BE_D", "D", "software", ("HZ-MPG-001",), ("SR-MPG-001",))
        # (A OR B) AND (A OR C) OR (A AND D) => minimal cut sets MUST simplify to {A}, {B, C}
        tree = FaultGate(
            "G_TOP",
            "OR",
            "Top",
            (
                FaultGate("G1", "AND", "Left", (FaultGate("G1A", "OR", "A|B", (a, b)), FaultGate("G1B", "OR", "A|C", (a, c)))),
                FaultGate("G2", "AND", "Subsumed A&D", (a, d)),
            ),
        )
        mcs = compute_minimal_cut_sets(tree)
        self.assertEqual(mcs, (frozenset({"BE_A"}), frozenset({"BE_B", "BE_C"})))
        tt = verify_mcs_truth_table(tree, mcs)
        self.assertTrue(tt["truthTableExactMatch"])
        self.assertEqual(tt["truthTableCombinationsChecked"], 16)
        self.assertEqual(tt["truthTableMismatches"], 0)

    def test_all_four_top_events_exact_truth_table_and_expected_orders(self) -> None:
        fta = self.result["faultTreeAnalysis"]
        fs = fta["summary"]
        self.assertEqual(fs["topEventsEvaluated"], 4)
        self.assertEqual(fs["totalMinimalCutSets"], 24)
        self.assertEqual(fs["totalTruthTableCombinationsVerified"], 1136)
        self.assertTrue(fs["allTopEventsTruthTableVerified"])
        self.assertEqual(fs["hardwareInterlockTopEventsMinCutSetOrder"], 2)
        self.assertTrue(fs["zeroSinglePointsInInterlockedTopEventsTe1ToTe3"])
        self.assertEqual(fs["structuralSinglePointOrder1CutSetsSurfacedInTe4"], 3)

        te = fta["topEvents"]
        self.assertEqual(te["TE-1"]["minimumCutSetOrder"], 2)
        self.assertEqual(te["TE-1"]["cutSetCountsByOrder"], {"order1": 0, "order2": 4, "order3": 9, "order4Plus": 0})
        self.assertEqual(te["TE-2"]["minimumCutSetOrder"], 2)
        self.assertEqual(te["TE-2"]["cutSetCountsByOrder"], {"order1": 0, "order2": 1, "order3": 2, "order4Plus": 0})
        self.assertEqual(te["TE-3"]["minimumCutSetOrder"], 2)
        self.assertEqual(te["TE-3"]["cutSetCountsByOrder"], {"order1": 0, "order2": 4, "order3": 0, "order4Plus": 0})
        self.assertEqual(te["TE-4"]["minimumCutSetOrder"], 1)
        self.assertEqual(
            te["TE-4"]["order1SinglePointEvents"],
            [
                "BE_ANCHOR_OR_SLAB_PUNCHING_FAILURE",
                "BE_CRITICAL_WELD_OR_STEEL_GRADE_DEFECT",
                "BE_OMITTED_DIAGONAL_BRACING",
            ],
        )

    def test_interlock_model_checker_verifies_all_seven_invariants_and_catches_faulty_gate(self) -> None:
        mc = self.result["interlockStateMachineModelCheck"]
        self.assertEqual(mc["faultMaskCombinationsExplored"], 64)
        self.assertGreater(mc["totalTransitionsChecked"], 2000)
        self.assertEqual(mc["invariantsEvaluated"], 7)
        self.assertEqual(mc["invariantsPassed"], 7)
        self.assertEqual(mc["counterexamplesFound"], 0)
        self.assertTrue(mc["allInvariantsVerified"])

        # Negative test: deliberately flawed auto-restart supervisor MUST be caught on INV-02
        cfg = load_mpg_sim_input(ROOT / MPG_SIM_DINING_RUSH_REL).config
        broken_mc = run_interlock_model_check(cfg, supervisor_cls=_BrokenAutoRestartSupervisor)
        self.assertFalse(broken_mc["allInvariantsVerified"])
        self.assertGreater(broken_mc["counterexamplesFound"], 0)
        inv2 = next(i for i in broken_mc["invariants"] if i["invariantId"] == "INV-02")
        self.assertFalse(inv2["passed"])
        self.assertGreater(inv2["counterexamplesCount"], 0)

    def test_cross_register_traceability_closure_and_fail_closed_missing_source(self) -> None:
        tr = self.result["crossRegisterTraceability"]
        cov = tr["coverageSummary"]
        blk = tr["openPhysicalReleaseBlockers"]
        self.assertTrue(cov["zeroBrokenCrossReferences"])
        self.assertEqual(cov["brokenCrossReferencesCount"], 0)
        self.assertEqual(cov["hazardsTotal"], 12)
        self.assertEqual(cov["hazardsLinkedToRequirements"], 12)
        self.assertEqual(cov["hazardsCoveredByAnalyses"], 12)
        self.assertEqual(cov["hazardsTransitivelyLinkedToQcGates"], 12)
        self.assertEqual(cov["hazardsCoveredByOperationalDfmea"], 11)
        self.assertEqual(cov["hazardsManufacturingPfmeaGovernedOnly"], ["HZ-MPG-011"])
        self.assertEqual(cov["safetyRequirementsTotal"], 14)
        self.assertEqual(cov["safetyRequirementsLinkedToQcGates"], 14)
        self.assertEqual(cov["safetyRequirementsLinkedToServiceIntervals"], 14)
        self.assertEqual(cov["interfacesTotal"], 9)
        self.assertEqual(cov["interfacesCoveredByAnalyses"], 9)
        self.assertEqual(cov["loadCasesTotal"], 8)
        self.assertEqual(cov["loadCasesCoveredByAnalyses"], 8)
        self.assertEqual(cov["bomItemsTotal"], 16)
        self.assertEqual(cov["bomItemsLinkedToQcGates"], 16)
        self.assertEqual(cov["designInputsTbdIds"], ["DI-MPG-CHN-001", "DI-MPG-HYD-002", "DI-MPG-STR-001"])
        self.assertTrue(blk["allPhysicalGatesRemainOpen"])
        self.assertEqual(blk["openUnassessedHazardsCount"], 12)
        self.assertEqual(blk["unreleasedQcGatesCount"], 20)
        self.assertEqual(blk["physicalEvidenceRecordsCount"], 0)
        by_hz = {row["hazardId"]: row for row in tr["hazardTraceabilityMatrix"]}
        self.assertIn("AN-MPG-009A", by_hz["HZ-MPG-004"]["linkedAnalyses"])
        self.assertIn("AN-MPG-010A", by_hz["HZ-MPG-010"]["linkedAnalyses"])
        self.assertIn("AN-MPG-010A", by_hz["HZ-MPG-006"]["linkedAnalyses"])
        self.assertIn("AN-MPG-011A", by_hz["HZ-MPG-004"]["linkedAnalyses"])
        self.assertIn("AN-MPG-011A", by_hz["HZ-MPG-001"]["linkedAnalyses"])

        # Fail closed when source registers are absent (simulating wheel environment)
        with tempfile.TemporaryDirectory() as empty_dir:
            with self.assertRaises(ConfigError):
                calculate_mpg_safety_case(Path(empty_dir))

    def test_drawing_svg_pure_ascii_valid_xml_and_explorer_whitelist(self) -> None:
        svg_standalone = render_mpg_safety_case_drawing(self.result, standalone=True)
        svg_inline = render_mpg_safety_case_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_inline.isascii())
        self.assertIn("CONCEPT ONLY - SIMULATED_UNREVIEWED", svg_standalone)
        self.assertFalse(svg_inline.lstrip().startswith("<?xml"))
        root = ET.fromstring(svg_standalone)
        tags = {elem.tag.split("}", 1)[-1] for elem in root.iter()}
        self.assertTrue(tags.issubset(EXPLORER_SVG_WHITELIST), f"non-whitelisted SVG tags: {tags - EXPLORER_SVG_WHITELIST}")
        parsed_elems = _parse_mpg_svg_elements(svg_inline)
        self.assertGreater(len(parsed_elems), 40)

    def test_export_atomic_and_rejects_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            out_a = tmp / "run-a"
            out_b = tmp / "run-b"
            res_a, jp_a, sp_a = export_mpg_safety_case(ROOT, out_a)
            res_b, jp_b, sp_b = export_mpg_safety_case(ROOT, out_b)
            self.assertEqual(jp_a.read_bytes(), jp_b.read_bytes())
            self.assertEqual(sp_a.read_bytes(), sp_b.read_bytes())
            self.assertEqual(jp_a.read_text(encoding="ascii"), mpg_safety_case_result_json(res_a))
            self.assertEqual(sp_a.name, MPG_SAFETY_CASE_DRAWING_FILE)
            self.assertEqual(res_a["status"], "SIMULATED_UNREVIEWED")
            self.assertEqual(res_a["functionalSafetyCertificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
            self.assertIs(res_a["safetyCaseReleaseAuthorized"], False)
            self.assertEqual(res_a, res_b)

            # Reject symlinked output directory
            real_dir = tmp / "real"
            real_dir.mkdir()
            sym_dir = tmp / "sym-out"
            sym_dir.symlink_to(real_dir, target_is_directory=True)
            with self.assertRaises(OSError):
                export_mpg_safety_case(ROOT, sym_dir)

            # Reject symlinked target file
            sym_file_dir = tmp / "sym-file-dir"
            sym_file_dir.mkdir()
            dummy = tmp / "dummy.json"
            dummy.write_text("{}", encoding="ascii")
            (sym_file_dir / "result.json").symlink_to(dummy)
            with self.assertRaises(OSError):
                export_mpg_safety_case(ROOT, sym_file_dir)

    def test_optional_jsonschema_validates_result(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema package is not installed")
        schema = json.loads((ROOT / "schemas/mpg-safety-case-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(instance=self.result, schema=schema)


if __name__ == "__main__":
    unittest.main()
