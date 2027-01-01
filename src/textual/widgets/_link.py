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


from textual._on import on
from textual.binding import MethodBinding
from textual.events import Click
from textual.reactive import reactive
from textual.widgets import Static


class Link(Static, can_focus=True):
    """A simple, clickable link that opens a URL."""

    hull_width = AUTO
    hull_height = AUTO
    hull_min_height = Scalar.from_number(1)
    material = Material(ink=ForegroundColour, emphasis=UNDERLINE_STYLE)
    focus_material = Material(emphasis=BOLD_STYLE + REVERSE_STYLE)

    """
    | Key(s) | Description |
    | :- | :- |
    | enter | Open the link in the browser. |    
    """

    text: reactive[str] = reactive("", layout=True)
    url: reactive[str] = reactive("")

    def __init__(
        self,
        text: str,
        *,
        url: str | None = None,
        tooltip: str | None = None,
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
    ) -> None:
        """A link widget.

        Args:
            text: Text of the link.
            url: A URL to open, when clicked. If `None`, the `text` parameter will also be used as the url.
            tooltip: Optional tooltip.
            name: Name of widget.
            id: ID of Widget.
            classes: Space separated list of class names.
            disabled: Whether the static is disabled or not.
        """
        super().__init__(
            text, name=name, id=id, disabled=disabled, markup=False
        )
        self.set_reactive(Link.text, text)
        self.set_reactive(Link.url, text if url is None else url)
        self.tooltip = tooltip

    def watch_text(self, text: str) -> None:
        self.update(text)

    @on(Click)
    def open_on_click(self) -> None:
        self.action_open_link()

    @MethodBinding.declare("enter", description="Open link", show=True)
    def action_open_link(self) -> None:
        if self.url:
            self.app.open_url(self.url)
