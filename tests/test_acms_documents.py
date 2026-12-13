# SPDX-License-Identifier: Apache-2.0
"""Semantic pins for the consolidated ACMS-01 corpus under projects/acms01/.

These tests are documentation and data-contract checks, not engineering
validation. They pin the verbatim BRIEF digest, architecture v1 values and gate
semantics, single ownership of maps and ledgers, live OCE path links, and the
disposition record.
"""

from __future__ import annotations

import csv
import datetime
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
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

GATE_ORDER = (
    "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3", "ACMS-G4A",
    "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5", "ACMS-G6", "ACMS-G7",
)


def unique_rows(rows, keys):
    index = {}
    for row in rows:
        key = tuple(row[name] for name in keys)
        if key in index:
            raise ValueError(f"duplicate key {key}")
        index[key] = row
    return index


def ordered_gates(value):
    gates = value.split("/")
    ranks = [GATE_ORDER.index(gate) for gate in gates]
    return gates, ranks == sorted(ranks)


def parse_acceptance_evidence(value):
    """Return the single canonical acceptance path and digest from a register cell."""
    paths = re.findall(
        r"(?<![\w./-])system/gate-acceptances/[a-z0-9-]+\.md(?![\w.-])",
        value,
    )
    digests = re.findall(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", value)
    if len(paths) != 1 or len(digests) != 1:
        raise AssertionError(f"expected one acceptance path and one digest, got {paths!r} {digests!r}")
    segment = next((part.strip() for part in value.split(";") if paths[0] in part), "")
    if re.fullmatch(rf"{re.escape(paths[0])}\s+{digests[0]}(?:\s+.*)?", segment) is None:
        raise AssertionError(f"acceptance path and digest do not share a canonical segment: {segment!r}")
    return paths[0], digests[0]


def acms_markdown_files():
    return sorted(ACMS.rglob("*.md"))


class AcmsDocumentTests(unittest.TestCase):
    def test_markdown_spdx(self):
        header = "<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->"
        doc_files = [
            *acms_markdown_files(),
            ROOT / "docs/acms-oce-engineering.md",
            ROOT / "docs/acms-service-bay.md",
            ROOT / "docs/acms-room-assembly.md",
            ROOT / "docs/validation-and-release.md",
            ROOT / "docs/engineering-status.md",
            ROOT / "docs/repository-validation.md",
            ROOT / "docs/references.md",
            ROOT / "docs/FRONTIER_VS_ESTABLISHED.md",
        ]
        for path in doc_files:
            with self.subTest(path=str(path)):
                self.assertEqual(path.read_text(encoding="utf-8").splitlines()[0], header)

    def test_brief_pin(self):
        digest = hashlib.sha256((ACMS / "BRIEF.md").read_bytes()).hexdigest()
        pinned = (ACMS / "BRIEF.sha256").read_text(encoding="utf-8")
        fields = pinned.splitlines()
        self.assertEqual(len(fields), 1)
        self.assertEqual(fields[0].split(), [digest, "BRIEF.md"])
        self.assertTrue(pinned.endswith("\n"))

    def test_required_artifacts(self):
        required = [
            ACMS / "BRIEF.md",
            ACMS / "BRIEF.sha256",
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
            ROOT / "hardware/ctl01/design-inputs.json",
            ROOT / "hardware/ctl01/interface-control.md",
            ROOT / "docs/decisions/ADR-0001-electric-compact-track-loader.md",
            ROOT / "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
            ROOT / "docs/validation-and-release.md",
            ROOT / "projects/bunker01/README.md",
        ]
        for path in required:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), path)

    def test_register_shape(self):
        header = (
            "interface_id,from_actor,to_actor,medium,direction,key_parameter,"
            "authority,owner,verification,safety_security,status,verification_gate,"
            "evidence_artifact"
        ).split(",")
        with REGISTER.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], header)
        data = rows[1:]
        self.assertEqual(len(data), 61)
        self.assertEqual(len(header), 13)
        ids = [row[0] for row in data]
        self.assertEqual(len(ids), len(set(ids)))
        valid_gates = set(GATE_ORDER)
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
        with REGISTER.open(newline="", encoding="utf-8") as handle:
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
        with ledger.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(
            ledger.read_text(encoding="utf-8").splitlines()[0],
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
                "m1_miss_points",
            )
        }
        self.assertEqual(set(index), expected)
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
                        (Decimal(value) / Decimal(conv) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                        Decimal(percent[suffix]),
                    )
                    self.assertEqual(
                        (Decimal(value) / Decimal(floor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                        Decimal(multiple[suffix]),
                    )
                    self.assertEqual(int(gap[suffix]), value - floor)
                    self.assertEqual(int(index[(column, "per_net_m2")][suffix]), round(value / 132))
                    self.assertEqual(Decimal(miss[suffix]), Decimal(percent[suffix]) - Decimal(50))
            self.assertEqual(int(total["amount_30y"]), {"owner": 1_150_920, "utility": 1_010_367}[column])
            self.assertEqual(int(total["amount_60y"]), {"owner": 1_798_010, "utility": 1_604_027}[column])
            self.assertEqual(conventional, 1_307_707)
            self.assertEqual(int(index[(column, "floor")]["amount_30y"]), 59_905)

    def test_cost_ledger_inputs(self):
        inputs = ACMS / "system/cost-ledger-inputs.csv"
        with inputs.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        index = unique_rows(rows, ("model", "line"))

        def value(model, line):
            return Decimal(index[(model, line)]["value"])

        hard_components = (
            "hard.materials", "hard.msl_premium", "hard.process_energy",
            "hard.machine_capital", "hard.factory_capital",
            "hard.fleet_capital_service", "hard.transport", "hard.carry",
            "hard.local_metrology",
        )
        hard = sum(value("shared", line) for line in hard_components)
        self.assertEqual(hard, Decimal("189557"))
        self.assertEqual(value("shared", "hard.sum"), hard)
        overhead_base = hard - value("shared", "hard.local_metrology")
        overhead = (overhead_base * value("shared", "overhead.rate")).quantize(Decimal("1"), rounding=ROUND_DOWN)
        self.assertEqual(overhead, Decimal("15121"))
        phase = hard + overhead + value("shared", "permits") + value("shared", "land")
        self.assertEqual(phase, Decimal("240783"))
        self.assertEqual(value("shared", "phase"), phase)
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

    def test_baseline_register(self):
        register = ACMS / "system/cost-baseline-register.csv"
        with register.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        unique_rows(rows, ("baseline_id",))
        current = [row for row in rows if row["status"] == "current"]
        prior = [row for row in rows if row["status"] == "restated"]
        self.assertEqual(len(current), 22)
        self.assertEqual(len(prior), 11)
        by_id = {row["baseline_id"]: row for row in rows}
        self.assertEqual(by_id["BL-002"]["value"], "313371")
        self.assertEqual(by_id["BL-014"]["value"], "1307707")
        self.assertEqual(by_id["BL-022"]["value"], "270000")

    def test_v1_ledger_matches_csv(self):
        text = V1.read_text(encoding="utf-8")
        with (ACMS / "system/cost-ledger.csv").open(newline="", encoding="utf-8") as handle:
            rows = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        labels = {
            "Phase": "phase", "Interest": "interest", "Operating base": "operating_base",
            "Refits": "refits", "Fleet capital service": "fleet_capital_service",
            "Major repairs": "major_repairs", "All-in": "total",
        }
        for header, next_marker in (
            ("| Owner line, USD |", "Owner 30-year total"),
            ("| Utility line, USD |", "The corrected utility totals"),
        ):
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
                self.assertEqual(amount_30y, int(rows[(column, line)]["amount_30y"]))
                self.assertEqual(amount_60y, int(rows[(column, line)]["amount_60y"]))

    def test_p0_budget(self):
        with (ACMS / "system/p0-budget.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        index = unique_rows(rows, ("phase", "line"))
        self.assertEqual(len(rows), 25)
        p1_total = index[("p-1", "P-1 total incl. 12% contingency")]
        p0_total = index[("p0", "Total")]
        combined = index[("combined", "P-1 plus P0")]
        self.assertEqual((int(p1_total["low_usd"]), int(p1_total["high_usd"])), (1_002_000, 1_613_000))
        self.assertEqual((int(p0_total["low_usd"]), int(p0_total["high_usd"])), (1_828_500, 2_875_000))
        self.assertEqual((int(combined["low_usd"]), int(combined["high_usd"])), (2_830_500, 4_488_000))

    def test_matrix_counts(self):
        text = MATRIX.read_text(encoding="utf-8")
        statuses = re.findall(r"^\|[^|\n]*\|[^|\n]*\| (MET|PARTLY|NOT MET) \|", text, re.M)
        self.assertEqual(len(statuses), 28)
        counts = Counter(statuses)
        self.assertEqual((counts["MET"], counts["PARTLY"], counts["NOT MET"]), (2, 18, 8))
        summary = re.search(r"\*\*Summary:\*\* (\d+) MET, (\d+) PARTLY, (\d+) NOT MET of (\d+) rows", text)
        self.assertIsNotNone(summary)
        self.assertEqual(
            [int(value) for value in summary.groups()],
            [counts["MET"], counts["PARTLY"], counts["NOT MET"], len(statuses)],
        )

    def test_gate_namespace(self):
        files = [V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README]
        text = V1.read_text(encoding="utf-8")
        self.assertIn("ACMS-G0", text)
        self.assertIn("ACMS-G7", text)
        for path in files:
            with self.subTest(path=str(path)):
                self.assertIsNone(re.search(r"ACMS-I\d", path.read_text(encoding="utf-8")))
        self.assertIn("`projects/acms01/`", PROJECT_README.read_text(encoding="utf-8"))
        self.assertIn("docs/validation-and-release.md", PROJECT_README.read_text(encoding="utf-8"))

    def test_gate_crosswalk_single_owner(self):
        crosswalk = (ROOT / "docs/validation-and-release.md").read_text(encoding="utf-8")
        expected = {
            "ACMS-G0": "Before all physical work and P-1 spend",
            "ACMS-G0F": "Before P-1 spend and any loan or offtake",
            "ACMS-G1": "Before P0-S2 material use",
            "ACMS-G2": "P-1 exit, week 13, before P0",
            "ACMS-G3": "P0-S0 exit, before the first release-zone entry",
            "ACMS-G4A": "P0-S3/P0-S4 boundary",
            "ACMS-G4B": "P0-S7a exit, before energization",
            "ACMS-G4C": "P0-S7b exit",
            "ACMS-G5A": "P0-S8 exit; re-run at P3 exit before V4 occupancy",
            "ACMS-G5": "P2",
            "ACMS-G6": "P4 entry",
            "ACMS-G7": "After the 12-month maintenance audit",
        }
        rows = re.findall(r"^\| (ACMS-[^|]+?) \| ([^|]+?) \| [^|]+ \|$", crosswalk, re.M)
        self.assertEqual(dict(rows), expected)
        self.assertIn("sole maintained ACMS gate crosswalk", crosswalk)
        self.assertIn("passing one gate neither passes a later gate", crosswalk)
        self.assertIn("no ACMS gate is passed", crosswalk)
        self.assertIn("semantic, not an equivalence", crosswalk)
        self.assertIn("`BG-001`..`BG-015`", crosswalk)
        self.assertIn("DOES NOT SERVE", crosswalk)
        self.assertNotIn("passes the repository gate", crosswalk)
        self.assertIn("unsigned", (ACMS / "system/gate-decision-register.csv").read_text(encoding="utf-8"))

    def test_no_stale_economics_and_central_status_pins(self):
        with (ACMS / "system/cost-ledger.csv").open(newline="", encoding="utf-8") as handle:
            ledger = unique_rows(list(csv.DictReader(handle)), ("column", "line"))
        derived = {}
        for column in ("owner", "utility"):
            for years in ("30y", "60y"):
                total = Decimal(ledger[(column, "total")][f"amount_{years}"])
                conv = Decimal(ledger[(column, "conventional")][f"amount_{years}"])
                percent = (total / conv * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                derived[(column, years)] = (str(percent), str(percent - Decimal(50)))
        for path in (V1, P0_PLAN, FINAL, MATRIX, WAVE, PROJECT_README, ROOT / "docs/engineering-status.md"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=str(path)):
                self.assertIn(derived[("owner", "30y")][0], text)
                self.assertIn(derived[("owner", "30y")][1], text)
                for stale in ("68.1%", "14.9x", "24.3x", "1.20 m pinch", "300 mm total", "150 m2 net", "891,177", "38.0 points"):
                    self.assertNotIn(stale, text)
        eng_status = (ROOT / "docs/engineering-status.md").read_text(encoding="utf-8")
        self.assertIn("DOES NOT SERVE", eng_status)
        self.assertIn("2 MET / 18 PARTLY / 8 NOT MET", eng_status)
        self.assertIn("0 / 12", eng_status)
        self.assertIn("non-habitable", eng_status)
        self.assertIn("61", eng_status)

    def test_review_counts_and_resolution_sole_owner(self):
        raw = {}
        for number in (1, 2, 3, 4):
            text = next((ACMS / "reviews").glob(f"R{number}-*.md")).read_text(encoding="utf-8")
            ids = set(re.findall(rf"\bR{number}-\d{{2}}\b", text))
            raw[number] = ids
            self.assertEqual(len(ids), {1: 12, 2: 17, 3: 16, 4: 22}[number])
        self.assertEqual(sum(len(ids) for ids in raw.values()), 67)
        text = RESOLUTION.read_text(encoding="utf-8")
        self.assertIn("sole maintained disposition owner", text)
        self.assertIn("67 raw finding IDs", text)
        self.assertIn("62 distinct IDs", text)
        self.assertIn("51-finding scope stays separate", text)
        self.assertIn("**Publication limitation (2026-12-12, updated on consolidation):**", text)
        self.assertIn("Publication does not authorize construction, sign gates, or update the default branch", text)

    def test_drift_register_matches_goal_checks(self):
        with (ACMS / "goal-checks/drift-register.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        data = rows[1:]
        self.assertEqual(len(data), 8)
        self.assertEqual([row[0] for row in data], [f"DR-{n:02d}" for n in range(1, 9)])
        for path in sorted((ACMS / "goal-checks").glob("DD*.md")):
            self.assertIn("INTEGRATED WITH UNRESOLVED DRIFT", path.read_text(encoding="utf-8"))

    def test_links_confined_to_oce_repo_and_exist(self):
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
        repo_real = ROOT.resolve()
        md_targets = [
            *acms_markdown_files(),
            ROOT / "docs/acms-oce-engineering.md",
            ROOT / "docs/acms-service-bay.md",
            ROOT / "docs/acms-room-assembly.md",
            ROOT / "docs/validation-and-release.md",
            ROOT / "docs/engineering-status.md",
            ROOT / "docs/references.md",
            ROOT / "docs/FRONTIER_VS_ESTABLISHED.md",
        ]
        for path in md_targets:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for target in link.findall(line):
                    if target.startswith(("http", "https", "mailto", "#", "/")):
                        continue
                    relative = target.split("#")[0]
                    if not relative or "DDnn" in relative:
                        continue
                    resolved = (path.parent / relative).resolve()
                    with self.subTest(path=str(path), line=number, target=target):
                        self.assertTrue(resolved.is_relative_to(repo_real), f"{target} escapes OCE repo")
                        self.assertTrue(resolved.exists(), f"{path}:{number}: broken link {target}")

    def test_oce_consolidation_and_live_targets(self):
        with (ROOT / "pyproject.toml").open("rb") as handle:
            project = tomllib.load(handle)
        self.assertEqual(project["project"]["name"], "open-construction-equipment")
        self.assertEqual(project["project"]["scripts"]["oce"], "open_construction_equipment.cli:main")
        self.assertTrue((ROOT / "src/open_construction_equipment/acms_corpus.py").is_file())

        # Verify live OCE CTL-01 files supply ACMS-IF-030 provenance (no vendored references/oce-ctl01/)
        self.assertFalse((ACMS / "references/oce-ctl01").exists())
        di_text = (ROOT / "hardware/ctl01/design-inputs.json").read_text(encoding="utf-8")
        icd_text = (ROOT / "hardware/ctl01/interface-control.md").read_text(encoding="utf-8")
        for token in ("DI-MASS-001", "DI-ROC-001"):
            self.assertIn(token, di_text)
        for token in ("IF-MEC-003", "IF-MEC-004", "IF-SRV-001"):
            self.assertIn(token, icd_text)
        with REGISTER.open(newline="", encoding="utf-8") as handle:
            row = next(r for r in csv.DictReader(handle) if r["interface_id"] == "ACMS-IF-030")
        self.assertEqual(row["authority"], "ctl01-interface-control")
        for source in ("di-mass-001", "di-roc-001", "if-mec-003", "if-mec-004", "if-srv-001"):
            self.assertIn(source, row["evidence_artifact"])

        # Live OCE docs links exist in projects/acms01/README.md
        readme = PROJECT_README.read_text(encoding="utf-8")
        for expected_link in (
            "../../docs/acms-workcell.html",
            "../../docs/acms-engineering.html",
            "../../docs/acms-room-assembly.md",
            "../../docs/acms-service-bay.md",
            "../../docs/acms-oce-engineering.md",
            "../../docs/validation-and-release.md",
            "../../docs/engineering-status.md",
            "../../docs/references.md",
            "../../projects/bunker01/README.md",
        ):
            self.assertIn(expected_link, readme)

    def test_studio_html_spdx_csp_and_bundle_alignment(self):
        for rel in ("docs/acms-workcell.html", "docs/acms-engineering.html"):
            with self.subTest(html=rel):
                text = (ROOT / rel).read_text(encoding="utf-8")
                self.assertTrue(text.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n"))
                self.assertTrue(text.isascii())
                self.assertNotIn('href="../', text)
                self.assertNotIn('src="../', text)
                csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', text)
                self.assertIsNotNone(csp)
                self.assertIn("default-src 'none'", csp.group(1))
                self.assertIn("script-src 'sha256-", csp.group(1))
                self.assertIn("LICENSE", text)
                self.assertIn("NOTICE.md", text)
                self.assertIn("LICENSES/", text)

        workcell_html = (ROOT / "docs/acms-workcell.html").read_text(encoding="utf-8")
        match = re.search(
            r'<script type="application/json" id="acms-bundle">\n(.*?)\n</script>',
            workcell_html,
            re.S,
        )
        self.assertIsNotNone(match)
        acms = json.loads(match.group(1))
        self.assertEqual(acms["status"], "DOES NOT SERVE")
        self.assertEqual((acms["gate_count"], acms["gates_passed"], acms["gates_signed"]), (12, 0, 0))
        self.assertEqual((acms["gates_unsigned"], acms["gates_superseded"], acms["gates_withdrawn"]), (12, 0, 0))
        self.assertEqual((acms["register_rows"], acms["register_fields"]), (61, 13))
        self.assertEqual(acms["matrix"], {"met": 2, "partly": 18, "not_met": 8})
        self.assertEqual(acms["m1_miss_points"], "38.01")
        self.assertEqual(acms["construction_multiple"], "4.02")
        for rel in acms["links"].values():
            self.assertFalse(rel.startswith("/"), rel)
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_evidence_schema_cyber_and_gate_acceptance_contracts(self):
        schema = (ACMS / "system/evidence-schema.md").read_text(encoding="utf-8")
        self.assertIn("ACMS-EV-3.0", schema)
        self.assertIn("RFC 8785 canonical bytes", schema)
        self.assertIn("pending_witness", schema)
        cyber = (ACMS / "system/cyber-acceptance-matrix.md").read_text(encoding="utf-8")
        cy_rows = [line for line in cyber.splitlines() if line.startswith("| CY-")]
        self.assertEqual(len(cy_rows), 26)
        template = (ACMS / "templates/gate-acceptance.md").read_text(encoding="utf-8")
        self.assertIn("system/gate-acceptances/<gate>-<YYYY-MM-DD>-<initials>.md", template)
        self.assertIn("64-hex SHA-256", template)
        path = "system/gate-acceptances/g5a-2027-01-15-js.md"
        digest = "a" * 64
        self.assertEqual(parse_acceptance_evidence(f"note; {path} {digest}; ok"), (path, digest))
        with self.assertRaises(AssertionError):
            parse_acceptance_evidence(f"{path}; {digest}")


if __name__ == "__main__":
    unittest.main()
