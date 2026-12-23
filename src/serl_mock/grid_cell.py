# src/serl_mock/grid_cell.py
"""ERA5 ``grid_cell`` identifiers, written the way SERL writes them.

SERL's climate documentation (edition 07, "Climate data") gives the format as ``xx_yy``, where
``xx`` indexes latitude and ``yy`` longitude, such that ``00_00`` is latitude 61 and longitude -8,
an increase of 1 in ``xx`` is a -0.25 change in latitude and an increase of 1 in ``yy`` a +0.25
change in longitude. The origin is fixed: it does not move with the area that was downloaded.
Consumers (``serl_cohort.datasets.era5_solar.grid_cell_location`` among them) read cells back the
same way, so both producers here, the climate CSVs and the participant summary, must agree with it.
"""
from __future__ import annotations

from typing import Tuple, Union

import numpy as np
from numpy.typing import ArrayLike

#: Where SERL's ``grid_cell`` index starts, ``(latitude, longitude)`` in decimal degrees.
GRID_CELL_ORIGIN: Tuple[float, float] = (61.0, -8.0)
#: The ERA5 grid spacing one index step stands for, in degrees.
GRID_CELL_STEP: float = 0.25


def grid_cell_id(latitude: ArrayLike, longitude: ArrayLike) -> Union[str, np.ndarray]:
    """SERL's ``grid_cell`` identifier for the ERA5 grid point at ``latitude``, ``longitude``.

    Scalars give one string; array-likes of equal length give an object array of strings, one per
    element. Each coordinate is snapped to the nearest 0.25-degree step from 61N 8W, so values
    already on the ERA5 grid map exactly. A point north of 61N or west of 8W has no SERL name and
    raises ``ValueError``.
    """
    lat = np.asarray(latitude, dtype=float)
    lon = np.asarray(longitude, dtype=float)
    xx = np.rint((GRID_CELL_ORIGIN[0] - lat) / GRID_CELL_STEP).astype(int)
    yy = np.rint((lon - GRID_CELL_ORIGIN[1]) / GRID_CELL_STEP).astype(int)
    if (xx < 0).any() or (yy < 0).any():
        raise ValueError(
            f"a grid point north of {GRID_CELL_ORIGIN[0]}N or west of {-GRID_CELL_ORIGIN[1]}W has no "
            "SERL grid_cell name"
        )
    if xx.ndim == 0:
        return f"{int(xx):02d}_{int(yy):02d}"
    return np.array([f"{a:02d}_{b:02d}" for a, b in zip(xx.tolist(), yy.tolist())], dtype=object)
