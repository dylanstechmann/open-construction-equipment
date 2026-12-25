# SPDX-License-Identifier: Apache-2.0
"""Single offline verification entry point for a clean checkout."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
_PRINT_LOCK = threading.Lock()
_MAX_WORKERS = min(8, os.cpu_count() or 1)
_SLOW_TEST_MODULES = (
    "tests.test_acms_corpus_tooling",
    "tests.test_acms_oce_engineering",
    "tests.test_acms_workcell",
    "tests.test_acms_supply_equipment",
    "tests.test_acms_documents",
    "tests.test_explorer",
    "tests.test_bom_validation",
    "tests.test_cli",
    "tests.test_fabrication_readiness",
    "tests.test_settlement_multisite",
    "tests.test_settlement_006",
    "tests.test_settlement_007",
)


def _child_env(extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "src"), env.get("PYTHONPATH"))))
    if sys.dont_write_bytecode:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    return env


def _log(*parts: object) -> None:
    with _PRINT_LOCK:
        print(*parts, flush=True)


def run(
    command: list[str],
    *,
    capture: bool = False,
    extra_env: dict[str, str] | None = None,
    timeout: int = 120,
) -> subprocess.CompletedProcess[str]:
    _log("+", " ".join(command))
    return subprocess.run(
        command,
        cwd=ROOT,
        env=_child_env(extra_env),
        text=True,
        capture_output=capture,
        check=False,
        timeout=timeout,
    )


def require(result: subprocess.CompletedProcess[str], label: str) -> str:
    if result.returncode != 0:
        if result.stdout:
            print(result.stdout, file=sys.stderr)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        raise RuntimeError(f"{label} failed with exit {result.returncode}")
    return result.stdout


def static_openscad_check() -> str:
    sources = (
        sorted((ROOT / "hardware/ctl01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/mpg01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-printer01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-batcher01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-carrier01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-crawler-m2/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-rail-arm01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-m-earth/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-m-press/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-m-set/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-m-serve/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-manifold-6s/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-spine-2700/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig1-manifold-bench/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig2-mpress-die/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig3-mset-truss/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig4-mserve-spine/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig5-closed-loop-room/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-feedstock-cells/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-rig0-mearth-site/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/acms-v2-fleet-bootstrap/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/oce-exc-deep01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/oce-quarry-plant01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/oce-mine-underground01/cad").glob("*.scad"))
        + sorted((ROOT / "hardware/bunker-multiscale/cad").glob("*.scad"))
        + sorted((ROOT / "projects/bunker01/cad").glob("*.scad"))
        + sorted((ROOT / "projects/acms01/cad").glob("*.scad"))
    )
    if len(sources) != 55:
        raise RuntimeError(f"expected 55 tracked OpenSCAD sources, found {len(sources)}")
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
            if text.count(opening) != text.count(closing):
                raise RuntimeError(f"static OpenSCAD delimiter check failed: {source}")
    if shutil.which("openscad") is None:
        return f"OpenSCAD unavailable; {len(sources)} sources passed static delimiter checks; rendering not run (optional)."
    return f"OpenSCAD is installed but rendering is not required by the offline gate; {len(sources)} sources passed static delimiter checks."


def run_twice_and_compare(
    command: list[str], artifact_names: tuple[str, ...], label: str
) -> tuple[bytes, ...]:
    """Run one JSON command in isolated directories and compare every artifact."""

    runs: list[tuple[bytes, ...]] = []
    for suffix in ("a", "b"):
        directory = ROOT / "builds/check" / f"{label}-{suffix}"
        expanded = [part.replace("{output}", str(directory)) for part in command]
        stdout = require(run(expanded, capture=True), f"{label} {suffix}")
        result_path = directory / "result.json"
        if not result_path.is_file() or result_path.read_bytes() != stdout.encode("utf-8"):
            raise RuntimeError(f"{label} {suffix} result.json does not match JSON stdout")
        payloads = tuple((directory / name).read_bytes() for name in artifact_names)
        runs.append(payloads)
    if runs[0] != runs[1]:
        raise RuntimeError(f"deterministic {label} outputs differ")
    _log(f"Deterministic {label}: {', '.join(artifact_names)} byte-identical")
    return runs[0]


def run_json_twice(command: list[str], label: str) -> str:
    """Run a stdout-only JSON command under PYTHONHASHSEED=0 and 42 and compare exact bytes."""
    outputs = []
    for seed in ("0", "42"):
        stdout = require(run(command, capture=True, extra_env={"PYTHONHASHSEED": seed}), f"{label} hashseed={seed}")
        json.loads(stdout)
        outputs.append(stdout.encode("utf-8"))
    if outputs[0] != outputs[1]:
        raise RuntimeError(f"deterministic {label} stdout JSON differs between PYTHONHASHSEED=0 and 42")
    _log(f"Deterministic {label} stdout JSON (PYTHONHASHSEED=0 vs 42): byte-identical")
    return outputs[0].decode("utf-8")


def run_python_tests() -> None:
    """Discover and execute every tests/test_*.py module in isolated subprocesses."""

    test_files = sorted((ROOT / "tests").rglob("test_*.py"))
    if not test_files:
        raise RuntimeError("no test_*.py modules discovered under tests/")
    modules = [
        ".".join(path.relative_to(ROOT).with_suffix("").parts)
        for path in test_files
    ]
    # Schedule the longest-running modules first so workers finish evenly.
    priority = {name: index for index, name in enumerate(_SLOW_TEST_MODULES)}
    modules.sort(key=lambda name: (priority.get(name, len(_SLOW_TEST_MODULES)), name))
    _log(f"+ running {len(modules)} unittest modules across {_MAX_WORKERS} workers")

    def run_module(module: str) -> tuple[str, subprocess.CompletedProcess[str]]:
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", module, "-v"],
                cwd=ROOT, env=_child_env(), text=True, capture_output=True, check=False, timeout=300,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Python tests timed out in {module} after {exc.timeout}s") from exc
        return module, proc

    total_tests = 0
    total_skips = 0
    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        results = list(executor.map(run_module, modules))
    for module, proc in results:
        if proc.returncode != 0:
            if proc.stdout:
                print(proc.stdout, file=sys.stderr)
            if proc.stderr:
                print(proc.stderr, file=sys.stderr)
            raise RuntimeError(f"Python tests failed in {module} with exit {proc.returncode}")
        ran_match = re.search(r"Ran (\d+) tests? in", proc.stderr)
        if not ran_match:
            raise RuntimeError(f"could not parse unittest count for {module}")
        total_tests += int(ran_match.group(1))
        skip_match = re.search(r"skipped=(\d+)", proc.stderr)
        if skip_match:
            total_skips += int(skip_match.group(1))
    skip_note = f" (skipped={total_skips})" if total_skips else ""
    _log(f"Python tests: Ran {total_tests} tests across {len(modules)} modules — OK{skip_note}")


def validate_generated_cad_sources(scene, output_dir: Path | None = None) -> None:
    """Check pure/emitted CAD text without importing or executing external tools."""

    from open_construction_equipment.cad_blender import (
        export_wavefront,
        generate_blender_python,
        generate_freecad_python,
        generate_mujoco_mjcf,
        generate_openscad,
    )

    obj, mtl = export_wavefront(scene)
    generated = {
        "scene.obj": obj,
        "scene.mtl": mtl,
        "blender_scene.py": generate_blender_python(scene),
        "ctl01_bunker_physics.xml": generate_mujoco_mjcf(scene),
        "scene.scad": generate_openscad(scene),
        "scene_freecad.py": generate_freecad_python(scene),
    }
    if output_dir is not None:
        for name, expected in generated.items():
            if (output_dir / name).read_text(encoding="utf-8") != expected:
                raise RuntimeError(f"emitted CAD content differs from pure generator: {name}")
    if "mtllib scene.mtl\n" not in generated["scene.obj"]:
        raise RuntimeError("generated OBJ lacks mtllib scene.mtl")
    ET.fromstring(generated["ctl01_bunker_physics.xml"])
    compile(generated["blender_scene.py"], "blender_scene.py", "exec")
    compile(generated["scene_freecad.py"], "scene_freecad.py", "exec")
    openscad = generated["scene.scad"]
    for opening, closing in (("{", "}"), ("(", ")"), ("[", "]")):
        if openscad.count(opening) != openscad.count(closing):
            raise RuntimeError("generated scene.scad has unbalanced delimiters")


def main() -> int:
    require(run([sys.executable, "-m", "compileall", "-q", "src", "tests", "tools", "firmware/ctl01", "firmware/acms_v2", "firmware/mpg01"]), "Python compile")
    run_python_tests()
    cli_base = [sys.executable, "-m", "open_construction_equipment"]
    dual_artifact_specs = {
        "demo": ([*cli_base, "simulate", "--output-dir", "{output}", "--json"], ("result.json", "trajectory.svg")),
        "analysis": ([*cli_base, "analyze", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-lc002": ([*cli_base, "analyze", "--case", "lc002", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-lc003": ([*cli_base, "analyze", "--case", "lc003", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-hydraulic": ([*cli_base, "analyze", "--case", "hydraulic", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-electrical-thermal": (
            [*cli_base, "analyze", "--case", "electrical-thermal", "--output-dir", "{output}", "--json"], ("result.json",),
        ),
        "build-plan": ([*cli_base, "build-plan", "--output-dir", "{output}", "--json"], ("result.json",)),
        "mansion-ground": ([*cli_base, "build-plan", "--project", "mansion", "--site-case", "A",
                           "--ground-case", "examples/mansion/synthetic-ground.json",
                           "--output-dir", "{output}", "--json"], ("result.json",)),
        "frame-shop": ([*cli_base, "build-plan", "--project", "mansion", "--site-case", "A",
                        "--foundation", "examples/mansion/synthetic-foundation.json",
                        "--ground-case", "examples/mansion/synthetic-ground.json",
                        "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                        "--concrete-flow", "examples/concrete/synthetic-mansion.json",
                        "--frame-shop", "examples/mansion/synthetic-frame-shop.json",
                        "--output-dir", "{output}", "--json"], ("result.json",)),
        "shipyard-blocks": ([*cli_base, "build-plan", "--project", "cruise",
                            "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                            "--output-dir", "{output}", "--json"], ("result.json",)),
        "plate-shop": ([*cli_base, "build-plan", "--project", "cruise",
                        "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                        "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                        "--plate-shop", "examples/shipyard/synthetic-cruise-plate-shop.json",
                        "--dock-handling", "examples/shipyard/synthetic-cruise-handling.json",
                        "--float-out-case", "examples/shipyard/synthetic-cruise-float-out.json",
                        "--output-dir", "{output}", "--json"], ("result.json",)),
        "dock-handling": ([*cli_base, "build-plan", "--project", "cruise",
                           "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                           "--dock-handling", "examples/shipyard/synthetic-cruise-handling.json",
                           "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                           "--output-dir", "{output}", "--json"], ("result.json",)),
        "float-out": ([*cli_base, "build-plan", "--project", "cruise",
                       "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                       "--dock-handling", "examples/shipyard/synthetic-cruise-handling.json",
                       "--float-out-case", "examples/shipyard/synthetic-cruise-float-out.json",
                       "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                       "--output-dir", "{output}", "--json"], ("result.json",)),
        "quay-outfit": ([*cli_base, "build-plan", "--project", "cruise",
                         "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                         "--dock-handling", "examples/shipyard/synthetic-cruise-handling.json",
                         "--float-out-case", "examples/shipyard/synthetic-cruise-float-out.json",
                         "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                         "--quay-outfit", "examples/shipyard/synthetic-cruise-quay-outfit.json",
                         "--output-dir", "{output}", "--json"], ("result.json",)),
        "steel-flow": ([*cli_base, "build-plan", "--project", "cruise", "--steel", "scrap",
                        "--block-plan", "examples/shipyard/synthetic-cruise-blocks.json",
                        "--steel-flow", "examples/supply/synthetic-steel-flow.json",
                        "--output-dir", "{output}", "--json"], ("result.json",)),
        "concrete-flow": ([*cli_base, "build-plan", "--project", "bunker",
                           "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                           "--output-dir", "{output}", "--json"], ("result.json",)),
        "build-plan-earthworks": ([*cli_base, "build-plan", "--earthworks", "heaped", "--haulers", "3",
                                   "--missing-receipt", "5", "--output-dir", "{output}", "--json"], ("result.json",)),
        "earthwork-mission": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3",
                              "--mission-case", "examples/earthworks/synthetic-return-hold.json",
                              "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                              "--output-dir", "{output}", "--json"], ("result.json",)),
        "temporary-works": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3",
                             "--mission-case", "examples/earthworks/synthetic-native-mission.json",
                             "--temporary-works", "examples/earthworks/synthetic-temporary-works.json",
                             "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                             "--output-dir", "{output}", "--json"], ("result.json",)),
        "earthwork-costs": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3", "--repeats", "100",
                             "--mission-case", "examples/earthworks/synthetic-native-mission.json",
                             "--temporary-works", "examples/earthworks/synthetic-temporary-works.json",
                             "--earthwork-costs", "examples/earthworks/synthetic-earthwork-costs.json",
                             "--output-dir", "{output}", "--json"], ("result.json",)),
        "backfill": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3",
                      "--mission-case", "examples/earthworks/synthetic-native-mission.json",
                      "--temporary-works", "examples/earthworks/synthetic-temporary-works.json",
                      "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                      "--backfill-case", "examples/earthworks/synthetic-backfill.json",
                      "--output-dir", "{output}", "--json"], ("result.json",)),
        "excavator-cycle": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3",
                             "--arm-cycle", "examples/earthworks/synthetic-extended-arm-cycle.json",
                             "--mission-case", "examples/earthworks/synthetic-native-mission.json",
                             "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                             "--output-dir", "{output}", "--json"], ("result.json",)),
        "excavator-load": ([*cli_base, "build-plan", "--earthworks", "--haulers", "3",
                            "--loose-density-kg-m3", "2090", "--arm-cycle", "examples/earthworks/synthetic-arm-cycle.json",
                            "--arm-load-case", "examples/earthworks/synthetic-arm-load.json",
                            "--mission-case", "examples/earthworks/synthetic-native-mission.json",
                            "--concrete-flow", "examples/concrete/synthetic-bunker.json",
                            "--output-dir", "{output}", "--json"], ("result.json",)),
        "bunker": (
            [*cli_base, "bunker", "--output-dir", "{output}", "--json"],
            ("result.json", "schedule.svg", "construction-energy.json", "component-manifest.json",
             "construction-resources.json"),
        ),
        "bunker-multilevel": (
            [*cli_base, "bunker", "--multilevel", "--output-dir", "{output}", "--json"],
            ("result.json", "construction-resources-multilevel.json"),
        ),
        "bunker-gate-ledger": (
            [*cli_base, "bunker", "--gate-evidence-ledger", "--output-dir", "{output}", "--json"],
            ("result.json", "schedule.svg", "construction-energy.json", "component-manifest.json",
             "construction-resources.json", "gate-evidence-ledger.json"),
        ),
        "physics": ([*cli_base, "physics", "--output-dir", "{output}", "--json"], ("result.json",)),
        "export-cad": (
            [*cli_base, "export-cad", "--output-dir", "{output}", "--json"],
            ("scene.obj", "scene.mtl", "blender_scene.py", "ctl01_bunker_physics.xml",
             "scene.scad", "scene_freecad.py", "result.json"),
        ),
        "powertrain": ([*cli_base, "powertrain", "--output-dir", "{output}", "--json"], ("result.json",)),
        "geohazard-screen": (
            [*cli_base, "site", "--mode", "screen", "--output-dir", "{output}", "--json"], ("result.json",),
        ),
        "geohazard-adapt": (
            [*cli_base, "site", "--mode", "adapt", "--output-dir", "{output}", "--json"], ("result.json",),
        ),
        "economics": ([*cli_base, "economics", "--output-dir", "{output}", "--json"], ("result.json",)),
        "operating-handoff": ([*cli_base, "operating-handoff", "--output-dir", "{output}", "--json"], ("result.json",)),
        "robot-interfaces": ([*cli_base, "robot-interfaces", "--output-dir", "{output}", "--json"], ("result.json",)),
        "operating-cycles": ([*cli_base, "operating-cycles", "--output-dir", "{output}", "--json"], ("result.json",)),
        "agriculture-support": ([*cli_base, "agriculture-support", "--output-dir", "{output}", "--json"], ("result.json",)),
        "settlement": (
            [*cli_base, "settlement", "--output-dir", "{output}", "--json"], ("result.json", "contribution.json"),
        ),
        "fab-schedule": ([*cli_base, "fab-schedule", "--output-dir", "{output}", "--json"], ("result.json",)),
        "settlement-multisite": (
            [*cli_base, "settlement-multisite", "--output-dir", "{output}", "--json"],
            ("result.json", "fab-schedule.json", "contribution.json"),
        ),
        "implement-matrix": ([*cli_base, "implement-matrix", "--output-dir", "{output}", "--json"], ("result.json",)),
        "emit-settlement-003": (
            [*cli_base, "emit-settlement-003", "--output-dir", "{output}", "--json"],
            ("result.json", "implement-matrix.json"),
        ),
        "cap-inc-fab-plan": ([*cli_base, "cap-inc-fab-plan", "--output-dir", "{output}", "--json"], ("result.json",)),
        "emit-settlement-004": (
            [*cli_base, "emit-settlement-004", "--output-dir", "{output}", "--json"],
            ("result.json", "cap-inc-fab-plan.json"),
        ),
        "emit-settlement-005": ([*cli_base, "emit-settlement-005", "--output-dir", "{output}", "--json"], ("result.json",)),
        "cap-inc-fab-plan-v2": ([*cli_base, "cap-inc-fab-plan-v2", "--output-dir", "{output}", "--json"], ("result.json",)),
        "emit-settlement-006": ([*cli_base, "emit-settlement-006", "--output-dir", "{output}", "--json"], ("result.json",)),
        "workshop-gantt-v1": ([*cli_base, "workshop-gantt-v1", "--output-dir", "{output}", "--json"], ("result.json",)),
        "emit-settlement-007": ([*cli_base, "emit-settlement-007", "--output-dir", "{output}", "--json"], ("result.json",)),
        "workshop-campaign-bom-v1": (
            [*cli_base, "workshop-campaign-bom-v1", "--output-dir", "{output}", "--json"], ("result.json",),
        ),
        "catalog": ([*cli_base, "catalog", "--output-dir", "{output}", "--json"], ("result.json",)),
        "catalog-kit": (
            [*cli_base, "catalog", "--kit", "OCE-MPG-01:APP-MPG-COMPACT-2L3B", "OCE-CTL-01", "OCE-ROVER-01*2", "--output-dir", "{output}", "--json"],
            ("result.json",),
        ),
        "mpg-analyze": ([*cli_base, "mpg-analyze", "--output-dir", "{output}", "--json"], ("result.json",)),
        "mpg-sim-dining-rush": (
            [*cli_base, "mpg-sim", "--scenario", "dining-rush", "--output-dir", "{output}", "--json"],
            ("result.json", "timeline.svg", "mpg01_puzzle_physics.xml"),
        ),
        "mpg-sim-tower-4l2b": (
            [*cli_base, "mpg-sim", "--scenario", "tower-4l2b", "--output-dir", "{output}", "--json"],
            ("result.json", "timeline.svg", "mpg01_puzzle_physics.xml"),
        ),
        "mpg-detail": (
            [*cli_base, "mpg-detail", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-01-drop-latch-pawl-detail.svg",
                "DWG-MPG-02-hydraulic-manifold-schematic.svg",
                "DWG-MPG-03-column-baseplate-and-4l2b-tower.svg",
            ),
        ),
        "mpg-bench": (
            [*cli_base, "mpg-bench", "--output-dir", "{output}", "--require-pass", "--json"],
            (
                "result.json",
                "DWG-MPG-04-proof-bench-and-chain-gauge.svg",
                "report.html",
            ),
        ),
        "mpg-electrical": (
            [*cli_base, "mpg-electrical", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg",
            ),
        ),
        "mpg-frame": (
            [*cli_base, "mpg-frame", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg",
            ),
        ),
        "mpg-lift-sync": (
            [*cli_base, "mpg-lift-sync", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg",
            ),
        ),
        "mpg-safety-case": (
            [*cli_base, "mpg-safety-case", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-08-fault-tree-and-safety-traceability.svg",
            ),
        ),
        "mpg-foundation": (
            [*cli_base, "mpg-foundation", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg",
            ),
        ),
        "mpg-erection-climate": (
            [*cli_base, "mpg-erection-climate", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-10-erection-tolerance-climate-and-service-props.svg",
            ),
        ),
        "mpg-dynamics-fatigue": (
            [*cli_base, "mpg-dynamics-fatigue", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg",
            ),
        ),
        "mpg-hydraulics-acoustics": (
            [*cli_base, "mpg-hydraulics-acoustics", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg",
            ),
        ),
        "mpg-space-frame": (
            [*cli_base, "mpg-space-frame", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg",
            ),
        ),
        "mpg-dispatch-queue": (
            [*cli_base, "mpg-dispatch-queue", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg",
            ),
        ),
        "mpg-fire-corrosion-carbon": (
            [*cli_base, "mpg-fire-corrosion-carbon", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg",
            ),
        ),
        "mpg-vehicle-ergonomics": (
            [*cli_base, "mpg-vehicle-ergonomics", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg",
            ),
        ),
        "mpg-power-blackout-ev": (
            [*cli_base, "mpg-power-blackout-ev", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg",
            ),
        ),
        "mpg-interlock-v2": (
            [*cli_base, "mpg-interlock-v2", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg",
            ),
        ),
        "mpg-interlock-reliability": (
            [*cli_base, "mpg-interlock-reliability", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg",
            ),
        ),
        "analysis-mpg001": ([*cli_base, "analyze", "--case", "mpg001", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-brk001": ([*cli_base, "analyze", "--case", "brk001", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-str001": ([*cli_base, "analyze", "--case", "str001", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-hyd002": ([*cli_base, "analyze", "--case", "hyd002", "--output-dir", "{output}", "--json"], ("result.json",)),
        "analysis-thm001": ([*cli_base, "analyze", "--case", "thm001", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-hardware": ([*cli_base, "acms-hardware", "--machine", "all", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-all": ([*cli_base, "acms-v2", "--all", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-compile-v2": ([*cli_base, "acms-v2", "--compile", "V2", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-compile-v3": ([*cli_base, "acms-v2", "--compile", "V3", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig0": ([*cli_base, "acms-v2", "--rig0", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig1": ([*cli_base, "acms-v2", "--rig1", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig2": ([*cli_base, "acms-v2", "--rig2", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig3": ([*cli_base, "acms-v2", "--rig3", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig4": ([*cli_base, "acms-v2", "--rig4", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-rig5": ([*cli_base, "acms-v2", "--rig5", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-cells": ([*cli_base, "acms-v2", "--cells", "--output-dir", "{output}", "--json"], ("result.json",)),
        "acms-v2-fleet": ([*cli_base, "acms-v2", "--fleet", "--output-dir", "{output}", "--json"], ("result.json",)),
        "bunker-mining": (
            [*cli_base, "bunker-mining", "--output-dir", "{output}", "--json"],
            (
                "result.json",
                "DWG-BM-01-bunker-multiscale-plans.svg",
                "DWG-BM-02-bunker-sections-and-shoring.svg",
                "DWG-BM-03-earthmoving-fleet-orthographics.svg",
                "DWG-BM-04-surface-quarry-and-processing-flow.svg",
                "DWG-BM-05-underground-mining-and-adit-blueprint.svg",
                "DWG-BM-06-spoil-nrv-and-tco-curves.svg",
            ),
        ),
        "showroom-export": (
            [*cli_base, "showroom-export", "--output-dir", "{output}", "--json"],
            ("showroom.obj", "showroom.mtl", "showroom.stl", "showroom.gltf", "kirimoto_cam_manifest.json",
             "showroom.scad", "showroom_blender.py", "showroom_freecad.py", "showroom_godot.tscn",
             "project.godot", "showroom_camera.gd", "cam_scale_mockup_mm.stl", "cam_uhmwpe_guide_rail_mm.stl",
             "cam_plate_flat_patterns.svg", "cam_plate_flat_patterns.dxf", "result.json"),
        ),
    }
    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        validate_future = executor.submit(run_json_twice, [*cli_base, "validate", "--json"], "validate")
        maint_future = executor.submit(run_json_twice, [*cli_base, "maintenance", "--json"], "maintenance")
        maint_mpg01_future = executor.submit(
            run_json_twice, [*cli_base, "maintenance", "--platform", "mpg01", "--json"], "maintenance-mpg01"
        )
        bom_future = executor.submit(run_json_twice, [*cli_base, "bom", "--json"], "bom")
        explorer_future = executor.submit(run_json_twice, [*cli_base, "build-explorer", "--check", "--json"], "build-explorer")
        portfolio_future = executor.submit(
            run_json_twice, [*cli_base, "portfolio-summary", "--check", "--json"], "portfolio-summary"
        )
        acms_check_future = executor.submit(run_json_twice, [*cli_base, "acms-check", "--json"], "acms-check")
        acms_eng_future = executor.submit(run_json_twice, [*cli_base, "acms-engineering", "--check", "--json"], "acms-engineering")
        acms_work_future = executor.submit(run_json_twice, [*cli_base, "acms-workcell", "--check", "--json"], "acms-workcell")
        acms_supply_future = executor.submit(run_json_twice, [*cli_base, "acms-supply", "--check", "--json"], "acms-supply")
        acms_v2_studio_future = executor.submit(run_json_twice, [*cli_base, "acms-v2", "--check", "--json"], "acms-v2-studio")
        bunker_mining_studio_future = executor.submit(
            run_json_twice, [*cli_base, "bunker-mining", "--check", "--json"], "bunker-mining-studio"
        )
        dual_futures = {
            label: executor.submit(run_twice_and_compare, command, artifacts, label)
            for label, (command, artifacts) in dual_artifact_specs.items()
        }
        validation = validate_future.result()
        maint_future.result()
        maint_mpg01_stdout = maint_mpg01_future.result()
        bom_future.result()
        explorer_json_stdout = explorer_future.result()
        portfolio_json_stdout = portfolio_future.result()
        acms_check_stdout = acms_check_future.result()
        acms_eng_stdout = acms_eng_future.result()
        acms_work_stdout = acms_work_future.result()
        acms_supply_stdout = acms_supply_future.result()
        acms_v2_studio_stdout = acms_v2_studio_future.result()
        bunker_mining_studio_stdout = bunker_mining_studio_future.result()
        dual_results = {label: future.result() for label, future in dual_futures.items()}
    validation_doc = json.loads(validation)
    print(json.dumps(validation_doc, indent=2, sort_keys=True))
    if (validation_doc.get("explorerArtifactsChecked") != 1
            or validation_doc.get("portfolioSummaryChecked") != 1
            or validation_doc.get("acmsCorpusChecked") != 1
            or validation_doc.get("acmsStudiosChecked") != 3
            or validation_doc.get("ctl01TbdSizingChecked") != 4
            or validation_doc.get("mpgSimChecked") != 2
            or validation_doc.get("mpgDetailChecked") != 1
            or validation_doc.get("mpgBenchChecked") != 1
            or validation_doc.get("mpgElectricalChecked") != 1
            or validation_doc.get("mpgFrameChecked") != 1
            or validation_doc.get("mpgLiftSyncChecked") != 1
            or validation_doc.get("mpgSafetyCaseChecked") != 1
            or validation_doc.get("mpgFoundationChecked") != 1
            or validation_doc.get("mpgErectionClimateChecked") != 1
            or validation_doc.get("mpgDynamicsFatigueChecked") != 1
            or validation_doc.get("mpgHydraulicsAcousticsChecked") != 1
            or validation_doc.get("mpgSpaceFrameChecked") != 1
            or validation_doc.get("mpgDispatchQueueChecked") != 1
            or validation_doc.get("mpgFireCorrosionCarbonChecked") != 1
            or validation_doc.get("mpgVehicleErgonomicsChecked") != 1
            or validation_doc.get("mpgPowerBlackoutEvChecked") != 1
            or validation_doc.get("mpgInterlockV2Checked") != 1
            or validation_doc.get("mpgInterlockReliabilityChecked") != 1
            or validation_doc.get("mpgManufacturingGatesChecked") != 20
            or validation_doc.get("mpgMaintenanceServiceIdsChecked") != 14
            or validation_doc.get("acmsHardwareAnalysesChecked") != 5
            or validation_doc.get("acmsHardwarePackagesChecked") != 5
            or validation_doc.get("acmsV2HardwarePackagesChecked") != 6
            or validation_doc.get("acmsV2RigPackagesChecked") != 8
            or validation_doc.get("acmsV2SuiteChecked") != 1
            or validation_doc.get("acmsV2StudioChecked") != 1
            or validation_doc.get("bunkerMiningSuiteChecked") != 1
            or validation_doc.get("bunkerMiningStudioChecked") != 1):
        raise RuntimeError("repository validation did not verify offline explorer, portfolio summary, ACMS corpus/studios, CTL-01 TBD sizing, Tier A ACMS hardware packages, or ACMS-V2 suite/packages/studio")
    acms_check_doc = json.loads(acms_check_stdout)
    if not acms_check_doc.get("ok") or acms_check_doc.get("gates_signed") != 0:
        raise RuntimeError(f"acms-check failed or unexpected signed gate count: {acms_check_doc}")
    acms_eng_doc = json.loads(acms_eng_stdout)
    if (acms_eng_doc.get("verdict") != "DOES NOT SERVE"
            or acms_eng_doc.get("gates_signed") != 0
            or not acms_eng_doc.get("pillar_1", {}).get("corpus_pin_verification", {}).get("all_matched")
            or acms_eng_doc.get("pillar_1", {}).get("corpus_pin_verification", {}).get("missing_clauses") != []
            or not acms_eng_doc.get("adr0002_alignment", {}).get("all_clauses_aligned")
            or not acms_eng_doc.get("pillar_2", {}).get("sf1_contract", {}).get("sf1_parity_verified")
            or not acms_eng_doc.get("pillar_2", {}).get("t4_fault_injection_suite", {}).get("all_fail_closed")
            or not acms_eng_doc.get("pillar_3", {}).get("all_scenarios_passed")
            or not acms_eng_doc.get("mpg01_summary", {}).get("available")
            or acms_eng_doc.get("mpg01_summary", {}).get("missing_files") != []
            or not acms_eng_doc.get("catalog_summary", {}).get("available")
            or len(acms_eng_doc.get("ctl01_tbd_sizing", [])) != 4
            or len(acms_eng_doc.get("tier_a_hardware_packages", [])) != 5):
        raise RuntimeError("acms-engineering --check --json failed invariant checks")
    acms_work_doc = json.loads(acms_work_stdout)
    if (acms_work_doc.get("status") != "DOES NOT SERVE"
            or acms_work_doc.get("gates_signed") != 0
            or acms_work_doc.get("gates_unsigned") != acms_work_doc.get("gate_count")
            or len(acms_work_doc.get("room", {})) != 5
            or len(acms_work_doc.get("workcell", {})) != 9):
        raise RuntimeError("acms-workcell --check --json failed invariant checks")
    acms_supply_doc = json.loads(acms_supply_stdout)
    sup_v5 = acms_supply_doc.get("visual_5_bootstrap_graph", {})
    if (acms_supply_doc.get("verdict") != "DOES NOT SERVE"
            or acms_supply_doc.get("gates_signed") != 0
            or acms_supply_doc.get("gates_unsigned") != acms_supply_doc.get("gates_total")
            or sup_v5.get("covered_tool_count") != sup_v5.get("tooling_count")
            or sup_v5.get("covered_part_count") != sup_v5.get("shared_part_count")
            or sup_v5.get("unknown_tool_ids") != []
            or sup_v5.get("unknown_part_ids") != []
            or len(sup_v5.get("tier_a_hardware_packages", [])) != 5
            or not sup_v5.get("safety_py_present")
            or not sup_v5.get("command_gate_hpp_present")):
        raise RuntimeError("acms-supply --check --json failed invariant checks")
    committed_explorer_bundle = (ROOT / "docs/data/explorer-bundle.json").read_bytes()
    committed_explorer_html = (ROOT / "docs/index.html").read_bytes()
    committed_portfolio_receipt = (ROOT / "docs/data/portfolio-summary.json").read_bytes()
    if (explorer_json_stdout.encode("utf-8") != committed_explorer_bundle
            or portfolio_json_stdout.encode("utf-8") != committed_portfolio_receipt):
        raise RuntimeError("committed docs/ explorer or portfolio-summary drifted from --check --json output")
    receipt_sha = hashlib.sha256(committed_portfolio_receipt).hexdigest().encode("ascii")
    if receipt_sha in committed_explorer_bundle or receipt_sha in committed_explorer_html:
        raise RuntimeError("acyclic pin violation: portfolio-summary hash appeared inside explorer artifacts")

    html_pages = (
        ("docs/index.html", ROOT / "docs/index.html", 4),
        ("docs/acms-supply-equipment.html", ROOT / "docs/acms-supply-equipment.html", 5),
        ("docs/acms-engineering.html", ROOT / "docs/acms-engineering.html", 3),
        ("docs/acms-workcell.html", ROOT / "docs/acms-workcell.html", 0),
        ("docs/acms-v2-machines.html", ROOT / "docs/acms-v2-machines.html", 11),
        ("docs/bunker-mining-studio.html", ROOT / "docs/bunker-mining-studio.html", 6),
    )
    node_exe = shutil.which("node")
    dom_harness_js = r"""
