"""C3 multiple-inheritance spatial hull capabilities for scene entities.

Replaces browser box-model CSS rules with class-level C3 spatial hull traits
and a zero-allocation flyweight runtime override slot (`entity.hull`).
"""
from __future__ import annotations


from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from metaclass_registry.own_declarations import OwnDeclarations
from textual.box_model import DEFAULT_LAYER, Bordered, BoxGeometry, Dimension
from textual.color import TRANSPARENT, Color
from textual.engine.scalars import (
    AUTO,
    EMPTY_EDGES,
    FILL,
    FULL_HEIGHT,
    FULL_WIDTH,
    ONE_CELL,
    AlignHorizontal,
    AlignVertical,
    BoxSizing,
    Constrain,
    DockEdge,
    Edges,
    Expand,
    Overflow,
    Overlay,
    PointerShape,
    Position,
    Scalar,
    ScalarOffset,
    ScrollbarGutter,
    ScrollbarVisibility,
    TextAlign,
    TextOverflow,
    TextWrap,
    Unit,
)
from textual.geometry import NULL_SPACING, Spacing
from textual.text_format import TextFormat

if TYPE_CHECKING:
    from textual.layout import Layout


def coerce_dimension(value: Dimension | int | float | str) -> Dimension:
    if value is None or isinstance(value, Scalar):
        return value
    if isinstance(value, (int, float)):
        return Scalar.from_number(float(value))
    return Scalar.parse(value)


def coerce_spacing(value: Spacing | int | tuple[int, int] | tuple[int, int, int, int]) -> Spacing:
    if isinstance(value, Spacing):
        return value
    return Spacing.unpack(value)


def coerce_grid_tracks(
    tracks: tuple[Dimension | int | float | str, ...] | str,
) -> tuple[Scalar, ...]:
    if isinstance(tracks, str):
        tokens = tracks.split()
        return tuple(Scalar.parse(tok) for tok in tokens)
    out: list[Scalar] = []
    for item in tracks:
        dim = coerce_dimension(item)
        if dim is not None:
            out.append(dim)
    return tuple(out)


