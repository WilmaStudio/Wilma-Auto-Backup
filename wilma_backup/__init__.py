bl_info = {
    "name": "Wilma Backup",
    "author": "Wilma Studio - wilmastudio.co",
    "version": (1, 1, 2),
    "blender": (4, 2, 0),
    "location": "Preferences > Save & Load > Wilma Backup",
    "description": "Timed automatic backups for every project",
    "doc_url": "https://wilmastudio.co",
    "category": "System",
}

import os
import re
from datetime import datetime

import bpy
import bpy.utils.previews
from bpy.app.handlers import persistent

SITE = "https://wilmastudio.co"
STAMP = r"_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}"

_busy = False      # True while we are writing a backup
_retries = 0       # waits caused by a running tool (sculpt, transform...)
_first = True      # take one backup right after Blender / a project opens
_changed = False   # something changed since the last backup
_last = ""         # result of the last backup, shown in the UI
_icons = None      # colored icons


def icon(name):
    return _icons[name].icon_id if _icons and name in _icons else 0


def set_last(text):
    global _last
    _last = text
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'PREFERENCES':
                area.tag_redraw()


def get_prefs():
    addon = bpy.context.preferences.addons.get(__name__)
    return addon.preferences if addon else None


def default_folder():
    return os.path.join(os.path.expanduser("~"), "Documents", "Blender Backups")


def target_info():
    """Return (backup folder, project name) for the open file."""
    prefs = get_prefs()
    path = bpy.data.filepath
    custom = bpy.path.abspath(prefs.folder) if prefs.folder else default_folder()
    if not path:
        return custom, "Untitled"

    directory = os.path.dirname(path)
    name = os.path.splitext(os.path.basename(path))[0]
    # An opened backup file: keep its original name and avoid Backup/Backup
    match = re.match(r"^(.*)" + STAMP + r"$", name)
    if match:
        name = match.group(1)
        if os.path.basename(directory) == "Backup":
            directory = os.path.dirname(directory)

    if prefs.next_to_project:
        return os.path.join(directory, "Backup"), name
    return custom, name


def list_backups():
    """Backups of the current project, newest first."""
    folder, name = target_info()
    pattern = re.compile("^" + re.escape(name) + STAMP + r"\.blend$")
    try:
        files = [f for f in os.listdir(folder) if pattern.match(f)]
    except OSError:
        return []
    return [os.path.join(folder, f) for f in sorted(files, reverse=True)]


def clear_status():
    workspace = bpy.context.window_manager.windows[0].workspace if bpy.context.window_manager.windows else None
    if workspace:
        workspace.status_text_set(None)
    return None


def show_status(text):
    windows = bpy.context.window_manager.windows
    if not windows:
        return
    windows[0].workspace.status_text_set(text)
    if bpy.app.timers.is_registered(clear_status):
        bpy.app.timers.unregister(clear_status)
    bpy.app.timers.register(clear_status, first_interval=5.0)


def make_backup():
    """Save a copy of the open project. The working file is not changed."""
    global _busy, _changed
    prefs = get_prefs()
    if prefs is None or _busy:
        return False

    _busy = True
    try:
        folder, name = target_info()
        os.makedirs(folder, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        target = os.path.join(folder, f"{name}_{stamp}.blend")
        args = dict(filepath=target, copy=True, compress=prefs.compress)

        windows = bpy.context.window_manager.windows
        if windows:
            with bpy.context.temp_override(window=windows[0]):
                bpy.ops.wm.save_as_mainfile(**args)
        else:
            bpy.ops.wm.save_as_mainfile(**args)

        # Remove the oldest backups of this project only
        for old in list_backups()[prefs.max_backups:]:
            try:
                os.remove(old)
            except OSError:
                pass

        _changed = False
        set_last(f"Last backup  {datetime.now():%H:%M:%S}")
        show_status(f"Wilma Backup: saved {os.path.basename(target)}")
        return True
    except (OSError, RuntimeError) as error:
        set_last("Last backup failed - check the folder")
        show_status(f"Wilma Backup FAILED: {error}")
        print("Wilma Backup:", error)
        return False
    finally:
        _busy = False


def backup_tick():
    global _retries, _first
    prefs = get_prefs()
    if prefs is None:
        return 5.0      # Blender is still starting, try again
    interval = prefs.minutes * 60.0
    if not prefs.enabled:
        return interval

    # Don't save in the middle of a stroke or transform (wait up to 1 minute)
    running = any(len(getattr(w, "modal_operators", ())) for w in bpy.context.window_manager.windows)
    if running and _retries < 6:
        _retries += 1
        return 10.0
    _retries = 0

    # Always on open; afterwards only if something changed (no identical copies)
    if _first or _changed:
        if make_backup():
            _first = False
    return interval


def start_timer(delay):
    if bpy.app.timers.is_registered(backup_tick):
        bpy.app.timers.unregister(backup_tick)
    bpy.app.timers.register(backup_tick, first_interval=delay, persistent=True)


def on_interval_changed(self, context):
    start_timer(self.minutes * 60.0)


@persistent
def on_load(*_):
    global _first, _retries
    _first, _retries = True, 0
    start_timer(3.0)


@persistent
def on_change(*_):
    global _changed
    _changed = True


@persistent
def on_save(*_):
    prefs = get_prefs()
    if not _busy and prefs and prefs.enabled and prefs.backup_on_save:
        make_backup()


class WILMA_OT_backup_now(bpy.types.Operator):
    bl_idname = "wilma_backup.now"
    bl_label = "Backup Now"

    def execute(self, context):
        if not make_backup():
            self.report({'ERROR'}, "Backup failed (check the folder path)")
            return {'CANCELLED'}
        self.report({'INFO'}, "Backup saved")
        return {'FINISHED'}


class WILMA_OT_open_folder(bpy.types.Operator):
    bl_idname = "wilma_backup.open_folder"
    bl_label = "Open Backup Folder"

    def execute(self, context):
        folder, _ = target_info()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        bpy.ops.wm.path_open(filepath=folder)
        return {'FINISHED'}


class WILMA_OT_open_backup(bpy.types.Operator):
    bl_idname = "wilma_backup.open_file"
    bl_label = "Open"

    filepath: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        # INVOKE lets Blender ask about unsaved changes first
        bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=self.filepath,
                                 display_file_selector=False)
        return {'FINISHED'}


