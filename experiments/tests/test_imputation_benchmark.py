import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from imputation_benchmark import (
    DEFAULT_MASK_RATES,
    MECHANISMS,
    TIMING_REPEATS,
    TIMING_WARMUPS,
    _measure_methods,
    _peak_rss_bytes,
    _prepare_output_dir,
    _rubin_uncertainty_metrics,
    evaluate_methods,
    feature_correlation_preservation_metrics,
    missingness_probabilities,
    reconstruction_metrics,
    simulate_missingness,
    summarize_paired_comparisons,
    summarize,
)
from imputation_research_benchmark import (
    _fit_masked_scaler,
    make_mask as make_research_mask,
)
from common import create_run_directory


class MissingnessSimulationTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.RandomState(10)
        source = rng.normal(size=5000)
        self.frame = pd.DataFrame({
            "source": source,
            "target": 2.5 * source + rng.normal(scale=0.5, size=len(source)),
        })

    def test_mar_propensity_depends_on_observed_predictor_and_hits_expected_rate(self):
        for rate in (0.1, 0.2, 0.3, 0.4):
            with self.subTest(rate=rate):
                probabilities = missingness_probabilities(
                    self.frame, "target", rate, "mar", mar_column="source"
                )
                self.assertAlmostEqual(probabilities.mean(), rate, places=8)
                self.assertGreater(
                    np.corrcoef(probabilities, self.frame["source"])[0, 1],
                    0.5,
                )

    def test_mnar_propensity_depends_on_target_value(self):
        probabilities = missingness_probabilities(
            self.frame, "target", 0.3, "mnar"
        )
        self.assertAlmostEqual(probabilities.mean(), 0.3, places=8)
        self.assertGreater(
            np.corrcoef(probabilities, self.frame["target"])[0, 1],
            0.5,
        )

    def test_mcar_propensity_is_value_independent_and_seeded_trials_vary(self):
        probabilities = missingness_probabilities(
            self.frame, "target", 0.3, "mcar"
        )
        self.assertTrue(np.all(probabilities.to_numpy() == 0.3))
        first = simulate_missingness(self.frame, "target", 0.3, "mcar", seed=10)
        repeated = simulate_missingness(self.frame, "target", 0.3, "mcar", seed=10)
        next_trial = simulate_missingness(self.frame, "target", 0.3, "mcar", seed=11)

        pd.testing.assert_series_equal(first.mask, repeated.mask)
        self.assertFalse(first.mask.equals(next_trial.mask))
        self.assertAlmostEqual(first.mask.mean(), 0.3, delta=0.03)
        self.assertEqual(MECHANISMS, ("mcar", "mar", "mnar"))
        self.assertEqual(DEFAULT_MASK_RATES, (0.1, 0.2, 0.3))

    def test_simulation_preserves_truth_and_repeats_exactly_for_seed(self):
        for rate in (0.1, 0.2, 0.3, 0.4):
            with self.subTest(rate=rate):
                first = simulate_missingness(
                    self.frame, "target", rate, "mar", seed=11, mar_column="source"
                )
                second = simulate_missingness(
                    self.frame, "target", rate, "mar", seed=11, mar_column="source"
                )
                pd.testing.assert_series_equal(first.mask, second.mask)
                pd.testing.assert_series_equal(first.ground_truth, self.frame["target"])
                pd.testing.assert_series_equal(first.ground_truth, second.ground_truth)
                self.assertTrue(first.masked_data.loc[first.mask, "target"].isna().all())
                self.assertTrue(
                    first.masked_data.loc[~first.mask, "target"].equals(
                        self.frame.loc[~first.mask, "target"]
                    )
                )
                self.assertAlmostEqual(first.mask.mean(), rate, delta=0.03)

    def test_preexisting_missing_targets_are_not_evaluated_or_remasked(self):
        frame = self.frame.copy()
        frame.loc[0:9, "target"] = np.nan

        sample = simulate_missingness(
            frame, "target", 0.2, "mar", seed=19, mar_column="source"
        )

        self.assertFalse(sample.mask.loc[0:9].any())
        self.assertTrue(sample.ground_truth.loc[0:9].isna().all())
        self.assertTrue(np.isfinite(sample.ground_truth.loc[sample.mask]).all())

    def test_invalid_missing_rates_and_unsupported_targets_are_rejected(self):
        for rate in (0, 1, -0.1, 1.1):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                missingness_probabilities(
                    self.frame, "target", rate, "mar", mar_column="source"
                )
        with self.assertRaises(TypeError):
            missingness_probabilities(
                self.frame.assign(label=["a"] * len(self.frame)),
                "label",
                0.2,
                "mnar",
            )
        with self.assertRaises(ValueError):
            missingness_probabilities(self.frame, "target", 0.2, "mar")

    def test_feature_matrix_masks_hit_rates_and_follow_each_mechanism(self):
        rng = np.random.RandomState(101)
        driver = rng.normal(size=5000)
        values = pd.DataFrame({
            "driver": driver,
            "related": 0.7 * driver + rng.normal(size=5000),
            "independent": rng.normal(size=5000),
        })

        for rate in (0.1, 0.2, 0.3, 0.4):
            with self.subTest(rate=rate):
                mcar_mask = make_research_mask(
                    values, "MCAR", rate, np.random.RandomState(200)
                )
                mar_mask = make_research_mask(
                    values, "MAR", rate, np.random.RandomState(201)
                )
                mnar_mask = make_research_mask(
                    values, "MNAR", rate, np.random.RandomState(202)
                )
                self.assertAlmostEqual(float(mcar_mask.mean()), rate, delta=0.02)
                self.assertFalse(mar_mask[:, 0].any())
                self.assertAlmostEqual(float(mar_mask.mean()), rate, delta=0.02)
                self.assertAlmostEqual(float(mnar_mask.mean()), rate, delta=0.02)
                self.assertGreater(
                    np.corrcoef(driver, mar_mask[:, 1:].mean(axis=1))[0, 1],
                    0.2,
                )
                self.assertGreater(
                    np.corrcoef(values.to_numpy().ravel(), mnar_mask.ravel())[0, 1],
                    0.15,
                )

    def test_feature_matrix_scaler_uses_only_visible_values_and_small_masks_reject(self):
        values = pd.DataFrame({
            "first": [1.0, 3.0, 100.0, 5.0, 7.0, 9.0],
            "second": [2.0, 4.0, -200.0, 8.0, 10.0, 12.0],
        })
        mask = np.array([
            [False, False],
            [False, False],
            [True, True],
            [False, False],
            [False, False],
            [False, False],
        ])
        changed = values.copy()
        changed.loc[2] = [-500.0, 700.0]
        _, center, scale = _fit_masked_scaler(values, mask)
        _, changed_center, changed_scale = _fit_masked_scaler(changed, mask)

        pd.testing.assert_series_equal(center, changed_center)
        pd.testing.assert_series_equal(scale, changed_scale)
        with self.assertRaisesRegex(ValueError, "at least six rows"):
            make_research_mask(
                values.iloc[:5], "MCAR", 0.2, np.random.RandomState(1)
            )


