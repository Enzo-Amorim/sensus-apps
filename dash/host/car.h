/* SPDX-License-Identifier: MIT */
#pragma once
/* What the unit tells any app of its own about the car: speed and direction, and a record with the range. Nothing is
 * asked of the car itself, and nothing is sent to it. */
typedef struct {
  int range, range_unit;                 /* distance to empty: 0 km, 1 miles, 2 not told yet */
  int fuel_unit, fuel_avg, fuel_now;     /* consumption, as it comes: its scale is not known yet */
  unsigned char door[5], roof, tyre[4];  /* one byte each, as it comes: the codes are not known yet */
} car_record;
int car_start(void);                     /* bit 0: speed and direction were asked for; bit 1: the record can be read */
void car_stop(void);
unsigned car_motion(unsigned *ticks, unsigned *speed, unsigned *direction);     /* how many came so far; when, km/h, tenths of a degree */
int car_read(car_record *to);            /* 1: it was read */
