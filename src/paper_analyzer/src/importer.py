try:
    import matplotlib.pyplot as plt  # noqa: F401
    import numpy as np
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    try:
        import numpy as np  # noqa: F401
    except ImportError:
        np = None  # type: ignore

# Schema and builder
from .schema import validate_data_shape, build_structured_array

# Use the package API from paper_data_generator with a single monorepo-friendly fallback
try:
    from paper_data_generator.api import ensure_data, load_index_data  # type: ignore
except Exception:  # pragma: no cover - dev fallback path
    import sys
    from pathlib import Path
    candidate = Path(__file__).resolve().parents[2] / "paper_data_generator" / "src"
    if candidate.exists() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
    from paper_data_generator.api import ensure_data, load_index_data  # type: ignore


def to_numpy(force: bool = False, update_if_missing: bool = True):
    """
    Ensure data exists via paper_data_generator and return it as a numpy array (if available).
    Fallback to returning the raw Python dict if numpy is not installed.
    """
    # Ensure outputs exist (no-op if already generated and force=False)
    ensure_data(force=force, update_if_missing=update_if_missing)
    raw = load_index_data()

    # Validate shape strictly and map into dataclass records
    records = validate_data_shape(raw)

    # Build structured numpy array when numpy is available, else raise for clarity
    if np is None:
        raise ImportError("numpy is required by paper-analyzer for typed arrays")

    return build_structured_array(records)

