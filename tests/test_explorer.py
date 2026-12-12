# SPDX-License-Identifier: Apache-2.0
import contextlib
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import (
    EXPLORER_BUNDLE_REL,
    EXPLORER_HTML_REL,
    EXPLORER_NOJEKYLL_REL,
    PORTFOLIO_SUMMARY_REL,
    _acms_concept_summary,
    _repo_metadata,
    build_all_explorer_artifacts,
    build_explorer_bundle,
    render_explorer_html,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

ROOT = repository_root()


def _rewrite_csv(path: Path, mutate) -> None:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
        fieldnames = list(rows[0])
    mutate(rows)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _copy_full_checkout(destination: Path) -> Path:
    for name in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects", "schemas"):
        shutil.copytree(ROOT / name, destination / name)
    shutil.copytree(ROOT / "src", destination / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for filename in ("LICENSE", "NOTICE.md", "README.md", "pyproject.toml"):
        shutil.copyfile(ROOT / filename, destination / filename)
    return destination


class ExplorerAndPortfolioSummaryTests(unittest.TestCase):
    def _metadata_fixture(self, root: Path, data_patterns: list[str], strict_schema: str) -> None:
        (root / "src").mkdir()
        (root / "schemas").mkdir()
        (root / "assets").mkdir()
        (root / "hardware/ctl01/cad").mkdir(parents=True)
        (root / "projects/bunker01/cad").mkdir(parents=True)
        (root / "assets/part.scad").write_text("cube(1);\n", encoding="ascii")
        lines = [
            "[project]",
            'version = "1.2.3"',
            'dependencies = ["alpha"]',
            "",
            "[tool.setuptools.data-files]",
            '"share/parts" = [' + ", ".join(json.dumps(pattern) for pattern in data_patterns) + "]",
        ]
        (root / "pyproject.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        (root / "schemas/a.schema.json").write_text(strict_schema, encoding="utf-8")
        (root / "schemas/b.schema.json").write_text(
            json.dumps({
                "type": "object",
                "properties": {"nested": {"type": "object", "additionalProperties": False}},
            }),
            encoding="utf-8",
        )
        (root / "schemas/c.schema.json").write_text(
            '{\n  "type": "object",\n  "additionalProperties" : false\n}\n',
            encoding="utf-8",
        )

    def test_repo_metadata_counts_only_root_strict_schemas_and_scans_every_glob(self):
        with tempfile.TemporaryDirectory(prefix="oce-metadata-") as directory:
            root = Path(directory)
            self._metadata_fixture(
                root,
                ["assets", "assets/*"],
                json.dumps({"type": "object", "additionalProperties": False}),
            )
            metadata = _repo_metadata(root)
            self.assertEqual(metadata["schema_count_total"], 3)
            self.assertEqual(metadata["schema_count_strict"], 2)
            self.assertEqual(metadata["scad_in_src_or_wheel"], 1)
            self.assertEqual(metadata["runtime_dependencies_count"], 1)

            # No stale process-wide cache: schema, pyproject and SCAD changes are visible immediately.
            (root / "schemas/b.schema.json").write_text(
                '{\n  "type": "object",\n  "additionalProperties" : false\n}\n',
                encoding="utf-8",
            )
            (root / "pyproject.toml").write_text(
                (root / "pyproject.toml").read_text(encoding="utf-8")
                .replace('"1.2.3"', '"1.2.4"')
                .replace("assets/*", "assets/**/*"),
                encoding="utf-8",
            )
            (root / "assets/second.scad").write_text("cube(2);\n", encoding="ascii")
            refreshed = _repo_metadata(root)
            self.assertEqual(refreshed["package_version"], "1.2.4")
            self.assertEqual(refreshed["schema_count_strict"], 3)
            self.assertEqual(refreshed["scad_in_src_or_wheel"], 2)
            self.assertEqual(refreshed, _repo_metadata(root))

    def test_repo_metadata_fails_closed_on_invalid_schema_json(self):
        with tempfile.TemporaryDirectory(prefix="oce-metadata-bad-") as directory:
            root = Path(directory)
            self._metadata_fixture(root, ["assets/*"], "{}")
            (root / "schemas/c.schema.json").write_text("{not json", encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "not valid JSON"):
                _repo_metadata(root)

    def test_acms_gate_status_and_pin_failures_are_controlled(self):
        with tempfile.TemporaryDirectory(prefix="oce-acms-beta-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            gate_register = repo_copy / "projects/acms01/system/gate-decision-register.csv"
            matrix = repo_copy / "projects/acms01/system/reference-compliance-matrix.md"
            original_matrix = matrix.read_text(encoding="utf-8")
            original_gates = gate_register.read_text(encoding="utf-8")

            def unknown_status(rows):
                rows[0]["status"] = "pending"
            _rewrite_csv(gate_register, unknown_status)
            with self.assertRaisesRegex(ConfigError, "unknown status 'pending'"):
                _acms_concept_summary(repo_copy)
            gate_register.write_text(original_gates, encoding="utf-8")

            def blank_status(rows):
                rows[0]["status"] = ""
            _rewrite_csv(gate_register, blank_status)
            with self.assertRaisesRegex(ConfigError, "missing status"):
                _acms_concept_summary(repo_copy)
            gate_register.write_text(original_gates, encoding="utf-8")

            gate_register.write_text(
                original_gates.replace("gate,decision,status,", "gate,decision,gate_status,", 1),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ConfigError, "missing required header.*status"):
                _acms_concept_summary(repo_copy)
            gate_register.write_text(original_gates, encoding="utf-8")

            gate_register.write_text(
                original_gates.replace(",unsigned,", ",signed,", 1),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ConfigError, "signed but needs signed_by and signed_date"):
                _acms_concept_summary(repo_copy)
            gate_register.write_text(original_gates, encoding="utf-8")

            matrix.write_text(
                re.sub(r"^\*\*Overall verdict:.*$", "", original_matrix, flags=re.M),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ConfigError, "Overall verdict"):
                _acms_concept_summary(repo_copy)
            matrix.write_text(original_matrix, encoding="utf-8")

            # Malformed matrix row and a stale BRIEF pin stay fail-closed.
            matrix.write_text(
                original_matrix.replace("| 4, 17 | NOT MET |", "| 4, 17 |"),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ConfigError, "must hold 5 cells"):
                _acms_concept_summary(repo_copy)
            matrix.write_text(original_matrix, encoding="utf-8")
            pin = repo_copy / "projects/acms01/BRIEF.sha256"
            pin.unlink()
            with self.assertRaisesRegex(ConfigError, "brief or pin is missing"):
                _acms_concept_summary(repo_copy)
            pin.write_text("0" * 64 + "  BRIEF.md\n", encoding="ascii")
            with self.assertRaisesRegex(ConfigError, "stale"):
                _acms_concept_summary(repo_copy)

    def _sign_gate(self, repo_copy: Path, index: int = 0, signed_date: str = "2026-12-12") -> dict[str, str]:
        gate_register = repo_copy / "projects/acms01/system/gate-decision-register.csv"
        with gate_register.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
            fieldnames = list(rows[0])
        row = rows[index]
        gate = row["gate"]
        gate_slug = gate.removeprefix("ACMS-").lower()
        rel = f"projects/acms01/system/gate-acceptances/{gate_slug}-{signed_date}-js.md"
        acceptance = repo_copy / rel
        acceptance.parent.mkdir(parents=True, exist_ok=True)
        acceptance.write_text(f"# {gate} acceptance\n", encoding="ascii")
        digest = hashlib.sha256(acceptance.read_bytes()).hexdigest()
        row["status"] = "signed"
        row["signed_by"] = row["required_signers"]
        row["signed_date"] = signed_date
        row["evidence"] = row["evidence"] + "; " + rel + " " + digest
        with gate_register.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return row

    def test_acms_signed_gate_counts_as_passed_without_breaking_build(self):
        with tempfile.TemporaryDirectory(prefix="oce-acms-signed-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            self._sign_gate(repo_copy)
            summary = _acms_concept_summary(repo_copy)
            self.assertEqual((summary["gates_passed"], summary["gates_signed"]), (1, 1))
            self.assertEqual((summary["gates_unsigned"], summary["gate_count"]), (11, 12))
            self.assertEqual((summary["gates_superseded"], summary["gates_withdrawn"]), (0, 0))
            self.assertEqual(summary["status"], "DOES NOT SERVE")

            # The canonical repository-relative path token is the only accepted form.
            gate_register = repo_copy / "projects/acms01/system/gate-decision-register.csv"
            _rewrite_csv(
                gate_register,
                lambda rows: rows[0].__setitem__(
                    "evidence",
                    rows[0]["evidence"].replace(
                        "projects/acms01/system/gate-acceptances/", "system/gate-acceptances/"
                    ),
                ),
            )
            with self.assertRaisesRegex(ConfigError, "gate-acceptance path"):
                _acms_concept_summary(repo_copy)
            _rewrite_csv(
                gate_register,
                lambda rows: rows[0].__setitem__(
                    "evidence",
                    rows[0]["evidence"].replace(
                        "system/gate-acceptances/", "projects/acms01/system/gate-acceptances/"
                    ),
                ),
            )
            self.assertEqual(_acms_concept_summary(repo_copy)["gates_passed"], 1)
            bundle = build_explorer_bundle(repo_copy)
            self.assertEqual(bundle["acms"]["gates_passed"], 1)
            html = render_explorer_html(bundle)
            self.assertIn('a.gates_superseded + " superseded / " + a.gates_withdrawn', html)
            self.assertIn("ACMS gates are current signed passes", html)

    def test_acms_signed_gate_contract_failures_are_controlled(self):
        with tempfile.TemporaryDirectory(prefix="oce-acms-signature-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            gate_register = repo_copy / "projects/acms01/system/gate-decision-register.csv"
            signed_row = self._sign_gate(repo_copy)
            original = gate_register.read_text(encoding="utf-8")
            acceptance = repo_copy / "projects/acms01/system/gate-acceptances/g0-2026-12-12-js.md"

            def mutate(name, change, pattern):
                gate_register.write_text(original, encoding="utf-8")
                _rewrite_csv(gate_register, change)
                with self.subTest(case=name):
                    with self.assertRaisesRegex(ConfigError, pattern):
                        _acms_concept_summary(repo_copy)

            def set_field(field, value):
                def change(rows):
                    rows[0][field] = value
                return change

            mutate("missing signer", set_field("signed_by", "someone-else"), "missing required signer")
            mutate("missing acceptance", set_field("evidence", "projects/acms01/system/architecture-v1.md"), "gate-acceptance path")
            digest = hashlib.sha256(acceptance.read_bytes()).hexdigest()
            path_token = re.search(
                r"projects/acms01/system/gate-acceptances/[a-z0-9-]+\.md", signed_row["evidence"]
            ).group(0)
            mutate("missing digest", set_field("evidence", path_token), "64-hex SHA-256")
            # A path token joined directly to the digest still parses as two tokens.
            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(
                gate_register,
                lambda rows: rows[0].__setitem__("evidence", rows[0]["evidence"].replace(" " + digest, digest)),
            )
            self.assertEqual(_acms_concept_summary(repo_copy)["gates_passed"], 1)
            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(
                gate_register,
                lambda rows: rows[0].__setitem__("evidence", rows[0]["evidence"].replace(hashlib.sha256(acceptance.read_bytes()).hexdigest(), "0" * 64)),
            )
            with self.assertRaisesRegex(ConfigError, "SHA-256 mismatch"):
                _acms_concept_summary(repo_copy)

            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(gate_register, set_field("signed_date", "2026-13-01"))
            with self.assertRaisesRegex(ConfigError, "not a valid date"):
                _acms_concept_summary(repo_copy)

            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(gate_register, set_field("signed_date", "12/12/2026"))
            with self.assertRaisesRegex(ConfigError, "not ISO YYYY-MM-DD"):
                _acms_concept_summary(repo_copy)

            gate_register.write_text(original, encoding="utf-8")
            acceptance.unlink()
            with self.assertRaisesRegex(ConfigError, "acceptance file is missing"):
                _acms_concept_summary(repo_copy)
            acceptance.write_text("# ACMS-G0 acceptance\n", encoding="ascii")

            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(gate_register, lambda rows: rows[0].__setitem__("status", "unsigned"))
            with self.assertRaisesRegex(ConfigError, "unsigned but carries signed_by/signed_date"):
                _acms_concept_summary(repo_copy)

            gate_register.write_text(original, encoding="utf-8")
            _rewrite_csv(gate_register, lambda rows: rows[11].__setitem__("gate", "ACMS-G8"))
            with self.assertRaisesRegex(ConfigError, "gate IDs drifted.*missing ACMS-G7.*unexpected ACMS-G8"):
                _acms_concept_summary(repo_copy)

            gate_register.write_text(original, encoding="utf-8")
            gate_register.write_text(
                original.replace(",evidence,required_signers,", ",proof,required_signers,", 1),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ConfigError, "missing required header.*evidence"):
                _acms_concept_summary(repo_copy)

    def test_acms_superseded_and_withdrawn_are_visible_non_current(self):
        with tempfile.TemporaryDirectory(prefix="oce-acms-stale-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            gate_register = repo_copy / "projects/acms01/system/gate-decision-register.csv"
            _rewrite_csv(
                gate_register,
                lambda rows: (rows[0].__setitem__("status", "superseded"), rows[1].__setitem__("status", "withdrawn")),
            )
            summary = _acms_concept_summary(repo_copy)
            self.assertEqual(
                (
                    summary["gates_signed"], summary["gates_unsigned"],
                    summary["gates_superseded"], summary["gates_withdrawn"],
                ),
                (0, 10, 1, 1),
            )
            self.assertEqual(summary["gate_count"], 12)
            self.assertEqual(
                summary["gates_signed"] + summary["gates_unsigned"]
                + summary["gates_superseded"] + summary["gates_withdrawn"],
                summary["gate_count"],
            )
            bundle = build_explorer_bundle(repo_copy)
            html = render_explorer_html(bundle)
            self.assertIn('a.gates_superseded + " superseded / " + a.gates_withdrawn', html)
            self.assertIn("superseded gate becomes current only after a fresh signed reacceptance", html)

            self._sign_gate(repo_copy, index=0)
            reaccepted = _acms_concept_summary(repo_copy)
            self.assertEqual((reaccepted["gates_signed"], reaccepted["gates_superseded"]), (1, 0))
            self.assertEqual((reaccepted["gates_unsigned"], reaccepted["gates_withdrawn"]), (10, 1))

    def test_explorer_requires_docs_crosswalk_source_input(self):
        with tempfile.TemporaryDirectory(prefix="oce-crosswalk-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            (repo_copy / "docs/validation-and-release.md").unlink()
            with self.assertRaisesRegex(ConfigError, "docs/validation-and-release.md"):
                build_explorer_bundle(repo_copy)

    def test_committed_artifacts_match_deterministic_generator_byte_for_byte(self):
        run_a = build_all_explorer_artifacts(ROOT)
        run_b = build_all_explorer_artifacts(ROOT)
        self.assertEqual(run_a, run_b)
        for rel, expected_bytes in run_a.items():
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing committed artifact: {rel}")
            self.assertEqual(path.read_bytes(), expected_bytes, f"committed artifact drifted: {rel}")

    def test_explorer_html_safety_boundaries_accessibility_and_embedded_json(self):
        bundle_bytes = (ROOT / EXPLORER_BUNDLE_REL).read_bytes()
        html_bytes = (ROOT / EXPLORER_HTML_REL).read_bytes()
        bundle_text = bundle_bytes.decode("ascii")
        html_text = html_bytes.decode("ascii")
        bundle = json.loads(bundle_text)

        self.assertTrue(bundle_text.isascii())
        self.assertTrue(html_text.isascii())
        self.assertIn("SPDX-License-Identifier: CC-BY-SA-4.0", html_text)
        self.assertFalse(_false_owner_attribution(bundle_text))
        self.assertFalse(_false_owner_attribution(html_text))

        # Zero external URLs, zero CDN links, zero host-specific paths.
        self.assertIsNone(re.search(r"https?://|//cdn\.|<script\b[^>]*\bsrc=|<link\b[^>]*\bhref=|@import\s+url", html_text, re.I))
        for text in (bundle_text, html_text):
            self.assertIsNone(
                re.search(r"/home/|/workspace/|/Users/|[A-Za-z]:\\Users\\|file://", text, re.I)
            )

        # Embedded JSON parses identically to docs/data/explorer-bundle.json.
        data_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            html_text,
            re.S,
        )
        self.assertIsNotNone(data_match)
        assert data_match is not None
        self.assertEqual(json.loads(data_match.group(1)), bundle)

        # Accessible WAI-ARIA tab structure & prominent safety/preview boundaries.
        for token in (
            'class="skip-link"',
            'role="tablist"',
            'role="tab"',
            'aria-controls="panel-overview"',
            'aria-controls="panel-preview"',
            'role="tabpanel"',
            ".panel-inner:empty",
            "<noscript>",
            "SIMULATED_UNREVIEWED",
            "CONCEPT ONLY",
            "CLIENT_PREVIEW_UNREVIEWED",
            "Reset all sliders to pinned baseline",
            "BG-001",
        ):
            self.assertIn(token, html_text)

        # Defense-in-depth against </script> and <!-- HTML comment-open breakout inside embedded JSON.
        mutated = copy.deepcopy(bundle)
        mutated["notice"] = "Test </script><script>alert(1)</script> <!-- comment --> breakout guard"
        rendered = render_explorer_html(mutated)
        self.assertNotIn("</script><script>alert(1)</script>", rendered)
        self.assertNotIn("<!-- comment -->", rendered)
        escaped_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            rendered,
            re.S,
        )
        self.assertIsNotNone(escaped_match)
        assert escaped_match is not None
        self.assertEqual(json.loads(escaped_match.group(1))["notice"], mutated["notice"])

    def test_explorer_inline_javascript_passes_node_check(self):
        if shutil.which("node") is None:
            self.skipTest("node is not installed")
        html_text = (ROOT / EXPLORER_HTML_REL).read_text(encoding="ascii")
        js_match = re.search(r"<script>\n(.*?)\n  </script>", html_text, re.S)
        self.assertIsNotNone(js_match)
        assert js_match is not None
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="ascii", delete=True) as handle:
            handle.write(js_match.group(1))
            handle.flush()
            proc = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_explorer_inline_javascript_executes_in_node_dom_harness(self):
        if shutil.which("node") is None:
            self.skipTest("node is not installed")
        html_text = (ROOT / EXPLORER_HTML_REL).read_text(encoding="ascii")
        data_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            html_text,
            re.S,
        )
        js_match = re.search(r"<script>\n(.*?)\n  </script>", html_text, re.S)
        self.assertIsNotNone(data_match)
        self.assertIsNotNone(js_match)
        assert data_match is not None and js_match is not None

        tab_specs = re.findall(
            r'<button type="button" role="tab" id="([^"]+)" aria-controls="([^"]+)" aria-selected="([^"]+)" tabindex="([^"]+)">',
            html_text,
        )
        self.assertEqual(len(tab_specs), 8)

        harness = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

const byId = Object.create(null);
const allElements = [];

class FakeNode {
  constructor(tag, ns) {
    this.tagName = String(tag).toLowerCase();
    this.namespaceURI = ns || "http://www.w3.org/1999/xhtml";
    this.attrs = Object.create(null);
    this.children = [];
    this.listeners = Object.create(null);
    this._text = "";
    this.className = "";
    this.hidden = false;
    this.tabIndex = 0;
    this.value = "";
    this.focused = false;
    allElements.push(this);
  }
  get id() { return this.attrs.id || ""; }
  set id(v) { this.attrs.id = String(v); byId[this.attrs.id] = this; }
  get textContent() {
    if (this.children.length === 0) return this._text;
    return this._text + this.children.map((c) => c.textContent).join("");
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  setAttribute(k, v) {
    const s = String(v);
    this.attrs[k] = s;
    if (k === "id") byId[s] = this;
    if (k === "value") this.value = s;
    if (k === "tabindex") this.tabIndex = Number(s);
  }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  appendChild(child) { this.children.push(child); return child; }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  dispatchEvent(type, ev) {
    const fns = this.listeners[type] || [];
    for (const fn of fns) fn(ev || { type, preventDefault() {} });
  }
  focus() { this.focused = true; }
}

const tabs = payload.tabSpecs.map(([id, controls, selected, tabindex]) => {
  const btn = new FakeNode("button");
  btn.setAttribute("role", "tab");
  btn.setAttribute("id", id);
  btn.setAttribute("aria-controls", controls);
  btn.setAttribute("aria-selected", selected);
  btn.setAttribute("tabindex", tabindex);
  return btn;
});

for (const [, panelId, selected] of payload.tabSpecs) {
  const panel = new FakeNode("div");
  panel.setAttribute("id", panelId);
  panel.setAttribute("role", "tabpanel");
  panel.hidden = selected !== "true";
  const contentId = panelId.replace(/^panel-/, "content-");
  const inner = new FakeNode("div");
  inner.setAttribute("id", contentId);
  panel.appendChild(inner);
}

const dataNode = new FakeNode("script");
dataNode.setAttribute("id", "oce-explorer-data");
dataNode.textContent = payload.jsonText;

const svgTmpl = new FakeNode("template");
svgTmpl.setAttribute("id", "oce-svg-ns");
const svgChild = new FakeNode("svg", "http://www.w3.org/2000/svg");
svgTmpl.content = { firstElementChild: svgChild };

const documentObj = {
  getElementById(id) { return byId[id] || null; },
  querySelectorAll(sel) {
    if (sel === '[role="tab"]') return tabs.slice();
    return [];
  },
  createElement(tag) { return new FakeNode(tag); },
  createElementNS(ns, tag) { return new FakeNode(tag, ns); },
  createTextNode(text) {
    const n = new FakeNode("#text");
    n._text = String(text);
    return n;
  },
};

vm.runInNewContext(payload.jsText, { document: documentObj, Number, Math, String, Object, Array, JSON });

const panelTexts = {};
for (const [, panelId] of payload.tabSpecs) {
  const inner = byId[panelId.replace(/^panel-/, "content-")];
  panelTexts[panelId] = inner.textContent;
}

// Verify keyboard tab navigation: ArrowRight -> analyses, End -> preview, Home -> overview, ArrowLeft -> preview.
tabs[0].dispatchEvent("keydown", { key: "ArrowRight", preventDefault() {} });
const afterRight = tabs.map((t) => [t.id, t.getAttribute("aria-selected"), byId[t.getAttribute("aria-controls")].hidden]);
tabs[1].dispatchEvent("keydown", { key: "End", preventDefault() {} });
const afterEnd = tabs.map((t) => [t.id, t.getAttribute("aria-selected"), byId[t.getAttribute("aria-controls")].hidden]);
tabs[tabs.length - 1].dispatchEvent("keydown", { key: "Home", preventDefault() {} });
tabs[0].dispatchEvent("keydown", { key: "ArrowLeft", preventDefault() {} });
const afterWrapLeft = tabs[tabs.length - 1].getAttribute("aria-selected") === "true" && !byId[tabs[tabs.length - 1].getAttribute("aria-controls")].hidden;

// Verify SVG elements and Economics Y-axis non-overlap geometry.
const svgs = allElements.filter((e) => e.tagName === "svg" && e !== svgChild);
const econSvg = svgs[1];
const yAxisLine = econSvg.children.find((c) => c.tagName === "line" && c.getAttribute("x1") === c.getAttribute("x2"));
const yAxisLabels = econSvg.children.filter((c) => c.tagName === "text" && Number(c.getAttribute("x")) < Number(yAxisLine.getAttribute("x1")));

// Exercise all 5 sliders at baseline, min, max, reset, and post-reset move.
const sliderIds = ["sl-lc001-payload", "sl-lc002-speed", "sl-lc002-decel", "sl-elc-power", "sl-econ-hours"];
const baselineOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);
for (const id of sliderIds) {
  const s = byId[id];
  s.value = s.getAttribute("min");
  s.dispatchEvent("input");
  s.value = s.getAttribute("max");
  s.dispatchEvent("input");
}
const maxOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);
const resetBtn = allElements.find((e) => e.tagName === "button" && e.textContent.includes("Reset all sliders"));
resetBtn.dispatchEvent("click");
const liveAfterReset = byId["preview-live"].textContent;
const resetOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);

byId["sl-lc001-payload"].value = "500";
byId["sl-lc001-payload"].dispatchEvent("input");
const liveAfterSliderMove = byId["preview-live"].textContent;

const acmsLinks = allElements
  .filter((e) => e.tagName === "a")
  .map((e) => ({ href: e.getAttribute("href"), text: e.textContent }));

process.stdout.write(JSON.stringify({
  panelLengths: Object.fromEntries(Object.entries(panelTexts).map(([k, v]) => [k, v.length])),
  anyBadTokens: Object.values(panelTexts).some((t) => /\b(NaN|undefined|Infinity)\b/.test(t)),
  acmsPanelText: panelTexts["panel-acms"],
  acmsLinks,
  afterRight,
  afterEnd,
  afterWrapLeft,
  svgCount: svgs.length,
  svgNamespaces: svgs.map((s) => s.namespaceURI),
  econYAxisX: Number(yAxisLine.getAttribute("x1")),
  econYLabels: yAxisLabels.map((l) => ({ x: Number(l.getAttribute("x")), anchor: l.getAttribute("text-anchor"), text: l.textContent })),
  baselineOutputs,
  maxOutputs,
  resetOutputs,
  liveAfterReset,
  liveAfterSliderMove,
}));
"""
        with tempfile.TemporaryDirectory(prefix="oce-dom-harness-") as temp_dir:
            payload_path = Path(temp_dir) / "payload.json"
            harness_path = Path(temp_dir) / "harness.js"
            payload_path.write_text(
                json.dumps({"jsonText": data_match.group(1), "jsText": js_match.group(1), "tabSpecs": tab_specs}),
                encoding="utf-8",
            )
            harness_path.write_text(harness, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(harness_path), str(payload_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)

        # All 8 panels populated and free of NaN/undefined/Infinity.
        self.assertEqual(len(result["panelLengths"]), 8)
        for panel_id, length in result["panelLengths"].items():
            self.assertGreater(length, 100, f"panel {panel_id} rendered too little text")
        self.assertFalse(result["anyBadTokens"])

        # Keyboard navigation transitions.
        self.assertEqual([row[0] for row in result["afterRight"] if row[1] == "true"], ["tab-analyses"])
        self.assertEqual([row[0] for row in result["afterRight"] if row[2] is False], ["tab-analyses"])
        self.assertEqual([row[0] for row in result["afterEnd"] if row[1] == "true"], ["tab-preview"])
        self.assertTrue(result["afterWrapLeft"])

        # Both SVG charts created in SVG namespace; Economics Y-axis labels right-aligned left of axis.
        self.assertEqual(result["svgCount"], 2)
        self.assertEqual(result["svgNamespaces"], ["http://www.w3.org/2000/svg", "http://www.w3.org/2000/svg"])
        self.assertGreaterEqual(result["econYAxisX"], 84)
        self.assertEqual(len(result["econYLabels"]), 2)
        for label in result["econYLabels"]:
            self.assertEqual(label["anchor"], "end")
            self.assertLessEqual(label["x"], result["econYAxisX"] - 4)

        # Sliders update outputs, Reset restores baseline identically, and subsequent move clears live status.
        self.assertEqual(len(result["baselineOutputs"]), 4)
        self.assertNotEqual(result["baselineOutputs"], result["maxOutputs"])
        self.assertEqual(result["baselineOutputs"], result["resetOutputs"])
        self.assertIn("Reset all CLIENT_PREVIEW_UNREVIEWED sliders", result["liveAfterReset"])
        self.assertEqual(result["liveAfterSliderMove"], "")
        self.assertFalse(any(re.search(r"\b(NaN|undefined|Infinity)\b", s) for s in result["maxOutputs"]))

        # ACMS panel derives its verdict and gate accounting, presents the exact M1 miss,
        # and shows source-checkout paths as text because docs/ is the Pages root.
        self.assertIn("DOES NOT SERVE", result["acmsPanelText"])
        self.assertIn("0 signed / 12 unsigned / 0 superseded / 0 withdrawn of 12", result["acmsPanelText"])
        self.assertIn("M1 misses by 38.01 points", result["acmsPanelText"])
        self.assertIn("docs/validation-and-release.md", result["acmsPanelText"])
        self.assertIn("projects/acms01/system/safety-case-v0.md", result["acmsPanelText"])
        self.assertIn("copyable source paths, not clickable published pages", result["acmsPanelText"])
        self.assertEqual(result["acmsLinks"], [])

    def test_portfolio_summary_acyclic_sha256_and_invariants(self):
        receipt_bytes = (ROOT / PORTFOLIO_SUMMARY_REL).read_bytes()
        bundle_bytes = (ROOT / EXPLORER_BUNDLE_REL).read_bytes()
        html_bytes = (ROOT / EXPLORER_HTML_REL).read_bytes()
        receipt_text = receipt_bytes.decode("ascii")
        receipt = json.loads(receipt_text)

        self.assertFalse(_false_owner_attribution(receipt_text))
        self.assertIsNone(re.search(r"/home/|/workspace/|/Users/|[A-Za-z]:\\Users\\|file://", receipt_text, re.I))

        # Strictly acyclic DAG: neither explorer artifact contains portfolio-summary.json's hash.
        receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()
        self.assertNotIn(receipt_sha.encode("ascii"), bundle_bytes)
        self.assertNotIn(receipt_sha.encode("ascii"), html_bytes)
        self.assertNotIn(PORTFOLIO_SUMMARY_REL, receipt["artifact_pins"])

        # Every pinned artifact matches on-disk SHA-256 and exact byte length.
        for rel, pin in receipt["artifact_pins"].items():
            target = ROOT / rel
            self.assertTrue(target.is_file(), f"missing pinned artifact: {rel}")
            raw = target.read_bytes()
            self.assertEqual(pin["size_bytes"], len(raw), f"size mismatch for {rel}")
            self.assertEqual(pin["sha256"], hashlib.sha256(raw).hexdigest(), f"sha256 mismatch for {rel}")

        # Safety and packaging invariants.
        self.assertEqual(receipt["package_version"], "0.5.0")
        self.assertEqual(receipt["runtime_dependencies_count"], 0)
        self.assertEqual(receipt["scad_in_src_or_wheel"], 0)
        self.assertIs(receipt["physical_validation_performed"], False)
        self.assertIs(receipt["construction_authorized"], False)
        self.assertIs(receipt["fabrication_release"], False)
        self.assertIs(receipt["operational_release"], False)
        self.assertEqual(receipt["readiness_summary"]["lifecycle_gates_met"], 0)
        self.assertEqual(receipt["readiness_summary"]["lifecycle_gates_total"], 8)
        self.assertEqual(receipt["readiness_summary"]["bunker_human_gates_resolved"], 0)
        self.assertEqual(receipt["readiness_summary"]["bunker_human_gates_total"], 15)
        self.assertIsNone(receipt["settlement_007_summary"]["tier_2_total_mass_kg"])

    def test_drift_detection_fails_closed_in_cli_and_validation(self):
        with tempfile.TemporaryDirectory(prefix="oce-explorer-drift-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            # Tamper with docs/index.html
            (repo_copy / EXPLORER_HTML_REL).write_text("<!DOCTYPE html>\n<!-- tampered -->\n", encoding="ascii")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = cli.main(["build-explorer", "--root", str(repo_copy), "--check"])
            self.assertEqual(rc, 1)
            self.assertIn("DRIFT:", stderr.getvalue())

            report = validate_repository(repo_copy)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["explorerArtifactsChecked"], 0)
            self.assertTrue(any("offline explorer" in err for err in report["errors"]), report["errors"])

            # Restore index.html and tamper only with portfolio-summary.json
            (repo_copy / EXPLORER_HTML_REL).write_bytes((ROOT / EXPLORER_HTML_REL).read_bytes())
            bad_receipt = json.loads((ROOT / PORTFOLIO_SUMMARY_REL).read_text(encoding="ascii"))
            bad_receipt["notice"] = "Tampered notice"
            (repo_copy / PORTFOLIO_SUMMARY_REL).write_text(json.dumps(bad_receipt, indent=2) + "\n", encoding="ascii")
            stdout2, stderr2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout2), contextlib.redirect_stderr(stderr2):
                rc2 = cli.main(["portfolio-summary", "--root", str(repo_copy), "--check"])
            self.assertEqual(rc2, 1)
            self.assertIn("DRIFT:", stderr2.getvalue())

            report2 = validate_repository(repo_copy)
            self.assertEqual(report2["status"], "failed")
            self.assertEqual(report2["explorerArtifactsChecked"], 1)
            self.assertEqual(report2["portfolioSummaryChecked"], 0)
            self.assertTrue(any("portfolio summary" in err for err in report2["errors"]), report2["errors"])

    def test_explorer_bundle_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/explorer-bundle.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads((ROOT / EXPLORER_BUNDLE_REL).read_text(encoding="ascii"))
        validator.validate(doc)

        # Negative cases: unknown key, physical validation true, resolved gate, non-null Tier-2 mass.
        bad_extra = copy.deepcopy(doc)
        bad_extra["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_gate = copy.deepcopy(doc)
        bad_gate["bunker"]["human_gates"][0]["status"] = "RESOLVED"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_gate)

        bad_mass = copy.deepcopy(doc)
        bad_mass["campaign_bom_s007"]["tier_2_r0_cap_inc_concept"]["tier_2_total_mass_kg"] = 12.5
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_mass)

        bad_cdn = copy.deepcopy(doc)
        bad_cdn["repository_invariants"]["external_cdn_dependencies"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_cdn)

        bad_acms = copy.deepcopy(doc)
        del bad_acms["acms"]["gates_signed"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms)

        bad_acms_status = copy.deepcopy(doc)
        bad_acms_status["acms"]["status"] = 5
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_status)

        bad_acms_superseded = copy.deepcopy(doc)
        del bad_acms_superseded["acms"]["gates_superseded"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_superseded)

        bad_acms_count = copy.deepcopy(doc)
        bad_acms_count["acms"]["gate_count"] = 13
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_count)

        bad_acms_link = copy.deepcopy(doc)
        del bad_acms_link["acms"]["links"]["crosswalk"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_link)

        bad_acms_m1 = copy.deepcopy(doc)
        bad_acms_m1["acms"]["m1_miss_points"] = "38"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_m1)

    def test_portfolio_summary_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/portfolio-summary.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads((ROOT / PORTFOLIO_SUMMARY_REL).read_text(encoding="ascii"))
        validator.validate(doc)

        # Negative cases: unknown key, scad_in_src_or_wheel != 0, bad sha256, fabrication_release true.
        bad_extra = copy.deepcopy(doc)
        bad_extra["generatedAt"] = "2026-01-01T00:00:00Z"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_scad = copy.deepcopy(doc)
        bad_scad["scad_in_src_or_wheel"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_scad)

        bad_sha = copy.deepcopy(doc)
        bad_sha["artifact_pins"][EXPLORER_HTML_REL]["sha256"] = "not-a-hex-hash"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_sha)

        bad_release = copy.deepcopy(doc)
        bad_release["fabrication_release"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_release)


if __name__ == "__main__":
    unittest.main()
