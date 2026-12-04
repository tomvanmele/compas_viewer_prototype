"""Startup settings for the window and viewport."""

from dataclasses import dataclass, field

from .interaction import View
from .theme import RGB, Appearance


@dataclass(frozen=True, slots=True)
class WindowConfig:
    """Initial window dimensions in logical pixels.

    Examples
    --------
    >>> config = ViewerConfig(window=WindowConfig(width=1200, height=800))
    >>> config.window.width, config.window.height
    (1200, 800)

    """

    width: int = 1000
    height: int = 650


@dataclass(frozen=True, slots=True)
class ViewportConfig:
    """Initial camera, background override, grid, and MSAA samples.

    Grid spacing is in scene units. Grid steps count intervals from the
    origin to each edge of the XY grid.

    Examples
    --------
    >>> viewport = ViewportConfig(initial_view=View.TOP, background=(0.1, 0.2, 0.3))
    >>> config = ViewerConfig(viewport=viewport)
    >>> config.viewport.initial_view is View.TOP
    True

    """

    initial_view: View = View.PERSPECTIVE
    background: RGB | None = None
    show_grid: bool = True
    samples: int = 4
    grid_spacing: float = 1.0
    grid_steps: int = 10


@dataclass(frozen=True, slots=True)
class ViewerConfig:
    """Settings supplied when a Viewer is constructed.

    Examples
    --------
    >>> config = ViewerConfig(window=WindowConfig(width=1200), viewport=ViewportConfig(initial_view=View.FRONT))
    >>> config.window.width, config.viewport.initial_view.value
    (1200, 'Front')

    """

    window: WindowConfig = field(default_factory=WindowConfig)
    viewport: ViewportConfig = field(default_factory=ViewportConfig)
    appearance: Appearance = "system"


__all__ = ["ViewerConfig", "ViewportConfig", "WindowConfig"]
