#!/usr/bin/env python3
"""maderp: Markdown editor and previewer (GTK3).

File:  New, Open, Save, Save As, Quit
View:  Markdown (edit mode), Preview (rendered), Font, Line Numbers, Theme

Dependencies (Debian/Ubuntu/Mint):
    sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \\
                     python3-markdown-it gir1.2-gtksource-4

gir1.2-gtksource-4 is optional: without it the editor is a plain text view
(no Markdown highlighting, no line numbers).
"""

import json
import os
import re
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

try:
    gi.require_version("GtkSource", "4")
    from gi.repository import GtkSource  # noqa: E402
except (ValueError, ImportError):
    GtkSource = None

# Color scheme candidates, first one installed wins.
DARK_SCHEMES = ("Adwaita-dark", "oblivion", "solarized-dark", "cobalt", "classic")
LIGHT_SCHEMES = ("Adwaita", "classic", "tango", "kate")

WebKit2 = None
for _ver in ("4.1", "4.0"):
    try:
        gi.require_version("WebKit2", _ver)
        from gi.repository import WebKit2  # noqa: E402,F811

        break
    except (ValueError, ImportError):
        WebKit2 = None

try:
    from markdown_it import MarkdownIt

    _md = MarkdownIt("commonmark").enable("table").enable("strikethrough")

    def md_to_html(text):
        return _md.render(text)

except ImportError:
    try:
        import markdown as _markdown

        def md_to_html(text):
            return _markdown.markdown(text, extensions=["tables", "fenced_code"])

    except ImportError:
        md_to_html = None

__version__ = "0.14.1"
APP_NAME = "maderp"
APP_DESCRIPTION = "Markdown editor and previewer"
REPO_URL = "https://github.com/z-tb/maderp"
_CONFIG_HOME = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
CONFIG_PATH = os.path.join(_CONFIG_HOME, "maderp", "config.json")
# Settings from before the rename (read once if there is no new config yet).
LEGACY_CONFIG_PATH = os.path.join(_CONFIG_HOME, "gtk-md-editor", "config.json")
VIEW_MODES = ("markdown", "preview", "split-v", "split-h")
DEFAULT_CONFIG = {
    "font": "Monospace 11",
    "theme": "system",  # system | dark | light
    "line_numbers": False,
    "sync_scroll": True,  # split views: scroll both panes together
    "window": {},  # last size and position: width, height, x, y, maximized
    "view_mode": "markdown",  # markdown | preview | split-v | split-h
}

SAVE_BUTTON_CSS = """
button.maderp-save { background-image: none; border-radius: 4px; padding: 0 6px;
                     min-height: 0; min-width: 0; }
button.maderp-saved { background-color: #2e7d32; }
button.maderp-dirty { background-color: #c62828; }
"""

