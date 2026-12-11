# SPDX-License-Identifier: Apache-2.0
import csv
import datetime
import hashlib
from collections import Counter
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from open_construction_equipment.validation import repository_root

ROOT = repository_root()
ACMS = ROOT / "projects/acms01"
V1 = ACMS / "system/architecture-v1.md"
REGISTER = ACMS / "system/interface-register.csv"
RESOLUTION = ACMS / "system/review-resolution.md"
P0_PLAN = ACMS / "system/p0-demonstration-plan.md"
FINAL = ACMS / "goal-checks/FINAL.md"
MATRIX = ACMS / "system/reference-compliance-matrix.md"
WAVE = ACMS / "WAVE-1-SUMMARY.md"
PROJECT_README = ACMS / "README.md"

MEDIA = {
    "acceptance-record", "access", "as-built", "bulk-powder", "bulk-solids",
    "cassette-pod", "charge-spares", "container", "delegated-design",
    "electrical", "energy", "evidence", "fire-final", "firmware",
    "fluid-power-data", "frame-epoch", "geotechnical", "grid-transformer",
    "hold-down", "isolation", "key-material", "kit", "mechanical",
    "metrology", "metrology-record", "network", "permit-hold", "potable-sewer",
    "presence", "print-mix", "privacy-notice", "records", "returned-part",
    "sealed-waste", "security-event", "service-covenant", "spares",
    "stormwater", "structural-load", "task-state", "test", "uplift-water",
    "water-air", "zone-release",
}


def markdown_files():
    return sorted(ACMS.rglob("*.md"))


