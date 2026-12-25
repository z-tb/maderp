# maderp

maderp (blended acronym - markdown editor and previewer) is a small Markdown editor and previewer for Linux coded with Claude. It's written in Python with GTK3, and it's meant to be simple and small so it loads quickly. 

![maderp in action](images/maderp.png)

Repo: https://github.com/z-tb/maderp

## What it does

Views a Markdown file in a normal text editor view with syntax colored headings, links and code. Switch to the preview and you see it rendered. The preview updates as you type, so you never have to hit a refresh button.

Day to day, that means:

- Open, save and save as, like any editor. 
- Edit, preview, or split the window in two (edit and preview). Horizontal or vertical modes.
- Select the font for the editor view.
- Optional line numbers, if toggled.
- Double-click a word in either pane and every other place it appears is highlighted, in the editor and the preview. Click elsewhere to clear it.
- Find and replace, from the Edit menu. Every match is highlighted in the editor's colors swapped, so it stands out on any theme. Find works in the preview too, and in a split view both panes are highlighted. Replace only edits the Markdown, so it isn't available in the preview-only view. Wrap-around search is a toggle in the dialog.
- In a split view, scrolling one pane scrolls the other, so the editor and preview stay in roughly the same place. You can turn that off in the View menu.
- Follows your GTK theme, so a dark desktop gets a dark editor and a dark preview. If you want to force dark or flashbang, there's a View menu option.
- One window per file. If you click a file twice in a file manager (Nemo?), it focuses the window that's already open instead of opening a second one.

## Getting it running

On Debian, Ubuntu, you need these packages:

```
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
                 python3-markdown-it gir1.2-gtksource-4
```

You can skip some of them and it will still start. Without WebKit you get a simpler preview with no tables or images. Without GtkSourceView you get a plain editor with no syntax colors or line numbers. Without a Markdown library the preview falls back to a simpler view.

Then, from the folder where you unzipped it:

```
sudo ./install.sh
```

That puts the `maderp` command in `/usr/local/bin`, adds an entry to your desktop menu with an icon, and registers it for `.md` files so it shows up under "Open with" in your file manager. If the menu entry doesn't appear right away, log out and back in.

To remove it:

```
sudo ./install.sh -u
```

That takes out everything the installer added. It also cleans up leftovers from the older name (started out as 'mdview' which seemed lifeless and generic). Settings in your home directory (for maderp) are left alone.

If you'd rather not install anything, you can run it straight from the folder:

```
python3 maderp.py notes.md
```

### Installing the .deb instead

If you choose to install using `maderp_X.Y.Z_all.deb`, apt pulls in the packages above for you:

```
sudo apt install ./dist/maderp_0.14.1_all.deb
```

The `./` matters. Without it apt goes looking for a package by that name in the repositories and won't find it. The package installs under `/usr` instead of `/usr/local`, so don't use it alongside the `install.sh` version. If you already ran `install.sh`, run `sudo ./install.sh -u` first. To remove the package later:

```
sudo apt remove maderp
```

## Using it

Run `maderp` or `maderp some-file.md`, or just click a Markdown file if you've set maderp as the default for `.md` files in Nemo (or other file manager).

The disk icon at the left end of the status bar icons shows whether the file is saved: green when it is, red when it has changes. Click it while red to save.

The row of icons in the lower right corner of the window controls the layout. The memo icon switches between editing and previewing, and it's lit while you're editing. The three icons next to it pick the layout: single pane, editor above preview, or editor beside preview. The active one is lit and the others are dimmed. Clicking the memo while in a split view takes you back to the plain editor.

Keyboard shortcuts:

| Keys | What it does |
|---|---|
| Ctrl+N | New document |
| Ctrl+O | Open a file |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save as |
| Ctrl+Q | Quit |
| Ctrl+F | Find |
| Ctrl+H | Find and replace |
| F3 / Shift+F3 | Next / previous match |
| Ctrl+1 | Markdown editor |
| Ctrl+2 | Preview |
| Ctrl+3 | Split, editor above preview |
| Ctrl+4 | Split, editor beside preview |

The Edit menu has Find and Replace. They share one dialog: the Replace mode checkbox adds the replace row, and there are checkboxes for wrap around and match case. Enter jumps to the next match and Escape closes the dialog. In the preview-only view, next and previous step through the matches in the preview. In a split view they step through the editor, and the preview is highlighted alongside it. Searching is plain text, not regex.

The View menu has the font chooser, the line numbers toggle, the scroll sync toggle and the theme setting. Help > About shows the version.

maderp remembers the layout you used last, along with your font, theme, line numbers and scroll sync settings. They're saved in `~/.config/maderp/config.json`. A new window, or a file you open later, starts in the last layout you picked. Windows that are already open keep the layout they have.

## Rough edges

A few things you might trip over:

- Code inside fenced blocks shows up as a code block in the preview, but it isn't syntax highlighted. Inside the editor, the fence markers are highlighted, but the code between them is not.
- The Dark and Light theme options work by asking GTK for its dark variant. Some themes, (Cinnamon/Mint-Y for one), keep their dark version as a separate theme, so the option does nothing there. If that's you, pick a dark theme in your system settings, or start it with `GTK_THEME=Mint-Y-Dark-Aqua maderp` on Cinnamon Desktop.
- Some window managers refuse to raise a window that was asked to come forward by another program. If re-opening an open file doesn't pop its window up, you might see the taskbar button flash instead.
- It's GTK3 only. There's no GTK4 version.


## Tests

```
sudo apt install python3-pytest xvfb
python3 -m pytest
```

Most of the tests are plain logic and run anywhere. A few open a real window, so they need a display; on a headless box run `xvfb-run -a python3 -m pytest`. GitHub Actions runs the same thing on every push.

## Version history

See [CHANGELOG.md](CHANGELOG.md). Releases are numbered with semantic versioning.
