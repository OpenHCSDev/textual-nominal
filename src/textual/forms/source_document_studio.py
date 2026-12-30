
"""Zero-CSS Arena Terminal Engine ``SourceDocument`` Studio app (``textual.forms``)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from formbridge.forms.declared_fields import FormPage
from formbridge.forms.source_document_studio import (
    EndpointStateHostController,
    SourceDocumentController,
    SourceDocumentStudioView,
)
from pycodify import SourceDocument

from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, HorizontalGroup, Vertical, VerticalScroll
from textual.engine import OneRow, Scalar, SidePadded, SuccessTone, ThreeRows
from textual.forms.declared_form import StudioActionButton, TextualDeclaredForm
from textual.widgets import Footer, Header, Static, TabbedContent, TabPane, TextArea
from textual.widgets.remote_host_switcher import TextualHostSwitcher


class StudioLeftPane(SidePadded, Vertical):
    """Left parameter & host-switcher column sized via C3 ``SpatialHull``."""

    hull_width = Scalar.parse("58")


class StudioRightPane(SidePadded, Vertical):
    """Right status & live round-trip Python ``SourceDocument`` editor column."""


class StudioActionBar(ThreeRows, HorizontalGroup):
    """Top action bar holding Host Switcher, Reset, and Apply Script buttons."""


class StudioStatusBanner(SuccessTone, OneRow, Static):
    """Single-row status and validation feedback banner."""


class TextualSourceDocumentStudioApp(SourceDocumentStudioView, App[None]):
    """Reusable Textual ``SourceDocument`` Studio over ``TextualDeclaredForm`` and ``TextualHostSwitcher``."""

    BINDINGS: ClassVar[list[BindingType]] = [
        ("ctrl+h", "toggle_hosts", "Hosts"),
        ("ctrl+r", "reset_studio", "Reset"),
        ("ctrl+s", "apply_script", "Apply Script"),
    ]

    def __init__(
        self,
        controller: SourceDocumentController,
        *,
        pages: Sequence[FormPage] = (),
        title: str = "SourceDocument Studio",
        service_namespace: str = "zmqruntime",
        profiles_dir: Path | None = None,
        host_controller: EndpointStateHostController | None = None,
        hosts_widget_id: str = "studio-hosts",
        source_widget_id: str = "studio-source",
        status_widget_id: str = "studio-status",
    ) -> None:
        super().__init__()
        self.title = title
        self.controller = controller
        self._pages = tuple(pages)
        self.host_controller = host_controller or EndpointStateHostController(
            controller.state,
            service_namespace=service_namespace,
            profiles_dir=profiles_dir,
        )
        self._hosts_widget_id = hosts_widget_id
        self._source_widget_id = source_widget_id
        self._status_widget_id = status_widget_id
        self.host_switcher = TextualHostSwitcher(
            self.host_controller,
            id=self._hosts_widget_id,
        )
        self.host_switcher.display = False
        self.status_banner = StudioStatusBanner(
            self.host_controller.last_status,
            id=self._status_widget_id,
        )
        self.source_editor = TextArea(
            "",
            language="python",
            id=self._source_widget_id,
        )
        self.page_forms: list[TextualDeclaredForm] = []

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="studio-body"):
            with StudioLeftPane(id="studio-left"):
                with StudioActionBar(id="studio-actions"):
                    yield StudioActionButton(
                        "Remote Host",
                        handler=self.action_toggle_hosts,
                        id="studio-btn-hosts",
                    )
                    yield StudioActionButton(
                        "Reset",
                        handler=self.action_reset_studio,
                        id="studio-btn-reset",
                        variant="warning",
                    )
                    yield StudioActionButton(
                        "Apply Script",
                        handler=self.action_apply_script,
                        id="studio-btn-apply",
                        variant="primary",
                    )
                yield self.host_switcher
                with TabbedContent(id="studio-tabs"):
                    self.page_forms = []
                    active_pages = self._pages or (FormPage("Parameters"),)
                    paged = bool(self._pages)
                    for idx, page in enumerate(active_pages):
                        form_widget = TextualDeclaredForm(
                            self.controller.state,
                            page=page if paged else None,
                            id=f"studio-form-page-{idx}",
                        )
                        self.page_forms.append(form_widget)
                        with (
                            TabPane(page.title or "Parameters", id=f"studio-tab-{idx}"),
                            VerticalScroll(),
                        ):
                            yield form_widget
            with StudioRightPane(id="studio-right"):
                yield self.status_banner
                yield self.source_editor
        yield Footer()

    @on(events.Mount)
    def _on_mount(self, _event: events.Mount) -> None:
        self.bind_studio_state()

    def action_toggle_hosts(self) -> None:
        next_shown = self.host_switcher.display is False
        self.host_switcher.display = next_shown
        if next_shown:
            self.host_switcher.relist()

    def action_reset_studio(self) -> None:
        self.reset_studio_defaults()

    def action_apply_script(self) -> None:
        self.apply_editor_script()

    def current_script_editor_text(self) -> str:
        return self.source_editor.text

    def set_script_editor_text(self, source: str) -> None:
        if self.source_editor.text != source:
            self.source_editor.load_text(source)

    def set_status_banner(self, message: str) -> None:
        self.status_banner.update(message)

    @on(events.Unmount)
    def _on_unmount(self, _event: events.Unmount) -> None:
        self.unbind_studio_state()
