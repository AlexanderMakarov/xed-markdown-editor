"""Action specs + on-disk hotkey config for the Markdown Editor plugin.

Hotkeys are stored as GTK accelerator strings (e.g. "<Primary><Shift>x") in a
small JSON file under the user's config dir, so they ride along in a ~/ backup.
"""

import json
import os

from gi.repository import GLib

# GTK action group name. The auto-assigned accel path for each action is
# "<Actions>/<GROUP>/<action-name>" — we rebind those paths at runtime.
GROUP = "XedMarkdownEditorActions"

# Single source of truth for every action: identity, menu label, tooltip,
# default accelerator, and the name of the handler method on the plugin.
ACTIONS = [
    dict(key="toggle_checkbox", name="MdToggleCheckbox",
         label="Toggle _Checkbox", tip="Toggle a Markdown task checkbox",
         accel="<Primary><Shift>x", handler="act_toggle_checkbox"),
    dict(key="bold", name="MdBold",
         label="_Bold", tip="Wrap selection in **bold**",
         accel="<Primary><Shift>b", handler="act_bold"),
    dict(key="italic", name="MdItalic",
         label="_Italic", tip="Wrap selection in *italic*",
         accel="<Primary><Shift>i", handler="act_italic"),
    dict(key="strikethrough", name="MdStrike",
         label="_Strikethrough", tip="Wrap selection in ~~strikethrough~~",
         accel="<Primary><Shift>t", handler="act_strike"),
    dict(key="next_heading", name="MdNextHeading",
         label="_Next Heading", tip="Jump to the next Markdown heading",
         accel="<Primary><Shift>Page_Down", handler="act_next_heading"),
    dict(key="prev_heading", name="MdPrevHeading",
         label="_Previous Heading", tip="Jump to the previous Markdown heading",
         accel="<Primary><Shift>Page_Up", handler="act_prev_heading"),
]

DEFAULTS = {spec["key"]: spec["accel"] for spec in ACTIONS}


def accel_path(action_name):
    return "<Actions>/{}/{}".format(GROUP, action_name)


def _config_path():
    return os.path.join(GLib.get_user_config_dir(),
                        "xed-markdown-editor", "keys.json")


def config_path():
    """Public path to the saved hotkeys file (used for change detection)."""
    return _config_path()


def load():
    """Return {key: accel_string}, defaults overlaid with any saved overrides."""
    keys = dict(DEFAULTS)
    try:
        with open(_config_path(), "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        for key in DEFAULTS:
            if key in saved and isinstance(saved[key], str):
                keys[key] = saved[key]
    except (OSError, ValueError):
        pass
    return keys


def save(keys):
    """Persist {key: accel_string}; only known keys are written."""
    path = _config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {key: keys[key] for key in DEFAULTS if key in keys}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
