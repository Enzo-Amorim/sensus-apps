/* SPDX-License-Identifier: MIT
 * Dash - what the control panel on the centre screen can ask for, and what keeps the driver display in hand: nothing
 * is drawn before Start, and from then on until Stop or until the unit closes the app, on the home screen too. A mark
 * on the unit says that a run is under way. A start that finds the mark of a run that had only just begun knows that
 * the run did not end as it should, and stays locked. One that had gone well for a minute was cut off, most likely
 * because the car was turned off: that is told, and nothing is locked.
 * Plain C without a library; the GUI thread only. */
#pragma once
#include "out.h"

#define RUN_VERSION "0.2.1-beta"
enum { RUN_STALL_MS = 3000, RUN_GIVE_UP_MS = 5000, RUN_WELL_S = 60 };

enum { RUN_CMD_START = 1,      /* draw until RUN_CMD_STOP */
       RUN_CMD_STOP,
       RUN_CMD_PAGE,           /* value: a RUN_PAGE_ */
       RUN_CMD_UNLOCK };       /* clears the lock that a run which did not end has left */
enum { RUN_PAGE_SPORT, RUN_PAGE_RANGE, RUN_PAGE_TRIP, RUN_PAGE_COMPASS,
       RUN_PAGE_FRAME,         /* the calibration frame: not on the control panel, for the tests and for measuring another car's display */
       RUN_PAGES };
enum { RUN_MARK_NONE, RUN_MARK_BEGUN, RUN_MARK_WELL };
enum { RUN_IDLE, RUN_RUNNING, RUN_ENDING, RUN_DONE, RUN_STOPPED, RUN_FAILED, RUN_STUCK, RUN_PHASES };

typedef struct {
  void (*log)(const char *line);
  int (*mark_there)(void);               /* RUN_MARK_: which mark of a run is on the unit */
  int (*mark_set)(int mark);             /* 1: written, and on the disk */
  int (*mark_clear)(void);               /* 1: gone */
  int (*out_start)(u32 limit_ms);        /* 1: a run was begun (out_run in its thread); 0 ms: without an end */
  void (*out_stop)(void);                /* asks the run to end */
  void (*out_status)(out_ctl *to);       /* a copy of where the run is */
  void (*page)(int run_page);            /* tells the painter which page to show */
} run_env;

void run_init(const run_env *env);
void run_command(int what, int value, u32 ticks);
void run_beat(u32 ticks);                /* twice a second at least, whether the app is shown or not */
void run_end(void);                      /* the unit closes the app */
int run_wants_data(void);                /* 1 while something is drawn that needs the car's position and its numbers */
const char *run_state_json(void);        /* for main.qml */
