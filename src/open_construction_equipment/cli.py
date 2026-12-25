# SPDX-License-Identifier: Apache-2.0
"""Host-only command-line interface; no hardware I/O or deployment operations."""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
from pathlib import Path
import stat
import sys
from typing import Any, Sequence

from .acms_io import (
    atomic_write_bytes as _acms_atomic_write_bytes,
    check_anchored_parent_symlinks,
    html_mismatch_detail,
    validate_html_out_path,
)
from .config import ConfigError, parse_json_text
from .resources import default_data_root

_DEFAULT_OPERATING_CYCLE_DAYS = 7
_MAX_OPERATING_CYCLE_DAYS = 30


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


def _atomic_write_bytes(target: Path, raw: bytes, *, root: Path | None = None) -> Path:
    return _acms_atomic_write_bytes(target, raw, root=root, prefix=".oce-cli-")


def _atomic_write_text(
    target: Path,
    content: str,
    *,
    encoding: str = "ascii",
    root: Path | None = None,
) -> Path:
    return _atomic_write_bytes(target, content.encode(encoding), root=root)


def _run_acms_studio_html_cli(
    *,
    target_root: Path,
    default_rel: str,
    out_arg: Path | None,
    check_mode: bool,
    json_mode: bool,
    label: str,
    build_bundle: Callable[[], dict[str, Any]],
    render_html: Callable[[dict[str, Any], Path], str],
    serialize_json: Callable[[dict[str, Any]], str],
    on_bundle_ready: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[int, dict[str, Any] | None, Path | None]:
    """Shared validate-before-render check/write helper for ACMS-01 studio subcommands."""
    if check_mode and out_arg is not None:
        raise ConfigError("--check and --out cannot be combined")

    if check_mode:
        target_path = target_root / default_rel
        path_err = validate_html_out_path(target_path, root=target_root)
        if path_err is not None:
            raise ConfigError(path_err)
        try:
            target_path.lstat()
        except FileNotFoundError:
            print(f"DRIFT: missing HTML output: {target_path}", file=sys.stderr)
            return 1, None, target_path
        except OSError as exc:
            raise ConfigError(f"cannot stat {target_path}: {exc}") from exc
        actual = target_path.read_bytes()
        bundle = build_bundle()
        if on_bundle_ready is not None:
            on_bundle_ready(bundle)
        html_text = render_html(bundle, target_path)
        if not html_text.isascii():
            raise ValueError(f"rendered {label} HTML must be pure ASCII")
        expected = html_text.encode("ascii")
        if actual != expected:
            print(f"DRIFT: {html_mismatch_detail(target_path, actual, expected)}", file=sys.stderr)
            return 1, bundle, target_path
        if json_mode:
            sys.stdout.write(serialize_json(bundle))
        return 0, bundle, target_path

    out_path: Path | None = None
    if out_arg is not None:
        out_path = out_arg if out_arg.is_absolute() else Path.cwd() / out_arg
    elif not json_mode:
        out_path = target_root / default_rel

    if out_path is not None:
        path_err = validate_html_out_path(out_path, root=target_root)
        if path_err is not None:
            raise ConfigError(path_err)

    bundle = build_bundle()
    if on_bundle_ready is not None:
        on_bundle_ready(bundle)

    if out_path is not None:
        html_text = render_html(bundle, out_path)
        if not html_text.isascii():
            raise ValueError(f"rendered {label} HTML must be pure ASCII")
        out_path = _atomic_write_bytes(out_path, html_text.encode("ascii"), root=target_root)

    if json_mode:
        sys.stdout.write(serialize_json(bundle))
    return 0, bundle, out_path


def _run_mpg_analyze_cli(input_path: Path, output_dir: Path, as_json: bool) -> int:
    from .mpg_mechanics import (
        calculate_mpg_mechanics,
        load_mpg_mechanics_input,
        mpg_mechanics_result_json,
    )

    model = load_mpg_mechanics_input(input_path)
    result = calculate_mpg_mechanics(model)
    payload = mpg_mechanics_result_json(result)
    result_path = _atomic_write_text(output_dir / "result.json", payload, encoding="ascii")
    if as_json:
        sys.stdout.write(payload)
    else:
        r = result["results"]
        col = r["gantryColumnScreen"]
        hyd = r["hydraulicLift"]
        chn = r["chainHoistComparison"]
        wrw = r["wireRopeWinchComparison"]
        scr = r["trapezoidalScrewJackComparison"]
        latch = r["dropLatchArrestScreen"]
        fnd = r["foundationAndOverturningScreen"]
        print(
            f"AN-MPG-001A ({result['acceptanceStatus']} / {result['reviewStatus']}): "
            f"F_lift={r['liftLoad']['designLiftForce_N']} N; "
            f"AISC col SF={col['aiscBucklingScreenRatio']} (interior={col['interiorTwoBayColumnScreen']['aiscBucklingScreenRatio']}); "
            f"2:1 hyd={hyd['requiredOperatingPressure_MPa']} MPa / rodSF={hyd['rodEulerBucklingRatio']} / "
            f"{hyd['motorElectricalInputPower_W']} W vs chain={chn['motorElectricalInputPower_W']} W / "
            f"winch={wrw['motorElectricalInputPower_W']} W / screw={scr['motorElectricalInputPower_W']} W (0 L fluid); "
            f"oilHeatFullCycle={hyd['oilHeatRejectedFullCycle_kJ']} kJ, lowerPE={hyd['loweringPotentialEnergy_kJ']} kJ; "
            f"LC-MPG-007 latchSF={latch['pawlShearSafetyRatio']}, LC-MPG-008 bearingSF={fnd['twoLevelBearingSafetyRatio']}; "
            f"UHMWPE shuttle friction cut {r['horizontalShuttle']['frictionForceReduction_pct']}%"
        )
        print(f"Report: {result_path}")
        print("CONCEPT ONLY — synthetic SI screening arithmetic; no physical validation or fabrication release.")
    return 0


def _run_mpg_sim_cli(input_path: Path, output_dir: Path, as_json: bool) -> int:
    from .mpg_sim import (
        export_mpg_sim,
        load_mpg_sim_input,
        mpg_sim_result_json,
    )

    scenario = load_mpg_sim_input(input_path)
    bundle = export_mpg_sim(scenario, output_dir)
    result = bundle["result"]
    payload = mpg_sim_result_json(result)
    if as_json:
        sys.stdout.write(payload)
    else:
        gs = result["gridSummary"]
        pt = result["powerAndThermal"]
        tb = pt["reservoirThermalBalance"]
        si = result["safetyInterlockSummary"]
        print(
            f"AN-MPG-002A ({result['acceptanceStatus']} / {result['reviewStatus']}): "
            f"scenario={result['scenarioId']} ({gs['levels']}Lx{gs['bays']}B {gs['driveArchitecture']}); "
            f"reqs={gs['completedRequests']}/{gs['totalRequests']}, moves={gs['totalMoves']}; "
            f"peakHPU={pt['peakActiveHpuPower_W']}/{pt['hpuNominalRating_W']} W; "
            f"peakOil={tb['peakOilTemp_C']} C (closureErr={tb['energyBalanceClosureError_J']} J); "
            f"violations={si['mutualExclusionViolations']}/{si['doubleOccupancyViolations']}"
        )
        print(f"Artifacts: {', '.join(a['filename'] for a in bundle['artifacts'])} in {output_dir}")
        print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — synthetic puzzle/interlock/thermal/MJCF simulation; not physically validated or released.")
    return 0


def _run_mpg_detail_cli(input_path: Path, output_dir: Path, as_json: bool) -> int:
    from .mpg_detail import export_mpg_detail, mpg_detail_result_json

    bundle = export_mpg_detail(input_path, output_dir)
    res = bundle["result"]
    payload = mpg_detail_result_json(res)
    if as_json:
        sys.stdout.write(payload)
    else:
        dl = res["dropLatchDetail"]
        hm = res["hydraulicManifold"]
        print(
            f"AN-MPG-003A ({res['acceptanceStatus']} / {res['reviewStatus']}): "
            f"pawl lock {dl['fullStrokeLockTime_ms']} ms < drop {dl['gravityFreeDropTime_ms']} ms; "
            f"CBV {hm['counterbalanceCrackingSetting_MPa']} MPa / pan {hm['secondaryDripPanMinimumVolume_L']} L; "
            f"FMEA={len(res['componentFmea'])} items"
        )
        print(f"Artifacts: {', '.join(a['filename'] for a in bundle['artifacts'])} in {output_dir}")
        print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — synthetic connection/pawl/manifold/FMEA drawings; not for fabrication.")
    return 0


def _run_mpg_bench_cli(
    input_path: Path, records_path: Path, output_dir: Path, as_json: bool, require_pass: bool,
) -> int:
    from .mpg_bench import (
        MPG_BENCH_DRAWING_FILE,
        export_mpg_bench,
        governing_chain_life,
        load_mpg_bench_records,
        mpg_bench_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    model = load_mpg_mechanics_input(input_path)
    records = load_mpg_bench_records(records_path)
    res, _, _ = export_mpg_bench(model, records, output_dir)
    ra = res["recordAnalysis"]
    if as_json:
        sys.stdout.write(mpg_bench_result_json(res))
    else:
        from .mpg_bench_report import format_limit

        ch = res["chainFatigueAndWear"]["verticalLiftChain"]
        _, life_years = governing_chain_life(ch)
        print(
            f"AN-MPG-004A ({res['acceptanceStatus']} / {res['reviewStatus']}) "
            f"chain governing={ch['governingRetirementMode']} ({life_years} yr) "
            f"bench runs={ra['runsSupplied']}/{ra['runsRequired']} allGatesPass={ra['allGatesPass']} "
            f"({ra['dataProvenance']})"
        )
        for name, info in ra["gateDiagnostics"].items():
            print(f"{ra['gateStatus'][name]} {name} ({info['runsSupplied']}/{info['runsRequired']})")
            if info["missingRunIds"]:
                print(f"  Missing runs: {', '.join(info['missingRunIds'])}")
            for check in info["checks"]:
                if not check["passed"]:
                    print(f"  {check['runId']} {check['field']}={check['observed']} "
                          f"(expected {format_limit(check)})")
        print(f"Artifacts: result.json, report.html, {MPG_BENCH_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. No physical validation or fabrication release.")
    return 1 if require_pass and not ra["allGatesPass"] else 0


def _run_mpg_electrical_cli(
    input_path: Path, electrical_input_path: Path, output_dir: Path, as_json: bool,
) -> int:
    from .mpg_electrical import (
        MPG_ELECTRICAL_DRAWING_FILE,
        export_mpg_electrical,
        load_mpg_electrical_input,
        mpg_electrical_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    elec_model = load_mpg_electrical_input(electrical_input_path)
    res, _, _ = export_mpg_electrical(mech_model, elec_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_electrical_result_json(res))
    else:
        mains = res["mainsAndPowerDistribution"]
        vfd = res["vfdBrakingAndHardStop"]
        lc = res["lightCurtainAndEnvelopeSafety"]
        sm = res["sensorValidityMatrix"]
        print(
            f"AN-MPG-005A ({res['acceptanceStatus']} / {res['reviewStatus']} / protection={res['protectionSettingsStatus']}) "
            f"seqPeak={mains['sequentialInterlockPeakCurrent_A']} A vDrop={mains['hpuTotalVoltageDrop_pct']}% "
            f"bleed={mains['vfdDcBusBleedChopperTime_s']} s hardStopSF={vfd['hardStopAnchorShearSafetyRatio']}x "
            f"curtainSetback={lc['governingRequiredSetback_mm']} mm (margin {lc['setbackMargin_mm']:+.1f} mm) "
            f"sensors={sm['bomSensorTotalCount']}"
        )
        print(f"Artifacts: result.json, {MPG_ELECTRICAL_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. No physical validation, PL/SIL certification, or fabrication release.")
    return 0


def _run_mpg_frame_cli(
    input_path: Path,
    dining_scenario_path: Path,
    tower_scenario_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_frame import (
        MPG_FRAME_DRAWING_FILE,
        export_mpg_frame,
        mpg_frame_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_sim import load_mpg_sim_input

    mech_model = load_mpg_mechanics_input(input_path)
    dining_model = load_mpg_sim_input(dining_scenario_path)
    tower_model = load_mpg_sim_input(tower_scenario_path)
    res, _, _ = export_mpg_frame(mech_model, dining_model, tower_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_frame_result_json(res))
    else:
        ps = res["portalFrameSummary"]
        c2u = res["portalFrameCases"]["twoLevelUnbracedSway"]
        c2b = res["portalFrameCases"]["twoLevelBraced"]
        c4u = res["portalFrameCases"]["fourLevelTowerUnbracedSway"]
        c4b = res["portalFrameCases"]["fourLevelTowerBraced"]
        r2 = res["degradedSingleBayRecovery"]["scenarios"]["diningRush2L3B"]
        r4 = res["degradedSingleBayRecovery"]["scenarios"]["tower4L2B"]
        print(
            f"AN-MPG-006A ({res['acceptanceStatus']} / {res['reviewStatus']} / structural={res['structuralDesignStatus']}) "
            f"2L drift {c2u['maxLateralDrift_mm']:.2f}->{c2b['maxLateralDrift_mm']:.2f} mm ({ps['twoLevelDriftReductionFactor']:.1f}x) "
            f"4L drift {c4u['maxLateralDrift_mm']:.2f}->{c4b['maxLateralDrift_mm']:.2f} mm ({ps['fourLevelTowerDriftReductionFactor']:.1f}x) "
            f"maxResidual={ps['maxEquilibriumResidualAcrossCases_N']:.2e} N "
            f"worstDegraded 2L={r2['worstCaseEvacuableVehicles']}/{r2['totalParkedVehicles']} (Bay {r2['worstCaseFaultBay']} {r2['worstCaseFaultMode']}) "
            f"4L={r4['worstCaseEvacuableVehicles']}/{r4['totalParkedVehicles']} (Bay {r4['worstCaseFaultBay']} {r4['worstCaseFaultMode']})"
        )
        print(f"Artifacts: result.json, {MPG_FRAME_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001 remains TBD; no physical validation or fabrication release.")
    return 0


def _run_mpg_lift_sync_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_lift_sync import (
        MPG_LIFT_SYNC_DRAWING_FILE,
        export_mpg_lift_sync,
        mpg_lift_sync_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    res, _, _ = export_mpg_lift_sync(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_lift_sync_result_json(res))
    else:
        pg = res["palletGrillageScreen"]["summary"]
        ls = res["dualCylinderSyncAndBinding"]
        hb = ls["hoseBurstTransientScreen"]
        gb = ls["guideShoeBindingScreen"]
        wc = res["wheelChockRetentionScreen"]["summary"]
        print(
            f"AN-MPG-007A ({res['acceptanceStatus']} / {res['reviewStatus']} / "
            f"hydSync={res['hydraulicSyncDesignStatus']} / pallet={res['palletStructuralStatus']}) "
            f"govSide={pg['governingSideEccentricityFactor']:.4f}x ({pg['governingSideEccentricityCase']}) "
            f"govDefl={pg['governingStringerDeflection_mm']:.2f} mm "
            f"hoseBurstSkew={hb['worstCaseTransientSkew_mm']:.2f} mm (pawlMargin={hb['remainingPawlOverlapMargin_mm']:.1f} mm) "
            f"H0.9mSeizedB={gb['recommendedHeightSeizedRollerBindingIndex']:.3f} "
            f"chock90mmSuvCrashSF={wc['cadMatched90mmSuvCrashSafetyRatio']:.2f}x"
        )
        print(f"Artifacts: result.json, {MPG_LIFT_SYNC_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-HYD-002 and DI-MPG-STR-001 remain TBD; no physical validation or fabrication release.")
    return 0


def _run_mpg_safety_case_cli(
    root_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_safety_case import (
        MPG_SAFETY_CASE_DRAWING_FILE,
        export_mpg_safety_case,
        mpg_safety_case_result_json,
    )

    res, _, _ = export_mpg_safety_case(root_path, output_dir)
    if as_json:
        sys.stdout.write(mpg_safety_case_result_json(res))
    else:
        fs = res["faultTreeAnalysis"]["summary"]
        mc = res["interlockStateMachineModelCheck"]
        cov = res["crossRegisterTraceability"]["coverageSummary"]
        print(
            f"AN-MPG-008A ({res['acceptanceStatus']} / {res['reviewStatus']} / "
            f"cert={res['functionalSafetyCertificationStatus']}) "
            f"FTA={fs['totalMinimalCutSets']} MCS ({fs['totalTruthTableCombinationsVerified']} 2^n rows OK; "
            f"TE1-3 minOrd={fs['hardwareInterlockTopEventsMinCutSetOrder']}; "
            f"TE4 order1={fs['structuralSinglePointOrder1CutSetsSurfacedInTe4']}) "
            f"modelCheck={mc['invariantsPassed']}/{mc['invariantsEvaluated']} ({mc['totalTransitionsChecked']} tr, {mc['counterexamplesFound']} CE) "
            f"traceability={cov['hazardsTotal']}HZ/{cov['safetyRequirementsTotal']}SR/{cov['qcGatesTotal']}QC (broken={cov['brokenCrossReferencesCount']})"
        )
        print(f"Artifacts: result.json, {MPG_SAFETY_CASE_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. NOT_CERTIFIED_PL_SIL_TBD; all physical gates remain open and unreleased.")
    return 0


def _run_mpg_foundation_cli(
    input_path: Path,
    dining_scenario_path: Path,
    tower_scenario_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_foundation import (
        MPG_FOUNDATION_DRAWING_FILE,
        export_mpg_foundation,
        mpg_foundation_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_sim import load_mpg_sim_input

    mech_model = load_mpg_mechanics_input(input_path)
    dining_model = load_mpg_sim_input(dining_scenario_path)
    tower_model = load_mpg_sim_input(tower_scenario_path)
    res, _, _ = export_mpg_foundation(mech_model, dining_model, tower_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_foundation_result_json(res))
    else:
        fs = res["foundationSummary"]
        print(
            f"AN-MPG-009A ({res['acceptanceStatus']} / {res['reviewStatus']} / foundation={res['foundationDesignStatus']}) "
            f"fc={fs['concreteStrengthFc_MPa']:.0f} MPa coneEff={100.0 * fs['interior200mmConeOverlapEfficiency2Bolt']:.1f}% "
            f"braced4L200(punchDCR={fs['braced4LInterior200mmPunchingDcr']:.3f}, upliftIR={fs['braced4LInterior200mmUpliftAnchorIr']:.3f}) "
            f"unbraced4L200(IR={fs['unbraced4LInterior200mmAnchorIr']:.2f} FAIL) "
            f"maxBpRes={fs['maxBaseplateForceResidual_N']:.2e} N"
        )
        print(f"Artifacts: result.json, {MPG_FOUNDATION_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001 and LC-MPG-008 remain TBD; no geotechnical or PE foundation release.")
    return 0


def _run_mpg_erection_climate_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_erection_climate import (
        MPG_ERECTION_CLIMATE_DRAWING_FILE,
        export_mpg_erection_climate,
        mpg_erection_climate_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    res, _, _ = export_mpg_erection_climate(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_erection_climate_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-010A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['erectionAndClimateDesignStatus']}) "
            f"railSlot=+/-{sm['requiredGuideRailSlotAdjustment_mm']:.1f} mm (minWC=+{sm['minShimmedWorstCaseClearance_mm']:.2f} mm) "
            f"VG46floor={sm['isoVg46ColdStartFloor_C']:+.1f} C / HVLP32={sm['hvlpVg32ColdStartFloor_C']:+.1f} C "
            f"heater1.5kW={sm['heater1500wWarmupMinus20ToPlus10_min']:.1f} min "
            f"pawlStictionCap={sm['criticalPawlBreakawayStiction_N']:.1f} N "
            f"prop2xIR={sm['serviceProp2xProofH1Ir']:.3f}"
        )
        print(f"Artifacts: result.json, {MPG_ERECTION_CLIMATE_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001, DI-MPG-HYD-002, and TL-MPG-003/006 remain TBD; no erection or service release.")
    return 0


def _run_mpg_dynamics_fatigue_cli(
    input_path: Path,
    dining_scenario_path: Path,
    tower_scenario_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_dynamics_fatigue import (
        MPG_DYNAMICS_FATIGUE_DRAWING_FILE,
        export_mpg_dynamics_fatigue,
        mpg_dynamics_fatigue_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_sim import load_mpg_sim_input

    mech_model = load_mpg_mechanics_input(input_path)
    dining_model = load_mpg_sim_input(dining_scenario_path)
    tower_model = load_mpg_sim_input(tower_scenario_path)
    res, _, _ = export_mpg_dynamics_fatigue(mech_model, dining_model, tower_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_dynamics_fatigue_result_json(res))
    else:
        sm = res["summary"]
        pc = res["modalAndPDeltaDynamics"]["portalCases"]
        print(
            f"AN-MPG-011A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['dynamicsAndFatigueDesignStatus']}) "
            f"f1(2L={pc['twoLevelBraced']['mode1Frequency_Hz']:.2f} Hz, 4L={pc['fourLevelTowerBraced']['mode1Frequency_Hz']:.2f} Hz) "
            f"lamGain(2L={sm['twoLevelBracedBucklingFactorGain']:.1f}x, 4L={sm['fourLevelBracedBucklingFactorGain']:.1f}x) "
            f"pinGoodmanSF={sm['sheavePinGoodmanFactorOfSafety']:.2f} "
            f"1pawl50mmSet={sm['severe50mm1PawlPlasticSet_mm']:.2f} mm"
        )
        print(f"Artifacts: result.json, {MPG_DYNAMICS_FATIGUE_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001, DI-MPG-HYD-002, and LC-MPG-001..008 remain TBD; no structural/seismic release.")
    return 0


def _run_mpg_hydraulics_acoustics_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_hydraulics_acoustics import (
        MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE,
        export_mpg_hydraulics_acoustics,
        mpg_hydraulics_acoustics_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    res = export_mpg_hydraulics_acoustics(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_hydraulics_acoustics_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-012A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['hydraulicsAndAcousticsDesignStatus']}) "
            f"EStop15ms={sm['estopSlam15msPeakPressure_MPa']:.2f} MPa vs Soft150ms={sm['softClose150msPeakPressure_MPa']:.2f} MPa "
            f"maxInj={sm['maxFluidInjectionThresholdRatio']:.1f}x whipF={sm['maxDn16HoseWhipThrust_N']:.0f} N "
            f"shroudIL=-{sm['shroud50mmInsertionLoss_dBA']:.1f} dBA"
        )
        print(f"Artifacts: result.json, {MPG_HYDRAULICS_ACOUSTICS_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-HYD-002, LC-MPG-003/004, and SR-MPG-001/010/011 remain TBD; no hydraulic/acoustic release.")
    return 0


def _run_mpg_space_frame_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_space_frame import (
        MPG_SPACE_FRAME_DRAWING_FILE,
        export_mpg_space_frame,
        mpg_space_frame_result_json,
    )

    mech_model = load_mpg_mechanics_input(input_path)
    res = export_mpg_space_frame(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_space_frame_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-013A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['spaceFrameDesignStatus']}) "
            f"Rear-Only Dmax/Davg 2L={sm['rearOnly2l3bDeltaMaxOverDeltaAvg']:.2f} 4L={sm['rearOnly4l2bDeltaMaxOverDeltaAvg']:.2f} "
            f"-> C-Box 2L={sm['cBox2l3bDeltaMaxOverDeltaAvg']:.2f} 4L={sm['cBox4l2bDeltaMaxOverDeltaAvg']:.2f} | "
            f"Y-drift cut {sm['cBox2l3bYDriftReductionFactor']:.1f}x (2L) / {sm['cBox4l2bYDriftReductionFactor']:.1f}x (4L)"
        )
        print(f"Artifacts: result.json, {MPG_SPACE_FRAME_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001, LC-MPG-001/002/008, and SR-MPG-008 remain TBD; no structural/seismic release.")
    return 0


def _run_mpg_dispatch_queue_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_dispatch_queue import (
        MPG_DISPATCH_QUEUE_DRAWING_FILE,
        export_mpg_dispatch_queue,
        mpg_dispatch_queue_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    res = export_mpg_dispatch_queue(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_dispatch_queue_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-014A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['dispatchQueueDesignStatus']}) "
            f"M/G/1 parity={sm['mg1PollaczekKhinchineParityVerified']} (L/lW={sm['littlesLawRatio']:.6f}) | "
            f"2L max rate p95<=180s={sm['twoLevelSustainableRateP95Under180s_veh_per_hr']:.0f} vph, "
            f"p95<=300s={sm['twoLevelSustainableRateP95Under300s_veh_per_hr']:.0f} vph (4L={sm['fourLevelSustainableRateP95Under300s_veh_per_hr']:.0f} vph) | "
            f"45C p95 {sm['summer45cPassiveFifoP95Wait_s']:.0f}s -> {sm['summer45cActiveCoolerPreposP95Wait_s']:.0f}s "
            f"(-{sm['summer45cActiveCoolerPreposP95Reduction_pct']:.1f}%, 0 lockouts)"
        )
        print(f"Artifacts: result.json, {MPG_DISPATCH_QUEUE_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-CAP-001, DI-MPG-CYC-001, DI-MPG-ENV-D001, LC-MPG-004, and SR-MPG-010 remain TBD; no operational/permitting release.")
    return 0


def _run_mpg_fire_corrosion_carbon_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_fire_corrosion_carbon import (
        MPG_FIRE_CORROSION_CARBON_DRAWING_FILE,
        export_mpg_fire_corrosion_carbon,
        mpg_fire_corrosion_carbon_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    res = export_mpg_fire_corrosion_carbon(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_fire_corrosion_carbon_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-015A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['fireCorrosionCarbonDesignStatus']}) "
            f"Bare collapse: Pallet EV={sm['barePalletEvRunawayCollapse_min']:.1f}m ISO={sm['barePalletIso834Collapse_min']:.1f}m | "
            f"4L HSS220 ISO={sm['bare4lColumnIso834Collapse_min']:.1f}m -> 25mm Board R60={sm['board25mmAchievesR60BothColumns']} | "
            f"HDG 85um C5={sm['hdg85umLifeInC5_yr']:.1f}yr | EAF 2L={sm['twoLevelEafCarbonPerStall_kgCO2e']:.0f} kg/st (-{sm['twoLevelEafSavingsVsRcDeck_pct']:.1f}% vs RC)"
        )
        print(f"Artifacts: result.json, {MPG_FIRE_CORROSION_CARBON_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-STR-001, LC-MPG-001/002/008, and SR-MPG-008/009 remain TBD; zero UL/ASTM E119 listing, EPD, or release.")
    return 0


def _run_mpg_vehicle_ergonomics_cli(
    input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_vehicle_ergonomics import (
        MPG_VEHICLE_ERGONOMICS_DRAWING_FILE,
        export_mpg_vehicle_ergonomics,
        mpg_vehicle_ergonomics_result_json,
    )

    mech_model = load_mpg_mechanics_input(input_path)
    res = export_mpg_vehicle_ergonomics(mech_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_vehicle_ergonomics_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-016A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['vehicleErgonomicsDesignStatus']}) "
            f"2.6m Portal pinch={sm['baseline2LUnfoldedMirrorPinchCount']}/4 (SUV {sm['baseline2LMaxSuvLeftCylMirrorClearance_mm']:+.1f}mm) | "
            f"Bay0 Door: Fwd={sm['bay0ForwardMaxSuvDoorGap_mm']:.0f}mm -> Rev={sm['bay0ReverseMaxSuvDoorGap_mm']:.0f}mm | "
            f"Aisle SUV: Fwd={sm['baseline2LForwardMaxSuvAisle_m']:.2f}m -> Rev={sm['baseline2LReverseMaxSuvAisle_m']:.2f}m (2.8m={sm['mitigated2800ReverseMaxSuvAisle_m']:.2f}m) | "
            f"Ramp 0.6m EV batt={sm['stubRamp0p60mEvBatteryClearance_mm']:+.1f}mm -> 1.5m PASS={sm['standardRamp1p50mPassesAllVehicles']} | "
            f"Chock climb={sm['maxSuvChock90mmClimbThreshold_mps']:.2f}m/s ({sm['maxSuvChock90mmClimbThreshold_kph']:.1f}km/h)"
        )
        print(f"Artifacts: result.json, {MPG_VEHICLE_ERGONOMICS_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. DI-MPG-ENV-L001/D001/H001, DI-MPG-STR-001, and SR-MPG-005/006/008 remain TBD; zero OEM, ADA, or crash-barrier approval.")
    return 0


def _run_mpg_power_blackout_ev_cli(
    input_path: Path,
    electrical_input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_electrical import load_mpg_electrical_input
    from .mpg_mechanics import load_mpg_mechanics_input
    from .mpg_power_blackout_ev import (
        MPG_POWER_BLACKOUT_EV_DRAWING_FILE,
        export_mpg_power_blackout_ev,
        mpg_power_blackout_ev_result_json,
    )

    mech_model = load_mpg_mechanics_input(input_path)
    elec_model = load_mpg_electrical_input(electrical_input_path)
    res = export_mpg_power_blackout_ev(mech_model, elec_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_power_blackout_ev_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-017A ({res['acceptanceStatus']} / {res['reviewStatus']} / design={res['powerBlackoutEvDesignStatus']}) "
            f"Blackout BFS: 2L={sm['twoLevelEvacTotalMoves']} moves ({sm['twoLevelEvacDcEnergy_kWh']:.4f}kWh, manual={sm['twoLevelManualRescuedOfFive']}/5) | "
            f"4L={sm['fourLevelEvacTotalMoves']} moves ({sm['fourLevelEvacDcEnergy_kWh']:.4f}kWh, manual={sm['fourLevelManualRescuedOfSeven']}/7) | "
            f"230V 1ph DOL={sm['residential230vDolVoltageDrop_pct']:.1f}% -> 16A+LFP={sm['residential230v16aWithLfpVoltageDrop_pct']:.2f}% (peak={sm['lfpSequentialPeakCurrent_A']:.1f}A) | "
            f"PV={sm['rooftopPvNameplate_kWp']:.1f}kWp (sleep -{sm['sleepModeEnergySavings_pct']:.1f}%) | "
            f"Dynamic EV 32A={sm['dynamic32aOvernightPerStall_kWh']:.1f}kWh / 63A={sm['dynamic63aOvernightPerStall_kWh']:.1f}kWh/stall"
        )
        print(f"Artifacts: result.json, {MPG_POWER_BLACKOUT_EV_DRAWING_FILE} in {output_dir}")
        print("SIMULATED_UNREVIEWED. IF-MPG-ELC-001/002, DI-MPG-HYD-P001, and SR-MPG-002/004/011 remain TBD; zero UL 9540/2594, IEEE 1547, or NEC approval.")
    return 0


def _run_mpg_interlock_v2_cli(
    input_path: Path,
    electrical_input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_electrical import load_mpg_electrical_input
    from .mpg_interlock_v2 import (
        MPG_INTERLOCK_V2_DRAWING_FILE,
        export_mpg_interlock_v2,
        mpg_interlock_v2_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    elec_model = load_mpg_electrical_input(electrical_input_path)
    res = export_mpg_interlock_v2(mech_model, elec_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_interlock_v2_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-018A ({res['acceptanceStatus']} / {res['reviewStatus']} / {res['certificationStatus']} / setpoints={res['v2SetpointStatus']}) "
            f"Upstream sync: {sm['upstreamParametersVerified']}/{sm['upstreamParametersVerified']} | "
            f"Model check: {sm['totalInvariantsPassed']}/{sm['totalInvariantsCount']} INV "
            f"({sm['totalTransitionsChecked']} tr, {sm['totalCounterexamplesFound']} CE; v1 rerun={sm['v1InvariantsPassed']}/7, v2={sm['v2InvariantsPassed']}/7) | "
            f"HIL scenarios: {sm['hilScenariosPassed']}/{sm['hilScenariosTotal']} matched"
        )
        print(f"Artifacts: result.json, {MPG_INTERLOCK_V2_DRAWING_FILE} in {output_dir}")
        print("SIMULATION-ONLY, NON-SAFETY-RATED HOST REFERENCE (NOT_CERTIFIED_PL_SIL_TBD). All v2 setpoints remain TBD.")
    return 0


def _run_mpg_interlock_reliability_cli(
    input_path: Path,
    electrical_input_path: Path,
    output_dir: Path,
    as_json: bool,
) -> int:
    from .mpg_electrical import load_mpg_electrical_input
    from .mpg_interlock_reliability import (
        MPG_INTERLOCK_RELIABILITY_DRAWING_FILE,
        export_mpg_interlock_reliability,
        mpg_interlock_reliability_result_json,
    )
    from .mpg_mechanics import load_mpg_mechanics_input

    mech_model = load_mpg_mechanics_input(input_path)
    elec_model = load_mpg_electrical_input(electrical_input_path)
    res = export_mpg_interlock_reliability(mech_model, elec_model, output_dir)
    if as_json:
        sys.stdout.write(mpg_interlock_reliability_result_json(res))
    else:
        sm = res["summary"]
        print(
            f"AN-MPG-019A ({res['acceptanceStatus']} / {res['reviewStatus']} / {res['certificationStatus']} / "
            f"data={res['reliabilityDataStatus']} / {res['bandLabelNotice']}) "
            f"Sync: {sm['upstreamParametersVerified']}/{sm['upstreamParametersVerified']} | "
            f"SFs: {sm['safetyFunctionsEvaluated']} (worst 1oo1={sm['worst1oo1SfId']} {sm['worst1oo1IndicativeBand']}, "
            f"worst 1oo2={sm['worst1oo2SfId']} {sm['worst1oo2IndicativeBand']}) | "
            f"Spurious 1oo1/1oo2: {sm['garageSpuriousTrips1oo1_per_yr']:.2f}/{sm['garageSpuriousTrips1oo2_per_yr']:.2f}/yr | "
            f"Proof-test gaps: {sm['proofTestGapCount']}"
        )
        print(f"Artifacts: result.json, {MPG_INTERLOCK_RELIABILITY_DRAWING_FILE} in {output_dir}")
        print(
            "SIMULATION-ONLY, NON-SAFETY-RATED RELIABILITY SCREEN (NOT_CERTIFIED_PL_SIL_TBD / "
            "INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM). All device failure rates remain synthetic TBD assumptions."
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oce",
        description="open-construction-equipment SIMULATION-ONLY host tools (OCE-CTL-01, OCE-MPG-01, BUNKER-01, ACMS-01, Catalog & 3D Showroom/CAM); never hardware control.",
    )
    parser.add_argument("--version", action="version", version="oce 0.5.0 (simulation/calculation-only)")
    subcommands = parser.add_subparsers(dest="command", required=True)
    data_root = default_data_root()
    validate = subcommands.add_parser("validate", help="validate source repository or installed runtime data")
    validate.add_argument("--json", action="store_true", help="emit the full validation report as JSON")
    validate.add_argument("--root", type=Path, default=None, help=argparse.SUPPRESS)
    simulate = subcommands.add_parser("simulate", help="run a deterministic synthetic mission on the host")
    simulate.add_argument("--config", type=Path, default=data_root / "configs/ctl01.simulation.json")
    simulate.add_argument("--mission", type=Path, default=data_root / "examples/missions/synthetic-yard.json")
    simulate.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/demo")
    simulate.add_argument("--json", action="store_true", help="emit the complete result JSON to stdout")
    maintenance = subcommands.add_parser("maintenance", help="calculate due items from proposed intervals and supplied records")
    maintenance.add_argument(
        "--platform",
        choices=("ctl01", "mpg01"),
        default="ctl01",
        help="platform default plan/records pair (default: ctl01)",
    )
    maintenance.add_argument(
        "--plan",
        type=Path,
        default=None,
        help="service-intervals.json path (overrides --platform default)",
    )
    maintenance.add_argument(
        "--records",
        type=Path,
        default=None,
        help="service history JSON path (overrides --platform default)",
    )
    maintenance.add_argument("--json", action="store_true", help="emit the full maintenance report as JSON")
    bom = subcommands.add_parser("bom", help="summarize the concept BOM by subsystem and safety criticality")
    bom.add_argument("--bom", type=Path, default=data_root / "hardware/ctl01/bom/ctl01-bom.csv")
    bom.add_argument("--json", action="store_true", help="emit the full BOM summary as JSON")
    analyze = subcommands.add_parser("analyze", help="run unreviewed synthetic OCE-CTL-01 or OCE-MPG-01 engineering calculations")
    analyze.add_argument(
        "--case",
        choices=("lc001", "lc002", "lc003", "hydraulic", "electrical-thermal", "mpg001", "brk001", "str001", "hyd002", "thm001"),
        default="lc001",
        help="synthetic analysis case (default: lc001; mpg001 aliases oce mpg-analyze; brk001/str001/hyd002/thm001 are CTL-01 TBD analytical sizing screens)",
    )
    analyze.add_argument(
        "--input",
        type=Path,
        default=None,
        help="strict SI synthetic input JSON; defaults to the selected --case",
    )
    analyze.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="report directory; defaults to builds/analysis/<case>",
    )
    analyze.add_argument("--json", action="store_true", help="emit the complete analysis result JSON to stdout")
    from .build_routes import PROJECTS

    build = subcommands.add_parser("build-plan", help="trace materials, machine gaps and blocked land/shipyard tasks")
    build.add_argument("--project", choices=tuple(PROJECTS), default="bunker")
    build.add_argument("--steel", choices=("ore", "scrap"), default="ore")
    build.add_argument("--control", choices=("native", "legacy", "manual"), default="native",
                       help="prefer machine autonomy, model a legacy kitting console, or keep specialists")
    build.add_argument("--without", action="append", default=[], metavar="ID",
                       help="simulate the absence of an equipment ID or HUM-01 (repeatable)")
    build.add_argument("--repeats", type=int, default=1, help="identical builds sharing a single catalog kit")
    build.add_argument("--haulers", type=int, default=1, help="site haulers in the land kit")
    build.add_argument("--earthworks", nargs="?", const="levelled", choices=("levelled", "heaped"),
                       help="compare bunker load and haul fleets with a reference skip (default levelled)")
    build.add_argument("--missing-receipt", type=int, help="hold the earthworks replay at this transfer (one-based)")
    build.add_argument("--shuttle-seconds", type=int, help="synthetic time from loading completion to hauler return")
    build.add_argument("--arm-load-case", type=Path, help="static cylinder and track loads on an arm cycle with earthworks")
    build.add_argument("--arm-cycle", type=Path, help="synthetic excavator reach and swept receiver clearance comparison")
    build.add_argument("--mission-case", type=Path, help="synthetic machine custody and authority replay for --earthworks")
    build.add_argument("--excavator-case", type=Path, help="synthetic working-range chart and pack for --earthworks")
    build.add_argument("--site-case", choices=("A", "B", "C"), help="anonymous land screen (default unknown)")
    build.add_argument("--loose-density-kg-m3", type=float, help="synthetic bunker spoil density for a trip lower bound")
    build.add_argument("--storeys", type=int, help="mansion storeys (2-100, default 3)")
    build.add_argument("--foundation", type=Path, help="synthetic mansion load and settlement comparison JSON")
    build.add_argument("--ground-case", type=Path, help="synthetic mansion investigation and storey monitoring JSON")
    build.add_argument("--frame-shop", type=Path, help="synthetic mansion steel cuts, inspections and kit custody")
    build.add_argument("--temporary-works", type=Path, help="synthetic bunker stage support and pump outage study")
    build.add_argument("--plate-shop", type=Path, help="synthetic ship plate layout, cutting and kit receipt")
    build.add_argument("--earthwork-costs", type=Path, help="compare rental and purchase for completed staged earthwork")
    build.add_argument("--backfill-case", type=Path, help="synthetic bunker stock reuse, placement and lift acceptance")
    build.add_argument("--quay-outfit", type=Path, help="synthetic accommodation factory, quay and loading checks")
    build.add_argument("--float-out-case", type=Path, help="synthetic dock flooding, stability and quay handoff study")
    build.add_argument("--dock-handling", type=Path, help="synthetic transporter, gantry and berth checks for a shipyard block plan")
    build.add_argument("--block-plan", type=Path, help="synthetic yard material, block and equipment schedule JSON")
    build.add_argument("--steel-flow", type=Path, help="synthetic ore/scrap recovery, rolling and steel receipts JSON")
    build.add_argument("--concrete-flow", type=Path, help="synthetic stock, load and placement records for a land project")
    build.add_argument("--yard", type=Path, help="synthetic vessel dock and block handling comparison JSON")
    build.add_argument("--output-dir", type=Path, help="defaults to builds/build-plan/<project>")
    build.add_argument("--json", action="store_true", help="also print the complete blocked plan as JSON")

    bunker = subcommands.add_parser("bunker", help="calculate a blocked synthetic BUNKER-01 quantity/dependency plan")
    bunker.add_argument("--input", type=Path, default=data_root / "examples/bunker/synthetic-bunker01.json")
    bunker.add_argument("--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv")
    bunker.add_argument("--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv")
    bunker.add_argument("--fleet-register", type=Path, default=data_root / "projects/bunker01/construction/fleet-register.csv")
    bunker.add_argument("--site-inputs", type=Path, default=data_root / "projects/bunker01/site-inputs.json")
    bunker.add_argument("--multilevel", action="store_true",
                        help="also write the synthetic multi-level construction-resource variant")
    bunker.add_argument("--multilevel-input", type=Path,
                        default=data_root / "examples/bunker/synthetic-bunker01-multilevel.json",
                        help="synthetic multi-level declaration used only with --multilevel")
    bunker.add_argument("--gate-evidence-ledger", action="store_true",
                        help="also write a read-only BG-001..BG-015 gate-evidence ledger; every gate remains unresolved")
    bunker.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/bunker01")
    bunker.add_argument("--json", action="store_true", help="emit the complete blocked synthetic plan JSON to stdout")
    compare = subcommands.add_parser(
        "compare-bunker-schedule", help="compare an archived package graph with the local work breakdown",
    )
    compare.add_argument("result", type=Path, help="BUNKER-01 result or downstream synthetic excerpt")
    physics = subcommands.add_parser("physics", help="run unreviewed synthetic multi-physics screening arithmetic")
    physics.add_argument("--input", type=Path, default=data_root / "examples/physics/synthetic-physics.json")
    physics.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/physics")
    physics.add_argument("--json", action="store_true", help="emit the complete physics result JSON to stdout")
    export_cad = subcommands.add_parser("export-cad", help="export six deterministic synthetic CAD/physics artifacts")
    export_cad.add_argument("--input", type=Path, default=data_root / "examples/cad/synthetic-scene.json")
    export_cad.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/cad")
    export_cad.add_argument("--json", action="store_true", help="emit the CAD artifact manifest JSON to stdout")
    powertrain = subcommands.add_parser("powertrain", help="compare synthetic battery, solar-hydrogen and fuel paths")
    powertrain.add_argument("--input", type=Path, default=data_root / "examples/powertrain/synthetic-microgrid.json")
    powertrain.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/powertrain")
    powertrain.add_argument("--json", action="store_true", help="emit the complete powertrain result JSON to stdout")
    site = subcommands.add_parser("site", help="screen anonymous parcels or adapt one anonymous existing site")
    site.add_argument("--mode", choices=("screen", "adapt"), default="screen")
    site.add_argument("--input", type=Path, default=None,
                      help="privacy-safe local-relative input; defaults to the selected synthetic mode")
    site.add_argument("--output-dir", type=Path, default=None,
                      help="report directory; defaults to builds/geohazard/<mode>")
    site.add_argument("--json", action="store_true", help="emit the complete anonymous site result JSON to stdout")
    economics = subcommands.add_parser("economics", help="compare synthetic DIY, rental and hybrid lifecycle costs")
    economics.add_argument("--input", type=Path, default=data_root / "examples/economics/synthetic-pathways.json")
    economics.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/economics")
    economics.add_argument("--json", action="store_true", help="emit the complete economics result JSON to stdout")
    operating_handoff = subcommands.add_parser(
        "operating-handoff",
        help="export synthetic recurring outdoor OCE-CTL-01 operating duty cycles separate from construction energy",
    )
    operating_handoff.add_argument(
        "--input", type=Path, default=data_root / "examples/operations/synthetic-operating-handoff.json",
    )
    operating_handoff.add_argument(
        "--manifest", type=Path, default=None,
        help="optional component-manifest.json to pin; its SHA-256 must match the canonical manifest computed from the supplied BUNKER-01 inputs",
    )
    operating_handoff.add_argument(
        "--bunker-input", type=Path, default=data_root / "examples/bunker/synthetic-bunker01.json",
    )
    operating_handoff.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
    )
    operating_handoff.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
    )
    operating_handoff.add_argument(
        "--fleet-register", type=Path, default=data_root / "projects/bunker01/construction/fleet-register.csv",
    )
    operating_handoff.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/operating-handoff")
    operating_handoff.add_argument(
        "--json", action="store_true", help="emit the complete operating-handoff JSON to stdout",
    )
    robot_interfaces = subcommands.add_parser(
        "robot-interfaces",
        help="export structured BUNKER-01 robot and humanoid work-package interfaces with CSV SHA-256 pins",
    )
    robot_interfaces.add_argument(
        "--register", type=Path, default=data_root / "projects/bunker01/construction/robot-interface-register.csv",
    )
    robot_interfaces.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
    )
    robot_interfaces.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
    )
    robot_interfaces.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/robot-interfaces")
    robot_interfaces.add_argument(
        "--json", action="store_true", help="emit the complete robot-interfaces JSON to stdout",
    )
    operating_cycles = subcommands.add_parser(
        "operating-cycles",
        help="repeat the synthetic operating-handoff day cycle over a bounded multi-day recurring ledger",
    )
    operating_cycles.add_argument(
        "--input", type=Path, default=data_root / "examples/operations/synthetic-operating-handoff.json",
    )
    operating_cycles.add_argument(
        "--days", type=int, default=_DEFAULT_OPERATING_CYCLE_DAYS,
        help=f"bounded consecutive synthetic operating days to model (1-{_MAX_OPERATING_CYCLE_DAYS})",
    )
    operating_cycles.add_argument(
        "--manifest", type=Path, default=None,
        help="optional component-manifest.json to pin; its SHA-256 must match the canonical manifest computed from the supplied BUNKER-01 inputs",
    )
    operating_cycles.add_argument(
        "--bunker-input", type=Path, default=data_root / "examples/bunker/synthetic-bunker01.json",
    )
    operating_cycles.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
    )
    operating_cycles.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
    )
    operating_cycles.add_argument(
        "--fleet-register", type=Path, default=data_root / "projects/bunker01/construction/fleet-register.csv",
    )
    operating_cycles.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/operating-cycles")
    operating_cycles.add_argument(
        "--json", action="store_true", help="emit the complete operating-cycles JSON to stdout",
    )
    agriculture_support = subcommands.add_parser(
        "agriculture-support",
        help="map the shared OCE role-class vocabulary to synthetic farm task windows (simulation only)",
    )
    agriculture_support.add_argument(
        "--input", type=Path, default=data_root / "examples/operations/synthetic-agriculture-support-tasks.json",
    )
    agriculture_support.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
    )
    agriculture_support.add_argument("--output-dir", type=Path, default=Path.cwd() / "builds/agriculture-support")
    agriculture_support.add_argument(
        "--json", action="store_true", help="emit the complete agriculture-support JSON to stdout",
    )
    settlement = subcommands.add_parser(
        "settlement",
        help="build synthetic fabrication-yard rollup and settlement-contribution/1 JSON (simulation only)",
    )
    settlement.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-001/scenario.json",
        help="vendored settlement-scenario/1 JSON file",
    )
    settlement.add_argument(
        "--site", type=str, default=None,
        help="target site declared in scenario.sites (defaults to scenario default_site)",
    )
    settlement.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical settlement-contribution/1 JSON",
    )
    settlement.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json rollup and contribution.json (default: builds/settlement-001 when --out is omitted)",
    )
    settlement.add_argument(
        "--json", action="store_true", help="emit canonical JSON to stdout",
    )
    fab_schedule = subcommands.add_parser(
        "fab-schedule",
        help="build deterministic 7-site synthetic fabrication-bay and maintenance work-order schedule (simulation only)",
    )
    fab_schedule.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-002/scenario.json",
        help="vendored settlement-scenario/2 JSON file",
    )
    fab_schedule.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical fabrication-bay-schedule/1 JSON",
    )
    fab_schedule.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/fab-schedule when --out is omitted)",
    )
    fab_schedule.add_argument(
        "--json", action="store_true", help="emit canonical JSON to stdout",
    )
    settlement_multisite = subcommands.add_parser(
        "settlement-multisite",
        help="build synthetic 7-site settlement-002 rollup, fab-schedule, and settlement-contribution/2 JSON (simulation only)",
    )
    settlement_multisite.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-002/scenario.json",
        help="vendored settlement-scenario/2 JSON file",
    )
    settlement_multisite.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical settlement-contribution/2 JSON",
    )
    settlement_multisite.add_argument(
        "--fab-schedule-out", type=Path, default=None,
        help="optional explicit file path to also write canonical fabrication-bay-schedule/1 JSON",
    )
    settlement_multisite.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json, fab-schedule.json, and contribution.json (default: builds/settlement-002 when --out is omitted)",
    )
    settlement_multisite.add_argument(
        "--json", action="store_true", help="emit canonical JSON to stdout",
    )
    fab_readiness = subcommands.add_parser(
        "fab-readiness",
        help="audit pure-stdlib R0/R1 concept & Wavefront mesh readiness (source checkout required)",
    )
    fab_readiness.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed without .scad sources)",
    )
    fab_readiness.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical fabrication-readiness/1 JSON",
    )
    fab_readiness.add_argument(
        "--check", action="store_true",
        help="verify committed examples/fabrication-readiness/readiness.json matches deterministic generator output",
    )
    fab_readiness.add_argument(
        "--json", action="store_true", help="emit canonical JSON to stdout",
    )
    implement_matrix = subcommands.add_parser(
        "implement-matrix",
        help="emit deterministic R0 CTL-01 concept implement-to-task matrix for settlement-003 (simulation only)",
    )
    implement_matrix.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-003/scenario.json",
        help="vendored settlement-operations-scenario/1 JSON file",
    )
    implement_matrix.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    implement_matrix.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    implement_matrix.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical implement-matrix/1 JSON",
    )
    implement_matrix.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/implement-matrix when --out is omitted)",
    )
    implement_matrix.add_argument(
        "--json", action="store_true", help="emit canonical JSON to stdout",
    )
    emit_s3 = subcommands.add_parser(
        "emit-settlement-003",
        help="emit canonical settlement-003 operations-contribution/1 JSON for fabrication-yard (simulation only)",
    )
    emit_s3.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-003/scenario.json",
        help="vendored settlement-operations-scenario/1 JSON file",
    )
    emit_s3.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    emit_s3.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    emit_s3.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    emit_s3.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical operations-contribution/1 JSON",
    )
    emit_s3.add_argument(
        "--implement-matrix-out", type=Path, default=None,
        help="optional explicit file path to also write canonical implement-matrix/1 JSON",
    )
    emit_s3.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json and implement-matrix.json (default: builds/settlement-003 when --out is omitted)",
    )
    emit_s3.add_argument(
        "--json", action="store_true", help="emit canonical operations-contribution/1 JSON to stdout",
    )
    cap_inc_plan = subcommands.add_parser(
        "cap-inc-fab-plan",
        help="emit deterministic settlement-004 CAP-INC, perfusion-rig, and drone workshop queue plan (simulation only)",
    )
    cap_inc_plan.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-004/scenario.json",
        help="vendored settlement-operations-scenario/2 JSON file",
    )
    cap_inc_plan.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    cap_inc_plan.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    cap_inc_plan.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    cap_inc_plan.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    cap_inc_plan.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical cap-inc-fab-plan/1 JSON",
    )
    cap_inc_plan.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/cap-inc-fab-plan when --out is omitted)",
    )
    cap_inc_plan.add_argument(
        "--json", action="store_true", help="emit canonical cap-inc-fab-plan/1 JSON to stdout",
    )
    emit_s4 = subcommands.add_parser(
        "emit-settlement-004",
        help="emit canonical settlement-004 operations-contribution/2 JSON for fabrication-yard (simulation only)",
    )
    emit_s4.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-004/scenario.json",
        help="vendored settlement-operations-scenario/2 JSON file",
    )
    emit_s4.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    emit_s4.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    emit_s4.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    emit_s4.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    emit_s4.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical operations-contribution/2 JSON",
    )
    emit_s4.add_argument(
        "--cap-inc-fab-plan-out", type=Path, default=None,
        help="optional explicit file path to also write canonical cap-inc-fab-plan/1 JSON",
    )
    emit_s4.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json and cap-inc-fab-plan.json (default: builds/settlement-004 when --out is omitted)",
    )
    emit_s4.add_argument(
        "--json", action="store_true", help="emit canonical operations-contribution/2 JSON to stdout",
    )
    emit_s5 = subcommands.add_parser(
        "emit-settlement-005",
        help="emit canonical settlement-005 operations-contribution/3 JSON for fabrication-yard (simulation only)",
    )
    emit_s5.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-005/scenario.json",
        help="vendored settlement-operations-scenario/3 JSON file",
    )
    emit_s5.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    emit_s5.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    emit_s5.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    emit_s5.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    emit_s5.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    emit_s5.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical operations-contribution/3 JSON",
    )
    emit_s5.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/settlement-005 when --out is omitted)",
    )
    emit_s5.add_argument(
        "--json", action="store_true", help="emit canonical operations-contribution/3 JSON to stdout",
    )
    cap_inc_plan_v2 = subcommands.add_parser(
        "cap-inc-fab-plan-v2",
        help="emit deterministic settlement-005 unified Phase-3 CAP-INC and drone WO-DRN-001 workshop queue plan v2 (simulation only)",
    )
    cap_inc_plan_v2.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-005/scenario.json",
        help="vendored settlement-operations-scenario/3 JSON file",
    )
    cap_inc_plan_v2.add_argument(
        "--task-assignments", type=Path, default=data_root / "examples/settlement-005/allocation/task-assignments.csv",
        help="vendored Phase-3 Hub task-assignments.csv file",
    )
    cap_inc_plan_v2.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    cap_inc_plan_v2.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    cap_inc_plan_v2.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    cap_inc_plan_v2.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    cap_inc_plan_v2.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    cap_inc_plan_v2.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical cap-inc-fab-plan/2 JSON",
    )
    cap_inc_plan_v2.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/cap-inc-fab-plan-v2 when --out is omitted)",
    )
    cap_inc_plan_v2.add_argument(
        "--json", action="store_true", help="emit canonical cap-inc-fab-plan/2 JSON to stdout",
    )
    emit_s6 = subcommands.add_parser(
        "emit-settlement-006",
        help="emit canonical settlement-006 operations-contribution/4 JSON for fabrication-yard (simulation only)",
    )
    emit_s6.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-006/scenario.json",
        help="vendored settlement-operations-scenario/4 JSON file",
    )
    emit_s6.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    emit_s6.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    emit_s6.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    emit_s6.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    emit_s6.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    emit_s6.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical operations-contribution/4 JSON",
    )
    emit_s6.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/settlement-006 when --out is omitted)",
    )
    emit_s6.add_argument(
        "--json", action="store_true", help="emit canonical operations-contribution/4 JSON to stdout",
    )
    workshop_gantt = subcommands.add_parser(
        "workshop-gantt-v1",
        help="emit deterministic settlement-006 workshop Gantt, slot-resolved power profile, and CTL-01 reconciliation (simulation only)",
    )
    workshop_gantt.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-006/scenario.json",
        help="vendored settlement-operations-scenario/4 JSON file",
    )
    workshop_gantt.add_argument(
        "--task-assignments", type=Path, default=data_root / "examples/settlement-006/hub/task-assignments.csv",
        help="vendored Phase-3 Hub settlement-006 task-assignments.csv file",
    )
    workshop_gantt.add_argument(
        "--site-summary", type=Path, default=data_root / "examples/settlement-006/hub/site-summary.csv",
        help="vendored Phase-3 Hub settlement-006 site-summary.csv file",
    )
    workshop_gantt.add_argument(
        "--counterfactual-cap-inc", type=Path, default=data_root / "examples/settlement-006/hub/counterfactual-cap-inc.csv",
        help="vendored Phase-3 Hub settlement-006 counterfactual-cap-inc.csv file",
    )
    workshop_gantt.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    workshop_gantt.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    workshop_gantt.add_argument(
        "--operating-handoff", type=Path, default=data_root / "examples/operations/synthetic-operating-handoff.json",
        help="OCE-CTL-01 baseline operating-handoff JSON file",
    )
    workshop_gantt.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    workshop_gantt.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    workshop_gantt.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    workshop_gantt.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical workshop-gantt-and-power-profile/1 JSON",
    )
    workshop_gantt.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/workshop-gantt-v1 when --out is omitted)",
    )
    workshop_gantt.add_argument(
        "--json", action="store_true", help="emit canonical workshop-gantt-and-power-profile/1 JSON to stdout",
    )
    emit_s7 = subcommands.add_parser(
        "emit-settlement-007",
        help="emit canonical settlement-007 operations-contribution/5 JSON for fabrication-yard (simulation only)",
    )
    emit_s7.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-007/scenario.json",
        help="vendored settlement-operations-scenario/5 JSON file",
    )
    emit_s7.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    emit_s7.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    emit_s7.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    emit_s7.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    emit_s7.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    emit_s7.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical operations-contribution/5 JSON",
    )
    emit_s7.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/settlement-007 when --out is omitted)",
    )
    emit_s7.add_argument(
        "--json", action="store_true", help="emit canonical operations-contribution/5 JSON to stdout",
    )
    workshop_campaign_bom = subcommands.add_parser(
        "workshop-campaign-bom-v1",
        help="emit deterministic settlement-007 13-week workshop campaign energy/thermal and honest 2-tier BOM rollup (simulation only)",
    )
    workshop_campaign_bom.add_argument(
        "--scenario", type=Path, default=data_root / "examples/settlement-007/scenario.json",
        help="vendored settlement-operations-scenario/5 JSON file",
    )
    workshop_campaign_bom.add_argument(
        "--task-assignments", type=Path, default=data_root / "examples/settlement-007/hub/task-assignments.csv",
        help="vendored Phase-3 Hub settlement-007 task-assignments.csv file",
    )
    workshop_campaign_bom.add_argument(
        "--site-summary", type=Path, default=data_root / "examples/settlement-007/hub/site-summary.csv",
        help="vendored Phase-3 Hub settlement-007 site-summary.csv file",
    )
    workshop_campaign_bom.add_argument(
        "--counterfactual-cap-inc", type=Path, default=data_root / "examples/settlement-007/hub/counterfactual-cap-inc.csv",
        help="vendored Phase-3 Hub settlement-007 counterfactual-cap-inc.csv file",
    )
    workshop_campaign_bom.add_argument(
        "--energy-thermal-overlay", type=Path, default=data_root / "examples/settlement-007/hub/energy-thermal-overlay.csv",
        help="vendored Phase-3 Hub settlement-007 energy-thermal-overlay.csv file",
    )
    workshop_campaign_bom.add_argument(
        "--fab-schedule", type=Path, default=data_root / "examples/settlement-002/fab-schedule.json",
        help="settlement-002 fabrication-bay schedule JSON file",
    )
    workshop_campaign_bom.add_argument(
        "--implement-matrix", type=Path, default=data_root / "examples/settlement-003/implement-matrix.json",
        help="settlement-003 CTL-01 implement-matrix JSON file",
    )
    workshop_campaign_bom.add_argument(
        "--deep-space-plan", type=Path, default=data_root / "examples/settlement-004/cap-inc-fab-plan.json",
        help="settlement-004 deep-space zero-g workshop boundary source JSON file",
    )
    workshop_campaign_bom.add_argument(
        "--work-breakdown", type=Path, default=data_root / "projects/bunker01/construction/work-breakdown.csv",
        help="BUNKER-01 work-breakdown CSV",
    )
    workshop_campaign_bom.add_argument(
        "--quality-gates", type=Path, default=data_root / "projects/bunker01/construction/quality-gates.csv",
        help="BUNKER-01 quality-gates CSV",
    )
    workshop_campaign_bom.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical workshop-campaign-energy-and-bom-rollup/1 JSON",
    )
    workshop_campaign_bom.add_argument(
        "--output-dir", type=Path, default=None,
        help="report directory for result.json (default: builds/workshop-campaign-bom-v1 when --out is omitted)",
    )
    workshop_campaign_bom.add_argument(
        "--json", action="store_true", help="emit canonical workshop-campaign-energy-and-bom-rollup/1 JSON to stdout",
    )
    build_explorer = subcommands.add_parser(
        "build-explorer",
        help="build or verify offline zero-CDN docs/ static concept explorer and portfolio receipt (source checkout required)",
    )
    catalog_cmd = subcommands.add_parser(
        "catalog",
        help="compute unified equipment catalog, interchangeable parts/materials DB, and space/time application rollups",
    )
    catalog_cmd.add_argument(
        "--input", type=Path, default=data_root / "hardware/catalog/equipment-database.json",
        help="canonical equipment database JSON",
    )
    catalog_cmd.add_argument(
        "--output-dir", type=Path, default=Path.cwd() / "builds/catalog",
        help="report directory for result.json (default: builds/catalog)",
    )
    catalog_cmd.add_argument(
        "--kit",
        nargs="+",
        default=None,
        metavar="SPEC",
        help="optional multi-equipment kit consolidation specs (EQUIPMENT_ID[:APPLICATION_ID][*QTY])",
    )
    catalog_cmd.add_argument("--json", action="store_true", help="emit the complete equipment catalog JSON to stdout")
    showroom_cmd = subcommands.add_parser(
        "showroom-export",
        help="export collective or individual 3D showroom artifacts (OBJ/MTL, STL, glTF 2.0, Kiri:Moto, OpenSCAD, Blender, FreeCAD, Godot 4)",
    )
    showroom_cmd.add_argument(
        "--input", type=Path, default=data_root / "hardware/catalog/equipment-database.json",
        help="canonical equipment database JSON",
    )
    showroom_cmd.add_argument(
        "--equipment", type=str, default=None,
        help="optional equipment_id (e.g. OCE-MPG-01) for individual showroom export; omit for collective showroom",
    )
    showroom_cmd.add_argument(
        "--application", type=str, default=None,
        help="optional application_id variant when exporting an individual equipment item",
    )
    showroom_cmd.add_argument(
        "--output-dir", type=Path, default=Path.cwd() / "builds/showroom",
        help="output directory for 3D showroom artifacts and result.json (default: builds/showroom)",
    )
    showroom_cmd.add_argument("--json", action="store_true", help="emit showroom export manifest JSON to stdout")
    mpg_analyze = subcommands.add_parser(
        "mpg-analyze",
        help="run unreviewed synthetic OCE-MPG-01 structural, hydraulic vs chain, shuttle, space-time, and batch-fab analysis (AN-MPG-001A)",
    )
    mpg_analyze.add_argument(
        "--input", type=Path, default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_analyze.add_argument(
        "--output-dir", type=Path, default=Path.cwd() / "builds/analysis/mpg001",
        help="report directory for result.json (default: builds/analysis/mpg001)",
    )
    mpg_analyze.add_argument("--json", action="store_true", help="emit complete AN-MPG-001A result JSON to stdout")
    mpg_sim = subcommands.add_parser(
        "mpg-sim",
        help="run deterministic OCE-MPG-01 puzzle sequencing, safety-interlock, thermal duty & MuJoCo MJCF simulation (AN-MPG-002A)",
    )
    mpg_sim.add_argument(
        "--scenario",
        choices=("dining-rush", "tower-4l2b"),
        default="dining-rush",
        help="built-in synthetic scenario (default: dining-rush; ignored if --input is provided)",
    )
    mpg_sim.add_argument(
        "--input",
        type=Path,
        default=None,
        help="optional custom strict SI mpg-sim-input JSON path overriding --scenario",
    )
    mpg_sim.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/mpg-sim",
        help="output directory for result.json, timeline.svg, and mpg01_puzzle_physics.xml (default: builds/mpg-sim)",
    )
    mpg_sim.add_argument("--json", action="store_true", help="emit complete AN-MPG-002A result JSON to stdout")
    mpg_detail = subcommands.add_parser(
        "mpg-detail",
        help="run deterministic OCE-MPG-01 structural connection, LC-MPG-007 pawl timing, hydraulic manifold/FMEA & SVG drawing screen (AN-MPG-003A)",
    )
    mpg_detail.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_detail.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/mpg-detail",
        help="output directory for result.json and DWG-MPG-01..03*.svg (default: builds/mpg-detail)",
    )
    mpg_detail.add_argument("--json", action="store_true", help="emit complete AN-MPG-003A result JSON to stdout")
    mpg_bench = subcommands.add_parser(
        "mpg-bench",
        help="run deterministic OCE-MPG-01 roller-chain S-N fatigue (DI-MPG-CHN-001) & LC-MPG-007/IF-MPG-HYD-001 proof-bench suite (AN-MPG-004A)",
    )
    mpg_bench.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_bench.add_argument(
        "--records",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-bench-runs.json",
        help="strict AN-MPG-004A proof-bench run-records JSON (default: synthetic self-test fixture)",
    )
    mpg_bench.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-bench",
        help="output directory for result.json, report.html and DWG-MPG-04-proof-bench-and-chain-gauge.svg (default: builds/analysis/mpg-bench)",
    )
    mpg_bench.add_argument(
        "--require-pass", action="store_true",
        help="exit 1 after writing reports if any gate fails or has insufficient runs",
    )
    mpg_bench.add_argument("--json", action="store_true", help="emit complete AN-MPG-004A result JSON to stdout")
    mpg_electrical = subcommands.add_parser(
        "mpg-electrical",
        help="run deterministic OCE-MPG-01 electrical feeder, VFD/hard-stop, ISO 13855 curtain, 24-sensor & hardwired safety-chain screen (AN-MPG-005A)",
    )
    mpg_electrical.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_electrical.add_argument(
        "--electrical-input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg005-electrical.json",
        help="strict SI synthetic OCE-MPG-01 electrical and safety-chain input JSON",
    )
    mpg_electrical.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-electrical",
        help="output directory for result.json and DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg (default: builds/analysis/mpg-electrical)",
    )
    mpg_electrical.add_argument("--json", action="store_true", help="emit complete AN-MPG-005A result JSON to stdout")
    mpg_frame = subcommands.add_parser(
        "mpg-frame",
        help="run deterministic OCE-MPG-01 2D portal-frame stiffness (AISC H1) & degraded single-bay recovery BFS (AN-MPG-006A)",
    )
    mpg_frame.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_frame.add_argument(
        "--dining-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-dining-rush.json",
        help="strict SI synthetic 2L x 3B puzzle scenario JSON for degraded single-bay recovery BFS",
    )
    mpg_frame.add_argument(
        "--tower-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-tower-4l2b.json",
        help="strict SI synthetic 4L x 2B puzzle scenario JSON for degraded single-bay recovery BFS",
    )
    mpg_frame.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-frame",
        help="output directory for result.json and DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg (default: builds/analysis/mpg-frame)",
    )
    mpg_frame.add_argument("--json", action="store_true", help="emit complete AN-MPG-006A result JSON to stdout")
    mpg_lift_sync = subcommands.add_parser(
        "mpg-lift-sync",
        help="run deterministic OCE-MPG-01 dual-cylinder lift sync ODE, guide-shoe binding, 4-wheel pallet grillage & wheel-chock screen (AN-MPG-007A)",
    )
    mpg_lift_sync.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_lift_sync.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-lift-sync",
        help="output directory for result.json and DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg (default: builds/analysis/mpg-lift-sync)",
    )
    mpg_lift_sync.add_argument("--json", action="store_true", help="emit complete AN-MPG-007A result JSON to stdout")
    mpg_safety_case = subcommands.add_parser(
        "mpg-safety-case",
        help="run formal OCE-MPG-01 FTA minimal cut sets, MpgInterlockSupervisor model check & live traceability audit (AN-MPG-008A; source checkout required)",
    )
    mpg_safety_case.add_argument(
        "--root",
        type=Path,
        default=None,
        help="source checkout root containing hardware/mpg01/ and manufacturing/mpg01/ registers (fails closed in wheel installs)",
    )
    mpg_safety_case.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-safety-case",
        help="output directory for result.json and DWG-MPG-08-fault-tree-and-safety-traceability.svg (default: builds/analysis/mpg-safety-case)",
    )
    mpg_safety_case.add_argument("--json", action="store_true", help="emit complete AN-MPG-008A result JSON to stdout")
    mpg_foundation = subcommands.add_parser(
        "mpg-foundation",
        help="run deterministic OCE-MPG-01 ACI 318 slab punching shear, Ch. 17 concrete anchor breakout cones & AISC DG1 baseplate screen (AN-MPG-009A)",
    )
    mpg_foundation.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_foundation.add_argument(
        "--dining-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-dining-rush.json",
        help="strict SI synthetic 2L x 3B puzzle scenario JSON (for live AN-MPG-006A baseplate coupling)",
    )
    mpg_foundation.add_argument(
        "--tower-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-tower-4l2b.json",
        help="strict SI synthetic 4L x 2B puzzle scenario JSON (for live AN-MPG-006A baseplate coupling)",
    )
    mpg_foundation.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-foundation",
        help="output directory for result.json and DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg (default: builds/analysis/mpg-foundation)",
    )
    mpg_foundation.add_argument("--json", action="store_true", help="emit complete AN-MPG-009A result JSON to stdout")
    mpg_erection_climate = subcommands.add_parser(
        "mpg-erection-climate",
        help="run deterministic OCE-MPG-01 3D erection tolerance stack-up, -20..+45 C hydraulic/pawl climate envelope & service-prop/rigging screen (AN-MPG-010A)",
    )
    mpg_erection_climate.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_erection_climate.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-erection-climate",
        help="output directory for result.json and DWG-MPG-10-erection-tolerance-climate-and-service-props.svg (default: builds/analysis/mpg-erection-climate)",
    )
    mpg_erection_climate.add_argument("--json", action="store_true", help="emit complete AN-MPG-010A result JSON to stdout")
    mpg_dynamics_fatigue = subcommands.add_parser(
        "mpg-dynamics-fatigue",
        help="run deterministic OCE-MPG-01 2D modal/P-Delta dynamics, AISC 360 App. 3 structural fatigue & elastoplastic LC-MPG-007 impact screen (AN-MPG-011A)",
    )
    mpg_dynamics_fatigue.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_dynamics_fatigue.add_argument(
        "--dining-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-dining-rush.json",
        help="strict SI synthetic 2L x 3B puzzle scenario JSON (for live AN-MPG-006A frame coupling)",
    )
    mpg_dynamics_fatigue.add_argument(
        "--tower-scenario",
        type=Path,
        default=data_root / "examples/mpg01/synthetic-tower-4l2b.json",
        help="strict SI synthetic 4L x 2B puzzle scenario JSON (for live AN-MPG-006A frame coupling)",
    )
    mpg_dynamics_fatigue.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-dynamics-fatigue",
        help="output directory for result.json and DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg (default: builds/analysis/mpg-dynamics-fatigue)",
    )
    mpg_dynamics_fatigue.add_argument("--json", action="store_true", help="emit complete AN-MPG-011A result JSON to stdout")
    mpg_hydraulics_acoustics = subcommands.add_parser(
        "mpg-hydraulics-acoustics",
        help="run deterministic OCE-MPG-01 hydraulic water-hammer transients, hose-burst whip/injection & acoustic enclosure screen (AN-MPG-012A)",
    )
    mpg_hydraulics_acoustics.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_hydraulics_acoustics.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-hydraulics-acoustics",
        help="output directory for result.json and DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg (default: builds/analysis/mpg-hydraulics-acoustics)",
    )
    mpg_hydraulics_acoustics.add_argument("--json", action="store_true", help="emit complete AN-MPG-012A result JSON to stdout")
    mpg_space_frame = subcommands.add_parser(
        "mpg-space-frame",
        help="run deterministic OCE-MPG-01 3D 6-DOF space-frame, asymmetric plan-torsion & biaxial ASCE 7 / AISC H1 screen (AN-MPG-013A)",
    )
    mpg_space_frame.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_space_frame.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-space-frame",
        help="output directory for result.json and DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg (default: builds/analysis/mpg-space-frame)",
    )
    mpg_space_frame.add_argument("--json", action="store_true", help="emit complete AN-MPG-013A result JSON to stdout")
    mpg_dispatch_queue = subcommands.add_parser(
        "mpg-dispatch-queue",
        help="run deterministic OCE-MPG-01 stochastic arrival/queueing, street-spillback & 45 C thermal-dispatch screen (AN-MPG-014A)",
    )
    mpg_dispatch_queue.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_dispatch_queue.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-dispatch-queue",
        help="output directory for result.json and DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg (default: builds/analysis/mpg-dispatch-queue)",
    )
    mpg_dispatch_queue.add_argument("--json", action="store_true", help="emit complete AN-MPG-014A result JSON to stdout")
    mpg_fire_corrosion_carbon = subcommands.add_parser(
        "mpg-fire-corrosion-carbon",
        help="run deterministic OCE-MPG-01 EN 1993-1-2 fire resistance, ISO 9223 20-yr corrosion & A1-A3 embodied-carbon screen (AN-MPG-015A)",
    )
    mpg_fire_corrosion_carbon.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_fire_corrosion_carbon.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-fire-corrosion-carbon",
        help="output directory for result.json and DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg (default: builds/analysis/mpg-fire-corrosion-carbon)",
    )
    mpg_fire_corrosion_carbon.add_argument("--json", action="store_true", help="emit complete AN-MPG-015A result JSON to stdout")
    mpg_vehicle_ergonomics = subcommands.add_parser(
        "mpg-vehicle-ergonomics",
        help="run deterministic OCE-MPG-01 Ackermann swept-path, 180 mm ramp breakover, portal egress & 90 mm chock climb screen (AN-MPG-016A)",
    )
    mpg_vehicle_ergonomics.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_vehicle_ergonomics.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-vehicle-ergonomics",
        help="output directory for result.json and DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg (default: builds/analysis/mpg-vehicle-ergonomics)",
    )
    mpg_vehicle_ergonomics.add_argument("--json", action="store_true", help="emit complete AN-MPG-016A result JSON to stdout")
    mpg_power_blackout_ev = subcommands.add_parser(
        "mpg-power-blackout-ev",
        help="run deterministic OCE-MPG-01 blackout evacuation, shared LFP BESS peak-shaving, 7.2 kWp rooftop PV & moving-pallet EV charging screen (AN-MPG-017A)",
    )
    mpg_power_blackout_ev.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_power_blackout_ev.add_argument(
        "--electrical-input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg005-electrical.json",
        help="strict SI synthetic OCE-MPG-01 electrical input JSON",
    )
    mpg_power_blackout_ev.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-power-blackout-ev",
        help="output directory for result.json and DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg (default: builds/analysis/mpg-power-blackout-ev)",
    )
    mpg_power_blackout_ev.add_argument("--json", action="store_true", help="emit complete AN-MPG-017A result JSON to stdout")
    mpg_interlock_v2 = subcommands.add_parser(
        "mpg-interlock-v2",
        help="run deterministic OCE-MPG-01 Interlock v2 dual-channel HIL scenarios, upstream threshold sync & INV-01..14 model check (AN-MPG-018A)",
    )
    mpg_interlock_v2.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_interlock_v2.add_argument(
        "--electrical-input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg005-electrical.json",
        help="strict SI synthetic OCE-MPG-01 electrical input JSON",
    )
    mpg_interlock_v2.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-interlock-v2",
        help="output directory for result.json and DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg (default: builds/analysis/mpg-interlock-v2)",
    )
    mpg_interlock_v2.add_argument("--json", action="store_true", help="emit complete AN-MPG-018A result JSON to stdout")
    mpg_interlock_reliability = subcommands.add_parser(
        "mpg-interlock-reliability",
        help="run deterministic OCE-MPG-01 Interlock v2 CTMC PFH/PFDavg, dual-channel BOM sync, spurious-trip availability & B10d wear-out screen (AN-MPG-019A)",
    )
    mpg_interlock_reliability.add_argument(
        "--input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg001.json",
        help="strict SI synthetic OCE-MPG-01 mechanics input JSON",
    )
    mpg_interlock_reliability.add_argument(
        "--electrical-input",
        type=Path,
        default=data_root / "examples/analysis/synthetic-mpg005-electrical.json",
        help="strict SI synthetic OCE-MPG-01 electrical input JSON",
    )
    mpg_interlock_reliability.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd() / "builds/analysis/mpg-interlock-reliability",
        help="output directory for result.json and DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg (default: builds/analysis/mpg-interlock-reliability)",
    )
    mpg_interlock_reliability.add_argument(
        "--json", action="store_true", help="emit complete AN-MPG-019A result JSON to stdout"
    )
    build_explorer.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed without tracked source files)",
    )
    build_explorer.add_argument(
        "--out", type=Path, default=None,
        help="output directory for index.html, .nojekyll, data/explorer-bundle.json, and data/portfolio-summary.json",
    )
    build_explorer.add_argument(
        "--check", action="store_true",
        help="verify committed docs/ explorer and portfolio-summary artifacts match deterministic generator bytes",
    )
    build_explorer.add_argument(
        "--json", action="store_true",
        help="emit canonical explorer-bundle/1 JSON to stdout",
    )
    portfolio_summary = subcommands.add_parser(
        "portfolio-summary",
        help="build or verify compact acyclic docs/data/portfolio-summary.json receipt (source checkout required)",
    )
    portfolio_summary.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed without tracked source files)",
    )
    portfolio_summary.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write canonical portfolio-summary/1 JSON",
    )
    portfolio_summary.add_argument(
        "--check", action="store_true",
        help="verify committed docs/data/portfolio-summary.json matches deterministic acyclic generator bytes",
    )
    portfolio_summary.add_argument(
        "--json", action="store_true",
        help="emit canonical portfolio-summary/1 JSON to stdout",
    )
    acms_check = subcommands.add_parser(
        "acms-check",
        help="validate the consolidated ACMS-01 corpus and live OCE targets (source checkout required)",
    )
    acms_check.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed in wheel installs)",
    )
    acms_check.add_argument(
        "--site", action="store_true",
        help="also verify docs/acms-workcell.html byte-identical against the rendered studio",
    )
    acms_check.add_argument(
        "--json", action="store_true",
        help="emit canonical ACMS-01 corpus validation JSON to stdout",
    )
    acms_engineering = subcommands.add_parser(
        "acms-engineering",
        help="build or verify ACMS-01 <-> OCE-CTL-01 engineering simulation and docs/acms-engineering.html (source checkout required)",
    )
    acms_engineering.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed in wheel installs)",
    )
    acms_engineering.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write rendered ACMS engineering studio HTML",
    )
    acms_engineering.add_argument(
        "--check", action="store_true",
        help="verify committed docs/acms-engineering.html matches deterministic generator bytes",
    )
    acms_engineering.add_argument(
        "--json", action="store_true",
        help="emit canonical JSON engineering bundle to stdout",
    )
    acms_workcell = subcommands.add_parser(
        "acms-workcell",
        help="build or verify ACMS-01 Study 1-2 workcell & corpus studio docs/acms-workcell.html (source checkout required)",
    )
    acms_workcell.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed in wheel installs)",
    )
    acms_workcell.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write rendered ACMS workcell studio HTML",
    )
    acms_workcell.add_argument(
        "--check", action="store_true",
        help="verify committed docs/acms-workcell.html matches deterministic studio bytes",
    )
    acms_workcell.add_argument(
        "--study",
        choices=("all", "service-bay", "room-assembly"),
        default="all",
        help=(
            "study mode: full studio ('all'), 'service-bay', or 'room-assembly' "
            "(single-study modes emit canonical trace JSON directly to stdout)"
        ),
    )
    acms_workcell.add_argument(
        "--scenario",
        type=str,
        default=None,
        help=(
            "scenario ID for single-study modes (defaults to 'nominal'). "
            "service-bay: nominal, blocked-aisle, turn-clips, misaligned-cartridge, "
            "failed-verification, unconfirmed-handoff, handoff-retry, lease-recovery, lease-unresolved. "
            "room-assembly: nominal, cassette-seat-retry, failed-branch-inspection, "
            "blocked-finish-closure, failed-replacement-verification."
        ),
    )
    acms_workcell.add_argument(
        "--glb",
        type=Path,
        default=None,
        help="also write a 3D GLB snapshot when running --study service-bay or --study room-assembly",
    )
    acms_workcell.add_argument(
        "--scad",
        type=Path,
        default=None,
        help="also write a dimensioned OpenSCAD snapshot when running --study service-bay or --study room-assembly",
    )
    acms_workcell.add_argument(
        "--step",
        type=int,
        default=None,
        help="zero-based replay snapshot step for --glb or --scad (defaults to last step)",
    )
    acms_workcell.add_argument(
        "--geometry",
        type=Path,
        metavar="PATH",
        default=None,
        help="path to a JSON file containing a geometry parameter override object for --study service-bay",
    )
    acms_workcell.add_argument(
        "--json", action="store_true",
        help="emit canonical JSON corpus and Study 1-2 workcell bundle to stdout",
    )
    acms_supply = subcommands.add_parser(
        "acms-supply",
        help="build or verify ACMS-01 supply chain, materials & equipment-to-build studio docs/acms-supply-equipment.html (source checkout required)",
    )
    acms_supply.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root (defaults to repository data root; fails closed in wheel installs)",
    )
    acms_supply.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit file path to write rendered ACMS supply & equipment studio HTML",
    )
    acms_supply.add_argument(
        "--check", action="store_true",
        help="verify committed docs/acms-supply-equipment.html matches deterministic generator bytes",
    )
    acms_supply.add_argument(
        "--json", action="store_true",
        help="emit canonical JSON supply & equipment bundle to stdout",
    )
    acms_hw = subcommands.add_parser(
        "acms-hardware",
        help="run deterministic SI mechanics/kinematics/safety screens for the 5 Tier A ACMS hardware packages (simulation only)",
    )
    acms_hw.add_argument(
        "--machine",
        choices=("all", "printer01", "batcher01", "carrier01", "crawler-m2", "rail-arm01"),
        default="all",
        help="Tier A ACMS machine key to evaluate (default: all)",
    )
    acms_hw.add_argument(
        "--input",
        type=Path,
        default=None,
        help="optional strict SI synthetic input JSON (only valid when --machine is a single machine key)",
    )
    acms_hw.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="output directory for result.json (default: builds/analysis/acms-hardware or machine-specific subfolder)",
    )
    acms_hw.add_argument(
        "--json", action="store_true",
        help="emit canonical deterministic JSON result to stdout",
    )
    acms_v2 = subcommands.add_parser(
        "acms-v2",
        help="run ACMS-V2 4-platform physics, V0-V4 compiler, 6-DOF compliant dynamics, or offline studio (simulation only)",
    )
    acms_v2.add_argument(
        "--physics", action="store_true",
        help="run 4 Super-Machine SI physics, energy/active-MEP teardown & 11-contradiction closure suite",
    )
    acms_v2.add_argument(
        "--compile",
        choices=("V0", "V1", "V2", "V3", "V4"),
        default=None,
        help="compile a parametric building variant into blocks, funicular vault check, PT strands, spine & build DAG",
    )
    acms_v2.add_argument(
        "--seismic-category",
        choices=("A", "B", "C", "D", "E"),
        default="D",
        help="seismic design category for --compile (default: D)",
    )
    acms_v2.add_argument(
        "--seismic-detailing",
        choices=("unbonded_pt_rocking_with_replaceable_fuses", "grouted_shear_keys"),
        default="unbonded_pt_rocking_with_replaceable_fuses",
        help="seismic dry-stack detailing mode for --compile",
    )
    acms_v2.add_argument(
        "--mjcf-out",
        type=Path,
        default=None,
        help="optional path to write pure-stdlib MJCF XML interchange alongside --compile",
    )
    acms_v2.add_argument(
        "--simulate", action="store_true",
        help="run pure-stdlib 6-DOF compliant blind-mate, truss active-Z, holonomic & 3-brake dynamics suite",
    )
    acms_v2.add_argument(
        "--all", action="store_true",
        help="run complete ACMS-V2 suite (physics + all V0-V4 compiled variants + dynamics)",
    )
    acms_v2.add_argument(
        "--rig0", action="store_true",
        help="run Rig 0 M-EARTH 6-archetype multi-soil site-variability, rollover, helical-pile, dewatering & NIR/XRF audit suite",
    )
    acms_v2.add_argument(
        "--rig0-data", type=Path, default=None,
        help="optional Rig 0 run-record CSV to analyze with --rig0 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--rig1", action="store_true",
        help="run Rig 1 MANIFOLD-6S 1,000-cycle blind-mate endurance bench mechanics, L9 capture matrix, gates and run-record analysis",
    )
    acms_v2.add_argument(
        "--rig1-data", type=Path, default=None,
        help="optional Rig 1 run-record CSV to analyze with --rig1 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--rig2", action="store_true",
        help="run Rig 2/2B bench coupon die mechanics, 5-deg wedge & EWMA trim, L9 test matrix, acceptance gates and run-record analysis",
    )
    acms_v2.add_argument(
        "--rig2-data", type=Path, default=None,
        help="optional Rig 2 run-record CSV to analyze with --rig2 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--rig3", action="store_true",
        help="run Rig 3 M-SET modular truss, dual-tracker/AprilTag/F-T 50-trial placement, gripper/glazing head mechanics and run-record analysis",
    )
    acms_v2.add_argument(
        "--rig3-data", type=Path, default=None,
        help="optional Rig 3 run-record CSV to analyze with --rig3 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--rig4", action="store_true",
        help="run Rig 4 M-SERVE holonomic prototype & 2.70x1.50 m spine mock-bay mechanics, L9 + mission matrix and run-record analysis",
    )
    acms_v2.add_argument(
        "--rig4-data", type=Path, default=None,
        help="optional Rig 4 run-record CSV to analyze with --rig4 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--rig5", action="store_true",
        help="run Rig 5 1:1 closed-loop room, coupled 3-pier unbonded PT seismic rocking, funicular vault, live repair & disassembly suite",
    )
    acms_v2.add_argument(
        "--rig5-data", type=Path, default=None,
        help="optional Rig 5 run-record CSV to analyze with --rig5 (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--cells", action="store_true",
        help="run Stage 1-3 containerized solar feedstock-to-part cells physics, energy conservation, logistics & audit suite",
    )
    acms_v2.add_argument(
        "--cells-data", type=Path, default=None,
        help="optional Stage 1-3 feedstock-cells run-record CSV to analyze with --cells (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--fleet", action="store_true",
        help="run Fleet Bootstrap self-replication (Mode A/B), 365-day storm multi-site dispatch & Stage 5 maintenance swarm suite",
    )
    acms_v2.add_argument(
        "--fleet-data", type=Path, default=None,
        help="optional Fleet Bootstrap run-record CSV to analyze with --fleet (default: bundled synthetic self-test records)",
    )
    acms_v2.add_argument(
        "--drawings-out", type=Path, default=None,
        help="optional directory to write deterministic Rig 0-5, Cells, or Fleet concept SVG drawings",
    )
    acms_v2.add_argument(
        "--studio", action="store_true",
        help="render offline zero-CDN interactive studio docs/acms-v2-machines.html (or --out PATH)",
    )
    acms_v2.add_argument(
        "--check", action="store_true",
        help="verify committed docs/acms-v2-machines.html matches deterministic generator bytes (source checkout required)",
    )
    acms_v2.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root for --studio / --check",
    )
    acms_v2.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit HTML output path for --studio",
    )
    acms_v2.add_argument(
        "--output-dir", type=Path, default=None,
        help="output directory for result.json (default: builds/acms-v2)",
    )
    acms_v2.add_argument(
        "--json", action="store_true",
        help="emit canonical deterministic JSON output to stdout",
    )
    bunker_mining = subcommands.add_parser(
        "bunker-mining",
        help="run Wave 32 multi-scale bunker sizing, surface/underground mining roster, material prices, spoil NRV & dispersed rural logistics (simulation only)",
    )
    bunker_mining.add_argument(
        "--scale",
        choices=("all", "MINI_12M2", "MEDIUM_100M2", "MANSION_600M2_1L", "MANSION_600M2_2L"),
        default="all",
        help="bunker scale to include in bunkerScales and material rollups (default: all)",
    )
    bunker_mining.add_argument(
        "--strata",
        choices=(
            "all",
            "STRATA_GLACIAL_ALLUVIAL",
            "STRATA_LIMESTONE_BENCH",
            "STRATA_GRANITE_BASALT",
            "STRATA_MIDWEST_CLAY_LOAM",
            "STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION",
            "STRATA_MINERALIZED_BELT_HONEST",
        ),
        default="all",
        help="regional soil/bedrock strata to evaluate in spoil economics (default: all)",
    )
    bunker_mining.add_argument(
        "--excavation-mode",
        choices=("benched", "shored"),
        default="benched",
        help="excavation geometry mode (default: benched 1:1 slope)",
    )
    bunker_mining.add_argument(
        "--sites",
        type=int,
        default=3,
        help="dispersed rural site count for mobilization and tax sensitivity (1..20, default: 3)",
    )
    bunker_mining.add_argument(
        "--spacing-km",
        type=float,
        default=100.0,
        help="inter-site highway spacing in km for dispersed rural mobilization (default: 100.0)",
    )
    bunker_mining.add_argument(
        "--studio", action="store_true",
        help="render offline zero-CDN interactive studio docs/bunker-mining-studio.html (or --out PATH)",
    )
    bunker_mining.add_argument(
        "--check", action="store_true",
        help="verify committed docs/bunker-mining-studio.html matches deterministic generator bytes (source checkout required)",
    )
    bunker_mining.add_argument(
        "--root", type=Path, default=None,
        help="source checkout root for --studio / --check",
    )
    bunker_mining.add_argument(
        "--out", type=Path, default=None,
        help="optional explicit HTML output path for --studio",
    )
    bunker_mining.add_argument(
        "--output-dir", type=Path, default=None,
        help="output directory for result.json and DWG-BM-01..06 blueprints (default: builds/bunker-mining)",
    )
    bunker_mining.add_argument(
        "--json", action="store_true",
        help="emit canonical deterministic JSON output to stdout",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    data_root = default_data_root()
    try:
        if args.command == "validate":
            from .validation import validate_repository

            report = validate_repository(args.root)
            _emit(report, args.json)
            if not args.json:
                label = "Repository validation" if report["fullRepositoryValidation"] else "Package resource validation"
                print(f"{label}: {report['status'].upper()} — {report['jsonFilesChecked']} JSON, {report['csvFilesChecked']} CSV files")
                for error in report["errors"]:
                    print(f"ERROR: {error}", file=sys.stderr)
            return 0 if report["status"] == "passed" else 1
        if args.command == "simulate":
            from .config import load_mission_config, load_simulation_config
            from .mission import run_mission, write_mission_outputs

            config, mission = load_simulation_config(args.config), load_mission_config(args.mission)
            result = run_mission(config, mission)
            result_path, svg_path = write_mission_outputs(result, mission, args.output_dir)
            _emit(result, args.json)
            if not args.json:
                print(f"Simulation status: {result['status']} ({', '.join(result['finalReasons'])})")
                print(f"Goal error: {result['metrics']['finalGoalError_m']:.3f} m; duration: {result['metrics']['duration_s']:.1f} s")
                print(f"Reports: {result_path} and {svg_path}")
            return {"succeeded": 0, "no_path": 2, "stopped": 3, "timeout": 4}.get(result["status"], 1)
        if args.command == "maintenance":
            from .maintenance import evaluate_maintenance, load_service_history, load_service_plan

            default_pairs = {
                "ctl01": (
                    data_root / "maintenance/ctl01/service-intervals.json",
                    data_root / "examples/maintenance/synthetic-service-history.json",
                ),
                "mpg01": (
                    data_root / "maintenance/mpg01/service-intervals.json",
                    data_root / "examples/maintenance/synthetic-mpg01-service-history.json",
                ),
            }
            default_plan, default_records = default_pairs[args.platform]
            plan_path = args.plan if args.plan is not None else default_plan
            records_path = args.records if args.records is not None else default_records
            plan, history = load_service_plan(plan_path), load_service_history(records_path)
            report = evaluate_maintenance(plan, history)
            _emit(report, args.json)
            if not args.json:
                print(f"Proposed maintenance review: {report['summary']['overdue'] + report['summary']['due']} overdue/due of {report['summary']['total']} items")
                for item in report["items"]:
                    if item["status"] != "current":
                        print(f"{item['serviceId']}: {item['status']} — {', '.join(item['reasons'])}")
                print("Intervals are proposed, not an OEM schedule; no service completion was invented.")
            return 0
        if args.command == "analyze":
            if args.case == "mpg001":
                input_path = args.input if args.input is not None else data_root / "examples/analysis/synthetic-mpg001.json"
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/analysis/mpg001"
                return _run_mpg_analyze_cli(input_path, output_dir, args.json)
            if args.case in ("brk001", "str001", "hyd002", "thm001"):
                from .ctl01_tbd_sizing import (
                    CTL01_TBD_CASE_SPECS,
                    analysis_result_json,
                    run_ctl01_tbd_sizing_case,
                )

                spec = CTL01_TBD_CASE_SPECS[args.case]
                input_path = args.input if args.input is not None else data_root / spec["default_input"]
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / spec["default_output_dir"]
                result = run_ctl01_tbd_sizing_case(args.case, input_path)
                payload = analysis_result_json(result)
                result_path = _atomic_write_text(output_dir / "result.json", payload, encoding="ascii")
                if args.json:
                    sys.stdout.write(payload)
                else:
                    values = result["results"]
                    if args.case == "brk001":
                        sh = values["staticHolding"]
                        ds = values["dynamicStopping"]
                        dual_sf = "n/a" if sh["dualBrakeHoldingSafetyFactor"] is None else f"{sh['dualBrakeHoldingSafetyFactor']:.2f}"
                        single_sf = "n/a" if sh["singleFaultHoldingSafetyFactor"] is None else f"{sh['singleFaultHoldingSafetyFactor']:.2f}"
                        down_stop = "unachievable" if ds["downhillStoppingDistance_m"] is None else f"{ds['downhillStoppingDistance_m']:.3f} m"
                        print(
                            f"Analysis {result['analysisId']}: dual hold SF {dual_sf}, "
                            f"single-fault SF {single_sf}; "
                            f"downhill stop {down_stop} (T4 met: {ds['t4ClearanceMet']})"
                        )
                    elif args.case == "str001":
                        print(
                            f"Analysis {result['analysisId']}: chassis util {values['chassisRails']['yieldUtilization']:.3f}; "
                            f"boom util {values['liftBoom']['yieldUtilization']:.3f} (L/360 ratio {values['liftBoom']['deflectionToLOver360Ratio']:.2f}); "
                            f"weld util {values['filletWeldScreen']['weldUtilization']:.3f}; bolt slip SF {values['boltedJointScreen']['slipSafetyFactor']:.2f}"
                        )
                    elif args.case == "hyd002":
                        ps = values["pumpSizing"]
                        pb = values["pressureAndBurst"]
                        lh = values["loadHoldingAndFaultDescent"]
                        print(
                            f"Analysis {result['analysisId']}: {ps['geometricDisplacement_cm3_rev']:.2f} cm^3/rev ({ps['deliveredFlow_L_per_min']:.1f} L/min); "
                            f"burst SF {pb['hoseBurstSafetyFactorVsFullRelief']:.2f}; CB {lh['counterbalanceSetting_Pa'] / 1e6:.2f} MPa; "
                            f"fault descent {lh['boundedHoseBurstDescentVelocity_mps']:.3f} m/s"
                        )
                    else:
                        hc = values["hotAmbientCooling"]
                        cs = values["coldSoakPreheat"]
                        print(
                            f"Analysis {result['analysisId']}: {hc['totalContinuousHeatRejection_W']:.0f} W rejection "
                            f"({hc['coolingAirVolumetricFlow_m3_s']:.3f} m^3/s, {hc['fanElectricalParasiticPower_W']:.0f} W fan); "
                            f"cold warmup {cs['warmupDuration_s']:.0f} s"
                        )
                    print(f"Result: {result_path}")
                    print("UNREVIEWED synthetic TBD analytical candidate only; acceptance NOT_ASSESSED; design-inputs.json remains TBD.")
                return 0
            from .engineering_cases import (
                ANALYSIS_CASE_SPECS,
                analysis_result_json,
                run_analysis_case,
                write_analysis_result,
            )

            spec = ANALYSIS_CASE_SPECS[args.case]
            input_path = args.input if args.input is not None else data_root / spec["default_input"]
            output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / spec["default_output_dir"]
            result = run_analysis_case(args.case, input_path)
            result_path = write_analysis_result(result, output_dir)
            if args.json:
                sys.stdout.write(analysis_result_json(result))
            else:
                values = result["results"]
                if args.case == "lc001":
                    print(f"Analysis {result['analysisId']}: total mass {values['totalMass_kg']:.3f} kg; resultant x {values['resultantX_m']:.6f} m")
                    print(f"Minimum signed static moment margin: {values['staticMomentMargins_Nm']['minimum']:.3f} N*m")
                elif args.case == "lc002":
                    kin = values["kinematicsAtSuppliedDeceleration"]
                    adh = values["brakingAndAdhesion"]
                    print(
                        f"Analysis {result['analysisId']}: stopping distance {kin['totalStoppingDistance_m']:.3f} m "
                        f"at {kin['suppliedDeceleration_mps2']:.3f} m/s^2; adhesion utilization {adh['adhesionUtilization']:.4f}"
                    )
                    print(
                        f"Dynamic load transfer: {values['dynamicLoadTransfer_N']:.3f} N; "
                        f"rear reaction: {values['dynamicSupportReactions_N']['rear']:.3f} N"
                    )
                elif args.case == "lc003":
                    fault = values["asymmetricTractionFault"]
                    print(
                        f"Analysis {result['analysisId']}: min combined tip margin "
                        f"{values['tipMomentMargins_Nm']['minimumCombined']:.3f} N*m; "
                        f"asymmetric yaw moment {fault['asymmetricYawMoment_Nm']:.3f} N*m ({fault['faultedTrackMode']})"
                    )
                elif args.case == "hydraulic":
                    pf = values["powerAndFlow"]
                    th = values["thermalSeparation"]
                    print(
                        f"Analysis {result['analysisId']}: delivered flow {pf['deliveredPumpFlow_m3_s']:.6f} m^3/s; "
                        f"electric motor heat {th['electricMotorHeatLossPeak_W']:.1f} W; "
                        f"hydraulic oil heat {th['hydraulicOilHeatLoadPeak_W']:.1f} W"
                    )
                else:
                    cl = values["continuousLoad"]
                    bl = values["bleedDischarge"]
                    print(
                        f"Analysis {result['analysisId']}: continuous current {cl['packCurrent_A']:.2f} A "
                        f"({cl['cRate_per_h']:.3f} C, I2R {cl['jouleHeat_W']:.1f} W); "
                        f"bleed time {bl['dischargeTime_s']:.3f} s; protection settings TBD"
                    )
                print(f"Result: {result_path}")
                print("UNREVIEWED synthetic arithmetic only; acceptance NOT_ASSESSED; no physical validation or operational verdict.")
            return 0
        if args.command == "compare-bunker-schedule":
            from .bunker import compare_schedule_dependencies, load_work_breakdown
            from .config import load_json

            work = default_data_root() / "projects/bunker01/construction/work-breakdown.csv"
            report = compare_schedule_dependencies(load_json(args.result), load_work_breakdown(work))
            _emit(report, True)
            return 0 if report["graphMatches"] else 1
        if args.command == "build-plan":
            from .build_plan import build_plan, summary

            report = build_plan(args.project, steel=args.steel, control=args.control, without=args.without,
                                repeats=args.repeats, haulers=args.haulers, storeys=args.storeys,
                                site_case=args.site_case, density=args.loose_density_kg_m3,
                                foundation=args.foundation, yard=args.yard, earthworks=args.earthworks,
                                missing_receipt=args.missing_receipt, shuttle_seconds=args.shuttle_seconds,
                                excavator_case=args.excavator_case, ground_case=args.ground_case,
                                blocks=args.block_plan, steel_case=args.steel_flow,
                                concrete_case=args.concrete_flow, mission_case=args.mission_case,
                                arm_cycle_case=args.arm_cycle, arm_load_case=args.arm_load_case,
                                dock_handling_case=args.dock_handling, float_case=args.float_out_case,
                                frame_case=args.frame_shop, temporary_case=args.temporary_works,
                                plate_case=args.plate_shop, earthwork_cost_case=args.earthwork_costs,
                                backfill_case=args.backfill_case, outfit_case=args.quay_outfit, root=data_root)
            output_dir = args.output_dir or Path.cwd() / "builds/build-plan" / args.project
            payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
            result_path = _atomic_write_text(output_dir / "result.json", payload)
            if args.json:
                sys.stdout.write(payload)
            else:
                print(summary(report))
                print(result_path)
            return 0
        if args.command == "bunker":
            from .bunker import (
                component_manifest_export,
                component_manifest_json,
                construction_resource_export,
                construction_resource_json,
                gate_evidence_ledger_export,
                gate_evidence_ledger_json,
                load_bunker_input,
                load_bunker_registers,
                load_bunker_site,
                load_multilevel_bunker_input,
                multilevel_construction_resource_export,
                multilevel_construction_resource_json,
                plan_bunker,
                write_bunker_outputs,
            )

            model = load_bunker_input(args.input)
            registers = load_bunker_registers(args.work_breakdown, args.quality_gates, args.fleet_register)
            site = load_bunker_site(args.site_inputs)
            result = plan_bunker(model, registers, site)
            result_path, svg_path = write_bunker_outputs(result, args.output_dir)
            manifest_path = args.output_dir / "component-manifest.json"
            manifest_path.write_text(
                component_manifest_json(component_manifest_export(model, registers)),
                encoding="utf-8", newline="\n",
            )
            resource_path = args.output_dir / "construction-resources.json"
            resource_path.write_text(
                construction_resource_json(construction_resource_export(model, registers)),
                encoding="utf-8", newline="\n",
            )
            multilevel_path = None
            if args.multilevel:
                multilevel_input = load_multilevel_bunker_input(args.multilevel_input)
                multilevel_path = args.output_dir / "construction-resources-multilevel.json"
                multilevel_path.write_text(
                    multilevel_construction_resource_json(
                        multilevel_construction_resource_export(
                            multilevel_input.base, multilevel_input.multilevel, registers,
                        )
                    ),
                    encoding="utf-8", newline="\n",
                )
            gate_ledger_path = None
            if args.gate_evidence_ledger:
                gate_ledger_path = args.output_dir / "gate-evidence-ledger.json"
                gate_ledger_path.write_text(
                    gate_evidence_ledger_json(gate_evidence_ledger_export(registers, args.quality_gates)),
                    encoding="utf-8", newline="\n",
                )
            _emit(result, args.json)
            if not args.json:
                quantities = result["quantities"]
                print(f"BUNKER-01 synthetic duration: {result['schedule']['syntheticDurationHours']:g} h; "
                      f"critical path: {', '.join(result['schedule']['criticalPathPackageIds'])}")
                print(f"Excavation {quantities['geometry']['excavationVolume_m3']:g} m^3; gross concrete "
                      f"{quantities['concrete']['grossVolume_m3']:g} m^3; modeled-only energy "
                      f"{result['energy']['modeledOnlyElectricEnergy_kWh']:g} kWh")
                print(f"Reports: {result_path}, {svg_path}, {result_path.with_name('construction-energy.json')}, {manifest_path}, and {resource_path}")
                if multilevel_path is not None:
                    print(f"Multi-level variant: {multilevel_path}")
                if gate_ledger_path is not None:
                    print(f"Gate-evidence ledger: {gate_ledger_path}")
                print("SYNTHETIC PLAN — CONSTRUCTION BLOCKED; all human gates unresolved; no physical validation or authorization.")
            return 0
        if args.command == "physics":
            from .physics import evaluate_physics, load_physics_input, physics_result_json, write_physics_result

            result = evaluate_physics(load_physics_input(args.input))
            result_path = write_physics_result(result, args.output_dir)
            if args.json:
                sys.stdout.write(physics_result_json(result))
            else:
                print(f"Physics {result.analysis_id}: {result.status}; {len(result.unresolved_human_gate_ids)} human gates unresolved")
                print(f"Result: {result_path}")
                print("SIMULATED_UNREVIEWED screening arithmetic only; no physical validation or operational release.")
            return 0
        if args.command == "export-cad":
            from .cad_blender import cad_export_result_json, export_scene, load_cad_scene, write_cad_export_result

            scene = load_cad_scene(args.input)
            result = export_scene(scene, args.output_dir)
            result_path = write_cad_export_result(result, args.output_dir)
            if args.json:
                sys.stdout.write(cad_export_result_json(result))
            else:
                print(f"CAD scene {result.scene_id}: six synthetic artifacts plus result.json")
                print(f"Result: {result_path}")
                print("External applications were not executed; no fabrication release or physical validation.")
            return 0
        if args.command == "powertrain":
            from .powertrain import compare_powertrains, load_powertrain_input, powertrain_result_json, write_powertrain_result

            result = compare_powertrains(load_powertrain_input(args.input))
            result_path = write_powertrain_result(result, args.output_dir)
            if args.json:
                sys.stdout.write(powertrain_result_json(result))
            else:
                print(f"Powertrain {result.analysis_id}: {len(result.task_results)} task/path comparisons; "
                      f"{len(result.unresolved_human_gate_ids)} human gates unresolved")
                print(f"Result: {result_path}")
                print("Synthetic energy/cost trade study only; no hydrogen, electrical, equipment or operational authorization.")
            return 0
        if args.command == "site":
            from .geohazard_rural import (
                adapt_to_existing_site,
                geohazard_result_json,
                load_geohazard_document,
                parse_geohazard_input,
                screen_candidate_parcels,
                write_geohazard_result,
            )

            input_path = args.input
            if input_path is None:
                input_path = data_root / f"examples/geohazard/synthetic-{args.mode}.json"
            output_dir = args.output_dir
            if output_dir is None:
                output_dir = Path.cwd() / "builds/geohazard" / args.mode
            document = load_geohazard_document(input_path)
            if document["mode"] != args.mode:
                raise ConfigError(f"site.mode is {document['mode']}, but --mode {args.mode} was selected")
            model = parse_geohazard_input(document)
            result = adapt_to_existing_site(model) if args.mode == "adapt" else screen_candidate_parcels(model)
            result_path = write_geohazard_result(result, output_dir)
            if args.json:
                sys.stdout.write(geohazard_result_json(result))
            else:
                print(f"Site mode {args.mode}: anonymous synthetic {result.mode} result; all human gates unresolved")
                print(f"Result: {result_path}")
                print("No purchase, permit, construction or site-engineering decision; no location data retained.")
            return 0
        if args.command == "economics":
            from .economics import compare_pathways, economics_result_json, load_economics_input, write_economics_result

            result = compare_pathways(load_economics_input(args.input))
            result_path = write_economics_result(result, args.output_dir)
            if args.json:
                sys.stdout.write(economics_result_json(result))
            else:
                print(f"Economics {result.analysis_id}: DIY/rental/hybrid synthetic lifecycle comparison in {result.currency}")
                print(f"Result: {result_path}")
                print("Unquoted assumptions only; no procurement, fabrication, rental or physical authorization.")
            return 0
        if args.command == "bom":
            from .bom import summarize_bom

            report = summarize_bom(args.bom)
            _emit(report, args.json)
            if not args.json:
                print(f"Concept BOM: {report['itemCount']} items; mixed-unit quantity total {report['totalQuantity']}")
                for subsystem, values in report["bySubsystem"].items():
                    print(f"{subsystem}: {values['items']} items, quantity {values['quantity']}, safety-critical {values['safetyCriticalItems']}")
                print("Concept accounting only; not procurement or fabrication authority.")
            return 0
        if args.command == "operating-handoff":
            from .operations_handoff import (
                build_operating_handoff,
                canonical_component_manifest_sha256,
                component_manifest_sha256_from_file,
                load_operating_handoff_input,
                operating_handoff_json,
                write_operating_handoff_result,
            )

            handoff_input = load_operating_handoff_input(args.input)
            if args.manifest is not None:
                manifest_sha = component_manifest_sha256_from_file(args.manifest)
                manifest_source = "supplied_component_manifest"
                expected_manifest_sha = canonical_component_manifest_sha256(
                    args.bunker_input, args.work_breakdown, args.quality_gates, args.fleet_register,
                )
            else:
                manifest_sha = canonical_component_manifest_sha256(
                    args.bunker_input, args.work_breakdown, args.quality_gates, args.fleet_register,
                )
                manifest_source = "canonical_bunker_manifest"
                expected_manifest_sha = None
            export = build_operating_handoff(
                handoff_input,
                component_manifest_sha256=manifest_sha,
                manifest_source=manifest_source,
                work_breakdown=args.work_breakdown,
                expected_component_manifest_sha256=expected_manifest_sha,
            )
            result_path = write_operating_handoff_result(export, args.output_dir)
            if args.json:
                sys.stdout.write(operating_handoff_json(export))
            else:
                ledger = export["operating_energy_ledger"]
                print(
                    f"Operating handoff {export['export_id']}: "
                    f"{ledger['modeled_daily_delivered_kwh']:g} kWh/day synthetic operating load "
                    f"({ledger['modeled_daily_charger_input_kwh']:g} kWh/day charger input); "
                    f"manifest sha256 {export['component_manifest_pin']['sha256'][:12]}..."
                )
                print(f"Result: {result_path}")
                print("SYNTHETIC_ASSUMPTION ONLY — construction energy excluded; physical operation unauthorized.")
            return 0
        if args.command == "robot-interfaces":
            from .operations_handoff import (
                export_robot_interfaces,
                robot_interfaces_json,
                write_robot_interfaces_result,
            )

            export = export_robot_interfaces(args.register, args.work_breakdown, args.quality_gates)
            result_path = write_robot_interfaces_result(export, args.output_dir)
            if args.json:
                sys.stdout.write(robot_interfaces_json(export))
            else:
                print(
                    f"Robot interfaces {export['export_id']}: {export['work_packages_total']} work packages, "
                    f"{len(export['humanoid_work_packages'])} humanoid-concept entries; "
                    f"{export['human_gates_total']} human gates unresolved"
                )
                print(f"Result: {result_path}")
                print("CONCEPT ONLY — manufacturing_release=false; construction_authorized=false; all BG gates UNRESOLVED.")
            return 0
        if args.command == "operating-cycles":
            from .operations_handoff import (
                build_operating_cycles,
                canonical_component_manifest_sha256,
                component_manifest_sha256_from_file,
                load_operating_handoff_input,
                operating_cycles_json,
                write_operating_cycles_result,
            )

            cycles_input = load_operating_handoff_input(args.input)
            if args.manifest is not None:
                manifest_sha = component_manifest_sha256_from_file(args.manifest)
                manifest_source = "supplied_component_manifest"
                expected_manifest_sha = canonical_component_manifest_sha256(
                    args.bunker_input, args.work_breakdown, args.quality_gates, args.fleet_register,
                )
            else:
                manifest_sha = canonical_component_manifest_sha256(
                    args.bunker_input, args.work_breakdown, args.quality_gates, args.fleet_register,
                )
                manifest_source = "canonical_bunker_manifest"
                expected_manifest_sha = None
            export = build_operating_cycles(
                cycles_input,
                days=args.days,
                component_manifest_sha256=manifest_sha,
                quality_gates=args.quality_gates,
                manifest_source=manifest_source,
                work_breakdown=args.work_breakdown,
                expected_component_manifest_sha256=expected_manifest_sha,
            )
            result_path = write_operating_cycles_result(export, args.output_dir)
            if args.json:
                sys.stdout.write(operating_cycles_json(export))
            else:
                cumulative = export["cumulative_operating_energy"]
                rollup = export["human_gate_rollup"]
                print(
                    f"Operating cycles {export['export_id']}: {export['days']} synthetic days, "
                    f"{cumulative['modeled_cumulative_delivered_kwh']:g} kWh cumulative delivered "
                    f"({cumulative['modeled_cumulative_charger_input_kwh']:g} kWh cumulative charger input); "
                    f"manifest sha256 {export['component_manifest_pin']['sha256'][:12]}..."
                )
                print(
                    f"{rollup['human_gates_total']} BG human gates remain UNRESOLVED; "
                    "one-time construction energy excluded"
                )
                print(f"Result: {result_path}")
                print("SYNTHETIC_ASSUMPTION ONLY — no gate resolved; physical operation unauthorized.")
            return 0
        if args.command == "agriculture-support":
            from .agriculture_support import (
                agriculture_support_json,
                export_agriculture_support,
                write_agriculture_support_result,
            )

            export = export_agriculture_support(args.input, args.quality_gates)
            result_path = write_agriculture_support_result(export, args.output_dir)
            if args.json:
                sys.stdout.write(agriculture_support_json(export))
            else:
                counts = export["role_class_counts"]
                print(
                    f"Agriculture support {export['export_id']}: {export['task_windows_total']} synthetic "
                    f"farm task windows across {len(export['role_class_vocabulary']['classes'])} OCE role "
                    f"classes ({counts['tracked-concept']} tracked-concept, "
                    f"{counts['humanoid-concept']} humanoid-concept)"
                )
                print(f"Result: {result_path}")
                print("SIMULATION ONLY — no farm energy ledger join, no construction energy, no agronomic claim; "
                      "all BG gates UNRESOLVED.")
            return 0
        if args.command == "settlement":
            from .settlement import (
                build_settlement_contribution,
                canonical_json_text,
                write_settlement_contribution,
                write_settlement_outputs,
            )

            rollup, contribution = build_settlement_contribution(
                data_root,
                scenario_path=args.scenario,
                site=args.site,
            )
            contrib_out_path = None
            result_path = None
            dir_contrib_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_contribution(contribution, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-001"
                result_path, dir_contrib_path = write_settlement_outputs(rollup, contribution, output_dir)
            if args.json:
                if result_path is not None:
                    sys.stdout.write(canonical_json_text(rollup))
                else:
                    sys.stdout.write(canonical_json_text(contribution))
            else:
                fleet = rollup["fleet_daily_demand"]
                gates = rollup["bunker_construction_gates"]
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}/{contribution['site']}): "
                    f"{fleet['electricity_kwh_per_day']['value']:g} kWh/day demand, "
                    f"{fleet['crew_hours_per_day']['value']:g} crew h/day, "
                    f"{fleet['floor_area_m2']['value']:g} m2 yard, "
                    f"{fleet['robot_hours_per_day']['value']:g} robot h/day; "
                    f"{gates['human_gates_total']} BG gates UNRESOLVED"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if result_path is not None and dir_contrib_path is not None:
                    print(f"Reports: {result_path} and {dir_contrib_path}")
                print("SIMULATION ONLY — constructionAuthorized=false, constructionBlocked=true, "
                      "nonHabitable=true, sustainability=not_assessed.")
            return 0
        if args.command == "fab-schedule":
            from .fab_schedule import (
                build_fabrication_bay_schedule,
                format_schedule_summary,
                write_fabrication_bay_schedule,
                write_fabrication_bay_schedule_outputs,
            )
            from .settlement import canonical_json_text

            schedule = build_fabrication_bay_schedule(
                data_root,
                scenario_path=args.scenario,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_fabrication_bay_schedule(schedule, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/fab-schedule"
                result_path = write_fabrication_bay_schedule_outputs(schedule, output_dir)
            if args.json:
                sys.stdout.write(canonical_json_text(schedule))
            else:
                print(format_schedule_summary(schedule))
                if out_path is not None:
                    print(f"Schedule: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — fabricationRelease=false, constructionAuthorized=false, "
                      "BG-001..015 UNRESOLVED, sustainability=not_assessed.")
            return 0
        if args.command == "settlement-multisite":
            from .fab_schedule import write_fabrication_bay_schedule
            from .settlement import canonical_json_text
            from .settlement_multisite import (
                build_settlement_multisite,
                write_settlement_contribution_v2,
                write_settlement_multisite_outputs,
            )

            rollup, fab_schedule_doc, contribution = build_settlement_multisite(
                data_root,
                scenario_path=args.scenario,
            )
            contrib_out_path = None
            fab_out_path = None
            result_path = None
            dir_fab_path = None
            dir_contrib_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_contribution_v2(contribution, args.out)
            if args.fab_schedule_out is not None:
                fab_out_path = write_fabrication_bay_schedule(fab_schedule_doc, args.fab_schedule_out)
            if args.output_dir is not None or (args.out is None and args.fab_schedule_out is None):
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-002"
                result_path, dir_fab_path, dir_contrib_path = write_settlement_multisite_outputs(
                    rollup, fab_schedule_doc, contribution, output_dir,
                )
            if args.json:
                if result_path is not None:
                    sys.stdout.write(canonical_json_text(rollup))
                elif contrib_out_path is not None:
                    sys.stdout.write(canonical_json_text(contribution))
                else:
                    sys.stdout.write(canonical_json_text(fab_schedule_doc))
            else:
                earth = next(item for item in rollup["site_breakdowns"] if item["site_id"] == "earth-subsurface")
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}, "
                    f"{len(contribution['site_profiles'])} sites): Earth baseline+workshop "
                    f"{earth['total_electricity_kwh_per_day']:.6f} kWh/day, "
                    f"{earth['total_crew_hours_per_day']:.6f} crew h/day, "
                    f"{earth['total_floor_area_m2']:g} m2, "
                    f"{earth['robot_hours_per_day']:g} robot h/day; "
                    f"{rollup['bunker_construction_gates']['human_gates_total']} BG gates UNRESOLVED"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if fab_out_path is not None:
                    print(f"Fabrication schedule: {fab_out_path}")
                if result_path is not None and dir_fab_path is not None and dir_contrib_path is not None:
                    print(f"Reports: {result_path}, {dir_fab_path}, and {dir_contrib_path}")
                print("SIMULATION ONLY — fabricationRelease=false, constructionAuthorized=false, "
                      "constructionBlocked=true, nonHabitable=true, sustainability=not_assessed.")
            return 0
        if args.command == "fab-readiness":
            from .config import load_json
            from .fabrication_readiness import (
                build_fabrication_readiness,
                canonical_readiness_bytes,
                canonical_readiness_json,
                validate_fabrication_readiness,
                write_fabrication_readiness,
            )

            if args.check and args.out is not None:
                raise ConfigError("--check and --out cannot be combined")
            target_root = Path(args.root) if args.root is not None else data_root
            report = build_fabrication_readiness(target_root)
            out_path = None
            checked_path = None
            if args.check:
                checked_path = target_root / "examples/fabrication-readiness/readiness.json"
                if not checked_path.is_file():
                    raise ConfigError(f"committed fabrication-readiness fixture missing: {checked_path}")
                committed_doc = load_json(checked_path)
                fixture_errors = validate_fabrication_readiness(committed_doc, target_root)
                if fixture_errors:
                    raise ConfigError("; ".join(fixture_errors))
                if checked_path.read_bytes() != canonical_readiness_bytes(report):
                    raise ConfigError(
                        f"{checked_path} does not match deterministic fabrication-readiness/1 output"
                    )
            if args.out is not None:
                out_path = write_fabrication_readiness(report, args.out)
            if args.json:
                sys.stdout.write(canonical_readiness_json(report))
            else:
                assets = report["assets"]
                asset_summary = ", ".join(
                    f"{aid}={assets[aid]['readiness_level']}"
                    for aid in assets
                )
                print(
                    f"Fabrication readiness ({report['status']}, {len(assets)} assets): "
                    f"{asset_summary}; "
                    f"G0-G7 not_met; {report['bunker_human_gates']['human_gates_total']} BG gates UNRESOLVED"
                )
                if checked_path is not None:
                    print(f"Verified fixture: {checked_path}")
                if out_path is not None:
                    print(f"Report: {out_path}")
                print("CONCEPT ONLY — non_printable_full_scale_concept, slicing_applicable=false, "
                      "fabrication_release=false, construction_authorized=false.")
            return 0
        if args.command == "implement-matrix":
            from .settlement_003 import (
                build_implement_matrix,
                canonical_json as canonical_operations_json,
                write_implement_matrix,
                write_implement_matrix_outputs,
            )

            matrix = build_implement_matrix(
                data_root,
                scenario_path=args.scenario,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_implement_matrix(matrix, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/implement-matrix"
                result_path = write_implement_matrix_outputs(matrix, output_dir)
            if args.json:
                sys.stdout.write(canonical_operations_json(matrix))
            else:
                summary = matrix["summary"]
                print(
                    f"Implement matrix {matrix['scenario_id']} ({matrix['platform_id']} / {matrix['readiness']}): "
                    f"{summary['attachment_count']} attachments, {summary['farm_task_mapping_count']} farm mappings "
                    f"({summary['total_farm_duty_hours_per_week']} h/wk), "
                    f"{summary['bunker_wbs_mapping_count']} BUNKER-01 WBS mappings "
                    f"({summary['total_bunker_wbs_duty_hours_per_week']} h/wk); "
                    f"{matrix['bunker_human_gates']['human_gates_total']} BG gates UNRESOLVED"
                )
                if out_path is not None:
                    print(f"Implement matrix: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed.")
            return 0
        if args.command == "emit-settlement-003":
            from .settlement_003 import (
                build_settlement_003_contribution,
                canonical_json as canonical_operations_json,
                write_implement_matrix,
                write_operations_contribution,
                write_settlement_003_outputs,
            )

            matrix, contribution = build_settlement_003_contribution(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            contrib_out_path = None
            matrix_out_path = None
            result_path = None
            dir_matrix_path = None
            if args.out is not None:
                contrib_out_path = write_operations_contribution(contribution, args.out)
            if args.implement_matrix_out is not None:
                matrix_out_path = write_implement_matrix(matrix, args.implement_matrix_out)
            if args.output_dir is not None or (args.out is None and args.implement_matrix_out is None):
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-003"
                result_path, dir_matrix_path = write_settlement_003_outputs(matrix, contribution, output_dir)
            if args.json:
                sys.stdout.write(canonical_operations_json(contribution))
            else:
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}): "
                    f"{len(contribution['capabilities'])} R0 capabilities, "
                    f"{len(contribution['tasks'])} maintenance tasks, "
                    f"{len(contribution['longevity_links'])} longevity links"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if matrix_out_path is not None:
                    print(f"Implement matrix: {matrix_out_path}")
                if result_path is not None and dir_matrix_path is not None:
                    print(f"Reports: {result_path} and {dir_matrix_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed.")
            return 0
        if args.command == "cap-inc-fab-plan":
            from .settlement_004 import (
                build_cap_inc_fab_plan,
                canonical_json as canonical_settlement_004_json,
                write_cap_inc_fab_plan,
                write_cap_inc_fab_plan_outputs,
            )

            plan = build_cap_inc_fab_plan(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_cap_inc_fab_plan(plan, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/cap-inc-fab-plan"
                result_path = write_cap_inc_fab_plan_outputs(plan, output_dir)
            if args.json:
                sys.stdout.write(canonical_settlement_004_json(plan))
            else:
                summary = plan["portfolio_summary"]
                cap_inc_totals = summary["cap_inc_one_time_study_totals"]
                print(
                    f"CAP-INC fab plan {plan['scenario_id']} ({summary['site_count']} sites, "
                    f"{summary['active_fab_bay_site_count']} active workshops incl. deep-space-ship "
                    f"{summary['deep_space_ship_workshop_weekly_capacity_hours']} h/wk): "
                    f"CAP-INC {cap_inc_totals['total_hours']} h "
                    f"({cap_inc_totals['additive_fabrication_hours']} h additive + "
                    f"{cap_inc_totals['machining_welding_hours']} h machining), "
                    f"syringe_carriage {summary['open_perfusion_rig_recurring_study_totals']['hours_per_site_per_week']} h/wk x 6, "
                    f"drone kit {summary['follow_me_drone_agent_study_totals']['kit_hours_per_atmospheric_site']} h x 3"
                )
                if out_path is not None:
                    print(f"CAP-INC fab plan: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "emit-settlement-004":
            from .settlement_004 import (
                build_settlement_004_contribution,
                canonical_json as canonical_settlement_004_json,
                write_cap_inc_fab_plan,
                write_settlement_004_contribution,
                write_settlement_004_outputs,
            )

            plan, contribution = build_settlement_004_contribution(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            contrib_out_path = None
            plan_out_path = None
            result_path = None
            dir_plan_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_004_contribution(contribution, args.out)
            if args.cap_inc_fab_plan_out is not None:
                plan_out_path = write_cap_inc_fab_plan(plan, args.cap_inc_fab_plan_out)
            if args.output_dir is not None or (args.out is None and args.cap_inc_fab_plan_out is None):
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-004"
                result_path, dir_plan_path = write_settlement_004_outputs(plan, contribution, output_dir)
            if args.json:
                sys.stdout.write(canonical_settlement_004_json(contribution))
            else:
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}): "
                    f"{len(contribution['capabilities'])} R0 capabilities, "
                    f"{len(contribution['tasks'])} maintenance tasks, "
                    f"{len(contribution['longevity_links'])} longevity links"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if plan_out_path is not None:
                    print(f"CAP-INC fab plan: {plan_out_path}")
                if result_path is not None and dir_plan_path is not None:
                    print(f"Reports: {result_path} and {dir_plan_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "emit-settlement-005":
            from .settlement_005 import (
                build_settlement_005_contribution,
                canonical_json as canonical_settlement_005_json,
                write_settlement_005_contribution,
                write_settlement_005_outputs,
            )

            contribution = build_settlement_005_contribution(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            contrib_out_path = None
            result_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_005_contribution(contribution, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-005"
                result_path = write_settlement_005_outputs(contribution, output_dir)
            if args.json:
                sys.stdout.write(canonical_settlement_005_json(contribution))
            else:
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}): "
                    f"{len(contribution['capabilities'])} R0 capabilities, "
                    f"{len(contribution['tasks'])} maintenance tasks, "
                    f"{len(contribution['longevity_links'])} longevity links, "
                    f"{len(contribution['dependencies'])} active dependencies"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "cap-inc-fab-plan-v2":
            from .cap_inc_fab_plan_v2 import (
                build_cap_inc_fab_plan_v2,
                canonical_json as canonical_cap_inc_fab_plan_v2_json,
                write_cap_inc_fab_plan_v2,
                write_cap_inc_fab_plan_v2_outputs,
            )

            plan = build_cap_inc_fab_plan_v2(
                data_root,
                scenario_path=args.scenario,
                task_assignments_path=args.task_assignments,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_cap_inc_fab_plan_v2(plan, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/cap-inc-fab-plan-v2"
                result_path = write_cap_inc_fab_plan_v2_outputs(plan, output_dir)
            if args.json:
                sys.stdout.write(canonical_cap_inc_fab_plan_v2_json(plan))
            else:
                summary = plan["portfolio_summary"]
                p3 = summary["phase3_recurring_fab_bay_study_totals"]
                cap_inc_totals = summary["cap_inc_one_time_study_totals"]
                drone_sum = summary["follow_me_drone_agent_wo_drn_001_summary"]
                print(
                    f"CAP-INC fab plan v2 {plan['scenario_id']} ({summary['site_count']} sites, "
                    f"Phase-3 fab_bay {p3['total_allocated_fab_bay_hours_per_week']} h/wk): "
                    f"active CAP-INC {cap_inc_totals['roadmap_7_site_total_hours']} h "
                    f"(+{cap_inc_totals['optional_deep_space_ship_hours']} h optional deep-space = "
                    f"{cap_inc_totals['total_hours_including_optional_deep_space_ship']} h), "
                    f"WO-DRN-001 recurring {drone_sum['recurring_envelope_hours_per_site_per_week']} h/wk "
                    f"(headroom {drone_sum['recurring_envelope_headroom_hours_per_site_per_week']} h/wk), "
                    f"pre-ops kit {drone_sum['one_time_commissioning_kit_setup_inclusive_hours_per_site']} h/kit, "
                    f"WO-LS-001 restored to {summary['wo_ls_001_restoration_summary']['restored_wo_ls_001_hours_per_enclosed_site_per_week']} h/wk"
                )
                if out_path is not None:
                    print(f"CAP-INC fab plan v2: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "emit-settlement-006":
            from .settlement_006 import (
                build_settlement_006_contribution,
                canonical_json as canonical_settlement_006_json,
                write_settlement_006_contribution,
                write_settlement_006_outputs,
            )

            contribution = build_settlement_006_contribution(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            contrib_out_path = None
            result_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_006_contribution(contribution, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-006"
                result_path = write_settlement_006_outputs(contribution, output_dir)
            if args.json:
                sys.stdout.write(canonical_settlement_006_json(contribution))
            else:
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}): "
                    f"{len(contribution['capabilities'])} R0 capabilities, "
                    f"{len(contribution['tasks'])} maintenance tasks, "
                    f"{len(contribution['longevity_links'])} longevity links, "
                    f"{len(contribution['dependencies'])} active dependencies"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "workshop-gantt-v1":
            from .workshop_gantt_v1 import (
                build_workshop_gantt_v1,
                canonical_json as canonical_workshop_gantt_v1_json,
                write_workshop_gantt_v1,
                write_workshop_gantt_v1_outputs,
            )

            doc = build_workshop_gantt_v1(
                data_root,
                scenario_path=args.scenario,
                task_assignments_path=args.task_assignments,
                site_summary_path=args.site_summary,
                counterfactual_path=args.counterfactual_cap_inc,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                operating_handoff_path=args.operating_handoff,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_workshop_gantt_v1(doc, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/workshop-gantt-v1"
                result_path = write_workshop_gantt_v1_outputs(doc, output_dir)
            if args.json:
                sys.stdout.write(canonical_workshop_gantt_v1_json(doc))
            else:
                p3 = doc["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"]
                storm = doc["daily_electrical_and_thermal_profiles"]["florida_storm_window_verification"]
                ctl = doc["florida_ctl01_energy_reconciliation"]["oce_full_attachment_rural_florida_duty"]
                gantt_sum = doc["portfolio_summary"]["gantt_makespan_summary_across_7_roadmap_sites"]
                print(
                    f"Workshop Gantt v1 {doc['scenario_id']} (Phase-3 fab_bay "
                    f"{p3['total_allocated_fab_bay_hours_per_week']} h/wk invariant, 0 displacement): "
                    f"pooled {gantt_sum['pooled_min_integer_weeks']}-{gantt_sum['pooled_max_integer_weeks']} wk vs "
                    f"dedicated {gantt_sum['dedicated_min_integer_weeks']}-{gantt_sum['dedicated_max_integer_weeks']} wk, "
                    f"FL workshop ends {storm['workshop_last_slot_end_clock']} ({storm['workshop_storm_shed_kwh']} kWh storm shed), "
                    f"FL CTL-01 {ctl['ac_charger_input_kwh_per_op_day']} kWh/op-day reconciled"
                )
                if out_path is not None:
                    print(f"Workshop Gantt v1: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, physical_fabrication_completed=false, "
                      "synthetic_illustrative_only=true, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "emit-settlement-007":
            from .settlement_007 import (
                build_settlement_007_contribution,
                canonical_json as canonical_settlement_007_json,
                write_settlement_007_contribution,
                write_settlement_007_outputs,
            )

            contribution = build_settlement_007_contribution(
                data_root,
                scenario_path=args.scenario,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            contrib_out_path = None
            result_path = None
            if args.out is not None:
                contrib_out_path = write_settlement_007_contribution(contribution, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/settlement-007"
                result_path = write_settlement_007_outputs(contribution, output_dir)
            if args.json:
                sys.stdout.write(canonical_settlement_007_json(contribution))
            else:
                print(
                    f"Settlement {contribution['scenario_id']} ({contribution['zone_id']}): "
                    f"{len(contribution['capabilities'])} R0 capabilities, "
                    f"{len(contribution['tasks'])} maintenance tasks, "
                    f"{len(contribution['longevity_links'])} longevity links, "
                    f"{len(contribution['dependencies'])} active dependencies"
                )
                if contrib_out_path is not None:
                    print(f"Contribution: {contrib_out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "workshop-campaign-bom-v1":
            from .workshop_campaign_bom_v1 import (
                build_workshop_campaign_bom_v1,
                canonical_json as canonical_workshop_campaign_bom_v1_json,
                write_workshop_campaign_bom_v1,
                write_workshop_campaign_bom_v1_outputs,
            )

            doc = build_workshop_campaign_bom_v1(
                data_root,
                scenario_path=args.scenario,
                task_assignments_path=args.task_assignments,
                site_summary_path=args.site_summary,
                counterfactual_path=args.counterfactual_cap_inc,
                energy_thermal_overlay_path=args.energy_thermal_overlay,
                fab_schedule_path=args.fab_schedule,
                implement_matrix_path=args.implement_matrix,
                deep_space_plan_path=args.deep_space_plan,
                work_breakdown=args.work_breakdown,
                quality_gates=args.quality_gates,
            )
            out_path = None
            result_path = None
            if args.out is not None:
                out_path = write_workshop_campaign_bom_v1(doc, args.out)
            if args.output_dir is not None or args.out is None:
                output_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/workshop-campaign-bom-v1"
                result_path = write_workshop_campaign_bom_v1_outputs(doc, output_dir)
            if args.json:
                sys.stdout.write(canonical_workshop_campaign_bom_v1_json(doc))
            else:
                p3 = doc["phase3_hub_reconciliation"]["phase3_recurring_fab_bay_study_totals"]
                ps = doc["portfolio_summary"]
                print(
                    f"Workshop campaign BOM v1 {doc['scenario_id']} (Phase-3 fab_bay "
                    f"{p3['total_allocated_fab_bay_hours_per_week']} h/wk invariant, 0 displacement): "
                    f"Tier-1 R2 drone {ps['tier_1_r2_per_atmospheric_site_13wk_gross_grams']} g/site "
                    f"({ps['tier_1_r2_per_atmospheric_site_1kg_spools_to_stock']} x 1 kg spools, r3_printed=false), "
                    f"Tier-2 R0 CAP-INC {ps['tier_2_r0_active_cap_inc_part_count']} parts (part_mass_kg=null)"
                )
                if out_path is not None:
                    print(f"Workshop campaign BOM v1: {out_path}")
                if result_path is not None:
                    print(f"Report: {result_path}")
                print("SIMULATION ONLY — R0 concept only, physical_fabrication_completed=false, "
                      "synthetic_illustrative_only=true, G0-G7 not_met, BG-001..015 UNRESOLVED, "
                      "sustainability=not_assessed, physical_flight_ready=false, habitability_assessed=false.")
            return 0
        if args.command == "catalog":
            from .equipment_catalog import (
                build_equipment_catalog_report,
                catalog_report_json,
                load_equipment_database,
                parse_kit_spec,
                plan_equipment_kit,
            )

            db = load_equipment_database(args.input)
            report = build_equipment_catalog_report(db)
            if args.kit:
                selections = [parse_kit_spec(spec) for spec in args.kit]
                report["kit_consolidation_plan"] = plan_equipment_kit(db, selections)
            payload = catalog_report_json(report)
            result_path = _atomic_write_text(args.output_dir / "result.json", payload, encoding="ascii")
            if args.json:
                sys.stdout.write(payload)
            else:
                c = report["counts"]
                print(
                    f"Equipment catalog ({report['status']}): {c['equipment_total']} equipment entries "
                    f"({c['modeled_concepts']} modeled, {c['attachment_concepts']} attachments, "
                    f"{c['fleet_placeholders']} placeholders), {c['materials_total']} materials, "
                    f"{c['shared_parts_total']} parts ({c['interchangeable_parts_used_by_multiple_equipment']} multi-equipment shared), "
                    f"{c['tooling_total']} tooling items, {c['applications_total']} application profiles"
                )
                if "kit_consolidation_plan" in report:
                    ks = report["kit_consolidation_plan"]["summary"]
                    print(
                        f"Kit consolidation ({ks['selected_equipment_entries']} entries / {ks['total_units']} units): "
                        f"{ks['consolidated_unique_part_skus']} unique SKUs (saved {ks['sku_reuse_reduction_count']} / {ks['sku_consolidation_pct']}%), "
                        f"{ks['total_mass_kg']} kg, ${ks['total_synthetic_cost_usd']} synthetic, {ks['total_shop_hours']} shop h"
                    )
                print(f"Report: {result_path}")
                print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — synthetic unquoted engineering data; no release authority.")
            return 0
        if args.command == "showroom-export":
            from .equipment_catalog import export_showroom_bundle, load_equipment_database

            db = load_equipment_database(args.input)
            manifest = export_showroom_bundle(
                db,
                args.output_dir,
                equipment_id=args.equipment,
                application_id=args.application,
            )
            payload = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
            if args.json:
                sys.stdout.write(payload)
            else:
                print(
                    f"3D Showroom export ({manifest['mode']}, {len(manifest['included_equipment_ids'])} equipment, "
                    f"{manifest['primitive_count']} primitives): {', '.join(a['filename'] for a in manifest['artifacts'])}"
                )
                print(f"Output directory: {args.output_dir}")
                print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — visualization envelopes only; not manufacturing CAD.")
            return 0
        if args.command == "mpg-analyze":
            return _run_mpg_analyze_cli(args.input, args.output_dir, args.json)
        if args.command == "mpg-sim":
            scenario_map = {
                "dining-rush": data_root / "examples/mpg01/synthetic-dining-rush.json",
                "tower-4l2b": data_root / "examples/mpg01/synthetic-tower-4l2b.json",
            }
            sim_input = args.input if args.input is not None else scenario_map[args.scenario]
            return _run_mpg_sim_cli(sim_input, args.output_dir, args.json)
        if args.command == "mpg-detail":
            return _run_mpg_detail_cli(args.input, args.output_dir, args.json)
        if args.command == "mpg-bench":
            return _run_mpg_bench_cli(args.input, args.records, args.output_dir, args.json, args.require_pass)
        if args.command == "mpg-electrical":
            return _run_mpg_electrical_cli(args.input, args.electrical_input, args.output_dir, args.json)
        if args.command == "mpg-frame":
            return _run_mpg_frame_cli(
                args.input,
                args.dining_scenario,
                args.tower_scenario,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-lift-sync":
            return _run_mpg_lift_sync_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-safety-case":
            return _run_mpg_safety_case_cli(
                args.root if args.root is not None else data_root,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-foundation":
            return _run_mpg_foundation_cli(
                args.input,
                args.dining_scenario,
                args.tower_scenario,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-erection-climate":
            return _run_mpg_erection_climate_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-dynamics-fatigue":
            return _run_mpg_dynamics_fatigue_cli(
                args.input,
                args.dining_scenario,
                args.tower_scenario,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-hydraulics-acoustics":
            return _run_mpg_hydraulics_acoustics_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-space-frame":
            return _run_mpg_space_frame_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-dispatch-queue":
            return _run_mpg_dispatch_queue_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-fire-corrosion-carbon":
            return _run_mpg_fire_corrosion_carbon_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-vehicle-ergonomics":
            return _run_mpg_vehicle_ergonomics_cli(
                args.input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-power-blackout-ev":
            return _run_mpg_power_blackout_ev_cli(
                args.input,
                args.electrical_input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-interlock-v2":
            return _run_mpg_interlock_v2_cli(
                args.input,
                args.electrical_input,
                args.output_dir,
                args.json,
            )
        if args.command == "mpg-interlock-reliability":
            return _run_mpg_interlock_reliability_cli(
                args.input,
                args.electrical_input,
                args.output_dir,
                args.json,
            )
        if args.command == "build-explorer":
            from .explorer import (
                EXPLORER_BUNDLE_REL,
                EXPLORER_HTML_REL,
                EXPLORER_NOJEKYLL_REL,
                PORTFOLIO_SUMMARY_REL,
                build_all_explorer_artifacts,
                check_committed_explorer_artifacts,
                write_explorer_artifacts,
            )

            if args.check and args.out is not None:
                raise ConfigError("--check and --out cannot be combined")
            target_root = Path(args.root) if args.root is not None else data_root
            if args.check:
                artifacts, mismatches = check_committed_explorer_artifacts(target_root)
                if mismatches:
                    for item in mismatches:
                        print(f"DRIFT: {item}", file=sys.stderr)
                    return 1
                if args.json:
                    sys.stdout.write(artifacts[EXPLORER_BUNDLE_REL].decode("ascii"))
                else:
                    print(
                        "Verified committed offline explorer & portfolio receipt: "
                        f"{EXPLORER_HTML_REL}, {EXPLORER_BUNDLE_REL}, {EXPLORER_NOJEKYLL_REL}, {PORTFOLIO_SUMMARY_REL}"
                    )
                    print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — zero external CDNs, zero release authority.")
                return 0
            artifacts = build_all_explorer_artifacts(target_root)
            written: list[Path] = []
            if args.out is not None:
                written = write_explorer_artifacts(artifacts, args.out)
            elif not args.json:
                written = write_explorer_artifacts(artifacts, target_root / "docs")
            if args.json:
                sys.stdout.write(artifacts[EXPLORER_BUNDLE_REL].decode("ascii"))
            else:
                print(
                    f"Built offline explorer ({len(artifacts[EXPLORER_HTML_REL])} B HTML, "
                    f"{len(artifacts[EXPLORER_BUNDLE_REL])} B bundle, "
                    f"{len(artifacts[PORTFOLIO_SUMMARY_REL])} B portfolio summary)"
                )
                for path in written:
                    print(f"Wrote: {path}")
                print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — zero external CDNs, zero release authority.")
            return 0
        if args.command == "portfolio-summary":
            from .explorer import (
                PORTFOLIO_SUMMARY_REL,
                build_all_explorer_artifacts,
                check_committed_explorer_artifacts,
            )

            if args.check and args.out is not None:
                raise ConfigError("--check and --out cannot be combined")
            target_root = Path(args.root) if args.root is not None else data_root
            if args.check:
                artifacts, mismatches = check_committed_explorer_artifacts(target_root)
                if mismatches:
                    for item in mismatches:
                        print(f"DRIFT: {item}", file=sys.stderr)
                    return 1
                if args.json:
                    sys.stdout.write(artifacts[PORTFOLIO_SUMMARY_REL].decode("ascii"))
                else:
                    print(f"Verified committed portfolio summary receipt: {PORTFOLIO_SUMMARY_REL}")
                    print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — acyclic SHA-256 pins verified.")
                return 0
            artifacts = build_all_explorer_artifacts(target_root)
            receipt_bytes = artifacts[PORTFOLIO_SUMMARY_REL]
            out_path = None
            if args.out is not None:
                out_path = _atomic_write_text(args.out, receipt_bytes.decode("ascii"), encoding="ascii")
            if args.json:
                sys.stdout.write(receipt_bytes.decode("ascii"))
            else:
                print(f"Portfolio summary receipt ({len(receipt_bytes)} B, acyclic SHA-256 pins)")
                if out_path is not None:
                    print(f"Wrote: {out_path}")
                print("CONCEPT ONLY (SIMULATED_UNREVIEWED) — zero timestamps, zero commit SHAs, zero release authority.")
            return 0
        if args.command == "acms-check":
            from .acms_corpus import check_corpus, discover_root, report_json
            from .acms_workcell_studio import check_corpus_with_studio

            target_root = discover_root(args.root if args.root is not None else data_root)
            report = check_corpus_with_studio(target_root) if args.site else check_corpus(target_root)
            if report.has_path_error:
                raise ConfigError("; ".join(report.errors))
            if args.json:
                sys.stdout.write(report_json(report))
            else:
                print(
                    f"ACMS-01 corpus ({report.status}): {report.gates_signed}/{report.gate_count} gates signed, "
                    f"{report.register_rows} interface rows, {report.matrix_rows} matrix rows, "
                    f"{report.live_oce_targets} live OCE targets"
                )
                for err in report.errors:
                    print(f"ERROR: {err}", file=sys.stderr)
            return 0 if report.ok else 1
        if args.command == "acms-engineering":
            from .acms_corpus import discover_root
            from .acms_engineering import (
                HTML_REL,
                build_engineering_bundle,
                bundle_to_json,
                render_engineering_html,
            )

            target_root = discover_root(args.root if args.root is not None else data_root)

            def _warn_engineering_drift(bundle: dict[str, Any]) -> None:
                pin_check = bundle["pillar_1"]["corpus_pin_verification"]
                if not pin_check["all_matched"] or pin_check.get("missing_clauses"):
                    print(
                        "WARNING: corpus pin verification drift "
                        f"({pin_check['matched_pins']}/{pin_check['total_pins']}); "
                        f"missing_clauses={pin_check.get('missing_clauses', [])}",
                        file=sys.stderr,
                    )
                adr_check = bundle.get("adr0002_alignment", {})
                if not adr_check.get("all_clauses_aligned"):
                    print("WARNING: ADR-0002 clause alignment drift detected", file=sys.stderr)

            rc, bundle, out_path = _run_acms_studio_html_cli(
                target_root=target_root,
                default_rel=HTML_REL,
                out_arg=args.out,
                check_mode=args.check,
                json_mode=args.json,
                label="acms-engineering",
                build_bundle=lambda: build_engineering_bundle(target_root),
                render_html=lambda b, p: render_engineering_html(b, root=target_root, out=p),
                serialize_json=bundle_to_json,
                on_bundle_ready=_warn_engineering_drift,
            )
            if rc != 0:
                return rc
            assert bundle is not None
            if not args.json:
                verdict = bundle["verdict"]
                g_signed = bundle["gates_signed"]
                g_total = bundle["gates_total"]
                if args.check:
                    print(f"Verified committed ACMS engineering studio: {HTML_REL}")
                    print(f"CONCEPT ONLY ({verdict}) - {g_signed}/{g_total} ACMS gates signed; no physical validation.")
                else:
                    p1 = bundle["pillar_1"]
                    p2 = bundle["pillar_2"]
                    p3 = bundle["pillar_3"]
                    t4_suite = p2["t4_fault_injection_suite"]
                    t4_passed = sum(1 for sc in t4_suite["scenarios"] if sc.get("fail_closed_verified"))
                    t4_total = t4_suite["scenario_count"]
                    t10_passed = sum(1 for sc in p3["scenarios"] if sc.get("pass"))
                    t10_total = p3["scenario_count"]
                    print(
                        f"ACMS-01 engineering ({verdict}, {g_signed}/{g_total} gates): "
                        f"unmapped OCE IF-*={p1['interface_coverage_audit']['unmapped_count']}/"
                        f"{p1['interface_coverage_audit']['oce_interface_count']}, "
                        f"T4 fail-closed={t4_passed}/{t4_total}, "
                        f"T10 passed={t10_passed}/{t10_total}"
                    )
                    if out_path is not None:
                        print(f"Wrote: {out_path}")
                    print(f"CONCEPT ONLY ({verdict}) - zero external CDNs, zero physical validation.")
            return 0
        if args.command == "acms-hardware":
            from .acms_hardware import (
                ACMS_PACKAGES_BY_KEY,
                acms_hardware_result_json,
                build_acms_hardware_suite_envelope,
                calculate_acms_hardware_analysis,
                load_acms_hardware_input,
                run_all_acms_hardware_analyses,
            )

            if args.machine == "all":
                if args.input is not None:
                    raise ConfigError("--input cannot be combined with --machine all; select one machine key")
                all_results = run_all_acms_hardware_analyses(data_root)
                envelope = build_acms_hardware_suite_envelope(all_results)
                out_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/analysis/acms-hardware"
                payload = acms_hardware_result_json(envelope)
                result_path = _atomic_write_text(out_dir / "result.json", payload, encoding="ascii")
                if args.json:
                    sys.stdout.write(payload)
                else:
                    print(f"ACMS Tier A hardware suite ({len(all_results)} machines, CONCEPT ONLY / UNREVIEWED):")
                    for key, doc in all_results.items():
                        flags = ",".join(doc["surfacedContradictions"]) if doc["surfacedContradictions"] else "none"
                        print(f"  {doc['analysisId']} ({doc['equipmentId']}): {doc['results']['headlineMetric']} [contradictions: {flags}]")
                    print(f"Result: {result_path}")
                    print("UNREVIEWED synthetic SI screens only; acceptance NOT_ASSESSED; no physical validation.")
                return 0
            spec = ACMS_PACKAGES_BY_KEY[args.machine]
            input_path = args.input if args.input is not None else data_root / spec.input_rel
            out_dir = args.output_dir if args.output_dir is not None else Path.cwd() / spec.default_output_dir
            model = load_acms_hardware_input(input_path, expected_machine=args.machine)
            result = calculate_acms_hardware_analysis(model)
            payload = acms_hardware_result_json(result)
            result_path = _atomic_write_text(out_dir / "result.json", payload, encoding="ascii")
            if args.json:
                sys.stdout.write(payload)
            else:
                flags = ",".join(result["surfacedContradictions"]) if result["surfacedContradictions"] else "none"
                print(f"Analysis {result['analysisId']} ({result['equipmentId']}): {result['results']['headlineMetric']}")
                print(f"Surfaced ACMS contradictions: {flags}")
                print(f"Result: {result_path}")
                print("UNREVIEWED synthetic SI screen only; acceptance NOT_ASSESSED; no physical validation.")
            return 0
        if args.command == "acms-workcell":
            from . import acms_room, acms_workcell
            from .acms_corpus import discover_root, load_corpus
            from .acms_workcell_geometry import Geometry
            from .acms_workcell_studio import (
                WORKCELL_HTML_REL,
                build_workcell_bundle,
                render_workcell_studio,
            )

            target_root = discover_root(args.root if args.root is not None else data_root)
            if args.study == "all":
                if any(
                    opt is not None
                    for opt in (args.scenario, args.glb, args.scad, args.step, args.geometry)
                ):
                    raise ConfigError(
                        "--scenario, --glb, --scad, --step, and --geometry require "
                        "--study service-bay or --study room-assembly"
                    )
                corpus_holder: list[Any] = []

                def _build_workcell() -> dict[str, Any]:
                    corpus = load_corpus(target_root, allow_missing_studio_html=True)
                    corpus_holder.append(corpus)
                    return build_workcell_bundle(corpus)

                rc, bundle, out_path = _run_acms_studio_html_cli(
                    target_root=target_root,
                    default_rel=WORKCELL_HTML_REL,
                    out_arg=args.out,
                    check_mode=args.check,
                    json_mode=args.json,
                    label="acms-workcell",
                    build_bundle=_build_workcell,
                    render_html=lambda b, p: render_workcell_studio(corpus_holder[0], p, bundle=b),
                    serialize_json=lambda b: json.dumps(b, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n",
                )
                if rc != 0:
                    return rc
                if not args.json:
                    corpus = corpus_holder[0]
                    g_signed = corpus.gate_counts.get("signed", 0)
                    g_total = len(corpus.gates)
                    if args.check:
                        print(f"Verified committed ACMS workcell studio: {WORKCELL_HTML_REL}")
                        print(f"CONCEPT ONLY ({corpus.verdict}) - {g_signed}/{g_total} ACMS gates signed; no physical validation.")
                    else:
                        print(
                            f"ACMS-01 workcell studio ({corpus.verdict}, {g_signed}/{g_total} gates): "
                            f"{len(acms_room.SCENARIOS)} room scenarios, {len(acms_workcell.SCENARIOS)} service-bay scenarios"
                        )
                        if out_path is not None:
                            print(f"Wrote: {out_path}")
                        print(f"CONCEPT ONLY ({corpus.verdict}) - zero external CDNs, zero physical validation.")
                return 0

            if args.check:
                raise ConfigError("--check cannot be combined with --study service-bay or --study room-assembly")
            if args.out is not None:
                raise ConfigError("--out cannot be combined with --study service-bay or --study room-assembly")
            scenario = args.scenario if args.scenario is not None else "nominal"
            if args.study == "service-bay":
                if scenario not in acms_workcell.SCENARIOS:
                    raise ConfigError(
                        f"unknown service-bay scenario {scenario!r}; expected one of: "
                        + ", ".join(acms_workcell.SCENARIOS)
                    )
                geometry = None
                if args.geometry is not None:
                    geom_path = args.geometry if args.geometry.is_absolute() else Path.cwd() / args.geometry
                    geom_err = validate_html_out_path(geom_path, root=target_root)
                    if geom_err is not None:
                        raise ConfigError(f"--geometry {geom_err}")
                    try:
                        geom_st = geom_path.lstat()
                    except OSError as exc:
                        raise ConfigError(f"cannot stat --geometry file {geom_path}: {exc}") from exc
                    if stat.S_ISLNK(geom_st.st_mode) or not stat.S_ISREG(geom_st.st_mode):
                        raise ConfigError(f"--geometry must be a regular non-symlink file: {geom_path}")
                    geom_obj = parse_json_text(geom_path.read_text(encoding="utf-8"), geom_path)
                    geometry = Geometry.from_values(geom_obj)
                trace = acms_workcell.replay(scenario, geometry)
            else:
                if args.geometry is not None:
                    raise ConfigError("--geometry is only supported with --study service-bay")
                if scenario not in acms_room.SCENARIOS:
                    raise ConfigError(
                        f"unknown room-assembly scenario {scenario!r}; expected one of: "
                        + ", ".join(acms_room.SCENARIOS)
                    )
                trace = acms_room.replay(scenario)

            step = args.step if args.step is not None else len(trace["frames"]) - 1
            has_snapshot = args.glb is not None or args.scad is not None
            if (args.step is not None and not has_snapshot) or not (0 <= step < len(trace["frames"])):
                raise ConfigError("--step requires a snapshot path (--glb or --scad) and a valid zero-based replay step")
            if args.glb is not None:
                glb_path = args.glb if args.glb.is_absolute() else Path.cwd() / args.glb
                _atomic_write_bytes(glb_path, acms_workcell.glb_snapshot(trace, step), root=target_root)
            if args.scad is not None:
                scad_path = args.scad if args.scad.is_absolute() else Path.cwd() / args.scad
                scad_text = (
                    acms_room.scad_snapshot(trace, step)
                    if args.study == "room-assembly"
                    else acms_workcell.scad_snapshot(trace, step)
                )
                _atomic_write_text(scad_path, scad_text, encoding="utf-8", root=target_root)
            sys.stdout.write(
                json.dumps(trace, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
            )
            return 0
        if args.command == "acms-supply":
            from .acms_corpus import discover_root
            from .acms_supply_equipment import (
                SUPPLY_HTML_REL,
                build_supply_equipment_bundle,
                bundle_to_json,
                render_supply_equipment_html,
            )

            target_root = discover_root(args.root if args.root is not None else data_root)
            rc, bundle, out_path = _run_acms_studio_html_cli(
                target_root=target_root,
                default_rel=SUPPLY_HTML_REL,
                out_arg=args.out,
                check_mode=args.check,
                json_mode=args.json,
                label="acms-supply-equipment",
                build_bundle=lambda: build_supply_equipment_bundle(target_root),
                render_html=lambda b, p: render_supply_equipment_html(b, root=target_root, out=p),
                serialize_json=bundle_to_json,
            )
            if rc != 0:
                return rc
            assert bundle is not None
            if not args.json:
                verdict = bundle["verdict"]
                g_signed = bundle["gates_signed"]
                g_total = bundle["gates_total"]
                if args.check:
                    print(f"Verified committed ACMS supply & equipment studio: {SUPPLY_HTML_REL}")
                    print(f"CONCEPT ONLY ({verdict}) - {g_signed}/{g_total} ACMS gates signed; no physical validation.")
                else:
                    v1 = bundle["visual_1_materials_usgs"]
                    v4 = bundle["visual_4_equipment_matrix"]
                    v5 = bundle["visual_5_bootstrap_graph"]
                    print(
                        f"ACMS-01 supply & equipment ({verdict}, {g_signed}/{g_total} gates): "
                        f"{v1['material_count']} DD03 materials, {v4['equipment_class_count']} + {v4['p1_rig_count']} classes/rigs, "
                        f"{v5['tooling_count']} tools, {v5['shared_part_count']} shared parts"
                    )
                    if out_path is not None:
                        print(f"Wrote: {out_path}")
                    print(f"CONCEPT ONLY ({verdict}) - zero external CDNs, zero physical validation.")
            return 0
        if args.command == "acms-v2":
            from .acms_v2_compiler import acms_v2_compiler_json, compile_acms_v2_building, export_acms_v2_mjcf
            from .acms_v2_dynamics import acms_v2_dynamics_json, run_acms_v2_dynamics_suite
            from .acms_v2_physics import acms_v2_physics_json, run_acms_v2_physics_suite
            from .acms_v2_rig0 import acms_v2_rig0_json, parse_rig0_csv, run_acms_v2_rig0_suite
            from .acms_v2_rig0_drawings import render_rig0_drawings
            from .acms_v2_rig1 import acms_v2_rig1_json, parse_rig1_csv, run_acms_v2_rig1_suite
            from .acms_v2_rig1_drawings import render_rig1_drawings
            from .acms_v2_rig2 import acms_v2_rig2_json, parse_rig2_csv, run_acms_v2_rig2_suite
            from .acms_v2_rig2_drawings import render_rig2_drawings
            from .acms_v2_rig3 import acms_v2_rig3_json, parse_rig3_csv, run_acms_v2_rig3_suite
            from .acms_v2_rig3_drawings import render_rig3_drawings
            from .acms_v2_rig4 import acms_v2_rig4_json, parse_rig4_csv, run_acms_v2_rig4_suite
            from .acms_v2_rig4_drawings import render_rig4_drawings
            from .acms_v2_rig5 import acms_v2_rig5_json, parse_rig5_csv, run_acms_v2_rig5_suite
            from .acms_v2_rig5_drawings import render_rig5_drawings
            from .acms_v2_feedstock_cells import acms_v2_cells_json, parse_cells_csv, run_acms_v2_cells_suite
            from .acms_v2_feedstock_drawings import render_cells_drawings
            from .acms_v2_fleet_bootstrap import acms_v2_fleet_json, parse_fleet_csv, run_acms_v2_fleet_suite
            from .acms_v2_fleet_drawings import render_fleet_drawings
            from .acms_v2_studio import (
                ACMS_V2_HTML_REL,
                build_acms_v2_suite_bundle,
                render_acms_v2_studio_html,
                serialize_acms_v2_bundle_json,
            )
            from .resources import is_source_repository

            mode_count = sum(
                1
                for flag in (
                    args.physics,
                    args.compile is not None,
                    args.simulate,
                    args.all,
                    args.rig0,
                    args.rig1,
                    args.rig2,
                    args.rig3,
                    args.rig4,
                    args.rig5,
                    args.cells,
                    args.fleet,
                    args.studio,
                    args.check,
                )
                if flag
            )
            if args.rig0_data is not None and not args.rig0:
                raise ConfigError("--rig0-data requires --rig0")
            if args.rig1_data is not None and not args.rig1:
                raise ConfigError("--rig1-data requires --rig1")
            if args.rig2_data is not None and not args.rig2:
                raise ConfigError("--rig2-data requires --rig2")
            if args.rig3_data is not None and not args.rig3:
                raise ConfigError("--rig3-data requires --rig3")
            if args.rig4_data is not None and not args.rig4:
                raise ConfigError("--rig4-data requires --rig4")
            if args.rig5_data is not None and not args.rig5:
                raise ConfigError("--rig5-data requires --rig5")
            if args.cells_data is not None and not args.cells:
                raise ConfigError("--cells-data requires --cells")
            if args.fleet_data is not None and not args.fleet:
                raise ConfigError("--fleet-data requires --fleet")
            if args.drawings_out is not None and not (args.rig0 or args.rig1 or args.rig2 or args.rig3 or args.rig4 or args.rig5 or args.cells or args.fleet):
                raise ConfigError("--drawings-out requires --rig0, --rig1, --rig2, --rig3, --rig4, --rig5, --cells, or --fleet")
            if args.mjcf_out is not None and args.compile is None:
                raise ConfigError("--mjcf-out requires --compile <V0..V4>")
            if args.check and args.out is not None:
                raise ConfigError("--check and --out cannot be combined")
            if args.out is not None and not args.studio:
                raise ConfigError("--out is only valid with --studio")
            if args.root is not None and args.out is not None:
                raise ConfigError("--root cannot be combined with --out")
            if args.root is not None and not (args.studio or args.check):
                raise ConfigError("--root is only valid with --studio or --check")
            if args.studio and args.check:
                raise ConfigError("--studio and --check cannot be combined")
            if args.studio or args.check:
                if (
                    args.physics
                    or args.compile is not None
                    or args.simulate
                    or args.all
                    or args.rig0
                    or args.rig1
                    or args.rig2
                    or args.rig3
                    or args.rig4
                    or args.rig5
                    or args.cells
                    or args.fleet
                    or args.output_dir is not None
                ):
                    raise ConfigError(
                        "--studio/--check cannot be combined with --physics, --compile, --simulate, --all, --rig0, --rig1, --rig2, --rig3, --rig4, --rig5, --cells, --fleet, or --output-dir"
                    )
                if args.root is not None:
                    raw_root = args.root if args.root.is_absolute() else Path.cwd() / args.root
                    check_anchored_parent_symlinks(raw_root)
                    if not raw_root.is_dir():
                        raise ConfigError(f"--root is not a directory: {raw_root}")
                    target_root = raw_root
                else:
                    target_root = data_root
                if args.check or args.out is None:
                    if not is_source_repository(target_root):
                        raise ConfigError(f"source checkout required for docs/acms-v2-machines.html ({target_root})")
                rc, bundle, out_path = _run_acms_studio_html_cli(
                    target_root=target_root,
                    default_rel=ACMS_V2_HTML_REL,
                    out_arg=args.out,
                    check_mode=args.check,
                    json_mode=args.json,
                    label="acms-v2-machines",
                    build_bundle=build_acms_v2_suite_bundle,
                    render_html=render_acms_v2_studio_html,
                    serialize_json=serialize_acms_v2_bundle_json,
                )
                if rc != 0:
                    return rc
                if not args.json and bundle is not None:
                    phys = bundle["physics"]
                    if args.check:
                        print(f"Verified committed ACMS-V2 studio: {ACMS_V2_HTML_REL}")
                    else:
                        print(
                            f"ACMS-V2 Machine-First Studio: {phys['closedContradictionCount']}/{phys['totalContradictionCount']} "
                            f"contradictions closed, {bundle['dynamics']['passedCount']}/{bundle['dynamics']['totalCount']} dynamics passed"
                        )
                        if out_path is not None:
                            print(f"Wrote: {out_path}")
                    print("CONCEPT ONLY (AGENT_AUTHORED_UNREVIEWED / NOT_ASSESSED) - zero physical validation.")
                return 0
            if mode_count > 1:
                raise ConfigError("specify at most one mode among --physics, --compile, --simulate, --all, --rig0, --rig1, --rig2, --rig3, --rig4, --rig5, --cells, --fleet")

            def _read_confined_rig_csv(raw_arg: Path, flag_name: str) -> str:
                data_path = raw_arg if raw_arg.is_absolute() else Path.cwd() / raw_arg
                check_anchored_parent_symlinks(data_path)
                try:
                    data_st = data_path.lstat()
                except OSError as exc:
                    raise ConfigError(f"cannot stat {flag_name} file {data_path}: {exc}") from exc
                if stat.S_ISLNK(data_st.st_mode) or not stat.S_ISREG(data_st.st_mode):
                    raise ConfigError(f"{flag_name} must be a regular non-symlink file: {data_path}")
                if data_st.st_size > 5_000_000:
                    raise ConfigError(f"{flag_name} exceeds the 5 MB limit")
                return data_path.read_text(encoding="utf-8")

            out_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/acms-v2"
            if args.physics:
                doc = run_acms_v2_physics_suite()
                payload = acms_v2_physics_json(doc)
            elif args.compile is not None:
                doc = compile_acms_v2_building(
                    args.compile,
                    seismic_design_category=args.seismic_category,
                    seismic_detailing=args.seismic_detailing,
                )
                payload = acms_v2_compiler_json(doc)
                if args.mjcf_out is not None:
                    mjcf_path = args.mjcf_out if args.mjcf_out.is_absolute() else Path.cwd() / args.mjcf_out
                    _atomic_write_text(mjcf_path, export_acms_v2_mjcf(doc), encoding="ascii")
            elif args.simulate:
                doc = run_acms_v2_dynamics_suite()
                payload = acms_v2_dynamics_json(doc)
            elif args.rig0:
                records = (
                    parse_rig0_csv(_read_confined_rig_csv(args.rig0_data, "--rig0-data"))
                    if args.rig0_data is not None
                    else None
                )
                doc = run_acms_v2_rig0_suite(records)
                payload = acms_v2_rig0_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig0_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.rig1:
                records = (
                    parse_rig1_csv(_read_confined_rig_csv(args.rig1_data, "--rig1-data"))
                    if args.rig1_data is not None
                    else None
                )
                doc = run_acms_v2_rig1_suite(records)
                payload = acms_v2_rig1_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig1_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.rig2:
                records = (
                    parse_rig2_csv(_read_confined_rig_csv(args.rig2_data, "--rig2-data"))
                    if args.rig2_data is not None
                    else None
                )
                doc = run_acms_v2_rig2_suite(records)
                payload = acms_v2_rig2_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig2_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.rig3:
                records = (
                    parse_rig3_csv(_read_confined_rig_csv(args.rig3_data, "--rig3-data"))
                    if args.rig3_data is not None
                    else None
                )
                doc = run_acms_v2_rig3_suite(records)
                payload = acms_v2_rig3_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig3_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.rig4:
                records = (
                    parse_rig4_csv(_read_confined_rig_csv(args.rig4_data, "--rig4-data"))
                    if args.rig4_data is not None
                    else None
                )
                doc = run_acms_v2_rig4_suite(records)
                payload = acms_v2_rig4_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig4_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.rig5:
                records = (
                    parse_rig5_csv(_read_confined_rig_csv(args.rig5_data, "--rig5-data"))
                    if args.rig5_data is not None
                    else None
                )
                doc = run_acms_v2_rig5_suite(records)
                payload = acms_v2_rig5_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_rig5_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.cells:
                records = (
                    parse_cells_csv(_read_confined_rig_csv(args.cells_data, "--cells-data"))
                    if args.cells_data is not None
                    else None
                )
                doc = run_acms_v2_cells_suite(records)
                payload = acms_v2_cells_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_cells_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            elif args.fleet:
                records = (
                    parse_fleet_csv(_read_confined_rig_csv(args.fleet_data, "--fleet-data"))
                    if args.fleet_data is not None
                    else None
                )
                doc = run_acms_v2_fleet_suite(records)
                payload = acms_v2_fleet_json(doc)
                if args.drawings_out is not None:
                    drawings_dir = args.drawings_out if args.drawings_out.is_absolute() else Path.cwd() / args.drawings_out
                    check_anchored_parent_symlinks(drawings_dir)
                    for name, svg in render_fleet_drawings().items():
                        _atomic_write_text(drawings_dir / name, svg, encoding="ascii")
            else:
                doc = build_acms_v2_suite_bundle()
                payload = serialize_acms_v2_bundle_json(doc)

            result_path = _atomic_write_text(out_dir / "result.json", payload, encoding="ascii")
            if args.json:
                sys.stdout.write(payload)
            else:
                print(f"ACMS-V2 ({doc['schema']} | {doc['acceptanceStatus']} / {doc['reviewStatus']}): wrote {result_path}")
                print("CONCEPT ONLY — pure-stdlib SI simulation; no physical validation performed.")
            return 0
        if args.command == "bunker-mining":
            from .resources import is_source_repository
            from .bunker_mining_drawings import render_all_bunker_mining_drawings
            from .bunker_mining_studio import (
                BUNKER_MINING_HTML_REL,
                build_bunker_mining_bundle,
                render_bunker_mining_studio_html,
                serialize_bunker_mining_json,
            )

            studio_mode = args.studio or args.check
            if args.studio and args.check:
                raise ConfigError("--studio and --check cannot be combined")
            if studio_mode:
                if (
                    args.output_dir is not None
                    or args.scale != "all"
                    or args.strata != "all"
                    or args.excavation_mode != "benched"
                    or args.sites != 3
                    or args.spacing_km != 100.0
                ):
                    raise ConfigError(
                        "--studio/--check cannot be combined with --output-dir or non-default --scale/--strata/--excavation-mode/--sites/--spacing-km"
                    )
                if args.root is not None:
                    raw_root = args.root if args.root.is_absolute() else Path.cwd() / args.root
                    check_anchored_parent_symlinks(raw_root)
                    if not raw_root.is_dir():
                        raise ConfigError(f"--root is not a directory: {raw_root}")
                    target_root = raw_root
                else:
                    target_root = data_root
                if args.check or args.out is None:
                    if not is_source_repository(target_root):
                        raise ConfigError(f"source checkout required for {BUNKER_MINING_HTML_REL} ({target_root})")
                rc, bundle, out_path = _run_acms_studio_html_cli(
                    target_root=target_root,
                    default_rel=BUNKER_MINING_HTML_REL,
                    out_arg=args.out,
                    check_mode=args.check,
                    json_mode=args.json,
                    label="bunker-mining-studio",
                    build_bundle=lambda: build_bunker_mining_bundle(root=target_root),
                    render_html=lambda b, _p: render_bunker_mining_studio_html(b),
                    serialize_json=serialize_bunker_mining_json,
                )
                if rc != 0:
                    return rc
                if not args.json and bundle is not None:
                    if args.check:
                        print(f"Verified committed Bunker & Mining studio: {BUNKER_MINING_HTML_REL}")
                    else:
                        print(
                            f"Bunker & Mining Studio: {len(bundle['bunkerScales'])} scales, "
                            f"{bundle['equipmentAndMaintenance']['catalogEquipmentTotal']} catalog machines, "
                            f"{len(bundle['drawingFiles'])} SVG blueprints"
                        )
                        if out_path is not None:
                            print(f"Wrote: {out_path}")
                    print("CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED) - zero physical validation or occupancy authority.")
                return 0

            if args.out is not None or args.root is not None:
                raise ConfigError("--out and --root require --studio or --check")
            out_dir = args.output_dir if args.output_dir is not None else Path.cwd() / "builds/bunker-mining"
            check_anchored_parent_symlinks(out_dir)
            doc = build_bunker_mining_bundle(
                root=data_root,
                scale_filter=args.scale,
                strata_filter=args.strata,
                excavation_mode=args.excavation_mode,
                site_count=args.sites,
                inter_site_spacing_km=args.spacing_km,
            )
            payload = serialize_bunker_mining_json(doc)
            result_path = _atomic_write_text(out_dir / "result.json", payload, encoding="ascii")
            drawings = render_all_bunker_mining_drawings(doc)
            for dwg_name, svg_text in drawings.items():
                _atomic_write_text(out_dir / dwg_name, svg_text, encoding="ascii")
            if args.json:
                sys.stdout.write(payload)
            else:
                print(
                    f"Bunker & Mining Suite ({doc['schema']} | {doc['status']}): "
                    f"wrote {result_path} and {len(drawings)} SVG blueprints"
                )
                print("CONCEPT ONLY (SIMULATED_UNREVIEWED) - zero physical validation, zero quotes, zero occupancy authority.")
            return 0
    except (ConfigError, OSError, ValueError, OverflowError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
