# SPDX-License-Identifier: Apache-2.0
"""Replay a synthetic room from a prepared slab through gallery-side service."""

from dataclasses import asdict
from math import dist

from open_construction_equipment.acms_workcell import PALETTE, scad_assembly, snapshot_boxes, tracks_for
from open_construction_equipment.acms_workcell_coordination import Coordination
from open_construction_equipment.acms_workcell_geometry import Box, Motion, Pose

SCENARIOS = {
    "nominal": "Assemble, commission, and service",
    "cassette-seat-retry": "Cassette seat retry",
    "failed-branch-inspection": "Failed branch inspection",
    "blocked-finish-closure": "Finish blocks service access",
    "failed-replacement-verification": "Failed replacement verification",
}
SCHEMA = "material-to-mansion/room-assembly/1"
ORIGINAL = "WATER-001"
SPARE = "WATER-002"
MARGIN = .02
SEAT_LIMIT = .02
AISLE = 1.60
OPENING = (.66, .44)
APPROACH = Pose((4.40, .80, 0))
DOCK = Pose(APPROACH.xyz, 90)
PAD = Pose((1.02, .80, 0))
STROKE = .66
KIT_TASKS = ("rails", "walls", "ceiling", "electric", "drain", "water", "air", "finish")
TASKS = {
    "datum": (), "deliver": ("datum",), "rails": ("deliver",), "walls": ("rails",),
    "ceiling": ("walls",), "electric": ("ceiling",), "drain": ("ceiling",),
    "water": ("ceiling", "drain"), "air": ("ceiling",),
    "test-electric": ("electric",), "test-drain": ("drain",),
    "test-water": ("water",), "test-air": ("air",),
    "access": ("test-electric", "test-drain", "test-water", "test-air"),
    "finish": ("access",), "as-built": ("finish",), "commission": ("as-built",),
    "isolate": ("commission",), "replace": ("isolate",),
    "verify": ("replace",), "restore": ("verify",),
}
MAJOR_EVENTS = {
    "kits-delivered", "seat-held", "seat-resurveyed", "walls-installed", "electric-installed",
    "drain-installed", "water-installed", "air-installed", "branch-held", "access-proved",
    "finish-held", "finish-installed", "as-built-verified", "commissioned", "isolated",
    "cartridge-withdrawn", "cartridge-seated", "replacement-held", "restored",
}
HOLDERS = {
    "carrier": "OCE carrier", "gantry": "Cassette gantry", "connector": "Connector tool",
    "crawler": "Maintenance crawler", "handoff": "Handoff fixture", "spare-pad": "Spare fixture",
    "returns": "Returns fixture", "room": "Installed", "rack": "Water bay",
}
PORT_ROUTES = {
    "electric": ("electric", ("gallery-panel", "receptacle")),
    "drain": ("drain", ("sink-waste", "gallery-drain")),
    "water": ("water", ("gallery-isolator", "sink-feed")),
    "air": ("air", ("gallery-air", "room-grille")),
}
SYSTEM_NAMES = {"electric": "Electrical", "drain": "Drainage", "water": "Water supply", "air": "Ventilation"}


def verify_route(branch, installed, ports, links):
    """Confirm the exact directed gallery-to-room route through an installed branch."""
    medium, (start, end) = PORT_ROUTES[branch]
    edges = [edge for edge in links if edge[0] == medium]
    outgoing = {}
    occupied_inputs = set()
    for channel, source, target in edges:
        if (ports.get(source) != (channel, "out") or ports.get(target) != (channel, "in")
                or source in outgoing or target in occupied_inputs):
            return False
        outgoing[source] = target
        occupied_inputs.add(target)
    return (branch in installed
            and outgoing == {start: f"{branch}-in", f"{branch}-out": end})


def part(part_id, label, xyz, size, material):
    return Box(part_id, label, xyz, size, material)


