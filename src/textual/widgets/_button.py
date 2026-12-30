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


from functools import partial
from typing import TYPE_CHECKING, ClassVar, cast

import rich.repr
from rich.cells import cell_len
from rich.console import ConsoleRenderable, RenderableType
from typing_extensions import Literal, Self

from textual import events

if TYPE_CHECKING:
    from textual.app import RenderResult

from rich.style import Style

from textual.binding import MethodBinding
from textual.content import Content, ContentText
from textual.geometry import Size
from textual.message import Message
from textual.reactive import reactive
from textual._activation import PrimaryActivation
from textual.widget import Widget
from textual._on import on

ButtonVariant = Literal["default", "primary", "success", "warning", "error"]
"""The names of the valid button variants.

These are the variants that can be used with a [`Button`][textual.widgets.Button].
"""

_VALID_BUTTON_VARIANTS = {"default", "primary", "success", "warning", "error"}


class InvalidButtonVariant(Exception):
    """Exception raised if an invalid button variant is used."""


class Button(PrimaryActivation, Widget, can_focus=True):
    """A simple clickable button.

    Clicking the button will send a [Button.Pressed][textual.widgets.Button.Pressed] message,
    unless the `action` parameter is provided.

    """

    ALLOW_SELECT = False

    hull_width = AUTO
    hull_height = AUTO
    hull_min_width = Scalar.from_number(16)
    hull_content_align_horizontal = 'center'
    hull_content_align_vertical = 'middle'
    hull_line_align = 'center'
    hull_pointer = 'pointer'
    hover_material = Material(surface=PanelColour, border=BorderSpec.uniform('tall', BorderColour))
    active_material = Material(tint=Color(0, 0, 0, 0.3))
    disabled_material = Material(auto_contrast=True)

    _VARIANT_MATERIALS: ClassVar[dict[str, Material]] = {
        "default": Material(
            surface=SurfaceColour,
            ink=ButtonForegroundColour,
            border=BorderSpec.uniform("tall", BorderColour),
        ),
        "primary": Material(
            surface=PrimaryColour,
            ink=ButtonForegroundColour,
            border=BorderSpec.uniform("tall", PrimaryColour),
        ),
        "success": Material(
            surface=SuccessColour,
            ink=ButtonForegroundColour,
            border=BorderSpec.uniform("tall", SuccessColour),
        ),
        "warning": Material(
            surface=WarningColour,
            ink=ButtonForegroundColour,
            border=BorderSpec.uniform("tall", WarningColour),
        ),
        "error": Material(
            surface=ErrorColour,
            ink=ButtonForegroundColour,
            border=BorderSpec.uniform("tall", ErrorColour),
        ),
    }


    label: reactive[ContentText] = reactive[ContentText](Content.empty())
    """The text label that appears within the button."""

    variant = reactive("default", init=False)
    """The variant name for the button."""

    compact = reactive(False)
    """Make the button compact (without borders)."""

    flat = reactive(False)
    """Enable alternative flat button style."""

    class Pressed(Message):
        """Event sent when a `Button` is pressed and there is no Button action.

        Can be handled using `on_button_pressed` in a subclass of
        [`Button`][textual.widgets.Button] or in a parent widget in the DOM.
        """

        def __init__(self, button: Button) -> None:
            self.button: Button = button
            """The button that was pressed."""
            super().__init__()

        @property
        def control(self) -> Button:
            """An alias for [Pressed.button][textual.widgets.Button.Pressed.button].

            This will be the same value as [Pressed.button][textual.widgets.Button.Pressed.button].
            """
            return self.button

    def __init__(
        self,
        label: ContentText | None = None,
        variant: ButtonVariant = "default",
        *,
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
        tooltip: RenderableType | None = None,
        action: str | None = None,
        compact: bool = False,
        flat: bool = False,
    ):
        """Create a Button widget.

        Args:
            label: The text that appears within the button.
            variant: The variant of the button.
            name: The name of the button.
            id: The ID of the button in the DOM.
            classes: The CSS classes of the button.
            disabled: Whether the button is disabled or not.
            tooltip: Optional tooltip.
            action: Optional action to run when clicked.
            compact: Enable compact button style.
            flat: Enable alternative flat look buttons.
        """
        self._is_pressed_active: bool = False
        super().__init__(name=name, id=id, disabled=disabled)

        if label is None:
            label = ""

        self.variant = variant
        self.flat = flat
        self.compact = compact
        self.set_reactive(Button.label, Content.from_text(label))

        self.action = action
        self.active_effect_duration = 0.2
        """Amount of time in seconds the button 'press' animation lasts."""

        if tooltip is not None:
            self.tooltip = tooltip

    def get_content_width(self, container: Size, viewport: Size) -> int:
        assert isinstance(self.label, Content)
        try:
            return max([cell_len(line) for line in self.label.plain.splitlines()]) + 2
        except ValueError:
            # Empty string label
            return 2

    def __rich_repr__(self) -> rich.repr.Result:
        yield from super().__rich_repr__()
        yield "variant", self.variant, "default"

    def validate_variant(self, variant: str) -> str:
        if variant not in _VALID_BUTTON_VARIANTS:
            raise InvalidButtonVariant(
                f"Valid button variants are {', '.join(repr(v) for v in sorted(_VALID_BUTTON_VARIANTS))}"
            )
        return variant

    def watch_variant(self, old_variant: str, variant: str) -> None:
        mat = self._VARIANT_MATERIALS.get(variant, self._VARIANT_MATERIALS["default"])
        self.shader.rest = mat
        self._on_shader_override_changed(False)

    def watch_flat(self, flat: bool) -> None:
        self.refresh_paint()

    def validate_label(self, label: ContentText) -> Content:
        """Parse markup for self.label"""
        return Content.from_text(label)

    def render(self) -> RenderResult:
        assert isinstance(self.label, Content)
        return self.label

    def post_render(
        self, renderable: RenderableType, base_style: Style, link_style: Style | None
    ) -> ConsoleRenderable:
        return cast(ConsoleRenderable, renderable)

    @property
    def primary_activation(self):
        return self.action_press

    @property
    def accepts_press(self) -> bool:
        """Whether a click or Enter presses the button now.

        A press is refused while the active effect of the previous one shows, so one
        gesture cannot press twice; a caller pressing again waits for this."""
        return not self._is_pressed_active

    @on(events.Click)
    async def _on_click(self, event: events.Click) -> None:
        event.stop()
        if self.accepts_press:
            self.press()

    def press(self) -> Self:
        """Animate the button and send the [Pressed][textual.widgets.Button.Pressed] message.

        Can be used to simulate the button being pressed by a user.

        Returns:
            The button instance.
        """
        if self.disabled or not self.display:
            return self
        # Manage the "active" effect:
        self._start_active_affect()
        # ...and let other components know that we've just been clicked:
        if self.action is None:
            self.post_message(Button.Pressed(self))
        else:
            self.call_later(
                self.app.run_action, self.action, default_namespace=self._parent
            )
        return self

    def interaction_flags(self) -> InteractionFlag:
        flags = super().interaction_flags()
        if self._is_pressed_active:
            flags |= InteractionFlag.ACTIVE
        return flags

    def _set_active_press(self, active: bool) -> None:
        self._is_pressed_active = active
        self._active_press = active
        self.refresh_paint()

    def _start_active_affect(self) -> None:
        """Start a small animation to show the button was clicked."""
        if self.active_effect_duration > 0:
            self._set_active_press(True)
            self.set_timer(
                self.active_effect_duration, partial(self._set_active_press, False)
            )

    @MethodBinding.declare("enter")
    def action_press(self) -> None:
        """Activate a press of the button."""
        if self.accepts_press:
            self.press()

    @classmethod
    def success(
        cls,
        label: ContentText | None = None,
        *,
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
        flat: bool = False,
    ) -> Button:
        """Utility constructor for creating a success Button variant.

        Args:
            label: The text that appears within the button.
            name: The name of the button.
            id: The ID of the button in the DOM.
            classes: The CSS classes of the button.
            disabled: Whether the button is disabled or not.
            flat: Enable alternative flat look buttons.

        Returns:
            A [`Button`][textual.widgets.Button] widget of the 'success'
                [variant][textual.widgets.button.ButtonVariant].
        """
        return Button(
            label=label,
            variant="success",
            name=name,
            id=id,
            
            disabled=disabled,
            flat=flat,
        )

    @classmethod
    def warning(
        cls,
        label: ContentText | None = None,
        *,
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
        flat: bool = False,
    ) -> Button:
        """Utility constructor for creating a warning Button variant.

        Args:
            label: The text that appears within the button.
            name: The name of the button.
            id: The ID of the button in the DOM.
            classes: The CSS classes of the button.
            disabled: Whether the button is disabled or not.
            flat: Enable alternative flat look buttons.

        Returns:
            A [`Button`][textual.widgets.Button] widget of the 'warning'
                [variant][textual.widgets.button.ButtonVariant].
        """
        return Button(
            label=label,
            variant="warning",
            name=name,
            id=id,
            
            disabled=disabled,
            flat=flat,
        )

    @classmethod
    def error(
        cls,
        label: ContentText | None = None,
        *,
        name: str | None = None,
        id: str | None = None,
        
        disabled: bool = False,
        flat: bool = False,
    ) -> Button:
        """Utility constructor for creating an error Button variant.

        Args:
            label: The text that appears within the button.
            name: The name of the button.
            id: The ID of the button in the DOM.
            classes: The CSS classes of the button.
            disabled: Whether the button is disabled or not.
            flat: Enable alternative flat look buttons.

        Returns:
            A [`Button`][textual.widgets.Button] widget of the 'error'
                [variant][textual.widgets.button.ButtonVariant].
        """
        return Button(
            label=label,
            variant="error",
            name=name,
            id=id,
            
            disabled=disabled,
            flat=flat,
        )
