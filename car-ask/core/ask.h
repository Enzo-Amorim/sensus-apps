/* SPDX-License-Identifier: MIT
 * Ask the Car - one short conversation with the car's own diagnostic door, reading only.
 *
 * The question it answers: does the module that the head unit is wired to answer a tester that sits in the head unit,
 * and does it pass a question on to the engine's computer? Nobody is known to have tried it in a car.
 *
 * What it can say to the car is a list in ask.c that is fixed when the program is built: "read this value" (service
 * 0x22) for a handful of values, to one address. There is no way in this header to send anything else, no other
 * service, no session change, no unlocking. If the car says no, that is the answer and it ends there.
 *
 * Before it connects it may ask the module two standard questions by datagram that open no session: who are you (its
 * answer says whether it has room for a tester) and how many lines are open. Of the answers it keeps those three
 * numbers only: the first one also carries the car's chassis number, which is wiped unread. */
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
  int  (*why)(void);                                /* after a send or a recv that failed: 0 closed cleanly, else the error */
  int  (*udp_send)(const u8 *p, u32 n);             /* one datagram to the same address and port: 1 if it went */
  int  (*udp_recv)(u8 *p, u32 room, u32 ms);        /* one datagram: its bytes; 0 none in that time; -1 an error */
  void (*udp_close)(void);                          /* called once after each look, also one where nothing could be sent */
  void (*pause)(u32 ms);                            /* nothing for that long, 100 ms at the most */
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
  ASK_STOPPED,
  ASK_BUSY,           /* the module has no room: something else in the car is using the line */
  ASK_NOT_WANTED      /* closed twice before an answer while the module says it has room */
};
enum ask_wait { ASK_GOING, ASK_WAIT_BUSY, ASK_WAIT_AGAIN };
enum { ASK_VALUES = 6 };

typedef struct {
  int step, end, code;                              /* enum ask_step: how far it came; enum ask_end; the reason */
  struct { int has, tenths; } value[ASK_VALUES];    /* in tenths of the unit of ask_unit() */
  u32 answers, pace_ms, longest_ms;                 /* of the last part: how many answers in how long, and the slowest */
  int wait;                                         /* enum ask_wait: what it is waiting for just now */
} ask_state;

const char *ask_name(int i);
const char *ask_unit(int i);
/* One tap: at most two connections of 20 seconds each, and before the first up to 10 s of waiting for a busy line.
 * *s may be read meanwhile. */
void ask_run(const ask_env *env, ask_state *s);
#endif
