# SPDX-License-Identifier: Apache-2.0
import csv
import re
import unittest

from open_construction_equipment.validation import repository_root

ROOT = repository_root()
REGISTER = ROOT / "projects/bunker01/construction/robot-interface-register.csv"
WORK = ROOT / "projects/bunker01/construction/work-breakdown.csv"
GATES = ROOT / "projects/bunker01/construction/quality-gates.csv"
HEADER = [
    "task_id", "work_package", "role_class", "autonomy_class", "evidence_status",
    "human_gate", "notes",
]
ROLE_CLASSES = {"human", "wheeled-concept", "tracked-concept", "humanoid-concept"}
AUTONOMY_CLASSES = {"manual", "teleop-concept", "supervised-sim-concept"}
EVIDENCE_STATUSES = {"concept", "TBD"}
PROHIBITED = (
    "certified", "certification", "measured", "measurement", "released", "release",
)
LOCATION_TERMS = re.compile(
    r"\b(?:gps|latitude|longitude|geohash|address|apn|parcel|coordinates?)\b", re.IGNORECASE,
)
COORDINATE_PAIR = re.compile(r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}")


class RobotInterfaceRegisterTests(unittest.TestCase):
    def setUp(self):
        with REGISTER.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, strict=True)
            self.header = reader.fieldnames
            self.rows = list(reader)
        with WORK.open(newline="", encoding="utf-8") as handle:
            self.work = list(csv.DictReader(handle, strict=True))
        with GATES.open(newline="", encoding="utf-8") as handle:
            self.gates = {row["gateId"]: row for row in csv.DictReader(handle, strict=True)}

    def test_register_header_and_work_package_coverage(self):
        self.assertEqual(self.header, HEADER)
        self.assertEqual(len(self.rows), 22)
        task_ids = [row["task_id"] for row in self.rows]
        self.assertEqual(len(set(task_ids)), len(task_ids))
        self.assertTrue(all(re.fullmatch(r"RI-\d{3}", task_id) for task_id in task_ids))
        packages = [row["work_package"] for row in self.rows]
        self.assertEqual(len(set(packages)), len(packages))
        self.assertEqual(set(packages), {row["id"] for row in self.work})
        self.assertEqual(packages, [f"BW-{index:03d}" for index in range(1, 23)])

    def test_allowed_enums_and_unresolved_human_gates(self):
        work = {row["id"]: row for row in self.work}
        for row in self.rows:
            with self.subTest(task=row["task_id"]):
                self.assertIn(row["role_class"], ROLE_CLASSES)
                self.assertIn(row["autonomy_class"], AUTONOMY_CLASSES)
                self.assertIn(row["evidence_status"], EVIDENCE_STATUSES)
                gates = [gate for gate in row["human_gate"].split(";") if gate]
                for gate in gates:
                    self.assertRegex(gate, r"BG-\d{3}")
                    self.assertIn(gate, self.gates)
                    self.assertEqual(self.gates[gate]["status"], "UNRESOLVED")
                expected = [gate for gate in work[row["work_package"]]["requiredGateIds"].split(";") if gate]
                self.assertEqual(gates, expected)

    def test_no_prohibited_vocabulary_or_location_data(self):
        for row in self.rows:
            text = " ".join(row.values())
            lowered = text.lower()
            for word in PROHIBITED:
                with self.subTest(task=row["task_id"], word=word):
                    self.assertNotIn(word, lowered)
            with self.subTest(task=row["task_id"], check="location"):
                self.assertIsNone(LOCATION_TERMS.search(text))
                self.assertIsNone(COORDINATE_PAIR.search(text))

    def test_humanoid_rows_are_digital_concepts_without_capability_claims(self):
        humanoid = [row for row in self.rows if row["role_class"] == "humanoid-concept"]
        self.assertGreaterEqual(len(humanoid), 3)
        for row in humanoid:
            with self.subTest(task=row["task_id"]):
                self.assertIn(row["autonomy_class"], {"teleop-concept", "supervised-sim-concept"})
                note = row["notes"].lower()
                self.assertIn("digital humanoid concept only", note)
                self.assertIn("no capability, fabrication, safety or autonomy claim", note)


if __name__ == "__main__":
    unittest.main()
