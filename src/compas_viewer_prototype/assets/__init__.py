"""Resources bundled with the Viewer package."""

from importlib.resources import files


def shader_source(name: str) -> str:
    """Read a bundled GLSL shader."""
    return files(__package__).joinpath("shaders", name).read_text(encoding="utf-8")


__all__ = ["shader_source"]
