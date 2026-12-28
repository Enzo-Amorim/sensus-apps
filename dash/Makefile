# SPDX-License-Identifier: MIT
# Dash - a dashboard on the driver display
#   make pc        the logic, the painter and the run as a library for the PC (with the sanitizer for undefined behaviour)
#   make test      the tests of the logic, the painter's pictures, the screens (Qt 6; PY_QT5=... adds Qt 5.15), the mutations
#   make unit      the program for the head unit (Makefile.unit); SLINT=/path/to/sensus-slint adds the Cortex-A9 check
#   make sim       the real ARM program in sensus-slint's simulator with its played driver display (needs SLINT)
#   make package   the package folder, its zip, the repository and the file for a stick, in build/package and dist/
#   make all       test, sim, package
#   make shots     docs/screens.png: the control panel and the pictures for the driver display
#   make font      core/font_data.c again from Inter's files
CORE := core/canvas.c core/dash.c core/demo.c core/font_data.c core/font_sport.c core/out.c core/run.c core/sport.c
HEAD := core/canvas.h core/dash.h core/out.h core/run.h core/sport.h
WARN := -std=c11 -Wall -Wextra -Wconversion -Wno-sign-conversion -Werror
PY   ?= python3

pc: build/pc/libdash.so
build/pc/libdash.so: $(CORE) $(HEAD) pc/shim.c
	@mkdir -p build/pc
	$(CC) $(WARN) $(PC_EXTRA) -O2 -g -fPIC -shared -fsanitize=undefined -fno-sanitize-recover=undefined -o $@ $(CORE) pc/shim.c
test: pc
	$(PY) tests/test_core.py
	$(PY) tools/lint51.py --self-test
	$(PY) tools/lint51.py qml
	QT_QPA_PLATFORM=offscreen $(PY) tests/shots.py
	$(if $(PY_QT5),QT_QPA_PLATFORM=offscreen $(PY_QT5) tests/shots.py)
	$(PY) tests/mutate-core.py
unit:
	$(MAKE) -f Makefile.unit
sim: unit
	$(PY) tests/sim.py
VERSION := $(shell sed -n 's/^\#define RUN_VERSION "\(.*\)"/\1/p' core/run.h)
package: unit
	$(PY) tools/package.py folder build/unit/dash.exe build/package/dash
	$(PY) tools/package.py check build/package/dash
	$(PY) tools/package.py zip build/package/dash build/package/dash-$(VERSION).zip
	$(PY) tools/package.py repo build/package/dash build/package/repo
	$(PY) tools/package.py usb build/package/dash build/package/Dash_v$(VERSION).vbf
	$(PY) tests/test_package.py
	$(PY) tools/package.py dist build/package dist
all: test sim package
shots: pc
	QT_QPA_PLATFORM=offscreen $(PY) tests/shots.py
	$(PY) tools/sheet.py
font:
	$(PY) tools/make-font.py
clean:
	rm -rf build
.PHONY: pc test unit sim package all shots font clean
