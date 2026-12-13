# TA Toolkit (Blender add-on)

Your own add-on for technical-artist work: workspace tabs, UE5/Unity presets, batch FBX export.
Find it in the 3D viewport sidebar: press **N**, then open the **TA** tab.

## What it does

| Button | Does |
|---|---|
| Engine: UE5 / Unity, then **Apply Engine Settings** | Metric units (metres), bake normal format (UE5 = DirectX Y-, Unity = OpenGL Y+), Standard colour view. Also writes **TA UE5** / **TA Unity** presets to File > Export > FBX. |
| **Export Selected (one FBX each)** | Each selected top-level object (and its children) goes to its own `<name>.fbx` at the world origin, in the Export Folder (default `//export/` = next to the .blend). |
| **Retopo Snapping** | Snap to the high-poly surface (face project, not to itself). Pair it with the Retopology tab's overlay. |
| **Build TA Workspaces** | Rebuilds the tabs: Modeling, Retopology, UV Editing, Texture Paint, Shading, Bake/Export, Geometry Nodes, Scripting, Rendering. |
| **Apply Add-on Filters** | Per-tab add-on visibility from `ADDON_FILTER` in `workspaces.py` (also applied by Build). Edit the table, Reload Scripts, click this. |
| **Apply TA Preferences** | Developer Extras, Python tooltips, status-bar stats, 2-minute autosave, 2 backup versions. |
| **Save as Startup File** | Same as File > Defaults > Save Startup File. |

## Files (read in this order)

1. `ta_toolkit/blender_manifest.toml`: extension metadata.
2. `ta_toolkit/__init__.py`: panel, small operators, `register()`.
3. `ta_toolkit/engine.py`: the `ENGINES` table, FBX presets, batch export, snapping.
4. `ta_toolkit/workspaces.py`: the `PLAN` list of tabs, plus a timer-driven step machine that builds them.
   Look at why `configure_modeling` uses `yield`: Blender only updates new areas after a redraw.

## Development loop

The add-on folder is symlinked into Blender, so edits here are live:

    ~/.config/blender/5.3/extensions/user_default/ta_toolkit -> /mnt/projects/Blender_Addons/ta_toolkit/ta_toolkit

After editing, use **F3 > Reload Scripts** (or restart Blender). Turn on **Window > Toggle System Console**,
or start Blender from Konsole, to see `print()` output and errors.

Ideas to extend: texel-density target per engine, `SM_`/`UCX_` naming checker, LOD generator (Decimate),
bake-cage helper, a Unity export path that applies transforms, and a Maya version with `maya.cmds`.
