"""Action callbacks and panel factories contributed by extensions."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from ..viewer import Viewer


@dataclass(frozen=True)
class Action:
    """A named operation that menus and toolbars can share."""

    id: str
    title: str
    run: Callable[["Viewer"], None]


@dataclass(frozen=True)
class Panel:
    """A named factory for one window panel."""

    id: str
    title: str
    create: Callable[["Viewer"], "QWidget"]
