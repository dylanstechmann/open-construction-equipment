# SPDX-License-Identifier: Apache-2.0
"""Deterministic, synthetic replay of a single building service bay."""

from __future__ import annotations

from dataclasses import asdict, replace
import json
from math import cos, hypot, radians, sin
from struct import pack

from open_construction_equipment.acms_workcell_coordination import Coordination, Observation, ORIGINAL_SERIAL, SPARE_SERIAL
from open_construction_equipment.acms_workcell_geometry import Box, Geometry, Motion, Pose


SCENARIOS = {
    "nominal": "Nominal lifecycle",
    "blocked-aisle": "Blocked service aisle",
    "turn-clips": "Obstruction during turn",
    "misaligned-cartridge": "Misaligned cartridge",
    "failed-verification": "Failed replacement verification",
    "unconfirmed-handoff": "Unconfirmed equipment handoff",
    "handoff-retry": "Delayed handoff receipt",
    "lease-recovery": "Lease loss and recovery",
    "lease-unresolved": "Lease loss with conflicting observation",
}
LEASE_LOSS_SCENARIOS = ("lease-recovery", "lease-unresolved")
HOLDING_POINTS = {
    "carrier": "Carrier", "installer": "Installer", "crawler": "Crawler",
    "handoff-pad": "Handoff fixture", "spare-pad": "Spare fixture",
    "rack": "Service rack", "returns-pad": "Returns pad",
}
PALETTE = {
    "ground": "#252f38", "structure": "#728594", "access": "#89c8cc",
    "electric": "#f6c959", "water": "#4da7eb", "air": "#87b496",
    "carrier": "#eeae63", "crawler": "#56d8cc", "gantry": "#a9a7f0",
    "track": "#131d25", "module": "#c4efad", "tool": "#abdcee",
    "obstruction": "#ff826b",
}
DOCK_X = 4.2
GALLERY_FRONT = 2.5
RACK = (10.5, 4.24, 0.78)
RETURN_PAD = (1.1, 1.3, 0.25)
INSTALLER_HOME = (4.2, 4.08, 2.02)
INSTALLER_BAY = (10.5, 4.08, 2.02)
AISLE_CRATE = Box("obstruction", "Displaced crate", (7.5, 2.85, 0.30), (0.9, 0.70, 0.6), "obstruction")
TURN_CRATE = Box("obstruction", "Crate at the turn", (10.5, 2.57, 0.16), (0.42, 0.18, 0.32), "obstruction")
FIXED = (
    Box("apron", "Workcell floor", (6, 3.5, -0.17), (14, 8, 0.34), "ground"),
    Box("slab", "Building slab", (9.05, 4.6, -0.04), (6.8, 4.65, 0.14), "structure"),
    Box("back-wall", "Rear wall", (9.05, 6.87, 0.83), (6.8, 0.16, 1.65), "structure"),
    Box("left-pier", "Cutaway pier", (5.78, 6.69, 1.23), (0.30, 0.32, 2.4), "structure"),
    Box("right-pier", "Cutaway pier", (12.30, 6.69, 1.23), (0.30, 0.32, 2.4), "structure"),
    Box("beam", "Cutaway beam", (9.04, 6.69, 2.42), (6.8, 0.30, 0.27), "structure"),
    Box("divider-front", "Front gallery boundary", (8.85, 2.4, 0.14), (5.8, 0.20, 0.27), "structure"),
    Box("return-mark", "Returns pad", (1.1, 1.3, 0.006), (1.32, 1.03, 0.012), "access"),
    Box("service-rack", "Service rack deck", (11, 4.42, 0.27), (2.35, 0.95, 0.54), "structure"),
    Box("connection-panel", "Utility interface panel", (11, 4.77, 0.82), (2.35, 0.23, 0.97), "structure"),
    Box("electric-tray", "Electrical routing", (9.1, 6.50, 1.40), (5.85, 0.15, 0.10), "electric"),
    Box("water-trunk", "Water routing", (9.1, 6.50, 1.08), (5.85, 0.14, 0.12), "water"),
    Box("air-trunk", "Air duct routing", (9.1, 6.46, 0.70), (5.85, 0.24, 0.30), "air"),
    Box("electric-branch", "Electrical branch", (11.35, 5.58, 1.40), (0.14, 1.70, 0.10), "electric"),
    Box("water-branch", "Water branch", (11.05, 5.58, 1.08), (0.14, 1.70, 0.12), "water"),
    Box("air-branch", "Air duct branch", (10.5, 5.58, 0.83), (0.24, 1.70, 0.30), "air"),
    Box("installer-entry-post", "Installer rail support", (4.0, 4.08, 1.1), (0.16, 0.16, 2.2), "gantry"),
    Box("installer-bay-post", "Installer rail support", (11.15, 4.08, 1.1), (0.16, 0.16, 2.2), "gantry"),
    Box("installer-rail", "Overhead installer rail", (7.58, 4.08, 2.19), (7.32, 0.15, 0.13), "gantry"),
)
CARRIER = Box("carrier", "OCE-CTL-01 role - carrier", (1.5, 3.2, 0.45), (1.52, 1.13, 0.65), "carrier")
INSTALLER = Box("installer", "Installer trolley", INSTALLER_HOME, (0.40, 0.34, 0.25), "gantry")
HEAD = Box("tool", "Crawler fork head", (0, 0, 0), (0.28, 0.28, 0.06), "tool")
TRAVEL_OBSTACLES = {
    "divider-front", "divider-rear", "service-rack", "connection-panel",
    "installer-entry-post", "installer-bay-post", "rack-left", "rack-right", "rack-header", "rack-sill",
}


