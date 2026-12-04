"""Describe the placement of contributed widgets and actions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Menu:
    """A menu populated from registered action IDs."""

    title: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class WindowLayout:
    """Place contributions around the central viewport."""

    title: str = "COMPAS Viewer Prototype"
    menus: tuple[Menu, ...] = ()
    toolbar: tuple[str, ...] = ()
    left_panel: str | None = None
    right_panel: str | None = None
