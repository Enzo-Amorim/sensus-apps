# SPDX-License-Identifier: MIT
# Nearby on Wikipedia
#   make pc        the app's logic as a library for the PC (the tests and the preview use it)
#   make test      every test that runs on a PC: the logic, the damaged answers, the walk through the screens
#                  PY_QT5=/path/to/python (3.10 or older, with PySide2) walks through them on Qt 5.15 as well
#   make unit      the program for the head unit (see Makefile.unit)
#   make sim       that program in the ARM simulator (needs the sensus-slint checkout, see tests/sim.py)
#   make package   the package for the unit, checked (tools/package.py)
#   make all       all of the above: what this project can check on a PC
CORE := core/util.c core/geo.c core/http.c core/probe.c core/nearby.c
WARN := -std=c11 -Wall -Wextra -Wconversion -Wno-sign-conversion -Werror

pc: build/pc/libnearby.so
build/pc/libnearby.so: $(CORE) core/nb.h pc/shim.c
	@mkdir -p build/pc
	$(CC) $(WARN) -O1 -g -fPIC -shared -fsanitize=undefined -fno-sanitize-recover=undefined -o $@ $(CORE) pc/shim.c

build/pc/fuzz: $(CORE) core/nb.h pc/fuzz.c
	@mkdir -p build/pc
	$(CC) $(WARN) -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -o $@ $(CORE) pc/fuzz.c
fuzz: build/pc/fuzz
	build/pc/fuzz tests/sample/nearby-pt.json 200000

test: pc fuzz
	python3 tools/lint51.py --self-test
	python3 tools/lint51.py
	python3 tests/test_core.py
	python3 tests/test_maths.py
	$(if $(PY_QT5),$(PY_QT5) tests/test_maths.py,@echo "the screens' arithmetic was not tried on Qt 5: PY_QT5=/path/to/python with PySide2 does it")
	python3 tests/shots.py
	$(if $(PY_QT5),$(PY_QT5) tests/shots.py,@echo "the screens were not walked through on Qt 5: PY_QT5=/path/to/python with PySide2 does it")

# CONTACT='you@example.org' goes into the User-Agent, so that Wikipedia can reach the app's author (its policy asks for it)
unit:
	$(MAKE) -f Makefile.unit $(if $(CONTACT),CONTACT='$(CONTACT)')
sim: unit
	python3 tests/sim.py

# the package: a folder as the unit has it, the zip that Homebrew installs, and a repository folder to put online
package: unit
	python3 tools/package.py folder build/unit/nearby.exe build/package/nearby
	python3 tools/package.py check build/package/nearby
	python3 tools/package.py zip build/package/nearby build/package/nearby-$(shell sed -n 's/^VersionName *= *\([^ ;]*\).*/\1/p' app.conf).zip
	python3 tools/package.py repo build/package/nearby build/package/repo
	python3 tests/test_package.py

# what this project can check on a PC
all: test sim package

clean:
	rm -rf build
.PHONY: pc fuzz test unit sim package all clean
