"""Pure text transforms for the Markdown Editor plugin.

No GTK imports here on purpose: this module is unit-testable on its own.
"""

import re

# indent | list-marker | checkbox | rest
_LINE_RE = re.compile(
    r"^(?P<indent>\s*)"
    r"(?P<marker>(?:[-*+]|\d+[.)])\s+)?"
    r"(?P<box>\[(?P<state>[ xX])\]\s?)?"
    r"(?P<rest>.*)$"
)

# ATX heading: 1-6 leading '#', then a space.
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s")


def toggle_line(text):
    """Toggle/add a Markdown task checkbox on a single line."""
    m = _LINE_RE.match(text)
    indent = m.group("indent")
    marker = m.group("marker")
    box = m.group("box")
    rest = m.group("rest")

    if box is not None:
        new_state = " " if m.group("state") in ("x", "X") else "x"
        lead = marker if marker is not None else ""
        return "{}{}[{}] {}".format(indent, lead, new_state, rest)

    if marker is not None:
        return "{}{}[ ] {}".format(indent, marker, rest)

    return "{}- [ ] {}".format(indent, rest)


def is_wrapped(text, marker):
    """True if text is already surrounded by `marker` on both sides.

    Guards the italic case so that bold (`**`) is not mistaken for italic
    (`*`): `**word**` is not treated as italic-wrapped.
    """
    if not (text.startswith(marker) and text.endswith(marker)
            and len(text) >= 2 * len(marker)):
        return False
    if marker == "*" and text.startswith("**") and text.endswith("**"):
        return False
    return True
