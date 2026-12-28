/* SPDX-License-Identifier: MIT
 * Dash - the sport look: three pages for the driver display, in violet and green, with seven-segment digits, hexagons
 * and heavy serif letters. dash.c calls it; it asks nothing of anybody and keeps only what the pages need to move.
 *
 * What the car says comes in one record, and every value in it has a bit that says whether it is known. A page shows
 * nothing in the place of a value that is not known; it never makes one up. The made-up drive (demo.c) is the one
 * exception, and then every picture says DEMO. */
#pragma once
#include "canvas.h"

enum { CAR_G = 1, CAR_SPEED = 2, CAR_RPM = 4, CAR_GEAR = 8, CAR_RANGE = 16, CAR_LEFT = 32, CAR_USE = 64, CAR_DOORS = 128, CAR_TYRES = 256, CAR_TRIP = 512, CAR_HEADING = 1024 };
typedef struct {
  u32 has;                     /* CAR_ bits: which of these are known */
  int demo;                    /* 1: all of it is made up */
  float side, ahead;           /* CAR_G: in g; side above 0 when the car turns right, ahead above 0 when it gets faster */
  float speed;                 /* metres a second */
  float rpm;
  int gear;                    /* 0: none */
  float range_km;
  float left_s;                /* seconds that the battery lasts at this pace */
  float use;                   /* litres for 100 km, now */
  u32 doors, tyres;            /* bits of those that are open, or warn: front left, front right, rear left, rear right, boot, bonnet */
  float trip_km, average, top; /* CAR_TRIP; average and top speed in km/h, below 0: not known yet */
  u32 moving_s;                /* CAR_TRIP: how long the car has moved */
  float heading;
} dash_car;

enum { SPORT_GRIP, SPORT_RANGE, SPORT_TRIP, SPORT_PAGES };

void sport_init(void);
void sport_miles(int miles);                               /* 1: miles and mph */
void sport_beat(const dash_car *now, u32 ticks);           /* before each picture: what lasts longer than one picture */
void sport_speed(u32 ticks, float speed);                  /* each speed that was measured, and when: for the sprint */
u32 sport_sprint_ms(void);                                 /* the last sprint from standing still to 100 km/h (60 mph), 0: none. About right: the car tells its speed twice a second */
u32 sport_sign(int page, u32 ticks);                       /* the same number as long as the page would look the same */
void sport_begin(u32 ticks);                               /* the opening plays from here */
void sport_paint(canvas *c, int page, u32 ticks);

/* demo.c: a made-up lap of 44 seconds - a launch, a corner each way, hard braking, a door - the same at the same time */
enum { DEMO_LAP_MS = 44000 };
void demo_car(u32 ms, dash_car *to);
