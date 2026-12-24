import math
import os
import random
import shutil
import struct
import zlib

import unreal

FBX_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Import"))
ASSET_ROOT = "/Game/IronSentinel"
MAP_PATH = "/Game/Maps/L_IronSentinel"
BLUEPRINT_ROOT = f"{ASSET_ROOT}/Blueprints"
GAMEMODE_BP = f"{BLUEPRINT_ROOT}/BP_IronSentinelGameMode"

# City layout in meters. Roads sit on a 80 m grid, blocks between them.
ROADS = [-160.0, -80.0, 0.0, 80.0, 160.0]
BLOCKS = [-120.0, -40.0, 40.0, 120.0]
ROAD_W = 12.0
CITY_HALF = 200.0


def log(message):
    unreal.log(f"IRON_BUILD {message}")


# ---------- PNG writer (for the road texture) ----------
def _png_chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path, w, h, pixels):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    data = (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + _png_chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def make_road_texture_png(path):
    # The tile is 12 m of road length (U) by 12 m of road width (V).
    W, H = 1024, 256
    px = bytearray(W * H * 3)
    rng = random.Random(11)
    for y in range(H):
        for x in range(W):
            n = rng.randint(-7, 7)
            i = (y * W + x) * 3
            px[i] = max(0, min(255, 44 + n))
            px[i + 1] = max(0, min(255, 46 + n))
            px[i + 2] = max(0, min(255, 51 + n))

    def put(x0, y0, x1, y1, col, jitter=0):
        for y in range(max(0, y0), min(H, y1)):
            for x in range(max(0, x0), min(W, x1)):
                i = (y * W + x) * 3
                j = rng.randint(-jitter, jitter) if jitter else 0
                px[i] = max(0, min(255, col[0] + j))
                px[i + 1] = max(0, min(255, col[1] + j))
                px[i + 2] = max(0, min(255, col[2] + j))

    # Darker tire tracks in both lanes.
    put(0, 44, W, 74, (37, 39, 44))
    put(0, 182, W, 212, (37, 39, 44))
    # White edge lines.
    put(0, 7, W, 12, (222, 222, 215), 6)
    put(0, H - 13, W, H - 8, (222, 222, 215), 6)
    # Yellow centre dashes: 4.5 m dash, 7.5 m gap.
    put(0, 126, 384, 130, (240, 200, 70), 6)
    write_png(path, W, H, px)


# ---------- Import helpers ----------
def import_fbx(filename, dest):
    full = os.path.join(FBX_ROOT, filename)
    if not os.path.exists(full):
        log(f"MISSING FBX: {full}")
        return []
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_materials = False
    ui.import_textures = False
    ui.import_animations = False
    task = unreal.AssetImportTask()
    task.set_editor_properties({
        "filename": full,
        "destination_path": dest,
        "automated": True,
        "save": True,
        "replace_existing": True,
        "options": ui,
    })
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = task.get_editor_property("imported_object_paths") or []
    log(f"imported {filename} -> {paths}")
    meshes = []
    for p in paths:
        a = unreal.EditorAssetLibrary.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            meshes.append(a)
    return meshes


def import_texture(src_path, dest, name=None):
    if not os.path.exists(src_path):
        return None
    ext = ".png" if src_path.lower().endswith(".png") else ".jpg"
    asset_name = name if name else f"tex_{abs(hash(src_path))}"
    tmp = os.path.join("C:/tmp", f"{asset_name}{ext}")
    shutil.copyfile(src_path, tmp)
    task = unreal.AssetImportTask()
    task.set_editor_properties({
        "filename": tmp,
        "destination_path": dest,
        "automated": True,
        "save": True,
        "replace_existing": True,
    })
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = task.get_editor_property("imported_object_paths") or []
    if not paths:
        return None
    return unreal.EditorAssetLibrary.load_asset(paths[0])


def _compile(material):
    # A headless (-nullrhi) build cannot compile shaders. The material is still
    # saved and the game compiles it on first load.
    try:
        unreal.MaterialEditingLibrary.recompile_material(material)
    except Exception as exc:
        log(f"material compile deferred: {exc}")


def make_material(name, color, two_sided=False, unlit=False):
    path = f"{ASSET_ROOT}/Materials/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, f"{ASSET_ROOT}/Materials", unreal.Material, unreal.MaterialFactoryNew()
    )
    if not material:
        raise RuntimeError(f"Could not create material {path}")
    shading_model = unreal.MaterialShadingModel.MSM_UNLIT if unlit else unreal.MaterialShadingModel.MSM_DEFAULT_LIT
    material.set_editor_properties({"shading_model": shading_model, "two_sided": two_sided})
    expression = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant3Vector, 0, 0
    )
    expression.set_editor_property("constant", unreal.LinearColor(color[0], color[1], color[2], 1.0))
    prop = unreal.MaterialProperty.MP_EMISSIVE_COLOR if unlit else unreal.MaterialProperty.MP_BASE_COLOR
    unreal.MaterialEditingLibrary.connect_material_property(expression, "", prop)
    _compile(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def make_textured_material(name, diffuse_src, normal_src=None, u_tiling=1.0, v_tiling=1.0):
    path = f"{ASSET_ROOT}/Materials/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, f"{ASSET_ROOT}/Materials", unreal.Material, unreal.MaterialFactoryNew()
    )
    if not material:
        raise RuntimeError(f"Could not create material {path}")
    material.set_editor_properties({"shading_model": unreal.MaterialShadingModel.MSM_DEFAULT_LIT})
    tex_stem = name.replace("M_", "T_")
    diffuse_tex = import_texture(diffuse_src, f"{ASSET_ROOT}/Textures", f"{tex_stem}_Diffuse")
    if diffuse_tex:
        expr = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionTextureSample, -200, 0
        )
        expr.set_editor_property("texture", diffuse_tex)
        try:
            expr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        except Exception:
            pass
        if u_tiling != 1.0 or v_tiling != 1.0:
            coord = unreal.MaterialEditingLibrary.create_material_expression(
                material, unreal.MaterialExpressionTextureCoordinate, -480, 0
            )
            coord.set_editor_properties({"u_tiling": float(u_tiling), "v_tiling": float(v_tiling)})
            unreal.MaterialEditingLibrary.connect_material_expressions(coord, "", expr, "UVs")
        unreal.MaterialEditingLibrary.connect_material_property(expr, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if normal_src and os.path.exists(normal_src):
        normal_tex = import_texture(normal_src, f"{ASSET_ROOT}/Textures", f"{tex_stem}_Normal")
        if normal_tex:
            try:
                normal_tex.set_editor_property("srgb", False)
                normal_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            except Exception:
                pass
            nexpr = unreal.MaterialEditingLibrary.create_material_expression(
                material, unreal.MaterialExpressionTextureSample, -200, 200
            )
            nexpr.set_editor_property("texture", normal_tex)
            try:
                nexpr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            except Exception:
                pass
            unreal.MaterialEditingLibrary.connect_material_property(nexpr, "", unreal.MaterialProperty.MP_NORMAL)
    _compile(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def spawn_mesh_actor(label, mesh, location, scale, material=None, collision=True, rotation=None):
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(location[0], location[1], location[2]),
        rotation or unreal.Rotator(0.0, 0.0, 0.0),
    )
    if not actor:
        log(f"Could not spawn {label}")
        return None
    component = actor.get_editor_property("static_mesh_component")
    component.set_static_mesh(mesh)
    if material:
        component.set_material(0, material)
    if not collision:
        component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(scale[0], scale[1], scale[2]))
    actor.set_actor_label(label)
    return actor


