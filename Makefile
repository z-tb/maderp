# maderp project Makefile. Run "make" on its own to see what's available.

# Where to push. Override on the command line: make push REPO=git@github.com:z-tb/maderp.git
REPO   ?= https://github.com/z-tb/maderp.git
BRANCH ?= main

# Shown in the .deb. Change this to your own name and address.
MAINTAINER ?= z-tb <z-tb@users.noreply.github.com>

# The version lives in maderp.py (__version__); the .deb and the release tag read it from there.
VERSION := $(shell sed -n 's/^__version__ = "\(.*\)"/\1/p' maderp.py)

DEB_ROOT := build/maderp-$(VERSION)
DEB_FILE := dist/maderp_$(VERSION)_all.deb

.DEFAULT_GOAL := help
.PHONY: help push deb release clean

help: ## Show this list of targets
	@echo "maderp $(VERSION)"
	@echo
	@echo "Targets:"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  make %-9s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo "Variables (override like: make push BRANCH=dev):"
	@echo "  REPO       = $(REPO)"
	@echo "  BRANCH     = $(BRANCH)"
	@echo "  MAINTAINER = $(MAINTAINER)"

push: ## Push the current commits to REPO on BRANCH
	git push $(REPO) $(BRANCH)

deb: ## Build dist/maderp_VERSION_all.deb (installs under /usr; needs dpkg-deb)
	@command -v dpkg-deb >/dev/null || { echo "dpkg-deb not found (it ships in the dpkg package)"; exit 1; }
	@test -n "$(VERSION)" || { echo "Could not read __version__ from maderp.py"; exit 1; }
	rm -rf $(DEB_ROOT) $(DEB_FILE)
	install -d dist
	install -Dm755 maderp.py $(DEB_ROOT)/usr/bin/maderp
	install -Dm644 maderp.svg $(DEB_ROOT)/usr/share/icons/hicolor/scalable/apps/maderp.svg
	install -d $(DEB_ROOT)/usr/share/applications
	sed 's|@PREFIX@|/usr|g' maderp.desktop.in > $(DEB_ROOT)/usr/share/applications/maderp.desktop
	chmod 644 $(DEB_ROOT)/usr/share/applications/maderp.desktop
	install -Dm644 README.md $(DEB_ROOT)/usr/share/doc/maderp/README.md
	install -d $(DEB_ROOT)/usr/share/doc/maderp
	gzip -9n -c CHANGELOG.md > $(DEB_ROOT)/usr/share/doc/maderp/changelog.gz
	chmod 644 $(DEB_ROOT)/usr/share/doc/maderp/changelog.gz
	install -d $(DEB_ROOT)/DEBIAN
	printf '%s\n' \
	"Package: maderp" \
	"Version: $(VERSION)" \
	"Section: editors" \
	"Priority: optional" \
	"Architecture: all" \
	"Depends: python3, python3-gi, gir1.2-gtk-3.0" \
	"Recommends: gir1.2-webkit2-4.1, python3-markdown-it, gir1.2-gtksource-4" \
	"Installed-Size: $$(du -sk $(DEB_ROOT)/usr | cut -f1)" \
	"Maintainer: $(MAINTAINER)" \
	"Homepage: https://github.com/z-tb/maderp" \
	"Description: Markdown editor and previewer" \
	" A small GTK3 text editor for Markdown files. Edit with syntax colors," \
	" preview the rendered result, or split the window to see both at once." \
	" Follows the system theme and remembers your layout and font." \
	> $(DEB_ROOT)/DEBIAN/control
	dpkg-deb --root-owner-group --build $(DEB_ROOT) $(DEB_FILE)

release: ## Tag vVERSION if needed, build the .deb and attach it to a GitHub Release (needs gh)
	@command -v gh >/dev/null || { echo "gh not found (https://cli.github.com)"; exit 1; }
	@test -n "$(VERSION)" || { echo "Could not read __version__ from maderp.py"; exit 1; }
	@if [ -n "$$(git status --porcelain --untracked-files=no)" ]; then \
		echo "Uncommitted changes. Commit them first."; exit 1; fi
	@if [ "$$(git ls-remote $(REPO) refs/heads/$(BRANCH) | cut -f1)" != "$$(git rev-parse HEAD)" ]; then \
		echo "HEAD is not on $(BRANCH) at $(REPO). Run make push first."; exit 1; fi
	@$(MAKE) --no-print-directory deb
	@git rev-parse -q --verify "refs/tags/v$(VERSION)" >/dev/null || git tag -a v$(VERSION) -m "maderp $(VERSION)"
	git push $(REPO) v$(VERSION)
	gh release create v$(VERSION) $(DEB_FILE) --title "maderp $(VERSION)" --generate-notes

clean: ## Remove the build and dist directories
	rm -rf build dist
