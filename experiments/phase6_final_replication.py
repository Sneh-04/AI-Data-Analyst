from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import scipy
import sklearn

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ml-service"))
sys.path.insert(0, str(ROOT))

import downstream_evaluation as downstream
from datasets.registry import CACHE_DIR as SOURCE_CACHE_DIR
from datasets.registry import DATASETS, MANIFEST_PATH, METADATA_DIR

PHASE5_ROOT = ROOT / "results" / "phase5_part2" / "downstream_evaluation_20261112T100259.626626Z"
CLOSURE_ROOT = ROOT / "results" / "phase6_final_closure_20261114"
PROTOCOL_PATH = CLOSURE_ROOT / "replication_protocol.md"
OUTPUT_ROOT = CLOSURE_ROOT / "independent_replication"
CACHE_ROOT = Path.home() / ".cache" / "ai-data-analyst-phase6-final-v1"
CACHE_DIR = CACHE_ROOT / "cache"
SEEDS = tuple(range(13, 21))
MECHANISMS = ("MCAR", "MAR", "MNAR")
RATES = (0.1, 0.2, 0.3, 0.4, 0.5)
DATASET_NAMES = tuple(json.loads((PHASE5_ROOT / "config.json").read_text())["datasets"])
METHODS = tuple(downstream.CLASSIFICATION_METHODS)
CLASSIFICATION_MODELS = tuple(downstream.CLASSIFICATION_MODELS)
REGRESSION_MODELS = tuple(downstream.REGRESSION_MODELS)
SOURCE_FILES = (
    Path(__file__),
    ROOT / "downstream_evaluation.py",
    ROOT / "benchmark_config.py",
    ROOT / "common.py",
    ROOT / "datasets" / "registry.py",
    ROOT / "run_real_datasets.py",
    ROOT / "phase4_part2_methods.py",
    ROOT.parent / "ml-service" / "app" / "services" / "imputation_config.py",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _source_hashes() -> dict[str, str]:
    return {
        path.relative_to(ROOT.parent).as_posix(): _sha256(path)
        for path in SOURCE_FILES
    }


def _safe_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _safe_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(item) for item in value]
    if isinstance(value, np.generic):
        return _safe_json(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    _atomic_bytes(path, (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def _atomic_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as stream:
            temporary_path = Path(stream.name)
            frame.to_csv(stream, index=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def prepare_isolated_cache(cache_root: Path = CACHE_ROOT) -> Path:
    cache_dir = cache_root / "cache"
    if cache_dir.resolve() == SOURCE_CACHE_DIR.resolve():
        raise ValueError("Replication cache must not point at the repository dataset cache.")
    cache_dir.mkdir(parents=True, exist_ok=True)
    feature_cache = cache_dir / "feature_metadata"
    feature_cache.mkdir(parents=True, exist_ok=True)
    isolated_manifest = cache_root / "manifest.json"
    if not isolated_manifest.exists():
        shutil.copy2(MANIFEST_PATH, isolated_manifest)

    manifest = json.loads(isolated_manifest.read_text(encoding="utf-8"))
    for name, spec in DATASETS.items():
        record = manifest.get(name)
        if not isinstance(record, dict):
            continue
        filename = record.get("cached_file")
        expected_digest = record.get("sha256")
        if filename and expected_digest:
            source = SOURCE_CACHE_DIR / filename
            target = cache_dir / filename
            if source.is_file() and not target.exists():
                if _sha256(source) != expected_digest:
                    raise ValueError(f"Source dataset cache hash mismatch for {name}.")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            if target.is_file() and _sha256(target) != expected_digest:
                raise ValueError(f"Isolated dataset cache hash mismatch for {name}.")

        metadata_name = record.get("feature_metadata_cache_file")
        metadata_digest = record.get("feature_metadata_cache_sha256")
        if metadata_name and metadata_digest:
            source_metadata = METADATA_DIR / Path(metadata_name).name
            target_metadata = feature_cache / Path(metadata_name).name
            if source_metadata.is_file() and not target_metadata.exists():
                if _sha256(source_metadata) != metadata_digest:
                    raise ValueError(f"Source feature metadata hash mismatch for {name}.")
                shutil.copy2(source_metadata, target_metadata)
            if target_metadata.is_file() and _sha256(target_metadata) != metadata_digest:
                raise ValueError(f"Isolated feature metadata hash mismatch for {name}.")
    return cache_dir


def _condition_key(row: dict[str, Any]) -> tuple[str, str, float, int]:
    return (
        str(row["dataset"]),
        str(row["mechanism"]),
        round(float(row["missing_rate"]), 8),
        int(row["seed"]),
    )


def _result_key(row: dict[str, Any]) -> tuple[str, str, float, int, str, str]:
    dataset, mechanism, rate, seed = _condition_key(row)
    return dataset, mechanism, rate, seed, str(row["method"]), str(row["model"])


def _validate_condition_rows(rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError("Cannot checkpoint an empty condition.")
    keys = [_result_key(row) for row in rows]
    if len(set(keys)) != len(keys):
        raise ValueError(f"Duplicate result key in condition {_condition_key(rows[0])}.")
    condition = {_condition_key(row) for row in rows}
    if len(condition) != 1:
        raise ValueError("A condition checkpoint contains mixed condition keys.")
    task = str(rows[0]["task_type"])
    methods = METHODS
    models = CLASSIFICATION_MODELS if task == "classification" else REGRESSION_MODELS
    expected = {(method, model) for method in methods for model in models}
    observed = {(str(row["method"]), str(row["model"])) for row in rows}
    if observed != expected:
        raise ValueError(
            f"Condition {_condition_key(rows[0])} has incomplete method/model keys: "
            f"missing={sorted(expected - observed)}, unexpected={sorted(observed - expected)}."
        )
    for field in ("train_mask_sha256", "test_mask_sha256", "train_mask_seed",
                  "test_mask_seed", "imputation_seed", "downstream_seed"):
        values = {row.get(field) for row in rows}
        if len(values) != 1:
            raise ValueError(f"Condition {_condition_key(rows[0])} has inconsistent {field}.")


def _append_checkpoint(path: Path, record: dict[str, Any]) -> None:
    payload = (json.dumps(_safe_json(record), sort_keys=True, allow_nan=False) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def _load_checkpoint(path: Path, fingerprint: str) -> dict[tuple[str, str, float, int], dict[str, Any]]:
    if not path.exists():
        return {}
    payload = path.read_bytes()
    if payload and not payload.endswith(b"\n"):
        final_newline = payload.rfind(b"\n")
        with path.open("r+b") as stream:
            stream.truncate(final_newline + 1 if final_newline >= 0 else 0)
            stream.flush()
            os.fsync(stream.fileno())
        payload = payload[: final_newline + 1] if final_newline >= 0 else b""
    records: dict[tuple[str, str, float, int], dict[str, Any]] = {}
    for line_number, line in enumerate(payload.splitlines(), start=1):
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("fingerprint") != fingerprint:
            raise ValueError("Checkpoint fingerprint differs from the frozen design or source.")
        rows = record.get("rows")
        if not isinstance(rows, list):
            raise ValueError(f"Checkpoint record {line_number} has no result rows.")
        _validate_condition_rows(rows)
        key = _condition_key(rows[0])
        if key in records:
            raise ValueError(f"Duplicate condition checkpoint: {key}.")
        if any(_condition_key(row) != key for row in rows):
            raise ValueError(f"Checkpoint record {line_number} has mixed keys.")
        records[key] = record
    return records


def _load_checkpoint_readonly(
    path: Path,
    fingerprint: str,
) -> tuple[dict[tuple[str, str, float, int], dict[str, Any]], int]:
    if not path.exists():
        return {}, 0
    payload = path.read_bytes()
    complete_end = payload.rfind(b"\n") + 1
    complete_payload = payload[:complete_end] if complete_end else b""
    incomplete_tail_bytes = len(payload) - complete_end
    records: dict[tuple[str, str, float, int], dict[str, Any]] = {}
    for line_number, line in enumerate(complete_payload.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Corrupt checkpoint record at line {line_number} in {path}.") from error
        if record.get("fingerprint") != fingerprint:
            raise ValueError("Source checkpoint fingerprint differs from its saved run configuration.")
        rows = record.get("rows")
        if not isinstance(rows, list):
            raise ValueError(f"Checkpoint record {line_number} has no result rows.")
        _validate_condition_rows(rows)
        key = _condition_key(rows[0])
        if key in records:
            raise ValueError(f"Duplicate source condition checkpoint: {key}.")
        if any(_condition_key(row) != key for row in rows):
            raise ValueError(f"Checkpoint record {line_number} has mixed condition keys.")
        records[key] = record
    return records, incomplete_tail_bytes


def _import_eligible_checkpoint_records(
    source_dir: Path,
    destination_path: Path,
    destination_fingerprint: str,
    destination_conditions: Iterable[tuple[str, str, float, int]],
    destination_design: dict[str, Any],
) -> dict[str, Any]:
    source_dir = source_dir.resolve()
    source_config_path = source_dir / "replication_config.json"
    source_checkpoint_path = source_dir / "replication_checkpoint.jsonl"
    if not source_config_path.is_file() or not source_checkpoint_path.is_file():
        raise FileNotFoundError("Checkpoint reuse requires a source run configuration and checkpoint.")
    source_config = json.loads(source_config_path.read_text(encoding="utf-8"))
    source_design = source_config.get("design", {})
    expected_source_design = {
        "datasets": list(DATASET_NAMES),
        "mechanisms": list(MECHANISMS),
        "rates": list(RATES),
        "seeds": list(SEEDS),
        "label": "independent_replication",
    }
    if source_design != expected_source_design:
        raise ValueError("Checkpoint source is not the original full five-rate replication design.")
    for key in ("datasets", "mechanisms", "seeds"):
        if destination_design.get(key) != source_design.get(key):
            raise ValueError(f"Reduced design changed the checkpoint source's {key}.")
    if not set(destination_design.get("rates", [])).issubset(set(source_design["rates"])):
        raise ValueError("Reduced rate grid contains a rate absent from the source checkpoint.")
    source_phase5_hashes = {
        "phase5_config_sha256": _sha256(PHASE5_ROOT / "config.json"),
        "phase5_classification_sha256": _sha256(PHASE5_ROOT / "classification_results.csv"),
        "phase5_regression_sha256": _sha256(PHASE5_ROOT / "regression_results.csv"),
    }
    for key, current_hash in source_phase5_hashes.items():
        if source_config.get(key) != current_hash:
            raise ValueError(f"Historical Phase 5 source hash changed: {key}.")
    current_sources = _source_hashes()
    source_sources = source_config.get("source_sha256", {})
    for name, current_hash in current_sources.items():
        if name == "experiments/phase6_final_replication.py":
            continue
        if source_sources.get(name) != current_hash:
            raise ValueError(f"Non-runner source differs from the original checkpoint: {name}.")

    source_records, incomplete_tail_bytes = _load_checkpoint_readonly(
        source_checkpoint_path, str(source_config["fingerprint"])
    )
    source_condition_set = set(
        _planned_conditions(
            source_design["datasets"],
            source_design["mechanisms"],
            source_design["rates"],
            source_design["seeds"],
        )
    )
    if set(source_records).difference(source_condition_set):
        raise ValueError("Source checkpoint contains conditions outside its saved full-grid design.")
    destination_condition_set = set(destination_conditions)
    if destination_condition_set.difference(source_condition_set):
        raise ValueError("Reduced design contains conditions outside the original full grid.")
    reusable = {
        key: record for key, record in source_records.items()
        if key in destination_condition_set
    }
    excluded = sorted(set(source_records).difference(destination_condition_set))
    for key in sorted(reusable):
        record = dict(reusable[key])
        record["fingerprint"] = destination_fingerprint
        _append_checkpoint(destination_path, record)
    return {
        "source_directory": str(source_dir),
        "source_fingerprint": source_config["fingerprint"],
        "source_config_sha256": _sha256(source_config_path),
        "source_checkpoint_sha256": _sha256(source_checkpoint_path),
        "source_checkpoint_records": len(source_records),
        "reused_condition_count": len(reusable),
        "reused_conditions": [list(key) for key in sorted(reusable)],
        "excluded_out_of_scope_count": len(excluded),
        "excluded_out_of_scope_conditions": [list(key) for key in excluded],
        "incomplete_tail_bytes_ignored": incomplete_tail_bytes,
        "source_runner_sha256": source_sources.get("experiments/phase6_final_replication.py"),
        "destination_runner_sha256": current_sources.get("experiments/phase6_final_replication.py"),
        "note": (
            "Source checkpoint was read without modification. Eligible complete records were "
            "copied to a new checkpoint with the reduced-design fingerprint."
        ),
    }


def _expected_pairs(task: str) -> set[tuple[str, str]]:
    models = CLASSIFICATION_MODELS if task == "classification" else REGRESSION_MODELS
    return {(method, model) for method in METHODS for model in models}


def _missing_result_rows(
    conditions: Iterable[tuple[str, str, float, int]],
    completed: dict[tuple[str, str, float, int], dict[str, Any]],
    reasons: dict[str, str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dataset, mechanism, rate, seed in conditions:
        key = (dataset, mechanism, rate, seed)
        if key in completed:
            continue
        task = DATASETS[dataset].task_type
        for method, model in sorted(_expected_pairs(task)):
            rows.append({
                "dataset": dataset,
                "task_type": task,
                "mechanism": mechanism,
                "missing_rate": rate,
                "seed": seed,
                "method": method,
                "model": model,
                "status": "failed",
                "failure_reason": reasons.get(dataset, "condition_not_completed"),
            })
    return rows


def _phase5_source_parity(
    replication_rows: pd.DataFrame,
    historical_rows: pd.DataFrame,
    condition: tuple[str, str, float, int],
) -> tuple[pd.DataFrame, dict[str, float]]:
    dataset, mechanism, rate, seed = condition
    current = replication_rows[
        (replication_rows["dataset"] == dataset)
        & (replication_rows["mechanism"] == mechanism)
        & (replication_rows["missing_rate"] == rate)
        & (replication_rows["seed"] == seed)
    ]
    historical = historical_rows[
        (historical_rows["dataset"] == dataset)
        & (historical_rows["mechanism"] == mechanism)
        & (historical_rows["missing_rate"] == rate)
        & (historical_rows["seed"] == seed)
    ]
    merged = current.merge(
        historical,
        on=["dataset", "mechanism", "missing_rate", "seed", "method", "model"],
        suffixes=("_new", "_phase5"),
        validate="one_to_one",
    )
    task = str(current["task_type"].iloc[0]) if not current.empty else ""
    metrics = (
        ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc")
        if task == "classification"
        else ("mae", "rmse", "r2")
    )
    differences: dict[str, float] = {}
    for metric in metrics:
        new_column = f"{metric}_new"
        old_column = f"{metric}_phase5"
        if new_column not in merged or old_column not in merged:
            continue
        left = pd.to_numeric(merged[new_column], errors="coerce")
        right = pd.to_numeric(merged[old_column], errors="coerce")
        valid = left.notna() & right.notna()
        if valid.any():
            differences[metric] = float(np.max(np.abs(left[valid] - right[valid])))
    maximum = max(differences.values(), default=float("nan"))
    merged["parity_max_abs_difference"] = maximum
    return merged, differences


def _planned_conditions(
    datasets: Iterable[str],
    mechanisms: Iterable[str],
    rates: Iterable[float],
    seeds: Iterable[int],
) -> list[tuple[str, str, float, int]]:
    return [
        (dataset, mechanism, float(rate), int(seed))
        for dataset in datasets
        for mechanism in mechanisms
        for rate in rates
        for seed in seeds
    ]


def _fingerprint(
    *,
    datasets: Iterable[str] = DATASET_NAMES,
    mechanisms: Iterable[str] = MECHANISMS,
    rates: Iterable[float] = RATES,
    seeds: Iterable[int] = SEEDS,
) -> tuple[str, dict[str, str]]:
    source_hashes = _source_hashes()
    payload = {
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "phase5_config_sha256": _sha256(PHASE5_ROOT / "config.json"),
        "phase5_classification_sha256": _sha256(PHASE5_ROOT / "classification_results.csv"),
        "phase5_regression_sha256": _sha256(PHASE5_ROOT / "regression_results.csv"),
        "source_sha256": source_hashes,
        "datasets": list(datasets),
        "methods": list(METHODS),
        "classification_models": list(CLASSIFICATION_MODELS),
        "regression_models": list(REGRESSION_MODELS),
        "mechanisms": list(mechanisms),
        "rates": [float(rate) for rate in rates],
        "seeds": [int(seed) for seed in seeds],
        "n_imputations": 2,
    }
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return fingerprint, source_hashes


def _write_snapshot(run_dir: Path, raw: pd.DataFrame, failures: pd.DataFrame,
                    status: dict[str, Any]) -> None:
    _atomic_csv(run_dir / "raw_replication_results.csv", raw)
    _atomic_csv(run_dir / "failure_records.csv", failures)
    _atomic_json(run_dir / "run_status.json", status)


def run_replication(
    *,
    datasets: Iterable[str],
    mechanisms: Iterable[str],
    rates: Iterable[float],
    seeds: Iterable[int],
    output_parent: Path,
    label: str,
    resume_dir: Path | None = None,
    reuse_checkpoint_dir: Path | None = None,
) -> Path:
    selected_datasets = tuple(datasets)
    selected_mechanisms = tuple(mechanisms)
    selected_rates = tuple(float(rate) for rate in rates)
    selected_seeds = tuple(int(seed) for seed in seeds)
    for dataset in selected_datasets:
        if dataset not in DATASETS:
            raise ValueError(f"Unknown dataset: {dataset}")
    if not selected_seeds or len(selected_seeds) != len(set(selected_seeds)):
        raise ValueError("Seeds must be nonempty and unique.")
    if any(seed not in SEEDS for seed in selected_seeds) and label != "phase5-source-parity":
        raise ValueError("Independent replication seed must be in the predeclared 13–20 list.")

    cache_dir = prepare_isolated_cache()
    downstream.CACHE_DIR = cache_dir
    fingerprint, source_hashes = _fingerprint(
        datasets=selected_datasets,
        mechanisms=selected_mechanisms,
        rates=selected_rates,
        seeds=selected_seeds,
    )
    conditions = _planned_conditions(
        selected_datasets, selected_mechanisms, selected_rates, selected_seeds
    )
    condition_set = set(conditions)
    if len(condition_set) != len(conditions):
        raise ValueError("Planned condition grid contains duplicate condition keys.")
    if resume_dir is not None and reuse_checkpoint_dir is not None:
        raise ValueError("Checkpoint reuse is only permitted when creating a new reduced run.")
    checkpoint_reuse: dict[str, Any] | None = None
    if resume_dir is not None:
        run_dir = resume_dir.resolve()
        if not run_dir.is_dir():
            raise ValueError(f"Resume directory does not exist: {run_dir}")
        config = json.loads((run_dir / "replication_config.json").read_text())
        if config["fingerprint"] != fingerprint:
            raise ValueError("Cannot resume: replication fingerprint has changed.")
        if config["design"] != {
            "datasets": list(selected_datasets),
            "mechanisms": list(selected_mechanisms),
            "rates": list(selected_rates),
            "seeds": list(selected_seeds),
            "label": label,
        }:
            raise ValueError("Cannot resume with a different dataset/condition/seed design.")
    else:
        run_dir = output_parent / f"{label}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        run_dir.mkdir(parents=True, exist_ok=False)
        config = {
            "phase": "Phase 6 independent replication",
            "protocol": str(PROTOCOL_PATH.relative_to(ROOT)),
            "protocol_sha256": _sha256(PROTOCOL_PATH),
            "fingerprint": fingerprint,
            "design": {
                "datasets": list(selected_datasets),
                "mechanisms": list(selected_mechanisms),
                "rates": list(selected_rates),
                "seeds": list(selected_seeds),
                "label": label,
            },
            "n_imputations": 2,
            "methods": list(METHODS),
            "classification_models": list(CLASSIFICATION_MODELS),
            "regression_models": list(REGRESSION_MODELS),
            "source_sha256": source_hashes,
            "phase5_config_sha256": _sha256(PHASE5_ROOT / "config.json"),
            "phase5_classification_sha256": _sha256(PHASE5_ROOT / "classification_results.csv"),
            "phase5_regression_sha256": _sha256(PHASE5_ROOT / "regression_results.csv"),
            "phase5_legacy_source_provenance": json.loads(
                (PHASE5_ROOT / "config.json").read_text()
            )["source_provenance"],
            "git_provenance": downstream._source_provenance(),
            "dataset_cache_root": str(CACHE_ROOT),
            "dataset_manifest_sha256_at_start": _sha256(CACHE_ROOT / "manifest.json"),
            "software_versions": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": scipy.__version__,
                "scikit_learn": sklearn.__version__,
            },
            "created_at_utc": _timestamp(),
        }
        _atomic_json(run_dir / "replication_config.json", config)
        if reuse_checkpoint_dir is not None:
            checkpoint_reuse = _import_eligible_checkpoint_records(
                reuse_checkpoint_dir,
                run_dir / "replication_checkpoint.jsonl",
                fingerprint,
                conditions,
                config["design"],
            )
            config["checkpoint_reuse"] = checkpoint_reuse
            _atomic_json(run_dir / "replication_config.json", config)

    checkpoint_path = run_dir / "replication_checkpoint.jsonl"
    completed = _load_checkpoint(checkpoint_path, fingerprint)
    unexpected = set(completed).difference(condition_set)
    if unexpected:
        raise ValueError(f"Checkpoint has conditions outside the requested grid: {sorted(unexpected)}.")

    run_started = time.perf_counter()
    dataset_errors: dict[str, str] = {}
    for dataset in selected_datasets:
        dataset_conditions = [key for key in conditions if key[0] == dataset]
        pending = [key for key in dataset_conditions if key not in completed]
        if not pending:
            continue
        try:
            spec = DATASETS[dataset]
            features, target, _ = downstream.fetch_dataset(spec, downstream.CACHE_DIR)
            data_digest = downstream.dataset_frame_sha256(features, target)
            prior_digests = {
                str(record.get("dataset_sha256"))
                for key, record in completed.items()
                if key[0] == dataset
            }
            if prior_digests and prior_digests != {data_digest}:
                raise ValueError(
                    f"Dataset hash changed for {dataset}: checkpoint={prior_digests}, current={data_digest}."
                )
            # _task_rows accepts a Cartesian grid. Group only the condition tuples
            # actually selected for this dataset, so pilots can remain sparse.
            groups: dict[int, list[tuple[str, str, float, int]]] = {}
            for key in pending:
                groups.setdefault(key[3], []).append(key)
            for seed, seed_conditions in sorted(groups.items()):
                group_mechanisms = tuple(sorted({key[1] for key in seed_conditions}))
                group_rates = tuple(sorted({key[2] for key in seed_conditions}))
                group_grid = {
                    (dataset, mechanism, rate, seed)
                    for mechanism in group_mechanisms
                    for rate in group_rates
                }
                selected_grid = set(seed_conditions)
                if group_grid != selected_grid:
                    for _, mechanism, rate, _ in sorted(selected_grid):
                        # The internal evaluator forms a Cartesian product. Run
                        # sparse pilot cells separately to avoid extra conditions.
                        single_rows = _run_dataset_grid(
                            dataset, [mechanism], [rate], [seed], completed,
                            fingerprint, data_digest, checkpoint_path,
                        )
                        completed.update(single_rows)
                    continue
                finished = _run_dataset_grid(
                    dataset, group_mechanisms, group_rates, [seed], completed,
                    fingerprint, data_digest, checkpoint_path,
                )
                completed.update(finished)
        except Exception as error:
            dataset_errors[dataset] = f"{type(error).__name__}: {error}"
            print(f"dataset_failure={dataset} reason={dataset_errors[dataset]}", flush=True)

        all_rows = [
            row for key, record in completed.items() if key[0] in selected_datasets
            for row in record["rows"]
        ]
        missing_rows = _missing_result_rows(conditions, completed, dataset_errors)
        raw = pd.DataFrame([*all_rows, *missing_rows])
        failure_frame = raw[raw.get("status", pd.Series(dtype=str)) != "completed"].copy()
        _write_snapshot(
            run_dir, raw, failure_frame,
            {
                "status": "in_progress",
                "planned_conditions": len(conditions),
                "checkpointed_conditions": len(set(completed).intersection(condition_set)),
                "planned_result_keys": sum(len(_expected_pairs(DATASETS[key[0]].task_type)) for key in conditions),
                "observed_result_rows": len(raw),
                "dataset_failures": dataset_errors,
                "elapsed_seconds": time.perf_counter() - run_started,
                "updated_at_utc": _timestamp(),
            },
        )

    all_rows = [
        row for key, record in completed.items() if key in condition_set
        for row in record["rows"]
    ]
    missing_rows = _missing_result_rows(conditions, completed, dataset_errors)
    raw = pd.DataFrame([*all_rows, *missing_rows])
    failure_frame = raw[raw.get("status", pd.Series(dtype=str)) != "completed"].copy()
    expected_keys = {
        (dataset, mechanism, rate, seed, method, model)
        for dataset, mechanism, rate, seed in conditions
        for method, model in _expected_pairs(DATASETS[dataset].task_type)
    }
    observed_keys = {_result_key(row) for row in raw.to_dict(orient="records")}
    if len(observed_keys) != len(raw):
        raise ValueError("Final replication table contains duplicate experiment keys.")
    unrepresented = expected_keys.difference(observed_keys)
    if unrepresented:
        raise ValueError(f"Final replication table omits keys: {sorted(unrepresented)[:10]}.")
    if observed_keys.difference(expected_keys):
        raise ValueError("Final replication table contains unexpected experiment keys.")
    duration = time.perf_counter() - run_started
    completed_rows = int((raw["status"] == "completed").sum()) if "status" in raw else 0
    final_status = "completed" if completed_rows == len(expected_keys) else "completed_with_failures"
    _write_snapshot(
        run_dir, raw, failure_frame,
        {
            "status": final_status,
            "planned_conditions": len(conditions),
            "checkpointed_conditions": len(set(completed).intersection(condition_set)),
            "planned_result_keys": len(expected_keys),
            "completed_result_rows": completed_rows,
            "failed_result_rows": int(len(failure_frame)),
            "dataset_failures": dataset_errors,
            "runtime_seconds": duration,
            "process_peak_rss_bytes": downstream._process_peak_rss_bytes(),
            "completed_at_utc": _timestamp(),
        },
    )
    metadata = {
        "phase": "Phase 6 independent replication",
        "label": label,
        "run_directory": str(run_dir),
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "fingerprint": fingerprint,
        "source_sha256": source_hashes,
        "replication_config_sha256": _sha256(run_dir / "replication_config.json"),
        "raw_results_sha256": _sha256(run_dir / "raw_replication_results.csv"),
        "checkpoint_sha256": _sha256(checkpoint_path) if checkpoint_path.exists() else None,
        "dataset_manifest_sha256_at_end": _sha256(CACHE_ROOT / "manifest.json"),
        "runtime_seconds": duration,
        "dataset_failures": dataset_errors,
        "checkpoint_reuse": checkpoint_reuse or config.get("checkpoint_reuse"),
        "completed_at_utc": _timestamp(),
    }
    _atomic_json(run_dir / "replication_metadata.json", metadata)
    print(
        f"run_dir={run_dir} status={final_status} conditions={len(conditions)} "
        f"rows={len(raw)} completed_rows={completed_rows} runtime_seconds={duration:.1f}",
        flush=True,
    )
    return run_dir


def _run_dataset_grid(
    dataset: str,
    mechanisms: list[str] | tuple[str, ...],
    rates: list[float] | tuple[float, ...],
    seeds: list[int] | tuple[int, ...],
    completed: dict[tuple[str, str, float, int], dict[str, Any]],
    fingerprint: str,
    data_digest: str,
    checkpoint_path: Path,
) -> dict[tuple[str, str, float, int], dict[str, Any]]:
    spec = DATASETS[dataset]
    task = spec.task_type
    methods = METHODS
    models = CLASSIFICATION_MODELS if task == "classification" else REGRESSION_MODELS
    already = {
        (key[1], key[2], key[3])
        for key in completed
        if key[0] == dataset
    }
    newly_written: dict[tuple[str, str, float, int], dict[str, Any]] = {}
    seen_count = 0

    def checkpoint_progress(rows: list[dict[str, Any]]) -> None:
        nonlocal seen_count
        added = rows[seen_count:]
        seen_count = len(rows)
        grouped: dict[tuple[str, str, float, int], list[dict[str, Any]]] = {}
        for row in added:
            grouped.setdefault(_condition_key(row), []).append(row)
        for key, condition_rows in grouped.items():
            _validate_condition_rows(condition_rows)
            record = {
                "fingerprint": fingerprint,
                "dataset_sha256": data_digest,
                "condition_key": list(key),
                "rows": condition_rows,
                "checkpointed_at_utc": _timestamp(),
            }
            _append_checkpoint(checkpoint_path, record)
            newly_written[key] = record
            completed[key] = record
            print(
                f"checkpoint={key} status_counts="
                f"{pd.Series([row['status'] for row in condition_rows]).value_counts().to_dict()}",
                flush=True,
            )

    downstream._task_rows(
        dataset,
        task_type=task,
        mechanisms=mechanisms,
        rates=rates,
        seeds=seeds,
        methods=methods,
        models=models,
        n_imputations=2,
        progress_callback=checkpoint_progress,
        completed_conditions=already,
    )
    return newly_written


def run_pilot() -> Path:
    conditions = [
        ("breast-w", "classification", "MCAR", 0.1, 11),
        ("breast-w", "classification", "MCAR", 0.1, 13),
        ("adult", "classification", "MAR", 0.3, 13),
        ("house_prices", "regression", "MNAR", 0.5, 13),
    ]
    return _run_sparse_pilot(conditions)


def _run_sparse_pilot(
    conditions: list[tuple[str, str, str, float, int]],
) -> Path:
    # The pilot has an intentionally sparse design with one historical parity
    # condition and three preselected new-seed task/mechanism conditions.
    output_parent = CLOSURE_ROOT / "pilot"
    output_parent.mkdir(parents=True, exist_ok=True)
    run_dir = output_parent / f"replication_pilot_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    run_dir.mkdir(parents=True, exist_ok=False)
    cache_dir = prepare_isolated_cache()
    downstream.CACHE_DIR = cache_dir
    fingerprint, source_hashes = _fingerprint()
    checkpoint_path = run_dir / "replication_checkpoint.jsonl"
    design = [
        (dataset, mechanism, float(rate), int(seed))
        for dataset, _, mechanism, rate, seed in conditions
    ]
    config = {
        "phase": "Phase 6 independent replication pilot",
        "label": "pilot",
        "purpose": "source-parity check and runtime/resource pilot; not an analysis seed for inference",
        "conditions": [list(condition) for condition in design],
        "n_imputations": 2,
        "methods": list(METHODS),
        "classification_models": list(CLASSIFICATION_MODELS),
        "regression_models": list(REGRESSION_MODELS),
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "fingerprint": fingerprint,
        "source_sha256": source_hashes,
        "created_at_utc": _timestamp(),
        "dataset_cache_root": str(CACHE_ROOT),
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
    }
    _atomic_json(run_dir / "replication_config.json", config)
    started = time.perf_counter()
    completed: dict[tuple[str, str, float, int], dict[str, Any]] = {}
    errors: dict[str, str] = {}
    for dataset in dict.fromkeys(condition[0] for condition in conditions):
        dataset_specs = [condition for condition in conditions if condition[0] == dataset]
        try:
            spec = DATASETS[dataset]
            features, target, _ = downstream.fetch_dataset(spec, downstream.CACHE_DIR)
            digest = downstream.dataset_frame_sha256(features, target)
            groups: dict[int, list[tuple[str, float]]] = {}
            for _, _, mechanism, rate, seed in dataset_specs:
                groups.setdefault(seed, []).append((mechanism, rate))
            for seed, cells in sorted(groups.items()):
                for mechanism, rate in sorted(set(cells)):
                    newly = _run_dataset_grid(
                        dataset, [mechanism], [rate], [seed], completed,
                        fingerprint, digest, checkpoint_path,
                    )
                    completed.update(newly)
        except Exception as error:
            errors[dataset] = f"{type(error).__name__}: {error}"
            print(f"pilot_dataset_failure={dataset} reason={errors[dataset]}", flush=True)

    expected_pairs = {
        (dataset, mechanism, float(rate), int(seed))
        for dataset, _, mechanism, rate, seed in conditions
    }
    raw_rows = [
        row for key, record in completed.items()
        if key in expected_pairs for row in record["rows"]
    ]
    missing = _missing_result_rows(expected_pairs, completed, errors)
    raw = pd.DataFrame([*raw_rows, *missing])
    failures = raw[raw.get("status", pd.Series(dtype=str)) != "completed"].copy()
    _atomic_csv(run_dir / "pilot_raw_results.csv", raw)
    _atomic_csv(run_dir / "pilot_failures.csv", failures)

    historical = pd.concat(
        [
            pd.read_csv(PHASE5_ROOT / "classification_results.csv"),
            pd.read_csv(PHASE5_ROOT / "regression_results.csv"),
        ],
        ignore_index=True,
    )
    parity_key = ("breast-w", "MCAR", 0.1, 11)
    parity, parity_differences = _phase5_source_parity(
        raw, historical, parity_key
    )
    _atomic_csv(run_dir / "phase5_source_parity.csv", parity)

    duration = time.perf_counter() - started
    metadata = {
        "phase": "Phase 6 independent replication pilot",
        "conditions": [list(condition) for condition in design],
        "result_rows": len(raw),
        "completed_rows": int((raw.status == "completed").sum()) if "status" in raw else 0,
        "failed_rows": len(failures),
        "runtime_seconds": duration,
        "process_peak_rss_bytes": downstream._process_peak_rss_bytes(),
        "dataset_failures": errors,
        "phase5_parity_max_abs_differences": parity_differences,
        "source_sha256": source_hashes,
        "protocol_sha256": _sha256(PROTOCOL_PATH),
        "replication_config_sha256": _sha256(run_dir / "replication_config.json"),
        "raw_results_sha256": _sha256(run_dir / "pilot_raw_results.csv"),
        "checkpoint_sha256": _sha256(checkpoint_path) if checkpoint_path.exists() else None,
        "dataset_manifest_sha256_at_end": _sha256(CACHE_ROOT / "manifest.json"),
        "completed_at_utc": _timestamp(),
    }
    _atomic_json(run_dir / "replication_metadata.json", metadata)
    _atomic_json(
        run_dir / "run_status.json",
        {
            "status": "completed" if not len(failures) else "completed_with_failures",
            "planned_conditions": len(expected_pairs),
            "completed_result_rows": metadata["completed_rows"],
            "failed_result_rows": len(failures),
            "runtime_seconds": duration,
            "dataset_failures": errors,
        },
    )
    print(
        f"pilot_dir={run_dir} conditions={len(expected_pairs)} rows={len(raw)} "
        f"failures={len(failures)} runtime_seconds={duration:.1f} "
        f"rss_bytes={metadata['process_peak_rss_bytes']}",
        flush=True,
    )
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 6 independent replication.")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--resume-dir", type=Path)
    parser.add_argument("--rates", nargs="+", type=float, default=list(RATES))
    parser.add_argument("--reuse-checkpoint-dir", type=Path)
    args = parser.parse_args()
    if args.pilot:
        if args.resume_dir is not None or args.reuse_checkpoint_dir is not None:
            raise ValueError("--pilot cannot be combined with resume or checkpoint reuse.")
        run_pilot()
        return
    reduced = tuple(args.rates) != tuple(RATES) or args.reuse_checkpoint_dir is not None
    label = "independent_replication_reduced_rates" if reduced else "independent_replication"
    run_replication(
        datasets=DATASET_NAMES,
        mechanisms=MECHANISMS,
        rates=args.rates,
        seeds=SEEDS,
        output_parent=OUTPUT_ROOT,
        label=label,
        resume_dir=args.resume_dir,
        reuse_checkpoint_dir=args.reuse_checkpoint_dir,
    )


if __name__ == "__main__":
    main()