@dataclass(slots=True)
class HullOverride:
    """Lazy per-instance spatial hull mutation record."""

    width: Dimension = None
    has_width: bool = False
    height: Dimension = None
    has_height: bool = False
    min_width: Dimension = None
    has_min_width: bool = False
    min_height: Dimension = None
    has_min_height: bool = False
    max_width: Dimension = None
    has_max_width: bool = False
    max_height: Dimension = None
    has_max_height: bool = False
    padding: Spacing | None = None
    margin: Spacing | None = None
    dock: DockEdge | None = None
    split: DockEdge | None = None
    overflow_x: Overflow | None = None
    overflow_y: Overflow | None = None
    box_sizing: BoxSizing | None = None
    width_policy: Expand | None = None
    position: Position | None = None
    scrollbar_policy: ScrollbarGutter | None = None
    vertical_scrollbar_size: int | None = None
    horizontal_scrollbar_size: int | None = None
    scrollbar_visibility: ScrollbarVisibility | None = None
    align_horizontal: AlignHorizontal | None = None
    align_vertical: AlignVertical | None = None
    content_align_horizontal: AlignHorizontal | None = None
    content_align_vertical: AlignVertical | None = None
    grid_rows: tuple[Scalar, ...] | None = None
    grid_columns: tuple[Scalar, ...] | None = None
    grid_size_columns: int | None = None
    grid_size_rows: int | None = None
    grid_gutter_horizontal: int | None = None
    grid_gutter_vertical: int | None = None
    row_span: int | None = None
    column_span: int | None = None
    overlay: Overlay | None = None
    constrain_x: Constrain | None = None
    constrain_y: Constrain | None = None
    placement_offset: ScalarOffset | None = None
    has_placement_offset: bool = False
    layer_name: str | None = None
    layer_order: tuple[str, ...] | None = None
    child_layout: Layout | None = None
    line_align: TextAlign | None = None
    line_wrap: TextWrap | None = None
    line_overflow: TextOverflow | None = None
    line_pad: int | None = None
    pointer_shape: PointerShape | None = None
    on_change: Callable[[], None] | None = None

    def _notify(self) -> None:
        if self.on_change is not None:
            self.on_change()

    def set_width(self, value: Dimension | int | float | str) -> None:
        self.width = coerce_dimension(value)
        self.has_width = True
        self._notify()

    def set_height(self, value: Dimension | int | float | str) -> None:
        self.height = coerce_dimension(value)
        self.has_height = True
        self._notify()

    def set_min_width(self, value: Dimension | int | float | str) -> None:
        self.min_width = coerce_dimension(value)
        self.has_min_width = True
        self._notify()

    def set_max_width(self, value: Dimension | int | float | str) -> None:
        self.max_width = coerce_dimension(value)
        self.has_max_width = True
        self._notify()

    def set_min_height(self, value: Dimension | int | float | str) -> None:
        self.min_height = coerce_dimension(value)
        self.has_min_height = True
        self._notify()

    def set_max_height(self, value: Dimension | int | float | str) -> None:
        self.max_height = coerce_dimension(value)
        self.has_max_height = True
        self._notify()

    def set_padding(self, value: Spacing | int | tuple[int, int] | tuple[int, int, int, int]) -> None:
        self.padding = coerce_spacing(value)
        self._notify()

    def set_margin(self, value: Spacing | int | tuple[int, int] | tuple[int, int, int, int]) -> None:
        self.margin = coerce_spacing(value)
        self._notify()

    def set_dock(self, edge: DockEdge) -> None:
        self.dock = edge
        self._notify()

    def set_split(self, edge: DockEdge) -> None:
        self.split = edge
        self._notify()

    def set_overflow(self, x: Overflow | None = None, y: Overflow | None = None) -> None:
        if x is not None:
            self.overflow_x = x
        if y is not None:
            self.overflow_y = y
        self._notify()

    def set_grid_columns(
        self,
        count: int | None = None,
        columns: tuple[Dimension | int | float | str, ...] | str | None = None,
    ) -> None:
        if count is not None:
            self.grid_size_columns = count
        if columns is not None:
            self.grid_columns = coerce_grid_tracks(columns)
        self._notify()

    def set_grid_rows(
        self,
        count: int | None = None,
        rows: tuple[Dimension | int | float | str, ...] | str | None = None,
    ) -> None:
        if count is not None:
            self.grid_size_rows = count
        if rows is not None:
            self.grid_rows = coerce_grid_tracks(rows)
        self._notify()

    def set_position(self, position: Position) -> None:
        self.position = position
        self._notify()

    def set_width_policy(self, policy: Expand) -> None:
        self.width_policy = policy
        self._notify()

    def set_scrollbar_policy(self, policy: ScrollbarGutter) -> None:
        self.scrollbar_policy = policy
        self._notify()

    def set_scrollbar_size(
        self,
        *,
        vertical: int | None = None,
        horizontal: int | None = None,
    ) -> None:
        if vertical is not None:
            self.vertical_scrollbar_size = vertical
        if horizontal is not None:
            self.horizontal_scrollbar_size = horizontal
        self._notify()

    def set_scrollbar_visibility(self, visibility: ScrollbarVisibility) -> None:
        self.scrollbar_visibility = visibility
        self._notify()

    def set_content_align(
        self,
        horizontal: AlignHorizontal | None = None,
        vertical: AlignVertical | None = None,
    ) -> None:
        if horizontal is not None:
            self.content_align_horizontal = horizontal
        if vertical is not None:
            self.content_align_vertical = vertical
        self._notify()

    def set_constrain(
        self,
        x: Constrain | None = None,
        y: Constrain | None = None,
    ) -> None:
        if x is not None:
            self.constrain_x = x
        if y is not None:
            self.constrain_y = y
        self._notify()

    def set_layer(self, layer_name: str) -> None:
        self.layer_name = layer_name
        self._notify()

    def set_layers(self, layer_order: tuple[str, ...]) -> None:
        self.layer_order = layer_order
        self._notify()

    def set_child_layout(self, layout: Layout | None) -> None:
        self.child_layout = layout
        self._notify()

    def set_grid_gutter(self, vertical: int, horizontal: int | None = None) -> None:
        self.grid_gutter_vertical = vertical
        self.grid_gutter_horizontal = vertical if horizontal is None else horizontal
        self._notify()

    def set_span(self, *, column_span: int | None = None, row_span: int | None = None) -> None:
        if column_span is not None:
            self.column_span = column_span
        if row_span is not None:
            self.row_span = row_span
        self._notify()

    def set_align(
        self,
        horizontal: AlignHorizontal | None = None,
        vertical: AlignVertical | None = None,
    ) -> None:
        if horizontal is not None:
            self.align_horizontal = horizontal
        if vertical is not None:
            self.align_vertical = vertical
        self._notify()

    def set_offset(self, offset: ScalarOffset | tuple[int, int] | None) -> None:
        if isinstance(offset, tuple):
            self.placement_offset = ScalarOffset.from_offset(offset)
        else:
            self.placement_offset = offset
        self.has_placement_offset = True
        self._notify()

    def set_overlay(
        self,
        overlay: Overlay,
        *,
        constrain_x: Constrain | None = None,
        constrain_y: Constrain | None = None,
    ) -> None:
        self.overlay = overlay
        if constrain_x is not None:
            self.constrain_x = constrain_x
        if constrain_y is not None:
            self.constrain_y = constrain_y
        self._notify()

    def set_pointer(self, pointer: PointerShape) -> None:
        self.pointer_shape = pointer

    def set_line_policy(
        self,
        *,
        align: TextAlign | None = None,
        wrap: TextWrap | None = None,
        overflow: TextOverflow | None = None,
        pad: int | None = None,
    ) -> None:
        if align is not None:
            self.line_align = align
        if wrap is not None:
            self.line_wrap = wrap
        if overflow is not None:
            self.line_overflow = overflow
        if pad is not None:
            self.line_pad = pad
        self._notify()


