"""Project vector tips into viewport-space arrowheads."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from .window_picking import _clip_depth

if TYPE_CHECKING:
    from .scene_drawing import ComponentDrawing


ARROW_END_ON_LIMIT = 4.0


def arrowhead_size(stroke_width: float) -> tuple[float, float]:
    """Return arrowhead length and width in logical viewport pixels.

    Parameters
    ----------
    stroke_width
        The shaft width in logical pixels.

    Returns
    -------
    tuple[float, float]
        The head length and width.

    Examples
    --------
    >>> arrowhead_size(2)
    (12.0, 10.0)

    """
    return max(12.0, 3 * stroke_width), max(10.0, 2 * stroke_width)


@dataclass(frozen=True, slots=True)
class ProjectedArrowhead:
    """Describe an arrowhead glyph in logical pixels.

    Parameters
    ----------
    guid
        The scene occurrence that owns the arrow.
    polygon
        The ordered glyph vertices in viewport pixels.
    color
        The normalized RGB color at the arrow tip.

    Examples
    --------
    >>> head = ProjectedArrowhead(UUID(int=1), np.array([[0, 0], [2, 0], [1, 2]]), np.ones(3, dtype=np.float32))
    >>> head.contains(1, 1)
    True

    """

    guid: UUID
    polygon: NDArray[np.float64]
    color: NDArray[np.float32]

    def contains(self, x: float, y: float) -> bool:
        """Test whether the cursor lies in the glyph.

        Parameters
        ----------
        x
            Horizontal position in viewport pixels.
        y
            Vertical position in viewport pixels.

        Returns
        -------
        bool
            Whether the cursor falls on or within the glyph polygon.

        Examples
        --------
        >>> head = ProjectedArrowhead(UUID(int=1), np.array([[0, 0], [2, 0], [1, 2]]), np.ones(3, dtype=np.float32))
        >>> head.contains(3, 2)
        False

        """
        edges = np.roll(self.polygon, -1, axis=0) - self.polygon
        offsets = np.array([x, y]) - self.polygon
        crossings = edges[:, 0] * offsets[:, 1] - edges[:, 1] * offsets[:, 0]
        return bool((crossings >= 0).all() or (crossings <= 0).all())


def project_arrowheads(batch: "ComponentDrawing", matrix: NDArray[np.float32], viewport: tuple[int, int]) -> tuple[ProjectedArrowhead, ...]:
    """Project the arrow tips of a stroke batch into the viewport.

    Parameters
    ----------
    batch
        A line batch declaring screen-space arrowheads.
    matrix
        The world-to-clip transform.
    viewport
        The logical viewport width and height.

    Returns
    -------
    tuple[ProjectedArrowhead, ...]
        The arrowheads whose tips lie within the clipping depth range.

    Examples
    --------
    >>> from .scene_drawing import ComponentDrawing, Primitive
    >>> rows = np.array([[0, 0, 0, 1, 0, 0], [0.5, 0, 0, 1, 0, 0]], dtype=np.float32)
    >>> batch = ComponentDrawing(UUID(int=1), Primitive.LINES, rows, 2, arrowhead=True)
    >>> project_arrowheads(batch, np.eye(4, dtype=np.float32), (100, 100))[0].polygon[0].tolist()
    [75.0, 50.0]

    """
    if not batch.arrowhead or min(viewport) <= 0:
        return ()
    rows = batch.rows.reshape(-1, 2, 6)
    clip = np.asarray(np.column_stack((batch.rows[:, :3], np.ones(len(batch.rows)))) @ matrix.T, dtype=np.float64).reshape(-1, 2, 4)
    scale = np.array([viewport[0] / 2, -viewport[1] / 2])
    center = np.array(viewport) / 2
    head_length, head_width = arrowhead_size(batch.size)
    heads = []
    for segment, color in zip(clip, rows[:, 1, 3:], strict=True):
        tip = segment[1]
        if tip[3] <= 0 or abs(tip[2]) > tip[3]:
            continue
        start, tip = _clip_depth(segment)
        if start[3] <= 0:
            continue
        start_xy = center + scale * start[:2] / start[3]
        tip_xy = center + scale * tip[:2] / tip[3]
        delta = tip_xy - start_xy
        length = float(np.linalg.norm(delta))
        if length < ARROW_END_ON_LIMIT:
            polygon = tip_xy + head_width / 2 * np.array([[0, -1], [1, 0], [0, 1], [-1, 0]])
        else:
            direction = delta / length
            base = tip_xy - direction * min(head_length, length)
            offset = direction[[1, 0]] * np.array([-1, 1]) * head_width / 2
            polygon = np.array([tip_xy, base + offset, base - offset])
        heads.append(ProjectedArrowhead(batch.guid, polygon, color))
    return tuple(heads)
