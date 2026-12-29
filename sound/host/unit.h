/* SPDX-License-Identifier: MIT
 * The two doors to the unit: one looks, one sends. Both are used by the second thread only. */
#pragma once
#include "sound.h"
int player_look(snd_seen *s);                  /* player.c: SND_SEEN and *s is filled, or why not. Reads, never writes */
int packet_send(const u8 *p, u32 n);           /* send.c: 1 if the unit took the message. Refuses all but the three kinds */
int packet_fits(const u8 *p, u32 n);           /* send.c: the lock itself, for the tests */
