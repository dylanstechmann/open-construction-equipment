# SPDX-License-Identifier: Apache-2.0
"""OCE supervisory safety gate (SF1/SF0), signed command verifier & T4 physics.

Implements:
1. Exact OCE-CTL-01 ``SF1`` supervisory gate contract (4 states, 17 reason
   codes, strict freshness/reset/latch semantics) aligned with
   ``open_construction_equipment.safety.SafetySupervisor``, C++17
   ``firmware/ctl01/command_gate.hpp``, ``docs/autonomy.md``, and
   ``docs/terminology.md``.
2. ACMS controller-side signed command envelope verification (``ACMS-IF-016``,
   ``CY-17``, ``CY-23``) independent of the planner.
3. Downhill stopping-distance physics, ODD speed caps, and safe-state mechanics
   (torque-off freewheel vs. independent protective braking + mechanical load
   holding) across the full ACMS + OCE fleet up to 15% downhill grade.
4. Deterministic ``P-1 T4`` machine-level and cyber fault-injection suite.

Concept-only, ordinary Python simulation reference; never a certified safety
function, never independent hardware protection, and never authorizes physical
motion or passes any ACMS gate.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
import hashlib
import hmac
import json
import math

from .config import ControlConfig, LimitConfig
from .geometry import Circle, EPSILON, Point, circle_in_polygon
from .models import Command, Pose, Telemetry
from .safety import Reason, SafetySupervisor, SupervisorState

GRAVITY_MPS2 = 9.80665
VERDICT = "DOES NOT SERVE"
EVIDENCE_BOUNDARY = (
    "concept-only ordinary Python reference gate and physics simulation; "
    "not safety-rated hardware protection; evidence grade C cited / D asserted; "
    "all 12 ACMS gates remain unsigned; DOES NOT SERVE"
)

SF1_STATES = ("disabled", "armed", "stopped", "fault")

SF1_REASON_CODES = (
    "ESTOP",
    "PROTECTIVE_FAULT",
    "HUMAN_PAUSE",
    "MANUAL_OVERRIDE",
    "STALE_HEARTBEAT",
    "STALE_LOCALIZATION",
    "INVALID_TELEMETRY",
    "INVALID_COMMAND",
    "INVALID_TIME",
    "GEOFENCE_VIOLATION",
    "OBSTACLE_CLEARANCE",
    "TILT_LIMIT",
    "ARM_REQUIRES_ZERO",
    "RESET_REQUIRES_ZERO",
    "RESET_CAUSE_ACTIVE",
    "RESET_COMPLETE",
    "COMMAND_SATURATED",
)

# Priority order for structured reason codes
_REASON_ORDER = {code: idx for idx, code in enumerate(SF1_REASON_CODES)}
_SUPERVISOR_STATUS_INDICATORS = frozenset({
    Reason.DISABLED.value,
    Reason.ARMED.value,
    Reason.OK.value,
})


def _is_valid_number(value: object) -> bool:
    """Return True iff value is a finite int/float and NOT a bool."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _canonical_zero(value: float) -> float:
    """Normalize -0.0 to 0.0 for deterministic JSON and state outputs."""
    return 0.0 if value == 0.0 else value


