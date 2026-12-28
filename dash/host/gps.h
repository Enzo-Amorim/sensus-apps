/* SPDX-License-Identifier: MIT */
#pragma once
int net_clock(unsigned short *t);       /* the unit's UTC: year, month, weekday, day, hour, minute, second, ms */
int gps_start(void);                    /* 1 if the unit took the request */
void gps_stop(void);
unsigned gps_read(int *longitude, int *latitude);    /* how many came so far; thousandths of an arcsecond */
