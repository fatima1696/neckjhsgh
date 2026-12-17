import math
import random
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_smooth(obj):
    if obj.type != 'MESH' or not obj.data:
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def add_subsurf(obj, levels=2):
    mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod.levels = levels
    mod.render_levels = levels
    return mod


def make_mat(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.35,
             emission_color=None, emission_strength=0.0, alpha=1.0,
             coat_weight=0.0, subsurface_weight=0.0, noise_bump=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs and coat_weight > 0:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if "Subsurface Weight" in bsdf.inputs and subsurface_weight > 0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface_weight
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.15
    if emission_color is not None and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    if noise_bump > 0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 12.0
        noise.inputs["Detail"].default_value = 6.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = noise_bump
        bump.inputs["Distance"].default_value = 0.04
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat, bsdf


def make_glass_shell_mat(name, tint=(0.45, 0.72, 0.88, 1.0), rim_strength=1.4):
    """Translucent X-ray fresnel shell (edges glow softly, center stays clear)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = tint
    em.inputs["Strength"].default_value = rim_strength
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28
    nt.links.new(lw.outputs["Fresnel"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def point_obj(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def setup_dark_studio(scene, warm_rim=(1.0, 0.36, 0.24), cool_fill=(0.28, 0.65, 1.0), key_energy=320.0):
    world = bpy.data.worlds.new("MedicalStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.014, 0.012, 0.016, 1.0)
    bg.inputs["Strength"].default_value = 1.0

    bpy.ops.object.light_add(type='AREA', location=(-4.2, -5.0, 4.5))
    key = bpy.context.active_object
    key.data.energy = key_energy
    key.data.size = 4.0
    key.data.color = (1.0, 0.93, 0.86)
    point_obj(key, (0.0, 0.0, 0.0))

    bpy.ops.object.light_add(type='AREA', location=(4.5, 3.8, 2.5))
    rim = bpy.context.active_object
    rim.data.energy = 280.0
    rim.data.size = 3.2
    rim.data.color = warm_rim
    point_obj(rim, (0.0, 0.0, 0.0))

    bpy.ops.object.light_add(type='AREA', location=(-4.8, 2.5, -1.0))
    fill = bpy.context.active_object
    fill.data.energy = 160.0
    fill.data.size = 4.5
    fill.data.color = cool_fill
    point_obj(fill, (0.0, 0.0, 0.0))


def create_camera(scene, lens=38.0):
    bpy.ops.object.camera_add(location=(0.0, -9.0, 0.0))
    cam = bpy.context.active_object
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36.0
    cam.data.lens = lens
    cam.data.clip_end = 200.0
    scene.camera = cam
    return cam


def animate_camera(cam, pos_a, pos_b, tgt_a, tgt_b, total_frames):
    for f, p, t in [(1, pos_a, tgt_a), (total_frames, pos_b, tgt_b)]:
        cam.location = Vector(p)
        point_obj(cam, t)
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)


def make_biconcave_rbc(name, mat, scale=0.14):
    """Creates a true biconcave red blood cell mesh."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=1.0)
    obj = bpy.context.active_object
    obj.name = name
    for v in obj.data.vertices:
        r_xy = math.hypot(v.co.x, v.co.y)
        z_scale = 0.16 + 0.24 * (r_xy ** 2)
        v.co.z *= z_scale
    obj.scale = (scale, scale, scale)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def make_tube_curve(name, points, radius, mat):
    curve_data = bpy.data.curves.new(name=f"{name}_curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 8
    spline = curve_data.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for i, pt in enumerate(points):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


# ==============================================================================
# 3D WORLD 1, 3, 6: ARTICULATED CERVICAL SPINE + VERTEBRAL ARTERIES + CRANIUM
# ==============================================================================
def build_cervical_world(scene_type: str, total_frames: int):
    bone_mat, _ = make_mat("CervicalBone", (0.86, 0.78, 0.66, 1.0), roughness=0.42, subsurface_weight=0.25, noise_bump=0.08)
    disc_mat, _ = make_mat("SpinalDisc", (0.58, 0.72, 0.80, 1.0), roughness=0.28, coat_weight=0.4)
    artery_mat, artery_bsdf = make_mat(
        "VertebralArtery", (0.78, 0.08, 0.06, 1.0), roughness=0.22,
        emission_color=(1.0, 0.18, 0.10, 1.0), emission_strength=0.95, coat_weight=0.7
    )
    flare_mat, flare_bsdf = make_mat(
        "StressFlare", (1.0, 0.35, 0.08, 1.0), roughness=0.2,
        emission_color=(1.0, 0.32, 0.06, 1.0), emission_strength=0.0, alpha=0.45
    )
    shell_mat = make_glass_shell_mat("CraniumShell", tint=(0.45, 0.78, 0.92, 1.0), rim_strength=1.5)
    brain_mat, _ = make_mat(
        "PosteriorBrainGlow", (0.88, 0.56, 0.50, 1.0), roughness=0.32,
        emission_color=(1.0, 0.48, 0.30, 1.0), emission_strength=0.35, subsurface_weight=0.35, noise_bump=0.22
    )
    rbc_mat, _ = make_mat("RBC", (0.85, 0.05, 0.04, 1.0), roughness=0.18, coat_weight=0.8)

    base_z = -0.75
    vertebra_pivots = []
    for i in range(7):
        z = base_z - 1.65 + i * 0.44
        piv = bpy.data.objects.new(f"VertPivot_{i}", None)
        piv.location = (0.0, 0.0, z)
        bpy.context.collection.objects.link(piv)
        vertebra_pivots.append(piv)

        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.42 - i * 0.015, depth=0.26, location=(0.0, -0.05, 0.0))
        body = bpy.context.active_object
        body.scale = (1.15, 0.88, 1.0)
        body.data.materials.append(bone_mat)
        set_smooth(body)
        add_subsurf(body, 1)
        body.parent = piv

        bpy.ops.mesh.primitive_cube_add(size=0.32, location=(0.0, 0.48, -0.05))
        spin = bpy.context.active_object
        spin.scale = (0.42, 1.35, 0.55)
        spin.data.materials.append(bone_mat)
        set_smooth(spin)
        add_subsurf(spin, 1)
        spin.parent = piv

        for sx in (-1, 1):
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.16, minor_radius=0.065,
                location=(sx * 0.48, 0.08, 0.0),
            )
            ring = bpy.context.active_object
            ring.data.materials.append(bone_mat)
            set_smooth(ring)
            ring.parent = piv

        if i > 0:
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.39 - i * 0.014, depth=0.11, location=(0.0, -0.05, -0.22))
            disc = bpy.context.active_object
            disc.scale = (1.12, 0.85, 1.0)
            disc.data.materials.append(disc_mat)
            set_smooth(disc)
            disc.parent = piv

    top_piv = vertebra_pivots[-1]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1.28, location=(0.0, -0.18, 1.25))
    skull = bpy.context.active_object
    skull.scale = (0.94, 1.12, 1.05)
    skull.data.materials.append(shell_mat)
    set_smooth(skull)
    skull.parent = top_piv

    for sx in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.68, location=(sx * 0.42, -0.14, 1.32))
        hemi = bpy.context.active_object
        hemi.scale = (0.85, 1.35, 1.05)
        hemi.data.materials.append(brain_mat)
        set_smooth(hemi)
        hemi.parent = top_piv

        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.38, location=(sx * 0.34, 0.38, 0.72))
        cereb = bpy.context.active_object
        cereb.scale = (1.05, 0.82, 0.72)
        cereb.data.materials.append(brain_mat)
        set_smooth(cereb)
        cereb.parent = top_piv

    for sx in (-1, 1):
        pts = [
            (sx * 0.62, 0.08, base_z - 2.10),
            (sx * 0.49, 0.08, base_z - 1.30),
            (sx * 0.48, 0.08, base_z - 0.35),
            (sx * 0.50, 0.14, base_z + 0.55),
            (sx * 0.32, 0.20, base_z + 1.10),
            (sx * 0.06, 0.05, base_z + 1.48),
        ]
        make_tube_curve(f"VertebralArtery_{sx}", pts, 0.075, artery_mat)

        for k in range(6):
            cell = make_biconcave_rbc(f"FlowRBC_{sx}_{k}", rbc_mat, scale=0.09)
            for step in range(5):
                f = 1 + int((step / 4) * (total_frames - 1))
                prog = ((step * 0.28 + k / 6.0) % 1.0)
                idx_f = prog * (len(pts) - 1)
                i0 = int(idx_f)
                i1 = min(len(pts) - 1, i0 + 1)
                cell.location = Vector(pts[i0]).lerp(Vector(pts[i1]), idx_f - i0)
                cell.keyframe_insert(data_path="location", frame=f)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.42, location=(0.50, 0.12, base_z + 0.55))
    flare = bpy.context.active_object
    flare.data.materials.append(flare_mat)
    set_smooth(flare)

    mid_f = max(2, int(total_frames * 0.45))
    if scene_type in ("cervical_twist_3d", "cervical_strain_3d"):
        max_deg = 32.0 if scene_type == "cervical_twist_3d" else 38.0
        for i, piv in enumerate(vertebra_pivots):
            weight = (i / 6.0) ** 1.35
            piv.rotation_euler = (0.0, 0.0, 0.0)
            piv.keyframe_insert(data_path="rotation_euler", frame=1)
            piv.rotation_euler = (math.radians(5 * weight), 0.0, math.radians(max_deg * weight))
            piv.keyframe_insert(data_path="rotation_euler", frame=mid_f)
            piv.rotation_euler = (math.radians(3 * weight), 0.0, math.radians(max_deg * 0.72 * weight))
            piv.keyframe_insert(data_path="rotation_euler", frame=total_frames)

        flare_bsdf.inputs["Emission Strength"].default_value = 0.0
        flare_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=1)
        flare_bsdf.inputs["Emission Strength"].default_value = 7.5
        flare_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=mid_f)
        flare_bsdf.inputs["Emission Strength"].default_value = 2.5
        flare_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=total_frames)
    else:
        for i, piv in enumerate(vertebra_pivots):
            weight = (i / 6.0)
            piv.rotation_euler = (0.0, 0.0, 0.0)
            piv.keyframe_insert(data_path="rotation_euler", frame=1)
            piv.rotation_euler = (0.0, math.radians(11.0 * weight), 0.0)
            piv.keyframe_insert(data_path="rotation_euler", frame=mid_f)
            piv.rotation_euler = (0.0, math.radians(-8.0 * weight), 0.0)
            piv.keyframe_insert(data_path="rotation_euler", frame=total_frames)
        flare.hide_render = True
        artery_bsdf.inputs["Emission Color"].default_value = (0.20, 0.85, 0.72, 1.0)
        artery_bsdf.inputs["Emission Strength"].default_value = 0.85

    cam = create_camera(bpy.context.scene, lens=40.0)
    if scene_type == "cervical_twist_3d":
        animate_camera(cam, (-1.8, -6.4, -0.1), (1.4, -5.6, 0.1), (0.0, 0.0, -0.2), (0.1, 0.0, -0.1), total_frames)
    elif scene_type == "cervical_strain_3d":
        animate_camera(cam, (2.2, -4.6, -0.1), (1.2, -3.5, 0.1), (0.45, 0.1, -0.15), (0.48, 0.1, -0.15), total_frames)
    else:
        animate_camera(cam, (-1.2, -6.5, 0.0), (1.2, -6.2, 0.1), (0.0, 0.0, -0.15), (0.0, 0.0, -0.15), total_frames)


