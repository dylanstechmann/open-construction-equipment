# SPDX-License-Identifier: Apache-2.0
"""Non-certified supervisory gate; never an independent protective function."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import math

from .config import ControlConfig, LimitConfig
from .geometry import Circle, Point, circle_in_polygon, clamp, obstacle_clearance
from .models import Command, Telemetry


class SupervisorState(StrEnum):
    DISABLED = "disabled"
    ARMED = "armed"
    STOPPED = "stopped"
    FAULT = "fault"


class Reason(StrEnum):
    DISABLED = "DISABLED"
    ARMED = "ARMED"
    OK = "OK"
    ESTOP = "ESTOP"
    PROTECTIVE_FAULT = "PROTECTIVE_FAULT"
    HUMAN_PAUSE = "HUMAN_PAUSE"
    MANUAL_OVERRIDE = "MANUAL_OVERRIDE"
    STALE_HEARTBEAT = "STALE_HEARTBEAT"
    STALE_LOCALIZATION = "STALE_LOCALIZATION"
    INVALID_TELEMETRY = "INVALID_TELEMETRY"
    INVALID_COMMAND = "INVALID_COMMAND"
    INVALID_TIME = "INVALID_TIME"
    GEOFENCE_VIOLATION = "GEOFENCE_VIOLATION"
    OBSTACLE_CLEARANCE = "OBSTACLE_CLEARANCE"
    TILT_LIMIT = "TILT_LIMIT"
    ARM_REQUIRES_ZERO = "ARM_REQUIRES_ZERO"
    RESET_REQUIRES_ZERO = "RESET_REQUIRES_ZERO"
    RESET_CAUSE_ACTIVE = "RESET_CAUSE_ACTIVE"
    RESET_COMPLETE = "RESET_COMPLETE"
    COMMAND_SATURATED = "COMMAND_SATURATED"


@dataclass(frozen=True)
class SafetyDecision:
    state: SupervisorState
    command: Command
    reasons: tuple[str, ...]
    event: bool


class SafetySupervisor:
    """Latching reference gate with no authority over a real protective chain."""

    def __init__(self, limits: LimitConfig, control: ControlConfig, footprint_radius: float,
                 geofence: tuple[Point, ...], obstacles: tuple[Circle, ...] = (), clearance_margin: float = 0.0):
        self.limits, self.control = limits, control
        self.footprint_radius, self.geofence, self.obstacles = footprint_radius, geofence, obstacles
        self.clearance_margin = clearance_margin
        self.state = SupervisorState.DISABLED
        self._latched: tuple[str, ...] = (Reason.DISABLED.value,)
        self._last_reasons: tuple[str, ...] = self._latched

    @staticmethod
    def _is_finite_number(value: object) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    @classmethod
    def _finite_telemetry(cls, telemetry: Telemetry) -> bool:
        return all(cls._is_finite_number(value) for value in (
            telemetry.stamp, telemetry.pose.x, telemetry.pose.y, telemetry.pose.yaw,
            telemetry.speed, telemetry.yaw_rate, telemetry.tilt,
        ))

    def _active_causes(self, requested: Command, telemetry: Telemetry, heartbeat_age: float,
                       localization_age: float, estop: bool, protective_fault: bool,
                       pause: bool, manual_override: bool) -> list[str]:
        causes: list[str] = []
        finite_telemetry = self._finite_telemetry(telemetry)
        valid_stamp = self._is_finite_number(telemetry.stamp) and telemetry.stamp >= 0
        finite_ages = all(self._is_finite_number(age) and age >= 0 for age in (heartbeat_age, localization_age))
        finite_command = all(self._is_finite_number(value) for value in (requested.speed, requested.yaw_rate))
        if estop:
            causes.append(Reason.ESTOP.value)
        if protective_fault:
            causes.append(Reason.PROTECTIVE_FAULT.value)
        if not finite_telemetry or not finite_ages:
            causes.append(Reason.INVALID_TELEMETRY.value)
        if not valid_stamp:
            causes.append(Reason.INVALID_TIME.value)
        if not finite_command:
            causes.append(Reason.INVALID_COMMAND.value)
        if finite_ages:
            if heartbeat_age > self.control.heartbeat_timeout_s:
                causes.append(Reason.STALE_HEARTBEAT.value)
            if localization_age > self.control.localization_timeout_s:
                causes.append(Reason.STALE_LOCALIZATION.value)
        # Avoid geometric operations on poisoned telemetry.
        if finite_telemetry:
            position = Point(telemetry.pose.x, telemetry.pose.y)
            if not circle_in_polygon(position, self.footprint_radius, self.geofence):
                causes.append(Reason.GEOFENCE_VIOLATION.value)
            if obstacle_clearance(position, self.footprint_radius + self.clearance_margin, self.obstacles) < 0:
                causes.append(Reason.OBSTACLE_CLEARANCE.value)
            if abs(telemetry.tilt) > self.limits.max_tilt_rad:
                causes.append(Reason.TILT_LIMIT.value)
        if pause:
            causes.append(Reason.HUMAN_PAUSE.value)
        if manual_override:
            causes.append(Reason.MANUAL_OVERRIDE.value)
        return causes

    def update(self, *, requested: Command, telemetry: Telemetry, heartbeat_age: float,
               localization_age: float, estop: bool = False, protective_fault: bool = False,
               pause: bool = False, manual_override: bool = False, arm_request: bool = False,
               reset_request: bool = False) -> SafetyDecision:
        previous = (self.state, self._last_reasons)
        causes = self._active_causes(requested, telemetry, heartbeat_age, localization_age,
                                     estop, protective_fault, pause, manual_override)
        latching = set(causes) - {Reason.HUMAN_PAUSE.value, Reason.MANUAL_OVERRIDE.value}
        reasons: tuple[str, ...]
        if latching:
            self.state = SupervisorState.FAULT
            self._latched = tuple(dict.fromkeys(causes))
            reasons = (*self._latched, Reason.RESET_CAUSE_ACTIVE.value) if reset_request else self._latched
        elif causes:
            if self.state == SupervisorState.FAULT:
                # A non-latching stop (pause/override) must never downgrade a latched FAULT
                # or erase its original protective fault cause(s).
                active = (*self._latched, *causes)
                if reset_request:
                    active = (*active, Reason.RESET_CAUSE_ACTIVE.value)
                reasons = tuple(dict.fromkeys(active))
            else:
                self.state = SupervisorState.STOPPED
                self._latched = tuple(dict.fromkeys(causes))
                reasons = (*self._latched, Reason.RESET_CAUSE_ACTIVE.value) if reset_request else self._latched
        elif reset_request:
            if self.state in (SupervisorState.STOPPED, SupervisorState.FAULT):
                if not requested.is_zero():
                    # Preserve original latched fault/stop cause(s) alongside RESET_REQUIRES_ZERO.
                    reasons = tuple(dict.fromkeys((*self._latched, Reason.RESET_REQUIRES_ZERO.value)))
                else:
                    self.state = SupervisorState.DISABLED
                    self._latched = (Reason.RESET_COMPLETE.value,)
                    reasons = self._latched
            elif self.state == SupervisorState.DISABLED:
                self._latched = (Reason.DISABLED.value,)
                reasons = self._latched
            else:
                reasons = self._latched
        elif self.state in (SupervisorState.STOPPED, SupervisorState.FAULT):
            reasons = self._latched  # Cause clearing never resets or resumes automatically.
        elif self.state == SupervisorState.DISABLED:
            if arm_request:
                if requested.is_zero():
                    self.state = SupervisorState.ARMED
                    self._latched = (Reason.ARMED.value,)
                else:
                    self._latched = (Reason.ARM_REQUIRES_ZERO.value,)
            else:
                self._latched = (Reason.DISABLED.value,)
            reasons = self._latched
        else:
            reasons = self._latched
        if self.state != SupervisorState.ARMED:
            command = Command()
            self._last_reasons = reasons
            event = previous != (self.state, reasons)
            return SafetyDecision(self.state, command, reasons, event)
        bounded = Command(
            clamp(requested.speed, -self.limits.max_autonomy_speed_mps, self.limits.max_autonomy_speed_mps),
            clamp(requested.yaw_rate, -self.limits.max_yaw_rate_rps, self.limits.max_yaw_rate_rps),
        )
        armed_reasons = [Reason.OK.value]
        if bounded != requested:
            armed_reasons.append(Reason.COMMAND_SATURATED.value)
        self._latched = tuple(armed_reasons)
        self._last_reasons = self._latched
        event = previous != (self.state, self._last_reasons)
        return SafetyDecision(self.state, bounded, self._last_reasons, event)
