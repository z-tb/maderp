"""Shared test setup.

maderp.py imports GTK at the top. If PyGObject is installed (as on CI and on your desktop) the
real thing is used. If it isn't, a stand-in is put in its place so the pure-logic tests still
run. The window tests need the real GTK and a display, and skip themselves otherwise.
"""

import importlib
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

GTK_IS_STUBBED = False


class _Stub:
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return _Stub()

    def __getattr__(self, name):
        return _Stub()


class _StubMeta(type):
    def __getattr__(cls, name):
        return _Stub()


def _install_stub():
    class Base(metaclass=_StubMeta):
        def __init__(self, *args, **kwargs):
            pass

        def __getattr__(self, name):
            return _Stub()

    def make(name):
        return type(name, (Base,), {})

    repo = types.ModuleType("gi.repository")
    names = {n: make(n) for n in ("Gdk", "Gio", "GLib", "Gtk", "Pango")}
    names["Gtk"].Window = make("Window")
    names["Gtk"].Application = make("Application")
    names["Gtk"].ScrolledWindow = make("ScrolledWindow")
    for n, v in names.items():
        setattr(repo, n, v)  # GtkSource and WebKit2 stay missing, like an install without them

    gi = types.ModuleType("gi")
    gi.require_version = lambda *a, **k: None
    gi.repository = repo
    sys.modules["gi"] = gi
    sys.modules["gi.repository"] = repo


try:
    import gi  # noqa: F401
    from gi.repository import Gtk  # noqa: F401
except Exception:
    _install_stub()
    GTK_IS_STUBBED = True


@pytest.fixture(scope="session")
def maderp():
    return importlib.import_module("maderp")


@pytest.fixture
def config_dir(maderp, tmp_path, monkeypatch):
    """Point maderp's config files at a temp folder so tests never touch the real settings."""
    monkeypatch.setattr(maderp, "CONFIG_PATH", str(tmp_path / "new" / "config.json"))
    monkeypatch.setattr(maderp, "LEGACY_CONFIG_PATH", str(tmp_path / "old" / "config.json"))
    return tmp_path
