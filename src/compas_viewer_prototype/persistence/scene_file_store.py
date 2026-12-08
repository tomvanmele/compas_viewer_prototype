"""Store a Core scene and its independently serialized bindings in one file."""

from contextlib import nullcontext
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED
from zipfile import BadZipFile
from zipfile import ZipFile

from compas.data import Data
from compas.data import DecoderError
from compas.data import json_dumps
from compas.data import json_loads
from compas.geometry import brep_json_context
from compas.scene import Scene

from ..editor import SceneDocument


class SceneFileStore:
    """Read and write .compasscene archives.

    Parameters
    ----------
    brep_backend
        Receiving BRep codec key for archive loads. When omitted, inherit the active Core JSON context.

    Examples
    --------
    >>> document = SceneDocument(Scene(name="Wall", context="ViewerPrototype"))
    >>> store = SceneFileStore()
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "wall.compasscene"
    ...     store.save(document, path)
    ...     reopened = store.load(path)
    >>> reopened.scene.name
    'Wall'

    """

    suffix = ".compasscene"

    def __init__(self, *, brep_backend: str | None = None) -> None:
        """Configure the receiving backend for BRep items in archives.

        Parameters
        ----------
        brep_backend
            Name of the receiving codec registered with Core, such as `"occ"`.

        Examples
        --------
        >>> store = SceneFileStore(brep_backend="occ")

        """
        self._brep_backend = brep_backend

    def load(self, path: Path) -> SceneDocument:
        """Load a scene with its document-owned item store, including unplaced data.

        Parameters
        ----------
        path
            The filesystem path used by the operation.

        Returns
        -------
        SceneDocument
            The loaded document with all referenced items bound.

        Examples
        --------
        >>> document = SceneDocument(Scene(name="Survey", context="ViewerPrototype"))
        >>> store = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     reopened = store.load(path)
        >>> reopened.scene.name
        'Survey'

        """
        try:
            with ZipFile(path) as archive:
                scene = json_loads(archive.read("scene.json").decode("utf-8"))
                codec = nullcontext() if self._brep_backend is None else brep_json_context(backend=self._brep_backend)
                with codec:
                    items = json_loads(archive.read("items.json").decode("utf-8"))
        except (BadZipFile, KeyError) as error:
            raise ValueError(f"Invalid COMPAS scene archive: {path.name}.") from error
        except DecoderError as error:
            raise ValueError(f"Could not decode {path.name}: {error}") from error
        if not isinstance(scene, Scene):
            raise TypeError("The archive member scene.json must contain a Core Scene.")
        if not isinstance(items, list) or not all(isinstance(item, Data) for item in items):
            raise TypeError("The archive member items.json must contain a list of COMPAS Data objects.")
        item_store = {item.guid: item for item in items}
        if len(item_store) != len(items):
            raise ValueError("Duplicate item GUID in the scene archive.")
        document = SceneDocument(scene, item_store=item_store)
        _check_bindings(scene)
        return document

    def save(self, document: SceneDocument, path: Path) -> None:
        """Atomically save the scene and every item in the document store.

        Parameters
        ----------
        document
            The working scene document.
        path
            The filesystem path used by the operation.

        Examples
        --------
        >>> scene = Scene(context="ViewerPrototype")
        >>> document = SceneDocument(scene)
        >>> store = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     saved = path.is_file()
        >>> saved
        True

        """
        scene = document.scene
        _check_bindings(scene)
        description = json_dumps(scene)
        bindings = json_dumps(list(document.item_store.values()))
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("scene.json", description)
                archive.writestr("items.json", bindings)
            staged.replace(path)


def _check_bindings(scene: Scene) -> set[UUID]:
    """Validate and collect the item GUIDs referenced by a scene.

    Parameters
    ----------
    scene
        The Core scene.

    Returns
    -------
    set[UUID]
        The GUIDs referenced by scene objects and annotations.

    Examples
    --------
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add_group("Assembly")
    >>> _check_bindings(scene)
    set()

    """
    items = scene.item_store
    referenced = set()
    for entry in chain(scene.object_store.values(), scene.annotations):
        guid = entry.item_guid
        if guid is None:
            continue
        if guid not in items:
            raise ValueError(f"{entry.name!r} (scene entry {entry.guid}) references missing item {guid}.")
        referenced.add(guid)
    return referenced
