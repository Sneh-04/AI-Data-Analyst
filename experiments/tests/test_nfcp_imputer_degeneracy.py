import numpy as np
import pandas as pd
import pytest

import run_real_datasets as protocol_a
from app.services.imputation_config import make_nfcp_imputer


class RecordingImputer:
    def __init__(self, delegate, record):
        self.delegate = delegate
        self.record = record

    def __getattr__(self, name):
        return getattr(self.delegate, name)

    def fit_transform(self, values):
        completed = self.delegate.fit_transform(values)
        self.record["n_iter"] = int(self.delegate.n_iter_)
        return completed

    def transform(self, values):
        return self.delegate.transform(values)


def _correlated_fixture(mechanism):
    rng = np.random.RandomState(834)
    x1 = rng.normal(size=240)
    x2 = 1.4 * x1 + rng.normal(scale=0.45, size=len(x1))
    x3 = -0.6 * x1 + 0.7 * x2 + rng.normal(scale=0.35, size=len(x1))
    x4 = 0.5 * x1 - 0.4 * x3 + rng.normal(scale=0.5, size=len(x1))
    complete = np.column_stack([x1, x2, x3, x4])
    mask_rng = np.random.RandomState(91)
    if mechanism == "MCAR":
        mask = mask_rng.random_sample(complete.shape) < 0.25
    else:
        probabilities = 1.0 / (1.0 + np.exp(-1.3 * x1))
        mask = np.zeros(complete.shape, dtype=bool)
        mask[:, 1:] = mask_rng.random_sample((len(x1), 3)) < probabilities[:, None]
    mask[:, 0] = False
    assert mask[:, 1:].any(axis=0).all()

    frame = pd.DataFrame(complete, columns=["x1", "x2", "x3", "x4"])
    encoder = protocol_a.EncodedFrame.fit_transformer(frame)
    masked = encoder.values.copy()
    masked[mask] = np.nan
    scaler = protocol_a.ObservedScaler.fit(masked)
    scaled_masked = scaler.transform(masked)
    return scaled_masked, mask


@pytest.mark.parametrize("mechanism", ["MCAR", "MAR"])
def test_nfcp_imputation_is_iterative_and_posterior_draws_vary(
    mechanism, monkeypatch
):
    masked, mask = _correlated_fixture(mechanism)
    mean_fill = protocol_a._fit_transform_method(
        "mean", masked, masked, seed=13
    )[1]
    records = []
    real_factory = make_nfcp_imputer

    def recording_factory(random_state, **options):
        record = {"seed": random_state}
        records.append(record)
        return RecordingImputer(real_factory(random_state, **options), record)

    monkeypatch.setattr(protocol_a, "make_nfcp_imputer", recording_factory)
    iterative_diagnostics = {}
    iterative_fill = protocol_a._fit_transform_method(
        "iterative_single",
        masked,
        masked,
        seed=13,
        diagnostics=iterative_diagnostics,
    )[1]
    assert iterative_diagnostics["iterative_n_iter"] >= 1
    assert np.max(np.abs(iterative_fill[mask] - mean_fill[mask])) > 1e-8

    records.clear()
    mice_diagnostics = {}
    mice_fill, between_draw_sd = protocol_a._project_mice_complete(
        masked, seed=13, diagnostics=mice_diagnostics
    )
    assert len(mice_diagnostics["mice_n_iter_by_draw"]) == protocol_a.N_IMPUTATIONS
    assert all(value >= 1 for value in mice_diagnostics["mice_n_iter_by_draw"])
    assert np.mean(between_draw_sd[mask]) > 1e-8
    assert np.max(np.abs(mice_fill[mask] - mean_fill[mask])) > 1e-8
    np.testing.assert_array_equal(mice_fill[~mask], masked[~mask])
    np.testing.assert_array_equal(iterative_fill[~mask], masked[~mask])
