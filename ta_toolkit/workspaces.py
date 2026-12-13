"""Builds the technical-artist workspace tabs.

Why this file looks the way it does
-----------------------------------
Adding or switching workspaces does NOT happen immediately inside an operator:
Blender only activates the new workspace on the next pass of its event loop.
Splitting areas and setting views also needs the workspace to be the active
one in the window. So the build is a small *step machine* run by
``bpy.app.timers``: each step does one thing, then returns how many seconds to
wait before the next step, giving Blender time to catch up.

Fresh "standard" layouts come from Blender's factory startup file. It isn't
shipped as a .blend, so we generate it once with a background Blender
(``blender -b --factory-startup``) and cache it.
"""

import subprocess
from pathlib import Path

import bpy

# ---------------------------------------------------------------------------
# The plan: (tab name, factory template it starts from, configure function)
# Edit this list to add/remove/reorder tabs.
# ---------------------------------------------------------------------------

def _views3d(screen):
    return [a for a in screen.areas if a.type == 'VIEW_3D']


def _window_region(area):
    return next(r for r in area.regions if r.type == 'WINDOW')


def _game_viewport(space):
    """Shared 3D-viewport defaults for game-asset work."""
    space.clip_start = 0.01            # 1 cm
    space.clip_end = 1000.0            # 1 km
    space.overlay.show_stats = True    # tris/verts counter in the corner


def _split(win, screen, area, direction, factor):
    with bpy.context.temp_override(window=win, screen=screen, area=area,
                                   region=_window_region(area)):
        bpy.ops.screen.area_split(direction=direction, factor=factor)


def configure_modeling(win, screen):
    """Outliner | Top/Front/Right stack | main perspective | Properties.

    Starts from the factory Modeling tab:
        [ 3D view            ][ Outliner   ]
        [                    ][ Properties ]

    This is a generator: every ``yield`` hands control back to Blender for a
    redraw. A freshly split area has no real position/size until it has been
    drawn, so we never read area.x / area.y right after a split.
    """
    # 1. Close the Outliner so Properties fills the whole right column.
    outliner = next(a for a in screen.areas if a.type == 'OUTLINER')
    with bpy.context.temp_override(window=win, screen=screen, area=outliner):
        bpy.ops.screen.area_close()
    yield 0.25

    # 2. Split a thin strip off the left of the 3D view -> becomes the Outliner.
    _split(win, screen, _views3d(screen)[0], 'VERTICAL', 0.10)
    yield 0.25
    min(_views3d(screen), key=lambda a: a.x).ui_type = 'OUTLINER'
    yield 0.25

    # 3. Split the ortho column off the left of the remaining 3D view.
    _split(win, screen, _views3d(screen)[0], 'VERTICAL', 0.22)
    yield 0.25
    column = min(_views3d(screen), key=lambda a: a.x)
    column_x = column.x                       # remember the number, not the area

    def stack():
        return sorted((a for a in _views3d(screen) if a.x == column_x),
                      key=lambda a: a.y)      # bottom -> top

    # 4. Cut the column into three stacked views.
    _split(win, screen, column, 'HORIZONTAL', 0.333)
    yield 0.25
    _split(win, screen, stack()[-1], 'HORIZONTAL', 0.5)   # split the upper part
    yield 0.25
    bottom, middle, top = stack()

    # 5. Point each view and set shared viewport defaults.
    for area, axis in ((top, 'TOP'), (middle, 'FRONT'), (bottom, 'RIGHT')):
        with bpy.context.temp_override(window=win, screen=screen, area=area,
                                       region=_window_region(area)):
            bpy.ops.view3d.view_axis(type=axis)
        area.spaces.active.show_region_ui = False      # keep side views clean
    for area in _views3d(screen):
        _game_viewport(area.spaces.active)
    main = max(_views3d(screen), key=lambda a: a.width)
    main.spaces.active.show_region_ui = True           # N-panel on the main view


def configure_retopology(win, screen):
    """Factory Modeling + retopology overlay (faces shaded, wires on top)."""
    for area in _views3d(screen):
        sp = area.spaces.active
        _game_viewport(sp)
        sp.overlay.show_retopology = True
        sp.show_region_ui = True