class BoundHullProxy(BoxGeometry, TextFormat):
    """Dynamic hull reader overlaying HullOverride slots atop the class C3 archetype."""

    __slots__ = ("_owner", "_ov")

    def __init__(self, owner: SpatialHull, override: HullOverride) -> None:
        self._owner = owner
        self._ov = override

    @property
    def border(self) -> Edges:
        return self._owner.border

    @property
    def width(self) -> Dimension:
        return self._ov.width if self._ov.has_width else self._owner.hull_width

    @property
    def height(self) -> Dimension:
        return self._ov.height if self._ov.has_height else self._owner.hull_height

    @property
    def min_width(self) -> Dimension:
        return self._ov.min_width if self._ov.has_min_width else self._owner.hull_min_width

    @property
    def min_height(self) -> Dimension:
        return self._ov.min_height if self._ov.has_min_height else self._owner.hull_min_height

    @property
    def max_width(self) -> Dimension:
        return self._ov.max_width if self._ov.has_max_width else self._owner.hull_max_width

    @property
    def max_height(self) -> Dimension:
        return self._ov.max_height if self._ov.has_max_height else self._owner.hull_max_height

    @property
    def padding(self) -> Spacing:
        return self._owner.hull_padding if self._ov.padding is None else self._ov.padding

    @property
    def margin(self) -> Spacing:
        return self._owner.hull_margin if self._ov.margin is None else self._ov.margin

    @property
    def box_sizing(self) -> BoxSizing:
        return self._owner.box_sizing if self._ov.box_sizing is None else self._ov.box_sizing

    @property
    def width_policy(self) -> Expand:
        return self._owner.width_policy if self._ov.width_policy is None else self._ov.width_policy

    @property
    def dock(self) -> DockEdge:
        return self._owner.hull_dock if self._ov.dock is None else self._ov.dock

    @property
    def split(self) -> DockEdge:
        return self._owner.hull_split if self._ov.split is None else self._ov.split

    @property
    def overflow_x(self) -> Overflow:
        return self._owner.hull_overflow_x if self._ov.overflow_x is None else self._ov.overflow_x

    @property
    def overflow_y(self) -> Overflow:
        return self._owner.hull_overflow_y if self._ov.overflow_y is None else self._ov.overflow_y

    @property
    def scrollbar_policy(self) -> ScrollbarGutter:
        return self._owner.hull_scrollbar_policy if self._ov.scrollbar_policy is None else self._ov.scrollbar_policy

    @property
    def vertical_scrollbar_size(self) -> int:
        return self._owner.vertical_scrollbar_size if self._ov.vertical_scrollbar_size is None else self._ov.vertical_scrollbar_size

    @property
    def horizontal_scrollbar_size(self) -> int:
        return self._owner.horizontal_scrollbar_size if self._ov.horizontal_scrollbar_size is None else self._ov.horizontal_scrollbar_size

    @property
    def scrollbar_visibility(self) -> ScrollbarVisibility:
        return self._owner.hull_scrollbar_visibility if self._ov.scrollbar_visibility is None else self._ov.scrollbar_visibility

    @property
    def align_horizontal(self) -> AlignHorizontal:
        return self._owner.hull_align_horizontal if self._ov.align_horizontal is None else self._ov.align_horizontal

    @property
    def align_vertical(self) -> AlignVertical:
        return self._owner.hull_align_vertical if self._ov.align_vertical is None else self._ov.align_vertical

    @property
    def grid_rows(self) -> tuple[Scalar, ...]:
        return self._owner.hull_grid_rows if self._ov.grid_rows is None else self._ov.grid_rows

    @property
    def grid_columns(self) -> tuple[Scalar, ...]:
        return self._owner.hull_grid_columns if self._ov.grid_columns is None else self._ov.grid_columns

    @property
    def grid_size_columns(self) -> int:
        return self._owner.hull_grid_size_columns if self._ov.grid_size_columns is None else self._ov.grid_size_columns

    @property
    def grid_size_rows(self) -> int:
        return self._owner.hull_grid_size_rows if self._ov.grid_size_rows is None else self._ov.grid_size_rows

    @property
    def grid_gutter_horizontal(self) -> int:
        return self._owner.hull_grid_gutter_horizontal if self._ov.grid_gutter_horizontal is None else self._ov.grid_gutter_horizontal

    @property
    def grid_gutter_vertical(self) -> int:
        return self._owner.hull_grid_gutter_vertical if self._ov.grid_gutter_vertical is None else self._ov.grid_gutter_vertical

    @property
    def row_span(self) -> int:
        return self._owner.hull_row_span if self._ov.row_span is None else self._ov.row_span

    @property
    def column_span(self) -> int:
        return self._owner.hull_column_span if self._ov.column_span is None else self._ov.column_span

    @property
    def keyline(self) -> tuple[str, Color]:
        return self._owner.keyline

    @property
    def position(self) -> Position:
        return self._owner.position if self._ov.position is None else self._ov.position

    @property
    def overlay(self) -> Overlay:
        return self._owner.hull_overlay if self._ov.overlay is None else self._ov.overlay

    @property
    def constrain_x(self) -> Constrain:
        return self._owner.hull_constrain_x if self._ov.constrain_x is None else self._ov.constrain_x

    @property
    def constrain_y(self) -> Constrain:
        return self._owner.hull_constrain_y if self._ov.constrain_y is None else self._ov.constrain_y

    @property
    def child_layout(self) -> Layout | None:
        return self._ov.child_layout

    @property
    def placement_offset(self) -> ScalarOffset | None:
        return self._ov.placement_offset if self._ov.has_placement_offset else self._owner.hull_placement_offset

    def set_placement_offset(self, offset: ScalarOffset) -> None:
        self._ov.set_offset(offset)

    @property
    def layer_name(self) -> str:
        return self._owner.hull_layer_name if self._ov.layer_name is None else self._ov.layer_name

    @property
    def layer_order(self) -> tuple[str, ...] | None:
        return self._owner.hull_layer_order if self._ov.layer_order is None else self._ov.layer_order

    @property
    def line_align(self) -> TextAlign:
        return self._owner.hull_line_align if self._ov.line_align is None else self._ov.line_align

    @property
    def line_wrap(self) -> TextWrap:
        return self._owner.hull_line_wrap if self._ov.line_wrap is None else self._ov.line_wrap

    @property
    def line_overflow(self) -> TextOverflow:
        return self._owner.hull_line_overflow if self._ov.line_overflow is None else self._ov.line_overflow

    @property
    def line_pad(self) -> int:
        return self._owner.hull_line_pad if self._ov.line_pad is None else self._ov.line_pad


