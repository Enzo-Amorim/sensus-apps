/* SPDX-License-Identifier: MIT
 * Between host.cpp, which knows Qt and the unit's home screen, and the app's logic in core/, which knows neither:
 * glue.c gives the logic the time, the car's position and the answers of the network. All of it on the GUI thread. */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void glue_start(const wchar_t *base);     /* once, after the log is open. base: "\HDD3\Qt\0x000000A7\" */
void glue_tick(int shown);                /* every 20 ms: the position, which is asked for only while the app is on the screen */
void glue_beat(int shown);                /* twice a second, and right after the app has come to the screen */
void glue_command(int what, int value);   /* what main.qml asks for */
/* What main.qml is to get, as UTF-16 with its length. 0: nothing new since the last call. */
const wchar_t *glue_state(unsigned *n);
wchar_t *glue_nearby(unsigned *n);        /* to be given to ihu_free */
void glue_end(void);                      /* the unit closes the app */
#ifdef __cplusplus
}
#endif
