"""Spatial hull units, dimensions, and frame edges for the terminal engine."""
from __future__ import annotations


import re
from collections.abc import Callable, Iterable
from enum import Enum, unique
from fractions import Fraction
from functools import lru_cache
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

import rich.repr

from textual.color import TRANSPARENT, Color
from textual.geometry import Offset, Size, Spacing, clamp

DockEdge = Literal["none", "top", "right", "bottom", "left"]
EdgeType = Literal[
    "",
    "ascii",
    "none",
    "hidden",
    "blank",
    "round",
    "solid",
    "thick",
    "block",
    "double",
    "dashed",
    "heavy",
    "inner",
    "outer",
    "hkey",
    "vkey",
    "tall",
    "tab",
    "panel",
    "wide",
]
Visibility = Literal["visible", "hidden"]
Display = Literal["block", "none"]
AlignHorizontal = Literal["left", "center", "right"]
AlignVertical = Literal["top", "middle", "bottom"]
ScrollbarGutter = Literal["auto", "stable"]
BoxSizing = Literal["border-box", "content-box"]
Overflow = Literal["scroll", "hidden", "auto"]
EdgeStyle = tuple[EdgeType, Color]
TextAlign = Literal["left", "start", "center", "right", "end", "justify"]
Constrain = Literal["none", "inflect", "inside"]
Overlay = Literal["none", "screen"]
Position = Literal["relative", "absolute"]
PointerShape = Literal[
    "alias",
    "cell",
    "copy",
    "crosshair",
    "default",
    "e-resize",
    "ew-resize",
    "grab",
    "grabbing",
    "help",
    "move",
    "n-resize",
    "ne-resize",
    "nesw-resize",
    "no-drop",
    "not-allowed",
    "ns-resize",
    "nw-resize",
    "nwse-resize",
    "pointer",
    "progress",
    "s-resize",
    "se-resize",
    "sw-resize",
    "text",
    "vertical-text",
    "w-resize",
    "wait",
    "zoom-in",
    "zoom-out",
]
TextWrap = Literal["wrap", "nowrap"]
TextOverflow = Literal["clip", "fold", "ellipsis"]
Expand = Literal["greedy", "optimal"]
ScrollbarVisibility = Literal["visible", "hidden"]

ScalarResolver = Callable[[float, Size, Size, Fraction], Fraction]


class ScalarError(Exception):
    """Base error for spatial scalar resolution or parsing."""


class ScalarResolveError(ScalarError):
    """Raised when an auto or unresolved scalar is evaluated directly as cells."""


class ScalarParseError(ScalarError):
    """Raised when a scalar literal string is malformed."""


def _resolve_cells(value: float, _size: Size, _viewport: Size, _fraction_unit: Fraction) -> Fraction:
    return Fraction(value)


def _resolve_fraction(value: float, _size: Size, _viewport: Size, fraction_unit: Fraction) -> Fraction:
    return fraction_unit * Fraction(value)


