"""ERA5 ``grid_cell`` identifiers are written the way SERL writes them.

SERL's climate documentation (edition 07) names a cell ``xx_yy``: ``xx`` counts 0.25-degree steps
south from latitude 61, ``yy`` counts them east from longitude -8, whatever area was downloaded.
"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from serl_mock.generator_contextual_data import SERLContextualVariablesGenerator
from serl_mock.grid_cell import GRID_CELL_ORIGIN, GRID_CELL_STEP, grid_cell_id
from serl_mock.weather_downloader import WeatherDownloader

_PATTERN = r"^\d{2}_\d{2}$"


def _location(grid_cell: str):
    """``(latitude, longitude)`` of a cell, read the way SERL's documentation says to."""
    xx, yy = (int(part) for part in grid_cell.split("_"))
    return GRID_CELL_ORIGIN[0] - xx * GRID_CELL_STEP, GRID_CELL_ORIGIN[1] + yy * GRID_CELL_STEP


class TestGridCellId(unittest.TestCase):
    """The identifier function on its own."""

    def test_origin_and_first_steps(self):
        frame = pd.DataFrame({"latitude": [61.0, 60.75, 61.0], "longitude": [-8.0, -8.0, -7.75]})
        cells = grid_cell_id(frame["latitude"], frame["longitude"])
        self.assertEqual(list(cells), ["00_00", "01_00", "00_01"])

    def test_scalars(self):
        self.assertEqual(grid_cell_id(61.0, -8.0), "00_00")
        self.assertEqual(grid_cell_id(52.5, -5.5), "34_10")
        self.assertEqual(grid_cell_id(49.0, 2.0), "48_40")

    def test_round_trips_to_the_grid_point(self):
        lats = np.arange(61.0, 48.9, -GRID_CELL_STEP)
        lons = np.arange(-8.0, 2.1, GRID_CELL_STEP)
        grid = np.array(np.meshgrid(lats, lons)).reshape(2, -1)
        for lat, lon, cell in zip(grid[0], grid[1], grid_cell_id(grid[0], grid[1])):
            self.assertAlmostEqual(_location(cell)[0], lat)
            self.assertAlmostEqual(_location(cell)[1], lon)

    def test_outside_serls_grid_is_an_error(self):
        with self.assertRaises(ValueError):
            grid_cell_id(61.25, -8.0)
        with self.assertRaises(ValueError):
            grid_cell_id(61.0, -8.25)


class TestNcToCsv(unittest.TestCase):
    """The downloader converts whatever area it is given against the fixed origin."""

    def _convert(self, lats, lons):
        import xarray as xr

        times = pd.date_range("2019-01-01", periods=2, freq="h")
        shape = (len(times), len(lats), len(lons))
        ds = xr.Dataset(
            {"t2m": (("valid_time", "latitude", "longitude"), np.full(shape, 280.0)),
             "ssrd": (("valid_time", "latitude", "longitude"), np.zeros(shape))},
            coords={"valid_time": times, "latitude": lats, "longitude": lons},
        )
        with tempfile.TemporaryDirectory() as tmp:
            nc_path, csv_path = Path(tmp) / "era5.nc", Path(tmp) / "era5.csv"
            ds.to_netcdf(nc_path, engine="netcdf4")
            downloader = WeatherDownloader(area=[max(lats), min(lons), min(lats), max(lons)],
                                           output_dir=tmp)
            downloader._nc_to_csv(nc_path, csv_path)
            return pd.read_csv(csv_path, dtype={"grid_cell": str})

    def test_cells_are_counted_from_61n_8w(self):
        frame = self._convert(lats=[61.0, 60.75], lons=[-8.0, -7.75])
        self.assertEqual(sorted(frame["grid_cell"].unique()), ["00_00", "00_01", "01_00", "01_01"])

    def test_a_different_area_keeps_the_same_origin(self):
        frame = self._convert(lats=[52.0, 51.75], lons=[-4.0, -3.75])
        self.assertEqual(sorted(frame["grid_cell"].unique()), ["36_16", "36_17", "37_16", "37_17"])


class TestAssignGridCells(unittest.TestCase):
    """The geometric fallback samples inside the area and names cells from the fixed origin."""

    def _assign(self, area):
        return SERLContextualVariablesGenerator._assign_grid_cells(
            puprns=[f"P{i:03d}" for i in range(200)], area=area, grid=[0.25, 0.25], seed=1)

    def test_default_area_starts_four_rows_south_of_the_origin(self):
        cells = self._assign(area=[60.0, -8.0, 49.0, 2.0])
        for cell in cells.values():
            self.assertRegex(cell, _PATTERN)
            lat, lon = _location(cell)
            self.assertTrue(49.0 <= lat <= 60.0, cell)
            self.assertTrue(-8.0 <= lon <= 2.0, cell)
        self.assertTrue(all(int(cell.split("_")[0]) >= 4 for cell in cells.values()))

    def test_configured_area_lands_inside_itself(self):
        cells = self._assign(area=[52.0, -4.0, 49.0, 2.0])
        for cell in cells.values():
            lat, lon = _location(cell)
            self.assertTrue(49.0 <= lat <= 52.0, cell)
            self.assertTrue(-4.0 <= lon <= 2.0, cell)


if __name__ == "__main__":
    unittest.main()
