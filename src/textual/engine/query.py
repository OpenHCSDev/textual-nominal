"""Nominal C3 subtype entity queries over the scene graph.

Replaces stringly-typed CSS DOMQuery selectors (#id .class > Tag:hover) with
strict nominal Python type queries over Entity and capability mixin bases.
Passing a CSS selector string fails loud with TypeError.
"""
from __future__ import annotations


from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Generic, TypeVar, overload

if TYPE_CHECKING:
    from textual.await_remove import AwaitRemove
    from textual.engine.entity import Entity

QueryTarget = TypeVar("QueryTarget", bound="Entity")
FilterType = TypeVar("FilterType", bound="Entity")


class QueryError(Exception):
    """Base error for nominal scene-graph entity lookup failures."""


class NoMatches(QueryError):
    """Raised when a required nominal entity query matches zero scene nodes."""


class TooManyMatches(QueryError):
    """Raised when a unique nominal entity query matches more than one node."""


class WrongType(QueryError):
    """Raised when a matched scene node does not satisfy the expected nominal type."""


def require_nominal_entity_type(target: object, caller: str) -> type:
    """Enforce nominal Python class queries; reject CSS selector strings loudly."""
    if isinstance(target, str):
        raise TypeError(
            f"{caller} requires a nominal Entity or capability class, not a CSS selector string ({target!r})"
        )
    if not isinstance(target, type):
        raise TypeError(
            f"{caller} requires a nominal Entity or capability class, got {target!r}"
        )
    return target


def _iter_typed(nodes: tuple[object, ...], target: type[FilterType]) -> Iterator[FilterType]:
    for node in nodes:
        if isinstance(node, target):
            yield node


class EntityQuery(Generic[QueryTarget]):
    """Immutable nominal view over scene-graph descendants matching `target_type`."""

    __slots__ = ("_root", "_nodes", "_target_type")

    def __init__(
        self,
        root: Entity,
        target_type: type[QueryTarget],
        nodes: tuple[QueryTarget, ...],
    ) -> None:
        self._root = root
        self._target_type = target_type
        self._nodes = nodes

    def __len__(self) -> int:
        return len(self._nodes)

    def __bool__(self) -> bool:
        return bool(self._nodes)

    def __iter__(self) -> Iterator[QueryTarget]:
        return iter(self._nodes)

    def __reversed__(self) -> Iterator[QueryTarget]:
        return reversed(self._nodes)

    def __contains__(self, item: object) -> bool:
        return item in self._nodes

    @overload
    def __getitem__(self, index: int) -> QueryTarget: ...

    @overload
    def __getitem__(self, index: slice) -> list[QueryTarget]: ...

    def __getitem__(self, index: int | slice) -> QueryTarget | list[QueryTarget]:
        if isinstance(index, slice):
            return list(self._nodes[index])
        return self._nodes[index]

    @overload
    def results(self) -> Iterator[QueryTarget]: ...

    @overload
    def results(self, filter_type: type[FilterType]) -> Iterator[FilterType]: ...

    def results(
        self, filter_type: type[FilterType] | None = None
    ) -> Iterator[QueryTarget] | Iterator[FilterType]:
        if filter_type is None:
            return iter(self._nodes)
        require_nominal_entity_type(filter_type, "EntityQuery.results")
        return _iter_typed(self._nodes, filter_type)

    def where(self, predicate: Callable[[QueryTarget], bool]) -> EntityQuery[QueryTarget]:
        return EntityQuery(
            self._root,
            self._target_type,
            tuple(node for node in self._nodes if predicate(node)),
        )

    def exclude_types(self, *excluded: type[Entity]) -> EntityQuery[QueryTarget]:
        for item in excluded:
            require_nominal_entity_type(item, "EntityQuery.exclude_types")
        return EntityQuery(
            self._root,
            self._target_type,
            tuple(node for node in self._nodes if not isinstance(node, excluded)),
        )

    def exclude_system(self) -> EntityQuery[QueryTarget]:
        return EntityQuery(
            self._root,
            self._target_type,
            tuple(node for node in self._nodes if not node.is_system_overlay),
        )

    @overload
    def first(self) -> QueryTarget: ...

    @overload
    def first(self, expect_type: type[FilterType]) -> FilterType: ...

    def first(self, expect_type: type[FilterType] | None = None) -> QueryTarget | FilterType:
        if not self._nodes:
            raise NoMatches(f"No entities match {self._target_type.__name__} under {self._root!r}")
        if expect_type is None:
            return self._nodes[0]
        require_nominal_entity_type(expect_type, "EntityQuery.first")
        for node in _iter_typed(self._nodes, expect_type):
            return node
        raise WrongType(f"First {self._target_type.__name__} is not a {expect_type.__name__}")

    @overload
    def last(self) -> QueryTarget: ...

    @overload
    def last(self, expect_type: type[FilterType]) -> FilterType: ...

    def last(self, expect_type: type[FilterType] | None = None) -> QueryTarget | FilterType:
        if not self._nodes:
            raise NoMatches(f"No entities match {self._target_type.__name__} under {self._root!r}")
        if expect_type is None:
            return self._nodes[-1]
        require_nominal_entity_type(expect_type, "EntityQuery.last")
        for node in _iter_typed(tuple(reversed(self._nodes)), expect_type):
            return node
        raise WrongType(f"Last {self._target_type.__name__} is not a {expect_type.__name__}")

    @overload
    def only_one(self) -> QueryTarget: ...

    @overload
    def only_one(self, expect_type: type[FilterType]) -> FilterType: ...

    def only_one(self, expect_type: type[FilterType] | None = None) -> QueryTarget | FilterType:
        if not self._nodes:
            raise NoMatches(f"No entities match {self._target_type.__name__} under {self._root!r}")
        if len(self._nodes) > 1:
            raise TooManyMatches(
                f"Expected exactly one {self._target_type.__name__} under {self._root!r}, found {len(self._nodes)}"
            )
        node = self._nodes[0]
        if expect_type is not None:
            require_nominal_entity_type(expect_type, "EntityQuery.only_one")
            if not isinstance(node, expect_type):
                raise WrongType(f"Matched {node!r} is not an instance of {expect_type.__name__}")
            return node
        return node

    def remove(self) -> AwaitRemove:
        return self._root._remove_queried_entities(self._nodes)

    def refresh(
        self, *, repaint: bool = True, layout: bool = False, recompose: bool = False
    ) -> EntityQuery[QueryTarget]:
        for node in self._nodes:
            node.refresh(repaint=repaint, layout=layout, recompose=recompose)
        return self

    def focus(self) -> EntityQuery[QueryTarget]:
        for node in self._nodes:
            if node.try_focus_entity():
                break
        return self

    def blur(self) -> EntityQuery[QueryTarget]:
        for node in self._nodes:
            if node.try_blur_entity():
                break
        return self