def _resolve_width(value: float, size: Size, _viewport: Size, _fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(size.width, 100)


def _resolve_height(value: float, size: Size, _viewport: Size, _fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(size.height, 100)


def _resolve_view_width(value: float, _size: Size, viewport: Size, _fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(viewport.width, 100)


def _resolve_view_height(value: float, _size: Size, viewport: Size, _fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(viewport.height, 100)


@unique
class Unit(Enum):
    """Spatial measurement units resolved against terminal cells or parent viewports."""

    CELLS = (1, False, "", _resolve_cells)
    FRACTION = (2, True, "fr", _resolve_fraction)
    PERCENT = (3, True, "%", None)
    WIDTH = (4, True, "w", _resolve_width)
    HEIGHT = (5, True, "h", _resolve_height)
    VIEW_WIDTH = (6, False, "vw", _resolve_view_width)
    VIEW_HEIGHT = (7, False, "vh", _resolve_view_height)
    AUTO = (8, False, "auto", None)

    resolves_against_container: bool
    unit_symbol: str
    resolver: ScalarResolver | None

    def __new__(
        cls,
        value: int,
        resolves_against_container: bool,
        unit_symbol: str,
        resolver: ScalarResolver | None,
    ) -> Unit:
        member = object.__new__(cls)
        member._value_ = value
        member.resolves_against_container = resolves_against_container
        member.unit_symbol = unit_symbol
        member.resolver = resolver
        return member

    @property
    def symbol(self) -> str:
        if self is Unit.AUTO:
            raise KeyError(self)
        return self.unit_symbol


UNIT_SYMBOL: dict[Unit, str] = {
    unit: unit.unit_symbol for unit in Unit if unit is not Unit.AUTO
}
SYMBOL_UNIT: dict[str, Unit] = {symbol: unit for unit, symbol in UNIT_SYMBOL.items()}

_MATCH_SCALAR = re.compile(r"^(-?\d+\.?\d*)(fr|%|w|h|vw|vh)?$").match
_FRACTION_ONE = Fraction(1)


def get_symbols(units: Iterable[Unit]) -> list[str]:
    """Return unit suffix strings for a collection of units."""
    return [unit.symbol for unit in units]


@dataclass(frozen=True, slots=True)
class Scalar:
    """A numeric spatial measurement paired with its terminal coordinate unit."""

    value: float
    unit: Unit
    percent_unit: Unit = Unit.WIDTH

    def __iter__(self) -> Iterator[object]:
        yield self.value
        yield self.unit
        yield self.percent_unit

    def __str__(self) -> str:
        value, unit, _ = self
        if unit is Unit.AUTO:
            return "auto"
        whole = int(value) if value.is_integer() else value
        return f"{whole}{self.symbol}"

    @property
    def is_cells(self) -> bool:
        return self.unit is Unit.CELLS

    @property
    def is_percent(self) -> bool:
        return self.unit is Unit.PERCENT

    @property
    def is_fraction(self) -> bool:
        return self.unit is Unit.FRACTION

    @property
    def is_auto(self) -> bool:
        return self.unit is Unit.AUTO

    @property
    def cells(self) -> int | None:
        return int(self.value) if self.unit is Unit.CELLS else None

    @property
    def fraction(self) -> int | None:
        return int(self.value) if self.unit is Unit.FRACTION else None

    @property
    def symbol(self) -> str:
        return self.unit.symbol

    @classmethod
    def from_number(cls, value: float) -> Scalar:
        return cls(float(value), Unit.CELLS, Unit.WIDTH)

    @classmethod
    def of_cells(cls, count: float) -> Scalar:
        return cls(float(count), Unit.CELLS, Unit.WIDTH)

    @classmethod
    def of_fraction(cls, weight: float = 1.0) -> Scalar:
        return cls(float(weight), Unit.FRACTION, Unit.WIDTH)

    @classmethod
    def of_percent(cls, percent: float, axis: Unit = Unit.WIDTH) -> Scalar:
        return cls(float(percent), Unit.PERCENT, axis)

    @classmethod
    @lru_cache(maxsize=1024)
    def parse(cls, token: str, percent_unit: Unit = Unit.WIDTH) -> Scalar:
        if token.lower() == "auto":
            return cls(1.0, Unit.AUTO, Unit.AUTO)
        match = _MATCH_SCALAR(token)
        if match is None:
            raise ScalarParseError(f"{token!r} is not a valid spatial scalar")
        raw_value, unit_name = match.groups()
        return cls(float(raw_value), SYMBOL_UNIT[unit_name or ""], percent_unit)

    @lru_cache(maxsize=4096)
    def resolve(
        self,
        size: Size,
        viewport: Size,
        fraction_unit: Fraction | None = None,
    ) -> Fraction | int:
        value, unit, percent_unit = self
        effective_unit = percent_unit if unit is Unit.PERCENT else unit
        resolver = effective_unit.resolver
        if resolver is None:
            raise ScalarResolveError(f"expected concrete spatial dimension; found {str(self)!r}")
        dimension = resolver(value, size, viewport, fraction_unit or _FRACTION_ONE)
        return dimension.numerator if dimension.denominator == 1 else dimension

    def copy_with(
        self,
        value: float | None = None,
        unit: Unit | None = None,
        percent_unit: Unit | None = None,
    ) -> Scalar:
        return Scalar(
            self.value if value is None else value,
            self.unit if unit is None else unit,
            self.percent_unit if percent_unit is None else percent_unit,
        )


@rich.repr.auto(angular=True)
@dataclass(frozen=True, slots=True)
class ScalarOffset:
    """Two-axis spatial offset resolved against container and viewport bounds."""

    x: Scalar
    y: Scalar

    def __iter__(self) -> Iterator[Scalar]:
        yield self.x
        yield self.y

    @classmethod
    def null(cls) -> ScalarOffset:
        return NULL_SCALAR

    @classmethod
    def from_offset(cls, offset: tuple[int, int]) -> ScalarOffset:
        x, y = offset
        return cls(
            Scalar(float(x), Unit.CELLS, Unit.WIDTH),
            Scalar(float(y), Unit.CELLS, Unit.HEIGHT),
        )

    def __bool__(self) -> bool:
        return bool(self.x.value or self.y.value)

    def __rich_repr__(self) -> rich.repr.Result:
        yield None, str(self.x)
        yield None, str(self.y)

    def resolve(self, size: Size, viewport: Size) -> Offset:
        return Offset(
            round(self.x.resolve(size, viewport)),
            round(self.y.resolve(size, viewport)),
        )


@rich.repr.auto
@dataclass(frozen=True, slots=True)
class Edges:
    """Four-edge border or outline frame geometry."""

    top: EdgeStyle
    right: EdgeStyle
    bottom: EdgeStyle
    left: EdgeStyle

    def __iter__(self) -> Iterator[EdgeStyle]:
        yield self.top
        yield self.right
        yield self.bottom
        yield self.left

    @classmethod
    def uniform(cls, edge: EdgeType, color: Color = TRANSPARENT) -> Edges:
        pair: EdgeStyle = (edge, color)
        return cls(pair, pair, pair, pair)

    def __bool__(self) -> bool:
        (top, _), (right, _), (bottom, _), (left, _) = self
        return bool(top or right or bottom or left)

    def __rich_repr__(self) -> rich.repr.Result:
        top, right, bottom, left = self
        if top[0]:
            yield "top", top
        if right[0]:
            yield "right", right
        if bottom[0]:
            yield "bottom", bottom
        if left[0]:
            yield "left", left

    @property
    def spacing(self) -> Spacing:
        (top, _), (right, _), (bottom, _), (left, _) = self
        return Spacing(
            1 if top else 0,
            1 if right else 0,
            1 if bottom else 0,
            1 if left else 0,
        )


AUTO = Scalar(1.0, Unit.AUTO, Unit.AUTO)
FILL = Scalar(1.0, Unit.FRACTION, Unit.WIDTH)
FULL_WIDTH = Scalar(100.0, Unit.PERCENT, Unit.WIDTH)
FULL_HEIGHT = Scalar(100.0, Unit.PERCENT, Unit.HEIGHT)
ONE_CELL = Scalar(1.0, Unit.CELLS, Unit.WIDTH)
NULL_SCALAR = ScalarOffset(Scalar.from_number(0), Scalar.from_number(0))
EMPTY_EDGES = Edges.uniform("", TRANSPARENT)


def percentage_string_to_float(string: str) -> float:
    """Convert a percentage literal such as '20%' into a clamped [0.0, 1.0] ratio."""
    stripped = string.strip()
    if stripped.endswith("%"):
        return clamp(float(stripped[:-1]) / 100.0, 0.0, 1.0)
    return float(stripped)
