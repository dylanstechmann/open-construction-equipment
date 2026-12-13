# SPDX-License-Identifier: Apache-2.0
extends Node3D

const SCHEMA := "material-to-mansion/service-bay/1"
const ROOM_SCHEMA := "material-to-mansion/room-assembly/1"
const CENTER := Vector3(6.3, 0.5, -3.5)

var trace: Dictionary
var room := false
var plan_view := false
var center := CENTER
var moving: Dictionary = {}
var materials: Dictionary = {}
var obstruction: MeshInstance3D
var camera: Camera3D
var stage: Label
var details: Label
var slider: HSlider
var pose_slider: HSlider
var pose_label: Label
var overlay: ImmediateMesh
var zone_mesh: ImmediateMesh
var zone_outline: MeshInstance3D
var zone_material: StandardMaterial3D
var blocker_material: StandardMaterial3D
var clear_material: StandardMaterial3D
var held_material: StandardMaterial3D
var previous: Button
var next: Button
var step := 0


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var path := "res://service-bay.json"
	var path_index := args.find("--trace")
	if path_index != -1:
		if path_index + 1 == args.size():
			_fail("--trace needs a replay JSON path.")
			return
		path = args[path_index + 1]
	var data = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if not data is Dictionary or data.get("schema") not in [SCHEMA, ROOM_SCHEMA]:
		_fail("Expected a service-bay or room-assembly trace at %s. Generate one using the workcell or room CLI." % path)
		return
	if not data.get("scene") is Dictionary or not data.get("frames") is Array or data.frames.is_empty():
		_fail("The trace needs a scene and at least one frame.")
		return
	trace = data
	room = trace.schema == ROOM_SCHEMA
	if room:
		center = _world_position(trace.scene.view_center_m)
	_build_scene()
	_build_controls()
	_select_step(0)
	_set_plan(false)
	if args.has("--check"):
		_check_replay()


func _fail(message: String) -> void:
	push_error(message)
	get_tree().quit(2)


func _build_scene() -> void:
	var scene: Dictionary = trace.scene
	for key in scene.palette:
		var material := StandardMaterial3D.new()
		material.albedo_color = Color.html(scene.palette[key])
		material.roughness = 0.78
		materials[key] = material
	for row in scene.static:
		_add_box(row)
	for row in scene.moving:
		moving[row.id] = _add_box(row)
	if scene.has("obstruction"):
		obstruction = _add_box(scene.obstruction)
	overlay = ImmediateMesh.new()
	var outline := MeshInstance3D.new()
	outline.mesh = overlay
	add_child(outline)
	zone_mesh = ImmediateMesh.new()
	zone_outline = MeshInstance3D.new()
	zone_outline.mesh = zone_mesh
	add_child(zone_outline)
	zone_material = _outline_material(Color("#a9a7f0"))
	blocker_material = _outline_material(Color("#f6c959"))
	clear_material = _outline_material(Color("#a9f3eb"))
	held_material = _outline_material(Color("#ff826b"))
	var environment := Environment.new()
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color("#e2f3ff")
	environment.ambient_light_energy = 0.58
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-50, -35, 0)
	light.light_energy = 1.15
	add_child(light)
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	add_child(camera)
	camera.make_current()


func _add_box(row: Dictionary) -> MeshInstance3D:
	var shape := BoxMesh.new()
	shape.size = Vector3(row.size[0], row.size[2], row.size[1])
	var mesh := MeshInstance3D.new()
	mesh.name = row.id
	mesh.mesh = shape
	mesh.material_override = materials[row.material]
	mesh.position = _world_position(row.xyz)
	mesh.rotation_degrees.y = row.get("yaw_deg", 0)
	add_child(mesh)
	return mesh


func _world_position(xyz: Array) -> Vector3:
	return Vector3(xyz[0], xyz[2], -xyz[1])


func _outline_material(tint: Color) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.no_depth_test = true
	material.albedo_color = tint
	return material