PAGE_TEMPLATE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  :root { --bg: #ffffff; --fg: #222222; --link: #0a58ca; }
  html { background: var(--bg); }
  body { font-family: sans-serif; line-height: 1.55; max-width: 52em;
         margin: 0 auto; padding: 1.5em 2em;
         color: var(--fg); background: var(--bg); }
  a { color: var(--link); }
  h1, h2 { border-bottom: 1px solid #8884; padding-bottom: .25em; }
  code { background: #8882; padding: .15em .35em; border-radius: 4px;
         font-family: monospace; }
  pre { background: #8882; padding: .9em 1em; border-radius: 6px;
        overflow-x: auto; }
  pre code { background: none; padding: 0; }
  blockquote { margin-left: 0; padding-left: 1em; border-left: 4px solid #8886;
               opacity: .85; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #8886; padding: .35em .7em; }
  img { max-width: 100%; }
  hr { border: 0; border-top: 1px solid #8886; }
  mark.mhit { background: var(--fg); color: var(--bg); border-radius: 2px; }
  mark.mhit.cur { outline: 2px solid var(--link); }
</style></head>
<body><div id="c"></div>
<script>
// Find in page. Wraps every match in <mark class="mhit"> (swapped page colors) and returns
// "index|count|wrapped". step: 0 keep the current match, 1 next, -1 previous, 2 first.
window.maderpSearch = function (q, cs, step, wrap, whole) {
  var root = document.getElementById('c');
  var keep = -1;
  Array.prototype.slice.call(root.querySelectorAll('mark.mhit')).forEach(function (m, i) {
    if (m.classList.contains('cur')) keep = i;
    var p = m.parentNode;
    p.replaceChild(document.createTextNode(m.textContent), m);
    p.normalize();
  });
  if (!q) return '0|0|0';
  var esc = q.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
  var flags = cs ? 'g' : 'gi';
  var re;
  if (whole) {
    try { re = new RegExp('(?<![\\\\p{L}\\\\p{N}_])' + esc + '(?![\\\\p{L}\\\\p{N}_])', flags + 'u'); }
    catch (e) { re = new RegExp('\\\\b' + esc + '\\\\b', flags); }
  } else {
    re = new RegExp(esc, flags);
  }
  var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
  var nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(function (node) {
    var text = node.nodeValue, last = 0, m, frag = null;
    re.lastIndex = 0;
    while ((m = re.exec(text)) !== null) {
      if (m[0].length === 0) { re.lastIndex++; continue; }
      frag = frag || document.createDocumentFragment();
      frag.appendChild(document.createTextNode(text.slice(last, m.index)));
      var mk = document.createElement('mark');
      mk.className = 'mhit';
      mk.textContent = m[0];
      frag.appendChild(mk);
      last = m.index + m[0].length;
    }
    if (frag) {
      frag.appendChild(document.createTextNode(text.slice(last)));
      node.parentNode.replaceChild(frag, node);
    }
  });
  var marks = root.querySelectorAll('mark.mhit');
  var n = marks.length;
  if (!n) return '0|0|0';
  var idx, wrapped = 0;
  if (step === 0) idx = keep >= 0 && keep < n ? keep : -1;
  else if (step === 2) idx = 0;
  else if (step === 1) {
    idx = keep + 1;
    if (idx >= n) { if (wrap) { idx = 0; wrapped = 1; } else idx = n - 1; }
  } else {
    idx = keep < 0 ? n - 1 : keep - 1;
    if (idx < 0) { if (wrap) { idx = n - 1; wrapped = 1; } else idx = 0; }
  }
  if (idx >= 0) {
    marks[idx].classList.add('cur');
    if (step !== 0) marks[idx].scrollIntoView({block: 'center'});
  }
  return (idx + 1) + '|' + n + '|' + wrapped;
};

// Double-clicking a word tells the app, which highlights it everywhere. A click that
// leaves nothing selected clears that highlight again.
(function () {
  function post(t) { try { window.webkit.messageHandlers.word.postMessage(t); } catch (e) {} }
  document.addEventListener('dblclick', function () {
    var t = String(window.getSelection()).trim();
    if (/^[\\p{L}\\p{N}_]+$/u.test(t)) post(t);
  });
  document.addEventListener('click', function () {
    if (window.getSelection().isCollapsed) post('');
  });
})();

// Tell the app how far the page is scrolled (0 to 1) so the editor can follow.
(function () {
  var pending = false;
  window.addEventListener('scroll', function () {
    if (pending) return;
    pending = true;
    window.requestAnimationFrame(function () {
      pending = false;
      var max = document.documentElement.scrollHeight - window.innerHeight;
      var f = max > 0 ? window.scrollY / max : 0;
      try { window.webkit.messageHandlers.scroll.postMessage(f); } catch (e) {}
    });
  });
})();
</script>
</body></html>"""


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        path = CONFIG_PATH if os.path.exists(CONFIG_PATH) else LEGACY_CONFIG_PATH
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data.get("font"), str) and data["font"]:
            cfg["font"] = data["font"]
        if data.get("theme") in ("system", "dark", "light"):
            cfg["theme"] = data["theme"]
        if isinstance(data.get("line_numbers"), bool):
            cfg["line_numbers"] = data["line_numbers"]
        if isinstance(data.get("sync_scroll"), bool):
            cfg["sync_scroll"] = data["sync_scroll"]
        win = data.get("window")
        if isinstance(win, dict):
            clean = {}
            for key in ("width", "height", "x", "y"):
                v = win.get(key)
                if isinstance(v, int) and not isinstance(v, bool):
                    clean[key] = v
            if isinstance(win.get("maximized"), bool):
                clean["maximized"] = win["maximized"]
            cfg["window"] = clean
        if data.get("view_mode") in VIEW_MODES:
            cfg["view_mode"] = data["view_mode"]
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    try:
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
    except OSError:
        pass


def save_setting(cfg, key):
    """Save one setting. Re-reads the file first so a change made in another
    window (they all share one config) isn't overwritten by this window's older copy."""
    data = None
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            data = None
    except (OSError, ValueError):
        pass
    if data is None:  # no config yet (or first save after the rename): start from what we have
        data = dict(cfg)
    data[key] = cfg[key]
    save_config(data)


def adj_fraction(adj):
    """How far a scrolled window is scrolled, from 0 (top) to 1 (bottom)."""
    span = adj.get_upper() - adj.get_page_size()
    return adj.get_value() / span if span > 1 else 0.0


def adj_set_fraction(adj, frac):
    span = max(adj.get_upper() - adj.get_page_size(), 0)
    adj.set_value(min(max(frac, 0.0), 1.0) * span)


def theme_exists(name):
    """Is there an installed GTK3 theme with this name?"""
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = [os.path.join(data_home, "themes"), os.path.expanduser("~/.themes")]
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        if d:
            dirs.append(os.path.join(d, "themes"))
    return any(os.path.isdir(os.path.join(d, name, "gtk-3.0")) for d in dirs)


def theme_variant(name, want_dark, exists=theme_exists):
    """The light or dark sibling of a GTK theme, or None if it isn't installed.

    Many themes ship dark as a separate theme (Mint-Y-Aqua and Mint-Y-Dark-Aqua,
    Adwaita and Adwaita-dark), and for those GTK's dark-theme hint does nothing."""
    is_dark = re.search(r"(?i)(^|[-_ ])dark($|[-_ ])", name) is not None
    if want_dark == is_dark:
        return name
    if is_dark:
        candidates = [re.sub(r"(?i)[-_ ]dark(?=$|[-_ ])", "", name, count=1)]
    else:
        candidates = [
            re.sub(r"^(Mint-[A-Za-z])(?=$|-)", r"\1-Dark", name, count=1),  # Mint-Y-Aqua
            name + "-dark",
            name + "-Dark",
        ]
    for candidate in candidates:
        if candidate != name and exists(candidate):
            return candidate
    return None


_SYSTEM_THEME = None


def system_theme():
    """(theme name, dark hint) the desktop had when we started. Taken once, because
    changing the theme in one window changes it for the whole app."""
    global _SYSTEM_THEME
    if _SYSTEM_THEME is None:
        settings = Gtk.Settings.get_default()
        _SYSTEM_THEME = (
            settings.get_property("gtk-theme-name"),
            settings.get_property("gtk-application-prefer-dark-theme"),
        )
    return _SYSTEM_THEME


# ---------------------------------------------------------------------- search helpers
# Pure functions on plain strings so they can be tested without GTK. Positions are
# character offsets, which are what GtkTextBuffer uses too.
def _search_pattern(query, match_case, whole=False):
    body = re.escape(query)
    if whole:
        body = r"(?<!\w)" + body + r"(?!\w)"  # whole words only
    return re.compile(body, 0 if match_case else re.IGNORECASE)


def find_all(text, query, match_case=False, whole=False):
    """Every non-overlapping match as (start, end)."""
    if not query:
        return []
    return [m.span() for m in _search_pattern(query, match_case, whole).finditer(text)]


def find_next(text, query, pos, match_case=False, wrap=True):
    """First match starting at or after pos: (start, end, wrapped) or None."""
    if not query:
        return None
    pat = _search_pattern(query, match_case)
    m = pat.search(text, pos)
    if m:
        return m.start(), m.end(), False
    if wrap:
        m = pat.search(text, 0)
        if m:
            return m.start(), m.end(), True
    return None


def find_prev(text, query, pos, match_case=False, wrap=True):
    """Last match ending at or before pos: (start, end, wrapped) or None."""
    spans = find_all(text, query, match_case)
    before = [sp for sp in spans if sp[1] <= pos]
    if before:
        return before[-1][0], before[-1][1], False
    if wrap and spans:
        return spans[-1][0], spans[-1][1], True
    return None


class PlainPreview(Gtk.ScrolledWindow):
    """Fallback preview (no WebKit): headings, bold/italic, code, lists, quotes."""

    def __init__(self):
        super().__init__()
        self.view = Gtk.TextView(editable=False, cursor_visible=False)
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_left_margin(16)
        self.view.set_right_margin(16)
        self.view.set_top_margin(12)
        self.add(self.view)
        self.scroll_cb = None  # called with the scroll fraction when the user scrolls
        self.get_vadjustment().connect(
            "value-changed", lambda adj: self.scroll_cb and self.scroll_cb(adj_fraction(adj))
        )
        buf = self.view.get_buffer()
        buf.create_tag("h1", weight=Pango.Weight.BOLD, scale=1.8)
        buf.create_tag("h2", weight=Pango.Weight.BOLD, scale=1.5)
        buf.create_tag("h3", weight=Pango.Weight.BOLD, scale=1.25)
        buf.create_tag("bold", weight=Pango.Weight.BOLD)
        buf.create_tag("italic", style=Pango.Style.ITALIC)
        buf.create_tag("code", family="monospace", background="#88888833")
        buf.create_tag("quote", style=Pango.Style.ITALIC, left_margin=24)
        buf.create_tag("hit")
        self._query = ""
        self._case = False
        self._cur = -1
        self._hits = []
        self._whole = False
        self.search_cb = None  # called with "index|count|wrapped"
        self.word_cb = None    # called with a double-clicked word, or "" when it is deselected
        self.view.connect("button-press-event", self._on_press)
        buf.connect("notify::has-selection", self._on_has_selection)

    _inline = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|_[^_]+_)")

    def _insert_inline(self, buf, text):
        for part in self._inline.split(text):
            if not part:
                continue
            tag = None
            if part.startswith("**") and part.endswith("**") and len(part) > 4:
                part, tag = part[2:-2], "bold"
            elif part.startswith("`") and part.endswith("`") and len(part) > 2:
                part, tag = part[1:-1], "code"
            elif part[0] in "*_" and part[-1] == part[0] and len(part) > 2:
                part, tag = part[1:-1], "italic"
            if tag:
                buf.insert_with_tags_by_name(buf.get_end_iter(), part, tag)
            else:
                buf.insert(buf.get_end_iter(), part)

    def set_colors(self, bg, fg, link):
        # The text itself follows the GTK theme; only the search highlight needs colors.
        tag = self.view.get_buffer().get_tag_table().lookup("hit")
        tag.set_property("background-rgba", fg)
        tag.set_property("foreground-rgba", bg)

    def _on_press(self, _view, event):
        if event.type == Gdk.EventType._2BUTTON_PRESS and event.button == 1:
            GLib.idle_add(self._picked_word)
        return False

    def _picked_word(self):
        bounds = self.view.get_buffer().get_selection_bounds()
        if bounds and self.word_cb:
            self.word_cb(self.view.get_buffer().get_text(bounds[0], bounds[1], False))
        return False

    def _on_has_selection(self, buf, _pspec):
        if not buf.get_has_selection() and self.word_cb:
            self.word_cb("")

    def _text(self):
        buf = self.view.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)

    def _rehighlight(self):
        buf = self.view.get_buffer()
        tag = buf.get_tag_table().lookup("hit")
        buf.remove_tag(tag, buf.get_start_iter(), buf.get_end_iter())
        self._hits = find_all(self._text(), self._query, self._case, self._whole)
        for s, e in self._hits[:20000]:
            buf.apply_tag(tag, buf.get_iter_at_offset(s), buf.get_iter_at_offset(e))

    def _report(self, wrapped=False):
        if self.search_cb:
            self.search_cb("%d|%d|%d" % (self._cur + 1, len(self._hits), 1 if wrapped else 0))

    def set_search(self, query, case, whole=False):
        self._query, self._case, self._whole, self._cur = query, case, whole, -1
        self._rehighlight()
        self._report()

    def search_step(self, forward, wrap, first=False):
        n = len(self._hits)
        if not n:
            self._report()
            return
        wrapped = False
        if first:
            self._cur = 0
        elif forward:
            self._cur += 1
            if self._cur >= n:
                self._cur, wrapped = (0, True) if wrap else (n - 1, False)
        else:
            self._cur = n - 1 if self._cur < 0 else self._cur - 1
            if self._cur < 0:
                self._cur, wrapped = (n - 1, True) if wrap else (0, False)
        buf = self.view.get_buffer()
        s, e = self._hits[self._cur]
        buf.select_range(buf.get_iter_at_offset(s), buf.get_iter_at_offset(e))
        self.view.scroll_to_mark(buf.get_insert(), 0.15, False, 0, 0)
        self._report(wrapped)

    def set_scroll_fraction(self, frac):
        adj_set_fraction(self.get_vadjustment(), frac)

    def render(self, text, base_dir=None):
        buf = self.view.get_buffer()
        buf.set_text("")
        in_code = False
        for line in text.split("\n"):
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                buf.insert_with_tags_by_name(buf.get_end_iter(), line + "\n", "code")
                continue
            m = re.match(r"^(#{1,6})\s+(.*)$", line)
            if m:
                tag = "h%d" % min(len(m.group(1)), 3)
                buf.insert_with_tags_by_name(buf.get_end_iter(), m.group(2) + "\n", tag)
                continue
            if line.startswith(">"):
                buf.insert_with_tags_by_name(
                    buf.get_end_iter(), line.lstrip("> ") + "\n", "quote"
                )
                continue
            line = re.sub(r"^(\s*)[-*+]\s+", r"\1\u2022 ", line)
            self._insert_inline(buf, line)
            buf.insert(buf.get_end_iter(), "\n")
        self._cur = -1
        self._rehighlight()


class WebPreview(Gtk.ScrolledWindow):
    """Rendered preview using WebKit2. Updates the DOM in place so scroll position survives."""

    def __init__(self):
        super().__init__()
        self.scroll_cb = None  # called with the scroll fraction when the user scrolls
        try:
            manager = WebKit2.UserContentManager()
            manager.register_script_message_handler("scroll")
            manager.connect("script-message-received::scroll", self._on_scroll_message)
            manager.register_script_message_handler("word")
            manager.connect("script-message-received::word", self._on_word_message)
            self.web = WebKit2.WebView.new_with_user_content_manager(manager)
        except Exception:
            self.web = WebKit2.WebView()  # no scroll reports from the page; editor still drives it
        self.web.get_settings().set_enable_javascript(True)
        self.add(self.web)
        self._loaded = False
        self._base = None
        self._pending = ""
        self._colors = None
        self._query = ""
        self._case = False
        self._whole = False
        self.search_cb = None  # called with "index|count|wrapped"
        self.word_cb = None    # called with a double-clicked word, or "" when it is deselected
        self.web.connect("load-changed", self._on_load_changed)
        self.web.connect("decide-policy", self._on_policy)

    def _on_scroll_message(self, _manager, message):
        # WebKit 4.1 hands over the value itself, 4.0 wraps it in a JavascriptResult.
        value = message.get_js_value() if hasattr(message, "get_js_value") else message
        try:
            frac = float(value.to_double())
        except Exception:
            return
        if self.scroll_cb:
            self.scroll_cb(frac)

    def _on_word_message(self, _manager, message):
        value = message.get_js_value() if hasattr(message, "get_js_value") else message
        try:
            word = value.to_string()
        except Exception:
            return
        if self.word_cb:
            self.word_cb(word)

    def set_scroll_fraction(self, frac):
        if self._loaded:
            self.web.run_javascript(
                "var m=document.documentElement.scrollHeight-window.innerHeight;"
                "window.scrollTo(0,%r*Math.max(m,0));" % min(max(float(frac), 0.0), 1.0),
                None, None, None,
            )

    def _on_load_changed(self, _view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            self._loaded = True
            self._push(self._pending)

    def _on_policy(self, _view, decision, dtype):
        if dtype == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            uri = decision.get_navigation_action().get_request().get_uri()
            if uri.startswith(("http://", "https://", "mailto:")):
                try:
                    Gtk.show_uri_on_window(None, uri, Gdk.CURRENT_TIME)
                except GLib.Error:
                    pass
                decision.ignore()
                return True
        return False

    def set_colors(self, bg, fg, link):
        """Take page colors from the GTK theme so the preview matches it."""
        self._colors = (bg, fg, link)
        self.web.set_background_color(bg)  # avoids a white flash while loading
        if self._loaded:
            self._push(self._pending)

    def _push(self, html):
        js = ""
        if self._colors:
            bg, fg, link = self._colors
            dark = (0.299 * bg.red + 0.587 * bg.green + 0.114 * bg.blue) < 0.5
            js += (
                "var s=document.documentElement.style;"
                "s.setProperty('--bg',%s);s.setProperty('--fg',%s);"
                "s.setProperty('--link',%s);s.colorScheme=%s;"
                % (
                    json.dumps(bg.to_string()),
                    json.dumps(fg.to_string()),
                    json.dumps(link.to_string()),
                    json.dumps("dark" if dark else "light"),
                )
            )
        js += "document.getElementById('c').innerHTML = %s;" % json.dumps(html)
        if self._query:
            js += self._search_js(0, True)
        self.web.run_javascript(js, None, None, None)

    def _search_js(self, step, wrap):
        return "maderpSearch(%s,%s,%d,%s,%s);" % (
            json.dumps(self._query), json.dumps(self._case), step, json.dumps(bool(wrap)),
            json.dumps(self._whole),
        )

    def _run_search(self, step, wrap):
        if not self._loaded:
            return
        self.web.run_javascript(self._search_js(step, wrap), None, self._on_search_done, None)

    def _on_search_done(self, web, result, _data):
        try:
            res = web.run_javascript_finish(result)
            raw = res.get_js_value().to_string()
        except Exception:
            return
        if self.search_cb:
            self.search_cb(raw)

    def set_search(self, query, case, whole=False):
        self._query, self._case, self._whole = query, case, whole
        self._run_search(0, True)

    def search_step(self, forward, wrap, first=False):
        self._run_search(2 if first else (1 if forward else -1), wrap)

    def render(self, text, base_dir=None):
        html = md_to_html(text)
        self._pending = html
        base = "file://%s/" % (base_dir or os.getcwd())
        if not self._loaded or base != self._base:
            self._loaded = False
            self._base = base
            self.web.load_html(PAGE_TEMPLATE, base)
        else:
            self._push(html)


class EditorWindow(Gtk.Window):
    def __init__(self, app=None, path=None):
        super().__init__(title=APP_NAME, application=app)
        self.config = load_config()
        self._maximized = False
        self._geom_source = 0
        self._cascade = 0  # offset so extra windows don't sit exactly on top of each other
        self._restore_geometry(app)
        system_theme()  # remember what the desktop uses before we change anything
        self.filename = None
        self.modified = False
        self._saved_text = ""  # buffer text at the last open or save; see _mark_saved
        self.view_mode = "markdown"  # markdown | preview | split-v | split-h
        self._ignore_editor_until = 0.0   # scroll-sync guards, see _on_editor_scrolled
        self._ignore_preview_until = 0.0
        self._render_source = 0

        self.accel = Gtk.AccelGroup()
        self.add_accel_group(self.accel)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(vbox)
        vbox.pack_start(self._build_menubar(), False, False, 0)

        # Edit view
        if GtkSource is not None:
            self.buffer = GtkSource.Buffer()
            lang = GtkSource.LanguageManager.get_default().get_language("markdown")
            if lang is not None:
                self.buffer.set_language(lang)
                self.buffer.set_highlight_syntax(True)
            self.textview = GtkSource.View(buffer=self.buffer)
        else:
            self.buffer = Gtk.TextBuffer()
            self.textview = Gtk.TextView(buffer=self.buffer)
        self.textview.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.textview.set_left_margin(8)
        self.textview.set_right_margin(8)
        self.textview.set_top_margin(6)
        self.edit_scroll = Gtk.ScrolledWindow()
        self.edit_scroll.add(self.textview)

        # Preview view
        if WebKit2 is not None and md_to_html is not None:
            self.preview = WebPreview()
        else:
            self.preview = PlainPreview()
            if md_to_html is None and WebKit2 is not None:
                pass  # WebKit present but no markdown lib: plain fallback still works

        # Double-click a word in either pane to highlight it everywhere (see _on_word_picked).
        self._word = ""
        self._quiet_query = False
        self.preview.word_cb = self._on_word_picked
        self.textview.connect("button-press-event", self._on_editor_press)
        self.buffer.connect("notify::has-selection", self._on_selection_changed)

        # Both panes live in one Gtk.Paned. Single-pane modes hide one child (GTK then gives
        # the other all the room and no divider); split modes show both.
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.pack1(self.edit_scroll, True, False)
        self.paned.pack2(self.preview, True, False)
        vbox.pack_start(self.paned, True, True, 0)
        self.edit_scroll.get_vadjustment().connect("value-changed", self._on_editor_scrolled)
        self.preview.scroll_cb = self._on_preview_scrolled

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.status = Gtk.Label(xalign=0)
        self.status.set_margin_start(8)
        self.status.set_margin_end(8)
        bar.pack_start(self.status, True, True, 0)

        # Lower right: |normal  stacked  side-by-side|  plus the edit/preview switch.
        # The memo is lit while editing, dimmed while previewing, grayed in a split view
        # (clicking it then returns to the normal single editor). In the group, the
        # active layout is lit and the others are dimmed.
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        # Save indicator: green when the file matches what is on disk, red when it has
        # unsaved changes. Clicking it while red saves (Save As for an untitled file).
        self.save_btn = self._emoji_button("\U0001F4BE", self._on_save_btn)  # floppy disk
        self.save_btn.set_relief(Gtk.ReliefStyle.NORMAL)
        self.save_btn.get_style_context().add_class("maderp-save")
        provider = Gtk.CssProvider()
        provider.load_from_data(SAVE_BUTTON_CSS.encode())
        self.save_btn.get_style_context().add_provider(
            provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        controls.pack_start(self.save_btn, False, False, 0)
        controls.pack_start(self._group_divider(), False, False, 6)
        self.mode_btn = self._emoji_button("\U0001F4DD", self._on_mode_btn)  # memo
        controls.pack_start(self.mode_btn, False, False, 0)
        controls.pack_start(self._group_divider(), False, False, 6)
        self.btn_normal = self._emoji_button("\U0001F533", lambda *_: self._on_layout_btn("normal"))
        self.btn_split_v = self._emoji_button("\u2195\ufe0f", lambda *_: self._on_layout_btn("split-v"))
        self.btn_split_h = self._emoji_button("\u2194\ufe0f", lambda *_: self._on_layout_btn("split-h"))
        for b in (self.btn_normal, self.btn_split_v, self.btn_split_h):
            controls.pack_start(b, False, False, 0)
        controls.pack_start(self._group_divider(), False, False, 6)
        bar.pack_end(controls, False, False, 6)
        vbox.pack_start(bar, False, False, 2)

        self.buffer.connect("changed", self._on_changed)
        self.buffer.connect("notify::cursor-position", lambda *_: self._update_status())
        self.connect("delete-event", self._on_delete)
        self.connect("configure-event", self._on_configure)
        self.connect("window-state-event", self._on_window_state)

        self._update_mode_button()
        self._update_save_button()
        self._ln = None
        self._ln_fg = self._ln_hi = "#888888"
        self._setup_line_numbers()
        self.ln_item.set_sensitive(GtkSource is not None)
        self.buffer.connect("changed", lambda *_: self._update_gutter_size())

        self._apply_font()
        self._apply_theme()
        self._apply_scheme()
        self.textview.connect("style-updated", lambda *_: self._sync_preview_colors())
        self._update_title()
        self._update_status()
        self.show_all()
        # show_all() revealed both panes. Start in the layout used last time.
        saved = self.config["view_mode"]
        if saved == "markdown":
            self._apply_view_mode(saved)  # hides the preview; the menu already shows Markdown
        else:
            self._mode_items[saved].set_active(True)  # fires the normal mode switch
        self._sync_preview_colors()

        if path:
            self._load_path(path)

    # ------------------------------------------------------------------ menus
    def _item(self, menu, label, callback, accel=None):
        item = Gtk.MenuItem.new_with_mnemonic(label)
        item.connect("activate", callback)
        if accel:
            key, mods = Gtk.accelerator_parse(accel)
            item.add_accelerator("activate", self.accel, key, mods, Gtk.AccelFlags.VISIBLE)
        menu.append(item)
        return item

    def _build_menubar(self):
        bar = Gtk.MenuBar()

        # File
        file_menu = Gtk.Menu()
        self._item(file_menu, "_New", self.on_new, "<Primary>n")
        self._item(file_menu, "_Open...", self.on_open, "<Primary>o")
        file_menu.append(Gtk.SeparatorMenuItem())
        self._item(file_menu, "_Save", self.on_save, "<Primary>s")
        self._item(file_menu, "Save _As...", self.on_save_as, "<Primary><Shift>s")
        file_menu.append(Gtk.SeparatorMenuItem())
        self._item(file_menu, "_Quit", self.on_quit, "<Primary>q")
        file_root = Gtk.MenuItem.new_with_mnemonic("_File")
        file_root.set_submenu(file_menu)
        bar.append(file_root)

        # Edit
        edit_menu = Gtk.Menu()
        self._item(edit_menu, "_Find...", lambda *_: self._show_find(False), "<Primary>f")
        self._item(edit_menu, "_Replace...", lambda *_: self._show_find(True), "<Primary>h")
        self._item(edit_menu, "Find _Next", lambda *_: self._find_step(True), "F3")
        self._item(edit_menu, "Find _Previous", lambda *_: self._find_step(False), "<Shift>F3")
        edit_root = Gtk.MenuItem.new_with_mnemonic("_Edit")
        edit_root.set_submenu(edit_menu)
        bar.append(edit_root)

        # View
        view_menu = Gtk.Menu()
        self.mode_edit = Gtk.RadioMenuItem.new_with_mnemonic(None, "_Markdown")
        self.mode_preview = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(
            self.mode_edit, "_Preview"
        )
        self.mode_split_v = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(
            self.mode_edit, "Split _Stacked (editor above preview)"
        )
        self.mode_split_h = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(
            self.mode_edit, "Split Side-by-_Side (editor left of preview)"
        )
        self._mode_items = {
            "markdown": self.mode_edit,
            "preview": self.mode_preview,
            "split-v": self.mode_split_v,
            "split-h": self.mode_split_h,
        }
        for name, item in self._mode_items.items():
            item.connect("toggled", self._on_mode_toggled, name)
        for item, accel in (
            (self.mode_edit, "<Primary>1"),
            (self.mode_preview, "<Primary>2"),
            (self.mode_split_v, "<Primary>3"),
            (self.mode_split_h, "<Primary>4"),
        ):
            key, mods = Gtk.accelerator_parse(accel)
            item.add_accelerator("activate", self.accel, key, mods, Gtk.AccelFlags.VISIBLE)
            view_menu.append(item)
        view_menu.append(Gtk.SeparatorMenuItem())

        self._item(view_menu, "_Font...", self.on_choose_font)
        self.ln_item = Gtk.CheckMenuItem.new_with_mnemonic("_Line Numbers")
        self.ln_item.set_active(self.config["line_numbers"])
        self.ln_item.connect("toggled", self._on_ln_toggled)
        view_menu.append(self.ln_item)
        self.sync_item = Gtk.CheckMenuItem.new_with_mnemonic("Sync _Scrolling in Split View")
        self.sync_item.set_active(self.config["sync_scroll"])
        self.sync_item.connect("toggled", self._on_sync_toggled)
        view_menu.append(self.sync_item)
        view_menu.append(Gtk.SeparatorMenuItem())

        # Theme: follow the system by default, or force dark / light.
        theme_root = None
        theme_radios = {}
        for key, label in (
            ("system", "Theme: _System"),
            ("dark", "Theme: _Dark"),
            ("light", "Theme: _Light"),
        ):
            radio = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(theme_root, label)
            if theme_root is None:
                theme_root = radio
            view_menu.append(radio)
            theme_radios[key] = radio
        theme_radios[self.config["theme"]].set_active(True)
        for key, radio in theme_radios.items():
            radio.connect("toggled", self._on_theme_toggled, key)

        view_root = Gtk.MenuItem.new_with_mnemonic("_View")
        view_root.set_submenu(view_menu)
        bar.append(view_root)

        # Help
        help_menu = Gtk.Menu()
        self._item(help_menu, "_About", self.on_about)
        help_root = Gtk.MenuItem.new_with_mnemonic("_Help")
        help_root.set_submenu(help_menu)
        bar.append(help_root)
        return bar

    # ------------------------------------------------------------------ find and replace
    def _ensure_find_win(self):
        if getattr(self, "_find_win", None) is not None:
            return
        win = Gtk.Window(title="Find", transient_for=self, destroy_with_parent=True)
        win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        win.set_resizable(False)
        win.set_border_width(10)
        grid = Gtk.Grid(row_spacing=8, column_spacing=8)
        win.add(grid)

        grid.attach(Gtk.Label(label="Find:", xalign=1), 0, 0, 1, 1)
        self.find_entry = Gtk.Entry(width_chars=32, activates_default=False)
        self.find_entry.set_hexpand(True)
        grid.attach(self.find_entry, 1, 0, 1, 1)
        prev_btn = Gtk.Button.new_with_mnemonic("_Previous")
        next_btn = Gtk.Button.new_with_mnemonic("_Next")
        box = Gtk.Box(spacing=6)
        box.pack_start(prev_btn, False, False, 0)
        box.pack_start(next_btn, False, False, 0)
        grid.attach(box, 2, 0, 1, 1)

        self.replace_label = Gtk.Label(label="Replace with:", xalign=1)
        self.replace_entry = Gtk.Entry(width_chars=32)
        self.replace_btn = Gtk.Button.new_with_mnemonic("Re_place")
        self.replace_all_btn = Gtk.Button.new_with_mnemonic("Replace _All")
        rbox = Gtk.Box(spacing=6)
        rbox.pack_start(self.replace_btn, False, False, 0)
        rbox.pack_start(self.replace_all_btn, False, False, 0)
        self._replace_widgets = (self.replace_label, self.replace_entry, rbox)
        grid.attach(self.replace_label, 0, 1, 1, 1)
        grid.attach(self.replace_entry, 1, 1, 1, 1)
        grid.attach(rbox, 2, 1, 1, 1)

        opts = Gtk.Box(spacing=14)
        self.replace_check = Gtk.CheckButton.new_with_mnemonic("Re_place mode")
        self.wrap_check = Gtk.CheckButton.new_with_mnemonic("_Wrap around")
        self.wrap_check.set_active(True)
        self.case_check = Gtk.CheckButton.new_with_mnemonic("Match _case")
        for w in (self.replace_check, self.wrap_check, self.case_check):
            opts.pack_start(w, False, False, 0)
        grid.attach(opts, 1, 2, 2, 1)

        self.find_status = Gtk.Label(label="", xalign=0)
        self.find_status.get_style_context().add_class("dim-label")
        grid.attach(self.find_status, 1, 3, 1, 1)
        close_btn = Gtk.Button.new_with_mnemonic("_Close")
        grid.attach(close_btn, 2, 3, 1, 1)

        self._find_win = win
        self._search_source = 0
        self._matches = []
        self.buffer.connect("changed", self._on_search_buffer_changed)

        next_btn.connect("clicked", lambda *_: self._find_step(True))
        prev_btn.connect("clicked", lambda *_: self._find_step(False))
        close_btn.connect("clicked", lambda *_: win.hide())
        self.replace_btn.connect("clicked", lambda *_: self._replace_current())
        self.replace_all_btn.connect("clicked", lambda *_: self._replace_all())
        self.replace_check.connect("toggled", lambda *_: self._sync_replace_ui())
        self.case_check.connect("toggled", lambda *_: self._on_query_changed())
        self.find_entry.connect("changed", lambda *_: self._on_query_changed())
        self.find_entry.connect("activate", lambda *_: self._find_step(True))
        self.replace_entry.connect("activate", lambda *_: self._replace_current())
        win.connect("key-press-event", self._on_find_key)
        win.connect("delete-event", lambda w, *_: (w.hide(), True)[1])
        win.connect("hide", lambda *_: (self._clear_search_highlight(), self.preview.set_search("", False)))
        self._sync_replace_ui()

    def _sync_replace_ui(self):
        # Replace only edits the Markdown source, so it is off while only the preview shows.
        can = self.view_mode != "preview"
        self.replace_check.set_sensitive(can)
        self.replace_check.set_tooltip_text(
            None if can else "Replace works in the editor. Switch to Markdown or a split view."
        )
        on = self.replace_check.get_active() and can
        for w in self._replace_widgets:
            w.set_visible(on)
            w.set_no_show_all(True)
        self._find_win.set_title("Find and Replace" if on else "Find")
        self._find_win.resize(1, 1)

    def _on_find_key(self, _win, event):
        if event.keyval == Gdk.KEY_Escape:
            self._find_win.hide()
            self.textview.grab_focus()
            return True
        if event.keyval in (Gdk.KEY_F3, Gdk.KEY_Return) and event.state & Gdk.ModifierType.SHIFT_MASK:
            self._find_step(False)
            return True
        if event.keyval == Gdk.KEY_F3:
            self._find_step(True)
            return True
        return False

    # ---- double-click word highlight
    def _on_editor_press(self, _view, event):
        if event.type == Gdk.EventType._2BUTTON_PRESS and event.button == 1:
            GLib.idle_add(self._editor_word_picked)
        return False

    def _editor_word_picked(self):
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            self._on_word_picked(self.buffer.get_text(bounds[0], bounds[1], False))
        return False

    def _on_selection_changed(self, buf, _pspec):
        if not buf.get_has_selection():
            self._word_clear()

    def _on_word_picked(self, text):
        """A word was double-clicked in the editor or the preview ("" means it was deselected)."""
        text = text.strip()
        if not text:
            self._word_clear()
            return
        if not re.fullmatch(r"\w+", text):
            return
        if getattr(self, "_find_win", None) is not None and self._find_win.get_visible():
            # The Find dialog is open: let it carry the word, so there is one set of highlights.
            self._quiet_query = True
            self.find_entry.set_text(text)
            self._quiet_query = False
            return
        self._word = text
        if self.buffer.get_tag_table().lookup("maderp-match") is None:
            self._update_search_tag(*self._editor_colors())
        self._clear_search_highlight()
        tag = self.buffer.get_tag_table().lookup("maderp-match")
        for s, e in find_all(self._search_text_plain(), text, False, True)[:20000]:
            self.buffer.apply_tag(
                tag, self.buffer.get_iter_at_offset(s), self.buffer.get_iter_at_offset(e)
            )
        if self._previewing():
            self.preview.set_search(text, False, True)

    def _word_clear(self):
        if not self._word:
            return
        self._word = ""
        self._clear_search_highlight()
        self.preview.set_search("", False)

    def _search_text_plain(self):
        return self.buffer.get_text(self.buffer.get_start_iter(), self.buffer.get_end_iter(), True)

    def _show_find(self, replace):
        self._word_clear()
        self._ensure_find_win()
        self.replace_check.set_active(replace)
        self._sync_replace_ui()
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            picked = self.buffer.get_text(bounds[0], bounds[1], False)
            if picked and "\n" not in picked:
                self.find_entry.set_text(picked)
        self._find_win.show_all()
        self._sync_replace_ui()
        self._find_win.present()
        on = replace and self.view_mode != "preview"
        (self.replace_entry if on and self.find_entry.get_text() else self.find_entry).grab_focus()
        self._search_refresh()
        if replace and not on:
            self.find_status.set_text("Replace works in the editor, not the preview")

    def _search_text(self):
        return self.buffer.get_text(self.buffer.get_start_iter(), self.buffer.get_end_iter(), True)

    def _search_opts(self):
        return self.find_entry.get_text(), self.case_check.get_active(), self.wrap_check.get_active()

    def _update_search_tag(self, bg, fg):
        """Matches use the editor colors swapped: text color as background, background as text."""
        table = self.buffer.get_tag_table()
        tag = table.lookup("maderp-match")
        if tag is None:
            tag = self.buffer.create_tag("maderp-match")
        tag.set_property("background-rgba", fg)
        tag.set_property("foreground-rgba", bg)

    def _clear_search_highlight(self):
        tag = self.buffer.get_tag_table().lookup("maderp-match")
        if tag is not None:
            self.buffer.remove_tag(tag, self.buffer.get_start_iter(), self.buffer.get_end_iter())

    def _search_refresh(self):
        """Re-highlight every match and update the count."""
        self._search_source = 0
        if getattr(self, "_find_win", None) is None or not self._find_win.get_visible():
            return False
        if self.buffer.get_tag_table().lookup("maderp-match") is None:
            self._update_search_tag(*self._editor_colors())
        self._clear_search_highlight()
        query, case, _wrap = self._search_opts()
        # The preview is highlighted too whenever it is on screen.
        self.preview.search_cb = self._on_preview_search
        self.preview.set_search(query if self._previewing() else "", case)
        self._matches = find_all(self._search_text(), query, case)
        tag = self.buffer.get_tag_table().lookup("maderp-match")
        for s, e in self._matches[:20000]:
            self.buffer.apply_tag(
                tag, self.buffer.get_iter_at_offset(s), self.buffer.get_iter_at_offset(e)
            )
        if self.view_mode != "preview":
            self._set_status()
        return False

    def _on_preview_search(self, raw):
        """Result from the preview's find; it only owns the status line in preview mode."""
        if self.view_mode != "preview" or not self.find_entry.get_text():
            return
        try:
            idx, n, wrapped = (int(x) for x in raw.split("|"))
        except ValueError:
            return
        if n == 0:
            msg = "No matches"
        else:
            msg = f"{idx} of {n}" if idx else f"{n} match" + ("" if n == 1 else "es")
        self.find_status.set_text(msg + ("  (wrapped around)" if wrapped else ""))

    def _set_status(self, note=""):
        query = self.find_entry.get_text()
        n = len(self._matches)
        if not query:
            msg = ""
        elif n == 0:
            msg = "No matches"
        else:
            bounds = self.buffer.get_selection_bounds()
            idx = None
            if bounds:
                start = bounds[0].get_offset()
                for i, (s, _e) in enumerate(self._matches):
                    if s == start:
                        idx = i + 1
                        break
            msg = f"{idx} of {n}" if idx else f"{n} match" + ("" if n == 1 else "es")
        self.find_status.set_text(f"{msg}  {note}".strip())

    def _on_search_buffer_changed(self, _buf):
        if self._search_source == 0 and self._find_win.get_visible():
            self._search_source = GLib.idle_add(self._search_refresh)

    def _on_query_changed(self):
        self._search_refresh()
        if not self._quiet_query:
            self._find_step(True, incremental=True)

    def _find_step(self, forward, incremental=False):
        if getattr(self, "_find_win", None) is None:
            self._show_find(False)
            return
        query, case, wrap = self._search_opts()
        if not query:
            self._set_status()
            return
        self._word_clear()
        if not self._find_win.get_visible():
            # F3 with the dialog closed: bring the highlights back in every pane that is
            # showing, so the preview isn't left out. The dialog is shown without grabbing focus.
            self._find_win.show_all()
            self._sync_replace_ui()
            self._search_refresh()
        if self.view_mode == "preview":
            self.preview.search_cb = self._on_preview_search
            self.preview.search_step(forward, wrap, first=incremental)
            return
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            pos = bounds[0].get_offset() if (incremental or not forward) else bounds[1].get_offset()
        else:
            pos = self.buffer.get_iter_at_mark(self.buffer.get_insert()).get_offset()
        text = self._search_text()
        fn = find_next if forward else find_prev
        hit = fn(text, query, pos, case, wrap)
        if hit is None:
            self._set_status("(wrap around is off)" if not wrap and self._matches else "")
            return
        s, e, wrapped = hit
        self.buffer.select_range(self.buffer.get_iter_at_offset(s), self.buffer.get_iter_at_offset(e))
        self.textview.scroll_to_mark(self.buffer.get_insert(), 0.15, False, 0, 0)
        self._set_status("(wrapped around)" if wrapped else "")

    def _replace_current(self):
        query, case, _wrap = self._search_opts()
        if not query or self.view_mode == "preview":
            return
        bounds = self.buffer.get_selection_bounds()
        if bounds:
            picked = self.buffer.get_text(bounds[0], bounds[1], False)
            same = picked == query if case else picked.casefold() == query.casefold()
            if same:
                buf = self.buffer
                buf.begin_user_action()
                start = bounds[0].get_offset()
                buf.delete(bounds[0], bounds[1])
                buf.insert(buf.get_iter_at_offset(start), self.replace_entry.get_text())
                buf.end_user_action()
        self._find_step(True)

    def _replace_all(self):
        query, case, _wrap = self._search_opts()
        if self.view_mode == "preview":
            return
        matches = find_all(self._search_text(), query, case)
        if not matches:
            self._set_status()
            return
        repl = self.replace_entry.get_text()
        buf = self.buffer
        buf.begin_user_action()
        for s, e in reversed(matches):  # back to front so earlier offsets stay valid
            buf.delete(buf.get_iter_at_offset(s), buf.get_iter_at_offset(e))
            buf.insert(buf.get_iter_at_offset(s), repl)
        buf.end_user_action()
        self._search_refresh()
        n = len(matches)
        self.find_status.set_text(f"Replaced {n} match" + ("" if n == 1 else "es"))

    # ------------------------------------------------------------------ fonts
    def _apply_font(self):
        # CSS instead of the deprecated Gtk.Widget.override_font().
        desc = Pango.FontDescription(self.config["font"])
        rules = []
        family = desc.get_family()
        if family:
            safe = family.split(",")[0].strip().replace("\\", "").replace('"', "")
            rules.append('font-family: "%s";' % safe)
        size = desc.get_size()
        if size > 0:
            unit = "px" if desc.get_size_is_absolute() else "pt"
            rules.append("font-size: %s%s;" % (round(size / Pango.SCALE, 2), unit))
        rules.append("font-weight: %d;" % int(desc.get_weight()))
        italic = desc.get_style() in (Pango.Style.ITALIC, Pango.Style.OBLIQUE)
        rules.append("font-style: %s;" % ("italic" if italic else "normal"))
        css = "textview { %s }" % " ".join(rules)

        ctx = self.textview.get_style_context()
        if getattr(self, "_font_provider", None) is not None:
            ctx.remove_provider(self._font_provider)
        self._font_provider = Gtk.CssProvider()
        self._font_provider.load_from_data(css.encode("utf-8"))
        ctx.add_provider(self._font_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        GLib.idle_add(self._update_gutter_size)  # digit width depends on the font

    def on_choose_font(self, *_):
        dlg = Gtk.FontChooserDialog(title="Choose Font", transient_for=self)
        dlg.set_font(self.config["font"])
        if dlg.run() == Gtk.ResponseType.OK:
            font = dlg.get_font()
            if font:
                self.config["font"] = font
                save_setting(self.config, "font")
                self._apply_font()
        dlg.destroy()

    # ------------------------------------------------------------------ line numbers
    def _setup_line_numbers(self):
        """Own gutter renderer so the numbers get their own quiet colors."""
        if GtkSource is None:
            return
        try:
            r = GtkSource.GutterRendererText()
            r.set_alignment_mode(GtkSource.GutterRendererAlignmentMode.FIRST)
            r.set_alignment(1.0, 0.5)
            r.set_padding(8, 0)
            r.connect("query-data", self._on_ln_query)
            self.textview.get_gutter(Gtk.TextWindowType.LEFT).insert(r, 0)
            r.set_visible(self.config["line_numbers"])
            self._ln = r
        except Exception:
            self._ln = None  # fall back to the built-in numbers (default colors)
        self._apply_line_numbers()

    def _apply_line_numbers(self):
        on = self.config["line_numbers"]
        if self._ln is not None:
            self._ln.set_visible(on)
            self._update_gutter_size()
        elif GtkSource is not None:
            self.textview.set_show_line_numbers(on)

    def _on_ln_toggled(self, item):
        self.config["line_numbers"] = item.get_active()
        save_setting(self.config, "line_numbers")
        self._apply_line_numbers()

    def _on_ln_query(self, renderer, start, _end, state):
        n = start.get_line() + 1
        current = bool(state & GtkSource.GutterRendererState.CURSOR)
        color = self._ln_hi if current else self._ln_fg
        renderer.set_markup('<span foreground="%s">%d</span>' % (color, n), -1)

    def _update_gutter_size(self):
        if self._ln is None or not self.config["line_numbers"]:
            return
        digits = max(3, len(str(self.buffer.get_line_count())))
        try:
            width, _height = self._ln.measure_markup("9" * digits)
            self._ln.set_size(width)
        except Exception:
            pass

    def _update_gutter_colors(self, bg, fg):
        def mix(t):
            return Gdk.RGBA(
                red=bg.red + (fg.red - bg.red) * t,
                green=bg.green + (fg.green - bg.green) * t,
                blue=bg.blue + (fg.blue - bg.blue) * t,
                alpha=1.0,
            )

        def hexcolor(c):
            return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in (c.red, c.green, c.blue))

        # Muted: halfway between background and text. The line the cursor is on
        # gets a bit more weight so you can still find your place.
        self._ln_fg = hexcolor(mix(0.5))
        self._ln_hi = hexcolor(mix(0.78))
        if self._ln is not None:
            self._ln.set_background(mix(0.05))  # gutter barely different from the page
            self._ln.queue_draw()

    # ------------------------------------------------------------------ theme
    def _gtk_is_dark(self):
        settings = Gtk.Settings.get_default()
        if settings.get_property("gtk-application-prefer-dark-theme"):
            return True
        ok, base = Gtk.TextView().get_style_context().lookup_color("theme_base_color")
        if ok:
            return (0.299 * base.red + 0.587 * base.green + 0.114 * base.blue) < 0.5
        return "dark" in (settings.get_property("gtk-theme-name") or "").lower()

    def _apply_scheme(self):
        """Pick a GtkSourceView color scheme that matches the GTK theme."""
        if GtkSource is None:
            return
        manager = GtkSource.StyleSchemeManager.get_default()
        for sid in DARK_SCHEMES if self._gtk_is_dark() else LIGHT_SCHEMES:
            scheme = manager.get_scheme(sid)
            if scheme is not None:
                current = self.buffer.get_style_scheme()
                if current is None or current.get_id() != sid:
                    self.buffer.set_style_scheme(scheme)
                return

    def _editor_colors(self):
        """Background and text colors the editor is actually showing."""
        if GtkSource is not None:
            scheme = self.buffer.get_style_scheme()
            style = scheme.get_style("text") if scheme is not None else None
            if style is not None and style.props.background_set and style.props.foreground_set:
                bg, fg = Gdk.RGBA(), Gdk.RGBA()
                if bg.parse(style.props.background) and fg.parse(style.props.foreground):
                    return bg, fg
        ctx = self.textview.get_style_context()
        fg = ctx.get_color(Gtk.StateFlags.NORMAL)
        ok, bg = ctx.lookup_color("theme_base_color")
        if not ok:
            ok, bg = ctx.lookup_color("theme_bg_color")
        if not ok:
            bg = Gdk.RGBA()
            bg.parse("#ffffff")
        return bg, fg

    # ------------------------------------------------------------------ theme (GTK dark/light)
    def _apply_theme(self):
        settings = Gtk.Settings.get_default()
        system_name, system_dark = system_theme()
        mode = self.config["theme"]
        if mode == "system":
            name, dark = system_name, system_dark
        else:
            dark = mode == "dark"
            # Swap to the theme's light or dark sibling. If it has none, only the hint is left.
            name = (theme_variant(system_name, dark) if system_name else None) or system_name
        if name and settings.get_property("gtk-theme-name") != name:
            settings.set_property("gtk-theme-name", name)
        settings.set_property("gtk-application-prefer-dark-theme", dark)

    def _on_theme_toggled(self, radio, key):
        if radio.get_active():
            self.config["theme"] = key
            save_setting(self.config, "theme")
            self._apply_theme()
            GLib.idle_add(self._sync_preview_colors)

    def _sync_preview_colors(self):
        self._apply_scheme()
        bg, fg = self._editor_colors()
        ok, link = self.textview.get_style_context().lookup_color("link_color")
        if not ok:
            link = fg
        self.preview.set_colors(bg, fg, link)
        self._update_gutter_colors(bg, fg)
        self._update_search_tag(bg, fg)
        if getattr(self, "_find_win", None) is not None and self._find_win.get_visible():
            self._search_refresh()
        return False

    # ------------------------------------------------------------------ modes
    def _on_mode_toggled(self, item, name):
        if not item.get_active():
            return
        self._apply_view_mode(name)
        if self.config.get("view_mode") != name:
            self.config["view_mode"] = name
            save_setting(self.config, "view_mode")  # new windows open in this layout

    def _set_mode(self, name):
        # Activating the radio item keeps the View menu and the status bar in step.
        self._mode_items[name].set_active(True)

    def _apply_view_mode(self, name):
        self.view_mode = name
        editor_shown = name != "preview"
        preview_shown = name != "markdown"
        self.edit_scroll.set_visible(editor_shown)
        self.preview.set_visible(preview_shown)
        if name in ("split-v", "split-h"):
            self.paned.set_orientation(
                Gtk.Orientation.VERTICAL if name == "split-v" else Gtk.Orientation.HORIZONTAL
            )
            GLib.idle_add(self._center_split)
            GLib.timeout_add(350, self._sync_from_editor)
        self._update_mode_button()
        if getattr(self, "_find_win", None) is not None and self._find_win.get_visible():
            self._sync_replace_ui()
            self._search_refresh()
        elif self._word and preview_shown:
            self.preview.set_search(self._word, False, True)
        if preview_shown:
            self._render_now()
        if editor_shown:
            self.textview.grab_focus()

    # ------------------------------------------------------------------ scroll sync
    def _splitting(self):
        return self.view_mode in ("split-v", "split-h")

    def _sync_active(self):
        return self.config["sync_scroll"] and self._splitting()

    def _on_sync_toggled(self, item):
        self.config["sync_scroll"] = item.get_active()
        save_setting(self.config, "sync_scroll")
        if item.get_active():
            self._sync_from_editor()  # line the preview up right away

    def _on_editor_scrolled(self, adj):
        # Both panes report scrolls, including the ones we cause ourselves. After pushing
        # one pane we ignore the other for a moment so they don't chase each other.
        if not self._sync_active() or time.monotonic() < self._ignore_editor_until:
            return
        self._ignore_preview_until = time.monotonic() + 0.2
        self.preview.set_scroll_fraction(adj_fraction(adj))

    def _on_preview_scrolled(self, frac):
        if not self._sync_active() or time.monotonic() < self._ignore_preview_until:
            return
        self._ignore_editor_until = time.monotonic() + 0.2
        adj_set_fraction(self.edit_scroll.get_vadjustment(), frac)

    def _sync_from_editor(self):
        """Line the preview up with the editor (after a render, or entering a split)."""
        if self._sync_active():
            self._ignore_preview_until = time.monotonic() + 0.2
            self.preview.set_scroll_fraction(adj_fraction(self.edit_scroll.get_vadjustment()))
        return False

    def _center_split(self):
        if self.view_mode in ("split-v", "split-h"):
            vertical = self.view_mode == "split-v"
            size = self.paned.get_allocated_height() if vertical else self.paned.get_allocated_width()
            if size > 1:
                self.paned.set_position(size // 2)
        return False

    def _on_mode_btn(self, *_):
        # Memo: switches editor <-> preview, or leaves a split view for the plain editor.
        if self.view_mode in ("split-v", "split-h") or self.view_mode == "preview":
            self._set_mode("markdown")
        else:
            self._set_mode("preview")

    def _on_layout_btn(self, layout):
        if layout == "normal":
            if self.view_mode in ("split-v", "split-h"):
                self._set_mode("markdown")
        else:
            self._set_mode(layout)

    def _emoji_button(self, glyph, callback):
        btn = Gtk.Button()
        btn.set_relief(Gtk.ReliefStyle.NONE)
        btn.set_can_focus(False)  # don't pull focus out of the editor
        label = Gtk.Label()
        label.set_markup('<span size="large">%s</span>' % glyph)
        btn.add(label)
        btn.connect("clicked", callback)
        return btn

    def _group_divider(self):
        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.set_margin_top(4)
        sep.set_margin_bottom(4)
        return sep

    def _update_mode_button(self):
        mode = self.view_mode
        split = mode in ("split-v", "split-h")
        lit, dim = 1.0, 0.35
        self.mode_btn.set_opacity(lit if mode == "markdown" else dim)
        self.btn_normal.set_opacity(lit if not split else dim)
        self.btn_split_v.set_opacity(lit if mode == "split-v" else dim)
        self.btn_split_h.set_opacity(lit if mode == "split-h" else dim)
        self.mode_btn.set_tooltip_text(
            {
                "markdown": "Editing Markdown. Click for preview (Ctrl+2)",
                "preview": "Preview. Click to edit (Ctrl+1)",
            }.get(mode, "Leave split view and edit (Ctrl+1)")
        )
        self.btn_normal.set_tooltip_text("Single pane (Ctrl+1 / Ctrl+2)")
        self.btn_split_v.set_tooltip_text("Split: editor above, preview below (Ctrl+3)")
        self.btn_split_h.set_tooltip_text("Split: editor left, preview right (Ctrl+4)")

    def _previewing(self):
        """True whenever the preview pane is on screen (preview or either split)."""
        return self.view_mode != "markdown"

    def _render_now(self):
        self._render_source = 0
        base_dir = os.path.dirname(os.path.abspath(self.filename)) if self.filename else None
        start, end = self.buffer.get_bounds()
        self.preview.render(self.buffer.get_text(start, end, True), base_dir)
        if self._splitting():
            GLib.timeout_add(150, self._sync_from_editor)
        return False

    # ------------------------------------------------------------------ events
    def _mark_saved(self):
        """Remember the buffer as it is now as the saved state, so undoing back to it clears
        the unsaved flag instead of leaving it set."""
        self.modified = False
        self._saved_text = self._buffer_text()

    def _buffer_text(self):
        start, end = self.buffer.get_bounds()
        return self.buffer.get_text(start, end, True)

    def _on_changed(self, _buf):
        self._word_clear()  # the highlighted word's positions are stale after an edit
        # Cheap length check first; only compare the text when the lengths agree.
        saved = self._saved_text
        self.modified = (
            self.buffer.get_char_count() != len(saved) or self._buffer_text() != saved
        )
        self._update_title()
        self._update_status()
        # Live update: debounce re-render while the preview is showing.
        if self._previewing():
            if self._render_source:
                GLib.source_remove(self._render_source)
            self._render_source = GLib.timeout_add(120, self._render_now)

    def _update_title(self):
        name = os.path.basename(self.filename) if self.filename else "Untitled"
        self.set_title("%s%s - %s" % ("*" if self.modified else "", name, APP_NAME))
        self._update_save_button()

    def _update_save_button(self):
        btn = getattr(self, "save_btn", None)
        if btn is None:
            return
        ctx = btn.get_style_context()
        ctx.remove_class("maderp-saved" if self.modified else "maderp-dirty")
        ctx.add_class("maderp-dirty" if self.modified else "maderp-saved")
        btn.set_tooltip_text(
            "Unsaved changes. Click to save (Ctrl+S)" if self.modified else "All changes saved"
        )

    def _on_save_btn(self, *_):
        if self.modified:
            self.on_save()

    def _update_status(self):
        it = self.buffer.get_iter_at_mark(self.buffer.get_insert())
        self.status.set_text(
            "Ln %d, Col %d   |   %d chars"
            % (it.get_line() + 1, it.get_line_offset() + 1, self.buffer.get_char_count())
        )

    def _on_delete(self, *_):
        closing = self._confirm_discard()
        if closing and self._geom_source:
            GLib.source_remove(self._geom_source)
            self._save_geometry()  # don't lose a move or resize made in the last half second
        return not closing

    # ------------------------------------------------------------------ window geometry
    def _on_screen(self, x, y):
        """Is (x, y) on a connected monitor? Guards against a saved spot on an unplugged screen."""
        try:
            display = Gdk.Display.get_default()
            for i in range(display.get_n_monitors()):
                g = display.get_monitor(i).get_geometry()
                if g.x <= x < g.x + g.width and g.y <= y < g.y + g.height:
                    return True
            return False
        except Exception:
            return True

    def _restore_geometry(self, app):
        win = self.config.get("window") or {}
        width = min(max(win.get("width", 900), 300), 10000)
        height = min(max(win.get("height", 700), 200), 10000)
        self.set_default_size(width, height)
        others = len(app.windows()) - 1 if app is not None and hasattr(app, "windows") else 0
        self._cascade = 30 * min(max(others, 0), 10)
        if "x" in win and "y" in win:
            x, y = win["x"] + self._cascade, win["y"] + self._cascade
            if self._on_screen(x + 60, y + 30):  # the titlebar has to be reachable
                self.move(x, y)
        if win.get("maximized"):
            self.maximize()

    def _on_configure(self, *_):
        if not self._maximized:
            self._schedule_geometry_save()
        return False

    def _on_window_state(self, _widget, event):
        self._maximized = bool(event.new_window_state & Gdk.WindowState.MAXIMIZED)
        self._schedule_geometry_save()
        return False

    def _schedule_geometry_save(self):
        # Resizing or dragging fires this many times a second, so wait until it settles.
        if self._geom_source:
            GLib.source_remove(self._geom_source)
        self._geom_source = GLib.timeout_add(500, self._save_geometry)

    def _save_geometry(self):
        self._geom_source = 0
        win = dict(self.config.get("window") or {})
        if not self._maximized:  # while maximized, keep the last normal size to come back to
            width, height = self.get_size()
            x, y = self.get_position()
            win.update(width=width, height=height, x=x - self._cascade, y=y - self._cascade)
        win["maximized"] = self._maximized
        if win != self.config.get("window"):
            self.config["window"] = win
            save_setting(self.config, "window")
        return False

    # ------------------------------------------------------------------ file ops
    def _confirm_discard(self):
        """Return True if it is OK to proceed (saved, discarded, or nothing to lose)."""
        if not self.modified:
            return True
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            text="Save changes to this document?",
        )
        dlg.format_secondary_text("Your changes will be lost if you don't save them.")
        dlg.add_button("Discard", Gtk.ResponseType.REJECT)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button("Save", Gtk.ResponseType.ACCEPT)
        dlg.set_default_response(Gtk.ResponseType.ACCEPT)
        resp = dlg.run()
        dlg.destroy()
        if resp == Gtk.ResponseType.ACCEPT:
            return self.on_save()
        return resp == Gtk.ResponseType.REJECT

    def _md_filters(self, dialog):
        f = Gtk.FileFilter()
        f.set_name("Markdown (*.md, *.markdown)")
        f.add_pattern("*.md")
        f.add_pattern("*.markdown")
        dialog.add_filter(f)
        a = Gtk.FileFilter()
        a.set_name("All files")
        a.add_pattern("*")
        dialog.add_filter(a)

    def _replace_text(self, text):
        """Swap the whole document without it landing on the undo stack or marking it modified."""
        self.buffer.handler_block_by_func(self._on_changed)
        if GtkSource is not None:
            self.buffer.begin_not_undoable_action()
        self.buffer.set_text(text)
        if GtkSource is not None:
            self.buffer.end_not_undoable_action()
        self.buffer.handler_unblock_by_func(self._on_changed)

    def _load_path(self, path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            self._error("Could not open file", str(exc))
            return
        self._replace_text(text)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.filename = path
        self._mark_saved()
        self._update_title()
        self._update_status()
        if self._previewing():
            self._render_now()

    def _error(self, title, detail):
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dlg.format_secondary_text(detail)
        dlg.run()
        dlg.destroy()

    def on_new(self, *_):
        if not self._confirm_discard():
            return
        self._replace_text("")
        self.filename = None
        self._mark_saved()
        self._update_title()
        self._update_status()
        if self._previewing():
            self._render_now()

    @property
    def real_path(self):
        """Resolved path of the open file (None for an unsaved document)."""
        return os.path.realpath(self.filename) if self.filename else None

    def is_pristine(self):
        """An untouched, empty, unnamed window that can be reused for a file."""
        return self.filename is None and not self.modified and self.buffer.get_char_count() == 0

    def on_open(self, *_):
        dlg = Gtk.FileChooserDialog(
            title="Open", transient_for=self, action=Gtk.FileChooserAction.OPEN
        )
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Open", Gtk.ResponseType.OK)
        self._md_filters(dlg)
        chosen = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
        dlg.destroy()
        if not chosen:
            return
        # Already open (here or in another window)? Switch to it instead of loading again.
        app = self.get_application()
        other = app.find_window(chosen) if app else None
        if other is not None:
            other.present()
            return
        if self._confirm_discard():
            self._load_path(chosen)

    def on_save(self, *_):
        if not self.filename:
            return self.on_save_as()
        return self._write(self.filename)

    def on_save_as(self, *_):
        dlg = Gtk.FileChooserDialog(
            title="Save As", transient_for=self, action=Gtk.FileChooserAction.SAVE
        )
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
        dlg.set_do_overwrite_confirmation(True)
        self._md_filters(dlg)
        dlg.set_current_name(
            os.path.basename(self.filename) if self.filename else "untitled.md"
        )
        ok = False
        if dlg.run() == Gtk.ResponseType.OK:
            ok = self._write(dlg.get_filename())
        dlg.destroy()
        return ok

    def _write(self, path):
        start, end = self.buffer.get_bounds()
        text = self.buffer.get_text(start, end, True)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            self._error("Could not save file", str(exc))
            return False
        self.filename = path
        self._mark_saved()
        self._update_title()
        return True

    def on_about(self, *_):
        dlg = Gtk.AboutDialog(transient_for=self, modal=True)
        dlg.set_program_name(APP_NAME)
        dlg.set_version(__version__)
        dlg.set_comments(APP_DESCRIPTION)
        dlg.set_website(REPO_URL)
        dlg.set_website_label(REPO_URL)
        if Gtk.IconTheme.get_default().has_icon("maderp"):
            dlg.set_logo_icon_name("maderp")
        else:  # running from source, not installed
            local = os.path.join(os.path.dirname(os.path.realpath(__file__)), "maderp.svg")
            try:
                from gi.repository import GdkPixbuf

                dlg.set_logo(GdkPixbuf.Pixbuf.new_from_file_at_size(local, 96, 96))
            except Exception:
                dlg.set_logo_icon_name("text-x-generic")
        dlg.run()
        dlg.destroy()

    def on_quit(self, *_):
        # Close every window; each one asks about unsaved changes and can cancel the quit.
        app = self.get_application()
        windows = app.windows() if app else [self]
        for win in windows:
            win.present()
            win.close()
            if win.get_realized() and win.get_visible():
                break  # the user cancelled: stop here


class MaderpApp(Gtk.Application):
    """One process, one window per file. Opening a file that is already open
    (for example a second click in Nemo) raises its window instead of opening another."""

    def __init__(self):
        super().__init__(
            application_id="io.github.z_tb.maderp",
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )

    def windows(self):
        return [w for w in self.get_windows() if isinstance(w, EditorWindow)]

    def find_window(self, path):
        target = os.path.realpath(path)
        for win in self.windows():
            if win.real_path == target:
                return win
        return None

    def do_activate(self):
        wins = self.windows()
        if wins:
            wins[0].present()
        else:
            EditorWindow(self)

    def do_open(self, files, _n_files, _hint):
        for gfile in files:
            path = gfile.get_path()
            if not path:
                continue
            win = self.find_window(path)
            if win is None:
                blank = next((w for w in self.windows() if w.is_pristine()), None)
                if blank is not None:
                    blank._load_path(path)
                    win = blank
                else:
                    win = EditorWindow(self, path)
            win.present()


def main():
    # Answer before touching GTK, so it also works in a terminal with no display.
    if len(sys.argv) > 1 and sys.argv[1] in ("--version", "-V"):
        print("%s %s" % (APP_NAME, __version__))
        return

    # Must match the launcher's StartupWMClass so the panel groups the window correctly.
    GLib.set_prgname("maderp")
    GLib.set_application_name(APP_NAME)
    Gtk.Window.set_default_icon_name("maderp")
    local_icon = os.path.join(os.path.dirname(os.path.realpath(__file__)), "maderp.svg")
    if not Gtk.IconTheme.get_default().has_icon("maderp") and os.path.exists(local_icon):
        Gtk.Window.set_default_icon_from_file(local_icon)  # running from source, not installed

    sys.exit(MaderpApp().run(sys.argv))


if __name__ == "__main__":
    main()