FLOOR = part("site", "Prepared datum slab", (3.0, 2.20, -.10), (7.0, 4.9, .20), "ground")
ROOM_BASE = part("room-footprint", "Room foundation", (3.90, 3.02, .016), (3.8, 2.76, .032), "structure")
FIXED = (
    FLOOR,
    ROOM_BASE,
    part("gallery-kerb", "Permanent gallery boundary", (3.60, -.05, .11), (5.0, .10, .22), "structure"),
    part("handoff-fixture", "Site handoff fixture", (.67, .15, .095), (1.0, .25, .19), "access"),
    part("spare-fixture", "Spare fixture", (1.28, 1.52, .33), (.53, .38, .66), "access"),
    part("return-fixture", "Returns fixture", (.40, 1.58, .30), (.56, .40, .60), "access"),
)
CARRIER = part("carrier", "OCE-CTL-01 carrier proxy", (-.22, .20, .38), (1.13, .89, .60), "carrier")
CRAWLER = part("crawler", "Resident crawler", (0, 0, .25), (.94, .72, .44), "crawler")
HEAD = part("fork", "Crawler fork", (.14, 0, .48), (.31, .26, .06), "tool")
CARTRIDGE = part("water-original", "WATER-001 supply cartridge", (.14, 0, .635), (.42, .46, .25), "module")
REPLACEMENT = part("water-spare", "WATER-002 supply cartridge", CARTRIDGE.xyz, CARTRIDGE.size, "module")
RACK_POSE = Pose((4.40, 1.46, 0), 90)
HOME_CARRIER = CARRIER.at((-.78, 1.98, .38))
SPARE_POSE = REPLACEMENT.at((1.28, 1.52, .785), 90)
SEAT = RACK_POSE.place(CARTRIDGE)
ROOM_PALETTE = {
    **PALETTE, "wall": "#708a9b", "lining": "#ccc3ac", "floor": "#d6bea0",
    "drain": "#8293ed", "fixture": "#e6ecec", "fixture-detail": "#517785",
}
# The model represents accessible ends of the branches at the wall and in the gallery.
# The horizontal drain envelope includes the assumed fall without resolving flow.
BASE_GROUPS = {
    "rails": (
        part("rail-back", "Rear locating rail", (3.90, 4.31, .065), (3.55, .10, .065), "structure"),
        part("rail-left", "Left locating rail", (2.07, 3.02, .065), (.10, 2.40, .065), "structure"),
        part("rail-right", "Right locating rail", (5.73, 3.02, .065), (.10, 2.40, .065), "structure"),
    ),
    "walls": (
        part("wall-back", "Rear wall cassette", (3.90, 4.31, 1.35), (3.52, .15, 2.50), "wall"),
        part("wall-left", "Left wall cassette", (2.07, 3.04, 1.35), (.15, 2.32, 2.50), "wall"),
        part("wall-right", "Right wall cassette and room door opening", (5.73, 3.52, 1.35), (.15, 1.48, 2.50), "wall"),
        part("divider-left", "Left room-to-gallery divider", (2.34, 1.91, .26), (.36, .11, .50), "wall"),
        part("divider-right", "Right room-to-gallery divider", (4.27, 1.91, .26), (2.75, .11, .50), "wall"),
        part("rack-left", "Left cartridge jamb", (4.03, 1.60, .635), (.08, .32, OPENING[1]), "structure"),
        part("rack-right", "Right cartridge jamb", (4.77, 1.60, .635), (.08, .32, OPENING[1]), "structure"),
        part("rack-sill", "Cartridge sill", (4.40, 1.60, .392), (.66, .32, .046), "structure"),
        part("rack-header", "Cartridge header", (4.40, 1.60, .878), (.66, .32, .046), "structure"),
    ),
    "ceiling": (
        part("ceiling", "Overhead cassette", (3.90, 3.45, 2.66), (3.78, 1.86, .12), "wall"),
    ),
    "electric": (
        part("power-tray", "Gallery electrical tray", (3.15, 1.73, 2.26), (2.05, .10, .10), "electric"),
        part("receptacle-branch", "Receptacle branch", (3.18, 2.01, 2.26), (.10, .42, .10), "electric"),
        part("power-drop", "Receptacle conduit drop", (3.18, 2.19, 1.64), (.075, .075, 1.24), "electric"),
        part("receptacle", "Room receptacle interface", (3.18, 2.21, .99), (.18, .08, .16), "electric"),
    ),
    "drain": (
        part("drain-trench", "Accessible drain trench envelope", (3.30, 2.24, .19), (1.42, .14, .12), "drain"),
        part("drain-outlet", "Drain through the gallery penetration", (2.70, 1.86, .19), (.13, .77, .12), "drain"),
        part("sink-waste", "Sink waste connection", (3.83, 2.24, .43), (.14, .14, .29), "drain"),
    ),
    "water": (
        part("water-line", "Isolated gallery supply and capped interface", (4.40, 1.88, 1.09), (.14, .50, .13), "water"),
        part("water-riser", "Supply riser behind the cartridge", (4.40, 1.86, .93), (.13, .075, .25), "water"),
        part("sink-feed", "Sink feed connection", (4.43, 2.18, 1.09), (.32, .13, .13), "water"),
    ),
    "air": (
        part("air-duct", "Gallery ventilation duct", (5.15, 1.37, 1.84), (.57, .21, .22), "air"),
        part("room-grille", "Room ventilation grille", (5.15, 1.92, 1.84), (.30, .83, .22), "air"),
    ),
    "finish": (
        part("wall-lining", "Finished room-side lining", (3.90, 4.10, 1.05), (3.42, .04, 1.94), "lining"),
        part("floor-finish", "Finished room floor", (3.90, 3.32, .055), (3.42, 1.48, .046), "floor"),
        part("washer", "Laundry appliance envelope", (2.71, 2.84, .53), (.65, .67, .89), "fixture"),
        part("washer-controls", "Laundry appliance control strip", (2.71, 2.511, .90),
             (.64, .026, .10), "fixture-detail"),
        part("washer-door", "Laundry appliance access face", (2.71, 2.507, .49),
             (.42, .035, .44), "fixture-detail"),
        part("sink", "Laundry sink envelope", (3.84, 2.35, .89), (.72, .49, .23), "fixture"),
        part("sink-bowl", "Laundry sink bowl outline", (3.84, 2.35, 1.008),
             (.55, .33, .013), "fixture-detail"),
        part("cover-flange", "Service cover flange", (4.99, 1.24, .64), (.10, .13, .26), "lining"),
    ),
}
# These contacts are intentional: support surfaces and the rack is open to the gallery.
CONTACTS = {
    "rails": {"room-footprint"}, "walls": {"rail-back", "rail-left", "rail-right"},
    "ceiling": {"wall-back", "wall-left", "wall-right"},
    "finish": {"room-footprint"},
}


