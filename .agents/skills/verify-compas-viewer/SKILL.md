---
name: verify-compas-viewer
description: Verify COMPAS Viewer prototype changes that depend on a matching Core checkout or on visible Qt/OpenGL behavior. Use for Core scene integration, rendering, picking, viewport navigation, and native UI checks.
---

# Verify the COMPAS Viewer prototype

Read the Viewer repository's [agent instructions](../../../AGENTS.md) and use the visible prototype checkout.

## Pair Core and Viewer

- Identify the Core revision paired with the Viewer branch being tested. Check the actual Python import with `python -c 'import compas; print(compas.__file__)'` and record the Core revision and Viewer revision. A compatible version number alone does not establish that the required Scene types and settings are present.
- If the sibling Core checkout is on a different branch, use an environment with the intended revision or expose a temporary source export through a process-local `PYTHONPATH`. Preserve the sibling checkout and its working changes. For the Mesh/Point/Circle checkpoint, the paired Core revision is `40d1f66a73e` on `initiative/scene-viewer-prototype`. Use the appropriate pairing for newer work.
- Start with the affected contract. For example, changes to object settings may warrant checking a generated control, its Core value, undo/redo, and save/reopen in one mixed scene.

## Verify visible behavior

- Offscreen Qt is suitable for document, dispatch, and layout logic. For macOS viewport, menu, toolbar, or picking changes, exercise the affected controls in an exposed desktop window with `QT_QPA_PLATFORM=cocoa` and the existing desktop tests. Use the Python-script entry point for the hands-on preview when appropriate.
- A viewport framebuffer can be correct while the composed window is wrong. For visual composition, inspect the actual visible window or a window capture. If the macOS capture call stalls, bound the run, then rerun the relevant native tests that do not require a capture and report which visual checks are unverified.
- Record the tested revisions, native and offscreen results, and whether a preview was left open.
