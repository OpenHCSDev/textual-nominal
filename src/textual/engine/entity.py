"""Scene-graph Entity base class for the Arena Terminal Engine.

Replaces browser-modeled document nodes with a pure C3 multiple-inheritance actor
combining Materialized shader decks, SpatialHull geometry traits, PaintNode
alpha inheritance, MessagePump MRO event routing, and OwnDeclarations keymaps.

Web-dev abstractions (DEFAULT_CSS, CSS, CSS_PATH, SCOPED_CSS, DEFAULT_CLASSES,
COMPONENT_CLASSES, classes=, .styles, and CSS selector string queries) fail
loudly with TypeError.
"""
from __future__ import annotations


import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from functools import cached_property, lru_cache, partial
from typing import TYPE_CHECKING, ClassVar, Literal, Self, TypeVar, overload
from weakref import ReferenceType, ref

import rich.repr
from formbridge.key_declarations import KeymapClaim, TextEntryMode
from formbridge.navigation_commands import NavigationCommand
from metaclass_registry.descendants import Descendants
from metaclass_registry.own_declarations import OwnDeclarations
from rich.pretty import Pretty
from rich.tree import Tree
from ui_theme.scheme import ColourScheme

from textual._compat import cached_property as textual_cached_property
from textual._context import NoActiveAppError, active_message_pump
from textual._node_list import NodeList
from textual._paint_state import PaintLayer, PaintNode
from textual._styles_cache import FramePaint
from textual._types import WatchCallbackType
from textual.binding import (
    Binding,
    BindingsMap,
    BindingType,
    CommandBinding,
    MethodBinding,
    ModeBinding,
)
from textual.engine.hull import SpatialHull
from textual.engine.material import (
    DEFAULT_SCHEME,
    BoundMaterial,
    Materialized,
    SurfacePart,
    bind_material,
)
from textual.engine.query import (
    EntityQuery,
    NoMatches,
    QueryTarget,
    TooManyMatches,
    WrongType,
    require_nominal_entity_type,
)
from textual.engine.scalars import Edges, Scalar
from textual.geometry import NULL_SPACING, Region, Size
from textual.message_pump import MessagePump
from textual.reactive import Reactive, ReactiveError, _Mutated, _StoredReactiveAccess, _watch
from textual.renderables.blank import Blank
from textual.timer import Timer
from textual.walk import walk_breadth_first, walk_depth_first
from textual.worker_manager import WorkerManager

if TYPE_CHECKING:
    from _typeshed import SupportsRichComparison

    from textual._activation import Activation
    from textual.app import App
    from textual.await_remove import AwaitRemove
    from textual.events import Key
    from textual.layout import Layout
    from textual.screen import Screen
    from textual.visual import Visual
    from textual.widget import Widget
    from textual.worker import ResultType, Worker, WorkType

WalkMethod = Literal["depth", "breadth"]
ReactiveValue = TypeVar("ReactiveValue")
WalkTarget = TypeVar("WalkTarget", bound="Entity")

_IDENTIFIER_PATTERN = re.compile(r"^[a-zA-Z_-][a-zA-Z0-9_-]*$")

FORBIDDEN_WEB_CLASS_ATTRS: tuple[str, ...] = (
    "DEFAULT_CSS",
    "CSS",
    "CSS_PATH",
    "SCOPED_CSS",
    "DEFAULT_CLASSES",
    "COMPONENT_CLASSES",
)


class BadIdentifier(Exception):
    """Raised when an entity identifier contains malformed characters."""


class SceneError(Exception):
    """Base error for scene-graph hierarchy violations."""


class NoScreen(SceneError):
    """Raised when an unmounted entity queries its enclosing viewport scene."""


def check_identifiers(description: str, *names: str) -> None:
    """Validate scene-node identifiers strictly."""
    matcher = _IDENTIFIER_PATTERN.fullmatch
    for name in names:
        if matcher(name) is None:
            raise BadIdentifier(
                f"{name!r} is an invalid {description}; "
                "identifiers must start with a letter, underscore, or hyphen and contain only [a-zA-Z0-9_-]."
            )


