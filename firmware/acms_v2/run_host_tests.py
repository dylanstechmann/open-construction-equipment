# SPDX-License-Identifier: Apache-2.0
"""Compile and execute the portable ACMS-V2 C++17 host tests (safety-impedance gate, Rigs 0-5, Stage 1-3 Cells, and Fleet Swarm)."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "builds/firmware"
SUITES = (
    ("acms_v2_safety_impedance_gate_tests", "test_safety_impedance_gate.cpp"),
    ("acms_v2_rig0_mearth_site_prep_tests", "test_rig0_mearth_site_prep.cpp"),
    ("acms_v2_rig2_press_cycle_tests", "test_rig2_press_cycle.cpp"),
    ("acms_v2_rig1_blind_mate_bench_tests", "test_rig1_blind_mate_bench.cpp"),
    ("acms_v2_rig3_truss_placement_tests", "test_rig3_truss_placement.cpp"),
    ("acms_v2_rig4_spine_maintenance_tests", "test_rig4_spine_maintenance.cpp"),
    ("acms_v2_rig5_room_closed_loop_tests", "test_rig5_room_closed_loop.cpp"),
    ("acms_v2_feedstock_cell_interlock_tests", "test_feedstock_cell_interlock.cpp"),
    ("acms_v2_fleet_swarm_coordinator_tests", "test_fleet_swarm_coordinator.cpp"),
)


def main() -> int:
    compiler = os.environ.get("CXX", "g++")
    if shutil.which(compiler) is None:
        print(f"ERROR: C++17 compiler not found: {compiler}", file=sys.stderr)
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"run-{os.getpid()}-", dir=BUILD) as run_dir:
        run_path = Path(run_dir)
        for binary_name, source_name in SUITES:
            source = Path(__file__).with_name(source_name)
            binary = run_path / binary_name
            command = [
                compiler, "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                "-Wconversion", "-Wsign-conversion", str(source), "-o", str(binary),
            ]
            print("+", " ".join(command))
            subprocess.run(command, cwd=ROOT, check=True)
            subprocess.run([str(binary)], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from exc
