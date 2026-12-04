# COMPAS Viewer Prototype

A separate, small desktop project for trying an extensible Viewer architecture. The three examples use the same Core Scene and viewport APIs. The window layout comes from extensions.

## Run it

Use Python 3.12 or newer in an environment with a working desktop OpenGL driver.

```sh
python -m pip install -e '.[dev]'
python -m compas_viewer_prototype
python -m compas_viewer_prototype --bare
python examples/masonry_viewer.py
python -m pytest
```

| Input | Result |
| --- | --- |
| Right-drag | Orbit |
| Shift-right-drag or middle-drag | Pan |
| Scroll | Zoom |
| 1, 2, 3, 4 | Perspective, Top, Front, Right |
| H | Fit Scene |

Keyboard navigation works while the viewport has focus. The standard profile adds a View menu, a navigation toolbar, and a live scene list. The masonry example supplies its own layout with a wall inventory and a Wall Elevation action and reuses the standard Fit Scene action. It uses sample blocks to demonstrate the UI extension API.

## Verify the baseline

`python -m pytest` checks the plugin registry, menu and toolbar bindings, live scene panel, and replaceable layouts. Tests use Qt's offscreen platform by default. On a macOS desktop, run `QT_QPA_PLATFORM=cocoa python -m pytest` to also verify the visible OpenGL window in all three profiles.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design decisions, package map, and review point for the next slice.
