from __future__ import annotations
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


from collections import defaultdict
from itertools import groupby
from operator import itemgetter
from typing import TYPE_CHECKING

from rich import box
from rich.table import Table
from rich.text import Text

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import Static
from textual.events import Mount
from textual._on import on
from textual.events import Unmount

if TYPE_CHECKING:
    from textual.screen import Screen


class BindingsTable(Static):
    """A widget to display bindings."""

    hull_width = AUTO
    hull_height = AUTO
    part_materials = {'bindings-table--description': EMPTY_MATERIAL, 'bindings-table--divider': EMPTY_MATERIAL, 'bindings-table--header': EMPTY_MATERIAL, 'bindings-table--key': EMPTY_MATERIAL}


    def render_bindings_table(self) -> Table:
        """Render a table with all the key bindings.

        Returns:
            A Rich Table.
        """

        bindings = self.screen.active_bindings.values()

        key_style = self.get_component_rich_style("bindings-table--key")
        divider_transparent = (
            self.get_component_styles("bindings-table--divider").color.a == 0
        )
        table = Table(
            padding=(0, 0),
            show_header=False,
            box=box.SIMPLE if divider_transparent else box.HORIZONTALS,
            border_style=self.get_component_rich_style("bindings-table--divider"),
        )
        table.add_column("", justify="right")

        header_style = self.get_component_rich_style("bindings-table--header")
        previous_namespace: object = None
        for namespace, _bindings in groupby(bindings, key=itemgetter(0)):
            table_bindings = list(_bindings)
            if not table_bindings:
                continue

            if namespace.BINDING_GROUP_TITLE:
                title = Text(namespace.BINDING_GROUP_TITLE, end="")
                title.stylize(header_style)
                table.add_row("", title)

            action_to_bindings: defaultdict[str, list[tuple[Binding, bool, str]]]
            action_to_bindings = defaultdict(list)
            for _, binding, enabled, tooltip in table_bindings:
                if not binding.system:
                    action_to_bindings[binding.action].append(
                        (binding, enabled, tooltip)
                    )

            description_style = self.get_component_rich_style(
                "bindings-table--description"
            )

            def render_description(binding: Binding) -> Text:
                """Render description text from a binding."""
                text = Text.from_markup(
                    binding.description, end="", style=description_style
                )
                if binding.tooltip:
                    if binding.description:
                        text.append(" ")
                    text.append(binding.tooltip, "dim")
                return text

            get_key_display = self.app.get_key_display
            for multi_bindings in action_to_bindings.values():
                binding, enabled, tooltip = multi_bindings[0]
                keys_display = " ".join(
                    dict.fromkeys(  # Remove duplicates while preserving order
                        get_key_display(binding) for binding, _, _ in multi_bindings
                    )
                )
                table.add_row(
                    Text(keys_display, style=key_style),
                    render_description(binding),
                )
            if namespace != previous_namespace:
                table.add_section()

            previous_namespace = namespace

        return table

    def render(self) -> Table:
        return self.render_bindings_table()


class KeyPanel(VerticalScroll, can_focus=False):
    """
    Shows bindings for currently focused widget.
    """

    hull_width = Scalar.parse('33%', Unit.WIDTH)
    hull_height = Scalar.parse('1fr', Unit.HEIGHT)
    hull_min_width = Scalar.from_number(30)
    hull_max_width = Scalar.from_number(60)
    hull_padding = Spacing(0, 1, 0, 1)
    hull_align_horizontal = 'center'
    hull_align_vertical = 'top'
    material = Material(border=BorderSpec(edge='', colour=TRANSPARENT, right_edge='', right_colour=TRANSPARENT, bottom_edge='', bottom_colour=TRANSPARENT, left_edge='vkey', left_colour=ForegroundColour))
    part_materials = {'bindings-table--description': Material(ink=ForegroundColour), 'bindings-table--divider': Material(ink=TRANSPARENT), 'bindings-table--header': Material(ink=ForegroundColour, emphasis=UNDERLINE_STYLE), 'bindings-table--key': Material(ink=ForegroundColour, emphasis=BOLD_STYLE)}


    def compose(self) -> ComposeResult:
        yield BindingsTable(shrink=True, expand=False)

    @on(Mount)
    async def on_mount(self) -> None:
        mount_screen = self.screen

        async def bindings_changed(screen: Screen) -> None:
            """Update bindings."""
            if not screen.app.app_focus:
                return
            if self.is_attached and screen is mount_screen:
                await self.recompose()

        def _bindings_changed(screen: Screen) -> None:
            self.call_after_refresh(bindings_changed, screen)

        self.refresh_paint()
        self.screen.bindings_updated_signal.subscribe(self, _bindings_changed)

    @on(Unmount)
    def on_unmount(self) -> None:
        self.screen.bindings_updated_signal.unsubscribe(self)
