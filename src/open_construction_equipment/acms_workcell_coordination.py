# SPDX-License-Identifier: Apache-2.0
"""Reservation and custody rules for the simulated workcell."""

from dataclasses import asdict, dataclass, replace

from open_construction_equipment.acms_workcell_geometry import Vec3


ORIGINAL_SERIAL = "HVAC-001"
SPARE_SERIAL = "HVAC-002"
LEASE_TICKS = 4


@dataclass(frozen=True)
class Lease:
    actor: str
    epoch: int
    expires_tick: int


@dataclass(frozen=True)
class Transfer:
    attempt: int
    epoch: int
    serial: str
    source: str
    recipient: str
    at: str


@dataclass(frozen=True)
class Observation:
    tick: int
    actor: str
    position_m: Vec3
    yaw_deg: float
    serials: tuple[str, ...]


class Coordination:
    def __init__(self, custody: dict[str, str] | None = None):
        self.tick = 0
        self.epoch = 0
        self.occupant: str | None = None
        self.lease: Lease | None = None
        self.status = "available"
        self.expired_tick: int | None = None
        self.custody = ({ORIGINAL_SERIAL: "carrier", SPARE_SERIAL: "spare-pad"}
                        if custody is None else custody.copy())
        self.pending: Transfer | None = None
        self.attempt = 0
        self.transfers: list[dict] = []

    def advance(self, ticks: int = 1) -> None:
        self.tick += ticks
        if self.lease and self.tick >= self.lease.expires_tick:
            self.expired_tick = self.lease.expires_tick
            self.lease = None
            # The last occupant stays recorded until a fresh observation reconciles it.
            self.status = "quarantined"

    def _grant(self, actor: str) -> None:
        self.epoch += 1
        self.lease = Lease(actor, self.epoch, self.tick + LEASE_TICKS)
        self.status = "reserved"

    def claim(self, actor: str) -> bool:
        if self.status != "available" or self.occupant is not None:
            return False
        self.occupant = actor
        self._grant(actor)
        return True

    def permits(self, actor: str) -> bool:
        return self.status == "reserved" and self.lease is not None and self.lease.actor == actor

    def renew(self, actor: str) -> bool:
        if not self.permits(actor):
            return False
        self.lease = replace(self.lease, expires_tick=self.tick + LEASE_TICKS)
        return True

    def release(self, actor: str, *, observed_outside: bool) -> bool:
        if not observed_outside or not self.permits(actor):
            return False
        self.occupant = None
        self.lease = None
        self.status = "available"
        return True

    def reconcile(self, observed: Observation, expected: Observation) -> bool:
        if (self.status != "quarantined" or expected.actor != self.occupant
                or self.expired_tick is None or not self.expired_tick < observed.tick == self.tick
                or observed != expected):
            return False
        self.status = "reset-required"
        return True

    def reset(self, actor: str) -> bool:
        if self.status != "reset-required" or self.occupant != actor:
            return False
        self.status = "rearm-required"
        return True

    def rearm(self, actor: str) -> bool:
        if self.status != "rearm-required" or self.occupant != actor:
            return False
        self._grant(actor)
        return True

    def serials_with(self, actor: str) -> tuple[str, ...]:
        return tuple(serial for serial, holder in self.custody.items() if holder == actor)

    def offer(self, actor: str, serial: str, source: str, recipient: str, at: str) -> Transfer:
        if not self.permits(actor) or actor not in (source, recipient) or self.custody.get(serial) != source:
            raise RuntimeError("Transfer requires the active reservation and current custodian")
        self.attempt += 1
        self.pending = Transfer(self.attempt, self.epoch, serial, source, recipient, at)
        return self.pending

    def accept(self, actor: str, receipt: Transfer | None) -> bool:
        offer = self.pending
        if offer is None:
            return False
        if (receipt is not None and receipt == offer and self.permits(actor)
                and actor in (offer.source, offer.recipient)
                and self.epoch == offer.epoch and self.custody.get(offer.serial) == offer.source):
            outcome = "accepted"
            self.custody[offer.serial] = offer.recipient
            self.pending = None
        else:
            outcome = "missing" if receipt is None else "rejected"
        self.transfers.append({**asdict(offer), "outcome": outcome,
                               "receipt_attempt": receipt.attempt if receipt else None})
        return outcome == "accepted"

    def snapshot(self, *, decision: str | None, requester: str | None, observation: dict | None) -> dict:
        report = {
            "tick": self.tick, "status": self.status, "occupant": self.occupant,
            "lease": asdict(self.lease) if self.lease else None, "epoch": self.epoch,
            "custody": self.custody.copy(), "transfers": self.transfers.copy(),
            "decision": decision, "requester": requester, "observation": observation,
        }
        self.transfers.clear()
        return report
