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



def test_ansi_scheme_markup_tokens_part_material_and_collapsible_title() -> None:
    from textual.color import Color
    from textual.content import Content
    from textual.engine import (
        DEFAULT_SCHEME,
        SCHEME_BY_NAME,
        HiddenScrollbars,
        Material,
        ScrollViewport,
        SplitBottom,
        SurfacePart,
        bind_material,
        resolve_colour_ref,
    )
    from textual.markup import parse_style
    from textual.widget import Widget
    from textual.widgets import Collapsible
    from textual.widgets._collapsible import CollapsibleTitle
    from ui_theme.scheme import AccentColour, BlockCursorTextStyle, ForegroundColour, PrimaryColour

    ansi_dark = SCHEME_BY_NAME["ansi-dark"]
    assert resolve_colour_ref(ForegroundColour, ansi_dark) == Color(0, 0, 0, ansi=-1)
    assert resolve_colour_ref(PrimaryColour, ansi_dark) == Color(0, 0, 0, ansi=4)
    assert parse_style("bold $text-primary") is not None
    assert parse_style("$text-error on $error-muted") is not None
    assert Content.from_markup("[bold $text-warning]Alert[/]") is not None
    assert bind_material(Material(emphasis=BlockCursorTextStyle), DEFAULT_SCHEME) is not None

    class DemoPart(SurfacePart, prefix="demo-part"):
        BADGE = "badge"

    class DynamicPartWidget(ScrollViewport, HiddenScrollbars, SplitBottom, Widget):
        active: bool = False
        part_materials = {DemoPart.BADGE: Material(ink=PrimaryColour)}

        def part_material(self, part: SurfacePart | str) -> Material:
            base = super().part_material(part)
            return base.overlay(Material(ink=AccentColour)) if self.active else base

    w = DynamicPartWidget()
    assert w.hull_overflow_x == "scroll" and w.vertical_scrollbar_size == 0 and w.hull_split == "bottom"
    c_rest = w.get_component_styles(DemoPart.BADGE).color
    w.active = True
    c_active = w.get_component_styles(DemoPart.BADGE).color
    assert c_rest != c_active

    class CustomTitle(CollapsibleTitle):
        pass

    class CustomCollapsible(Collapsible):
        Title = CustomTitle

    col = CustomCollapsible(title="Section")
    assert isinstance(col._title, CustomTitle)



def test_all_hull_and_material_traits_compose_via_c3_with_containers_widgets_and_screens() -> None:
    from textual import containers, widgets
    from textual.engine import (
        AutoHeight,
        AutoViewport,
        AutoWidth,
        BackgroundTone,
        CenteredChildren,
        ClippedHull,
        FillHeight,
        FillWidth,
        FullViewport,
        HorizontalViewport,
        OneRow,
        ThreeRows,
        VerticalViewport,
    )
    from textual.screen import ModalScreen, Screen

    bases = (
        containers.Container,
        containers.ScrollableContainer,
        containers.Vertical,
        containers.VerticalGroup,
        containers.VerticalScroll,
        containers.Horizontal,
        containers.HorizontalGroup,
        containers.HorizontalScroll,
        containers.Grid,
        containers.ItemGrid,
        containers.Center,
        containers.Middle,
        containers.Right,
        containers.CenterMiddle,
        widgets.Input,
        widgets.Select,
        widgets.OptionList,
        widgets.DataTable,
        widgets.TextArea,
        Screen,
        ModalScreen,
    )
    traits = (
        FillWidth,
        FillHeight,
        FullViewport,
        AutoWidth,
        AutoHeight,
        OneRow,
        ThreeRows,
        ClippedHull,
        AutoViewport,
        VerticalViewport,
        HorizontalViewport,
        CenteredChildren,
        BackgroundTone,
    )
    for base in bases:
        for trait in traits:
            sub = type(f"_{trait.__name__}_{base.__name__}", (trait, base), {})
            assert issubclass(sub, base) and issubclass(sub, trait)


def test_composite_hull_and_material_mixins_compose_in_both_orders_with_entities() -> None:
    from textual.engine import AutoHeight, Borderless, MutedInk, Unpadded
    from textual.widgets import Collapsible, OptionList, Static

    class HullThenMaterial(AutoHeight, MutedInk):
        pass

    class MaterialThenHull(Borderless, Unpadded):
        pass

    class CombinedOnCollapsible(HullThenMaterial, MaterialThenHull, Collapsible):
        pass

    class ReversedOnOptionList(MaterialThenHull, HullThenMaterial, OptionList):
        pass

    class CombinedOnStatic(HullThenMaterial, MaterialThenHull, Static):
        pass

    assert issubclass(CombinedOnCollapsible, Collapsible)
    assert issubclass(ReversedOnOptionList, OptionList)
    assert issubclass(CombinedOnStatic, Static)
