# xed Markdown Editor plugin

Markdown editing helpers for [xed](https://github.com/linuxmint/xed), with
**configurable hotkeys** editable from the plugin's Preferences popup.

Pure Python (PyGObject) — no compilation, no `.so`.

## Actions & default shortcuts

| Action | Default | What it does |
|--------|---------|--------------|
| Toggle Checkbox | `Ctrl+Shift+X` | `- [ ] task` ⇄ `- [x] task`; adds a box to a bare item or plain line |
| Bold | `Ctrl+Shift+B` | wrap/unwrap selection in `**…**` |
| Italic | `Ctrl+Shift+I` | wrap/unwrap selection in `*…*` |
| Strikethrough | `Ctrl+Shift+T` | wrap/unwrap selection in `~~…~~` |
| Next Heading | `Ctrl+Shift+PageDown` | jump to the next `#`…`######` heading |
| Previous Heading | `Ctrl+Shift+PageUp` | jump to the previous heading |

Defaults were chosen to avoid xed's built-ins — `Ctrl+I` is Go-to-Line,
`Ctrl+Shift+D` is Duplicate Line, `Ctrl+Shift+S` is Save As, and `Alt+Up/Down`
is move-line (a GtkSourceView binding that can't be overridden). All are
remappable in the Preferences popup.

All six also live in a **Markdown** menu in the menubar, which ends with a
separator and **Plugin Preferences…** (opens the shortcut editor directly —
handy if a hotkey is unbound or conflicting).

- Formatting works on the **selection**; with no selection it wraps the word
  under the cursor, or drops an empty `**…**` pair with the cursor inside.
- Checkbox toggle works on the current line or every line of a selection.
- Every edit is a single undo step.

## Configuring shortcuts

Either **Markdown → Plugin Preferences…**, or **xed → Edit → Preferences →
Plugins → Markdown Editor → Preferences**. Click a shortcut button, then press
the new combination (Esc cancels, Backspace clears). Changes apply **live** and
are saved to `~/.config/xed-markdown-editor/keys.json` (so they ride along in a
`~/` backup).

The editor uses plain buttons + key capture rather than `Gtk.CellRendererAccel`:
in this GTK3 build the accel-cell grab triggers a tooltip `set_transient_for`
over a detached toplevel and segfaults xed. Buttons avoid that code path.

## Install

```bash
./install.sh        # also retires the old 'mdcheckbox' plugin + flips gsettings
```

Then enable once in **xed → Preferences → Plugins → "Markdown Editor"** and
restart xed.

## Files

- `mdeditor.plugin` — libpeas manifest
- `mdeditor/__init__.py` — the `Xed.WindowActivatable` + `PeasGtk.Configurable` plugin (thin GTK glue)
- `mdeditor/bufops.py` — buffer edits (checkbox/wrap/heading) on any `Gtk.TextBuffer` — testable without xed
- `mdeditor/configui.py` — the Preferences shortcut-editor widget (no `Xed` import; standalone-testable)
- `mdeditor/editops.py` — pure text/regex helpers (no GTK)
- `mdeditor/config.py` — action specs + JSON hotkey storage

## Diagnostics

Activation issues (menu/hotkeys not appearing) can be traced by creating an
empty sentinel file, then restarting xed:

```bash
touch ~/.config/xed-markdown-editor/DEBUG
# restart xed, then read:
cat /tmp/mdeditor-debug.log     # logs do_activate result + the live AccelMap
rm ~/.config/xed-markdown-editor/DEBUG   # disable again
```

Without the sentinel the plugin logs nothing.

## How configurable hotkeys work

Each action gets a GTK accel path `<Actions>/XedMarkdownEditorActions/<name>`.
The Preferences popup captures a key combo per action (button + `key-press-event`)
and rebinds that path via `Gtk.AccelMap.change_entry`, scheduled with
`GLib.idle_add` so it runs outside any event/grab context. The menu items update
their displayed accelerators automatically.
