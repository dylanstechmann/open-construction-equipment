# SPDX-License-Identifier: Apache-2.0
"""Compile and execute the portable ACMS-V2 C++17 host tests (safety-impedance gate, Rig 1 bench, and Rig 2 press cycle)."""

from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "builds/firmware"
SUITES = (
    ("acms_v2_safety_impedance_gate_tests", "test_safety_impedance_gate.cpp"),
    ("acms_v2_rig2_press_cycle_tests", "test_rig2_press_cycle.cpp"),
    ("acms_v2_rig1_blind_mate_bench_tests", "test_rig1_blind_mate_bench.cpp"),
)


def main() -> int:
    compiler = os.environ.get("CXX", "g++")
    if shutil.which(compiler) is None:
        print(f"ERROR: C++17 compiler not found: {compiler}", file=sys.stderr)
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    for binary_name, source_name in SUITES:
        source = Path(__file__).with_name(source_name)
        binary = BUILD / binary_name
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
