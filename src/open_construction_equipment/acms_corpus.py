# SPDX-License-Identifier: Apache-2.0
"""Strict, offline loaders for the consolidated ACMS-01 concept corpus.

Two-root model inside the Open Construction Equipment (OCE) repository:
- ``repo_root``: OCE checkout root (used for ``check_links`` confinement, root
  ``LICENSE`` / ``NOTICE.md`` / ``LICENSES/``, and live OCE targets under
  ``hardware/ctl01/``, ``docs/``, and ``projects/bunker01/``).
- ``corpus_root = repo_root / "projects/acms01"``: ACMS-01 corpus tree
  (``BRIEF.md``, ``BRIEF.sha256``, ``WAVE-1-SUMMARY.md``, ``deep-dives/``,
  ``goal-checks/``, ``reviews/``, ``system/``, ``templates/``, ``cad/``,
  ``viewers/godot/``).

Two primary entry points:
- ``load_corpus(root)`` -> :class:`Corpus` or raises :class:`CorpusError`.
- ``check_corpus(root)`` -> :class:`CheckReport` without raising.
"""

from __future__ import annotations

from collections.abc import Iterable
import csv
import datetime
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
import hashlib
import io
import json
import os
import re
import stat
from pathlib import Path

from .config import ConfigError

GENERATED_STUDIO_HTML_RELS = (
    "docs/acms-workcell.html",
    "docs/acms-engineering.html",
    "docs/acms-supply-equipment.html",
)

GATE_ORDER = (
    "ACMS-G0",
    "ACMS-G0F",
    "ACMS-G1",
    "ACMS-G2",
    "ACMS-G3",
    "ACMS-G4A",
    "ACMS-G4B",
    "ACMS-G4C",
    "ACMS-G5A",
    "ACMS-G5",
    "ACMS-G6",
    "ACMS-G7",
)
GATE_STATUSES = ("unsigned", "signed", "superseded", "withdrawn")
GATE_HEADER = (
    "gate",
    "decision",
    "status",
    "evidence",
    "required_signers",
    "signed_by",
    "signed_date",
    "notes",
)
INTERFACE_HEADER = (
    "interface_id",
    "from_actor",
    "to_actor",
    "medium",
    "direction",
    "key_parameter",
    "authority",
    "owner",
    "verification",
    "safety_security",
    "status",
    "verification_gate",
    "evidence_artifact",
)
MATRIX_HEADER = (
    "Brief requirement (paraphrase)",
    "v1 section",
    "Status",
    "Evidence or remaining gap",
    "Closing evidence/gate",
)
LEDGER_HEADER = ("column", "line", "unit", "amount_30y", "amount_60y", "basis")
INPUTS_HEADER = ("model", "line", "unit", "value", "basis")
BASELINE_HEADER = (
    "baseline_id",
    "metric",
    "value",
    "unit",
    "version",
    "source_ref",
    "owner_decision",
    "independent_audit_status",
    "effective_date",
    "status",
    "restatement_reason",
)
P0_BUDGET_HEADER = ("phase", "line", "low_usd", "high_usd", "basis")
DRIFT_HEADER = ("drift_id", "source", "requirement", "evidence", "status", "owner", "next_gate")

MATRIX_STATUSES = ("MET", "PARTLY", "NOT MET")
MATRIX_COUNTS = {"MET": 2, "PARTLY": 18, "NOT MET": 8}
MATRIX_ROWS = 28
INTERFACE_ROWS = 61
GATE_ROWS = 12
LEDGER_ROWS = 42
CURRENT_BASELINES = 22
RESTATED_BASELINES = 11
LEDGER_OWNER_UTILITY_LINES = frozenset(
    {
        "phase",
        "interest",
        "operating_base",
        "refits",
        "fleet_capital_service",
        "major_repairs",
        "total",
        "conventional",
        "floor",
        "percent_of_conventional",
        "multiple_over_floor",
        "gap_to_floor",
        "per_net_m2",
        "conventional_hard_memo",
        "hard_memo",
        "hard_percent_of_conventional_hard_memo",
        "hard_multiple_over_floor_memo",
        "premium_floor",
        "hard_multiple_over_premium_floor_memo",
        "phase_multiple_over_premium_floor_memo",
        "m1_miss_points",
    }
)
SUMMED_LEDGER_LINES = (
    "phase",
    "interest",
    "operating_base",
    "refits",
    "fleet_capital_service",
    "major_repairs",
)

