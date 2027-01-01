"""C3 multiple-inheritance surface materials and shader stages over ui_theme.

Models surface rendering after arena game engine material stages (Quake 3
.shader stages / Source 2 surface materials) rather than browser CSS cascades.
Each entity class composes rest and interaction-state materials along its C3
MRO via metaclass_registry.OwnDeclarations, resolving directly against the
active ui_theme.scheme.ColourScheme in O(1).
"""
from __future__ import annotations


from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from enum import Enum, IntFlag
from functools import cache
from typing import ClassVar, Self, overload

from metaclass_registry.descendants import Descendants
from metaclass_registry.own_declarations import OwnDeclarations
from rich.style import NULL_STYLE, Style as RichStyle
from ui_theme.catalog import DARK_PALETTE, LIGHT_PALETTE, SCHEMES
from ui_theme.colour import AnsiColour, Rgb, TerminalDefault, TerminalOwnedPalette
from ui_theme.scheme import (
    AccentColour,
    AlternateRowToneColour,
    AnsiBackgroundColour,
    AnsiForegroundColour,
    BackgroundColour,
    BlockCursorBackgroundColour,
    BlockCursorForegroundColour,
    BlockHoverBackgroundColour,
    BlurredBorderColour,
    BoostColour,
    BorderColour,
    ButtonForegroundColour,
    ColourScheme,
    ElementColour,
    ErrorColour,
    FloatToneColour,
    FooterBackgroundColour,
    FooterDescriptionForegroundColour,
    FooterKeyForegroundColour,
    FooterToneColour,
    ForegroundColour,
    ForegroundMutedColour,
    InputCursorBackgroundColour,
    InputCursorForegroundColour,
    InputSelectionBackgroundColour,
    InputSelectionForegroundColour,
    LayerColour,
    MutedColour,
    PanelColour,
    PrimaryColour,
    RuleColour,
    ScreenSelectionBackgroundColour,
    ScreenSelectionForegroundColour,
    ScrollbarActiveColour,
    ScrollbarBackgroundActiveColour,
    ScrollbarBackgroundColour,
    ScrollbarBackgroundHoverColour,
    ScrollbarColour,
    ScrollbarCornerColour,
    ScrollbarHoverColour,
    SecondaryColour,
    SidebarToneColour,
    SuccessColour,
    SurfaceColour,
    SurfaceHoverColour,
    TextStyle,
    ThemeColour,
    ThemeTextStyle,
    WarningColour,
)

from textual._paint_state import PaintLayer
from textual._styles_cache import FramePaint
from textual.color import TRANSPARENT, Color
from textual.engine.hull import SpatialHull
from textual.engine.scalars import AlignHorizontal, Edges, EdgeType, EMPTY_EDGES
from textual.geometry import NULL_SPACING, Spacing

ColourRef = type[ThemeColour] | Color | None
EmphasisRef = RichStyle | type[ThemeTextStyle] | None

BOLD_STYLE = RichStyle(bold=True)
DIM_STYLE = RichStyle(dim=True)
ITALIC_STYLE = RichStyle(italic=True)
UNDERLINE_STYLE = RichStyle(underline=True)
REVERSE_STYLE = RichStyle(reverse=True)
STRIKE_STYLE = RichStyle(strike=True)
BOLD_DIM_STYLE = RichStyle(bold=True, dim=True)

SCHEME_BY_NAME: dict[str, ColourScheme] = {scheme.name: scheme for scheme in SCHEMES}
DEFAULT_SCHEME: ColourScheme = SCHEME_BY_NAME["textual-dark"]


def bindable_scheme(scheme: ColourScheme) -> ColourScheme:
    """Guarantee a concrete TerminalPalette fallback when resolving ANSI schemes offline."""
    if isinstance(scheme.terminal, TerminalOwnedPalette):
        fallback = DARK_PALETTE if scheme.dark else LIGHT_PALETTE
        return replace(scheme, terminal=fallback)
    return scheme


def rgb_to_color(rgb: Rgb) -> Color:
    return Color(rgb.red, rgb.green, rgb.blue, rgb.alpha)


_UNSTATED_LAYER_FALLBACKS: dict[type[LayerColour], type[ThemeColour]] = {
    SurfaceColour: SidebarToneColour,
    PanelColour: FloatToneColour,
    BoostColour: SurfaceHoverColour,
}

