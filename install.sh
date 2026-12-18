#!/usr/bin/env bash
# System-wide install of maderp (command, icon and desktop launcher).
#   sudo ./install.sh        install under /usr/local
#   sudo ./install.sh -u     uninstall (also cleans older mdview and per-user installs)
#   ./install.sh -h          help
# Optional: PREFIX=/opt/local sudo -E ./install.sh   (default PREFIX=/usr/local)
set -euo pipefail

usage() {
    cat <<USAGE
Usage: $0 [-u|--uninstall] [-h|--help]

  (no flag)       install maderp under \$PREFIX (default /usr/local)
  -u, --uninstall remove what this script installed, plus files left by the
                  earlier "mdview" name and by per-user installs in ~/.local
  -h, --help      show this help
USAGE
}

mode=install
case "${1:-}" in
    "")                mode=install ;;
    -u|--uninstall)    mode=uninstall ;;
    -h|--help)         usage; exit 0 ;;
    *)                 usage >&2; exit 2 ;;
esac

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
prefix="${PREFIX:-/usr/local}"
dest="${DESTDIR:-}"   # staging root, for packaging or testing only

if [[ -z "$dest" && $EUID -ne 0 ]]; then
    echo "Needs root for $prefix, re-running with sudo..."
    exec sudo -E PREFIX="$prefix" "$0" "$@"
fi

bin="$dest$prefix/bin/maderp"
icon="$dest$prefix/share/icons/hicolor/scalable/apps/maderp.svg"
desk="$dest$prefix/share/applications/maderp.desktop"

# Names used by earlier releases (the app was called mdview before maderp).
old_bin="$dest$prefix/bin/mdview"
old_icon="$dest$prefix/share/icons/hicolor/scalable/apps/mdview.svg"
old_desk="$dest$prefix/share/applications/mdview.desktop"

# The user whose ~/.local may hold an older install: the person who ran sudo,
# otherwise whoever is running this.
if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != root ]]; then
    user_name="$SUDO_USER"
    user_home="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
else
    user_name=""
    user_home="${HOME:-}"
fi

as_user() {  # run a command as the invoking user when we are root via sudo
    if [[ -n "$user_name" ]]; then sudo -u "$user_name" "$@"; else "$@"; fi
}

removed=0
remove_path() {
    if [[ -e "$1" || -L "$1" ]]; then
        rm -rf -- "$1"
        echo "  removed $1"
        removed=$((removed + 1))
    fi
}

refresh_system_caches() {
    [[ -n "$dest" ]] && return 0
    gtk-update-icon-cache -q -f "$prefix/share/icons/hicolor" 2>/dev/null || true
    update-desktop-database -q "$prefix/share/applications" 2>/dev/null || true
}

remove_old_system_install() {
    remove_path "$old_bin"
    remove_path "$old_icon"
    remove_path "$old_desk"
}

# Per-user files from earlier installs (md_editor.py / gtk-md-editor / mdview
# names) and any per-user copy of the current names.
remove_user_install() {
    [[ -n "$user_home" && -d "$user_home" ]] || return 0
    local data="${XDG_DATA_HOME:-}"
    # Under sudo, XDG_DATA_HOME may belong to root; trust only the user's home.
    [[ -n "$user_name" || -z "$data" ]] && data="$user_home/.local/share"
    local lbin="$user_home/.local/bin"
    local icons="$data/icons/hicolor/scalable/apps"
    local apps="$data/applications"
    local n

    echo "Checking per-user files for ${user_name:-$(id -un)} under $data ..."
    for n in gtk-md-editor mdview maderp; do
        remove_path "$data/$n"
        remove_path "$lbin/$n"
        remove_path "$icons/$n.svg"
        remove_path "$apps/$n.desktop"
    done

    if [[ -z "$dest" ]]; then
        as_user gtk-update-icon-cache -q -f "$data/icons/hicolor" 2>/dev/null || true
        as_user update-desktop-database -q "$apps" 2>/dev/null || true
    fi
}

if [[ $mode == uninstall ]]; then
    echo "Removing system files under $dest$prefix ..."
    remove_path "$bin"
    remove_path "$icon"
    remove_path "$desk"
    remove_old_system_install
    refresh_system_caches
    remove_user_install
    if [[ $removed -eq 0 ]]; then
        echo "Nothing to remove: maderp was not installed."
    else
        echo "Done. Your settings in ~/.config/maderp (and the older ~/.config/gtk-md-editor) were left alone."
    fi
    exit 0
fi

for f in maderp.py maderp.svg; do
    [[ -f "$here/$f" ]] || { echo "Missing $here/$f" >&2; exit 1; }
done

install -Dm755 "$here/maderp.py"  "$bin"
install -Dm644 "$here/maderp.svg" "$icon"

install -d "$(dirname "$desk")"
cat > "$desk" <<DESKTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=maderp
GenericName=Markdown Editor and Previewer
Comment=Markdown editor and previewer
Exec=$prefix/bin/maderp %F
Icon=maderp
Terminal=false
Categories=Utility;TextEditor;
MimeType=text/markdown;text/x-markdown;
Keywords=markdown;md;editor;preview;maderp;
StartupWMClass=maderp
DESKTOP
chmod 644 "$desk"

# Older names and per-user copies would show up as duplicate menu entries.
remove_old_system_install
remove_user_install
refresh_system_caches

echo "Installed: $prefix/bin/maderp"
echo "Run 'maderp [file.md]' or find 'maderp' in the Cinnamon menu (Accessories)."
