from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MIN_FREE_DISK_BYTES = 5 * 1024**3


def _command_output(args: list[str]) -> str:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return f"unavailable: {result.stderr.strip() or result.returncode}"
    return result.stdout.strip()


def _vm_stat() -> dict[str, Any]:
    output = _command_output(["vm_stat"])
    if output.startswith("unavailable:"):
        return {}
    first_line, *lines = output.splitlines()
    try:
        page_size = int(first_line.split("page size of ", 1)[1].split()[0].replace(",", ""))
    except (IndexError, ValueError):
        return {}
    counters: dict[str, int] = {}
    for line in lines:
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        digits = "".join(character for character in value if character.isdigit())
        if digits:
            counters[name.strip().lower().replace(" ", "_").strip('"')] = int(digits)
    return {"page_size_bytes": page_size, "counters": counters}


def _disk_free_bytes(path: Path) -> int | None:
    output = _command_output(["df", "-k", str(path)])
    if output.startswith("unavailable:"):
        return None
    lines = output.splitlines()
    if len(lines) < 2:
        return None
    columns = lines[-1].split()
    try:
        return int(columns[3]) * 1024
    except (IndexError, ValueError):
        return None


def snapshot(pid: int, disk_path: Path, expected_command: str) -> dict[str, Any]:
    process_output = _command_output([
        "ps", "-p", str(pid), "-o", "%cpu=,rss=,etime=,command="
    ])
    if process_output.startswith("unavailable:") or not process_output:
        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pid": pid,
            "running": False,
            "stop_reason": "process_not_found",
        }
    columns = process_output.split(None, 3)
    if len(columns) < 4 or expected_command not in columns[3]:
        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "pid": pid,
            "running": False,
            "stop_reason": "pid_command_mismatch",
        }
    thermal = _command_output(["pmset", "-g", "therm"])
    thermal_lines = thermal.lower().splitlines()
    thermal_warning = any(
        "thermal warning" in line and "no thermal warning" not in line
        for line in thermal_lines
    )
    performance_warning = any(
        "performance warning" in line and "no performance warning" not in line
        for line in thermal_lines
    )
    free_disk = _disk_free_bytes(disk_path)
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pid": pid,
        "running": True,
        "cpu_percent": float(columns[0]),
        "rss_bytes": int(columns[1]) * 1024,
        "elapsed": columns[2],
        "virtual_memory_statistics": _vm_stat(),
        "free_disk_bytes": free_disk,
        "disk_warning": free_disk is not None and free_disk < MIN_FREE_DISK_BYTES,
        "thermal_status": thermal,
        "thermal_warning": thermal_warning,
        "performance_warning": performance_warning,
        "temperature_sensor_available": False,
    }


def monitor(
    pid: int,
    output_path: Path,
    disk_path: Path,
    interval_seconds: int,
    expected_command: str,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as stream:
        while True:
            record = snapshot(pid, disk_path, expected_command)
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
            print(json.dumps(record, sort_keys=True), flush=True)
            if not record["running"]:
                break
            if (
                record.get("disk_warning")
                or record.get("thermal_warning")
                or record.get("performance_warning")
            ):
                os.kill(pid, signal.SIGTERM)
                warning_record = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "pid": pid,
                    "running": True,
                    "stop_requested": "resource_warning",
                }
                stream.write(json.dumps(warning_record, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                break
            time.sleep(interval_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor a Phase 6 experiment process.")
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--disk-path", type=Path, required=True)
    parser.add_argument("--interval-seconds", type=int, default=300)
    parser.add_argument(
        "--expected-command",
        default="phase6_final_replication.py",
    )
    args = parser.parse_args()
    if args.pid <= 0 or args.interval_seconds < 1:
        raise ValueError("PID and interval must be positive.")
    monitor(args.pid, args.output, args.disk_path, args.interval_seconds, args.expected_command)


if __name__ == "__main__":
    main()