class EvaluationTests(unittest.TestCase):
    def test_run_output_directories_are_unique_and_nonempty_paths_are_protected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            first = create_run_directory(root, "benchmark")
            second = create_run_directory(root, "benchmark")
            self.assertNotEqual(first, second)
            self.assertTrue(first.is_dir())
            self.assertTrue(second.is_dir())

            existing = root / "explicit"
            existing.mkdir()
            self.assertEqual(_prepare_output_dir(existing), existing)
            (existing / "historical.csv").write_text("unchanged", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                _prepare_output_dir(existing)
            self.assertEqual(
                (existing / "historical.csv").read_text(encoding="utf-8"),
                "unchanged",
            )

    def test_measurement_excludes_warmup_and_records_each_timed_run(self):
        calls = {"first": 0, "second": 0}

        def method(name):
            def run():
                calls[name] += 1
                return np.array([calls[name]], dtype=float)
            return run

        outputs, measurements, memory_measurements = _measure_methods(
            {"first": method("first"), "second": method("second")},
            seed=15,
            timing_warmups=TIMING_WARMUPS,
            timing_repeats=TIMING_REPEATS,
        )

        self.assertEqual(calls, {
            "first": TIMING_WARMUPS + TIMING_REPEATS,
            "second": TIMING_WARMUPS + TIMING_REPEATS,
        })
        self.assertEqual({name: len(values) for name, values in measurements.items()}, {
            "first": TIMING_REPEATS,
            "second": TIMING_REPEATS,
        })
        self.assertEqual({name: len(values) for name, values in memory_measurements.items()}, {
            "first": TIMING_REPEATS,
            "second": TIMING_REPEATS,
        })
        self.assertTrue(all(value >= 0 for values in measurements.values() for value in values))
        self.assertTrue(all(value is None or value >= 0 for values in memory_measurements.values() for value in values))
        self.assertEqual(outputs["first"][0], TIMING_WARMUPS + TIMING_REPEATS)

    def test_metrics_are_computed_only_on_masked_cells(self):
        truth = pd.Series([1.0, 3.0, 5000.0])
        mask = pd.Series([True, True, False], dtype=bool)

        metrics = reconstruction_metrics(truth, [2.0, 1.0, -9000.0], mask)

        self.assertAlmostEqual(metrics["rmse"], np.sqrt(2.5))
        self.assertAlmostEqual(metrics["mae"], 1.5)
        self.assertAlmostEqual(metrics["bias"], -0.5)
        self.assertAlmostEqual(metrics["mean_signed_error"], -0.5)
        self.assertAlmostEqual(metrics["wasserstein_distance"], 0.5)
        self.assertEqual(metrics["n_evaluated_values"], 2)
        self.assertEqual(
            metrics["evaluation_scope"], "synthetic_ground_truth_reconstruction"
        )

    def test_feature_correlation_preservation_handles_constant_and_insufficient_columns(self):
        original = pd.DataFrame({
            "a": [1.0, 2.0, 3.0, 4.0],
            "b": [1.0, 1.0, 1.0, 1.0],
            "c": [10.0, 11.0, 12.0, 13.0],
            "d": [np.nan, np.nan, np.nan, np.nan],
        })
        imputed = pd.DataFrame({
            "a": [1.0, 2.0, 3.5, 4.0],
            "b": [1.0, 1.0, 1.0, 1.0],
            "c": [10.0, 12.0, 12.0, 13.0],
            "d": [np.nan, np.nan, np.nan, np.nan],
        })

        metrics = feature_correlation_preservation_metrics(original, imputed)

        self.assertEqual(metrics["n_valid_columns"], 2)
        self.assertGreaterEqual(metrics["n_valid_correlation_pairs"], 1)
        self.assertTrue(np.isfinite(metrics["correlation_matrix_mae"]))
        self.assertIn("b", metrics["correlation_columns_skipped"])
        self.assertIn("d", metrics["correlation_columns_skipped"])

    def test_peak_memory_measurement_is_recorded_when_supported(self):
        peak = _peak_rss_bytes()
        self.assertTrue(peak is None or peak >= 0)

    def test_rubin_uncertainty_metrics_are_reported_only_for_multiple_draw_methods(self):
        frame = pd.DataFrame({
            "x": np.linspace(0.0, 10.0, 200),
            "y": 2.0 * np.linspace(0.0, 10.0, 200) + np.random.RandomState(4).normal(scale=1, size=200),
        })
        sample = simulate_missingness(frame, "y", 0.2, "mar", seed=41, mar_column="x")

        metrics = _rubin_uncertainty_metrics(sample, "y", seed=41, draws=5)

        self.assertEqual(metrics["uncertainty_n_draws"], 5)
        self.assertTrue(
            metrics["uncertainty_coverage95"] is None
            or isinstance(metrics["uncertainty_coverage95"], bool)
        )
        self.assertTrue(
            metrics["uncertainty_interval_width95"] is None
            or np.isfinite(metrics["uncertainty_interval_width95"])
        )

    def test_metrics_reject_empty_or_missing_truth_evaluation_masks(self):
        truth = pd.Series([1.0, np.nan])
        with self.assertRaises(ValueError):
            reconstruction_metrics(truth, [1.0, 2.0], pd.Series([False, False]))
        with self.assertRaises(ValueError):
            reconstruction_metrics(truth, [1.0, 2.0], pd.Series([False, True]))

    def test_all_methods_share_same_mask_and_ignore_categorical_predictors(self):
        rng = np.random.RandomState(5)
        source = rng.normal(size=120)
        frame = pd.DataFrame({
            "source": source,
            "target": 1.7 * source + rng.normal(scale=0.2, size=len(source)),
            "category": np.where(source > 0, "high", "low"),
        })
        sample = simulate_missingness(
            frame, "target", 0.2, "mnar", seed=7
        )
        original_masked_data = sample.masked_data.copy(deep=True)

        results = evaluate_methods(sample, "target", seed=7)

        self.assertEqual(
            {result["method"] for result in results},
            {
                "mean",
                "median",
                "knn_k5",
                "iterative_bayesian_ridge",
                "proposed_iterative_multiple",
            },
        )
        self.assertTrue(
            all(np.isfinite(result["rmse"]) and np.isfinite(result["mae"]) for result in results)
        )
        self.assertTrue(
            all(
                np.isfinite(result["wasserstein_distance"])
                and result["evaluation_scope"]
                == "synthetic_ground_truth_reconstruction"
                for result in results
            )
        )
        self.assertTrue(all(result["runtime_seconds"] >= 0 for result in results))
        pd.testing.assert_frame_equal(sample.masked_data, original_masked_data)

    def test_methods_are_reproducible_and_do_not_score_originally_missing_values(self):
        rng = np.random.RandomState(8)
        source = rng.normal(size=100)
        frame = pd.DataFrame({
            "source": source,
            "target": source + rng.normal(scale=0.3, size=len(source)),
        })
        frame.loc[[0, 1, 2], "target"] = np.nan
        first = simulate_missingness(frame, "target", 0.25, "mar", 31, "source")
        second = simulate_missingness(frame, "target", 0.25, "mar", 31, "source")

        first_results = evaluate_methods(first, "target", seed=31)
        second_results = evaluate_methods(second, "target", seed=31)

        pd.testing.assert_series_equal(first.mask, second.mask)
        for first_result, second_result in zip(first_results, second_results):
            self.assertEqual(first_result["method"], second_result["method"])
            self.assertAlmostEqual(first_result["rmse"], second_result["rmse"], places=12)
            self.assertAlmostEqual(first_result["mae"], second_result["mae"], places=12)
            self.assertAlmostEqual(
                first_result["wasserstein_distance"],
                second_result["wasserstein_distance"],
                places=12,
            )
            self.assertEqual(
                first_result["evaluation_scope"],
                "synthetic_ground_truth_reconstruction",
            )

    def test_summary_reports_trial_variability_and_95_percent_intervals(self):
        rows = pd.DataFrame({
            "dataset": ["sample"] * 3,
            "mechanism": ["mar"] * 3,
            "mask_rate": [0.2] * 3,
            "method": ["mean"] * 3,
            "trial": [0, 1, 2],
            "realized_missing_rate": [0.18, 0.2, 0.22],
            "rmse": [1.0, 2.0, 3.0],
            "mae": [0.5, 1.0, 1.5],
            "bias": [0.1, -0.2, 0.3],
            "wasserstein_distance": [0.25, 0.5, 0.75],
            "runtime_seconds": [0.01, 0.02, 0.03],
            "preprocessing_and_method_runtime_seconds": [0.11, 0.12, 0.13],
        })

        summary = summarize(rows).iloc[0]

        self.assertEqual(summary["n_trials"], 3)
        self.assertAlmostEqual(summary["mean_rmse"], 2.0)
        self.assertAlmostEqual(summary["std_rmse"], 1.0)
        self.assertAlmostEqual(summary["mean_wasserstein_distance"], 0.5)
        self.assertLess(summary["rmse_ci95_low"], summary["mean_rmse"])
        self.assertGreater(summary["rmse_ci95_high"], summary["mean_rmse"])
        self.assertNotIn("runtime_seconds_ci95_low", summary.index)
        self.assertNotIn("runtime_seconds_ci95_high", summary.index)
        self.assertAlmostEqual(summary["median_runtime_seconds"], 0.02)
        self.assertAlmostEqual(
            summary["mean_preprocessing_and_method_runtime_seconds"], 0.12
        )
        self.assertAlmostEqual(
            summary["median_preprocessing_and_method_runtime_seconds"], 0.12
        )

    def test_paired_comparisons_use_same_trial_masks_and_report_difference_intervals(self):
        methods = [
            "mean",
            "median",
            "knn_k5",
            "iterative_bayesian_ridge",
            "proposed_iterative_multiple",
        ]
        rows = []
        proposed_rmse = [1.0, 2.0, 3.0]
        mean_rmse = [2.0, 4.0, 6.0]
        for trial in range(3):
            for method in methods:
                rmse = (
                    proposed_rmse[trial]
                    if method == "proposed_iterative_multiple"
                    else mean_rmse[trial]
                    if method == "mean"
                    else mean_rmse[trial] + 10
                )
                rows.append({
                    "dataset": "sample",
                    "mechanism": "mar",
                    "mask_rate": 0.2,
                    "trial": trial,
                    "method": method,
                    "rmse": rmse,
                    "mae": rmse / 2,
                    "wasserstein_distance": rmse / 3,
                })

        comparisons = summarize_paired_comparisons(pd.DataFrame(rows))
        rmse_mean_comparison = comparisons.query(
            "metric == 'rmse' and baseline == 'mean'"
        ).iloc[0]
        self.assertEqual(len(comparisons), 12)
        self.assertEqual(rmse_mean_comparison["n_trials"], 3)
        self.assertAlmostEqual(rmse_mean_comparison["mean_proposed_minus_baseline"], -2.0)
        self.assertAlmostEqual(rmse_mean_comparison["std_paired_difference"], 1.0)
        self.assertLess(rmse_mean_comparison["paired_difference_ci95_low"], -2.0)
        self.assertGreater(rmse_mean_comparison["paired_difference_ci95_high"], -2.0)


if __name__ == "__main__":
    unittest.main()