def fbm_path(fbx_name, tex_name):
    stem = fbx_name.replace(".fbx", "")
    return os.path.join(FBX_ROOT, f"{stem}.fbm", tex_name)


def mesh_height(mesh):
    return max(mesh.get_bounds().box_extent.z * 2.0, 1.0)


def make_blueprint(name, parent_class):
    path = f"{BLUEPRINT_ROOT}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, BLUEPRINT_ROOT, unreal.Blueprint, factory
    )
    if not bp:
        raise RuntimeError(f"Could not create blueprint {path}")
    return bp


def make_hero_pawn(hero_mesh):
    # The player pawn itself is the hero: its mesh is the hero model, placed in
    # front of the camera and turned to face it (second-person view). So the
    # hero moves and turns together with the player.
    pawnd_bp = make_blueprint("BP_HeroPawn", unreal.DefaultPawn)
    unreal.BlueprintEditorLibrary.compile_blueprint(pawnd_bp)
    pawn_class = pawnd_bp.generated_class()
    if not pawn_class:
        raise RuntimeError("BP_HeroPawn did not compile")
    cdo = unreal.get_default_object(pawn_class)
    comp = cdo.get_editor_property("mesh_component")
    if comp is None:
        raise RuntimeError("DefaultPawn has no mesh component")
    comp.set_editor_property("static_mesh", hero_mesh)
    comp.set_editor_property("relative_location", unreal.Vector(360.0, 0.0, -80.0))
    comp.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0))
    # The default pawn mesh is tiny and hidden from the player; bring the hero
    # back to full size and make it visible from the player camera.
    comp.set_editor_property("relative_scale3d", unreal.Vector(1.0, 1.0, 1.0))
    comp.set_editor_property("owner_no_see", False)
    comp.set_editor_property("cast_shadow", True)
    comp.set_collision_profile_name("NoCollision")
    movement = cdo.get_editor_property("movement_component")
    if movement:
        movement.set_editor_property("max_speed", 900.0)
    unreal.EditorAssetLibrary.save_asset(f"{BLUEPRINT_ROOT}/BP_HeroPawn", only_if_is_dirty=False)
    log(f"hero pawn: {pawn_class.get_path_name()}")

    gm_bp = make_blueprint("BP_IronSentinelGameMode", unreal.GameModeBase)
    gm_class = gm_bp.generated_class()
    if not gm_class:
        unreal.BlueprintEditorLibrary.compile_blueprint(gm_bp)
        gm_class = gm_bp.generated_class()
    if not gm_class:
        raise RuntimeError("BP_IronSentinelGameMode did not compile")
    gm_cdo = unreal.get_default_object(gm_class)
    gm_cdo.set_editor_property("default_pawn_class", pawn_class)
    unreal.EditorAssetLibrary.save_asset(GAMEMODE_BP, only_if_is_dirty=False)
    log(f"game mode: {gm_class.get_path_name()} pawn={gm_cdo.get_editor_property('default_pawn_class')}")
    return pawn_class


