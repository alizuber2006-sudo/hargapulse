"""One small helper shared by the basket and festival steps."""

import numpy as np


def median_down(values: np.ndarray) -> np.ndarray:
    """The median of each column, ignoring gaps. Much faster here than np.nanmedian."""
    ordered = np.sort(values, axis=0)  # gaps (NaN) are sorted to the end
    count = (~np.isnan(values)).sum(axis=0)
    columns = np.arange(values.shape[1])
    low = ordered[np.maximum(count - 1, 0) // 2, columns]
    high = ordered[np.minimum(count // 2, len(values) - 1), columns]
    return np.where(count > 0, (low + high) / 2, np.nan)
