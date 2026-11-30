"""Shared helpers for the experiment scripts: path setup, environment capture, statistics."""
import json
import os
import platform
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ml-service"))
RESULTS_DIR = os.environ.get("AI_DATA_ANALYST_RESULTS_DIR") or tempfile.mkdtemp(
    prefix="ai-data-analyst-research-"
)
os.makedirs(RESULTS_DIR, exist_ok=True)


def create_run_directory(root: str | os.PathLike[str], prefix: str) -> Path:
    """Create a unique timestamped run directory without overwriting prior results."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    destination = Path(root) / f"{prefix}_{timestamp}"
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def repair_empty_mask_rows(mask, rng):
    """Keep every row partly observed while preserving mask count where possible."""
    import numpy as np

    if mask.ndim != 2:
        raise ValueError("mask must be two-dimensional")
    columns = mask.shape[1]
    if columns == 0:
        raise ValueError("mask must contain at least one feature column")
    for row in np.flatnonzero(mask.all(axis=1)):
        column = int(rng.randint(columns))
        donor_rows = np.flatnonzero(
            (~mask[:, column]) & (mask.sum(axis=1) < columns - 1)
        )
        donor_rows = donor_rows[donor_rows != row]
        if donor_rows.size:
            donor = int(donor_rows[rng.randint(donor_rows.size)])
            mask[donor, column] = True
        mask[row, column] = False
    return mask


def environment_metadata(extra: dict | None = None) -> dict:
    """Return software versions and available host metadata for a benchmark run."""
    import numpy, pandas, scipy, sklearn, statsmodels

    memory_bytes = None
    try:
        memory_bytes = (
            os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        )
    except (AttributeError, OSError, ValueError):
        pass

    info = {
        "python": platform.python_version(),
        "numpy": numpy.__version__,
        "pandas": pandas.__version__,
        "scipy": scipy.__version__,
        "scikit-learn": sklearn.__version__,
        "statsmodels": statsmodels.__version__,
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor() or None,
            "logical_cpu_count": os.cpu_count(),
            "memory_bytes": memory_bytes,
        },
    }
    info.update(extra or {})
    return info


def save_environment(
    extra: dict | None = None,
    name: str = "environment.json",
    output_dir: str | os.PathLike[str] | None = None,
) -> None:
    """Record library versions + config so a run can be reproduced and audited."""
    info = environment_metadata(extra)
    destination_dir = os.fspath(output_dir) if output_dir is not None else RESULTS_DIR
    os.makedirs(destination_dir, exist_ok=True)
    with open(os.path.join(destination_dir, name), "w") as fh:
        json.dump(info, fh, indent=2, sort_keys=True)


def holm_adjust(pvalues):
    """Holm-Bonferroni step-down adjustment of a list of p-values (controls family-wise error)."""
    import numpy as np
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 0.0
    m = len(p)
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        adjusted[idx] = min(1.0, running)
    return adjusted