@rich.repr.auto
class Entity(Materialized, SpatialHull, PaintNode, MessagePump, OwnDeclarations, Descendants):
    """Authoritative scene-graph actor and C3 capability root."""

    _name: str | None = None
    _id: str | None = None
    _geometry_revision: int = 0
    _subtree_style_revision: int = 0

    BINDING_GROUP_TITLE: ClassVar[str | None] = None
    BINDINGS: ClassVar[list[BindingType]] = []
    HELP: ClassVar[str | None] = None

    _inherit_bindings: ClassVar[bool] = True
    _own_bindings: ClassVar[BindingsMap] = BindingsMap()
    _merged_bindings: ClassVar[BindingsMap] = BindingsMap()
    _declared_key_bindings: ClassVar[tuple[MethodBinding, ...]] = ()
    _own_key_families: ClassVar[tuple[type[NavigationCommand], ...]] = ()
    key_families: ClassVar[tuple[type[NavigationCommand], ...]] = ()
    _reactives: ClassVar[dict[str, Reactive[object]]] = {}
    _computes: ClassVar[frozenset[str]] = frozenset()
    _reactive_accessors: ClassVar[dict[str, _StoredReactiveAccess[object]]] = {}

    is_container: bool = False
    expand: bool = False
    shrink: bool = False

    def __init_subclass__(
        cls,
        *,
        inherit_bindings: bool = True,
        key_families: tuple[type[NavigationCommand], ...] = (),
        **unexpected_web_kwargs: object,
    ) -> None:
        if unexpected_web_kwargs:
            bad = ", ".join(sorted(unexpected_web_kwargs))
            raise TypeError(
                f"{cls.__name__} passed unsupported web-DOM class keyword(s) ({bad}); "
                "compose capabilities via C3 multiple inheritance instead."
            )
        for forbidden in FORBIDDEN_WEB_CLASS_ATTRS:
            if forbidden in cls.__dict__:
                raise TypeError(
                    f"{cls.__name__} defines removed web-CSS attribute {forbidden!r}; "
                    "declare spatial traits and materials via C3 base classes (SpatialHull / Materialized)."
                )

        cls._own_key_families = key_families
        cls.key_families = cls.declared_union("_own_key_families")
        super().__init_subclass__()

        reactives: dict[str, Reactive[object]] = {}
        for base in reversed(cls.__mro__):
            for attr_name, attr_val in base.__dict__.items():
                if isinstance(attr_val, Reactive):
                    reactives[attr_name] = attr_val
        cls._reactives = reactives

        cls._inherit_bindings = inherit_bindings
        cls._own_bindings = BindingsMap(cls.__dict__.get("BINDINGS", []))
        cls._declared_key_bindings = cls.__dict__.get("_declared_key_bindings", ())
        cls._merged_bindings = cls._merge_bindings()

        compute_methods = frozenset(
            name for name in dir(cls) if name.startswith(("_compute_", "compute_"))
        )
        cls._computes = frozenset(name.lstrip("_")[8:] for name in compute_methods)
        cls._reactive_accessors = {
            name: reactive._bind_access(compute_methods)
            for name, reactive in reactives.items()
        }

    def __init__(
        self,
        *,
        name: str | None = None,
        id: str | None = None,
    ) -> None:
        self._name = name
        self._id: str | None = None
        if id is not None:
            check_identifiers("id", id)
            self._id = id
        self._look_overrides: dict[object, type[Materialized]] = {}
        self._hull_override = None
        self._hull_proxy = None
        self._material_override = None
        self._displayed: bool = type(self).starts_displayed
        self._own_visible: bool | None = None if type(self).starts_visible else False
        self._display_constraints: set[str] | None = None
        self._pruning: bool = False
        self._trap_focus: bool = False
        self._auto_refresh: float | None = None
        self._auto_refresh_timer: Timer | None = None
        self._reactive_connect: dict[str, tuple[MessagePump, object]] | None = None
        self._screen_reference: tuple[int, ReferenceType[Screen[object]]] | None = None
        super().__init__()

    # --- Material & Hull Integration ---

    def active_colour_scheme(self) -> ColourScheme:
        try:
            return self.app.colour_scheme
        except (NoActiveAppError, AttributeError):
            return DEFAULT_SCHEME

    @property
    def bound_material(self) -> BoundMaterial:
        return bind_material(
            self.effective_material(),
            self.active_colour_scheme(),
            self.geometry.box_gutter,
        )

    @property
    def paint_layer(self) -> PaintLayer:
        return self.bound_material

    @property
    def frame_paint(self) -> FramePaint:
        return self.bound_material

    @property
    def border(self) -> Edges:
        return bind_material(
            self.effective_material(),
            self.active_colour_scheme(),
            NULL_SPACING,
        ).border

    def _style_geometry_updated(self, geometry: bool) -> bool:
        if geometry:
            self._geometry_revision += 1
        return geometry

    def apply_native_layout(self) -> None:
        """Cooperative C3 registration hook for intrinsic spatial configuration."""

    def _on_hull_override_changed(self) -> None:
        self._bump_revision(geometry=True)
        self._style_geometry_updated(True)
        self.refresh(layout=True)

    def _on_shader_override_changed(self, affects_hull: bool) -> None:
        self._bump_revision(geometry=affects_hull)
        self._style_geometry_updated(affects_hull)
        self._update_paint_state()
        self.refresh(repaint=True, layout=affects_hull)

    def _bump_revision(self, *, geometry: bool) -> None:
        Entity._subtree_style_revision += 1
        rev = Entity._subtree_style_revision
        for ancestor in self.walk_ancestors(with_self=True):
            ancestor._subtree_style_revision = rev
            if geometry:
                ancestor._geometry_revision += 1

    def _invalidate_subtree_geometry(self) -> None:
        for ancestor in self.walk_ancestors(with_self=True):
            ancestor._geometry_revision += 1

    def find_component_owner(self, name: str) -> Entity | None:
        for ancestor in self.walk_ancestors(with_self=True):
            if name in type(ancestor).compiled_shader_deck().parts:
                return ancestor
        return None

    def get_component_styles(self, *names: str | SurfacePart) -> BoundMaterial:
        scheme = self.active_colour_scheme()
        deck = type(self).compiled_shader_deck()
        acc = deck.parts.get(
            names[0].part_name if isinstance(names[0], SurfacePart) else names[0]
        ) if names else None
        if names:
            first_key = names[0].part_name if isinstance(names[0], SurfacePart) else names[0]
            if first_key not in deck.parts:
                raise KeyError(f"No part shader {first_key!r} declared on {type(self).__name__}")
            acc = deck.parts[first_key]
            for extra in names[1:]:
                extra_key = extra.part_name if isinstance(extra, SurfacePart) else extra
                if extra_key not in deck.parts:
                    raise KeyError(f"No part shader {extra_key!r} declared on {type(self).__name__}")
                acc = acc.overlay(deck.parts[extra_key])
        from textual.engine.material import EMPTY_MATERIAL

        return bind_material(EMPTY_MATERIAL if acc is None else acc, scheme)

    # --- Intrinsic Measurement & Container Helpers ---

    def _get_virtual_dom(self) -> Iterable[Widget]:
        return ()

    @property
    def _has_relative_children_width(self) -> bool:
        if not self.is_container:
            return False
        for child in self.children:
            geom = child.geometry
            if geom.width_policy == "optimal" or not child.display:
                continue
            width = geom.width
            if width is None:
                continue
            if geom.is_relative_width or (width.is_auto and child._has_relative_children_width):
                return True
        return False

    def _scan_relative_children_height(self, native: bool) -> tuple[bool, bool]:
        from textual.widget import Widget

        if not self.is_container:
            return False, native
        result = False
        for child in self.children:
            geom = child.geometry
            native = native and type(child).display is Entity.display
            if not child.display:
                continue
            height = geom.height
            if height is None:
                continue
            native = native and type(height) is Scalar
            if geom.is_relative_height:
                result = True
                break
            if height.is_auto:
                if type(child)._has_relative_children_height is Widget._has_relative_children_height:
                    relative, child_native = child._relative_children_height()
                else:
                    relative, child_native = child._has_relative_children_height, False
                native = native and child_native
                if relative:
                    result = True
                    break
        return result, native

    @property
    def layout(self) -> Layout:
        raise NotImplementedError

    def _render(self) -> Visual:
        raise NotImplementedError

    def _measure_content_width(self, container: Size, viewport: Size) -> int:
        from textual.widget import Widget

        if self.is_container and isinstance(self, Widget):
            return self.layout.get_content_width(self, container, viewport)
        width = self._render().get_optimal_width(self.text_format, container.width)
        if self.expand:
            width = max(container.width, width)
        if self.shrink:
            width = min(width, container.width)
        return width

    def _render_container(self) -> object:
        from textual.widget import Widget

        if self.is_container and self.geometry.keyline[0] != "none" and isinstance(self, Widget):
            return self.layout.render_keyline(self)
        return Blank(self.background_colors[1])

    def _measure_content_height(self, container: Size, viewport: Size, width: int) -> int:
        if not width:
            return 0
        from textual.widget import Widget

        if self.is_container and isinstance(self, Widget):
            return self.layout.get_content_height(self, container, viewport, width)
        return self._render().get_height(self.text_format, width)

    # --- Keymaps & Formbridge Navigation ---

    @property
    def key_mode(self) -> type[TextEntryMode]:
        return self.screen.key_mode

    @property
    def key_mode_label(self) -> str:
        return self.key_mode().label

    @property
    def binding_mode(self) -> type[TextEntryMode]:
        return self.key_mode.binding_mode()

    @classmethod
    def method_key_owners(cls) -> tuple[type, ...]:
        return ()

    @classmethod
    def native_bindings(cls, mode: type[TextEntryMode]) -> tuple[ModeBinding, ...]:
        return tuple(
            projected
            for binding in cls.declared_items("MODE_BINDINGS", cls.method_key_owners())
            for projected in binding.for_mode(mode)
        )

    @classmethod
    def present_binding(cls, declaration: type[NavigationCommand], binding: Binding) -> Binding:
        return binding

    @staticmethod
    def navigation_bindings(
        declaration: type[NavigationCommand], mode: type[TextEntryMode]
    ) -> tuple[Binding, ...]:
        if not declaration.keys:
            return ()
        command = declaration()
        return tuple(
            CommandBinding(
                key=key,
                action=command,
                description=declaration.title,
                available=declaration.available,
                mode=TextEntryMode,
                id=declaration.binding_id(mode),
                show=False,
                declared_key=declaration.declared_key,
            )
            for key in declaration.keys
        )

    @classmethod
    def declared_bindings(cls, mode: type[TextEntryMode]) -> tuple[Binding, ...]:
        return (
            *(
                cls.present_binding(declaration, binding)
                for family in cls.key_families
                for declaration in family.declarations()
                for binding in cls.navigation_bindings(declaration, mode)
            ),
            *cls.native_bindings(mode),
            *cls.method_bindings(mode),
        )

    @classmethod
    def method_bindings(cls, mode: type[TextEntryMode]) -> tuple[Binding, ...]:
        return tuple(
            projected
            for base in cls._entity_bases()
            for binding in base._declared_key_bindings
            for projected in binding.for_mode(mode)
        )

    @classmethod
    def class_bindings(cls, mode: type[TextEntryMode]) -> dict[str, list[Binding]]:
        keys: dict[str, list[Binding]] = {}
        for base in cls._binding_bases():
            keys.update(
                base._own_bindings.project(mode, base._declared_key_bindings).key_to_bindings
            )
        return keys

    @classmethod
    def _entity_bases(cls) -> tuple[type[Entity], ...]:
        return tuple(base for base in cls.__mro__ if issubclass(base, Entity))

    @classmethod
    def _binding_bases(cls) -> list[type[Entity]]:
        bases: list[type[Entity]] = []
        for base in reversed(cls._entity_bases()):
            if not base._inherit_bindings:
                bases.clear()
            bases.append(base)
        return bases

    @classmethod
    def _merge_bindings(cls) -> BindingsMap:
        keys: dict[str, list[Binding]] = {}
        for base in cls._binding_bases():
            keys.update(base._own_bindings.key_to_bindings)
        return BindingsMap.from_keys(keys)

    @classmethod
    @lru_cache(maxsize=None)
    def _binding_defaults(
        cls, mode: type[TextEntryMode]
    ) -> tuple[tuple[str, tuple[Binding, ...]], ...]:
        keys = {key: list(bindings) for key, bindings in cls.class_bindings(mode).items()}
        placed = cls.method_bindings(mode)
        for binding in Binding.make_bindings(
            declared for declared in cls.declared_bindings(mode) if declared not in placed
        ):
            for projected in binding.for_mode(mode):
                bucket = keys.setdefault(projected.key, [])
                if projected not in bucket:
                    bucket.append(projected)
        return tuple((key, tuple(bindings)) for key, bindings in keys.items())

    @classmethod
    def binding_defaults(cls, mode: type[TextEntryMode]) -> BindingsMap:
        return BindingsMap.from_keys(
            {key: list(bindings) for key, bindings in cls._binding_defaults(mode)}
        )

    @classmethod
    @lru_cache(maxsize=None)
    def keymap_claims(cls, mode: type[TextEntryMode]) -> tuple[KeymapClaim, ...]:
        return tuple(
            BindingsMap(binding for _, binding in cls.binding_defaults(mode)).keymap_claims()
        )

    def binding_map(self, mode: type[TextEntryMode]) -> BindingsMap:
        return self.binding_defaults(mode)

    def edit_key(self, event: Key) -> bool:
        for node, bindings in self.app.screen._binding_chain:
            if node is self:
                return any(
                    binding.edit(self, event)
                    for binding in bindings.key_to_bindings.get(event.key, ())
                )
        return False

    @property
    def takes_typed_text(self) -> bool:
        return False

    def apply_editor_binding(self, binding: MethodBinding, event: Key) -> bool:
        binding.call(self)
        return True

    def check_consume_key(self, key: str, character: str | None) -> bool:
        return False

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        return True

    def refresh_bindings(self) -> None:
        if self._is_mounted:
            self.screen.refresh_bindings()

    async def action_toggle(self, attribute_name: str) -> None:
        setattr(self, attribute_name, not getattr(self, attribute_name))

    # --- Scene Tree, Identity, Visibility, & Display ---

    @textual_cached_property
    def _nodes(self) -> NodeList:
        return NodeList(self)

    def _get_dom_base(self) -> Entity:
        return self

    @property
    def id(self) -> str | None:
        return self._id

    @id.setter
    def id(self, new_id: str) -> None:
        check_identifiers("id", new_id)
        self._nodes.updated()
        if self._id is not None:
            raise ValueError(
                f"Entity 'id' attribute may not be changed once set (current id={self._id!r})"
            )
        self._id = new_id

    @property
    def name(self) -> str | None:
        return self._name

    @property
    def parent(self) -> Entity | None:
        parent = self._parent
        return parent if isinstance(parent, Entity) else None

    @property
    def screen(self) -> Screen[object]:
        cached = self._screen_reference
        if cached is not None and cached[0] == MessagePump._tree_revision:
            live = cached[1]()
            if live is not None:
                return live
        from textual.screen import Screen

        for ancestor in self.walk_ancestors(with_self=True):
            if isinstance(ancestor, Screen):
                self._screen_reference = (MessagePump._tree_revision, ref(ancestor))
                return ancestor
        raise NoScreen(f"{self!r} is not attached to an active Screen")

    @property
    def display(self) -> bool:
        return (
            not self._display_constraints
            and self._displayed
            and not (self._closing or self._closed or self._pruning)
        )

    @display.setter
    def display(self, shown: bool) -> None:
        if not isinstance(shown, bool):
            raise TypeError(f"Entity.display requires a bool, got {shown!r}")
        was_displayed = self.display
        self._displayed = shown
        if self.display != was_displayed:
            self._display_changed()

    def set_display_constraint(self, reason: str, allowed: bool) -> None:
        constraints = self._display_constraints
        blocked = constraints is not None and reason in constraints
        if blocked == (not allowed):
            return
        was_displayed = self.display
        updated = set() if constraints is None else set(constraints)
        updated.symmetric_difference_update((reason,))
        self._display_constraints = updated or None
        if self.display != was_displayed:
            self._display_changed()

    def _display_changed(self) -> None:
        self._nodes.updated()
        if self.parent is not None:
            self.parent._nodes.updated()
        self._invalidate_subtree_geometry()
        self.refresh(repaint=True, layout=True)

    @property
    def visible(self) -> bool:
        if self._own_visible is not None:
            return self._own_visible
        parent = self.parent
        return True if parent is None else parent.visible

    @visible.setter
    def visible(self, shown: bool) -> None:
        if not isinstance(shown, bool):
            raise TypeError(f"Entity.visible requires a bool, got {shown!r}")
        if self._own_visible != shown:
            self._own_visible = shown
            self.refresh(repaint=True)

    @property
    def has_explicit_visibility(self) -> bool:
        return self._own_visible is not None

    def compose_add_child(self, widget: Widget) -> None:
        self._nodes._append(widget)

    @property
    def children(self) -> Sequence[Widget]:
        return self._nodes

    @property
    def descendant_count(self) -> int:
        return self._nodes.descendant_count

    @property
    def displayed_children(self) -> Sequence[Widget]:
        return self._nodes.displayed

    @property
    def displayed_and_visible_children(self) -> Sequence[Widget]:
        return self._nodes.displayed_and_visible

    @property
    def is_empty(self) -> bool:
        return not any(child.display for child in self._nodes)

    def sort_children(
        self,
        *,
        key: Callable[[Widget], SupportsRichComparison] | None = None,
        reverse: bool = False,
    ) -> None:
        self._nodes._sort(key=key, reverse=reverse)
        self.refresh(layout=True)

    def _add_child(self, node: Widget) -> None:
        self._nodes._append(node)
        node._attach(self)

    def _add_children(self, *nodes: Widget) -> None:
        append = self._nodes._append
        for node in nodes:
            node._attach(self)
            append(node)
            node._add_children(*node._pending_children)

    def _child_nodes_removed(self) -> None:
        pass

    def _message_pump_closing(self) -> None:
        super()._message_pump_closing()
        self._nodes.updated()

    def _post_mount(self) -> None:
        Reactive._initialize_object(self)

    def _post_register(self, app: App[object]) -> None:
        pass

    def _request_layout(self, required: bool = True) -> None:
        pass

    def notify_style_update(self) -> None:
        pass

    def walk_ancestors(self, *, with_self: bool = False) -> Iterator[Entity]:
        cursor: MessagePump | None = self if with_self else self._parent
        while cursor is not None:
            if isinstance(cursor, Entity):
                yield cursor
            cursor = cursor._parent

    @property
    def ancestors_with_self(self) -> list[Entity]:
        return list(self.walk_ancestors(with_self=True))

    @property
    def ancestors(self) -> list[Entity]:
        return list(self.walk_ancestors())

    @overload
    def walk_children(
        self,
        filter_type: type[WalkTarget],
        *,
        with_self: bool = False,
        method: WalkMethod = "depth",
        reverse: bool = False,
    ) -> list[WalkTarget]: ...

    @overload
    def walk_children(
        self,
        *,
        with_self: bool = False,
        method: WalkMethod = "depth",
        reverse: bool = False,
    ) -> list[Entity]: ...

    def walk_children(
        self,
        filter_type: type[WalkTarget] | None = None,
        *,
        with_self: bool = False,
        method: WalkMethod = "depth",
        reverse: bool = False,
    ) -> list[Entity] | list[WalkTarget]:
        check_type = Entity if filter_type is None else require_nominal_entity_type(filter_type, "walk_children")
        walker = walk_depth_first if method == "depth" else walk_breadth_first
        nodes = list(walker(self, check_type, with_root=with_self))
        if reverse:
            nodes.reverse()
        return nodes

    # --- Strict Nominal C3 Queries (Zero CSS String Selectors) ---

    @overload
    def query(self) -> EntityQuery[Widget]: ...

    @overload
    def query(self, target_type: type[QueryTarget]) -> EntityQuery[QueryTarget]: ...

    def query(
        self, target_type: type[QueryTarget] | None = None
    ) -> EntityQuery[Widget] | EntityQuery[QueryTarget]:
        base = self._get_dom_base()
        if target_type is None:
            from textual.widget import Widget

            matched_widgets = tuple(walk_depth_first(base, Widget, with_root=False))
            return EntityQuery(base, Widget, matched_widgets)
        checked = require_nominal_entity_type(target_type, "Entity.query")
        matched = tuple(
            node for node in walk_depth_first(base, checked, with_root=False)
            if isinstance(node, target_type)
        )
        return EntityQuery(base, target_type, matched)

    @overload
    def query_children(self) -> EntityQuery[Widget]: ...

    @overload
    def query_children(self, target_type: type[QueryTarget]) -> EntityQuery[QueryTarget]: ...

    def query_children(
        self, target_type: type[QueryTarget] | None = None
    ) -> EntityQuery[Widget] | EntityQuery[QueryTarget]:
        base = self._get_dom_base()
        if target_type is None:
            from textual.widget import Widget

            return EntityQuery(base, Widget, tuple(base.children))
        require_nominal_entity_type(target_type, "Entity.query_children")
        matched = tuple(child for child in base.children if isinstance(child, target_type))
        return EntityQuery(base, target_type, matched)

    def query_one(
        self,
        target_type: type[QueryTarget],
        expect_type: type[QueryTarget] | None = None,
    ) -> QueryTarget:
        require_nominal_entity_type(target_type, "Entity.query_one")
        result = self.query(target_type)
        return result.first() if expect_type is None else result.first(expect_type)

    def query_one_optional(
        self,
        target_type: type[QueryTarget],
        expect_type: type[QueryTarget] | None = None,
    ) -> QueryTarget | None:
        require_nominal_entity_type(target_type, "Entity.query_one_optional")
        result = self.query(target_type)
        if not result:
            return None
        return result.first() if expect_type is None else result.first(expect_type)

    def query_exactly_one(
        self,
        target_type: type[QueryTarget],
        expect_type: type[QueryTarget] | None = None,
    ) -> QueryTarget:
        require_nominal_entity_type(target_type, "Entity.query_exactly_one")
        result = self.query(target_type)
        return result.only_one() if expect_type is None else result.only_one(expect_type)

    def query_ancestor(self, target_type: type[QueryTarget]) -> QueryTarget:
        require_nominal_entity_type(target_type, "Entity.query_ancestor")
        for ancestor in self.walk_ancestors(with_self=False):
            if isinstance(ancestor, target_type):
                return ancestor
        raise NoMatches(f"No ancestor matches {target_type.__name__} above {self!r}")

    def _remove_queried_entities(self, nodes: tuple[Entity, ...]) -> AwaitRemove:
        from textual.await_remove import AwaitRemove
        from textual.widget import Widget

        widgets = [node for node in nodes if isinstance(node, Widget)]
        parent = self if widgets and all(w._parent is self for w in widgets) else None
        return AwaitRemove.prune(*widgets, parent=parent)

    def try_focus_entity(self) -> bool:
        return False

    def try_blur_entity(self) -> bool:
        return False

    # --- Reactives, Watchers, Workers, & Refresh ---

    def set_reactive(self, reactive: Reactive[ReactiveValue], value: ReactiveValue) -> None:
        if not isinstance(reactive, Reactive):
            raise TypeError("A Reactive descriptor is required")
        name = reactive.name
        if name not in self._reactives:
            raise AttributeError(
                f"No reactive {name!r} declared on {type(self).__name__}"
            )
        setattr(self, f"_reactive_{name}", value)

    def mutate_reactive(self, reactive: Reactive[ReactiveValue]) -> None:
        value = getattr(self, f"_reactive_{reactive.name}")
        reactive._set(self, value, always=True)

    def data_bind(
        self,
        *reactives: Reactive[object],
        **bind_vars: object,
    ) -> Self:
        parent = active_message_pump.get()
        if self._reactive_connect is None:
            self._reactive_connect = {}
        merged: dict[str, object] = {
            **{item.name: item for item in reactives},
            **bind_vars,
        }
        for name, target in merged.items():
            if name not in self._reactives:
                raise ReactiveError(f"Unable to bind non-reactive attribute {name!r} on {self}")
            if isinstance(target, Reactive) and not isinstance(parent, target.owner):
                raise ReactiveError(
                    f"Unable to bind data; {target.owner.__name__} is not defined on {type(parent).__name__}."
                )
            self._reactive_connect[name] = (parent, target)
        if self._is_mounted:
            self._initialize_data_bind()
        else:
            self.call_later(self._initialize_data_bind)
        return self

    def _initialize_data_bind(self) -> None:
        if not self._reactive_connect:
            return
        for variable_name, (compose_parent, target) in self._reactive_connect.items():

            def make_setter(attr_name: str) -> Callable[[object], None]:
                def setter(val: object) -> None:
                    Reactive._initialize_object(self)
                    setattr(self, attr_name, _Mutated(val))

                return setter

            if not isinstance(compose_parent, Entity):
                continue
            setter = make_setter(variable_name)
            if isinstance(target, Reactive):
                self.watch(compose_parent, target.name, setter, init=True)
            else:
                self.call_later(partial(setter, target))
        self._reactive_connect = None

    def watch(
        self,
        obj: Entity,
        attribute_name: str,
        callback: WatchCallbackType,
        init: bool = True,
    ) -> None:
        _watch(self, obj, attribute_name, callback, init=init)

    @property
    def auto_refresh(self) -> float | None:
        return self._auto_refresh

    @auto_refresh.setter
    def auto_refresh(self, interval: float | None) -> None:
        if self._auto_refresh_timer is not None:
            self._auto_refresh_timer.stop()
            self._auto_refresh_timer = None
        self._auto_refresh = interval
        if interval is not None:
            self._auto_refresh_timer = self.set_interval(interval, self.automatic_refresh)

    def automatic_refresh(self) -> None:
        if self.is_on_screen:
            self.refresh()

    @cached_property
    def workers(self) -> WorkerManager:
        return WorkerManager(self)

    def run_worker(
        self,
        work: WorkType[ResultType],
        name: str | None = "",
        group: str = "default",
        description: str | None = None,
        exit_on_error: bool = True,
        start: bool = True,
        exclusive: bool = False,
        thread: bool = False,
    ) -> Worker[ResultType]:
        return self.app.workers._new_worker(
            work,
            node=self,
            name=name,
            group=group,
            description=description,
            exit_on_error=exit_on_error,
            start=start,
            exclusive=exclusive,
            thread=thread,
        )

    def trap_focus(self, trap_focus: bool = True) -> None:
        self._trap_focus = trap_focus
        if self._is_mounted:
            self.screen._reset_focus(self.screen.focused)

    @property
    def is_modal(self) -> bool:
        return any(node._trap_focus for node in self.walk_ancestors(with_self=True))

    @property
    def is_on_screen(self) -> bool:
        try:
            return self in self.screen._compositor.visible_widgets
        except NoScreen:
            return False

    def activation_targets(
        self, region: Region, meta: Mapping[str, object], button: int = 1
    ) -> Iterable[Activation]:
        if button == 1:
            return self.primary_activation_targets(region)
        if button == 3:
            return self.context_activation_targets(region)
        return ()

    def primary_activation_targets(self, region: Region) -> Iterable[Activation]:
        return ()

    def context_activation_targets(self, region: Region) -> Iterable[Activation]:
        return ()

    def refresh(
        self, *, repaint: bool = True, layout: bool = False, recompose: bool = False
    ) -> Self:
        return self

    def repaint_lines(self) -> Self:
        return self

    @property
    def tree(self) -> Tree:
        root_tree = Tree(Pretty(self))

        def _populate(branch_tree: Tree, owner: Entity) -> None:
            for child in owner.children:
                sub = branch_tree.add(Pretty(child))
                _populate(sub, child)

        _populate(root_tree, self)
        return root_tree

    def __rich_repr__(self) -> rich.repr.Result:
        yield "name", self._name, None
        yield "id", self._id, None
