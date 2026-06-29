"""Buffer editing operations for the Markdown Editor plugin.

These act on any Gtk.TextBuffer (Xed.Document is one), so they are functionally
testable against a plain Gtk.TextBuffer without xed.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

try:
    from .editops import HEADING_RE, is_wrapped, toggle_line
except ImportError:  # standalone import (tests)
    from editops import HEADING_RE, is_wrapped, toggle_line


def _selection(buf):
    """Return (start, end) of a real selection, else None."""
    bounds = buf.get_selection_bounds()
    if bounds and not bounds[0].equal(bounds[1]):
        return bounds
    return None


def toggle_checkbox(buf):
    sel = _selection(buf)
    if sel:
        first, last = sel[0].get_line(), sel[1].get_line()
        if last > first and sel[1].get_line_offset() == 0:
            last -= 1
        had_selection = True
    else:
        cur = buf.get_iter_at_mark(buf.get_insert())
        first = last = cur.get_line()
        had_selection = False

    buf.begin_user_action()
    for line in range(first, last + 1):
        start = buf.get_iter_at_line(line)
        end = start.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        old = buf.get_text(start, end, False)
        new = toggle_line(old)
        if new != old:
            buf.delete(start, end)
            buf.insert(buf.get_iter_at_line(line), new)

    if had_selection:
        a = buf.get_iter_at_line(first)
        b = buf.get_iter_at_line(last)
        if not b.ends_line():
            b.forward_to_line_end()
        buf.select_range(a, b)
    buf.end_user_action()


def _word_bounds(buf):
    ins = buf.get_iter_at_mark(buf.get_insert())
    start, end = ins.copy(), ins.copy()
    if ins.inside_word() or ins.ends_word():
        if not start.starts_word():
            start.backward_word_start()
        if not end.ends_word():
            end.forward_word_end()
    return start, end


def _text_at(buf, a, b):
    lo = max(0, min(a, b))
    hi = min(buf.get_char_count(), max(a, b))
    return buf.get_text(buf.get_iter_at_offset(lo),
                        buf.get_iter_at_offset(hi), False)


def _italic_outer_ok(marker, buf, so, eo):
    """For italic (*), don't strip an outer * that is really part of ** (bold)."""
    if marker != "*":
        return True
    left2 = _text_at(buf, so - 2, so)
    right2 = _text_at(buf, eo, eo + 2)
    return not (left2.endswith("**") or right2.startswith("**"))


def wrap_selection(buf, marker):
    """Toggle `marker` around the selection (or the word under the cursor).

    Three cases, in order:
      1. selection text itself is wrapped -> strip the inner markers
      2. markers sit immediately *outside* the selection -> strip those
      3. otherwise -> add markers
    Cases 1 and 2 are what make a second keypress *remove* the formatting.
    """
    sel = _selection(buf)
    start, end = sel if sel else _word_bounds(buf)
    n = len(marker)
    so, eo = start.get_offset(), end.get_offset()

    buf.begin_user_action()

    if so == eo:
        # Nothing selected and no word: drop an empty pair, cursor inside.
        buf.insert(buf.get_iter_at_offset(so), marker + marker)
        buf.place_cursor(buf.get_iter_at_offset(so + n))
        buf.end_user_action()
        return

    text = _text_at(buf, so, eo)
    before = _text_at(buf, so - n, so)
    after = _text_at(buf, eo, eo + n)

    if is_wrapped(text, marker):
        new = text[n:-n]
        buf.delete(buf.get_iter_at_offset(so), buf.get_iter_at_offset(eo))
        buf.insert(buf.get_iter_at_offset(so), new)
        sel_start, sel_len = so, len(new)
    elif (before == marker and after == marker
          and _italic_outer_ok(marker, buf, so, eo)):
        # Strip the markers that bracket the selection. Delete the trailing
        # run first so the leading offsets stay valid.
        buf.delete(buf.get_iter_at_offset(eo), buf.get_iter_at_offset(eo + n))
        buf.delete(buf.get_iter_at_offset(so - n), buf.get_iter_at_offset(so))
        sel_start, sel_len = so - n, len(text)
    else:
        buf.delete(buf.get_iter_at_offset(so), buf.get_iter_at_offset(eo))
        buf.insert(buf.get_iter_at_offset(so), marker + text + marker)
        sel_start, sel_len = so + n, len(text)

    buf.select_range(buf.get_iter_at_offset(sel_start),
                     buf.get_iter_at_offset(sel_start + sel_len))
    buf.end_user_action()


def find_heading_line(buf, direction):
    """Return the line number of the next/previous heading, or None."""
    cur = buf.get_iter_at_mark(buf.get_insert())
    line = cur.get_line()
    total = buf.get_line_count()
    rng = (range(line + 1, total) if direction > 0
           else range(line - 1, -1, -1))
    for ln in rng:
        it = buf.get_iter_at_line(ln)
        end = it.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        if HEADING_RE.match(buf.get_text(it, end, False)):
            return ln
    return None