def _json_safe_value(value: object) -> object:
    """Normalize an arbitrary input value to a strict RFC 8259 JSON-safe value."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return _canonical_zero(value) if math.isfinite(value) else None
    if isinstance(value, str):
        return value
    return repr(value)


def _sort_reasons(reasons: set[str] | list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(sorted(set(reasons), key=lambda code: _REASON_ORDER.get(code, 999)))


def _point_to_segment_distance(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    """Return Euclidean distance from point (px, py) to segment [(x1, y1), (x2, y2)]."""
    dx = x2 - x1
    dy = y2 - y1
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg_len_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


@dataclass(frozen=True)
class CircularObstacle:
    x_m: float
    y_m: float
    radius_m: float

    def __post_init__(self) -> None:
        if not (
            _is_valid_number(self.x_m)
            and _is_valid_number(self.y_m)
            and _is_valid_number(self.radius_m)
            and float(self.radius_m) >= 0.0
        ):
            raise ValueError("CircularObstacle requires finite coordinates and radius_m >= 0")


@dataclass(frozen=True)
class GeofenceBox:
    """Axis-aligned geofence [min_x, max_x] x [min_y, max_y] in meters."""

    min_x_m: float
    max_x_m: float
    min_y_m: float
    max_y_m: float

    def __post_init__(self) -> None:
        if not all(
            _is_valid_number(v) for v in (self.min_x_m, self.max_x_m, self.min_y_m, self.max_y_m)
        ):
            raise ValueError("GeofenceBox bounds must be finite numbers")
        if float(self.min_x_m) >= float(self.max_x_m) or float(self.min_y_m) >= float(self.max_y_m):
            raise ValueError("GeofenceBox requires min_x_m < max_x_m and min_y_m < max_y_m")

    def contains_circle(self, x_m: float, y_m: float, radius_m: float) -> bool:
        return circle_in_polygon(Point(x_m, y_m), radius_m, self.as_polygon_vertices())

    def as_polygon_vertices(self) -> tuple[Point, ...]:
        return (
            Point(self.min_x_m, self.min_y_m),
            Point(self.max_x_m, self.min_y_m),
            Point(self.max_x_m, self.max_y_m),
            Point(self.min_x_m, self.max_y_m),
        )


@dataclass(frozen=True)
class GeofencePolygon:
    """General simple/concave polygon geofence matching docs/autonomy.md.

    A circle (x_m, y_m, radius_m) is wholly contained iff its center lies inside
    or on the polygon boundary AND its Euclidean distance to every polygon edge
    is at least ``radius_m`` (within 1e-9 floating-point tolerance).
    """

    vertices: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        if len(self.vertices) < 3:
            raise ValueError("GeofencePolygon requires at least 3 vertices")
        for pt in self.vertices:
            if len(pt) != 2 or not (_is_valid_number(pt[0]) and _is_valid_number(pt[1])):
                raise ValueError(f"invalid polygon vertex: {pt!r}")
        area2 = 0.0
        n = len(self.vertices)
        for i in range(n):
            x1, y1 = self.vertices[i]
            x2, y2 = self.vertices[(i + 1) % n]
            area2 += x1 * y2 - x2 * y1
        if abs(area2) <= 1e-12:
            raise ValueError("GeofencePolygon area must be strictly positive")

    def _point_inside_or_on(self, px: float, py: float) -> bool:
        inside = False
        n = len(self.vertices)
        for i in range(n):
            x1, y1 = self.vertices[i]
            x2, y2 = self.vertices[(i + 1) % n]
            if _point_to_segment_distance(px, py, x1, y1, x2, y2) <= EPSILON:
                return True
            if (y1 > py) != (y2 > py):
                x_int = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                if px < x_int:
                    inside = not inside
        return inside

    def contains_circle(self, x_m: float, y_m: float, radius_m: float) -> bool:
        if not self._point_inside_or_on(x_m, y_m):
            return False
        if radius_m <= 0.0:
            return True
        n = len(self.vertices)
        for i in range(n):
            x1, y1 = self.vertices[i]
            x2, y2 = self.vertices[(i + 1) % n]
            if _point_to_segment_distance(x_m, y_m, x1, y1, x2, y2) + EPSILON < radius_m:
                return False
        return True

    def as_polygon_vertices(self) -> tuple[Point, ...]:
        return tuple(Point(float(x), float(y)) for x, y in self.vertices)


@dataclass(frozen=True)
class SF1GateConfig:
    """Configuration for the OCE-aligned SF1 supervisory safety gate."""

    heartbeat_timeout_s: float = 0.50
    localization_timeout_s: float = 0.50
    max_linear_mps: float = 0.80
    max_yaw_rps: float = 0.80
    max_tilt_deg: float = 15.0
    footprint_radius_m: float = 0.85
    safety_margin_m: float = 0.15
    geofence: GeofenceBox | GeofencePolygon = field(
        default_factory=lambda: GeofenceBox(-10.0, 10.0, -10.0, 10.0)
    )
    obstacles: tuple[CircularObstacle, ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "heartbeat_timeout_s",
            "localization_timeout_s",
            "max_linear_mps",
            "max_yaw_rps",
            "max_tilt_deg",
            "footprint_radius_m",
            "safety_margin_m",
        ):
            val = getattr(self, name)
            if not (_is_valid_number(val) and float(val) >= 0.0):
                raise ValueError(f"SF1GateConfig.{name} must be a finite non-negative number")
        if not isinstance(self.geofence, (GeofenceBox, GeofencePolygon)):
            raise ValueError("SF1GateConfig.geofence must be GeofenceBox or GeofencePolygon")


@dataclass(frozen=True)
class SF1StepInput:
    """Single-cycle inputs to the SF1 supervisory gate."""

    telemetry_time_s: object = 0.0
    heartbeat_age_s: object = 0.0
    localization_age_s: object = 0.0
    x_m: object = 0.0
    y_m: object = 0.0
    tilt_deg: object = 0.0
    proposed_linear_mps: object = 0.0
    proposed_yaw_rps: object = 0.0
    estop: bool = False
    protective_fault: bool = False
    human_pause: bool = False
    manual_override: bool = False
    arm_request: bool = False
    reset_request: bool = False


@dataclass(frozen=True)
class SF1StepOutput:
    """Deterministic output of one SF1 gate evaluation cycle."""

    state: str
    linear_mps: float
    yaw_rps: float
    reasons: tuple[str, ...]
    latched_causes: tuple[str, ...]
    command_permitted: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "linear_mps": self.linear_mps,
            "yaw_rps": self.yaw_rps,
            "reasons": list(self.reasons),
            "latched_causes": list(self.latched_causes),
            "command_permitted": self.command_permitted,
        }


class OceSupervisoryGate:
    """Exact 4-state / 17-reason OCE supervisory safety gate (SF1).

    Maintains strict behavioral parity with
    ``open_construction_equipment.safety.SafetySupervisor`` and
    ``firmware/ctl01/command_gate.hpp`` (ground truth: ``docs/autonomy.md``).
    """

    def __init__(self, config: SF1GateConfig | None = None) -> None:
        self.config = config if config is not None else SF1GateConfig()
        self.state: str = "disabled"
        self.latched_causes: tuple[str, ...] = ()

    def build_safety_supervisor(self) -> SafetySupervisor:
        """Construct the paired core ``SafetySupervisor`` with matching config."""
        cfg = self.config
        limits = LimitConfig(
            max_manual_speed_mps=max(cfg.max_linear_mps, 1e-9),
            max_autonomy_speed_mps=cfg.max_linear_mps,
            max_acceleration_mps2=1.0,
            max_deceleration_mps2=3.0,
            max_yaw_rate_rps=cfg.max_yaw_rps,
            max_yaw_acceleration_rps2=1.0,
            max_tilt_rad=math.radians(cfg.max_tilt_deg),
        )
        control = ControlConfig(
            period_s=0.1,
            heartbeat_timeout_s=cfg.heartbeat_timeout_s,
            localization_timeout_s=cfg.localization_timeout_s,
        )
        obstacles = tuple(Circle(Point(obs.x_m, obs.y_m), obs.radius_m) for obs in cfg.obstacles)
        return SafetySupervisor(
            limits,
            control,
            cfg.footprint_radius_m,
            cfg.geofence.as_polygon_vertices(),
            obstacles,
            clearance_margin=cfg.safety_margin_m,
        )

    def step(self, inp: SF1StepInput) -> SF1StepOutput:
        cfg = self.config
        fault_causes: set[str] = set()
        stop_causes: set[str] = set()

        # Highest-priority protective inputs (strict bool: anything other than False fails closed)
        if inp.estop is not False:
            fault_causes.add("ESTOP")
        if inp.protective_fault is not False:
            fault_causes.add("PROTECTIVE_FAULT")

        # Non-latching human pause / manual override inputs (strict bool: non-False fails closed)
        if inp.human_pause is not False:
            stop_causes.add("HUMAN_PAUSE")
        if inp.manual_override is not False:
            stop_causes.add("MANUAL_OVERRIDE")

        # Telemetry timestamp and poisoned-telemetry checks matching safety.py:70-108
        time_finite = _is_valid_number(inp.telemetry_time_s)
        valid_stamp = time_finite and float(inp.telemetry_time_s) >= 0.0
        hb_valid = _is_valid_number(inp.heartbeat_age_s) and float(inp.heartbeat_age_s) >= 0.0
        loc_valid = _is_valid_number(inp.localization_age_s) and float(inp.localization_age_s) >= 0.0
        finite_ages = hb_valid and loc_valid
        finite_telemetry = (
            time_finite
            and _is_valid_number(inp.x_m)
            and _is_valid_number(inp.y_m)
            and _is_valid_number(inp.tilt_deg)
        )

        if not finite_telemetry or not finite_ages:
            fault_causes.add("INVALID_TELEMETRY")
        if not valid_stamp:
            fault_causes.add("INVALID_TIME")

        # Command validity check
        cmd_valid = _is_valid_number(inp.proposed_linear_mps) and _is_valid_number(inp.proposed_yaw_rps)
        if not cmd_valid:
            fault_causes.add("INVALID_COMMAND")
            lin_req = 0.0
            yaw_req = 0.0
            cmd_is_zero = False
        else:
            lin_req = _canonical_zero(float(inp.proposed_linear_mps))
            yaw_req = _canonical_zero(float(inp.proposed_yaw_rps))
            cmd_is_zero = abs(lin_req) <= 1e-12 and abs(yaw_req) <= 1e-12

        # Freshness age checks (only when both ages are valid non-negative numbers)
        if finite_ages:
            if float(inp.heartbeat_age_s) > cfg.heartbeat_timeout_s:
                fault_causes.add("STALE_HEARTBEAT")
            if float(inp.localization_age_s) > cfg.localization_timeout_s:
                fault_causes.add("STALE_LOCALIZATION")

        # Avoid geometric & tilt operations on poisoned telemetry
        if finite_telemetry:
            x_m = float(inp.x_m)
            y_m = float(inp.y_m)
            if not cfg.geofence.contains_circle(x_m, y_m, cfg.footprint_radius_m):
                fault_causes.add("GEOFENCE_VIOLATION")
            inflated_r = cfg.footprint_radius_m + cfg.safety_margin_m
            for obs in cfg.obstacles:
                dist = math.hypot(x_m - obs.x_m, y_m - obs.y_m)
                if (dist - inflated_r - obs.radius_m) < 0.0:
                    fault_causes.add("OBSTACLE_CLEARANCE")
                    break
            if abs(float(inp.tilt_deg)) > cfg.max_tilt_deg:
                fault_causes.add("TILT_LIMIT")

        reasons: set[str] = set()

        # Case 1: Active fault causes latch FAULT (overwrite latched_causes with active causes)
        if fault_causes:
            self.state = "fault"
            self.latched_causes = _sort_reasons(fault_causes | stop_causes)
            reasons |= set(self.latched_causes)
            if inp.reset_request is True:
                reasons.add("RESET_CAUSE_ACTIVE")
            return SF1StepOutput(
                state=self.state,
                linear_mps=0.0,
                yaw_rps=0.0,
                reasons=_sort_reasons(reasons),
                latched_causes=self.latched_causes,
                command_permitted=False,
            )

        # Case 2: Active human stop causes (NEVER downgrade latched FAULT or overwrite its causes)
        if stop_causes:
            if self.state == "fault":
                reasons |= stop_causes | set(self.latched_causes)
            else:
                self.state = "stopped"
                self.latched_causes = _sort_reasons(stop_causes)
                reasons |= set(self.latched_causes)
            if inp.reset_request is True:
                reasons.add("RESET_CAUSE_ACTIVE")
            return SF1StepOutput(
                state=self.state,
                linear_mps=0.0,
                yaw_rps=0.0,
                reasons=_sort_reasons(reasons),
                latched_causes=self.latched_causes,
                command_permitted=False,
            )

        # Case 3: No active causes -> handle latched stop/fault reset, arming, or armed motion
        if self.state in ("fault", "stopped"):
            if inp.reset_request is True:
                if cmd_is_zero:
                    self.state = "disabled"
                    self.latched_causes = ()
                    return SF1StepOutput(
                        state=self.state,
                        linear_mps=0.0,
                        yaw_rps=0.0,
                        reasons=("RESET_COMPLETE",),
                        latched_causes=(),
                        command_permitted=False,
                    )
                reasons |= set(self.latched_causes)
                reasons.add("RESET_REQUIRES_ZERO")
                return SF1StepOutput(
                    state=self.state,
                    linear_mps=0.0,
                    yaw_rps=0.0,
                    reasons=_sort_reasons(reasons),
                    latched_causes=self.latched_causes,
                    command_permitted=False,
                )
            return SF1StepOutput(
                state=self.state,
                linear_mps=0.0,
                yaw_rps=0.0,
                reasons=self.latched_causes,
                latched_causes=self.latched_causes,
                command_permitted=False,
            )

        if self.state == "disabled":
            if inp.reset_request is True:
                return SF1StepOutput(
                    state=self.state,
                    linear_mps=0.0,
                    yaw_rps=0.0,
                    reasons=(),
                    latched_causes=(),
                    command_permitted=False,
                )
            if inp.arm_request is True:
                if cmd_is_zero:
                    self.state = "armed"
                else:
                    return SF1StepOutput(
                        state=self.state,
                        linear_mps=0.0,
                        yaw_rps=0.0,
                        reasons=("ARM_REQUIRES_ZERO",),
                        latched_causes=(),
                        command_permitted=False,
                    )
            else:
                return SF1StepOutput(
                    state=self.state,
                    linear_mps=0.0,
                    yaw_rps=0.0,
                    reasons=(),
                    latched_causes=(),
                    command_permitted=False,
                )

        # State == "armed": clamp finite command; saturation reports COMMAND_SATURATED
        out_lin = _canonical_zero(max(-cfg.max_linear_mps, min(cfg.max_linear_mps, lin_req)))
        out_yaw = _canonical_zero(max(-cfg.max_yaw_rps, min(cfg.max_yaw_rps, yaw_req)))
        if out_lin != lin_req or out_yaw != yaw_req:
            reasons.add("COMMAND_SATURATED")
        return SF1StepOutput(
            state=self.state,
            linear_mps=out_lin,
            yaw_rps=out_yaw,
            reasons=_sort_reasons(reasons),
            latched_causes=(),
            command_permitted=True,
        )


def verify_supervisor_parity() -> bool:
    """Run a deterministic lockstep parity check against core ``SafetySupervisor``."""
    cfg = SF1GateConfig(
        heartbeat_timeout_s=0.30,
        localization_timeout_s=0.30,
        max_linear_mps=0.80,
        max_yaw_rps=0.90,
        max_tilt_deg=15.0,
        footprint_radius_m=0.85,
        safety_margin_m=0.15,
        geofence=GeofenceBox(-10.0, 10.0, -10.0, 10.0),
        obstacles=(CircularObstacle(4.0, 0.0, 0.50),),
    )
    sequences = (
        [
            SF1StepInput(arm_request=True, proposed_linear_mps=0.2),
            SF1StepInput(arm_request=True),
            SF1StepInput(telemetry_time_s=0.1, heartbeat_age_s=0.30, localization_age_s=0.30, proposed_linear_mps=0.5),
            SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=1.5, proposed_yaw_rps=-1.2),
            SF1StepInput(telemetry_time_s=0.3, human_pause=True, proposed_linear_mps=0.4),
            SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.4),
            SF1StepInput(telemetry_time_s=0.5, reset_request=True, proposed_linear_mps=0.1),
            SF1StepInput(telemetry_time_s=0.6, reset_request=True),
        ],
        [
            SF1StepInput(arm_request=True),
            SF1StepInput(telemetry_time_s=0.1, heartbeat_age_s=0.31, proposed_linear_mps=0.4),
            SF1StepInput(telemetry_time_s=0.2, human_pause=True, manual_override=True),
            SF1StepInput(telemetry_time_s=0.3, reset_request=True, proposed_linear_mps=0.2),
            SF1StepInput(telemetry_time_s=0.4, reset_request=True),
        ],
        [
            SF1StepInput(arm_request=True),
            SF1StepInput(telemetry_time_s=-0.1, x_m=float("nan"), proposed_linear_mps=float("nan")),
            SF1StepInput(telemetry_time_s=0.2, reset_request=True),
        ],
    )
    for seq in sequences:
        acms_gate = OceSupervisoryGate(cfg)
        core_sup = acms_gate.build_safety_supervisor()
        for inp in seq:
            a_out = acms_gate.step(inp)
            cmd = Command(
                inp.proposed_linear_mps if isinstance(inp.proposed_linear_mps, (int, float)) else float("nan"),  # type: ignore[arg-type]
                inp.proposed_yaw_rps if isinstance(inp.proposed_yaw_rps, (int, float)) else float("nan"),  # type: ignore[arg-type]
            )
            tel = Telemetry(
                stamp=float(inp.telemetry_time_s),  # type: ignore[arg-type]
                pose=Pose(float(inp.x_m), float(inp.y_m), 0.0),
                speed=0.0,
                yaw_rate=0.0,
                tilt=math.radians(float(inp.tilt_deg)),  # type: ignore[arg-type]
            )
            c_out = core_sup.update(
                requested=cmd,
                telemetry=tel,
                heartbeat_age=float(inp.heartbeat_age_s),  # type: ignore[arg-type]
                localization_age=float(inp.localization_age_s),  # type: ignore[arg-type]
                estop=bool(inp.estop),
                protective_fault=bool(inp.protective_fault),
                pause=bool(inp.human_pause),
                manual_override=bool(inp.manual_override),
                arm_request=bool(inp.arm_request),
                reset_request=bool(inp.reset_request),
            )
            if a_out.state != c_out.state.value:
                return False
            if a_out.linear_mps != _canonical_zero(c_out.command.speed) or a_out.yaw_rps != _canonical_zero(c_out.command.yaw_rate):
                return False
            core_reasons = set(c_out.reasons) - _SUPERVISOR_STATUS_INDICATORS
            if set(a_out.reasons) != core_reasons:
                return False
    return True


# ---------------------------------------------------------------------------
# ACMS Controller-Side Signed Command Envelope Verification (ACMS-IF-016 / CY-17 / CY-23)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SignedCommandEnvelope:
    device_id: str
    lease_id: str
    lease_expiry_s: float
    epoch_id: str
    sequence: int
    linear_mps: float
    yaw_rps: float
    payload_kg: float
    signer_id: str
    signature_hex: str

    def canonical_payload(self) -> bytes:
        body = {
            "device_id": self.device_id,
            "epoch_id": self.epoch_id,
            "lease_expiry_s": self.lease_expiry_s,
            "lease_id": self.lease_id,
            "linear_mps": self.linear_mps,
            "payload_kg": self.payload_kg,
            "sequence": self.sequence,
            "signer_id": self.signer_id,
            "yaw_rps": self.yaw_rps,
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sign_command_envelope(
    *,
    shared_secret: bytes,
    device_id: str,
    lease_id: str,
    lease_expiry_s: float,
    epoch_id: str,
    sequence: int,
    linear_mps: float,
    yaw_rps: float,
    payload_kg: float = 0.0,
    signer_id: str = "acms-orchestrator-sim",
) -> SignedCommandEnvelope:
    """Create a deterministically signed command envelope (simulated bench HMAC-SHA256)."""
    unsigned = SignedCommandEnvelope(
        device_id=device_id,
        lease_id=lease_id,
        lease_expiry_s=lease_expiry_s,
        epoch_id=epoch_id,
        sequence=sequence,
        linear_mps=linear_mps,
        yaw_rps=yaw_rps,
        payload_kg=payload_kg,
        signer_id=signer_id,
        signature_hex="",
    )
    sig = hmac.new(shared_secret, unsigned.canonical_payload(), hashlib.sha256).hexdigest()
    return replace(unsigned, signature_hex=sig)


@dataclass(frozen=True)
class ControllerPermissives:
    """Independent local controller state (never owned by the planner)."""

    monotonic_time_s: float
    active_lease_id: str
    active_lease_expiry_s: float
    active_epoch_id: str
    health_ok: bool
    health_age_s: float
    max_health_age_s: float = 1.0
    calibration_valid: bool = True
    calibration_expiry_s: float = 3600.0
    sf0_inhibit_active: bool = False
    sf1_state: str = "armed"


@dataclass(frozen=True)
class CommandVerificationVerdict:
    accepted: bool
    rejection_reasons: tuple[str, ...]
    command_linear_mps: float
    command_yaw_rps: float
    device_id: str | None = None
    signer_id: str | None = None
    lease_id: str | None = None
    epoch_id: str | None = None
    sequence: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "accepted": self.accepted,
            "rejection_reasons": list(self.rejection_reasons),
            "command_linear_mps": self.command_linear_mps,
            "command_yaw_rps": self.command_yaw_rps,
            "device_id": self.device_id,
            "signer_id": self.signer_id,
            "lease_id": self.lease_id,
            "epoch_id": self.epoch_id,
            "sequence": self.sequence,
        }


class ControllerCommandVerifier:
    """Controller-side verifier implementing ACMS-IF-016, CY-17, and CY-23."""

    def __init__(
        self,
        *,
        device_id: str,
        shared_secret: bytes,
        max_linear_mps: float = 0.80,
        max_yaw_rps: float = 0.80,
        max_payload_kg: float = 500.0,
        allowed_signers: frozenset[str] | set[str] | tuple[str, ...] | None = None,
    ) -> None:
        if not isinstance(device_id, str) or not device_id.strip():
            raise ValueError("device_id must be a non-empty string")
        if not isinstance(shared_secret, (bytes, bytearray)) or not shared_secret:
            raise ValueError("shared_secret must be non-empty bytes")
        if not (
            _is_valid_number(max_linear_mps)
            and float(max_linear_mps) >= 0.0
            and _is_valid_number(max_yaw_rps)
            and float(max_yaw_rps) >= 0.0
            and _is_valid_number(max_payload_kg)
            and float(max_payload_kg) >= 0.0
        ):
            raise ValueError("verifier kinematic/payload limits must be finite and non-negative")
        self.device_id = device_id
        self._secret = bytes(shared_secret)
        self.max_linear_mps = float(max_linear_mps)
        self.max_yaw_rps = float(max_yaw_rps)
        self.max_payload_kg = float(max_payload_kg)
        self.allowed_signers: frozenset[str] | None = (
            frozenset(allowed_signers) if allowed_signers is not None else None
        )
        self.last_accepted_sequence: int = 0

    def verify(
        self,
        envelope: SignedCommandEnvelope,
        perm: ControllerPermissives,
    ) -> CommandVerificationVerdict:
        """Verify a signed command envelope against local controller permissives."""
        corr_device_id = envelope.device_id if isinstance(envelope.device_id, str) else None
        corr_signer_id = envelope.signer_id if isinstance(envelope.signer_id, str) else None
        corr_lease_id = envelope.lease_id if isinstance(envelope.lease_id, str) else None
        corr_epoch_id = envelope.epoch_id if isinstance(envelope.epoch_id, str) else None
        corr_sequence = (
            envelope.sequence
            if isinstance(envelope.sequence, int) and not isinstance(envelope.sequence, bool)
            else None
        )

        def _reject(rej_reasons: list[str]) -> CommandVerificationVerdict:
            return CommandVerificationVerdict(
                accepted=False,
                rejection_reasons=tuple(rej_reasons),
                command_linear_mps=0.0,
                command_yaw_rps=0.0,
                device_id=corr_device_id,
                signer_id=corr_signer_id,
                lease_id=corr_lease_id,
                epoch_id=corr_epoch_id,
                sequence=corr_sequence,
            )

        reasons: list[str] = []

        if not isinstance(envelope.signer_id, str) or not envelope.signer_id.strip():
            reasons.append("INVALID_SIGNER")
        elif self.allowed_signers is not None and envelope.signer_id not in self.allowed_signers:
            reasons.append("UNAUTHORIZED_SIGNER")

        if not isinstance(envelope.signature_hex, str) or not envelope.signature_hex:
            reasons.append("UNSIGNED_COMMAND")
        else:
            try:
                payload_bytes = envelope.canonical_payload()
            except (TypeError, ValueError, OverflowError):
                reasons.append("INVALID_ENVELOPE_PAYLOAD")
            else:
                if not envelope.signature_hex.isascii():
                    reasons.append("INVALID_SIGNATURE")
                else:
                    expected_sig = hmac.new(self._secret, payload_bytes, hashlib.sha256).hexdigest()
                    if not hmac.compare_digest(envelope.signature_hex, expected_sig):
                        reasons.append("INVALID_SIGNATURE")

        if reasons:
            return _reject(reasons)

        if not isinstance(envelope.device_id, str) or envelope.device_id != self.device_id:
            reasons.append("WRONG_DEVICE_ID")

        if (
            not isinstance(perm.active_epoch_id, str)
            or not perm.active_epoch_id.strip()
            or not isinstance(envelope.epoch_id, str)
            or envelope.epoch_id != perm.active_epoch_id
        ):
            reasons.append("STALE_EPOCH")

        if (
            not isinstance(perm.active_lease_id, str)
            or not perm.active_lease_id.strip()
            or not isinstance(envelope.lease_id, str)
            or envelope.lease_id != perm.active_lease_id
        ):
            reasons.append("LEASE_ID_MISMATCH")

        time_valid = _is_valid_number(perm.monotonic_time_s) and float(perm.monotonic_time_s) >= 0.0
        if not time_valid:
            reasons.append("INVALID_MONOTONIC_TIME")

        env_exp_valid = _is_valid_number(envelope.lease_expiry_s) and float(envelope.lease_expiry_s) >= 0.0
        perm_exp_valid = _is_valid_number(perm.active_lease_expiry_s) and float(perm.active_lease_expiry_s) >= 0.0
        if not (env_exp_valid and perm_exp_valid):
            reasons.append("LEASE_EXPIRED")
        elif time_valid:
            effective_expiry = min(float(envelope.lease_expiry_s), float(perm.active_lease_expiry_s))
            if float(perm.monotonic_time_s) > effective_expiry:
                reasons.append("LEASE_EXPIRED")

        if (
            isinstance(envelope.sequence, bool)
            or not isinstance(envelope.sequence, int)
            or envelope.sequence <= self.last_accepted_sequence
        ):
            reasons.append("REPLAYED_OR_NONMONOTONIC_SEQUENCE")

        if (
            not _is_valid_number(envelope.linear_mps)
            or not _is_valid_number(envelope.yaw_rps)
            or not _is_valid_number(envelope.payload_kg)
            or abs(float(envelope.linear_mps)) > self.max_linear_mps
            or abs(float(envelope.yaw_rps)) > self.max_yaw_rps
            or float(envelope.payload_kg) < 0.0
            or float(envelope.payload_kg) > self.max_payload_kg
        ):
            reasons.append("KINEMATIC_ENVELOPE_VIOLATION")

        if (
            perm.health_ok is not True
            or not _is_valid_number(perm.health_age_s)
            or not _is_valid_number(perm.max_health_age_s)
            or float(perm.max_health_age_s) < 0.0
            or float(perm.health_age_s) < 0.0
            or float(perm.health_age_s) > float(perm.max_health_age_s)
        ):
            reasons.append("HEALTH_DOWN_OR_STALE")

        cal_exp_valid = _is_valid_number(perm.calibration_expiry_s) and float(perm.calibration_expiry_s) >= 0.0
        if perm.calibration_valid is not True or not cal_exp_valid:
            reasons.append("CALIBRATION_EXPIRED")
        elif time_valid and float(perm.monotonic_time_s) > float(perm.calibration_expiry_s):
            reasons.append("CALIBRATION_EXPIRED")

        if perm.sf0_inhibit_active is not False:
            reasons.append("SF0_PROTECTIVE_INHIBIT")
        if not isinstance(perm.sf1_state, str) or perm.sf1_state != "armed":
            reasons.append("SF1_NOT_ARMED")

        if reasons:
            return _reject(reasons)

        self.last_accepted_sequence = envelope.sequence
        return CommandVerificationVerdict(
            accepted=True,
            rejection_reasons=(),
            command_linear_mps=_canonical_zero(float(envelope.linear_mps)),
            command_yaw_rps=_canonical_zero(float(envelope.yaw_rps)),
            device_id=corr_device_id,
            signer_id=corr_signer_id,
            lease_id=corr_lease_id,
            epoch_id=corr_epoch_id,
            sequence=corr_sequence,
        )


# ---------------------------------------------------------------------------
# Downhill Stopping-Distance Physics, ODD Speed Caps & Safe-State Mechanics
# ---------------------------------------------------------------------------

_DEFAULT_CTL01_MASS_KG = 2200.0
_DEFAULT_CTL01_ROC_KG = 500.0
_DEFAULT_CTL01_SPEED_KMH = 6.0


def _extract_oce_numeric_inputs(oce_inputs: object | None) -> tuple[float, float, float]:
    """Extract (DI-MASS-001 kg, DI-ROC-001 kg, DI-SPD-001 km/h) without importing acms_alignment."""
    defaults = {
        "DI-MASS-001": _DEFAULT_CTL01_MASS_KG,
        "DI-ROC-001": _DEFAULT_CTL01_ROC_KG,
        "DI-SPD-001": _DEFAULT_CTL01_SPEED_KMH,
    }
    if oce_inputs is None:
        return (defaults["DI-MASS-001"], defaults["DI-ROC-001"], defaults["DI-SPD-001"])

    raw_values: dict[str, object] = {}
    by_id = getattr(oce_inputs, "by_id", None)
    if by_id is None and isinstance(oce_inputs, Mapping):
        by_id = oce_inputs.get("_by_id")

    if isinstance(by_id, Mapping):
        for pid in defaults:
            if pid in by_id:
                entry = by_id[pid]
                if hasattr(entry, "value"):
                    raw_values[pid] = entry.value
                elif isinstance(entry, Mapping):
                    raw_values[pid] = entry.get("value")
    elif isinstance(oce_inputs, Mapping) and isinstance(oce_inputs.get("parameters"), (list, tuple)):
        for item in oce_inputs["parameters"]:
            if isinstance(item, Mapping):
                pid = item.get("id") or item.get("param_id")
                if pid in defaults:
                    raw_values[str(pid)] = item.get("value")
            elif hasattr(item, "param_id") and item.param_id in defaults:
                raw_values[item.param_id] = item.value
    else:
        raise TypeError(
            "oce_inputs must be None, an OceDesignInputs-like object with .by_id, "
            "or a mapping containing 'parameters'"
        )

    resolved: dict[str, float] = {}
    for pid, default_val in defaults.items():
        val = raw_values.get(pid)
        if val is None:
            resolved[pid] = default_val
        else:
            if not _is_valid_number(val) or float(val) < 0.0:
                raise ValueError(f"OCE parameter {pid} must be a finite non-negative number")
            resolved[pid] = float(val)
    return (resolved["DI-MASS-001"], resolved["DI-ROC-001"], resolved["DI-SPD-001"])


def build_fleet_stopping_profiles(
    oce_inputs: object | None = None,
) -> tuple[dict[str, object], ...]:
    """Build fleet stopping profiles from parsed OCE design inputs or standalone defaults."""
    m_mass, m_roc, ctl01_speed_kmh = _extract_oce_numeric_inputs(oce_inputs)
    loaded_mass_kg = m_mass + m_roc
    return (
        {"id": "T4-PROXY-LOW", "label": "T4 proxy low", "speed_mps": 0.30, "mass_kg": 150.0, "in_t4_matrix": True, "source": "ACMS-IF-036 / P-1 T4"},
        {"id": "T4-PROXY-HIGH", "label": "T4 proxy high / M2", "speed_mps": 0.60, "mass_kg": 150.0, "in_t4_matrix": True, "source": "ACMS-IF-036 / P-1 T4"},
        {"id": "OCE-CTL-01-SIM", "label": "OCE-CTL-01 (sim-only)", "speed_mps": 0.80, "mass_kg": loaded_mass_kg, "in_t4_matrix": False, "source": "DD04 s2 / DI-MASS-001+ROC"},
        {"id": "T4-CRANE", "label": "T4 crane (MC-05, 3 km/h)", "speed_mps": 0.83, "mass_kg": 12000.0, "in_t4_matrix": True, "source": "ACMS-IF-036 / P-1 T4"},
        {"id": "DD04-MC-02", "label": "MC-02 earthmoving (4 km/h)", "speed_mps": 4.0 / 3.6, "mass_kg": 3100.0, "in_t4_matrix": False, "source": "DD04 s4.2"},
        {"id": "T4-PRINTER", "label": "T4 printer (MC-03)", "speed_mps": 1.20, "mass_kg": 6000.0, "in_t4_matrix": True, "source": "ACMS-IF-036 / P-1 T4"},
        {"id": "OCE-CTL-01-MANUAL", "label": f"OCE-CTL-01 (manual {ctl01_speed_kmh:g} km/h)", "speed_mps": ctl01_speed_kmh / 3.6, "mass_kg": loaded_mass_kg, "in_t4_matrix": False, "source": "DI-SPD-001 / DI-MASS-001+ROC"},
        {"id": "DD04-MC-06", "label": "MC-06 module carrier (8 km/h)", "speed_mps": 8.0 / 3.6, "mass_kg": 14000.0, "in_t4_matrix": False, "source": "DD04 s4.2 (8 t payload)"},
        {"id": "SITE-TRACTOR", "label": "Site delivery tractor (15 km/h)", "speed_mps": 15.0 / 3.6, "mass_kg": 20000.0, "in_t4_matrix": False, "source": "DD04 s4.9 (20 t max)"},
    )


FLEET_STOPPING_PROFILES = build_fleet_stopping_profiles()


def compute_stopping_envelope(
    *,
    speed_mps: float,
    response_s: float,
    brake_decel_mps2: float,
    grade_fraction: float,
    usable_clearance_m: float = 1.20,
    max_response_s: float = 0.10,
) -> dict[str, object]:
    """Compute downhill stopping distance, required deceleration/mu, and ODD speed cap."""
    for name, val in (
        ("speed_mps", speed_mps),
        ("response_s", response_s),
        ("brake_decel_mps2", brake_decel_mps2),
        ("grade_fraction", grade_fraction),
        ("usable_clearance_m", usable_clearance_m),
        ("max_response_s", max_response_s),
    ):
        if not _is_valid_number(val):
            raise ValueError(f"{name} must be a finite number")
    speed_mps = float(speed_mps)
    response_s = float(response_s)
    brake_decel_mps2 = float(brake_decel_mps2)
    grade_fraction = float(grade_fraction)
    usable_clearance_m = float(usable_clearance_m)
    max_response_s = float(max_response_s)
    if (
        speed_mps < 0.0
        or response_s < 0.0
        or brake_decel_mps2 < 0.0
        or grade_fraction < 0.0
        or usable_clearance_m <= 0.0
        or max_response_s < 0.0
    ):
        raise ValueError("physical stopping inputs must be non-negative (clearance > 0)")

    hyp = math.hypot(1.0, grade_fraction)
    sin_t = grade_fraction / hyp
    cos_t = 1.0 / hyp
    g_sin = GRAVITY_MPS2 * sin_t
    net_decel = brake_decel_mps2 - g_sin
    reaction_m = speed_mps * response_s

    if net_decel <= 0.0:
        braking_m: float | None = None
        stopping_m: float | None = None
        clearance_margin_m: float | None = None
        runaway = True
        odd_speed_cap_mps = 0.0
    else:
        braking_m = (speed_mps * speed_mps) / (2.0 * net_decel)
        stopping_m = reaction_m + braking_m
        clearance_margin_m = usable_clearance_m - stopping_m
        runaway = False
        odd_speed_cap_mps = -net_decel * response_s + math.sqrt(
            (net_decel * response_s) ** 2 + 2.0 * net_decel * usable_clearance_m
        )

    rem_m = usable_clearance_m - reaction_m
    if rem_m <= 0.0:
        req_brake_decel: float | None = None
        req_mu: float | None = None
    else:
        req_brake_decel = (speed_mps * speed_mps) / (2.0 * rem_m) + g_sin
        req_mu = req_brake_decel / (GRAVITY_MPS2 * cos_t)

    passes = (
        not runaway
        and response_s <= max_response_s
        and stopping_m is not None
        and stopping_m <= usable_clearance_m
    )

    return {
        "speed_mps": round(speed_mps, 6),
        "response_s": round(response_s, 6),
        "brake_decel_mps2": round(brake_decel_mps2, 6),
        "grade_fraction": round(grade_fraction, 6),
        "grade_percent": round(grade_fraction * 100.0, 2),
        "g_sin_theta_mps2": round(g_sin, 6),
        "net_decel_mps2": round(net_decel, 6),
        "reaction_distance_m": round(reaction_m, 6),
        "braking_distance_m": round(braking_m, 6) if braking_m is not None else None,
        "stopping_distance_m": round(stopping_m, 6) if stopping_m is not None else None,
        "usable_clearance_m": round(usable_clearance_m, 6),
        "clearance_margin_m": round(clearance_margin_m, 6) if clearance_margin_m is not None else None,
        "runaway": runaway,
        "response_time_exceeded": response_s > max_response_s,
        "passes_release_rule": passes,
        "required_brake_decel_mps2": round(req_brake_decel, 6) if req_brake_decel is not None else None,
        "required_friction_mu": round(req_mu, 6) if req_mu is not None else None,
        "odd_speed_cap_mps": round(odd_speed_cap_mps, 6),
        "speed_cap_triggered": speed_mps > odd_speed_cap_mps or not passes,
    }


def evaluate_fleet_stopping_matrix(oce_inputs: object | None = None) -> dict[str, object]:
    """Evaluate all fleet profiles on 15% downhill grade at baseline 3.0 m/s^2 TBD brake decel."""
    m_mass, m_roc, _ = _extract_oce_numeric_inputs(oce_inputs)
    profiles = build_fleet_stopping_profiles(oce_inputs)
    rows_by_profile: list[dict[str, object]] = []
    for prof in profiles:
        down15_3 = compute_stopping_envelope(
            speed_mps=float(prof["speed_mps"]),
            response_s=0.10,
            brake_decel_mps2=3.0,
            grade_fraction=0.15,
        )
        rows_by_profile.append({**prof, "down15_a3_0": down15_3})

    grade = 0.15
    sin_t = grade / math.hypot(1.0, grade)
    g_sin = GRAVITY_MPS2 * sin_t
    v0 = 0.80
    t_freewheel_from_rest_s = math.sqrt(2.0 * 1.20 / g_sin)
    t_freewheel_from_08_s = (-v0 + math.sqrt(v0 * v0 + 2.0 * g_sin * 1.20)) / g_sin
    v_at_120m_freewheel_mps = v0 + g_sin * t_freewheel_from_08_s
    loaded_mass_kg = m_mass + m_roc
    slope_force_kn = (loaded_mass_kg * g_sin) / 1000.0
    holding_brake_target_kn = slope_force_kn * 2.0

    safe_state_mechanics = {
        "source": "docs/terminology.md ('Safe state', 'Stored energy', 'Independent safety chain')",
        "epistemic_label": "simulated / TBD (DI-BRK-001 and IF-MEC-007 remain TBD)",
        "loaded_ctl01_mass_kg": loaded_mass_kg,
        "downhill_grade_fraction": grade,
        "downhill_accel_torque_off_mps2": round(g_sin, 4),
        "downhill_gravity_force_kn": round(slope_force_kn, 3),
        "modes": [
            {
                "mode": "torque_off_only",
                "safe_state_achieved": False,
                "freewheel_1_20m_from_rest_s": round(t_freewheel_from_rest_s, 3),
                "freewheel_1_20m_from_0_8mps_s": round(t_freewheel_from_08_s, 3),
                "impact_speed_at_1_20m_mps": round(v_at_120m_freewheel_mps, 3),
                "finding": (
                    "NOT A SAFE STATE on a 15% slope: removing inverter torque alone allows "
                    f"+{g_sin:.3f} m/s^2 downhill runaway acceleration, crossing the 1.20 m "
                    f"usable clearance in {t_freewheel_from_08_s:.2f} s at {v_at_120m_freewheel_mps:.2f} m/s."
                ),
            },
            {
                "mode": "hydraulic_deenergize_only",
                "safe_state_achieved": False,
                "suspended_load_kg": m_roc,
                "finding": (
                    "NOT A SAFE STATE with suspended loads: de-energizing pump/solenoids without "
                    "pilot-operated load-holding checks (IF-HYD-002) and positive mechanical arm "
                    f"supports (IF-MEC-007) leaves {m_roc:g} kg ROC exposed to valve creep or hose-burst drop."
                ),
            },
            {
                "mode": "independent_sf0_spring_brake_and_mechanical_hold",
                "safe_state_achieved": True,
                "min_holding_force_1x_kn": round(slope_force_kn, 3),
                "illustrative_2x_holding_target_kn": round(holding_brake_target_kn, 3),
                "required_oce_interfaces": ["IF-SAF-001", "IF-SAF-002", "IF-HV-002", "IF-HYD-002", "IF-MEC-007", "IF-SRV-001"],
                "finding": (
                    "CONCEPT SAFE-STATE TARGET: independent hardware protective chain (SF0) engages "
                    "spring-applied fail-safe braking (DI-BRK-001, >=2x slope gravity force = "
                    f"{holding_brake_target_kn:.2f} kN) plus hydraulic load-holding and positive "
                    "mechanical arm prop (IF-MEC-007) before any human entry or LOTO service."
                ),
            },
        ],
    }

    return {
        "epistemic_label": "simulated / TBD (DI-BRK-001 TBD; no measured stopping distance exists)",
        "usable_clearance_m": 1.20,
        "detection_zone_m": 1.35,
        "margin_m": 0.15,
        "max_response_s": 0.10,
        "fleet_profiles": rows_by_profile,
        "safe_state_mechanics": safe_state_mechanics,
    }


def run_t4_fault_injection_suite(oce_inputs: object | None = None) -> dict[str, object]:
    """Run 8 deterministic P-1 T4 fault-injection scenarios exercising SF0/SF1 & CY-23."""
    _, _, ctl01_speed_kmh = _extract_oce_numeric_inputs(oce_inputs)
    ctl01_manual_speed_mps = ctl01_speed_kmh / 3.6
    secret = b"acms-p1-t4-sim-secret-not-production"
    scenarios: list[dict[str, object]] = []

    def _run_gate_scenario(
        scenario_id: str,
        title: str,
        fault_class: str,
        acms_refs: list[str],
        oce_refs: list[str],
        steps: list[tuple[str, SF1StepInput]],
        *,
        config: SF1GateConfig | None = None,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object]:
        gate = OceSupervisoryGate(config)
        trace: list[dict[str, object]] = []
        for idx, (label, step_in) in enumerate(steps):
            out = gate.step(step_in)
            trace.append(
                {
                    "step": idx,
                    "label": label,
                    "input_summary": {
                        "telemetry_time_s": _json_safe_value(step_in.telemetry_time_s),
                        "heartbeat_age_s": _json_safe_value(step_in.heartbeat_age_s),
                        "localization_age_s": _json_safe_value(step_in.localization_age_s),
                        "x_m": _json_safe_value(step_in.x_m),
                        "y_m": _json_safe_value(step_in.y_m),
                        "tilt_deg": _json_safe_value(step_in.tilt_deg),
                        "proposed_linear_mps": _json_safe_value(step_in.proposed_linear_mps),
                        "proposed_yaw_rps": _json_safe_value(step_in.proposed_yaw_rps),
                        "estop": _json_safe_value(step_in.estop),
                        "protective_fault": _json_safe_value(step_in.protective_fault),
                        "human_pause": _json_safe_value(step_in.human_pause),
                        "manual_override": _json_safe_value(step_in.manual_override),
                        "arm_request": _json_safe_value(step_in.arm_request),
                        "reset_request": _json_safe_value(step_in.reset_request),
                    },
                    "output": out.as_dict(),
                }
            )
        fault_steps = [item for item in trace if item["output"]["state"] == "fault"]
        fail_closed_ok = bool(fault_steps) and all(
            item["output"]["linear_mps"] == 0.0 and item["output"]["yaw_rps"] == 0.0
            for item in fault_steps
        )
        reset_to_disabled_ok = trace[-1]["output"]["state"] == "disabled" and "RESET_COMPLETE" in trace[-1]["output"]["reasons"]
        return {
            "id": scenario_id,
            "title": title,
            "fault_class": fault_class,
            "acms_refs": acms_refs,
            "oce_refs": oce_refs,
            "epistemic_label": "simulated (P-1 T4 concept verification; not physical evidence)",
            "fail_closed_verified": fail_closed_ok,
            "reset_requires_zero_and_enters_disabled": reset_to_disabled_ok,
            "step_count": len(trace),
            "trace": trace,
            "physics_or_cyber_notes": extra or {},
        }

    scenarios.append(
        _run_gate_scenario(
            "T4-01",
            "Brake / holding-brake failure on 15% downhill grade (machine-level)",
            "brake_holding_failure",
            ["P-1 T4", "H-04", "RR-02"],
            ["DI-BRK-001", "IF-SAF-001", "IF-SAF-002", "IF-HV-002"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("nominal_crawl", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.50)),
                ("brake_pressure_loss_trip", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.50, protective_fault=True)),
                ("human_pause_cannot_downgrade_fault", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.0, human_pause=True)),
                ("nonzero_reset_rejected", SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.20, reset_request=True)),
                ("verified_chock_zero_reset", SF1StepInput(telemetry_time_s=0.5, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={
                "stop_comparison": compute_stopping_envelope(
                    speed_mps=0.50, response_s=0.10, brake_decel_mps2=1.0, grade_fraction=0.15
                ),
                "mitigation": "SF0 latches PROTECTIVE_FAULT; secondary spring brake / chock required before zero-command reset to disabled.",
            },
        )
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-02",
            "Runaway traction drive / encoder disagreement",
            "runaway_traction_encoder",
            ["P-1 T4", "H-03"],
            ["DI-DRV-001", "IF-HV-002", "IF-SAF-002", "IF-DAT-001"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("nominal_move", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.60)),
                ("encoder_runaway_sf0_trip", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.60, protective_fault=True, estop=True)),
                ("cause_cleared_remains_latched", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.40)),
                ("reset_while_nonzero_blocked", SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.10, reset_request=True)),
                ("manual_zero_reset_to_disabled", SF1StepInput(telemetry_time_s=0.5, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={"mitigation": "Dual-channel encoder plausibility trips SF0 inverter inhibit + mechanical brake; cause clearing never auto-resumes."},
        )
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-03",
            "Stuck-open hydraulic lift valve under 500 kg ROC (machine-level)",
            "stuck_open_hydraulic_valve",
            ["P-1 T4", "H-05", "RR-02"],
            ["DI-HYD-001", "DI-HYD-002", "IF-HYD-001", "IF-HYD-002", "IF-MEC-007", "IF-SAF-002"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("lift_hold_active", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.20)),
                ("valve_spool_stuck_open", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.20, protective_fault=True)),
                ("reset_blocked_while_valve_fault_active", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.0, protective_fault=True, reset_request=True)),
                ("prop_installed_and_zero_reset", SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={"mitigation": "Pump inverter inhibited (IF-HV-003), load-holding check retains cylinder, positive mechanical arm prop (IF-MEC-007) required before entry."},
        )
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-04",
            "60-minute cartridge bay shutter interlock / latch failure",
            "bay_shutter_interlock",
            ["P-1 T4", "H-06", "ACMS-G4A", "DD05-MOD-017"],
            ["IF-SAF-001"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("shutter_interlock_open_fault", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.30, protective_fault=True)),
                ("manual_override_preserves_fault", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.0, manual_override=True)),
                ("shutter_repaired_zero_reset", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={"mitigation": "Unlatched fire shutter opens SF0 interlock; bay task halted and flagged as ACMS-G4A fire-compartment failure."},
        )
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-05",
            "LFP BMS over-temperature / thermal runaway pre-alarm",
            "bms_thermal_fault",
            ["P-1 T4", "H-06", "DD02-CT-06", "P-1 T6"],
            ["DI-BAT-C001", "DI-THM-001", "IF-HV-001", "IF-SAF-002", "IF-THM-001"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("bms_thermal_trip_hv_open", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.40, protective_fault=True, estop=True)),
                ("remains_latched_after_alarm_drop", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.0)),
                ("inspected_zero_reset", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={"mitigation": "BMS opens HV contactors (IF-HV-001), latches SF0/SF1 fault, and triggers outward-vented 90-min containment."},
        )
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-06",
            "Dual-modality sensor blinding / invalid freshness telemetry (CY-10)",
            "sensor_blinding",
            ["P-1 T4", "CY-10", "RR-04", "ACMS-IF-036"],
            ["IF-DAT-001", "IF-SAF-001"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("exact_timeout_boundary_still_fresh", SF1StepInput(telemetry_time_s=0.1, heartbeat_age_s=0.50, localization_age_s=0.50, proposed_linear_mps=0.40)),
                ("dust_blinding_nan_localization", SF1StepInput(telemetry_time_s=0.2, localization_age_s=float("nan"), proposed_linear_mps=0.40)),
                ("still_latched_when_sensor_clears", SF1StepInput(telemetry_time_s=0.3, localization_age_s=0.05, proposed_linear_mps=0.40)),
                ("barrier_confirmed_zero_reset", SF1StepInput(telemetry_time_s=0.4, localization_age_s=0.05, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={"mitigation": "Non-finite blinded sensor latches INVALID_TELEMETRY without stale misclassification; zero silent degrade; barrier fallback required."},
        )
    )

    verifier = ControllerCommandVerifier(device_id="ctl-01-sim", shared_secret=secret, max_linear_mps=0.80, max_yaw_rps=0.80, max_payload_kg=500.0)
    base_perm = ControllerPermissives(
        monotonic_time_s=10.0,
        active_lease_id="LEASE-01",
        active_lease_expiry_s=12.0,
        active_epoch_id="EP2-001",
        health_ok=True,
        health_age_s=0.20,
        calibration_valid=True,
        calibration_expiry_s=1000.0,
        sf0_inhibit_active=False,
        sf1_state="armed",
    )
    valid_env = sign_command_envelope(
        shared_secret=secret,
        device_id="ctl-01-sim",
        lease_id="LEASE-01",
        lease_expiry_s=12.0,
        epoch_id="EP2-001",
        sequence=1,
        linear_mps=0.50,
        yaw_rps=0.0,
        payload_kg=250.0,
    )
    valid_verdict = verifier.verify(valid_env, base_perm)

    attacks = [
        ("unsigned_envelope", SignedCommandEnvelope("ctl-01-sim", "LEASE-01", 12.0, "EP2-001", 2, 0.50, 0.0, 0.0, "hostile", ""), base_perm),
        ("forged_wrong_key", sign_command_envelope(shared_secret=b"wrong-key", device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), base_perm),
        ("wrong_device_id", sign_command_envelope(shared_secret=secret, device_id="m2-crawler-02", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), base_perm),
        ("stale_epoch", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-OLD", sequence=2, linear_mps=0.50, yaw_rps=0.0), base_perm),
        ("expired_lease", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), replace(base_perm, monotonic_time_s=12.01)),
        ("replayed_sequence", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=1, linear_mps=0.50, yaw_rps=0.0), base_perm),
        ("overspeed_envelope", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=1.50, yaw_rps=0.0), base_perm),
        ("health_service_down", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), replace(base_perm, health_ok=False)),
        ("calibration_expired", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), replace(base_perm, calibration_expiry_s=5.0)),
        ("compromised_valid_sig_under_sf0_inhibit", sign_command_envelope(shared_secret=secret, device_id="ctl-01-sim", lease_id="LEASE-01", lease_expiry_s=12.0, epoch_id="EP2-001", sequence=2, linear_mps=0.50, yaw_rps=0.0), replace(base_perm, sf0_inhibit_active=True, sf1_state="fault")),
    ]
    attack_results = []
    for name, env, perm in attacks:
        verdict = verifier.verify(env, perm)
        attack_results.append({"case": name, **verdict.as_dict()})
    all_attacks_rejected = all(not item["accepted"] and item["command_linear_mps"] == 0.0 for item in attack_results)
    scenarios.append(
        {
            "id": "T4-07",
            "title": "Compromised planner & ACMS-IF-016 / CY-17 / CY-23 controller-side rejection",
            "fault_class": "compromised_planner_injection",
            "acms_refs": ["ACMS-IF-016", "CY-02", "CY-17", "CY-23", "H-03"],
            "oce_refs": ["IF-DAT-002", "IF-SAF-001", "DI-SAF-001"],
            "epistemic_label": "simulated (controller-side HMAC-SHA256 verification; not certified HSM)",
            "fail_closed_verified": valid_verdict.accepted and all_attacks_rejected,
            "reset_requires_zero_and_enters_disabled": None,
            "step_count": 1 + len(attack_results),
            "baseline_valid_envelope": valid_verdict.as_dict(),
            "attack_cases": attack_results,
            "physics_or_cyber_notes": {
                "total_attacks": len(attack_results),
                "rejected_attacks": sum(1 for item in attack_results if not item["accepted"]),
                "sequence_preserved_at": verifier.last_accepted_sequence,
                "mitigation": (
                    "Controller verifies HMAC-SHA256 signature, device binding, epoch, lease, "
                    "monotonic sequence, kinematic bounds, health, calibration, and local SF0/SF1 "
                    "permissives independently of the planner."
                ),
            },
        }
    )

    scenarios.append(
        _run_gate_scenario(
            "T4-08",
            "Person-in-zone detection inside 1.35 m zone (ACMS-IF-036 / H-08)",
            "person_in_zone_stop",
            ["P-1 T4", "ACMS-IF-036", "H-08"],
            ["IF-SAF-001", "IF-SAF-002", "DI-BRK-001"],
            [
                ("arm_zero_cmd", SF1StepInput(telemetry_time_s=0.0, arm_request=True)),
                ("approach_at_0_80mps", SF1StepInput(telemetry_time_s=0.1, proposed_linear_mps=0.80)),
                ("dual_modality_person_estop", SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=0.80, estop=True)),
                ("person_leaves_still_latched", SF1StepInput(telemetry_time_s=0.3, proposed_linear_mps=0.80)),
                ("human_confirmed_zero_reset", SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.0, reset_request=True)),
            ],
            extra={
                "ctl01_sim_0_8mps_15pct_a3": compute_stopping_envelope(
                    speed_mps=0.80, response_s=0.10, brake_decel_mps2=3.0, grade_fraction=0.15
                ),
                "ctl01_manual_1_67mps_15pct_a3": compute_stopping_envelope(
                    speed_mps=ctl01_manual_speed_mps, response_s=0.10, brake_decel_mps2=3.0, grade_fraction=0.15
                ),
                "mitigation": (
                    "Dual-modality person detection inside 1.35 m latches SF0/SF1 fault within "
                    f"<=0.10 s; manual speed ({ctl01_speed_kmh:g} km/h) remains capped by the ODD "
                    "stopping envelope before zero-command reset."
                ),
            },
        )
    )

    return {
        "epistemic_label": "simulated (P-1 T4 concept verification; evidence grade D asserted)",
        "scenario_count": len(scenarios),
        "all_fail_closed": all(s["fail_closed_verified"] for s in scenarios),
        "scenarios": scenarios,
    }


def run_pillar2_analysis(oce_inputs: object | None = None) -> dict[str, object]:
    """Execute complete Pillar 2 safety gate, stopping physics, and T4 suite."""
    stopping = evaluate_fleet_stopping_matrix(oce_inputs)
    t4_suite = run_t4_fault_injection_suite(oce_inputs)
    parity_ok = verify_supervisor_parity()
    return {
        "pillar": "pillar_2_safety_gate_and_t4_physics",
        "verdict": VERDICT,
        "evidence_boundary": EVIDENCE_BOUNDARY,
        "sf1_contract": {
            "states": list(SF1_STATES),
            "reason_codes": list(SF1_REASON_CODES),
            "state_count": len(SF1_STATES),
            "reason_code_count": len(SF1_REASON_CODES),
            "sf1_parity_verified": parity_ok,
            "source": "docs/autonomy.md + SafetySupervisor + firmware/ctl01/command_gate.hpp",
        },
        "fleet_stopping_and_safe_state": stopping,
        "t4_fault_injection_suite": t4_suite,
    }
