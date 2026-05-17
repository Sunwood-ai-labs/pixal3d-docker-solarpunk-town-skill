from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector


ASSET_ROOT = Path("outputs/generated_game_assets")
MODEL_DIR = ASSET_ROOT / "models" / "tilt_corrected"
PANORAMA_DIR = ASSET_ROOT / "images" / "panorama"
TEXTURE_DIR = ASSET_ROOT / "images" / "textures"
OUTPUT_BLEND = ASSET_ROOT / "workfiles" / "solarpunk_town_360.blend"
OUTPUT_PANORAMA_RENDER = ASSET_ROOT / "renders" / "solarpunk_town_360.png"


MODEL_PLACEMENTS = [
    ("greenhouse_dome_tilt_corrected.glb", (-5.8, 1.8, 0.0), 0.0, 4.4),
    ("greenhouse_dome_tilt_corrected.glb", (5.8, -3.3, 0.0), 28.0, 3.25),
    ("market_stall_tilt_corrected.glb", (-2.1, -2.7, 0.0), -18.0, 1.35),
    ("market_stall_tilt_corrected.glb", (2.2, -2.45, 0.0), 15.0, 1.7),
    ("mushroom_house_tilt_corrected.glb", (-7.2, -5.1, 0.0), -22.0, 2.85),
    ("mushroom_house_tilt_corrected.glb", (7.0, 3.9, 0.0), 34.0, 2.15),
    ("solar_tree_tilt_corrected.glb", (-8.5, 3.8, 0.0), -8.0, 3.6),
    ("solar_tree_tilt_corrected.glb", (8.3, -1.0, 0.0), 18.0, 2.85),
    ("solar_tree_tilt_corrected.glb", (0.0, 0.0, 0.0), 0.0, 6.75),
    ("wind_pod_tilt_corrected.glb", (-3.7, 5.4, 0.0), 45.0, 2.45),
    ("wind_pod_tilt_corrected.glb", (4.3, 5.3, 0.0), -35.0, 1.85),
    ("mana_crystal_tilt_corrected.glb", (0.2, 6.4, 0.0), 0.0, 1.65),
    ("treasure_chest_tilt_corrected.glb", (3.9, -5.25, 0.0), 38.0, 0.95),
]

MODEL_ROTATION_FIXES_DEG = {
    "energy_turret_tilt_corrected.glb": (-18.0, 0.0, 0.0),
}


def resolve(path: Path) -> Path:
    return (Path.cwd() / path).resolve()


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def make_material(name: str, color: tuple[float, float, float, float], roughness: float = 0.8) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return material


def set_world_panorama(image_path: Path) -> None:
    world = bpy.context.scene.world or bpy.data.worlds.new("Solarpunk 360 World")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    env = nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(image_path))
    background.inputs["Strength"].default_value = 0.85
    links.new(env.outputs["Color"], background.inputs["Color"])
    links.new(background.outputs["Background"], output.inputs["Surface"])


def create_panorama_dome(image_path: Path) -> None:
    material = bpy.data.materials.new("visible 360 panorama dome")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(image_path))
    emission.inputs["Strength"].default_value = 0.65
    links.new(texture.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])

    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=72, location=(0, 0, 0))
    dome = bpy.context.object
    dome.name = "walkable 360 panorama backdrop"
    dome.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")


