"""Render data for viewport guides that live outside the Core scene."""

import numpy as np
from numpy.typing import NDArray

from ..theme import Theme


def grid_vertices(spacing: float, steps: int, theme: Theme) -> NDArray[np.float32]:
    """Build a world XY grid of the given spacing and step count per side.

    The last two lines are the colored X and Y axes, drawn over the grid
    at their intersections.

    Parameters
    ----------
    spacing
        The grid spacing in scene units.
    steps
        The number of grid intervals from the origin to each side.
    theme
        The resolved Viewer theme.

    Returns
    -------
    NDArray[np.float32]
        Packed XYZ and RGB rows for the grid and axes.

    Examples
    --------
    >>> from compas_viewer_prototype.theme import LIGHT_THEME
    >>> guides = grid_vertices(spacing=1.0, steps=10, theme=LIGHT_THEME)
    >>> guides.shape[1]
    6

    """
    extent = steps * spacing
    vertices: list[tuple[float, ...]] = []
    for index in range(-steps, steps + 1):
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
