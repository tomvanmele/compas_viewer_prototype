"""Startup settings for the window and viewport."""

from dataclasses import dataclass, field

from .interaction import View


@dataclass(frozen=True, slots=True)
class WindowConfig:
    """Initial window dimensions in logical pixels."""

    width: int = 1000
    height: int = 650


@dataclass(frozen=True, slots=True)
class ViewportConfig:
    """Initial camera orientation and viewport background."""

    initial_view: View = View.PERSPECTIVE
    background: tuple[float, float, float] = (0.92, 0.93, 0.94)


@dataclass(frozen=True, slots=True)
class ViewerConfig:
    """Settings supplied when a Viewer is constructed."""

    window: WindowConfig = field(default_factory=WindowConfig)
    viewport: ViewportConfig = field(default_factory=ViewportConfig)


__all__ = ["ViewerConfig", "ViewportConfig", "WindowConfig"]
