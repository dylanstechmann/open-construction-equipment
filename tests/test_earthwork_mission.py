# SPDX-License-Identifier: Apache-2.0
"""Custody, authority and production dependency regression checks."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from open_construction_equipment.build_plan import build_plan
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.earthwork_mission import _expected, _reasons, Ticket, mission_replay
from open_construction_equipment.earthworks import _Load, _schedule, earthworks_study
from open_construction_equipment.equipment_catalog import CATALOG_DATABASE_REL, load_equipment_database
from open_construction_equipment.powertrain import load_powertrain_input
from open_construction_equipment.resources import default_data_root


ROOT = default_data_root()
EXAMPLES = ROOT / "examples/earthworks"
NOMINAL = EXAMPLES / "synthetic-native-mission.json"
RETURN = EXAMPLES / "synthetic-return-hold.json"
PROTECTIVE = EXAMPLES / "synthetic-protective-hold.json"
CONCRETE = ROOT / "examples/concrete/synthetic-bunker.json"
DOCUMENT = load_json(NOMINAL)
EXC, HAUL = DOCUMENT["excavatorEnergyCase"], DOCUMENT["haulerEnergyCase"]


def mission(plan):
    return plan["details"]["earthworks"]["mission"]


def replay(faults=(), *, charge=None, haul_charge=None, missing=None, count=3, haulers=1):
    transfers = _schedule([_Load("potentialBackfill", 2300) for _ in range(count)], haulers, 3, 5)
    engine = {EXC: {"firstUnfundedTransfer": charge}}
    wheeled = {HAUL: {"configurations": {EXC: {}}, "firstUnfundedTransfer": haul_charge}}
    document = {**DOCUMENT, "faults": [{"transfer": n, "event": event, "kind": kind}
                                       for n, event, kind in faults]}
    return mission_replay(transfers, document, engine, wheeled, [], missing=missing, native=True)


class EarthworkMissionTests(unittest.TestCase):
    def test_native_case_drains_the_entire_queue_and_keeps_review_gates(self):
        p = build_plan(earthworks="levelled", haulers=3, mission_case=NOMINAL, without=("HUM-01",))
        run = mission(p)
        self.assertEqual(run["state"], "SIMULATED_MISSION_COMPLETE")
        self.assertEqual((run["startedTrips"], run["confirmedTrips"], run["returnedTrips"]), (211, 211, 211))
        self.assertEqual(run["elapsed_s"], p["details"]["earthworks"]["replay"]["elapsed_s"])
        self.assertEqual(run["balanceByLot_cm3"]["potentialBackfill"]["confirmed"], 79_218_750)
        self.assertEqual(run["balanceByLot_cm3"]["excess"]["confirmed"], 57_656_250)
        bay = None
        trips = {}
        for row in run["trace"]:
            who, n = row["hauler"], row["transfer"]
            self.assertTrue(row["accepted"])
            if row["event"] == "admit":
                self.assertNotIn(who, trips)
                self.assertIsNone(bay)
                trips[who] = bay = n
            elif row["event"] == "loaded":
                self.assertEqual(bay, n)
                bay = None
            elif row["event"] == "destination":
                self.assertEqual(trips[who], n)
            else:
                self.assertEqual(trips.pop(who), n)
        self.assertIsNone(bay)
        self.assertFalse(trips)
        self.assertEqual(run["tickets"][121]["volume_cm3"], 568750)
        self.assertEqual(run["tickets"][121]["destination"], "SIM-STOCKPILE")
        self.assertEqual(run["tickets"][122]["destination"], "SIM-RECEIVING")
        self.assertEqual(len(p["details"]["humanGates"]), 15)
        self.assertTrue(all(not task["physicalStartAllowed"] for task in p["tasks"]))
        self.assertFalse(any(run[k] for k in ("physicalDispatchAllowed", "automaticRestart", "humanoidTakeover")))

    def test_scheduled_load_finished_only_after_verification(self):
        p = build_plan(earthworks="levelled", haulers=3, mission_case=PROTECTIVE)
        run = mission(p)
        self.assertEqual(run["hold"]["at_s"], 588)
        self.assertEqual(run["hold"]["reasons"], ["ESTOP"])
        self.assertEqual(run["hold"]["observed"][0]["source"], "OCE-EXC-01")
        self.assertEqual(run["reservationAtHold"],
                         {"loadingBay": 7, "haulers": {"OCE-HAUL-01/3": 6, "OCE-HAUL-01/1": 7}})
        self.assertEqual(run["trace"][-1]["transfer"], 7)
        self.assertFalse(run["trace"][-1]["accepted"])
        self.assertEqual(run["balance_cm3"], {"confirmed": 3_250_000, "inDoubt": 1_300_000, "unassigned": 132_325_000})
        affected = {r["key"]: r for r in p["tasks"]}
        self.assertIn("EARTHWORK_MISSION_ESTOP", affected["BW-008"]["directGaps"])
        self.assertIn("EARTHWORK_MISSION_ESTOP", affected["BW-016"]["includingUpstreamGaps"])

    def test_confirmed_destination_credit_survives_failed_return(self):
        p = build_plan(earthworks="levelled", haulers=3, mission_case=RETURN, concrete_case=CONCRETE)
        run = mission(p)
        self.assertEqual((run["elapsed_s"], run["confirmedTrips"], run["returnedTrips"]), (560, 5, 4))
        self.assertEqual(run["hold"]["transfer"], 5)
        self.assertEqual(len(run["reservationAtHold"]["haulers"]), 3)
        self.assertEqual(run["balance_cm3"]["confirmed"], 3_250_000)
        self.assertIn("EARTHWORK_MISSION_HOLD", p["details"]["concreteFlow"]["baseline"]["hold"]["reasons"])
        self.assertEqual(p["details"]["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 0)
        baseline = build_plan(earthworks="levelled", haulers=3, mission_case=NOMINAL, concrete_case=CONCRETE)
        self.assertEqual(baseline["details"]["concreteFlow"]["baseline"]["volumeBalance_m3"]["placed"], 17.6625)

    def test_receipt_loss_and_energy_cutoffs_at_a_shared_timestamp(self):
        lost = replay(charge=2, haul_charge=2, missing=1)
        self.assertEqual(lost["hold"]["event"], "destination")
        self.assertEqual(lost["hold"]["reasons"], ["MISSING_OBSERVATION"])
        self.assertEqual(lost["balance_cm3"], {"confirmed": 0, "inDoubt": 2300, "unassigned": 4600})
        short = replay(charge=2, haul_charge=2, missing=2)
        self.assertEqual((short["hold"]["transfer"], short["hold"]["event"]), (2, "admit"))
        self.assertEqual(short["hold"]["reasons"], ["EXCAVATOR_ENERGY_SHORT", "HAULER_ENERGY_SHORT"])
        self.assertEqual(short["balance_cm3"], {"confirmed": 2300, "inDoubt": 0, "unassigned": 4600})
        earlier = replay([(3, "destination", "protective-stop")], charge=1)
        self.assertEqual(earlier["hold"]["reasons"], ["EXCAVATOR_ENERGY_SHORT"])
        self.assertEqual(len(earlier["trace"]), 1)
        p = build_plan(earthworks="levelled", haulers=3, mission_case=NOMINAL, missing_receipt=5)
        self.assertEqual(mission(p)["confirmedTrips"], 4)
        self.assertEqual(mission(p)["balance_cm3"]["inDoubt"], 1_950_000)

    def test_receipt_identity_and_local_permissives(self):
        for n, event, kind, reason in (
            (1, "admit", "bay-occupied", "STATE_BAY_OCCUPIED"),
            (1, "admit", "manual", "MANUAL_OVERRIDE"),
            (1, "loaded", "protection-unknown", "PROTECTION_UNCONFIRMED"),
            (1, "loaded", "wrong-hauler", "TICKET_HAULER_MISMATCH"),
            (1, "loaded", "wrong-volume", "TICKET_VOLUME_CM3_MISMATCH"),
            (1, "destination", "wrong-lot", "TICKET_LOT_MISMATCH"),
            (1, "destination", "wrong-destination", "TICKET_DESTINATION_MISMATCH"),
            (1, "destination", "destination-blocked", "STATE_DESTINATION_BLOCKED"),
            (1, "destination", "wrong-revision", "TICKET_REVISION_MISMATCH"),
            (1, "destination", "stale", "STALE_OBSERVATION"),
            (2, "destination", "replay", "TICKET_TRANSFER_MISMATCH"),
        ):
            with self.subTest(kind=kind):
                run = replay([(n, event, kind)])
                self.assertEqual(run["state"], "HELD")
                self.assertIn(reason, run["hold"]["reasons"])
                self.assertEqual(run["confirmedTrips"], n - 1)
                self.assertEqual(run["trace"][-1]["at_s"], run["elapsed_s"])
                self.assertEqual(sum(run["balance_cm3"].values()), 6900)

    def test_wrong_witness_and_cross_checkpoint_reuse_are_invalid(self):
        ticket = Ticket("SIM-R1", 1, "EXC", "HAUL", "potentialBackfill", "SIM-YARD", 2300)
        expected = _expected(ticket, "destination", 8)
        corrupted = (expected[0], replace(expected[1], source="WRONG"))
        self.assertEqual(_reasons(expected, corrupted), ["OBSERVATION_SOURCE_OR_CHECKPOINT_MISMATCH"])
        stale_phase = (expected[0], replace(expected[1], checkpoint="loaded"))
        self.assertEqual(_reasons(expected, stale_phase), ["OBSERVATION_SOURCE_OR_CHECKPOINT_MISMATCH"])

    def test_missing_equipment_site_and_manual_authority_hold_at_preflight(self):
        for options, reason in (
            ({"control": "manual"}, "NATIVE_MACHINE_AUTHORITY_UNAVAILABLE"),
            ({"without": ("SHORE",)}, "SHORE"),
            ({"site_case": "C"}, "SITE_REJECT_ON_MODELED_CONSTRAINT"),
        ):
            with self.subTest(options=options):
                run = mission(build_plan(earthworks="levelled", mission_case=PROTECTIVE, **options))
                self.assertEqual(run["state"], "BLOCKED_BEFORE_REPLAY")
                self.assertEqual(run["elapsed_s"], 0)
                self.assertIn(reason, run["hold"]["reasons"])
                self.assertFalse(run["trace"])
                self.assertEqual(run["balance_cm3"]["unassigned"], 136_875_000)
        native = mission(build_plan(earthworks="levelled", mission_case=NOMINAL, haulers=3, control="legacy"))
        self.assertEqual(native["state"], "SIMULATED_MISSION_COMPLETE")

    def test_rejects_duplicate_tickets_and_ambiguous_input_authority(self):
        transfers = _schedule([_Load("potentialBackfill", 2300), _Load("excess", 1700)], 1, 3, 5)
        exc = {EXC: {"firstUnfundedTransfer": None}}
        haul = {HAUL: {"configurations": {EXC: {}}, "firstUnfundedTransfer": None}}
        with self.assertRaises(ConfigError):
            mission_replay(transfers, DOCUMENT, exc, haul, [], missing=None, native="manual")
        with self.assertRaises(ConfigError):
            mission_replay(transfers, DOCUMENT, exc, haul, [], missing=3, native=True)
        transfers[1]["transfer"] = 1
        with self.assertRaises(ConfigError):
            mission_replay(transfers, DOCUMENT, exc, haul, [], missing=None, native=True)

    def test_native_authority_requires_both_machine_task_records(self):
        p = build_plan()
        p["tasks"] = [row for row in p["tasks"] if row["key"] != "BW-008"]
        catalog = {row["equipment_id"]: row for row in
                   load_equipment_database(ROOT / CATALOG_DATABASE_REL)["equipment"]}
        battery = load_powertrain_input(ROOT / "examples/powertrain/synthetic-microgrid.json").battery
        result = earthworks_study(p, catalog, "levelled", battery=battery, mission_case=DOCUMENT)
        self.assertEqual(result["mission"]["hold"]["reasons"], ["NATIVE_MACHINE_AUTHORITY_UNAVAILABLE"])

    def test_unreached_receipt_fault_does_not_propagate_to_the_route(self):
        p = build_plan(earthworks="levelled", haulers=3, mission_case=PROTECTIVE, missing_receipt=20)
        self.assertEqual(mission(p)["hold"]["reasons"], ["ESTOP"])
        spoil = next(task for task in p["tasks"] if task["key"] == "BW-009")
        self.assertNotIn("MISSING_TRANSFER_RECEIPT", spoil["includingUpstreamGaps"])

    def test_invalid_faults_and_unscoped_documents_fail_closed(self):
        for faults in (
            [(True, "admit", "manual")], [(1, "admit", [])], [(1, "destination", "replay")],
            [(1, "returned", "wrong-lot")], [(4, "admit", "manual")],
            [(1, "loaded", "manual"), (1, "loaded", "protective-stop")],
        ):
            with self.subTest(faults=faults), self.assertRaises(ConfigError):
                replay(faults)
        with self.assertRaises(ConfigError):
            replay([(1, "destination", "wrong-lot")], missing=1)
        with self.assertRaises(ConfigError):
            build_plan(mission_case=NOMINAL)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            for fields in ({"coordinates": [1, 2]}, {"revision": "path/name"}, {"excavatorEnergyCase": "UNKNOWN"},
                           {"haulerEnergyCase": []}, {"case": "lowercase"}, {"faults": {"bad": "shape"}}):
                with self.subTest(fields=fields), self.assertRaises(ConfigError):
                    path.write_text(json.dumps({**DOCUMENT, **fields}), encoding="utf-8")
                    build_plan(earthworks="levelled", mission_case=path)
