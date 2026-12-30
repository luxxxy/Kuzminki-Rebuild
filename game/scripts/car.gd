extends CharacterBody3D
var speed := 0.0
var throttle := 0.0
var steer := 0.0
var brake := false
var home := Vector3.ZERO
var home_yaw := 0.0
var wheel: Node3D
func setup(spawn: Vector3, direction: Vector3) -> void:
	position = spawn
	rotation.y = atan2(-direction.x,-direction.z)
	home = spawn
	home_yaw = rotation.y
	floor_snap_length = 0.45
	var shape := BoxShape3D.new()
	shape.size = Vector3(1.65,.72,3.8)
	var col := CollisionShape3D.new()
	col.position.y = .65
	col.shape = shape
	add_child(col)
	var camera := Camera3D.new()
	camera.position = Vector3(-.36,1.25,-.25)
	camera.fov = 83
	camera.near = .06
	camera.far = 470
	add_child(camera)
	camera.current = true
	# Simple original cockpit blockout, no branded model.
	box(Vector3(0,.89,-1.05),Vector3(1.63,.2,.65),Color(.065,.075,.08))
	box(Vector3(0,.64,-.8),Vector3(1.55,.32,.5),Color(.09,.09,.10))
	box(Vector3(-.79,1.35,-1.37),Vector3(.09,.9,.12),Color(.1,.1,.1))
	box(Vector3(.79,1.35,-1.37),Vector3(.09,.9,.12),Color(.1,.1,.1))
	wheel = Node3D.new()
	wheel.position = Vector3(-.36,1.05,-.72)
	add_child(wheel)
	var mesh := TorusMesh.new()
	mesh.inner_radius = .125
	mesh.outer_radius = .17
	mesh.rings = 16
	mesh.ring_segments = 12
	var rim := MeshInstance3D.new()
	rim.mesh = mesh
	rim.rotation.x = PI/2
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(.05,.05,.055)
	rim.material_override = mat
	wheel.add_child(rim)

func box(p: Vector3,size: Vector3,color: Color) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	m.position = p
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	m.material_override = mat
	add_child(m)

func reset_car() -> void:
	position = home
	rotation.y = home_yaw
	velocity = Vector3.ZERO
	speed = 0

func _physics_process(dt: float) -> void:
	var target := throttle*18.0 if throttle >= 0 else throttle*5.0
	speed = move_toward(speed,target,dt*(5.0 if absf(throttle)>.01 else 2.2))
	if brake:
		speed = move_toward(speed,0,dt*12.0)
	rotation.y -= steer*signf(speed)*minf(absf(speed)/3.0,1.0)*dt*1.15
	if is_instance_valid(wheel):
		wheel.rotation.z = -steer*.8
	var forward := -transform.basis.z
	velocity.x = forward.x*speed
	velocity.z = forward.z*speed
	velocity.y = maxf(velocity.y-9.8*dt,-30.0)
	move_and_slide()
	if is_on_wall():
		speed *= .3
	if position.y < home.y-35.0:
		reset_car()