_EMPTY_HULL_OVERRIDE = HullOverride()


class SpatialHull(Bordered, TextFormat, OwnDeclarations):
    """C3 spatial hull archetype inherited by every entity in the scene graph.

    Exposes layout geometry exclusively through `entity.geometry` / `entity.text_format`
    (`BoundHullProxy`) so widget domain attributes (such as `RichLog.min_width` or
    `RichLog.wrap`) never shadow `BoxGeometry` or `TextFormat` properties.
    """

    hull_width: ClassVar[Dimension] = None
    hull_height: ClassVar[Dimension] = AUTO
    hull_min_width: ClassVar[Dimension] = None
    hull_min_height: ClassVar[Dimension] = None
    hull_max_width: ClassVar[Dimension] = None
    hull_max_height: ClassVar[Dimension] = None
    hull_padding: ClassVar[Spacing] = NULL_SPACING
    hull_margin: ClassVar[Spacing] = NULL_SPACING
    box_sizing: ClassVar[BoxSizing] = "border-box"
    width_policy: ClassVar[Expand] = "greedy"
    hull_dock: ClassVar[DockEdge] = "none"
    hull_split: ClassVar[DockEdge] = "none"
    hull_overflow_x: ClassVar[Overflow] = "hidden"
    hull_overflow_y: ClassVar[Overflow] = "hidden"
    hull_scrollbar_policy: ClassVar[ScrollbarGutter] = "auto"
    vertical_scrollbar_size: ClassVar[int] = 2
    horizontal_scrollbar_size: ClassVar[int] = 1
    hull_scrollbar_visibility: ClassVar[ScrollbarVisibility] = "visible"
    hull_align_horizontal: ClassVar[AlignHorizontal] = "left"
    hull_align_vertical: ClassVar[AlignVertical] = "top"
    hull_content_align_horizontal: ClassVar[AlignHorizontal] = "left"
    hull_content_align_vertical: ClassVar[AlignVertical] = "top"
    hull_grid_rows: ClassVar[tuple[Scalar, ...]] = ()
    hull_grid_columns: ClassVar[tuple[Scalar, ...]] = ()
    hull_grid_size_columns: ClassVar[int] = 1
    hull_grid_size_rows: ClassVar[int] = 0
    hull_grid_gutter_horizontal: ClassVar[int] = 0
    hull_grid_gutter_vertical: ClassVar[int] = 0
    hull_row_span: ClassVar[int] = 1
    hull_column_span: ClassVar[int] = 1
    keyline: ClassVar[tuple[str, Color]] = ("none", TRANSPARENT)
    position: ClassVar[Position] = "relative"
    hull_overlay: ClassVar[Overlay] = "none"
    hull_constrain_x: ClassVar[Constrain] = "none"
    hull_constrain_y: ClassVar[Constrain] = "none"
    hull_placement_offset: ClassVar[ScalarOffset | None] = None
    hull_layer_name: ClassVar[str] = DEFAULT_LAYER
    hull_layer_order: ClassVar[tuple[str, ...] | None] = None
    hull_line_align: ClassVar[TextAlign] = "start"
    hull_line_wrap: ClassVar[TextWrap] = "wrap"
    hull_line_overflow: ClassVar[TextOverflow] = "fold"
    hull_line_pad: ClassVar[int] = 0
    hull_pointer: ClassVar[PointerShape] = "default"
    starts_displayed: ClassVar[bool] = True
    starts_visible: ClassVar[bool] = True
    is_system_overlay: ClassVar[bool] = False

    _hull_override: HullOverride | None = None
    _hull_proxy: BoundHullProxy | None = None

    def _on_hull_override_changed(self) -> None:
        pass

    def _ensure_hull_proxy(self) -> BoundHullProxy:
        proxy = self._hull_proxy
        if proxy is None:
            ov = _EMPTY_HULL_OVERRIDE if self._hull_override is None else self._hull_override
            proxy = BoundHullProxy(self, ov)
            self._hull_proxy = proxy
        return proxy

    @property
    def hull(self) -> HullOverride:
        if self._hull_override is None:
            self._hull_override = HullOverride(on_change=self._on_hull_override_changed)
            if self._hull_proxy is None:
                self._hull_proxy = BoundHullProxy(self, self._hull_override)
            else:
                self._hull_proxy._ov = self._hull_override
        return self._hull_override

    @property
    def geometry(self) -> BoxGeometry:
        return self._ensure_hull_proxy()

    @property
    def text_format(self) -> TextFormat:
        return self._ensure_hull_proxy()

    @property
    def border(self) -> Edges:
        return EMPTY_EDGES

    @property
    def content_align(self) -> tuple[AlignHorizontal, AlignVertical]:
        if self._hull_override is not None:
            h = self.hull_content_align_horizontal if self._hull_override.content_align_horizontal is None else self._hull_override.content_align_horizontal
            v = self.hull_content_align_vertical if self._hull_override.content_align_vertical is None else self._hull_override.content_align_vertical
            return (h, v)
        return (self.hull_content_align_horizontal, self.hull_content_align_vertical)

    def active_look_classes(self) -> tuple[type, ...]:
        return ()

    @property
    def pointer(self) -> PointerShape:
        if self._hull_override is not None and self._hull_override.pointer_shape is not None:
            return self._hull_override.pointer_shape
        looks = self.active_look_classes()
        if looks:
            resolved: PointerShape | None = None
            for look_cls in looks:
                if issubclass(look_cls, SpatialHull):
                    resolved = look_cls.hull_pointer
            if resolved is not None:
                return resolved
        return self.hull_pointer

    @property
    def line_align(self) -> TextAlign:
        if self._hull_override is not None and self._hull_override.line_align is not None:
            return self._hull_override.line_align
        return self.hull_line_align

    @property
    def line_wrap(self) -> TextWrap:
        if self._hull_override is not None and self._hull_override.line_wrap is not None:
            return self._hull_override.line_wrap
        return self.hull_line_wrap

    @property
    def line_overflow(self) -> TextOverflow:
        if self._hull_override is not None and self._hull_override.line_overflow is not None:
            return self._hull_override.line_overflow
        return self.hull_line_overflow

    @property
    def line_pad(self) -> int:
        if self._hull_override is not None and self._hull_override.line_pad is not None:
            return self._hull_override.line_pad
        return self.hull_line_pad