def service_layout(g: Geometry) -> tuple[Box, ...]:
    rear = GALLERY_FRONT + g.aisle_width_m
    x, y, z = RACK
    half_width = g.opening_width_m / 2
    half_height = g.opening_height_m / 2
    return (*FIXED,
            Box("divider-rear", "Rear gallery boundary", (7.8, rear + .10, .14),
                (3.9, .20, .27), "structure"),
            Box("floor-mark", "Handoff pad", (DOCK_X, (GALLERY_FRONT + rear) / 2, .006),
                (1.48, 1.6, .012), "access"),
            Box("rack-left", "Left opening jamb", (x - half_width - .04, y, z),
                (.08, .58, g.opening_height_m), "structure"),
            Box("rack-right", "Right opening jamb", (x + half_width + .04, y, z),
                (.08, .58, g.opening_height_m), "structure"),
            Box("rack-header", "Top of rack opening", (x, y, z + half_height + .02),
                (g.opening_width_m + .16, .58, .04), "structure"),
            Box("rack-sill", "Bottom of rack opening", (x, y, z - half_height - .02),
                (g.opening_width_m + .16, .58, .04), "structure"))


def tracks_for(body: Box) -> tuple[Box, Box]:
    length, width, _ = body.size
    return tuple(Box(f"{body.id}-track-{side}", f"{body.label} {side} track",
                     (0, width * .39 * sign, .095 - body.xyz[2]),
                     (length, width * .22, .19), "track")
                 for side, sign in (("left", 1), ("right", -1)))


def moving_and_tracks(boxes: list[Box]) -> list[Box]:
    result = list(boxes)
    for box in boxes:
        if box.id in ("carrier", "crawler"):
            pose = Pose(box.xyz, box.yaw_deg)
            result.extend(pose.place(track) for track in tracks_for(box))
    return result


