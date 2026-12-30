extends Node3D

var meta: Dictionary
var entries := {}
var active := {}
var materials: Array[StandardMaterial3D] = []
var collision_flags: Array[bool] = []
var radius := 2
var cell := 128.0

func setup() -> bool:
	var file := FileAccess.open("res://world/manifest.json", FileAccess.READ)
	if file == null:
		push_error("World manifest missing: run tools/pack_mobile.py")
		return false
	meta = JSON.parse_string(file.get_as_text())
	cell = float(meta.chunk_size)
	for m in meta.materials:
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(m.color[0], m.color[1], m.color[2])
		mat.roughness = m.roughness
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		if m.has("albedo"):
			mat.albedo_texture = load("res://world/" + m.albedo)
		if m.has("normal"):
			mat.normal_enabled = true
			mat.normal_texture = load("res://world/" + m.normal)
		if m.has("roughness_map"):
			mat.roughness_texture = load("res://world/" + m.roughness_map)
		materials.append(mat)
		collision_flags.append(m.solid)
	for c in meta.chunks:
		entries[Vector2i(c.x,c.z)] = c
	return true

func cell_at(pos: Vector3) -> Vector2i:
	return Vector2i(floori(pos.x/cell), floori(pos.z/cell))

func load_cell(key: Vector2i) -> bool:
	if active.has(key) or not entries.has(key):
		return false
	var f := FileAccess.open("res://world/" + entries[key].file, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "KZ01":
		push_error("Invalid chunk " + str(key))
		return false
	var mesh := ArrayMesh.new()
	var collision := PackedVector3Array()
	var groups := f.get_32()
	for group in range(groups):
		var mid := f.get_32()
		var count := f.get_32()
		if mid >= materials.size() or count > 3000000 or count % 3 != 0:
			push_error("Invalid surface")
			return false
		var data := f.get_buffer(count*32).to_float32_array()
		if data.size() != count*8:
			return false
		var verts := PackedVector3Array()
		var norms := PackedVector3Array()
		var uvs := PackedVector2Array()
		verts.resize(count)
		norms.resize(count)
		uvs.resize(count)
		for i in range(count):
			var j := i*8
			verts[i] = Vector3(data[j],data[j+1],data[j+2])
			norms[i] = Vector3(data[j+3],data[j+4],data[j+5])
			uvs[i] = Vector2(data[j+6],data[j+7])
		var tangents := PackedFloat32Array()
		tangents.resize(count*4)
		for i in range(0,count,3):
			var e1 := verts[i+1]-verts[i]
			var e2 := verts[i+2]-verts[i]
			var u1 := uvs[i+1]-uvs[i]
			var u2 := uvs[i+2]-uvs[i]
			var determinant := u1.cross(u2)
			var n := norms[i]
			var tangent := Vector3.ZERO
			var bitangent := Vector3.ZERO
			if absf(determinant) > 0.000001:
				tangent = (e1*u2.y-e2*u1.y)/determinant
				bitangent = (e2*u1.x-e1*u2.x)/determinant
			tangent = (tangent-n*n.dot(tangent)).normalized()
			if tangent.length_squared() < 0.1:
				tangent = n.cross(Vector3.UP if absf(n.y)<0.9 else Vector3.RIGHT).normalized()
			var hand := -1.0 if n.cross(tangent).dot(bitangent)<0.0 else 1.0
			for k in range(i,i+3):
				tangents[k*4] = tangent.x
				tangents[k*4+1] = tangent.y
				tangents[k*4+2] = tangent.z
				tangents[k*4+3] = hand
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = norms
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_TANGENT] = tangents
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		mesh.surface_set_material(mesh.get_surface_count()-1, materials[mid])
		if collision_flags[mid]:
			collision.append_array(verts)
	var holder := StaticBody3D.new()
	holder.position = Vector3(key.x*cell,0,key.y*cell)
	var visual := MeshInstance3D.new()
	visual.mesh = mesh
	holder.add_child(visual)
	if not collision.is_empty():
		var shape := ConcavePolygonShape3D.new()
		shape.backface_collision = true
		shape.set_faces(collision)
		var collider := CollisionShape3D.new()
		collider.shape = shape
		holder.add_child(collider)
	add_child(holder)
	active[key] = holder
	return true

func warm(pos: Vector3) -> void:
	var center := cell_at(pos)
	for x in range(-1,2):
		for z in range(-1,2):
			load_cell(center+Vector2i(x,z))

func tick(pos: Vector3) -> void:
	var center := cell_at(pos)
	for key in active.keys():
		if maxi(absi(key.x-center.x),absi(key.y-center.y)) > radius+1:
			active[key].queue_free()
			active.erase(key)
	for ring in range(radius+1):
		for x in range(-ring,ring+1):
			for z in range(-ring,ring+1):
				if maxi(absi(x),absi(z)) != ring:
					continue
				if load_cell(center+Vector2i(x,z)):
					return