class AutoWidth(SpatialHull):
    hull_width = AUTO


class AutoHeight(SpatialHull):
    hull_height = AUTO


class FillWidth(SpatialHull):
    hull_width = FILL


class FillHeight(SpatialHull):
    hull_height = Scalar(1.0, Unit.FRACTION, Unit.HEIGHT)


class FullWidthPercent(SpatialHull):
    hull_width = FULL_WIDTH


class FullHeightPercent(SpatialHull):
    hull_height = FULL_HEIGHT


class FullViewport(FillWidth, FillHeight):
    """Occupies the full remaining width and height of its parent viewport."""


class OneRow(SpatialHull):
    hull_height = ONE_CELL


class ThreeRows(SpatialHull):
    hull_height = Scalar.from_number(3)


class ClippedHull(SpatialHull):
    hull_overflow_x = "hidden"
    hull_overflow_y = "hidden"


class AutoViewport(SpatialHull):
    hull_overflow_x = "auto"
    hull_overflow_y = "auto"


class VerticalViewport(SpatialHull):
    hull_overflow_x = "hidden"
    hull_overflow_y = "auto"


class HorizontalViewport(SpatialHull):
    hull_overflow_x = "auto"
    hull_overflow_y = "hidden"


class CenteredHull(SpatialHull):
    hull_align_horizontal = "center"
    hull_align_vertical = "middle"
    hull_content_align_horizontal = "center"
    hull_content_align_vertical = "middle"


