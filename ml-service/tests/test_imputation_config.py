import numpy as np
import pandas as pd
import pytest

from app.services import cleaning_service, multiple_imputation
from app.services.imputation_config import (
    NFCP_DEFAULT_IMPUTATIONS,
    NFCP_IMPUTATION_ORDER,
    NFCP_MAX_ITER,
    make_nfcp_imputer,
)
from app.services.imputation_validation import id_like_columns


def test_nfcp_factory_sets_iteration_order_and_reproducible_random_state():
    first = make_nfcp_imputer(37, sample_posterior=True)
    second = make_nfcp_imputer(37, sample_posterior=True)

    assert first.max_iter == NFCP_MAX_ITER == 20
    assert first.imputation_order == NFCP_IMPUTATION_ORDER == "random"
    assert first.random_state == second.random_state == 37
    assert first.sample_posterior is True
    assert id_like_columns(["age", "patient_number", "customerId"]) == {"customerId"}


@pytest.mark.parametrize("method", ["proper", "improper"])
def test_production_multiple_imputation_uses_shared_configuration(monkeypatch, method):
    observed_configurations = []
    factory = multiple_imputation.make_nfcp_imputer

    def recording_factory(random_state, **options):
        imputer = factory(random_state, **options)
        observed_configurations.append(imputer.get_params())
        return imputer

    monkeypatch.setattr(multiple_imputation, "make_nfcp_imputer", recording_factory)
    frame = pd.DataFrame({
        "predictor": np.arange(60, dtype=float),
        "target": np.arange(60, dtype=float) * 2,
    })
    frame.loc[[4, 17, 33], "target"] = np.nan

    multiple_imputation.impute_m_datasets(frame, "target", 3, 73, method)

    assert len(observed_configurations) == 3
    assert {item["max_iter"] for item in observed_configurations} == {NFCP_MAX_ITER}
    assert {item["imputation_order"] for item in observed_configurations} == {
        NFCP_IMPUTATION_ORDER
    }
    assert {item["sample_posterior"] for item in observed_configurations} == {True}
    assert len({item["random_state"] for item in observed_configurations}) == 3
    assert NFCP_DEFAULT_IMPUTATIONS == 20


def test_cleaning_imputation_uses_shared_configuration(monkeypatch):
    observed_configurations = []
    factory = cleaning_service.make_nfcp_imputer

    def recording_factory(random_state, **options):
        imputer = factory(random_state, **options)
        observed_configurations.append(imputer.get_params(deep=False))
        return imputer

    monkeypatch.setattr(cleaning_service, "make_nfcp_imputer", recording_factory)
    frame = pd.DataFrame({
        "predictor": np.arange(60, dtype=float),
        "target": np.arange(60, dtype=float) * 2,
    })
    frame.loc[[4, 17, 33], "target"] = np.nan

    cleaning_service.fill_missing_values(frame, strategy="multiple", random_state=73)

    assert len(observed_configurations) == NFCP_DEFAULT_IMPUTATIONS
    assert {item["max_iter"] for item in observed_configurations} == {NFCP_MAX_ITER}
    assert {item["imputation_order"] for item in observed_configurations} == {
        NFCP_IMPUTATION_ORDER
    }
    assert {item["sample_posterior"] for item in observed_configurations} == {True}
