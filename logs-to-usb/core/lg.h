/* SPDX-License-Identifier: MIT
 * Logs to USB - the app's logic, shared by the head unit and the PC.
 *
 * Plain C without a C library and without any call to a system: the host around it (host/ on the unit, the tests on a
 * PC) lends it the folders and files of the unit through lg_env, and shows what it says. Everything here runs on one
 * thread, in short steps. So the code that is tested on a PC is the same code that is built for the unit.
 *
 * What it does with the unit, and nothing else:
 *   reads   the names in \HDD3\homebrew\logs, \HDD3\Qt, \HDD3\Qt\<app>\data and its folders, \Temp, and \UH* (the sticks)
 *   reads   files there whose names end in .log
 *   reads   the names in \HDD6\ScreenShots_log, where the unit keeps its own records, and in its four newest folders of a
 *           restart the files HL.TXT, Exception.log, Error.log and SER_MSG.LOG
 *   makes   \UH<n>\SensusLogs, a new folder NNNN in it, folders in that, and new files in those
 * It has no way to change, rename or delete anything: lg_env has no call for it. */
#pragma once

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int i32;

#define LG_VERSION "0.2.0-beta"

enum {
  LG_NAME = 100,                 /* the longest name of a folder or file that is taken, in UTF-16 units */
  LG_PART = 40,                  /* the longest name of an app's folder in \HDD3\Qt, and of a folder in its data */
  LG_PATH = 260,
  LG_GROUPS = 96,                /* folders with logs */
  LG_PER_GROUP = 64,             /* files copied from one folder */
  LG_LISTED = 4000,              /* names of one folder that are looked at */
  LG_SHOWN = 40,                 /* folders that the screen is told of by name */
  LG_STICKS = 8,
  LG_RESTARTS = 4,               /* the unit's own records of a restart: the newest ones are taken */
  LG_CHUNK = 16384,              /* bytes read and written at a time */
  LG_STEP = 65536,               /* bytes copied in one step */
  LG_FILE_MOST = 4 * 1024 * 1024,        /* of a longer file the end is copied */
  LG_TOTAL_MOST = 96 * 1024 * 1024,      /* of one save */
  LG_STATE = 8192
};

typedef struct { u16 name[260]; u32 size, size_high; int folder; } lg_found;

/* What the host lends the logic. Paths are UTF-16 with a 0 at the end, as the unit has them: "\UH10\SensusLogs".
 * Errors are the unit's numbers (32: in use by another program; 112: the disk is full). */
typedef struct {
  void (*log)(const char *line);
  /* The names in a folder: pattern is the folder, "\", and "*" or "UH*". 0: there are none, or there is no such folder. */
  void *(*find)(const u16 *pattern, lg_found *first);
  int (*next)(void *finding, lg_found *f);                  /* 0: no more */
  void (*find_end)(void *finding);
  int (*is_folder)(const u16 *path);
  /* A file to read, which others may read and write meanwhile. 0 with *error: it cannot be opened. */
  void *(*open)(const u16 *path, u32 *size, u32 *size_high, u32 *error);
  int (*seek)(void *file, u32 from_start);                  /* 1: the next read begins there */
  int (*read)(void *file, void *to, u32 cap, u32 *got, u32 *error);      /* 1 with *got 0: the end */
  /* A new file to write. 0 with *error: it cannot be made; a file of that name is never replaced. */
  void *(*create)(const u16 *path, u32 *error);
  int (*write)(void *file, const void *from, u32 n, u32 *error);         /* 1: all n bytes are written */
  int (*flush)(void *file, u32 *error);
  void (*close)(void *file);
  int (*folder)(const u16 *path, u32 *error);               /* makes it. 1: made now; 0 with *error (183, 80: it is there already) */
  u32 (*clock)(void);                                       /* seconds since 1970 UTC by the unit's clock; 0: unknown */
} lg_env;

enum { LG_CMD_SAVE = 1 };                  /* what the screen asks for, with one number that is not used */
enum { LG_IDLE, LG_LOOKING, LG_SAVING };   /* "phase" of the state */
enum { LG_SAID_NOTHING, LG_SAID_DONE, LG_SAID_PROBLEM };

void lg_init(const lg_env *env);
void lg_command(int what, int value);
void lg_beat(int shown);                   /* about twice a second; shown: the app is on the screen */
int lg_busy(void);                         /* 1: lg_step wants to be called, again and again */
void lg_step(void);                        /* one short piece of the work */
const char *lg_state_json(void);           /* for the screen; ends with a 0 byte */

/* ---- util.c ---- */
u32 lg_len(const char *s);
int lg_eq(const char *a, const char *b);
void lg_copy(char *to, u32 cap, const char *from);
typedef struct { char *p; u32 len, cap; int failed; } lg_text;      /* a text in a room of fixed size */
void lg_put(lg_text *t, const char *s);
void lg_put_n(lg_text *t, const char *s, u32 n);
void lg_put_u32(lg_text *t, u32 v);
void lg_put_pad(lg_text *t, u32 v, u32 digits);
void lg_put_size(lg_text *t, u32 bytes);                    /* 0 bytes, 123 bytes, 45 KB, 1.4 MB */
void lg_put_wide(lg_text *t, const u16 *s, u32 most);       /* UTF-16 as UTF-8, at most `most` units of it */
void lg_put_json_wide(lg_text *t, const u16 *s, u32 most);  /* the same as a JSON string, with its quotes */
void lg_put_json(lg_text *t, const char *s);
u32 lg_wlen(const u16 *s);
int lg_wends(const u16 *s, const char *end);                /* letters of any case alike */
/* Joins a path from up to five parts (any may be 0) into `to`, which has room for LG_PATH units. 0: it does not fit,
 * and `to` is then empty. */
int lg_join(u16 *to, const u16 *a, const char *b, const u16 *c, const char *d, const u16 *e);
