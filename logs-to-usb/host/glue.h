/* SPDX-License-Identifier: MIT
 * Between host.cpp, which knows Qt and the unit's home screen, and the app's logic in core/, which knows neither:
 * glue.c lends the logic the unit's folders and files. All of it on the GUI thread. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void glue_start(void);                    /* once, after the log is open */
void glue_tick(void);                     /* every 20 ms: a few steps of a look or a save that is under way, shown or not */
void glue_beat(int shown);                /* twice a second, and right after the app has come to the screen */
void glue_command(int what, int value);   /* what main.qml asks for */
/* What main.qml is to get, as UTF-16 with its length. 0: nothing new since the last call. */
const wchar_t *glue_state(unsigned *n);
void glue_end(void);                      /* the unit closes the app */
#ifdef __cplusplus
}
#endif