# ==============================================================================
# 3D WORLD 2: POSTERIOR BRAIN CIRCULATION
# ==============================================================================
def build_posterior_brain_world(total_frames: int):
    cortex_mat, _ = make_mat(
        "Cortex", (0.90, 0.64, 0.58, 1.0), roughness=0.28,
        subsurface_weight=0.4, coat_weight=0.35, noise_bump=0.32
    )
    artery_mat, _ = make_mat(
        "BrainArtery", (0.85, 0.08, 0.06, 1.0), roughness=0.18,
        emission_color=(1.0, 0.22, 0.10, 1.0), emission_strength=1.35, coat_weight=0.8
    )
    rbc_mat, _ = make_mat("BrainRBC", (1.0, 0.25, 0.15, 1.0), roughness=0.15, emission_color=(1.0, 0.35, 0.15, 1.0), emission_strength=1.6)

    z0 = -0.35
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=1.05, location=(sx * 0.62, 0.0, z0 + 0.55))
        h = bpy.context.active_object
        h.scale = (0.78, 1.32, 0.96)
        h.data.materials.append(cortex_mat)
        set_smooth(h)

        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.56, location=(sx * 0.48, 0.58, z0 - 0.32))
        cb = bpy.context.active_object
        cb.scale = (1.05, 0.85, 0.68)
        cb.data.materials.append(cortex_mat)
        set_smooth(cb)

        pts = [
            (sx * 0.55, 0.18, z0 - 2.15),
            (sx * 0.42, 0.16, z0 - 1.15),
            (sx * 0.10, 0.12, z0 - 0.35),
            (sx * 0.52, 0.45, z0 + 0.25),
            (sx * 0.92, 0.55, z0 + 0.85),
        ]
        make_tube_curve(f"PostArt_{sx}", pts, 0.07, artery_mat)
        for k in range(5):
            c = make_biconcave_rbc(f"PostRBC_{sx}_{k}", rbc_mat, scale=0.095)
            for s in range(5):
                f = 1 + int((s / 4) * (total_frames - 1))
                p = (s * 0.32 + k / 5.0) % 1.0
                idx_f = p * (len(pts) - 1)
                i0 = int(idx_f)
                i1 = min(len(pts) - 1, i0 + 1)
                c.location = Vector(pts[i0]).lerp(Vector(pts[i1]), idx_f - i0)
                c.keyframe_insert(data_path="location", frame=f)

    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.28, depth=1.6, location=(0.0, 0.15, z0 - 1.05))
    stem = bpy.context.active_object
    stem.data.materials.append(cortex_mat)
    set_smooth(stem)

    cam = create_camera(bpy.context.scene, lens=40.0)
    animate_camera(cam, (-2.8, 5.4, -0.1), (2.6, 5.0, 0.2), (0.0, 0.1, -0.25), (0.0, 0.1, -0.15), total_frames)


