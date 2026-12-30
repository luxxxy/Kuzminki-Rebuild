extends Node3D
const World = preload("res://scripts/stream.gd")
const Car = preload("res://scripts/car.gd")
var world: Node3D
var car: CharacterBody3D
var speed_label: Label
var status_label: Label
var touch := {}
var fingers := {}
var touch_rects := {}
var test_mode := false
var test_clock := 0.0
var test_start := Vector3.ZERO
var stream_timer := 0.0

func _ready() -> void:
	test_mode = "--smoke" in OS.get_cmdline_user_args()
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(.56,.69,.83)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(.77,.83,.94)
	env.environment.ambient_light_energy = .62
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52,-42,0)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90
	add_child(sun)
	world = World.new()
	add_child(world)
	if not world.setup():
		get_tree().quit(2)
		return
	car = Car.new()
	add_child(car)
	var p: Array = world.meta.spawn
	var d: Array = world.meta.heading
	car.setup(Vector3(p[0],p[1],p[2]),Vector3(d[0],d[1],d[2]))
	world.warm(car.position)
	test_start = car.position
	make_hud()
	print("KUZMINKI_READY chunks=",world.active.size()," spawn=",car.position)

func make_hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	speed_label = Label.new()
	speed_label.position = Vector2(24,18)
	speed_label.add_theme_font_size_override("font_size", 28)
	layer.add_child(speed_label)
	status_label = Label.new()
	status_label.position = Vector2(24,56)
	status_label.add_theme_font_size_override("font_size", 16)
	layer.add_child(status_label)
	var credit := Label.new()
	credit.text = "© OpenStreetMap contributors • ODbL  |  SRTM"
	credit.position = Vector2(24,90)
	credit.add_theme_font_size_override("font_size", 13)
	layer.add_child(credit)
	var control := Control.new()
	control.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	control.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(control)
	var left := HBoxContainer.new()
	left.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	left.offset_left = 24
	left.offset_top = -108
	control.add_child(left)
	for k in ["←","→"]:
		make_button(left,k,100)
	var right := HBoxContainer.new()
	right.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	right.offset_left = -350
	right.offset_top = -108
	control.add_child(right)
	for k in ["R","BRAKE","GAS"]:
		make_button(right,k,102)
	var reset := Button.new()
	reset.text = "↺"
	reset.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	reset.offset_left = -90
	reset.offset_top = 20
	reset.offset_right = -20
	reset.offset_bottom = 80
	reset.pressed.connect(func(): car.reset_car())
	control.add_child(reset)
	
func make_button(parent: Control, key: String, width: float) -> void:
	var b := Button.new()
	b.text = key
	b.custom_minimum_size = Vector2(width,82)
	b.add_theme_font_size_override("font_size",24)
	b.button_down.connect(func(): touch[key]=true)
	b.button_up.connect(func(): touch[key]=false)
	parent.add_child(b)
	touch_rects[key] = b

func pressed(k: String) -> bool:
	return bool(touch.get(k,false)) or k in fingers.values()

func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if not event.pressed:
			fingers.erase(event.index)
		else:
			for k in touch_rects:
				if touch_rects[k].get_global_rect().has_point(event.position):
					fingers[event.index] = k
					break
	elif event is InputEventScreenDrag:
		if fingers.has(event.index):
			fingers.erase(event.index)
			for k in touch_rects:
				if touch_rects[k].get_global_rect().has_point(event.position):
					fingers[event.index] = k
					break

func _process(dt: float) -> void:
	if not is_instance_valid(car):
		return
	car.throttle = float(Input.is_physical_key_pressed(KEY_W) or pressed("GAS")) - float(Input.is_physical_key_pressed(KEY_S) or pressed("R"))
	car.steer = float(Input.is_physical_key_pressed(KEY_D) or pressed("→")) - float(Input.is_physical_key_pressed(KEY_A) or pressed("←"))
	car.brake = Input.is_physical_key_pressed(KEY_SPACE) or pressed("BRAKE")
	if Input.is_physical_key_pressed(KEY_R):
		car.reset_car()
	if test_mode:
		test_clock += dt
		car.throttle = 1.0 if test_clock>1.0 and test_clock<4.0 else 0.0
		if test_clock>5.0:
			var displacement := Vector2(car.position.x-test_start.x,car.position.z-test_start.z).length()
			print("KUZMINKI_SMOKE displacement=",displacement," loaded=",world.active.size()," position=",car.position)
			get_tree().quit(0 if displacement>1.0 and world.active.size()>=4 and absf(car.position.y-test_start.y)<10 else 3)
	stream_timer += dt
	if stream_timer >= .12:
		stream_timer = 0
		world.tick(car.position)
	speed_label.text = "%03d km/h" % roundi(absf(car.speed)*3.6)
	status_label.text = "0.1 ALPHA  •  chunks %d  •  %d FPS" % [world.active.size(), Engine.get_frames_per_second()]
