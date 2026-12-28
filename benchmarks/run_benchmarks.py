"""Benchmark runner for Chiro V1."""
import subprocess
import sys


def main() -> None:
    print("=== Running Chiro Benchmarks ===")
    cmd = [sys.executable, "-m", "pytest", "benchmarks", "-v"]
    res = subprocess.run(cmd)
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