# ==============================================================================
# 3D WORLD 4: 3-LAYER ARTERIAL DISSECTION CUTAWAY + HEMATOMA + SQUEEZING RBCS
# ==============================================================================
def build_dissection_world(total_frames: int):
    outer_mat, _ = make_mat("TunicaAdventitia", (0.58, 0.16, 0.14, 1.0), roughness=0.34, subsurface_weight=0.3, noise_bump=0.14)
    muscle_mat, _ = make_mat("TunicaMedia", (0.76, 0.24, 0.20, 1.0), roughness=0.26, coat_weight=0.5, noise_bump=0.10)
    inner_mat, _ = make_mat("TunicaIntima", (0.94, 0.56, 0.48, 1.0), roughness=0.18, coat_weight=0.8)
    hematoma_mat, _ = make_mat(
        "IntramuralHematoma", (0.42, 0.02, 0.02, 1.0), roughness=0.10,
        emission_color=(0.75, 0.05, 0.03, 1.0), emission_strength=0.45, coat_weight=1.0
    )
    rbc_mat, _ = make_mat("LumenRBC", (0.86, 0.05, 0.04, 1.0), roughness=0.16, coat_weight=0.9)

    rig = bpy.data.objects.new("ArteryCutawayRig", None)
    rig.location = (0.0, 0.0, -0.45)
    rig.rotation_euler = (0.0, math.radians(-18.0), 0.0)
    bpy.context.collection.objects.link(rig)

    def make_half_tube(name, r_in, r_out, length, mat):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r_out, depth=length)
        obj = bpy.context.active_object
        obj.name = name
        obj.rotation_euler = (0.0, math.radians(90.0), 0.0)
        bpy.ops.object.transform_apply(rotation=True)
        for v in obj.data.vertices:
            if v.co.y < -0.02:
                v.co.y = -0.02
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = r_out - r_in
        obj.data.materials.append(mat)
        set_smooth(obj)
        obj.parent = rig
        return obj

    make_half_tube("OuterLayer", 1.08, 1.24, 6.2, outer_mat)
    make_half_tube("MuscleLayer", 0.90, 1.07, 6.1, muscle_mat)
    make_half_tube("InnerLayer", 0.78, 0.89, 6.0, inner_mat)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.55, location=(0.0, 0.22, 0.88))
    hematoma = bpy.context.active_object
    hematoma.data.materials.append(hematoma_mat)
    set_smooth(hematoma)
    hematoma.parent = rig

    hematoma.scale = (0.25, 0.20, 0.12)
    hematoma.location = (0.0, 0.22, 0.92)
    hematoma.keyframe_insert(data_path="scale", frame=1)
    hematoma.keyframe_insert(data_path="location", frame=1)

    f_peak = int(total_frames * 0.72)
    hematoma.scale = (2.15, 0.85, 0.95)
    hematoma.location = (0.0, 0.15, 0.42)
    hematoma.keyframe_insert(data_path="scale", frame=f_peak)
    hematoma.keyframe_insert(data_path="location", frame=f_peak)
    hematoma.keyframe_insert(data_path="scale", frame=total_frames)
    hematoma.keyframe_insert(data_path="location", frame=total_frames)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.08, 0.76))
    flap = bpy.context.active_object
    flap.scale = (1.35, 0.35, 0.06)
    flap.data.materials.append(inner_mat)
    set_smooth(flap)
    flap.parent = rig
    flap.rotation_euler = (0.0, 0.0, 0.0)
    flap.keyframe_insert(data_path="rotation_euler", frame=1)
    flap.rotation_euler = (0.0, math.radians(28.0), 0.0)
    flap.keyframe_insert(data_path="rotation_euler", frame=int(total_frames * 0.65))

    rng = random.Random(42)
    for k in range(16):
        cell = make_biconcave_rbc(f"DissectRBC_{k}", rbc_mat, scale=0.17)
        cell.parent = rig
        y_off = rng.uniform(0.10, 0.55)
        z_base = rng.uniform(-0.55, -0.05)
        x_start = rng.uniform(-3.0, 0.2)
        cell.location = (x_start, y_off, z_base)
        cell.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), 0)
        cell.keyframe_insert(data_path="location", frame=1)
        cell.keyframe_insert(data_path="rotation_euler", frame=1)

        cell.location = (x_start + 3.2, y_off, min(z_base, -0.32))
        cell.rotation_euler = (rng.uniform(3, 6), rng.uniform(2, 5), 1.4)
        cell.keyframe_insert(data_path="location", frame=total_frames)
        cell.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    cam = create_camera(bpy.context.scene, lens=42.0)
    animate_camera(cam, (-1.1, -6.2, -0.2), (0.9, -5.2, -0.35), (0.0, 0.1, -0.4), (0.0, 0.1, -0.4), total_frames)


