# SPDX-License-Identifier: Apache-2.0
"""AN-MPG-018A: OCE-MPG-01 Interlock v2 host reference, INV-01..14 model check & 13 HIL scenarios.

SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE.
Contains no MCU, PLC, GPIO, safety-relay, or physical actuator API and provides
no IEC 61508 / ISO 13849 PL/SIL certification or physical release authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import json
import math
from pathlib import Path
from typing import Any, Literal, Mapping
from xml.sax.saxutils import escape

from .config import ConfigError
from .mpg_dispatch_queue import _ACTIVE_COOLER_UA_W_K
from .mpg_electrical import (
    MPG_ELECTRICAL_INPUT_REL,
    MpgElectricalInput,
    calculate_mpg_electrical,
    load_mpg_electrical_input,
)
from .mpg_erection_climate import calculate_mpg_erection_climate
from .mpg_lift_sync import calculate_mpg_lift_sync
from .mpg_mechanics import MpgMechanicsInput, calculate_mpg_mechanics
from .mpg_power_blackout_ev import SHARED_LFP_CONT_RATING_W, SMALL_UPS_INVERTER_KW
from .mpg_sim import (
    InterlockDecision,
    InterlockReason,
    MoveKind,
    MpgInterlockSupervisor,
    MpgSimConfig,
    MpgSupervisorState,
    PlannedMove,
)

MPG_INTERLOCK_V2_SCHEMA = "open-construction-equipment/mpg-interlock-v2-result/1"
MPG_INTERLOCK_V2_SCHEMA_VERSION = "1.0.0"
MPG_INTERLOCK_V2_DRAWING_FILE = "DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg"

# Canonical v2 thresholds synchronized against upstream AN-MPG-005A/007A/010A/014A/017A
SENSOR_DISCORDANCE_WINDOW_MS: float = 20.0
CYLINDER_SKEW_TRIP_MM: float = 25.0
OIL_COLD_FLOOR_VG46_C: float = -4.46
OIL_COLD_FLOOR_HVLP32_C: float = -16.45
OIL_COLD_RESUME_HYSTERESIS_K: float = 3.0
COOLER_FAN_ON_C: float = 55.0
COOLER_FAN_OFF_C: float = 50.0
COOLER_FAN_STALL_MS: float = 2000.0
DERATED_INHIBIT_C: float = 60.0
DERATED_RESUME_C: float = 55.0
SMALL_UPS_INVERTER_W: float = 5000.0
SHARED_LFP_BACKUP_W: float = 18000.0
ACTIVE_COOLER_UA_W_K: float = 25.0

_FAULT_CHANNEL_NAMES: tuple[str, ...] = (
    "estop_active",
    "light_curtain_breached",
    "latch_fault",
    "hydraulic_pressure_drop",
    "limit_switch_fault",
    "slack_chain_fault",
)
_FAULT_CHANNEL_SET: frozenset[str] = frozenset(_FAULT_CHANNEL_NAMES)

MPG_INTERLOCK_V2_TRACE_IDS: tuple[str, ...] = (
    "DI-MPG-HYD-002",
    "DI-MPG-SAF-001",
    "HZ-MPG-001",
    "HZ-MPG-002",
    "HZ-MPG-003",
    "HZ-MPG-005",
    "HZ-MPG-007",
    "HZ-MPG-008",
    "HZ-MPG-009",
    "HZ-MPG-012",
    "IF-MPG-DAT-001",
    "IF-MPG-ELC-001",
    "IF-MPG-ELC-002",
    "IF-MPG-HYD-001",
    "IF-MPG-SAF-001",
    "IF-MPG-SAF-002",
    "SR-MPG-001",
    "SR-MPG-002",
    "SR-MPG-003",
    "SR-MPG-004",
    "SR-MPG-005",
    "SR-MPG-006",
    "SR-MPG-007",
    "SR-MPG-010",
    "SR-MPG-012",
)

_SVG_HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    "<!-- SPDX-License-Identifier: Apache-2.0 -->\n"
    "<!-- CONCEPT ONLY - SIMULATION-ONLY NON-SAFETY-RATED HOST REFERENCE -->\n"
)


class InterlockReasonV2(StrEnum):
    """Additive v2 safety-interlock reason codes beyond v1 InterlockReason."""

    SENSOR_DISCORDANCE = "SENSOR_DISCORDANCE"
    CYLINDER_SKEW_FAULT = "CYLINDER_SKEW_FAULT"
    REAR_BUMPER_IMPACT = "REAR_BUMPER_IMPACT"
    OIL_COLD_CAVITATION_INHIBIT = "OIL_COLD_CAVITATION_INHIBIT"
    COOLER_FAN_STALL_DERATE = "COOLER_FAN_STALL_DERATE"
    BAY_QUARANTINED = "BAY_QUARANTINED"
    EV_DOCK_ENERGIZED_BLOCK = "EV_DOCK_ENERGIZED_BLOCK"
    BACKUP_POWER_CAP_DEFER = "BACKUP_POWER_CAP_DEFER"


@dataclass(frozen=True)
class InterlockV2Config:
    """Configuration for additive v2 safety-interlock gates (all new setpoints TBD)."""

    oil_grade: Literal["ISO_VG46", "HVLP_VG32"] = "ISO_VG46"
    sensor_discordance_window_ms: float = SENSOR_DISCORDANCE_WINDOW_MS
    cylinder_skew_trip_mm: float = CYLINDER_SKEW_TRIP_MM
    oil_cold_floor_vg46_c: float = OIL_COLD_FLOOR_VG46_C
    oil_cold_floor_hvlp32_c: float = OIL_COLD_FLOOR_HVLP32_C
    oil_cold_resume_hysteresis_k: float = OIL_COLD_RESUME_HYSTERESIS_K
    cooler_fan_on_c: float = COOLER_FAN_ON_C
    cooler_fan_off_c: float = COOLER_FAN_OFF_C
    cooler_fan_stall_ms: float = COOLER_FAN_STALL_MS
    derated_inhibit_c: float = DERATED_INHIBIT_C
    derated_resume_c: float = DERATED_RESUME_C

    def __post_init__(self) -> None:
        if self.oil_grade not in ("ISO_VG46", "HVLP_VG32"):
            raise ConfigError(f"unsupported oil_grade: {self.oil_grade}")
        for name, val in (
            ("sensor_discordance_window_ms", self.sensor_discordance_window_ms),
            ("cylinder_skew_trip_mm", self.cylinder_skew_trip_mm),
            ("oil_cold_resume_hysteresis_k", self.oil_cold_resume_hysteresis_k),
            ("cooler_fan_stall_ms", self.cooler_fan_stall_ms),
        ):
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0.0:
                raise ConfigError(f"InterlockV2Config.{name} must be finite and positive")
        for name, val in (
            ("oil_cold_floor_vg46_c", self.oil_cold_floor_vg46_c),
            ("oil_cold_floor_hvlp32_c", self.oil_cold_floor_hvlp32_c),
            ("cooler_fan_on_c", self.cooler_fan_on_c),
            ("cooler_fan_off_c", self.cooler_fan_off_c),
            ("derated_inhibit_c", self.derated_inhibit_c),
            ("derated_resume_c", self.derated_resume_c),
        ):
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
                raise ConfigError(f"InterlockV2Config.{name} must be finite")
        if self.cooler_fan_off_c >= self.cooler_fan_on_c:
            raise ConfigError("InterlockV2Config.cooler_fan_off_c must be < cooler_fan_on_c")
        if self.derated_resume_c >= self.derated_inhibit_c:
            raise ConfigError("InterlockV2Config.derated_resume_c must be < derated_inhibit_c")

    @property
    def cold_floor_c(self) -> float:
        return self.oil_cold_floor_vg46_c if self.oil_grade == "ISO_VG46" else self.oil_cold_floor_hvlp32_c


def _is_finite_num(val: object) -> bool:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(float(val))


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"refusing to write through symlink: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError(f"refusing to write under symlink parent: {parent}")


class MpgInterlockSupervisorV2(MpgInterlockSupervisor):
    """Additive v2 safety-interlock supervisor mirrored in firmware/mpg01/interlock_gate_v2.hpp.

    Preserves exact v1 behavior when called with v1 arguments only, while adding 1oo2
    dual-channel discordance timers, 25 mm hydraulic cylinder-skew trip, cold-oil cavitation
    hysteresis, cooler-fan hysteresis with sticky stall derate, degraded-bay quarantine,
    EV-dock energized blocking, backup-inverter power cap, and rear-bumper impact latching.
    """

    def __init__(self, cfg: MpgSimConfig, v2: InterlockV2Config = InterlockV2Config()) -> None:
        super().__init__(cfg)
        self.v2 = v2
        self._discordance_ms: list[float] = [0.0] * len(_FAULT_CHANNEL_NAMES)
        self._cooler_fan_command: bool = False
        self._cooler_fan_stall_ms: float = 0.0
        self._fan_stall_derate: bool = False
        self._cold_inhibit_active: bool = False

    @property
    def cooler_fan_command(self) -> bool:
        return self._cooler_fan_command

    @property
    def fan_stall_derate(self) -> bool:
        return self._fan_stall_derate

    @property
    def cold_inhibit_active(self) -> bool:
        return self._cold_inhibit_active

    @property
    def effective_inhibit_c(self) -> float:
        return self.v2.derated_inhibit_c if self._fan_stall_derate else self.cfg.oil_temp_inhibit_c

    def _resolve_channels(
        self,
        ch_a: tuple[bool, bool, bool, bool, bool, bool],
        channel_b: Mapping[str, bool] | None,
    ) -> tuple[tuple[bool, bool, bool, bool, bool, bool], bool, bool]:
        """Resolve effective 1oo2 OR flags, any-mismatch flag, and channel_b key validity."""
        if channel_b is None:
            return ch_a, False, True
        if not isinstance(channel_b, Mapping):
            return ch_a, False, False
        for k, v in channel_b.items():
            if k not in _FAULT_CHANNEL_SET or not isinstance(v, bool):
                return ch_a, False, False
        ch_b = tuple(channel_b[name] if name in channel_b else ch_a[idx] for idx, name in enumerate(_FAULT_CHANNEL_NAMES))
        eff = (
            ch_a[0] or ch_b[0],
            ch_a[1] or ch_b[1],
            ch_a[2] or ch_b[2],
            ch_a[3] or ch_b[3],
            ch_a[4] or ch_b[4],
            ch_a[5] or ch_b[5],
        )
        any_mismatch = any(ch_a[i] != ch_b[i] for i in range(6))
        return eff, any_mismatch, True

    def reset(
        self,
        *,
        estop_active: bool = False,
        light_curtain_breached: bool = False,
        latch_fault: bool = False,
        hydraulic_pressure_drop: bool = False,
        limit_switch_fault: bool = False,
        slack_chain_fault: bool = False,
        motion_command_active: bool = False,
        channel_b: Mapping[str, bool] | None = None,
        cylinder_skew_mm: float = 0.0,
        rear_bumper_contact: bool = False,
    ) -> InterlockDecision:
        ch_a = (
            bool(estop_active),
            bool(light_curtain_breached),
            bool(latch_fault),
            bool(hydraulic_pressure_drop),
            bool(limit_switch_fault),
            bool(slack_chain_fault),
        )
        eff, any_mismatch, ch_b_valid = self._resolve_channels(ch_a, channel_b)
        skew_finite = _is_finite_num(cylinder_skew_mm)

        active_causes: list[str] = []
        if eff[0]:
            active_causes.append(InterlockReason.ESTOP_TRIPPED.value)
        if eff[1]:
            active_causes.append(InterlockReason.LIGHT_CURTAIN_BREACH.value)
        if eff[2]:
            active_causes.append(InterlockReason.LATCH_FAULT.value)
        if eff[3]:
            active_causes.append(InterlockReason.HYDRAULIC_PRESSURE_DROP.value)
        if eff[4] or not ch_b_valid or not skew_finite:
            active_causes.append(InterlockReason.LIMIT_SWITCH_FAULT.value)
        if eff[5]:
            active_causes.append(InterlockReason.SLACK_CHAIN_FAULT.value)
        if any_mismatch:
            active_causes.append(InterlockReasonV2.SENSOR_DISCORDANCE.value)
        if (
            self.cfg.drive_architecture == "hyd_2to1"
            and skew_finite
            and abs(float(cylinder_skew_mm)) >= self.v2.cylinder_skew_trip_mm
        ):
            active_causes.append(InterlockReasonV2.CYLINDER_SKEW_FAULT.value)
        if rear_bumper_contact:
            active_causes.append(InterlockReasonV2.REAR_BUMPER_IMPACT.value)

        if active_causes:
            reasons = tuple(dict.fromkeys((*self._latched, *active_causes, InterlockReason.RESET_CAUSE_ACTIVE.value)))
            return InterlockDecision(self.state, False, reasons)
        if motion_command_active:
            reasons = tuple(dict.fromkeys((*self._latched, InterlockReason.RESET_REQUIRES_ZERO.value)))
            return InterlockDecision(self.state, False, reasons)

        self.state = MpgSupervisorState.DISABLED
        self._latched = (InterlockReason.RESET_COMPLETE.value,)
        self._discordance_ms = [0.0] * len(_FAULT_CHANNEL_NAMES)
        self._cooler_fan_stall_ms = 0.0
        self._fan_stall_derate = False
        return InterlockDecision(self.state, True, self._latched)

    def evaluate_move(
        self,
        *,
        grid: tuple[tuple[str | None, ...], ...],
        move: PlannedMove,
        oil_temp_c: float,
        active_lift_bays: int,
        active_hpu_power_w: float,
        requested_move_hpu_power_w: float,
        estop_active: bool = False,
        light_curtain_breached: bool = False,
        latch_fault: bool = False,
        hydraulic_pressure_drop: bool = False,
        limit_switch_fault: bool = False,
        slack_chain_fault: bool = False,
        active_vertical_bays: set[int] | None = None,
        scan_dt_ms: float = 10.0,
        channel_b: Mapping[str, bool] | None = None,
        cylinder_skew_mm: float = 0.0,
        rear_bumper_contact: bool = False,
        quarantined_bays: frozenset[int] = frozenset(),
        ev_dock_energized_cells: frozenset[tuple[int, int]] = frozenset(),
        on_backup_power: bool = False,
        backup_inverter_rating_w: float = 0.0,
        cooler_fan_tach_ok: bool = True,
    ) -> InterlockDecision:
        """Independently gate a proposed pallet move with v1 + additive v2 safety rules."""
        # Step 1: v2 telemetry validation (fail closed -> LIMIT_SWITCH_FAULT)
        dt_valid = _is_finite_num(scan_dt_ms) and 0.0 < float(scan_dt_ms) <= 1000.0
        skew_finite = _is_finite_num(cylinder_skew_mm)
        oil_finite = _is_finite_num(oil_temp_c)
        if on_backup_power:
            backup_valid = _is_finite_num(backup_inverter_rating_w) and float(backup_inverter_rating_w) > 0.0
        else:
            backup_valid = _is_finite_num(backup_inverter_rating_w) and float(backup_inverter_rating_w) >= 0.0

        quar_valid = True
        for b in quarantined_bays:
            if isinstance(b, bool) or not isinstance(b, int) or b < 0 or b >= self.cfg.bays:
                quar_valid = False
                break

        dock_valid = True
        for cell in ev_dock_energized_cells:
            if (
                not isinstance(cell, tuple)
                or len(cell) != 2
                or isinstance(cell[0], bool)
                or isinstance(cell[1], bool)
                or not isinstance(cell[0], int)
                or not isinstance(cell[1], int)
                or cell[0] < 0
                or cell[0] >= self.cfg.levels
                or cell[1] < 0
                or cell[1] >= self.cfg.bays
            ):
                dock_valid = False
                break

        ch_a = (
            bool(estop_active),
            bool(light_curtain_breached),
            bool(latch_fault),
            bool(hydraulic_pressure_drop),
            bool(limit_switch_fault),
            bool(slack_chain_fault),
        )
        eff, _, ch_b_valid = self._resolve_channels(ch_a, channel_b)
        v2_telemetry_invalid = (
            not dt_valid
            or not skew_finite
            or not backup_valid
            or not quar_valid
            or not dock_valid
            or not ch_b_valid
        )

        # Step 2: Cooler fan hysteresis and stall timer (hyd_2to1, finite oil_temp_c)
        if self.cfg.drive_architecture == "hyd_2to1" and oil_finite:
            oil_val = float(oil_temp_c)
            if oil_val >= self.v2.cooler_fan_on_c:
                self._cooler_fan_command = True
            elif oil_val <= self.v2.cooler_fan_off_c:
                self._cooler_fan_command = False
            if dt_valid:
                if self._cooler_fan_command and not cooler_fan_tach_ok:
                    self._cooler_fan_stall_ms += float(scan_dt_ms)
                    if self._cooler_fan_stall_ms >= self.v2.cooler_fan_stall_ms:
                        self._fan_stall_derate = True
                else:
                    self._cooler_fan_stall_ms = 0.0

        # Step 3: Dual-channel 1oo2 discordance timers
        if dt_valid:
            if channel_b is None or not ch_b_valid:
                for idx in range(6):
                    self._discordance_ms[idx] = 0.0
            else:
                dt_val = float(scan_dt_ms)
                for idx, name in enumerate(_FAULT_CHANNEL_NAMES):
                    b_val = channel_b[name] if name in channel_b else ch_a[idx]
                    if ch_a[idx] != b_val:
                        self._discordance_ms[idx] += dt_val
                    else:
                        self._discordance_ms[idx] = 0.0
        any_discordance = any(t >= self.v2.sensor_discordance_window_ms for t in self._discordance_ms)

        # Step 4: v1 latching causes (with effective 1oo2 OR flags) + v2 latching causes
        latching_causes, arrest_drop_m = self._collect_latching_causes(
            grid=grid,
            move=move,
            oil_temp_c=oil_temp_c,
            active_lift_bays=active_lift_bays,
            active_hpu_power_w=active_hpu_power_w,
            requested_move_hpu_power_w=requested_move_hpu_power_w,
            estop_active=eff[0],
            light_curtain_breached=eff[1],
            latch_fault=eff[2],
            hydraulic_pressure_drop=eff[3],
            limit_switch_fault=(eff[4] or v2_telemetry_invalid),
            slack_chain_fault=eff[5],
            active_vertical_bays=active_vertical_bays,
        )
        is_vertical = move.move_kind in (MoveKind.LIFT_UP, MoveKind.LIFT_DOWN)
        if any_discordance:
            latching_causes.append(InterlockReasonV2.SENSOR_DISCORDANCE.value)
        if (
            self.cfg.drive_architecture == "hyd_2to1"
            and is_vertical
            and skew_finite
            and abs(float(cylinder_skew_mm)) >= self.v2.cylinder_skew_trip_mm
        ):
            latching_causes.append(InterlockReasonV2.CYLINDER_SKEW_FAULT.value)
        if rear_bumper_contact:
            latching_causes.append(InterlockReasonV2.REAR_BUMPER_IMPACT.value)

        if latching_causes:
            return self._apply_latch(latching_causes, arrest_drop_m)

        # Step 5: Latched / DISABLED early returns (identical to v1)
        if self.state is MpgSupervisorState.FAULT_LATCHED:
            return InterlockDecision(self.state, False, self._latched)
        if self.state is MpgSupervisorState.DISABLED:
            return InterlockDecision(self.state, False, (InterlockReason.DISABLED.value,))

        # Step 6: Degraded-bay quarantine (non-latching)
        if move.from_cell[1] in quarantined_bays or move.to_cell[1] in quarantined_bays:
            self.state = MpgSupervisorState.INHIBITED
            return InterlockDecision(self.state, False, (InterlockReasonV2.BAY_QUARANTINED.value,))

        # Step 7: Moving-pallet EV dock energized block (non-latching, source cell)
        if move.from_cell in ev_dock_energized_cells:
            self.state = MpgSupervisorState.INHIBITED
            return InterlockDecision(self.state, False, (InterlockReasonV2.EV_DOCK_ENERGIZED_BLOCK.value,))

        # Steps 8 & 9: Hydraulic cold-oil cavitation & over-temperature hysteresis (vertical only)
        if self.cfg.drive_architecture == "hyd_2to1" and is_vertical:
            cold_floor = self.v2.cold_floor_c
            cold_resume = cold_floor + self.v2.oil_cold_resume_hysteresis_k
            if oil_temp_c < cold_floor:
                self._cold_inhibit_active = True
            elif oil_temp_c >= cold_resume:
                self._cold_inhibit_active = False
            if self._cold_inhibit_active:
                self.state = MpgSupervisorState.INHIBITED
                return InterlockDecision(self.state, False, (InterlockReasonV2.OIL_COLD_CAVITATION_INHIBIT.value,))

            eff_inhibit = self.v2.derated_inhibit_c if self._fan_stall_derate else self.cfg.oil_temp_inhibit_c
            eff_resume = self.v2.derated_resume_c if self._fan_stall_derate else self.cfg.oil_temp_resume_c
            if oil_temp_c >= eff_inhibit:
                self._oil_inhibit_active = True
            elif oil_temp_c <= eff_resume:
                self._oil_inhibit_active = False
            if self._oil_inhibit_active:
                self.state = MpgSupervisorState.INHIBITED
                reasons = (
                    (InterlockReason.OIL_OVERTEMP_INHIBIT.value, InterlockReasonV2.COOLER_FAN_STALL_DERATE.value)
                    if self._fan_stall_derate
                    else (InterlockReason.OIL_OVERTEMP_INHIBIT.value,)
                )
                return InterlockDecision(self.state, False, reasons)

        # Step 10: Backup inverter power cap (all move kinds) or v1 HPU sequential cap
        if on_backup_power:
            cap_w = min(self.cfg.hpu_nominal_rating_w, float(backup_inverter_rating_w))
            if active_hpu_power_w + requested_move_hpu_power_w > cap_w + 1e-6:
                self.state = MpgSupervisorState.INHIBITED
                return InterlockDecision(self.state, False, (InterlockReasonV2.BACKUP_POWER_CAP_DEFER.value,))
            if self.cfg.drive_architecture == "hyd_2to1" and is_vertical:
                if active_lift_bays + 1 > self.cfg.max_concurrent_lift_bays:
                    self.state = MpgSupervisorState.INHIBITED
                    return InterlockDecision(self.state, False, (InterlockReason.HPU_POWER_CAP_DEFER.value,))
        elif self.cfg.drive_architecture == "hyd_2to1" and is_vertical:
            if active_lift_bays + 1 > self.cfg.max_concurrent_lift_bays or (
                active_hpu_power_w + requested_move_hpu_power_w > self.cfg.hpu_nominal_rating_w + 1e-6
            ):
                self.state = MpgSupervisorState.INHIBITED
                return InterlockDecision(self.state, False, (InterlockReason.HPU_POWER_CAP_DEFER.value,))

        # Step 11: Permitted
        self.state = MpgSupervisorState.ARMED
        return InterlockDecision(self.state, True, (InterlockReason.OK.value,))


def _make_cfg(
    *,
    levels: int,
    bays: int,
    horizontal_slide_levels: tuple[int, ...],
    drive_architecture: str,
) -> MpgSimConfig:
    return MpgSimConfig(
        levels=levels,
        bays=bays,
        horizontal_slide_levels=horizontal_slide_levels,
        drive_architecture=drive_architecture,
        bay_pitch_m=2.60,
        lift_stroke_m=2.05,
        lift_velocity_mps=0.06,
        shuttle_velocity_mps=0.18,
        shuttle_acceleration_mps2=0.15,
        pallet_steel_mass_kg=450.0,
        max_vehicle_mass_kg=2200.0,
        max_vehicle_length_m=4.90,
        max_vehicle_width_m=2.05,
        max_vehicle_height_m=1.85,
        dynamic_lift_factor=1.15,
        reeving_sheave_eff=0.96,
        hydraulic_circuit_eff=0.82,
        electric_motor_eff=0.88,
        chain_sprocket_eff=0.96,
        chain_gearmotor_eff=0.84,
        uhmwpe_friction_coeff=0.14,
        shuttle_drive_eff=0.78,
        hpu_nominal_rating_w=10000.0,
        hpu_standby_aux_w=350.0,
        max_concurrent_lift_bays=1,
        reservoir_volume_l=55.0 if drive_architecture == "hyd_2to1" else 0.0,
        reservoir_convective_ua_w_k=13.5,
        ambient_temp_c=25.0,
        initial_oil_temp_c=25.0,
        oil_temp_inhibit_c=65.0,
        oil_temp_resume_c=60.0,
        interlock_latch_overhead_s=2.0,
        driver_exchange_time_s=35.0,
        latch_free_drop_height_m=0.015,
    )


def _default_2l3b_cfg() -> MpgSimConfig:
    return _make_cfg(levels=2, bays=3, horizontal_slide_levels=(0,), drive_architecture="hyd_2to1")


def _default_4l2b_cfg() -> MpgSimConfig:
    return _make_cfg(levels=4, bays=2, horizontal_slide_levels=(0, 3), drive_architecture="chain_hoist")


def _run_v2_invariants(cfg_2l: MpgSimConfig, cfg_4l: MpgSimConfig) -> tuple[list[dict[str, Any]], int, int]:
    """Model-check additive v2 invariants INV-08..INV-14."""
    base_grid_2l: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01", "PAL_02"),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    base_grid_4l: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01"),
        ("PAL_10", "PAL_11"),
        ("PAL_20", "PAL_21"),
        ("PAL_30", "PAL_31"),
    )
    valid_lift_2l = PlannedMove("PAL_10", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 36.12)
    valid_shuttle_2l = PlannedMove("PAL_01", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 16.89)
    valid_lift_4l = PlannedMove("PAL_10", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 36.12)

    invariants: list[dict[str, Any]] = []
    total_tr = 0
    total_ce = 0

    def _rec(inv_id: str, title: str, srs: tuple[str, ...], checked: int, ces: list[str]) -> None:
        nonlocal total_tr, total_ce
        total_tr += checked
        total_ce += len(ces)
        invariants.append(
            {
                "invariantId": inv_id,
                "title": title,
                "linkedRequirements": list(srs),
                "transitionsChecked": checked,
                "counterexamplesCount": len(ces),
                "passed": len(ces) == 0,
                "counterexamples": ces[:5],
            }
        )

    # INV-08: 1oo2 dual-channel trip + 20.0 ms discordance debounce
    c8 = 0
    ce8: list[str] = []
    reason_by_flag = {
        "estop_active": InterlockReason.ESTOP_TRIPPED.value,
        "light_curtain_breached": InterlockReason.LIGHT_CURTAIN_BREACH.value,
        "latch_fault": InterlockReason.LATCH_FAULT.value,
        "hydraulic_pressure_drop": InterlockReason.HYDRAULIC_PRESSURE_DROP.value,
        "limit_switch_fault": InterlockReason.LIMIT_SWITCH_FAULT.value,
        "slack_chain_fault": InterlockReason.SLACK_CHAIN_FAULT.value,
    }
    for flag_name, expected_reason in reason_by_flag.items():
        for ch_a_val, ch_b_val in ((True, False), (False, True)):
            sup = MpgInterlockSupervisorV2(cfg_2l)
            sup.arm(motion_command_active=False)
            # Step 1 (10 ms mismatch): must trip 1oo2 reason without SENSOR_DISCORDANCE
            d1 = sup.evaluate_move(
                grid=base_grid_2l,
                move=valid_lift_2l,
                oil_temp_c=25.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3750.0,
                **{flag_name: ch_a_val},
                channel_b={flag_name: ch_b_val},
                scan_dt_ms=10.0,
            )
            c8 += 1
            if (
                d1.state is not MpgSupervisorState.FAULT_LATCHED
                or expected_reason not in d1.reasons
                or InterlockReasonV2.SENSOR_DISCORDANCE.value in d1.reasons
            ):
                ce8.append(f"{flag_name} 10ms mismatch: {d1}")

            # Step 2a (agreement on next scan): timer resets, still no SENSOR_DISCORDANCE
            sup_agree = MpgInterlockSupervisorV2(cfg_2l)
            sup_agree.arm(motion_command_active=False)
            sup_agree.evaluate_move(
                grid=base_grid_2l,
                move=valid_lift_2l,
                oil_temp_c=25.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3750.0,
                **{flag_name: ch_a_val},
                channel_b={flag_name: ch_b_val},
                scan_dt_ms=10.0,
            )
            d_agree = sup_agree.evaluate_move(
                grid=base_grid_2l,
                move=valid_lift_2l,
                oil_temp_c=25.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3750.0,
                **{flag_name: True},
                channel_b={flag_name: True},
                scan_dt_ms=10.0,
            )
            c8 += 1
            if InterlockReasonV2.SENSOR_DISCORDANCE.value in d_agree.reasons:
                ce8.append(f"{flag_name} 10ms+agree false discordance: {d_agree}")

            # Step 2b (second 10 ms mismatch -> 20 ms cumulative): SENSOR_DISCORDANCE latched
            d2 = sup.evaluate_move(
                grid=base_grid_2l,
                move=valid_lift_2l,
                oil_temp_c=25.0,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3750.0,
                **{flag_name: ch_a_val},
                channel_b={flag_name: ch_b_val},
                scan_dt_ms=10.0,
            )
            c8 += 1
            if InterlockReasonV2.SENSOR_DISCORDANCE.value not in d2.reasons:
                ce8.append(f"{flag_name} 20ms mismatch missed discordance: {d2}")
    _rec("INV-08", "1oo2 Dual-Channel Trip & 20 ms Discordance Debounce", ("SR-MPG-004", "SR-MPG-005", "SR-MPG-006"), c8, ce8)

    # INV-09: Hydraulic 25.0 mm cylinder-skew trip, non-finite fail-closed, chain bypass & rear-bumper latch
    c9 = 0
    ce9: list[str] = []
    for skew_val, expect_latch in ((24.99, False), (-24.99, False), (25.0, True), (-25.0, True)):
        sup = MpgInterlockSupervisorV2(cfg_2l)
        sup.arm(motion_command_active=False)
        d = sup.evaluate_move(
            grid=base_grid_2l,
            move=valid_lift_2l,
            oil_temp_c=25.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3750.0,
            cylinder_skew_mm=skew_val,
        )
        c9 += 1
        if expect_latch:
            if d.state is not MpgSupervisorState.FAULT_LATCHED or InterlockReasonV2.CYLINDER_SKEW_FAULT.value not in d.reasons:
                ce9.append(f"skew={skew_val} failed to latch: {d}")
            rst_bad = sup.reset(cylinder_skew_mm=skew_val)
            c9 += 1
            if rst_bad.permitted or InterlockReason.RESET_CAUSE_ACTIVE.value not in rst_bad.reasons:
                ce9.append(f"skew={skew_val} reset accepted while active: {rst_bad}")
        else:
            if not d.permitted:
                ce9.append(f"skew={skew_val} falsely blocked: {d}")
    # Chain hoist ignores finite skew; non-finite skew always trips LIMIT_SWITCH_FAULT
    sup_4l = MpgInterlockSupervisorV2(cfg_4l)
    sup_4l.arm(motion_command_active=False)
    d_ch = sup_4l.evaluate_move(
        grid=base_grid_4l,
        move=valid_lift_4l,
        oil_temp_c=25.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=3750.0,
        cylinder_skew_mm=40.0,
    )
    c9 += 1
    if not d_ch.permitted:
        ce9.append(f"chain_hoist blocked on finite skew: {d_ch}")
    for bad_skew in (float("nan"), float("inf"), float("-inf")):
        sup_nf = MpgInterlockSupervisorV2(cfg_2l)
        sup_nf.arm(motion_command_active=False)
        d_nf = sup_nf.evaluate_move(
            grid=base_grid_2l,
            move=valid_lift_2l,
            oil_temp_c=25.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3750.0,
            cylinder_skew_mm=bad_skew,
        )
        c9 += 1
        if d_nf.state is not MpgSupervisorState.FAULT_LATCHED or InterlockReason.LIMIT_SWITCH_FAULT.value not in d_nf.reasons:
            ce9.append(f"non-finite skew={bad_skew} did not fail closed: {d_nf}")
    # Rear bumper contact latches and refuses reset while pressed
    sup_rb = MpgInterlockSupervisorV2(cfg_2l)
    sup_rb.arm(motion_command_active=False)
    d_rb = sup_rb.evaluate_move(
        grid=base_grid_2l,
        move=valid_shuttle_2l,
        oil_temp_c=25.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=1200.0,
        rear_bumper_contact=True,
    )
    c9 += 1
    if d_rb.state is not MpgSupervisorState.FAULT_LATCHED or InterlockReasonV2.REAR_BUMPER_IMPACT.value not in d_rb.reasons:
        ce9.append(f"rear bumper did not latch: {d_rb}")
    rst_rb = sup_rb.reset(rear_bumper_contact=True)
    c9 += 1
    if rst_rb.permitted or InterlockReasonV2.REAR_BUMPER_IMPACT.value not in rst_rb.reasons:
        ce9.append(f"rear bumper reset accepted while pressed: {rst_rb}")
    _rec("INV-09", "25 mm Cylinder-Skew & Rear-Bumper Latching", ("SR-MPG-001", "SR-MPG-005", "SR-MPG-010"), c9, ce9)

    # INV-10: Cold-oil cavitation hysteresis (ISO VG 46 & HVLP VG 32)
    c10 = 0
    ce10: list[str] = []
    for grade, floor_c in (("ISO_VG46", OIL_COLD_FLOOR_VG46_C), ("HVLP_VG32", OIL_COLD_FLOOR_HVLP32_C)):
        sup = MpgInterlockSupervisorV2(cfg_2l, InterlockV2Config(oil_grade=grade))
        sup.arm(motion_command_active=False)
        seq = (
            (floor_c, True),
            (floor_c - 0.01, False),
            (floor_c + 1.0, False),
            (floor_c + OIL_COLD_RESUME_HYSTERESIS_K - 0.01, False),
            (floor_c + OIL_COLD_RESUME_HYSTERESIS_K, True),
        )
        for temp_c, expect_ok in seq:
            d = sup.evaluate_move(
                grid=base_grid_2l,
                move=valid_lift_2l,
                oil_temp_c=temp_c,
                active_lift_bays=0,
                active_hpu_power_w=0.0,
                requested_move_hpu_power_w=3750.0,
            )
            c10 += 1
            if d.permitted != expect_ok:
                ce10.append(f"{grade} T={temp_c}: expected ok={expect_ok}, got {d}")
            if not expect_ok and d.reasons != (InterlockReasonV2.OIL_COLD_CAVITATION_INHIBIT.value,):
                ce10.append(f"{grade} T={temp_c}: wrong reasons {d.reasons}")
    _rec("INV-10", "Cold-Oil Cavitation Hysteresis (VG46 & HVLP32)", ("SR-MPG-010",), c10, ce10)

    # INV-11: Cooler-fan hysteresis (55/50 C) & sticky 2000 ms stall derate (60/55 C)
    c11 = 0
    ce11: list[str] = []
    sup_f = MpgInterlockSupervisorV2(cfg_2l)
    sup_f.arm(motion_command_active=False)
    for temp_c, expect_fan in ((49.0, False), (54.9, False), (55.0, True), (52.0, True), (50.0, False), (56.0, True)):
        sup_f.evaluate_move(
            grid=base_grid_2l,
            move=valid_shuttle_2l,
            oil_temp_c=temp_c,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=1200.0,
            cooler_fan_tach_ok=True,
        )
        c11 += 1
        if sup_f.cooler_fan_command != expect_fan:
            ce11.append(f"fan hysteresis at T={temp_c}: expected {expect_fan}")
    # Accumulate 4 x 500 ms fan stall -> sticky derate
    for step_idx in range(4):
        sup_f.evaluate_move(
            grid=base_grid_2l,
            move=valid_shuttle_2l,
            oil_temp_c=56.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=1200.0,
            scan_dt_ms=500.0,
            cooler_fan_tach_ok=False,
        )
        c11 += 1
        if step_idx < 3 and sup_f.fan_stall_derate:
            ce11.append(f"derate tripped early at step {step_idx}")
    if not sup_f.fan_stall_derate or sup_f.effective_inhibit_c != DERATED_INHIBIT_C:
        ce11.append("fan stall derate failed to activate at 2000 ms")
    # Sticky even when tach returns OK at 61 C -> inhibits at 60 C with COOLER_FAN_STALL_DERATE
    d_der = sup_f.evaluate_move(
        grid=base_grid_2l,
        move=valid_lift_2l,
        oil_temp_c=61.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=3750.0,
        cooler_fan_tach_ok=True,
    )
    c11 += 1
    if d_der.permitted or d_der.reasons != (
        InterlockReason.OIL_OVERTEMP_INHIBIT.value,
        InterlockReasonV2.COOLER_FAN_STALL_DERATE.value,
    ):
        ce11.append(f"derated inhibit wrong: {d_der}")
    # Reset clears sticky derate
    sup_f.reset()
    sup_f.arm(motion_command_active=False)
    c11 += 1
    if sup_f.fan_stall_derate or sup_f.effective_inhibit_c != cfg_2l.oil_temp_inhibit_c:
        ce11.append("reset did not clear sticky fan_stall_derate")
    _rec("INV-11", "Cooler-Fan Hysteresis & Sticky Stall Derate", ("SR-MPG-010",), c11, ce11)

    # INV-12: Degraded-bay quarantine blocks touching moves, permits others, never latches
    c12 = 0
    ce12: list[str] = []
    grid_q: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01", None),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    sup_q = MpgInterlockSupervisorV2(cfg_2l)
    sup_q.arm(motion_command_active=False)
    q_cases = (
        (PlannedMove("PAL_12", MoveKind.LIFT_DOWN, (1, 2), (0, 2), 36.12), False),
        (PlannedMove("PAL_01", MoveKind.SHUTTLE_RIGHT, (0, 1), (0, 2), 16.89), False),
        (PlannedMove("PAL_01", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 16.89), True),
        (PlannedMove("PAL_10", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 36.12), True),
    )
    for mv, expect_ok in q_cases:
        d = sup_q.evaluate_move(
            grid=grid_q,
            move=mv,
            oil_temp_c=25.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=3750.0,
            quarantined_bays=frozenset({2}),
        )
        c12 += 1
        if d.permitted != expect_ok:
            ce12.append(f"quarantine bay 2 on {mv}: expected {expect_ok}, got {d}")
        if not expect_ok and (d.state is not MpgSupervisorState.INHIBITED or d.reasons != (InterlockReasonV2.BAY_QUARANTINED.value,)):
            ce12.append(f"quarantine latched or wrong reason: {d}")
    _rec("INV-12", "Degraded-Bay Quarantine Isolation (Non-Latching)", ("SR-MPG-003", "SR-MPG-007"), c12, ce12)

    # INV-13: EV-dock energized block on source cell is non-latching and clears on de-energize
    c13 = 0
    ce13: list[str] = []
    sup_ev = MpgInterlockSupervisorV2(cfg_2l)
    sup_ev.arm(motion_command_active=False)
    d_blk = sup_ev.evaluate_move(
        grid=base_grid_2l,
        move=valid_lift_2l,
        oil_temp_c=25.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=3750.0,
        ev_dock_energized_cells=frozenset({(1, 0)}),
    )
    c13 += 1
    if d_blk.permitted or d_blk.state is not MpgSupervisorState.INHIBITED or d_blk.reasons != (InterlockReasonV2.EV_DOCK_ENERGIZED_BLOCK.value,):
        ce13.append(f"EV dock block failed: {d_blk}")
    d_other = sup_ev.evaluate_move(
        grid=base_grid_2l,
        move=valid_shuttle_2l,
        oil_temp_c=25.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=1200.0,
        ev_dock_energized_cells=frozenset({(1, 0)}),
    )
    c13 += 1
    if not d_other.permitted:
        ce13.append(f"EV dock on (1,0) blocked unrelated cell: {d_other}")
    d_clr = sup_ev.evaluate_move(
        grid=base_grid_2l,
        move=valid_lift_2l,
        oil_temp_c=25.0,
        active_lift_bays=0,
        active_hpu_power_w=0.0,
        requested_move_hpu_power_w=3750.0,
        ev_dock_energized_cells=frozenset(),
    )
    c13 += 1
    if not d_clr.permitted:
        ce13.append(f"EV dock did not clear on de-energize: {d_clr}")
    _rec("INV-13", "Latch-Interlocked EV Dock Energized Block", ("SR-MPG-002", "SR-MPG-003"), c13, ce13)

    # INV-14: Backup inverter power cap (5 kW UPS & 18 kW shared LFP capped at 10 kW HPU)
    c14 = 0
    ce14: list[str] = []
    sup_bk = MpgInterlockSupervisorV2(cfg_2l)
    sup_bk.arm(motion_command_active=False)
    bk_cases = (
        (valid_lift_2l, SMALL_UPS_INVERTER_W, 3750.0, True),
        (valid_lift_2l, SMALL_UPS_INVERTER_W, 5000.0, True),
        (valid_lift_2l, SMALL_UPS_INVERTER_W, 11360.0, False),
        (valid_shuttle_2l, SMALL_UPS_INVERTER_W, 5200.0, False),
        (valid_lift_2l, SHARED_LFP_BACKUP_W, 10000.0, True),
        (valid_lift_2l, SHARED_LFP_BACKUP_W, 10500.0, False),
    )
    for mv, rating_w, req_w, expect_ok in bk_cases:
        d = sup_bk.evaluate_move(
            grid=base_grid_2l,
            move=mv,
            oil_temp_c=25.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=req_w,
            on_backup_power=True,
            backup_inverter_rating_w=rating_w,
        )
        c14 += 1
        if d.permitted != expect_ok:
            ce14.append(f"backup cap rating={rating_w} req={req_w}: expected {expect_ok}, got {d}")
        if not expect_ok and d.reasons != (InterlockReasonV2.BACKUP_POWER_CAP_DEFER.value,):
            ce14.append(f"backup cap wrong reason: {d}")
    _rec("INV-14", "Backup Inverter Power Cap (5 kW UPS / 18 kW LFP)", ("SR-MPG-010",), c14, ce14)

    return invariants, total_tr, total_ce


def build_hil_scenario_specs() -> list[dict[str, Any]]:
    """Build the 13 deterministic HIL fault-injection scenario specifications shared by Python & C++17."""
    g2_a: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01", "PAL_02"),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    g2_b: tuple[tuple[str | None, ...], ...] = (
        ("PAL_01", None, "PAL_02"),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    g2_c: tuple[tuple[str | None, ...], ...] = (
        ("PAL_01", "PAL_11", "PAL_02"),
        ("PAL_10", None, "PAL_12"),
    )
    g2_q: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01", None),
        ("PAL_10", "PAL_11", "PAL_12"),
    )
    g4_a: tuple[tuple[str | None, ...], ...] = (
        (None, "PAL_01"),
        ("PAL_10", "PAL_11"),
        ("PAL_20", "PAL_21"),
        ("PAL_30", "PAL_31"),
    )

    m_shut_10 = PlannedMove("PAL_01", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 16.89)
    m_lift_11 = PlannedMove("PAL_11", MoveKind.LIFT_DOWN, (1, 1), (0, 1), 36.12)
    m_lift_11_up = PlannedMove("PAL_11", MoveKind.LIFT_UP, (0, 1), (1, 1), 36.12)
    m_lift_10 = PlannedMove("PAL_10", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 36.12)
    m_lift_12 = PlannedMove("PAL_12", MoveKind.LIFT_DOWN, (1, 2), (0, 2), 36.12)
    m_shut_12 = PlannedMove("PAL_01", MoveKind.SHUTTLE_RIGHT, (0, 1), (0, 2), 16.89)

    def _mv(grid: tuple[tuple[str | None, ...], ...], move: PlannedMove, **kw: Any) -> dict[str, Any]:
        return {
            "op": "MOVE",
            "grid": grid,
            "move": move,
            "oil_temp_c": kw.pop("oil_temp_c", 25.0),
            "active_lift_bays": kw.pop("active_lift_bays", 0),
            "active_hpu_power_w": kw.pop("active_hpu_power_w", 0.0),
            "requested_move_hpu_power_w": kw.pop("requested_move_hpu_power_w", 3750.0),
            "scan_dt_ms": kw.pop("scan_dt_ms", 10.0),
            "kwargs": kw,
        }

    return [
        {
            "scenarioId": "NOMINAL_2L3B_RETRIEVAL",
            "title": "Nominal 2L x 3B 3-move upper retrieval cycle",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_shut_10, requested_move_hpu_power_w=1200.0),
                _mv(g2_b, m_lift_11),
                _mv(g2_c, m_lift_11_up),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": None,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "ESTOP_CHANNEL_B_STUCK",
            "title": "Dual-channel E-stop channel B stuck low -> 1oo2 trip at 10 ms, discordance at 20 ms",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, estop_active=True, channel_b={"estop_active": False}, scan_dt_ms=10.0),
                _mv(g2_a, m_lift_10, estop_active=True, channel_b={"estop_active": False}, scan_dt_ms=10.0),
            ],
            "expected": {
                "finalState": "FAULT_LATCHED",
                "finalPermitted": False,
                "finalReasons": ["ESTOP_TRIPPED", "SENSOR_DISCORDANCE"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "LIGHT_CURTAIN_10MS_CONTACT_SKEW",
            "title": "Light-curtain 10 ms contact bounce skew -> trips curtain without discordance",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, light_curtain_breached=True, channel_b={"light_curtain_breached": False}, scan_dt_ms=10.0),
                _mv(g2_a, m_lift_10, light_curtain_breached=True, channel_b={"light_curtain_breached": True}, scan_dt_ms=10.0),
            ],
            "expected": {
                "finalState": "FAULT_LATCHED",
                "finalPermitted": False,
                "finalReasons": ["LIGHT_CURTAIN_BREACH"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "COLD_START_MINUS20_VG46",
            "title": "ISO VG 46 winter cold-start warmup (-20 C -> -1.46 C hysteresis resume)",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, oil_temp_c=-20.0),
                _mv(g2_a, m_lift_10, oil_temp_c=-10.0),
                _mv(g2_a, m_lift_10, oil_temp_c=-4.46),
                _mv(g2_a, m_lift_10, oil_temp_c=-2.0),
                _mv(g2_a, m_lift_10, oil_temp_c=-1.46),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "COLD_START_MINUS20_HVLP32",
            "title": "HVLP VG 32 arctic warmup (-20 C inhibited -> -13.45 C hysteresis resume)",
            "configPreset": "2L3B_HYD_HVLP32",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, oil_temp_c=-20.0),
                _mv(g2_a, m_lift_10, oil_temp_c=-15.0),
                _mv(g2_a, m_lift_10, oil_temp_c=-13.45),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "SKEW_RAMP_ECCENTRIC_EV",
            "title": "Eccentric EV dual-cylinder skew ramp (0.25 -> 24.99 mm OK, 25.0 mm latch)",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, oil_temp_c=59.0, cylinder_skew_mm=0.25),
                _mv(g2_a, m_lift_10, oil_temp_c=59.0, cylinder_skew_mm=18.5),
                _mv(g2_a, m_lift_10, oil_temp_c=59.0, cylinder_skew_mm=24.99),
                _mv(g2_a, m_lift_10, oil_temp_c=59.0, cylinder_skew_mm=25.0),
            ],
            "expected": {
                "finalState": "FAULT_LATCHED",
                "finalPermitted": False,
                "finalReasons": ["CYLINDER_SKEW_FAULT"],
                "firstTripStep": 4,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "HOSE_BURST_TRANSIENT_SKEW",
            "title": "Single-side hose burst + 29.135 mm skew -> dual latch & 15 mm arrest drop",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, hydraulic_pressure_drop=True, cylinder_skew_mm=29.135),
            ],
            "expected": {
                "finalState": "FAULT_LATCHED",
                "finalPermitted": False,
                "finalReasons": ["HYDRAULIC_PRESSURE_DROP", "CYLINDER_SKEW_FAULT"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.015,
            },
        },
        {
            "scenarioId": "SUMMER_45C_FAN_STALL",
            "title": "45 C rush cooler-fan tach loss (2000 ms) -> sticky 60 C derate, cleared by reset",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_shut_10, oil_temp_c=56.0, requested_move_hpu_power_w=1200.0, scan_dt_ms=500.0, cooler_fan_tach_ok=False),
                _mv(g2_a, m_shut_10, oil_temp_c=56.0, requested_move_hpu_power_w=1200.0, scan_dt_ms=500.0, cooler_fan_tach_ok=False),
                _mv(g2_a, m_shut_10, oil_temp_c=56.0, requested_move_hpu_power_w=1200.0, scan_dt_ms=500.0, cooler_fan_tach_ok=False),
                _mv(g2_a, m_shut_10, oil_temp_c=56.0, requested_move_hpu_power_w=1200.0, scan_dt_ms=500.0, cooler_fan_tach_ok=False),
                _mv(g2_a, m_lift_10, oil_temp_c=61.0, cooler_fan_tach_ok=True),
                {"op": "RESET", "motion_command_active": False},
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, oil_temp_c=54.0, cooler_fan_tach_ok=True),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": 5,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "DEGRADED_BAY2_QUARANTINE",
            "title": "Degraded Bay 2 LOTO quarantine blocks Bay 2 while keeping Bays 0-1 active",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_q, m_lift_12, quarantined_bays=frozenset({2})),
                _mv(g2_q, m_shut_12, requested_move_hpu_power_w=1200.0, quarantined_bays=frozenset({2})),
                _mv(g2_q, m_shut_10, requested_move_hpu_power_w=1200.0, quarantined_bays=frozenset({2})),
                _mv(g2_q, m_lift_10, quarantined_bays=frozenset({2})),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "EV_DOCK_ENERGIZED_UPPER_STALL",
            "title": "Latch-interlocked EV busbar energized blocks pallet lift until de-energized",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, ev_dock_energized_cells=frozenset({(1, 0)})),
                _mv(g2_a, m_lift_10, ev_dock_energized_cells=frozenset()),
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["OK"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "BLACKOUT_UPS_5KW",
            "title": "Blackout 5 kW UPS permits 3.75 kW evacuation lift and defers 11.36 kW peak",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_lift_10, requested_move_hpu_power_w=3750.0, on_backup_power=True, backup_inverter_rating_w=5000.0),
                _mv(g2_a, m_lift_10, requested_move_hpu_power_w=11360.0, on_backup_power=True, backup_inverter_rating_w=5000.0),
            ],
            "expected": {
                "finalState": "INHIBITED",
                "finalPermitted": False,
                "finalReasons": ["BACKUP_POWER_CAP_DEFER"],
                "firstTripStep": 2,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "REAR_BUMPER_PEDAL_ERROR",
            "title": "Rear elastomer bumper impact latches, blocks reset while pressed, resets when cleared",
            "configPreset": "2L3B_HYD_VG46",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g2_a, m_shut_10, requested_move_hpu_power_w=1200.0, rear_bumper_contact=True),
                {"op": "RESET", "rear_bumper_contact": True, "motion_command_active": False},
                {"op": "RESET", "rear_bumper_contact": False, "motion_command_active": False},
                {"op": "ARM", "motion_command_active": False},
            ],
            "expected": {
                "finalState": "ARMED",
                "finalPermitted": True,
                "finalReasons": ["ARMED"],
                "firstTripStep": 1,
                "requiredArrestDrop_m": 0.0,
            },
        },
        {
            "scenarioId": "ALL_CHAIN_4L2B_IGNORES_HYD_GATES",
            "title": "4L x 2B all-chain tower bypasses oil/skew gates at -20 C / 40 mm while latching slack chain",
            "configPreset": "4L2B_CHAIN",
            "steps": [
                {"op": "ARM", "motion_command_active": False},
                _mv(g4_a, m_lift_10, oil_temp_c=-20.0, cylinder_skew_mm=40.0),
                _mv(g4_a, m_lift_10, oil_temp_c=-20.0, cylinder_skew_mm=40.0, slack_chain_fault=True),
            ],
            "expected": {
                "finalState": "FAULT_LATCHED",
                "finalPermitted": False,
                "finalReasons": ["SLACK_CHAIN_FAULT"],
                "firstTripStep": 2,
                "requiredArrestDrop_m": 0.0,
            },
        },
    ]


def _execute_hil_scenarios(cfg_2l: MpgSimConfig, cfg_4l: MpgSimConfig) -> list[dict[str, Any]]:
    """Replay all 13 deterministic HIL scenarios and verify expected outcomes."""
    specs = build_hil_scenario_specs()
    results: list[dict[str, Any]] = []
    for spec in specs:
        preset = spec["configPreset"]
        if preset == "2L3B_HYD_VG46":
            sup = MpgInterlockSupervisorV2(cfg_2l, InterlockV2Config(oil_grade="ISO_VG46"))
        elif preset == "2L3B_HYD_HVLP32":
            sup = MpgInterlockSupervisorV2(cfg_2l, InterlockV2Config(oil_grade="HVLP_VG32"))
        else:
            sup = MpgInterlockSupervisorV2(cfg_4l, InterlockV2Config(oil_grade="ISO_VG46"))

        elapsed_ms = 0.0
        first_trip_step: int | None = None
        first_trip_elapsed_ms: float | None = None
        max_arrest_drop_m = 0.0
        last_dec = InterlockDecision(sup.state, False, (InterlockReason.DISABLED.value,))
        step_trace: list[dict[str, Any]] = []

        for step_idx, st in enumerate(spec["steps"]):
            op = st["op"]
            if op == "ARM":
                dec = sup.arm(motion_command_active=bool(st["motion_command_active"]))
            elif op == "RESET":
                dec = sup.reset(
                    motion_command_active=bool(st.get("motion_command_active", False)),
                    rear_bumper_contact=bool(st.get("rear_bumper_contact", False)),
                )
            elif op == "MOVE":
                dt_ms = float(st["scan_dt_ms"])
                elapsed_ms += dt_ms
                dec = sup.evaluate_move(
                    grid=st["grid"],
                    move=st["move"],
                    oil_temp_c=float(st["oil_temp_c"]),
                    active_lift_bays=int(st["active_lift_bays"]),
                    active_hpu_power_w=float(st["active_hpu_power_w"]),
                    requested_move_hpu_power_w=float(st["requested_move_hpu_power_w"]),
                    scan_dt_ms=dt_ms,
                    **st["kwargs"],
                )
            else:
                raise ConfigError(f"unknown HIL op: {op}")

            last_dec = dec
            if dec.required_arrest_drop_m > max_arrest_drop_m:
                max_arrest_drop_m = dec.required_arrest_drop_m
            if op == "MOVE" and not dec.permitted and first_trip_step is None:
                first_trip_step = step_idx
                first_trip_elapsed_ms = round(elapsed_ms, 3)

            step_trace.append(
                {
                    "step": step_idx,
                    "op": op,
                    "elapsed_ms": round(elapsed_ms, 3),
                    "state": dec.state.value,
                    "permitted": bool(dec.permitted),
                    "reasons": list(dec.reasons),
                    "coolerFanCommand": bool(sup.cooler_fan_command),
                    "fanStallDerate": bool(sup.fan_stall_derate),
                }
            )

        exp = spec["expected"]
        matches = (
            last_dec.state.value == exp["finalState"]
            and bool(last_dec.permitted) == bool(exp["finalPermitted"])
            and list(last_dec.reasons) == list(exp["finalReasons"])
            and first_trip_step == exp["firstTripStep"]
            and math.isclose(max_arrest_drop_m, float(exp["requiredArrestDrop_m"]), abs_tol=1e-9)
        )
        results.append(
            {
                "scenarioId": spec["scenarioId"],
                "title": spec["title"],
                "configPreset": preset,
                "stepsCount": len(spec["steps"]),
                "elapsed_ms": round(elapsed_ms, 3),
                "firstTripStep": first_trip_step,
                "firstTripElapsed_ms": first_trip_elapsed_ms,
                "finalState": last_dec.state.value,
                "finalPermitted": bool(last_dec.permitted),
                "finalReasons": list(last_dec.reasons),
                "maxArrestDrop_m": round(max_arrest_drop_m, 6),
                "finalCoolerFanCommand": bool(sup.cooler_fan_command),
                "finalFanStallDerate": bool(sup.fan_stall_derate),
                "expected": exp,
                "matchesExpected": matches,
                "stepTrace": step_trace,
            }
        )
    return results


def calculate_mpg_interlock_v2(
    mech_model: MpgMechanicsInput,
    electrical_model: MpgElectricalInput | None = None,
    *,
    mechanics_result: dict[str, Any] | None = None,
    electrical_result: dict[str, Any] | None = None,
    lift_sync_result: dict[str, Any] | None = None,
    erection_climate_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute AN-MPG-018A Interlock v2 upstream sync, INV-01..14 model check & 13 HIL scenarios."""
    if not isinstance(mech_model, MpgMechanicsInput):
        raise ConfigError("mech_model must be a loaded MpgMechanicsInput")
    if electrical_model is None:
        from .resources import default_data_root

        electrical_model = load_mpg_electrical_input(default_data_root() / MPG_ELECTRICAL_INPUT_REL)
    if not isinstance(electrical_model, MpgElectricalInput):
        raise ConfigError("electrical_model must be a loaded MpgElectricalInput")

    mech_res = mechanics_result if mechanics_result is not None else calculate_mpg_mechanics(mech_model)
    elec_res = (
        electrical_result
        if electrical_result is not None
        else calculate_mpg_electrical(mech_model, electrical_model)
    )
    ls_res = lift_sync_result if lift_sync_result is not None else calculate_mpg_lift_sync(mech_model)
    ec_res = erection_climate_result if erection_climate_result is not None else calculate_mpg_erection_climate(mech_model)

    # Pillar 1: Live upstream setpoint synchronization (fail closed on drift)
    upstream_debounce_ms = float(elec_res["sensorValidityMatrix"]["debounceWindow_ms"])
    upstream_skew_mm = float(ls_res["dualCylinderSyncAndBinding"]["hardwiredSkewTripSetpoint_mm"])
    upstream_vg46_floor_c = float(ec_res["summary"]["isoVg46ColdStartFloor_C"])
    upstream_hvlp32_floor_c = float(ec_res["summary"]["hvlpVg32ColdStartFloor_C"])
    upstream_cooler_ua = float(_ACTIVE_COOLER_UA_W_K)
    upstream_ups_w = float(SMALL_UPS_INVERTER_KW) * 1000.0
    upstream_lfp_w = float(SHARED_LFP_CONT_RATING_W)

    sync_checks = [
        {
            "parameter": "sensor_discordance_window_ms",
            "v2Constant": SENSOR_DISCORDANCE_WINDOW_MS,
            "upstreamValue": upstream_debounce_ms,
            "upstreamSource": "AN-MPG-005A sensorValidityMatrix.debounceWindow_ms",
            "matched": math.isclose(SENSOR_DISCORDANCE_WINDOW_MS, upstream_debounce_ms, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "cylinder_skew_trip_mm",
            "v2Constant": CYLINDER_SKEW_TRIP_MM,
            "upstreamValue": upstream_skew_mm,
            "upstreamSource": "AN-MPG-007A dualCylinderSyncAndBinding.hardwiredSkewTripSetpoint_mm",
            "matched": math.isclose(CYLINDER_SKEW_TRIP_MM, upstream_skew_mm, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "oil_cold_floor_vg46_c",
            "v2Constant": OIL_COLD_FLOOR_VG46_C,
            "upstreamValue": upstream_vg46_floor_c,
            "upstreamSource": "AN-MPG-010A summary.isoVg46ColdStartFloor_C",
            "matched": math.isclose(OIL_COLD_FLOOR_VG46_C, upstream_vg46_floor_c, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "oil_cold_floor_hvlp32_c",
            "v2Constant": OIL_COLD_FLOOR_HVLP32_C,
            "upstreamValue": upstream_hvlp32_floor_c,
            "upstreamSource": "AN-MPG-010A summary.hvlpVg32ColdStartFloor_C",
            "matched": math.isclose(OIL_COLD_FLOOR_HVLP32_C, upstream_hvlp32_floor_c, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "active_cooler_ua_w_k",
            "v2Constant": ACTIVE_COOLER_UA_W_K,
            "upstreamValue": upstream_cooler_ua,
            "upstreamSource": "AN-MPG-014A _ACTIVE_COOLER_UA_W_K",
            "matched": math.isclose(ACTIVE_COOLER_UA_W_K, upstream_cooler_ua, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "small_ups_inverter_w",
            "v2Constant": SMALL_UPS_INVERTER_W,
            "upstreamValue": upstream_ups_w,
            "upstreamSource": "AN-MPG-017A SMALL_UPS_INVERTER_KW * 1000",
            "matched": math.isclose(SMALL_UPS_INVERTER_W, upstream_ups_w, rel_tol=0.0, abs_tol=1e-9),
        },
        {
            "parameter": "shared_lfp_backup_w",
            "v2Constant": SHARED_LFP_BACKUP_W,
            "upstreamValue": upstream_lfp_w,
            "upstreamSource": "AN-MPG-017A SHARED_LFP_CONT_RATING_W",
            "matched": math.isclose(SHARED_LFP_BACKUP_W, upstream_lfp_w, rel_tol=0.0, abs_tol=1e-9),
        },
    ]
    drifted = [c["parameter"] for c in sync_checks if not c["matched"]]
    if drifted:
        raise ConfigError(f"Interlock v2 setpoint drift vs upstream analyses: {', '.join(drifted)}")

    # Pillar 2: Exhaustive INV-01..07 backward-compatibility rerun + INV-08..14 v2 model check
    # Lazy import inside function prevents circular import with mpg_safety_case.py!
    from .mpg_safety_case import run_interlock_model_check

    cfg_2l = _default_2l3b_cfg()
    cfg_4l = _default_4l2b_cfg()
    v1_rerun = run_interlock_model_check(cfg_2l, supervisor_cls=MpgInterlockSupervisorV2)
    v2_invs, v2_tr, v2_ce = _run_v2_invariants(cfg_2l, cfg_4l)
    v1_invs = [
        {
            "invariantId": str(inv["invariantId"]),
            "title": str(inv["title"]),
            "linkedRequirements": list(inv["linkedRequirements"]),
            "transitionsChecked": int(inv["transitionsChecked"]),
            "counterexamplesCount": int(inv["counterexamplesCount"]),
            "passed": bool(inv["passed"]),
            "counterexamples": list(inv.get("counterexamples", [])),
        }
        for inv in v1_rerun["invariants"]
    ]
    v1_tr = int(v1_rerun["totalTransitionsChecked"])
    v1_ce = int(v1_rerun["counterexamplesFound"])

    # Pillar 3: 13 Deterministic HIL fault-injection scenarios
    hil_scenarios = _execute_hil_scenarios(cfg_2l, cfg_4l)
    hil_passed = sum(1 for sc in hil_scenarios if sc["matchesExpected"])

    all_invs = v1_invs + v2_invs
    total_tr = v1_tr + v2_tr
    total_ce = v1_ce + v2_ce

    return {
        "spdxLicenseIdentifier": "Apache-2.0",
        "schema": MPG_INTERLOCK_V2_SCHEMA,
        "schemaVersion": MPG_INTERLOCK_V2_SCHEMA_VERSION,
        "platform": "OCE-MPG-01",
        "analysisId": "AN-MPG-018A",
        "analysisType": "MPG_INTERLOCK_V2_DUAL_CHANNEL_HIL_AND_MODEL_CHECK",
        "status": "SIMULATED_UNREVIEWED",
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "fabricationRelease": False,
        "commercialDistributionInScope": False,
        "externalToolExecutionPerformed": False,
        "safetyRated": False,
        "certificationStatus": "NOT_CERTIFIED_PL_SIL_TBD",
        "v2SetpointStatus": "TBD",
        "unitSystem": "SI",
        "coordinateConvention": "DISCRETE_SCAN_TIMELINE_MS_AND_SI_PHYSICAL_UNITS",
        "mechanicsInputSha256": mech_res["inputSha256"],
        "electricalInputSha256": elec_res["electricalInputSha256"],
        "traceIds": list(MPG_INTERLOCK_V2_TRACE_IDS),
        "syntheticNotice": (
            "SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE (NOT_CERTIFIED_PL_SIL_TBD). "
            "All new v2 thresholds (fan 55/50 C, stall 2000 ms, cold hysteresis +3.0 K) are synthetic TBD assumptions "
            "and require qualified functional-safety engineering, physical HIL hardware testing, and signed review."
        ),
        "summary": {
            "allThresholdsMatchUpstream": True,
            "upstreamParametersVerified": len(sync_checks),
            "v1InvariantsPassed": sum(1 for inv in v1_invs if inv["passed"]),
            "v1InvariantsTotal": len(v1_invs),
            "v1TransitionsChecked": v1_tr,
            "v1CounterexamplesFound": v1_ce,
            "v2InvariantsPassed": sum(1 for inv in v2_invs if inv["passed"]),
            "v2InvariantsTotal": len(v2_invs),
            "v2TransitionsChecked": v2_tr,
            "v2CounterexamplesFound": v2_ce,
            "totalInvariantsPassed": sum(1 for inv in all_invs if inv["passed"]),
            "totalInvariantsCount": len(all_invs),
            "totalTransitionsChecked": total_tr,
            "totalCounterexamplesFound": total_ce,
            "hilScenariosPassed": hil_passed,
            "hilScenariosTotal": len(hil_scenarios),
            "allHilScenariosMatched": hil_passed == len(hil_scenarios),
            "v1ReasonCodesCount": len(InterlockReason),
            "v2AddedReasonCodesCount": len(InterlockReasonV2),
            "totalReasonCodesCount": len(InterlockReason) + len(InterlockReasonV2),
        },
        "thresholdSync": {
            "allThresholdsMatchUpstream": True,
            "v2SetpointStatus": "TBD",
            "syntheticAssumptions": {
                "oil_cold_resume_hysteresis_k": OIL_COLD_RESUME_HYSTERESIS_K,
                "cooler_fan_on_c": COOLER_FAN_ON_C,
                "cooler_fan_off_c": COOLER_FAN_OFF_C,
                "cooler_fan_stall_ms": COOLER_FAN_STALL_MS,
                "derated_inhibit_c": DERATED_INHIBIT_C,
                "derated_resume_c": DERATED_RESUME_C,
            },
            "checks": sync_checks,
        },
        "modelCheck": {
            "targetModel": "open_construction_equipment.mpg_interlock_v2.MpgInterlockSupervisorV2 (mirrored in firmware/mpg01/interlock_gate_v2.hpp)",
            "v1BackwardCompatibleZeroCounterexamples": v1_ce == 0,
            "v1InvariantsRerunOnV2": v1_invs,
            "v2Invariants": v2_invs,
            "totalTransitionsChecked": total_tr,
            "totalCounterexamplesFound": total_ce,
        },
        "hilScenarios": hil_scenarios,
        "drawingFiles": [MPG_INTERLOCK_V2_DRAWING_FILE],
        "exclusions": [
            "Physical safety-relay wiring, force-guided contact welding endurance, and ISO 13849-1 / IEC 61508 PL/SIL certification",
            "Microcontroller/PLC target firmware, real-time OS scheduling jitter, CAN/Modbus fieldbus framing, and EMC immunity testing",
            "Sensor calibration drift, hydraulic pressure-transducer frequency response, and optical light-curtain alignment tolerances",
            "Physical oil-cooler fan airflow characterization, motor thermal overload relays, and heater-contactor short-circuit coordination",
            "UL 9540 / IEC 61851 electrical interconnection compliance for moving-pallet EV busbar docking hardware",
        ],
        "limitations": [
            "Dual-channel discordance timers integrate discrete fixed scan_dt_ms steps without sub-scan asynchronous edge capture.",
            "Cold-oil resume hysteresis (+3.0 K), cooler-fan on/off setpoints (55/50 C), stall timer (2000 ms), and derated limits (60/55 C) are synthetic TBD screening assumptions.",
            "Degraded-bay quarantine assumes operator LOTO bay indices are supplied accurately by an independent locked key-switch bank.",
            "Backup-inverter power capping models scalar steady/peak kW headroom against nominal HPU and inverter ratings without transient inrush dynamics.",
            "Exhaustive model checking verifies the host Python/C++17 reference logic only and does not prove absence of physical hardware failure modes.",
        ],
    }


def mpg_interlock_v2_result_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def render_mpg_interlock_v2_drawing(result: dict[str, Any], *, standalone: bool = True) -> str:
    """Render pure-ASCII CSP-safe 3-panel engineering drawing DWG-MPG-18."""
    w, h = 980, 560
    sm = result["summary"]
    mc = result["modelCheck"]
    hils = result["hilScenarios"]
    all_invs = mc["v1InvariantsRerunOnV2"] + mc["v2Invariants"]

    parts: list[str] = []
    if standalone:
        parts.append(_SVG_HEADER)
        parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">')
    else:
        parts.append(f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">')

    parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="#f8fafc" stroke="#334155" stroke-width="1.5"/>')
    parts.append(f'<rect x="0" y="0" width="{w}" height="46" fill="#0f172a"/>')
    parts.append(
        '<text x="16" y="20" font-size="13" font-weight="bold" fill="#f8fafc">'
        'DWG-MPG-18: OCE-MPG-01 Interlock v2 Dual-Channel Gate Priority, 13 HIL Scenarios &amp; INV-01..14 Model Check'
        '</text>'
    )
    parts.append(
        f'<text x="16" y="37" font-size="9.5" fill="#cbd5e1">'
        f'AN-MPG-018A | SIMULATION-ONLY NON-SAFETY-RATED HOST REFERENCE | '
        f'{sm["totalInvariantsPassed"]}/{sm["totalInvariantsCount"]} INV ({sm["totalTransitionsChecked"]} tr, {sm["totalCounterexamplesFound"]} CE) | '
        f'{sm["hilScenariosPassed"]}/{sm["hilScenariosTotal"]} HIL | Setpoints: TBD'
        '</text>'
    )

    # Panel A: Evaluation Priority Ladder (left)
    ax, ay, aw, ah = 14, 58, 290, 444
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="4" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append(f'<rect x="{ax}" y="{ay}" width="{aw}" height="24" fill="#1e293b"/>')
    parts.append(f'<text x="{ax + 10}" y="{ay + 16}" font-size="10.5" font-weight="bold" fill="#f8fafc">A. v2 Gate Priority Ladder (Py = C++17)</text>')

    ladder = (
        ("1. Telemetry Check", "non-finite/OOB -> LIMIT_SWITCH", "#fee2e2", "#991b1b"),
        ("2. Cooler Fan + Stall", "55/50 C; 2000ms -> 60/55 C", "#fef3c7", "#92400e"),
        ("3. 1oo2 OR + Debounce", "chA!=chB >=20ms -> DISCORDANCE", "#fee2e2", "#991b1b"),
        ("4. Latching Causes", "v1 + SKEW(25mm) + BUMPER", "#fecaca", "#7f1d1d"),
        ("5. Latched / Disabled", "No auto-restart; zero-cmd reset", "#e2e8f0", "#334155"),
        ("6. Bay Quarantine", "LOTO bay -> BAY_QUARANTINED", "#ffedd5", "#9a3412"),
        ("7. EV Dock Interlock", "Live cell -> EV_DOCK_BLOCK", "#ffedd5", "#9a3412"),
        ("8. Cold-Oil Cavitation", "VG46 -4.46 / VG32 -16.45 (+3K)", "#dbeafe", "#1e40af"),
        ("9. Overtemp Hysteresis", "65/60 C (or 60/55 C derated)", "#fef3c7", "#92400e"),
        ("10. Power Cap Gate", "min(10kW, UPS/LFP) or 1-bay", "#ede9fe", "#5b21b6"),
        ("11. Permit Move", "State=ARMED, Reason=OK", "#dcfce7", "#166534"),
    )
    for idx, (lbl, sub, fill_c, stroke_c) in enumerate(ladder):
        ry = ay + 32 + idx * 36
        parts.append(f'<rect x="{ax + 10}" y="{ry}" width="{aw - 20}" height="29" rx="3" fill="{fill_c}" stroke="{stroke_c}" stroke-width="1"/>')
        parts.append(f'<text x="{ax + 16}" y="{ry + 12}" font-size="9" font-weight="bold" fill="#0f172a">{escape(lbl)}</text>')
        parts.append(f'<text x="{ax + 16}" y="{ry + 24}" font-size="8" fill="#334155">{escape(sub)}</text>')
        if idx < len(ladder) - 1:
            mx = ax + aw // 2
            parts.append(f'<line x1="{mx}" y1="{ry + 29}" x2="{mx}" y2="{ry + 36}" stroke="#64748b" stroke-width="1"/>')

    # Panel B: 13 HIL Fault-Injection Scenarios (center)
    bx, by, bw, bh = 316, 58, 366, 444
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="24" fill="#1e293b"/>')
    parts.append(f'<text x="{bx + 10}" y="{by + 16}" font-size="10.5" font-weight="bold" fill="#f8fafc">B. 13 Deterministic HIL Fault-Injection Scenarios</text>')
    parts.append(f'<text x="{bx + 10}" y="{by + 38}" font-size="8.5" font-weight="bold" fill="#475569">Scenario ID</text>')
    parts.append(f'<text x="{bx + 218}" y="{by + 38}" font-size="8.5" font-weight="bold" fill="#475569">Final State</text>')
    parts.append(f'<text x="{bx + 312}" y="{by + 38}" font-size="8.5" font-weight="bold" fill="#475569">Match</text>')
    parts.append(f'<line x1="{bx + 8}" y1="{by + 42}" x2="{bx + bw - 8}" y2="{by + 42}" stroke="#cbd5e1" stroke-width="1"/>')

    for idx, sc in enumerate(hils):
        ry = by + 48 + idx * 30
        bg = "#f8fafc" if idx % 2 == 0 else "#ffffff"
        parts.append(f'<rect x="{bx + 6}" y="{ry}" width="{bw - 12}" height="26" fill="{bg}"/>')
        sid = str(sc["scenarioId"])
        short_id = sid if len(sid) <= 30 else sid[:29] + "."
        st_lbl = str(sc["finalState"])
        st_fill = "#166534" if st_lbl == "ARMED" else ("#9a3412" if st_lbl == "INHIBITED" else "#991b1b")
        ok_txt = "PASS" if sc["matchesExpected"] else "FAIL"
        ok_fill = "#166534" if sc["matchesExpected"] else "#991b1b"
        parts.append(f'<text x="{bx + 10}" y="{ry + 11}" font-size="8.2" font-weight="bold" fill="#0f172a">{escape(short_id)}</text>')
        reasons_str = ", ".join(sc["finalReasons"])
        if len(reasons_str) > 36:
            reasons_str = reasons_str[:35] + "."
        parts.append(f'<text x="{bx + 10}" y="{ry + 22}" font-size="7.5" fill="#475569">{escape(reasons_str)}</text>')
        parts.append(f'<text x="{bx + 218}" y="{ry + 15}" font-size="8.2" font-weight="bold" fill="{st_fill}">{escape(st_lbl)}</text>')
        parts.append(f'<text x="{bx + 312}" y="{ry + 15}" font-size="8.5" font-weight="bold" fill="{ok_fill}">{ok_txt}</text>')

    # Panel C: INV-01..14 Scorecard (right)
    cx, cy, cw, ch = 694, 58, 272, 444
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="4" fill="#ffffff" stroke="#94a3b8" stroke-width="1"/>')
    parts.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="24" fill="#1e293b"/>')
    parts.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="10.5" font-weight="bold" fill="#f8fafc">C. INV-01..14 Model Check Scorecard</text>')
    parts.append(
        f'<text x="{cx + 10}" y="{cy + 39}" font-size="8.5" fill="#334155">'
        f'v1 Rerun: {sm["v1InvariantsPassed"]}/{sm["v1InvariantsTotal"]} ({sm["v1TransitionsChecked"]} tr) | '
        f'v2 New: {sm["v2InvariantsPassed"]}/{sm["v2InvariantsTotal"]} ({sm["v2TransitionsChecked"]} tr)'
        '</text>'
    )
    parts.append(f'<line x1="{cx + 8}" y1="{cy + 45}" x2="{cx + cw - 8}" y2="{cy + 45}" stroke="#cbd5e1" stroke-width="1"/>')

    for idx, inv in enumerate(all_invs):
        ry = cy + 51 + idx * 27
        fill_b = "#dcfce7" if inv["passed"] else "#fee2e2"
        stroke_b = "#16a34a" if inv["passed"] else "#dc2626"
        parts.append(f'<rect x="{cx + 8}" y="{ry}" width="{cw - 16}" height="23" rx="3" fill="{fill_b}" stroke="{stroke_b}" stroke-width="0.8"/>')
        iid = str(inv["invariantId"])
        tr_cnt = int(inv["transitionsChecked"])
        ce_cnt = int(inv["counterexamplesCount"])
        ttl = str(inv["title"])
        if len(ttl) > 28:
            ttl = ttl[:27] + "."
        parts.append(f'<text x="{cx + 14}" y="{ry + 11}" font-size="8.2" font-weight="bold" fill="#0f172a">{escape(iid)} ({tr_cnt} tr, {ce_cnt} CE)</text>')
        parts.append(f'<text x="{cx + 14}" y="{ry + 20}" font-size="7.3" fill="#334155">{escape(ttl)}</text>')

    # Footer
    parts.append(f'<rect x="14" y="512" width="{w - 28}" height="36" rx="3" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1"/>')
    parts.append(
        '<text x="24" y="528" font-size="8.8" font-weight="bold" fill="#0f172a">'
        'Upstream Threshold Sync: 7/7 matched (AN-MPG-005A 20 ms | AN-MPG-007A 25 mm | AN-MPG-010A -4.46/-16.45 C | AN-MPG-014A 25 W/K | AN-MPG-017A 5/18 kW)'
        '</text>'
    )
    parts.append(
        '<text x="24" y="542" font-size="8.2" fill="#475569">'
        'CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED / NOT_CERTIFIED_PL_SIL_TBD) - Python MpgInterlockSupervisorV2 mirrored in firmware/mpg01/interlock_gate_v2.hpp'
        '</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def write_mpg_interlock_v2_outputs(result: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    """Write result.json and DWG-MPG-18 SVG with symlink-safe guards."""
    _check_safe_output_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "result.json"
    svg_path = out_dir / MPG_INTERLOCK_V2_DRAWING_FILE
    _check_safe_output_path(json_path)
    _check_safe_output_path(svg_path)
    json_path.write_text(mpg_interlock_v2_result_json(result), encoding="ascii")
    svg_path.write_text(render_mpg_interlock_v2_drawing(result, standalone=True), encoding="ascii")
    return json_path, svg_path


def export_mpg_interlock_v2(
    mech_model: MpgMechanicsInput,
    electrical_model: MpgElectricalInput | None,
    out_dir: Path,
) -> dict[str, Any]:
    result = calculate_mpg_interlock_v2(mech_model, electrical_model)
    write_mpg_interlock_v2_outputs(result, out_dir)
    return result
