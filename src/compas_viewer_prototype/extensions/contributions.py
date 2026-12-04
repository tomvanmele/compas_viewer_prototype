"""Action callbacks and panel factories contributed by extensions."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from ..viewer import Viewer


@dataclass(frozen=True)
class Action:
    """A named operation that menus and toolbars can share.

    Examples
    --------
    >>> from compas_viewer_prototype.extensions import ExtensionRegistry
    >>> registry = ExtensionRegistry()
    >>> registry.add_action(Action("app.fit", "Fit Model", lambda viewer: viewer.fit_scene()))
    >>> registry.actions["app.fit"].title
    'Fit Model'

    """

    id: str
    title: str
    run: Callable[["Viewer"], None]


@dataclass(frozen=True)
class Panel:
    """A named factory for one window panel.

    Examples
    --------
    >>> from PySide6.QtWidgets import QLabel
    >>> from compas_viewer_prototype.extensions import ExtensionRegistry
    >>> registry = ExtensionRegistry()
    >>> registry.add_panel(Panel("app.summary", "Summary", lambda viewer: QLabel(viewer.scene.name)))
    >>> registry.panels["app.summary"].title
    'Summary'

    """

    id: str
    title: str
    create: Callable[["Viewer"], "QWidget"]
