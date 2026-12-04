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
| `viewer.py` | Public Viewer and assembly point. Collects extensions and connects the document editor and scene presenter to the Qt host. |
| `editor/` | Working document, reversible commands, undo and redo, and document change notifications. |
| `extensions/` | Public UI and rendering contributions, setup-time registry, and layout definitions. One registry and one layout per Viewer. |
| `desktop/` | Qt window and viewport. The window turns action and panel definitions into Qt controls. The viewport translates input and owns the OpenGL context. |
| `interaction/` | Camera state, projection, and navigation math. |
| `rendering/` | Holds the scene presenter, scene-object renderer pairings, CPU triangle data, and the OpenGL backend. |
| `standard/` | Stock UI actions, scene list, and standard placement. |
| `examples/masonry_viewer.py` | App-owned wall inventory and elevation action in an app-owned layout. |

## How an extension works

An extension implements `register(registry)`. Actions and panels have namespaced IDs. An action receives the Viewer facade. Menus, toolbars, and Python all call it through `viewer.run_action(id)`. An action can be available to scripts without appearing in a layout. A panel factory receives the same facade and returns a Qt widget. A layout places action and panel IDs around the centrally hosted viewport.

Features and placement can be separate extensions. The masonry example registers its elevation action and inventory panel in `MasonryExtension` and arranges them in `MasonryUI`. Viewer resolves IDs after all registrations and checks the layout before building the Qt window. Closing a window releases its GPU resources.

Layouts can reuse the stock `scene_panel()` and `register_view_actions()` independently of `DefaultViewerUI`. The masonry example registers the stock navigation actions and places just Fit Scene. Plugins are explicit Python objects supplied at setup time. This keeps the set of contributions and the window composition together at the application entry point.

## Document edits and presentation

`SceneDocument` holds the working Core Scene. `DocumentEditor` applies reversible commands and notifies its subscribers after changes commit. The standard Scene panel submits `RenameObject`. The Edit menu contributes Undo and Redo through the same action registry as the navigation controls. Python can execute the same command through `viewer.editor`.

`ScenePresenter` owns the current CPU geometry for a document. It delegates drawing to `SceneRenderer` when a change affects the scene's render data. A rename updates the Scene panel using `viewer.scene_refreshed` and reuses the prepared triangles. The Viewer wires those notifications to the desktop. An application that edits Core data directly can call `viewer.refresh_scene()` to rebuild presentation and clear the edit history, which only tracks commands sent to the editor.

## Scene-object and renderer pairing

Core pairs an item with its scene object, for example a `Mesh` with a `MeshObject`. The Viewer pairs the scene object with a drawing implementation. `rendering/scene_renderer.py` registers `MeshObject → MeshRenderer.draw` and chooses the most specific registered type for each visible object. `rendering/mesh.py` prepares the mesh's position and color data. `OpenGLRenderer` draws those triangle rows.

An extension can register its own pairing in `register(registry)` with `registry.scene_renderer.register(WallObject, WallRenderer.draw)`. Each Viewer has its own registrations. Duplicate registrations for the same type raise an error. The current renderer contract returns a float32 array with six columns per triangle vertex, three for world position and three for RGB.

## Baseline and review point

Use the bare Viewer, then compare the standard and masonry windows. Check that the extension API reads clearly, that the three layouts share the same viewport behavior, and that the files are easy to find from their responsibilities.

This slice draws visible, bound Core Mesh objects using their placement and a single color per occurrence. It establishes the setup-time extension API and a complete rename, undo, and redo path. Selection, picking, persistence, and masonry calculations can each get their own small implementation once this structure has been reviewed. Keep decisions that change a boundary in this document alongside the code.

## Where later features belong

The target follows Document–View for window composition, Ports and Adapters between the editor and its hosts, and the Command pattern for undoable edits. The rendering boundary follows the usual visualization pipeline from domain data to drawable primitives to a graphics backend.

- Add document edits and shared selection under `editor/`. A Qt control and a Python caller use the same editor operation. A persistence adapter will handle saved revisions alongside the working document's undo history.
- Put file and revision adapters in `persistence/` when the prototype needs them. Keep Scene item references and their identity in Core.
- Put new drawing implementations in `rendering/` and register them by scene-object type. Review the typed Core pairing before adding a Viewer-side workaround.
- Keep a masonry assessment application separate. Its analysis stays callable from Python. Its Viewer integration contributes actions, panels, and later result visualization through the public extension API.
