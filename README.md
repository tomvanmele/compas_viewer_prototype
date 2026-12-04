# COMPAS Viewer Prototype

A separate, small desktop project for trying an extensible Viewer architecture. The three examples use the same Core Scene and viewport APIs. The window layout comes from extensions.

## Run it

Use Python 3.12 or newer in an environment with a working desktop OpenGL driver.

```sh
python -m pip install -e ../compas -e '.[dev]'
python -m compas_viewer_prototype
python -m compas_viewer_prototype --bare
python -m compas_viewer_prototype path/to/model.compasscene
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
| Click a mesh or Scene row | Select and highlight the mesh |

Keyboard navigation works while the viewport has focus. The standard profile adds a View menu, a navigation toolbar, and an editable Scene tree. Double-click an object name to rename it. Undo and Redo are in the Edit menu. The masonry example supplies its own layout with a wall inventory and a Wall Elevation action and reuses the standard Fit Scene action. It uses sample blocks to demonstrate the UI extension API.

## Edit object settings

Select one or more objects in the Scene tree to edit their name, visibility, and base color in **Object Settings** below it. Drag the divider beside the viewport to resize the sidebar. Drag the horizontal divider inside the sidebar to resize the settings area. The settings start at one-third of the sidebar height and scroll when needed. Use Shift-click in the viewport to add or remove objects from the selection. Selecting a group highlights its drawable children. When selected objects have different values, the panel shows a mixed value. A change applies to the selection in one Undo/Redo step.

Visibility and base color use the editable attributes declared by the sibling COMPAS Core checkout.

## Menus

| Menu | Actions |
| --- | --- |
| File | New Document, Open Document, Save Document, and Save Document As. New and Open prompt when the current document has unsaved changes. |
| Edit | Undo, Redo, Delete Selected, Hide Selected, and Show All. Undo restores deleted hierarchies, sibling positions, and shared item bindings. |
| View | Camera presets, Fit Scene, Focus Selected, Toggle Grid, and sidebar toggles. Camera Settings, Grid Settings, Theme, and Viewport Colors open dialogs. |
| Select | Select by an object name substring, a base color from the scene, or an exact scene-object type. Invert Selection selects the remaining scene objects. |

Focus Selected frames the visible selected geometry, including the drawable descendants of selected groups. Hide Selected and Show All are reversible document edits. The stock Scene panel occupies the right sidebar. The left toggle is enabled in layouts that place a panel on the left.

## Configure and save

Pass a `ViewerConfig` to set the initial window size and appearance (`system`, `light`, or `dark`). `ViewportConfig` sets the initial view, optional background override, grid visibility and spacing, and multisampling count (four samples by default). Camera Settings changes the view preset and perspective field of view. Grid Settings changes visibility, spacing, and interval count. The XY grid defaults to one-unit spacing and extends from −10 to +10 on each axis. Theme sets System, Light, or Dark appearance. Viewport Colors overrides the background, grid, axes, and selection highlight, with a reset per color. These are settings for the current window. The File menu opens and saves `.compasscene` files. These files contain the Core scene description and its bound items. Custom apps can supply their own `DocumentStore` to the Viewer constructor.

## Verify the baseline

`python -m pytest` checks document editing and undo, scene-object renderer dispatch, menu and toolbar bindings, and replaceable layouts. Tests use Qt's offscreen platform by default. On a macOS desktop, run `QT_QPA_PLATFORM=cocoa python -m pytest` to also verify the visible OpenGL window in all three profiles.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design decisions, package map, and review point for the next slice.