# ==============================================================================
# 3D WORLD 5: THROMBUS BLOOD CLOT FORMING & TUMBLING DOWN ARTERIAL TUNNEL
# ==============================================================================
def build_clot_world(total_frames: int):
    wall_mat, _ = make_mat("TunnelWall", (0.58, 0.10, 0.08, 1.0), roughness=0.25, coat_weight=0.7, noise_bump=0.28)
    clot_mat, _ = make_mat(
        "ThrombusClot", (0.34, 0.015, 0.015, 1.0), roughness=0.14,
        emission_color=(0.75, 0.06, 0.04, 1.0), emission_strength=0.4, coat_weight=1.0, noise_bump=0.45
    )
    fibrin_mat, _ = make_mat("FibrinMesh", (1.0, 0.78, 0.35, 1.0), roughness=0.2, emission_color=(1.0, 0.75, 0.30, 1.0), emission_strength=1.6)
    rbc_mat, _ = make_mat("TunnelRBC", (0.85, 0.06, 0.04, 1.0), roughness=0.16, coat_weight=0.9)

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1.85, depth=14.0, location=(0.0, 2.0, -0.3))
    tunnel = bpy.context.active_object
    tunnel.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    tunnel.data.materials.append(wall_mat)
    set_smooth(tunnel)

    clot_root = bpy.data.objects.new("ClotRoot", None)
    bpy.context.collection.objects.link(clot_root)
    rng = random.Random(7)
    for i in range(9):
        off = Vector((rng.uniform(-0.32, 0.32), rng.uniform(-0.32, 0.32), rng.uniform(-0.32, 0.32)))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=rng.uniform(0.24, 0.42), location=off)
        lobe = bpy.context.active_object
        lobe.data.materials.append(clot_mat)
        set_smooth(lobe)
        lobe.parent = clot_root

    for i in range(4):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.58, minor_radius=0.022,
            rotation=(i * 0.9, i * 0.7, 0.4),
        )
        strand = bpy.context.active_object
        strand.data.materials.append(fibrin_mat)
        set_smooth(strand)
        strand.parent = clot_root

    clot_root.location = (-0.75, 1.8, -0.55)
    clot_root.rotation_euler = (0.0, 0.0, 0.0)
    clot_root.keyframe_insert(data_path="location", frame=1)
    clot_root.keyframe_insert(data_path="rotation_euler", frame=1)

    clot_root.location = (0.05, -0.6, -0.25)
    clot_root.rotation_euler = (1.6, 2.2, 0.9)
    clot_root.keyframe_insert(data_path="location", frame=total_frames)
    clot_root.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    for k in range(18):
        c = make_biconcave_rbc(f"ClotRBC_{k}", rbc_mat, scale=0.19)
        cx = rng.uniform(-1.1, 1.1)
        cz = rng.uniform(-1.1, 0.5)
        cy0 = rng.uniform(0.5, 6.0)
        c.location = (cx, cy0, cz)
        c.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), 0)
        c.keyframe_insert(data_path="location", frame=1)
        c.location = (cx * 0.85, cy0 - 3.6, cz)
        c.keyframe_insert(data_path="location", frame=total_frames)

    bpy.ops.object.light_add(type='POINT', location=(0.0, 5.5, -0.2))
    pt = bpy.context.active_object
    pt.data.energy = 600.0
    pt.data.color = (1.0, 0.30, 0.18)

    cam = create_camera(bpy.context.scene, lens=36.0)
    animate_camera(cam, (-0.3, -4.4, -0.2), (0.35, -3.5, -0.25), (0.0, 0.4, -0.35), (0.05, -0.4, -0.25), total_frames)


