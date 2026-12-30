"""Verification suite for the Arena Terminal Engine refactoring."""

from __future__ import annotations

import pytest
from ui_theme.scheme import AccentColour, BackgroundColour, PrimaryColour, SurfaceColour

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.engine import (
    CRITICALLY_DAMPED_CURVE,
    DISPLAY_HZ,
    SNAP_OUT_CURVE,
    AutoHeight,
    FillWidth,
    FlushingPhase,
    FrameSwapchain,
    FrameTick,
    InteractionFlag,
    KeyCommand,
    KinematicTrack,
    LookSlot,
    Material,
    Materialized,
    NoMatches,
    PanelTone,
    PendingPhase,
    PointerAction,
    PointerButtonCommand,
    PointerMoveCommand,
    PresentedPhase,
    PrimaryTone,
    RoundBorder,
    Simulated,
    SubtickCommandBuffer,
    SurfacePart,
    SuspendedPhase,
    TallBorder,
    TickClock,
    ViewportResizeCommand,
    WheelCommand,
    bind_material,
)
from textual.geometry import Size
from textual.widget import Widget
from textual.widgets import Button, Footer, Header, Input, Label, ListItem, ListView, Static, Switch, Tab, Tabs


# 1. Fail-Loud Zero-Shim Enforcement Tests


def test_forbidden_web_class_attributes_fail_loud() -> None:
    for forbidden in (
        "DEFAULT_CSS",
        "CSS",
        "CSS_PATH",
        "SCOPED_CSS",
        "DEFAULT_CLASSES",
        "COMPONENT_CLASSES",
    ):
        with pytest.raises(TypeError, match=forbidden):
            type("LegacyWebWidget", (Widget,), {forbidden: ""})


def test_forbidden_web_subclass_kwargs_fail_loud() -> None:
    with pytest.raises(TypeError, match="inherit_css"):
        type("LegacyInheritCssWidget", (Widget,), {}, inherit_css=False)


def test_forbidden_classes_init_kwarg_fails_loud() -> None:
    with pytest.raises(TypeError):
        Static("arena", classes="legacy-css-class")  # type: ignore[call-arg]


def test_forbidden_app_css_path_kwarg_fails_loud() -> None:
    with pytest.raises(TypeError):
        App(css_path="app.tcss")  # type: ignore[call-arg]


def test_css_selector_strings_in_queries_and_on_fail_loud() -> None:
    root = Vertical(Static("one", id="one"))
    with pytest.raises(TypeError, match="CSS selector string"):
        root.query("#one")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="CSS selector string"):
        root.query_one(".my-class")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="CSS selector string"):
        on(Button.Pressed, "#submit")  # type: ignore[arg-type]


def test_removed_web_packages_absent() -> None:
    with pytest.raises(ModuleNotFoundError):
        __import__("textual.css")
    with pytest.raises(ModuleNotFoundError):
        __import__("textual.dom")
    with pytest.raises(ModuleNotFoundError):
        __import__("textual.theme")
    with pytest.raises(ModuleNotFoundError):
        __import__("textual._animator")


# 2. C3 Multiple-Inheritance SpatialHull + Material Shader Deck & ui_theme Tests


class HudPart(SurfacePart, prefix="hud"):
    CALLOUT = "callout"


class ActiveLook(Materialized):
    material = Material(surface=AccentColour, auto_contrast=True)


class RestLook(Materialized):
    material = Material(surface=SurfaceColour)


class ArenaHudCard(FillWidth, AutoHeight, RoundBorder, PanelTone, Widget, can_focus=True):
    look = LookSlot(RestLook)
    hover_material = Material(surface=PrimaryColour, auto_contrast=True)
    part_materials = {
        HudPart.CALLOUT: Material(ink=AccentColour),
    }


