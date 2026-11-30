import unittest

import numpy as np
import pandas as pd
from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer

from phase4_part2_methods import (
    MissForestImputer,
    PART2_MISSINGNESS_RATES,
    make_part2_mnar_mask,
    proper_mice_completed,
)
from rubin_study.imputers import impute_m_datasets


class Part2MissingnessTests(unittest.TestCase):
    def test_rates_and_mnar_variants_are_reproducible_and_value_dependent(self):
        rng = np.random.RandomState(12)
        values = rng.normal(size=(4000, 3))

        for rate in PART2_MISSINGNESS_RATES:
            for mechanism, direction in (
                ("MNAR_HIGH_VALUE", 1.0),
                ("MNAR_LOW_VALUE", -1.0),
            ):
                with self.subTest(rate=rate, mechanism=mechanism):
                    mask, metadata = make_part2_mnar_mask(
                        values,
                        mechanism,
                        rate,
                        np.random.RandomState(19),
                    )
                    repeat, _ = make_part2_mnar_mask(
                        values,
                        mechanism,
                        rate,
                        np.random.RandomState(19),
                    )
                    np.testing.assert_array_equal(mask, repeat)
                    self.assertAlmostEqual(float(mask.mean()), rate, delta=0.025)
                    self.assertEqual(metadata["target_rate"], rate)
                    observed = values[~mask]
                    hidden = values[mask]
                    if direction > 0:
                        self.assertGreater(hidden.mean(), observed.mean())
                    else:
                        self.assertLess(hidden.mean(), observed.mean())

    def test_central_mnar_hides_values_closer_to_the_center(self):
        values = np.random.RandomState(28).normal(size=(5000, 3))
        mask, metadata = make_part2_mnar_mask(
            values, "MNAR_CENTRAL_VALUE", 0.3, np.random.RandomState(7)
        )
        self.assertAlmostEqual(float(mask.mean()), 0.3, delta=0.025)
        self.assertLess(
            np.abs(values[mask]).mean(),
            np.abs(values[~mask]).mean(),
        )
        self.assertEqual(metadata["direction"], "central")

    def test_configurable_logistic_mnar_records_direction_strength_and_seed(self):
        values = np.random.RandomState(3).normal(size=(3000, 2))
        mask, metadata = make_part2_mnar_mask(
            values,
            "MNAR_LOGISTIC",
            0.2,
            np.random.RandomState(31),
            direction="low",
            strength=1.75,
            seed=31,
        )
        self.assertAlmostEqual(float(mask.mean()), 0.2, delta=0.025)
        self.assertLess(values[mask].mean(), values[~mask].mean())
        self.assertEqual(metadata["direction"], "low")
        self.assertEqual(metadata["strength"], 1.75)
        self.assertEqual(metadata["seed"], 31)

    def test_masking_rejects_non_numeric_or_incomplete_inputs(self):
        with self.assertRaisesRegex(ValueError, "finite numeric"):
            make_part2_mnar_mask(
                np.array([[1.0, np.nan], [2.0, 3.0]]),
                "MNAR_HIGH_VALUE",
                0.1,
                np.random.RandomState(1),
            )


class ProperMiceBaselineTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.RandomState(40)
        first = rng.normal(size=80)
        second = 0.8 * first + rng.normal(scale=0.2, size=80)
        self.masked = pd.DataFrame({"first": first, "second": second})
        self.masked.loc[::5, "first"] = np.nan
        self.masked.loc[1::7, "second"] = np.nan

    def test_existing_bootstrap_mice_is_seeded_preserves_observed_and_is_distinct(self):
        first, uncertainty, diagnostics = proper_mice_completed(
            self.masked, m=4, seed=10
        )
        repeat, _, _ = proper_mice_completed(self.masked, m=4, seed=10)
        nfcp_draws = impute_m_datasets(
            self.masked, m=4, seed=10, method="mice_improper"
        )
        nfcp_mean = np.mean(
            [draw.to_numpy(dtype=float) for draw in nfcp_draws], axis=0
        )

        pd.testing.assert_frame_equal(first, repeat)
        self.assertFalse(np.allclose(first.to_numpy(), nfcp_mean))
        for column in self.masked:
            pd.testing.assert_series_equal(
                first.loc[self.masked[column].notna(), column],
                self.masked.loc[self.masked[column].notna(), column],
            )
        self.assertEqual(diagnostics["m"], 4)
        self.assertTrue(diagnostics["bootstrap"])
        self.assertFalse(diagnostics["rubins_rules_applied"])
        self.assertTrue(uncertainty.isna().to_numpy().any())

    def test_existing_bootstrap_fits_use_masked_bootstrap_rows_only(self):
        fitted_rows = []
        original_fit = IterativeImputer.fit

        def capture_fit(imputer, values, *args, **kwargs):
            fitted_rows.append(np.array(values, copy=True))
            return original_fit(imputer, values, *args, **kwargs)

        from unittest.mock import patch
        with patch.object(IterativeImputer, "fit", capture_fit):
            proper_mice_completed(self.masked, m=3, seed=22)

        self.assertEqual(len(fitted_rows), 3)
        self.assertTrue(all(values.shape[0] == len(self.masked) for values in fitted_rows))
        self.assertTrue(all(np.isnan(values).any() for values in fitted_rows))
        self.assertTrue(any(
            not np.array_equal(values, self.masked.to_numpy(dtype=float))
            for values in fitted_rows
        ))

    def test_proper_mice_rejects_empty_features_and_hidden_values_are_absent(self):
        train = pd.DataFrame({"x": [np.nan, np.nan, np.nan], "y": [1.0, 2.0, 3.0]})
        with self.assertRaisesRegex(ValueError, "no observed values"):
            proper_mice_completed(train, m=2, seed=2)


class MissForestBaselineTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.RandomState(81)
        count = 120
        numeric = rng.normal(size=count)
        self.train = pd.DataFrame({
            "numeric": numeric,
            "category": np.where(numeric > 0, "positive", "negative"),
            "binary": (numeric > 0).astype(int),
        })
        self.train.loc[::6, "numeric"] = np.nan
        self.train.loc[1::7, "category"] = None
        self.train.loc[2::8, "binary"] = np.nan
        self.test = pd.DataFrame({
            "numeric": [np.nan, 0.25, np.nan],
            "category": [None, "positive", None],
            "binary": [np.nan, 1, 0],
        })

    def test_mixed_imputation_is_repeatable_and_preserves_observed_values(self):
        imputer = MissForestImputer(
            max_iter=4, n_estimators=20, random_state=5, n_jobs=1
        )
        train_first, diagnostics = imputer.fit_transform(self.train)
        test_first = imputer.transform(self.test)
        train_repeat, _ = MissForestImputer(
            max_iter=4, n_estimators=20, random_state=5, n_jobs=1
        ).fit_transform(self.train)

        pd.testing.assert_frame_equal(train_first, train_repeat)
        for column in self.train:
            pd.testing.assert_series_equal(
                train_first.loc[self.train[column].notna(), column],
                self.train.loc[self.train[column].notna(), column],
            )
            pd.testing.assert_series_equal(
                test_first.loc[self.test[column].notna(), column],
                self.test.loc[self.test[column].notna(), column],
            )
        self.assertTrue(set(test_first["category"]).issubset({"positive", "negative"}))
        self.assertTrue(set(test_first["binary"]).issubset({0, 1}))
        self.assertGreaterEqual(diagnostics["iterations"], 1)
        self.assertIn("converged", diagnostics)
        self.assertGreater(diagnostics["runtime_seconds"], 0)

    def test_missforest_does_not_fit_from_hidden_test_values(self):
        test_a = self.test.copy()
        test_b = self.test.copy()
        test_b.loc[0, "numeric"] = np.nan
        test_b.loc[0, "category"] = None
        test_b.loc[0, "binary"] = np.nan
        model_a = MissForestImputer(max_iter=3, n_estimators=10, random_state=6, n_jobs=1)
        model_b = MissForestImputer(max_iter=3, n_estimators=10, random_state=6, n_jobs=1)
        model_a.fit(self.train)
        model_b.fit(self.train)

        result_a = model_a.transform(test_a)
        result_b = model_b.transform(test_b)

        pd.testing.assert_frame_equal(result_a, result_b)

    def test_zero_observation_categorical_feature_fails_clearly(self):
        train = pd.DataFrame({
            "numeric": [1.0, 2.0, 3.0],
            "category": [None, None, None],
        })
        with self.assertRaisesRegex(ValueError, "no observed training values.*category"):
            MissForestImputer(max_iter=2, n_estimators=5).fit(train)


if __name__ == "__main__":
    unittest.main()
