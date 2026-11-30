"""Shared configuration for Bayesian chained-equations imputation."""

from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer
from sklearn.impute import IterativeImputer
from sklearn.linear_model import BayesianRidge
import numpy as np

NFCP_MAX_ITER = 20
NFCP_IMPUTATION_ORDER = "random"
NFCP_DEFAULT_IMPUTATIONS = 20


def make_nfcp_point_fill_v1_imputer(
    random_state: int,
    min_value,
    max_value,
) -> IterativeImputer:
    """Create the immutable Phase 7C v1 imputer configuration."""
    estimator = BayesianRidge(
        max_iter=300,
        tol=0.001,
        alpha_1=1e-6,
        alpha_2=1e-6,
        lambda_1=1e-6,
        lambda_2=1e-6,
        alpha_init=None,
        lambda_init=None,
        compute_score=False,
        fit_intercept=True,
        copy_X=True,
        verbose=False,
    )
    return IterativeImputer(
        estimator=estimator,
        missing_values=np.nan,
        sample_posterior=True,
        max_iter=20,
        tol=0.001,
        n_nearest_features=None,
        initial_strategy="mean",
        fill_value=None,
        imputation_order="random",
        skip_complete=True,
        min_value=min_value,
        max_value=max_value,
        verbose=0,
        random_state=random_state,
        add_indicator=False,
        keep_empty_features=False,
    )


def make_nfcp_imputer(
    random_state: int,
    *,
    sample_posterior: bool = True,
    **options,
) -> IterativeImputer:
    """Create an NFCP-configured Bayesian chained-equations imputer."""
    return IterativeImputer(
        estimator=BayesianRidge(),
        sample_posterior=sample_posterior,
        max_iter=NFCP_MAX_ITER,
        imputation_order=NFCP_IMPUTATION_ORDER,
        random_state=random_state,
        **options,
    )
