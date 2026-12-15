# SPDX-License-Identifier: Apache-2.0
"""CLI, offline HTML studio, CSP, pure-ASCII, and JS syntax tests for ACMS-V2."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_studio import (
    ACMS_V2_HTML_REL,
    ACMS_V2_SUITE_SCHEMA,
    build_acms_v2_suite_bundle,
    render_acms_v2_studio_html,
)
from open_construction_equipment.validation import repository_root

ROOT = repository_root()


class AcmsV2StudioAndCliTests(unittest.TestCase):
    def test_committed_studio_html_matches_generator_csp_ascii_and_node(self) -> None:
        committed_path = ROOT / ACMS_V2_HTML_REL
        self.assertTrue(committed_path.is_file())
        committed_bytes = committed_path.read_bytes()
        bundle = build_acms_v2_suite_bundle()
        rendered = render_acms_v2_studio_html(bundle, committed_path)
        self.assertTrue(rendered.isascii())
        self.assertEqual(committed_bytes, rendered.encode("ascii"))
        self.assertNotIn("style=", rendered)
        self.assertNotIn("../", rendered)
        urls = re.findall(r"https?://[^\s'\"<>]+", rendered)
        self.assertEqual(urls, ["http://www.w3.org/2000/svg"])
        self.assertIn("Content-Security-Policy", rendered)
        self.assertRegex(rendered, r"script-src 'sha256-[A-Za-z0-9+/=]+'")
        self.assertRegex(rendered, r"style-src 'sha256-[A-Za-z0-9+/=]+'")
        self.assertNotIn("&#x27;", rendered)
        self.assertIn("<noscript>", rendered)
        self.assertIn('<main id="main-content">', rendered)
        self.assertIn('scope="col"', rendered)
        self.assertIn('aria-controls="tab-compiler"', rendered)
        self.assertIn('aria-labelledby="btn-tab-compiler"', rendered)
        self.assertIn('aria-controls="tab-rigs"', rendered)
        self.assertIn('aria-labelledby="btn-tab-rigs"', rendered)
        self.assertIn('id="acms-v2-rigs"', rendered)
        self.assertIn('id="rig2b-wedge-svg"', rendered)
        self.assertIn('id="rig1-wear-svg"', rendered)
        self.assertIn('id="r2-angle-slider"', rendered)
        self.assertIn('id="r1-cycle-slider"', rendered)
        self.assertIn('aria-live="polite"', rendered)
        self.assertIn("CLIENT_PREVIEW_UNREVIEWED", rendered)
        self.assertIn("134.33 MWh", rendered)

        if shutil.which("node") is not None:
            scripts = re.findall(r"<script>(.*?)</script>", rendered, re.S)
            self.assertEqual(len(scripts), 1)
            with tempfile.TemporaryDirectory(prefix="oce-v2-js-") as tmp:
                js_file = Path(tmp) / "studio.js"
                js_file.write_text(scripts[0], encoding="ascii")
                proc = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cli_modes_and_error_guards(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-v2-cli-") as tmp:
            tmp_path = Path(tmp)
            # --check against committed HTML
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--check"])
            self.assertEqual(rc, 0, err.getvalue())

            # --physics --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--physics", "--output-dir", str(tmp_path / "p"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            p_doc = json.loads(out.getvalue())
            self.assertTrue(p_doc["all11ContradictionsClosedInV2"])

            # --compile V3 --mjcf-out --json
            mjcf_path = tmp_path / "v3.xml"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(
                    ["acms-v2", "--compile", "V3", "--mjcf-out", str(mjcf_path), "--output-dir", str(tmp_path / "c"), "--json"]
                )
            self.assertEqual(rc, 0, err.getvalue())
            c_doc = json.loads(out.getvalue())
            self.assertEqual(c_doc["variantId"], "V3")
            self.assertTrue(mjcf_path.is_file())

            # --simulate --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--simulate", "--output-dir", str(tmp_path / "s"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            self.assertTrue(json.loads(out.getvalue())["allScenariosPassed"])

            # --all --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--all", "--output-dir", str(tmp_path / "a"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            a_doc = json.loads(out.getvalue())
            self.assertEqual(a_doc["schema"], ACMS_V2_SUITE_SCHEMA)

            # --studio --out to tmp file
            html_out = tmp_path / "studio.html"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--studio", "--out", str(html_out)])
            self.assertEqual(rc, 0, err.getvalue())
            self.assertTrue(html_out.is_file())

            # Symlink root / parent confinement fail closed with exit 2
            sym_root = tmp_path / "sym_root"
            sym_root.symlink_to(ROOT)
            sym_dir = tmp_path / "sym_out_dir"
            target_dir = tmp_path / "real_out_dir"
            target_dir.mkdir()
            sym_dir.symlink_to(target_dir)

            # Invalid combinations & symlink escapes fail closed with exit 2
            for bad_args in (
                ["acms-v2", "--mjcf-out", str(mjcf_path)],
                ["acms-v2", "--check", "--out", str(html_out)],
                ["acms-v2", "--physics", "--simulate"],
                ["acms-v2", "--studio", "--physics"],
                ["acms-v2", "--studio", "--all"],
                ["acms-v2", "--check", "--all"],
                ["acms-v2", "--studio", "--output-dir", str(tmp_path / "bad_out")],
                ["acms-v2", "--physics", "--root", str(ROOT)],
                ["acms-v2", "--studio", "--root", str(ROOT), "--out", str(html_out)],
                ["acms-v2", "--studio", "--root", str(sym_root), "--out", str(sym_root / "escape.html")],
                ["acms-v2", "--check", "--root", str(sym_root)],
                ["acms-v2", "--studio", "--out", str(sym_dir / "escape.html")],
            ):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = cli.main(bad_args)
                self.assertEqual(rc, 2, f"expected fail-closed exit 2 for {bad_args}")


if __name__ == "__main__":
    unittest.main()
