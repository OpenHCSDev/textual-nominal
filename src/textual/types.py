"""Public structural and callback type aliases for Textual."""

from textual._context import NoActiveAppError
from textual._types import (
    AnimationLevel,
    CallbackType,
    IgnoreReturnCallbackType,
    MessageTarget,
    UnusedParameter,
    WatchCallbackType,
)
from textual._widget_navigation import Direction
from textual.actions import ActionParseResult
from textual.engine.clock import FrameTick, KinematicTrack, ResponseCurve, Simulated, TickClock
from textual.engine.entity import Entity, NoScreen
from textual.engine.material import BoundMaterial, Material, SurfacePart
from textual.widgets._directory_tree import DirEntry
from textual.widgets._input import InputValidationOn
from textual.widgets._option_list import (
    DuplicateID,
    OptionDoesNotExist,
    OptionListContent,
)
from textual.widgets._select import NoSelection, SelectType

__all__ = [
    "ActionParseResult",
    "AnimationLevel",
    "BoundMaterial",
    "CallbackType",
    "DirEntry",
    "Direction",
    "DuplicateID",
    "Entity",
    "FrameTick",
    "IgnoreReturnCallbackType",
    "InputValidationOn",
    "KinematicTrack",
    "Material",
    "MessageTarget",
    "NoActiveAppError",
    "NoScreen",
    "NoSelection",
    "OptionDoesNotExist",
    "OptionListContent",
    "ResponseCurve",
    "SelectType",
    "Simulated",
    "SurfacePart",
    "TickClock",
    "UnusedParameter",
    "WatchCallbackType",
]