def test_c3_mro_hull_and_shader_deck_composition() -> None:
    card = ArenaHudCard()
    assert card.geometry.width is not None and card.geometry.width.is_fraction
    assert card.geometry.height is not None and card.geometry.height.is_auto
    deck = ArenaHudCard.compiled_shader_deck()
    assert deck.rest.surface is not None
    assert deck.rest.border is not None and deck.rest.border.edge == "round"
    assert deck.focus is not None and deck.focus.border is not None
    assert "hud--callout" in deck.parts

    # State-driven shader selection without CSS cascade
    rest_bound = card.bound_material
    card.mouse_hover = True
    hover_bound = card.bound_material
    assert rest_bound.paint_background != hover_bound.paint_background

    card.mouse_hover = False
    card.look = ActiveLook
    assert card.effective_material().surface is AccentColour

    # O(1) scheme rebinding across ui_theme schemes
    app = App()
    dark_bg = bind_material(deck.rest, app.get_theme("textual-dark")).paint_background
    light_bg = bind_material(deck.rest, app.get_theme("textual-light")).paint_background
    assert dark_bg != light_bg


# 3. Deterministic 120 Hz TickClock & KinematicTrack Simulation Tests


class ProjectileActor(Simulated):
    def __init__(self, track: KinematicTrack) -> None:
        self.track = track
        self.position = 0.0

    def step_tick(self, tick: FrameTick) -> bool:
        self.position = self.track.sample(tick.mono_ns)
        return self.track.is_active(tick.mono_ns)


def test_tick_clock_deterministic_kinematics_and_zero_idle_wakeups() -> None:
    now = 1_000_000_000
    scheduled: list[float | None] = []

    clock = TickClock(scheduled.append, clock_ns=lambda: now, hz=DISPLAY_HZ)
    assert clock.active_count == 0
    assert scheduled == []

    track = KinematicTrack()
    track.snap(0.0, now)
    track.retarget(120.0, now, duration_seconds=0.100, curve=SNAP_OUT_CURVE)
    actor = ProjectileActor(track)

    clock.enroll(actor)
    assert clock.active_count == 1
    assert scheduled[-1] == pytest.approx(1.0 / DISPLAY_HZ)

    # Halfway at +50ms: SnapOutCubic reaches 1 - (0.5)^3 = 0.875 -> 105.0
    now += 50_000_000
    tick1 = clock.step()
    assert tick1.tick_id == 1
    assert actor.position == pytest.approx(105.0)
    assert clock.active_count == 1

    # Retarget mid-flight preserves continuity from 105.0 -> 205.0
    track.retarget(205.0, now, duration_seconds=0.050, curve=CRITICALLY_DAMPED_CURVE)
    now += 50_000_000
    clock.step()
    assert actor.position == pytest.approx(205.0)
    assert clock.active_count == 0
    # Clock withdraws idle wakeups automatically!
    assert scheduled[-1] is None


# 4. Sub-Tick Hardware Input Ingress & Causal Barrier Tests


def test_subtick_command_buffer_coalesces_motion_and_preserves_button_barriers() -> None:
    buf = SubtickCommandBuffer()
    buf.record(PointerMoveCommand(ingress_ns=100, x=1.0, y=2.0, delta_x=1, delta_y=0))
    buf.record(PointerMoveCommand(ingress_ns=150, x=4.0, y=3.0, delta_x=3, delta_y=1))
    assert buf.pending_count == 1

    # Button down forms a hard causal barrier: subsequent motion must NOT merge across the click!
    buf.record(PointerButtonCommand(ingress_ns=180, action=PointerAction.DOWN, x=4.0, y=3.0, button=1))
    buf.record(PointerMoveCommand(ingress_ns=210, x=6.0, y=3.0, delta_x=2, delta_y=0, button=1))
    buf.record(WheelCommand(ingress_ns=220, x=6.0, y=3.0, delta_x=0, delta_y=2))
    buf.record(WheelCommand(ingress_ns=230, x=6.0, y=3.0, delta_x=0, delta_y=3))
    buf.record(ViewportResizeCommand(ingress_ns=240, size=Size(80, 24)))
    buf.record(ViewportResizeCommand(ingress_ns=250, size=Size(120, 40)))
    buf.record(KeyCommand(ingress_ns=260, key="space", character=" "))

    drained = buf.drain()
    assert buf.pending_count == 0
    assert len(drained) == 6
    assert isinstance(drained[0], PointerMoveCommand) and drained[0].delta_x == 4 and drained[0].x == 4.0
    assert isinstance(drained[1], PointerButtonCommand) and drained[1].action is PointerAction.DOWN
    assert isinstance(drained[2], PointerMoveCommand) and drained[2].delta_x == 2
    assert isinstance(drained[3], WheelCommand) and drained[3].delta_y == 5
    assert isinstance(drained[4], ViewportResizeCommand) and drained[4].size == Size(120, 40)
    assert isinstance(drained[5], KeyCommand) and drained[5].key == "space"


