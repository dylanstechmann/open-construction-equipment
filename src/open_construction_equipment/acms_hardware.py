# SPDX-License-Identifier: Apache-2.0
"""Deterministic SI mechanics, kinematics, power & safety screens for the 5 Tier A ACMS machines.

Evaluates unreviewed, concept-only SI engineering models for:
  - ``printer01``  (``ACMS-PRINTER-01``  / ``AN-APR-001A``)
  - ``batcher01``  (``ACMS-BATCHER-01``  / ``AN-ABT-001A``)
  - ``carrier01``  (``ACMS-CARRIER-01``  / ``AN-ACR-001A``)
  - ``crawler-m2`` (``ACMS-CRAWLER-M2``  / ``AN-AM2-001A``)
  - ``rail-arm01`` (``ACMS-RAIL-ARM-01`` / ``AN-ARA-001A``)

Every result remains ``AGENT_AUTHORED_UNREVIEWED``, ``acceptanceStatus:
"NOT_ASSESSED"``, ``reviewStatus: "UNREVIEWED"``, and
``physicalValidationPerformed: false``. Surfaced ACMS corpus contradictions
(``ENG-C03``, ``ENG-C04``, ``ENG-C07``, ``ACC-014``) are preserved honestly
without mutating ``projects/acms01/``.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

from .acms_io import atomic_write_bytes, resolve_confined_file
from .config import ConfigError, _keys, _mapping, _string
from .ctl01_tbd_sizing import (
    _hss_section_properties,
    _load_regular_json,
    _normalized_int_quantity,
    _product,
    _quotient,
    _sum,
)
from .engineering import (
    ANALYSIS_STATUS_ID,
    STANDARD_GRAVITY_MPS2,
    EngineeringValue,
    _finite,
    _normalized_quantity,
)
from .engineering_cases import _input_sha256, _quantity

ACMS_HW_SCHEMA_INPUT = "schemas/acms-hardware-analysis-input.schema.json"
ACMS_HW_SCHEMA_RESULT = "schemas/acms-hardware-analysis-result.schema.json"


@dataclass(frozen=True)
class AcmsHardwarePackageSpec:
    machine_key: str
    slug: str
    equipment_id: str
    code: str
    analysis_id: str
    analysis_type: str
    asset_id: str
    hardware_dir: str
    bom_rel: str
    design_inputs_rel: str
    icd_rel: str
    system_breakdown_rel: str
    hazard_rel: str
    safety_rel: str
    load_case_rel: str
    analysis_doc_rel: str
    scad_concept_rel: str
    scad_params_rel: str
    input_rel: str
    default_output_dir: str
    min_interfaces: int
    required_scad_scalars: tuple[str, ...]
    kinematic_scad_fracs: tuple[str, ...]
    envelope_m: tuple[float, float, float]


ACMS_HARDWARE_PACKAGES: tuple[AcmsHardwarePackageSpec, ...] = (
    AcmsHardwarePackageSpec(
        machine_key="printer01",
        slug="acms-printer01",
        equipment_id="ACMS-PRINTER-01",
        code="APR",
        analysis_id="AN-APR-001A",
        analysis_type="PORTAL_3D_PRINTER_GANTRY_DEFLECTION_WIND_AND_EXTRUSION_SCREEN",
        asset_id="acms_printer01_concept",
        hardware_dir="hardware/acms-printer01",
        bom_rel="hardware/acms-printer01/bom/acms-printer01-bom.csv",
        design_inputs_rel="hardware/acms-printer01/design-inputs.json",
        icd_rel="hardware/acms-printer01/interface-control.md",
        system_breakdown_rel="hardware/acms-printer01/system-breakdown.csv",
        hazard_rel="hardware/acms-printer01/safety/hazard-register.csv",
        safety_rel="hardware/acms-printer01/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-printer01/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-printer01/analysis/AN-APR-001A-portal-gantry-extrusion-screen.md",
        scad_concept_rel="hardware/acms-printer01/cad/acms_printer01_concept.scad",
        scad_params_rel="hardware/acms-printer01/cad/parameters.scad",
        input_rel="examples/analysis/synthetic-acms-printer01.json",
        default_output_dir="builds/analysis/acms-hardware/printer01",
        min_interfaces=9,
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "column_size_mm", "baseplate_size_mm", "baseplate_thick_mm",
            "rail_beam_h_mm", "rail_beam_w_mm", "bridge_span_mm",
            "bridge_beam_h_mm", "z_mast_height_mm", "z_mast_width_mm",
            "nozzle_diameter_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("bridge_x_frac", "z_mast_frac"),
        envelope_m=(6.0, 3.0, 4.0),
    ),
    AcmsHardwarePackageSpec(
        machine_key="batcher01",
        slug="acms-batcher01",
        equipment_id="ACMS-BATCHER-01",
        code="ABT",
        analysis_id="AN-ABT-001A",
        analysis_type="EDGE_BATCHER_SILO_BUCKLING_MIXER_AND_MORTAR_PUMP_SCREEN",
        asset_id="acms_batcher01_concept",
        hardware_dir="hardware/acms-batcher01",
        bom_rel="hardware/acms-batcher01/bom/acms-batcher01-bom.csv",
        design_inputs_rel="hardware/acms-batcher01/design-inputs.json",
        icd_rel="hardware/acms-batcher01/interface-control.md",
        system_breakdown_rel="hardware/acms-batcher01/system-breakdown.csv",
        hazard_rel="hardware/acms-batcher01/safety/hazard-register.csv",
        safety_rel="hardware/acms-batcher01/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-batcher01/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-batcher01/analysis/AN-ABT-001A-silo-mixer-pump-screen.md",
        scad_concept_rel="hardware/acms-batcher01/cad/acms_batcher01_concept.scad",
        scad_params_rel="hardware/acms-batcher01/cad/parameters.scad",
        input_rel="examples/analysis/synthetic-acms-batcher01.json",
        default_output_dir="builds/analysis/acms-hardware/batcher01",
        min_interfaces=9,
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "skid_height_mm", "column_size_mm", "silo_diameter_mm",
            "silo_cyl_height_mm", "silo_cone_height_mm", "mixer_diameter_mm",
            "mixer_length_mm", "pump_block_length_mm", "water_tank_length_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("chute_deploy_frac", "mixer_rotor_frac"),
        envelope_m=(4.2, 2.2, 3.6),
    ),
    AcmsHardwarePackageSpec(
        machine_key="carrier01",
        slug="acms-carrier01",
        equipment_id="ACMS-CARRIER-01",
        code="ACR",
        analysis_id="AN-ACR-001A",
        analysis_type="AUTONOMOUS_FLATBED_CARRIER_AXLE_SPINE_GRADE_AND_LOCK_SCREEN",
        asset_id="acms_carrier01_concept",
        hardware_dir="hardware/acms-carrier01",
        bom_rel="hardware/acms-carrier01/bom/acms-carrier01-bom.csv",
        design_inputs_rel="hardware/acms-carrier01/design-inputs.json",
        icd_rel="hardware/acms-carrier01/interface-control.md",
        system_breakdown_rel="hardware/acms-carrier01/system-breakdown.csv",
        hazard_rel="hardware/acms-carrier01/safety/hazard-register.csv",
        safety_rel="hardware/acms-carrier01/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-carrier01/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-carrier01/analysis/AN-ACR-001A-flatbed-bogie-grade-screen.md",
        scad_concept_rel="hardware/acms-carrier01/cad/acms_carrier01_concept.scad",
        scad_params_rel="hardware/acms-carrier01/cad/parameters.scad",
        input_rel="examples/analysis/synthetic-acms-carrier01.json",
        default_output_dir="builds/analysis/acms-hardware/carrier01",
        min_interfaces=9,
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "spine_beam_h_mm", "spine_beam_w_mm", "deck_thick_mm",
            "wheel_diameter_mm", "wheel_width_mm", "axle_count",
            "battery_box_l_mm", "battery_box_w_mm", "battery_box_h_mm",
            "deck_lift_stroke_mm", "visual_detail",
        ),
        kinematic_scad_fracs=("deck_lift_frac", "wheel_steer_frac"),
        envelope_m=(14.0, 2.5, 1.1),
    ),
    AcmsHardwarePackageSpec(
        machine_key="crawler-m2",
        slug="acms-crawler-m2",
        equipment_id="ACMS-CRAWLER-M2",
        code="AM2",
        analysis_id="AN-AM2-001A",
        analysis_type="RESIDENT_GALLERY_CRAWLER_PINCH_CORNER_STABILITY_AND_DOCK_SCREEN",
        asset_id="acms_crawler_m2_concept",
        hardware_dir="hardware/acms-crawler-m2",
        bom_rel="hardware/acms-crawler-m2/bom/acms-crawler-m2-bom.csv",
        design_inputs_rel="hardware/acms-crawler-m2/design-inputs.json",
        icd_rel="hardware/acms-crawler-m2/interface-control.md",
        system_breakdown_rel="hardware/acms-crawler-m2/system-breakdown.csv",
        hazard_rel="hardware/acms-crawler-m2/safety/hazard-register.csv",
        safety_rel="hardware/acms-crawler-m2/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-crawler-m2/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-crawler-m2/analysis/AN-AM2-001A-gallery-pinch-stability-screen.md",
        scad_concept_rel="hardware/acms-crawler-m2/cad/acms_crawler_m2_concept.scad",
        scad_params_rel="hardware/acms-crawler-m2/cad/parameters.scad",
        input_rel="examples/analysis/synthetic-acms-crawler-m2.json",
        default_output_dir="builds/analysis/acms-hardware/crawler-m2",
        min_interfaces=9,
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "chassis_height_mm", "wheel_diameter_mm", "wheel_width_mm",
            "mast_height_mm", "mast_column_w_mm", "carriage_height_mm",
            "coupler_reach_mm", "mast_stroke_mm", "battery_bay_l_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("mast_lift_frac", "arm_reach_frac"),
        envelope_m=(1.1, 0.7, 1.45),
    ),
    AcmsHardwarePackageSpec(
        machine_key="rail-arm01",
        slug="acms-rail-arm01",
        equipment_id="ACMS-RAIL-ARM-01",
        code="ARA",
        analysis_id="AN-ARA-001A",
        analysis_type="GALLERY_OVERHEAD_RAIL_ARM_BENDING_ANCHOR_AND_CEILING_STACK_SCREEN",
        asset_id="acms_rail_arm01_concept",
        hardware_dir="hardware/acms-rail-arm01",
        bom_rel="hardware/acms-rail-arm01/bom/acms-rail-arm01-bom.csv",
        design_inputs_rel="hardware/acms-rail-arm01/design-inputs.json",
        icd_rel="hardware/acms-rail-arm01/interface-control.md",
        system_breakdown_rel="hardware/acms-rail-arm01/system-breakdown.csv",
        hazard_rel="hardware/acms-rail-arm01/safety/hazard-register.csv",
        safety_rel="hardware/acms-rail-arm01/safety/safety-requirements.csv",
        load_case_rel="hardware/acms-rail-arm01/mechanical/load-case-register.csv",
        analysis_doc_rel="hardware/acms-rail-arm01/analysis/AN-ARA-001A-overhead-rail-anchor-clearance-screen.md",
        scad_concept_rel="hardware/acms-rail-arm01/cad/acms_rail_arm01_concept.scad",
        scad_params_rel="hardware/acms-rail-arm01/cad/parameters.scad",
        input_rel="examples/analysis/synthetic-acms-rail-arm01.json",
        default_output_dir="builds/analysis/acms-hardware/rail-arm01",
        min_interfaces=9,
        required_scad_scalars=(
            "overall_length_mm", "overall_width_mm", "overall_height_mm",
            "stanchion_size_mm", "anchor_pitch_mm", "rail_beam_h_mm",
            "rail_beam_w_mm", "trolley_length_mm", "trolley_travel_mm",
            "arm_mast_length_mm", "arm_reach_mm", "wrist_width_mm",
            "visual_detail",
        ),
        kinematic_scad_fracs=("trolley_x_frac", "arm_extend_frac"),
        envelope_m=(3.2, 1.2, 2.1),
    ),
)

ACMS_PACKAGES_BY_KEY: dict[str, AcmsHardwarePackageSpec] = {spec.machine_key: spec for spec in ACMS_HARDWARE_PACKAGES}
ACMS_PACKAGES_BY_EQUIPMENT_ID: dict[str, AcmsHardwarePackageSpec] = {spec.equipment_id: spec for spec in ACMS_HARDWARE_PACKAGES}


@dataclass(frozen=True)
class AcmsHardwareAnalysisInput:
    spec: AcmsHardwarePackageSpec
    trace_ids: tuple[str, ...]
    synthetic_notice: str
    quantities: dict[str, dict[str, EngineeringValue]]


def _parse_machine_envelope(
    data: dict[str, Any],
    *,
    expected_machine: str | None = None,
) -> tuple[AcmsHardwarePackageSpec, tuple[str, ...], str, dict[str, Any]]:
    required = {
        "spdxLicenseIdentifier", "schemaVersion", "platform", "machineKey", "equipmentId",
        "analysisId", "analysisType", "analysisStatus", "acceptanceStatus", "reviewStatus",
        "physicalValidationPerformed", "syntheticNotice", "unitSystem", "traceIds", "inputs",
    }
    _keys(data, required, set(), "acms hardware analysis")
    machine_key = _string(data, "machineKey", "acms hardware analysis")
    if machine_key not in ACMS_PACKAGES_BY_KEY:
        raise ConfigError(f"acms hardware analysis.machineKey unrecognized: {machine_key}")
    if expected_machine is not None and machine_key != expected_machine:
        raise ConfigError(f"acms hardware analysis.machineKey is {machine_key}, expected {expected_machine}")
    spec = ACMS_PACKAGES_BY_KEY[machine_key]
    constants = {
        "spdxLicenseIdentifier": "CERN-OHL-S-2.0",
        "schemaVersion": "1.0.0",
        "platform": spec.equipment_id,
        "equipmentId": spec.equipment_id,
        "analysisId": spec.analysis_id,
        "analysisType": spec.analysis_type,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "unitSystem": "SI",
    }
    for key, expected in constants.items():
        if data[key] != expected:
            raise ConfigError(f"acms hardware analysis.{key} must be {expected}")
    if data["physicalValidationPerformed"] is not False:
        raise ConfigError("acms hardware analysis.physicalValidationPerformed must be false")
    raw_tids = data["traceIds"]
    if not isinstance(raw_tids, list) or not raw_tids or any(not isinstance(t, str) or not t.strip() for t in raw_tids):
        raise ConfigError("acms hardware analysis.traceIds must be a non-empty array of strings")
    if len(set(raw_tids)) != len(raw_tids):
        raise ConfigError("acms hardware analysis.traceIds must not contain duplicates")
    notice = _string(data, "syntheticNotice", "acms hardware analysis")
    inputs = _mapping(data["inputs"], "inputs")
    return spec, tuple(raw_tids), notice, inputs


def _parse_group(
    inputs: dict[str, Any],
    group_name: str,
    field_specs: dict[str, tuple[str, float | None, float | None, bool, bool]],
    allowed_tids: tuple[str, ...],
) -> dict[str, EngineeringValue]:
    grp = _mapping(inputs[group_name], f"inputs.{group_name}")
    _keys(grp, set(field_specs), set(), f"inputs.{group_name}")
    out: dict[str, EngineeringValue] = {}
    for fname, (unit, low, high, strict_low, integer) in field_specs.items():
        out[fname] = _quantity(
            grp[fname],
            f"inputs.{group_name}.{fname}",
            unit,
            allowed_tids,
            low=low,
            high=high,
            strict_low=strict_low,
            integer=integer,
        )
    return out


_GROUP_SCHEMAS: dict[str, dict[str, dict[str, tuple[str, float | None, float | None, bool, bool]]]] = {
    "printer01": {
        "gantry": {
            "railSpan_m": ("m", 0.0, None, True, False),
            "railHeight_m": ("m", 0.0, None, True, False),
            "railOuterHeight_m": ("m", 0.0, None, True, False),
            "railOuterWidth_m": ("m", 0.0, None, True, False),
            "railWallThickness_m": ("m", 0.0, None, True, False),
            "yieldStrength_Pa": ("Pa", 0.0, None, True, False),
            "elasticModulus_Pa": ("Pa", 0.0, None, True, False),
            "movingBridgeAndHeadMass_kg": ("kg", 0.0, None, True, False),
            "totalGantryMass_kg": ("kg", 0.0, None, True, False),
            "baseWidth_m": ("m", 0.0, None, True, False),
            "repeatabilityBudget_m": ("m", 0.0, None, True, False),
        },
        "driveAndWind": {
            "maxTravelSpeed_mps": ("m/s", 0.0, None, True, False),
            "targetAccel_mps2": ("m/s^2", 0.0, None, True, False),
            "guideFrictionCoeff": ("1", 0.0, 1.0, True, False),
            "chainDriveCount": ("1", 1.0, None, False, True),
            "chainRatedWorkingLoad_N": ("N", 0.0, None, True, False),
            "windGustSpeed_mps": ("m/s", 0.0, None, True, False),
            "airDensity_kg_m3": ("kg/m^3", 0.0, None, True, False),
            "exposedWindArea_m2": ("m^2", 0.0, None, True, False),
            "dragCoefficient": ("1", 0.0, None, True, False),
        },
        "extrusion": {
            "wallRateTarget_m2_h": ("m^2/h", 0.0, None, True, False),
            "printedShellThickness_m": ("m", 0.0, None, True, False),
            "mortarDensity_kg_m3": ("kg/m^3", 0.0, None, True, False),
            "extrusionPressure_Pa": ("Pa", 0.0, None, True, False),
            "extruderOverallEfficiency": ("1", 0.0, 1.0, True, False),
            "peakPowerBudget_W": ("W", 0.0, None, True, False),
            "auxiliaryControlsPower_W": ("W", 0.0, None, False, False),
        },
    },
    "batcher01": {
        "siloStructure": {
            "binderCapacity_kg": ("kg", 0.0, None, True, False),
            "skidAndSiloTare_kg": ("kg", 0.0, None, True, False),
            "columnCount": ("1", 2.0, None, False, True),
            "columnOuterSize_m": ("m", 0.0, None, True, False),
            "columnWallThickness_m": ("m", 0.0, None, True, False),
            "columnClearHeight_m": ("m", 0.0, None, True, False),
            "yieldStrength_Pa": ("Pa", 0.0, None, True, False),
            "elasticModulus_Pa": ("Pa", 0.0, None, True, False),
            "baseplateAreaEach_m2": ("m^2", 0.0, None, True, False),
            "concreteBearingLimit_Pa": ("Pa", 0.0, None, True, False),
        },
        "windOverturning": {
            "siloWindArea_m2": ("m^2", 0.0, None, True, False),
            "windCentroidHeight_m": ("m", 0.0, None, True, False),
            "windGustSpeed_mps": ("m/s", 0.0, None, True, False),
            "airDensity_kg_m3": ("kg/m^3", 0.0, None, True, False),
            "dragCoefficient": ("1", 0.0, None, True, False),
            "skidHalfWidth_m": ("m", 0.0, None, True, False),
        },
        "processAndPump": {
            "pumpFlowTarget_m3_h": ("m^3/h", 0.0, None, True, False),
            "pumpDischargePressure_Pa": ("Pa", 0.0, None, True, False),
            "pumpOverallEfficiency": ("1", 0.0, 1.0, True, False),
            "mixerPower_W": ("W", 0.0, None, True, False),
            "augerAndControlsPower_W": ("W", 0.0, None, True, False),
            "connectedLoadBudget_W": ("W", 0.0, None, True, False),
            "deliveryHoseId_m": ("m", 0.0, None, True, False),
            "deliveryHoseLength_m": ("m", 0.0, None, True, False),
            "mortarPlasticViscosity_Pa_s": ("Pa*s", 0.0, None, True, False),
            "mortarYieldStress_Pa": ("Pa", 0.0, None, False, False),
        },
    },
    "carrier01": {
        "chassis": {
            "payloadMass_kg": ("kg", 0.0, None, True, False),
            "chassisTareMass_kg": ("kg", 0.0, None, True, False),
            "axleCount": ("1", 2.0, None, False, True),
            "cgOffsetRatio": ("1", 0.0, 0.45, False, False),
            "deckSpan_m": ("m", 0.0, None, True, False),
            "spineOuterHeight_m": ("m", 0.0, None, True, False),
            "spineOuterWidth_m": ("m", 0.0, None, True, False),
            "spineWallThickness_m": ("m", 0.0, None, True, False),
            "spineCount": ("1", 1.0, None, False, True),
            "yieldStrength_Pa": ("Pa", 0.0, None, True, False),
            "elasticModulus_Pa": ("Pa", 0.0, None, True, False),
        },
        "mobility": {
            "maxTravelSpeed_mps": ("m/s", 0.0, None, True, False),
            "maxSiteGradeFraction": ("1", 0.0, 0.5, False, False),
            "rollingResistanceCoeff": ("1", 0.0, 0.5, True, False),
            "drivetrainEfficiency": ("1", 0.0, 1.0, True, False),
            "totalTractionMotorPower_W": ("W", 0.0, None, True, False),
            "brakingDecel_mps2": ("m/s^2", 0.0, None, True, False),
            "protectiveResponseTime_s": ("s", 0.0, None, False, False),
            "batteryEnergy_J": ("J", 0.0, None, True, False),
            "usableBatteryFraction": ("1", 0.0, 1.0, True, False),
            "averageCyclePower_W": ("W", 0.0, None, True, False),
            "cycleDuration_s": ("s", 0.0, None, True, False),
        },
        "deckLocks": {
            "levelingCylinderCount": ("1", 2.0, None, False, True),
            "levelingCylinderBore_m": ("m", 0.0, None, True, False),
            "twistLockCount": ("1", 2.0, None, False, True),
            "twistLockShearAreaEach_m2": ("m^2", 0.0, None, True, False),
            "twistLockAllowableShear_Pa": ("Pa", 0.0, None, True, False),
            "lateralRestraintAccel_g": ("1", 0.0, None, True, False),
        },
    },
    "crawler-m2": {
        "geometry": {
            "length_m": ("m", 0.0, None, True, False),
            "width_m": ("m", 0.0, None, True, False),
            "height_m": ("m", 0.0, None, True, False),
            "pinchWidth_m": ("m", 0.0, None, True, False),
            "markedCorridorWidth_m": ("m", 0.0, None, True, False),
            "acc006TurnRadius_m": ("m", 0.0, None, True, False),
        },
        "stabilityAndConflict": {
            "dd02BaseMass_kg": ("kg", 0.0, None, True, False),
            "dd06BaseMass_kg": ("kg", 0.0, None, True, False),
            "dd06ArmPayload_kg": ("kg", 0.0, None, True, False),
            "dd02ClimberPayload_kg": ("kg", 0.0, None, True, False),
            "armReachFromFrontAxle_m": ("m", 0.0, None, True, False),
            "baseCgBehindFrontAxle_m": ("m", 0.0, None, True, False),
        },
        "powerAndSafety": {
            "maxGallerySpeed_mps": ("m/s", 0.0, None, True, False),
            "sf0BrakeDecel_mps2": ("m/s^2", 0.0, None, True, False),
            "sf0ResponseTime_s": ("s", 0.0, None, False, False),
            "dockVoltage_V": ("V", 0.0, None, True, False),
            "dockCurrent_A": ("A", 0.0, None, True, False),
            "chargeEfficiency": ("1", 0.0, 1.0, True, False),
            "shiftDuration_s": ("s", 0.0, None, True, False),
            "averageShiftPower_W": ("W", 0.0, None, True, False),
        },
    },
    "rail-arm01": {
        "railStructure": {
            "railSpan_m": ("m", 0.0, None, True, False),
            "railOuterHeight_m": ("m", 0.0, None, True, False),
            "railOuterWidth_m": ("m", 0.0, None, True, False),
            "railWallThickness_m": ("m", 0.0, None, True, False),
            "railCount": ("1", 1.0, None, False, True),
            "yieldStrength_Pa": ("Pa", 0.0, None, True, False),
            "elasticModulus_Pa": ("Pa", 0.0, None, True, False),
            "payloadMass_kg": ("kg", 0.0, None, True, False),
            "trolleyAndArmTare_kg": ("kg", 0.0, None, True, False),
            "cantileverReach_m": ("m", 0.0, None, True, False),
        },
        "anchorsAndArrest": {
            "anchorPitch_m": ("m", 0.0, None, True, False),
            "stanchionVerticalAnchorSpan_m": ("m", 0.0, None, True, False),
            "m8PrintedWallPulloutCapacity_N": ("N", 0.0, None, True, False),
            "catchLineSlackDrop_m": ("m", 0.0, None, True, False),
            "catchLineStiffness_N_per_m": ("N/m", 0.0, None, True, False),
        },
        "ceilingStack": {
            "galleryClearHeight_m": ("m", 0.0, None, True, False),
            "tallCartridgeHeight_m": ("m", 0.0, None, True, False),
            "railAndTrolleyStackHeight_m": ("m", 0.0, None, True, False),
            "bayOpeningClearance_m": ("m", 0.0, None, True, False),
        },
    },
}


def parse_acms_hardware_input(
    data: dict[str, Any],
    *,
    expected_machine: str | None = None,
) -> AcmsHardwareAnalysisInput:
    spec, tids, notice, inputs = _parse_machine_envelope(data, expected_machine=expected_machine)
    group_defs = _GROUP_SCHEMAS[spec.machine_key]
    _keys(inputs, set(group_defs), set(), "inputs")
    parsed = {
        gname: _parse_group(inputs, gname, fields, tids)
        for gname, fields in group_defs.items()
    }
    # Geometry invariants checked on load
    if spec.machine_key == "printer01":
        g = parsed["gantry"]
        _hss_section_properties(g["railOuterHeight_m"].value, g["railOuterWidth_m"].value, g["railWallThickness_m"].value, "printer01.rail")
    elif spec.machine_key == "batcher01":
        s = parsed["siloStructure"]
        _hss_section_properties(s["columnOuterSize_m"].value, s["columnOuterSize_m"].value, s["columnWallThickness_m"].value, "batcher01.column")
    elif spec.machine_key == "carrier01":
        c = parsed["chassis"]
        _hss_section_properties(c["spineOuterHeight_m"].value, c["spineOuterWidth_m"].value, c["spineWallThickness_m"].value, "carrier01.spine")
    elif spec.machine_key == "rail-arm01":
        r = parsed["railStructure"]
        _hss_section_properties(r["railOuterHeight_m"].value, r["railOuterWidth_m"].value, r["railWallThickness_m"].value, "rail-arm01.rail")
    return AcmsHardwareAnalysisInput(spec=spec, trace_ids=tids, synthetic_notice=notice, quantities=parsed)


def load_acms_hardware_input(
    path: str | Path,
    *,
    expected_machine: str | None = None,
) -> AcmsHardwareAnalysisInput:
    return parse_acms_hardware_input(_load_regular_json(path), expected_machine=expected_machine)


def _normalize_groups(quantities: dict[str, dict[str, EngineeringValue]], machine_key: str) -> dict[str, Any]:
    schema = _GROUP_SCHEMAS[machine_key]
    return {
        gname: {
            fname: (_normalized_int_quantity(q) if schema[gname][fname][4] else _normalized_quantity(q))
            for fname, q in gvals.items()
        }
        for gname, gvals in quantities.items()
    }


def _calc_printer01(q: dict[str, dict[str, EngineeringValue]]) -> tuple[dict[str, Any], list[str], list[str], list[str]]:
    g, dw, ex = q["gantry"], q["driveAndWind"], q["extrusion"]
    sec = _hss_section_properties(g["railOuterHeight_m"].value, g["railOuterWidth_m"].value, g["railWallThickness_m"].value, "printer01.rail")
    span = g["railSpan_m"].value
    fy = g["yieldStrength_Pa"].value
    emod = g["elasticModulus_Pa"].value
    m_move = g["movingBridgeAndHeadMass_kg"].value
    w_per_rail = _quotient("per-rail moving load", _product("m*g", m_move, STANDARD_GRAVITY_MPS2), 2.0)
    m_mid = _quotient("rail midspan moment", _product("W*L", w_per_rail, span), 4.0)
    sigma_b = _quotient("rail bending stress", m_mid, sec["Sx_m3"])
    util = _quotient("rail yield utilization", sigma_b, fy)
    defl = _quotient("rail midspan deflection", _product("W*L^3", w_per_rail, span, span, span), _product("48*E*Ix", 48.0, emod, sec["Ix_m4"]))
    budget = g["repeatabilityBudget_m"].value

    f_drive = _sum(
        "X-bridge drive force",
        _product("friction", dw["guideFrictionCoeff"].value, m_move, STANDARD_GRAVITY_MPS2),
        _product("inertia", m_move, dw["targetAccel_mps2"].value),
    )
    f_per_chain = _quotient("per-chain tension", f_drive, dw["chainDriveCount"].value)
    chain_sf = _quotient("chain working load factor", dw["chainRatedWorkingLoad_N"].value, f_per_chain)
    drive_mech_w = _product("bridge travel power", f_drive, dw["maxTravelSpeed_mps"].value)

    f_wind = _product(
        "wind gust force",
        0.5,
        dw["airDensity_kg_m3"].value,
        _product("v_wind^2", dw["windGustSpeed_mps"].value, dw["windGustSpeed_mps"].value),
        dw["exposedWindArea_m2"].value,
        dw["dragCoefficient"].value,
    )
    m_overturn = _product("wind overturning moment", f_wind, _quotient("wind lever arm", g["railHeight_m"].value, 2.0))
    m_restore = _product("gravity restoring moment", g["totalGantryMass_kg"].value, STANDARD_GRAVITY_MPS2, _quotient("half base width", g["baseWidth_m"].value, 2.0))
    wind_sf = _quotient("wind overturning safety factor", m_restore, m_overturn)

    q_vol_m3_s = _quotient("bead volumetric flow", _product("wall rate * thickness", ex["wallRateTarget_m2_h"].value, ex["printedShellThickness_m"].value), 3600.0)
    q_lpm = _product("bead flow L/min", q_vol_m3_s, 60000.0)
    mass_rate_kg_h = _product("mortar mass rate kg/h", q_vol_m3_s, 3600.0, ex["mortarDensity_kg_m3"].value)
    ext_elec_w = _quotient("extruder electrical power", _product("Q*P", q_vol_m3_s, ex["extrusionPressure_Pa"].value), ex["extruderOverallEfficiency"].value)
    total_power_w = _sum("total printer demand", drive_mech_w, ext_elec_w, ex["auxiliaryControlsPower_W"].value)

    results = {
        "headlineMetric": f"X-rail midspan deflection {defl * 1000.0:.2f} mm vs +/-{budget * 1000.0:.1f} mm budget; wind SF {wind_sf:.2f}",
        "railDeflectionAndStress": {
            "section": sec,
            "perRailMovingLoad_N": w_per_rail,
            "midspanBendingMoment_Nm": m_mid,
            "bendingStress_Pa": sigma_b,
            "yieldUtilization": util,
            "midspanDeflection_m": defl,
            "repeatabilityBudget_m": budget,
            "deflectionExceedsRepeatabilityBudget": defl > budget,
        },
        "bridgeDriveAndWind": {
            "totalBridgeDriveForce_N": f_drive,
            "perChainTension_N": f_per_chain,
            "chainWorkingLoadSafetyFactor": chain_sf,
            "peakBridgeMechanicalPower_W": drive_mech_w,
            "windGustForce_N": f_wind,
            "windOverturningSafetyFactor": wind_sf,
            "meetsWindOverturning1p5": wind_sf >= 1.5,
        },
        "extrusionAndPower": {
            "mortarVolumetricFlow_m3_s": q_vol_m3_s,
            "mortarVolumetricFlow_L_per_min": q_lpm,
            "mortarMassThroughput_kg_h": mass_rate_kg_h,
            "extruderElectricalPower_W": ext_elec_w,
            "estimatedTotalPower_W": total_power_w,
            "withinPeakPowerBudget": total_power_w <= ex["peakPowerBudget_W"].value,
        },
    }
    exclusions = [
        "3D frame sway stiffness, foundation anchor pullout, and thermal rail expansion",
        "nozzle bead rheology, interlayer cold-joint bonding, and print-path vibration dynamics",
        "wind tunnel vortex shedding and physical structural PE review",
    ]
    limitations = [
        "Simply supported X-rail midspan deflection screen for twin overhead HSS rails.",
        "Values are unreviewed synthetic concept targets; structural PE review and +/-3 mm metrology remain TBD.",
    ]
    contradictions: list[str] = []
    if defl > budget:
        contradictions.append("DI-APR-DEFLECTION-EXCEEDED")
    return results, contradictions, exclusions, limitations


def _calc_batcher01(q: dict[str, dict[str, EngineeringValue]]) -> tuple[dict[str, Any], list[str], list[str], list[str]]:
    s, w, p = q["siloStructure"], q["windOverturning"], q["processAndPump"]
    sec = _hss_section_properties(s["columnOuterSize_m"].value, s["columnOuterSize_m"].value, s["columnWallThickness_m"].value, "batcher01.column")
    gross_mass = _sum("gross filled skid mass", s["binderCapacity_kg"].value, s["skidAndSiloTare_kg"].value)
    gross_weight = _product("gross weight", gross_mass, STANDARD_GRAVITY_MPS2)
    per_col_axial = _quotient("per-column axial load", gross_weight, s["columnCount"].value)
    col_stress = _quotient("column axial stress", per_col_axial, sec["area_m2"])
    euler_pcr = _quotient(
        "column Euler critical buckling load",
        _product("pi^2*E*Imin", math.pi * math.pi, s["elasticModulus_Pa"].value, sec["Imin_m4"]),
        _product("H^2", s["columnClearHeight_m"].value, s["columnClearHeight_m"].value),
    )
    buckling_sf = _quotient("column Euler buckling factor", euler_pcr, per_col_axial)
    bearing_pa = _quotient("baseplate concrete bearing pressure", per_col_axial, s["baseplateAreaEach_m2"].value)

    f_wind = _product(
        "silo wind force",
        0.5,
        w["airDensity_kg_m3"].value,
        _product("v_wind^2", w["windGustSpeed_mps"].value, w["windGustSpeed_mps"].value),
        w["siloWindArea_m2"].value,
        w["dragCoefficient"].value,
    )
    m_wind = _product("silo wind overturning moment", f_wind, w["windCentroidHeight_m"].value)
    m_empty = _product("empty tare restoring moment", s["skidAndSiloTare_kg"].value, STANDARD_GRAVITY_MPS2, w["skidHalfWidth_m"].value)
    empty_wind_sf = _quotient("empty silo wind overturning factor", m_empty, m_wind)
    uplift_per_side_n = max(0.0, _quotient("net wind uplift", _sum("net moment", m_wind, -m_empty), _product("2*halfWidth", 2.0, w["skidHalfWidth_m"].value)))

    q_m3_s = _quotient("pump flow m^3/s", p["pumpFlowTarget_m3_h"].value, 3600.0)
    pump_hyd_w = _product("pump hydraulic power", q_m3_s, p["pumpDischargePressure_Pa"].value)
    pump_elec_w = _quotient("pump electrical input power", pump_hyd_w, p["pumpOverallEfficiency"].value)
    total_conn_w = _sum("total connected skid power", pump_elec_w, p["mixerPower_W"].value, p["augerAndControlsPower_W"].value)
    hose_r = _quotient("hose radius", p["deliveryHoseId_m"].value, 2.0)
    hose_area = _product("hose area", math.pi, hose_r, hose_r)
    mortar_vel = _quotient("mortar mean velocity", q_m3_s, hose_area)
    # First-order Buckingham-Reiner Bingham plastic asymptote: dP/L = (8*mu_p*v)/(R^2) + (8/3)*(tau_y/R)
    dp_visc = _quotient("viscous Bingham drop", _product("8*mu*v*L", 8.0, p["mortarPlasticViscosity_Pa_s"].value, mortar_vel, p["deliveryHoseLength_m"].value), _product("R^2", hose_r, hose_r))
    dp_yield = _quotient("yield Bingham drop", _product("(8/3)*tau_y*L", 8.0 / 3.0, p["mortarYieldStress_Pa"].value, p["deliveryHoseLength_m"].value), hose_r)
    hose_dp = _sum("total Bingham delivery drop", dp_visc, dp_yield)

    results = {
        "headlineMetric": f"Filled gross {gross_mass / 1000.0:.1f} t; col Euler SF {buckling_sf:.1f}; empty wind SF {empty_wind_sf:.2f}; load {total_conn_w / 1000.0:.1f} kW",
        "siloAndColumns": {
            "filledGrossMass_kg": gross_mass,
            "perColumnAxialLoad_N": per_col_axial,
            "columnAxialStress_Pa": col_stress,
            "columnYieldUtilization": _quotient("column yield utilization", col_stress, s["yieldStrength_Pa"].value),
            "columnEulerCriticalLoad_N": euler_pcr,
            "columnEulerBucklingSF": buckling_sf,
            "baseplateBearingPressure_Pa": bearing_pa,
            "withinConcreteBearingLimit": bearing_pa <= s["concreteBearingLimit_Pa"].value,
        },
        "windStability": {
            "windGustForce_N": f_wind,
            "windOverturningMoment_Nm": m_wind,
            "emptySiloRestoringMoment_Nm": m_empty,
            "emptySiloOverturningSF": empty_wind_sf,
            "anchorUpliftRequiredOnEmptySilo": empty_wind_sf < 1.5,
            "estimatedWindwardUplift_N": uplift_per_side_n,
        },
        "pumpAndPower": {
            "pumpFlow_m3_s": q_m3_s,
            "pumpHydraulicPower_W": pump_hyd_w,
            "pumpElectricalPower_W": pump_elec_w,
            "estimatedConnectedPower_W": total_conn_w,
            "withinConnectedLoadBudget": total_conn_w <= p["connectedLoadBudget_W"].value,
            "mortarHoseVelocity_mps": mortar_vel,
            "binghamDeliveryPressureDrop_Pa": hose_dp,
            "pressureDropWithinPumpDischarge": hose_dp <= p["pumpDischargePressure_Pa"].value,
        },
    }
    exclusions = [
        "silo hopper wall Janssen pressure distribution and seismic sloshing",
        "concrete thixotropic set-time blockage and washout slurry neutralization chemistry",
        "structural PE silo stamp and pressure-vessel inspection",
    ]
    limitations = [
        "First-order axial buckling, empty-silo wind overturning, and steady Bingham-plastic hose drop screen.",
        "Values remain unreviewed concept targets; SAC-2 dosing and silo anchoring remain TBD.",
    ]
    contradictions: list[str] = []
    if total_conn_w > p["connectedLoadBudget_W"].value:
        contradictions.append("DI-ABT-POWER-EXCEEDED")
    if hose_dp > p["pumpDischargePressure_Pa"].value:
        contradictions.append("DI-ABT-BINGHAM-HOSE-EXCEEDED")
    return results, contradictions, exclusions, limitations


def _calc_carrier01(q: dict[str, dict[str, EngineeringValue]]) -> tuple[dict[str, Any], list[str], list[str], list[str]]:
    c, m, d = q["chassis"], q["mobility"], q["deckLocks"]
    sec = _hss_section_properties(c["spineOuterHeight_m"].value, c["spineOuterWidth_m"].value, c["spineWallThickness_m"].value, "carrier01.spine")
    gross_mass = _sum("carrier gross mass", c["payloadMass_kg"].value, c["chassisTareMass_kg"].value)
    gross_w = _product("gross weight", gross_mass, STANDARD_GRAVITY_MPS2)
    avg_axle_n = _quotient("average axle load", gross_w, c["axleCount"].value)
    peak_axle_n = _product("peak eccentric axle load", avg_axle_n, _sum("1+ecc", 1.0, c["cgOffsetRatio"].value))

    span = c["deckSpan_m"].value
    w_per_spine = _quotient("distributed load per spine", gross_w, c["spineCount"].value)
    # Uniformly distributed load across 4-bogie deck -> conservative simply supported span L/2 between inner/outer bogie groups
    eff_span = _quotient("effective inter-bogie bending span", span, 2.0)
    m_spine = _quotient("spine bending moment", _product("W*Leff", w_per_spine, eff_span), 8.0)
    sigma_b = _quotient("spine bending stress", m_spine, sec["Sx_m3"])
    util = _quotient("spine yield utilization", sigma_b, c["yieldStrength_Pa"].value)
    defl = _quotient("spine sag", _product("5*W*Leff^3", 5.0, w_per_spine, eff_span, eff_span, eff_span), _product("384*E*Ix", 384.0, c["elasticModulus_Pa"].value, sec["Ix_m4"]))
    l_over_400 = _quotient("L/400 limit", eff_span, 400.0)

    theta = _finite(math.atan(m["maxSiteGradeFraction"].value), "grade angle")
    f_grade = _product("grade force", gross_w, math.sin(theta))
    f_roll = _product("rolling resistance", gross_w, math.cos(theta), m["rollingResistanceCoeff"].value)
    f_trac = _sum("total uphill traction force", f_grade, f_roll)
    p_trac_elec = _quotient("uphill electrical traction power", _product("F*v", f_trac, m["maxTravelSpeed_mps"].value), m["drivetrainEfficiency"].value)

    a_down = _sum("downhill net decel", m["brakingDecel_mps2"].value, -_product("g*sin", STANDARD_GRAVITY_MPS2, math.sin(theta)))
    v0 = m["maxTravelSpeed_mps"].value
    if a_down > 0.0:
        down_stop_m: float | None = _sum("downhill stop", _product("v*t", v0, m["protectiveResponseTime_s"].value), _quotient("v^2/2a", v0 * v0, 2.0 * a_down))
    else:
        down_stop_m = None
    usable_j = _product("usable battery energy", m["batteryEnergy_J"].value, m["usableBatteryFraction"].value)
    cycle_j = _product("energy per cycle", m["averageCyclePower_W"].value, m["cycleDuration_s"].value)
    cycles_per_charge = _quotient("cycles per charge", usable_j, cycle_j)

    cyl_area = _product(
        "leveling cylinder area",
        0.25,
        math.pi,
        d["levelingCylinderBore_m"].value,
        d["levelingCylinderBore_m"].value,
    )
    level_pressure_pa = _quotient("leveling cylinder pressure", gross_w, _product("N*A", d["levelingCylinderCount"].value, cyl_area))
    lat_force_n = _product("lateral cassette shear demand", c["payloadMass_kg"].value, STANDARD_GRAVITY_MPS2, d["lateralRestraintAccel_g"].value)
    lock_shear_pa = _quotient("twist-lock shear stress", lat_force_n, _product("N*A_lock", d["twistLockCount"].value, d["twistLockShearAreaEach_m2"].value))
    lock_sf = _quotient("twist-lock shear safety factor", d["twistLockAllowableShear_Pa"].value, lock_shear_pa)

    t4_usable_clearance_m = 1.20
    meets_t4_clearance = down_stop_m is not None and down_stop_m <= t4_usable_clearance_m

    results = {
        "headlineMetric": f"Gross {gross_mass / 1000.0:.1f} t; spine util {util:.2f}; uphill {p_trac_elec / 1000.0:.1f} kW; twist-lock SF {lock_sf:.2f}",
        "chassisAndAxles": {
            "grossMass_kg": gross_mass,
            "averageAxleLoad_N": avg_axle_n,
            "peakEccentricAxleLoad_N": peak_axle_n,
            "effectiveInterBogieSpan_m": eff_span,
            "spineBendingStress_Pa": sigma_b,
            "spineYieldUtilization": util,
            "spineMidspanDeflection_m": defl,
            "lOver400Limit_m": l_over_400,
            "withinLOver400": defl <= l_over_400,
        },
        "mobilityAndEnergy": {
            "uphillTractionForce_N": f_trac,
            "uphillElectricalPower_W": p_trac_elec,
            "withinTractionMotorPower": p_trac_elec <= m["totalTractionMotorPower_W"].value,
            "downhillNetDeceleration_mps2": a_down,
            "downhillStoppingDistance_m": down_stop_m,
            "t4UsableClearance_m": t4_usable_clearance_m,
            "meetsT4Clearance": meets_t4_clearance,
            "estimatedCyclesPerCharge": cycles_per_charge,
        },
        "deckLevelingAndLocks": {
            "levelingPressure_Pa": level_pressure_pa,
            "lateralRestraintForce_N": lat_force_n,
            "twistLockShearStress_Pa": lock_shear_pa,
            "twistLockShearSafetyFactor": lock_sf,
        },
    }
    exclusions = [
        "4-axle Ackermann/crab steering tire scrub and multi-body suspension load equalization",
        "crane slew interlock latency and +/-15 mm optical docking metrology calibration",
        "chassis torsional twist over uneven site slabs and highway licensing",
    ]
    limitations = [
        "Quasi-static multi-axle load distribution, half-length inter-bogie beam screen, and grade traction balance.",
        "Values remain unreviewed concept targets; carrier steering, braking, and structural FEA remain TBD.",
    ]
    contradictions: list[str] = []
    if not meets_t4_clearance:
        contradictions.append("ENG-C02")
    return results, contradictions, exclusions, limitations


def _calc_crawler_m2(q: dict[str, dict[str, EngineeringValue]]) -> tuple[dict[str, Any], list[str], list[str], list[str]]:
    g, sc, ps = q["geometry"], q["stabilityAndConflict"], q["powerAndSafety"]
    length = g["length_m"].value
    width = g["width_m"].value
    diag = _finite(math.hypot(length, width), "M2 plan diagonal")
    pinch_margin = _sum("straight pinch margin", g["pinchWidth_m"].value, -diag)
    # Exact ENG-C07 orthogonal inner-corner formula synced with acms_alignment.py:
    # R_in = R_c - width/2 vs orthogonal inner corner distance (R_c - corridor_w/2) * sqrt(2).
    corridor_w = g["markedCorridorWidth_m"].value
    rc = g["acc006TurnRadius_m"].value
    r_in = _sum("swept inner arc radius", rc, -_quotient("half width", width, 2.0))
    r_out = _finite(math.hypot(rc + width / 2.0, length / 2.0), "swept outer arc radius")
    inner_corner_radius = _product("orthogonal inner corner radius", _sum("rc - corridor/2", rc, -_quotient("half corridor", corridor_w, 2.0)), math.sqrt(2.0))
    inner_corner_clearance_m = _sum("orthogonal corner clearance", r_in, -inner_corner_radius)

    # Stability: comparing DD02 80 kg vs DD06 150 kg base mass against 8 kg vs 20 kg arm load
    arm_r = sc["armReachFromFrontAxle_m"].value
    cg_b = sc["baseCgBehindFrontAxle_m"].value
    tip_sf_80_8 = _quotient("tip SF (80 kg base, 8 kg arm)", _product("M_res_80", sc["dd02BaseMass_kg"].value, cg_b), _product("M_ot_8", sc["dd06ArmPayload_kg"].value, arm_r))
    tip_sf_80_20 = _quotient("tip SF (80 kg base, 20 kg arm)", _product("M_res_80", sc["dd02BaseMass_kg"].value, cg_b), _product("M_ot_20", sc["dd02ClimberPayload_kg"].value, arm_r))
    tip_sf_150_8 = _quotient("tip SF (150 kg base, 8 kg arm)", _product("M_res_150", sc["dd06BaseMass_kg"].value, cg_b), _product("M_ot_8", sc["dd06ArmPayload_kg"].value, arm_r))
    tip_sf_150_20 = _quotient("tip SF (150 kg base, 20 kg arm)", _product("M_res_150", sc["dd06BaseMass_kg"].value, cg_b), _product("M_ot_20", sc["dd02ClimberPayload_kg"].value, arm_r))

    v0 = ps["maxGallerySpeed_mps"].value
    sf0_stop_m = _sum(
        "SF0 stopping distance",
        _product("v0*t_resp", v0, ps["sf0ResponseTime_s"].value),
        _quotient("v0^2/2a", v0 * v0, _product("2*a", 2.0, ps["sf0BrakeDecel_mps2"].value)),
    )
    dock_power_w = _product("dock input power", ps["dockVoltage_V"].value, ps["dockCurrent_A"].value, ps["chargeEfficiency"].value)
    shift_energy_j = _product("shift energy", ps["averageShiftPower_W"].value, ps["shiftDuration_s"].value)
    recharge_time_s = _quotient("dock recharge duration", shift_energy_j, dock_power_w)

    contradictions: list[str] = []
    if (
        sc["dd06BaseMass_kg"].value != sc["dd02BaseMass_kg"].value
        or sc["dd02ClimberPayload_kg"].value != sc["dd06ArmPayload_kg"].value
    ):
        contradictions.append("ENG-C03")
    if inner_corner_clearance_m < 0.0:
        contradictions.append("ENG-C07")

    corner_tag = "CLASH" if inner_corner_clearance_m < 0.0 else "OK"
    results = {
        "headlineMetric": (
            f"Diag {diag:.4f} m ({pinch_margin * 1000.0:+.1f} mm pinch; "
            f"{inner_corner_clearance_m * 1000.0:+.1f} mm orthogonal corner {corner_tag}); "
            f"tip SF {tip_sf_80_20:.2f} (80kg/20kg)"
        ),
        "galleryClearance": {
            "planDiagonal_m": diag,
            "straightPinchClearance_m": pinch_margin,
            "clearsStraightPinch": pinch_margin > 0.0,
            "sweptInnerArcRadius_m": r_in,
            "sweptOuterArcRadius_m": r_out,
            "orthogonalInnerCornerRadius_m": inner_corner_radius,
            "orthogonalInnerCornerClearance_m": inner_corner_clearance_m,
            "orthogonalCornerClash": inner_corner_clearance_m < 0.0,
        },
        "stabilityAndMassConflict": {
            "baseMassDiscrepancy_kg": _sum("mass delta", sc["dd06BaseMass_kg"].value, -sc["dd02BaseMass_kg"].value),
            "payloadDiscrepancy_kg": _sum("payload delta", sc["dd02ClimberPayload_kg"].value, -sc["dd06ArmPayload_kg"].value),
            "tipSafetyFactor_80kgBase_8kgArm": tip_sf_80_8,
            "tipSafetyFactor_80kgBase_20kgArm": tip_sf_80_20,
            "tipSafetyFactor_150kgBase_8kgArm": tip_sf_150_8,
            "tipSafetyFactor_150kgBase_20kgArm": tip_sf_150_20,
        },
        "powerAndSafety": {
            "sf0StoppingDistance_m": sf0_stop_m,
            "effectiveDockChargePower_W": dock_power_w,
            "shiftEnergyDemand_J": shift_energy_j,
            "fullDockRechargeTime_s": recharge_time_s,
        },
    }
    exclusions = [
        "dynamic manipulator inertia during emergency stop and multi-axis inverse kinematics",
        "48 V LFP cell thermal propagation and gallery floor finish slip resistance",
        "corpus redesign resolving ENG-C03 or ENG-C07 (tracked separately from R0 baseline)",
    ]
    limitations = [
        "Rigid-body 2D plan envelope and static tip-over moment screen faithfully modeling the R0 corpus dimensions.",
        "Explicitly surfaces ENG-C03 (80 vs 150 kg base; 8 vs 20 kg arm) and ENG-C07 (inner-corner clash) without mutating projects/acms01/.",
    ]
    return results, contradictions, exclusions, limitations


def _calc_rail_arm01(q: dict[str, dict[str, EngineeringValue]]) -> tuple[dict[str, Any], list[str], list[str], list[str]]:
    r, aa, cs = q["railStructure"], q["anchorsAndArrest"], q["ceilingStack"]
    sec = _hss_section_properties(r["railOuterHeight_m"].value, r["railOuterWidth_m"].value, r["railWallThickness_m"].value, "rail-arm01.rail")
    total_load_n = _product("total suspended weight", _sum("payload+tare", r["payloadMass_kg"].value, r["trolleyAndArmTare_kg"].value), STANDARD_GRAVITY_MPS2)
    per_rail_n = _quotient("per-rail load", total_load_n, r["railCount"].value)
    span = r["railSpan_m"].value
    m_rail = _quotient("rail midspan moment", _product("W*L", per_rail_n, span), 4.0)
    sigma_b = _quotient("rail bending stress", m_rail, sec["Sx_m3"])
    util = _quotient("rail yield utilization", sigma_b, r["yieldStrength_Pa"].value)
    defl = _quotient("rail midspan deflection", _product("W*L^3", per_rail_n, span, span, span), _product("48*E*Ix", 48.0, r["elasticModulus_Pa"].value, sec["Ix_m4"]))
    l_over_360 = _quotient("L/360 limit", span, 360.0)

    payload_n = _product("payload weight", r["payloadMass_kg"].value, STANDARD_GRAVITY_MPS2)
    cantilever_m = _product("cantilever overturning moment", payload_n, r["cantileverReach_m"].value)
    # Distributed across stanchions spaced at anchorPitch_m along railSpan_m (at least 2 stanchions)
    span_per_pitch = _quotient("rail span / anchor pitch", span, aa["anchorPitch_m"].value)
    try:
        stanchion_pairs = max(2.0, float(math.floor(span_per_pitch)) + 1.0)
    except OverflowError as exc:
        raise ConfigError(f"rail-arm01 stanchion count overflow: {exc}") from exc
    upper_anchor_tension_n = _quotient(
        "upper M8 anchor tension",
        _quotient("moment per stanchion", cantilever_m, 2.0),
        aa["stanchionVerticalAnchorSpan_m"].value,
    )
    anchor_sf = _quotient("M8 printed-wall anchor pullout factor", aa["m8PrintedWallPulloutCapacity_N"].value, upper_anchor_tension_n)

    # Catch-line dynamic arrest peak force F_peak = W * (1 + sqrt(1 + 2*k*h / W))
    h_drop = aa["catchLineSlackDrop_m"].value
    k_line = aa["catchLineStiffness_N_per_m"].value
    daf = _finite(1.0 + math.sqrt(1.0 + _quotient("2*k*h/W", _product("2*k*h", 2.0, k_line, h_drop), total_load_n)), "catch-line dynamic amplification factor")
    arrest_peak_n = _product("catch-line arrest peak force", total_load_n, daf)

    required_height_m = _sum("required gallery height", cs["tallCartridgeHeight_m"].value, cs["railAndTrolleyStackHeight_m"].value, cs["bayOpeningClearance_m"].value)
    vertical_clearance_m = _sum("vertical ceiling clearance", cs["galleryClearHeight_m"].value, -required_height_m)

    contradictions: list[str] = []
    if vertical_clearance_m < 0.0:
        contradictions.append("ENG-C04")
    if anchor_sf < 2.0:
        contradictions.append("ACC-014")

    results = {
        "headlineMetric": (
            f"Rail util {util:.2f}; M8 anchor tension {upper_anchor_tension_n:.0f} N (SF {anchor_sf:.2f}); "
            f"ceiling stack margin {vertical_clearance_m * 1000.0:.0f} mm ({'CLASH ENG-C04' if vertical_clearance_m < 0 else 'OK'})"
        ),
        "railBending": {
            "section": sec,
            "totalSuspendedLoad_N": total_load_n,
            "midspanBendingMoment_Nm": m_rail,
            "bendingStress_Pa": sigma_b,
            "yieldUtilization": util,
            "midspanDeflection_m": defl,
            "lOver360Limit_m": l_over_360,
            "withinLOver360": defl <= l_over_360,
        },
        "wallAnchorsAndArrest": {
            "stanchionCountAlongSpan": int(stanchion_pairs),
            "cantileverOverturningMoment_Nm": cantilever_m,
            "upperM8AnchorTension_N": upper_anchor_tension_n,
            "anchorPulloutSafetyFactor": anchor_sf,
            "meetsAnchorPulloutSF2p0": anchor_sf >= 2.0,
            "catchLineDynamicAmplification": daf,
            "catchLinePeakArrestLoad_N": arrest_peak_n,
        },
        "ceilingStackClearance": {
            "galleryClearHeight_m": cs["galleryClearHeight_m"].value,
            "requiredStackHeight_m": required_height_m,
            "verticalClearanceMargin_m": vertical_clearance_m,
            "ceilingStackClash": vertical_clearance_m < 0.0,
        },
    }
    exclusions = [
        "cracked printed-concrete cone breakout FEA and cyclic anchor fatigue (ACC-014)",
        "multi-DOF arm servo torque ripple and tool-magazine changeover collision checks",
        "corpus redesign resolving ENG-C04 gallery height (tracked separately from R0 baseline)",
    ]
    limitations = [
        "Simply supported rail bending, 2-stanchion conservative cantilever moment sharing, and 1-DOF elastic catch-line arrest.",
        "Explicitly surfaces ENG-C04 (2,100 mm ceiling vs cartridge + rail stack clash) and ACC-014 M8 pullout boundary.",
    ]
    return results, contradictions, exclusions, limitations


_CALCULATORS = {
    "printer01": _calc_printer01,
    "batcher01": _calc_batcher01,
    "carrier01": _calc_carrier01,
    "crawler-m2": _calc_crawler_m2,
    "rail-arm01": _calc_rail_arm01,
}


def calculate_acms_hardware_analysis(model: AcmsHardwareAnalysisInput) -> dict[str, Any]:
    normalized = _normalize_groups(model.quantities, model.spec.machine_key)
    results, contradictions, exclusions, limitations = _CALCULATORS[model.spec.machine_key](model.quantities)
    return {
        "analysisId": model.spec.analysis_id,
        "equipmentId": model.spec.equipment_id,
        "machineKey": model.spec.machine_key,
        "analysisType": model.spec.analysis_type,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "traceIds": list(model.trace_ids),
        "inputSha256": _input_sha256(normalized),
        "normalizedInput": normalized,
        "model": {
            "gravity_mps2": STANDARD_GRAVITY_MPS2,
            "hardwarePackageDir": model.spec.hardware_dir,
            "conceptScadPath": model.spec.scad_concept_rel,
            "bomPath": model.spec.bom_rel,
        },
        "results": results,
        "surfacedContradictions": contradictions,
        "exclusions": exclusions,
        "limitations": limitations,
    }


def has_screen_budget_exceedance(result: dict[str, Any]) -> bool:
    """Return True when an ACMS Tier A SI screen exceeds a modeled concept budget/limit."""
    key = result.get("machineKey")
    res = result.get("results", {})
    if key == "printer01":
        return bool(
            res.get("railDeflectionAndStress", {}).get("deflectionExceedsRepeatabilityBudget")
            or not res.get("bridgeDriveAndWind", {}).get("meetsWindOverturning1p5", True)
            or not res.get("extrusionAndPower", {}).get("withinPeakPowerBudget", True)
        )
    if key == "batcher01":
        return bool(
            not res.get("siloAndColumns", {}).get("withinConcreteBearingLimit", True)
            or res.get("windStability", {}).get("anchorUpliftRequiredOnEmptySilo")
            or not res.get("pumpAndPower", {}).get("withinConnectedLoadBudget", True)
            or not res.get("pumpAndPower", {}).get("pressureDropWithinPumpDischarge", True)
        )
    if key == "carrier01":
        return bool(
            res.get("chassisAndAxles", {}).get("spineYieldUtilization", 0.0) >= 1.0
            or not res.get("chassisAndAxles", {}).get("withinLOver400", True)
            or not res.get("mobilityAndEnergy", {}).get("withinTractionMotorPower", True)
            or res.get("mobilityAndEnergy", {}).get("downhillStoppingDistance_m") is None
            or not res.get("mobilityAndEnergy", {}).get("meetsT4Clearance", True)
        )
    if key == "crawler-m2":
        return bool(
            not res.get("galleryClearance", {}).get("clearsStraightPinch", True)
            or res.get("galleryClearance", {}).get("orthogonalCornerClash")
        )
    if key == "rail-arm01":
        return bool(
            not res.get("railBending", {}).get("withinLOver360", True)
            or not res.get("wallAnchorsAndArrest", {}).get("meetsAnchorPulloutSF2p0", True)
            or res.get("ceilingStackClearance", {}).get("ceilingStackClash")
        )
    return False


def build_acms_hardware_suite_envelope(all_results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": "open-construction-equipment/acms-hardware-suite/1",
        "schemaVersion": "1.0.0",
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "machineCount": len(all_results),
        "machines": all_results,
    }


def run_all_acms_hardware_analyses(data_root: str | Path) -> dict[str, dict[str, Any]]:
    root = Path(data_root)
    out: dict[str, dict[str, Any]] = {}
    for spec in ACMS_HARDWARE_PACKAGES:
        confined = resolve_confined_file(root, spec.input_rel, missing_ok=False)
        assert confined is not None
        out[spec.machine_key] = calculate_acms_hardware_analysis(
            load_acms_hardware_input(confined, expected_machine=spec.machine_key)
        )
    return out


def acms_hardware_result_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def write_acms_hardware_result(result: dict[str, Any], output_dir: str | Path) -> Path:
    destination = Path(output_dir)
    return atomic_write_bytes(
        destination / "result.json",
        acms_hardware_result_json(result).encode("ascii"),
    )


__all__ = [
    "ACMS_HARDWARE_PACKAGES",
    "ACMS_HW_SCHEMA_INPUT",
    "ACMS_HW_SCHEMA_RESULT",
    "ACMS_PACKAGES_BY_EQUIPMENT_ID",
    "ACMS_PACKAGES_BY_KEY",
    "AcmsHardwareAnalysisInput",
    "AcmsHardwarePackageSpec",
    "acms_hardware_result_json",
    "build_acms_hardware_suite_envelope",
    "calculate_acms_hardware_analysis",
    "has_screen_budget_exceedance",
    "load_acms_hardware_input",
    "parse_acms_hardware_input",
    "run_all_acms_hardware_analyses",
    "write_acms_hardware_result",
]
