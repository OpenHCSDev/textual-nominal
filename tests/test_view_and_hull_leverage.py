from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import VerticalGroup
from textual.color import Color
from textual.engine import (
    AUTO,
    FILL,
    BorderSpec,
    Borderless,
    CenteredChildren,
    CenteredText,
    DialogMaxHeight,
    LookSlot,
    Material,
    Materialized,
    PrimaryInk,
    RightPadded,
    ShadedBackdrop,
    SpacedAround,
    SpatialHull,
    StableGutter,
    TransparentSurface,
)
from textual.view import BoxView, FocusWithin, FocusWithinView, WidgetView
from textual.widgets import Collapsible, Input, Label
from ui_theme.scheme import MutedColour, PrimaryColour, SecondaryColour


class _IdleEdge(Materialized, SpatialHull):
    material = Material(border=BorderSpec.top("solid", SecondaryColour))
    hull_pointer = "default"


class _GrabbedEdge(_IdleEdge):
    material = Material(border=BorderSpec.top("solid", PrimaryColour, alpha=0.7))
    hull_pointer = "ns-resize"


class _CustomView(SpacedAround, RightPadded, PrimaryInk, FocusWithinView, VerticalGroup):
    width = FILL
    edge = LookSlot(_IdleEdge)


def test_box_view_and_look_slot_hull_delegation() -> None:
    view = _CustomView()
    assert view.geometry is view
    assert view.width == FILL
    assert view.height == AUTO
    assert view.padding.right == 1
    assert view.margin.top == 1 and view.margin.bottom == 1
    assert view.pointer == "default"
    assert view.border.top[0] == "solid" and view.border.bottom[0] == ""

    view.edge = _GrabbedEdge
    assert view.pointer == "ns-resize"
    assert abs(view.border.top[1].a - 0.7) < 1e-6


def test_shader_none_clears_instance_override_back_to_rest() -> None:
    view = _CustomView()
    base_fg = view.paint_foreground
    view.shader.set_ink(MutedColour)
    assert view.paint_foreground != base_fg
    view.shader.set_ink(None)
    assert view.paint_foreground == base_fg

    view.shader.set_surface(Color(10, 20, 30, 0.5))
    assert view.paint_background == Color(10, 20, 30, 0.5)
    view.shader.set_surface(None)
    assert view.paint_background is None


async def test_collapsible_and_focus_within_view_mount() -> None:
    class _Demo(App[None]):
        def compose(self) -> ComposeResult:
            with Collapsible(title="Details", collapsed=False):
                yield Label("Body")
            with _CustomView():
                yield Input(value="hello")

    app = _Demo()
    async with app.run_test() as pilot:
        await pilot.pause()
        inp = app.query_one(Input)
        inp.focus()
        await pilot.pause()
        assert app.query_one(_CustomView).has_focus_within