# 5. FrameSwapchain Writer-Thread Flush Fence Tests


def test_frame_swapchain_fence_and_suspension_lifecycle() -> None:
    swap = FrameSwapchain()
    assert isinstance(swap.phase, PendingPhase)
    assert not swap.is_presented

    flush_callbacks: list[object] = []
    presented_hits: list[int] = []
    swap.defer_until_presented(lambda: presented_hits.append(swap.generation))

    swap.begin_frame()
    swap.notify_dispatched(flush_callbacks.append)
    assert isinstance(swap.phase, FlushingPhase)
    assert presented_hits == []

    # Complete writer-thread flush fence
    assert len(flush_callbacks) == 1
    callable_cb = flush_callbacks.pop()
    assert callable(callable_cb)
    callable_cb()
    assert isinstance(swap.phase, PresentedPhase)
    assert swap.is_presented
    assert presented_hits == [1]

    # Suspend & resume
    repaints: list[bool] = []
    swap.suspend()
    assert isinstance(swap.phase, SuspendedPhase)
    swap.resume(lambda: repaints.append(True))
    assert swap.is_presented


# 6. End-to-End Headless Engine Scene, Nominal @on Dispatch, Theme Swap, & Controls


class ArenaTestApp(App[None]):
    def __init__(self) -> None:
        super().__init__()
        self.clicks: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical():
            yield ArenaHudCard(id="hud-card")
            with Horizontal():
                yield Button("Launch", id="launch-btn", variant="primary")
                yield Switch(value=False, id="arm-switch")
            yield Input(placeholder="Callsign", id="callsign")
            yield Tabs(Tab("Arena", id="tab-arena"), Tab("Telemetry", id="tab-telemetry"))
            yield ListView(ListItem(Label("CPMA")), ListItem(Label("Reflex")))
        yield Footer()

    @on(Button.Pressed, Button)
    def handle_button(self, event: Button.Pressed) -> None:
        self.clicks.append(event.button.id or "")


@pytest.mark.asyncio
async def test_headless_arena_scene_lifecycle_and_nominal_routing() -> None:
    app = ArenaTestApp()
    async with app.run_test(size=(100, 30)) as pilot:
        assert app.screen.swapchain.is_presented
        hud = app.query_one(ArenaHudCard)
        assert hud.region.width > 0

        btn = app.query_one(Button)
        await pilot.click(Button)
        assert app.clicks == ["launch-btn"]

        sw = app.query_one(Switch)
        sw.toggle()
        await pilot.wait_for_animation()
        assert sw.value is True
        assert sw._slider_position == pytest.approx(1.0)

        # Switch ui_theme scheme live without CSS reparsing
        app.theme = "nord"
        await pilot.pause()
        assert app.colour_scheme.name == "nord"

        # Query non-existent subtype raises NoMatches cleanly
        class UnmountedMarker(Widget):
            pass

        with pytest.raises(NoMatches):
            app.query_one(UnmountedMarker)