def make_ground_texture_material(texture_path: Path, normal_path: Path | None) -> bpy.types.Material:
    material = bpy.data.materials.new("solarpunk mosaic meadow texture")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    tex = nodes.new("ShaderNodeTexImage")
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    tex.image = bpy.data.images.load(str(texture_path))
    tex.extension = "REPEAT"
    mapping.inputs["Scale"].default_value = (7.5, 7.5, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_path and normal_path.exists():
        normal_tex = nodes.new("ShaderNodeTexImage")
        normal_map = nodes.new("ShaderNodeNormalMap")
        normal_tex.image = bpy.data.images.load(str(normal_path))
        normal_tex.image.colorspace_settings.name = "Non-Color"
        normal_tex.extension = "REPEAT"
        normal_map.inputs["Strength"].default_value = 0.42
        links.new(mapping.outputs["Vector"], normal_tex.inputs["Vector"])
        links.new(normal_tex.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return material


def create_terrain(texture_path: Path, normal_path: Path | None) -> None:
    ground_material = make_ground_texture_material(texture_path, normal_path)

    bpy.ops.mesh.primitive_cylinder_add(vertices=160, radius=13.0, depth=0.08, location=(0, 0, -0.04))
    ground = bpy.context.object
    ground.name = "textured solarpunk meadow base"
    ground.data.materials.append(ground_material)


def import_group(model_path: Path, name: str, location: tuple[float, float, float], yaw_deg: float, scale: float) -> None:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(model_path))
    imported = [obj for obj in bpy.data.objects if obj not in before]
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    for obj in imported:
        obj.parent = root
    root.location = location
    fix_x, fix_y, fix_z = MODEL_ROTATION_FIXES_DEG.get(model_path.name, (0.0, 0.0, 0.0))
    root.rotation_euler = (
        math.radians(fix_x),
        math.radians(fix_y),
        math.radians(yaw_deg + fix_z),
    )
    root.scale = (scale, scale, scale)
    bpy.context.view_layer.update()

    meshes = [obj for obj in imported if obj.type == "MESH"]
    for obj in meshes:
        final_matrix = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = final_matrix
        obj.hide_select = False

    for obj in imported:
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.objects.remove(root, do_unlink=True)


def place_models(model_dir: Path) -> None:
    for file_name, location, yaw, scale in MODEL_PLACEMENTS:
        model_path = model_dir / file_name
        if not model_path.exists():
            print(f"missing model: {model_path}")
            continue
        import_group(model_path, Path(file_name).stem.replace("_tilt_corrected", ""), location, yaw, scale)


def add_lighting_and_camera() -> None:
    bpy.ops.object.light_add(type="SUN", location=(-3.0, -4.0, 8.0), rotation=(math.radians(45), 0, math.radians(-35)))
    sun = bpy.context.object
    sun.name = "late afternoon sun"
    sun.data.energy = 2.1
    sun.data.angle = math.radians(5)

    bpy.ops.object.camera_add(location=(0, -12, 6.0), rotation=(math.radians(63), 0, 0))
    camera = bpy.context.object
    bpy.context.scene.camera = camera
    camera.name = "town overview camera"
    camera.data.lens = 24

    bpy.ops.object.camera_add(location=(0, 0, 2.1), rotation=(math.radians(90), 0, 0))
    pano = bpy.context.object
    pano.name = "360 panorama camera"
    pano.data.type = "PANO"
    pano.data.panorama_type = "EQUIRECTANGULAR"
    bpy.context.scene.camera = pano


def configure_render() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.render.resolution_x = 3840
    scene.render.resolution_y = 1920


def hide_helper_axes() -> None:
    for obj in bpy.data.objects:
        obj.select_set(False)
        if obj.type == "EMPTY":
            obj.empty_display_size = 0.0
            obj.hide_render = True
            obj.hide_select = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a small solarpunk town using generated assets.")
    parser.add_argument("--asset-root", type=Path, default=ASSET_ROOT)
    parser.add_argument("--panorama", type=Path, default=PANORAMA_DIR / "field_panorama.png")
    parser.add_argument("--ground-texture", type=Path, default=TEXTURE_DIR / "solarpunk_ground_texture.png")
    parser.add_argument("--ground-normal", type=Path, default=TEXTURE_DIR / "solarpunk_ground_normal.png")
    parser.add_argument("--output", type=Path, default=OUTPUT_BLEND)
    parser.add_argument("--render-panorama-output", type=Path, default=None)
    args = parser.parse_args()

    random.seed(7)
    asset_root = resolve(args.asset_root)
    model_dir = asset_root / "models" / "tilt_corrected"
    panorama = resolve(args.panorama) if not args.panorama.is_absolute() else args.panorama
    ground_texture = resolve(args.ground_texture) if not args.ground_texture.is_absolute() else args.ground_texture
    ground_normal = resolve(args.ground_normal) if not args.ground_normal.is_absolute() else args.ground_normal
    output = resolve(args.output) if not args.output.is_absolute() else args.output

    clear_scene()
    set_world_panorama(panorama)
    create_panorama_dome(panorama)
    create_terrain(ground_texture, ground_normal)
    place_models(model_dir)
    add_lighting_and_camera()
    configure_render()
    hide_helper_axes()

    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    print(f"saved {output}")

    if args.render_panorama_output:
        render_output = resolve(args.render_panorama_output) if not args.render_panorama_output.is_absolute() else args.render_panorama_output
        render_output.parent.mkdir(parents=True, exist_ok=True)
        bpy.context.scene.render.filepath = str(render_output)
        bpy.ops.render.render(write_still=True)
        print(f"rendered {render_output}")


if __name__ == "__main__":
    main()
