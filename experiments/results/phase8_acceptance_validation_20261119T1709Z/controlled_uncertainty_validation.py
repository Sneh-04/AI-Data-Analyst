from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as npd
import pandas as pd
import scipy
import sklearn
from scipy.stats import t
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer
from sklearn.linear_model import BayesianRidge

OUT = Path(__file__).resolve().parent
SEEDS = (101, 102, 103, 104)
MECHANISMS = ("MCAR", "MAR", "MNAR")
RATES = (0.1, 0.3, 0.5)
M_VALUES = (5, 20)
N = 400
TRUTH = 1.0


def mask_missing(rng: np.random.Generator, x: np.ndarray, y: np.ndarray, mechanism: str, rate: float) -> np.ndarray:
    z = (x - x.mean()) / (x.std() + 1e-12)
    if mechanism == "MCAR":
        p = np.full(N, rate)
    elif mechanism == "MAR":
        p = np.clip(0.08 + rate * z, 0.02, 0.98)
    else:
        p = np.clip(0.08 + rate * (y - y.mean()) / (y.std() + 1e-12), 0.02, 0.98)
    keep = rng.random(N) >= p
    if keep.sum() < 20:
        keep[np.argsort(p)[-20:]] = True
    if (~keep).sum() == 0:
        keep[rng.integers(0, N)] = False
    missing = ~keep
    return missing


def pool(estimates: list[float], within: list[float], df: float) -> tuple[float, float, float, float, float, float]:
    q = np.asarray(estimates, dtype=float)
    u = np.asarray(within, dtype=float)
    m = len(q)
    mean = float(q.mean())
    b = float(q.var(ddof=1)) if m > 1 else 0.0
    w = float(u.mean())
    total = w + (1.0 + 1.0 / m) * b
    se = float(np.sqrt(total))
    lam = (1.0 + 1.0 / m) * b / total if total > 0 else 0.0
    if lam == 0:
        nu = np.inf
        lo, hi = mean - t.ppf(0.975, df) * se, mean + t.ppf(0.975, df) * se
    else:
        nu_old = (m - 1) / (lam * lam)
        nu_obs = ((df + 1) / (df + 3)) * df * (1 - lam)
        nu = 1.0 / (1.0 / nu_old + 1.0 / nu_obs) if nu_obs > 0 else 0.0
        crit = t.ppf(0.975, nu) if nu > 0 else np.inf
        lo, hi = mean - crit * se, mean + crit * se
    return mean, w, b, total, lo, hi


def draw_imputations(rng: np.random.Generator, x: np.ndarray, y: np.ndarray, missing: np.ndarray, m: int, method: str) -> list[np.ndarray]:
    obs = ~missing
    xx = x[:, None]
    draws = []
    if method == "mice_reference":
        imp = IterativeImputer(estimator=BayesianRidge(), sample_posterior=True, max_iter=10,
                               random_state=int(rng.integers(0, 2**31)), skip_complete=True)
        data = np.column_stack([xx[:, 0], y.copy()])
        data[missing, 1] = np.nan
        return [imp.fit_transform(data)[:, 1] for _ in range(m)]
    for d in range(m):
        if method in ("bootstrap_only", "combined"):
            idx = rng.integers(0, obs.sum(), size=obs.sum())
            ox = x[obs][idx]
            oy = y[obs][idx]
        else:
            ox = x[obs]
            oy = y[obs]
        a = np.column_stack([np.ones(len(ox)), ox])
        coef, resid = np.linalg.lstsq(a, oy, rcond=None)[0], oy - a @ np.linalg.lstsq(a, oy, rcond=None)[0]
        if method in ("posterior_only", "combined"):
            # Conditional coefficient covariance; residual noise is omitted for
            # posterior-only and included as PMM-free Gaussian residual noise for combined.
            cov = float(np.var(resid, ddof=a.shape[1])) * np.linalg.pinv(a.T @ a)
            coef = rng.multivariate_normal(coef, cov)
        pred = np.column_stack([np.ones(missing.sum()), x[missing]]) @ coef
        if method == "combined":
            sigma = max(float(np.var(resid, ddof=a.shape[1])), 1e-8)
            pred = pred + rng.normal(0.0, np.sqrt(sigma), size=missing.sum())
        completed = y.copy()
        completed[missing] = pred
        draws.append(completed)
    return draws


def one(seed: int, mechanism: str, rate: float, m: int, method: str) -> dict:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=N)
    y = TRUTH + 0.8 * x + rng.normal(0.0, 1.0, size=N)
    missing = mask_missing(rng, x, y, mechanism, rate)
    draws = draw_imputations(rng, x, y, missing, m, method)
    estimates, within = [], []
    for completed in draws:
        est = float(completed.mean())
        estimates.append(est)
        within.append(float(completed.var(ddof=1) / N))
    pooled = pool(estimates, within, N - 1)
    lo, hi = pooled[4], pooled[5]
    covered = lo <= TRUTH <= hi
    return {
        "seed": seed, "mechanism": mechanism, "rate": rate, "m": m, "method": method,
        "estimate": pooled[0], "W": pooled[1], "B": pooled[2], "T": pooled[3],
        "SE": float(np.sqrt(pooled[3])), "ci_low": lo, "ci_high": hi,
        "width": hi - lo, "covered": covered,
        "bias": pooled[0] - TRUTH,
        "realized_missing": float(missing.mean()),
        "failed": False,
    }


rows = []
for seed in SEEDS:
    for mechanism in MECHANISMS:
        for rate in RATES:
            for m in M_VALUES:
                for method in ("posterior_only", "bootstrap_only", "combined", "mice_reference"):
                    rows.append(one(seed, mechanism, rate, m, method))

frame = pd.DataFrame(rows)
frame.to_csv(OUT / "controlled_uncertainty_raw.csv", index=False)
summary = frame.groupby(["mechanism", "rate", "m", "method"], as_index=False).agg(
    bias=("bias", "mean"),
    rmse=("estimate", lambda s: float(np.sqrt(np.mean((s - TRUTH) ** 2)))),
    coverage=("covered", "mean"),
    interval_width=("width", "mean"),
    mean_W=("W", "mean"),
    mean_B=("B", "mean"),
    mean_T=("T", "mean"),
    mean_SE=("SE", "mean"),
    mcse_coverage=("covered", lambda s: float(np.sqrt(float(s.mean()) * (1.0 - float(s.mean())) / len(s)))),
)
summary.to_csv(OUT / "controlled_uncertainty_summary.csv", index=False)
metadata = {
    "study": "bounded Phase 1 controlled uncertainty validation",
    "status": "complete_exploratory_not_confirmatory",
    "truth": TRUTH,
    "n": N,
    "seeds": list(SEEDS),
    "mechanisms": list(MECHANISMS),
    "rates": list(RATES),
    "m_values": list(M_VALUES),
    "methods": ["posterior_only", "bootstrap_only", "combined", "mice_reference"],
    "environment": {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy": np.__version__,
        "pandas": npd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    },
    "raw_sha256": hashlib.sha256((OUT / "controlled_uncertainty_raw.csv").read_bytes()).hexdigest(),
    "summary_sha256": hashlib.sha256((OUT / "controlled_uncertainty_summary.csv").read_bytes()).hexdigest(),
}
(OUT / "environment.json").write_text(json.dumps(metadata, indent=2) + "\n")
