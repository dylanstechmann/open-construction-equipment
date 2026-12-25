# SPDX-License-Identifier: Apache-2.0
"""Unit and integration tests for the unified equipment catalog, shared parts/materials DB, and 3D showroom export."""

from __future__ import annotations

import base64
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment import cli
from open_construction_equipment.config import ConfigError
from open_construction_equipment.equipment_catalog import (
    CATALOG_DATABASE_REL,
    EQUIPMENT_CATALOG_REPORT_SCHEMA,
    EQUIPMENT_DATABASE_SCHEMA,
    SHOWROOM_ARTIFACT_FILENAMES,
    SHOWROOM_EXPORT_SCHEMA,
    _primitive_aabb,
    build_equipment_catalog_report,
    catalog_report_json,
    export_showroom_bundle,
    load_equipment_database,
    parse_kit_spec,
    plan_equipment_kit,
    resolve_equipment_primitives,
)
from open_construction_equipment.fabrication_readiness import _analyze_wavefront_obj
from open_construction_equipment.validation import _false_owner_attribution, repository_root

ROOT = repository_root()
DB_PATH = ROOT / CATALOG_DATABASE_REL


def _aabb_overlap_volume(a: tuple[float, ...], b: tuple[float, ...], eps: float = 1e-4) -> float:
    # _primitive_aabb returns (min_x, max_x, min_y, max_y, min_z, max_z).
    dx = min(a[1], b[1]) - max(a[0], b[0])
    dy = min(a[3], b[3]) - max(a[2], b[2])
    dz = min(a[5], b[5]) - max(a[4], b[4])
    if dx > eps and dy > eps and dz > eps:
        return dx * dy * dz
    return 0.0


def _make_mock_bpy() -> types.ModuleType:
    """In-memory mock of Blender's bpy module sufficient to execute showroom_blender.py."""
    bpy = types.ModuleType("bpy")

    class _MatSlot:
        def __init__(self, mat: object = None) -> None:
            self.link = "DATA"
            self.material = mat

    class _Obj:
        def __init__(self, name: str, data: object = None) -> None:
            self.name = name
            self.data = data
            self.parent = None
            self.location = [0.0, 0.0, 0.0]
            self.rotation_euler = [0.0, 0.0, 0.0]
            self.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            self.rotation_mode = "XYZ"
            self.custom = {}
            self.keyframes: list[tuple[str, int]] = []
            self.material_slots: list[_MatSlot] = []

        def __setitem__(self, k: str, v: object) -> None:
            self.custom[k] = v

        def keyframe_insert(self, data_path: str, frame: int = 1) -> None:
            self.keyframes.append((data_path, frame))

    class _MatList(list):
        def __init__(self, mesh_owner: "_Mesh") -> None:
            super().__init__()
            self._mesh_owner = mesh_owner

        def append(self, mat: object) -> None:
            super().append(mat)
            for o in objects_store.items.values():
                if getattr(o, "data", None) is self._mesh_owner:
                    o.material_slots.append(_MatSlot(mat))

    class _Mat:
        def __init__(self, name: str) -> None:
            self.name = name
            self.users = 0
            self.use_nodes = False
            self.diffuse_color = (0.5, 0.5, 0.5, 1.0)
            self.blend_method = "OPAQUE"
            self.shadow_method = "OPAQUE"
            bsdf = types.SimpleNamespace(
                inputs={
                    "Base Color": types.SimpleNamespace(default_value=(0.5, 0.5, 0.5, 1.0)),
                    "Roughness": types.SimpleNamespace(default_value=0.5),
                    "Metallic": types.SimpleNamespace(default_value=0.0),
                    "Alpha": types.SimpleNamespace(default_value=1.0),
                }
            )
            self.node_tree = types.SimpleNamespace(nodes={"Principled BSDF": bsdf})

    class _Mesh:
        def __init__(self, name: str) -> None:
            self.name = name
            self.users = 0
            self.verts: list[object] = []
            self.faces: list[object] = []
            self.materials = _MatList(self)
            self.polygons: list[object] = []

        def from_pydata(self, verts: list[object], edges: list[object], faces: list[object]) -> None:
            self.verts = list(verts)
            self.faces = list(faces)
            polys = []
            for f in self.faces:
                # Approximate face normal Z for smooth cylinder wall vs flat cap check
                p0, p1, p2 = self.verts[f[0]], self.verts[f[1]], self.verts[f[2]]
                ux, uy = p1[0] - p0[0], p1[1] - p0[1]
                vx, vy = p2[0] - p0[0], p2[1] - p0[1]
                nz = ux * vy - uy * vx
                uz, vz = p1[2] - p0[2], p2[2] - p0[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nlen = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
                polys.append(types.SimpleNamespace(use_smooth=False, normal=types.SimpleNamespace(z=nz / nlen)))
            self.polygons = polys

        def update(self) -> None:
            return None

    class _Coll:
        def __init__(self, name: str) -> None:
            self.name = name
            self.children_list: list[_Coll] = []
            self.obj_list: list[_Obj] = []
            self.children = types.SimpleNamespace(link=lambda c: self.children_list.append(c))
            self.objects = types.SimpleNamespace(link=lambda o: self.obj_list.append(o))

    class _Store:
        def __init__(self, factory):
            self._factory = factory
            self.items: dict[str, object] = {}

        def new(self, name: str, *args, **kwargs):
            item = self._factory(name, *args, **kwargs)
            self.items[name] = item
            return item

        def get(self, name: str):
            return self.items.get(name)

        def remove(self, obj, do_unlink: bool = True) -> None:
            self.items.pop(obj.name, None)

        def __iter__(self):
            return iter(list(self.items.values()))

    def _make_obj(name: str, data=None, object_data=None) -> _Obj:
        d = data if data is not None else object_data
        o = _Obj(name, d)
        if isinstance(d, _Mesh):
            o.material_slots = [_MatSlot(m) for m in d.materials]
        return o

    default_cube = _Obj("Cube")
    objects_store = _Store(_make_obj)
    objects_store.items["Cube"] = default_cube
    meshes_store = _Store(lambda name: _Mesh(name))
    meshes_store.items["Cube"] = _Mesh("Cube")
    materials_store = _Store(lambda name: _Mat(name))
    materials_store.items["Material"] = _Mat("Material")
    collections_store = _Store(lambda name: _Coll(name))
    lights_store = _Store(lambda name, type="SUN": types.SimpleNamespace(name=name, type=type, energy=1.0, users=0))
    cameras_store = _Store(lambda name: types.SimpleNamespace(name=name, lens=35.0, clip_start=0.1, clip_end=1000.0, users=0))

    root_coll = _Coll("Scene Collection")
    scene = types.SimpleNamespace(
        collection=root_coll,
        camera=None,
        frame_start=1,
        frame_end=250,
        frame_set=lambda f: None,
        unit_settings=types.SimpleNamespace(system="METRIC", scale_length=1.0),
        world=types.SimpleNamespace(use_nodes=False, color=(0.1, 0.1, 0.1)),
    )
    saved_paths: list[str] = []

    bpy.app = types.SimpleNamespace(version=(4, 0, 2))
    bpy.data = types.SimpleNamespace(
        objects=objects_store,
        meshes=meshes_store,
        materials=materials_store,
        collections=collections_store,
        lights=lights_store,
        cameras=cameras_store,
    )
    bpy.context = types.SimpleNamespace(scene=scene)
    bpy.ops = types.SimpleNamespace(
        object=types.SimpleNamespace(
            select_all=lambda action="SELECT": None,
            delete=lambda use_global=False: objects_store.items.clear(),
        ),
        wm=types.SimpleNamespace(save_as_mainfile=lambda filepath="": saved_paths.append(filepath)),
    )
    bpy._saved_paths = saved_paths
    return bpy


def _make_mock_freecad(gui_up: bool = False) -> tuple[types.ModuleType, types.ModuleType]:
    """In-memory mock of FreeCAD + Part modules to execute showroom_freecad.py with GuiUp False/True."""
    freecad = types.ModuleType("FreeCAD")
    part_mod = types.ModuleType("Part")

    class _Vec:
        def __init__(self, x: float, y: float, z: float) -> None:
            self.x, self.y, self.z = float(x), float(y), float(z)

    class _Rotation:
        def __init__(self, *args: object) -> None:
            self.args = args

        def multiply(self, other: "_Rotation") -> "_Rotation":
            return _Rotation(self, other)

    class _Placement:
        def __init__(self, *args: object) -> None:
            self.args = args

    class _Shape:
        def __init__(self, kind: str, *args: object) -> None:
            self.kind = kind
            self.args = args
            self.Placement = None

        def translate(self, vec: _Vec) -> None:
            return None

        def rotate(self, base: _Vec, axis: _Vec, deg: float) -> None:
            return None

        def exportStep(self, path: str) -> None:
            Path(path).write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="ascii")

        def exportStl(self, path: str) -> None:
            Path(path).write_text("solid mock\nendsolid mock\n", encoding="ascii")

        def transformGeometry(self, mat: object) -> "_Shape":
            self.transformed = mat
            return self

    class _Matrix:
        def __init__(self) -> None:
            self.scales: list[tuple[float, float, float]] = []

        def scale(self, x: float, y: float, z: float) -> None:
            self.scales.append((x, y, z))

    class _Feature:
        def __init__(self, type_id: str, name: str) -> None:
            self.TypeId = type_id
            self.Name = name
            self.Label = name
            self.Shape = None
            self.Placement = None
            self.Group: list[_Feature] = []
            self.added_properties: list[tuple[str, str, str, str]] = []
            self.ViewObject = types.SimpleNamespace(ShapeColor=(0.5, 0.5, 0.5), Transparency=0) if gui_up else None

        def addObject(self, child: _Feature) -> None:
            self.Group.append(child)

        def addProperty(self, prop_type: str, prop_name: str, group: str = "", doc: str = "") -> None:
            self.added_properties.append((prop_type, prop_name, group, doc))
            setattr(self, prop_name, "")

    class _Doc:
        def __init__(self, name: str) -> None:
            self.Name = name
            self.Objects: list[_Feature] = []

        def addObject(self, type_id: str, name: str) -> _Feature:
            feat = _Feature(type_id, name)
            self.Objects.append(feat)
            return feat

        def recompute(self) -> None:
            return None

        def saveAs(self, path: str) -> None:
            Path(path).write_text("mock_fcstd\n", encoding="ascii")

    freecad.GuiUp = gui_up
    freecad.Vector = _Vec
    freecad.Rotation = _Rotation
    freecad.Placement = _Placement
    freecad.Matrix = _Matrix
    freecad.newDocument = lambda name="OCE_Showroom": _Doc(name)

    part_mod.makeBox = lambda l, w, h, *args: _Shape("box", l, w, h)
    part_mod.makeCylinder = lambda r, h, *args: _Shape("cyl", r, h)
    part_mod.makeCompound = lambda shapes: _Shape("compound", len(shapes))
    part_mod.export = lambda objs, path: Path(path).write_text("mock_export\n", encoding="ascii")
    return freecad, part_mod