func _draw_line(mesh: ImmediateMesh, points: Array, material: StandardMaterial3D, closed: bool) -> void:
	mesh.surface_begin(Mesh.PRIMITIVE_LINE_STRIP, material)
	for point in points:
		mesh.surface_add_vertex(_world_position(point))
	if closed:
		mesh.surface_add_vertex(_world_position(points[0]))
	mesh.surface_end()


func _set_plan(plan: bool) -> void:
	plan_view = plan
	zone_outline.visible = plan
	if plan:
		camera.size = 7.2 if room else 11.0
		camera.look_at_from_position(center + Vector3.UP * 28.0, center, Vector3.FORWARD)
	else:
		camera.size = 7.8 if room else 11.6
		camera.look_at_from_position(center + Vector3(9, 13, 17), center)
	camera.v_offset = -1.0 if room else -1.1
	_select_pose(int(pose_slider.value))


func _set_bay() -> void:
	zone_outline.visible = false
	var bay_center := _world_position(trace.scene.get("rack_center", [10.5, 4.24, 0.78]))
	camera.size = 3.4
	camera.look_at_from_position(bay_center + Vector3(3, 3, 5), bay_center)
	camera.v_offset = -0.45


func _build_controls() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var panel := PanelContainer.new()
	layer.add_child(panel)
	panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	panel.offset_left = 18
	panel.offset_right = -18
	panel.offset_top = -245
	panel.offset_bottom = -18
	var margin := MarginContainer.new()
	for side in ["left", "top", "right", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 12)
	panel.add_child(margin)
	var column := VBoxContainer.new()
	margin.add_child(column)
	stage = Label.new()
	stage.add_theme_font_size_override("font_size", 21)
	column.add_child(stage)
	details = Label.new()
	details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	column.add_child(details)
	var motion_row := HBoxContainer.new()
	column.add_child(motion_row)
	pose_label = Label.new()
	motion_row.add_child(pose_label)
	pose_slider = HSlider.new()
	pose_slider.step = 1
	pose_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	pose_slider.tooltip_text = "Motion preview"
	pose_slider.value_changed.connect(func(value): _select_pose(int(value)))
	motion_row.add_child(pose_slider)
	var controls := HBoxContainer.new()
	column.add_child(controls)
	previous = _button(controls, "Previous", func(): _select_step(step - 1))
	next = _button(controls, "Next", func(): _select_step(step + 1))
	slider = HSlider.new()
	slider.step = 1
	slider.max_value = trace.frames.size() - 1
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.tooltip_text = "Replay step"
	slider.value_changed.connect(func(value): _select_step(int(value)))
	controls.add_child(slider)
	_button(controls, "Cutaway", func(): _set_plan(false))
	_button(controls, "Plan", func(): _set_plan(true))
	if room:
		var jumps := HBoxContainer.new()
		column.add_child(jumps)
		_add_jump(jumps, "Utility installation", ["electric-installed"])
		_add_jump(jumps, "Finish closure", ["finish-installed", "finish-held"])
		_add_jump(jumps, "Cartridge repair", ["cartridge-withdrawn"])
	else:
		_button(controls, "Bay detail", _set_bay)


func _add_jump(row: HBoxContainer, title: String, events: Array) -> void:
	for frame in trace.frames:
		if frame.event in events:
			var index: int = frame.step
			_button(row, title, func(): _select_step(index))
			return



