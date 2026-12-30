"""Spatial container archetypes composed via C3 multiple inheritance."""
from __future__ import annotations


from formbridge.navigation_commands import ScrollCommand

from textual.engine.hull import (
    AutoHeight,
    AutoViewport,
    AutoWidth,
    CenteredHull,
    ClippedHull,
    FillHeight,
    FillWidth,
    FullViewport,
    HorizontalCentered,
    HorizontalViewport,
    VerticalMiddle,
    VerticalViewport,
)
from textual.engine.scalars import Scalar
from textual.layouts.grid import GridLayout
from textual.layouts.horizontal import HorizontalLayout
from textual.layouts.vertical import VerticalLayout
from textual.widget import Widget


class VerticalContainer(Widget):
    """Stacks child surfaces vertically; remains a container when empty."""

    DEFAULT_LAYOUT = VerticalLayout


class HorizontalContainer(Widget):
    """Arranges child surfaces in a horizontal row; remains a container when empty."""

    DEFAULT_LAYOUT = HorizontalLayout


class GridContainer(Widget):
    """Places child surfaces onto a 2D spatial cell grid."""

    DEFAULT_LAYOUT = GridLayout


class Container(FullViewport, ClippedHull, VerticalContainer):
    """Full-viewport clipped vertical container."""


class ScrollableContainer(
    FullViewport,
    AutoViewport,
    VerticalContainer,
    can_focus=True,
    key_families=(ScrollCommand,),
):
    """Focusable two-axis scrollable viewport container."""

    ALLOW_MAXIMIZE = False

    def __init__(
        self,
        *children: Widget,
        name: str | None = None,
        id: str | None = None,
        disabled: bool = False,
        can_focus: bool | None = None,
        can_focus_children: bool | None = None,
        can_maximize: bool | None = None,
    ) -> None:
        super().__init__(*children, name=name, id=id, disabled=disabled)
        if can_focus is not None:
            self.can_focus = can_focus
        if can_focus_children is not None:
            self.can_focus_children = can_focus_children
        self.can_maximize = can_maximize

    @property
    def allow_maximize(self) -> bool:
        return super().allow_maximize if self.can_maximize is None else self.can_maximize


class Vertical(FullViewport, VerticalViewport, VerticalContainer):
    """Full-viewport vertically scrollable column container."""


class VerticalGroup(FillWidth, AutoHeight, ClippedHull, VerticalContainer):
    """Auto-height full-width vertical stack."""


class Horizontal(FullViewport, HorizontalViewport, HorizontalContainer):
    """Full-viewport horizontally scrollable row container."""


class HorizontalGroup(AutoWidth, AutoHeight, ClippedHull, HorizontalContainer):
    """Intrinsic-height horizontal row group."""

    hull_width = Scalar.parse("1fr")


class VerticalScroll(VerticalViewport, ScrollableContainer):
    """Focusable vertical-only scroll viewport."""


class HorizontalScroll(HorizontalViewport, ScrollableContainer):
    """Focusable horizontal-only scroll viewport."""

    DEFAULT_LAYOUT = HorizontalLayout


class Center(FillWidth, AutoHeight, HorizontalCentered, VerticalContainer):
    """Horizontally centers child surfaces across available width."""


class Right(FillWidth, AutoHeight, VerticalContainer):
    """Right-aligns child surfaces across available width."""

    hull_align_horizontal = "right"


class Middle(AutoWidth, FillHeight, VerticalMiddle, VerticalContainer):
    """Vertically centers child surfaces within available height."""


class CenterMiddle(FullViewport, CenteredHull, VerticalContainer):
    """Centers child surfaces on both axes across the full viewport."""


class Grid(FullViewport, AutoViewport, GridContainer):
    """Full-viewport 2D grid container."""


class ItemGrid(FullViewport, AutoViewport, GridContainer):
    """Responsive grid container sizing column count from minimum/maximum cell width."""

    def __init__(
        self,
        *children: Widget,
        name: str | None = None,
        id: str | None = None,
        disabled: bool = False,
        min_column_width: int | None = None,
        max_column_width: int | None = None,
        regular: bool = False,
        stretch_height: bool = True,
    ) -> None:
        super().__init__(*children, name=name, id=id, disabled=disabled)
        self._min_column_width = min_column_width
        self._max_column_width = max_column_width
        self._regular = regular
        self._stretch_height = stretch_height
