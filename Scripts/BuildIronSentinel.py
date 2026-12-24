import math
import os
import random
import shutil
import unreal

FBX_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Import"))
ASSET_ROOT = "/Game/IronSentinel"
MAP_PATH = "/Game/Maps/L_IronSentinel"
BLUEPRINT_ROOT = f"{ASSET_ROOT}/Blueprints"
GAMEMODE_BP = f"{BLUEPRINT_ROOT}/BP_IronSentinelGameMode"


def log(message):
    unreal.log(f"IRON_BUILD {message}")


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
    asset_name = name if name else f"tex_{abs(hash(src_path))}"
    tmp = os.path.join("C:/tmp", f"{asset_name}.jpg")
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
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def make_textured_material(name, diffuse_src, normal_src=None):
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
    unreal.MaterialEditingLibrary.recompile_material(material)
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
    # front of the camera. So it moves and turns together with the player.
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
    comp.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0))
    # The default pawn mesh is tiny and hidden from the player; bring the hero
    # back to full size and make it visible from the player camera.
    comp.set_editor_property("relative_scale3d", unreal.Vector(1.0, 1.0, 1.0))
    comp.set_editor_property("owner_no_see", False)
    comp.set_editor_property("cast_shadow", True)
    comp.set_collision_profile_name("NoCollision")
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
    }
    log("materials created")

    cube = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    plane = unreal.load_asset("/Engine/BasicShapes/Plane.Plane")
    if not all((cube, sphere, plane)):
        raise RuntimeError("UE basic shapes unavailable")

    hero_meshes = import_fbx("hero.fbx", f"{ASSET_ROOT}/Models")
    hero_mesh = hero_meshes[0] if hero_meshes else None
    if hero_mesh:
        diffuse = fbm_path("hero.fbx", "diffuse")
        normal = fbm_path("hero.fbx", "normal")
        hero_mat = make_textured_material("M_HeroTex", diffuse, normal) if os.path.exists(diffuse) else mats["hero"]
        hero_mesh.set_material(0, hero_mat)
    log(f"hero_mesh: {hero_mesh}")

    building_files = ["art-deco-skyscraper.fbx", "modern-office-building.fbx", "glass-office-building.fbx",
                      "hotel-building.fbx", "modern-office-skyscraper.fbx"]
    building_meshes = []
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
            building_meshes.append(meshes[0])
    log(f"building meshes: {len(building_meshes)}")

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

    spawn_mesh_actor("Ground", plane, (0, 0, 0), (300, 300, 1), mats["ground"])
    spawn_mesh_actor("Lake", plane, (4000, 2000, -5), (60, 60, 1), mats["water"], collision=False)

    random.seed(7)
    for i in range(8):
        x = random.randint(-5000, 5000)
        y = random.randint(-5000, 5000)
        h = 200 + random.random() * 600
        spawn_mesh_actor(f"Hill_{i}", cube, (x, y, h / 2),
                        (random.uniform(8, 20), random.uniform(8, 20), h / 100.0), mats["ground"])

    # The FBX buildings import at about 2 m tall, so scale each one to a real
    # skyscraper height (40-90 m) and stand it on the ground.
    random.seed(42)
    placed = []
    attempts = 0
    i = 0
    while building_meshes and len(placed) < 20 and attempts < 300:
        attempts += 1
        m = building_meshes[i % len(building_meshes)]
        angle = random.uniform(0.0, 2.0 * math.pi)
        radius = random.uniform(6000.0, 14000.0)
        x = int(math.cos(angle) * radius)
        y = int(math.sin(angle) * radius)
        if any((x - px) ** 2 + (y - py) ** 2 < 3200 ** 2 for px, py in placed):
            continue
        target_height = random.uniform(4000.0, 9000.0)
        scale = target_height / mesh_height(m)
        z = m.get_bounds().box_extent.z * scale
        rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=float(random.randint(0, 360)))
        spawn_mesh_actor(f"Building_{i}", m, (x, y, z), (scale, scale, scale), rotation=rot)
        placed.append((x, y))
        i += 1
    log(f"buildings placed: {len(placed)}")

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
        comp.set_editor_properties({"intensity": 10.0, "light_color": unreal.Color(255, 245, 220, 255)})
        comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        sun.set_actor_label("Sun")

    skylight = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyLight, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if skylight:
        slc = skylight.get_component_by_class(unreal.SkyLightComponent)
        if slc:
            slc.set_editor_property("intensity", 0.5)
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

    world = unreal.EditorLevelLibrary.get_editor_world()
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
        raise RuntimeError("map did not save")
    unreal.EditorAssetLibrary.save_directory(ASSET_ROOT, only_if_is_dirty=False, recursive=True)
    log(f"SAVED {MAP_PATH}")


main()
