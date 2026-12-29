# SPDX-License-Identifier: MIT
# Sound
#   make pc        the app's logic as a library for the PC (the tests and the preview use it)
#   make test      every test that runs on a PC: the logic, answers made by chance, the host's files, the walk through the screens
#                  PY_QT5=/path/to/python (3.10 or older, with PySide2) walks through them on Qt 5.15 as well
#   make mutate    breaks the logic one way at a time, and sees that the tests notice each
#   make unit      the program for the head unit (see Makefile.unit)
#   make sim       that program in the ARM simulator (needs the sensus-slint checkout, see tests/sim.py), after a look at
#                  what the program can call at all (tests/test_host.py exe)
#   make package   the package for the unit, checked (tools/package.py), in dist/
#   make all       all of the above: what this project can check on a PC
CORE := core/sound.c
WARN := -std=c11 -Wall -Wextra -Wconversion -Wno-sign-conversion -Werror
ROUNDS ?= 1000

pc: build/pc/libsound.so
build/pc/libsound.so: $(CORE) core/sound.h
	@mkdir -p build/pc
	$(CC) $(WARN) -O1 -g -fPIC -shared -fsanitize=undefined -fno-sanitize-recover=undefined -o $@ $(CORE)

build/pc/fuzz: $(CORE) core/sound.h pc/fuzz.c
	@mkdir -p build/pc
	$(CC) $(WARN) -O2 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -o $@ $(CORE) pc/fuzz.c
fuzz: build/pc/fuzz
	build/pc/fuzz $(ROUNDS)

test: pc fuzz
	python3 tools/lint51.py --self-test
	python3 tools/lint51.py
	python3 tests/test_core.py
	python3 tests/test_boost.py
	python3 tests/test_host.py pc
	python3 tests/shots.py
	$(if $(PY_QT5),$(PY_QT5) tests/shots.py,@echo "the screens were not walked through on Qt 5: PY_QT5=/path/to/python with PySide2 does it")

mutate:
	sh tests/mutate-core.sh

unit:
	$(MAKE) -f Makefile.unit
sim: unit
	python3 tests/test_host.py exe
	python3 tests/sim.py

# the package: a folder as the unit has it, the zip for a Homebrew repository, a repository folder to put online, and
# the one file for a USB stick that Homebrew's "Install from USB" reads (see tools/package.py for what makes it)
VERSION := $(shell sed -n 's/^VersionName *= *\([^ ;]*\).*/\1/p' app.conf)
package: unit
	python3 tools/package.py folder build/unit/sound.exe build/package/sound
	python3 tools/package.py check build/package/sound
	python3 tools/package.py zip build/package/sound build/package/sound-$(VERSION).zip
	python3 tools/package.py repo build/package/sound build/package/repo
	python3 tools/package.py usb build/package/sound build/package/Sound_v$(VERSION).vbf
	python3 tests/test_package.py
	python3 tools/package.py dist build/package dist

# what this project can check on a PC
all: test mutate sim package

clean:
	rm -rf build
.PHONY: pc fuzz test mutate unit sim package all clean
