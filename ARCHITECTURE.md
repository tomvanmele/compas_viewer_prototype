# Prototype architecture

## Decisions

1. Develop this in a separate local project so the new design can be read from top to bottom. When a boundary starts accumulating special cases, revisit the underlying design before adding features. Renaming, moving, or deleting prototype code is part of the work.
2. The base Viewer displays a COMPAS Core Scene and provides camera navigation. An application chooses the controls and their placement.
3. The bundled standard UI is an extension. It uses the same registration and layout API as the masonry example. Passing no extension argument loads the standard UI. Passing an empty collection builds the bare viewport. Supplying a collection builds from those contributions.
4. Core owns the scene hierarchy, bindings, placement, and authored appearance. The Viewer converts scene data to graphics resources. If a future slice exposes a poor fit in Core's scene-object contract, changing Core is an available design option. Evaluate that change at the Core boundary and update the affected tests and examples with it.
5. Add packages when they have work to do. This slice deliberately includes one scene converter and one graphics backend. It provides the smallest example that exercises scene display, navigation, and application composition.

## What lives where

| Code | Responsibility |
| --- | --- |
| `viewer.py` | Public Viewer and assembly point. Collects extensions, prepares a Core scene for display, and passes the layout to the Qt host. |
| `extensions/` | Public contribution types, setup-time registry, and layout definitions. One registry and one layout per Viewer. |
| `desktop/` | Qt window and viewport. The window turns action and panel definitions into Qt controls. The viewport translates input and owns the OpenGL context. |
| `interaction/` | Camera state, projection, and navigation math. |
| `rendering/` | Converts bound Core meshes into triangle data. The OpenGL renderer owns GPU buffers and drawing. |
| `standard/` | Stock UI actions, scene list, and standard placement. |
| `examples/masonry_viewer.py` | App-owned wall inventory and elevation action in an app-owned layout. |

## How an extension works

An extension implements `register(registry)`. Actions and panels have namespaced IDs. An action receives the Viewer facade. Menus, toolbars, and Python all call it through `viewer.run_action(id)`. An action can be available to scripts without appearing in a layout. A panel factory receives the same facade and returns a Qt widget. A layout places action and panel IDs around the centrally hosted viewport.

Features and placement can be separate extensions. The masonry example registers its elevation action and inventory panel in `MasonryExtension` and arranges them in `MasonryUI`. Viewer resolves IDs after all registrations and checks the layout before building the Qt window. Closing a window releases its GPU resources.

Scene conversion and camera math can be exercised separately from the Qt desktop. Each viewport has its own camera. Applications change the scene through Core and call `refresh_scene()`. That prepares the new geometry, then emits `viewer.scene_refreshed` so panels can reread the scene. The stock Scene panel uses that same public signal.

Layouts can reuse the stock `scene_panel()` and `register_view_actions()` independently of `DefaultViewerUI`. The masonry example registers the stock navigation actions and places just Fit Scene. Plugins are explicit Python objects supplied at setup time. This keeps the set of contributions and the window composition together at the application entry point.

## Baseline and review point

Use the bare Viewer, then compare the standard and masonry windows. Check that the extension API reads clearly, that the three layouts share the same viewport behavior, and that the files are easy to find from their responsibilities.

This slice draws visible, bound Core Mesh objects using their placement and a single color per occurrence. It establishes the setup-time extension API. Editing, selection, picking, persistence, and masonry calculations can each get their own small implementation once this structure has been reviewed. Keep decisions that change a boundary in this document alongside the code.

## Where later features belong

The target follows Document–View for window composition, Ports and Adapters between the editor and its hosts, and the Command pattern when undoable edits arrive. The rendering boundary follows the usual visualization pipeline from domain data to drawable primitives to a graphics backend.

- Put edits and shared selection in an `editor/` package once the first editing operation needs them. A Qt control and a Python caller should use the same editor operation. Keep saved revisions separate from undoable edits in a working document.
- Put file and revision adapters in `persistence/` when the prototype needs them. Keep Scene item references and their identity in Core.
- Extract type dispatch in `rendering/` when a second kind of scene object needs a converter. Review the typed Core pairing before adding a Viewer-side workaround.
- Keep a masonry assessment application separate. Its analysis stays callable from Python. Its Viewer integration contributes actions, panels, and later result visualization through the public extension API.
