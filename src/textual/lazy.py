"""Deferred frame-staggered entity mounting helpers."""
from __future__ import annotations


from textual.engine.hull import StartsHidden
from textual.widget import Widget


class Lazy(Widget):
    starts_displayed = False
    """Mounts its target surface after the initial frame presentation."""

    def __init__(self, widget: Widget) -> None:
        self._replace_widget = widget
        super().__init__()

    def compose_add_child(self, widget: Widget) -> None:
        self._replace_widget.compose_add_child(widget)

    async def mount_composed_widgets(self, widgets: list[Widget]) -> None:
        parent = self.parent
        if not isinstance(parent, Widget):
            return

        async def mount_target() -> None:
            await parent.mount(self._replace_widget, after=self)
            await self.remove()

        self.call_after_refresh(mount_target)


class Reveal(Widget):
    starts_displayed = False
    """Mounts child surfaces incrementally across consecutive ticks."""

    def __init__(self, widget: Widget) -> None:
        self._replace_widget = widget
        self._widgets: list[Widget] = []
        super().__init__()

    @classmethod
    def reveal(cls, parent: Widget, widgets: list[Widget]) -> None:
        async def step_mount() -> None:
            if not widgets or not parent.is_attached:
                return
            await parent.mount(widgets.pop(0))
            if widgets:
                parent.set_timer(0.016, step_mount)

        parent.call_next(step_mount)

    def compose_add_child(self, widget: Widget) -> None:
        self._widgets.append(widget)

    async def mount_composed_widgets(self, widgets: list[Widget]) -> None:
        parent = self.parent
        if not isinstance(parent, Widget):
            return
        await parent.mount(self._replace_widget, after=self)
        await self.remove()
        self.reveal(self._replace_widget, self._widgets.copy())
        self._widgets.clear()