class Room:
    def __init__(self, scenario):
        self.scenario = scenario
        self.groups = BASE_GROUPS.copy()
        if scenario == "blocked-finish-closure":
            flange = self.groups["finish"][-1].at((4.68, 1.14, .64))
            self.groups["finish"] = (*self.groups["finish"][:-1], flange)
        self.frames = []
        self.completed = set()
        self.installed = set()
        self.parts = {}
        self.visible = set()
        self.scene_boxes = {box.id: box for group in self.groups.values() for box in group}
        self.scene_boxes.update((box.id, box) for box in (
            CARRIER, *tracks_for(CARRIER), CRAWLER, HEAD, *tracks_for(CRAWLER), CARTRIDGE, REPLACEMENT,
            part("lift-head", "Gantry and connector handling head", (0, 0, 0), (.20, .20, .19), "gantry"),
        ))
        self.parts.update(self.scene_boxes)
        self.parts[REPLACEMENT.id] = SPARE_POSE
        self.visible.add(REPLACEMENT.id)
        self.coordination = Coordination({
            **{task.upper(): "carrier" for task in KIT_TASKS}, ORIGINAL: "carrier", SPARE: "spare-pad",
        })
        self.systems = dict.fromkeys(SYSTEM_NAMES, "Offline")
        self.placed = {}
        self.links = []
        self.ports = {}
        self.cartridge = None
        self.stage = "Construction"
        self.actor = "Survey proxy"

    def record(self, event, label, detail, *, task=None, held=False, check=None, motion=None):
        self.frames.append({
            "step": len(self.frames), "event": event, "label": label, "detail": detail, "actor": self.actor,
            "stage": self.stage, "held": held, "check": check, "motion": motion,
            "task": task, "requires": TASKS[task] if task else (),
            "completed": sorted(self.completed), "installed": sorted(self.installed),
            "systems": self.systems.copy(), "cartridge": self.cartridge,
            "links": self.links.copy(), "visible_ids": sorted(self.visible),
            "positions_m": {key: self.parts[key].xyz for key in sorted(self.visible)},
            "yaw_deg": {key: self.parts[key].yaw_deg for key in sorted(self.visible) if self.parts[key].yaw_deg},
            "coordination": self.coordination.snapshot(
                decision=event if event in MAJOR_EVENTS else None, requester=None, observation=None
            ),
        })
        self.coordination.advance()

    def complete(self, task):
        self.require(task)
        self.completed.add(task)

    def require(self, task):
        if not set(TASKS[task]) <= self.completed:
            raise RuntimeError(f"Prerequisites missing for {task}")

    def receipt(self, serial, source, target, location):
        actor = self.coordination.occupant
        offer = self.coordination.offer(actor, serial, source, target, location)
        if not self.coordination.accept(actor, offer):
            raise RuntimeError(f"Expected modeled receipt for {serial}")

    def claim(self, actor):
        if not self.coordination.claim(actor):
            raise RuntimeError(f"Expected available handling zone for {actor}")
        self.actor = HOLDERS[actor]

    def renew(self):
        if not self.coordination.renew(self.coordination.occupant):
            raise RuntimeError("Expected active handling authority")

    def release(self, outside):
        if not self.coordination.release(self.coordination.occupant, observed_outside=outside):
            raise RuntimeError("Expected outside confirmation and live handling authority")

    def position_carrier(self, body):
        pose = Pose(body.xyz, body.yaw_deg)
        self.parts[body.id] = body
        tracks = tracks_for(body)
        self.parts.update((track.id, pose.place(track)) for track in tracks)
        self.visible.update((body.id, *(track.id for track in tracks)))

    def deliver(self):
        self.require("deliver")
        self.claim("carrier")
        self.position_carrier(CARRIER)
        self.parts[CARTRIDGE.id] = CARTRIDGE.at((-.14, .20, .805))
        self.visible.add(CARTRIDGE.id)
        self.record("carrier-docked", "Carrier docks with serialized kits",
                    "The carrier proxy takes the shared zone. The room remains on the datum slab.", task="deliver")
        self.renew()
        for serial in (*[name.upper() for name in KIT_TASKS], ORIGINAL):
            self.receipt(serial, "carrier", "handoff", "handoff")
        self.parts[CARTRIDGE.id] = CARTRIDGE.at((.67, .15, .315))
        self.position_carrier(HOME_CARRIER)
        self.release(HOME_CARRIER.xyz[0] + HOME_CARRIER.size[0] / 2 < 0)
        self.complete("deliver")
        self.record("kits-delivered", "Stage the room kits",
                    "Matching receipts assign the kits to the fixture. The carrier clears the zone.", task="deliver")

    def obstacles(self, extra=()):
        parked = [self.parts[CARRIER.id]]
        for serial, asset in ((ORIGINAL, CARTRIDGE), (SPARE, REPLACEMENT)):
            if self.coordination.custody[serial] in ("handoff", "spare-pad", "returns"):
                parked.append(self.parts[asset.id])
        return (*FIXED[2:], *self.placed.values(), *parked, *extra)

    def move(self, motion, obstacles, *, commit=True):
        self.renew()
        result = motion.check(obstacles, MARGIN)
        poses = []
        if result.status == "clear" and commit:
            for index in range(9):
                poses.append({box.id: [*box.xyz, box.yaw_deg] for box in motion.poses(index / 8)})
            self.parts.update((box.id, box) for box in motion.poses(1))
        return result.as_record(), {"path_m": [motion.start.xyz, motion.end.xyz], "poses": poses}

    def install(self, task):
        self.require(task)
        self.renew()
        actor = self.coordination.occupant
        self.receipt(task.upper(), "handoff", actor, "handoff")
        group = self.groups[task]
        reference = group[0].xyz
        local = tuple(box.at(tuple(a - b for a, b in zip(box.xyz, reference))) for box in group)
        control = self.scene_boxes["lift-head"].at((0, 0, group[0].size[2] / 2 + .12))
        local += (control,)
        above = Pose((reference[0], reference[1], reference[2] + .29))
        target = Pose(reference)
        motion = Motion(above, target, local)
        self.visible.update(box.id for box in local)
        self.parts.update((box.id, box) for box in motion.poses(0))
        self.record(f"{task}-at-seat", f"Bring {task} kit above its seats",
                    "The handling head presents the kit for a checked final placement.", task=task)
        if task == "walls" and self.scenario == "cassette-seat-retry":
            observed = (reference[0] + .04, *reference[1:])
            check = self.seat_check(reference, observed)
            self.renew()
            self.record("seat-held", "Hold the misaligned cassette",
                        "The surveyed locating reference is outside the seating tolerance. The gantry keeps the kit above the seats.",
                        task=task, held=True, check=check)
            self.renew()
            self.record("seat-resurveyed", "Re-observe the cassette datum",
                        "A fresh observation resolves the offset. The gantry can check the remaining placement.",
                        task=task, check=self.seat_check(reference, reference))
        ignored = CONTACTS.get(task, set())
        check, preview = self.move(motion, [box for box in self.obstacles() if box.id not in ignored])
        if check["status"] != "clear":
            self.record("placement-held", "Hold kit placement", "The installed geometry obstructs the final placement.",
                        task=task, held=True, check=check, motion=preview)
            return False
        if task in ("rails", "walls", "ceiling"):
            check["seat"] = self.seat_check(reference, self.parts[group[0].id].xyz)
        self.placed.update((box.id, box) for box in group)
        self.receipt(task.upper(), actor, "room", task)
        self.complete(task)
        self.installed.add(task)
        if task in PORT_ROUTES:
            self.connect(task)
        self.record(f"{task}-installed", f"Seat the {task} kit",
                    "The checked placement and installation receipt are recorded.", task=task, check=check, motion=preview)
        self.visible.remove("lift-head")
        return True

    @staticmethod
    def seat_check(target, observed):
        offset = dist(target, observed)
        return {"kind": "observation", "label": "Cassette seat", "status": "clear" if offset <= SEAT_LIMIT else "held",
                "detail": f"{offset * 1000:.0f} mm offset / {SEAT_LIMIT * 1000:.0f} mm limit",
                "target_m": target, "observed_m": observed}

    def connect(self, task):
        medium, (start, end) = PORT_ROUTES[task]
        incoming, outgoing = f"{task}-in", f"{task}-out"
        for port in (start, outgoing):
            self.ports[port] = (medium, "out")
        for port in (incoming, end):
            self.ports[port] = (medium, "in")
        self.links.extend(((medium, start, incoming), (medium, outgoing, end)))
        self.systems[task] = "Installed"

    def verify_branch(self, branch):
        task = f"test-{branch}"
        self.require(task)
        self.renew()
        connected = verify_route(branch, self.installed, self.ports, self.links)
        observed = True
        if branch == "water":
            observed = (self.scenario != "failed-branch-inspection"
                        and self.cartridge == ORIGINAL and self.coordination.custody[ORIGINAL] == "rack"
                        and dist(self.parts[CARTRIDGE.id].xyz, SEAT.xyz) < 1e-8)
        descriptions = {"electric": "Continuity", "drain": "Drainage path", "water": "Supply integrity", "air": "Duct connectivity"}
        ok = connected and observed
        check = {"kind": "observation", "label": descriptions[branch], "status": "clear" if ok else "held",
                 "detail": f"Directed path {'confirmed' if connected else 'missing'} | observation {'confirmed' if observed else 'missing'}"}
        if ok:
            self.complete(task)
            self.systems[branch] = "Verified"
        self.record(f"{branch}-verified" if ok else "branch-held",
                    f"Verify {SYSTEM_NAMES[branch].lower()}" if ok else f"Hold {SYSTEM_NAMES[branch].lower()}",
                    "The connector records the expected endpoints and the simulated inspection outcome.",
                    task=task, held=not ok, check=check)
        return ok

    def drive(self, start, end, cargo=None):
        parts = (CRAWLER, *tracks_for(CRAWLER), HEAD)
        return Motion(start, end, (*parts, cargo) if cargo else parts)

    def fork(self, withdrawing, cargo):
        extended = Pose(DOCK.map_point((STROKE, 0, 0)), DOCK.yaw_deg)
        start, end = (extended, DOCK) if withdrawing else (DOCK, extended)
        return Motion(start, end, (HEAD, cargo) if cargo else (HEAD,))

    def access(self, task, extra=()):
        self.require(task)
        checks = []
        for motion in (self.drive(PAD, APPROACH), self.drive(APPROACH, DOCK),
                       self.fork(False, None), self.fork(True, CARTRIDGE),
                       self.drive(DOCK, APPROACH, CARTRIDGE), self.drive(APPROACH, PAD, CARTRIDGE)):
            check, preview = self.move(motion, self.obstacles(extra), commit=False)
            checks.append((check, preview))
        limiting = min(checks, key=lambda pair: ({"held": 0, "uncertified": 1, "clear": 2}[pair[0]["status"]],
                                                 pair[0]["lower_m"]))
        check, preview = limiting
        ok = check["status"] == "clear"
        if ok:
            self.complete(task)
        self.record(("access-proved" if task == "access" else "as-built-verified") if ok else "finish-held",
                    "Check the completed gallery route" if ok else "Hold finish closure",
                    ("The unloaded approach, opening, withdrawal and loaded return clear the room geometry." if ok
                     else "The proposed finish intersects the maneuver. It remains off the room and commissioning stays blocked."),
                    task=task, held=not ok, check=check, motion=preview)
        return ok

    def construction(self):
        self.complete("datum")
        self.record("datum-verified", "Observe the prepared slab",
                    "The survey proxy establishes the synthetic room datum.", task="datum")
        self.deliver()
        self.claim("gantry")
        if not all(self.install(task) for task in ("rails", "walls", "ceiling")):
            return False
        self.renew()
        self.release("lift-head" not in self.visible)
        self.claim("connector")
        if not all(self.install(task) for task in PORT_ROUTES):
            return False
        self.renew()
        self.receipt(ORIGINAL, "handoff", "connector", "handoff")
        insertion = self.fork(False, CARTRIDGE)
        self.parts[CARTRIDGE.id] = DOCK.place(CARTRIDGE)
        self.parts[HEAD.id] = DOCK.place(HEAD)
        self.visible.add(HEAD.id)
        self.record("original-at-bay", "Present the original cartridge",
                    "The connector presents the serialized cartridge at the bay approach.")
        check, motion = self.move(insertion, self.obstacles())
        if check["status"] != "clear":
            self.record("placement-held", "Hold water cartridge placement", "The original cannot reach its bay.",
                        held=True, check=check, motion=motion)
            return False
        self.receipt(ORIGINAL, "connector", "rack", "rack")
        self.cartridge = ORIGINAL
        self.record("original-seated", "Seat the original water cartridge",
                    "The connector seats the serialized cartridge in the gallery-facing bay.", check=check, motion=motion)
        self.visible.remove(HEAD.id)
        if not all(self.verify_branch(branch) for branch in PORT_ROUTES):
            return False
        self.renew()
        self.release("lift-head" not in self.visible)
        self.claim("gantry")
        flange = self.groups["finish"][-1]
        self.parts[flange.id] = flange.at((.82, .15, .32))
        self.visible.add(flange.id)
        self.record("finish-staged", "Stage the finish and gallery cover",
                    "Before placement, the gantry evaluates the loaded crawler route using the proposed finish.",
                    task="access")
        if not self.access("access", self.groups["finish"]) or not self.install("finish"):
            return False
        if not self.access("as-built"):
            return False
        self.renew()
        self.release("lift-head" not in self.visible)
        self.complete("commission")
        self.actor = "Commissioning proxy"
        self.systems = dict.fromkeys(SYSTEM_NAMES, "Online")
        self.record("commissioned", "Commission the finished room",
                    "All four simulated branch checks and the as-built service route are recorded.", task="commission")
        return True

    def maintenance_move(self, event, label, motion, *, detail="", transfer=None):
        check, preview = self.move(motion, self.obstacles())
        if check["status"] != "clear":
            self.record("service-motion-held", "Hold maintenance motion", "The equipment stays at its last confirmed pose.",
                        held=True, check=check, motion=preview)
            return False
        if transfer:
            self.receipt(*transfer)
            self.cartridge = SPARE if transfer[0] == SPARE else None
        self.record(event, label, detail or "The model certifies the required swept clearance.", check=check, motion=preview)
        return True

    def service(self):
        self.stage = "Maintenance"
        self.actor = "Service monitor"
        self.record("fault-detected", "Detect a water cartridge fault", "A synthetic condition signal requests a cartridge exchange.")
        self.claim("crawler")
        self.complete("isolate")
        self.systems["water"] = "Isolated"
        self.parts.update((box.id, box) for box in self.drive(PAD, PAD).poses(0))
        self.visible.update(box.id for box in self.drive(PAD, PAD).parts)
        self.record("isolated", "Isolate the water-supply branch",
                    "The crawler stages at the gallery entrance. Drainage, power and ventilation stay online.", task="isolate")
        if not all(self.maintenance_move(*entry) for entry in (
            ("gallery-entered", "Drive along the permanent gallery", self.drive(PAD, APPROACH)),
            ("docked", "Turn to face the water bay", self.drive(APPROACH, DOCK)),
            ("fork-extended", "Extend the fork into the bay", self.fork(False, None)),
        )):
            return
        if not self.maintenance_move("cartridge-withdrawn", "Withdraw the original cartridge", self.fork(True, CARTRIDGE),
                                     transfer=(ORIGINAL, "rack", "crawler", "rack")):
            return
        if not all(self.maintenance_move(*entry) for entry in (
            ("loaded-turned", "Turn with the original cartridge", self.drive(DOCK, APPROACH, CARTRIDGE)),
            ("at-exchange", "Return the original to the exchange fixture", self.drive(APPROACH, PAD, CARTRIDGE)),
        )):
            return
        self.renew()
        self.receipt(ORIGINAL, "crawler", "returns", "handoff")
        self.parts[CARTRIDGE.id] = CARTRIDGE.at((.40, 1.58, .725))
        self.receipt(SPARE, "spare-pad", "crawler", "handoff")
        self.parts[REPLACEMENT.id] = PAD.place(REPLACEMENT)
        self.record("exchanged", "Exchange serialized cartridges",
                    "WATER-001 stays at the returns fixture. The crawler takes WATER-002.")
        if not all(self.maintenance_move(*entry) for entry in (
            ("replacement-approach", "Carry the replacement through the gallery", self.drive(PAD, APPROACH, REPLACEMENT)),
            ("replacement-docked", "Turn with the replacement", self.drive(APPROACH, DOCK, REPLACEMENT)),
        )):
            return
        if not self.maintenance_move("cartridge-seated", "Seat the replacement", self.fork(False, REPLACEMENT),
                                     transfer=(SPARE, "crawler", "rack", "rack")):
            return
        self.complete("replace")
        self.renew()
        seated = dist(self.parts[REPLACEMENT.id].xyz, SEAT.xyz) < 1e-8 and self.cartridge == SPARE
        observed = self.scenario != "failed-replacement-verification"
        ok = seated and observed and verify_route("water", self.installed, self.ports, self.links)
        check = {"kind": "observation", "label": f"{SPARE} seat and connection", "status": "clear" if ok else "held",
                 "detail": f"Seat {'confirmed' if seated else 'missing'} | connection {'confirmed' if observed else 'missing'}"}
        if ok:
            self.complete("verify")
        self.record("replacement-verified" if ok else "replacement-held",
                    "Verify the replacement" if ok else "Hold water restoration",
                    "The water branch stays isolated until verification and equipment egress are complete.",
                    task="verify", held=not ok, check=check)
        if not ok:
            return
        if not all(self.maintenance_move(*entry) for entry in (
            ("fork-retracted", "Retract the empty fork", self.fork(True, None)),
            ("crawler-turned", "Turn away from the bay", self.drive(DOCK, APPROACH)),
            ("crawler-cleared", "Clear the permanent gallery", self.drive(APPROACH, PAD)),
        )):
            return
        self.renew()
        outside = self.parts[CRAWLER.id].xyz[0] + CRAWLER.size[0] / 2 < 1.60
        self.release(outside)
        self.complete("restore")
        self.actor = "Service controller"
        self.systems["water"] = "Online"
        self.record("restored", "Restore water service",
                    "The replacement is verified and the crawler is outside. The finished room has remained intact.", task="restore")

    def trace(self):
        if self.construction():
            self.service()
        return {
            "schema": SCHEMA, "scenario": self.scenario, "title": SCENARIOS[self.scenario],
            "evidence": "simulated", "axes": "right-handed, Z up", "units": "m",
            "parameters": {"room_width_m": ROOM_BASE.size[0], "room_depth_m": ROOM_BASE.size[1], "gallery_width_m": AISLE,
                           "opening_width_m": OPENING[0], "opening_height_m": OPENING[1],
                           "stroke_m": STROKE, "clearance_m": MARGIN},
            "scene": {
                "palette": ROOM_PALETTE, "static": [asdict(box) for box in FIXED],
                "moving": [asdict(box) for box in self.scene_boxes.values()], "route": [PAD.xyz, APPROACH.xyz],
                "cutaway_hide": ["ceiling"], "view_center_m": [3.0, 2.15, .85],
                "labels": [{"text": label, "xyz": xyz} for label, xyz in (
                    ("HANDOFF", (.7, .15, .20)), ("GALLERY", (2.9, .65, .03)),
                    ("WATER BAY", (4.40, 1.50, .93)), ("UTILITY ROOM", (3.45, 3.4, .09)),
                )],
                "coordination_zone": {"label": "Shared zone", "holders": HOLDERS,
                                      "outline_m": [(0, 0, .045), (6.1, 0, .045), (6.1, 4.48, .045),
                                                    (1.60, 4.48, .045), (1.60, .35, .045), (0, .35, .045)]},
            },
            "systems": SYSTEM_NAMES, "serials": [ORIGINAL, SPARE], "ports": self.ports,
            "tasks": TASKS, "frames": self.frames,
        }


