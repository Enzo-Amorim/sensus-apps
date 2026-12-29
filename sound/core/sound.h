/* SPDX-License-Identifier: MIT
 * Sound - reads the equalizer of the car's amplifier and moves its bands, the way the unit's own Sound menu does.
 *
 * Everything this app can ever say to the car is made by one function in sound.c, and it knows five sentences:
 * "tell the equalizer", "tell the sound settings", "band b to level l", "bass to level l" and "subwoofer to level l".
 * A band above the car's own number of bands or a level outside the menu's range makes no sentence. There is no reset,
 * no preset switch and no other command.
 * Nothing is changed before the car's present values were read, and those are kept so that they can be put back. */
#ifndef SOUND_H
#define SOUND_H
typedef unsigned char u8;
typedef unsigned int u32;
enum { SND_BANDS = 9, SND_LOW = -12, SND_HIGH = 12, SND_PACKET = 14 };

/* what the unit's Player program holds, as host/player.c reads it (reading only) */
/* preset: 0 Custom, 1 to 3 the car's own, SND_NO_PRESET none of them. The first car went from 0 to "none" as soon as this
 * app had moved a band (28 Dec 2026), so "none" is where the car stands after every change of ours. */
enum { SND_NO_PRESET = 0xFF };
enum { SND_BASS, SND_SUB, SND_TONES, SND_STEPS = 4 };     /* the two that the boost moves; its steps: 0 off, then low, medium, high */
typedef struct { int type, preset, level[SND_BANDS], tone[SND_TONES]; } snd_seen;
enum { SND_SEEN = 1, SND_NOT_YET = 0, SND_OTHER_BUILD = -1, SND_NO_PLAYER = -2 };

typedef struct {
  int  (*send)(const u8 *p, u32 n);     /* one message to the controller that owns the sound: 1 if it was taken */
  int  (*look)(snd_seen *s);            /* enum above */
  void (*pause)(u32 ms);
  int  (*stop)(void);                   /* 1: the app is closing */
  int  (*keep)(const int *level, int n);/* writes the first values down for good: 1 if they are safe */
  void (*log)(const char *line);
  int  (*keep_tone)(const int *tone, int step);  /* bass and subwoofer without the boost, and the step that is about to be on: 1 if they are safe */
} snd_env;

enum snd_job { SND_READ, SND_TRY, SND_SET, SND_TONE, SND_BOOST };   /* SND_TONE only reads bass and subwoofer */
enum snd_end {
  SND_OPEN, SND_DONE,
  SND_E_PLAYER,      /* the Player program is not there */
  SND_E_BUILD,       /* it is another version than the one we know: nothing was sent */
  SND_E_SILENT,      /* no readable values came */
  SND_E_TYPE,        /* the number of bands is not known: nothing is changed */
  SND_E_CUSTOM,      /* the car is on one of its own presets (1, 2, 3): the person picks Custom in the car's menu first */
  SND_E_KEEP,        /* the first values could not be written down: nothing is changed */
  SND_E_SEND,        /* the unit did not take a message */
  SND_E_DIFFERENT,   /* the car shows other values than were asked for: put back as far as possible */
  SND_E_WISH,        /* a wish outside the range: nothing is changed */
  SND_STOPPED
};
typedef struct {
  int end, bands, preset, has_first, moved;   /* moved: 1 after SND_TRY saw its step in the car and saw it gone again */
  int level[SND_BANDS], first[SND_BANDS];     /* now in the car; before this app changed anything */
  u32 sent;                                   /* messages since the start */
  int sure, shown[SND_BANDS];                 /* sure: the Player's values are known to be the car's; 0 at the start. shown: as last looked at */
  int boost, has_tone, tone_read;             /* the step that is on; tone_first is known; bass and subwoofer were read since the start */
  int tone[SND_TONES], tone_first[SND_TONES]; /* now in the car; without the boost */
  int tone_sure, deaf;                        /* deaf: bit per tone that this car did not take */
} snd_state;

int snd_bands(int type);                      /* 5, 9, or 0 for unknown */
/* What a tone is with a boost on top of `first`: never lower than it was, never above SND_TOP unless it was there already. */
enum { SND_TOP = 9 };
int snd_boosted(int tone, int first, int step);
/* SND_SET: wish has s->bands levels. SND_BOOST: wish[0] is the step. Runs on one thread; the caller passes the same *s every time. */
int snd_run(const snd_env *e, enum snd_job job, const int *wish, snd_state *s);
#endif
