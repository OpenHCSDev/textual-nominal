"""Provides a pretty-printing widget."""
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


from typing import Any

from rich.pretty import Pretty as PrettyRenderable

from textual.app import RenderResult
from textual.widget import Widget


class Pretty(Widget):
    """A pretty-printing widget.

    Used to pretty-print any object.
    """

    hull_height = AUTO

    def __init__(
        self,
        object: Any,
        *,
        name: str | None = None,
        id: str | None = None,
        
    ) -> None:
        """Initialise the `Pretty` widget.

        Args:
            object: The object to pretty-print.
            name: The name of the pretty widget.
            id: The ID of the pretty in the DOM.
            classes: The CSS classes of the pretty.
        """
        super().__init__(name=name, id=id)
        self.shrink = False
        self._pretty_renderable = PrettyRenderable(object)

    def render(self) -> RenderResult:
        return self._pretty_renderable

    def update(self, object: object) -> None:
        """Update the content of the pretty widget.

        Args:
            object: The object to pretty-print.
        """
        self._pretty_renderable = PrettyRenderable(object)
        self.clear_cached_dimensions()
        self.refresh(layout=True)