const fs = require("fs");
const vm = require("vm");
const htmlText = fs.readFileSync(process.argv[2], "utf8");
const byId = Object.create(null);
const allElements = [];
const svgs = [];
function makeStyle() {
  return new Proxy({}, { get: () => "", set: () => true });
}
function makeCtx2d() {
  return {
    fillStyle: "", strokeStyle: "", lineWidth: 1, font: "", textAlign: "left",
    setTransform() {}, clearRect() {}, save() {}, restore() {}, translate() {}, scale() {},
    rotate() {}, fillRect() {}, strokeRect() {}, beginPath() {}, closePath() {},
    moveTo() {}, lineTo() {}, arc() {}, rect() {}, fill() {}, stroke() {}, setLineDash() {},
    fillText() {}, strokeText() {}, measureText(t) { return { width: String(t || "").length * 6 }; },
    createLinearGradient() { return { addColorStop() {} }; },
  };
}
function makeEl(tag, ns) {
  const attrs = Object.create(null);
  const listeners = Object.create(null);
  let _text = "";
  const node = {
    tagName: String(tag).toLowerCase(),
    namespaceURI: ns || "http://www.w3.org/1999/xhtml",
    children: [],
    parentNode: null,
    style: makeStyle(),
    dataset: Object.create(null),
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    clientWidth: 960,
    clientHeight: 540,
    width: 960,
    height: 540,
    value: "",
    min: "0",
    max: "100",
    step: "1",
    selectedIndex: 0,
    hidden: false,
    disabled: false,
    content: null,
    get id() { return attrs.id || ""; },
    set id(v) { attrs.id = String(v); byId[attrs.id] = node; },
    get className() { return attrs.class || ""; },
    set className(v) { attrs.class = String(v); },
    get text() { return node.textContent; },
    set text(v) { node.textContent = String(v); },
    get options() { return node.children.filter((c) => c && c.tagName === "option"); },
    get selectedOptions() {
      const opts = node.options;
      return opts[node.selectedIndex] ? [opts[node.selectedIndex]] : [];
    },
    get textContent() {
      if (node.children.length === 0) return _text;
      return _text + node.children.map((c) => (typeof c === "string" ? c : c.textContent)).join("");
    },
    set textContent(v) { _text = String(v); node.children = []; },
    get innerHTML() { return ""; },
    set innerHTML(v) { _text = String(v); node.children = []; },
    get firstChild() { return node.children[0] || null; },
    get firstElementChild() { return node.children.find((c) => typeof c === "object") || null; },
    setAttribute(k, v) {
      const sv = String(v);
      attrs[k] = sv;
      if (k === "id") byId[sv] = node;
      if (k === "value") node.value = sv;
      if (k === "min") node.min = sv;
      if (k === "max") node.max = sv;
      if (k === "step") node.step = sv;
    },
    getAttribute(k) { return k in attrs ? attrs[k] : null; },
    hasAttribute(k) { return k in attrs; },
    removeAttribute(k) { delete attrs[k]; },
    appendChild(c) {
      if (typeof c === "string") {
        node.children.push({ textContent: c, children: [] });
        return c;
      }
      if (c && c.tagName) c.parentNode = node;
      node.children.push(c);
      if (node.tagName === "select" && c && c.tagName === "option") {
        const idx = node.options.length - 1;
        if (idx === 0 && node.value === "") {
          node.selectedIndex = 0;
          node.value = c.value || c.textContent;
        }
        if (c.hasAttribute && c.hasAttribute("selected")) {
          node.selectedIndex = idx;
          node.value = c.value || c.textContent;
        }
      }
      return c;
    },
    append(...items) { for (const it of items) node.appendChild(it); },
    removeChild(c) {
      const i = node.children.indexOf(c);
      if (i >= 0) node.children.splice(i, 1);
    },
    replaceChildren(...items) { node.children = []; node.append(...items); },
    add(opt) { node.appendChild(opt); },
    addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
    dispatchEvent(t, ev) { for (const fn of listeners[t] || []) fn(ev || { target: node, preventDefault() {} }); },
    querySelectorAll(sel) {
      const out = [];
      for (const e of allElements) {
        if (sel === '[role="tab"]' && e.getAttribute("role") === "tab") out.push(e);
        else if (sel === "[data-replay-control]" && e.hasAttribute("data-replay-control")) out.push(e);
        else if (sel.startsWith("[data-") && e.hasAttribute(sel.slice(1, -1))) out.push(e);
        else if (sel.startsWith("button[data-")) {
          const m = sel.match(/^button\[([^=\]]+)(?:="([^"]*)")?\]$/);
          if (m && e.tagName === "button" && e.hasAttribute(m[1]) && (!m[2] || e.getAttribute(m[1]) === m[2])) out.push(e);
        } else if (sel.startsWith(".")) {
          const cls = sel.slice(1);
          if (String(e.className || "").split(/\s+/).includes(cls)) out.push(e);
        } else if (sel.includes("input")) {
          if (e.tagName === "input") out.push(e);
        }
      }
      return out;
    },
    querySelector(sel) { return node.querySelectorAll(sel)[0] || null; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 960, height: 540 }; },
    getContext() { return makeCtx2d(); },
    focus() {},
    scrollIntoView() {},
  };
  allElements.push(node);
  if (node.tagName === "svg" && ns === "http://www.w3.org/2000/svg") svgs.push(node);
  return node;
}
// Pre-populate elements from HTML tags with id= or role="tab" or data-* attributes
const htmlNoTemplate = htmlText.replace(/<template\b[^>]*>[\s\S]*?<\/template>/gi, "");
const tagRe = /(<\/select>|<\/ol>|<(div|span|p|a|button|select|option|input|output|label|section|table|tbody|thead|svg|canvas|template|script|h1|h2|h3|ol|ul|li|dl|dd|dt)\b([^>]*)>)/gi;
let m;
let currentSelect = null;
let currentOl = null;
while ((m = tagRe.exec(htmlNoTemplate)) !== null) {
  const lowFull = m[1].toLowerCase();
  if (lowFull === "</select>") {
    currentSelect = null;
    continue;
  }
  if (lowFull === "</ol>") {
    currentOl = null;
    continue;
  }
  const tag = m[2].toLowerCase();
  const attrStr = m[3];
  if (tag === "script") continue;
  const elNode = makeEl(tag, tag === "svg" ? "http://www.w3.org/2000/svg" : "http://www.w3.org/1999/xhtml");
  const attrRe = /([a-zA-Z0-9_-]+)(?:="([^"]*)")?/g;
  let am;
  while ((am = attrRe.exec(attrStr)) !== null) {
    elNode.setAttribute(am[1], am[2] !== undefined ? am[2] : "");
  }
  if (tag === "select") {
    currentSelect = elNode;
  } else if (tag === "ol") {
    currentOl = elNode;
  } else if (tag === "li" && currentOl) {
    currentOl.appendChild(elNode);
  } else if (tag === "option" && currentSelect) {
    const rest = htmlNoTemplate.slice(tagRe.lastIndex);
    const closeIdx = rest.search(/<\/option>/i);
    if (closeIdx >= 0) {
      elNode.textContent = rest.slice(0, closeIdx).replace(/\s+/g, " ").trim();
    }
    currentSelect.appendChild(elNode);
  }
}
const tmplEl = makeEl("template", "http://www.w3.org/1999/xhtml");
tmplEl.setAttribute("id", "oce-svg-ns");
tmplEl.content = { firstElementChild: { namespaceURI: "http://www.w3.org/2000/svg" } };
const scriptRe = /<script(?:\s+([^>]*))?>([\s\S]*?)<\/script>/gi;
let sm;
let execJs = "";
while ((sm = scriptRe.exec(htmlText)) !== null) {
  const attrs = sm[1] || "";
  const body = sm[2];
  if (/type="application\/json"/i.test(attrs)) {
    const idm = attrs.match(/id="([^"]+)"/i);
    if (idm) {
      const sNode = makeEl("script");
      sNode.setAttribute("id", idm[1]);
      sNode.textContent = body;
      JSON.parse(body);
    }
  } else {
    execJs = body;
  }
}
function FakeOption(text, value) {
  const o = makeEl("option");
  o.textContent = text;
  o.value = value !== undefined ? value : text;
  return o;
}
const win = {
  matchMedia: () => ({ matches: false }),
  addEventListener() {},
  setInterval() { return 1; },
  clearInterval() {},
  requestAnimationFrame() { return 1; },
  cancelAnimationFrame() {},
  devicePixelRatio: 1,
};
const doc = {
  hidden: false,
  body: makeEl("body"),
  documentElement: makeEl("html"),
  getElementById(id) { return byId[id] || null; },
  createElement(t) { return makeEl(t, "http://www.w3.org/1999/xhtml"); },
  createElementNS(ns, t) { return makeEl(t, ns); },
  createTextNode(t) { return String(t); },
  querySelectorAll(s) { return doc.body.querySelectorAll(s); },
  querySelector(s) { return doc.body.querySelector(s); },
  addEventListener() {},
};
vm.runInNewContext(execJs, {
  document: doc,
  window: win,
  Option: FakeOption,
  ResizeObserver: class { observe() {} },
  Blob: class { constructor(p) { this.p = p; } },
  URL: { createObjectURL: () => "blob:mock", revokeObjectURL() {} },
  Float32Array, Uint8Array, Number, Math, String, Object, Array, JSON, Date, parseInt, parseFloat, btoa,
  performance: { now: () => 0 },
  requestAnimationFrame: win.requestAnimationFrame,
  cancelAnimationFrame: win.cancelAnimationFrame,
});
for (const svg of svgs) {
  const vb = svg.getAttribute("viewBox");
  if (!vb || !/^\s*-?\d+(?:\.\d+)?\s+-?\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s*$/.test(vb)) {
    throw new Error("Invalid SVG viewBox on " + (svg.id || "<svg>") + ": " + vb);
  }
  const walk = (n) => {
    if (typeof n !== "object" || !n || !n.tagName) return;
    for (const k of ["x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "width", "height"]) {
      const av = n.getAttribute ? n.getAttribute(k) : null;
      if (av === null || av === undefined) continue;
      if (n.tagName === "svg" && (k === "width" || k === "height") && /%$|^auto$/i.test(av)) continue;
      if (!Number.isFinite(Number(av))) {
        throw new Error("Non-finite SVG attr " + k + "=" + av + " on " + n.tagName);
      }
    }
    if (n.children) n.children.forEach(walk);
  };
  walk(svg);
}
for (const el of allElements) {
  const txt = String(el.textContent || "");
  if (/\b(NaN|undefined|Infinity)\b/.test(txt)) {
    const snippet = txt.replace(/\s+/g, " ").trim().slice(0, 140);
    throw new Error("Rendered DOM contains NaN/undefined/Infinity on <" + el.tagName + (el.id ? "#" + el.id : "") + ">: " + snippet);
  }
}
const sourcePathsEl = byId["source-paths"];
process.stdout.write(JSON.stringify({
  svgCount: svgs.length,
  sourcePathsCount: sourcePathsEl ? sourcePathsEl.children.length : 0,
}));
"""
    with tempfile.TemporaryDirectory(prefix="oce-html-audit-") as audit_dir:
        audit_root = Path(audit_dir)
        dom_script_path = audit_root / "dom_harness.js"
        dom_script_path.write_text(dom_harness_js, encoding="utf-8")
        for idx, (page_rel, page_path, min_svgs) in enumerate(html_pages):
            page_text = page_path.read_text(encoding="ascii")
            if not page_text.isascii():
                raise RuntimeError(f"{page_rel} is not pure ASCII")
            if 'href="../' in page_text or 'src="../' in page_text:
                raise RuntimeError(f"{page_rel} contains disallowed '../' relative URL")
            scrubbed_urls = page_text if page_rel == "docs/index.html" else page_text.replace("http://www.w3.org/2000/svg", "")
            if re.search(r"https?://|//cdn\.|<script\b[^>]*\bsrc=|<link\b[^>]*\bhref=|@import\s+url", scrubbed_urls, re.I):
                raise RuntimeError(f"{page_rel} contains prohibited external URL or resource tag")
            if re.search(r"/home/|/workspace/|/Users/|[A-Za-z]:\\Users\\|file://", page_text, re.I):
                raise RuntimeError(f"{page_rel} contains prohibited host path")
            if "@media print" not in page_text:
                raise RuntimeError(f"{page_rel} missing @media print CSS rules")
            if "<noscript>" not in page_text:
                raise RuntimeError(f"{page_rel} missing <noscript> fallback")
            csp_match = re.search(r"script-src 'sha256-([A-Za-z0-9+/=]+)'", page_text)
            if not csp_match:
                raise RuntimeError(f"{page_rel} missing script-src sha256 CSP policy")
            scripts = re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", page_text, re.S)
            if not scripts:
                raise RuntimeError(f"{page_rel} missing <script> block")
            exec_js = scripts[-1]
            expected_sha = base64.b64encode(hashlib.sha256(exec_js.encode("ascii")).digest()).decode("ascii")
            if expected_sha != csp_match.group(1):
                raise RuntimeError(f"{page_rel} script CSP SHA-256 mismatch: {expected_sha} != {csp_match.group(1)}")
            if node_exe is not None:
                js_path = audit_root / f"page_{idx}.js"
                js_path.write_text(exec_js, encoding="ascii")
                require(run([node_exe, "--check", str(js_path)], capture=True), f"{page_rel} inline JS node --check")
                dom_out = require(run([node_exe, str(dom_script_path), str(page_path)], capture=True), f"{page_rel} DOM/SVG audit")
                dom_res = json.loads(dom_out)
                if dom_res.get("svgCount", -1) < min_svgs:
                    raise RuntimeError(
                        f"{page_rel} DOM/SVG audit returned svgCount={dom_res.get('svgCount')}, expected >= {min_svgs}"
                    )
                if page_rel == "docs/acms-workcell.html" and dom_res.get("sourcePathsCount", 0) <= 0:
                    raise RuntimeError("docs/acms-workcell.html DOM audit found empty #source-paths")
    if node_exe is not None:
        _log(
            "Verified all 5 HTML pages (pure ASCII, zero ../, zero external URLs/host paths, "
            "@media print, <noscript>, SHA-256 CSP, node --check & DOM/SVG audit)"
        )
    else:
        _log(
            "Verified all 5 HTML pages statically (pure ASCII, zero ../, zero external URLs/host paths, "
            "@media print, <noscript>, SHA-256 CSP); NOTE: node not found on PATH so JS syntax & DOM/SVG audits did not run"
        )
    demo_payloads = dual_results["demo"]
    demo_report = json.loads(demo_payloads[0])
    if demo_report["status"] != "succeeded":
        raise RuntimeError(f"demo did not succeed: {demo_report['finalReasons']}")
    print(f"Demo: {demo_report['status']}; {demo_report['metrics']['duration_s']:.1f} s; "
          f"goal error {demo_report['metrics']['finalGoalError_m']:.3f} m")
    print("Deterministic demo JSON and SVG: byte-identical")
    analysis_payloads = dual_results["analysis"]
    analysis_report = json.loads(analysis_payloads[0])
    if (analysis_report["analysisId"] != "AN-LC-001A" or analysis_report["acceptanceStatus"] != "NOT_ASSESSED"
            or analysis_report["reviewStatus"] != "UNREVIEWED" or analysis_report["physicalValidationPerformed"]):
        raise RuntimeError("analysis has an invalid identity/status")
    print("Deterministic AN-LC-001A result JSON: byte-identical; UNREVIEWED; acceptance NOT_ASSESSED")
    for label, expected_id in (
        ("analysis-lc002", "AN-LC-002A"),
        ("analysis-lc003", "AN-LC-003A"),
        ("analysis-hydraulic", "AN-HYD-001A"),
        ("analysis-electrical-thermal", "AN-ELC-001A"),
    ):
        ext_bytes = dual_results[label][0]
        ext_text = ext_bytes.decode("utf-8")
        ext_report = json.loads(ext_text)
        if (ext_report["analysisId"] != expected_id
                or ext_report["acceptanceStatus"] != "NOT_ASSESSED"
                or ext_report["reviewStatus"] != "UNREVIEWED"
                or ext_report["physicalValidationPerformed"]
                or not ext_text.isascii()):
            raise RuntimeError(f"{label} has an invalid identity/status or non-ASCII payload")
    print("Deterministic AN-LC-002A/003A/HYD-001A/ELC-001A result JSON: byte-identical; pure ASCII; UNREVIEWED; NOT_ASSESSED")
    bunker_payloads = dual_results["bunker"]
    bunker_report = json.loads(bunker_payloads[0])
    if (bunker_report["projectId"] != "BUNKER-01" or bunker_report["constructionAuthorized"]
            or bunker_report["physicalValidationPerformed"]
            or bunker_report["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
            or len(bunker_report["unresolvedGateIds"]) != 15):
        raise RuntimeError("bunker has an invalid identity/status")
    energy_report = json.loads(bunker_payloads[2])
    unknown_packages = [row for row in energy_report["workPackages"] if row["estimateStatus"] == "UNKNOWN"]
    unknown_fleet = [row for row in energy_report["fleet"] if row["estimateStatus"] == "UNKNOWN"]
    if (energy_report != bunker_report["constructionEnergy"]
            or energy_report["modeledOnlySubtotal_kWh"] != 246
            or len(energy_report["assumptions"]) != 8 or len(unknown_packages) != 14
            or len(unknown_fleet) != 1 or unknown_fleet[0]["fleetId"] != "BF-006"
            or any(row["electricEnergy_kWh"] is not None for row in unknown_packages + unknown_fleet)
            or energy_report["habitatDailyOperatingDemandIncluded"]):
        raise RuntimeError("bunker has invalid construction-energy coverage or scope")
    manifest_bytes = bunker_payloads[3]
    manifest = json.loads(manifest_bytes)
    unknown_ids = sorted(row["packageId"] for row in unknown_packages) + [
        row["fleetId"] for row in unknown_fleet
    ]
    if (manifest["constructionAuthorized"] or manifest["physicalValidationPerformed"]
            or manifest["habitatDailyOperatingDemandIncluded"]
            or manifest["unknownEnergyIds"] != sorted(unknown_ids)):
        raise RuntimeError("bunker has invalid component manifest coverage or scope")
    resources = json.loads(bunker_payloads[4])
    if (resources["constructionAuthorized"] or resources["physicalValidationPerformed"]
            or resources["habitatDailyOperatingDemandIncluded"]
            or resources["status"] != "SYNTHETIC_UNREVIEWED"
            or resources["resourceScope"] != "ONE_TIME_CONSTRUCTION_ONLY"
            or resources["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
            or resources["unresolvedGateIds"] != bunker_report["unresolvedGateIds"]
            or resources["quantities"] != bunker_report["quantities"]
            or resources["constructionEnergy"] != energy_report
            or resources["constructionEnergy"] != bunker_report["constructionEnergy"]
            or resources["planRevision"] != energy_report["sources"][0]["revision"]):
        raise RuntimeError("bunker has invalid construction-resource reconciliation or scope")
    bunker_outputs = [bunker_payloads]
    print("Deterministic BUNKER-01 result, schedule, energy, manifest and resource outputs: byte-identical; "
          "246 kWh modeled subtotal; 14 package and one fleet unknowns; construction BLOCKED")
    multilevel_payloads = dual_results["bunker-multilevel"]
    multilevel_report = json.loads(multilevel_payloads[0])
    if (multilevel_report["constructionAuthorized"] or multilevel_report["physicalValidationPerformed"]
            or multilevel_report["readinessStatus"] != "BLOCKED_UNRESOLVED_HUMAN_GATES"
            or len(multilevel_report["unresolvedGateIds"]) != 15):
        raise RuntimeError("bunker multilevel has an invalid identity/status")
    multilevel = json.loads(multilevel_payloads[1])
    if (multilevel["exportId"] != "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL"
            or multilevel["levelCount"] != 3
            or len(multilevel["quantities"]["multilevel"]["levels"]) != 3
            or multilevel["quantities"]["multilevel"]["liftShaft"]["servedLevelCount"] != 3
            or multilevel["quantities"]["multilevel"]["egressStair"]["flightCount"] != 3
            or multilevel["verticalTransportEnergy"]["estimateStatus"] != "MODELED_SYNTHETIC"
            or multilevel["verticalTransportEnergy"]["modeledOnlyTotal_kWh"] != 12
            or multilevel["constructionEnergy"]["unknownWorkPackageCount"] != 14
            or multilevel["constructionEnergy"]["unknownFleetIds"] != ["BF-006"]
            or multilevel["constructionAuthorized"] or multilevel["physicalValidationPerformed"]
            or multilevel["habitable"] or not multilevel["nonHabitable"]
            or not multilevel["constructionBlocked"]):
        raise RuntimeError("bunker multilevel has invalid multilevel coverage or scope")
    print("Deterministic BUNKER-01 multilevel resource output: byte-identical; 3 levels; "
          "12 kWh separate vertical-transport allowance; construction BLOCKED")
    gate_ledger_payloads = dual_results["bunker-gate-ledger"]
    if gate_ledger_payloads[:5] != bunker_outputs[0]:
        raise RuntimeError("bunker --gate-evidence-ledger altered the default five artifacts")
    gate_ledger = json.loads(gate_ledger_payloads[5])
    expected_gate_ids = [f"BG-{number:03d}" for number in range(1, 16)]
    if (gate_ledger["schema"] != "open-construction-equipment/bunker-gate-evidence-ledger/1"
            or gate_ledger["construction_authorized"] or gate_ledger["physical_validation_performed"]
            or gate_ledger["acceptance_performed"] or gate_ledger["human_gates_total"] != 15
            or gate_ledger["human_gates_resolved"] != 0
            or not gate_ledger["all_human_gates_unresolved"]
            or gate_ledger["unresolved_human_gate_ids"] != expected_gate_ids
            or [row["gate_id"] for row in gate_ledger["gates"]] != expected_gate_ids
            or any(row["status"] != "UNRESOLVED" or row["acceptance_performed"]
                   or row["construction_authorized"] for row in gate_ledger["gates"])):
        raise RuntimeError("bunker gate-evidence ledger has invalid rows or a claimed resolution")
    print("Deterministic BUNKER-01 gate-evidence ledger: byte-identical; 15 unresolved BG gates; "
          "acceptance_performed=false; default five artifacts byte-identical")
    physics_payloads = dual_results["physics"]
    physics = json.loads(physics_payloads[0])
    if (physics["status"] != "SIMULATED_UNREVIEWED" or physics["physicalValidationPerformed"]
            or physics["constructionAuthorized"] or physics["operationalRelease"]
            or not physics["unresolvedHumanGateIds"]):
        raise RuntimeError("physics result has invalid simulated/unresolved status")
    cad_names = (
        "scene.obj", "scene.mtl", "blender_scene.py", "ctl01_bunker_physics.xml",
        "scene.scad", "scene_freecad.py", "result.json",
    )
    cad_payloads = dual_results["export-cad"]
    cad_manifest = json.loads(cad_payloads[-1])
    if (cad_manifest["status"] != "SIMULATED_UNREVIEWED" or cad_manifest["physicalValidationPerformed"]
            or cad_manifest["fabricationRelease"] or cad_manifest["externalToolExecutionPerformed"]):
        raise RuntimeError("CAD manifest has invalid simulated/unreleased status")
    cad_dir = ROOT / "builds/check/export-cad-a"
    for index, artifact in enumerate(cad_manifest["artifacts"]):
        payload = cad_payloads[index]
        if (artifact["filename"] != cad_names[index] or artifact["sizeBytes"] != len(payload)
                or artifact["sha256"] != hashlib.sha256(payload).hexdigest()):
            raise RuntimeError(f"CAD manifest hash/size mismatch: {artifact['filename']}")
    from open_construction_equipment.cad_blender import external_tool_report, load_cad_scene
    validate_generated_cad_sources(load_cad_scene(ROOT / "examples/cad/synthetic-scene.json"), cad_dir)
    powertrain_payloads = dual_results["powertrain"]
    powertrain = json.loads(powertrain_payloads[0])
    if (powertrain["status"] != "SIMULATED_UNREVIEWED" or powertrain["physicalValidationPerformed"]
            or powertrain["operationalRelease"] or not powertrain["unresolvedHumanGateIds"]):
        raise RuntimeError("powertrain result has invalid simulated/unresolved status")
    for task in powertrain["taskResults"]:
        path_name = task["path"]
        req, served, unserved = (
            task["requiredElectricalEnergy_kWh"],
            task["servedEnergy_kWh"],
            task["unservedEnergy_kWh"],
        )
        energy_tol = max(1e-9, 1e-12 * max(req, served, unserved))
        if any(value < 0 for value in (req, served, unserved)) or abs(served + unserved - req) > energy_tol:
            raise RuntimeError(f"powertrain energy closure failed: {task['taskId']} {path_name}")
        source_flows = (
            task["solarDirect_kWh"], task["batteryDischarge_kWh"],
            task["hydrogenElectricalOutput_kWh"], task["generatorOutput_kWh"],
        )
        source_tol = max(1e-9, 1e-12 * max(served, sum(source_flows)))
        if any(flow < 0 for flow in source_flows) or abs(sum(source_flows) - served) > source_tol:
            raise RuntimeError(f"powertrain source balance failed: {task['taskId']} {path_name}")
        stock = task["batteryStorage"]
        if path_name in {"BATTERY_LFP", "SOLAR_H2_PEMFC", "SOLAR_H2_ICE"}:
            if not isinstance(stock, dict):
                raise RuntimeError(f"powertrain missing batteryStorage: {task['taskId']} {path_name}")
            stock_values = (
                stock["opening_kWh"], stock["chargingInput_kWh"],
                stock["conversionLoss_kWh"], stock["closing_kWh"],
            )
            scale = max(stock["opening_kWh"], stock["closing_kWh"], stock["chargingInput_kWh"], task["batteryDischarge_kWh"])
            residual = (stock["opening_kWh"] + stock["chargingInput_kWh"] - task["batteryDischarge_kWh"]
                        - stock["conversionLoss_kWh"] - stock["closing_kWh"])
            if any(value < 0 for value in stock_values) or abs(residual) > max(1e-9, 1e-12 * scale):
                raise RuntimeError(f"powertrain battery storage closure failed: {task['taskId']} {path_name}")
        elif stock is not None:
            raise RuntimeError(f"powertrain unexpected batteryStorage: {task['taskId']} {path_name}")
        h2_stock = task["hydrogenStorage"]
        if path_name in {"SOLAR_H2_PEMFC", "SOLAR_H2_ICE"}:
            if not isinstance(h2_stock, dict):
                raise RuntimeError(f"powertrain missing hydrogenStorage: {task['taskId']} {path_name}")
            h2_values = (
                h2_stock["opening_kg"], h2_stock["produced_kg"],
                h2_stock["consumed_kg"], h2_stock["closing_kg"],
            )
            h2_scale = max(*h2_values, task["hydrogenProduced_kg"], task["hydrogenConsumed_kg"])
            h2_tol = max(1e-9, 1e-12 * h2_scale)
            h2_residual = h2_stock["opening_kg"] + h2_stock["produced_kg"] - h2_stock["consumed_kg"] - h2_stock["closing_kg"]
            if (any(value < 0 for value in h2_values)
                    or abs(h2_stock["produced_kg"] - task["hydrogenProduced_kg"]) > h2_tol
                    or abs(h2_stock["consumed_kg"] - task["hydrogenConsumed_kg"]) > h2_tol
                    or abs(h2_residual) > h2_tol):
                raise RuntimeError(f"powertrain hydrogen storage closure failed: {task['taskId']} {path_name}")
        elif h2_stock is not None:
            raise RuntimeError(f"powertrain unexpected hydrogenStorage: {task['taskId']} {path_name}")
        collected = task["solarCollected_kWh"]
        solar_uses = (
            task["solarDirect_kWh"],
            stock["chargingInput_kWh"] if stock is not None else 0.0,
            task["hydrogenSolarInput_kWh"],
            task["solarCurtailed_kWh"],
        )
        solar_tol = max(1e-9, 1e-12 * collected)
        if collected < 0 or any(flow < 0 for flow in solar_uses) or abs(sum(solar_uses) - collected) > solar_tol:
            raise RuntimeError(f"powertrain solar allocation closure failed: {task['taskId']} {path_name}")
    for mode in ("screen", "adapt"):
        payloads = dual_results[f"geohazard-{mode}"]
        report_text = payloads[0].decode("utf-8")
        report = json.loads(report_text)
        if (report["mode"] != mode or report["locationDataRetained"] or report["physicalValidationPerformed"]
                or "verticesLocal" in report_text or any(gate["status"] != "UNRESOLVED" for gate in report["humanGates"])):
            raise RuntimeError(f"site {mode} privacy/unresolved-gate invariant failed")
        if mode == "screen" and report["purchaseRecommendationMade"]:
            raise RuntimeError("site screen made a purchase recommendation")
        if mode == "adapt" and (report["constructionAuthorized"] or report["siteEngineeringComplete"]):
            raise RuntimeError("site adapt made an authorization/completion claim")
    economics_payloads = dual_results["economics"]
    economics = json.loads(economics_payloads[0])
    if (economics["status"] != "SIMULATED_UNREVIEWED" or economics["quotesObtained"]
            or economics["procurementAuthorized"] or economics["physicalValidationPerformed"]):
        raise RuntimeError("economics result has invalid unquoted/unauthorized status")
    for cost in economics["pathwayCosts"]:
        line_total = sum(line["fixedCost"] + line["variableCostPer_h"] * cost["operatingHours"] for line in cost["lines"])
        if abs(line_total - cost["totalCost"]) > 1e-6:
            raise RuntimeError(f"economics line-item closure failed: {cost['pathway']} {cost['operatingHours']}")
    operating_payloads = dual_results["operating-handoff"]
    operating = json.loads(operating_payloads[0])
    if (operating["schema"] != "open-construction-equipment/operating-handoff/1"
            or operating["platform_id"] != "OCE-CTL-01"
            or operating["component_id"] != "BF-001"
            or operating["construction_authorized"]
            or operating["physical_operation_authorized"]
            or operating["one_time_construction_energy_included"]
            or operating["component_manifest_pin"]["sha256"] != hashlib.sha256(bunker_outputs[0][3]).hexdigest()):
        raise RuntimeError("operating-handoff result has invalid schema, pin, or authorization flags")
    robot_payloads = dual_results["robot-interfaces"]
    robot_interfaces = json.loads(robot_payloads[0])
    if (robot_interfaces["schema"] != "open-construction-equipment/robot-interfaces/1"
            or robot_interfaces["manufacturing_release"]
            or robot_interfaces["construction_authorized"]
            or robot_interfaces["human_gates_resolved"] != 0
            or not robot_interfaces["all_human_gates_unresolved"]
            or [row["task_id"] for row in robot_interfaces["humanoid_work_packages"]] != ["RI-015", "RI-019", "RI-020"]):
        raise RuntimeError("robot-interfaces result has invalid schema, humanoid entries, or gate flags")
    agriculture_payloads = dual_results["agriculture-support"]
    agriculture = json.loads(agriculture_payloads[0])
    if (agriculture["schema"] != "open-construction-equipment/agriculture-support/1"
            or agriculture["platform_id"] != "OCE-CTL-01"
            or agriculture["simulation_only"] is not True
            or agriculture["physical_operation_authorized"]
            or agriculture["agronomic_claim_allowed"]
            or agriculture["construction_authorized"]
            or agriculture["one_time_construction_energy_included"]
            or agriculture["farm_energy_ledger"]["joined"]
            or agriculture["farm_energy_ledger"]["farm_energy_values_imported"]
            or agriculture["farm_energy_ledger"]["curtailed_solar_allocation_performed"]
            or agriculture["construction_energy_separation"]["one_time_construction_energy_added"]
            or agriculture["human_gate_rollup"]["human_gates_total"] != 15
            or agriculture["human_gate_rollup"]["human_gates_resolved"] != 0
            or not agriculture["human_gate_rollup"]["all_human_gates_unresolved"]
            or agriculture["role_class_vocabulary"]["classes"]
            != ["human", "wheeled-concept", "tracked-concept", "humanoid-concept"]
            or agriculture["task_windows_total"] != 5):
        raise RuntimeError("agriculture-support result has invalid schema, vocabulary, gate, or separation flags")
    operating_cycles_payloads = dual_results["operating-cycles"]
    operating_cycles = json.loads(operating_cycles_payloads[0])
    if (operating_cycles["schema"] != "open-construction-equipment/operating-cycles/1"
            or operating_cycles["platform_id"] != "OCE-CTL-01"
            or operating_cycles["component_id"] != "BF-001"
            or operating_cycles["construction_authorized"]
            or operating_cycles["physical_operation_authorized"]
            or operating_cycles["one_time_construction_energy_included"]
            or operating_cycles["days"] != 7
            or len(operating_cycles["daily_operating_ledger"]) != 7
            or operating_cycles["human_gate_rollup"]["human_gates_total"] != 15
            or operating_cycles["human_gate_rollup"]["human_gates_resolved"] != 0
            or not operating_cycles["human_gate_rollup"]["all_human_gates_unresolved"]
            or operating_cycles["component_manifest_pin"]["sha256"] != hashlib.sha256(bunker_outputs[0][3]).hexdigest()):
        raise RuntimeError("operating-cycles result has invalid schema, pin, days, gate rollup, or authorization flags")
    settlement_payloads = dual_results["settlement"]
    settlement_rollup = json.loads(settlement_payloads[0])
    committed_contrib = (ROOT / "examples/settlement-001/contribution.json").read_bytes()
    if (settlement_rollup["schema"] != "open-construction-equipment/fabrication-yard-rollup/1"
            or settlement_rollup["simulation_only"] is not True
            or settlement_rollup["constructionAuthorized"]
            or not settlement_rollup["constructionBlocked"]
            or not settlement_rollup["nonHabitable"]
            or settlement_rollup["habitable"]
            or settlement_rollup["physical_operation_authorized"]
            or settlement_rollup["physicalValidationPerformed"]
            or settlement_rollup["fabricationRelease"]
            or settlement_rollup["sustainability"] != "not_assessed"
            or settlement_rollup["bunker_construction_gates"]["human_gates_total"] != 15
            or settlement_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
            or not settlement_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]
            or settlement_rollup["agriculture_support_link"]["result_sha256"]
            != hashlib.sha256(agriculture_payloads[0]).hexdigest()
            or settlement_payloads[1] != committed_contrib):
        raise RuntimeError("settlement rollup/contribution has invalid schema, gates, pin, or committed-file drift")
    fab_sched_payloads = dual_results["fab-schedule"]
    fab_sched_doc = json.loads(fab_sched_payloads[0])
    committed_fab_sched = (ROOT / "examples/settlement-002/fab-schedule.json").read_bytes()
    if (fab_sched_doc["schema"] != "open-construction-equipment/fabrication-bay-schedule/1"
            or fab_sched_doc["simulation_only"] is not True
            or fab_sched_doc["fabricationRelease"]
            or fab_sched_doc["constructionAuthorized"]
            or not fab_sched_doc["constructionBlocked"]
            or not fab_sched_doc["nonHabitable"]
            or fab_sched_doc["sustainability"] != "not_assessed"
            or fab_sched_doc["bunker_human_gates"]["human_gates_total"] != 15
            or fab_sched_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not fab_sched_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or len(fab_sched_doc["site_schedules"]) != 7
            or fab_sched_payloads[0] != committed_fab_sched):
        raise RuntimeError("fab-schedule has invalid schema, gates, site count, or committed-file drift")
    multisite_payloads = dual_results["settlement-multisite"]
    multisite_rollup = json.loads(multisite_payloads[0])
    committed_contrib_v2 = (ROOT / "examples/settlement-002/contribution.json").read_bytes()
    if (multisite_rollup["schema"] != "open-construction-equipment/settlement-multisite-rollup/1"
            or multisite_rollup["simulation_only"] is not True
            or multisite_rollup["fabricationRelease"]
            or multisite_rollup["constructionAuthorized"]
            or not multisite_rollup["constructionBlocked"]
            or not multisite_rollup["nonHabitable"]
            or multisite_rollup["habitable"]
            or multisite_rollup["physical_operation_authorized"]
            or multisite_rollup["physicalValidationPerformed"]
            or multisite_rollup["sustainability"] != "not_assessed"
            or multisite_rollup["site_count"] != 7
            or multisite_rollup["bunker_construction_gates"]["human_gates_total"] != 15
            or multisite_rollup["bunker_construction_gates"]["human_gates_resolved"] != 0
            or not multisite_rollup["bunker_construction_gates"]["all_human_gates_unresolved"]
            or multisite_payloads[1] != committed_fab_sched
            or multisite_payloads[2] != committed_contrib_v2):
        raise RuntimeError("settlement-multisite rollup/contribution has invalid schema, gates, pin, or committed-file drift")
    impl_matrix_payloads = dual_results["implement-matrix"]
    impl_matrix_doc = json.loads(impl_matrix_payloads[0])
    committed_impl_matrix = (ROOT / "examples/settlement-003/implement-matrix.json").read_bytes()
    if (impl_matrix_doc["schema"] != "open-construction-equipment/implement-matrix/1"
            or impl_matrix_doc["simulation_only"] is not True
            or impl_matrix_doc["readiness"] != "R0"
            or impl_matrix_doc["fabricationRelease"]
            or impl_matrix_doc["constructionAuthorized"]
            or not impl_matrix_doc["constructionBlocked"]
            or not impl_matrix_doc["nonHabitable"]
            or impl_matrix_doc["sustainability"] != "not_assessed"
            or impl_matrix_doc["bunker_human_gates"]["human_gates_total"] != 15
            or impl_matrix_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not impl_matrix_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or impl_matrix_payloads[0] != committed_impl_matrix):
        raise RuntimeError("implement-matrix has invalid schema, gates, readiness, or committed-file drift")
    s3_payloads = dual_results["emit-settlement-003"]
    s3_contrib_doc = json.loads(s3_payloads[0])
    committed_s3_contrib = (ROOT / "examples/settlement-003/operations-contribution.json").read_bytes()
    if (s3_contrib_doc["schema"] != "operations-contribution/1"
            or s3_contrib_doc["scenario_id"] != "settlement-003"
            or s3_contrib_doc["repo"] != "open-construction-equipment"
            or s3_contrib_doc["zone_id"] != "fabrication-yard"
            or s3_contrib_doc["longevity_links"] != []
            or not s3_contrib_doc["longevity_note"]
            or s3_payloads[0] != committed_s3_contrib
            or s3_payloads[1] != committed_impl_matrix):
        raise RuntimeError("emit-settlement-003 has invalid schema, fields, or committed-file drift")
    cap_inc_payloads = dual_results["cap-inc-fab-plan"]
    cap_inc_doc = json.loads(cap_inc_payloads[0])
    committed_cap_inc = (ROOT / "examples/settlement-004/cap-inc-fab-plan.json").read_bytes()
    if (cap_inc_doc["schema"] != "open-construction-equipment/cap-inc-fab-plan/1"
            or cap_inc_doc["scenario_id"] != "settlement-004"
            or cap_inc_doc["simulation_only"] is not True
            or cap_inc_doc["readiness"] != "R0"
            or cap_inc_doc["fabricationRelease"]
            or cap_inc_doc["constructionAuthorized"]
            or not cap_inc_doc["constructionBlocked"]
            or not cap_inc_doc["nonHabitable"]
            or cap_inc_doc["physical_flight_ready"]
            or cap_inc_doc["habitability_assessed"]
            or cap_inc_doc["sustainability"] != "not_assessed"
            or cap_inc_doc["bunker_human_gates"]["human_gates_total"] != 15
            or cap_inc_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not cap_inc_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or cap_inc_payloads[0] != committed_cap_inc):
        raise RuntimeError("cap-inc-fab-plan has invalid schema, gates, readiness, or committed-file drift")
    s4_payloads = dual_results["emit-settlement-004"]
    s4_contrib_doc = json.loads(s4_payloads[0])
    committed_s4_contrib = (ROOT / "examples/settlement-004/operations-contribution.json").read_bytes()
    if (s4_contrib_doc["schema"] != "operations-contribution/2"
            or s4_contrib_doc["scenario_id"] != "settlement-004"
            or s4_contrib_doc["repo"] != "open-construction-equipment"
            or s4_contrib_doc["zone_id"] != "fabrication-yard"
            or s4_contrib_doc["longevity_links"] != []
            or not s4_contrib_doc["longevity_note"]
            or s4_payloads[0] != committed_s4_contrib
            or s4_payloads[1] != committed_cap_inc):
        raise RuntimeError("emit-settlement-004 has invalid schema, fields, or committed-file drift")
    s5_payloads = dual_results["emit-settlement-005"]
    s5_contrib_doc = json.loads(s5_payloads[0])
    committed_s5_contrib = (ROOT / "examples/settlement-005/operations-contribution.json").read_bytes()
    if (s5_contrib_doc["schema"] != "operations-contribution/3"
            or s5_contrib_doc["scenario_id"] != "settlement-005"
            or s5_contrib_doc["repo"] != "open-construction-equipment"
            or s5_contrib_doc["zone_id"] != "fabrication-yard"
            or s5_contrib_doc["longevity_links"] != []
            or not s5_contrib_doc["longevity_note"]
            or s5_payloads[0] != committed_s5_contrib):
        raise RuntimeError("emit-settlement-005 has invalid schema, fields, or committed-file drift")
    cap_inc_v2_payloads = dual_results["cap-inc-fab-plan-v2"]
    cap_inc_v2_doc = json.loads(cap_inc_v2_payloads[0])
    committed_cap_inc_v2 = (ROOT / "examples/settlement-005/cap-inc-fab-plan-v2.json").read_bytes()
    v2_summary = cap_inc_v2_doc["portfolio_summary"]
    if (cap_inc_v2_doc["schema"] != "open-construction-equipment/cap-inc-fab-plan/2"
            or cap_inc_v2_doc["scenario_id"] != "settlement-005"
            or cap_inc_v2_doc["simulation_only"] is not True
            or cap_inc_v2_doc["readiness"] != "R0"
            or cap_inc_v2_doc["lifecycle_gates_status"] != "G0-G7 not_met"
            or cap_inc_v2_doc["fabricationRelease"]
            or cap_inc_v2_doc["constructionAuthorized"]
            or not cap_inc_v2_doc["constructionBlocked"]
            or not cap_inc_v2_doc["nonHabitable"]
            or cap_inc_v2_doc["physical_flight_ready"]
            or cap_inc_v2_doc["habitability_assessed"]
            or cap_inc_v2_doc["sustainability"] != "not_assessed"
            or cap_inc_v2_doc["bunker_human_gates"]["human_gates_total"] != 15
            or cap_inc_v2_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not cap_inc_v2_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or v2_summary["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "48.152354"
            or v2_summary["cap_inc_one_time_study_totals"]["roadmap_7_site_total_hours"] != "301"
            or v2_summary["cap_inc_one_time_study_totals"]["total_hours_including_optional_deep_space_ship"] != "346"
            or v2_summary["follow_me_drone_agent_wo_drn_001_summary"]["recurring_envelope_hours_per_site_per_week"] != "3.019618"
            or v2_summary["follow_me_drone_agent_wo_drn_001_summary"]["one_time_commissioning_kit_setup_inclusive_hours_per_site"] != "6.569722"
            or v2_summary["wo_ls_001_restoration_summary"]["restored_wo_ls_001_hours_per_enclosed_site_per_week"] != "5.25"
            or cap_inc_v2_payloads[0] != committed_cap_inc_v2):
        raise RuntimeError("cap-inc-fab-plan-v2 has invalid schema, gates, totals, or committed-file drift")
    s6_payloads = dual_results["emit-settlement-006"]
    s6_contrib_doc = json.loads(s6_payloads[0])
    committed_s6_contrib = (ROOT / "examples/settlement-006/operations-contribution.json").read_bytes()
    if (s6_contrib_doc["schema"] != "operations-contribution/4"
            or s6_contrib_doc["scenario_id"] != "settlement-006"
            or s6_contrib_doc["repo"] != "open-construction-equipment"
            or s6_contrib_doc["zone_id"] != "fabrication-yard"
            or s6_contrib_doc["longevity_links"] != []
            or not s6_contrib_doc["longevity_note"]
            or s6_payloads[0] != committed_s6_contrib):
        raise RuntimeError("emit-settlement-006 has invalid schema, fields, or committed-file drift")
    wg_payloads = dual_results["workshop-gantt-v1"]
    wg_doc = json.loads(wg_payloads[0])
    committed_wg = (ROOT / "examples/settlement-006/workshop-gantt-and-power-profile.json").read_bytes()
    wg_p3 = wg_doc["phase3_hub_reconciliation"]
    wg_storm = wg_doc["daily_electrical_and_thermal_profiles"]["florida_storm_window_verification"]
    wg_ctl = wg_doc["florida_ctl01_energy_reconciliation"]
    if (wg_doc["schema"] != "open-construction-equipment/workshop-gantt-and-power-profile/1"
            or wg_doc["scenario_id"] != "settlement-006"
            or wg_doc["readiness"] != "R0"
            or wg_doc["physical_fabrication_completed"] is not False
            or wg_doc["synthetic_illustrative_only"] is not True
            or wg_doc["simulation_only"] is not True
            or wg_doc["fabricationRelease"]
            or wg_doc["constructionAuthorized"]
            or not wg_doc["constructionBlocked"]
            or not wg_doc["nonHabitable"]
            or wg_doc["bunker_gates_status"] != "BG-001..015 UNRESOLVED"
            or wg_doc["bunker_human_gates"]["human_gates_total"] != 15
            or wg_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not wg_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or wg_p3["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "80.652354"
            or not wg_p3["counterfactual_invariance"]["zero_fabrication_bay_to_humanoid_displacement"]
            or not wg_storm["avoids_1500_1900_storm_window"]
            or wg_storm["workshop_last_slot_end_clock"] != "14:10"
            or wg_storm["workshop_storm_shed_kwh"] != "0"
            or wg_ctl["oce_full_attachment_rural_florida_duty"]["ac_charger_input_kwh_per_op_day"] != "35.083333"
            or wg_ctl["rfa_midday_solar_and_overnight_split"]["overnight_split_topup"]["energy_kwh_per_op_day"] != "23.083333"
            or wg_payloads[0] != committed_wg):
        raise RuntimeError("workshop-gantt-v1 has invalid schema, gates, invariants, or committed-file drift")
    s7_payloads = dual_results["emit-settlement-007"]
    s7_contrib_doc = json.loads(s7_payloads[0])
    committed_s7_contrib = (ROOT / "examples/settlement-007/operations-contribution.json").read_bytes()
    if (s7_contrib_doc["schema"] != "operations-contribution/5"
            or s7_contrib_doc["scenario_id"] != "settlement-007"
            or s7_contrib_doc["repo"] != "open-construction-equipment"
            or s7_contrib_doc["zone_id"] != "fabrication-yard"
            or s7_contrib_doc["longevity_links"] != []
            or not s7_contrib_doc["longevity_note"]
            or s7_payloads[0] != committed_s7_contrib):
        raise RuntimeError("emit-settlement-007 has invalid schema, fields, or committed-file drift")
    wcb_payloads = dual_results["workshop-campaign-bom-v1"]
    wcb_doc = json.loads(wcb_payloads[0])
    committed_wcb = (ROOT / "examples/settlement-007/workshop-campaign-energy-and-bom-rollup.json").read_bytes()
    wcb_p3 = wcb_doc["phase3_hub_reconciliation"]
    wcb_bom = wcb_doc["honest_two_tier_bom"]
    wcb_t1 = wcb_bom["tier_1_quantified_r2_drone_filament_bom"]
    wcb_t2 = wcb_bom["tier_2_unquantified_r0_cap_inc_concept_bom"]
    wcb_pins = wcb_doc["provenance"]["cross_repo_read_only_pins"]
    if (wcb_doc["schema"] != "open-construction-equipment/workshop-campaign-energy-and-bom-rollup/1"
            or wcb_doc["scenario_id"] != "settlement-007"
            or wcb_doc["readiness"] != "R0"
            or wcb_doc["physical_fabrication_completed"] is not False
            or wcb_doc["synthetic_illustrative_only"] is not True
            or wcb_doc["simulation_only"] is not True
            or wcb_doc["fabricationRelease"]
            or wcb_doc["constructionAuthorized"]
            or not wcb_doc["constructionBlocked"]
            or not wcb_doc["nonHabitable"]
            or wcb_doc["bunker_gates_status"] != "BG-001..015 UNRESOLVED"
            or wcb_doc["bunker_human_gates"]["human_gates_total"] != 15
            or wcb_doc["bunker_human_gates"]["human_gates_resolved"] != 0
            or not wcb_doc["bunker_human_gates"]["all_human_gates_unresolved"]
            or wcb_p3["phase3_recurring_fab_bay_study_totals"]["total_allocated_fab_bay_hours_per_week"] != "80.652354"
            or not wcb_p3["counterfactual_invariance"]["zero_fabrication_bay_to_humanoid_displacement"]
            or wcb_pins["habitat_resource_sandbox_phase3_allocation_json"]["sha256"]
            != "976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f"
            or wcb_pins["habitat_resource_sandbox_phase3_energy_thermal_overlay_csv"]["sha256"]
            != "678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3"
            or wcb_t1["r3_printed"] is not False
            or wcb_t2["tier_2_total_mass_kg"] is not None
            or wcb_bom["tier_boundary_policy"]["combined_tier1_plus_tier2_mass_kg"] is not None
            or any(
                part["part_mass_kg"] is not None
                or part["mass_status"] != "unquantified_r0_concept_only"
                or part["print_authorized"] is not False
                or part["sterile_fluid_path"] is not False
                for part in wcb_t2["parts"]
            )
            or wcb_payloads[0] != committed_wcb):
        raise RuntimeError("workshop-campaign-bom-v1 has invalid schema, gates, 2-tier BOM, Hub pins, or committed-file drift")
    cat_report = json.loads(dual_results["catalog"][0])
    kit_report = json.loads(dual_results["catalog-kit"][0])
    if (cat_report["schema"] != "open-construction-equipment/equipment-catalog-report/1"
            or cat_report["status"] != "SIMULATED_UNREVIEWED"
            or cat_report["commercial_distribution_in_scope"] is not False
            or cat_report["counts"]["equipment_total"] != 27
            or cat_report["counts"]["applications_total"] != 38
            or cat_report["counts"]["tooling_total"] < 10
            or "kit_consolidation_plan" not in kit_report
            or kit_report["kit_consolidation_plan"]["summary"]["sku_reuse_reduction_count"] <= 0):
        raise RuntimeError("catalog or catalog --kit report failed invariant checks")
    mpg_bytes = dual_results["mpg-analyze"][0]
    if mpg_bytes != dual_results["analysis-mpg001"][0]:
        raise RuntimeError("analyze --case mpg001 output differs from mpg-analyze output")
    mpg_doc = json.loads(mpg_bytes)
    if (mpg_doc["analysisId"] != "AN-MPG-001A"
            or mpg_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or mpg_doc["reviewStatus"] != "UNREVIEWED"
            or mpg_doc["results"]["hydraulicLift"]["reevingRatio"] != 2
            or mpg_doc["results"]["hydraulicLift"]["rodEulerBucklingRatio"] <= 4.0
            or mpg_doc["results"]["hydraulicLift"]["loweringPotentialEnergy_kJ"] <= 50.0):
        raise RuntimeError("AN-MPG-001A physics or epistemic invariants failed")
    for sim_label, expected_drive in (
        ("mpg-sim-dining-rush", "hyd_2to1"),
        ("mpg-sim-tower-4l2b", "chain_hoist"),
    ):
        sim_json_b, sim_svg_b, sim_xml_b = dual_results[sim_label]
        sim_doc = json.loads(sim_json_b)
        if (sim_doc["analysisId"] != "AN-MPG-002A"
                or sim_doc["status"] != "SIMULATED_UNREVIEWED"
                or sim_doc["acceptanceStatus"] != "NOT_ASSESSED"
                or sim_doc["reviewStatus"] != "UNREVIEWED"
                or sim_doc["physicalValidationPerformed"] is not False
                or sim_doc["fabricationRelease"] is not False
                or sim_doc["commercialDistributionInScope"] is not False
                or sim_doc["gridSummary"]["driveArchitecture"] != expected_drive
                or sim_doc["safetyInterlockSummary"]["mutualExclusionViolations"] != 0
                or sim_doc["safetyInterlockSummary"]["doubleOccupancyViolations"] != 0
                or sim_doc["powerAndThermal"]["reservoirThermalBalance"]["energyBalanceClosureError_J"] >= 1e-6):
            raise RuntimeError(f"{sim_label} AN-MPG-002A invariants failed")
        ET.fromstring(sim_svg_b.decode("ascii"))
        ET.fromstring(sim_xml_b.decode("ascii"))
    det_json_b, *det_svg_bs = dual_results["mpg-detail"]
    det_doc = json.loads(det_json_b)
    if (det_doc["analysisId"] != "AN-MPG-003A"
            or det_doc["status"] != "SIMULATED_UNREVIEWED"
            or det_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or det_doc["reviewStatus"] != "UNREVIEWED"
            or det_doc["physicalValidationPerformed"] is not False
            or det_doc["fabricationRelease"] is not False
            or det_doc["commercialDistributionInScope"] is not False
            or not det_doc["dropLatchDetail"]["springLocksBeforeGravityDrop"]
            or len(det_doc["componentFmea"]) != 10):
        raise RuntimeError("AN-MPG-003A detail/FMEA invariants failed")
    for det_svg_b in det_svg_bs:
        ET.fromstring(det_svg_b.decode("ascii"))
    bench_json_b, bench_svg_b, bench_html_b = dual_results["mpg-bench"]
    bench_doc = json.loads(bench_json_b)
    if (bench_doc["analysisId"] != "AN-MPG-004A"
            or bench_doc["status"] != "SIMULATED_UNREVIEWED"
            or bench_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or bench_doc["reviewStatus"] != "UNREVIEWED"
            or bench_doc["physicalValidationPerformed"] is not False
            or bench_doc["fabricationRelease"] is not False
            or bench_doc["commercialDistributionInScope"] is not False
            or bench_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or not bench_doc["recordAnalysis"]["allRequiredMatrixRunsPresent"]
            or not bench_doc["recordAnalysis"]["allGatesPass"]):
        raise RuntimeError("AN-MPG-004A chain fatigue & proof-bench invariants failed")
    ET.fromstring(bench_svg_b.decode("ascii"))
    bench_html = bench_html_b.decode("ascii")
    diagnostics = bench_doc["recordAnalysis"]["gateDiagnostics"]
    if (len(diagnostics) != 7
            or bench_html.count('<details class="gate">') != 7
            or bench_html.count('<tr data-run=') != sum(len(d["checks"]) for d in diagnostics.values())
            or bench_doc["recordAnalysis"]["recordsSha256"] not in bench_html):
        raise RuntimeError("AN-MPG-004A offline report coverage or provenance mismatch")
    mpg_maint_doc = json.loads(maint_mpg01_stdout)
    if (mpg_maint_doc["platform"] != "OCE-MPG-01"
            or mpg_maint_doc["intervalStatus"] != "PROPOSED_NOT_OEM_SCHEDULE"
            or mpg_maint_doc["summary"]["total"] != 14):
        raise RuntimeError("OCE-MPG-01 maintenance invariants failed")
    elec_json_b, elec_svg_b = dual_results["mpg-electrical"]
    elec_doc = json.loads(elec_json_b)
    if (elec_doc["analysisId"] != "AN-MPG-005A"
            or elec_doc["status"] != "SIMULATED_UNREVIEWED"
            or elec_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or elec_doc["reviewStatus"] != "UNREVIEWED"
            or elec_doc["physicalValidationPerformed"] is not False
            or elec_doc["fabricationRelease"] is not False
            or elec_doc["commercialDistributionInScope"] is not False
            or elec_doc["protectionSettingsStatus"] != "TBD"
            or not elec_doc["lightCurtainAndEnvelopeSafety"]["meetsSetbackScreen"]
            or not elec_doc["vfdBrakingAndHardStop"]["hardStopMeetsMinShearScreen"]
            or elec_doc["sensorValidityMatrix"]["bomSensorTotalCount"] != 24
            or elec_doc["mainsAndPowerDistribution"]["vfdDcBusBleedChopperTime_s"] <= 50.0):
        raise RuntimeError("AN-MPG-005A electrical/VFD/ISO 13855/24-sensor invariants failed")
    ET.fromstring(elec_svg_b.decode("ascii"))
    frame_json_b, frame_svg_b = dual_results["mpg-frame"]
    frame_doc = json.loads(frame_json_b)
    if (frame_doc["analysisId"] != "AN-MPG-006A"
            or frame_doc["status"] != "SIMULATED_UNREVIEWED"
            or frame_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or frame_doc["reviewStatus"] != "UNREVIEWED"
            or frame_doc["physicalValidationPerformed"] is not False
            or frame_doc["fabricationRelease"] is not False
            or frame_doc["commercialDistributionInScope"] is not False
            or frame_doc["structuralDesignStatus"] != "TBD"
            or not frame_doc["portalFrameSummary"]["allEquilibriumResidualsVerified"]
            or frame_doc["portalFrameSummary"]["maxEquilibriumResidualAcrossCases_N"] >= 1e-7
            or frame_doc["portalFrameSummary"]["twoLevelDriftReductionFactor"] <= 5.0
            or frame_doc["portalFrameSummary"]["fourLevelTowerDriftReductionFactor"] <= 8.0
            or not frame_doc["degradedSingleBayRecovery"]["scenarios"]["diningRush2L3B"]["allRecoverySequencesSafetyVerified"]
            or not frame_doc["degradedSingleBayRecovery"]["scenarios"]["tower4L2B"]["allRecoverySequencesSafetyVerified"]):
        raise RuntimeError("AN-MPG-006A portal frame stiffness or degraded recovery invariants failed")
    ET.fromstring(frame_svg_b.decode("ascii"))
    ls_json_b, ls_svg_b = dual_results["mpg-lift-sync"]
    ls_doc = json.loads(ls_json_b)
    if (ls_doc["analysisId"] != "AN-MPG-007A"
            or ls_doc["status"] != "SIMULATED_UNREVIEWED"
            or ls_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or ls_doc["reviewStatus"] != "UNREVIEWED"
            or ls_doc["physicalValidationPerformed"] is not False
            or ls_doc["fabricationRelease"] is not False
            or ls_doc["commercialDistributionInScope"] is not False
            or ls_doc["hydraulicSyncDesignStatus"] != "TBD"
            or ls_doc["palletStructuralStatus"] != "TBD"
            or not ls_doc["palletGrillageScreen"]["anMpg001aSymmetricCrossCheck"]["exactAnalyticalAgreement"]
            or not ls_doc["palletGrillageScreen"]["summary"]["allEquilibriumResidualsVerified"]
            or not ls_doc["palletGrillageScreen"]["summary"]["anyCaseExceedsScalar115"]
            or not ls_doc["dualCylinderSyncAndBinding"]["guideShoeBindingScreen"]["recommendedHeightNonLockingUnderSeizedRoller"]
            or not ls_doc["dualCylinderSyncAndBinding"]["guideShoeBindingScreen"]["short300mmCarriageSeizedRollerSelfLocks"]
            or not ls_doc["dualCylinderSyncAndBinding"]["hoseBurstTransientScreen"]["maintainsPositivePawlEngagement"]
            or not ls_doc["wheelChockRetentionScreen"]["summary"]["lowProfile50mmFailsSuvRunawayCrash"]
            or not ls_doc["wheelChockRetentionScreen"]["summary"]["cadMatched90mmRetainsAllTiresUnderCrash"]):
        raise RuntimeError("AN-MPG-007A lift sync, guide binding, pallet grillage, or wheel-chock invariants failed")
    ET.fromstring(ls_svg_b.decode("ascii"))
    sc_json_b, sc_svg_b = dual_results["mpg-safety-case"]
    sc_doc = json.loads(sc_json_b)
    if (sc_doc["analysisId"] != "AN-MPG-008A"
            or sc_doc["status"] != "SIMULATED_UNREVIEWED"
            or sc_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or sc_doc["reviewStatus"] != "UNREVIEWED"
            or sc_doc["physicalValidationPerformed"] is not False
            or sc_doc["fabricationRelease"] is not False
            or sc_doc["commercialDistributionInScope"] is not False
            or sc_doc["functionalSafetyCertificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
            or sc_doc["safetyCaseReleaseAuthorized"] is not False
            or not sc_doc["faultTreeAnalysis"]["summary"]["allTopEventsTruthTableVerified"]
            or not sc_doc["faultTreeAnalysis"]["summary"]["zeroSinglePointsInInterlockedTopEventsTe1ToTe3"]
            or sc_doc["faultTreeAnalysis"]["summary"]["structuralSinglePointOrder1CutSetsSurfacedInTe4"] != 3
            or not sc_doc["interlockStateMachineModelCheck"]["allInvariantsVerified"]
            or sc_doc["interlockStateMachineModelCheck"]["counterexamplesFound"] != 0
            or not sc_doc["crossRegisterTraceability"]["coverageSummary"]["zeroBrokenCrossReferences"]
            or not sc_doc["crossRegisterTraceability"]["openPhysicalReleaseBlockers"]["allPhysicalGatesRemainOpen"]):
        raise RuntimeError("AN-MPG-008A formal FTA, interlock model check, or traceability invariants failed")
    ET.fromstring(sc_svg_b.decode("ascii"))
    fnd_json_b, fnd_svg_b = dual_results["mpg-foundation"]
    fnd_doc = json.loads(fnd_json_b)
    if (fnd_doc["analysisId"] != "AN-MPG-009A"
            or fnd_doc["status"] != "SIMULATED_UNREVIEWED"
            or fnd_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or fnd_doc["reviewStatus"] != "UNREVIEWED"
            or fnd_doc["physicalValidationPerformed"] is not False
            or fnd_doc["fabricationRelease"] is not False
            or fnd_doc["commercialDistributionInScope"] is not False
            or fnd_doc["foundationDesignStatus"] != "TBD"
            or not fnd_doc["foundationSummary"]["allBaseplateEquilibriumResidualsVerified"]
            or not fnd_doc["foundationSummary"]["concreteBreakoutAlwaysGovernsOverM24Steel"]
            or not fnd_doc["foundationSummary"]["braced2LAnd4LPassOn200mmInteriorSlab"]
            or not fnd_doc["foundationSummary"]["unbraced4LFails200mmAnd250mmAnchorBreakout"]):
        raise RuntimeError("AN-MPG-009A ACI 318 slab punching, anchor breakout, or baseplate invariants failed")
    ET.fromstring(fnd_svg_b.decode("ascii"))
    ec_json_b, ec_svg_b = dual_results["mpg-erection-climate"]
    ec_doc = json.loads(ec_json_b)
    if (ec_doc["analysisId"] != "AN-MPG-010A"
            or ec_doc["status"] != "SIMULATED_UNREVIEWED"
            or ec_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or ec_doc["reviewStatus"] != "UNREVIEWED"
            or ec_doc["physicalValidationPerformed"] is not False
            or ec_doc["fabricationRelease"] is not False
            or ec_doc["commercialDistributionInScope"] is not False
            or ec_doc["erectionAndClimateDesignStatus"] != "TBD"
            or not ec_doc["summary"]["unadjustedAisc303BindsGuides"]
            or not ec_doc["summary"]["shimmedSlottedRailMaintainsClearance"]
            or not ec_doc["summary"]["isoVg46CavitatesAtMinus10C"]
            or not ec_doc["summary"]["nlgi2MineralFailsDropWindowAtMinus10AndMinus20C"]
            or not ec_doc["summary"]["dryPtfeOrPaoPassesDropWindowAtMinus20C"]
            or not ec_doc["summary"]["servicePropsPassAllCasesIncluding2xProof"]):
        raise RuntimeError("AN-MPG-010A erection tolerance, climate, or service-prop invariants failed")
    ET.fromstring(ec_svg_b.decode("ascii"))
    df_json_b, df_svg_b = dual_results["mpg-dynamics-fatigue"]
    df_doc = json.loads(df_json_b)
    if (df_doc["analysisId"] != "AN-MPG-011A"
            or df_doc["status"] != "SIMULATED_UNREVIEWED"
            or df_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or df_doc["reviewStatus"] != "UNREVIEWED"
            or df_doc["physicalValidationPerformed"] is not False
            or df_doc["fabricationRelease"] is not False
            or df_doc["commercialDistributionInScope"] is not False
            or df_doc["dynamicsAndFatigueDesignStatus"] != "TBD"
            or not df_doc["summary"]["allModalEigenResidualsVerified"]
            or not df_doc["summary"]["allModalMassSumsComplete"]
            or not df_doc["summary"]["fourLevelUnbracedBaseWeldFails20YrFatigue"]
            or not df_doc["summary"]["fourLevelBracedBaseWeldInfiniteLife"]
            or not df_doc["summary"]["twoPawl15mmAnd19p7mmRemainElastic"]
            or not df_doc["summary"]["jammed1Pawl15mmYieldsPlastically"]):
        raise RuntimeError("AN-MPG-011A modal/P-Delta, structural fatigue, or elastoplastic impact invariants failed")
    ET.fromstring(df_svg_b.decode("ascii"))
    ha_json_b, ha_svg_b = dual_results["mpg-hydraulics-acoustics"]
    ha_doc = json.loads(ha_json_b)
    if (ha_doc["analysisId"] != "AN-MPG-012A"
            or ha_doc["status"] != "SIMULATED_UNREVIEWED"
            or ha_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or ha_doc["reviewStatus"] != "UNREVIEWED"
            or ha_doc["physicalValidationPerformed"] is not False
            or ha_doc["fabricationRelease"] is not False
            or ha_doc["commercialDistributionInScope"] is not False
            or ha_doc["hydraulicsAndAcousticsDesignStatus"] != "TBD"
            or not ha_doc["summary"]["allTransientsWithin25MPaHoseRating"]
            or not ha_doc["summary"]["zeroReboundCavitationAcrossCases"]
            or not ha_doc["summary"]["allPressuresExceedSkinInjectionThreshold"]
            or not ha_doc["summary"]["preIsolationSpillContainedInDripPan"]
            or not ha_doc["summary"]["openRigidFailsNighttime50dBAAt15m"]
            or not ha_doc["summary"]["shroud50mmPassesNighttime50dBAAt15m"]
            or not ha_doc["summary"]["canopyPassesNighttime50dBAAt7p5m"]):
        raise RuntimeError("AN-MPG-012A hydraulic transient, whip/injection, or acoustic invariants failed")
    ET.fromstring(ha_svg_b.decode("ascii"))
    sf_json_b, sf_svg_b = dual_results["mpg-space-frame"]
    sf_doc = json.loads(sf_json_b)
    if (sf_doc["analysisId"] != "AN-MPG-013A"
            or sf_doc["status"] != "SIMULATED_UNREVIEWED"
            or sf_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or sf_doc["reviewStatus"] != "UNREVIEWED"
            or sf_doc["physicalValidationPerformed"] is not False
            or sf_doc["fabricationRelease"] is not False
            or sf_doc["commercialDistributionInScope"] is not False
            or sf_doc["spaceFrameDesignStatus"] != "TBD"
            or not sf_doc["summary"]["allEquilibriumResidualsVerified"]
            or not sf_doc["summary"]["parity2dTo3dVerified"]
            or not sf_doc["summary"]["rearOnly2l3bTriggersExtremeTorsion"]
            or not sf_doc["summary"]["rearOnly4l2bTriggersExtremeTorsion"]
            or not sf_doc["summary"]["cBoxReducesTorsionRatioBothHeights"]
            or not sf_doc["summary"]["cBox2l3bPassesHOver400AndAisc"]
            or not sf_doc["summary"]["cBox4l2bPassesHOver400AndAisc"]
            or not sf_doc["summary"]["rearPlusRoof4l2bStillFailsYDriftHOver400"]):
        raise RuntimeError("AN-MPG-013A 3D space-frame equilibrium, parity, torsion, or biaxial invariants failed")
    ET.fromstring(sf_svg_b.decode("ascii"))
    dq_json_b, dq_svg_b = dual_results["mpg-dispatch-queue"]
    dq_doc = json.loads(dq_json_b)
    if (dq_doc["analysisId"] != "AN-MPG-014A"
            or dq_doc["status"] != "SIMULATED_UNREVIEWED"
            or dq_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or dq_doc["reviewStatus"] != "UNREVIEWED"
            or dq_doc["physicalValidationPerformed"] is not False
            or dq_doc["fabricationRelease"] is not False
            or dq_doc["commercialDistributionInScope"] is not False
            or dq_doc["dispatchQueueDesignStatus"] != "TBD"
            or not dq_doc["summary"]["mg1PollaczekKhinchineParityVerified"]
            or abs(dq_doc["summary"]["littlesLawRatio"] - 1.0) >= 1e-3
            or not dq_doc["summary"]["twoLevelHigherThroughputThanFourLevel"]
            or dq_doc["summary"]["twoLevel26vphApron3Spillback_pct"] >= dq_doc["summary"]["twoLevel26vphApron1Spillback_pct"]
            or not dq_doc["summary"]["summer45cPassiveFifoTriggersThermalLockouts"]
            or not dq_doc["summary"]["summer45cActiveCoolerPreposZeroLockouts"]
            or dq_doc["summary"]["summer45cActiveCoolerPreposP95Reduction_pct"] <= 20.0):
        raise RuntimeError("AN-MPG-014A stochastic queueing, spillback, or thermal-dispatch invariants failed")
    ET.fromstring(dq_svg_b.decode("ascii"))
    fcc_json_b, fcc_svg_b = dual_results["mpg-fire-corrosion-carbon"]
    fcc_doc = json.loads(fcc_json_b)
    if (fcc_doc["analysisId"] != "AN-MPG-015A"
            or fcc_doc["status"] != "SIMULATED_UNREVIEWED"
            or fcc_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or fcc_doc["reviewStatus"] != "UNREVIEWED"
            or fcc_doc["physicalValidationPerformed"] is not False
            or fcc_doc["fabricationRelease"] is not False
            or fcc_doc["commercialDistributionInScope"] is not False
            or fcc_doc["fireCorrosionCarbonDesignStatus"] != "TBD"
            or not fcc_doc["summary"]["rk4ConvectiveAnalyticalParityVerified"]
            or not fcc_doc["summary"]["evRunawayCollapsesBarePalletFasterThanIce"]
            or not fcc_doc["summary"]["bareSteelFailsR30AllGoverningChecks"]
            or not fcc_doc["summary"]["board25mmAchievesR60BothColumns"]
            or not fcc_doc["summary"]["hdg85umSurvives20yrInC4"]
            or not fcc_doc["summary"]["hdg85umDepletesBefore20yrInC5"]
            or not fcc_doc["summary"]["eafStrictlyLowerThanBofAndRcDeck"]):
        raise RuntimeError("AN-MPG-015A fire resistance, corrosion, or embodied-carbon invariants failed")
    ET.fromstring(fcc_svg_b.decode("ascii"))
    ve_json_b, ve_svg_b = dual_results["mpg-vehicle-ergonomics"]
    ve_doc = json.loads(ve_json_b)
    if (ve_doc["analysisId"] != "AN-MPG-016A"
            or ve_doc["status"] != "SIMULATED_UNREVIEWED"
            or ve_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or ve_doc["reviewStatus"] != "UNREVIEWED"
            or ve_doc["physicalValidationPerformed"] is not False
            or ve_doc["fabricationRelease"] is not False
            or ve_doc["commercialDistributionInScope"] is not False
            or ve_doc["vehicleErgonomicsDesignStatus"] != "TBD"
            or not ve_doc["summary"]["rampAnalyticalParityVerified"]
            or not ve_doc["summary"]["ackermannRadiusParityVerified"]
            or ve_doc["summary"]["baseline2LUnfoldedMirrorPinchCount"] != 3
            or not ve_doc["summary"]["bay0ForwardCboxTrapsAllVehiclesUnder500mm"]
            or not ve_doc["summary"]["stubRamp0p60mScrapesEvBatteryPack"]
            or not ve_doc["summary"]["standardRamp1p50mPassesAllVehicles"]
            or not ve_doc["summary"]["reverseStrictlyTighterThanForwardAllCases"]
            or not ve_doc["summary"]["rearStructuralBumperRecommended"]):
        raise RuntimeError("AN-MPG-016A vehicle ergonomics, swept-path, ramp, or curb-impact invariants failed")
    ET.fromstring(ve_svg_b.decode("ascii"))
    pbe_json_b, pbe_svg_b = dual_results["mpg-power-blackout-ev"]
    pbe_doc = json.loads(pbe_json_b)
    if (pbe_doc["analysisId"] != "AN-MPG-017A"
            or pbe_doc["status"] != "SIMULATED_UNREVIEWED"
            or pbe_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or pbe_doc["reviewStatus"] != "UNREVIEWED"
            or pbe_doc["physicalValidationPerformed"] is not False
            or pbe_doc["fabricationRelease"] is not False
            or pbe_doc["commercialDistributionInScope"] is not False
            or pbe_doc["powerBlackoutEvDesignStatus"] != "TBD"
            or not pbe_doc["summary"]["evacuationEnergyParityVerified"]
            or not pbe_doc["summary"]["lfpQuadraticParityVerified"]
            or pbe_doc["summary"]["twoLevelEvacTotalMoves"] != 7
            or pbe_doc["summary"]["fourLevelEvacTotalMoves"] != 36
            or not pbe_doc["summary"]["manualBypassTrapsVehiclesBothConfigs"]
            or not pbe_doc["summary"]["residential230v16aWithLfpPasses"]
            or not pbe_doc["summary"]["pvNetPositiveEvenAt3p0Psh"]
            or not pbe_doc["summary"]["dynamicIec61851Passes32AAnd63A"]):
        raise RuntimeError("AN-MPG-017A blackout evacuation, LFP BESS, PV, or EV charging invariants failed")
    ET.fromstring(pbe_svg_b.decode("ascii"))
    iv2_json_b, iv2_svg_b = dual_results["mpg-interlock-v2"]
    iv2_doc = json.loads(iv2_json_b)
    if (iv2_doc["analysisId"] != "AN-MPG-018A"
            or iv2_doc["status"] != "SIMULATED_UNREVIEWED"
            or iv2_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or iv2_doc["reviewStatus"] != "UNREVIEWED"
            or iv2_doc["physicalValidationPerformed"] is not False
            or iv2_doc["fabricationRelease"] is not False
            or iv2_doc["commercialDistributionInScope"] is not False
            or iv2_doc["safetyRated"] is not False
            or iv2_doc["certificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
            or iv2_doc["v2SetpointStatus"] != "TBD"
            or not iv2_doc["summary"]["allThresholdsMatchUpstream"]
            or iv2_doc["summary"]["totalCounterexamplesFound"] != 0
            or iv2_doc["summary"]["totalInvariantsPassed"] != 14
            or not iv2_doc["summary"]["allHilScenariosMatched"]
            or iv2_doc["summary"]["hilScenariosPassed"] != 13):
        raise RuntimeError("AN-MPG-018A Interlock v2 dual-channel HIL or model-check invariants failed")
    ET.fromstring(iv2_svg_b.decode("ascii"))
    ir_json_b, ir_svg_b = dual_results["mpg-interlock-reliability"]
    ir_doc = json.loads(ir_json_b)
    if (ir_doc["analysisId"] != "AN-MPG-019A"
            or ir_doc["status"] != "SIMULATED_UNREVIEWED"
            or ir_doc["acceptanceStatus"] != "NOT_ASSESSED"
            or ir_doc["reviewStatus"] != "UNREVIEWED"
            or ir_doc["physicalValidationPerformed"] is not False
            or ir_doc["fabricationRelease"] is not False
            or ir_doc["commercialDistributionInScope"] is not False
            or ir_doc["safetyRated"] is not False
            or ir_doc["certificationStatus"] != "NOT_CERTIFIED_PL_SIL_TBD"
            or ir_doc["reliabilityDataStatus"] != "TBD"
            or ir_doc["bandLabelNotice"] != "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM"
            or not ir_doc["summary"]["allUpstreamSyncMatched"]
            or ir_doc["summary"]["safetyFunctionsEvaluated"] != 8
            or ir_doc["summary"]["ctmcPureDu1oo1MaxAbsError"] > 1.0e-12
            or ir_doc["summary"]["ctmcIndependent1oo2MaxAbsError"] > 1.0e-12
            or abs(ir_doc["summary"]["spuriousRatio1oo2To1oo1"] - 2.0) > 1.0e-6):
        raise RuntimeError("AN-MPG-019A Interlock v2 CTMC reliability, parity, or spurious-trip invariants failed")
    ET.fromstring(ir_svg_b.decode("ascii"))
    for tbd_label, expected_id in (
        ("analysis-brk001", "AN-BRK-001A"),
        ("analysis-str001", "AN-STR-001A"),
        ("analysis-hyd002", "AN-HYD-002A"),
        ("analysis-thm001", "AN-THM-001A"),
    ):
        tbd_raw = dual_results[tbd_label][0].decode("utf-8")
        tbd_doc = json.loads(tbd_raw)
        if (not tbd_raw.isascii()
                or tbd_doc["analysisId"] != expected_id
                or tbd_doc["acceptanceStatus"] != "NOT_ASSESSED"
                or tbd_doc["reviewStatus"] != "UNREVIEWED"
                or tbd_doc["physicalValidationPerformed"] is not False):
            raise RuntimeError(f"{tbd_label} epistemic or ASCII invariants failed")
    hw_raw = dual_results["acms-hardware"][0].decode("utf-8")
    hw_suite = json.loads(hw_raw)
    if (not hw_raw.isascii()
            or hw_suite.get("schemaVersion") != "1.0.0"
            or hw_suite["machineCount"] != 5
            or hw_suite["acceptanceStatus"] != "NOT_ASSESSED"
            or hw_suite["reviewStatus"] != "UNREVIEWED"
            or hw_suite["physicalValidationPerformed"] is not False
            or "DI-APR-DEFLECTION-EXCEEDED" not in hw_suite["machines"]["printer01"]["surfacedContradictions"]
            or "DI-ABT-BINGHAM-HOSE-EXCEEDED" not in hw_suite["machines"]["batcher01"]["surfacedContradictions"]
            or "ENG-C02" not in hw_suite["machines"]["carrier01"]["surfacedContradictions"]
            or hw_suite["machines"]["carrier01"]["results"]["mobilityAndEnergy"]["meetsT4Clearance"] is not False
            or "ENG-C03" not in hw_suite["machines"]["crawler-m2"]["surfacedContradictions"]
            or "ENG-C07" not in hw_suite["machines"]["crawler-m2"]["surfacedContradictions"]
            or "ENG-C04" not in hw_suite["machines"]["rail-arm01"]["surfacedContradictions"]
            or "ACC-014" not in hw_suite["machines"]["rail-arm01"]["surfacedContradictions"]):
        raise RuntimeError("acms-hardware suite epistemic, ASCII, or contradiction invariants failed")
    v2_all_doc = json.loads(dual_results["acms-v2-all"][0].decode("ascii"))
    v2_studio_doc = json.loads(acms_v2_studio_stdout)
    if (v2_all_doc != v2_studio_doc
            or v2_all_doc.get("schema") != "open-construction-equipment/acms-v2-suite/1"
            or v2_all_doc.get("physicalValidationPerformed") is not False
            or not v2_all_doc["physics"]["all11ContradictionsClosedInV2"]
            or not v2_all_doc["dynamics"]["allScenariosPassed"]
            or len(v2_all_doc["hardwarePackages"]) != 6):
        raise RuntimeError("acms-v2 suite or studio invariants failed")
    v2_rig1_doc = json.loads(dual_results["acms-v2-rig1"][0].decode("ascii"))
    if (v2_rig1_doc.get("schema") != "open-construction-equipment/acms-v2-rig1/1"
            or v2_rig1_doc.get("physicalValidationPerformed") is not False
            or v2_rig1_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig1_doc["testMatrix"]["totalAuditedRecordCount"] != 85
            or not v2_rig1_doc["benchMechanics"]["frameAndProofPressure"]["frameWellBelow0p20mmMetrologyFloor"]
            or not v2_rig1_doc["recordAnalysis"]["allRunsPassAllGates"]):
        raise RuntimeError("acms-v2 rig1 invariants failed")
    v2_rig2_doc = json.loads(dual_results["acms-v2-rig2"][0].decode("ascii"))
    if (v2_rig2_doc.get("schema") != "open-construction-equipment/acms-v2-rig2/1"
            or v2_rig2_doc.get("physicalValidationPerformed") is not False
            or v2_rig2_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig2_doc["testMatrix"]["couponCount"] != 135
            or v2_rig2_doc["dieMechanics"]["springbackBudget"]["status"] != "OPEN_REQUIRES_RIG2_MEASUREMENT"
            or v2_rig2_doc["adjustableWallAndHollowCore"]["splitWedgeAdjustableWall"]["selfLockingSafetyFactor"] <= 1.5
            or not v2_rig2_doc["ewmaClosedLoopTrim"]["adjustableWallMeets0p04PctGate"]):
        raise RuntimeError("acms-v2 rig2 invariants failed")
    v2_rig3_doc = json.loads(dual_results["acms-v2-rig3"][0].decode("ascii"))
    if (v2_rig3_doc.get("schema") != "open-construction-equipment/acms-v2-rig3/1"
            or v2_rig3_doc.get("physicalValidationPerformed") is not False
            or v2_rig3_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig3_doc["testMatrix"]["totalAuditedRecords"] != 78
            or not v2_rig3_doc["benchMechanics"]["allSpanCasesPassBucklingAndSplice"]
            or not v2_rig3_doc["recordAnalysis"]["consecutive50Summary"]["all50TrialsPass"]
            or not v2_rig3_doc["recordAnalysis"]["dualTrackerLossFailClosedCheck"]["testedInRecords"]
            or not v2_rig3_doc["recordAnalysis"]["dualTrackerLossFailClosedCheck"]["failsClosedAsRequired"]
            or not v2_rig3_doc["recordAnalysis"]["allRunsPassAllGates"]):
        raise RuntimeError("acms-v2 rig3 invariants failed")
    v2_rig4_doc = json.loads(dual_results["acms-v2-rig4"][0].decode("ascii"))
    if (v2_rig4_doc.get("schema") != "open-construction-equipment/acms-v2-rig4/1"
            or v2_rig4_doc.get("physicalValidationPerformed") is not False
            or v2_rig4_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig4_doc["testMatrix"]["totalAuditedRecords"] != 33
            or not v2_rig4_doc["benchMechanics"]["outriggerStabilityAndBearing"]["meetsStabilityAndBearingGates"]
            or not v2_rig4_doc["benchMechanics"]["microJetterBranchDrain"]["meetsDrainJetterGates"]
            or not v2_rig4_doc["benchMechanics"]["t10StrandedTowRecovery"]["meetsT10RecoveryGates"]
            or not v2_rig4_doc["recordAnalysis"]["missionSummary"]["allThreeMissionTypesVerified"]
            or not v2_rig4_doc["recordAnalysis"]["allRunsPassAllGates"]):
        raise RuntimeError("acms-v2 rig4 invariants failed")
    v2_rig5_doc = json.loads(dual_results["acms-v2-rig5"][0].decode("ascii"))
    if (v2_rig5_doc.get("schema") != "open-construction-equipment/acms-v2-rig5/1"
            or v2_rig5_doc.get("physicalValidationPerformed") is not False
            or v2_rig5_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig5_doc["testMatrix"]["totalAuditedRecords"] != 22
            or not v2_rig5_doc["benchMechanics"]["coupledPtRockingWall"]["meetsSeismicRockingGates"]
            or not v2_rig5_doc["benchMechanics"]["funicularVaultAndTies"]["meetsVaultAndTieGates"]
            or not v2_rig5_doc["recordAnalysis"]["closedLoopSummary"]["allThreeClosedLoopPhasesVerified"]
            or not v2_rig5_doc["recordAnalysis"]["ptAndZoneFaultFailClosedCheck"]["failsClosedAsRequired"]
            or not v2_rig5_doc["recordAnalysis"]["allRunsPassAllGates"]):
        raise RuntimeError("acms-v2 rig5 invariants failed")
    v2_cells_doc = json.loads(dual_results["acms-v2-cells"][0].decode("ascii"))
    if (v2_cells_doc.get("schema") != "open-construction-equipment/acms-v2-cells/1"
            or v2_cells_doc.get("physicalValidationPerformed") is not False
            or v2_cells_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_cells_doc["testMatrix"]["totalAuditedRecords"] != 26
            or not v2_cells_doc["hubPhysics"]["allVariantsConserveEnergy"]
            or not v2_cells_doc["recordAnalysis"]["cellAuditSummary"]["allFiveCellsVerified"]
            or not v2_cells_doc["recordAnalysis"]["cellAuditSummary"]["allRunsPassAllGates"]
            or not v2_cells_doc["recordAnalysis"]["faultInterlockFailClosedCheck"]["failsClosedAsRequired"]):
        raise RuntimeError("acms-v2 feedstock cells invariants failed")
    v2_rig0_doc = json.loads(dual_results["acms-v2-rig0"][0].decode("ascii"))
    if (v2_rig0_doc.get("schema") != "open-construction-equipment/acms-v2-rig0/1"
            or v2_rig0_doc.get("physicalValidationPerformed") is not False
            or v2_rig0_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_rig0_doc["testMatrix"]["totalAuditedRecords"] != 26
            or not v2_rig0_doc["benchMechanics"]["allSixArchetypesHandledAutonomously"]
            or not v2_rig0_doc["recordAnalysis"]["siteAuditSummary"]["allSixSitesAndFaultsVerified"]
            or not v2_rig0_doc["recordAnalysis"]["siteAuditSummary"]["allRunsPassAllGates"]
            or not v2_rig0_doc["recordAnalysis"]["utilityAndSafetyFaultFailClosedCheck"]["failsClosedAsRequired"]):
        raise RuntimeError("acms-v2 rig0 invariants failed")
    v2_fleet_doc = json.loads(dual_results["acms-v2-fleet"][0].decode("ascii"))
    if (v2_fleet_doc.get("schema") != "open-construction-equipment/acms-v2-fleet-result/1"
            or v2_fleet_doc.get("physicalValidationPerformed") is not False
            or v2_fleet_doc["recordAnalysis"]["dataProvenance"] != "SYNTHETIC_ANALYZER_SELF_TEST_NOT_EVIDENCE"
            or v2_fleet_doc["testMatrix"]["totalAuditedRecords"] != 24
            or not v2_fleet_doc["fleetBootstrapPhysics"]["allAnalyticalGatesPass"]
            or not v2_fleet_doc["recordAnalysis"]["fleetAuditSummary"]["allProfilesAndFaultsVerified"]
            or not v2_fleet_doc["recordAnalysis"]["fleetAuditSummary"]["allRunsPassAllGates"]
            or not v2_fleet_doc["recordAnalysis"]["dispatchSafetyFaultFailClosedCheck"]["failsClosedAsRequired"]):
        raise RuntimeError("acms-v2 fleet bootstrap invariants failed")
    bm_payloads = dual_results["bunker-mining"]
    bm_doc = json.loads(bm_payloads[0].decode("ascii"))
    bm_studio_doc = json.loads(bunker_mining_studio_stdout)
    if (bm_doc != bm_studio_doc
            or bm_doc.get("schema") != "open-construction-equipment/bunker-mining/1"
            or bm_doc.get("status") != "SIMULATED_UNREVIEWED"
            or bm_doc.get("physicalValidationPerformed") is not False
            or bm_doc.get("constructionAuthorized") is not False
            or bm_doc.get("occupancyAuthorized") is not False
            or bm_doc.get("quotesObtained") is not False
            or bm_doc["equipmentAndMaintenance"]["catalogEquipmentTotal"] != 27
            or bm_doc["equipmentAndMaintenance"]["catalogApplicationsTotal"] != 38
            or not bm_doc["equipmentAndMaintenance"]["gapClosures"]["oceExc01DepthGapClosed"]["closed"]
            or not bm_doc["equipmentAndMaintenance"]["gapClosures"]["oceExc01EnergyGapClosed"]["closed"]
            or not bm_doc["equipmentAndMaintenance"]["gapClosures"]["mEarthVsExc01DeepPitContradictionResolved"]["resolved"]):
        raise RuntimeError("bunker-mining suite or studio invariants failed")
    for bm_svg_bytes in bm_payloads[1:]:
        bm_svg_text = bm_svg_bytes.decode("ascii")
        ET.fromstring(bm_svg_text)
    for sc_map in bm_doc["spoilEconomics"]["matrixByScaleAndStrata"].values():
        for combo in sc_map.values():
            if not combo["volumesAndMasses"]["massConserved"]:
                raise RuntimeError("bunker-mining spoil mass conservation failed")
    sr_payloads = dual_results["showroom-export"]
    sr_manifest = json.loads(sr_payloads[-1])
    if (sr_manifest["schema"] != "open-construction-equipment/showroom-export/1"
            or sr_manifest["status"] != "SIMULATED_UNREVIEWED"
            or sr_manifest["external_tool_execution_performed"] is not False
            or len(sr_manifest["artifacts"]) != 15):
        raise RuntimeError("showroom-export manifest failed invariant checks")
    for idx, art in enumerate(sr_manifest["artifacts"]):
        raw = sr_payloads[idx]
        if len(raw) != art["size_bytes"] or hashlib.sha256(raw).hexdigest() != art["sha256"] or not art.get("media_type"):
            raise RuntimeError(f"showroom-export artifact hash/size/media_type mismatch: {art['filename']}")
    from open_construction_equipment.fabrication_readiness import _analyze_wavefront_obj
    sr_obj_metrics = _analyze_wavefront_obj(sr_payloads[0].decode("ascii"))
    if not (sr_obj_metrics["watertight"] and sr_obj_metrics["manifold"] and sr_obj_metrics["outward_wound"] and sr_obj_metrics["signed_volume_m3"] > 0):
        raise RuntimeError("showroom.obj failed watertight/manifold/positive-volume check")
    sr_gltf = json.loads(sr_payloads[3].decode("ascii"))
    if sr_gltf.get("asset", {}).get("version") != "2.0" or not sr_gltf.get("animations"):
        raise RuntimeError("showroom.gltf missing glTF 2.0 version or animation tracks")
    km_doc = json.loads(sr_payloads[4].decode("ascii"))
    if km_doc.get("schema") != "open-construction-equipment/kirimoto-cam-manifest/1" or len(km_doc.get("cam_artifacts", [])) != 4:
        raise RuntimeError("kirimoto_cam_manifest.json missing schema or 4 real CAM artifacts")
    ET.fromstring(sr_payloads[13].decode("ascii"))
    if not sr_payloads[14].decode("ascii").rstrip().endswith("EOF"):
        raise RuntimeError("cam_plate_flat_patterns.dxf missing EOF marker")
    compile(sr_payloads[6].decode("ascii"), "showroom_blender.py", "exec")
    compile(sr_payloads[7].decode("ascii"), "showroom_freecad.py", "exec")
    _log("Deterministic catalog, catalog --kit, AN-MPG-001A (+ alias), and 15-artifact showroom/CAM export: byte-identical & verified")
    print("Generated CAD XML/Python/OpenSCAD checks passed; external tools not executed:", json.dumps(external_tool_report(), sort_keys=True))
    require(run([sys.executable, "firmware/ctl01/run_host_tests.py"]), "firmware host tests")
    require(run([sys.executable, "firmware/acms_v2/run_host_tests.py"]), "ACMS-V2 firmware host tests")
    require(run([sys.executable, "firmware/mpg01/run_host_tests.py"]), "MPG-01 firmware host tests")
    require(run([sys.executable, "tools/wheel_smoke.py"], timeout=240), "offline wheel smoke")
    print(static_openscad_check())
    print("ALL CHECKS PASSED — SIMULATION ONLY; no physical validation performed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"CHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
