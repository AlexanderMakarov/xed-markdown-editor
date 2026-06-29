"""Markdown Editor plugin for xed.

Adds Markdown editing helpers with configurable hotkeys:
  - Toggle task checkbox   (- [ ] <-> - [x])
  - Bold / Italic / Strikethrough   (wrap or unwrap the selection)
  - Jump to next / previous heading

Shortcuts are editable in xed > Preferences > Plugins > Markdown Editor >
Preferences. They are stored in ~/.config/xed-markdown-editor/keys.json and
rebound live via the global GtkAccelMap.
"""

import gettext
import os

import gi
gi.require_version("PeasGtk", "1.0")

from gi.repository import GObject, Gdk, Gtk, Xed, PeasGtk

from . import bufops, config, configui

gettext.install("xed")

# A separate top-level "Markdown" menu so the items don't crowd View.
MENU_NAME = "MarkdownMenu"
MENU_ACTION = "MarkdownMenuAction"
PREFS_ACTION = "MdPreferences"

# Opt-in diagnostics: only logs when this sentinel file exists. Clean by default.
_DEBUG_SENTINEL = os.path.expanduser("~/.config/xed-markdown-editor/DEBUG")
_DEBUG_LOG = "/tmp/mdeditor-debug.log"


def _debug(msg):
    if not os.path.exists(_DEBUG_SENTINEL):
        return
    try:
        with open(_DEBUG_LOG, "a") as f:
            f.write(msg.rstrip() + "\n")
    except OSError:
        pass


def _accelmap_dump():
    lines = []
    for spec in config.ACTIONS:
        path = config.accel_path(spec["name"])
        found, key = Gtk.AccelMap.lookup_entry(path)
        lines.append("  %s -> found=%s %s" % (
            path, found,
            Gtk.accelerator_name(key.accel_key, key.accel_mods)
            if found else "-"))
    return "\n".join(lines)


def _apply_accel(action_name, accel_str):
    """Force the AccelMap entry for an action to `accel_str` (live, global)."""
    key, mods = Gtk.accelerator_parse(accel_str)
    path = config.accel_path(action_name)
    # add_entry is a no-op if the path already exists; change_entry then wins.
    Gtk.AccelMap.add_entry(path, key, mods)
    Gtk.AccelMap.change_entry(path, key, mods, True)


