# SPDX-License-Identifier: Apache-2.0
"""Semantic pins for the concept-only ACMS-01 corpus.

These tests are documentation and data-contract checks, not engineering
validation. They pin the things that must not drift silently: the verbatim
BRIEF digest, the current architecture's values and gate semantics, single
ownership of maps and ledgers, historical banners, packaged-link closure and
the disposition record.

Update procedure: change the owner artifact first (architecture v1, a CSV, a
policy file or a template), then change the matching test in the same edit.
Never loosen a count or phrase just to make the suite pass; if a value moves,
move its owner and its test together. Run the focused module with
`python3 -m unittest tests.test_acms_documents -v`, then the full
`python3 tools/check_all.py`, then `git diff --check`.
"""
import csv
import datetime
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
import hashlib
import shutil
import subprocess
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
    "cassette-pod", "charge-spares", "command-envelope", "container", "delegated-design",
    "electrical", "energy", "evidence", "fire-final", "firmware",
    "fluid-power-data", "frame-epoch", "geotechnical", "grid-transformer",
    "hold-down", "isolation", "key-material", "kit", "mechanical",
    "metrology", "metrology-record", "network", "permit-hold", "potable-sewer",
    "presence", "print-mix", "privacy-notice", "records", "returned-part",
    "sealed-waste", "security-event", "service-covenant", "spares",
    "stormwater", "structural-load", "task-state", "test", "uplift-water",
    "water-air", "zone-release", "time-attestation", "evidence-worm",
    "archive-receipt",
}



def unique_rows(rows, keys):
    index = {}
    for row in rows:
        key = tuple(row[name] for name in keys)
        if key in index:
            raise ValueError(f"duplicate key {key}")
        index[key] = row
    return index


GATE_ORDER = (
    "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3", "ACMS-G4A",
    "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5", "ACMS-G6", "ACMS-G7",
)


def ordered_gates(value):
    gates = value.split("/")
    ranks = [GATE_ORDER.index(gate) for gate in gates]
    return gates, ranks == sorted(ranks)