_UNSTATED_ELEMENT_FALLBACKS: dict[type[ElementColour], type[ThemeColour]] = {
    BorderColour: PrimaryColour,
    BlurredBorderColour: RuleColour,
    ForegroundMutedColour: MutedColour,
    ButtonForegroundColour: ForegroundColour,
    FooterBackgroundColour: FooterToneColour,
    FooterKeyForegroundColour: AccentColour,
    FooterDescriptionForegroundColour: ForegroundColour,
    BlockHoverBackgroundColour: SurfaceHoverColour,
    InputCursorBackgroundColour: ForegroundColour,
    InputCursorForegroundColour: BackgroundColour,
    InputSelectionBackgroundColour: PrimaryColour,
    InputSelectionForegroundColour: ForegroundColour,
    ScreenSelectionBackgroundColour: PrimaryColour,
    ScreenSelectionForegroundColour: ForegroundColour,
    AnsiBackgroundColour: BackgroundColour,
    AnsiForegroundColour: ForegroundColour,
    ScrollbarColour: PrimaryColour,
    ScrollbarHoverColour: AccentColour,
    ScrollbarActiveColour: AccentColour,
    ScrollbarBackgroundColour: SidebarToneColour,
    ScrollbarBackgroundHoverColour: SidebarToneColour,
    ScrollbarBackgroundActiveColour: SidebarToneColour,
    ScrollbarCornerColour: SidebarToneColour,
}


def resolve_emphasis_ref(ref: EmphasisRef, scheme: ColourScheme) -> RichStyle:
    if ref is None:
        return NULL_STYLE
    if isinstance(ref, RichStyle):
        return ref
    val = scheme.resolved_elements.get(ref, TextStyle.NONE)
    return REVERSE_STYLE if val is TextStyle.REVERSE else NULL_STYLE


def resolve_colour_ref(ref: ColourRef, scheme: ColourScheme) -> Color | None:
    if ref is None:
        return None
    if isinstance(ref, Color):
        return ref
    if scheme.from_terminal:
        direct = scheme.resolved_colours.get(ref) or scheme.resolved_elements.get(ref)
        if isinstance(direct, TerminalDefault):
            return Color(0, 0, 0, ansi=-1)
        if isinstance(direct, AnsiColour):
            return Color(0, 0, 0, ansi=direct.index)
        if isinstance(direct, Rgb):
            return rgb_to_color(direct)
        if issubclass(ref, ElementColour):
            fallback = _UNSTATED_ELEMENT_FALLBACKS.get(ref, ForegroundColour)
            return resolve_colour_ref(fallback, scheme)
        if issubclass(ref, LayerColour):
            return resolve_colour_ref(_UNSTATED_LAYER_FALLBACKS.get(ref, SidebarToneColour), scheme)
        return Color(0, 0, 0, ansi=-1)
    prepared = bindable_scheme(scheme)
    if issubclass(ref, ElementColour):
        if ref in prepared.elements:
            return rgb_to_color(ref.rgb(prepared))
        if ref is BlockCursorBackgroundColour:
            return resolve_colour_ref(PrimaryColour, prepared)
        if ref is BlockCursorForegroundColour:
            bg_rgb = PrimaryColour.rgb(prepared) if BlockCursorBackgroundColour not in prepared.elements else BlockCursorBackgroundColour.rgb(prepared)
            return rgb_to_color(bg_rgb.contrast_text(0xDD / 255))
        fallback = _UNSTATED_ELEMENT_FALLBACKS.get(ref, ForegroundColour)
        return resolve_colour_ref(fallback, prepared)
    if issubclass(ref, LayerColour) and ref not in prepared.colours:
        return resolve_colour_ref(_UNSTATED_LAYER_FALLBACKS.get(ref, SidebarToneColour), prepared)
    return rgb_to_color(prepared.rgb(ref))


def resolve_colour_or(ref: ColourRef, scheme: ColourScheme, fallback: Color) -> Color:
    resolved = resolve_colour_ref(ref, scheme)
    return fallback if resolved is None else resolved


class InteractionFlag(IntFlag):
    """Bitmask of active entity interaction states selecting shader stages."""

    REST = 0
    HOVERED = 1
    FOCUSED = 2
    FOCUS_WITHIN = 4
    ACTIVE = 8
    DISABLED = 16
    SELECTED = 32


