from __future__ import annotations

from pathlib import Path

import pytest
import pandas as pd

from experiments import phase6_final_replication as replication


def _condition_rows() -> list[dict]:
    rows = []
    for method in replication.METHODS:
        for model in replication.CLASSIFICATION_MODELS:
            rows.append(
                {
                    "dataset": "breast-w",
                    "task_type": "classification",
                    "mechanism": "MCAR",
                    "missing_rate": 0.1,
                    "seed": 13,
                    "method": method,
                    "model": model,
                    "status": "completed",
                    "train_mask_sha256": "train-mask",
                    "test_mask_sha256": "test-mask",
                    "train_mask_seed": 1,
                    "test_mask_seed": 2,
                    "imputation_seed": 3,
                    "downstream_seed": 4,
                    "accuracy": 0.8,
                }
            )
    return rows


def test_predeclared_grid_has_expected_independent_seed_and_row_counts():
    conditions = replication._planned_conditions(
        replication.DATASET_NAMES,
        replication.MECHANISMS,
        replication.RATES,
        replication.SEEDS,
    )
    assert replication.SEEDS == tuple(range(13, 21))
    assert len(conditions) == 1_560
    assert len(set(conditions)) == len(conditions)
    expected_rows = sum(
        len(replication._expected_pairs(replication.DATASETS[dataset].task_type))
        for dataset, _, _, _ in conditions
    )
    assert expected_rows == 24_960


def test_approved_reduced_rate_grid_has_expected_condition_and_result_counts():
    conditions = replication._planned_conditions(
        replication.DATASET_NAMES,
        replication.MECHANISMS,
        (0.1, 0.3, 0.5),
        replication.SEEDS,
    )
    assert len(conditions) == 936
    assert len(set(conditions)) == 936
    expected_rows = sum(
        len(replication._expected_pairs(replication.DATASETS[dataset].task_type))
        for dataset, _, _, _ in conditions
    )
    assert expected_rows == 14_976


def test_condition_checkpoint_requires_full_matched_method_model_set():
    rows = _condition_rows()
    replication._validate_condition_rows(rows)

    incomplete = rows[:-1]
    with pytest.raises(ValueError, match="incomplete method/model"):
        replication._validate_condition_rows(incomplete)

    mismatched_mask = [dict(row) for row in rows]
    mismatched_mask[0]["test_mask_sha256"] = "different-mask"
    with pytest.raises(ValueError, match="inconsistent test_mask_sha256"):
        replication._validate_condition_rows(mismatched_mask)


def test_checkpoint_roundtrip_rejects_duplicate_keys_and_design_fingerprint(tmp_path: Path):
    rows = _condition_rows()
    checkpoint = tmp_path / "checkpoint.jsonl"
    record = {
        "fingerprint": "design-a",
        "dataset_sha256": "dataset-hash",
        "condition_key": ["breast-w", "MCAR", 0.1, 13],
        "rows": rows,
    }
    replication._append_checkpoint(checkpoint, record)
    loaded = replication._load_checkpoint(checkpoint, "design-a")
    assert list(loaded) == [("breast-w", "MCAR", 0.1, 13)]

    replication._append_checkpoint(checkpoint, record)
    with pytest.raises(ValueError, match="Duplicate condition checkpoint"):
        replication._load_checkpoint(checkpoint, "design-a")

    fresh_checkpoint = tmp_path / "other.jsonl"
    replication._append_checkpoint(fresh_checkpoint, record)
    with pytest.raises(ValueError, match="fingerprint"):
        replication._load_checkpoint(fresh_checkpoint, "design-b")


def test_checkpoint_discards_only_unterminated_final_record(tmp_path: Path):
    checkpoint = tmp_path / "checkpoint.jsonl"
    record = {
        "fingerprint": "design-a",
        "dataset_sha256": "dataset-hash",
        "condition_key": ["breast-w", "MCAR", 0.1, 13],
        "rows": _condition_rows(),
    }
    replication._append_checkpoint(checkpoint, record)
    with checkpoint.open("ab") as stream:
        stream.write(b'{"incomplete":')

    loaded = replication._load_checkpoint(checkpoint, "design-a")
    assert len(loaded) == 1
    assert checkpoint.read_bytes().endswith(b"\n")
    assert not checkpoint.read_bytes().endswith(b"incomplete")


