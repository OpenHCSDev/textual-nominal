"""Terminal frame swapchain and writer-thread flush fence."""
from __future__ import annotations


import asyncio
from collections.abc import Callable
from functools import partial

from metaclass_registry.declared_family import DeclaredFamily


class FramePhase(DeclaredFamily, affix="Phase"):
    """Nominal swapchain state for a viewport scene's terminal presentation."""

    is_presented: bool = False

    def begin(self, swapchain: FrameSwapchain) -> None:
        swapchain.phase = PendingPhase()
        swapchain.presented_event.clear()

    def mark_dispatched(
        self,
        swapchain: FrameSwapchain,
        schedule_after_flush: Callable[[Callable[[], None]], None] | None,
    ) -> None:
        """Advance once rasterized ANSI spans enter the driver writer queue."""

    def suspend(self, swapchain: FrameSwapchain) -> None:
        swapchain.phase = SuspendedPhase(self)

    def resume(self, swapchain: FrameSwapchain, request_repaint: Callable[[], None]) -> None:
        pass

    def restore(self, swapchain: FrameSwapchain, request_repaint: Callable[[], None]) -> None:
        self.begin(swapchain)
        request_repaint()


class PendingPhase(FramePhase):
    """Scene dirty or mid-raster; awaiting compositor flush to terminal driver."""

    def mark_dispatched(
        self,
        swapchain: FrameSwapchain,
        schedule_after_flush: Callable[[Callable[[], None]], None] | None,
    ) -> None:
        flushing = FlushingPhase(self)
        swapchain.phase = flushing
        if schedule_after_flush is None:
            swapchain.mark_written(flushing)
        else:
            schedule_after_flush(partial(swapchain.mark_written, flushing))


class FlushingPhase(FramePhase):
    """ANSI payload queued on the writer thread; awaiting OS pty/stdout drain."""

    def __init__(self, origin: PendingPhase) -> None:
        self.origin = origin

    def mark_dispatched(
        self,
        swapchain: FrameSwapchain,
        schedule_after_flush: Callable[[Callable[[], None]], None] | None,
    ) -> None:
        flushing = FlushingPhase(self.origin)
        swapchain.phase = flushing
        if schedule_after_flush is None:
            swapchain.mark_written(flushing)
        else:
            schedule_after_flush(partial(swapchain.mark_written, flushing))


class PresentedPhase(FramePhase):
    """Bytes committed to the terminal emulator; frame fence signaled."""

    is_presented = True

    def restore(self, swapchain: FrameSwapchain, request_repaint: Callable[[], None]) -> None:
        swapchain.complete_presentation()


class SuspendedPhase(FramePhase):
    """Viewport parked behind a modal or alternate scene."""

    def __init__(self, prior: FramePhase) -> None:
        self.prior = prior

    def suspend(self, swapchain: FrameSwapchain) -> None:
        pass

    def resume(self, swapchain: FrameSwapchain, request_repaint: Callable[[], None]) -> None:
        self.prior.restore(swapchain, request_repaint)


class RetiredPhase(FramePhase):
    """Scene torn down; drops late flush callbacks cleanly."""

    def begin(self, swapchain: FrameSwapchain) -> None:
        pass

    def suspend(self, swapchain: FrameSwapchain) -> None:
        pass


class FrameSwapchain:
    """Per-scene swapchain coordinating compositor submission and writer-thread fences."""

    def __init__(self) -> None:
        self.phase: FramePhase = PendingPhase()
        self.presented_event = asyncio.Event()
        self.generation: int = 0
        self._post_present_callbacks: list[Callable[[], None]] = []

    @property
    def is_presented(self) -> bool:
        return self.phase.is_presented

    def begin_frame(self) -> None:
        self.generation += 1
        self.phase.begin(self)

    def notify_dispatched(
        self,
        schedule_after_flush: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self.phase.mark_dispatched(self, schedule_after_flush)

    def mark_written(self, expected: FlushingPhase) -> None:
        if self.phase is expected:
            self.complete_presentation()

    def complete_presentation(self) -> None:
        self.phase = PresentedPhase()
        self.presented_event.set()
        if self._post_present_callbacks:
            pending = tuple(self._post_present_callbacks)
            self._post_present_callbacks.clear()
            for callback in pending:
                callback()

    def defer_until_presented(self, callback: Callable[[], None]) -> None:
        if self.phase.is_presented:
            callback()
        else:
            self._post_present_callbacks.append(callback)

    def suspend(self) -> None:
        self.phase.suspend(self)

    def resume(self, request_repaint: Callable[[], None]) -> None:
        self.phase.resume(self, request_repaint)

    def retire(self) -> None:
        self.phase = RetiredPhase()
        self._post_present_callbacks.clear()
