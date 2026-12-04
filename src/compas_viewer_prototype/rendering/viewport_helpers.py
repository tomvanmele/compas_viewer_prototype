"""Render data for viewport guides that live outside the Core scene."""

from math import floor, log10

import numpy as np
from numpy.typing import NDArray

from ..theme import Theme


def grid_vertices(radius: float, theme: Theme) -> NDArray[np.float32]:
    """Return the world XY grid and its X and Y axes as colored line vertices."""
    spacing = 10 ** floor(log10(radius))
    extent = 10 * spacing
    vertices: list[tuple[float, ...]] = []
    for index in range(-10, 11):
        if index == 0:
            continue
        coordinate = index * spacing
        vertices.extend(
            [
                (-extent, coordinate, 0, *theme.grid),
                (extent, coordinate, 0, *theme.grid),
                (coordinate, -extent, 0, *theme.grid),
                (coordinate, extent, 0, *theme.grid),
            ]
        )
    vertices.extend(
        [
            (-extent, 0, 0, *theme.x_axis),
            (extent, 0, 0, *theme.x_axis),
            (0, -extent, 0, *theme.y_axis),
            (0, extent, 0, *theme.y_axis),
        ]
    )
    return np.asarray(vertices, dtype=np.float32)