MEDIA = frozenset(
    {
        "acceptance-record",
        "access",
        "as-built",
        "bulk-powder",
        "bulk-solids",
        "cassette-pod",
        "charge-spares",
        "command-envelope",
        "container",
        "delegated-design",
        "electrical",
        "energy",
        "evidence",
        "fire-final",
        "firmware",
        "fluid-power-data",
        "frame-epoch",
        "geotechnical",
        "grid-transformer",
        "hold-down",
        "isolation",
        "key-material",
        "kit",
        "mechanical",
        "metrology",
        "metrology-record",
        "network",
        "permit-hold",
        "potable-sewer",
        "presence",
        "print-mix",
        "privacy-notice",
        "records",
        "returned-part",
        "sealed-waste",
        "security-event",
        "service-covenant",
        "spares",
        "stormwater",
        "structural-load",
        "task-state",
        "test",
        "uplift-water",
        "water-air",
        "zone-release",
        "time-attestation",
        "evidence-worm",
        "archive-receipt",
    }
)
DIRECTIONS = frozenset({"one-way", "bidirectional"})
SAFETY_VOCABULARY = frozenset({"none", "safety", "security", "both"})
INTERFACE_STATUSES = frozenset({"target", "assumption", "gate"})
AUTHORITIES = frozenset(
    {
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
)
OWNERS = frozenset(
    {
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
)
BASELINE_UNITS = frozenset({"usd", "usd/yr", "percent", "multiple", "kwh/m2", "t/m2"})
INPUT_UNITS = frozenset({"usd", "percent", "fraction", "multiple", "usd/yr", "months", "kwh/m2", "mwh", "t/m2", "t"})
LEDGER_UNITS = frozenset({"usd", "percent", "multiple"})

BASELINE_SOURCES = {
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

ACCEPTANCE_RE = re.compile(
    r"(?<![\w./-])system/gate-acceptances/(?P<gate>[a-z0-9]+)-(?P<date>\d{4}-\d{2}-\d{2})-(?P<initials>[a-z][a-z0-9]*)\.md(?![\w.-])"
)
HASH_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
ACTOR_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
INTERFACE_ID_RE = re.compile(r"^ACMS-IF-\d{3}[a-z]?$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
SPDX_HEADER = "<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->"
PY_SPDX = "# SPDX-License-Identifier: Apache-2.0"

CORPUS_REL = "projects/acms01"
ROOT_MARKERS = (
    "projects/acms01/BRIEF.md",
    "projects/acms01/BRIEF.sha256",
    "projects/acms01/system/gate-decision-register.csv",
    "projects/acms01/system/interface-register.csv",
)
LIVE_OCE_TARGETS = (
    "hardware/ctl01/design-inputs.json",
    "hardware/ctl01/interface-control.md",
    "docs/decisions/ADR-0001-electric-compact-track-loader.md",
    "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
    "docs/validation-and-release.md",
    "projects/bunker01/README.md",
    "projects/bunker01/requirements.md",
    "projects/bunker01/architecture.md",
    "projects/bunker01/safety.md",
    "projects/bunker01/maintenance.md",
    "projects/bunker01/handover-requirements.md",
)
_HOST_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_$])(?:/home/[A-Za-z0-9._-]+(?:/|(?=[\s\"'`.,;)\]])|$)|/workspace/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\|file://)",
    re.IGNORECASE,
)


class CorpusError(ConfigError):
    """Controlled validation failure carrying one or more messages."""

    def __init__(self, errors: list[str] | tuple[str, ...] | str):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = tuple(errors)
        super().__init__("; ".join(self.errors))


class CorpusPathError(CorpusError):
    """Non-regular file, symlink, FIFO, or symlinked parent encountered during validation."""


@dataclass(frozen=True)
class Gate:
    gate: str
    decision: str
    status: str
    evidence: str
    required_signers: tuple[str, ...]
    signed_by: tuple[str, ...]
    signed_date: str | None
    notes: str
    acceptance_path: str | None = None
    acceptance_sha256: str | None = None


@dataclass(frozen=True)
class Interface:
    interface_id: str
    from_actor: str
    to_actor: str
    medium: str
    direction: str
    key_parameter: str
    authority: str
    owner: str
    verification: str
    safety_security: str
    status: str
    verification_gate: tuple[str, ...]
    evidence_artifact: str


@dataclass(frozen=True)
class MatrixRow:
    requirement: str
    section: str
    status: str
    evidence: str
    closing: str


@dataclass(frozen=True)
class LedgerEntry:
    column: str
    line: str
    unit: str
    amount_30y: str
    amount_60y: str
    basis: str


@dataclass(frozen=True)
class InputEntry:
    model: str
    line: str
    unit: str
    value: str
    basis: str


@dataclass(frozen=True)
class BaselineEntry:
    baseline_id: str
    metric: str
    value: str
    unit: str
    version: str
    source_ref: str
    owner_decision: str
    audit_status: str
    effective_date: str
    status: str
    restatement: str


@dataclass(frozen=True)
class BudgetEntry:
    phase: str
    line: str
    low_usd: int
    high_usd: int
    basis: str


@dataclass(frozen=True)
class DriftEntry:
    drift_id: str
    source: str
    requirement: str
    evidence: str
    status: str
    owner: str
    next_gate: str


@dataclass(frozen=True)
class Corpus:
    root: Path
    brief_digest: str
    gates: tuple[Gate, ...]
    interfaces: tuple[Interface, ...]
    matrix: tuple[MatrixRow, ...]
    matrix_counts: dict[str, int]
    matrix_summary: str
    ledger: tuple[LedgerEntry, ...]
    inputs: tuple[InputEntry, ...]
    baselines: tuple[BaselineEntry, ...]
    budget: tuple[BudgetEntry, ...]
    drifts: tuple[DriftEntry, ...]
    live_oce_targets: tuple[str, ...]
    gate_counts: dict[str, int] = field(default_factory=dict)

    @property
    def corpus_root(self) -> Path:
        return corpus_dir(self.root)

    @property
    def ledger_index(self) -> dict[tuple[str, str], LedgerEntry]:
        return {(entry.column, entry.line): entry for entry in self.ledger}

    @property
    def input_index(self) -> dict[tuple[str, str], InputEntry]:
        return {(entry.model, entry.line): entry for entry in self.inputs}

    @property
    def interface_by_id(self) -> dict[str, Interface]:
        return {row.interface_id: row for row in self.interfaces}

    @property
    def passed_gates(self) -> int:
        return self.gate_counts.get("signed", 0)

    @property
    def verdict(self) -> str:
        return "DOES NOT SERVE"

    def construction_multiple(self) -> str:
        index = self.ledger_index
        phase = Decimal(index[("owner", "phase")].amount_30y)
        floor = Decimal(index[("owner", "floor")].amount_30y)
        return str((phase / floor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def bundle(self) -> dict[str, object]:
        index = self.ledger_index
        links = {
            "brief": f"{CORPUS_REL}/BRIEF.md",
            "project": f"{CORPUS_REL}/README.md",
            "architecture": f"{CORPUS_REL}/system/architecture-v1.md",
            "final": f"{CORPUS_REL}/goal-checks/FINAL.md",
            "gates": f"{CORPUS_REL}/system/gate-decision-register.csv",
            "resolution": f"{CORPUS_REL}/system/review-resolution.md",
            "matrix": f"{CORPUS_REL}/system/reference-compliance-matrix.md",
            "crosswalk": "docs/validation-and-release.md",
            "safety_case": f"{CORPUS_REL}/system/safety-case-v0.md",
            "cost_ledger": f"{CORPUS_REL}/system/cost-ledger.csv",
            "evidence_schema": f"{CORPUS_REL}/system/evidence-schema.md",
            "data_policy": f"{CORPUS_REL}/system/data-policy.md",
            "cyber_matrix": f"{CORPUS_REL}/system/cyber-acceptance-matrix.md",
            "references": "docs/references.md",
        }
        return {
            "status": self.verdict,
            "gate_count": len(self.gates),
            "gates_passed": self.gate_counts.get("signed", 0),
            "gates_signed": self.gate_counts.get("signed", 0),
            "gates_unsigned": self.gate_counts.get("unsigned", 0),
            "gates_superseded": self.gate_counts.get("superseded", 0),
            "gates_withdrawn": self.gate_counts.get("withdrawn", 0),
            "register_rows": len(self.interfaces),
            "register_fields": len(INTERFACE_HEADER),
            "matrix": {key.lower().replace(" ", "_"): value for key, value in self.matrix_counts.items()},
            "brief_pin_form": "digest  BRIEF.md",
            "brief_sha256": self.brief_digest,
            "owner_all_in_30y_usd": int(index[("owner", "total")].amount_30y),
            "owner_all_in_60y_usd": int(index[("owner", "total")].amount_60y),
            "owner_percent_of_conventional_30y": index[("owner", "percent_of_conventional")].amount_30y,
            "owner_percent_of_conventional_60y": index[("owner", "percent_of_conventional")].amount_60y,
            "owner_multiple_over_floor_30y": index[("owner", "multiple_over_floor")].amount_30y,
            "owner_multiple_over_floor_60y": index[("owner", "multiple_over_floor")].amount_60y,
            "owner_m1_miss_points_30y": index[("owner", "m1_miss_points")].amount_30y,
            "owner_m1_miss_points_60y": index[("owner", "m1_miss_points")].amount_60y,
            "utility_all_in_30y_usd": int(index[("utility", "total")].amount_30y),
            "utility_all_in_60y_usd": int(index[("utility", "total")].amount_60y),
            "utility_percent_of_conventional_30y": index[("utility", "percent_of_conventional")].amount_30y,
            "utility_percent_of_conventional_60y": index[("utility", "percent_of_conventional")].amount_60y,
            "utility_multiple_over_floor_30y": index[("utility", "multiple_over_floor")].amount_30y,
            "utility_multiple_over_floor_60y": index[("utility", "multiple_over_floor")].amount_60y,
            "utility_m1_miss_points_30y": index[("utility", "m1_miss_points")].amount_30y,
            "utility_m1_miss_points_60y": index[("utility", "m1_miss_points")].amount_60y,
            "hard_multiple_over_floor": index[("owner", "hard_multiple_over_floor_memo")].amount_30y,
            "m1_miss_points": index[("owner", "m1_miss_points")].amount_30y,
            "construction_multiple": self.construction_multiple(),
            "links": links,
        }


@dataclass
class CheckReport:
    root: str
    errors: list[str] = field(default_factory=list)
    gate_count: int = 0
    gates_signed: int = 0
    gates_unsigned: int = 0
    gates_superseded: int = 0
    gates_withdrawn: int = 0
    register_rows: int = 0
    register_fields: int = 0
    interface_rows: int = 0
    matrix_rows: int = 0
    matrix: dict[str, int] = field(default_factory=dict)
    ledger_rows: int = 0
    input_rows: int = 0
    baseline_rows: int = 0
    budget_rows: int = 0
    drift_rows: int = 0
    live_oce_targets: int = 0
    brief_sha256: str = ""
    status: str = "DOES NOT SERVE"
    has_path_error: bool = field(default=False, init=False, repr=False, compare=False)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def gates_passed(self) -> int:
        return self.gates_signed

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "status": self.status,
            "root": self.root,
            "gate_count": self.gate_count,
            "gates_passed": self.gates_passed,
            "gates_signed": self.gates_signed,
            "gates_unsigned": self.gates_unsigned,
            "gates_superseded": self.gates_superseded,
            "gates_withdrawn": self.gates_withdrawn,
            "register_rows": self.register_rows,
            "register_fields": self.register_fields,
            "interface_rows": self.interface_rows,
            "matrix_rows": self.matrix_rows,
            "matrix": dict(self.matrix),
            "ledger_rows": self.ledger_rows,
            "input_rows": self.input_rows,
            "baseline_rows": self.baseline_rows,
            "budget_rows": self.budget_rows,
            "drift_rows": self.drift_rows,
            "live_oce_targets": self.live_oce_targets,
            "brief_sha256": self.brief_sha256,
            "errors": list(self.errors),
        }


def corpus_dir(root: Path) -> Path:
    """Resolve the ACMS-01 corpus directory from an OCE repository root."""
    sub = root / CORPUS_REL
    if sub.is_dir():
        return sub
    return root


def discover_root(explicit: str | Path | None = None, *, start: Path | None = None) -> Path:
    """Find the OCE repository root containing ``projects/acms01/``."""
    def valid(candidate: Path) -> bool:
        root = candidate.resolve()
        return all((root / marker).is_file() for marker in ROOT_MARKERS)

    if explicit is not None:
        root = Path(explicit).resolve()
        if not valid(root):
            raise ConfigError(f"explicit root lacks ACMS-01 corpus markers: {root}")
        return root
    candidates: list[Path] = [Path(__file__).resolve().parents[2]]
    candidates.append(Path(start) if start is not None else Path.cwd())
    for candidate in candidates:
        if valid(candidate):
            return candidate.resolve()
    raise ConfigError(
        "not an OCE repository checkout with projects/acms01 (missing " + ", ".join(ROOT_MARKERS) + ")"
    )


def _describe_mode(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISREG(mode):
        return "regular file"
    if stat.S_ISFIFO(mode):
        return "FIFO"
    if stat.S_ISSOCK(mode):
        return "socket"
    if stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
        return "device"
    return "non-regular file"


def _format_path_label(path: Path, root: Path | None) -> str:
    if root is not None and path.is_relative_to(root):
        rel = path.relative_to(root).as_posix()
        return rel if rel else "."
    return path.as_posix()


def _check_ancestors_no_symlink(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> None:
    if root is None or not path.is_relative_to(root):
        return
    parent = path.parent
    if verified_dirs is not None and parent in verified_dirs:
        return
    rel_parts = path.relative_to(root).parts[:-1]
    curr = root
    for part in rel_parts:
        curr = curr / part
        if verified_dirs is not None and curr in verified_dirs:
            continue
        try:
            st = curr.lstat()
        except FileNotFoundError:
            return
        except OSError as exc:
            raise CorpusPathError(f"{label}: cannot stat {_format_path_label(curr, root)!r}: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            raise CorpusPathError(
                f"{label}: refusing symlinked parent directory {_format_path_label(curr, root)!r}"
            )
        if not stat.S_ISDIR(st.st_mode):
            raise CorpusPathError(
                f"{label}: expected directory at {_format_path_label(curr, root)!r}, found {_describe_mode(st.st_mode)}"
            )
        if verified_dirs is not None:
            verified_dirs.add(curr)


def _require_regular_file(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> None:
    _check_ancestors_no_symlink(path, label, root=root, verified_dirs=verified_dirs)
    display = _format_path_label(path, root)
    try:
        st = path.lstat()
    except FileNotFoundError as exc:
        raise CorpusError(f"{label}: missing {display!r}") from exc
    except OSError as exc:
        raise CorpusPathError(f"{label}: cannot stat {display!r}: {exc}") from exc
    if stat.S_ISLNK(st.st_mode):
        kind = "symlink" if path.exists() else "dangling symlink"
        raise CorpusPathError(f"{label}: refusing {kind} {display!r}")
    if not stat.S_ISREG(st.st_mode):
        raise CorpusPathError(f"{label}: expected regular file at {display!r}, found {_describe_mode(st.st_mode)}")


def _require_regular_dir(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> None:
    _check_ancestors_no_symlink(path, label, root=root, verified_dirs=verified_dirs)
    display = _format_path_label(path, root)
    try:
        st = path.lstat()
    except FileNotFoundError as exc:
        raise CorpusError(f"{label}: missing directory {display!r}") from exc
    except OSError as exc:
        raise CorpusPathError(f"{label}: cannot stat {display!r}: {exc}") from exc
    if stat.S_ISLNK(st.st_mode):
        kind = "symlink" if path.exists() else "dangling symlink"
        raise CorpusPathError(f"{label}: refusing {kind} directory {display!r}")
    if not stat.S_ISDIR(st.st_mode):
        raise CorpusPathError(f"{label}: expected directory at {display!r}, found {_describe_mode(st.st_mode)}")
    if verified_dirs is not None:
        verified_dirs.add(path)


def _optional_regular_dir(
    path: Path,
    label: str,
    *,
    root: Path,
    verified_dirs: set[Path] | None = None,
) -> bool:
    if not path.is_relative_to(root):
        return False
    if verified_dirs is not None and path in verified_dirs:
        return True
    curr = root
    for part in path.relative_to(root).parts:
        curr = curr / part
        if verified_dirs is not None and curr in verified_dirs:
            continue
        display = _format_path_label(curr, root)
        try:
            st = curr.lstat()
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise CorpusPathError(f"{label}: cannot stat {display!r}: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            kind = "symlink" if curr.exists() else "dangling symlink"
            raise CorpusPathError(f"{label}: refusing {kind} directory {display!r}")
        if not stat.S_ISDIR(st.st_mode):
            raise CorpusPathError(f"{label}: expected directory at {display!r}, found {_describe_mode(st.st_mode)}")
        if verified_dirs is not None:
            verified_dirs.add(curr)
    return True


def _read_text(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> str:
    _require_regular_file(path, label, root=root, verified_dirs=verified_dirs)
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CorpusError(f"{label}: cannot read {path.name}: {exc}") from exc


def _read_bytes(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> bytes:
    _require_regular_file(path, label, root=root, verified_dirs=verified_dirs)
    try:
        return path.read_bytes()
    except OSError as exc:
        raise CorpusError(f"{label}: cannot read {path.name}: {exc}") from exc


def _require_file(
    path: Path,
    label: str,
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> None:
    _require_regular_file(path, label, root=root, verified_dirs=verified_dirs)


def _single_line(text: str, label: str) -> str:
    lines = text.splitlines()
    if len(lines) != 1:
        raise CorpusError(f"{label}: expected exactly one line, got {len(lines)}")
    return lines[0]


def _csv_rows(
    path: Path,
    header: tuple[str, ...],
    label: str,
    allow_blank: frozenset[str] = frozenset(),
    *,
    root: Path | None = None,
    verified_dirs: set[Path] | None = None,
) -> list[list[str]]:
    text = _read_text(path, label, root=root, verified_dirs=verified_dirs)
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        raise CorpusError(f"{label}: empty CSV")
    if tuple(rows[0]) != header:
        raise CorpusError(f"{label}: header is {rows[0]!r}, expected {list(header)!r}")
    for number, row in enumerate(rows[1:], 2):
        if len(row) != len(header):
            raise CorpusError(f"{label}:{number}: row width {len(row)} != {len(header)}")
        for column, value in zip(header, row):
            if value == "" and column not in allow_blank:
                raise CorpusError(f"{label}:{number}: blank {column}")
    return rows[1:]


def _unique(rows: list[dict[str, str]], keys: tuple[str, ...], label: str) -> None:
    seen: dict[tuple[str, ...], int] = {}
    for number, row in enumerate(rows, 2):
        key = tuple(row[name] for name in keys)
        if key in seen:
            raise CorpusError(f"{label}:{number}: duplicate key {key} (first at line {seen[key]})")
        seen[key] = number


def _decimal(value: str, label: str) -> Decimal:
    try:
        return Decimal(value)
    except Exception as exc:  # Decimal raises InvalidOperation
        raise CorpusError(f"{label}: not a decimal: {value!r}") from exc


def load_brief(root: Path, *, verified_dirs: set[Path] | None = None) -> str:
    croot = corpus_dir(root)
    brief = croot / "BRIEF.md"
    pin_path = croot / "BRIEF.sha256"
    line = _single_line(_read_text(pin_path, "brief pin", root=root, verified_dirs=verified_dirs), "brief pin")
    fields = line.split()
    brief_bytes = _read_bytes(brief, "brief pin", root=root, verified_dirs=verified_dirs)
    digest = hashlib.sha256(brief_bytes).hexdigest()
    if fields != [digest, "BRIEF.md"]:
        raise CorpusError(f"brief pin: {line!r} does not match {digest}  BRIEF.md")
    text = brief_bytes.decode("utf-8")
    if not text.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->"):
        raise CorpusError("brief: missing CC-BY-SA-4.0 SPDX header")
    return digest


def _parse_gate_row(number: int, row: dict[str, str], croot: Path) -> Gate:
    label = f"gate register:{number}"
    gate = row["gate"]
    if gate not in GATE_ORDER:
        raise CorpusError(f"{label}: unknown gate {gate!r}")
    status = row["status"]
    if status not in GATE_STATUSES:
        raise CorpusError(f"{label}: status {status!r} not in {GATE_STATUSES}")
    required = tuple(part.strip() for part in row["required_signers"].split(";"))
    signed_by = tuple(part.strip() for part in row["signed_by"].split(";") if part.strip())
    if not required or any(not signer for signer in required):
        raise CorpusError(f"{label}: blank required signer")
    if len(set(required)) != len(required):
        raise CorpusError(f"{label}: duplicate required signer")
    if status == "unsigned":
        if signed_by or row["signed_date"]:
            raise CorpusError(f"{label}: unsigned gate has signer or date")
        return Gate(gate, row["decision"], status, row["evidence"], required, (), None, row["notes"])

    if not signed_by:
        raise CorpusError(f"{label}: {status} gate has no signer")
    if len(set(signed_by)) != len(signed_by):
        raise CorpusError(f"{label}: duplicate signed_by")
    if set(signed_by) != set(required):
        missing = sorted(set(required) - set(signed_by))
        extra = sorted(set(signed_by) - set(required))
        raise CorpusError(f"{label}: signed_by differs from required_signers (missing {missing}, extra {extra})")
    try:
        signed = datetime.date.fromisoformat(row["signed_date"])
    except ValueError as exc:
        raise CorpusError(f"{label}: signed_date {row['signed_date']!r} is not ISO YYYY-MM-DD") from exc
    if signed.isoformat() != row["signed_date"]:
        raise CorpusError(f"{label}: signed_date is not canonical YYYY-MM-DD")
    matches = list(ACCEPTANCE_RE.finditer(row["evidence"]))
    digests = HASH_RE.findall(row["evidence"])
    if len(matches) != 1 or len(digests) != 1:
        raise CorpusError(
            f"{label}: expected one acceptance path and one 64-hex SHA-256, got {len(matches)} path(s) and {len(digests)} digest(s)"
        )
    match = matches[0]
    path_token = match.group(0)
    expected_gate = gate.lower().removeprefix("acms-")
    if match.group("gate") != expected_gate:
        raise CorpusError(f"{label}: acceptance gate {match.group('gate')!r} != {expected_gate!r}")
    if match.group("date") != row["signed_date"]:
        raise CorpusError(f"{label}: acceptance date {match.group('date')} != signed_date {row['signed_date']}")
    segment = next((part.strip() for part in row["evidence"].split(";") if path_token in part), "")
    if re.fullmatch(rf"{re.escape(path_token)}\s+{digests[0]}(?:\s+.*)?", segment) is None:
        raise CorpusError(f"{label}: acceptance path and digest do not share a canonical segment")
    path = croot / path_token
    try:
        acceptance_bytes = _read_bytes(path, label, root=croot)
    except CorpusPathError:
        raise
    except CorpusError as exc:
        if "missing " in str(exc):
            raise CorpusError(f"{label}: acceptance file missing: {path_token!r}") from exc
        raise
    actual = hashlib.sha256(acceptance_bytes).hexdigest()
    if actual != digests[0]:
        raise CorpusError(f"{label}: acceptance SHA-256 mismatch for {path_token}")
    return Gate(
        gate,
        row["decision"],
        status,
        row["evidence"],
        required,
        signed_by,
        row["signed_date"],
        row["notes"],
        path_token,
        digests[0],
    )


def load_gates(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[tuple[Gate, ...], dict[str, int]]:
    croot = corpus_dir(root)
    path = croot / "system/gate-decision-register.csv"
    rows = _csv_rows(
        path,
        GATE_HEADER,
        "gate register",
        frozenset({"signed_by", "signed_date"}),
        root=root,
        verified_dirs=verified_dirs,
    )
    if len(rows) != GATE_ROWS:
        raise CorpusError(f"gate register: {len(rows)} rows, expected {GATE_ROWS}")
    gates = [values[0] for values in rows]
    if tuple(gates) != GATE_ORDER:
        raise CorpusError(f"gate register: order/IDs differ: {gates!r}")
    records = [dict(zip(GATE_HEADER, values)) for values in rows]
    parsed = tuple(_parse_gate_row(number, row, croot) for number, row in enumerate(records, 2))
    counts = {status: 0 for status in GATE_STATUSES}
    for gate in parsed:
        counts[gate.status] += 1
        if not gate.decision.strip() or not gate.evidence.strip() or not gate.notes.strip():
            raise CorpusError(f"gate register: {gate.gate} has a blank decision, evidence or notes cell")
    if sum(counts.values()) != GATE_ROWS:
        raise CorpusError("gate register: status counts do not sum to 12")
    return parsed, counts


def load_acceptance_store(root: Path, *, verified_dirs: set[Path] | None = None) -> None:
    croot = corpus_dir(root)
    store = croot / "system/gate-acceptances"
    _require_file(store / "README.md", "gate acceptance store", root=root, verified_dirs=verified_dirs)
    known_gates = {gate.lower().removeprefix("acms-") for gate in GATE_ORDER}
    for path in sorted(store.glob("*.md")):
        _require_regular_file(path, "gate acceptance store", root=root, verified_dirs=verified_dirs)
        if path.name == "README.md":
            continue
        if re.fullmatch(r"[a-z0-9]+-\d{4}-\d{2}-\d{2}-[a-z][a-z0-9]*\.md", path.name) is None:
            raise CorpusError(f"gate acceptance store: non-canonical filename {path.name!r}")
        parts = path.name.split("-")
        if parts[0] not in known_gates:
            raise CorpusError(f"gate acceptance store: unknown gate token {parts[0]!r} in {path.name!r}")
        date_token = "-".join(parts[1:4])
        try:
            stamp = datetime.date.fromisoformat(date_token)
        except (ValueError, IndexError) as exc:
            raise CorpusError(f"gate acceptance store: bad date in {path.name!r}") from exc
        if stamp.isoformat() != date_token:
            raise CorpusError(f"gate acceptance store: non-canonical date in {path.name!r}")


def load_interfaces(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[Interface, ...]:
    croot = corpus_dir(root)
    path = croot / "system/interface-register.csv"
    rows = _csv_rows(path, INTERFACE_HEADER, "interface register", root=root, verified_dirs=verified_dirs)
    if len(rows) != INTERFACE_ROWS:
        raise CorpusError(f"interface register: {len(rows)} rows, expected {INTERFACE_ROWS}")
    parsed: list[Interface] = []
    seen: set[str] = set()
    ranks = {gate: rank for rank, gate in enumerate(GATE_ORDER)}
    for number, values in enumerate(rows, 2):
        row = dict(zip(INTERFACE_HEADER, values))
        label = f"interface register:{number}"
        interface = row["interface_id"]
        if INTERFACE_ID_RE.fullmatch(interface) is None:
            raise CorpusError(f"{label}: bad interface id {interface!r}")
        if interface in seen:
            raise CorpusError(f"{label}: duplicate interface id {interface}")
        seen.add(interface)
        if ACTOR_RE.fullmatch(row["from_actor"]) is None or ACTOR_RE.fullmatch(row["to_actor"]) is None:
            raise CorpusError(f"{label}: bad actor name")
        if row["from_actor"] == row["to_actor"]:
            raise CorpusError(f"{label}: self interface")
        if row["medium"] not in MEDIA:
            raise CorpusError(f"{label}: medium {row['medium']!r} not allowed")
        if row["direction"] not in DIRECTIONS:
            raise CorpusError(f"{label}: direction {row['direction']!r} not allowed")
        if row["safety_security"] not in SAFETY_VOCABULARY:
            raise CorpusError(f"{label}: safety_security {row['safety_security']!r} not allowed")
        if row["authority"] not in AUTHORITIES:
            raise CorpusError(f"{label}: authority {row['authority']!r} not allowed")
        if row["authority"].endswith(".md"):
            _require_file(croot / "system" / row["authority"], label, root=root, verified_dirs=verified_dirs)
        if row["owner"] not in OWNERS:
            raise CorpusError(f"{label}: owner {row['owner']!r} not allowed")
        if row["authority"] == row["owner"]:
            raise CorpusError(f"{label}: authority equals owner")
        status = row["status"]
        if status.startswith("TBD-"):
            try:
                datetime.date.fromisoformat(status[4:])
            except ValueError as exc:
                raise CorpusError(f"{label}: bad TBD date {status!r}") from exc
        elif status not in INTERFACE_STATUSES:
            raise CorpusError(f"{label}: status {status!r} not allowed")
        gates = tuple(row["verification_gate"].split("/"))
        if not gates or len(set(gates)) != len(gates):
            raise CorpusError(f"{label}: duplicate or empty verification gate")
        for gate in gates:
            if gate not in GATE_ORDER:
                raise CorpusError(f"{label}: unknown verification gate {gate!r}")
        if [ranks[gate] for gate in gates] != sorted(ranks[gate] for gate in gates):
            raise CorpusError(f"{label}: verification gates out of order")
        parsed.append(
            Interface(
                interface,
                row["from_actor"],
                row["to_actor"],
                row["medium"],
                row["direction"],
                row["key_parameter"],
                row["authority"],
                row["owner"],
                row["verification"],
                row["safety_security"],
                status,
                gates,
                row["evidence_artifact"],
            )
        )
    return tuple(parsed)


def _table_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def load_matrix(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[tuple[MatrixRow, ...], dict[str, int], str]:
    croot = corpus_dir(root)
    path = croot / "system/reference-compliance-matrix.md"
    text = _read_text(path, "compliance matrix", root=root, verified_dirs=verified_dirs)
    lines = text.splitlines()
    header_index = next((index for index, line in enumerate(lines) if line.startswith("| Brief requirement")), None)
    if header_index is None:
        raise CorpusError("compliance matrix: missing table header")
    header = _table_cells(lines[header_index])
    if tuple(header) != MATRIX_HEADER:
        raise CorpusError(f"compliance matrix: header {header!r} != {list(MATRIX_HEADER)!r}")
    separator = lines[header_index + 1]
    if not re.fullmatch(r"\|(?:---\|)+", separator):
        raise CorpusError("compliance matrix: malformed table separator")
    rows: list[MatrixRow] = []
    for line in lines[header_index + 2 :]:
        if not line.startswith("|"):
            break
        cells = _table_cells(line)
        if len(cells) != 5:
            raise CorpusError(f"compliance matrix: row width {len(cells)} != 5: {line!r}")
        if any(not cell for cell in cells):
            raise CorpusError(f"compliance matrix: blank cell: {line!r}")
        if cells[2] not in MATRIX_STATUSES:
            raise CorpusError(f"compliance matrix: status {cells[2]!r} not allowed")
        rows.append(MatrixRow(*cells))
    if len(rows) != MATRIX_ROWS:
        raise CorpusError(f"compliance matrix: {len(rows)} rows, expected {MATRIX_ROWS}")
    counts = {status: sum(1 for row in rows if row.status == status) for status in MATRIX_STATUSES}
    if counts != MATRIX_COUNTS:
        raise CorpusError(f"compliance matrix: counts {counts}, expected {MATRIX_COUNTS}")
    summary_match = re.search(
        r"^\*\*Summary:\*\* (\d+) MET, (\d+) PARTLY, (\d+) NOT MET of (\d+) rows",
        text,
        re.MULTILINE,
    )
    if summary_match is None:
        raise CorpusError("compliance matrix: missing summary line")
    summary = summary_match.group(0)
    if [int(value) for value in summary_match.groups()] != [
        counts["MET"], counts["PARTLY"], counts["NOT MET"], len(rows)
    ]:
        raise CorpusError("compliance matrix: summary disagrees with rows")
    if "**Overall verdict: DOES NOT SERVE.**" not in text:
        raise CorpusError("compliance matrix: overall verdict is not DOES NOT SERVE")
    return tuple(rows), counts, summary


def load_ledger(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[LedgerEntry, ...]:
    croot = corpus_dir(root)
    path = croot / "system/cost-ledger.csv"
    rows = _csv_rows(path, LEDGER_HEADER, "cost ledger", root=root, verified_dirs=verified_dirs)
    if len(rows) != LEDGER_ROWS:
        raise CorpusError(f"cost ledger: {len(rows)} rows, expected {LEDGER_ROWS}")
    records = [dict(zip(LEDGER_HEADER, values)) for values in rows]
    _unique(records, ("column", "line"), "cost ledger")
    expected = {(column, line) for column in ("owner", "utility") for line in LEDGER_OWNER_UTILITY_LINES}
    actual = {(row["column"], row["line"]) for row in records}
    if actual != expected:
        raise CorpusError(f"cost ledger: key set mismatch (missing {sorted(expected - actual)}, extra {sorted(actual - expected)})")
    parsed = tuple(LedgerEntry(*(row[name] for name in LEDGER_HEADER)) for row in records)
    index = {(entry.column, entry.line): entry for entry in parsed}
    number_re = re.compile(r"^-?\d+(?:\.\d+)?$")
    for entry in parsed:
        if entry.unit not in LEDGER_UNITS:
            raise CorpusError(f"cost ledger: {entry.column}/{entry.line}: unit {entry.unit!r} not allowed")
        for field_name, value in (("amount_30y", entry.amount_30y), ("amount_60y", entry.amount_60y)):
            if number_re.fullmatch(value) is None:
                raise CorpusError(f"cost ledger: {entry.column}/{entry.line}: bad {field_name} {value!r}")
        if entry.line.startswith(("percent", "hard_percent", "m1_")):
            if entry.unit != "percent":
                raise CorpusError(f"cost ledger: {entry.line} must use percent")
        if "multiple" in entry.line and entry.unit != "multiple":
            raise CorpusError(f"cost ledger: {entry.line} must use multiple")
        if entry.unit == "usd":
            for value in (entry.amount_30y, entry.amount_60y):
                if not re.fullmatch(r"-?\d+", value):
                    raise CorpusError(f"cost ledger: usd value {value!r} is not whole")

    def amount(column: str, line: str, horizon: str) -> int:
        return int(getattr(index[(column, line)], horizon))

    for column in ("owner", "utility"):
        for suffix, horizon in (("30y", "amount_30y"), ("60y", "amount_60y")):
            total = amount(column, "total", horizon)
            conventional = amount(column, "conventional", horizon)
            floor = amount(column, "floor", horizon)
            percent = (Decimal(total) / Decimal(conventional) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            multiple = (Decimal(total) / Decimal(floor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            gap = total - floor
            miss = percent - Decimal(50)
            computed_sum = sum(amount(column, line, horizon) for line in SUMMED_LEDGER_LINES)
            if computed_sum != total:
                raise CorpusError(f"cost ledger: {column}/{suffix}: components sum {computed_sum} != total {total}")
            if Decimal(getattr(index[(column, "percent_of_conventional")], horizon)) != percent:
                raise CorpusError(f"cost ledger: {column}/{suffix}: percent mismatch")
            if Decimal(getattr(index[(column, "multiple_over_floor")], horizon)) != multiple:
                raise CorpusError(f"cost ledger: {column}/{suffix}: multiple mismatch")
            if amount(column, "gap_to_floor", horizon) != gap:
                raise CorpusError(f"cost ledger: {column}/{suffix}: gap mismatch")
            if amount(column, "per_net_m2", horizon) != round(total / 132):
                raise CorpusError(f"cost ledger: {column}/{suffix}: per_net_m2 mismatch")
            if Decimal(getattr(index[(column, "m1_miss_points")], horizon)) != miss:
                raise CorpusError(f"cost ledger: {column}/{suffix}: m1_miss_points mismatch")
    for column in ("owner", "utility"):
        hard = int(index[(column, "hard_memo")].amount_30y)
        hard_conv = int(index[(column, "conventional_hard_memo")].amount_30y)
        premium = int(index[(column, "premium_floor")].amount_30y)
        phase = int(index[(column, "phase")].amount_30y)
        for constant in ("hard_memo", "conventional_hard_memo", "premium_floor", "phase"):
            if int(index[(column, constant)].amount_60y) != int(index[(column, constant)].amount_30y):
                raise CorpusError(f"cost ledger: {column}/{constant}: 30y and 60y amounts differ")
        for suffix in ("amount_30y", "amount_60y"):
            floor = int(getattr(index[(column, "floor")], suffix))
            if Decimal(getattr(index[(column, "hard_multiple_over_floor_memo")], suffix)) != (
                Decimal(hard) / Decimal(floor)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
                raise CorpusError(f"cost ledger: {column}/{suffix}: hard multiple mismatch")
            if Decimal(getattr(index[(column, "hard_percent_of_conventional_hard_memo")], suffix)) != (
                Decimal(hard) / Decimal(hard_conv) * 100
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
                raise CorpusError(f"cost ledger: {column}/{suffix}: hard percent mismatch")
            if Decimal(getattr(index[(column, "hard_multiple_over_premium_floor_memo")], suffix)) != (
                Decimal(hard) / Decimal(premium)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
                raise CorpusError(f"cost ledger: {column}/{suffix}: hard premium multiple mismatch")
            if Decimal(getattr(index[(column, "phase_multiple_over_premium_floor_memo")], suffix)) != (
                Decimal(phase) / Decimal(premium)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
                raise CorpusError(f"cost ledger: {column}/{suffix}: phase premium multiple mismatch")
    return parsed


def load_inputs(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[InputEntry, ...]:
    croot = corpus_dir(root)
    path = croot / "system/cost-ledger-inputs.csv"
    rows = _csv_rows(path, INPUTS_HEADER, "cost inputs", root=root, verified_dirs=verified_dirs)
    records = [dict(zip(INPUTS_HEADER, values)) for values in rows]
    _unique(records, ("model", "line"), "cost inputs")
    parsed = tuple(InputEntry(*(row[name] for name in INPUTS_HEADER)) for row in records)
    index = {(entry.model, entry.line): entry for entry in parsed}
    number_re = re.compile(r"^-?\d+(?:\.\d+)?$")
    for entry in parsed:
        if entry.unit not in INPUT_UNITS:
            raise CorpusError(f"cost inputs: {entry.model}/{entry.line}: unit {entry.unit!r} not allowed")
        if number_re.fullmatch(entry.value) is None:
            raise CorpusError(f"cost inputs: {entry.model}/{entry.line}: bad value {entry.value!r}")
        basis_words = entry.basis.split(";")[0].split()
        if not basis_words or basis_words[0] not in {"assumption", "calculated", "source"}:
            raise CorpusError(f"cost inputs: {entry.model}/{entry.line}: bad basis {entry.basis!r}")
        if entry.unit == "fraction":
            value = _decimal(entry.value, "cost inputs")
            if not (Decimal(0) < value < Decimal(1)):
                raise CorpusError(f"cost inputs: fraction out of range at {entry.model}/{entry.line}")
    required = {
        ("shared", "hard.materials"), ("shared", "hard.msl_premium"),
        ("shared", "hard.local_metrology"), ("shared", "hard.sum"),
        ("shared", "overhead.base"), ("shared", "overhead.rate"),
        ("shared", "overhead.amount"), ("shared", "phase"),
        ("shared", "conventional_hard_memo"), ("shared", "floor.total"),
        ("shared", "premium_floor"), ("shared", "fuller_floor"),
        ("shared", "conventional.30y"), ("shared", "conventional.60y"),
        ("owner", "finance.principal"), ("owner", "finance.payment"),
        ("owner", "finance.interest"), ("utility", "finance.interest"),
        ("shared", "energy.kwh_per_net_m2"), ("shared", "carbon.t_per_net_m2"),
    }
    if not required <= set(index):
        raise CorpusError(f"cost inputs: missing keys {sorted(required - set(index))}")

    def value(model: str, line: str) -> Decimal:
        return Decimal(index[(model, line)].value)

    for constant, expected in (
        ("refit.amount_per_event", "46000"),
        ("hard.fleet_capital_service", "4322"),
        ("major_repairs.rate", "0.80"),
    ):
        if value("shared", constant) != Decimal(expected):
            raise CorpusError("cost inputs: refit, fleet or repair constant drift")

    hard_components = (
        "hard.materials", "hard.msl_premium", "hard.process_energy",
        "hard.machine_capital", "hard.factory_capital",
        "hard.fleet_capital_service", "hard.transport", "hard.carry",
        "hard.local_metrology",
    )
    hard = sum(value("shared", line) for line in hard_components)
    if hard != Decimal("189557") or value("shared", "hard.sum") != hard:
        raise CorpusError("cost inputs: hard component sum drift")
    if value("shared", "conventional_hard_memo") != Decimal("270000"):
        raise CorpusError("cost inputs: conventional hard memo drift")
    overhead_base = hard - value("shared", "hard.local_metrology")
    if value("shared", "overhead.base") != overhead_base:
        raise CorpusError("cost inputs: overhead.base drift")
    overhead = (overhead_base * value("shared", "overhead.rate")).quantize(Decimal("1"), rounding=ROUND_DOWN)
    if overhead != Decimal("15121") or value("shared", "overhead.amount") != overhead:
        raise CorpusError("cost inputs: overhead amount drift")
    phase = hard + overhead + value("shared", "permits") + value("shared", "land")
    if phase != Decimal("240783") or value("shared", "phase") != phase:
        raise CorpusError("cost inputs: phase drift")
    if value("owner", "finance.principal") != phase * value("owner", "finance.ltv"):
        raise CorpusError("cost inputs: owner principal is not phase x ltv")

    owner_annual = (
        "operating.energy", "operating.maintenance_reserve_residual",
        "operating.insurance", "operating.property_tax", "operating.software_monitoring",
    )
    utility_annual = owner_annual[:-2] + ("operating.software_monitoring",)
    if sum(value("owner", line) for line in owner_annual) != value("owner", "operating.base_year"):
        raise CorpusError("cost inputs: owner operating base drift")
    if sum(value("utility", line) for line in utility_annual) != value("utility", "operating.base_year"):
        raise CorpusError("cost inputs: utility operating base drift")
    for model in ("owner", "utility"):
        for years in (30, 60):
            lines = ("operating.energy", "operating.maintenance_reserve_residual",
                     "operating.insurance", "operating.software_monitoring")
            if model == "owner":
                lines += ("operating.property_tax",)
            if value(model, f"operating.base_{years}y") != sum(value(model, line) for line in lines) * years:
                raise CorpusError(f"cost inputs: {model} {years}y operating base drift")

    if value("shared", "floor.total") != value("shared", "floor.materials") + value("shared", "floor.energy"):
        raise CorpusError("cost inputs: floor total drift")
    premium = value("shared", "floor.materials") * value("shared", "premium.rate")
    if premium != Decimal("6444") or value("shared", "premium.amount") != premium:
        raise CorpusError("cost inputs: premium drift")
    if value("shared", "premium_floor") != value("shared", "floor.total") + premium:
        raise CorpusError("cost inputs: premium floor drift")
    if value("shared", "fuller_floor") != (
        value("shared", "premium_floor") + value("shared", "fuller.land") + value("shared", "fuller.capital")
    ):
        raise CorpusError("cost inputs: fuller floor drift")

    conventional = (
        "conventional.principal", "conventional.interest", "conventional.maintenance",
        "conventional.energy", "conventional.insurance", "conventional.property_tax",
        "conventional.major_repairs",
    )
    if sum(value("shared", line) for line in conventional) != value("shared", "conventional.30y"):
        raise CorpusError("cost inputs: conventional 30y drift")
    if value("shared", "conventional.60y") != (
        value("shared", "conventional.principal") + value("shared", "conventional.interest")
        + 2 * value("shared", "conventional.operating_year")
    ):
        raise CorpusError("cost inputs: conventional 60y drift")
    if value("shared", "conventional.operating_year") != sum(value("shared", line) for line in conventional[2:]):
        raise CorpusError("cost inputs: conventional operating year drift")

    for model in ("owner", "utility"):
        ltv = value(model, "finance.ltv")
        down = value(model, "finance.down")
        rate = value(model, "finance.nominal_rate")
        principal = value(model, "finance.principal")
        term = value(model, "finance.term_months")
        if ltv + down != Decimal(1):
            raise CorpusError(f"cost inputs: {model} ltv plus down is not exactly 1")
        if principal != phase * ltv:
            raise CorpusError(f"cost inputs: {model} principal is not phase x ltv")
        if term != Decimal("360"):
            raise CorpusError(f"cost inputs: {model} finance term drift")
        if rate <= 0:
            raise CorpusError(f"cost inputs: {model} nominal rate is not positive")
        with localcontext() as context:
            context.prec = 40
            monthly = rate / 12
            payment = principal * monthly / (Decimal(1) - (Decimal(1) + monthly) ** -term)
            interest = payment * term - principal
        if value(model, "finance.payment_unrounded") != payment:
            raise CorpusError(f"cost inputs: {model} unrounded payment drift")
        if value(model, "finance.interest_unrounded") != interest:
            raise CorpusError(f"cost inputs: {model} unrounded interest drift")
        if value(model, "finance.payment") != payment.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
            raise CorpusError(f"cost inputs: {model} rounded payment drift")
        if value(model, "finance.interest") != interest.quantize(Decimal("1"), rounding=ROUND_HALF_UP):
            raise CorpusError(f"cost inputs: {model} rounded interest drift")

    if value("shared", "energy.kwh_per_net_m2") != (
        Decimal("6200") / Decimal("132")
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP):
        raise CorpusError("cost inputs: energy intensity drift")
    if value("shared", "carbon.t_per_net_m2") != Decimal("0.87"):
        raise CorpusError("cost inputs: carbon intensity drift")

    ledger_path = croot / "system/cost-ledger.csv"
    ledger_text = _read_text(ledger_path, "cost inputs", root=root, verified_dirs=verified_dirs)
    ledger_rows = list(csv.DictReader(io.StringIO(ledger_text, newline="")))
    ledger = {(row["column"], row["line"]): row for row in ledger_rows}
    refit_basis = index[("shared", "refit.amount_per_event")].basis
    if "years" not in refit_basis:
        raise CorpusError("cost inputs: refit basis names no years")
    refit_years = tuple(int(year) for year in re.findall(r"\d+", refit_basis.split("years", 1)[1]))
    if not refit_years or list(refit_years) != sorted(refit_years):
        raise CorpusError("cost inputs: refit years are empty or unordered")
    fleet_per_year = value("shared", "hard.fleet_capital_service")
    refit_event = value("shared", "refit.amount_per_event")
    repair_rate = value("shared", "major_repairs.rate")
    repair_event = (value("shared", "conventional.major_repairs") * repair_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    for model in ("owner", "utility"):
        for suffix, years, refits, repairs in (
            ("amount_30y", 30, sum(1 for year in refit_years if year <= 30), 1),
            ("amount_60y", 60, len(refit_years), 2),
        ):
            expected_refits = int(refit_event) * refits
            expected_fleet_raw = fleet_per_year * Decimal(years - 1)
            expected_fleet = expected_fleet_raw if years == 30 else expected_fleet_raw.quantize(
                Decimal("1E3"), rounding=ROUND_HALF_UP
            )
            if int(ledger[(model, "refits")][suffix]) != expected_refits:
                raise CorpusError(f"cost inputs: ledger {model}/refits/{suffix} disagrees with refit events")
            if int(ledger[(model, "fleet_capital_service")][suffix]) != int(expected_fleet):
                raise CorpusError(f"cost inputs: ledger {model}/fleet_capital_service/{suffix} disagrees with fleet service")
            if int(ledger[(model, "major_repairs")][suffix]) != int(repair_event) * repairs:
                raise CorpusError(f"cost inputs: ledger {model}/major_repairs/{suffix} disagrees with repair rate")
    for model in ("owner", "utility"):
        for suffix, years in (("amount_30y", "30y"), ("amount_60y", "60y")):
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
                if int(ledger[(model, ledger_line)][suffix]) != int(value(*source)):
                    raise CorpusError(f"cost inputs: ledger {model}/{ledger_line}/{suffix} disagrees with inputs")
    return parsed


def load_baselines(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[BaselineEntry, ...]:
    croot = corpus_dir(root)
    path = croot / "system/cost-baseline-register.csv"
    rows = _csv_rows(path, BASELINE_HEADER, "baseline register", root=root, verified_dirs=verified_dirs)
    records = [dict(zip(BASELINE_HEADER, values)) for values in rows]
    _unique(records, ("baseline_id",), "baseline register")
    parsed = tuple(BaselineEntry(*(row[name] for name in BASELINE_HEADER)) for row in records)
    current = [row for row in parsed if row.status == "current"]
    prior = [row for row in parsed if row.status == "restated"]
    if len(current) != CURRENT_BASELINES or len(prior) != RESTATED_BASELINES:
        raise CorpusError(
            f"baseline register: {len(current)} current / {len(prior)} restated, expected {CURRENT_BASELINES}/{RESTATED_BASELINES}"
        )
    if {row.metric for row in current} != set(BASELINE_SOURCES):
        raise CorpusError("baseline register: current metric set drift")
    csv_values = {}
    for name, keys in (("cost-ledger-inputs.csv", ("model", "line")),
                       ("cost-ledger.csv", ("column", "line"))):
        csv_path = croot / "system" / name
        csv_text = _read_text(csv_path, "baseline register", root=root, verified_dirs=verified_dirs)
        csv_values[name] = {
            (row[keys[0]], row[keys[1]]): row for row in csv.DictReader(io.StringIO(csv_text, newline=""))
        }
    for row in parsed:
        label = f"baseline register: {row.baseline_id}"
        if re.fullmatch(r"BL-(P?\d{2,3})", row.baseline_id) is None:
            raise CorpusError(f"{label}: bad id")
        if re.fullmatch(r"-?\d+(?:\.\d+)?", row.value) is None:
            raise CorpusError(f"{label}: bad value {row.value!r}")
        if row.unit not in BASELINE_UNITS:
            raise CorpusError(f"{label}: unit {row.unit!r} not allowed")
        if not row.source_ref or not row.restatement:
            raise CorpusError(f"{label}: blank source_ref or restatement_reason")
        if not row.owner_decision.startswith("OD-W2-") or not row.owner_decision.endswith("-pending"):
            raise CorpusError(f"{label}: owner_decision {row.owner_decision!r} is not pending")
        try:
            datetime.date.fromisoformat(row.effective_date)
        except ValueError as exc:
            raise CorpusError(f"{label}: bad effective_date") from exc
        if row.metric not in BASELINE_SOURCES:
            raise CorpusError(f"{label}: unknown metric {row.metric!r}")
        filename, first, second, unit = BASELINE_SOURCES[row.metric]
        if row.unit != unit:
            raise CorpusError(f"{label}: unit disagrees with metric")
        if row.status == "current":
            expected_ref = f"{filename}:{first}/{second}"
            if row.source_ref != expected_ref:
                raise CorpusError(f"{label}: source_ref {row.source_ref!r} != {expected_ref!r}")
            if filename == "cost-ledger.csv":
                column = "amount_30y" if row.metric.endswith("_30y") else "amount_60y"
                actual = csv_values[filename][(first, second)][column]
            else:
                actual = csv_values[filename][(first, second)]["value"]
            if row.value != actual:
                raise CorpusError(f"{label}: value {row.value!r} != source {actual!r}")
    for row in current:
        if row.audit_status != "synthetic-unaudited" or row.status != "current":
            raise CorpusError(f"baseline register: {row.baseline_id} current audit status drift")
    by_id = {row.baseline_id: row for row in parsed}
    replacements: dict[str, str] = {}
    for row in prior:
        if row.audit_status != "synthetic-unaudited-superseded":
            raise CorpusError(f"baseline register: {row.baseline_id} superseded audit status drift")
        match = re.search(r"replaced by (BL-\d{3})", row.restatement)
        if match is None:
            raise CorpusError(f"baseline register: {row.baseline_id} names no replacement")
        replacements[row.baseline_id] = match.group(1)
    for old_id, new_id in replacements.items():
        old = by_id.get(old_id)
        new = by_id.get(new_id)
        if old is None or new is None:
            raise CorpusError(f"baseline register: replacement pair {old_id}->{new_id} missing")
        if new.status != "current" or new.metric != old.metric or new.unit != old.unit:
            raise CorpusError(f"baseline register: replacement pair {old_id}->{new_id} inconsistent")
        if new.value == old.value:
            raise CorpusError(f"baseline register: replacement pair {old_id}->{new_id} did not change")
    return parsed


def load_budget(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[BudgetEntry, ...]:
    croot = corpus_dir(root)
    path = croot / "system/p0-budget.csv"
    rows = _csv_rows(path, P0_BUDGET_HEADER, "p0 budget", root=root, verified_dirs=verified_dirs)
    if len(rows) != 25:
        raise CorpusError(f"p0 budget: {len(rows)} rows, expected 25")
    records = [dict(zip(P0_BUDGET_HEADER, values)) for values in rows]
    _unique(records, ("phase", "line"), "p0 budget")
    parsed = []
    for row in records:
        if row["phase"] not in {"p-1", "p0", "combined"}:
            raise CorpusError(f"p0 budget: bad phase {row['phase']!r}")
        if not re.fullmatch(r"\d+", row["low_usd"]) or not re.fullmatch(r"\d+", row["high_usd"]):
            raise CorpusError("p0 budget: non-integer amount")
        low, high = int(row["low_usd"]), int(row["high_usd"])
        if low > high:
            raise CorpusError("p0 budget: low exceeds high")
        parsed.append(BudgetEntry(row["phase"], row["line"], low, high, row["basis"]))
    index = {(entry.phase, entry.line): entry for entry in parsed}
    p1_rows = [entry for entry in parsed if entry.phase == "p-1" and entry.basis.startswith("p0-plan-s3-t")]
    if len(p1_rows) != 10:
        raise CorpusError("p0 budget: expected ten P-1 task lines")
    direct = index[("p-1", "P-1 direct")]
    if (direct.low_usd, direct.high_usd) != (
        sum(entry.low_usd for entry in p1_rows), sum(entry.high_usd for entry in p1_rows)
    ):
        raise CorpusError("p0 budget: P-1 direct drift")
    contingency = index[("p-1", "Contingency 12 percent")]
    if (contingency.low_usd, contingency.high_usd) != (round(direct.low_usd * 0.12, -3), round(direct.high_usd * 0.12, -3)):
        raise CorpusError("p0 budget: P-1 contingency drift")
    total = index[("p-1", "P-1 total incl. 12% contingency")]
    if (total.low_usd, total.high_usd) != (direct.low_usd + contingency.low_usd, direct.high_usd + contingency.high_usd):
        raise CorpusError("p0 budget: P-1 total drift")
    p0_rows = [entry for entry in parsed if entry.phase == "p0" and entry.basis.startswith("p0-plan-")]
    p0_direct = index[("p0", "P0 direct")]
    if (p0_direct.low_usd, p0_direct.high_usd) != (
        sum(entry.low_usd for entry in p0_rows), sum(entry.high_usd for entry in p0_rows)
    ):
        raise CorpusError("p0 budget: P0 direct drift")
    p0_cont = index[("p0", "Contingency 15 percent")]
    if (p0_cont.low_usd, p0_cont.high_usd) != (p0_direct.low_usd * 15 // 100, p0_direct.high_usd * 15 // 100):
        raise CorpusError("p0 budget: P0 contingency drift")
    p0_total = index[("p0", "Total")]
    if (p0_total.low_usd, p0_total.high_usd) != (p0_direct.low_usd + p0_cont.low_usd, p0_direct.high_usd + p0_cont.high_usd):
        raise CorpusError("p0 budget: P0 total drift")
    combined = index[("combined", "P-1 plus P0")]
    if (combined.low_usd, combined.high_usd) != (total.low_usd + p0_total.low_usd, total.high_usd + p0_total.high_usd):
        raise CorpusError("p0 budget: combined drift")
    return tuple(parsed)


def load_drifts(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[DriftEntry, ...]:
    croot = corpus_dir(root)
    path = croot / "goal-checks/drift-register.csv"
    rows = _csv_rows(path, DRIFT_HEADER, "drift register", root=root, verified_dirs=verified_dirs)
    if len(rows) != 8:
        raise CorpusError(f"drift register: {len(rows)} rows, expected 8")
    parsed = tuple(DriftEntry(*values) for values in rows)
    if [row.drift_id for row in parsed] != [f"DR-{number:02d}" for number in range(1, 9)]:
        raise CorpusError("drift register: IDs drift")
    for row in parsed:
        if not row.source.startswith("goal-checks/DD") or row.status != "open-unaccepted" or row.owner != "owner":
            raise CorpusError(f"drift register: {row.drift_id} vocabulary drift")
        if not row.next_gate.startswith("ACMS-G"):
            raise CorpusError(f"drift register: {row.drift_id} bad next gate")
    return parsed


def check_live_oce_targets(root: Path, *, verified_dirs: set[Path] | None = None) -> tuple[str, ...]:
    """Verify live OCE CTL-01, ADR, validation crosswalk, and BUNKER-01 targets."""
    read_targets = {"hardware/ctl01/design-inputs.json", "docs/validation-and-release.md"}
    for rel in LIVE_OCE_TARGETS:
        if rel not in read_targets:
            _require_file(root / rel, "live oce target", root=root, verified_dirs=verified_dirs)
    di_text = _read_text(root / "hardware/ctl01/design-inputs.json", "live oce target", root=root, verified_dirs=verified_dirs)
    if '"spdxLicenseIdentifier": "CERN-OHL-S-2.0"' not in di_text:
        raise CorpusError("live oce target: hardware/ctl01/design-inputs.json missing CERN-OHL-S-2.0 identifier")
    val_text = _read_text(root / "docs/validation-and-release.md", "live oce target", root=root, verified_dirs=verified_dirs)
    for required in ("The twelve ACMS gates", "ACMS-G0", "ACMS-G7"):
        if required not in val_text:
            raise CorpusError(f"live oce target: docs/validation-and-release.md missing {required!r}")
    return LIVE_OCE_TARGETS


def check_licensing(root: Path, *, verified_dirs: set[Path] | None = None) -> None:
    if verified_dirs is None:
        verified_dirs = set()
    license_text = _read_text(root / "LICENSE", "licensing", root=root, verified_dirs=verified_dirs)
    for license_id in ("Apache-2.0", "CC-BY-SA-4.0", "CERN-OHL-S-2.0"):
        if license_id not in license_text:
            raise CorpusError(f"licensing: LICENSE does not name {license_id}")
    notice = _read_text(root / "NOTICE.md", "licensing", root=root, verified_dirs=verified_dirs)
    for marker in ("Apache License 2.0", "Attribution-ShareAlike 4.0", "CERN Open Hardware Licence Version 2"):
        if marker not in notice:
            raise CorpusError(f"licensing: NOTICE.md does not mention {marker}")
    for name, marker in (
        ("Apache-2.0.txt", "Apache License"),
        ("CC-BY-SA-4.0.txt", "Attribution-ShareAlike 4.0 International"),
        ("CERN-OHL-S-2.0.txt", "CERN Open Hardware Licence Version 2"),
    ):
        if marker not in _read_text(root / "LICENSES" / name, "licensing", root=root, verified_dirs=verified_dirs):
            raise CorpusError(f"licensing: LICENSES/{name} does not look like {marker}")

    croot = corpus_dir(root)
    _require_regular_dir(croot, "licensing", root=root, verified_dirs=verified_dirs)
    for path in sorted(croot.rglob("*")):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        _check_ancestors_no_symlink(path, "licensing", root=root, verified_dirs=verified_dirs)
        rel = path.relative_to(root)
        try:
            st = path.lstat()
        except OSError as exc:
            raise CorpusPathError(f"licensing: cannot stat {rel.as_posix()!r}: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            kind = "symlink" if path.exists() else "dangling symlink"
            raise CorpusPathError(f"licensing: refusing {kind} {rel.as_posix()!r}")
        if stat.S_ISDIR(st.st_mode):
            if path.suffix in {".md", ".py"}:
                raise CorpusPathError(f"licensing: expected regular file at {rel.as_posix()!r}, found directory")
            verified_dirs.add(path)
            continue
        if not stat.S_ISREG(st.st_mode):
            raise CorpusPathError(
                f"licensing: expected regular file at {rel.as_posix()!r}, found {_describe_mode(st.st_mode)}"
            )
        if path.suffix == ".md":
            lines = path.read_text(encoding="utf-8").splitlines()
            if not lines or lines[0] != SPDX_HEADER:
                raise CorpusError(f"licensing: {rel} missing CC-BY-SA-4.0 SPDX header")
        elif path.suffix == ".py":
            lines = path.read_text(encoding="utf-8").splitlines()
            if PY_SPDX not in lines[:2]:
                raise CorpusError(f"licensing: {rel} missing Apache-2.0 SPDX header")

    pkg_dir = root / "src/open_construction_equipment"
    if _optional_regular_dir(pkg_dir, "licensing", root=root, verified_dirs=verified_dirs):
        for path in sorted(pkg_dir.glob("acms_*.py")):
            lines = _read_text(path, "licensing", root=root, verified_dirs=verified_dirs).splitlines()
            if PY_SPDX not in lines[:2]:
                raise CorpusError(f"licensing: {path.relative_to(root)} missing Apache-2.0 SPDX header")

    di_path = root / "hardware/ctl01/design-inputs.json"
    _check_ancestors_no_symlink(di_path, "licensing", root=root, verified_dirs=verified_dirs)
    try:
        di_st = di_path.lstat()
    except FileNotFoundError:
        di_st = None
    except OSError as exc:
        raise CorpusPathError(f"licensing: cannot stat 'hardware/ctl01/design-inputs.json': {exc}") from exc
    if di_st is not None:
        if '"spdxLicenseIdentifier": "CERN-OHL-S-2.0"' not in _read_text(
            di_path, "licensing", root=root, verified_dirs=verified_dirs
        ):
            raise CorpusError("licensing: hardware/ctl01/design-inputs.json lost its license identifier")


def _resolve_allowed_missing_studio_rels(
    allow_missing_studio_html: bool | Iterable[str],
) -> frozenset[str]:
    if isinstance(allow_missing_studio_html, bool):
        return frozenset(GENERATED_STUDIO_HTML_RELS) if allow_missing_studio_html else frozenset()
    items = (allow_missing_studio_html,) if isinstance(allow_missing_studio_html, str) else tuple(allow_missing_studio_html)
    allowed: set[str] = set()
    for raw in items:
        rel = str(raw).replace("\\", "/").lstrip("/")
        if rel not in GENERATED_STUDIO_HTML_RELS:
            raise ValueError(f"unsupported studio HTML exemption: {raw!r}")
        allowed.add(rel)
    return frozenset(allowed)


def check_links(
    root: Path,
    *,
    allow_missing_studio_html: bool | Iterable[str] = False,
    verified_dirs: set[Path] | None = None,
) -> None:
    """Verify every relative Markdown link inside ``projects/acms01/`` stays confined to ``root`` and exists."""
    if verified_dirs is None:
        verified_dirs = set()
    croot = corpus_dir(root)
    _require_regular_dir(croot, "links", root=root, verified_dirs=verified_dirs)
    allowed_missing_rels = _resolve_allowed_missing_studio_rels(allow_missing_studio_html)
    allowed_missing_targets = {root / rel for rel in allowed_missing_rels}
    ddnn_target = croot / "goal-checks/DDnn.md"
    validated_links: set[tuple[Path, str]] = set()
    for path in sorted(croot.rglob("*.md")):
        if ".git" in path.parts:
            continue
        for number, line in enumerate(_read_text(path, "links", root=root, verified_dirs=verified_dirs).splitlines(), 1):
            for target in LINK_RE.findall(line):
                if target.startswith("#") or target.lower().startswith(("http://", "https://", "mailto:")):
                    continue
                if _URI_SCHEME_RE.match(target):
                    raise CorpusError(
                        f"links: {path.relative_to(root)}:{number}: {target!r} uses an unsupported URI scheme"
                    )
                relative = target.split("#", 1)[0]
                if not relative:
                    continue
                if relative.startswith(("/", "\\")) or "\\" in relative or Path(relative).is_absolute():
                    raise CorpusError(
                        f"links: {path.relative_to(root)}:{number}: {target!r} must be a relative path"
                    )
                link_key = (path.parent, relative)
                if link_key in validated_links:
                    continue

                # Walk raw components BEFORE lexical normalization so <symlink_dir>/..
                # cannot bypass symlink detection, and avoid redundant resolve()/exists()
                # once lstat() + verified ancestors confirm a regular file/dir inside root.
                raw_segments = relative.split("/")
                must_be_dir = raw_segments[-1] in ("", ".")
                raw_parts = [part for part in raw_segments if part not in ("", ".")]
                curr = path.parent
                missing_hit = False
                for idx, part in enumerate(raw_parts):
                    if part == "..":
                        if curr == root:
                            raise CorpusError(
                                f"links: {path.relative_to(root)}:{number}: {target!r} escapes the tree"
                            )
                        curr = curr.parent
                        if not curr.is_relative_to(root):
                            raise CorpusError(
                                f"links: {path.relative_to(root)}:{number}: {target!r} escapes the tree"
                            )
                        continue
                    curr = curr / part
                    is_last = idx == len(raw_parts) - 1
                    if not is_last and curr in verified_dirs:
                        continue
                    try:
                        st = curr.lstat()
                    except FileNotFoundError:
                        remaining = raw_parts[idx + 1 :]
                        if is_last:
                            missing_hit = True
                            break
                        if not must_be_dir and ".." not in remaining:
                            planned = curr.joinpath(*remaining)
                            if planned in allowed_missing_targets or planned == ddnn_target:
                                curr = planned
                                missing_hit = True
                                break
                        raise CorpusError(
                            f"links: {path.relative_to(root)}:{number}: {target!r} does not exist"
                        ) from None
                    except OSError as exc:
                        raise CorpusPathError(
                            f"links: cannot stat {_format_path_label(curr, root)!r}: {exc}"
                        ) from exc

                    if stat.S_ISLNK(st.st_mode):
                        kind = "symlink" if curr.exists() else "dangling symlink"
                        if is_last and not must_be_dir:
                            raise CorpusPathError(
                                f"links: {path.relative_to(root)}:{number}: {target!r} targets {kind}"
                            )
                        raise CorpusPathError(
                            f"links: {path.relative_to(root)}:{number}: {target!r} traverses {kind} "
                            f"{_format_path_label(curr, root)!r}"
                        )
                    if is_last and not must_be_dir:
                        if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                            raise CorpusPathError(
                                f"links: {path.relative_to(root)}:{number}: {target!r} targets {_describe_mode(st.st_mode)}"
                            )
                        if stat.S_ISDIR(st.st_mode):
                            verified_dirs.add(curr)
                    else:
                        if not stat.S_ISDIR(st.st_mode):
                            raise CorpusPathError(
                                f"links: {path.relative_to(root)}:{number}: {target!r} traverses "
                                f"{_describe_mode(st.st_mode)} {_format_path_label(curr, root)!r}"
                            )
                        verified_dirs.add(curr)

                if missing_hit:
                    if not must_be_dir and (curr == ddnn_target or curr in allowed_missing_targets):
                        validated_links.add(link_key)
                        continue
                    raise CorpusError(
                        f"links: {path.relative_to(root)}:{number}: {target!r} does not exist"
                    )
                validated_links.add(link_key)


def check_tokens(root: Path, *, verified_dirs: set[Path] | None = None) -> None:
    """Reject retired ``references/oce-ctl01`` tokens and host-specific paths in ACMS files."""
    if verified_dirs is None:
        verified_dirs = set()
    croot = corpus_dir(root)
    _require_regular_dir(croot, "tokens", root=root, verified_dirs=verified_dirs)
    allowed_suffixes = {".md", ".csv", ".py", ".toml", ".json", ".yml", ".yaml", ".cff", ".scad", ".gd", ".tscn", ".godot", ".html"}
    candidates: list[Path] = []
    for path in sorted(croot.rglob("*")):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        _check_ancestors_no_symlink(path, "tokens", root=root, verified_dirs=verified_dirs)
        rel_str = path.relative_to(root).as_posix()
        try:
            st = path.lstat()
        except OSError as exc:
            raise CorpusPathError(f"tokens: cannot stat {rel_str!r}: {exc}") from exc
        if stat.S_ISLNK(st.st_mode):
            kind = "symlink" if path.exists() else "dangling symlink"
            raise CorpusPathError(f"tokens: refusing {kind} {rel_str!r}")
        if stat.S_ISDIR(st.st_mode):
            if path.suffix in allowed_suffixes:
                raise CorpusPathError(f"tokens: expected regular file at {rel_str!r}, found directory")
            verified_dirs.add(path)
            continue
        if not stat.S_ISREG(st.st_mode):
            raise CorpusPathError(f"tokens: expected regular file at {rel_str!r}, found {_describe_mode(st.st_mode)}")
        candidates.append(path)

    docs_dir = root / "docs"
    if _optional_regular_dir(docs_dir, "tokens", root=root, verified_dirs=verified_dirs):
        for path in sorted(docs_dir.glob("acms-*.md")) + sorted(docs_dir.glob("acms-*.html")):
            _require_regular_file(path, "tokens", root=root, verified_dirs=verified_dirs)
            candidates.append(path)

    pkg_dir = root / "src/open_construction_equipment"
    if _optional_regular_dir(pkg_dir, "tokens", root=root, verified_dirs=verified_dirs):
        for path in sorted(pkg_dir.glob("acms_*.py")):
            _require_regular_file(path, "tokens", root=root, verified_dirs=verified_dirs)
            candidates.append(path)

    for path in candidates:
        if path.suffix not in allowed_suffixes:
            continue
        relative = path.relative_to(root).as_posix()
        if relative == "src/open_construction_equipment/acms_corpus.py":
            continue
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise CorpusError(f"tokens: cannot read {path.name}: {exc}") from exc
        if _HOST_PATH_RE.search(raw) is not None:
            raise CorpusError(f"tokens: {relative} contains a prohibited host-specific path")
        stripped = re.sub(r"`[^`\n]*`", "", raw)
        if "references/oce-ctl01" in stripped:
            raise CorpusError(f"tokens: {relative} still contains 'references/oce-ctl01'")


def check_corpus_files(root: Path, *, verified_dirs: set[Path] | None = None) -> None:
    croot = corpus_dir(root)
    for marker in ROOT_MARKERS:
        _require_file(root / marker, "corpus", root=root, verified_dirs=verified_dirs)
    for directory in ("system", "system/gate-acceptances", "deep-dives", "goal-checks", "reviews", "templates", "cad", "viewers/godot"):
        _require_regular_dir(croot / directory, "corpus", root=root, verified_dirs=verified_dirs)
    for name in ("README.md", "WAVE-1-SUMMARY.md", "system/README.md", "system/gate-acceptances/README.md"):
        _require_regular_file(croot / name, "corpus", root=root, verified_dirs=verified_dirs)


def _prefix_error(step_name: str, message: str) -> str:
    if message.startswith(f"{step_name}: "):
        return message
    return f"{step_name}: {message}"


def load_corpus(
    root: str | Path | None = None,
    *,
    allow_missing_studio_html: bool | Iterable[str] = False,
) -> Corpus:
    """Load and strictly validate the consolidated ACMS-01 corpus. Raises :class:`CorpusError`."""
    resolved = discover_root(root)
    verified_dirs: set[Path] = set()
    errors: list[str] = []
    has_path_error = False
    brief = ""
    gates: tuple[Gate, ...] = ()
    counts: dict[str, int] = {}
    interfaces: tuple[Interface, ...] = ()
    matrix: tuple[MatrixRow, ...] = ()
    matrix_counts: dict[str, int] = {}
    summary = ""
    ledger: tuple[LedgerEntry, ...] = ()
    inputs: tuple[InputEntry, ...] = ()
    baselines: tuple[BaselineEntry, ...] = ()
    budget: tuple[BudgetEntry, ...] = ()
    drifts: tuple[DriftEntry, ...] = ()
    live_targets: tuple[str, ...] = ()
    steps = (
        ("brief", lambda: load_brief(resolved, verified_dirs=verified_dirs)),
        ("gates", lambda: load_gates(resolved, verified_dirs=verified_dirs)),
        ("acceptances", lambda: load_acceptance_store(resolved, verified_dirs=verified_dirs)),
        ("interfaces", lambda: load_interfaces(resolved, verified_dirs=verified_dirs)),
        ("matrix", lambda: load_matrix(resolved, verified_dirs=verified_dirs)),
        ("ledger", lambda: load_ledger(resolved, verified_dirs=verified_dirs)),
        ("inputs", lambda: load_inputs(resolved, verified_dirs=verified_dirs)),
        ("baselines", lambda: load_baselines(resolved, verified_dirs=verified_dirs)),
        ("budget", lambda: load_budget(resolved, verified_dirs=verified_dirs)),
        ("drifts", lambda: load_drifts(resolved, verified_dirs=verified_dirs)),
        ("live_oce_targets", lambda: check_live_oce_targets(resolved, verified_dirs=verified_dirs)),
    )
    tree_steps = (
        ("licensing", lambda: check_licensing(resolved, verified_dirs=verified_dirs)),
        ("links", lambda: check_links(resolved, allow_missing_studio_html=allow_missing_studio_html, verified_dirs=verified_dirs)),
        ("tokens", lambda: check_tokens(resolved, verified_dirs=verified_dirs)),
        ("corpus", lambda: check_corpus_files(resolved, verified_dirs=verified_dirs)),
    )
    for name, step in steps:
        try:
            result = step()
        except CorpusPathError as exc:
            has_path_error = True
            errors.extend(_prefix_error(name, message) for message in exc.errors)
            continue
        except CorpusError as exc:
            errors.extend(_prefix_error(name, message) for message in exc.errors)
            continue
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
            continue
        if name == "brief":
            brief = result
        elif name == "gates":
            gates, counts = result
        elif name == "interfaces":
            interfaces = result
        elif name == "matrix":
            matrix, matrix_counts, summary = result
        elif name == "ledger":
            ledger = result
        elif name == "inputs":
            inputs = result
        elif name == "baselines":
            baselines = result
        elif name == "budget":
            budget = result
        elif name == "drifts":
            drifts = result
        elif name == "live_oce_targets":
            live_targets = result
    if errors:
        if has_path_error:
            raise CorpusPathError(errors)
        raise CorpusError(errors)
    corpus = Corpus(
        resolved,
        brief,
        gates,
        interfaces,
        matrix,
        matrix_counts,
        summary,
        ledger,
        inputs,
        baselines,
        budget,
        drifts,
        live_targets,
        counts,
    )
    for name, step in tree_steps:
        try:
            step()
        except CorpusPathError as exc:
            has_path_error = True
            errors.extend(_prefix_error(name, message) for message in exc.errors)
        except CorpusError as exc:
            errors.extend(_prefix_error(name, message) for message in exc.errors)
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    if errors:
        if has_path_error:
            raise CorpusPathError(errors)
        raise CorpusError(errors)
    return corpus


def _check_corpus_with_loaded(
    root: str | Path | None = None,
    *,
    allow_missing_studio_html: bool | Iterable[str] = False,
) -> tuple[CheckReport, Corpus | None]:
    """Validate without raising; return ``(report, corpus)`` where ``corpus`` is ``None`` on error."""
    try:
        resolved = discover_root(root)
    except ConfigError as exc:
        report = CheckReport(root=str(Path(root).resolve()) if root else str(Path.cwd()), errors=[str(exc)])
        return report, None
    report = CheckReport(root=str(resolved))
    try:
        corpus = load_corpus(resolved, allow_missing_studio_html=allow_missing_studio_html)
    except CorpusError as exc:
        report.errors.extend(exc.errors)
        if isinstance(exc, CorpusPathError):
            report.has_path_error = True
        try:
            brief_path = corpus_dir(resolved) / "BRIEF.md"
            _require_regular_file(brief_path, "brief", root=resolved)
            report.brief_sha256 = hashlib.sha256(brief_path.read_bytes()).hexdigest()
        except (CorpusError, OSError):
            pass
        return report, None
    report.brief_sha256 = corpus.brief_digest
    report.gate_count = len(corpus.gates)
    report.gates_signed = corpus.gate_counts.get("signed", 0)
    report.gates_unsigned = corpus.gate_counts.get("unsigned", 0)
    report.gates_superseded = corpus.gate_counts.get("superseded", 0)
    report.gates_withdrawn = corpus.gate_counts.get("withdrawn", 0)
    report.register_rows = len(corpus.interfaces)
    report.register_fields = len(INTERFACE_HEADER)
    report.interface_rows = len(corpus.interfaces)
    report.matrix_rows = len(corpus.matrix)
    report.matrix = dict(corpus.matrix_counts)
    report.ledger_rows = len(corpus.ledger)
    report.input_rows = len(corpus.inputs)
    report.baseline_rows = len(corpus.baselines)
    report.budget_rows = len(corpus.budget)
    report.drift_rows = len(corpus.drifts)
    report.live_oce_targets = len(corpus.live_oce_targets)
    return report, corpus


def check_corpus(
    root: str | Path | None = None,
    *,
    allow_missing_studio_html: bool | Iterable[str] = False,
) -> CheckReport:
    """Validate without raising; return a structured report."""
    report, _ = _check_corpus_with_loaded(root, allow_missing_studio_html=allow_missing_studio_html)
    return report


def report_json(report: CheckReport) -> str:
    return json.dumps(report.as_dict(), indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
