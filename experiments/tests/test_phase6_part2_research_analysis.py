from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_part2_research_analysis as phase2

RESULT_ROOT = ROOT / "results" / "phase6_part2_research_analysis"


def test_phase2_outputs_exist_and_are_nonempty():
    phase2.build_outputs(output_root=RESULT_ROOT)
    required = [
        "ablation_study_report.md",
        "mechanism_analysis.md",
        "best_and_failure_conditions.md",
        "published_research_comparison.md",
        "final_results_and_discussion.md",
        "ablation_design.csv",
        "mechanism_summary.csv",
        "best_conditions.csv",
        "failure_conditions.csv",
        "reproducibility_metadata.json",
    ]
    for name in required:
        path = RESULT_ROOT / name
        assert path.exists(), name
        if path.suffix == ".csv":
            df = pd.read_csv(path)
            assert not df.empty, name


def test_mechanism_summary_has_expected_structure():
    summary = pd.read_csv(RESULT_ROOT / "mechanism_summary.csv")
    assert {"task", "mechanism", "missing_rate", "model", "method", "metric", "n", "mean_value"}.issubset(summary.columns)
    assert summary["mechanism"].isin(["MCAR", "MAR", "MNAR"]).any()
    assert summary["task"].isin(["classification", "regression"]).any()


def test_best_and_failure_results_are_coherent():
    best = pd.read_csv(RESULT_ROOT / "best_conditions.csv")
    failure = pd.read_csv(RESULT_ROOT / "failure_conditions.csv")
    assert not best.empty
    assert not failure.empty
    assert best["task"].isin(["classification", "regression"]).all()
    assert failure["task"].isin(["classification", "regression"]).all()


def test_ablation_design_records_proposed_components():
    design = pd.read_csv(RESULT_ROOT / "ablation_design.csv")
    components = design["component"].tolist()
    assert any("BayesianRidge" in item for item in components)
    assert any("n_imputations" in item for item in components)


def test_reproducibility_metadata_marks_exploratory_status():
    metadata = json.loads((RESULT_ROOT / "reproducibility_metadata.json").read_text())
    assert metadata["phase"] == "Phase 6 Part 2"
    assert metadata["statistical_status"] == "exploratory_only"
    assert metadata["independent_replication_status"] == "not_available"
