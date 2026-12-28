/* SPDX-License-Identifier: MIT
 * Ask the Car - one short conversation with the car's own diagnostic door, reading only.
 *
 * The question it answers: does the module that the head unit is wired to answer a tester that sits in the head unit,
 * and does it pass a question on to the engine's computer? Nobody is known to have tried it in a car.
 *
 * What it can say to the car is a list in ask.c that is fixed when the program is built: "read this value" (service
 * 0x22) for a handful of values, to one address. There is no way in this header to send anything else, no other
 * service, no session change, no unlocking. If the car says no, that is the answer and it ends there. */
#ifndef ASK_H
#define ASK_H

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

typedef struct {
  /* all of them on the thread that calls ask_run */
  int  (*open)(void);                               /* a connection to the module's door: 0, or an error of the network */
  int  (*send)(const u8 *p, u32 n);                 /* 1 if all of it went */
  int  (*recv)(u8 *p, u32 room, u32 ms);            /* bytes; 0 nothing in that time; -1 the other side closed or an error */
  void (*close)(void);                              /* says goodbye properly; called once for each open that went well */
  u32  (*ticks)(void);
  void (*log)(const char *line);
  int  (*stop)(void);                               /* 1: the app is being closed or the person asked to stop */
} ask_env;

enum ask_step { ASK_NOT, ASK_DOOR, ASK_LET_IN, ASK_FIRST, ASK_ALL, ASK_PACE, ASK_DONE };
enum ask_end {
  ASK_OPEN,           /* not at its end yet */
  ASK_ANSWERED,       /* values came */
  ASK_NO_DOOR,        /* no connection: code is the error of the network */
  ASK_SILENT,         /* connected, and no answer in time */
  ASK_NOT_LET_IN,     /* the module does not accept this tester: code is its reason */
  ASK_NOT_PASSED,     /* the module does not pass the question on: code is its reason */
  ASK_REFUSED,        /* the engine's computer answers, and says no: code is its reason */
  ASK_CLOSED,         /* the other side closed the connection */
  ASK_GARBLED,        /* an answer that is none */
  ASK_MOVES,          /* the car drives: nothing more is asked */
  ASK_STOPPED
};
enum { ASK_VALUES = 6 };

typedef struct {
  int step, end, code;                              /* enum ask_step: how far it came; enum ask_end; the reason */
  struct { int has, tenths; } value[ASK_VALUES];    /* in tenths of the unit of ask_unit() */
  u32 answers, pace_ms, longest_ms;                 /* of the last part: how many answers in how long, and the slowest */
} ask_state;

const char *ask_name(int i);
const char *ask_unit(int i);
void ask_run(const ask_env *env, ask_state *s);     /* the whole conversation, 20 seconds at the most; *s may be read meanwhile */
#endif
