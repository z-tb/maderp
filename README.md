# maderp

maderp is a small Markdown editor and previewer for Linux. It's written in Python with GTK3, and it's meant to feel like the text editors that already come with your desktop, so there's nothing to learn before you can use it.

Repo: https://github.com/z-tb/maderp

## What it does

Views a Markdown file in a normal text editor view with syntax colored headings, links and code. Switch to the preview and you see it rendered. The preview updates as you type, so you never have to hit a refresh button.

Day to day, that means:

- Open, save and save as, like any editor. 
- Edit, preview, or split the window in two (edit and preview). Horizontal or vertical modes.
- Select the font for the editor view.
- Optional line numbers, if toggled.
- In a split view, scrolling one pane scrolls the other, so the editor and preview stay in roughly the same place. You can turn that off in the View menu.
- Follows your GTK theme, so a dark desktop gets a dark editor and a dark preview. If you want to force dark or flashbang, there's a View menu option.
- Remembers the window size and position, so it opens where you left it.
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

If you have a `maderp-X.Y.Z.deb` (the building section below shows how to make one), this is the easier route, because apt pulls in the packages above for you:

```
sudo apt install ./maderp-0.7.0.deb
```

The `./` matters. Without it apt goes looking for a package by that name in the repositories and won't find it. The package installs under `/usr` instead of `/usr/local`, so don't use it alongside the `install.sh` version. If you already ran `install.sh`, run `sudo ./install.sh -u` first. To remove the package later:

```
sudo apt remove maderp
```

## Using it

Run `maderp` or `maderp some-file.md`, or just click a Markdown file if you've set maderp as the default for `.md` files.

The row of icons in the lower right corner of the window controls the layout. The memo icon switches between editing and previewing, and it's lit while you're editing. The three icons next to it pick the layout: single pane, editor above preview, or editor beside preview. The active one is lit and the others are dimmed. Clicking the memo while in a split view takes you back to the plain editor.

Keyboard shortcuts:

| Keys | What it does |
|---|---|
| Ctrl+N | New document |
| Ctrl+O | Open a file |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save as |
| Ctrl+Q | Quit |
| Ctrl+1 | Markdown editor |
| Ctrl+2 | Preview |
| Ctrl+3 | Split, editor above preview |
| Ctrl+4 | Split, editor beside preview |

The View menu has the font chooser, the line numbers toggle, the scroll sync toggle and the theme setting. Help > About shows the version.

maderp remembers the layout you used last, along with your font, theme, line numbers, scroll sync and window size and position. They're saved in `~/.config/maderp/config.json`. A new window, or a file you open later, starts in the last layout you picked. Windows that are already open keep the layout they have.

## Rough edges

A few things you might trip over:

- Code inside fenced blocks shows up as a code block in the preview, but it isn't colored by language. Inside the editor, the fence markers are highlighted, but the code between them is not.
- The Dark and Light theme options swap your GTK theme for its matching light or dark version (Mint-Y-Dark-Aqua and Mint-Y-Aqua, Adwaita and Adwaita-dark, that sort of thing). If no matching version is installed, maderp can only ask GTK for its dark variant, and plenty of themes ignore that, so the option may do nothing. It also can't change anything if you start maderp with `GTK_THEME` set, because that overrides every other theme setting. Pick System to go back to whatever your desktop uses.
- Some window managers refuse to raise a window that was asked to come forward by another program. If re-opening an open file doesn't pop its window up, you might see the taskbar button flash instead.
- It's GTK3 only. There's no GTK4 version.

## Building and releasing

There's a Makefile. Run `make` on its own and it lists what it can do:

```
make deb      # build maderp-VERSION.deb in this folder
make push     # push your commits
make tag      # tag the version in maderp.py as vX.Y.Z and push the tag
make clean    # remove build output
```

`make deb` needs `dpkg-deb`, which is already there on any Debian based system. The package lists a maintainer, and the default is a placeholder, so set your own:

```
make deb MAINTAINER="Your Name <you@example.com>"
```

`make push` and `make tag` send things to the `REPO` and `BRANCH` variables at the top of the Makefile. You can override either one for a single run, like `make push BRANCH=dev`.

The version number lives in one place, `__version__` near the top of `maderp.py`, and the .deb and the tag both read it from there. `make tag` stops if you have uncommitted changes or if that version is already tagged, so bump the version first.

## Version history

See [CHANGELOG.md](CHANGELOG.md). Releases are numbered with semantic versioning.