# ==============================================================================
# 3D WORLD 6: ISCHEMIC NEURON NETWORK (GOLD SYNAPSES DIMMING TO SLATE-BLUE)
# ==============================================================================
def build_neurons_world(total_frames: int):
    rng = random.Random(19)
    o2_mat, _ = make_mat("O2Orb", (0.45, 0.88, 1.0, 1.0), roughness=0.1, emission_color=(0.40, 0.85, 1.0, 1.0), emission_strength=3.2)

    positions = [
        (-1.1, 0.2, 0.35), (0.0, -0.3, 0.15), (1.15, 0.4, 0.25),
        (-0.85, -0.2, -0.85), (0.35, 0.3, -0.95), (1.25, -0.3, -0.75),
        (-0.25, 0.6, -1.75), (0.85, 0.1, -1.65),
    ]

    for idx, pos in enumerate(positions):
        n_mat, n_bsdf = make_mat(
            f"NeuronMat_{idx}", (0.95, 0.70, 0.22, 1.0), roughness=0.25,
            emission_color=(1.0, 0.72, 0.18, 1.0), emission_strength=3.6, coat_weight=0.6
        )
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.26, location=pos)
        soma = bpy.context.active_object
        soma.data.materials.append(n_mat)
        set_smooth(soma)

        for b in range(5):
            ang1 = b * (2 * math.pi / 5) + idx * 0.4
            ang2 = rng.uniform(-0.7, 0.7)
            p0 = Vector(pos)
            p1 = p0 + Vector((math.cos(ang1) * 0.55, math.sin(ang2) * 0.45, math.sin(ang1) * 0.55))
            p2 = p1 + Vector((math.cos(ang1 + 0.3) * 0.50, math.sin(ang2) * 0.35, math.sin(ang1 - 0.2) * 0.50))
            make_tube_curve(f"Dend_{idx}_{b}", [p0, p1, p2], 0.032, n_mat)

        dim_start = max(2, int((0.18 + (idx / len(positions)) * 0.48) * total_frames))
        dim_end = min(total_frames, dim_start + max(8, int(total_frames * 0.22)))

        n_bsdf.inputs["Emission Color"].default_value = (1.0, 0.72, 0.18, 1.0)
        n_bsdf.inputs["Emission Strength"].default_value = 3.6
        n_bsdf.inputs["Emission Color"].keyframe_insert(data_path="default_value", frame=dim_start)
        n_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=dim_start)

        n_bsdf.inputs["Emission Color"].default_value = (0.28, 0.38, 0.48, 1.0)
        n_bsdf.inputs["Emission Strength"].default_value = 0.25
        n_bsdf.inputs["Emission Color"].keyframe_insert(data_path="default_value", frame=dim_end)
        n_bsdf.inputs["Emission Strength"].keyframe_insert(data_path="default_value", frame=dim_end)

    for k in range(10):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.075, location=(rng.uniform(-1.5, 1.5), rng.uniform(-0.8, 0.8), rng.uniform(-1.8, 0.5)))
        orb = bpy.context.active_object
        orb.data.materials.append(o2_mat)
        set_smooth(orb)
        orb.scale = (1.0, 1.0, 1.0)
        orb.keyframe_insert(data_path="scale", frame=1)
        orb.scale = (0.01, 0.01, 0.01)
        orb.keyframe_insert(data_path="scale", frame=int(total_frames * 0.78))

    cam = create_camera(bpy.context.scene, lens=38.0)
    animate_camera(cam, (-1.6, -5.6, -0.35), (1.5, -4.8, -0.55), (0.0, 0.0, -0.55), (0.1, 0.0, -0.65), total_frames)


def build_scene_for_shot(shot: dict, fps: int, quality: str = "hd"):
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 6

    if quality == "preview":
        scene.render.resolution_x = 540
        scene.render.resolution_y = 960
        scene.cycles.samples = 12
    else:
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
        scene.cycles.samples = 20

    total_frames = max(12, int(shot["frame_count"]))
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'

    sc_name = shot["scene"]
    if sc_name == "gentle_stretch_3d":
        setup_dark_studio(scene, warm_rim=(0.25, 0.90, 0.72), cool_fill=(0.35, 0.72, 1.0), key_energy=300.0)
    else:
        setup_dark_studio(scene)

    if sc_name in ("cervical_twist_3d", "cervical_strain_3d", "gentle_stretch_3d"):
        build_cervical_world(sc_name, total_frames)
    elif sc_name == "posterior_brain_3d":
        build_posterior_brain_world(total_frames)
    elif sc_name == "arterial_dissection_3d":
        build_dissection_world(total_frames)
    elif sc_name == "thrombus_clot_3d":
        build_clot_world(total_frames)
    elif sc_name == "ischemic_neurons_3d":
        build_neurons_world(total_frames)
    else:
        raise ValueError(f"Unknown Blender scene: {sc_name}")

    return scene, total_frames