class HorizontalCentered(SpatialHull):
    hull_align_horizontal = "center"
    hull_content_align_horizontal = "center"


class VerticalMiddle(SpatialHull):
    hull_align_vertical = "middle"
    hull_content_align_vertical = "middle"


class DockedTop(SpatialHull):
    hull_dock = "top"


class DockedBottom(SpatialHull):
    hull_dock = "bottom"


class DockedLeft(SpatialHull):
    hull_dock = "left"


class DockedRight(SpatialHull):
    hull_dock = "right"


class SplitLeft(SpatialHull):
    hull_split = "left"


class SplitRight(SpatialHull):
    hull_split = "right"


class OverlayHull(SpatialHull):
    hull_overlay = "screen"


class SystemOverlay(OverlayHull):
    is_system_overlay = True


class StartsHidden(SpatialHull):
    starts_displayed = False


class Unpadded(SpatialHull):
    hull_padding = NULL_SPACING


class SidePadded(SpatialHull):
    hull_padding = Spacing(0, 1, 0, 1)


class BoxPadded(SpatialHull):
    hull_padding = Spacing(1, 2, 1, 2)


class FlushMargin(SpatialHull):
    hull_margin = NULL_SPACING


class SideMargin(SpatialHull):
    hull_margin = Spacing(0, 1, 0, 1)