class MarkdownEditorPlugin(GObject.Object, Xed.WindowActivatable,
                           PeasGtk.Configurable):
    __gtype_name__ = "MarkdownEditorPlugin"

    window = GObject.property(type=Xed.Window)

    def __init__(self):
        GObject.Object.__init__(self)

    # ---- lifecycle ----------------------------------------------------

    def do_activate(self):
        try:
            self._activate()
            _debug("do_activate OK; accelmap dump:\n" + _accelmap_dump())
        except Exception:
            import traceback
            _debug("do_activate EXCEPTION:\n" + traceback.format_exc())
            raise

    def _activate(self):
        keys = config.load()
        manager = self.window.get_ui_manager()

        self._action_group = Gtk.ActionGroup(name=config.GROUP)

        menu_action = Gtk.Action(name=MENU_ACTION, label=_("_Markdown"))
        self._action_group.add_action(menu_action)

        for spec in config.ACTIONS:
            action = Gtk.Action(name=spec["name"], label=_(spec["label"]),
                                tooltip=_(spec["tip"]))
            action.connect("activate", self._on_action, spec["handler"])
            accel = keys.get(spec["key"]) or spec["accel"]
            self._action_group.add_action_with_accel(action, accel)

        prefs_action = Gtk.Action(name=PREFS_ACTION,
                                  label=_("Plugin _Preferences…"),
                                  tooltip=_("Edit Markdown Editor shortcuts"))
        prefs_action.connect("activate", self._on_preferences)
        self._action_group.add_action(prefs_action)

        manager.insert_action_group(self._action_group)

        self._ui_id = manager.new_merge_id()
        manager.add_ui(self._ui_id, "/MenuBar", MENU_NAME, MENU_ACTION,
                       Gtk.UIManagerItemType.MENU, False)
        for spec in config.ACTIONS:
            manager.add_ui(self._ui_id, "/MenuBar/" + MENU_NAME,
                           spec["name"], spec["name"],
                           Gtk.UIManagerItemType.MENUITEM, False)
        manager.add_ui(self._ui_id, "/MenuBar/" + MENU_NAME,
                       "MdPrefsSep", None,
                       Gtk.UIManagerItemType.SEPARATOR, False)
        manager.add_ui(self._ui_id, "/MenuBar/" + MENU_NAME,
                       PREFS_ACTION, PREFS_ACTION,
                       Gtk.UIManagerItemType.MENUITEM, False)

        # Make sure any pre-existing AccelMap entries match the saved config.
        for spec in config.ACTIONS:
            _apply_accel(spec["name"], keys.get(spec["key"]) or spec["accel"])

        # Force proxy/accelerator creation now rather than on next idle, so the
        # menu shows the accelerator labels immediately.
        manager.ensure_update()

        # Trigger via the window's key-press-event, which fires *before* the
        # default handler propagates the key to the GtkSourceView. UIManager
        # accelerators fire only *after* propagation, so any combo the view
        # binds (Ctrl+Shift+PageUp/Down selection, etc.) would otherwise be
        # eaten before the accelerator runs. The menu accelerators above remain
        # for display; this is the actual trigger.
        self._bindings_mtime = None
        self._binding_map = {}
        self._key_handler_id = self.window.connect(
            "key-press-event", self._on_key_press)

    def do_deactivate(self):
        if getattr(self, "_key_handler_id", None):
            self.window.disconnect(self._key_handler_id)
            self._key_handler_id = None
        manager = self.window.get_ui_manager()
        manager.remove_ui(self._ui_id)
        manager.remove_action_group(self._action_group)
        manager.ensure_update()

    def do_update_state(self):
        self._action_group.set_sensitive(
            self.window.get_active_document() is not None)

    # ---- dispatch -----------------------------------------------------

    # Modifiers that mark a "command" combo; plain typing (none of these) bails
    # fast without touching the binding map.
    _COMMAND_MODS = (Gdk.ModifierType.CONTROL_MASK
                     | Gdk.ModifierType.MOD1_MASK
                     | Gdk.ModifierType.SUPER_MASK)

    def _get_bindings(self):
        """{(lowercased keyval, mods int): handler} — refreshed when config changes."""
        path = config.config_path()
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0
        if mtime != self._bindings_mtime:
            self._bindings_mtime = mtime
            keys = config.load()
            self._binding_map = {}
            for spec in config.ACTIONS:
                accel = keys.get(spec["key"]) or spec["accel"]
                if not accel:
                    continue
                akey, amods = Gtk.accelerator_parse(accel)
                if akey == 0:
                    continue
                self._binding_map[(Gdk.keyval_to_lower(akey),
                                   int(amods))] = spec["handler"]
        return self._binding_map

    def _on_key_press(self, window, event):
        mods = event.state & Gtk.accelerator_get_default_mod_mask()
        if not (mods & self._COMMAND_MODS):
            return False
        handler = self._get_bindings().get(
            (Gdk.keyval_to_lower(event.keyval), int(mods)))
        if handler is None:
            return False
        doc = window.get_active_document()
        if doc is not None:
            getattr(self, handler)(doc)
        return True  # consume before the view's own key bindings run

    def _on_action(self, action, handler_name):
        doc = self.window.get_active_document()
        if doc is None:
            return
        getattr(self, handler_name)(doc)

    # ---- editing actions (all logic lives in bufops, tested standalone) --

    def act_toggle_checkbox(self, doc):
        bufops.toggle_checkbox(doc)

    def act_bold(self, doc):
        bufops.wrap_selection(doc, "**")

    def act_italic(self, doc):
        bufops.wrap_selection(doc, "*")

    def act_strike(self, doc):
        bufops.wrap_selection(doc, "~~")

    def act_next_heading(self, doc):
        self._goto_heading(doc, +1)

    def act_prev_heading(self, doc):
        self._goto_heading(doc, -1)

    def _goto_heading(self, doc, direction):
        ln = bufops.find_heading_line(doc, direction)
        if ln is None:
            return
        it = doc.get_iter_at_line(ln)
        doc.place_cursor(it)
        view = self.window.get_active_view()
        if view is not None:
            view.scroll_to_iter(it, 0.2, True, 0.0, 0.3)

    # ---- configure dialog (Preferences button) -----------------------

    def do_create_configure_widget(self):
        return configui.build_widget(_)

    def _on_preferences(self, action):
        dlg = Gtk.Dialog(title=_("Markdown Editor — Shortcuts"),
                         transient_for=self.window)
        dlg.set_modal(False)
        dlg.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
        dlg.get_content_area().add(configui.build_widget(_))
        dlg.connect("response", lambda d, r: d.destroy())
        dlg.show_all()
