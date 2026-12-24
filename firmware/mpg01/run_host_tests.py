# SPDX-License-Identifier: Apache-2.0
"""Compile and execute the portable OCE-MPG-01 C++17 safety-interlock host tests."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "builds/firmware"
CXX_FLAGS = (
    "-std=c++17",
    "-Wall",
    "-Wextra",
    "-Wpedantic",
    "-Werror",
    "-Wconversion",
    "-Wsign-conversion",
)


def main() -> int:
    compiler = os.environ.get("CXX", "g++")
    if shutil.which(compiler) is None:
        print(f"ERROR: C++17 compiler not found: {compiler}", file=sys.stderr)
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"mpg01-run-{os.getpid()}-", dir=BUILD) as run_dir:
        run_path = Path(run_dir)
        host_src = Path(__file__).with_name("host_tests.cpp")
        host_bin = run_path / "mpg01_interlock_gate_tests"
        host_cmd = [compiler, *CXX_FLAGS, str(host_src), "-o", str(host_bin)]
        print("+", " ".join(host_cmd))
        subprocess.run(host_cmd, cwd=ROOT, check=True)
        subprocess.run([str(host_bin)], cwd=ROOT, check=True)

        # Also compile parity_driver.cpp under identical strict flags to guarantee zero warnings.
        parity_src = Path(__file__).with_name("parity_driver.cpp")
        parity_bin = run_path / "mpg01_parity_driver"
        parity_cmd = [compiler, *CXX_FLAGS, str(parity_src), "-o", str(parity_bin)]
        print("+", " ".join(parity_cmd))
        subprocess.run(parity_cmd, cwd=ROOT, check=True)

        # Compile and run v2 InterlockGateV2 host tests and compile parity_driver_v2.cpp under identical strict flags.
        host_v2_src = Path(__file__).with_name("host_tests_v2.cpp")
        host_v2_bin = run_path / "mpg01_interlock_gate_v2_tests"
        host_v2_cmd = [compiler, *CXX_FLAGS, str(host_v2_src), "-o", str(host_v2_bin)]
        print("+", " ".join(host_v2_cmd))
        subprocess.run(host_v2_cmd, cwd=ROOT, check=True)
        subprocess.run([str(host_v2_bin)], cwd=ROOT, check=True)

        parity_v2_src = Path(__file__).with_name("parity_driver_v2.cpp")
        parity_v2_bin = run_path / "mpg01_parity_driver_v2"
        parity_v2_cmd = [compiler, *CXX_FLAGS, str(parity_v2_src), "-o", str(parity_v2_bin)]
        print("+", " ".join(parity_v2_cmd))
        subprocess.run(parity_v2_cmd, cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from exc
