/* SPDX-License-Identifier: MIT
 * What the screens found out about their JavaScript engine, as lines for the log.
 *
 * Version 0.2.0 worked out distances with the engine's own Math functions, and in a car most of them were wrong. So
 * once after each start the screens put a fixed list of questions to the engine (qml/Probe.js) and send each answer
 * here as a command: 100 + the number of the question, with the answer times 1e9. This file knows what a correct
 * engine gives and writes one line for each. Commands 200 to 204 say how the old formulas do on the first places of
 * a list, as a percentage, an angle and a band of distance. No position and no name of a place comes through here,
 * and nothing of this changes what the app does or shows. */
#include "nb.h"

static const struct { const char *name; i32 good; } QUESTIONS[] = {
  { "Math.sin(0.001), asked first", 1000000 },
  { "Math.sin(0)", 0 },
  { "Math.sin(0.001), asked again", 1000000 },
  { "Math.sin(0.0005)", 500000 },
  { "Math.sin(1)", 841470985 },
  { "Math.sin(-1)", -841470985 },
  { "Math.cos(0)", 1000000000 },
  { "Math.cos(0.4)", 921060994 },
  { "Math.cos(-0.4)", 921060994 },
  { "Math.cos(0.001)", 999999500 },
  { "Math.sqrt(2)", 1414213562 },
  { "Math.sqrt(1e-7)", 316228 },
  { "Math.asin(0.0005)", 500000 },
  { "Math.asin(0.5)", 523598776 },
  { "Math.atan2(1, 1)", 785398163 },
  { "Math.atan2(0.001, 1)", 1000000 },
  { "Math.atan2(0, 1)", 0 },
  { "Math.atan2(-1, -1) / 2", -1178097245 },
  { "Math.PI / 2", 1570796327 },
  { "1 / 3", 333333333 },
  { "0.1 + 0.2", 300000000 },
  { "parseFloat(\"0.123456789\")", 123456789 },
  { "Number(\"-1.25\")", -1250000000 },
  { "JSON.parse(\"0.123456789\")", 123456789 },
  { "JSON.parse of an object with -1.25", -1250000000 },
  { "(0.5).toFixed(1) is \"0.5\"", 1000000000 },
  { "Math.round(2.5) / 10", 300000000 },
  { "Math.floor(-0.5)", -1000000000 },
  { "Math.abs(-1.5)", 1500000000 },
  { "Math.pow(2, 0.5)", 1414213562 },
  { "Math.log(2)", 693147181 },
  { "Math.exp(0.5)", 1648721271 },
  { "Math.tan(0.5)", 546302490 },
  { "Math.acos(0.5)", 1047197551 },
  { "Math.atan(1)", 785398163 },
  { "Math.max(0.25, Math.min(0.5, 0.75))", 500000000 },
  { "the 0.2.0 distance of a fixed pair, in 10 km", 780287536 },
  { "the 0.2.0 direction of that pair, in turns", 123763599 },
  { "the 0.2.0 distance of a fixed pair south and west, in 10 km", 780287536 },
};
enum { COUNT = sizeof QUESTIONS / sizeof QUESTIONS[0], NEAR = 50 };        /* NEAR: 5 in the eighth place */
enum { NOT_A_NUMBER = -2147483647 - 1, NO_NUMBER = -2147483647, THREW = -2147483646, TOO_LARGE = 2147483647 };

static u32 asked, wrong;                   /* since question 0 last came */

int nb_probe_count(void) { return COUNT; }

static void two(nb_text *t, u32 v) { nb_put_pad(t, v, 2); }

/* 1: `line` is a line for the log about this command */
int nb_probe_line(int what, int value, char *line, u32 cap)
{
  nb_text t = { line, 0, cap, 0 };
  if (what >= NB_CMD_MATHS && what < NB_CMD_MATHS + COUNT) {
    u32 i = (u32)(what - NB_CMD_MATHS);
    i32 good = QUESTIONS[i].good;
    int ok = 0;
    if (i == 0) { asked = 0; wrong = 0; }
    nb_put(&t, "[maths] "); two(&t, i); nb_put(&t, " "); nb_put(&t, QUESTIONS[i].name); nb_put(&t, " = ");
    if (value == NOT_A_NUMBER) nb_put(&t, "not a number");
    else if (value == NO_NUMBER) nb_put(&t, "no number at all");
    else if (value == THREW) nb_put(&t, "an error was thrown");
    else if (value == TOO_LARGE) nb_put(&t, "more than 2.147 either way");
    else {
      /* both are within 2.147e9 of nought, so their difference may not fit: compare without subtracting first */
      ok = value >= good ? (u32)value - (u32)good <= NEAR : (u32)good - (u32)value <= NEAR;
      nb_put_fixed(&t, value, 9);
    }
    nb_put(&t, " expected "); nb_put_fixed(&t, good, 9);
    nb_put(&t, ok ? " ok" : " WRONG");
    asked++;
    if (!ok) wrong++;
    return !t.failed;
  }
  if (what >= NB_CMD_PLACES && what < NB_CMD_PLACES + 5) {
    u32 v = value < 0 ? 0 : (u32)value, percent = v / 1000000, degrees = v / 1000 % 1000, band = v % 1000;
    nb_put(&t, "[maths] place "); nb_put_u32(&t, (u32)(what - NB_CMD_PLACES) + 1);
    nb_put(&t, " of a list, ");
    nb_put(&t, band == 0 ? "under 1 km" : band == 1 ? "1 to 5 km" : "over 5 km");
    nb_put(&t, " away: the 0.2.0 distance is ");
    if (percent == 999) nb_put(&t, "an error");
    else if (percent == 998) nb_put(&t, "not a number");
    else if (percent == 997) nb_put(&t, "more than 9 times the shown one");
    else { nb_put_u32(&t, percent); nb_put(&t, " % of the shown one"); }
    nb_put(&t, ", its direction ");
    if (degrees > 180) nb_put(&t, "not a number");
    else { nb_put_u32(&t, degrees); nb_put(&t, " degrees off"); }
    return !t.failed;
  }
  return 0;
}

/* after the last question: 1 and how it went */
int nb_probe_sum(int what, char *line, u32 cap)
{
  nb_text t = { line, 0, cap, 0 };
  if (what != NB_CMD_MATHS + COUNT - 1) return 0;
  nb_put(&t, "[maths] "); nb_put_u32(&t, asked); nb_put(&t, " of "); nb_put_u32(&t, COUNT);
  nb_put(&t, " questions answered, "); nb_put_u32(&t, wrong);
  nb_put(&t, wrong ? " WRONG: this engine's own arithmetic cannot be relied on" : " wrong: this engine's own arithmetic does what it should");
  return !t.failed;
}
