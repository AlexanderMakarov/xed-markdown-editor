"""The 'Preferences' popup (PeasGtk.Configurable widget) for shortcut editing.

Kept free of any `Xed` import so it can be built and exercised without xed.

Why not Gtk.CellRendererAccel: in this GTK3 build, editing an accel cell holds a
keyboard grab during which GTK's tooltip code runs set_transient_for over a
detached toplevel (the widget is embedded in xed's Peas prefs dialog) and
segfaults in gtk_widget_get_toplevel. So this uses a plain button-per-row
capture instead — click a button, press the combo, caught via key-press-event.
No CellRendererAccel, no TreeView, no tooltips → that crash path never runs.

The live rebind is still deferred with GLib.idle_add so AccelMap changes happen
outside any event/grab context.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib  # noqa: E402

try:
    from . import config
except ImportError:  # standalone import (tests)
    import config

# Keyvals that are modifiers on their own — never a complete shortcut.
_MOD_KEYVALS = {
    Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
    Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Meta_L, Gdk.KEY_Meta_R,
    Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_Hyper_L, Gdk.KEY_Hyper_R,
    Gdk.KEY_ISO_Level3_Shift, Gdk.KEY_Caps_Lock, Gdk.KEY_Num_Lock,
}


def resolve_key(keyval, state):
    """Decide what a keypress means while capturing a shortcut.

    Returns one of:
      ("cancel", None)        -- Escape: abort capture, keep old binding
      ("clear", None)         -- Backspace: unbind
      ("wait", None)          -- lone modifier or invalid: keep listening
      ("set", "<accel>")      -- a complete, valid accelerator
    Pure function (no GTK widget state) so it is unit-testable.
    """
    if keyval == Gdk.KEY_Escape:
        return ("cancel", None)
    mods = state & Gtk.accelerator_get_default_mod_mask()
    if keyval == Gdk.KEY_BackSpace and not mods:
        return ("clear", None)
    if keyval in _MOD_KEYVALS:
        return ("wait", None)
    # A bare text key (no modifier) would hijack typing that character — reject
    # it. Function/navigation keys (unicode 0) are fine unmodified.
    if not mods and Gdk.keyval_to_unicode(keyval) != 0:
        return ("wait", None)
    if not Gtk.accelerator_valid(keyval, mods):
        return ("wait", None)
    return ("set", Gtk.accelerator_name(keyval, mods))


def _accel_display(accel_str):
    if not accel_str:
        return "—"  # em dash = unbound
    key, mods = Gtk.accelerator_parse(accel_str)
    return Gtk.accelerator_get_label(key, mods) or "—"


def _apply_accel(action_name, accel_str):
    """Rebind an action's global accelerator. Run from an idle callback only."""
    key, mods = Gtk.accelerator_parse(accel_str) if accel_str else (0, 0)
    path = config.accel_path(action_name)
    Gtk.AccelMap.add_entry(path, key, mods)
    Gtk.AccelMap.change_entry(path, key, mods, True)
    return False  # one-shot idle


def _set_idle(btn):
    btn._capturing = False
    btn.set_label(_accel_display(btn._accel))


def _commit(btn, accel):
    btn._accel = accel
    _set_idle(btn)
    keys = config.load()
    keys[btn._spec["key"]] = accel
    config.save(keys)
    GLib.idle_add(_apply_accel, btn._spec["name"], accel)


def _on_clicked(btn, translate):
    btn._capturing = True
    btn.set_label(translate("Press shortcut…  (Esc cancel, ⌫ clear)"))
    btn.grab_focus()


def _on_focus_out(btn, event, translate):
    if btn._capturing:
        _set_idle(btn)
    return False


def _on_key(btn, event, translate):
    if not getattr(btn, "_capturing", False):
        return False
    action, accel = resolve_key(event.keyval, event.state)
    if action == "cancel":
        _set_idle(btn)
    elif action == "clear":
        _commit(btn, "")
    elif action == "set":
        _commit(btn, accel)
    # "wait" falls through; either way we consume the key while capturing.
    return True


def build_widget(translate=str):
    keys = config.load()

    grid = Gtk.Grid(row_spacing=6, column_spacing=12)
    for i, spec in enumerate(config.ACTIONS):
        name = Gtk.Label(label=translate(spec["label"]).replace("_", ""),
                         xalign=0.0)
        name.set_hexpand(True)

        btn = Gtk.Button()
        btn._spec = spec
        btn._accel = keys.get(spec["key"]) or spec["accel"]
        btn._capturing = False
        btn.set_label(_accel_display(btn._accel))
        btn.set_size_request(180, -1)
        btn.connect("clicked", _on_clicked, translate)
        btn.connect("key-press-event", _on_key, translate)
        btn.connect("focus-out-event", _on_focus_out, translate)

        grid.attach(name, 0, i, 1, 1)
        grid.attach(btn, 1, i, 1, 1)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                  border_width=12)
    hint = Gtk.Label(
        label=translate("Click a shortcut, then press the new key combination. "
                        "Esc cancels, Backspace clears. Applies immediately."),
        xalign=0.0, wrap=True)
    box.pack_start(hint, False, False, 0)
    box.pack_start(grid, True, True, 0)
    box.show_all()
    return box
