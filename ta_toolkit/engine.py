"""Game-engine presets (UE5 / Unity) and per-object batch FBX export.

Everything engine-specific lives in the ENGINES table, so comparing the two
engines is just reading one dictionary against the other.
"""

from pathlib import Path

import bpy

ENGINES = {
    "UE5": {
        # DirectX normal maps: green channel points DOWN (Y-).
        "bake_normal": ('POS_X', 'NEG_Y', 'POS_Z'),
        "fbx": dict(
            apply_scale_options='FBX_SCALE_UNITS',   # Blender metres -> UE centimetres
            axis_forward='-Z', axis_up='Y',          # UE's FBX importer converts axes
            bake_space_transform=False,
        ),
        "notes": [
            "Normal maps: DirectX (Y-)",
            "Pack ORM: R=AO  G=Roughness  B=Metallic",
            "Name meshes SM_, collision UCX_SM_<name>_00",
        ],
    },
    "Unity": {
        # OpenGL normal maps: green channel points UP (Y+), Blender's default.
        "bake_normal": ('POS_X', 'POS_Y', 'POS_Z'),
        "fbx": dict(
            apply_scale_options='FBX_SCALE_ALL',     # keeps scale at 1 in Unity
            axis_forward='-Z', axis_up='Y',
            bake_space_transform=True,               # avoids the -90° X rotation
        ),
        "notes": [
            "Normal maps: OpenGL (Y+)",
            "URP/HDRP Lit: Metallic in R, Smoothness in A",
            "Smoothness = 1 - Roughness",
        ],
    },
}

# FBX settings shared by both engines (static meshes, optional skeleton).
FBX_COMMON = dict(
    use_selection=True,
    object_types={'MESH', 'ARMATURE', 'EMPTY'},
    use_mesh_modifiers=True,
    mesh_smooth_type='FACE',        # write smoothing groups (engines warn without them)
    use_tspace=True,                # tangents, so the engine matches your bake
    add_leaf_bones=False,           # no extra "_end" bones on skeletons
    bake_anim=False,
    path_mode='AUTO',
    global_scale=1.0,
    apply_unit_scale=True,
)


def engine_items(self, context):
    return [(k, k, f"{k} conventions") for k in ENGINES]


class TA_Settings(bpy.types.PropertyGroup):
    """Stored per scene, so each .blend remembers its target engine."""
    engine: bpy.props.EnumProperty(name="Engine", items=engine_items)
    export_dir: bpy.props.StringProperty(
        name="Export Folder", subtype='DIR_PATH', default="//export/",
        description="// means 'next to this .blend file'")


class TA_OT_apply_engine(bpy.types.Operator):
    """Set units, bake normal format and colour management for the chosen engine,
    and write matching FBX export presets"""
    bl_idname = "ta.apply_engine"
    bl_label = "Apply Engine Settings"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        eng = ENGINES[scene.ta.engine]

        us = scene.unit_settings
        us.system, us.scale_length, us.length_unit = 'METRIC', 1.0, 'METERS'

        bake = scene.render.bake
        bake.normal_r, bake.normal_g, bake.normal_b = eng["bake_normal"]

        # 'Standard' shows texture colours like Painter and game engines do;
        # the default AgX shifts hues, which misleads when authoring albedo.
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'

        write_fbx_presets()
        self.report({'INFO'}, f"{scene.ta.engine} settings applied")
        return {'FINISHED'}


def write_fbx_presets():
    """Write 'TA UE5' / 'TA Unity' presets for File > Export > FBX.

    A Blender operator preset is just a .py file that sets ``op.<property>``.
    """
    folder = Path(bpy.utils.user_resource(
        'SCRIPTS', path="presets/operator/export_scene.fbx", create=True))
    for name, eng in ENGINES.items():
        lines = ["import bpy", "op = bpy.context.active_operator", ""]
        for key, value in {**FBX_COMMON, **eng["fbx"]}.items():
            lines.append(f"op.{key} = {value!r}")
        (folder / f"TA {name}.py").write_text("\n".join(lines) + "\n")


class TA_OT_export_selected(bpy.types.Operator):
    """Export each selected object to its own FBX, named after the object,
    with the active engine's settings. Objects are exported at the world origin"""
    bl_idname = "ta.export_selected"
    bl_label = "Export Selected (one FBX each)"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and context.selected_objects

    def execute(self, context):
        scene = context.scene
        out = Path(bpy.path.abspath(scene.ta.export_dir))
        out.mkdir(parents=True, exist_ok=True)
        settings = {**FBX_COMMON, **ENGINES[scene.ta.engine]["fbx"]}

        chosen = [o for o in context.selected_objects if o.parent is None]
        exported = []
        for obj in chosen:
            # Temporarily select only this object (plus its children) at the origin,
            # export it, then put everything back.
            saved_loc = obj.location.copy()
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            for child in obj.children_recursive:
                child.select_set(True)
            obj.location = (0.0, 0.0, 0.0)
            try:
                path = out / f"{bpy.path.clean_name(obj.name)}.fbx"
                bpy.ops.export_scene.fbx(filepath=str(path), **settings)
                exported.append(path.name)
            finally:
                obj.location = saved_loc

        for obj in chosen:
            obj.select_set(True)
        self.report({'INFO'}, f"Exported {len(exported)} FBX to {out}")
        return {'FINISHED'}


class TA_OT_retopo_snapping(bpy.types.Operator):
    """Snap new geometry onto the surface of the high-poly mesh (retopology setup)"""
    bl_idname = "ta.retopo_snapping"
    bl_label = "Retopo Snapping"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ts = context.scene.tool_settings
        ts.use_snap = True
        ts.snap_elements = {'FACE_PROJECT'}
        ts.use_snap_self = False            # don't snap to the mesh you're building
        ts.use_snap_backface_culling = True
        self.report({'INFO'}, "Snapping: project onto faces")
        return {'FINISHED'}


classes = (TA_Settings, TA_OT_apply_engine, TA_OT_export_selected, TA_OT_retopo_snapping)