def configure_uv(win, screen):
    """Factory UV Editing, with the UV sidebar open (texel density tools live there)."""
    for area in screen.areas:
        if area.type == 'IMAGE_EDITOR':
            area.spaces.active.show_region_ui = True
        elif area.type == 'VIEW_3D':
            _game_viewport(area.spaces.active)


def configure_bake(win, screen):
    """From factory Shading: solid viewport (no live EEVEE while baking), N-panel open."""
    for area in _views3d(screen):
        sp = area.spaces.active
        _game_viewport(sp)
        sp.shading.type = 'SOLID'
        sp.show_region_ui = True


def configure_standard(win, screen):
    """Standard factory layout, only game-scale viewport defaults applied."""
    for area in _views3d(screen):
        _game_viewport(area.spaces.active)


PLAN = [
    # tab name        factory template   configure
    ("Modeling",      "Modeling",        configure_modeling),
    ("Retopology",    "Modeling",        configure_retopology),
    ("UV Editing",    "UV Editing",      configure_uv),
    ("Texture Paint", "Texture Paint",   configure_standard),
    ("Shading",       "Shading",         configure_standard),
    ("Bake/Export",   "Shading",         configure_bake),
    ("Geometry Nodes", "Geometry Nodes", configure_standard),
    ("Scripting",     "Scripting",       configure_standard),
    ("Rendering",     "Rendering",       configure_standard),
]

# ---------------------------------------------------------------------------
# Per-tab add-on filter (Properties > Tool > Workspace > Filter Add-ons).
# Only the listed add-ons show their panels/menus/tools in that tab. They stay
# loaded either way; this just declutters. Tabs not listed show everything.
# Names are add-on module names (Preferences > Add-ons shows them with
# Developer Extras on); extensions are "bl_ext.<repository>.<id>".
# ---------------------------------------------------------------------------
UD, BO = "bl_ext.user_default.", "bl_ext.blender_org."
ALWAYS = [UD + "ta_toolkit", "node_wrangler"]
ADDON_FILTER = {
    "Modeling":      [UD + "BoxCutter", UD + "hardops", UD + "fluent", "DECALmachine",
                      BO + "looptools", BO + "f2", BO + "EdgeFlow",
                      BO + "proceduraltiles", UD + "perspective_plotter"],
    "Retopology":    [BO + "looptools", BO + "f2", BO + "EdgeFlow"],
    "UV Editing":    [BO + "texel_density_checker", BO + "looptools"],
    "Texture Paint": [UD + "ucupaint", UD + "me_texture_kit"],
    "Shading":       [UD + "ucupaint", BO + "proceduraltiles",
                      "DECALmachine"],
    "Bake/Export":   [UD + "bakemaster_extension", BO + "texel_density_checker"],
}


def apply_addon_filter(win, workspace):
    """Turn on Filter Add-ons for one tab and tick its add-ons.

    Edits workspace.owner_ids directly. (The wm.owner_enable operator the UI
    uses always acts on the window's *active* tab, so it can't set up others.)
    """
    wanted = ADDON_FILTER.get(workspace.name)
    workspace.owner_ids.clear()                  # start clean
    if wanted is None:
        workspace.use_filter_by_owner = False
        return
    for owner in ALWAYS + wanted:
        workspace.owner_ids.new(owner)
    workspace.use_filter_by_owner = True


class TA_OT_apply_addon_filters(bpy.types.Operator):
    """Re-apply the per-tab add-on filters without rebuilding the layouts"""
    bl_idname = "ta.apply_addon_filters"
    bl_label = "Apply Add-on Filters"

    def execute(self, context):
        for ws in bpy.data.workspaces:
            apply_addon_filter(context.window, ws)
        self.report({'INFO'}, "Per-tab add-on filters applied")
        return {'FINISHED'}


# Tabs removed by a build (anything else you add yourself is left alone).
REMOVE = {"Layout", "Sculpting", "Animation", "Compositing"}


# ---------------------------------------------------------------------------
# Factory template
# ---------------------------------------------------------------------------