class AcmsDocumentTests(unittest.TestCase):
    def test_markdown_spdx(self):
        header = "<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->"
        for path in markdown_files():
            with self.subTest(path=str(path)):
                self.assertEqual(path.read_text().splitlines()[0], header)

    def test_brief_pin(self):
        digest = hashlib.sha256((ACMS / "BRIEF.md").read_bytes()).hexdigest()
        pinned = (ACMS / "BRIEF.sha256").read_text()
        self.assertEqual(pinned, digest + "\n")

    def test_required_artifacts(self):
        required = [
            ACMS / "BRIEF.md",
            V1,
            REGISTER,
            ACMS / "system/cost-ledger.csv",
            ACMS / "system/kpi-protocol.md",
            ACMS / "system/p0-demonstration-plan.md",
            ACMS / "system/p0-budget.csv",
            ACMS / "goal-checks/FINAL.md",
            ACMS / "reviews/R4-post-v1-readiness-review.md",
        ]
        for path in required:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file())

    def test_register_shape(self):
        header = (
            "interface_id,from_actor,to_actor,medium,direction,key_parameter,"
            "authority,owner,verification,safety_security,status,gate"
        ).split(",")
        with REGISTER.open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], header)
        data = rows[1:]
        self.assertEqual(len(data), 49)
        ids = [row[0] for row in data]
        self.assertEqual(len(ids), len(set(ids)))
        gate_map = {
            "ACMS-IF-007": "ACMS-G2", "ACMS-IF-008b": "ACMS-G2", "ACMS-IF-011": "ACMS-G2",
            "ACMS-IF-015": "ACMS-G2", "ACMS-IF-021": "ACMS-G0/ACMS-G6", "ACMS-IF-022": "ACMS-G3",
            "ACMS-IF-023": "ACMS-G4C", "ACMS-IF-025": "ACMS-G4C", "ACMS-IF-032": "ACMS-G3",
            "ACMS-IF-033": "ACMS-G3", "ACMS-IF-035": "ACMS-G3", "ACMS-IF-036": "ACMS-G2",
            "ACMS-IF-037": "ACMS-G5A", "ACMS-IF-041": "ACMS-G4B", "ACMS-IF-042": "ACMS-G7",
            "ACMS-IF-043": "ACMS-G4B", "ACMS-IF-044": "ACMS-G5A", "ACMS-IF-045": "ACMS-G4B",
            "ACMS-IF-027": "ACMS-G7",
            "ACMS-IF-046": "ACMS-G5A",
        }
        for row in data:
            with self.subTest(interface=row[0]):
                self.assertEqual(len(row), 12)
                self.assertTrue(all(field for field in row))
                self.assertRegex(row[0], r"^ACMS-IF-\d{3}[a-z]?$")
                self.assertNotEqual(row[1], row[2])
                self.assertIn(row[3], MEDIA)
                self.assertIn(row[4], {"one-way", "bidirectional"})
                status = row[10]
                if status.startswith("TBD-"):
                    datetime.date.fromisoformat(status[4:])
                else:
                    self.assertIn(status, {"target", "assumption", "gate"})
                self.assertIn(row[9], {"none", "safety", "security", "both"})
                if status == "gate":
                    self.assertEqual(row[11], gate_map[row[0]])
                else:
                    self.assertEqual(row[11], "-")
        self.assertEqual(set(gate_map), {row[0] for row in data if row[10] == "gate"})
        safety_ids = {f"ACMS-IF-{number:03d}" for number in range(36, 47)}
        for row in data:
            if row[0] in safety_ids:
                with self.subTest(interface=row[0]):
                    self.assertIn(row[9], {"safety", "security", "both"})
        by_id = {row[0]: row for row in data}
        for number in ("036", "037", "041", "043", "044", "045", "046"):
            with self.subTest(interface=number):
                self.assertEqual(by_id[f"ACMS-IF-{number}"][10], "gate")
        self.assertEqual(by_id["ACMS-IF-036"][5], "PLr-d-100ms-0.15m")
        self.assertEqual(by_id["ACMS-IF-036"][7], "safety-engineer")
        self.assertEqual(by_id["ACMS-IF-036"][8], "stop-distance-test")
        self.assertEqual(by_id["ACMS-IF-037"][5], "PLr-c-barrier-100ms")
        self.assertEqual(by_id["ACMS-IF-037"][8], "occupied-trial")
        self.assertEqual(by_id["ACMS-IF-040"][2], "owner-archive")
        self.assertEqual(by_id["ACMS-IF-040"][5], "10y-asbuilt-life")
        self.assertEqual(by_id["ACMS-IF-040"][7], "data-custodian")
        self.assertEqual(by_id["ACMS-IF-040"][8], "retention-audit")
        self.assertEqual(by_id["ACMS-IF-041"][4], "bidirectional")
        self.assertEqual(by_id["ACMS-IF-041"][5], "consent-withdraw-dsar-30d")
        self.assertEqual(by_id["ACMS-IF-041"][7], "privacy-lead")
        self.assertEqual(by_id["ACMS-IF-041"][8], "privacy-audit")
        self.assertEqual(by_id["ACMS-IF-033"][5], "anchor-1.2m-or-2.2m-v3")
        self.assertEqual(by_id["ACMS-IF-034"][5], "anchor-1.2m-or-2.2m-v3")
        self.assertEqual(by_id["ACMS-IF-042"][5], "0.6m2-per-100m2-min20")
        self.assertEqual(by_id["ACMS-IF-043"][8], "prove-dead-record")
        self.assertEqual(by_id["ACMS-IF-044"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-044"][8], "tabletop-drill")
        self.assertEqual(by_id["ACMS-IF-045"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-045"][8], "key-ceremony")
        self.assertEqual(by_id["ACMS-IF-046"][1], "owner-archive")
        self.assertEqual(by_id["ACMS-IF-046"][2], "resident")
        self.assertEqual(by_id["ACMS-IF-046"][5], "export-delete-30d")
        self.assertEqual(by_id["ACMS-IF-046"][6], "data-policy")
        self.assertEqual(by_id["ACMS-IF-046"][7], "data-custodian")
        self.assertEqual(by_id["ACMS-IF-046"][8], "deletion-audit")
        self.assertEqual(by_id["ACMS-IF-046"][9], "security")
        self.assertEqual(by_id["ACMS-IF-046"][11], "ACMS-G5A")

    def test_cost_ledger(self):
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            rows = {(row["column"], row["line"]): row for row in csv.DictReader(handle)}
        owner = "owner"
        summed = [
            "phase",
            "interest",
            "operating_base",
            "refits",
            "fleet_capital_service",
            "major_repairs",
        ]
        self.assertEqual(sum(int(rows[(owner, line)]["amount_30y_usd"]) for line in summed), 1_155_843)
        self.assertEqual(sum(int(rows[(owner, line)]["amount_60y_usd"]) for line in summed), 1_802_933)
        total = rows[(owner, "total")]
        conventional = rows[(owner, "conventional")]
        self.assertEqual(int(conventional["amount_60y_usd"]), 394_354 + 456_213 + 2 * 457_140)
        floor = int(rows[(owner, "floor")]["amount_30y_usd"])
        percent = rows[(owner, "percent_of_conventional")]
        multiple = rows[(owner, "multiple_over_floor")]
        gap = rows[(owner, "gap_to_floor")]
        for horizon, suffix in (("30y", "amount_30y_usd"), ("60y", "amount_60y_usd")):
            with self.subTest(horizon=horizon):
                value = int(total[suffix])
                conv = int(conventional[suffix])
                self.assertAlmostEqual(float(percent[suffix]), value / conv * 100, places=1)
                self.assertAlmostEqual(float(multiple[suffix]), value / floor, places=2)
                self.assertEqual(int(gap[suffix]), value - floor)
        hard = int(rows[(owner, "hard_memo")]["amount_30y_usd"])
        conventional_hard = int(rows[(owner, "conventional_hard_memo")]["amount_30y_usd"])
        self.assertEqual(hard, 189_557)
        self.assertEqual(conventional_hard, 270_000)
        self.assertAlmostEqual(hard / floor, 3.16, places=2)
        self.assertAlmostEqual(
            float(rows[(owner, "hard_multiple_over_floor_memo")]["amount_30y_usd"]), 3.16, places=2
        )
        hard_percent = rows[(owner, "hard_percent_of_conventional_hard_memo")]
        self.assertAlmostEqual(float(hard_percent["amount_30y_usd"]), hard / conventional_hard * 100, places=2)
        self.assertAlmostEqual(float(hard_percent["amount_60y_usd"]), hard / conventional_hard * 100, places=2)
        premium = int(rows[(owner, "premium_floor")]["amount_30y_usd"])
        self.assertEqual(premium, 66_349)
        self.assertAlmostEqual(
            float(rows[(owner, "hard_multiple_over_premium_floor_memo")]["amount_30y_usd"]),
            hard / premium,
            places=2,
        )
        self.assertAlmostEqual(
            float(rows[(owner, "phase_multiple_over_premium_floor_memo")]["amount_30y_usd"]),
            240_783 / premium,
            places=2,
        )
        self.assertAlmostEqual(240_783 / premium, 3.63, places=2)
        self.assertAlmostEqual(hard / premium, 2.86, places=2)

        utility = "utility"
        utility_summed = [
            "phase",
            "interest",
            "operating_base",
            "refits",
            "fleet_capital_service",
            "major_repairs",
        ]
        utility_total = rows[(utility, "total")]
        utility_conventional = rows[(utility, "conventional")]
        utility_floor = int(rows[(utility, "floor")]["amount_30y_usd"])
        utility_percent = rows[(utility, "percent_of_conventional")]
        utility_multiple = rows[(utility, "multiple_over_floor")]
        utility_gap = rows[(utility, "gap_to_floor")]
        for horizon, suffix in (("30y", "amount_30y_usd"), ("60y", "amount_60y_usd")):
            with self.subTest(horizon=horizon):
                utility_value = sum(int(rows[(utility, line)][suffix]) for line in utility_summed)
                self.assertEqual(utility_value, int(utility_total[suffix]))
                utility_conv = int(utility_conventional[suffix])
                self.assertAlmostEqual(float(utility_percent[suffix]), utility_value / utility_conv * 100, places=1)
                self.assertAlmostEqual(float(utility_multiple[suffix]), utility_value / utility_floor, places=2)
                self.assertEqual(int(utility_gap[suffix]), utility_value - utility_floor)
        self.assertEqual(int(utility_total["amount_30y_usd"]), 1_033_931)
        self.assertEqual(int(utility_total["amount_60y_usd"]), 1_621_171)
        self.assertAlmostEqual(float(utility_percent["amount_30y_usd"]), 79.1, places=1)
        self.assertAlmostEqual(float(utility_percent["amount_60y_usd"]), 91.9, places=1)
        self.assertEqual(utility_percent["amount_30y_usd"], "79.06")
        self.assertEqual(utility_percent["amount_60y_usd"], "91.86")
        self.assertEqual(int(utility_gap["amount_30y_usd"]), 974_026)
        self.assertEqual(int(utility_gap["amount_60y_usd"]), 1_561_266)

    def test_p0_budget(self):
        with (ACMS / "system/p0-budget.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        p1 = [row for row in rows if row["phase"] == "p-1"]
        self.assertEqual(sum(int(row["low_usd"]) for row in p1), 868_000)
        self.assertEqual(sum(int(row["high_usd"]) for row in p1), 1_389_000)
        direct_rows = [row for row in rows if row["phase"] == "p0" and row["basis"].startswith("p0-plan-")]
        direct = next(row for row in rows if row["line"] == "P0 direct")
        direct_low = sum(int(row["low_usd"]) for row in direct_rows)
        direct_high = sum(int(row["high_usd"]) for row in direct_rows)
        self.assertEqual((direct_low, direct_high), (1_590_000, 2_500_000))
        self.assertEqual((int(direct["low_usd"]), int(direct["high_usd"])), (direct_low, direct_high))
        contingency = next(row for row in rows if row["line"] == "Contingency 15 percent")
        cont_low = direct_low * 15 // 100
        cont_high = direct_high * 15 // 100
        self.assertEqual((int(contingency["low_usd"]), int(contingency["high_usd"])), (cont_low, cont_high))
        total = next(row for row in rows if row["line"] == "Total")
        total_low = direct_low + cont_low
        total_high = direct_high + cont_high
        self.assertEqual((int(total["low_usd"]), int(total["high_usd"])), (total_low, total_high))
        self.assertEqual((total_low, total_high), (1_828_500, 2_875_000))
        combined = next(row for row in rows if row["line"] == "P-1 plus P0")
        self.assertEqual(
            (int(combined["low_usd"]), int(combined["high_usd"])),
            (868_000 + total_low, 1_389_000 + total_high),
        )
        self.assertEqual((int(combined["low_usd"]), int(combined["high_usd"])), (2_696_500, 4_264_000))

    def test_matrix_counts(self):
        text = MATRIX.read_text()
        statuses = re.findall(r"^\|[^|\n]*\|[^|\n]*\| (MET|PARTLY|NOT MET) \|", text, re.M)
        self.assertEqual(len(statuses), 28)
        counts = Counter(statuses)
        self.assertEqual(counts["MET"], 2)
        self.assertEqual(counts["PARTLY"], 18)
        self.assertEqual(counts["NOT MET"], 8)
        summary = re.search(
            r"\*\*Summary:\*\* (\d+) MET, (\d+) PARTLY, (\d+) NOT MET of (\d+) rows", text
        )
        self.assertIsNotNone(summary)
        self.assertEqual([int(value) for value in summary.groups()],
                         [counts["MET"], counts["PARTLY"], counts["NOT MET"], len(statuses)])

    def test_gate_namespace(self):
        files = [V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README]
        text = V1.read_text()
        self.assertIn("ACMS-G0", text)
        self.assertIn("ACMS-G7", text)
        marker = [line for line in text.splitlines() if "repository G0-G7" in line]
        self.assertEqual(len(marker), 1)
        bare = re.compile(r"(?<![A-Za-z0-9-])G[0-7][A-Z]?(?![A-Za-z0-9])")
        for path in files:
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if "repository G0-G7" in line:
                    continue
                with self.subTest(path=str(path), line=number):
                    self.assertIsNone(bare.search(line))
        for path in files:
            with self.subTest(path=str(path)):
                self.assertIsNone(re.search(r"ACMS-I\d", path.read_text()))

    def test_no_stale_economics(self):
        files = [V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README]
        for path in files:
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn("88.4", text)
                self.assertIn("19.3", text)
                for stale in ("68.1%", "14.9x", "24.3x", "1.20 m pinch", "300 mm total", "150 m2 net", "891,177"):
                    self.assertNotIn(stale, text)
        for path in files:
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn("102.2", text)
                self.assertIn("91.9", text)

    def test_review_counts(self):
        text = RESOLUTION.read_text()
        disposition = text.split("## Counts reconciliation")[0]
        rows = re.findall(
            r"^\| (R[123]-\d{2}) \| (FIXED|ACCEPTED WITH GATE|PARTIAL) \|", disposition, re.M
        )
        self.assertEqual(len(rows), 45)
        pairs = [
            ("R1-11", "R2-05"),
            ("R2-03", "R3-04"),
            ("R1-07", "R3-02"),
            ("R2-06", "R3-10"),
            ("R2-10", "R3-01"),
        ]
        partner = {}
        for left, right in pairs:
            partner[left] = right
            partner[right] = left
        seen = set()
        counts = Counter()
        for finding, state in rows:
            if finding in seen:
                continue
            group = {finding, partner.get(finding, finding)}
            seen |= group
            states = {value for key, value in rows if key in group}
            if "PARTIAL" in states:
                counts["PARTIAL"] += 1
            elif "ACCEPTED WITH GATE" in states:
                counts["ACCEPTED WITH GATE"] += 1
            else:
                counts["FIXED"] += 1
        self.assertEqual(counts["FIXED"], 34)
        self.assertEqual(counts["ACCEPTED WITH GATE"], 6)
        self.assertEqual(counts["PARTIAL"], 0)
        self.assertEqual(sum(counts.values()), 40)
        r4 = re.findall(r"^\| (R4-\d{2}) \| (FIXED|ACCEPTED WITH GATE|PARTIAL) \|", text, re.M)
        self.assertEqual(len(r4), 22)
        self.assertEqual(Counter(state for _, state in r4)["FIXED"], 22)
        self.assertEqual(counts["FIXED"] + 22, 56)
        self.assertEqual(counts["ACCEPTED WITH GATE"], 6)
        self.assertEqual(counts["FIXED"] + 22 + 6 + counts["PARTIAL"], 62)
        self.assertIn("56 FIXED", text)
        self.assertIn("6 ACCEPTED WITH GATE", text)
        self.assertIn("0 PARTIAL", text)

    def test_claims_renumbered(self):
        text = P0_PLAN.read_text()
        rows = re.findall(r"^\| (C\d+) \|", text, re.M)
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows, [f"C{number}" for number in range(1, 15)])
        self.assertIn("Claims C1-C12 are P-1. C13-C14 are P0", text)
        self.assertIn("C1-C14", text)

    def test_links(self):
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
        for path in markdown_files():
            for number, line in enumerate(path.read_text().splitlines(), 1):
                for target in link.findall(line):
                    if target.startswith(("http", "https", "mailto", "#", "/")):
                        continue
                    relative = target.split("#")[0]
                    if not relative:
                        continue
                    with self.subTest(path=str(path), line=number):
                        self.assertTrue((path.parent / relative).exists(), target)

    def test_root_integration(self):
        self.assertIn("projects/acms01/", (ROOT / "README.md").read_text())
        self.assertIn("projects/acms01/", (ROOT / "AGENTS.md").read_text())
        self.assertIn("projects/acms01/system", (ROOT / "pyproject.toml").read_text())

    def test_v0_room_programme_sum(self):
        text = V1.read_text()
        start = text.index("**V0 room programme.**")
        end = text.index("**V2 room programme.**")
        programme = text[start:end]
        self.assertIn("total 107 net", programme)
        rooms = programme.split("m2 net:", 1)[1].split(";", 1)[0]
        total = 0
        for item in rooms.split(","):
            numbers = [int(value) for value in re.findall(r"\d+", item)]
            if "bed" in item:
                numbers = numbers[1:]
            total += sum(numbers)
        self.assertEqual(total, 107)

    def test_hatch_and_anchors(self):
        plan = P0_PLAN.read_text()
        architecture = V1.read_text()
        self.assertIn("1.3 x 2.5 m hatch", plan)
        self.assertIn("plank enters edge-on at <=30 degrees", plan)
        self.assertIn("hatch clear 1.3 x 2.5 m", plan)
        self.assertIn("1.3 x 2.5 m hatch", architecture)
        self.assertIn("one 350 mm projection on one side, 1.35 m clear", plan)
        self.assertIn("one-sided at pinch nodes", architecture)
        self.assertIn("2.15 m", architecture)
        self.assertIn("120 anchors at 2.2 m centres", architecture)
        self.assertIn("each 150 kN design", architecture)
        self.assertIn("18,000 kN, 1.5x the uplift", architecture)
        self.assertIn("9,600 kN, separate", architecture)
        self.assertNotIn("1.2 x 2.2 m", plan)
        self.assertNotIn("1.2 x 2.2 m", architecture)

    def test_expanded_gates(self):
        architecture = V1.read_text()
        plan = P0_PLAN.read_text()
        self.assertIn(
            "| ACMS-G4C | Completion and handover | C1 clean, CAX-signed DD05 acceptance package, fire final, CO, handover pack, twin match, dock/sensor record, brake/egress, owner acceptance | Building official, owner, CAX, licensed contractor |",
            architecture,
        )
        self.assertIn(
            "| ACMS-G5A | Occupancy release | PLr c validation, safety-case revision signed, ODD signed, privacy recheck, incident tabletop, export/deletion audit, resident acceptance | Owner, safety engineer, privacy lead, resident representative, building official, fire marshal, EOR, security lead |",
            architecture,
        )
        self.assertIn("ACMS-G4C to G5, and ACMS-G5A to G6/G7", architecture)
        self.assertIn("| C13 |", plan)
        self.assertIn("| C14 |", plan)
        self.assertRegex(plan, r"\| C13 \|[^\n]*\| ACMS-G4C \|")
        self.assertRegex(plan, r"\| C14 \|[^\n]*\| ACMS-G5A \|")
        self.assertIn("ACMS-G5A at the S8 exit", plan)
        self.assertIn("Houses remain unoccupied until ACMS-G5A", plan)
        self.assertIn("P0 handover, ACMS-G4C", MATRIX.read_text())

    def test_suspended_states_and_waiver(self):
        plan = P0_PLAN.read_text()
        architecture = V1.read_text()
        self.assertIn("50 fault-free cycles", plan)
        self.assertIn("20 joints deliberately driven past 12 mm", plan)
        self.assertIn("pH within 6.5-8.5", plan)
        self.assertIn("party-wall sample dispatched", plan)
        self.assertIn("Q12-Q20 furnace, acoustics and durability lab evidence", architecture)
        for text in (plan, architecture):
            self.assertIn("signed by the owner, engineer and independent reviewer", text)
            self.assertIn("expires at P1", text)
        self.assertIn("signed ODD before V0-U starts", plan)
        self.assertIn("safety-case v0 issued", architecture)
        self.assertIn("safety-case revision signed", architecture)
        self.assertIn("PLr c is validated at ACMS-G5A before occupancy", plan)
        self.assertIn("AIC target 10 kA V0-V3, 25 kA V4", architecture)
        self.assertIn("AIC target (10 kA V0-V3, 25 kA V4)", plan)
        self.assertIn("| V4 | 90 | 60 | 66 | 40 | 480 | 300 | 20 | 756 | 1,600 kVA |", architecture)

    def test_g0f_in_next_actions(self):
        self.assertIn("Sign ACMS-G0 and ACMS-G0F before P-1", FINAL.read_text())
        self.assertIn("Sign ACMS-G0 and ACMS-G0F", WAVE.read_text())
        self.assertIn("ACMS-G0 and ACMS-G0F signatures precede P-1", V1.read_text())
        self.assertIn("ACMS-G0 and ACMS-G0F are unsigned", WAVE.read_text())

    def test_interface_references(self):
        with REGISTER.open(newline="") as handle:
            register_ids = {row[0] for row in csv.reader(handle)}
        for interface in re.findall(r"ACMS-IF-\d{3}[a-z]?", V1.read_text()):
            with self.subTest(interface=interface):
                self.assertIn(interface, register_ids)


if __name__ == "__main__":
    unittest.main()
