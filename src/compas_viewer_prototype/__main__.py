"""Open the prototype with a small scene."""

import argparse
from pathlib import Path

from compas.colors import Color
from compas.geometry import Box, Circle, Point, Translation
from compas.scene import Scene

from . import SceneDocument, Viewer
from .persistence import SceneFileStore


def main() -> None:
    """Run the standard Viewer or its bare viewport."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bare", action="store_true", help="Open a viewport without window contributions.")
    parser.add_argument("document", nargs="?", type=Path, help="Open a .compasscene document.")
    args = parser.parse_args()
    store = SceneFileStore()
    document = store.load(args.document) if args.document else _example_document()
    Viewer(document, store=store, document_path=args.document, extensions=() if args.bare else None).show()


def _example_document() -> SceneDocument:
    scene = Scene()
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    blocks = scene.add_group("Blocks")
    blocks.add(mesh, name="Blue block", color=Color.from_hex("#3A709C"))
    second = blocks.add(mesh, name="Clay block", color=Color.from_hex("#BB7654"))
    second.transformation = Translation.from_vector([1.4, 0.4, 0.3])
    scene.add(Point(-0.9, 0.5, 0.7), name="Survey point", color=Color.from_hex("#D94683"), pointsize=12.0)
    circle = Circle(0.55)
    circle.center = [0.1, 1.6, 0.55]
    scene.add(circle, name="Survey circle", color=Color.from_hex("#008C82"), stroke_width=3.0)
    return SceneDocument(scene)


if __name__ == "__main__":
    main()