def test_uncompleted_conditions_are_written_as_explicit_failures():
    rows = replication._missing_result_rows(
        [("breast-w", "MCAR", 0.1, 13)],
        {},
        {"breast-w": "DatasetLoadError: unavailable"},
    )
    assert len(rows) == len(replication.METHODS) * len(replication.CLASSIFICATION_MODELS)
    assert {row["status"] for row in rows} == {"failed"}
    assert {row["failure_reason"] for row in rows} == {
        "DatasetLoadError: unavailable"
    }


def test_phase5_parity_compares_metric_columns_and_detects_differences():
    current = pd.DataFrame(_condition_rows())
    historical = current.copy()
    _, exact = replication._phase5_source_parity(
        current, historical, ("breast-w", "MCAR", 0.1, 13)
    )
    assert exact == {"accuracy": 0.0}

    historical.loc[0, "accuracy"] = 0.79
    _, changed = replication._phase5_source_parity(
        current, historical, ("breast-w", "MCAR", 0.1, 13)
    )
    assert changed["accuracy"] == pytest.approx(0.01)


def test_reduced_grid_checkpoint_import_preserves_source_and_filters_rates(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    source_design = {
        "datasets": list(replication.DATASET_NAMES),
        "mechanisms": list(replication.MECHANISMS),
        "rates": list(replication.RATES),
        "seeds": list(replication.SEEDS),
        "label": "independent_replication",
    }
    source_rows = []
    for rate in (0.1, 0.2):
        for method in replication.METHODS:
            for model in replication.CLASSIFICATION_MODELS:
                source_rows.append({
                    "dataset": "breast-w",
                    "task_type": "classification",
                    "mechanism": "MCAR",
                    "missing_rate": rate,
                    "seed": 13,
                    "method": method,
                    "model": model,
                    "status": "completed",
                    "train_mask_sha256": "train-mask",
                    "test_mask_sha256": "test-mask",
                    "train_mask_seed": 1,
                    "test_mask_seed": 2,
                    "imputation_seed": 3,
                    "downstream_seed": 4,
                })
    source_config = {
        "fingerprint": "old-full-grid-fingerprint",
        "design": source_design,
        "source_sha256": replication._source_hashes(),
        "phase5_config_sha256": replication._sha256(
            replication.PHASE5_ROOT / "config.json"
        ),
        "phase5_classification_sha256": replication._sha256(
            replication.PHASE5_ROOT / "classification_results.csv"
        ),
        "phase5_regression_sha256": replication._sha256(
            replication.PHASE5_ROOT / "regression_results.csv"
        ),
    }
    replication._atomic_json(source_dir / "replication_config.json", source_config)
    checkpoint_path = source_dir / "replication_checkpoint.jsonl"
    for rate in (0.1, 0.2):
        condition_rows = [row for row in source_rows if row["missing_rate"] == rate]
        replication._append_checkpoint(
            checkpoint_path,
            {"fingerprint": source_config["fingerprint"], "rows": condition_rows},
        )
    with checkpoint_path.open("ab") as stream:
        stream.write(b'{"fingerprint":"partial')
    source_bytes_before = checkpoint_path.read_bytes()

    destination_path = tmp_path / "reduced" / "replication_checkpoint.jsonl"
    condition = ("breast-w", "MCAR", 0.1, 13)
    design = {
        "datasets": list(replication.DATASET_NAMES),
        "mechanisms": list(replication.MECHANISMS),
        "rates": [0.1, 0.3, 0.5],
        "seeds": list(replication.SEEDS),
        "label": "independent_replication_reduced_rates",
    }
    reused = replication._import_eligible_checkpoint_records(
        source_dir,
        destination_path,
        "new-reduced-grid-fingerprint",
        [condition],
        design,
    )
    loaded = replication._load_checkpoint(
        destination_path, "new-reduced-grid-fingerprint"
    )
    assert set(loaded) == {condition}
    assert reused["reused_condition_count"] == 1
    assert reused["excluded_out_of_scope_conditions"] == [
        ["breast-w", "MCAR", 0.2, 13]
    ]
    assert reused["incomplete_tail_bytes_ignored"] > 0
    assert checkpoint_path.read_bytes() == source_bytes_before


def test_checkpoint_fingerprint_includes_selected_rates():
    full, _ = replication._fingerprint(rates=(0.1, 0.2, 0.3, 0.4, 0.5))
    reduced, _ = replication._fingerprint(rates=(0.1, 0.3, 0.5))
    assert full != reduced
