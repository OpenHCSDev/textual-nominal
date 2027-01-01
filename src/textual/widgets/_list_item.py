from __future__ import annotations
from ui_theme.scheme import BlockCursorBackgroundColour, BlockCursorForegroundColour
from textual.engine.material import InteractionFlag, Material
"""Provides a list item widget for use with `ListView`."""


from textual import events, on
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual._on import on


class ListItem(Widget, can_focus=False):
    """A widget that is an item within a `ListView`.

    A `ListItem` is designed for use within a
    [ListView][textual.widgets._list_view.ListView], please see `ListView`'s
    documentation for more details on use.
    """

    highlighted = reactive(False)
    selected_material = Material(surface=BlockCursorBackgroundColour, ink=BlockCursorForegroundColour)

    def interaction_flags(self) -> InteractionFlag:
        flags = super().interaction_flags()
        if self.highlighted:
            flags |= InteractionFlag.SELECTED
        return flags
    """Is this item highlighted?"""

    class _ChildClicked(Message):
        """For informing with the parent ListView that we were clicked"""

        def __init__(self, item: ListItem) -> None:
            self.item = item
            super().__init__()

    @on(events.Click)
    def _on_click(self, _: events.Click) -> None:
        self.post_message(self._ChildClicked(self))

    def watch_highlighted(self, value: bool) -> None:
        self.refresh_paint()

    @on(events.Enter)
    @on(events.Leave)
    def on_enter_or_leave(self, event: events.Enter | events.Leave) -> None:
        event.stop()
        self.refresh_paint()
