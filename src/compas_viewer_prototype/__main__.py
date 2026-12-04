"""Open the prototype with a small scene."""

import argparse

from compas.colors import Color
from compas.geometry import Box, Translation
from compas.scene import Scene

from . import SceneDocument, Viewer


def main() -> None:
    """Run the standard Viewer or its bare viewport."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bare", action="store_true", help="Open a viewport without window contributions.")
    args = parser.parse_args()

    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    scene.add(mesh, name="Blue block", color=Color.from_hex("#3A709C"))
    second = scene.add(mesh, name="Clay block", color=Color.from_hex("#BB7654"))
    second.transformation = Translation.from_vector([1.4, 0.4, 0.3])
    Viewer(SceneDocument(scene), extensions=() if args.bare else None).show()


if __name__ == "__main__":
    main()
