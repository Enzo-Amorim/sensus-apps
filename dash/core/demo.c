/* SPDX-License-Identifier: MIT
 * A made-up lap, so that the pages can be judged before a car says anything. No number here was measured in a car. */
#include "sport.h"

enum { STEP_MS = 20 };
static struct { u32 ms, lap; int ready; float v, rpm, ahead, side, trip; int gear; } d;
static const float RPM_OF[9] = { 0, 473, 290, 203, 151, 121, 100, 86, 75 };        /* engine speed for one metre a second, by gear */

static float to(float from, float want, float most) { return from < want ? (want - from > most ? from + most : want) : (from - want > most ? from - most : want); }
/* how hard a corner is taken, t seconds into it: it builds up, holds and lets go */
static float bend(float t, float lasts) { float k = t < 1.1f ? t / 1.1f : lasts - t < 1.3f ? (lasts - t) / 1.3f : 1; return k <= 0 ? 0 : k * k * (3 - 2 * k); }

static void step(void)
{
  const float dt = (float)STEP_MS / 1000, t = (float)d.ms / 1000;
  float ahead = 0, side = 0, full = d.v < 17.7f ? 7.0f : 124 / d.v, rpm;
  if (t < 4) ahead = 0;
  else if (t < 11.3f) ahead = full;
  else if (t < 12.6f) ahead = -0.6f;
  else if (t < 15) ahead = -7.9f;
  else if (t < 20) { ahead = 0.5f; side = 0.82f * bend(t - 15, 5); }
  else if (t < 23.6f) ahead = full * 0.95f;
  else if (t < 25.6f) ahead = -6.4f;
  else if (t < 30.4f) { ahead = 0.3f; side = -0.93f * bend(t - 25.6f, 4.8f); }
  else if (t < 32.5f) ahead = 0.8f;
  else ahead = -5.2f;
  if (d.v <= 0 && ahead < 0) ahead = 0;
  d.ahead = to(d.ahead, ahead, (ahead == 0 && d.v <= 0 ? 60 : 34) * dt);
  d.side = side;
  d.v += d.ahead * dt;
  if (d.v < 0.02f && ahead <= 0) d.v = 0;
  d.trip += d.v * dt;
  if (d.gear < 1) d.gear = 1;
  rpm = d.v * RPM_OF[d.gear];
  if (rpm > (ahead > 3 ? 6350 : 3100) && d.gear < 8) d.gear++;
  else if (d.gear > 1 && d.v * RPM_OF[d.gear - 1] < (ahead < -3 ? 5200 : side > 0.1f || side < -0.1f ? 4300 : 2300)) d.gear--;
  rpm = d.v * RPM_OF[d.gear];
  if (rpm < 850) rpm = 850;
  if (t > 3 && t < 4) rpm = 2400;                    /* held on the brake before the launch */
  d.rpm = to(d.rpm, rpm, 16000 * dt);
}

void demo_car(u32 ms, dash_car *o)
{
  u32 lap = ms / DEMO_LAP_MS, at = ms % DEMO_LAP_MS;
  if (!d.ready || lap != d.lap || at < d.ms) { d.ready = 1; d.lap = lap; d.ms = 0; d.v = d.ahead = d.side = d.trip = 0; d.rpm = 850; d.gear = 1; }
  while (d.ms + STEP_MS <= at) { d.ms += STEP_MS; step(); }
  o->has = CAR_G | CAR_SPEED | CAR_RPM | CAR_GEAR | CAR_RANGE | CAR_LEFT | CAR_USE | CAR_DOORS | CAR_TYRES | CAR_TRIP | CAR_HEADING;
  o->demo = 1;
  o->side = d.side;
  o->ahead = d.ahead / 9.81f;
  o->speed = d.v;
  o->rpm = d.rpm;
  o->gear = d.gear;
  o->range_km = 412 - d.trip / 1000;
  o->left_s = 2234 - (float)at / 1000;
  o->use = d.v < 1 ? 0 : d.ahead > 0.1f ? (d.ahead * 1.9f + 3.2f > 18 ? 18 : d.ahead * 1.9f + 3.2f) : 0;
  o->doors = at >= 38500 && at < 43000 ? 4 : 0;
  o->tyres = 0;
  o->trip_km = 12.4f + d.trip / 1000;
  o->average = 47;
  o->top = 128;
  o->moving_s = 2580 + at / 1000;
  o->heading = 300 + (at < 15000 ? 0 : at < 20000 ? (float)(at - 15000) * 0.016f : at < 25600 ? 80 : at < 30400 ? 80 - (float)(at - 25600) * 0.02f : -16);
}
