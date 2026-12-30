# Kuzminki Rebuild 0.1 alpha
Godot 4 Mobile renderer (Vulkan on Android), original OSM-based district.
Generate data by running the existing terrain / geometry / material scripts, then:
```
python tools/pack_mobile.py generated game/world
godot --headless --path game --editor --import
godot --headless --path game --rendering-method gl_compatibility -- --smoke
godot --path game
```
W/S accelerate/reverse, A/D steer, Space brakes, R resets. Mobile controls support
multiple touches. Prototype kinematic vehicle, not a tire simulation. District
chunks are loaded incrementally around the car; no multithreaded streaming or
LOD yet. OSM-derived geometry and inferred facade details are not surveyed
models. Generated textures are shared, not embedded separately in every chunk.
CI exports a signed debug ARM64 APK, with no release signing credentials.

Data: © OpenStreetMap contributors, ODbL; elevations from SRTM. See world/LICENSE-data.txt.
