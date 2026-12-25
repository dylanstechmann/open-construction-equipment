# SPDX-License-Identifier: Apache-2.0
"""Strict BOM reading and quantity/criticality summaries."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .config import ConfigError

REQUIRED_BOM_COLUMNS = ("item_id", "subsystem", "item_name", "quantity", "unit", "make_buy",
                        "specification_or_selection_criteria", "safety_critical", "lifecycle_status")


def _quantity(value: Decimal) -> int | float:
    return int(value) if value == value.to_integral_value() else float(value)


def read_bom(path: str | Path) -> list[dict[str, str]]:
    source = Path(path)
    try:
        with source.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, strict=True)
            if tuple(reader.fieldnames or ()) != REQUIRED_BOM_COLUMNS:
                raise ConfigError(f"BOM columns must be exactly {', '.join(REQUIRED_BOM_COLUMNS)}")
            rows = list(reader)
    except (OSError, csv.Error) as exc:
        raise ConfigError(f"cannot read BOM {source}: {exc}") from exc
    if not rows:
        raise ConfigError("BOM must contain items")
    seen: set[str] = set()
    for line, row in enumerate(rows, 2):
        if None in row or any(value is None for value in row.values()):
            raise ConfigError(f"BOM row {line} has wrong column count")
        item_id = row["item_id"].strip()
        if not item_id or item_id in seen:
            raise ConfigError(f"BOM row {line} has empty or duplicate item_id")
        seen.add(item_id)
        try:
            quantity = Decimal(row["quantity"])
        except InvalidOperation as exc:
            raise ConfigError(f"BOM row {line} quantity is not numeric") from exc
        if not quantity.is_finite() or quantity <= 0:
            raise ConfigError(f"BOM row {line} quantity must be positive and finite")
        if row["safety_critical"] not in ("yes", "no"):
            raise ConfigError(f"BOM row {line} safety_critical must be yes or no")
        for column in ("subsystem", "item_name", "unit", "make_buy", "specification_or_selection_criteria", "lifecycle_status"):
            if not row[column].strip():
                raise ConfigError(f"BOM row {line} has empty {column}")
    return rows


def _detect_bom_platform(path: str | Path, rows: list[dict[str, str]]) -> str:
    lower_path = str(path).lower()
    item_ids = [r["item_id"].strip().upper() for r in rows]
    acms_platforms = (
        ("acms-printer01", "-APR-", "ACMS-PRINTER-01"),
        ("acms-batcher01", "-ABT-", "ACMS-BATCHER-01"),
        ("acms-carrier01", "-ACR-", "ACMS-CARRIER-01"),
        ("acms-crawler-m2", "-AM2-", "ACMS-CRAWLER-M2"),
        ("acms-rail-arm01", "-ARA-", "ACMS-RAIL-ARM-01"),
        ("acms-v2-m-earth", "-V2E-", "ACMS-V2-M-EARTH"),
        ("acms-v2-m-press", "-V2P-", "ACMS-V2-M-PRESS"),
        ("acms-v2-m-set", "-V2S-", "ACMS-V2-M-SET"),
        ("acms-v2-m-serve", "-V2R-", "ACMS-V2-M-SERVE"),
        ("acms-v2-manifold-6s", "-V2M-", "ACMS-V2-MANIFOLD-6S"),
        ("acms-v2-spine-2700", "-V2B-", "ACMS-V2-SPINE-2700"),
        ("acms-v2-rig1-manifold-bench", "-V2R1-", "ACMS-V2-RIG1-MANIFOLD-BENCH"),
        ("acms-v2-rig2-mpress-die", "-V2R2-", "ACMS-V2-RIG2-MPRESS-DIE"),
        ("acms-v2-rig3-mset-truss", "-V2R3-", "ACMS-V2-RIG3-MSET-TRUSS"),
        ("acms-v2-rig4-mserve-spine", "-V2R4-", "ACMS-V2-RIG4-MSERVE-SPINE"),
        ("acms-v2-rig5-closed-loop-room", "-V2R5-", "ACMS-V2-RIG5-CLOSED-LOOP-ROOM"),
        ("acms-v2-feedstock-cells", "-V2FC-", "ACMS-V2-FEEDSTOCK-CELLS"),
        ("acms-v2-rig0-mearth-site", "-V2R0-", "ACMS-V2-RIG0-MEARTH-SITE"),
        ("acms-v2-fleet-bootstrap", "-V2FB-", "ACMS-V2-FLEET-BOOTSTRAP"),
        ("oce-exc-deep01", "-EXD-", "OCE-EXC-DEEP-01"),
        ("oce-quarry-plant01", "-QRP-", "OCE-QUARRY-PLANT-01"),
        ("oce-mine-underground01", "-MUG-", "OCE-MINE-UNDERGROUND-01"),
    )
    for slug, code_token, platform_id in acms_platforms:
        if slug in lower_path or (item_ids and all(code_token in iid for iid in item_ids)):
            return platform_id
    if "mpg01" in lower_path or (item_ids and all("-MPG-" in iid or iid.startswith("MPG-") for iid in item_ids)):
        return "OCE-MPG-01"
    if "bunker01" in lower_path or (item_ids and all("-BNK-" in iid or iid.startswith("BNK-") for iid in item_ids)):
        return "BUNKER-01"
    return "OCE-CTL-01"


def summarize_bom(path: str | Path) -> dict[str, Any]:
    rows = read_bom(path)
    subsystems: dict[str, dict[str, Any]] = {}
    criticality = {"yes": {"items": 0, "quantity": Decimal(0)}, "no": {"items": 0, "quantity": Decimal(0)}}
    total = Decimal(0)
    for row in rows:
        quantity = Decimal(row["quantity"])
        total += quantity
        subsystem = subsystems.setdefault(row["subsystem"], {"items": 0, "quantity": Decimal(0), "safetyCriticalItems": 0})
        subsystem["items"] += 1
        subsystem["quantity"] += quantity
        if row["safety_critical"] == "yes":
            subsystem["safetyCriticalItems"] += 1
        criticality[row["safety_critical"]]["items"] += 1
        criticality[row["safety_critical"]]["quantity"] += quantity
    return {
        "platform": _detect_bom_platform(path, rows),
        "source": str(path),
        "status": "CONCEPT_UNRELEASED_NOT_PROCUREMENT_AUTHORITY",
        "itemCount": len(rows),
        "totalQuantity": _quantity(total),
        "bySubsystem": {name: {**values, "quantity": _quantity(values["quantity"])} for name, values in sorted(subsystems.items())},
        "bySafetyCriticality": {name: {**values, "quantity": _quantity(values["quantity"])} for name, values in criticality.items()},
        "notice": "Quantities aggregate mixed units for concept accounting only; they are not a physical parts count or purchase instruction.",
    }