func _button(row: HBoxContainer, label: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = label
	button.pressed.connect(action)
	row.add_child(button)
	return button


func _select_step(index: int) -> void:
	step = clampi(index, 0, trace.frames.size() - 1)
	var frame: Dictionary = trace.frames[step]
	var poses := _motion_poses(frame)
	pose_slider.get_parent().visible = not poses.is_empty()
	pose_slider.max_value = maxi(0, poses.size() - 1)
	_select_pose(int(pose_slider.max_value))
	if obstruction != null:
		obstruction.visible = frame.obstruction
	stage.text = "%s  |  %d / %d  |  %s" % [trace.title, step + 1, trace.frames.size(), frame.label]
	if room:
		var states := PackedStringArray()
		for key in trace.systems:
			states.append("%s %s" % [trace.systems[key], frame.systems[key]])
		details.text = "%s  |  %s\n%s" % [frame.actor, "  |  ".join(states), frame.detail]
		if not frame.requires.is_empty():
			details.text += "\nNeeds %s" % ", ".join(PackedStringArray(frame.requires))
	else:
		details.text = "%s  |  Service %s  |  In rack: %s\n%s" % [
			frame.actor, frame.utility, frame.installed, frame.detail,
		]
	_apply_coordination(frame)
	_apply_check(frame)
	slider.set_value_no_signal(step)
	previous.disabled = step == 0
	next.disabled = step == trace.frames.size() - 1


func _motion_poses(frame: Dictionary) -> Array:
	var motion: Variant = frame.get("motion")
	return motion.poses if motion is Dictionary else []


func _select_pose(index: int) -> void:
	var frame: Dictionary = trace.frames[step]
	var poses := _motion_poses(frame)
	var sample: Dictionary = poses[index] if not poses.is_empty() else {}
	var yaws: Dictionary = frame.get("yaw_deg", {})
	var alternate_view: Array = trace.scene.get("cutaway_hide", [])
	for key in moving:
		moving[key].visible = frame.positions_m.has(key) and (plan_view or key not in alternate_view)
		if sample.has(key):
			moving[key].position = _world_position(sample[key])
			moving[key].rotation_degrees.y = sample[key][3]
		elif frame.positions_m.has(key):
			moving[key].position = _world_position(frame.positions_m[key])
			moving[key].rotation_degrees.y = yaws.get(key, 0)
	pose_slider.set_value_no_signal(index)
	pose_label.text = "Motion preview %d / %d" % [index + 1, poses.size()]


func _apply_coordination(frame: Dictionary) -> void:
	zone_mesh.clear_surfaces()
	var state: Variant = frame.get("coordination")
	var zone: Variant = trace.scene.get("coordination_zone")
	if not state is Dictionary or not zone is Dictionary:
		return
	var occupant: String = zone.holders.get(state.occupant, "")
	var label: String = state.status.replace("-", " ").capitalize()
	if state.lease is Dictionary:
		label = "%s | epoch %d" % [occupant, state.lease.epoch]
	elif not occupant.is_empty():
		label += " | " + occupant
	var serials: Array = trace.get("serials", ["HVAC-001", "HVAC-002"])
	details.text += "\n%s %s" % [zone.label, label]
	for serial in serials:
		details.text += "  |  %s %s" % [serial, zone.holders[state.custody[serial]]]

	if state.transfers.size() == 1:
		var receipt: Dictionary = state.transfers[0]
		details.text += "  |  Receipt %s | attempt %d" % [receipt.outcome, receipt.attempt]
		if receipt.outcome == "rejected" and receipt.receipt_attempt != null:
			details.text += " / received %d" % receipt.receipt_attempt
	elif state.transfers.size() > 1:
		details.text += "  |  %d receipts recorded" % state.transfers.size()
	var tint := held_material if state.status == "quarantined" else zone_material
	_draw_line(zone_mesh, zone.outline_m, tint, true)


func _apply_check(frame: Dictionary) -> void:
	overlay.clear_surfaces()
	var check: Variant = frame.get("check")
	if not check is Dictionary:
		return
	if check.kind == "clearance":
		var measured: float = check.witness_m if check.status == "held" else check.lower_m
		var label := "Test pose" if check.status == "held" else "Lower bound"
		if check.status == "uncertified":
			label = "Uncertified bound"
		details.text += "\n%s %.2f mm / %.2f mm required  |  %s / %s" % [
			label, 1000 * measured, 1000 * check.required_m, check.component, check.blocker,
		]
		_draw_line(overlay, check.outline_m, held_material if frame.held else clear_material, true)
		_draw_line(overlay, check.blocker_outline_m, blocker_material, true)
	elif check.kind == "alignment":
		details.text += "\nLateral %.1f / %.1f mm  |  Heading %.1f / %.1f deg  |  Stroke %.1f / %.1f mm" % [
			1000 * check.lateral_m, 1000 * check.lateral_limit_m, check.yaw_deg, check.yaw_limit_deg,
			1000 * check.stroke_m, 1000 * check.stroke_limit_m,
		]
		_draw_line(overlay, check.target_line_m, blocker_material, false)
		_draw_line(overlay, check.approach_line_m, held_material if frame.held else clear_material, false)
	elif check.kind == "observation":
		details.text += "\n%s  |  %s" % [check.label, check.detail]
	else:
		details.text += "\nSeat confirmed  |  Connection %s" % ("confirmed" if check.connection_confirmed else "unconfirmed")


func _check_replay() -> void:
	var verified := false
	_set_plan(true)
	for index in trace.frames.size():
		_select_step(index)
		var frame: Dictionary = trace.frames[step]
		if int(slider.value) != index or (obstruction != null and obstruction.visible != frame.obstruction):
			_fail("Viewer state mismatch at step %d." % step)
			return
		for key in moving:
			var visible: bool = frame.get("visible_ids", frame.positions_m.keys()).has(key)
			if moving[key].visible != visible:
				_fail("Visibility mismatch at step %d for %s." % [step, key])
				return
			if not visible:
				continue
			if not moving[key].position.is_equal_approx(_world_position(frame.positions_m[key])):
				_fail("Position mismatch at step %d for %s." % [step, key])
				return
			var yaws: Dictionary = frame.get("yaw_deg", {})
			if not is_equal_approx(moving[key].rotation_degrees.y, float(yaws.get(key, 0))):
				_fail("Yaw mismatch at step %d for %s." % [step, key])
				return
		var poses := _motion_poses(frame)
		if not poses.is_empty():
			var middle := poses.size() / 2
			_select_pose(middle)
			for key in poses[middle]:
				if not moving[key].position.is_equal_approx(_world_position(poses[middle][key])):
					_fail("Preview mismatch at step %d for %s." % [step, key])
					return
		var check: Variant = frame.get("check")
		if frame.event == "verified":
			verified = frame.utility == "Isolated"
		elif frame.event == "replacement-verified":
			verified = frame.systems.water == "Isolated" and frame.cartridge == trace.serials[1]
		if check is Dictionary and check.kind in ["clearance", "alignment"] and overlay.get_surface_count() != 2:
			_fail("Missing check outlines at step %d." % step)
			return
		var state: Variant = frame.get("coordination")
		if state is Dictionary:
			var zone: Dictionary = trace.scene.coordination_zone
			if not zone_outline.visible or zone_mesh.get_surface_count() != 1:
				_fail("Missing zone overlay at step %d." % step)
				return
			for serial in trace.get("serials", ["HVAC-001", "HVAC-002"]):
				if not details.text.contains(serial + " " + zone.holders[state.custody[serial]]):
					_fail("Missing custody at step %d for %s." % [step, serial])
					return

	var final_frame: Dictionary = trace.frames[step]
	var service: String = final_frame.systems.water if room else final_frame.utility
	var restored: bool = final_frame.event == "restored" and verified and service == ("Online" if room else "Running")
	var held: bool = final_frame.held and service in ["Isolated", "Offline", "Installed", "Verified"]
	if not (restored or held) or not next.disabled:
		_fail("Unexpected final frame.")
		return
	print("%s %s: %d steps, %d moving objects, final event %s" % [
		"Room assembly" if room else "Service bay", trace.scenario, trace.frames.size(), moving.size(), final_frame.event,
	])
	get_tree().quit()