# ---------- City building ----------
class City:
    def __init__(self, cube, cylinder, plane):
        self.cube = cube
        self.cylinder = cylinder
        self.plane = plane
        self.count = 0

    def box(self, label, x, y, z, sx, sy, sz, mat, yaw=0.0, roll=0.0, pitch=0.0, collision=True):
        # Basic cube is 1 m, so scale == size in meters.
        self.count += 1
        return spawn_mesh_actor(
            label, self.cube, (x * 100.0, y * 100.0, z * 100.0), (sx, sy, sz), mat,
            collision=collision, rotation=unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw),
        )

    def place_fbx(self, label, mesh, target_h, x, y, base_z, mat, yaw=0.0):
        # target_h, x, y and base_z are in meters; mesh bounds and actor
        # positions are in centimeters.
        if not mesh:
            return None
        scale = (target_h * 100.0) / mesh_height(mesh)
        z = base_z * 100.0 + mesh.get_bounds().box_extent.z * scale
        self.count += 1
        return spawn_mesh_actor(
            label, mesh, (x * 100.0, y * 100.0, z), (scale, scale, scale), mat,
            collision=False, rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
        )


def main():
    for d in ["/Game/Maps", ASSET_ROOT, f"{ASSET_ROOT}/Materials",
              f"{ASSET_ROOT}/Models", f"{ASSET_ROOT}/Textures", BLUEPRINT_ROOT]:
        unreal.EditorAssetLibrary.make_directory(d)

    mats = {
        "ground": make_material("M_Ground", (0.18, 0.32, 0.18)),
        "building": make_material("M_Building", (0.55, 0.58, 0.62)),
        "water": make_material("M_Water", (0.05, 0.2, 0.45)),
        "hero": make_material("M_Hero", (0.85, 0.15, 0.1)),
        "sky": make_material("M_Sky2", (0.35, 0.6, 0.95), two_sided=True, unlit=True),
        "sidewalk": make_material("M_Pave", (0.30, 0.30, 0.29)),
        "wall_cream": make_material("M_WallA", (0.62, 0.55, 0.42)),
        "wall_brick": make_material("M_WallB", (0.48, 0.20, 0.15)),
        "wall_white": make_material("M_WallC", (0.68, 0.67, 0.62)),
        "wall_blue": make_material("M_WallD", (0.30, 0.38, 0.50)),
        "roof_red": make_material("M_RoofA", (0.38, 0.12, 0.09)),
        "roof_slate": make_material("M_RoofB", (0.16, 0.18, 0.22)),
        "car_red": make_material("M_CarA", (0.62, 0.07, 0.07)),
        "car_blue": make_material("M_CarB", (0.07, 0.18, 0.58)),
        "car_yellow": make_material("M_CarC", (0.75, 0.55, 0.06)),
        "car_white": make_material("M_CarD", (0.65, 0.65, 0.66)),
        "car_dark": make_material("M_CarE", (0.05, 0.06, 0.07)),
        "car_teal": make_material("M_CarF", (0.05, 0.38, 0.38)),
        "robot": make_material("M_EnemyA", (0.35, 0.36, 0.40)),
        "drone": make_material("M_EnemyB", (0.55, 0.08, 0.06)),
    }
    log("materials created")

    road_png = "C:/tmp/road_tile.png"
    make_road_texture_png(road_png)
    # The tile covers 12 m of road length, so tile U once per 12 m of a 400 m road.
    road_path = f"{ASSET_ROOT}/Materials/M_Road"
    if unreal.EditorAssetLibrary.does_asset_exist(road_path):
        unreal.EditorAssetLibrary.delete_asset(road_path)
    mats["road"] = make_textured_material("M_Road", road_png, None, u_tiling=(2 * CITY_HALF) / 12.0, v_tiling=1.0)
    log("road material created")

    cube = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    cylinder = unreal.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    plane = unreal.load_asset("/Engine/BasicShapes/Plane.Plane")
    if not all((cube, sphere, cylinder, plane)):
        raise RuntimeError("UE basic shapes unavailable")

    # ---- Hero model ----
    hero_meshes = import_fbx("hero.fbx", f"{ASSET_ROOT}/Models")
    hero_mesh = hero_meshes[0] if hero_meshes else None
    if hero_mesh:
        diffuse = fbm_path("hero.fbx", "diffuse")
        normal = fbm_path("hero.fbx", "normal")
        hero_mat = make_textured_material("M_HeroTex", diffuse, normal) if os.path.exists(diffuse) else mats["hero"]
        hero_mesh.set_material(0, hero_mat)
    log(f"hero_mesh: {hero_mesh}")

    # ---- Textured buildings ----
    building_files = ["art-deco-skyscraper.fbx", "modern-office-building.fbx", "glass-office-building.fbx",
                      "hotel-building.fbx", "modern-office-skyscraper.fbx"]
    bld = {}
    for fbx in building_files:
        meshes = import_fbx(fbx, f"{ASSET_ROOT}/Models")
        if meshes:
            diffuse = fbm_path(fbx, "diffuse")
            normal = fbm_path(fbx, "normal")
            if os.path.exists(diffuse):
                bmat = make_textured_material(f"M_{fbx.replace('.fbx', '')}", diffuse,
                                            normal if os.path.exists(normal) else None)
            else:
                bmat = mats["building"]
            for m in meshes:
                m.set_material(0, bmat)
            bld[fbx.replace(".fbx", "")] = meshes[0]
    log(f"building meshes: {len(bld)}")

    # ---- Cars ----
    car_files = ["cyberpunk-sports-car.fbx", "futuristic-concept-car.fbx",
                 "autonomous-robotaxi-pod.fbx", "army-cargo-truck.fbx"]
    cars = {}
    for fbx in car_files:
        meshes = import_fbx(fbx, f"{ASSET_ROOT}/Models")
        if meshes:
            meshes[0].set_material(0, mats["car_dark"])
            cars[fbx.replace(".fbx", "")] = meshes[0]
    truck_mesh = cars.get("army-cargo-truck")
    car_meshes = [c for k, c in cars.items() if k != "army-cargo-truck"]
    log(f"car meshes: {len(cars)}")

    # ---- Enemy robots and drones (static opposition in the city) ----
    enemy_files = ["battle-robot.fbx", "quadcopter-drone.fbx",
                   "sci-fi-hover-drone.fbx", "military-surveillance-drone.fbx"]
    enemies = {}
    for fbx in enemy_files:
        meshes = import_fbx(fbx, f"{ASSET_ROOT}/Models")
        if meshes:
            key = fbx.replace(".fbx", "")
            meshes[0].set_material(0, mats["robot"] if "robot" in key else mats["drone"])
            enemies[key] = meshes[0]
    log(f"enemy meshes: {len(enemies)}")

    # Remove leftover default material created by Interchange during FBX import
    mat0 = f"{ASSET_ROOT}/Models/Material_0"
    if unreal.EditorAssetLibrary.does_asset_exist(mat0):
        unreal.EditorAssetLibrary.delete_asset(mat0)
        log("removed Interchange Material_0")

    if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH):
        if not unreal.EditorLevelLibrary.load_level(MAP_PATH):
            raise RuntimeError("Could not reopen level")
        for actor in unreal.EditorLevelLibrary.get_all_level_actors():
            unreal.EditorLevelLibrary.destroy_actor(actor)
        log("cleared existing level")
    elif not unreal.EditorLevelLibrary.new_level(MAP_PATH):
        raise RuntimeError("Could not create level")

    city = City(cube, cylinder, plane)
    ground_mat = mats["ground"]

    # ---- Ground, lake, sky ----
    # Big grass plain so the ground never ends while flying. City sits in the middle.
    spawn_mesh_actor("Ground", plane, (0, 0, 0), (1600, 1600, 1), ground_mat, collision=False)

    # ---- Roads: 5 north-south and 5 east-west, 12 m wide ----
    for i, ry in enumerate(ROADS):
        city.box(f"Road_X_{i}", 0.0, ry, 0.12, 2 * CITY_HALF, ROAD_W, 0.24, mats["road"], collision=False)
    for i, rx in enumerate(ROADS):
        city.box(f"Road_Y_{i}", rx, 0.0, 0.11, 2 * CITY_HALF, ROAD_W, 0.24, mats["road"],
                 yaw=90.0, collision=False)
    log("roads placed")

    # ---- Blocks: sidewalk or grass slabs ----
    wall_mats = [mats["wall_cream"], mats["wall_brick"], mats["wall_white"], mats["wall_blue"]]
    roof_mats = [mats["roof_red"], mats["roof_slate"]]
    for cx in BLOCKS:
        for cy in BLOCKS:
            residential = abs(cx) == 120.0 and abs(cy) == 120.0
            slab_mat = ground_mat if residential else mats["sidewalk"]
            city.box(f"Block_{int(cx)}_{int(cy)}", cx, cy, 0.10, 68.0, 68.0, 0.20, slab_mat, collision=False)

    # ---- Downtown towers ----
    tower_list = ["art-deco-skyscraper", "modern-office-skyscraper", "glass-office-building"]
    random.seed(42)
    t = 0
    for cx in (-40.0, 40.0):
        for cy in (-40.0, 40.0):
            mesh = bld.get(tower_list[t % len(tower_list)])
            t += 1
            city.place_fbx(f"Tower_{t}", mesh, random.uniform(62.0, 88.0), cx, cy, 0.2, None,
                           yaw=float(random.choice([0, 90, 180, 270])))

    # ---- Mid-rise offices on the eight side blocks ----
    mid_list = ["modern-office-building", "hotel-building", "glass-office-building", "modern-office-skyscraper"]
    m = 0
    for cx in BLOCKS:
        for cy in BLOCKS:
            if (abs(cx) == 40.0 and abs(cy) == 40.0) or (abs(cx) == 120.0 and abs(cy) == 120.0):
                continue
            for sx in (-16.0, 16.0):
                mesh = bld.get(mid_list[m % len(mid_list)])
                m += 1
                city.place_fbx(f"Office_{m}", mesh, random.uniform(24.0, 44.0), cx + sx, cy, 0.2, None,
                               yaw=float(random.choice([0, 90, 180, 270])))

    # ---- Houses on the four corner blocks ----
    h = 0
    for cx in (-120.0, 120.0):
        for cy in (-120.0, 120.0):
            for dx in (-21.0, 0.0, 21.0):
                for dy in (-17.0, 17.0):
                    h += 1
                    w = random.uniform(11.0, 14.0)
                    d = random.uniform(8.0, 10.0)
                    hh = random.uniform(5.0, 7.5)
                    wm = wall_mats[h % len(wall_mats)]
                    rm = roof_mats[h % len(roof_mats)]
                    x, y = cx + dx, cy + dy
                    city.box(f"House_{h}_body", x, y, 0.2 + hh / 2, w, d, hh, wm)
                    # Gabled roof: a cube turned 45 degrees around X, ridge along X.
                    half = d / 2 + 0.7
                    rs = half * math.sqrt(2.0)
                    city.box(f"House_{h}_roof", x, y, 0.2 + hh + 0.15, w + 1.4, rs, rs, rm,
                             roll=45.0, collision=False)
    log(f"buildings: towers={t} offices={m} houses={h}")

    # ---- Cars and trucks on the road lanes ----
    random.seed(77)
    paints = [mats["car_red"], mats["car_blue"], mats["car_yellow"], mats["car_white"],
              mats["car_red"], mats["car_teal"], mats["car_dark"]]
    car_i = 0

    def add_car(x, y, yaw_deg, lane_road):
        nonlocal car_i
        car_i += 1
        is_truck = truck_mesh is not None and random.random() < 0.10
        mesh = truck_mesh if is_truck else (car_meshes[random.randrange(len(car_meshes))] if car_meshes else None)
        if not mesh:
            return
        mesh_mat = mats["car_dark"] if is_truck else paints[car_i % len(paints)]
        target_h = 3.2 if is_truck else random.uniform(1.35, 1.65)
        city.box(f"Car_{car_i}_pad", x, y, 0.0, 0.01, 0.01, 0.01, mesh_mat, collision=False)  # keeps count
        city.place_fbx(f"Car_{car_i}", mesh, target_h, x, y, 0.24, mesh_mat, yaw=yaw_deg)

    for ry in ROADS:
        for lane_y, yaw in ((ry + 2.8, 0.0), (ry - 2.8, 180.0)):
            x = -188.0 + random.uniform(0.0, 14.0)
            while x < 188.0:
                if not (ry == 0.0 and abs(x) < 20.0):
                    add_car(x, lane_y, yaw, ry)
                x += random.uniform(28.0, 46.0)
    for rx in ROADS:
        for lane_x, yaw in ((rx - 2.8, 90.0), (rx + 2.8, -90.0)):
            y = -188.0 + random.uniform(0.0, 14.0)
            while y < 188.0:
                if not (rx == 0.0 and abs(y) < 20.0):
                    add_car(lane_x, y, yaw, rx)
                y += random.uniform(28.0, 46.0)
    log(f"cars: {car_i}")

    # ---- Enemy robots on the street and drones above the road ----
    robot_mesh = enemies.get("battle-robot")
    drone_meshes = [enemies[k] for k in ("quadcopter-drone", "sci-fi-hover-drone", "military-surveillance-drone")
                    if k in enemies]
    e = 0
    for x, y, yaw in ((26.0, 8.2, 180.0), (26.0, -8.2, 180.0), (64.0, 8.2, 180.0), (64.0, -8.2, 180.0),
                      (-30.0, 8.2, 0.0), (-30.0, -8.2, 0.0), (104.0, 8.2, 180.0), (104.0, -8.2, 180.0)):
        e += 1
        city.place_fbx(f"Enemy_Robot_{e}", robot_mesh, 2.6, x, y, 0.2, mats["robot"], yaw=yaw)
    for i, (x, y, z) in enumerate(((52.0, 0.0, 16.0), (88.0, 22.0, 26.0), (100.0, -24.0, 20.0),
                                   (-44.0, 26.0, 22.0), (140.0, 0.0, 32.0), (-64.0, -28.0, 18.0),
                                   (30.0, 60.0, 24.0), (-20.0, -64.0, 28.0))):
        e += 1
        mesh = drone_meshes[i % len(drone_meshes)] if drone_meshes else None
        if mesh:
            scale = random.uniform(1.4, 2.4) * 100.0 / mesh_height(mesh)
            spawn_mesh_actor(f"Enemy_Drone_{i}", mesh, (x * 100.0, y * 100.0, z * 100.0),
                             (scale, scale, scale), mats["drone"], collision=False,
                             rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=float(random.randint(0, 360))))
            city.count += 1
    log(f"enemies: {e}")

    # The player pawn is the hero, so the hero follows the player camera.
    if hero_mesh:
        make_hero_pawn(hero_mesh)

    ps = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PlayerStart, unreal.Vector(0, 0, 350), unreal.Rotator(0, 0, 0))
    if ps:
        ps.set_actor_label("PlayerStart")

    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0, 0, 1000), unreal.Rotator(roll=0.0, pitch=-45.0, yaw=30.0))
    if sun:
        comp = sun.get_component_by_class(unreal.DirectionalLightComponent)
        comp.set_editor_properties({"intensity": 8.0, "light_color": unreal.Color(255, 245, 220, 255)})
        comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        sun.set_actor_label("Sun")

    skylight = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyLight, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if skylight:
        slc = skylight.get_component_by_class(unreal.SkyLightComponent)
        if slc:
            slc.set_editor_property("intensity", 0.4)
        skylight.set_actor_label("SkyLight")

    sky_sphere = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if sky_sphere:
        sc = sky_sphere.get_editor_property("static_mesh_component")
        sc.set_static_mesh(sphere)
        sc.set_material(0, mats["sky"])
        # NoCollision profile: a disabled flag alone still lets the huge sky
        # sphere push the flying pawn out to its surface (Z = 500,000).
        sc.set_collision_profile_name("NoCollision")
        sky_sphere.set_actor_scale3d(unreal.Vector(10000, 10000, 10000))
        sky_sphere.set_actor_label("SkySphere")

    # Slightly darker exposure so the light concrete and white walls keep detail.
    ppv = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if ppv:
        try:
            settings = ppv.get_editor_property("settings")
            settings.set_editor_property("auto_exposure_bias", -0.7)
            ppv.set_editor_property("settings", settings)
            ppv.set_editor_property("unbound", True)
        except Exception as exc:
            log(f"exposure volume skipped: {exc}")
        ppv.set_actor_label("ExposureVolume")

    world = unreal.EditorLevelLibrary.get_editor_world()
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        raise RuntimeError("map did not save")
    unreal.EditorAssetLibrary.save_directory(ASSET_ROOT, only_if_is_dirty=False, recursive=True)
    log(f"SAVED {MAP_PATH} actors={city.count}")


main()
