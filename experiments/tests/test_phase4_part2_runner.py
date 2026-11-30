import unittest
from unittest import mock

import numpy as np
import pandas as pd

from datasets.registry import DATASETS
from phase4_part2_methods import PART2_MISSINGNESS_RATES, PART2_MNAR_MECHANISMS
import run_phase4_part2 as runner
import run_real_datasets as base
from preprocessing import classify_experiment_features


class Phase4Part2MaskTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.features = pd.DataFrame({
            "x": rng.normal(size=300),
            "y": rng.normal(loc=1.0, size=300),
            "z": rng.normal(loc=-1.0, size=300),
            "binary": rng.integers(0, 2, size=300),
            "kind": pd.Categorical(rng.choice(["a", "b", "c"], size=300)),
        })
        self.encoder = base.EncodedFrame.fit_transformer(self.features)
        self.classification = classify_experiment_features(self.features)

    def test_part2_rates_and_mnar_masks_are_reproducible_and_value_dependent(self):
        for mechanism in PART2_MNAR_MECHANISMS:
            for rate in PART2_MISSINGNESS_RATES:
                mask_a, metadata_a = runner._mechanism_mask(
                    self.features,
                    self.encoder,
                    self.classification,
                    mechanism,
                    rate,
                    123,
                    direction="low",
                    strength=1.5,
                )
                mask_b, metadata_b = runner._mechanism_mask(
                    self.features,
                    self.encoder,
                    self.classification,
                    mechanism,
                    rate,
                    123,
                    direction="low",
                    strength=1.5,
                )
                np.testing.assert_array_equal(mask_a, mask_b)
                self.assertEqual(metadata_a["mask_sha256"], metadata_b["mask_sha256"])
                self.assertAlmostEqual(float(mask_a.mean()), rate, delta=0.06)
                numeric = np.flatnonzero(
                    runner.nfcp_numeric_mask(self.encoder.columns, self.classification)
                )
                self.assertTrue(mask_a[:, numeric].any())
                category = self.encoder.columns.index("kind")
                self.assertAlmostEqual(
                    float(mask_a[:, category].mean()), rate, delta=0.08
                )

    def test_mar_keeps_its_observed_numeric_driver_and_not_categories_as_signals(self):
        mask, metadata = runner._mechanism_mask(
            self.features,
            self.encoder,
            self.classification,
            "MAR",
            0.3,
            99,
            direction="high",
            strength=2.0,
        )
        self.assertFalse(mask[:, self.encoder.columns.index("x")].any())
        self.assertEqual(metadata["driver_column"], "x")
        self.assertEqual(metadata["categorical_mechanism"], "MCAR")


class Phase4Part2FailureReportingTests(unittest.TestCase):
    def test_ineligible_dataset_marks_every_requested_scenario_excluded(self):
        features = pd.DataFrame({
            "only_complete": pd.Categorical(["a", "b"] * 75),
            "naturally_incomplete": [np.nan, 1.0] * 75,
        })
        target = pd.Series([0, 1] * 75)
        with mock.patch.object(
            runner, "fetch_dataset", return_value=(features, target, {})
        ):
            rows, summary, scenarios = runner._run_dataset(
                "soybean",
                repeat_count=1,
                seed=12,
                max_rows=150,
                mechanisms=("MCAR", "MNAR"),
                rates=(0.1,),
                logistic_direction="high",
                logistic_strength=2.0,
                mice_count=2,
                missforest_iterations=2,
                missforest_trees=5,
            )

        self.assertEqual(rows, [])
        self.assertEqual(summary["status"], "excluded")
        self.assertEqual([scenario["status"] for scenario in scenarios], ["excluded", "excluded"])
        self.assertTrue(all("fewer than two" in scenario["reason"] for scenario in scenarios))

    def test_method_failure_is_saved_without_aborting_scenario(self):
        rng = np.random.default_rng(10)
        features = pd.DataFrame({
            "x": rng.normal(size=150),
            "y": rng.normal(size=150),
            "kind": pd.Categorical(rng.choice(["red", "blue"], size=150)),
        })
        target = pd.Series(rng.integers(0, 2, size=150))
        with (
            mock.patch.object(runner, "METHODS", ("mean", "missforest")),
            mock.patch.object(
                runner, "fetch_dataset", return_value=(features, target, {})
            ),
            mock.patch.object(
                runner.MissForestImputer,
                "fit_transform",
                side_effect=ValueError("injected forest failure"),
            ),
        ):
            rows, summary, scenarios = runner._run_dataset(
                "heart-statlog",
                repeat_count=1,
                seed=12,
                max_rows=150,
                mechanisms=("MNAR_HIGH_VALUE",),
                rates=(0.1,),
                logistic_direction="high",
                logistic_strength=2.0,
                mice_count=2,
                missforest_iterations=2,
                missforest_trees=5,
            )

        status_by_method = {row["method"]: row for row in rows}
        self.assertEqual(status_by_method["mean"]["experiment_status"], "completed")
        self.assertEqual(status_by_method["missforest"]["experiment_status"], "failed")
        self.assertIn("injected forest failure", status_by_method["missforest"]["failure_reason"])
        self.assertEqual(summary["status"], "partial")
        self.assertEqual(scenarios[0]["status"], "completed")
        self.assertEqual(
            status_by_method["mean"]["mask_sha256"],
            status_by_method["missforest"]["mask_sha256"],
        )


if __name__ == "__main__":
    unittest.main()
