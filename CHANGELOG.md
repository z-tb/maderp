# Changelog

Versions follow semantic versioning. Each release is a zip named maderp-X.Y.Z.zip.

## 0.14.1

- Fixed: typing a character and then undoing it left the file marked as needing a
  save. The editor now remembers the text as it was last opened or saved, and the
  unsaved flag (title star and the red save icon) is cleared whenever the text
  matches it again.

## 0.14.0

- New save indicator in the status bar: a disk icon on a green background when
  the file is saved, red when it has unsaved changes. Clicking it while red
  saves the file, or opens Save As if it has no name yet. Clicking it while
  green does nothing.

## 0.13.0

- Double-click a word in the editor or in the preview and every whole-word match
  of it is highlighted in both panes, in the same swapped colors Find uses.
  Clicking elsewhere so nothing is selected, or editing the text, clears it.
  The match is case-insensitive.
- If the Find dialog is open, double-clicking a word puts it in the Find box
  instead, so there is only ever one set of highlights.

## 0.12.4

- Fixed: pressing F3 (or Shift+F3) after closing the Find dialog selected the
  next match in the editor but left the preview without highlights. The dialog
  now comes back (without taking focus) and every visible pane is highlighted.

## 0.12.3

- Added a test suite (`tests/`, run with `python3 -m pytest`). It covers the find
  helpers, the settings file, theme switching, the version number against the
  CHANGELOG, the install script syntax and a real `make deb` build. Smoke tests
  that open a window skip themselves when there is no display.
- Added a GitHub Actions workflow (`.github/workflows/ci.yml`) that runs the
  tests on every push and pull request.

## 0.12.2

- Makefile: removed the separate `tag` target. `make release` now does it all:
  it checks for `gh`, refuses on uncommitted changes or if HEAD isn't pushed
  to BRANCH yet, builds the .deb, creates and pushes the tag if it doesn't
  exist, then publishes the GitHub release. If something fails after the tag
  is pushed, running `make release` again picks up where it left off.

## 0.12.1

- Find now works in the preview. In the preview-only view, Next and Previous step
  through the matches there. In a split view both panes are highlighted and
  stepping follows the editor.
- Preview matches use the same swapped colors as the editor, and the current
  match gets an outline.
- Replace is greyed out while only the preview is showing, since it edits the
  Markdown source. It works in the editor and in either split view.
- Search no longer switches you to the editor when you open the dialog.

## 0.12.0

- New Edit menu with Find (Ctrl+F), Replace (Ctrl+H), Find Next (F3) and
  Find Previous (Shift+F3).
- Find and replace share one dialog. A checkbox turns on the replace row, with
  Replace and Replace All. Replace All is a single undo step.
- All matches are highlighted with the editor's text and background colors
  swapped, so it follows the theme. The match count shows in the dialog.
- Wrap around and Match case are checkboxes in the dialog. Search is plain text.
- If you search while in Preview, it switches to the editor first.

## 0.11.2

- README replaced with the hand-edited version. Only the .deb file name in the
  install example was updated to match the new Makefile.

## 0.11.1

- Makefile: `make deb` now builds into `dist/` as `maderp_VERSION_all.deb`.
- Makefile: new `make release` tags the version, builds the .deb and attaches
  it to a GitHub release with `gh`.
- Makefile: `make clean` removes both `build/` and `dist/`.

## 0.11.0

- The window size, position and maximized state are remembered and restored.
  A saved position on a monitor that is no longer connected is ignored, and
  extra windows open slightly offset so they don't hide each other.
- Fixed: View > Theme > Light and Dark did nothing on themes that keep their dark
  version as a separate theme (Mint-Y and many others). They now switch to the
  matching theme, for example Mint-Y-Dark-Aqua to Mint-Y-Aqua, and fall back to
  GTK's dark hint only when there is no matching theme installed.

## 0.10.0

- Synced scrolling in split views is now a toggle: View > Sync Scrolling in
  Split View. It is on by default and the choice is remembered.

## 0.9.0

- In a split view, scrolling the editor scrolls the preview and the other way
  around. The panes follow each other by how far down the document they are,
  so they line up roughly rather than line for line.

## 0.8.0

- `maderp --version` (or `-V`) prints the version and exits. It works without a
  display, for example over SSH.

## 0.7.1

- README covers installing from the .deb and the Makefile targets.

## 0.7.0

- `make deb` builds `maderp-VERSION.deb`, a Debian package that installs under
  /usr. `make clean` removes build output.
- The desktop launcher now comes from one template (`maderp.desktop.in`) shared
  by install.sh and the .deb.
- Added a .gitignore for build output.

## 0.6.2

- Added a Makefile. `make` lists the targets. `make push` pushes to the repo,
  and `make tag` tags the version in maderp.py as vX.Y.Z and pushes the tag.
  The repo is a variable at the top of the file.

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
