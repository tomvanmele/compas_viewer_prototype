"""Resources bundled with the Viewer package."""

from importlib.resources import files
from importlib.resources.abc import Traversable


def shader_source(name: str) -> str:
    """Read a bundled GLSL shader.

    Parameters
    ----------
    name
        The shader filename relative to the bundled shaders directory.

    Returns
    -------
    str
        The shader's GLSL source text.

    Examples
    --------
    ```python
    source = shader_source("mesh.vert")
    ```

    """
    return files(__package__).joinpath("shaders", name).read_text(encoding="utf-8")


def icon_resource(name: str) -> Traversable:
    """Locate a bundled SVG icon by name without its file extension.

    Parameters
    ----------
    name
        The bundled icon name without the .svg suffix.

    Returns
    -------
    Traversable
        The bundled SVG resource.

    Examples
    --------
    ```python
    icon = icon_resource("fit")
    ```

    """
    return files(__package__).joinpath("icons", f"{name}.svg")


__all__ = ["icon_resource", "shader_source"]
