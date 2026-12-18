# Changelog

Versions follow semantic versioning. Each release is a zip named maderp-X.Y.Z.zip.

## 0.6.1

- README rewritten in the author's own words. It still covers the remembered
  layout from 0.6.0.

## 0.6.0

- The layout you used last (editor, preview, or either split) is remembered.
  New windows and newly opened files start in it.
- Settings are now saved one key at a time, so changing a setting in one window
  can't overwrite a different setting changed in another.

## 0.5.2

- Release zips no longer wrap everything in a folder. They unpack straight
  into the current directory.

## 0.5.1

- Added a README with install steps, usage, shortcuts and known rough edges.

## 0.5.0

First versioned release. The app is renamed from mdview to maderp.

- Renamed: command `maderp`, `maderp.py`, icon, launcher and window class.
  The installer removes the old mdview files. Settings move to
  `~/.config/maderp/` and are read from the old `~/.config/gtk-md-editor/`
  until the first save.
- Help > About shows the name, description, version and repository link.
- Everything built before this release: Markdown editor and rendered preview
  with live updates, Open / Save / Save As, font chooser, system theme
  following with dark and light options, GtkSourceView Markdown highlighting,
  optional line numbers, stacked and side-by-side split views with a status
  bar switch, one window per file (re-opening a file raises its window), and a
  system-wide installer with an uninstall flag.
