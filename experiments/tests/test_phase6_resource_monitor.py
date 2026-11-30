from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_resource_monitor as monitor


def test_snapshot_records_cpu_memory_disk_and_thermal_availability(tmp_path, monkeypatch):
    def fake_output(args):
        if args[0] == "ps":
            return "42.0 1024 00:12 python experiments/phase6_final_replication.py"
        if args[0] == "vm_stat":
            return (
                "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
                "Pages free: 100.\nPages active: 200.\n"
            )
        if args[0] == "df":
            return (
                "Filesystem 1024-blocks Used Available Capacity Mounted on\n"
                "/dev/disk 100000 50000 50000 50% /"
            )
        if args[0] == "pmset":
            return "Note: No thermal warning level has been recorded\n"
        raise AssertionError(args)

    monkeypatch.setattr(monitor, "_command_output", fake_output)
    record = monitor.snapshot(123, tmp_path, "phase6_final_replication.py")
    assert record["running"]
    assert record["cpu_percent"] == 42.0
    assert record["rss_bytes"] == 1024 * 1024
    assert record["virtual_memory_statistics"]["page_size_bytes"] == 16384
    assert record["virtual_memory_statistics"]["counters"]["pages_free"] == 100
    assert record["free_disk_bytes"] == 50000 * 1024
    assert record["temperature_sensor_available"] is False
    assert record["thermal_warning"] is False
    assert record["performance_warning"] is False


def test_snapshot_stops_tracking_if_pid_command_does_not_match(tmp_path, monkeypatch):
    monkeypatch.setattr(
        monitor,
        "_command_output",
        lambda args: "12.0 100 00:01 unrelated_process" if args[0] == "ps" else "",
    )
    record = monitor.snapshot(123, tmp_path, "phase6_final_replication.py")
    assert record["running"] is False
    assert record["stop_reason"] == "pid_command_mismatch"


def test_snapshot_detects_a_reported_thermal_warning(tmp_path, monkeypatch):
    def fake_output(args):
        if args[0] == "ps":
            return "42.0 1024 00:12 python experiments/phase6_final_replication.py"
        if args[0] == "pmset":
            return "Thermal warning level: 2"
        if args[0] == "df":
            return "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/disk 100000 50000 50000 50% /"
        if args[0] == "vm_stat":
            return "Mach Virtual Memory Statistics: (page size of 16384 bytes)"
        raise AssertionError(args)

    monkeypatch.setattr(monitor, "_command_output", fake_output)
    record = monitor.snapshot(123, tmp_path, "phase6_final_replication.py")
    assert record["thermal_warning"] is True
    assert record["performance_warning"] is False
