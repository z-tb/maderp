"""Release hygiene: version numbers agree and the packaging works."""

import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def test_version_is_semver(maderp):
    assert re.fullmatch(r"\d+\.\d+\.\d+", maderp.__version__)


def test_changelog_top_entry_matches_version(maderp):
    first = re.search(r"^## (\S+)", read("CHANGELOG.md"), re.M).group(1)
    assert first == maderp.__version__


def test_version_flag(maderp, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["maderp", "--version"])
    maderp.main()
    assert capsys.readouterr().out.strip() == "maderp %s" % maderp.__version__


def test_desktop_template_has_prefix_placeholder():
    text = read("maderp.desktop.in")
    assert "Exec=@PREFIX@/bin/maderp" in text
    assert "Icon=maderp" in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_install_script_syntax():
    subprocess.run(["bash", "-n", os.path.join(ROOT, "install.sh")], check=True)


@pytest.mark.skipif(
    shutil.which("make") is None or shutil.which("dpkg-deb") is None,
    reason="needs make and dpkg-deb",
)
def test_make_deb_builds_matching_package(maderp, tmp_path):
    work = tmp_path / "src"
    work.mkdir()
    for name in ("Makefile", "maderp.py", "maderp.svg", "maderp.desktop.in",
                 "CHANGELOG.md", "README.md"):
        shutil.copy(os.path.join(ROOT, name), work / name)
    subprocess.run(["make", "deb"], cwd=work, check=True, capture_output=True)
    deb = work / "dist" / ("maderp_%s_all.deb" % maderp.__version__)
    assert deb.exists()
    fields = subprocess.run(
        ["dpkg-deb", "-f", str(deb), "Package", "Version"],
        check=True, capture_output=True, text=True,
    ).stdout
    assert "Package: maderp" in fields
    assert "Version: %s" % maderp.__version__ in fields
    listing = subprocess.run(
        ["dpkg-deb", "-c", str(deb)], check=True, capture_output=True, text=True
    ).stdout
    assert "./usr/bin/maderp" in listing
    assert "./usr/share/applications/maderp.desktop" in listing
