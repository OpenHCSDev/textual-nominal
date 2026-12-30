"""Spatial container archetypes with clean C3 trait composition."""
from __future__ import annotations

from formbridge.navigation_commands import ScrollCommand

from textual.engine.scalars import AUTO, FILL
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


class Container(VerticalContainer):
    """Full-viewport clipped vertical container."""

    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "hidden"
    hull_overflow_y = "hidden"


class ScrollableContainer(
    VerticalContainer,
    can_focus=True,
    key_families=(ScrollCommand,),
):
    """Focusable two-axis scrollable viewport container."""

    ALLOW_MAXIMIZE = False
    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "auto"
    hull_overflow_y = "auto"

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


class Vertical(VerticalContainer):
    """Full-viewport vertically scrollable column container."""

    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "hidden"
    hull_overflow_y = "auto"


class VerticalGroup(VerticalContainer):
    """Auto-height full-width vertical stack."""

    hull_width = FILL
    hull_height = AUTO
    hull_overflow_x = "hidden"
    hull_overflow_y = "hidden"


class Horizontal(HorizontalContainer):
    """Full-viewport horizontally scrollable row container."""

    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "auto"
    hull_overflow_y = "hidden"


class HorizontalGroup(HorizontalContainer):
    """Intrinsic-height horizontal row group."""

    hull_width = FILL
    hull_height = AUTO
    hull_overflow_x = "hidden"
    hull_overflow_y = "hidden"


class VerticalScroll(ScrollableContainer):
    """Focusable vertical-only scroll viewport."""

    hull_overflow_x = "hidden"
    hull_overflow_y = "auto"


class HorizontalScroll(ScrollableContainer):
    """Focusable horizontal-only scroll viewport."""

    DEFAULT_LAYOUT = HorizontalLayout
    hull_overflow_x = "auto"
    hull_overflow_y = "hidden"


class Center(VerticalContainer):
    """Horizontally centers child surfaces across available width."""

    hull_width = FILL
    hull_height = AUTO
    hull_align_horizontal = "center"


class Right(VerticalContainer):
    """Right-aligns child surfaces across available width."""

    hull_width = FILL
    hull_height = AUTO
    hull_align_horizontal = "right"


class Middle(VerticalContainer):
    """Vertically centers child surfaces within available height."""

    hull_width = AUTO
    hull_height = FILL
    hull_align_vertical = "middle"


class CenterMiddle(VerticalContainer):
    """Centers child surfaces on both axes across the full viewport."""

    hull_width = FILL
    hull_height = FILL
    hull_align_horizontal = "center"
    hull_align_vertical = "middle"


class Grid(GridContainer):
    """Full-viewport 2D grid container."""

    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "auto"
    hull_overflow_y = "auto"


class ItemGrid(GridContainer):
    """Responsive grid container sizing column count from minimum/maximum cell width."""

    hull_width = FILL
    hull_height = FILL
    hull_overflow_x = "auto"
    hull_overflow_y = "auto"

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
