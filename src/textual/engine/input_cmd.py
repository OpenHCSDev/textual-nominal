"""Sub-tick hardware input command buffer (Source 2 Sub-Tick / Q3 CPMA usercmd_t).

Hardware events carry their exact ingress nanosecond timestamp and coalesce
high-frequency motion, wheel, and resize packets without reordering button or
key boundaries.
"""
from __future__ import annotations


from dataclasses import dataclass
from enum import Enum

from metaclass_registry.declared_family import DeclaredFamily

from textual.geometry import Size


class PointerAction(Enum):
    """Discrete pointer button edge transition."""

    DOWN = "down"
    UP = "up"


class InputCommand(DeclaredFamily, affix="Command"):
    """Nominal hardware input packet stamped at driver ingress."""

    ingress_ns: int

    def coalesce_with(self, incoming: InputCommand) -> InputCommand | None:
        """Return a merged packet when adjacent sub-tick packets can coalesce losslessly."""
        return None


@dataclass(frozen=True, slots=True)
class KeyCommand(InputCommand):
    """Discrete keyboard press; never coalesced."""

    ingress_ns: int
    key: str
    character: str | None = None


@dataclass(frozen=True, slots=True)
class PointerMoveCommand(InputCommand):
    """Sub-tick pointer motion; consecutive moves under identical modifiers accumulate delta."""

    ingress_ns: int
    x: float
    y: float
    delta_x: int = 0
    delta_y: int = 0
    button: int = 0
    shift: bool = False
    meta: bool = False
    ctrl: bool = False

    def coalesce_with(self, incoming: InputCommand) -> InputCommand | None:
        if (
            isinstance(incoming, PointerMoveCommand)
            and self.button == incoming.button
            and self.shift == incoming.shift
            and self.meta == incoming.meta
            and self.ctrl == incoming.ctrl
        ):
            return PointerMoveCommand(
                ingress_ns=incoming.ingress_ns,
                x=incoming.x,
                y=incoming.y,
                delta_x=self.delta_x + incoming.delta_x,
                delta_y=self.delta_y + incoming.delta_y,
                button=incoming.button,
                shift=incoming.shift,
                meta=incoming.meta,
                ctrl=incoming.ctrl,
            )
        return None


@dataclass(frozen=True, slots=True)
class PointerButtonCommand(InputCommand):
    """Sub-tick pointer button press/release; forms a hard causal barrier against move coalescing."""

    ingress_ns: int
    action: PointerAction
    x: float
    y: float
    button: int
    shift: bool = False
    meta: bool = False
    ctrl: bool = False


@dataclass(frozen=True, slots=True)
class WheelCommand(InputCommand):
    """Sub-tick scroll wheel impulse; consecutive same-modifier ticks sum deltas."""

    ingress_ns: int
    x: float
    y: float
    delta_x: int
    delta_y: int
    shift: bool = False
    meta: bool = False
    ctrl: bool = False

    def coalesce_with(self, incoming: InputCommand) -> InputCommand | None:
        if (
            isinstance(incoming, WheelCommand)
            and self.shift == incoming.shift
            and self.meta == incoming.meta
            and self.ctrl == incoming.ctrl
        ):
            return WheelCommand(
                ingress_ns=incoming.ingress_ns,
                x=incoming.x,
                y=incoming.y,
                delta_x=self.delta_x + incoming.delta_x,
                delta_y=self.delta_y + incoming.delta_y,
                shift=incoming.shift,
                meta=incoming.meta,
                ctrl=incoming.ctrl,
            )
        return None


@dataclass(frozen=True, slots=True)
class PasteCommand(InputCommand):
    """Bracketed paste payload; never coalesced."""

    ingress_ns: int
    text: str


@dataclass(frozen=True, slots=True)
class ViewportResizeCommand(InputCommand):
    """Terminal viewport geometry change; rapid resizes coalesce to latest dimensions."""

    ingress_ns: int
    size: Size
    pixel_size: Size | None = None

    def coalesce_with(self, incoming: InputCommand) -> InputCommand | None:
        if isinstance(incoming, ViewportResizeCommand):
            return incoming
        return None


class SubtickCommandBuffer:
    """Bounded sub-tick hardware command queue drained cleanly at tick Phase 1."""

    def __init__(self) -> None:
        self._queue: list[InputCommand] = []

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def record(self, command: InputCommand) -> None:
        if self._queue:
            merged = self._queue[-1].coalesce_with(command)
            if merged is not None:
                self._queue[-1] = merged
                return
        self._queue.append(command)

    def drain(self) -> tuple[InputCommand, ...]:
        if not self._queue:
            return ()
        batch = tuple(self._queue)
        self._queue.clear()
        return batch