def replay(scenario: str, geometry: Geometry | None = None) -> dict:
    """Run the lifecycle with checked maintenance motions and explicit holds."""
    g = geometry or Geometry()
    title = SCENARIOS[scenario]
    static = service_layout(g)
    center = GALLERY_FRONT + g.aisle_width_m / 2
    dock = Pose((DOCK_X, center, 0))
    carrier_at_dock = CARRIER.at((3.6, center, .45))
    misaligned = scenario == "misaligned-cartridge"
    dock_error = .040 if misaligned else 0
    bay = Pose((RACK[0] + dock_error, center, 0))
    facing = Pose(bay.xyz, 94 if misaligned else 90)
    racking = Pose(RACK[:2] + (0,), 90)
    depot = Pose((1.0, 2.1, 0))
    size = (g.cartridge_depth_m, g.cartridge_width_m, g.cartridge_height_m)
    crawler = Box("crawler", "Crawler footprint", (0, 0, .25), (g.crawler_length_m, g.crawler_width_m, .44), "crawler")
    head = HEAD.at((-.32 * g.cartridge_depth_m, 0, RACK[2] - (g.cartridge_height_m + HEAD.size[2]) / 2))
    mast = Box("mast", "Crawler tool mount", (0, 0, .52), (.22, .30, .23), "crawler")
    drive = (crawler, mast, head)
    original = Box("original", "Original cartridge", (0, 0, RACK[2]), size, "module")
    spare = Box("spare", "Replacement cartridge", original.xyz, size, "module")
    spare_pad = (4.2, center - .87, .78)
    moving = {box.id: box for box in (
        CARRIER, INSTALLER, *[depot.place(part) for part in drive],
        original.at((2.1, center, .84)), spare.at(spare_pad),
    )}
    initial_parts = moving_and_tracks(list(moving.values()))
    crate = TURN_CRATE if scenario == "turn-clips" else AISLE_CRATE
    travel_obstacles = [box for box in static if box.id in TRAVEL_OBSTACLES]
    # Floors and workpiece contact at the fork are modeled as support.
    active_crate = False
    utility = "Offline"
    installed = "Empty"
    handoff_confirmed = False
    stage = "Construction"
    coordination = Coordination()
    frames: list[dict] = []

    def emit(event, label, detail, actor="Maintenance crawler", *, held=False, check=None, motion=None,
             decision=None, requester=None, observation=None):
        parts = moving_and_tracks(list(moving.values()))
        width = g.aisle_width_m
        if active_crate and crate == AISLE_CRATE:
            width -= crate.size[1]
        frames.append({
            "step": len(frames), "event": event, "stage": stage,
            "label": label, "detail": detail, "actor": actor, "held": held, "utility": utility,
            "installed": installed, "clearance_m": round(width, 4), "obstruction": active_crate,
            "handoff_confirmed": handoff_confirmed, "positions_m": {box.id: box.xyz for box in parts},
            "yaw_deg": {box.id: box.yaw_deg for box in parts if box.yaw_deg},
            "check": check, "motion": motion,
            "coordination": coordination.snapshot(decision=decision, requester=requester, observation=observation),
        })
        coordination.advance()

    def transfer(actor, serial, source, recipient, at):
        offer = coordination.offer(actor, serial, source, recipient, at)
        if not coordination.accept(actor, offer):
            raise RuntimeError("Expected a matching modeled receipt")

    def move(event, label, detail, path, *, obstacles=(), rack_after=None):
        nonlocal installed
        if not coordination.renew("crawler"):
            emit("dispatch-held", "Hold the planned motion",
                 "The crawler has no live reservation for this move.", held=True, decision="dispatch-denied")
            return False
        checked_parts = tuple(moving_and_tracks(list(path.parts)))
        result = Motion(path.start, path.end, checked_parts).check([*travel_obstacles, *obstacles], g.clearance_m)
        check = result.as_record()
        motion = {"path_m": [path.start.xyz, path.end.xyz], "poses": []}
        if result.status != "clear":
            reason = ("The planned motion violates the margin at" if result.status == "held"
                      else "The model cannot certify the required margin at")
            emit("route-held" if event == "accessed" else "motion-held", "Hold the planned motion",
                 f"{reason} {result.blocker.label.lower()}. The equipment stays at its last pose.",
                 held=True, check=check, motion=motion)
            return False
        for i in range(9):
            boxes = moving_and_tracks(path.poses(i / 8))
            motion["poses"].append({box.id: [*box.xyz, box.yaw_deg] for box in boxes})
        moving.update((box.id, box) for box in path.poses(1))
        if rack_after == "Empty":
            transfer("crawler", ORIGINAL_SERIAL, "rack", "crawler", "rack")
        elif rack_after == "Replacement cartridge":
            transfer("crawler", SPARE_SERIAL, "crawler", "rack", "rack")
        if rack_after is not None:
            installed = rack_after
        emit(event, label, detail, check=check, motion=motion)
        return True

    def resolve_lease_loss():
        coordination.advance(coordination.lease.expires_tick - coordination.tick)
        emit("lease-expired", "Freeze crawler dispatch",
             "The reservation expires after withdrawal. The crawler holds its last pose with HVAC-001 onboard.",
             "Workcell coordinator", held=True, decision="lease-expired")
        if coordination.claim("carrier"):
            raise RuntimeError("Carrier entered a quarantined workcell")
        emit("carrier-waits", "Keep the carrier outside",
             "The carrier requests the shared zone. The expired reservation leaves occupancy unresolved.",
             "Workcell coordinator", held=True, decision="entry-denied", requester="carrier")
        crawler = moving["crawler"]
        expected = Observation(coordination.tick, "crawler", crawler.xyz, crawler.yaw_deg,
                               coordination.serials_with("crawler"))
        observed = replace(expected, serials=()) if scenario == "lease-unresolved" else expected
        matched = coordination.reconcile(observed, expected)
        report = {**asdict(observed), "matched": matched}
        if not matched:
            emit("observation-conflict", "Keep the shared zone quarantined",
                 "The new report shows an empty crawler, but HVAC-001 was last confirmed onboard. Dispatch stays held.",
                 "Workcell coordinator", held=True, decision="observation-rejected", observation=report)
            return False
        emit("occupancy-confirmed", "Reconcile the stopped crawler",
             "A fresh report matches the held pose, heading, and HVAC-001 custody. Dispatch remains inhibited.",
             "Workcell coordinator", held=True, decision="observation-accepted", observation=report)
        if not coordination.reset("crawler"):
            raise RuntimeError("Expected a reconciled crawler before reset")
        emit("crawler-reset", "Reset to disabled",
             "The reset leaves the crawler stationary with its cartridge. A separate rearm is required.",
             "Maintenance crawler", held=True, decision="reset")
        if not coordination.rearm("crawler"):
            raise RuntimeError("Expected a reset crawler before rearm")
        emit("crawler-rearmed", "Rearm with a fresh reservation",
             "A new reservation belongs to the stopped crawler. The next move must pass a fresh sweep check.",
             "Workcell coordinator", decision="rearm")
        return True

    def maintenance():
        nonlocal utility
        if not move("accessed", "Traverse the aisle", "The crawler checks the straight approach to the bay.",
                    Motion(dock, bay, drive)):
            return
        if not move("turned", "Face the service rack", "The crawler sweeps its footprint through the docking turn.",
                    Motion(bay, facing, drive)):
            return
        lateral = abs(facing.xyz[0] - RACK[0])
        yaw = abs(facing.yaw_deg - 90)
        stroke = hypot(racking.xyz[1] - facing.xyz[1], lateral)
        target_line = [(RACK[0], facing.xyz[1], RACK[2]), RACK]
        approach_line = [facing.map_point((0, 0, RACK[2])), facing.map_point((stroke, 0, RACK[2]))]
        aligned = (lateral <= g.keyed_lateral_tolerance_m and yaw <= g.keyed_yaw_tolerance_deg
                   and stroke <= g.tool_stroke_m and racking.xyz[1] > facing.xyz[1])
        check = {
            "kind": "alignment", "status": "clear" if aligned else "held",
            "lateral_m": round(lateral, 7), "lateral_limit_m": g.keyed_lateral_tolerance_m,
            "yaw_deg": yaw, "yaw_limit_deg": g.keyed_yaw_tolerance_deg,
            "stroke_m": round(stroke, 7), "stroke_limit_m": g.tool_stroke_m,
            "target_line_m": target_line, "approach_line_m": approach_line,
        }
        if not aligned:
            emit("alignment-held", "Hold at the keyed opening",
                 "The commanded docking pose or tool stroke is outside the keyed limits. The original stays seated.",
                 held=True, check=check)
            return
        emit("aligned", "Check the keyed docking pose",
             "The simulated lateral offset, heading and tool stroke are within limits.", check=check)
        # The keyed approach aligns the tool to the rack centreline. Only the
        # nominal centreline is executed by the predefined scenarios.
        if not move("grasped", "Extend the fork", "The fork head reaches underneath the original cartridge.",
                    Motion(facing, racking, (head,))):
            return
        if not move("removed", "Withdraw the original", "The fork and cartridge clear the rack opening together.",
                    Motion(racking, facing, (head, original)), rack_after="Empty"):
            return
        if scenario in LEASE_LOSS_SCENARIOS and not resolve_lease_loss():
            return
        if not move("turned-loaded", "Turn with the old cartridge", "The clearance check includes the carried cartridge.",
                    Motion(facing, bay, (*drive, original))):
            return
        if not move("returned-to-dock", "Return through the aisle", "The crawler carries the old cartridge to the handoff pad.",
                    Motion(bay, dock, (*drive, original))):
            return
        transfer("crawler", ORIGINAL_SERIAL, "crawler", "returns-pad", "handoff-pad")
        transfer("crawler", SPARE_SERIAL, "spare-pad", "crawler", "handoff-pad")
        moving.update(original=original.at(RETURN_PAD), spare=dock.place(spare))
        emit("returned", "Exchange cartridges at the handoff pad",
             "The old cartridge goes to returns and the staged replacement is loaded in a modeled exchange.")
        if not move("spare-approach", "Bring the replacement to the bay", "The replacement rides back to the rack on the crawler.",
                    Motion(dock, bay, (*drive, spare))):
            return
        if not move("spare-turned", "Face the rack with the replacement", "The loaded turn is checked before the fork extends.",
                    Motion(bay, facing, (*drive, spare))):
            return
        if not move("replaced", "Seat the replacement", "The carried cartridge and fork fit through the rack opening.",
                    Motion(facing, racking, (head, spare)), rack_after="Replacement cartridge"):
            return
        verified = scenario != "failed-verification"
        receipt = {"kind": "verification", "status": "clear" if verified else "held",
                   "seat_confirmed": True, "connection_confirmed": verified}
        if not verified:
            emit("verification-held", "Hold after the connection check",
                 "The seeded connection confirmation is missing. The seated replacement stays isolated.",
                 "Service controller", held=True, check=receipt)
            return
        emit("verified", "Verify before reconnecting",
             "The modeled seat and connection confirmations are present.", "Service controller", check=receipt)
        if not move("tool-stowed", "Retract the fork", "The fork clears the seated replacement and returns to its drive position.",
                    Motion(racking, facing, (head,))):
            return
        if not move("exit-turn", "Turn away from the rack", "The crawler clears the rack with the fork stowed.",
                    Motion(facing, bay, drive)):
            return
        if not move("parked", "Clear the service bay", "The crawler returns to the handoff pad before restoration.",
                    Motion(bay, dock, drive)):
            return
        if scenario == "lease-recovery":
            dock_south = Pose(dock.xyz, -90)
            apron = Pose((DOCK_X, depot.xyz[1], 0))
            apron_south = Pose(apron.xyz, -90)
            parked_objects = (moving["carrier"], moving["original"])
            if not move("crawler-faces-apron", "Turn toward the apron",
                        "The tracked crawler checks the turn before driving south.",
                        Motion(dock, dock_south, drive), obstacles=parked_objects):
                return
            if not move("crawler-on-apron", "Cross onto the apron",
                        "The crawler clears the pad on the south side of the waiting carrier.",
                        Motion(dock_south, apron_south, drive), obstacles=parked_objects):
                return
            if not move("crawler-aligns-exit", "Align with the parking route",
                        "The crawler checks the turn before reversing toward its outside parking position.",
                        Motion(apron_south, apron, drive), obstacles=parked_objects):
                return
            if not move("crawler-exited", "Leave the shared zone",
                        "The crawler checks the route to its outside parking position.",
                        Motion(apron, depot, drive), obstacles=parked_objects):
                return
            if not coordination.release("crawler", observed_outside=moving["crawler"].xyz == depot.place(crawler).xyz):
                raise RuntimeError("Crawler must reach outside parking before zone release")
            emit("zone-cleared", "Confirm the shared zone is clear",
                 "The crawler is outside at its parking position. The coordinator releases the zone.",
                 "Workcell coordinator", decision="zone-released")
            if not coordination.claim("carrier"):
                raise RuntimeError("Expected a clear zone for the waiting carrier")
            moving["carrier"] = carrier_at_dock
            emit("carrier-readmitted", "Admit the waiting carrier",
                 "The carrier receives a new reservation and enters the pad after the crawler clears the zone.",
                 "OCE-CTL-01 carrier proxy", decision="entry-accepted", requester="carrier")
        utility = "Running"
        emit("restored", "Restore building service", "The controller has a verified replacement and the crawler is clear.",
             "Service controller", check=receipt)

    def construction():
        nonlocal handoff_confirmed, installed, utility
        actor = "OCE-CTL-01 carrier proxy"
        emit("staged", "Stage the building kit",
             "The original cartridge is loaded at the depot. A spare is staged at the handoff pad.", actor)
        if not coordination.claim("carrier"):
            raise RuntimeError("Expected an empty workcell for delivery")
        moving.update(carrier=carrier_at_dock, original=original.at((DOCK_X, center, .84)))
        emit("delivered", "Deliver to the handoff pad",
             "The carrier reaches the shared pad with HVAC-001 still in its custody.", actor)
        if scenario == "handoff-retry":
            if coordination.claim("installer"):
                raise RuntimeError("Installer entered an occupied workcell")
            emit("installer-waits", "Keep the installer parked",
                 "The installer requests access while the carrier occupies the shared zone.",
                 "Workcell coordinator", held=True, decision="entry-denied", requester="installer")
        offer = coordination.offer("carrier", ORIGINAL_SERIAL, "carrier", "handoff-pad", "handoff-pad")
        if scenario in ("unconfirmed-handoff", "handoff-retry"):
            coordination.accept("carrier", None)
            emit("handoff-held", "Hold at the handoff pad",
                 "The fixture has no receipt for HVAC-001. The carrier retains custody and the rack stays empty.",
                 actor, held=True, decision="receipt-missing")
        if scenario == "unconfirmed-handoff":
            return False
        if scenario == "handoff-retry":
            if not coordination.renew("carrier"):
                raise RuntimeError("Expected a live carrier reservation before retry")
            stale = offer
            offer = coordination.offer("carrier", ORIGINAL_SERIAL, "carrier", "handoff-pad", "handoff-pad")
            if coordination.accept("carrier", stale):
                raise RuntimeError("Superseded receipt changed cartridge custody")
            emit("receipt-stale", "Reject the late receipt",
                 "A receipt for the previous attempt arrives. Custody remains with the carrier.",
                 "Workcell coordinator", held=True, decision="receipt-rejected")
        handoff_confirmed = coordination.accept("carrier", offer)
        if not handoff_confirmed:
            raise RuntimeError("Expected a matching carrier handoff receipt")
        if scenario == "handoff-retry":
            emit("handoff-received", "Confirm the current receipt",
                 "The current attempt matches the cartridge and fixture. HVAC-001 transfers to the fixture.",
                 actor, decision="receipt-accepted")
        moving["carrier"] = CARRIER
        if not coordination.release("carrier", observed_outside=moving["carrier"] == CARRIER):
            raise RuntimeError("Expected the carrier to clear the zone")
        if scenario == "handoff-retry":
            emit("carrier-cleared", "Confirm carrier exit",
                 "The carrier is clear of the pad. The fixture retains the cartridge for pickup.",
                 "Workcell coordinator", decision="zone-released")
        seat_fit = Motion(racking, racking, (original,)).check(travel_obstacles, 0)
        if seat_fit.status != "clear":
            emit("installation-held", "Hold at the handoff pad",
                 "The cartridge intersects the rack geometry at the planned seated position. The rack stays empty.",
                 "Overhead installer proxy", held=True, check=seat_fit.as_record())
            return False
        if not coordination.claim("installer"):
            raise RuntimeError("Expected an empty workcell for installation")
        transfer("installer", ORIGINAL_SERIAL, "handoff-pad", "installer", "handoff-pad")
        if scenario == "handoff-retry":
            emit("installer-admitted", "Admit the installer and collect the cartridge",
                 "The installer has the zone and has accepted HVAC-001 from the fixture.",
                 "Overhead installer proxy", decision="entry-accepted", requester="installer")
        moving.update(installer=INSTALLER.at(INSTALLER_BAY), original=original.at(RACK, 90))
        transfer("installer", ORIGINAL_SERIAL, "installer", "rack", "rack")
        installed = "Original cartridge"
        emit("installed", "Fit the cartridge in the rack",
             "The seated envelope fits the rack. The overhead installer places HVAC-001.",
             "Overhead installer proxy", check=seat_fit.as_record())
        moving["installer"] = INSTALLER
        if not coordination.release("installer", observed_outside=moving["installer"] == INSTALLER):
            raise RuntimeError("Expected the installer to clear its handling envelope")
        utility = "Running"
        emit("commissioned", "Commission the service",
             "A modeled connection check allows service to start.", "Commissioning controller")
        return True

    if construction():
        stage = "Maintenance"
        utility = "Faulted"
        emit("faulted", "Detect a cartridge fault",
             "A synthetic condition signal schedules a service job for the resident crawler.", "Service monitor")
        utility = "Isolated"
        if not coordination.claim("crawler"):
            raise RuntimeError("Expected an empty workcell for maintenance")
        moving.update((part.id, dock.place(part)) for part in drive)
        active_crate = scenario in ("blocked-aisle", "turn-clips")
        if active_crate:
            travel_obstacles.append(crate)
        emit("isolated", "Isolate the service",
             "The controller models isolation and the crawler prepares to check the path from the handoff pad.",
             "Service controller and crawler")
        maintenance()

    return {
        "schema": "material-to-mansion/service-bay/1",
        "scenario": scenario, "title": title, "evidence": "simulated",
        "axes": "right-handed, Z up", "units": "m", "parameters": asdict(g),
        "required_clearance_m": round(g.crawler_width_m + 2 * g.clearance_m, 4),
        "scene": {
            "palette": PALETTE.copy(), "static": [asdict(box) for box in static],
            "moving": [asdict(box) for box in initial_parts], "obstruction": asdict(crate),
            "route": [dock.xyz, bay.xyz], "rack_center": RACK,
            "coordination_zone": {
                "label": "Shared zone", "holders": HOLDING_POINTS.copy(),
                "outline_m": [(2.65, GALLERY_FRONT, .075), (11.8, GALLERY_FRONT, .075),
                              (11.8, max(4.6, center + .8), .075), (2.65, max(4.6, center + .8), .075)],
            },
        },
        "frames": frames,
    }


