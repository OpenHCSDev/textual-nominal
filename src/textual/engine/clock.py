"""Deterministic simulation tick clock and pure time-indexed kinematics.

Replaces imperative string-attribute property tweening with a single monotonic
frame clock (modeled after Quake 3 CPMA pmove_fixed / Reflex Arena / Source 2
tick scheduling) unified with ui_theme.clock.AnimationClock.
"""
from __future__ import annotations


import math
from abc import abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from time import perf_counter_ns
from weakref import WeakSet

from metaclass_registry.declared_family import DeclaredFamily
from ui_theme.clock import AnimationClock

DISPLAY_HZ = 120
DISPLAY_INTERVAL_S = 1.0 / DISPLAY_HZ
DISPLAY_INTERVAL_NS = 8_333_333


@dataclass(frozen=True, slots=True)
class FrameTick:
    """One authoritative simulation instant shared by every active entity on a tick."""

    tick_id: int
    mono_ns: int
    dt_ns: int

    @property
    def dt_seconds(self) -> float:
        return self.dt_ns * 1e-9

    @property
    def mono_seconds(self) -> float:
        return self.mono_ns * 1e-9


class ResponseCurve(DeclaredFamily, affix="Curve"):
    """Nominal kinematic interpolation profile over normalized progress [0.0, 1.0]."""

    @abstractmethod
    def evaluate(self, progress: float) -> float:
        """Map clamped normalized time progress in [0.0, 1.0] to normalized displacement."""


class InstantCurve(ResponseCurve):
    """Snaps directly to target on the first tick."""

    def evaluate(self, progress: float) -> float:
        return 1.0 if progress >= 0.0 else 0.0


class LinearCurve(ResponseCurve):
    """Constant-velocity displacement."""

    def evaluate(self, progress: float) -> float:
        return progress


class SnapOutCubicCurve(ResponseCurve):
    """Fast arena-HUD impulse launch decelerating smoothly into target."""

    def evaluate(self, progress: float) -> float:
        inv = 1.0 - progress
        return 1.0 - inv * inv * inv


class SmoothStepCurve(ResponseCurve):
    """Zero-velocity boundary Hermite cubic interpolation."""

    def evaluate(self, progress: float) -> float:
        return progress * progress * (3.0 - 2.0 * progress)


class CriticallyDampedCurve(ResponseCurve):
    """Analytical critically damped spring response (omega = 8.0) clamped to [0.0, 1.0]."""

    omega: float = 8.0

    def evaluate(self, progress: float) -> float:
        if progress >= 1.0:
            return 1.0
        scaled = self.omega * progress
        raw = 1.0 - (1.0 + scaled) * math.exp(-scaled)
        norm = 1.0 - (1.0 + self.omega) * math.exp(-self.omega)
        return raw / norm if norm > 0.0 else 1.0


INSTANT_CURVE = InstantCurve()
LINEAR_CURVE = LinearCurve()
SNAP_OUT_CURVE = SnapOutCubicCurve()
SMOOTH_STEP_CURVE = SmoothStepCurve()
CRITICALLY_DAMPED_CURVE = CriticallyDampedCurve()


@dataclass(slots=True)
class KinematicTrack:
    """Pure time-indexed scalar trajectory sampled deterministically at FrameTick.mono_ns."""

    origin: float = 0.0
    target: float = 0.0
    start_ns: int = 0
    duration_ns: int = 0
    curve: ResponseCurve = field(default_factory=SnapOutCubicCurve)

    def snap(self, value: float, mono_ns: int = 0) -> None:
        self.origin = value
        self.target = value
        self.start_ns = mono_ns
        self.duration_ns = 0

    def retarget(
        self,
        target: float,
        mono_ns: int,
        duration_seconds: float,
        curve: ResponseCurve = SNAP_OUT_CURVE,
    ) -> None:
        current = self.sample(mono_ns)
        self.origin = current
        self.target = target
        self.start_ns = mono_ns
        self.duration_ns = max(0, round(duration_seconds * 1_000_000_000))
        self.curve = curve

    def is_active(self, mono_ns: int) -> bool:
        if self.duration_ns <= 0 or self.origin == self.target:
            return False
        return (mono_ns - self.start_ns) < self.duration_ns

    def sample(self, mono_ns: int) -> float:
        if self.duration_ns <= 0 or self.origin == self.target:
            return self.target
        elapsed = mono_ns - self.start_ns
        if elapsed <= 0:
            return self.origin
        if elapsed >= self.duration_ns:
            return self.target
        progress = elapsed / self.duration_ns
        factor = self.curve.evaluate(progress)
        return self.origin + (self.target - self.origin) * factor


class Simulated:
    """C3 capability mixin for entities that advance deterministic state on FrameTick."""

    def step_tick(self, tick: FrameTick) -> bool:
        """Advance kinematics to tick.mono_ns; return True while further ticks are required."""
        return False


class TickClock:
    """Single deterministic engine clock driving Simulated entities and ui_theme effects."""

    def __init__(
        self,
        schedule_wakeup: Callable[[float | None], None],
        clock_ns: Callable[[], int] = perf_counter_ns,
        *,
        hz: int = DISPLAY_HZ,
        animations_enabled: bool = True,
    ) -> None:
        self._schedule_wakeup = schedule_wakeup
        self._clock_ns = clock_ns
        self._frame_interval_s = 1.0 / max(1, hz)
        self._tick_id = 0
        self._last_ns = clock_ns()
        self._active_entities: WeakSet[Simulated] = WeakSet()
        self._theme_interval: float | None = None
        self._scheduled_interval: float | None = None
        self.effects_clock = AnimationClock(
            self._on_theme_schedule,
            now=lambda: self._last_ns * 1e-9,
            enabled=animations_enabled,
            frame_interval=self._frame_interval_s,
        )

    @property
    def now_ns(self) -> int:
        return self._clock_ns()

    @property
    def last_tick_ns(self) -> int:
        return self._last_ns

    @property
    def active_count(self) -> int:
        return len(self._active_entities) + len(self.effects_clock.running)

    def enroll(self, entity: Simulated) -> None:
        self._active_entities.add(entity)
        self._sync_schedule()

    def withdraw(self, entity: Simulated) -> None:
        self._active_entities.discard(entity)
        self._sync_schedule()

    def step(self) -> FrameTick:
        now = self._clock_ns()
        dt = max(0, now - self._last_ns)
        self._last_ns = now
        self._tick_id += 1
        tick = FrameTick(self._tick_id, now, dt)

        survivors: list[Simulated] = []
        for entity in tuple(self._active_entities):
            if entity.step_tick(tick):
                survivors.append(entity)
        self._active_entities = WeakSet(survivors)

        if self.effects_clock.running:
            self.effects_clock.tick()

        self._sync_schedule()
        return tick

    def _on_theme_schedule(self, interval: float | None) -> None:
        self._theme_interval = interval
        self._sync_schedule()

    def _sync_schedule(self) -> None:
        candidates: list[float] = []
        if self._active_entities:
            candidates.append(self._frame_interval_s)
        if self._theme_interval is not None:
            candidates.append(self._theme_interval)
        desired = min(candidates) if candidates else None
        if desired != self._scheduled_interval:
            self._scheduled_interval = desired
            self._schedule_wakeup(desired)
