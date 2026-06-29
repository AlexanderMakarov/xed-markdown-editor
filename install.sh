#!/usr/bin/env bash
# Install the Markdown Editor plugin for xed into the per-user plugin dir.
# Also removes the older single-purpose "mdcheckbox" plugin if present.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${HOME}/.local/share/xed/plugins"

# Retire the predecessor plugin so it doesn't double-bind shortcuts.
rm -rf "${DEST}/mdcheckbox" "${DEST}/mdcheckbox.plugin"

mkdir -p "${DEST}/mdeditor"
cp "${SRC}/mdeditor.plugin" "${DEST}/mdeditor.plugin"
cp "${SRC}/mdeditor/"*.py "${DEST}/mdeditor/"

# Drop the predecessor's orphaned accel entry. xed persists every accel path in
# ~/.config/xed/accels on exit; the removed mdcheckbox plugin left a dead
# binding on <Primary><Shift>x that would otherwise swallow that keypress.
# Effective once xed is fully restarted (it rewrites this file on exit).
ACCELS="${HOME}/.config/xed/accels"
if [ -f "${ACCELS}" ]; then
    sed -i '/XedMarkdownCheckboxActions/d' "${ACCELS}"
fi

# Flip the active-plugins gsetting: drop 'mdcheckbox', ensure 'mdeditor'.
KEY="org.x.editor.plugins active-plugins"
CUR="$(gsettings get ${KEY})"
python3 - "$CUR" <<'PY'
import ast, subprocess, sys
cur = ast.literal_eval(sys.argv[1])
cur = [p for p in cur if p != "mdcheckbox"]
if "mdeditor" not in cur:
    cur.append("mdeditor")
subprocess.run(["gsettings", "set", "org.x.editor.plugins",
                "active-plugins", repr(cur)], check=True)
print("active-plugins ->", cur)
PY

echo "Installed Markdown Editor plugin to ${DEST}/mdeditor"
echo "Restart xed (or it activates on next launch)."
echo "Edit shortcuts in: xed > Preferences > Plugins > Markdown Editor > Preferences."