class NoWrapText(SpatialHull):
    hull_line_wrap = "nowrap"


class EllipsisText(NoWrapText):
    hull_line_overflow = "ellipsis"


class PointerHand(SpatialHull):
    hull_pointer = "pointer"


class CenteredChildren(SpatialHull):
    hull_align_horizontal = "center"
    hull_align_vertical = "middle"


class CenteredContent(SpatialHull):
    hull_content_align_horizontal = "center"
    hull_content_align_vertical = "middle"


class CenteredText(SpatialHull):
    hull_line_align = "center"


class RightAlignedText(SpatialHull):
    hull_line_align = "right"


class ClippedText(SpatialHull):
    hull_line_overflow = "clip"


class SpacedAbove(SpatialHull):
    hull_margin = Spacing(1, 0, 0, 0)


class SpacedBelow(SpatialHull):
    hull_margin = Spacing(0, 0, 1, 0)


class SpacedAround(SpatialHull):
    hull_margin = Spacing(1, 0, 1, 0)


class RightPadded(SpatialHull):
    hull_padding = Spacing(0, 1, 0, 0)


class LeftPadded(SpatialHull):
    hull_padding = Spacing(0, 0, 0, 1)


class RightMargin(SpatialHull):
    hull_margin = Spacing(0, 1, 0, 0)


class LeftMargin(SpatialHull):
    hull_margin = Spacing(0, 0, 0, 1)


class StableGutter(SpatialHull):
    hull_scrollbar_policy = "stable"


class DialogMaxHeight(VerticalViewport):
    hull_max_height = Scalar(45.0, Unit.VIEW_HEIGHT, Unit.WIDTH)


class ScrollViewport(SpatialHull):
    hull_overflow_x = "scroll"
    hull_overflow_y = "scroll"


class HiddenScrollbars(SpatialHull):
    vertical_scrollbar_size = 0
    horizontal_scrollbar_size = 0


class SplitTop(SpatialHull):
    hull_split = "top"


class SplitBottom(SpatialHull):
    hull_split = "bottom"