@dataclass(frozen=True, slots=True)
class BorderSpec:
    """Declarative four-edge or per-side border material."""

    edge: EdgeType = ""
    colour: ColourRef = BorderColour
    right_edge: EdgeType | None = None
    right_colour: ColourRef = None
    bottom_edge: EdgeType | None = None
    bottom_colour: ColourRef = None
    left_edge: EdgeType | None = None
    left_colour: ColourRef = None
    alpha: float = 1.0

    @classmethod
    def uniform(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(edge=edge, colour=colour, alpha=alpha)

    @classmethod
    def horizontal(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge=edge,
            colour=colour,
            right_edge="",
            right_colour=TRANSPARENT,
            bottom_edge=edge,
            bottom_colour=colour,
            left_edge="",
            left_colour=TRANSPARENT,
            alpha=alpha,
        )

    @classmethod
    def vertical(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge="",
            colour=TRANSPARENT,
            right_edge=edge,
            right_colour=colour,
            bottom_edge="",
            bottom_colour=TRANSPARENT,
            left_edge=edge,
            left_colour=colour,
            alpha=alpha,
        )

    @classmethod
    def top(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge=edge,
            colour=colour,
            right_edge="",
            right_colour=TRANSPARENT,
            bottom_edge="",
            bottom_colour=TRANSPARENT,
            left_edge="",
            left_colour=TRANSPARENT,
            alpha=alpha,
        )

    @classmethod
    def bottom(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge="",
            colour=TRANSPARENT,
            right_edge="",
            right_colour=TRANSPARENT,
            bottom_edge=edge,
            bottom_colour=colour,
            left_edge="",
            left_colour=TRANSPARENT,
            alpha=alpha,
        )

    @classmethod
    def left(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge="",
            colour=TRANSPARENT,
            right_edge="",
            right_colour=TRANSPARENT,
            bottom_edge="",
            bottom_colour=TRANSPARENT,
            left_edge=edge,
            left_colour=colour,
            alpha=alpha,
        )

    @classmethod
    def right(cls, edge: EdgeType, colour: ColourRef = BorderColour, *, alpha: float = 1.0) -> BorderSpec:
        return cls(
            edge="",
            colour=TRANSPARENT,
            right_edge=edge,
            right_colour=colour,
            bottom_edge="",
            bottom_colour=TRANSPARENT,
            left_edge="",
            left_colour=TRANSPARENT,
            alpha=alpha,
        )

    def resolve(self, scheme: ColourScheme) -> Edges:
        def _fade(col: Color) -> Color:
            return col if self.alpha == 1.0 else col.multiply_alpha(self.alpha)

        top_c = _fade(resolve_colour_or(self.colour, scheme, TRANSPARENT))
        r_edge = self.edge if self.right_edge is None else self.right_edge
        r_c = top_c if self.right_colour is None and self.right_edge is None else _fade(resolve_colour_or(self.right_colour or self.colour, scheme, TRANSPARENT))
        b_edge = self.edge if self.bottom_edge is None else self.bottom_edge
        b_c = top_c if self.bottom_colour is None and self.bottom_edge is None else _fade(resolve_colour_or(self.bottom_colour or self.colour, scheme, TRANSPARENT))
        l_edge = self.edge if self.left_edge is None else self.left_edge
        l_c = top_c if self.left_colour is None and self.left_edge is None else _fade(resolve_colour_or(self.left_colour or self.colour, scheme, TRANSPARENT))
        return Edges(
            (self.edge, top_c if self.edge else TRANSPARENT),
            (r_edge, r_c if r_edge else TRANSPARENT),
            (b_edge, b_c if b_edge else TRANSPARENT),
            (l_edge, l_c if l_edge else TRANSPARENT),
        )


NO_BORDER = BorderSpec.uniform("", TRANSPARENT)


@dataclass(frozen=True, slots=True)
class Material:
    """Immutable surface shader stage declaration."""

    surface: ColourRef = None
    surface_alpha: float = 1.0
    ink: ColourRef = None
    tint: Color | None = None
    emphasis: EmphasisRef = None
    ink_alpha: float | None = None
    layer_alpha: float | None = None
    auto_contrast: bool | None = None
    padding: Spacing | None = None
    border: BorderSpec | None = None
    outline: BorderSpec | None = None
    hatch: tuple[str, ColourRef] | None = None
    border_title_align: AlignHorizontal | None = None
    border_subtitle_align: AlignHorizontal | None = None
    border_title_ink: ColourRef = None
    border_title_surface: ColourRef = None
    border_title_emphasis: EmphasisRef = None
    border_subtitle_ink: ColourRef = None
    border_subtitle_surface: ColourRef = None
    border_subtitle_emphasis: EmphasisRef = None

    def overlay(self, upper: Material | None) -> Material:
        """Compose `upper` over `self` in C3 base-to-derived MRO order."""
        if upper is None or upper == EMPTY_MATERIAL:
            return self
        if self == EMPTY_MATERIAL:
            return upper
        merged_emphasis: EmphasisRef
        if self.emphasis is None:
            merged_emphasis = upper.emphasis
        elif upper.emphasis is None:
            merged_emphasis = self.emphasis
        elif isinstance(self.emphasis, RichStyle) and isinstance(upper.emphasis, RichStyle):
            merged_emphasis = self.emphasis + upper.emphasis
        else:
            merged_emphasis = upper.emphasis
        has_new_surface = upper.surface is not None
        return Material(
            surface=upper.surface if has_new_surface else self.surface,
            surface_alpha=upper.surface_alpha if has_new_surface else self.surface_alpha,
            ink=upper.ink if upper.ink is not None else self.ink,
            tint=upper.tint if upper.tint is not None else self.tint,
            emphasis=merged_emphasis,
            ink_alpha=upper.ink_alpha if upper.ink_alpha is not None else self.ink_alpha,
            layer_alpha=upper.layer_alpha if upper.layer_alpha is not None else self.layer_alpha,
            auto_contrast=upper.auto_contrast if upper.auto_contrast is not None else self.auto_contrast,
            padding=upper.padding if upper.padding is not None else self.padding,
            border=upper.border if upper.border is not None else self.border,
            outline=upper.outline if upper.outline is not None else self.outline,
            hatch=upper.hatch if upper.hatch is not None else self.hatch,
            border_title_align=upper.border_title_align if upper.border_title_align is not None else self.border_title_align,
            border_subtitle_align=upper.border_subtitle_align if upper.border_subtitle_align is not None else self.border_subtitle_align,
            border_title_ink=upper.border_title_ink if upper.border_title_ink is not None else self.border_title_ink,
            border_title_surface=upper.border_title_surface if upper.border_title_surface is not None else self.border_title_surface,
            border_title_emphasis=upper.border_title_emphasis if upper.border_title_emphasis is not None else self.border_title_emphasis,
            border_subtitle_ink=upper.border_subtitle_ink if upper.border_subtitle_ink is not None else self.border_subtitle_ink,
            border_subtitle_surface=upper.border_subtitle_surface if upper.border_subtitle_surface is not None else self.border_subtitle_surface,
            border_subtitle_emphasis=upper.border_subtitle_emphasis if upper.border_subtitle_emphasis is not None else self.border_subtitle_emphasis,
        )


EMPTY_MATERIAL = Material()


@dataclass(frozen=True, slots=True, kw_only=True)
class BoundMaterial(PaintLayer, FramePaint):
    """Concrete scheme-bound paint and frame contract consumed by the rasterizer."""

    _foreground: Color | None
    _background: Color | None
    background_tint: Color
    text_style: RichStyle
    text_opacity: float
    layer_opacity: float
    auto_color: bool
    _border: Edges
    outline: Edges
    hatch: tuple[str, Color] | None
    tint: Color
    border_title_align: AlignHorizontal
    border_subtitle_align: AlignHorizontal
    paint_gutter: Spacing
    padding: Spacing
    border_title_color: Color
    border_title_background: Color
    border_title_style: RichStyle
    auto_border_title_color: bool
    border_subtitle_color: Color
    border_subtitle_background: Color
    border_subtitle_style: RichStyle
    auto_border_subtitle_color: bool
    link_color: Color
    link_background: Color
    link_style: RichStyle
    auto_link_color: bool
    link_color_hover: Color
    link_background_hover: Color
    link_style_hover: RichStyle
    auto_link_color_hover: bool
    scrollbar_color: Color
    scrollbar_color_hover: Color
    scrollbar_color_active: Color
    scrollbar_background: Color
    scrollbar_background_hover: Color
    scrollbar_background_active: Color
    scrollbar_corner_color: Color

    @property
    def paint_foreground(self) -> Color | None:
        return self._foreground

    @property
    def paint_background(self) -> Color | None:
        return self._background

    @property
    def border(self) -> Edges:
        return self._border

    @property
    def color(self) -> Color:
        return Color(224, 224, 224) if self._foreground is None else self._foreground

    @property
    def background(self) -> Color:
        return TRANSPARENT if self._background is None else self._background

    @property
    def partial_rich_style(self) -> RichStyle:
        fg = None if self._foreground is None else self._foreground.multiply_alpha(self.text_opacity).rich_color
        bg = None if self._background is None or not self._background.a else self._background.rich_color
        return self.text_style + RichStyle.from_color(fg, bg)

    @property
    def rich_style(self) -> RichStyle:
        return self.partial_rich_style

    def with_gutter(self, gutter: Spacing) -> BoundMaterial:
        if gutter == self.paint_gutter:
            return self
        return replace(self, paint_gutter=gutter)


_BOUND_MATERIAL_CACHE: dict[tuple[Material, str], tuple[ColourScheme, BoundMaterial]] = {}


def _bind_material_uncached(material: Material, scheme: ColourScheme) -> BoundMaterial:
    bg = resolve_colour_ref(material.surface, scheme)
    if bg is not None and material.surface_alpha != 1.0:
        bg = bg.multiply_alpha(material.surface_alpha)
    fg = resolve_colour_ref(material.ink, scheme)
    tint = TRANSPARENT if material.tint is None else material.tint
    emphasis = resolve_emphasis_ref(material.emphasis, scheme)
    ink_alpha = 1.0 if material.ink_alpha is None else material.ink_alpha
    layer_alpha = 1.0 if material.layer_alpha is None else material.layer_alpha
    auto_color = bool(material.auto_contrast)
    border = EMPTY_EDGES if material.border is None else material.border.resolve(scheme)
    outline = EMPTY_EDGES if material.outline is None else material.outline.resolve(scheme)
    resolved_hatch: tuple[str, Color] | None = None
    if material.hatch is not None:
        glyph, hatch_ref = material.hatch
        resolved_hatch = (glyph, resolve_colour_or(hatch_ref, scheme, TRANSPARENT))

    default_fg = resolve_colour_or(ForegroundColour, scheme, Color(224, 224, 224))
    accent = resolve_colour_or(AccentColour, scheme, default_fg)
    primary = resolve_colour_or(PrimaryColour, scheme, accent)

    title_fg = resolve_colour_ref(material.border_title_ink, scheme)
    title_bg = resolve_colour_or(material.border_title_surface, scheme, TRANSPARENT)
    sub_fg = resolve_colour_ref(material.border_subtitle_ink, scheme)
    sub_bg = resolve_colour_or(material.border_subtitle_surface, scheme, TRANSPARENT)

    return BoundMaterial(
        _foreground=fg,
        _background=bg,
        background_tint=tint,
        text_style=emphasis,
        text_opacity=ink_alpha,
        layer_opacity=layer_alpha,
        auto_color=auto_color,
        _border=border,
        outline=outline,
        hatch=resolved_hatch,
        tint=tint,
        border_title_align=material.border_title_align or "left",
        border_subtitle_align=material.border_subtitle_align or "right",
        paint_gutter=NULL_SPACING,
        padding=NULL_SPACING if material.padding is None else material.padding,
        border_title_color=default_fg if title_fg is None else title_fg,
        border_title_background=title_bg,
        border_title_style=resolve_emphasis_ref(material.border_title_emphasis, scheme),
        auto_border_title_color=title_fg is None,
        border_subtitle_color=default_fg if sub_fg is None else sub_fg,
        border_subtitle_background=sub_bg,
        border_subtitle_style=resolve_emphasis_ref(material.border_subtitle_emphasis, scheme),
        auto_border_subtitle_color=sub_fg is None,
        link_color=accent,
        link_background=TRANSPARENT,
        link_style=UNDERLINE_STYLE,
        auto_link_color=False,
        link_color_hover=default_fg,
        link_background_hover=primary,
        link_style_hover=BOLD_STYLE,
        auto_link_color_hover=True,
        scrollbar_color=resolve_colour_or(ScrollbarColour, scheme, primary),
        scrollbar_color_hover=resolve_colour_or(ScrollbarHoverColour, scheme, accent),
        scrollbar_color_active=resolve_colour_or(ScrollbarActiveColour, scheme, accent),
        scrollbar_background=resolve_colour_or(ScrollbarBackgroundColour, scheme, TRANSPARENT),
        scrollbar_background_hover=resolve_colour_or(ScrollbarBackgroundHoverColour, scheme, TRANSPARENT),
        scrollbar_background_active=resolve_colour_or(ScrollbarBackgroundActiveColour, scheme, TRANSPARENT),
        scrollbar_corner_color=resolve_colour_or(ScrollbarCornerColour, scheme, TRANSPARENT),
    )


def bind_material(material: Material, scheme: ColourScheme, gutter: Spacing = NULL_SPACING) -> BoundMaterial:
    key = (material, scheme.name)
    cached = _BOUND_MATERIAL_CACHE.get(key)
    if cached is not None and cached[0] is scheme:
        bound = cached[1]
    else:
        if len(_BOUND_MATERIAL_CACHE) >= 4096:
            _BOUND_MATERIAL_CACHE.clear()
        bound = _bind_material_uncached(material, scheme)
        _BOUND_MATERIAL_CACHE[key] = (scheme, bound)
    return bound.with_gutter(gutter)


from enum import nonmember


class SurfacePart(Descendants, Enum):
    """Nominal sub-surface shader slot declared by a line-rendering entity."""

    _part_prefix: ClassVar[str] = nonmember("")

    def __init_subclass__(cls, *, prefix: str = "", **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if prefix:
            cls._part_prefix = prefix
        SurfacePart.named.cache_clear()

    @property
    def part_name(self) -> str:
        prefix = type(self)._part_prefix
        stem = self.name.lower().replace("_", "-")
        return f"{prefix}--{stem}" if prefix else stem

    @staticmethod
    @cache
    def named(part_name: str) -> SurfacePart | None:
        for family in SurfacePart.descendants():
            for member in family:
                if member.part_name == part_name:
                    return member
        return None


@dataclass(slots=True)
class MaterialOverride:
    """Lazy per-instance shader override allocated only on dynamic runtime mutation."""

    rest: Material = EMPTY_MATERIAL
    on_change: Callable[[bool], None] | None = None

    def _apply(self, delta: Material, *, affects_hull: bool = False) -> None:
        self.rest = self.rest.overlay(delta)
        if self.on_change is not None:
            self.on_change(affects_hull)

    def _replace_rest(self, updated: Material, *, affects_hull: bool = False) -> None:
        self.rest = updated
        if self.on_change is not None:
            self.on_change(affects_hull)

    def set_surface(self, colour: ColourRef, alpha: float = 1.0) -> None:
        if colour is None:
            self._replace_rest(replace(self.rest, surface=None, surface_alpha=1.0))
        else:
            self._apply(Material(surface=colour, surface_alpha=alpha))

    def set_ink(self, colour: ColourRef, *, alpha: float | None = None) -> None:
        if colour is None and alpha is None:
            self._replace_rest(replace(self.rest, ink=None, ink_alpha=None))
        else:
            self._replace_rest(
                replace(
                    self.rest,
                    ink=colour if colour is not None else self.rest.ink,
                    ink_alpha=alpha if alpha is not None else self.rest.ink_alpha,
                )
            )

    def set_tint(self, tint: Color | None) -> None:
        self._replace_rest(replace(self.rest, tint=tint))

    def set_emphasis(self, style: RichStyle | str | None) -> None:
        parsed = RichStyle.parse(style) if isinstance(style, str) else style
        self._replace_rest(replace(self.rest, emphasis=parsed))

    def set_opacity(self, *, layer: float | None = None, ink: float | None = None) -> None:
        self._replace_rest(
            replace(
                self.rest,
                layer_alpha=layer if layer is not None else self.rest.layer_alpha,
                ink_alpha=ink if ink is not None else self.rest.ink_alpha,
            )
        )

    def set_border(self, border: BorderSpec | None) -> None:
        self._replace_rest(replace(self.rest, border=border), affects_hull=True)

    def set_border_title(
        self,
        *,
        align: AlignHorizontal | None = None,
        ink: ColourRef = None,
        surface: ColourRef = None,
        emphasis: RichStyle | str | None = None,
    ) -> None:
        parsed_emp = RichStyle.parse(emphasis) if isinstance(emphasis, str) else emphasis
        self._replace_rest(
            replace(
                self.rest,
                border_title_align=align if align is not None else self.rest.border_title_align,
                border_title_ink=ink if ink is not None else self.rest.border_title_ink,
                border_title_surface=surface if surface is not None else self.rest.border_title_surface,
                border_title_emphasis=parsed_emp if parsed_emp is not None else self.rest.border_title_emphasis,
            )
        )

    def clear(self) -> None:
        had_border = self.rest.border is not None
        self.rest = EMPTY_MATERIAL
        if self.on_change is not None:
            self.on_change(had_border)


@dataclass(frozen=True, slots=True)
class CompiledShaderDeck:
    """MRO-merged material table cached once per entity class."""

    rest: Material
    hover: Material | None
    focus: Material | None
    focus_within: Material | None
    active: Material | None
    disabled: Material | None
    selected: Material | None
    parts: Mapping[str, Material]

    def select(self, flags: InteractionFlag, override: Material | None = None) -> Material:
        mat = self.rest
        if override is not None and override != EMPTY_MATERIAL:
            mat = mat.overlay(override)
        if (flags & InteractionFlag.SELECTED) and self.selected is not None:
            mat = mat.overlay(self.selected)
        if (flags & InteractionFlag.FOCUS_WITHIN) and self.focus_within is not None:
            mat = mat.overlay(self.focus_within)
        if (flags & InteractionFlag.FOCUSED) and self.focus is not None:
            mat = mat.overlay(self.focus)
        if (flags & InteractionFlag.HOVERED) and self.hover is not None:
            mat = mat.overlay(self.hover)
        if (flags & InteractionFlag.ACTIVE) and self.active is not None:
            mat = mat.overlay(self.active)
        if (flags & InteractionFlag.DISABLED) and self.disabled is not None:
            mat = mat.overlay(self.disabled)
        return mat


class Materialized(SpatialHull):
    """C3 base composing surface materials and sub-surface part shaders down the MRO."""

    material: ClassVar[Material] = EMPTY_MATERIAL
    hover_material: ClassVar[Material | None] = None
    focus_material: ClassVar[Material | None] = None
    focus_within_material: ClassVar[Material | None] = None
    active_material: ClassVar[Material | None] = None
    disabled_material: ClassVar[Material | None] = None
    selected_material: ClassVar[Material | None] = None
    part_materials: ClassVar[Mapping[SurfacePart | str, Material]] = {}

    _material_override: MaterialOverride | None = None
    _look_overrides: dict[object, type[Materialized]] | None = None

    @classmethod
    @cache
    def compiled_shader_deck(cls) -> CompiledShaderDeck:
        mro_base_first = tuple(reversed(cls.__mro__))

        def _fold_stage(attr: str) -> Material | None:
            acc: Material | None = None
            for _, stage in cls.own_declarations(attr, mro_base_first):
                if stage is not None:
                    acc = stage if acc is None else acc.overlay(stage)
            return acc

        rest = _fold_stage("material") or EMPTY_MATERIAL
        parts: dict[str, Material] = {}
        for _, mapping in cls.own_declarations("part_materials", mro_base_first):
            for key, part_mat in mapping.items():
                key_name = key.part_name if isinstance(key, SurfacePart) else key
                prior = parts.get(key_name)
                parts[key_name] = part_mat if prior is None else prior.overlay(part_mat)

        return CompiledShaderDeck(
            rest=rest,
            hover=_fold_stage("hover_material"),
            focus=_fold_stage("focus_material"),
            focus_within=_fold_stage("focus_within_material"),
            active=_fold_stage("active_material"),
            disabled=_fold_stage("disabled_material"),
            selected=_fold_stage("selected_material"),
            parts=parts,
        )

    def interaction_flags(self) -> InteractionFlag:
        return InteractionFlag.REST

    def active_colour_scheme(self) -> ColourScheme:
        return DEFAULT_SCHEME

    def _on_shader_override_changed(self, _affects_hull: bool) -> None:
        pass

    @property
    def shader(self) -> MaterialOverride:
        if self._material_override is None:
            self._material_override = MaterialOverride(on_change=self._on_shader_override_changed)
        return self._material_override

    @classmethod
    @cache
    def declared_look_slots(cls) -> tuple[LookSlot, ...]:
        slots: list[LookSlot] = []
        seen: set[int] = set()
        for base in reversed(cls.__mro__):
            for val in base.__dict__.values():
                if isinstance(val, LookSlot) and id(val) not in seen:
                    seen.add(id(val))
                    slots.append(val)
        return tuple(slots)

    def active_look_classes(self) -> tuple[type[Materialized], ...]:
        slots = type(self).declared_look_slots()
        if not slots and not self._look_overrides:
            return ()
        overrides = self._look_overrides or {}
        active: list[type[Materialized]] = [overrides.get(slot, slot.default) for slot in slots]
        if overrides:
            slot_ids = {id(s) for s in slots}
            for key, look_cls in overrides.items():
                if id(key) not in slot_ids:
                    active.append(look_cls)
        return tuple(active)

    def effective_material(self) -> Material:
        deck = type(self).compiled_shader_deck()
        override = None if self._material_override is None else self._material_override.rest
        looks = self.active_look_classes()
        if looks:
            look_mat = EMPTY_MATERIAL
            for look_cls in looks:
                look_mat = look_mat.overlay(look_cls.compiled_shader_deck().rest)
            override = look_mat if override is None else look_mat.overlay(override)
        return deck.select(self.interaction_flags(), override)

    def part_material(self, part: SurfacePart | str) -> Material:
        key_name = part.part_name if isinstance(part, SurfacePart) else part
        deck = type(self).compiled_shader_deck()
        if key_name not in deck.parts:
            raise KeyError(f"No part shader {key_name!r} declared on {type(self).__name__}")
        return deck.parts[key_name]

    def resolve_part_material(self, part: SurfacePart | str) -> BoundMaterial:
        try:
            mat = self.part_material(part)
        except KeyError:
            mat = EMPTY_MATERIAL
        return bind_material(mat, self.active_colour_scheme())


class LookSlot:
    """Typed state-machine material look descriptor (replaces CSS class toggling)."""

    def __init__(self, default: type[Materialized]) -> None:
        self.default = default

    @overload
    def __get__(self, instance: None, owner: type) -> Self: ...

    @overload
    def __get__(self, instance: Materialized, owner: type) -> type[Materialized]: ...

    def __get__(self, instance: Materialized | None, owner: type) -> type[Materialized] | Self:
        if instance is None:
            return self
        chosen = None if instance._look_overrides is None else instance._look_overrides.get(self)
        return self.default if chosen is None else chosen

    def __set__(self, instance: Materialized, look: type[Materialized]) -> None:
        if instance._look_overrides is None:
            instance._look_overrides = {}
        current = instance._look_overrides.get(self, self.default)
        if current is not look:
            old_border = current.compiled_shader_deck().rest.border
            new_border = look.compiled_shader_deck().rest.border
            instance._look_overrides[self] = look
            instance._on_shader_override_changed(old_border != new_border)


# Composable C3 Surface Material Mixins

class BackgroundTone(Materialized):
    material = Material(surface=BackgroundColour, ink=ForegroundColour)


class SurfaceTone(Materialized):
    material = Material(surface=SurfaceColour, ink=ForegroundColour)


class PanelTone(Materialized):
    material = Material(surface=PanelColour, ink=ForegroundColour)


class BoostTone(Materialized):
    material = Material(surface=BoostColour, ink=ForegroundColour)


class PrimaryTone(Materialized):
    material = Material(surface=PrimaryColour, ink=ForegroundColour, auto_contrast=True)


class SecondaryTone(Materialized):
    material = Material(surface=SecondaryColour, ink=ForegroundColour, auto_contrast=True)


class AccentTone(Materialized):
    material = Material(surface=AccentColour, ink=ForegroundColour, auto_contrast=True)


class SuccessTone(Materialized):
    material = Material(surface=SuccessColour, ink=ForegroundColour, auto_contrast=True)


class WarningTone(Materialized):
    material = Material(surface=WarningColour, ink=ForegroundColour, auto_contrast=True)


class ErrorTone(Materialized):
    material = Material(surface=ErrorColour, ink=ForegroundColour, auto_contrast=True)


class MutedInk(Materialized):
    material = Material(ink=ForegroundMutedColour)


class BoldText(Materialized):
    material = Material(emphasis=BOLD_STYLE)


class ItalicText(Materialized):
    material = Material(emphasis=ITALIC_STYLE)


class DimWhenDisabled(Materialized):
    disabled_material = Material(ink_alpha=0.5, emphasis=DIM_STYLE)


class HoverBoost(Materialized):
    hover_material = Material(surface=BoostColour)


class TallBorder(Materialized):
    material = Material(border=BorderSpec.uniform("tall", BlurredBorderColour))
    focus_material = Material(border=BorderSpec.uniform("tall", BorderColour))


class RoundBorder(Materialized):
    material = Material(border=BorderSpec.uniform("round", BlurredBorderColour))
    focus_material = Material(border=BorderSpec.uniform("round", BorderColour))


class SolidBorder(Materialized):
    material = Material(border=BorderSpec.uniform("solid", BlurredBorderColour))
    focus_material = Material(border=BorderSpec.uniform("solid", BorderColour))


class HeavyBorder(Materialized):
    material = Material(border=BorderSpec.uniform("heavy", BorderColour))


class AlternatingRowTone(Materialized):
    """Row tone alternating cleanly by index without CSS :odd / :even pseudo-selectors."""

    row_tones: ClassVar[tuple[type[ThemeColour], type[ThemeColour]]] = (
        SidebarToneColour,
        AlternateRowToneColour,
    )

    def place_at_row(self, index: int) -> None:
        tone = self.row_tones[index & 1]
        self.shader.set_surface(tone)


class PrimaryInk(Materialized):
    material = Material(ink=PrimaryColour)


class SecondaryInk(Materialized):
    material = Material(ink=SecondaryColour)


class AccentInk(Materialized):
    material = Material(ink=AccentColour)


class WarningInk(Materialized):
    material = Material(ink=WarningColour)


class ErrorInk(Materialized):
    material = Material(ink=ErrorColour)


class SuccessInk(Materialized):
    material = Material(ink=SuccessColour)


class Borderless(Materialized):
    material = Material(border=NO_BORDER)


class TransparentSurface(Materialized):
    material = Material(surface=TRANSPARENT)


class ShadedBackdrop(Materialized):
    material = Material(surface=BackgroundColour, surface_alpha=0.4)


class UnderlineText(Materialized):
    material = Material(emphasis=UNDERLINE_STYLE)


class StrikeText(Materialized):
    material = Material(emphasis=STRIKE_STYLE)


class ReverseText(Materialized):
    material = Material(emphasis=REVERSE_STYLE)
