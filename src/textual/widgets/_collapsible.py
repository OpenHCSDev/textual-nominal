from __future__ import annotations
from typing import ClassVar
from ui_theme.scheme import (
    AccentColour,
    BackgroundColour,
    BlockCursorBackgroundColour,
    BlockCursorForegroundColour,
    BlockHoverBackgroundColour,
    BlurredBorderColour,
    BoostColour,
    BorderColour,
    ButtonForegroundColour,
    ErrorColour,
    FooterBackgroundColour,
    FooterDescriptionForegroundColour,
    FooterKeyForegroundColour,
    ForegroundColour,
    ForegroundMutedColour,
    InputCursorBackgroundColour,
    InputCursorForegroundColour,
    InputSelectionBackgroundColour,
    InputSelectionForegroundColour,
    MutedColour,
    PanelColour,
    PrimaryColour,
    RuleColour,
    SecondaryColour,
    SuccessColour,
    SurfaceColour,
    SurfaceHoverColour,
    WarningColour,
)
from textual.color import TRANSPARENT, Color
from textual.engine.hull import AUTO, FILL
from textual.engine.material import (
    BOLD_STYLE,
    BorderSpec,
    DIM_STYLE,
    EMPTY_MATERIAL,
    ITALIC_STYLE,
    InteractionFlag,
    Material,
    NO_BORDER,
    REVERSE_STYLE,
    STRIKE_STYLE,
    UNDERLINE_STYLE,
)
from textual.engine.scalars import Scalar, Unit
from textual.geometry import Spacing


from textual._activation import PrimaryActivation

from textual import events
from textual.app import ComposeResult
from textual.binding import MethodBinding
from textual.containers import Container
from textual.content import Content, ContentText
from textual.engine.query import NoMatches
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.view import AUTO
from textual.widgets import Static
from textual._on import on

__all__ = ["Collapsible", "CollapsibleTitle"]


class CollapsibleTitle(PrimaryActivation, Static, can_focus=True):
    """Title and symbol for the Collapsible."""

    BINDING_GROUP_TITLE = "Collapsible"

    ALLOW_SELECT = False
    hull_width = AUTO
    hull_height = AUTO
    hull_padding = Spacing(0, 1, 0, 1)
    hull_pointer = 'pointer'
    material = Material(ink=ForegroundColour)
    focus_material = Material(surface=BlockCursorBackgroundColour, ink=BlockCursorForegroundColour)

    """
    | Key(s) | Description |
    | :- | :- |
    | enter | Toggle the collapsible. |
    """

    collapsed = reactive(True)
    label: reactive[ContentText] = reactive(Content("Toggle"), always_update=True)

    def __init__(
        self,
        *,
        label: ContentText,
        collapsed_symbol: str,
        expanded_symbol: str,
        collapsed: bool,
    ) -> None:
        super().__init__()
        self.collapsed_symbol = collapsed_symbol
        self.expanded_symbol = expanded_symbol
        # Both inputs belong to the initial title. Do not render reactive
        # defaults or an intermediate collapsed symbol before acquiring them.
        self.set_reactive(CollapsibleTitle.label, Content.from_text(label))
        self.set_reactive(CollapsibleTitle.collapsed, collapsed)
        self._update_label()

    class Toggle(Message):
        """Request toggle."""

    @on(events.Click)
    async def _on_click(self, event: events.Click) -> None:
        """Inform ancestor we want to toggle."""
        event.stop()
        self.post_message(self.Toggle())

    @property
    def primary_activation(self):
        return self.action_toggle_collapsible

    @MethodBinding.declare("enter")
    def action_toggle_collapsible(self) -> None:
        """Toggle the state of the parent collapsible."""
        self.post_message(self.Toggle())

    def validate_label(self, label: ContentText) -> Content:
        return Content.from_text(label)

    def _update_label(self) -> None:
        assert isinstance(self.label, Content)
        if self.collapsed:
            self.update(Content.assemble(self.collapsed_symbol, " ", self.label))
        else:
            self.update(Content.assemble(self.expanded_symbol, " ", self.label))

    def _watch_label(self) -> None:
        self._update_label()

    def _watch_collapsed(self, collapsed: bool) -> None:
        self._update_label()


