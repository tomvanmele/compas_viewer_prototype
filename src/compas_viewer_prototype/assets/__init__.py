"""Resources bundled with the Viewer package."""

from importlib.resources import files
from importlib.resources.abc import Traversable


def shader_source(name: str) -> str:
    """Read a bundled GLSL shader."""
    return files(__package__).joinpath("shaders", name).read_text(encoding="utf-8")


def icon_resource(name: str) -> Traversable:
    """Locate a bundled SVG icon by name without its file extension."""
    return files(__package__).joinpath("icons", f"{name}.svg")


__all__ = ["icon_resource", "shader_source"]
