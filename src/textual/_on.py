"""Nominal C3 message route declarations (@on)."""
from __future__ import annotations


from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from functools import update_wrapper
from typing import TYPE_CHECKING, TypeVar, cast

from textual.engine.query import require_nominal_entity_type
from textual.message import Message

if TYPE_CHECKING:
    from textual.engine.entity import Entity
    from textual.message_pump import MessagePump

DecoratedType = TypeVar("DecoratedType")


class OnDecoratorError(Exception):
    """Raised when an @on declaration references a message lacking a control carrier."""


class OnNoWidget(Exception):
    """Raised when an @on target attribute resolves to a non-Entity object."""


@dataclass(frozen=True, slots=True)
class MessageDeclaration:
    """Unfiltered message-type route declaration."""

    message_type: type[Message]

    def matches(self, message: Message) -> bool:
        return True


@dataclass(frozen=True, slots=True)
class NominalSenderDeclaration(MessageDeclaration):
    """Nominal C3 subtype predicate over message attributes (such as `control`)."""

    targets: Mapping[str, type[Entity]]

    def matches(self, message: Message) -> bool:
        if not message._sender:
            return False
        from textual.engine.entity import Entity

        for attribute, expected_type in self.targets.items():
            node = getattr(message, attribute, None)
            if node is None:
                return False
            if not isinstance(node, Entity):
                raise OnNoWidget(
                    f"@on decorator cannot match attribute {attribute!r} on non-Entity {node!r}"
                )
            if not isinstance(node, expected_type):
                return False
        return True


class MessageHandler:
    """Method wrapper carrying declared nominal message routes."""

    def __init__(self, method: Callable[..., object]) -> None:
        self.method = method
        self.declarations: list[MessageDeclaration] = []
        update_wrapper(self, method)

    def __get__(self, instance: object, owner: type | None = None) -> object:
        return self.method.__get__(instance, owner)

    def __call__(self, *args: object, **kwargs: object) -> object:
        return self.method(*args, **kwargs)


@dataclass(frozen=True, slots=True)
class MessageRoute:
    """Declaring scope reference to a handler and one of its message declarations."""

    handler: MessageHandler
    declaration: MessageDeclaration

    def method_for(self, receiver: MessagePump, owner: type) -> Callable[..., object]:
        bound = self.handler.__get__(receiver, owner)
        assert callable(bound)
        return bound

    def bound_for(self, receiver: MessagePump, owner: type) -> BoundMessageRoute:
        return BoundMessageRoute(
            self.handler, self.declaration, self.method_for(receiver, owner)
        )


@dataclass(frozen=True, slots=True)
class BoundMessageRoute(MessageRoute):
    """Receiver-bound route entry."""

    bound_method: Callable[..., object]

    def method_for(self, receiver: MessagePump, owner: type) -> Callable[..., object]:
        return self.bound_method


@dataclass(frozen=True)
class DispatchScope:
    """One C3 declaring class scope."""

    owner: type

    def routes_for(self, message_type: type[Message]) -> Iterable[MessageRoute]:
        return ()

    def bound_for(self, receiver: MessagePump, message_type: type[Message]) -> BoundScope:
        return BoundScope(
            self.owner,
            tuple(route.bound_for(receiver, self.owner) for route in self.routes_for(message_type)),
        )


@dataclass(frozen=True)
class ClassScope(DispatchScope):
    """Declared handlers on one class scope indexed by message type."""

    declarations: Mapping[type[Message], tuple[MessageRoute, ...]]

    @classmethod
    def for_class(cls, owner: type) -> ClassScope | None:
        declarations: dict[type[Message], list[MessageRoute]] = {}
        for value in owner.__dict__.values():
            if isinstance(value, MessageHandler):
                for declaration in value.declarations:
                    declarations.setdefault(declaration.message_type, []).append(
                        MessageRoute(value, declaration)
                    )
        if not declarations:
            return None
        return cls(
            owner=owner,
            declarations={key: tuple(routes) for key, routes in declarations.items()},
        )

    def routes_for(self, message_type: type[Message]) -> Iterable[MessageRoute]:
        for ancestor in message_type._dispatch_types:
            yield from self.declarations.get(ancestor, ())


@dataclass(frozen=True)
class BoundScope(DispatchScope):
    """Candidate routes bound to one receiving message pump."""

    routes: tuple[MessageRoute, ...]

    def routes_for(self, message_type: type[Message]) -> Iterable[MessageRoute]:
        return self.routes


def on(
    message_type: type[Message],
    sender_type: type[Entity] | None = None,
    **attribute_types: type[Entity],
) -> Callable[[DecoratedType], DecoratedType]:
    """Declare a message handler with optional nominal C3 sender type filtering.

    CSS selector strings fail loudly with TypeError.
    """
    targets: dict[str, type[Entity]] = {}
    if sender_type is not None:
        checked = require_nominal_entity_type(sender_type, "@on")
        if message_type.control == Message.control:
            raise OnDecoratorError(
                f"{message_type.__name__} defines no 'control' property to filter with @on"
            )
        targets["control"] = checked
    for attribute, expected in attribute_types.items():
        checked_attr = require_nominal_entity_type(expected, f"@on({attribute}=...)")
        if attribute not in message_type.ALLOW_SELECTOR_MATCH:
            raise OnDecoratorError(
                f"Attribute {attribute!r} is not declared in {message_type.__name__}.ALLOW_SELECTOR_MATCH"
            )
        targets[attribute] = checked_attr

    def decorator(method: DecoratedType) -> DecoratedType:
        if isinstance(method, MessageHandler):
            handler = method
        else:
            assert callable(method)
            handler = MessageHandler(method)
        declaration: MessageDeclaration = (
            NominalSenderDeclaration(message_type, targets)
            if targets
            else MessageDeclaration(message_type)
        )
        handler.declarations.append(declaration)
        return cast(DecoratedType, handler)

    return decorator