def replay(scenario):
    return Room(scenario).trace()


def reconcile_study_geometry_to_acms_v2():
    """Document and quantify Study 1-2 geometry drift vs ACMS-CRAWLER-M2 and ACMS-V2 M-SERVE."""
    legacy_crawler = tuple(CRAWLER.size)
    legacy_cartridge = tuple(CARTRIDGE.size)
    v1_crawler = (1.10, 0.70, 1.45)
    v2_m_serve = (0.85, 0.60, 1.40)
    return {
        "driftId": "STUDY12-GEOM-DRIFT",
        "legacyStudy12": {
            "crawler_m": list(legacy_crawler),
            "aisleWidth_m": AISLE,
            "cartridge_m": list(legacy_cartridge),
            "opening_m": list(OPENING),
        },
        "acmsV1Baseline": {
            "crawlerM2_m": list(v1_crawler),
            "pinchWidth_m": 1.35,
            "galleryHeight_m": 2.10,
            "cartridgeMaxHeight_m": 2.10,
            "driftDetectedVsStudy12": True,
        },
        "acmsV2Unified": {
            "mServe_m": list(v2_m_serve),
            "spineAisleWidth_m": 1.50,
            "spineClearHeight_m": 2.70,
            "modularCartridgeMax_m": [0.60, 0.60, 1.80],
            "sideApproachEnvelope_m": 1.20,
            "aisleClearanceMargin_m": round(1.50 - 1.20, 6),
            "fitsLegacyStudy12Aisle": v2_m_serve[0] < AISLE and v2_m_serve[1] < AISLE,
            "unifiesAllEnvelopes": True,
        },
    }


