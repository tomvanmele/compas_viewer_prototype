"""Colors shared by the desktop and its viewport."""

from dataclasses import dataclass, replace
from typing import Literal

type Appearance = Literal["system", "light", "dark"]
type RGB = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Theme:
    """The resolved colors for one Viewer.

    Examples
    --------
    >>> LIGHT_THEME.background
    (0.92, 0.93, 0.94)

    """

    window: str
    panel: str
    text: str
    accent: str
    accent_text: str
    background: RGB
    grid: RGB
    x_axis: RGB
    y_axis: RGB
    selection: RGB
    divider: str = "#8792A1"


@dataclass(frozen=True, slots=True)
class ViewportColors:
    """Optional overrides for colors supplied by the current theme.

    Examples
    --------
    >>> colors = ViewportColors(background=(0.1, 0.2, 0.3))
    >>> colors.apply(LIGHT_THEME).background
    (0.1, 0.2, 0.3)

    """

    background: RGB | None = None
    grid: RGB | None = None
    x_axis: RGB | None = None
    y_axis: RGB | None = None
    selection: RGB | None = None

    def apply(self, theme: Theme) -> Theme:
        """Resolve overrides against the current theme."""
        return replace(
            theme,
            background=self.background or theme.background,
            grid=self.grid or theme.grid,
            x_axis=self.x_axis or theme.x_axis,
            y_axis=self.y_axis or theme.y_axis,
            selection=self.selection or theme.selection,
        )


LIGHT_THEME = Theme(
    window="#F1F3F5",
    panel="#FFFFFF",
    text="#242B35",
    accent="#245DC1",
    accent_text="#FFFFFF",
    background=(0.92, 0.93, 0.94),
    grid=(0.84, 0.86, 0.88),
    x_axis=(0.73, 0.30, 0.32),
    y_axis=(0.28, 0.53, 0.35),
    selection=(0.12, 0.51, 1.0),
)
DARK_THEME = Theme(
    window="#212832",
    panel="#171D25",
    text="#E0E6F0",
    accent="#8AB4FF",
    accent_text="#172132",
    background=(0.082, 0.105, 0.135),
    grid=(0.16, 0.20, 0.25),
    x_axis=(0.82, 0.42, 0.44),
    y_axis=(0.38, 0.68, 0.49),
    selection=(0.36, 0.69, 1.0),
    divider="#718199",
)

__all__ = ["DARK_THEME", "LIGHT_THEME", "RGB", "Appearance", "Theme", "ViewportColors"]