def snapshot_boxes(trace: dict, step: int) -> list[Box]:
    frame = trace["frames"][step]
    scene = trace["scene"]
    boxes = [Box(**item) for item in scene["static"]]
    yaws = frame.get("yaw_deg", {})
    visible = frame.get("visible_ids", frame["positions_m"])
    boxes.extend(Box(**item).at(frame["positions_m"][item["id"]], yaws.get(item["id"], 0))
                 for item in scene["moving"] if item["id"] in visible)
    if frame.get("obstruction"):
        boxes.append(Box(**scene["obstruction"]))
    return boxes


def scad_assembly(trace: dict, step: int, *, study: str, view: str, section: bool = False) -> list[str]:
    """Build the shared OpenSCAD assembly and view selector in millimetres."""
    lines = [
        "// SPDX-License-Identifier: CERN-OHL-S-2.0",
        f"// Simulated {study} | {trace['scenario']} | step {step} | units: mm",
        f'view = "{view if section else "Assembly"}"; // [Assembly, {view}]',
        "",
        "module envelope(position, dimensions, tint, yaw=0) {",
        "    color(tint) translate(position) rotate([0,0,yaw]) cube(dimensions, center=true);",
        "}",
        "module assembly() {",
        "",
    ]
    palette = trace["scene"]["palette"]
    for box in snapshot_boxes(trace, step):
        position = ", ".join(f"{value * 1000:.9g}" for value in box.xyz)
        dimensions = ", ".join(f"{value * 1000:.9g}" for value in box.size)
        rotation = f", {box.yaw_deg:.9g}" if box.yaw_deg else ""
        lines.append(f'    envelope([{position}], [{dimensions}], "{palette[box.material]}"{rotation}); // {box.id}')
    return [*lines, "}", ""]