def scad_snapshot(trace, step):
    lines = scad_assembly(trace, step, study="room assembly", view="Dimensions")
    for name, value in trace["parameters"].items():
        lines.append(f"{name[:-2]} = {value * 1000:.9g};")
    floor = next(box for box in snapshot_boxes(trace, step) if box.id == ROOM_BASE.id)
    center_x, center_y = (value * 1000 for value in floor.xyz[:2])
    lines.extend([
        f"room_x = {center_x:.9g};",
        f"room_y = {center_y:.9g};",
        "",
        "module dimension(span, caption) {",
        '    color("#283747") {',
        "        square([span, 12], center=true);",
        "        for (x = [-span/2, span/2]) translate([x, 0]) square([12, 100], center=true);",
        '        translate([0, 72]) text(str(caption, "  ", span, " mm"), size=90, halign="center");',
        "    }",
        "}",
        "",
        "module dimensions() {",
        '    color("#dfd6c4") translate([room_x, room_y]) square([room_width, room_depth], center=true);',
        '    color("#b9d9db") translate([room_x, gallery_width/2]) square([room_width, gallery_width], center=true);',
        '    translate([room_x, room_y + room_depth/2 + 180]) dimension(room_width, "Room width");',
        '    translate([room_x - room_width/2 - 180, room_y]) rotate(90) dimension(room_depth, "Room depth");',
        '    translate([room_x - room_width/2 - 180, gallery_width/2]) rotate(90) dimension(gallery_width, "Gallery width");',
        '    translate([room_x, gallery_width/2]) text("Service gallery", size=135, halign="center");',
        "    translate([room_x + room_width/2 + 1220, room_y]) {",
        '        color("#8c9da8") difference() {',
        "            square([opening_width+190, opening_height+190], center=true);",
        "            square([opening_width, opening_height], center=true);",
        "        }",
        '        translate([0, opening_height/2+240]) dimension(opening_width, "Opening width");',
        '        translate([-opening_width/2-215, 0]) rotate(90) dimension(opening_height, "Opening height");',
        '        translate([0,-opening_height/2-300]) dimension(stroke, "Fork stroke");',
        "    }",
        "}",
        "",
        'if (view == "Dimensions") dimensions(); else assembly();',
        "",
    ])
    return "\n".join(lines)
