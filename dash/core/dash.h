/* SPDX-License-Identifier: MIT
 * Dash - a dashboard for the driver display of a Volvo with Sensus, from what the head unit knows by itself.
 *
 * This is all of the app's logic and all of its drawing, in plain C without a library and without a call to any
 * system. A host around it (the unit's program, or pc/ for the tests and the preview) gives it the time and the car's
 * position, and takes the finished picture: 640 x 480 points, the size of the layer that the unit's navigation draws
 * its map on for the 12.3-inch driver display. One thread only. */
#pragma once
#include "canvas.h"
#include "sport.h"

#define DASH_VERSION "0.2.1-beta"
enum { DASH_W = 640, DASH_H = 480 };

typedef struct {
  void (*log)(const char *line);
  int (*load)(char *text, u32 cap);              /* the saved settings; bytes read or -1 */
  int (*save)(const char *text, u32 n);
} dash_env;

enum { DASH_CMD_PAGE = 1,     /* value: a DASH_PAGE_ */
       DASH_CMD_MILES,        /* 0 km, 1 miles */
       DASH_CMD_RESET_TRIP,
       DASH_CMD_SWAP,         /* 1: the unit gives latitude and longitude the other way round */
       DASH_CMD_DEMO };       /* 1: the sport pages show a made-up drive, and say so; 0: what dash_news gave */
enum { DASH_PAGE_COMPASS, DASH_PAGE_FRAME, DASH_PAGE_SPORT, DASH_PAGE_RANGE, DASH_PAGE_TRIP,
       DASH_PAGE_SHOW,        /* the three sport pages in turn on the made-up drive: for the preview on a PC, never on the unit */
       DASH_PAGES };
enum { DASH_GPS_OFF, DASH_GPS_ASKED, DASH_GPS_FIX, DASH_GPS_MISSING };

typedef struct {
  u32 now_s, now_ms;           /* the unit's clock, UTC, since 1970 */
  u32 ticks;                   /* milliseconds that only go forward */
  int gps;                     /* DASH_GPS_ */
  i32 lat, lon;                /* millionths of a degree */
  u32 fix_s, fix_ms;           /* when that position was taken */
} dash_moment;

void dash_init(const dash_env *env, int miles);
void dash_command(int what, int value);
void dash_beat(const dash_moment *now);                    /* whenever the host has news; twice a second is enough */
/* The car's own speed (metres a second) and direction (degrees), each time it tells them, about twice a second. As
 * long as they come, speed, heading and G are from here; else they are worked out from the positions. */
void dash_motion(u32 ticks, float speed, float course);
u32 dash_lap_ms(u32 ticks);                              /* how far into the made-up drive a picture of this moment is, for the preview on a PC */
void dash_shown(dash_car *to);                             /* what the pages show now, for the tests */
void dash_news(const dash_car *car);                       /* what else the car says (sport.h); it goes before what is worked out here */
/* Paints if anything is to be seen that was not there before (the compass turns smoothly between positions), and
 * gives the picture: DASH_W * DASH_H * 4 bytes, red green blue alpha. *serial changes when the picture did. */
const u8 *dash_frame(u32 ticks, u32 *serial);
const char *dash_state_json(void);
