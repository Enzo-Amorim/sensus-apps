/* SPDX-License-Identifier: MIT
 * Dash - what the control panel on the centre screen can ask for, and what keeps a test of the driver display short
 * and in hand: nothing is drawn before Start, a test ends by itself, a mark on the unit says that a run is under
 * way, and a start that finds the mark knows that the last run did not end as it should and stays locked.
 * Plain C without a library; the GUI thread only. */
#pragma once
#include "out.h"

#define RUN_VERSION "0.2.0-beta"
enum { RUN_SHORT_MS = 20000, RUN_LONG_MS = 120000, RUN_OVER_MS = 5000, RUN_STALL_MS = 3000, RUN_GIVE_UP_MS = 5000 };

enum { RUN_CMD_START = 1,      /* value 0: the short test; 1: the long run, only after a test that ended cleanly in this start */
       RUN_CMD_STOP,
       RUN_CMD_PAGE,           /* value: a RUN_PAGE_ */
       RUN_CMD_UNLOCK };       /* clears the lock that a run which did not end has left */
enum { RUN_PAGE_FRAME, RUN_PAGE_COMPASS, RUN_PAGE_TRIP, RUN_PAGE_SPORT, RUN_PAGES };
enum { RUN_IDLE, RUN_RUNNING, RUN_ENDING, RUN_DONE, RUN_STOPPED, RUN_FAILED, RUN_STUCK, RUN_PHASES };

typedef struct {
  void (*log)(const char *line);
  int (*mark_there)(void);               /* 1: the mark of a run under way is on the unit */
  int (*mark_set)(void);                 /* 1: written, and on the disk */
  int (*mark_clear)(void);               /* 1: gone */
  int (*out_start)(u32 limit_ms);        /* 1: a run was begun (out_run in its thread) */
  void (*out_stop)(void);                /* asks the run to end */
  void (*out_status)(out_ctl *to);       /* a copy of where the run is */
  void (*page)(int run_page);            /* tells the painter which page to show */
} run_env;

void run_init(const run_env *env);
void run_command(int what, int value, u32 ticks);
void run_beat(u32 ticks, int shown);     /* twice a second at least; shown 0: the tile is closed or hidden */
void run_end(void);                      /* the unit closes the app */
int run_wants_position(void);            /* 1 while a page that needs the car's position is chosen */
const char *run_state_json(void);        /* for main.qml */