def factory_template():
    """Path to a cached copy of Blender's factory startup file (built on first use)."""
    folder = Path(bpy.utils.extension_path_user(__package__, path="templates", create=True))
    path = folder / f"factory_{bpy.app.version[0]}.{bpy.app.version[1]}.blend"
    if not path.exists():
        # --factory-startup ignores your prefs and add-ons, so this is quick and
        # can't hang on GPU-only add-ons.
        subprocess.run(
            [bpy.app.binary_path, "-b", "--factory-startup", "--python-expr",
             "import bpy, sys; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])",
             "--", str(path)],
            check=True, capture_output=True, timeout=120)
    return str(path)


# ---------------------------------------------------------------------------
# Step machine
# ---------------------------------------------------------------------------

class _Builder:
    def __init__(self, report):
        self.report = report
        self.win = bpy.context.window_manager.windows[0]
        self.steps = []
        self.template = factory_template()
        ws = bpy.data.workspaces
        # Park every tab we will replace or remove under a temporary name.
        self.old = []
        for w in list(ws):
            if w.name in REMOVE or w.name in {name for name, _, _ in PLAN}:
                w.name = "_old_" + w.name
                self.old.append(w.name)
        for name, template, configure in PLAN:
            self.steps += [lambda t=template: self.append(t),
                           lambda n=name, t=template, c=configure: self.configure(n, t, c)]
        self.steps += [self.cleanup, self.order]

    def append(self, template):
        self.before = set(bpy.data.workspaces.keys())
        with bpy.context.temp_override(window=self.win):
            bpy.ops.workspace.append_activate(idname=template, filepath=self.template)
        return 0.5

    def configure(self, name, template, configure):
        ws = bpy.data.workspaces
        new = (set(ws.keys()) - self.before).pop()
        if self.win.workspace.name != new:          # make sure it really is active
            self.win.workspace = ws[new]
            self.steps.insert(0, lambda: self.configure(name, template, configure))
            return 0.5
        ws[new].name = name
        apply_addon_filter(self.win, ws[name])
        result = configure(self.win, self.win.screen)
        if hasattr(result, "__next__"):
            # A configure function that contains `yield` is a generator: run it
            # one chunk per timer tick, waiting the number of seconds it yields.
            self.steps.insert(0, lambda: self._advance(result))
        return 0.3

    def _advance(self, gen):
        try:
            delay = next(gen)
        except StopIteration:
            return 0.3
        self.steps.insert(0, lambda: self._advance(gen))
        return delay

    def cleanup(self):
        ws = bpy.data.workspaces
        self.win.workspace = ws[PLAN[0][0]]
        self.steps.insert(0, self._remove_old)
        return 0.5

    def _remove_old(self):
        ws = bpy.data.workspaces
        bpy.data.batch_remove([ws[n] for n in self.old if n in ws])
        return 0.3

    def order(self):
        ws = bpy.data.workspaces
        for name, _, _ in PLAN:
            with bpy.context.temp_override(window=self.win, workspace=ws[name]):
                bpy.ops.workspace.reorder_to_back()
        self.win.workspace = ws[PLAN[0][0]]
        self.report(f"Built {len(PLAN)} TA workspaces")
        return None

    def tick(self):
        """Timer callback: run one step, return the delay before the next."""
        if not self.steps:
            return None
        step = self.steps.pop(0)
        try:
            delay = step()
        except Exception as e:                       # stop cleanly, say why
            print("TA_TOOLKIT build failed:", repr(e))
            self.report(f"Workspace build failed: {e}")
            return None
        return delay          # None ends the timer


class TA_OT_build_workspaces(bpy.types.Operator):
    """Replace the workspace tabs with the TA layout (Modeling, Retopology, UV, Bake/Export...)"""
    bl_idname = "ta.build_workspaces"
    bl_label = "Build TA Workspaces"
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        def report(msg):
            print("TA_TOOLKIT", msg)
        builder = _Builder(report)
        bpy.app.timers.register(builder.tick, first_interval=0.2)
        self.report({'INFO'}, "Building workspaces... (watch the tabs)")
        return {'FINISHED'}


classes = (TA_OT_build_workspaces, TA_OT_apply_addon_filters)
