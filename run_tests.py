"""
Config-driven pytest runner for the HTTP API project.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

from core import config


ROOT = Path(__file__).resolve().parent
PYTEST_TEMP_ROOT = ROOT / ".pytest-tmp"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run HTTP API tests with config-driven parallelism.")
    parser.add_argument("--config", default=None, help="Configuration file path")
    parser.add_argument("--workers", type=int, default=None, help="Parallel worker count")
    parser.add_argument("--dist-mode", default=None, help="xdist distribution mode")
    parser.add_argument("--default-kernel-version", default=None, help="Default kernel version used for successful env creation cases")
    parser.add_argument("--request-timeout-seconds", type=int, default=None, help="HTTP request timeout")
    parser.add_argument("--retry-times", type=int, default=None, help="Retry count for rate limiting")
    parser.add_argument("--retry-interval-seconds", type=int, default=None, help="Retry interval in seconds")
    parser.add_argument("--serial-marker", default=None, help="Marker used for serial tests")
    parser.add_argument("pytest_args", nargs="*", help="Additional pytest args passed through")
    return parser.parse_args()


def make_overrides(args: argparse.Namespace) -> dict:
    return config._make_overrides(
        request_timeout_seconds=args.request_timeout_seconds,
        retry_times=args.retry_times,
        retry_interval_seconds=args.retry_interval_seconds,
        workers=args.workers,
        dist_mode=args.dist_mode,
        serial_marker=args.serial_marker,
        default_kernel_version=args.default_kernel_version,
    )


def clean_results_dir():
    results_dir = ROOT / config.get("report", "results_dir", default="reports/allure-results")
    if results_dir.exists():
        shutil.rmtree(results_dir)


def build_base_temp_dir() -> Path:
    PYTEST_TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    return PYTEST_TEMP_ROOT / f"run-{int(time.time() * 1000)}"


def base_pytest_cmd(args: argparse.Namespace) -> list[str]:
    cmd = [sys.executable, "-m", "pytest"]
    if args.config:
        cmd += ["--config", args.config]
    if args.request_timeout_seconds is not None:
        cmd += ["--request-timeout-seconds", str(args.request_timeout_seconds)]
    if args.retry_times is not None:
        cmd += ["--retry-times", str(args.retry_times)]
    if args.retry_interval_seconds is not None:
        cmd += ["--retry-interval-seconds", str(args.retry_interval_seconds)]
    if args.default_kernel_version is not None:
        cmd += ["--default-kernel-version", str(args.default_kernel_version)]
    if args.serial_marker is not None:
        cmd += ["--serial-marker", args.serial_marker]
    cmd.extend(args.pytest_args)
    return cmd


def run_phase(name: str, cmd: list[str]) -> int:
    print(f"[Run Phase] {name}")
    print(" ".join(cmd))
    completed = subprocess.run(cmd, cwd=ROOT)
    if completed.returncode == 5:
        print(f"[Run Phase] {name}: no tests collected, skip")
        return 0
    return completed.returncode


def main() -> int:
    args = parse_args()
    config.load(args.config, overrides=make_overrides(args))

    if config.get("execution", "clean_report_dir", default=True):
        clean_results_dir()

    workers = max(1, int(config.get("execution", "workers", default=1)))
    dist_mode = config.get("execution", "dist_mode", default="loadscope")
    serial_marker = config.get("execution", "serial_marker", default="serial")
    run_serial_after_parallel = bool(config.get("execution", "run_serial_after_parallel", default=True))
    base_temp_dir = build_base_temp_dir() if workers > 1 else None

    common = base_pytest_cmd(args)
    phase_codes: list[int] = []

    if run_serial_after_parallel:
        non_serial_cmd = common + ["-m", f"not {serial_marker}"]
        if workers > 1:
            non_serial_cmd += ["-n", str(workers), "--dist", dist_mode, "--basetemp", str(base_temp_dir)]
        phase_codes.append(run_phase("parallel-tests", non_serial_cmd))

        serial_cmd = common + ["-m", serial_marker]
        phase_codes.append(run_phase("serial-tests", serial_cmd))
    else:
        full_cmd = common
        if workers > 1:
            full_cmd += ["-n", str(workers), "--dist", dist_mode, "--basetemp", str(base_temp_dir)]
        phase_codes.append(run_phase("all-tests", full_cmd))

    return 1 if any(code != 0 for code in phase_codes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
