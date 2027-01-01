"""Composable C3 view bases uniting SpatialHull, Materialized paint, and Widget."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.style import Style as RichStyle

from textual import events
from textual._on import on
from textual._paint_state import PaintLayer
from textual._styles_cache import FramePaint
from textual.box_model import BoxGeometry, Dimension
from textual.color import Color
from textual.engine.hull import SpatialHull
from textual.engine.scalars import (
    AUTO,
    EMPTY_EDGES,
    FILL,
    AlignHorizontal,
    AlignVertical,
    BoxSizing,
    Constrain,
    DockEdge,
    Edges,
    Expand,
    Overflow,
    Overlay,
    Position,
    Scalar,
    ScalarOffset,
    ScrollbarGutter,
    ScrollbarVisibility,
    TextAlign,
    TextOverflow,
    TextWrap,
)
from textual.events import Unmount
from textual.geometry import Spacing
from textual.text_format import TextFormat
from textual.widget import Widget

if TYPE_CHECKING:
    from textual.app import App
    from textual.layout import Layout


class BoxView(BoxGeometry, PaintLayer, FramePaint, Widget):
    """Class-owned native geometry and frame paint delegating un-overridden properties to C3 SpatialHull/Materialized."""

    @property
    def width(self) -> Dimension:
        return self._ensure_hull_proxy().width

    @property
    def height(self) -> Dimension:
        return self._ensure_hull_proxy().height

    @property
    def min_width(self) -> Dimension:
        return self._ensure_hull_proxy().min_width

    @property
    def min_height(self) -> Dimension:
        return self._ensure_hull_proxy().min_height

    @property
    def max_width(self) -> Dimension:
        return self._ensure_hull_proxy().max_width

    @property
    def max_height(self) -> Dimension:
        return self._ensure_hull_proxy().max_height

    @property
    def padding(self) -> Spacing:
        return self._ensure_hull_proxy().padding

    @property
    def margin(self) -> Spacing:
        return self._ensure_hull_proxy().margin

    @property
    def dock(self) -> DockEdge:
        return self._ensure_hull_proxy().dock

    @property
    def split(self) -> DockEdge:
        return self._ensure_hull_proxy().split

    @property
    def overflow_x(self) -> Overflow:
        return self._ensure_hull_proxy().overflow_x

    @property
    def overflow_y(self) -> Overflow:
        return self._ensure_hull_proxy().overflow_y

    @property
    def scrollbar_policy(self) -> ScrollbarGutter:
        return self._ensure_hull_proxy().scrollbar_policy

    @property
    def scrollbar_visibility(self) -> ScrollbarVisibility:
        return self._ensure_hull_proxy().scrollbar_visibility

    @property
    def align_horizontal(self) -> AlignHorizontal:
        return self._ensure_hull_proxy().align_horizontal

    @property
    def align_vertical(self) -> AlignVertical:
        return self._ensure_hull_proxy().align_vertical

    @property
    def grid_rows(self) -> tuple[Scalar, ...]:
        return self._ensure_hull_proxy().grid_rows

    @property
    def grid_columns(self) -> tuple[Scalar, ...]:
        return self._ensure_hull_proxy().grid_columns

    @property
    def grid_size_columns(self) -> int:
        return self._ensure_hull_proxy().grid_size_columns

    @property
    def grid_size_rows(self) -> int:
        return self._ensure_hull_proxy().grid_size_rows

    @property
    def grid_gutter_horizontal(self) -> int:
        return self._ensure_hull_proxy().grid_gutter_horizontal

    @property
    def grid_gutter_vertical(self) -> int:
        return self._ensure_hull_proxy().grid_gutter_vertical

    @property
    def row_span(self) -> int:
        return self._ensure_hull_proxy().row_span

    @property
    def column_span(self) -> int:
        return self._ensure_hull_proxy().column_span

    @property
    def overlay(self) -> Overlay:
        return self._ensure_hull_proxy().overlay

    @property
    def constrain_x(self) -> Constrain:
        return self._ensure_hull_proxy().constrain_x

    @property
    def constrain_y(self) -> Constrain:
        return self._ensure_hull_proxy().constrain_y

    @property
    def child_layout(self) -> Layout | None:
        return self._ensure_hull_proxy().child_layout

    @property
    def placement_offset(self) -> ScalarOffset | None:
        return self._ensure_hull_proxy().placement_offset

    @placement_offset.setter
    def placement_offset(self, offset: ScalarOffset | None) -> None:
        self.hull.set_offset(offset)

    @property
    def layer_name(self) -> str:
        return self._ensure_hull_proxy().layer_name

    @property
    def layer_order(self) -> tuple[str, ...] | None:
        return self._ensure_hull_proxy().layer_order

    @property
    def paint_foreground(self) -> Color | None:
        return self.bound_material.paint_foreground

    @property
    def paint_background(self) -> Color | None:
        return self.bound_material.paint_background

    @property
    def background_tint(self) -> Color:
        return self.bound_material.background_tint

    @property
    def text_style(self) -> RichStyle:
        return self.bound_material.text_style

    @property
    def text_opacity(self) -> float:
        return self.bound_material.text_opacity

    @property
    def layer_opacity(self) -> float:
        return self.bound_material.layer_opacity

    @property
    def auto_color(self) -> bool:
        return self.bound_material.auto_color

    @property
    def border(self) -> Edges:
        return super().border

    @property
    def outline(self) -> Edges:
        return self.bound_material.outline

    @property
    def hatch(self) -> tuple[str, Color] | None:
        return self.bound_material.hatch

    @property
    def tint(self) -> Color:
        return self.bound_material.tint

    @property
    def border_title_align(self) -> AlignHorizontal:
        return self.bound_material.border_title_align

    @property
    def border_subtitle_align(self) -> AlignHorizontal:
        return self.bound_material.border_subtitle_align

    @property
    def geometry(self) -> BoxGeometry:
        return self

    @property
    def paint_layer(self) -> PaintLayer:
        return self

    @property
    def frame_paint(self) -> FramePaint:
        return self

    @property
    def paint_gutter(self) -> Spacing:
        return self.box_gutter

    def set_placement_offset(self, offset: ScalarOffset) -> None:
        self.hull.set_offset(offset)


class TextView(Widget):
    """C3 view owning native line-formatting policy."""

    @property
    def text_format(self) -> TextFormat:
        return self


class WidgetView(BoxView, TextView):
    """Full C3 composed view uniting spatial hull, shader material, and line formatting."""


class FocusWithin(Widget):
    """Focus changes invalidate paint without changing geometry or line policy."""

    def _post_register(self, app: App) -> None:
        super()._post_register(app)
        self.listen(events.DescendantFocus, self.refresh_paint)
        self.listen(events.DescendantBlur, self.refresh_paint)

    @on(Unmount)
    def _on_unmount(self) -> None:
        self.unlisten(events.DescendantFocus, self.refresh_paint)
        self.unlisten(events.DescendantBlur, self.refresh_paint)


class FocusWithinView(FocusWithin, WidgetView):
    """A whole native view with descendant-focus paint invalidation."""


__all__ = [
    "AUTO",
    "BoxView",
    "EMPTY_EDGES",
    "FILL",
    "FocusWithin",
    "FocusWithinView",
    "SpatialHull",
    "TextView",
    "WidgetView",
]
