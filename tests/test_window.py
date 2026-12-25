"""Smoke tests that build a real window. They need GTK and a display (CI runs them under xvfb)
and skip themselves anywhere else, such as a bare sandbox."""

import os

import pytest

from conftest import GTK_IS_STUBBED

pytestmark = pytest.mark.skipif(
    GTK_IS_STUBBED or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
    reason="needs GTK and a display",
)


@pytest.fixture
def win(maderp, config_dir):
    from gi.repository import Gtk

    w = maderp.EditorWindow()
    w.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration()
    yield w
    w.destroy()


def text(w):
    return w.buffer.get_text(w.buffer.get_start_iter(), w.buffer.get_end_iter(), True)


def pump():
    from gi.repository import Gtk

    while Gtk.events_pending():
        Gtk.main_iteration()


def test_window_starts_empty(win):
    assert text(win) == ""
    assert win.view_mode in ("markdown", "preview", "split-v", "split-h")


@pytest.mark.parametrize("mode", ["markdown", "preview", "split-v", "split-h"])
def test_every_view_mode_switches(win, mode):
    win.buffer.set_text("# Title\n\nsome *text*\n")
    win._set_mode(mode)
    pump()
    assert win.view_mode == mode


def test_find_selects_next_match_and_wraps(win):
    win.buffer.set_text("one two one two")
    win._show_find(False)
    win.find_entry.set_text("two")
    pump()
    win._find_step(True)
    start, end = win.buffer.get_selection_bounds()
    assert (start.get_offset(), end.get_offset()) == (12, 15)  # wrapped past the first "two"
    win._find_step(True)
    assert win.buffer.get_selection_bounds()[0].get_offset() == 4


def test_replace_all_edits_the_source(win):
    win.buffer.set_text("cat dog cat")
    win._show_find(True)
    win.find_entry.set_text("cat")
    win.replace_entry.set_text("bird")
    win._replace_all()
    assert text(win) == "bird dog bird"


def test_replace_is_ignored_in_preview_only_mode(win):
    win.buffer.set_text("cat")
    win._set_mode("preview")
    win._show_find(True)
    win.find_entry.set_text("cat")
    win.replace_entry.set_text("dog")
    win._replace_all()
    assert text(win) == "cat"
    assert not win.replace_check.get_sensitive()


def test_f3_with_dialog_closed_brings_highlights_back(win):
    win.buffer.set_text("one two one")
    win._set_mode("split-h")
    win._show_find(False)
    win.find_entry.set_text("one")
    pump()
    win._find_win.hide()
    pump()
    tag = win.buffer.get_tag_table().lookup("maderp-match")
    assert not win.buffer.get_iter_at_offset(0).has_tag(tag)  # closing clears the highlights
    win._find_step(True)
    pump()
    assert win._find_win.get_visible()
    assert win.buffer.get_iter_at_offset(0).has_tag(tag)
    assert win.preview._query == "one"  # the preview is highlighted again too


def test_save_indicator_follows_modified_state(win, tmp_path):
    ctx = win.save_btn.get_style_context()
    assert ctx.has_class("maderp-saved")
    win.buffer.set_text("changed")
    pump()
    assert ctx.has_class("maderp-dirty") and not ctx.has_class("maderp-saved")
    path = tmp_path / "note.md"
    win.filename = str(path)
    win._on_save_btn()  # clicking while red saves a named file
    assert path.read_text() == "changed"
    assert ctx.has_class("maderp-saved") and not ctx.has_class("maderp-dirty")


def test_undoing_back_to_the_saved_text_clears_the_unsaved_flag(win):
    win.buffer.set_text("hello")
    win._mark_saved()
    win._update_title()
    assert not win.modified
    win.buffer.insert_at_cursor("x")  # type a character
    pump()
    assert win.modified
    end = win.buffer.get_end_iter()
    start = end.copy()
    start.backward_char()
    win.buffer.delete(start, end)  # undo it
    pump()
    assert not win.modified
    assert win.save_btn.get_style_context().has_class("maderp-saved")