def draw_settings(layout, prefs):
    row = layout.row()
    row.scale_y = 1.8
    row.prop(prefs, "enabled", toggle=True, icon_value=icon("logo"),
             text="Auto Backup  ON" if prefs.enabled else "Auto Backup  OFF")

    body = layout.column()
    body.active = prefs.enabled

    row = body.row()
    row.scale_y = 1.4
    for name, key, label in (("clock", "minutes", "Minutes"), ("stack", "max_backups", "Keep")):
        part = row.row(align=True)
        part.label(text="", icon_value=icon(name))
        part.prop(prefs, key, text=label)

    row = body.row(align=True)
    row.scale_y = 1.4
    row.label(text="", icon_value=icon("folder"))
    row.prop(prefs, "folder", text="")
    body.prop(prefs, "next_to_project")

    row = layout.row()
    row.scale_y = 1.4
    row.operator("wilma_backup.now", icon_value=icon("now"))
    row.operator("wilma_backup.open_folder", text="Open Folder", icon_value=icon("open"))

    row = layout.row()
    row.prop(prefs, "show_more", emboss=False, text="More",
             icon='DOWNARROW_HLT' if prefs.show_more else 'RIGHTARROW')
    sub = row.row()
    sub.alignment = 'RIGHT'
    sub.label(text=_last)
    if not prefs.show_more:
        return

    box = layout.box()
    box.prop(prefs, "backup_on_save")
    box.prop(prefs, "compress")
    for path in list_backups()[:prefs.max_backups]:
        date, time = os.path.basename(path)[:-6].rsplit("_", 2)[1:]
        row = box.row()
        row.label(text=f"{date}   {time.replace('-', ':')}", icon_value=icon("clock"))
        row.operator("wilma_backup.open_file", text="Open").filepath = path


def draw_credit(layout):
    row = layout.row()
    row.alignment = 'CENTER'
    row.scale_y = 0.8
    row.operator("wm.url_open", text="Wilma Studio  ·  wilmastudio.co", emboss=False).url = SITE


class WilmaBackupPreferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    enabled: bpy.props.BoolProperty(name="Auto Backup", default=True)
    minutes: bpy.props.IntProperty(
        name="Every (minutes)", default=5, min=1, max=240, update=on_interval_changed)
    max_backups: bpy.props.IntProperty(
        name="Keep (backups)", default=5, min=1, max=200)
    next_to_project: bpy.props.BoolProperty(
        name="Save next to the project (in a Backup folder)",
        description="Saved projects go to a 'Backup' folder beside the .blend file",
        default=False)
    folder: bpy.props.StringProperty(
        name="Backup Folder", subtype='DIR_PATH', default=default_folder())
    backup_on_save: bpy.props.BoolProperty(name="Also backup on every Save", default=True)
    show_more: bpy.props.BoolProperty(name="More", default=False)
    compress: bpy.props.BoolProperty(
        name="Compress files", description="Smaller backup files", default=True)

    def draw(self, context):
        draw_settings(self.layout, self)
        draw_credit(self.layout)


class WILMA_PT_backup(bpy.types.Panel):
    bl_label = "Wilma Backup"
    bl_idname = "WILMA_PT_backup"
    bl_space_type = 'PREFERENCES'
    bl_region_type = 'WINDOW'
    bl_context = "save_load"
    bl_order = -1

    def draw(self, context):
        prefs = get_prefs()
        layout = self.layout
        draw_settings(layout, prefs)
        draw_credit(layout)


CLASSES = (
    WilmaBackupPreferences,
    WILMA_OT_backup_now,
    WILMA_OT_open_folder,
    WILMA_OT_open_backup,
    WILMA_PT_backup,
)


def register():
    global _icons
    _icons = bpy.utils.previews.new()
    folder = os.path.join(os.path.dirname(__file__), "icons")
    for name in ("logo", "clock", "stack", "folder", "now", "open"):
        path = os.path.join(folder, name + ".png")
        if os.path.isfile(path):
            _icons.load(name, path, 'IMAGE')
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.app.handlers.load_post.append(on_load)
    bpy.app.handlers.save_post.append(on_save)
    bpy.app.handlers.depsgraph_update_post.append(on_change)
    bpy.app.handlers.undo_post.append(on_change)
    start_timer(3.0)


def unregister():
    global _icons
    if _icons:
        bpy.utils.previews.remove(_icons)
        _icons = None
    for timer in (backup_tick, clear_status):
        if bpy.app.timers.is_registered(timer):
            bpy.app.timers.unregister(timer)
    bpy.app.handlers.load_post.remove(on_load)
    bpy.app.handlers.save_post.remove(on_save)
    bpy.app.handlers.depsgraph_update_post.remove(on_change)
    bpy.app.handlers.undo_post.remove(on_change)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
