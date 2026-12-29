"""Offline PEAL acceptance probe. Run in a fresh background Blender 5.3.0 process.
Reads the open project and the reference CSV. Does not save the project.
"""
import bpy
import csv
from pathlib import Path
from collections import Counter
from mathutils import Vector

root = Path(__file__).resolve().parent
scene = bpy.context.scene
parts = scene.objects
deps = bpy.context.evaluated_depsgraph_get()
rig = parts["Toll"]
fx = parts["Peal"]
socket = parts["Toll.Socket.Strike"]
modifier = fx.modifiers["Resonance"]
frames = range(1, 289)
cameras = [1, 52, 99, 123, 177]


def check(value, detail):
    if not value:
        raise RuntimeError(detail)


def validate_project():
    data = bpy.data
    if bpy.app.version != (5, 3, 0):
        print("PEAL was authored and tested in Blender 5.3.0. Results on this build may differ.")
    check(Path(data.filepath).name == "Peal.blend", "Open 01_project/Peal.blend first")
    check(len(data.scenes) == 1 and not data.texts and not data.libraries, "external data")
    check(not bpy.utils.blend_paths(absolute=False, packed=False), "file dependencies")
    groups = (data.meshes, data.materials, data.cameras, data.actions, data.node_groups, data.lights)
    check(all(x.users > 0 for group in groups for x in group), "unused data")
    check(not any(o.type == "FONT" for o in parts) and not data.images, "font or image data")
    check((scene.unit_settings.system, scene.unit_settings.scale_length) == ("METRIC", 1.0), "unit scale")
    render = scene.render
    check((scene.frame_start, scene.frame_end, render.fps, render.fps_base) == (1, 288, 24, 1), "timeline")
    check((render.resolution_x, render.resolution_y, render.resolution_percentage) == (1280, 720, 100), "size")
    image = render.image_settings
    check((image.file_format, image.color_mode, image.color_depth) == ("PNG", "RGB", "16"), "encoding")
    check(render.filepath.replace(chr(92), "/") == "//../04_render/SH01/Peal_", "relative path")
    check(not render.use_stamp and render.engine == "CYCLES", "renderer")
    cyc = scene.cycles
    check((cyc.device, cyc.samples, cyc.seed) == ("CPU", 10, 14), "cycles settings")
    check(cyc.use_denoising and cyc.denoiser == "OPENIMAGEDENOISE" and not cyc.denoising_use_gpu, "denoising")
    check(scene.view_settings.view_transform == "AgX" and scene.display_settings.display_device == "sRGB", "color")
    marks = sorted(scene.timeline_markers, key=lambda m: m.frame)
    check([m.frame for m in marks] == cameras and len(set(m.camera for m in marks)) == 5, "cuts")
    for m in marks:
        check(m.camera.animation_data.action.frame_range[1] > m.frame, "camera action " + str(m.frame))
    check(len(rig.pose.bones) == 23 and rig.animation_data.action, "skeleton")
    check(socket.parent == rig and socket.parent_bone == "Impact", "impact attachment")
    check(rig.pose.bones["Impact"].parent.name == "Hammer", "socket chain")
    check(parameter("Socket").value == socket, "socket input")
    skin = [o for o in parts if any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    check({o.name for o in skin} == {"Toll.Jacket", "Toll.Tails", "Toll.Tails.001"}, "skin")
    vertices = [v for o in skin for v in o.data.vertices]
    check(len(vertices) == 920 and sum(len(v.groups) > 1 for v in vertices) == 584, "weight counts")
    check(all(abs(sum(x.weight for x in v.groups) - 1) < 0.00001 for v in vertices), "weight sums")
    graph = data.node_groups
    check(all(g.type == "GEOMETRY" for g in graph), "geometry group types")
    check(not any(node.bl_idname == "GeometryNodeSimulationOutput" for g in graph for node in g.nodes), "simulation")
    check((len(graph), sum(len(g.nodes) for g in graph), sum(len(g.links) for g in graph)) == (4, 102, 144), "graph counts")
    expected = {"Ground strike": (24,39), "Twin rims": (24,34),
                "Sixty seconds": (29,37), "Ballistic flecks": (25,34)}
    actual = {g.name.split(" | ")[-1]: (len(g.nodes), len(g.links)) for g in graph}
    check(actual == expected, "per-group graph counts")
    print("Scene OK. Five animated cameras, 23 bones, 920 skinned vertices, 102 nodes and 144 links.")


def parameter(name):
    socket_in = next(port for port in modifier.node_group.interface.items_tree
                     if port.in_out == "INPUT" and port.name == name)
    return getattr(modifier.properties.inputs, socket_in.identifier)


def evaluated(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    geom = fx.evaluated_get(deps).data
    check(not list(modifier.node_warnings), f"node warning F{frame}")
    return geom


def radius(geom, name):
    """Return the observed center and mean xy radius of the rendered ribbon."""
    materials = {i for i, m in enumerate(geom.materials) if m and m.name == "Light | " + name}
    ids = {index for face in geom.polygons if face.material_index in materials for index in face.vertices}
    if not ids:
        return None
    points = [geom.vertices[i].co.copy() for i in sorted(ids)]
    center = sum(points, Vector()) / len(points)
    return center.x, center.y, sum((p-center).xy.length for p in points) / len(points)


def probe_controls():
    """Perturb the object and modifier only in RAM. Always restore their initial values."""
    before = rig.location.copy()
    frame = scene.frame_current
    saved = {k: parameter(k).value for k in ["Enabled", "Echo delay", "Speed", "Strike frame"]}

    def set_input(name, value):
        parameter(name).value = value
        fx.update_tag()
        bpy.context.view_layer.update()

    try:
        native = radius(evaluated(121), "Ray")
        check(native and abs(native[2] - 2.006) < 0.00004, "baseline F121")
        rig.location.x += 0.25
        moved = radius(evaluated(121), "Ray")
        check(moved and abs(moved[0] - native[0] - 0.25) < 0.0001, "socket tracking")
        rig.location.z += 0.02
        check(len(evaluated(121).vertices) == 0, "ground condition")
        rig.location = before
        set_input("Enabled", False)
        check(len(evaluated(121).vertices) == 0, "enable flag")
        set_input("Enabled", saved["Enabled"])
        set_input("Speed", 0.048)
        slow = radius(evaluated(121), "Ray")
        check(slow and abs(slow[2]-1.346) < 0.00004, "speed control")
        set_input("Speed", saved["Speed"])
        set_input("Echo delay", 14)
        check(not radius(evaluated(112), "Torch") and radius(evaluated(113), "Torch"), "echo delay")
        set_input("Echo delay", saved["Echo delay"])
        set_input("Strike frame", 105)
        check(not len(evaluated(104).vertices) and radius(evaluated(105), "Ray"), "strike time")
        print("Controls OK. F121 radius %.3f to %.3f. Center %.3f to %.3f." %
              (native[2], slow[2], native[0], moved[0]))
    finally:
        rig.location = before
        for key, value in saved.items():
            set_input(key, value)
        evaluated(frame)


def position(name, side):
    return parts["Toll." + name + "." + side].matrix_world.translation.copy()


def compare_animation():
    with (root / "08_preview" / "resonance.csv").open(encoding="utf-8-sig", newline="") as data:
        table = list(csv.DictReader(data))
    check(len(table) == len(frames), "CSV length")
    max_error = 0
    contact = 0
    cyan = 0
    amber = 0
    anchors = {}
    for f, row in zip(frames, table):
        geom = evaluated(f)
        shot = "SH%02d" % sum(cut <= f for cut in cameras)
        info = f"{shot} F{f}"
        check(int(row["frame"]) == f and scene.camera.name[:4] == shot == row["take"], info + " marker")
        point = socket.matrix_world.translation
        for axis, value in zip("xyz", point):
            check(abs(value - float(row["socket_" + axis + "_m"])) < 0.00002, info + " socket")
        hit = abs(point.z) < 0.001
        contact += int(hit)
        check(hit == (99 <= f <= 173), info + " contact")
        for side, name in [("L", "left"), ("R", "right")]:
            dist = (position("Grip", side) - position("Haft", side)).length * 1000
            foot = position("Foot", side)
            if f == 1:
                anchors[side] = foot
            max_error = max(max_error, dist)
            check(abs(dist - float(row["grip_" + name + "_mm"])) < 0.004 and dist < 0.01, info + " grip")
            check(abs(foot.z - float(row["boot_" + name + "_m"])) < 0.00001, info + " boot")
            check((foot - anchors[side]).length < 0.00001 and abs(foot.z) < 0.00001, info + " planted foot")
        check(len(geom.vertices) == int(row["vertices"]), info + " vertices")
        check(bool(len(geom.vertices)) == (99 <= f < 155), info + " active")
        for material, key, start, end, rate in [("Ray", "cyan_m", 99, 154, 0.078),
                                               ("Torch", "amber_m", 107, 142, 0.078 * 0.78)]:
            band = radius(geom, material)
            check(bool(band) == bool(row[key]) == (start <= f <= end), info + " " + key)
            if band:
                x, y, r = band
                check(abs(x - point.x) < 0.00004 and abs(y - point.y) < 0.00004, info + " center")
                check(abs(r - (0.29 + rate * (f - start))) < 0.00004, info + " speed")
                check(abs(r - float(row[key])) < 0.00004, info + " radius")
                cyan += int(material == "Ray")
                amber += int(material == "Torch")
        names = {i: m.name for i, m in enumerate(geom.materials) if m}
        counts = Counter(names[p.material_index] for p in geom.polygons)
        # Every modeled mark or fleck has 20 faces. The amber tube shares the spark material.
        marks = 60 if 105 <= f <= 144 else 0
        tube = 1728 if 107 <= f <= 142 else 0
        check(marks == int(row["indices"]) and counts["Light | Shell"] == marks * 20, info + " clock marks")
        check(counts["Light | Flame"] == tube + int(row["sparks"]) * 20, info + " sparks")
        check(counts["Forge | Ridge"] == int(row["stones"]) * 20, info + " chips")
    print("Maximum locator error %.6f mm" % max_error)
    check((contact, cyan, amber) == (75, 56, 36), "frame totals")
    print("PASS PEAL 288 frames | 5 shots | 75 contact | 56 cyan | 36 amber")


if __name__ == "__main__":
    original = scene.frame_current
    try:
        validate_project()
        probe_controls()
        compare_animation()
    finally:
        scene.frame_set(original)
