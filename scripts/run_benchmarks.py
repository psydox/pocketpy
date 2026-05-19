from __future__ import annotations

import argparse
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def run_command(command: list[str], cwd: Path) -> tuple[float, subprocess.CompletedProcess[str]]:
    start = time.perf_counter()
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    elapsed = time.perf_counter() - start
    return elapsed, completed


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    benchmarks_dir = repo_root / "benchmarks"
    pkpy_exe = repo_root / ("main.exe" if sys.platform == "win32" else "main")

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default=str(benchmarks_dir / f"benchmark_results_{datetime.now().date().isoformat()}.txt"),
    )
    parser.add_argument(
        "--cpython",
        default=sys.executable,
        help="Path to the CPython executable used for the reference run.",
    )
    args = parser.parse_args()

    if not pkpy_exe.exists():
        raise FileNotFoundError(f"pocketpy executable not found: {pkpy_exe}")

    report_lines: list[str] = []
    cpython_exe = Path(args.cpython)
    if not cpython_exe.exists():
        raise FileNotFoundError(f"CPython executable not found: {cpython_exe}")

    version_completed = subprocess.run(
        [str(cpython_exe), "--version"],
        cwd=repo_root,
        text=True,
        capture_output=True,
    )
    if version_completed.returncode != 0:
        raise RuntimeError(version_completed.stderr.strip() or "Failed to query CPython version")

    cpython_version = (version_completed.stdout or version_completed.stderr).strip()

    report_lines.append(f"CPython: {cpython_version}")
    report_lines.append(f"System: {'64-bit' if sys.maxsize > 2**32 else '32-bit'}")
    report_lines.append(f"Platform: {platform.platform()}")
    report_lines.append("Testing directory: benchmarks/")

    benchmark_files = sorted(p for p in benchmarks_dir.iterdir() if p.suffix == ".py")
    for benchmark_file in benchmark_files:
        rel_path = benchmark_file.relative_to(repo_root).as_posix()
        report_lines.append(f"> {rel_path}")

        cpython_elapsed, cpython_completed = run_command([str(cpython_exe), str(benchmark_file)], repo_root)
        if cpython_completed.returncode != 0:
            report_lines.append(f"  cpython failed with exit code {cpython_completed.returncode}")
            if cpython_completed.stdout:
                report_lines.append("  [cpython stdout]")
                report_lines.extend(f"    {line}" for line in cpython_completed.stdout.splitlines())
            if cpython_completed.stderr:
                report_lines.append("  [cpython stderr]")
                report_lines.extend(f"    {line}" for line in cpython_completed.stderr.splitlines())
            continue

        pocketpy_elapsed, pocketpy_completed = run_command([str(pkpy_exe), str(benchmark_file)], repo_root)
        if pocketpy_completed.returncode != 0:
            report_lines.append(f"  pocketpy failed with exit code {pocketpy_completed.returncode}")
            if pocketpy_completed.stdout:
                report_lines.append("  [pocketpy stdout]")
                report_lines.extend(f"    {line}" for line in pocketpy_completed.stdout.splitlines())
            if pocketpy_completed.stderr:
                report_lines.append("  [pocketpy stderr]")
                report_lines.extend(f"    {line}" for line in pocketpy_completed.stderr.splitlines())
            continue

        ratio = (pocketpy_elapsed / cpython_elapsed * 100) if cpython_elapsed else 0.0
        report_lines.append(f"  cpython:  {cpython_elapsed:.6f}s (100%)")
        report_lines.append(f"  pocketpy: {pocketpy_elapsed:.6f}s ({ratio:.2f}%)")

    report_lines.append("ALL BENCHMARKS COMPLETED")
    output_path = Path(args.output)
    output_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())