def parse_acceptance_evidence(value):
    """Return the single canonical acceptance path and digest from a register cell."""
    paths = re.findall(
        r"(?<![\w./-])projects/acms01/system/gate-acceptances/[a-z0-9-]+\.md(?![\w.-])",
        value,
    )
    digests = re.findall(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", value)
    if len(paths) != 1 or len(digests) != 1:
        raise AssertionError(f"expected one acceptance path and one digest, got {paths!r} {digests!r}")
    segment = next((part.strip() for part in value.split(";") if paths[0] in part), "")
    if re.fullmatch(rf"{re.escape(paths[0])}\s+{digests[0]}(?:\s+.*)?", segment) is None:
        raise AssertionError(f"acceptance path and digest do not share a canonical segment: {segment!r}")
    return paths[0], digests[0]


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
        fields = pinned.splitlines()
        self.assertEqual(len(fields), 1)
        self.assertEqual(fields[0].split(), [digest, "BRIEF.md"])
        self.assertTrue(pinned.endswith("\n"))

    def test_required_artifacts(self):
        required = [
            ACMS / "BRIEF.md",
            V1,
            REGISTER,
            ACMS / "system/cost-ledger.csv",
            ACMS / "system/cost-ledger-inputs.csv",
            ACMS / "system/cost-baseline-register.csv",
            ACMS / "system/kpi-protocol.md",
            ACMS / "system/p0-demonstration-plan.md",
            ACMS / "system/p0-budget.csv",
            ACMS / "goal-checks/FINAL.md",
            ACMS / "goal-checks/drift-register.csv",
            ACMS / "system/safety-case-v0.md",
            ACMS / "system/gate-decision-register.csv",
            ACMS / "templates/gate-acceptance.md",
            ACMS / "templates/finance-term-sheet.md",
            ACMS / "reviews/R4-post-v1-readiness-review.md",
            ACMS / "system/evidence-schema.md",
            ACMS / "system/data-policy.md",
            ACMS / "system/incident-response-plan.md",
            ACMS / "system/cyber-acceptance-matrix.md",
        ]
        for path in required:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file())

    def test_register_shape(self):
        header = (
            "interface_id,from_actor,to_actor,medium,direction,key_parameter,"
            "authority,owner,verification,safety_security,status,verification_gate,"
            "evidence_artifact"
        ).split(",")
        with REGISTER.open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], header)
        data = rows[1:]
        self.assertEqual(len(data), 61)
        self.assertEqual(len(header), 13)
        ids = [row[0] for row in data]
        self.assertEqual(len(ids), len(set(ids)))
        valid_gates = {
            "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3",
            "ACMS-G4A", "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5",
            "ACMS-G6", "ACMS-G7",
        }
        for row in data:
            with self.subTest(interface=row[0]):
                self.assertEqual(len(row), 13)
                self.assertTrue(all(field for field in row))
                self.assertRegex(row[0], r"^ACMS-IF-\d{3}[a-z]?$")
                self.assertRegex(row[1], r"^[a-z0-9][a-z0-9-]*$")
                self.assertRegex(row[2], r"^[a-z0-9][a-z0-9-]*$")
                self.assertNotEqual(row[1], row[2])
                self.assertIn(row[3], MEDIA)
                self.assertIn(row[4], {"one-way", "bidirectional"})
                status = row[10]
                if status.startswith("TBD-"):
                    datetime.date.fromisoformat(status[4:])
                else:
                    self.assertIn(status, {"target", "assumption", "gate"})
                self.assertIn(row[9], {"none", "safety", "security", "both"})
                gates = row[11].split("/")
                for gate in gates:
                    self.assertIn(gate, valid_gates)
                self.assertRegex(row[12], r"^[a-z0-9][a-z0-9-]*$")
        safety_ids = {f"ACMS-IF-{number:03d}" for number in range(36, 53)}
        for row in data:
            if row[0] in safety_ids:
                with self.subTest(interface=row[0]):
                    self.assertIn(row[9], {"safety", "security", "both"})
        by_id = {row[0]: row for row in data}
        for number in ("036", "037", "041", "043", "044", "045", "046", "047"):
            with self.subTest(interface=number):
                self.assertEqual(by_id[f"ACMS-IF-{number}"][10], "gate")
        self.assertEqual(by_id["ACMS-IF-036"][5], "PLr-d-matrix-0.3-0.6-0.83-1.2ms-1.35m-0.15m")
        self.assertEqual(by_id["ACMS-IF-036"][7], "safety-engineer")
        self.assertEqual(by_id["ACMS-IF-036"][8], "stop-matrix-speed-cap")
        self.assertEqual(by_id["ACMS-IF-037"][5], "PLr-c-barrier-100ms")
        self.assertEqual(by_id["ACMS-IF-037"][8], "occupied-trial")
        self.assertEqual(by_id["ACMS-IF-017"][9], "both")
        self.assertEqual(by_id["ACMS-IF-017"][8], "signed-evidence-chain-audit")
        self.assertEqual(by_id["ACMS-IF-017"][11], "ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-038"][11], "ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-039"][11], "ACMS-G3")
        self.assertEqual(by_id["ACMS-IF-040"][11], "ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-047"][11], "ACMS-G3/ACMS-G4B/ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-047"][9], "security")
        self.assertEqual(by_id["ACMS-IF-047"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-040"][2], "owner-archive")
        self.assertEqual(by_id["ACMS-IF-040"][5], "rollup-asbuilt-life")
        self.assertEqual(by_id["ACMS-IF-040"][7], "data-custodian")
        self.assertEqual(by_id["ACMS-IF-040"][8], "retention-audit")
        self.assertEqual(by_id["ACMS-IF-041"][4], "bidirectional")
        self.assertEqual(by_id["ACMS-IF-041"][5], "privacy-notice-dpa-contact-adjacent-occupier-consent-withdraw-dsar-30d")
        self.assertEqual(by_id["ACMS-IF-041"][6], "data-policy.md")
        self.assertEqual(by_id["ACMS-IF-041"][7], "privacy-lead")
        self.assertEqual(by_id["ACMS-IF-041"][8], "privacy-audit")
        self.assertEqual(by_id["ACMS-IF-041"][11], "ACMS-G3/ACMS-G4B/ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-033"][5], "anchor-1.2m-or-2.2m-v3")
        self.assertEqual(by_id["ACMS-IF-034"][5], "anchor-1.2m-or-2.2m-v3")
        self.assertEqual(by_id["ACMS-IF-042"][5], "0.6m2-per-100m2-min20")
        self.assertEqual(by_id["ACMS-IF-043"][1], "loto")
        self.assertEqual(by_id["ACMS-IF-043"][8], "prove-dead-record")
        self.assertEqual(by_id["ACMS-IF-044"][6], "incident-response-plan.md")
        self.assertEqual(by_id["ACMS-IF-044"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-044"][8], "tabletop-drill")
        self.assertEqual(by_id["ACMS-IF-045"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-045"][8], "key-ceremony")
        self.assertEqual(by_id["ACMS-IF-046"][1], "owner-archive")
        self.assertEqual(by_id["ACMS-IF-046"][2], "resident")
        self.assertEqual(by_id["ACMS-IF-046"][5], "export-delete-30d")
        self.assertEqual(by_id["ACMS-IF-046"][6], "data-policy.md")
        self.assertEqual(by_id["ACMS-IF-046"][7], "data-custodian")
        self.assertEqual(by_id["ACMS-IF-046"][8], "deletion-audit")
        self.assertEqual(by_id["ACMS-IF-046"][9], "security")
        self.assertEqual(by_id["ACMS-IF-046"][11], "ACMS-G5A")
        self.assertEqual(by_id["ACMS-IF-016"][1], "orchestrator")
        self.assertEqual(by_id["ACMS-IF-016"][2], "machine")
        self.assertEqual(by_id["ACMS-IF-016"][3], "command-envelope")
        self.assertEqual(by_id["ACMS-IF-016"][5], "signed-lease-health-fresh-cal-expiry-healthdown-block-failclosed-controller-recompute-envelope-lease-verdict")
        self.assertEqual(by_id["ACMS-IF-016"][7], "security-lead")
        self.assertEqual(by_id["ACMS-IF-016"][8], "lease-health-cal-test")
        self.assertEqual(by_id["ACMS-IF-016"][10], "gate")
        self.assertEqual(by_id["ACMS-IF-016"][11], "ACMS-G3/ACMS-G4B/ACMS-G5A")
        for number in ("048", "049", "050", "051", "052"):
            with self.subTest(interface=number):
                row = by_id[f"ACMS-IF-{number}"]
                self.assertEqual(row[9], "both" if number in ("048", "051") else "security")
                self.assertEqual(row[7], "independent-evidence-auditor" if number == "052" else "security-lead")
                self.assertEqual(row[10], "gate")
                self.assertEqual(row[11].split("/")[0], "ACMS-G3" if number != "052" else "ACMS-G4B")
        self.assertEqual(by_id["ACMS-IF-017"][1], "evidence-service")
        self.assertEqual(by_id["ACMS-IF-017"][7], "independent-evidence-auditor")
        self.assertEqual(by_id["ACMS-IF-038"][7], "security-lead")

    def test_register_vocabularies(self):
        with REGISTER.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        authorities = {
            "supply-contract", "rail-tariff", "site-lease", "ctl01-interface-control", "bom-freeze",
            "handling-standard", "zone-procedure", "metrology-standard",
            "sealed-survey", "frame-standard", "twin-schema", "structural-design",
            "coupler-spec", "test-plan", "utility-interconnection", "grid-code", "ctl01-design-inputs",
            "access-standard", "orchestrator-spec", "evidence-schema.md",
            "covenant", "waterproofing-standard", "discharge-permit",
            "interconnection-agreement", "permit", "delegated-design-agreement",
            "fire-code", "plumbing-code", "commissioning-standard",
            "supply-agreement", "waste-procedure", "refurb-procedure",
            "return-manifest", "carrier-spec", "mix-design", "geotech-report",
            "foundation-design", "roof-uplift-design", "lift-plan",
            "ISO-13849-1", "ISO-19014-1", "cyber-acceptance-matrix.md",
            "supply-chain-policy", "data-policy.md", "depot-lease",
            "loto-procedure", "incident-response-plan.md", "key-custody-plan",
        }
        owners = {
            "quarry-master", "plant-chemist", "logistics-lead", "prefab-lead",
            "site-authority", "surveyor-of-record", "metrology-lead",
            "digital-lead", "EOR", "independent-reviewer", "utility",
            "fleet-controller", "controls-lead", "CAX", "owner", "AHJ",
            "fire-authority", "water-sewer-authority", "supply-lead",
            "refurb-lead", "batch-plant-operator", "geotechnical-engineer",
            "structural-engineer", "envelope-lead", "safety-engineer",
            "data-custodian", "privacy-lead", "electrician", "security-lead",
            "independent-evidence-auditor",
        }
        for row in rows:
            with self.subTest(interface=row["interface_id"]):
                self.assertIn(row["authority"], authorities)
                if row["authority"].endswith(".md"):
                    self.assertTrue((ACMS / "system" / row["authority"]).is_file())
                self.assertIn(row["owner"], owners)
                self.assertNotEqual(row["authority"], row["owner"])
        by_id = {row["interface_id"]: row for row in rows}
        self.assertEqual(by_id["ACMS-IF-033"]["authority"], "foundation-design")
        self.assertEqual(by_id["ACMS-IF-034"]["authority"], "roof-uplift-design")
        self.assertEqual(by_id["ACMS-IF-035"]["authority"], "lift-plan")
        self.assertEqual(by_id["ACMS-IF-031"]["owner"], "batch-plant-operator")
        self.assertEqual(by_id["ACMS-IF-024"]["owner"], "water-sewer-authority")
        self.assertEqual(by_id["ACMS-IF-030"]["authority"], "ctl01-interface-control")
        self.assertEqual(by_id["ACMS-IF-030"]["key_parameter"], "500kg-carrier-only-di-roc-001")
        for source in ("di-mass-001", "di-roc-001", "if-mec-003", "if-mec-004", "if-srv-001"):
            with self.subTest(source=source):
                self.assertIn(source, by_id["ACMS-IF-030"]["evidence_artifact"])

    def test_cost_ledger(self):
        ledger = ACMS / "system/cost-ledger.csv"
        with ledger.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(
            ledger.read_text().splitlines()[0],
            "column,line,unit,amount_30y,amount_60y,basis",
        )
        self.assertEqual(len(rows), 42)
        index = unique_rows(rows, ("column", "line"))
        expected = {
            (column, line)
            for column in ("owner", "utility")
            for line in (
                "phase", "interest", "operating_base", "refits",
                "fleet_capital_service", "major_repairs", "total",
                "conventional", "floor", "percent_of_conventional",
                "multiple_over_floor", "gap_to_floor", "per_net_m2",
                "conventional_hard_memo", "hard_memo",
                "hard_percent_of_conventional_hard_memo",
                "hard_multiple_over_floor_memo", "premium_floor",
                "hard_multiple_over_premium_floor_memo",
                "phase_multiple_over_premium_floor_memo",
            )
        }
        expected.add(("owner", "m1_miss_points"))
        expected.add(("utility", "m1_miss_points"))
        self.assertEqual(set(index), expected)
        for key, row in index.items():
            with self.subTest(key=key):
                self.assertIn(row["unit"], {"usd", "percent", "multiple"})
                for horizon in ("amount_30y", "amount_60y"):
                    self.assertRegex(row[horizon], r"^-?\d+(\.\d+)?$")
                if key[1].startswith(("percent", "hard_percent", "m1_")):
                    self.assertEqual(row["unit"], "percent")
                if "multiple" in key[1]:
                    self.assertEqual(row["unit"], "multiple")
                if row["unit"] == "usd":
                    self.assertRegex(row["amount_30y"], r"^-?\d+$")
                    self.assertRegex(row["amount_60y"], r"^-?\d+$")

        summed = [
            "phase", "interest", "operating_base", "refits",
            "fleet_capital_service", "major_repairs",
        ]
        for column in ("owner", "utility"):
            total = index[(column, "total")]
            conventional = int(index[(column, "conventional")]["amount_30y"])
            floor = int(index[(column, "floor")]["amount_30y"])
            percent = index[(column, "percent_of_conventional")]
            multiple = index[(column, "multiple_over_floor")]
            gap = index[(column, "gap_to_floor")]
            miss = index[(column, "m1_miss_points")]
            for horizon, suffix in (("30y", "amount_30y"), ("60y", "amount_60y")):
                with self.subTest(column=column, horizon=horizon):
                    value = sum(int(index[(column, line)][suffix]) for line in summed)
                    self.assertEqual(value, int(total[suffix]))
                    conv = int(index[(column, "conventional")][suffix])
                    self.assertEqual(
                        (Decimal(value) / Decimal(conv) * 100).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        ),
                        Decimal(percent[suffix]),
                    )
                    self.assertEqual(
                        (Decimal(value) / Decimal(floor)).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        ),
                        Decimal(multiple[suffix]),
                    )
                    self.assertEqual(int(gap[suffix]), value - floor)
                    self.assertEqual(
                        int(index[(column, "per_net_m2")][suffix]),
                        round(value / 132),
                    )
                    self.assertEqual(
                        Decimal(miss[suffix]), Decimal(percent[suffix]) - Decimal(50)
                    )
            self.assertEqual(int(total["amount_30y"]), {
                "owner": 1_150_920, "utility": 1_010_367,
            }[column])
            self.assertEqual(int(total["amount_60y"]), {
                "owner": 1_798_010, "utility": 1_604_027,
            }[column])
            self.assertEqual(conventional, 1_307_707)
            self.assertEqual(int(index[(column, "conventional")]["amount_60y"]), 1_764_847)
            self.assertEqual(int(index[(column, "floor")]["amount_30y"]), 59_905)
            self.assertEqual(int(index[(column, "floor")]["amount_60y"]), 59_905)
            self.assertEqual(int(gap["amount_30y"]), {
                "owner": 1_091_015, "utility": 950_462,
            }[column])
            self.assertEqual(int(gap["amount_60y"]), {
                "owner": 1_738_105, "utility": 1_544_122,
            }[column])

        self.assertEqual(index[("owner", "percent_of_conventional")]["amount_30y"], "88.01")
        self.assertEqual(index[("owner", "percent_of_conventional")]["amount_60y"], "101.88")
        self.assertEqual(index[("owner", "m1_miss_points")]["amount_30y"], "38.01")
        self.assertEqual(index[("owner", "m1_miss_points")]["amount_60y"], "51.88")
        self.assertEqual(index[("utility", "percent_of_conventional")]["amount_30y"], "77.26")
        self.assertEqual(index[("utility", "percent_of_conventional")]["amount_60y"], "90.89")
        self.assertEqual(index[("utility", "m1_miss_points")]["amount_30y"], "27.26")
        self.assertEqual(index[("utility", "m1_miss_points")]["amount_60y"], "40.89")

        hard = int(index[("owner", "hard_memo")]["amount_30y"])
        conventional_hard = int(index[("owner", "conventional_hard_memo")]["amount_30y"])
        self.assertEqual(hard, 189_557)
        self.assertEqual(conventional_hard, 270_000)
        self.assertEqual(int(index[("owner", "hard_memo")]["amount_60y"]), hard)
        self.assertEqual(int(index[("owner", "conventional_hard_memo")]["amount_60y"]), conventional_hard)
        for horizon, suffix in (("30y", "amount_30y"), ("60y", "amount_60y")):
            with self.subTest(horizon=horizon):
                owner_floor = int(index[("owner", "floor")][suffix])
                self.assertEqual(
                    (Decimal(hard) / Decimal(owner_floor)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ),
                    Decimal(index[("owner", "hard_multiple_over_floor_memo")][suffix]),
                )
                self.assertEqual(
                    (Decimal(hard) / Decimal(conventional_hard) * 100).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ),
                    Decimal(index[("owner", "hard_percent_of_conventional_hard_memo")][suffix]),
                )
                premium = int(index[("owner", "premium_floor")][suffix])
                self.assertEqual(premium, 66_349)
                self.assertEqual(
                    (Decimal(hard) / Decimal(premium)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ),
                    Decimal(index[("owner", "hard_multiple_over_premium_floor_memo")][suffix]),
                )
                self.assertEqual(
                    (Decimal(240_783) / Decimal(premium)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    ),
                    Decimal(index[("owner", "phase_multiple_over_premium_floor_memo")][suffix]),
                )
    def test_cost_ledger_inputs(self):
        inputs = ACMS / "system/cost-ledger-inputs.csv"
        with inputs.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(
            inputs.read_text().splitlines()[0],
            "model,line,unit,value,basis",
        )
        index = unique_rows(rows, ("model", "line"))
        units = {"usd", "percent", "fraction", "multiple", "usd/yr", "months", "kwh/m2", "mwh", "t/m2", "t"}
        for key, row in index.items():
            with self.subTest(key=key):
                self.assertIn(row["unit"], units)
                self.assertRegex(row["value"], r"^-?\d+(\.\d+)?$")
                self.assertIn(row["basis"].split(";")[0].split()[0], {"assumption", "calculated", "source"})
                if row["unit"] == "fraction":
                    self.assertGreater(Decimal(row["value"]), 0)
                    self.assertLess(Decimal(row["value"]), 1)
        for key in (
            ("shared", "overhead.rate"), ("shared", "premium.rate"),
            ("owner", "finance.ltv"), ("owner", "finance.down"),
            ("owner", "finance.nominal_rate"), ("utility", "finance.ltv"),
            ("utility", "finance.down"), ("utility", "finance.nominal_rate"),
        ):
            with self.subTest(key=key):
                self.assertEqual(index[key]["unit"], "fraction")
        required = {
            ("shared", "hard.materials"), ("shared", "hard.msl_premium"),
            ("shared", "hard.local_metrology"), ("shared", "hard.sum"),
            ("shared", "overhead.base"), ("shared", "overhead.rate"),
            ("shared", "overhead.amount"), ("shared", "phase"),
            ("shared", "conventional_hard_memo"),
            ("owner", "operating.base_year"), ("utility", "operating.base_year"),
            ("owner", "finance.principal"), ("owner", "finance.payment"),
            ("owner", "finance.interest"), ("utility", "finance.interest"),
            ("shared", "floor.total"), ("shared", "premium_floor"),
            ("shared", "fuller_floor"), ("shared", "conventional.30y"),
            ("shared", "conventional.60y"), ("shared", "energy.kwh_per_net_m2"),
            ("shared", "carbon.t_per_net_m2"),
        }
        self.assertTrue(required <= set(index))

        def value(model, line):
            return Decimal(index[(model, line)]["value"])

        hard_components = [
            "hard.materials", "hard.msl_premium", "hard.process_energy",
            "hard.machine_capital", "hard.factory_capital",
            "hard.fleet_capital_service", "hard.transport", "hard.carry",
            "hard.local_metrology",
        ]
        hard = sum(value("shared", line) for line in hard_components)
        self.assertEqual(hard, Decimal("189557"))
        self.assertEqual(value("shared", "hard.sum"), hard)
        self.assertEqual(value("shared", "conventional_hard_memo"), Decimal("270000"))
        overhead_base = hard - value("shared", "hard.local_metrology")
        self.assertEqual(value("shared", "overhead.base"), overhead_base)
        overhead = (overhead_base * value("shared", "overhead.rate")).quantize(
            Decimal("1"), rounding=ROUND_DOWN
        )
        self.assertEqual(overhead, Decimal("15121"))
        self.assertEqual(value("shared", "overhead.amount"), overhead)
        phase = hard + overhead + value("shared", "permits") + value("shared", "land")
        self.assertEqual(phase, Decimal("240783"))
        self.assertEqual(value("shared", "phase"), phase)
        self.assertEqual(value("owner", "finance.principal"), phase * Decimal("0.90"))

        owner_annual = ("operating.energy", "operating.maintenance_reserve_residual",
                        "operating.insurance", "operating.property_tax",
                        "operating.software_monitoring")
        utility_annual = owner_annual[:-2] + ("operating.software_monitoring",)
        self.assertEqual(sum(value("owner", line) for line in owner_annual), value("owner", "operating.base_year"))
        self.assertEqual(sum(value("utility", line) for line in utility_annual), value("utility", "operating.base_year"))
        for model in ("owner", "utility"):
            for years in (30, 60):
                with self.subTest(model=model, years=years):
                    total = sum(value(model, line) for line in (
                        "operating.energy", "operating.maintenance_reserve_residual",
                        "operating.insurance", "operating.software_monitoring",
                    ) + (("operating.property_tax",) if model == "owner" else ()))
                    self.assertEqual(value(model, f"operating.base_{years}y"), total * years)

        self.assertEqual(value("shared", "floor.total"), value("shared", "floor.materials") + value("shared", "floor.energy"))
        premium = value("shared", "floor.materials") * value("shared", "premium.rate")
        self.assertEqual(premium, Decimal("6444"))
        self.assertEqual(value("shared", "premium.amount"), premium)
        self.assertEqual(value("shared", "premium_floor"), value("shared", "floor.total") + premium)
        self.assertEqual(
            value("shared", "fuller_floor"),
            value("shared", "premium_floor") + value("shared", "fuller.land") + value("shared", "fuller.capital"),
        )

        conventional = (
            "conventional.principal", "conventional.interest", "conventional.maintenance",
            "conventional.energy", "conventional.insurance", "conventional.property_tax",
            "conventional.major_repairs",
        )
        self.assertEqual(sum(value("shared", line) for line in conventional), value("shared", "conventional.30y"))
        self.assertEqual(
            value("shared", "conventional.60y"),
            value("shared", "conventional.principal") + value("shared", "conventional.interest")
            + 2 * value("shared", "conventional.operating_year"),
        )
        self.assertEqual(
            value("shared", "conventional.operating_year"),
            sum(value("shared", line) for line in conventional[2:]),
        )

        for model, rate in (("owner", Decimal("0.0721")), ("utility", Decimal("0.055"))):
            with self.subTest(model=model), localcontext() as context:
                context.prec = 40
                principal = value(model, "finance.principal")
                monthly = rate / 12
                payment = principal * monthly / (Decimal(1) - (Decimal(1) + monthly) ** Decimal(-360))
                interest = payment * 360 - principal
                self.assertEqual(value(model, "finance.payment_unrounded"), payment)
                self.assertEqual(value(model, "finance.interest_unrounded"), interest)
                self.assertEqual(value(model, "finance.payment"), payment.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                self.assertEqual(value(model, "finance.interest"), interest.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                self.assertEqual(value(model, "finance.term_months"), Decimal("360"))
                self.assertEqual(value(model, "finance.ltv"), Decimal("0.90"))

        self.assertEqual(
            value("shared", "energy.kwh_per_net_m2"),
            (Decimal("6200") / Decimal("132")).quantize(Decimal("1"), rounding=ROUND_HALF_UP),
        )
        self.assertEqual(value("shared", "energy.v0_mwh"), Decimal("5.0"))
        self.assertEqual(value("shared", "carbon.t_per_net_m2"), Decimal("0.87"))
        self.assertEqual(value("shared", "carbon.v0_t"), Decimal("93"))
        self.assertEqual(value("shared", "carbon.v1_t"), Decimal("115"))

        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        for model in ("owner", "utility"):
            for suffix, years in (("amount_30y", "30y"), ("amount_60y", "60y")):
                with self.subTest(model=model, suffix=suffix):
                    for ledger_line, source in (
                        ("phase", ("shared", "phase")),
                        ("interest", (model, "finance.interest")),
                        ("operating_base", (model, f"operating.base_{years}")),
                        ("total", (model, f"total_{years}")),
                        ("conventional", ("shared", f"conventional.{years}")),
                        ("hard_memo", ("shared", "hard.sum")),
                        ("conventional_hard_memo", ("shared", "conventional_hard_memo")),
                        ("floor", ("shared", "floor.total")),
                        ("premium_floor", ("shared", "premium_floor")),
                    ):
                        self.assertEqual(
                            int(ledger[(model, ledger_line)][suffix]),
                            int(value(*source)),
                        )
            for years in (30, 60):
                with self.subTest(model=model, summary=years):
                    total = int(value(model, f"total_{years}y"))
                    conv = int(value("shared", f"conventional.{years}y"))
                    floor = int(value("shared", "floor.total"))
                    self.assertEqual(
                        Decimal(ledger[(model, "percent_of_conventional")][f"amount_{years}y"]),
                        (Decimal(total) / Decimal(conv) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    )
                    self.assertEqual(
                        Decimal(ledger[(model, "multiple_over_floor")][f"amount_{years}y"]),
                        (Decimal(total) / Decimal(floor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    )
                    self.assertEqual(
                        int(ledger[(model, "gap_to_floor")][f"amount_{years}y"]), total - floor
                    )
                    self.assertEqual(
                        int(ledger[(model, "per_net_m2")][f"amount_{years}y"]), round(total / 132)
                    )
                    self.assertEqual(
                        Decimal(value(model, f"percent_conventional_{years}y")),
                        Decimal(ledger[(model, "percent_of_conventional")][f"amount_{years}y"]),
                    )
                    miss_key = "m1_miss_points" if years == 30 else "m1_miss_points_60y"
                    self.assertEqual(
                        Decimal(value(model, miss_key)),
                        Decimal(ledger[(model, "m1_miss_points")][f"amount_{years}y"]),
                    )
                    self.assertEqual(
                        Decimal(value(model, f"multiple_floor_{years}y")),
                        Decimal(ledger[(model, "multiple_over_floor")][f"amount_{years}y"]),
                    )
                    self.assertEqual(
                        int(value(model, f"gap_floor_{years}y")),
                        int(ledger[(model, "gap_to_floor")][f"amount_{years}y"]),
                    )
                    self.assertEqual(
                        int(value(model, f"per_net_m2_{years}y")),
                        int(ledger[(model, "per_net_m2")][f"amount_{years}y"]),
                    )
        self.assertEqual(
            Decimal(value("shared", "phase_multiple_floor")),
            (phase / value("shared", "floor.total")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        )
        self.assertEqual(
            Decimal(value("shared", "phase_multiple_premium_floor")),
            (phase / value("shared", "premium_floor")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        )
        self.assertEqual(value("owner", "hard.per_net_m2"), (hard / Decimal(132)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        self.assertEqual(value("owner", "phase.per_net_m2"), (phase / Decimal(132)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    def test_baseline_register(self):
        register = ACMS / "system/cost-baseline-register.csv"
        with register.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(
            register.read_text().splitlines()[0],
            "baseline_id,metric,value,unit,version,source_ref,owner_decision,"
            "independent_audit_status,effective_date,status,restatement_reason",
        )
        unique_rows(rows, ("baseline_id",))
        current = [row for row in rows if row["status"] == "current"]
        prior = [row for row in rows if row["status"] == "restated"]
        self.assertEqual(len(current), 22)
        self.assertEqual(len(prior), 11)
        sources = {
            "phase": ("cost-ledger-inputs.csv", "shared", "phase", "usd"),
            "owner_interest": ("cost-ledger-inputs.csv", "owner", "finance.interest", "usd"),
            "utility_interest": ("cost-ledger-inputs.csv", "utility", "finance.interest", "usd"),
            "owner_operating_year": ("cost-ledger-inputs.csv", "owner", "operating.base_year", "usd/yr"),
            "owner_operating_30y": ("cost-ledger-inputs.csv", "owner", "operating.base_30y", "usd"),
            "owner_operating_60y": ("cost-ledger-inputs.csv", "owner", "operating.base_60y", "usd"),
            "utility_operating_year": ("cost-ledger-inputs.csv", "utility", "operating.base_year", "usd/yr"),
            "utility_operating_30y": ("cost-ledger-inputs.csv", "utility", "operating.base_30y", "usd"),
            "utility_operating_60y": ("cost-ledger-inputs.csv", "utility", "operating.base_60y", "usd"),
            "owner_total_30y": ("cost-ledger.csv", "owner", "total", "usd"),
            "owner_total_60y": ("cost-ledger.csv", "owner", "total", "usd"),
            "utility_total_30y": ("cost-ledger.csv", "utility", "total", "usd"),
            "utility_total_60y": ("cost-ledger.csv", "utility", "total", "usd"),
            "conventional_30y": ("cost-ledger-inputs.csv", "shared", "conventional.30y", "usd"),
            "conventional_60y": ("cost-ledger-inputs.csv", "shared", "conventional.60y", "usd"),
            "hard": ("cost-ledger-inputs.csv", "shared", "hard.sum", "usd"),
            "floor": ("cost-ledger-inputs.csv", "shared", "floor.total", "usd"),
            "premium_floor": ("cost-ledger-inputs.csv", "shared", "premium_floor", "usd"),
            "fuller_floor": ("cost-ledger-inputs.csv", "shared", "fuller_floor", "usd"),
            "k08_energy_intensity": ("cost-ledger-inputs.csv", "shared", "energy.kwh_per_net_m2", "kwh/m2"),
            "k09_carbon_intensity": ("cost-ledger-inputs.csv", "shared", "carbon.t_per_net_m2", "t/m2"),
            "conventional_hard_memo": ("cost-ledger-inputs.csv", "shared", "conventional_hard_memo", "usd"),
        }
        self.assertEqual({row["metric"] for row in current}, set(sources))
        csv_values = {}
        for name, keys in (("cost-ledger-inputs.csv", ("model", "line")),
                           ("cost-ledger.csv", ("column", "line"))):
            with (ACMS / "system" / name).open(newline="") as handle:
                csv_values[name] = unique_rows(list(csv.DictReader(handle)), keys)
        for row in rows:
            with self.subTest(baseline=row["baseline_id"]):
                self.assertRegex(row["baseline_id"], r"^BL-(P?\d{2,3})$")
                self.assertRegex(row["value"], r"^-?\d+(\.\d+)?$")
                self.assertIn(row["unit"], {"usd", "usd/yr", "percent", "multiple", "kwh/m2", "t/m2"})
                self.assertTrue(row["source_ref"])
                self.assertTrue(row["restatement_reason"])
                self.assertTrue(row["owner_decision"].startswith("OD-W2-"))
                self.assertTrue(row["owner_decision"].endswith("-pending"))
                datetime.date.fromisoformat(row["effective_date"])
                self.assertIn(row["metric"], sources)
                filename, first, second, unit = sources[row["metric"]]
                self.assertEqual(row["unit"], unit)
                if row["status"] == "current":
                    self.assertEqual(row["source_ref"], f"{filename}:{first}/{second}")
                    if filename == "cost-ledger.csv":
                        column = "amount_30y" if row["metric"].endswith("_30y") else "amount_60y"
                        actual = csv_values[filename][(first, second)][column]
                    else:
                        actual = csv_values[filename][(first, second)]["value"]
                    self.assertEqual(row["value"], actual)
        for row in current:
            self.assertEqual(row["independent_audit_status"], "synthetic-unaudited")
            self.assertEqual(row["status"], "current")
        replacement = {}
        for row in prior:
            self.assertEqual(row["independent_audit_status"], "synthetic-unaudited-superseded")
            match = re.search(r"replaced by (BL-\d{3})", row["restatement_reason"])
            self.assertIsNotNone(match, row["baseline_id"])
            replacement[row["baseline_id"]] = match.group(1)
        by_id = {row["baseline_id"]: row for row in rows}
        self.assertEqual(set(replacement), {row["baseline_id"] for row in prior})
        for old_id, new_id in replacement.items():
            with self.subTest(prior=old_id, replacement=new_id):
                self.assertEqual(by_id[new_id]["status"], "current")
                self.assertEqual(by_id[new_id]["metric"], by_id[old_id]["metric"])
                self.assertEqual(by_id[new_id]["unit"], by_id[old_id]["unit"])
                self.assertNotEqual(by_id[new_id]["value"], by_id[old_id]["value"])
        self.assertEqual(by_id["BL-002"]["value"], "313371")
        self.assertEqual(by_id["BL-P01"]["value"], "318294")
        self.assertEqual(by_id["BL-014"]["value"], "1307707")
        self.assertEqual(by_id["BL-P05"]["value"], "1307708")
        self.assertEqual(by_id["BL-022"]["value"], "270000")
        self.assertEqual(by_id["BL-020"]["value"], "47")
        self.assertEqual(by_id["BL-P10"]["value"], "58")
        self.assertEqual(by_id["BL-021"]["value"], "0.87")
        self.assertEqual(by_id["BL-P11"]["value"], "1.08")
    def test_v1_ledger_matches_csv(self):
        text = V1.read_text()
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            rows = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        labels = {
            "Phase": "phase", "Interest": "interest", "Operating base": "operating_base",
            "Refits": "refits", "Fleet capital service": "fleet_capital_service",
            "Major repairs": "major_repairs", "All-in": "total",
        }
        for header, next_marker in (("| Owner line, USD |", "Owner 30-year total"), ("| Utility line, USD |", "The corrected utility totals")):
            section = text[text.index(header):text.index(next_marker)]
            parsed = {}
            for line in section.splitlines():
                match = re.match(r"^\| \*{0,2}([A-Za-z -]+)\*{0,2} \| \*{0,2}([\d,]+)\*{0,2} \| \*{0,2}([\d,]+)\*{0,2} \|$", line)
                if match:
                    parsed[labels[match.group(1).strip()]] = (
                        int(match.group(2).replace(",", "")),
                        int(match.group(3).replace(",", "")),
                    )
            self.assertEqual(set(parsed), set(labels.values()))
            column = "owner" if header.startswith("| Owner") else "utility"
            for line, (amount_30y, amount_60y) in parsed.items():
                with self.subTest(column=column, line=line):
                    self.assertEqual(amount_30y, int(rows[(column, line)]["amount_30y"]))
                    self.assertEqual(amount_60y, int(rows[(column, line)]["amount_60y"]))

    def test_ledger_duplicate_keys_rejected(self):
        rows = [
            {"column": "owner", "line": "phase", "value": "1"},
            {"column": "owner", "line": "phase", "value": "2"},
        ]
        with self.assertRaises(ValueError):
            unique_rows(rows, ("column", "line"))
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = list(csv.DictReader(handle))
        self.assertEqual(len(unique_rows(ledger, ("column", "line"))), len(ledger))

    def test_p0_budget(self):
        with (ACMS / "system/p0-budget.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(
            (ACMS / "system/p0-budget.csv").read_text().splitlines()[0],
            "phase,line,low_usd,high_usd,basis",
        )
        index = unique_rows(rows, ("phase", "line"))
        self.assertEqual(len(rows), 25)
        for (phase, line), row in index.items():
            with self.subTest(phase=phase, line=line):
                self.assertIn(phase, {"p-1", "p0", "combined"})
                self.assertRegex(row["low_usd"], r"^\d+$")
                self.assertRegex(row["high_usd"], r"^\d+$")
                self.assertLessEqual(int(row["low_usd"]), int(row["high_usd"]))
                self.assertTrue(row["basis"])
        for number in range(1, 11):
            key = next(line for line in index if line[0] == "p-1" and line[1].startswith(f"T{number} "))
            budget = index[key]
            heading = re.search(
                rf"^### T{number} (.+)$", P0_PLAN.read_text(), re.M
            )
            self.assertIsNotNone(heading)
            self.assertTrue(budget["line"].startswith(f"T{number} "))
            self.assertEqual(budget["basis"], f"p0-plan-s3-t{number}")
            section = P0_PLAN.read_text()[heading.start():]
            cost = re.search(r"Cost: USD ([\d,]+)-([\d,]+)\.\s*$", section, re.M)
            self.assertIsNotNone(cost)
            self.assertEqual(
                (int(budget["low_usd"]), int(budget["high_usd"])),
                (int(cost.group(1).replace(",", "")), int(cost.group(2).replace(",", ""))),
            )
        p1_rows = [row for row in rows if row["phase"] == "p-1" and row["basis"].startswith("p0-plan-s3-t")]
        self.assertEqual(len(p1_rows), 10)
        direct = index[("p-1", "P-1 direct")]
        direct_low = sum(int(row["low_usd"]) for row in p1_rows)
        direct_high = sum(int(row["high_usd"]) for row in p1_rows)
        self.assertEqual((direct_low, direct_high), (895_000, 1_440_000))
        self.assertEqual((int(direct["low_usd"]), int(direct["high_usd"])), (direct_low, direct_high))
        cont_low = round(direct_low * 0.12, -3)
        cont_high = round(direct_high * 0.12, -3)
        contingency = index[("p-1", "Contingency 12 percent")]
        self.assertEqual((cont_low, cont_high), (107_000, 173_000))
        self.assertEqual((int(contingency["low_usd"]), int(contingency["high_usd"])), (cont_low, cont_high))
        p1_total = index[("p-1", "P-1 total incl. 12% contingency")]
        self.assertEqual((int(p1_total["low_usd"]), int(p1_total["high_usd"])),
                         (direct_low + cont_low, direct_high + cont_high))
        self.assertEqual((int(p1_total["low_usd"]), int(p1_total["high_usd"])),
                         (1_002_000, 1_613_000))
        direct_rows = [row for row in rows if row["phase"] == "p0" and row["basis"].startswith("p0-plan-")]
        p0_direct = index[("p0", "P0 direct")]
        direct_low = sum(int(row["low_usd"]) for row in direct_rows)
        direct_high = sum(int(row["high_usd"]) for row in direct_rows)
        self.assertEqual((direct_low, direct_high), (1_590_000, 2_500_000))
        self.assertEqual((int(p0_direct["low_usd"]), int(p0_direct["high_usd"])), (direct_low, direct_high))
        contingency = index[("p0", "Contingency 15 percent")]
        cont_low = direct_low * 15 // 100
        cont_high = direct_high * 15 // 100
        self.assertEqual((int(contingency["low_usd"]), int(contingency["high_usd"])), (cont_low, cont_high))
        total = index[("p0", "Total")]
        total_low = direct_low + cont_low
        total_high = direct_high + cont_high
        self.assertEqual((int(total["low_usd"]), int(total["high_usd"])), (total_low, total_high))
        self.assertEqual((total_low, total_high), (1_828_500, 2_875_000))
        combined = index[("combined", "P-1 plus P0")]
        self.assertEqual(
            (int(combined["low_usd"]), int(combined["high_usd"])),
            (1_002_000 + total_low, 1_613_000 + total_high),
        )
        self.assertEqual((int(combined["low_usd"]), int(combined["high_usd"])), (2_830_500, 4_488_000))
    def test_p0_budget_header_and_vocabularies_are_exact(self):
        with (ACMS / "system/p0-budget.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["phase", "line", "low_usd", "high_usd", "basis"])
        for row in rows[1:]:
            with self.subTest(line=row[1] if len(row) > 1 else row):
                self.assertEqual(len(row), 5)
                phase, basis = row[0], row[4]
                if phase == "p-1" and basis.startswith("p0-plan-s3-t"):
                    self.assertRegex(basis, r"^p0-plan-s3-t(10|[1-9])$")
                elif phase == "p0" and basis.startswith("p0-plan-"):
                    self.assertEqual(basis, "p0-plan-s6")
                elif phase == "combined":
                    self.assertEqual(basis, "sum")
                else:
                    self.assertIn(basis, {"sum", "derived"})
        phases = {row[0] for row in rows[1:]}
        self.assertEqual(phases, {"p-1", "p0", "combined"})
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

    def test_gate_crosswalk_single_owner(self):
        crosswalk = (ROOT / "docs/validation-and-release.md").read_text()
        expected = {
            "ACMS-G0": "G0",
            "ACMS-G1": "G1",
            "ACMS-G2": "G2",
            "ACMS-G3": "G3",
            "ACMS-G4A, ACMS-G4B": "G4",
            "ACMS-G4C": "G5",
            "ACMS-G5A": "G5",
            "ACMS-G5 autonomy": "G6, G7",
            "ACMS-G0F, ACMS-G6, ACMS-G7": "no direct equivalent",
        }
        rows = re.findall(r"^\| (ACMS-[^|]+?) \| ([^|]+?) \| [^|]+ \|$", crosswalk, re.M)
        self.assertEqual(dict(rows), expected)
        self.assertIn("sole mapping owner", crosswalk)
        self.assertIn("does not pass the mapped ACMS gate", crosswalk)
        self.assertIn("no ACMS gate is passed", crosswalk)
        self.assertIn("ACMS-G3 closes at the P0-S0 exit", crosswalk)
        self.assertIn("ACMS-G5A audits start during P0-S8", crosswalk)
        self.assertIn("61-row interface register", crosswalk)
        architecture = V1.read_text()
        self.assertIn("sole ACMS-to-repository gate map", architecture)
        self.assertIn("docs/validation-and-release.md", architecture)
        for mapped in ("ACMS-G0 maps to repository G0", "ACMS-G5A to G6/G7",
                       "ACMS-G4A/ACMS-G4B to G4"):
            self.assertNotIn(mapped, architecture)
        keys_text = " | ".join(dict(rows))
        for gate in (
            "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3",
            "ACMS-G4A", "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5",
            "ACMS-G6", "ACMS-G7",
        ):
            with self.subTest(gate=gate):
                self.assertRegex(keys_text, rf"(?<![A-Za-z0-9-]){re.escape(gate)}(?![A-Za-z0-9-])")
        self.assertIn("unsigned", (ACMS / "system/gate-decision-register.csv").read_text())

    def test_no_stale_economics(self):
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        derived = {}
        for column in ("owner", "utility"):
            for years in ("30y", "60y"):
                total = Decimal(ledger[(column, "total")][f"amount_{years}"])
                conv = Decimal(ledger[(column, "conventional")][f"amount_{years}"])
                percent = (total / conv * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                derived[(column, years)] = (str(percent), str(percent - Decimal(50)))
                self.assertEqual(
                    str(percent), ledger[(column, "percent_of_conventional")][f"amount_{years}"]
                )
                self.assertEqual(
                    str(percent - Decimal(50)), ledger[(column, "m1_miss_points")][f"amount_{years}"]
                )
        files = [V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README, ROOT / "README.md", ROOT / "docs/engineering-status.md"]
        for path in files:
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn(derived[("owner", "30y")][0], text)
                self.assertIn(derived[("owner", "30y")][1], text)
                for stale in ("68.1%", "14.9x", "24.3x", "1.20 m pinch", "300 mm total", "150 m2 net", "891,177", "38.0 points"):
                    self.assertNotIn(stale, text)
        for path in (V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README, ACMS / "system/README.md"):
            text = path.read_text()
            with self.subTest(path=str(path)):
                for column, years in (("owner", "60y"), ("utility", "30y"), ("utility", "60y")):
                    self.assertIn(derived[(column, years)][0], text)
        for path in (V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README, ACMS / "system/README.md", ACMS / "README.md"):
            text = path.read_text()
            with self.subTest(path=str(path)):
                for column, years in (("owner", "30y"), ("owner", "60y"), ("utility", "30y"), ("utility", "60y")):
                    self.assertIn(derived[(column, years)][1], text)
                for value, horizon in (
                    (derived[("owner", "30y")][0], r"(30[- ]year|30 years|at 30)"),
                    (derived[("owner", "60y")][0], r"(60[- ]year|60 years|at 60)"),
                    (derived[("utility", "30y")][0], r"(30[- ]year|30 years|at 30)"),
                    (derived[("utility", "60y")][0], r"(60[- ]year|60 years|at 60)"),
                ):
                    with self.subTest(path=str(path), value=value):
                        self.assertRegex(
                            text,
                            rf"{re.escape(value)}%[^\n]{{0,80}}{horizon}|{horizon}[^\n]{{0,80}}{re.escape(value)}%",
                        )
    def test_central_status_pins(self):
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        total = Decimal(ledger[("owner", "total")]["amount_30y"])
        conv = Decimal(ledger[("owner", "conventional")]["amount_30y"])
        percent = (total / conv * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        miss = percent - Decimal(50)
        self.assertEqual(str(percent), ledger[("owner", "percent_of_conventional")]["amount_30y"])
        self.assertEqual(str(miss), ledger[("owner", "m1_miss_points")]["amount_30y"])

        matrix = MATRIX.read_text()
        statuses = re.findall(r"^\|[^|\n]*\|[^|\n]*\| (MET|PARTLY|NOT MET) \|", matrix, re.M)
        counts = Counter(statuses)
        split = f"{counts['MET']} MET / {counts['PARTLY']} PARTLY / {counts['NOT MET']} NOT MET"
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            gates = list(csv.DictReader(handle))
        self.assertEqual(len(gates), 12)
        self.assertEqual({row["status"] for row in gates}, {"unsigned"})
        with REGISTER.open(newline="") as handle:
            interface_rows = list(csv.DictReader(handle))
        self.assertEqual(len(interface_rows), 61)

        for path in (ROOT / "README.md", ROOT / "docs/engineering-status.md"):
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn(f"{percent}%", text)
                self.assertIn(f"{miss} points", text)
                self.assertIn("DOES NOT SERVE", text)
                self.assertIn(split, text)
                self.assertIn("all 12 ACMS gates", text)
                self.assertIn("unsigned", text)
                self.assertIn("61-row interface register", text)
                self.assertIn("26-row cyber acceptance matrix", text)
                self.assertIn("ACMS-G3 closes at the P0-S0 exit", text)
                self.assertIn("ACMS-G5A audits complete after the P0-S8 shakedown", text)
                self.assertNotIn("50-row", text)
    def test_review_counts(self):
        raw = {}
        for number in (1, 2, 3, 4):
            text = (ACMS / f"reviews/R{number}-" ).parent.glob(f"R{number}-*.md").__next__().read_text()
            ids = set(re.findall(rf"\bR{number}-\d{{2}}\b", text))
            raw[number] = ids
            self.assertEqual(len(ids), {1: 12, 2: 17, 3: 16, 4: 22}[number])
        self.assertEqual(sum(len(ids) for ids in raw.values()), 67)
        self.assertEqual(len(set().union(*raw.values())), 67)

        text = RESOLUTION.read_text()
        main = text[:text.index("## Counts reconciliation")]
        r4_section = text[text.index("## R4 post-v1 readiness findings"):text.index("## Accepted-gate register")]
        r1r3 = re.findall(
            r"^\| (R[1-3]-\d{2}) \| (FIXED|ACCEPTED WITH GATE|PARTIAL) \|", main, re.M
        )
        r4 = re.findall(
            r"^\| (R4-\d{2}) \| (FIXED|ACCEPTED WITH GATE|PARTIAL) \|", r4_section, re.M
        )
        self.assertEqual(len(r1r3), 45)
        self.assertEqual(len(r4), 22)
        self.assertEqual({finding for finding, _ in r1r3}, raw[1] | raw[2] | raw[3])
        self.assertEqual({finding for finding, _ in r4}, raw[4])
        self.assertEqual(len(set(finding for finding, _ in r1r3 + r4)), 67)
        states = Counter(state for _, state in r1r3 + r4)
        self.assertEqual(states["ACCEPTED WITH GATE"], 7)
        self.assertEqual(states["FIXED"], 60)
        self.assertEqual(states["PARTIAL"], 0)
        self.assertEqual(sum(states.values()), 67)

        pairs = [
            ("R1-11", "R2-05"),
            ("R2-03", "R3-04"),
            ("R1-07", "R3-02"),
            ("R2-06", "R3-10"),
            ("R2-10", "R3-01"),
        ]
        by_finding = dict(r1r3)
        for left, right in pairs:
            with self.subTest(pair=(left, right)):
                self.assertEqual(by_finding[left], by_finding[right])
        partner = {}
        for left, right in pairs:
            partner[left] = right
            partner[right] = left
        seen = set()
        distinct = Counter()
        for finding, state in r1r3:
            if finding in seen:
                continue
            group = {finding, partner.get(finding, finding)}
            seen |= group
            group_states = {value for key, value in r1r3 if key in group}
            self.assertEqual(len(group_states), 1)
            distinct[next(iter(group_states))] += 1
        self.assertEqual(distinct["FIXED"], 34)
        self.assertEqual(distinct["ACCEPTED WITH GATE"], 6)
        self.assertEqual(distinct["PARTIAL"], 0)
        self.assertEqual(sum(distinct.values()), 40)
        self.assertEqual(distinct["FIXED"] + len(r4), 56)
        self.assertEqual(distinct["FIXED"] + len(r4) + distinct["ACCEPTED WITH GATE"], 62)
        self.assertIn("67 raw finding IDs", text)
        self.assertIn("62 distinct IDs", text)
        self.assertIn("60 FIXED", text)
        self.assertIn("7 ACCEPTED WITH GATE", text)
        self.assertIn("56 FIXED", text)
        self.assertIn("6 ACCEPTED WITH GATE", text)
        self.assertIn("0 PARTIAL", text)
        self.assertIn("51-finding scope stays separate", text)

        r5 = set(re.findall(r"\bR5-\d{2}\b", text))
        self.assertEqual(len(r5), 51)
        self.assertEqual(r5 & set().union(*raw.values()), set())
        self.assertIn("51-finding", WAVE.read_text())
    def test_claims_renumbered(self):
        text = P0_PLAN.read_text()
        rows = re.findall(r"^\| (C\d+) \|", text, re.M)
        self.assertEqual(len(rows), 14)
        self.assertEqual(rows, [f"C{number}" for number in range(1, 15)])
        self.assertIn("Claims C1-C12 are P-1. C13-C14 are P0", text)
        self.assertIn("C1-C14", text)

    def test_links(self):
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
        acms = ACMS.resolve()
        for path in markdown_files():
            for number, line in enumerate(path.read_text().splitlines(), 1):
                for target in link.findall(line):
                    if target.startswith(("http", "https", "mailto", "#", "/")):
                        continue
                    relative = target.split("#")[0]
                    if not relative or "DDnn" in relative:
                        continue
                    resolved = (path.parent / relative).resolve()
                    with self.subTest(path=str(path), line=number):
                        self.assertTrue(resolved.is_relative_to(acms), f"{target} escapes packaged ACMS tree")
                        self.assertTrue(resolved.exists(), target)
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
            "| ACMS-G4C | Completion and handover | Unsigned; needs CLEAN-1 clean, CAX-signed DD05 acceptance package, fire final, CO, handover pack, twin match, dock/sensor record, brake/egress, owner acceptance | Building official, owner, CAX, licensed contractor |",
            architecture,
        )
        g5a = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        for phrase in (
            "scoped pen test", "zero open critical or high", "signed independent evidence-chain audit",
            "tenant-isolation", "retention, export and deletion audit", "independent pen-test provider",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, g5a)
        self.assertIn("sole ACMS-to-repository gate map", architecture)
        self.assertIn("| C13 |", plan)
        self.assertIn("| C14 |", plan)
        self.assertRegex(plan, r"\| C13 \|[^\n]*\| ACMS-G4C \|")
        self.assertRegex(plan, r"\| C14 \|[^\n]*\| ACMS-G5A \|")
        self.assertIn("ACMS-G5A at the P0-S8 exit", plan)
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
        self.assertIn("Signed ODD is required before V0-U starts", plan)
        self.assertIn("safety-case-v0.md", architecture)
        self.assertIn("unsigned and unvalidated", architecture)
        self.assertIn("safety-case revision signed", architecture)
        self.assertIn("PLr c is validated at ACMS-G5A before occupancy", plan)
        self.assertIn("AIC target 10 kA V0-V3, 25 kA V4", architecture)
        self.assertIn("AIC target (10 kA V0-V3, 25 kA V4)", plan)
        self.assertIn("| V4 | 90 | 60 | 66 | 40 | 480 | 300 | 20 | 756 | 1,600 kVA |", architecture)

    def test_g0f_in_next_actions(self):
        final = FINAL.read_text()
        self.assertIn("Sign ACMS-G0 before P-1", final)
        self.assertIn("then sign ACMS-G0F", final)
        self.assertIn("Issue and complete the ACMS-G0F term sheet", final)
        self.assertIn("written findings and a signed disposition", final)
        self.assertIn("TBD budget line", final)
        self.assertIn("Sign ACMS-G0", WAVE.read_text())
        self.assertIn("all ACMS gates are unsigned", WAVE.read_text())
        self.assertIn("ACMS-G0 and ACMS-G0F signatures precede P-1", V1.read_text())
        self.assertIn("V3-V4 gate acceptance is bounded TBD research scope", V1.read_text())

    def test_interface_references(self):
        with REGISTER.open(newline="") as handle:
            register_ids = {row[0] for row in csv.reader(handle)}
        for interface in re.findall(r"ACMS-IF-\d{3}[a-z]?", V1.read_text()):
            with self.subTest(interface=interface):
                self.assertIn(interface, register_ids)


    def test_safety_case_is_unsigned_concept(self):
        text = (ACMS / "system/safety-case-v0.md").read_text()
        self.assertIn("Unsigned and unvalidated", text)
        self.assertIn("No PLr or MPL is achieved", text)
        lowered = text.lower()
        for phrase in (
            "Physical barrier",
            "PLr d",
            "PLr c",
            "0.15 m margin",
            "1.35 m detection zone",
            "safety engineer",
            "security lead",
            "p0-demonstration-plan.md",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase.lower(), lowered)
        for field in ("Speed", "Load", "Surface", "Weather", "Detection"):
            with self.subTest(field=field):
                self.assertIn(f"| {field} |", text)

    def test_gate_register_complete_and_vocabulary(self):
        gate_register = ACMS / "system/gate-decision-register.csv"
        with gate_register.open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(
            rows[0],
            "gate,decision,status,evidence,required_signers,signed_by,signed_date,notes".split(","),
        )
        data = rows[1:]
        self.assertEqual(
            [row[0] for row in data],
            ["ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3", "ACMS-G4A",
             "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5", "ACMS-G6", "ACMS-G7"],
        )
        vocabulary = ("status", "unsigned", "signed", "superseded", "withdrawn")
        architecture = V1.read_text()
        for word in vocabulary:
            with self.subTest(status=word):
                self.assertIn(word, architecture)
        template = (ACMS / "templates/gate-acceptance.md").read_text()
        self.assertIn("Register update procedure", template)
        for row in data:
            with self.subTest(gate=row[0]):
                self.assertEqual(len(row), 8)
                self.assertIn(row[2], {"unsigned", "signed", "superseded", "withdrawn"})
                self.assertTrue(row[1])
                self.assertRegex(row[3], r"\S")
                self.assertRegex(row[4], r"\S")
                self.assertEqual(row[7] != "", True)
                if row[2] == "unsigned":
                    self.assertEqual(row[5], "")
                    self.assertEqual(row[6], "")
                else:
                    self.assertTrue(row[5])
                    datetime.date.fromisoformat(row[6])
                    self.assertIn("gate-acceptance", row[3])

    def test_gate_order_and_release_zone(self):
        plan = P0_PLAN.read_text()
        architecture = V1.read_text()
        stages = re.findall(r"^\| (P0-S\d[ab]?) \|", plan, re.M)
        self.assertLess(stages.index("P0-S0"), stages.index("P0-S1"))
        g3_block = plan[plan.index("| P0-S0 |"):plan.index("| P0-S1 |")]
        for phrase in (
            "machine acceptance", "identity/attestation/SBOM", "key ceremony",
            "PTP grandmaster", "evidence-schema freeze", "geotechnical report", "rail pile load",
            "privacy notice, DPA", "archive availability",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, g3_block)
        self.assertIn("signed ACMS-G3", g3_block)
        self.assertIn("no release-zone entry before it", g3_block)
        self.assertIn("P0-S1 | 17-22 | First release-zone stage", plan)
        self.assertIn("ACMS-G3 closes at the P0-S0 exit", plan)
        self.assertIn("starts only after ACMS-G3 is signed", plan)
        self.assertIn("ACMS-G2 then ACMS-G3, not circular", plan)
        self.assertIn("No release-zone entry precedes a signed ACMS-G3", architecture)
        self.assertIn("P0-S0 is outside the release zone", architecture)
        self.assertIn("earns ACMS-G3", architecture)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            g3 = next(row for row in csv.DictReader(handle) if row["gate"] == "ACMS-G3")
        self.assertIn("Closes at P0-S0 exit", g3["notes"])
        self.assertIn("no P0-S1 entry precedes a signed G3", g3["notes"])

    def test_g5a_audit_timing_and_evidence(self):
        plan = P0_PLAN.read_text()
        architecture = V1.read_text()
        s8 = next(line for line in plan.splitlines() if line.startswith("| P0-S8 |"))
        for phrase in ("AcMS-G5A audits run during the stage".replace("AcMS", "ACMS"),
                       "complete after shakedown", "signed safety-case revision", "signed ODD"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, s8)
        self.assertIn("audits are scoped before S8", plan)
        self.assertIn("complete during and after shakedown", plan)
        g5a = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        for phrase in ("run against the frozen registry", "complete after shakedown",
                       "signed only at exit", "signed safety-case revision", "signed ODD",
                       "CY-01,", "CY-04"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, g5a)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            register = next(row for row in csv.DictReader(handle) if row["gate"] == "ACMS-G5A")
        self.assertIn("run during P0-S8", register["notes"])
        self.assertIn("complete after shakedown", register["notes"])
        self.assertIn("signed only at exit", register["notes"])
        self.assertIn("safety-case-v0.md signed revision", register["evidence"])
        self.assertIn("signed ODD", register["evidence"])
        self.assertIn("re-runs at P3 exit", register["notes"])

    def test_g5a_repeat_gate_consistency(self):
        order = {gate: index for index, gate in enumerate((
            "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3",
            "ACMS-G4A", "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5",
            "ACMS-G6", "ACMS-G7",
        ))}
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        g5a_rows = []
        for line in matrix.splitlines():
            if not line.startswith("| CY-"):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            first = cells[5].split("/")[0]
            self.assertLess(order[first], order["ACMS-G7"])
            repeats = [gate.strip() for gate in cells[6].split(",")]
            for repeat in repeats:
                with self.subTest(row=cells[0], repeat=repeat):
                    self.assertGreaterEqual(order[repeat], order[first])
            if "ACMS-G5A" in repeats:
                g5a_rows.append(cells[0])
        self.assertGreaterEqual(len(g5a_rows), 12)
        exit_summary = matrix[matrix.index("## 6. Gate exit summary"):]
        g5a_line = next(line for line in exit_summary.splitlines() if line.startswith("| ACMS-G5A |"))
        for row in g5a_rows:
            with self.subTest(row=row):
                self.assertIn(row, g5a_line)
        architecture = V1.read_text()
        arch_g5a = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        for row in g5a_rows:
            with self.subTest(row=row):
                self.assertIn(row, arch_g5a)
        for row in ("CY-01", "CY-05", "CY-07", "CY-10", "CY-11", "CY-12", "CY-15", "CY-16", "CY-18", "CY-19", "CY-20", "CY-21", "CY-22"):
            with self.subTest(row=row):
                self.assertIn(row, g5a_rows)

    def test_decision_templates_are_not_fabricated(self):
        acceptance = (ACMS / "templates/gate-acceptance.md").read_text()
        term = (ACMS / "templates/finance-term-sheet.md").read_text()
        self.assertIn("unsigned template", acceptance)
        for section in ("Evidence links", "Decision", "Exceptions and waivers", "Signer and date"):
            with self.subTest(section=section):
                self.assertIn(section, acceptance)
        self.assertIn("unsigned template", term)
        self.assertIn("not a term sheet and not an offtake covenant", term)
        self.assertGreaterEqual(term.count("| TBD |"), 10)

    def test_drift_register_matches_goal_checks(self):
        with (ACMS / "goal-checks/drift-register.csv").open(newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(
            rows[0],
            "drift_id,source,requirement,evidence,status,owner,next_gate".split(","),
        )
        data = rows[1:]
        self.assertEqual(len(data), 8)
        self.assertEqual([row[0] for row in data], [f"DR-{n:02d}" for n in range(1, 9)])
        sources = Counter()
        for row in data:
            with self.subTest(drift=row[0]):
                self.assertEqual(len(row), 7)
                self.assertTrue(row[1].startswith("goal-checks/DD"))
                self.assertRegex(row[2], r"Not met")
                self.assertEqual(row[4], "open-unaccepted")
                self.assertEqual(row[5], "owner")
                self.assertRegex(row[6], r"^ACMS-G")
                sources[row[1]] += 1
        self.assertEqual(sources, Counter({
            "goal-checks/DD01.md": 3,
            "goal-checks/DD02.md": 1,
            "goal-checks/DD03.md": 1,
            "goal-checks/DD04.md": 1,
            "goal-checks/DD05.md": 1,
            "goal-checks/DD07.md": 1,
        }))
        for path in sorted((ACMS / "goal-checks").glob("DD*.md")):
            self.assertIn("INTEGRATED WITH UNRESOLVED DRIFT", path.read_text())
        for path in (ACMS / "goal-checks/README.md", ACMS / "templates/goal-check.md"):
            text = path.read_text()
            self.assertIn("INTEGRATED WITH UNRESOLVED DRIFT", text)
            self.assertIn("not owner acceptance", text)

    def test_t10_and_recovery_ledger(self):
        plan = P0_PLAN.read_text()
        architecture = V1.read_text()
        self.assertIn("T10 Two-machine closed-zone coordination and recovery", plan)
        self.assertIn("| C7 |", plan)
        self.assertRegex(plan, r"\| C7 \|[^\n]*\| T4, T10 \| ACMS-G2 \|")
        self.assertIn("ten lines, T1-T10", architecture)
        self.assertIn("Ten lines cover", WAVE.read_text())
        self.assertIn("two-machine coordination/recovery", WAVE.read_text())
        self.assertIn("T10 precedes V0-U unsupervised start", architecture)
        self.assertIn("Recovery is proven by T10", plan)
        self.assertIn("V0-U stays supervised", plan)
        self.assertIn("1,002,000", plan)
        self.assertIn("1,613,000", plan)
        self.assertIn("2,830,500", plan)
        self.assertIn("4,488,000", plan)

    def test_p0_stage_namespace_and_bands(self):
        plan = P0_PLAN.read_text()
        stages = re.findall(r"^\| (P0-S[0-9][ab]?) \| (\d+)-(\d+) \|", plan, re.M)
        self.assertEqual(
            [(stage, int(start), int(end)) for stage, start, end in stages],
            [
                ("P0-S0", 14, 17), ("P0-S1", 17, 22), ("P0-S2", 22, 28),
                ("P0-S3", 28, 34), ("P0-S4", 34, 40), ("P0-S5", 40, 46),
                ("P0-S6", 46, 50), ("P0-S7a", 50, 52), ("P0-S7b", 52, 54),
                ("P0-S8", 54, 66),
            ],
        )
        self.assertIn("P0-S7a closes", plan)
        self.assertIn("P0-S7b covers CO/handover/ACMS-G4C", plan)
        for stage in ("P0-S0", "P0-S1", "P0-S2", "P0-S3", "P0-S4", "P0-S5", "P0-S6", "P0-S7a", "P0-S7b", "P0-S8"):
            with self.subTest(stage=stage):
                self.assertIn(stage, plan)

    def test_stop_matrix_and_release_rule(self):
        architecture = V1.read_text()
        plan = P0_PLAN.read_text()
        for text in (architecture, plan):
            with self.subTest(path=len(text)):
                self.assertIn("0.3 and 0.6 m/s proxy", text)
                self.assertIn("0.83 m/s crane", text)
                self.assertIn("1.2 m/s printer", text)
                self.assertIn("1.35 m detection zone", text)
                self.assertIn("0.15 m margin", text)
                self.assertIn("caps the ODD speed below", text)
        self.assertIn("PLr d stop matrix", plan)
        self.assertIn("No achieved distance is claimed", plan)

    def test_fault_matrix_scale(self):
        plan = P0_PLAN.read_text()
        for fault in (
            "brake and holding-brake", "drive/encoder runaway", "stuck-open valve",
            "shutter actuator", "BMS thermal faults",
        ):
            with self.subTest(fault=fault):
                self.assertIn(fault, plan)
        self.assertIn("at least one brake test and one valve test are at machine level", plan.lower())
        self.assertIn("Minimum 10 seeded faults per family", plan)
        self.assertIn("at least 160 family-balanced faults", plan)
        self.assertIn("0.9 per task family and at or above 0.9 aggregate", plan)

    def test_access_ids_resolve(self):
        text = V1.read_text()
        for number in range(11, 16):
            with self.subTest(access=number):
                self.assertIn(f"| ACC-0{number} |", text)
        self.assertIn("DD06-ACC-001..010 stay historical", text)
        self.assertIn("DD06 errata", text)
        dd06 = (ACMS / "deep-dives/06-autonomous-maintenance-and-repair.md").read_text()
        self.assertIn("ACC-011..015", dd06)

    def test_k13_and_synthesis_errata(self):
        architecture = V1.read_text()
        self.assertIn("| K13 | Buffer starvation |", architecture)
        self.assertIn("line-side task wait machine-minutes", architecture)
        self.assertIn("insufficient data is a hold", architecture)
        self.assertIn("buffer starvation K13 exceeds 5%", architecture)
        synthesis = (ACMS / "system/synthesis-log.md").read_text()
        self.assertIn("ACMS-IF-001..058 with letter suffixes and 61 rows", synthesis)
        self.assertIn("1.30 m M2 diagonal", synthesis)
        self.assertIn("DD10 is historical/superseded by T2", synthesis)
        self.assertIn("DD13 is historical/superseded by T1", synthesis)
        self.assertIn("DD12 and DD14 remain later-phase work", synthesis)

    def test_traceability_ranges_and_conflict_mapping(self):
        text = V1.read_text()
        self.assertIn("R5-01..51", text)
        self.assertIn("R5-49 index and link work", text)
        self.assertNotIn("R5-01..50", text)
        line = next(line for line in text.splitlines() if line.startswith("Review dispositions:"))
        for phrase in (
            "C-11 robotic coupling", "C-15 6 t pod", "C-16 312 mm wall arithmetic",
            "C-17 132 net/150 gross", "C-18 corrected ledger values",
            "C-19 ACMS gate and ACMS-IF IDs", "C-20 125 m2 gross", "C-21 1.35 m pinch",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, line)
        for conflict, phrase in (
            ("C-11", "Robotic target; manual only as P0 fallback"),
            ("C-15", "Pod is a set-once shell; plant stays cartridge-scale"),
            ("C-16", "312 mm: 250 mm shell"),
        ):
            with self.subTest(conflict=conflict):
                row = next(line for line in (ACMS / "system/synthesis-log.md").read_text().splitlines() if line.startswith(f"| {conflict} |"))
                self.assertIn(phrase, row)

    def test_publication_limitation_note(self):
        text = RESOLUTION.read_text()
        self.assertIn("**Publication limitation (2026-12-12):**", text)
        self.assertIn("resolve publicly only after a ref containing `c23d1b6` is pushed", text)
        self.assertIn("publication does not authorize construction, sign gates, or update the default branch", text)
        self.assertNotIn("remains a later step", text)
        self.assertIn("regenerated and check clean", text)
        self.assertIn("separate from R5-14", text)
        self.assertIn("code paths instead", text)

    def test_all_gates_unsigned_wording(self):
        for path in (V1, WAVE, FINAL, PROJECT_README, ROOT / "docs/validation-and-release.md"):
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn("unsigned", text)
        self.assertIn("gate-decision-register.csv", V1.read_text())
        self.assertIn("gate-decision-register.csv", PROJECT_README.read_text())
        self.assertIn("safety-case-v0.md", PROJECT_README.read_text())


    def test_evidence_schema_design(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        fields = (
            "schema_version", "schema_floor", "record_id", "record_class",
            "event_class", "task_id", "task_registry_id", "task_registry_version",
            "registry_freeze_receipt", "project_id", "site_id", "house_id",
            "fixture_id", "phase", "zone", "asset_serial", "run_id", "attempt",
            "session_id", "firmware_hash", "configuration_hash", "producer_attestation",
            "event_utc", "ingest_sequence", "time_source", "time_authority_id",
            "time_attestation", "clock_skew_ms", "skew_uncertainty_ms", "pose",
            "pose_covariance", "instrument_id", "instrument_calibration_id",
            "raw_content_uri", "media_type", "byte_size", "manifest_id",
            "manifest_hash", "manifest_uri", "manifest_entry", "operator_ref",
            "house_ref", "robot_id", "part_lot", "measured_value", "unit",
            "tolerance", "verdict", "ncr_link", "incident_id", "previous_hash",
            "chain_id", "chain_position", "producer_signature", "retention_class",
            "record_hash", "ingest_receipt",
        )
        for field in fields:
            with self.subTest(field=field):
                self.assertIn(f"`{field}`", text)
        for field in (
            "subject_record_hash", "subject_payload_hash", "witness_role",
            "witness_identity", "witness_device", "witness_key_id",
            "witness_key_version", "witnessed_utc", "supersedes_witness_ack_hash",
            "command_payload_hash", "command_signature", "lease_token_hash",
            "command_utc", "command_verdict", "resolution_chain_position",
            "buffer_threshold", "task_wait_cause", "interval_record_count",
            "validator_manifest_hash", "generated_utc", "report_id", "report_version",
        ):
            with self.subTest(structural_field=field):
                self.assertIn(f"`{field}`", text)
        for event_class in (
            "released", "start", "progress", "heartbeat", "fail", "abort",
            "complete", "cancelled",
        ):
            with self.subTest(event_class=event_class):
                self.assertIn(f"`{event_class}`", text)
        excluded_line = next(line for line in text.splitlines() if "The excluded keys are exactly" in line)
        self.assertIn("`payload_hash`, `producer_signature`, `ingest_receipt`, `head_signature` and `record_hash`", excluded_line)
        self.assertNotIn("`witness_signature`", excluded_line)
        self.assertIn("`record_hash` is SHA-256 over the fixed canonical producer-plus-ingest set", text)
        self.assertIn("No witness acknowledgement is hashed into the base record", text)
        self.assertIn("no circularity", text)
        self.assertIn("`time_source` is `ptp`, `attested_bench`, `authenticated`, `ntp` or `local`", text)
        self.assertIn("subject `record_hash` exists before the acknowledgement", text)
        self.assertIn("`pending_witness` until its required acknowledgement is valid and head-covered", text)
        self.assertIn("`witnessed_utc` must be within **5 minutes**", text)
        for phrase in (
            "RFC 8785 canonical bytes", "attestation_identity", "attestation_nonce",
            "witness must use a different role and key", "safety-engineer",
            "security-lead", "CAX", "independent reviewer",
            "Cancellation is an event, never a deletion", "replaces_task_id",
            "prior_terminal_hash", "cancel_authority", "abort_authority",
            "(chain_id, chain_position)", "fork_resolution", "orphan",
            "prior_head_hash", "head_sequence", "15 minutes", "untrusted_time",
            "schema_below_floor", "release_without_registry_line",
            "registry_line_without_release", "freeze_hash", "source documents",
            "validator_id", "validator_version", "validator_hash",
            "estimates validator error", "full set", "pending_witness",
            "state close is never a task terminal", "ACMS-K12-<phase>-<nnn>",
            "Late and substituted acknowledgements are required test cases",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in ("PTP grandmaster", "50 ms", "NTP is flagged", "Local time is non-counting", "clock_change"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in ("off-host WORM", "per class", "No local eviction", "object-locked", "missing receipt"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertIn("ACMS-EV-3.0", text)
        self.assertNotIn("| `schema_floor` |", text)
        self.assertIn("validator and gate-pack property", text)
        self.assertIn("not writer-selected", text)
        for gate in ("ACMS-G3", "ACMS-G4B", "ACMS-G5A", "ACMS-G7"):
            with self.subTest(gate=gate):
                self.assertIn(gate, text)

    def test_hash_order_manifest_and_witness_structure(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        section = text[text.index("## 1. Record envelope"):text.index("## 2. Applicability matrix")]
        ordered = [
            "The producer computes `payload_hash` over it and signs it.",
            "signs them in `ingest_receipt` against the subject payload and producer hash",
            "computes `record_hash`",
            "`record_hash` is SHA-256 over the fixed canonical producer-plus-ingest set",
        ]
        positions = [section.index(item) for item in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("every producer payload key, `payload_hash`, `producer_signature`, and every `ingest_receipt` value", section)
        self.assertIn("A gate-relevant subject stays `pending_witness` until its required acknowledgement is valid and is itself covered by a signed head.", section)
        manifest = text[text.index("## 9. Raw files"):text.index("## 10. Trusted time")]
        self.assertIn("lists only file identities, byte sizes and content hashes", manifest)
        self.assertIn("it does **not** contain `record_hash`", manifest)
        self.assertIn("binds the record content manifests, the `record_hash` values and the signed heads", manifest)
        ack = text[text.index("## 6. Signatures"):text.index("## 7. Validation")]
        for role in (
            "CAX or independent-reviewer", "safety-engineer or competent-person",
            "security-lead or duty-security", "human only", "independent laboratory witness",
            "owner or CAX authority and an independent-reviewer", "data-custodian",
            "security-lead",
        ):
            with self.subTest(role=role):
                self.assertIn(role, ack)

    def test_retention_map_exact_for_core_classes(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        section = text[text.index("## 2. Applicability matrix"):text.index("**`runtime_state` subtype subsets.**")]
        rows = {}
        for line in section.splitlines():
            if line.startswith("| `") and "record_class" not in line:
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows[cells[0].strip("`")] = cells
        expected = {
            "safety_event": "ACMS-RET-SAF",
            "security_event": "ACMS-RET-SEC",
            "incident": "ACMS-RET-INC",
            "as_built": "ACMS-RET-LIFE",
            "ncr": "ACMS-RET-LIFE",
            "task_lifecycle": "ACMS-RET-LIFE",
            "buffer_threshold": "ACMS-RET-LIFE",
            "task_wait": "ACMS-RET-LIFE",
            "witness_ack": "ACMS-RET-LIFE",
            "access_log": "ACMS-RET-ACC",
        }
        self.assertEqual(len(rows["access_log"]), 6)
        self.assertIn("Data-access / ACMS-RET-SEC", rows["access_log"][5])
        for record_class, token in expected.items():
            with self.subTest(record_class=record_class):
                self.assertIn(token, rows[record_class][5])
        data = (ACMS / "system/data-policy.md").read_text()
        for retention in ("ACMS-RET-LIFE", "ACMS-RET-SAF", "ACMS-RET-SEC", "ACMS-RET-INC", "ACMS-RET-60"):
            with self.subTest(retention=retention):
                self.assertIn(retention, data[data.index("**Turnover rule.**"):data.index("**Escrow gate:**")])

    def test_data_policy_retention_map_exact(self):
        text = (ACMS / "system/data-policy.md").read_text()
        section = text[text.index("| Class | Schema |"):text.index("`D1` is raw")]
        rows = {}
        for line in section.splitlines():
            if line.startswith("|") and not line.startswith("|---"):
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows[cells[0]] = cells
        expected = {
            "Safety-event": "ACMS-RET-SAF",
            "Security-event": "ACMS-RET-SEC",
            "Incident": "ACMS-RET-INC",
            "As-built": "ACMS-RET-LIFE",
            "NCR": "ACMS-RET-LIFE",
            "Task-trace": "ACMS-RET-LIFE",
            "Cost / KPI": "ACMS-RET-60",
            "Machine-health": "ACMS-RET-LIFE",
        }
        for data_class, token in expected.items():
            with self.subTest(data_class=data_class):
                self.assertIn(token, rows[data_class][7])
        self.assertIn("raw 90 days after acceptance", rows["Build-imaging"][7])
        self.assertIn("ACMS-RET-LIFE for hashes and manifests", rows["Build-imaging"][7])
        self.assertIn("ACMS-RET-LIFE for hashes and manifests", rows["Build-imaging"][7])
        self.assertIn("ACMS-RET-INV", rows["Cost / KPI"][7])

    def test_witness_eligible_roles_and_common_profiles(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        section = text[text.index("## 2. Applicability matrix"):text.index("**`runtime_state` subtype subsets.**")]
        rows = {}
        for line in section.splitlines():
            if line.startswith("| `") and "record_class" not in line:
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows[cells[0].strip("`")] = cells
        expected = {
            "receipt": "security-lead or data-custodian",
            "registry_frozen": "owner or CAX authority and independent-reviewer",
            "fork_resolution": "independent-reviewer or security-lead",
            "ncr": "CAX or independent-reviewer",
            "as_built": "CAX or independent-reviewer",
            "manifest": "security-lead or data-custodian",
            "runtime_state": "safety-engineer or competent-person",
            "zone_state": "safety-engineer or competent-person",
        }
        for record_class, phrase in expected.items():
            with self.subTest(record_class=record_class):
                self.assertIn(phrase, rows[record_class][4])
        self.assertIn("`human` on injury, near miss or containment", rows["safety_event"][4])
        self.assertIn("`human` on containment", rows["security_event"][4])
        profiles = text[text.index("**Common profiles.**"):text.index("**Witness column.**")]
        for field in (
            "producer_attestation", "time_authority_id", "time_attestation",
            "firmware_hash", "configuration_hash", "asset_serial", "house_id",
            "house_ref", "fixture_id", "operator_ref", "raw_content_uri",
            "media_type", "byte_size", "instrument_id", "instrument_calibration_id",
            "measured_value", "unit", "tolerance",
        ):
            with self.subTest(field=field):
                self.assertIn(f"`{field}`", profiles)

    def test_data_policy_classes_and_retention(self):
        text = (ACMS / "system/data-policy.md").read_text()
        classes = (
            "Presence", "Access (physical)", "Energy", "Maintenance", "As-built", "NCR",
            "Machine-health", "Task-trace", "Safety-event", "Security-event",
            "Build-imaging", "Pseudonym map", "Cost / KPI",
        )
        for data_class in classes:
            with self.subTest(data_class=data_class):
                self.assertIsNotNone(re.search(rf"^\| {re.escape(data_class)} \|", text, re.M))
        for phrase in (
            "Raw 30 days", "90 days at 1 minute", "15-minute rollup",
            "Life of structure or legal hold", "machine log life of structure; raw 90 days",
            "60 years or life of structure", "raw 90 days after acceptance",
            "90 days or earlier", "legal hold > DSAR > baseline retention",
            "crypto-shredded", "tombstone", "receipt, delivery and execution timestamps",
            "Aggregate, non-identifying evidence may be retained",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in ("one VLAN, one VRF", "mTLS", "guest VLAN", "tenant isolation"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in ("45 days", "25 percent headroom", "80 percent", "bounded", "gap or drop", "never silently discarded", "30-day stale CRL"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in ("UTF-8", "RFC 4180", "apostrophe", "faces", "plates", "neighbouring property", "redaction"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertIn("archive region", text)
        self.assertIn("DPA", text)
        self.assertIn("egress allowlist", text)
        self.assertIn("Before the first imaging or capture", text)
        self.assertIn("ACMS-RET-60", text)
        self.assertIn("ACMS-RET-INV", text)
        self.assertIn("at least a 24-hour bucket", text)
        self.assertIn("at least 5 dwellings", text)
        self.assertIn("Grant expiry is enforced in the IdP", text)
        self.assertIn("security incident", text)
        self.assertIn("separate custody", text)
        self.assertIn("independent escrow", text)
        self.assertIn("re-wrap", text)
        self.assertIn("Crypto-shred rule", text)
        self.assertIn("per-class archive receipt", text)
        self.assertIn("ACMS-G5A re-run at P3 exit", text)

    def test_incident_response_plan(self):
        text = (ACMS / "system/incident-response-plan.md").read_text()
        for phrase in ("**S1**", "**S2**", "**S3**", "unprotected entry", "credential", "IdP expiry"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in (
            "ACMS-INC-<YYYYMMDD>-<nnn>", "60 minutes of safety and control streams",
            "24 hours of event logs", "chain-of-custody", "legal-hold", "legal_hold_scope",
            "At or before **24 hours**", "Immediately** for S1", "written follow-up at or before **72 hours**", "at or before **1 hour** for S1",
            "contain before recover", "10 working days", "annual tabletop",
            "ACMS-G5A", "ACMS-IF-044", "watchdog", "runtime_state",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertIn("independent append-only/WORM archive", text)

    def test_cyber_acceptance_matrix(self):
        architecture = V1.read_text()
        text = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        threats = re.findall(r"^\| ([^|\n]+) \| [^|\n]+ \| CY-\d{2} \| ACMS-G", architecture, re.M)
        self.assertEqual(len(threats), 21)
        header = "ID | Threat or area | Control or test | Scope | Objective pass criterion | First gate | Repeat gate | Owner | Evidence artifact"
        for column in header.split(" | "):
            with self.subTest(column=column):
                self.assertIn(column, text)
        rows = [line for line in text.splitlines() if line.startswith("| CY-")]
        self.assertEqual(len(rows), 26)
        valid_gates = {
            "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3",
            "ACMS-G4A", "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5",
            "ACMS-G6", "ACMS-G7",
        }
        matrix_threats = set()
        for line in rows:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            with self.subTest(row=cells[0]):
                self.assertEqual(len(cells), 9)
                self.assertTrue(cells[2] and cells[3] and cells[4] and cells[7] and cells[8])
                matrix_threats.add(cells[1])
                for gate in re.split(r"[/,]\s*", cells[5]) + re.split(r"[/,]\s*", cells[6]):
                    self.assertIn(gate, valid_gates)
        for threat in threats:
            with self.subTest(threat=threat):
                self.assertIn(threat, matrix_threats)
        for phrase in (
            "before first release-zone entry", "secure boot and attestation",
            "firmware hash and SBOM", "signing-key ceremony", "vendor-account hard-TTL",
            "Zero open critical or high findings", "time-bound signed waiver",
            "signed independent evidence-chain audit", "monotonic counter", "nextUpdate",
            "reject", "30 days stale", "local control continues",
            "30-year support contract", "year-10 controller replacement",
            "named at ACMS-G3", "reproducible build", "ACMS-G7",
            "hard TTL independent of session close", "one-time vault credential",
            "build OT into every dwelling", "dwelling to dwelling",
            "recomputed valid hash chain", "task terminal", "watchdog",
            "missing witness acknowledgement", "P3 re-run",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_power_reserve_arithmetic(self):
        text = V1.read_text()
        header = next(line for line in text.splitlines() if line.startswith("| Variant | Essential kW"))
        self.assertIn("Reserve 4 h kWh", header)
        self.assertIn("Buffer total kWh", header)
        start = text.index(header)
        rows = []
        for line in text[start:].splitlines():
            if re.match(r"\| V\d", line):
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                if cells[0] != "Variant":
                    rows.append(cells)
            elif rows and not line.startswith("|"):
                break
        self.assertEqual(len(rows), 5)
        totals = {}
        for cells in rows:
            variant = cells[0]
            essential, nameplate, derated = (int(cells[1]), int(cells[2]), int(cells[3]))
            percent = int(cells[4].rstrip("%"))
            reserve, shave_kw, shave_kwh, total = (int(cells[5].replace(',', '')), int(cells[6]), int(cells[7]), int(cells[8].replace(',', '')))
            with self.subTest(variant=variant):
                self.assertEqual(derated, int(nameplate * 0.8))
                self.assertLessEqual(essential, int(derated * 0.8))
                self.assertEqual(percent, round(essential / derated * 100))
                self.assertEqual(reserve, essential * 4)
                self.assertEqual(shave_kwh, shave_kw * 2)
                self.assertEqual(total, reserve + shave_kwh)
            totals[variant] = total
        table = text[text.index("| Variant | Print |"):text.index("| Variant | Essential kW")]
        for variant, total in totals.items():
            row = next(line for line in table.splitlines() if line.startswith(f"| {variant} |"))
            with self.subTest(variant=variant):
                self.assertIn(f"{total:,} kWh", row)
        self.assertIn("separate shave bank", text)
        self.assertIn("reserve floor stays untouched", text)
        self.assertIn("80 percent of the site-derated continuous rating", text)
        g4a = next(line for line in text.splitlines() if line.startswith("| ACMS-G4A |"))
        self.assertIn("loaded generator/transfer/shed test", g4a)
        self.assertIn("measured site-derated continuous capacity", text)
        self.assertNotIn("| V0 | 90 | 100 |", text)
        self.assertNotIn("| V4 | 280 | 300 |", text)

    def test_stop_release_conjunction_and_clearance(self):
        for text in (V1.read_text(), P0_PLAN.read_text()):
            with self.subTest(target=len(text)):
                self.assertIn(
                    "measured response at or below 100 ms **and** measured stop distance inside the 1.35 m detection zone",
                    text,
                )
                self.assertIn("0.15 m margin", text)
        architecture = V1.read_text()
        self.assertIn("M2 turns only at 1.80 m nodes", architecture)
        self.assertIn("A parked M2 is 0.70 m wide, so clear width beside it at 1.80 m is 1.10 m.", architecture)
        self.assertIn("1.30 m M2 diagonal", architecture)
        self.assertIn("50 mm margin over the 1.30 m M2 diagonal", (ACMS / "system/safety-case-v0.md").read_text())
        self.assertEqual(1800 - 1100, 700)
        self.assertEqual(1300 + 50, 1350)
        self.assertIn("robot-only terminal is 900 mm", architecture)
        self.assertNotIn("robot-only terminal is 1.00 m", architecture)

    def test_frozen_registry_and_validator_fields(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("owner or CAX authority and an independent reviewer", text)
        self.assertIn("room, programme and BOM source documents", text)
        self.assertIn("trusted timestamp", text)
        self.assertIn("HSM signature and a WORM receipt", text)
        self.assertIn("Every `released` record cites `registry_freeze_receipt`", text)
        self.assertIn("runs over the **full set**", text)
        self.assertIn("estimates validator error", text)
        self.assertIn("cancellation rate", text)
        self.assertIn("above 10 percent", text)
        kpi = (ACMS / "system/kpi-protocol.md").read_text()
        self.assertIn("records its identity, version, hash and `schema_floor`", kpi)
        self.assertIn("two directions", kpi)
        self.assertIn("cancelled / released per phase", kpi)
        self.assertIn("above 10 percent", kpi)
        plan = P0_PLAN.read_text()
        self.assertIn("registry freeze receipt", plan)
        self.assertIn("estimates validator error", plan)

    def test_interface_boundary_rows_and_ownership(self):
        with REGISTER.open(newline="") as handle:
            rows = {row["interface_id"]: row for row in csv.DictReader(handle)}
        for new_id, from_actor, to_actor in (
            ("ACMS-IF-048", "time-authority", "evidence-service"),
            ("ACMS-IF-049", "evidence-service", "worm-archive"),
            ("ACMS-IF-050", "worm-archive", "owner-archive"),
            ("ACMS-IF-053", "owner", "worker"),
            ("ACMS-IF-054", "owner", "adjacent-occupier"),
            ("ACMS-IF-055", "vendor", "fleet"),
            ("ACMS-IF-056", "vendor", "update-server"),
            ("ACMS-IF-057", "time-authority", "machine"),
            ("ACMS-IF-058", "orchestrator", "evidence-service"),
        ):
            with self.subTest(interface=new_id):
                self.assertEqual(rows[new_id]["from_actor"], from_actor)
                self.assertEqual(rows[new_id]["to_actor"], to_actor)
                self.assertEqual(rows[new_id]["status"], "gate")
                self.assertTrue(rows[new_id]["evidence_artifact"])
        self.assertNotEqual(rows["ACMS-IF-017"]["from_actor"], "orchestrator")
        self.assertEqual(rows["ACMS-IF-017"]["from_actor"], "evidence-service")
        for interface in ("ACMS-IF-016", "ACMS-IF-038", "ACMS-IF-044", "ACMS-IF-047", "ACMS-IF-048", "ACMS-IF-049", "ACMS-IF-050", "ACMS-IF-055", "ACMS-IF-056", "ACMS-IF-057", "ACMS-IF-058"):
            with self.subTest(interface=interface):
                self.assertEqual(rows[interface]["owner"], "security-lead" if interface != "ACMS-IF-017" else "independent-evidence-auditor")
        for interface in ("ACMS-IF-041", "ACMS-IF-053", "ACMS-IF-054"):
            with self.subTest(privacy=interface):
                self.assertEqual(rows[interface]["owner"], "privacy-lead")
        self.assertEqual(rows["ACMS-IF-016"]["owner"], "security-lead")
        self.assertIn("controller-recompute", rows["ACMS-IF-016"]["key_parameter"])
        self.assertEqual(rows["ACMS-IF-057"]["verification_gate"], "ACMS-G2/ACMS-G3/ACMS-G4B/ACMS-G5A")
        for interface in ("ACMS-IF-055", "ACMS-IF-056"):
            self.assertEqual(rows[interface]["verification_gate"], "ACMS-G3/ACMS-G4B/ACMS-G5A")
        design = (ACMS / "system/interface-register.md").read_text()
        self.assertIn("The current count is 61.", design)
        self.assertIn("ACMS-IF-048..058", design)
        self.assertIn("ACMS-IF-016, 038, 044, 047-050, 055-058", design)
        self.assertIn("ACMS-IF-041, 053, 054", design)
        self.assertIn("evidence output leaves the evidence service, not the planner", design)

    def test_p1_bench_freeze_and_attested_time(self):
        schema = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("P-1 bench registry is distinct from the P0 task registry", schema)
        self.assertIn("frozen with a signed receipt at P-1 entry before the T1 release", schema)
        self.assertIn("admitted only for P-1 and ACMS-G2", schema)
        self.assertIn("non-counting from ACMS-G3 onward", schema)
        architecture = V1.read_text()
        g2 = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G2 |"))
        self.assertIn("distinct P-1 bench registry frozen with a signed receipt at P-1 entry before T1", g2)
        self.assertIn("attested_bench", g2)
        g3 = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G3 |"))
        self.assertIn("distinct initial P0 task registry", g3)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            gates = {row["gate"]: row for row in csv.DictReader(handle)}
        self.assertIn("P-1 bench registry", gates["ACMS-G2"]["evidence"])
        self.assertIn("attested_bench", gates["ACMS-G2"]["evidence"])
        self.assertIn("distinct initial P0 registry freeze receipt", gates["ACMS-G3"]["evidence"])
        self.assertIn("ACMS-IF-053/054", gates["ACMS-G3"]["evidence"])
        self.assertIn("ACMS-IF-053/054 notice audit", gates["ACMS-G4B"]["evidence"])
        with REGISTER.open(newline="") as handle:
            rows = {row["interface_id"]: row for row in csv.DictReader(handle)}
        self.assertEqual(rows["ACMS-IF-057"]["verification_gate"].split("/")[0], "ACMS-G2")
        self.assertIn("attested-bench", rows["ACMS-IF-057"]["key_parameter"])

    def test_if052_validator_manifest_on_g4b_and_g5a(self):
        schema = (ACMS / "system/evidence-schema.md").read_text()
        g4b = next(line for line in schema.splitlines() if line.startswith("- **ACMS-G4B:**"))
        self.assertIn("full-set validator manifest", g4b)
        self.assertIn("schema-floor check", g4b)
        architecture = V1.read_text()
        arch_g4b = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G4B |"))
        arch_g5a = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        self.assertIn("independent full-set validator manifest", arch_g4b)
        self.assertIn("schema-floor check", arch_g4b)
        self.assertIn("schema-floor check repeated", arch_g5a)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            gates = {row["gate"]: row for row in csv.DictReader(handle)}
        self.assertIn("full-set validator manifest", gates["ACMS-G4B"]["evidence"])
        self.assertIn("schema-floor check", gates["ACMS-G4B"]["evidence"])
        self.assertIn("schema-floor check repeated", gates["ACMS-G5A"]["evidence"])
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        matrix_g4b = next(line for line in matrix.splitlines() if line.startswith("| ACMS-G4B |"))
        self.assertIn("full-set validator manifest", matrix_g4b)
        with REGISTER.open(newline="") as handle:
            row = next(row for row in csv.DictReader(handle) if row["interface_id"] == "ACMS-IF-052")
        self.assertEqual(row["verification_gate"].split("/")[0], "ACMS-G4B")

    def test_g5a_repeat_list_matches_matrix_everywhere(self):
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        g5a = {
            line.split("|")[1].strip()
            for line in matrix.splitlines()
            if line.startswith("| CY-") and "ACMS-G5A" in line.split("|")[7]
        }
        self.assertEqual(len(g5a), 21)
        for number in ("CY-02", "CY-03", "CY-04", "CY-09", "CY-17", "CY-23", "CY-24", "CY-25"):
            with self.subTest(row=number):
                self.assertIn(number, g5a)
        architecture = V1.read_text()
        arch_row = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        self.assertEqual(set(re.findall(r"CY-\d{2}", arch_row)), g5a)
        binding = next(line for line in architecture.splitlines() if line.startswith("**Gate binding.**"))
        self.assertIn(
            "All ACMS-G5A repeat rows in [cyber-acceptance-matrix.md](cyber-acceptance-matrix.md) repeat at ACMS-G5A.",
            binding,
        )
        self.assertNotIn("CY-01, CY-05", binding)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            gate_row = next(row for row in csv.DictReader(handle) if row["gate"] == "ACMS-G5A")
        self.assertEqual(set(re.findall(r"CY-\d{2}", gate_row["evidence"])), g5a)

    def test_head_cadence_and_k12_report_identity(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("active in an interval when at least one record was committed since its prior head", text)
        self.assertIn("closing head at every task terminal and at every shift and day boundary", text)
        self.assertIn("A quiet chain still emits an empty head", text)
        self.assertIn("`interval_record_count` is 0", text)
        self.assertIn("repeated `head_hash` at the same or lower `head_sequence`", text)
        for field in ("`report_id`", "`report_version`", "`generated_utc`", "`validator_manifest_hash`", "`retention_class` ACMS-RET-LIFE"):
            with self.subTest(field=field):
                self.assertIn(field, text)
        self.assertIn("ACMS-K12-<phase>-<nnn>", text)
        self.assertIn("report without identity or manifest hash is `insufficient_data`", text)

    def test_buffer_split_and_fork_resolution_fields(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        section = text[text.index("## 2. Applicability matrix"):text.index("**`runtime_state` subtype subsets.**")]
        rows = {}
        for line in section.splitlines():
            if line.startswith("| `") and "record_class" not in line:
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows[cells[0].strip("`")] = cells
        rows = {key.strip("`"): cells for key, cells in rows.items()}
        self.assertIn("buffer_threshold", rows)
        self.assertIn("task_wait", rows)
        self.assertNotIn("buffer_state", rows)
        self.assertNotIn("task_wait_start_utc", rows["buffer_threshold"][3])
        self.assertEqual(
            {cell.strip().strip("`") for cell in rows["task_wait"][1].split(",")},
            {"open", "close"},
        )
        self.assertIn("`task_wait_id`", rows["task_wait"][3])
        self.assertIn("`task_id`", rows["task_wait"][3])
        self.assertIn("`task_wait_start_utc`", rows["task_wait"][3])
        self.assertIn("`task_wait_end_utc`", rows["task_wait"][3])
        self.assertIn("`closes_wait_record_hash`", rows["task_wait"][3])
        buffer_prose = text[text.index("**Buffer configuration and split.**"):text.index("## 3. Valid task order")]
        self.assertIn("keyed by `task_wait_id` and `task_id`", buffer_prose)
        self.assertIn("mandatory `task_wait_end_utc`", buffer_prose)
        self.assertIn("`closes_wait_record_hash`", buffer_prose)
        self.assertIn("never merged or rewritten", buffer_prose)
        fork = rows["fork_resolution"][3]
        self.assertIn("`resolution_chain_position`", fork)
        chain = text[text.index("## 5. Chains, heads, receipts and forks"):text.index("## 6. Signatures")]
        self.assertIn("first new record on the surviving branch", chain)
        self.assertIn("sets `previous_hash` to the surviving head", chain)
        self.assertIn("losing branch stays frozen", chain)
        self.assertIn("`resolution_chain_position`", chain)

    def test_command_verification_and_escrow_sequence(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("A verifier recomputes `command_payload_hash`, the envelope signature, the lease token and the controller verdict", text)
        self.assertIn("a logged `accept` alone is not evidence", text)
        data = (ACMS / "system/data-policy.md").read_text()
        self.assertIn("ACMS-G3 establishes a named escrow agent and the release conditions", data)
        self.assertIn("ACMS-G4B and ACMS-G5A revalidate escrow and restore", data)
        self.assertIn("survive tenancy end", data)
        architecture = V1.read_text()
        g3 = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G3 |"))
        self.assertIn("named escrow agent with written release conditions", g3)
        self.assertIn("first infrastructure/class-evidence key restore proof", g3)
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        g3_line = next(line for line in matrix.splitlines() if line.startswith("- **ACMS-G3"))
        self.assertIn("named escrow agent with written release conditions", g3_line)
        self.assertIn("first infrastructure/class-evidence key restore proof", g3_line)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            gates = {row["gate"]: row for row in csv.DictReader(handle)}
        self.assertIn("named escrow agent", gates["ACMS-G3"]["evidence"])
        self.assertIn("escrow and key-restore revalidation", gates["ACMS-G4B"]["evidence"])

    def test_per_dwelling_ot_tests(self):
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        cy05 = next(line for line in matrix.splitlines() if line.startswith("| CY-05 |"))
        cy18 = next(line for line in matrix.splitlines() if line.startswith("| CY-18 |"))
        cy22 = next(line for line in matrix.splitlines() if line.startswith("| CY-22 |"))
        for row in (cy05, cy18, cy22):
            with self.subTest(row=row.split("|")[1]):
                self.assertIn("P3", row)
        self.assertIn("build OT into every dwelling", cy05)
        self.assertIn("dwelling to dwelling", cy05)
        for phrase in ("tenancy turnover", "export, delete, revoke, re-wrap"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, cy18)
        data = (ACMS / "system/data-policy.md").read_text()
        self.assertIn("Move-out produces a full export", data)
        self.assertIn("re-wraps keys", data)
        self.assertIn("V4 apartment-pair", data)
        self.assertIn("P3 exit before V4 occupancy", data)

    def test_update_safe_state(self):
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        cy03 = next(line for line in matrix.splitlines() if line.startswith("| CY-03 |"))
        cy26 = next(line for line in matrix.splitlines() if line.startswith("| CY-26 |"))
        for row in (cy03, cy26):
            with self.subTest(row=row.split("|")[1]):
                self.assertIn("task terminal", row)
                self.assertIn("safe state", row)
                self.assertIn("watchdog", row)
        incident = (ACMS / "system/incident-response-plan.md").read_text()
        self.assertIn("task terminal", incident)
        self.assertIn("independent watchdog", incident)
        architecture = V1.read_text()
        self.assertIn("update begins only at a task terminal", architecture)
        self.assertIn("independent watchdog supervises the flash", architecture)

    def test_privacy_notice_and_archive_before_capture(self):
        data = (ACMS / "system/data-policy.md").read_text()
        self.assertIn("Before the first imaging or capture (P0-S0", data)
        self.assertIn("privacy notice issued", data)
        self.assertIn("archive availability", data)
        plan = P0_PLAN.read_text()
        s0 = next(line for line in plan.splitlines() if line.startswith("| P0-S0 |"))
        self.assertIn("privacy notice, DPA", s0)
        self.assertIn("archive availability", s0)
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        cy19 = next(line for line in matrix.splitlines() if line.startswith("| CY-19 |"))
        self.assertIn("ACMS-G3", cy19)
        self.assertIn("before first capture", cy19)
        self.assertIn("grant expiry enforced", cy19)

    def test_kpi_definitions_and_completeness(self):
        text = (ACMS / "system/kpi-protocol.md").read_text()
        for phrase in (
            "productive machine time", "available scheduled machine time",
            "scheduled maintenance", "planned swap", "weather inside the ODD",
            "failed update", "security containment", "nearest-rank p95",
            "cancelled swaps", "build boundary", "house service and export",
            "frozen registry", "100% means every released task",
            "1 percent or 30 tasks per house and phase, whichever is greater",
            "Safety, security and incident records", "deterministic seed", "risk-stratified",
            "independent auditor", "calibration", "Time skew", "Trusted time", "Gap", "Duplicate", "Outlier",
            "not** sampled at 1 percent indiscriminately",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertIn("| Data class | Threshold | Check |", text)
        for data_class in ("Safety, security and incident records", "Released task chains (K12)", "Machine-health", "Energy and build meter intervals"):
            with self.subTest(data_class=data_class):
                self.assertIn(data_class, text)
        record_row = next(line for line in text.splitlines() if line.startswith("| Safety, security and incident records |"))
        self.assertIn("`close`", record_row)
        self.assertIn("head-covered witness acknowledgement", record_row)
        self.assertIn("pre/post stream", record_row)
        self.assertIn("`close_verification`", record_row)
        self.assertIn("`custody_ref`", record_row)
        self.assertIn("`notification_state`", record_row)
        self.assertIn("only on `task_lifecycle`", record_row)
        self.assertNotIn("Every opened record has a terminal", record_row)

    def test_attested_bench_exception_boundary(self):
        kpi = (ACMS / "system/kpi-protocol.md").read_text()
        check = next(line for line in kpi.splitlines() if "**Trusted time and Time skew:**" in line)
        self.assertIn("PTP with a valid grandmaster attestation", check)
        self.assertIn("`attested_bench`", check)
        self.assertIn("only for P-1 and ACMS-G2", check)
        self.assertIn("stops counting at ACMS-G3", check)
        plan = P0_PLAN.read_text()
        paragraph = next(block for block in plan.split("\n\n") if "The package holds the calibrated acceptance sheets" in block)
        self.assertIn("PTP with a valid grandmaster attestation is required for P0 and ACMS-G3 onward", paragraph)
        self.assertIn("`attested_bench` source is admitted for P-1 and ACMS-G2 only and stops counting at ACMS-G3", paragraph)
        schema = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("admitted only for P-1 and ACMS-G2 and is non-counting from ACMS-G3 onward", schema)

    def test_architecture_gate_bindings(self):
        architecture = V1.read_text()
        for gate, phrases in {
            "ACMS-G3": ("identity provisioning", "attestation", "key-ceremony record", "vendor expiry", "evidence-schema.md"),
            "ACMS-G4B": ("build-network cyber and privacy revalidation", "cyber-acceptance-matrix.md", "data-policy.md", "incident-response-plan.md", "ACMS-IF-047"),
            "ACMS-G5A": ("scoped pen test", "zero open critical or high", "signed independent evidence-chain audit", "tenant-isolation", "K12 report"),
            "ACMS-G5": ("autonomy pen test", "canary acceptance", "retention audits retained"),
            "ACMS-G7": ("30-year contract", "year-10 controller replacement", "reproducible build", "escrow agent/conditions named at ACMS-G3"),
        }.items():
            row = next(line for line in architecture.splitlines() if line.startswith(f"| {gate} |"))
            for phrase in phrases:
                with self.subTest(gate=gate, phrase=phrase):
                    self.assertIn(phrase, row)

    def test_p0_retention_citation(self):
        plan = P0_PLAN.read_text()
        self.assertIn("DD07-EV-002 as-built", plan)
        self.assertIn("DD07-EV-004 machine log", plan)
        self.assertIn("DD07-EV-005 and DD07-EV-007", plan)
        self.assertIn("No 10-year limit is placed on 60-year K02 evidence", plan)
        self.assertIn("1 percent or 30 tasks per house and phase", plan)
        self.assertIn("100 percent of safety and security records", plan)
        self.assertIn("frozen task registry with independent reconciliation", plan)
        self.assertIn("missing-task report", plan)

    def test_normative_documents_linked(self):
        for path in (V1, P0_PLAN, ACMS / "system/kpi-protocol.md", REGISTER, PROJECT_README, ACMS / "system/README.md"):
            text = path.read_text()
            for name in ("evidence-schema.md", "data-policy.md"):
                with self.subTest(path=str(path), name=name):
                    self.assertIn(name, text)
        for name in ("incident-response-plan.md", "cyber-acceptance-matrix.md"):
            with self.subTest(name=name):
                self.assertIn(name, V1.read_text())
        self.assertIn("incident-response-plan.md", (ACMS / "system/README.md").read_text())
        self.assertIn("cyber-acceptance-matrix.md", (ACMS / "system/README.md").read_text())

    def test_no_stale_register_counts(self):
        files = [
            ROOT / "README.md", ROOT / "AGENTS.md", PROJECT_README,
            ACMS / "system/README.md", V1, WAVE, FINAL,
            ACMS / "system/synthesis-log.md", RESOLUTION,
        ]
        for path in files:
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertNotIn("49-row", text)
                self.assertNotIn("49 rows", text)
                self.assertNotIn("12 fields", text)
        self.assertIn("61 rows", V1.read_text())
        self.assertIn("13-field", V1.read_text())
        self.assertNotIn("50-row", (ROOT / "README.md").read_text())
        self.assertNotIn("50-row", (ROOT / "docs/engineering-status.md").read_text())
        self.assertIn("61-row interface register", (ROOT / "AGENTS.md").read_text())
        self.assertIn("61 rows, 13 fields", (ACMS / "system/README.md").read_text())


    def test_historical_originals_are_banner_labelled(self):
        v0 = (ACMS / "system/architecture-v0.md").read_text()
        self.assertIn("SUPERSEDED - historical original; see [architecture-v1.md]", v0)
        self.assertIn("61 rows and 13 fields", v0)
        for path in sorted((ACMS / "deep-dives").glob("DD*.md")) + sorted((ACMS / "deep-dives").glob("[0-9]*.md")):
            with self.subTest(path=str(path)):
                self.assertTrue(any("HISTORICAL ORIGINAL" in line for line in path.read_text().splitlines()[:8]))
        for path in sorted((ACMS / "goal-checks").glob("DD*.md")):
            with self.subTest(path=str(path)):
                self.assertTrue(any("HISTORICAL ORIGINAL" in line for line in path.read_text().splitlines()[:8]))
        for path in sorted((ACMS / "reviews").glob("R[1-4]-*.md")):
            with self.subTest(path=str(path)):
                self.assertTrue(any("HISTORICAL ORIGINAL" in line for line in path.read_text().splitlines()[:8]))
        reviews = (ACMS / "reviews/README.md").read_text()
        self.assertIn("dispositions applied (AI) - superseded by R5 follow-up", reviews)
        self.assertNotIn("| fixed |", reviews)
        for number in ("02", "05"):
            errata = next(
                line for line in (ACMS / f"deep-dives/{number}-" ).parent.glob(f"{number}-*.md").__next__().read_text().splitlines()
                if line.startswith("> **Errata")
            )
            with self.subTest(dive=number):
                for phrase in ("120 m2", "1.20 m pinch", "60 A", "107 m2 net / 125 m2 gross", "132 m2 net / 150 m2 gross", "1.35 m", "100-125 A"):
                    self.assertIn(phrase, errata)

    def test_goal_check_single_record(self):
        for path in sorted((ACMS / "deep-dives").glob("[0-9]*.md")):
            number = path.name[:2]
            text = path.read_text()
            section = text[text.index("## 9. Goal check"):text.index("## 10.")]
            self.assertIn(f"[goal check](../goal-checks/DD{number}.md)", section)
            self.assertIn("INTEGRATED WITH UNRESOLVED DRIFT", section)
            self.assertNotIn("| # | Intent test |", section)
            check = (ACMS / f"goal-checks/DD{number}.md").read_text()
            self.assertIn("| # | Intent test |", check)
            self.assertIn(f"../deep-dives/{path.name}", check)
            self.assertNotIn("Sec 9.", check)
        template = (ACMS / "templates/deep-dive.md").read_text()
        self.assertIn("Do not duplicate the five-question table", template)
        self.assertIn("source ID", template)
        goal_template = (ACMS / "templates/goal-check.md").read_text()
        self.assertIn("| # | Intent test | Result | Evidence |", goal_template)
        self.assertIn("INTEGRATED WITH UNRESOLVED DRIFT", goal_template)

    def test_cost_and_budget_single_owners(self):
        v1 = V1.read_text()
        self.assertIn("cost-ledger-inputs.csv) owns every recomputable input", v1)
        self.assertIn("cost-ledger.csv) owns the owner and utility line amounts", v1)
        self.assertIn("cost-baseline-register.csv) owns versions", v1)
        plan = P0_PLAN.read_text()
        self.assertIn("p0-budget.csv) is the sole detailed P-1/P0 budget owner", plan)
        self.assertIn("contains sums, not checksums", plan)
        self.assertEqual(plan.count("| P-1 line | Low USD | High USD |"), 0)
        self.assertEqual(plan.count("| P0 line | Low USD | High USD |"), 0)
        for total in ("1,002,000", "1,613,000", "1,828,500", "2,875,000", "2,830,500", "4,488,000"):
            self.assertIn(total, plan)

    def test_oce_inherited_value_pins(self):
        import json
        design = json.loads((ROOT / "hardware/ctl01/design-inputs.json").read_text())
        by_id = {row["id"]: row for row in design["parameters"]}
        self.assertEqual((by_id["DI-MASS-001"]["value"], by_id["DI-MASS-001"]["unit"]), (2200, "kg"))
        self.assertEqual((by_id["DI-ROC-001"]["value"], by_id["DI-ROC-001"]["unit"]), (500, "kg"))
        self.assertEqual((by_id["DI-BAT-V001"]["value"], by_id["DI-BAT-V001"]["unit"]), (96, "V"))
        self.assertEqual((by_id["DI-BAT-E001"]["value"], by_id["DI-BAT-E001"]["unit"]), (30, "kWh"))
        interface = (ROOT / "hardware/ctl01/interface-control.md").read_text()
        for source in ("IF-MEC-003", "IF-MEC-004", "IF-SRV-001"):
            self.assertIn(source, interface)
        dd04 = (ACMS / "deep-dives/04-construction-machine-suite-and-site-process.md").read_text()
        inherited = next(line for line in dd04.splitlines() if line.startswith("From OCE-CTL-01"))
        for source in ("DI-MASS-001", "DI-ROC-001", "DI-BAT-V001", "DI-BAT-E001", "IF-MEC-003", "IF-MEC-004", "IF-SRV-001", "ADR-0001"):
            self.assertIn(source, inherited)
        dd02 = (ACMS / "deep-dives/02-building-product-architecture.md").read_text()
        self.assertIn("IF-SRV-001", dd02)

    def test_glossary_dictionary_and_evidence_labels(self):
        glossary = (ACMS / "system/glossary.md").read_text()
        for term in ("MSL", "SAC-0", "ACC", "ODD", "EP0", "SF0", "PLr c", "PLr d", "CAX", "AIC", "LOTO", "M2", "V0-U", "P-1 bench", "P1 street", "CLEAN-1", "P0-S0..P0-S8"):
            with self.subTest(term=term):
                self.assertIn(term, glossary)
        self.assertIn("C1-C14 are claims", glossary)
        design = (ACMS / "system/interface-register.md").read_text()
        header = "interface_id,from_actor,to_actor,medium,direction,key_parameter,authority,owner,verification,safety_security,status,verification_gate,evidence_artifact"
        self.assertIn(header, design)
        self.assertIn("verification_gate", design)
        self.assertIn("## `evidence_artifact` requirement", design)
        self.assertIn("key_parameter` units and syntax", design)
        self.assertIn("interface-register.md", V1.read_text())
        self.assertIn("interface-register.md", (ACMS / "system/README.md").read_text())
        for path in (V1, PROJECT_README, ACMS / "system/README.md"):
            for label in ("target", "assumption", "TBD", "arithmetic pin", "simulated", "measured", "reviewed", "released"):
                self.assertIn(label, path.read_text())
        self.assertIn("**A** measured, **B** tested, **C** cited, **D** asserted", PROJECT_README.read_text())
        self.assertIn("No A or B", PROJECT_README.read_text())

    def test_packaged_links_do_not_escape_tree(self):
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
        acms = ACMS.resolve()
        for path in markdown_files():
            for target in link.findall(path.read_text()):
                if target.startswith(("http", "https", "mailto", "#", "/")):
                    continue
                relative = target.split("#")[0]
                if not relative or "DDnn" in relative:
                    continue
                resolved = (path.parent / relative).resolve()
                with self.subTest(path=str(path), target=target):
                    self.assertTrue(resolved.is_relative_to(acms), f"{target} escapes packaged ACMS tree")
                    self.assertTrue(resolved.exists(), f"{target} does not exist")

    def test_inherited_blob_pins_are_offline_checkable_and_specific(self):
        blob = re.compile(r"https://github\.com/dylanstechmann/open-construction-equipment/blob/([0-9a-f]{7,40})/([^)\s#]+)")
        found = []
        for path in markdown_files():
            for sha, rel in blob.findall(path.read_text()):
                found.append((path, sha, rel))
        self.assertTrue(found)
        for path, sha, rel in found:
            with self.subTest(path=str(path), rel=rel):
                self.assertEqual(sha, "c23d1b6")

        current_docs = (
            "docs/validation-and-release.md",
            "docs/engineering-status.md",
            "docs/references.md",
        )
        for path in (PROJECT_README, ACMS / "system/README.md", V1, RESOLUTION):
            text = path.read_text()
            for doc in current_docs:
                with self.subTest(path=str(path), doc=doc):
                    self.assertNotRegex(text, re.escape(f"blob/c23d1b6/{doc}"))

        with REGISTER.open(newline="") as handle:
            row = next(row for row in csv.DictReader(handle) if row["interface_id"] == "ACMS-IF-030")
        self.assertEqual(row["authority"], "ctl01-interface-control")
        for source in ("DI-MASS-001", "DI-ROC-001", "IF-MEC-003", "IF-MEC-004", "IF-SRV-001"):
            with self.subTest(source=source):
                self.assertIn(source.lower(), row["evidence_artifact"])
        claim = next(line for line in V1.read_text().splitlines() if "ACMS-IF-030" in line and "cites OCE" in line)
        for source in ("DI-MASS-001", "DI-ROC-001", "IF-MEC-003", "IF-MEC-004", "IF-SRV-001"):
            with self.subTest(v1_claim=source):
                self.assertIn(source, claim)
        self.assertIn("ctl01-interface-control", claim)
        self.assertIn("unvalidated targets pending OCE design review", claim)
        self.assertIn("unvalidated targets pending OCE design review", PROJECT_README.read_text())
        self.assertIn(
            "become publicly resolvable only when a ref containing `c23d1b6` is pushed",
            PROJECT_README.read_text(),
        )

        has_git = (ROOT / ".git").exists() and shutil.which("git")
        if not has_git:
            return
        for _path, sha, rel in found:
            with self.subTest(rel=rel):
                result = subprocess.run(
                    ["git", "-C", str(ROOT), "cat-file", "-e", f"{sha}:{rel}"],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, rel)
        for source, rel in (
            ("DI-MASS-001", "hardware/ctl01/design-inputs.json"),
            ("DI-ROC-001", "hardware/ctl01/design-inputs.json"),
            ("IF-MEC-003", "hardware/ctl01/interface-control.md"),
            ("IF-MEC-004", "hardware/ctl01/interface-control.md"),
            ("IF-SRV-001", "hardware/ctl01/interface-control.md"),
        ):
            with self.subTest(git_source=source):
                content = subprocess.run(
                    ["git", "-C", str(ROOT), "show", f"c23d1b6:{rel}"],
                    capture_output=True, text=True, check=True,
                ).stdout
                self.assertIn(source, content)

    def test_human_review_template_linked(self):
        template = (ACMS / "templates/human-independent-review.md").read_text()
        for phrase in ("Reviewer eligibility", "Independence and conflicts", "Required inputs", "Findings", "Disposition", "Signature", "Storage"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, template)
        self.assertIn("human-independent-review.md", (ACMS / "reviews/README.md").read_text())
        self.assertIn("human-independent-review.md", FINAL.read_text())

    def test_gate_register_cites_brief_pin_for_g0(self):
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        g0 = next(row for row in rows if row["gate"] == "ACMS-G0")
        self.assertIn("BRIEF.sha256", g0["evidence"])
        self.assertIn("anchored by this G0 signature", g0["notes"])
        self.assertIn("not already anchored", g0["notes"])
        self.assertIn("sha256sum -c BRIEF.sha256", PROJECT_README.read_text())

    def test_no_false_commit_claims(self):
        for path in markdown_files():
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertNotIn("uncommitted tree", text)
                self.assertNotIn("Nothing is committed", text)
        stable = "AI-authored concept corpus on `agy/acms01-wave1`; unreleased; see Git history for exact commit; no physical build/test or gate passed; publication does not authorize construction, sign gates, or update the default branch."
        for path in (PROJECT_README, FINAL, WAVE, ACMS / "system/README.md"):
            with self.subTest(path=str(path)):
                self.assertIn(stable, path.read_text())
        self.assertIn("Only automated document tests exist", FINAL.read_text())
        durable = "Publication does not authorize construction, sign gates, or update the default branch."
        self.assertIn(durable, (ROOT / "README.md").read_text())
        for path in (ROOT / "README.md", PROJECT_README, FINAL, WAVE, ACMS / "system/README.md", RESOLUTION):
            with self.subTest(path=str(path)):
                self.assertNotIn("no push/tag implied", path.read_text())
                self.assertNotIn("no push is implied", path.read_text())

    def test_resolution_is_sole_disposition_owner(self):
        text = RESOLUTION.read_text()
        self.assertIn("sole maintained disposition owner", text)
        self.assertIn("named-pair count, not proof of a perfect distinct set", text)
        self.assertIn("67 raw finding IDs", text)
        self.assertIn("62 distinct IDs", text)
        review = (ACMS / "reviews/R4-post-v1-readiness-review.md").read_text()
        header = next(line for line in review.splitlines() if line.startswith("| ID |"))
        self.assertEqual(header, "| ID | Severity | Finding | Evidence |")
        self.assertNotIn("| Disposition |", header)
        self.assertIn("maintained only in [review-resolution.md]", review)

    def test_central_docs_and_changelog(self):
        status = (ROOT / "docs/engineering-status.md").read_text()
        refs = (ROOT / "docs/references.md").read_text()
        for text in (status, refs):
            self.assertIn("DOES NOT SERVE", text)
            self.assertIn("projects/acms01", text)
            self.assertIn("non-habitable", text)
        self.assertIn("no construction/occupancy/physical-autonomy authorization", refs)
        change = (ROOT / "CHANGELOG.md").read_text()
        self.assertIn("### Added & Fixed — 2026-12-11 (ACMS-01 corpus and R5 documentation follow-up)", change)
        self.assertIn("61-row/13-field interface register", change)
        frontier = (ROOT / "docs/FRONTIER_VS_ESTABLISHED.md").read_text()
        self.assertIn("historical checkpoint counts", frontier)
        self.assertIn("85 JSON and 35 CSV files checked", frontier)
        self.assertIn("Three ACMS CSVs", frontier)

    def test_explorer_includes_acms(self):
        import json
        bundle = json.loads((ROOT / "docs/data/explorer-bundle.json").read_text())
        acms = bundle["acms"]
        self.assertEqual(acms["status"], "DOES NOT SERVE")
        self.assertEqual((acms["gate_count"], acms["gates_passed"], acms["gates_signed"]), (12, 0, 0))
        self.assertEqual((acms["gates_unsigned"], acms["gates_superseded"], acms["gates_withdrawn"]), (12, 0, 0))
        self.assertEqual((acms["register_rows"], acms["register_fields"]), (61, 13))
        self.assertEqual(acms["matrix"], {"met": 2, "partly": 18, "not_met": 8})
        self.assertEqual(acms["brief_pin_form"], "digest  BRIEF.md")
        self.assertRegex(acms["brief_sha256"], r"^[0-9a-f]{64}$")

        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = {(row["column"], row["line"]): row for row in csv.DictReader(handle)}
        self.assertEqual(acms["owner_all_in_30y_usd"], int(ledger[("owner", "total")]["amount_30y"]))
        self.assertEqual(acms["owner_percent_of_conventional_30y"],
                         ledger[("owner", "percent_of_conventional")]["amount_30y"])
        self.assertEqual(acms["owner_multiple_over_floor_30y"],
                         ledger[("owner", "multiple_over_floor")]["amount_30y"])
        self.assertEqual(acms["hard_multiple_over_floor"],
                         ledger[("owner", "hard_multiple_over_floor_memo")]["amount_30y"])
        self.assertEqual(acms["m1_miss_points"], ledger[("owner", "m1_miss_points")]["amount_30y"])
        self.assertEqual(acms["m1_miss_points"], "38.01")
        self.assertEqual(
            acms["construction_multiple"],
            f"{int(ledger[('owner', 'phase')]['amount_30y']) / int(ledger[('owner', 'floor')]['amount_30y']):.2f}",
        )
        self.assertEqual(acms["construction_multiple"], "4.02")

        expected_links = {
            "brief", "project", "architecture", "final", "gates", "resolution", "matrix",
            "crosswalk", "safety_case", "cost_ledger", "evidence_schema", "data_policy", "cyber_matrix",
        }
        self.assertEqual(set(acms["links"]), expected_links)
        for rel in acms["links"].values():
            self.assertFalse(rel.startswith("/"), rel)
            self.assertTrue((ROOT / rel).is_file(), rel)
        self.assertEqual(acms["links"]["crosswalk"], "docs/validation-and-release.md")
        self.assertEqual(acms["links"]["safety_case"], "projects/acms01/system/safety-case-v0.md")

        html = (ROOT / "docs/index.html").read_text()
        self.assertIn('id="tab-acms"', html)
        self.assertIn("ACMS-01 Concept Corpus", html)
        self.assertIn("M1 misses by", html)
        self.assertIn("{ mono: true, text: a.links[key] }", html)
        self.assertIn("source-checkout paths, not published Pages pages", html)
        self.assertIn("copyable source paths, not clickable published pages", html)

    def test_crosswalk_does_not_claim_pass(self):
        crosswalk = (ROOT / "docs/validation-and-release.md").read_text()
        self.assertNotIn("passes the repository gate", crosswalk)
        self.assertIn("semantic, not an equivalence", crosswalk)
        self.assertIn("ACMS-G5A | G5 | Occupied/manual release boundary", crosswalk)

    def test_r5_wave3_dispositions(self):
        text = RESOLUTION.read_text()
        for finding in (
            "R5-02", "R5-04", "R5-05", "R5-14", "R5-18", "R5-19",
            "R5-33", "R5-34", "R5-35", "R5-36", "R5-40", "R5-41",
            "R5-44", "R5-46", "R5-47", "R5-48", "R5-17 (docs part)",
            "R5-18", "R5-23", "R5-24", "R5-25", "R5-26", "R5-27",
            "R5-30", "R5-40 (docs part)", "R5-45 (register part)",
            "R5-46 (reading part)", "R5-49", "R5-51",
        ):
            with self.subTest(finding=finding):
                self.assertIsNotNone(re.search(rf"^\| {re.escape(finding)} \| (FIXED|PARTIAL|ACCEPTED TRADEOFF) \|", text, re.M))
        self.assertIsNotNone(re.search(r"^\| R5-14 \| PARTIAL \|", text, re.M))
        self.assertIsNotNone(re.search(r"^\| R5-42 \(cost part\) \| PARTIAL \|", text, re.M))
        self.assertIn("R5-16 (evidence/test part)", text)
        self.assertIn("R5-17 (evidence/test part)", text)
        self.assertIn("two remain `PARTIAL`", text)
        self.assertIsNotNone(re.search(r"^\| R5-28 \| ACCEPTED TRADEOFF \|", text, re.M))

    def test_task_order_exact_and_retry_linkage(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        section = text[text.index("## 3. Valid task order"):text.index("## 4. Event classes")]
        self.assertIn(
            "`released` -> `start` -> (`progress` | `heartbeat`)* -> exactly one of `complete`, `fail`, `abort` or `cancelled`",
            section,
        )
        self.assertIn("Exactly one lifecycle terminal exists", section)
        self.assertIn("The four terminals are exact and exhaustive", section)
        self.assertIn("`fail` carries `ncr_link`", section)
        self.assertIn("`replaces_task_id`, `prior_terminal_hash` and `retry_reason`", section)
        self.assertIn("The prior terminal is never edited", text)
        self.assertIn("A retry with a different registry version names the new freeze receipt", text)

    def test_applicability_matrix_covers_every_class(self):
        text = (ACMS / "system/evidence-schema.md").read_text()
        self.assertIn("`record_class` | enum | M; section 2 only", text)
        section = text[text.index("## 2. Applicability matrix"):text.index("**`runtime_state` subtype subsets.**")]
        rows = {}
        for line in section.splitlines():
            if line.startswith("| `") and "record_class" not in line:
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows[cells[0].strip("`")] = cells
        expected = {
            "task_lifecycle", "command", "safety_event", "security_event",
            "calibration", "as_built", "ncr", "access_log", "incident",
            "registry_frozen", "gap_drop", "clock_change", "zone_state",
            "runtime_state", "buffer_threshold", "task_wait", "heartbeat",
            "head", "manifest", "receipt", "fork_resolution", "witness_ack",
        }
        self.assertEqual(set(rows), expected)
        events = {
            "released", "start", "progress", "heartbeat", "fail", "abort",
            "complete", "cancelled", "threshold", "transition", "open",
            "update", "close", "service",
        }
        chains = {"task", "safety", "security", "access", "service", "head"}
        exact_events = {
            "task_lifecycle": {"released", "start", "progress", "heartbeat", "fail", "abort", "complete", "cancelled"},
            "command": {"update"},
            "safety_event": {"threshold", "open", "update", "close"},
            "security_event": {"threshold", "open", "update", "close"},
            "runtime_state": {"transition", "open", "close"},
            "buffer_threshold": {"threshold"},
            "task_wait": {"open", "close"},
        }
        exact_chains = {
            "task_lifecycle": "task", "command": "task", "buffer_threshold": "task",
            "task_wait": "task", "safety_event": "safety", "security_event": "security",
            "runtime_state": "safety", "head": "head", "access_log": "access",
        }
        for record_class, cells in rows.items():
            with self.subTest(record_class=record_class):
                self.assertEqual(len(cells), 6)
                allowed = {value.strip().strip("`") for value in cells[1].split(",")}
                self.assertTrue(allowed)
                self.assertLessEqual(allowed, events)
                if record_class in exact_events:
                    self.assertEqual(allowed, exact_events[record_class])
                scope = cells[2]
                if scope in ("the resolved chain", "the acknowledged chain"):
                    scope = "task"
                for chain in scope.split(" or "):
                    self.assertIn(chain.strip("`"), chains)
                if record_class in exact_chains:
                    self.assertEqual(scope.strip("`"), exact_chains[record_class])
                self.assertTrue(cells[3])
                self.assertTrue(cells[4])
                self.assertRegex(cells[5], r"ACMS-RET-[A-Z]+")
        for record_class in ("task_lifecycle", "safety_event", "security_event", "runtime_state"):
            with self.subTest(witness=record_class):
                self.assertNotIn("none", rows[record_class][4])
                self.assertRegex(rows[record_class][4], r"required|machine-or-human|human")
        self.assertIn("`ncr_link` on `fail`", rows["task_lifecycle"][3])
        self.assertIn("`terminal_reason`", rows["task_lifecycle"][3])
        self.assertIn("`cancelled`", rows["task_lifecycle"][1])
        self.assertIn("`command_payload_hash`", rows["command"][3])
        self.assertIn("controller-signed `command_verdict`", rows["command"][3])
        subtypes = text[text.index("| Subtype | Additional required fields |"):text.index("**Terminal reasons.**")]
        subtype_rows = [line for line in subtypes.splitlines() if line.startswith("| `")]
        self.assertEqual(len(subtype_rows), 6)
        for line in subtype_rows:
            self.assertTrue(line.strip("|").split("|")[1].strip())
        order = text[text.index("## 3. Valid task order"):text.index("## 4. Event classes")]
        self.assertIn("Task order constrains only `task_lifecycle` records", order)
        self.assertIn("may follow the terminal", order)
        for record_class in ("command", "buffer_threshold", "task_wait", "ncr", "as_built", "witness_ack", "fork_resolution"):
            self.assertIn(f"`{record_class}`", order)
        self.assertIn("without changing the terminal count", order)
        self.assertNotIn("`not_applicable` event class", order)

    def test_interface_gate_alignment_and_ordered_lists(self):
        with REGISTER.open(newline="") as handle:
            rows = {row["interface_id"]: row for row in csv.DictReader(handle)}
        self.assertTrue(rows["ACMS-IF-041"]["verification_gate"].startswith("ACMS-G3/"))
        self.assertTrue(rows["ACMS-IF-047"]["verification_gate"].startswith("ACMS-G3/"))
        self.assertIn("build-ot", rows["ACMS-IF-047"]["key_parameter"])
        self.assertIn("fleet", rows["ACMS-IF-047"]["key_parameter"])
        self.assertIn("update-server", rows["ACMS-IF-047"]["key_parameter"])
        self.assertEqual(rows["ACMS-IF-050"]["owner"], "security-lead")
        self.assertIn("/ACMS-G5A", rows["ACMS-IF-047"]["verification_gate"])
        for row in rows.values():
            with self.subTest(interface=row["interface_id"]):
                gates, ordered = ordered_gates(row["verification_gate"])
                self.assertTrue(ordered)
                self.assertEqual(gates, sorted(set(gates), key=GATE_ORDER.index))
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        for line in matrix.splitlines():
            if line.startswith("| CY-"):
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                with self.subTest(row=cells[0]):
                    self.assertNotIn("/", cells[5])
                    _, ordered = ordered_gates(cells[6].replace(", ", "/"))
                    self.assertTrue(ordered)
        cy23 = next(line for line in matrix.splitlines() if line.startswith("| CY-23 |"))
        self.assertIn("| ACMS-G3 |", cy23)

    def test_gate_repeat_coverage_matches_architecture(self):
        matrix = (ACMS / "system/cyber-acceptance-matrix.md").read_text()
        repeat_g5a = {
            line.split("|")[1].strip()
            for line in matrix.splitlines()
            if line.startswith("| CY-") and "ACMS-G5A" in line.split("|")[7]
        }
        architecture = V1.read_text()
        row = next(line for line in architecture.splitlines() if line.startswith("| ACMS-G5A |"))
        listed = set(re.findall(r"CY-\d{2}", row))
        self.assertEqual(listed, repeat_g5a)
        for number in ("CY-02", "CY-03", "CY-09", "CY-17"):
            with self.subTest(row=number):
                self.assertIn(number, repeat_g5a)
        for phrase in ("Post-occupancy failure response", "supervised or safe mode", "signed resume record"):
            self.assertIn(phrase, architecture)
            self.assertIn(phrase, matrix)

    def test_data_policy_shape_retention_and_key_classes(self):
        text = (ACMS / "system/data-policy.md").read_text()
        section = text[text.index("| Class | Schema |"):text.index("`D1` is raw")]
        lines = [line for line in section.splitlines() if line.startswith("|") and not line.startswith("|---")]
        header = [cell.strip() for cell in lines[0].strip("|").split("|")]
        self.assertEqual(
            header,
            ["Class", "Schema", "Rate", "Custodian", "Controller / processor",
             "Purpose and legal basis", "Local buffer", "Retention", "Access",
             "Export / deletion class"],
        )
        rows = {}
        for line in lines[1:]:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            self.assertEqual(len(cells), 10)
            self.assertTrue(all(cells))
            rows[cells[0]] = cells
        for data_class, schema in {
            "Presence": "ACMS-DP-PRES", "Access (physical)": "ACMS-DP-ACC",
            "Data-access audit": "ACMS-DP-DAC", "Energy": "ACMS-DP-EN",
            "Maintenance": "ACMS-DP-MNT", "As-built": "ACMS-DP-ASB",
            "NCR": "ACMS-DP-NCR", "Machine-health": "ACMS-DP-HLT",
            "Task-trace": "ACMS-DP-TSK", "Safety-event": "ACMS-DP-SAF",
            "Security-event": "ACMS-DP-SEC", "Incident": "ACMS-DP-INC",
            "Build-imaging": "ACMS-DP-IMG", "Pseudonym map": "ACMS-DP-PSM",
            "Cost / KPI": "ACMS-DP-KPI",
        }.items():
            with self.subTest(data_class=data_class):
                self.assertEqual(rows[data_class][1], schema)
                self.assertTrue(rows[data_class][7])
        for retention in ("ACMS-RET-ACC", "ACMS-RET-INC"):
            self.assertIn(retention, text)
        lock = text[text.index("**Service classes and object lock.**"):text.index("## 3. Isolation and encryption")]
        for service_class in ("registry_frozen", "head", "receipt", "manifest", "fork_resolution", "incident", "witness_ack", "buffer_threshold", "task_wait"):
            with self.subTest(service_class=service_class):
                self.assertIn(f"`{service_class}`", lock)
        self.assertIn("sealed offline site-location emergency pack", text)
        self.assertIn("adjacent-occupier notice", text)
        self.assertIn("per-tenancy key", text)
        self.assertIn("surviving infrastructure and class-evidence key versions", text)
        self.assertIn("Persistent per-dwelling infrastructure keys", text)
        self.assertIn("energy, maintenance, machine-health, physical access and cost/KPI", text)
        self.assertIn("separate **pseudonym-map key domain**", text)
        self.assertIn("deletes only that tenancy's tenant-personal payload", text)
        self.assertIn("ACMS-G3 establishes a named escrow agent", text)
        self.assertIn("ACMS-G4B and ACMS-G5A revalidate escrow", text)

    def test_fleet_refit_and_major_repair_formulas(self):
        with (ACMS / "system/cost-ledger-inputs.csv").open(newline="") as handle:
            inputs = {(row["model"], row["line"]): row["value"] for row in csv.DictReader(handle)}
        with (ACMS / "system/cost-ledger.csv").open(newline="") as handle:
            ledger = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        cluster = Decimal(750000) / (Decimal(5000) / Decimal(150))
        rate = Decimal("0.08")
        years = Decimal(7)
        crf = rate * (1 + rate) ** int(years) / ((1 + rate) ** int(years) - 1)
        per_year = int((cluster * crf).to_integral_value(rounding=ROUND_HALF_UP))
        self.assertEqual(per_year, 4322)
        self.assertEqual(inputs[("shared", "hard.fleet_capital_service")], "4322")
        for column in ("owner", "utility"):
            with self.subTest(column=column):
                self.assertEqual(ledger[(column, "fleet_capital_service")]["amount_30y"], str(29 * per_year))
                self.assertEqual(ledger[(column, "fleet_capital_service")]["amount_60y"], "255000")
        refit = int(inputs[("shared", "refit.amount_per_event")])
        self.assertEqual(refit, 46000)
        self.assertEqual(ledger[("owner", "refits")]["amount_30y"], str(2 * refit))
        self.assertEqual(ledger[("owner", "refits")]["amount_60y"], str(5 * refit))
        conventional = Decimal(inputs[("shared", "conventional.major_repairs")])
        repair_rate = Decimal(inputs[("shared", "major_repairs.rate")])
        event = int((conventional * repair_rate).to_integral_value(rounding=ROUND_HALF_UP))
        self.assertEqual(event, 47328)
        self.assertEqual(ledger[("owner", "major_repairs")]["amount_30y"], str(event))
        self.assertEqual(ledger[("owner", "major_repairs")]["amount_60y"], str(2 * event))

    def test_baseline_current_rows_quote_predecessor(self):
        with (ACMS / "system/cost-baseline-register.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        predecessors = {row["baseline_id"]: row for row in rows if row["status"] == "restated"}
        restated = [row for row in rows if "restated from" in row["restatement_reason"]]
        self.assertGreaterEqual(len(restated), 10)
        for row in restated:
            match = re.search(r"restated from ([\d.]+)", row["restatement_reason"])
            with self.subTest(baseline=row["baseline_id"]):
                self.assertIsNotNone(match)
                old_value = match.group(1)
                old = [item for item in predecessors.values() if item["value"] == old_value]
                self.assertTrue(old)
                self.assertTrue(any(row["baseline_id"] in item["restatement_reason"] for item in old))

    def test_stop_release_usable_clearance(self):
        self.assertEqual(1350 - 150, 1200)
        for text in (V1.read_text(), (ACMS / "system/safety-case-v0.md").read_text(), P0_PLAN.read_text()):
            with self.subTest(target=len(text)):
                self.assertIn("1.20 m usable clearance", text)

    def test_central_status_context_and_links(self):
        for path in (ROOT / "README.md", ROOT / "docs/engineering-status.md"):
            text = path.read_text()
            with self.subTest(path=str(path)):
                self.assertIn("all 12 ACMS gates", text)
                self.assertIn("61-row interface register", text)
                self.assertIn("26-row cyber acceptance matrix", text)
                self.assertNotIn("53-row", text)
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
        for path in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
            for target in link.findall(path.read_text()):
                if target.startswith(("http", "https", "mailto", "#")):
                    continue
                relative = target.split("#")[0]
                if not relative:
                    continue
                resolved = (path.parent / relative).resolve()
                with self.subTest(path=str(path), target=target):
                    self.assertTrue(resolved.is_relative_to(ROOT.resolve()))
                    self.assertTrue(resolved.exists())

    def test_gate_acceptance_storage_defined(self):
        template = (ACMS / "templates/gate-acceptance.md").read_text()
        store = ACMS / "system/gate-acceptances"
        self.assertTrue(store.is_dir())
        self.assertTrue((store / "README.md").is_file())
        expected = "projects/acms01/system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md"
        for text in (template, (store / "README.md").read_text(),
                     (ACMS / "system/README.md").read_text(), PROJECT_README.read_text(),
                     V1.read_text()):
            with self.subTest(target=len(text)):
                self.assertIn("gate-acceptances/", text)
                self.assertNotIn("`system/gate-acceptances/", text)
        self.assertIn(expected, template)
        self.assertIn("64-hex SHA-256", template)
        self.assertIn("sha256sum", template)
        self.assertIn("build-explorer", template)
        self.assertIn("--check", template)
        self.assertIn("superseded", template)
        with (ACMS / "system/gate-decision-register.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(list(rows[0]), ["gate", "decision", "status", "evidence", "required_signers", "signed_by", "signed_date", "notes"])
        path = "projects/acms01/system/gate-acceptances/g5a-2027-01-15-js.md"
        digest = "a" * 64
        self.assertEqual(
            parse_acceptance_evidence(f"note; {path} {digest}; another note"),
            (path, digest),
        )
        with self.assertRaises(AssertionError):
            parse_acceptance_evidence(f"{path}; {digest}")
        with self.assertRaises(AssertionError):
            parse_acceptance_evidence(f"{path} {digest}; {path} {digest}")
        with self.assertRaises(AssertionError):
            parse_acceptance_evidence(f"{path} {'a' * 63}")
        for row in rows:
            if row["status"] != "signed":
                continue
            with self.subTest(gate=row["gate"]):
                self.assertTrue(row["signed_by"])
                datetime.date.fromisoformat(row["signed_date"])
                path, digest = parse_acceptance_evidence(row["evidence"])
                self.assertTrue((ROOT / path).is_file(), path)
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
                self.assertTrue(all(signer.strip() in row["signed_by"] for signer in row["required_signers"].split(";")))



if __name__ == "__main__":
    unittest.main()