def scad_snapshot(trace: dict, step: int, *, section: bool = False) -> str:
    """Export editable assembly envelopes and a dimensioned front section in mm."""
    lines = scad_assembly(trace, step, study="service bay", view="Rack section", section=section)
    parameters = trace["parameters"]
    section_dims = ("opening_width_m", "opening_height_m", "cartridge_width_m", "cartridge_height_m")
    lines.extend(f"{name[:-2]} = {parameters[name] * 1000:.9g};" for name in section_dims)
    lines.extend([
        "",
        "module dimension(span, caption) {",
        "    color(\"#20303a\") {",
        "        square([span, 2], center=true);",
        "        for (a = [-1,1])",
        "            translate([a*span/2,0]) {",
        "                square([2, 26], center=true);",
        "                polygon([[0,0],[-a*12,5],[-a*12,-5]]);",
        "            }",
        "        translate([0,13]) text(caption, size=19, halign=\"center\");",
        "    }",
        "}",
        "",
        "module rack_section() {",
        "    // Front section at the opening, with the nominal seated module shown.",
        "    color(\"#728594\") difference() {",
        "        square([opening_width+160, opening_height+80], center=true);",
        "        square([opening_width, opening_height], center=true);",
        "    }",
        "    color(\"#9cc982\") square([cartridge_width, cartridge_height], center=true);",
        "    translate([0,opening_height/2+90])",
        "        dimension(opening_width, str(\"Opening width  \",opening_width,\" mm\"));",
        "    translate([-opening_width/2-100,0]) rotate(90)",
        "        dimension(opening_height, str(\"Opening height  \",opening_height,\" mm\"));",
        "    translate([0,-opening_height/2-112])",
        "        dimension(cartridge_width, str(\"Cartridge width  \",cartridge_width,\" mm\"));",
        "    rotate(90) dimension(cartridge_height, str(cartridge_height,\" mm\"));",
        "}",
        "",
        'if (view == "Rack section") rack_section(); else assembly();',
    ])
    return "\n".join(lines) + "\n"