class EquipmentCatalogTests(unittest.TestCase):
    def test_database_loads_with_mpg01_ctl01_bunker01_attachments_and_fleet(self):
        db = load_equipment_database(DB_PATH)
        self.assertEqual(db["schema"], EQUIPMENT_DATABASE_SCHEMA)
        self.assertFalse(db["provenance"]["ownerSupplied"])
        self.assertFalse(db["provenance"]["physicalValidationPerformed"])
        self.assertGreaterEqual(len(db["tooling_catalog"]), 15)

        eq_ids = {item["equipment_id"] for item in db["equipment"]}
        for required_id in (
            "OCE-CTL-01",
            "OCE-MPG-01",
            "BUNKER-01",
            "OCE-ATT-BUCKET",
            "OCE-ATT-FORKS",
            "OCE-ATT-AUGER",
            "OCE-ATT-GRAPPLE",
            "OCE-ATT-BOXBLADE",
            "OCE-ATT-TRENCHER",
            "OCE-ATT-MULCHER",
            "OCE-EXC-01",
            "OCE-HAUL-01",
            "OCE-COMP-01",
            "OCE-ROVER-01",
            "ACMS-PRINTER-01",
            "ACMS-BATCHER-01",
            "ACMS-CARRIER-01",
            "ACMS-CRAWLER-M2",
            "ACMS-RAIL-ARM-01",
        ):
            self.assertIn(required_id, eq_ids)
        self.assertEqual(len(db["equipment"]), 27)

        printer = next(item for item in db["equipment"] if item["equipment_id"] == "ACMS-PRINTER-01")
        printer_subsystems = {u["subsystem"] for u in printer["part_usages"]}
        self.assertIn("GantryBridge", printer_subsystems)
        self.assertNotIn("Shuttle", printer_subsystems)

        rail_arm = next(item for item in db["equipment"] if item["equipment_id"] == "ACMS-RAIL-ARM-01")
        rail_subsystems = {u["subsystem"] for u in rail_arm["part_usages"]}
        self.assertIn("OverheadTrolley", rail_subsystems)
        self.assertNotIn("Shuttle", rail_subsystems)

        mpg = next(item for item in db["equipment"] if item["equipment_id"] == "OCE-MPG-01")
        app_ids = {app["application_id"] for app in mpg["applications"]}
        self.assertIn("APP-MPG-COMPACT-2L3B", app_ids)
        self.assertIn("APP-MPG-STACKER-2CAR", app_ids)
        self.assertIn("APP-MPG-TOWER-4L2B", app_ids)
        self.assertIn("APP-MPG-ALL-CHAIN-2L3B", app_ids)

        # BUNKER-01 canonical dimensions (4.5 x 3.5 x 2.95 m) and concrete shell segments (18x 1 m^3 discrete segments -> 17.6625 m^3).
        bunker = next(item for item in db["equipment"] if item["equipment_id"] == "BUNKER-01")
        self.assertAlmostEqual(bunker["dimensions_m"]["length_m"], 4.5, places=6)
        self.assertAlmostEqual(bunker["dimensions_m"]["width_m"], 3.5, places=6)
        self.assertAlmostEqual(bunker["dimensions_m"]["height_m"], 2.95, places=6)
        conc_usage = next(u for u in bunker["part_usages"] if u["part_id"] == "PART-RC-SHELL-SEG")
        self.assertEqual(conc_usage["quantity"], 18)

        # Zero raw-material cost inversions: every part's synthetic cost exceeds its raw material commodity cost.
        mats = {m["material_id"]: m for m in db["materials"]}
        for part in db["shared_parts"]:
            raw_cost = sum(
                part["unit_mass_kg"] * comp["mass_fraction"] * mats[comp["material_id"]]["synthetic_cost_usd_per_kg"]
                for comp in part["material_composition"]
            )
            self.assertGreaterEqual(
                part["synthetic_unit_cost_usd"],
                raw_cost * 0.999,
                f"raw-material cost inversion on {part['part_id']}",
            )

    def test_strict_loader_rejects_unknown_keys_bad_refs_duplicates_and_bad_composition(self):
        raw = json.loads(DB_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory(prefix="oce-cat-bad-") as tmp:
            def _assert_rejected(mutated: dict, name: str) -> None:
                p = Path(tmp) / f"{name}.json"
                p.write_text(json.dumps(mutated), encoding="utf-8")
                with self.assertRaises(ConfigError, msg=f"expected rejection for {name}"):
                    load_equipment_database(p)

            bad_part = copy.deepcopy(raw)
            bad_part["equipment"][0]["part_usages"][0]["part_id"] = "PART-DOES-NOT-EXIST"
            _assert_rejected(bad_part, "bad_part")

            bad_mat = copy.deepcopy(raw)
            bad_mat["shared_parts"][0]["material_id"] = "MAT-DOES-NOT-EXIST"
            _assert_rejected(bad_mat, "bad_mat")

            bad_prov = copy.deepcopy(raw)
            bad_prov["provenance"]["physicalValidationPerformed"] = True
            _assert_rejected(bad_prov, "bad_prov")

            bad_bool = copy.deepcopy(raw)
            bad_bool["shared_parts"][0]["unit_mass_kg"] = True
            _assert_rejected(bad_bool, "bad_bool")

            bad_unknown_key = copy.deepcopy(raw)
            bad_unknown_key["unexpectedTopKey"] = 123
            _assert_rejected(bad_unknown_key, "bad_unknown_key")

            bad_tool_ref = copy.deepcopy(raw)
            bad_tool_ref["equipment"][0]["fabrication"]["shop_tooling"].append("TOOL-NONEXISTENT")
            _assert_rejected(bad_tool_ref, "bad_tool_ref")

            bad_comp = copy.deepcopy(raw)
            bad_comp["shared_parts"][0]["material_composition"][0]["mass_fraction"] = 0.5
            _assert_rejected(bad_comp, "bad_comp_sum")

            bad_primary_mat = copy.deepcopy(raw)
            other_mat = next(
                m["material_id"] for m in raw["materials"]
                if m["material_id"] != bad_primary_mat["shared_parts"][0]["material_id"]
            )
            bad_primary_mat["shared_parts"][0]["material_composition"] = [
                {"material_id": other_mat, "mass_fraction": 1.0}
            ]
            _assert_rejected(bad_primary_mat, "bad_primary_mat_not_in_comp")

            bad_axis = copy.deepcopy(raw)
            bad_axis["equipment"][0]["showroom_primitives"][0]["axis"] = "w"
            _assert_rejected(bad_axis, "bad_axis")

            bad_dup_prim = copy.deepcopy(raw)
            p0 = copy.deepcopy(bad_dup_prim["equipment"][0]["showroom_primitives"][0])
            p0["id"] = p0["id"].replace("_", "-")
            bad_dup_prim["equipment"][0]["showroom_primitives"].append(p0)
            _assert_rejected(bad_dup_prim, "bad_sanitized_dup_prim")

            bad_frac_qty = copy.deepcopy(raw)
            discrete_idx = next(
                i for i, u in enumerate(bad_frac_qty["equipment"][0]["part_usages"])
                if u["part_id"] != "PART-RC-SHELL-SEG"
            )
            bad_frac_qty["equipment"][0]["part_usages"][discrete_idx]["quantity"] = 1.5
            _assert_rejected(bad_frac_qty, "bad_frac_qty")

    def test_3d_geometry_integrity_grounding_zero_overlaps_and_shared_part_coverage(self):
        db = load_equipment_database(DB_PATH)
        report = build_equipment_catalog_report(db)

        # Every equipment item and every MPG-01 variant is grounded (min_z == 0.0) and has zero static overlaps.
        for eq in db["equipment"]:
            variants = [None]
            if eq["equipment_id"] == "OCE-MPG-01":
                variants = [app["application_id"] for app in eq["applications"]]
            for app_id in variants:
                prims = resolve_equipment_primitives(eq, app_id)
                aabbs = [(_primitive_aabb(p, 0.0), p) for p in prims]
                min_z = min(box[4] for box, _ in aabbs)
                self.assertAlmostEqual(
                    min_z, 0.0, places=3,
                    msg=f"{eq['equipment_id']} ({app_id}) not grounded: min_z={min_z}",
                )
                for i, (box_a, pa) in enumerate(aabbs):
                    for box_b, pb in aabbs[i + 1 :]:
                        vol = _aabb_overlap_volume(box_a, box_b, eps=1e-3)
                        self.assertEqual(
                            vol, 0.0,
                            f"static overlap in {eq['equipment_id']} ({app_id}): {pa['id']} vs {pb['id']} (vol={vol:.5f})",
                        )

        # Animated keyframes across every equipment entry (all 4 MPG-01 variants and all 5 ACMS-* machines)
        # must stay above ground (min_z >= 0) and have zero vehicle-crushing or structural overlaps.
        animated_checked: list[tuple[str, str | None]] = []
        for eq in db["equipment"]:
            variants = (
                [app["application_id"] for app in eq["applications"]]
                if eq["equipment_id"] == "OCE-MPG-01"
                else [None]
            )
            for app_id in variants:
                prims = resolve_equipment_primitives(eq, app_id)
                if not any(p.get("motion_role") not in (None, "static") for p in prims):
                    continue
                animated_checked.append((eq["equipment_id"], app_id))
                for cyc in (0.0, 0.25, 0.5, 0.75, 1.0):
                    aabbs = [(_primitive_aabb(p, cyc), p) for p in prims]
                    min_z = min(box[4] for box, _ in aabbs)
                    self.assertGreaterEqual(
                        min_z,
                        -1e-3,
                        f"animated underground clip in {eq['equipment_id']} ({app_id}) at cyc={cyc}: min_z={min_z}",
                    )
                    for i, (box_a, pa) in enumerate(aabbs):
                        for box_b, pb in aabbs[i + 1 :]:
                            vol = _aabb_overlap_volume(box_a, box_b, eps=1e-3)
                            self.assertEqual(
                                vol, 0.0,
                                f"animated overlap in {eq['equipment_id']} ({app_id}) at cyc={cyc}: {pa['id']} vs {pb['id']}",
                            )
        self.assertGreaterEqual(len(animated_checked), 11)
        checked_ids = {eid for eid, _ in animated_checked}
        for acms_id in (
            "ACMS-PRINTER-01",
            "ACMS-BATCHER-01",
            "ACMS-CARRIER-01",
            "ACMS-CRAWLER-M2",
            "ACMS-RAIL-ARM-01",
        ):
            self.assertIn(acms_id, checked_ids)
        mpg_checked_variants = {aid for eid, aid in animated_checked if eid == "OCE-MPG-01"}
        self.assertEqual(len(mpg_checked_variants), 4)
        mpg_eq = next(eq for eq in db["equipment"] if eq["equipment_id"] == "OCE-MPG-01")
        mpg_default_ids = {p["id"] for p in mpg_eq["showroom_primitives"]}
        for expected_id in (
            "hpu_iso_fl", "hpu_iso_rr", "hpu_shroud_cap", "hpu_louver_f", "hpu_louver_r",
            "hpu_oil_cooler_core", "hpu_oil_cooler_fan",
            "side_tie_l", "side_tie_r", "side_brace_l_lo", "roof_brace_b0",
            "chock_g1_f", "chock_g1_r", "chock_u1_f", "chock_u1_r",
            "lfp_bess_cab", "lfp_bess_inv", "pv_canopy_b0", "pv_canopy_b1", "pv_canopy_b2",
            "rear_bumper_b1", "rear_bumper_b2", "iv2_safety_relay",
        ):
            self.assertIn(expected_id, mpg_default_ids)
        self.assertGreaterEqual(len(mpg_eq["showroom_primitives"]), 126)
        stk_ids = {p["id"] for p in mpg_eq["variant_overrides"]["stacker_2car"]}
        self.assertIn("stk_hpu_iso_fl", stk_ids)
        self.assertIn("stk_hpu_shroud_cap", stk_ids)
        self.assertIn("stk_hpu_oil_cooler_core", stk_ids)
        self.assertIn("stk_hpu_oil_cooler_fan", stk_ids)
        self.assertIn("stk_chock_u_f", stk_ids)
        self.assertIn("stk_lfp_bess_cab", stk_ids)
        self.assertIn("stk_lfp_bess_inv", stk_ids)
        self.assertIn("stk_pv_canopy", stk_ids)
        self.assertIn("stk_iv2_safety_relay", stk_ids)
        self.assertGreaterEqual(len(mpg_eq["variant_overrides"]["stacker_2car"]), 50)
        twr_ids = {p["id"] for p in mpg_eq["variant_overrides"]["tower_4l2b"]}
        self.assertIn("twr_side_tie_l1", twr_ids)
        self.assertIn("twr_side_brc_l", twr_ids)
        self.assertIn("twr_roof_brc_0", twr_ids)
        self.assertIn("twr_lfp_bess_cab", twr_ids)
        self.assertIn("twr_lfp_bess_inv", twr_ids)
        self.assertIn("twr_iv2_safety_relay", twr_ids)
        self.assertGreaterEqual(len(mpg_eq["variant_overrides"]["tower_4l2b"]), 92)
        ac_ids = {p["id"] for p in mpg_eq["variant_overrides"]["all_chain_2l3b"]}
        self.assertIn("ac_side_tie_l", ac_ids)
        self.assertIn("ac_roof_brace_b0", ac_ids)
        self.assertIn("ac_lfp_bess_cab", ac_ids)
        self.assertIn("ac_lfp_bess_inv", ac_ids)
        self.assertIn("ac_iv2_safety_relay", ac_ids)
        self.assertGreaterEqual(len(mpg_eq["variant_overrides"]["all_chain_2l3b"]), 84)

        # Every multi-equipment shared part is referenced in at least one equipment item's primitives or pad fallback,
        # and every primitive-referenced shared part actually exists in shared_parts.
        part_ids = {p["part_id"] for p in db["shared_parts"]}
        prim_mapped_parts: set[str] = set()
        for eq in db["equipment"]:
            for p in resolve_equipment_primitives(eq):
                if p.get("part_id"):
                    self.assertIn(p["part_id"], part_ids)
                    prim_mapped_parts.add(p["part_id"])
        multi_eq_parts = {
            row["part_id"] for row in report["interchangeability_matrix"]["shared_parts_index"]
        }
        self.assertGreaterEqual(len(multi_eq_parts), 15)
        self.assertEqual(multi_eq_parts, multi_eq_parts & prim_mapped_parts, "all multi-equipment parts must have 3D geometry")

    def test_catalog_report_variant_deltas_interchangeability_and_kit_consolidation(self):
        db = load_equipment_database(DB_PATH)
        report = build_equipment_catalog_report(db)

        self.assertEqual(report["schema"], EQUIPMENT_CATALOG_REPORT_SCHEMA)
        self.assertEqual(report["status"], "SIMULATED_UNREVIEWED")
        self.assertTrue(report["simulation_only"])
        self.assertFalse(report["physical_validation_performed"])
        self.assertFalse(report["fabrication_release"])
        self.assertFalse(report["quotes_obtained"])
        self.assertFalse(report["commercial_distribution_in_scope"])

        # Deterministic pure-ASCII JSON and zero false owner attribution.
        serialized = catalog_report_json(report)
        self.assertTrue(serialized.isascii())
        self.assertFalse(_false_owner_attribution(serialized))
        self.assertEqual(serialized, catalog_report_json(build_equipment_catalog_report(db)))

        # Verify OCE-MPG-01 base shop hours (including 2:1 lift-chain & sheave kits) and variant BOM deltas.
        by_id = {row["equipment_id"]: row for row in report["equipment_summaries"]}
        mpg = by_id["OCE-MPG-01"]
        self.assertGreater(mpg["total_fab_hours"] + mpg["total_assembly_hours"], 370.0)
        self.assertGreater(mpg["interchangeability_ratio"], 0.4)
        self.assertIn("fabrication_cut_list", mpg)
        self.assertIn("assembly_schedule_dag", mpg)
        self.assertIn("preventive_wear_schedule", mpg)
        self.assertEqual(len(mpg["assembly_schedule_dag"]["crew_calendar_days"]), 4)
        self.assertGreater(mpg["preventive_wear_schedule"]["horizons"]["10_yr"]["replacement_units"], 0)
        self.assertIn("engineering_planners", report)
        self.assertGreater(report["engineering_planners"]["catalog_fabrication_cut_list"]["total_gross_stock_mass_kg"], 0.0)
        evals = {a["application_id"]: a for a in mpg["application_evaluations"]}
        self.assertEqual(evals["APP-MPG-ALL-CHAIN-2L3B"]["hydraulic_part_count"], 0)
        self.assertEqual(evals["APP-MPG-TOWER-4L2B"]["hydraulic_part_count"], 0)
        self.assertEqual(evals["APP-MPG-STACKER-2CAR"]["shuttle_part_count"], 0)
        self.assertGreater(evals["APP-MPG-COMPACT-2L3B"]["hydraulic_part_count"], 0)
        self.assertGreater(evals["APP-MPG-COMPACT-2L3B"]["shuttle_part_count"], 0)
        # Verify APP-MPG-TOWER-4L2B has 24 latches, 4 counterweights, 2x 5.5 kW hoists, and 90.93 s timing.
        tower_q = evals["APP-MPG-TOWER-4L2B"]["resolved_part_quantities"]
        self.assertEqual(tower_q["PART-LATCH-MECH-DROP"], 24)
        self.assertEqual(tower_q["PART-CW-STEEL-BALLAST"], 4)
        self.assertEqual(tower_q["PART-ELC-MOTOR-5KW"], 2)
        self.assertAlmostEqual(evals["APP-MPG-TOWER-4L2B"]["cycle_time_s"], 90.93, places=2)
        # Verify APP-MPG-ALL-CHAIN-2L3B sizes 3x 5.5 kW hoists cleanly under LiftSubsystem (not Shuttle).
        all_chain_roles = {r["part_id"]: r["subsystem"] for r in evals["APP-MPG-ALL-CHAIN-2L3B"]["resolved_parts"]}
        self.assertEqual(all_chain_roles["PART-ELC-MOTOR-5KW"], "VerticalHoist")
        self.assertEqual(all_chain_roles["PART-ELC-MOTOR-2KW"], "Shuttle")
        self.assertEqual(all_chain_roles["PART-CHAIN-80-DRIVE"], "VerticalHoist")
        # Duplicate kit specs must coalesce without inflating SKU savings.
        dup_a = plan_equipment_kit(db, [parse_kit_spec("OCE-MPG-01"), parse_kit_spec("OCE-MPG-01")])
        dup_b = plan_equipment_kit(db, [parse_kit_spec("OCE-MPG-01*2")])
        self.assertEqual(dup_a["summary"]["sku_reuse_reduction_count"], 0)
        self.assertEqual(dup_a["summary"], dup_b["summary"])
        self.assertGreaterEqual(dup_a["summary"]["connected_tooling_power_kw"], dup_a["summary"]["peak_concurrent_tooling_power_kw"])
        # Tall structures occupy rear (+Y) row in collective showroom layout.
        pl_by_id = {p["equipment_id"]: p for p in report["showroom_layout"]["placements"]}
        self.assertGreater(pl_by_id["OCE-MPG-01"]["pad_center_m"][1], pl_by_id["OCE-CTL-01"]["pad_center_m"][1])
        self.assertGreater(pl_by_id["BUNKER-01"]["pad_center_m"][1], pl_by_id["OCE-ATT-BUCKET"]["pad_center_m"][1])
        # Non-shuttle equipment (e.g. trencher/compactor) must never miscount drive chains/motors as shuttle parts.
        for eq_sum in report["equipment_summaries"]:
            if eq_sum["equipment_id"] != "OCE-MPG-01":
                for app_e in eq_sum["application_evaluations"]:
                    self.assertEqual(app_e["shuttle_part_count"], 0, f"{eq_sum['equipment_id']}/{app_e['application_id']}")
        # Kit BOM mass/cost matches kit summary across every catalog application.
        for eq in db["equipment"]:
            for app in eq["applications"]:
                kp = plan_equipment_kit(db, [(eq["equipment_id"], app["application_id"], 1)])
                bom_mass = round(sum(r["line_mass_kg"] for r in kp["consolidated_bom"]), 2)
                bom_cost = round(sum(r["line_synthetic_cost_usd"] for r in kp["consolidated_bom"]), 2)
                self.assertAlmostEqual(kp["summary"]["total_mass_kg"], bom_mass, places=1)
                self.assertAlmostEqual(kp["summary"]["total_synthetic_cost_usd"], bom_cost, places=1)
        # Selecting 2 variants of the same equipment accurately reports shared parts within the kit.
        two_var_kit = plan_equipment_kit(
            db,
            [parse_kit_spec("OCE-MPG-01:APP-MPG-COMPACT-2L3B"), parse_kit_spec("OCE-MPG-01:APP-MPG-STACKER-2CAR")],
        )
        self.assertGreater(two_var_kit["summary"]["shared_part_skus_within_kit"], 0)
        self.assertEqual(
            two_var_kit["summary"]["shared_part_skus_within_kit"],
            two_var_kit["summary"]["sku_reuse_reduction_count"],
        )

        # Verify CTL-01 and MPG-01 share real interchangeable parts.
        pair_map = {
            (pair["left_equipment_id"], pair["right_equipment_id"]): pair
            for pair in report["interchangeability_matrix"]["equipment_overlap_pairs"]
        }
        ctl_mpg = pair_map.get(("OCE-CTL-01", "OCE-MPG-01")) or pair_map.get(("OCE-MPG-01", "OCE-CTL-01"))
        self.assertIsNotNone(ctl_mpg)
        assert ctl_mpg is not None
        self.assertGreaterEqual(ctl_mpg["shared_part_count"], 5)
        self.assertIn("PART-HYD-PUMP-10KW", ctl_mpg["shared_part_ids"])
        self.assertIn("PART-SAF-ESTOP-CHAIN", ctl_mpg["shared_part_ids"])

        # Verify collective showroom layout wraps cleanly into multiple rows, stays bounded,
        # places ACMS-CARRIER-01 / ACMS-CRAWLER-M2 under mobile_autonomous_platform with <=150 kg M2 mass,
        # and has zero 2D AABB footprint overlaps (using pad_center_m!).
        placements = report["showroom_layout"]["placements"]
        self.assertEqual(len(placements), len(db["equipment"]))
        distinct_rows = sorted({round(p["pad_center_m"][1], 2) for p in placements})
        self.assertGreaterEqual(len(distinct_rows), 3)
        self.assertLessEqual(report["showroom_layout"]["floor_span_x_m"], 32.0)
        self.assertLessEqual(report["showroom_layout"]["floor_span_y_m"], 34.0)
        eq_by_id = {e["equipment_id"]: e for e in db["equipment"]}
        self.assertEqual(eq_by_id["ACMS-CARRIER-01"]["category"], "mobile_autonomous_platform")
        self.assertEqual(eq_by_id["ACMS-CRAWLER-M2"]["category"], "mobile_autonomous_platform")
        self.assertEqual(pl_by_id["ACMS-CARRIER-01"]["zone"], "mobile_platforms_and_fleet")
        self.assertEqual(pl_by_id["ACMS-CRAWLER-M2"]["zone"], "mobile_platforms_and_fleet")
        self.assertLessEqual(by_id["ACMS-CRAWLER-M2"]["total_part_mass_kg"], 150.0)
        self.assertNotIn(
            "PART-BAT-LFP-PACK",
            {u["part_id"] for u in eq_by_id["ACMS-CRAWLER-M2"]["part_usages"]},
        )
        for i, a in enumerate(placements):
            ac = a["pad_center_m"]
            ax0, ax1 = ac[0] - a["footprint_x_m"] / 2.0, ac[0] + a["footprint_x_m"] / 2.0
            ay0, ay1 = ac[1] - a["footprint_y_m"] / 2.0, ac[1] + a["footprint_y_m"] / 2.0
            for b in placements[i + 1 :]:
                bc = b["pad_center_m"]
                bx0, bx1 = bc[0] - b["footprint_x_m"] / 2.0, bc[0] + b["footprint_x_m"] / 2.0
                by0, by1 = bc[1] - b["footprint_y_m"] / 2.0, bc[1] + b["footprint_y_m"] / 2.0
                self.assertFalse(
                    ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0,
                    f"collective showroom overlap between {a['equipment_id']} and {b['equipment_id']}",
                )

        # Verify Multi-Equipment Fleet / Kit Consolidation Planner (including ACMS-* machines).
        acms_kit = plan_equipment_kit(db, [parse_kit_spec("ACMS-PRINTER-01*1"), parse_kit_spec("ACMS-CRAWLER-M2*2")])
        self.assertEqual(len(acms_kit["selections"]), 2)
        self.assertGreater(acms_kit["summary"]["total_mass_kg"], 1000.0)
        self.assertGreater(acms_kit["summary"]["shared_part_skus_within_kit"], 0)
        with tempfile.TemporaryDirectory(prefix="oce-acms-showroom-") as acms_tmp:
            acms_exp = export_showroom_bundle(db, Path(acms_tmp), equipment_id="ACMS-PRINTER-01")
            self.assertEqual(acms_exp["mode"], "individual")
            self.assertEqual(acms_exp["included_equipment_ids"], ["ACMS-PRINTER-01"])
            self.assertEqual(len(acms_exp["artifacts"]), 15)
            self.assertTrue((Path(acms_tmp) / "showroom.gltf").is_file())
        sel_a = parse_kit_spec("OCE-CTL-01*1")
        sel_b = parse_kit_spec("OCE-MPG-01:APP-MPG-COMPACT-2L3B*2")
        sel_c = parse_kit_spec("OCE-ATT-BUCKET")
        self.assertEqual(sel_a, ("OCE-CTL-01", None, 1))
        self.assertEqual(sel_b, ("OCE-MPG-01", "APP-MPG-COMPACT-2L3B", 2))
        self.assertEqual(sel_c, ("OCE-ATT-BUCKET", None, 1))
        kit = plan_equipment_kit(db, [sel_a, sel_b, sel_c])
        self.assertEqual(len(kit["selections"]), 3)
        ksum = kit["summary"]
        self.assertGreater(ksum["sku_reuse_reduction_count"], 0)
        self.assertGreater(ksum["shared_part_skus_within_kit"], 0)
        self.assertGreater(ksum["total_mass_kg"], 5000.0)
        self.assertGreater(ksum["total_synthetic_cost_usd"], 20000.0)
        self.assertGreater(len(kit["unified_shop_tooling"]), 5)

        with self.assertRaises(ConfigError):
            parse_kit_spec("OCE-CTL-01*0")
        with self.assertRaises(ConfigError):
            parse_kit_spec("OCE-CTL-01*notanint")
        with self.assertRaises(ConfigError):
            plan_equipment_kit(db, [("OCE-UNKNOWN-99", None, 1)])

    def test_variant_resolution_changes_mpg01_geometry_across_applications(self):
        db = load_equipment_database(DB_PATH)
        mpg = next(item for item in db["equipment"] if item["equipment_id"] == "OCE-MPG-01")
        prims_compact = resolve_equipment_primitives(mpg, "APP-MPG-COMPACT-2L3B")
        prims_stacker = resolve_equipment_primitives(mpg, "APP-MPG-STACKER-2CAR")
        prims_tower = resolve_equipment_primitives(mpg, "APP-MPG-TOWER-4L2B")
        self.assertNotEqual(len(prims_compact), len(prims_stacker))
        max_z_compact = max(_primitive_aabb(p)[5] for p in prims_compact)
        max_z_tower = max(_primitive_aabb(p)[5] for p in prims_tower)
        self.assertGreater(max_z_tower, max_z_compact + 2.0)

    def test_showroom_export_15_artifacts_mesh_gltf_blender_freecad_godot_cam_and_symlinks(self):
        db = load_equipment_database(DB_PATH)
        with tempfile.TemporaryDirectory(prefix="oce-showroom-export-") as tmp:
            dir_a = Path(tmp) / "collective-a"
            dir_b = Path(tmp) / "collective-b"
            manifest_a = export_showroom_bundle(db, dir_a)
            manifest_b = export_showroom_bundle(db, dir_b)
            self.assertEqual(manifest_a, manifest_b)
            self.assertEqual(manifest_a["schema"], SHOWROOM_EXPORT_SCHEMA)
            self.assertEqual(manifest_a["mode"], "collective")
            self.assertEqual(len(manifest_a["included_equipment_ids"]), len(db["equipment"]))
            self.assertEqual(len(SHOWROOM_ARTIFACT_FILENAMES), 15)
            self.assertEqual(len(manifest_a["artifacts"]), 15)

            for filename in SHOWROOM_ARTIFACT_FILENAMES:
                pa = dir_a / filename
                pb = dir_b / filename
                self.assertTrue(pa.is_file(), f"missing artifact {filename}")
                self.assertEqual(pa.read_bytes(), pb.read_bytes(), f"non-deterministic {filename}")

            # 1. Wavefront OBJ: watertight, manifold, outward-wound mesh check via fabrication_readiness.
            obj_text = (dir_a / "showroom.obj").read_text(encoding="ascii")
            self.assertIn("mtllib showroom.mtl\n", obj_text)
            self.assertIn("o OCE_MPG_01", obj_text)
            self.assertIn("o OCE_CTL_01", obj_text)
            mesh_metrics = _analyze_wavefront_obj(obj_text)
            self.assertIs(mesh_metrics["watertight"], True)
            self.assertIs(mesh_metrics["manifold"], True)
            self.assertIs(mesh_metrics["outward_wound"], True)
            self.assertEqual(mesh_metrics["boundary_edge_count"], 0)
            self.assertEqual(mesh_metrics["non_manifold_edge_count"], 0)
            self.assertGreater(mesh_metrics["signed_volume_m3"], 50.0)

            # 2. Car-free ASCII STL + 4 real Kiri:Moto CAM/flat-pattern files + manifest.
            stl_text = (dir_a / "showroom.stl").read_text(encoding="ascii")
            self.assertTrue(stl_text.startswith("solid OCE_3D_Showroom\n"))
            self.assertTrue(stl_text.rstrip().endswith("endsolid OCE_3D_Showroom"))
            self.assertEqual(stl_text.count("facet normal "), stl_text.count("endfacet"))
            self.assertGreater(stl_text.count("facet normal "), 1000)

            mockup_stl = (dir_a / "cam_scale_mockup_mm.stl").read_text(encoding="ascii")
            self.assertTrue(mockup_stl.startswith("solid OCE_CAM_Scale_Mockup_mm\n"))
            self.assertTrue(mockup_stl.rstrip().endswith("endsolid OCE_CAM_Scale_Mockup_mm"))
            uhmwpe_stl = (dir_a / "cam_uhmwpe_guide_rail_mm.stl").read_text(encoding="ascii")
            self.assertTrue(uhmwpe_stl.startswith("solid OCE_CAM_UHMWPE_Guide_Rail_mm\n"))
            self.assertEqual(uhmwpe_stl.count("facet normal "), 20)
            plates_svg = (dir_a / "cam_plate_flat_patterns.svg").read_text(encoding="ascii")
            ET.fromstring(plates_svg)
            self.assertNotIn("http://", plates_svg)
            self.assertNotIn("https://", plates_svg)
            self.assertIn("PLT-BASEPLATE-STD", plates_svg)
            plates_dxf = (dir_a / "cam_plate_flat_patterns.dxf").read_text(encoding="ascii")
            self.assertIn("$INSUNITS", plates_dxf)
            self.assertIn("CUT_OUTER", plates_dxf)
            self.assertIn("CUT_HOLES", plates_dxf)
            self.assertTrue(plates_dxf.rstrip().endswith("EOF"))

            kiri = json.loads((dir_a / "kirimoto_cam_manifest.json").read_text(encoding="ascii"))
            self.assertIs(kiri["fabrication_release"], False)
            self.assertIs(kiri["physical_validation_performed"], False)
            self.assertIs(kiri["stl_excludes_reference_vehicles"], True)
            self.assertEqual(len(kiri["cam_artifacts"]), 4)
            self.assertGreaterEqual(len(kiri["equipment_cam_profiles"]), 27)

            # 3. glTF 2.0 with embedded base64 binary buffer, linear PBR materials, Showroom_Floor_Pad, closed-loop & wheel animations.
            gltf = json.loads((dir_a / "showroom.gltf").read_text(encoding="ascii"))
            self.assertEqual(gltf["asset"]["version"], "2.0")
            self.assertEqual(len(gltf["buffers"]), 1)
            uri = gltf["buffers"][0]["uri"]
            self.assertTrue(uri.startswith("data:application/octet-stream;base64,"))
            buf_bytes = base64.b64decode(uri.split(",", 1)[1])
            self.assertEqual(len(buf_bytes), gltf["buffers"][0]["byteLength"])
            self.assertGreaterEqual(len(gltf["meshes"]), 50)
            self.assertGreaterEqual(len(gltf["materials"]), 10)
            self.assertTrue(any(n["name"] == "Showroom_Floor_Pad" for n in gltf["nodes"]))
            # Verify linear PBR conversion (#cbd5e1 -> sRGB ~0.796 -> linear ~0.597 < 0.70).
            floor_mat = next(m for m in gltf["materials"] if m["name"] == "mat_cbd5e1_op")
            self.assertLess(floor_mat["pbrMetallicRoughness"]["baseColorFactor"][0], 0.70)
            anims = gltf.get("animations", [])
            self.assertTrue(any(a["name"] == "puzzle_retrieval_cycle" for a in anims))
            paths = {ch["target"]["path"] for ch in anims[0]["channels"]}
            self.assertIn("translation", paths)
            self.assertIn("rotation", paths)

            # 4. OpenSCAD balanced delimiters & rotation transforms.
            scad_text = (dir_a / "showroom.scad").read_text(encoding="ascii")
            for op, cl in (("{", "}"), ("(", ")"), ("[", "]")):
                self.assertEqual(scad_text.count(op), scad_text.count(cl))
            self.assertIn("rotate(", scad_text)

            # 5. Execute showroom_blender.py in-memory with mocked bpy + OCE_BLENDER_OUTPUT.
            blender_src = (dir_a / "showroom_blender.py").read_text(encoding="ascii")
            mock_bpy = _make_mock_bpy()
            old_bpy = sys.modules.get("bpy")
            old_bl_out = os.environ.get("OCE_BLENDER_OUTPUT")
            blend_target = str(Path(tmp) / "test_out.blend")
            os.environ["OCE_BLENDER_OUTPUT"] = blend_target
            sys.modules["bpy"] = mock_bpy
            bl_out = io.StringIO()
            try:
                with contextlib.redirect_stdout(bl_out):
                    exec(compile(blender_src, "showroom_blender.py", "exec"), {"__name__": "__main__"})
            finally:
                if old_bl_out is None:
                    os.environ.pop("OCE_BLENDER_OUTPUT", None)
                else:
                    os.environ["OCE_BLENDER_OUTPUT"] = old_bl_out
                if old_bpy is None:
                    sys.modules.pop("bpy", None)
                else:
                    sys.modules["bpy"] = old_bpy
            self.assertIn("OCE_BLENDER_SHOWROOM_OK", bl_out.getvalue())
            self.assertNotIn("Cube", mock_bpy.data.objects.items)
            self.assertNotIn("Cube", mock_bpy.data.meshes.items)
            self.assertNotIn("Material", mock_bpy.data.materials.items)
            self.assertEqual(len(mock_bpy.data.collections.items), 27)
            self.assertEqual(len(mock_bpy._saved_paths), 1)
            tr_mats = [m for k, m in mock_bpy.data.materials.items.items() if k.endswith("_tr")]
            self.assertTrue(tr_mats and all(m.blend_method == "BLEND" for m in tr_mats))
            kf_objs = [o for o in mock_bpy.data.objects.items.values() if getattr(o, "keyframes", [])]
            self.assertGreater(len(kf_objs), 0)

            # 6. Execute showroom_freecad.py in-memory with mocked FreeCAD/Part/Import/Mesh + STEP/STL hooks (GuiUp=False and True).
            freecad_src = (dir_a / "showroom_freecad.py").read_text(encoding="ascii")
            step_target = Path(tmp) / "fc_out.step"
            stl_target = Path(tmp) / "fc_out.stl"
            exported_step_objs: list[object] = []
            exported_stl_objs: list[object] = []
            mock_import = types.ModuleType("Import")

            def _mock_import_export(objs, path):
                exported_step_objs.extend(objs)
                Path(path).write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="ascii")

            mock_import.export = _mock_import_export
            mock_mesh = types.ModuleType("Mesh")

            def _mock_mesh_export(objs, path):
                exported_stl_objs.extend(objs)
                Path(path).write_text("solid fc\nendsolid fc\n", encoding="ascii")

            mock_mesh.export = _mock_mesh_export
            for gui_up, mod_name_exec in ((False, "showroom_freecad"), (True, "__main__")):
                mock_fc, mock_part = _make_mock_freecad(gui_up=gui_up)
                old_mods = {
                    k: sys.modules.get(k)
                    for k in ("FreeCAD", "Part", "Import", "Mesh")
                }
                old_step = os.environ.get("OCE_FREECAD_STEP_OUT")
                old_stl = os.environ.get("OCE_FREECAD_STL_OUT")
                old_no_auto = os.environ.get("OCE_FREECAD_NO_AUTO")
                sys.modules["FreeCAD"] = mock_fc
                sys.modules["Part"] = mock_part
                sys.modules["Import"] = mock_import
                sys.modules["Mesh"] = mock_mesh
                if not gui_up:
                    os.environ["OCE_FREECAD_STEP_OUT"] = str(step_target)
                    os.environ["OCE_FREECAD_STL_OUT"] = str(stl_target)
                else:
                    os.environ.pop("OCE_FREECAD_STEP_OUT", None)
                    os.environ.pop("OCE_FREECAD_STL_OUT", None)
                os.environ.pop("OCE_FREECAD_NO_AUTO", None)
                fc_out = io.StringIO()
                try:
                    with contextlib.redirect_stdout(fc_out):
                        exec(compile(freecad_src, "showroom_freecad.py", "exec"), {"__name__": mod_name_exec})
                finally:
                    for k_env, v_prev in (
                        ("OCE_FREECAD_STEP_OUT", old_step),
                        ("OCE_FREECAD_STL_OUT", old_stl),
                        ("OCE_FREECAD_NO_AUTO", old_no_auto),
                    ):
                        if v_prev is None:
                            os.environ.pop(k_env, None)
                        else:
                            os.environ[k_env] = v_prev
                    for mod_name, prev in old_mods.items():
                        if prev is None:
                            sys.modules.pop(mod_name, None)
                        else:
                            sys.modules[mod_name] = prev
                self.assertIn("OCE_FREECAD_SHOWROOM_OK", fc_out.getvalue())
            # Verify OCE_FREECAD_NO_AUTO=1 suppresses automatic execution when imported by module name.
            old_no_auto = os.environ.get("OCE_FREECAD_NO_AUTO")
            os.environ["OCE_FREECAD_NO_AUTO"] = "1"
            fc_no_auto_out = io.StringIO()
            try:
                with contextlib.redirect_stdout(fc_no_auto_out):
                    exec(compile(freecad_src, "showroom_freecad.py", "exec"), {"__name__": "showroom_freecad"})
            finally:
                if old_no_auto is None:
                    os.environ.pop("OCE_FREECAD_NO_AUTO", None)
                else:
                    os.environ["OCE_FREECAD_NO_AUTO"] = old_no_auto
            self.assertEqual(fc_no_auto_out.getvalue(), "")
            self.assertTrue(step_target.is_file())
            self.assertTrue(stl_target.is_file())
            self.assertEqual(len(exported_step_objs), len(db["equipment"]))
            self.assertEqual(len(exported_stl_objs), len(db["equipment"]))
            self.assertTrue(all(getattr(obj, "TypeId", None) == "App::Part" for obj in exported_step_objs))
            self.assertTrue(all(getattr(obj, "TypeId", None) == "App::Part" for obj in exported_stl_objs))
            self.assertIn("Import.export(export_groups", freecad_src)
            self.assertIn("Mesh.export(export_groups", freecad_src)
            self.assertIn("addProperty('App::PropertyString', 'PartId'", freecad_src)

            # 7. Playable Godot 4 scene + HUD camera script (car colliders excluded, non-compounding KEY_4, vehicle toggle).
            godot_text = (dir_a / "showroom_godot.tscn").read_text(encoding="ascii")
            self.assertIn("[gd_scene load_steps=", godot_text)
            self.assertIn("WorldEnvironment", godot_text)
            self.assertIn("ProceduralSkyMaterial", godot_text)
            self.assertIn("StaticBody3D", godot_text)
            self.assertIn("CollisionShape3D", godot_text)
            self.assertIn('metadata/part_id = "PART-', godot_text)
            self.assertIn('name="OCE_MPG_01"', godot_text)
            self.assertIn('name="OCE_CTL_01"', godot_text)
            self.assertIn('path="res://showroom_camera.gd"', godot_text)
            self.assertNotIn('name="car_g1_b_body"', godot_text)

            proj_text = (dir_a / "project.godot").read_text(encoding="ascii")
            self.assertIn("config_version=5", proj_text)
            self.assertIn('run/main_scene="res://showroom_godot.tscn"', proj_text)

            cam_gd = (dir_a / "showroom_camera.gd").read_text(encoding="ascii")
            self.assertIn("extends Camera3D", cam_gd)
            self.assertIn("CanvasLayer", cam_gd)
            self.assertIn("func _unhandled_input", cam_gd)
            self.assertIn("intersect_ray", cam_gd)
            self.assertIn("explode", cam_gd)
            self.assertIn("part_id", cam_gd)
            self.assertIn("default_distance * 1.15", cam_gd)
            self.assertIn("_toggle_vehicles", cam_gd)

            # 8. Individual mode with explicit application variant.
            indiv_dir = Path(tmp) / "individual-mpg-tower"
            indiv_manifest = export_showroom_bundle(
                db, indiv_dir, equipment_id="OCE-MPG-01", application_id="APP-MPG-TOWER-4L2B"
            )
            self.assertEqual(indiv_manifest["mode"], "individual")
            self.assertEqual(indiv_manifest["included_equipment_ids"], ["OCE-MPG-01"])
            self.assertEqual(indiv_manifest["application_id"], "APP-MPG-TOWER-4L2B")
            indiv_godot = (indiv_dir / "showroom_godot.tscn").read_text(encoding="ascii")
            self.assertIn('name="OCE_MPG_01"', indiv_godot)
            self.assertNotIn('name="OCE_CTL_01"', indiv_godot)

            # 9. Invalid equipment_id and symlink target directory both fail closed.
            with self.assertRaises(ConfigError):
                export_showroom_bundle(db, Path(tmp) / "bad", equipment_id="OCE-UNKNOWN-99")
            link_dir = Path(tmp) / "symlink-out"
            os.symlink(indiv_dir, link_dir)
            with self.assertRaises(OSError):
                export_showroom_bundle(db, link_dir)
            err_link = io.StringIO()
            with contextlib.redirect_stderr(err_link):
                rc_link = cli.main(["showroom-export", "--output-dir", str(link_dir)])
            self.assertEqual(rc_link, 2)
            self.assertIn("symlink", err_link.getvalue())

    def test_cli_catalog_kit_showroom_export_and_strict_schemas(self):
        db_schema = json.loads((ROOT / "schemas/equipment-database.schema.json").read_text(encoding="utf-8"))
        rep_schema = json.loads((ROOT / "schemas/equipment-catalog-report.schema.json").read_text(encoding="utf-8"))
        sr_schema = json.loads((ROOT / "schemas/showroom-export-result.schema.json").read_text(encoding="utf-8"))
        km_schema = json.loads((ROOT / "schemas/kirimoto-cam-manifest.schema.json").read_text(encoding="utf-8"))
        self.assertIs(db_schema.get("additionalProperties"), False)
        self.assertIs(rep_schema.get("additionalProperties"), False)
        self.assertIs(sr_schema.get("additionalProperties"), False)
        self.assertIs(km_schema.get("additionalProperties"), False)

        with tempfile.TemporaryDirectory(prefix="oce-cli-catalog-") as tmp:
            cat_dir = Path(tmp) / "catalog"
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = cli.main(["catalog", "--output-dir", str(cat_dir), "--json"])
            self.assertEqual(rc, 0, err_buf.getvalue())
            cat_doc = json.loads(out_buf.getvalue())
            self.assertEqual(cat_doc["schema"], EQUIPMENT_CATALOG_REPORT_SCHEMA)
            self.assertEqual((cat_dir / "result.json").read_text(encoding="ascii"), out_buf.getvalue())
            self.assertEqual(set(rep_schema["required"]), set(cat_doc))
            self.assertTrue(set(cat_doc).issubset(set(rep_schema["properties"])))

            # With --kit, kit_consolidation_plan is populated so all schema properties are present.
            kit_dir = Path(tmp) / "catalog-kit"
            out_kit, err_kit = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out_kit), contextlib.redirect_stderr(err_kit):
                rc_kit = cli.main([
                    "catalog",
                    "--kit", "OCE-CTL-01*1", "OCE-MPG-01:APP-MPG-COMPACT-2L3B*2",
                    "--output-dir", str(kit_dir),
                    "--json",
                ])
            self.assertEqual(rc_kit, 0, err_kit.getvalue())
            kit_doc = json.loads(out_kit.getvalue())
            self.assertEqual(set(rep_schema["properties"]), set(kit_doc))
            self.assertIn("kit_consolidation_plan", kit_doc)
            self.assertGreater(kit_doc["kit_consolidation_plan"]["summary"]["shared_part_skus_within_kit"], 0)

            sr_dir = Path(tmp) / "showroom-mpg"
            out2, err2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                rc2 = cli.main([
                    "showroom-export",
                    "--equipment", "OCE-MPG-01",
                    "--application", "APP-MPG-TOWER-4L2B",
                    "--output-dir", str(sr_dir),
                    "--json",
                ])
            self.assertEqual(rc2, 0, err2.getvalue())
            sr_doc = json.loads(out2.getvalue())
            self.assertEqual(sr_doc["schema"], SHOWROOM_EXPORT_SCHEMA)
            self.assertEqual(set(sr_schema["required"]), set(sr_doc))
            self.assertEqual(sr_doc["mode"], "individual")
            self.assertEqual(sr_doc["included_equipment_ids"], ["OCE-MPG-01"])
            self.assertEqual(len(sr_doc["artifacts"]), 15)
            for fname in SHOWROOM_ARTIFACT_FILENAMES:
                self.assertTrue((sr_dir / fname).is_file(), fname)
            km_doc = json.loads((sr_dir / "kirimoto_cam_manifest.json").read_text(encoding="ascii"))
            self.assertEqual(set(km_schema["required"]), set(km_doc))

    def test_equipment_database_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/equipment-database.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads(DB_PATH.read_text(encoding="utf-8"))
        validator.validate(doc)

        bad_extra = copy.deepcopy(doc)
        bad_extra["unexpectedTopKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_nested_extra = copy.deepcopy(doc)
        bad_nested_extra["equipment"][0]["unexpectedField"] = "invalid"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_nested_extra)

        bad_prov = copy.deepcopy(doc)
        bad_prov["provenance"]["physicalValidationPerformed"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_prov)

        bad_shape = copy.deepcopy(doc)
        bad_shape["equipment"][0]["showroom_primitives"][0]["shape"] = "sphere"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_shape)

    def test_equipment_catalog_report_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/equipment-catalog-report.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)

        db = load_equipment_database(DB_PATH)
        plain_doc = json.loads(catalog_report_json(build_equipment_catalog_report(db)))
        validator.validate(plain_doc)

        with tempfile.TemporaryDirectory(prefix="oce-cat-schema-kit-") as tmp:
            out_kit, err_kit = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out_kit), contextlib.redirect_stderr(err_kit):
                rc = cli.main([
                    "catalog",
                    "--kit", "OCE-CTL-01*1", "OCE-MPG-01:APP-MPG-COMPACT-2L3B*2",
                    "--output-dir", str(Path(tmp) / "kit"),
                    "--json",
                ])
            self.assertEqual(rc, 0, err_kit.getvalue())
            kit_doc = json.loads(out_kit.getvalue())
        validator.validate(kit_doc)

        bad_extra = copy.deepcopy(plain_doc)
        bad_extra["unexpectedKey"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_kit_extra = copy.deepcopy(kit_doc)
        bad_kit_extra["kit_consolidation_plan"]["unexpectedKey"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_kit_extra)

        bad_release = copy.deepcopy(plain_doc)
        bad_release["fabrication_release"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_release)

    def test_showroom_export_result_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/showroom-export-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)

        db = load_equipment_database(DB_PATH)
        with tempfile.TemporaryDirectory(prefix="oce-sr-schema-") as tmp:
            col_manifest = export_showroom_bundle(db, Path(tmp) / "collective")
            indiv_manifest = export_showroom_bundle(
                db,
                Path(tmp) / "individual",
                equipment_id="OCE-MPG-01",
                application_id="APP-MPG-TOWER-4L2B",
            )
        validator.validate(col_manifest)
        validator.validate(indiv_manifest)

        bad_extra = copy.deepcopy(col_manifest)
        bad_extra["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_art_extra = copy.deepcopy(col_manifest)
        bad_art_extra["artifacts"][0]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_art_extra)

        bad_exec = copy.deepcopy(col_manifest)
        bad_exec["external_tool_execution_performed"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_exec)

        bad_sha = copy.deepcopy(col_manifest)
        bad_sha["artifacts"][0]["sha256"] = "not-a-sha256"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_sha)

    def test_kirimoto_cam_manifest_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/kirimoto-cam-manifest.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)

        db = load_equipment_database(DB_PATH)
        with tempfile.TemporaryDirectory(prefix="oce-km-schema-") as tmp:
            col_dir = Path(tmp) / "collective"
            indiv_dir = Path(tmp) / "individual"
            export_showroom_bundle(db, col_dir)
            export_showroom_bundle(
                db,
                indiv_dir,
                equipment_id="OCE-MPG-01",
                application_id="APP-MPG-TOWER-4L2B",
            )
            col_km = json.loads((col_dir / "kirimoto_cam_manifest.json").read_text(encoding="ascii"))
            indiv_km = json.loads((indiv_dir / "kirimoto_cam_manifest.json").read_text(encoding="ascii"))
        validator.validate(col_km)
        validator.validate(indiv_km)

        bad_extra = copy.deepcopy(col_km)
        bad_extra["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_cam_extra = copy.deepcopy(col_km)
        bad_cam_extra["cam_artifacts"][0]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_cam_extra)

        bad_release = copy.deepcopy(col_km)
        bad_release["fabrication_release"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_release)

        bad_vehicles = copy.deepcopy(col_km)
        bad_vehicles["stl_excludes_reference_vehicles"] = False
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_vehicles)


if __name__ == "__main__":
    unittest.main()
