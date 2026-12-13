"""TA Toolkit: technical-artist workspaces, engine presets and batch export.

Add-on anatomy, in reading order:
  blender_manifest.toml  - tells Blender this folder is an extension
  __init__.py (this)     - preferences operator, sidebar panel, register()
  engine.py              - UE5/Unity settings table, FBX presets, batch export
  workspaces.py          - builds the workspace tabs with a timer step machine

Every class Blender should know about is listed in a ``classes`` tuple and
registered in ``register()``; ``unregister()`` undoes it in reverse.
"""

import bpy

from . import engine, workspaces


class TA_OT_preferences(bpy.types.Operator):
    """Turn on the preferences that make learning the Python API easier"""
    bl_idname = "ta.preferences"
    bl_label = "Apply TA Preferences"

    def execute(self, context):
        p = context.preferences
        p.view.show_developer_ui = True       # Developer Extras (Python names, debug)
        p.view.show_tooltips_python = True    # hover a button -> see its bpy path
        p.view.show_statusbar_stats = True    # scene tris/verts in the status bar
        p.edit.undo_steps = 64
        p.filepaths.use_auto_save_temporary_files = True
        p.filepaths.auto_save_time = 2        # minutes
        p.filepaths.save_version = 2          # keep .blend1 / .blend2 backups
        self.report({'INFO'}, "Preferences applied (they auto-save on quit)")
        return {'FINISHED'}


class TA_OT_save_startup(bpy.types.Operator):
    """Save the current tabs and scene as your startup file (same as File > Defaults > Save Startup File)"""
    bl_idname = "ta.save_startup"
    bl_label = "Save as Startup File"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        bpy.ops.wm.save_homefile()
        self.report({'INFO'}, "Startup file saved")
        return {'FINISHED'}


class TA_PT_panel(bpy.types.Panel):
    """Sidebar tab in the 3D viewport (press N, then the 'TA' tab)"""
    bl_label = "TA Toolkit"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "TA"

    def draw(self, context):
        layout = self.layout
        ta = context.scene.ta

        box = layout.box()
        box.label(text="Engine", icon='WORLD')
        box.prop(ta, "engine", expand=True)
        box.operator(engine.TA_OT_apply_engine.bl_idname, icon='CHECKMARK')
        col = box.column(align=True)
        for note in engine.ENGINES[ta.engine]["notes"]:
            col.label(text=note, icon='DOT')

        box = layout.box()
        box.label(text="Export", icon='EXPORT')
        box.prop(ta, "export_dir", text="")
        box.operator(engine.TA_OT_export_selected.bl_idname, icon='MESH_CUBE')

        box = layout.box()
        box.label(text="Retopology", icon='MOD_SHRINKWRAP')
        box.operator(engine.TA_OT_retopo_snapping.bl_idname, icon='SNAP_ON')

        box = layout.box()
        box.label(text="Setup", icon='PREFERENCES')
        box.operator(workspaces.TA_OT_build_workspaces.bl_idname, icon='WORKSPACE')
        box.operator(workspaces.TA_OT_apply_addon_filters.bl_idname, icon='FILTER')
        box.operator(TA_OT_preferences.bl_idname, icon='TOOL_SETTINGS')
        box.operator(TA_OT_save_startup.bl_idname, icon='FILE_TICK')


classes = (*engine.classes, *workspaces.classes,
           TA_OT_preferences, TA_OT_save_startup, TA_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    # Attach our settings to every scene as scene.ta
    bpy.types.Scene.ta = bpy.props.PointerProperty(type=engine.TA_Settings)


def unregister():
    del bpy.types.Scene.ta
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