def glb_snapshot(trace: dict, step: int) -> bytes:
    """Encode a scene snapshot as GLB with one instanced unit box per material."""
    # glTF is Y up. Model (x, y, z) becomes (x, z, -y), preserving handedness.
    corners = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
               (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
    triangles = (0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4,
                 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7)
    vertex_bytes = b"".join(pack("<3f", *xyz) for xyz in corners)
    binary = vertex_bytes + pack("<36H", *triangles)
    palette = trace["scene"]["palette"]
    canonical_order = (*PALETTE, "wall", "lining", "floor", "drain", "fixture", "fixture-detail")
    material_ids = [name for name in canonical_order if name in palette] + sorted(
        name for name in palette if name not in canonical_order
    )
    document = {
        "asset": {"version": "2.0", "generator": "material-to-mansion"},
        "scene": 0,
        "scenes": [{
            "name": trace["title"], "nodes": [],
            "extras": {"evidence": trace["evidence"], "scenario": trace["scenario"], "step": step},
        }],
        "nodes": [], "meshes": [], "materials": [],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertex_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(vertex_bytes), "byteLength": len(binary) - len(vertex_bytes), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(corners), "type": "VEC3",
             "min": [-.5, -.5, -.5], "max": [.5, .5, .5]},
            {"bufferView": 1, "componentType": 5123, "count": len(triangles), "type": "SCALAR"},
        ],
    }
    for index, name in enumerate(material_ids):
        color = palette[name]
        rgb = [int(color[start:start + 2], 16) / 255 for start in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        document["materials"].append({
            "name": name,
            "pbrMetallicRoughness": {"baseColorFactor": [*linear, 1], "metallicFactor": 0, "roughnessFactor": 0.78},
        })
        document["meshes"].append({"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": index}]})
    for box in snapshot_boxes(trace, step):
        x, y, z = box.xyz
        sx, sy, sz = box.size
        document["scenes"][0]["nodes"].append(len(document["nodes"]))
        node = {
            "name": box.id, "mesh": material_ids.index(box.material),
            "translation": [x, z, -y], "scale": [sx, sz, sy], "extras": {"label": box.label},
        }
        if box.yaw_deg:
            half_angle = radians(box.yaw_deg) / 2
            node["rotation"] = [0, sin(half_angle), 0, cos(half_angle)]
        document["nodes"].append(node)
    encoded = json.dumps(document, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    encoded += b" " * (-len(encoded) % 4)
    return (
        pack("<4sII", b"glTF", 2, 28 + len(encoded) + len(binary))
        + pack("<I4s", len(encoded), b"JSON") + encoded
        + pack("<I4s", len(binary), b"BIN\0") + binary
    )