class Collapsible(Widget):
    """A collapsible container."""

    ALLOW_MAXIMIZE = True
    collapsed = reactive(True, init=False)
    # The constructor publishes the supplied title through the normal watcher
    # path. The default is not a separate title publication; Content's text-only
    # equality must also not suppress changes to spans or action metadata.
    title: reactive[ContentText] = reactive("Toggle", init=False, always_update=True)

    hull_width = FILL
    hull_height = AUTO
    hull_padding = Spacing(0, 0, 0, 1)
    material = Material(surface=SurfaceColour, border=BorderSpec(edge='hkey', colour=BackgroundColour, right_edge='', right_colour=TRANSPARENT, bottom_edge='', bottom_colour=TRANSPARENT, left_edge='', left_colour=TRANSPARENT))

    class Toggled(Message):
        """Parent class subclassed by `Collapsible` messages.

        Can be handled with `on(Collapsible.Toggled)` if you want to handle expansions
        and collapsed in the same way, or you can handle the specific events individually.
        """

        def __init__(self, collapsible: Collapsible) -> None:
            """Create an instance of the message.

            Args:
                collapsible: The `Collapsible` widget that was toggled.
            """
            self.collapsible: Collapsible = collapsible
            """The collapsible that was toggled."""
            super().__init__()

        @property
        def control(self) -> Collapsible:
            """An alias for [Toggled.collapsible][textual.widgets.Collapsible.Toggled.collapsible]."""
            return self.collapsible

    class Expanded(Toggled):
        """Event sent when the `Collapsible` widget is expanded.

        Can be handled using `on_collapsible_expanded` in a subclass of
        [`Collapsible`][textual.widgets.Collapsible] or in a parent widget in the DOM.
        """

    class Collapsed(Toggled):
        """Event sent when the `Collapsible` widget is collapsed.

        Can be handled using `on_collapsible_collapsed` in a subclass of
        [`Collapsible`][textual.widgets.Collapsible] or in a parent widget in the DOM.
        """

    Title: ClassVar[type[CollapsibleTitle]] = CollapsibleTitle

    class Contents(Container):
        """The disclosed body: full width, its content's height, indented under the title.

        Declared on this class, not by a `Contents` type selector, which matched every
        widget class named `Contents` in the app.
        """

        hull_width = Scalar.parse("100%")
        hull_height = AUTO
        hull_padding = Spacing(1, 0, 0, 3)

    def __init__(
        self,
        *children: Widget,
        title: ContentText = "Toggle",
        collapsed: bool = True,
        collapsed_symbol: str = "▶",
        expanded_symbol: str = "▼",
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
    ) -> None:
        """Initialize a Collapsible widget.

        Args:
            *children: Contents that will be collapsed/expanded.
            title: Title of the collapsed/expanded contents.
            collapsed: Default status of the contents.
            collapsed_symbol: Collapsed symbol before the title.
            expanded_symbol: Expanded symbol before the title.
            name: The name of the collapsible.
            id: The ID of the collapsible in the DOM.
            classes: The CSS classes of the collapsible.
            disabled: Whether the collapsible is disabled or not.
        """
        super().__init__(name=name, id=id, disabled=disabled)
        self._title = self.Title(
            label=title,
            collapsed_symbol=collapsed_symbol,
            expanded_symbol=expanded_symbol,
            collapsed=collapsed,
        )
        self.title = title
        self._contents_list: list[Widget] = list(children)
        self.collapsed = collapsed

    @on(CollapsibleTitle.Toggle)
    def _on_collapsible_title_toggle(self, event: CollapsibleTitle.Toggle) -> None:
        event.stop()
        self.collapsed = not self.collapsed

    def _watch_collapsed(self, collapsed: bool) -> None:
        """Update collapsed state when reactive is changed."""
        self._update_collapsed(collapsed)
        if self.collapsed:
            self.post_message(self.Collapsed(self))
        else:
            self.post_message(self.Expanded(self))
        if self.is_mounted:
            self.call_after_refresh(self.scroll_visible)

    def _sync_collapsed_contents(self, collapsed: bool) -> None:
        try:
            self.query_one(Collapsible.Contents).display = not collapsed
        except Exception:
            pass

    def _update_collapsed(self, collapsed: bool) -> None:
        """Update children to match collapsed state."""
        try:
            self._title.collapsed = collapsed
            self._sync_collapsed_contents(collapsed)
        except NoMatches:
            pass

    @on(events.Mount)
    def _on_mount(self, event: events.Mount) -> None:
        """Initialise collapsed state."""
        self._update_collapsed(self.collapsed)

    def compose(self) -> ComposeResult:
        yield self._title
        with self.Contents():
            yield from self._contents_list

    def compose_add_child(self, widget: Widget) -> None:
        """When using the context manager compose syntax, we want to attach nodes to the contents.

        Args:
            widget: A Widget to add.
        """
        self._contents_list.append(widget)

    def _watch_title(self, title: ContentText) -> None:
        self._title.label = title
