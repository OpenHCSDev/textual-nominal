"""Typed descriptors for accessing the active engine app, child entities, and descendants."""
from __future__ import annotations


from collections.abc import Callable
from inspect import isclass
from typing import TYPE_CHECKING, Generic, TypeVar, overload

from textual._context import NoActiveAppError, active_app
from textual.engine.query import QueryTarget, WrongType, require_nominal_entity_type

if TYPE_CHECKING:
    from textual.app import App
    from textual.engine.entity import Entity
    from textual.message_pump import MessagePump

AppType = TypeVar("AppType", bound="App[object]")


class app(Generic[AppType]):
    """Descriptor returning the active Engine App typed as `AppType`."""

    def __init__(self, app_type: type[AppType] | Callable[[], type[AppType]]) -> None:
        self._app_type = app_type if isclass(app_type) else app_type()

    def __get__(self, obj: MessagePump, obj_type: type[MessagePump]) -> AppType:
        try:
            current = active_app.get()
        except LookupError:
            from textual.app import App

            cursor: MessagePump | None = obj
            while not isinstance(cursor, App):
                if cursor is None:
                    raise NoActiveAppError()
                cursor = cursor._parent
            current = cursor
        assert isinstance(current, self._app_type)
        return current


class query_one(Generic[QueryTarget]):
    """Nominal C3 descendant lookup descriptor (`getters.query_one(TargetEntityType)`)."""

    def __init__(self, target_type: type[QueryTarget]) -> None:
        require_nominal_entity_type(target_type, "getters.query_one")
        self.target_type = target_type

    @overload
    def __get__(self, obj: None, obj_type: type[Entity]) -> query_one[QueryTarget]: ...

    @overload
    def __get__(self, obj: Entity, obj_type: type[Entity]) -> QueryTarget: ...

    def __get__(
        self, obj: Entity | None, obj_type: type[Entity]
    ) -> query_one[QueryTarget] | QueryTarget:
        if obj is None:
            return self
        return obj.query_one(self.target_type)


class child_by_id(Generic[QueryTarget]):
    """Direct child lookup by nominal type and identifier."""

    def __init__(self, child_id: str, expect_type: type[QueryTarget]) -> None:
        require_nominal_entity_type(expect_type, "getters.child_by_id")
        self._id = child_id
        self._expect_type = expect_type

    @overload
    def __get__(self, obj: None, obj_type: type[Entity]) -> child_by_id[QueryTarget]: ...

    @overload
    def __get__(self, obj: Entity, obj_type: type[Entity]) -> QueryTarget: ...

    def __get__(
        self, obj: Entity | None, obj_type: type[Entity]
    ) -> child_by_id[QueryTarget] | QueryTarget:
        if obj is None:
            return self
        from textual.widget import Widget

        if not isinstance(obj, Widget):
            raise WrongType(f"Expected Widget host for child_by_id({self._id!r}), got {obj!r}")
        return obj.get_child_by_id(self._id, self._expect_type)
