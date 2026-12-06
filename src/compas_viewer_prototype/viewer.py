"""Public Viewer facade and assembly point."""

from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from compas.scene import Scene

from .config import GridSettings
from .config import RenderMode
from .config import ViewerConfig
from .editor import DocumentChange
from .editor import DocumentEditor
from .editor import DocumentStore
from .editor import SceneDocument
from .extensions import ExtensionRegistry
from .extensions import Sidebar
from .extensions import ViewerExtension
from .interaction import View
from .persistence import SceneFileStore
from .rendering import ScenePresenter
from .theme import Appearance
from .theme import Theme
from .theme import ViewportColors

if TYPE_CHECKING:
    from PySide6.QtCore import SignalInstance
    from PySide6.QtWidgets import QMainWindow

    from .interaction import CameraSettings


class Viewer:
    """Display a scene document using the standard UI or a set of supplied extensions.

    Omit extensions for the standard UI. Pass an empty iterable for the bare
    viewport. An explicit list supplies the contributions for this instance.

    Call `show()` from a desktop Python session.

    Parameters
    ----------
    document
        The working scene document.
    config
        Optional window and viewport startup settings.
    store
        The document storage implementation, or the default archive store when omitted.
    document_path
        The path of the file backing the working document, if any.
    extensions
        The extensions supplying actions, panels, and renderers, or the stock UI when omitted.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add(Box(1, 1, 1).to_polygonal_surface().to_mesh())
    >>> viewer = Viewer(SceneDocument(scene))
    >>> viewer.set_view(View.TOP)
    >>> viewer.show()  # doctest: +SKIP

    """

    def __init__(
        self,
        document: SceneDocument,
        *,
        config: ViewerConfig | None = None,
        store: DocumentStore | None = None,
        document_path: Path | None = None,
        extensions: Iterable[ViewerExtension] | None = None,
    ) -> None:
        """Assemble the document editor, viewport, and configured window.

        Parameters
        ----------
        document
            The working scene document.
        config
            Optional window and viewport startup settings.
        store
            The document storage implementation, or the default archive store when omitted.
        document_path
            The path of the file backing the working document, if any.
        extensions
            The extensions supplying actions, panels, and renderers, or the stock UI when omitted.

        Examples
        --------
        ```python
        viewer = Viewer(document, config=ViewerConfig(appearance="light"))
        ```

        """
        self.config = config if config is not None else ViewerConfig()
        self.store = store if store is not None else SceneFileStore()
        if extensions is None:
            from .standard import DefaultViewerUI

            extensions = (DefaultViewerUI(),)
        registry = ExtensionRegistry()
        for extension in extensions:
            extension.register(registry)
        layout = registry.resolve_layout()
        self.editor = DocumentEditor(document)
        self._document_path = document_path
        self._selected_object_guids: tuple[UUID, ...] = ()
        self._scene_renderer = registry.scene_renderer
        self._presenter = ScenePresenter(document, self._scene_renderer, wireframe=self.config.viewport.initial_render_mode is RenderMode.WIREFRAME)

        from PySide6.QtGui import QSurfaceFormat
        from PySide6.QtWidgets import QApplication

        from .desktop.viewer_window import ViewerWindow
        from .desktop.viewport import Viewport
        from .desktop.viewport import surface_format

        app = QApplication.instance()
        if app is None:
            QSurfaceFormat.setDefaultFormat(surface_format(self.config.viewport.samples))
            app = QApplication([])
        if not isinstance(app, QApplication):
            raise TypeError("Viewer needs a Qt GUI application.")
        self._app = app
        self._viewport = Viewport(self._presenter.drawing, self.config.viewport)
        self._viewport.object_picked.connect(self._pick_object)
        self._actions = dict(registry.actions)
        self._window = ViewerWindow(self._viewport, layout.title, self.config.window, self.config.appearance)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._window.build_layout(self, registry, layout)

    @property
    def window(self) -> "QMainWindow":
        """The main window, suitable as the parent for extension dialogs.

        Returns
        -------
        QMainWindow
            The main window, suitable as the parent for extension dialogs.

        Examples
        --------
        ```python
        viewer.window
        ```

        """
        return self._window

    @property
    def scene(self) -> Scene:
        """The Core scene in the active document.

        Returns
        -------
        Scene
            The Core scene in the active document.

        Examples
        --------
        ```python
        viewer.scene
        ```

        """
        return self.editor.document.scene

    @property
    def document_path(self) -> Path | None:
        """The file backing the current document, if it has been opened or saved.

        Returns
        -------
        Path | None
            The file backing the current document, if it has been opened or saved.

        Examples
        --------
        ```python
        viewer.document_path
        ```

        """
        return self._document_path

    @property
    def has_unsaved_changes(self) -> bool:
        """Whether a working document has edits or content that has never been saved.

        Returns
        -------
        bool
            Whether a working document has edits or content that has never been saved.

        Examples
        --------
        ```python
        viewer.has_unsaved_changes
        ```

        """
        return self.editor.is_modified or (self.document_path is None and bool(self.scene.objects or self.scene.annotations))

    @property
    def render_mode(self) -> RenderMode:
        """Return the active viewport rendering mode.

        Returns
        -------
        RenderMode
            The current Wireframe, Flat Color, Lit, or Ghosted setting.

        Examples
        --------
        ```python
        mode = viewer.render_mode
        ```

        """
        return self._viewport.render_mode

    @property
    def view(self) -> View:
        """The camera's current view preset.

        Returns
        -------
        View
            The camera's current view preset.

        Examples
        --------
        ```python
        viewer.view
        ```

        """
        return self._viewport.view

    @property
    def field_of_view(self) -> float:
        """The camera's perspective field of view in degrees.

        Returns
        -------
        float
            The camera's perspective field of view in degrees.

        Examples
        --------
        ```python
        viewer.field_of_view
        ```

        """
        return self._viewport.field_of_view

    @property
    def camera_settings(self) -> "CameraSettings":
        """The current settings for this viewer's camera.

        Returns
        -------
        CameraSettings
            The current settings for this viewer's camera.

        Examples
        --------
        ```python
        viewer.camera_settings
        ```

        """
        return self._viewport.camera_settings

    @property
    def grid_settings(self) -> GridSettings:
        """The current world grid settings.

        Returns
        -------
        GridSettings
            The current world grid settings.

        Examples
        --------
        ```python
        viewer.grid_settings
        ```

        """
        return self._viewport.grid_settings

    @property
    def appearance(self) -> Appearance:
        """The appearance mode used for the window and default viewport colors.

        Returns
        -------
        Appearance
            The appearance mode used for the window and default viewport colors.

        Examples
        --------
        ```python
        viewer.appearance
        ```

        """
        return self._window.appearance

    @property
    def viewport_colors(self) -> ViewportColors:
        """The color overrides for this viewport.

        Returns
        -------
        ViewportColors
            The color overrides for this viewport.

        Examples
        --------
        ```python
        viewer.viewport_colors
        ```

        """
        return self._viewport.colors

    @property
    def viewport_base_theme(self) -> Theme:
        """The palette used as the default for viewport colors.

        Returns
        -------
        Theme
            The palette used as the default for viewport colors.

        Examples
        --------
        ```python
        viewer.viewport_base_theme
        ```

        """
        return self._viewport.base_theme

    @property
    def scene_refreshed(self) -> "SignalInstance":
        """Signal emitted after Viewer has applied a document change.

        Returns
        -------
        SignalInstance
            Signal emitted after Viewer has applied a document change.

        Examples
        --------
        ```python
        viewer.scene_refreshed
        ```

        """
        return self._window.scene_refreshed

    @property
    def selection_changed(self) -> "SignalInstance":
        """Signal emitted when the selected scene-object GUIDs change.

        Returns
        -------
        SignalInstance
            Signal emitted when the selected scene-object GUIDs change.

        Examples
        --------
        ```python
        viewer.selection_changed
        ```

        """
        return self._window.selection_changed

    @property
    def selected_object_guids(self) -> tuple[UUID, ...]:
        """The selected scene-object GUIDs in selection order.

        Returns
        -------
        tuple[UUID, ...]
            The selected scene-object GUIDs in selection order.

        Examples
        --------
        ```python
        viewer.selected_object_guids
        ```

        """
        return self._selected_object_guids

    @property
    def selected_object_guid(self) -> UUID | None:
        """The first selected scene-object GUID, if any.

        Returns
        -------
        UUID | None
            The first selected scene-object GUID, if any.

        Examples
        --------
        ```python
        viewer.selected_object_guid
        ```

        """
        return self._selected_object_guids[0] if self._selected_object_guids else None

    @property
    def is_isolated(self) -> bool:
        """Whether the viewport is showing an isolated selection.

        Returns
        -------
        bool
            Whether the viewport is showing an isolated selection.

        Examples
        --------
        ```python
        viewer.is_isolated
        ```

        """
        return self._presenter.is_isolated

    def select_object(self, guid: UUID | None) -> None:
        """Select one object or clear the selection.

        Parameters
        ----------
        guid
            The scene occurrence identifier, or None to clear the selection.

        Examples
        --------
        ```python
        viewer.select_object(occurrence.guid)
        ```

        """
        self.select_objects((guid,) if guid is not None else ())

    def select_objects(self, guids: Iterable[UUID]) -> None:
        """Set the selected objects, preserving the supplied order.

        Parameters
        ----------
        guids
            The scene occurrence identifiers.

        Examples
        --------
        ```python
        viewer.select_objects((base.guid, cover.guid))
        ```

        """
        selection = tuple(dict.fromkeys(guids))
        highlights = self._presenter.highlighted_objects(selection)
        self._viewport.set_selected(highlights)
        if selection != self._selected_object_guids:
            self._selected_object_guids = selection
            self.selection_changed.emit()

    def toggle_grid(self) -> None:
        """Show or hide the viewport grid and axes.

        Examples
        --------
        ```python
        viewer.toggle_grid()
        ```

        """
        self._viewport.toggle_grid()

    def new_document(self) -> None:
        """Replace the working document with an empty scene and clear the edit history.

        Examples
        --------
        ```python
        viewer.new_document()
        ```

        """
        self._replace_document(SceneDocument(Scene(context=self.scene.context)), None)

    def open_document(self, path: Path) -> None:
        """Load and present a working document from the supplied path.

        Parameters
        ----------
        path
            The file containing the scene and all bound items.

        Examples
        --------
        ```python
        viewer.open_document(Path("survey.compasscene"))
        ```

        """
        self._replace_document(self.store.load(path), path)

    def save_document(self, path: Path | None = None) -> None:
        """Save to the supplied path or the file backing the current document.

        Parameters
        ----------
        path
            The output path, or None to reuse the current document path.

        Examples
        --------
        ```python
        viewer.save_document(Path("survey.compasscene"))
        ```

        """
        path = path if path is not None else self._document_path
        if path is None:
            raise ValueError("Choose a file path before saving a new document.")
        self.store.save(self.editor.document, path)
        self._document_path = path
        self.editor.mark_saved()

    def run_action(self, action_id: str) -> None:
        """Run a registered action, including actions without a UI control.

        Parameters
        ----------
        action_id
            The ID of a registered Viewer action.

        Examples
        --------
        ```python
        viewer.run_action("viewer.fit")
        ```

        """
        self._actions[action_id].run(self)

    def fit_scene(self) -> None:
        """Frame the displayed scene geometry.

        Examples
        --------
        ```python
        viewer.fit_scene()
        ```

        """
        self._viewport.fit_scene()

    def focus_selected(self) -> None:
        """Frame the visible selected geometry, including descendants of selected groups.

        Examples
        --------
        ```python
        viewer.focus_selected()
        ```

        """
        drawing = self._presenter.drawing
        visible = self._presenter.highlighted_objects(self._selected_object_guids)
        if visible:
            self._viewport.fit(drawing.positions(frozenset(visible)))

    def isolate_selected(self) -> None:
        """Show and frame the visible selected geometry in the viewport.

        Examples
        --------
        ```python
        viewer.isolate_selected()
        ```

        """
        if self._selected_object_guids:
            self._set_isolation(self._selected_object_guids)

    def end_isolation(self) -> None:
        """Restore and frame the whole visible scene.

        Examples
        --------
        ```python
        viewer.end_isolation()
        ```

        """
        if self.is_isolated:
            self._set_isolation(())

    def set_view(self, view: View) -> None:
        """Choose a camera preset.

        Parameters
        ----------
        view
            The requested camera preset.

        Examples
        --------
        ```python
        viewer.set_view(View.TOP)
        ```

        """
        self._viewport.set_view(view)

    def set_render_mode(self, mode: RenderMode) -> None:
        """Change the viewport rendering mode.

        Parameters
        ----------
        mode
            The mode to apply to the current viewport.

        Examples
        --------
        ```python
        viewer.set_render_mode(RenderMode.WIREFRAME)
        ```

        """
        if mode is self.render_mode:
            return
        if self._presenter.set_wireframe(mode is RenderMode.WIREFRAME):
            self._viewport.set_drawing(self._presenter.drawing)
            self.select_objects(self._selected_object_guids)
        self._viewport.set_render_mode(mode)
        self._window.render_mode_changed.emit()

    def set_field_of_view(self, degrees: float) -> None:
        """Change the perspective field of view.

        Parameters
        ----------
        degrees
            The perspective field of view in degrees.

        Examples
        --------
        ```python
        viewer.set_field_of_view(55)
        ```

        """
        self._viewport.set_field_of_view(degrees)

    def set_camera_settings(self, settings: "CameraSettings") -> None:
        """Apply settings to this viewer's camera.

        Parameters
        ----------
        settings
            The authored camera state to apply to this viewport.

        Examples
        --------
        ```python
        viewer.set_camera_settings(viewer.camera_settings.with_view(View.FRONT))
        ```

        """
        self._viewport.set_camera_settings(settings)

    def set_grid_settings(self, settings: GridSettings) -> None:
        """Replace the viewport grid settings.

        Parameters
        ----------
        settings
            The visibility, spacing, and interval count for the grid.

        Examples
        --------
        ```python
        viewer.set_grid_settings(GridSettings(spacing=0.5, steps=12))
        ```

        """
        self._viewport.set_grid_settings(settings)

    def set_appearance(self, appearance: Appearance) -> None:
        """Choose system, light, or dark mode.

        Parameters
        ----------
        appearance
            The system, light, or dark appearance mode.

        Examples
        --------
        ```python
        viewer.set_appearance("dark")
        ```

        """
        self._window.set_appearance(appearance)

    def set_viewport_colors(self, colors: ViewportColors) -> None:
        """Apply explicit viewport colors over the active theme.

        Parameters
        ----------
        colors
            The viewport color overrides.

        Examples
        --------
        ```python
        viewer.set_viewport_colors(ViewportColors(background=(0.1, 0.2, 0.3)))
        ```

        """
        self._viewport.set_colors(colors)

    def has_sidebar(self, side: Sidebar) -> bool:
        """Whether the extension layout places a sidebar on this side.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Returns
        -------
        bool
            True when the requested sidebar is present.

        Examples
        --------
        ```python
        has_scene_panel = viewer.has_sidebar("right")
        ```

        """
        return self._window.has_sidebar(side)

    def toggle_sidebar(self, side: Sidebar) -> None:
        """Show or hide the sidebar placed on this side by the layout.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Examples
        --------
        ```python
        viewer.toggle_sidebar("right")
        ```

        """
        self._window.toggle_sidebar(side)

    def refresh_scene(self) -> None:
        """Display edits made directly to the Core scene.

        Examples
        --------
        ```python
        occurrence.show = False
        viewer.refresh_scene()
        ```

        """
        self.editor.refresh_scene()

    def show(self) -> None:
        """Show the window and run Qt when the caller has no active event loop.

        Examples
        --------
        ```python
        viewer.show()
        ```

        """
        self._window.show()
        self._viewport.setFocus()
        if self._app.thread().loopLevel() == 0:
            self._app.exec()

    def _replace_document(self, document: SceneDocument, path: Path | None) -> None:
        """Build the replacement drawing before installing the new document.

        Parameters
        ----------
        document
            The working scene document.
        path
            The new document path, or None for an untitled document.

        Examples
        --------
        ```python
        viewer._replace_document(document, Path("survey.compasscene"))
        ```

        """
        presenter = ScenePresenter(document, self._scene_renderer, wireframe=self.render_mode is RenderMode.WIREFRAME)
        self._unsubscribe_editor()
        self.editor = DocumentEditor(document)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._document_path = path
        self._presenter = presenter
        self._viewport.set_drawing(presenter.drawing)
        self.select_object(None)
        self.fit_scene()
        self.scene_refreshed.emit()

    def _document_changed(self, change: DocumentChange) -> None:
        """Update the presentation and notify UI controls about a document edit.

        Parameters
        ----------
        change
            The part of the working document that changed.

        Examples
        --------
        ```python
        viewer._document_changed(DocumentChange.SCENE)
        ```

        """
        if self._presenter.refresh(change):
            self._viewport.set_drawing(self._presenter.drawing)
            self.select_objects(guid for guid in self._selected_object_guids if guid in self.scene.object_store)
        self.scene_refreshed.emit()

    def _set_isolation(self, selection: tuple[UUID, ...]) -> None:
        """Update viewport isolation and its framing.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.

        Examples
        --------
        ```python
        viewer._set_isolation((occurrence.guid,))
        ```

        """
        if self._presenter.isolate(selection):
            self._viewport.set_drawing(self._presenter.drawing)
            self.select_objects(self._selected_object_guids)
            self.fit_scene()
            self._window.isolation_changed.emit()

    def _pick_object(self, guid: UUID | None, extend: bool) -> None:
        """Apply the selection change generated by a viewport click.

        Parameters
        ----------
        guid
            The occurrence under the cursor, if one was picked.
        extend
            Whether to toggle the hit occurrence in the existing selection.

        Examples
        --------
        ```python
        viewer._pick_object(occurrence.guid, extend=True)
        ```

        """
        if not extend:
            self.select_object(guid)
        elif guid is not None:
            if guid in self._selected_object_guids:
                self.select_objects(selected for selected in self._selected_object_guids if selected != guid)
            else:
                self.select_objects((*self._selected_object_guids, guid))
