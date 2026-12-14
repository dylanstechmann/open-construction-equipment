# SPDX-License-Identifier: Apache-2.0
"""Adversarial tests for the strict ACMS-01 corpus checker and CLI wrappers.

Each mutation runs against a strictly scoped temporary copy of ``projects/acms01/``
and its live OCE target files; the checked-in repository is never edited.
Tests assert controlled errors rather than tracebacks.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

from open_construction_equipment.acms_corpus import check_corpus, load_corpus
from open_construction_equipment.acms_workcell_studio import (
    check_corpus_with_studio,
    workcell_studio_path,
    write_workcell_studio,
)
from open_construction_equipment.validation import validate_repository

LIVE_OCE_FILES = (
    "hardware/ctl01/design-inputs.json",
    "hardware/ctl01/interface-control.md",
    "docs/decisions/ADR-0001-electric-compact-track-loader.md",
    "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
    "docs/validation-and-release.md",
    "docs/system-architecture.md",
    "docs/fabrication-economics.md",
    "docs/engineering-status.md",
    "docs/repository-validation.md",
    "docs/references.md",
    "docs/autonomy.md",
    "docs/terminology.md",
    "docs/index.html",
    "docs/acms-workcell.html",
    "docs/acms-engineering.html",
    "docs/acms-supply-equipment.html",
    "docs/acms-service-bay.md",
    "docs/acms-room-assembly.md",
    "docs/acms-oce-engineering.md",
    "docs/service-bay-preview.jpg",
    "docs/room-assembly-preview.jpg",
    "docs/service-bay-cutaway.glb",
    "docs/room-assembly.glb",
    "projects/bunker01/README.md",
    "projects/bunker01/requirements.md",
    "projects/bunker01/architecture.md",
    "projects/bunker01/safety.md",
    "projects/bunker01/maintenance.md",
    "projects/bunker01/handover-requirements.md",
    "LICENSE",
    "NOTICE.md",
)

OPTIONAL_OCE_FILES = (
    "docs/acms-workcell.md",
    "docs/acms-engineering.md",
    "docs/acms-service-bay.html",
    "docs/acms-room-assembly.html",
    "docs/acms-oce-engineering.html",
)


def _ignore(_directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name in {".git", "__pycache__"}}


def _copy_scoped_acms_fixture(dst_root: Path) -> None:
    shutil.copytree(ROOT / "projects/acms01", dst_root / "projects/acms01", ignore=_ignore, dirs_exist_ok=True)
    shutil.copytree(ROOT / "LICENSES", dst_root / "LICENSES", ignore=_ignore, dirs_exist_ok=True)
    for rel in LIVE_OCE_FILES:
        src = ROOT / rel
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel in OPTIONAL_OCE_FILES:
        src = ROOT / rel
        if src.is_file():
            dst = dst_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    pkg_src = ROOT / "src/open_construction_equipment"
    pkg_dst = dst_root / "src/open_construction_equipment"
    pkg_dst.mkdir(parents=True, exist_ok=True)
    for path in pkg_src.glob("acms_*.py"):
        shutil.copy2(path, pkg_dst / path.name)


class AcmsCorpusToolingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._base_temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._base_temp.cleanup)
        cls._base_root = Path(cls._base_temp.name)
        _copy_scoped_acms_fixture(cls._base_root)

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name) / "repo"
        shutil.copytree(self._base_root, self.root)

    def run_oce(
        self,
        *args: str,
        timeout: float | None = None,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC)
        command = [sys.executable, "-m", "open_construction_equipment", *args]
        return subprocess.run(
            command,
            cwd=self.root if cwd is None else cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )

    def check(self, *, site_check: bool = False):
        if site_check:
            return check_corpus_with_studio(self.root)
        return check_corpus(self.root)

    def gates(self) -> tuple[list[str], list[dict[str, str]]]:
        with (self.root / "projects/acms01/system/gate-decision-register.csv").open(
            newline="", encoding="utf-8"
        ) as handle:
            rows = list(csv.reader(handle))
        return rows[0], [dict(zip(rows[0], row)) for row in rows[1:]]

    def write_gates(self, header: list[str], rows: list[dict[str, str]]) -> None:
        with (self.root / "projects/acms01/system/gate-decision-register.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def mutate_gate(self, gate_id: str, **changes: str) -> None:
        header, rows = self.gates()
        for row in rows:
            if row["gate"] == gate_id:
                row.update(changes)
        self.write_gates(header, rows)

    def sign(
        self,
        gate: str = "ACMS-G0",
        *,
        status: str = "signed",
        date: str = "2027-01-15",
        initials: str = "js",
        signers: list[str] | None = None,
    ) -> str:
        header, rows = self.gates()
        row = next(item for item in rows if item["gate"] == gate)
        required = [part.strip() for part in row["required_signers"].split(";")]
        signers = signers if signers is not None else required
        relative = f"system/gate-acceptances/{gate.lower().removeprefix('acms-')}-{date}-{initials}.md"
        path = self.root / "projects/acms01" / relative
        path.write_text(
            "<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n"
            f"# {gate} acceptance\n\nSigned test fixture.\n",
            encoding="utf-8",
        )
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        row.update(
            status=status,
            signed_by="; ".join(signers),
            signed_date=date,
            evidence=f"{row['evidence']}; {relative} {digest}",
        )
        self.write_gates(header, rows)
        return relative

    def sync_workcell_studio(self) -> None:
        write_workcell_studio(load_corpus(self.root, allow_missing_studio_html=True))

    def edit_text(self, relative: str, old: str, new: str) -> None:
        path = self.root / relative
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    # -- happy path -----------------------------------------------------

    def test_valid_corpus_passes(self) -> None:
        report = self.check(site_check=True)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.gate_count, 12)
        self.assertEqual(report.gates_passed, 0)
        self.assertEqual(report.gates_unsigned, 12)
        self.assertEqual(report.register_rows, 61)
        self.assertEqual(report.live_oce_targets, 11)
        self.assertEqual(report.matrix, {"MET": 2, "PARTLY": 18, "NOT MET": 8})

    def test_cli_check_json_success(self) -> None:
        result = self.run_oce("acms-check", "--root", str(self.root), "--site", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["gate_count"], 12)
        self.assertEqual(payload["gates_unsigned"], 12)
        self.assertEqual(payload["live_oce_targets"], 11)
        self.assertEqual(payload["matrix"], {"MET": 2, "PARTLY": 18, "NOT MET": 8})
        self.assertEqual(payload["errors"], [])

    def test_cli_acms_workcell_writes_only_studio_html(self) -> None:
        def files() -> set[str]:
            return {
                path.relative_to(self.root).as_posix()
                for path in self.root.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            }

        before = files()
        (self.root / "docs/acms-workcell.html").write_text("stale\n", encoding="utf-8")
        result = self.run_oce("acms-workcell", "--root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        after = files()
        self.assertEqual(before, after)
        self.assertIn(
            "ACMS-01 Workcell &amp; Corpus Studio",
            (self.root / "docs/acms-workcell.html").read_text(encoding="utf-8"),
        )

    def test_cli_usage_exit_2(self) -> None:
        result = self.run_oce()
        self.assertEqual(result.returncode, 2)

    def test_workcell_on_invalid_corpus_exits_2(self) -> None:
        self.mutate_gate("ACMS-G0", status="bogus")
        out = self.root / "out.html"
        result = self.run_oce("acms-workcell", "--root", str(self.root), "--out", str(out))
        self.assertEqual(result.returncode, 2)
        self.assertIn("ERROR:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(out.exists())

    # -- gate register --------------------------------------------------

    def test_duplicate_gate_rejected(self) -> None:
        header, rows = self.gates()
        rows.insert(1, dict(rows[0]))
        self.write_gates(header, rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "13 rows" in error for error in report.errors), report.errors)

    def test_missing_gate_rejected(self) -> None:
        header, rows = self.gates()
        rows.pop()
        self.write_gates(header, rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "11 rows" in error for error in report.errors), report.errors)

    def test_unknown_gate_id_rejected(self) -> None:
        self.mutate_gate("ACMS-G7", gate="ACMS-G8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "order/IDs" in error for error in report.errors), report.errors)

    def test_unknown_status_rejected(self) -> None:
        self.mutate_gate("ACMS-G0", status="passed")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "status 'passed'" in error for error in report.errors), report.errors)

    def test_unsigned_with_signer_rejected(self) -> None:
        self.mutate_gate("ACMS-G0", signed_by="owner", signed_date="2027-01-15")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "unsigned gate has signer or date" in error for error in report.errors), report.errors)

    def test_signed_missing_required_signer_rejected(self) -> None:
        self.sign("ACMS-G3", signers=["competent person"])
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "signed_by differs" in error for error in report.errors), report.errors)

    def test_signed_extra_signer_rejected(self) -> None:
        self.sign("ACMS-G0", signers=["owner", "stranger"])
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "signed_by differs" in error for error in report.errors), report.errors)

    def test_signed_bad_date_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        header, rows = self.gates()
        row = next(item for item in rows if item["gate"] == "ACMS-G0")
        row["signed_date"] = "2027-02-30"
        row["evidence"] = row["evidence"].replace("2027-01-15", "2027-02-30")
        (self.root / "projects/acms01" / relative).rename(
            self.root / "projects/acms01" / relative.replace("2027-01-15", "2027-02-30")
        )
        self.write_gates(header, rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "not ISO" in error for error in report.errors), report.errors)

    def test_signed_missing_acceptance_file_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        (self.root / "projects/acms01" / relative).unlink()
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "acceptance file missing" in error for error in report.errors), report.errors)

    def test_signed_hash_mismatch_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        path = self.root / "projects/acms01" / relative
        path.write_text(path.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "SHA-256 mismatch" in error for error in report.errors), report.errors)

    def test_signed_path_and_digest_must_share_segment(self) -> None:
        relative = self.sign("ACMS-G0")
        header, rows = self.gates()
        row = next(item for item in rows if item["gate"] == "ACMS-G0")
        digest = row["evidence"].rsplit(" ", 1)[1]
        row["evidence"] = f"{relative}; {digest}"
        self.write_gates(header, rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "canonical segment" in error for error in report.errors), report.errors)

    def test_noncanonical_acceptance_path_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        canonical = self.root / "projects/acms01" / relative
        noncanonical = self.root / "projects/acms01/system/gate-acceptances/G0-2027-01-15-js.md"
        canonical.rename(noncanonical)
        header, rows = self.gates()
        row = next(item for item in rows if item["gate"] == "ACMS-G0")
        row["evidence"] = row["evidence"].replace(
            relative,
            noncanonical.relative_to(self.root / "projects/acms01").as_posix(),
        )
        self.write_gates(header, rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("acceptances:") and "non-canonical" in error for error in report.errors), report.errors)

    def test_signed_gate_increments_pass_count(self) -> None:
        self.sign("ACMS-G0")
        self.sync_workcell_studio()
        report = self.check(site_check=True)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual((report.gates_passed, report.gates_unsigned), (1, 11))

    def test_superseded_and_withdrawn_accounting(self) -> None:
        self.sign("ACMS-G0", status="signed")
        self.sign("ACMS-G1", status="superseded")
        self.sign("ACMS-G2", status="withdrawn")
        self.sync_workcell_studio()
        report = self.check(site_check=True)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.gates_passed, 1)
        self.assertEqual(report.gates_superseded, 1)
        self.assertEqual(report.gates_withdrawn, 1)
        self.assertEqual(report.gates_unsigned, 9)
        self.assertEqual(
            report.gates_signed + report.gates_unsigned + report.gates_superseded + report.gates_withdrawn,
            12,
        )

    def test_malformed_gate_header_rejected(self) -> None:
        path = self.root / "projects/acms01/system/gate-decision-register.csv"
        text = path.read_text(encoding="utf-8")
        text = text.replace("gate,decision,status", "gate,status,decision", 1)
        path.write_text(text, encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "header" in error for error in report.errors), report.errors)

    def test_blank_required_gate_cell_rejected(self) -> None:
        self.mutate_gate("ACMS-G0", decision="")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(
            any(error.startswith("gates:") and "blank decision" in error for error in report.errors),
            report.errors,
        )

    def test_duplicate_required_signer_rejected(self) -> None:
        self.mutate_gate("ACMS-G0", required_signers="owner; owner")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(
            any(error.startswith("gates:") and "duplicate required signer" in error for error in report.errors),
            report.errors,
        )

    def test_duplicate_signed_name_rejected(self) -> None:
        self.sign("ACMS-G3")
        self.mutate_gate(
            "ACMS-G3",
            signed_by="competent person; competent person; lift director; safety engineer; security lead; privacy lead",
        )
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(
            any(error.startswith("gates:") and "duplicate signed_by" in error for error in report.errors),
            report.errors,
        )

    def test_short_gate_row_rejected(self) -> None:
        path = self.root / "projects/acms01/system/gate-decision-register.csv"
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        rows[1] = rows[1][:-1]
        with path.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") and "row width" in error for error in report.errors), report.errors)

    def test_matrix_header_drift_rejected(self) -> None:
        self.edit_text(
            "projects/acms01/system/reference-compliance-matrix.md",
            "| Brief requirement (paraphrase) |",
            "| Brief requirement |",
        )
        report = self.check()
        self.assertTrue(any(error.startswith("matrix:") and "header" in error for error in report.errors), report.errors)

    def test_matrix_separator_drift_rejected(self) -> None:
        self.edit_text(
            "projects/acms01/system/reference-compliance-matrix.md",
            "|---|---|---|---|---|",
            "|---|--x|---|---|",
        )
        report = self.check()
        self.assertTrue(any(error.startswith("matrix:") and "separator" in error for error in report.errors), report.errors)

    def test_matrix_row_width_rejected(self) -> None:
        path = self.root / "projects/acms01/system/reference-compliance-matrix.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        index = next(number for number, line in enumerate(lines) if line.startswith("| Complete buildings"))
        lines[index] = lines[index].replace(" | ", " ", 1)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report = self.check()
        self.assertTrue(any(error.startswith("matrix:") and "row width" in error for error in report.errors), report.errors)

    # -- matrix, ledger and other owners --------------------------------

    def test_matrix_count_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/reference-compliance-matrix.md", "| MET |", "| PARTLY |")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("matrix:") and "counts" in error for error in report.errors), report.errors)

    def test_matrix_summary_drift_rejected(self) -> None:
        self.edit_text(
            "projects/acms01/system/reference-compliance-matrix.md",
            "**Summary:** 2 MET, 18 PARTLY, 8 NOT MET of 28 rows",
            "**Summary:** 2 MET, 18 PARTLY, 8 NOT MET of 29 rows",
        )
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("matrix:") and "summary disagrees" in error for error in report.errors), report.errors)

    def test_matrix_row_drift_rejected(self) -> None:
        path = self.root / "projects/acms01/system/reference-compliance-matrix.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        index = next(number for number, line in enumerate(lines) if line.startswith("| Complete buildings"))
        del lines[index]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("matrix:") and "27 rows" in error for error in report.errors), report.errors)

    def test_ledger_arithmetic_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger.csv", "owner,total,usd,1150920,1798010,sum", "owner,total,usd,1150921,1798010,sum")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("ledger:") and "components sum" in error for error in report.errors), report.errors)

    def test_ledger_duplicate_rejected_keeps_42_rows(self) -> None:
        path = self.root / "projects/acms01/system/cost-ledger.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines.insert(2, lines[1])
        lines.pop()
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with path.open(newline="", encoding="utf-8") as handle:
            self.assertEqual(len(list(csv.reader(handle))), 43)
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(
            any(
                error.startswith("ledger:")
                and "duplicate key" in error
                and "first at line 2" in error
                for error in report.errors
            ),
            report.errors,
        )

    def test_utility_hard_memo_arithmetic_validated(self) -> None:
        self.edit_text(
            "projects/acms01/system/cost-ledger.csv",
            "utility,hard_multiple_over_floor_memo,multiple,3.16,3.16",
            "utility,hard_multiple_over_floor_memo,multiple,3.17,3.16",
        )
        report = self.check()
        self.assertTrue(
            any(error.startswith("ledger:") and "utility/amount_30y" in error and "hard multiple" in error for error in report.errors),
            report.errors,
        )

    def test_utility_hard_percent_validated(self) -> None:
        self.edit_text(
            "projects/acms01/system/cost-ledger.csv",
            "utility,hard_percent_of_conventional_hard_memo,percent,70.21,70.21",
            "utility,hard_percent_of_conventional_hard_memo,percent,70.22,70.21",
        )
        report = self.check()
        self.assertTrue(
            any(error.startswith("ledger:") and "utility/amount_30y" in error and "hard percent" in error for error in report.errors),
            report.errors,
        )

    def test_utility_phase_premium_multiple_validated(self) -> None:
        self.edit_text(
            "projects/acms01/system/cost-ledger.csv",
            "utility,phase_multiple_over_premium_floor_memo,multiple,3.63,3.63",
            "utility,phase_multiple_over_premium_floor_memo,multiple,3.64,3.63",
        )
        report = self.check()
        self.assertTrue(
            any(error.startswith("ledger:") and "utility/amount_30y" in error and "phase premium multiple" in error for error in report.errors),
            report.errors,
        )

    def test_utility_hard_memo_horizons_must_agree(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger.csv", "utility,hard_memo,usd,189557,189557", "utility,hard_memo,usd,189557,189556")
        report = self.check()
        self.assertTrue(
            any(error.startswith("ledger:") and "utility/hard_memo" in error and "30y and 60y" in error for error in report.errors),
            report.errors,
        )

    def test_hard_input_sum_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "shared,hard.sum,usd,189557", "shared,hard.sum,usd,189558")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "hard component sum drift" in error for error in report.errors), report.errors)

    def test_refit_constant_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "shared,refit.amount_per_event,usd,46000", "shared,refit.amount_per_event,usd,45000")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "constant drift" in error for error in report.errors), report.errors)

    def test_refit_ledger_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger.csv", "utility,refits,usd,92000,230000", "utility,refits,usd,92000,240000")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "utility/refits/amount_60y" in error for error in report.errors), report.errors)

    def test_fleet_constant_drift_rejected(self) -> None:
        self.edit_text(
            "projects/acms01/system/cost-ledger-inputs.csv",
            "shared,hard.fleet_capital_service,usd,4322",
            "shared,hard.fleet_capital_service,usd,4300",
        )
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "constant drift" in error for error in report.errors), report.errors)

    def test_fleet_ledger_drift_rejected(self) -> None:
        self.edit_text(
            "projects/acms01/system/cost-ledger.csv",
            "owner,fleet_capital_service,usd,125338,255000",
            "owner,fleet_capital_service,usd,125000,255000",
        )
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "owner/fleet_capital_service/amount_30y" in error for error in report.errors), report.errors)

    def test_repair_rate_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "shared,major_repairs.rate,fraction,0.80", "shared,major_repairs.rate,fraction,0.79")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "constant drift" in error for error in report.errors), report.errors)

    def test_repair_ledger_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger.csv", "utility,major_repairs,usd,47328,94656", "utility,major_repairs,usd,47329,94656")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "utility/major_repairs/amount_30y" in error for error in report.errors), report.errors)

    def test_finance_rate_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "owner,finance.nominal_rate,fraction,0.0721", "owner,finance.nominal_rate,fraction,0.0722")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "owner unrounded payment drift" in error for error in report.errors), report.errors)

    def test_utility_finance_rate_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "utility,finance.nominal_rate,fraction,0.055", "utility,finance.nominal_rate,fraction,0.056")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "utility unrounded payment drift" in error for error in report.errors), report.errors)

    def test_finance_ltv_and_down_must_sum_to_one(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "owner,finance.down,fraction,0.10", "owner,finance.down,fraction,0.11")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "ltv plus down is not exactly 1" in error for error in report.errors), report.errors)

    def test_finance_principal_must_follow_ltv(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "owner,finance.principal,usd,216704.70", "owner,finance.principal,usd,216705.70")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "principal is not phase x ltv" in error for error in report.errors), report.errors)

    def test_rounded_payment_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "owner,finance.payment,usd,1472.43", "owner,finance.payment,usd,1472.44")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "owner rounded payment drift" in error for error in report.errors), report.errors)

    def test_rounded_interest_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "utility,finance.interest,usd,226248", "utility,finance.interest,usd,226249")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "utility rounded interest drift" in error for error in report.errors), report.errors)

    def test_input_bad_basis_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "shared,hard.materials,usd,143000,", "shared,hard.materials,usd,143000,;")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("inputs:") and "bad basis" in error for error in report.errors), report.errors)

    def test_ledger_zero_conventional_is_controlled(self) -> None:
        path = self.root / "projects/acms01/system/cost-ledger.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if line.startswith("owner,conventional,usd,"):
                fields = line.split(",")
                fields[3] = "0"
                fields[4] = "0"
                lines[index] = ",".join(fields)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("ledger:") and "DivisionByZero" in error for error in report.errors), report.errors)
        self.assertTrue(all("Traceback" not in error for error in report.errors))

    def test_baseline_missing_source_is_controlled(self) -> None:
        self.edit_text("projects/acms01/system/cost-ledger-inputs.csv", "shared,phase,usd,240783", "shared,absent,usd,240783")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("baselines:") and "KeyError" in error for error in report.errors), report.errors)

    def test_baseline_drift_rejected(self) -> None:
        self.edit_text("projects/acms01/system/cost-baseline-register.csv", "BL-001,phase,240783", "BL-001,phase,240784")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("baselines:") and "BL-001" in error for error in report.errors), report.errors)

    def test_interface_count_drift_rejected(self) -> None:
        path = self.root / "projects/acms01/system/interface-register.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        del lines[-1]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("interfaces:") and "60 rows" in error for error in report.errors), report.errors)

    def test_interface_duplicate_rejected(self) -> None:
        path = self.root / "projects/acms01/system/interface-register.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines.insert(2, lines[1])
        del lines[-1]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("interfaces:") and "duplicate interface" in error for error in report.errors), report.errors)

    def test_interface_gate_order_rejected(self) -> None:
        self.edit_text("projects/acms01/system/interface-register.csv", "ACMS-G3/ACMS-G4B/ACMS-G5A", "ACMS-G4B/ACMS-G3/ACMS-G5A")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("interfaces:") and "out of order" in error for error in report.errors), report.errors)

    # -- pins, live OCE targets, links, tokens --------------------------

    def test_brief_pin_tamper_rejected(self) -> None:
        path = self.root / "projects/acms01/BRIEF.sha256"
        text = path.read_text(encoding="utf-8")
        path.write_text(("0" if text[0] != "0" else "1") + text[1:], encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("brief:") and "brief pin" in error for error in report.errors), report.errors)

    def test_live_oce_target_missing_or_tampered_rejected(self) -> None:
        (self.root / "docs/decisions/ADR-0002-independent-safety-and-simulation.md").unlink()
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(
            any(error.startswith("live_oce_targets:") and "ADR-0002" in error for error in report.errors),
            report.errors,
        )

        # Restore ADR-0002, tamper with design-inputs.json license id
        shutil.copy2(
            ROOT / "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
            self.root / "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
        )
        di_path = self.root / "hardware/ctl01/design-inputs.json"
        di_path.write_text(
            di_path.read_text(encoding="utf-8").replace('"CERN-OHL-S-2.0"', '"MIT"'),
            encoding="utf-8",
        )
        report2 = self.check()
        self.assertFalse(report2.ok)
        self.assertTrue(
            any(error.startswith("live_oce_targets:") and "CERN-OHL-S-2.0" in error for error in report2.errors),
            report2.errors,
        )

    def test_missing_link_rejected(self) -> None:
        path = self.root / "projects/acms01/README.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n[missing](docs/nowhere.md)\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("links:") and "docs/nowhere.md" in error for error in report.errors), report.errors)

    def test_retired_vendor_and_host_path_tokens_rejected(self) -> None:
        path = self.root / "projects/acms01/deep-dives/README.md"
        orig = path.read_text(encoding="utf-8")
        path.write_text(orig + "\nreferences/oce-ctl01\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("tokens:") and "references/oce-ctl01" in error for error in report.errors), report.errors)

        path.write_text(orig + "\n/home/testuser/private\n", encoding="utf-8")
        report_host = self.check()
        self.assertFalse(report_host.ok)
        self.assertTrue(any(error.startswith("tokens:") and "host-specific path" in error for error in report_host.errors), report_host.errors)

    def test_acceptance_store_unknown_gate_rejected(self) -> None:
        (self.root / "projects/acms01/system/gate-acceptances/g9-2027-01-15-js.md").write_text("# bad gate\n", encoding="utf-8")
        report = self.check()
        self.assertTrue(
            any(error.startswith("acceptances:") and "unknown gate token 'g9'" in error for error in report.errors),
            report.errors,
        )

    def test_acceptance_store_impossible_date_rejected(self) -> None:
        (self.root / "projects/acms01/system/gate-acceptances/g0-2027-02-30-js.md").write_text("# bad date\n", encoding="utf-8")
        report = self.check()
        self.assertTrue(any(error.startswith("acceptances:") and "bad date" in error for error in report.errors), report.errors)

    def test_acceptance_store_missing_readme_rejected(self) -> None:
        (self.root / "projects/acms01/system/gate-acceptances/README.md").unlink()
        report = self.check()
        self.assertTrue(any(error.startswith("acceptances:") and "README.md" in error for error in report.errors), report.errors)

    def test_tree_escape_link_rejected(self) -> None:
        path = self.root / "projects/acms01/deep-dives/README.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n[escape](../../../../escape.md)\n", encoding="utf-8")
        report = self.check()
        self.assertTrue(
            any(error.startswith("links:") and "escapes the tree" in error and "'../../../../escape.md'" in error for error in report.errors),
            report.errors,
        )

    def test_wrong_acceptance_gate_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        self.edit_text("projects/acms01/system/gate-decision-register.csv", relative, relative.replace("/g0-", "/g1-"))
        report = self.check()
        self.assertTrue(any(error.startswith("gates:") and "acceptance gate 'g1'" in error for error in report.errors), report.errors)

    def test_wrong_acceptance_date_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        self.edit_text("projects/acms01/system/gate-decision-register.csv", relative, relative.replace("2027-01-15", "2027-01-16"))
        report = self.check()
        self.assertTrue(any(error.startswith("gates:") and "acceptance date" in error for error in report.errors), report.errors)

    def test_double_acceptance_evidence_rejected(self) -> None:
        relative = self.sign("ACMS-G0")
        header, rows = self.gates()
        row = next(item for item in rows if item["gate"] == "ACMS-G0")
        digest = row["evidence"].rsplit(" ", 1)[1]
        row["evidence"] = f"{row['evidence']}; {relative} {digest}"
        self.write_gates(header, rows)
        report = self.check()
        self.assertTrue(
            any(error.startswith("gates:") and "expected one acceptance path" in error for error in report.errors),
            report.errors,
        )

    def test_duplicate_input_rejected(self) -> None:
        path = self.root / "projects/acms01/system/cost-ledger-inputs.csv"
        path.write_text(path.read_text(encoding="utf-8") + "shared,hard.transport,usd,3003,assumption duplicate\n", encoding="utf-8")
        report = self.check()
        self.assertTrue(any(error.startswith("inputs:") and "duplicate key" in error for error in report.errors), report.errors)

    def test_two_faults_aggregate(self) -> None:
        self.mutate_gate("ACMS-G0", status="bogus")
        self.edit_text(
            "projects/acms01/system/reference-compliance-matrix.md",
            "| Brief requirement (paraphrase) |",
            "| Brief requirement |",
        )
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("gates:") for error in report.errors), report.errors)
        self.assertTrue(any(error.startswith("matrix:") for error in report.errors), report.errors)
        self.assertGreaterEqual(len(report.errors), 2)

    def test_failed_json_returns_1_with_all_errors(self) -> None:
        self.mutate_gate("ACMS-G0", status="bogus")
        self.edit_text(
            "projects/acms01/system/reference-compliance-matrix.md",
            "| Brief requirement (paraphrase) |",
            "| Brief requirement |",
        )
        result = self.run_oce("acms-check", "--root", str(self.root), "--json")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertTrue(any(error.startswith("gates:") for error in payload["errors"]), payload["errors"])
        self.assertTrue(any(error.startswith("matrix:") for error in payload["errors"]), payload["errors"])

    def test_missing_generated_page_rejected(self) -> None:
        page = self.root / "docs/acms-workcell.html"
        page.unlink()
        report = self.check(site_check=True)
        self.assertTrue(any(error == "site: docs/acms-workcell.html is missing" for error in report.errors), report.errors)
        self.assertFalse(page.exists(), "check must not write the page")

    def test_corrupt_generated_page_rejected_without_rewrite(self) -> None:
        page = self.root / "docs/acms-workcell.html"
        drifted = page.read_bytes() + b"drift\n"
        page.write_bytes(drifted)
        report = self.check(site_check=True)
        self.assertTrue(
            any(error == "site: docs/acms-workcell.html differs from the rendered corpus" for error in report.errors),
            report.errors,
        )
        self.assertEqual(page.read_bytes(), drifted)

    def test_check_config_error_exits_2(self) -> None:
        for marker in (
            "projects/acms01/BRIEF.md",
            "projects/acms01/BRIEF.sha256",
            "projects/acms01/system/gate-decision-register.csv",
            "projects/acms01/system/interface-register.csv",
        ):
            (self.root / marker).unlink()
        result = self.run_oce("acms-check", "--root", str(self.root))
        self.assertEqual(result.returncode, 2)
        self.assertIn("lacks ACMS-01 corpus markers", result.stderr)

    def test_workcell_output_directory_exits_2(self) -> None:
        out = self.root / "outdir"
        out.mkdir()
        result = self.run_oce("acms-workcell", "--root", str(self.root), "--out", str(out))
        self.assertEqual(result.returncode, 2)
        self.assertIn("ERROR:", result.stderr)

    def test_workcell_output_symlink_exits_2(self) -> None:
        real = self.root / "real.html"
        real.write_text("x\n", encoding="utf-8")
        link = self.root / "link.html"
        link.symlink_to(real)
        result = self.run_oce("acms-workcell", "--root", str(self.root), "--out", str(link))
        self.assertEqual(result.returncode, 2)
        self.assertIn("symlink", result.stderr)
        self.assertEqual(real.read_text(encoding="utf-8"), "x\n")

    def test_workcell_relative_out_resolves_against_root(self) -> None:
        with tempfile.TemporaryDirectory() as ext_tmp:
            ext_cwd = Path(ext_tmp)
            result = self.run_oce(
                "acms-workcell",
                "--root",
                str(self.root),
                "--out",
                "alt/deep/page.html",
                cwd=ext_cwd,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((ext_cwd / "alt/deep/page.html").is_file())
            self.assertFalse((self.root / "alt/deep/page.html").exists())
        self.assertEqual(workcell_studio_path(self.root, "alt/deep/page.html"), self.root / "alt/deep/page.html")

    def test_acceptance_store_noncanonical_filename_rejected(self) -> None:
        (self.root / "projects/acms01/system/gate-acceptances/G0-BAD.md").write_text("# bad\n", encoding="utf-8")
        report = self.check()
        self.assertFalse(report.ok)
        self.assertTrue(any(error.startswith("acceptances:") and "non-canonical filename" in error for error in report.errors), report.errors)

    def _assert_acms_check_exits_2(self, *, label: str) -> None:
        for site in (False, True):
            args = ["acms-check", "--root", str(self.root)]
            if site:
                args.append("--site")
            with self.subTest(case=label, site=site):
                result = self.run_oce(*args, timeout=30)
                self.assertEqual(result.returncode, 2, f"stderr={result.stderr!r} stdout={result.stdout!r}")
                self.assertIn("ERROR:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("Traceback", result.stdout)

    def test_acms_check_fifo_target_exits_2_without_hanging(self) -> None:
        if not hasattr(os, "mkfifo"):
            self.skipTest("platform lacks os.mkfifo")
        for rel in ("docs/acms-workcell.html", "docs/acms-engineering.html", "docs/acms-supply-equipment.html"):
            target = self.root / rel
            backup = target.read_bytes()
            target.unlink()
            try:
                os.mkfifo(target)
                self._assert_acms_check_exits_2(label=f"fifo:{rel}")
            finally:
                target.unlink(missing_ok=True)
                target.write_bytes(backup)

    def test_acms_check_poisoned_docs_paths_exit_2(self) -> None:
        for rel in ("docs/acms-workcell.html", "docs/acms-engineering.html", "docs/acms-supply-equipment.html"):
            target = self.root / rel
            backup = target.read_bytes()
            for kind in ("dangling_symlink", "directory"):
                target.unlink()
                try:
                    if kind == "dangling_symlink":
                        target.symlink_to(self.root / "docs/does-not-exist.html")
                    else:
                        target.mkdir()
                    self._assert_acms_check_exits_2(label=f"{kind}:{rel}")
                finally:
                    if target.is_symlink() or not target.is_dir():
                        target.unlink(missing_ok=True)
                    else:
                        target.rmdir()
                    target.write_bytes(backup)

        docs_dir = self.root / "docs"
        real_docs = self.root / "_docs_real"
        docs_dir.rename(real_docs)
        try:
            docs_dir.symlink_to(real_docs)
            self._assert_acms_check_exits_2(label="symlinked_parent:docs")
        finally:
            if docs_dir.is_symlink():
                docs_dir.unlink()
            real_docs.rename(docs_dir)

    def test_validate_repository_detects_acms_corpus_scad_and_studio_tamper(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-acms-val-tamper-") as tmp:
            repo_copy = Path(tmp) / "repo"
            shutil.copytree(
                ROOT,
                repo_copy,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "builds", ".pytest_cache", "dist", "build", "*.egg-info"),
            )
            # 1. Corrupt ACMS BRIEF.md -> status failed, acmsCorpusChecked == 0
            brief = repo_copy / "projects/acms01/BRIEF.md"
            orig_brief = brief.read_bytes()
            brief.write_bytes(orig_brief + b"\ntampered\n")
            rep_brief = validate_repository(repo_copy)
            self.assertEqual(rep_brief["status"], "failed")
            self.assertEqual(rep_brief["acmsCorpusChecked"], 0)
            brief.write_bytes(orig_brief)

            # 2. Corrupt ACMS .scad -> status failed
            scad = repo_copy / "projects/acms01/cad/room-assembly.scad"
            orig_scad = scad.read_bytes()
            scad.write_text("// SPDX-License-Identifier: CERN-OHL-S-2.0\nmodule broken() {\n", encoding="utf-8")
            rep_scad = validate_repository(repo_copy)
            self.assertEqual(rep_scad["status"], "failed")
            scad.write_bytes(orig_scad)

            # 3. Corrupt ACMS studio HTML -> status failed, acmsStudiosChecked < 3
            studio = repo_copy / "docs/acms-supply-equipment.html"
            orig_studio = studio.read_bytes()
            studio.write_bytes(orig_studio + b"<!-- tamper -->\n")
            rep_studio = validate_repository(repo_copy)
            self.assertEqual(rep_studio["status"], "failed")
            self.assertLess(rep_studio["acmsStudiosChecked"], 3)
            studio.write_bytes(orig_studio)

    def test_errors_are_controlled_strings(self) -> None:
        self.mutate_gate("ACMS-G0", status="bogus")
        report = self.check()
        self.assertTrue(all(isinstance(error, str) and "Traceback" not in error for error in report.errors))

    def test_acms_io_rejects_nonexistent_dotdot_symlink_bypass(self) -> None:
        from open_construction_equipment.acms_io import atomic_write_bytes, validate_html_out_path

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            outside = base / "outside"
            repo.mkdir()
            outside.mkdir()
            (repo / "sym_dir").symlink_to(outside)
            outside_file = outside / "target.html"
            outside_file.write_text("orig\n", encoding="ascii")
            (repo / "sym_file.html").symlink_to(outside_file)

            evil_dir = repo / "nonexistent" / ".." / "sym_dir" / "pwned.html"
            err = validate_html_out_path(evil_dir, root=repo)
            self.assertIsNotNone(err)
            self.assertIn("symlink", str(err))
            with self.assertRaises(OSError):
                atomic_write_bytes(evil_dir, b"owned", root=repo)
            self.assertFalse((outside / "pwned.html").exists())
            self.assertFalse((repo / "nonexistent").exists())

            evil_file = repo / "nonexistent" / ".." / "sym_file.html"
            err_file = validate_html_out_path(evil_file, root=repo)
            self.assertIsNotNone(err_file)
            self.assertIn("symlink", str(err_file))
            with self.assertRaises(OSError):
                atomic_write_bytes(evil_file, b"owned", root=repo)
            self.assertEqual(outside_file.read_text(encoding="ascii"), "orig\n")

    def test_workcell_geometry_rejects_symlink_parent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            real_dir = base / "real_geom"
            real_dir.mkdir()
            (real_dir / "g.json").write_text('{"aisle_width_m": 1.45}\n', encoding="utf-8")
            sym_dir = base / "sym_geom"
            sym_dir.symlink_to(real_dir)
            proc = self.run_oce(
                "acms-workcell",
                "--root",
                str(self.root),
                "--study",
                "service-bay",
                "--geometry",
                str(sym_dir / "g.json"),
                timeout=30,
            )
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("symlink", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_acms_io_anchor_precedence_not_a_directory_and_docs_href(self) -> None:
        from unittest import mock
        from open_construction_equipment.acms_io import (
            atomic_write_bytes,
            docs_href,
            find_symlink_parent,
            validate_html_out_path,
        )

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            outside = base / "outside"
            repo.mkdir()
            outside.mkdir()
            sym_inside = repo / "sym_inside"
            sym_inside.symlink_to(outside)

            # Even if tempfile.gettempdir() points to a symlink inside repo, explicit root wins.
            with mock.patch("open_construction_equipment.acms_io.tempfile.gettempdir", return_value=str(sym_inside)):
                self.assertEqual(find_symlink_parent(sym_inside / "out.html", root=repo), sym_inside)
                err = validate_html_out_path(sym_inside / "out.html", root=repo)
                self.assertIsNotNone(err)
                self.assertIn("symlink", str(err))
                with self.assertRaises(OSError):
                    atomic_write_bytes(sym_inside / "out.html", b"x", root=repo)

                # Even with root=None, unresolved symlink $TMPDIR is never trusted as a raw anchor.
                self.assertEqual(find_symlink_parent(sym_inside / "out.html", root=None), sym_inside)

            # Regular file in parent chain triggers NotADirectoryError internally -> controlled error string.
            reg_file = repo / "regular.txt"
            reg_file.write_text("file\n", encoding="ascii")
            nad_err = validate_html_out_path(reg_file / "sub" / "out.html", root=repo)
            self.assertIsNotNone(nad_err)
            self.assertIn("cannot inspect parent directory", str(nad_err))

            # docs_href normalizes before docs/ check and resolves symlinked base_real cleanly.
            (repo / "docs").mkdir()
            sym_repo = base / "sym_repo"
            sym_repo.symlink_to(repo)
            self.assertEqual(docs_href("./docs/index.html", repo, repo / "docs"), "index.html")
            self.assertEqual(docs_href("docs/../README.md", repo, sym_repo / "docs"), "../README.md")

            # Mocked macOS (darwin) branch: allowlist /tmp, /var/tmp, /var/folders while
            # still rejecting symlinks inside /tmp and never trusting a raw symlinked $TMPDIR.
            from open_construction_equipment.acms_io import _standard_anchors

            with mock.patch("open_construction_equipment.acms_io.sys.platform", "darwin"):
                darwin_anchors = _standard_anchors()
                for expected_anchor in (
                    Path("/tmp"),
                    Path("/var/tmp"),
                    Path("/var/folders"),
                    Path("/private/tmp"),
                    Path("/private/var/tmp"),
                    Path("/private/var/folders"),
                ):
                    self.assertIn(expected_anchor, darwin_anchors)
                tmp_sub = Path(tempfile.mkdtemp(dir="/tmp", prefix="oce-darwin-anchor-"))
                evil_link = tmp_sub / "evil_link"
                try:
                    evil_link.symlink_to(outside)
                    self.assertIsNone(find_symlink_parent(tmp_sub / "out.html", root=repo))
                    self.assertEqual(find_symlink_parent(evil_link / "out.html", root=repo), evil_link)
                    with mock.patch(
                        "open_construction_equipment.acms_io.tempfile.gettempdir",
                        return_value=str(evil_link),
                    ):
                        self.assertEqual(find_symlink_parent(evil_link / "out.html", root=None), evil_link)
                finally:
                    evil_link.unlink(missing_ok=True)
                    tmp_sub.rmdir()

    def test_check_links_symlink_dotdot_schemes_ddnn_and_site_check_scoping(self) -> None:
        from unittest import mock
        from open_construction_equipment import acms_corpus
        from open_construction_equipment.acms_corpus import CorpusError, CorpusPathError, check_links

        # 1. <symlink_dir>/../README.md bypass must raise CorpusPathError even if README.md is valid.
        readme = self.root / "projects/acms01/README.md"
        orig_readme = readme.read_text(encoding="utf-8")
        sym_dir = self.root / "projects/acms01/sym_sub"
        sym_dir.symlink_to(self.root / "projects/acms01/system")
        try:
            readme.write_text(orig_readme + "\n[escape](sym_sub/../README.md)\n", encoding="utf-8")
            with self.assertRaises(CorpusPathError):
                check_links(self.root)
        finally:
            sym_dir.unlink(missing_ok=True)
            readme.write_text(orig_readme, encoding="utf-8")

        # 2. Leading slash, unsupported URI schemes, Windows drive letters, non-canonical DDnn,
        # missing/../README.md, and trailing slash / /. on regular or exempted files must fail.
        for bad_link in (
            "/etc/passwd",
            "//evil.example/a",
            "file:///etc/passwd",
            "FILE:///etc/passwd",
            "javascript:alert(1)",
            "C:/Windows/win.ini",
            "system/DDnn.md",
            "missing/../README.md",
            "goal-checks/DDnn.md/",
        ):
            try:
                readme.write_text(orig_readme + f"\n[bad]({bad_link})\n", encoding="utf-8")
                with self.assertRaises(CorpusError, msg=f"expected rejection for {bad_link}"):
                    check_links(self.root)
            finally:
                readme.write_text(orig_readme, encoding="utf-8")

        for bad_file_dir_link in ("README.md/", "README.md/.", "README.md/../README.md"):
            try:
                readme.write_text(orig_readme + f"\n[bad]({bad_file_dir_link})\n", encoding="utf-8")
                with self.assertRaises(CorpusPathError, msg=f"expected CorpusPathError for {bad_file_dir_link}") as ctx:
                    check_links(self.root)
                self.assertIn("regular file", str(ctx.exception))
                self.assertNotIn("non-regular file", str(ctx.exception))
            finally:
                readme.write_text(orig_readme, encoding="utf-8")

        # 2b. RFC 3986 case-insensitive external scheme (HTTPS://) is accepted.
        try:
            readme.write_text(orig_readme + "\n[ok](HTTPS://example.com/path)\n", encoding="utf-8")
            check_links(self.root)
        finally:
            readme.write_text(orig_readme, encoding="utf-8")

        # 2c. Relative root=Path('.') must still catch ../../../ escapes above root.
        orig_cwd = os.getcwd()
        try:
            readme.write_text(orig_readme + "\n[escape](../../../README.md)\n", encoding="utf-8")
            os.chdir(self.root)
            with self.assertRaises(CorpusError):
                check_links(Path("."))
        finally:
            os.chdir(orig_cwd)
            readme.write_text(orig_readme, encoding="utf-8")

        # 2d. Trailing slash on an exempted missing studio HTML file must still fail.
        wc_html = self.root / "docs/acms-workcell.html"
        orig_wc = wc_html.read_bytes()
        try:
            wc_html.unlink()
            readme.write_text(orig_readme + "\n[bad](../../docs/acms-workcell.html/)\n", encoding="utf-8")
            with self.assertRaises(CorpusError):
                check_links(self.root, allow_missing_studio_html=("docs/acms-workcell.html",))
        finally:
            wc_html.write_bytes(orig_wc)
            readme.write_text(orig_readme, encoding="utf-8")

        # 3. check_corpus_with_studio exempts ONLY docs/acms-workcell.html, NOT acms-engineering.html,
        # and loads the corpus exactly once on the happy path.
        orig_load = acms_corpus.load_corpus
        load_calls = 0

        def _counting_load(*args, **kwargs):
            nonlocal load_calls
            load_calls += 1
            return orig_load(*args, **kwargs)

        with mock.patch("open_construction_equipment.acms_corpus.load_corpus", side_effect=_counting_load):
            rep_ok = check_corpus_with_studio(self.root)
            self.assertTrue(rep_ok.ok, rep_ok.errors)
        self.assertEqual(load_calls, 1)

        eng_html = self.root / "docs/acms-engineering.html"
        orig_eng = eng_html.read_bytes()
        try:
            eng_html.unlink()
            rep = check_corpus_with_studio(self.root)
            self.assertFalse(rep.ok)
            self.assertTrue(any("acms-engineering.html" in err for err in rep.errors), rep.errors)
        finally:
            eng_html.write_bytes(orig_eng)


if __name__ == "__main__":
    unittest.main()
